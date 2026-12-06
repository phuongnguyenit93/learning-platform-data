# Errors Occurring Before, During, and After the Server Applies Changes

## 1. A network error does not tell you for sure that business logic failed

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is viewed as a **communication contract between systems**. When system A calls system B's API to read data, create an order, reserve inventory, or process a payment, the contract must describe not only requests, responses, and HTTP codes, but also **when changes take effect** and **how to handle cases where the caller does not know the final outcome**.

Suppose a sales application calls:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "customerId": "CUS-81",
  "items": [{"sku": "BOOK-42", "quantity": 2}]
}
~~~

The client waits a few seconds and receives a *timeout* message. There are at least three possibilities:

1. The request never reached the order creation service; **no order was created**.
2. The server received the request and started processing, yet the operation **did not finish**, and may have rolled back or left partial side effects behind.
3. The server successfully created and saved the order, but the response **never reached the client**.

**The same observation on the client — a timeout — can correspond to three completely different business states.** That is why it is essential to understand failures occurring **before, during, and after the server applies changes**.

This lesson teaches how to identify execution boundaries, avoid duplicate processing on retries, design outcome verification, and choose API contracts aligned with **reliability, performance, security, and compatibility** requirements.

## 2. Mapping errors onto the request–response lifecycle

For a state-changing API, we can sketch the steps:

~~~text
Client                           Gateway/API                         Database
   |                                  |                                  |
   |-- (1) Send HTTP request -------->|                                  |
   |                                  |-- (2) Authenticate, validate     |
   |                                  |-- (3) Start business processing  |
   |                                  |---------------- (4) Write data ->|
   |                                  |<--------------- (5) Commit OK ---|
   |<-- (6) HTTP response ------------|                                  |
   |-- (7) Receive and interpret      |                                  |
~~~

This simplified diagram shows only a single data store. In reality, there are DNS, TLS, load balancers, proxies, message brokers, multiple databases, and auxiliary services. Any network link or component can fail.

For consistent analysis, this lesson uses **business milestones**:

| Milestone | Meaning | Questions to answer |
| --- | --- | --- |
| **Not yet executed** | Server has not started any state-changing operation | Is there proof the request was blocked before entering the write path? |
| **In progress** | Processing started, full result not yet confirmed | Is a transaction open? Have external side effects already occurred? |
| **Committed** | Change is durably confirmed at the authoritative data store per contract | Has the response reached the client? Is auxiliary background work still pending? |
| **Client received outcome** | Client has read and processed the reply | What does the HTTP result confirm, and does it cover downstream systems? |

**Commit** here is the moment a change is confirmed by an authoritative storage system. If a business process involves multiple services, each system may have its own commit; there is no single commit spanning the entire network unless the architecture explicitly implements coordination.

### Who knows what?

| Observer | What it can know | What it cannot infer from that observation alone |
| --- | --- | --- |
| **Client** | What it sent; which response it got; whether a timeout or disconnect occurred | Whether the server committed if the response was lost |
| **Gateway** | Whether the request traversed the gateway; whether upstream replied on time | Downstream database state if upstream timed out |
| **Application server** | Whether it entered the handler; called the database; received commit confirmation | Whether the client definitely received and processed the response |
| **Database** | Whether a transaction committed or rolled back within its scope | Whether email, broker, or external service side effects completed |

**When the error occurred** is a system fact; **what error the caller sees** is an observation that may not suffice to deduce that fact.

## 3. Group 1 — Errors before the server applies changes

This is when a request fails **before the side-effect-producing step runs**. If there is clear evidence that the side-effect logic never ran, resending after fixing the cause generally does not create duplicates from the prior attempt.

### 3.1. Common examples

- The client could not send the request because DNS could not resolve the hostname.
- TCP/TLS connection failed **before the request reached the server**.
- The gateway rejected the request due to a missing token or rate limits checked at the gateway.
- The server received the request, but input validation failed **before any data write**.
- The system explicitly refused to accept work before writing or enqueueing any task.

Example where the server validates data and returns an error:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Invalid order",
  "status": 422,
  "detail": "Quantity must be greater than zero."
}
~~~

If the contract guarantees **validation runs before any side effects**, this reply tells the client no order was created. The client must **fix the input**, not continuously resend the exact same payload.

### 3.2. Do not over-infer from network messages

A "connection reset," "timeout writing request," or "no response received" error **does not prove** the server never received the request. The client may already have pushed the entire request onto the network before the library raised an error. A proxy may also have forwarded the request upstream before losing its connection to the client.

Therefore, distinguish:

- **Known not sent / not executed:** e.g., local client-side validation failed before any network call.
- **Unknown whether executed:** e.g., request transmission started and the connection dropped.

Only the first case justifies concluding "no changes occurred" without querying server state.

## 4. Group 2 — Errors while the server is applying changes

The server may have entered business logic without finishing. What remains after an error depends on **transaction boundaries and side effects**.

### 4.1. A single database transaction

Example creating an order and line items within **one transaction**:

~~~text
BEGIN TRANSACTION
  INSERT order
  INSERT order_item #1
  INSERT order_item #2
COMMIT
~~~

If the transaction fails and **rolls back cleanly before commit**, writes inside the transaction generally do not exist in committed state. Transaction atomicity avoids creating an order missing some of its line items.

Yet you must ask:

- Do all tables and operations genuinely share **the same transaction**?
- Did the server issue the commit and **know the commit outcome**?
- Are there non-database actions—such as sending emails, publishing events, or calling a payment gateway—outside the transaction?

Even when the server reports a timeout waiting for commit confirmation, **the database may have committed while the server missed the acknowledgment**. State then becomes **uncertain for the application server too**, not just the client.

### 4.2. Side effects already occurred before the failure

Suppose an API runs sequentially:

~~~text
1. Record purchase request in database       -> succeeded
2. Call payment provider                     -> succeeded
3. Publish "order paid" event to broker      -> failed
4. Return response to client                 -> not executed
~~~

No ordinary database transaction automatically rolls back a payment executed in an external system. If the server rolls back only its local record, **the payment may still exist**.

This is a **partial failure**: some components succeeded while others failed. Integrators must design **reconciliation, recovery, and compensation** rather than assuming everything behaves like an atomic function.

### 4.3. Intermediate statuses are not final promises

In long-running tasks, the server may write a `processing` status before finishing. A client seeing `processing` must not interpret it as `succeeded`. The contract must specify intermediate states, cancellation rights, handling of worker crashes, and completion windows.

## 5. Group 3 — Errors after the server committed, before the client received the response

This is the most dangerous scenario when designing retries for operations with side effects.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Order API
    participant D as Database
    C->>S: POST /orders (intent A)
    S->>D: INSERT order
    D-->>S: COMMIT succeeded
    Note over S,D: Order ORD-743 has been created
    S--xC: 201 response lost on the wire
    Note over C: Client sees only timeout
    C->>S: Retry POST /orders (intent A)
    Note over S: Without deduplication, may create a second order
~~~

Possible causes include:

- The connection closes while the server is writing the response.
- The gateway times out and returns **504 Gateway Timeout** while upstream still finishes writing data.
- A proxy or process crashes right after commit.
- The client sets a timeout shorter than the server's processing time.
- The client cancels the request, yet the server already committed or continues work that cannot stop immediately.

**A timeout, `502`, or `504` is not conclusive proof that upstream made no changes.** Even a `5xx` error response does not always mean prior business work never occurred.

### Consequence of blind retries

On the first attempt, the server creates **ORD-743**; the client gets no reply. On the second attempt, the client creates **ORD-744** with identical content. The system now has two orders and may proceed to reserve stock or charge twice.

Therefore, when an operation **lacks guaranteed idempotency**, the question after a timeout must be:

> "How do we verify whether this business intent has already been processed?"

Never assume by default:

> "No response arrived, so the request definitely did not succeed."

## 6. Errors after the client receives a response: follow-up work continues

Even when the client receives **201 Created**, **200 OK**, or **202 Accepted**, you must distinguish **what the response confirms** from **subsequent steps**.

### 6.1. A 201 response when creating a resource

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-743
Content-Type: application/json

{"id":"ORD-743","status":"created"}
~~~

If the API committed the order resource and returned **201**, order creation is complete per contract. However, **sending confirmation emails**, **syncing inventory**, or **shipping** may be follow-up workflows with independent successes or failures. Do not treat `201` as a guarantee that every downstream workflow has completed unless the contract explicitly says so.

### 6.2. A 202 response when merely accepted for processing

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/IMP-91
Content-Type: application/json

{"operationId":"IMP-91","state":"queued"}
~~~

**202 Accepted** means the request was accepted for processing; the final result **may still fail**. The client needs a way to look up the outcome:

~~~http
GET /v1/operations/IMP-91 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "IMP-91",
  "state": "failed",
  "error": {"code":"SOURCE_UNAVAILABLE"}
}
~~~

The **GET** itself succeeded and therefore returns HTTP **200**, while `state: failed` represents the outcome of the **previous task**.

A solid `202` design also ensures the **work-acceptance step** is durable per commitment. Returning `202` before reliably persisting the request misleads the client into believing the job was accepted when the work could vanish if the process crashes.

### 6.3. Three boundaries to publish

1. **Accepted:** at what level was the request accepted, and has it been durably saved?
2. **Committed/created:** in which system is the primary resource or change confirmed?
3. **Completed:** has the entire business outcome the consumer cares about finished?

These three boundaries may coincide or differ. The API must pick statuses and bodies matching the **boundary actually reached**.

## 7. Why HTTP codes and transport errors alone cannot verify outcomes

| What the client sees | What can be concluded | What **cannot** be concluded from this signal alone |
| --- | --- | --- |
| **400/422** from API with pre-write validation contract | Request rejected for invalid data | No implementation ever caused side effects if the contract does not guarantee it |
| **201 Created** with ID | Server confirms resource creation per API semantics | All downstream email/warehouse/payment steps are finished |
| **202 Accepted** with job ID | Server accepted the job | The job is guaranteed to finish successfully |
| **204 No Content** | Operation succeeded, no response body | Every auxiliary system change outside contract scope finished |
| **409 Conflict** | Request conflicts with current state | This is necessarily unresolvable by re-reading current state |
| **500 Internal Server Error** | Server encountered a processing failure | Server definitely did not modify data |
| **502/504** from gateway | Gateway had an issue with upstream response or timed out | Upstream definitely did not commit |
| **Client-side timeout/connection reset** | Client did not receive a complete result on time | Server never received the request or made no changes |

**HTTP codes are part of the contract**, but when a response is lost or an error occurs mid-execution, the client may lack proof. You then need verification via **business-intent identifiers**, status resources, or reconciliation.

Beyond HTTP, the same applies to RPC/gRPC: a call failing with `DEADLINE_EXCEEDED` or `UNAVAILABLE` does not prove a side-effecting operation was canceled before commit.

## 8. Idempotency: resending the same intent without extra side effects

**Idempotency** is the property whereby re-executing the same operation with the same intent does not further change the final state of a resource compared to executing it once, within the guaranteed scope. It is especially crucial when a request may have completed while its response failed to reach the client.

### 8.1. HTTP methods and idempotency

| Method | HTTP semantics | Notes |
| --- | --- | --- |
| **GET** | Safe, idempotent by method semantics | Should not cause client-requested business mutations |
| **PUT** | Idempotent by method semantics | Repeating the same representation has the same intended effect; per-call responses may vary |
| **DELETE** | Idempotent by method semantics | Repeated deletes need not return identical status codes; subsequent calls may get `404` |
| **POST** | Not idempotent by default | Creating orders, charging, issuing invoices need explicit mechanisms for safe retries |
| **PATCH** | Not idempotent by default | Setting a field value can be idempotent; incrementing a quantity usually is not |

Examples:

- `PUT /settings/customer-81` with the same representation multiple times generally brings the resource to the same desired state.
- `PATCH /counter` with "increment by 1" is **not** idempotent if applied again.
- `POST /payments` can charge twice if the server does not recognize it as the same intent.

Idempotency depends on **operation semantics and server implementation**; changing `POST` to `PUT` without fixing server logic does not eliminate duplicates.

### 8.2. Idempotency key in creation requests

The client creates a stable key for **one order-creation intent**:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: 9d6a1fe2-6c12-4d92-965d-774693ff4d3d

{
  "customerId": "CUS-81",
  "items": [{"sku":"BOOK-42","quantity":2}]
}
~~~

If the request times out, the client **resends the same key and same payload** so the server recognizes the same intent. This key is a mechanism that must be **published and implemented by the API**, not an automatic deduplicator triggered merely by adding a header.

The contract must specify:

| Rule | Questions to finalize |
| --- | --- |
| **Key scope** | Is the key unique per tenant, caller, endpoint, or business action? |
| **Payload** | How is reusing the same key with a different payload rejected? |
| **Key retention** | How long does the server store the result? How long may the client retry? |
| **Concurrent duplicate** | If two requests with the same key arrive together, does the second wait, return an in-progress status, or get rejected? |
| **Replayed result** | How does the server return the ID/URI/resource and corresponding code? |
| **Error caching** | How are validation errors, transient failures, and uncertain outcomes handled? |
| **Security** | How do we prevent one tenant from guessing keys and viewing another tenant's result? |

### 8.3. Server-side design must prevent race conditions

A conceptual implementation:

~~~text
POST /orders + Idempotency-Key = K

1. Authenticate caller and validate input.
2. Determine scope = (tenant, operation) and hash of normalized payload.
3. Begin transaction.
4. Register (scope, K) under a UNIQUE constraint.
   - If K already exists:
     * Different payload -> return key reuse error.
     * Final result exists -> return stored result.
     * In progress -> wait or return status per policy.
   - If K is new: continue processing.
5. Write order, resource ID, and replayable result.
6. Commit order and idempotency record within the same consistency boundary.
7. Send response to client.
~~~

The steps above describe the **idea**. Real systems must handle concurrent locks, deadlocks, transaction isolation, and crash recovery. Merely querying "does the key exist?" and then inserting **is insufficient** if two requests can pass the check simultaneously; you need unique constraints, transactions, or equivalent synchronization.

**Important:** If the database commits the order while the idempotency result record has not been persisted durably, duplicates can still occur. Place related writes inside the **same appropriate transaction**, or use corresponding recovery mechanisms when they cannot be atomic.

### 8.4. Idempotency keys do not solve everything

If creating an order and calling an **external payment gateway** are two separate actions, deduplicating in the Order API does not guarantee payment is never called twice. Coordinate:

- A stable business identifier for the payment attempt.
- The payment provider's own idempotency mechanism, if supported.
- Queryable payment status.
- Transaction reconciliation and handling of uncertain outcomes.

You cannot rely solely on **one header at an API entry point** to guarantee "exactly once" across all downstream systems.

## 9. Status queries and reconciliation after uncertain errors

Idempotency makes retries safer; **status queries** tell the client what ultimately happened.

For example, the client supplies a request code it generated:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-9281

{"clientOrderId":"WEB-9281","customerId":"CUS-81"}
~~~

If the response is lost, the client can use a lookup method **published in the contract**, such as:

~~~http
GET /v1/orders/by-client-id/WEB-9281 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

If the query returns the order with a server ID, the client can proceed. If not found yet, still consider:

- The write may not have finished, or a read index may not have updated yet.
- Processing may still be in `processing` state.
- The read service may use eventual consistency or caching.
- `clientOrderId` must enforce uniqueness within the appropriate scope.

Therefore, **a `GET 404` is not always proof that the initial request never ran**, unless the contract and consistency model allow that deduction. Provide an **operation/status resource** or lookup by idempotency key with clear semantics.

### A clear status representation

~~~json
{
  "requestId": "checkout-9281",
  "state": "succeeded",
  "resourceId": "ORD-743",
  "resourceUrl": "/v1/orders/ORD-743"
}
~~~

States may be defined as: `accepted`, `processing`, `succeeded`, `failed`, `cancelled`. Clarify whether **`failed`** means zero side effects, compensated, or requiring manual intervention. Avoid a generic `failed` status that misleads clients into assuming the transaction was fully undone.

### When is reconciliation needed?

Reconciliation compares data across systems after lost responses, lost events, or uncertain outcomes. For example, at the end of each day, compare lists of **request IDs, order IDs, and payment IDs** between the sales and payment systems, resolving discrepancies per agreed business rules.

Reconciliation is a **recovery and drift-detection mechanism**; it does not replace online deduplication on the primary request path.

## 10. Retry rules by failure timing and operation characteristics

Retrying is useful only when there is reason to believe resending is safe and has a chance to succeed. Evaluate **error type**, **idempotency**, **time limits**, and **prior outcome evidence** together.

| Observation/situation | Recommended handling | Why |
| --- | --- | --- |
| Clear 400/422 validation error | Fix request, do not retry verbatim | Resending bad input does not fix the cause |
| 401/403 | Handle authentication/authorization via permitted mechanism | Repeated retries do not grant permissions |
| 409 due to update conflict | Re-read state and resolve conflict | Avoid overwriting another system's changes |
| 429 or 503 with `Retry-After` | Wait per guidance, bounded retry when safe | Reduces pressure on the service |
| Read `GET` hits timeout or 502/504 | Bounded retry with backoff and deadline | `GET` is designed safe and idempotent per HTTP |
| Order-creation `POST` times out without deduplication | Query status/reconcile before resending | First attempt may have committed |
| `POST` with supported idempotency key | Retry same key and payload per contract | Server can recognize the same intent |
| `202` task currently running | Poll status per policy | Resending job creation can create a second job |

### Controlled retries

A common policy uses **exponential backoff** with **jitter**:

~~~text
delay_n = min(max_delay, base_delay × 2^n) + jitter
~~~

This is an illustrative formula; how jitter, overall time limits, attempt limits, and time budgets are chosen must fit the system. If the server returns **`Retry-After`**, the client should factor it into its deadline and rate limits. Unbounded or synchronized retries can escalate a minor blip into a widespread outage.

**Request cancellation and deadlines do not mean rollback.** When a client cancels an in-flight request, the server may not observe the cancel signal or may already have performed irreversible changes. Design the server to check cancellation at appropriate points while handling committed state cleanly.

## 11. Changes across multiple systems: outbox, saga, and compensation

An order may pass through a chain:

~~~mermaid
flowchart LR
    A["Order API"] --> B["Order database"]
    B --> C["Order created event"]
    C --> D["Inventory Service"]
    D --> E["Payment Service"]
    E --> F["Customer notification"]
~~~

If one step fails, you must know **which steps already took effect**. Do not assume rolling back Order DB's transaction automatically revokes changes in Inventory or Payment.

### 11.1. Transactional outbox

Problem: the server commits the order but crashes **before publishing the event**. Downstream never learns the new order was created.

One solution is the **transactional outbox**:

1. Within the **same database transaction**, write the order and an outbox record containing the event to emit.
2. Commit both together.
3. A worker reads the outbox and delivers the event to the broker.
4. The worker marks or updates publication status; on failure, it retries per policy.

An outbox reduces the risk of **committing data while permanently losing the intent to emit an event**. However, the worker may emit duplicates after a crash; consumers still need **deduplication/idempotent handling** by event ID. Outbox does not by itself provide "exactly-once" guarantees across all components.

### 11.2. Saga and compensating actions

For long workflows spanning multiple services:

~~~text
1. CreateOrder      -> succeeded
2. ReserveStock     -> succeeded
3. ChargePayment    -> failed
4. ReleaseStock     -> compensating action
5. MarkOrderFailed  -> update final outcome
~~~

A **Saga** coordinates local transactions together with compensating actions when a step fails. A compensating action is not an instant atomic rollback: it can fail, rerun, or require operational intervention. The contract must describe intermediate states and final outcomes.

For example, once a confirmation email is sent, you cannot "roll back the email" by deleting it from the recipient's inbox; you can only send a correction notice. Therefore, ordering of side effects and commitment scope must be decided upfront.

## 12. Separating observable errors from business state

An integration system should separate at least three layers of state:

| Layer | Examples | Question it answers |
| --- | --- | --- |
| **Transport** | TCP reset, connection timeout, TLS failure | Could both ends exchange data over the wire? |
| **API protocol** | HTTP 201, 202, 409, 500, 504; gRPC status | How did the API handle/respond to the request per protocol? |
| **Business operation** | Order created, payment captured, job failed, inventory reserved | How far did the business logic change or complete? |

The three layers can differ without contradiction. For example, the client gets **504** from the gateway (protocol), while the payment was **captured** at the provider (business). Or **`GET /operations/123`** returns HTTP **200** (the GET succeeded) while the body states `state = failed` for the earlier task.

**Good API design enables callers to make decisions based on reliable business state**, even when the transport layer provides an incomplete outcome.

## 13. What should be documented in the API contract

So neither integrator has to guess during failures, document at minimum:

| Topic | Rules to publish |
| --- | --- |
| **Completion point** | When returning 200/201/204, which changes are committed and in which system? |
| **Asynchronous acceptance** | When returning 202, how durably is the request saved, how is it tracked, and when is the result ready? |
| **Idempotency** | Which operations support it, header/field names, key scope, TTL, behavior on duplicate keys and differing payloads |
| **Lookup identifiers** | Resource ID, client request ID, operation ID, and API to query status |
| **Error codes** | Validation, conflict, quota, upstream timeout, transient errors, and business meaning |
| **Retries** | Which errors are retryable, limits, backoff, `Retry-After`, and timeout policies |
| **Consistency** | Where to read after commit to see new data? Is there a read-after-write guarantee? |
| **Side effects** | Are event emission, payment calls, stock reservation, and customer notices part of final success? |
| **Recovery** | How reconciliation, replay, compensation, and "needs intervention" states work |
| **Security** | Per-tenant scope of request IDs; permission to view status; protecting PII, tokens, and payment data |

### Sample contract phrasing for order creation

> **POST /v1/orders**: If **201 Created** is returned, the system has durably created an order, accompanied by `Location` and `orderId`. The client should provide a unique `Idempotency-Key` per order-creation intent; the server publishes key retention and duplicate handling rules. When a request times out or disconnects, the client uses the same key per policy or queries status to verify before creating a new intent. Payment and fulfillment have their own states and workflows and must not be inferred from 201.

This is a **reference contract template**. Concrete rules must match actual data, consumer experience, and operational capabilities; never claim idempotency support unless the server implements it.

## 14. Observing and diagnosing errors by commit boundary

Logs and metrics can confirm state when responses are lost, provided observability is detailed enough without exposing sensitive data.

### 14.1. Milestones to record

- `request_received`: request entered the service, with correlation ID/operation ID.
- `validation_passed` or `validation_failed`: input check result.
- `transaction_started`: transaction began.
- `commit_succeeded` or `commit_failed`: commit result known to the service.
- `event_enqueued` / `outbox_saved` / `event_published`: event state.
- `response_written`: server attempted to write response; **does not mean the client definitely received it**.
- `operation_finalized`: final outcome of background task.

### 14.2. Metrics and tracing

Track per-endpoint latency, client/gateway/server timeouts, `5xx` error rates, retry counts, idempotency key hit counts, operations stuck pending too long, outbox lag, and discrepancies found by reconciliation.

**Correlation IDs** trace a chain across gateways and services; **idempotency keys** identify the same business intent. These two identifiers serve distinct purposes and should not be used interchangeably without clear conventions.

For security, log only necessary IDs and minimal metadata. Do not place tokens, payment card details, passwords, or sensitive payloads into logs or error responses.

## 15. Testing failure points instead of only testing the happy path

A reliable test suite must simulate failures at the **exact milestones**. For example, on order-creation POST:

| Simulated failure timing | What to verify |
| --- | --- |
| Before request leaves client | No intent is sent; sensible retry guidance |
| Gateway rejects before forwarding upstream | No write in Order API; clear error code |
| Validation fails before writing | No order created; structured error |
| Inside transaction before commit | Transaction writes roll back; no half-written data |
| Right after DB commit, before sending response | Retrying same idempotency key creates no second order |
| Response lost on the network | Client can query status or safely retry |
| Two requests with same key arrive concurrently | Concurrency constraint prevents two orders |
| Outbox written, worker dies before publishing | Event eventually delivered upon worker recovery |
| Worker emits duplicate event after crash | Consumer deduplicates and does not reserve stock twice |
| Payment succeeds but order update fails | Reconciliation exists and uncertain state is handled |
| Client cancels request after server begins | Server does not assume cancel means rollback |

Check not only HTTP statuses, but also **record counts created, provider call counts, final state, logs/traces, and recoverability**. In multi-component systems, controlled fault injection and network-drop tests uncover bugs unit tests alone miss.

## 16. Case exercises with solutions

### Case A — Timeout before sending request

The app catches a missing shipping address locally, blocks the action in the client, and never opens a connection. Is there a risk of duplicate order creation from this attempt?

**Hint:** If the request was definitely not sent, there are no server side effects from that attempt. Fix the data before sending a valid request.

### Case B — Server loses database connection while waiting for commit

Order API sent `COMMIT` but lost the database connection before receiving confirmation. Can it conclude the transaction rolled back?

**Hint:** No. The database may have committed while the server never learned of it. Query/reconcile by business ID and design transactions + deduplication to recover.

### Case C — Gateway returns 504 for payment POST

Client calls `POST /payments` and gateway returns `504`. Should the client immediately resend with **a new payment ID**?

**Hint:** No; the payment transaction may have succeeded. Use a stable idempotency key, query payment status, or use provider recovery mechanisms.

### Case D — 202 Accepted for data import

The API returns `202` and an operation ID; a few minutes later, the import task fails because the source file is unreadable. Was the earlier `202` wrong?

**Hint:** No, if the request was genuinely accepted for processing. The contract should let the client observe the final error and decide on an appropriate retry.

### Case E — Retry same key with different payload

The client sends the same `Idempotency-Key` for two different shopping carts. Should the server treat them as the same intent?

**Hint:** No. Check payload or fingerprint per contract rules, reject reusing the key for a different intent, avoid returning the wrong result, and protect tenant boundaries.

### Case F — Outbox emits one event twice

The broker received `OrderCreated`, but the worker crashed before marking "sent." The worker restarts and emits the same event again. What is needed?

**Hint:** Consumers use the event ID and deduplication/idempotent processing so side effects are not applied twice. Outbox prevents losing the intent to emit an event, but can emit duplicates.

## 17. Checklist before publishing an API with side effects

- [ ] Defined the **commit point** and scope of changes confirmed by a success status.
- [ ] Distinguished **pre-execution errors**, **in-execution errors**, and **post-commit errors with lost response**.
- [ ] Clients do not assume timeout, `502`, `504`, or cancel means the server did not execute.
- [ ] Create, payment, and reservation operations have appropriate **intent identifiers and idempotency policies**.
- [ ] Server prevents **concurrent** duplicate requests, rejects same key with different payload, and stores results safely.
- [ ] Provided a reliable status-verification endpoint or mechanism when outcomes are unclear.
- [ ] Defined separate boundaries for `accepted`, `committed`, and `completed`, especially for async work.
- [ ] Side effects spanning multiple systems have outbox, deduplication, saga/compensation, or reconciliation strategies as needed.
- [ ] Retries are conditional, bounded by deadlines, backoff, jitter, and limits to avoid load amplification.
- [ ] Logs, traces, and metrics track commit boundaries, duplicate requests, network errors, and terminal state without leaking sensitive data.
- [ ] Tests simulate failures specifically **before, during, and after** commit, including lost responses and parallel retries.

---

**Key Takeaways:** In API integration, **"receiving no response" is not equivalent to "the server did not modify data."** Distinguish failure timing relative to the **commit boundary**, then combine **idempotency, status lookup, controlled retries, and recovery mechanisms**. That is the foundation for building request–response contracts that are correct, safe, and reliable when networks or dependencies fail.
