# Payment state transitions

A payment transaction does not become valid merely because the request has a valid signature or an API returned success. The system must also ensure that **the right object, the right amount, and the right business conditions** transition to the next state. If these steps are skipped, an order can be shipped without collecting funds, charged twice, or refunded more than was collected.

In the **Payment Rules** chapter, this lesson focuses on the payment state machine and the invariants protecting it. The content connects object-level authorization, transactions, idempotency, and testing for business logic abuse. The states and pseudocode below are an illustrative business model; in real integrations, they must be explicitly mapped to the contract of the payment method and provider in use.

After this lesson, you will be able to:

- Distinguish payment intent, attempt, authorization, capture, and refund.
- Identify the preconditions, evidence, and effects of each state transition.
- Handle unknown-outcome states without automatically creating duplicate collections or refunds.
- Synchronize API responses, webhooks, and reconciliation under the same invariants.
- Design fulfillment based on confirmed payment outcomes.

## 1. Do not cram everything into a single status column

### 1.1. Objects have different lifecycles

| Object | Role | Key distinctions |
| --- | --- | --- |
| Payment intent | Intent to pay a specific monetary obligation | Bound to order/invoice, pricing version, amount, and currency |
| Payment attempt | One try at executing the intent via a method | One intent can have multiple attempts, but must not collect beyond the obligation |
| Authorization | Approved permission or limit for potential later capture | Being authorized does not mean captured |
| Capture | Operation collecting part or all of an allowed amount | Has its own identifier and outcome |
| Void | Canceling the unused portion of an authorization per integration capability | Not a refund of captured funds |
| Refund | Returning part or all of an eligible collected amount | Does not erase capture history |
| Dispute/reversal | Dispute or adjustment imposed by payment scheme mechanisms | Requires its own model and basis; do not fake as an arbitrary refund |

An `AUTHORIZE_ONLY` attempt can succeed while the order is still ineligible for shipping because funds have not been collected. Another attempt on the same intent can fail without erasing a previously succeeded collection.

Authorization, capture, and refund are not synonyms for "payment finished." Immediate-collection methods might not expose a separate authorization to the application; the model must accurately reflect the actual method.

### 1.2. One summary status cannot replace numbers

An obligation can simultaneously have:

```text
captured_amount = 1.000.000
refunded_amount = 200.000
refund_pending_amount = 100.000
dispute_status = OPEN
```

Storing only `status = REFUNDED` loses the distinction between full refund, partial refund, and in-progress refund.

Separate monetary facts, per-operation states, and display states. Statuses like `PARTIALLY_CAPTURED` or `PARTIALLY_REFUNDED` are typically derived from confirmed figures and conditions.

### 1.3. Define trusted sources of evidence

Do not use the following data as evidence that funds were collected:

- Query parameters on the return page, such as `success=true`.
- `paymentStatus` or `amountPaid` values sent by the client.
- The fact that the user passed an authentication screen.
- An HTTP `2xx` that only acknowledges task acceptance.
- A well-formed webhook that has not been verified and cross-checked.

Evidence must come from a verified outcome of an authoritative payment source, bound to the exact operation, merchant account, environment, amount, and currency. The UI only displays states determined by the backend.

## 2. Monetary invariants and transition permissions

### 2.1. Financial identifiers and contents must be fixed

An operation must know at minimum:

```text
tenant_id
payment_intent_id
operation_id
operation_type
amount
currency
merchant_account
environment
source_reference
idempotency_scope + idempotency_key
request_fingerprint
```

Amount and currency are determined by the server from the finalized monetary obligation. If the cart or pricing changes, use a controlled intent update workflow or create a new version; never silently mutate the amount of an already-sent operation.

Use integers in the currency's smallest unit or an exact decimal type with defined rules. Do not use floating-point numbers. Check positivity, value range, and overflow before calculating or writing data.

Provider IDs must be mapped within the right provider, merchant account, and environment scope. Never let a test outcome or a transaction in a different merchant mark a live order paid.

### 2.2. Captures must not exceed active collection authority

For an authorization in a model supporting partial captures, let:

```text
A   = total capture limit approved for the authorization
C_a = total succeeded captures belonging to that authorization
K_a = total capture authority currently held by operations without a final outcome

Conditions when claiming a new capture of amount x:
    x > 0
    C_a + K_a + x <= A
    authorization still permits capture
```

The final condition includes time validity, void status, capture count limits, and integration rules. Arithmetic does not turn an expired authorization back into a usable one.

Not every provider allows multiple captures. A final capture may close the remaining portion of the authorization so it can no longer be used. The system must know when remaining authority has been closed, rather than deciding solely from `A - C_a`.

Refunds do not automatically restore old capture authority. If 1,000,000 was captured and 200,000 was refunded, you cannot automatically capture another 200,000 on the exhausted authorization.

### 2.3. Refunds must not exceed refundable funds

For a capture in a basic model without disputes yet:

```text
C_t = succeeded capture amount of that transaction
R_t = total succeeded refunds
K_r = total amounts claimed by refunds without a final outcome

Conditions when claiming a new refund of amount y:
    y > 0
    R_t + K_r + y <= C_t
```

Business limits can be stricter, such as only refunding the portion of canceled or validly returned line items. When disputes, reversals, adjustments, or method restrictions exist, incorporate the relevant rules rather than relying only on the basic formula.

Refunds in `PENDING` or `UNKNOWN` still hold refund budget. A timeout is not a reason to release budget and create another refund that could result in an extra payout.

### 2.4. Prevent duplicate collection at the monetary-obligation level

A unique constraint on the idempotency key only blocks retries using the same key. If a user changes keys, switches methods, or switches providers while the previous collection's outcome is unknown, the system still risks double collection.

Collection authority must be managed at the payment intent or invoice level, checking amounts already collected and unresolved collection commitments. Do not let each attempt determine the remaining balance from a stale copy.

One design allows only one unresolved collection flow at a time. If multiple flows are permitted, allocate a shared collection budget and handle late-success risks. When transitioning authority from an attempt to a capture, do not double-count the same collection authority at both levels.

### 2.5. Object-level permissions always accompany the state machine

Being logged in does not mean permission to capture or refund every transaction.

- Buyers may create attempts for orders under their ownership/rights.
- Services permitted to capture must have appropriate merchant, tenant, and basis scope.
- Refund staff must hold permission on the transaction and within corresponding limits.
- Exceptions may require approval; the approval must bind to the exact amount, currency, and object.
- Status-read and result-replay endpoints must still enforce permissions.

Do not trust `tenantId`, `approved=true`, or `actorId` supplied by the client. References to other authorizations, captures, or orders must undergo full relationship checks.

## 3. Build per-object state machines

### 3.1. Lifecycle of an asynchronous operation

Capture, refund, or void can use an illustrative state framework:

```text
CREATED -> PROCESSING -> PENDING -> SUCCEEDED
                |          |
                |          +----> FAILED_FINAL
                |
                +-> UNKNOWN -> PENDING / SUCCEEDED / FAILED_FINAL
                |
                +-----------> SUCCEEDED / FAILED_FINAL
```

| State | Meaning | May a new monetary effect be created again? |
| --- | --- | --- |
| `CREATED` | Operation and necessary local claims persisted | Worker executes that exact operation |
| `PROCESSING` | Attempting to send or process; no final conclusion yet | Do not arbitrarily create a new replacement operation |
| `PENDING` | External source confirmed processing is underway | Continue tracking the same identifier |
| `UNKNOWN` | Unable to determine whether the request was applied | Retry/query per deduplication mechanism, keep claim |
| `SUCCEEDED` | Evidence confirms requested effect succeeded | Do not re-apply the same effect |
| `FAILED_FINAL` | Final evidence shows that operation produced no successful effect | Release claim only upon verified decision |

`PROCESSING` does not prove the request reached the provider. A process can crash after sending but before saving the response. Mechanisms to detect stuck operations and verify outcomes are needed, without relying on whether the old worker is still alive.

Pre-send validation errors, definite declines with final outcomes, and timeouts are distinct categories. Do not lump them all into `FAILED`.

### 3.2. Authorizations must manage validity and remaining authority

An authorization may be active, partially used, closed after a final capture, voided, or expired. Concrete states must match the payment source.

| Event or decision | Change to model |
| --- | --- |
| Authorization approved | Record collection authority, currency, source, and validity conditions |
| Partial capture succeeded | Increase captured total; update remaining permitted portion per policy |
| Final capture or authority exhausted | Close further capture authority |
| Void succeeded | Close unused authority per authoritative outcome |
| Expired | Do not issue new captures based on expired authority |
| Capture/void outcome unknown | Hold pending operation state; do not infer an opposite outcome |

Voiding an authorization does not erase a succeeded capture. If funds were collected and must be returned, use an appropriate refund or adjustment workflow instead of turning the capture into "never collected."

### 3.3. Final states belong to the specific operation

One failed attempt must not turn the entire intent into unpaid if another attempt already captured successfully.

A succeeded capture is preserved as a financial event that occurred. If a subsequent reversal or adjustment happens, record it via the corresponding event/operation and update summary state per model; do not delete the old capture.

If new evidence conflicts with a conclusion previously considered final, retain the evidence, reconcile, and handle the exception. Do not discard a real collection result just because a local column says `FAILED_FINAL`; nor blindly assume every later event is more accurate.

### 3.4. Display states must accurately reflect business reality

Labels such as "awaiting verification," "processing," "limit held," "partially collected," "paid in full," and "partially refunded" should be derived from the model above.

Do not assign an integer ordering like `CREATED=1, PAID=2, FAILED=3` and simply take the largest number. Monetary state is not a linear scale, and outcomes of different operations must not overwrite each other.

## 4. Specify each state transition as a business decision

A state transition specification should include: target object, before-state, authorized principal, preconditions, evidence, after-state, and effects to commit.

| Decision | Key preconditions | Valid effect |
| --- | --- | --- |
| Create capture | Valid permissions, authorization still usable, sufficient collection budget at all relevant levels | Create operation and reserve collection authority; do not record as collected funds yet |
| Confirm capture success | Evidence from right source, right operation, right amount and currency | Record collection effect once; convert corresponding claim to collected total |
| Confirm capture final failure | Final outcome confirming that operation produced no collection effect | Close operation and release claim exactly once |
| Create refund | Real capture exists, valid refund basis, sufficient refund budget, valid permissions | Create refund obligation/operation and reserve budget |
| Confirm refund success | Right operation, source capture, and authoritative outcome | Increase refunded total once, consume claim |
| Request void | Right authorization and cancelable remainder, competing captures arbitrated | Create void operation; do not consider voided just by sending request |
| Cancel order | Order permissions and state machine allow it | Block new collection intents per policy; resolve in-flight operations |
| Authorization expired | Validity basis matching integration | Block new captures; still reconcile captures awaiting outcomes |

This table prevents shortcuts like `POST /payments/{id}/status` with body `{"status":"CAPTURED"}`. Clients may submit valid intents, while the server validates and executes state transitions.

An order cancellation command has no authority to declare that an already-sent external capture request never happened. Coordinate closing new flows, verifying old flows, and creating compensation if a collection occurs that no longer serves the order.

## 5. Operation creation transaction: reserve authority first, collect for real afterward

### 5.1. Illustrative capture flow

Below is **pseudocode**, not a directly runnable Java API:

```text
requestCapture(context, command, idempotencyKey):
    principal = authenticate(context)
    references = resolveAndAuthorizeReferences(principal, command)
    approvedPlan = resolveApprovedCapturePlan(references, command)
    validateMoneyAndCurrency(approvedPlan)

    fingerprint = canonicalBusinessFingerprint(
        authorizationId,
        intentId,
        invoiceVersion,
        amount,
        currency,
        merchantAccount
    )

    response = transaction:
        request = claimIdempotency(
            principal.scope,
            idempotencyKey,
            fingerprint
        )

        if request.alreadyExists:
            require request.fingerprint == fingerprint
            require principal may read request.operation
            return request.savedResponse

        intent = lockPaymentIntent(references.intentId)
        authorization = lockAuthorization(references.authorizationId)

        recheck object relations and current permissions
        require intent still permits this capture plan
        require authorization permits a new capture
        require enough shared collection budget
        require enough authorization capture budget

        claimCollectionAndAuthorizationBudget(amount)

        operation = createImmutableOperation(
            type = CAPTURE,
            state = CREATED,
            amount = approvedPlan.amount,
            currency = approvedPlan.currency,
            source = approvedPlan.authorization
        )

        appendAudit(operation, principal, approvedPlan)
        appendOutbox(EXECUTE_PAYMENT_OPERATION, operation.id)

        response = pendingResponse(operation.id)
        saveIdempotentResponse(request, response)

    return response after successful commit
```

Once created, the operation's contents must suffice for retries without re-fetching current prices from the client. If a different amount must be captured, make a new decision per rules and remaining budget; do not edit the request of an `UNKNOWN` operation.

When multiple objects must be locked, capture, void, and adjustment paths must follow a uniform lock order. When using conditional updates or optimistic locking, check conflicts and re-evaluate rather than proceeding on stale state.

### 5.2. Storage constraints supporting logic

Useful constraints include:

```text
UNIQUE (tenant_id, caller_id, idempotency_key)
UNIQUE (provider, environment, merchant_account, provider_operation_id)
UNIQUE (operation_id, financial_effect_type) for appropriate final effects
FOREIGN KEY operation -> intent / authorization / source capture
CHECK amount > 0 and non-negative balances per model
```

These lines illustrate constraint concepts, not complete DDL. If a provider has multiple ID layers or an operation produces multiple component effects, unique keys must reflect their exact scopes.

Unique constraints alone do not enforce total capture or refund sums across multiple rows. Totals and claims must be protected via transactions, locks, or appropriate atomic updates.

Idempotency records, operations, claims, and outbox entries must commit together. If writing the outbox fails, do not leave behind an operation holding budget without a designed execution or recovery path.

## 6. Calling the provider and handling uncertain outcomes

### 6.1. Do not hold database transactions during network calls

The worker picks up saved work, reads the immutable operation, and sends the external request. Worker locks/leases coordinate execution; they do not replace monetary-effect idempotency.

An illustrative cycle:

```text
1. Read created operation and valid claim.
2. Send request with the operation's stable provider idempotency key.
3. Receive outcome or communication error.
4. Persist outcome through the unified state-transition handler.
5. If outcome is unknown, continue retry/query/reconciliation on the same operation.
```

The provider key must be bound to the operation, not generated anew on each worker run. Retries preserve business-meaningful content and obey the integration's deduplication contract.

If external deduplication has a retention window, after that window expires do not blindly resend an unknown-outcome request as if it is guaranteed to be deduplicated. Query, reconcile, or handle as an exception per actual capabilities.

### 6.2. Classify results by meaning, not only HTTP status codes

| Observed outcome | Handling |
| --- | --- |
| Evidence operation succeeded | Apply success transition and effect exactly once |
| Provider confirms processing | Record `PENDING`, continue tracking |
| Final decline with clear contract meaning | Record final failure and release claim appropriately |
| Timeout or lost connection | `UNKNOWN` if no final evidence; keep claim |
| Server error or unclear response | Determine whether it may have been applied; do not assume failure |
| Payload mismatches operation | Retain evidence, block automatic effect, and open reconciliation |

Do not hardcode that every `4xx` is a final failure and every `5xx` can be retried as a new request. Evaluate the response's meaning under the integration contract and the sent operation.

A "no response received" message is a fact about communication, not a fact that funds were not collected.

### 6.3. Additional authentication flows still do not grant authority to the client

If an attempt requires additional user authentication, the backend can return the allowed next step. After the user returns, the backend must verify the result through the payment source.

Do not accept an arbitrary token or completion flag and update the intent to paid. The authentication step must bind to the exact attempt, monetary contents, and access scope; nor does it permit changing the amount of an in-flight operation.

The return page can display "confirming payment" while the backend waits for results. Closing a tab does not cancel a charge already accepted by the provider.

## 7. Webhooks: verify origin before evaluating state-transition rights

### 7.1. A valid signature is not enough to mark paid

A webhook must be verified across multiple layers:

1. Verify origin per the integration contract, on the exact raw data needed for signature checking.
2. Verify endpoint context, provider, merchant account, and environment.
3. Locate the operation or source object via server-managed mappings.
4. Cross-check effect type, amount, currency, and relationship to the intent.
5. Enforce state machine preconditions and deduplication constraints.
6. Write effects, total updates, and outbox within the appropriate transaction.

If the signature scheme has a replay-protection window, apply that mechanism properly. Delivery time and business occurrence time are two different pieces of information; valid late events must not be turned into stale states solely based on timestamp.

A signed payload can still belong to another transaction, reflect only an authorization, or contain metadata insufficient to establish a financial relationship. Never use `metadata.orderId` alone as proof of order payment.

### 7.2. Durable acceptance and applying exactly one effect

A design can verify and write to the inbox first, then process asynchronously:

```text
Webhook ingress:
    verify authenticity and delivery context
    persist inbox event with a scoped unique event key
    acknowledge only after durable acceptance

Inbox processor:
    resolve local operation and trusted source mapping
    transaction:
        lock operation and affected payment aggregates
        require event belongs to expected money and account context
        if financial effect already recorded:
            mark delivery processed without applying money again
        else:
            validate transition and evidence
            record financial fact
            update succeeded totals and pending claims
            mark operation state
            mark inbox processed
            append outbox for downstream decisions
```

Delivery deduplication keys can use `(provider, environment, merchant_account, event_id)`. Deduplication by an operation's financial effect is also required: an API response and a webhook may both report the same capture succeeded, or the same effect may appear in events with different IDs.

Marking the inbox processed must be consistent with applying the effect. If the consumer crashes after updating funds but before acking, redelivery must not add funds again.

Never send a success ack before saving the event durably. Conversely, acking durable acceptance does not necessarily mean all business processing is complete, provided the system has an inbox and clear recovery mechanisms.

### 7.3. When the provider ID cannot be mapped yet

The response may be lost before the application saves the provider operation ID, while the webhook has already arrived.

Keep a server-generated operation reference and use an appropriate lookup/reconciliation mechanism. Metadata can serve as a hint for lookup, but must be re-verified via authoritative information and operation contents.

If still unmatched, route the event to a reconciliation flow. Never auto-create a paid intent from an order ID suggested in the payload.

When an event reveals an actual collection whose amount or currency mismatches the expected obligation, record and investigate that collection as it truly occurred. Blocking wrong delivery does not mean discarding evidence that money moved.

### 7.4. Late events must not overwrite newer facts

Example:

```text
Event 1: capture succeeded.
Event 2 arrives later: previous attempt was in processing state.
```

Event 2 must not reset the captured amount to 0. Events belonging to different objects must be applied to their exact respective objects.

Do not use "last webhook wins." If the provider supplies meaningful revisions or sequences, map them properly in the reducer; if ordering is insufficient or evidence conflicts, query authoritative state or reconcile.

Do not make network calls while holding long-running monetary-lock transactions. Separate the step of fetching provider evidence, then open a transaction to re-check versions and apply decisions.

## 8. Races that must be arbitrated

### 8.1. Timing out and switching keys to retry collection

```text
T1: Create capture C1 = 600.000 and claim collection authority.
T2: Provider receives request, but response is lost.
T3: C1 is UNKNOWN; the 600.000 claim remains active.
T4: Client changes key and requests collecting the same obligation again.
T5: Provider reports C1 succeeded via webhook.
```

If T4 ignores C1 and creates an uncontrolled replacement collection, both could succeed. Idempotency at T1 cannot protect T4 because the key changed.

Unresolved collection authority must be checked at the monetary-obligation level. Waiting or reconciling C1 may be required before allowing a replacement attempt. If the integration allows replacement under a special mechanism, explicit over-collection risk controls and compensation policies are required; never assume the old charge definitely failed.

### 8.2. Capture racing with void or order cancellation

Capture and void must arbitrate on the same authorization and pending operations. A new void command must not erase the claim of an already-dispatched capture.

If the provider confirms capture succeeded before void took effect, retain the collected fact and handle those funds through an appropriate workflow. Never set the authorization to `VOIDED` and deduce the total captured is 0.

Similarly, if the order was canceled locally but capture succeeded late, the system must record the actual collection. Creating a refund obligation per the cancellation workflow may be necessary, but do not automatically send a canceled order back to shipping just because a capture-succeeded event arrived.

### 8.3. Two refunds reading the same stale balance

Suppose 600,000 remains refundable. Two workers each read 600,000 and request refunding 400,000.

If checking and claiming are not atomic, the 800,000 total can exceed the limit. Properly, one side claims 400,000 first, leaving the second side with only 200,000 and unable to dispatch a 400,000 request.

Do not silently reduce the second request's amount and return as if it executed in full. A different partial refund requires compliance with the contract and appropriate approvals.

### 8.4. API response and webhook both report success

Both entry paths must go through the same effect handler or the same storage constraints:

```text
operation C1 -> financial effect CAPTURE_SUCCEEDED
```

Whichever path writes first commits; the other sees the effect already exists. The result is not two business capture rows, not decrementing the claim twice, and not emitting two independent shipping commands.

## 9. Numeric example: partial captures and refunds

Suppose the method in use allows multiple captures, the authorization remains valid, and the two captures below do not close the remaining authority. The approved limit is 1,000,000 VND.

| Step | Succeeded captures | Unresolved capture claim | Succeeded refunds | Unresolved refund claim |
| --- | ---: | ---: | ---: | ---: |
| Authorization approved | 0 | 0 | 0 | 0 |
| Create C1 = 600.000 | 0 | 600.000 | 0 | 0 |
| C1 succeeded | 600.000 | 0 | 0 | 0 |
| Create C2 = 300.000, response timeout | 600.000 | 300.000 | 0 | 0 |
| C2 confirmed succeeded | 900.000 | 0 | 0 | 0 |
| Create refund R1 = 200.000 from C1 | 900.000 | 0 | 0 | 200.000 |
| R1 succeeded | 900.000 | 0 | 200.000 | 0 |

The refund totals in the table illustrate the whole example; actual claim limits are still checked on each source capture and its corresponding refund basis.

At the end:

```text
Total captures occurred = 900.000
Total refunds occurred  = 200.000
Net collected minus refunded = 700.000

Maximum unused authorization limit:
    1.000.000 - 900.000 = 100.000
    usable only if other validity conditions still permit
```

Do not calculate remaining capture authority as 300,000 by subtracting refunds from total captured. Refunds return collected money; they do not restore consumed authorization.

Nor use the 700,000 net difference to automatically conclude more funds must be collected. The current monetary obligation depends on documents and accepted business adjustments. If the refund stemmed from item cancellation, re-collecting the refunded portion would contradict the modified obligation itself.

When reconciling, distinguish aggregate historical figures, in-flight amounts, and remaining payable obligations. They answer different questions.

## 10. Triggering downstream business actions after payment

### 10.1. Do not ship based on client-requested status

An illustrative shipping condition might comprise:

```text
Order is in a fulfillable state
+ monetary obligation for the exact version is satisfied
+ collection method satisfies shipping policy
+ no blocking business conditions apply
```

Policy may allow shipping after capture, allow certain pay-later methods, or require other conditions. Do not assume `AUTHORIZED` is always enough to ship every order.

With partial payments, only the portion allowed by policy may be fulfilled. Do not let one small capture mark a large entire order as paid in full.

### 10.2. Record outcome and emit event in the same transaction

When applying a succeeded capture, record the collection fact, update totals, consume the claim, and write the outbox within a single local transaction. Order/fulfillment consumers must deduplicate and check order state before acting.

At-least-once delivery can cause the same event to arrive multiple times. Business constraints are needed so duplicate payment deliveries do not create multiple fulfillments or re-shipments.

A failure of an old attempt must not drag a validly paid order back to `UNPAID`. Conversely, a succeeded event for an old invoice version does not automatically satisfy a new invoice with a different amount.

### 10.3. Do not treat payment as an automatic distributed transaction

The application database cannot roll back a collection already accepted by a provider. Systems typically need to orchestrate steps with durable states, retries, and conditional compensation.

If funds are recorded successfully but the shipping service is temporarily unable to process, preserve the collected fact and retry the shipping job per policy. If the order cannot proceed, open an appropriate resolution or refund workflow. Never flip a capture to failed just to make tables look consistent.

## 11. Audit, reconciliation, and operations

### 11.1. Log decisions, not just requests

A state transition should record:

| Group | Needed data |
| --- | --- |
| Object | Tenant, intent, attempt, source authorization/capture/refund |
| Operation | ID, type, amount, currency, immutable contents |
| Principal | Initiator, executing service, approver if any |
| Decision | Before/after state, version, reason, and policy |
| Evidence | Provider reference, event ID, evidence source type, recorded time |
| Deduplication | Request key link, fingerprint, and applied effect |
| Causality | Correlation ID, causation ID, link to downstream order/fulfillment effects |

Do not log sensitive card data, authentication codes, or webhook signing secrets in audits. Retain sufficient evidence for investigation within appropriate permissions and data policies.

Record declined attempts, errored requests, and succeeded monetary effects as distinct event types. A `request sent` log line must never be counted toward collected totals.

### 11.2. Reconcile unfinished states

Checks are needed for:

- Operations in `PROCESSING` too long or with no remaining executing worker.
- Operations in `PENDING`/`UNKNOWN` exceeding expected durations.
- Provider has a capture/refund without a local mapping or application.
- Collected/refunded totals mismatching recorded effects.
- Claims still held after a final outcome or released while the outcome remains unknown.
- Unsent outbox entries, unprocessed inbox items, and events with mismatched monetary contexts.
- Canceled orders with unresolved collections, or shipped orders not yet meeting payment policy.

Reconciliation must compare within the same account scope, currency, and data cutoff; slow reports or replicas may not yet reflect new results. Webhook reception time does not replace the time a financial effect occurred.

Reconciliation is not a job that creates a new capture/refund whenever it sees a stuck state. It must locate the same operation, evidence, and outcome before deciding on action.

### 11.3. Justified remediation without hiding history

Support tools should not allow assigning `CAPTURED` merely to "unlock an order." If a collection happened outside automated flows, require a verification workflow, evidence linking, and approval within granted scope.

If an old conclusion was wrong, keep the decision history and record a justified correction. Recorded facts must be protected from arbitrary updates/deletes by application accounts.

Alerts should prioritize meaningful anomalies: abnormal amounts, merchant/environment mismatches, negative claims, over-collections, over-refunds, or repeated key changes while an old operation remains unknown. Legitimate network retries are not by themselves indicators of fraud.

## 12. Testing business logic attack scenarios

Each test case must verify responses, states, claims, collection/refund facts, audits, and order effects. Checking only HTTP status codes is insufficient.

| Scenario | Required outcome |
| --- | --- |
| Client sends `status=CAPTURED` or alters return URL to success | No authority to confirm collected funds |
| Switching tenant, intent, or authorization to an unauthorized object | Blocked; replay and status-read APIs leak no results |
| Mixing a valid intent with a capture/authorization not belonging to it | Invalid object relationship rejected |
| Changing amount, currency, or invoice version after creating operation | Does not alter already-sent operation contents |
| Same key, same payload, sent concurrently or retried after lost response | One operation and one business effect |
| Same key, changed amount, currency, or capture source | Conflict; new content not applied |
| Changing key/method while prior collection is still `UNKNOWN` | Does not bypass unresolved collection authority |
| Two captures contending for remaining limit | Total collected and claims never exceed valid limit |
| Capture racing with void or order cancellation | Decided per authoritative source; already-occurred effect is not erased |
| Two concurrent refunds exceeding remaining refundable budget | Only valid portion claimed; both are not sent as fully eligible |
| Refund times out then retries on another worker | Keeps obligation and old identifier; does not refund a second time |
| API response and webhook both report success | Effect recorded once; claim not decremented twice |
| Duplicate event ID or different event ID for same effect | No duplicate crediting or duplicate business tasks |
| Webhook with invalid signature, or valid signature with wrong merchant or environment | Does not transition live intent to paid |
| Event confirming authorization only | Not interpreted as a succeeded capture |
| Old event or failed attempt arriving after capture success | Does not regress confirmed monetary outcome |
| Payload amount mismatches operation | Blocked from misapplication; evidence retained and routed to reconciliation |
| Consumer crashes after commit before ack | Redelivery does not re-apply the effect |
| Provider collected while local order just canceled | Collected fact recorded; funds resolved per workflow, not auto-shipped |
| Small partial capture of an order | Does not auto-unlock full shipment if policy does not permit |

Concurrency cases must bring tasks to the same decision point, not just invoke them sequentially. Inject failures before sending, after the provider may have received it, after local commit, and before ack/response.

Also test legitimate paths such as multiple captures when supported by the integration, partial refunds, and retries after network errors. An overly broad deduplication mechanism can block legitimate work or force staff into off-system workarounds.

## 13. Practice exercises

### Exercise 1: Does a timeout allow trying a new collection?

A 500,000 capture was saved and sent to the provider. The request timed out, local code transitioned the operation to `FAILED`, released collection authority, and let the user switch payment methods to pay 500,000 again. Later, a webhook reported the first capture succeeded.

Identify the modeling flaw and the correct handling.

**Solution hint:** The system turned a communication error into proof of non-collection. The operation must stay in `UNKNOWN` while lacking a final outcome, hold collection authority, and be retried/queried using the same identifier. Do not allow replacement attempts past an existing claim. If two actual collections occurred, record both facts and resolve the excess per workflow; never delete a fact or ignore webhooks to make numbers look valid.

### Exercise 2: Calculating refund budget while a request is pending

A succeeded capture is 700,000. 200,000 has already been refunded successfully; another 100,000 refund has an unknown outcome. Two workers simultaneously propose creating two new refunds of 300,000 each.

Calculate the claimable budget and the outcome of the two requests if run concurrently.

**Solution hint:** Unclaimed budget is `700.000 - 200.000 - 100.000 = 400.000`. If one worker claims 300,000 first, only 100,000 remains unclaimed. The second worker must not send an intact 300,000 request. The 100,000 with an unknown outcome must keep its reservation; timing out does not increase the budget.

A safe payment state machine must preserve financial truth, object-level permissions, and pending claims across every entry path. Every state transition must have a valid basis and consistently recorded effects; unknown outcomes must continue to be handled as unknown rather than forced into success or failure to end a request.
