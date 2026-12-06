# Task Cancellation, Disconnection, and Ongoing Server-Side Execution

## 1. When the Caller Has Left, Work May Still Keep Running

Suppose sales system A sends an order-creation request to system B. A sets a 5-second response wait limit:

~~~http
POST /v1/orders HTTP/1.1
Host: orders.example.net
Authorization: Bearer <access-token>
Idempotency-Key: create-order-781
Content-Type: application/json
Accept: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "SKU-501", "quantity": 2 }
  ]
}
~~~

After 5 seconds, A's HTTP library reports a **read timeout**. Operators see "request failed." Yet B may have already:

1. Received and fully authenticated the request.
2. Verified permissions and input data.
3. Successfully committed the order to the database.
4. Emitted an order-created event to a queue.
5. Begun sending the response right when the connection dropped.

If A immediately sends another POST as a **new intent**, the system can create two orders. If the user clicks **Cancel**, B may already have moved to an irreversible step like requesting payment or dispatching warehouse picks.

**Receiving no response does not prove the server never processed the request; disconnecting is not a transaction-cancellation mechanism.** That is the foundation of this lesson.

In the `INTEGRATION_API_FUNDAMENTALS` module, an API is viewed as a **communication contract between systems**, covering request–response, state, errors, security, reliability, and compatibility. For the **"Reliability and Failure Handling"** chapter, the contract must clarify things commonly overlooked:

- Does the client have authority to stop **waiting** for a response or submit a **business cancellation**?
- Does the server detect and honor cancellation signals?
- Has the operation already **committed** or entered a queue?
- When a response is lost, how can the client **look up the outcome**?
- If a cancel command arrives right as the task finishes, **which state is the final truth**?

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **abort HTTP request**, **cancel execution**, **cancel business operation**, **rollback**, and **compensation**.
2. Explain why client timeouts, closing tabs, or HTTP/2 stream resets do not guarantee the server stopped working.
3. Design **deadlines**, cancellation propagation, and management of in-flight resources.
4. Model **UNKNOWN** outcomes when connections fail after operations with potential side effects.
5. Design job contracts using **202 Accepted**, status endpoints, cancel endpoints, and idempotency.
6. Resolve races between **CANCEL_REQUESTED**, **SUCCEEDED**, **FAILED**, and **CANCELLED**.
7. Implement retries, lookups, tests, and observability that operate safely.

## 2. Five Concepts Commonly Confused as One "Cancel" Action

| Concept | What happens | What must **not** be inferred |
|---|---|---|
| **Client-side abort** | Client stops waiting/sending/reading an HTTP exchange | Server rolled back or stopped the task |
| **Client disconnect** | Connection/stream closed or lost due to network, proxy, or app | Client definitely received an HTTP error response |
| **Cancel execution** | Server/worker component is asked to stop still-stoppable work | All side effects were undone |
| **Cancel business operation** | Business contract accepts request to cancel an order, job, hold... | Cancellation succeeded or money was refunded |
| **Rollback/compensation** | Roll back uncommitted transaction, or run compensating business action post-commit | System reverted identically in every downstream |

One more critical concept:

**Timeout** is one component deciding **wait time has expired**. It does not describe accurately whether the server finished or not; outcome depends on when the timeout occurred, transport path, and executed side effects.

### 2.1. An Everyday Example

Someone clicks "Send transfer," waits a long time, and closes the browser window.

- **Closing the window:** the user stopped watching for the response.
- **Transfer command:** may already have been accepted by the bank.
- **Cancelling the transfer:** if business rules allow, requires a separate conditional request.
- **Refunding:** if the transfer already settled, requires a different business operation; it is no longer cancelling an HTTP request.

Never treat a disappearing loading spinner as proof the transaction never occurred.

### 2.2. Distinguishing Who Requests Cancellation

- **End user** wants to cancel a business action.
- **HTTP client** wants to stop waiting to preserve UX/deadlines.
- **API Gateway** drops connections due to timeouts or load policy.
- **Server handler** halts work upon detecting cancellation.
- **Background worker** receives a job-cancellation command.
- **Downstream service** may still be executing an already-received request.

Each layer has its own scope and mechanics. There is no single cancel button that automatically synchronizes every layer.

## 3. Two Independent Axes: Is the Request Connected, and How Far Did the Operation Go?

A practical model uses **two independent state axes**:

~~~text
HTTP Axis:
  OPEN -> RESPONSE_RECEIVED
  OPEN -> CLIENT_DISCONNECTED
  OPEN -> CLIENT_TIMED_OUT
  OPEN -> PROXY_TIMED_OUT

Business Axis:
  RECEIVED -> VALIDATING -> PROCESSING -> COMMITTED -> COMPLETED
                                   \-> FAILED
                                   \-> CANCELLATION_REQUESTED
                                   \-> CANCELLED (if actually cancellable)
~~~

Exact paths depend on architecture, yet **an event on the HTTP axis does not automatically alter the business axis**.

| Client-observed state | Possible actual server state | Safe conclusion |
|---|---|---|
| Received valid `201 Created` | Order created per contract | Can record success |
| Received `202 Accepted` | Work accepted, may not be finished | Track operation status |
| Received `409 Conflict` | Rejected due to business state, per contract | Handle per error code |
| Read timeout | Unreceived, processing, or committed | **UNKNOWN OUTCOME** |
| Connection reset | Dropped before or after server read body | Do not infer rollback |
| User clicked cancel in UI | HTTP attempt stopped waiting | Does not prove business cancellation |
| Received `202` from cancel endpoint | Cancel request accepted for processing | Continue polling job status |

Even an **HTTP 200 for a "request cancel" operation** only means what that endpoint's contract defines: it may confirm **cancel request received**, not necessarily prove **the job is already CANCELLED**.

## 4. Illustration: Commit Succeeded Yet Response Never Arrived

~~~mermaid
sequenceDiagram
    participant C as Client A
    participant G as Gateway
    participant S as Order Service
    participant D as Database
    C->>G: POST /orders + idempotency key K
    G->>S: Forward request
    S->>D: Validate + order-creation transaction
    D-->>S: COMMIT succeeded
    Note over S,D: Order already exists in DB
    C--xG: Client timeout / disconnect
    S-->>G: 201 response (may not reach C)
    Note over C,S: Client does not know result committed
    C->>S: GET by business ID / operation ID
    S-->>C: Order state already exists
~~~

The query arrow from C to S is a **logical diagram**; in practice, requests still traverse the gateway. The key is **GET/reconcile status before deciding to retry a POST**.

### 4.1. Why Must Clients Not Mark "FAILED" on Read Timeout?

If A updates its own database to `FAILED` and launches a new intent while B already committed, the two systems diverge:

~~~text
A: order sync = FAILED
B: externalOrderId partner-a-781 = CREATED
~~~

Appropriate state in A might be **PENDING_VERIFICATION** or **UNKNOWN_OUTCOME**. A needs a reliable lookup endpoint or idempotency mechanism to determine whether the previous intent was processed.

### 4.2. Even Error Responses Do Not Always Reveal Side Effects

`504 Gateway Timeout` says the gateway did not get a timely upstream response; the backend **may have finished**. `503 Service Unavailable` may come from overload before processing or at an intermediate layer, yet **is not a universal rollback guarantee across systems**.

Contract and operation handling determine certainty. **Never conclude backend transaction state from status code alone.**

## 5. HTTP Disconnects, Cancellation Signals, and Intermediaries

HTTP handles request/response exchanges; closing a connection does not automatically define full business transaction cancellation.

### 5.1. HTTP/1.1

In HTTP/1.1, a client can close the TCP connection before receiving the full response. Servers/proxies may detect a write error or connection-close signal. Yet detection timing depends on implementation:

- Handler may have already read the full request body.
- DB transaction may have already committed.
- Handler may continue running despite the closed peer.
- Proxy may keep its own upstream connection alive after the external client leaves.

**Never assume one HTTP connection maps 1:1 to one backend transaction.**

### 5.2. HTTP/2 and HTTP/3

HTTP/2 supports `RST_STREAM` to terminate a single stream. HTTP/3 has QUIC-based stream/cancellation controls. These signals notify transport components that the exchange was aborted, yet **never command a database to undo an already-happened COMMIT**.

In practice, a framework converts stream-abort signals into a handler cancellation token/context. Still, the handler and downstreams **must inspect and propagate** that signal across safely cancellable steps.

### 5.3. Proxies and Load Balancers Change What Clients Observe

A typical chain:

~~~text
Browser / SDK
      |
      v
CDN / Load Balancer
      |
      v
API Gateway
      |
      v
Application Server
      |
      v
DB / Queue / External provider
~~~

The client may time out at the gateway at 5 seconds while the gateway or application keeps waiting on downstream longer. Another proxy might sever upstream right away. **This behavior is configuration/implementation-specific and cannot be inferred merely from the client seeing a timeout.**

### 5.4. 499, 408, and 504 Are Not Equivalent

| Signal | Reality |
|---|---|
| **408 Request Timeout** | HTTP status when server did not receive complete request within its wait limit, per HTTP semantics |
| **504 Gateway Timeout** | Gateway/proxy did not receive upstream response in time |
| **499 Client Closed Request** | **Non-standard HTTP code**, logged by some servers/proxies like nginx when client closes connection |
| **Client-side timeout exception** | Reported by client library; may have **no HTTP response/status** |
| **Connection reset** | Transport event, not an application HTTP status |

If gateway logs show **499**, that does not mean the client received an HTTP 499 response. Usually the client **disconnected before any response was sent**. Never put 499 in public error contracts as a standard HTTP status every client will receive.

## 6. Client-Side Abort: AbortController and Cancellation Tokens Only Speak for the Caller

In browsers, a JavaScript app can abort `fetch` using `AbortController`:

~~~javascript
const controller = new AbortController();

async function createOrder(payload) {
  try {
    return await fetch("/v1/orders", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": "create-order-781"
      },
      body: JSON.stringify(payload),
      signal: controller.signal
    });
  } catch (error) {
    if (error?.name === "AbortError") {
      // Only know the client stopped the exchange or waiting for outcome.
      // Do NOT mark the server-side business operation as CANCELLED.
      return { outcome: "UNKNOWN_REQUIRES_VERIFICATION" };
    }
    throw error;
  }
}

// In another event handler:
controller.abort();
~~~

This example illustrates conceptual browser API usage, **not a complete production pattern**. In real apps, idempotency keys must be unique per **business intent** within scope and kept stable across retries of that intent — never reuse literal `create-order-781` across different orders.

### 6.1. What Can Abort Do?

- Lets the client **stop waiting** on a request per app intent.
- Stops remaining client-side transfer and network work.
- May trigger transport cancellation toward the server **if the stack supports it**.
- Saves client resources when users navigate away.

### 6.2. What Does Abort Not Promise?

- Does not promise the server never received the request.
- Does not promise DB transaction rollback.
- Does not promise a job left the queue.
- Does not promise emails, SMS, or payment side effects are recalled.
- Does not auto-cancel a business operation already received and committed by the server.

Java, .NET, Go, and other SDKs offer cancellation tokens/contexts too. **The meaning is identical:** it is a signal that may be honored, not proof of final outcome.

### 6.3. "Cancel" Buttons in UI Must Reflect Honest State

If a user clicks "Cancel data load," UX may simply abort the GET. Yet for "Cancel payment" or "Cancel warehouse pick," the client must call a **business cancel API** or workflow, then verify state. Never display "Cancelled successfully" the instant `controller.abort()` is called.

## 7. Server-Side Cancellation: From Connection Signals to Stoppable Steps

Servers can supply a **cancellation context** to handlers. When the client disconnects or a deadline expires, the framework marks the context cancelled.

Pseudocode:

~~~text
handle(request):
    context = request.cancellationContext
    validateAuthenticationAndInput()

    data = database.query(
        params = request.query,
        cancellation = context
    )

    if context.isCancelled():
        cleanupTemporaryResources()
        stopBeforeStartingNewWork()
        return

    return serializeResponse(data)
~~~

This is a conceptual pattern. Exact behavior depends on framework, database driver, protocol, and execution model.

### 7.1. Cancellation Should Propagate

In a call chain:

~~~text
API Handler
  -> Business Service
     -> Repository / Database
     -> Inventory Service
     -> Shipping Provider
~~~

If the handler knows the client left yet the repository opens a fresh unbounded context, the DB query keeps running. Conversely, **blindly propagating cancellation** into a committing business transaction can prevent the app from determining the outcome.

It is better to classify work:

- **Abortable read queries / computations:** prioritize cancelling once the client stops waiting.
- **Writes before entering a transaction:** stop before starting.
- **In-progress transactions:** manage commit/rollback consistently; never guess outcome on disconnect.
- **Payments, inventory dispatch, external events:** side effects may have occurred; require reconciliation/compensation.
- **Accepted background jobs:** have independent lifecycles; never tie them solely to the initial HTTP connection.

### 7.2. Resource Cleanup Must Be Deterministic

When cancelling a read query or stream:

- Close cursors/streams as needed.
- Release connections/pool entries.
- Terminate open transactions per policy.
- Decrement active-operation/concurrency counters.
- Never leak memory buffers or temporary files.
- Emit "cancelled/abandoned work" metrics without exposing sensitive data.

**Cleaning up technical resources does not erase business side effects.**

### 7.3. Do Not Expect Every Downstream to Abort Immediately

A downstream may not support cancellation. A sent child HTTP request may keep running. When upstream cancels, the system must know **whether downstream returns terminal state or requires ID reconciliation**; never assume closing a child socket rolls back the receiver.

## 8. Timeouts, Deadlines, and Time-Budget Scope

**Timeout** is typically a limit on one step (e.g., connect timeout, read timeout). **Deadline** is the final cutoff after which an operation or request should no longer continue per policy.

| Limit | Example | Effect |
|---|---|---|
| Connect timeout | 1 second | Avoid hanging forever establishing a connection |
| Write timeout | 3 seconds | Bound request body transmission |
| Read/response timeout | 5 seconds | Avoid waiting indefinitely for response |
| Per-attempt timeout | 5 seconds | Bound each individual call |
| Overall deadline | 12 seconds | Bound total request + retries + backoff |
| Server processing budget | 8 seconds | Prevent server from holding sync requests too long |
| Job execution deadline | 10 minutes | Bound asynchronous background work |
| Business expiration | 15 minutes | E.g., inventory hold expires at a business cutoff |

Numbers are illustrative. **HTTP deadlines and business deadlines are not the same.** An export job can validly run for 10 minutes even though the job-creation HTTP request took 200 ms and closed.

### 8.1. Do Not Let Every Layer Claim the Full Timeout

For example, if every layer sets a 10-second timeout:

~~~text
Client 10 s
  Gateway 10 s
    API 10 s
      Payment Provider 10 s
~~~

the client gives up before downstream completes; the backend runs on its own separate clock. Design **cross-layer time budgets** instead of stacking timeouts.

### 8.2. Bounded Propagation and Trusted Sources

A service can pass **remaining time** downstream via internal context/deadlines. However, never allow arbitrary clients to request 24-hour deadlines on sync endpoints or set absurdly tiny values triggering unnecessary races.

Servers must enforce **min(client requested deadline, server max budget, business policy)** and handle clock skew when propagating absolute timestamps across machines.

### 8.3. When Should Work Be "Detached" from the Request?

If work must finish after the client leaves (generating a report, creating an accepted shipment, processing an accepted payment), **do not tie job lifetime to request cancellation**. Transfer ownership to an operation/job with its own ID, state, and deadline.

Make that an **explicit design decision**, not accidentally spawning unmanaged goroutines/threads after a handler exits.

## 9. Points of No Return: Before, During, and After COMMIT

Break a write operation into stages:

~~~text
RECEIVED
  -> VALIDATED
  -> RESERVED_RESOURCES
  -> TRANSACTION_OPEN
  -> COMMIT_IN_PROGRESS
  -> COMMITTED
  -> DOWNSTREAM_EFFECTS_PENDING
  -> COMPLETED
~~~

State names are illustrative; not every API has all stages. **Cancellability depends on where the operation sits in this sequence.**

### 9.1. Before Side Effects

If a task is still `QUEUED` and not started, the server can mark it unclaimable or remove it from the queue per policy. Guard against races between a worker claiming the job and the cancellation request.

### 9.2. Inside an Uncommitted Transaction

A DB transaction can roll back when the handler aborts **if** commit has not happened and the driver/DBMS supports it. Yet query cancellation does not imply automatic rollback in every architecture; manage transactions explicitly and verify outcomes.

### 9.3. After Commit

Once the DB commits, **rolling back that transaction is no longer possible**. Reversing business effects requires a **new compensating action** (refund, release hold, reverse shipment...) with its own rules and audit trail.

### 9.4. After Calling an External Provider

An outbound call to a partner may have been processed by them even if our side timed out. Cancelling local context is insufficient. You need **external operation IDs, idempotency keys, status lookups, and if supported, a dedicated partner cancellation API**.

### 9.5. Ownership Handoff Point

A pragmatic boundary:

> Once the server returns `202 Accepted` and has durably persisted the operation per contract, the job's lifecycle is governed by its **operation ID and state machine**, independent of whether the initiating client keeps its HTTP connection open.

The server must genuinely persist and protect state. **Sending 202 and launching an anonymous in-memory task** loses work on process crashes unless the contract accepts that risk.

## 10. Sync Responses, 202 Accepted, and Streaming

### 10.1. Synchronous: Return Result Upon Completion

~~~http
POST /v1/quotes HTTP/1.1
Content-Type: application/json

{ "productId": "SKU-501", "quantity": 2 }
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "quoteId": "quote-701",
  "total": 150000,
  "currency": "VND"
}
~~~

With synchronous calls, the client waits for the full response before recording success, yet still needs a plan if the response is lost.

### 10.2. Asynchronous: Accept First, Complete Later

~~~http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: export-2026-11-tenant-a
Content-Type: application/json

{
  "reportType": "ORDERS_SUMMARY",
  "month": "2026-11"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-701
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-701",
  "status": "QUEUED",
  "statusUrl": "/v1/operations/op-701",
  "cancelUrl": "/v1/operations/op-701/cancellation"
}
~~~

**202 Accepted** means the request was accepted for processing, **not guaranteed** to finish successfully. The contract should expose a **status endpoint** so clients can track progress.

### 10.3. Streaming: Losing a Stream Does Not Necessarily Lose the Task

The server may stream partial results over HTTP. If the client stops reading at 30%:

- The server may abort queries if cancellation is supported.
- The server may already have computed the entire content or continue computing.
- Streams triggering side effects do not roll back merely from mid-stream disconnect.
- The client holds partial data and must mark it **incomplete**, checkpoint, or resume per contract.

For large downloads, consider HTTP Range/resume where suitable and **verify checksums/ETags** to avoid stitching mismatched versions together. Never assume every stream supports resume automatically.

## 11. Operation Status Contracts: Clients Must Know Where Work Stands

An operation can have states:

| State | Meaning | Terminal? |
|---|---|---|
| **QUEUED** | Received and waiting for a worker | No |
| **RUNNING** | Currently executing | No |
| **CANCEL_REQUESTED** | Cancellation requested, awaiting check/execution | No |
| **CANCELLED** | Cancelled per API commitment, no longer running as an active operation | Yes |
| **SUCCEEDED** | Work completed successfully | Yes |
| **FAILED** | Work ended unsuccessfully | Yes |
| **EXPIRED** | Operation resource expired/no longer served per policy | Depends on model |

**Crucially:** `CANCEL_REQUESTED` **is not** `CANCELLED`. A worker may be past the point of no return or commit just before noticing the cancel request.

### 11.1. Illustrative State Machine

~~~mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    QUEUED --> CANCEL_REQUESTED
    RUNNING --> CANCEL_REQUESTED
    QUEUED --> CANCELLED: Cancelled before running
    RUNNING --> SUCCEEDED: Completed
    RUNNING --> FAILED: Failed
    CANCEL_REQUESTED --> CANCELLED: Cancellation confirmed
    CANCEL_REQUESTED --> SUCCEEDED: Already completed / uncancellable
    CANCEL_REQUESTED --> FAILED: Error during processing
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

This is an **example**, not a mandatory state set in OIDC/HTTP or OpenAPI. If an operation has partial side effects, clearly define whether "CANCELLED" means **zero side effects**, **remaining steps stopped**, or **undone via compensation**.

### 11.2. Terminal States Must Have Final Meaning

When the server returns `CANCELLED`, clients need to know whether it could flip to `SUCCEEDED` later. **Avoid designing `CANCELLED` silently turning into `SUCCEEDED` minutes later**: if late commit events occur, define a transparent state machine/event model and explicit commitments.

One option is writing `CANCELLED` only after the worker confirms no remaining side effects can commit. While uncertain, stay in `CANCEL_REQUESTED` or a reconciliation state until verified.

### 11.3. Final Outcomes Should Carry Clear References

~~~http
GET /v1/operations/op-701 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op-701",
  "status": "SUCCEEDED",
  "result": {
    "reportId": "report-301",
    "downloadUrl": "/v1/reports/report-301/download"
  }
}
~~~

Results need not embed all sensitive payloads when an authorized URI suffices. Report download URIs must also check authorization or use contract-protected temporary tokens.

## 12. Cancel Endpoint: Requesting Cancellation Is a Distinct Business Action

Do not use closing an HTTP connection as a "cancel API." A cleaner design is:

~~~http
POST /v1/operations/op-701/cancellation HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reasonCode": "USER_REQUESTED"
}
~~~

An illustrative response:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/op-701
Cache-Control: no-store

{
  "operationId": "op-701",
  "status": "CANCEL_REQUESTED",
  "message": "Cancellation request recorded; determining cancellability."
}
~~~

**202 here means the cancel request was accepted**, not promising the operation is cancelled yet. The client should GET status until a terminal outcome or monitoring deadline arrives.

### 12.1. The Contract Must Answer at Least Seven Questions

1. **Who has permission to cancel?** Creator, admin, tenant owner, integrator service?
2. **In which states is cancellation allowed?** QUEUED, RUNNING, pre-commit, or post-completion?
3. **Is cancellation best-effort?** Can `CANCEL_REQUESTED` become `SUCCEEDED`?
4. **What do 202/200/204 responses mean?** Request accepted or already cancelled?
5. **What if already terminal?** Return 409, 200 current state, or another behavior?
6. **Is calling cancel multiple times safe?** Same intent/idempotent?
7. **How to verify the outcome?** GET operation, webhook, event, or business resource?

HTTP mandates no universal cancel status/behavior. Choose **consistently by operation type** and document enough for clients to act reliably.

### 12.2. Can DELETE Be Used?

An API can use `DELETE /v1/jobs/{id}` per defined resource-deletion/cancellation semantics. However, **deleting the job representation** does not automatically cancel **in-flight work** or undo side effects.

An action endpoint like `POST /operations/{id}/cancellation` can be clearer when "requesting cancellation" involves multiple states, though not mandatory. If using DELETE, state precisely whether it **deletes the management resource**, **requests cancellation**, or **guarantees full cancellation**.

## 13. Race Between "Completion" and "Cancel Request"

The trickiest conflict occurs when a worker finishes right as the client sends cancel.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant API as Operation API
    participant W as Worker
    participant DB as State Store
    W->>DB: Read state RUNNING
    C->>API: POST /operations/op-701/cancellation
    API->>DB: Attempt write CANCEL_REQUESTED
    W->>DB: Attempt write SUCCEEDED
    Note over API,W: Two competing transitions
    DB-->>API: CAS/transaction result
    DB-->>W: CAS/transaction result
    C->>API: GET /operations/op-701
    API-->>C: Reliable terminal state
~~~

**You cannot decide who "wins" from log order or client clocks.** The server must persist state transitions with concurrency control.

### 13.1. Conditional State Transitions

Illustrative SQL:

~~~sql
UPDATE operations
SET status = 'CANCEL_REQUESTED',
    version = version + 1
WHERE id = :operationId
  AND tenant_id = :tenantId
  AND status IN ('QUEUED', 'RUNNING');
~~~

The server checks **affected rows**. If zero rows updated, determine whether the operation is already terminal, missing, or unauthorized. Avoid leaking existence of operations belonging to other tenants.

Workers must also update against **expected state/version**:

~~~sql
UPDATE operations
SET status = 'SUCCEEDED',
    version = version + 1
WHERE id = :operationId
  AND tenant_id = :tenantId
  AND version = :expectedVersion
  AND status = 'RUNNING';
~~~

This only explains **compare-and-set**. In systems with external side effects, CAS on a single table **does not guarantee** payment or shipping provider calls did not already occur; further coordination is required.

### 13.2. When Cancel Arrives First

If the job has not started or is at a safe **cancellation point**, the worker writes `CANCELLED`, frees resources, and skips subsequent steps.

### 13.3. When Success Arrives First

If the operation committed and wrote `SUCCEEDED`, the cancel request can be rejected with **409 Conflict**, or return current status per contract. If the user needs to undo side effects, issue a **new reversal/refund/order-cancel operation** per domain rules rather than rewriting history to "never succeeded."

### 13.4. When Cancel Was Accepted Yet Success Can Still Happen

With **best-effort cancellation**, a job already crossing the commit point cannot stop in time. `CANCEL_REQUESTED` can transition to `SUCCEEDED`, and responses must clarify that as valid behavior. If business rules forbid this, the architecture needs stricter commit boundaries and locking/coordination.

## 14. Cancellation Checkpoints and Worker Design

A worker needs to know when it can stop without leaving half-baked state:

~~~text
worker(operationId):
    operation = claimJobAtomically(operationId)

    if operation.status == CANCEL_REQUESTED:
        markCancelledIfSafe()
        return

    loadInputsWithTimeout()
    checkCancellationBeforeExpensiveStep()

    prepareBusinessChanges()

    beginTransaction()
        verifyStateAndVersion()
        commitBusinessChangesAndOperationState()
    commitTransaction()

    publishRequiredFollowUpEffectsViaReliableMechanism()
    recordFinalOutcome()
~~~

This is structural pseudocode, not production code. **There is a tricky gap between business commit and follow-up effects**; design explicit transactions/outboxes/sagas. No pure "check cancellation" call guarantees atomicity across databases and external services.

### 14.1. Cancellation Points

Safe points to check cancellation:

- Before claiming the job.
- After validating inputs and permissions.
- Before heavy queries/computations.
- Before opening critical transactions.
- After an independent checkpointed batch.
- Before calling external providers if no side effects occurred yet.

You do not have to allow cancelling **mid-way through an atomic commit**. Business invariants must hold before, during, and after cancellation.

### 14.2. Handling Temporary Resources

When a job cancels cleanly, ensure temp files, logical locks, memory, connections, and active-job counters get cleaned up. Cancelling a partial export should delete incomplete files rather than letting users download broken ones.

### 14.3. Avoid Infinite "Sleep Polling"

Workers can check cancel status periodically or receive notifications. Bound signal detection latency, check cost, and missed-notification fallback. For long jobs, checking at **checkpoints where stopping is actually safe** matters more than high-frequency polling while unstoppable.

## 15. Idempotency: Preventing Retries from Creating Extra Operations After Timeout

Suppose a client sends `POST /v1/exports` and times out before getting `operationId`. Resending POST with new random keys can launch two heavy reports.

An API can support:

~~~http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: tenant-a-export-2026-11-intent-1
Content-Type: application/json

{
  "reportType": "ORDERS_SUMMARY",
  "month": "2026-11"
}
~~~

When the client retries **the same intent, same key, and contract-matching payload**, the server recognizes the existing operation.

### 15.1. Keys Need Explicit Guarantees

| Property | Question that must have an answer |
|---|---|
| **Scope** | Unique per tenant/client/endpoint or system-wide? |
| **Binding** | Rejected if same key arrives with different body? |
| **TTL** | After how long may the server forget the key? |
| **Concurrency** | How are two simultaneous POSTs with the same key handled? |
| **Replay** | Replay stored response or return latest operation status? |
| **Failure** | Are 4xx/5xx results stored or not? |
| **Ownership** | Is the caller authorized to look up that operation? |
| **Persistence** | Are key/operation/side effects written atomically? |

**Having the header does not automatically mean the backend deduplicates.** Verify constraints and side effects in the real system.

### 15.2. Idempotency Key Differs from Request ID

- **Request ID:** traces one HTTP attempt; may change on each retry.
- **Idempotency key:** identifies **one business intent** across sends.
- **Operation ID:** identifies the work accepted by the server.
- **Business ID:** e.g., source order ID, aiding entity reconciliation.

When a response is lost, the client might know only the idempotency key or business ID. The contract should permit querying the outcome by a known identifier **without creating additional side effects**.

### 15.3. Retrying Cancellation Also Needs Proper Semantics

If `POST /operations/{id}/cancellation` times out, resending the same request is safe **only if the endpoint is designed idempotently for the cancel intent**. If every call triggers a fresh compensation/refund task, it is **unsafe**.

Define "multiple identical cancel requests" per operation ID/intent and return the same status or note cancellation is already requested. **Never issue multiple refunds simply because a cancel request was resent.**

## 16. Reconciling UNKNOWN Outcomes: Read Before Causing Side Effects

When the client has no reliable response:

~~~text
Attempt POST:
    response = timeout / connection reset

Local state:
    UNKNOWN_OUTCOME

Recovery:
    GET operation by idempotency key or business ID
    if SUCCEEDED:
        record success
    else if FAILED:
        read error code, decide to fix/restart
    else if RUNNING/QUEUED:
        monitor status
    else if CANCEL_REQUESTED:
        monitor until terminal
    else if not found:
        apply consistency policy and safe retry
    else:
        escalate to manual reconciliation/fallback
~~~

**"Not found" does not always prove the operation never existed.** Systems can have eventual consistency, replica lag, differing permissions, or expired keys. The API must publish how to interpret `404` and sync delays.

### 16.1. Lookup Endpoints Require Scoping and Authorization

Example:

~~~http
GET /v1/operations/by-client-reference/partner-a-781 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

A possible response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-701",
  "clientReference": "partner-a-781",
  "status": "SUCCEEDED",
  "result": {
    "orderId": "ord-501"
  }
}
~~~

This URI is an **illustrative choice**; there is no single universal lookup endpoint across all APIs. The server must still enforce **tenant and permission checks** so callers cannot guess business IDs to probe others' results.

### 16.2. Certainty of "Not Found"

The contract should answer:

- Is the lookup endpoint consistent with the write store?
- Does the operation appear before or after acceptance?
- How long must a client wait before assuming unreceived?
- How long are idempotency keys retained?
- Once an operation expires past retention, where can the client verify outcomes?
- Are reliable events/webhooks available to aid reconciliation?

Deduplication workflows must rest on **explicit commitments**, never inferring from GET 404 across all situations.

## 17. Cancellation, Timeouts, and Retries Need Method-Specific Policies

HTTP methods convey semantics helping clients judge retry safety, yet **are not magic transaction recovery**.

| Operation | Aborting HTTP request after timeout | Typical retry approach |
|---|---|---|
| **GET collection** | Can stop waiting/reading to save resources | Bounded retry possible; mind rate limits and page consistency |
| **GET status** | Can stop waiting and poll again | Usually safe within bounds |
| **Idempotent PUT** | Uncertain whether applied if response lost | Check preconditions/versions and business semantics |
| **DELETE** | State may already have changed | Next response may differ (204 then 404); check contract |
| **POST create order/job** | Does not auto-rollback | Use idempotency/lookup before retrying |
| **POST payment** | May already have charged | Never retry as new intent; reconcile |
| **POST cancel** | Only a business request | Design idempotently / look up cancel status |

### 17.1. Safe and Idempotent

GET/HEAD are safe in HTTP intent; PUT/DELETE are idempotent by method semantics, yet **server implementations, state, and preconditions** still affect practical retry safety.

POST/PATCH **are not idempotent by default**. Specific APIs may design safe operations using idempotency keys or unique business IDs. Never infer retry safety solely from a status like 502/504.

### 17.2. Budgeted Retries

A client may use:

~~~text
maxAttempts = 3
perAttemptTimeout = 5 seconds
overallDeadline = 12 seconds
backoff = exponential with jitter

if attempt returns network timeout:
    do not immediately create new business intent
    reconcile operation outcome first
~~~

For `429` and `503`, apply `Retry-After` per contract while deadline remains. Never let SDK, gateway, and application **each retry three times** without coordination, as total requests multiply sharply.

## 18. Polling Status and Handling Terminal Results

A job API may return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op-701",
  "status": "RUNNING",
  "progressPercent": 45,
  "nextPollAfterSeconds": 5
}
~~~

`nextPollAfterSeconds` is a **custom field defined by the example API**, not a required HTTP field.

Clients should:

1. Poll GET at least at the published interval, adding backoff/jitter when appropriate.
2. Stop upon hitting a **terminal status** or overall monitoring deadline.
3. Never resend POST merely because the job is still RUNNING.
4. On `CANCEL_REQUESTED`, keep monitoring because the outcome may still be `SUCCEEDED`.
5. On `FAILED`, inspect error codes to decide between fixing input, starting a new operation, or reconciling.
6. Avoid aggressive polling that triggers 429 or overloads the status endpoint.

### 18.1. Do Not Treat Percentage as Proof of Completion

`progressPercent=100` does not mean SUCCEEDED unless the contract defines it that way. Treat `status` as the primary classifier and final completion as a committed terminal state.

### 18.2. If the Status Endpoint Returns 404/410

- **404** could mean wrong ID, unauthorized disclosure, replica lag, or nonexistent.
- **410 Gone** may be used for permanently retired resources, though no rule requires every expired job to return 410.
- Never assume 404/410 means the job was cancelled or never ran.
- The contract should state retention periods and how to query business history/receipts.

### 18.3. Can Webhooks Replace Polling?

Webhooks/events can notify when a job completes or cancels, cutting polling load. Still, **webhooks can arrive late, duplicate, drop, or arrive out of order**, so consumers need origin verification, idempotent handling, and status GETs for reconciliation.

## 19. HTTP Statuses for Cancellation and Lookup

An illustrative contract might specify:

| Situation | HTTP status | Response/action |
|---|---|---|
| Job creation accepted | **202 Accepted** | Operation ID, statusUrl |
| GET running job | **200 OK** | `RUNNING` |
| GET completed job | **200 OK** | `SUCCEEDED` and result |
| Cancel request processing | **202 Accepted** | `CANCEL_REQUESTED`, statusUrl |
| Cancel confirmed immediately | **200 OK** with body or **204 No Content** per contract | Client treats as cancelled only if response semantics affirm it |
| Job already finished, uncancellable | **409 Conflict** when policy rejects | Read status and run compensation if needed |
| Job unauthorized for caller | **403/404** per policy | Never leak unauthorized contents |
| Invalid cancel parameters | **400/422** | Fix input |
| Exceeded cancel/poll rate | **429 Too Many Requests** | Wait per policy |
| Service temporarily unavailable | **503 Service Unavailable** | Reconcile and retry safely |
| Gateway timed out waiting for upstream | **504 Gateway Timeout** | **UNKNOWN OUTCOME**, never conclude cancelled/succeeded |
| Client timed out, no HTTP response | **No HTTP status** | Reconcile |

### 19.1. Example 409 After Job Already SUCCEEDED

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/operation-already-completed",
  "title": "Cannot cancel an already completed operation",
  "status": 409,
  "code": "OPERATION_ALREADY_COMPLETED",
  "operationId": "op-701",
  "resolution": "FETCH_RESULT_OR_START_REVERSAL"
}
~~~

`code`, `operationId`, and `resolution` are extension members defined by the illustrative API, not mandatory RFC 9457 Problem Details fields.

### 19.2. Never Use 408 to Mean "Client Clicked Cancel"

**408 Request Timeout** describes a timeout when the server did not receive a complete request message in time; it is not a standard status for clients to signal "user clicked Cancel."

Once the client disconnects, the server usually **has no channel left to deliver an error response**. Record the event in telemetry and use a dedicated cancel contract when needed.

### 19.3. Do Not Return Overly Detailed Errors

A rejected cancel response must not leak another tenant's data or full payment payloads. Return stable error codes, request IDs, and authorized details only.

## 20. Handling Side Effects: Rollback, Compensation, and Committed States

Inside a single database transaction before COMMIT, rollback works. Across multi-system integrations:

~~~text
Order Service:
  DB commits order
     |
     v
Payment Provider: charge succeeds
     |
     v
Shipping Service: shipment order accepted
~~~

If a user "cancels" after charge succeeded and shipment was dispatched, there is no **automatic distributed rollback** unless the architecture provides coordination and all parties genuinely support it.

### 20.1. Compensation Is a New Business Operation

Needed actions might include:

- Refunding the captured payment.
- Issuing a stop-shipment command if the carrier allows it.
- Releasing held inventory.
- Marking the order `CANCELLED`/`RETURN_PENDING` per rules.
- Recording audits and notifying final outcomes.

**Compensation does not mean every external effect can be cleanly undone.** For example, a sent email cannot be "recalled" merely by flipping a database flag.

### 20.2. Sagas and Intermediate States

A saga might progress:

~~~text
ORDER_CREATED
  -> PAYMENT_AUTHORIZED
  -> SHIPPING_REQUESTED
  -> COMPLETED

When cancellation is needed:
  -> CANCELLATION_REQUESTED
  -> REFUND_PENDING
  -> SHIPPING_STOP_PENDING
  -> CANCELLED / PARTIALLY_COMPENSATED / MANUAL_REVIEW
~~~

State names are illustrative. **Never publish CANCELLED while major side effects remain unresolved against business commitments.** If a compensating step fails, surface clear states and exception workflows.

### 20.3. Outbox and Reliable Messaging

If a transaction commits an order and the process crashes before emitting the event, the signal is lost. The **transactional outbox** pattern writes business changes alongside an outbox record in one DB transaction; a worker then publishes events with retries.

Events may be delivered **multiple times**, so consumers must be idempotent. Cancelling the order-creation request **cannot erase an already-committed outbox event** without explicit domain rules.

## 21. Queues, Worker Crashes, and At-Least-Once Delivery

Background work often runs over message queues. Plan for:

- Worker claims job then crashes before ACK.
- Queue redelivers the message.
- Worker commits side effects yet fails to write `SUCCEEDED` due to an error.
- Cancel request arrives mid-execution.
- `CANCEL_REQUESTED` and `SUCCEEDED` events arrive at consumers in different orders.
- An expired job gets redelivered after reaching a terminal state.

### 21.1. Never Rely on "Every Message Processes Exactly Once"

Many queues guarantee **at-least-once delivery**; retries produce duplicates. Even queues with deduplication **cannot automatically guarantee exactly-once side effects across multiple external systems**.

Combine operation IDs, idempotency, state CAS, and event deduplication where appropriate.

### 21.2. Worker Redelivered an Already-CANCELLED Job

Pseudocode:

~~~text
onMessage(operationId, deliveryId):
    operation = loadAndAuthorizeWorkerScope(operationId)

    if operation.status is terminal:
        acknowledgeMessage()
        return

    if operation.status == CANCEL_REQUESTED:
        finalizeCancellationIfSafe()
        acknowledgeMessage()
        return

    if claimOperationAtomically():
        processWithCheckpointAndIdempotency()
    else:
        handleAlreadyClaimedOrRetry()
~~~

Never let an old message **revert a terminal status back to RUNNING**. Also ensure `acknowledgeMessage()` aligns with delivery and transaction guarantees; this example is illustrative.

### 21.3. Job Retention Differs from Business Retention

Operation status may expire after a window while orders, payments, or audits must persist longer by policy. When pruning job metadata, preserve ways to **reconcile critical outcomes** via business IDs so clients never lose the ability to verify whether a payment happened.

## 22. Security and Privacy When Implementing Cancel/Status

**Status endpoints and cancellation endpoints are business-impacting APIs.** Never let guessing an `operationId` allow viewing or cancelling someone else's job.

### 22.1. Enforce Permissions at Every Step

- Authenticate callers using proper credentials.
- Verify tenant/principal and resource ownership.
- Separate **read status**, **cancel operation**, and **start compensation** permissions.
- Validate business state, not just URI permissions.
- Re-check authorization on retries, webhooks, or delayed worker execution.
- Never blindly trust self-declared `tenantId` or `callerId` in request bodies.

### 22.2. Never Leak Data Through Status/Errors

A status GET can reveal timing, report types, row counts, progress, or download paths — all potentially sensitive.

Responses should **minimize** disclosure per permissions, omitting raw access tokens, long-lived signed URLs, payment details, or stack traces in errors.

### 22.3. Protect Idempotency Keys and Request IDs

An idempotency key can identify a sensitive intent. Never turn it into a "public bearer password" granting unauthenticated operation lookup. Never log tokens, session cookies, or sensitive bodies in traces/logs; use request IDs, operation IDs, and error codes as needed.

### 22.4. Prevent Cancel/Poll Abuse

Clients may poll too rapidly or spam cancel requests. Enforce quotas/rate limits, return 429 above thresholds, and stop a single client from overwhelming workers with thousands of pointless cancel commands.

## 23. End-to-End Scenario: Creating a Shipment and Clicking Cancel Mid-Disconnect

System A creates a shipment at partner B. Creating it may cause B to call carrier C.

### 23.1. Illustrative Contract

| Aspect | Design rule |
|---|---|
| Create shipment | `POST /v1/shipments` with `Idempotency-Key` |
| Async status | `GET /v1/operations/{operationId}` |
| Cancel | `POST /v1/operations/{operationId}/cancellation` |
| Lookup after lost response | Query by business ID/idempotency key within tenant scope |
| Terminal states | SUCCEEDED, FAILED, CANCELLED; optional compensation states |
| Cancel while QUEUED | Can cancel before C receives command |
| Cancel while RUNNING | Best-effort, not guaranteed |
| Cancel after C accepted | May require separate stop-shipment/reversal |
| Retries | Deadline, backoff/jitter, duplicate protection |
| Permissions | Only authorized principals may view/cancel operation |

### 23.2. Event Flow

~~~mermaid
sequenceDiagram
    participant A as Partner A
    participant B as Shipping API B
    participant Q as Queue / Worker
    participant C as Carrier C
    A->>B: POST /shipments + key K
    B->>Q: Persist operation op-801
    B--xA: 202 response lost to timeout
    A->>B: GET outcome by clientReference/key K
    B-->>A: 200 RUNNING, operationId op-801
    A->>B: POST /operations/op-801/cancellation
    B-->>A: 202 CANCEL_REQUESTED
    Q->>C: Dispatch command already sent prior to cancel
    C-->>Q: Command accepted
    Q->>B: Persist real state, trigger compensation if needed
    A->>B: GET /operations/op-801
    B-->>A: Terminal outcome per contract
~~~

**Never display "Shipment cancelled" merely because `202 CANCEL_REQUESTED` arrived.** If C already accepted the shipment, B may need to send a **stop shipment** request or enter a manual-support state.

### 23.3. When Cancel Wins Before Dispatching to C

If B proves the operation stayed QUEUED and the worker caused no side effects, B records `CANCELLED`, frees quotas, and completes cancellation. A GETs:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-801",
  "status": "CANCELLED",
  "cancellation": {
    "outcome": "CANCELLED_BEFORE_DISPATCH"
  }
}
~~~

### 23.4. When Uncancellable

If C accepted the shipment and business rules forbid stopping, B records `SUCCEEDED` and returns `409` to late cancel requests, or an equivalent terminal state per contract. A must know **a real shipment exists**, avoiding creating a duplicate.

### 23.5. When Cancel Was Sent Yet C Has Not Responded

B can remain in `CANCEL_REQUESTED` or `CANCELLATION_PENDING_EXTERNAL_CONFIRMATION` per contract. Once C replies, B transitions to terminal. If C never replies, apply a deadline/escalation rather than leaving the client waiting forever.

## 24. OpenAPI 3.1: Job and Cancellation Contract

Condensed example covering job creation, status, and cancel request. States and URIs are **educational examples**:

~~~yaml
openapi: 3.1.0
info:
  title: Async Orders Export API
  version: 1.0.0
paths:
  /v1/exports:
    post:
      summary: Accept report export request
      security:
        - apiOAuth: [exports:create]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [reportType, month]
              additionalProperties: false
              properties:
                reportType:
                  type: string
                  enum: [ORDERS_SUMMARY]
                month:
                  type: string
                  pattern: '^[0-9]{4}-[0-9]{2}$'
      responses:
        "202":
          description: Accepted, processing asynchronously
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        "409":
          description: Idempotency key/intent conflict
        "422":
          description: Invalid input
        "429":
          description: Rate limit exceeded
  /v1/operations/{operationId}:
    get:
      summary: Look up operation status and result
      security:
        - apiOAuth: [operations:read]
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Current status
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Operation'
        "404":
          description: Not found or not disclosed
  /v1/operations/{operationId}/cancellation:
    post:
      summary: Best-effort cancellation request
      description: >
        A 202 response only confirms the cancellation request was received;
        the job may still become SUCCEEDED if past the point of no return.
      security:
        - apiOAuth: [operations:cancel]
      parameters:
        - name: operationId
          in: path
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Cancellation request accepted, not yet guaranteed cancelled
        "200":
          description: Contracted outcome if resolved immediately
        "409":
          description: Operation already terminal or uncancellable
        "404":
          description: Not found or not disclosed
        "429":
          description: Rate limit exceeded
components:
  securitySchemes:
    apiOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            exports:create: Create export
            operations:read: Read status
            operations:cancel: Request cancellation
  schemas:
    Operation:
      type: object
      required: [operationId, status]
      properties:
        operationId:
          type: string
        status:
          type: string
          enum: [QUEUED, RUNNING, CANCEL_REQUESTED, CANCELLED, SUCCEEDED, FAILED]
        result:
          type: object
          additionalProperties: true
        error:
          type: object
          additionalProperties: true
~~~

OpenAPI does not automatically build workers, transactions, idempotency stores, cancellation semantics, or authorization. **Descriptions and operational docs must explicitly publish state transitions, retention, cancellation guarantees, status lookups, side effects, and retry policies.**

### 24.1. Schema Extensions in Production

You may add `createdAt`, `updatedAt`, `expiresAt`, `nextPollAfterSeconds`, `cancellable`, `resultUrl`, and `error.code`. Give each field clear meaning; note that `cancellable=true` during a GET may **no longer hold** when POST cancel arrives due to concurrency.

### 24.2. Contract Changes Require Compatibility Review

If an older version returned `CANCELLED` immediately on cancel while a new version returns `CANCEL_REQUESTED`, legacy clients may misreport errors. Adding terminal states or changing timeout semantics requires **compatibility reviews and SDK upgrades**.

## 25. Client Algorithm Pattern When Responses Can Be Lost

Pseudocode illustrating a client creating a job with idempotency and status checking:

~~~text
intentId = stableIdForThisBusinessAction()
key = getOrCreateIdempotencyKey(intentId)

try:
    response = POST /v1/exports with key and payload

    if response is 202:
        operationId = response.operationId
        monitorOperation(operationId)
    else if response is 4xx requiring input correction:
        stopAndFixRequest()
    else if response is retryable transient error:
        reconcileByKeyBeforeRepeatingWrite()
    else:
        handleAccordingToContract()

catch networkTimeoutOrDisconnect:
    state = UNKNOWN_OUTCOME
    outcome = lookupByBusinessIdOrKey(key)

    if outcome has operationId:
        monitorOperation(outcome.operationId)
    else if contractCanProveNotAccepted(outcome):
        safelyRetrySameIntentWithSameKey()
    else:
        markPendingVerification()
        escalateOrRetryLookupWithinDeadline()
~~~

### 25.1. When the User Requests Cancellation

~~~text
userRequestsCancellation(intentId):
    operation = lookupKnownOperation(intentId)

    if operation is not yet known:
        markCancelIntentPendingVerification()
        continueSafeLookup()
        return

    if operation.status is terminal:
        showActualOutcomeAndAvailableBusinessActions()
        return

    response = POST /operations/{operation.id}/cancellation

    if response indicates request accepted:
        show("Cancellation requested")
        monitorOperation(operation.id)
    else:
        handleConflictOrPermissionError()
~~~

Key takeaway: **never pretend "cancelled" before knowing the operation ID or confirming terminal state**. Architectures supporting "user clicks cancel before server returns operationId" must support lookup by stable intent or attaching cancel intent to an in-flight intake.

### 25.2. Bounding Retries and Polling

~~~text
maxCreateAttempts = 3
perAttemptTimeout = 5 seconds
reconciliationDeadline = 60 seconds
maxPollingInterval = 15 seconds

poll status with backoff + jitter
respect Retry-After when available and sensible
stop on terminal status
escalate if reconciliation deadline exceeded
never start a new business intent just because one attempt timed out
~~~

These illustrative values do not fit every business domain. Never let **SDK + gateway + service** independently multiply retries.

## 26. Acceptance Testing: Deliberately Induce Lost Responses and Races

| Test scenario | Expected result |
|---|---|
| Client cancels GET before query finishes | Client stops waiting; server cleans resources if possible |
| Client closes connection after sending full POST | No automatic rollback assumed; outcome reconciled |
| Browser `AbortController.abort()` | Never marks server business operation CANCELLED |
| Gateway times out while backend COMMITS | Client discovers outcome via lookup/idempotency |
| Server returns 202 yet client misses it | Looks up by stable key, creates no duplicate job |
| Returns 202 before persisting job then process crashes | Test exposes job-loss bug |
| Cancel while QUEUED | Cancelled if policy permits and worker has not claimed |
| Cancel while RUNNING | Transitions to CANCEL_REQUESTED, not yet terminal |
| Cancel while SUCCEEDED | 409 or current status per contract, no fake CANCELLED |
| Cancel arrives concurrently with worker writing SUCCEEDED | One consistent terminal outcome via CAS/transaction |
| Worker crashes after COMMIT before ACK | Redelivered message handled safely, zero duplicate side effects |
| Worker receives redelivered CANCELLED job | Never reverts to RUNNING |
| Cancel before payment commit | Rolls back if permitted and genuinely uncommitted |
| Cancel after payment commit | Never fakes rollback; triggers reversal/refund per policy |
| Cancel after email sent | Never claims email was recalled |
| Client retries with same idempotency key | Creates no second operation or business effect |
| Same key with different payload | Clear contract error, never runs new intent under old key |
| Cancel request times out | Client looks up status, resends safely per contract |
| GET status returns CANCEL_REQUESTED | Client keeps polling, never reports cancellation succeeded |
| CANCEL_REQUESTED then SUCCEEDED | Valid only if best-effort contract permits and states explain it |
| GET job returns 404 right after create | Never assumes job never existed; accounts for consistency |
| Status resource past retention | Alternative path exists to reconcile critical business outcome |
| Polling too fast | 429/rate protection triggers, client backs off |
| Job resource owned by another tenant | Cannot view or cancel, leaks zero data |
| Handler cancels yet downstream lacks cancel support | Never writes CANCELLED before confirming outcome |
| Streaming response cut mid-way | Client never treats partial data as complete |
| Download resume encounters different ETag version | Never stitches mismatched representations |
| Outbox event redelivered | Consumer creates zero duplicate side effects |
| Prolonged network partition | Client marks UNKNOWN/PENDING_VERIFICATION and escalates |
| Proxy logs show 499 | Never claims client received HTTP 499 |
| SDK hits 408/504 | Classified properly, separated from user cancellation |
| HTTP deadline expires while job still RUNNING | Job follows its own contract lifecycle, never marked failed solely from HTTP timeout |

**Test across multiple breakpoints**: before sending body, after server reads body, before COMMIT, right after COMMIT, after enqueueing, and after external providers receive commands. Testing only one "client disconnects early" case leaves critical failure windows uncovered.

## 27. Observability: Measure True State Instead of HTTP Status Alone

A dashboard counting only `5xx` cannot reveal how many orders committed while clients missed the response. Track both **HTTP attempts** and **business operations**.

### 27.1. Useful Metrics

| Metric | Question it answers |
|---|---|
| HTTP client disconnect rate | Which endpoints see clients leaving early? |
| Gateway 499 / timeout / 504 | Which intermediate layer is cutting off time? |
| Server work continued after disconnect | Is work still running after connections drop? |
| Request cancellation acknowledged | How do handlers/drivers actually respond to cancel signals? |
| Operations QUEUED/RUNNING | Active/pending job counts and wait durations |
| CANCEL_REQUESTED age | Are any cancel requests stuck too long? |
| Cancellation success vs. too-late rate | Fraction of cancel requests that actually succeed |
| UNKNOWN_OUTCOME and reconciliation rate | How many operations need reconciliation from lost responses? |
| Duplicate/idempotency replay | Are repeated requests handled without duplicate side effects? |
| Job status polling load | Is the status endpoint getting overloaded? |
| Compensations pending/failed | Are business reversals stuck unresolved? |
| Worker crash/redelivery | Are queues redelivering and reprocessing safely? |

### 27.2. Structured Logs

~~~json
{
  "event": "operation.cancellation.requested",
  "requestId": "req-701",
  "operationId": "op-701",
  "actorCategory": "partner",
  "previousStatus": "RUNNING",
  "newStatus": "CANCEL_REQUESTED",
  "result": "accepted_for_processing"
}
~~~

Logs can include **request ID, operation ID, error code, status transitions, and durations** within authorized scopes. Never log raw access tokens, payment contents, cookies, or full sensitive payloads.

### 27.3. Separating Cause and Consequence

A request can be classified at three layers:

~~~text
transportOutcome = CLIENT_DISCONNECTED
serverExecutionOutcome = COMMITTED
businessOutcome = SUCCEEDED
~~~

If logs only capture `transportOutcome`, operators draw wrong conclusions. Use **correlation/trace IDs** linking attempts to operations, without assuming request ID equals idempotency key.

## 28. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Closing the tab stops the server." | Client stops waiting; server may keep running |
| "AbortController auto-rolls back the database." | It is a client signal; does not govern server transactions |
| "HTTP 499 is a standard status clients receive." | 499 is non-standard, typically logged by proxies |
| "408 means user clicked Cancel." | 408 reports timeout receiving the full request message |
| "504 proves backend did not execute." | Gateway timeout does not indicate whether commit happened |
| "Connection reset means zero side effects." | Response may be lost after COMMIT |
| "202 means the task is done." | Only accepted for processing |
| "202 from cancel means already CANCELLED." | Usually only recorded the cancel request |
| "CANCEL_REQUESTED is terminal." | No; wait for terminal outcome |
| "CANCELLED and SUCCEEDED can flip back and forth freely." | Terminal states need consistent commitments |
| "Server detecting disconnect can stop all downstreams." | Some downstreams/transactions cannot abort |
| "Rollback after COMMIT just calls DB rollback." | Post-commit requires compensating business actions if supported |
| "Cancelling payment and refunding are identical." | Refunds are distinct business operations with separate rules |
| "GET status 404 proves job never existed." | Could be lag, permissions, wrong ID, or retention expiry |
| "Idempotency key and request ID are the same." | Key identifies intent; ID traces an HTTP attempt |
| "Retrying POST with a new key is safe after timeout." | Risks duplicate side effects |
| "Queues guarantee exactly-once side effects." | Deliveries can repeat; idempotency and consistency remain needed |
| "Sending a cancellation token downstream is enough." | Downstream must support it and side effects must be tracked |
| "Infinite timeouts solve reliability." | Ties up resources and fails to eliminate dropped connections |
| "Polling every 100 ms is fastest." | Triggers load/rate limits without speeding up workers |
| "Anyone knowing a terminal job ID can view it." | Status/result/cancel still require authentication and authorization |
| "Skip logging because request aborted." | Minimum audits/metrics remain needed, without secrets |

## 29. Self-Check Questions

**Q1.** Client sends a order-creation POST and hits read timeout after sending the body. Can we conclude no order was created?

**Answer:** No. Server may have committed and the response was lost. Look up by business ID/idempotency key or operation ID rather than creating a fresh intent immediately.

**Q2.** User clicks Cancel triggering `AbortController.abort()`. Can UI show "Payment cancelled successfully"?

**Answer:** No. Abort only stops client-side HTTP exchange; call a business cancel/reversal API and confirm the outcome.

**Q3.** Server returns `202 Accepted` for `POST /exports`. Has the job succeeded?

**Answer:** Not necessarily. 202 confirms acceptance for processing; client must GET status or await notification.

**Q4.** Cancel POST returns `202` with `CANCEL_REQUESTED`. What happens next?

**Answer:** Client polls until terminal state; job may end `CANCELLED` or `SUCCEEDED` if best-effort cancel lost the race against commit.

**Q5.** Why can 499 not be used as a standard HTTP status across SDKs?

**Answer:** 499 is non-standard, logged by some proxies/servers when clients disconnect; disconnected clients may receive no response at all.

**Q6.** When a worker already committed payment before the user asks to cancel, can the committed transaction simply be rolled back?

**Answer:** No. Requires business reversal/refund or compensation per contract, if permitted; reconcile side effects carefully.

**Q7.** Cancel and complete arrive simultaneously. Why is compare-and-set needed?

**Answer:** To make state transitions atomic and prevent the system from declaring two conflicting terminal outcomes.

**Q8.** Status GET returns 404 once after a timed-out POST. Is it safe to retry creating a new job?

**Answer:** Not if the contract involves eventual consistency, TTLs, or permission masking. Establish clear lookup, key, and certainty policies before resending.

**Q9.** Queue redelivers a message after a worker crash. How do you prevent creating two shipments?

**Answer:** Use operation IDs, deduplication/idempotency, state CAS, unique business constraints, and partner reconciliation per contract.

**Q10.** Closing a report download stream at 30% — can the file be treated as complete?

**Answer:** No. Mark incomplete, check length/checksum/ETag, or resume only against matching versions if supported.

**Q11.** Why do GET and POST differ on retry decisions after disconnect?

**Answer:** GET is normally safe per HTTP; POST can create side effects, requiring idempotency or reconciliation before retrying.

**Q12.** Can one shared 5-second deadline govern both creating a job and running a 10-minute export?

**Answer:** No. HTTP request intake deadlines and background job execution deadlines are separate bounds.

## 30. Cancellation & Reliability Design Checklist

- [ ] Distinguished **client abort**, **transport disconnect**, **server execution cancellation**, and **business cancellation**.
- [ ] API never infers "rolled back" from timeouts, resets, or proxy 499s.
- [ ] Write operations carry **stable business intent IDs / idempotency keys** when retries may occur.
- [ ] Clients maintain **UNKNOWN_OUTCOME/PENDING_VERIFICATION** when responses vanish after potential side effects.
- [ ] **Lookup endpoints** exist to query results by known operation/business ID or key.
- [ ] Explicit rules for **404/410, eventual consistency, and retention** of operation statuses.
- [ ] Sync requests have bounded timeouts/deadlines; long tasks switch to **202 + jobs** when needed.
- [ ] Jobs are durably persisted before the server commits acceptance per contract.
- [ ] Defined **QUEUED, RUNNING, CANCEL_REQUESTED, CANCELLED, SUCCEEDED, FAILED**, and terminal semantics.
- [ ] `CANCEL_REQUESTED` is never treated as `CANCELLED`.
- [ ] Cancel endpoints document **best-effort vs. guaranteed**, permissions, preconditions, and how to GET results.
- [ ] Cancelling post-commit never rewrites history as "never succeeded."
- [ ] **Atomic state transitions/CAS** handle cancel vs. complete races.
- [ ] Cancellation propagates to abortable steps without **breaking commit invariants**.
- [ ] DB connections, streams, cursors, temp files, and concurrency slots clean up properly.
- [ ] Rules separate **pre-commit rollback** from **post-commit compensation** when business rules permit.
- [ ] Downstreams/external providers offer status/idempotency endpoints for reconciliation.
- [ ] Retries, polling, webhooks, and queues enforce caps, backoff+jitter, and deadlines.
- [ ] Redelivered queue messages never duplicate side effects.
- [ ] Status/cancel APIs enforce quotas and permissions protecting other users/tenants.
- [ ] No raw tokens/PII logged; correlation links HTTP attempts to business operations.
- [ ] Tested **commit-then-lost-response**, disconnects pre/post-body, and gateway timeouts.
- [ ] Tested **cancel vs. success races** across multiple workers/instances, not just sequentially.
- [ ] Tested crash/restart recovery and duplicate message/idempotency handling.
- [ ] Metrics track **work-after-disconnect, pending cancellations, UNKNOWN outcomes, compensation backlogs**.
- [ ] OpenAPI/SDKs and UI display "Cancellation requested" distinctly from "Cancelled successfully."
- [ ] Any change to terminal state semantics, TTLs, or cancel guarantees is evaluated for **API compatibility**.

## 31. Key Takeaways and References

**Disconnection only indicates the transport channel changed; it does not mean business execution ended.** When a client times out, closes a tab, aborts fetch, or gets gateway `504`, the server may not have received the request, may still be running, or may already have committed. For operations with side effects, the honest immediate state is **UNKNOWN**, requiring idempotency and status lookups to reconcile.

**Execution cancellation** is a technical capability, whereas **business cancellation** is a contract with states, permissions, preconditions, and outcomes. `202 Accepted` on a cancel endpoint may mean only **CANCEL_REQUESTED**; terminal results must still be verified. Rollback applies only to still-uncommitted work; post-commit, refunds, releasing holds, or recalling shipments are **separate compensating business operations**.

Reliable API design incorporates **operation IDs, status endpoints, cancel semantics, bounded retries/deadlines, idempotency, atomic state transitions, tenant security, minimal safe logging, and testing across tricky failure points**. That prevents two systems from confusing "no response" with "no outcome" or duplicating side effects during recovery.

**Guiding references:** RFC 9110 (*HTTP Semantics*: 202, 408, 409, 429, 503, 504, and method semantics); RFC 9113 (*HTTP/2*, stream control); RFC 9114 (*HTTP/3*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 6585 (*Additional HTTP Status Codes*); OpenAPI Specification 3.1; foundational literature on idempotency, transactions, transactional outboxes, and distributed systems. **Code 499 is not a standard HTTP status** and may appear in certain proxy logs. All URIs, payloads, time limits, and state machines in this lesson are teaching examples; verify against real contracts and systems before implementation.
