# Coupon redemption count: counting coupon usages safely

## Objective and scope

Coupon redemption count is the number of coupon usages recorded by the system according to a specific business rule. A “use” might be an order that has accepted a promotion, a completed payment, or an eligible product unit. This definition must be chosen explicitly before writing the counter.

In business logic security, a counter is a mechanism for allocating a finite benefit. If counted inaccurately, customers can use a coupon more times than allowed, take someone else's allocation, or exceed campaign limits. Bugs commonly arise when checking and updating occur at different times, trusting client-sent identifiers, ignoring held allocations, or incrementing counters per event delivery.

This lesson focuses on invariants, state machines, object-level authorization, transactions, idempotency, and logic attack testing. The goal is to make “once per customer,” “max 1,000 redemptions,” or “one code in this group per order” enforceable rules rather than mere UI text.

After this lesson, you will be able to:

- Define a redemption unit and the limit scope of each counter.
- Distinguish held usages, consumed usages, cumulative usages, and quota-counting usages.
- Allocate usages atomically when multiple requests contend for remaining capacity.
- Prevent replay at both the request and business layers.
- Handle cancellations, expirations, refunds, and ambiguous payment outcomes without granting extra usages outside policy.
- Build concurrency tests and reconcile counters from business history.

## 1. Define “one usage” before counting

### 1.1. Events that are not automatically redemptions

The following actions are typically not successful coupon usages:

- Entering a code into a search box.
- Calling a code validation API.
- Viewing a discounted quote.
- Adding a coupon to a cart without holding an entitlement.
- Submitting a payment request without a final outcome.
- Receiving a redelivered callback or message that has already been processed.

If every validation API call increments the count, an attacker can exhaust capacity without buying anything. If counting happens only upon payment success without an upfront hold, multiple orders awaiting payment concurrently can exceed the limit.

Separate at least three metric categories:

| Metric type | Purpose |
| --- | --- |
| Validation attempts | Statistics and controlling code-guessing frequency |
| Reserved usage | Usages held for a valid purchase intent but not yet finally consumed |
| Redeemed usage | Usages recorded as consumed at the chosen business milestone |

Anti-guessing counters do not replace redemption entitlement counters. Rate limits restrict request velocity; they do not prove total promotional capacity remains valid.

### 1.2. Choosing the counting unit

Consider an order with three items using a cart-wide discount coupon:

- If the limit is per order: that order consumes one usage.
- If the coupon applies per item and the limit is by unit count: that order may consume three usages.
- If only one item is discounted: the counted quantity must reflect eligible units, not the entire cart.

The unit must be defined separately for each limit. Never mix order counts and item counts in the same counter.

In this lesson's primary examples, we assume **each eligible order consumes one usage**. When counting by quantity, the server computes the increment from verified order data; never accept an authoritative `usageCount` field directly from the client.

### 1.3. Choosing the consumption milestone

A business may record redemption when an order is accepted, when payment completes, or when a service is fulfilled. Each choice requires corresponding rules for subsequent failures.

In a pay-first model, an understandable flow is:

~~~text
Verify eligibility → hold usage → payment → consume usage
                                     └─ definite failure → release
~~~

Zero-total orders can still consume a promotional usage. Do not depend solely on payment callbacks to detect redemption if that order type has no payment transaction.

## 2. A single coupon may face multiple limits simultaneously

### 2.1. Counting scopes

| Scope | Example rule |
| --- | --- |
| Entire program | Maximum 1,000 usages across the campaign |
| Canonical coupon code | Code `SAVE10` has a maximum of 300 usages |
| Issued coupon entitlement | Each personal voucher can be used only once |
| Customer within program | At most one usage per customer, even with different codes |
| Customer for a coupon | At most two usages per customer for the specified code |
| Order or benefit group | At most one benefit from a non-stackable group per order |
| Store or channel | Maximum configured usages within that scope |
| Wave / batch | Separate limit per clearly identified wave |

Limits apply simultaneously if policy requires. A code having remaining capacity does not mean the campaign has capacity; the campaign having capacity does not mean the customer has not exhausted their share.

Example:

~~~text
Program P: max 1,000 usages
Code A in P: max 300 usages
Code B in P: max 700 usages
Per customer in P: max 1 usage
Per order in group G: max 1 benefit
~~~

A customer who used A cannot use B for another usage if the limit is per customer within P. Checking only `(customer, coupon_code)` misses this rule.

### 2.2. Same display code does not always mean the same entitlement

A public code can be used by many customers. A personal voucher can be an individual entitlement issued to one person. These two types require appropriate identifiers and limits.

If the system allows multiple equivalent spellings of a code, all must resolve to the same `coupon_id` before counting. Never create separate counters from raw user-entered strings like `SAVE10`, `save10`, or a system-recognized alias.

Conversely, if issuing a new entitlement whose display code is reused per policy, distinguish it by issuance identifier. Never infer entitlement identity from the code string alone.

Case-sensitivity or canonicalization rules must be consistent across code lookup, promotion application, and counting. Never alter canonicalization in one endpoint and let another endpoint interpret a code as a different entitlement.

### 2.3. Customer identity must come from an authoritative source

Never use `customerId`, email, or phone number in the request body as the counting subject merely because the client declares it. For logged-in customers, the server derives the subject from the authenticated session and verified identity links.

An account can change its email while remaining the same subject. If a counter is keyed by a mutable email, changing the email can create an unintended “new customer.”

Distinguish “per account” from “per person.” An account-ID limit only enforces a per-account limit. If the business requires per-person or per-organization enforcement, appropriate identity-linking policies and verification levels are needed; a counter alone cannot resolve real-world identity.

For guest users, decide what scope is enforceable: session, order, verified contact identity, or disallowing that program for guests. Never claim strict “once per person” if enforcement relies only on a clearable cookie.

## 3. Counting model: holding, consuming, and restoring

### 3.1. Three distinct quantities

For each limit scope, let:

- `L`: policy-approved usage limit.
- `H`: total currently held usages, including usages with undetermined external outcomes.
- `C`: total consumed usages still counted against the limit.
- `E`: cumulative historical consumed usages recorded.

Invariants for a hard-limited scope:

~~~text
L >= 0
H >= 0
C >= 0
E >= 0
C <= E
H + C <= L
~~~

To accept a new request needing `d` usages:

~~~text
d > 0
H + C + d <= L
~~~

Checking and incrementing `H` must be an atomic operation. Held usages occupy real capacity, not merely informational metrics.

`E` does not decrease on refunds. Whether `C` decreases depends on the restoration policy. For programs that do not restore consumed usages, `C` typically equals `E`.

Each scope adds only its own contributions. A redemption counting one usage for the program and one usage for the customer does not mean the program consumes two usages; those are two independent checks.

### 3.2. Basic transitions

| Action | Change to H | Change to C | Change to E |
| --- | ---: | ---: | ---: |
| Hold d new usages | +d | 0 | 0 |
| Consume d held usages | -d | +d | +d |
| Release d unconsumed usages | -d | 0 | 0 |
| Restore d consumed usages, if policy permits | 0 | -d | 0 |

Consumption converts held quantity into used quantity without occupying capacity a second time. Never increment `C` while forgetting to decrement `H`.

Hold expiration must never decrement `C`, as that usage never became final consumption. Post-consumption refunds must never decrement `H`, because the hold was already settled.

Transitions must be bound to a specific redemption and take effect only once. Never allow an endpoint to arbitrarily add or subtract totals without a business source record.

### 3.3. A small example

A program with `L = 3`:

~~~text
Initial:                    H=0, C=0, E=0
A holds 1 usage:            H=1, C=0, E=0
B holds 1 usage:            H=2, C=0, E=0
A payment succeeds:         H=1, C=1, E=1
B definite failure:         H=0, C=1, E=1
~~~

If A refunds and the policy does not restore usages, the numbers remain `H=0, C=1, E=1`. If the policy allows restoring once upon meeting conditions, the result can become `H=0, C=0, E=1`.

The two policies yield different available capacity. Never take `E` as an analytics stat and accidentally use it to enforce a net policy, or use `C` to claim a customer has never benefited from the promotion.

## 4. Data and business keys

### 4.1. Records needed for traceability

| Record | Key contents |
| --- | --- |
| Coupon definition | Canonical code identity, program, scope, conditions, policy version |
| Issued entitlement | Personal entitlement, owner, and issuance source, if personal |
| Redemption | Order, subject, coupon, usage count, state, hold and consumption timestamps |
| Redemption scope | Scopes occupied, counting unit, and contribution amount per scope |
| Usage counter | `H`, `C`, `E`, limit, and update version for a scope |
| Usage ledger | Hold, consume, release, and restore effects linked to a redemption |
| Idempotency mapping | Key scope, fingerprint, and created operation |
| Outbox / inbox | Committed work and received events requiring safe reprocessing |

You do not strictly have to create this exact number of tables. What matters is distinguishing coupon identity, issued entitlement, a single redemption instance, and aggregated counters.

Affected scopes should be snapshotted when holding capacity. If configuration changes later, do not re-derive scopes from the active policy and accidentally release the wrong counters.

For example, a redemption record might store:

~~~text
redemption R1:
    tenant = T1
    coupon = A
    program = P
    subject = U1
    order = O1
    benefit_slot = G
    policy_revision = 7
    status = HELD

scope contributions:
    program P, metric ORDER_COUNT        : 1
    coupon A, metric ORDER_COUNT         : 1
    subject U1 in P, metric ORDER_COUNT  : 1
~~~

Revision information explains which rules applied, but should not automatically open a new counter. Renaming a program or publishing revision 8 does not implicitly re-grant usages to all customers.

If a policy genuinely introduces a new limit wave, use an explicit wave identifier and rollover timestamp. Never accidentally reset limits just by editing a description.

### 4.2. Keys to keep separate

**Object keys:** `coupon_id`, `issued_entitlement_id`, `order_id`, `subject_id`.

**Counting scope key:** tenant, scope type, scope target object, and counting unit type. This key must be unique so two requests cannot create two counter rows for the same customer in a program.

**Idempotency key:** tenant, actor, operation type, and request key. It identifies retries of the same request.

**Business intent key:** a server-side order or claim together with the applied benefit slot. It prevents creating multiple redemptions for the same intent even if the caller changes the request key.

For example, if the system allows one benefit in group G per order, the constraint must reflect `(tenant, order, benefit_slot_G)`, not just `(order, coupon_id)`. Blocking only the same code on the same order allows a customer to switch to another code in the same group.

Do not include an `orderVersion` that increments on every cart edit inside a duplicate-prevention key and treat it as enforcing “once per order.” Content versions validate continued eligibility; intent identity must stay stable per policy.

For systems allowing retries after cancellation or expiration, require a controlled workflow to create a new attempt, re-checking schedules and limits. Never resurrect an old redemption or let the client arbitrarily change a field to forge a new intent.

### 4.3. Counters are aggregate data, not full history

Storing only `coupon.used_count = 123` does not tell you who owns those 123 usages, which orders they belong to, which are held, or why the count decreased.

A usage ledger enables reconstructing totals and explaining discrepancies. Each effect has a source identifier, effect kind, scope, delta, and reason.

You can place a unique constraint on valid effects such as `(redemption_id, scope_id, effect_kind)` when each kind appears at most once. However, that constraint does not prevent two different kinds, such as EXPIRE and CANCEL, from both subtracting a hold. State-transition guards must ensure only one terminal branch takes effect.

## 5. State machine and timing of capacity occupation

A simple model:

~~~mermaid
stateDiagram-v2
    [*] --> HELD: Valid hold
    HELD --> PAYMENT_PENDING: Payment started
    HELD --> RELEASED: Canceled before sending payment
    HELD --> EXPIRED: Safe expiration
    HELD --> REDEEMED: Zero-payment order or conditions met
    PAYMENT_PENDING --> REDEEMED: Consumption confirmed
    PAYMENT_PENDING --> RELEASED: Confirmed no remaining effect
    PAYMENT_PENDING --> RECONCILING: Outcome unknown
    RECONCILING --> REDEEMED: Reconciliation succeeded
    RECONCILING --> RELEASED: Reconciliation definitively failed
~~~

This is an example for a consumption milestone tied to order acceptance or payment. Another business domain may need different states.

### 5.1. Which states still occupy capacity?

In this model:

| State | Contributes to H | Contributes to C |
| --- | ---: | ---: |
| HELD | Yes | No |
| PAYMENT_PENDING | Yes | No |
| RECONCILING | Yes | No |
| REDEEMED | No | Yes, per quota policy |
| RELEASED | No | No |
| EXPIRED | No | No |

Restoration after `REDEEMED` requires a separate conditional compensating action. Track it via a restoration record or additional state without deleting redemption history.

Restoration can also differ by scope: a program may return global capacity after a refund while still counting the customer as having used a lifetime welcome offer. Then `C` for the program decreases while `C` for the customer scope does not.

### 5.2. TTL expiration does not always mean returning capacity

If no external payment call has been sent, a worker can transition `HELD` to `EXPIRED` and decrement `H` in the same transaction after verifying the entitlement has not been consumed.

If payment was sent and the outcome is unknown, a timeout does not prove the transaction failed. Releasing `H` now could allocate capacity to another customer, and the old transaction succeeding late would exceed the limit.

Keep capacity occupied in `PAYMENT_PENDING` or `RECONCILING` until sufficiently certain evidence arrives. Even if a job was picked up by a worker, deleting a queue message or setting a cancel flag does not prove it cannot execute late; release must coordinate with that job's lifecycle.

### 5.3. Consumption and release must be mutually exclusive

Suppose a success callback and an expiration worker process R1 concurrently. Both must not read `HELD` and then run:

~~~text
Worker A: H -= 1, C += 1, E += 1
Worker B: H -= 1
~~~

The result can make `H` negative or return already-consumed capacity. Lock the redemption or perform a conditional state transition; the winner persists both the state and counter effects in the same transaction. The loser reads the new state and applies no duplicate effect.

Do not deduplicate solely by event ID. A callback and an expiration worker are two different events yet compete for the same entitlement.

## 6. Preventing limit overruns under concurrent requests

### 6.1. Error-prone check-then-write pattern

A program has `L=100`, `C=99`, and `H=0`. Two different requests run concurrently:

~~~text
A reads 99, concludes 1 usage left
B reads 99, concludes 1 usage left
A creates redemption and increments total to 100
B creates redemption and increments total to 101
~~~

Each request may have a valid idempotency key and not be a replay. The flaw is two separate valid intents competing for a single unit of capacity.

The same bug occurs with per-customer limits: two different orders from the same customer concurrently read “never used.” Locking each order individually does not protect the shared resource, which is the customer's limit in the program.

### 6.2. Atomic check and hold

An illustrative SQL pattern for an existing counter row:

~~~sql
UPDATE coupon_usage_counter
SET held_count = held_count + :delta,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND scope_id = :scope_id
  AND :delta > 0
  AND :delta <= limit_count - counted_count - held_count;
~~~

The server computes `delta` from business data. The operation is accepted only when exactly one row is updated. If capacity is insufficient, `H` is not incremented.

This example assumes non-negative counts, valid limits, and numeric types large enough for the arithmetic. Validate numeric input ranges; do not allow negative numbers, decimals, or huge values to create extra capacity or cause integer overflow.

Row locking followed by checking and updating can be used instead of a conditional update. What is mandatory is that the capacity check and hold write are protected together.

### 6.3. Multiple scopes must succeed or fail together

A redemption may hold capacity for the program, code, and customer. If the program hold succeeds but the customer limit fails, the program hold must also roll back.

~~~text
begin transaction
    hold 1 usage on program
    hold 1 usage on coupon code
    hold 1 usage on customer scope
    create redemption and contributions
commit
~~~

If any step fails, commit none of the remaining steps. Never leave orphaned holds from sequential updates in independent transactions.

When locking multiple rows, use a consistent order by scope key. Creating the initial counter row for a customer also requires a unique constraint and contention handling. Never use a “not found then insert” pattern without a constraint, as two rows representing the same customer could inadvertently split the limit.

If inserting a new row hits a conflict, read or retry per database semantics. Never treat a row-creation conflict as evidence that the customer has a fresh limit.

## 7. Flow for holding and consuming usages

### 7.1. Creating a redemption with a hold

The pseudocode below illustrates transaction boundaries. Function names represent responsibilities to implement, not a specific library API.

~~~text
reserveCoupon(actor, orderId, couponText, command, idempotencyKey):
    validateAllowedRequestFields(command)

    begin transaction
        order = lockOrder(orderId)
        authorizeOrderAccess(actor, order)

        coupon = resolveCanonicalCoupon(order.tenantId, couponText)
        requireCouponInAllowedScope(coupon, order)
        subject = resolveTrustedSubject(actor, order)

        fingerprint = canonicalFingerprint(orderId, coupon.id, command)
        previous = findIdempotency(
            tenant = order.tenantId,
            subject = subject.id,
            action = "RESERVE_COUPON",
            key = idempotencyKey
        )

        if previous exists:
            requireSameFingerprint(previous, fingerprint)
            authorizeReadOfOperation(actor, previous)
            commit
            return currentResult(previous)

        existing = findClaimForSameOrderBenefitSlot(order, coupon)
        if existing exists:
            authorizeReadOfOperation(actor, existing)
            saveIdempotencyMapping(idempotencyKey, fingerprint, existing)
            commit
            return currentResult(existing)

        policy = lockApplicableCouponPolicy(coupon)
        requireExpectedOrderVersion(command, order)
        requireEntitlementOwnerIfPersonalCoupon(coupon, subject)

        scopes = deriveStableCounterScopes(policy, subject, order)
        counters = createOrLockCountersInStableOrder(scopes)

        t = authoritativeNow()
        requireCouponStateAndScheduleAllowNewUse(coupon, policy, t)
        requireProductsAndAudienceEligible(order, subject, policy)

        deltas = calculateUsageDeltasOnServer(order, policy, scopes)
        requireAllDeltasValidAndWithinLimits(counters, deltas)

        redemption = insertRedemption(
            subject = subject,
            order = order,
            coupon = coupon,
            policySnapshot = policy,
            scopeContributions = deltas,
            acceptedAt = t,
            expiresAt = calculateBoundedHoldExpiry(t, policy),
            status = HELD
        )

        incrementHeldCounts(counters, deltas)
        appendUsageLedger("HOLD", redemption, deltas)
        saveIdempotencyMapping(idempotencyKey, fingerprint, redemption)
        insertOutbox("COUPON_HELD", redemption.id)
        appendAudit("COUPON_HOLD_ACCEPTED", actor, redemption)

    commit

    return redemption
~~~

Key requirements:

- Policy and limits must not change underneath the transaction undetected.
- Each scope has a server-calculated contribution; do not assume every scope shares a single unit.
- Business key and idempotency constraints must be enforced at the storage layer, not solely by a prior read.
- If two requests with the same key or claim contend, the losing request must not leave behind held capacity when its transaction rolls back.
- Returning a cached result for an old request reflects that operation's status; reading it again does not extend expiration or re-grant an entitlement.
- Never call a payment gateway while holding database locks. Persist the intent or outbox first, then process externally using a stable identifier.

### 7.2. Transitioning from held to consumed

When sufficient evidence arrives per policy:

~~~text
begin transaction
    lock redemption and source counters under uniform lock ordering
    verify event, object, and related transaction

    if redemption is already REDEEMED:
        return existing result; do not modify counters

    if state permits consumption and conditions remain valid:
        for each stored contribution d:
            H -= d
            C += d
            E += d
        persist REDEEMED state
        record ledger and audit
commit
~~~

Transition amounts come from the stored contributions, not recalculated from the current cart. If the order was modified after holding the coupon, verify the version and handle changes through an allowed workflow.

Never merely increment a `used_count` after a callback while leaving the hold active. Also never allow a callback to create a new redemption from an arbitrary order ID without a valid prior entitlement.

If a callback arrives after expiration, apply the defined policy for late or reconciling payments. Authenticated events must still match the exact transaction, amount, order, and redemption; a valid signature does not prove the event belongs to the object being processed.

### 7.3. Canceling or expiring before consumption

A transition from `HELD` to `RELEASED` or `EXPIRED` subtracts the exact held amount from `H` and records a reason. It does not change `C` or `E`.

The operation must verify current state and external job lifecycles. Two different release reasons must still subtract the hold only once.

When using a personal entitlement, releasing the usage does not alter ownership or make an expired entitlement valid again. Capacity, ownership, and time conditions are separate constraints.

## 8. Idempotency does not replace business limits

### 8.1. Two layers of deduplication

| Layer | What does it prevent? | Example |
| --- | --- | --- |
| Request idempotency | A retried request creating multiple operations | Customer clicks twice with the same key |
| Business uniqueness and limits | Different requests creating duplicate benefits or exceeding entitlements | Changing key, switching devices, using an admin API |

A customer can generate two different idempotency keys. If the limit is one usage per customer, the per-subject counter must still block the second attempt.

An event can be redelivered by a provider under a different ID. If it represents an already-consumed transaction, the redemption guard must still prevent incrementing `E` again.

### 8.2. Retry handling conventions

| Subsequent request | Outcome |
| --- | --- |
| Same key, same canonical content | Same operation, current state |
| Same key, different content | Conflict; existing entitlement unchanged |
| New key, same business intent | Return linked operation or reject per contract; do not grant extra |
| New key, different order for same customer at limit | Reject per customer limit |
| Guessable key, caller lacks permission | Must not read or operate on the operation |
| Retry after request-key retention expires | Business keys and limits still prevent overuse |

The fingerprint must rely on canonicalized business fields. Reordering JSON properties should not create new semantics; changing the actual order, contents, or coupon must be detected.

Never reset hold expiration to `now + TTL` on every retry. A hold could be occupied indefinitely if every read or retry extended it.

### 8.3. Do not count by number of messages received

These choices are error-prone:

~~~text
Every payment callback → used_count += 1
Every ORDER_PAID message read → used_count += 1
Every reconciliation job rerun → used_count += 1
~~~

Count by an identified business state transition. A deduplicating inbox supports message handling, but does not replace the binding between the payment transaction and the redemption.

If the payment side retries a command due to a lost response, use a stable business identifier and receiver-side deduplication. Coupon counters must bind to the same redemption rather than creating extra usages for an additional payment attempt.

## 9. Cancellations, refunds, and usage restoration policies

### 9.1. Do not assume “refund decreases used_count”

Policies can vary:

| Policy | After qualifying refund |
| --- | --- |
| Once per subject lifetime | Still counts as used toward subject limit |
| Once per valid completed transaction | Can be restored under published conditions |
| Restore program capacity but not welcome entitlement | Decrement `C` only on permitted scopes |
| Restore only when entire order is canceled | Partial refund does not qualify to return a full usage |

Resetting all counters to 0 after a refund can grant access to the wrong subject or release too much capacity. Compensate the exact amount, exact scopes, and exact original redemption.

### 9.2. Bounding restoration by source

A restoration must specify:

~~~text
source_redemption_id
source_scope_id
quantity_restored
policy_snapshot / restoration_reason
qualifying_business_event
unique_restoration_key
~~~

Total restoration for a contribution must not exceed the consumed amount eligible for restoration. Multiple refund callbacks or multiple support agents must not create additional entitlements from the same source.

If an order consumed one per-order usage, returning one of three items does not automatically equal restoring 1/3 of a usage. When the counting unit is product units, how much is restored must match eligible, not-yet-restored units.

`E` preserves historical usage. A customer may be granted a new valid entitlement per policy, but the past transaction must never be rewritten as “never happened.”

### 9.3. Preventing hold-use-cancel loops

A welcome campaign can be abused if every cancellation reopens unlimited usage. Define what the business limits: active valid transactions, total historical benefits received, or reissue cycles.

Rate limiting only slows the loop. Preventing policy abuse requires restoration rules, source identifiers, and checks for auxiliary benefits that may remain after cancellation, such as free gifts or loyalty points.

Hold requests can also temporarily exhaust capacity. You can cap active holds per subject, bind them to valid orders, and set appropriate timeouts. Do not fix exhaustion by prematurely releasing payments that still have a chance of succeeding.

## 10. Authoritative sources, caches, and limit changes

### 10.1. Choosing where allocation decisions happen

If each service keeps a separate count and syncs later, two places can simultaneously allocate the last usage. For shared hard limits, there must be a sufficiently strong shared arbiter for the relevant scopes.

One approach is a coupon service managing hold, consumption, and release, returning an identified entitlement to checkout. All sales channels and admin tools must go through the same rules.

Caches can display “usages remaining” or reduce lookup load, but allocation decisions must verify against the authoritative source. Eventual analytics counts must never replace exact limit enforcement.

Distributed locks do not solve everything: you must know what happens when lock leases expire, hosts fail over, or an old process continues writing. The chosen mechanism must protect both redemption state and counter effects, not just a code block in one process.

### 10.2. Multiple regions or multiple data stores

If allocating across multiple regions, use a single arbiter or partition quotas by region. With partitioned quotas, total allocated shares must not exceed the global limit; transferring or reclaiming shares must also prevent duplicates and avoid two regions using the same share.

Reading eventually consistent counts and incrementing locally in each region is insufficient to guarantee a global limit is not exceeded.

If scopes reside across different services, do not claim a local transaction made everything atomic. Design a partial-hold protocol, final acceptance checks, and failure compensation, or consolidate arbitration where it can be jointly protected. In this lesson, transaction examples assume counters needing updates can be protected within the same consistency boundary.

### 10.3. Administering usage limits is also a security operation

Raising limits, resetting counters, or restoring usages can grant extra benefits, so they require authorization checks and audit logging.

Useful rules:

- Do not allow tenant A staff to modify tenant B limits or usage counts.
- Do not allow coupon metadata editing APIs to implicitly zero out `H`, `C`, or `E`.
- Editing a policy must not create a fresh customer counter if the limit scope has not changed.
- Reject lowering `L` below `H + C` by default; if business requires otherwise, explicitly model already-granted entitlements and the mechanism to halt new usages.
- Limit changes and new allocations must coordinate via locks or version checks so decisions do not rely on stale configuration.
- Manual data fixes for discrepancies must have a business source or adjustment workflow, never overwriting totals while live transactions are updating.

## 11. Testing logic attack scenarios

### 11.1. Scenario matrix

| Scenario | Observable outcome |
| --- | --- |
| Repeated code validation calls | Does not increment `H`, `C`, or `E` solely from validation |
| Order with three items, per-order counting policy | Consumes one usage, not three |
| Per-product-unit counting policy | Hold quantity computed by server from eligible units |
| Client sends `usageCount` as 0, negative, or huge | Cannot manipulate counter; out-of-contract fields rejected or ignored |
| Limit `L = 0` | No usage allocated; 0 is not treated as unlimited outside policy |
| Code has capacity left, campaign is exhausted | Rejected; leaves no hold on other scopes |
| Customer used code A, switches to B in same campaign | Blocked if customer limit is scoped to campaign |
| Configured equivalent spellings of a code | Same canonical coupon and counter |
| Tampering with `customerId` in body | Does not change the subject charged the usage |
| Changing account email | Does not reset limits bound to stable subject identity |
| Using someone else's personal entitlement | Rejected before allocating or consuming usage |
| Two customers compete for final global usage | Only capacity within the limit is held |
| One customer uses two concurrent orders | Per-customer limit remains protected |
| Two requests concurrently initialize first counter row | Only one row represents the scope |
| Two requests with same idempotency key | One operation and one set of effects |
| Same key with modified content | Conflict; does not transfer entitlement to another order |
| New key for same benefit slot on order | Creates no extra redemption |
| Two codes in same non-stackable group | Does not create two benefits for the same limited slot |
| Duplicate callbacks or different IDs for same redemption | Transitions `H` to `C` and increments `E` exactly once |
| Consumption worker and expiration worker race | One valid branch succeeds; `H` is not decremented twice |
| Payment times out then later succeeds | Usage stays held while ambiguous; no over-allocation from early release |
| Pre-consumption cancellation resent multiple times | `H` decremented once; `C` and `E` unchanged |
| Partial refund under per-order counting policy | Does not automatically restore a fraction of one usage |
| Full refund under non-restoring policy | `C` and `E` still reflect consumed usage |
| Policy-allowed restoration replayed | Each scope compensated at most up to allowed amount |
| Retry after idempotency cache expires | Business keys and counters still prevent overuse |
| Analytics cache shows stale counts | Allocation path still checks authoritative data |
| Editing campaign version or name | Does not open a fresh counter outside policy |
| Lowering limit while holds exist | Does not break entitlements or invariants via unchecked updates |
| Free order with no payment callback | Consumes once at the chosen business milestone |
| Admin API attempts to skip hold or object authorization | Must not create out-of-policy redemptions |

### 11.2. Controlled concurrency testing

Set initial state `L=100`, `C=99`, `H=0`. Have two separate processes race for the remaining usage, each with its own idempotency key.

Coordinate them so they genuinely contend at the check-and-hold point. After both finish, assert:

~~~text
H + C <= 100
Only one new redemption successfully claimed capacity
No orphaned holds on code or customer counters
No two HOLD effects for the same claim
~~~

Next, run the case where the campaign has plenty of capacity left yet the same customer is limited to one usage, across two different orders. This test catches locking only the order while forgetting to lock the customer scope.

Do not rely merely on a random sleep or two sequential calls to declare race safety. Create real contention and inspect the final data state.

### 11.3. State-sequence testing

A valuable sequence:

~~~text
hold usage → start payment → lost response
→ retry → receive success callback → receive duplicate callback
→ partial refund → remaining refund → retry restoration
~~~

After every step, inspect counts, states, contribution quantities, and source locks. Assertions checking only the final count can miss an intermediate phase where the system released capacity early for someone else to take.

## 12. Multi-scope combination example

Suppose:

~~~text
Program P: max 2 usages
Codes A and B belong to P, each with sufficient individual limits
Per customer in P: max 1 usage
Per order: one benefit slot
Per eligible order: 1 usage
No restoration of consumed usages after refund
~~~

| Step | Action | Program H | Program C | Program E |
| --- | --- | ---: | ---: | ---: |
| 1 | U1 holds A for O1 | 1 | 0 | 0 |
| 2 | U1 tries to hold B for O2, blocked by customer limit | 1 | 0 | 0 |
| 3 | U2 holds B for O3 | 2 | 0 | 0 |
| 4 | U3 tries to hold A, blocked by program limit | 2 | 0 | 0 |
| 5 | O1 consumes successfully | 1 | 1 | 1 |
| 6 | O1 callback redelivered | 1 | 1 | 1 |
| 7 | O3 definitively fails, released | 0 | 1 | 1 |
| 8 | U3 sends valid new request and gets hold | 1 | 1 | 1 |
| 9 | O1 refunded under non-restoring policy | 1 | 1 | 1 |

At step 2, even if the system temporarily updated one counter row before detecting the customer limit was exhausted, the entire transaction must roll back. The table reflects committed state, with no leftover holds.

U1 cannot use B after step 9 to gain a new usage. Code B still having capacity does not erase U1's consumption within program P.

If changing to a restoring policy, results must change per permitted scope. Do not alter the example table by zeroing out every number, because `E` is cumulative history and customer entitlement may obey different rules than program capacity.

## 13. Counter reconciliation and investigation

A complete ledger for each scope supports reconstruction:

~~~text
H = sum(HOLD) - sum(CONSUME) - sum(RELEASE)
C = sum(CONSUME) - sum(allowed RESTORE for scope)
E = sum(CONSUME)
~~~

In this model, cancellation and expiration each produce a `RELEASE` effect exactly once. If different effect names are used, the formula must reflect the same semantics and never subtract twice.

Reconciliation must read data at a consistent snapshot. Comparing a freshly modified counter with a previously read ledger can trigger false alerts. Discrepancies must be traceable back to source redemptions and transactions.

Signals worth investigating:

- Negative `H`, or holds persisting longer than allowed lifecycle bounds.
- `C` exceeding `E`, or total restorations exceeding original consumption.
- `H + C` exceeding the limit without a modeled business change.
- Two active entitlements for the same intent or personal entitlement.
- Completed operations still holding capacity without reason.
- Callbacks producing effects with no matching source redemption.
- A policy edit causing eligible customer counts to spike abnormally.

When fixing discrepancies, verify business state and payment systems first, then adjust under locking or version checks, with identification and audit logging. Never overwrite live allocation counters with totals from an eventually consistent reporting store.

## 14. Self-assessment questions

1. Is one usage measured per order, per product, or by another unit, and at which milestone is it consumed?
2. Which scopes simultaneously constrain a single redemption?
3. Where is the counting subject derived from, and does it stay stable across profile edits or alternate code spellings?
4. Do held usages and undetermined payment outcomes occupy quota?
5. Do checks and holds across all scopes succeed or roll back together?
6. Can changing the idempotency key bypass business keys or customer limits?
7. Can duplicate callbacks or consumption-vs-expiration races create extra usages or over-release capacity?
8. Which scopes does an order refund restore, when, and up to what maximum?
9. Can policy or limit edits accidentally reset history?
10. Can `H`, `C`, and `E` for a scope be explained and reconstructed from source records?
