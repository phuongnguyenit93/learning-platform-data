# Duplicate redemption race — Preventing the same benefit from being redeemed multiple times

A single-use voucher can still discount two orders if two requests both read the "unused" state before either request marks it as used. Both requests may be properly authenticated, belong to the same valid customer, and pass every format check. The vulnerability lies in how the application coordinates decisions and state changes under concurrent processing.

Within the **Race Conditions** chapter, this lesson focuses on the duplicate redemption race: a race that allows the same benefit to be redeemed or used multiple times against policy. The example uses a single-use discount voucher, though the same analysis applies to reward points, gifts, tickets, promo codes, and reward entitlements.

The goal is to protect business invariants with state machines, object-level permissions, transactions, conditional updates, and idempotency. Request rate limiting can assist operations, but does not replace the rule "a second benefit must never be generated".

## 1. Identify precisely what may only be redeemed once

Not every promo code has the same semantics. Before choosing a key or unique constraint, identify the unit of benefit.

| Model | Unit to protect against duplicate use |
|---|---|
| Single-use personal voucher | A single `voucher_instance_id` issued to a recipient |
| Campaign code usable once per customer | Campaign and beneficiary pair scoped to tenant |
| Code usable at most N times across campaign | Shared campaign issuance counter or budget |
| One benefit per order | Order and benefit type per policy |
| Reusable code where each grant is a distinct right | Individual entitlement or grant with its own identity |

A string like `WELCOME` may validly be used by many people. Putting a global unique constraint on that string will break business logic. Conversely, putting a unique constraint only on request ID does not prevent a personal voucher from being spent via two different request IDs.

### Model used in this lesson

Suppose the system issues Lan a personal voucher worth up to 100,000 VND, usable once on an eligible order. Each order in the example may use at most one voucher of this type.

```text
VoucherInstance
  id
  tenant_id
  beneficiary_id
  campaign_id
  state                 // ISSUED, REDEEMED, CANCELLED, EXPIRED
  valid_from
  expires_at
  value
  currency
  redeemed_order_id
  version

Redemption
  id
  tenant_id
  voucher_instance_id
  beneficiary_id
  actor_id
  order_id
  order_revision
  discount_amount
  currency
  committed_at
```

`beneficiary_id` is the benefit recipient; `actor_id` is the command executor. The two values may differ if the system allows acting on behalf of another, but that must be explicitly authorized. The server must not accept an arbitrary `beneficiary_id` from the payload as proof of permission to use the voucher.

A user-entered code string must be mapped to the authoritative benefit within the tenant. If case or whitespace normalization is supported, apply the same rule to lookup, benefit identification, and request fingerprinting. Never let two representations of one code become two different benefits across processing layers.

## 2. The "check-then-use" race

Lan has two draft orders, O-101 and O-102. Two requests A and B both use voucher V-01 with two different idempotency keys.

```text
Initially: V-01 = ISSUED

A reads V-01: unused
B reads V-01: unused

A verifies O-101 is eligible and discounts 100,000 VND
B verifies O-102 is eligible and discounts 100,000 VND

A writes V-01 = REDEEMED
B writes V-01 = REDEEMED

Final state:
  The voucher looks like it was used once if you only check its state.
  Yet two orders received benefits totaling 200,000 VND.
```

Both final writes setting the same `REDEEMED` value does not make the outcome safe. The voucher's final state conceals that two business effects occurred.

Vulnerable processing pattern:

```java
Voucher voucher = vouchers.find(tenantId, voucherId);
if (voucher.state() != ISSUED) {
    throw new VoucherUnavailableException();
}

orders.applyDiscount(orderId, voucher.value());
vouchers.markRedeemed(voucherId, orderId);
```

Adding a transaction without an appropriate coordination mechanism does not necessarily prevent the race. Behavior depends on isolation level, read statements, write statements, and actual data constraints. Do not assume every database automatically turns a "read-then-write" sequence into an exclusive decision.

Reversing the order to "mark used then apply discount" is also insufficient if the two operations commit separately. If applying the discount fails, the voucher may be consumed without the customer receiving the benefit.

## 3. Invariants to verify on committed outcomes

For a single-use voucher model, we can define:

```text
Committed redemptions for a single voucher_instance <= 1.

Each committed redemption must:
  belong to the right tenant and valid beneficiary,
  bind to the accepted order and revision,
  have a server-computed valid discount amount,
  accompany the order change and voucher state within the same commit unit.

A REDEEMED voucher must never return to ISSUED
merely because a request or callback is resent.
```

In this example there is also an invariant that each order uses at most one voucher of this type. That is an independent constraint from each voucher being usable only once.

Checking total granted benefits matters more than checking only the count of successful responses. Two success responses may validly return the same old result when idempotency works. What must be avoided is two discounts or two business redemptions for the same benefit.

### Separate previewing from consuming a benefit

A code-check or estimated-price screen should not be treated as already redeemed. Preview may indicate a voucher is currently eligible, without guaranteeing it remains available when placing the order.

The checkout command must re-check permissions, order eligibility, expiration, and voucher state at the authoritative decision point. If preview actually holds a slot, model the reservation explicitly instead of silently holding the benefit via a session flag.

## 4. State machine for direct redemption

If the voucher, order, and redemption live in the same database, redemption can execute directly in one transaction:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> REDEEMED: Redeem benefit and finalize changes in same transaction
    ISSUED --> CANCELLED: Cancel per permissions and policy
    ISSUED --> EXPIRED: Expire per policy
    REDEEMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

In this model, `REDEEMED` commits together with the redemption and order change. Outside observers must never see an intermediate committed state that marks the voucher without applying the benefit.

### State transition rules

| Transition | Key conditions |
|---|---|
| `ISSUED → REDEEMED` | Valid actor, tenant, beneficiary, order, validity window, and policy; benefit still available |
| `ISSUED → CANCELLED` | Principal or service authorized to cancel; coordinated with concurrent redeem flows |
| `ISSUED → EXPIRED` | Valid time condition and source state |
| `REDEEMED → ISSUED` | Not present in this lesson's default model |

If a refund or order cancellation permits re-issuing the benefit, define a separate command and history. A replacement voucher with a new identity may be issued. Do not simply reset the old state and delete redemption history, because old callbacks or retrying requests could affect a reused benefit.

An expiration batch job is not the sole source of expiration enforcement. A voucher may still carry `ISSUED` state because the job has not run yet; the redeem command must still check validity timestamps.

## 5. Conditional updates create a clear contention point

One way to prevent two requests from consuming the voucher together is to update only when the source state and key conditions still match:

```sql
UPDATE voucher_instance
SET state = 'REDEEMED',
    redeemed_order_id = :order_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :voucher_instance_id
  AND beneficiary_id = :beneficiary_id
  AND state = 'ISSUED'
  AND version = :expected_version
  AND valid_from <= :decision_time
  AND expires_at > :decision_time;
```

Values are passed via parameters. Tenant, beneficiary, and decision time are determined by the server from valid context, not taken verbatim from client-supplied fields.

With two requests targeting the same voucher, only the request satisfying conditions at the write point proceeds. The other request must not drop the state or version predicates to retry with a broader UPDATE.

The application must verify the affected row count:

- Exactly 1 row: won the transition right in the current transaction.
- 0 rows: voucher no longer meets all conditions; do not apply a new benefit.
- More than 1 row when targeting one voucher: query or constraint error; roll back.

A successful UPDATE alone is not enough to report success to the user. If inserting the redemption or updating the order fails afterward, the transaction must roll back the voucher transition too.

### Expiration timing needs concrete semantics

The lesson example chooses the policy: the voucher must still be valid at the redeem decision point after acquiring necessary locks. The transaction may commit shortly after that point.

If a request waited a long time for a lock, do not use a stale timestamp captured before waiting as proof the voucher is still valid. Choose an authoritative time source and understand the semantics of time functions in the database engine used; do not assume every `now` function returns fresh per-statement time.

A request arriving before expiration that fails to win the redeem right does not automatically earn grace past expiration. Validity windows must follow the product contract, not client-declared timestamps.

## 6. Unique constraints protect benefit identity

Voucher state and conditional updates should pair with data constraints expressing the exact invariant:

```sql
UNIQUE (tenant_id, voucher_instance_id)
```

Place this constraint on the redemption table for a single-use voucher model. Business key columns must be non-null; never allow a write path to leave benefit identifiers null and bypass the constraint.

For this lesson's policy of one voucher of this type per order, also add:

```sql
UNIQUE (tenant_id, order_id)
```

If the product supports stacking multiple benefit types, change the key to match policy scope. Do not keep a constraint blocking allowed combinations merely because it is easy to implement.

### Why both state and a ledger are needed

- State shows whether the benefit is currently usable.
- Conditional update arbitrates requests competing for the same transition.
- Redemption provides business evidence of the redemption, bound to beneficiary and order.
- Unique constraint prevents another write path from accidentally creating an extra redemption for the same benefit.

Do not merely run `SELECT count(*)` to check no redemption exists before inserting. Two transactions can both see zero. Accepting the record must be protected at the write point with appropriate constraints and transactions.

If a unique violation occurs after updating the voucher or order, roll back the corresponding unit of work. Do not ignore the insert failure and still commit the earlier effects. Likewise, `ON CONFLICT DO NOTHING` does not make the whole workflow safe if the application fails to check the outcome and still applies the discount.

## 7. Idempotency keys do not replace business locks

Idempotency detects resends of **the same command**. Redemption constraints protect **the same benefit** even against different commands.

```text
Request A: key = K-A, voucher = V-01, order = O-101
Request B: key = K-B, voucher = V-01, order = O-102
```

Because the two requests have different keys, request deduplication does not treat them as duplicates. Yet both compete for benefit V-01 and only one request may consume it.

| Scenario | Mechanism required |
|---|---|
| Resending same command due to lost response | Idempotency and command receipt |
| Same voucher but two different idempotency keys | State machine, conditional update or locks, and business uniqueness |
| Two different vouchers on an order allowing only one | Order lock or version and constraint at order scope |
| Multiple vouchers competing for shared campaign budget | Shared quota coordination in an appropriate transaction |
| Benefit issuance events redelivered | Idempotency at the side-effect executor |

### Request receipt scope

A unique key may take the form:

```text
(tenant_id, actor_id, operation, idempotency_key)
```

The receipt stores a payload fingerprint and the committed command outcome. The fingerprint must reflect meaningful inputs such as voucher, order, client-accepted order revision, and operation type.

Do not include current values that change after commit in the fingerprint in place of command inputs. For instance, if the fingerprint is computed from the newly read order revision on every retry, the exact original request may look like a different payload simply because the first attempt updated the order.

Same key with different payload must report a conflict. Another actor's or tenant's key must never be usable to read their outcome.

Claiming the command, updating business state, and saving the successful receipt must coordinate atomically. Merely "checking the key does not exist, doing the work, then saving the key" still creates a race on the idempotency mechanism itself.

## 8. Java example: atomic redemption in one database

The snippet below is architectural illustration code, not a standalone program. Transactions, repositories, and policies are application abstractions, not APIs of a specific framework.

The example locks the order and then the voucher in a consistent order, captures decision time after acquiring locks, and uses a conditional UPDATE as the write-point defense. Correctness requires every related path to follow the same protocol.

```java
RedeemResult redeem(AuthenticatedContext requestContext,
                    RedeemCommand command) {
    commandRules.requireValidShape(command);
    String fingerprint = fingerprints.ofCanonicalCommand(command);

    return tx.required(() -> {
        AuthContext auth = authority.loadCurrentUnderProtocol(requestContext);
        policy.requireRedemptionFeature(auth);

        ReceiptClaim attempt = receipts.claimOrReplay(
            auth.tenantId(), auth.actorId(), Operation.REDEEM_VOUCHER,
            command.idempotencyKey(), fingerprint);

        if (attempt.isReplay()) {
            policy.requireReadResult(auth, attempt.result());
            return attempt.result();
        }

        Order order = orders.lockInTenant(auth.tenantId(), command.orderId())
            .orElseThrow(ResourceUnavailableException::new);
        VoucherInstance voucher = vouchers.lockInTenant(
            auth.tenantId(), command.voucherId())
            .orElseThrow(ResourceUnavailableException::new);

        policy.requireRedeemPermission(auth, voucher, order);
        orderRules.requireExpectedRevision(order, command.expectedOrderRevision());
        orderRules.requireRedeemableState(order);

        Instant decisionTime = decisionClock.nowAfterLocks();
        voucherRules.requireEligible(voucher, order, decisionTime);
        Money discount = pricing.computeAllowedDiscount(voucher, order);
        orderRules.requireValidTotalAfterDiscount(order, discount);

        int claimed = vouchers.redeemIfIssued(
            auth.tenantId(), voucher.id(), voucher.beneficiaryId(),
            voucher.version(), order.id(), decisionTime);
        if (claimed != 1) {
            throw new RedemptionConflictException();
        }

        Redemption redemption = redemptions.insert(
            auth, voucher, order, discount, decisionTime);
        int changed = orders.applyDiscountIfUnchanged(
            auth.tenantId(), order.id(), order.version(),
            redemption.id(), discount);
        if (changed != 1) {
            throw new OrderConflictException();
        }

        audit.recordRedemption(auth, redemption);
        outbox.appendVoucherRedeemed(auth.tenantId(), redemption.id());
        RedeemResult result = RedeemResult.committed(redemption.id(), order.id());
        attempt.complete(result);
        return result;
    });
}
```

### Mandatory contracts behind the example

- `requestContext` comes from trusted authentication. Tenant, actor, and act-on-behalf permissions must never be taken arbitrarily from the payload.
- `claimOrReplay` arbitrates the same request key using constraints and transaction mechanisms supported by the engine. Never catch a unique error and continue in a transaction that is no longer valid.
- The replay branch checks permission to read the current result and returns the old receipt. It does not try to redeem again, nor require the voucher to still be unused.
- Locking queries filter by tenant at the source and use authoritative data. All redeem, order-cancel, voucher-cancel, and re-issuance flows must use compatible lock ordering.
- `requireRedeemPermission` checks permissions on the voucher, beneficiary, and order. Being allowed to edit an order does not automatically grant permission to use someone else's voucher.
- Data computing order eligibility and discount amount must belong to the protected revision. If line items are modified independently without updating the revision or participating in the protocol, locking only the parent row is insufficient.
- `computeAllowedDiscount` calculates from server data, checking currency, minimums, and policy limits; never trust client-declared discount amounts or order prices.
- All changes in the example, including successful receipt, audit, and outbox, live in the same database transaction. Exceptions must roll back everything.
- `loadCurrentUnderProtocol` must satisfy the chosen authorization validity contract. Voucher version does not automatically detect membership or ACL changes elsewhere.

Results may only report success once the transaction has committed. An outbox record written inside the transaction does not yet mean the message has been processed elsewhere.

Locks and versions are used together in the example to make the decision point and write conditions explicit. A design with fewer locks may be chosen if it still proves all relevant invariants, expiration windows, and conditions; never remove locks just to reduce wait times.

## 9. Budgets and shared conditions can also be raced

Preventing one voucher from being used twice does not protect the entire campaign. Two different vouchers can compete for the last slot or remaining budget.

For instance, a campaign has only 100,000 VND budget left, and two different vouchers are each eligible for an 80,000 VND discount. Each voucher is used only once, yet total benefits can still exceed budget if both read the same stale remaining amount.

One approach is allocating budget with a conditional atomic update on a shared coordination record in the same transaction as the redemption:

```sql
UPDATE campaign_budget
SET remaining_amount = remaining_amount - :discount_amount,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND campaign_id = :campaign_id
  AND remaining_amount >= :discount_amount;
```

Amounts must be valid, non-negative, matching currency and accounting units; the statement must also have its affected row count verified. If budget is insufficient, roll back both voucher consumption and order modification per the chosen transaction model.

If policy limits to one use per customer per campaign, you need a constraint or coordination point per beneficiary. If limited to N uses, a single unique constraint may not express it directly. Never run `COUNT` and decide outside the concurrency protocol.

When multiple resources such as order, voucher, budget, and customer limit must be locked, define a consistent ordering for every path. Deadlock retries must restart the unit of work with fresh reads and evaluations.

## 10. When redemption requires external services

A database transaction does not span an independent gift gateway or external points system. You should not hold a DB transaction open during a network call and assume both sides will roll back together on failure.

A lifecycle with reservations may be needed:

```text
ISSUED -> RESERVED -> REDEEMED
              |
              +-> ISSUED, only once verified safe to release
```

Reservations need their own identity:

```text
reservation_id
voucher_instance_id
tenant_id
order_id
generation
state
expires_at
external_operation_id
```

`generation` is a monotonically increasing generation number distinguishing a new reservation from an old one. Every confirm or release must match voucher, reservation, generation, order, and current source state. An old callback must not complete or release a new reservation.

### TTL is insufficient to conclude re-issuance is safe

Consider the scenario:

```text
1. Reservation R1 sends a benefit issuance request externally.
2. Request times out; unknown whether external party issued it.
3. R1 expires its TTL; system reverts voucher to ISSUED.
4. New request creates R2 and redeems successfully.
5. External party confirms R1 actually issued the benefit too.
```

The result is two benefits even if all internal updates verified generations correctly. Blocking the old callback at step 5 does not claw back a gift already issued externally.

Release only on safe grounds, such as certainty the external operation did not execute and cannot execute late, or was canceled under a guaranteed contract. If status is unknown, keep the benefit held and reconcile under a pending-verification state.

Generation tokens only block late effects where the token is actually checked. They do not automatically bind a provider that does not understand or enforce that mechanism.

### Coordinating via stable operation identity

If the external party supports idempotency, use a stable identifier for the same operation and support result lookup. Do not generate a new operation ID on each retry and accidentally request a second gift issuance.

Outbox ensures send intent is not lost after commit, yet the receiver can still receive the same event multiple times. Deduplication constraints keyed by redemption or effect ID are needed wherever points, gifts, or benefits are actually created.

If reliable lookup, deduplication, or cancellation does not exist externally, the application cannot rely solely on internal locks to claim external effects happen once. Choose a conservative workflow such as keeping the reservation, reconciling, or handling manually per policy.

## 11. Retries, order cancellations, and late outcomes

| Failure point | Model handling |
|---|---|
| Error before transaction commits | Roll back incomplete voucher, order, redemption, and receipt; re-evaluate on retry |
| Commit succeeded but response lost | Use same request key to return old result after permission check |
| Same voucher but new request with different key | Check state and business constraints; do not grant extra benefit |
| Unique violation or 0 rows affected | Do not proceed with other effects in the failed transaction |
| Outbox redelivered | Receiver deduplicates by effect identifier |
| External service timed out, unknown outcome | Hold pending state and reconcile; do not auto-release just on timeout |
| Callback for an old reservation | Do not alter new reservation; check whether external effect occurred |

### Canceling an order must not erase redemption traces

Canceling O-101 may require a partial refund or re-issuing a benefit per policy. Do not delete the redemption and pretend the voucher was never used.

Concurrent cancel and redeem commands must have a clear effective ordering. If redeem wins first, cancel handles the redeemed state through the refund workflow. If cancel wins first, redeem sees the order is no longer eligible and must not apply the discount.

If issuing a replacement voucher, re-issuance also needs idempotency keyed to the cancellation source or original redemption. Two refund callbacks must not create two new vouchers.

### Retry only while command meaning remains valid

A command may bind to an order revision, price, or condition the customer confirmed. Never read a newer revision silently and rewrite the command to make it succeed after a conflict. Require re-confirmation if the business contract demands it.

Authorization failures, expired vouchers, or ineligible orders are not transient errors to retry endlessly. Bound duration, retry count, and backoff for genuinely recoverable conflicts.

## 12. Responses and audits must distinguish old results from new effects

A resent request with the same key may return success because the benefit was applied on the first attempt. That differs from the system applying it a second time.

Responses should include a stable redemption ID and link to an order the caller is permitted to view. Do not leak full beneficiary details or another order just to explain where a voucher was used.

For vouchers outside the caller's access scope, errors should avoid confirming who owns a code or which order used it. Non-existent, expired, or unauthorized codes can be grouped according to safe response policy.

Audits supporting investigation should record:

- Tenant, actor, and beneficiary from authenticated context.
- Voucher instance, campaign, order, and relevant revision.
- Redemption ID, reservation ID, or external operation ID if applicable.
- Source state, target state, decision timestamp, and commit outcome.
- Request receipt and appropriate fingerprint or correlation identifier.
- Reason for denial, conflict, replay, or pending reconciliation.

Do not write plaintext secret voucher codes, tokens, or unnecessary payment data into regular logs. Restrict read access to logs capable of linking beneficiaries to order histories.

Success audits can ride in the business transaction. Denied attempts need an appropriate persistence path if the transaction rolled back. Metrics showing many requests on the same voucher help detect anomalies, yet alerts and rate limits are not the sole enforcement preventing duplicate use.

## 13. Testing the race with controlled schedules

Tests must verify stored data and final effects, not merely HTTP success status counts. Use independent connections or transactions, avoiding test frameworks accidentally wrapping all operations in one shared transaction.

### Two different keys, same voucher

```text
Setup:
  V-01 is ISSUED, belongs to valid beneficiary, and is valid.
  O-101, O-102 are each individually eligible.

1. Prepare A using V-01 on O-101 with K-A.
2. Prepare B using V-01 on O-102 with K-B.
3. Synchronize right before the resource contention point, then release both.
4. Wait for both transactions to finish.

Expectation:
  Only one committed redemption for V-01.
  Only one order receives the corresponding discount.
  Voucher links to the winning order.
  No second event or benefit from the losing request.
```

With pessimistic locking, do not place a barrier requiring both requests to hold the same exclusive lock before proceeding: that schedule cannot happen and can hang the test. Place the synchronization point before the lock or explicitly let one request hold the lock while the other waits.

### Same key and lost response

Let A commit successfully, then simulate a lost response. Resend the exact command with the same key. Expect the result to point to the same redemption ID, add no extra discount lines, and deduct no budget a second time. Test another call after the voucher expiration time to confirm the system returns the authorized old receipt instead of attempting a fresh redemption.

### Additional test matrix

| Scenario | Evidence to verify |
|---|---|
| Same key, different voucher or order | Payload conflict; new content not applied |
| Two different vouchers on an order allowing one | No stacking against policy |
| Vouchers with same code string but different grant models | Business key accurately reflects entitlement, does not mix permissions |
| Valid actor, voucher belongs to another tenant or beneficiary | Does not redeem and does not leak unauthorized info |
| Two vouchers racing for last budget | Total granted does not exceed budget |
| Voucher expires while request waits for lock | Result matches published time cutoff, does not use stale timestamp to bypass expiry |
| Order cancel or voucher cancel racing with redeem | Only outcome matching effective ordering exists |
| Voucher update succeeds but redemption insert fails | Neither order nor voucher modified after rollback |
| Unique error or 0 rows affected ignored | Test catches that all effects must still roll back |
| Outbox event redelivered multiple times | Receiver creates only one effect per effect ID |
| Reservation expires while external outcome unknown | Not unjustifiably released as a fresh benefit |
| Confirm or release callback for stale generation | Does not affect new reservation; external effect reconciled |
| Two callbacks refunding same redemption | Does not issue two replacement vouchers |
| Request retried after user permissions revoked | Does not grant new benefit or leak receipt outside current scope |

Useful properties to expand tests:

- For every single-use voucher, at most one committed business redemption exists.
- No committed discount exists without a matching redemption, and vice versa in the direct transaction model.
- Total actual benefits match accepted redemptions, regardless of request retries or event redeliveries.
- Stale callbacks cannot revive or consume a new benefit generation.
- All write paths, including imports, workers, and admin tools, preserve these invariants together.

## 14. Design checklist

- Is the one-time unit an individual voucher, campaign–customer, order, or an individual grant with its own identity?
- Which point actually decides that a request consumes the benefit?
- Are state, expiration, and version checks inside a concurrency-safe write protocol?
- Is there business uniqueness independent of the idempotency key?
- Do voucher, redemption, order, and budget commit or roll back consistently?
- Does the replay branch return authorized old results without re-executing?
- Is previewing confused with actual consumption or reservation?
- Can an external timeout release a benefit while its outcome is unknown?
- Do confirm, release, cancel, and reissue bind to the exact reservation, generation, and business source?
- Do tests verify actual benefit counts and committed history instead of just checking voucher state?

Preventing a duplicate redemption race requires placing the one-time boundary right where the benefit is accepted. When benefit identity, state, unique constraints, transactions, and idempotency accurately mirror policy, parallel valid requests still produce only the permitted number of benefits.
