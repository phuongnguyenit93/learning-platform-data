# Payment retry behavior: retrying payments without creating extra charges

## 1. Payment retry is a question of business semantics

In the Payment Rules chapter, **payment retry behavior** is the set of rules defining when the system may retry, which operation is retried, which identifiers must stay unchanged, and how to handle an unknown outcome from the prior attempt.

An API call failure at the network layer does not prove the collection failed. The provider may have processed the transaction while the response was lost. If the server or user creates a new transaction immediately after a timeout, the customer can be charged twice for the same payment obligation.

Example:

```text
T0: server sends request to collect 500.000 VND for order O1
T1: provider collects successfully, creates transaction C1
T2: connection drops before server receives response
T3: client resends because the screen has no result yet
```

At T3, the right conclusion is "the outcome of the previous submission is undetermined," not "no funds were collected." Safe behavior must keep the link to the previous operation, query or wait for a trusted confirmation source, and resend only when the idempotency contract allows.

The goal of this lesson is to protect the non-duplicate-charging invariant using object-level authorization, state machines, transactions, idempotency, and reconciliation. Merely adding a `try/catch` loop or configuring HTTP client retries is not enough to protect business logic.

## 2. Distinguish payment intent, attempt, and network dispatch

| Concept | Represents | Relationship during retry |
|---|---|---|
| Internal payment intent | Obligation to pay a specific amount, currency, and order version | Remains stable when handling the same obligation |
| Payment attempt | One try at executing payment with a chosen method and context | Can have multiple network dispatches for the same attempt |
| Provider operation | An operation with effects such as authorize, capture, or refund | Each operation needs an identifier and appropriate idempotency key |
| Transport try | One HTTP send or SDK call | Resending does not automatically create a new business intent |
| Provider transaction | Actual transaction at the provider | Ground truth for cash-flow reconciliation, distinct from request ID |
| Client idempotency key | Identifies a retried intent from client to backend | Does not automatically replace the idempotency key sent to the provider |

You do not have to use these exact table or object names. What matters is that the model does not collapse everything into a `retryCount` column or create a new payment after every HTTP error.

In this lesson's primary example, an intent is collected in full via a single charge/capture operation under the provider contract. If the system separates authorize and capture, or has multiple captures, installments, deposits, or split-tender payments, model the obligation and each operation separately. A successful authorization does not mean funds were captured or the order meets `PAID` conditions.

## 3. Business invariants that must hold

### 3.1. Retries preserve the accepted operation

- The same collection operation must preserve its intent, attempt, amount, currency, and corresponding business identifiers.
- The provider-side idempotency key stays stable across resends of the same operation.
- Changing the amount, method, merchant account, or operation type is no longer a pure retry.
- The amount comes from server-accepted data, such as an immutable pricing snapshot; never re-read it from arbitrary client payloads or current catalog prices.

### 3.2. Unknown outcomes must not be turned into definite failures

- Timeouts, dropped connections, or worker crashes do not by themselves produce a final business failure state.
- Exhausting the retry budget only means stopping automatic retries; it does not prove the customer was not charged.
- Sending a cancellation request does not prove the provider canceled successfully and can no longer collect.
- A query result of "not found" suffices as a conclusion only when the source contract guarantees it; data may update with delay or the previous request may still be in flight.

### 3.3. One obligation must not have two uncontrolled active collection paths

In a single full-payment model, allow at most one active attempt capable of collecting funds for the same intent at a time. An attempt with an unknown outcome may still have collected or may yet collect funds, so it must not be ignored merely because it exceeded a UI wait timeout.

Retrying with the same client key does not create a new attempt. Two different client keys must also not bypass the intent's invariant. Switching to another method or provider must wait for a safe outcome on the old attempt, or go through an explicit exception workflow designed for double-collection risk.

### 3.4. Money recording and business effects are not duplicated

A verified capture transaction must not be booked twice just because both a webhook and a synchronous response appear. Marking an order paid in full, emitting events, or granting entitlements must rely on valid monetary records and have their own deduplication mechanisms.

Subsequent refunds or reversals are operations with their own identifiers and lifecycles. Never rewrite capture history as "never succeeded" to hide that funds were collected and then refunded.

## 4. Classify outcomes before deciding to retry

Do not look solely at HTTP status codes and apply one generic rule across all providers. Interpret outcomes per the operation's contract and distinguish transport errors from business states.

| Observation | What can be concluded? | Appropriate behavior |
|---|---|---|
| Success response for collection operation | Evidence per source, though still must match exact transaction and amount | Apply outcome idempotently; do not call to collect again |
| Provider reports processing | Request was received; final outcome not yet available | Wait for webhook or query; do not create a new charge |
| Customer authentication or interaction required | Workflow requiring user participation is incomplete | Return `REQUIRES_ACTION` per model; resume that exact operation when permitted |
| Definite final decline determined | That operation failed per contract and can no longer collect | User may start a new attempt after precondition checks |
| Post-send timeout, lost response, or dropped connection | May have been processed or may not | Mark unknown, keep old identifier, reconcile or safely resend per contract |
| 5xx error | May have failed before or after creating an effect | Do not assume uncollected; use idempotency policy and query |
| Rate limit or wait request | Must not flood; request processing semantics depend on source contract | Respect backoff/wait time and budget; do not rotate keys to bypass limits |
| Invalid parameters or configuration | Resending the exact request usually will not self-heal | Stop blind retries, fix root cause; determine previous outcome before changing operation |
| Integration authentication error | Requires fixing server permissions or credentials | Do not loop infinitely and do not create a new payment obligation |

A decline code requiring additional user authentication must not be treated as a network error for the SDK to loop automatically. Similarly, a merchant configuration error must not be handled by silently routing funds to a different merchant.

The backend should normalize outcomes into sufficiently clear internal categories while retaining source codes and references for investigation. Never let the client set `retryable = true` and force the server to execute again.

## 5. State machine for attempts and retry work

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> SUBMITTING: Persist intent to dispatch operation
    SUBMITTING --> PROCESSING: Source confirms processing
    SUBMITTING --> REQUIRES_ACTION: Customer interaction required
    SUBMITTING --> SUCCEEDED: Collection operation verified succeeded
    SUBMITTING --> FAILED_FINAL: Definite final failure verified
    SUBMITTING --> UNKNOWN: Dispatch outcome unknown
    UNKNOWN --> PROCESSING: Query shows processing
    UNKNOWN --> REQUIRES_ACTION: Interaction determined required
    UNKNOWN --> SUCCEEDED: Verified collected
    UNKNOWN --> FAILED_FINAL: Verified unable to collect from this operation
    PROCESSING --> SUCCEEDED: Valid final success outcome
    PROCESSING --> FAILED_FINAL: Valid final failure outcome
    REQUIRES_ACTION --> PROCESSING: Continue exact authentication workflow
    REQUIRES_ACTION --> FAILED_FINAL: Workflow ended in failure per contract
```

This is an illustrative state machine for a collection operation within the stated scope. Status names at the provider may differ; the adapter must map according to actual semantics.

`UNKNOWN` indicates that the outcome of the dispatch could not be determined. If it is already known for certain that the provider is processing, a later query timeout does not erase that fact: keep `PROCESSING` and log the failed check separately.

Separate attempt state from background job state:

```text
Attempt outcome: UNKNOWN or PROCESSING
Retry work:      SCHEDULED / RUNNING / BUDGET_EXHAUSTED / NEEDS_RECONCILIATION
```

That way, exhausting the automatic budget does not force the system to flip the attempt to `FAILED_FINAL`. A late-arriving success response is still processed on its proper basis.

The diagram also does not mean discarding every event that conflicts with a final state. If reliable evidence arrives showing funds were actually collected after an earlier failure conclusion, store the transaction and route it to reconciliation. Never drop cash-flow facts just because a code branch considers the state terminal.

## 6. Design idempotency keys and immutable operation data

### 6.1. Keys at two different boundaries

| Boundary | Key and scope | Goal |
|---|---|---|
| Client → backend | Tenant, principal, operation, client key, and fingerprint | Do not create a new intent/attempt on resent requests |
| Backend → provider | Provider account, environment, operation, and provider key | Provider recognizes the same operation across multiple dispatches |
| Message → consumer | Event ID and business-effect identifier | Do not re-apply outcomes or entitlements |

A provider key can be derived from the attempt identifier and operation type, such as a stable representation of `attemptId + CHARGE + operationRevision`. Exact string format must obey the provider's limits and contract. Never put personal data or payment secrets into keys.

Do not generate a new UUID inside each retry function execution. The key must be durably persisted before the first network dispatch. A worker that restarts or migrates machines must still locate the same key.

Authorize, capture, and refund are distinct operations; do not share keys across them arbitrarily. Conversely, retrying the same capture must not create a new capture operation just to get a different key.

### 6.2. Fingerprints must represent the accepted intent

Inputs that typically need binding include:

- Tenant, order/payment intent, and payment obligation revision.
- Pricing snapshot, amount, and currency.
- Payment method or permitted usage reference.
- Operation type and chosen provider routing/account.

Do not include fields that vary purely per request—such as tracing IDs or HTTP signature timestamps—in the business fingerprint if they do not alter the intent. Also do not store raw sensitive payloads solely for comparison.

Same client key with a different fingerprint must be rejected with a conflict. Same provider key with a different payload may be rejected by the provider or trigger contract-specific behavior; the system should avoid reaching that situation by not mutating already-sent attempts.

### 6.3. Idempotency guarantee lifetimes have direct impact

Do not assume provider keys are remembered forever. Once the guarantee window expires, resending the same key string may no longer be treated as the same operation. Record dispatch timestamps and guarantee windows per contract, and decide retries within the safe window.

An old attempt with an unknown outcome past that window requires reconciliation via source reference/transaction or an exception workflow. Never use "the key is still the same" as the sole reason to resend. Internal idempotency records also need sufficient retention and business constraints so late retries cannot create duplicate charges after key records are purged.

## 7. Data model protecting retry decisions

| Group | Illustrative fields | Business security meaning |
|---|---|---|
| Payment intent | `intentId`, tenant, owner, order, snapshot/revision, amount, currency, state, version | Fixes the obligation and controls who may pay |
| Payment attempt | `attemptId`, intent, method reference, provider/account, state, version | Prevents confusing network dispatches with new payments |
| Provider operation | `operationId`, type, provider key, fingerprint, immutable request reference | Recovers the exact operation after crashes or retries |
| Dispatch/retry | dispatch count, first dispatch, `nextRetryAt`, deadline, lease, stop reason | Controls load and preserves job history |
| Source observation | verified source, event/reference, state, received time, reconciliation result | Unifies responses, webhooks, and queries |
| Monetary record | Provider account, transaction/capture ID, effect type, amount, currency | Prevents double-crediting and detects over-collection |
| Command record | Client key scope, fingerprint, result handle | Returns the same operation for repeated requests |
| Outbox/inbox | Event ID and publish/apply status | Coordinates post-commit effects |

Never store PANs, card security codes, access tokens, or secret data in retry logs. For payment methods, use protected references and proper access controls; an existing reference does not prove the caller has permission to use it.

Useful storage constraints include uniqueness on client key scope, uniqueness on provider key within the appropriate account/environment/operation scope, and uniqueness on provider monetary-effect identifiers. The rule of at most one active chargeable attempt must be enforced via locks, conditional updates, or constraints suited to the database and state model.

Uniqueness on request keys does not replace the intent invariant. Two requests using two different client keys can still try to create two attempts if the service only checks idempotency without protecting the intent.

## 8. Java example: creating or resuming the same payment

The snippet below illustrates the application layer and storage ports, not a standalone compilable class. It uses a local transaction for intent, attempt, command, and outbox; no network call to the provider happens inside this transaction.

```java
PaymentView startOrResume(PayCommand command, AuthenticatedActor actor) {
    return transactions.required(() -> {
        var intent = intents.lockAuthorizedIntent(
                actor.tenantId(), actor.userId(), command.intentId());
        authorization.requirePay(actor, intent);

        var claim = commands.claimOrRead(
                actor,
                "PAY_INTENT",
                command.idempotencyKey(),
                fingerprints.forPay(command));

        if (claim.isCompleted()) {
            return views.currentStatusOfAuthorizedPayment(
                    claim.paymentHandle(), actor);
        }

        if (intent.isPaid()) {
            var view = views.forPaidIntent(intent);
            commands.complete(claim, view.paymentHandle());
            return view;
        }

        rules.requireCurrentPayableRevision(intent, command);
        authorization.requirePaymentMethod(actor, command.methodReference());

        var blockingAttempt = attempts.findChargeableOrUnresolved(intent.id());
        if (blockingAttempt != null) {
            rules.requireSameOperationOrBlockMethodChange(
                    blockingAttempt, command);
            var view = views.forExistingAttempt(blockingAttempt);
            commands.complete(claim, view.paymentHandle());
            return view;
        }

        rules.requireNewAttemptAllowed(intent);
        var attempt = attempts.createFromTrustedIntent(
                intent, command.methodReference(), routing.forIntent(intent));
        var operation = operations.createChargeWithStableKey(attempt);

        attempts.insert(attempt);
        operations.insert(operation);
        intents.attachActiveAttempt(intent, attempt);
        outbox.appendChargeRequested(operation);

        var view = views.forCreatedAttempt(attempt);
        commands.complete(claim, view.paymentHandle());
        return view;
    });
}
```

Important conditions:

- The intent lock or equivalent mechanism must be respected by all attempt-creation paths, including background jobs and method-switching flows.
- `claimOrRead` needs uniqueness and real contention handling in the adapter; same key with a different fingerprint is rejected.
- Completed retries must return the same payment handle after checking permissions. The current view is read from server state so a stale "processing" response is not returned forever.
- `findChargeableOrUnresolved` must include attempts with unknown outcomes, not only attempts with an actively running worker.
- `requireSameOperationOrBlockMethodChange` must not silently swap the new method onto an old operation. If a differing intent is blocked, the response should clearly state an active payment requires resolution.
- Amount, currency, provider routing, and operation keys are fixed from accepted data, never mutated in place during retries.
- Failures writing attempt, operation, outbox, or command result must roll back all local changes.

With separated authorize/capture, separate services and operations are needed for each phase along with dependency checks. Do not reuse the illustrative snippet as a new charge command after every customer authentication step.

## 9. How workers retry when crashes can happen at any point

A safe worker must assume the process can stop before sending, after sending, or after the provider processed it but before saving the result.

```text
1. Claim work using an appropriate lease/contention mechanism.
2. Read the immutable operation and latest state.
3. If a valid final outcome already exists, do not resend the charge.
4. Check deadline, budget, and idempotency guarantee validity.
5. Durably record dispatch preparation per design.
6. Send using the same provider key and same business content.
7. Pass the response or error observation into the unified result handler.
8. If outcome is unknown, schedule query/reconciliation or safe retry.
```

Writing "preparing to send" before the network call does not prove the request went out. Writing "sent" after the network call still leaves a crash window before the write. Because an ordinary database transaction cannot span external provider effects, idempotency or an equivalent boundary mechanism plus reconciliation are required.

Leases reduce duplicate worker runs, but do not guarantee an old worker has stopped executing a request when its lease expires. When a new worker takes over, it still uses the same operation and provider key. Fencing/versioning controls local updates; it does not recall a request already on the external wire.

Late-returning outcomes must not overwrite a verified success with an old timeout status. State writes require version checks or semantically valid merge rules. If real monetary evidence arrives from an old worker, still pass it through source recording so the transaction is not lost merely because the lease moved on.

If the provider does not support idempotency or equivalent unique references, local locks and outboxes are insufficient to prove resending will not charge again. When the outcome is unknown, restrict automatic resends and use contract-supported query/reconciliation capabilities. Never advertise "charged exactly once" based solely on running one worker at a time.

## 10. Backoff, jitter, and retry budgets

Retrying too fast can amplify incidents: many clients and workers repeatedly calling a degraded provider. Per-operation budgets, overall deadlines, and increasing delays with jitter are needed.

An illustrative formula:

```text
retryIndex = 0 for the first retry
cap        = min(maxDelay, baseDelay × 2^retryIndex)
jitter     = random in range [0, cap]
delay      = max(jitter, minimum valid wait requested by source)
```

A learning example might set `baseDelay` to 500 ms and `maxDelay` to 30 seconds. These are just numbers to illustrate the formula; actual policy depends on provider limits, operation type, and acceptable business wait times.

Explicitly specify:

- Whether the limit counts total dispatches or only retries.
- Total deadline for automatic operations and when to transition to reconciliation.
- Shared budget across SDK retries, HTTP clients, workers, and queue retry mechanisms.
- Wait times requested by the source, if supported, must be interpreted accurately and not ignored merely because local `maxDelay` is smaller.
- If the next send exceeds the deadline or idempotency guarantee window, stop automatic sending instead of clamping the delay down to squeeze it in.
- Outcomes requiring customer interaction must not become retry loops without a user present.

If an SDK retries three times on its own and the worker retries multiple rounds, actual requests can far exceed the number configured at any single layer. Retry counts must be observable at the operation level, not only within a single process run.

Exhausting the budget should lead to a work state like `NEEDS_RECONCILIATION`, preserving the attempt's uncertainty. The UI should not switch to "definitely unpaid" just because the backend stopped automatic retries.

## 11. Unifying responses, webhooks, and queries without double-crediting

Synchronous responses, webhooks, and query results can all report the same transaction. They should pass through one unified result-reconciliation pipeline sharing the same invariants, instead of each branch updating the order in its own way.

Before recording success, verify:

1. Source or query channel matches the integration contract and the right provider account/environment.
2. Transaction links to the exact internal intent, attempt, and operation created.
3. Effect type matches the expected operation; authorization is not recorded as capture.
4. Amount and currency match the obligation or permitted portion of the obligation.
5. Transaction and effect identifiers have not been recorded previously.

Within a single-database scope, the application flow might execute:

```text
Store/deduplicate source observation
  → lock or version-guard intent/attempt
  → cross-check transaction and monetary invariants
  → insert monetary record with unique key on source effect
  → update attempt outcome and obligation satisfaction level
  → update order status if conditions are met
  → write history and corresponding outbox
  → commit
```

A webhook ID is not always the monetary effect ID. Two webhooks with different IDs can describe the same capture. Conversely, two different captures for the same intent are two real cash flows; do not drop one just because the order is already `PAID`.

If over-collection occurred due to a bug or an exception flow, save both transactions, prevent granting duplicate entitlements, and route to reconciliation/refund workflows per policy. Never ignore the second transaction as a false duplicate, nor automatically send multiple refunds when receiving the same webhook again.

A webhook arriving before the synchronous response is normal. Once the webhook finalizes success, a later-arriving response or network error must not downgrade the state to failed. Conflicting source events must be stored and resolved on evidence, not solely by message arrival order.

## 12. Switching methods, cancellation, and manual retries

### 12.1. When is creating a new attempt allowed?

A new attempt may be created when the obligation still has an unpaid balance and the previous attempt is verified as no longer able to collect under the contract, or was safely canceled with appropriate evidence. Re-check permissions, revision, amount, and new method conditions.

A definitively failed attempt can have its history preserved while a new attempt gets a new identifier/key. That differs from changing the key of a timed-out request to try one's luck.

If the old outcome is still unknown and business rules force accepting another method, a concrete exception workflow is needed: who has decision authority, how both funding sources are tracked, how over-collection is detected, and how late funds are handled. An ordinary "retry" button should not trigger this exception automatically.

### 12.2. Local cancellation does not cancel an in-flight request

The user closing the window, the frontend aborting the request, or the backend marking expiration does not prove the provider-side operation stopped. If cancellation is needed, record the intent and track cancellation outcomes via the source workflow.

Do not open a new attempt merely because a cancel command was sent. Charge and cancel commands can race; actual outcomes must be reconciled. If funds were collected for an order that can no longer proceed, move to appropriate funds/order handling rather than pretending funds were never collected.

### 12.3. Admin tools must also preserve invariants

Manual retries must select an existing operation, display its amount/method/unknown status, and reuse the key when retrying the same operation. Do not provide an arbitrary action flipping `UNKNOWN` to `FAILED_FINAL` to clear the way for a new charge.

Exception actions require dedicated permissions, justification, verification basis, and proper audits. Directly editing status in the database and re-running a job can break both idempotency and reconciliation.

## 13. UI and API behavior before a final outcome exists

The frontend should send a stable client key for the same intent, retain the server-returned payment handle, and read status from the backend. Refreshing the page or reopening the app should not automatically create a new charge.

The API can return a processing status along with a tracking identifier instead of holding the request open until timeout. Clearly distinguish outcomes for the user:

| Authoritative state | Information that can be displayed |
|---|---|
| Processing or outcome unknown | System is checking; continue tracking the current transaction |
| Interaction required | Complete the authentication step or action provided for that attempt |
| Succeeded | Payment recorded for the corresponding obligation |
| Final failure | May start a new payment attempt if the server confirms it is still permitted |
| Needs reconciliation | Cannot conclude automatically; display reference code and support workflow |

Never treat a redirect to a success page or a local browser variable as proof of payment. Never trust client-declared `paid=true`, `amount`, or transaction ID without reconciling against an authoritative source.

Disabling the pay button helps reduce accidental UI double-clicks, but the backend must still defend against direct requests, multiple tabs, other apps, and concurrent jobs. Losing the client key must also not break the intent's invariants.

## 14. Testing by failure scenario and business logic attack

| Scenario | Setup and action | Outcome to prove |
|---|---|---|
| Collection succeeded but response lost | Provider creates C1 then simulates timeout; client resends | Same attempt/operation/key; only one collection effect accepted |
| Crash before send | Worker logs dispatch preparation then stops before network call | New worker recovers exact operation and creates no new intent |
| Crash after source processing | Provider finishes, worker stops before saving | Retry or query retrieves result using same identifier; no independent recharge |
| Same client key | Concurrently send multiple requests with same fingerprint | Same payment handle; does not create multiple attempts |
| Same key, different intent | Change amount, method, or revision while keeping key | Conflict rejected; does not modify sent operation |
| Different client keys | Two tabs send two keys for the same intent | Lock/version/intent invariant prevents two uncontrolled chargeable attempts |
| Webhook arrives first | Deliver success webhook before returning response | One monetary record, one business outcome; response does not downgrade state |
| Duplicate webhook | Send same event multiple times and multiple events for same capture | Deduplicated at both event and monetary-effect layers as appropriate |
| Late-arriving error | Record success first, then receive timeout from old worker | Does not transition to FAILED or UNKNOWN from stale observation |
| Expired lease | Old worker still sends while new worker takes over | Same operation/provider key; local updates protected; late transaction not lost |
| Budget exhausted | Perform safe queries/sends with no final outcome | Stops automatically, stays unknown, moves to reconciliation; never claims unpaid |
| Key guarantee expired | Simulate unknown attempt past source idempotency window | Does not automatically resend solely because key string matches; reconciliation path exists |
| Query not found yet | Source does not return transaction yet due to lag | Temporary "not found" not treated as proof to open a new charge |
| Rate limit | Source requests wait while multiple jobs retry | Does not send earlier than requested, no retry storm or key rotation to bypass limits |
| Authentication required | Source returns user interaction required | Does not auto-loop charges; continues exact workflow with same operation link |
| Wrong permissions | Submit another user's/tenant's intent or method reference | Cannot create, retry, or read payments out of scope |
| Price tampering | Client sends lower total or catalog changes between tries | Operation keeps accepted obligation; client payload does not decide charge amount |
| Method switch while unknown | Old attempt times out; user picks a new method | Blocked or follows explicitly defined exception workflow |
| Racing cancellation | Send cancel while charge request is still processing | Source outcome reconciled; never assumes cancel prevented collection |
| Actual over-collection | Two captures with different IDs both returned for intent | Both cash flows stored, over-collection detected, exception handled without dropping transaction |
| Local transaction failure | Inject failure when writing monetary record/order/outbox | No `PAID` state or success effect out of sync with monetary records |
| SDK and worker both retry | Enable retries at multiple layers and inject continuous errors | Operation-level budget bounds total actual requests |

For lost-response scenarios, the mock provider must actually record a transaction before inducing a timeout; simply throwing an exception before any processing fails to test double-charging risk. For race conditions, use synchronization points so requests or workers enter the critical section simultaneously.

Tests must inspect provider operation identifiers, number of effects created at the mock source, internal monetary records, intent/order states, and outbox. Counting HTTP requests is not equivalent to counting charges: multiple requests can be valid for one idempotent operation, while a single request can time out after already collecting funds.

## 15. Auditing and reconciling a suspicious retry

Audit logs should connect tenant/order, intent, attempt, operation, provider account, storable provider keys or references, client commands, source transactions, and outcome observations. Record dispatch timestamps, reception timestamps, retry/stop reasons, remaining budget, and decisions to create new attempts.

Track the `UNKNOWN` rate, attempts awaiting reconciliation, age of unknown states, fingerprint conflicts, times a provider key was reused with mismatched payloads, over-collections, and operations exceeding budgets. These metrics surface logic flaws that HTTP success rates cannot fully expose.

When investigating a suspected duplicate charge, start from the payment obligation and trace every attempt and source transaction instead of looking only at the last request. Determine which dispatches were retries of the same operation, which accidentally created new operations, which funds were actually collected, and which effects were applied. All subsequent adjustments must preserve audit trails so payment history remains explainable after the incident.
