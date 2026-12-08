# Payment provider failure

## 1. Lesson objectives

In the **Failure Testing** chapter, payment provider failure is a crucial test for business logic security. An application may validate input data properly and authenticate users thoroughly, yet still charge twice or fulfill orders without receiving funds if it mishandles timeouts, retries, and asynchronous notifications.

This lesson focuses on preserving business rules when the payment provider is slow, loses connectivity, returns ambiguous results, or delivers events multiple times. After this lesson, you will be able to:

- Distinguish communication errors from the business outcome of a transaction.
- Design payment states and mandatory preconditions before state transitions.
- Combine transactions, idempotency, object-level authorization, and reconciliation.
- Build failure test scenarios capable of exposing charge, refund, and fulfillment vulnerabilities.

The running example is an order worth **500,000 VND**. The server calculates the amount from finalized order data; the browser must not decide the price on its own. The system uses an immediate capture model, so `SUCCEEDED` in this lesson means the provider confirmed **successful capture**. If a product uses a two-step authorization/capture flow, separate states are required; holding funds is not enough to satisfy the paid condition.

## 2. A timeout does not prove payment failed

Consider the following sequence of events:

1. The server creates a request to charge 500,000 VND.
2. The provider receives the request and successfully captures the funds.
3. The response to the server is lost in transit.
4. The server times out; the user clicks "Retry payment".

If the subsequent click creates an independent charge request, the customer can be debited 1,000,000 VND in total. An attacker can also actively exploit this uncertainty window by sending concurrent requests, replaying operations, or intentionally dropping the connection on the browser side.

A timeout only indicates that the caller did not receive an answer within the deadline. It does not tell you whether the provider received the request, processed it, or sent a success response.

| Observed symptom | What can be concluded | Business handling direction |
| --- | --- | --- |
| Rejected by internal validation before sending | Capture operation was not sent in this flow | Fix input conditions; no need to guess provider outcome |
| Provider confirms final decline without capturing funds | That attempt failed definitively per integration contract | Record `FAILED`; consider a new attempt if the order remains eligible |
| Timeout, lost connection, or corrupted response after it may have been sent | Outcome unknown | Keep `UNKNOWN`; look up or safely retry with the same identifier |
| HTTP 5xx or 429 | Only the HTTP response status is known | Rely on provider contract; if processing may have occurred, do not conclude failure |
| Provider reports processing | No final outcome yet | Keep in-progress state; wait for webhook or reconciliation |
| Webhook has invalid signature | Notification content cannot be trusted | Do not apply state transition; actual payment outcome still requires verification |
| Browser redirect page displays success | User passed through a UI flow | Server must still verify using trustworthy data |

Do not apply a blanket rule that "every non-2xx code is a failure." Even a 2xx response may merely acknowledge request receipt while the internal business state remains pending.

## 3. Business invariants that must be preserved

Before injecting faults, write verifiable conditions. In a model where one order is paid in full by a single capture, the main invariants are:

1. **Amount and currency come from a trustworthy source.** The amount comes from a finalized price snapshot on the server and is represented as an integer in the smallest currency unit specified by the integration. Do not use floating-point numbers for monetary calculations.
2. **One order must not create multiple independent charges while the previous outcome is still uncertain.** Two clicks, two tabs, or two workers must not open two active attempts for the same payment obligation.
3. **Mark paid only after trustworthy capture confirmation.** Merchant identifier, environment, transaction, order, amount, and currency must match.
4. **One capture transaction is accounted for once and bound to the right order.** Do not use the same `provider_payment_id` to pay for two different orders.
5. **Fulfillment or entitlement granting is created only once when eligible.** Duplicate webhooks must not create extra shipments, license keys, or wallet balances.
6. **Access control is always tied to the object.** Users only view or act on payments for orders they are authorized to access; knowing `order_id`, `attempt_id`, or an idempotency key does not grant that permission.
7. **Refunds must not exceed the remaining refundable amount.** Pending or uncertain refund requests must be included in the calculation so two concurrent requests cannot spend the same remaining balance.

The goal of "no double charging" must be verified on both the merchant system and the provider. Constraints in the merchant database only govern internal data; they do not by themselves stop an external service from executing two transactions if the application sent two independent commands.

Safety invariants must also pair with completion capability: an `UNKNOWN` attempt must not hang indefinitely without reconciliation, alerting, or an owner responsible for handling it.

## 4. State model: separating orders from payment attempts

A **payment attempt** is one try at fulfilling a payment obligation, with its own identifier, amount snapshot, and idempotency key. Re-sending the same technical operation does not automatically create a new attempt.

| Attempt state | Meaning | Allowed actions |
| --- | --- | --- |
| `NEW` | Payment intent recorded; sending not yet confirmed complete | Worker claims work via a controlled claim mechanism |
| `IN_FLIGHT` | Request is being sent or provider is processing | Query status, receive webhooks; do not open a competing attempt |
| `UNKNOWN` | Funds may have been captured but not yet certain | Reconcile; replay the same operation only if the idempotency contract still protects it |
| `SUCCEEDED` | Successful capture verified | Record funds exactly once; evaluate order fulfillment eligibility |
| `FAILED` | Final outcome verified as not captured | Allow a new attempt if policy and order state permit |

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_FLIGHT: Worker claims and sends request
    IN_FLIGHT --> UNKNOWN: Response lost or outcome unclear
    IN_FLIGHT --> SUCCEEDED: Capture verified
    IN_FLIGHT --> FAILED: Final decline verified
    UNKNOWN --> SUCCEEDED: Webhook or reconciliation confirms
    UNKNOWN --> FAILED: Confirmed definitively not captured
```

The diagram shows normal paths. A worker dying in `IN_FLIGHT` must also be detected via lease expiration or attempt age and routed into reconciliation. A `NEW` attempt remaining after a worker crash may also have been sent if the state update point and network call point were not coordinated properly. Therefore, a stable identifier matters more than inferring exclusively from state names.

Order state is a separate dimension, such as `AWAITING_PAYMENT`, `PAID`, `CANCELED`, `FULFILLED`. A canceled order may still receive a late capture confirmation. In that case:

- Record the fact that funds were captured and link the exact transaction.
- Do not automatically reopen the canceled order or issue a fulfillment command.
- Route to an exception workflow, typically a policy-driven refund with its own idempotency.

Do not change `SUCCEEDED` back to `FAILED` merely because a stale notification arrives late. Refunds and disputes are subsequent business processes requiring their own records and states. If two trustworthy sources report conflicting outcomes, record the conflict and query canonical state; do not arbitrarily treat the later-arriving source as truth.

## 5. How does idempotency protect a payment intent?

### 5.1. Distinguishing identifiers at two boundaries

Systems typically need two layers of deduplication:

| Processing boundary | Key or constraint | Purpose |
| --- | --- | --- |
| Client -> merchant API | Request key bound to caller, operation, and data fingerprint | Re-clicking or resending the same operation returns the same result |
| Merchant -> provider | Fixed key for the payment attempt | Resending after timeout does not create a new charge within the provider's commitment window |
| Webhook -> merchant | Event identifier scoped by provider/account/environment | Prevent reprocessing the same event |
| Recording funds and fulfilling order | Transaction identifier and side-effect business key | Two distinct events about the same transaction still cause no double effect |

A user's API key should not be forwarded verbatim to the provider without control. The merchant generates and persists the provider-side key alongside the attempt while controlling access and the lifecycle of that key.

### 5.2. Rules for key usage

- Generate and store the key **before** the first network call. A restarted worker can still read the old key.
- The same key and same valid intent must map to the same attempt. Do not generate a new key on every retry loop.
- The same key with a different fingerprint must be rejected. For the merchant API, the fingerprint must cover meaningful data such as order, operation, expected price version, and tokenized payment method where applicable.
- Data sent to the provider must be the stored immutable snapshot. If the price or method must change, resolve the old attempt and create a new intent per policy; do not silently alter the payload under the same key.
- Still check authorization before returning a stored result. An idempotency cache must not become a way to read someone else's payment.
- Document the provider's idempotency scope and retention period in the integration design. Never assume keys are remembered forever.

For example, attempt `pay_att_781` uses provider key `capture:pay_att_781`. The first call times out; the subsequent call uses that exact key and payload. If the provider still guarantees idempotency for this operation, resending can retrieve the outcome of the same operation.

If the protection window has expired while the outcome remains unclear, do not keep sending capture commands assuming the old key will deduplicate. Prioritize looking up via stored identifiers, reconciling transactions, and escalating to exception handling when you cannot prove no charge occurred. Switching to a backup provider at this moment can also cause a double charge.

### 5.3. Retry is not synonymous with a new attempt

A new attempt is valid only when the system has confirmed the prior attempt terminated without capturing funds, or when a separate payment obligation is explicitly modeled. A user closing the browser, UI timeout, or API returning 503 is not sufficient proof.

Technical retries need attempt limits, backoff with jitter, total deadlines, and load budgets. Circuit breakers help reduce pressure when the provider fails, but must not erase uncertain outcomes or automatically mark all attempts `FAILED`. Exhausting retries means stopping automatic resends; business state must still reflect the actual level of certainty.

## 6. Transaction boundaries and concurrency handling

### 6.1. Local transactions do not span external captures

A database transaction cannot roll back a charge already executed by the provider. Holding an order lock during a network call both holds resources for a long time and still leaves the scenario where the provider succeeds while internal commit fails.

Practical flows typically split into three phases:

1. **Record intent in a short transaction:** authenticate the caller, lock or version-check the order, verify state, take a price snapshot, create/reuse an attempt, and write a payment-request outbox record. Commit all together.
2. **Call provider outside that transaction:** worker reads the outbox, claims the job, and sends the exact stored key and payload. The outbox may deliver multiple times; the handler must tolerate that.
3. **Record outcome in another short transaction:** lock related records, validate the outcome, record the transaction, update states, and write a fulfillment outbox record if eligible.

If the worker dies after the provider captures funds but before step 3, the system has the stored attempt and key to look up or replay safely. Payment intent is not lost due to a transaction rollback.

### 6.2. Constraints must win races

In-memory checks like `if (!order.isPaid())` are insufficient when multiple instances exist. The following example illustrates several PostgreSQL constraints; this is a design excerpt, not a complete schema:

```sql
-- An order can have only one attempt that may still be executing a capture.
CREATE UNIQUE INDEX uq_active_payment_attempt
ON payment_attempt(order_id)
WHERE state IN ('NEW', 'IN_FLIGHT', 'UNKNOWN');

-- One provider transaction must not be accounted for two orders.
CREATE UNIQUE INDEX uq_captured_provider_payment
ON captured_payment(provider, provider_account, environment, provider_payment_id);

-- An order emits only one fulfillment intent in this lesson's model.
CREATE UNIQUE INDEX uq_order_fulfillment_intent
ON fulfillment_intent(order_id);
```

If data is partitioned by tenant and `order_id` is unique only within each tenant, keys must include `tenant_id`. A system supporting installments, split shipments, or partial payments requires invariants and keys matching that model.

These indexes are only part of the mechanism. Every attempt-creation path must lock the same order row or use an equivalent conditional update while verifying the order is neither paid nor canceled. An active index does not by itself prevent a new attempt after an old attempt succeeds because `SUCCEEDED` is not in the active set.

Upon encountering a unique conflict, read back the record and verify it belongs to the right order, amount, and currency. Do not treat every duplicate error as "already processed successfully." A transaction already existing on another order is a sign requiring investigation, not grounds to mark the current order paid.

### 6.3. Pseudocode for the main processing path

The Java snippet below shows the responsibility of each step. Transaction and repository functions are pseudocode; a real application must define isolation, claim mechanics, provider contracts, and specific error handling.

```java
PaymentView requestPayment(User user, PayCommand command) {
    return db.inTransaction(() -> {
        Order order = orders.lockById(command.orderId());
        authorization.requireCanPay(user, order);

        // Check key within caller and operation scope.
        RequestReceipt prior = requests.find(user.id(), "PAY", command.key());
        if (prior != null) {
            prior.requireSameFingerprint(command.fingerprint());
            return attempts.view(prior.attemptId());
        }

        order.requirePayable();
        PaymentAttempt active = attempts.findActive(order.id());
        if (active != null) {
            // Do not open an independent charge just because client changed request key.
            requests.bind(user.id(), "PAY", command, active.id());
            return attempts.view(active.id());
        }

        PaymentAttempt attempt = attempts.create(
            order.id(), order.frozenAmount(), order.currency(),
            providerKeys.newStableKey(), command.paymentMethodToken()
        );
        requests.bind(user.id(), "PAY", command, attempt.id());
        outbox.enqueuePayment(attempt.id());
        return attempts.view(attempt.id());
    });
}

void sendPayment(AttemptId id) {
    PaymentAttempt attempt = attempts.claimForSending(id);
    if (attempt == null) return;

    ProviderOutcome outcome;
    try {
        // Outside database transaction; use stored payload.
        outcome = provider.capture(
            attempt.providerKey(), attempt.frozenProviderPayload()
        );
    } catch (UncertainTransportFailure error) {
        outcome = ProviderOutcome.unknown();
    }

    // Must re-check state: webhook may have arrived first.
    paymentResults.applyVerifiedOutcome(id, outcome);
}
```

In the attempt-reuse branch, a request changing payment method or meaningful data must not be silently applied to the in-flight attempt. The API must return the prior attempt's state or report a conflict per published contract. `requirePayable()` must also distinguish awaiting-result from already-paid states to return a clear outcome to the user.

`applyVerifiedOutcome` must not overwrite blindly. For example, if a webhook already transitioned the attempt to `SUCCEEDED`, a timeout recorded afterward must not pull it back to `UNKNOWN`. A capture result arriving for a canceled order is still recorded in the transaction ledger, without creating a fulfillment command.

## 7. Webhooks, inbox, and reconciliation

### 7.1. Authenticate webhooks before applying business logic

A valid webhook must pass through these steps:

1. Verify the source per the provider's supported mechanism, including signature over the exact raw body and timestamp checks when required by the protocol. The timestamp window must be compatible with how the provider re-signs on redelivery.
2. Verify provider account and environment to avoid applying sandbox or another merchant's events to production data.
3. Write the event to a durable inbox with an appropriate deduplication key. Return accepted only after committing the inbox or equivalent durable processing.
4. Worker reconciles the payment ID or server-generated merchant reference against the stored attempt; verify amount, currency, and capture status.
5. In the business transaction, record the funds and fulfillment intent under deduplication keys; then mark inbox processing succeeded.

Do not mark the inbox "processed" before the business transaction and skip it upon worker restart. Also do not return success before durably storing the event, as the provider may stop retrying after that response.

`order_id` in the payload is only a mapping hint, not sufficient proof. Even signed data may not belong to the right order or the merchant account being processed.

### 7.2. Duplicate events and out-of-order events

The same event ID delivered three times should produce only one business effect. However, a provider can also emit multiple distinct event IDs for the same payment. Therefore, deduplicating by event ID alone is insufficient; additional constraints by transaction and business operation are needed.

Do not apply a "latest timestamp wins" rule if the provider does not guarantee ordering or if the timestamp is not a version of the payment object. Upon receiving pending after succeeded, retain the verified outcome and decide whether additional lookup is needed. Upon receiving conflicting terminal notifications, store evidence and reconcile rather than transitioning state arbitrarily.

### 7.3. Reconciliation is a mandatory recovery path

Reconciliation jobs must find aged attempts in `NEW`, `IN_FLIGHT`, or `UNKNOWN`, then query by existing stable identifiers. Outcomes are routed through the same business-application path as webhooks to share rules and deduplication.

If lookup returns "not found," understand the provider's consistency contract and latency. A single not-found immediately after timeout does not prove no transaction exists. If the provider does not support querying by existing identifiers, the system needs transaction reporting, operational support, or controlled manual handling; do not fabricate lookup capabilities.

Jobs must have load limits, retry schedules, and alert thresholds. After a period without automatic resolution, escalate to a case requiring handling with full links to order, attempt, provider reference, and decision history.

## 8. Designing the failure testing environment

Testing must reproduce **what the provider did** and **what the merchant knows**. A mock that simply throws an immediate timeout does not simulate capturing funds and losing the response.

Use a fake provider or test adapter with an independent transaction ledger and fault-injection points:

- Before the provider receives the request.
- After the provider records the capture but before returning the result.
- After the merchant receives success but before committing the outcome.
- After committing payment status but before delivering the outbox.
- During inbox processing or before the consumer confirms completion.

The fake provider must accurately simulate the idempotency scope of the integration under test. With the same valid key, multiple calls may appear in the request log, yet the transaction ledger contains only one capture. Request count and charge count are two distinct metrics.

Use barriers or latches to coordinate two concurrent requests to the exact contention point, rather than merely using `sleep` and hoping a race occurs. Use a controllable clock to test backoff, leases, and idempotency expiration. A set of integration tests should run against a real test-environment database to verify locks and unique constraints.

Pseudocode example testing lost response after capture:

```java
@Test
void timeoutAfterCaptureDoesNotCreateSecondCharge() {
    fakeProvider.captureThenDropFirstResponse();

    PaymentView first = api.pay(alice, orderId, "client-request-01");
    workers.deliverPaymentOutbox();
    assertEquals(UNKNOWN, attempts.state(first.attemptId()));

    // Changing request key must still not open a competing charge.
    PaymentView second = api.pay(alice, orderId, "client-request-02");
    assertEquals(first.attemptId(), second.attemptId());

    reconciliation.runOnce();
    assertEquals(SUCCEEDED, attempts.state(first.attemptId()));
    assertEquals(1, fakeProvider.capturedChargesFor(orderId).size());
    assertEquals(1, ledger.capturesFor(orderId).size());
    assertEquals(1, fulfillmentIntents.countFor(orderId));
}
```

This test verifies both the provider ledger and merchant data. To confirm fulfillment occurs only once, redeliver the outbox multiple times and verify that the fulfillment consumer also enforces deduplication constraints.

## 9. Failure and abuse scenario matrix

| Scenario | Fault injection or attack behavior | Required outcome |
| --- | --- | --- |
| Provider captures funds then loses response | Record capture in fake provider, then drop response | Attempt uncertain; after reconciliation only one charge and one fund record |
| Two simultaneous clicks | Send two requests through a barrier, using both same and different keys | Only one active attempt; valid requests follow the same in-progress obligation |
| Payload changed under same request key | Keep key, change order or payment method | Reject conflict; do not return wrong result or mutate provider payload |
| Client-side price tampering | Send amount 1 VND for a 500,000 VND order | Do not charge client-modified price; server snapshot is authoritative |
| Paying another account's order | Use Alice to call API with Bob's order ID | Blocked before creating attempt; do not leak Bob's payment status |
| Reading outcome via guessable key | Alice sends request key or attempt ID belonging to Bob | Authorization checks still enforced; no unauthorized cache response |
| Forged webhook | Success payload with invalid signature | Do not update funds, order state, or fulfillment intent |
| Validly signed webhook in wrong context | Wrong merchant account, environment, amount, or currency | Do not apply to order; store trace to handle mismatch |
| Duplicate webhook | Deliver same event ID multiple times, including concurrently | One business effect; handler safely re-processes |
| Two event IDs for same payment | Send two distinct-ID events confirming the same capture | One capture record and one fulfillment intent |
| Out-of-order events | Send succeeded before pending | Do not downgrade verified state or capture extra funds |
| Provider succeeds, merchant commit fails | Inject DB error before result commit | Reconciliation recovers from provider transaction; no new charge opened |
| Commit finishes, process dies before ACK | Stop worker after commit, before job acknowledgment | Redelivery does not duplicate fund recording or fulfillment |
| Webhook never arrives | Drop all success notifications | Reconciliation brings transaction to correct outcome within operational SLA |
| Final decline, no capture | Fake provider returns clearly defined terminal outcome | Attempt `FAILED`; no fulfillment; subsequent attempt created only if order still eligible |
| Prolonged provider outage | Return uncertain errors, slow responses, and throttle | Bounded retries; uncertain state preserved; no request storm |
| Provider key retention expired | Advance clock past idempotency window while attempt still unknown | Do not automatically resend capture based on expired protection key; route to reconciliation/exception handling |
| Order cancellation during payment | Race cancel and capture confirmation at a barrier | Valid serialized outcome: either cancel rejected, or order kept canceled and late funds handled; never fulfill a canceled order |
| Two concurrent refund requests | Both calculate refundable remainder and submit together | Sum of confirmed and reserved refunds does not exceed valid captured amount |

For each row, specify initial conditions, fault injection point, event order, and assertions on the database, provider ledger, outbox, and actual side effects. Checking only API HTTP codes is insufficient to conclude business safety.

## 10. Refunds and post-failure compensation

Refunds are also monetary operations that can time out after the provider executes them. They require their own identifiers, idempotency, uncertain state, and reconciliation. Do not reuse capture keys for refunds.

Within a local transaction, lock the payment transaction or use a conditional update to reserve the amount about to be refunded. In this lesson's model:

```text
refundable_available = captured_amount
                     - confirmed_refunded_amount
                     - pending_or_unknown_refund_amount
```

When the refund succeeds, convert the reservation to confirmed refunded in the same transaction so it is not double-counted. When verified as definitively failed, release the reservation. A timeout is insufficient to release it, because the refund may have occurred.

If the system accidentally charged twice, do not delete the excess transaction from the ledger to make numbers look right. Keep the trail, verify which charge should be refunded, create a controlled refund, and track it to a final outcome. Compensation fixes consequences; it does not replace preventing duplicate charges upfront.

## 11. Observability and operations during provider incidents

A helpful UI should clearly display "verifying payment" and allow the user to check progress. A retry button should resume the current attempt while the outcome remains uncertain. A user timing out must not automatically alter business facts.

Metrics should serve discrepancy detection:

- Number of attempts in uncertain states and their maximum age.
- Timeout rate, retry count, and time from attempt creation to terminal outcome.
- Webhook, outbox, and inbox latency, plus failed event counts.
- Number of provider-captured transactions not yet recorded internally, alongside merchant-recorded captures lacking trustworthy confirmation.
- Count of duplicate constraint violations, amount/currency mismatches, and late-payment canceled orders.

Logs should correlate `order_id`, `attempt_id`, provider reference, and correlation ID. Do not log PAN, CVV, webhook signing secrets, or reusable payment tokens. An idempotency key is not proof of authorization; it also need not be exposed externally if the API has no clear purpose for it.

Run failure testing using test data and test accounts. A fake provider provides exact control over fault intervals; sandbox testing adds evidence of the real integration contract. Do not assume sandbox exhibits all production latency, rate limits, or event mechanics.

## 12. Lab completion criteria

A lab passes when there is evidence that:

1. A timeout after capture creates no additional charge, even when the client changes the request key.
2. Forged webhooks are rejected; duplicate and out-of-order webhooks create no double effects or state regressions.
3. Commit failures and process crashes at critical boundaries recover using durably stored data.
4. Order-level authorization, price checks, and payment matching are not bypassed in retry, cache, or reconciliation paths.
5. Fulfillment occurs only when business conditions are met; order cancellation racing with payment has a clearly defined outcome.
6. Attempts with uncertain outcomes have a reconciliation path, handling deadline, and alert owner.
7. Concurrent or timed-out refunds do not cause total refunded amount to exceed eligible funds.

Record the event sequence and transaction counts observed on both sides for each scenario. The critical evidence is that invariants hold after system recovery, while operators can explain where the money is and what the next action is.
