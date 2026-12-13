# Pause and resume policy: Protecting subscription pause and resume rules

## 1. Pause/resume is an entitlement change, not just a status change

In the **Subscription Rules** chapter, pause means pausing according to a defined policy; resume means continuing from the remaining portion of the entitlement. If the system only flips `status = PAUSED` and then flips it back to `ACTIVE`, it may accidentally grant extra time, erase debt, reset usage quotas, or resurrect a canceled contract.

This lesson falls under **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**: protecting business rules against step skipping, parameter tampering, unauthorized object access, and duplicate requests. The focus areas are business invariants, state machines, object-level authorization, transactions, idempotency, and action-sequence testing.

It is necessary to distinguish behaviors that are often loosely grouped together as "pause":

| Behavior | Service access right | Entitlement duration | Billing / invoicing |
| --- | --- | --- | --- |
| Pause payment collection only | May remain open | May continue elapsing | Follows payment policy |
| Freeze a prepaid plan | Closed during the pause period | Preserves the remaining portion | Does not automatically generate a new purchase |
| Temporary suspension for debt or risk | Closed under administrative conditions | Per contract | Existing obligations may still remain |
| Subscription cancellation | Follows effective cancellation time | Ends per cancellation policy | Remaining obligations handled separately |

For example, among providers, Stripe distinguishes pausing payment collection from pausing a subscription: `pause_collection` keeps the subscription status unchanged and invoices can still be generated. Do not map it directly to the application's "freeze usage entitlement". See [Stripe documentation on pausing payment collection](https://docs.stripe.com/billing/subscriptions/pause-payment).

This lesson uses a **prepaid plan whose entitlement duration is managed internally by the system**. External payment collection integration is analyzed separately; the formulas in the example are not automatically equivalent to how every provider calculates billing.

## 2. Write clear policies before building APIs

### 2.1. Sample policy

The following numbers are design assumptions for illustration, not universal industry standards:

| Question | Policy in the example |
| --- | --- |
| Which plans can be paused? | Prepaid plans that are `ACTIVE`, have remaining paid time, have no debt, and have no administrative lock |
| When does pause take effect? | Immediately when accepted by the server within a transaction |
| Service access while paused? | Rejects new paid usage operations |
| Plan duration while paused? | Freezes the unused portion of duration |
| Number of pause episodes? | Maximum 2 episodes per contract policy year |
| Maximum per episode? | 14 days, calculated as a fixed duration |
| Total pause time? | Maximum 21 days within the same policy year |
| Gap between episodes? | At least 24 hours from the most recent resume |
| At the deadline? | Auto-resumes at the deadline; does not wait for a job to take effect |
| Does usage quota reset? | No; pause/resume does not create a new entitlement period |
| Debt, risk locks, and cancellation? | Not cleared by resume |
| Trials or special promotions? | Not supported in the example, unless governed by a dedicated policy |
| Pending scheduled cancellation? | Do not accept a new pause when a cancellation is scheduled |

A "policy year" has a stable identifier and start/end boundaries tied to the contract. It must not be recalculated merely because of a plan change, an entitlement expiration extension, or a resume call.

An episode crossing a year boundary is bound to the bucket selected when it started. The budget reserved for it stays in that bucket until settlement; crossing into the new year does not open an overlapping pause episode.

### 2.2. User-proposed data vs. server-decided data

The client may propose a pause duration and submit a reason. The server decides:

- The tenant and the principal authorized for the subscription.
- The policy version, remaining episode count, and remaining budget.
- `pause_started_at`, `pause_deadline`, and the frozen duration.
- Payment status, administrative status, and actual service access rights.
- The entitlement expiration after resume.

Never accept `remaining_seconds`, `new_paid_until`, `pause_count`, `payment_status`, or `approved=true` directly from self-service APIs.

If the proposed duration exceeds the limit, the example explicitly rejects it. A product may choose to cap it automatically, but must return the actual deadline so the user knows what was accepted.

## 3. Preserving remaining time

### 3.1. Formula for one pause episode

Let:

- `E`: existing entitlement expiration before the pause.
- `P`: time when the pause takes effect.
- `D`: auto-resume deadline.
- `T`: time when the server evaluates the resume request or processes the due transition.
- `R`: remaining paid duration being frozen.

Conditions for accepting a pause:

~~~text
P < E
P < D
R = E - P
~~~

The pause interval has the half-open form `[P, effective_resume_at)`. The endpoint is not included in the pause interval:

~~~text
effective_resume_at = min(T, D)
new_paid_until = effective_resume_at + R
actual_paused_duration = effective_resume_at - P
~~~

This formula applies only to an **open pause episode**, with `T >= P`. It is not a calculation to be repeated on every resume request.

### 3.2. Concrete example

The plan expires at `2026-11-30T00:00:00Z`. The pause starts at `2026-11-20T00:00:00Z`, so 10 paid days remain. The pause deadline is `2026-12-04T00:00:00Z`, corresponding to 14 days.

| Scenario | Effective resume time | Entitlement expiration after resume |
| --- | --- | --- |
| Early resume on Nov 25 | 2026-11-25T00:00:00Z | 2026-12-05T00:00:00Z |
| Auto-resume exactly at deadline | 2026-12-04T00:00:00Z | 2026-12-14T00:00:00Z |
| Job runs late on Dec 06 | Still 2026-12-04T00:00:00Z | Still 2026-12-14T00:00:00Z |

If the job runs late on Dec 06 and computes `now + 10 days`, the system grants 2 extra days outside policy. Processing time and effective time must be stored separately.

If no job runs at all, the access-check path must still compute or materialize the due transition before deciding. A request on Dec 15 in the auto-resume branch must see that the plan's entitlement has expired and must not grant the 10 days again.

### 3.3. Avoiding confusion between old expiration and an ended contract

During a valid pause, `E` is a snapshot used to compute `R`; it is no longer a standalone condition to conclude that the plan has run out of time. In the example, a resume on Dec 02 can still be valid even though the old expiration was Nov 30.

This differs from an effective `CANCELED` or `EXPIRED` state. Terminal states must never be resumed.

If a contract has an absolute end timestamp `contract_end_at`, that boundary is a separate constraint and does not automatically shift with a pause. The product must specify how remaining duration at that boundary is handled. Do not blindly apply an unconditional freeze model to contracts with a hard end date.

### 3.4. Authoritative time and precision

Use normalized timestamps and the server's clock source. Align precision across the DB, application, and tests; do not let rounding on each pause/resume create extra time.

The example uses one day equal to 86,400 seconds. If the policy uses calendar days, the timezone and specific rules must be defined explicitly rather than silently substituting a fixed duration.

## 4. Business invariants

### 4.1. Authorization and lifecycle

1. Only a principal authorized to manage subscriptions in the right tenant may pause/resume.
2. At any given time, a subscription has at most one open pause episode.
3. Only permitted source states may transition.
4. Resume does not clear debt, risk locks, scheduled cancellations, or revocation decisions.
5. A canceled/expired subscription must not be revived by old commands or webhooks.
6. Freezing time does not mean granting additional features, seats, or quotas.

### 4.2. Entitlement conservation

In a model without additional purchases, refunds, or adjustments:

~~~text
total paid duration
= duration consumed while plan is active
+ remaining paid duration
~~~

Pause time does not reduce the remaining portion, nor does it create a new bonus. The total calendar span over which the customer holds the contract may increase; the total paid usage duration does not increase on its own.

A resume closes the pause episode exactly once and applies `R` exactly once. Do not both shift the entitlement deadline and issue compensatory credits for the same period if the policy promises only one benefit.

### 4.3. Pause budget

Within a policy-year bucket:

~~~text
0 <= settled_paused_duration
0 <= reserved_paused_duration

settled_paused_duration + reserved_paused_duration <= 21 days
successful_pause_count <= 2
~~~

When opening a pause episode with accepted maximum length `D - P`:

- Increment the successful episode count once.
- Reserve the entire `D - P` in the reserved budget.
- Do not open the episode if the budget is insufficient.

On resume:

- Release the episode's budget reservation.
- Add the actual paused duration to settled.
- Return the unused portion of the time budget.
- Do not refund the consumed episode count, even on a very early resume.

Reserving budget upfront prevents the system from promising more pause time than allowed and only discovering it at settlement.

### 4.4. Atomicity

Changing subscription status, opening/closing the pause episode, updating the budget, and writing command, audit, and outbox records must commit or roll back together.

Unique keys against retries must work together with business invariants. Two requests with different idempotency keys must still never create two pause episodes or apply the same resume twice.

## 5. State machine and service access

### 5.1. Minimal lifecycle of the example

~~~mermaid
stateDiagram-v2
    [*] --> Active
    Active --> Paused: Valid pause
    Paused --> Active: Early resume or deadline reached
    Active --> Expired: Entitlement duration exhausted
    Active --> Canceled: Effective cancellation
    Paused --> Canceled: Effective cancellation
    Canceled --> [*]
    Expired --> [*]
~~~

These are internal business states, not a 1:1 mapping of a payment provider's raw states.

When materializing overdue transitions, it may be necessary to execute `PAUSED → ACTIVE → EXPIRED` sequentially within the same transaction, using the scheduled effective timestamps. Do not force the system to open service access between the two steps.

| Current state | New pause | New resume | Service access |
| --- | --- | --- | --- |
| `ACTIVE` with remaining entitlement | Conditional | No episode to apply | Based on time, payment, and administrative lock |
| `PAUSED` before deadline | No | Conditional | Closed for new paid operations |
| `PAUSED` at or past deadline | Reconcile first | Reconcile first | Evaluated from post-reconcile state |
| `CANCELED` | No | No | Follows effective cancellation policy |
| `EXPIRED` | No | No | No access from this plan |

### 5.2. Do not use a single status column for every decision

Service state, payment eligibility, and administrative locks are separate axes:

~~~text
can_use_paid_feature =
    effective_service_state == ACTIVE
    AND decision_at < effective_paid_until
    AND payment_eligibility == GOOD
    AND administrative_block == false
    AND target/feature is within the granted scope
~~~

Resume does not automatically set `payment_eligibility = GOOD` and does not clear `administrative_block`. An "active" status is also insufficient to unlock features outside the current plan.

When replaying an old successful command, the returned result is operation history. It is not a current access pass; never issue a new token just because the historical response says "resume succeeded".

### 5.3. In-flight requests and jobs at pause time

Business boundaries must be defined. The example chooses to allow work that was atomically accepted before the pause to finish, while rejecting new paid work after the pause.

If the requirement is to stop in-flight work as well, worker-side cancellation/fencing and settlement rules for partial usage are required. Removing a button in the UI does not stop background tasks, open sessions, or queued requests.

## 6. Data model and constraints

| Entity | Core fields | What must be protected |
| --- | --- | --- |
| `subscription` | Tenant, principal, status, `paid_until`, version, plan, policy bucket | Object-level authorization and current state |
| `pause_episode` | Subscription, `started_at`, `deadline`, frozen duration, previous expiration, policy snapshot, status | Provenance of added time and single closure |
| `pause_budget` | Policy year, episode count, settled, reserved | Never exceed limits |
| `subscription_command` | Operation type, key, payload hash, episode, result | Idempotency |
| `entitlement_history` | Entitlement change, version, effective time | Explaining deadline shifts |
| `outbox_event` | Event ID, subscription version, change payload | Post-commit event emission and stale-overwrite protection |

A closed episode stores at least two end timestamps:

- `effective_resumed_at`: effective time under policy.
- `processed_at`: time the system actually processed it.

The policy snapshot retains the conditions accepted for that pause episode. Changing limit configurations next week must not give an old episode a new deadline. Retroactive adjustments, if needed, must be audited administrative commands.

Example PostgreSQL constraint for a single-open-episode model:

~~~sql
CREATE UNIQUE INDEX uq_one_open_pause_per_subscription
ON pause_episode (tenant_id, subscription_id)
WHERE status = 'OPEN';
~~~

Foreign keys or relational constraints must ensure the episode, budget, and subscription belong to the same tenant/contract. Add checks for `deadline > started_at`, positive frozen duration, non-negative budget, and proper version updates.

Changing plans or extending entitlement dates does not recreate the budget bucket. If limits are per account rather than per contract, lock boundaries and uniqueness must cover the entire account so two subscriptions cannot spend the same budget concurrently.

## 7. Transaction workflow for pause and resume

### 7.1. Locking and arbitration time

The example locks the subscription row and related budget in the primary DB. All writers—including APIs, jobs, billing, cancellation, and admin actions—must follow the same lock ordering. In a single-contract model, lock the subscription first and then buckets in a stable ID order.

PostgreSQL `SELECT ... FOR UPDATE` prevents conflicting writers or lockers from modifying locked rows before the transaction completes. See [PostgreSQL 18 row locking documentation](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-ROWS).

Locking the subscription does not automatically lock every child row; safety depends on writer discipline and DB constraints. If a flow shares a budget bucket across multiple subscriptions, redesign the unified lock ordering at the shared principal scope rather than adding ad-hoc locks per endpoint.

Obtain a single `decision_at` from the DB after acquiring the necessary locks. PostgreSQL `now()`/`CURRENT_TIMESTAMP` reflects transaction start time; `clock_timestamp()` reflects the time it is called. A transaction that waited on a lock past a deadline should not continue deciding with a stale timestamp. See [PostgreSQL 18 date/time documentation](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

Use the same timestamp throughout a single decision. If a transaction rolls back and retries, re-read the state and acquire a fresh timestamp.

### 7.2. Pause command

The following pseudocode describes the business orchestration:

~~~text
BEGIN
  Lock subscription and related entities per protocol.
  Verify tenant, management permission, and contract relationship.

  Look up command by key:
    same payload -> return historical result, do not re-apply;
    different payload -> report conflict.

  Obtain decision_at.
  Reconcile overdue state transitions.
  Verify ACTIVE, remaining duration, no debt/lock/scheduled cancellation.
  Verify cooldown, episode count, and budget.

  Compute R from server data.
  Compute deadline from accepted valid duration.
  Reserve budget and increment episode count.
  Create OPEN episode with policy snapshot.
  Transition subscription to PAUSED, increment version.
  Write command, entitlement history, audit, and outbox.
COMMIT
Return success only after commit succeeds.
~~~

A unique idempotency key does not replace state checks. Two concurrent pause commands with different keys must still result in at most one open episode.

### 7.3. Resume command

~~~text
BEGIN
  Lock subscription, episode, and bucket per protocol.
  Verify tenant and management permission.
  Check prior command and payload hash before re-executing.

  Obtain decision_at.
  Reconcile overdue transitions, including cancellation and auto-resume.
  If episode is already closed -> do not apply R again.
  If subscription has ended -> reject new resume command.

  For a valid OPEN episode:
    effective_resume_at = min(decision_at, deadline)
    new_paid_until = effective_resume_at + frozen_remaining
    settle reserved/settled once
    close episode
    set ACTIVE, save paid_until and last_resumed_at, increment version

  Write command, history, audit, and outbox.
COMMIT
~~~

If auto-resume was already reconciled in the first step, a new resume may return "already active" per the API contract, but must not add more time. Never fabricate a fake episode to legitimize the request.

Example conditional update for closing an episode:

~~~sql
UPDATE pause_episode
SET status = 'CLOSED',
    effective_resumed_at = :effective_resume_at,
    processed_at = :decision_at,
    closed_by_command_id = :command_id
WHERE tenant_id = :tenant_id
  AND subscription_id = :subscription_id
  AND id = :episode_id
  AND status = 'OPEN'
RETURNING id;
~~~

Exactly one row must be updated when performing a new closure. If not as expected, roll back and re-read; do not proceed with shifting the expiration. Subscription/budget/history updates remain within the same transaction. Placeholders must be bound via the driver, never concatenated from request strings.

## 8. Race conditions, cancellation, and related changes

### 8.1. Two concurrent pauses

If two requests both read "one episode left" before writing, both could exceed the limit or create two time snapshots. Locking, atomic budget updates, and a unique open-episode constraint must protect the write path together.

Do not rely solely on checking `count < limit` outside a transaction. Changing the idempotency key is not permission to open a second pause episode.

### 8.2. Manual resume and auto-resume job

Both target the same episode. The winner closes the episode and applies the entitlement once; the loser reads the closed state and exits without creating additional side effects.

A late job uses the deadline as the effective time. Once at the deadline, the access-check path must reconcile first: pause must not continue merely because the stored status has not yet flipped.

The job must carry `episode_id` and the corresponding version or transition identifier. A job from an old episode must never resume a newer pause episode created later.

### 8.3. Resume and cancellation

An effective cancellation is a terminal event. Once committed, any new resume or stale callback must observe the terminal state and never reopen the plan.

If a resume wins the lock first, the plan may remain active for the valid interval prior to the cancellation time. Once cancellation takes effect, access still ends. These are two ordered decisions, not a reason for the second arrival to skip checks.

When canceling during a pause, close the episode and settle the budget up to the appropriate time rather than leaving an `OPEN` episode waiting for a future job. Do not convert the frozen duration into new post-cancellation usage rights. Refunds, if any, are a separate business operation.

When multiple milestones are overdue, reconcile in effective-time order. If cancellation and auto-resume share the exact same timestamp, the example policy prioritizes cancellation. If the deadline precedes the cancellation time, auto-resume and then cancellation may be recorded in order, while current access remains closed. Never pick the state based on webhook arrival order.

### 8.4. Plan changes, add-ons, and existing invoices

The example forbids directly modifying a frozen entitlement via a standard plan-update API. If the product permits plan changes or add-ons while paused, a dedicated command is required with explicit rules:

- Where the newly purchased time is added and at what price.
- Which features are effective while paused.
- Which episode and policy snapshot are preserved.
- Whether approval or re-quoting is required.
- How reconciliation ensures the user does not both keep the paid portion and receive a refund for that exact same portion.

Never use pause to erase debt or already-issued invoices. Never reset consumed usage counters just because service resumed; `benefit_period_id` must be preserved or advanced per real policy, not per resume action.

If pause/resume shifts entitlement dates, rules for the next renewal date must be explicitly synchronized. Internal `paid_until` and a payment provider's billing cycle anchor are not automatically the same quantity.

## 9. Abuse sequences to test

| Action sequence | Objective | Condition to enforce |
| --- | --- | --- |
| Rapid pause/resume over a few seconds | Accumulate time from rounding | Consistent duration math, cooldown, and episode limits |
| Multiple resumes with different keys | Add the frozen portion multiple times | Episode closes only once |
| Change plan then pause again | Reset episode count or budget | Policy bucket does not depend on plan changes |
| Pause right before renewal hour | Receive both new entitlement and old compensation | Ordering rules and entitlement reconciliation |
| Wait for auto-resume job to run late | Extend pause beyond deadline | Use deadline; reconcile on the access path |
| Use old token after pause | Continue using while time is frozen | Server-side authorization check at work-acceptance boundary |
| Swap `subscription_id` or tenant | Manage someone else's plan | Object-level authorization check |
| Send `new_paid_until` or `pause_count=0` | Self-extend plan / reset limits | Strict DTOs and server-side computation |
| Resume a plan in debt | Clear payment lock | Independent payment eligibility |
| Replay resume webhook after cancellation | Revive a terminated plan | Check command/episode/version and current state |
| Pause across two subscriptions sharing one budget | Overspend account-level limit | Lock/constraint on the proper budget owner |
| Create admin request then self-approve | Bypass pause limits | Approval permissions and request state verification |
| Cancel after receiving time compensation then demand full refund | Double-dip on the same paid portion | Linked entitlement and refund ledger |

Rate limiting can reduce load, but it does not replace invariants. Two requests that satisfy rate limits can still exploit a race condition if the write path is non-atomic.

For interfaces using session cookies, state-changing requests must be protected against CSRF according to the application's auth mechanism. Pause/resume should be commands using state-mutating HTTP methods; a GET endpoint for viewing a subscription must never trigger a state transition on the caller's behalf. Internal read-time reconciliation processes milestones already accepted by policy, not a new pause command passed via URL.

## 10. Syncing with payment providers

### 10.1. DB transactions do not span external HTTP calls

In an internal prepaid model, resume buys no extra entitlement and can complete in a local transaction. When integrating with a provider, the DB and HTTP calls do not share atomicity merely via a transaction annotation.

Failure example:

1. The provider resumes and may generate an invoice.
2. The connection times out before the application receives the response.
3. The application retries as a brand-new operation.
4. The system triggers unintended side effects or misinterprets access-grant conditions.

Distinguish `desired_state`, sync state, and actual effective state. States such as `PAUSE_PENDING`, `RESUME_PENDING`, or separate operations with `PENDING/SUCCEEDED/FAILED/UNKNOWN` may be needed; never grant access just because an HTTP request succeeded.

### 10.2. Outbox-driven orchestration flow

A design may follow these steps:

1. Local transaction verifies permissions/policy and creates command and outbox records.
2. Worker picks up the operation and calls the provider using a stable idempotency key.
3. If the response is ambiguous, query/reconcile by operation; do not treat a timeout as a guaranteed failure.
4. Once outcome evidence is obtained, a local transaction re-checks episode, version, and terminal state before updating.
5. Write audit and publish the entitlement event with the new version.

Do not hold DB locks across network calls. Workers need claiming and retry handling so two workers do not concurrently emit conflicting operations.

Another mandatory decision is **when service access changes during the pending phase**. For example:

- If access is closed during `PAUSE_PENDING` but billing has not stopped, a compensation or failure-handling policy is required.
- If resume requires payment and the invoice has not met criteria, do not grant paid access from an accepted-request response alone.
- If the provider does not support freezing exactly like the internal formula, change the model or perform reconciled adjustments.

Do not assume perfect compensation is always possible. Failed operations must never be deleted from the DB, leaving staff or jobs unaware of what state needs handling.

### 10.3. Duplicate and out-of-order webhooks

Stripe explicitly documents that webhooks can arrive duplicated and out of order. Therefore, never use "last event arrived wins" for subscription state. See [Stripe webhooks guide](https://docs.stripe.com/webhooks).

Handlers must:

- Verify signatures against raw payloads using the provider's mechanism.
- Verify environment, provider account, and tenant mapping.
- Store event identifiers to detect replays.
- Correlate events to the real operation/subscription; never trust an arbitrary `tenant_id` embedded in the payload.
- Reconcile current state when the provider does not guarantee sequence/version ordering.
- Apply updates under the same locking protocol and check terminal states.

Re-reading the provider does not allow blindly overwriting newer local data. Check version/operation after receiving the response, and handle changes that occurred while HTTP was in flight.

Persist the event receipt and required work before acknowledging receipt. If you mark "processed" and crash before updating business state, subsequent retries could be permanently skipped.

## 11. Idempotency, authorization, and approvals

### 11.1. Command scope

Example key scope:

~~~text
(tenant_id, subscription_id, operation_type, idempotency_key)
~~~

The payload hash must cover business-impacting fields: episode, proposed duration, and expected version if used by the API. Same key with different content must report a conflict.

Sequence matters:

1. Authenticate and verify view/manage object permissions per API contract.
2. Look up existing command and compare payloads.
3. If completed, return the prior result; do not re-run calculations.
4. For a new command, check current state/policy and execute.

A successful pause request might be retried after the plan becomes active again. That retry still belongs to the old episode and must not create a new pause. An old resume request retried after cancellation returns only permitted history and must not open access.

### 11.2. Admin exceptions must have a principal and scope

Some products let support override pause limits. That flow requires a dedicated command, not a `force=true` parameter that customers can also send.

If approval is required, store the requester, approver, reason, permitted limit, and subscription version. At execution time, verify permissions and that the version is still valid. Never let an approval granted for an old plan apply indefinitely to a new plan.

Exception audits must specify the basis on which budget was increased. Never reset old counters to 0 to conceal limit overrides.

## 12. Java illustration: compute the outcome, do not self-grant access

`Duration` represents duration in seconds and nanoseconds; days in `Duration` arithmetic are 24-hour durations. This matches the example's fixed-duration assumption. See [Java Duration](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Duration.html).

The following code is a pure calculation function for an open episode. The service layer must authenticate, check state, and apply the result exactly once inside a transaction:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PauseMath {
    public record PauseSnapshot(
            Instant startedAt,
            Instant deadline,
            Instant previousPaidUntil,
            Duration frozenRemaining) {

        public PauseSnapshot {
            Objects.requireNonNull(startedAt);
            Objects.requireNonNull(deadline);
            Objects.requireNonNull(previousPaidUntil);
            Objects.requireNonNull(frozenRemaining);

            if (!startedAt.isBefore(deadline)
                    || !startedAt.isBefore(previousPaidUntil)
                    || !frozenRemaining.equals(
                            Duration.between(startedAt, previousPaidUntil))) {
                throw new IllegalArgumentException("Invalid pause snapshot");
            }
        }
    }

    public record ResumePlan(
            Instant effectiveAt,
            Instant newPaidUntil,
            Duration actualPaused) {}

    public static ResumePlan calculate(
            PauseSnapshot pause, Instant decisionAt) {
        Objects.requireNonNull(pause);
        Objects.requireNonNull(decisionAt);

        if (decisionAt.isBefore(pause.startedAt())) {
            throw new IllegalArgumentException("Decision precedes pause");
        }

        Instant effectiveAt = decisionAt.isBefore(pause.deadline())
                ? decisionAt
                : pause.deadline();

        return new ResumePlan(
                effectiveAt,
                effectiveAt.plus(pause.frozenRemaining()),
                Duration.between(pause.startedAt(), effectiveAt));
    }
}
~~~

Example building a snapshot:

~~~java
Instant start = Instant.parse("2026-11-20T00:00:00Z");
Instant oldEnd = Instant.parse("2026-11-30T00:00:00Z");
Instant deadline = Instant.parse("2026-12-04T00:00:00Z");

PauseMath.PauseSnapshot pause = new PauseMath.PauseSnapshot(
        start, deadline, oldEnd, Duration.between(start, oldEnd));

PauseMath.ResumePlan late = PauseMath.calculate(
        pause, Instant.parse("2026-12-06T00:00:00Z"));

// effectiveAt  = 2026-12-04T00:00:00Z
// newPaidUntil = 2026-12-14T00:00:00Z
// actualPaused = 14 days
~~~

Never run `calculate` on request-supplied data and write directly to the DB. The snapshot must be read from an authoritative source; current episode status and version govern whether the result can still be applied.

Store durations at the agreed precision. Do not convert via `toDays()` and add whole days on every resume if sub-day precision must be preserved. Validate timestamp/duration bounds at policy input and persisted data boundaries; calculation errors must never cause a transaction to persist partial state.

## 13. Testing rules and attack scenarios

### 13.1. Test matrix

| Category | Scenario | Outcome to prove |
| --- | --- | --- |
| Pause conditions | Active, remaining duration, sufficient budget | Creates exactly one episode and budget reservation |
| Boundary timing | Pause right before / exactly at entitlement end | Only before expiration may be accepted |
| Client time | Send past timestamp or new expiration | Does not alter server timestamps/entitlement |
| Early resume | 10 days remaining, paused 5 days | Exactly 10 days remain after resume |
| Auto-resume | Evaluated right at deadline | Uses deadline as effective time |
| Late job | Worker runs 2 days after deadline | Does not grant 2 extra days |
| Very late job | Processed past shifted entitlement end | Current outcome is expired entitlement |
| Limits | 3rd episode or exceeding 21 total days | Rejected; no state/budget changes |
| Cooldown | Pause again before 24 hours since resume | New command rejected |
| Year boundary | Episode crosses policy year | Settled against origin bucket; no overlapping episode |
| Usage quota | Use partial quota then pause/resume | Used portion is not reset |
| Authorization | Tamper with tenant/subscription/episode | Cannot read or modify outside scope |
| Mass assignment | Send status, remaining, approved | Does not bypass policy |
| Debt/lock | Resume plan under payment/risk lock | Does not unlawfully open access |
| Cancellation | New resume or old webhook after cancel | Does not revive plan |
| Same-key retry | Response lost after commit | Returns history; does not recount episode or re-extend |
| Key conflict | Same key, different pause duration | Reports conflict |
| Different keys | Two resumes for same episode | Duration applied only once |
| Rollback | Error after updating budget | Status, episode, and budget all roll back |
| Provider timeout | Unclear if external operation succeeded | Reconcile; do not blindly emit a new operation |
| Webhooks | Duplicate, out-of-order, wrong account | Does not overwrite newer state/entitlement |

These test examples are expected specifications; the illustrative code and pseudocode in this lesson are not a runnable integration suite.

### 13.2. Coordinated concurrency testing

Use two DB connections and explicit synchronization barriers to create races:

- Two concurrent pauses competing for the last episode slot.
- Two resumes with different keys targeting the same episode.
- Manual resume vs. auto-resume job.
- Resume vs. cancellation.
- Pause vs. payment-triggered entitlement grant.
- Paid usage operation vs. pause.

Verify post-commit DB state: open episode count, closure count, reserved/settled budget, version, entitlement end, commands, and outbox. Do not merely assert one `200` response and one error response.

To test a request waiting on a lock past a deadline, hold the lock on connection A, start B while still valid, and release A only after the boundary passes. B must evaluate using the time after acquiring the lock. Unit tests with a fake clock in Java do not control real DB time; integration tests need proper data and synchronization strategies.

### 13.3. Action-sequence testing

Generate sequences such as:

~~~text
purchase plan
→ consume partial duration/quota
→ pause
→ retry pause
→ resume
→ retry resume with a different key
→ pause again
→ cancel
→ receive stale resume webhook
~~~

After each step, verify:

- At most one open episode.
- Total settled and reserved budget never exceeds limits.
- Usage and policy years do not reset outside rules.
- Remaining duration never grows due to repeated commands or rounding.
- Terminal states are never reversed by old commands.
- Every entitlement change traces back to a valid basis.

In a freeze/resume-only model, the final state must conserve total paid duration. If new purchases, refunds, or compensations are added, expand reconciliation with corresponding ledger entries; never fold them into an unattributed expiration shift.

## 14. Operations and decision explainability

Audits must capture enough data to answer who changed entitlement, under which rule, and why:

- Tenant, subscription, episode, command, and correlation ID.
- Calling principal, permission, or approval used.
- Before/after state and version.
- `decision_at`, effective time, and processing time.
- Old expiration, frozen duration, deadline, and new expiration.
- Policy snapshot, bucket, reserved budget, and settled budget.
- External operation/event ID if integrated with a provider.

Never log tokens, card details, or full sensitive payloads. Customer-facing errors should explain the rejection reason clearly without leaking another user's subscription.

Monitor episodes overdue past deadline without reconciliation, long-pending operations, outbox lag, provider/local mismatches, version conflicts, budget errors, and post-pause blocked access attempts.

Tokens or caches issued prior to a pause may still hold stale entitlements. Paid-operation acceptance paths must be able to observe authoritative state or current entitlement generation. Merely emitting cache-invalidation events without controlling lag does not guarantee immediate access closure. If the product accepts a lag window, make it an explicit policy commitment.

Entitlement events should carry a monotonically increasing per-subscription version. Consumers drop older versions so a delayed resume event cannot reopen access after a newer pause or cancellation event. Using arrival time or self-reported timestamps as a substitute criterion can invert state.

Periodic reconciliation detects mismatches across episodes, budgets, entitlements, and providers. Repair tools should execute audited, idempotent commands rather than directly patching `paid_until` or deleting episodes to "clean up" data.
