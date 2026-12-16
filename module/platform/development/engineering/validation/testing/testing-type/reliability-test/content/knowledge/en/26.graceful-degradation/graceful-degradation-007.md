# Reporting Degraded Status Without False Success

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), a system may continue responding when a dependency fails, a feature is disabled, or data is out of sync. This is controlled degradation. However, if an API or UI reports "success" while a transaction has merely been accepted, an essential step has not completed, or data is in an undetermined state, users and calling systems may make wrong decisions. Clear reporting must accurately reflect the business outcome at the time of response.

This lesson guides how to model business states when a system degrades, distinguish request acceptance from work completion, clearly disclose restricted features and potentially stale data, design safe retries, and verify behavior with fault injection. The focus is keeping responses truthful while the system continues offering fallbacks, asynchronous processing, or partial journeys.

After this lesson, you will be able to:

- Distinguish technical success, request acceptance, and business completion.
- Design states for pending, partially completed, degraded, failed, or unknown transactions.
- Return clear information across APIs, UI, notifications, and events.
- Disclose limitations of fallbacks, stale data, and temporarily unavailable features.
- Define retries, idempotency, polling, and reconciliation to avoid duplicate actions.
- Measure actual completion rates instead of merely counting successful HTTP responses.
- Build test scenarios for failing dependencies, queues, or processing pipelines.

## 1. Why False Success Reporting Is a Reliability Risk

A system can still answer requests even when it has not achieved the user's requested goal. For example:

- An ordering API returns HTTP 200 right after recording a request, before any order is actually created.
- The payment gateway times out; the system does not know if the provider charged the card, yet the UI still displays "Payment successful."
- Search returns stale cached data without displaying when it was updated.
- Notification service is unavailable; the order was recorded, yet the UI states "Order and confirmation email sent successfully."
- A multi-step workflow finishes the first step but fails later; the response displays generic success.

These situations distort expectations and trigger secondary consequences. Users try paying again, creating duplicate transactions; operations staff assume an order is complete; callers skip status checks; or dashboards show high success rates while real business outcomes drop.

In reliability testing, evaluate two aspects independently:

1. **Service continuity:** does the system still accept requests, return data, or provide alternative functionality?
2. **Status accuracy:** does the response truthfully state what completed, what is pending, and what cannot yet be verified?

A system can degrade and remain reliable if it reports accurately and protects data. Conversely, a system returning HTTP 2xx while misreporting business outcomes can pose greater risk than a clearly reported error.

## 2. Distinguishing Technical Success from Business Success

A successful HTTP response only describes the outcome of a request at one communication layer. It does not automatically prove the entire business goal finished.

Distinguish these milestones:

- **Request received:** the system received the request.
- **Accepted:** the system accepted processing responsibility, potentially returning an ID for tracking.
- **Processing:** work is currently executing.
- **Committed:** core changes were durably recorded per business rules.
- **Completed:** all completion conditions have been met.
- **Partially completed:** some parts finished while others are missing or failed.
- **Unknown:** final outcome has not been verified, such as losing connection after sending a command to a dependency.
- **Failed:** the system confirmed work did not complete and will no longer continue automatically along the current flow.

For instance, when a user places an order, the API receiving the request does not mean the order was created. Recording the order may be the core outcome; sending email, updating recommendations, or syncing search indexes may be deferred secondary steps. Responses must state clearly whether the order was created or is merely pending, and whether secondary steps are delayed.

| Milestone | What the system knows | Appropriate phrasing |
|---|---|---|
| Request reached gateway | Request received at transport layer | "Request received" |
| Durable task created | Work has a tracking ID and will process later | "Request is pending processing" |
| Order persisted | Order exists and is queryable | "Order placed successfully" |
| Order persisted but notification failed | Core outcome complete, secondary step pending | "Order created; confirmation notification is delayed" |
| Payment timed out, not yet reconciled | Unknown whether provider processed | "Payment outcome undetermined; please check status before retrying" |
| Confirmed workflow failure | Not completed per policy | "Unable to complete request" |

Never use a single boolean `success` flag across all layers. Transport status, job status, business status, and secondary step statuses must be separated.

## 3. Building an Explicit Business State Model

Before writing messages, define the states the system can occupy and their transition rules. States must be meaningful to users and verifiable from durable data.

A reference model:

| State | Meaning | Appropriate action |
|---|---|---|
| `ACCEPTED` | Request persisted for processing | Return operation ID and lookup instructions |
| `IN_PROGRESS` | Work currently executing | Show processing; do not ask to resubmit |
| `SUCCEEDED` | Core completion criteria met | Display outcome and reference ID |
| `SUCCEEDED_WITH_DEGRADATION` | Core outcome met; a secondary feature is degraded | Clarify what completed and what is delayed |
| `PARTIALLY_COMPLETED` | Some steps completed, others did not | List completed parts, pending parts, and next step |
| `FAILED` | Confirmed request did not complete | Provide actionable error and how to retry if safe |
| `UNKNOWN` | Final outcome not yet determined | Require status lookup or reconciliation; avoid resubmitting |
| `RECONCILIATION_REQUIRED` | Requires data or dependency reconciliation before confirmation | Keep inconclusive status and route to verification flow |

Depending on the product, states may be merged or split. What matters is eliminating ambiguity between "received," "processed," and "completed."

### 3.1 State Transition Model

An asynchronous flow might progress as follows:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> IN_PROGRESS
    IN_PROGRESS --> SUCCEEDED
    IN_PROGRESS --> SUCCEEDED_WITH_DEGRADATION
    IN_PROGRESS --> PARTIALLY_COMPLETED
    IN_PROGRESS --> FAILED
    IN_PROGRESS --> UNKNOWN
    UNKNOWN --> RECONCILIATION_REQUIRED
    RECONCILIATION_REQUIRED --> SUCCEEDED
    RECONCILIATION_REQUIRED --> FAILED
    RECONCILIATION_REQUIRED --> UNKNOWN
    PARTIALLY_COMPLETED --> IN_PROGRESS
    PARTIALLY_COMPLETED --> SUCCEEDED
~~~

Not every state can transition directly to every other state. For example, a transaction confirmed as succeeded must not revert to `FAILED` simply because a post-order email failed to send. Core transaction state and secondary task state need separate lifecycles.

### 3.2 Defining Completion Conditions

Each journey needs concrete completion criteria. For an order, this may require:

- order ID persisted durably;
- order status queryable;
- payment outcome determined per policy;
- inventory quantity reserved or deducted properly;
- all other mandatory steps completed.

Sending a confirmation email may be a secondary step depending on product commitments. If this step fails, the order can still be confirmed as succeeded, yet the response must clarify the notification has not been sent.

For a payment flow, success criteria may require confirmation from the provider or a definitively recorded transaction state. If the request times out and the system does not know whether the provider executed the transaction, the state must be `UNKNOWN` or `RECONCILIATION_REQUIRED`, never automatically `FAILED` or `SUCCEEDED`.

### 3.3 Separating Primary and Secondary Statuses

A business object can carry an overall status alongside per-step statuses. Example:

| Order component | Status |
|---|---|
| Order persistence | `SUCCEEDED` |
| Payment | `SUCCEEDED` |
| Inventory hold | `SUCCEEDED` |
| Email delivery | `PENDING` |
| Search index update | `DELAYED` |

Overall status can be `SUCCEEDED_WITH_DEGRADATION` if product rules define email and search indexing as secondary steps. If a mandatory step has not finished, never assign a final succeeded status.

## 4. Designing Truthful API Responses

APIs must return both communication-level details and business state. Callers need to know whether a request was merely accepted or completed, and whether to retry or look up status first.

### 4.1 Choosing Appropriate HTTP Status Codes

Common principles:

- **200 OK:** request was processed and the response reflects current outcome. Use success messaging only if corresponding business conditions truly hold.
- **201 Created:** a new resource was created. Responses should include an identifier and lookup link.
- **202 Accepted:** request was accepted for async processing; does not assert work is completed.
- **4xx:** client request or conditions unmet, such as invalid inputs or forbidden actions.
- **503 Service Unavailable:** service temporarily cannot process the request; may include `Retry-After` if an appropriate wait time can be estimated.
- **504 Gateway Timeout:** gateway or proxy did not receive a timely response from upstream. Timeout alone does not prove the upstream operation did not happen.

HTTP codes must reflect request semantics at the API layer. For work durably persisted and awaiting processing, `202` is usually more accurate than returning `200` saying "completed." If an order resource was created, `201` can be appropriate even if a secondary step like email remains pending. The body must clearly state the secondary step's status.

Do not use `206 Partial Content` to represent a partially completed business workflow. `206` has HTTP range-request semantics. For partial business outcomes, represent status in an appropriate response schema.

### 4.2 Stateful Response Schema

A response should follow a stable structure, such as:

~~~json
{
  "operation_id": "op-73b2",
  "business_status": "SUCCEEDED_WITH_DEGRADATION",
  "outcome": {
    "order_id": "ord-2048",
    "order_created": true
  },
  "degradation": {
    "active": true,
    "features": [
      {
        "name": "email_confirmation",
        "status": "PENDING",
        "message": "Confirmation email is being retried."
      }
    ]
  },
  "next_action": {
    "type": "NONE",
    "status_url": "/operations/op-73b2"
  },
  "updated_at": "2026-12-10T04:15:00Z"
}
~~~

This is an illustrative example. Field and status names must be consistent across actual APIs. A good schema distinguishes:

- operation and business resource identifiers;
- current business status;
- confirmed outcomes;
- degraded or incomplete parts;
- next action the client is permitted to take;
- update timestamp and correlation ID;
- retry eligibility or wait time if applicable.

Never include sensitive internal information such as hostnames, stack traces, secrets, or security details in user-facing messages. Full diagnostic details belong in access-controlled logs and traces.

### 4.3 Unknown-Outcome Cases

Timeouts are critical scenarios. A client not receiving a response does not mean the server did not execute the operation. The server may have sent the payment request, the provider processed it, and the response dropped on the return path.

Responses or status lookups must reflect this:

~~~json
{
  "operation_id": "op-91c4",
  "business_status": "UNKNOWN",
  "outcome": {
    "payment_status": "PENDING_RECONCILIATION"
  },
  "message": "Payment outcome could not be determined.",
  "next_action": {
    "type": "CHECK_STATUS",
    "status_url": "/operations/op-91c4",
    "do_not_resubmit": true
  }
}
~~~

Crucially, never instruct clients to resubmit payment as a new request when the prior outcome is unclear. Clients should query the operation ID or reuse the same idempotency key per API contract.

## 5. Reporting Degradation in the User Interface

User-facing messages must answer three questions:

1. What has completed?
2. What is restricted, delayed, or undetermined?
3. What should the user do next?

Messages should be concise, truthful, and actionable. Avoid generic success banners for workflows that only partially finished.

| Situation | Recommended message | Next action |
|---|---|---|
| Order created, email pending | "Your order has been created. Confirmation email is delayed; you can view your order in your account." | View order; do not reorder |
| Payment undetermined | "Payment outcome could not be determined. Please check transaction status before trying again." | Check status |
| Stale search data | "Results may not reflect the latest updates." | Refresh or open source record |
| Secondary feature paused | "Recommendations are currently unavailable; you can still continue placing your order." | Continue main flow |
| Request processing | "Your request has been received and is being processed." | Track request ID |
| Partial workflow failure | "Document uploaded, but verification step is not yet complete." | Wait for check or view status |

### 5.1 Stating Degradation Scope Clearly

Avoid displaying only "The system is experiencing issues" when users can still perform certain functions. Clarify which features are impacted and which still work.

Examples:

- "History lookup is working normally. New reports may update slowly."
- "You can place orders. Email notifications are currently delayed."
- "This view is showing data updated at 14:30."
- "Unable to confirm payment right now. Your order is not yet confirmed; please check status before trying again."

Claims about "still-working features" must also be verified. Never encourage users to continue a flow if it could produce irreconcilable transactions.

### 5.2 Labeling Stale or Alternative Data

When serving data from caches, slow replicas, or older snapshots, disclose data freshness whenever it affects decisions.

Provide where relevant:

- last updated timestamp;
- a "data may not be up to date" label;
- active data source;
- synchronization status;
- a way to refresh or open the primary record.

Fallback with stale data can preserve read experiences, yet must never be presented as real-time data. For sensitive actions like balances, inventory, or payment status, clarify whether stale data is allowed for decisions or displayed strictly for reference.

### 5.3 Never Mask Incomplete Steps

Multi-step workflows should display per-part progress if users need visibility. For example, if file upload succeeded while security scanning is still pending, do not state "File ready to use." State "File uploaded; scanning before granting access."

Messages must update when actual state changes. Never leave a "Processing" label stuck indefinitely after a task failed or moved to a manual intervention queue.

## 6. Safe Retries and Avoiding Duplicate Side Effects

Inaccurate status reporting commonly triggers unsafe retries. When clients cannot tell whether an operation happened, resending can create duplicate records or effects.

### 6.1 Idempotency Keys

Idempotency keys identify resubmissions of the same logical operation. The server stores the key alongside the operation's result or status. Upon receiving the same key again, it returns the stored status or current result rather than executing new side effects.

An API contract should stipulate:

- clients generate and send keys for mutating operations;
- keys are scoped appropriately to the user or resource;
- servers persist keys durably for a defined retention period;
- identical key and payload are treated as the same operation;
- identical key with a different payload is rejected or handled by explicit rules;
- key retention outlasts necessary retry and reconciliation windows.

Idempotency does not mean every failure can be retried immediately. If status is `UNKNOWN`, the system needs to look up or continue the same operation before allowing a new one.

### 6.2 Retry-After and Backoff

When rejecting temporarily, provide `Retry-After` if an appropriate wait time is known. Clients should apply exponential backoff and jitter to avoid synchronized retry waves.

Distinguish:

- **Safe retry:** idempotent operations or server can identify the same operation.
- **Conditional retry:** requires status lookup or reconciliation first.
- **Do not retry:** invalid input, access denied, or business conditions requiring user correction.
- **Retry after wait:** dependency overloaded or circuit breaker open.

Avoid infinite retries. Cap attempts, total duration, and retry budgets; flag when manual intervention is needed.

### 6.3 Polling and Callbacks

For async tasks, clients can poll the operation ID or receive callbacks/webhooks on state changes. The API must define:

- status URL and access permissions;
- minimum polling interval or `Retry-After`;
- terminal states versus resumable states;
- operation record retention duration;
- callback authentication and deduplication;
- how clients handle delayed or out-of-order callbacks.

Never return `202` and leave clients with no way to check whether work succeeded or failed. Operation status must be durably persisted and queryable.

## 7. Handling Degradation in Multi-Step Workflows

A multi-step journey can yield varied outcomes. Identify which steps are mandatory, deferrable, compensable, or require reconciliation.

Example order creation flow:

1. Validate inputs and inventory.
2. Persist order in pending state.
3. Submit payment request.
4. Confirm payment result.
5. Transition order to confirmed state.
6. Emit event to send notifications and update secondary systems.

If step 3 times out, payment status may be `UNKNOWN`. The order must not appear as confirmed. The system can hold the order pending reconciliation and query the provider by transaction ID.

If step 4 succeeds yet step 6 fails, the order can already be confirmed. Messaging must state the order was created while notifications or secondary updates are pending. Never flip the order status to `FAILED` merely because a secondary task failed.

### 7.1 Sagas and Compensation

In distributed workflows, sagas execute local steps and apply compensation when rolling back. Responses should reflect saga status:

- awaiting next step;
- step failed and compensation running;
- compensation completed;
- compensation failed and reconciliation required;
- entire workflow completed.

Never claim a refund is complete simply because a refund request was sent. Confirm refund only when status is recorded per agreed criteria. If the provider has not responded, use a pending status.

### 7.2 Conditional Partial Success

An outcome may only be called partially successful when the system identifies exactly which parts finished and which did not. For example, a batch import of 100 records has 97 valid and 3 rejected. The response should report exact counts and provide lookup details for errors.

If the system does not know whether a record committed due to a timeout, do not count it as confirmed success or confirmed failure. Place it in unknown status and reconcile.

## 8. Measuring Status and Reporting in SLIs/SLOs

To prevent dashboards from reporting false success, SLIs must measure final business outcomes and distinguish intermediate states.

Useful metrics:

| Metric | How to measure | Meaning |
|---|---|---|
| Business completion rate | Operations reaching completed state / valid operations | Actual goal attainment rate |
| Accepted-to-completed latency | Duration from `ACCEPTED` to terminal state | Async processing delay |
| Unknown outcome rate | Operations in `UNKNOWN` / total operations | Extent of undetermined outcomes |
| Partial completion rate | Partially completed operations / total operations | Frequency of degraded workflows |
| Degradation duration | Time a capability spends in degraded mode | Longevity of degradation |
| Reconciliation backlog | Operations needing reconciliation and max age | Risk of unresolved transactions |
| False-success rate | Responses claiming success without meeting business criteria / total success responses | Severity of status distortion |
| Duplicate side-effect rate | Duplicate effects after retry or replay | Effectiveness of idempotency and event handling |

SLOs can target completion rates, processing latency, or status reporting timeliness. Illustrative examples:

- At least 99.9% of valid order requests reach confirmed status or receive clear unknown-status disclosure within the measurement window.
- 95% of accepted tasks reach a terminal state within 30 seconds.
- Zero `SUCCEEDED` responses emitted without verified business completion conditions.
- `UNKNOWN` operations enter reconciliation within a defined time limit.

Numbers must derive from product needs and real capacity. An SLO measuring only HTTP 2xx ratios encourages premature success responses. Classify responses and measure outcomes by business definitions.

## 9. Observing and Alerting on Degraded Statuses

Metrics, logs, and traces must correlate user-facing responses with final outcomes.

Minimum fields to record:

- operation ID, business transaction ID, and trace ID;
- status before and after each step;
- timestamps for acceptance, commit, completion, and reconciliation;
- dependency and step currently waiting;
- fallback used and fallback data timestamp;
- retry count, idempotency key reference, and retry outcome;
- rejection reason or trigger for `UNKNOWN` status;
- status message delivered to the client.

Alerts should focus on consequential states:

- rising `UNKNOWN` rate;
- reconciliation backlog or unresolved transaction age exceeding thresholds;
- success responses mismatching actual resource state;
- rising partial completion rate;
- fallback data becoming overly stale;
- delayed callbacks or notifications;
- rising retries producing duplicate side effects.

Never log secret idempotency keys, tokens, or sensitive personal data. Log a fingerprint or designed reference ID for safe traceability.

## 10. Designing Test Scenarios Under Degradation

Each scenario requires a hypothesis, fault, expected status, expected message, client action, and evidence. Verify both server side and user side.

| Scenario | Fault/condition | Correct status | What to verify |
|---|---|---|---|
| Slow dependency | Payment gateway timeout | `UNKNOWN` or `PENDING_RECONCILIATION` | Do not report payment succeeded/failed while unknown |
| Email failure | Email provider unavailable | Order `SUCCEEDED`, email `PENDING`/`DELAYED` | Message states order created and email delayed |
| Slow search index | Consumer backlog grows | Search data `DELAYED` | Display data timestamp; do not claim real-time |
| Queue full | Workers cannot keep up | `ACCEPTED` only if durably saved; otherwise `REJECTED` | Never return accepted if request was not persisted |
| Partial batch error | Some records valid, others rejected | `PARTIALLY_COMPLETED` | State counts and per-group details |
| Lost response after commit | Server committed, response dropped | Querying same operation ID yields `SUCCEEDED` | Retries create no duplicate transaction |
| Slow compensation | Saga step failed, rollback running | `COMPENSATING` or `RECONCILIATION_REQUIRED` | Do not claim full rollback before confirmation |
| Stale cache | Primary source unreachable | `DEGRADED` with freshness metadata | Users know data is not latest |
| Post-incident restore | Part of data needs reconciliation | `UNKNOWN`/`RECONCILIATION_REQUIRED` | Do not reopen journey with assumed state |

### 10.1 Testing Asynchronous Responses

1. Submit a valid request.
2. Slow down workers so work does not finish immediately.
3. Verify the API returns `ACCEPTED`/202 and an operation ID.
4. Check the body does not prematurely use words like "completed" or "succeeded."
5. Poll operation status while waiting.
6. Allow workers to succeed or fail.
7. Verify final status updates and clients receive the new information.

### 10.2 Testing Timeouts After Dependency May Have Executed

1. Submit an operation with an idempotency key.
2. Let the dependency execute the side effect while dropping the return response.
3. Verify the server moves to `UNKNOWN` or `RECONCILIATION_REQUIRED`.
4. Resubmit the same operation or query status.
5. Reconcile with the dependency using the transaction reference.
6. Verify no second side effect occurred and final status reflects the true outcome.

### 10.3 Testing Fallbacks and Stale Data

1. Record source data timestamp/version.
2. Make the primary source unavailable.
3. Let the system return fallback if policy allows.
4. Verify responses carry a degraded indicator and data timestamp.
5. Check whether writes or critical decisions are blocked if stale data is unsafe.
6. Restore the primary source and verify data syncs back.

### 10.4 Testing Partial Completion

1. Create a batch containing multiple items with mixed outcomes.
2. Make one group succeed and another fail cleanly.
3. Verify the response lists accurate counts, IDs, and per-group statuses.
4. Retry failed items idempotently.
5. Reconcile that succeeded items were not reprocessed.
6. Verify the batch transitions to completed only when all mandatory criteria pass.

## 11. End-to-End Example: Order Created While Payment Remains Unclear

Suppose a user confirms an order. The Order API records the request, generates an operation ID, and calls the payment gateway. The gateway may have processed the transaction, yet the response timed out.

**Inappropriate response:** "Payment successful" or "Payment failed, please try again." Both assert unverified facts.

**Appropriate response:** "Payment request was sent, but the outcome has not been determined yet. Your transaction ID is TX-2048. Please check status before trying again."

Processing flow:

1. Server stores operation and idempotency key.
2. Server calls the provider with an external reference.
3. Request times out; server saves `UNKNOWN` status.
4. API returns operation ID and lookup URL, without reporting success.
5. Reconciliation worker queries provider status or receives a verified callback.
6. If provider confirms payment, server updates to `SUCCEEDED` and confirms the order per rules.
7. If provider confirms non-payment, server updates to `FAILED` or permits retry per policy.
8. If still unverifiable, keep `UNKNOWN` and clearly report active reconciliation.

Required evidence: operation ID, idempotency reference, external transaction ID, timeout logs, callbacks or query results, before/after database states, and payment effect count. Verify one timeout never leads to two charges.

## 12. Evaluation Criteria

A test for degraded-status reporting passes only when content and states match actual data.

| Criterion | Pass condition |
|---|---|
| Accuracy | No completion claim when business criteria are unmet |
| Completeness | Completed parts, pending parts, failures, and limits are explicitly stated |
| Consistency | API, UI, events, and operation status do not contradict one another |
| Actionability | Users know when to look up, wait, retry, or contact support |
| Safe retry | Idempotency and `UNKNOWN` state prevent duplicate effects |
| Fallback data | Includes freshness/version and usage limits |
| Traceability | Includes operation ID, traces, and state timeline |
| Measurement | SLIs track business outcomes and false-success rates |
| Recovery | Degraded status updates once dependencies recover |
| Reconciliation | Unknown transactions resolve per policy with evidence |

A test fails if a response claims `SUCCEEDED` when the business record does not exist, payment status is undetermined, or a mandatory step remains incomplete. It also fails if the UI presents fallback data as live data without disclosing limits.

## 13. Common Mistakes

- **Treating HTTP 200 as proof of business success:** HTTP codes describe transport outcomes. Measure and return business status separately.
- **Returning 202 without an operation ID:** clients cannot track progress. Provide an ID and status endpoint.
- **Treating timeouts as guaranteed failure:** upstream may have executed side effects. Use `UNKNOWN` and reconciliation.
- **Using one success boolean for an entire flow:** secondary step failures distort primary transaction status. Separate per-step statuses.
- **Serving fallback without noting stale data:** users may decide based on outdated facts. Display freshness and source.
- **Allowing immediate retries when outcome is unknown:** can create duplicate transactions. Look up first or reuse the same idempotency key.
- **Leaving "processing" messages indefinitely:** users cannot tell if work failed or needs action. Set business timeouts and terminal/reconciliation states.
- **Returning partial success without details:** clients do not know which items finished. Provide item-level statuses and references.
- **API and UI using diverging definitions:** dashboards or clients interpret the same operation differently. Share one state model and unified schema.
- **Checking only wording:** messages can sound plausible yet mismatch real data. Test durable state, events, and side effects.

## 14. Completion Checklist

Before concluding the system reports degraded status accurately, confirm:

- [ ] Completion criteria clearly defined for each critical journey.
- [ ] `accepted`, `in progress`, `succeeded`, `partial`, `failed`, and `unknown` separated.
- [ ] Primary transaction status separated from secondary task status.
- [ ] API separates request acceptance from completion and returns operation IDs when needed.
- [ ] UI states what finished, what is limited, and next actions.
- [ ] Fallback data carries freshness/version labels and usage limits.
- [ ] Timeouts after calling a dependency are not automatically treated as failure or success.
- [ ] Retries enforce idempotency, backoff, and status-lookup rules.
- [ ] Partial completion lists finished and remaining parts.
- [ ] SLIs measure business completion, unknown outcomes, and false-success rates.
- [ ] API, UI, events, and logs hold consistent state with matching correlation IDs.
- [ ] Tested dependency timeouts, queue backlogs, lost post-commit responses, fallbacks, and reconciliation.
- [ ] Evidence confirms zero duplicated transactions or side effects.
- [ ] Reports state clear limitations and remediation actions.

## Conclusion

Reliable degradation reporting must reflect business state verified by the system. Separating received requests, in-progress work, completed outcomes, partial success, and unknown outcomes empowers both users and calling systems to take safe actions. When APIs, UI, and events share one state model—backed by operation IDs, idempotency, reconciliation, and outcome-based SLIs—a system can continue serving under degradation without reporting false success.
