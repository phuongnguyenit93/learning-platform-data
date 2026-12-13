# Webhook response handling

## 1. HTTP responses are part of the delivery contract

A webhook is a mechanism where one system proactively sends an HTTP request to notify of an event or transfer a request to another system. **Webhook response handling** involves two sides:

- The receiver decides when to return a response and what that response confirms.
- The sender decides whether to record completion, retry, stop, or reconcile based on the response and connection status.

If the two sides interpret "success" differently, a response can drop events or trigger duplicate effects. For example, the receiver returns 200 before durably persisting the message and the process crashes; the sender stops retrying, yet the order is never processed. Conversely, the receiver commits a refund but the response is lost; the sender retries and could trigger the refund again if the receiver lacks idempotency.

In business logic security, response handling must preserve invariants such as never marking an order paid without evidence, never skipping approval steps, never repeating financial effects, and never granting privileges from untrusted response content.

This lesson uses HTTP status codes and event names as design examples. Actual retry rules, success codes, and response bodies must follow the integration partner's contract; no single rule applies as-is to all webhook providers.

## 2. Distinguishing three categories of outcomes

| Outcome layer | Question | Example |
| --- | --- | --- |
| HTTP transport | Did the sender receive a valid response? | Was there a status line or a timeout? |
| Webhook intake | Did the receiver accept and persist the event per contract? | Inbox and processing job committed |
| Business | Did the requested effect occur? | Order transitioned state, funds recorded |

A 2xx may confirm only durable intake if the endpoint processes asynchronously. It does not automatically prove all business effects have completed.

A timeout only indicates the sender did not receive an outcome in time. It does not prove the receiver never processed the request. A 5xx also does not guarantee "no effect occurred": an error can happen after commit while constructing the response.

### 2.1. Defining ACK clearly

In this lesson, an ACK is the response the sender treats as confirming delivery under the contract. This is an application-level term, not a guarantee that HTTP and the database share one transaction.

Two common models exist:

1. **Synchronous processing:** return ACK after business effects and required evidence have committed.
2. **Asynchronous intake:** return ACK after the event and processing job have been durably persisted; the receiving system takes responsibility for internal retries.

Do not mix the two models operationally. If the receiver chooses early ACK after durable persistence, subsequent worker failures cannot be solved by assuming the sender will automatically redeliver.

### 2.2. HTTP success does not grant extra authority

The sender must not allow an arbitrary response to expand the endpoint's authority. For instance, if a webhook only notifies "order created", a response body `{"refund": true}` is not grounds to automatically issue a refund.

If the product genuinely needs a two-way protocol or synchronous partner decisions, build a dedicated contract, authentication, schema, authorization, and state machine for it. Do not silently turn response bodies into administrative commands.

## 3. Invariants to preserve

| Invariant | Design implication |
| --- | --- |
| Never ACK work not durably assumed | Return success only after the corresponding commit point |
| Never use HTTP status in place of business evidence | Payment/refund states have their own backing evidence |
| Same event must not cause duplicate effects | Stable event ID, inbox, and operation constraints |
| Timeouts must not be treated as unexecuted | Retry with the same identifier or reconcile per contract |
| Responses must not expand sender/receiver authority | Use only explicitly allowed fields and behaviors |
| Tenant and resources are always cross-checked | Do not trust object IDs solely because the request signature is valid |
| Replays must not bypass approvals or state | Re-apply required checks before any new effect |
| ACKed work is not lost on process crash | Durable queue/outbox and recovery workflow |
| Verifiable outcome classification | Separate intake, effect, retry, and indeterminate states |

These invariants must hold when two deliveries arrive together, responses are lost, endpoints return abnormal content, or operators trigger manual replays.

## 4. Receiver: determining when success may be returned

### 4.1. ACK after synchronous processing

Illustrative flow:

~~~text
Receive request within size limit.
Verify source and content per contract.
Validate schema, tenant, object, and business conditions.
Open transaction for the effect:
  deduplicate;
  update data;
  record outcome and audit/outbox.
COMMIT.
Return success response.
~~~

This model fits when processing is brief enough for integration timeouts. Do not keep requests open indefinitely across uncontrolled network calls.

If the transaction rolls back, do not return success meaning "business logic completed". If the commit outcome is unknown due to a lost database connection, resolve via the same operation ID when retrying rather than minting a new operation.

### 4.2. ACK after asynchronous intake

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant E as Webhook endpoint
    participant DB as Database
    participant W as Worker

    S->>E: Event with stable identifier
    E->>E: Limits, source verification, schema check
    E->>DB: BEGIN, write inbox and durable job
    E->>DB: COMMIT
    DB-->>E: Committed
    E-->>S: ACK per contract
    W->>DB: Read committed job
    W->>DB: Check business rules, apply effect, write outcome/audit
~~~

Durable storage must contain enough to recover processing, including necessary content or a suitably retrievable reference and verified context. An ID pointing to data sitting only in memory does not satisfy this.

You may write the inbox and processing outbox in the same transaction and then relay to a queue. Do not commit the inbox and publish separately without a recovery mechanism if the process dies between the two steps.

### 4.3. Ways of ACKing too early

~~~text
Put request into an in-RAM list -> return 200.
Start a background thread -> return 200.
Write log "received" -> return 200.
Send to queue without knowing if durably persisted -> return 200.
~~~

The above are insufficient if the ACK contract requires durable intake. When the process crashes, the sender may have stopped retrying while no work remains persisted for processing.

A 200 response with body `{"error": "database unavailable"}` also easily drops data if the sender checks only the status code for success. Status and body must express one consistent contract.

## 5. Receiver: choosing status per actual state and contract

| Scenario | Illustrative response direction | Condition to maintain |
| --- | --- | --- |
| Valid event, durably accepted | 200, 202, or 204 if sender accepts it | Do not imply business processing finished if only enqueued |
| Synchronous effect committed | Success code per contract | No mandatory step remains unaccounted for |
| Duplicate of durably accepted event | ACK matching contract | Do not re-execute effect or create duplicate jobs |
| Invalid source/signature | Auth error response per contract, typically 401/403 | No business effects and no secret leaks |
| Invalid body or missing required fields | Input error, possibly 400/422 | Do not record as processed successfully |
| Same event ID with conflicting content | Conflict error, possibly 409 | Do not use old outcome to legitimize new content |
| Unable to persist durably due to transient error | Transient error such as 503 per contract | Do not ACK work not assumed |
| Out of capacity for more work | Reject per load policy, possibly 429/503 | Retry bounds and wait times must coordinate |
| Valid event not among types requiring processing | May ACK and explicitly mark ignored if contract allows | Do not equate with schema errors or dropped required events |
| Durably accepted but later rejected by business logic | ACK only confirms intake; persist business outcome separately | Worker and operational workflows handle follow-up |

Codes in this table do not dictate the sender's retry schedule. Some senders retry any non-success response, others classify differently; the endpoint must follow the actual contract and monitor repeated errors.

### 5.1. In-progress duplicates have two distinct cases

**Durable receipt already exists and a worker is running:** may ACK the duplicate if the contract is asynchronous intake. Processing responsibility already belongs to the receiving system.

**Another request holds an uncommitted transaction for the receipt:** there is no basis yet to confirm durable intake. Wait briefly and read the committed outcome, or return a transient error per design. Do not merely check an in-RAM flag and return success.

If a unique constraint reports contention, handle the transaction cleanly, read the committed state, and verify content matches. Do not catch every unique error and blindly return 200.

### 5.2. Do not silently turn permanent errors into success

Returning 200 to "stop getting retried" can hide events needing attention. If intentionally accepting a faulty event for quarantine, durably persist it or necessary evidence and record the quarantine state explicitly.

For unauthenticated requests, do not treat them as accepted business events. A separate security event may be logged, but avoid unbounded storage of externally supplied data.

Validly authenticated yet irrelevant events may be ignored per defined contract. This differs from swallowing parser errors or dropping a new event type that the business still needs.

### 5.3. Response bodies should be small and low-disclosure

An illustrative response for asynchronous intake:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "eventId": "event-781",
  "receiptStatus": "accepted"
}
~~~

`accepted` here means durably accepted for intake, not that funds settled or orders shipped. If the integration needs no body, do not add sensitive data just for debugging convenience.

Error responses must not return stack traces, signing secrets, internal configuration, account data, or out-of-scope resource details. If an investigation reference code is needed, return an opaque reference and store detailed reasons in access-controlled audit storage.

## 6. Java pseudocode for an asynchronous intake endpoint

The following example places the inbox and processing outbox in the same database. Verification uses the exact request content per webhook contract; cryptographic details depend on the integration.

~~~java
HttpResponse receiveWebhook(
        RawHttpRequest request,
        TrustedEndpointConfiguration endpoint) {

    RawBody body = request.readBodyWithinLimit(endpoint.maxBodyBytes());

    VerifiedWebhook verified = verifier.verify(
            endpoint,
            request.allowedVerificationHeaders(),
            body);

    SupportedEvent event = schemas.parseVerified(verified);

    // Tenant is bound to the verified endpoint/source,
    // then cross-checked with resources rather than taken solely from payload.
    TrustedReceiptContext context = receiptPolicy.bind(
            endpoint, verified, event);

    ReceiptResult result = database.transaction(tx -> {
        ReceiptClaim claim = inbox.claimOrLoad(
                tx,
                context.sourceNamespace(),
                event.eventId(),
                fingerprintOfCanonicalEvent(event));

        if (claim.alreadyAccepted()) {
            claim.requireSameFingerprint(
                    fingerprintOfCanonicalEvent(event));
            return ReceiptResult.previouslyAccepted(claim.receiptId());
        }

        receiptPolicy.requireAdmissible(tx, context, event);

        StoredReceipt receipt = inbox.accept(
                tx, claim, context, event.requiredProcessingData());

        processingOutbox.append(
                tx, ProcessWebhook.from(receipt));

        auditOutbox.append(
                tx, WebhookAccepted.from(receipt, context));

        return ReceiptResult.accepted(receipt.id());
    });

    // transaction() returns success only after commit.
    return responseContract.accepted(result);
}
~~~

Conditions of this pseudocode:

1. Parsed content is the verified content. Do not verify one byte buffer and then process another transformed version.
2. Namespace and event ID must be scoped per source contract; bare IDs can collide across accounts or environments.
3. Fingerprints bind to the content needing comparison under a stable rule. Do not include signatures or delivery timestamps that legitimately vary per delivery if they are not part of event content identity.
4. The inbox has a unique constraint and explicit concurrency handling. Storage errors are not caught generically and turned into success.
5. Receipts store enough context for workers to continue after restart. Sensitive data is retained only as needed, with appropriate access controls and retention limits.
6. `requireAdmissible` checks intake eligibility, not all effect-creation preconditions. Workers must still verify business state, permissions, and required invariants.
7. Processing outbox and audit/outbox commit alongside the receipt. Relays may redeliver, so consumers still need deduplication.
8. The duplicate branch ACKs only when the prior receipt was genuinely durably accepted and content matches.

HTTP exception mapping sits outside the pseudocode: authentication errors, conflicts, and transient errors need contract-specific responses. A `catch (Exception) { return ok(); }` block would break these guarantees.

## 7. Sender: interpreting responses via an explicit contract

### 7.1. Illustrative handling matrix

| Sender observation | Handling to define | What must not be inferred |
| --- | --- | --- |
| Contract-accepted success status | Record ACK; verify body if contract requires | All business work on receiver completed |
| Success status but invalid required body | Protocol error; retry/reconcile per contract | Assume success or unexecuted |
| 400/422 due to unaccepted data | Usually requires root-cause fix or manual handling per contract | All receivers stop retrying identically |
| 401/403 | Check configuration/permissions/signature, cap retries | Automatically drop auth or escalate to stronger credentials |
| 404/410 | Follow missing/retired endpoint policy | Delete all history or auto-switch to another URL |
| 409 | Interpret per agreed code and meaning | Every 409 is a successful duplicate |
| 429 | Schedule per rate limits and contract | May retry immediately without bounds |
| 5xx | May retry if safe and permitted by policy | Receiver definitely caused no effect |
| 3xx | Handle per controlled redirect policy | New URL is automatically as trusted as old endpoint |
| Timeout/reset/lost response | Record indeterminate outcome; retry with same ID or reconcile | No effect occurred on receiver |

This table is a design framework. A specific integration may specify differently, yet it must be consistent and tested.

If the receiver uses 200 to confirm intake, do not require it to return extra out-of-contract business results. If the contract uses status only, an arbitrary body must not redefine the status's meaning via an endpoint-invented rule.

### 7.2. Do not use one success flag for all states

The sender can store separately:

~~~text
delivery_state: ACKNOWLEDGED
remote_receipt_state: ACCEPTED if provided by contract
remote_business_state: UNKNOWN if no separate evidence exists
last_http_status: 200
~~~

An ACKed delivery can still result in a valid business rejection. When final outcomes are needed, use a lookup API, outcome event, or authenticated reconciliation mechanism.

Conversely, `delivery_state: RETRY_WAIT` does not prove receiver business logic has not completed. It only describes delivery orchestration based on current data.

### 7.3. Response bodies are untrusted data

Even a configured endpoint may return faulty content, be compromised, or be altered by proxies. The sender must:

- Bound bytes read, read duration, and decompressed size if applicable.
- Parse only supported content types/schemas when truly needed.
- Verify event/receipt references required by contract rather than trusting an arbitrary `success` string.
- Never execute scripts, classes, templates, or commands from the body.
- Never use the body to change tenant, amount, recipient, or business authority.
- Never log raw bodies verbatim or render them as safe HTML.

If retaining part of a response for diagnostics, use bounded excerpts, data minimization, and proper output escaping. A digest can assist response comparison, though it does not replace content needed for explanation or source validation.

### 7.4. Redirects must be controlled

Do not blindly follow all redirects of webhooks carrying credentials or sensitive data. The new URL could point outside the registered destination or into internal network resources.

If the product allows redirects, verify destinations per endpoint policy, control hop counts, HTTP methods, and credential forwarding. Never send secrets or auth headers to an unauthorized destination.

Changing a webhook URL should be an authorized, audited configuration action. A 3xx response does not replace that workflow.

## 8. Retries after error responses or missing responses

### 8.1. Keeping event identifiers stable

An illustrative delivery sequence:

~~~text
event_id: event-781
delivery_attempt_id: attempt-1 -> timeout
delivery_attempt_id: attempt-2 -> 503
delivery_attempt_id: attempt-3 -> ACK
~~~

All three attempts remain the same event. Minting a new event ID per retry can prevent the receiver from recognizing duplicates.

Signatures, timestamps, or per-delivery identifiers may need updating per security contract, without altering the event's meaning or business identity. The receiver must separate stable deduplication data from transport metadata that validly varies.

Fingerprints in the endpoint example should be computed from a canonical representation of immutable event fields needing comparison: type, resource, business content, and relevant scopes. It does not replace source verification.

### 8.2. Backoff, jitter, and Retry-After

An illustrative policy:

~~~text
cap(n) = min(max_delay, base_delay * 2^(n - 1))
jitter_delay = random_uniform(0, cap(n))
~~~

Here `n = 1` is the first retry. Bound arithmetic, attempt counts, and total delivery duration.

If the contract requires honoring `Retry-After`, accept only valid values in supported formats from accepted response sources. Do not parse arbitrary strings loosely.

Retry time must not precede the policy-accepted mandatory wait. If waiting exceeds the deadline or operational limits, transition to an appropriate stopped/pending-review state instead of silently retrying earlier than required.

Backoff and jitter shed load; they do not prevent duplicate financial effects.

### 8.3. Timeouts must be bounded per phase

Set appropriate limits for connecting, waiting for headers, reading the body, and total attempt duration. An endpoint returning headers quickly while holding the body open indefinitely must not pin a worker forever.

Distinguish timeout signals from business outcomes. When the sender times out, the receiver's handler can still continue and commit.

Also control automatic retries across HTTP clients, proxies, and workers. Multiple layers retrying independently can multiply calls beyond what the orchestrator observes.

### 8.4. When should automatic retries not occur?

- Invalid content requiring procedural fixes instead of infinite retries.
- Wrong credentials or permissions needing configuration fixes without dropping checks to "get it sent".
- Exhausted retry budget or delivery deadline.
- Indeterminate receiver effect lacking sufficient deduplication/reconciliation guarantees.
- Unverified new endpoint or destination.
- Outcome indicates separate business intervention is needed.

Stopping retries does not mean no effect occurred on the receiver. Retain the indeterminate state and references needed for reconciliation.

For sensitive effects where the receiver lacks idempotency or reliable lookup, safety cannot be guaranteed solely by a sender-side POST loop.

## 9. Persisting delivery state durably

### 9.1. Sender-side state machine

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT: Claim an attempt
    RETRY_WAIT --> IN_FLIGHT: Retry time due
    IN_FLIGHT --> ACKNOWLEDGED: Valid ACK per contract
    IN_FLIGHT --> RETRY_WAIT: Safe to retry
    IN_FLIGHT --> STOPPED: Error or deadline per policy
    IN_FLIGHT --> NEEDS_REVIEW: Indeterminate outcome, insufficient basis to retry
    RETRY_WAIT --> STOPPED: Budget exhausted or halted
    NEEDS_REVIEW --> RETRY_WAIT: Reconciled and permitted to retry
    NEEDS_REVIEW --> ACKNOWLEDGED: Sufficient intake evidence obtained
~~~

`ACKNOWLEDGED` in the diagram is delivery acknowledgment per contract. `STOPPED` is halting automatic sends, not concluding no effect occurred on the receiver.

If an event is sent to multiple subscriptions, track outcomes per destination. One endpoint returning success does not confirm receipt for the remaining endpoints.

### 9.2. Persisting intent before network calls

The sender should hold a durable record of the event and delivery to execute, typically originating from an outbox in the same transaction as the business event.

Before sending, persist the attempt and appropriate claim. Afterward, persist observed outcomes, classification, and next schedule. Do not keep a database transaction open across the entire HTTP call assuming it spans the receiver's effect.

If 2xx arrives yet the process crashes before saving ACK state, a subsequent worker may resend. That is why both receiver and sender must keep identifiers stable and handle duplicates.

### 9.3. Late responses must not revert state

Example:

~~~text
Attempt 1 runs slowly.
Attempt 2 is claimed after Attempt 1's lease expires.
Attempt 2 receives ACK and saves ACKNOWLEDGED.
Attempt 1 fails late and tries to set RETRY_WAIT.
~~~

An update that skips attempt/version checks can cause the system to resend despite already being ACKed.

Orchestration updates must validate claim, version, and allowed state transitions. Late results may still be audited, yet must never arbitrarily overwrite newer states.

If endpoint configuration changes, bind outcomes to the exact delivery and destination version. A response from an old URL does not confirm delivery for a new URL.

### 9.4. Pseudocode for classifying and persisting outcomes

~~~java
DeliveryAttempt attempt = deliveryStore.claimDueAttempt(now);

// Destination and credentials were checked against authorized configuration.
// HTTP client does not auto-redirect or retry outside orchestration policy.
HttpObservation observed = httpClient.sendWithinLimits(
        attempt.endpointConfiguration(),
        attempt.stableEvent(),
        attempt.deliveryMetadata());

HandlingDecision decision = responseContract.classify(
        observed,
        attempt.stableEvent().reference(),
        attempt.retryBudget());

database.transaction(tx -> {
    DeliveryTask task = deliveryStore.lockForUpdate(
            tx, attempt.deliveryTaskId());

    if (!task.acceptsResultFrom(
            attempt.claimVersion(),
            attempt.endpointConfigurationVersion())) {
        audit.appendLateAttemptObservation(tx, attempt, observed);
        return;
    }

    task.applyAllowedTransition(decision);
    deliveryStore.save(tx, task);
    audit.appendDeliveryObservation(tx, attempt, observed, decision);
});
~~~

`classify` only interprets the response per pre-defined contract. It never executes arbitrary commands pulled from the body.

This pseudocode does not turn an HTTP request into an atomic transaction with local stored state. Recovery must still tolerate resends after lost responses or lost persistence results.

## 10. Responses do not replace business checks

### 10.1. Authenticated requests still require cross-checking

A validly signed payment webhook must be bound to the right source account, tenant, order, payment intent, amount, currency, and state.

A signature proves a source under the verification mechanism, not all business relationships. A single capture must not be applied to two orders merely because it appeared under two different event IDs.

With synchronous processing, checks and mutations belong inside appropriate transactions/concurrency controls. With asynchronous processing, a valid receipt does not exempt workers from pre-effect checks.

### 10.2. Event ID and operation ID protect different layers

- Event ID helps recognize the same event being redelivered.
- Operation ID or actual transaction identifier helps prevent the same effect from occurring under multiple events.
- Delivery attempt ID serves only individual send tries, not an effect lock.
- Fingerprints detect differing content under the same identifier per contract.

If a new event ID is used to refund an already-refunded refund request, delivery-level idempotency is insufficient. An invariant is needed ensuring one refund request creates only one valid credit effect and total refunds do not exceed permitted bounds.

### 10.3. Error responses must not open paths to bypass approvals

A retry must not automatically flip `PENDING_APPROVAL` to `APPROVED`, change recipients, or elevate worker privileges to bypass an error.

If an operator needs to fix data, that is an authorized, audited business change. Replays preserve the operation's meaning, not legitimize a new payload.

If an operation continues after the initiator lost permissions, define clear policy regarding committed obligations versus current authority. Timeouts or retries cannot decide that policy automatically.

### 10.4. Out-of-order events

A late webhook may be accepted at intake yet no longer allowed to revert an object to an older state. For example, a capture confirmation arriving after order cancellation needs reconciliation or handling under cancelled-order workflows.

Do not use HTTP arrival order or standalone timestamps to override the state machine. ACKing an event stored for reconciliation differs from automatically applying it as a success on the object.

If the system ignores an event because it is already validly reflected or no longer has an effect per contract, record the outcome explicitly so operators distinguish it from data loss.

## 11. Auditing and operations

### 11.1. Recording enough to explain responses

Useful fields include:

~~~text
event_id, issuer/source namespace
business_operation_id if present
subscription_id / endpoint configuration version
delivery_attempt_id, claim_version
verified tenant and resource once determined
request_started_at, response_observed_at, elapsed_time
http_status if received
transport_error_category
response_classification
receipt_id / effect_id when grounded
retry_count, next_attempt_at, stop_reason
correlation_id / trace_id if present
~~~

Separate self-declared sources from verified sources. Do not record a self-declared tenant as the accountable tenant prior to cross-checking.

Do not log secrets, full signatures unnecessarily, auth tokens, or full requests/responses. Even a small response can contain sensitive data or injection payloads targeting admin panels.

### 11.2. Signals to monitor

- Timeout and 5xx rates per endpoint.
- Spikes in 401/403 after credential rotation.
- High ACK counts with missing receipts or internal jobs.
- Inbox accepted yet workers not advancing.
- Same event ID appearing with differing content.
- Exhausted retry budgets, indeterminate deliveries, or growing DLQs.
- Oversized response bodies, abnormal redirects, or blocked destinations.
- One operation producing multiple invariant-violating effects.

Do not measure business quality solely by 2xx rates. With asynchronous intake, also monitor processing latency, final outcomes, and post-ACK recovery.

### 11.3. Replay and reconciliation

Replays must be authorized per tenant, event type, and endpoint. Preserve event/operation IDs, record requester and reason; never edit payloads and treat them as the same valid retry.

When receiver outcomes are unknown, look up receipts/effects via agreed query mechanisms. Never delete deduplication records to force re-running a financial effect.

When fixing configuration or bugs, distinguish "resending the same event" from "creating a new command". Effects that already occurred must retain their history and use separate corrective workflows.

## 12. End-to-end example: payment webhook with lost response

Suppose webhook `event-781` confirms capture for `order-81`. The receiver chooses asynchronous intake and the contract specifies 200 means durably accepted.

| Time | What happens | Correct conclusion |
| --- | --- | --- |
| T1 | Sender creates delivery for event-781 | Work to deliver exists; no ACK yet |
| T2 | Receiver verifies, writes inbox and processing outbox | After commit, processing responsibility is assumed |
| T3 | Receiver sends 200 but connection drops | Sender outcome unknown; receipt still exists |
| T4 | Worker reconciles capture and commits order state | Business effect applied with separate evidence |
| T5 | Sender retries with same event ID | This is a redelivery, not a new payment |
| T6 | Receiver sees existing receipt, matching content, returns ACK | No new job or effect created |
| T7 | Sender receives ACK and stores outcome | Delivery is acknowledged |

If the receiver process crashes after T2, workers recover from durable storage. If a worker crashes after T4 before updating a separate shipping state, operation/effect constraints still prevent applying the capture again.

### 12.1. If failure occurs before receipt commit

The receiver must not return success as if it had assumed the work. It may return a transient error per contract so the sender retries.

If the database connection drops while confirming commit, a retry with the same event ID determines whether the receipt exists. Never use a new ID to avoid resolving the old state.

### 12.2. If business data is invalid

Suppose the event is valid in origin and schema yet the amount mismatches the order. Under asynchronous intake, 200 may have confirmed intake, while the worker records a rejected or reconciliation-needed outcome.

The order must not be marked paid merely to make outcomes "align with HTTP 200". Business results are reflected via internal states and designed lookup/notification channels.

If an integration needs synchronous responses deciding business outcomes, choose that contract up front; never overload one success code with two contradictory meanings.

### 12.3. If the endpoint returns dangerous content

The receiver might be a customer-configured endpoint. It returns 200 with an HTML page containing injected scripts or a huge body.

The sender uses status/body only within bounded contractual limits. Do not render the body as HTML in admin panels, execute content, or read unbounded bodies.

If the endpoint returns a redirect to an internal address, destination policy blocks auto-following. Responses must never turn the webhook sender into an arbitrary network-access tool.

## 13. Testing response handling

Test both observed responses and durable state. A test asserting only `status == 200` proves neither proper intake nor accurate business logic.

| Scenario | What to verify |
| --- | --- |
| Valid request, receipt and job committed | Intake ACK returned only after that point |
| Database fails before receipt commit | No ACK as accepted |
| Process crashes after ACK in async model | Work still recovers |
| Inbox saved yet processing outbox fails | Transaction prevents orphaned receipt |
| Two concurrent deliveries, same event/content | One valid receipt, no duplicated jobs |
| First request holds uncommitted transaction | Second request does not confirm based on uncommitted state |
| Same event ID with differing content | Conflict blocked, no new effect created |
| Same event with valid new delivery signature/timestamp | Not mistaken for a new business event |
| Business transaction rolls back | No committed success effect or success audit |
| Commit completes yet response lost | Retry with same ID gets prior outcome/receipt, no repeated effect |
| Sender gets 2xx then dies before saving ACK | Can resend safely under same event ID |
| 200 in async intake model | Does not automatically set remote business state to completed |
| Required body fails schema or event reference | Protocol error handled per contract, no outcome guessing |
| 200 with body containing out-of-contract commands | Never executed or used to escalate authority |
| Repeated 401/403 | Retry capped and config alerted; never drops auth |
| 409 from endpoint | Treated as ACK only if contract truly defines and verifies that meaning |
| 429/503 with valid wait directive | Retry not earlier than honored bound while respecting budget |
| Malformed or over-deadline Retry-After | No infinite sleep or arbitrary retries; handled per policy |
| 5xx after receiver committed | Sender does not assume receiver did nothing |
| Timeout while receiver still continues | Deduplication preserves accurate final effect |
| Old attempt returns error after new attempt ACKed | Does not revert orchestration state |
| Late response from old endpoint version | Does not confirm delivery for new destination |
| One event with multiple endpoints | Outcomes tracked independently per delivery |
| 3xx to disallowed target | Not auto-followed and credentials not leaked |
| Oversized, slow, or zip-bombing body | Resources bounded; worker not pinned indefinitely |
| Body with HTML or newline characters | No injection into admin UI or forged logs |
| Manual replay | Preserves identifiers, checks permissions, and audits |
| Different event ID yet same capture/refund operation | Business invariants still prevent duplicate effects |
| Retry budget exhausted with unknown outcome | Indeterminate state and reconciliation workflow preserved |
| Complete valid flow | Delivery and business progress cleanly per chosen model |

For failures between steps, deliberately inject pauses before commit, after commit, before sending the response, and after the sender receives the response before saving. Read committed state from an independent connection.

For timeouts, simulate both "request never reached receiver" and "receiver committed yet response lost". If tests always inject timeouts before effects, they miss the most critical risk.

For concurrency, use synchronization points so two requests contend on the same event. For retries, use a controllable clock to verify deadlines and next-attempt times instead of waiting real durations.

For response security, inspect what actually reaches logs and UI screens. Limits in the HTTP client are insufficient if diagnostics capture the raw body elsewhere.

## 14. Design completion criteria

A response handling design must answer:

- Does a success code confirm intake or business completion?
- What durability milestone must be reached before the receiver returns ACK?
- How is post-ACK work recovered and retried internally?
- How are duplicates, conflicting content, and uncommitted deliveries handled?
- Under what contract does the sender classify each response group?
- When timeouts, lost responses, or lost acknowledgments occur after commit, is there a path to determine the outcome?
- Do event IDs and effect identifiers stay stable across retries and replays?
- How are response bodies, redirects, credentials, and resource limits controlled?
- Can an old attempt's outcome overwrite a newer state?
- Are object-level permissions, approvals, and business invariants still enforced where effects occur?

HTTP responses must accurately express what the system has assumed or completed. Only when that meaning is anchored to durable data, idempotency, and business rules can webhooks recover from failures without dropping events or duplicating effects.
