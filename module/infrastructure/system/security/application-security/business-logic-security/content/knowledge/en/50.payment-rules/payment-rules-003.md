# Payment method authorization: controlling permission to use a payment instrument

In the **Payment Rules** chapter, a saved payment method does not mean every user is allowed to use it, nor does it mean every charge has been consented to by the method owner. If an API simply accepts `paymentMethodId` and calls the payment provider, a user can swap the ID to use another account's method, increase the amount beyond the consented scope, or send concurrent requests to exceed limits.

This lesson focuses on protecting business logic: invariants, object-level authorization, consent scope, state machines, transactions, idempotency, and abuse testing. Examples use a hypothetical payment protocol independent of any specific provider API.

## 1. Objectives and context

After this lesson, you will be able to:

- Distinguish permission to use a payment method from user authentication and provider-side authorization holds.
- Bind the actor, method, receiving party, order, amount, and currency into a single business decision.
- Design a clearly scoped grant or mandate for saved, shared, or recurring methods.
- Prevent concurrent requests from creating multiple holds or reusing the same payment limit.
- Handle additional verification steps, callbacks, retries, and unknown outcomes without opening paths to bypass approval.

Suppose An linked a payment method in a store belonging to tenant T. An wants to use that method to pay for order O with a total of 500,000 VND. Binh has a valid account in the same store, but that does not automatically give Binh permission to use An's method. If this is a shared corporate method, Binh's permission must come from an explicitly defined authorization mechanism.

An order has an owner, a payment method has authorized users, and the payer bearing the cost may be a different principal. The product must define relationships among the parties; do not assume the order owner always owns the method or that the payer always has permission to view the entire order.

## 2. Distinguish layers often lumped together as authorization

| Control layer | Question to answer | What it is NOT enough to prove |
| --- | --- | --- |
| Actor authentication | Who is sending the request? | Being logged in does not prove permission to use every method |
| Object-level authorization | Is this person allowed to use this specific method for this specific order? | Permission to view an order does not guarantee permission to use someone else's method |
| Payment consent or mandate | Did the principal agree to the purpose, scope, and terms of use? | Linking a method does not mean consenting to every future charge |
| Additional verification | Has the verification required by policy or provider completed? | Redirecting back to the app does not prove that step succeeded |
| Provider authorization | Did the provider approve holding or reserving limit for a specific amount? | Does not mean funds are captured or the transaction cannot be adjusted later |
| Capture | Has the authorized amount been collected per the payment protocol? | Does not automatically grant permission to refund to a different destination |

In this lesson, **permission to use a method** is an application decision, whereas **provider authorization** is a separate outcome of the payment protocol. A user may have sufficient usage permission yet be declined by the provider; conversely, a provider may receive a technically valid command when the application permitted the wrong person to use it.

Some methods do not separate holding funds from collecting funds. In those cases, adjust the state machine to the actual protocol while preserving controls over who may use it, for what obligation, and duplicate execution prevention.

## 3. Payment method threat model

An attacker may already be logged in, have a valid order, and learn a method ID from logs, URLs, or data-exposure bugs. A background job or an overly privileged support account can also create unauthorized charges.

| Abuse method | Logic flaw | Consequence |
| --- | --- | --- |
| Replacing `paymentMethodId` with An's ID | Only checking that the method exists | Using someone else's method |
| Submitting a provider token directly | Treating the token as proof of usage rights | Bypassing application mappings and policies |
| Using a method from another tenant or merchant account | Not checking payment scope | Collecting on the wrong payee or crossing data boundaries |
| Tampering with `amount` or `currency` in request | Trusting client-computed values | Collecting the wrong value, altering limit semantics |
| Swapping method after confirmation | Not binding verification step to payment intent | Using verification from one object for another |
| Reusing consent for another order | Consent is only a `true` flag | Expanding collection purpose out of scope |
| Calling off-session API despite single-session consent | Mixing method storage with future charging permission | Charge without business basis |
| Two requests both seeing sufficient remaining limit | Checking outside a transaction | Exceeding shared budget or creating multiple holds |
| Timing out and retrying with a new operation | Treating no response as definite failure | Two authorizations or two charges |
| Faking `success=true` on the return page | Trusting browser data as evidence | Marking order funded without a valid outcome |
| Valid callback matched to the wrong order | Only verifying message origin | Recording funds to the wrong order or tenant |
| Revoking permission while an old worker still runs | Checking permission only at queue time | Dispatching a payment command from an invalidated decision |

Hiding method IDs, rate limiting, and requiring login can reduce exploitability, but cannot replace authorization relationships and business preconditions.

## 4. Define invariants before building APIs

### 4.1. User and object invariants

1. The actor must have permission to initiate payment for the specific order or payment intent being processed.
2. The actor must have permission to use the specific method via direct ownership or an accepted grant. Sharing a tenant does not create this permission.
3. The method must be active and mapped to the right customer and merchant account at the provider per the integration model.
4. Every use must have consent or authorization valid for the current purpose; if additional verification is needed, it must not be treated as complete before trusted evidence arrives.
5. Admin or support roles do not implicitly grant permission to charge a customer's method. Exceptions require dedicated permission, justification, and audit trails.

### 4.2. Payment content invariants

1. Amount, currency, and receiving party are determined from server-side data and active policy.
2. The payment intent is bound to a version of order terms; material changes must be re-evaluated before dispatching commands.
3. Consent evidence is bound to the exact method, purpose, receiving party, and defined limits. Do not switch to another method while retaining the previous confirmation conclusion.
4. Total reserved and collected value must not exceed the order's permitted amount under the sample policy.
5. Grant or shared-account limits include in-flight operations, not only succeeded ones.

### 4.3. Lifecycle and side-effect invariants

1. A payment operation keeps a stable identifier across retries, workers, and reconciliation.
2. An unknown outcome must not be treated as a definite decline to automatically open another payment attempt.
3. Callbacks may update only mapped objects with appropriate states and values.
4. Browser redirects do not directly transition state to `AUTHORIZED`, `CAPTURED`, or `PAID`.
5. Writing local decisions, reserving limits, and recording dispatch intents must be consistent; do not assume database transactions cover the external provider.
6. All exceptions, revocations, and final outcomes are traceable without logging payment secrets.

These invariants must be enforced in a shared business layer. If only controllers check ownership, background jobs or support tools can still take other paths to bypass them.

## 5. A saved method is not an unlimited grant

### 5.1. Tokenization solves a different problem

A provider token represents a method within a specific technical scope. The token does not itself express that the current actor is permitted to use the method for the requested order, amount, and purpose.

Applications should use internal IDs, load mappings server-side, and verify relationships before using provider references. Never accept an arbitrary `providerPaymentMethodRef` from the client and execute commands using the system's merchant account.

Method-linking flows must also be protected. The method must be attached to the right verified account or customer based on authoritative integration results. Do not just save `owner_id` from the request, or allow a user to claim a token belonging to another customer.

### 5.2. What scope should a grant or mandate represent?

In this lesson, a **grant** is an application record describing usage permission. A mandate managed by a payment system can be one piece of supporting evidence; the two concepts are not necessarily the same object.

| Attribute | Meaning |
| --- | --- |
| Grantor | Who has authority to consent to the method being used? |
| Grantee | A specific person, group, organization, or service |
| Method | Internal ID and corresponding provider link |
| Payee scope | Allowed tenant, merchant, or payee group |
| Purpose | A defined order, contract, or charge category |
| Usage mode | Customer present in session, recurring, or off-session task per policy |
| Limits | Per-use amount, currency, count, or periodic budget |
| Validity | Start time, expiration, revocation status |
| Version | Epoch or version to detect permission changes |
| Evidence | Reference to presented terms, confirmation time, and accepted proof |

Do not represent everything with `canCharge = true`. Permission to pay order O does not permit order P; permission for in-session use does not become recurring charging permission; permission to view a method label does not become permission to dispatch payment commands.

An account check or small-value test authorization, if supported by the protocol, also does not substitute for consent to a charge of a different value.

### 5.3. Corporate or shared methods

For example, a company grants Binh permission to use a shared method up to 1,000,000 VND per period. Binh has spent 600,000 VND and has an operation holding 300,000 VND. A new request for 200,000 VND must be blocked if policy counts held amounts:

```text
600.000 used + 300.000 reserved + 200.000 new request
    > 1.000.000 limit
```

Two requests must not both read 100,000 VND remaining and each claim 100,000 VND. Grant budgets must be locked or conditionally updated, with clear rules on when limits are reserved, consumed, and released.

## 6. Bind payment intent to server-side terms

A payment intent should freeze the attributes significant to the decision:

```text
payment_intent_id
  tenant_id
  order_id
  order_terms_version
  payer_subject_id
  merchant_account_id
  amount_minor
  currency
  payment_method_id
  usage_grant_id
  grant_epoch
  usage_mode
  policy_version
```

`amount_minor` is an integer in the smallest unit agreed upon by the system and integration. Store the currency code alongside it and do not compare two amounts in different currencies as if they had the same meaning. If the product involves currency conversion, a separate exchange-rate decision and timestamp must be bound to the intent; do not inject ad-hoc conversion mid-flow.

The server computes the amount from accepted order terms: items, discounts, fees, and already-recorded tenders. The amount displayed in the browser can be sent as an expected value to detect changes, but is never the authoritative source deciding the charge.

If the total or material terms change after user confirmation, the system must create a new intent or require re-confirmation per policy. Do not silently update `amount_minor` on a pending intent and reuse old verification results.

Provider authorization results must be reconciled against the stored intent: transaction reference, merchant account, amount, currency, and state. A succeeded charge on another order must never serve as evidence for the current order.

## 7. State machine: do not collapse everything to success or failed

Illustrative state machine for an authorization request separated from capture:

```mermaid
stateDiagram-v2
    [*] --> READY: Authorized and local limit reserved
    READY --> AUTHORIZING: Persisted intent to dispatch stable operation
    READY --> CANCELLED: Not yet dispatched and safely canceled
    AUTHORIZING --> REQUIRES_ACTION: Additional verification required
    REQUIRES_ACTION --> AUTHORIZING: Continue per verified result
    AUTHORIZING --> AUTHORIZED: Valid outcome from provider
    AUTHORIZING --> DECLINED: Definite decline
    AUTHORIZING --> UNKNOWN: Outcome unknown
    UNKNOWN --> REQUIRES_ACTION: Reconciliation shows verification needed
    UNKNOWN --> AUTHORIZED: Reconciliation confirms success
    UNKNOWN --> DECLINED: Reconciliation confirms not approved
    AUTHORIZED --> RELEASE_PENDING: Release authorization requested
    RELEASE_PENDING --> RELEASED: Valid release confirmed
    AUTHORIZED --> EXPIRED: Remaining portion confirmed expired
    CANCELLED --> [*]
    DECLINED --> [*]
    RELEASED --> [*]
    EXPIRED --> [*]
```

This diagram does not depict every provider's full lifecycle. `READY` is a local decision, not an external hold on funds. `AUTHORIZED` is also not capture. Capture should have its own operation and state linked to the authorization that permits it.

`UNKNOWN` can arise when the network drops after the provider processed the request. Waiting too long for additional verification also requires a reconciliation or cancellation workflow; do not rely solely on UI timeouts to release all limits.

Once an operation finishes, a new attempt requires a fresh basis from the current state and a new identifier per policy. Do not mutate a `DECLINED` record back to `READY` and erase the prior attempt's history.

## 8. Data model supporting business controls

```text
payment_methods
  id, tenant_id
  owner_subject_id
  provider_id, provider_customer_ref
  provider_method_ref, merchant_scope
  state, verification_state, version

payment_usage_grants
  id, tenant_id, payment_method_id
  granted_by, grantee_subject_id
  purpose_scope, merchant_scope, usage_mode
  currency, per_use_limit_minor
  budget_limit_minor, budget_reserved_minor, budget_consumed_minor
  valid_from, expires_at, state, grant_epoch
  evidence_reference

payment_intents
  id, tenant_id, order_id, order_terms_version
  merchant_account_id, payer_subject_id
  amount_minor, currency, payment_method_id, usage_grant_id
  grant_epoch, usage_mode, state, version

payment_operations
  id, tenant_id, payment_intent_id
  operation_type
  provider_id, provider_account_id
  provider_operation_ref, provider_idempotency_key
  amount_minor, currency, state
  evidence_reference, version

payment_budget_reservations
  id, tenant_id, order_id, payment_operation_id
  amount_minor, currency, state

command_idempotency
  tenant_id, actor_id, command_type, idempotency_key
  request_fingerprint, result_reference

outbox_events
  event_id, aggregate_id, event_type, payload, published_at

provider_inbox
  provider_id, provider_account_id, external_event_id
  received_at, processing_result
```

This is an illustrative model. Add keys, same-tenant constraints, and uniqueness constraints suited to the system. Provider references must come from server-managed mappings, never arbitrarily modified via user profile update APIs.

Separate method state from grant state. An active method can have a revoked grant; an unexpired grant still does not allow using a disabled method.

Payment evidence and access to sensitive data must be protected separately. Storing a method as a token does not make logging every response payload safe.

## 9. Reserve limits to prevent multiple requests from winning

### 9.1. Order limits and grant limits are two layers

In the sample policy, the order is permitted to collect a total `D` under the accepted terms version. Let:

- `C` be the total confirmed captures for the initial collection obligation.
- `B` be the value currently reserved internally for operations that have not finished collecting: pending authorization, unknown outcome, authorization still capturable, or in-flight capture.

Illustrative invariants:

```text
0 <= C
0 <= B
C + B <= D
```

A value portion is counted once in `B` even as it moves from pending authorization to succeeded authorization to in-flight capture. When capture is confirmed, the corresponding portion moves from `B` to `C`; do not stack an in-flight capture on top of the authorization already reserved for it.

For example, a 500,000 VND order has a 500,000 VND operation in `UNKNOWN`: `B` remains 500,000 VND. Another request cannot create a new 500,000 VND authorization just because `C` is not yet seen as succeeded.

When a grant has its own budget, the grant budget must also be reserved in the same consistent decision or an explicit coordination protocol. Locking the order balance without locking the shared budget still lets multiple orders collectively exceed a corporate method's limit.

### 9.2. Do not reopen collection permission due to refunds

`C` in the model above is the captured value of the initial collection obligation, not captured minus refunded. If 500,000 VND was collected and 100,000 VND was refunded, the application does not automatically treat the order as permitted to collect 100,000 VND again.

Additional charges after adjustments, exchanges, or new obligations require a defined business basis and appropriate consent. Refunds, disputes, and adjustments have their own ledgers; never reset the limit of an old payment intent.

### 9.3. Captures must also reserve the authorization's own limit

For an authorization with value `A`, let `C_a` be already captured, `P_a` be in-flight captures, and `V_a` be the portion confirmed unusable due to release or expiration. Protect:

```text
C_a + P_a + V_a <= A
```

Also verify the authorization still allows operations under its current state and policy. Two capture requests must not both consume the same remaining portion. If a capture has an unknown outcome, do not simultaneously release or reallocate that portion as unused.

These formulas express a sample policy for fixed-value charges. Products with incremental authorizations, multiple currencies, tips, or special collection protocols need dedicated models rather than dropping constraints arbitrarily.

## 10. Local transactions and provider commands

### 10.1. Mistake: checking outside and calling immediately

```java
// Business-logic-unsafe example.
void pay(String orderId, String paymentMethodId, long clientAmount) {
    requireLoggedIn();
    PaymentMethod method = methods.find(paymentMethodId);
    provider.authorize(method.providerRef(), clientAmount);
    orders.markPaid(orderId);
}
```

This snippet lacks permissions on the method and order, an authoritative amount source, consent basis, merchant binding, concurrency limits, idempotency, and handling of unknown states. It also conflates authorization with paid.

### 10.2. Persist local decision before dispatching command

The Java snippet below is illustrative pseudocode. Checks, transactions, and repositories must be implemented according to the system's infrastructure.

```java
AuthorizationReceipt requestAuthorization(
        Principal principal, AuthorizePaymentCommand command) {
    Actor actor = authenticatedActor(principal);
    NormalizedCommand cmd = normalizeAndValidate(command);

    return transaction.run(() -> {
        Replay replay = idempotency.claimOrReplay(
            actor.tenantId(), actor.id(), "AUTHORIZE_PAYMENT_METHOD",
            cmd.idempotencyKey(), fingerprintOfNormalizedCommand(cmd)
        );
        if (replay.isCompleted()) {
            return replay.minimalReceipt();
        }

        // All conflicting commands follow an agreed lock acquisition order.
        Order order = orders.lock(actor.tenantId(), cmd.orderId());
        PaymentMethod method = methods.lock(
            actor.tenantId(), cmd.paymentMethodId()
        );
        UsageGrant grant = grants.lockApplicable(
            actor.tenantId(), method.id(), cmd.grantId(), actor
        );

        requireCanInitiatePayment(actor, order);
        requireCanUseMethod(actor, method, grant);
        requireMethodActiveAndCorrectlyBound(method);
        requireGrantEffectiveNow(grant, databaseDecisionTime());
        requireOrderTermsMatch(order, cmd.expectedOrderTermsVersion());

        PaymentTerms terms = derivePaymentTermsOnServer(order);
        requireGrantCovers(grant, terms, cmd.usageMode());
        requireMerchantScope(method, grant, terms.merchantAccount());
        requireOrderBudgetAvailable(order, terms.amount());
        requireGrantBudgetAvailable(grant, terms.amount());

        PaymentIntent intent = intents.createImmutableTerms(
            order, method, grant, terms, cmd.usageMode()
        );
        PaymentOperation operation = operations.createReadyAuthorization(intent);
        budgets.reserveForOrderAndGrant(operation, order, grant);
        audit.append(authorizationRequested(actor, intent, operation));
        outbox.append(authorizeAtProvider(operation.id()));

        AuthorizationReceipt receipt = receiptOf(operation);
        idempotency.complete(receipt);
        return receipt;
    });
}
```

The pseudocode assumes data requiring limit reservation resides in the same transaction boundary. If permissions, budgets, or orders live in separate services, an appropriate coordination protocol is required; never treat independent service calls as an atomic transaction.

Returning `READY` means the request was accepted and limits were reserved, not that external authorization succeeded. APIs must reflect that distinction so the UI and fulfillment systems do not misinterpret it.

### 10.3. Worker processing committed intents

A worker can execute the following steps:

1. Load the operation and stored intent; verify it has not finished or already been handled by another execution.
2. Inside a transaction, re-check sensitive conditions before dispatching: method, grant, order version, order holds, and relevant limits.
3. If never dispatched and conditions are no longer valid, cancel safely and return limits per policy. If it may have already been dispatched, transition to reconciliation rather than assuming no effect occurred.
4. Persist the preparing-to-send state with a stable provider idempotency identifier, then commit.
5. Call the provider using the stored mapping, merchant account, amount, and currency.
6. In a subsequent transaction, record the evidenced outcome; keep limits reserved if unknown, or convert and release exact portions upon a definite outcome.

If the process stops after step 4 or after the partner processed it but before step 6, retries must use the same operation identifier or query the outcome. Never create a new operation just because the worker forgot whether it received a response.

The outbox preserves the dispatch intent alongside the local transaction. It does not make the external call rollbackable and does not by itself guarantee the provider executes only once.

## 11. Idempotency must keep both command and intent consistent

An illustrative key scope is:

```text
(tenant_id, actor_id, command_type, idempotency_key)
```

The normalized command fingerprint includes order, expected terms version, method, grant, and usage mode. Server-decided values from the first execution—such as amount, currency, and merchant—are durably stored in the corresponding intent.

Distinguish the request fingerprint from the resolved intent contents. When replaying a request that already completed acceptance, do not recompute current pricing and silently mutate the old command. Return a minimal receipt for the exact command; a request with new conditions or content must go through a new decision.

| Case | Expected behavior |
| --- | --- |
| Same key, same actor, same accepted command | Return the same operation or receipt |
| Same key, different method or grant | Reject due to mismatched content |
| Two requests with same key arrive concurrently | Single local decision via unique constraint or equivalent reservation |
| New key used while old operation is still `UNKNOWN` | Order limit and state block creating duplicate holds |
| Worker resends same operation | Use same provider key per supported protocol |
| Different actor uses same key string | Does not receive the original actor's private outcome |
| Key record expires past retention | Durable limits and states still prevent unauthorized processing |

Application-side keys and provider keys are two separate layers. Provider keys should be derived from the operation identifier and controlled integration scope, rather than forwarding a raw client-supplied string across all merchant accounts.

Retention periods, scope, and provider retry behavior must follow the actual contract. When deduplication cannot be relied upon, reconcile or handle exceptions; never claim every payment API shares the same mechanism.

## 12. Additional verification and callbacks must not become shortcuts

### 12.1. Bind verification steps to the exact intent

If the provider requires an additional action, the application must link that flow to the exact payment intent, operation, session or authorized principal, and expiration. After the user returns, the server checks the outcome over a trusted channel.

Never use the following values as evidence of success:

```text
?success=true
localStorage.paymentConfirmed = true
requestBody.challengeCompleted = true
a valid return URL without a provider result
```

A verification outcome for intent A must not be attached to intent B. Changes to method, currency, payee, or amount terms must be checked against the exact scope supported by the evidence.

If authentication is cookie-based, endpoints creating or continuing state-changing commands also need request-forgery protection per application design. That control complements authorization and consent scope rather than replacing them.

### 12.2. Verifying callback origin is not enough

A callback reception flow must:

1. Verify message origin and integrity per the integration contract.
2. Identify the right provider account and tenant from trusted mappings.
3. Map the provider operation to an existing internal operation.
4. Cross-check operation type, amount, currency, and state.
5. Persist inbox and business updates consistently within a transaction.
6. Trigger side effects such as enabling fulfillment only after a policy-recognized state is reached.

The inbox unique key can use `(provider_id, provider_account_id, external_event_id)`. It prevents duplicate event IDs, but does not prevent two different event IDs from describing the same authorization. The state machine and operation identifier continue to protect reserving or converting limits exactly once.

Do not compare states by numeric order and accept any larger number. Callbacks can arrive late, and the states of authorization, capture, and release belong to related but distinct objects.

## 13. Revocation, removing methods, and in-flight tasks

Revoking a grant, removing a method from the UI, and releasing an authorization at the provider are distinct actions.

A sample policy might stipulate:

- Revocation blocks all new commands relying on that grant.
- Operations not yet released externally must check the current grant version before transitioning to sending.
- Operations that may have been dispatched must be reconciled; if no longer permitted to proceed, request release or compensating handling per policy.
- Capture is a separate decision: not automatically permitted just because an authorization existed, nor is obligation history erased just because the user hid the method.

`grant_epoch` helps detect tasks created from stale permissions, but only helps if checked at usage points. Clearing caches after revocation can still leave a window where stale decisions are used; sensitive operations need an authoritative permission source or consistency guarantees meeting requirements.

Identify the serialization point between revocation and dispatch. For example, the transaction marking an operation as sending after locking the grant is the local point of dispatch. A revocation arriving after that point cannot guarantee the provider has not processed it, even if the network call has not returned. Never promise that a local revocation immediately reverses all external effects.

Removing a method should not delete links needed for audits, reconciliation, or handling existing transactions. New usage can be blocked and displayed details restricted while retaining required references per the system's retention policy.

## 14. Read permissions and charge permissions must be separated

Someone permitted to pay an order is not necessarily permitted to view the method owner's payment history. Someone permitted to view a masked method label is not necessarily permitted to use it.

| Task | Separate permission decision needed |
| --- | --- |
| View method label | Only the data permitted for display |
| Use method in-session | Grant, purpose, limits, and current conditions |
| Recurring or off-session charge | Mandate scope and corresponding schedule or basis |
| Remove method | Principal with management authority, not merely anyone who ever used it |
| Capture | Permission on the specific operation and authorization |
| Refund | Permission, limits, and allowed refund destination |
| View internal evidence | Appropriate support or investigation scope |

Do not return provider tokens, verification secrets, full method details, or entire sensitive payloads just because the actor can view the order. If the protocol requires passing a temporary capability to the client, restrict its purpose, lifetime, and principal per the integration mechanism.

API errors should also limit enumeration. For unauthorized callers, avoid publicly distinguishing in too much detail between a nonexistent method and someone else's method. Internal reason codes can still be logged for operations.

## 15. Audits and reconciliation able to reconstruct decisions

A request-acceptance event might record:

```json
{
  "eventType": "PAYMENT_METHOD_AUTHORIZATION_REQUESTED",
  "eventId": "event-example",
  "tenantId": "tenant-T",
  "orderId": "order-O",
  "paymentIntentId": "intent-example",
  "paymentOperationId": "operation-example",
  "actorId": "user-An",
  "paymentMethodId": "method-internal-example",
  "usageGrantId": "grant-example",
  "grantEpoch": 4,
  "amountMinor": 500000,
  "currency": "VND",
  "merchantAccountId": "merchant-internal-example",
  "usageMode": "CUSTOMER_PRESENT",
  "policyVersion": "payment-policy-v2",
  "correlationId": "correlation-example"
}
```

Include decision timestamp, evidence references, and order terms version. Never put method tokens, cookies, verification secrets, or integration credentials into audits. Outcome events must record the evidence source and distinguish external event time from system reception time.

Reconciliation must look for `UNKNOWN` operations, provider-approved charges not yet recorded locally, limits mismatched with states, unmapped callbacks, and authorizations needing release after revocation.

Do not fix discrepancies by setting aged operations to `DECLINED` to free up limits. Evidence is required to know whether funds were held, collected, or released. If undetermined, keep an investigable state and route exceptions per policy.

## 16. Testing abuse scenarios

Tests must inspect durable state, limits, and actual dispatched commands—not just HTTP status codes. For race conditions, use controlled synchronization so transactions meet at the decision point.

| Group | Scenario | What to prove |
| --- | --- | --- |
| Valid flow | An uses valid method and grant for order O | Intent binds exact terms; one operation, one limit reservation |
| Wrong principal | Binh swaps ID to An's personal method | No provider command sent, no method details leaked |
| Shared | Binh holds valid grant on corporate method | Usable strictly within scope, without pretending to own the method |
| Different tenant | Method or grant belongs to another tenant | No access or use out of scope |
| Wrong merchant | Method reference bound to another merchant account | Blocked before sending command |
| Fake linking | Submit another customer's token to claim as own method | Does not create improper ownership or usage rights |
| Amount tampering | Client lowers, raises, or sends negative amount | Authoritative value unchanged; invalid input rejected |
| Currency switch | Use limit in a different currency | No raw number comparison or silent conversion |
| Terms changed | Price or fee changes after confirmation step | Old intent not used with out-of-scope new amount |
| Method swap | Verify method A then swap to B | Evidence cannot be cross-applied |
| Wrong purpose | Grant for order O used on order P | Rejected despite same actor and method |
| Wrong mode | In-session grant used for recurring job | No command dispatched out of scope |
| Expired grant | Request waits on lock until past expiration | Decision uses defined timestamp after acquiring lock |
| Revocation | Old worker processes after grant epoch changes | Unsent operation blocked; in-flight operation reconciled |
| Two orders sharing budget | Sum of two requests exceeds remaining budget | Cannot jointly reserve beyond grant limit |
| Two methods for one order | Two requests both pay full order | Order limit prevents holding full amount twice |
| Post-processing timeout | Provider approved, response lost | Keeps unknown state and same identifier; no arbitrary new authorization |
| Idempotency | Resend same key and content | Same receipt, no extra limit reserved or dispatch intent added |
| Changed content, same key | Change grant, method, or order version | Rejected due to fingerprint mismatch |
| Duplicate callback | Same event ID arrives twice | One business change |
| Different-ID callback | Two event IDs report the same operation succeeded | Does not reserve or convert limits twice |
| Mis-mapped callback | Real event but wrong currency, merchant, or amount | Does not record success for mismatched intent |
| Fake redirect | Call return URL directly with `success=true` | Does not mark authorized or paid |
| Concurrent captures | Two requests consume same remaining portion | Never exceeds authorization limit, including in-flight captures |
| Refund | Collect then partially refund | Does not reopen collection permission on old intent |
| Transaction failure | Failure after creating intent but before writing outbox | Intent, limits, and acceptance result roll back together |
| Method removal | Remove while an operation has an unknown outcome | Blocks new usage while still reconciling old transaction |
| Sensitive data | Actor only permitted to view order or receipt | Does not receive tokens or out-of-scope data |

Invariants can be verified after each command sequence: non-negative limits, within defined bounds, each operation acts at most once, and every succeeded outcome maps with evidence to the exact target object. Simulate both definite declines and unknown timeouts; do not collapse all network errors into the same failure branch.

## 17. Practice exercise

Given the endpoint:

```http
POST /orders/{orderId}/pay
Content-Type: application/json

{
  "paymentMethodId": "method-A",
  "amount": 500000,
  "currency": "VND",
  "consent": true
}
```

The service only checks login, calls the provider, and sets `paid = true` if no exception occurs. Analyze:

1. Which relationships among actor, order, method, provider customer, and merchant must be checked?
2. What details does `consent: true` lack to prove consent scope?
3. Which amount is trusted, and how can changes in order terms be detected?
4. How many external operations can two concurrent requests or one timeout produce?
5. When must the system transition to `REQUIRES_ACTION` or `UNKNOWN` instead of `paid`?
6. At what point is grant revocation between queueing and dispatch handled?

A remediation plan must specify object-level authorization, scoped grants, intents bound to immutable terms, consistent limit reservation, operation identifiers, idempotency, callback handling, and reconciliation. Then prove, using a scenario where two methods simultaneously try to pay the full order, that the system does not emit two requests exceeding the limit.

## 18. Key takeaways

- Knowing a method ID or token does not equal permission to use it; saving a method is not consent to every charge.
- Usage permission must bind the actor, method, purpose, receiving party, amount, currency, and current conditions.
- Application authorization, provider authorization, and capture are distinct decisions.
- Transactions protect local decisions and limits; external operations need stable identifiers, deduplication, and reconciliation.
- Unknown outcomes continue occupying appropriate limits until resolved on a valid basis; retries must not automatically open new charges.
- Callbacks, redirects, and background tasks must all pass through the state machine and invariants instead of becoming shortcuts bypassing approval.
