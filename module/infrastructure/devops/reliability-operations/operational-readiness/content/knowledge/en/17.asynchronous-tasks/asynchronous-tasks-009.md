# Checking Timezones, Schedule Changes, and Catch-up Conditions

Asynchronous tasks are frequently triggered on schedules: daily summary reports, hourly payment reconciliations, regional data syncs, purging expired records, or sending user-scheduled notifications. A seemingly simple schedule such as "02:30 daily" grows complex when timezones enter daylight saving time, operators edit schedules, schedulers experience outages, or workers fail to finish before the next run. If systems fail to identify which logical time an execution belongs to and whether catch-up is permitted, recovery can drop data, duplicate runs, or repeat side effects.

Checking timezones, schedule changes, and catch-up conditions verifies how a system computes expected execution times, handles recurrence edits, detects late or missed runs, and decides whether overdue work should still execute. The goal is ensuring every occurrence processes according to business semantics within approved resource limits and permissions.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, asynchronous task operations form part of production readiness. This module focuses on ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response; schedules therefore need owners, explicit timezones, change policies, catch-up/backfill criteria, progress visibility, and post-recovery data verification. Operational Readiness Review (ORR) expects these rules and test evidence, not merely a cron expression in configuration.

## 1. Distinguishing schedules, occurrences, and executions

Before designing a scheduler, standardize terminology. Many operational bugs stem from using "run" to refer interchangeably to both scheduled time and actual worker executions.

| Concept | Meaning | Example |
|---|---|---|
| Schedule | Rule defining expected execution times | Daily at 09:00 in `Asia/Ho_Chi_Minh` |
| Occurrence | A logical run generated from a schedule | The run for 2026-12-02 |
| Scheduled time | Timestamp the occurrence was scheduled for | 2026-12-02 02:00 UTC |
| Due time/deadline | Business time by which work must start or finish | Report must be ready before 09:15 local time |
| Enqueue time | Timestamp the occurrence entered the queue | 02:00:03 UTC |
| Actual start time | Timestamp a worker began executing | 02:04:10 UTC |
| Completion time | Timestamp work finished | 02:06:45 UTC |
| Misfire | Occurrence came due without timely scheduler dispatch per policy | 20-minute scheduler outage |
| Catch-up | Executing late or missed occurrences per policy | Running missing days |
| Backfill | Reprocessing a defined historical data/time range | Rebuilding projections for 3 days |

Catch-up refers to missed schedule occurrences. Backfill refers to reprocessing a historical business data or time range. They may overlap without being identical: missed occurrences might only need one summary run for current state, whereas backfills may process multiple partitions/days even when the scheduler never went down.

### 1.1. An occurrence needs a stable identifier

Never use worker start time as the occurrence identifier. If a job retries at 10:12 and again at 10:20, both attempts still belong to the occurrence scheduled for 10:00.

Build an identifier from:

- Schedule ID.
- Applicable schedule revision or version.
- Logical occurrence time/window.
- Partition, tenant, or business key if work is sharded.

For example, `schedule_id + occurrence_date + partition_id` separates the 2nd's run from the 3rd's while grouping retries of the same occurrence. Exclude `attempt_number` from idempotency keys when preventing duplicate side effects across retries.

## 2. Time models: instants, local time, and timezones

### 2.1. Instants and local time

An instant is a specific point on the universal timeline, representable as a UTC timestamp. Local time formats an instant under a region's rules, such as `Asia/Ho_Chi_Minh` or `America/New_York`.

A UTC offset like `+07:00` only captures an offset at one instant; it does not represent historical or future policy changes or daylight saving time (DST) transitions. Local-time schedules must store IANA timezone database names rather than fixed offsets.

### 2.2. Storing instants and schedule rules separately

A sound design typically stores:

- UTC instants for occurred events: scheduled, enqueued, started, completed.
- IANA timezone names for schedules defined in local time.
- Recurrence rules (cron/calendar rules) and configuration revisions.
- Policies for nonexistent or ambiguous local times under DST.
- Schedule effective start/end dates.
- Catch-up/misfire policies and execution caps.

Never store just `"02:30"` and rely on host default timezones. The same config behaves differently when workers move regions, containers change `TZ`, or runtimes deploy elsewhere.

### 2.3. Timestamps to distinguish

| Timestamp | Purpose |
|---|---|
| `scheduled_at` | Expected occurrence from recurrence and timezone |
| `due_at` | Business deadline or required completion time |
| `enqueued_at` | Measures queue wait time |
| `started_at` | Measures scheduler/worker dispatch lag |
| `completed_at` | Measures runtime and confirms outcomes |
| `event_time` | When the business event happened |
| `processed_at` | When the system processed the event |
| `created_at` | When the record was created in the system |

Never substitute `processed_at` for `event_time` when reconciling late data. Never use a retry's `created_at` as the logical occurrence timestamp. Clarify which timestamps govern reporting periods, data windows, and idempotency.

### 2.4. UTC for storage, timezone for semantics

Store instants in UTC while retaining IANA timezones and recurrence rules whenever business speaks in local time. A report running at 09:00 Vietnam time retains `Asia/Ho_Chi_Minh`; actual execution instants are stored in UTC for comparison and tracing.

For calendar-date events like end-of-day closes, store both `business_date` and timezone/business calendar. Never derive business dates from UTC dates alone, since times near midnight can fall on different calendar days.

## 3. Timezones and daylight saving time

DST creates two special edge cases when local clocks shift.

### 3.1. Nonexistent local time (spring forward)

When clocks spring forward, a local hour is skipped. If clocks jump from 01:59:59 to 03:00:00, `02:30` does not exist that day.

For a daily `02:30` schedule, define explicit policy:

- Skip that day's occurrence.
- Shift to the next valid instant, e.g., 03:00.
- Shift by elapsed offset, e.g., preserving minutes to run at 03:30.
- Follow a business-specific rule approved by the owner.

Never assume cron libraries or schedulers agree on defaults. One library skips, another shifts, and some require explicit flags. Test on your exact engine/version and document semantics.

### 3.2. Repeated local time (fall back)

When clocks fall back, a local hour occurs twice. `01:30` can correspond to two distinct UTC instants. Running both times can duplicate reports or payments; running once requires deciding which instant runs.

Common policies:

- Run on the first occurrence.
- Run on the second occurrence.
- Run strictly once per logical local occurrence.
- Run both instants if business truly needs two separate runs.

For financial or side-effecting jobs, "run once" policies usually require idempotency keyed by business date/occurrence rather than UTC timestamps alone. If both instants are permitted to run, include fold/instant identity in occurrence keys to prevent accidental deduplication.

### 3.3. Storing IANA timezones, never hard-coding offsets

Examples:

- `Asia/Ho_Chi_Minh` represents Vietnam local time via the timezone database.
- `America/New_York` follows evolving DST rules.
- `Europe/London` maintains its own transition rules.

Never replace `America/New_York` with `UTC-5`, as the offset shifts to `UTC-4`. Never assume an entire country shares one rule. Store user/owner-selected region names validated against the runtime timezone database.

### 3.4. Timezone database updates

Governments periodically alter timezone rules. When `tzdata` updates, future occurrences may compute differently. Determine:

- Whether `tzdata` comes from the runtime, container image, or a bundled library.
- Which `tzdata` version is active.
- Whether `tzdata` updates recalculate future schedules.
- Whether already-materialized occurrences retain old instants or adopt new rules.
- Who approves changes affecting business schedules.

For long-range schedules, test after `tzdata` updates. Never silently shift customer- or business-confirmed runs if contracts guarantee fixed instants.

### 3.5. System clocks and clock skew

Schedulers depend on system clocks to tell when occurrences come due. Clock skew can cause premature, delayed, or duplicate runs across scheduler nodes. Enforce:

- Platform-standard host/container time synchronization.
- Monitoring for clock offsets and NTP/time-sync health.
- Monotonic clocks for measuring in-process durations rather than subtracting wall-clock timestamps that can jump.
- UTC timestamps for cross-system correlation.
- Leader/lease/fencing controls when multiple schedulers coordinate a schedule.

Monotonic clocks measure elapsed intervals well, but never replace UTC instants for persistent history and cross-host coordination.

## 4. Designing recurrence and computing next runs

### 4.1. Cron vs. calendar-based schedules

Cron fits simple recurring patterns, though dialects and semantics vary across schedulers—5-field, 6-field, and seconds-enabled expressions behave differently across engines. Document both dialect and timezone.

Calendar schedules may need to express:

- First or last business day of the month.
- Next business day after holidays.
- Last day of the month across 28/29/30/31-day months.
- Settlement days or accounting periods.
- Per-tenant or per-region schedules.
- One-off user-selected local times.

Do not force complex business rules into cron if the library cannot express them accurately. Use a calendar service or recurrence engine supporting business calendars.

### 4.2. Fixed intervals vs. wall-clock schedules

Two patterns are often confused:

- **Fixed interval:** runs every fixed elapsed duration (e.g., every 15 minutes from start instant).
- **Wall-clock schedule:** runs at a specified local clock time (e.g., 09:00 daily in `Asia/Ho_Chi_Minh`).

Fixed intervals fit polling and housekeeping. Wall-clock schedules fit daily business reports and user-facing schedules. Under DST, elapsed time between wall-clock runs can be 23, 24, or 25 hours—this is expected behavior, not a bug.

### 4.3. Deterministic next-occurrence calculation

Schedulers should rely on a single deterministic function/engine calculating next occurrences from:

- Schedule revision.
- Recurrence rule.
- IANA timezone.
- Effective start/end timestamps.
- DST ambiguity policy.
- Holiday/business calendar if applicable.
- Occurrence cursor or last succeeded/materialized occurrence.

Outputs should include UTC instant, local representation, occurrence key, and skip reason if skipped. Never let individual workers compute schedules from local host timezones.

### 4.4. Materializing future schedules

Some systems pre-generate future occurrences; others compute only the next one near due time. When pre-materializing, specify what happens upon schedule edits or `tzdata` updates:

- Cancel or mark stale unstarted occurrences.
- Recompute future occurrences under the new revision.
- Preserve occurrences already confirmed or running.
- Prevent two revisions from generating the same logical occurrence.

Persisting the schedule revision on each occurrence explains why a run was scheduled at that instant.

## 5. Changing schedules while the system is live

Editing a schedule impacts queued jobs, running occurrences, and future runs. Never simply edit a cron string in config and bounce the scheduler.

### 5.1. Change request record

A schedule change should document:

| Field | Contents |
|---|---|
| Schedule ID | Stable schedule identifier |
| Current revision | Currently active revision |
| Proposed revision | Target revision after change |
| Change reason | Business/operational justification |
| Old recurrence | Previous rule |
| New recurrence | Updated rule |
| Timezone | IANA name and DST policy |
| Effective from | Effective UTC instant or business date |
| Pending occurrences | Handling for materialized but unstarted runs |
| In-flight policy | Finish, cancel, or drain active runs |
| Misfire policy | Behavior if scheduler is unavailable |
| Catch-up policy | Whether to catch up, plus scope and concurrency caps |
| Approval/owner | Requester, reviewer, and approver |
| Verification | How new schedule behavior is confirmed |

### 5.2. Choosing effective timestamps

Changes can take effect immediately, at the next occurrence, or on a specific business date. Specify timezone if entered in local time.

For instance, shifting a schedule from 09:00 to 08:00 Vietnam time starting tomorrow requires checking whether today's occurrence ran, whether tomorrow's is already materialized, and whether queued runs update or cancel. Never use config deploy time as the effective boundary if business requires a specific calendar date.

### 5.3. Handling pending occurrences

When a schedule revision updates, unstarted occurrences can:

- Cancel and regenerate under the new revision.
- Stay intact if already committed to downstream systems or users.
- Change only after `effective_from`.
- Trigger review if the change introduces duplicates or gaps.

Never let old and new occurrences coexist without uniqueness enforcement. Enforce unique keys combining schedule ID and logical occurrence key alongside revision rules.

### 5.4. Handling in-flight executions

When schedules change mid-execution, enforce a clear policy:

- **Finish current:** let the active occurrence finish; apply new revision next run.
- **Cancel safely:** request stop at a safe checkpoint if supported.
- **Drain:** stop creating new occurrences and wait for active runs to finish.
- **Replace:** only when replacement mechanics are tested and lose no progress.

Never kill a worker mid-way through non-idempotent side effects merely because a schedule changed. When cancelling, verify committed state and resume mechanics.

### 5.5. History and auditing

Record who edited the schedule, when, old/new revisions, timezone, recurrence, effective time, pending occurrence dispositions, and verification results. Never overwrite history as if the new schedule had always been active.

## 6. Detecting misfires and missed occurrences

An occurrence can come due without executing for many reasons:

- Scheduler downtime or prolonged leader election.
- Queue or dispatcher backlogs.
- Exhausted worker capacity or worker crashes.
- Unavailable dependencies.
- Schedule configured in an unintended timezone.
- DST skipping or duplicating local times.
- Schedule paused, disabled, or expired.
- Prior run still active under a non-overlap policy.
- Rate limits or concurrency limits blocking dispatch.

Before catching up, confirm whether an occurrence truly misfired, is queued in a backlog, or finished without updating status. Catching up unverified runs creates duplicates.

### 6.1. State classification

| Status | Meaning | Initial action |
|---|---|---|
| On time | Started within allowed window | Monitor normally |
| Late | Started past scheduled time within lateness budget | Watch lag and deadlines |
| Misfired | Scheduler failed to dispatch per policy | Apply misfire policy |
| Queued/backlogged | Enqueued, awaiting worker | Monitor queue age and capacity |
| Failed | Attempt ended in error | Retry or DLQ per policy |
| Unknown | Commit state uncertain | Reconcile before retrying |
| Skipped | Policy intentionally skipped occurrence | Log reason and metric |
| Cancelled | Owner or change process cancelled occurrence | Log actor, reason, and side-effect state |

### 6.2. Defining lateness budgets

For each schedule, define maximum tolerable start delay. Internal reports may tolerate a 10-minute delay; payment reconciliations may carry stricter deadlines; OTP/verification triggers lose value within minutes.

Base lateness budgets on business deadlines, downstream dependencies, and SLOs. Never assume every job should execute immediately upon scheduler recovery regardless of how late it is.

## 7. Catch-up and backfill policies

No single catch-up rule suits every workload. Align policies with task semantics.

### 7.1. Common strategies

| Strategy | Behavior | Suitable when |
|---|---|---|
| Run all missed occurrences | Executes each missed occurrence sequentially | Every period carries distinct side effects or outputs to preserve |
| Skip missed occurrences | Logs skips and resumes forward schedule | Old work expired or late runs are disallowed |
| Run latest only | Runs only the newest occurrence | Job builds current-state snapshots where newer supersedes older |
| Coalesce | Combines multiple occurrences into one range run | Processing an aggregate range matches running individual periods |
| Bounded catch-up | Runs up to N occurrences or a bounded time range | Backlogs and load must remain capped |
| Manual approval | Waits for owner sign-off before running | High financial, notification, data, or side-effect risk |
| Rebuild/backfill | Recomputes outputs for a defined data window | Projections/reports can regenerate from source of truth |

### 7.2. Choosing policies by business semantics

Examples:

- Cache snapshot jobs every 5 minutes can use latest-only if only current state matters.
- Daily interest accrual jobs typically require preserving each business date with controlled catch-up.
- Reminder emails may skip overdue notices or send consolidated digests instead of flooding users with stale alerts.
- Data purge jobs can coalesce ranges while respecting retention bounds and audits.
- Event consumers must replay by offset/sequence with idempotency rather than re-firing cron occurrences.

### 7.3. Deciding whether to catch up

Before catching up, confirm:

1. Does the work still hold business value past its deadline?
2. Is source data for that window still intact?
3. Did the occurrence already apply partial or full side effects?
4. Can the exact target data range be isolated?
5. Are idempotency/deduplication and checkpoints active?
6. Does downstream have capacity for backlog load?
7. Will catch-up delay live traffic or breach other SLOs?
8. Is domain-owner or authorized approval required?

If side-effect state or source truth cannot be determined, route occurrences to `UNKNOWN/REVIEW_REQUIRED`; never retry blindly.

## 8. Bounding catch-up to protect production

Catch-ups generate heavier load than steady schedules because backlogged runs concentrate into a short window.

### 8.1. Bounding scope

Define:

- Start and end timestamps.
- Permitted schedules, tenants, and partitions.
- Maximum occurrence count.
- Maximum records or events per occurrence.
- Deadlines and maximum data age.
- Occurrences flagged for manual review.

Never trigger "re-run all" when only one day or one partition is missing.

### 8.2. Bounding rate and concurrency

Cap max workers, max concurrency, rate limits, and batch sizes. Watch DB connections, provider quotas, queue age, CPU/IO, and user-facing SLIs. Run catch-ups off-peak or prioritize critical traffic over deferrable work.

Never raise concurrency just to clear backlogs faster while downstream is saturated—catch-up jobs can push core services out of SLO and worsen backlogs via retries.

### 8.3. Prioritizing work

Prioritize by:

- Business criticality.
- Remaining deadline budget.
- Occurrence age.
- Tenant/service tier.
- Dependency availability.
- Cost and regenerability.

Prevent starvation: low-priority workloads must not wait forever. Use quotas or weighted fair scheduling to maintain balance.

### 8.4. Stop conditions for catch-up

Pause or halt if:

- User-facing SLIs degrade past guardrails.
- Queue age keeps climbing despite catch-up.
- DB/provider/network resources saturate.
- Duplicates, invariant violations, or unexpected side effects emerge.
- Batch errors or record counts diverge from dry-run estimates.
- Checkpoint/commit states become uncertain.
- Approvals or access grants expire.

Every stop condition needs an owner, threshold, and resume workflow. Never erase backlogs just to turn dashboards green while business work remains incomplete.

## 9. Idempotency, overlap, and duplicate handling

Schedulers typically offer at-least-once dispatch or may re-trigger after timeouts. Workers can commit side effects and disconnect before reporting success. Therefore, "scheduler triggers only once" never suffices to guarantee single execution of side effects.

### 9.1. Idempotency keys per logical occurrence

Derive idempotency keys from:

```text
schedule_id + logical_occurrence_key + partition_or_business_key
```

For example, `daily-settlement + 2026-12-01 + merchant-123`. All retries for that occurrence reuse this key. Never embed retry timestamps or worker IDs that alter the key per attempt.

### 9.2. Unique constraints and execution ledgers

Persist execution records keyed uniquely per occurrence. States can include:

- `SCHEDULED`
- `ENQUEUED`
- `RUNNING`
- `SUCCEEDED`
- `FAILED_RETRYABLE`
- `FAILED_FINAL`
- `SKIPPED`
- `CANCELLED`
- `UNKNOWN`
- `REVIEW_REQUIRED`

State transitions require transactions or compare-and-set so two schedulers or workers cannot claim execution simultaneously. When a worker's lease expires, the replacement worker must check fencing tokens/versions so the old worker cannot keep writing after losing ownership.

### 9.3. Never assume exactly-once

In distributed systems, timeouts leave callers unsure whether side effects committed. Production designs normally pair at-least-once delivery with idempotent handlers, deduplication, transactional outbox/inbox patterns, or unique constraints.

When calling external providers, sending notices, or creating transactions, pass provider idempotency keys or persist enough execution state to reconcile before retrying. Never claim exactly-once solely because a queue offers short-window deduplication.

### 9.4. Preventing overlap

When a prior occurrence is still running as the next comes due, policy must dictate:

- Allow overlap if occurrences are independent and resources suffice.
- Skip the new occurrence while the prior run remains active.
- Coalesce multiple occurrences into one run.
- Queue sequentially per schedule/partition.
- Cancel the old occurrence only if cancellation is safe.

Distributed locks or leases need expiry, renewal, and fencing. Locks without fencing let stalled workers resume writing after ownership moved to another worker.

## 10. Ordering, watermarks, and late-arriving data

Scheduled jobs can process data by event time or processing time. When data arrives late, querying by `now()` drops records or assigns them to wrong periods.

### 10.1. Defining occurrence windows

Daily aggregation jobs must compute `[business_day_start, next_business_day_start)` in the business timezone, converting each boundary separately to UTC instants because DST days span 23 or 25 hours.

Never assume a business day always equals 86,400 seconds. Use a calendar/timezone engine to resolve local boundaries and convert each boundary to an instant.

### 10.2. Watermarks and allowed lateness

If events can arrive 15 minutes late, aggregations can wait on watermarks or reprocess recent windows. Define:

- Event time vs. ingest time.
- Current watermark.
- Allowed lateness.
- Rules for updating published outputs.
- When a data period becomes final.

Catch-ups may need to reopen a partition or emit adjustment records when data arrives after report publication. Never overwrite finalized outputs without audit trails and adjustment procedures.

### 10.3. Ordering and cross-job dependencies

If job B depends on job A, do not schedule B solely by clock offset. Check A's completion status or data watermark. During catch-ups, execute in dependency order or via an orchestration DAG. Never run downstream jobs on incomplete upstream data simply because clock time arrived.

## 11. Estimating backlogs and drain times

Upon scheduler recovery, verify whether catch-up can finish before deadlines.

Let:

- `B` be backlogged work units.
- `μ` be sustainable processing throughput per second.
- `λ` be ongoing arrival rate of new work per second.

While new work continues arriving and `μ > λ`, approximate drain time is:

\[
T_{drain}=\frac{B}{\mu-\lambda}
\]

If new work intake pauses, the simpler estimate is:

\[
T_{drain}=\frac{B}{\mu}
\]

For instance, with a 120,000-task backlog, sustainable worker throughput of 50 tasks/second, and ongoing schedules adding 20 tasks/second, theoretical drain time is `120,000 / (50 - 20) = 4,000` seconds (~66.7 minutes). This is an idealized estimate; retries, uneven task costs, and downstream throttling can extend actual duration.

Never plug short-term peak throughput into `μ`. Use throughput measured within SLI/capacity guardrails and update ETAs as load shifts.

## 12. Controlling timezone or recurrence changes

Changing timezones shifts instants for every future occurrence even when local clock times stay identical. Editing recurrence adds or drops occurrences. Both are business-impacting changes, not simple config tweaks.

### 12.1. Change procedure

1. Identify schedule ID, owner, and current revision.
2. Record request and rationale: local time change, timezone, recurrence, DST policy, or business calendar.
3. Choose `effective_from` and its timezone.
4. Preview old vs. new occurrences over an ample window, including DST/holidays.
5. Diff added, removed, shifted, or overlapping occurrences.
6. Decide handling for pending and in-flight occurrences.
7. Choose misfire/catch-up policies and resource caps.
8. Review impacts on side effects, downstream systems, and SLOs.
9. Obtain domain/service-owner approval.
10. Apply the revision atomically or with version checks.
11. Verify next runs, queues, and execution ledgers.
12. Monitor at least the first few occurrences post-change.

### 12.2. Previewing schedules before saving

Schedule-editing tools or UIs should preview upcoming runs showing:

- Local date/time and timezone.
- Corresponding UTC instant/offset.
- DST ambiguous/nonexistent-time handling.
- Business dates or calendar rules.
- Occurrences skipped, shifted, or duplicated by the edit.
- Active revision.

Previews help approvers catch timezone mix-ups, AM/PM mistakes, wrong effective dates, or surprises around DST.

### 12.3. Rolling back schedule changes

Reverting to an old recurrence does not undo occurrences already executed under the new schedule. Distinguish:

- Reverting configuration for future occurrences.
- Cancelling pending occurrences created by the bad revision.
- Reconciling side effects already applied.
- Catching up skipped occurrences if still valuable.
- Correcting data or compensating if bad runs produced wrong outputs.

Keep revision histories so operators can always explain why an occurrence fired under a given rule.

## 13. Runbook for wrong schedules or missed jobs

Runbooks must guide on-call engineers through diagnosing timing bugs before jumping to catch-ups.

Reference workflow:

1. Identify schedule ID, revision, owner, recurrence, and timezone.
2. Record `scheduled_at`, `enqueued_at`, `started_at`, and occurrence state.
3. Verify schedule timezone, runtime/container `TZ`, and `tzdata` version.
4. Check scheduler health, leader/leases, clock sync, and evaluation errors.
5. Inspect queue age, worker capacity, retries, dependencies, and execution ledgers.
6. Classify occurrences: late, misfired, queued, failed, unknown, skipped, or cancelled.
7. Check whether side effects occurred using idempotency keys, business references, or sources of truth.
8. Verify business deadlines, lateness budgets, and completeness of source data.
9. Choose skip, latest-only, coalesce, bounded catch-up, or manual backfill.
10. Generate a dry-run report with scope, occurrence/record counts, and projected load.
11. Obtain approvals where impact or policy requires.
12. Execute bounded catch-up with checkpoints, rate limits, and stop conditions.
13. Reconcile outputs, downstream states, and incoming new occurrences.
14. Log audits, update the incident, and verify ongoing schedule health.

### 13.1. When commit status is unknown

If a worker times out after calling a provider or committing a database write before updating the execution ledger, status may be `UNKNOWN`. Never re-run immediately. Query provider references, outboxes/inboxes, business records, or audit logs. If evidence is unavailable, escalate to owner/domain review to decide between compensation and controlled retry.

### 13.2. When a wrong timezone is discovered

Pause generating new occurrences if the schedule keeps creating wrong side effects. Identify affected revisions and time ranges; recompute expected occurrences under the correct timezone; reconcile already-executed runs; then decide whether to cancel, catch up, or correct outputs. Never flip a timezone and assume historical data fixes itself.

## 14. Metrics and alerts for schedulers and catch-up

Monitor both schedule accuracy and job completion capability.

| Group | Suggested metrics | Question answered |
|---|---|---|
| Scheduling | Next occurrence, schedule evaluation errors, schedule revision | Are schedules computed accurately? |
| Dispatch | Scheduled-to-enqueued lag, misfire count, dispatch failures | Are occurrences enqueued on time? |
| Execution | Start lag, duration, success/failure, retry counts | Do workers start and finish on time? |
| Backlog | Queue depth, oldest occurrence age, pending count | How large and how old is pending work? |
| Catch-up | Missed count, eligible count, skipped count, catch-up progress | What is the catch-up policy doing? |
| Safety | Duplicate occurrences, idempotency conflicts, overlap rejections | Are there duplicate or overlapping run risks? |
| Time | Clock offset, timezone/`tzdata` version, DST policy outcomes | Is timekeeping consistent? |
| Capacity | Worker concurrency, DB pools, provider quotas, CPU/IO | Is catch-up overloading dependencies? |
| Correctness | Business invariants, reconciliation mismatches, late data | Are business outcomes accurate? |

Alerts should focus on:

- Critical schedules failing to emit occurrences on expected intervals.
- Scheduled-to-start lag breaching lateness budgets.
- Oldest backlog age exceeding business deadlines.
- Abnormal surges in misfire/skip counts.
- Catch-up ETA exceeding approved windows.
- Duplicate/idempotency conflicts or invariant breaches.
- Timezone/`tzdata` mismatches or excessive clock skew.
- Unowned schedulers/pipelines or silent telemetry gaps.

Never alert solely on queue depth if tasks are permitted to wait. Combine oldest age, completion rates, deadlines, and criticality.

## 15. Pre-production timezone and schedule testing

Test using the exact scheduler engine, timezone database, and runtime targeted for production.

### 15.1. Time test suite

- UTC and local-timezone schedules.
- DST spring-forward nonexistent local times.
- DST fall-back repeated local times.
- End-of-month dates and February with/without Feb 29.
- Leap years and year boundaries.
- Holidays, weekends, and business calendars.
- Timezone or recurrence changes with effective dates.
- `tzdata` updates altering future occurrences.
- Clock skew or scheduler restarts around scheduled timestamps.
- Two scheduler nodes observing the same due occurrence concurrently.

### 15.2. Misfire and catch-up test suite

- Scheduler downtime spanning before and after due times.
- Enqueued occurrences with unstarted workers.
- Worker crashes before commit, after commit, and before ACK.
- Multiple retries of the same occurrence.
- New schedule revisions applied while old occurrences remain active.
- Prolonged outages leaving many missed occurrences.
- Backfills encountering missing data, duplicates, or late events.
- Pausing/resuming catch-ups mid-batch.
- Dependency rate limits or saturation during backlog draining.

### 15.3. Invariant tests

Do not verify worker run counts alone. Confirm:

- Every logical occurrence reaches a deterministic final state.
- Zero duplicate side effects beyond policy.
- Zero gaps or overlaps across business dates/windows.
- Downstream data reconciles cleanly.
- Catch-ups never starve newly arriving scheduled jobs indefinitely.
- Pause/resume neither drops checkpoints nor shifts scope.

## 16. Example 1: local-time reporting schedule

An organization needs a daily report at 09:00 `Asia/Ho_Chi_Minh`. This is a wall-clock schedule, not 24 hours after the last run finished. The schedule stores the IANA timezone, daily recurrence, business date, and edit policies.

When workers deploy across regions, occurrences still anchor to 09:00 Vietnam time. Corresponding UTC instants derive from the timezone database; workers never read container local timezones. If today's job finishes at 09:08, tomorrow's run still anchors to 09:00, not 24 hours after 09:08.

If yesterday's report misfires, the owner decides whether to backfill yesterday or generate a current-state snapshot. Historical business-date reports require yesterday's exact window; current-state caches suit latest-only.

## 17. Example 2: 02:30 schedule in a DST region

A job in `America/New_York` runs at 02:30 daily. On spring-forward days, 02:30 may not exist; on fall-back days, 01:30 occurs twice depending on region and year.

Prior to production, the owner picks explicit policies for nonexistent and ambiguous local times and tests them against actual transition years. If the job writes entries per business date, defining one logical occurrence per business date guarded by a date-keyed idempotency key prevents duplicates. If it must run at both fall-back instants, occurrence keys must encode the fold/instant to avoid false deduplication.

Never guess behavior from a raw cron string. Document the scheduler library/version, timezone database, and transition-date test results.

## 18. Example 3: catch-up after scheduler downtime

A sync job runs every 10 minutes. The scheduler goes down for 90 minutes, affecting roughly 9 occurrences. Upon recovery:

1. Determine whether the 9 occurrences were created/enqueued.
2. Reconcile execution ledgers and source data to see which already completed.
3. Decide whether the job must run each 10-minute window individually or coalesce into a single 90-minute range.
4. Confirm downstream capacity and check data watermarks/lateness allowances.
5. Dry-run, cap batch/concurrency sizes, and pick execution order.
6. Catch up using idempotency keys keyed by logical windows.
7. Monitor queue age, completion rates, downstream SLIs, and duplicate conflicts.
8. Reconcile the outage window before closing the incident.

If the job sends notifications per occurrence, coalescing drops individual alerts; if it updates a rebuildable projection, coalescing saves load. Decisions follow semantics, not just occurrence counts.

## 19. Schedule definition template

Illustrative YAML demonstrating timezone, revision, misfire policy, and catch-up guardrails:

```yaml
schedule:
  id: daily-order-reconciliation
  revision: 7
  owner: order-platform
  enabled: true
  recurrence:
    type: cron
    expression: "0 9 * * *"
    dialect: "[scheduler-specific dialect]"
    timezone: Asia/Ho_Chi_Minh
    dst_policy:
      nonexistent_local_time: shift_to_next_valid_time
      ambiguous_local_time: run_once_first_occurrence
  effective_from: "[UTC instant or approved business date]"
  execution:
    overlap_policy: forbid
    idempotency_key: "schedule_id + business_date + partition_id"
    timeout: "[approved duration]"
    retry:
      max_attempts: 4
      backoff: exponential_with_jitter
  misfire:
    policy: bounded_catch_up
    max_missed_occurrences: 3
    max_lateness: "[business-approved duration]"
    older_occurrences: manual_review
  catch_up:
    max_concurrency: 2
    max_records_per_batch: 5000
    rate_limit: "[approved rate]"
    pause_on_sli_degradation: true
    require_dry_run: true
  verification:
    expected_business_window: "[business calendar reference]"
    reconciliation_required: true
    success_owner: order-platform-oncall
```

Values are structural examples only. Cron dialects, DST behavior, timeouts, retries, concurrency, and rate limits must be verified on actual schedulers/runtimes. `effective_from` needs clear semantics; avoid ambiguous local-time strings without explicit zones.

## 20. Catch-up plan template

Before executing a large catch-up, prepare a reviewable plan:

| Field | Contents |
|---|---|
| Catch-up ID | Unique identifier |
| Incident/change reference | Why scheduler/job was interrupted |
| Schedule ID/revision | Affected schedule and version |
| Timezone/calendar | IANA zone, business calendar, and DST policy |
| Missed range | Start and end occurrences/windows |
| Eligibility | Which occurrences retain business value |
| Execution state | Succeeded, failed, unknown, pending, or skipped |
| Side-effect check | Provider/database/downstream evidence |
| Strategy | Run-all, latest-only, coalesce, bounded, or manual |
| Idempotency | Logical occurrence key and dedup mechanism |
| Capacity | Throughput, max concurrency, rate limit, and ETA |
| Stop conditions | SLI, backlog, duplicate, invariant, and dependency thresholds |
| Approval | Owner, reviewer, and approver |
| Verification | Reconciliation, business invariants, and closure criteria |

Dry runs must report eligible occurrences, completed counts, unknown counts, skipped counts, projected record counts, and estimated load. If numbers diverge sharply from expectations, pause for review before executing.

## 21. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing only UTC offsets | Local schedules break on DST or regional rule shifts | Store IANA timezones and recurrence rules |
| Using host default timezones | Identical schedules fire at different instants across environments | Declare explicit timezones in schedules and test |
| Omitting DST policies | Skipped or duplicate occurrences | Define nonexistent/ambiguous local-time rules |
| Assuming every day is 24 hours | Business windows break across DST | Resolve boundaries with timezone/calendar engines |
| Editing cron without handling pending runs | Old and new schedules overlap or leave gaps | Version schedules, set effective times, and manage pending runs |
| Catching up everything after outages | Sparks load bursts and expired side effects | Choose catch-up policies from business semantics |
| Retrying when commit state is unknown | Duplicate transactions or notices | Reconcile first; enforce idempotency and execution ledgers |
| Unbounded catch-ups | Saturates DBs/providers and breaks user SLIs | Enforce batching, concurrency caps, rate limits, and stop conditions |
| Using processing time as business date | Data lands in wrong periods | Track event time, business date, and timezone separately |
| Unmonitored scheduler pipelines | Missed jobs go unnoticed without alerts | Track misfires, start lag, oldest age, and schedule health |
| Unaudited schedule changes | Cannot explain why runs shifted | Record revisions, actors, reasons, and effective timestamps |

## 22. ORR checklist for timezones, schedules, and catch-up

Reviewers must verify:

1. Every schedule defines an owner, ID, recurrence, IANA timezone, and effective timestamp.
2. UTC instants, local times, business dates, and event/processing times are distinguished.
3. Cron dialects and next-occurrence calculations are tested on the actual scheduler/runtime.
4. DST nonexistent/ambiguous local times have policies and test cases.
5. `tzdata` versions/updates and future occurrence recalculations are managed.
6. Clock sync, scheduler HA, leader/leases, and duplicate dispatches are controlled.
7. Schedule changes enforce revisions, approvals, pending/in-flight policies, and audits.
8. Misfired, late, queued, failed, unknown, and skipped states are distinguished.
9. Catch-up policies match semantics: run-all, skip, latest, coalesce, bounded, or manual.
10. Backfills enforce scoping, dry runs, idempotency, checkpoints, and resource caps.
11. Overlaps, retries, and side effects are guarded by deduplication/transactions.
12. Business windows, watermarks, and late-arriving data are handled properly.
13. Backlog drain ETAs and capacity headroom are evaluated.
14. Dashboards/alerts monitor schedule lag, misfires, queue age, catch-ups, and correctness.
15. Runbooks cover timezone checks, commit verification, catch-up, and post-recovery reconciliation.
16. Drill evidence covers scheduler downtime, DST, schedule changes, and catch-up pause/resume.

Release-blocking gaps include: undefined timezones/occurrences; DST creating duplicates or skips without policy; unaudited schedule edits lacking effective times; catch-ups risking duplicate side effects; or missing load caps and post-catch-up verification. Exceptions require authorized risk acceptance, mitigations, and due dates.

When timezones, recurrences, schedule edits, and catch-up rules are well defined, teams can handle scheduler downtime or business changes while knowing exactly which occurrences must run, which must skip, and how side effects stay protected. This provides critical evidence for ORR to confirm asynchronous tasks can operate and recover safely in production.
