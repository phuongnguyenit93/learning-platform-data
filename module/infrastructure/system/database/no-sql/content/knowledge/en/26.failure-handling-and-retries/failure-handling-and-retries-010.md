# Application-Side Request Cancellation and Server-Side Work Continuing in NoSQL

## 1. Opening scenario: the “Cancel” button does not undo a committed transaction

A user opens a ticketing application, clicks **Pay**, then sees the loading screen take too long and presses **Cancel**. The UI closes the dialog, and the HTTP request is canceled in the browser. A few seconds later, the user receives a notification that the ticket booking succeeded.

From the user's perspective, this behavior looks contradictory:

- “I clicked cancel, why was I still charged?”
- “The browser says the request was canceled, does that mean the database rolled back?”
- “If I submit a new request, will I be charged twice?”

From the system's perspective, the events may unfold like this:

```text
  Browser            API Server             NoSQL Database       Payment/Worker
     |                    |                        |                    |
     | POST /checkout     |                        |                    |
     |------------------->|                        |                    |
     |                    | Reserve order          |                    |
     |                    |----------------------->|                    |
     |                    |       COMMITTED        |                    |
     |                    |<-----------------------|                    |
     |                    | Publish/dispatch work  |                    |
     |                    |-------------------------------------------->|
     | Click CANCEL       |                        |                    |
     X  HTTP connection   |                        |                    |
     |                    |                        |              charge succeeds
     |                    |                        |                    |
     |     response cannot be delivered           |                    |
     |                    |                        |                    |
```

**Canceling a request on the client does not mean canceling work already accepted on the server; canceling a server task does not mean rolling back a committed write; rolling back a database transaction does not automatically undo side effects outside the database.**

This is a core issue in the **Distributed Failures and Retries** chapter for NoSQL. In a system with multiple layers such as a browser, API gateway, application server, database cluster, message broker, and workers, one layer declaring **“canceled”** only has meaning within **that layer's scope**.

The goal of this lesson is to distinguish the types of cancellation, analyze unknown write outcomes, design cancellation APIs with clear semantics, and protect business workflows from duplicate writes, lost money, accidental deletions, or misleading responses when a request is interrupted mid-flight.

## 2. Five concepts commonly lumped together under “cancellation”

| Concept | What actually happens | What **must not** be inferred |
|---|---|---|
| **Client-side cancellation** | The UI/SDK stops waiting for or processing the response | That the server stopped executing |
| **Transport cancellation/disconnect** | The HTTP/TCP connection or RPC stream is closed/canceled | That the database command has not committed |
| **Deadline/timeout** | A layer decides it has waited too long | That the operation definitely failed or rolled back |
| **Server-side cooperative cancellation** | The server marks a stop request; code/driver/engine may recognize it | That all steps and side effects are reversed |
| **Transaction abort/rollback** | An uncommitted transaction is aborted per the database contract | That emails, payments, events, or external calls are undone |
| **Compensation** | Creates a new business action to offset an outcome that already occurred | That history looks as if the operation never happened |

A system may support several types in this table while not supporting others. For example, a Java library can cancel a `CompletableFuture`, an API server can receive a disconnect signal, and a MongoDB driver can cancel certain operations, yet a message already emitted to a queue is still waiting to be consumed by a worker.

### Questions to ask whenever you see the word “cancel”

1. **Who requested the cancellation?** The browser, API gateway, job scheduler, operator, or database?
2. **What is being canceled?** Waiting for a result, a network request, a running query, an uncommitted transaction, a long-running job, or a business decision?
3. **Which layer does the cancellation reach?** Only the UI, application handler, DB driver, database server, broker, or external provider?
4. **Is cancellation best-effort or guaranteed?** The signal may arrive late, be lost, or the operation may have passed the point of no return.
5. **Has a success ACK already been returned?** If already committed, cancellation must not pretend to be a rollback.
6. **How does the client verify the outcome?** Job status, idempotency key, transaction ID, committed version, or ledger?

Many bugs happen because systems answer all of these questions with **a single Boolean `cancelled=true`** without specifying its scope.

## 3. One request has multiple distinct lifecycles

An order creation operation has at least four lifecycles:

```text
Client request life:
  CREATED -> SENT -> WAITING -> COMPLETED / CANCELED / TIMED_OUT

Application handler life:
  RECEIVED -> VALIDATED -> EXECUTING -> RESPONDING / FAILED

Database operation life:
  NOT_SENT -> RUNNING -> COMMITTED / ABORTED / UNKNOWN

Background job life:
  ENQUEUED -> CLAIMED -> EXECUTING -> SUCCEEDED / FAILED / CANCELED
```

These lifecycles **do not transition states at the same time**.

For example:

```text
Client:       CANCELED
API handler:  EXECUTING
Database:     COMMITTED
Background:   ENQUEUED
```

This is not an impossible state. It accurately describes the phenomenon “the user canceled the screen, and the server is still working.”

### A table of possible event timings

| When the user cancels | What the server may have already done | Valid outcome that must be accounted for |
|---|---|---|
| Before sending the request | No request has reached the server yet | No server action **only if verified not sent** |
| After sending, before the server receives it | The message may be in flight on the network | The server may receive it after the client already canceled |
| While the handler is running | The query/worker may not have received the signal | The handler can still continue |
| After the write is committed | The data is already in effect | Must verify or compensate, not call it a rollback |
| After the event is written/published | Other workers can run | Canceling HTTP does not delete an accepted event |
| After the payment provider receives the command | The provider may charge | Must use provider idempotency/status/refund semantics |
| While the server is sending the response | The client does not receive the ACK | The operation's outcome may be **unknown to the client** |

The moment “Cancel” is clicked on the UI is just a point on the timeline of **one participant**. It does not define the ordering of events that have already occurred in the database and other participants.

## 4. Why doesn't the client know whether the server committed?

Consider two worlds:

**World A:**

```text
Client -> Server: UPDATE order to SUBMITTED
Network drops request before server receives it
Client: TIMEOUT/CANCELED
Database: no write
```

**World B:**

```text
Client -> Server: UPDATE order to SUBMITTED
Server -> Database: COMMIT SUCCESS
Server -> Client: response gets lost
Client: TIMEOUT/CANCELED
Database: order is SUBMITTED
```

In both worlds, the client may only observe:

```text
Request did not complete from my perspective.
```

Yet the database is in different states. **From the absence of a response, the client cannot reliably distinguish these two worlds** without additional evidence.

This is the foundation of **unknown commit outcome**, **ambiguous result**, or **uncertain result** in distributed systems.

### Three states that cannot be merged

- **Known committed:** there is valid confirmation of commit under the required contract.
- **Known not committed:** there is reliable evidence that the operation could not have committed (for example, rejected prior to the write step per documented protocol semantics).
- **Unknown:** the request may or may not have committed; a timeout/disconnect is not enough to pick one of the two.

**Only under a clear not-committed condition may an application treat a retry as an entirely new attempt**. In the unknown case, the logical operation's identity must be preserved so it can be looked up and duplicates avoided.

## 5. Client-side cancellation is only an event in one process

In a browser, a fetch can be canceled with `AbortController`:

```javascript
const controller = new AbortController();

async function submitOrder(orderId, requestId) {
  const response = await fetch("/api/orders/submit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ orderId, requestId }),
    signal: controller.signal
  });

  if (!response.ok) throw new Error("Submit failed");
  return response.json();
}

// User clicks "Cancel":
controller.abort();
```

Calling `abort()` can stop the fetch and reject the associated Promise on the client. However:

- The request may already have crossed the network and reached the server.
- The server handler may already be calling the database.
- The database may already have committed.
- The broker may already have received the event.
- The server does not necessarily have a way to undo everything after the client stops waiting.

Therefore, in the UI, you should not immediately display **“Order canceled successfully”** merely because `fetch` was aborted. For an operation with business side effects, an accurate message might be:

> “Stopped waiting for response. Order submission status is being verified.”

After that, the application calls a lookup endpoint using `requestId` or `orderId` with appropriate read semantics.

### Canceling a pure read differs from canceling a write

For a **read-only** request, client-side cancellation usually has no business mutation impact, though the server may still waste CPU, I/O, and network bandwidth on a query whose recipient is gone.

For a **write** request, the problem is not just wasted resources: if the client mistakenly assumes “cancel = failed” and resends with a new ID, it can create **two orders, double loyalty points, or a double charge**.

## 6. HTTP disconnect is not a transaction rollback

An HTTP server may detect:

- The client closed the connection.
- The context/aborted signal attached to the request was canceled.
- Writing the response failed because the socket is gone.
- A reverse proxy closed the upstream request.

However, a handler may have already decoupled the work from the HTTP lifecycle:

```text
HTTP request
    |
    +--> validate
    +--> persist job record
    +--> enqueue task
    +--> return response

Worker process
    |
    +--> consume task
    +--> write database
    +--> call external provider
```

Even if the HTTP request is canceled after the job has been accepted, the worker can continue because it has **its own lifecycle**.

### What the server can do upon receiving a disconnect

If the operation has not yet caused irreversible effects:

- Stop unnecessary computation.
- Stop reading further data.
- Stop issuing downstream requests that are no longer needed.
- Send cancellation to the driver/query engine if supported.
- Close resources once they are known to be unneeded.

If the operation has already committed or dispatched durable work:

- Record the committed/accepted state.
- Allow the client to look up the result upon reconnect.
- If the business domain allows it, accept **a separate cancellation request** with its own state machine and point of no return.
- Do not rewrite history to “never sent” just to match UI state.

### HTTP 499 is not evidence from the database

Some reverse proxies use status code **499** in access logs to indicate that the client closed the connection before the server sent a response. This is an indicator at the **proxy/transport layer**, not a standard HTTP status code used by all servers, and it **does not prove that the database aborted**.

When investigating, you must correlate `requestId` from proxy -> service -> database/queue/worker, rather than merely counting 499s.

## 7. Timeouts do not have the same semantics at every layer

A single request may encounter multiple deadlines:

```text
Browser deadline:           5 seconds
API gateway timeout:        10 seconds
Service request timeout:     8 seconds
Database driver timeout:     6 seconds
Database operation limit:    per-command setting
Background job timeout:      2 minutes
```

These are **illustrative numbers**. There is no rule saying a 5-second browser timeout forces every layer to automatically stop after 5 seconds.

### Types of timeouts to distinguish

| Type | Example | Scope |
|---|---|---|
| Connection timeout | Cannot connect to DB | The operation may not have been sent yet |
| Socket/read timeout | No response received within the limit | Server operation may still be running or already committed |
| Client-side future timeout | Caller stops waiting | Does not automatically stop runnable/remote operations |
| RPC deadline | Deadline signal propagated over RPC | Server must cooperate to stop |
| Server execution time limit | DB engine bounds a supported command | Does not automatically undo committed side effects |
| Transaction timeout | Transaction exceeds engine-enforced limit | Must check specific commit/abort semantics |
| Worker lease timeout | Worker loses ownership of a job | Old worker may still be running without fencing |

### Configuring deadlines by budget

If a service aims to respond within 3 seconds, it might allocate a budget:

```text
Total service deadline: 3000 ms
  Authentication:        100 ms
  DB command:           1200 ms
  External provider:    1000 ms
  Response/network:      200 ms
  Retry/overhead buffer: 500 ms
```

These values are illustrative only. You should use an **absolute deadline or remaining budget** so each downstream call is not granted a fresh 3-second budget, which would cause total duration to grow excessively.

However, propagating a deadline only gives layers an **opportunity** to stop work. It **does not create a distributed rollback** for anything already committed.

## 8. Deadline propagation and cooperative cancellation

In RPC frameworks like gRPC, the caller can attach a **deadline** and cancel a call. The server can be notified and learn that the deadline has expired. Still, the server handler must cooperate:

```text
Client deadline expired
       |
       v
RPC cancellation signal
       |
       v
Service handler checks cancellation
       |
       +--> before commit: may stop safely
       |
       +--> after commit: must report/record committed outcome
```

A long-running handler can:

- Check the cancellation flag between batches.
- Avoid issuing additional downstream requests.
- Cancel a running query through a supported API.
- Release resources that are no longer needed.
- **Not** invent a “rollback” step that lacks authority to reverse an external provider.

### When the deadline expires while the service is still running

If the handler does not inspect the context or calls a blocking library that ignores cancellation, work can continue until completion. Some client libraries attempt to send transport-level cancellation, yet the server/database may not handle it immediately or with the desired semantics.

**Cooperative cancellation** means cooperation is required and may be delayed; it is not an “instant kill across every machine” mechanism.

### Cancellation boundary

Define a clear boundary:

```text
PREPARE -> CHECK CANCEL -> COMMIT/IRREVERSIBLE STEP -> COMPLETE
                         ^
                 last safe cancellation boundary
```

If the business domain does not allow cancellation after payment is confirmed, the API must state clearly **whether cancellation happened before or after which boundary**. “Cancellation requested” does not automatically equal “cancellation completed.”

## 9. Transaction abort during execution vs. canceling after commit

A database transaction may follow a lifecycle like:

```text
STARTED -> OPERATIONS -> PREPARING -> COMMITTING -> COMMITTED
           |                  |
           +------ ABORT -----+
```

Before commit, the engine may allow **aborting the transaction** under appropriate APIs and conditions. After the transaction has committed, a late request cancellation cannot be turned into “the transaction never happened.”

### Scenario: cancel before commit

```text
T0 Begin transaction
T1 Update order status
T2 Cancellation received
T3 Abort transaction
T4 Status remains unchanged
```

If the updates are truly inside the same transaction and the abort succeeds per the engine contract, their committed state is discarded.

### Scenario: cancel after commit

```text
T0 Begin transaction
T1 Update order status
T2 Commit succeeds
T3 Cancellation received
```

At T3, if the business requirement is “I no longer want this order,” a **new operation** such as `cancelOrder` is needed, subject to conditions and order state. This is not a rollback of the old transaction.

### Commit in progress while client stops waiting

```text
T0 Client sends COMMIT
T1 Database commits
T2 Client cancels connection
T3 ACK not delivered
```

The outcome on the client is **unknown**, even though the database committed. This case requires **retrying commit if appropriate for the API, checking a ledger/state, or verifying by transaction ID** per engine mechanisms; do not create a brand-new transaction with the same effect.

## 10. Distinguishing abort, undo, and compensation

Suppose a user buys a ticket:

```text
1. Reserve seat in NoSQL
2. Charge card via payment provider
3. Issue electronic ticket
4. Send confirmation email
```

When the client cancels the HTTP request after step 2:

- The database transaction in step 1 has already committed.
- The payment provider may already have charged the card.
- Steps 3 and 4 may continue on a queue.

You cannot use a NoSQL `rollback` to **erase the payment transaction at the provider**. To reverse it, you need a **separate refund/cancel operation**, audited and subject to validity rules.

| Technique | Scope | Does it erase the effect from history? |
|---|---|---|
| DB transaction abort | Writes belonging to an uncommitted transaction | No committed effect per DB semantics |
| DB compensating update | Data in the DB after commit | No; appends a new write |
| Payment refund | A new transaction with the payment provider | No; both charge and refund exist |
| Event cancellation | Prevents some handlers from continuing if not yet processed | Does not retract an already-processed event |
| Search index rebuild | Derived data | Does not alter the source transaction |
| Saga compensation | Cross-service business steps | Creates a compensating effect; may fail and need retries |

**“Cancel transaction”** and **“Cancel business order”** should be two distinct APIs/concepts to avoid overpromising.

## 11. Once enqueued, the HTTP request no longer owns the work

A common pattern:

```text
POST /exports
   |
   +--> persist Job(id=J1, state=QUEUED)
   +--> enqueue J1
   +--> HTTP 202 Accepted

Client disconnects

Worker:
   dequeue J1
   process 1,000,000 records
   upload artifact
   mark J1 SUCCEEDED
```

In this pattern, **the job is designed to live independently of the HTTP connection**. Therefore, the client closing the tab or aborting fetch should not automatically drop the job.

### Canceling a job requires a separate operation

An API can provide:

```text
POST   /exports               -> create job
GET    /exports/{jobId}       -> query state
POST   /exports/{jobId}/cancel -> request cancellation
```

Key points:

- `POST /cancel` is **a request to change job state**.
- The worker must observe the cancellation request and stop at a safe boundary.
- The API must distinguish **cancellation requested** from **cancellation finished**.
- If the job is already `SUCCEEDED`, it can reject cancellation or start a separate reversal workflow.
- If output artifacts or side effects were created, deletion/revocation/compensation must be defined.

### HTTP 202 does not mean “job succeeded”

`202 Accepted` generally means the job-creation request **was accepted for processing**, not that the job has finished. Because the job can fail later, the client needs a way to poll, subscribe, or receive a callback with the final state.

## 12. State machine for a cancelable job

A reference state diagram:

```text
                     +---------+
                     | QUEUED  |
                     +----+----+
                          |
                          v
                     +---------+
             +------>| RUNNING |------------------+
             |       +----+----+                  |
             |            |                       v
             |            |                 +-----------+
             |            +---------------->| SUCCEEDED |
             |            |                 +-----------+
             |            v
             |       +------------------+
             |       | CANCEL_REQUESTED |
             |       +--------+---------+
             |                |
             |                v
             |           +----------+
             |           | CANCELED |
             |           +----------+
             |
             +--- retryable FAILED (per policy)

Terminal states: SUCCEEDED / CANCELED / FAILED_FINAL
```

This diagram is illustrative; a real workflow may also need `COMMITTING`, `COMPENSATING`, `CANCEL_NOT_POSSIBLE`, or `UNKNOWN_EXTERNAL_OUTCOME`.

### Defining exact state transitions

| From state | Request | Possible outcome |
|---|---|---|
| `QUEUED` | Cancel before worker claim | CAS to `CANCELED` if guaranteed not yet executed |
| `RUNNING` | Cancel during execution | `CANCEL_REQUESTED`; worker stops at checkpoint |
| `COMMITTING` | Cancel after point of no return | Cancellation not guaranteed; may become `SUCCEEDED` |
| `SUCCEEDED` | Cancel after completion | No rollback; requires a separate reversal operation if supported |
| `FAILED_FINAL` | Cancel | Can return current terminal state |
| `CANCELED` | Cancel again | Idempotently return `CANCELED` |

**Do not transition `RUNNING` directly to `CANCELED` merely because the API received a button click**, while the worker may still be writing.

### Critical invariant

\[
\text{status}=\text{CANCELED}
\Rightarrow
\text{no worker is permitted to produce new effects for the job under the contract}
\]

If the engine cannot enforce this constraint for external side effects, the status needs a weaker meaning such as **“cancel acknowledged / best-effort”**, and must not prematurely promise “completely canceled.”

## 13. Race between a cancellation request and the commit step

Consider:

```text
Cancel handler                     Worker
--------------                     ------
Read job: RUNNING
                                   Read job: RUNNING
                                   Check cancel flag = false
Set CANCEL_REQUESTED
                                   Charge payment provider
                                   Mark SUCCEEDED
```

If the cancellation handler only sets a flag, the worker can **slip past the cancellation check** right before the flag is written.

### Do not fix this simply by polling the flag more often

Checking the flag right before charging shrinks the race window, but the race still exists:

```text
Worker: CHECK cancel=false
Cancel: SET cancel=true
Worker: CALL provider
```

To definitively answer **whether cancellation was accepted or not**, you need an **atomic decision point**:

1. The worker performs a conditional transition `RUNNING -> COMMITTING` at the authoritative source.
2. Cancellation performs a conditional transition `RUNNING -> CANCEL_REQUESTED`.
3. Only one transition wins if conflicting conditions are guarded at the same source/partition/transaction.
4. If the worker already entered `COMMITTING`, the system may reject cancellation or route to compensation per contract.
5. If cancellation wins, the worker must not execute a new commit step under the state machine.

### External providers remain a separate boundary

If the provider call was already sent before the application recorded `COMMITTING`, an atomic transition in the database does not protect against provider side effects. Order the steps as:

```text
CAS RUNNING -> COMMITTING
Invoke external provider with stable idempotency key
Record provider outcome
Mark SUCCEEDED / NEEDS_RECONCILIATION
```

If the call times out, **do not** revert state to `RUNNING` and charge again with a new ID. You must check provider status using the idempotency key/reference before deciding.

## 14. Conditional updates and compare-and-set protect the state machine

In NoSQL, a conditional update operation is often useful to arbitrate races:

```text
UPDATE job J1
SET state = CANCEL_REQUESTED
WHERE state = RUNNING
  AND version = 7
```

If the matched/updated count is 0, another participant already transitioned the state or the job is not in an eligible state. **Do not automatically treat a 0 count as “canceled”**; re-read the current state.

### MongoDB conditional update example

```javascript
const result = await db.collection("jobs").updateOne(
  {
    _id: "JOB-1001",
    tenantId: "T01",
    state: "RUNNING",
    version: 7
  },
  {
    $set: {
      state: "CANCEL_REQUESTED",
      cancellationReason: "USER_REQUEST"
    },
    $inc: { version: 1 }
  }
);

if (result.modifiedCount === 1) {
  // Only means the flag changed in the document.
  // The worker still needs to stop and confirm terminal CANCELED.
}
```

On a single document, a conditional `updateOne` can act as a suitable CAS for the state machine if schema and read/write concerns are properly designed. However, it **does not automatically form an atomic transaction with a Redis queue or an external payment provider**.

### What are the limits of version-based CAS?

If a job spans multiple shards or requires updating multiple secondary documents as a single decision, you must designate a **single authority for the job** or use an appropriate distributed transaction. A CAS on job metadata alone does not synchronize external resources.

### Tenant and cancellation authorization

Never accept a `jobId` from a client and update blindly. The filter must bind tenant/principal, job ownership, and state; one user must never be able to cancel another user's job simply by knowing the ID.

## 15. Leases and stale workers can still run after losing ownership

Job workers often use leases to prevent multiple workers from processing the same task concurrently:

```text
Worker A claims J1 with lease until 10:00:30
A pauses because of GC/network
Lease expires
Worker B claims J1
A resumes at 10:00:45
```

If both workers only check “did I previously claim the job,” both can continue simultaneously. When a user cancels during this window, the situation gets even more tangled.

### Fencing tokens / lease generations

Each valid claim produces a monotonically increasing generation:

```text
Worker A: J1 generation=10
Worker B: J1 generation=11
```

Every critical write to the authority must require:

```text
jobId = J1
AND currentGeneration = 11
AND state = RUNNING/COMMITTING (expected step)
```

Worker A presenting generation 10 must be rejected. **Fencing must be enforced where the effect is actually persisted**, not just in RAM.

### You cannot fence an arbitrary provider if the provider does not support it

If an external service lacks idempotency keys, conditional references, or outcome lookup semantics, the application cannot use a database generation number to prevent the provider from accepting an old request. You must place provider calls behind a durable decision, avoid concurrent execution, and provide reconciliation/compensation when needed.

### TTL expiration of job/lease records can destroy evidence

If the job ledger or idempotency key is deleted by TTL before all late retries or side effects settle, an old worker may believe the job never ran and produce duplicate effects. Retention must cover the **retry window, queue retention, and reconciliation period**.

## 16. Idempotency: the foundation when cancellation meets retry

A client cancels a request, then reopens the app and submits the same action. We must distinguish:

```text
Logical operation:
  PlaceOrder(orderId=ORD-1001)

Attempts:
  Request attempt #1 -> timeout
  Request attempt #2 -> retry
  Request attempt #3 -> retry
```

**One logical operation can have multiple attempts**. Every attempt should carry **the same idempotency key**.

### Key design

```json
{
  "merchantId": "M01",
  "requestId": "checkout-M01-8e34",
  "orderId": "ORD-1001",
  "amountMinorUnits": 250000
}
```

A key should be bound to **merchant/tenant and a consistent payload**, rather than being an arbitrary random token reused across different payloads.

### State ledger

```text
Idempotency key K
  -> PENDING       request first accepted
  -> COMMITTED     effect completed, result recorded
  -> FAILED_FINAL  conclusively failed
  -> UNKNOWN       external/transaction result unresolved
```

For retries:

- If K does not exist -> attempt a **conditional** insert.
- If K is `COMMITTED` -> return the recorded result.
- If K is `PENDING` -> do not run a separate duplicate copy; return pending/wait.
- If K is `UNKNOWN` -> query the source/provider using the known reference.
- If same K with a different payload -> reject per contract.

### Exactly-once business effects do not come from HTTP

HTTP retries, Kafka delivery, or driver reconnects do not guarantee “executed once” for every side effect. Achieving *business-level effectively-once* behavior requires:

- Unique request identity.
- Conditional insert/transaction at the authority.
- Idempotent provider APIs where supported.
- A durable result ledger.
- Clearly bounded retries and reconciliation.

Even if a worker processes a message twice, the **business effect** must not be duplicated. This is application-level design, not solely a transport-layer property.

## 17. What should a cancellation API return?

Example endpoint design:

```text
POST /jobs/J1/cancel
GET  /jobs/J1
```

Do not return `200 "Canceled"` when you have only updated `cancelRequested=true` and the worker is still running.

A clearer contract:

| Situation | Illustrative response | Meaning |
|---|---|---|
| Cancellation request accepted, worker not yet confirmed | `202 Accepted` | Cancellation requested, not yet complete |
| Job still QUEUED and atomically transitioned to CANCELED | `200 OK` + `CANCELED` | Canceled before running |
| Job already CANCELED, canceled again | `200 OK` + `CANCELED` | Idempotent cancel request |
| Job already SUCCEEDED | `409 Conflict` or `200` current state | No rollback promised, depends on API |
| Job does not belong to user | `404/403` per security policy | Unauthorized to access/cancel |
| Cluster cannot verify status | `503` or `UNKNOWN` | Do not falsely report confirmed cancellation |

These are **contract choices**, not a single mandatory HTTP mapping for every product.

### Sample response when cancellation is newly requested

```json
{
  "jobId": "J1",
  "state": "CANCEL_REQUESTED",
  "cancellationFinal": false,
  "statusUrl": "/jobs/J1"
}
```

### Sample response once cancellation is confirmed

```json
{
  "jobId": "J1",
  "state": "CANCELED",
  "cancellationFinal": true,
  "completedSteps": 3,
  "remainingSteps": 0
}
```

A job that already performed some steps **with durable effects** must still report those steps and the compensation policy; `state=CANCELED` must never mislead users into thinking committed steps were erased from history.

## 18. Java `CompletableFuture.cancel()` is not remote cancellation

In Java, a caller might run:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> {
        // Suppose this is blocking work or calls a remote service.
        return performRemoteWrite();
    });

// User no longer wants to wait for the result:
future.cancel(true);
```

`CompletableFuture.cancel(boolean mayInterruptIfRunning)` completes the future in a canceled state under `CompletableFuture` semantics. The `mayInterruptIfRunning` parameter **does not guarantee interruption of running work** in `CompletableFuture`'s implementation; it is not a mechanism to send a rollback to the database.

`performRemoteWrite()` may still:

- Be running on an executor thread.
- Have already sent the write to the database.
- Have received the ACK without yet propagating the result to the future.
- Complete and produce side effects even though the future is canceled.

### Canceling the wait is not canceling the action

```text
Caller:       future.cancel() -> CancellationException
Worker:       performRemoteWrite() -------> COMMITTED
Database:                                  stored v8
```

This is a clear example that **the state of a Java future is not the state of a NoSQL transaction**.

### Do not infer a server timeout from `orTimeout`

```java
future.orTimeout(500, java.util.concurrent.TimeUnit.MILLISECONDS);
```

`orTimeout` completes the future exceptionally after the timeout under Java semantics, but **does not guarantee** that the underlying work or remote request stops.

When implementing, you must verify whether timeouts/cancellation are actually propagated through the HTTP client, driver, and server.

## 19. Java `Future.cancel(true)` and thread interruption

Unlike `CompletableFuture`, a `Future` returned by `ExecutorService.submit` can attempt to **interrupt** the worker thread when `cancel(true)` is called:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService pool = Executors.newSingleThreadExecutor();

try {
    Future<?> task = pool.submit(() -> {
        while (!Thread.currentThread().isInterrupted()) {
            doOneSmallUnitOfWork();
        }
    });

    task.cancel(true); // cooperative interruption attempt
} finally {
    pool.shutdownNow();
}
```

However:

- The thread may never check the interrupt flag.
- A blocking call may handle interruption in its own way.
- A socket request already sent does not automatically roll back on the server.
- Interrupting mid-write does not alter the commit outcome.
- `shutdownNow()` is likewise **best-effort interruption**, not a guarantee that all tasks stop immediately.

### A well-behaved cooperative worker

```java
void processBatch(CancelCheck cancel) throws Exception {
    for (int i = 0; i < 1000; i++) {
        if (Thread.currentThread().isInterrupted()
                || cancel.isCancellationRequested()) {
            throw new InterruptedException("Cancellation requested");
        }

        // Execute one small unit guarded by idempotency/version.
        processOneItem(i);
    }
}

interface CancelCheck {
    boolean isCancellationRequested() throws Exception;
}
```

**Limitation:** checking before `processOneItem` does not form an atomic transaction with that step. If processing calls an external provider, you still need idempotency/fencing and durable state transitions as analyzed earlier.

## 20. Java async HTTP example: client timeout still leaves write outcome unknown

Java `HttpClient.sendAsync`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public class CheckoutClientExample {
    public static void main(String[] args) {
        String requestId = "checkout-M01-8e34";

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://example.test/api/checkout"))
            .timeout(Duration.ofSeconds(3))
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", requestId)
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"orderId\":\"ORD-1001\",\"requestId\":\""
                  + requestId + "\"}"
            ))
            .build();

        HttpClient client = HttpClient.newHttpClient();

        CompletableFuture<HttpResponse<String>> pending =
            client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofString()
            );

        // This is a timeout on the caller's wait logic.
        // It does not prove the server did not commit.
        pending.orTimeout(2, TimeUnit.SECONDS)
            .exceptionally(error -> {
                System.out.println("Outcome may be unknown: " + error);
                // A real application must look up status by requestId.
                return null;
            });
    }
}
```

**This is an example of waiting semantics**, not a production checkout program. The domain is placeholder, and it omits TLS handling, full callback lifecycle, and retries. An HTTP client library may attempt to close the network connection on cancel, yet **cannot force a NoSQL server to undo a committed write**.

### Upon reconnect

Instead of sending a new checkout:

```text
GET /api/checkout/requests/checkout-M01-8e34
```

The server returns the outcome from the ledger or authoritative transaction source. If it is not found because data is eventual or temporarily unavailable, **do not hastily treat it as definitely uncommitted**; understand the read consistency and associated retry window.

## 21. MongoDB: driver operation cancellation, maxTimeMS, and ambiguous commits

In MongoDB, distinguish:

- **Client-side timeout/disconnect**.
- **Driver/cursor/query cancellation** via supported APIs.
- **Server-side execution limits**, such as `maxTimeMS` on applicable operations.
- **Transaction abort** before commit.
- **Unknown transaction commit result** when the commit response is lost.

### Time-bounded query

```javascript
// Illustrates a find with a server-side time limit,
// if the API/server version supports the option in this case.
db.orders.find(
  { tenantId: "T01", status: "SUBMITTED" }
).maxTimeMS(2000);
```

If a query exceeds the engine-enforced duration under `maxTimeMS` semantics, the server may halt the operation with an appropriate error. However:

- Server execution limit is not an end-to-end HTTP timeout.
- Not every operation has identical support or behavior.
- Any side effects produced before halting are not automatically undone.
- A write committed prior to timeout does not become uncommitted merely because the client stopped waiting.

### Transaction commit with unknown result

Conceptual example with the Node.js driver:

```javascript
const session = client.startSession();

try {
  await session.withTransaction(async () => {
    await db.collection("orders").updateOne(
      { _id: "ORD-1001", state: "DRAFT" },
      { $set: { state: "SUBMITTED" } },
      { session }
    );

    await db.collection("requestLedger").insertOne(
      {
        _id: "checkout-M01-8e34",
        orderId: "ORD-1001",
        state: "COMMITTED"
      },
      { session }
    );
  });
} finally {
  await session.endSession();
}
```

This is a **simplified implementation sketch** showing how to update order state and request ledger in the same transaction when supported by the engine/topology. Production code needs `matchedCount` checks, duplicate-key handling, authorization, write concern, and real exception handling.

The MongoDB driver defines error labels such as `TransientTransactionError` and `UnknownTransactionCommitResult` in documented scenarios. A `withTransaction` helper may retry the callback or the commit according to driver logic. **Never place non-idempotent external charges or emails inside a transaction callback** assuming the callback executes only once.

### Abort does not erase an earlier payment call

```text
1. Call payment provider -> charged
2. MongoDB transaction -> abort
```

The payment is not rolled back by MongoDB. Proper handling requires an outbox/saga/ledger and provider idempotency.

### Reading after an unknown commit

If you maintain a ledger keyed by `requestId`, use a read path with appropriate consistency to inspect it. Reading from a lagging secondary or a search index can return “not found” even when the commit succeeded at the source. Never treat an eventual projection as definitive proof that an operation did not occur.

## 22. DynamoDB: request timeouts, conditional writes, and transaction tokens

DynamoDB provides:

- Primary-key writes.
- **Conditional writes**, such as `attribute_not_exists` or version comparisons.
- **TransactWriteItems** for items within transaction API limits.
- `ClientRequestToken` for transaction idempotency within a **documented finite window**.
- Different read consistency modes across base tables, indexes, and APIs.

### Conditional write to prevent double checkout

One pattern is creating a ledger item keyed by request:

```text
PK = "CHECKOUT#M01#checkout-M01-8e34"
```

Only one request can create this key if it does not already exist:

```json
{
  "TableName": "CheckoutLedger",
  "Item": {
    "PK": { "S": "CHECKOUT#M01#checkout-M01-8e34" },
    "orderId": { "S": "ORD-1001" },
    "state": { "S": "PENDING" }
  },
  "ConditionExpression": "attribute_not_exists(PK)"
}
```

If the ledger creation request times out, the caller **does not automatically know** whether the ledger item was created. Retrying with the same key and checking valid state is essential; a `ConditionalCheckFailed` on Put may mean the entry already exists, requiring verification of `owner/payload` before returning the prior result.

### Transaction with the ledger

If checkout must create the order and ledger together, `TransactWriteItems` can be used within API constraints. A completed transaction does not roll back simply because the client cancels HTTP afterward.

### Idempotency tokens are not permanent

Do not treat `ClientRequestToken` as lifetime deduplication. Its retention window and payload requirements must be checked in the documentation for your version; if business retries can arrive days later, you need a **durable request ledger** with matching retention.

### Absent from GSI does not mean uncommitted

A GSI may update asynchronously per the API. If a client cancels after a write and queries a GSI returning empty, do not jump to concluding the write failed. Look up the key on the source/base table using a supported consistency mode.

## 23. Cassandra/ScyllaDB: coordinator timeout does not prove write failure

In Cassandra-style replication, a coordinator receives a write and waits for replicas per consistency level `ONE`, `QUORUM`, `LOCAL_QUORUM`, or another supported level.

A write timeout can occur when:

- Some replicas have already applied the mutation.
- The coordinator did not receive enough ACKs before the deadline.
- Network links between replicas and coordinator are slow.
- The driver timed out before the coordinator responded.

```text
Client -> Coordinator: UPDATE x=v8
             |
             +--> Replica A applied v8
             +--> Replica B applied v8
             +--> Replica C delayed
             |
Client times out / cancels before response
```

From a timeout error, you cannot infer **that all replicas are still at v7**. Retrying `SET status='SUBMITTED'` with a fixed key has very different properties from retrying `counter += 1` or triggering a non-idempotent effect.

### Conditional mutations / LWT

For operations requiring uniqueness or compare-and-set, Cassandra offers lightweight transactions within supported scope:

```sql
INSERT INTO request_claims (
  tenant_id, request_id, owner_id, state
) VALUES ('T01', 'R101', 'U101', 'CLAIMED')
IF NOT EXISTS;
```

Upon return, inspect `[applied]`. If the call times out, treat it as an **unknown outcome**; do not generate a fresh request ID. An LWT on one partition does not form a transaction across Cassandra and a payment provider.

### Reading from a lagging replica

`CL=ONE` and `CL=QUORUM` have different semantics; a weak-consistency read may miss a recent write in some scenarios. When verifying canceled vs. committed status, use **a read path and consistency level compatible with the claim**, rather than scanning an arbitrary replica and declaring the request never happened.

## 24. Redis: an executed command can still lose its response

Example:

```text
Client -> Redis primary: INCR points:U1
Redis executes INCR -> value becomes 101
Network drops response
Client: TIMEOUT
```

If the client retries:

```redis
INCR points:U1
```

the value becomes 102. **Single-command atomicity of `INCR` does not turn two retried invocations into one logical operation.**

### Distinguishing operations

| Command/update style | Retrying after unknown outcome |
|---|---|
| `SET key value` with same value | May be idempotent for the key's value, though TTL/other side effects may differ |
| `INCR key` | Not idempotent without deduplication |
| `LPUSH queue item` | Can insert duplicate items |
| `DEL key` | Usually same final state without concurrent writes; does not prevent races |
| Single-slot multi-key Lua/script | Atomic execution within supported scope; lost response remains ambiguous |

### Redis replication and failover add another risk layer

A primary may execute a write and ACK it, yet a replica might not have received it when failover happens. Therefore you must review **replication, persistence, `WAIT`/related mechanisms, and failover semantics**, rather than assuming client timeout or ACK guarantees durable exactly-once execution.

### Using Redis as a cancellation flag

```redis
SET cancel:job:J1 1 EX 3600
```

A worker checking this flag can stop at a checkpoint. However:

- A flag with a TTL may expire before the worker reads it.
- Another client/worker might hit a lagging replica.
- A Redis flag does not automatically fence external side effects.
- If the job ledger lives in a source DB, Redis should only be an **optimization signal**, not the sole authority for terminal state.

A serious system needs **durable, conditional cancellation state** at the job's authoritative store, or must explicitly treat cancellation as best-effort.

## 25. Elasticsearch/OpenSearch: search cancellation and write visibility

A long search query can consume significant CPU and memory. When the client closes the connection, the query engine may offer **task cancellation** or API timeouts depending on operation type and version.

Important points:

- The client stopping receipt of search results does not mean the search task stopped immediately.
- Some APIs expose task ID/status/cancel endpoints.
- Task cancellation is typically **best-effort/cooperative**; not every operation is cancelable at every moment.
- Search/index refresh has a lifecycle separate from the client response.

### Search is read-heavy

For a pure non-mutating `_search`, canceling mainly saves CPU and bandwidth. But if the request involves `_update_by_query`, `_reindex`, bulk indexing, or index management, some modifications may already have applied **before cancellation took effect**.

Do not equate:

```text
Cancel long search -> release resources (eventually)
Cancel update-by-query -> all prior document updates rolled back
```

Those have very different semantics. For batch mutations, check documentation for **task cancellation, partial progress, retries, version conflicts, and checkpoints**.

### Search visibility vs. source commit

If the MongoDB source already committed order v8 while search has not refreshed yet, a user may still see v7 even though the client canceled the order-creation request. That is **projection lag**, not proof that the source transaction rolled back.

## 26. Queues, Kafka, and workers: stopping consumption does not undo events

Work may flow through a message broker:

```text
API -> DB outbox commit -> broker -> consumer -> external effect
```

The client cancels HTTP after the outbox commits; the broker and consumer still proceed.

### Consumer offset/ACK is not the business commit

In a messaging system:

- A message is fetched.
- The consumer processes it and writes to the database.
- The consumer commits the offset/ACK separately.
- If the consumer crashes between the DB write and the offset ACK, the message may be redelivered.

```text
Consume message M1
Write order state COMMITTED
Crash before ACK/offset commit
Broker redelivers M1
```

If the handler is not idempotent, the effect can be duplicated.

### Cancellation messages can arrive out of order relative to work messages

```text
Topic/queue A:  CREATE_JOB J1
Topic/queue B:  CANCEL_JOB J1
```

There is no free global total order across two separate topics, partitions, or consumer groups. A worker can receive cancel **before** create, or after create has finished, depending on topology and ordering guarantees.

The solution requires **authoritative job state**, `jobId/generation`, and conditional transitions, instead of relying on the arrival order of messages on independent queues.

### What does the outbox guarantee?

If the job record and outbox event are written in the same supported database transaction, you eliminate the “DB committed but message never saved durably” race. Still, the outbox relay can publish **at least once**; consumers still need deduplication/idempotency.

Canceling an API request does not delete a committed outbox event if the event represents a business change downstream needs to know about. You may need an explicit **CancelRequested event** and state machine.

## 27. Difference between canceling expensive queries and canceling data-mutating commands

A helpful design principle is to **classify the operation before choosing a cancellation policy**:

| Operation | Typical goal of request cancellation | Main pitfall |
|---|---|---|
| Point lookup/read | Stop waiting and save resources | Query may still run; stale reads |
| Full scan/aggregation | Reduce CPU/I/O of long queries | Server task may run until next checkpoint |
| Download/export | Stop data transfer | File-generation job may keep running |
| Idempotent SET/PUT | Stop UI wait / bound retries | Commit outcome may be unknown |
| Atomic increment/counter | Prevent unwanted update | Retries cause double increment |
| Reservation/seat claim | Prevent false confirmation | Cancel/commit race, uniqueness invariant |
| Multi-key transaction | Abort prior to commit | Ambiguous commit, external side effects |
| Payment/charge | Request stop or compensate | Provider side effects, refunds |
| Queue consumer task | Stop background work | Redelivery, lease expiration, fencing |
| Bulk update/reindex | Limit progress | Partial progress, checkpoints, compensation |

A blanket policy of “kill everything on HTTP disconnect” is neither feasible nor safe for business workflows. For instance, if an order is created and the outbox written, killing the worker that sends confirmation just because the browser tab closed leaves the order successful without notifying the customer.

## 28. Designing “Cancel” in the user interface

A UI can have two distinct meanings:

**A. Close dialog / stop waiting**

```text
Button label: "Close"
Effect: cancel pending fetch/render work
Business outcome: unchanged or unknown
```

**B. Business cancellation request**

```text
Button label: "Cancel order"
Effect: POST /orders/{id}/cancel with requestId
Business outcome: governed by order state machine
```

If both actions share the label **“Cancel”**, users easily misunderstand the system.

### UI pattern for unknown outcomes

```text
Status: Checking request
Reference ID: checkout-M01-8e34

We have not received the final result of your operation.
You can view the status or check back shortly.
Please do not submit a new request with a different ID
while the previous attempt is still being verified.
```

### UX should not rely on an eventual query to declare “failed”

If a read from search or cache returns “order not found” right after a timeout, the UI must not automatically initiate a new checkout without checking the authoritative source/ledger. **Replication lag or projection lag** may be masking the write.

### A “cancellation requested” state must be explicit

While the worker is still running, display `CANCEL_REQUESTED`/“Canceling”—never display “Canceled” before the server confirms the terminal state.

## 29. Designing a status endpoint by requestId

One pattern:

```text
POST /checkout
Headers:
  Idempotency-Key: checkout-M01-8e34

GET /checkout/requests/checkout-M01-8e34
```

Returning:

```json
{
  "requestId": "checkout-M01-8e34",
  "state": "COMMITTED",
  "orderId": "ORD-1001",
  "committedVersion": 8
}
```

Or:

```json
{
  "requestId": "checkout-M01-8e34",
  "state": "PENDING",
  "retryAfterSeconds": 2
}
```

### Do not infer “not committed” from “404 not found”

A request may have committed to the source data while the ledger projection has not synced yet, or the status read may hit a lagging replica. If ledger and source are not written atomically, a one-sided window exists. The API must define the **authority** and consistency mode for outcome verification.

### Fields to store in the ledger

- Tenant/principal scope.
- Logical `requestId`, operation type, payload hash.
- State and version/generation.
- Created resource IDs.
- Commit reference/transaction ID if available.
- External provider idempotency/reference.
- StartedAt, updatedAt, completedAt.
- Cancellation requestedAt/reason (if any).
- Retry count and last known error class.

Do not store payment secrets, access tokens, or unnecessary PII in the ledger or logs. A payload hash does not replace proper authorization and full request validation.

## 30. Designing durable job cancellation with transactions/CAS

A pseudocode model:

```text
CREATE_JOB(requestId):
  Atomically create job if requestId absent.
  Store jobId, state=QUEUED, version=1.
  Persist outbox/dispatch intent if supported.
  Return existing job if same requestId is retried.

REQUEST_CANCEL(jobId, user):
  Authenticate and authorize.
  If state is QUEUED:
      CAS QUEUED -> CANCELED
  Else if state is RUNNING:
      CAS RUNNING -> CANCEL_REQUESTED
  Else:
      Return current terminal/committing state.

WORKER_CLAIM(jobId):
  CAS QUEUED -> RUNNING with new generation.
  Abort if claim lost.

WORKER_LOOP(jobId, generation):
  For each safe checkpoint:
      Read durable job state.
      If CANCEL_REQUESTED:
          stop spawning new side effects
          finalize CANCELED only when safe
      Else:
          process idempotent unit with generation fencing

BEFORE_IRREVERSIBLE_STEP:
  CAS RUNNING -> COMMITTING
  if cancellation won, do not invoke external effect.
  if COMMITTING won, cancellation cannot promise stop.

FINALIZE:
  record external result and terminal state with CAS.
```

### Mandatory design points

1. **Atomic claim**: two workers must not both believe they hold an exclusive claim when the workflow requires a single worker.
2. **Fencing**: an expired lease must strip the old writer's ability to write at the source.
3. **Durable cancel**: the cancellation flag must persist long enough and not vanish with the HTTP request.
4. **Checkpoints**: stop between safely cancelable units of work, not arbitrarily in the middle of an atomic transaction.
5. **External side effects**: use provider idempotency or a recovery protocol.
6. **Terminal result**: `CANCELED` is only emitted when the guarantee “no new effects remain” actually holds within the defined scope.
7. **Retries**: check status/ledger and preserve the same logical operation identity.

### If the worker receives cancel after starting an external call

No CAS in the job table can make a request already in flight to a provider disappear. The system must:

- Wait to verify the provider outcome.
- If already committed, potentially trigger compensation.
- If unresolved, mark `NEEDS_RECONCILIATION`.
- Never fire another non-idempotent call with a new ID.

## 31. A Java 17 example of job state and cancellation authorization

The following code is an **interface-level example**, illustrating the boundary between a cancel request and a worker. It does not implement a real NoSQL database; `compareAndSet` and `claim` must be provided atomically by the backing store within the required scope.

```java
import java.util.Optional;

enum JobState {
    QUEUED, RUNNING, CANCEL_REQUESTED, COMMITTING,
    SUCCEEDED, CANCELED, FAILED_FINAL, NEEDS_RECONCILIATION
}

record Job(
    String id,
    String tenantId,
    JobState state,
    long version,
    long generation
) {}

interface JobRepository {
    Optional<Job> loadAuthorized(String tenantId, String jobId)
        throws Exception;

    // Update must be atomic and verify version+state.
    boolean compareAndSet(
        String tenantId,
        String jobId,
        long expectedVersion,
        JobState expectedState,
        JobState newState
    ) throws Exception;
}

record CancelResponse(
    JobState state,
    boolean finalCancellation
) {}

final class JobCancellationService {
    private final JobRepository jobs;

    JobCancellationService(JobRepository jobs) {
        this.jobs = jobs;
    }

    CancelResponse requestCancel(String tenantId, String jobId)
            throws Exception {
        for (int attempt = 0; attempt < 5; attempt++) {
            Job current = jobs.loadAuthorized(tenantId, jobId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Job not found"));

            switch (current.state()) {
                case CANCELED:
                    return new CancelResponse(JobState.CANCELED, true);
                case QUEUED:
                    if (jobs.compareAndSet(
                            tenantId, jobId, current.version(),
                            JobState.QUEUED, JobState.CANCELED)) {
                        return new CancelResponse(JobState.CANCELED, true);
                    }
                    break;
                case RUNNING:
                    if (jobs.compareAndSet(
                            tenantId, jobId, current.version(),
                            JobState.RUNNING,
                            JobState.CANCEL_REQUESTED)) {
                        return new CancelResponse(
                            JobState.CANCEL_REQUESTED, false);
                    }
                    break;
                case CANCEL_REQUESTED:
                    return new CancelResponse(
                        JobState.CANCEL_REQUESTED, false);
                default:
                    return new CancelResponse(current.state(), false);
            }
        }

        throw new IllegalStateException(
            "Concurrent transitions; retry using same cancel intent"
        );
    }
}
```

### Key takeaways

- `QUEUED -> CANCELED` is only safe if the worker's claim is also a CAS competing against the same state and version.
- `RUNNING -> CANCEL_REQUESTED` **is not terminal yet**.
- `COMMITTING`, `SUCCEEDED`, and `NEEDS_RECONCILIATION` are not overwritten with `CANCELED`.
- `tenantId` must come from an authenticated identity; naming a repository `Authorized` does not replace real authorization checks.
- The store must increment `version` correctly and enforce state transition rules.
- If a worker claimed via another source or makes external provider calls, add fencing/idempotency and the workflow from the previous section.

This illustrates how to structure conditional updates in MongoDB, DynamoDB, or LWT in an appropriate datastore—not proof that standalone Java code can halt a distributed worker.

## 32. Background work finishes even though the client canceled the response

A common asynchronous-system scenario:

```text
T0 POST /reports requestId=R1
T1 Server persists job J1, returns 202 (response in-flight)
T2 Client aborts fetch, does not receive 202
T3 Worker creates report J1
T4 Worker marks SUCCEEDED
T5 User retries POST /reports with new ID R2
T6 System creates another report J2
```

If generating the report is expensive, the user accidentally creates two jobs.

### A better approach

Issue or persist a **stable logical `requestId` before sending**, backed by a unique constraint on `requestId` per tenant on the server:

```text
POST /reports Idempotency-Key=R1
-> creates J1 or returns existing J1

Retry POST /reports Idempotency-Key=R1
-> returns same J1
```

If the user genuinely wants **a brand-new report with the same inputs**, the application needs a new `requestId` and a new intent. Idempotency does not forbid repeated identical actions; it **distinguishes a retry of the same intent from a new intent**.

## 33. Canceling a batch: stop unfinished work, report completed work

Example of a job updating 1 million documents:

```text
Batch 1:  0..9,999       COMMITTED
Batch 2:  10,000..19,999 COMMITTED
Batch 3:  20,000..29,999 RUNNING
User requests CANCEL
Batch 4+: not started
```

If the engine/process supports cancellation between batches, the job may stop after batch 3 and leave **20,000 or 30,000 modified records**.

### Never return “0 records modified”

An accurate response must clarify:

- Which batches committed.
- Whether the in-flight batch has a verified outcome.
- Whether the job can be resumed.
- Whether it can be compensated/rebuilt.
- Whether reconciliation is needed to find partial changes.

An API can return:

```json
{
  "jobId": "BULK-01",
  "state": "CANCELED",
  "processed": 30000,
  "remaining": 970000,
  "committedChangesRetained": true
}
```

This is **one possible design semantics**, not a claim that every database canceling a bulk operation reports exact counts. If processed counts are estimates, label them clearly as such.

### Batch checkpoints and idempotency

Each batch should have a stable key/checkpoint. When resuming a job, do not replay committed batches if the operation is non-idempotent. For deltas/counters, use a per-batch ledger or per-item operation IDs.

## 34. Freshness when checking outcomes: do not ask the wrong replica

A client times out after a write, and the backend checks status:

```text
Primary: ORDER v8 COMMITTED
Replica R2: ORDER v7 (lag)
Search index: ORDER v7 (projection lag)
Redis cache: ORDER v7 (stale)
```

If the status endpoint reads from R2/search/cache and returns:

```text
404 / NOT_FOUND / NOT_SUBMITTED
```

then the client may retry incorrectly.

### Status reads must use a clear authority

For critical transactions:

- Read the committed ledger/source with appropriate consistency semantics.
- Look up by `requestId`/`orderId` and verified version.
- If the required read consistency cannot be achieved due to lost quorum, return **UNKNOWN/UNAVAILABLE** instead of “definitely absent.”
- Never treat an eventual projection as final negative proof.

### Read-your-writes and cancellation

When reconnecting, the client can supply a `minVersion` or session token to avoid reading a state older than its own committed request. Tokens do not replace access control; always authenticate the user/tenant.

### Not every operation needs strong reads

A report preview might tolerate eventual reads paired with sync-status banners. Payments, reservations, and idempotency reconciliation, however, require **strong enough guarantees** to prevent incorrect side effects.

## 35. Distinguishing cancellation from circuit breakers and load shedding

An overloaded service may:

- Time out requests.
- Reject immediately with `503/429`.
- Stop issuing downstream requests.
- Cancel long queries to save resources.
- Trip a circuit breaker.

These are **resource-protection mechanisms**, which do not by themselves determine the outcome of a write that already reached the database.

### Retry storms after timeouts

```text
DB p99 rises
-> API timeouts
-> clients retry
-> DB receives even more load
-> p99 rises further
```

To prevent this:

- Consistent deadline budgets.
- Exponential backoff with jitter.
- Retry budgets / circuit breakers.
- Idempotency keys.
- Never retry non-idempotent mutations unguarded.
- Provide a way to query unknown outcomes.
- Throttle or shed load before calling downstream when requests have not been accepted yet.

**Canceling thousands of client futures does not automatically reduce DB load** if the server keeps running every request. You need instrumentation to confirm whether cancellation signals actually reach the resource-consuming layers.

## 36. Choosing cancellation handling by business domain

| Business domain | Appropriate policy | Critical invariant to protect |
|---|---|---|
| Autocomplete/search | Stop waiting, best-effort query cancel | Resource release; do not block new requests |
| Large export | Separate job, cancel at checkpoints | Partial files and cleanup |
| Bulk reindex | Task cancellation with progress | Partial documents, resume/rebuild |
| Account creation | Idempotent request, unique guard | Do not create two users |
| Reservations | Reservation state machine, conditional write | Do not grant two owners the same seat |
| Payments | Request ledger + provider idempotency | No double charges |
| Funds transfer | Atomic transaction/ledger + idempotency | No double debit or lost credit |
| Email delivery | Outbox/consumer deduplication | Avoid duplicate emails if policy requires |
| Data deletion | Durable delete intent + audit | Prevent resurrection from late replay |
| Permission revocation | Authoritative permission state | Do not keep allowing reads after revocation |
| AI/compute tasks | Cooperative cancellation and quotas | Save CPU, retain properly persisted results |

“Best-effort cancel” can work well for **search**, whereas **financial mutations** require an authoritative source for final state.

## 37. Runbook when users report “I canceled but the system still executed it”

### Step 1 — Gather the logical request identity

Identify the `requestId`, user/tenant, timestamp when the user clicked Cancel, and called endpoint. Do not begin an investigation using only an IP address or a single proxy log line.

### Step 2 — Reconstruct the multi-layer timeline

```text
Client send / abort
Proxy receive / disconnect
API handler start / end
Database command invoke / response
Transaction commit/abort
Outbox event persist / publish
Worker claim / complete
External provider invoke / status
```

### Step 3 — Identify what the user actually canceled

Did they merely close a dialog, abort an HTTP request, or invoke a **business cancel endpoint**? Did the UI mislead them?

### Step 4 — Classify the state of every side effect

- Did the source database commit?
- Is there a transaction ID/commit reference?
- Did the queue accept the event?
- Is the worker still running or terminal?
- Did the provider charge or send an email?
- Was there a retry with a different `requestId`?

### Step 5 — Choose the right verification source

Do not treat eventual search/cache reads as proof of “no write.” Query the ledger/source/provider status with appropriate permissions and consistency.

### Step 6 — Prevent further effects if still safe

If the job has not passed the point of no return, send an explicit cancel or set a durable flag so the worker picks it up at a checkpoint. If already committed, route to a policy-driven compensation workflow.

### Step 7 — Repair business outcomes

If a double charge or duplicate reservation happened, execute audited reconciliation/refund/release. Never simply delete a document to “hide” the bug.

### Step 8 — Fix the API and UX model

Separate request cancellation from job/order cancellation, add `requestId`/status endpoints, idempotency, deadline propagation, logging, and matching tests.

## 38. Metrics to monitor

A dashboard may include:

| Group | Suggested metric | Question answered |
|---|---|---|
| Client/transport | `client_aborted_requests_total` | How many requests did users stop waiting for? |
| Proxy | `upstream_disconnect_total` | What disconnects did the proxy observe? |
| API | `handler_running_after_disconnect` | How long do handlers keep running after client disconnect? |
| Downstream | `downstream_cancel_sent_total` | Are cancels being sent to DB/RPC? |
| Downstream | `downstream_cancel_confirmed_total` | Are cancels acknowledged by the API? |
| Database | `db_unknown_outcome_total` | How many write outcomes are ambiguous? |
| Transaction | `transaction_commit_timeout_total` | Are commit responses lost/timing out? |
| Job | `job_cancel_requested_total` | How many cancellation requests were accepted? |
| Job | `job_canceled_terminal_total` | How many jobs truly terminated as canceled? |
| Job | `job_committed_after_cancel_request_total` | Which jobs passed the point of no return? |
| Worker | `stale_worker_fence_rejected_total` | Are stale workers properly blocked? |
| Queue | `redelivered_message_total` | Are jobs re-running due to offset/ACK timeouts? |
| Idempotency | `duplicate_request_deduplicated_total` | How effectively is the ledger blocking duplicates? |
| Provider | `external_unknown_result_total` | How many provider calls require reconciliation? |
| Recovery | `compensation_pending_age_seconds` | How long are compensations waiting? |

**The names above are instrumentation suggestions**, not built-in metrics for every NoSQL engine. Define units, sampling, sources, and accountability clearly.

### Useful ratios

\[
\text{Cancel Completion Rate}
=
\frac{\text{jobs where cancel was requested and ended in CANCELED}}
{\text{total jobs with valid cancel requests}}
\]

This ratio needs a clear time window and explicit handling of **pending jobs**; do not drop unfinished requests without annotation.

\[
\text{Unknown Outcome Rate}
=
\frac{\text{mutation attempts with unknown outcome}}
{\text{total mutation attempts}}
\]

A service with a high unknown rate tends to trigger user retries, increasing cost and duplicate risk. Yet a low rate **does not prove** every business effect is exactly-once; ledger/audits are still required.

### Keep PII out of metric labels

Never use emails, card numbers, or raw high-cardinality `orderId`s as Prometheus labels. Use service, operation, error class, route, region, and job type; keep detailed trace IDs in access-controlled logs.

## 39. Fault injection testing: what must be simulated?

Test in **lab/staging with synthetic data** and proper authorization—never intentionally drop connections in production.

### Failure timing matrix

| Injected fault | Possible state | What to verify |
|---|---|---|
| Client abort before send | Server unaware of request | No effect created if request truly never left |
| Drop request on network | Client timeout | Do not assume request never arrived |
| Abort after server receives | Handler may continue | Cancellation propagation and resource cleanup |
| Drop response after DB commit | Client sees unknown | Same-ID retry does not duplicate |
| Kill API process after enqueue | Worker keeps running | Durable job and status lookup |
| Kill worker before DB write | Job retried | Lease/fencing and checkpoint |
| Kill worker after DB write before queue ACK | Message redelivery | Consumer idempotency |
| Cancel during COMMITTING | May already be too late | Response contract and compensation |
| Cancel after external charge | Provider committed | No double charge, refund workflow |
| Primary failover during ACK | Write may be ambiguous | Read/ledger reconciliation |
| Replica lag during status read | Client thinks no result exists | Read source with proper concern |
| Lease expires then old worker revives | Two workers race on job | Generation/fencing |
| Ledger TTL too short | Dedup entry vanishes | Old side effect not replayed |

### How to run tests

1. Generate a unique `requestId` and deterministic payload.
2. Enable recorders for invocations/completions at client, API, database, and worker.
3. Intentionally drop **the response after server commit** using simulated fault injection.
4. Verify the client observes timeout/canceled.
5. Retry with the same `requestId`, and verify source/ledger shows only **one logical effect**.
6. Retry with a different `requestId`, and verify it is treated as a new intent or blocked by invariants.
7. Test cancellation before, during, and after the `COMMITTING` point.
8. Verify final state using authoritative reads, not just the UI.
9. Measure whether server resources are actually freed when canceling read-only queries.
10. Document engine, version, topology scope, and assumptions.

### Distinguishing behavioral testing from system-wide proof

Seeing zero duplicates across 100 runs does not prove the system can **never** duplicate. Fault injection should target dangerous race windows alongside unique constraints/CAS and contract-compliant handling of commit ambiguity.

## 40. What should the history recorder capture?

A client request record:

```json
{
  "runId": "cancel-test-001",
  "requestId": "checkout-M01-8e34",
  "attemptId": "attempt-2",
  "clientId": "C01",
  "operation": "CHECKOUT",
  "invokedAt": "2026-11-14T10:00:00.100Z",
  "clientAbortAt": "2026-11-14T10:00:01.000Z",
  "clientObservedResult": "CANCELED_WAIT",
  "serverReceivedAt": "2026-11-14T10:00:00.200Z",
  "dbCommitReference": "txn-101",
  "businessState": "COMMITTED",
  "workerState": "QUEUED"
}
```

This record is **illustrative**; many fields may need collection across multiple systems and offline correlation. Never fabricate a `dbCommitReference` if the database does not provide one.

### Distinguish the timestamps

- `clientAbortAt` is the client action.
- `serverReceivedAt` is when the server saw the request.
- `dbCommitAt` (if available) is when the change committed under storage semantics.
- `workerCompletedAt` is when background processing finished.

Do not compare wall-clock timestamps across hosts as a strict global order if clocks are unsynchronized. Record **causal handoffs**, monotonic durations within a process, and operation IDs to construct a trustworthy history.

### Log failures too

If you only log successful responses, the case of **commit succeeded but response lost** becomes invisible. Log:

- Request created/sent/canceled.
- DB command started/result/timeout.
- Commit status known/unknown.
- Outbox enqueue/worker claim/result.
- Retries with the same ID or different IDs.
- External provider reference and state.
- Cancellation flag/ACK/terminal state.

## 41. Common misconceptions

| Misconception | Why is it wrong? | Correct understanding |
|---|---|---|
| “Clicking Cancel stops the server right away” | UI only cancels client wait | Server cancellation needs signals and cooperation |
| “AbortController rolls back the database” | AbortController handles fetch | Business rollback is a separate API |
| “HTTP disconnect aborts the transaction” | Database has an independent lifecycle | Verify commit/abort explicitly |
| “Timeout means the write failed” | Response can be lost after commit | Unknown outcome + ledger |
| “Future.cancel(true) definitely interrupts remote writes” | CompletableFuture does not guarantee stopping supplier | Separate future state from remote side effects |
| “orTimeout stops the server request” | Only expires the future under Java semantics | Propagate deadlines and measure downstream |
| “Thread interrupt undoes DB writes” | Interrupt is best-effort | Does not roll back commits |
| “Sending server cancel stops queries instantaneously” | Engines have checkpoints and limits | Read API and operation-type docs |
| “Transaction cancel equals refund” | Refund is a new transaction | Compensation/ledger |
| “202 Accepted means the job finished” | Only accepted for processing | Poll terminal state |
| “cancelRequested=true means CANCELED” | Worker may not have stopped yet | Wait for terminal confirmation |
| “Checking cancel flag before call eliminates races” | Cancel can arrive right after the check | Use CAS `COMMITTING` boundary |
| “Expired lease means the old worker is dead” | Old worker may wake back up | Generation/fencing |
| “Redis cancel flag is durable authority” | TTL/replication/failover risks | Store authoritative durable state |
| “Retrying POST with a new ID is a valid retry” | A new ID can create a new effect | Stable idempotency key |
| “Atomic INCR cannot double increment” | Two attempts are two INCRs | Deduplicate the logical operation |
| “Absent from GSI/search means DB did not commit” | Projections can lag | Read authoritative source |
| “Queue ACK means exactly-once business effect” | Crash between DB write and ACK causes redelivery | Idempotent consumers |
| “Kafka exactly-once automatically covers payment providers” | Providers lie outside the boundary | Provider idempotency/reconciliation |
| “Canceling bulk update rolls back all modified records” | Partial progress may persist | Checkpoints/compensation |
| “One driver timeout behaves the same across all NoSQL DBs” | API and server semantics differ | Check exact driver/engine/version docs |
| “Just raising timeouts eliminates duplicates” | Unknown ACKs can still occur | Idempotency and status checks |
| “Once the system recovers, reconciliation isn't needed” | Jobs/providers can still be left pending | Recovery and reconciliation |

## 42. Practice exercises

### Exercise 1 — Two worlds indistinguishable to the client

A client times out after `POST /orders`. Draw both timelines: request never reached the server vs. request committed and ACK was lost. Why can the client not determine the outcome from the timeout alone?

### Exercise 2 — Canceling a Java future

A `CompletableFuture` runs `supplyAsync(() -> chargeCard())`. The caller invokes `cancel(true)`. List at least three reasons the card can still be charged. What safeguards are needed at the provider and application?

### Exercise 3 — HTTP and worker

An API handles `POST /exports`, writes a job, enqueues it, and the client closes the tab. The worker keeps running. Is this a bug or proper design? If the user actually wants to cancel the export, what API and state machine do you need?

### Exercise 4 — Returning an honest status

A client sends `POST /jobs/J1/cancel` while the job is `RUNNING`. The handler sets `cancelRequested=true`. Should it return “Canceled” immediately or “Cancellation requested”? Why?

### Exercise 5 — Cancel–commit race

A worker checks the flag (`false`) and then calls the payment provider. The cancellation handler sets the flag (`true`) at that exact moment. Design CAS transitions `RUNNING->COMMITTING` and `RUNNING->CANCEL_REQUESTED`. What happens to the losing request?

### Exercise 6 — Unknown provider outcome

The provider charged the card, the response was lost, and the worker timed out. If the client requests cancellation, should the system immediately issue a refund? How should it verify the provider reference and use `UNKNOWN/NEEDS_RECONCILIATION` states?

### Exercise 7 — MongoDB transaction

A MongoDB transaction updates an order and a request ledger in the same session. The commit response is lost. The client generates a new order ID and retries. What is the risk? How should the idempotency ledger and driver transaction error labels be used?

### Exercise 8 — DynamoDB ledger

Design a guard item keyed by `(tenantId,requestId)` with `ConditionExpression attribute_not_exists(PK)`. If Put times out and is retried, why is hitting `ConditionalCheckFailed` insufficient to immediately return success without comparing payload and state?

### Exercise 9 — Cassandra timeout

A coordinator sends a write to three replicas; two apply the mutation, one lags, and the client times out. Can you conclude that no replica received it? Why is retrying a counter increment different from retrying a set of the same value?

### Exercise 10 — Redis INCR

`INCR points:U1` executes, but the response is lost. The client retries and points are added twice. Propose a ledger or atomic conditional operation with sufficient scope so each logical request credits points only once.

### Exercise 11 — Worker lease

Worker A claims J1 at generation 10 and pauses. The lease expires, and B claims generation 11. A wakes up and attempts to commit. Explain where the fencing token must be enforced and why an in-memory check is insufficient.

### Exercise 12 — Queue redelivery

A consumer writes a document successfully and crashes before committing its offset. The broker redelivers the same message. Design deduplication by `eventId` using transaction/outbox or an appropriate conditional update.

### Exercise 13 — Bulk operation

A batch job has already committed 30,000 of 100,000 records when the user cancels. Design an honest terminal response, checkpoints, resume behavior, and compensation if needed. Is it valid to report “everything rolled back”?

### Exercise 14 — Reading status from a lagging replica

Primary has order v8 `COMMITTED`, replica has v7, and search does not have the order yet. Client times out, queries search, and sees empty. What bad actions could follow? Which authority should the status endpoint query?

### Exercise 15 — Timeout budget

Gateway timeout is 3s; service calls DB with 4s timeout and then payment provider with 5s timeout. Why can total latency and load exceed expectations? Design remaining-deadline propagation while preserving idempotency.

### Exercise 16 — API design

Design endpoints for job creation, status lookup, and cancellation requests. Specify responses for `QUEUED`, `RUNNING`, `COMMITTING`, `SUCCEEDED`, `CANCELED`, and unauthorized users.

### Exercise 17 — Lab testing

Create a fault-injection test that drops the response **immediately after DB commit**, then retries with the same `requestId`. List the log fields to collect and the criteria to prove “no duplicate business effect.”

### Exercise 18 — SLO and monitoring

Design a dashboard distinguishing **client-aborted**, **server-canceled**, **job-canceled-terminal**, **unknown commit**, **retry dedup**, and **external compensation**. Why is an HTTP 499 metric alone insufficient?

### Exercise 19 — Canceling background work across deploys

A new application version rolls out while old-version workers still hold leases and process jobs. Design generation/fencing, schema version checks, and worker draining so writes do not conflict.

### Exercise 20 — Business policy decisions

Compare an autocomplete search request, a seat reservation request, and a payment request. When the user clicks “Cancel,” which should stop best-effort, which requires a status/commit barrier, and which requires compensation? Explain using business invariants.

## 43. Pre-implementation design checklist

1. **What does “Cancel” mean here?** Stop waiting in UI, cancel RPC, stop query, cancel job, or business cancellation?
2. **Did the request reach the server?** If unclear, handle it as an ambiguous outcome.
3. **Is there an irreversible commit point?** Model it explicitly in the state machine.
4. **Are deadlines propagated down the stack?** Know what each timeout can and cannot stop.
5. **Where is transaction abort supported?** Do not assume external provider rollback.
6. **Is the idempotency key stable across retries?** Are payload and tenant verified?
7. **Is the request ledger durable?** Is retention long enough for late retries and replays?
8. **Is there an authoritative status lookup endpoint?** Do not rely on stale GSIs or search indexes.
9. **How is cancel persisted and terminally confirmed?** Separate `CANCEL_REQUESTED` from `CANCELED`.
10. **At which checkpoints do workers check for cancellation?** Which steps are safe to stop before?
11. **Is CAS/fencing enforced when a worker lease expires?** Stale workers must not keep writing.
12. **Do external calls have idempotency/references and reconciliation?**
13. **Can queue redelivery or outbox replay duplicate side effects?**
14. **Do bulk jobs persist partial progress/checkpoints?**
15. **Does the UI distinguish “stop waiting” from “cancel order”?**
16. **Does the client use bounded retries with backoff?** Prevent retry storms.
17. **Do logs capture `requestId`, `attemptId`, `operationId`, and commit status?**
18. **Are dangerous fault-injection points tested?** Especially post-commit, pre-ACK drops.
19. **Do SLOs measure confirmed cancellations completed?** Not merely client aborts.
20. **Are there post-incident compensation and reconciliation runbooks?**

## 44. Summary

In NoSQL and distributed systems, a request spans many independent lifecycles: **client, transport, application handler, database operation, transaction, queue, worker, and external provider**. One layer canceling does not force the other layers to cancel successfully.

Key principles to remember:

1. **Client-side cancel does not equal server-side stop.** Canceling a `fetch` or `Future` may only terminate waiting for the result.
2. **Timeout does not mean the write did not commit.** Responses can be lost after the database succeeds; handle unknown outcomes explicitly.
3. **Server cancellation is best-effort before a safe stopping point.** Some queries can stop, but committed writes/transactions do not roll back on their own.
4. **Transaction abort, business cancellation, and compensation are distinct.** A refund is a new transaction, not an erasure of the charge history.
5. **Background jobs live independently of HTTP.** True cancellation requires dedicated APIs, durable state machines, checkpoints, and terminal confirmation.
6. **Races between cancel and commit need an atomic arbiter.** Use conditional transitions/CAS, generation/fencing, and the proper authority.
7. **Idempotency protects retries.** One logical operation can have multiple attempts; preserve the same `requestId`, ledger, and provider reference.
8. **Query status from a sufficiently strong source.** Search, caches, and lagging secondary replicas can mislead clients into thinking a write never happened.
9. **Monitor beyond client cancel counts.** Track how long servers keep running, how many jobs truly halted, how many commits were ambiguous, and how many effects required compensation.
10. **Test at the right failure points.** Especially simulate lost ACKs after commit, worker crashes before queue ACKs, lease expiration, and cancellations arriving after irreversible steps.

The golden rule:

> **“I am no longer waiting for a result” does not mean “the server stopped working”; “the server accepted a cancel request” does not mean “the work never committed.”** Define cancellation at every boundary, retain outcome evidence via `requestId`, and only promise “canceled” when the business state is genuinely confirmed.
