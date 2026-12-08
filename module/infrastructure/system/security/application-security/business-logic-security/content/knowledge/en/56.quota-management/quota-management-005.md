# Quota overrun handling: handling quota overruns while keeping business logic intact

## 1. A quota overrun is a condition requiring a handling workflow

In the **Quota Management** chapter, a quota limits the usage of a resource by subject, scope, and time period. For example: a tenant may use at most 1,000 processing units in a period, a project may store a given volume of data, or a user may create a number of tasks under a granted plan.

**Quota overrun handling** is how the system reacts when usage or committed exposure exceeds the permitted threshold. It is not just returning an error for the next request. The system must also account for already consumed resources, handle running tasks, prevent further accumulation, reconcile figures, and recover under proper authority.

Running example:

~~~text
Tenant ACME has processing quota for a period:
  Base quota: 1,000 units
  Confirmed used: 900
  Currently reserved for tasks: 80
  Remaining admissible under hard limit mode: 20
~~~

A request needing to reserve 30 units must be blocked before the task starts. However, if an already running task reports actual consumption higher than its reserved amount, the system must record that fact and handle the overrun; it cannot simply return an error and pretend the resource was never used.

This lesson focuses on business invariants, state machines, object-level authorization, transactions, idempotency, and logic abuse scenarios. Quota here is a business resource usage right, not merely an infrastructure memory or rate limit.

## 2. Distinguishing quota exhaustion, quota overrun, and intentional soft overrun

### 2.1. Quantities to keep distinct

Consider a quota window within the same tenant, subject, resource type, and unit:

- `L`: granted base quota.
- `H`: effective admission ceiling under policy.
- `C`: confirmed actual usage.
- `R`: total amount currently reserved for unsettled work.
- `E = C + R`: total used and committed exposure.
- `x`: amount to reserve for a new command.

Admission condition under the ceiling:

~~~text
x > 0
C >= 0
R >= 0
C + R + x <= H
~~~

Remaining admissible capacity:

~~~text
available = max(0, H - C - R)
~~~

Calculations must use sufficiently wide integer types with overflow checks. Displaying available as 0 when quota is exhausted does not justify erasing or rounding away over-ceiling usage.

### 2.2. Three distinct situations

| Situation | Example | Meaning |
| --- | --- | --- |
| Request has insufficient room | `E = 980`, `H = 1,000`, request `x = 30` | Reject the new command; does not mean current figures have already overrun |
| At ceiling | `E = H` | Admit no further positive amounts |
| Over ceiling | `E > H` | Commitments or usage exceed ceiling; requires root-cause and state handling |

Separate tracking may be needed:

~~~text
actual_overrun = max(0, C - H)
committed_overrun = max(0, C + R - H)
~~~

If committed overrun is positive while actual overrun is 0, part of the issue still lies in open commitments. Never assume all commitments can be cancelled immediately, because the underlying work may already have executed.

### 2.3. Soft limits must have concrete bounds

In hard limit mode:

~~~text
H = L
~~~

In controlled soft-overrun mode:

~~~text
H = L + G
~~~

`G` is an authorized soft-overrun budget with a defined scope and expiration. Exceeding `L` without exceeding `H` may be permitted by policy; exceeding `H` is a separate condition.

Do not implement soft limits as "if out of quota, grant a little more" per request. If every retry receives another increment, users can turn a finite budget into an infinite one.

If the system only alerts without a hard ceiling, state clearly that it is an advisory or metered quota. Never advertise a "never overruns" guarantee while only aggregating usage after jobs finish.

### 2.4. Quota is not a rate limit

Rate limits typically regulate request velocity over a short interval. Business quotas govern resource consumption rights and may depend on period, contract, project, or user.

Someone sending few requests that are each very expensive can still overrun quota. Conversely, many small requests may hit a rate limit even while total resource capacity remains sufficient.

The two mechanisms complement each other; throttling request frequency does not replace reserving and settling resources.

## 3. Business invariants in normal operation and during overrun

### 3.1. Conserving usage and commitments

In a strict reservation flow where no task consumes beyond its hold:

~~~text
C >= 0
R >= 0
C + R <= H
~~~

When reserving `q`:

~~~text
Condition: q > 0 and C + R + q <= H
R' = R + q
~~~

When a task holding `q` settles with actual usage `a`:

~~~text
Normal condition: 0 <= a <= q
C' = C + a
R' = R - q
E' = E - q + a
~~~

If `a <= q`, total used plus reserved does not rise past the ceiling simply by settling. The unspent `q - a` is no longer held and becomes available capacity again.

When cancelling a task proven not to have consumed:

~~~text
R' = R - q
C' = C
~~~

Do not apply this cancellation formula to a task that may have run without reporting its outcome yet.

### 3.2. Recording reality even when it is an overrun

If reliable confirmation reports `a > q`, the actual result is:

~~~text
C' = C + a
R' = R - q
E' = E + (a - q)
~~~

The result may exceed `H`. The system must preserve usage evidence, block further consumption per policy, and route the condition into handling. Never store `min(a, q)` to make balances look compliant.

Raw usage event storage can be separated from quota projections. What matters is that consumption data is durably accepted and reconciled; an update error must not discard real usage events.

If a counter's data type lacks sufficient range, provide a dedicated evidence-intake path and alert so data is never lost. Type limits are never a reason to drop consumption.

### 3.3. Never erase consumption to "fix" an overrun

The following actions typically hide bugs rather than resolving them:

- Setting `C = H` when actual usage is higher.
- Resetting `C = 0` when an alert fires.
- Deleting active reservations to inflate available capacity.
- Deleting duplicate events without distinguishing duplicates from real separate runs.
- Shifting usage onto another tenant or period to avoid alerts.

If a measurement was genuinely wrong, fix it with an authorized adjustment referencing the original evidence and reason. If granting additional quota validly, update the authorized budget per policy; never pretend already consumed resources never existed.

### 3.4. Distinguishing new-admission preconditions from storing overrun state

An incident-capable database must be able to represent `C + R > H` when:

- The ceiling was validly lowered below existing commitments.
- Late measurements reveal consumption exceeded estimates.
- Reconciliation uncovers an execution path that previously bypassed checks.

Therefore, do not blindly place `C + R <= H` constraints on every row in ways that prevent recording reality. Keep non-negativity checks while enforcing the no-overrun condition on the **new-work admission** path.

If a product chooses a strict model that refuses to store overrun states in the quota table, it still requires a durable usage ledger or exception queue alongside a corresponding admission blocker. Never simply reject storing telemetry.

## 4. Causes of quota overrun and trust boundaries

### 4.1. Input abuse and execution paths

The client must never self-assert:

~~~json
{
  "tenantId": "other-tenant",
  "currentUsage": 0,
  "actualCost": 0,
  "quotaLimit": 999999,
  "isTrusted": true,
  "ignoreQuota": true
}
~~~

Tenant and subject come from the authoritative context. Limits come from the active policy. Actual usage comes from an authenticated metering system, never from arbitrary caller declarations.

The client may choose the task or input parameters. The server must translate them into a reservation quantity using controlled formulas or budgets.

If a cost ceiling cannot be known upfront, grant in increments, check at checkpoints, or accept a bounded, explicitly defined overrun risk. Reserving an "estimated cost" without bounding execution does not provide a hard-limit guarantee.

### 4.2. Common overrun paths

| Cause | How it happens | Required control |
| --- | --- | --- |
| Non-atomic read-then-write | Two requests both see remaining quota | Transaction, lock, or conditional update |
| Retries spawning duplicate work | Client does not know prior command succeeded | Idempotency and operation identity |
| Duplicate settlement | Same usage event applied multiple times | Unique constraint and conditional state transition |
| Negative values | Negative reservation inflates available | API and database range checks |
| Bypassed endpoint | Legacy flow or internal task skips reservation | Shared command boundary for all effect paths |
| Actual cost exceeds hold | Job consumes more than granted budget | Executor enforcement or incremental grants |
| Delayed telemetry | Usage added only after completion | Upfront reservation or bounded overrun model |
| Limit reduction | New plan is lower than current usage | Ceiling-reduction workflow and overrun state handling |
| Broken period rollover | Resetting row with unsettled jobs | Immutable period identity and attribution rules |
| Early release on timeout | Job still runs after reservation is returned | Uncertain state and stale-worker fencing |

### 4.3. Authorization by quota and object

An actor permitted to manage project P1 cannot automatically raise the tenant quota or release reservations belonging to project P2.

Every operation must verify:

- The quota belongs to the right tenant, subject, and resource type.
- The actor is authorized to create work on the target resource.
- The actor has permission to cancel that task if cancellation is requested.
- The telemetry source is authorized to report usage for that job type.
- Raising ceilings, enabling grace, or correcting measurements has proper authority and approval.

A service role is not a license to bypass quota. Services must still operate within the assigned tenant and task scope.

## 5. Admission gate and reservation state machine

### 5.1. Separating arithmetic state from the control gate

An admission gate can be used:

~~~text
OPEN         : evaluated for new work if remaining capacity suffices
BLOCK_NEW    : blocks new consuming work
RECONCILING  : undergoing reconciliation; still blocks new work
CLOSED       : no longer accepts new work in this scope/period
~~~

`OPEN` does not mean every request succeeds; `C + R + x <= H` remains mandatory.

`BLOCK_NEW` does not mean blocking every API. The system must usually still allow status reads, settlements, cancellation confirmations, valid releases, and authorized remediation actions. Blocking settlement traps figures and impedes recovery.

A state transition model:

~~~mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> BLOCK_NEW: Overrun detected or containment needed
    BLOCK_NEW --> RECONCILING: Reconciliation started
    RECONCILING --> OPEN: Remediated and verified eligible
    RECONCILING --> BLOCK_NEW: Not yet eligible
    OPEN --> CLOSED: New intake ended
    BLOCK_NEW --> CLOSED: Scope closed
~~~

Normal quota exhaustion can be derived from counters without declaring an incident. However, an actual-overrun alert may require blocking new admissions even while counters are being reconciled.

### 5.2. Reservations must have identity and lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> HELD: Reservation succeeded
    HELD --> RUNNING: Executor granted start authority
    HELD --> CANCELLED: Proven unstarted and safely cancelled
    RUNNING --> SETTLED: Actual usage recorded
    RUNNING --> UNCERTAIN: Outcome unknown
    UNCERTAIN --> SETTLED: Usage determined
    UNCERTAIN --> CANCELLED: Proven no consumption occurred
    SETTLED --> [*]
    CANCELLED --> [*]
~~~

In this lesson's single-settlement model, a reservation in `HELD`, `RUNNING`, or `UNCERTAIN` still contributes its held amount to `R`. After `SETTLED` or `CANCELLED`, that amount leaves `R`.

If partial settlements are permitted, a separate model is needed for cumulative settled amount and remaining hold. Do not subtract the entire reservation repeatedly on every partial usage update.

### 5.3. Timeout does not prove the task did not run

After a timeout calling an executor, the following can occur:

~~~text
Executor received the command and ran.
Response was lost.
Server assumed it did not run and released the reservation.
Client submits another job using the newly freed quota.
~~~

The result is the same quota portion backing two jobs.

When outcome is unknown, keep state `UNCERTAIN` and query or reconcile. Never release solely because elapsed time passed.

To cancel an expired hold safely, ensure the executor can no longer start under the old authority. This may require state transition checks before execution, generation-stamped leases, and fencing enforced at the resource consumption point. Merely writing "lease expired" in a database does not prevent a stale worker from calling an external system.

### 5.4. Do not assume every task is cancellable

A started job may only stop at a checkpoint, or may not be cancellable immediately. If cancelled successfully, actual consumed usage must still be settled before returning any excess hold.

A "cancel requested" action does not equal "cancelled with 0 usage." The system must distinguish these two outcomes in APIs and audits.

## 6. Preventing further accumulation with transactions

### 6.1. Reserve before running

A safe flow for hard quota:

1. Authenticate actor, tenant, and resource permissions.
2. Calculate reservation amount from server policy.
3. Open a transaction and claim idempotency processing rights.
4. Lock the quota window and related limits in a stable order.
5. Check period, gate state, effective ceiling, and remaining capacity.
6. Increment `R`, create reservation, write audit/outbox.
7. Commit before handing the job to the executor.

If the outbox delivers multiple times, the executor must recognize the same operation or reservation so it never runs two jobs for one hold.

Do not hold SQL locks while waiting for an executor or external service to respond. A local transaction cannot roll back resources already consumed in another system.

### 6.2. Minimal quota window schema

~~~sql
CREATE TABLE quota_window (
    tenant_id UUID NOT NULL,
    quota_id UUID NOT NULL,
    window_id UUID NOT NULL,
    subject_id UUID NOT NULL,
    meter_code TEXT NOT NULL,
    unit_code TEXT NOT NULL,
    period_start TIMESTAMPTZ NOT NULL,
    period_end TIMESTAMPTZ NOT NULL,
    base_limit_units BIGINT NOT NULL CHECK (base_limit_units >= 0),
    hard_limit_units BIGINT NOT NULL CHECK (hard_limit_units >= 0),
    used_units BIGINT NOT NULL DEFAULT 0 CHECK (used_units >= 0),
    reserved_units BIGINT NOT NULL DEFAULT 0 CHECK (reserved_units >= 0),
    admission_gate TEXT NOT NULL CHECK (
        admission_gate IN ('OPEN', 'BLOCK_NEW', 'RECONCILING', 'CLOSED')
    ),
    revision BIGINT NOT NULL CHECK (revision > 0),
    PRIMARY KEY (tenant_id, quota_id, window_id),
    CHECK (period_end > period_start),
    CHECK (hard_limit_units >= base_limit_units)
);
~~~

This schema illustrates the `H >= L` policy. If a product has another enforced ceiling lower than base entitlement, model it separately rather than distorting the meaning of these two fields.

There is no `used + reserved <= hard_limit` total constraint because the table must be able to represent detected overruns. Foreign keys to subjects, reservations, and policy sources must still be added in a full implementation.

If two quota windows have different IDs while representing the same scope and period, users can receive double capacity. Window creation needs a unique business key matching how the product identifies quotas and periods.

### 6.3. Conditional update

After locking and evaluating the period with trusted time, increment the reservation:

~~~sql
UPDATE quota_window
SET reserved_units = reserved_units + :units,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND quota_id = :quota_id
  AND window_id = :window_id
  AND admission_gate = 'OPEN'
  AND :units > 0
  AND (
      used_units::NUMERIC
      + reserved_units::NUMERIC
      + CAST(:units AS NUMERIC)
  ) <= hard_limit_units::NUMERIC
RETURNING reserved_units, revision;
~~~

Use a sufficiently wide numeric type in the conditional addition so a large overrun state cannot overflow the check expression. For rows bounded by `BIGINT`, the assigned reservation must also stay within range.

Exactly one row must be updated. Otherwise, roll back and return an appropriate error; never create a reservation or dispatch a job after the update fails.

Creating the reservation, idempotency record, audit, and outbox must share the transaction. A unique constraint on operation reference stops two different HTTP keys from creating two reservations for the same business job.

If tenant, project, and user quotas all exist, all conditions must be enforced. Within the same database, lock rows in a stable order and update in one transaction; if any level fails, roll back everything.

## 7. Settling when usage exceeds reserved amount

### 7.1. Accepting authoritative measurements

A usage event must bind to:

- Tenant and reservation or operation.
- Meter, unit, and quota window.
- Measurement source identifier, measurement reference, and result version.
- Actual usage along with evidence needed for reconciliation.

Never take `actualUnits` from a regular client and lower costs at their request. If an external source sends events, authenticating the source is not enough: verify the event belongs to the right job, tenant, and purpose.

The reference model assumes one final outcome per reservation. If a source later amends a result, that is a separate audited adjustment flow, never an arbitrary overwrite.

### 7.2. Settlement algorithm

Within a transaction:

1. Lock the quota window then reservation in the global order.
2. Check whether the event or business reference has already been applied.
3. If the reservation is already settled, compare contents and either return the old result or report a conflict.
4. Verify actual usage and that state permits settlement.
5. Increase `C` by actual usage, decrease `R` by the exact held amount of the reservation.
6. Mark the reservation `SETTLED` and write to the ledger.
7. If the new exposure exceeds `H`, close the admission gate per policy and record an incident/outbox event.
8. Commit everything.

Pseudocode sketch:

~~~java
SettlementResult settle(TrustedMeasurement measurement) {
    return transactions.required(() -> {
        QuotaWindow quota = quotas.lock(measurement.quotaKey());
        Reservation reservation = reservations.lock(
            measurement.tenant(), measurement.reservationId()
        );

        measurementPolicy.requireMatches(reservation, measurement);

        if (reservation.isSettled()) {
            return settlements.requireSameAndReplay(reservation, measurement);
        }

        settlementPolicy.requireFinalizable(reservation, measurement);

        long actual = measurement.actualUnits();
        long held = reservation.heldUnits();

        long newUsed = Math.addExact(quota.usedUnits(), actual);
        long newReserved = Math.subtractExact(quota.reservedUnits(), held);
        if (newReserved < 0) {
            throw new ReconciliationRequired();
        }

        quotas.recordSettlement(quota, newUsed, newReserved);
        reservations.markSettled(reservation, measurement);
        ledger.appendUsage(measurement, held);

        if (exposure.exceeds(newUsed, newReserved, quota.hardLimitUnits())) {
            quotas.blockNewWork(quota, "ACTUAL_USAGE_OVERRUN");
            outbox.appendQuotaOverrun(quota, reservation);
        }

        return SettlementResult.recorded(reservation.id());
    });
}
~~~

`exposure.exceeds` must use overflow-safe arithmetic. Accepted measurements must have durable storage if the transaction cannot settle immediately, so reconciliation never loses data.

This snippet does not depict all permission checks or schemas. It emphasizes that **recording real usage and blocking further accumulation** are two actions that must happen together.

### 7.3. Example where usage exceeds reservation

~~~text
Before settlement:
  H = 1,000
  C = 900
  R = 80, where reservation Q holds 60
  E = 980

Q reports final usage of 100:
  C' = 900 + 100 = 1,000
  R' = 80 - 60 = 20
  E' = 1,020

actual_overrun = 0
committed_overrun = 20
~~~

Confirmed usage has not crossed the ceiling yet, but 20 units of commitment remain unbacked by the current ceiling. The system must block new commands and determine the state of the remaining commitment.

If that commitment is proven unstarted and safely cancellable, its hold can be returned per workflow. If it has run, settle actual usage. Do not assume setting available to 0 resolves everything.

### 7.4. Upholding a hard limit when cost is unknown upfront

Three approaches to consider depending on resource type:

- Reserve an upper bound upfront that the executor enforces.
- Split work into chunks; each chunk must receive allocated budget before running.
- Use a bounded overrun policy that explicitly records risk and handling rules.

Reserving a low estimate and letting a job run unboundedly is not a hard quota. If a job can perform arbitrary work once admitted, counter precision cannot prevent resource exhaustion.

## 8. Incident workflow when an overrun is detected

### 8.1. Step 1 — Contain the right scope

Identify the tenant, subject, meter, unit, and quota window in overrun. Block new admissions within the scope requiring protection; do not blindly suspend all tenants or all features.

For example, overrunning processing quota on project P1 need not prevent users from reading already generated results, viewing invoices, or deleting their own data per permissions.

If balance computation paths are unreliable, keep the gate in `RECONCILING`. Never continue granting new resources simply because the last cached balance looked positive.

### 8.2. Step 2 — Preserve evidence and take a consistent snapshot

Collect:

- Policy version and ceiling change history.
- Used, reserved, and revision counters.
- Open reservations and executor states.
- Received, applied, and pending usage events.
- Ledger entries, idempotency records, and operation references.
- Running or uncertain commands.

When comparing multiple tables, read in a consistent snapshot or via a reconciliation protocol with clear watermarks. Reading each table at different times allows in-flight commits to trigger false alarms.

Do not delete data to shrink the incident before determining which evidence must be retained.

### 8.3. Step 3 — Classify the root cause

| Root cause category | Question to answer | Primary remediation |
| --- | --- | --- |
| Duplicate records | Was the same business effect counted twice? | Evidenced adjustment and fix deduplication |
| Actual usage higher than expected | Did executor consume past budget? | Record actuals, block new work, fix budgeting mechanism |
| Ceiling lowered | Was the change approved and timed properly? | Limit-reduction workflow or valid budget addition |
| Unknown commitments | Has the task started or consumed? | Query executor, keep `UNCERTAIN` state |
| Quota-bypassing path | Which endpoint or service creates resources without holds? | Restrict write path and route through shared command boundary |
| Misattribution | Does event match tenant, meter, unit, period? | Fix attribution via traceable adjustment |
| Corrupted materialized state | Do ledger and counter disagree? | Rebuild projection via controlled procedure |

Do not fix counters the same way for every cause. A duplicate event and a genuinely over-consuming task require different remedies.

### 8.4. Step 4 — Resolve open work

For each reservation:

- `HELD` and proven unable to start: may be cancelled via the safe mechanism.
- `RUNNING`: request stop if policy and executor permit, then settle consumed amount.
- `UNCERTAIN`: query or reconcile; never assume 0 usage automatically.
- `SETTLED`: never release hold a second time.
- Mismatched events: route into reconciliation queue; never attach arbitrarily to the sender's quota.

Consumed resources cannot be reclaimed merely by flipping database states. If resources persist like storage volume, reducing usage requires a workflow on the real resource respecting ownership and data-protection policy.

### 8.5. Step 5 — Select authorized measures

Options can include:

- Waiting for a new period under quota granting policy.
- Increasing budget or granting bounded, approved grace.
- Safely cancelling unexecuted work.
- Stopping or downsizing remaining work at checkpoints.
- Correcting figures via adjustment entries when measurement error is proven.
- Keeping new admissions blocked until committed exposure fits.

A system-bug incident is not a reason to give clients permission to raise quotas. Allowing users to request reviews or plan upgrades does not mean accepting a client-sent `newLimit` as authoritative.

Nor should user data be auto-deleted to reduce usage. For valuable resources or data with retention obligations, such decisions require proper policy and authority.

### 8.6. Step 6 — Reopen conditionally

Reopen only after:

1. The cause of invalid grants has been contained or fixed.
2. Authoritative sources and required reconciliations are clear.
3. Counters, ledger, and reservations match the model.
4. Active policy permits new admissions.
5. All mandatory blocking states are resolved.

Gate-reopening updates must be conditional on revision and re-checked in a transaction. A "resume" command approved against a stale snapshot must not ignore newly increased usage.

Even after the gate returns to `OPEN`, every new request must still check remaining capacity. `E = H` can be a consistent state while still admitting no positive amounts.

Notifications to users and monitoring should state clearly whether the scope is blocked, topped up, or reconciling. Never report "recovered" solely because an incident script finished running.

## 9. Ceiling reductions, period transitions, and distributed environments

### 9.1. Lowering limits below committed exposure

Suppose:

~~~text
C = 700
R = 200
Old H = 1,000
Target H = 600
~~~

There is no valid counter edit that turns 900 into less than 600 while resources and commitments still exist.

Two policies are typically designed:

- Schedule the lower ceiling to apply once usage conditions fit.
- Apply the new ceiling immediately, keep real numbers, and block new admissions in an overrun state.

If choosing the second option, committed overrun is 300 at the time of change. That can be an expected policy consequence rather than an attack, but still requires handling in-flight work and user experience.

Do not silently raise the ceiling to `max(target_H, C + R)` and claim the quota was lowered. If keeping a transitional limit, model it explicitly as a time-bounded transitional policy with a clear basis.

When grace expires, lowering `H` back down requires the same analysis. Never reset grace each time the user submits a new request.

### 9.2. Every period has an immutable identity

Do not reset the same counter row to 0 while old-period tasks await settlement.

Reference model for intake-timed tasks:

- Reservations bind to the window at grant time.
- Final usage settles to the exact window of the reservation.
- Windows closed to new admissions still allow valid settlements and adjustments.
- New periods have their own window IDs and budgets.
- Never use telemetry arrival date to shift old usage into a new period.

If resources are billed by actual runtime intervals—such as each execution interval needing its own budget—split them by the measurement rules and respective periods. Never use an "everything belongs to start period" rule to stretch an unbounded task across periods.

All intake endpoints must check period time using a trusted clock. A client holding an old window ID must not keep creating reservations after the period closes.

### 9.3. Local counters do not protect global quota

A `synchronized` lock inside one Java process does not stop another instance from granting resources. Per-node counters can also jointly overspend shared quota.

If every node caches "100 remaining," multiple nodes can each grant 100 unbeknownst to one another. Global hard limits require either:

- One authoritative atomic update point; or
- Sub-budget/lease allocations under a total-budget-preserving protocol.

With sub-budgets, the central allocator must reserve or deduct the entire delegated chunk before nodes consume it. Unsettled total budgets must not be forgotten just because a node disconnects.

Leases must carry identity, limit, generation, and revocation rules. Never re-grant the same chunk to another node while the old node can still spend without fencing.

### 9.4. Asynchronous metering requires an explicit risk model

If work runs before telemetry arrives, the system can consume extra capacity while metrics are in flight. Overrun depends on consumption rate limits, running work, and already granted but unreported budgets.

You cannot derive a finite upper bound solely from "syncing every 10 seconds" if work executed during those 10 seconds is unbounded.

If adopting this model, specify clearly:

- Which sources may consume.
- Maximum budget or rate enforced at each source.
- Unobserved in-flight consumption.
- Containment behavior when connectivity drops.
- Conditions for halting new intake and recovering.

For quotas requiring strict overrun prevention, prefer upfront reservations or budgets enforced before effects occur.

## 10. Idempotency, ledger, and events

### 10.1. Distinct identities solve distinct problems

| Identity | Protects against |
| --- | --- |
| HTTP idempotency key | Client retries of the same request |
| Operation reference | Same business job created repeatedly under different keys |
| Reservation ID | Binding held budget to the job |
| Usage/settlement reference | Same consumption outcome applied multiple times |
| Event ID | Identifying a single technical event emission |
| Adjustment reference | Same adjustment re-applied on retry |

Uniqueness on event ID alone is insufficient if two different event IDs describe the same final outcome for one reservation.

Same key with different payload must be rejected. Same settlement reference with different measurements must enter conflict or measurement-correction workflows rather than silently taking last-write-wins.

### 10.2. Durable writes alongside effects

One reservation links:

~~~text
Operation accepted
Reservation created
Quota reserved increased
Idempotency result stored
Audit/outbox appended
~~~

All share the same local transaction. Similarly, settlement binds usage, hold reduction, reservation state, and deduplication evidence.

If a consumer marks an event "processed" first and the quota update transaction fails, retries may drop data. If writing an inbox record first for later processing, the inbox needs explicit states and recovery mechanisms.

Outboxes help dispatch jobs or notifications after commit. Consumers must still tolerate redelivery; never infer system-wide "exactly once" merely because an outbox exists.

### 10.3. The ledger must preserve reasons for change

Business entry types may include:

~~~text
RESERVE
SETTLE
CANCEL_CONFIRMED
LIMIT_CHANGED
GRACE_GRANTED
USAGE_CORRECTED
GATE_BLOCKED
GATE_REOPENED
~~~

Each entry requires tenant, quota/window, operation or reservation, actor/source, delta, relevant revision, and reason.

Correcting a bad measurement can decrease usage projections, but requires an authoritative source and reference to the original record. A "refund quota" request from a user does not by itself prove the original measurement was wrong.

If granting complimentary resources is a compensation policy, represent it as a separate budget grant. Never turn it into erasing real consumption history.

### 10.4. Reconciliation equations

In the single-settlement model:

~~~text
quota.reserved_units
  = SUM(held_units of reservations in HELD, RUNNING, or UNCERTAIN)

quota.used_units
  = SUM(settled usage
        plus/minus approved adjustments per model)

Each valid operation
  → at most one reservation per policy

Each SETTLED reservation
  → has exact final settlement outcome or valid amendment history
~~~

Sums may require wider types than individual row columns. Reconciliation results must carry tenant, meter, unit, and window scope; mixing them can yield a plausible total that is wrong in business terms.

Distinguish broken invariants from honestly recorded overrun states. Counters and ledger may match perfectly while `C + R > H`; the issue then is committed exposure or policy, not necessarily addition bugs.

## 11. API contract and blocked behavior

### 11.1. Return enough detail for clients to act

Example response for a new command with insufficient quota:

~~~json
{
  "code": "QUOTA_EXHAUSTED",
  "meter": "PROCESSING_UNITS",
  "windowId": "window-123",
  "requestedUnits": 30,
  "availableUnits": 20,
  "admission": "DENIED",
  "nextAction": "REDUCE_WORK_OR_WAIT_FOR_CONFIRMED_CAPACITY"
}
~~~

Do not promise the client that retrying after an arbitrary interval will succeed. Quota may be freed when jobs finish, but that timing may be unpredictable.

Return balance details only when the actor is permitted to read that quota. For subjects outside the tenant, never disclose another's usage, limits, or reservations.

### 11.2. Distinguish business errors from unknown state

| Illustrative code | Meaning |
| --- | --- |
| `QUOTA_EXHAUSTED` | Insufficient remaining capacity for new command |
| `QUOTA_OVERRUN_BLOCKED` | New intake blocked due to overrun or incident handling |
| `QUOTA_RECONCILING` | Reconciliation required before admitting work |
| `RESERVATION_RESULT_UNCERTAIN` | Unable to determine whether task consumed |
| `SETTLEMENT_CONFLICT` | Settlement result disagrees with stored evidence |
| `IDEMPOTENCY_KEY_REUSED` | Old key reused for different payload |
| `QUOTA_WINDOW_CLOSED` | Period no longer accepts new work |
| `QUOTA_STATE_UNAVAILABLE` | Unable to read authoritative state |

You may use `409` for business conflicts or `429` for a time-window limit policy if that is the chosen API contract. Do not assume all quotas have a guaranteed retry time or must share the same status code as rate limits.

A system error leaving quota state unknown should not be presented as "out of quota" when the truth is unknown. Return a temporary error and keep new intake safe.

### 11.3. Retries must not worsen the situation

Clients should keep the same key and payload when intake results are unclear. The server replays the existing reservation/operation rather than creating new work.

If prior intake succeeded and the job is `UNCERTAIN`, retries must not reset it to `HELD` and dispatch it again as a new job.

Remediation commands such as raising ceilings, granting grace, correcting measurements, or reopening gates also need duplicate protection. A "Retry" button in an admin UI must not grant extra budget on each click.

### 11.4. Observability by business impact

Useful indicators include:

- Actual overrun and committed overrun levels.
- Count and age of reservations in uncertain state.
- Frequency of settlements where actual exceeded hold.
- Rate of idempotency or operation reference conflicts.
- Telemetry, outbox, and reconciliation lag.
- Execution paths lacking corresponding reservations.
- Grace grants or ceiling changes near overrun events.
- Count of rejected new commands by tenant/meter.
- Time from overrun detection to containment and recovery.

Do not put tokens, measurement source secrets, or unnecessary sensitive data into logs. Alerts and audits must carry correlation IDs to reconstruct action chains.

## 12. Logic attack test cases

Verify both responses and committed state. Returning the right error while still deducting quota or running the executor is a failure.

### 12.1. Value ranges and authorization

| Test case | Action | Result to prove |
| --- | --- | --- |
| Negative or zero hold | Send directly in payload | Does not increase available or create consuming job |
| Huge values | Use values near type limits causing sum overflow | Does not wrap negative or bypass checks |
| Another tenant's quota | Swap quota/window ID | Cannot read or modify out-of-scope data |
| Another user's reservation | Send unauthorized cancel/settle request | Does not release or assign usage to wrong subject |
| Spoof actual cost | Client sends usage as 0 | Does not replace authoritative measurement |
| Spoof ignoreQuota | Add internal flag to payload | Does not bypass policy |
| Legacy endpoint | Create same resource type via alternate path | Cannot produce effects without valid budget |
| Spoof grace approval | Send increase and approved flag | Does not grant new ceiling from client claim |

### 12.2. Two requests contending for remaining capacity

~~~text
Initial:
  H = 100
  C = 0
  R = 0
  Gate OPEN

Two distinct operations both reserve 80.

Expected:
  Exactly one reservation of 80 succeeds.
  The other reservation is rejected.
  R = 80, C = 0.
  Only one execution intent is committed.
~~~

Run on a database with transaction semantics matching deployment. Use barriers/latches to create contention; mock repositories or sequential calls do not prove atomicity.

If tenant and project limits exist, test a case where project capacity suffices but tenant capacity does not. Never hold quota at one level and fail at another without rolling back.

### 12.3. Retries and duplicate settlement

**Same key, same payload:** one reservation and one job. All successful intake responses point to the same identity.

**Same key, different payload:** report conflict, accept no additional work.

**Different keys, same operation:** one reservation by business identity.

**Same usage event repeated:** `C` increments once and `R` decrements once.

**Different event IDs, same reservation outcome:** never apply a second time.

**Same settlement reference, different actual units:** never overwrite arbitrarily; enter conflict or adjustment flow.

Do not use `R = max(0, R - q)` to mask duplicate settlements or cancellations. Non-negativity assertions must accompany proof that transitions occur only once.

### 12.4. Exceeding holds and changing ceilings

**Case A — Actual usage exceeds hold**

Use the example `H = 1,000, C = 900, R = 80`; settle a 60-unit reservation with actual 100.

Expected:

- `C = 1,000, R = 20`.
- Committed overrun is 20.
- Ledger records exact actual 100.
- Gate blocks new commands per policy.
- Corresponding overrun event or incident record exists.

**Case B — Lower ceiling below exposure**

Lower `H` from 1,000 to 600 when `C + R = 900` via a valid decision. Figures are not truncated to 600; admission state and handling follow policy.

**Case C — Replayed grace**

Submit the same grace grant repeatedly using different keys or events. Ceiling increases only by the approved count; never re-add the same benefit.

**Case D — Grace expires while jobs run**

Let grace expire while work is still running. Do not erase usage or reservations; apply the designed ceiling-transition and new-blocking workflow.

### 12.5. Timeouts and competing cancellations

~~~text
Server dispatches run command.
Executor starts but response drops.
Timeout handler runs.
Client retries or requests cancellation.
~~~

Expected:

- Reservation stays held or transitions to `UNCERTAIN`.
- Full quota is not auto-returned solely on timeout.
- No second job is created for the same operation.
- If the executor consumed, an actual-settlement path exists.
- Release occurs only after confirming a safe state.

Race cancel and start-execution commands on the same reservation. If cancel wins, the stale executor must not proceed under lost authority. If execution wins, cancel must not claim zero usage without proof.

### 12.6. Late events and period transitions

- Old-period usage arriving after new period opens: recorded to the right window without deducting the new budget.
- `CLOSED` window: still permits valid settlements for old work.
- Client sends old window ID for new work: blocked by time and state checks.
- Event mismatching reservation: never silently dropped or attached to an arbitrary quota.
- Task spanning period boundary: attributed per chosen measurement policy.
- Worker reopens gate with stale revision: never ignores newer usage or policy.

### 12.7. Mid-step failures

Inject failures at:

1. After incrementing hold, before inserting reservation.
2. After inserting reservation, before writing outbox.
3. After committing intake, before sending response.
4. After executor accepts command, before saving local outcome.
5. After incrementing used, before decrementing reserved or closing reservation.
6. After writing overrun event, before commit.
7. After granting grace, before completing idempotency result.
8. After dispatching outbox, before marking sent.

For pre-commit failures, no partial state remains. For post-commit failures or unclear external outcomes, retries must locate the old identity or enter reconciliation. Consumers receiving duplicate events produce no extra effects.

Verify actual executor or integration environment state when needed; checking database row counts alone does not prove external jobs were not executed twice.

### 12.8. Action sequences and invariant testing

Generate sequences:

~~~text
Reserve → retry → start → timeout → reconcile → settle
→ reduce limit → grant grace → duplicate event
→ close window → late usage → reopen attempt
~~~

After every committed step, verify:

- `C` and `R` are non-negative and match the ledger.
- Sum of open reservations equals `R`.
- No over-ceiling admissions occur when hard policy applies.
- Real usage is never erased to hide an overrun.
- One operation produces no multiple effects.
- Periods, tenants, meters, and units are never mixed.
- Every gate reopening or ceiling increase has a current valid basis.
- Failed commands leave no partial side effects.

In a strict model, starting from `C + R <= H` with no ceiling reductions and all actuals within holds, valid reserve/settle/cancel operations must preserve that invariant. This is a useful property for model-based testing.

## 13. Design flaws to catch during review

| Problematic design | Consequence | Fix direction |
| --- | --- | --- |
| Checking in UI then letting API run | Clients can bypass it | Enforce conditions at server command boundary |
| Reading remaining then writing new number | Races or lost updates | Transactions and atomic updates |
| Adding usage only after job finishes | Committed resources invisible | Reservations or enforced budgets |
| Timeout auto-refunds quota | Old and new jobs share budget | `UNCERTAIN`, lookup, and proper fencing |
| Rejecting storage when actual exceeds hold | Consumption truth lost | Durable intake, settlement, and overrun handling |
| Clamping used to limit | Masks overrun | Keep actuals, adjust with evidence |
| Blocking settlement because quota overran | Cannot close or reconcile | Separate new intake from recording old work |
| Granting grace on every retry | Unbounded ceiling inflation | Identified benefits and finite budgets |
| Resetting same counter at period start | Old events corrupt new balance | Immutable window identity |
| Per-process caches or locks guarding shared quota | Multiple instances over-grant | Global atomic point or conserved sub-budgets |
| Reopening gate solely on "incident done" flag | Ignores current state | Check policy, figures, and revision under transaction |
| Deleting user data to lower usage | Unintended resource loss | Resource workflows bound by permissions and policy |

## 14. Design completeness criteria

A quota overrun handling mechanism must answer clearly:

- Which resource does the quota measure, for whom, in what unit and period?
- How do base quota and enforced ceiling differ?
- Which reservation or budget backs in-flight work?
- When actual usage exceeds hold, how is evidence recorded and the admission gate updated?
- Do timeouts, cancellations, and unknown outcomes release quota safely?
- Which identities deduplicate retries at each step?
- Do ceiling reductions and grace expirations account for existing commitments?
- Which window are late events attributed to?
- Who is authorized to raise quota, amend measurements, or reopen gates?
- Can ledger, counters, and executor state be reconciled without erasing truth?

Safe overrun handling requires **blocking policy-violating new commitments, preserving actual consumption, and recovering under proper authority**. Transactions and idempotency protect state transitions; reservations clarify committed exposure; reconciliation resolves unknown outcomes and overruns without turning balance edits into a new abuse vector.
