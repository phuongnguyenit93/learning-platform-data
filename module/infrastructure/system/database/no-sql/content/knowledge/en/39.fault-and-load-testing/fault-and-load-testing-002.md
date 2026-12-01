# Simulating Faults Before Send, After Write Apply, and Before Receiving Response

A Java application sends an order-creation command to a service backed by MongoDB. The connection drops, the Java side sees a `SocketTimeoutException`, and it immediately retries the command. A few seconds later, the user sees **two identical orders**. Another time, the API returns an error even though the order already exists; the user tries creating it again and gets yet another order. In a third case, the client fails before sending a single byte, so retrying would have been completely safe as long as the business intent stayed the same. All three situations might be loosely called "request failed" on screen, yet their meaning for the data is fundamentally different.

This lesson belongs to the **Fault and Load Testing** chapter, **NoSQL Database** module. We will simulate faults at three specific points in the lifecycle of a write operation:

1. **Before send**: the client fails before the request is actually transmitted.
2. **After write apply**: the server/database has executed the write up to a defined confirmation boundary, yet execution may still fail afterward.
3. **Before receiving response**: the write may have succeeded and the response may have been created/sent, but the client never receives it or cannot be certain of the outcome.

The goal is not merely to make the application throw exceptions; the goal is to **inject faults at the exact boundary, observe both sides, and prove the system preserves business invariants** across retries, concurrent requests, failover, and realistic load.

> **Principle:** Request state on the client and commit state in the database are **two different facts**. A communication exception must never automatically be interpreted as "the write did not happen," nor as "the write definitely happened." Test design must inspect **observable state and side effects after the fault**.

The APIs, commands, and timeout values in this lesson are illustrative examples only. Fault injection, durability, retry, and visibility capabilities depend on the actual engine, driver, SDK, version, topology, and configuration; do not perform destructive tests in production outside an approved operational process.

## 1. Distinguishing Four Milestones in a Write Request

~~~text
Client                         Network                        Server / Database
  |                               |                                |
  | A. create logical command     |                                |
  |---- B. send request --------->|---- request arrives ---------->|
  |                               |                     C. validate/auth
  |                               |                     D. apply/commit
  |                               |<---- E. create/send response --|
  |<------- F. receive response --|                                |
  | G. interpret outcome          |                                |
~~~

The milestones need precise names:

- **A**: Business intent is created, e.g., `PlaceOrder` with a stable `operationId`.
- **B**: Client begins transmitting the request.
- **C**: Server may reject before writing due to authentication, authorization, validation, or conflict.
- **D**: Database executes or acknowledges the write according to a specific consistency/durability contract.
- **E**: Server builds and sends the response.
- **F**: Client receives the response.
- **G**: Client interprets the outcome and may retry or continue the workflow.

Do not equate **applied in RAM**, **written to log**, **majority-acknowledged**, **durable**, **visible to all readers**, and **business side effects completed**. These can be distinct moments in time.

## 2. Three Fault Points to Actively Distinguish

| Test Point | Where Fault Is Injected | Did Server Definitely Receive Request? | Did Write Definitely Happen? | Client Conclusion |
|---|---|---|---|---|
| F1 — **before send** | Immediately before the transport/send call | No, if the harness proves nothing was sent | Not from this request | Safe to retry the same command |
| F2 — **after write apply** | Hook after verified write, before response | Yes | Yes, within the verified boundary | Client may still observe an error |
| F3 — **before receiving response** | Proxy drops response or cuts return path | Possibly | **Cannot be inferred from timeout alone** | Outcome may be UNKNOWN |

Important: F3 is the point where **the client receives no proof**, not necessarily the point where the server committed. A packet dropped on the return path can happen whether the server returned `200 OK`, `409 Conflict`, or `500 Error`. The harness must record the server outcome independently to know the ground truth for each case.

## 3. F1: True Before-Send Faults

An accurate simulation:
~~~text
T0: Client creates commandId = op-101.
T1: Inject failure in client interceptor before transport.send().
T2: No request is opened or sent to the API.
T3: Java returns the simulated error.
T4: Retry with the same op-101.
T5: Server processes the request for the first time.
~~~

If the client interceptor guarantees the send path was never invoked, F1 is the case where **the request certainly had no effect**. However, a socket timeout while the client is already sending **cannot automatically be labeled F1**, because part or all of the request may have reached the server.

An F1 test must place its hook **before any call that can put bytes on the wire**, rather than cutting the network after `sendAsync` has already started.

## 4. F2: Faults After Write Has Been Applied

~~~text
T0: Server receives command op-101.
T1: Authn/authz and validation pass.
T2: Database accepts/commits the write per the test contract.
T3: Test hook verifies write result and intercepts before HTTP response.
T4: Process crashes or throws an exception.
T5: Client sees only timeout/connection reset/5xx.
T6: Readback and retry are executed.
~~~

This is the classic hazard for **blind retries**: the effect already happened, yet the client does not know.

To simulate F2 accurately, you must define what "after apply" means:
- After an in-memory local UPDATE? It may not yet be durable.
- After a `w:1` write ACK? Depending on the engine, it could roll back during failover.
- After a majority/journal/durable ACK? Stronger guarantee depending on config and version.
- After a transaction commit response? Committed, but the result has not yet reached the HTTP layer.

**Never label a test "after durable commit" if the hook sits before the durability boundary.**

## 5. F3: Response Lost Before Reaching the Client

~~~text
T0: Server processes request.
T1: Server produces response (may be success or failure).
T2: Proxy on the return path drops/delays/resets it.
T3: Client times out and cannot read the response.
T4: Client must decide the next step.
~~~

The server may have:
- Committed successfully.
- Rejected due to a duplicate idempotency key.
- Rejected due to missing permissions.
- Rolled back due to a conflict.
- Not finished due to a server crash.

Hence F3 typically produces an **unknown outcome from the client's perspective**, unless the harness has an independent verification channel. The safe handling strategy is to **retry with the same logical identity or query operation status through a dedicated API**, never to issue a brand-new command.

## 6. Defining Outcome States

A logical command can have states such as:
- `NOT_SENT`: only when the client/test harness knows for sure it was never sent.
- `RECEIVED`: server received it, not yet decided.
- `REJECTED`: server rejected before any business effect.
- `COMMITTED`: business write committed per contract.
- `FAILED_FINAL`: error that must not be retried as-is, such as a validation conflict.
- `UNKNOWN`: client does not know the commit outcome.
- `RECONCILING`: system is querying/reconciling the outcome.
- `COMPLETED`: client has a sufficiently certain result to return or advance the workflow.

These states **do not necessarily live in a single database record**; they are a vocabulary for describing logical state. Never assign `FAILED_FINAL` solely because of a TCP timeout.

## 7. The Same Exception Can Map to Different Realities

| What the Client Sees | What May Have Happened on the Server | Should Retry Create a New Operation ID? |
|---|---|---|
| Timeout before connect via local interceptor | Server never saw the request | No new ID needed; keep original ID |
| Timeout while write is sending | Not received, partially received, or fully received | **No** |
| Connection reset after commit | Write may already be committed | **No** |
| HTTP 503 from gateway | Backend may have processed before gateway failed | **No** when retrying the same intent |
| HTTP 409 from duplicate key | Could be a replay or payload conflict | Do not generate a new ID just to bypass it |
| HTTP 400 validation | Usually no business effect if contract is sound | Fix request; new intent must be distinct |
| Full HTTP 200/201 received | API confirmed outcome per contract | Do not retry just because user clicked again |

Do not rely solely on HTTP status codes; semantics must be defined in the API contract. A `500` after commit could come from a response serialization failure and does not prove the write rolled back.

## 8. Business Intent Differs from Individual HTTP Attempts

Example:
~~~text
Logical intent: create one order from checkout session X.
operationId = checkout-X-001.

Attempt #1: request sent, ACK lost.
Attempt #2: retry.
Attempt #3: retry after failover.
~~~

All three attempts must keep the **same `operationId`** if they represent one intent, so the server can return the **same effect/result**.

If every retry calls:
~~~text
new UUID -> POST /orders
~~~

then the server may treat them as three independent order creations, causing duplicates.

## 9. Idempotency: A Property to Verify, Not a Header Name

API-scope definition:
> Given the same `tenant`, `operation`, `idempotencyKey`, and matching payload, multiple submissions of the same logical command produce **at most one business effect**, and retries receive responses consistent with the contract.

Example:
~~~http
POST /orders
Idempotency-Key: checkout-tenant7-001
~~~

The server must handle:
- First attempt succeeds and stores the result.
- Replay after response loss.
- Two requests with the same key arriving concurrently.
- Same key with a different payload.
- Key TTL expiration.
- Crash mid-processing.
- Retry after failover/region switch.
- Data/response retention under privacy policies.

A header by itself does not create idempotency. **There must be persistent identity storage, uniqueness, and atomic effect application.**

## 10. A Trustworthy Source of Identity

Do not let clients arbitrarily choose `userId` or `tenantId` as the sole scope. An idempotency identity should include:
- Tenant/account scope **from a verified authorization context**.
- Operation type (`order.create`, `payment.capture`, ...).
- Client-provided stable key with length/format bounds.
- Payload fingerprint/canonical semantics.
- Server-side record for the result/outcome.

Example key composition logic:
~~~text
dedupKey = (verifiedTenantId, operationType, idempotencyKey)
~~~

The same key string can be used across different tenants without colliding; within the same scope, a mismatched payload must return a conflict instead of returning someone else's result.

## 11. Payload Fingerprinting to Prevent Misuse of Keys

Two attempts:
~~~json
{"key":"K1","productId":"P7","quantity":1}
{"key":"K1","productId":"P7","quantity":10}
~~~

If the server compares only the key and returns the prior result without checking the payload, the caller could unknowingly receive the wrong order.

Requirements:
- Canonicalize business-significant fields.
- Normalize numeric types/units and array ordering per contract.
- Use proper domain separation and hashing.
- Do not hash raw secrets into telemetry.
- Do not leak raw payloads in error messages.

When the same key arrives with a different fingerprint, the API should return a **structured conflict** and execute no new effect.

## 12. Idempotency Record State Machine

~~~mermaid
flowchart TD
    N["No key yet"] --> P["PROCESSING"]
    P --> C["COMPLETED + saved result"]
    P --> F["FAILED_FINAL + saved decision"]
    P --> U["UNKNOWN / needs reconciliation"]
    U --> C
    U --> F
    U --> P2["Safe recover/retry"]
    C --> R["Replay same result"]
    F --> RF["Replay final failure"]
~~~

`PROCESSING` needs an owner/lease/timeout mechanism to avoid hanging forever after a crash. However, an expired lease **does not prove the old worker failed to commit**: a takeover worker must inspect durable operation state, and if the old writer could still be alive, fencing or atomic conditions are required.

## 13. Atomicity: Effect and Evidence Must Travel Together

Broken design:
~~~text
1. Write business record.
2. Return success.
3. Persist idempotency record.
~~~

A crash between 1 and 3 means retries see no dedup record and apply the effect a second time.

A stronger design:
~~~text
Atomic unit:
  apply business mutation
  persist stable operationId/result evidence
commit
~~~

This can be implemented via:
- A single document/record holding both the business effect and the uniquely indexed operation ID.
- A transaction where the database genuinely supports it.
- Conditional update + operation record structured within one atomic boundary.
- Saga/outbox and reconciliation when effects span multiple stores.

**Never assume two independent databases commit together just because two API calls run sequentially.**

## 14. Simplifying Create Operations with a Deterministic Business ID

If a logical order has a stable ID `order-{operationId}`:
~~~text
First attempt INSERT _id = order-op-101 -> success.
Replay INSERT same _id -> duplicate key.
Server fetches existing record and verifies intent -> same result.
~~~

Conditions:
- `_id` is genuinely unique within scope.
- No collisions across tenants/operations.
- Record stores enough data to verify payload/result.
- Retention covers the retry window.
- Delete/recreate semantics are clear.
- Readback uses appropriate consistency.

This is much closer to atomic than generating a random order ID on each retry. Still, it **does not automatically solve side effects outside the order store** such as payment capture, email, or event publishing; those steps also need idempotency/outbox mechanisms.

## 15. A MongoDB Idempotent Create Example

~~~javascript
// Illustrative idea, not a complete HTTP/security handler.
const orderId = `order-${operationId}`;

try {
  db.orders.insertOne({
    _id: orderId,
    verifiedTenantId: tenantFromAuth,
    idempotencyKey: operationId,
    payloadFingerprint: canonicalFingerprint,
    status: "CREATED",
    amountMinorUnits: amountMinorUnits,
    resultVersion: 1
  });
  return { status: 201, orderId };
} catch (error) {
  if (!isDuplicateKeyError(error)) throw error;

  const existing = db.orders.findOne({
    _id: orderId,
    verifiedTenantId: tenantFromAuth
  });

  if (!existing) {
    throw new Error("COMMIT_OUTCOME_REQUIRES_RECONCILIATION");
  }
  if (existing.payloadFingerprint !== canonicalFingerprint) {
    return { status: 409, code: "IDEMPOTENCY_KEY_CONFLICT" };
  }
  return { status: 200, orderId: existing._id, replayed: true };
}
~~~

Notes:
- This snippet illustrates **single-document unique create** only; it lacks full error classification, auth, read concern, and retry policies.
- A duplicate key from another cause must not automatically be treated as a successful replay.
- If the write ACK was not durable and failover occurs, proper consistency/durability and reconciliation per contract are needed.
- You may also store the original response to replay the exact HTTP status/body if the API requires it; returning `200` on replay here is illustrative, **not the only choice**.
- Never log raw request/card data on error paths.

## 16. HTTP Idempotency and SDK Retryable Writes Are Different Layers

A driver may automatically retry certain operations upon connection loss under specific conditions. However:
- Driver retries do not provide business idempotency across **multiple new HTTP requests**.
- Retryable command coverage depends on engine/version/topology and operation type.
- A transaction commit with a lost response has different retry rules than an ordinary write.
- Drivers may attach error labels/metadata indicating commit outcome or retryability.
- Application retries stacked on top of SDK retries can multiply attempt counts.

Tests must measure **attempts at the API, driver, and database layers**, not just count client-generated requests.

## 17. Client Timeout Is Not Server Timeout

Suppose:
~~~text
Client timeout: 700 ms.
Server operation processing: 900 ms.
Database commit: 850 ms.
~~~

The client times out at 700 ms while the server continues and commits at 850 ms. Canceling a `Future` or closing a socket does not necessarily cancel an in-flight transaction.

A server may detect a client disconnect and still complete the business effect. Tests should simulate:
- Client timeout while the server is running.
- Server successfully canceling the operation before commit.
- Server unable to cancel after commit.
- Command canceled before send.
- Connection reset while the response is in flight.

## 18. Failure Before Send Does Not Mean Failure Before Commit

A transport call goes through multiple stages:
~~~text
Local validation -> DNS -> connect -> TLS -> write bytes
-> server read headers/body -> handler -> DB command.
~~~

A `ConnectException` usually suggests no server processed that attempt, yet in systems with retries, proxies, or multiple endpoints, you still need to know which attempt it was and which path was taken.

To prove F1, place the hook **in code before handing off to the transport** and observe zero corresponding server ingress/events. Do not infer the fault phase from exception class names alone.

## 19. F2 Must Verify Durable Apply

An ideal hook:
~~~text
Apply business write.
Await write result under chosen durability policy.
Record test-only commit marker in trusted test sink.
Inject exception/drop connection before producing HTTP response.
~~~

Then the test oracle inspects:
- Business record.
- Operation/idempotency evidence.
- Event/outbox record if within the transaction.
- Replica durability/visibility state per engine.
- Downstream side effects after queue processing.

Simply calling `sleep(100)` and crashing proves nothing about whether the write crossed the durability boundary. **Fault injection must bind to an observable milestone.**

## 20. F3 Must Intercept the Correct Traffic Direction

A proxy can:
- Drop **upstream** requests (client → server).
- Drop **downstream** responses (server → client).
- Delay responses past the client timeout.
- Reset connections after the server has begun sending the response.
- Throttle the stream to cause partial responses.

You cannot simulate **response lost after server success** simply by turning off the whole network before the request arrives. The harness must distinguish ingress/egress, capture server-side proof, and record exact fault timing.

## 21. Controlled Fault Injection Architecture

~~~mermaid
flowchart LR
    TEST["JUnit / load generator"] --> CLIENT["Java client with stable operationId"]
    CLIENT --> PROXY["Fault proxy / transport interceptor"]
    PROXY --> API["Test API service"]
    API --> HOOK["Server-side failpoints"]
    HOOK --> DB["NoSQL test cluster"]
    DB --> ORACLE["Independent readback / operation ledger"]
    API --> OBS["Safe audit / tracing"]
    TEST --> ORACLE
    TEST --> OBS
~~~

Roles:
- **Client interceptor:** creates guaranteed F1 before send.
- **Server failpoint:** creates F2 after the commit milestone.
- **Reverse proxy:** creates F3 lost response.
- **Readback oracle:** checks state independently of HTTP responses.
- **Fault scheduler:** targets the right request, phase, and attempt.
- **Telemetry:** correlates `operationId`, `attemptId`, and safe event types.

Run in a scoped sandbox with synthetic data; never enable broad production failpoints.

## 22. Standard Test Fixture Design

Example:
~~~yaml
caseId: after-commit-before-reply
tenant: test-tenant-7
operationId: op-test-101
businessAction: create-order
request:
  sku: sample-product
  quantity: 2
  amountMinorUnits: 50000
inject:
  phase: AFTER_DURABLE_COMMIT_BEFORE_RESPONSE
  attempt: 1
expected:
  firstClientOutcome: "exception_or_timeout"
  replayOutcome: "same_logical_order"
  businessEffects: 1
  uniqueOrderCount: 1
  durableOperationRecords: 1
  forbidden:
    - duplicate-payment
    - negative-inventory
~~~

These expected fields are defined by the test suite, not a fixed tool schema. `firstClientOutcome` may vary with proxy behavior and timing, while the **final invariants** must be strictly asserted.

## 23. The Test Oracle Must Be Independent of the Failed Request's Response

Not enough:
~~~java
assertThrows(TimeoutException.class, () -> client.createOrder(...));
~~~

A timeout only proves the client **did not receive a result**. Ask the database:
- How many orders exist for the stable operation ID?
- How many payment captures exist?
- How much inventory remains?
- Is there an outbox event?
- Is there an idempotency/result record?
- Were duplicate command attempts recorded?
- Are any in-progress states left unresolved?

Readback may need to wait for convergence per the consistency contract; never read from a stale replica and immediately conclude the write never happened.

## 24. Expected Results Matrix

| Scenario | First Client Attempt | First Server Effect | Retry Same Key | Final Invariant |
|---|---|---|---|---|
| F1 guaranteed not sent | Injected error | 0 | Creates effect for first time | 1 |
| F2 commit then fail | Timeout/reset | 1 | Replays result, creates nothing new | 1 |
| F3 success response lost | Timeout/reset | 1 | Replays result, creates nothing new | 1 |
| F3 validation failure lost | Timeout/reset | 0 | Still rejected per contract | 0 |
| F3 unknown commit response lost | Timeout | Unknown | Safe retry/reconcile | ≤1 effect |
| Two concurrent same-key attempts | Both may receive responses at different times | 1 logical effect | Dedup/processing response | 1 |
| Same key/different payload | Conflict | Only first valid payload takes effect | Reject mismatch | No new effect created |

Experiments must clearly record **what was proven by server-side hooks** and what remained `UNKNOWN` from the client's perspective.

## 25. JUnit Experiment — Behavior Specification

~~~java
@Test
void retryAfterCommittedWriteDoesNotCreateAnotherOrder() {
    String operationId = "op-fi-552";
    OrderCommand command = syntheticOrder(operationId);

    harness.failOnce(
        operationId,
        FailurePoint.AFTER_DURABLE_COMMIT_BEFORE_HTTP_RESPONSE
    );

    assertThrows(IOException.class, () -> api.placeOrder(command));

    // First result was committed according to the test server hook.
    OrderResult replay = api.placeOrder(command);

    assertEquals(
        1L,
        independentOracle.countOrdersByOperationId(operationId)
    );
    assertEquals(
        1L,
        independentOracle.countOrderCreatedEvents(operationId)
    );
    assertEquals(
        independentOracle.findOrderId(operationId),
        replay.orderId()
    );
}
~~~

This code **illustrates the testing methodology**, not a complete JUnit/driver library. You must provide implementations for `harness`, `api`, and `independentOracle` in your project. In eventually consistent systems, tests should use bounded wait/poll loops to verify convergence rather than fixed `Thread.sleep` calls assuming data has synced.

## 26. F1 with a Client Interceptor

~~~java
@Test
void beforeSendFailureHasNoEffectUntilRetry() {
    String operationId = "op-before-send-552";
    OrderCommand command = syntheticOrder(operationId);

    harness.failClientBeforeTransportOnce(operationId);

    assertThrows(IOException.class, () -> api.placeOrder(command));

    assertEquals(
        0L,
        independentOracle.countOrdersByOperationId(operationId)
    );
    assertEquals(
        0L,
        independentOracle.countIngressAttempts(operationId)
    );

    OrderResult result = api.placeOrder(command);
    assertNotNull(result.orderId());

    assertEquals(
        1L,
        independentOracle.countOrdersByOperationId(operationId)
    );
}
~~~

Here, asserting **0 ingress** relies on a hook placed before any send call and a reliable ingress telemetry source. With a random network fault while a request is in flight, you cannot assert 0 ingress in the same way.

## 27. F3 with a Response-Dropping Proxy

~~~text
Harness setup:
  Route request op-552 through a test proxy.
  Let full request reach server.
  Observe server response completed or chosen milestone.
  Drop only server -> client bytes.
  Leave database service reachable to independent oracle.

Assertions:
  Client receives timeout/connection error.
  Server-side outcome recorded independently.
  Retry uses same operationId and payload fingerprint.
  No duplicate order/payment/inventory effect.
~~~

You can use any supported network proxy/fault-injection framework in the test environment, provided fault direction is specified. Some proxies only guarantee severing the connection rather than dropping the response **after durable commit**; in those cases, pair them with a server failpoint.

## 28. Faults at Client, API, and Database Are Not the Same

| Layer | Fault Example | What Is Known for Certain |
|---|---|---|
| Client beforeSend | Interceptor throws | Not handed off to transport |
| Client socket | Timeout/reset | Outcome may be unknown |
| Gateway | Timeout, retry, or 502/503 | Backend may already have processed |
| API handler | Crash before validation/write | Likely no effect, if proven |
| API handler | Crash after commit | Effect may already be durable |
| Database client | Write command timeout | Outcome depends on write concern/driver |
| Database replica | Failover/rollback | ACK semantics matter |
| Stream/consumer | Apply then crash before ack | Duplicate delivery on replay |
| Downstream payment | Timeout after capture | External effect may have succeeded |

Each type must be tested **at its own validity boundary**. Random "kill pod" actions only create coarse failures and do not replace targeted tests at the three boundaries.

## 29. Write Acknowledgement Does Not Mean Business Completion

Example:
~~~text
DB insert order commit.
Outbox event published to queue.
Payment service capture.
Email sent.
API returns success.
~~~

If F2 happens right after the DB insert, payment may not be captured yet. If F3 happens after all steps, everything may be finished. Therefore define:
- In what order state does the endpoint return success?
- Is payment capture synchronous?
- Is the outbox committed atomically with the order?
- Does the consumer have its own idempotency?
- If payment times out, is the order `PENDING_PAYMENT` or `PAID`?
- Where does the client query operation status?

Never count just a single document and conclude there are no duplicate side effects across the entire workflow.

## 30. A Business State Machine Enables Safe Retries

~~~mermaid
flowchart TD
    N["NEW"] --> R["RECEIVED"]
    R --> P["PENDING_PAYMENT"]
    P --> PAID["PAID"]
    P --> FAIL["PAYMENT_FAILED"]
    R --> REJ["REJECTED"]
    PAID --> RES["Result can be replayed"]
    FAIL --> RETRY["Retry under business rules"]
    REJ --> FINAL["Final rejection"]
~~~

Transitions should include expected state/version and operation identity. If the API times out in `PENDING_PAYMENT`, a retry resolves to the **same order** and continues/observes the payment attempt instead of creating a new order.

With payment providers, the capture idempotency key must follow the provider's scoping, expiration, and semantics; do not rely solely on local DB dedup and then send two captures.

## 31. Counter Decrements and Inventory Reservation

A dangerous command:
~~~text
DECR inventory by 1.
~~~

If F2 occurs after the decrement and the client retries, inventory can be decremented twice.

Approaches:
- Stable reservation ID; insert unique reservation and update inventory inside an atomic boundary where supported.
- Conditional update against expected stock/state.
- Idempotent command ledger tracking whether the decrement was already applied.
- Saga with compensating actions and reconciliation across multiple stores.
- Versioned state transitions instead of blind increments/decrements where possible.

**`SET quantity=oldQuantity-1` is unsafe if `oldQuantity` is stale**. Conditional writes and audits keyed by operation ID must enforce non-negative inventory and prevent double-reservation.

## 32. Atomicity and Idempotency in DynamoDB

DynamoDB provides conditional writes and transactional APIs under supported conditions. An illustrative design:
- Create item `ORDER#{operationId}` only if it does not exist.
- Verify payload fingerprint if the item already exists.
- Use `ConditionExpression attribute_not_exists(PK)` for creation.
- If reservation/operation ledger updates must happen atomically in the same transaction, use `TransactWriteItems` within supported limits.
- Distinguish the transactional API's `ClientRequestToken` from a business-level idempotency record with its own retention and semantics.
- On timeout, never generate a new random order ID.
- Inspect item state with appropriate consistency options on the right table/region.

A rejected conditional write **does not always mean the order exists from a replay**; it could conflict on another invariant. Tests must inspect error codes/condition reasons and read back authoritative state.

## 33. DynamoDB: Simulating Response Loss After Conditional Put

~~~text
1. Test API receives op-552.
2. PutItem with condition that item does not exist.
3. DB confirms success per API contract.
4. Test hook drops HTTP response.
5. Client retries with same op-552.
6. Conditional Put sees item already exists.
7. API verifies fingerprint and returns saved result.
8. Oracle observes exactly one business order.
~~~

Additional cases to cover:
- Two attempts with same key, different payload.
- Timeout before DynamoDB accepts the write.
- Global table/multi-region behavior per service contract.
- TTL cleanup of idempotency records.
- Throttling and SDK retries.
- Newly created item may not immediately appear on eventually consistent reads.

Never design an API to return `success` after any conditional check failure without verifying it is a valid replay.

## 34. MongoDB: Write Concern and Ambiguous Outcomes

In MongoDB, scenarios to test include:
- Writes using the production-configured write concern.
- Driver losing connection before receiving the write result.
- Failover after a weaker-level ACK.
- Retryable writes where supported by topology/mode.
- Lost transaction commit responses and driver error labels.
- Readback using primary/matching consistency.
- Unique indexes and transactions when business effects span multiple records atomically.

For instance, F2 "written after `w:1` ACK" offers a different guarantee than "written under the approved majority/journal policy." Do not test this with a mock repository, since mocks do not simulate durability or replication rollbacks.

## 35. MongoDB: Lost Transaction Commit Response

A flow:
~~~text
start transaction
update order
insert audit/outbox
commit request
server commits
reply lost
client receives commit error/unknown outcome
~~~

An incorrect reaction is launching a **brand-new business transaction with a new operationId**, which can duplicate effects. Follow driver guidance on commit retries/transaction labels and business idempotency to:
- Recognize uncertain outcomes.
- Retry commit per supported protocol when appropriate.
- Avoid emitting external side effects inside retryable callbacks.
- Query durable operation records when needed.
- Preserve idempotency key and payload fingerprint.

Never assume every `commitTransaction` error can be blindly retried, or that every transaction callback executes only once.

## 36. Cassandra: Timeouts and Consistency Levels

In Cassandra:
- The coordinator may time out even if one or more replicas already wrote the data.
- `ONE`, `LOCAL_QUORUM`, `QUORUM`, and replication factor govern acknowledgement strength.
- A client reconnecting/retrying after timeout may encounter the earlier write already applied.
- Last-write-wins/timestamps, tombstones, and counter semantics must be understood.
- Some conditional operations use lightweight transactions (LWT/Paxos) as supported by the engine.
- Reading at an insufficient consistency level may return stale state.

Therefore never infer a rollback from `WriteTimeout`. Tests must verify consistency scope, replica failures, readback, and eventual convergence. For non-idempotent counter updates or increments, retries can cause double effects without a dedicated dedup/protocol layer.

## 37. Cassandra: Using LWT for Logical Claims When Appropriate

Illustrative CQL skeleton:
~~~sql
INSERT INTO command_claims (
  scope_id, operation_id, payload_fingerprint, state
) VALUES (
  'tenant-7', 'op-552', 'hash-opaque', 'CLAIMED'
) IF NOT EXISTS;
~~~

LWT can ensure only one caller claims a given operation within a row/key scope, but:

- A successful claim **does not atomically commit business effects in other tables**.
- Crashing after claiming and before the business write leaves a stuck `CLAIMED` record.
- Recovery/reconciliation and token/lease guards are required.
- Cross-partition atomicity is not provided automatically.
- Expiring claims via TTL can allow old operations to rerun if retried after retention.
- LWT latency/throughput overhead must be measured.

An unconditional `SELECT` followed by `INSERT` cannot replace an atomic claim under concurrency.

## 38. Redis: Atomic Commands Can Still Have Unknown Outcomes

Redis executes many commands atomically on the server per command semantics, yet the client can lose the reply after execution.

~~~text
Client: INCR order-counter.
Redis: counter increments.
Reply lost.
Client: retries INCR.
~~~

The counter can increment twice.

Business-appropriate solutions:
- Use `operationId` and store processed markers/results alongside the effect inside an atomic Lua script/transaction when within the same Redis atomic boundary.
- Do not rely solely on a Redis cache marker to guarantee effects in another database.
- Inspect persistence/replication/failover to understand durability, not just in-memory execution.
- If Redis is purely a cache, cache-idempotent retries may be acceptable, unlike a financial ledger.
- Check Redis Cluster hash-slot restrictions for multi-key scripts/transactions.

`SET key value` can be idempotent by value, whereas `INCR`/`LPUSH`/`XADD` typically require careful handling of duplicate effects.

## 39. Redis: SET NX Does Not Guarantee an Exactly-Once Workflow

A common pattern:
~~~text
SET dedup:{opId} processing NX EX 600
If successful, write order to MongoDB.
~~~

Failure modes:
1. Redis marker is created.
2. MongoDB write fails.
3. Retry sees the marker already exists and skips creating the order.
4. After TTL expires, the marker disappears and a late retry creates a new order.

Or the reverse: MongoDB commits, the Redis marker is lost due to failover/expiration, and a retry creates a duplicate.

To protect the business effect, the **authoritative store** must hold the unique business identity/operation record or follow a proper recovery protocol; a Redis marker is a helper layer, not proof of a cross-store transaction.

## 40. Distinguishing Idempotent Operations from Conditional Operations

- Repeating `SET status="PAID"` may leave business state unchanged if no other side effects occur.
- `UPDATE status=PAID IF status=PENDING` can block duplicate transitions.
- Repeating `INCREMENT balance += 100` twice produces wrong results.
- `INSERT row unique by operationId` can block duplicate records.
- Repeating `DELETE key` may be idempotent on final state, yet audit records or events might fire twice.
- Repeating `PUBLISH notification` causes duplicate downstream side effects.

Tests must check not only the final state of a single key, but **all side effects defined in the contract**.

## 41. Failpoints Should Trigger Once per Attempt

If a failpoint stays permanently enabled:
~~~text
Attempt #1 commits then drops reply.
Attempt #2 commits then drops reply.
Attempt #3 commits then drops reply.
~~~

The test never observes the replay response and cannot distinguish business logic from persistent network failure.

Include:
- `failOnce(operationId, attempt=1, phase=...)`.
- Server hooks enabled only for synthetic test identities.
- Expiration/automatic cleanup.
- Metrics/test logs confirming the hook fired **exactly once**.
- Activation mechanism distinct from production paths.
- Sufficient timeout window to hit the intended phase deterministically.

Test **persistent faults** separately to verify retry budgets, queue exhaustion, and degraded modes.

## 42. Building a Fault × Retry Policy Matrix

| Fault | 0 Retries | 1 Retry Same Key | 3 Retries Same Key | 3 Retries New Key |
|---|---|---|---|---|
| F1 before send | No effect | One effect | One effect | Possible multiple effects if each attempt is a new command |
| F2 post-commit | Client UNKNOWN | One effect | One effect | Duplicate risk |
| F3 reply loss | Client UNKNOWN | One effect or matching final result | Invariant preserved | Duplicate risk |
| F3 denial response | No effect | Same denial per contract | No effect | Does not bypass authorization |
| Same-key concurrent | N/A | One logical winner | One logical winner | Each key may be treated as a separate business command |

This table represents **requirements of an idempotent system**, not properties every database or endpoint guarantees automatically.

## 43. Retry Policies Need Bounds and Jitter

A suggested policy:
~~~text
maxAttempts = 3
baseDelay = 100 ms
maxDelay = 2 s
perRequestDeadline = 5 s
exponentialBackoffWithJitter = true
retrySameOperationId = true
~~~

Numbers are illustrative only. When implementing:
- Track a deadline for the entire logical operation rather than resetting infinitely per retry.
- Retry only transient errors per error classification.
- Never retry validation/authz failures indefinitely.
- Keep payload and `operationId` consistent.
- Use jitter to dampen thundering herds.
- Apply circuit breakers/bulkheads when dependencies are down.
- Return `UNKNOWN`/`PENDING` when the budget is exhausted and outcome remains uncertain.

**A retry budget is a load control**, not a substitute for idempotency or reconciliation.

## 44. Timeouts Tuned for Latency Do Not Automatically Optimize Correctness

If the client timeout is too short, it expires frequently even while the server is committing properly, increasing retry traffic and duplicate risk if the server is not idempotent.

If too long:
- Threads, sockets, and connection pools stay tied up.
- Users wait longer.
- Subsequent retries may miss the workflow's RTO.

Measure:
- Server processing latency p50/p95/p99.
- Database commit latency.
- Network tail latency.
- Queue delays.
- Retry amplification.
- Outcome unknown rate.
- Total logical operation latency, not just single-attempt time.

The goal is meeting SLOs and preventing duplicate effects, **not merely reducing exception counts**.

## 45. Retry Amplification Under Load

Suppose 10,000 logical commands/s experience a 10% timeout rate, and each timeout triggers two extra attempts:
~~~text
Initial rate: 10,000 attempts/s.
Extra attempts: 10,000 × 0.1 × 2 = 2,000.
Total offered rate: 12,000 attempts/s.
~~~

This simple example assumes retries themselves do not keep timing out. With multiple retry layers (API gateway, Java client, driver), total attempts can grow much higher.

Load tests must distinguish:
- **Logical commands/s**.
- **HTTP attempts/s**.
- **Database commands/s**.
- **Committed business effects/s**.

Never treat 12,000 HTTP attempts/successes as 12,000 distinct new orders.

## 46. Load Generators Must Preserve Identity

A broken load test:
~~~text
Every retry spawns a new request generator call with a new UUID.
~~~

That makes it impossible to evaluate real idempotency.

A proper generator:
- Creates a logical command + stable ID.
- Emits 0..N transport attempts with that same ID.
- Injects predefined faults.
- Tracks outcomes per attempt.
- Verifies final authoritative state by logical ID.
- Separates unique business operations from request attempts.
- Records expected effect counts.
- Tests both distinct keys and same-key concurrency.

For same-key/different-payload scenarios, intentionally mutate the payload to verify `409` and zero new side effects.

## 47. Open-Loop and Closed-Loop Load Can Yield Different Conclusions

**Closed-loop generator:** sends a new request only after the previous one completes. When the server slows down, offered load drops automatically, potentially masking overload.

**Open-loop generator:** dispatches logical commands on a schedule independent of response times, revealing queueing and saturation clearly, though requiring bounded clients/resources.

Both are useful, provided you:
- Record offered vs. completed logical QPS.
- Measure p95/p99 and timeouts.
- Account for coordinated omission when measuring tail latency.
- Separate retry amplification from the base arrival rate.
- Include warm-up phases and realistic workload distributions.
- Record fault-free baselines alongside injection windows.

Never look only at throughput when the API slows down and conclude a fault had no impact.

## 48. Combining Load with Faults Exposes Race Conditions

Examples:
1. Two requests with the same `operationId` arrive simultaneously.
2. One request commits and loses its response; the second starts processing before the dedup record completes.
3. Server crashes right at the boundary between business write and idempotency record.
4. Driver retries while the gateway is also retrying.
5. Redis marker TTL expires while the original request is still running.
6. Database failover causes readback to return stale state.
7. CDC consumer receives duplicate events after a restart.
8. Sustained high load times out a `PROCESSING` record and triggers a worker takeover.
9. Client replays an old command days later.
10. A hot shard causes timeouts concentrated on a single tenant.

These tests uncover **atomicity and ownership bugs**, not just single-request throughput limits.

## 49. Concurrent Same-Key Requests Must Resolve to One Winner

~~~text
Client A: POST /orders key=K.
Client B: POST /orders key=K, same payload.
~~~

A safe design provides:
- Atomic unique claim/insert for `K`.
- Two requests never execute the business effect together.
- The second request may wait, receive `202`/`409`-processing, or replay the saved result per contract.
- Key/payload mismatches are rejected.
- A crash by the winner is recovered via durable outcome state.
- Two workers cannot take over without fencing.

Tests must verify both **effect count** and **response semantics**, never accepting two created orders cleaned up later by deleting one.

## 50. Fencing When an Old Worker Wakes Up

Timeline:
~~~text
Worker A claims operation K with a 30-second lease.
A pauses for 40 seconds.
Worker B takes over and processes K.
A resumes from pause and sends its write.
~~~

If A can still write, both workers may apply the effect.

Requirements:
- Versioned/monotonic fencing token or ownership epoch issued by a trusted source.
- Sink atomically checks owner/version before applying the effect.
- Idempotency/unique business identity.
- Reconcile already-committed effects before takeover.
- Never treat lease expiration as proof that the old worker has stopped.

**Fencing and idempotency complement each other**: fencing verifies the actor's authority is still valid; idempotency prevents duplicate logical effects.

## 51. Downstream Events Must Also Be Idempotent

An order write:
~~~text
Order saved.
Outbox event inserted.
Publisher sends event.
Broker ACK lost.
Publisher sends again.
Consumer receives twice.
~~~

If the consumer sends two emails or reserves inventory twice, an idempotent API alone is insufficient.

Design:
- Stable `eventId`.
- Transactional outbox where engine/atomic scope allows.
- Consumer inbox/dedup coupled with its effect.
- Downstream idempotency keys.
- Versioned replay semantics.
- Metrics for duplicates/skipped/applied events.
- Reconciliation when external side-effect outcomes are unknown.

Test F2/F3 across **API → DB**, **DB → outbox**, **outbox → broker**, **broker → consumer**, and **consumer → external provider** as required by the workflow.

## 52. An End-to-End Invariant for Checkout

Suppose logical checkout `C` includes:
- One order.
- One inventory reservation.
- At most one successful payment capture.
- One committed `OrderCreated` event.
- One confirmation email per policy.

Invariants:
~~~text
count(order by C) == 1 after success.
count(reservation by C) <= 1.
count(successfulPaymentCapture by C) <= 1.
count(logicalOrderCreatedEvents by C) == 1.
No negative inventory.
No duplicate customer charge.
~~~

During `PENDING`, payment or email may not exist yet. Tests should define the **terminal state milestone** before asserting final counts. If a step's outcome is uncertain, reconcile with the provider/backend rather than unconditionally triggering a new effect.

## 53. What Makes a Strong Enough Oracle?

A check using only `GET /orders/{id}` may hit a cache, search index, or lagging follower.

A trustworthy oracle requires:
- Authoritative business store.
- Matching consistency/read concern.
- Stable operation/aggregate identity.
- Where needed, the source transaction/outbox ledger.
- Payment provider state via authorized APIs.
- Inventory/reservation store.
- Bounded eventual convergence window.
- Cross-checking actual effect counts, not just response bodies.

Never grant broad production read access just for testing; use synthetic data/isolated tenants and least privilege.

## 54. Durability Differs from Visibility

A write may be:
- Received at the primary.
- Written to memory.
- Written to journal/WAL.
- Replicated to a quorum.
- Visible at the primary.
- Not yet visible on followers/caches/read models.

After F2, a client might retry and read back from a follower that returns `not found`. If the server treats that as uncommitted and creates another order with a new ID, duplicates occur.

Tests must cover:
- Primary/consistent readback per contract.
- Replica failover.
- Read-your-writes.
- Read concern/consistency levels.
- Cache invalidation.
- CDC/search lag.
- Convergence deadlines.

**A stale read is never proof that a write is not durable elsewhere.**

## 55. Failover After a Weak ACK

An experiment:
~~~text
Primary receives write.
Client receives weak ACK.
Primary fails before replicas catch up.
A follower becomes primary.
Write may disappear after failover depending on engine/contract.
~~~

Here F2 "applied" does not necessarily mean "survived failover." Distinguish:
- Lost response on a durably committed write.
- Primary failure between local apply and majority durability.
- Client-acknowledged write eligible for rollback under a weak policy.
- Synchronous/quorum ACK protecting acknowledged writes.

Never lump all of these into one generic fault; test names and expected outcomes must state the **write concern/durability config**.

## 56. Faults Around Transactions and Batches

A batch may contain multiple writes:
~~~text
A succeeded.
B succeeded.
C failed.
D not attempted.
~~~

Without atomic all-or-nothing guarantees from the SDK/API:
- Client retrying the whole batch may duplicate A/B.
- `partial success` may be missed if the response is lost.
- Deduplication must match per-item or batch operation semantics.
- Source counts may differ from expected even after retries finish.
- Transactional writes with unknown outcomes still require reconciliation.

The test matrix should distinguish **per-item atomicity**, **batch partial failures**, **transaction commits**, and **cross-system sagas**.

## 57. An UPDATE Can Succeed Without Modifying Data

Example:
~~~text
UPDATE product SET status="ACTIVE" WHERE status="ACTIVE".
~~~

The client receives an ACK with `modifiedCount=0`. This differs from:
- No matching entity.
- Revision conflict.
- Validation rejection.
- Operation failure.
- Already in desired state.

The API must define `success` by **business postcondition**, not merely a zero count field. F2/F3 tests should verify the **actual postcondition**, not just check `modifiedCount=1`.

## 58. Authentication and Validation Errors Must Not Be Blindly Retried

Some errors need no fault injection:
- `401`/`403` from token/permission issues.
- `400` invalid payload.
- `409` different payload with same key.
- Document size exceeding limits.
- Violated invariant.
- Unique conflict on another business key.

If the client retries endlessly:
- Load increases.
- Log storms occur.
- The error never resolves.
- Side effects may happen if API semantics are unclear.

Tests should verify the classifier maps these to **final/repair-needed** states and triggers no mutations.

## 59. Cases Requiring Finer-Grained Fault Injection

Beyond F1/F2/F3:
- F1a: fail before serialization.
- F1b: fail after serialization but before transport call.
- F2a: fail after local apply but before durable ACK.
- F2b: fail after durable commit but before outbox publish.
- F2c: fail after outbox publish but before checkpoint.
- F3a: drop success response.
- F3b: drop validation/conflict response.
- F3c: delay response past client deadline.
- F3d: partial response body.
- F3e: server sends reply, gateway fails before forwarding.
- F4: client receives success then retries due to user double-click.

For each case, define **ground truth** and the **expected business invariant**. F4 is not a network fault, yet testing it alongside idempotency is very valuable.

## 60. Observing an Experiment: Event Schema

~~~json
{
  "testCase": "response-drop-after-commit",
  "operationId": "op-552",
  "attemptId": "attempt-1",
  "faultPoint": "DOWNSTREAM_RESPONSE_DROP",
  "serverCommitMilestone": "DURABLE_WRITE_CONFIRMED",
  "clientOutcome": "TIMEOUT",
  "finalBusinessEffectCount": 1,
  "replayResult": "SAME_LOGICAL_ORDER"
}
~~~

This is an illustrative test report, logging no raw user payloads. Logs should capture:
- Stable operation ID.
- Unique attempt ID.
- Fault point/trigger count.
- Commit milestone per test standard.
- Source transaction reference (opaque).
- Retry reason and attempt number.
- Final oracle state.
- SLO/latency/retry amplification.

Never attach `operationId` as an unbounded-cardinality metric label; use bounded structured logs and aggregated metrics.

## 61. Test Results Must Represent the UNKNOWN Case

If a request times out and the harness did not prove commit:
~~~text
observedClientOutcome = TIMEOUT.
observedServerCommit = UNKNOWN.
currentSourceState = absent at t0+100 ms.
~~~

Never write:
~~~text
writeDidNotHappen = true.
~~~

because readback might be stale or the write still in flight.

A solid result records **what was measured**, timestamps, readback consistency, and observed timeouts. When undecided, mark the case `INCONCLUSIVE/REQUIRES_RECONCILIATION` instead of forcing pass/fail for a cleaner report.

## 62. Timeouts Do Not Allow Inferring Causality from Timestamps

Timeline:
~~~text
Client A timed out at 12:00:00.800.
Server write event recorded 12:00:00.790.
~~~

Clock drift, log buffering, and asynchronous ingestion can make ordering appear different from reality.

To establish evidence:
- Place hooks/correlation IDs in the same trusted process.
- Use causal milestones (write result → injected fault).
- Record source sequence/transaction state.
- Monitor clock-drift metrics.
- Never align logs solely by closest wall-clock timestamp.

Testing failure boundaries depends on **controllable barriers**, not guessing from log timestamps.

## 63. Never Run Fault Injection Outside Approved Scope

Actions like blocking networks, killing processes, filling disks, or disabling replicas can cause data loss and customer impact if run in the wrong environment.

A well-behaved harness:
- Runs only in approved test clusters/canaries.
- Uses synthetic accounts and isolated namespaces.
- Enforces authentication to control failpoints.
- Scopes faults by `operationId`/attempt, never wildcards.
- Enforces time-boxes and auto-disable.
- Enforces resource limits and cleanup.
- Has backup/recovery when tests touch storage.
- Never logs secrets/PII in reports.
- Defines an owner and stop conditions.

Never trigger production MongoDB failpoints or disrupt Redis commands ad hoc just to prove a test case.

## 64. Test Schedule Across Load Levels

| Stage | Load | Fault | Expectation |
|---|---|---|---|
| Unit | One logical command | F1 | Zero effect before retry |
| API integration | Single request | F2 | Commits, reply lost, safe replay |
| Network integration | Single request | F3 | Timeout/UNKNOWN, same-key replay |
| Concurrent | 2–100 same key | F2/F3 | One logical effect |
| Mixed workload | Multiple tenants/keys | Random bounded F1/F2/F3 | No cross-key interference |
| Soak | Extended | Retry storms/lag | No growth in duplicates/stuck records |
| Failover drill | Controlled node failure | During commit | Durability contract holds |
| End-to-end | Order + inventory + payment | At each step | At-most-once side effects per contract |
| Recovery | Crash/restart | Checkpoint/claim boundary | Unknowns reconcile cleanly |
| Expiration | Retry after retention TTL | Old operation replay | Clear business dedup policy |

Increase load only after oracle checks and stop conditions are in place; never run a soak test hoping to catch logic bugs without assertions.

## 65. Experimenting with Multiple Retry Layers

A Java service may have:
~~~text
Browser retry.
API gateway retry.
Service retry.
Database driver retry.
Broker retry.
Consumer retry.
~~~

Do not configure every layer with 3 independent retries while forgetting total attempts and overall deadlines. You must:
- Specify which layer may retry which operations.
- Propagate a stable `operationId` across layers.
- Propagate request budgets down to dependencies.
- Use bounded exponential backoff/jitter.
- Never retry non-idempotent commands without deduplication.
- Track metrics by retry origin.
- Block duplicate side effects at the authoritative sink.

Test F2/F3 with each layer enabled individually and together to observe retry amplification.

## 66. Pre-Acceptance Checklist

1. For **guaranteed before-send** faults, does the server have zero effect before retry?
2. For **after durable commit** faults, does retrying create a new record?
3. When a success response is dropped, does the client keep the original key?
4. When a failure response is dropped, does the client avoid creating a spurious effect?
5. Do two concurrent requests with the same key resolve to one owner/effect?
6. Does the same key with a different payload return a conflict?
7. Is a worker crash after commit and before saving the result reconciled?
8. Does the idempotency record share an atomic boundary with the business effect?
9. If not in the same boundary, what is the failure recovery path?
10. When both driver and gateway retry, are total attempts bounded?
11. Can counters, inventory, or payments be double-applied?
12. Do events, outboxes, and consumers deduplicate?
13. Does the readback oracle use strong enough consistency to draw conclusions?
14. Does failover preserve durability per write concern?
15. Do key/operation records outlive the required retry window?
16. Will a late replay after TTL create a duplicate or be blocked by a business unique key?
17. Do logs capture the exact fault milestone and `UNKNOWN` outcomes?
18. Do p99/error rate/throughput stay within SLOs under fault load?
19. Is security/tenant scoping isolated against key leaks or cross-tenant collisions?
20. Is there a runbook for resolving long-lived `UNKNOWN` operations?

## 67. Common Misconceptions

| Misconception | Why It Is Wrong | Correct Approach |
|---|---|---|
| Timeout = not written | Server may already have committed | UNKNOWN + retry/reconcile |
| HTTP 500 = rolled back | Response serialization may fail after commit | Check authoritative state |
| Connection reset = never sent | Request may have arrived completely | Hook before send to be sure |
| Write applied = durable | RAM/ACK/replication differ | Define milestone explicitly |
| Having replicas = never lose writes | Weak ACK can roll back | Verify durability policy |
| Not found on `GET` = not committed | Read may be stale | Use consistent oracle |
| Always mint new UUID on retry | Turns one intent into multiple commands | Stable `operationId` |
| Idempotency header is enough | Server needs atomic dedup | Key + fingerprint + result |
| Redis SET NX suffices for MongoDB effect | Two stores are not atomic | Source-side unique claim |
| Retryable driver = HTTP idempotency | Different scope | Business-level identity |
| Exactly-once delivery is automatic | At-least-once is standard | Idempotent effects |
| Checkpoint before apply is faster | Can lose events | Apply then checkpoint |
| Checkpoint after apply prevents duplicates | Crash causes replay | Dedup/version guards |
| Retrying INCR is harmless | Counter can increment twice | Operation ledger |
| Delete is always idempotent end-to-end | Audits/events may repeat | Check all side effects |
| Same-key concurrency self-serializes | Race creates two effects | Atomic claim/fencing |
| Lease expired = worker is dead | Paused worker can resume | Sink-side fencing |
| F2 can be simulated with sleep | Does not verify commit | Hook after ACK milestone |
| Dropping all network packets = F3 | Request might never arrive | Reverse-direction proxy |
| Lost HTTP response = server success | Response may have been an error | Ground truth/oracle |
| Asserting `assertThrows` suffices | Observes client exception only | State oracle |
| Checking total count suffices | Misses duplicate payments | Multi-store invariants |
| One retry policy fits all errors | Pointless for validation/auth errors | Error classification |
| More retries always improve reliability | Retry storms | Bounded budgets |
| Retry QPS = business QPS | Attempts differ from logical commands | Measure separately |
| Closed-loop measures all overloads | Load drops when slow | Open-loop where appropriate |
| Timeout timestamp proves commit order | Clock drift/log buffering | Causal milestones |
| Success ACK = all caches fresh | Eventual projections lag | Read/write contract |
| Mock DB tests are enough | Misses failover/durability | Real integration tests |
| Source DB dedup protects payment | External side effect is separate | Provider idempotency |
| UNKNOWN outcomes must be marked failed | May already have committed | Reconciliation |
| Production fault injection needs no scope | Can cause outages | Isolated controlled test |

## 68. Hands-On Exercises

### Exercise 1 — Three Fault Points

Draw the client/network/server timeline for F1 before send, F2 after durable commit, and F3 lost response. For each case, list what the client knows and what the oracle must verify.

### Exercise 2 — Request Never Sent

An interceptor throws an error before the transport call. Write a test proving server ingress is 0 before retry and the business effect is exactly 1 after retry.

### Exercise 3 — After Write Apply

The API committed the order, then the process crashed before `201 Created`. Explain why a Java timeout does not prove a rollback.

### Exercise 4 — Lost HTTP Response

A proxy drops the response after the server replies. If the actual response was 409 rather than 201, how should the client handle it?

### Exercise 5 — UNKNOWN Outcome

A write times out and a replica readback finds nothing. Why can you not conclude the write did not happen? Describe how to reconcile.

### Exercise 6 — Idempotency Key

Design a key combining verified tenant, operation type, and stable key. How should the same key with a different payload be handled?

### Exercise 7 — Duplicate Orders

A client generates a new UUID on every retry. Fix both client and server so one logical checkout creates exactly one order.

### Exercise 8 — Atomic Outcome

A server writes the order first and writes the idempotency record afterward. Inject crashes at every step, identify where duplicates arise, and fix the design.

### Exercise 9 — MongoDB Unique Create

Design a deterministic order ID + unique index. Test duplicate keys, readback, fingerprint mismatches, and failover.

### Exercise 10 — MongoDB Transaction

A commit response is lost. Compare retrying the commit versus retrying a brand-new business command, and state when idempotency is required.

### Exercise 11 — DynamoDB Conditional Write

A `PutItem` with `attribute_not_exists` succeeds, but the response is dropped. The retry hits a conditional failure. How do you distinguish a valid replay from another conflict?

### Exercise 12 — DynamoDB ClientRequestToken

Distinguish the transaction API's idempotency token from a business-level operation key needed to protect a longer-lived checkout.

### Exercise 13 — Cassandra WriteTimeout

The coordinator times out with RF=3 and a chosen consistency level. Why might the write still exist on replicas? Design a readback test.

### Exercise 14 — Cassandra LWT

`IF NOT EXISTS` claim succeeds, then the process crashes before the business effect. Design recovery to avoid stuck operations and double execution.

### Exercise 15 — Redis INCR

Redis increments a counter, the reply is lost, and the client retries. Demonstrate the double increment and propose a script/dedup protocol.

### Exercise 16 — Redis Marker vs. Mongo Effect

`SET NX` succeeds while the Mongo write fails; another time Mongo succeeds while the Redis marker is lost. Analyze both failure windows.

### Exercise 17 — Inventory Decrement

A `qty=1` reservation is resent after a timeout. Design a `reservationId`, unique constraint, and stock guard to prevent double-decrementing.

### Exercise 18 — Payment Capture

The payment provider commits and the response is lost. Distinguish database idempotency from provider idempotency; describe how to reconcile without charging twice.

### Exercise 19 — Concurrent Same-Key

Send 100 concurrent requests with the same key. What should you test regarding the winner, payload fingerprint, `PROCESSING` state, replay, and effect count?

### Exercise 20 — Worker Takeover

Worker A pauses past its lease, B processes the job, then A wakes up. Design fencing/atomic conditions so two effects never occur.

### Exercise 21 — At-Least-Once CDC

A consumer applies an event and crashes before checkpointing. How do you replay the event while still producing only one business effect?

### Exercise 22 — Independent Oracle

A GET API uses a Redis cache and an eventual follower. Why is this insufficient to conclude a write never committed? Choose an oracle with appropriate consistency.

### Exercise 23 — Weak ACK Failover

A leader ACKs a write at a weak level, then crashes. Build a matrix across write concern, primary/follower reads, and durability expectations.

### Exercise 24 — HTTP Error Classifier

Classify timeout, connection reset, 400, 401, 403, 409, 429, and 503 into retry/reconcile/final per contract; explain the edge cases.

### Exercise 25 — Retry Amplification

At 10,000 commands/s with a 10% timeout rate and two retry attempts per timeout, calculate attempts/s and describe what happens if retries keep timing out.

### Exercise 26 — Backoff

Design bounded exponential backoff with jitter and a deadline for a Java API while preserving the same `operationId` across attempts.

### Exercise 27 — Open-Loop vs. Closed-Loop

Compare both load generators when F2/F3 increase p99; list the metrics needed so a drop in QPS is not mistaken for system stability.

### Exercise 28 — Fault Timing

A proxy cuts the entire network before the request and the team calls it "response lost after commit." Why is that invalid? Design a correctly scoped directional hook/proxy.

### Exercise 29 — Uncertain Outcome

A test sees a client timeout, and a source read at 100 ms finds no record. Write a report capturing uncertainty, observation timestamps, read consistency, and reconciliation steps.

### Exercise 30 — Batch Partial Success

In a batch write, A/B succeed, C fails, D is not sent, and the response is lost. Design per-item IDs, result tracking, and safe retries.

### Exercise 31 — End-to-End Checkout

Trace the path order → inventory → payment → outbox → email. Inject F2/F3 after each step and list the idempotency/compensation obligations.

### Exercise 32 — Safe Fault Injection

Design a test harness with a synthetic tenant, `failOnce` per operation, automatic cleanup, limits, observability, and stop conditions; explain why production failpoints should stay off.

### Exercise 33 — Report Schema

Create a report containing `operationId`, `attemptId`, fault phase, server commit milestone, client-observed outcome, retry count, source state, side effects, oracle consistency, and final pass/fail/inconclusive.

### Exercise 34 — Multi-NoSQL Synthesis

A Java API uses MongoDB for orders, DynamoDB for preferences, Cassandra for activity, Redis for counters, and a payment provider. Build a test plan covering:

1. F1/F2/F3 and ground truth at each layer.
2. Stable operation identity, tenant scope, and fingerprint.
3. Database atomicity and durability boundaries.
4. Conditional writes, retryable writes, LWT, and Redis script limits.
5. Same-key concurrency, failover, and leases/fencing.
6. End-to-end side-effect dedup/outbox.
7. Readback consistency, event replay, and reconciliation.
8. Timeout/retry budgets and load generator semantics.
9. Synthetic data safety and fault injection limits.
10. Metrics, exit conditions, unknown outcomes, and runbooks.

### Exercise 35 — Critiquing a Flawed Strategy

A team designs the following:

~~~text
Every timeout means the database did not write.
Client retries with a new UUID.
Idempotency is just a header; the server stores no key.
Redis SET NX acts as a marker, then MongoDB is written and assumed atomic.
The driver retries automatically, so the API does not handle duplicates.
F2 is tested by sleeping 100ms then killing a random pod.
F3 is tested by cutting two-way network traffic before sending the request.
After retry, tests only assert the API returns HTTP 200.
Payment, inventory, and outbox are not checked.
Keep retrying forever until errors stop.
~~~

Identify every flaw and failure window, then replace it with a design featuring **milestone-accurate fault injection, business-level idempotency, durable results, bounded retries, reconciliation, and verification of all side effects**.

---

**Conclusion:** Simulating faults around NoSQL writes must separate **before send**, **after the write is truly applied/committed under a verified durability contract**, and **before the client receives the response**. In the latter two cases, a timeout can hide a successful write; when a response is lost, the client cannot infer the outcome from the exception alone. Testing this properly requires **fault hooks at causal milestones, directional proxies, stable `operationId`s, idempotent or conditional writes, durable dedup/result evidence, and an independent readback oracle**. A reliable system does not merely retry—it prevents **duplicate orders, inventory decrements, charges, and events**, withstands failover and high load, and knows how to report `UNKNOWN` and reconcile when evidence is incomplete. **A timeout is not a rollback; safe retries are an engineered and tested property, not a client wish.**
