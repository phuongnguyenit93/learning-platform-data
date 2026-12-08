# Credit expiration: Protecting credit expiration rules

## 1. Credit expiration is a business rule

In the **Credit Rules** chapter, credit expiration determines when a credit grant can no longer be used. Credits in this lesson are internal product units, such as reward points, API usage calls, or promotional balances. The policies below are design assumptions for the example; each product must define its own policy before implementation.

This lesson falls under **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY**: protecting business rules against step skipping, data tampering, improper permissions, or duplicate requests. With credit expiration, security flaws can appear even when the request has valid JSON and an authenticated caller.

Example: a wallet has 100 credits expiring at 10:00. The UI hides the balance at 10:00, yet the payment API still accepts it because the expiration job runs at 10:05. A user calling the API directly during that window spends credits outside policy. The bug lies in server-side business decision logic.

After this lesson, you should be able to:

- Write invariants for credit timing, quantities, and ownership.
- Model credit and reservation lifecycles using state machines.
- Place expiration checks together with balance updates inside a single transaction.
- Prevent concurrent spending, duplicate processing, and refunds from resurrecting expired credits.
- Design tests for boundary timestamps, delayed jobs, and deliberate operation sequences.

## 2. Running example: a wallet with multiple credit lots

Each credit grant creates a separate **lot**, called a credit lot. Do not merge lots with different expirations into a single balance and lose provenance.

Wallet `W1` of customer `U1`, in tenant `T1`, holds:

| Lot | Unconsumed credits | Effective start | Expires at |
| --- | ---: | --- | --- |
| A | 70 | 2026-11-01T00:00:00Z | 2026-11-22T10:00:00Z |
| B | 50 | 2026-11-01T00:00:00Z | 2026-12-01T00:00:00Z |

At `2026-11-22T09:00:00Z`, the wallet can use 120 credits if there are no reservations. When spending 80 under **FEFO — First Expiring, First Out**, the system takes 70 from A and 10 from B. B has 40 remaining.

If no transactions occur, at exact `2026-11-22T10:00:00Z`, A is no longer usable and the available balance drops to 50. This outcome must be accurate even before any job updates A's status.

FEFO is the allocation policy chosen for this example, not a mandatory requirement for all products. It consumes soon-to-expire lots first and preserves traceability of which lots funded each transaction.

## 3. Lock down the time contract before writing code

### 3.1. Validity interval with an exclusive endpoint

In this lesson, each lot has two mandatory bounds:

~~~text
valid_from <= decision_at < expires_at
~~~

`decision_at` is the timestamp when the server makes the business decision per the transaction flow below. At exact `expires_at`, the credits have expired.

| Evaluated time | Outcome for a lot expiring at 10:00:00Z |
| --- | --- |
| 09:59:59.999999Z | Usable if other conditions are valid |
| 10:00:00.000000Z | Expired |
| 10:00:00.000001Z | Expired |

Standardize timestamp precision across the DB, application, and tests. If a column stores up to microseconds, use boundary values representable at that precision; do not build expectations on nanoseconds truncated when persisted.

### 3.2. "End of day" requires a business timezone

If a policy states "valid through the end of 22/11/2026 Vietnam time", the deadline can be represented as:

~~~text
2026-11-23T00:00:00+07:00
= 2026-11-22T17:00:00Z
~~~

Using the start of the next day as an exclusive upper bound avoids manually concatenating `23:59:59.999`. When issuing a lot, convert the date and timezone rule into a concrete instant and store the policy version to explain the calculation.

"30 days" must also be clarified: fixed duration or calendar days in a specific timezone. Never use the browser's timezone, per-host default configs, or profile timezone changes to recompute the expiration of an already-granted lot.

### 3.3. Policy choices used in this lesson

| Question | Decision |
| --- | --- |
| Authoritative time source? | Primary DB; read after acquiring necessary business locks |
| Request arrives before expiry but waits on a lock past expiry? | Evaluated at the post-lock acquisition timestamp |
| Transaction accepted before expiry but commits after expiry? | Accepted if transaction commits; decision point is `decision_at` |
| Does reserving extend lot expiry? | No; deadline never exceeds the expiration of any source lot |
| Does a refund grant a new expiration? | No; preserves original source and expiration |
| Expiration job runs late? | Spending decisions still verify server time |
| May users submit `expires_at` to modify a lot? | No; expiration is determined by server policy |
| Non-expiring lots? | Outside this example model; if needed, model with a distinct policy |

A product may choose to allow reserving before expiry and settling after expiry. If so, that is a separate business entitlement: cap hold duration, purpose, and capture conditions. Never let that behavior arise accidentally from missing checks.

## 4. Business invariants to protect

### 4.1. Timing and object-level permissions

Credits may be included in a new allocation only when all hold simultaneously:

1. The lot belongs to the right wallet, tenant, and authorized principal.
2. The lot is effective and not expired at `decision_at`.
3. The lot has not been revoked or frozen per policy.
4. The selected portion is not already consumed or held for another transaction.
5. The credit type matches the product, order, and intended purpose.

Successful login does not prove the caller has permission to use a `wallet_id`, `lot_id`, `reservation_id`, or `order_id` they send. Every object must be verified within the authorization context of the current operation.

### 4.2. Quantities

For each lot:

~~~text
0 <= held_amount <= remaining_amount
~~~

Where:

- `remaining_amount` is the amount not yet consumed or written off as expired; it includes the reserved portion.
- `held_amount` is the sum of allocations from reservations still stored in the `HELD` state.
- Reserving increases `held_amount` without subtracting `remaining_amount`.
- Capturing reduces both quantities by the consumed reservation amount.
- Releasing reduces only `held_amount`; it never adds to `remaining_amount`.

Use the smallest integer unit appropriate for the product. If fractions are allowed, use fixed decimal representation and explicit rounding rules. Check positivity and overflow; never let negative numbers turn a spend into a credit top-up.

### 4.3. Time-dependent available balance

This can be defined as:

~~~text
eligible(lot, t) =
    lot.valid_from <= t
    AND t < lot.expires_at
    AND lot is permitted by policy

live_held(lot, t) =
    sum of allocations on lot for reservations stored as HELD
    where t < reservation.deadline

available(wallet, t) =
    SUM(remaining_amount(lot) - live_held(lot, t))
    over lots eligible at t
~~~

Reservations in this example have a `deadline` no later than their source lots' expirations. A reservation may remain stored as `HELD` past its deadline until cleaned up; at that point it no longer has business effect.

Consequently, the aggregate `held_amount` column may temporarily include overdue holds. Before using this column to allocate or capture, the transaction must release overdue holds in the wallet. Read-only APIs can compute `live_held` directly. Both methods must yield the same result for the same timestamp and data state.

Cached balances speed up display but are never proof of payment eligibility.

### 4.4. Recording and duplicate handling

- One successful command produces only one business effect.
- The exact same portion of credit cannot be both spent and written off as expired.
- A reservation reaches at most one terminal outcome.
- Total refunds per allocation never exceed spent minus prior refunds.
- Every entry traces back to the wallet, lot, operation, and relevant policy.
- Balance updates, ledger entries, command state, and event intents commit or roll back together.

## 5. Data model and state machines

### 5.1. Minimal objects

| Object | Notable fields or relationships | Role |
| --- | --- | --- |
| `wallet` | `id`, `tenant_id`, `owner_id`, status | Authorization boundary and shared lock point |
| `credit_lot` | Wallet, granted amount, remaining, held, `valid_from`, `expires_at`, `policy_version` | Preserves provenance and expiration per lot |
| `credit_reservation` | Wallet, order, status, `deadline` | Holds credits for one purpose |
| `credit_allocation` | Reservation or spend, source lot, allocated amount, refunded amount | Links transactions to lots |
| `credit_ledger` | Operation type, amount, lot, command, decision timestamp | Explains balance changes |
| `credit_command` | Wallet, operation type, idempotency key, content hash, result | Identifies retries |
| `outbox_event` | Event ID, command, payload | Records event emission intent inside transaction |

Foreign keys and tenant/wallet constraints must prevent cross-links, such as wallet A's reservation referencing wallet B's lot. Database arithmetic constraints and unique keys complement service-layer checks.

Never use `HELD` as the sole status of an entire lot: a lot can simultaneously have 20 reserved credits and 50 available credits. Reservation status and held quantities describe this accurately.

### 5.2. Derived state versus persisted state

~~~mermaid
stateDiagram-v2
    [*] --> Scheduled
    Scheduled --> Active: Reaches valid_from
    Active --> Depleted: Remaining reaches 0
    Active --> Expired: Reaches expires_at
    Scheduled --> Revoked: Valid revocation
    Active --> Revoked: Valid revocation
~~~

The diagram illustrates derived business state. A job is not required to update the `status` column at every instant. If the column still reads `ACTIVE` while `decision_at >= expires_at`, the lot is still expired.

`Depleted` means no usable amount remains at evaluation time. If refunds are allowed prior to expiration, a valid refund entry can restore usable amount to the lot. That must go through the refund workflow, not a direct status edit.

### 5.3. Reservation lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Held
    Held --> Captured: Confirmed while valid
    Held --> Released: Valid reservation cancellation
    Held --> TimedOut: Reached deadline
    Captured --> [*]
    Released --> [*]
    TimedOut --> [*]
~~~

The server calculates:

~~~text
deadline = min(
    decision_at + max_hold_duration,
    expires_at across all allocated lots
)
~~~

When spanning multiple lots, for example pick one shared deadline from the earliest-expiring lot. Models allowing per-portion deadlines need additional partial-capture rules and shortfall recalculation.

At the deadline, a reservation can no longer be captured even if a job has not yet transitioned the row to `TIMED_OUT`. Terminal state transitions must check conditions inside the transaction.

## 6. Abuse sequences to recognize

| Operation sequence | Abuse goal | Defense point |
| --- | --- | --- |
| Send later `expires_at`, `status=ACTIVE`, or client time | Self-extend expiration | Explicit DTO allowlist; server determines expiration |
| Open page before expiry, call API after expiry | Use stale check result | Re-check inside the write transaction |
| Send two parallel spend requests | Spend same credits twice | Lock wallet and conditionally update |
| Reserve near expiry, capture after expiry | Extend usage window | Deadline capped by lot expiry; checked on capture |
| Cancel reservation after expiry | Re-credit expired funds | Release does not create a new lot or raise available funds |
| Buy before expiry then refund after expiry | Exchange expiring credits for fresh ones | Trace allocation provenance and preserve original expiry |
| Retry spend or callbacks repeatedly | Multiply effects | Idempotency and uniqueness on original business entity |
| Re-run expiration job | Write off twice | Atomic quantity updates and ledger |
| Substitute wallet or reservation in request | Use someone else's credits | Object-level and tenant authorization |
| Call extend directly or self-approve | Bypass governance controls | Separate permissions, approval, version checks |
| Send backdated `occurred_at` in callback | Fake pre-expiry transaction | Never use caller-asserted timestamps as evaluation time |

Reproduce these scenarios in a developer-controlled test environment using test accounts and test data.

## 7. Transactions for safe spending

### 7.1. A consistent locking protocol

The example uses a primary DB and locks the `wallet` row to serialize credit changes on the same wallet. Grant, spend, reserve, capture, release, refund, expire, and extend must all pass through the same protocol.

In PostgreSQL, `SELECT ... FOR UPDATE` locks selected rows, causing conflicting writes or locks to wait. Under normal flow, locks are held until the transaction ends. See [PostgreSQL 18 row locking docs](https://www.postgresql.org/docs/18/explicit-locking.html#LOCKING-ROWS).

Wallet locking works because all writers follow the protocol; locking a parent row does not automatically lock all child lots. A single job bypassing the wallet lock can break the design.

Lock ordering rule: wallet first, reservation/command in a uniform order, then lots in stable ID order. If an operation genuinely spans multiple wallets, lock wallets by stable ID order before locking child objects. Do not hold DB locks while waiting on network services.

### 7.2. Reading time after waiting for locks

PostgreSQL distinguishes `CURRENT_TIMESTAMP`/`now()` at transaction start from `clock_timestamp()` at invocation time. A transaction waiting long for a lock could read a stale timestamp if using `now()` for expiry checks. See [PostgreSQL 18 date/time docs](https://www.postgresql.org/docs/18/functions-datetime.html#FUNCTIONS-DATETIME-CURRENT).

The example reads `clock_timestamp()` once after acquiring required locks, then uses that single `decision_at` across the entire decision. Do not invoke the clock separately per lot within the same allocation.

Choosing that instant as the arbitration point is an application policy. It does not guarantee physical commit or delivery time remains before expiry. Keep transactions short and avoid slow work while holding locks.

### 7.3. Direct spend flow

This is orchestration pseudocode, not a copy-pasteable runnable function:

~~~text
BEGIN transaction on primary DB

1. Lock wallet by (tenant_id, wallet_id).
   Verify wallet usage permission and order relationship.
   Do not let errors leak wallets belonging to others.

2. Look up credit_command by (tenant_id, wallet_id, operation, idempotency_key).
   If found:
       different content hash -> reject conflict;
       same content -> return stored result, do not spend again.

3. Lock related objects in defined order.
   Read decision_at from DB after acquiring locks.
   Release reservations past deadline.
   Materialize necessary expirations in the wallet.

4. Determine amount from trusted order data.
   Verify amount > 0, credit type, and intended purpose.
   Select eligible lots at decision_at using FEFO.
   Insufficient -> save decline outcome per command contract.

5. Allocate amount across lots.
   Decrease remaining_amount per lot via conditional update.
   Unexpected affected row count -> roll back completely.
   Never leave partial allocations or partial write-downs.

6. Write allocation, ledger, command result, and outbox_event.
   Uniqueness by order/payment type prevents double spend
   even if caller changes idempotency key.

COMMIT
Return success only after commit succeeds.
~~~

The example treats a stored decline as that command's final result. If balances change and the user wants to retry as a new operation, a new command is needed per API contract. Infrastructure errors causing rollback must not turn into completed business outcomes.

### 7.4. Illustrative SQL for decrementing one lot

Named placeholders below must be bound via driver. This is only the middle of the transaction, after locking, authorization, cleanup, and allocation planning:

~~~sql
UPDATE credit_lot
SET remaining_amount = remaining_amount - :take
WHERE tenant_id = :tenant_id
  AND wallet_id = :wallet_id
  AND id = :lot_id
  AND valid_from <= :decision_at
  AND expires_at > :decision_at
  AND revoked_at IS NULL
  AND :take > 0
  AND remaining_amount - held_amount >= :take
RETURNING id, remaining_amount;
~~~

Each update must return exactly one row. If allocation spans multiple lots and one lot fails to update, roll back the entire transaction.

The SQL assumes a `revoked_at` column and prior cleanup of overdue reservations as of `decision_at`, so `held_amount` reflects active holds at that moment. It does not replace authorization checks or the full transaction.

Optimistic locking with a version column can replace this protocol. On conflict, re-read, fetch a fresh timestamp, and recompute allocation; never replay a decision computed before credits expired.

## 8. Expiration jobs: delayed, duplicate, and concurrent runs

Expiration jobs serve accounting and operations: generating ledger entries, updating remaining balances, emitting events, and supporting reporting. Spending privileges are already blocked by time predicates, so a delayed job grants no extra usage time.

Workflow for one wallet:

1. Find candidates via an indexed query; the candidate list is only a hint.
2. Open transaction, lock wallet and child objects per protocol.
3. Read `decision_at`, re-verify current data.
4. Transition overdue reservations from `HELD` to `TIMED_OUT`, reducing `held_amount` on associated lots.
5. For expired lots, take current `remaining_amount` as the expired quantity, write ledger, and zero out remaining.
6. Write outbox, then commit.

Reservation deadlines never exceed source lot expirations, so when materializing an expired lot, holds on that lot are already past deadline in the example model. Clean them up first to avoid `held_amount > remaining_amount`.

Lot A has 70 credits, of which 20 are held. When A expires, the expired amount is **70**, not 90. The held portion sits inside the remaining amount; it is not a separate balance to subtract additionally.

If spend and job run concurrently:

- Whichever acquires locks first completes against current state using its own evaluation time.
- The later one reads committed quantities and gets a fresh timestamp.
- A spend evaluated after expiry cannot use the lot, even if the job has not run.
- Re-running the job when remaining is already 0 produces no positive write-off entry again.

A unique key like `EXPIRE:{lot_id}` fits when each lot has at most one expiration write-off. If multiple extension cycles are permitted, the event key needs cycle/version identity; never let one key cause a later valid expiration to be skipped.

Event or notification consumers may receive redeliveries, so they must recognize processed `event_id` values. A "notification sent" marker does not determine whether credits have expired.

## 9. Reserving, capturing, and canceling

A has 70 credits expiring at 10:00. A user reserves 20 at 09:58; maximum hold duration is 15 minutes.

~~~text
deadline = min(09:58 + 15 minutes, 10:00) = 10:00
~~~

| Operation | Evaluated time | Result |
| --- | --- | --- |
| Capture 20 | 09:59 | May succeed; reduces both remaining and held by 20 |
| Capture 20 | 10:00 | Rejected per deadline |
| Release reservation | 09:59 | Drops 20 hold; amount is available if lot remains eligible |
| Release or timeout | 10:01 | Drops hold; creates no 20 valid new credits |
| Second capture after first succeeds | Any | No extra consumption; returns history or terminal status per API |
| Cancel after capture | Any | Not handled as release; if eligible, must go through refund |

Capture verifies reservation permissions, wallet/order links, status, deadline, and source lots in one transaction. Clients must not reassign a reservation's purpose to another order.

If an overdue reservation is still stored as `HELD`, that status string alone does not authorize capture. The condition `decision_at < deadline` remains mandatory.

## 10. Refunds and extensions

### 10.1. Refunds must trace provenance

A spend of 80 took 70 from A and 10 from B. If refunded after A expired while B is still valid:

- The 70 from A is recorded as refunded against its origin but does not become available credits.
- The 10 from B becomes usable again until B's original expiration.
- Never create an 80-credit lot with a new expiration just because the refund occurred today.

For partial refunds, define a deterministic allocation policy, such as reverse order of spend allocation or by line item. Never let the caller pick unexpired lots to maximize restored credits.

If the ledger refunds into an expired lot, record both the refund and the corresponding expiration in the same transaction to avoid any spendable window. A dedicated `REFUND_EXPIRED` outcome can be used; the requirement is reconciling the refund without inflating available credits.

Total refunds not exceeding spent amounts must be checked under locks or atomic updates. Per-request idempotency alone does not prevent two requests with different keys from over-refunding the same original transaction.

### 10.2. Extension is an admin command with separate permissions

Regular profile-update APIs must not accept `expires_at`, `policy_version`, or `remaining_amount` to alter credits.

An extension flow may require:

- Tenant and credit-program permissions.
- Reason, ticket reference, and lot scope.
- Independent approval if policy requires; the requester cannot bypass this step.
- Lot version checks at execution time to avoid applying old approvals to changed data.
- Auditing of old expiry, new expiry, requester, approver, and command.
- Idempotency so retries do not extend again.

In the example policy, only unexpired lots may be extended. To compensate for expired credits, use an approved compensatory grant linked to the source lot and reason. Merely editing the expiration date after a job zeroed remaining balance fails to clarify how much should be restored.

Never delete or alter old ledger rows to make history look as though credits never expired.

## 11. Idempotency and check ordering

An idempotency scope can be:

~~~text
(tenant_id, wallet_id, operation_type, idempotency_key)
~~~

The command stores a hash of canonicalized business fields: order, amount, credit type, and reservation. Same key with a changed payload must report a conflict without executing new content.

Example:

1. Spend succeeds at 09:59:59, but the response is lost.
2. Client retries the same command at 10:00:02, after the source lot expired.
3. After verifying identity and object read permissions, the server returns the stored success outcome.
4. Do not re-run the spend and do not reject the successful history merely because credits have now expired.

This returns the prior operation's result. A new command evaluated after expiry still lacks permission to use the expired lot.

Unique idempotency keys prevent repeating the same command. Business-entity uniqueness—such as one capture per reservation or one credit charge per order—prevents duplicate effects when the caller changes keys.

If command history is purged per retention policies, ensure business constraints still suffice to block old retries from causing new effects. Never promise "exactly once" solely via a key cache lasting a few minutes.

## 12. Illustrating time checks in Java

`Instant` represents a point on the timeline. `Clock` allows injecting a time source and substituting a fixed clock in tests. See [Java Instant](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html) and [Java Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html).

The code below illustrates only the time predicate; it does not handle transactions, permissions, or balances:

~~~java
import java.time.Instant;
import java.util.Objects;

public final class CreditWindow {
    private final Instant validFrom;
    private final Instant expiresAt;

    public CreditWindow(Instant validFrom, Instant expiresAt) {
        this.validFrom = Objects.requireNonNull(validFrom);
        this.expiresAt = Objects.requireNonNull(expiresAt);
        if (!validFrom.isBefore(expiresAt)) {
            throw new IllegalArgumentException("Invalid credit window");
        }
    }

    public boolean isUsableAt(Instant decisionAt) {
        Objects.requireNonNull(decisionAt);
        return !decisionAt.isBefore(validFrom)
                && decisionAt.isBefore(expiresAt);
    }
}
~~~

In unit tests, pass a fixed instant to test boundaries:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Instant from = Instant.parse("2026-11-01T00:00:00Z");
Instant end = Instant.parse("2026-11-22T10:00:00Z");
CreditWindow window = new CreditWindow(from, end);

Clock atEnd = Clock.fixed(end, ZoneOffset.UTC);
boolean usable = window.isUsableAt(atEnd.instant());
// Expected: false.
~~~

Transaction flows using the DB as authoritative clock must pass `decision_at` from the DB into the predicate. Do not also call `Instant.now()` on the application host to create a competing timestamp.

Clocks can drift or be adjusted. Monitor time synchronization between the DB and application servers; timestamp rules depend on the time source. Clock rollback must never automatically restore quantities already written off as expired.

## 13. Testing logic-attack scenarios

Do not check only HTTP codes. Every test must inspect per-lot quantities, holds, ledger, commands, and events after commit or rollback.

### 13.1. Rule-based matrix

| Category | Scenario | Result to prove |
| --- | --- | --- |
| Boundary time | Before, at, and after `expires_at` | Usable only before expiration |
| Not yet effective | Spend before `valid_from` | Does not allocate from lot |
| Precision | Save and read timestamps with fractions | Compares at DB precision |
| Timezone | Same instant with different offsets | Outcome unchanged |
| Delayed job | Block job, spend after expiry | Does not use expired lot |
| Lock wait | Arrives before expiry, acquires lock after expiry | Uses post-wait timestamp |
| Allocation | Multiple lots, one expired | FEFO picks only eligible lots |
| Quantity | Amount 0, negative, huge | Rejected; no credit gain or overflow |
| Capture | Create hold before expiry, capture at deadline | Rejected |
| Release | Cancel hold after lot expiry | Does not raise available amount |
| Refund | Refund before/after source lot expiry | Preserves expiry, no over-refund |
| Replay | Repeat spend, callback, expire event | No duplicate effects |
| Key swap | Same order, multiple keys | Business constraint blocks double spend |
| Key conflict | Same key, changed amount/order | Conflict reported, old result preserved |
| Wrong permission | Swap tenant, wallet, lot, reservation | No unauthorized read or write |
| Mass assignment | Inject `expires_at` into normal request | Does not change expiry |
| Extension | Self-approve or use stale approval | Cannot bypass workflow/version |
| Rollback | Error after deducting first lot | No partial spend remains |
| Post-expiry retry | Succeeds before expiry, retries after expiry | Returns history, no new write-down |
| Infrastructure | Response lost after commit | Retry resolves outcome from command |

### 13.2. Concurrency tests with synchronization points

Use two real DB connections and test coordination mechanisms rather than hoping two random threads collide at the right moment:

1. Transaction A holds the wallet lock before expiration.
2. B starts spending while still before expiry and blocks on the wallet lock.
3. Coordinate test data/time bounds so B acquires the lock once past expiry.
4. Confirm B does not allocate the expired lot and `decision_at` reflects post-lock time.

When using a real DB as the time source, `Clock.fixed` in unit tests does not control `clock_timestamp()`. Integration tests need test-appropriate data/time setup and lock observation. Never expose arbitrary time parameters on production APIs just for testing.

Also test pairs of spend/spend, spend/expire, capture/timeout, capture/release, and refund/refund. Only outcomes permitted by the state machine may exist; no negative balances, duplicate allocations, or over-refunds.

### 13.3. Sequence and reconciliation testing

Generate sequences `grant → reserve → capture/release → refund → expire` across varied timestamps and repeated requests. After each step, check the stated invariants.

In scenarios without refunds, revocations, or adjustments, use the simplified equation:

~~~text
total granted
= total consumed + total expired + total remaining_amount
~~~

`held_amount` is inside `remaining_amount`, so do not add it separately to the right-hand side. When adding refunds, revocations, or compensatory grants, expand the equation by entry type; do not apply the simplified equation verbatim across the whole system.

## 14. Operations and decision explainability

Business logs should contain enough to answer "why was this request accepted or rejected?":

- `command_id`, `correlation_id`, tenant, wallet, and relevant business objects.
- `decision_at`, lot expiration, reservation deadline, and policy version.
- Outcomes such as `INSUFFICIENT_ELIGIBLE_CREDIT`, `RESERVATION_TIMED_OUT`, `IDEMPOTENCY_CONFLICT`.
- Allocated lots, quantity deltas, and ledger references.
- For extensions/compensatory grants: requester, approver, and justification.

Do not log access tokens or full sensitive payloads. Returned errors must not leak wallet details outside the caller's permissions.

Useful metrics include expiration job lag, uncleaned overdue reservations, ledger reconciliation errors, idempotency conflicts, lock wait durations, and captures rejected due to deadline. A delayed job may not affect spending enforcement when time checks remain sound, yet it still needs monitoring so UI display and reporting stay within SLAs.

Balance caches should include `calculated_at` and `next_change_at` where determinable. A cache can become stale simply as time passes without any write events. Spending APIs must always re-decide against authoritative data.

Credit expiration is protected when time, state, ownership, and credit quantities participate together in an atomic decision; retries, delayed jobs, and refund/cancel sequences will not create unauthorized usage entitlements outside policy.
