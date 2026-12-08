# Discount expiration: consistent enforcement of promotion validity windows and abuse prevention

## 1. Promotion expiration is a business rule, not a UI effect

A discount code expires at 10:00. The UI hides the code right on time, yet the order confirmation API only checks the `active` flag. The job that flips the flag runs two minutes late, so users still call the API directly to receive the discount after expiration.

Another system checks the code when adding it to the cart, but does not check at confirmation. An attacker keeps the cart for days or replays an old request to continue using the promotion. Conversely, if a promotion hold has already been committed for a payment window, automatically stripping the discount the moment the campaign ends can cause the charged amount to differ from what the user accepted.

*Discount expiration* is the rule determining when a promotion may still be granted, reserved, applied, or further processed. A secure design must specify the time boundary, clock source, decision point, and state of the benefit.

In business logic security, the objective is to prevent using codes outside their validity window, extending benefits via retries or holds, while still honoring validly created commitments. Time rules must be combined with object-level authorization, transactions, idempotency, budgets, and the order state machine.

## 2. Distinguishing the relevant deadlines

A single transaction may be governed by multiple business clocks:

| Deadline | Question answered |
|---|---|
| Campaign window | Until when can the promotion be granted or newly used? |
| Personal code expiration | Until when can the recipient use the issued code? |
| Quote expiration | Until when can the calculated pricing result be accepted? |
| Promotion hold expiration | Until when are the reserved benefit and budget guaranteed? |
| Order payment deadline | How long may a confirmed order wait for payment? |
| Access permission validity | Is the current actor still authorized to operate on that order or account? |

Do not use a single generic `expires_at` field and let each endpoint interpret it differently. An unexpired code does not prove the quote is unexpired; an unexpired reservation does not grant someone else permission to use it; an expired campaign does not retroactively alter the price of an already-finalized order.

If both a personal code and a campaign limit when new uses may be granted, the valid range is typically the intersection of their respective intervals:

```text
effective_start = max(campaign_start, personal_code_start)
effective_end   = min(campaign_end, personal_code_end)
```

This models conditions that must all be satisfied together. If a product has an independent benefit permitted to outlive the original campaign, model it as a separate commitment rather than arbitrarily changing `min` to `max`.

## 3. Defining unambiguous time intervals

### 3.1. Use half-open intervals (closed start, open end)

An easily verifiable convention is:

```text
starts_at <= decision_time < ends_at
```

The promotion is valid at the exact `starts_at`, and invalid at the exact `ends_at`. This interval is commonly written `[starts_at, ends_at)`.

Example of a campaign open from 09:00 until before 10:00 Vietnam time:

| Decision timestamp | Allowed for new use? |
|---|---|
| 08:59:59.999 | No, not started yet |
| 09:00:00.000 | Yes, if other conditions hold |
| 09:59:59.999 | Yes, if other conditions hold |
| 10:00:00.000 | No, expired |

Do not use "23:59:59" to represent the end of a day when the system operates at millisecond or higher precision. That creates an omitted gap and divergent behavior across components.

### 3.2. Expiration dates require a time zone

If configuration states "valid through 22/11/2026 Vietnam time", the exclusive end boundary can be expressed as:

```text
2026-11-23T00:00:00+07:00
        equivalent to
2026-11-22T17:00:00Z
```

The backend should store comparable absolute instants—typically in UTC—while retaining the business time zone or configuration metadata needed to explain the schedule.

Do not parse a timezone-less date using each machine's default time zone. Two servers with different time zones could grant the promotion at different expiration times.

In regions observing daylight saving time, a local hour may not exist or may occur twice. The configuration flow must resolve those cases explicitly rather than implicitly picking an arbitrary offset. A "two calendar days" duration is also not necessarily a fixed number of hours across all time zones.

### 3.3. Validate configuration upon creation

Basic requirements include:

- Start time must be strictly before end time.
- Time zone and date interpretation rules must be defined.
- Timestamp precision across API, application, and database must be sufficient and consistent.
- Personal code expiration must not accidentally extend the campaign's limit.
- Missing values must have explicitly defined semantics; never silently treat an empty string or parse error as "never expires".

Permission to modify campaign schedules is a business administrative permission. Shopping clients must never submit new expiration timestamps.

## 4. Choosing the decision point and time source

### 4.1. "Submitted before expiration" is not sufficient proof

A user clicks at 09:59:59, yet the request reaches the backend after 10:00. The system must define whether eligibility is judged at click time, ingress time, or reservation/confirmation decision time.

An easily controllable choice is using the authoritative backend decision time. Never use `client_time`, timestamps in local storage, or arbitrary headers to decide whether a code is unexpired.

If the product accepts ingress time at a trusted gateway, durably record that timestamp, bind it to the verified request, and bound processing delay. Never turn any caller-declared timestamp into proof of arriving before expiration.

Messages queued before expiration but processed after expiration need a similar policy. Retries must never carry forward an old timestamp to remain treated as a valid new request indefinitely.

### 4.2. The clock must be authoritative

Choose a single time source for validity decisions—for instance, the database clock during the reservation operation. Application servers may use local clocks for display or alerts, but must never arbitrarily extend benefits when diverging from the authoritative source.

Maintain clock synchronization, monitor skew, and handle time-source failures by design. Never secretly add a grace tolerance in individual services out of fear of clock skew; if a grace period exists, it is a business policy that must be defined and persistable.

Monotonic clocks are useful for measuring wait durations within a single process, but cannot replace durably stored UTC timestamps for a campaign spanning multiple machines and restarts.

### 4.3. Predicate illustration in Java

The function below expresses only the time-window check. `decisionTime` must come from the chosen trusted source, never from the buyer's payload.

```java
import java.time.Instant;
import java.util.Objects;

public final class DiscountWindow {
    public static boolean allowsNewUse(
        Instant startsAt,
        Instant endsAt,
        Instant decisionTime
    ) {
        Objects.requireNonNull(startsAt);
        Objects.requireNonNull(endsAt);
        Objects.requireNonNull(decisionTime);

        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("Invalid discount window");
        }

        return !decisionTime.isBefore(startsAt)
            && decisionTime.isBefore(endsAt);
    }
}
```

This function does not check authorization, budget, state, reservations, or data contention. Checking in Java before a transaction and then performing an unguarded database write can still let requests slip past expiration or exceed quotas.

## 5. Two expiration policies to distinguish

### 5.1. Policy accepting use only within the campaign window

Under this policy, order confirmation using the promotion must occur before `campaign_end`. Adding the code to a cart or viewing a quote earlier creates no right to use it after expiration.

If short holds protect budget, confirmation must still satisfy both hold expiration and the campaign window. Hold expiration may be capped so it does not exceed the campaign end boundary.

When expiration occurs before confirmation, the backend recalculates or returns a new quote per the product flow. Never automatically increase the payment charge without handling user acceptance of the new terms per policy.

### 5.2. Policy guaranteeing reserved benefits

Under this policy, a valid reservation created before expiration may be used to confirm an order for a short period after the campaign ends.

Example:

```text
Campaign ends:             10:00:00
Reservation granted at:    09:59:58
Reservation TTL:           5 minutes
Absolute grace limit:      campaign_end + 10 minutes

reservation_end = min(09:59:58 + 5 minutes, 10:00:00 + 10 minutes)
                = 10:04:58
```

Such a reservation may allow confirmation at 10:02 under policy, even though no new reservations may be granted then. At exact 10:04:58, the reservation expires under the open-end convention.

This guaranteed window must be issued by the backend, bound to the exact subject, and hold corresponding budget. A discount line in a cart is not a reservation.

### 5.3. Do not mix the two policies across endpoints

If the quoting endpoint uses the reservation-guarantee policy while the confirmation endpoint always requires the campaign to remain within its window, users may lose commitments they were just granted.

Conversely, if the UI merely displays reference pricing while the backend treats any old cart as a guaranteed reservation, attackers can lock in discounted prices indefinitely.

Quotes, reservations, order confirmation, and displayed notices must share the same policy and version. Never infer post-expiration usage rights solely from a valid signature or a `discount_amount` stored on the client.

## 6. State model for reservation and redemption

### 6.1. Separating campaign status from time

A campaign may have administrative states such as `ENABLED`, `SUSPENDED`, or `CLOSED`. Eligibility for new grants usually combines an allowed status with the time window and other conditions.

Do not let `ENABLED` status replace time checks. An unexecuted background job must not extend validity. Likewise, reaching the start time does not mean a suspended campaign becomes usable.

### 6.2. Reservation model in this lesson

Example workflow:

```text
HELD -> REDEEMED
HELD -> RELEASED
HELD -> EXPIRED
```

Meaning:

- `HELD`: use or budget is reserved, not yet confirmed as an order.
- `REDEEMED`: order confirmed with that benefit in a transaction; order price is locked.
- `RELEASED`: hold intentionally cancelled before confirmation.
- `EXPIRED`: deadline elapsed without confirmation.

In this model, promotion consumption happens at order confirmation, before issuing the external payment command. Thereafter payment status belongs to the order lifecycle, no longer a `HELD` reservation waiting on TTL expiration.

If the system instead consumes only upon payment success, a different reservation state machine and unknown-outcome handling are required. Do not copy this model's `HELD` expiration reclamation directly into a flow that has already sent money out with an unknown result.

### 6.3. Data to retain

| Component | Core data |
|---|---|
| Campaign/code | Tenant, status, time window, policy version, revocation rules |
| Reservation | ID, campaign, beneficiary, checkout attempt, state, grant and expiration timestamps |
| Price binding | Snapshot or content fingerprint, reserved amount and currency, conditions to re-verify |
| Quotas | Reserved and consumed uses and budget per campaign/user scope |
| Redemption | Link between order and reservation, single-effect constraint, decision timestamp |
| Audit | Grant, confirmation, rejection, expiration, release, and benefit adjustments |

IDs must bind to the exact tenant and beneficiary. Knowing a reservation ID does not authorize applying it to another order or another account.

## 7. Granting reservations in transactions with authoritative time

### 7.1. Check-then-write is insufficient

If the backend checks a code at 09:59:59, waits on a lock or slow processing, and writes at 10:00:05, the outcome depends on the decision point the product chose. Never assert a transaction is valid at commit merely because it once read the code as unexpired.

In PostgreSQL, `CURRENT_TIMESTAMP` is the transaction start time; `statement_timestamp()` is the statement start time. Both may precede a long lock wait.

If real time after acquiring required locks is desired, `clock_timestamp()` can be read at that point and defined as the decision time. That does not mean every policy must use that function; what matters is that time semantics match requirements.

### 7.2. Illustrative SQL flow

Assume a schema with `discount_campaigns` tracking uses and budget, alongside a reservation table. `verified_*` and `server_*` values are already backend-verified. Named parameters are bound with appropriate types; never concatenate SQL strings from requests.

```sql
BEGIN;

SELECT id, starts_at, ends_at, policy_version, revocation_epoch
FROM discount_campaigns
WHERE tenant_id = :verified_tenant_id
  AND id = :verified_campaign_id
FOR UPDATE;

-- If per-user quotas or personal codes exist, fetch and lock required
-- rows in a consistent order before deciding.

SELECT clock_timestamp() AS decision_time;

-- :server_decision_time is the trusted result from the step above.
-- Never populate this value from a client-supplied timestamp.

UPDATE discount_campaigns
SET reserved_uses = reserved_uses + 1,
    reserved_budget_minor = reserved_budget_minor + :server_discount_minor
WHERE tenant_id = :verified_tenant_id
  AND id = :verified_campaign_id
  AND status = 'ENABLED'
  AND starts_at <= :server_decision_time
  AND :server_decision_time < ends_at
  AND reserved_uses + redeemed_uses < max_uses
  AND :server_discount_minor
      <= budget_minor - reserved_budget_minor - redeemed_budget_minor
RETURNING policy_version, revocation_epoch;

-- Backend must verify exactly one row was updated; otherwise ROLLBACK and abort.
-- Then insert the reservation with server-computed deadline and binding data.
-- Persist required idempotency, audit, and outbox within the same consistency mechanism.

COMMIT;
```

This is a fragment of the flow, not a complete schema or implementation. Personal codes, authorization, non-negative amounts, arithmetic bounds, deduplication, and other quotas must still be checked. Policies using `NULL` to represent unlimited caps also require explicit conditions; the example assumes all limits have values.

The example's time-acceptance point is when `server_decision_time` is read after acquiring necessary locks. It does not promise that new grants remain valid until commit. If a product chooses a different point, adjust the protocol to match rather than merely renaming the timestamp field.

### 7.3. All write paths must uphold the invariant

Direct APIs, mobile apps, webhooks, imports, and background jobs must not use inconsistent time conditions. An accurate UTC check in a controller does not protect a write path that bypasses the controller.

Uncreated quota rows must also handle row creation with deduplication and appropriate locking. One cannot lock a non-existent row and assume two requests will not each create separate quota records.

Keep transactions short; never call slow payment services while holding budget locks. Outbound commands should be coordinated after internal state is durably persisted per design.

## 8. Confirmation and expiration reclamation must not both win

### 8.1. Order confirmation

The confirmation flow must re-verify:

- Actor still has permission on the buyer, cart, and reservation.
- Reservation matches tenant, checkout attempt, and permitted pricing contents.
- Status is still `HELD` and `reservation_end` has not elapsed at the decision point.
- Expiration policy is satisfied: still within campaign window or allowed to use a post-window guaranteed reservation.
- No mandatory revocation or other condition invalidated the benefit.
- Order is created from the exact snapshot and quota consumption transition is recorded consistently.

Within the same transaction, transition `HELD -> REDEEMED`, insert a unique redemption, finalize the order, and update related counters. If order creation fails, rollback must not leave the reservation half-consumed.

### 8.2. Expiration reclamation job

The job must only release a reservation that is still `HELD` and expired according to the authoritative time source. State transition and returning held budget must belong to the same transaction or equivalent consistency mechanism.

Two workers discovering the same expired reservation must not both decrement counters. Only the worker that actually performs the state transition may release the corresponding hold; use locking, conditional updates, or appropriate effective locks.

Confirmation and reclamation flows must coordinate on the same data and same lock order. Outcomes must never contain both a discounted order and returned budget as if the promotion were unused.

### 8.3. Expiration does not depend on jobs running on time

If a reservation is past its deadline yet the job has not flipped `HELD` to `EXPIRED`, the confirmation endpoint must still reject it via the time check.

A delayed job may leave budget held longer than necessary, reducing capacity for new grants. That is a reclamation and availability issue; do not "fix" it by letting expired reservations confirm or skipping counters.

On-demand reclamation during new grants can be used if safely designed, while still updating state and counters exactly once.

### 8.4. Race illustration

```text
Reservation R expires at 10:04:58.

Flow A: wants to confirm R.
Flow B: wants to reclaim R due to expiration.

Both must follow the defined locking protocol and decision time.

If A confirms validly and commits first:
  R = REDEEMED; B does not release it as a HELD reservation.

If B transitions to EXPIRED validly and commits first:
  A does not confirm R; does not create an order using a reclaimed benefit.
```

Do not inspect only the final amount. Reconcile reservation state, redemption, order, and budget after commit.

## 9. Preventing benefit extension via retries and holds

### 9.1. Retries must not create a new deadline

If a reservation-creation request committed but the response was lost, retrying with the same idempotency key must return the same reservation and the same deadline. Never recompute `expires_at = now + TTL` on each read or retry.

The initial grant timestamp must remain stable. If legitimate extension exists, it is an explicit action with conditions, limits, and auditing—not a side effect of reopening the cart.

Same key with a different cart, buyer, or business payload must be handled per the conflict contract. An idempotency key does not replace authorization to read results or use codes.

### 9.2. Rotating keys must not unlock extra benefits

Attackers may rotate keys continuously to create many reservations, exhausting budget before campaign close or locking a single-use code across parallel checkouts.

Enforce properly scoped business limits, such as active holds per buyer, campaign, and server-managed checkout attempt. Unique constraints and quotas must reflect that scope; an arbitrary client key is not a new economic identity.

With multi-version carts, replacing a reservation must release or transfer the benefit under control. Never let each cart version increment spawn an independent quota outside product intent.

### 9.3. Never reuse stale tokens

A signed token proves the system issued its contents, yet still requires checking user, purpose, expiration, and used/revoked status.

Never accept a token past expiration merely because the signature is valid. Never let an old timestamp inside a token turn into a right to create a new reservation after the grant window closes.

If a token represents a guaranteed reservation, it must link to the corresponding entitlement state and limits. A token does not by itself reserve budget or stop two concurrent requests from using the same benefit.

## 10. Distinguishing natural expiration, suspension, and revocation

### 10.1. Natural expiration

Natural expiration typically blocks new grants. Whether already-issued reservations continue to be accepted depends on the chosen policy.

Do not alter the snapshot or amounts of an already-confirmed order simply because campaign time elapsed. Eligibility to grant a benefit and the lifecycle of a finalized transaction are two separate concerns.

### 10.2. Suspending new grants

Suspension may block only new reservations while honoring already-issued commitments. If the product intends to block pending confirmations as well, document that scope explicitly.

Resuming a campaign must not automatically extend `ends_at` or reservation deadlines. Schedule extensions require an authorized, versioned, and audited change.

### 10.3. Mandatory revocation

Upon discovering mispriced configuration or abuse, the product may have a mechanism to revoke unconfirmed reservations. One implementation stores a revocation generation, such as `revocation_epoch`, on the campaign and on reservations at grant time.

At confirmation, match generations per policy. On revocation, increment the generation or create a corresponding invalidation state synchronized with the confirmation flow. This is solely a versioning mechanism; it does not automatically edit or refund already-created orders.

Do not apply "version bumps" indiscriminately: updating display copy may not require invalidating holds, whereas a security revocation does. Distinguish routine edits from benefit-invalidating changes.

### 10.4. Pricing contents changed

If a user changes items, quantities, or pricing-affecting context, an old reservation may be reused only if policy permits and contents remain within commitment bounds. Otherwise, recalculate and grant appropriate benefits if still eligible.

Never let a pre-expiration hold become a right to apply the same discount to a different cart after expiration. Fingerprints or versions must be verified from backend data, not just a client-declared hash.

## 11. Payment, cancellation, and refunds after campaign end

### 11.1. Confirmed orders retain their financial contents

In this lesson's model, a reservation becomes `REDEEMED` upon order confirmation. Subsequent payment commands use the order's locked amount and currency, rather than recalculating promotions against current campaign time.

Orders still have their own payment deadline. If payment arrives late after order cancellation, a state machine must handle out-of-window outcomes rather than reviving codes or arbitrarily modifying order totals.

### 11.2. Timeouts do not prove a promotion went unused

A timed-out payment API call may have succeeded externally. Do not release uses or budget solely on an HTTP error until the order and monetary outcome are verified.

In this model, the reservation expiration job must never touch `REDEEMED`. If benefits must be returned upon order cancellation, that is a dedicated reversal or adjustment operation with conditions and single-effect enforcement.

If the system keeps `HELD` while sending money externally, add protection for unknown outcomes before reclaiming. Never rely solely on TTL to return budget while a transaction may still succeed.

### 11.3. Whether to restore codes after cancellation is a separate policy

Order cancellation does not necessarily restore all usage types. Some products return budget yet do not re-enable personal codes, or restore them only while the campaign remains open.

If restoring benefits after campaign expiration, decide whether that restores within the old window or issues a new entitlement with a new deadline. Never alter the original code's `ends_at` for everyone just to handle an individual case.

Record adjustments linked to the original order and redemption; deduplicate across repeated cancellation or refund events.

### 11.4. Refunds are based on the original transaction

Campaign expiration does not remove the obligation to calculate refunds from actual captured amounts and refund policy. Never use current undiscounted prices to over-refund, nor reject all refunds merely because a code has expired.

If a partial refund changes promotion eligibility, apply the defined adjustment rule and preserve original history and allocations. Never silently re-run current promotion policy against old orders.

## 12. Auditing, errors, and logic attack testing

### 12.1. Time evidence to retain

To explain a near-boundary decision, store or reference:

- Campaign, personal code, beneficiary, tenant, and business scope.
- Effective start, end boundaries, and policy version.
- Decision timestamp along with the chosen authoritative source.
- Reservation grant and expiration timestamps, plus grace rules if any.
- Related snapshot, checkout attempt, order, redemption, and idempotency records.
- Rejection, release, or revocation reasons and relevant versions.

Do not log only "coupon expired" without comparison timestamps. Nor log authentication tokens or full payment details merely for log completeness.

User-facing responses may prompt confirming a new quote or trying another code. Never reveal another user's personal code or reservation merely because an ID was guessed.

### 12.2. Time and authorization test matrix

| Scenario | Outcome to prove |
|---|---|
| Before start, at start, just before end, at end | Matches `[start, end)` convention |
| Configured by local calendar date | Converts end-of-day boundary accurately to absolute instant |
| Client adjusts clock or sends old timestamp | Does not extend validity |
| Server has a different display time zone | Does not alter authoritative grant timestamp |
| Transaction opens before end but waits on lock past end | Decides accurately per chosen source and time point |
| Campaign closing job runs late | API still blocks new grants after expiration |
| Reservation reclamation job has not run | Expired reservation cannot confirm past deadline |
| Personal code expires earlier than campaign | Applies intersection of time conditions accurately |
| Another user's or tenant's reservation | Blocked by authorization and scope checks |
| Validly signed token that is expired or used | Grants no new benefit |

### 12.3. Reservation and state test matrix

| Scenario | Outcome to prove |
|---|---|
| Hold granted before end, confirmed after end | Follows chosen policy consistently across endpoints |
| Retries or reopening cart repeatedly | Never shifts deadline forward |
| Rotating keys to hold multiple benefits | Does not exceed quotas or active limits |
| Changing cart contents after expiration | Reservation cannot be used for out-of-commitment contents |
| Suspending or revoking campaign | Affects exact defined scope and versions |
| Two workers concurrently reclaim one reservation | Budget released at most once |
| Confirmation racing with reclamation | Never both uses promotion and returns budget |
| Order creation fails after reservation transition | Rollback leaves no partial effect |
| Duplicate cancellation or refund arrivals | Never restores uses/budget multiple times |
| Unknown payment outcome | Never blindly releases consumed benefits |

### 12.4. Testing with controllable clocks and lock contention

At the time-function layer, use controllable instants or a `Clock` to test near boundaries. Never depend on wall-clock time and wait for campaign hours to run tests.

At the transaction layer, use two connections and synchronization points to reproduce lock waits, confirmation, reclamation, and retries. Changing only the application clock cannot test a decision anchored to database time.

After each case, inspect reservation, redemption, order, budget/usage counters, audit logs, and related messages. A right HTTP status code alone does not prove final data integrity.

Key properties:

```text
Successful new grant -> satisfied window and conditions at decision point.

Successful confirmation -> held a valid benefit per issued policy.

Single reservation -> never both REDEEMED and released as HELD.

Retry of same action -> identical effects, no added time window.

Budgets and uses -> limits never exceeded by concurrent requests.

Campaign expiration -> never silently alters finalized order contents.
```

## 13. Decisions to lock down during implementation

- How are start/end boundaries and business time zones interpreted?
- Is the decision point at ingress, reservation, order confirmation, or payment?
- Which clock source is authoritative, including when transactions wait on locks?
- Are post-expiration reservations guaranteed, or is confirmation allowed only within the campaign window?
- Is the deadline granted once, or is there an explicit extension flow with limits?
- How do expiration, suspension, revocation, and content edits differ in impact?
- Do confirmation, reclamation, cancellation, and retries update benefits exactly once?
- When monetary outcome is unknown, which state machine holds and verifies the benefit?

A secure expiration policy must block on time, honor valid commitments, and reclaim unused rights accurately. When time, authorization, state, and financial effects are all verified together, users cannot stretch promotions by keeping stale carts, manipulating timestamps, or replaying requests.
