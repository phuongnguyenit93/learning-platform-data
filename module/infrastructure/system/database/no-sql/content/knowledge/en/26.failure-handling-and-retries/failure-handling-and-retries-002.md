# Timeouts and Unknown Write Outcomes

## 1. Opening scenario: the client reports an error, yet the order was created

Suppose a Java application receives a request:

```http
POST /orders
Idempotency-Key: ORDER-T01-R100
Content-Type: application/json

{
  "sku": "P100",
  "quantity": 2
}
```

The API writes an order to the NoSQL database. The server executes the write successfully, but the response from the database does not reach the application before the deadline. The application returns a timeout error to the user.

The user clicks **Place Order** again. If the API treats the timeout as "the order was not created" and sends a create command with a new ID, two orders can appear for the same purchase intent.

```mermaid
sequenceDiagram
    participant U as User
    participant API as Order API
    participant DB as NoSQL Database
    U->>API: POST CreateOrder (R100)
    API->>DB: Insert Order O1001
    DB->>DB: Commit O1001
    DB--xAPI: Response lost
    API-->>U: Timeout / unknown outcome
    U->>API: Retry same purchase intent
    API->>DB: Insert Order O1002
    DB-->>API: Success
    API-->>U: Order O1002
    Note over DB: Both O1001 and O1002 may exist
```

The key takeaway: **a timeout is what the client observes, not proof that the database did not write**. The business outcome may have already completed, be in progress, never have started, or have been rejected. Without a mechanism to identify the operation and look up its outcome, the application cannot infer which case happened from a timeout exception alone.

This lesson focuses on **distributed failures and retries** in NoSQL, especially the scenario of an *ambiguous write outcome* or *unknown commit result*: **not knowing for certain whether a write operation succeeded or not**.

## 2. Learning objectives

After this lesson, you will be able to:

1. Distinguish **request timeouts**, **write concern timeouts**, **transaction commit timeouts**, **confirmed conflicts**, and **unknown-outcome errors**.
2. Draw a timeline proving an ACK can be lost after the database commits.
3. Understand why "re-reading and not seeing the record" does not necessarily prove the initial write failed.
4. Design a fixed **operation ID/idempotency key** for a business intent.
5. Use **conditional inserts, unique constraints, CAS, and transactions** according to the actual atomicity scope of NoSQL.
6. Separate request idempotency from the idempotency of each side effect.
7. Handle retries, deadlines, backoff, failover, and outcomes that remain `UNKNOWN`.
8. Design APIs returning `PENDING`, `COMPLETED`, and `REJECTED` statuses instead of falsely reporting that a timeout equals failure.
9. Analyze MongoDB, DynamoDB, Cassandra, Redis, and event/queue systems according to their specific guarantees.
10. Test failures at the right points in time and observe them with logs, metrics, and tracing.

## 3. Three places where timeouts can occur

A distributed request typically traverses multiple layers:

```text
User
  -> HTTP client / mobile app
  -> Gateway
  -> Application service
  -> NoSQL driver / connection pool
  -> DB coordinator / primary
  -> Replicas / transaction participants
```

Each layer can have its own deadline:

| Origin | Client observation | What cannot be inferred |
| --- | --- | --- |
| HTTP client timeout | Did not receive API response in time | The API may still be writing |
| Gateway timeout | Proxy stopped waiting for backend | The backend may have committed |
| Application deadline | Service stopped waiting for DB | The database may still be processing |
| Driver socket/read timeout | Did not receive DB response | The request may have reached the server and committed |
| Server write concern timeout | Required ACK condition not met within deadline | The change may have been applied on some nodes |
| Transaction commit result unknown | Commit outcome cannot be determined | The transaction may have committed |
| Message broker ACK timeout | Producer/consumer sees no ACK | The message may have been written or processed |

**The same word "timeout" carries different meanings at each layer.** A driver that knows for certain it sent zero bytes has more information than one that sent the request and lost the connection while waiting for a response.

### 3.1. A timeout is not a rollback

If an HTTP client stops waiting at second 1, the server may continue and finish at second 2. Cancelling a Java `Future` does not implicitly cancel the database transaction either.

If the database already committed, calling `cancel()` on the client does not undo the change. Undoing requires a purpose-built operation, such as cancelling a reservation under appropriate state conditions.

### 3.2. Timeouts and exceptions are not equivalent

Examples:

```text
Condition failed (CAS):   Known that this operation was not applied
Duplicate unique key:    Known that insert was blocked; inspect existing record
Network timeout:         Unknown whether the request was applied
Write concern timeout:   Insufficient acknowledgments per policy within deadline
Validation error pre-send: Known that DB was not called
```

The program should classify by the **exact API/driver contract**, rather than catching `Exception` and returning "write failed."

## 4. Timeline: ACK lost after commit

A valid execution history:

```text
t0  API sends Write R100 to primary
t1  Primary receives request
t2  Engine checks conditions and writes change
t3  Engine commits per relevant policy
t4  Database sends SUCCESS response
t5  Network drops response / client deadline expired
t6  API observes TIMEOUT
```

At `t6`, **the database committed, yet the API never received that information**.

Another history:

```text
t0  API opens connection
t1  Request is blocked before reaching DB
t2  API observes TIMEOUT
```

In the second history, no write occurred.

Both histories can produce **the exact same timeout message** at the client, yet demand two different conclusions. Because the client cannot observe steps hidden behind the network, it cannot generally infer the outcome from the exception.

### 4.1. Diagram of the three possibilities

```mermaid
flowchart TD
    A["Client sends write"] --> B{"Reached database?"}
    B -->|No| C["Not applied"]
    B -->|Yes| D{"Committed?"}
    D -->|No| E["May be processing / rejected"]
    D -->|Yes| F["Committed"]
    C --> T["Client may see timeout"]
    E --> T
    F --> G{"ACK reached client?"}
    G -->|No| T
    G -->|Yes| H["Client sees success"]
```

Conclusion: **a timeout describes the client's observational state**, not the server's final state.

## 5. Distinguishing submitted, accepted, applied, committed, and acknowledged

Terms often used interchangeably must be separated:

| State / milestone | Conceptual meaning |
| --- | --- |
| **Submitted** | Client attempted to send the request |
| **Received** | Server received the request |
| **Accepted** | System agreed to accept it for processing, not necessarily completed |
| **Applied** | Engine applied the change within some scope |
| **Committed** | Change reached a commit decision per protocol/transaction |
| **Replicated** | Some replicas received or applied it, depending on semantics |
| **Durable** | Capable of surviving the guaranteed failure modes |
| **Acknowledged** | Client received a response about the operation |
| **Visible** | A specific read path can observe the change |
| **Published** | Change reached another event/index/read model |

A write where the client sees `success` carries a specific meaning defined by **write concern/consistency level**. Do not assume it is already:

- Present on every replica.
- Present in search/GSI/cache.
- Fsync'd to every disk.
- Backed up / covered by PITR.
- Processed by a downstream consumer.

In this lesson, `committed` always ties to the **actual database and operation contract**, not merely a status column named by the application.

## 6. Why merely increasing timeouts does not solve the root problem

Raising a timeout from 500 ms to 5 seconds can reduce client timeouts under normal conditions. However, it cannot eliminate:

- Network disconnection after commit.
- Process crash before sending ACK.
- Failover while the client is waiting.
- Gateway closing the connection.
- Mobile device losing signal.
- Silent driver retries.
- Broker redelivery.
- A request exceeding the 5-second deadline.
- Client clicking submit again after an app restart.

No finite timeout can ever prove "if success was not received, commit definitely did not happen."

### 6.1. Asynchronous model

Without reliable upper bounds on message delivery time, a node cannot tell from silence alone whether a peer:

- Died.
- Is processing very slowly.
- Committed, but its ACK has not arrived yet.
- Never received the request.

Therefore, systems need **state-recovery mechanisms**, not just a larger timeout number.

### 6.2. Deadlines are still necessary

Timeouts remain useful for protecting resources, latency SLOs, and user experience. The mistake is treating them as **proof of outcome**.

A proper design combines all four:

1. Deadlines so nothing waits forever.
2. Operation IDs to recognize the same intent.
3. Atomic/conditional protocols to prevent duplicate side effects.
4. Lookup/reconciliation to verify uncertain outcomes.

## 7. Certain outcomes vs. uncertain outcomes

Classify by certainty level:

| Outcome type | Example | Typical action |
| --- | --- | --- |
| **Known success** | DB returns success ACK per policy | Return recorded result |
| **Known business rejection** | Condition unmet, insufficient stock | Return business rejection |
| **Known duplicate** | Unique key already exists | Look up prior operation and compare payload |
| **Known validation failure** | Invalid input before calling DB | Return validation error |
| **Known transaction abort** | Engine confirms transaction was aborted | Handle/retry by error type |
| **Unknown write outcome** | Socket timeout after sending | Do not record success or failed on your own |
| **Unknown commit outcome** | Error while awaiting commit result | Verify/retry commit per contract |
| **Known accepted, processing pending** | Job durably saved, downstream unfinished | Return `PENDING` status |
| **Stale read after write** | Replica/index not yet updated | Read authoritative/min revision or wait |

A "known failure" error is only trustworthy if the **API genuinely guarantees the operation was not applied**. For example, an application-layer exception may not hold that guarantee if it happened after a database request was already dispatched.

## 8. An operation state model

Design a record tracking one business intent:

```json
{
  "tenantId": "T01",
  "operationId": "R100",
  "operationType": "RESERVE_STOCK",
  "requestHash": "sha256-of-canonical-payload",
  "status": "PENDING",
  "resourceId": "RES100",
  "version": 1,
  "createdAt": "2026-11-14T09:00:00Z",
  "updatedAt": "2026-11-14T09:00:00Z"
}
```

A state machine can be used:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PENDING
    PENDING --> COMPLETED
    PENDING --> REJECTED
    PENDING --> NEEDS_RECONCILIATION
    NEEDS_RECONCILIATION --> COMPLETED
    NEEDS_RECONCILIATION --> REJECTED
    COMPLETED --> [*]
    REJECTED --> [*]
```

**Important note:** `UNKNOWN` is typically a **client-side observational state**. Do not immediately write `FAILED` into the authoritative store just because the client timed out. The source record can stay `PENDING` or `NEEDS_RECONCILIATION` until decisive evidence arrives.

### 8.1. Terminal states

- `COMPLETED`: business effect confirmed completed.
- `REJECTED`: confirmed not executed for a business reason.
- `CANCELLED`: can be another business state, typically only after a successful cancel command.

Never transition `PENDING -> REJECTED` just because a UI deadline expired. An active worker may finish after the deadline and contradict the status you just announced.

### 8.2. Conflicts from an old worker

If a job times out and a new worker takes over, the old worker may wake back up. You may need:

- Version/CAS on the operation record.
- Owner epoch/fencing token.
- Lease with a deadline.
- Idempotent effects at the source.
- Rules governing who can transition terminal states.

An expired lease does not automatically guarantee the old worker stopped writing. The protected resource must reject stale operations if that matters.

## 9. Why "re-reading and not finding the record" does not prove no write occurred

Suppose an Order creation request times out. The API immediately queries a secondary:

```text
Write O1001 -> primary, outcome unknown
Read O1001 -> secondary, returns NOT_FOUND
```

A secondary may lag behind. `NOT_FOUND` on a secondary is **not absolute proof** that the primary did not commit.

The same applies to:

- Asynchronously updated DynamoDB GSIs.
- Unrefreshed Elasticsearch/OpenSearch indices.
- Caches holding a `NOT_FOUND` entry.
- Lagging materialized views/CDC consumers.
- Unconverged global tables/cross-region replicas.
- A read query using the wrong key or tenant filter.
- A committing transaction not yet visible at that read level.

### 9.1. Negative evidence requires strong conditions

To rely on a "not found" result, you must specify:

1. **Which authoritative source was read?**
2. **Which read concern/consistency level was used?**
3. **Was a session/minimum revision used?**
4. **Has the original operation definitely finished?**
5. **Could a pending request still commit after the read?**
6. **Are any failover or rollback policies involved?**
7. **Could the record have been TTL-expired, deleted, or moved across shards?**

Even a strong read at time `t` cannot prove **an in-flight write will not commit at time `t+1`**.

### 9.2. What should "not found" lead to?

When evidence is insufficient:

- Keep the operation in `UNKNOWN/PENDING`.
- Retry **the same operation identity** via an atomic/idempotent operation.
- Or wait/reconcile within a bounded deadline.
- Never generate a new order/transaction ID for the same intent.
- Never return a "confirmed failed" verdict when it cannot be proven.

## 10. Idempotency is the core mechanism

An idempotent operation by contract satisfies:

> Re-executing the same **business intent** creates no additional business effects beyond the first execution.

Conceptual statement:

\[
f(f(x)) = f(x)
\]

However, do not oversimplify this into assuming **every HTTP call returns byte-for-byte identical output** or that **every idempotency mechanism automatically delivers end-to-end exactly-once semantics**.

### 10.1. Example: state PUT vs. operation POST

Setting the same value:

```http
PUT /users/U01/settings/theme

{"theme":"dark"}
```

can be idempotent in final state if the API implements proper semantics.

Whereas:

```http
POST /wallets/U01/withdrawals

{"amount":100000}
```

is not inherently idempotent. Sending it twice can create two withdrawals.

Adding an idempotency key backed by appropriate storage and an atomic protocol enables recognizing retries of the same withdrawal.

### 10.2. Idempotency vs. CAS

- **Idempotency:** resending the same request `R100` does not apply the effect twice.
- **CAS/conditional write:** two distinct requests `R100` and `R101` contend for state, and an update applies only if the current condition still holds.

Inventory example:

```text
R100: reserve 3
R100 retry: do not reserve another 3

R101: reserve 4
```

Two distinct operation IDs must still compete under `available >= quantity`.

### 10.3. Idempotency vs. time-window deduplication

A TTL cache remembering request IDs for 5 minutes prevents duplicates **for 5 minutes**, yet a request resent after 10 minutes can trigger a new effect if the source still allows it. Token retention must match the business operation lifecycle and realistic retry/delay windows.

## 11. Designing properly scoped idempotency keys

A good key has these properties:

- **Stable:** retries reuse the old key, even across restarts/app reconnects.
- **Sufficiently unique** per business intent.
- **Never reused** for a different intent.
- **Scoped by tenant and operation type** to prevent cross-scope collisions.
- **Not an auth secret**; never use the key to grant permissions.
- **Stored with durability** matching business needs.
- **Validated alongside the payload** to detect one key carrying two different payloads.

Example:

```text
scope = (tenantId, operationType, idempotencyKey)

requestHash = SHA-256(canonicalBusinessPayload)
```

When receiving the same key again:

| Key | Payload hash | Behavior |
| --- | --- | --- |
| Never seen | Any valid | Attempt to create operation per atomic rule |
| Exists | Same | Return prior outcome or `PENDING` |
| Exists | Different | Reject `IDEMPOTENCY_KEY_REUSED` |
| Exists and pending | Same | Do not create a second operation; look up/wait |
| Retention expired | Record gone | Need clear policy to avoid accidental double effects |

### 11.1. Client-generated or server-generated key?

Both can work:

- The client can generate a UUID/ULID for a **single purchase click** and preserve it across retries.
- The server can issue an operation ID via an intent-creation step before executing the effect.

What matters: **never generate a new key on each retry**.

### 11.2. Payload canonicalization

Hashing the same logical payload requires consistent rules:

```json
{"sku":"P100","quantity":2}
```

and:

```json
{"quantity":2,"sku":"P100"}
```

mean the same thing despite different JSON key ordering. Canonicalize business fields against a fixed schema before hashing. Exclude meaningless volatile fields like trace IDs or retry timestamps from the request hash if they do not alter intent.

### 11.3. Never let one key expose another tenant's payload

Every idempotency lookup must verify tenant and authentication context. Never return tenant A's order data to tenant B just because both guessed the same operation ID.

## 12. Simplest atomic create pattern

If the entire business effect is **creating a single document/item**, you can use a stable ID with an atomic conditional insert.

```text
operationId = ORDER-T01-R100
orderId = deterministic or reserved stable ID

Try INSERT:
  PK/unique key = operationId
  requestHash = H
  orderPayload = ...
  status = CREATED

IF key already exists:
  Read existing authoritative record
  Compare requestHash
  Return existing result or conflict
```

Crucial point: **the database must enforce uniqueness/conditions atomically**. Wrong pattern:

```text
GET operationId
if missing:
    INSERT without condition
```

Two parallel requests can both GET nothing and both insert.

### 12.1. Keep the same object ID

If the first attempt chose `orderId=O1001`, retries must find `O1001` again rather than allocating a new ID each time.

One option is storing a `resourceId` field on the operation record. Another is deriving a deterministic resource ID from the operation key, taking security, ID predictability, and data lifecycle into account.

### 12.2. When a duplicate key may signal prior success

If a retry hits a duplicate key, do not immediately return "success" without checking:

- Does the record belong to the right tenant?
- Does the payload hash match?
- Is the status terminal?
- Has the business effect actually been attached to this record?
- Could data be stale or rolled back after a failover?

A unique conflict means a record exists within the constraint's scope. **It does not automatically prove every external side effect completed.**

## 13. Atomicity must cover both deduplication and the business effect

Suppose the system decrements inventory and writes a `PROCESSED` flag.

### 13.1. Writing the flag first

```text
Step 1: INSERT idempotency=PROCESSED
Step 2: DECREMENT stock
```

Crash between Step 1 and Step 2:

```text
Idempotency says processed
Stock was not decremented
Retries are blocked
```

The user sees a successful reservation while no stock was held.

### 13.2. Writing the effect first

```text
Step 1: DECREMENT stock
Step 2: INSERT idempotency=PROCESSED
```

Crash between Step 1 and Step 2:

```text
Stock was decremented
Idempotency was not written
Retries keep decrementing again
```

This is a **double effect**.

### 13.3. Three design approaches

1. **Combine the effect and operation ID in one atomic aggregate/item/document**, if the domain allows.
2. **Multi-item/multi-document database transaction** containing both the operation record and business change.
3. **Stateful workflow/saga with idempotent steps and reconciliation**, when no single transaction spans all services.

Merely adding a Redis cache key `processed:R100` alongside an authoritative database **does not close the crash window between two systems**.

## 14. Inventory case: stock condition and deduplication

A `reserve(3)` operation must simultaneously uphold:

\[
available\geq 3
\]

and:

\[
\text{R100 applied at most once}
\]

A correct model can look like:

```text
BEGIN transaction or atomic aggregate operation

  IF R100 already applied:
      Return previous result

  IF available < 3:
      Record R100=REJECTED
  ELSE:
      Decrement available by 3
      Record R100=COMPLETED, reservationId=RES100

COMMIT
```

The check and state transition must run inside a real atomic boundary. If `available` and `R100` live on two different partitions in an engine without multi-partition transactions, the pseudocode above **does not become a transaction just by writing BEGIN/COMMIT**.

### 14.1. Should rejections be idempotent?

Yes. If `R100` was determined to be `OUT_OF_STOCK` and the source stored that terminal outcome per contract, retrying `R100` should return the same conclusion rather than unexpectedly succeeding after stock is replenished.

An intent to retry after restocking may require a **new operation ID**, depending on business policy.

### 14.2. Concurrency problem

Two requests `R100` and `R101` can simultaneously try to reserve 3 when stock is 5. Only one may succeed if the invariant forbids overselling.

Per-request idempotency does not guard against contention **between two different operation IDs**. You still need atomic conditional updates, CAS, or transactions.

## 15. MongoDB: idempotent insert with a unique key

In MongoDB, inserting a document with a stable `_id` is protected by the unique constraint on `_id`.

`mongosh` example:

```javascript
db.orderOperations.insertOne(
  {
    _id: "T01#CREATE_ORDER#R100",
    tenantId: "T01",
    operationId: "R100",
    requestHash: "sha256:...",
    orderId: "O1001",
    status: "COMPLETED",
    sku: "P100",
    quantity: 2,
    createdAt: new Date()
  },
  {
    writeConcern: {
      w: "majority",
      wtimeout: 5000
    }
  }
);
```

Verify exact `insertOne` syntax and options against your driver/`mongosh` version. This example highlights **unique `_id` and write concern**; it does not replace multi-document order/reservation requirements.

If the server inserted and the client timed out:

1. Never re-insert under a different `_id`.
2. You may retry **the same `_id`** per driver policy.
3. If a duplicate error occurs, read the existing record from an appropriate source and compare `requestHash`.
4. If still timing out or lacking proof, keep outcome `UNKNOWN` and reconcile.
5. Never use a stale secondary or search index to conclude the write does not exist.

### 15.1. Write concern timeout

An operation applied on the primary whose `w:"majority"` acknowledgment misses the deadline can return a write concern error. That does not mean the write immediately rolled back at the moment of the error.

Inspect:

- The operation's actual write concern.
- Journaling/replication.
- Replica set topology.
- Timeout fields/labels.
- Rollback/failover semantics.

Never claim "majority committed" just because the primary saw the document, and never claim "definitely not committed" just because the client received `wtimeout`.

### 15.2. Updating with CAS

State transition example:

```javascript
const result = db.orders.updateOne(
  {
    _id: "O1001",
    tenantId: "T01",
    status: "PENDING",
    version: 7
  },
  {
    $set: {
      status: "CONFIRMED"
    },
    $inc: {
      version: 1
    }
  }
);
```

If a success response arrives with `matchedCount=1`, there is evidence the filter matched and the update executed per contract.

If it **times out without a response**, never assume `matchedCount=0`. Re-read from an appropriate source to distinguish state, keeping in mind another update may have modified the record and state may have transitioned multiple times. Operation ID/version/event evidence is needed to attribute the exact outcome to `R100`.

### 15.3. Unknown transaction commit result

For multi-document transactions, an error during commit can mean **the commit outcome is unknown**. MongoDB drivers expose mechanisms and error labels such as `UnknownTransactionCommitResult` in supported scenarios.

In principle:

- If the **commit** result is unknown, follow the contract to retry **the commit of the same transaction** while valid.
- Never restart **the entire business operation as a new transaction** merely because the commit ACK was lost.
- Distinguish transient errors requiring transaction retry per driver guidance from ambiguous commit errors.
- Keep idempotency/unique business IDs because the application can restart or fail over outside the driver session's scope.
- Past the deadline, transition to outcome lookup/reconciliation.

With driver-managed automatic transaction callbacks, understand whether the callback can re-execute. **Never place non-idempotent external side effects** inside a callback that may be retried without a protective protocol.

### 15.4. Single-document atomicity does not cover emails/payments

Successfully creating an order document does not prove an email was sent or a payment was captured. Even when order and outbox entries commit in the same transaction, event consumers still must handle duplicate delivery.

## 16. DynamoDB: conditional PutItem with operation ID

DynamoDB supports item-level conditional writes.

Suppose table `Operations` has primary key `PK`, storing:

```text
PK = OP#T01#CREATE_ORDER#R100
requestHash = H
status = COMPLETED
resourceId = O1001
```

Using `ConditionExpression`:

```text
PutItem
  PK = OP#T01#CREATE_ORDER#R100
  requestHash = H
  status = COMPLETED
  resourceId = O1001

ConditionExpression:
  attribute_not_exists(PK)
```

Two concurrent requests trying to create the same `PK` cannot both succeed on a conditional `PutItem` for that item under service semantics.

### 16.1. Java AWS SDK v2

```java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.PutItemRequest;
import software.amazon.awssdk.services.dynamodb.model.ConditionalCheckFailedException;

public final class OperationInsert {
    public static boolean createIfMissing(
            DynamoDbClient client,
            String tenantId,
            String requestId,
            String requestHash) {

        String pk = "OP#" + tenantId + "#CREATE_ORDER#" + requestId;

        PutItemRequest request = PutItemRequest.builder()
            .tableName("Operations")
            .item(Map.of(
                "PK", AttributeValue.builder().s(pk).build(),
                "requestHash",
                    AttributeValue.builder().s(requestHash).build(),
                "status",
                    AttributeValue.builder().s("PENDING").build()
            ))
            .conditionExpression("attribute_not_exists(PK)")
            .build();

        try {
            client.putItem(request);
            return true;
        } catch (ConditionalCheckFailedException conflict) {
            return false;
        }
    }
}
```

This assumes the table has only partition key `PK`; if a sort key exists, design the full primary key accordingly. Returning `false` in the example only says **an item already satisfied the failure condition**—it does not prove the payload matches or the operation finished.

**Crucially:** network/timeout errors differ from `ConditionalCheckFailedException`. Never catch all `DynamoDbException`s and return `false` as if the record definitely existed.

### 16.2. Timeout during PutItem

If `PutItem` times out:

- It may already have been applied.
- Retry using **the same PK and the same requestHash**.
- A conditional failure on retry may indicate the earlier attempt won.
- Read the authoritative item using API-supported read consistency and compare payload/status.
- If the outcome remains unclear, return `PENDING`/`UNKNOWN` per business contract.

Reading from a GSI **cannot replace** verifying the base item because GSIs update eventually.

### 16.3. Multi-item transactions

When writing multiple items together:

```text
Operation R100
Order O1001
Inventory reservation
Outbox entry
```

check the supported scope of `TransactWriteItems` or another atomic aggregate.

A transaction request can carry a `ClientRequestToken` per the service's idempotency semantics; **the token's validity window and scope are finite per the API**, and it does not replace a durable business record if retries/reconciliation occur past that window.

If all items cannot fit within a supported transaction scope, use a stateful workflow with compensation/reconciliation. Never treat sequential `PutItem` calls as a transaction.

### 16.4. Global tables and cross-region retries

If active-active/multi-region setups allow requests to route to another Region, a client retrying in Region B before B receives A's write can hit conflict/duplicate windows depending on mode.

Determine:

- Specific global table mode.
- Cross-region conditional-write semantics.
- Replication/conflict resolution.
- Which Region holds authority to allocate operation IDs.
- RPO/failover behavior.

Never assume "independent conditional PutItems in A and B automatically yield global uniqueness" across eventual multi-region models.

## 17. Cassandra: LWT and the `[applied]` result

Standard Cassandra INSERT/UPDATE statements do not turn application check-then-write logic into an atomic conditional operation. When you need to create an operation only if absent, you can use a Lightweight Transaction (LWT):

```sql
CREATE TABLE operations_by_tenant (
    tenant_id text,
    operation_id text,
    request_hash text,
    status text,
    resource_id text,
    PRIMARY KEY ((tenant_id), operation_id)
);
```

```sql
INSERT INTO operations_by_tenant (
    tenant_id, operation_id, request_hash, status, resource_id
)
VALUES (
    'T01', 'R100', 'sha256:...', 'PENDING', 'O1001'
)
IF NOT EXISTS;
```

The LWT response includes `[applied]`. If false, inspect the existing operation and request hash.

### 17.1. LWT timeouts can still be ambiguous

An `IF NOT EXISTS` statement can also time out while coordinator/replicas/consensus coordinate. Never conclude the condition failed just because of a timeout.

Retrying with **the same partition/operation key** and same payload can help verify state under LWT semantics, while accounting for serial consistency, CL, Cassandra version, concurrent writers, and indeterminate errors.

### 17.2. An LWT is not a multi-service transaction

If the operation row and stock live in two different partitions, inserting the operation via LWT and updating stock separately **is not atomic**. You need an aggregate design, an engine-supported transaction within scope, or an idempotent workflow.

### 17.3. Operation row TTL is a business decision

Using a short TTL for deduplication can cause `R100` to vanish before a late retry arrives, making the operation look new. Decide retention, archival, and post-expiration request handling deliberately.

## 18. Redis: server-atomic operations with limited durability

Redis supports commands like `SET ... NX` and Lua scripts to coordinate updates across multiple keys within the same server/hash slot.

### 18.1. `SET NX` only manages the marker

```redis
SET op:R100 PROCESSING NX EX 600
```

This lets one client place a marker if none exists. However, if the application then does:

```text
SET marker
DECREMENT stock in another database
```

the marker and business effect **are not atomic together**. A crash between steps can still skip or double-apply the effect.

Additionally, a 600-second TTL does not fit every idempotency lifecycle.

### 18.2. Lua can combine check and update on the same Redis instance

Illustrative example where keys reside on the **same Redis server/hash slot** and Redis is the corresponding authority:

```lua
-- KEYS[1] = stock key
-- KEYS[2] = operation result key
-- ARGV[1] = quantity (positive integer)

local qty = tonumber(ARGV[1])
if qty == nil or qty <= 0 or qty % 1 ~= 0 then
    return redis.error_reply("invalid quantity")
end

local previous = redis.call("GET", KEYS[2])
if previous then
    return previous
end

local available = tonumber(redis.call("GET", KEYS[1]) or "0")
if available < qty then
    redis.call("SET", KEYS[2], "REJECTED")
    return "REJECTED"
end

redis.call("DECRBY", KEYS[1], qty)
redis.call("SET", KEYS[2], "COMPLETED")
return "COMPLETED"
```

During script execution on one Redis server, check and update execute atomically under Redis semantics.

Keep in mind:

- Bind the operation key to tenant and payload hash; this simplified script omits that step.
- Do not let the operation key expire before all valid retries finish.
- Redis Cluster enforces hash-slot rules for multi-key scripts.
- Redis replication/failover and AOF/RDB persistence affect durability.
- `WAIT` acknowledgments do not turn Redis into a cross-region consensus transaction.
- If authoritative stock lives in MongoDB/DynamoDB, a Redis script **cannot protect atomicity across the two systems**.

Redis is therefore great for caching, admission control, or suitable state, but never assume a Redis marker alone prevents double payments in another system.

## 19. HTTP API pattern for unknown-outcome operations

An API should distinguish **accepted for processing** from **completed**.

### 19.1. POST to create an operation

```http
POST /reservations
Idempotency-Key: RES-T01-R100
Content-Type: application/json

{"sku":"P100","quantity":2}
```

If completed synchronously and verified:

```http
HTTP/1.1 201 Created
Location: /reservations/RES100
Content-Type: application/json

{
  "operationId": "R100",
  "status": "COMPLETED",
  "reservationId": "RES100"
}
```

If the server **durably recorded a pending operation**:

```http
HTTP/1.1 202 Accepted
Location: /operations/R100
Retry-After: 2
Content-Type: application/json

{
  "operationId": "R100",
  "status": "PENDING"
}
```

`202 Accepted` fits when the server has proof it accepted processing, but cannot yet confirm completion. If even creating the operation record is **not confirmed to have succeeded**, the server must be careful about promising "accepted"; it can return an explicit uncertain/error response and let the client query by the known key.

### 19.2. GET to look up outcome

```http
GET /operations/R100
```

Returns:

```json
{
  "operationId": "R100",
  "status": "COMPLETED",
  "resourceId": "RES100",
  "updatedAt": "2026-11-14T09:00:03Z"
}
```

Or:

```json
{
  "operationId": "R100",
  "status": "PENDING",
  "retryAfterSeconds": 2
}
```

The GET path needs proper authorization and read consistency. Never use a lagging projection to conclude terminal failure.

### 19.3. Same key, different payload

If the client resends `R100` but changes `quantity`:

```json
{"sku":"P100","quantity":5}
```

the server should reject key reuse per contract—for example `409 Conflict` with code `IDEMPOTENCY_KEY_REUSED`.

Never silently apply the new quantity under the same operation key.

### 19.4. Client reuses key across reconnects

Web/mobile apps must retain the operation key at least until a terminal outcome is known. If reloading the UI generates a new key, backend deduplication can be bypassed completely.

Never treat an idempotency key as access authorization: the caller still needs a valid auth token/session to look it up.

## 20. Java: classifying outcomes instead of marking every error as failed

A Java service can model outcomes:

```java
enum OutcomeKind {
    COMPLETED,
    REJECTED,
    PENDING,
    UNKNOWN
}

record OperationResult(
    OutcomeKind kind,
    String operationId,
    String resourceId,
    String reason
) {}
```

A database adapter needs to distinguish exceptions:

```java
interface ReservationRepository {
    // Must enforce uniqueness/idempotency and invariants
    // at an appropriate atomic/transactional source.
    OperationResult executeOrLoad(
        String tenantId,
        String operationId,
        String sku,
        int quantity
    );

    OperationResult lookupAuthoritative(
        String tenantId,
        String operationId
    );
}
```

Conceptual application-level control flow:

```java
public final class ReservationService {
    private final ReservationRepository repository;

    public ReservationService(ReservationRepository repository) {
        this.repository = repository;
    }

    public OperationResult reserve(
            String tenantId,
            String operationId,
            String sku,
            int quantity) {

        try {
            return repository.executeOrLoad(
                tenantId, operationId, sku, quantity
            );
        } catch (AmbiguousWriteException unknown) {
            try {
                OperationResult known =
                    repository.lookupAuthoritative(
                        tenantId, operationId
                    );

                if (known != null) {
                    return known;
                }
            } catch (RuntimeException lookupFailed) {
                // Do not change the conclusion to "FAILED".
            }

            return new OperationResult(
                OutcomeKind.UNKNOWN,
                operationId,
                null,
                "Write outcome is not confirmed"
            );
        }
    }
}

class AmbiguousWriteException extends RuntimeException {
    AmbiguousWriteException(String message) {
        super(message);
    }
}
```

These interfaces are **illustrative contracts**. A production adapter must address:

- `executeOrLoad` must enforce the same operation ID in the database, not merely in a JVM `synchronized` block.
- `lookupAuthoritative` must use a genuinely supported read path/consistency, not a read cache.
- `known == null` **does not prove failure**, since the earlier write may still be committing.
- Distinguish validation, conditional conflicts, timeouts, and transaction aborts rather than using one `RuntimeException`.
- Preserve payload hash, tenant scope, and authorization checks.
- `UNKNOWN` must still be recorded in observability and have a recovery path.

### 20.1. Do not use `synchronized` to replace database uniqueness

Two Java instances behind a load balancer do not share the same monitor. `synchronized` only serializes threads within **a single JVM**; it does not protect concurrent operations across instances or regions.

### 20.2. Do not blindly retry an entire method

An outer retry annotation wrapping:

```text
chargeCreditCard()
insertOrder()
publishEvent()
```

can call `chargeCreditCard()` multiple times if `insertOrder()` times out. Separate retry boundaries, idempotency of each external side effect, and the operation state machine.

## 21. Safe retries: retry "the same operation," do not "redo a new intent"

A proper retry looks like:

```text
Request 1: operationId=R100
Request 2: operationId=R100
Request 3: operationId=R100
```

All reference **one intent**.

A dangerous retry looks like:

```text
Request 1: operationId=R100, orderId=O1001
Request 2: operationId=R101, orderId=O1002
Request 3: operationId=R102, orderId=O1003
```

Every retry turns into a new intent, rendering unique keys on records useless for deduplication.

### 21.1. Operations easy to make retry-safe

- `PUT` with a fixed key and idempotent semantics.
- Conditional insert with the same unique ID.
- CAS with expected version when conflict handling is right.
- Transaction commit retry strictly per driver contract.
- `GET`/read with suitable consistency and no side effects.

### 21.2. Operations needing protection

- `INCREMENT balance`.
- `DECREMENT stock`.
- `POST payment capture`.
- `SEND email/SMS` or generating a shipping label.
- `APPEND event` with a freshly generated ID.
- `INSERT` where the client generates a new key every time.
- `DELETE` accompanied by counters or repeated event emissions.

A `DELETE` on the same key can be idempotent in **final state**, yet non-idempotent in **webhook, billing, and audit side effects** if those fire on every call.

### 21.3. CAS failure is not a timeout

If CAS explicitly returns a condition failure, the actor must read the new state and re-evaluate business rules rather than blindly resending a value computed from a stale snapshot.

If a timeout leaves the outcome unknown, the actor must verify the **operation ID** before deciding how to proceed. The two cases must never share one generic branch.

## 22. Retry budgets, backoff, and deadlines

A request can be retried at multiple layers:

```text
Browser: 2 attempts
Gateway: 2 attempts
Service: 3 attempts
Driver: 2 attempts
```

If layers multiply adversely, one intent can generate:

\[
2\times2\times3\times2=24
\]

database attempts, before even counting message redelivery.

**Retry storms** can push an already slow database into deeper overload.

### 22.1. Core principles

- Decide which layer **owns retries**.
- Propagate deadlines end-to-end.
- Cap retry counts and total duration.
- Use exponential backoff with jitter where appropriate.
- Never retry validation or business rejections.
- Never retry non-idempotent side effects.
- For throttling, respect server hints and quotas.
- For unknown commits, use driver/engine-supported retry/lookup mechanisms.
- Track attempts per business operation as a metric.

### 22.2. Pseudocode

```text
deadline = now + requestBudget

while now < deadline:
    result = submitSameOperationId()

    if result is KNOWN_COMPLETED:
        return COMPLETED

    if result is KNOWN_REJECTED:
        return REJECTED

    if result is DUPLICATE:
        return lookupExistingOperation()

    if result is AMBIGUOUS:
        known = lookupWhenSafe()
        if known is terminal:
            return known

    if retry not allowed or retry budget exhausted:
        return UNKNOWN_OR_PENDING

    wait bounded backoff with jitter

return UNKNOWN_OR_PENDING
```

This pseudocode does not mean every timeout should immediately trigger a retry. In some cases you should **only poll status** to avoid multiplying load or altering ordering.

### 22.3. Consequences of retrying past the deadline

If the HTTP client stopped waiting, yet the service keeps retrying for minutes, it can produce a side effect long after the user thinks the request failed. Define clear contracts for asynchronous completion, operation lookup, and cancellation capabilities.

## 23. Should you retry, look up, or reject?

| Scenario | Appropriate behavior |
| --- | --- |
| Invalid input before DB | Return validation error; do not retry |
| Insufficient stock, clear condition failure | Return business rejection |
| Unique ID exists, same payload | Look up and return prior outcome |
| Unique ID exists, different payload | Reject key reuse |
| Network timeout after sending write | Lookup/retry same ID per protocol; do not conclude yet |
| Write concern timeout | Verify policy and outcome; do not assume rollback |
| Transaction commit outcome unknown | Retry commit in valid context or reconcile |
| Transient throttle on idempotent write | Backoff within budget |
| Replica read returns `NOT_FOUND` right after ambiguous write | Do not treat as terminal proof |
| Consumer receives same event twice | Dedup/apply idempotently |
| External payment provider timeout | Look up provider operation or retry with same provider key |
| Old operation already terminal | Return consistent outcome of that operation |
| Cannot reach authoritative source | Pending/unknown/fail safely per business contract |

This table reflects **application-level decision logic**. Specific exception mappings must follow driver version and semantics.

## 24. Transaction commits can be ambiguous even when transactions are atomic

Transactions provide atomicity within their supported scope, yet do not eliminate the possibility that **the client loses the commit ACK**.

```mermaid
sequenceDiagram
    participant A as Application
    participant C as Transaction Coordinator
    participant P as Participants
    A->>C: COMMIT transaction X
    C->>P: Commit protocol
    P-->>C: Acknowledgment
    C->>C: Commit decision recorded
    C--xA: ACK lost
    Note over A: Outcome UNKNOWN
```

The application knows the transaction **may** have committed, without final proof.

### 24.1. Retrying commit vs. retrying transaction

- **Retry commit:** query/finish **the same transaction X** per API while the session remains valid.
- **Retry transaction:** start a brand-new transaction and re-run business logic.

Re-running a new transaction can create duplicate side effects if X actually committed. Follow the product's retry labels and protocol.

### 24.2. Transactions cannot span every resource

Example:

```text
DB transaction:
  create order
  reserve stock
Outside DB:
  capture payment from provider
  send email
```

Committing the DB transaction does not commit the payment or email simultaneously. This is a **distributed workflow** problem requiring idempotent external calls, an outbox, and reconciliation.

### 24.3. Driver-retried transaction callbacks

Some libraries automatically retry a transaction callback on transient errors. If the callback sends an email or captures payment directly, it can run multiple times.

Never put non-idempotent external side effects inside a retryable transaction callback. Write an intent/outbox record inside the transaction, then execute external effects via an idempotent consumer.

## 25. Outbox: connecting database writes to event publishing

A workflow often requires:

```text
Create Order
Publish OrderCreated event
```

Two independent commands:

```text
DB INSERT Order
Broker PUBLISH OrderCreated
```

leave a crash window between them. Reversing the order creates a different failure mode.

### 25.1. Transactional outbox

If the database supports a suitable transaction, commit both together:

```text
BEGIN
  INSERT Order O1001
  INSERT Outbox Event E1001:
      type=OrderCreated
      aggregateId=O1001
      operationId=R100
COMMIT
```

A publisher reads the outbox and sends to the broker.

Advantage: if the DB transaction commits, the event intent is durably stored alongside the order inside an atomic boundary; if it rolls back, no event is committed.

### 25.2. Lost broker ACK

The publisher sends `E1001` and the broker persists it, but the ACK is lost:

```text
Publisher -> Broker E1001
Broker commits E1001
ACK lost
Publisher retries E1001
```

Brokers/consumers may see duplicates depending on the delivery protocol. Thus an outbox normally pairs with:

- Stable `eventId`.
- At-least-once publisher.
- Consumer deduplication/idempotent writes.
- Checkpointing and retries.
- DLQ/reconciliation.
- Per-aggregate event ordering if required by the business.

**An outbox alone does not create end-to-end exactly-once side effects across external systems.**

### 25.3. MongoDB/DynamoDB/Cassandra differ

There is no single shared transaction syntax across NoSQL:

- MongoDB provides multi-document transactions within supported scopes.
- DynamoDB provides transaction APIs with specific limits.
- Cassandra has distinct atomicity/LWT/batch semantics and does not offer arbitrary SQL-style cross-partition transactions.
- Redis has Lua/`MULTI` scoped to a server/slot, not spanning a message broker.

Where suitable transactions are unavailable, use an **operation record as source of truth**, change streams, or a state-machine workflow with reconciliation.

## 26. Message brokers: handling duplicates even when the producer sends once

A consumer:

```text
1. Receives event ReserveStock R100
2. Writes DB successfully
3. Crashes before ACKing broker
4. Broker redelivers R100
```

If the consumer does not deduplicate, inventory can be decremented twice.

### 26.1. Inbox / idempotent consumer pattern

```text
On Event R100:
    atomic check if R100 applied
    if applied:
        acknowledge
    else:
        apply business effect
        mark R100 applied
        commit
    acknowledge broker
```

Check/apply/mark must be **atomic in the same store or paired with proper compensating workflows**.

### 26.2. "Exactly once" must state its boundary

A broker may support an exactly-once guarantee within a specific stream/log-processing boundary. That **does not automatically prove** emails, payment gateways, external NoSQL databases, or HTTP webhooks execute exactly once.

State it accurately:

```text
At-least-once delivery
+
Idempotent business application
=
At-most-one logical business effect
(within designed assumptions, retention, and atomicity boundaries)
```

Never claim "system-wide exactly once" without proving every boundary.

### 26.3. Out-of-order events

If `OrderCancelled v9` arrives before `OrderConfirmed v8`, the consumer must not blindly overwrite with v8 just because v8 arrived later.

You may need version/revision guards, per-aggregate ordering, or gap detection/replay. Never silently drop low-version events if each event is a delta that must be applied in full.

## 27. Sagas and third parties: payment capture is a hazardous example

A checkout flow:

```text
Create Order
Reserve Inventory
Authorize Payment
Capture Payment
Confirm Order
Send Receipt
```

Each service can time out and has its own idempotency model.

### 27.1. Payment provider timeout

The API sends:

```text
Capture(paymentIntent=P100, operation=CAP-R100)
```

The provider captures the charge successfully, but the network drops the response. If the API issues a new capture with a different provider operation ID, it can charge twice.

You must:

- Persist a stable provider idempotency/reference key.
- Respect the provider's retention/idempotency contract.
- Query capture status via authenticated APIs or signed webhooks.
- Reconcile against settlement/reconciliation records.
- Never treat a timeout as "not charged."
- Never blindly refund or re-capture while outcome is unknown if doing so introduces high risk.

### 27.2. Compensation is not ACID rollback

If money was captured and needs cancellation, a refund command is a **new side effect** with its own state, failures, and timeouts. It does not rewrite the past into "never captured."

Sagas need explicit state transitions:

```text
PAYMENT_PENDING
PAYMENT_CAPTURED
FULFILLMENT_PENDING
CANCELLATION_REQUESTED
REFUND_PENDING
REFUNDED
```

A timeout on a refund can also leave an unknown outcome. Apply the same idempotency/lookup discipline to compensation steps.

### 27.3. Never confirm COMPLETED prematurely

If the Order DB write succeeded while Payment remains unknown, the API must not report `PAID` solely because the Order row exists. Determine the final business state using authoritative evidence for every step.

## 28. Reading after a timeout: choosing the verification source

A verification read must answer **the right question**:

> "Has operation R100 been recorded by the authoritative source with the intended business effect?"

Not merely:

> "Does a search screen show Order O1001?"

### 28.1. Different sources

| Source | What it can prove | Limitations |
| --- | --- | --- |
| Authoritative operation record | Intent ID and status | Needs proper read policy/session, pending semantics |
| Authoritative business record | Existing resource/version | May lack attribution if operation ID is absent |
| Transaction status/driver session | Commit outcome within protocol scope | Session may expire |
| Read replica | Serves certain read levels | May lag or roll back |
| GSI/search index | Document projected into index | Eventual, refresh lag |
| Cache | Cached value | May be stale or negatively cached |
| Broker log/outbox | Event intent or publish state | Does not prove consumer effect |
| Third-party provider record | Capture/transfer outcome | Needs identity/auth and provider semantics |
| Reconciliation ledger | Final business reconciliation | May lag by batch intervals |

### 28.2. Negative caching

A `NOT_FOUND` entry may have been cached before the write committed; subsequent lookups keep returning `NOT_FOUND` for the duration of the TTL. If an outcome-lookup endpoint requires freshness, control or bypass negative caches.

### 28.3. Consistency of the operation status itself

If operation status is written in Region A and the client switches to Region B, a status lookup in B can also be stale.

Therefore, **idempotency records must live on a read/write path with consistency strong enough for the retry scope**. You cannot build global correctness out of two eventual local dedup stores without reconciliation or ownership rules.

## 29. Reconciliation: handling operations that remain uncertain

Some requests will outlast all retry budgets. You need a **controlled reconciliation process**.

Long-lived `PENDING` records can be found via:

```text
status IN (PENDING, NEEDS_RECONCILIATION)
AND updatedAt < cutoff
```

Never treat "older than 10 minutes" as proof that the effect never happened.

### 29.1. Reconciliation workflow

1. Find operations past deadline that are not yet terminal.
2. Read the operation record from the authoritative source.
3. Look up the business record by stable ID/reference.
4. Query transaction/provider/broker outcomes if necessary.
5. Reconcile amounts, tenants, resource IDs, versions, and event IDs.
6. Transition to a terminal state only with sufficient evidence.
7. If insufficient, keep in investigation or escalate for manual review.
8. Never re-execute a non-idempotent effect just to "see what happens."
9. Record an audit trail of the decision and timestamp.
10. Monitor backlog, pending age, and operational SLAs.

### 29.2. Processing timeout is not confirmed technical failure

An operation may breach its processing SLA and still have been executed by a provider. Thus:

- `PROCESSING_SLA_EXCEEDED` is an operational state.
- `REJECTED` is a proven business decision.
- `UNKNOWN` is an observational state.
- `COMPLETED` is a verified outcome.

Never collapse these concepts into a single boolean `success=false`.

### 29.3. Operation age limits

An operation pending for days needs policies for:

- Pausing creation of related new intents.
- Manual investigation.
- Cancellation/compensation once confirmed.
- Archival and retention.
- Protecting customers from dangling charges or stock holds.
- Transparent user communication per service procedures.

## 30. Failover and post-incident recovery

Timeouts frequently coincide with failovers:

```text
Write R100 to primary A
A applies write
A fails before responding
Replica B is promoted
Client retries R100 to B
```

The post-failover outcome depends on:

- Original write's write concern and durability.
- Which replica was promoted to primary.
- Membership/election/fencing protocol.
- Replication lag and rollback semantics.
- Whether the idempotency record exists on the new primary.
- Whether concurrent writes in two regions are permitted.

### 30.1. Weakly acknowledged writes can be rolled back

If a write was only acknowledged by one node without meeting failover-survival conditions, the record may be absent on the new primary. A retry with the same operation ID may then validly create the record in another state.

Define **success durability scope**: node, AZ, region, and covered failure modes. Never claim "the write succeeded so it can never be lost" unless the policy actually guarantees that.

### 30.2. What if an old writer keeps running?

A paused writer may resume after ownership has moved. Fencing tokens/epochs checked at the authoritative store reject commands from stale owners.

Relying solely on a lease TTL without enforcing write protection after lease expiration can cause split-brain in certain architectures.

### 30.3. Cross-region retries

If an operation key only exists in an eventual regional store, a retry of `R100` in Region B may not yet know `R100` ran in Region A.

To avoid cross-region double effects, you need:

- A global owner/allocator for operation IDs.
- A store offering sufficiently strong conditions/consistency for that mode.
- Or partitioning quota/ownership so the same intent cannot execute independently in two regions.
- Failover mechanisms guaranteeing fencing and reconciliation.

## 31. How long to retain idempotency records

Suppose the system keeps dedup records for 24 hours, yet:

- A mobile client stays offline for three days and then retries.
- A broker redelivers old events after a restore.
- A provider webhook arrives very late.
- A user refreshes an old URL.
- A batch job replays last month's data.

If the dedup record was deleted, the operation can be treated as brand new.

### 31.1. Retention classification

| Operation type | Retention considerations |
| --- | --- |
| Search/read | No write effect; generally no dedup record needed |
| Send notification | Depends on business rules, message ID, and resend policy |
| CreateOrder | Must resolve to the same order ID across the relevant lifecycle |
| Payment capture | Bound to provider references/ledger and reconciliation windows |
| Money transfer | Requires durable audit/ledger per financial policy |
| Inventory reservation | Depends on reservation lifecycle, expiry, and release |
| Stream ingestion | Depends on offsets/checkpoints, retention, and replay windows |

No single TTL fits every domain. Retention must match maximum retry duration, replay/restore windows, legal/audit rules, and outcome-lookup needs.

### 31.2. Tombstones and deleting idempotency keys

If you delete an operation record while the business effect still exists, you still need a way to link the operation ID to the effect or maintain an appropriate durable tombstone/ledger.

Otherwise, a long-delayed retry can produce a second effect.

## 32. Event ordering and late-arriving operations

Suppose:

```text
R100: reserve stock
R101: cancel reservation
```

`R100` times out at the client yet commits; the user then sends `R101` to cancel. A late retry of `R100` must not spin up a new reservation after cancellation has already succeeded.

### 32.1. Operation identity is insufficient if business order is violated

Retrying `R100` must not apply twice, and even another operation `R102` must respect the state machine:

```text
PENDING -> RESERVED -> CANCELLED
```

Transitions must enforce conditions/versions, for example:

```text
IF status=RESERVED AND version=5
THEN status=CANCELLED, version=6
```

### 32.2. Event revisions

A projection receiving `CANCELLED v6` and then `RESERVED v5` must not overwrite state back to `RESERVED` simply because v5 arrived later.

Use revision guards if events are full-state snapshots, or gap detection/replay if each event is a delta requiring full application. Never blindly drop lower-version deltas without checking ordering semantics.

## 33. HTTP status and UX when outcome is unknown

A harmful message:

> "Order failed. Please try placing another order right away."

If the outcome is unknown, this message pushes users into creating duplicate orders.

A better message:

> "We could not confirm the result yet. Your order may still be processing. Please check the status of request R100 before submitting a new request."

### 33.1. Distinguishing HTTP codes from business state

- `201 Created`: resource created per contract.
- `200 OK`: operation/idempotent replay has a verified outcome.
- `202 Accepted`: accepted for processing, not yet complete.
- `409 Conflict`: business conflict or idempotency key reuse per contract.
- `412 Precondition Failed`: HTTP `If-Match` condition failed on a conditional request.
- `422 Unprocessable Content`: syntactically valid input violating business validation per contract.
- `429 Too Many Requests`: rate limited.
- `503 Service Unavailable` / `504 Gateway Timeout`: infrastructure/dependency issue, does not imply "database did not commit."

HTTP status codes are only part of the contract. Response bodies, operation IDs, and lookup endpoints must guide clients safely when outcomes are uncertain.

### 33.2. Do not force users into endless repeated clicks

The UI can:

- Disable the submit button while an intent is active.
- Preserve the operation key across reconnects.
- Poll with backoff.
- Clearly display `PENDING`/`CONFIRMED`.
- Show the created resource once the outcome is retrieved.
- Offer cancellation via a separate idempotent operation when business rules permit.

Disabling a button only curbs double-clicks inside one tab; **it never replaces backend idempotency**, because requests can still be replayed by networks, gateways, or app restarts.

## 34. Observability: measuring requests with lost ACKs

Counting only `db_timeout_total` is not enough. You need to know which timeouts were confirmed committed, which remain unknown, and which retries were deduplicated.

### 34.1. Suggested metrics

| Illustrative metric | Purpose |
| --- | --- |
| `write_attempts_total` | Number of DB calls |
| `business_operations_created_total` | Number of unique intents |
| `write_ack_success_total` | Write ACKs received by client |
| `write_timeout_total` | Timeouts by type |
| `write_concern_timeout_total` | Insufficient ACKs before deadline |
| `unknown_commit_outcome_total` | Unconfirmed commits |
| `unknown_outcome_pending` | How many operations remain inconclusive |
| `unknown_outcome_oldest_age_seconds` | Oldest pending operation |
| `idempotency_replay_total` | Recognized retries |
| `idempotency_payload_conflict_total` | Improper key reuse |
| `conditional_write_conflict_total` | Business concurrency conflicts |
| `reconciliation_resolved_total` | Verified outcomes |
| `reconciliation_unresolved_total` | Outcomes still lacking evidence |
| `retry_attempts_per_operation` | Retry amplification |
| `duplicate_business_effect_detected_total` | Detected duplicate effects |
| `operation_end_to_end_latency` | From intent to terminal state |
| `replica_lag` | Authoritative/cross-region read readiness |
| `outbox_pending_age` | Unpublished event intents |
| `consumer_dedup_total` | Consumer-side duplicate events |

Metric names are illustrative; do not assume any server emits these series automatically.

### 34.2. Never use raw operation IDs as metric labels

Wrong:

```text
unknown_outcome{operationId="R100",userId="U01"}
```

This can explode into millions of time series and leak personal data.

Use bounded labels:

```text
operation_type
service
database
region
outcome_class
error_reason
```

Keep operation IDs inside access-controlled **traces and logs**, not unbounded Prometheus labels.

### 34.3. Measure business operations, not just DB attempts

If request `R100` is retried 10 times:

```text
business intents = 1
DB attempts = 10
terminal outcomes = 1 (or UNKNOWN)
```

Counting 10 DB-level attempts and concluding "served 10 orders" is wrong. Use the **logical operation ID** as the unit of correctness.

## 35. Distributed tracing and audit trails

A trace might show:

```text
POST /orders (timeout after 1s)
  -> create intent R100
  -> DB write attempt 1 (no ACK)
  -> DB write attempt 2 (duplicate key)
  -> outcome lookup (COMPLETED O1001)
```

Here, the first timeout **was not a failed business operation**; the retry revealed the first attempt took effect, and the API recovered the outcome.

### 35.1. Lifecycle logging

Sample structure:

```json
{
  "operationType": "CREATE_ORDER",
  "operationRef": "hashed-reference",
  "tenantScope": "tenant-tier-A",
  "attempt": 2,
  "phase": "LOOKUP_OUTCOME",
  "result": "COMPLETED",
  "resourceRef": "masked-order-reference",
  "dbConsistency": "configured-policy-name",
  "elapsedMs": 275
}
```

Log:

- Operation identity reference.
- Attempt number.
- DB request ID/trace ID.
- Execution phase.
- Result class.
- Actual write concern/CL.
- Retry reason.
- Transition timestamps.
- Evidence used to reach a terminal conclusion.

Avoid logging full card details, tokens, user addresses, or sensitive data.

### 35.2. Sampling must capture rare failures

If trace sampling is too low, rare but severe unknown commits may go unrecorded. Use error/tail-based sampling for critical operations alongside complete aggregate metrics.

Never assume "no duplicate traces observed" means zero duplicates occurred.

## 36. Testing at the exact failure moments

To validate behavior, inject failures at **multiple milestones**, not just by shutting down the database before sending requests.

### 36.1. Test matrix

| Scenario | Injection point | What to verify |
| --- | --- | --- |
| Request never reaches DB | Before send | Zero effects created |
| Server receives and rejects | After validation/condition | Proper rejection returned |
| Timeout before commit | During processing | Do not infer outcome from timeout |
| Commit succeeds, ACK lost | After commit, before response | Retry creates no second effect |
| Write concern timeout | After local apply, before full ACK | Distinguish unknown outcome from durability |
| Parallel duplicate requests | Two threads/instances with same R100 | Exactly one logical effect |
| Same key, different payload | R100 with two quantities | Reuse rejected |
| Crash after effect, before marker | Atomic/dedup boundary | No double effect |
| Crash after marker, before effect | Atomic/dedup boundary | Business effect not lost |
| Transaction commit ACK lost | During commit | Proper commit retry / lookup |
| Failover right after write | Primary/region changes | Recovery follows policy |
| Cross-region retry | Cross-region lag | Scope-wide idempotency holds |
| Event publish ACK lost | Broker persists, publisher times out | No double consume effect |
| Consumer crash before ACK | After DB commit | Safe duplicate redelivery |
| Dedup TTL expired | Very late retry | No duplicate outside policy |
| Read replica returns NOT_FOUND | Replica lag | No premature failure conclusion |
| User clicks again after reload | Client loses transient state | Operation ID still reused |
| Refund timeout | Uncertain compensation | No double refund |

### 36.2. Deliberate race conditions

Two workers receive `R100` simultaneously:

```text
A: begin processing R100
B: begin processing R100

Barrier: both start writing at the exact same instant
```

Expectations:

- Not two successful reservations.
- Not two payment captures.
- Duplicate requests receive the same resource/result.
- If one worker crashes, the other proceeds safely.
- Audit traces explain the outcome.

Use barriers and integration tests against a real database; unit tests with an in-memory map do not prove cross-process boundaries.

### 36.3. Testing timeout after commit

A strong test:

1. Let the DB execute the write.
2. Drop/block the **response** after commit in a test proxy or via proper fault injection.
3. Let the client observe a timeout.
4. Retry with the same operation ID.
5. Verify the count of logical orders/reservations is exactly one.
6. Verify the lookup returns the original order.
7. Verify downstream side effects were not duplicated.

Only run fault injection in authorized, recoverable test environments.

## 37. End-to-end case study: flash-sale ordering

Stock for `P100` is 5. User `U01` orders 2 items, operation `R100`.

### 37.1. Unsafe flow

```text
T1: API reads stock=5
T2: API SET stock=3
T3: DB commits
T4: ACK lost -> timeout
T5: UI sends new request R101
T6: API reads stock=3
T7: API SET stock=1
```

A single purchase intent reserved 4 items.

### 37.2. Safer flow

```text
R100 is generated at client and preserved.
Server atomic step:
  IF R100 already processed -> return prior outcome
  ELSE IF available>=2:
      reserve 2
      record R100=COMPLETED, RES100
  ELSE:
      record R100=REJECTED

Commit per appropriate policy.

ACK is lost.
Client polls/retries R100.
Source lookup reports R100=COMPLETED/RES100.
Server reserves nothing extra.
```

If the effect and marker span multiple systems, you need an equivalent transaction/workflow guarantee; pseudocode does not automatically make cross-store steps atomic.

### 37.3. Two different users

`U01` uses `R100` and `U02` uses `R200`, each buying 4 when stock is 5:

```text
R100: reserve 4
R200: reserve 4
```

Only one operation may succeed. Unique operation IDs guard against duplicate retries, while **conditional stock decrement** guards against contention between two intents.

### 37.4. UI behavior

After a timeout, do not immediately display "order failed." Show that operation `R100` is being verified, and do not create a new intent for the same action until resolved or the user explicitly decides per policy.

## 38. Case study: transferring money between two accounts

A transfer:

```text
Transfer R500: from A to B, amount 100,000 VND
```

Invariants:

- Never debit twice for the same `R500`.
- Never credit twice.
- Ledger totals must reconcile.
- Neither side is left orphaned once the system reaches a terminal decision.

### 38.1. A single boolean `isTransferred` is not enough

If you only use:

```text
debit A
set isTransferred=true
credit B
```

a crash at any boundary can leave an incorrect or ambiguous state.

You need a ledger/transaction or stateful workflow with idempotent steps:

```text
TRANSFER_CREATED
DEBIT_PENDING
DEBIT_COMMITTED
CREDIT_PENDING
COMPLETED
NEEDS_RECONCILIATION
```

When using a ledger, entries must reference the fixed transfer ID, amount/currency, and accounting rules.

### 38.2. Timeout on the credit side

If the debit already committed and crediting B times out, do not re-run the debit. Verify the credit entry against `R500` or retry the credit idempotently.

### 38.3. Audit and reconciliation

For money, settlement and reconciliation processes are often more critical than an immediate response. Never claim "zero risk" simply because an SDK offers retryable writes.

## 39. Case study: search/index sync after source write

A product creation API:

```text
DB product insert -> committed
Outbox event -> pending
Search index -> not updated yet
```

The client calls `GET /products/search?q=...`, does not see the product, and creates it again.

This is a modeling bug: **using an eventual read model as the existence check**.

### 39.1. Fix by access pattern

- `CreateProduct` uses an idempotency key/unique business ID at the source.
- `GetProductById` verifies against the authoritative source.
- Search maintains its own lag/refresh contract.
- The UI can show "created; updating in search."
- Create retries use only the old operation ID, never a search `NOT_FOUND`.
- CDC/outbox consumers deduplicate so the index does not receive corrupted side effects.

### 39.2. Deletes can also have unknown outcomes

A `DELETE` times out and retries. Deleting the same key may be idempotent in source state, yet:

- Deletion webhooks may fire twice.
- "Delete count" analytics may increment twice.
- TTL/tombstones and replica lag may leave stale search results visible.
- Backup restores may resurrect deleted items.

You need an operation ID, event ID, and propagation/reconciliation policies if deletions trigger significant side effects.

## 40. Common anti-patterns

| Anti-pattern | Why it is dangerous | Alternative |
| --- | --- | --- |
| "Timeout = failed" | DB may have committed | Unknown outcome + lookup |
| Retry generates a new ID | Duplicate resources | Reuse stable operation ID |
| Read search/index to verify write | Eventual projection | Read authoritative state |
| GET then unconditional INSERT | Race between clients | Unique/conditional insert |
| Write PROCESSED then effect | Crash skips effect | Atomic boundary/workflow |
| Effect then write PROCESSED | Crash causes double effect | Atomic boundary/workflow |
| Use Redis marker as transaction for another DB | Not atomic across two systems | DB transaction/idempotent saga |
| Retry every `RuntimeException` | Conflates different error semantics | Error classification |
| Start new transaction when commit is unknown | Old commit may have succeeded | Retry commit/lookup |
| Send email/payment inside retryable TX callback | External effect repeats | Outbox/idempotent steps |
| Dedup TTL too short | Late retry becomes new intent | Retention matching business lifecycle |
| Set status FAILED right when deadline expires | Operation may complete later | `PENDING`/`NEEDS_RECONCILIATION` |
| JVM `synchronized` across cluster | Independent instances | Source atomicity/consensus |
| Infinite/huge timeouts | Ties up resources, does not remove ambiguity | Deadlines + recovery |
| Retry without backoff | Throttling / retry storm | Retry budget and jitter |
| Count only DB success attempts | Misses logical effects | Metrics by operation ID |
| Client disable-button is enough | Networks/gateways still retry | Backend idempotency |
| Every duplicate key means success | Payload/tenant/status may differ | Compare hash + outcome |
| Secondary `NOT_FOUND` proves failed | Replica lag | Stronger authoritative lookup |
| Assume broker exactly-once covers payments | Guarantee is scoped | Consumer/provider idempotency |
| Partition records by region without owner | Both regions execute same intent | Global ownership/coordination |
| Treat 202 as completed | Only accepted | Poll operation status |
| Treat 504 as no charge | Side effect may have occurred | Provider reconciliation |
| Purge operation records before replay horizon | Deduplication lost | Tombstone/ledger/retention |

## 41. Design process for handling unknown write outcomes

### Step 1 — Identify business effects

Distinguish create, update, increment, reserve, payment, email, publish, and delete. Each operation carries different retry risks.

### Step 2 — Map the request path and ACK milestones

Specify:

```text
Client deadline
Gateway deadline
Application deadline
Driver timeout
Server commit
Replication/write concern
External side effect
```

### Step 3 — Choose a logical operation ID

The operation ID must survive retries, process restarts, and failovers within the business scope.

### Step 4 — Bind identity to tenant/type/payload

Enforce uniqueness/conditional rules, verify request hashes, and check authorization.

### Step 5 — Define the atomic boundary

Are the effect and dedup marker committed in one item, one transaction, or a separate workflow? Leave no invisible crash gap.

### Step 6 — Separate outcome states

Model `COMPLETED`, `REJECTED`, `PENDING`, `UNKNOWN`, and `NEEDS_RECONCILIATION`; never collapse into one boolean.

### Step 7 — Design outcome lookup

The operation status endpoint must read from an authoritative source with proper read policy and immunity to misleading negative caches.

### Step 8 — Choose retry policy

Retry the same ID, only for appropriate error classes, with backoff, deadlines, and budgets. Unknown transaction commits must follow the commit protocol rather than re-running business callbacks.

### Step 9 — Protect downstream systems

Outboxes, event IDs, consumer deduplication, provider idempotency, and saga state.

### Step 10 — Design failover and recovery

Check write concerns, regional replication, owner fencing, RPO/RTO, TTLs, and late replays.

### Step 11 — Design reconciliation

Run jobs sweeping stale pending operations, querying authoritative sources, and marking terminal states based on evidence.

### Step 12 — Test failures at exact milestones

Inject faults before send, after commit before ACK, during transaction commit, during broker ACK, during failover, and on late retries.

### Step 13 — Measure in production

Track unknown counts, oldest pending age, retry amplification, deduplication, duplicate effects, user-visible latency, and reconciliation backlog.

## 42. Implementation review checklist

Before shipping a NoSQL write endpoint to production, answer:

- **Does each business intent have a stable ID?**
- **Is that ID properly reused across retries?**
- **Is a genuine unique/conditional constraint enforced at the source?**
- **Is same key / different payload detected and rejected?**
- **Are the dedup marker and business effect atomic or protected by a safe workflow?**
- **Are known rejections distinguished from ambiguous timeouts?**
- **Is outcome lookup authoritative, avoiding stale caches/indices?**
- **Is "record not found" prevented from being misread as confirmed failure?**
- **Are unknown transaction commits handled per the driver protocol?**
- **Do external payments/emails/webhooks have their own idempotency?**
- **Have broker redeliveries and consumer crashes been tested?**
- **Are retry budgets and deadlines enforced across layers?**
- **Do long-pending operations have reconciliation?**
- **Does cross-region failover preserve intent and ownership?**
- **Is operation ID retention long enough for the replay window?**
- **Do metrics/traces distinguish attempts from logical effects?**
- **Does the UI avoid telling users to create a new intent when outcome is UNKNOWN?**
- **Has the commit-succeeded/ACK-lost scenario actually been tested?**

If any key condition is missing, never claim "the API retries so it won't create duplicate data."

## 43. Practice exercises

### Exercise 1 — Identify unknown outcomes

The database committed Order `O1001`, but the response was lost.

**Question:** Which exceptions might reach the client? Can we say the Order was not created?

**Hint:** The client may see a timeout/network error. Never assume not created; perform lookup/idempotent retry.

### Exercise 2 — Two timelines

A: request never reached the DB and timed out. B: request committed, then ACK was lost.

**Question:** Why can the client observe the exact same symptom?

**Hint:** Neither receives a success response; silence does not reveal how far server execution got.

### Exercise 3 — Order creation retry

Client sends `R100` first, then retries with `R101`.

**Question:** What is the risk?

**Hint:** Two logical operations can create two orders. Retries must reuse `R100`.

### Exercise 4 — Duplicate key

Retrying the same operation ID returns a duplicate key error.

**Question:** Should `COMPLETED` be returned immediately?

**Hint:** Not yet. Read the existing authoritative record, compare tenant/`requestHash`, and check status/`resourceId`.

### Exercise 5 — Stale read replica

Write timed out; reading the secondary returns `NOT_FOUND`.

**Question:** Is failure proven?

**Hint:** No. The secondary may lag, and an in-flight write could commit after the read.

### Exercise 6 — Marker before effect

Service writes `PROCESSED` and crashes before decrementing stock.

**Question:** What goes wrong?

**Hint:** Retries are blocked even though the effect never happened; requires atomic state/effect or a safe workflow.

### Exercise 7 — Effect before marker

Service decrements stock, then crashes before writing the marker.

**Question:** What goes wrong?

**Hint:** Retries can decrement stock again; requires a transaction or idempotent step.

### Exercise 8 — Idempotency vs. CAS

`R100` retries the same intent; `R101` also tries to reserve from `stock=5`.

**Question:** Why is an idempotency record alone insufficient?

**Hint:** `R100` and `R101` are distinct intents; conditional stock updates are still required.

### Exercise 9 — MongoDB write concern timeout

The primary sees the record, yet the client receives `wtimeout` when requesting majority.

**Question:** Can you assert either a majority commit or a rollback?

**Hint:** No. Check actual state against write concern/replication/failover and perform a lookup.

### Exercise 10 — MongoDB unknown commit

The driver loses the response while committing a transaction.

**Question:** Why shouldn't you automatically re-run the entire business transaction with a new ID?

**Hint:** The old transaction may have committed; retry the commit or reconcile per protocol.

### Exercise 11 — DynamoDB conditional PutItem

Two requests with the same `PK` and condition `attribute_not_exists(PK)`.

**Question:** Can both `PutItem` calls win on the same item?

**Hint:** No, under atomic conditional write semantics. Timeouts must still be distinguished from conditional failures.

### Exercise 12 — DynamoDB GSI

An operation is created on the base table, yet querying the GSI immediately misses it.

**Question:** Can you conclude the operation was not created?

**Hint:** No. GSIs are eventual. Use base-item reads with appropriate consistency.

### Exercise 13 — Cassandra LWT

`INSERT ... IF NOT EXISTS` times out.

**Question:** Can you assume `[applied]=false`?

**Hint:** No; no LWT result was received. Retry with the same key and/or verify state per policy.

### Exercise 14 — Redis marker

The service runs `SET op:R100 NX`, then records a payment at a provider.

**Question:** Is Redis atomic with the provider?

**Hint:** No. Crashes between the two systems and Redis durability/failover must both be handled.

### Exercise 15 — Broker duplicate

A consumer commits to the DB, crashes before ACKing the broker, then receives the event again.

**Question:** What protection is needed?

**Hint:** Event ID/inbox deduplication + atomic business effect within an appropriate boundary.

### Exercise 16 — Outbox

An order committed, yet the event was not published because the publisher crashed.

**Question:** How does a transactional outbox help, and what risk remains?

**Hint:** It persists the event intent alongside the order; publishers/consumers can still encounter duplicate events.

### Exercise 17 — Payment timeout

The provider captured payment, yet the ACK was lost.

**Question:** Should you re-capture with a new provider key?

**Hint:** No. Look up or retry with the same provider idempotency reference per contract.

### Exercise 18 — HTTP 202

The API returns `202 Accepted` for operation `R100`.

**Question:** Can you display "order completed"?

**Hint:** No; it is only accepted for processing per contract. Poll status.

### Exercise 19 — Retry amplification

Browser retries 2 times, service retries 3, driver retries 2.

**Question:** Under a multiplicative model across layers, how many attempts could occur?

**Hint:** Up to roughly `2 × 3 × 2 = 12`, depending on actual policy.

### Exercise 20 — Idempotency TTL

Dedup records expire after 1 hour; a mobile client goes offline for 2 days and then retries.

**Question:** What can happen?

**Hint:** The request is treated as new and creates a second effect; align retention and policies.

### Exercise 21 — Cross-region failover

Write `R100` was ACK'd locally in A, B has not synced yet, A goes down, and the client retries at B.

**Question:** What must be checked?

**Hint:** Write concern, cross-region durability, ownership/idempotency scope, conflict resolution, and RPO.

### Exercise 22 — Negative cache

Operation `R100` just committed, yet a cached `GET` still returns `NOT_FOUND`.

**Question:** Is the cache read trustworthy enough to conclude failure?

**Hint:** No. Bypass/control negative caches and read authoritatively.

### Exercise 23 — CAS conflict

Two actors both use `expectedVersion=7`; A commits version 8, and B receives an explicit condition failure.

**Question:** What should B do?

**Hint:** Re-read, evaluate business rules, and retry/reject; never blindly overwrite from version 7.

### Exercise 24 — Outcome status

An operation passed its deadline with no proof of success or failure.

**Question:** Should it be marked `FAILED` or `NEEDS_RECONCILIATION`?

**Hint:** Never mark failed solely due to a deadline; keep a status indicating verification is needed.

### Exercise 25 — Retrying at the right boundary

A transaction callback both updates the DB and sends an email; the driver can retry the callback.

**Question:** What is the risk?

**Hint:** The email may be sent multiple times. Write an outbox intent and process downstream idempotently.

### Exercise 26 — Cancellation logic

Reserve `R100` times out; the user sends cancel `R101`; an old worker retries reserve `R100`.

**Question:** What is needed besides an idempotency ID?

**Hint:** A state machine/version/ordering guard so cancellation cannot be undone by recreating the reservation.

### Exercise 27 — Observability

In one minute there are 100 logical operations, 170 DB attempts, and 5 unknown outcomes.

**Question:** Why is it wrong to say the system processed 170 orders?

**Hint:** DB attempts include retries; logical operations are the business unit.

### Exercise 28 — Testing ACK lost

An integration test only cuts the network before the DB receives the request.

**Question:** Does this test cover ambiguous commits?

**Hint:** No. You must drop the response **after commit** and verify safe retries.

### Exercise 29 — Payload hash

`R100` initially reserves `quantity=2`, then retries `R100` with `quantity=5`.

**Question:** What should the server do?

**Hint:** Reject key reuse with a mismatched payload; never silently update the old intent.

### Exercise 30 — End-to-end design

Design `POST /orders`, `GET /operations/{id}`, payment capture, and outbox in NoSQL.

**Question:** Propose the operation key, atomic boundary, states, retry strategy, payment verification, and failover handling.

**Hint:** Same logical operation ID; unique/conditional store; transaction or saga; stable provider key; outbox; authoritative lookup; `UNKNOWN/PENDING` and reconciliation.

## 44. Conclusion

**A timeout is not proof that a write operation failed.** In distributed systems, the database may have applied or committed the change before the response was lost, or the request may never have reached the server at all. If an application treats every timeout as a confirmed failure and re-creates orders, deducts stock, transfers funds, or captures payments under a new ID, the result can be duplicate data and side effects that cannot simply be undone.

A resilient strategy **binds every intent to a stable operation ID**, protects uniqueness and write conditions at the source, places the idempotency marker and business effect inside an atomic boundary whenever possible, and uses workflows, outboxes, inboxes, or transactions across multi-component steps. When outcomes remain uncertain, APIs need **lookup, properly scoped retries, `PENDING`/`UNKNOWN` states, and reconciliation** instead of arbitrarily assigning `FAILED`.

A trustworthy system does not necessarily prevent every timeout. What it must do is **preserve invariants, never duplicate effects for the same intent, provide a path to verify outcomes, and report honestly when it does not yet know whether an operation succeeded**.
