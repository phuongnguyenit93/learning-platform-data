# New payment security checklist

## 1. Objective and how to use it

A payment flow can use HTTPS, verify callback signatures, and be free of injection bugs yet still be abused: customers alter prices before paying, reuse one transaction for two orders, call the confirmation step directly, pay for someone else's order, or receive double refunds. These flaws arise when the system accepts an operation that is syntactically valid but violates business rules.

In the **Security Checklists** chapter, **New payment security checklist** provides a verification list when building a new payment flow or integrating an additional payment method. The scope falls under business logic security: defining business invariants, modeling states, checking object-level permissions, preserving consistency with transactions, designing idempotency, and testing paths an attacker could exploit.

The checklist applies across the entire sequence:

```text
Authenticate / identify buyer
  -> select order and payment method
  -> lock down amount, currency, and applicability conditions
  -> create payment attempt
  -> authenticate / approve if needed
  -> receive outcome from payment gateway
  -> record funds and confirm order
  -> fulfill goods / activate service
  -> cancel, refund, and reconcile
```

Not every system includes every step above. For example, an immediate capture flow might not separate authorization and capture. When omitting a step, explicitly document the condition making it inapplicable; never silently assume an unimplemented rule has passed.

Each item should have one of three outcomes: **pass**, **fail**, or **not applicable with reason**. Good evidence includes server-side check locations, data constraints, test results, or sanitized reconciliation records. A checkmark based on the UI hiding a button does not prove a business rule.

## 2. Lock down the business model before testing APIs

### 2.1. Distinguish the domain objects

| Object | Meaning | What to avoid |
|---|---|---|
| Order (`Order`) | Purchase commitment with a specific price version and content | Allowing order edits after creating a payment request without rechecking |
| Payment attempt (`PaymentAttempt`) | An attempt to pay for an order, potentially pending or failed | Overwriting prior attempt history or treating every attempt as new money |
| Payment (`Payment`) | Internal object managing the collection lifecycle | Collapsing distinct states into a single `paid` flag |
| Provider transaction | External evidence of authorization, capture, refund, or other outcome | Accepting a transaction ID from the client as proof of collected funds |
| Refund request (`Refund`) | Operation returning funds tied to a specific capture and scope | Treating a refund as editing the payment amount downward |
| Ledger / financial entry | Immutable history of recorded monetary events | Storing only the final balance and losing the cause of changes |

An order may have multiple attempts, yet the amount applied to the order must still follow defined policy. For an order allowing only one payment, two successful attempts at the provider represent a financial exception to resolve, not a reason to ship goods twice.

### 2.2. Answer foundational questions

- [ ] Who can initiate payments: buyer, delegate, staff member, or automated system?
- [ ] What is being paid for: order, invoice, subscription period, or deposit?
- [ ] Can one order be paid in multiple parts, overpaid, or paid via multiple methods?
- [ ] When are funds considered collected: after authorization, capture, or another outcome defined by the integration contract?
- [ ] When can goods be shipped or entitlements activated? Which payment state satisfies that condition?
- [ ] Are manual approval steps, thresholds, step-up authentication, or requester-approver separation required?
- [ ] When do quotes expire, payments expire, or prices have to be recalculated?
- [ ] How are funds received after an order was canceled handled?
- [ ] Who is responsible for resolving unknown outcomes, duplicate charges, and reconciliation discrepancies?

Never implement a critical rule solely on an assumption such as "users always come from the cart screen." Callers can bypass the screen and send the final request directly.

## 3. Mandatory expressible business invariants

An invariant is a condition that must hold across all operations, even when requests arrive concurrently, are replayed, or processes stop mid-flight. Invariants should have a clear scope: per order, payment attempt, provider account, or tenant.

| ID | Rule to preserve | Violation example |
|---|---|---|
| P1 | Amount collected is computed from locked server data, using exact units and currency | Client changes `amount` from 500,000 to 5,000 |
| P2 | Actor has permission for the exact order, payment, and tenant | Buyer A creates a payment for B's order |
| P3 | Only permitted and eligible state transitions occur | Calling capture without a valid authorization |
| P4 | One external result is recorded only once within its exact scope | Reusing one capture for two orders |
| P5 | Total captured plus reserved for capture commands stays within order limit | Two workers both capture the remaining amount |
| P6 | Total succeeded refunds plus reserved refunds does not exceed refundable amount | Two concurrent refund requests both pass the balance check |
| P7 | Operations with the same business ID and content create no extra side effects | Retry creates an extra charge or extra shipping order |
| P8 | Order obligation is fulfilled per policy and at most the allowed number of times | Two callbacks trigger two entitlement top-ups |
| P9 | Authentication / approval result remains valid and bound to the executed transaction version | Approving a small amount then swapping to a large amount |
| P10 | Exceptions can be detected, traced, and resolved via controlled actions | Timeout treated as failure and charged again even though the first succeeded |

For a single-payment, no-overpayment model, part of the rules can be expressed as:

```text
0 <= captured_amount <= payable_amount
0 <= refunded_amount <= captured_amount
refunded_amount + reserved_refund_amount <= refundable_limit

If overpayment is disallowed:
captured_amount + reserved_capture_amount <= payable_amount

Fulfillment only starts if the order's payment condition is satisfied.
A provider capture may be applied only once within its identifier scope.
```

Formulas must come with definitions. `captured_amount` is the sum of confirmed successful captures; `reserved_capture_amount` includes commands that may succeed whose outcome is not yet concluded; `refundable_limit` depends on captured amounts and business adjustments. If partial payments, multiple currencies, or chargebacks apply, extend the model rather than applying simple-flow formulas verbatim.

## 4. Price sources, amounts, and payment conditions checklist

### 4.1. Never let the client decide the payable amount

- [ ] API receives order or quote ID; item prices, taxes, fees, discounts, and final amount are fetched or recalculated on the server.
- [ ] If the client sends an amount for display verification, the server compares it against the authoritative value and rejects mismatches; never use the client value as authoritative.
- [ ] `currency`, receiving account, merchant, beneficiary, and fund-routing fields are derived from allowed configuration and data.
- [ ] Disallow mass assignment into `paid`, `approved`, `capturedAmount`, `ownerId`, `merchantId`, or internal states.
- [ ] The order must exist, be within permitted scope, and not be canceled, expired, or already paid in full before creating a new collection obligation.
- [ ] Zero-amount policies are defined separately; free orders do not fabricate fake proof that a payment gateway collected funds.

Example of a suitable request for a simple model:

```http
POST /orders/ord-123/payment-attempts
Idempotency-Key: <random-value-for-one-operation>
Content-Type: application/json

{
  "paymentMethodToken": "pm-token",
  "expectedOrderVersion": 7
}
```

The server resolves the current user, checks permissions on `ord-123`, locks in the price for version 7, and selects the appropriate merchant. The request above illustrates only business payload; authentication and request protection must follow the application's security model.

### 4.2. Arithmetic rules must be consistent

- [ ] Store monetary amounts as integers in defined minor units or exact decimal types; avoid binary floating point for money math.
- [ ] Units and rounding rules are specified per currency / method. Never assume every currency has two decimal places.
- [ ] Check for negative numbers, out-of-range values, overflow, excessive decimal places, and invalid representations before converting to provider format.
- [ ] Line-item totals, order totals, and payment gateway request amounts follow the same rounding policy.
- [ ] Gateway-deducted fees are distinguished from the amount the customer paid; do not use net settled funds to infer customer underpayment.
- [ ] If currency conversion occurs, store original currency, settlement currency, exchange rate / quote version, and validity window per business rules.

### 4.3. Bind payment to the exact order version

- [ ] Save a snapshot or immutable version of the order, amount, currency, and payment terms when creating a payment attempt.
- [ ] Any money-affecting edit after locking the order must be blocked or produce a new version / payment attempt per policy.
- [ ] A success callback for an old version must not automatically mark an order whose amount changed as fully paid.
- [ ] Promo codes are checked for eligibility, limits, and usage count on the server; reserving / consuming / restoring uses handles concurrency and failures.
- [ ] Shipping address, tax, shipping method, and cart contents cannot change after final pricing without re-verification.

Example: order version 7 costs 500,000 VND; the user adds items making version 8 cost 700,000 VND. A 500,000 VND capture must be reconciled against the initial obligation. The system may block editing, require paying the difference, or flag an exception; it must not default to marking all of order version 8 as paid in full.

## 5. Object-level authorization and approval checklist

### 5.1. Check permissions at every entry point

- [ ] Every API to create, read results, cancel, capture, and refund verifies object-level permission, not merely login status.
- [ ] Relationships between IDs are verified: which order a payment belongs to, which payment a refund belongs to, and which account and tenant an order belongs to.
- [ ] Do not check only `orderId` in the URL and then update a `paymentId` from the body without verifying their relationship.
- [ ] Queries are properly scoped to tenant / owner; knowing an ID or using unpredictable IDs does not replace authorization checks.
- [ ] Payers other than the order owner are supported only via defined delegation or payment-link mechanisms with bounded scope and expiration.
- [ ] Payment method tokens are used within the proper customer / merchant scope per integration model; someone else's token cannot be attached arbitrarily.
- [ ] Admin flows and background jobs also verify permissions, tenant, and business state; admin privileges do not implicitly allow altering financial history.
- [ ] Callbacks authenticate sender identity per provider contract; callbacks do not have free rein to pick arbitrary internal objects to update.

A query like the following helps enforce scope right at the data read:

```sql
SELECT id, owner_id, tenant_id, state, version, payable_minor, currency
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND owner_id = :authenticated_customer_id;
```

This is only an example for a customer paying their own order. Staff-assisted collection, corporate delegation, or shared orders require dedicated policies. Scope values must come from authentication context and authorization decisions—never directly trust client-supplied `tenantId` or `ownerId`.

### 5.2. Approvals must bind to approved content

- [ ] Conditions requiring approval are determined on the server: thresholds, transaction type, or actor role.
- [ ] Approval outcome binds to amount, currency, beneficiary, target object, version, and expiration window.
- [ ] Changing critical fields invalidates prior approval or triggers a new approval round.
- [ ] If policy requires two people, the requester cannot self-approve via another API or unauthorized service account.
- [ ] Execution and marking approval consumed are protected against concurrent reuse.
- [ ] Step-up authentication cannot be bypassed by calling the final endpoint or sending `approved=true`.

An authentication code used for a 1,000,000 VND payment is not a blanket license to execute subsequent payments. The system must verify it was generated for that exact transaction and remains eligible for use.

## 6. State machine and operation order checklist

### 6.1. Separate states when they have different meanings

Simplified example model for a payment with authorization and capture:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PENDING: Send request
    CREATED --> CANCELED: Cancel before sending
    PENDING --> AUTHORIZED: Confirm hold
    PENDING --> CAPTURED: Immediate capture flow
    PENDING --> FAILED: Confirm definitive failure
    PENDING --> UNKNOWN: Timeout or lost outcome
    UNKNOWN --> AUTHORIZED: Query confirmation
    UNKNOWN --> CAPTURED: Query confirmation
    UNKNOWN --> FAILED: Query confirmation
    AUTHORIZED --> CAPTURED: Valid capture
    AUTHORIZED --> VOIDED: Confirm hold release
```

This diagram is illustrative, not a mandatory status list for every gateway. `UNKNOWN` represents the internal system's knowledge of the operation outcome; it can be modeled as an operation state rather than a payment state. Refunds and chargebacks typically need separate objects / lifecycles to avoid losing history of the original collection.

- [ ] Maintain a list of valid transitions, preconditions, and side effects per operation type.
- [ ] Authorization is not confused with capture; a hold does not automatically prove money was collected.
- [ ] Timeouts or dropped connections enter an uncertain-outcome state rather than assuming failure.
- [ ] Late-arriving callbacks do not regress financial state from captured back to pending or failed.
- [ ] Failure events from one attempt do not overwrite success outcomes from another attempt for the same order.
- [ ] UI cancellation is distinguished from provider-confirmed void, cancel, or refund.
- [ ] Expired operations are checked on the server; browser clock time never determines validity.
- [ ] HTTP endpoints, webhooks, retry jobs, admin tasks, and reconciliation apply the same transition rules.
- [ ] Policy exists for a success callback arriving after an order was canceled or stock ran out; do not automatically fulfill just because money arrived.

### 6.2. Check conditions and write changes as one atomic operation

Error-prone pattern:

```text
If order is unpaid:
    call provider
    set order to paid
```

Two requests can both read "unpaid" and both trigger a charge. Checking at the start of a method does not preserve invariants if the update happens later without concurrency control.

One database-level technique is a conditional update checking the affected row count:

```sql
UPDATE payment_operations
SET state = 'SUBMITTING', version = version + 1
WHERE id = :operation_id
  AND state = 'READY'
  AND version = :expected_version;
```

Only the process that actually transitions one row proceeds with the execution protocol. This alone is insufficient if the process stops after calling the provider. You still need a stable operation ID, provider-side idempotency if available, and an outcome recovery workflow.

## 7. Transaction, concurrency, and collection limit checklist

### 7.1. Choose where invariants are enforced

- [ ] Identify resources requiring locking or version checks: order, payment aggregate, remaining capturable amount, or remaining refundable amount.
- [ ] Use transactions, row locks, optimistic locking, or equivalent constraints to guard related checks and updates.
- [ ] Protection holds across multiple instances; single-process in-memory locks are insufficient system-wide.
- [ ] Inspect isolation level and concurrency anomalies for each specific invariant; do not assume `@Transactional` alone eliminates every race condition.
- [ ] Place unique constraints on identifiers requiring uniqueness, scoped accurately to provider contract and tenant model.
- [ ] Never remove data constraints just to bypass duplicate errors; those errors may be stopping real duplicate processing.
- [ ] When retrying a transaction due to deadlock or version conflict, do not automatically repeat a charge call as a brand-new operation.

Examples of constraints that may be needed:

| Data | Uniqueness scope to consider |
|---|---|
| Internal idempotency | Principal / tenant, operation type, key |
| Received callback event | Provider, environment, receiving account, event ID per spec |
| Recorded capture transaction | Provider, environment, merchant account, capture ID per spec |
| Fulfillment request from payment | Order and fulfillment obligation type |

Do not assume event IDs or transaction IDs are globally unique across all accounts and environments. Constraint scope must match the actual uniqueness guarantee of the ID issuer.

### 7.2. Database and payment gateway do not share one transaction

A typical flow must coordinate writes across two systems:

```text
Transaction A:
  check permission, order state, and version
  reserve limit / amount for the operation if model requires
  create PaymentAttempt + operation ID + locked payload
  write outbox command
COMMIT

Worker:
  pick up command
  call provider with the operation's idempotency ID
  if outcome unknown: query or recover per integration contract

Transaction B:
  confirm outcome with full constraints
  record financial entry if not yet recorded
  update state and reserved amount
  write outbox event for next step
COMMIT
```

This is a common organization, not mandatory for all architectures. If an HTTP request calls the provider directly, the system must still handle the equivalent crash points.

- [ ] Operation and recovery metadata are durably saved before calling the provider.
- [ ] Do not hold database locks across long network calls as the sole deduplication strategy.
- [ ] Crashes before calling, after charging but before saving result, and after commit all have recovery paths.
- [ ] Only release reserved funds when outcomes permit; timeout does not prove no obligation can succeed.
- [ ] If state writes and event emission must stay in sync, use a pattern like transactional outbox to avoid partial commits.
- [ ] Outbox consumers tolerate duplicate delivery and guard their own side effects.
- [ ] Compensation flows are represented as audited voids / refunds / adjustments; rolling back an internal transaction does not reverse money already captured externally.

## 8. Idempotency and retry handling checklist

Idempotency means repeating the same identified operation creates no additional business side effects. It does not mean ignoring superficially similar requests, nor does it grant access rights on its own.

### 8.1. Key contract

- [ ] Each operation maintains a stable key on retries; never generate a new key merely due to an HTTP timeout.
- [ ] Keys are scoped by principal / tenant and operation type; the same key string under another account must never leak data from the first account.
- [ ] Every replay returning a prior result still checks access permissions for the current object and context.
- [ ] Server stores a fingerprint of normalized business payload: order, version, amount, currency, method, and outcome-affecting fields.
- [ ] Same key with different payload is explicitly rejected; never return an old success that misleads the caller into thinking the new payload executed.
- [ ] Same key and same payload return the same operation / stored result, or queryable in-progress state.
- [ ] Unique constraints and transactions protect against two concurrent requests creating records for the same key.
- [ ] Records track in-progress, succeeded, definitively failed, and unknown-outcome states; stuck records have a recovery path.
- [ ] Key retention duration and provider idempotency TTL are well understood; do not treat an expired key as permanent anti-double-charge protection.
- [ ] Maintain a durable business identifier to control duplicates even after key caches or records expire.

### 8.2. Two layers of deduplication are needed

| Layer | What it prevents | What it does not prevent on its own |
|---|---|---|
| Request idempotency | Caller resending the same operation with the same key | Two different keys both paying in full for one order |
| Order / obligation invariant | Competing operations exceeding allowed amount | Lost result after external call without a recovery path |
| Provider idempotency or stable ID | Repeating an external command within supported scope | Duplicate fulfillment or misapplied order internally |
| Consumer deduplication | Duplicate events causing repeated side effects | A valid event violating permissions or business rules |

For example, two browser tabs generate two different keys for the same order. The key-based idempotency layer sees two distinct operations. The flow still needs to block charges exceeding the obligation or apply policy for handling unexpected multiple payments.

### 8.3. Retrying when outcome is unknown

- [ ] If the gateway supports idempotency, resend the exact same operation and payload per their contract.
- [ ] If the gateway does not, rely on lookup references and a trustworthy recovery protocol; never assume an operation is safe to repeat merely because no response was seen.
- [ ] When inconclusive, keep the operation pending and report accurate status to the user.
- [ ] Only open a new attempt when handling rules for the prior attempt allow it; do not turn every timeout into an immediate "pay again" button.
- [ ] Rate-limit and cap open operations to prevent mass holds, coupon consumption, or business congestion.

Never promise "exactly once" across the entire flow simply by toggling an idempotency setting. The realistic goal is tolerating duplicate sends/receives, preserving invariants, and reconciling periods of uncertainty.

## 9. Redirects, webhooks, and proof of payment checklist

### 9.1. Browser redirects are not proof of payment

- [ ] Never mark paid based solely on query strings like `success=true`, client status codes, or the user landing on the success page.
- [ ] The result page reads confirmed status from the server; if no result yet, display pending.
- [ ] Session / order binding values in redirects are verified, scoped, and disallow arbitrary open redirects.
- [ ] Closing the browser tab after paying does not prevent the system from recording the outcome via server channels or reconciliation.

### 9.2. Webhook authentication and semantic matching

- [ ] Verify origin using the provider's prescribed mechanism, such as signatures over the exact payload format they specify.
- [ ] Check timestamps / acceptance windows if supported by the protocol; replay protection does not replace duplicate-event handling.
- [ ] Separate keys, merchant accounts, and test vs. live environments; test events must never pay real orders.
- [ ] Process only supported event types with defined schemas and state semantics.
- [ ] Match transactions to internal `PaymentAttempt` records via server-stored mapping data.
- [ ] Compare merchant, environment, amount, currency, and transaction ID; a valid signature does not prove the event belongs to the right order.
- [ ] Never trust an `orderId` inside event metadata alone without verifying the relationship established at payment creation.
- [ ] Persist events durably before acknowledging receipt per retry contract; if unsaved, respond in a way allowing recovery.
- [ ] Duplicate events create no extra ledger entries, side-effecting emails, shipping orders, or entitlements.
- [ ] Two different event IDs describing the same capture must never record funds twice.
- [ ] Out-of-order events are handled via state transitions and lookups as needed; never blindly overwrite with the latest-arriving event.
- [ ] Unmappable, mismatched-amount, or conflicting events are held as exceptions for investigation rather than force-matched to a similar order.

Example with a valid signature that must still be rejected for the order:

```text
Internal order: ord-123, merchant-A, 500000 VND
Event:          capture-789, merchant-B, 500000 VND

Expected outcome:
  Do not mark ord-123 as paid.
  Save exception event in appropriate scope for inspection.
```

For untrusted or incomplete external data, the flow may query the provider's server API before concluding. Specific verification must follow the integration contract; never assume all webhooks are complete or arrive in order.

### 9.3. One capture confirmed through multiple paths

Deduplicating by event ID controls only one input type. A capture can become known via webhooks, status polling jobs, and reconciliation with different transport identifiers. The checklist must tie all these paths to the same financial transaction identity and recording rules.

Consider an illustrative single-full-payment model: order `ord-123`, version 7, payable `500000 VND`; operation `pay-op-42` was accepted with no internal outcome yet. The operation snapshot already binds order, version, merchant, environment, and amount. The provider confirms capture `capture-789` for that exact operation.

| Inputs that may arrive concurrently | Transport identity | Capture identity to reconcile |
|---|---|---|
| First success webhook | `evt-1` | Provider, environment, merchant account, `capture-789` |
| Provider resends webhook | Still `evt-1` | Still same capture, not a new collection |
| Polling job via server API | A lookup pass, possibly no event ID | Same capture after verifying lookup result |
| Another webhook describing same capture | `evt-2` | Same capture despite different event ID |
| Later reconciliation batch | Batch ID and batch line | Same capture after verification and mapping |

In this example, processing all inputs must still record only one `500000 VND` capture for the operation and one fulfillment obligation for the order. Event intake records may outnumber one; that count is not the number of times funds were collected.

A recording protocol can be expressed with the following pseudocode. Locking, unique constraints, and retries must be chosen per the application's database and model:

```text
For each result from an authorized source:
  verify source and map to operation using server-stored data
  reconcile merchant, environment, amount, currency, and transaction snapshot
  if missing evidence or conflict: hold as exception, do not apply to order

In result-application transaction:
  protect operation and money resources per chosen concurrency mechanism
  if this capture was already applied to the right operation:
    verify attributes still match; do not add funds or emit obligation again
  if capture belongs to another operation or has conflicting data:
    do not rebind; return exception outcome to persist per design
  if this is first valid application:
    record unique capture identity within contract scope
    write ledger / collection entry and update captured, reserved per rules
    update state per order payment conditions
    write intent for next obligation via outbox
  record inbox processing state if inbox participates in this transaction
COMMIT
```

If two processes attempt to write the first capture simultaneously, one may hit a unique constraint or version conflict. The handler must re-read the committed outcome per database protocol, verify same operation and content, and exit without re-applying side effects. Never catch every duplicate error and assume success; a duplicate might indicate a capture being attached to another order.

- [ ] Distinguish **event received** from **capture applied**. An event saved right before a worker crashes must still be processed; skipping immediately just because an event ID was seen loses outcomes.
- [ ] Webhooks, polling, and reconciliation all pass through the concurrency-protected recording boundary. No reconciliation branch directly sets `paid=true` or adds money separately.
- [ ] When verifying application count, inspect collection records, ledger entries, reserved funds, state, and fulfillment intent. One unique capture row alone does not prove other tables were not updated twice.
- [ ] A callback arriving before the worker's HTTP response is still processed for the same operation; the later response must not create a new recording or regress state.
- [ ] Fulfillment consumers still deduplicate by their own business key, even if outbox messages are replayed.

To turn this item into test evidence, pause two confirmation paths right before the capture-recording contention point, then release them simultaneously; afterward, resend the event and run reconciliation. Inspect committed data and final side effects. This is a design scenario for authorized test environments, not a requirement to generate real charges to check off the list.

## 10. Refund, cancellation, and fulfillment checklist

### 10.1. Refunds are a distinct business operation

- [ ] Refund permission is checked separately, including amount caps and order / tenant scope.
- [ ] Refundable amount is computed from valid captures and prior refunds, not from a UI-editable field.
- [ ] Check currency, capture state, and refundable limits per provider contract.
- [ ] Create a dedicated idempotent refund operation; retrying the same refund never generates a new payout.
- [ ] Two concurrent refunds must share an atomic reservation mechanism and update.
- [ ] Refund timeouts are treated as unknown outcomes; reserved funds are not arbitrarily released.
- [ ] Refund beneficiary is derived from the original payment or routed through an approved exception workflow, never accepting arbitrary destination accounts from the client.
- [ ] Log reason, requester, approver, and outcome; never delete the original capture to represent a refund.
- [ ] Define policies for partial refunds, fees, promotions, and already partially fulfilled orders.

Concurrency example: 1,000,000 VND captured, 200,000 VND refunded. Two requests to refund 600,000 VND cannot both succeed merely because both read 800,000 VND available. Reserving the limit for the first refund must immediately affect the second request's check within the same consistency mechanism.

### 10.2. Canceling an order does not mean funds were returned

- [ ] Distinguish order cancellation, authorization void, canceling an unsent operation, and post-capture refund.
- [ ] If cancellation races with capture, the final outcome determines whether money was collected and whether a refund is needed.
- [ ] Canceled orders receiving a late capture enter a money-handling workflow; they are not ignored because "the order is inactive."
- [ ] Every exception requiring manual handling has a status, responsible owner, and action log.

### 10.3. Post-payment side effects must be deduplicated

- [ ] Fulfillment / service provisioning relies on verified business conditions, not requests from a success page.
- [ ] Record payment state and next-step intent consistently, such as in the same transaction with an outbox.
- [ ] Consumers deduplicate by order obligation; redelivery never creates two shipping orders or two balance credits.
- [ ] If fulfillment involves multiple line items or installments, business keys reflect the specific obligation fulfilled rather than blocking all processing after the first one.
- [ ] Email failures do not cause the system to re-charge; individual side-effect failures have separate retry mechanisms.
- [ ] Refunds or disputes do not erase fulfillment history; revoking access / handling aftermath has its own policy.

## 11. Observability, reconciliation, and manual intervention checklist

### 11.1. Logs sufficient to connect the steps

- [ ] Link `orderId`, order version, `paymentAttemptId`, operation ID, merchant, transaction ID, event ID, and refund ID.
- [ ] Record before/after state, amount, currency, operation type, timestamp, and actor with proper access controls.
- [ ] Minimize log data; do not log credentials, sensitive card data, or full payment payloads unconditionally.
- [ ] Track metrics for unknown-outcome operations, mismatched webhooks, signature errors, prolonged retries, duplicate captures, and rejected state transitions.
- [ ] Set thresholds to detect abnormal spikes in attempts, refunds, approval requests, or amount changes.

### 11.2. Reconciliation is a business recovery path

- [ ] Scheduled jobs compare internal records against trusted provider transaction reports at an appropriate cadence.
- [ ] Detect funds collected externally but missing internally, internal paid records lacking matching provider transactions, and unmapped funds.
- [ ] Distinguish customer-paid amounts, fees, and settlement timing to avoid false conclusions when comparing figures.
- [ ] Updates from reconciliation enforce the same invariants and deduplication as webhooks.
- [ ] Marking "processed" occurs only after durable outcomes, never right after dispatching an outbound request.
- [ ] Have processes to lock / restrict new operations when pending unknown states risk double charging.
- [ ] Manual actions cannot directly toggle a `paid` flag; every adjustment has a reason, authorization, evidence, and audit log.

A dashboard showing zero HTTP errors can still hide under-collection or double fulfillment. Operational metrics must reflect business state and invariants, not merely API technical health.

## 12. Logic attack test suite

The following scenarios use authorized test accounts and data. The goal is observing persistent state, provider call counts, ledger entries, and side effects; checking HTTP status codes alone is insufficient. This is test design content for a payment flow, not a claim that any specific implementation has passed.

| Category | How to test | Observed outcome required |
|---|---|---|
| Price tampering | Add or alter `amount`, fees, taxes, or discounts in request | Server uses authoritative price or rejects; does not charge self-declared price |
| Currency swap | Change `currency` while keeping the same integer | Rejects different currency for the existing obligation |
| Arithmetic | Send negative, huge, mis-scaled decimal, or boundary rounding values | No invalid-amount operation created; no overflow |
| Wrong permission | Account A uses B's `orderId` or `paymentId` | Cannot read or modify out-of-scope objects |
| Wrong tenant | Keep payment ID while swapping tenant / merchant | Does not cross data boundaries or receiving accounts |
| ID mismatch | URL contains order A, body contains payment from order B | Invalid relationship rejected |
| Step skipping | Call capture or confirm before prerequisites are met | No unauthorized state transition or side effects |
| Post-approval edit | Approve small amount then edit amount / beneficiary | Old approval no longer usable for new content |
| Post-lock order edit | Modify cart after creating payment attempt | Old version does not automatically pay new version in full |
| Key reuse | Send same key and same payload repeatedly | Same operation; no additional capture |
| Key conflict | Send same key while changing order or amount | Conflict rejected; new content not executed |
| Two tabs | Two different keys pay the same order concurrently | Obligation not exceeded; open operations handled |
| Concurrency | Send many requests with same key simultaneously | Only one operation wins; others receive consistent results |
| Timeout | Provider captures successfully then drops response | Do not open a new charge merely on timeout; outcome recovered |
| Process stop | Kill worker after gateway processed, before DB save | Retry / reconciliation causes no duplicate charge or recording |
| Fake redirect | Directly open success URL containing `success=true` | Not marked as captured |
| Fake webhook | Send wrong signature or modify payload post-signing | Outcome not applied |
| Authentic webhook, wrong target | Valid event for another merchant, environment, or order | Wrong order not marked paid |
| Duplicate webhook | Send same event multiple times | One financial outcome, at most permitted side effects |
| Different events, same capture | Two event IDs reference the same capture | Funds not added twice |
| Out-of-order | Send pending / failed after captured | Confirmed capture not lost |
| Multiple attempts | Old attempt fails after new attempt succeeds | Order still reflects successful payment |
| Cancel race | Cancel order while capture is processing | Monetary outcome handled per policy, not left orphaned |
| Concurrent refunds | Two refunds together exceed refundable balance | Refund limit not exceeded |
| Refund timeout | Refund succeeded externally while internal response lost | Not refunded twice; recovery capability retained |
| Duplicate post-capture job | Re-deliver payment event to fulfillment consumer | No duplicate shipping / entitlement grant |
| Duplicate reconciliation | Rerun the same provider result batch | No extra ledger entries or side effects |
| Expired key | Resend old operation after key retention period expires | Business invariants and IDs still prevent unauthorized double collection |

### 12.1. Example concurrency test with synchronization barrier

A loop sending requests sequentially rarely exposes race conditions. Hold two threads at the exact point before the contended operation:

```text
Setup:
  Order payable 500000 VND, no captures yet.
  Two valid requests, two distinct idempotency keys.

Execution:
  1. Hold both threads right before reserving the amount to charge.
  2. Release both simultaneously.
  3. Let workers and callbacks finish in varying orders.

Verification:
  No total of captured + reserved exceeds the order limit.
  Each external operation has a stable identifier.
  Fulfillment count matches the exact order obligation.
  Losing operation is not stuck without an explainable state.
```

For multi-instance systems, tests must span distinct instances or workers. An in-memory lock might pass a single-process test yet fail to protect real deployments.

### 12.2. Example lost-outcome test after capture

```text
1. Persist operation pay-op-42 and send capture command with stable ID.
2. Provider records success.
3. Simulate lost response and stop worker before result-saving transaction.
4. Restart, run retry, and deliver duplicate webhooks.
5. Run reconciliation once more.

Required outcome:
  - External capture is not duplicated by retries.
  - Internally exactly one capture is recorded for pay-op-42.
  - Final state matches external outcome.
  - Order triggers only the permitted fulfillment / service obligation.
```

If simulating the provider with a stub, the stub must model "processed but response lost." A stub where every timeout implies uncharged misses the most critical failure path.

## 13. Common design pitfalls and fixes

| Error-prone practice | Why insufficient | Fix |
|---|---|---|
| Disabling pay button after first click | API can be called directly or from another tab | Server-side idempotency and order invariants |
| Accepting total from client since frontend computed it | User can tamper with request | Compute / lock price on server and verify version |
| Checking only `CUSTOMER` role | Every customer holds that role | Verify permission on exact order, payment, and tenant |
| Using `paid=true` as the entire model | Cannot express authorized, unknown, or refund | Explicit lifecycle and transaction history |
| Wrapping payment gateway calls in a DB transaction | DB rollback does not undo external charges | Durable operations, idempotency, and outcome recovery |
| Marking timeout as failed and retrying anew | Prior attempt may have succeeded | Uncertain state, lookup, and retry rules |
| Deduplicating only by event ID | Multiple events can describe one capture | Add unique constraint on financial transaction |
| Updating order immediately on signed webhook | Event may be authentic yet wrong amount / merchant / order | Reconcile thoroughly against locked order data |
| Refunding by reading balance then calling gateway | Two threads pass check simultaneously | Atomic limit reservation and separate refund operation |
| Sending email / fulfilling before commit | Transaction may roll back while side effect already ran | Persist durable intent and deduplicating consumers |
| Staff directly toggling paid flag | Loses evidence and breaks reconciliation | Authorized, reasoned, audited adjustment actions |

## 14. Condensed checklist before enabling a payment flow

The list below is a deployment gate. Mark pass only with concrete evidence in the tested system.

- [ ] **Money rules:** price source, units, currency, rounding, capture / refund caps, and order versions are defined.
- [ ] **Authorization:** every entry point checks actor, object, tenant, and relationships between IDs.
- [ ] **Ordering:** state machine blocks step-skipping, approval reuse, and illegal transitions.
- [ ] **Concurrency:** two requests or workers cannot jointly breach monetary and obligation invariants.
- [ ] **Idempotency:** same operation carries stable ID across API, workers, and provider where supported.
- [ ] **Uncertainty:** timeouts, lost responses, and crashes have recovery paths that avoid creating arbitrary new charges.
- [ ] **Evidence:** redirects do not confirm payment on their own; webhooks are authenticated and matched to the exact transaction.
- [ ] **Deduplication:** requests, events, captures, refunds, and side effects have controls fitting business scope.
- [ ] **Exceptions:** late captures post-cancel, double captures, amount mismatches, and unknown refunds have states and owners.
- [ ] **Reconciliation:** discrepancies can be found and corrected via controlled actions preserving financial history.
- [ ] **Testing:** covered tampered requests, wrong permissions, step skipping, concurrency, duplicates, and lost outcomes with side-effect verification.

A logically secure payment flow must preserve the exact same rules when requests arrive once cleanly, when users deliberately reorder steps, and when networks or processes fail. A checklist has value when every rule connects to a server enforcement point, a data consistency mechanism, and a verifiable test scenario.
