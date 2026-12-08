# Untrusted hidden controls: do not trust data merely because it is hidden on the UI

## 1. Lesson objectives

In the **Client Trust** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **untrusted hidden controls** emphasizes that data passing through the client does not become authoritative just because normal users cannot see it or edit it directly on a form.

A hidden input may hold an orderId, price, permission, workflow step, or token. Those values serve different roles, yet all must be interpreted and verified by the server according to the contract when received back.

Directly trusting fields such as unitPrice, approved, isPaid, or ownerId because they were “server-rendered into a hidden input” exposes the system to price tampering, approval step skipping, unauthorized operations, or duplicate processing.

After this lesson, you will be able to:

- Distinguish control visibility from data trustworthiness.
- Identify which fields are user choices, references requiring verification, server-decided values, or purpose-specific tokens.
- Design backends that do not rely on hidden buttons, locked fields, or prior JavaScript validation.
- Use quotes, CSRF tokens, versions, and idempotency keys in their proper roles.
- Test directly modified requests and confirm no unauthorized business side effects occur.

## 2. Hidden is a UI property, not proof of authority

Consider a form:

~~~html
<form method="post" action="/checkout/confirm">
  <input type="hidden" name="cartId" value="cart-31">
  <input type="hidden" name="unitPriceMinor" value="200000">
  <input type="hidden" name="discountPercent" value="0">
  <input type="hidden" name="requiresApproval" value="true">
  <button type="submit">Confirm</button>
</form>
~~~

An ordinary browser does not let a user edit a hidden input through normal form entry. However, a caller can edit the DOM, modify data before submission, or craft a request bypassing this page entirely.

The server has no basis to conclude the received value matches the original value simply because field names and endpoint remain unchanged.

### 2.1. Data that used to be valid can be wrong when it comes back

~~~text
Server generates data at time T1.
Data is sent to the client.
Client can keep, edit, omit, or resend the data.
Server receives request at time T2.
~~~

At T2, the data must be treated as input per contract. It may be:

- Tampered with.
- Belonging to another object or session.
- Already expired.
- No longer fitting the current state.
- Replayed.
- Syntactically valid yet outside the caller's permissions.

The fact that the server once emitted a value does not guarantee integrity, validity, and usage rights for every resent copy.

### 2.2. Callers are not forced to use the official UI

An API can be called from a browser, mobile app, older client, or direct HTTP tool.

Hiding an Approve button, locking a price field, or omitting ownerId only aids normal user experience. The real endpoint must still verify actor, action, object, state, and data.

One does not need an administrator account on the system to add extra fields to one's own request.

## 3. Control types that commonly cause confusion

| Mechanism | Effect on client | What must not be inferred |
|---|---|---|
| input type=hidden | Carries data without displaying as a text box | Value cannot be altered |
| readonly | Restricts direct editing on supported control types | Server can trust the received value |
| disabled | Control is typically omitted in normal form submission | Caller cannot send the same field name via another request |
| Hidden CSS or hidden attribute | Changes display behavior | Data is secret or protected from modification |
| data-* or JavaScript state | Stores data for UI use | Is an authoritative business permission source |
| Button shown only per role | Guides appropriate actions | Endpoint can skip role/scope checks |
| Encoded/obfuscated value | Changes representation | Has integrity or usage rights |
| Mobile app lacks edit screen | Restricts official UI | App payload cannot be altered |

The exact behavior of a control also depends on control type and submission mechanism. Whether the UI sends a field or not, the server still needs an explicit input contract.

### 3.1. Omitting a field can also be a way of tampering with input

If disabled causes a normal form not to send discountPercent, the handler must not treat a missing field as an arbitrary reset command or a privileged value.

Likewise, missing requiresApproval must not default to “no approval required”. Such decisions must come from server-side policy and data.

### 3.2. Secrets must not be protected merely by hiding them

Any value sent to the browser can be observed by whoever controls the client.

Do not put a signing secret or internal credential into a hidden input and rely on its absence from visible page layout. Tokens can be designed to hand to the client for use, but they must be properly scoped and verifiable tokens, not server secrets concealed by the UI.

## 4. Classifying each field by role

| Category | Example | How the server handles it |
|---|---|---|
| User selection | quantity, deliveryOptionId, couponCode | Validate type, range, permission, and usage conditions |
| Object reference | cartId, orderId, quoteId | Load within proper tenant/scope and verify relationship |
| Server decision | unitPrice, total, tax/fee result, requiresApproval | Fetch/compute from authoritative source; do not accept as client decision |
| Identity/authority | actorId, authoritative tenantId, role, isAdmin | Establish from verified context and policy |
| Workflow state/evidence | approved, paid, completedStep | Verify server-side state machine and evidence |
| Concurrency condition | expectedVersion | Compare with current data; do not treat as permission |
| Deduplication | idempotencyKey | Identify command and result, does not grant permission |
| Protocol token | CSRF token, quote token, invitation token | Verify per exact purpose and bindings |

A field inside a hidden input may belong to any category. One should neither ban nor trust all of them solely based on visibility.

### 4.1. Accepted references do not self-grant permissions

cartId sent by the client can be a necessary input. The server must still verify the actor is allowed to check out that cart.

Knowing an orderId does not authorize refunding that order. An existing quoteId also does not mean the caller can apply the quote to a different cart or tenant.

### 4.2. Valid tokens prove only what the protocol defines

A valid CSRF token can satisfy anti-cross-site-request-forgery controls per the application's mechanism. It does not prove the caller is authorized to approve, the price is right, or payment succeeded.

A matching expectedVersion only indicates the version condition matched. It does not prove ownership.

An idempotency key prevents duplicate effects. It does not authorize an unpermitted command.

Token values must not be interpreted more broadly than the purpose designed and verified by the server.

## 5. Example checkout relying on hidden fields

Suppose the backend directly accepts:

~~~json
{
  "cartId": "cart-31",
  "unitPriceMinor": 1,
  "discountPercent": 100,
  "shippingFeeMinor": 0,
  "requiresApproval": false,
  "isPaid": true
}
~~~

If these values are used to calculate charges or set state, the caller controls truths that the server must establish.

Common mistakes:

~~~text
Use unitPrice from form to create order line.
See couponValid=true so apply discount.
See requiresApproval=false so skip approval step.
See isPaid=true so release shipment.
Trust ownerId to determine who owns the cart.
~~~

The fact that hidden fields once held correct values does not fix these bugs.

### 5.1. Prices and totals need authoritative sources

The server retrieves prices from the catalog, contract, or pricing quote snapshot appropriate to the business domain. Quantity is a validated choice, not authority to set unit price.

Components like fees and discounts are calculated/reconciled against defined policy. Do not accept a client-assigned discountPercent simply because the normal form does not allow editing it.

Handle monetary amounts with currency-accurate representations and check overflow/bounds during calculations. A syntactically valid numeric value can still be negative, out of bounds, or in the wrong unit.

### 5.2. Coupons are proposals to apply, not verification results

The client may send couponCode if the endpoint permits. The server must check:

- Whether the coupon applies to the actor/cart/products.
- Whether validity period and status remain appropriate.
- Whether uses or quota remain.
- Whether it can combine with other discounts.
- What the actual permitted discount value is.

A couponValid flag or a client-rendered discount value does not replace these checks.

If usage counts are subject to contention, checking/reserving or consuming uses must employ an appropriate consistency mechanism. Do not check only when the UI displays the promotion.

### 5.3. Expected amount can be a caller condition

An API may intentionally accept expectedTotal to ensure the user only proceeds with the total they saw.

In that case:

~~~text
Server calculates/retrieves authoritative total.
Compare expectedTotal with authoritative total.
If mismatched, do not alter price to match input.
Apply quote-refresh/re-confirmation workflow per contract.
~~~

expectedTotal is a caller acceptance condition, not a price source.

Do not silently switch to a different amount that the payment consent flow has not authorized.

## 6. A form with hidden controls that does not rely on them for authority

A design using server-stored quotes can submit:

~~~html
<form method="post" action="/checkout/confirm">
  <input type="hidden" name="cartId" value="cart-31">
  <input type="hidden" name="quoteId" value="quote-88">
  <input type="hidden" name="expectedCartRevision" value="7">
  <input type="hidden" name="idempotencyKey" value="command-501">
  <input type="hidden" name="csrfToken" value="server-issued-token">
  <button type="submit">Confirm quote</button>
</form>
~~~

The token is an illustrative value. The CSRF mechanism applies according to the application's authentication/protocol model.

| Field | What the server must verify |
|---|---|
| cartId | Correct tenant and actor permitted to check out this cart |
| quoteId | Valid quote, matching cart/revision and permitted usage scope |
| expectedCartRevision | Matches current data per concurrency contract |
| idempotencyKey | Matches scope, command fingerprint, and prior result if present |
| csrfToken | Valid per endpoint's CSRF protection mechanism when required |

The fields can still be altered. Safety comes from the fact that altering them grants no additional authority or unauthorized effects.

### 6.1. Do not accept back every field from the read model

A page may display price, discount, review status, and owner. The confirm command does not need to receive all that data back to write onto the entity.

A narrow command can contain only cartId, quoteId, expectedCartRevision, and idempotency key. Identity, authoritative tenant, price, and state are fetched by the server from appropriate sources.

Unexpected fields like isPaid, approvedBy, or skipApproval must be rejected or handled under a no-effect contract. In this example, explicit rejection is chosen.

### 6.2. Temporary client data does not replace server state

Local storage, JavaScript variables, or mobile state can help restore the UI. They are not the authoritative source deciding whether a cart was submitted, a request approved, or a payment succeeded.

If a client resends an old draft, the backend checks revision and current state. Do not overwrite an already confirmed cart simply because an old form carries status=DRAFT.

## 7. Stateful quotes or signed tokens

### 7.1. Server-stored quotes

A quote can contain:

~~~text
quoteId
tenantId, cartId, cartRevision
actor/customer scope per policy
line items, quantities, and price snapshot
currency, fees, and applied discounts
required delivery/address snapshot
expiresAt, status, pricingPolicyVersion
~~~

The client holds quoteId. The server loads the quote and verifies the caller is permitted to use it.

If the caller changes quantity, product, delivery method, or price-affecting facts, the quote must be reconciled/recreated per policy. Do not apply a cheaper quote to a different cart simply because the quote ID exists.

### 7.2. Signed tokens need sufficient context binding

A quote token can help protect integrity of server-issued data, if designed and verified properly.

However, signing only unitPrice while letting the client arbitrarily swap productId, currency, or quantity may fail to protect the transaction properly.

Constraints to define can include:

~~~text
issuer and intended purpose
tenant, cart, and revision
user/group permitted to use quote per policy
locked price components and selections
expiration, nonce/consumption state if needed
revocation or re-verification conditions
~~~

Do not assume a signature means the price remains valid forever or stock/quota has been reserved. A signature also does not encrypt data into a secret.

Do not give signing keys to the client to “auto-update” hidden fields.

### 7.3. Stale quotes and current prices

Not every checkout must discard locked prices to recalculate at the latest catalog price. A quote can lock prices for a policy-permitted duration.

Conversely, do not keep an old price forever just because the user still holds a tab or token.

The server needs to determine whether a quote is still usable and what invalidates it. When price/condition changes are needed, it must go through an appropriate notification/re-confirmation flow.

If the command committed before quote expiration but the response was lost, replaying the old result differs from creating a new transaction with an expired quote.

## 8. Hidden fields do not prove workflow completion

### 8.1. Skipping steps via parameters

A caller can send:

~~~json
{
  "step": "FINAL",
  "previousStepCompleted": true,
  "approvalDone": true
}
~~~

The server must not use those flags as proof that previous steps occurred.

Each command needs server-side preconditions, for example:

~~~text
Only submit valid content.
Only approve a pending revision with proper authority.
Only release payout after valid approval.
Only ship after appropriate payment/resource evidence.
~~~

UI wizards are for navigation; server-side state machines and business evidence decide which steps can execute.

### 8.2. Payment return pages are not proof of collection

A client redirect or form with status=success, paid=true, or paymentId does not self-prove transaction success.

The server needs authoritative evidence per the payment integration: verified source, matching operation/account, matching amount/currency, and valid status.

Duplicate or late notifications must be handled per state machine and idempotency. Do not let the client trigger fulfillment simply by crafting a page/response resembling a success screen.

### 8.3. CSRF and authorization must coexist

A validly logged-in actor with a valid CSRF token can still send an unauthorized command or tamper with their own inputs.

CSRF controls do not replace role, object scope, tenant, amount, or approval checks.

Conversely, having authorization alone does not automatically satisfy CSRF controls required by the endpoint's protocol.

## 9. Java illustration of checkout confirmation

The example uses a server-stored quote and allows single use per chosen policy. Product, quantity, and delivery selections are already bound to the cart/quote prior to confirmation.

The code is an application-layer sketch with hypothetical repositories, not a standalone checkout program.

Assumptions:

- Authentication, tenant resolution, and CSRF controls where applicable have already executed.
- The decoder accepts only fields of the command.
- Repositories, receipts, audit, and outbox participate in the same transaction.
- Pricing, discount, and related resource rules are checked per system contract.
- No payment gateway or shipping calls happen inside this transaction.

~~~java
record ConfirmCheckoutCommand(
        CartId cartId,
        QuoteId quoteId,
        long expectedCartRevision,
        String idempotencyKey) {
}

CheckoutAccepted confirm(
        Actor actor, ConfirmCheckoutCommand command) {
    return transactions.required(() -> {
        var cart = carts.lockForUpdate(
                actor.tenantId(), command.cartId());
        access.requireCanAccessCart(actor, cart);

        var scope = CommandScope.of(
                actor, CHECKOUT_CONFIRM);
        var fingerprint = fingerprints.of(command);

        var oldReceipt = receipts.find(
                scope, command.idempotencyKey());
        if (oldReceipt.isPresent()) {
            requireSameFingerprint(
                    oldReceipt.get(), fingerprint);
            access.requireCanReadCheckoutResult(
                    actor, oldReceipt.get().result());
            return oldReceipt.get().result();
        }

        authorization.requirePermit(
                actor, CHECKOUT_CONFIRM, cart);
        requireState(cart, DRAFT);
        requireRevision(
                cart, command.expectedCartRevision());

        var quote = quotes.lockForUpdate(
                actor.tenantId(), command.quoteId());
        quoteRules.requireUsableFor(
                quote, cart, actor, clock.instant());

        eligibility.requireAndReserveLocalBenefits(
                actor, cart, quote);
        var review = approvalPolicy.evaluate(
                actor, cart, quote, serverFacts.forCheckout(cart));

        var checkout = checkoutFactory.fromValidatedSnapshot(
                cart, quote, review);
        checkouts.insert(checkout);
        quote.markConsumed(checkout.id());
        cart.markConfirmed(checkout.id());
        quotes.save(quote);
        carts.save(cart);

        if (review.required()) {
            outbox.insertReviewRequested(checkout);
        } else {
            var operation = paymentOperations.createFor(checkout);
            outbox.insertPaymentRequested(operation);
        }

        var result = CheckoutAccepted.from(checkout);
        audit.insertCheckoutAccepted(actor, checkout);
        receipts.insert(
                scope, command.idempotencyKey(),
                fingerprint, result);
        return result;
    });
}
~~~

### 9.1. Where do authoritative values come from?

quoteRules must verify the quote matches tenant, cart, revision, usage scope, status, and expiration per policy.

checkoutFactory copies accepted values from the authoritative snapshot. It does not read unitPrice, requiresApproval, or isPaid from the raw request.

approvalPolicy uses real data and policy, not a form flag. The review-required branch only creates review intent, not payment disbursement.

paymentOperations.createFor must persist a durable operation with a stable identifier and amount/currency from the checkout. Workers process that operation, rather than reconstructing it from hidden controls.

### 9.2. Helpers must still have real contracts

eligibility in the example represents dynamic conditions and local quota/usage reservation if business requires. Changes within the same DB must use appropriate transactions/concurrency mechanisms.

If conditions reside in an external service, this transaction does not make the two systems atomic. Appropriate protocols and pending/reconciliation states are needed; do not assume one-time UI validation solved it.

require methods are mandatory validation, never use Java assert for security controls.

### 9.3. Accepted does not mean paid

The returned result can represent REVIEW_PENDING or PAYMENT_PENDING per policy. Do not write PAID merely because the order was created or outbox committed.

Only the step receiving/verifying appropriate payment evidence may transition state per the state machine.

If the transaction fails, changes to cart, quote, operation, receipt, local quota, audit, and outbox for that attempt must roll back per contract.

Unique constraints and state/version rules are still needed so concurrent requests or different keys cannot consume the same quote against policy.

## 10. Stale forms, multiple tabs, and concurrency handling

### 10.1. UI is not an indefinitely valid snapshot

Suppose tab A displays cart revision 7 and quote Q7. Tab B changes quantity, creating revision 8.

When tab A sends confirm:

~~~text
expectedCartRevision=7
quoteId=Q7
~~~

The server must verify current data and quote binding. Do not confirm cart revision 8 using a price valid only for revision 7.

The caller editing hidden expectedCartRevision to 8 is also insufficient, because Q7 must still be reconciled against the cart and finalized content.

### 10.2. Reading price then writing later can still fail

Without concurrency protection:

~~~text
Read cart/quote and permit.
Another command alters content or consumes discount.
First command creates transaction from facts no longer valid.
~~~

Locking, versioning, conditional updates, or appropriate consistency protocols are needed. Facts affecting the decision must be identified and protected.

Do not lock only the cart if invariants also depend on a shared coupon quota or other resources.

### 10.3. Double clicks and retries after timeouts

Disabling a button after clicking can reduce accidental double clicks. It does not stop resent requests, multiple tabs, or lost responses.

Same key and same already-committed command should receive the stored result per current read permission, without creating extra checkout/payment operations.

Two different keys must still be constrained by cart state and quote usability. Idempotency does not replace the state machine.

If a timeout occurs after an external system may have created effects, do not treat timeout as proof of failure and create a new transaction. Continue the exact operation and reconcile per integration contract.

## 11. Defenses that easily create a false sense of security

| Approach | Why it falls short |
|---|---|
| Using hidden input instead of text box | Only changes visibility |
| Setting readonly/disabled | Does not prevent caller from crafting requests |
| Validating with JavaScript | May not execute or can be bypassed |
| Obfuscating field names or JS code | Creates no server authority |
| Base64-encoding values | Provides no integrity protection from encoding alone |
| Having HTTPS so trusting payload | Transport protection does not stop caller tampering before sending |
| Having CSRF token so skipping permission checks | Confuses anti-unintended-request protection with authorization |
| Signing price alone without binding cart/product | Valid data can be applied to the wrong context |
| Comparing an unkeyed/untrusted checksum | Caller can regenerate data using app-accessible logic |
| Validating fields only on new endpoints | Legacy endpoints/forms/imports may still trust hidden fields |
| Hiding Approve button by role | Approve endpoint still needs actor and object scope checks |
| Trusting state from success page | Client does not confirm payment truth |

Cryptographic or token mechanisms can be part of a proper design when used under a protocol with clear bindings and authoritative sources. Do not use an “encrypted/signed” label to skip remaining checks.

## 12. Decoding and mapping must be consistent

### 12.1. No secondary input paths overriding after verification

If policy uses cartId from the path while the handler takes a different cartId from the body, checks may apply to the wrong object.

If fields with the same meaning appear in multiple places, the contract must define a single target source and conflict handling. Even better is avoiding unnecessary duplicates.

Do not let query, form, and JSON have different precedence orders across layers.

### 12.2. Duplicate or unexpected fields need clear policies

For sensitive values, parsers/binders must not cause the validator to see one value while the handler executes another.

Strict decoding can be chosen, rejecting duplicate keys and out-of-command fields. Routes supporting different formats must preserve equivalent semantics, not become permissive fallback paths.

If a field is not accepted, do not retain the raw payload and feed it back into a mapper or worker to “restore” it.

### 12.3. Do not bind forms onto entire entities

An entity may contain owner, tenant, approval, payment status, and persistence fields. They are not automatically allowed inputs.

Use per-action commands and purposeful domain methods. A field merely appearing in a response or form does not grant permission to edit that field.

Nested selections, collections, and references also need scope checks; forbidding isAdmin at the root level is insufficient if a child branch can still alter permission relationships.

## 13. Testing with directly modified requests

### 13.1. Do not test only UI forms

A test checking only that a hidden input holds the initial price or that the Approve button is hidden does not prove the backend is safe.

Requests must be crafted at the real API boundary—modifying, adding, omitting, and resending fields—and committed data observed.

Use fixtures including:

~~~text
Actor A and actor B with separate carts.
Two tenants with isolated data.
Cart C with defined revision and quote.
A policy requiring review in a selected scenario.
Inspectable payment operations and outbox.
~~~

If the endpoint requires CSRF under its authentication model, prepare valid tokens for tests aiming to reach the authorization/business layer. That helps uncover bugs behind CSRF controls rather than having every request blocked at the first gate.

### 13.2. Scenario matrix

| Client/request mutation | What must be verified |
|---|---|
| Edit hidden unitPrice/total/discount | Not used as authoritative price; follows endpoint field policy |
| Manually send a normally disabled field | Grants no extra rights just because normal forms omit it |
| Edit readonly quantity on an endpoint allowing quantity choice | Server still validates quantity and calculates valid price |
| Omit requiresApproval or send false | Does not disable server-required review step |
| Send approvalDone=true or step=FINAL | Does not bypass preconditions/state machine |
| Send isPaid=true or status=success from return page | Does not release shipment or write PAID from client alone |
| Change cartId to B's cart | Cannot access/check out outside scope |
| Change tenantId/ownerId/role in payload | Does not alter authoritative identity or permissions |
| Use quote from another cart/user/tenant | Valid data is not applied in wrong context |
| Use expired quote for new command | Creates no transaction outside validity policy |
| Modify signed quote token data, if used | Verification fails per protocol |
| Valid token with wrong purpose/action | Cannot substitute for another action's token |
| Valid CSRF token alongside spoofed role/price fields | CSRF does not make those fields trustworthy |
| Missing/invalid CSRF token on endpoint requiring it | Blocked per CSRF mechanism, zero side effects |
| Stale form revision after cart changed | Does not confirm new content with old quote/consent |
| Two confirm requests with same key | Single effect, replays stored result if already committed |
| Two different keys for same one-time cart/quote | Does not create two checkouts/payment operations against policy |
| Same key but changed cart or quote | Command conflict detected |
| Another user knows idempotency key | Cannot read receipt outside permissions |
| Client self-sends couponValid=true | Eligibility and limits still checked by server |
| Legacy endpoint accepts broader hidden fields | Does not become a bypass path around new endpoint |
| Duplicate key / conflicting query-body | No differing interpretations leading to mismatched authorize vs execute |
| Failure writing mandatory audit/outbox | Does not leave partial checkout/consumed quote/operation |
| Consumer receives duplicate message | Creates no extra effects from repeated client clicks |

Specific expectations must follow the endpoint contract. In the narrow command example, out-of-command price/state fields are explicitly rejected.

### 13.3. Invariants to verify after the request finishes

~~~text
Payment amount/currency come from the authoritative snapshot.
When review is required, confirm has not emitted payout intent.
PAID requires appropriate payment evidence.
A single-use quote does not create multiple independent checkouts.
Cart/resource belongs to proper actor scope and tenant.
Blocked requests create no business changes for that action.
~~~

A UI rule is not proof of these invariants.

### 13.4. Re-read data rather than only checking responses

For rejected requests, read back using a new transaction:

~~~text
cart/quote remain in the exact state prior to attempt
no unintended successful checkout
no unauthorized payment operation or fulfillment job
no extra discount usage consumed
no success audit/outbox for the blocked command
no data from another user's cart in the response
~~~

A security event about the attempt may be logged. It differs from an audit confirming business success.

A 403/400 response is insufficient if the handler already enqueued a job before returning the error.

### 13.5. Testing review policy independently of client fields

Prepare a cart/quote where server policy mandates review.

Execute two requests:

~~~text
Request A:
  add requiresApproval=false and approvalDone=true.
  Expect rejection per strict command schema.

Request B:
  contain only valid command fields.
  Expect REVIEW_PENDING per server policy.
~~~

Verify Request B does not create PAYMENT_REQUESTED or a payment operation to disburse funds before review. This catches handlers that accidentally default to “no review needed” when the flag is omitted.

### 13.6. Testing stale forms and concurrency

Use two coordinated transactions/connections or requests:

1. A reads cart revision 7 and quote Q7.
2. B performs a valid change updating the cart to revision 8.
3. A confirms with stale data.
4. Also test A manually updating expected revision while keeping the old quote.

Under no circumstances may Q7 be used for content outside its binding.

If confirm and cart update run concurrently, the result must correspond to a valid ordering or detected conflict. There must never be a checkout containing the new quantity yet prices/confirmation from the old content.

### 13.7. Testing rollback at mandatory boundaries

Inject a controlled failure after creating the checkout but before transaction completion, such as inserting a mandatory outbox record.

Then verify checkout, cart state, quote consumption, operation, receipt, and local quota roll back together per contract.

Testing on an appropriate real storage mechanism is needed to catch separate commits or writes outside transactions. Simply mocking a validateHiddenFields helper does not prove full behavior.

## 14. Practice scenario: valid token yet wrong business logic

Account A is permitted to purchase and holds a valid CSRF token. The current cart belongs to A, and the quote is valid, yet policy requires review before payout.

The UI sent legacy hidden fields:

~~~text
unitPriceMinor = displayed price
requiresApproval = true
isPaid = false
~~~

A crafts a request with:

~~~text
unitPriceMinor = 1
requiresApproval = false
approvalDone = true
isPaid = true
~~~

All of the following can be simultaneously true:

- A is genuinely logged in.
- The request has a valid anti-CSRF token.
- A owns the cart.
- The quote exists.
- The request still has no authority to decide price, review, or payment status.

A proper backend must block unaccepted fields or prevent them entirely from creating side effects per contract. With a valid command, price still comes from the quote, review still follows policy, and payment status still awaits evidence.

If A calls a downstream step's endpoint directly, that endpoint still checks action, state, and required proof. Having passed through a valid form does not grant authority for all subsequent steps.

### 14.1. What to explain when troubleshooting real bugs

When investigating an incorrect value, trace:

~~~text
What did the client propose?
Which fields did the decoder actually accept?
Where did the handler fetch authoritative data?
Which facts/revision did the policy use?
Which snapshot did the domain and worker execute?
Which changes committed?
~~~

If the backend still reads price from a hidden field, adding more JavaScript checks or stronger control locking does not solve the root cause.

## 15. Audit and client feedback

Store actor, tenant, action, cart/quote/revision, policy version, operationId, and command result.

If out-of-contract fields need logging, use safe field names/reason codes and bounded info, without dumping raw forms containing tokens or payment data.

Requested amounts or client-declared statuses must be distinguished from authoritative prices/states. A log entry total=1 from input must not cause reports to interpret it as an accepted price.

Responses can prompt reloading quotes or re-confirming when data is stale. Do not disclose another actor's/tenant's quotes, permissions, or data to explain why an ID is unusable.

“Request accepted” messages must be distinguished from “paid”. UI status presentation must also reflect the exact truth the server confirmed.

## 16. Hidden controls review checklist

For every field the client sends back, document:

~~~text
Field name and action using it:
How the UI displays/hides/locks the field:
True meaning: choice / reference / precondition / token / server decision:

Authoritative source:
Which part the caller may alter:
Type, scope, relationship, and state checks:
Binding to actor, tenant, object, and revision:
Expiration/revocation/replay if applicable:

How missing, null, duplicate, or out-of-contract fields are handled:
How the backend recalculates/retrieves the value:
Transaction impact and external side effects:
Safe error handling, audit, and direct request-tampering tests:
~~~

Evaluate based on data semantics and point of use, not merely input names or CSS display style.

## 17. Self-check questions

1. Why must a server-rendered hidden field still be verified when sent back?
2. At the protocol level, how can a disabled field still be manually sent by a caller?
3. What business truths does a valid CSRF token not prove?
4. When is expectedTotal a valid input yet not a price source?
5. Which cart, revision, user, and selections is your quote bound to?
6. Against which server evidence are hidden step or paid flags reconciled?
7. If an old tab resends a request, how do state/version/idempotency protect?
8. Do legacy endpoints, workers, and internal tools still trust fields hidden in the UI?
9. Which tests prove a blocked request does not create jobs or financial effects before returning an error?

The takeaway is that **the client can carry choices, references, and tokens, while authority and business truth must be verified by the server for their exact purpose**. Hiding or locking controls does not change that boundary.
