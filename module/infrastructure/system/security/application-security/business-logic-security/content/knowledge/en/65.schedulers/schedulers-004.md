# Schedule time interpretation

In the **Schedulers** chapter of the **Business Logic Security** module, this lesson explains how to translate a schedule into concrete execution timestamps while preserving business rules. The focus is on avoiding bugs such as applying prices ahead of schedule, unintentionally extending permissions, double-charging, or missing permission revocations when the scheduler misinterprets time.

An expression like "run daily at 02:30" is not a complete specification. You must know 02:30 in which time zone, how to handle it if that hour does not exist or occurs twice, and whether a late-running task is still permitted to create effects.

## 1. Learning objectives

After this lesson, learners can:

- Distinguish between an absolute instant, local date-time, time zone, UTC offset, and duration.
- Specify a schedule unambiguously so different servers compute the same result.
- Define policies for non-existent hours, repeated hours, missed runs, and schedule changes.
- Separate scheduled run time from effective time and execution authorization conditions.
- Combine schedule versions, object-level permissions, transactions, and idempotency to prevent abuse.
- Design tests for time boundaries rather than testing only an ordinary run.

## 2. Misinterpreting time can break invariants

Suppose a discount campaign takes effect at 09:00 on the 15th in the merchant's local time. If the server interprets 09:00 in the operating system's time zone, prices could activate hours too early or too late.

Similar scenarios:

| Business domain | Misinterpretation | Consequence |
| --- | --- | --- |
| Temporary permission expiration | Waiting for the revocation job to finish before treating permission as expired | Permission remains usable after expiration |
| Daily billing | Treating two occurrences of 01:30 as two billing obligations | Customer is double-charged |
| Request cutoff | Comparing the server's local date with the customer's date | Requests are accepted past cutoff |
| Promotion end | Treating "through the 30th" as an undefined timestamp | Extends promotion or ends it too early |
| Time-limited approval | Trusting client-supplied timestamps | Caller shifts time back to reuse an expired approval |
| Post-outage catch-up | Executing all missed schedules as if conditions remained unchanged | Transitions states, charges money, or sends commands no longer valid |

In business logic security, time is an input to decisions. It must be interpreted under an explicit contract, just like monetary amounts, target objects, and authority.

## 3. Concepts that must not be used interchangeably

| Concept | Example | Meaning |
| --- | --- | --- |
| Absolute point in time, instant | `2026-11-22T10:00:00Z` | A point on the timeline, used to compare ordering and deadlines |
| Local date and time | `2026-11-22 17:00` | Calendar reading on a local wall clock; by itself does not identify an instant |
| Rule-based time zone | `Asia/Ho_Chi_Minh`, `America/New_York` | A rule set mapping local date-time to a UTC offset |
| UTC offset | `+07:00`, `-04:00` | Fixed offset at a single point; does not describe a region's full rules |
| Duration | 24 hours | Length along the timeline |
| Schedule rule | Daily at 09:00 local time | Rule selecting dates/times, which may produce instants not exactly 24 hours apart |

A `LocalDateTime` value carries no time zone. An `Instant` value does not preserve the intent "daily at 09:00 local time." Storing the right data types prevents layers from guessing the meaning.

UTC is generally suitable for storing determined timestamps, but storing only UTC is insufficient for recurring schedules based on local time. Keep both the schedule rule and the time zone to compute future runs per intent.

Do not use ambiguous abbreviations like `CST` as a schedule contract. A single abbreviation can have multiple meanings and does not express rule changes over time.

## 4. Two types of schedules to distinguish

### 4.1. Local-time schedules

Example: "Daily at 09:00 in the unit's time zone."

This schedule preserves wall-clock intent. In regions with daylight saving time, the gap between two runs can be 23 or 25 hours on transition days, provided the chosen time remains valid.

Common uses: end-of-day report cutoffs, business-day price activations, sending notifications during business hours.

### 4.2. Interval-based schedules

Example: "Every 24 hours from a chosen anchor."

This schedule preserves elapsed duration on the timeline. The displayed local hour may shift after the region changes its UTC offset.

Also specify how anchors are taken:

- **Fixed rate:** scheduled points are calculated from the original anchor by period.
- **Fixed delay:** the next point is calculated after the previous run finishes or after a defined event.

Simply adding 24 hours to the completion time causes late-running tasks to drift over time. That may be the valid intent for fixed delay, but it cannot replace a 09:00 daily cutoff schedule.

Choose the schedule type according to business needs before choosing cron syntax. Two representations both saying "daily" can yield different timestamps.

## 5. Non-existent hours and repeated hours

Time zone rules can cause a local hour span to be skipped or repeated. Never let a library make silent choices if that choice affects money, permissions, or deadlines.

### 5.1. Time gap: gap

Historical example in `America/New_York`: on 2024-03-10, clocks jump from 01:59:59 to 03:00:00. Local time 02:30 does not exist that day.

A 02:30 schedule needs an explicit policy:

| Policy | Interpretation | What to watch out for |
| --- | --- | --- |
| Skip the run | Do not create a run for that day | May miss a mandatory obligation |
| Shift by gap duration | 02:30 becomes 03:30 in this example | Not the same as running right at 03:00 |
| Pick first valid time after gap | Runs at 03:00 in this example | Can cause multiple schedules to converge at the same time |
| Reject or require separate handling | Do not auto-generate an instant | Needs a resolution path if an active schedule encounters this |

Do not assume every offset transition is one hour long. Resolution must rely on the time zone's rules on the computed date.

### 5.2. Repeated hour: overlap

Historical example in `America/New_York`: on 2024-11-03, 01:30 occurs twice:

| Local date-time | Offset | UTC instant |
| --- | --- | --- |
| 2024-11-03 01:30 | `-04:00` | `2024-11-03T05:30:00Z` |
| 2024-11-03 01:30 | `-05:00` | `2024-11-03T06:30:00Z` |

Possible policies are pick earlier, pick later, run both, or reject automatic handling. The choice must match business obligations.

If the system charges one fee per day, running both times must not create two fees for the same obligation. If the business genuinely needs two measurements per instant, the two runs must have distinct identifiers.

### 5.3. Inputs must be sufficient to detect conflicts

If an API accepts local date-time, time zone, and offset together, validate that they match. Never silently ignore a user-supplied offset or accept an offset absent from that region's rules.

For repeated hours, the UI can ask an authorized user to choose explicitly between the first or second occurrence. For non-existent hours, display the adjusted result before saving if policy allows adjustment. Silent auto-correction can shift when an approval takes effect.

## 6. Java example: resolving local time under explicit policy

The example below uses `java.time` for illustration. It supports skipping or rejecting gaps, along with overlap options; it does not implement shifting policies.

```java
enum GapPolicy { REJECT, SKIP }
enum OverlapPolicy { REJECT, EARLIER, LATER, BOTH }

record ResolvedTime(
    LocalDateTime requestedLocal,
    String zoneId,
    ZoneOffset selectedOffset,
    Instant scheduledFor
) {}

List<ResolvedTime> resolve(
    LocalDateTime local,
    ZoneId zone,
    GapPolicy gapPolicy,
    OverlapPolicy overlapPolicy
) {
    List<ZoneOffset> offsets = zone.getRules().getValidOffsets(local);

    if (offsets.isEmpty()) {
        if (gapPolicy == GapPolicy.SKIP) {
            return List.of();
        }
        throw new IllegalArgumentException("NON_EXISTENT_LOCAL_TIME");
    }

    List<ZoneOffset> selected;
    if (offsets.size() == 1) {
        selected = offsets;
    } else if (offsets.size() == 2) {
        selected = switch (overlapPolicy) {
            case EARLIER -> List.of(offsets.get(0));
            case LATER -> List.of(offsets.get(1));
            case BOTH -> offsets;
            case REJECT -> throw new IllegalArgumentException(
                "AMBIGUOUS_LOCAL_TIME"
            );
        };
    } else {
        throw new IllegalStateException("UNSUPPORTED_ZONE_TRANSITION");
    }

    return selected.stream()
        .map(offset -> new ResolvedTime(
            local,
            zone.getId(),
            offset,
            ZonedDateTime.ofStrict(local, offset, zone).toInstant()
        ))
        .toList();
}
```

Import the corresponding classes from `java.time` and `java.util.List`. This illustrative code does not replace recurrence generators, cron parsers, or schedule modification permission checks.

Key points to note:

- `getValidOffsets` indicates which valid mappings a local date-time has.
- `ofStrict` requires local date-time, offset, and zone to match; it does not silently adjust an invalid tuple.
- Choosing `BOTH` only produces two candidate timestamps. The business layer must still decide whether there are two obligations or just one.
- Returning an empty list under `SKIP` is an intentional decision. The system must be able to record skipped runs if they affect reconciliation or obligations.
- Never use `ZoneId.systemDefault()` in place of the schedule's approved time zone.

A convenience call like `local.atZone(zone)` has default gap and overlap resolution behavior. For sensitive business logic, choose and record an explicit policy rather than relying on an unreviewed default.

## 7. A schedule's time contract

A schedule may require the following fields:

```yaml
# Illustrative data for a schedule contract.
scheduleId: schedule-431
tenantId: tenant-17
action: APPLY_DAILY_PRICE
calendarRule: "Daily at 09:00"
zoneId: Asia/Ho_Chi_Minh
gapPolicy: REJECT
overlapPolicy: EARLIER
missedRunPolicy: REEVALUATE_LATEST
effectiveFrom: 2026-11-01T00:00:00Z
effectiveUntil: 2026-12-01T00:00:00Z
scheduleVersion: 4
approvalVersion: 4
```

The example uses a human-readable rule; in implementation, it must be machine-verifiable and deterministically computable.

The contract must also specify:

- Interpretation of day-of-week, day-of-month, and holiday calendars if any.
- Which endpoints of the effective interval are inclusive or exclusive.
- Catch-up permission, maximum lateness, and catch-up count limits.
- Permitted actions when the target object has changed state.
- Handling of edited, cancelled, or superseded schedules when messages are already pending.
- Rules binding a run to a business period or deduplication obligation.

If cron is used, specify the parser dialect: field count, seconds field if any, rules combining day-of-month and day-of-week, and special symbol semantics. Do not assume a cron string means the same thing across all products or libraries.

The time zone is part of approved content if changing it alters when effects occur. Similarly, changing overlap policy from once to twice or enabling catch-up can increase effects, so it must be controlled like a business schedule edit.

## 8. Distinguishing scheduled time, execution time, and effective time

A run should record distinct timestamps with different meanings separately:

| Timestamp | Meaning | Must not be inferred as |
| --- | --- | --- |
| `scheduledFor` | Instant computed from the schedule contract | Time the worker is guaranteed to start |
| `enqueuedAt` | Time placed in the queue | Business proof of execution |
| `startedAt` | Time the worker began processing | Timestamp allowing expiration checks to be skipped |
| `authorizationCheckedAt` | Time used in the authority decision | Guarantee that all systems created effects simultaneously |
| `completedAt` | Time completion was recorded per design | Business date of the original obligation |
| `businessDate` or `periodId` | Business period the work belongs to | Local date of the processing machine |

For example, a 09:00 `Asia/Ho_Chi_Minh` schedule on 2026-11-22 corresponds to `2026-11-22T02:00:00Z`. A worker starting at 09:07 must not overwrite `scheduledFor` to 09:07 to hide delay or reset processing deadlines.

If a reconciliation job for the previous day runs past midnight, the business period must still be determined by the job's contract. Never use the worker's `LocalDate.now()` to determine the period and book it into the new day.

Conversely, preserving an old business period does not mean falsifying the effect-creation timestamp. Keep both the original period and the actual timestamp. Backdated operations require separate policies, approval conditions, and audit trails.

## 9. Effective boundaries: use unambiguous intervals

A common rule uses a half-open interval:

```text
validAt(now) = effectiveFrom <= now AND now < effectiveUntil
```

Under this rule, at exactly `effectiveUntil` the condition is no longer valid. Do not let the API use `<=` on the end boundary while the worker uses `<`, because the two paths can decide differently at the exact same instant.

For a requirement like "valid through the 30th in the unit's time zone," the typical modeling approach is:

1. Determine the 30th according to the business calendar and time zone.
2. Determine the start boundary of the following day under that region's time-resolution policy.
3. Use that boundary as the exclusive end endpoint.

Avoid constructing `23:59:59.999`: precision may differ across layers, and a local day is not always exactly 24 hours long. Some regions transition rules near midnight, so computing day boundaries also requires explicit policy rather than merely concatenating a date string with `00:00`.

Never use client-supplied time as `now`. A client may send a desired time for scheduling if allowed, but the server must validate it against the system's trusted time source and limits.

## 10. The scheduler triggers work; business paths still enforce time conditions

A dangerous mistake is using a scheduler as the sole mechanism to protect deadlines.

Incorrect example with temporary permissions:

```text
09:00: permission is supposed to expire
09:00: revocation task has not yet run
09:10: API checks only active = true and still grants access
```

The access path must check `now < expiresAt` itself per policy. A scheduler can clean up auxiliary data, purge caches, or send notifications, but delayed execution must not automatically extend permissions.

Similarly:

- Prices not yet effective must not apply merely because a job ran early.
- Expired promotions must not remain usable merely because the deactivation job is stuck.
- An approval valid at scheduling time may expire before the job creates effects.
- A cancelled order must not be shipped merely because an old message still exists.

For data replicated to caches or other services, define where final conditions are checked. A check inside the scheduler does not protect a target service that applies stale commands without knowing current expirations or versions.

## 11. Policies for missed runs and late tasks

When a scheduler stops for an hour and recovers, "catch-up" is a business decision, not just an infrastructure option.

| Policy | Handling | Potentially suitable example |
| --- | --- | --- |
| Skip missed runs | Do not run occurrences that no longer have value | Certain time-sensitive reminders |
| Catch up per obligation | Keep each period and process missing obligations | Period reconciliation where each period needs its own result |
| Coalesce and evaluate current state | Apply the latest still-valid change | Syncing current active price after multiple update points |
| Reject overly late and escalate | Do not auto-create effects outside permitted window | Actions with strict approvals or tight deadlines |

Example: price A takes effect at 09:00, price B takes effect at 10:00, and the scheduler recovers at 11:00. If the goal is the current effective price, applying B and then applying A because messages arrive out of order is wrong. Effective intervals and versions may need to be evaluated so only the currently valid price is applied.

For periodic billing, discarding all old periods to run only the latest one could drop obligations. Policies must bind to the action type rather than picking one strategy for all schedules.

Catch-up needs limits on count, load, and duration. However, load limits must not make missing obligations disappear; there must remain a pending state, policy-skipped evidence, or follow-up handling requests.

Maximum lateness must be measured from the original obligation timestamp. Retries, re-queuing, or changing workers must not reset `scheduledFor` to keep legitimizing an out-of-window command.

## 12. Run identity and business obligation identity

Two deduplication layers solve two different problems:

- **Schedule run:** a candidate generated from the rule, time zone, policy, and schedule version.
- **Business obligation:** the actual effect that must occur the exact contracted number of times.

A run record may store:

```yaml
scheduleId: schedule-431
scheduleVersion: 4
requestedLocalTime: 2026-11-22T09:00:00
zoneId: Asia/Ho_Chi_Minh
selectedOffset: "+07:00"
scheduledFor: 2026-11-22T02:00:00Z
businessDate: 2026-11-22
operationId: price-tenant-17-2026-11-22
state: PLANNED
```

During a repeated hour, two candidates can share `requestedLocalTime` while differing in offset and instant. If policy picks both, candidate identity must distinguish them.

However, if there is only one fee per business day, the business deduplication key can be based on unit, contract, fee type, and period. Two different candidates still must not create two fees for that same obligation.

Do not rely solely on `scheduleVersion` or `scheduledFor` as proof that a new effect is permitted. Editing a schedule from version 4 to 5 may create a different candidate that still belongs to an already-completed obligation.

Unique constraints and transactions are needed in the appropriate data store. Checking "no run yet" and then inserting without atomic protection can still produce duplicates when multiple schedulers compute the same slot.

## 13. Schedule changes, cancellations, and stale messages

A modified schedule does not make pending messages vanish.

Suppose an authorized user changes price activation from 09:00 to 12:00. The old version's message already entered the queue at 08:55. A worker running at 09:00 must check whether that version is still permitted to apply.

An execution protocol may include:

```text
Inside the transaction at the effect-creation point:
  1. Lock or protect the schedule version, run, and related objects.
  2. Obtain authoritative time after necessary lock waits.
  3. Verify the schedule is not cancelled and the run's version is still valid.
  4. Verify scheduledFor <= now as well as effective and lateness windows.
  5. Verify current authority, approvals, and object state.
  6. Atomically check or claim the business obligation lock.
  7. Create the effect, persist results, audit, and outbox within the appropriate scope.
```

Edit, cancel, and execution flows must coordinate using the same locking or versioning mechanism. Reading a schedule from cache and updating the object afterward does not guarantee the schedule was not cancelled in between.

Publish how in-flight tasks are handled. If an execution transaction legitimately won the lock before a cancellation transaction under the chosen serialization protocol, it may finish before cancellation takes effect. Do not promise retroactive cancellation of already-committed effects.

For target services outside the database, internal locks do not automatically lock external effects. Versions, fencing tokens, idempotency keys, or target-side conditional checks may be required. Cancellation effectiveness must be defined in that protocol; simply adding a version field to a message is insufficient.

A run rejected due to a stale version should receive an explicit outcome like `SUPERSEDED` per the system's model. Do not infinitely retry a command whose validity conditions have been lost.

## 14. Time sources, precision, and time zone rule changes

### 14.1. Use consistent time sources for decisions

Servers can experience clock skew. If the API, scheduler, and database each decide deadlines using their own clocks without clear bounds, a task could be permitted in one place and rejected in another.

Define the authoritative time source for each decision. Inside a local transaction, time can be obtained from the database or a designated source, but the semantics of the function used must be understood. Some functions return transaction start time rather than real time at call time; after a long lock wait, that value may be unsuitable for checking fresh deadlines.

Do not add "a few minutes of grace" implicitly to treat an expired permission as still valid. Grace periods, if allowed, must be an explicit part of defined policy and assessed for impact.

A pre-commit check does not guarantee the commit happens before an absolute deadline. If strictness up to the exact moment an effect applies is required, design the decision point and execution mechanism accordingly and define how in-flight operations are handled.

### 14.2. Wall clocks and monotonic clocks serve different roles

`Instant` is suitable for storing schedule points, expirations, and contracted time evidence. A monotonic clock is suitable for measuring wait intervals or elapsed run duration within a single process.

For example, in Java, `System.nanoTime()` can measure local duration, but must not be used as calendar time stored in a database or compared across two machines. Conversely, wall-clock adjustments can affect duration measurements if two date-time values are subtracted blindly without considering semantics.

If the wall clock jumps backward and passes the same point again, business deduplication keys must still block a second effect. If the clock jumps forward, the missed-run policy must decide handling rather than executing everything immediately by default.

### 14.3. Time zone rules can change

A future local-time schedule depends on the time zone rule dataset in use. Machines running different data versions can compute different results when relevant rules have been updated.

Clarify the intent:

- **Keep fixed instants:** suitable when parties agreed on an absolute instant and changes require a separate workflow.
- **Keep local time:** future runs may need recomputation when rules change, per approved policy.

Store enough evidence to explain the calculation: requested local date-time, zone name, chosen offset, resulting instant, and rule version information if the platform provides it.

When recomputing unexecuted runs, handle schedule versions and old messages so two effects are not created. Already-executed runs must preserve history; do not rewrite past instants under new rules and lose original evidence.

## 15. Permission to edit time is also permission to alter effects

Someone not permitted to edit monetary amounts can still cause harm if allowed to arbitrarily shift when prices take effect or when billing runs.

Object-level controls are needed for:

- Creating, editing, and cancelling schedules for each unit.
- Changing time zone, effective date, repeated-hour policy, and missed-run policy.
- Permitting early runs, catch-up, or backdated execution.
- Changing the schedule of an already-approved object.
- Replaying messages or triggering manual runs.

Changing any of those fields can alter effects, so approval must bind to specific content and versions. Do not retain an old approval when the caller shifted the time into a window they are not authorized to use.

APIs must not trust fields like `force=true`, `timezoneOverride`, or `clientNow` to bypass conditions. If emergency execution permissions exist, that must be a separate action with appropriate scope, reason, and auditing.

## 16. Running scenario: scheduled price activation

Suppose `tenant-17` has price A starting at 09:00 and price B starting at 10:00 on the same day in `Asia/Ho_Chi_Minh`.

1. An authorized user creates schedules with explicit time zone, effective window, and late-run policy. Approved content binds to the exact version.
2. The scheduler converts local timestamps into instants and stores time-resolution details. Scheduler replicas must not create duplicate candidates under the chosen key.
3. Processing halts until 11:00. Both messages may appear after recovery.
4. The worker reloads the schedule and current state. Aiming to maintain the currently active price, it evaluates which price is still valid instead of blindly applying all old messages sequentially.
5. Price B is applied per permissions, version, and invariants. Price A's message arriving later must not overwrite B merely because it was just received.
6. If schedule B was cancelled before a valid decision point, the worker processes according to the new version and current policy, rather than trusting stale payloads.
7. A re-run request does not create duplicate effects or retroactively alter finalized orders. Order prices are determined by order rules, not arbitrarily rewritten by price-sync jobs.

This design can also store effective price intervals so the ordering path selects prices itself based on authoritative time. In that case, the scheduler handles auxiliary data updates or notifications, and pricing decisions do not depend solely on whether a job ran on time.

## 17. Testing time boundaries and abuse paths

Use controllable clocks, fixed time zones per test case, and defined rule sources. Do not wait for an actual clock-change day to test.

| Scenario | Result to prove |
| --- | --- |
| Same schedule run on machines with different OS time zones | Result follows the schedule's time zone, not the server's |
| Input missing zone for a local time requiring one | Rejected or prompts per contract; never guessed |
| Date-time falls inside a gap | Handled per policy, with evidence of skip or adjustment |
| Date-time falls inside an overlap | Picks one or two instants accurately per policy |
| Input offset mismatches the zone | Rejected; does not silently alter meaning |
| Exactly equal to start time | Considered valid per inclusive endpoint |
| Exactly equal to end time | No longer valid per exclusive endpoint |
| Permission expired but revocation job has not run | Access path still denies based on expiration |
| Task runs early due to queue signal | Does not create effects before `scheduledFor` or business window |
| Task runs late after approval expired | Re-checks and rejects or routes per policy |
| Two repeated-hour runs belong to one fee obligation | Does not create two fees |
| Schedule edit produces a new candidate for a completed obligation | Does not recreate effect merely due to different version or instant |
| Stale message arrives after schedule cancellation | Does not pass version and state checks |
| Two price changes arrive out of order | Old price does not overwrite currently effective newer price |
| Catch-up after long downtime | Preserves periods, load limits, and unresolved obligation trail |
| Wall clock jumps backward and crosses the same point | No repeated business effect |
| Wall clock jumps forward across multiple points | Applies missed-run policy; does not silently skip or run all |
| User in another unit edits time zone or run time | Blocked by object-level permissions |
| Edit timing after approval | Old approval is not reused for modified content |
| Time zone rule update for future schedules | Recomputes or preserves instants per policy without duplicates |

For concurrency tests, control the ordering of schedule edits, lock acquisition, time checks, effect creation, and commits. Testing only the computed list of instants is insufficient; verify final business conditions and actual effect counts too.

For cron, use test cases proving the semantics of the exact deployed parser, especially combinations of day-of-week, day-of-month, and time zones. When upgrading libraries or changing parser configuration, re-evaluate affected schedules.

## 18. Decisions that must be explicit in the design

A sufficiently concrete schedule contract must answer:

1. Is this a local-time schedule or an interval-based schedule, and what is the anchor?
2. Which unit does the time zone belong to, and who can select and change it?
3. How are non-existent hours, repeated hours, and day boundaries handled?
4. Which business period does each run belong to, and what is the deduplication obligation key?
5. Are effective endpoints inclusive or exclusive, and at what precision?
6. If running early, running late, or missing multiple runs, what actions remain permitted?
7. Where does the effect-creation path re-verify time, permissions, and state?
8. How do editing or cancelling a schedule affect pending messages and running tasks?
9. When time zone rules change, does the schedule preserve instants or preserve local time?
10. What evidence explains why an effect occurred at that time?

Accurate time interpretation keeps schedules faithful to business intent across multiple servers, multiple time zones, and delayed runs. Timestamps, versions, and obligation keys must participate together in execution decisions so schedules cannot become a bypass around expirations or create duplicate effects.
