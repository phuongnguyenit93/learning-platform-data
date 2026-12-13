# Webhook delivery retries

## 1. Objectives and scope

In the **Webhooks** chapter, delivery retry is the sender's act of re-attempting delivery of an event when no valid acknowledgment has been received from the registered endpoint. This mechanism provides resilience against network and transient errors, yet it can also cause duplicate effects, send data to destinations no longer authorized, or amplify load on the receiving system.

Business logic security requires retries to preserve the original action's semantics and authorized boundaries. A failed delivery does not grant permission to change the recipient, skip signature validation, or re-execute business logic without bounds.

After this lesson, learners can:

- Distinguish event, delivery, attempt, and business operation.
- Determine the meaning of timeouts, HTTP codes, and intake acknowledgments.
- Design retries with backoff, jitter, deadlines, budgets, and durable state.
- Combine signatures, source checks, inbox, and idempotency on the receiving side.
- Control endpoint changes, subscription revocation, replay, and concurrent sends.
- Test failures and abuse scenarios without producing duplicate effects or leaking data.

Protocols, states, and time values in this lesson are design examples. When integrating a specific provider, follow that provider's exact retry, signature, and response-code contract.

## 2. A timeout does not tell what the receiver did

Suppose an e-commerce system sends a payment-confirmed event to a warehouse system. The warehouse needs to create one primary fulfillment request for that order.

```text
1. Sender POSTs webhook.
2. Receiver verifies and durably stores the event.
3. Receiver sends 200, but the response is lost in transit.
4. Sender hits a timeout and retries.
```

At step 4, the sender cannot be sure the receiver did not get the request. If the receiver creates another fulfillment request per POST, a network glitch turns into double processing of the same order.

AWS notes that a timeout or error does not necessarily mean the effect did not occur; retries must be paired with idempotency and load-shedding mechanisms such as backoff and jitter. [Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

Webhooks typically use POST. One must not assume POST is automatically safe to retry merely because it is a webhook. Safety must come from the event identifier contract, durable intake, and duplicate-effect prevention on the receiver side.

Both sides have distinct responsibilities:

| Sender | Receiver |
| --- | --- |
| Persist delivery intent, keep identifiers stable, classify failures, and cap retries. | Verify source, durably persist intake, and handle duplicates. |
| Send only to endpoints still authorized under the contract. | Verify tenant, object, and business state. |
| Record delivery outcomes without over-inferring. | Distinguish event acceptance from business completion. |

## 3. Event, delivery, attempt, and business effect

| Identifier | Meaning | Changes on retry? |
| --- | --- | --- |
| `eventId` | The business event that occurred. | No. |
| `subscriptionId` | Subscription to receive events within an authorized scope. | No within the same delivery. |
| `deliveryId` | Delivery of an event to a specific subscription. | No. |
| `attemptId` | One HTTP attempt of the delivery. | Yes. |
| Receiver-side `operationId` | The business effect created by the receiver. | Must not be created anew merely because a new attempt occurred. |

In this example, one event may be sent to multiple valid subscriptions. The sender can enforce a unique constraint:

```text
UNIQUE(event_id, subscription_id)
```

The receiver still needs a business lock, such as tenant, order, and fulfillment group. If the business allows splitting fulfillment into multiple shipments, an appropriate group/shipment identifier is needed; do not assume all fulfillment activity of an order is a single operation.

Illustrative envelope for a delivery:

```json
{
  "eventId": "EVT-882",
  "deliveryId": "DEL-80",
  "subscriptionId": "SUB-17",
  "schemaVersion": 1,
  "type": "order.payment_confirmed",
  "occurredAt": "2026-11-22T08:00:00Z",
  "data": {
    "orderId": "ORDER-771",
    "fulfillmentGroupId": "FULFILLMENT-PRIMARY-771"
  }
}
```

The delivery envelope is stored immutably. Attempts must not modify the event, swap the target object, or fetch the latest payload while keeping the same `eventId` to mask the change.

If an order is cancelled after payment, the "was paid" event remains a historical fact. Do not mutate it into "cancelled" under the same ID. The receiver must combine new events, authoritative data, and the state machine to decide whether fulfillment is still permitted.

## 4. Invariants to preserve in the retry mechanism

| Invariant | Condition to guarantee |
| --- | --- |
| Right event | Attempts of the same delivery preserve the event ID and meaningful content. |
| Right subscription | Endpoint, tenant, and data types fall within subscription permissions. |
| Right send basis | Every new attempt is authorized under current subscription state and routing policy. |
| No duplicate effects | Receiver uses stable intake identifiers and business locks. |
| Bounded | Attempt count, deadline, concurrency, and per-tenant/endpoint load are bounded. |
| Accurate acknowledgment semantics | Delivery success is not recorded as unverified business completion. |
| Traceable | Each attempt records timestamp, route, outcome, and reason for the next decision. |

A condition permitting a new attempt may look like:

```text
mayAttempt = deliveryStillPending
          AND subscriptionAllowsDelivery
          AND authorizedDestinationRevision
          AND now >= nextAttemptAt
          AND now < deliveryDeadline
          AND attemptsRemain
          AND availableRateAndConcurrencyBudget
          AND validWorkerClaim
```

These values are read from the sender's authoritative sources. Do not accept `retryCount=0`, an alternate endpoint, or a new deadline from an arbitrary receiver response as the final decision.

## 5. Classifying HTTP outcomes and transport errors

Not all errors should be retried under the same policy. The following table is an illustrative contract and does not replace each provider's documentation:

| Outcome | Interpretation | Illustrative handling |
| --- | --- | --- |
| Contract-accepted `2xx` | Receiver confirmed intake per agreed semantics. | Stop delivery retries; do not assume business processing is finished. |
| Timeout after request may have been sent | Unknown whether receiver accepted it. | Retry with same delivery/event ID, relying on receiver-side idempotency. |
| Transient connection error | May not have been sent, though requires specific classification. | Retry with backoff and bounds. |
| `429` | Receiver requests throttling. | Respect valid `Retry-After` and delivery budget. |
| `500`, `502`, `503`, `504` per contract | May be transient failure. | Retry with backoff; honor `Retry-After` when supported. |
| `400`, `422` | Payload/schema or semantics may be incompatible. | Stop automatic retries or await config fix; do not loop endlessly. |
| `401`, `403` | Authentication, key, or permission failure. | Pause to fix config/permissions; do not disable verification or downgrade security. |
| `404`, `410` | Endpoint does not exist or is gone per contract. | Mark for attention or halt subscription per explicit policy. |
| `3xx` | Redirect requested. | Do not automatically follow redirects in the illustrative design. |
| TLS certificate error or forbidden network target | Fails send safety conditions. | Block and alert on configuration; do not retry by disabling TLS or destination checks. |

Codes such as `408`, `409`, and `501` must be classified per specific contract. For instance, one receiver may use `409` for a true conflict while another API gives it custom semantics. Do not assume "all 4xx are permanent" or "all 5xx will self-heal".

A previously accepted webhook should be re-acknowledged by the receiver per contract upon receiving a valid duplicate. Returning an error for every duplicate can force the sender to keep retrying when nothing remains to be done.

## 6. Backoff, jitter, Retry-After, and delivery budget

### 6.1. Avoiding immediate and synchronized retries

If thousands of deliveries fail together and all retry after exactly 30 seconds, the receiver may stay overloaded. Exponential backoff widens intervals between attempts; jitter spreads out actual execution times.

An illustrative formula after the `n`-th failure, with `n >= 1`:

```text
cap(n)        = min(maxBackoff, baseDelay * 2^(n - 1))
jitterDelay   = randomUniform(0, cap(n))
localDelay    = max(minAttemptSpacing, jitterDelay)
nextDelay     = max(localDelay, validRetryAfterDelay)
nextAttemptAt = decisionTime + nextDelay
```

`validRetryAfterDelay` is treated as 0 if no valid directive is present and the contract permits ignoring it. Calculations must avoid numeric overflow; `n` comes from durable attempt count, not a receiver-supplied header.

Assumed example: `baseDelay=10 seconds`, `maxBackoff=10 minutes`, minimum spacing 1 second, max 8 attempts including the initial try, and a 2-hour deadline. These values illustrate how limits work together, not default settings.

| After failure | Jitter range before applying minimum spacing/Retry-After |
| --- | --- |
| 1 | 0 to 10 seconds. |
| 2 | 0 to 20 seconds. |
| 3 | 0 to 40 seconds. |
| Subsequent attempts | Increases gradually without exceeding the chosen cap. |

Do not sleep a thread across the backoff interval. Store `nextAttemptAt` and let the queue or scheduler wake the job when due.

### 6.2. Handling Retry-After

RFC 9110 defines `Retry-After` as either a non-negative number of seconds or an HTTP-date. [RFC 9110, Retry-After section](https://datatracker.ietf.org/doc/html/rfc9110#section-10.2.3).

Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
```

When the contract honors this directive, do not retry earlier than the valid delay just to stay under a smaller backoff cap. If the directive exceeds the remaining delivery time, transition to an out-of-budget/pending-review state per policy rather than shortening it unilaterally.

Bound header length, validate format, and handle past dates and excessively large values. For abnormal values, pause for attention or apply a published fallback policy; do not create infinite timers or tight retry loops.

### 6.3. One layer holds primary responsibility for retries

HTTP clients, SDKs, service meshes, queues, and workers can each have their own retries. If each layer tries 3 times, total requests can far exceed the `maxAttempts` recorded by the application.

In the illustrative design, the worker manages durable attempts and the HTTP client does not auto-retry POST underneath. Every actual request must count properly toward the chosen budget. Timeouts must cover required phases such as connection, TLS, and response read; a socket read timeout alone does not bound the entire attempt.

## 7. Durable state of delivery and attempt

A delivery can store:

```json
{
  "deliveryId": "DEL-80",
  "eventId": "EVT-882",
  "subscriptionId": "SUB-17",
  "tenantId": "T-17",
  "payloadRef": "immutable-delivery-bodies/DEL-80",
  "payloadDigest": "sha256:<digest>",
  "destinationRevision": 5,
  "status": "RETRY_SCHEDULED",
  "attemptCount": 2,
  "nextAttemptAt": "2026-11-22T08:02:00Z",
  "deadline": "2026-11-22T10:00:00Z",
  "leaseGeneration": 7
}
```

Fields in `<...>` are illustrative placeholders. Each attempt has its own record for ID, sequence number, authorization timestamp, endpoint revision, selected signing key, timeouts, transport outcome, and HTTP code if any.

Illustrative lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_FLIGHT: Due and authorized to send
    RETRY_SCHEDULED --> IN_FLIGHT: Next attempt due
    IN_FLIGHT --> ACKNOWLEDGED: Valid acknowledgment received
    IN_FLIGHT --> RETRY_SCHEDULED: Retryable error with remaining budget
    IN_FLIGHT --> PAUSED_CONFIG: Needs configuration or permission fix
    IN_FLIGHT --> EXHAUSTED: Attempts or delivery deadline exhausted
    PAUSED_CONFIG --> RETRY_SCHEDULED: Fixed and permitted to resume
    PENDING --> CANCELLED: Subscription revoked per policy
    RETRY_SCHEDULED --> CANCELLED: Subscription revoked per policy
```

State meanings must be clear:

- `ACKNOWLEDGED`: endpoint confirmed intake, not proof that fulfillment or business processing completed.
- `EXHAUSTED`: sender stopped automatic retries; does not prove the endpoint never received it.
- `PAUSED_CONFIG`: requires resolving permissions, address, or keys; do not manufacture extra budget by resetting counters.
- `CANCELLED`: no new attempts authorized within the defined cancellation scope.

Lease expiration does not prove the old request never reached the endpoint. The new worker must still use the same delivery/event ID; fencing in the sender's database does not block an old HTTP request already on the wire to the receiver.

## 8. Sender flow: Java pseudocode

Do not hold a database transaction open while waiting for the endpoint to respond. Split into authorize/claim, network send, and outcome recording steps.

Below is Java pseudocode. Transaction, HTTP, and policy classes are illustrative interfaces; the HTTP sender must enforce resource limits, destination validation, and disabled auto-redirects.

```java
void deliver(UUID deliveryId) {
    AttemptWork work = transactions.required(() ->
        deliveryGate.authorizeAndClaim(deliveryId, clock.instant()));

    if (!work.claimed()) {
        return;
    }

    HttpOutcome outcome;
    try {
        byte[] body = immutableBodies.readVerified(
            work.payloadRef(), work.payloadDigest());

        Instant signedAt = clock.instant();
        SignedHeaders headers = signer.signForAttempt(
            work.allowedSigningKey(), signedAt, body);

        outcome = safeHttp.postOnce(
            work.authorizedDestination(), body, headers,
            work.connectTimeout(), work.totalAttemptTimeout());
    } catch (DeliveryException error) {
        outcome = failureClassifier.classify(error);
    }

    HttpOutcome finalOutcome = outcome;
    transactions.required(() -> {
        Delivery current = deliveries.lockById(deliveryId);
        attempts.recordOutcome(work.attemptId(), finalOutcome);

        if (!current.matchesClaim(
                work.attemptId(), work.leaseGeneration())) {
            audit.appendStaleAttemptResult(work, finalOutcome);
            return;
        }

        RetryPlan plan = retryPolicy.decide(
            current, finalOutcome, clock.instant());
        deliveries.applyPlan(current, plan);
        audit.appendDeliveryDecision(current, work, finalOutcome, plan);
        schedulerOutbox.appendIfRetryPlanned(current, plan);
    });
}
```

`authorizeAndClaim` must atomically check:

1. Delivery is not yet acknowledged or terminal, is due, and still has budget.
2. Subscription is still authorized to receive that event type and data scope.
3. Endpoint revision is authorized; do not accept replacement URLs from payloads or responses.
4. No active claim holds valid ownership; issue `attemptId`, increment counters and lease generation appropriately.
5. Persist data needed to explain send authority and the attempt's deadline.

If a worker dies after claiming but before learning the outcome, recovery must treat the attempt as indeterminate unless definitive proof shows it was never sent. The new attempt still belongs to the old delivery.

Old attempt outcomes must not overwrite a state already confirmed by a newer attempt. For example, a late timeout must not transition a delivery from `ACKNOWLEDGED` back to `RETRY_SCHEDULED`. Late outcomes should still be persisted for tracing/reconciliation per policy.

## 9. Receiver: verify, persist durably, then respond

An intake flow may be:

```text
Limit request and obtain raw body
        -> verify signature, time, and subscription scope
        -> decode schema safely
        -> transaction: persist inbox + processing job
        -> commit
        -> return 2xx per contract
```

If business processing takes long, there is no need to hold the webhook connection open until completion. One can persist intake durably and let internal workers process asynchronously. However, returning `2xx` after placing it only into an in-memory queue risks losing events if the process stops.

Illustrative intake key:

```text
(authenticatedSender, verifiedSubscriptionId, eventId)
```

When an event is redelivered:

- Same key and same immutable delivery content: return intake acknowledgment per contract.
- Same key but different content: do not overwrite; record conflict and return the mutually agreed error response.
- Signature or scope fails verification: do not write an authoritative receipt that would block the real event later.

Internal workers still need unique constraints for business effects. For instance, two subscriptions or two valid events might both point to one fulfillment request; deduplicating by event ID alone is not enough to prevent creating two requests for the same fulfillment group.

A business gate can check:

```text
Right tenant and order
AND right fulfillment group
AND order still meets current eligibility
AND no corresponding operation exists yet
```

Creating the operation, writing business data, audit, and outbox must be atomic when sharing a transactional store. If calling carriers or external systems afterward, continue using a stable operation identifier and reconcile indeterminate outcomes.

Receiving a valid webhook does not automatically prove a state transition is still allowed. A late payment event must not automatically resurrect a cancelled order or bypass conflict workflows.

## 10. Fresh signature per attempt, old identifier for event

Two kinds of time must be separated:

- `occurredAt`: when the business event happened, unchanged across retries.
- Attempt signing timestamp: when the current delivery request is created, updated per protocol.

If an old event timestamp is used to check request freshness, a legitimate retry hours later could be rejected forever. Conversely, dropping freshness checks entirely can widen the replay window.

Stripe documents that it may deliver duplicate events, does not guarantee delivery order, and generates a new signature and timestamp when retrying deliveries. This illustrates why event identity must be separated from per-request authentication evidence. [Stripe Webhooks](https://docs.stripe.com/webhooks).

A custom protocol may sign the timestamp alongside the raw body in a clearly specified byte format. If event ID, delivery ID, and subscription ID have security significance, they must be in protected content or equivalently bound—not merely sitting in unsigned headers.

The receiver needs to:

1. Verify using raw bytes per exact protocol, not by re-signing parsed/serialized JSON and comparing.
2. Use appropriate cryptographic libraries and safe signature comparison.
3. Check timestamps against server clock and configured skew window.
4. Bind keys to the right source, subscription, environment, and purpose.
5. Use event ID/business keys to prevent duplicate effects across retries and replays.

An attempt with a fresh signature still represents the old event, not permission to execute business logic again. A request with a valid signature that was already received must be handled as a valid redelivery.

During key rotation, define key versioning policies and appropriate acceptance windows for in-flight requests. Retries may use currently permitted keys while preserving the same event. Do not alter payloads or disable verification to work around key errors. Do not log signing keys, tokens, or reusable signatures in routine logs.

## 11. Endpoints, subscription revocation, and SSRF risks

### 11.1. Retries must re-check routing basis

Old deliveries must not silently send data to a newly edited URL without passing through proper authorization workflows. Nor should deliveries continue to an old URL after the subscription has been revoked if the contract no longer allows new attempts.

An illustrative policy:

- Each attempt binds to an authorized endpoint revision.
- When the URL or permission relationship changes, pending deliveries are paused for evaluation.
- Migrating deliveries to a new endpoint revision requires an authoritative routing decision and audit.
- Event and delivery IDs remain linked; changing destinations must not be used to erase retry history.

Rotating signing keys per designed mechanism can be managed separately from changing URLs. All modifications should not be lumped into a semantically empty endpoint string edit.

### 11.2. Effective boundary of cancellation

In the illustrative design, revoking a subscription blocks **authorizing new attempts** after the change commits. Attempts already authorized at the send gate may still be executing or about to leave the process and reach the destination.

Bytes already transmitted onto the network cannot be recalled with a database flag. If the business requires stricter bounds, design an additional egress gate, authorization TTLs, and appropriate coordination; do not promise that a successful cancel API means all prior requests vanished.

### 11.3. Checking destinations at actual connection time

User-registered endpoints can turn a webhook sender into an internal network access tool. Long-lived retries also create opportunities for DNS changes or redirects after the initial check.

Restrict schemes, ports, destination addresses, and egress routes; enforce policy across IPv4/IPv6, DNS resolution results, and the actual connection address. Disable auto-redirects in the illustrative design to avoid forwarding payloads/signatures to another target. OWASP details redirect and DNS risks in its SSRF guidance. [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).

Checking hostname strings at registration and letting the HTTP client resolve/connect later is insufficient. Checking and connecting must coordinate so no address other than the authorized one is used while still verifying TLS for the right hostname.

Do not take a URL from a response body as the next retry destination. Limit response size, header count, read time, and stored diagnostic data so endpoints cannot exhaust sender resources.

## 12. Concurrent retries, ordering, deadlines, and manual replay

### 12.1. Rate limits and concurrent requests

A delivery should have one active claim per the chosen mechanism, yet hung old workers or unfinished requests can still create real overlap. Thus, the receiver must still behave idempotently.

Rate limits should consider multiple scopes: global service, tenant, subscription, and endpoint. If an endpoint responds slowly, do not let one tenant exhaust connection pools or workers for other tenants.

Circuit breakers or temporary throttling mechanisms can help protect load. Re-opening must coordinate with budgets and retry schedules; do not wake the entire backlog at once.

### 12.2. Do not assume delivery ordering

Retries can cause older events to arrive after newer ones. The receiver must rely on its state machine, versions, or authoritative data queries per contract. Individual event timestamps do not automatically establish full causality.

If the sender promises per-object ordering, design queues and handling for how one failing delivery blocks subsequent ones. Without that promise, do not describe retries as if they guarantee ordering.

### 12.3. Deadlines and receipt retention

The webhook delivery deadline differs from signature freshness and deduplication data retention. An old event retried with a fresh signature still needs receipts or business barriers lasting long enough to prevent re-applying the effect.

Receipt retention must consider retry windows, DLQs, backups, and published replay rules. Pruning receipts too early must not erase unique constraints on business effects. If data must be deleted per policy, design minimal markers or restrict replays accordingly.

Reaching the deadline means stopping automatic retries per policy, not that the receiver never stored the event. Reconciliation via stable identifiers is needed when outcomes are unknown.

### 12.4. Replay is not a way to mint new authority

Replay tools must verify requester, tenant, subscription, data scope, endpoint state, and reason. Preserve event ID and delivery links; if extending budget after expiration, record it as an authoritative decision.

Do not let users reset `attemptCount`, change event IDs, or edit orders to force the system to send as a new event. Changing business state requires creating a new action/event via its own workflow.

Manual replays and automatic retries must coordinate with the state machine so they do not create two independent sending schedules without concurrency control.

## 13. Auditing, monitoring, and reconciliation

Each attempt should link:

- Tenant, subscription, event ID, and delivery ID.
- Attempt ID, sequence number, lease generation, and authorization/send timestamps.
- Endpoint revision and key version reference, without logging secrets.
- Error category, HTTP code, latency, and processed Retry-After directive.
- Next decision, next attempt time, and remaining budget.
- Actor requesting endpoint changes, cancellations, or replays.

Name states accurately: `ACKNOWLEDGED` for delivery, `PROCESSING`/`COMPLETED` for business tracking separately if applicable. Do not use `2xx` response counts to claim orders have been fulfilled.

Useful metrics include acknowledgment rate, timeout rate, delivery age, backlog, `429` counts, receipt conflicts, budget-exhausted deliveries, and per-endpoint load. Detect endpoints intentionally returning errors or abnormal directives to prolong data retention and consume resources.

Logs must bound size and omit full sensitive payloads or arbitrary responses. When storing returned data, treat it as untrusted input to prevent log injection and rendering hazards in admin dashboards.

Reconciliation can compare indeterminate deliveries with receiver-side receipts via an authenticated API if provided by both sides. Do not infer "not received" merely because a diagnostic log line is missing or a dashboard has not updated.

## 14. Testing failure and abuse scenarios

Tests must observe actual requests, delivery state, receipts, and business effects. A mock returning error codes is insufficient to verify lost-response windows and concurrency.

| Scenario | How to reproduce in test environment | Outcome to verify |
| --- | --- | --- |
| Receiver commits, response lost | Save receipt then drop response connection. | Retry uses same event/delivery; no second business effect. |
| Receiver fails before durable save | Inject inbox/outbox failure before commit. | No success ACK returned; retry can safely re-accept. |
| Valid duplicate | Resend delivery with new valid signature. | Receiver confirms old receipt per contract. |
| Same ID, different body | Alter object or content while keeping ID. | Does not overwrite receipt; conflict handled. |
| Retry after long time | Keep old event time, generate fresh signing timestamp per protocol. | Signature/freshness checked per attempt; not dropped just because event is old. |
| Stale replayed request | Reuse exact expired signature/timestamp. | Rejected per freshness policy; do not drop checks to fix retry bugs. |
| Out-of-order events | Deliver cancellation before payment. | State machine does not auto-create fulfillment for an invalid order. |
| `429` with Retry-After | Return 120-second directive. | Does not retry earlier than valid directive when contract requires honoring it. |
| Abnormal Retry-After | Send malformed, oversized, or past-date values. | Parser and budget protected; no infinite timers or hot loops. |
| Multi-layer retries | Enable/simulate retries in both client and worker. | Verify actual request count respects budget; configure one clear retry manager. |
| Two workers on same delivery | Synchronize at claim step. | Only one active claim per design; if requests still overlap, receiver deduplicates. |
| Late old attempt result | New attempt received 2xx, old attempt records timeout. | Does not revert acknowledged state back to retry-scheduled. |
| Worker dies after claim | Stop before saving send outcome. | Recovery does not mint a new event ID; treats outcome as indeterminate when needed. |
| Endpoint changed while pending | Change address revision before next attempt. | Goes through authoritative review/routing workflow; no silent diversion to new target. |
| Subscription revoked | Cancel before new-attempt authorization gate. | No new authorization after defined effective boundary; explains prior authorized attempts. |
| Redirect to forbidden target | Endpoint returns 3xx pointing to internal network. | Does not auto-follow redirects in illustrative design. |
| DNS change between attempts | Point hostname to out-of-policy address. | Actual connection gate and egress block access. |
| TLS or key error | Use invalid certificate/key. | Do not disable security; transition to appropriate config-handling state. |
| Deadline/attempt limit reached | Let time or counter hit limit. | Stops automatic retries and does not falsely conclude receiver lacks the event. |
| Cross-tenant replay | User requests replay of another tenant's delivery. | Blocked; no payload leak or unauthorized data delivery. |
| Error flood / huge response | Endpoint responds slowly, sends huge payloads, or errors continuously. | Timeouts, memory, concurrency, and per-tenant fairness hold. |

For backoff, use a controllable clock and RNG in tests to verify intervals rather than waiting hours. For contention, use barriers to reproduce transaction and network ordering.

## 15. Practice exercise

The receiver saved `EVT-882` and created an internal job, but the response was lost. The sender retries an hour later with the old event ID, a new signing timestamp, and a new attempt ID. Meanwhile, the order was cancelled and an endpoint change for the subscription was also proposed.

Determine:

1. Does the initial timeout prove the receiver did not receive the event?
2. Is it permissible to generate a new event ID to avoid a duplicate receipt?
3. Does the new signature authorize creating an additional fulfillment request?
4. May the sender automatically send the old delivery to the new URL?
5. What must the receiver check before executing the internal job?

Guidance:

- A timeout does not definitively determine intake outcome. Retries use the same identifiers so the receiver recognizes the old receipt.
- Do not change IDs to bypass deduplication. The new attempt is merely a new transport try of the same event.
- A new signature authenticates the current request per protocol; it grants no extra privileges or business effects.
- Endpoint changes must pass through routing policy, authorization, and audit; do not silently divert old data to an unauthorized address.
- The internal worker verifies tenant, fulfillment group, existing operations, and current state. A historical payment event does not override the order having been cancelled.

Safe webhook retries require combining stable identifiers, durable intake, authorization checks, and duplicate-effect prevention. Backoff, jitter, and budgets protect resources, while the state machine and business gates ensure a delivery failure never becomes an unauthorized or unintended repeated action.
