# Analyzing Timeout Incidents to Decide Between Retry, Reconciliation, or Compensation

When an API call times out, the caller only knows that **no result was received within the configured limit**. It does not mean the receiver never processed the request, failed while processing it, or automatically rolled back all changes. In multi-system integrations, guessing wrong here can cause double charges, duplicate orders, mistaken inventory releases, or mismatched business states.

This lesson belongs to the topic **Comprehensive Case Studies and API Contract Review**, applying knowledge of request–response, HTTP, errors, compatibility, security, and reliability to analyze a real incident. The goal is not merely picking an error code or increasing the timeout, but determining **how far business effects have progressed** and choosing the lowest-risk action: **retry, reconciliation, or compensation**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish timeouts at the network, API gateway, application, and background-job layers; explain why timeouts typically leave an **indeterminate outcome**.
2. Read an API contract to identify read-only operations, operations with side effects, idempotency support, status lookups, and timing requirements.
3. Choose safe retry conditions, applying bounded retries, backoff, jitter, and overall deadlines.
4. Reconcile transactions using stable identifiers, authoritative source state, webhooks, and business ledgers.
5. Trigger compensation only after confirming step-by-step effects and determining that continuing the workflow is no longer appropriate.
6. Propose API contract, testing, and monitoring improvements to prevent repeat incidents.

## 2. Running Scenario: Order Payment

An order management system (OMS) calls a payment service API to capture **350,000 VND** for order **ORD-2048**. OMS sets a response timeout of **3 seconds**. The payment service receives the request, forwards the instruction to a payment service provider (PSP), and the PSP may have recorded the transaction. However, OMS times out before receiving a response.

~~~text
OMS                     Payment API                    PSP
 |  POST create payment          |                        |
 |----------------------------->|                        |
 |                              |  process request       |
 |                              |----------------------->|
 |                              |                        | records transaction
 |                              |<-----------------------|
 |  3 seconds elapsed: TIMEOUT  |                        |
 |<--- (no response) -----------|                        |
 |                              |                        |
 |  OMS state: UNKNOWN          |  PSP state: MAY HAVE SUCCEEDED
~~~

At the moment of timeout, at least four possibilities exist: the request never reached the service; it arrived but was not processed; the effect occurred but the response was delayed/lost; or one step succeeded while a subsequent step failed. Looking at the OMS exception alone cannot distinguish these cases.

**Question to resolve:** Should OMS send another charge instruction, wait and check status, or refund the customer?

A sound answer must rest on **evidence of transaction state** and the **API contract**, not on the fact that the clock passed 3 seconds.

## 3. Diagnosing Timeouts: Where Was the Response Lost?

### 3.1. A timeout is not a business state

| Observed symptom | What is known for sure | What must NOT be concluded |
| --- | --- | --- |
| Connection error before establishing a session | Client did not complete the connection within the limit | Intermediate layers definitely performed no work |
| Read timeout after sending the request | Client did not receive the full response in time | Server never received the request or created no side effects |
| Gateway returns HTTP 504 | Gateway did not receive an upstream response in time | Upstream cancelled and rolled back the transaction |
| Application returns error because a background task timed out | The tracked step did not finish within its deadline | All preceding steps failed |
| Client cancels request or deadline expires | Caller stopped waiting for the result | Server or PSP halted processing and rolled back |

Even with **HTTP 408 Request Timeout**, **504 Gateway Timeout**, or an HTTP library timeout exception, check what that signal means at its specific layer. HTTP 408 typically relates to the server not receiving the full request within its allowed window; HTTP 504 describes a gateway/proxy waiting too long on upstream. Neither code proves that business side effects failed.

With **HTTP 202 Accepted**, the request was accepted for processing and the final outcome may not be ready yet. With **200/201**, read the contract carefully: was a resource created, an instruction accepted, or money actually captured? An HTTP success code alone does not guarantee every stage across multiple systems has finished.

### 3.2. Gathering facts before choosing an action

In the ORD-2048 example, the on-call engineer or orchestrator should look for:

- **Business identifiers:** order ID, client operation ID, payment service's payment ID, PSP reference; amount, currency, and payer.
- **Technical identifiers:** correlation/trace ID, request ID, idempotency key, endpoint name, HTTP method, and send/receive/expiry timestamps.
- **Timeline:** when the API received the request, when it called the PSP, when the PSP responded, when webhooks fired, and when internal state updated.
- **Contract:** whether the endpoint supports status lookup by client-supplied ID, guarantees idempotency, how long keys are retained, and under what conditions retries are allowed.
- **State in each system:** OMS waiting, payment service processing, PSP authorized vs. captured, order confirmed or not.

Do not rely on connection logs as the sole proof that a financial transaction succeeded. Decisive evidence usually comes from **the PSP's authoritative transaction state**, reconciled against internal ledgers and order records.

## 4. Three Handling Options and Their Preconditions

| Option | When appropriate | Mandatory conditions | Mistakes to avoid |
| --- | --- | --- | --- |
| **Retry** | Transient error, read-only operation, or write operation with contract-backed duplicate protection | Retry budget and deadline; preserve the same idempotency key for the same business intent while valid | Sending another charge POST with a new key immediately after timeout |
| **Reconciliation** | Outcome is unknown; request may have caused side effects; systems show diverging states | Stable correlation IDs, authoritative data source, re-check mechanism, and exception path | Treating an immediate 404 or missing webhook as proof the transaction does not exist |
| **Compensation** | One or more steps' effects are **confirmed**, yet the overall workflow cannot/should not complete | Know exactly which steps occurred, have a permitted compensating action, protect against duplicate compensation | Automatically refunding merely because the client timed out |

### 4.1. Retrying when safety is established

For a contract-compliant **read-only GET**, calling again generally causes no new business effects, though load limits still apply. For **PUT** or **DELETE**, HTTP defines the methods as idempotent in intended effect, yet retries must still account for update preconditions, resource versions, and actual server logic. **POST** is not idempotent by default: sending the same payload twice can create two transactions.

A payment API may define an **Idempotency-Key** so multiple attempts of the same request produce **one logical effect**. To rely on that guarantee:

1. The key represents **a single business intent** (e.g., one charge attempt for ORD-2048) and remains unchanged across all retries of that intent.
2. The key is bound to principal/tenant, operation type, and a request payload fingerprint; reusing the same key with a different amount must be flagged as a conflict per contract.
3. The service persists processing state and results durably so two concurrent flows with the same key cannot both trigger effects; downstream PSP calls must carry equivalent protection.
4. Key retention window and in-progress response semantics are explicitly documented; **an expired key no longer guarantees deduplication**.
5. The client distinguishes a retry of the **same transaction** from a new transaction permitted by business rules.

**Correlation ID** links logs; **idempotency key** prevents duplicate side effects. The two values serve different purposes and cannot substitute for each other.

When retries are permitted, apply **exponential backoff with jitter** so multiple clients do not retry simultaneously. Illustrative example: after a transient error, wait randomly between 0.5–1.5 seconds, then 1–3 seconds; cap at 2 retries and an overall deadline. Actual counts, intervals, and jitter must follow system SLOs, load budgets, and partner agreements. If the server sends **Retry-After** (common on 429 or 503), respect it within the overall deadline. Never retry indefinitely, especially when the PSP is degraded.

**Important note:** if the prior transaction is confirmed to have had **no effect** and business logic requires a **new** charge attempt, whether to reuse the old key or generate a new one depends on the PSP's result-caching contract. Some services replay the earlier failure when the old key is repeated. Never change the key while the previous transaction is still **UNKNOWN**.

### 4.2. Reconciling when the outcome is unknown

Reconciliation verifies what actually happened, typically in this order:

1. Look up the transaction using the stable **clientOperationId/merchantReference** sent upfront, even if the client never received the server-issued **operationId**.
2. Query the status endpoint or authoritative transaction lookup API; distinguish **PROCESSING**, **SUCCEEDED**, **FAILED_NO_EFFECT**, and **UNKNOWN**.
3. Cross-check **signature-verified** webhooks, guarding against duplicate or out-of-order events; update using reliable status/version rather than arrival order.
4. Match PSP records against the internal ledger and order table by ID, amount, currency, and operation type; record evidence and observation time.
5. If facts remain insufficient, move the transaction to **RECONCILING**, schedule bounded re-checks; once past the processing threshold, escalate to **MANUAL_REVIEW**.

**An immediate 404 right after creation** does not necessarily prove the transaction does not exist: search indexes may lag or the command may still sit in a queue. Only interpret "no effect" when the source API **explicitly guarantees** completeness and read-after-write consistency for lookups.

For payments, distinguish **AUTHORIZED** (funds held), **CAPTURED** (funds collected), and **SETTLED** (funds settled) if the PSP uses those states. Never lump them into a single "success" flag when deciding whether to refund or confirm an order.

### 4.3. Compensating when partial effects are confirmed

Compensation is a **new business action** to handle the consequences of a completed step, not turning back time or rolling back across systems.

Example order flow:

~~~text
1. Reserve inventory  ->  2. Capture payment  ->  3. Confirm order
~~~

If **payment capture succeeded** but the order cannot be confirmed because inventory reservation failed, the system chooses between two paths based on business rules:

- **Forward recovery:** fix the order-update failure or allocate replacement stock to complete the valid transaction.
- **Compensation:** refund/void the payment (depending on payment stage), release any remaining inventory holds, update order status, and notify relevant parties.

Every refund/void instruction must have its own **compensation ID and idempotency protection**, linked to the original transaction. A refund is a new transaction and can take time, incur fees, or fail; never claim money has returned to the customer's account just because the refund API returned **202 Accepted**.

If the compensation call itself times out, **reconcile that compensation instruction** before resending it. For irreversible actions (shipping goods, sending SMS, issuing certain invoices depending on workflow), apply business remediation or manual intervention rather than assuming rollback is possible.

## 5. Decision Tree at Timeout

~~~mermaid
flowchart TD
    A["Timeout calling API"] --> B{"Authoritative final state<br/>evidence available?"}
    B -->|"Completed"| C["Record outcome, do not repeat effect"]
    B -->|"Failed and confirmed no effect"| D{"Retry needed and allowed?"}
    D -->|"Yes"| E["Create new valid attempt per contract and retry budget"]
    D -->|"No"| F["Terminate in failed state"]
    B -->|"Unknown or processing"| G{"Valid idempotent retry<br/>mechanism available?"}
    G -->|"Yes"| H["Bounded retry with SAME key"]
    G -->|"No"| I["Reconcile via business ID / PSP / webhook"]
    H --> I
    I --> J{"Reconciliation result"}
    J -->|"Fully succeeded"| C
    J -->|"Still processing / unknown"| K["Schedule next reconciliation or move to MANUAL_REVIEW"]
    J -->|"Confirmed partial effect"| L{"Can valid workflow complete?"}
    L -->|"Yes"| M["Recover missing steps"]
    L -->|"No"| N["Controlled compensation, then reconcile result"]
~~~

This is a **routing guideline**, not a rigid state machine for every API. A processed request may take some time before appearing in the authoritative source; retries and reconciliation must account for that consistency model.

## 6. Designing the API Contract to Handle Timeouts Systematically

An operable API contract defines upfront how callers track **the same operation**, even when the first response is lost. Below is an **illustrative design**, not a guarantee built into every payment gateway.

### 6.1. Requiring two identifiers for two purposes

~~~http
POST /v1/payment-operations HTTP/1.1
Content-Type: application/json
Idempotency-Key: pay-ORD-2048-01
X-Correlation-ID: trace-7e92

{
  "clientOperationId": "client-pay-ORD-2048-01",
  "orderId": "ORD-2048",
  "amount": 350000,
  "currency": "VND",
  "action": "CAPTURE"
}
~~~

- **clientOperationId** is generated by the client before sending so it can **look up** the operation even if it never receives the server-assigned ID.
- **Idempotency-Key** is bound to the same payment intent to **prevent duplicate effects** within the agreed scope and retention window.
- **X-Correlation-ID** links logs and traces. Without duplicate protection at the PSP or in internal queues, adding an idempotency header at the outer layer alone is insufficient.

### 6.2. Response confirming receipt, without implying capture succeeded

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/payment-operations/op-458

{
  "operationId": "op-458",
  "clientOperationId": "client-pay-ORD-2048-01",
  "state": "PROCESSING",
  "statusUrl": "/v1/payment-operations/op-458",
  "pollAfterSeconds": 2
}
~~~

When the client times out and **lacks** `op-458`, the contract should support lookup via the client-supplied identifier:

~~~http
GET /v1/payment-operations/by-client-id/client-pay-ORD-2048-01 HTTP/1.1
~~~

Example result once PSP confirms capture:

~~~json
{
  "operationId": "op-458",
  "clientOperationId": "client-pay-ORD-2048-01",
  "state": "SUCCEEDED",
  "paymentId": "pmt-9021",
  "providerState": "CAPTURED",
  "amount": 350000,
  "currency": "VND",
  "updatedAt": "2026-11-27T13:00:10Z"
}
~~~

While the source remains ambiguous, the API should keep **PROCESSING** or **UNKNOWN/RECONCILING** rather than prematurely returning **FAILED**. If returning **FAILED_NO_EFFECT**, the contract must specify the evidence and guarantee scope so callers know whether it is safe to initiate a new attempt.

### 6.3. Contract clauses to review

| Clause | Questions to answer before going live |
| --- | --- |
| Definition of success | Does 202 mean instruction accepted or funds captured? Which business milestone does 200/201 represent? |
| Idempotency | Is the key required, how is it scoped by tenant and payload, how long is it kept, and what is returned while in progress? |
| Status lookup | Can callers query by a pre-known client ID? When are results visible? What does 404 mean? |
| State machine | Distinguish PROCESSING, SUCCEEDED, FAILED_NO_EFFECT, UNKNOWN; which states are terminal? |
| Retries | Which methods may be retried, which error codes are potentially transient, are Retry-After/deadlines used? |
| Reconciliation | Which PSP/webhook/ledger is authoritative; what rules handle duplicate and late events? |
| Compensation | Which refund/void actions are valid per state, who is authorized, how are compensation timeouts handled? |
| Compatibility | If a new state is added, will legacy clients misinterpret UNKNOWN as FAILED? |
| Security and observability | How are authn, tenant authz, webhook signatures, sensitive-data masking, traces, and audit trails defined? |

On **409 Conflict**, inspect the cause: was the idempotency key reused with a different payload, is the operation still in progress, or is there a version conflict? Each case requires a different action. **400/422** for invalid input generally requires fixing the request; an identical retry will not resolve it. **429/502/503/504** may indicate transient issues, yet retry only **when the operation's side effects are protected**.

If the system accepts requests and publishes events, use the **transactional outbox** pattern or equivalent durable storage so a committed transaction never loses its worker message. When consumers receive events or webhooks multiple times, they must process idempotently and record applied state. These mechanisms complement API idempotency without replacing the PSP reconciliation contract.

## 7. Client and Orchestrator Handling Pattern

The following pseudocode assumes the API supports **status lookup by clientOperationId**, same-key retries while idempotency holds, and an authoritative source distinguishing failures with **no effect**. Functions represent business operations independent of any specific programming language.

~~~text
onPaymentTimeout(intent):
    status = paymentApi.lookupByClientOperationId(intent.clientOperationId)

    if status == SUCCEEDED:
        markPaymentSucceeded(intent.orderId)
        return

    if status == FAILED_NO_EFFECT:
        if businessStillRequiresPayment(intent.orderId):
            createAuthorizedNewAttemptAfterCheckingContract(intent)
        else:
            markPaymentFailed(intent.orderId)
        return

    if status == PROCESSING:
        scheduleReconciliation(intent, boundedBackoff)
        return

    if status == UNKNOWN or status == NOT_FOUND_WITHOUT_ABSENCE_GUARANTEE:
        if sameKeyRetryIsSupportedAndValid(intent) and retryBudgetAvailable(intent):
            retryWithSameIdempotencyKeyAndSamePayload(intent)
        scheduleReconciliation(intent, boundedBackoff)
        return

    if status == CONFIRMED_PARTIAL_EFFECT:
        evaluateForwardRecoveryOrCompensation(intent)
        return

    moveToManualReview(intent)
~~~

Note: **retrying with the same key** may return the cached result, report "in progress", or return the final outcome, depending on the contract. After each attempt, the client must still read status and deduplicate on its side. Never mark a transaction succeeded just because a retried request returned without a network error.

A reliable orchestrator typically persists **business intent**, **attempt ID**, **deadlines**, **retry count**, **last observed state**, **authoritative confirmation source**, and **state-transition history**. State transitions should use concurrency control (such as record versioning or compare-and-set) so webhooks and reconciliation jobs cannot process the same transaction twice concurrently.

## 8. Analyzing Three Outcomes of the Same Incident

### Outcome A — Capture succeeded, response was lost

- 10:00:00 — OMS sends capture instruction with key **pay-ORD-2048-01**.
- 10:00:03 — OMS times out, displays **verifying** status.
- 10:00:04 — PSP confirms the amount was **CAPTURED**.
- 10:00:05 — Payment service receives webhook, queries PSP, and updates to **SUCCEEDED**.
- 10:00:06 — OMS reconciles by **clientOperationId** and records payment as completed.

**Decision:** Reconcile and complete the order; **do not charge a second time and do not refund** unless another business reason requires it. If duplicate webhooks arrive, handle them idempotently so state transitions or completion events do not fire twice.

### Outcome B — Transaction cannot be found immediately after timeout

OMS queries after one second and receives **404**, while the PSP updates its lookup index asynchronously. No contract guarantees that a 404 at this moment means the request was never executed.

**Decision:** Keep **RECONCILING**. If the idempotency contract is still active and budget permits, resend **the same payload with the same key**; simultaneously continue polling on the defined schedule. Without idempotency support, prioritize lookup/reconciliation and do not initiate a new charge. Once thresholds are exceeded, move to **MANUAL_REVIEW** with full evidence.

### Outcome C — Funds were captured, but the order cannot be fulfilled

PSP confirms **CAPTURED**. Afterwards, OMS discovers the order no longer meets fulfillment conditions and cannot proceed validly. The payment capture is a **confirmed effect**; the problem is no longer just the initial request timeout.

**Decision:** If business rules do not allow completing the order otherwise, initiate a **refund/void compensation** with its own ID, duplicate protection, and **COMPENSATION_PENDING** state until PSP confirms the outcome. If the refund call itself times out, query the refund instruction's status before retrying. Transition to **COMPENSATED** only after authoritative confirmation.

These three scenarios show how **the very same initial timeout** can lead to three different decisions. What changes the decision is reconciliation evidence and the state of the business steps.

## 9. Testing and Monitoring to Prevent Recurrence

### 9.1. Key test cases

| Test case | Expected result |
| --- | --- |
| Server succeeds, but response to client is lost | Client locates existing transaction; only one charge occurs |
| Two concurrent requests with the same idempotency key and payload | Does not create two effects; responds according to published state semantics |
| Same key with a different amount | Rejected/flagged as conflict; does not silently reuse wrong result |
| Idempotency key TTL expires | Client does not blindly retry ambiguous transactions; reconciliation path exists |
| Webhook arrives late, duplicated, or out of order | Newer state is not overwritten by older state; no duplicate side effects |
| Status GET temporarily returns 404 due to eventual consistency | Does not conclude FAILED_NO_EFFECT unless contract guarantees it |
| Capture succeeds, order confirmation fails | Recovers validly or compensates exactly once; audit trail preserved |
| Refund instruction times out | Reconciles the refund instruction itself; does not refund twice |
| Retry storm when PSP returns 503/429 | Retries use backoff, jitter, Retry-After, and load/deadline caps |
| Legacy client encounters a new UNKNOWN state | Handles unrecognized state safely rather than defaulting to FAILED |

### 9.2. Operational telemetry to maintain

- **Distributed tracing** across OMS, API gateway, payment service, and workers; attach correlation IDs alongside business IDs.
- **Audit trail** recording command receipt, idempotency application, PSP calls, webhook receipts, reconciliation, compensation, and manual operator actions.
- **Metrics:** timeout rate per endpoint, retries per business intent, reconciliation lag, overdue UNKNOWN transactions, idempotency conflicts, PSP ledger discrepancies, and manual compensations.
- **Alerts** when **RECONCILING/COMPENSATION_PENDING** age exceeds SLOs, cross-system mismatches rise, or duplicate transactions appear.
- **Security:** restrict lookup permissions by merchant/tenant, verify webhook signatures, never log tokens, card numbers, or sensitive personal data; redact per retention policy.

Increasing timeouts can reduce observed errors in some conditions, but **does not fix uncertainty** across asynchronous systems. The lasting solution is providing lookup paths, idempotency, meaningful states, and clear recovery workflows.

## 10. Decision Exercises

**Exercise 1.** A read-only GET querying the product catalog hits a read timeout, with no data mutation per contract. What should be done?

**Hint:** Retry GET with backoff, jitter, deadline, and attempt cap; if errors persist, return service-temporarily-unavailable or serve cached data per policy.

**Exercise 2.** A charge POST without idempotency support times out. An immediate lookup returns 404, and the PSP syncs data slowly. May a new POST be sent?

**Hint:** Not yet. 404 does not prove no transaction exists; reconcile via reference ID, wait for the authoritative source, or escalate to manual review. Initiate a new transaction only after confirming the previous one had no effect and business rules allow it.

**Exercise 3.** Payment is CAPTURED, the order cannot complete, and calling the refund API times out. Describe the next two steps.

**Hint:** Record the compensation request as pending and look up that specific refund transaction using the ID/key already sent. While status remains unclear, reconcile on schedule; retry with the same key only if the contract guarantees idempotency. Never create a new refund with a different key before verifying the prior attempt.

## 11. Incident Review Checklist Before Closing a Ticket

- [ ] Identified the exact operation, timeout timestamp, caller/receiver systems, and **possible business effects**.
- [ ] Linked requests, transactions, and webhooks via stable identifiers; verified the authoritative data source.
- [ ] Did not infer "not executed" solely from a timeout, 504, transient 404, or missing webhook.
- [ ] If retrying, verified method and idempotency, matched payload/key, and applied backoff and limits.
- [ ] If still UNKNOWN, assigned a tracking state, reconciliation schedule, SLA, and manual escalation point.
- [ ] If compensating, confirmed original effects, protected the independent compensation action against duplicates, and verified its outcome.
- [ ] Updated contracts, tests, and monitoring if the incident revealed missing lookup endpoints, states, or recovery paths.

**Rule of thumb for every situation:** **Timeout = unknown outcome** until valid evidence proves otherwise. **Retry** when the same business intent is protected from duplicate side effects; **reconcile** when state is unclear; **compensate** when confirmed effects must be addressed according to business rules.
