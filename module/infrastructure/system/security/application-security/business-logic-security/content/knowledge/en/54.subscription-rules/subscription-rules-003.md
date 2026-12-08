# Plan transition: safely switching subscription plans per business rules

## 1. Plan transition is a business workflow

In the **Subscription Rules** chapter, a plan transition is the process of moving a subscription from its current plan configuration to a target plan configuration. This process can change price, billing cycle, member count, usage limits, feature access, and effective timing.

An API that merely executes `subscription.plan = request.plan` typically skips the conditions determining whether the change is valid: who is allowed to change it, which plans may be purchased, whether payment has been confirmed, whether existing resources fit the target plan, and whether a replayed request grants extra benefits.

Running example:

| Attribute | Starter | Pro |
| --- | --- | --- |
| Maximum members | 10 | 50 |
| Advanced report export feature | No | Yes |
| Illustrative cycle price | 100,000 minor currency units | 300,000 minor currency units |
| Billing cycle | Same cycle type in this example | Same cycle type in this example |

Reference policy in this lesson:

- Only `ACTIVE` subscriptions may switch plans through this flow.
- Upgrades with an amount due take effect only after confirming the appropriate payment.
- Downgrades are scheduled for period end and must pass eligibility checks at that time.
- Each subscription may have at most one unfinished transition.
- Effective entitlement changes and transition status are committed in the same local transaction.
- Switching plans does not automatically reset usage, trials, or already claimed promotions.

This is an example policy for learning business logic security. Other products may choose different effective timings or proration rules, but must model them as explicit rules.

## 2. Distinguishing concepts often mistakenly merged

### 2.1. Plan, price, subscription, and entitlements

**Plan version** is an immutable version of a plan configuration. It defines features and limits. If sales policy changes for new customers, create a new version instead of silently modifying the contents referenced by prior transactions.

**Price version** defines the price, currency, cycle, billable quantity, and corresponding commercial terms. Two customers with the same plan name do not necessarily share the same price version.

**Subscription** is a principal's subscription relationship within a tenant, including the active plan, billing status, current period, and business state version.

**Transition** is a change request with its own identifier, status, and history. It may be awaiting payment or awaiting its effective time while the subscription still runs on the old plan.

**Entitlements** are the actual permissions the system allows at processing time: features, quotas, member counts, and related resource rights.

Never use a display name like "Pro" as a price identifier or proof of access. Never infer permissions from the plan a user just selected in the UI.

### 2.2. Accepted does not mean applied

A `202 Accepted` response may only confirm that the transition has been recorded. It does not prove payment succeeded or that entitlements have changed.

~~~text
User selects Pro
    → Server validates and creates transition
    → Wait for payment
    → Confirm authoritative payment
    → Apply Pro entitlements
~~~

For an end-of-period downgrade:

~~~text
User selects Starter
    → Server validates and schedules transition
    → Subscription keeps using Pro for remainder of current period
    → At effective time, re-check preconditions
    → Apply Starter and coordinate billing-cycle update
~~~

Clients must clearly see `currentPlan`, `pendingPlan`, `transitionStatus`, and `effectiveAt`. A single `plan` field serving as "selected," "paid," and "active" easily creates authorization bugs.

## 3. Business invariants of plan transitions

### 3.1. One active state at a time

For each subscription:

~~~text
At any decision point:
  Exactly one plan version is currently in effect.
  At most one transition is unfinished.
  Access rights are derived from the effective state and current policy.
~~~

If entitlements are stored in another table or cache, a version linking mechanism is required to avoid reading the new plan with old entitlements or vice versa.

Two concurrent upgrades must not both calculate from an old state and each overwrite the other's result. A pending downgrade request must also not be silently replaced by another request if the product has no cancellation or rescheduling rule.

### 3.2. Transitioning from the right source to the right target

A transition needs to bind:

- Specific tenant and subscription.
- Source state version, source plan, and source period.
- Target plan along with the accepted price version.
- Application mode: immediate or at period boundary.
- Requester, required permissions, or approvals.
- Valid quote and business identifier.
- Related payment or financial adjustment, if any.

Application preconditions can be expressed as:

~~~text
transition.tenant = subscription.tenant
transition.subscription = subscription.id
transition.source_revision = subscription.effective_revision
transition.source_plan_version = subscription.current_plan_version

target_plan is permitted for tenant and principal
subscription is in a permitted state
application timing and payment conditions are valid
~~~

In this lesson, `effective_revision` increments when changes affect business decisions such as the effective plan, subscription status, period, or billable quantity. Merely recording a pending transition does not change the plan and thus does not increment this revision; the subscription row is still locked to protect the operation.

Every write path modifying relevant facts must increment the revision or participate in an equivalent check mechanism. A counter bypassed by a renewal job or admin endpoint no longer protects quotes and transitions.

### 3.3. Higher entitlements require valid grounds

If policy requires upfront payment:

~~~text
New effective entitlements
  ⇒ Valid transition exists
  ∧ Payment confirmation matches transition
  ∧ Transition is applied exactly once
~~~

A "payment successful" notification from the browser is not authoritative confirmation. Redirect URL parameters, an "I paid" button, or a `paymentStatus` field from the client are all insufficient.

Conversely, a payment confirmed by the provider whose entitlements have not yet been applied must not be abandoned. The system must have appropriate state and recovery or compensation workflows.

### 3.4. Do not multiply benefits with plan-switch count

Switching plans does not create a new user or a new promotional period. Additional invariants may include:

~~~text
A trial right is granted only per eligible program identity.
A transition produces at most one entitlement-grant effect.
Usage consumed in the period does not drop just by changing plan labels.
One payment does not back multiple independent transitions.
~~~

If the Pro plan has a 1,000-unit quota and the customer already used 400 units in the period, switching between plans must not reset `used` to 0 by default. Remaining allowance must be defined per the same period or via explicitly sourced top-up transactions.

## 4. Trust boundaries and object-level authorization

### 4.1. Client sends intent, server determines conditions

A quote request payload might contain only:

~~~json
{
  "targetPlanVersionId": "plan-pro-v3",
  "applyMode": "IMMEDIATE"
}
~~~

A quote acceptance payload might be:

~~~http
POST /subscriptions/{subscriptionId}/transitions
Idempotency-Key: <client-generated-key>
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "quoteId": "quote-123",
  "expectedRevision": 7
}
~~~

The server must read authoritative facts instead of accepting them as truth from the request:

~~~json
{
  "tenantId": "other-tenant",
  "currentPlan": "Starter",
  "newPrice": 1,
  "alreadyPaid": true,
  "skipApproval": true,
  "newSeatLimit": 9999,
  "newPeriodEnd": "2099-01-01T00:00:00Z"
}
~~~

Never bind arbitrary payloads onto the subscription entity. DTOs should only allow fields expressing intent; price, entitlements, status, and period boundaries must be determined server-side.

`expectedRevision` sent by the client is an optimistic condition to compare against current data, not permission to overwrite the database revision.

### 4.2. Authorization must bind to a specific subscription

The `BILLING_ADMIN` role may be a necessary condition, but you must also check:

- The actor is operating within the authenticated tenant.
- The subscription belongs to that tenant.
- The actor is authorized to manage billing for that subscription or related account.
- The target plan is sold to the corresponding customer segment and business region.
- If approval is required, the actor and approval decision satisfy policy.

Example object lookup query:

~~~sql
SELECT *
FROM subscription
WHERE tenant_id = :verified_tenant_id
  AND subscription_id = :subscription_id;
~~~

Never query by ID alone and assume unpredictable UUIDs stop unauthorized operations. APIs for creating quotes, accepting quotes, viewing transitions, canceling schedules, and reading idempotency results all require object-level authorization checks.

If permissions can be revoked while a command is pending, define the decision point and synchronization point. Checking a role in a controller and then waiting several seconds does not prove the actor still has permission when the change is accepted.

### 4.3. The target plan is also a protected object

Not every valid plan ID is purchasable by users. There may be experimental plans, employee plans, legacy plans restricted to existing contract holders, or plans requiring separate agreements.

The server must check transition eligibility **from source to target**. A plan list displayed on the UI does not replace checks at the write endpoint.

Permission to purchase a plan, permission to override pricing, and permission to grant promotions are distinct permissions. Being allowed to manage a subscription does not mean being allowed to alter plan prices.

## 5. Quotes must bind to state and time

### 5.1. Contents of a verifiable quote

A quote used to accept a plan change should persist at least:

| Data group | Examples |
| --- | --- |
| Principal | Tenant, subscription, billing entity |
| Source | Effective revision, source plan, source period, current billable quantity |
| Target | Plan version, price version, target quantity |
| Timing | Calculation time, effective time, acceptance deadline |
| Financials | Currency unit, debits, credits, amount due |
| Policy | Proration policy version, promotion rules, and approval requirements |
| Replay control | Quote ID, acceptance status, linked transition |

If a quote is signed for the client to carry, the signature only protects content integrity. The server must still verify tenant, authorization, source state, expiration, and whether the quote has already been used.

### 5.2. Server-side proration calculation

With a simple example, same currency and cycle, ignoring other financial components:

~~~text
Starter price: 100,000
Pro price:     300,000
Remaining time ratio: 12/30

Illustrative difference:
  (300,000 - 100,000) × 12/30 = 80,000
~~~

Never implement proration by trusting an amount sent by the client. Real products must define how remaining period fraction is measured, the customer's active price, quantities, promotions, credits, and rounding rules.

Store monetary amounts as integers in the appropriate minor currency unit, or an exact decimal type suitable for the business domain. Never use `double` for financial math requiring precision. Check for overflow before multiplying, dividing, and summing components.

If prices change after a quote is created, policy must choose explicitly: honor the quoted price until expiration, or require a new quote. Never charge one price while granting entitlements or posting ledger entries at another without a transparent decision.

### 5.3. Stale quotes must fail predictably

After creating a quote, the following events can render it inapplicable:

- The subscription already switched plans via another command.
- The current period ended or rolled over into a new period.
- Billable quantity changed.
- A promotion expired or was already consumed.
- Status moved to past-due payment.
- The target plan is no longer sold under the chosen policy.

When accepting a quote, lock the subscription and quote, then compare source conditions. If mismatched, return an error requiring a fresh quote; never silently rebase the quote onto the new source state to make it "valid."

For expiration, use the server or database clock and evaluate at the decision point after acquiring locks. Never use client-declared time. Specify whether the boundary is inclusive or exclusive, e.g., accepted when `now < expires_at`.

## 6. State machine for transitions

Subscription state and transition state are two separate axes. An `ACTIVE` subscription may have a `WAITING_PAYMENT` transition; that does not allow granting target entitlements immediately.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> WAITING_PAYMENT: Upfront payment required
    REQUESTED --> SCHEDULED: End-of-period downgrade
    REQUESTED --> APPLIED: Immediate apply permitted and no extra charge needed
    WAITING_PAYMENT --> READY: Matching payment confirmed
    WAITING_PAYMENT --> FAILED: Final failure confirmed
    READY --> APPLIED: Re-check and commit entitlements
    READY --> REVIEW_REQUIRED: Source or conditions changed
    SCHEDULED --> APPLIED: Due and eligible
    SCHEDULED --> CANCELLED: Validly canceled before application
    SCHEDULED --> REVIEW_REQUIRED: Cannot safely apply
    APPLIED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

`REVIEW_REQUIRED` blocks automatic entitlement granting until an authoritative reconciliation or resolution process settles it. It does not mean collected funds can be ignored or customers left hanging indefinitely without resolution.

### 6.1. Each edge has its own conditions

Examples:

- `REQUESTED → WAITING_PAYMENT`: quote validly accepted and a payment is required.
- `WAITING_PAYMENT → READY`: authoritative payment matches principal, transition, amount, currency, and purpose.
- `READY → APPLIED`: source revision still matches, target entitlements are allowed, and transition has not yet been applied.
- `SCHEDULED → APPLIED`: due time reached, downgrade is feasible, and cycle update is properly coordinated.
- `SCHEDULED → CANCELLED`: actor is authorized, cancellation is allowed, and worker has not already applied it.

Do not expose a generic API allowing clients to assign `status` arbitrarily.

### 6.2. Timeouts and cancellations need clear semantics

A network timeout calling the payment provider does not prove payment failed. Leave the transition awaiting reconciliation and query back using a stable operation identifier. Only transition to `FAILED` when final failure is confirmed per the integration contract.

In the example policy, users may cancel an unapplied scheduled downgrade. Canceling a transition that may already be collecting payment is a different workflow: determine whether capture occurred, whether it can be canceled at the provider, and whether a refund is needed.

If a payment arrives late for an already terminated transition, route it to reconciliation and appropriate compensation. Do not simply drop the event because the current status is `FAILED` or `CANCELLED`.

### 6.3. Renewals and plan switches at the same period boundary

Renewal and downgrade application must not be two independent jobs both writing the period or plan without coordination.

One implementation pattern is a single boundary command: lock the subscription, inspect valid scheduled changes, determine the plan for the next period, and update period, plan, entitlements, and billing obligations under the same business decision.

If a renewal command updates the revision first, the downgrade worker must not bypass the revision conflict to continue. It must pass through the designed re-evaluation flow. Never overwrite `source_revision` on the transition to suppress the error.

## 7. Downgrades and protecting existing resources

### 7.1. Lower limits do not make old resources vanish

A Pro tenant with 40 members requests a downgrade to Starter with a limit of 10. The system must pick an explicit policy, such as:

- Require reducing member count before the effective time.
- Allow a controlled over-limit state, blocking new creations while still allowing reads and handling of old resources.
- Require selecting retained resources through a separate appropriately authorized workflow.

This lesson chooses the first option: a downgrade schedule may be recorded, but is only applied once member count and related resources comply. Never randomly delete 30 members automatically.

If still over the limit when due, transition to a policy-defined handling state and preserve data. Billing must also be coordinated: do not issue Starter invoices while keeping Pro rights indefinitely, nor arbitrarily charge extra outside the approved decision. The commercial workflow when a downgrade cannot proceed must be explicitly defined.

### 7.2. Checking at apply time and resource-creation time

Checking member count when scheduling is not enough. The tenant can add members before the downgrade takes effect.

To prevent races:

1. The downgrade-apply command and add-member command share the same synchronization point on the subscription or quota record.
2. The downgrade-apply command re-reads usage under the lock.
3. Once Starter takes effect, the add-member command enforces the active Starter limit.
4. An add-member command that waited on a lock must re-evaluate the plan after acquiring the lock.

A `COUNT(*)` query inside one transaction does not stop another transaction from adding members. Use an atomically updated counter or a unified locking protocol across all member creation and deletion paths.

### 7.3. Blocking the upgrade, use-rights, then downgrade loop

One abuse pattern is upgrading to run expensive workloads, then downgrading or canceling before payment is confirmed. The core defense is granting entitlements strictly per payment conditions and defined effective timing.

Additional measures depending on policy:

- Do not refund already consumed resources via plan switching.
- Do not re-issue trials, coupons, or welcome credits on every return to a plan.
- Bind promotions to a durable benefit identity.
- Track consumption by period or grant source, not by current plan label.
- If cooldowns or switch-frequency limits are applied, enforce them server-side and never substitute them for transactional correctness.

An individually valid operation can still become abusive when chained in sequence. Therefore, test the entire journey: upgrade → consume → downgrade → re-upgrade.

## 8. Local transactions and concurrency control

### 8.1. A single serialization point on the subscription

A reference strategy is for every command affecting plan transitions to lock the subscription row before reading and mutating business state:

~~~sql
SELECT *
FROM subscription
WHERE tenant_id = :tenant_id
  AND subscription_id = :subscription_id
FOR UPDATE;
~~~

Flows for accepting quotes, applying transitions, canceling schedules, changing billable quantities, and renewals must use compatible lock ordering. If additional related rows are involved, standardize an order such as subscription → quote/transition → quota → local financial records.

This does not mandate that every system use pessimistic locking. Optimistic locking or suitable isolation can also be correct if they protect all relevant facts and handle whole-command conflicts. The goal is to determine unambiguously which request wins and which must re-read state.

Never hold database locks while awaiting a payment API. Network calls have latency and uncertain outcomes; they cannot be rolled back by a SQL transaction.

### 8.2. Constraints protecting critical invariants

Assuming the transition table has the corresponding columns, constraints can be used:

~~~sql
CREATE UNIQUE INDEX one_open_transition_per_subscription
ON subscription_transition (tenant_id, subscription_id)
WHERE status IN (
    'REQUESTED',
    'WAITING_PAYMENT',
    'READY',
    'SCHEDULED',
    'REVIEW_REQUIRED'
);

CREATE UNIQUE INDEX one_transition_per_quote
ON subscription_transition (tenant_id, quote_id);
~~~

The first index guarantees no two open transitions exist for the same subscription. The second prevents one quote from being accepted into multiple independent transitions.

In a full schema, composite foreign keys must link subscription, quote, and transition by tenant. Add domain checks for statuses, amounts, currencies, timestamps, and provider references as appropriate.

Constraints do not decide whether an actor is authorized or whether a price is valid. They serve as an additional layer of defense for invariants expressible in the database.

### 8.3. Accepting requests with no network side effects inside the transaction

The following Java outline is pseudocode, not a complete implementation:

~~~java
TransitionResult accept(
        Actor actor,
        SubscriptionId subscriptionId,
        AcceptQuoteCommand cmd,
        String idempotencyKey) {

    TenantId tenant = actor.verifiedTenant();
    input.validate(cmd, idempotencyKey);
    access.requireCanAttemptPlanChange(actor, tenant, subscriptionId);

    RequestHash hash = hasher.canonicalHash(
        "ACCEPT_PLAN_QUOTE_V1", tenant, subscriptionId, cmd
    );

    return transactions.required(() -> {
        IdempotencyDecision idem = idempotency.claimOrReplay(
            tenant, actor.id(), "ACCEPT_PLAN_QUOTE_V1",
            idempotencyKey, hash
        );

        if (idem.isReplay()) {
            access.requireCanReadTransition(actor, idem.transitionId());
            return idem.result();
        }

        Subscription sub = subscriptions.lock(tenant, subscriptionId);
        access.requireCurrentBillingAuthority(actor, sub);

        Quote quote = quotes.lock(tenant, cmd.quoteId());
        Instant decisionTime = databaseClock.currentInstant();

        policy.requireQuoteMatches(sub, quote, cmd.expectedRevision());
        policy.requireQuoteAcceptable(actor, quote, decisionTime);
        transitions.requireNoOpenTransition(sub);

        PlanTransition transition = transitions.insert(sub, quote, actor);
        quotes.markAccepted(quote, transition.id());

        if (quote.requiresPayment()) {
            transitions.moveToWaitingPayment(transition);
            outbox.requestPayment(transition);
        } else if (quote.isEndOfPeriod()) {
            transitions.schedule(transition, quote.effectiveAt());
            outbox.requestScheduledApplication(transition);
        } else {
            applyPolicy.requireImmediateNoPaymentAllowed(sub, quote);
            planApplier.applyInsideTransaction(sub, transition);
        }

        audit.appendTransitionAccepted(actor, transition);
        TransitionResult result = results.from(transition);
        idempotency.complete(idem.requestId(), result);
        return result;
    });
}
~~~

If policy requires permission revocation to take effect as soon as the revocation transaction commits, `requireCurrentBillingAuthority` must use a synchronization mechanism coordinated with the revocation flow. Reading only a stale role cache does not satisfy that requirement.

Any error after partial writes must roll back the entire transaction. Never catch an exception and return a normal error response while accidentally committing half-written transitions, quotes, or outbox entries.

### 8.4. Application must be a conditional state transition

The worker or payment-confirmation handler must not merely write the new plan. It needs to:

1. Lock the subscription and transition in the shared order.
2. If the transition is already `APPLIED`, return the existing result and produce no extra side effects.
3. Verify permitted state, timing conditions, and payment confirmation if required.
4. Verify source, revision, resources, and current policy.
5. Update plan, price, entitlements, revision, and transition status in a single transaction.
6. Write audit and outbox records to update downstream systems after commit.

Example conditional update:

~~~sql
UPDATE subscription
SET current_plan_version_id = :target_plan_version_id,
    current_price_version_id = :target_price_version_id,
    effective_revision = effective_revision + 1
WHERE tenant_id = :tenant_id
  AND subscription_id = :subscription_id
  AND effective_revision = :source_revision
  AND current_plan_version_id = :source_plan_version_id
  AND billing_status = 'ACTIVE'
RETURNING effective_revision;
~~~

Exactly one row must be updated. Target values and source revision are taken from the locked, verified transition—never directly from a webhook or request.

This is only the illustrative SQL portion. Materialized entitlement changes, period data if needed, transition status, and ledger evidence must still belong to the same transaction. If any step fails, all roll back.

Never treat an `UPDATE` returning 0 rows as success. If funds were already collected but the source changed, route the workflow to reconciliation per design; never force-apply the target plan onto a different source.

### 8.5. Read permissions must be consistent after commit

If the system maintains an entitlements table, update it in the same transaction and record the corresponding `effective_revision`. If entitlements are derived directly from immutable plan versions, access decisions must read a consistent subscription state.

Caches and long-lived tokens may still retain Pro access after Starter has taken effect. For operations requiring immediate revocation per policy, check the current revision at the source of truth or use an invalidation mechanism with matching guarantees. Never treat merely publishing an event as proof that all caches have updated.

Clients may display progress from cached data, but resource-enforcing APIs must decide based on effective entitlements.

## 9. Idempotency and business identity

### 9.1. Retrying the same intent

Scenario:

~~~text
Server creates transition T and commits.
Connection drops before response reaches client.
Client resends the same request.
~~~

If the server creates a new transition, it could create an extra payment session or extra billing obligation. A durable idempotency key should bind:

~~~text
tenant + actor + operation_version + idempotency_key
~~~

The request fingerprint includes subscription, quote, expected revision, and effect-bearing fields. Canonicalize data before hashing; never hash raw JSON with unstable property ordering.

Same key and same fingerprint: return the stored result. Same key but different fingerprint: report conflict and execute nothing new.

The intake idempotency record must commit alongside the transition and outbox. A separate cache alone does not reliably prove whether a transition was created.

### 9.2. Replayed responses may reflect the initial state

If the initial call returned `202` with the transition in `WAITING_PAYMENT`, a retry may replay that exact stored response even if the transition is now `APPLIED`. The response should include the transition ID and a status lookup URL.

Never re-run the entire payment simply because the idempotency response describes a pending state. Idempotency protects the side effects of the intake command; read APIs reflect current progress.

When returning a stored result, still verify the actor, tenant, and object read permissions. A key is not a perpetual access token.

### 9.3. Different keys still must not claim the same benefit twice

Idempotency does not prevent a user from submitting the same quote with two different keys. Therefore, you also need:

- One quote linked to at most one transition.
- One subscription having at most one open transition.
- Conditional transition application based on state and revision.
- Payment operations keyed stably by transition, not per worker attempt.
- Promotions or trials tracked by dedicated benefit identifiers.

If idempotency records are pruned after a retention period, valid business records must continue preventing an old quote or payment from being reused.

### 9.4. Schedule cancellation and application also need deduplication

A downgrade cancellation command should conditionally transition from `SCHEDULED` to `CANCELLED`. Repeating the cancel command must not trigger multiple refunds or promotions.

If the apply worker and user cancellation run concurrently, locking the subscription and transition ensures only one branch wins:

~~~text
Cancel wins:
  Transition CANCELLED; worker must not apply.

Apply wins:
  Transition APPLIED; canceling cannot rewrite history as unapplied.
  Returning to the old plan requires creating a new transition decision per policy.
~~~

## 10. Coordinating with the payment system

### 10.1. No single SQL transaction spans the provider

The reference flow uses durable steps:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    participant W as Worker
    participant P as Provider

    C->>A: Accept quote with key
    A->>D: Write transition, idempotency, outbox
    D-->>A: Commit
    A-->>C: 202 and transition ID
    W->>D: Claim outbox task
    W->>P: Create or look up payment with stable key
    P-->>W: Result or uncertain outcome
    P->>A: Webhook
    A->>D: Write inbox and reconcile transition
    W->>D: Apply after valid confirmation
~~~

This coordinates across multiple transactions and an external system. The goal is for steps to be retryable, queryable, and recoverable—not promising that all effects occur instantaneously together.

### 10.2. Payment keys stable per operation

A worker may receive the same outbox item multiple times. The key sent to the provider should derive from the operation identity, for example:

~~~text
plan-transition:{transition-id}:payment:v1
~~~

Retries of the same step reuse that key. Never generate a new key from a timestamp on every attempt, as the provider may treat it as a new charge.

Understand the external system's idempotency scope and retention window when integrating. When an outcome is uncertain or the key window has passed, look up the related object and reconcile before creating a new charge.

Provider identifiers, transition links, and processing statuses must be persisted durably. If the provider created an object but the worker crashed before saving the ID, the next run must look it up using the designed identifier; never assume "no local ID" means "no charge occurred."

### 10.3. A valid webhook may not suffice to switch plans

Processing order should include:

1. Verify webhook origin per the provider's mechanism, matching the exact integration account and raw request payload.
2. Record or identify the event using an inbox uniquely constrained within the provider account scope.
3. Reconcile the payment object against the link stored server-side.
4. Determine authoritative payment status; if needed, re-query the provider object.
5. Verify matching subscription, billing principal, transition, amount, currency, and purpose.
6. Perform only permitted state transitions.
7. Persist the processing outcome durably before responding per the integration's retry contract.

A valid signature only proves the event came from the source authenticated by that mechanism. A genuine event about last period's invoice is not grounds to upgrade this period's transition.

Metadata or a transition ID inside the event is also insufficient without reconciling against the server-established link. Never allow a payment from another tenant to back the current transition.

### 10.4. Events may be duplicated or arrive out of order

Scenarios to anticipate:

| Scenario | Protection |
| --- | --- |
| Same event ID redelivered | Unique inbox and retryable processing |
| Two different event IDs referring to the same payment | Conditional state transitions and unique payment linkage |
| Stale failure event arriving after success confirmation | Reconcile authoritative state; never overwrite blindly |
| Webhook arrives before worker saves provider object ID | Hold event for reconciliation or link via verified server reference |
| Validly signed event with wrong amount or currency | Do not grant entitlements; route to investigation or reconciliation |
| Payment succeeds but applying entitlements fails | Preserve payment evidence and safely retry the apply step |
| Genuine refund or dispute occurs later | Flow through financial workflow and separate entitlement revocation |

Do not treat every late failure event as meaningless: it could describe a new financial event. Distinguish a stale notification from a new authoritative reversal action.

If the inbox is recorded in a first transaction and processed later, maintain states like received/processing/handled with a recovery mechanism. Never mark "processed" simply upon receiving a webhook and then drop the apply step if the process crashes.

### 10.5. Payment collected but transition cannot be applied

For example, payment succeeds while the subscription is suspended for another reason. Never silently overwrite the suspension status to grant Pro.

Options include:

- Retry application if the error is transient and all preconditions still hold.
- Route to `REVIEW_REQUIRED` when source state or policy has changed.
- Issue a refund or adjustment via a separate workflow with its own identifier and deduplication.
- Surface progress to the user via the transition status.

Every compensation requires evidence and idempotency. Never "roll back" an external payment simply by deleting the local transition.

## 11. API contract and operational observability

### 11.1. Responses reflect true state

~~~json
{
  "transitionId": "transition-456",
  "subscriptionId": "subscription-789",
  "status": "WAITING_PAYMENT",
  "currentPlanVersionId": "plan-starter-v2",
  "targetPlanVersionId": "plan-pro-v3",
  "applyMode": "IMMEDIATE",
  "effectiveAt": null,
  "statusUrl": "/subscriptions/subscription-789/transitions/transition-456"
}
~~~

In this response, `IMMEDIATE` means applied immediately once conditions are satisfied—not that Pro is already usable when reading this response. Actual `effectiveAt` is only finalized per policy once conditions are met.

Illustrative error codes:

| Error | Meaning | Client behavior |
| --- | --- | --- |
| `QUOTE_EXPIRED` | Past acceptance deadline | Request a new quote |
| `SOURCE_REVISION_CHANGED` | Source no longer matches | Read current state and re-quote |
| `TRANSITION_ALREADY_OPEN` | A workflow is already in progress | Monitor or cancel per permissions |
| `TARGET_PLAN_NOT_ALLOWED` | Cannot transition to this target | Choose an allowed plan |
| `IDEMPOTENCY_KEY_REUSED` | Same key with different payload | Do not retry new payload with old key |
| `DOWNGRADE_USAGE_CONFLICT` | Resources do not fit target plan | Adjust resources per policy |
| `PAYMENT_STATE_UNCERTAIN` | External result undetermined | Monitor; do not arbitrarily trigger another charge |

Specific HTTP status codes are part of the product contract. You may use `409` for state conflicts and `403` or `404` for out-of-scope objects per existence-hiding policy; never let error messages leak another tenant's data.

### 11.2. Audits must reconstruct decisions

A plan-transition record should link:

- Actor or service identity, tenant, and subscription.
- Transition, quote, and idempotency request.
- Source plan, target plan, revision, and policy version.
- Request time, eligibility-met time, and application time.
- Payment reference along with reconciliation result.
- Reason for rejection, cancellation, or escalation to manual handling.
- Committed entitlement-update events and entitlement versions.

Never log authentication tokens or unnecessary sensitive payment details.

### 11.3. Reconciliation and invariant-based alerting

Monitor cases such as:

- Confirmed payment exists, but transition remains unapplied past expected processing time.
- Transition is `APPLIED`, but subscription does not carry the recorded plan or revision.
- Two open transitions exist for the same subscription.
- A quote is marked used, yet no corresponding transition exists.
- A payment is linked to more transitions than the model permits.
- Webhooks or outbox entries continuously retry.
- An overdue downgrade schedule lacks a clear outcome.
- Unusual rates of plan switches, cancellations, refunds, or promotion claims.

Read reconciliation data in a consistent snapshot when comparing multiple tables. Detecting drift must never lead to directly editing amounts or entitlements to make tables appear consistent; an authorized, audited adjustment workflow is required.

## 12. Business logic attack test scenarios

### 12.1. Permissions, quotes, and input data

| Test case | Attack behavior | Outcome to prove |
| --- | --- | --- |
| Cross-tenant subscription | Swap ID in URL | Cannot read or modify out-of-scope object |
| Another subscription's quote | Keep URL but swap quote ID | Rejected before side effects |
| Internal plan | Directly submit ID hidden from UI | Cannot purchase out-of-policy plan |
| Tamper price or limits | Add price, seat limit, or paid flag | Server decision unaffected |
| Expired quote | Accept at and after expiration timestamp | Exact boundary rule respected |
| Stale quote after renewal | Use prior revision or period | Requires re-evaluation; never blindly applied |
| Change billable quantity | Edit seats after obtaining quote | Never charges old price for new configuration |
| Permission lost while pending | Revoke permission before decision point | Outcome matches published synchronization mechanism |
| Tamper promotions | Reuse already consumed code or benefit | Benefit not granted again |
| Overflow or favorable rounding | Huge quantities, tiny period fractions, frequent cycle switches | Amounts follow policy with no wrap-around |

### 12.2. Concurrency and retries

**Case A — Two different quotes accepted concurrently**

~~~text
Initial state:
  Subscription ACTIVE, effective_revision = 7
  No open transition
  Two quotes both computed from revision 7

Execute two accept commands concurrently with different keys.

Expected:
  At most one open transition is created.
  The other command receives a conflict or must re-read state.
  Never two independent charge requests.
~~~

If the first command is a zero-payment change applied immediately, the second command must fail because the source revision changed, even though no open transition remains.

**Case B — Same key, same payload**

Send multiple requests with the same key and fingerprint. After handling transient retries per contract, only one transition, one quote link, and one payment intent exist.

**Case C — Same key, different payload**

Race the same key with a different quote or subscription. Only one payload can attach to the successful effect; the other receives a conflict.

**Case D — Different keys, same quote**

Have two authorized actors or two different keys accept the same quote. Per-quote uniqueness and state checks must prevent creating a second transition.

**Case E — Cancellation racing with application**

Have the due-time worker and cancel command contend on the lock. The final state is either `CANCELLED` or `APPLIED` strictly matching the winning branch—never simultaneously an audit saying "canceled" and an unexplained plan switch.

**Case F — Adding members racing with downgrade**

~~~text
Initial state:
  Pro has 9 members.
  Starter limits to 10.
  Downgrade schedule is due.

Concurrently:
  One thread adds multiple members per resource-creation policy.
  One thread applies Starter.

Expected:
  Starter cannot commit with resources exceeding the limit
  if policy forbids an over-limit state.
  Commands waiting on locks re-evaluate permissions or counts once resumed.
~~~

Use latches or barriers to create controlled contention. Test against a database with production-like locking semantics; mock repositories do not prove race protection.

### 12.3. Events and mid-step failures

Useful fault-injection points:

| Failure point | Required outcome |
| --- | --- |
| After writing transition, before writing outbox | Entire intake transaction rolls back |
| After commit, before returning response | Retry returns original transition |
| Provider created charge, worker did not save ID | Recover via stable identifier; never charge twice |
| Webhook arrives before payment-creation response | Event is not lost and rights are not mislinked |
| Same webhook replayed multiple times | Single state-transition effect |
| Two different events for the same payment | Single entitlement application |
| Success confirmation arrives before stale failure notice | Do not blindly downgrade status; resolve authoritative state |
| After updating plan, before updating entitlements | Apply transaction rolls back; no mixed state committed |
| Payment collected but source changed | Reconciled or compensated; never auto-applied to mismatched source |
| Cache has not received downgrade event | Sensitive APIs do not honor revoked rights against policy |

Beyond responses, verify transition count, payment intents, actual charges in integration tests, audit records, current entitlements, and quote status.

### 12.4. Action sequences to uncover abuse

Example test sequence:

~~~text
Fetch quote
→ Upgrade
→ Retry after timeout
→ Consume resources
→ Schedule downgrade
→ Cancel schedule
→ Reschedule
→ Renew
→ Replay old period webhook
→ Upgrade again
~~~

After each committed step, verify:

- Only one effective plan and at most one open transition exist.
- No new entitlements before payment conditions are met.
- No duplicated charges or promotions.
- Usage never drops simply due to plan switching.
- Entitlements and revision remain consistent.
- Failed commands leave no half-written data.
- Stale events never overwrite newer state without valid evaluation.

Model-based or property-based testing can be applied to these state sequences. What must be proved are invariants across the entire journey, not just individual endpoints returning expected HTTP codes.

## 13. Design flaws to spot during review

| Problematic design | Consequence | Fix |
| --- | --- | --- |
| Assigning plan directly from request | Bypasses permissions, pricing, timing, and payment | Explicit conditional transition command |
| Using success URL to grant rights | Clients can forge or replay it | Confirm from authoritative payment source |
| Writing target plan into current plan while pending | Higher entitlements used before conditions are met | Separate current and pending |
| Deduplicating only by event ID | Different event IDs still trigger extra effects | State machine and operation identifiers |
| Generating a new payment key per retry | Risk of charging multiple times | Stable provider key per business step |
| Checking quota only when scheduling | Resources may grow before downgrade applies | Check and synchronize at application time |
| Resetting usage on plan switch | Creates an infinite quota-reset loop | Preserve consumption by period and source |
| Holding SQL locks during provider calls | Long locks without distributed atomicity | Outbox and recoverable processing steps |
| Ignoring source revision after collecting payment | Applies old decision onto a new source | Reconcile, re-evaluate, or compensate |
| Letting tokens with old permissions decide forever | Downgrade ineffective at resource APIs | Check revision or revoke per policy |
| Mutating history to fix financial errors | Destroys evidence of obligations and rights | Referenced, authorized adjustment entries |

## 14. Design completion criteria

A plan-transition flow must answer:

- Who may change this subscription and who approves special conditions?
- Which plans and prices are allowed from the current source state?
- Which revision, period, quantity, and deadline does a quote bind to?
- Do target entitlements take effect immediately, after payment, or at a period boundary?
- What serializes two competing requests or workers?
- At which layers are duplicate keys, duplicate quotes, and duplicate payments blocked?
- If payment succeeds but entitlement update fails, how does the system recover?
- How do renewals, downgrades, and resource changes coordinate?
- Does switching plans preserve consumption, promotions, and claimed trials?
- Can audits and reconciliation reconstruct the decision and committed effects?

Safe plan transitions require an authoritative decision over **source, target, cost, timing, and entitlements**, applied via a controlled state machine. Transactions keep local state consistent; idempotency and business identifiers prevent duplicate effects; reconciliation prevents payments and entitlements from drifting apart on failures.
