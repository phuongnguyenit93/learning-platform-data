# Distinguishing Receipt Acknowledgment from Business Processing Completion

An API may return **HTTP 202 Accepted** right after accepting a report export request while data aggregation continues for several minutes. A payment webhook endpoint may also return **HTTP 200 OK** to tell the provider the notification arrived even before the internal system updates the order status. If callers interpret those responses as "business processing completed," users can see incorrect outcomes, transactions can be processed twice, or errors occurring after the response can go unnoticed.

The crux is: **acknowledging receipt of a message does not necessarily mean completing the business effect requested by that message**. Within the chapter **Long-Running Tasks, Asynchronous Processing, and Webhooks** of module **INTEGRATION_API_FUNDAMENTALS**, this lesson brings HTTP responses, task statuses, queues, webhooks, errors, and retries into a unified communication contract between systems.

After this lesson, learners should accurately distinguish **received**, **durably accepted**, **processing started**, **completed**, **failed**, and **compensated**; design how clients check status; and decide when to return acknowledgment responses without creating false expectations.

## 1. One Request Has Multiple Distinct Confirmation Milestones

Consider generating a revenue report:

~~~http
POST /v1/reports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: report-org-sun-20261127-001
Content-Type: application/json

{
  "type": "revenue",
  "from": "2026-11-01",
  "to": "2026-11-27"
}
~~~

When the server receives this request, at least six milestones can be distinguished:

| Milestone | What Happened | What Must Not Be Inferred Yet |
| --- | --- | --- |
| **1. HTTP request reached gateway** | Gateway received bytes from client | Application authenticated, accepted, or persisted request |
| **2. Request authenticated / input validated** | Syntax, identity, and initial checks passed | Work durably saved or executed |
| **3. Work durably accepted** | Operation/intent persisted where recovery exists per contract | Worker started or report already exists |
| **4. Processing** | Worker started computing or calling dependencies | Final business outcome guaranteed to succeed |
| **5. Final outcome reached** | Work reached `succeeded`, `failed`, `cancelled`, or defined outcome | All secondary read stores immediately reflect data unless promised |
| **6. Client received and recorded outcome** | Caller observed final state and acted on it | End users have viewed, downloaded, or confirmed the result |

Not every system exposes all six milestones externally. Yet **providers must know which boundary is truly guaranteed upon returning a response**, and **callers must know what an acknowledgment allows them to conclude**.

### 1.1. Four Concepts to Keep Separate

**Received** can mean merely that a communication layer saw the message. If held only in process memory, a crash loses the message.

**Accepted** means a system decided to take responsibility for processing the request per contract. For long-running tasks requiring reliability, ensure a **durable operation record or message** exists before acknowledging. However, HTTP 202 itself **does not mandate** storage on any specific engine; that architectural promise belongs to the provider's contract.

**Processing** means the work is executing or scheduled for execution; no final result exists yet.

**Completed** is a business concept requiring exact criteria: is the report ready to download, is payment confirmed, or has the entire workflow across inventory and shipping reached its target state?

> A message can be accepted successfully while **the downstream business action still fails**. That is not a contradiction; those are two outcomes at two separate boundaries.

### 1.2. Timeline Example

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Operation Store
    participant W as Worker
    C->>A: POST /reports
    A->>A: Authenticate, check permissions and payload
    A->>D: Save operation op_901 (queued)
    D-->>A: Durable write succeeded
    A-->>C: 202 Accepted, Location /operations/op_901
    W->>D: Claim operation and write running
    W->>W: Aggregate data
    W->>D: Write succeeded + result URI
    C->>A: GET /operations/op_901
    A->>D: Read status
    D-->>A: succeeded
    A-->>C: 200 OK, status succeeded
~~~

**The `202` milestone sits before worker completion.** The `202` response here confirms acceptance for processing; the subsequent operation `GET` proves the recorded business state is **`succeeded`**. If the worker fails, the operation reflects **`failed`** or another appropriate state rather than attempting to alter an HTTP response sent minutes earlier.

## 2. Interpreting HTTP Statuses Accurately in Asynchronous Flows

An HTTP status describes **the processing result of the current HTTP request under the endpoint's contract**, not a blanket statement about the entire external workflow.

| Status | Typical Meaning | Must Not Infer |
| --- | --- | --- |
| **200 OK** | Current request succeeded per endpoint semantics | All previously initiated tasks finished |
| **201 Created** | A resource was created; may provide `Location` | Work associated with the created resource finished |
| **202 Accepted** | Request accepted for processing; processing **incomplete** or unstarted | Business action will definitely succeed or always complete |
| **204 No Content** | Current request succeeded with no response body | All asynchronous side effects finished |
| **4xx** | Request rejected or unexecutable per client/policy conditions at processing time | External systems definitely never saw the request |
| **5xx** | Server/gateway failed to complete request per response semantics | Side effects rolled back, or work never started |

Per HTTP semantics, **`202` is a noncommittal response**: processing was accepted but has not finished and may still be rejected or fail later. HTTP has no automatic mechanism to "re-send a terminal status code" replacing an earlier `202`. Hence APIs typically provide **status-tracking resources** and/or **completion notifications**.

### 2.1. `201` Creating an Operation Does Not Mean the Report Is Done

An API can return **`201 Created`** when creating an **operation resource** successfully while the operation sits in `queued`. Inspect **which resource** was created:

- **`201 Created`** for the finished report itself: the report resource exists and is usable per contract.
- **`201 Created`** for an operation/tracking resource: only the operation resource exists; the report may not exist yet.
- **`202 Accepted`** for a report-creation request: the request was accepted for asynchronous processing.

Whichever code you pick must stay consistent with actual API semantics. Never return **`201`** documented as "report succeeded" when only a job exists in a queue.

### 2.2. What Do `200` and `204` Mean When Receiving a Webhook?

Many webhook providers require receiving endpoints to return a **`2xx`** to acknowledge delivery per provider policy. That **does not automatically mean all consumer business logic finished**.

If a webhook endpoint returns **`204 No Content`** after verifying the signature and saving the event to a durable inbox, `204` means: "The message was received/recorded per this endpoint's commitment; the provider need not resend this delivery." Updating **orders, ledgers, and notifications** can run afterward.

Conversely, if the endpoint only parses JSON and returns `204` **before persisting anything durably**, a process crash loses the event while the provider stops retrying. Both return `204`, yet operational reliability differs starkly; **webhook intake contracts must specify the exact persistence and acknowledgment boundary**.

### 2.3. HTTP Status and Business Status Are Two Axes

Example GET of a failed operation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_901",
  "status": "failed",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Report data source is unavailable."
  }
}
~~~

**HTTP `200`** here means **looking up the operation status** succeeded. The **`status: failed`** field states the report-generation business task **failed**. Never let callers check only `response.ok` and display "Report created successfully."

## 3. Designing a Trackable HTTP 202 Contract

A solid `202` contract helps clients answer: **what intent did I just send, what is its identifier, where is it now, and when should I check back?**

### 3.1. Task Acceptance Response

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Retry-After: 5
Content-Type: application/json

{
  "operation_id": "op_901",
  "status": "queued",
  "submitted_at": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v1/operations/op_901"
  }
}
~~~

This is an **illustrative contract**, not a response standardized by HTTP for all `202`s. **`Location`** points to the operation resource; **`Retry-After: 5`** recommends waiting roughly five seconds before retrying or checking per API rules, if the provider chooses to use it. Using `Retry-After` on `202` as a polling hint is a **contract convention that must be documented explicitly**—never assume every `202` API shares that meaning.

Properties to publish:

| Property | Meaning | Notes |
| --- | --- | --- |
| **`operation_id`** | Stable task identifier | Must block other clients/tenants from reading unauthorized data via ID |
| **`status`** | Current recorded status | Value list and state transitions are contracted |
| **`submitted_at`** | Acceptance/recording timestamp per convention | Clarify whether this is durable-write time or gateway arrival |
| **`Location` or `links.self`** | Tracking address | Must define access control, retention, and semantics |
| **`Retry-After` / `next_check`** | Polling throttle signal | Not a promise that the task finishes in that exact interval |
| **`expires_at`** (if any) | How long the operation stays queryable | Distinct from result retention and execution deadline |
| **`Idempotency-Key`** | Links retries of the same intent | Scope, TTL, and duplicate handling must be published |

### 3.2. A Status-Lookup Endpoint

~~~http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

While incomplete:

~~~json
{
  "operation_id": "op_901",
  "kind": "report.generate",
  "status": "running",
  "progress": {
    "phase": "aggregate",
    "percent": 40
  },
  "submitted_at": "2026-11-27T08:00:00Z",
  "updated_at": "2026-11-27T08:01:15Z"
}
~~~

**`percent`** should appear only when reliably defined and measurable. A task might sit at 40% for a long time or jump straight to 100%; progress rarely grows linearly with wall-clock time. When unestimable, return **`phase`/`status`** instead of fake percentages.

When succeeded:

~~~json
{
  "operation_id": "op_901",
  "status": "succeeded",
  "completed_at": "2026-11-27T08:04:20Z",
  "result": {
    "report_id": "rep_901",
    "download_url": "/v1/reports/rep_901/download"
  }
}
~~~

The API must define **what `succeeded` signifies**: here, the report is ready to download via an authorized endpoint. If sending a notification email is still pending, you might exclude email from `succeeded` criteria while publishing that boundary. Download links still enforce authorization; never treat an operation ID as ownership proof.

### 3.3. When Business Logic Fails After `202`

~~~json
{
  "operation_id": "op_901",
  "status": "failed",
  "completed_at": "2026-11-27T08:03:05Z",
  "error": {
    "code": "EXPORT_STORAGE_UNAVAILABLE",
    "message": "Unable to save exported data.",
    "retryable": true
  }
}
~~~

The **`retryable`** field is a contracted extension and must explain clearly: **can the same operation be retried, must a new operation with a new key be created, or is the system retrying automatically?** Without clear semantics, avoid a boolean that makes clients guess. Recorded operation errors need **stable codes**, safe descriptions, and recovery guidance—never vanishing on worker restarts.

## 4. State Machine: Accepted Does Not Mean Ending in Success

A state model keeps callers from jumping to wrong conclusions:

~~~mermaid
stateDiagram-v2
    [*] --> queued: Durably accepted
    queued --> running: Worker claims work
    queued --> cancelled: Cancelled before running
    queued --> expired: Waited past policy limit
    running --> succeeded: Business criteria completed
    running --> failed: Unrecoverable terminal error
    running --> retrying: Transient error
    retrying --> running: Continue same operation
    retrying --> failed: Retry budget exhausted
    running --> cancelling: Cancellation requested
    cancelling --> cancelled: Cancellation effective
    cancelling --> succeeded: Actually committed before cancel
    failed --> [*]
    succeeded --> [*]
    cancelled --> [*]
    expired --> [*]
~~~

This diagram is an **illustrative model**, not a mandatory enum list for every API. Some workflows need **`payment_unknown`**, **`compensating`**, **`recovery_required`**, **`awaiting_approval`**, or **`partially_completed`**. What matters is separating **transient states** from **terminal states**, and defining transitions by business rules.

| Status | Meaning | What Should the Client Do? |
| --- | --- | --- |
| **queued** | Work accepted, not yet running | Save operation ID; wait or perform bounded polling |
| **running** | Executing | Do not submit a duplicate request; show processing |
| **retrying** | System auto-retrying transient error | Wait per guidance; do not layer duplicate retries |
| **succeeded** | Completion criteria verified | Use result resource per permissions and retention |
| **failed** | Work ended with error | Read error code; decide whether to start a new attempt |
| **cancelling** | Cancel request received, not yet finished | Do not show "cancelled" yet |
| **cancelled** | Contracted cancel semantics applied | Distinguish from rolling back all side effects |
| **expired** | Operation invalid/discontinued per policy | Look up result or submit new request per guidance |

### 4.1. "Cancellation Accepted" Differs From "Cancelled"

~~~http
POST /v1/operations/op_901/cancel HTTP/1.1
Authorization: Bearer <access-token>
~~~

If the response only confirms the cancel request was accepted, do not assume immediate rollback. A worker might be calling a payment provider; the charge may have succeeded right before the cancel signal arrived.

An API can expose **`cancelling`**, then **`cancelled`** once allowed steps are guaranteed halted, or **`succeeded`** if committed before the cancel boundary. If compensation is needed, expose **`compensating`/`recovery_required`** rather than pretending cancellation is an instant transaction rollback.

### 4.2. "Completed" Needs Verifiable Criteria

For report generation, `succeeded` criteria might be:

1. Required data queries finished.
2. Output file durably saved and format-checked.
3. File metadata committed and linked to the right tenant.
4. Download endpoint can serve the result per access policy.

If computation finished without saving the file, never mark `succeeded` in a contract promising "report ready for download." For payments, `succeeded` must rest on **authoritative status from the payment system and reconciliation**, never merely on sending an HTTP request without confirmed outcome.

## 5. Acknowledgment on Webhook Receipt: HTTP Delivery vs. Business Processing

Webhooks reverse communication direction: the event emitter proactively calls an HTTP endpoint operated by the receiver. Example payment provider notifying a successful transaction:

~~~http
POST /v1/webhooks/payments HTTP/1.1
Host: merchant.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: <signature-placeholder>

{
  "id": "evt_880",
  "type": "payment.succeeded",
  "created_at": "2026-11-27T08:02:00Z",
  "data": {
    "payment_id": "pay_901",
    "order_id": "ord_901",
    "amount": 500000,
    "currency": "VND"
  }
}
~~~

Headers and body structure **are examples only**. Real webhooks must follow the **specific provider's** signing algorithm, canonicalization, signature format, and retry policy—never guessing from illustrative header names.

### 5.1. Three Kinds of Acknowledgment on the Webhook Path

| Acknowledgment | Confirming Party | What Is Guaranteed? |
| --- | --- | --- |
| **HTTP 2xx from webhook receiver** | Receiving endpoint to provider | Delivery handled up to published intake boundary; internal business work not guaranteed done |
| **Message persisted in durable inbox/queue** | Receiving system or message broker | Record exists for workers to process/recover per storage model |
| **Order status updated and committed** | Receiver's business system | Specific business actions executed and persisted within system boundaries |

When the provider sees only HTTP status, it **cannot see** internal transactions or order states inside the receiver. Returning `2xx` lets the provider **stop delivery retries** per contract, yet does not prove the receiver reconciled the business action unless the endpoint explicitly places **acknowledgment after business commit**.

### 5.2. Safe Processing Flow: Verify, Persist Durably, Then Acknowledge

A common pattern for webhooks with longer internal work:

~~~mermaid
sequenceDiagram
    participant P as Webhook Provider
    participant R as Webhook Receiver
    participant I as Inbox / Store
    participant W as Worker
    participant B as Order / Payment DB
    P->>R: POST event evt_880
    R->>R: Verify signature, timestamp, and endpoint
    R->>I: Atomically write event_id + verified payload
    I-->>R: Durably saved or already present
    R-->>P: HTTP 204 per provider contract
    W->>I: Fetch unprocessed event
    W->>B: Check permissions, links, and state; update atomically
    B-->>W: Commit succeeded
    W->>I: Record processed / outcome
~~~

When **saving to the inbox** fails without recovery guarantees, the receiver must not return `2xx` as if durably accepted. An appropriate error response lets the provider retry per provider policy. If the provider does not retry that error code or has finite retries, the receiver needs awareness plus a reconciliation/recovery path.

**Do not hold webhook HTTP connections open until long business workflows finish** if the contract permits acknowledging after durable storage. Conversely, if a provider mandates using the response as proof of completed business handling, design within that boundary and mind timeouts/side effects.

### 5.3. Why Acknowledging Too Early Drops Messages

Consider the wrong sequence:

~~~text
T0: Receiver gets event, verifies signature
T1: Receiver returns 200 to provider
T2: Provider marks delivery succeeded, stops retrying
T3: Receiver attempts writing event to in-memory queue
T4: Process crashes, queue unpersisted, event lost
~~~

At T1 the receiver acknowledged before placing the event in recoverable storage. If the event arrives via no other channel, the order update never runs. Fix by **acknowledging only after durably persisting the event per contract**. That does not mean consumers never fail; it enables workers to resume or investigate after responding.

### 5.4. Why Acknowledging Too Late Also Carries Risk

Consider another sequence:

~~~text
T0: Receiver gets valid event
T1: Receiver calls 4 internal services and waits for all
T2: Internal processing exceeds webhook delivery timeout
T3: Provider treats delivery as failed and resends
T4: Receiver is still executing the first delivery
~~~

If each delivery re-triggers the same side effects, you risk creating **two invoices, two emails, or double point deductions**. Fast intake into an inbox lowers response times, while still requiring **dedup, concurrency control, and processing states** on the consumer.

### 5.5. Duplicate Events Differ From Duplicate Requests

A provider may send **`evt_880`** twice due to a timeout. The second delivery's signature or timestamp may differ if the provider re-signs retries. In that case:

- **Webhook delivery ID / signature proof** verifies each transmission.
- **Event ID** identifies the same business event.
- **Payment ID or operation ID** ensures business effects apply once.

Seeing a duplicate event ID does not mean the event is forged; legitimate retries are normal in webhook systems. For a **validly verified and already durably accepted** event, the receiver can return **`2xx` without re-executing business logic**, if expected by the provider.

Deduplication must occur **only after verifying origin and integrity**. Letting an unauthenticated caller supply an event ID and pre-fill the processed inbox allows blocking legitimate events arriving later.

## 6. Inbox, Outbox, and Delivery Guarantees Are Not Business Completion

A message broker can confirm "message accepted," and a database can confirm "committed." Those are independent boundaries from end-to-end workflow completion.

### 6.1. Broker Queue Acknowledgments

When a publisher sends a message and receives a **publish acknowledgment**, exact guarantees depend on protocol, durability settings, replication, and broker config. Never treat any publish ACK as **the consumer having successfully processed the message**.

Consumers also send **acknowledgments** to brokers after processing deliveries. ACKing before business commit risks **losing work**; committing before ACK drops means the broker **redelivers the message**, causing duplicates. Thus design consumers to be **idempotent** or use matching atomic boundaries.

~~~text
Publish ack      = broker accepted per configured policy
Delivery ack     = consumer notified broker delivery handled per contract
DB commit        = local changes persisted
Business success = final business criteria satisfied
~~~

No automatic equivalence exists among these four milestones.

### 6.2. Transactional Inbox: Never Apply an Event Twice

A consumer can keep an inbox table with a **unique key `(provider_id, event_id)`**, processing/succeeded/failed status, and update timestamps. When an event arrives:

1. Verify the event at the receiver or appropriate trust boundary.
2. Atomically record unseen events, or retrieve existing records.
3. Let workers claim processing rights under concurrency control so two workers do not overlap.
4. Check current data/state and apply business updates within an appropriate transaction.
5. Mark processed with outcome, or record retry/recovery state.

Illustrative SQL for an event-processing consumer assuming **`inbox_events`** and **`orders`** share one transactional database:

~~~sql
BEGIN;

-- Worker already claimed a valid event via proper lock/lease.
SELECT status
FROM inbox_events
WHERE provider_id = :provider_id
  AND event_id = :event_id
FOR UPDATE;

-- If already succeeded, do not apply changes again.
-- Otherwise, verify status, tenant, and valid state transition.
UPDATE orders
SET payment_status = 'paid',
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND payment_status = 'pending';

-- Only when business logic confirmed succeeded or the valid
-- event is proven applied, mark succeeded.
UPDATE inbox_events
SET status = 'succeeded'
WHERE provider_id = :provider_id
  AND event_id = :event_id;

COMMIT;
~~~

This is an **SQL skeleton**, not standalone runnable code: applications must check `SELECT` results, statuses, affected rows, event order, payment ID, amount/currency, and authorization before updating, rolling back when unmet. Crucially, never mark an event `succeeded` when `UPDATE` touched zero rows **because another precondition failed**; distinguish **already applied**, **not yet in eligible state**, and **conflicting data**.

### 6.3. Transactional Outbox: Never Lose Emission Intent

Reverse direction: Order Service commits an order and must send a webhook to a partner. If code does:

~~~text
COMMIT order
POST webhook -> timeout or process crash
~~~

it may drop the event or leave uncertainty over whether the partner received it. **Transactional outbox** persists **the business mutation and event-emission intent** in the same local transaction:

~~~sql
BEGIN;

UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :order_id
  AND status = 'draft';

-- Insert event only when transition actually succeeded.
INSERT INTO outbox_events
    (event_id, tenant_id, event_type, aggregate_id, payload)
VALUES
    (:event_id, :tenant_id, 'order.confirmed', :order_id, :payload);

COMMIT;
~~~

A publisher reads the outbox to send webhooks, tracking retries and delivery states. If sending succeeds yet the publisher crashes before marking sent, the event may **resend**; receivers must deduplicate. Outboxes protect **emit intent tied to local commits**, without automatically guaranteeing single delivery or receiver business completion.

### 6.4. Three Levels of "At Least Once"

Many systems operate under **at-least-once delivery**: lacking an ACK, senders retry, so receivers can observe the same message repeatedly. Providers must separate:

- **At-least-once delivery:** duplicate events can arrive as the system keeps trying per policy.
- **At-most-once processing / side effect:** business actions run at most once thanks to unique constraints and conditional writes.
- **End-to-end exactly-once:** a strong guarantee hard to achieve across multiple services and external side effects; never claim it without explicit proof boundaries.

Even when a broker advertises an **exactly-once** feature, it often covers only **part of a pipeline**. Emails, payment providers, webhook receivers, separate databases, and external devices still require idempotency and reconciliation.

## 7. Timeouts, Retries, and Uncertain Outcomes

When a client receives no HTTP response, at least three possibilities exist:

~~~text
Case A: Request never reached the API
Case B: API received, saved operation, yet response dropped
Case C: API executed/committed business logic, yet response dropped
~~~

Clients cannot reliably tell these apart **from a timeout alone**. Specifically, client timeouts or **`504 Gateway Timeout`** do not mean the server rolled back or executed no side effects.

### 7.1. `Idempotency-Key` Protects the Same Intent

Suppose a client creates a report with:

~~~http
Idempotency-Key: report-org-sun-20261127-001
~~~

If connectivity drops before receiving `202`, the client can **retry with the same key and business parameters**, provided the API supports idempotency. The server looks up records by **client/tenant/operation/key**, returning the operation ID or result of that intent rather than spawning duplicate work.

| Case | Typical Server Handling |
| --- | --- |
| New key, valid payload | Create and persist operation once |
| Same key, same payload, operation running | Return operation ID / running status |
| Same key, same payload, operation done | Return result or result-lookup path |
| Same key with different business payload | Reject per contract, e.g., 409 |
| Key past dedup retention | Behavior must be published; may no longer match old requests |

**`Idempotency-Key` is not authentication proof.** Someone guessing a key must never read another tenant's operation. Nor do keys replace authorization or rate limiting. For external payment creation, the service must also use the **payment provider's** idempotency/lookup mechanisms to prevent double-charging after timeouts.

### 7.2. HTTP Retries and Workflow Retries Have Separate Responsibilities

- **Client retrying operation-creation requests:** solely to recover lost ACKs or fetch the ID of the same intent.
- **Server/worker retrying a job step:** handles transient errors, with dedicated backoff and attempt caps.
- **Provider retrying webhooks:** when no valid delivery ACK arrives per contract.
- **Consumer retrying events:** when business steps have not committed or need recovery.

If all four layers retry unboundedly, a minor glitch multiplies calls across dependencies. Enforce **deadlines, retry budgets, exponential backoff, and jitter** per role; never create a new operation on every timeout.

### 7.3. Handling Common Errors

| Error | When Creating Operation | When Polling / Querying | When Receiving Webhook |
| --- | --- | --- | --- |
| **`400`/`422`** bad input | Fix request; do not retry verbatim | Check query parameters | Schema violation: follow provider & receiver policy |
| **`401`/`403`** auth/permission | Refresh credentials or request access | Do not conclude operation missing | Bad signature/unauthorized: do not record event |
| **`429`** rate limited | Wait/throttle per `Retry-After` & contract | Reduce polling frequency | Senders must heed retry policy and load |
| **`503`** temporarily unavailable | Bounded retry keeping same idempotency key | Backoff, preserve existing ID | Do not ACK `2xx` if unpersisted and provider supports retries |
| **`504`/timeout** | Status unknown; retry same key or look up | Keep ID, retry lookup | Provider may redeliver; receiver must deduplicate |
| **`409`/`412`** conflict/precondition | Separate key reuse with different payload vs. data conflict | Optionally re-read fresh state | Handle per event invariants; never force invalid state |

APIs must publish **HTTP statuses and application errors** with consistent meanings. A webhook provider may treat some 4xx as permanent and some 5xx as transient under its own rules; **never rely on a generic assumption that every provider retries all non-2xx responses**.

## 8. How Do Callers Track Completion?

After `202`, clients need a way to **determine the final outcome**. Common options:

| Mechanism | How It Works | Responsibilities and Limits |
| --- | --- | --- |
| **Polling** | Client periodically calls GET operation | Easy to implement; needs backoff and rate limits |
| **Long polling** | Server holds read request briefly waiting for change | Needs timeouts, reconnect handling, and authz |
| **Server-Sent Events (SSE)** | Server streams change events over HTTP | Client still needs state resync on disconnect |
| **WebSocket** | Bidirectional persistent connection | Connections drop; needs resync and auth renewal |
| **Webhook callback** | Server calls client endpoint on outcome | Needs source verification, retries, dedup, data protection |
| **Event/message broker** | Publishes outcomes to topic/queue | Receivers must handle duplicates, reordering, disconnects |

Push methods **cut observation latency**, yet are not necessarily the **sole source of truth**. For high-reliability operations, keep a **GET operation or final-status lookup endpoint** so clients can reconcile missed notifications.

### 8.1. Polling Requires Deadlines and Stopping Conditions

A polling client must never do:

~~~text
while true:
    GET /operations/op_901
~~~

That loop overloads servers and hangs indefinitely if workers stall. Instead:

1. Persist **`operation_id`** right after acceptance is confirmed.
2. Set an **overall deadline** for tracking within the current session.
3. Apply **poll intervals**, backoff, and jitter per API docs; honor `429`/`503`/`Retry-After`.
4. Distinguish **`queued`/`running`/`retrying`** from **`succeeded`/`failed`/`cancelled`**.
5. When no terminal status arrives before deadline, show **"Outcome unknown, check back later"**—never record `failed`.
6. Persist operation ID/tenant/intent so later sessions can resume tracking.

TypeScript example illustrating core logic:

~~~typescript
type OperationStatus =
  | "queued" | "running" | "retrying" | "succeeded"
  | "failed" | "cancelled" | "cancelling" | "expired";

type Operation = {
  operation_id: string;
  status: OperationStatus;
  result?: { report_id: string };
  error?: { code: string; message: string };
};

const TERMINAL = new Set<OperationStatus>([
  "succeeded", "failed", "cancelled", "expired"
]);

function delay(ms: number): Promise<void> {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function waitForOperation(
  operationId: string,
  token: string,
  deadlineMs = 30000
): Promise<Operation | { status: "unknown"; operation_id: string }> {
  const until = Date.now() + deadlineMs;
  const path = "/v1/operations/" + encodeURIComponent(operationId);
  let interval = 1000;

  while (Date.now() < until) {
    let response: Response;
    try {
      const remaining = Math.max(1, until - Date.now());
      response = await fetch("https://api.example.test" + path, {
        headers: { Authorization: "Bearer " + token },
        signal: AbortSignal.timeout(Math.min(5000, remaining))
      });
    } catch {
      // Network drop: business outcome remains unknown.
      const remaining = until - Date.now();
      if (remaining <= 0) break;
      await delay(Math.min(remaining, interval));
      interval = Math.min(interval * 2, 8000);
      continue;
    }

    if (response.status === 401 || response.status === 403) {
      throw new Error("Unable to look up operation with current permissions");
    }
    if (response.status === 404 || response.status === 410) {
      // Contract clarifies missing ID, unauthorized, or expired.
      throw new Error("Operation unavailable per contract");
    }
    if (response.ok) {
      const operation = (await response.json()) as Operation;
      if (operation.operation_id !== operationId) {
        throw new Error("OPERATION_ID_MISMATCH");
      }
      if (TERMINAL.has(operation.status)) return operation;
    } else if (response.status !== 429 && response.status !== 503) {
      throw new Error("OPERATION_LOOKUP_HTTP_" + response.status);
    }

    const remaining = until - Date.now();
    if (remaining <= 0) break;
    // Example omits Retry-After parsing: real code must handle this header.
    await delay(Math.min(remaining, interval));
    interval = Math.min(interval * 2, 8000);
  }

  return { operation_id: operationId, status: "unknown" };
}
~~~

This example stays intentionally simple and **is not a production polling library**: it lacks `Retry-After` parsing, caller-driven cancellation, jitter, full schema validation, allowed-endpoint verification, token refresh, and durable resumption. If the client uses **`unknown`**, that is an **observation state** meaning the outcome is not yet known—not necessarily a server-side operation status. Crucially, **never create a new operation** just because the polling loop hit its deadline.

### 8.2. Completion Webhooks Also Require Verification

Suppose the report API lets clients specify a callback:

~~~json
{
  "type": "revenue",
  "from": "2026-11-01",
  "to": "2026-11-27",
  "callback": {
    "subscription_id": "sub_901"
  }
}
~~~

When the report is ready, the provider emits:

~~~json
{
  "id": "evt_990",
  "type": "report.succeeded",
  "operation_id": "op_901",
  "occurred_at": "2026-11-27T08:04:20Z",
  "data": {
    "report_id": "rep_901"
  }
}
~~~

Callbacks must go to **verified, authorized registered destinations**, never arbitrary URLs risking SSRF or data leakage. Receivers must verify signatures, timestamps, origin, and operation/tenant binding, then persist events durably and deduplicate.

If a client misses `report.succeeded`, operation status can still be **looked up**. If the event arrives while GET temporarily shows `running` due to replica lag, the contract must clarify **source of truth, lag bounds, and update order** so clients do not assume either system broke merely due to allowed lag.

### 8.3. UIs Must Not Report Completion Prematurely

Messages should align accurately with state:

| Actual Fact | Accurate Message | Misleading Message |
| --- | --- | --- |
| Just received `202` | "Report request submitted." | "Report created." |
| Operation `queued` | "Queued for processing." | "Result ready." |
| Operation `running` | "Aggregating data." | "100% completed." |
| Payment outcome unknown | "Verifying payment result." | "Payment failed, please repay immediately." |
| Operation `succeeded` | "Report ready to download." | "Email sent successfully" if email unconfirmed |
| Operation `failed` | "Could not generate report. Error code ..." | "Your request was never received." |
| Cancel requested | "Cancelling task." | "Task cancelled" before final confirmation |

**Accepted** is welcome progress, not permission to **recognize revenue, ship goods, grant entitlements, or issue financial confirmations**. Those actions must wait for authoritative business state.

## 9. Consistency Boundaries and Sources of Truth

A multi-system task may pass through:

~~~text
operation accepted
   -> save pending order
   -> reserve inventory successfully
   -> initiate payment
   -> verify payment succeeded
   -> order transitions to confirmed
   -> update search index
   -> send order.confirmed webhook
~~~

**Completing one step does not mean completing all steps.** If the API declares `succeeded` once the order is confirmed in the primary database, then delayed search-index updates and retrying webhooks are **asynchronous consequences outside `succeeded`**. Contracts must clarify that boundary to align client expectations.

### 9.1. Defining Sources of Truth and Freshness

| Component | What It Proves | What Still Needs Checking |
| --- | --- | --- |
| **Operation store** | Workflow is `queued`/`running`/`succeeded`/`failed` per criteria | Does it lag behind the source of truth? |
| **Transactional database** | Resource state committed within DB boundaries | Have projections and notifications caught up? |
| **Search index** | Searchable data synced up to a point | Not guaranteed to hold latest state |
| **Payment provider** | Authoritative payment state | Recorded and reconciled internally? |
| **Webhook event** | Emitter asserts an event occurred per verified format | Did consumer process and sync final business state? |
| **HTTP 2xx on webhook** | Receiver ACKed delivery per contract | Did internal business work finish? |

If an order is confirmed while the search list does not show it yet, clients may need **GET order by ID from a read-your-writes source**, or rely on operation status. Never claim the system "lost the order" merely because an eventually consistent view has not refreshed.

### 9.2. Callback Arrives Before Read Status Updates

A service might publish a callback before writing terminal status or before replicas sync. Result: the client receives `succeeded` while polling still shows `running` briefly.

Good designs decide:

1. Commit terminal status and notification message via **outbox** in the same local transaction whenever possible.
2. Emit callbacks only after the status source commits.
3. Publish read-endpoint consistency, safe retries, and reconciliation rules.
4. Alert/reconcile when callbacks and status stores diverge for prolonged periods rather than trusting a single signal blindly.

For financial workflows, **a success event does not replace checking authoritative ledgers/payments**, unless the contract designates verified events as the source of truth with all invariants enforced.

### 9.3. Out-of-Order Events and Stale Copies

A receiver may receive **`order.confirmed`** after **`order.cancelled`** due to retries or queue lag. Updating strictly by arrival time could "re-confirm" an already cancelled order.

Verify **versions/sequences**, transition rules, and tenant boundaries, or query the source of truth when needed. **Event-ID deduplication** handles repeated events; it **does not resolve differently ID'd out-of-order events**.

## 10. Security When Returning ACKs and Operation Statuses

An operation ID can appear in `Location`, logs, or webhook payloads. Yet **knowing an ID does not grant permission to read results**. APIs must verify identity and authorization across operations, reports, files, and tenants.

### 10.1. Tenant Boundaries and Outputs

Suppose **`op_901`** belongs to tenant **`org_sun`**. Callers from **`org_moon`** must not:

- GET status of `op_901` without explicit shared permission.
- Use `op_901`'s result URI to download `org_sun`'s report file.
- Attach `org_sun`'s callback subscription to receive events.
- Read logs or errors exposing `org_sun`'s report data.

Servers may return **`403`** or **`404`** on unauthorized access per existence-disclosure policy; stay consistent and never substitute unguessable IDs for authorization. Any signed download URLs must bound lifespans, scopes, and protect against unintended sharing.

### 10.2. Webhook Acknowledgment Must Never Skip Signatures

Never return **`204`** to every POST hitting a webhook endpoint before verifying origin. Accepting forged events into an inbox can pollute data or pre-claim real notifications' event IDs.

Sound order: **bound size and format, verify raw body/signature per provider profile, identify tenant/event, check freshness/replay, and only then record valid events**. For bearer tokens, any valid token holder within scope can call; if stronger replay protection is needed, add proof-of-possession, nonces/timestamps, or sender constraints. Never invent an unverified ID header and treat it as origin proof.

### 10.3. Error Details Must Be Safe

An operation failing at a payment provider may contain internal error codes or sensitive details. Client error responses should contain only **`code`**, **safe `message`**, **`request_id`/`operation_id`**, and recovery guidance. Never return raw secrets, card details, other tenants' info, or stack traces.

Webhook events should carry **minimal necessary data**; if receivers need full resources, let them call authorized APIs at processing time. Never stuff full private records into webhook payloads just because one consumer might want a small subset.

## 11. When Workflows Span Multiple Resources, ACKs Are Even Less Like Transactions

A checkout command can trigger multiple updates:

~~~mermaid
flowchart TD
    A[Checkout accepted] --> B[Create pending order]
    B --> C[Reserve inventory]
    C --> D[Initiate payment]
    D --> E{Verified outcome?}
    E -->|Paid| F[Order confirmed]
    E -->|Explicitly declined| G[Release inventory]
    E -->|Unknown due to timeout| H[Reconcile payment]
    H -->|Succeeded| F
    H -->|Failed| G
    H -->|Cannot conclude automatically| I[recovery_required]
    G --> J[Order cancelled]
~~~

Even when **`POST /checkouts`** ACKs cleanly, the task may sit in **`pending`**, **`payment_unknown`**, **`compensating`**, or **`recovery_required`**. When three services own separate databases, a single client request never places them in one distributed ACID transaction automatically.

### 11.1. When Should Completion Be Marked?

For checkout, an API can define:

> **`succeeded`** when the order is confirmed in the authoritative database, inventory is reserved per policy, and payment is verified; sending emails and updating search indexes run asynchronously afterward outside `succeeded` criteria.

Alternatively, a business may require **shipping command dispatched** before counting as completed. Both policies are valid, yet **never leave clients guessing `succeeded` criteria from the name alone**.

When one step commits and a later step fails, a **compensating action** is a brand-new business action, not an instant rollback across systems. For instance, canceling an order after payment succeeded requires a **refund**, not deleting the transaction record. When compensation fails, expose an observable error state and operational procedure.

### 11.2. Partial Success Must Be Expressed Explicitly

An import job for 500 products may succeed on 480 and fail on 20. A generic **`succeeded`** works only if the contract defines it as "finished processing batch, including item errors," which easily misleads. Use **`completed_with_errors`**, **`partially_succeeded`**, or terminal **`succeeded`** paired with an explicit **`summary`**:

~~~json
{
  "operation_id": "op_import_77",
  "status": "completed_with_errors",
  "summary": {
    "received": 500,
    "created": 480,
    "rejected": 20
  },
  "result": {
    "error_report_id": "rep_errors_77"
  }
}
~~~

Status names are **illustrative conventions**. If batches are all-or-nothing, publish that any single failure ensures **zero items commit** within the promised boundary. An HTTP `202` at batch creation does not reveal whether a batch is all-or-nothing or partial; that belongs to the **batch processing contract**.

## 12. Choosing ACK Points and Designing Recovery Paths

When building async APIs, reason backward from **data-loss failure modes**:

### 12.1. Confirmation-Point Decision Table

| Design | When ACK Is Returned | If Crash Right After ACK | Publishable Reliability |
| --- | --- | --- | --- |
| Write to RAM variable only | After adding item in memory | Item can be lost | Must not promise durable acceptance |
| Write operation to DB, then return 202 | After DB commit | Operation record survives per DB durability | Can promise operation durably stored within DB bounds |
| Send message to broker then return 202 | After defined broker publish ACK | Depends on broker durability/replication and handling | Document broker ACK semantics and recovery |
| Write DB then emit message separately | After DB commit, before publish | Can miss emitting message on crash | Requires outbox or sweep/recovery job |
| Write DB and outbox in one transaction | After transaction commit | Event survives for publisher recovery | Business intent and event emission commit atomically locally |
| Receive webhook then return 204 before saving | Before persisting event | Provider may stop retrying while event vanishes | Event loss risk; unsuitable for reliable webhooks |
| Receive webhook, verify, write inbox before 204 | After inbox commit | Worker can resume processing on restart | Suits ACK-delivery-then-process-async pattern |

**Durability always has bounds**: replicated DBs and broker quorums carry their own assumptions and failure modes. Having durable records does not eliminate processing bugs, business errors, disk corruption, or regional disasters. Maintain **backups, recovery, monitoring, retention, and failover tests** aligned with commitments.

### 12.2. Failure Windows to Inspect

~~~text
T0 Client sends request
T1 API authenticates and authorizes
T2 API commits operation/inbox durably
T3 API sends ACK / 202 / 204
T4 Worker claims work
T5 Worker executes side effects
T6 Worker commits terminal state
T7 Completion notification emitted
T8 Client reads/receives and records outcome
~~~

Crashes **before T2** leave no acceptance guarantee; clients safely retry or look up. Lost responses **between T2–T3** mean the server accepted while the client does not know, requiring idempotency or operation lookup.

Crashes **between T5–T6** may leave side effects applied while the operation is not marked `succeeded`; workers must not blindly repeat side effects lacking downstream idempotency. Crashes **between T6–T7** leave business work done without notification; outboxes recover emit intent. Crashes **after T7 before receiving ACK** resend notifications; receivers must deduplicate.

### 12.3. Dead-Letter Queues and Poison Events

A validly signed event failing repeatedly due to bad data or incompatible business state can retry endlessly. Queues can route it to a **dead-letter queue (DLQ)** or **`recovery_required`** state after bounded tries.

Moving to a DLQ **does not mean business processing finished**. Store error code, event ID, tenant, attempt count, timestamps, reason, and manual/automated remediation workflows. When replaying from DLQ, still check **whether it already succeeded earlier** to avoid duplicate side effects.

### 12.4. Distinguishing Three Deadlines

| Deadline | Meaning | Common Mistake |
| --- | --- | --- |
| **Execution deadline** | Window for operation to run or settle state | Assuming timeout rolled back all side effects |
| **Status retention** | Window during which operation resource stays queryable | Deleting status too early so clients cannot reconcile |
| **Result retention** | Window during which result files remain downloadable | Assuming an active operation means the signed URL stays valid |

For instance, an operation finishes in 2 minutes, status stays 30 days, result files stay 7 days, while signed download URLs expire in 15 minutes. These illustrative values **are independent**. Contracts must clarify how to refresh download links, `404`/`410` behavior upon expiry, and separating "not found" from "unauthorized."

## 13. Observability, Metrics, and Classifying Success

Reliable operations measure **ACK success rates** separately from **business completion rates**. Watching only gateway HTTP `2xx` lets a queue keep accepting requests while workers sit dead for hours under a "green" dashboard.

| Metric | Description | What Degradation Means |
| --- | --- | --- |
| **Acceptance rate** | Share of valid requests accepted per contract | Gateway, auth, operation storage, or queue trouble |
| **Time to ACK** | Duration from request arrival to confirmation response | Slow or overloaded intake path |
| **Queue wait time** | Time operation waits for a worker | Capacity shortage, backlog, or starvation |
| **Time to completion** | Duration from acceptance to terminal state | Dependency errors, heavy load, or increased retries |
| **Business success rate** | Share of operations meeting `succeeded` criteria | Business/downstream failures despite healthy ACKs |
| **Age of oldest pending** | Age of oldest non-terminal operation | Risk of stuck jobs or non-recovering workers |
| **Inbox duplicate rate** | Valid events seen repeatedly | Provider retries or ACK problems |
| **Callback delivery latency** | Lag from completion event to callback receipt | Slow or disconnected publisher/receiver |
| **Compensation / recovery_required** | Operations needing compensation or intervention | Unsettled partial side effects |
| **Status polling 429 rate** | Throttled status lookups | Clients polling too fast or tight quotas |

Define SLIs/SLOs for **request acceptance** separately from **business completion**. For example, "99.9% of valid POSTs respond within 2 seconds" **is not** "99.9% of reports finish within 2 seconds." Any SLA must specify scope, measurement rules, exceptions, periods, and remedies by agreement.

### 13.1. Correlation IDs Link Requests to Operations

A system might log:

~~~json
{
  "request_id": "req_901",
  "operation_id": "op_901",
  "tenant_id": "org_sun",
  "kind": "report.generate",
  "acceptance": "durably_accepted",
  "processing_state": "running",
  "worker_attempt": 2,
  "logged_at": "2026-11-27T08:01:00Z"
}
~~~

Never log **`Authorization` headers, bearer tokens, webhook secrets, or full sensitive payloads**. Event IDs, request IDs, and operation IDs must correlate cleanly for investigations while still guarding log-read permissions, especially in multi-tenant systems.

### 13.2. Separating ACK SLAs From Completion SLAs

Contracts may establish two independent objectives:

> **Acceptance objective:** For valid requests, the API returns `202` or a structured error within the published target latency.

> **Completion objective:** For accepted operations, a defined percentage reaches a terminal state within the published target duration, excluding specified exceptions.

Both objectives require separate denominators and counters. If workers stall, acceptance may stay healthy while completion fails—an essential operational signal never to hide inside one generic "HTTP 200 rate."

## 14. Test Matrix for Receipt Acknowledgment and Completion

Tests must **inject faults at distinct milestones** and observe HTTP responses alongside databases, operation states, and side effects.

| Test Case | Expectation |
| --- | --- |
| Valid POST, operation persists durably | Returns `202`/`Location` per contract; state not marked `succeeded` yet |
| Invalid schema or missing permission | Rejected before creating unauthorized operation |
| Crash before operation commit | No fake durable ACK returned; safe to retry |
| Crash after commit, before response | Same `Idempotency-Key` retrieves same operation |
| Two requests with same key hit two nodes concurrently | Single new operation created per intent within key scope |
| Same key, different payload | Rejected without modifying stored operation |
| Worker hasn't claimed job | Operation stays `queued`, never reports `succeeded` |
| Worker executing | GET operation returns `running`; client spawns no new job |
| Worker hits transient error | `retrying`/`processing` state per contract within retry budget |
| Worker exhausts retries | Transitions to `failed` or `recovery_required` per policy |
| DB commits result, client response lost | Result remains queryable; side effects not re-executed |
| `202` then job fails late business rule | Operation reflects `failed`/`rejected` per contract, never stuck `running` |
| Client GETs failed operation | HTTP GET may return `200`, business status `failed`; UI renders accurately |
| Client requests cancel while worker commits | Cancellation or `succeeded` outcome reflects race per policy |
| Cross-tenant GET operation | Denied; leaks no results or sensitive metadata |
| Valid webhook while inbox persist fails | Returns no fake durable-receipt ACK |
| Valid webhook written to inbox | Returns `2xx` per contract without waiting on slow workers |
| Webhook with duplicate event ID | Zero duplicate business work; responds per provider contract |
| Webhook with bad signature yet duplicate event ID | Never ACKed or allowed to pollute inbox based solely on ID |
| Worker crashes after side effect, before marking processed | Idempotency/reconciliation prevents repeating side effect |
| Broker redelivers after lost ACK | Consumer tolerates redelivery while keeping business invariants |
| Out-of-order event | Newer state never overwritten by older state |
| Completion callback lost | Client can still GET operation to reconcile |
| Aggressive polling or `503` responses | Client backs off and avoids infinite retries |
| Operation status expired | `404`/`410`, retention, and recovery follow docs |
| Result file expires before operation status | Metadata reflects availability accurately; link refresh works if supported |

### 14.1. Never Check Only HTTP Statuses

A webhook receiver always returning **`204`** passes naive HTTP-only tests—yet if workers never process events, the business breaks. Verify:

1. **Events persist durably before ACK** per policy and survive restarts.
2. **Duplicate events produce zero duplicate side effects**.
3. **Tasks reach accurate terminal states** when finished or unrecoverable.
4. **Notifications reflect true state**, never reporting `succeeded` while `queued`.
5. **Clients can resume after timeouts** via operation IDs or idempotency keys.
6. **Tenant isolation, expirations, and secrets** are protected across every endpoint and state.

### 14.2. Inject Diverse Failures Beyond Throwing Worker Exceptions

Also test **disconnects before ACK, lost responses post-commit, lost broker ACKs, full queues, consumer crashes, dependency timeouts, failed callbacks, full disks, and out-of-order arrivals**. Operational failures leave ambiguous states where side effects may already have run; systems must **query, reconcile, and recover** rather than assuming "failed means nothing happened."

## 15. Contract Publication Checklist for Async and Webhook APIs

Integration documentation should answer clearly:

| Question | What to Publish |
| --- | --- |
| **What is the ACK point?** | Received at gateway, verified, saved to operation/inbox, or business-committed? |
| **What initial response is used?** | `200`/`201`/`202`/`204` and exact meaning; `Location`, operation ID, body/error schemas |
| **Which business statuses can appear?** | `queued`, `running`, `retrying`, `succeeded`, `failed`, `cancelled`, partial/recovery if any |
| **What criteria make an operation `succeeded`?** | Required verified steps; whether optional side effects stay async |
| **How to look up status?** | GET operation, polling intervals, callbacks/events, URIs, and authorization |
| **When do errors surface?** | Immediate intake errors vs. async errors stored inside the operation |
| **What do timeouts mean?** | Can clients recover the operation by key or reference lookup? |
| **How do retries and idempotency work?** | Key scope, TTL, identical payload rules, concurrent request handling |
| **Are callbacks the source of truth?** | Signatures, event IDs, ordering, lag, and fallback lookup when callbacks drop |
| **When is a webhook considered received?** | Pre-ACK verification, durable write before `2xx`, dedup, non-`2xx` rules |
| **Is partial success possible?** | Atomic boundaries, per-item summaries, and compensation states |
| **What does cancel mean?** | When cancellable, cancel accepted vs. effective, irreversible side effects |
| **How long do data and states persist?** | Retention for operations, results, signed URLs, idempotency records, and events |
| **What reliability is committed?** | Admission SLO, completion SLO, queue waits, and outage reporting |
| **Who may access operations?** | Tenant, actor, permissions, secret protection, and webhook destinations |

Never stop at "request succeeded upon receiving 202"; specify **completion criteria**, **how to observe final outcomes**, and **behavior when completion fails**. Clients rely on those rules to build UIs, schedulers, reports, and error recovery.

## 16. Applied Scenario: Payment Webhook and Invoicing

Retail system **Shop A** receives **`payment.succeeded`** webhooks from **Payment Provider**. Upon receiving an event, Shop A must (1) confirm order payment, (2) generate an invoice, (3) deduct loyalty points, and (4) email the customer.

During an incident:

- Provider sends **`evt_901`** at 12:00.
- Receiver verifies signature and immediately returns **`200 OK`** without persisting the event.
- Receiver crashes before putting the event into a queue.
- Provider stops resending because it got `200`.
- By 12:05, the user still sees payment status **`pending`**.
- Operations manually re-calls an order-update endpoint without verifying whether the provider confirmed payment.

**Analysis Prompts:**

1. **What did `200 OK` at 12:00 confirm and fail to confirm?** Why did it cause event-loss risk?
2. Where should the receiver place **durable inbox persistence** relative to returning `2xx`?
3. If the provider retries **`evt_901`**, what key should Shop A use to prevent duplicate processing? What must happen before trusting the event ID?
4. After saving to the inbox, if a worker generates the invoice and crashes before marking the event processed, how do you prevent a second invoice?
5. If deducting loyalty points fails after confirming payment, how should workflow status and remediation be exposed instead of assuming full rollback?
6. If the confirmation email has not sent yet, does **`payment.succeeded`** mean the email was sent?
7. Seeing **`pending`**, should they reconcile against **the operation/status endpoint, verified payment provider, or event** before retrying payment?
8. Propose at least six tests covering **early ACK, duplicate events, worker crashes, bad webhook signatures, out-of-order callbacks, and terminal states**.

**Guided Analysis:** The initial `200` confirmed delivery to the provider, yet Shop A held no durable record guaranteeing processing. Receivers must **verify origin, atomically persist the inbox, and only then ACK per contract**. Consumers must process idempotently by provider/event ID and **invoice/payment ID** at business boundaries. Payment success does not automatically finish invoicing, points, and email; workflow states and compensation/reconciliation may be needed. When events are missing, query the authoritative payment source before issuing new payment commands. Tests must inspect **database state and side effects**, not just HTTP codes.

## 17. Summary: Two Kinds of Success, Two Kinds of Responsibility

- **ACK / HTTP success at a communication hop** confirms message receipt/acceptance up to a defined boundary; it never automatically confirms all downstream business steps finished.
- **HTTP `202 Accepted`** means the request was accepted for processing yet remains incomplete; provide an operation ID or final-outcome lookup. **Operation GET returning `200`** may carry business **`failed`**.
- **Webhook `2xx`** usually confirms delivery per provider contract; verify and persist durably before ACKing when the receiver owns asynchronous processing.
- **Inboxes, outboxes, and broker acknowledgments** guard specific transmission/storage hops without automatically delivering end-to-end exactly-once across all systems.
- **Retries, timeouts, and lost responses** leave callers unsure of outcomes; rely on idempotency, stable IDs, and reconciliation rather than blindly resending sensitive commands with new intents.
- **Business success** needs measurable, verifiable criteria: which records or side effects actually committed, and which steps remain pending or need compensation.
- **Clients and UIs** must distinguish sent, accepted, processing, succeeded, failed, cancelling, and unknown—never turning an ACK response into a promise of completion.

**Always ask:** "What did this response confirm **was received**, where was it **durably saved**, and what **evidence** proves the business action actually completed?" Only when an API contract answers all three clearly can both providers and integrators handle long-running tasks and webhooks reliably.
