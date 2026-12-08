# Renewal authorization: controlling subscription renewal authority

## 1. Renewal requires an explicit basis of authorization

In the **Subscription Rules** chapter, renewal authorization is determining whether a subscription renewal is permitted to proceed, who requested it, for which period, and under what commercial terms. This decision must be made before side effects occur, such as collecting payment or granting additional service time.

An active subscription alone does not prove the system is allowed to charge for the next period. Likewise, having a saved card, a payment token, or a scheduled worker running on time is insufficient to conclude a renewal is authorized.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, focusing on protecting business rules against step skipping, price tampering, improper privilege use, and duplicate requests. The conditions below are an illustrative product model, not mandatory rules for every subscription service.

After this lesson, you should be able to distinguish and coordinate four decision layers:

1. **Operational authority:** is the calling user or process permitted to act on this exact subscription?
2. **Commercial basis:** has an authorized party agreed to renew under specific plan, price, term, and scope rules?
3. **Payment method authority:** is that payment method permitted for the right payer and purpose?
4. **Current execution conditions:** is this renewal still valid considering cancellations, policy changes, retries, and already processed period states?

A successful payment is evidence of a collection outcome. It does not replace all the checks above and does not automatically reopen a subscription whose renewal authority has ended.

## 2. Running scenario and model scope

Suppose an organization-based subscription management service has the following data:

| Attribute | Illustrative value |
| --- | --- |
| Tenant | Organization A |
| Subscription | `sub_801`, Pro plan |
| Current period | Start of 2026-12-01 to start of 2027-01-01 |
| Period boundary timezone | `Asia/Ho_Chi_Minh` |
| Period to renew | Start of 2027-01-01 to start of 2027-02-01 |
| New period price | 300,000 VND, assuming no extra fees or taxes |
| Payer | Organization A's billing account |
| Auto-renewal basis | An active consent record referencing a specific terms version |

The system resolves period boundaries into deterministic timestamps, such as storing UTC timestamps while retaining the timezone rules used. Never arbitrarily add 30 days instead of a calendar month when the contract uses calendar months.

This lesson's model assumes:

- Auto-renewal applies only to eligible subscriptions with valid consent.
- Each period has a stable identifier; multiple retries for the same period do not grant multiple periods of access.
- Paid renewals require a verified payment outcome before granting the new period. If the product offers a grace period, temporary usage rights must be modeled separately.
- Canceling before an execution attempt claims processing rights blocks that period. Once execution has begun and payment outcome is uncertain, the system must return an in-progress status and handle cancellation per published policy; never promise that an in-flight charge was definitely prevented.

For example, a user consenting to auto-renew Pro at 300,000 VND does not allow a worker to automatically switch to an Enterprise plan at 2,000,000 VND. A price adjustment may occur automatically only if within the consented scope and defined product rules; otherwise, proper confirmation is required before charging.

## 3. Concepts commonly conflated

| Concept | What it proves | What it does not prove |
| --- | --- | --- |
| Successful login | Authenticated identity | Authority to renew the specified subscription |
| Organization admin role | Holds a set of permissions within the organization | Always allowed to use any payment method or bypass commercial terms |
| `ACTIVE` | Subscription is currently active | Permitted to automatically charge for the next period |
| `autoRenew = true` | Configuration desires auto-renewal | Valid consent still exists for current period, price, and payer |
| Payment token | Technical reference to a payment method | Authorized to use the token for any object or purpose |
| Worker with service token | Process is allowed to invoke authorized functions | Allowed to manufacture consent on behalf of an authorized party |
| Successful payment | A verified successful collection occurred | Right amount, right period, and right service grant if not yet reconciled |

In an organizational system, consent may belong to the organization's authority and remain valid after the employee who configured it leaves, if that is the chosen policy. Conversely, an employee's manual action permissions must be evaluated against their current standing. Never use an expired personal session as the basis for running recurring tasks, nor assume an employee's departure automatically cancels all organizational commitments.

## 4. Data model enabling accurate object checks

A minimal model can separate the following objects:

| Object | Key data | Purpose |
| --- | --- | --- |
| `Subscription` | Tenant, consuming entity, plan, period boundaries, status, version | Identifies the renewal target and current state |
| `RenewalConsent` | Consenting user or org, scope, terms, version, effective and revocation times | Stores the basis authorizing renewal |
| `BillingAccount` | Tenant, payer, delegation authority | Identifies the entity bearing charges |
| `PaymentMethodReference` | Owner, provider token, status, and usage scope | Prevents misuse of payment methods |
| `RenewalCycle` | Subscription, period start, period end, amount due, consent version, status | Represents a single period to process |
| `PaymentAttempt` | Cycle, external command ID, amount, currency, status | Tracks a single payment execution |
| `EntitlementGrant` | Source cycle, permission scope, validity window | Prevents granting usage rights multiple times |

Links between objects must be verified, not merely whether each record exists:

```text
subscription.tenant_id = renewal_cycle.tenant_id
renewal_cycle.subscription_id = subscription.id
consent.subscription_id = subscription.id
billing_account is an authorized payer for subscription
payment_method is permitted for use by billing_account
payment_attempt.cycle_id = renewal_cycle.id
entitlement_grant.source_cycle_id = renewal_cycle.id
```

Third-party billing or delegation between entities may exist. In such cases, represent it via an explicit delegation relationship; never discard all ownership checks just because a product supports paying on another's behalf.

Consent records must store the consented terms or reference an immutable version. A boolean flag cannot explain what price, plan, period, or automatic adjustment range the user agreed to.

## 5. Invariants of renewal authorization

For a cycle `K` belonging to subscription `S`, the decision permitting charge initiation can be expressed as concurrent conditions:

```text
Correct tenant and valid ownership or delegation relationship
AND S is eligible for renewal at execution time
AND K is a valid cycle per S's schedule and policy
AND K has not been completed or validly canceled
AND consent basis remains active and covers K's terms
AND price, currency, plan, and term come from authoritative server sources
AND payer and payment method are authorized for use
AND no other potentially succeeding charge attempt exists for the same K
```

The following invariants must hold across all transactions and retries:

1. Never create a new cycle simply because the client changed the idempotency key.
2. A cycle must not automatically convert into a longer term or more expensive plan outside authorized bounds.
3. Valid cancellation or consent revocation must block starting new charges within the blocked scope.
4. Never create an additional charge attempt while the previous attempt's outcome remains uncertain.
5. Each granted cycle has at most one corresponding business-effect record per the chosen model.
6. Successful charges are reconciled against the exact payee, cycle, amount, and currency before application.
7. Replayed responses, duplicate callbacks, or worker reruns never extend usage time again.

The local database can prevent the system from creating multiple internal commands or applying effects twice. Guaranteeing no duplicate charges at the provider also requires the provider's idempotency, status lookup, and reconciliation mechanisms; a local unique constraint alone cannot control all external effects.

## 6. Manual, automated, and operator permissions

### 6.1. Manual renewal

For user-submitted commands, the server must verify the user has permission on the exact subscription in the current tenant. Never treat `tenantId`, `ownerId`, or a self-declared role in the request body as authoritative.

Choosing "pay for this period" also does not imply "enable auto-renewal for future periods." The two intents have different scopes and must have distinct state and confirmation content.

If users can switch payment methods during renewal, verify the new method belongs to a valid payer or has proper delegation. Knowing a token does not mean having permission to use it.

### 6.2. Automated tasks

Workers may only execute existing authority per policy; workers never fabricate consent. A job scheduled yesterday must re-read current state before initiating a charge today.

For example, when queued, `autoRenew = true`, but afterward the user disabled auto-renewal. Stale payloads in a queue must never overwrite newer choices or bypass version checks.

Service accounts should have narrow functional and tenant scopes. Being allowed to read multiple subscriptions for scheduling does not mean bypassing payer or pricing rules for individual subscriptions.

### 6.3. Operators and exceptions

Customer support permissions do not inherently allow marking invoices as paid or renewing for free. If the product allows granting extra days, waiving fees, or special handling, dedicated operation types, limits, reasons, and approval evidence are required.

Never add a `force=true` flag to the standard renewal API to skip all checks. An authorized exception must still record which condition was overridden and who approved it; tenant checks, object checks, and duplicate-execution protection must remain intact.

## 7. Prices and terms must stay within authorized scope

The server should build a conditions snapshot for the cycle, such as:

```text
subscription_id
cycle_start, cycle_end
plan_id, plan_version
pricing_version
amount_minor, currency
billing_account_id
payment_method_reference_id
consent_id, consent_version
policy_version
```

This snapshot helps prove what terms a decision was based on. It does not mean values remain valid indefinitely: before claiming execution rights, verify whether the snapshot still aligns with active conditions or needs recalculation or reconfirmation.

Examples:

- Consented price was 300,000 VND, new price became 450,000 VND outside consented bounds: never charge the new price automatically.
- Client sends `amountMinor = 1` for a 300,000 VND cycle: never use the client's price.
- Coupon was valid only for the first period: never keep applying it because an old renewal payload contained the coupon code.
- 10 seats currently exist, but contract locked 25 seats for the new period: reconcile both quantity and consented scope, not just unit price.
- User switches plans mid-cycle: a rule must define which plan applies at the renewal boundary; never let random job ordering decide the price.

Monetary amounts use integers in the system's supported currency unit or exact decimals with explicit rounding rules. Check value bounds and arithmetic overflow; never use floating-point numbers to compare paid amounts against amounts due.

Cycle boundaries are calculated by the server per the agreed calendar. On late callbacks, never shift the cycle to "one month from callback receipt" if the original intent was a fixed calendar period.

## 8. State machine and races with cancellation

Subscription state can be separated from single-renewal execution state. `ACTIVE`, `CANCEL_AT_PERIOD_END`, and `EXPIRED` describe the subscription lifecycle; `PLANNED`, `PAYMENT_PENDING`, and `APPLIED` describe a cycle's progress.

Illustrative state machine for a cycle:

```mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> AWAITING_REAUTH: Missing suitable consent
    AWAITING_REAUTH --> PLANNED: Valid new consent obtained
    PLANNED --> AUTHORIZED: Content and permissions verified
    PLANNED --> CANCELLED: Canceled before execution
    AUTHORIZED --> CANCELLED: Canceled before claiming execution
    AUTHORIZED --> EXECUTION_CLAIMED: Re-checked and processing claimed
    EXECUTION_CLAIMED --> PAYMENT_PENDING: Sent, awaiting result
    EXECUTION_CLAIMED --> OUTCOME_UNKNOWN: Send outcome uncertain
    PAYMENT_PENDING --> OUTCOME_UNKNOWN: Final outcome not yet determined
    PAYMENT_PENDING --> PAID: Verification succeeded
    OUTCOME_UNKNOWN --> PAID: Reconciliation confirmed success
    OUTCOME_UNKNOWN --> FAILED: Final failure confirmed
    PAYMENT_PENDING --> FAILED: Final failure confirmed
    PAID --> APPLIED: Usage rights granted exactly once
    CANCELLED --> [*]
    FAILED --> [*]
    APPLIED --> [*]
```

`AUTHORIZED` only records that checks passed at a point in time; transitioning to `EXECUTION_CLAIMED` still requires re-checking mutable preconditions. A manual renewal can follow the same state machine, with the authorization basis being an explicit confirmation from an authorized person rather than auto-renewal consent.

This diagram simplifies to one charge per cycle. If the product allows retrying after a final failure, model separate `PaymentAttempt` records under the same cycle, with explicit rules for creating new attempts. Never convert an uncertain error into a final failure just to create an additional charge command.

### 8.1. Arbitration point between cancellation and starting execution

A policy can use the execution-claim transaction as the arbitration point:

- If cancellation commits before the cycle reaches `EXECUTION_CLAIMED`, do not create a charge intent for that cycle.
- If execution claim commits first, the system reports the cycle as in progress; the cancellation response must clearly state its effective scope for the current cycle and future cycles.

Both flows must lock or version-check the same coordination data. Simply checking `autoRenew` in a worker and calling the network afterward does not create a consistent boundary.

Claiming execution does not mean money has been collected. It marks that the system has started an execution where immediate cancellation may require external coordination. If the product promises charges can still be stopped past this point, an additional cancellation or verification mechanism with the provider must be built before making that promise.

### 8.2. Disabling auto-renewal must not lose track of a charge

If a user disables auto-renewal while a payment outcome is uncertain, the system must block new charges per the defined effective scope while continuing to reconcile the in-flight attempt. Never delete the cycle, ignore callbacks, or flip it to `CANCELLED` when it is unknown whether funds were collected.

In the illustrative policy, canceling after execution has already been claimed may apply starting the next cycle, so success for the in-progress cycle still applies if finalized terms hold. If policy requires canceling the current cycle and refunding when capture already occurred, that is a separate workflow with its own state and evidence—not rewriting payment history to failed.

## 9. Cycle identity, idempotency, and payment retries

### 9.1. Renewal cycles must have stable identifiers

Clients can resend the same request with the same key or a new key; schedulers can also scan the same subscription multiple times. Therefore, beyond HTTP idempotency, a unique constraint for a business cycle is required.

For example, for contracts without parallel cycles:

```text
UNIQUE(tenant_id, subscription_id, period_start)
```

`period_start` is calculated by the server per the subscription schedule. `period_end` and cycle terms are stored and verified; changing the term must go through proper business logic rather than creating an overlapping new cycle with the same period start to evade constraints.

Do not include `consent_version`, `worker_run_id`, or idempotency keys in the fields making a cycle unique. If every consent update or job run created a new cycle for the same period, abusers could bypass deduplication.

For contracts with multiple independent components, define the corresponding business key, such as adding a contract-component identifier. The key principle is that the identifier reflects the real obligation, not a mutable value sent on retry.

### 9.2. Client command idempotency

Idempotency keys can be stored within the scope:

```text
(tenant_id, principal_or_client_id, operation, idempotency_key)
```

The server binds it to the fingerprint of meaningful content and the created cycle or command identifier:

- Same key and same content: return the same resource or result, creating no new intent.
- Same key but changed subscription, cycle, or payment method: return conflict per contract.
- Different key but same cycle: business uniqueness constraint still resolves to the same cycle, creating no second billing period.

Storing the key and creating the resulting resource must be consistent. When returning a stored result, still authenticate and verify current authorization; a key never grants access to view another organization's billing info.

### 9.3. Provider idempotency

Each `PaymentAttempt` has a stable command identifier persisted before sending externally. On timeout or worker retry, reuse that exact attempt's identifier per the provider's contract.

```text
Cycle K
  └── Attempt A1: fixed merchant_reference
        ├── Initial send
        ├── Resend same intent if provider guarantees idempotency
        └── Lookup or reconcile using same identifier
```

Never create A2 merely because A1's response was not received. While A1 can still succeed, A2 can produce a second charge for the same cycle.

If the provider confirms A1 failed terminally and can never succeed later, the product may allow A2. Before A2, re-verify permissions, consent validity, cancellations, retry limits, and current cycle amount. Never silently switch methods, amounts, or terms outside authorized bounds.

A temporary decline is not always proof of final failure; statuses and error codes must be interpreted per the integration contract. If an external key's deduplication window has expired, do not assume resending is safe; query or reconcile before causing further side effects.

### 9.4. Granting usage rights exactly once

A typical constraint is:

```text
UNIQUE(source_cycle_id) on the cycle entitlement grant record
```

If a cycle produces multiple sub-entitlements, use a unique parent cycle-application record or constraints per entitlement type as appropriate. Never set a unique constraint that prevents a valid cycle from having multiple sub-entitlements, nor let every callback mint a whole new set of entitlements.

Never use the following pattern on each success callback:

```text
subscription.current_period_end += 1 month
```

Duplicate callbacks will add yet another month. Instead, apply the finalized `cycle_start` and `cycle_end` alongside a unique application marker in the same transaction. In this lesson's contiguous-cycle model, also check that the new period start matches the existing period boundary. If gaps or overlaps occur, handle per explicit policy rather than silently fixing by taking the greater date.

## 10. Execution-claim transaction and outbox

The following operations must sit inside the same consistent local decision:

1. Read and protect the subscription and target cycle.
2. Verify caller or process authorization for the exact object.
3. Verify eligibility window, cancellation status, terms version, and consent basis.
4. Verify payer, payment method, and existing attempts.
5. Transition the cycle to execution-claimed, create the attempt, and write an outbox entry containing the charge intent.

The eligible run time comes from the server clock and stored schedule, never from `clientNow` or an `isDue` flag in the request. A scheduler running early must not bypass period-closing rules; if the product collects before the period start date, that window must be modeled explicitly.

The Java pseudocode below illustrates separating local decisions from network calls. It assumes coordination data and policies are persisted or version-checked within the same consistency boundary. This is not production-ready code.

```java
@Transactional
public RenewalReceipt claimRenewal(
        Actor actor, UUID subscriptionId, Instant cycleStart) {

    var sub = subscriptions.findForUpdate(
        actor.tenantId(), subscriptionId
    ).orElseThrow(NotFound::new);

    access.requireCanInitiateRenewal(actor, sub);

    // Period start must match server schedule; clients cannot pick arbitrary cycles.
    schedule.requireKnownCycleStart(sub, cycleStart);
    var cycle = cycles.findOrCreateForUpdate(sub, cycleStart);
    // UNIQUE(tenantId, subscriptionId, periodStart).

    if (cycle.hasClaimedPendingPaidOrAppliedExecution()) {
        return RenewalReceipt.forExisting(cycle);
    }

    require(!cycle.isCancelled(), "CYCLE_CANCELLED");
    policy.requireEligibleNow(sub, cycle, clock.instant());

    var consent = consents.findEffectiveForUpdate(sub.id())
        .orElseThrow(ReauthorizationRequired::new);
    var terms = pricing.resolveAuthoritativeTerms(sub, cycle);

    // Never silently alter amount or plan outside consented terms.
    consent.requireCovers(terms, cycle);
    cycle.requireTermsConsistentOrRequireReauthorization(terms);

    var payer = billing.requireAuthorizedPayerForUpdate(sub);
    var method = payments.requireUsableMethodForUpdate(payer, consent);
    consent.requirePaymentScope(payer, method);

    require(!attempts.hasUnresolvedOrSuccessfulAttempt(cycle.id()),
            "EXISTING_PAYMENT_ATTEMPT");

    var attempt = attempts.create(
        cycle.id(), terms.amountMinor(), terms.currency(),
        payer.id(), method.id(), consent.id(), consent.version()
    ); // Generate stable merchantReference and persist before network call.

    cycle.claimExecution(attempt.id(), consent.version(), terms);
    outbox.appendChargeRequested(attempt.id());

    return RenewalReceipt.pending(cycle, attempt);
}
```

Assumptions required in a real system:

- `ForUpdate` methods genuinely lock the protected state, rather than merely carrying the name.
- Cancellation, terms-editing, and execution-claim flows use the same locking protocol or version comparison. Locking one row does not automatically protect independent changes in another service.
- `findOrCreateForUpdate` handles unique conflicts when two workers concurrently create the cycle; it is not an unprotected "SELECT then INSERT."
- Eligibility checks restrict source states. This example does not use renewal to revive an `EXPIRED` subscription or alter a trial lacking charge consent; those cases require dedicated workflows.
- When acting on multiple objects, all related flows follow a consistent lock order. Deadlocks or version conflicts retry the whole operation with fresh data.
- No charge calls occur inside this database transaction. The outbox dispatches only after commit.
- Outbox consumers reprocess the same attempt rather than creating a new attempt per message delivery.
- Retrying a confirmed-failed attempt uses a separate re-checked workflow; never bypass it by changing the cycle.

If the transaction rolls back, no committed charge intent exists for workers to execute. If it commits and the process crashes before sending, the outbox remains for recovery. If sending succeeds and the process crashes before saving the result, the system uses the attempt identifier to query or recover the result rather than assuming no charge occurred.

## 11. Verifying payment and applying the cycle

### 11.1. Callbacks are external data

Never let a client call an endpoint with `paymentStatus = SUCCESS` to unlock a new period. Callbacks or integration events must be verified per the provider's mechanism; when needed, cross-check via server-to-server queries.

After authenticating the sender, still reconcile business semantics:

| Fields to reconcile | Risk if skipped |
| --- | --- |
| Merchant or payee identifier | Accepting a transaction belonging to another receiving account |
| Transaction and attempt identifier | Applying one payment to multiple cycles |
| Amount and currency | Using a low-value or wrong-currency transaction to unlock a pricier plan |
| Payer and finalized references | Crediting another entity's outcome to the current subscription |
| Status eligible for application | Confusing pending or merely authorized payment with required settlement |
| Cycle and terms revision | Applying an old payment to a new period or plan |

Only reconcile attributes that the provider actually guarantees in responses or that can be verified. If a needed link cannot be verified, design an additional reference or reconciliation step; never blindly trust a field attached by the calling party.

### 11.2. Result-application transaction

For a valid successful charge, the local transaction can:

1. Lock or version-check the subscription, cycle, and attempt in the agreed order.
2. Record the external transaction identifier with a unique constraint scoped to the provider and merchant.
3. Transition the attempt and cycle to success if the transition is valid.
4. Create the unique application marker or `EntitlementGrant` for the cycle.
5. Update period boundaries per the finalized schedule and write an outbox event for notification.

If the application marker already exists, return the prior outcome. Never perform date addition again.

If billing and entitlement management live in separate services, one transaction cannot span both. The entitlement service must deduplicate by cycle or business event identifier, while the payment side needs durable state to keep delivering until processed. Never mark applied merely because a message was published without processing proof.

### 11.3. Late or out-of-order events

An old `PENDING` event must not regress a verified `PAID` result. An uncertain failure event must not overwrite an evidenced success. If two conflicting terminal results arrive or a transaction mismatches, persist the data and reconcile rather than picking whichever arrived most recently.

Once an authorized execution's charge has succeeded, revoking consent for future charges is no reason to ignore that payment. Settle the existing obligation via the appropriate cancellation, service grant, or refund policy. Verifying a past outcome does not authorize creating a new charge command.

If charged twice externally despite intending once, record the anomaly and handle compensation in a controlled manner. Never grant extra months to hide the incident, and never delete evidence of the second charge.

## 12. API contracts preventing client self-granting

A manual renewal API can accept intent and the displayed terms version:

```http
POST /subscriptions/sub_801/renewal-requests
Authorization: Bearer <access-token>
Idempotency-Key: <client-generated-key>
Content-Type: application/json

{
  "quoteId": "quote_412",
  "expectedSubscriptionVersion": 18,
  "paymentMethodReferenceId": "pm_207"
}
```

The server checks that the quote is valid, belongs to the right subscription and an authorized caller, and reconciles price, cycle, payer, and payment method. `quoteId` is not confirmation proof unless the caller performed an explicit acceptance action per the product contract; this endpoint must clearly mean requesting execution of the displayed terms.

The following fields must never be trusted as authoritative from the client:

```text
isAuthorized, paymentStatus, approvedBy, tenantId,
renewedUntil, consentVersionToTrust, totalPaid, forceRenewal
```

If clients send them, the API enforces a strict writable-fields contract and never binds them directly to entities. In particular, `renewedUntil` must be computed server-side from the valid cycle; never accept an arbitrary date and save it as new usage rights.

A pending response might look like:

```json
{
  "renewalCycleId": "cycle_901",
  "status": "PAYMENT_PENDING",
  "periodStart": "2026-12-31T17:00:00Z",
  "periodEnd": "2027-01-31T17:00:00Z",
  "amountMinor": "300000",
  "currency": "VND"
}
```

These two UTC timestamps correspond to the start of 2027-01-01 and 2027-02-01 in the example's timezone. The response only states the system is processing; clients must not treat it as proof that renewal succeeded. Entitlement status must come from an authoritative server source.

Updating auto-renewal and canceling require endpoints with distinct semantics. Re-enabling auto-renewal requires an authorized action and valid consent basis; never let a stale late-arriving renewal request re-enable a disabled flag.

## 13. Testing logic abuse scenarios

After every test, inspect the cycle, attempt, consent status, dispatched charge commands, application markers, and entitlement timestamps. Checking HTTP status codes alone misses cases where an API returned an error yet external side effects still occurred.

| Scenario | How to trigger | Outcome to prove |
| --- | --- | --- |
| Wrong tenant | Swap `subscriptionId` to another organization | Neither leaks data nor creates unauthorized renewal intent |
| Wrong payer | Pick another entity's method without delegation | No charge command dispatched |
| Saved card only | Attempt auto-renewal without valid consent | Blocked or requires fresh confirmation |
| Bypass confirmation | Send `isAuthorized=true` or call internal endpoint directly | Cannot substitute for consent basis |
| Out-of-scope price | Price increases from 300,000 to 450,000 outside allowed terms | Does not auto-charge the new price |
| Tamper quote or cycle | Use another subscription's quote, expired quote, or client-invented dates | Does not create off-schedule cycles or use wrong terms |
| Auto-renewal turned off | Run stale job after disable command commits | Job does not initiate a new charge blocked by cancellation |
| Two workers on same cycle | Concurrently claim the same subscription and period start | One cycle and one valid execution claim for the period |
| Change idempotency key | Submit multiple keys for the same cycle | Does not create multiple cycles or concurrent live charge attempts |
| Timeout after send | Provider received request but response lost | No new attempt created while prior outcome is uncertain |
| Duplicate callback | Replay identical success evidence multiple times | One application marker; period end does not increment repeatedly |
| Mismatched callback amount | Success with different amount or currency | Does not grant rights as if paid correctly |
| Out-of-order callback | Success followed by stale pending notice | Does not regress finalized state |
| Cancel racing with claim | Synchronize two transactions at decision point | Outcome follows arbitration point and reflects accurate cancel effect |
| Lost operational authority | Revoke user permissions then replay manual command | No new action executed using old session or quote |
| Failure granting rights | Payment succeeds but apply transaction rolls back | Preserves payment evidence; can be re-applied exactly once |
| Early renewal run | Scheduler runs before allowed window | Does not skip time checks simply because it is a system job |
| Unintended re-enable | Stale request arrives after auto-renewal disabled | Does not re-establish consent or re-enable configuration |

### 13.1. Concurrency tests need real contention points

Two sequential requests do not prove race protection. Use two independent transactions or connections with a synchronization barrier so both threads contend on the initial state.

With two workers renewing the same cycle, assert:

```text
Cycles with same business key = 1
Potentially succeeding attempts for cycle <= 1
Independent charge intents = 1
Entitlement applications <= 1
Period boundary after apply = finalized cycle_end
```

The outbox may redeliver the same message, so network transmission count is not necessarily one. Prove that retries reuse the same identifier and create no new economic effect, rather than simply counting how many times a send function was called.

For cancel vs. claim, test both commit orders. If cancel wins, no charge intent exists for the blocked period. If claim wins, the cancel response must reflect that the current cycle is processing and show effective timing for future cycles, while creating no new charges past revocation effect.

### 13.2. Sequence-based testing

The following sequences uncover bugs hard to spot by testing endpoints in isolation:

```text
Consent → schedule → disable auto-renewal → worker runs
Fetch quote → change price → confirm old quote
Claim → send payment → timeout → worker restarts
Payment succeeds → duplicate callback → stale late callback
Revoke consent → replay old enable request
Final failure → switch method → retry in same cycle
Cancel racing with claim → late success callback arrives
```

Sequence generation can be automated and invariants verified after every committed step: no unauthorized renewal, no multiple obligations for the same cycle, no new charge attempt while outcome is uncertain, and no applying the same cycle more than once.

## 14. Audit, reconciliation, and abuse detection

Audit trails must explain why a renewal was authorized, not merely log "job succeeded." Key data includes:

- Tenant, subscription, cycle, and renewed period window.
- Initiating user or process; authoritative consenting identity and delegation scope.
- Consent ID, terms version, price, plan, policy, and finalized conditions.
- Payer and method reference; never log payment secrets or access tokens.
- Execution claim timestamp, cancellation request time, and confirmed cancellation effect.
- Attempt ID, external reconciliation identifier, verification result, and entitlement application marker.

Evidence of successful changes must be persisted durably within the appropriate boundary. If denied decisions must be logged, use an appropriate security event mechanism; an audit row inside a rolled-back transaction ceases to exist.

Reconciliation must detect at least: charged without granting entitlements, granted entitlements without valid payment or free-tier basis, multiple charges for the same cycle, mismatched amounts, and cycles stuck with uncertain outcomes too long. Resolve discrepancies via an authorized workflow while preserving original evidence.

Abuse signals may include repeated requests rotating keys for the same cycle, repeatedly selecting unauthorized payment methods, continuously probing renewals outside windows, or operators applying overrides across many organizations. Alerts support detection; authorization checks and invariants must still block directly inside the execution path.

## 15. Design self-review

1. Besides `ACTIVE` and `autoRenew=true`, what data proves renewal authorization?
2. Does the consent cover the exact current plan, amount, cycle, payer, and payment method?
3. Can a stale job bypass a new cancellation command, and where is the arbitration point between the two flows?
4. If a client rotates keys or a scheduler reruns, what preserves the single cycle identity?
5. If the provider times out, what prevents creating a new charge while the old one might still succeed?
6. What is reconciled on callbacks before granting entitlements, and where are duplicate callbacks blocked?
7. Does the system apply finalized cycle boundaries, or add time on every notification received?
8. When consent is revoked, how does the system treat blocking new charges differently from handling past outcomes?

Safe renewal authorization binds a renewal cycle to the exact principal, consent basis, and execution preconditions. Operational permissions, billing, and usage rights require verifiable links alongside deduplication and recovery mechanisms so behavior remains correct across cancellations, retries, late callbacks, and concurrent workers.
