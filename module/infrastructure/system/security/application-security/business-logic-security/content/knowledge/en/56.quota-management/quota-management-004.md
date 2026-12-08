# Quota reset period: resetting periodic limits without double-granting budget

## 1. Period reset is a business transition

In the **Quota Management** chapter of the **SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY** module, this lesson focuses on when quotas reset. The system must enable spending the new period's budget without erasing old period history, without double-granting on retries, and without losing obligations from in-flight work.

A naive design often stores `used` and `lastResetAt`, then runs a scheduled job setting `used = 0`. This breaks when:

- Two workers reset the same period concurrently.
- A job from the old period finishes after the reset timestamp.
- A user changes time zones, plans, or renewal dates to obtain extra quota.
- The job runs late and accidentally shifts the entire schedule of subsequent periods.
- A renewal webhook is redelivered and clears the counter a second time.

For example, a tenant has 100 runs per month. At the start of the month, the first job sets `used = 0`; the customer consumes 20 runs; a retried job sets `used = 0` again. The system has just supplied 20 extra unbudgeted runs without any valid grant basis.

For periodic cumulative quotas, a safe reset should be understood as **opening an identified budget for the new period and closing new admissions on the old period by rule**, rather than arbitrarily rewriting consumption history.

## 2. Choose the right period type before designing reset

| Model | How the limit is defined | Meaning of reset |
| --- | --- | --- |
| Fixed calendar period | Day, week, or month in chosen time zone | Transition to the next calendar interval |
| Service cycle | Based on start anchor or contract schedule | Open the next service cycle |
| Fixed time interval | e.g., every N seconds from an epoch | Advance by interval sequence number |
| Sliding window | Counts usage within a lookback interval | No single global clear for all requests |
| Token bucket | Accumulates tokens by rate and burst capacity | Tokens refill over time, not a monthly reset |

Do not apply a monthly reset job to an occupied-resource quota. For example, 100 GB of still-stored files does not become 0 GB simply because a new month began.

Similarly, running job counts do not drop to 0 at midnight. Concurrency quotas depend on job lifecycles, whereas periodic throughput quotas receive fresh budgets. A product may enforce both limits simultaneously.

This lesson chooses a cumulative quota model over non-overlapping periods. The choices below regarding billing point, renewal, carryover, and plan changes are design examples to be replaced with actual product rules.

## 3. Write explicit period invariants

| Code | Condition to uphold |
| --- | --- |
| P1 | Each admission decision determines one period from authoritative data and time |
| P2 | Within an active quota schedule, admission periods do not overlap |
| P3 | Base budget for a period is granted exactly once per business identifier |
| P4 | Opening a new period does not erase used amounts or reservations from the old period |
| P5 | Retrying the same operation does not turn it into a new operation merely by crossing a period boundary |
| P6 | In-flight jobs settle to a period per chosen contract and stored linkage |
| P7 | Changing time zone, plan, anchor, or subject does not automatically create an extra full period |
| P8 | Every top-up, carryover, and adjustment has its own source, authority, and audit trail |

For each hard-quota period:

```text
available(period) = limit(period) - used(period) - reserved(period)

used(period) >= 0
reserved(period) >= 0
used(period) + reserved(period) <= limit(period)
```

If over-limit exceptions exist, model them explicitly. Opening a new period is not a way to hide an old period whose counters are broken.

## 4. Define unambiguous time boundaries

### 4.1. Use half-open intervals

A period is represented by `[start_at, end_at)`:

```text
start_at <= decision_time < end_at
```

A request at exactly `end_at` belongs to the next scheduled period, not both periods. Avoid storing end timestamps like `23:59:59.999` because timestamp precision can differ across components.

Suppose a product uses calendar months in the `Asia/Ho_Chi_Minh` time zone. The start of February 2026 in the example corresponds to `2026-01-31T17:00:00Z`. This is an example policy boundary, never taken from the caller's browser time zone or network location.

### 4.2. A calendar month is not a fixed number of seconds

Months vary in length. In time zones with daylight saving transitions, a local day may not even be exactly 24 hours long. Therefore, do not compute the next month via `start + 30 days` or always compute the next day via `start + 86400 seconds` when policy uses local calendar time.

Java example using `java.time` to compute a calendar month:

```java
import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneId;

record Window(Instant startInclusive, Instant endExclusive) {}

static Window calendarMonth(Instant decisionTime, ZoneId policyZone) {
    var month = YearMonth.from(decisionTime.atZone(policyZone));
    var start = month.atDay(1).atStartOfDay(policyZone).toInstant();
    var end = month.plusMonths(1).atDay(1)
        .atStartOfDay(policyZone).toInstant();
    return new Window(start, end);
}
```

`decisionTime` and `policyZone` in the example must be server-provided. This snippet only computes the interval; it does not handle budget grants, authorization checks, policy changes, or transactions.

If a product uses a specific local time of day instead of start-of-day, define rules for non-existent or ambiguous wall times during DST shifts. Do not let individual services interpret them differently.

### 4.3. Anchoring on month-end dates

If a cycle is anchored on day 31, define a rule for months lacking a 31st day. One option uses the last day of that month while keeping the original anchor of 31 for subsequent months.

Do not compute the next month's boundary solely from the previous month's clamped date, as this causes drift: day 31 clamps to 28 and every month thereafter stays on 28. Store the anchor and period sequence number, calculating each boundary from the original definition.

### 4.4. Pick a single time source for decisions

Do not trust client-supplied timestamps. For requests near boundaries, use a unified time reference and serialization mechanism, such as database time inside the transaction or a single decision clock in the quota service.

Do not mix the gateway's `now` to pick a period with another worker's `now` to reassign the period for the same operation. Monitor clock skew; if abnormal clock values appear, never reopen a closed admission period to let requests through.

## 5. Data model keeping periods separate

A model can include:

| Component | Responsibility |
| --- | --- |
| `QuotaSeries` | Stable quota series for subject, feature, and unit |
| `QuotaPolicyVersion` | Schedule rules, anchor, budget grant, and effective time |
| `QuotaPeriod` | Period ID, time interval, status, limit, used, reserved |
| `BaseAllocation` | Unique base budget grant record for the period |
| `Reservation` | Held budget for an operation, bound to a specific period |
| `QuotaLedger` | Mutations for reserve, settle, release, top-up, and carryover |
| `PeriodTransition` | Trail of opening, closing admissions, and completing reconciliation |

`QuotaSeries` must map uniquely to the designed ownership scope and quota type. Do not create a new series on every retry, device change, or plan rename to obtain a fresh budget.

Useful constraints:

```text
QuotaPeriod:
    UNIQUE(series_id, period_key)

BaseAllocation:
    UNIQUE(period_id)

BusinessOperation:
    UNIQUE(tenant_id, business_operation_id)
```

`period_key` is a stable server-generated business period identifier, such as a cycle sequence number. `policy_version` describes which rule applied and must not be arbitrarily folded into a new namespace to grant two budgets for the same period after a policy edit.

Uniqueness on key alone does not prevent two overlapping intervals with different keys. Schedule-editing paths must inspect all affected transitions under an appropriate lock or versioning protocol. Already used period boundaries must be treated as historical data, never silently rewritten in ways that change past operations' meaning.

## 6. Opening a new period idempotently

### 6.1. Scheduled jobs are only one trigger

Periods can be pre-created by a scheduler or lazily created on the first request. Either way, the database and business service must enforce uniqueness; never rely on assuming only one cron job runs.

Period-opening identifiers should derive from `(series_id, period_key)`, not a fresh random UUID on every worker retry.

### 6.2. Pseudocode for opening a period and granting budget

Below is **Java pseudocode** illustrating the business contract, not a specific library API:

```java
QuotaPeriod ensurePeriodOpen(SeriesId seriesId, Instant decisionTime) {
    return transactions.required(() -> {
        var series = quotaSeries.lock(seriesId);
        var definition = schedules.resolveAuthoritativePeriod(series, decisionTime);
        definition.requireAllowedBySeriesHistory();

        var existing = periods.find(series.id(), definition.periodKey());
        if (existing != null) {
            existing.requireSameDefinition(definition);
            return existing;
        }

        definition.requireNoConflictingInterval(series);
        var budget = allocationPolicy.baseBudget(series, definition);
        var period = periods.insertOpen(series, definition, budget);
        baseAllocations.insertUnique(period.id(), budget);
        transitions.closePreviousAdmissionIfDue(series, definition);
        audit.appendPeriodOpened(series, period, budget);
        outbox.appendPeriodOpened(period);
        return period;
    });
}
```

Additional conditions required in implementation:

- Caller is an authorized service or actor; public APIs must not arbitrarily invoke period opening to grant budget.
- Series locking and unique constraints protect concurrent attempts on the same period.
- Budget comes from the active policy, not untrusted body fields or metadata.
- Period creation, base grant, transitions, audit, and outbox commit or roll back together.
- If using insert-based conflict handling, catch conflicts and re-read the existing record without granting extra budget.
- Pre-created periods must not accept commands before `start_at`; use a distinct scheduled state when needed.

Operation admission must still verify that time falls within the interval and the state is permitted. The mere existence of a period row does not prove it is currently usable.

### 6.3. Do not use worker execution time as the new anchor

If the schedule specifies opening at 00:00 but the worker runs at 00:07, the start time remains 00:00. Setting `lastResetAt = now` and calculating the next reset from that shifts the schedule by operational latency.

When a worker misses multiple periods, do not dump all missed budgets into the current period unless policy allows accumulation. Historical records may be created for reconciliation, but spendable grants must match each period and its expiration window.

## 7. Period lifecycle and in-flight work

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> OPEN: Start boundary reached
    OPEN --> DRAINING: New admission window ended
    DRAINING --> FINALIZED: Obligations resolved and reconciled
    FINALIZED --> ARCHIVED: Archived per policy
```

Do not make the state-transition job the sole time control. If the worker lags and the row stays `OPEN`, the `decision_time < end_at` predicate must still block new commands from entering the old period.

`DRAINING` means the period no longer accepts new reservations, while still processing operations admitted on time. It does not mean erasing `reserved` or assuming all old jobs have finished.

Criteria for `FINALIZED` must be defined, such as zero uncertain reservations remaining, required events past reconciliation watermarks, and mandatory adjustments processed. A local timeout does not prove external effects did not occur.

When expiring reservations, ensure stale workers cannot keep consuming after the budget is released. Leases or fencing only work if the effect point actually checks them. If an external service lacks equivalent guarantees, use confirmation or reconciliation before concluding.

The new period can spend its own budget while the old period is draining. Combined exposure of simultaneously running tasks must still be considered if the product enforces concurrency quotas or shared resource limits.

## 8. Operations across period boundaries and retries

### 8.1. Choosing the billing point

A simple choice is accounting at the time the server accepts a valid command and reserves quota. The reservation then permanently stores `period_id`.

```text
23:59:58: Operation O is accepted and reserves quota in period M.
00:00:02: Period M+1 opens for admissions.
00:00:05: O completes and settles against period M's reservation.
```

The worker does not re-select the period using completion time. If the product bills at completion time, design a corresponding hold-and-transfer protocol; you cannot simply overwrite `period_id` at settlement and leave held budget behind.

### 8.2. A retry is not a new request

Suppose O was first accepted before the boundary and committed, but its response was lost. A retry after the boundary must locate O and its original receipt rather than reserving additional quota in M+1.

Processing order should look like:

```text
Authenticate and verify current permissions
→ claim/lookup idempotency key in a stable scope
→ if result exists, return old receipt if still authorized to view
→ if new operation, select period by decision time
→ reserve quota and save operation, reservation, audit, outbox atomically
```

Do not scope idempotency keys solely within a period if the same operation can be retried across the boundary. Nor allow a different payload to reuse a key to alter the resource or consumption amount.

### 8.3. Late events must not reopen a closed period

O's outcome arriving after M closed admissions still references M. A valid completion event differs from a new request faking an old timestamp to spend M's leftover budget.

Only accept event timestamps from authoritative sources under the defined protocol. If an adjustment is needed after a period is finalized, use an authorized adjustment command with a reason and separate audit; never edit history arbitrarily.

## 9. Plan changes, time zones, and anchors must not cause silent resets

### 9.1. Changing plans mid-period

An illustrative choice raises the current period's limit while keeping `used` and `reserved` intact:

```text
Before: limit = 100, used = 80, reserved = 10 → available = 10.
After:  limit = 200, used = 80, reserved = 10 → available = 110.
```

Setting `used` to 0 on upgrade grants extra capacity beyond the limit increase. If the product genuinely awards bonus credits upon upgrade, record a separate allocation tied to the upgrade event with duplicate-grant prevention.

When lowering the limit below existing obligations, explicitly choose between next-period effective date, rejection, or controlled over-limit state. Never solve it by erasing `used` or `reserved`.

### 9.2. Changing time zones or renewal dates

A user's display time zone must not alter the quota schedule. If changing business time zones or anchors is allowed, require a migration with an effective date, transition-period rules, and duplicate-execution protection.

One option keeps the current period intact, applies the new schedule starting at an agreed boundary, and defines the transition interval explicitly. Never create two open admission periods covering the same interval merely because they reference two policy versions.

Schedule-change commands must authorize against the right quota owner and synchronize with period-opening paths. Concurrent schedule changes and budget grants must not each create a different base budget for the same service obligation.

### 9.3. Billing and renewal webhooks

Do not assume every `payment_succeeded` event represents a new quota period. A single period may have payment retries, multiple related invoices, or adjustments. Events must map to the right contract, billing cycle, and budget-grant authority.

If policy grants quota only after payment, store that basis and deduplicate by the appropriate business identifier. Duplicate or out-of-order events must never re-grant budget or reset `used` to 0.

Subscribers lacking valid entitlements also must not gain feature access merely because the quota schedule rolled into a new period. Feature entitlement and budget must be verified together.

## 10. Carryover requires a separate ledger and must not transfer the same amount twice

Carryover is a separate budget-grant rule from opening base quota. Specify:

- Which sources may carry over, and whether promotional credits or prior carryover are excluded.
- Caps and expiration windows on carried-over balances.
- How unfinished reservations affect the calculation.
- Whether carried-over balance is spent before or after base budget.
- What happens if late outcomes or adjustments arrive.

An easily reconciled policy settles carryover only after all obligations that could affect the source are resolved. When a source has only base budget and zero remaining reservations:

```text
unused = max(0, source_limit - source_used)
carryover = min(carryover_cap, unused)
```

This formula does not apply directly if `source_limit` mixes multiple allocation types with different expiration rules. In that case, track each credit source or budget component separately.

If carryover must be granted early, do not treat `reserved` amounts as guaranteed unused. Rules are needed to withhold or later adjust, with every mutation uniquely identified and deduplicated. Never re-run the calculation and add the full result to the target period on every reconciliation pass.

A transfer record should link source period, target period, allocation source, quantity, and rule. Business constraints must ensure a budget portion cannot be carried over twice across two retries or two different policy names.

Debiting transferable balance at the source and crediting at the target should share a transaction when in the same database. Across separate services, use a stateful transfer protocol with recovery, avoiding crediting the target before knowing the source has locked the corresponding portion.

Never modify the source period's `used` to represent carryover. `used` reflects consumption that occurred; carryover is a movement of unused usage rights requiring its own trail.

## 11. Abuse vectors around period reset

| Behavior | Flaw exploited | Required control |
| --- | --- | --- |
| Calling or replaying reset commands repeatedly | Sets `used` to 0 on every call | Create periods and base allocations by unique business key |
| Repeatedly changing time zone or start date | New schedule re-creates full quota | Authorized schedule migration and transition period rules |
| Upgrading/downgrading plans to get fresh budget | Conflating limit changes with clearing usage | Preserve `used`/`reserved` and grant additions via sourced allocations |
| Sending an old period ID with remaining balance | Trusting client-selected period | Server-side resolver and time-checked admission predicates |
| Spoofing a timestamp before the boundary | Using client time for period lookup | Authoritative clock source |
| Retrying operation after month start | Idempotency scoped only within month | Stable operation identity across periods |
| Duplicate renewal webhooks | Treating each event as a fresh budget grant | Cycle mapping and business-level deduplication |
| Stale worker settling into the new bucket | Re-selecting period by `now` at completion | Reservation keeps fixed period per contract |
| Re-running carryover job | Adding remaining balance on every pass | Transfer ledger and no-double-transfer constraint |
| Slow reset worker keeping old period open | Relying solely on `OPEN` status | Check valid time interval as well |

Admin APIs must obey these rules too. A "reset now" button without authority, reason, and bounds can become an unmonitored avenue for free service. When exceptions are needed, use scoped adjustment commands rather than wiping history.

## 12. Testing boundaries, retries, and concurrency

### 12.1. Deterministic time tests

Inject controllable clocks or decision timestamps in tests rather than waiting for real month starts. Test timestamps immediately before, exactly at, and immediately after boundaries at the precision supported by the system.

| Scenario | Required verification |
| --- | --- |
| Just before `end_at` | New operation belongs to old period if other conditions pass |
| Exactly at `end_at` | Does not belong to old period; only new period selected |
| 28-, 29-, 30-, and 31-day months | Intervals follow calendar math, not fixed 30 days |
| Day-31 anchor across short months | Follows chosen rule without drifting in later months |
| Time zone with DST transitions | Interval obeys policy without assuming 24-hour days |
| Changing browser time zone | Does not alter business quota period |
| Worker runs late | Scheduled boundary does not shift by execution time |
| Worker fails to run | Requests still cannot use old period after `end_at` |
| Abnormal source clock | Does not reopen old schedule or grant arbitrary budget |

### 12.2. Opening a period exactly once

```text
Given:
    Period P does not yet exist for quota series S
    Base budget for P is 100

When:
    Two workers concurrently call ensurePeriodOpen(S, timestamp in P)

Then:
    Only one QuotaPeriod exists for (S, P)
    Only one BaseAllocation exists
    Total base budget granted is 100, not 200
    Audit and outbox reflect one valid business transition
```

Use barriers or transaction coordination to create real contention on a database with deployment-equivalent semantics. Mock-only tests do not prove unique constraints and locks guard this case.

### 12.3. Old work, policy changes, and recovery

- Reserve in M, complete in M+1: settles the reservation properly per contract.
- Lost response before boundary, retry after boundary: one operation, no second quota hold in new period.
- Old period draining with active jobs: `used` and `reserved` are not wiped when new period opens.
- Reset racing admission near boundary: command gets one deterministic period and consistent counters.
- Mid-period plan change: `used` and `reserved` do not reset to 0.
- Schedule change racing period opening: no overlapping admission windows or double budget grant.
- Duplicate and out-of-order renewal webhooks: no duplicate budget grants.
- Concurrent or retried carryover: does not transfer the same remainder twice.
- Failure after period creation before allocation/audit grant: transaction rolls back the entire opening.
- Event sink failure after commit: outbox retains enough data to redeliver without re-granting budget.

Inspect period, allocation, reservation, operation, ledger, and audit data. A success response does not prove a period opened only once; an error response also does not prove no budget committed.

## 13. Observability, reconciliation, and recovery

Period-transition audits should record series, period key, time interval, time zone and applied policy/anchor, budget source, actual service actor, trigger reason, and command or correlation ID.

Distinguish the schedule's effective time from when the worker recorded it. If the worker opened the period 7 minutes late, the audit must reveal that delay rather than overwriting the schedule boundary with worker runtime to hide the bug.

Useful reconciliation checks:

- Each period has exactly its permitted base allocation.
- No overlapping admission intervals exist in active schedules.
- Every reservation belongs to a valid period and is never lost across period transitions.
- `used`/`reserved` match the ledger and active obligations.
- Source and target carryover amounts balance per rules.
- Due periods do not lack budgets due to stalled schedulers or outboxes.
- No operation settles to a period different from its approved linkage.

Read sources from a consistent snapshot or use watermarks; a lagging analytics store may not yet reflect newly committed allocations. Findings should include versions and observation markers to distinguish transient lag from real bugs.

During recovery, use commands with stable identifiers such as opening a missing period, resolving stuck commands, or issuing approved adjustments. Never run `UPDATE ... SET used = 0` across owners just to clear alerts.

Every adjustment must create new history referencing its cause. Preserving evidence from past periods is essential for auditing grants, service usage, and handling operational disputes later.

## 14. Period reset design self-check

1. Is the quota truly periodic or measuring persistent resources or active tasks?
2. Who defines period boundaries, time zones, and anchors, and are they immune to client input?
3. Are intervals half-open and non-overlapping?
4. Are period opening and base budget granting idempotent under two concurrent workers?
5. Do old period jobs and reservations keep their linkage and reconciliation?
6. Do cross-boundary retries return the old operation instead of consuming budget again?
7. Do plan or schedule changes have transition rules instead of silent resets?
8. Does carryover have a clear source and duplicate-transfer constraints?
9. Does a late or stalled scheduler shift the schedule or allow over-period spending?
10. Can each transition be recovered via audited commands instead of deleting history?

Safe periodic quota reset relies on authoritative schedules, identified budgets, and transitions that can be retried without repeating effects. When old periods preserve unfinished obligations and new periods receive only their authorized budgets, the system avoids turning time boundaries into opportunities to obtain extra quota.
