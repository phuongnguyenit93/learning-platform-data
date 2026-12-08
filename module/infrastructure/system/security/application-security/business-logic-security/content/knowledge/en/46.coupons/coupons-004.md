# Coupon per user limit

## 1. What does a per-user coupon limit protect?

In the Coupons chapter, a **coupon per user limit** is a cap on the number of promotional usages a subject is allowed within a defined scope and time window. The rule might be “once per account for this campaign” or “at most twice per customer per day.”

This is a business invariant, not merely hiding the code input button after a customer completes a purchase. Users can open multiple tabs, create multiple checkouts, call APIs directly, or send concurrent requests. Payment, cancellation, and hold-expiration jobs can also execute out of order.

A sound design must address all of these simultaneously:

- Who is counted against the limit, and where is that identity established?
- Does the limit apply per code, per campaign, or per benefit group?
- How are held usages and already-redeemed usages accounted for?
- Can two requests racing for the last slot both succeed?
- Do retries, duplicate webhooks, order cancellations, and refunds corrupt the counter?

This lesson focuses on business invariants, state machines, object-level authorization, transactions, and idempotency to prevent limit abuse. Policies and numbers below are illustrative assumptions and must be finalized specifically for each real product.

### 1.1. Distinguishing limit types

| Limit type | Example | Does it replace per-user limits? |
| --- | --- | --- |
| Global coupon or campaign | Max 10,000 usages platform-wide | No; one person can still consume multiple usages |
| Per user | One usage per customer in the campaign | The focus of this lesson |
| Per order | One order may apply only one coupon in the same group | No; a user can create multiple orders |
| Per request | Do not re-execute the same retried request | No; a user can create new intents |
| Rate limit | Max number of requests in a short interval | No; slow requests can still exceed the limit |
| By monetary amount | Total discount for a customer does not exceed a cap | Different counting unit; requires separate rules and counters |

Idempotency handles repeating the same intent. Per-user limits control multiple distinct intents by the same subject. A system usually needs both.

## 2. Clearly defining the limit key and counting moment

### 2.1. A single phrase “once per user” is underspecified

A policy must answer:

| Component | Illustrative choice in this lesson |
| --- | --- |
| Tenant | Owner of the campaign and customer data |
| Benefit subject | `benefitSubjectId` determined by the server from the logged-in customer |
| Limit scope | A stable `limitScopeId` for the campaign |
| Time window | `LIFETIME` across the entire campaign scope |
| Maximum usages | `L = 1` |
| Unit of one usage | One coupon application to an order, regardless of item count |
| In-flight usages | Hold one slot prior to payment to prevent parallel orders |
| Used usages | Successful payment and benefit confirmation per the example workflow |
| Post-refund restoration | Not automatically restored; only via approved exception policy |

The counting key can be modeled as:

```text
QuotaKey = (tenantId, limitScopeId, benefitSubjectId, windowKey)
```

`couponCode` is a lookup mechanism, not necessarily the counting scope. If `WELCOME-A` and `WELCOME-B` belong to the same “once per new customer” benefit, both codes must point to the same `limitScopeId`. If counters are keyed per code string, customers can switch codes to reuse the same benefit.

Similarly, creating a description revision or changing the discount amount must not implicitly create a fresh quota if the business intent remains one usage for the whole campaign.

### 2.2. Formula including used and held usages

For a quota key, define:

```text
U = number of used usages still counted toward the limit
R = number of usages currently held by active slot-occupying reservations
L = approved limit

Condition to allocate one more slot: U + R + 1 <= L
```

In the fixed-limit example, the system preserves:

```text
U >= 0
R >= 0
U + R <= L
```

Example with `L = 1`:

| Moment | U | R | Can another usage be allocated? |
| --- | --- | --- | --- |
| Unused, unheld | 0 | 0 | Yes |
| Checkout A holding | 0 | 1 | No |
| A payment succeeded | 1 | 0 | No |
| A released before benefit granted | 0 | 0 | Yes |

If counting only paid orders, two checkouts can both receive the discount before either completes payment. Reservations bring pending usage rights into the count from the start.

Do not treat an overdue reservation as released merely because `expiresAt` has passed. Counters must change together with an atomic state transition. Delayed cleanup may temporarily reject extra usages; silently ignoring reservations during reads while leaving the counter unchanged creates two inconsistent sources of truth.

## 3. Benefit identity must be server-controlled

### 3.1. Never use userId from the payload as the deciding identity

Example of a dangerous request if the backend directly trusts `userId`:

```json
{
  "couponCode": "WELCOME-A",
  "checkoutId": "co_42",
  "userId": "another-user",
  "remainingUses": 1
}
```

The server must derive the actor identity from the authenticated session or token, determine the authorized tenant, and map to the benefit subject per policy. Then verify the actor has permissions on the checkout, order, and coupon being operated on.

Do not allow a customer to pick another `benefitSubjectId` merely to borrow quota. Knowing an ID or using UUIDs does not prove object access authorization.

### 3.2. Actor and benefit subject can differ

A customer support agent may create an order on a customer's behalf. In that case:

- `actorId` is the staff member performing the action, used for authorization and audit.
- `benefitSubjectId` is the customer receiving the promotion, used for quota.

If counting against the agent's account, multiple customers would contend for the same quota, or one customer could switch agents to reuse the promotion. Act-on-behalf commands require dedicated permissions, verified customer relationships, and recorded reasons per policy.

### 3.3. “One account” does not automatically mean “one human”

An account-ID limit may be enforced accurately yet still be abused via multiple accounts. Publish the exact guarantee scope:

| Subject model | What the limit actually controls |
| --- | --- |
| Account ID | Per account |
| Stable customer identity | Per customer profile under linking rules |
| Verified identity under dedicated process | Per identity within that process's assurance level |
| Cookie or guest session | Per session/device based on resettable data |

A new email, changed phone number, or deleted account should not automatically erase benefit history if policy relies on a stable customer identity. Conversely, never automatically merge everyone sharing an IP or home address into one person; that can falsely reject family members or public network users.

If guest checkout is allowed, define how identity resets are prevented and how quota transfers when the guest logs in. If no identity source suffices for the policy, require login before granting the promotion rather than claiming once-per-person enforcement.

## 4. Threat model and invariants to preserve

| Abuse vector | Enabling vulnerability |
| --- | --- |
| Opening multiple tabs/checkouts to enter code | Quota check and usage recording separated |
| Using multiple idempotency keys | Only preventing retries; not checking subject quota |
| Sending another `userId` or altering tenant | Trusting client data and missing object-level authorization |
| Switching codes in the same campaign | Counter keyed by code string rather than benefit scope |
| Creating a new coupon version | Configuration versioning accidentally resets history |
| Repeatedly canceling/retrying | Releasing or restoring usages without state checks |
| Replaying success webhooks | Same reservation increments used count multiple times |
| Inducing payment timeouts | System releases slot while payment may have succeeded |
| Merging or recreating accounts | Quota history does not follow policy-defined identity |
| Sending across deployment regions | Each region uses an uncoordinated local counter |

Proposed invariants:

| Code | Invariant |
| --- | --- |
| C1 | Quota subject is server-determined, within valid tenant and access relationships |
| C2 | All codes for the same limited benefit share the exact `limitScopeId` |
| C3 | Under a fixed limit, counted plus held usages never exceed `L` |
| C4 | Each slot allocation has an identified reservation bound to checkout/order and controlled snapshot |
| C5 | Each reservation executes the counter effect of a state transition exactly once |
| C6 | Retrying the same intent does not hold or consume extra slots |
| C7 | Never release a slot while payment/benefit outcome remains unknown |
| C8 | Changing configuration, codes, or windows does not silently erase old-scope history |
| C9 | Counters, reservations, success audits, and local events commit/roll back together |
| C10 | Admin permissions for editing limits, restoring usages, and linking identities are checked separately |

Deriving critical data on the server, modeling workflows, and protecting race regions are principles covered in the [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html). C1–C10 represent an illustrative design applied to per-user coupons.

## 5. Usage state machine

### 5.1. Distinguishing slot hold from consumed

An asynchronous payment workflow can use:

```mermaid
stateDiagram-v2
    [*] --> HELD: Valid slot hold
    HELD --> CONSUMING: Payment operation started
    HELD --> RELEASED: Canceled before payment
    HELD --> EXPIRED: Expired before payment started
    CONSUMING --> REDEEMED: Benefit consumption confirmed
    CONSUMING --> RELEASED: Confirmed final failure
    CONSUMING --> REVIEW: Outcome unknown
    REVIEW --> REDEEMED: Reconciliation succeeded
    REVIEW --> RELEASED: Confirmed no pending effect
    REDEEMED --> REVERSED: Usage restored per approved policy
```

| Reservation state | Contributes to R | Contributes to U |
| --- | ---: | ---: |
| HELD | 1 | 0 |
| CONSUMING | 1 | 0 |
| REVIEW | 1 | 0 |
| REDEEMED | 0 | 1 |
| RELEASED, EXPIRED | 0 | 0 |
| REVERSED | 0 | 0, only when policy permits usage restoration |

`REVERSED` does not mean any arbitrary refund automatically restores a usage. It is the state used when the business has approved no longer counting that usage. Benefit history and restoration events are still retained.

### 5.2. Counter effects per state transition

```text
Create HELD:                  R += 1
HELD → CONSUMING:             U, R unchanged
CONSUMING → REVIEW:           U, R unchanged
CONSUMING/REVIEW → REDEEMED:
                              R -= 1; U += 1
HELD → RELEASED/EXPIRED:      R -= 1
CONSUMING/REVIEW → RELEASED:
                              R -= 1, after confirming release conditions
REDEEMED → REVERSED:          U -= 1, if permitted by policy
```

Each line is a conditional transition on the source state, executed in a transaction alongside the counters. Duplicate requests hitting the target state do not re-apply the effect.

Before calling the payment gateway, transition `HELD` to `CONSUMING` and persist the payment attempt identifier. A timeout does not prove final failure; the usage remains counted in `R` under `CONSUMING` or `REVIEW` until an authoritative outcome arrives.

## 6. Data model: quota, reservation, and history

### 6.1. Do not store just a boolean on the account

`user.hasUsedCoupon = true` cannot express multiple campaigns, limits greater than one, time windows, or held usages. A model can separate:

| Component | Responsibility |
| --- | --- |
| Versioned coupon policy | Defines scope, `L`, expiration, subject, and restoration rules |
| Subject quota | Stores `U` and `R` for atomic slot allocation |
| Reservation | Binds a slot to checkout/order, state, and payment attempt |
| Transition history | Explains counter increments/decrements and supports reconciliation |
| Idempotency results | Identifies retries of a command |
| Inbox/outbox if evented | Durable event intake/emission and deduplicated processing |

A simplified PostgreSQL schema for quota:

```sql
CREATE TABLE coupon_subject_quota (
    tenant_id UUID NOT NULL,
    limit_scope_id UUID NOT NULL,
    benefit_subject_id UUID NOT NULL,
    window_key TEXT NOT NULL,
    redeemed_count BIGINT NOT NULL DEFAULT 0,
    reserved_count BIGINT NOT NULL DEFAULT 0,
    revision BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (
        tenant_id, limit_scope_id, benefit_subject_id, window_key
    ),
    CHECK (redeemed_count >= 0),
    CHECK (reserved_count >= 0)
);
```

`L` is fetched from the authoritative policy, not accepted from the client. The `CHECK` constraints above do not automatically enforce limits tied to the policy table; the slot-allocation condition sits in the controlled update protocol.

A reservation should store at minimum:

```text
reservationId
tenantId + limitScopeId + benefitSubjectId + windowKey
couponId + couponConfigVersion + limitPolicyVersion
checkoutId/orderId + applicationSequence
checkoutRevision/quoteReference
state + revision
expiresAt
paymentAttemptId if any
createdAt + updatedAt
```

Foreign keys to quota must include all composite components, including tenant. Links to checkout, orders, and coupons must also prevent cross-tenant mixing.

### 6.2. Unique constraints matching the exact business unit

When `L > 1`, `UNIQUE(couponId, userId)` blocks even a valid second usage. Conversely, uniqueness solely on the idempotency key will not stop different intents from exceeding `L`.

You can enforce uniqueness on `(tenant, checkout, applicationSequence, limitScopeId)` for each server-sequenced application. Additionally, checkout must enforce at most one active application in the same scope per policy. Opening a new attempt after cancellation must go through an allowed workflow and still pass through the `U + R` quota.

Do not put `expiresAt > now()` into a “currently valid” unique index expecting mere passage of time to update indexes and counters. Expiration is a state transition executed by the application.

### 6.3. Counters and history must be reconcilable

Quota serves fast decisions; reservations and history prove the numbers. When storing both, every change must share the same transaction. The system can periodically compare:

```text
R = count of reservations in HELD, CONSUMING, or REVIEW for that QuotaKey
U = count of REDEEMED usages still counted per policy for that QuotaKey
```

Do not delete old reservations while keeping counters unchanged without an alternative history mechanism. When discrepancies are detected, quarantine further allocations and repair under audit; never zero out `U/R` to “clean up.”

## 7. Atomic slot allocation to block race conditions

### 7.1. Unsafe check-then-act pattern

```java
// Buggy example, do not use as an implementation pattern.
long used = repository.countPaidOrders(userId, couponId);
if (used < perUserLimit) {
    checkout.applyCoupon(couponId);
}
```

With a once-per-user limit, two requests can both read `used = 0`, both apply, and both pay. Placing the snippet inside two separate transactions does not automatically protect the “nobody has used it yet” condition.

In-memory locks like `synchronized` do not protect other instances, jobs, or APIs writing through different paths. Reading from lagged replica caches is also unsuitable for final slot-allocation decisions.

### 7.2. Creating the quota row if absent

A `SELECT ... FOR UPDATE` that finds no rows has not locked that logical quota key. A unique constraint and safe initialization mechanism are required:

```sql
INSERT INTO coupon_subject_quota (
    tenant_id, limit_scope_id, benefit_subject_id, window_key
)
VALUES (:tenant_id, :limit_scope_id, :subject_id, :window_key)
ON CONFLICT (
    tenant_id, limit_scope_id, benefit_subject_id, window_key
) DO NOTHING;
```

`ON CONFLICT` uses the unique constraint to handle concurrent initialization; see [PostgreSQL 18 — INSERT](https://www.postgresql.org/docs/18/sql-insert.html). The example assumes READ COMMITTED isolation so subsequent statements see the created row after contention resolves. Under other isolation levels or serialization/deadlock errors, retry the entire transaction per contract.

### 7.3. Conditional update and row-count check

After locking/reading the effective policy, allocate one slot via:

```sql
UPDATE coupon_subject_quota
SET reserved_count = reserved_count + 1,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND limit_scope_id = :limit_scope_id
  AND benefit_subject_id = :subject_id
  AND window_key = :window_key
  AND redeemed_count + reserved_count < :approved_limit
RETURNING redeemed_count, reserved_count, revision;
```

`:approved_limit` must be retrieved by the server from a policy protected against incompatible concurrent changes. Returning one row means the slot was held; returning zero rows means promotion allocation must not proceed. Do not replace this result with a cache read.

Updating the row creates a serialization point for the same `QuotaKey`. If using `SELECT ... FOR UPDATE` to check then update, all allocation paths must lock the same row. Row-locking semantics are described in [PostgreSQL 18 — Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

Within the same transaction, write the reservation, checkout link, success history, outbox, and idempotency result. If any step fails, roll back the `R` increment as well. Never let an exception during reservation insertion turn into an unowned held slot.

If there is a campaign-wide limit or discount budget, they must be allocated under the same protocol. Winning a personal slot does not mean the overall campaign still has capacity.

## 8. Idempotency and business limits complement each other

### 8.1. Choosing the right request key scope

A contract can use:

```text
IdempotencyScope = (tenantId, actorId, operation, idempotencyKey)
Fingerprint = checkoutId + checkoutRevision + couponCode
              + other canonicalized semantic parameters
```

Do not include current time in the fingerprint. The actor is whoever executes the request, while the quota subject is derived by the server; these two roles must not be conflated when an agent orders on behalf of a customer.

| Case | Handling |
| --- | --- |
| Same key, same fingerprint, succeeded | Check current permissions then return old `reservationId`/result |
| Same key, different checkout or payload | Reject key conflict |
| Prior request still in flight | Bounded wait or return retry response per contract |
| Different key, same subject and scope | Still check `U + R` quota and checkout constraints |
| Key retention expired | Business keys and limits still prevent overuse |

[Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests) illustrates storing results for retries and parameter comparison. Error caching, retention periods, and key scopes in the coupon service must be designed specifically rather than blindly copying all Stripe behaviors.

### 8.2. Persisting key and business effects in the same transaction

One approach uses a unique key on a command-result table, claims the key via conflict-handled insert, and writes the success result in the same transaction as the reservation. If the command fails, both the new key and business effects roll back.

Never commit a “succeeded” row before quota/reservation commits. If using a separate in-progress state mechanism, define clear ownership, timeouts, and recovery; never let two workers both take over and both allocate slots.

A replayed request checks the fingerprint and permissions before returning data. It does not need to reserve another slot or re-match the revision as a fresh intent, because the first attempt may have incremented the revision. However, a historical response does not automatically extend an expired or released reservation.

In particular, returning an old `reservationId` does not mean the caller can use it on another checkout. Every payment-start and order-confirmation step must still check object bindings, state, and validity windows.

## 9. API and application service example in Java pseudocode

### 9.1. API accepts only coupon application intent

```http
POST /checkouts/co_42/coupon-reservations
Authorization: Bearer <access-token>
Idempotency-Key: b2c48e5e-4e27-4c13-8bd9-951be34b058c
Content-Type: application/json

{
  "couponCode": "WELCOME-A",
  "expectedCheckoutRevision": 20
}
```

The customer identity receiving the benefit comes from authorized checkout data, not an arbitrary `userId` field. `expectedCheckoutRevision` is only an expected precondition; the server must match it against the current record.

Do not accept `perUserLimit`, `usedCount`, `discountAmount`, `forceApply`, or `limitScopeId` for the client to decide. The coupon code is canonicalized per system rules and looked up within the right tenant. Aliases of the same coupon must not split into separate quota histories.

### 9.2. Pseudocode for allocating one slot

This is design-oriented pseudocode, not a standalone compilable Java class. The example assumes required quota, checkout, and identity-mapping data reside in the same database; helpers do not call external services while holding locks.

```java
ReservationResult reserveCoupon(Actor actor,
                                AuthorizedTenant tenant,
                                UUID checkoutId,
                                ApplyCouponCommand command,
                                String idempotencyKey) {
    requireAuthenticated(actor);
    requireTenantMembership(actor, tenant);
    validateRequest(command, idempotencyKey);

    Fingerprint fingerprint = fingerprintOf(
        tenant.id(), checkoutId, command);

    // Return result externally only after commit succeeds.
    return tx.required(() -> {
        CommandSlot slot = commands.claimOrLoadForUpdate(
            tenant.id(), actor.id(), "RESERVE_COUPON",
            idempotencyKey, fingerprint);

        Checkout checkout = checkouts.lockByTenantAndId(
            tenant.id(), checkoutId).orElseThrow(NotFound::new);
        authorization.requireManageCheckout(actor, checkout);

        if (slot.hasCompletedResult()) {
            return slot.savedReservationResult();
        }

        checkout.requireRevision(command.expectedCheckoutRevision());
        checkout.requireCanApplyCoupon();

        PolicyGuard guard = couponPolicies.lockEffectiveByCode(
            tenant.id(), command.couponCode());
        CouponPolicy policy = guard.immutablePolicy();
        checkout.requireNoLiveApplicationFor(policy.limitScopeId());

        BenefitSubject subject = identities.lockCanonicalCouponSubject(
            tenant.id(), checkout.customerId());
        eligibility.requireEligible(checkout, subject, policy);

        GlobalQuota global = globalQuotas.lockIfRequired(policy);
        WindowKey window = policy.windowAt(databaseClock.currentInstant());
        SubjectQuota quota = subjectQuotas.createIfAbsentThenLock(
            tenant.id(), policy.limitScopeId(), subject.id(), window);

        Instant decisionTime = databaseClock.currentInstant();
        policy.requireUsableAt(decisionTime);
        policy.requireSameWindow(window, decisionTime);

        PriceBreakdown price = pricing.calculateOnServer(checkout, policy);
        quota.reserveOneOrThrow(policy.approvedPerSubjectLimit());
        global.reserveIfRequiredOrThrow(price.discountAmount());

        Reservation reservation = reservations.insertHeld(
            checkout, subject, policy, window, price, decisionTime);
        checkouts.attachReservationConditionally(
            checkout, command.expectedCheckoutRevision(), reservation);

        history.appendReserved(reservation, actor.id(), decisionTime);
        outbox.appendCouponReserved(reservation);
        ReservationResult result = ReservationResult.from(reservation);
        commands.complete(slot, result);
        return result;
    });
}
```

Conditions to maintain during implementation:

- The idempotency helper compares the fingerprint before replaying a result.
- The policy guard protects active status, `L`, and code-to-scope mapping against incompatible concurrent updates. An appropriate read lock can be used so all users do not contend on a single campaign-wide exclusive lock.
- Identity mapping must be consistent with account linking/merging flows. If the identity source lies outside the database, a separate versioning and coordination contract is needed; a local transaction cannot lock that external service.
- `reserveOneOrThrow` performs an atomic update and verifies row count. `globalQuotas` can be a no-op object if the policy has no shared global quota.
- All reserve, release, redeem, expiry, and reversal paths use a uniform lock ordering. If multiple resources of the same type are locked, sort locks in a deterministic order.
- Attaching the reservation to checkout must verify the exact revision, updating the price snapshot and new revision per checkout model rather than merely flipping a discount flag.
- Any error after incrementing `R` must roll back completely. Never catch an exception and commit an unlinked reservation or a quota without history.

If waiting for locks crosses a time-window boundary, `requireSameWindow` requires retrying the full decision under the appropriate window rather than writing a new usage into the bucket selected before waiting.

## 10. Asynchronous payments and hold expiration

### 10.1. Do not equate timeout with failure

A dangerous sequence:

```text
1. Checkout A holds the sole remaining usage.
2. Payment gateway receives the request, but the response is lost.
3. System treats timeout as failure and releases A's usage.
4. Checkout B uses the same coupon and completes payment.
5. A's webhook arrives late and confirms payment succeeded.
```

If both A and B receive the promotion, the user enjoyed two usages even though `L = 1`. Initial request idempotency does not fix a prematurely released slot.

Handling under this lesson's state machine:

1. First transaction transitions `HELD` to `CONSUMING`, verifies validity, and binds a stable payment attempt.
2. After commit, call the payment gateway with idempotency for that payment attempt.
3. If the outcome is uncertain, keep the slot in `CONSUMING` or `REVIEW` and run bounded queries/reconciliation.
4. When success is confirmed and order-confirmation conditions are met, transition to `REDEEMED`, decrement `R`, and increment `U` in the same transaction as the order state.
5. Release only upon reliable grounds that no benefit/payment effect can be finalized for that attempt, or after compensation has completed per policy.

When the outcome cannot be determined immediately, prefer preserving capacity and routing into a review workflow rather than re-allocating a slot based on guesswork. `REVIEW` reservations must be monitored, owned, and bounded by reconciliation SLAs; never leave them forgotten indefinitely.

### 10.2. Expiration applies only to permitted states

The expiration job checks `state = HELD` and `expiresAt <= decisionTime` inside the transaction. If a payment-start request wins first and transitions to `CONSUMING`, the job must not decrement `R`.

If the expiration job wins first, the payment-start command must see `EXPIRED` and abort. Never call the payment gateway before securing the `HELD → CONSUMING` transition.

This rule must apply to all payment paths, including mobile apps, internal APIs, and retry jobs. Any path calling the payment gateway directly and creating a reservation afterward breaks the protocol.

### 10.3. Webhooks must verify origin and handle duplicates

Browser callbacks like `paymentSuccess=true` are not valid grounds to increment `U`. Use authoritative payment data and verify provider account, tenant, payment attempt, order, amount, and currency per the payment model.

[Stripe — Webhooks](https://docs.stripe.com/webhooks) describes signature verification, potential duplicate deliveries, and lack of guaranteed ordering. This is one provider example; implementations must follow the actual payment gateway's contract.

Storing `eventId` deduplicates identical messages, yet idempotency per payment attempt and reservation transition is still needed. Two messages with different `eventId` values can reflect the same business outcome. An old failure message arriving after success must not drag a `REDEEMED` reservation back to released.

If consuming via a queue/inbox, acknowledge receipt only after durably persisting the event per chosen protocol. The consumer then atomically updates the order, reservation, quota, and processed marker in local storage.

### 10.4. Never grant benefits before confirming internal state

Fulfilling goods, loyalty points, or access rights must rely on decisions committed through the workflow. Acting immediately on a success callback outside the transaction can grant promotions even if quota/order confirmation failed.

An outbox can record the benefit-finalization event in the same transaction as `REDEEMED`. Event delivery can repeat; consumer side effects still require idempotency or reconciliation.

## 11. Cancellations, refunds, and restoration policies

### 11.1. Finalize restoration rules before writing decrements

| Event | Handling in the example |
| --- | --- |
| Checkout abandoned before starting payment | `HELD` released or expired per workflow |
| Payment definitively failed, no benefit granted | Release reservation still occupying `R` |
| Payment outcome unknown | Keep `R` and reconcile |
| Order already benefited, then canceled/refunded | Do not automatically decrement `U` |
| Permitted exception to restore and conditions completed | `REDEEMED → REVERSED` once; decrement `U` on original key |
| Partial order refund | Does not automatically infer restoring a whole usage |

If policy restores usages after cancellation, specify at which stage cancellation occurs, whether goods/benefits were reclaimed, and whether the refund has reached a final state. A pending refund request does not mean the benefit was undone.

Prevent loops of buying with a promotion, requesting a refund, getting the usage back, and buying again while prior benefits remain unrevoked. For digital goods or spent loyalty points, clawback may require its own workflow.

### 11.2. Restore from original reservation, not arbitrary current data

A reversal command references the `REDEEMED` reservation, locks the exact quota the reservation occupied, and checks policy/authorization. Never accept `restoreCount=10` or another `userId` from a customer-facing API.

Within a transaction:

```text
Lock objects in shared order
  → Confirm reservation is still REDEEMED
  → Verify grounds allowing restoration
  → Conditionally transition to REVERSED
  → Decrement U for the exact QuotaKey, requiring U >= 1
  → Record reason, actor, cancel/refund reference, and outbox
  → Commit
```

Duplicate callbacks or reversal commands must not decrement `U` again. If counters diverge from history, stop for reconciliation; never use `max(0, U - 1)` to hide discrepancies.

Staff authorized to issue refunds do not necessarily have authority to re-grant promotions. Quota restoration permissions must be defined and checked separately, especially for exceptions beyond normal policy.

## 12. Time windows, policy edits, and identity

### 12.1. Lifetime, daily, and rolling windows are different policies

For `LIFETIME`, `windowKey` is fixed within the benefit scope; crossing midnight does not erase history.

For daily limits, define a business timezone and window-assignment rule. For example, a usage may belong to the day the reservation was granted. When settling after midnight or releasing the next day, still update the original bucket stored in the reservation. Never decrement “today's” counter when the slot was held “yesterday.”

If counting by successful payment date, design an explicit transfer of the reservation from the source bucket to the target bucket while verifying capacity in the target bucket consistently. Never switch `windowKey` upon webhook arrival and ignore the prior hold.

“Twice per calendar day” differs from “twice in a rolling 24 hours.” A rolling window evaluates history over a sliding interval with per-subject/scope protection; creating a new quota row at midnight does not enforce a rolling rule.

### 12.2. New versions do not implicitly re-grant usages

Separate:

- `couponConfigVersion`: discount amount, item conditions, schedule, and config content.
- `limitScopeId`: history scope across which benefits are jointly counted.
- `limitPolicyVersion`: counting rules and lifecycle policies.

If merely updating display copy or adjusting the discount inside the same one-per-user campaign, keep the scope per business decision. Only create a new scope when genuinely granting a new entitlement and approved to do so.

Raising `L` from one to two can permit additional allocations given existing history. Lowering `L` when `U + R` already exceeds the new level cannot erase already-granted entitlements. A transition policy is needed: block new allocations, honor pending reservations per published commitments, and preserve the history exceeding the new cap.

The example's `U + R <= L` invariant assumes a fixed `L`. Do not claim that invariant holds immediately after lowering `L` below committed levels without a corresponding transition protocol.

### 12.3. Account merges or identity mapping changes

Two accounts may previously have been counted separately. Upon merging, route all new requests to a canonical subject and process all associated history/reservations in a consistent workflow. Never merely update a login email and leave an empty quota row.

If each account already spent one usage before being identified as the same subject, merging can create combined history exceeding `L`. The system cannot rewrite the past by editing counters; block further allocations per policy and retain the historical evidence.

Reservations in `CONSUMING/REVIEW` must continue reconciling against their original identifiers or controlled migrated mappings. Never let a post-merge callback update the old row while new API calls allocate freely on a new row unaware of the same quota obligations.

## 13. Multi-instance deployments, caching, and observability

### 13.1. A single authoritative decision source per quota

Multiple instances must go through the same quota source with required consistency guarantees. Two deployment regions writing to independent counters can simultaneously allocate the sole usage.

If pre-allocating quotas across regions or running a dedicated coupon service, specify a protocol defining which region can allocate which slots, how shares transfer, and how failure recovery works. Eventual synchronization alone cannot strictly enforce a hard limit of one at all times.

Partitioning data by `QuotaKey` concentrates contention where it belongs. Campaign-wide limits still require coordination at the right level; never skip them merely because personal quota succeeded.

### 13.2. Caches only assist display and reasonable load shedding

UI may show remaining uses from a cache, but slot allocation commands must check the authoritative source. Never return success merely because a cache reports `remaining = 1`.

Do not cache “unused” indefinitely when a quota row is missing. The uninitialized case must go through unique-constrained creation and atomic allocation.

Rate limiting, capping concurrent holding checkouts, and monitoring linked accounts help curb resource abuse. They complement quota rather than replacing invariants. `HELD` durations should be bounded, while `CONSUMING/REVIEW` must follow payment workflows rather than arbitrary release TTLs.

### 13.3. Audit and reconciliation

Record enough data to answer which event held, consumed, or returned a usage:

- Acting actor and benefit subject, tenant, scope, and `windowKey`.
- Coupon/config/policy version, checkout/order, reservation, and payment attempt.
- Prior/new states, revision, `U/R` deltas, and reason code.
- Correlation ID, idempotency request reference, or source event per logging policy.

Do not log access tokens, sensitive payment data, or full personal details into shared operational logs. Restrict permissions to edit quotas and history; incident data repairs require separate auditing.

Monitor stuck `REVIEW` reservations, `R` vs. history mismatches, negative `U/R`, rising quota conflicts, duplicate webhooks, unusual reversal counts, and mismatches between successful payments and finalized reservations. Metrics are investigation leads, not standalone proof of fraud.

## 14. Testing logic attack scenarios

The cases below form a test plan for implementations. They do not claim that the pseudocode and SQL in this lesson were executed or passed tests.

| Scenario | Action | Observable result |
| --- | --- | --- |
| Valid first usage | Subject has `U = 0, R = 0, L = 1` | Exactly one `HELD` created, `R = 1` |
| Second attempt when already used | `U = 1`, try another checkout | Rejected; no extra reservation added |
| Second attempt while held | `R = 1`, unpaid, try another checkout | No second slot allocated |
| Concurrent from multiple tabs | Two transactions race for last slot | Only one transaction wins the slot |
| Missing quota row | Two concurrent requests initialize same `QuotaKey` | One quota row; no over-allocation |
| Limit greater than one | `L = 3`, send multiple concurrent intents | Never exceeds three slots across `U` and `R` |
| Two different users | Same coupon, different subjects | Independent personal quotas; still obey global limit |
| Identity spoofing | Send another person's `userId`/`benefitSubjectId` | Quota subject cannot be swapped unauthorized |
| Cross-tenant | Use code, checkout, or reservation from another tenant | Rejected without leaking unauthorized data |
| Agent acting on behalf | Two staff members create orders for same customer | Shared customer quota; distinct audit actors |
| Two codes, same benefit | Use alias or another code sharing `limitScopeId` | No extra usages outside scope |
| New coupon version | Change `configVersion` within same benefit | Does not reset history |
| Retry after lost response | Commit reserve then resend same key | Same `reservationId`; `R` unchanged |
| Same key, different payload | Change checkout, revision, or code | Key conflict rejected |
| New key for another intent | Send different key for same subject | Business quota still blocks once exhausted |
| Key pruned | Retry after idempotency retention window | History and quota still prevent overuse |
| Mid-transaction error | Fail after incrementing `R`, before persisting reservation/outbox | No partial successful changes remain |
| Expiry vs. payment start race | Two transactions process `HELD` simultaneously | Only one transition wins; `R` stays accurate |
| Payment timeout | Provider may have received call without returning result | Slot stays held; not arbitrarily re-allocated |
| Late success | Reconciliation/webhook confirms after timeout | Finalizes original reservation once; no extra benefit |
| Duplicate webhooks / distinct `eventId` | Multiple messages for same payment attempt | `R` decrements and `U` increments once |
| Out-of-order events | Stale failure arrives after success | Does not release a `REDEEMED` usage |
| Concurrent cancel and expire | Two paths release the same reservation | `R` decrements once; never negative |
| Refund under default policy | Order with promotion is refunded | Does not auto-decrement `U` when policy forbids |
| Replayed valid reversal | Two commands restore the same reservation | `U` decrements once; full history kept |
| Across midnight | Reserve yesterday, settle/release today | Updates correct bucket per chosen policy |
| Account merge | Merge two subjects with history/holds | No empty fresh quota appears for reuse |
| Lowering `L` below current obligations | Edit policy when `U + R` is already high | Executes transition workflow; does not erase history |
| Multi-instance/region writes | Concurrent requests across instances | Authoritative limit jointly preserved |
| Lagged cache | Cache reports capacity after reservation | Write path still rejects at quota source |

Concurrency tests need independent connections/transactions and barriers/latches to pin the contention point. Never just invoke sequentially or use random `sleep` calls and conclude there is no race condition.

Checking HTTP status is not enough. After each scenario, verify `QuotaKey`, `U/R`, reservation state, checkout/order, payment attempt, history, and outbox. Specifically confirm no benefit was granted when the slot-allocation transaction rolled back.

Useful properties to test across operation sequences:

```text
For every QuotaKey under a fixed-limit policy:
    U >= 0, R >= 0, U + R <= L

Each reservation occupies exactly one slot in a held state,
or exactly one used usage, or zero slots in a terminal non-consuming state.

Retries or duplicate events do not modify U/R again
for the same completed state transition.

No benefit is granted to a checkout via a reservation belonging
to a different subject, tenant, or order.
```

If performing identity merges or lowering `L` below committed obligations, tests should verify transition policies and preserved history rather than mechanically applying fixed-limit invariants to the past.

## 15. Key design takeaways

Per-user coupon limits require clear definitions of **subject**, **benefit scope**, **window**, and **counting moment**. Never let `userId`, raw code strings, config versions, or the current date accidentally redefine those concepts.

To prevent over-use under concurrent requests, count both used and held usages, allocate slots atomically, and bind each slot to a state-machine-backed reservation. Payment, cancellation, expiration, and restoration operations must preserve the same counters within a transaction or chosen coordination protocol.

Idempotency protects retries; quota protects distinct intents. Stable account identities enforce the defined limit accurately, though they do not by themselves prove multiple accounts belong to different humans. Design and reporting must remain honest about that assurance boundary.
