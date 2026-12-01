# Idempotency Keys, Storing Outcomes, and Preventing Duplicate Records

A user taps **Place Order** in an app. The server successfully creates the order in NoSQL, yet right as it sends the response, the network connection drops. The app never receives HTTP **201 Created**, so a few seconds later it resends the request. If every call to **`POST /orders`** creates a record with a new ID, the system can end up with **two orders for a single tap**. The exact same problem happens when holding seats, awarding loyalty points, ingesting webhooks, processing messages, or initiating payments.

This is not some rare network glitch. In distributed systems, an operation may **already have been applied on the server while the result never reaches the client**. The client only knows "I didn't get a result"—it cannot conclude "the server didn't do it." When the request is resent, the application must distinguish **one intent sent multiple times** from **two independent intents**.

An **idempotency key** is a stable identifier for a **business intent**. The server uses the key to detect already-processed requests, reject reusing the key with a different payload, and **return the stored outcome** when the client retries. To genuinely prevent duplicate records, the key must also be paired with **uniqueness rules, transactions/conditional writes, processing states, and recovery policies** suited to the NoSQL engine in use.

This lesson belongs to the **Distributed Failures and Retries** chapter in **Database No SQL**. We will build an end-to-end idempotent protocol, explain **NEW / PROCESSING / COMPLETED / FAILED** states, analyze races when multiple clients send the same key, store outcomes for replay, handle unknown-outcome timeouts, compare MongoDB, DynamoDB, Cassandra, Redis, message brokers, outboxes/inboxes, and examine limits when calling external systems. The focus is **preventing two business effects from one intent**, not merely "adding an HTTP header."

## 1. Understanding unknown-outcome scenarios accurately

Consider this history:

~~~text
t1  Mobile App sends CreateOrder(requestId=checkout-9001)
t2  API receives request and writes order-101 successfully
t3  Database confirms commit
t4  API sends HTTP 201, but the connection drops
t5  Mobile App times out
t6  Mobile App resends CreateOrder
~~~

At t5, there are at least three possibilities:

1. The server never received the initial request.
2. The server received the request, but has not committed yet or rolled back.
3. The server committed successfully, yet the response was lost.

The client **lacks enough evidence** to pick one possibility from a timeout error alone.

If retrying generates a new ID:

~~~text
Attempt 1 -> order-101
Attempt 2 -> order-102
~~~

a single checkout turns into two orders. If retrying uses the same **idempotency key**, the server can return:

~~~text
Attempt 1 -> order-101, response lost
Attempt 2 -> replay response for order-101
~~~

The client then receives a consistent result even though the request traversed the network multiple times.

## 2. Defining idempotency at the operation level

In mathematics, a transformation **f** is idempotent if:

\[
f(f(x)) = f(x)
\]

In APIs, the semantics are similar, but you must define the **unit of intent**:

~~~text
Process(operationId=K, payload=P) multiple times
  -> at most one business effect for K
  -> valid repeats receive K's outcome back
~~~

Do not confuse this with:

~~~text
Two POSTs carrying two different Idempotency-Keys
  -> these can be two valid intents, depending on contract
~~~

Examples:

| Operation | Unconditional repeat | What must be guarded |
|---|---|---|
| `SET status=READY` | May yield the same final state | Avoid extra side effects or stale overwrites |
| `INCREMENT views +1` | Increments twice | Each view event increments once if exact count is needed |
| `CREATE order` with new ID | Creates two records | Same checkout intent produces only one order |
| `RESERVE seat` | May hold twice or emit two confirmations | Unique reservation / state transition |
| `CAPTURE payment` | May charge twice | Provider idempotency and ledger |
| `SEND email` | May send two emails | Deduplicate intent or explicitly accept at-least-once |

**Idempotency in final state** does not mean **every side effect executes only once**. For instance, calling `SET` twice with the same value may still fire two notifications if the system emits an event on every request.

## 3. Idempotency vs. retries, deduplication, uniqueness, and transactions

| Concept | Question it answers | What it does not solve by itself |
|---|---|---|
| **Retry** | Should a failed/timed-out request be resent? | Creates duplicates if the effect is not idempotent |
| **Idempotency key** | Which requests belong to the same intent? | Atomicity/uniqueness unless enforced |
| **Deduplication** | Have we seen this operation ID before? | Races between checking and writing |
| **Unique constraint** | Can two records share the same logical key? | Replaying the prior request's outcome/response |
| **Conditional write / CAS** | Is a state transition still valid? | Recording the intent's outcome for retries |
| **Transaction** | Do changes commit together? | External side effects outside transaction scope |
| **Outbox / inbox** | Can events be sent/received safely? | Automatically making external providers act once |
| **Fencing token** | Is an old owner blocked after a new generation? | Same-owner retries of the same effect |

A sound system **layers multiple controls**: an idempotency key identifies intent, a unique index/conditional mutation arbitrates contention, a transaction binds marker and effect, a saved response serves retries, and an outbox/inbox protects async messaging.

## 4. At-most-once, at-least-once, and "exactly-once effect"

Three common perspectives:

- **At-most-once attempt:** do not actively resend when a response is lost; effects may be missed.
- **At-least-once delivery:** retry/redeliver until properly acknowledged; the same event may arrive multiple times.
- **Once-per-logical-ID effect:** allow multiple deliveries while applying at most one effect per ID within a defined scope.

~~~text
Network delivery: E1, E1, E1
Business effect:  +1
~~~

Achieving this typically requires:

\[
\text{stable identity}
+\text{atomic dedup/effect}
+\text{recovery}
\]

Never claim "system-wide exactly once" when external payment providers, email, object storage, or independent systems do not share the same protocol. A realistic guarantee reads:

> "Within the declared tenant, operation type, idempotency key, and record retention scope, the system will not commit more than one order for the same valid request."

That is a promise you can design, test, and monitor.

## 5. Choosing the right scope for an idempotency key

Example client request:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: checkout-9001
Content-Type: application/json

{
  "cartId": "cart-77",
  "shippingAddressId": "addr-12",
  "currency": "VND"
}
~~~

**`checkout-9001`** represents one **purchase confirmation**, not every action that account takes all day.

Principles:

1. **One intent → one stable key** across timeouts, retries, reconnects, and node switches.
2. **Different intent → different key**, even if the payload happens to look identical because the user genuinely wants to buy again.
3. Keys need a clear **uniqueness scope**: tenant, principal/account, operation type, and API namespace/version if relevant.
4. The server still authenticates identity and permissions; a key is not a password.
5. A key bound to payload `P` must never silently represent payload `Q`.
6. Keys must persist long enough to cover all legitimate retries and replay mechanisms.

A key can be a client-generated random UUID or a stable business identifier. Either choice works as long as you never accidentally **generate a fresh UUID on every attempt**.

## 6. Distinguishing request ID, trace ID, and idempotency key

~~~text
User checkout intent:
  Idempotency-Key = checkout-9001

HTTP attempt 1:
  X-Request-Id = req-a
  traceId = trace-01

HTTP attempt 2:
  X-Request-Id = req-b
  traceId = trace-02
~~~

Two submissions can carry **different request IDs and trace IDs**, yet must preserve the **same idempotency key**.

| ID | Purpose | Must stay stable across retries? |
|---|---|---|
| **Idempotency key** | Binds attempts to one logical operation | **Yes** |
| **Request ID** | Identifies one HTTP attempt | Not necessarily |
| **Trace ID** | Traces one execution chain | May differ per tracing policy |
| **Order ID** | Identifies the created order | Stable once assigned |
| **Payment intent ID** | Identifies a payment intent | Stable for the same intent |
| **Message ID** | Identifies a queue message/event | Broker-dependent, not always logical intent |
| **Fencing token** | Worker authority generation | Changes when owner/lease generation changes |

**Using a request ID generated by an API Gateway as an idempotency key** is usually wrong: the gateway mints a fresh ID on every attempt, so the server never recognizes retries.

## 7. Binding a key to the request payload

If a client sends:

~~~text
Idempotency-Key: checkout-9001
Payload A: cartId=cart-77, currency=VND
~~~

and later sends:

~~~text
Idempotency-Key: checkout-9001
Payload B: cartId=cart-88, currency=VND
~~~

this is no longer an equivalent retry. The server must **detect key reuse with different content**:

~~~text
Existing key K with fingerprint(P)
Incoming K with fingerprint(Q)

If fingerprint(P) != fingerprint(Q):
  return IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST
~~~

Never silently return `cart-77`'s order for a `cart-88` request, and never create a new order under the same key.

### Which fields belong in the fingerprint?

Typically:

- HTTP method and operation type.
- API/schema version if it affects semantics.
- Authenticated tenant/account.
- Payload fields **affecting business effects**.
- Currency, resource IDs, quantities, and options.

Exclude unrelated fields like **`traceId` or attempt timestamps**, otherwise legitimate retries will look like mismatched requests.

## 8. Canonicalization before hashing payloads

These two JSON documents have the same meaning:

~~~json
{"cartId":"cart-77","currency":"VND"}
~~~

~~~json
{"currency":"VND","cartId":"cart-77"}
~~~

Hashing raw bytes could produce different fingerprints merely from **field order**.

Conceptual pipeline:

~~~text
1. Validate request against schema.
2. Normalize semantically equivalent fields.
3. Strip transport-only fields like traceId.
4. Serialize to a stable canonical form.
5. Compute fingerprint with an appropriate hash.
6. Store fingerprint alongside the idempotency key.
~~~

Example:

~~~json
{
  "operation": "CreateOrder:v1",
  "tenantId": "shop-a",
  "cartId": "cart-77",
  "currency": "VND",
  "shippingAddressId": "addr-12"
}
~~~

**Do not carelessly normalize fields that carry distinct meanings.** For instance, `10.0` vs. `10.00` may be equivalent for some amounts yet differ in formatting rules in certain workflows; item list order may or may not matter depending on the API. Canonicalization must follow the **business contract**, not just sort JSON keys prettily.

Never store raw card numbers, secrets, or unnecessary sensitive payloads inside dedup records; store the fingerprint and a sanitized response instead.

## 9. Key scoping: tenant, account, and operation type

An idempotency table should use a logical key like:

~~~text
(tenantId, operationType, idempotencyKey)
~~~

Examples:

~~~text
("shop-a", "CreateOrder", "checkout-9001")
("shop-b", "CreateOrder", "checkout-9001")
("shop-a", "CapturePayment", "checkout-9001")
~~~

These three records **must never accidentally collide as one operation**, because they belong to different tenants or operation types.

Additionally, prevent one user from guessing another's key to fetch a **saved response containing order data**. Always verify tenant/account authorization before looking up and replaying responses. An idempotency key never replaces authorization.

### Watch out for client-chosen keys

If a client sends **`key="1"`** for every checkout, the server will treat every checkout as reusing the same ID in that scope. Therefore:

- Enforce minimum length/format and sufficient entropy.
- Rate-limit and cap new key creation.
- Validate against the payload fingerprint.
- Document key generation clearly for SDKs/mobile clients.
- Reject empty keys when an endpoint requires idempotency.

## 10. Storing the outcome, not just a "seen" flag

A minimal record might look like:

~~~json
{
  "tenantId": "shop-a",
  "operationType": "CreateOrder",
  "idempotencyKey": "checkout-9001",
  "requestFingerprint": "sha256:...",
  "status": "COMPLETED",
  "businessResourceId": "order-101",
  "responseHttpStatus": 201,
  "responseBody": {
    "orderId": "order-101",
    "status": "PENDING_PAYMENT"
  },
  "createdAt": "2026-11-14T09:00:00Z",
  "completedAt": "2026-11-14T09:00:01Z",
  "expiresAt": "2026-11-21T09:00:00Z"
}
~~~

**Saved responses** let clients retrying after a timeout receive the exact same outcome without:

- Creating a second order.
- Recomputing prices or promotions at a different timestamp.
- Emitting duplicate events or sending emails again.
- Guessing from a `GET` when the API already holds a stable outcome.

Depending on requirements, store either the **full sanitized response** or **`resourceId` + outcome metadata** and rebuild the response from immutable data. If rebuilt from mutable current state, the response may differ from **the result at the original operation time**; document that contract clearly.

## 11. Processing state model

A common state machine:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> PROCESSING: claim key
    PROCESSING --> COMPLETED: effect + result committed
    PROCESSING --> RETRYABLE: no-effect failure / safe recovery
    PROCESSING --> FAILED_FINAL: final business rejection
    RETRYABLE --> PROCESSING: safe takeover
    COMPLETED --> [*]: retain for replay
    FAILED_FINAL --> [*]: retain outcome by policy
~~~

Meanings:

| State | Characteristics | Retry with same key |
|---|---|---|
| **NEW** | No processing record yet | Can claim |
| **PROCESSING** | One attempt/worker is executing | Do not execute effect a second time in parallel |
| **COMPLETED** | Effect and outcome confirmed | Replay response |
| **RETRYABLE** | Proven no effect occurred or recovery protocol applies | Controlled re-execution allowed |
| **FAILED_FINAL** | Deterministic business rejection per policy | Replay failure or follow explicit contract |
| **UNKNOWN** | Client/worker does not know if effect committed | Reconcile/verify; never create a new operation |

**`UNKNOWN`** is often an **attempt outcome** rather than a persisted state, and not every system should insert an `UNKNOWN` row on every timeout. What matters is **never turning "no response received" into "confirmed failed."**

## 12. Timeline: two requests with the same key arriving concurrently

A client sends the same key twice due to an aggressive retry or network behavior:

~~~text
Request A: K=checkout-9001
Request B: K=checkout-9001

               +--------------------+
A -----------> | Idempotency store  |
B -----------> | unique key K       |
               +--------------------+
                     |
       Only one request wins NEW -> PROCESSING
                     |
            Business operation
                     |
            Persist outcome
                     |
       The other request replays/waits/polls
~~~

**Non-atomic check-then-insert:**

~~~text
A: GET K -> NOT_FOUND
B: GET K -> NOT_FOUND
A: CREATE order-101
B: CREATE order-102
A: INSERT marker K
B: INSERT marker K -> duplicate
~~~

A unique marker inserted at the end arrives too late: **both orders already exist**.

Place the **claim/transaction point** before the side effect, and ensure marker and effect stay consistent across crashes.

## 13. The atomicity boundary is the decisive factor

A deceptively reasonable design:

~~~text
1. INSERT idempotency marker K.
2. CREATE order.
3. UPDATE marker -> COMPLETED.
~~~

If these three steps are separate, crash windows open:

| Where crash happens | What remains | Risk |
|---|---|---|
| Before step 1 | No marker, no effect | Safe to retry |
| After step 1, before step 2 | Marker `PROCESSING`, no order | Key stuck or unsafe takeover |
| After step 2, before step 3 | Order exists, marker not `COMPLETED` | Retry creates a second order |
| After step 3, before HTTP response | Order and response persisted | Retry should replay, not recreate |

The strongest design when the data scope supports it:

~~~text
Atomic transaction:
  enforce uniqueness of idempotency key
  apply business effect
  save final result
COMMIT
~~~

If the **business resource identifier** is determined before commit, both the resource and response can be written inside the same transaction.

However, some NoSQL engines lack arbitrary cross-partition transactions. In those cases, design **same-partition conditional mutations, deterministic business keys, job state machines, ledgers/outboxes, or reconciliation**, instead of pretending three separate writes are atomic.

## 14. Pattern A: single transaction combining key, effect, and response

Model:

~~~text
BEGIN ATOMIC UNIT

  Assert no existing key (tenant,operation,K)
  Create order with stable ID O
  Save idempotency(K, fingerprint, COMPLETED, O, response)

COMMIT
~~~

After commit:

~~~text
Retry K:
  Read idempotency record
  Verify fingerprint
  Return saved HTTP status/body
~~~

**Advantage:** there is no "order committed without marker" state when all changes sit inside a real transaction.

**Limitation:** you cannot put the HTTP response transmission inside the same transaction as **client receipt**. Fortunately, you do not need to: the server commits the **saved outcome**, and sending the response is safe to repeat.

A DB transaction also does not cover email, message brokers, or external payment providers. Those effects need their own layer.

## 15. Pattern B: one record acts as both business resource and dedup record

If an API creates a resource with a **sufficiently stable natural key**, it can be simpler:

~~~text
order identity = (tenantId, clientCheckoutId)

CreateOnly:
  INSERT order IF ABSENT
  with original request fingerprint and orderId
~~~

Retry with same key:

~~~text
INSERT IF ABSENT -> ALREADY_EXISTS
GET original record
Compare fingerprint
Return original outcome
~~~

This avoids a **two-record transaction** when one record holds identity, state, and outcome.

However:

- If payments, inventory, or emails also happen, you still need an idempotent workflow.
- If the order's state mutates afterward, distinguish the original creation response from current state.
- If keys can be reused after TTL/deletion, the contract must specify when a new checkout may reuse one.
- If clients cannot choose order IDs, the server can map **`clientCheckoutId → orderId`** in a single unique record.

**Embedding logical intent identity directly into the data model** is sometimes more resilient and cheaper than maintaining a separate dedup table.

## 16. Pattern C: claim PROCESSING, then execute workflow

When effects take longer or call external systems:

~~~text
NEW
  |
  | atomic claim K
  v
PROCESSING(owner, lease, generation)
  |
  +-- step 1: reserve inventory
  +-- step 2: authorize payment
  +-- step 3: write order final state
  |
  v
COMPLETED(saved result)
~~~

Mandatory conditions:

- The **claim** must be atomic/unique.
- Each step must have its own **operation ID or natural idempotency**.
- `PROCESSING` markers need policies for **worker crashes and timeouts**.
- Takeovers require **owner generation/fencing/CAS** so old workers cannot finish out of turn.
- Resuming must inspect **which steps already recorded completion** rather than blindly re-running all steps.
- Steps with external side effects must verify outcomes via the provider or a ledger.

**Having a `PROCESSING` status does not automatically make downstream effects idempotent.** If a worker dies right after a provider call succeeds and before marking the step done, the new worker must know how to **verify or retry with the same provider idempotency ID**.

## 17. Designing the result record: which fields to store

Example:

~~~yaml
# Data model illustration, not a direct engine configuration
identity:
  tenantId: shop-a
  operationType: CreateOrder:v1
  idempotencyKey: checkout-9001
requestFingerprint: "sha256:..."
status: COMPLETED
businessResult:
  resourceType: order
  resourceId: order-101
response:
  httpStatus: 201
  body:
    orderId: order-101
    status: PENDING_PAYMENT
owner:
  leaseId: null
  generation: 7
timing:
  createdAt: "2026-11-14T09:00:00Z"
  completedAt: "2026-11-14T09:00:01Z"
  expiresAt: "2026-11-21T09:00:00Z"
schemaVersion: 1
~~~

Not every endpoint needs **owner/generation** if all effects commit inside a single instantaneous transaction. Do not add a heavy state machine to an operation that a **conditional single-item Put** handles cleanly.

### What goes into the stored response?

Keep:

- HTTP status or equivalent API status.
- Created resource ID.
- Immutable business outcome at commit time.
- Fields required to replay the response per contract.
- Deterministic error code if policy persists failures.

Avoid storing:

- Bearer tokens, passwords, secrets, or raw payment card details.
- Unbounded copies of huge unnecessary payloads.
- Sensitive data that a later caller might lose authorization to read.
- Ephemeral transport headers like `Date` or `traceId` while expecting them to stay identical forever.

The server can return the **stable response body** paired with **fresh transport headers** such as a new trace ID.

## 18. What should a replay return?

An illustrative HTTP contract:

| Incoming request | Server state | Behavior |
|---|---|---|
| New key, payload `P` | `NEW` | Execute, persist outcome, return 201 |
| Same key, same `P` | `COMPLETED` | Replay 201 + same `orderId`/result |
| Same key, different payload `Q` | Any claimed state | `409` or `422` per contract |
| Same key, same `P` | `PROCESSING` | `202` + status URL, or `409`/`425` with `Retry-After` per API |
| Same key, same `P` | `FAILED_FINAL` | Replay rejection per policy |
| Same key | Internally uncertain outcome | `202`/`503` or status lookup endpoint; never create a second effect |
| Key past retention | Marker gone | Behavior depends on retention / business unique key |

There is **no single mandatory HTTP status code across every idempotency API**. Consistency across contract, docs, and client SDKs is what matters. For example, **`409 Conflict`** for reusing a key with a different payload is natural; another API might choose **`422 Unprocessable Content`** for the same case.

**`202 Accepted`** must be paired with a way to observe the eventual outcome—an operation/status URL, polling, or notifications—otherwise clients tend to retry endlessly.

## 19. Should errors also be replayed?

Some errors represent **deterministic outcomes of an intent**:

~~~text
CreateOrder(K, cart-77)
  -> REJECTED: cart already checked out
~~~

If policy recognizes and persists that rejection, retries with the same `K` can receive the same outcome.

However, never unconditionally cache:

~~~text
500 DB_CONNECTION_LOST
~~~

and freeze it into a "permanent business outcome" when the server does not know whether the effect ran. Distinguish:

- **Validation failure before claim/write:** allow the client to fix the payload and send a new key.
- **Deterministic business failure after atomic check:** may be stored as a final outcome.
- **Transient error proven to have no effect:** allow controlled retries per policy.
- **Timeout / unknown commit:** must verify rather than writing `FAILED_FINAL`.
- **Error after the effect committed:** store/read back the original committed result.

An API may choose to replay certain server errors by design, yet must publish the policy explicitly—never turn an **indeterminate failure** into a "processed" record that buries a real effect.

## 20. Must the exact same response body be returned forever?

Suppose checkout initially creates an order with status **`PENDING_PAYMENT`**. An hour later, the order becomes **`PAID`**. Client retries the same key:

~~~text
Option A: replay original response
  {"orderId":"order-101","status":"PENDING_PAYMENT"}

Option B: return current state
  {"orderId":"order-101","status":"PAID"}
~~~

Both can be valid contracts, with different meanings:

- **Replaying the original result** gives the client the exact response of the `CreateOrder` operation.
- **Returning current state** reflects the current resource, which may have evolved since creation.

Prefer separating them:

~~~text
POST /orders (idempotent CreateOrder) -> original create outcome
GET /orders/order-101 -> current order state
~~~

If a replay is reconstructed from the current record, ensure **`orderId`/identity never changes** and the business effect never re-runs.

## 21. Retention and TTL: how long must keys be remembered?

An idempotency record need not live forever, yet purging too soon causes duplicates.

Suppose:

~~~text
t0: K creates order-101
t1: record K has 1-hour TTL
t2: mobile goes offline for 2 days
t3: mobile reconnects and retries K
~~~

If the marker expired, the server can mistake `K` for new and create **`order-102`**.

Size retention according to:

\[
T_{\mathrm{retain}}
\geq
\max(T_{\mathrm{clientRetry}}, T_{\mathrm{queueReplay}},
T_{\mathrm{recoveryReplay}})
\]

plus an operational safety margin. This is a **planning relationship**, not an automatic guarantee: account for real timeouts, network outages, backup replays, worker backlogs, offline clients, and source event retention.

If an order must **never duplicate by `checkoutId`**, a unique business key may need to outlive the idempotency cache. **TTL defines the replay window**, while **business uniqueness** can be a long-term invariant.

## 22. Avoid ambiguous key reuse after TTL expiry

Once a marker expires, the API needs an explicit policy:

- **Policy A:** the same key may count as a new intent after the published window; clients accept that contract.
- **Policy B:** the key can never be reused within a business scope because a natural unique key still remains.
- **Policy C:** markers are archived/tombstoned to reject stale replays while bulky saved responses are pruned.
- **Policy D:** store `operationId` directly on the business record so lookups work without relying on a temporary cache.

If a replay can still arrive after two weeks while markers live only seven days, **two-week effectively-once execution** is not protected by that cache.

In many NoSQL databases, TTL deletion is also **asynchronous**, not a countdown clock guaranteeing exact removal at `expiresAt`. Never use physical deletion timing as the sole enforcement mechanism for expiration policy.

## 23. Idempotency keys do not replace business uniqueness

A customer can tap twice and **the app generates two different keys**:

~~~text
Actual checkout intent: cart-77

Request 1: key=uuid-A -> order-101
Request 2: key=uuid-B -> order-102
~~~

Key-based idempotency does not see these as duplicates. If the business rule says **one cart checks out at most once**, you also need a unique constraint:

~~~text
Unique(tenantId, cartCheckoutId)
~~~

Two layers:

1. **Idempotency key**: prevents duplicates when resending one identified intent.
2. **Business unique key/constraint**: prevents two differently keyed intents from claiming a single-use resource twice.

Seat-booking example:

~~~text
Unique active claim per (showId, seatId)
~~~

This must be enforced by the data store or state machine, never merely in UI button checks.

## 24. Deterministic IDs can help prevent duplicate creation

Instead of generating a fresh order ID per attempt:

~~~text
orderId = randomUUID() per attempt
~~~

you can derive one from the logical request ID:

~~~text
orderId = deriveStableId(tenantId, checkoutId)
~~~

or assign a unique `orderId` on the first claim and persist:

~~~text
checkoutId -> orderId
~~~

If the database supports **create-only / conditional Put** by `orderId`, retries cannot create a second record.

Caveats:

- A stable ID does not stop two different `checkoutId`s for the same cart if business rules require per-cart uniqueness.
- Never embed sensitive data inside predictable IDs.
- Hashing requires a collision policy and proper scoping.
- Deleted/recreated resources can still repeat effects without tombstones or unique constraints.
- Multi-region conditional uniqueness has topology-dependent limits.

**Stable IDs + create-only + fingerprints** usually form a solid foundation for resource-creation APIs.

## 25. MongoDB: unique indices for idempotency records

A collection index:

~~~javascript
db.idempotencyRecords.createIndex(
  {
    tenantId: 1,
    operationType: 1,
    idempotencyKey: 1
  },
  { unique: true }
);
~~~

Another unique index protecting the checkout intent:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, checkoutId: 1 },
  { unique: true }
);
~~~

In a MongoDB sharded cluster, **unique-index rules depend on the shard key**. Never assume the index above acts as a cluster-wide unique constraint in every topology; design shard keys/indices within supported rules and verify before operating.

### Why check-then-insert still fails

~~~javascript
// Wrong if lacking an appropriate atomic/unique mechanism.
const old = db.idempotencyRecords.findOne({
  tenantId: "shop-a",
  idempotencyKey: "checkout-9001"
});

if (!old) {
  db.orders.insertOne({ _id: newOrderId() });
}
~~~

Two threads can both get `null` from `findOne` before either inserts. Let **unique indices, transactions, or conditional mutations** decide, not plain application checks.

## 26. MongoDB: transaction binding outcome to order

Conceptual example using the MongoDB Node.js driver:

~~~javascript
// Illustrates core transaction; omits full controller, validation,
// error mapping, retry policy, and authentication.
const session = client.startSession();
const tenantId = "shop-a";
const key = "checkout-9001";
const fingerprint = "sha256:canonical-request";
const orderId = "order-101";

try {
  await session.withTransaction(async () => {
    const order = {
      _id: orderId,
      tenantId,
      checkoutId: key,
      status: "PENDING_PAYMENT"
    };

    await db.collection("orders").insertOne(order, { session });

    await db.collection("idempotencyRecords").insertOne(
      {
        tenantId,
        operationType: "CreateOrder:v1",
        idempotencyKey: key,
        requestFingerprint: fingerprint,
        status: "COMPLETED",
        businessResourceId: orderId,
        responseHttpStatus: 201,
        responseBody: {
          orderId,
          status: "PENDING_PAYMENT"
        }
      },
      { session }
    );
  });
} finally {
  await session.endSession();
}
~~~

**Requirements for this example:**

- The deployment and driver must support transactions with the proper scope and configuration.
- Matching unique indices are required; two concurrent transactions sharing a key must never both commit orders.
- If inserting the marker fails with a duplicate error, the transaction must abort the order as well—never swallow the error and commit the order.
- Subsequent calls must look up the existing idempotency record, verify the fingerprint, and replay the response.
- External side effects like emails or payments **must not be called directly inside the transaction callback** because the driver may retry the callback; use an outbox after commit.
- The driver may retry transactions/commits per policy. On `UNKNOWN` commit outcomes, query the record by key from an appropriate source before concluding.
- This is the core mechanism, not a complete production handler.

**Key point:** the order and idempotency record share **the same commit fate**—you cannot end up with a committed order and a missing marker inside this transaction scope.

## 27. MongoDB: handling duplicate-key races and replay

Two clients arrive together:

~~~text
A transaction:
  insert order-101
  insert idempotency K
  commit -> SUCCESS

B transaction:
  insert order-102
  insert idempotency K
  commit -> DUPLICATE / CONFLICT
  rollback
~~~

B must:

1. Ensure B's transaction left zero side effects.
2. Read the committed record `K` via an appropriate read path.
3. Compare the fingerprint against B's payload.
4. If identical and `status=COMPLETED`, replay the original result.
5. If different, report a conflict.
6. If not yet visible because A is mid-commit or due to read visibility mode, wait/backoff boundedly or query status per contract.

**Never catch a duplicate error and blindly return "success" without inspecting the existing record.** A duplicate business key might belong to a different checkout, and a fingerprint mismatch is not a valid retry.

## 28. DynamoDB: conditional PutItem for stable identity

In DynamoDB, a **`PutItem`** with a **`ConditionExpression`**:

~~~text
PK = ORDER#shop-a#checkout-9001

ConditionExpression:
  attribute_not_exists(PK)
~~~

ensures **at most one request creates an item for that logical key** within the item/API guarantee scope.

Example item:

~~~json
{
  "PK": "ORDER#shop-a#checkout-9001",
  "orderId": "order-101",
  "requestFingerprint": "sha256:...",
  "status": "PENDING_PAYMENT",
  "createOutcome": {
    "httpStatus": 201,
    "orderId": "order-101"
  }
}
~~~

Retry:

~~~text
PutItem same PK -> ConditionalCheckFailed
GetItem existing item with appropriate read mode
Compare requestFingerprint
Return original createOutcome
~~~

When the business resource itself is this item, **two separate writes are unnecessary** to store both the order and the marker.

Read mode matters: strongly consistent reads are supported on base tables within service scope; an **eventual GSI** must never be the sole authority deciding whether a key exists.

## 29. DynamoDB: marker and order in two items

Suppose:

~~~text
IDEMP#shop-a#CreateOrder#checkout-9001
ORDER#shop-a#order-101
~~~

If both must commit together:

~~~text
TransactWriteItems:
  Put idempotency item (status=COMPLETED, saved response)
    ConditionExpression: attribute_not_exists(PK)

  Put order item (orderId=order-101)
    ConditionExpression: attribute_not_exists(PK)
~~~

**Two actions on two items** share a transaction within supported service bounds. Do not design a transaction containing **both a `Put` and an `Update` targeting the exact same item** if `TransactWriteItems` forbids multiple actions on one item.

Notes:

- Account, region, item count, size, and action types are bounded by service limits.
- `TransactWriteItems`' **`ClientRequestToken`** provides request-level idempotency within a documented window, not a replacement for long-term logical idempotency records.
- A client timeout after the transaction can leave an `UNKNOWN` outcome; read the marker per policy before retrying with a new ID.
- If either conditional `Put` fails, the transaction must not create a new order.
- If the response includes fields that later mutate, store the original response or resource ID to honor the contract.
- In global multi-region replication, never assume a conditional write in one region guarantees global linearizable uniqueness across all modes; verify consistency contracts and regional ownership.

## 30. Cassandra: LWT `IF NOT EXISTS`

In Cassandra, ordinary writes behave as upserts; **`INSERT` on a primary key is not create-only by default**.

A table storing both intent and order outcome:

~~~sql
CREATE TABLE orders_by_checkout (
    tenant_id text,
    checkout_id text,
    order_id text,
    request_fingerprint text,
    status text,
    create_response text,
    PRIMARY KEY ((tenant_id, checkout_id))
);
~~~

Conditional create statement:

~~~sql
INSERT INTO orders_by_checkout (
    tenant_id,
    checkout_id,
    order_id,
    request_fingerprint,
    status,
    create_response
) VALUES (
    'shop-a',
    'checkout-9001',
    'order-101',
    'sha256:...',
    'PENDING_PAYMENT',
    '{"orderId":"order-101"}'
)
IF NOT EXISTS;
~~~

Check **`[applied]`**:

- **`true`:** the row was created by this intent.
- **`false`:** a row already exists at that key; read the existing row, compare fingerprints, and return the original result per contract.

### Limitations

- **LWT** carries coordination overhead and partition/operation constraints per engine; measure throughput and p99.
- If the idempotency record sits on a different partition from the order record, two ordinary CQL writes do not automatically form an atomic transaction.
- A Cassandra **logged batch is not equivalent to a serializable SQL transaction** across arbitrary rows/partitions.
- Using one row as an **authoritative operation record** and building read models via logs/outboxes/processors often works better when avoiding cross-partition atomicity.
- Cassandra counter updates do not become idempotent simply by using `QUORUM`; deduplicate per intent.

## 31. Cassandra: do not substitute QUORUM for uniqueness

Timeline:

~~~text
A SELECT key K at QUORUM -> not found
B SELECT key K at QUORUM -> not found
A INSERT K ordinary -> ACK
B INSERT K ordinary -> ACK
~~~

Quorum reads/writes do not turn **`SELECT` then `INSERT`** into a create-if-absent operation. In Cassandra, ordinary `INSERT` can also overwrite fields under timestamp conflict semantics.

If the contract states **at most one caller may claim a key**, use LWT/conditional operations within supported scope or another authority. If an external side effect sits outside the conditional row, you still need an outbox and reconciliation.

## 32. Redis: `SET NX` for markers and its limitations

Redis can create a marker if absent:

~~~redis
SET idem:shop-a:CreateOrder:checkout-9001 PROCESSING NX EX 86400
~~~

This can serve as a **key-claiming** step in designs suited to Redis characteristics.

However:

- **`SET NX` does not commit atomically with creating an order in MongoDB/DynamoDB**.
- If the marker is written and the worker crashes before creating the order, retries can stall.
- If the order is created and the worker crashes before marking `COMPLETED`, another worker can create a duplicate.
- TTL expiration during slow processing lets another worker claim the key.
- Redis replication/failover/persistence have specific durability trade-offs; a marker may be less durable than the business record.
- A bare marker without a stored result leaves retries unable to replay the outcome.

Redis fits well for **response caching, rate limiting, or optimizations**; for workflows intolerant of duplicates, enforce **uniqueness/authoritative state** where the effect commits.

## 33. Redis Lua and atomicity do not equal cross-system transactions

If **both marker and effect reside inside the same Redis scope** (and same hash slot when Redis Cluster requires it), a Lua script can check the marker and mutate data in a single non-interleaved execution.

Illustrative counter script:

~~~lua
-- KEYS[1]: marker for eventId
-- KEYS[2]: counter in same slot/instance
-- ARGV[1]: response value to store

local existing = redis.call("GET", KEYS[1])
if existing then
  return existing
end

local value = redis.call("INCRBY", KEYS[2], 1)
redis.call("SET", KEYS[1], ARGV[1])
return ARGV[1]
~~~

**This is a bounded illustration, not a production exactly-once recipe**:

- Scripts execute atomically relative to other commands on a suitable instance, yet **a runtime error after one command succeeded has no SQL-style rollback**; e.g., if `INCRBY` succeeds and `SET` fails, the effect happens without a marker.
- Inadequate TTL or durability on markers/counters still allows duplicate increments on replay.
- Replication and failover affect both markers and counters.
- In Redis Cluster, keys accessed by a script must obey hash-slot rules.
- A Redis script cannot make an external payment API or MongoDB commit atomically with Redis.

When hard guarantees are required, design data, atomicity, and recovery broader than a single script.

## 34. Idempotency keys and business unique indices belong together

Example reservation API:

~~~text
Idempotency scope:
  (tenantId, "ReserveSeat", requestKey)

Business uniqueness:
  (showId, seatId, activeClaim)
~~~

Two different customers:

~~~text
Alice key=A1 -> claim seat A12
Bob   key=B1 -> claim seat A12
~~~

Two distinct keys, yet the business invariant permits **only one active claim**. Idempotency will not stop Bob unless the system also enforces conditional claims or uniqueness rules.

Conversely, when Alice retries `A1` after a timeout, the unique claim blocks duplicate reservations, yet you still need the **idempotency result record** to return:

~~~text
SUCCESS: reservationId=res-101
~~~

instead of telling Alice the seat is already taken as if she were someone else.

**Idempotency protects the same intent; business uniqueness protects the same resource.**

## 35. A complete seat-holding workflow

States:

~~~text
Seat:
  AVAILABLE -> HELD -> SOLD
               |
               -> AVAILABLE (conditional release/expiry)
~~~

Request:

~~~json
{
  "showId": "show-07",
  "seatId": "A12",
  "reservationRequestId": "reserve-9001"
}
~~~

Flow:

1. Authenticate user/tenant and compare fingerprint.
2. Check idempotency record for **`reserve-9001`**.
3. Execute **conditional claim**: seat is `AVAILABLE` and unowned.
4. Assign stable `reservationId` and write owner/expiry/version.
5. Persist `reserve-9001`'s outcome **atomically with the claim or via a recoverable protocol**.
6. On retry, replay the same `reservationId`.
7. If another request claimed the seat first, return a deterministic **`CONFLICT`**.
8. When a hold expires, release only if **`reservationId`/version still matches**; never let an old job release a new owner's seat.

Idempotency at hold creation and **fencing/versions** at release/renewal solve distinct race conditions.

## 36. Increments and decrements are not naturally idempotent

~~~text
loyaltyPoints = 100

Apply +10 for event E1.
Network timeout.
Retry +10 for E1.

Wrong result without dedup:
  120 instead of 110.
~~~

Using an **atomic increment** alone is not enough:

~~~text
INCRBY points 10
~~~

Atomic increments prevent lost updates between two concurrent writers, yet **do not stop the same event from running twice**.

A suitable model:

~~~text
Atomic unit:
  Put ledgerEvent E1 IF ABSENT
  Apply +10 to points
  Save outcome for E1
~~~

When the source ledger is authoritative, an idempotent worker can materialize points into a read model and reconcile; you do not always have to mutate the authoritative counter synchronously if the contract allows eventual aggregates.

## 37. Outbox: when the DB commits but publishing the event can fail

A classic bug:

~~~text
1. CreateOrder commits in DB.
2. Publish OrderCreated to broker.
~~~

If the process crashes after 1 and before 2, the order exists yet the event is lost. Publishing before DB commit risks emitting an event for an order that never actually persisted.

A **transactional outbox** stores the event alongside the order in the same transaction:

~~~text
DB transaction:
  Create order
  Save idempotency outcome
  Insert outbox event OrderCreated(eventId=E1)
COMMIT

Outbox relay:
  Read unsent outbox rows
  Publish E1 to broker
  Mark E1 delivered / checkpoint
~~~

The relay may publish `E1` multiple times if an ACK is lost. Therefore, consumers need **inbox/dedup**.

**An outbox does not guarantee the broker receives exactly one physical message.** It ensures **publish intent is never lost after commit**, while downstream consumers tolerate duplicate deliveries.

## 38. Inbox: consumer receiving an event multiple times

A worker handles:

~~~text
OrderCreated(eventId=E1, orderId=order-101)
~~~

The broker delivers `E1`, the worker updates a projection and crashes before ACKing, and the broker redelivers `E1`.

An **inbox record** tracks:

~~~text
consumerName + eventId -> PROCESSING/COMPLETED
~~~

Flow inside one atomic unit when supported by the DB:

~~~text
if inbox[consumer,E1] absent:
    apply projection/update
    insert inbox[consumer,E1] as COMPLETED
commit
~~~

Retries seeing `COMPLETED` in the inbox skip the effect.

If the inbox lives in database A while the projection lives in B, separate writes open a crash window; use a recoverable workflow or reshape the data model to commit in one place. **Keeping an inbox only in Redis as a cache while effects happen in another NoSQL store does not automatically provide an exactly-once effect.**

## 39. Consumer progress and message offsets do not replace event identity

In Kafka or queue systems:

~~~text
partition p3, offset 120: event E1
~~~

An **offset** marks a position in a log, yet:

- The same logical event may be republished at a **new offset**.
- An event can cross multiple topics or consumer groups.
- Events replayed from the source receive new positions.
- Consumer offset commits and database writes often do not share a transaction.

Deduplicating by **logical `eventId` and consumer scope** is therefore clearer for business protection; offsets serve as **processing checkpoints** per protocol.

When using offsets for batching, coordinate **partition owners, source generations, contiguous ranges, and effect/checkpoint commits**. A rebalanced worker can reprocess the same range; fencing and idempotency work together here.

## 40. Webhooks and callbacks from external systems

A payment provider may send:

~~~text
payment.succeeded(eventId=evt-77, paymentIntentId=pi-1001)
~~~

multiple times due to webhook response timeouts.

The receiver should:

1. **Verify signature and origin**—never treat `eventId` as a secret.
2. Check whether `eventId` is unprocessed in that provider's scope.
3. Apply a conditional business transition, e.g., **`PAYMENT_PENDING → PAID`**.
4. Persist the event marker/outcome with the transition or via a recoverable workflow.
5. Return HTTP success once validly processed so the provider stops retrying.
6. If events arrive out of order, use versions, provider lookups, and state machines rather than blindly overwriting status.

**Webhook event IDs and payment intent IDs cover different scopes.** A provider may emit multiple event IDs describing the same payment intent; the business state machine must still prevent applying the effect twice.

## 41. Calling payment providers: reuse the same provider idempotency ID

Suppose your API receives:

~~~text
POST /checkout
Idempotency-Key: checkout-9001
~~~

and the server calls the provider:

~~~text
CapturePayment(
  paymentIntentId=pi-1001,
  idempotencyKey=checkout-9001:capture
)
~~~

On server timeout, retries must use **the same provider-level operation identity**, or query `paymentIntent` status before deciding to resend per the provider's contract.

Never do:

~~~text
Retry checkout
  -> create new paymentIntent
  -> generate new provider idempotency key
  -> capture again
~~~

**The order database transaction does not span the payment provider.** Therefore you need:

- A persisted `paymentIntent`/command record with stable identity.
- An outbox/state machine for dispatching commands.
- Provider idempotency within its supported scope and retention window.
- Provider queries/reconciliation on `UNKNOWN` timeouts.
- Compensation/refunds when workflows partially succeed.

Never claim permanent 100% idempotency if the provider only retains keys for a bounded time window.

## 42. Sagas: each step needs its own idempotency

A checkout flow:

~~~text
CreateOrder -> ReserveInventory -> AuthorizePayment -> ConfirmOrder
~~~

Can be structured as a Saga:

~~~text
SagaId = checkout-9001

Step reserve inventory:
  operationId = checkout-9001:reserve

Step authorize payment:
  operationId = checkout-9001:authorize

Step confirm order:
  operationId = checkout-9001:confirm
~~~

Each step needs:

- Persisted step state and version.
- Recognition of retries for the same step.
- Clear `success` / `final failure` / `UNKNOWN` outcomes.
- Running the next step only when predecessors reach valid states.
- Compensation with its own stable ID for **one compensating intent**, never compensating twice.

**An idempotency key on the inbound HTTP call does not make Saga steps idempotent** if downstream workers generate fresh IDs on service calls.

## 43. Stuck PROCESSING outcomes when a worker dies

A record:

~~~json
{
  "idempotencyKey": "checkout-9001",
  "status": "PROCESSING",
  "owner": "worker-A",
  "generation": 7,
  "leaseExpiresAt": "2026-11-14T09:01:00Z"
}
~~~

Worker A crashes before finishing. If every retry only returns "in progress" forever, the key gets stuck.

A recovery mechanism:

1. Determine worker/lease status from an authoritative source.
2. Once expired, worker B **atomically claims takeover** and increments `generation`.
3. B inspects which steps already committed via markers/resource IDs.
4. B **never assumes** a step without a response definitely never happened.
5. B retries idempotency-protected steps or verifies outcomes.
6. B persists the final result or failed outcome per contract.
7. Any stale writes from old-generation worker A are blocked via **fencing/CAS at the sink** where needed.

**Lease expiration does not cancel pending operations at external providers.** Recovery must check effects that may already have left process A.

## 44. Leases and fencing when two workers race to finish

Timeline:

~~~text
t1  A claims K, generation=7.
t2  A pauses for a long time.
t3  A's lease expires.
t4  B takes over K, generation=8.
t5  B writes final outcome.
t6  A wakes up and writes its stale final outcome.
~~~

If final outcome updates match only `idempotencyKey`, A can overwrite B.

Proper guard:

~~~text
UPDATE idempotency[K]
IF status == PROCESSING
   AND ownerGeneration == incomingGeneration
THEN set COMPLETED, result
~~~

After B takes over, A's generation 7 fails to match. If the effect lives on another resource, that resource also needs **fencing/conditional logic** or a protocol tolerant of stale workers.

Do not confuse **leases used for worker assignment** with **unique constraints blocking duplicate order creation**: if the business effect is guarded at the source, the stale worker will fail create-only even if it keeps running.

## 45. Timeout outcomes at each stage

| Stage | What a timeout can mean | How to react |
|---|---|---|
| Before sending request | Not sent per local evidence | Safe to retry same key |
| After sending to gateway | Unknown if gateway forwarded | Retry same key, preserve intent |
| Waiting for DB commit | Transaction may have committed, response lost | Read marker/order by key |
| Waiting for provider capture | Money may already be captured | Query provider by intent ID; reuse provider key |
| Waiting for broker publish | Event may already be published | Outbox / inbox deduplication |
| Waiting for client HTTP result | Business effect may be complete | Replay saved response |

Never use a `success=false` flag inside `catch(timeout)` to trigger an undo when the effect is uncertain. Wrong compensation can be even more dangerous than retrying.

## 46. Safe client retry rules

Clients should:

1. Generate the idempotency key **once per intent**.
2. Persist the key if the app can be killed, restarted, or go offline.
3. Keep **the same payload semantics** across all attempts for that key.
4. Retry transport/503/429 errors using **deadlines, `Retry-After`, exponential backoff, and jitter**.
5. Never invent a fresh order/payment ID simply because no response arrived.
6. If the server returns `PROCESSING`, use **`GET` operation status** or a documented wait mechanism.
7. If the server returns a fingerprint conflict, stop retrying with the old key and investigate why the request changed.
8. Once `COMPLETED`, display the stored resource ID without replaying the intent.

Pseudocode:

~~~typescript
async function submitCheckout(intent: CheckoutIntent) {
  const key = await getOrCreatePersistedKey(intent.localIntentId);

  return retryWithBackoff(
    async () => {
      const res = await http.post("/v1/orders", intent.payload, {
        headers: { "Idempotency-Key": key }
      });

      if (res.status === 202) {
        return await pollOperationStatus(res.data.operationId);
      }

      return res.data;
    },
    { deadlineMs: 20000, maxAttempts: 5 }
  );
}
~~~

This is pseudocode: real implementations must classify retryable vs. non-retryable errors, cancel on deadline, persist local intents, and protect user data.

## 47. Java: a service contract for representing outcomes

A Java design can separate:

~~~java
public record IdempotencyIdentity(
    String tenantId,
    String operationType,
    String idempotencyKey
) {}

public record IdempotentOutcome(
    String resourceId,
    int httpStatus,
    String responseBodyJson
) {}

public interface IdempotentOperationStore {
    // Contract: atomic create/claim by identity.
    ClaimResult claim(IdempotencyIdentity identity, String fingerprint);

    // Complete only while owner/generation condition remains valid.
    void complete(
        IdempotencyIdentity identity,
        long generation,
        IdempotentOutcome outcome
    );

    StoredOperation find(IdempotencyIdentity identity);
}
~~~

If the store cannot bind **effect and completion** in one atomic unit, this interface alone does not provide enough guarantees. The service needs transactions, a same-partition source, deterministic order IDs, or a Saga recovery protocol.

The value of separating the interface is that MongoDB, DynamoDB, and Cassandra adapters implement atomicity differently, yet **the semantics of `claim`/`complete`** must be specified as a strict technical contract, not just matching method names.

## 48. Java: handling fingerprint conflicts and replays

Orchestration pseudocode:

~~~java
public CreateOrderResponse createOrder(
        AuthenticatedTenant tenant,
        String idempotencyKey,
        CreateOrderRequest request) {

    String fingerprint = canonicalFingerprint(
        "CreateOrder:v1",
        tenant.id(),
        request
    );

    IdempotencyIdentity id = new IdempotencyIdentity(
        tenant.id(),
        "CreateOrder:v1",
        idempotencyKey
    );

    StoredOperation existing = store.find(id);

    if (existing != null) {
        if (!existing.fingerprint().equals(fingerprint)) {
            throw new IdempotencyConflictException();
        }
        if (existing.status() == Status.COMPLETED) {
            return decodeOriginalResponse(existing);
        }
        throw new OperationStillProcessingException();
    }

    // This is NOT sufficient concurrency safety by itself:
    // two threads can still both observe null.
    // Real execution must use a transaction/unique create/claim.
    return atomicCreateOrderAndSaveOutcome(id, fingerprint, request);
}
~~~

This snippet **deliberately** shows read-before-write as only a **fast path**. The single source of truth must live inside **`atomicCreateOrderAndSaveOutcome`**, and duplicate-key/condition-failed errors must transition into **read-and-replay**.

Never present a snippet with separate `find()` and `insert()` calls as handling concurrent retries.

## 49. Do not send emails or publish events inside a retryable transaction callback

Some database drivers automatically retry transaction callbacks on transient conflicts.

Wrong approach:

~~~javascript
await session.withTransaction(async () => {
  await orders.insertOne(order, { session });

  // Wrong: email sits outside the transaction; callback may re-run.
  await emailService.sendOrderConfirmation(order);
});
~~~

If the callback retries or the transaction rolls back, the email can:

- Be sent twice.
- Be sent even though the order never committed.

Better approach:

~~~text
DB transaction:
  insert order
  save idempotency outcome
  insert outbox("OrderConfirmationRequested", eventId)
COMMIT

Relay:
  dispatch event/email per policy, with proper dedup/idempotency
~~~

You must still recognize external email provider limits: if a provider lacks a dedup API and a response is lost, strict exactly-once delivery may be impossible. Use best-effort suppression and clear UX handling.

## 50. Same-key contention needs a bounded waiting strategy

If request A is `PROCESSING` and request B arrives with the same key:

**Option 1 — Bounded short wait**

~~~text
B waits on A up to a small deadline.
If A commits -> replay.
If still PROCESSING -> 202 + status URL.
~~~

**Option 2 — Immediate response**

~~~text
B -> 202 Accepted
operationId = checkout-9001
pollAfterMs = 1000
~~~

**Option 3 — In-progress conflict**

~~~text
B -> 409 Conflict
error = OPERATION_IN_PROGRESS
Retry-After = ...
~~~

No single option fits every API. What matters is **never running the same effect twice** and preventing 1,000 concurrent retries for the same key from spawning a mob of workers.

If an API chooses to wait, enforce **waiter caps, timeout budgets, and cancellation**. Client disconnection must never roll back transaction A once it has committed.

## 51. Distinguishing legitimate duplicates from key abuse

A system can write audit logs:

~~~json
{
  "tenantId": "shop-a",
  "operationType": "CreateOrder:v1",
  "idempotencyKeyHash": "hash-of-key",
  "attemptId": "req-b",
  "requestFingerprint": "sha256:...",
  "matchedExisting": true,
  "action": "REPLAY_STORED_RESPONSE"
}
~~~

Events to distinguish:

- **`REPLAY_SAME_REQUEST`:** valid retry.
- **`CONFLICT_DIFFERENT_PAYLOAD`:** improper key reuse.
- **`IN_PROGRESS_DUPLICATE`:** aggressive client or slow service.
- **`UNKNOWN_RESULT`:** server commit status uncertain.
- **`EXPIRED_KEY_REUSE`:** replay past retention.
- **`CROSS_TENANT_LOOKUP_DENIED`:** client attempting unauthorized scope access.

Never log raw `Authorization` headers, secret keys, or payment details. A spike in conflicts often signals a buggy client key generator rather than an immediate attack.

## 52. Preventing duplicates across multiple datacenters

If the same key `K` hits Region A and Region B during a WAN split:

~~~text
Region A:
  K absent -> create order-101 -> ACK

Region B:
  K absent -> create order-102 -> ACK
~~~

If idempotency stores sync **eventually** across regions, both can claim `K`.

To guarantee **immediate global uniqueness**, design with:

- A **home region/owner** per logical key.
- A conditional/transactional service with **cross-region consistency guarantees**.
- Namespace/identity partitioning so independent requests never collide on the same key.
- Rejecting or holding requests lacking authority during a WAN split.
- Or declaring outcomes **provisional** locally and resolving conflicts afterward—never calling that global exactly-once.

Merely using DynamoDB, MongoDB, or Cassandra **is not enough** to claim global idempotency: verify your actual replication topology and read/write modes.

## 53. Sharding and uniqueness scope in NoSQL

An idempotency key must be stored and checked within a **consistency domain capable of enforcing uniqueness**.

Example:

~~~text
Logical key:
  tenantId + operationType + idempotencyKey

Partition key:
  hash(tenantId, operationType, idempotencyKey)
~~~

If duplicate attempts for one logical key route to **two different physical shards** because a client used a stale shard map, you need a **routing/migration protocol** preventing both from committing recognized records.

Specifically:

- Unique indices may impose constraints on the shard key.
- Same-partition CAS does not automatically protect side effects on another partition.
- Cross-shard transactions may add latency or face limits.
- Mutating a cached routing key mid-retry can send lookups to the wrong shard.
- **Deterministic resource IDs** can reduce extra lookups.

Never let routing or shard migrations silently alter a client's idempotency identity.

## 54. TTL and pruning duplicate records in multi-step workflows

Suppose:

~~~text
Idempotency record TTL = 24 hours.
Payment provider dedup key retention = 72 hours.
Queue can replay after 7 days.
~~~

On day three, the application's idempotency marker is gone, yet the old message can still redeliver. A workflow lacking long-term business identity could create a new order.

Design retention across **the entire chain**:

~~~text
Client retry horizon
  + queue redelivery/replay horizon
  + provider reconciliation horizon
  + disaster recovery replay horizon
  + source data lifecycle
~~~

Not every marker needs to store bulky payloads; keep a **small tombstone/identity** longer than the saved response. If the archived outcome is gone, the server can return **`operation expired, please query order by stable business ID`** rather than blindly re-executing the effect.

## 55. Outcome records can act as a read model, yet the source must be clear

Some systems store:

~~~text
IdempotencyKey -> resourceId, status, response
~~~

in a Redis cache to cut latency. If Redis drops the entry while the authoritative order lives in MongoDB, a retry might miss the marker.

Solution:

~~~text
Fast path:
  Redis -> replay cache on valid hit

Miss path:
  NoSQL authoritative business key/operation record
  -> read original result
  -> refresh Redis cache
~~~

**A cache miss does not prove the operation never ran.** Only a trustworthy authoritative uniqueness store/ledger may authorize creating a new record.

For response caches, consider invalidation, encryption, tenant scoping, and schema versions. When deploying a new app version, older saved responses may need backward-compatible deserialization or migration.

## 56. Testing via operation histories

A solid test records:

~~~text
invoke A: CreateOrder K=P
invoke B: CreateOrder K=P
response A: 201 order-101
response B: 201 order-101
database: exactly one authoritative order for K
~~~

This history satisfies the replay contract.

An invalid history:

~~~text
invoke A: CreateOrder K=P
invoke B: CreateOrder K=P
response A: 201 order-101
response B: 201 order-102
database: both order-101 and order-102 exist
~~~

**Checking responses alone is insufficient**: the server could return the same `orderId` twice while sending two emails or capturing money twice. Verify all **real business effects**.

## 57. Failure and recovery matrix

| Injected fault | Risk | Desired outcome |
|---|---|---|
| Response lost after commit | Client retry creates a second record | Replay same resource/result |
| Two same-key requests concurrently | Check-then-insert race | At most one valid commit |
| Same key, different payload | Attaches two intents to one key | Conflict; no second effect |
| Crash after marker, before effect | Stuck `PROCESSING` | Recover or roll back deterministically |
| Crash after effect, before completion | Retry re-applies effect | Transaction or verify/reconcile |
| Driver retries TX callback | External side effect fires twice | Never call provider in callback; use outbox |
| Worker lease expires, old worker wakes | Overwrites newer result | CAS/fencing at sink |
| Provider response timeout | Double charge | Stable provider key, status lookup |
| Broker redelivers event | Projection/counter double-increments | Inbox/ledger/conditional effect |
| Idempotency cache evicted | Cache miss creates new order | Authoritative lookup |
| Marker TTL expires before queue replay | Old event creates new entity | Retention / business uniqueness |
| Two regions partitioned | Same key created in both regions | Global authority or adjusted contract |
| Restore DB/counter from old backup | Newer markers lost | Reconcile identity and history |
| Out-of-order events | State regression | Version/state-machine guards |

Run tests against **isolated data and authorized fault injection**, recording initial state, operations, crash/timeout points, API outputs, and business invariants.

## 58. Essential metrics and logs

| Metric | Meaning |
|---|---|
| **`idempotency_key_new_total`** | New intents claimed |
| **`idempotency_replay_total`** | Retries served saved responses |
| **`idempotency_payload_conflict_total`** | Keys reused with mismatched payloads |
| **`idempotency_processing_age`** | Operations stuck in `PROCESSING` |
| **`idempotency_takeover_total`** | Recoveries after owner lease expiry |
| **`unknown_outcome_total`** | Unverified commit/provider outcomes |
| **`unique_constraint_conflict_total`** | Contention on create-only/business identities |
| **`duplicate_business_effect_detected`** | Detected duplicate orders/payments/counters |
| **`outbox_backlog_age`** | Unpublished events |
| **`inbox_dedup_total`** | Already-processed messages redelivered |
| **`provider_reconciliation_lag`** | Time waiting to verify external results |
| **`retry_attempts_per_intent`** | Detects retry storms or client bugs |
| **`retention_expired_replay_total`** | Retries arriving past retention horizon |

Avoid putting raw `idempotencyKey` or `orderId` into high-cardinality metric labels. In tracing, store **hashed keys or operation IDs** with access control and retention policies.

## 59. Pre-implementation design checklist

An idempotent API must answer:

1. **What is the logical operation?** One checkout, one payment capture, one event, or one state transition?
2. **Who generates the key?** Client or server, and how is it persisted across app restarts?
3. **What is the uniqueness scope** across tenant/account, operation type, and API version?
4. **What are the payload fingerprint** canonicalization and conflict rules?
5. **Where does the authoritative marker/outcome live?**
6. **Which steps are atomic** with the effect and saved response?
7. **Does business uniqueness** require a separate key from the idempotency key?
8. **How are concurrent same-key attempts** handled (wait, 202, or 409)?
9. **How is stale `PROCESSING`** taken over and reconciled?
10. **How are final failures, retryable failures, and unknown outcomes** distinguished?
11. **What does the saved response** keep (status/body, retention, zero PII/secrets)?
12. **Does retention** cover retries, queue replays, and DR, or are tombstones needed?
13. **Do outboxes/inboxes** protect async events?
14. **Do external providers** offer idempotency keys and verification APIs?
15. **Does multi-region/shard consistency** enforce uniqueness per contract?
16. **Are authentication and authorization** checked before replaying?
17. **Do metrics and fault tests** verify single-effect invariants and consistent responses?

Writing "this API supports `Idempotency-Key`" in docs is never enough. Specify **where it is guaranteed and for how long**.

## 60. Decision flowchart for applying idempotency

~~~mermaid
flowchart TD
    A["Can a logical intent be resent?"] --> B{"Is repeating the effect safe?"}
    B -->|"No"| C["Choose a stable idempotency identity"]
    B -->|"Yes for final state"| D["Check external side effects/responses"]
    D --> C
    C --> E["Fingerprint + tenant/operation scope"]
    E --> F{"Effect and marker share an atomic unit?"}
    F -->|"Yes"| G["Transaction / conditional create + saved result"]
    F -->|"No"| H["Saga/ledger/outbox + recoverable state"]
    G --> I["Concurrent requests: replay or in progress"]
    H --> I
    I --> J["TTL/replay horizon + business uniqueness"]
    J --> K["Timeout UNKNOWN + provider verification"]
    K --> L["Fault tests and reconciliation"]
~~~

Practical workflow:

1. Declare business intent, resource keys, and desired outcomes.
2. Define identity/fingerprints and key-reuse policies.
3. Choose the NoSQL model and realistic uniqueness scope.
4. Combine effect, dedup marker, and result in one atomic unit where feasible.
5. Where infeasible, design recoverable workflows with stable per-step IDs.
6. Specify behavior for concurrent calls, stuck processing, and `UNKNOWN`.
7. Separate original responses from current resource state if needed.
8. Use outboxes/inboxes and provider idempotency for non-DB side effects.
9. Set retention covering all replays, plus business keys for long-term deduplication.
10. Test concurrency, post-commit timeouts, failovers, replays, and multi-region splits.
11. Monitor replays, conflicts, stale jobs, and invariant violations.
12. Write reconciliation runbooks for mismatches between processing metadata and business resources.

## 61. Common misconceptions

| Misconception | Why it is wrong | Correct approach |
|---|---|---|
| "Client timeout means server didn't run" | Commit may succeed before response is lost | `UNKNOWN`; retry same key / verify |
| "POST isn't idempotent so it can't retry" | Application-level intent keys can be defined | Key + atomic outcome |
| "Identical payload always means same intent" | User may intentionally buy twice | Stable intent ID, never dedup by payload alone |
| "Every request ID is an idempotency key" | Gateways mint new request IDs per attempt | Key tied to logical intent |
| "Any random key suffices" | Lacks uniqueness / atomic effect | Unique index / conditional operation |
| "Seeing the key in cache means finished" | Marker may be `PROCESSING` or stale | State machine / recovery |
| "`findOne` before `insertOne` prevents races" | Two threads both see absent | Atomic unique / create / transaction |
| "Writing marker before effect is always safe" | Crash can drop the effect | Transaction or recoverable workflow |
| "Writing marker after effect is safe" | Crash creates effect without marker | Bind atomically / reconcile |
| "Only the key is needed, not a fingerprint" | Key reused with altered payload slips by | Canonical request fingerprint |
| "Unique business key suffices for API replay" | May not know original response | Store resource/outcome per intent |
| "Idempotency key stops two guests claiming one seat" | Two guests use two different keys | Seat-level conditional claim |
| "Atomic `INCR` is idempotent" | Retries still increment multiple times | Event markers / ledger |
| "`QUORUM` automatically prevents duplicates" | Does not replace create-only / CAS | LWT / transactions / unique authority |
| "Redis `SET NX` protects orders in another DB" | No cross-system atomicity | DB uniqueness / protocol |
| "DynamoDB `ClientRequestToken` replaces permanent markers" | Bounded scope and time window | Persisted business-level identity |
| "Transaction callbacks execute only once" | Drivers may retry callbacks | Never call providers/email directly inside |
| "Outbox guarantees broker delivers one event" | Relay may republish | Consumer inbox / dedup |
| "Kafka offset always equals `eventId`" | Replays and logs get new offsets | Logical event identity |
| "Idempotency key stops external double charges" | Providers have their own policies | Provider key + verify / reconcile |
| "Worker tokens/fencing replace idempotency" | Same worker can still retry an effect | Per-step operation IDs |
| "If marker TTL expires, the intent is dead" | Offline clients / long queue replays | Retention / business uniqueness |
| "Cache miss means never processed" | Caches can evict or lose data | Authoritative lookup |
| "Two eventual regions enforce global uniqueness" | WAN split allows two local claims | Home owner / coordination |
| "Replaying original response always matches current state" | Resource may have evolved | Separate `POST` outcome from `GET` state |
| "Caching every 500 error is safe" | Masks `UNKNOWN` or transient failures | Failure classification |
| "Returning the same `orderId` is enough" | Other side effects may repeat | Verify payments/outbox/emails |
| "Passing one test run guarantees no duplicates" | Races/failovers/restores can be rare | Concurrency and fault histories |

## 62. Practice exercises

### Exercise 1 — Timeout after commit

The server creates `order-101` and commits, HTTP 201 is lost, and the client retries with key `K`. Draw the timeline and explain why the client cannot conclude the first request never executed.

### Exercise 2 — Distinguish three IDs

Given two HTTP attempts of one checkout, assign request ID, trace ID, idempotency key, and order ID; mark which must stay stable across retries.

### Exercise 3 — Wrong fresh key

A mobile SDK generates a new UUID inside every `catch(timeout)`. Design how to persist logical intent IDs across app restarts and reconnects so one checkout never creates two orders.

### Exercise 4 — Payload conflict

A client sends key `K` with `cart-77`, then sends the same `K` with `cart-88`. Design the fingerprint, error code, and logging fields to avoid returning the wrong saved response.

### Exercise 5 — Canonical JSON

Two payloads contain the same fields in different JSON order. Propose deterministic canonicalization, strip `traceId`, and give an example of a field you must never strip if it affects money or quantity.

### Exercise 6 — Tenant scoping

Tenants A and B both send `Idempotency-Key=checkout-9001`. Design the unique key and authorization checks so A can never receive B's order.

### Exercise 7 — Check-then-insert race

Two threads both read "key `K` absent," then each creates a different order. Draw the history and explain why writing a unique marker **after** creating the order is insufficient.

### Exercise 8 — Crash matrix

A workflow writes a `PROCESSING` marker, creates an order, and sets `COMPLETED`. List the consequences of crashing between each step and select an appropriate transaction or recovery protocol.

### Exercise 9 — Saved responses

An order was created in `PENDING_PAYMENT`, and an hour later became `PAID`. Should the API replay the original response or current state? Write contracts for `POST /orders` and `GET /orders/{id}`.

### Exercise 10 — HTTP statuses

Specify behavior for `NEW`, `PROCESSING`, `COMPLETED`, fingerprint mismatch, and `UNKNOWN` commit, including status codes, response bodies/operation URLs, and `Retry-After` where appropriate.

### Exercise 11 — MongoDB unique indices

Design `idempotencyRecords` with `unique(tenantId, operationType, idempotencyKey)` and `orders` with `unique(tenantId, checkoutId)`. Explain shard-key considerations if the collections are sharded.

### Exercise 12 — MongoDB transaction

Write transaction pseudocode creating an order, storing a `COMPLETED` marker, and saving a 201 response. When the marker hits a duplicate in a second transaction, how do you prevent committing a duplicate order?

### Exercise 13 — Retryable transaction callback

A MongoDB transaction callback calls `emailService.send` before commit. Analyze how driver callback retries cause duplicate emails, and design an outbox alternative.

### Exercise 14 — DynamoDB conditional Put

Design an order item with `PK` derived from `tenantId + checkoutId`, using `attribute_not_exists` for create-only and replaying responses from the same item.

### Exercise 15 — DynamoDB `TransactWriteItems`

Marker and order sit in two items. Write two conditional `Put` actions in one transaction. Why shouldn't you design `Put` + `Update` targeting **the exact same item** in one `TransactWriteItems`?

### Exercise 16 — DynamoDB `ClientRequestToken`

Explain the difference between idempotency within the transactional API's token window and a logical checkout identity that must stay valid across days of mobile offline time.

### Exercise 17 — Cassandra `IF NOT EXISTS`

Create table `orders_by_checkout` keyed by `(tenantId, checkoutId)`, write `INSERT ... IF NOT EXISTS`, and describe handling `[applied]=false` via fingerprints and saved outcomes.

### Exercise 18 — Cassandra `QUORUM`

Why does `SELECT QUORUM` followed by `INSERT` fail to guarantee single creation under concurrent requests? State when LWT or another authority is required.

### Exercise 19 — Redis markers

A worker runs `SET idem:K PROCESSING NX EX` and then creates an order in another database. The worker crashes at three different points. Explain why `SET NX` does not make two systems an atomic transaction.

### Exercise 20 — Counters

Event `E1` adds +10 loyalty points and is redelivered twice by the broker. Design an `eventId` ledger and atomic effect/marker so points do not climb by +20.

### Exercise 21 — Business uniqueness vs. idempotency

Alice and Bob compete for seat `A12` using two different idempotency keys. Design the guard preventing double reservation; then explain what Alice must receive when retrying her old key.

### Exercise 22 — Stale `PROCESSING`

A claims key `K` and pauses past its lease; B takes over and writes the result; A wakes up. Propose a generation guard/fencing preventing A from overwriting B's outcome.

### Exercise 23 — Checkout Saga

`CreateOrder`, `ReserveInventory`, `AuthorizePayment`, and `ConfirmOrder` run across separate services. Assign stable `operationId`s per step and describe retry/compensation when payment outcome is `UNKNOWN`.

### Exercise 24 — Outbox/inbox

A relay publishes `OrderCreated` and crashes before marking delivered. The broker delivers the event twice. Design an inbox key `(consumer, eventId)` in a transaction with the projection, and show why an outbox is insufficient without consumer deduplication.

### Exercise 25 — Webhooks

A payment provider sends `payment.succeeded` with the same `eventId` three times plus a second event for the same `paymentIntent`. Propose event-level dedup and `paymentIntent`-level state machines.

### Exercise 26 — Multi-region

Two regions lose WAN connectivity and both process key `K` against local eventual stores. Both create orders and ACK. Propose home ownership/coordination or contract changes, explaining the trade-off between availability and global uniqueness.

### Exercise 27 — TTL and offline clients

Idempotency markers live one day, yet mobile clients can retry after three days. Propose retention/tombstones/business unique keys and how the API responds once saved responses expire.

### Exercise 28 — Response cache vs. authority

Redis loses its idempotency cache while MongoDB holds the committed order. Design the cache-miss path so missing Redis markers never trigger duplicate creation.

### Exercise 29 — Hunting duplicate effects

An API consistently replays the same `orderId` yet occasionally sends two emails and deducts inventory twice. Pinpoint where outboxes, operation IDs, conditional inventory updates, and consumer dedup belong.

### Exercise 30 — Fault injection

Write a test plan injecting concurrent duplicates, post-commit timeouts, crashes after markers, provider timeouts, broker redeliveries, TTL expiration, region partitions, and backup restores. For each, specify **invariants, expected outcomes, and verification evidence**.

### Exercise 31 — Complete endpoint design

Design:

~~~text
POST /v1/orders
Idempotency-Key: ...
~~~

covering:

1. Identity scoping by tenant/user/operation.
2. Canonical payload fingerprinting and conflict codes.
3. NoSQL data model and indices/conditional writes.
4. Atomicity scope across order + marker + saved response.
5. Concurrent duplicate attempts and `PROCESSING` policies.
6. Mobile unknown-outcome retries.
7. Outbox/inbox, payment providers, and idempotent Saga steps.
8. TTL, business uniqueness, and data deletion.
9. Multi-region/failover behavior.
10. Metrics, security, fault tests, and reconciliation.

**Do not answer simply "use UUIDs and store in Redis"**: prove that effects at the authoritative store apply the exact permitted number of times under retries and failures.

---

**Conclusion:** In distributed NoSQL systems, a request can **commit while its response is lost**. Retries are essential for recovering user experience, yet if each attempt looks like a new intent, the system can create **duplicate orders, reservations, payments, or counter effects**. An **idempotency key** must stay stable per logical intent, carry **tenant/operation scope**, match a **request fingerprint**, and resolve to a **stored outcome** so retries receive the exact same result. What matters most is not the HTTP header, but the **atomicity or recovery protocol** linking **unique markers, business effects, and saved responses**. MongoDB transactions/unique indices, DynamoDB conditional Puts/transactions, Cassandra LWTs, and Redis atomic commands each have different guarantee boundaries; never substitute a cache or a check-then-insert for an authoritative uniqueness source. For asynchronous workflows, combine **outboxes/inboxes, stable step IDs, provider idempotency, `UNKNOWN` states, takeover leases/fencing, retention, and reconciliation**. A trustworthy system does not promise the network will never deliver duplicates; it is engineered so **the same intent can be resent repeatedly without corrupting business state while still returning deterministic outcomes to users**.
