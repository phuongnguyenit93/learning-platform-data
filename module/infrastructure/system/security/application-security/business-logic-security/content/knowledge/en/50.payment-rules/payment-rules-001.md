# Payment intent ownership

In the **Payment Rules** chapter, payment intent ownership is the constraint that defines which obligation a payment intent is created for, which tenant it belongs to, which account receives the funds, and which principals are allowed to operate on it. If this constraint is not protected, a user can attach someone else's transaction to their own order, use a low-value payment to unlock a high-value order, or replay the same payment result across multiple orders.

This lesson uses a hypothetical sales system. Here, the term **payment intent** refers to the object representing a payment's intent and lifecycle; it does not assume any specific provider's API or statuses. When implementing, the model must be mapped to the actual integration contract. The focus is on business invariants, state machines, object-level authorization, transactions, idempotency, and testing for business logic abuse.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish between the buyer, payer, order owner, tenant, and receiving merchant account.
- Design bindings between orders, payment obligations, payment attempts, and provider objects.
- Enforce authorization on create, read, client-side data retrieval, confirm, capture, cancel, and refund operations.
- Prevent reuse of a payment intent or payment result outside its accepted scope.
- Handle retries, webhooks, timeouts, and late-arriving payments without double-recording funds or duplicate fulfillment.
- Build tests that prove the right amount is recorded for the right obligation of the right order.

## 2. A payment intent has multiple ownership relationships

### 2.1. No single customerId field solves all authorization

Consider the following principals and objects:

| Component | Question it answers | Example in the hypothetical system |
|---|---|---|
| Actor | Who is calling the application? | Logged-in customer, invited payer, staff member |
| Tenant | Which organization's scope does the data belong to? | Store or organization serving the request |
| Order owner | Who has rights over the order? | Customer who created the order or purchasing organization |
| Payer | Who is allowed to provide or use the payment instrument? | Instrument owner or an authorized user |
| Payment obligation | Which specific receivable is being paid? | Payment for the finalized pricing version of an order |
| Merchant account | Where must the funds be received? | Provider account chosen by the backend per tenant and business configuration |
| Provider object | Which external object executes this intent? | Corresponding payment intent, authorization, or transaction |

In a typical individual order, the order owner and the payer may be the same person. Systems supporting gifting, paying on behalf of someone else, or corporate accounts may allow them to differ. Policy must explicitly define that distinction, rather than always comparing a single `customerId` or always skipping payer checks.

A provider customer ID also does not automatically become an application identity. A server-managed mapping is required within the proper provider and merchant account scope.

### 2.2. Bindings must be created and held on the server

A conceptual structure might look like:

```text
Tenant
  -> Order
      -> PaymentObligation
          -> PaymentAttempt
              -> ProviderPaymentIntent
```

Example:

```text
tenantId                  tenant_1
orderId                   ord_3001
paymentObligationId       obligation_81
pricingSnapshotVersion    6
amountDue                 480000
currency                  VND
paymentAttemptId          attempt_501
provider                  PROVIDER_A
providerEnvironment       LIVE
merchantAccountId         merchant_12
providerIntentId          intent_ext_910
```

This binding is created by the backend from trusted data. The client can express the intent to "pay for this order," but cannot unilaterally decide that `intent_ext_910` belongs to `ord_3001`.

### 2.3. Ownership is not permission to modify every field

A customer having permission to pay for their order does not mean they have permission to modify the amount, currency, receiving account, pricing version, or `PAID` status.

Similarly, a staff member having permission to view a payment attempt does not automatically have permission to capture, refund, or move a payment to another order. Each action requires its own permission and business conditions.

## 3. Abuse chains to block

### 3.1. Attaching someone else's intent to your own order

An insecure API might accept:

```http
POST /orders/ord_attacker/mark-paid
Content-Type: application/json

{
  "providerIntentId": "intent_of_another_customer"
}
```

Then the backend merely asks the provider whether the intent succeeded. If it succeeded, it marks the current order as paid.

Querying the provider does not fix the flaw if the application never checked which obligation that intent was originally created for. A real transaction with real money can still be assigned to the wrong target object.

### 3.2. Using a small payment for a large order

An abuser pays `48.000 VND` for order A and then submits that transaction ID to order B worth `480.000 VND`. If the backend only checks `status = succeeded`, order B may be unlocked even though sufficient funds were never received.

Even when two orders have the same price, the binding must still be verified. Matching amounts do not mean the same payment obligation.

### 3.3. Replaying one success across multiple orders

If every order is allowed to accept the same provider transaction, an abuser can repeat a paid ID. Deduplicating by HTTP request or webhook event is not enough: different requests can still refer to the same funds.

### 3.4. Paying the right amount to the wrong receiving account

In a multi-tenant or multi-merchant-account system, a succeeded intent in account A does not prove account B collected the funds. Mixing test and live environments can also produce a "succeeded" result that is meaningless for the order being processed.

Therefore, the conditions are not just `amount` and `currency`. They must include the provider, environment, merchant account, binding, and corresponding state semantics.

### 3.5. Keeping an old intent after the order changes

A customer receives client-side data to pay for pricing version 6, then changes the cart, quantities, or shipping fee. If pricing version 7 still accepts the payment from version 6 as payment in full, the system has broken the link between the approved price and the funds actually collected.

This cannot be solved merely by hiding the old payment button. A client that already holds the data can continue submitting requests directly within whatever limits the provider allows.

## 4. Write business invariants before designing the API

| Invariant | What it protects |
|---|---|
| Every payment action targets the right tenant and authorized object | No access or modification by guessing IDs |
| A provider intent binds only to its defined obligation scope | No transferring a used intent to another order |
| Amount, currency, and receiving account are determined by the server | No trusting client-declared financial data |
| Payment results are recorded against the right pricing snapshot or adjustment workflow | No paying an old price to receive goods at a new price |
| An actual capture transaction is recorded at most once | No double-crediting funds from repeated events or requests |
| Only appropriate collection evidence satisfies the obligation | No treating redirects, client flags, or authorizations as captures |
| Attempts that may still collect funds are coordinated against the same budget | No arbitrarily opening a new attempt while an old attempt's outcome is unclear |
| Fulfillment is unlocked only according to finalized payment rules | No double shipping or shipping before conditions are met |
| Decisions are traceable and reconcilable | Mapping, ledger, audit, and effect identifiers exist |

Invariants must hold across public endpoints, admin endpoints, workers, webhooks, and operational tools. One secure flow does not compensate for another endpoint allowing direct edits to `order.paid = true`.

### 4.1. Data constraints complementing authorization

Typical constraints include:

```text
UNIQUE(provider, environment, merchantAccountId, providerIntentId)

UNIQUE(provider, environment, merchantAccountId, providerCaptureId)

UNIQUE(tenantId, actorId, operation, idempotencyKey)
```

External identifier keys must be designed according to the actual contract; if an ID is only unique within a given scope, that full scope must be stored. A system storing multiple object types in a shared table may need to include the object type in the key.

The intent uniqueness constraint prevents multiple bindings to the same external object. The capture constraint prevents recording a single collection twice. The idempotency constraint handles repeated requests. These three do not replace one another.

## 5. Per-action authorization

### 5.1. Check permissions on internal objects first

Requests should start with the application's business identifier:

```http
POST /orders/ord_3001/payment-attempts
Authorization: Bearer <access-token>
Idempotency-Key: create-attempt-example-1
Content-Type: application/json

{
  "expectedOrderVersion": 14,
  "paymentMethodType": "SUPPORTED_METHOD"
}
```

The backend performs:

```text
authenticate(actor)
load order within actor.tenantId
authorize(actor, PAY_ORDER, order)
evaluate payment policy and order state
derive obligation, amount, currency, merchant account
```

Do not use `customerId` or `tenantId` from the request to replace the current actor. Even tenant-scoped queries still require checking permission on the specific order within that tenant.

### 5.2. Illustrative authorization matrix

| Action | Potentially authorized principal | Additional conditions |
|---|---|---|
| Create attempt | Order owner or user granted permission to pay | Order and obligation still permit payment |
| View attempt status | Principal authorized to view the order's payments | Do not expose sensitive data or payer details beyond need |
| Retrieve client-side confirmation data | Payer authorized for the current attempt | Valid scope, not revoked, valid state |
| Confirm payment | Payer or delegated server flow | No change to binding, amount, or merchant |
| Capture | Server process or staff with dedicated permission | Valid authorization, amount, and fulfillment policy |
| Cancel intent | Principal allowed by policy | Verify actual provider state and outcome |
| Refund | Authorized service or staff member | Valid refund ledger and budget |

An endpoint accepting `paymentAttemptId` must still traverse from the attempt to the obligation/order and verify current permissions. Do not merely check that the attempt exists.

### 5.3. Payment instruments also have their own permissions

If using a saved instrument, a `paymentMethodRef` is only an identifier. The server must prove the actor is allowed to use that instrument within the exact vault, provider customer, and merchant account scope required by the integration.

Permission to pay an order does not automatically grant permission to use any other customer's payment instrument. Conversely, permission to use an instrument does not automatically grant permission to edit or view any order.

Do not store or include full card data in request examples, logs, or audits as a substitute for secure mapping.

## 6. Guest checkout and delegated payments

### 6.1. Allow someone else to pay via an explicit grant

If the product allows another person to pay on someone's behalf, model a narrow grant such as `PayOrderGrant`:

```text
grantId
tenantId
orderId
paymentObligationId
allowedActions
expiresAt
revokedAt
```

This grant can allow viewing minimal details needed to approve payment, without implicitly granting access to full addresses, purchase history, or changing the recipient.

When the obligation or material terms change, the grant must be re-evaluated or replaced according to policy. Do not treat an old link as a blanket license to pay every future version of the order.

### 6.2. A guest token is a scoped capability

For unauthenticated guests, an unpredictable, securely managed token with an explicit expiration and scope can be used. The backend maps the token to the exact tenant, order, and allowed actions, instead of trusting a client-supplied `guestCustomerId`.

A leaked token exposes the permissions it carries. Do not put it in logs or share it in URLs that may be collected unnecessarily. Revocation and rotation must follow the application's session model.

Do not automatically attach an order to a newly signed-in account just because the user's email matches the email on the order. Linking requires an appropriate proof-of-ownership mechanism.

### 6.3. Client-side credentials are not order ownership

Some integrations issue a token or secret for the client to perform a set of operations on a provider intent. Treat it as sensitive data carrying capability within the integration's scope.

Knowing the secret does not make the caller the order owner in the application. Conversely, knowing `providerIntentId` does not mean one is entitled to fetch the secret. The endpoint issuing client-side data must check permissions on the attempt, current state, and binding before every response.

Do not embed secrets in internal events or audits. Return them only to the authorized client flow when required by the integration, and do not return the entire provider object as a shortcut.

## 7. Compute amount and currency from server data

A hypothetical pricing snapshot:

```text
Item subtotal:             500.000 VND
Accepted discount:          50.000 VND
Accepted shipping fee:      30.000 VND
Payment obligation:        480.000 VND
```

The backend creates the intent for `480000 VND` in the monetary representation specified by the integration. The client cannot send `amount = 1`, a different `currency`, or a different `merchantAccountId` to affect the actual charge amount.

Principles:

- Use integers in the specified currency unit or an appropriate decimal type; never use binary floating-point numbers for money calculations.
- Define currency and rounding rules in the pricing snapshot.
- Do not assume all currencies have the same number of decimal places or the same representation across all APIs.
- Do not take totals from the UI or current catalog prices instead of the order's finalized price.
- Bind payment method, promotions, and method-dependent fees to the exact pricing version.
- Reject invalid values, out-of-bounds values, or overflowing representations before sending to the provider.

For zero-value orders under policy, use a dedicated workflow for fulfilling a no-charge obligation. Do not fabricate a fake "succeeded payment" mixed with real-money captures.

### 7.1. When an order changes, do not silently change owner or obligation

For example, the order changes from `480000 VND` to `580000 VND`. Choose one of the explicitly defined designs:

- No financial impact yet: invalidate the old flow, confirm the provider can no longer collect on the old intent, and create a new intent for the new obligation.
- Funds already collected: keep the old ledger and binding; create a separate adjustment obligation for the difference or process a refund per policy.
- Pending impact with unknown outcome: hold the modification or new attempt to reconcile first.

Do not mutate `orderId`, merchant, or pricing version on an already used intent to make it look as if it had been created for the new data. Financial history must preserve its original meaning.

Even if the provider allows updating certain fields in certain states, that technical capability must still be wrapped by application policy. Do not infer that every state can be updated safely.

## 8. Separate obligation, attempt, and collection state

### 8.1. An order can have multiple attempts, but not arbitrary multiple collections

Customers may retry after a decline, switch payment methods, or return to a payment session. Therefore, a one-obligation-to-many-attempts relationship over time is typically needed.

However, old attempts that may still collect funds must be accounted for in coordination. Selecting a "current attempt" in the database does not automatically invalidate old secrets at the provider.

For example, a safe policy is not to open a replacement attempt while a prior attempt is processing or has an unknown outcome, unless a coordination protocol exists that proves collection bounds. Before allowing replacement, confirm the old state can no longer produce a charge under the provider contract.

### 8.2. Illustrative state machine

```mermaid
stateDiagram-v2
    [*] --> INTENT_CREATING
    INTENT_CREATING --> READY: Trusted provider binding saved
    READY --> PROCESSING: Confirmation started
    PROCESSING --> AUTHORIZED: Authorized, not yet captured
    AUTHORIZED --> CAPTURE_PENDING: Capture intent accepted
    CAPTURE_PENDING --> CAPTURED: Actual capture confirmed
    PROCESSING --> CAPTURED: Supported direct-collection flow
    READY --> CANCEL_PENDING: Cancellation requested
    CANCEL_PENDING --> CANCELED: Provider confirmed appropriate outcome
    INTENT_CREATING --> RECONCILIATION_REQUIRED: Creation outcome unknown
    PROCESSING --> RECONCILIATION_REQUIRED: Payment outcome unknown
    CAPTURE_PENDING --> RECONCILIATION_REQUIRED: Capture outcome unknown
```

This diagram shows only a subset of primary flows. `RECONCILIATION_REQUIRED` must be resolved using evidence to reach the corresponding actual state; it is neither a guaranteed failure nor a license to create a new transaction.

State names are internal. Real integrations may have additional authentication steps, redirects, or long processing times. Any mapping must preserve the following distinctions:

- **Intent created** does not mean funds have been collected.
- **Client-side confirmation succeeded** does not by itself become server evidence to record funds.
- **AUTHORIZED** usually represents a different state from **CAPTURED**; use it strictly according to the semantics defined by the integration.
- **CAPTURED** is evidence of an appropriate collection, not a guarantee that refunds or disputes will never occur later.

If a product allows fulfillment based on authorization or a pay-later method, that unlock condition must be an explicit separate policy. Do not label a different business condition as "funds collected."

### 8.3. Budget and actual collection

For an obligation in the full-payment example, let:

```text
D = amount due for the obligation
P = captured amount validly allocated to the obligation
R = budget currently reserved for operations that may still collect, including UNKNOWN

P + R <= D
```

This is an invariant when **accepting a collection intent** in the application's ledger. All flows collecting for the obligation must share the same budget and atomic update protocol.

Never conceal external reality to make the formula look clean. If due to an integration incident or out-of-band execution the provider over-collected, still record every actual transaction, classify the excess, and route it to reconciliation or an appropriate refund workflow. Do not drop the second transaction just because the order is already `PAID`.

## 9. Transactions and idempotency when creating attempts

### 9.1. Persist the intent durably before calling the provider

An intent creation flow might consist of:

1. Authenticate, validate schema limits, and check authorization on the order.
2. Inside a transaction, lock the obligation, and check version and eligibility.
3. Claim the idempotency key, create the local attempt, and record a provider-intent creation operation with a stable identifier.
4. Write the outbox and audit records, then commit.
5. Worker calls the provider after commit using the amount, currency, and merchant from the local attempt.
6. Save the verified provider binding on the attempt, then allow the client to retrieve necessary data via an authorized endpoint.

Do not hold a database transaction open across a long network call. A database rollback cannot revoke an intent the provider has already created.

### 9.2. Idempotency scope

Example:

```text
scope = (tenantId, actorId, CREATE_PAYMENT_ATTEMPT, idempotencyKey)

fingerprint = hash(
  orderId,
  expectedOrderVersion,
  paymentMethodType,
  other allowed fields that change request meaning
)
```

Do not include access tokens or card details in the fingerprint. Payload normalization must follow consistent rules.

| Scenario | Behavior |
|---|---|
| Same key, same fingerprint | Check current permissions, then return the prior result or in-progress status |
| Same key, different order/method/version | Return conflict; do not reinterpret the intent |
| Concurrent requests with same key | Unique constraint and transaction preserve one outcome |
| Different key while an unfinished attempt exists | Apply active-attempt rules; do not automatically open extra collection capacity |
| Lost response after commit | Return the already-created local attempt |

Do not store keys only in the memory of a single instance. Bindings and deduplication decisions must survive restarts.

### 9.3. Provider-side idempotency is a separate layer

Creating an intent or capturing requires a stable business identifier, such as `providerCreateOperationId` or `captureOperationId`. Retries of the same operation keep the same identifier and payload.

If the provider supports idempotency, reuse the key according to the integration contract. If a timeout occurs after the provider may have executed the request, do not generate a new key and resend it as a different intent.

If reliable deduplication or lookup is unavailable, maintain a pending state and a reconciliation workflow. The fact that the previous HTTP request failed does not prove financial impact did not occur.

When HTTP idempotency keys expire, business constraints and the ledger must still prevent reusing funds or capturing the same obligation beyond its limit.

## 10. Pseudocode for creating a payment attempt

The following code illustrates the processing order, not directly compilable Java. It assumes pricing is finalized on the server and all related writers participate in the order and obligation locking/versioning protocol.

```java
CreateAttemptReply createPaymentAttempt(
        AuthenticatedActor actor,
        OrderId orderId,
        CreateAttemptCommand command,
        String idempotencyKey) {

    validateAllowedFieldsAndLimits(command, idempotencyKey);

    return transactions.execute(() -> {
        Order order = orders.lockByTenantAndId(actor.tenantId(), orderId)
                .orElseThrow(this::notFound);
        authorization.requireCanPay(actor, order);

        RequestScope scope = scopeFor(actor, "CREATE_PAYMENT_ATTEMPT", idempotencyKey);
        Fingerprint fingerprint = fingerprintOf(orderId, command);
        StoredRequest previous = idempotency.find(scope);
        if (previous != null) {
            requireSameFingerprint(previous, fingerprint);
            return previous.originalReplyOrProcessingReply();
        }
        idempotency.claimWithUniqueConstraint(scope, fingerprint);

        PaymentObligation obligation = obligations.lockCurrentForOrder(order);
        PaymentAttempt unresolved = attempts.findAttemptThatMayStillCollect(obligation);
        if (unresolved != null) {
            CreateAttemptReply reply = replyForExistingAttempt(unresolved);
            idempotency.complete(scope, reply);
            return reply;
        }

        order.requireVersion(command.expectedOrderVersion());
        paymentPolicy.requireMayStartPayment(actor, order, obligation, command);

        Money amount = obligation.remainingAmountAllowedToCollect();
        amount.requireStrictlyPositive();
        MerchantRoute route = merchantRouting.resolveFromTrustedContext(order);

        PaymentAttempt attempt = attempts.createImmutableBinding(
                order, obligation, amount, route, command.paymentMethodType());
        collectionBudget.reserveForAttempt(obligation, attempt, amount);

        outbox.appendCreateProviderIntent(attempt);
        audit.recordAttemptCreated(actor, order, attempt);

        CreateAttemptReply reply = acceptedForCreation(attempt.id());
        idempotency.complete(scope, reply);
        return reply;
    });
}
```

Key points to note:

- Amount and merchant route are not taken from the request body.
- The branch returning an in-progress attempt does not alter that attempt's payment method or payload. If the new request asks for a different method, the response must indicate it is blocked or conflicted per contract, rather than pretending a change occurred.
- Permissions are checked before replay. Deadlines or business states for a new intent must not be re-applied to turn a committed replay into a new charge.
- `claimWithUniqueConstraint` must handle database contention properly. If a transaction fails and forces a rollback, the result must be read in a new transaction.
- Attempt, budget, idempotency, audit, and outbox commit or roll back together.
- Do not store secrets in cached idempotency responses unless necessary. The endpoint issuing client-side credentials has its own current authorization checks.
- If the remaining amount due is zero, the flow must recognize the obligation as already satisfied or not requiring collection; do not create a fake positive attempt.

The worker must then verify that the received provider object is actually in the right account, environment, amount, and currency before saving the binding. If the provider finished creating it but local storage failed because the process crashed, recovery must use the stable operation identifier or a trusted lookup, rather than unconditionally creating a new object.

## 11. Only trusted server evidence records a payment

### 11.1. Redirects and client notifications are not collection evidence

Do not implement:

```java
// Buggy example: the user can call this URL directly.
if (request.queryParam("payment_status").equals("success")) {
    orders.markPaid(request.queryParam("orderId"));
}
```

The post-payment return page can serve display purposes or ask the server to check status. It must never set financial status from the query string.

Similarly, `paymentSucceeded: true` from JavaScript does not prove the server received funds. Client-side results must be reconciled via verified webhooks or server-to-server queries per the integration contract.

### 11.2. Signed webhooks still require binding verification

A valid signature helps verify the message per the provider's mechanism. It does not automatically prove every order mentioned in the payload is authorized to receive those funds.

The processing flow must check:

1. Verify the webhook using the integration mechanism, with the right key and environment/account scope.
2. Preserve the exact data needed for verification, such as the raw body if the signature scheme requires it; do not substitute re-serialized JSON.
3. Look up the internal mapping using the fully scoped provider identifier.
4. Cross-check amount, currency, merchant, and relationship to the obligation.
5. Distinguish authorization, capture, refund, and non-collection events.
6. Record the actual transaction using a unique financial identifier.
7. Re-evaluate the obligation and order status via valid transitions.

If no binding is found, record the unmapped event for reconciliation. Do not auto-create a binding based on `metadata.orderId` or `customerId` present in the payload.

### 11.3. Metadata is only supporting correlation data

The backend may record `localAttemptId` in metadata for lookup or post-incident recovery. That value is not independent ownership.

Even when metadata was originally created by the server, it must be verified against the stored operation identifier, provider account, amount, currency, and other immutable attributes. Do not let a webhook arbitrarily select a tenant or order based solely on metadata.

For unmapped objects caused by a crash between provider success and local commit, only a fully verified recovery flow may attach them to a local attempt.

## 12. Inbox, ledger, and transactions for processing results

### 12.1. Event deduplication and collection deduplication are two different things

A provider may redeliver the same event. A single capture transaction may also be described by multiple distinct events. Therefore:

```text
Inbox dedup:
  (provider, environment, accountScope, providerEventId)

Financial dedup:
  (provider, environment, merchantAccountId, providerCaptureId)
```

Here, `providerCaptureId` represents the actual collection identifier under the integration. If the provider does not supply a field with that name, identify an equivalent stable financial reference; do not derive it solely from the event ID or `orderId`.

If an intent supports multiple captures, a unique constraint on intent ID across the entire ledger could drop subsequent valid collections. Conversely, if every event is treated as a new collection, the system may double-credit funds.

### 12.2. Do not mark processed before recording funds

A durable inbox flow might:

1. After verification, save the event in state `RECEIVED` with a unique constraint.
2. Worker prepares necessary evidence; if calling the provider is needed, do so outside long transactions.
3. Inside the processing transaction, lock the inbox record, attempt, and obligation in a consistent order.
4. Re-verify the binding and confirm the evidence still matches.
5. Write to the ledger, move budget from reserved to collected accordingly, and update state.
6. If the obligation is satisfied under policy, record the order state transition and a single fulfillment outbox entry scoped by business rules.
7. Write the audit record and mark the event processed in the same transaction.

If the process crashes before commit, the worker can reprocess. If it crashes after commit but before acknowledging, deduplication and the ledger protect against redelivery.

A dangerous bug is setting `processed = true`, committing, and only then updating the ledger. Crashing between the two steps leaves the event skipped while funds remain unrecorded.

### 12.3. Pseudocode for applying a capture

```java
void applyVerifiedCapture(VerifiedProviderEvidence evidence) {
    transactions.execute(() -> {
        InboxEvent inbox = inboxRepository.lock(evidence.eventScope());
        if (inbox.isProcessed()) return;

        PaymentAttempt attempt = attempts.lockByProviderBinding(
                evidence.provider(), evidence.environment(),
                evidence.merchantAccountId(), evidence.intentId());
        PaymentObligation obligation = obligations.lock(attempt.obligationId());

        bindingPolicy.requireMatches(attempt, obligation, evidence);
        evidence.requireActualCapture();

        boolean inserted = ledger.recordCaptureIfAbsent(
                evidence.financialTransactionKey(),
                attempt.id(), evidence.amount(), evidence.currency());

        if (inserted) {
            collectionBudget.applyConfirmedCapture(obligation, attempt, evidence);
            paymentState.applyAuthoritativeCapture(attempt, evidence);
            fulfillmentPolicy.evaluateAndRecordReleaseIfAllowed(obligation);
        }

        audit.recordEvidenceProcessed(attempt, evidence, inserted);
        inbox.markProcessed();
    });
}
```

This pseudocode does not replace flows for unmapped objects, mismatched amounts, or collections arriving after order cancellation. Those cases must be recorded and investigated via dedicated states; do not force them through `requireMatches` and lose track of actual transactions.

`recordCaptureIfAbsent` must be atomic at the database level, not a `SELECT` check followed by an unprotected `INSERT`. When a unique conflict fails the transaction, follow the database's rollback/retry protocol.

Fulfillment outbox entries and obligation satisfaction state need business-scoped constraints. Deduplicating a single inbox event is not enough if two different events both cause code to emit a shipping command.

## 13. Late, out-of-order callbacks and modified orders

### 13.1. Do not use a last-event-wins rule

An old event reporting processing may arrive after a capture confirmation event. Never regress an attempt from `CAPTURED` back to `PROCESSING` just because the older event arrived later.

Immutable transactions, such as confirmed captures, are preserved in the ledger. Refunds or disputes are separate business events, not deletions of collection history.

If payloads conflict or lack sufficient semantics, query and reconcile per the integration. Do not infer financial ordering from the arrival time of HTTP requests at the application.

### 13.2. Payment arriving after order cancellation

A canceled order does not mean the provider cannot report a late capture from an operation sent earlier. When the collection is real:

- Record the funds against the right attempt and ledger.
- Do not automatically reopen the order or ship goods merely because funds arrived.
- Create a refund obligation or route for handling per policy, with deduplication identifiers.
- Reconcile provider state with the ongoing cancellation flow.

Do not ignore all callbacks for closed orders; doing so can prevent actually collected funds from being reflected.

### 13.3. Old attempts can still produce real outcomes

An attempt that is no longer the active choice must still be tracked. If an unexpected collection arrives, record it against the original binding and classify it properly; do not move the collection to a new attempt or another order for convenience.

Allowing a new attempt while an old one can still collect must be governed by an explicit control protocol. Merely incrementing a local `attemptVersion` does not make an old provider request disappear.

## 14. Capture and fulfillment also need separate permissions and guardrails

A successful authorization does not mean any process may capture any amount. A capture command requires:

- The right local attempt and provider binding.
- Valid authorization state and integration conditions.
- An amount within the allowed remaining portion, accounting for in-flight and completed captures.
- Business authorization of the caller or service identity.
- Order not canceled or held under relevant policy.
- A stable operation identifier for retries and reconciliation.

Capture and order cancellation must coordinate on the same obligation or relevant aggregate. If capture wins before the cancellation barrier, the cancellation flow must know a financial obligation has arisen. If cancellation wins, no new capture may be initiated from stale data.

After recording funds, fulfillment must also check order state and its own policies. `payment_received` is not a command to bypass item verification, inventory, shipping destination, or anti-fraud checks.

If the fulfillment unlock mechanism is asynchronous, the event must target the exact order/obligation and required version. The consumer must deduplicate so multiple payment events do not create multiple shipments for the same scope.

## 15. Shortcuts to eliminate

| Shortcut | Why it is dangerous | Alternative |
|---|---|---|
| Accepting `providerIntentId` and attaching it to any order | Enables claiming another object's funds | Look up server-created binding first |
| Comparing only the amount | Two orders with the same amount are still two obligations | Compare full binding and authorization |
| Marking paid from a redirect | Users can send the request themselves | Verified and reconciled server evidence |
| Using `metadata.orderId` as authority | Metadata does not replace mapping and provider scope | Immutable internal mapping, verified recovery |
| Letting the client choose the merchant account | Can redirect where funds are received | Routing from trusted server configuration |
| Creating a new attempt after every timeout | The old attempt may have collected or may still collect | Keep identifier, budget, and reconcile |
| Marking processed before updating funds | Outcomes can be lost between commits | Inbox, ledger, state, and outbox in proper transactions |
| Deduplicating only by event ID | One capture can produce multiple events | Deduplicate by actual financial transaction |
| Editing foreign keys when funds are misassigned | Destroys history and risks double counting | Adjustment workflow with ledger, permissions, and audit |

If there is a genuine business need to allocate one payment across multiple obligations, build a dedicated allocation model ensuring total allocations never exceed collected funds and enforcing explicit permissions. Do not broaden things implicitly by dropping the unique binding in the one-intent-per-obligation-scope example.

## 16. Testing business logic attacks

### 16.1. Scenario matrix

| Scenario | Test method | Outcome to prove |
|---|---|---|
| Someone else's attempt | Change `paymentAttemptId` when viewing or fetching secret | Cannot read details or act outside authorization |
| Someone else's order | Create attempt with another owner's `orderId` | Does not create provider object or new obligation |
| Cross-tenant | Mix order, attempt, or obligation from another tenant | No access and no cross-tenant binding created |
| Identity spoofing | Send `customerId`, `tenantId`, `isAdmin` in body | Does not alter actor or authorization scope |
| Unauthorized instrument | Use another user's saved payment method | Cannot use merely by knowing the ID |
| Intent hijacking | Attach succeeded intent from order A to order B | Does not mark B paid, even with identical amount |
| Underpayment | Use a small transaction for a large obligation | Obligation is not considered satisfied |
| Wrong currency | Same number but different currency | Not added as the same currency |
| Wrong merchant | Intent succeeded on a different receiving account | Not recorded as collection for current obligation |
| Environment mixing | Use a test object for a live order | Does not unlock a live-environment order |
| Price tampering | Send chosen amount, currency, or fee | Provider is called with server-finalized values |
| Stale pricing version | Change cart or fee after creating intent | Old collection does not automatically satisfy new obligation |
| Fake redirect | Call the `success` URL directly | Does not update financial state from query params |
| Fake or wrong metadata | Event contains an orderId different from mapping | Does not assign funds by arbitrary metadata |
| Unverified webhook | Send payload with status succeeded | Does not create ledger entry or fulfillment |
| Repeated event | Resend the same event multiple times | One business processing outcome |
| Different events, same capture | Two event IDs describing the same collection | Ledger has only one corresponding capture entry |
| Partial captures | Multiple valid captures for the same intent | Does not drop later captures; does not mark paid too early |
| Same key, different request | Change order or method | Idempotency conflict; does not create another intent |
| Different key, same obligation | Concurrently create multiple attempts | Does not open excess collection capacity beyond policy/budget |
| Provider timeout | Provider acted, local outcome unknown | Keeps attempt unknown; does not create new effect with new key |
| Process crash | Crash after provider success, before saving binding | Recovers the right object instead of unconditionally creating a new one |
| Out-of-order callback | Processing arrives after captured | Does not regress state or erase collection |
| Capture after cancellation | Late collection evidence arrives | Records funds, does not auto-ship; handles follow-up obligation |
| Revoked permission | Retry old key after losing order access | Does not replay data beyond current permissions |
| Expired grant | Use an expired pay-on-behalf link | Cannot retrieve secret or perform new actions |
| Duplicate fulfillment event | Multiple notifications satisfy the obligation | Does not ship multiple times |

### 16.2. Concurrency testing with controlled schedules

Do not rely solely on `sleep` hoping to trigger a race. Use barriers/latches and a mock provider with deterministic pause points.

Example with two attempt-creation requests:

```text
1. Request A locks the obligation, prepares to create an attempt.
2. Request B reaches the same point and must wait per protocol.
3. A writes attempt + budget + outbox and commits.
4. B re-reads and sees an unfinished attempt.
5. B returns the existing attempt or conflicts per contract, without creating a new intent.
```

Example with workers processing events and retries:

```text
1. Provider confirms capture C1.
2. Two events E1 and E2 both describe C1 and are processed concurrently.
3. Transactions contend on binding/obligation and the unique key of C1.
4. Only one write records capture C1 and adjusts the budget accordingly.
5. The obligation is satisfied at most once for emitting fulfillment commands.
```

Also interleave order cancellation against capture, and price modification against intent creation. Each schedule must show which side holds the lock or wins the conditional update, and what state the losing side reads afterward.

### 16.3. Invariant-based assertions

Beyond HTTP status codes, verify:

- Tenant/order/obligation/attempt/provider object relationships have not been improperly altered.
- Amount, currency, merchant, and pricing snapshot were actually used when calling the provider.
- Total reserved budget and collected amounts are allocated per policy.
- Actual financial transaction count, not just SDK call count.
- Ledger has exactly one record per actual capture, even across multiple events.
- No other order is unlocked by the same collection.
- Fulfillment outbox does not emit duplicate shipping effects.
- Unmapped events and anomalous funds are still stored for reconciliation.
- Responses, events, and logs contain no secrets or unauthorized payer data.

A safe retry may call the provider multiple times with the same operation ID while creating only one effect. Counting HTTP calls is insufficient to determine whether duplicate charging occurred.

## 17. Audit and ownership reconciliation

Audit logs should answer: who initiated, for which order, which price was accepted, which account received funds, which provider object executed it, and which evidence changed the state.

Useful fields:

```text
tenantId, orderId, paymentObligationId, paymentAttemptId
actorId, actorType, delegatedGrantId
pricingSnapshotVersion, amount, currency
provider, environment, merchantAccountId
providerIntentId, providerCaptureId
operationId, providerEventId, correlationId
action, decision, reasonCode, decisionTime
```

Do not log access tokens, client secrets, provider keys, or full card details. Permission to view audits and permission to view sensitive payment data must be separated on a need-to-know basis.

Monitor for:

- Repeated attempts to access attempts not belonging to the actor or tenant.
- Repeated reuse of old keys with different payloads.
- Long-lived unmapped intents or events.
- Captures with amount/currency/merchant mismatched against their binding.
- Multiple attempts with unknown outcomes for the same obligation.
- Post-cancellation collections, over-collections, and discrepancies between the ledger and provider data.

Operational workflows require authorized commands and audits to repair mappings or handle discrepancies. Do not let staff simply type an intent ID into an order and click "paid" without verifying the binding and actual transaction.

## 18. Practice exercises

### Exercise 1: Designing bindings

An application has two tenants; each tenant uses one merchant account and has both test and live environments. Each order can have multiple payment attempts, but only one open full-payment obligation.

Identify:

1. The immutable fields of a local payment attempt.
2. The unique keys for intents, captures, and idempotency requests.
3. The permissions to check before returning client-side credentials.
4. The conditions allowing a replacement attempt to be created.

Hint: a succeeded object in another account or another environment does not satisfy the current obligation.

### Exercise 2: Blocking payment hijacking

Orders A and B both cost `480.000 VND`. A has been paid; B's owner learns A's intent ID and sends it to B's API.

Explain why comparing amounts is not enough, which mapping the server must look up, and which unique constraint helps prevent reusing the collection. Describe how to respond without leaking details of A's payment.

Hint: the payment is real, but the caller's allocation permission is invalid.

### Exercise 3: Funds arriving after cancellation

A capture has been sent to the provider. The customer requests order cancellation; afterward, the provider reports funds were collected, and the worker receives the callback twice with two different event IDs.

Describe:

- How to record exactly one capture.
- Why the order must not be reopened automatically for shipping.
- How to create a refund obligation per policy without creating two refunds.
- What data is needed to reconcile while local and provider states temporarily differ.

Hint: event dedup, capture dedup, and refund-obligation dedup are three separate scopes.

## 19. Implementation checklist

- [ ] Relationships among actor, tenant, order owner, payer, and merchant account are clearly modeled.
- [ ] Every operation on an attempt checks object-level permissions and current allowed actions.
- [ ] Guest/delegated payments use grants or tokens with scoped permissions, expiration, and revocation mechanisms.
- [ ] Amount, currency, pricing snapshot, and merchant route originate from the server.
- [ ] Bindings to provider objects are stored internally and never arbitrarily reassigned from client-supplied IDs.
- [ ] Provider, environment, and account scope are included in identifiers where required.
- [ ] Authorization, capture, and fulfillment unlock conditions are kept distinct.
- [ ] Old attempts that can still collect or have unknown outcomes are accounted for in budget coordination.
- [ ] API retries and provider retries use stable identifiers at each respective layer.
- [ ] Webhooks are verified, matched against bindings, and deduplicated at both the event and financial-transaction levels.
- [ ] Ledger, state transitions, audit, and outbox share appropriate transaction boundaries.
- [ ] Late, mismatched, and unmapped collections are still stored for reconciliation.
- [ ] Tests cover intent hijacking, cross-tenant, wrong merchant, stale pricing, race conditions, timeouts, and repeated events.
- [ ] Secrets, tokens, and sensitive data are not leaked via responses, events, or logs.

Payment intent ownership is protected when every intent and collection maintains its tie to the right obligation, the right authorized principal, and the right receiving account. Every state transition must rely on evidence matching that binding; an isolated valid ID or success status is never enough for the application to record a payment.
