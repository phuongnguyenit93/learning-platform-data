# Schedule modification — Protecting schedule changes

## 1. Why is modifying a schedule a sensitive business operation?

A schedule determines when the system closes an accounting period, pays out merchants, expires access permissions, or executes a data processing batch. Changing the timing can alter business outcomes even when the job type and handler code remain unchanged.

For example, someone with permission to modify a schedule could:

- Move a payout forward before approvals are completed.
- Increase frequency to consume quotas multiple times or cause overload.
- Indefinitely postpone a permission revocation or fraud check job.
- Change the time zone so the job runs on a different business date.
- Enable catch-up to execute hundreds of periods that the approver did not anticipate.
- Modify the target object scope while changing the run time so the job reaches unauthorized data.

**Schedule modification** is a controlled change to schedule configuration, which may include recurrence rules, time zone, start and end times, enabled/disabled state, catch-up policy, and execution limits.

In business logic security, the goal is to ensure a schedule change takes effect only with proper authorization, within the approved scope, and without breaking business invariants. A successfully modified schedule does not mean previously created jobs vanish or an in-flight external command can be recalled.

### Running scenario

A payment platform has a `DAILY_PAYOUT` schedule per merchant, running at 09:00 in `Asia/Ho_Chi_Minh`. Each business day may produce only one standard payout batch for that merchant.

A merchant wants to change to 08:00 starting on a specific date. Modifying the schedule must uphold these rules:

1. Only authorized users within the right tenant and merchant may propose changes.
2. Critical payout schedules require independent approval under policy.
3. The change applies only to the approved content and effective time.
4. A business day must not be paid out twice because both the old and new schedules generate occurrences.
5. Jobs already claimed or with payment commands already sent must be handled via dedicated procedures.
6. Limits, hold conditions, and transaction approval steps must still be checked at payout time.

The rules and timestamps in this lesson are design examples, not a mandatory policy for every system.

## 2. Data model: separating schedule, revisions, and runs

Do not treat a schedule as a single row containing only `cronExpression` and `enabled`. To handle changes safely, distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| Schedule | Stable identity of a schedule within a business scope | Merchant M's standard payout schedule |
| Schedule revision | A stored schedule configuration and effective window | Revision 12 runs at 09:00, revision 13 runs at 08:00 |
| Change proposal | A proposed change, not yet implicitly authorized to execute | Request to change time starting on day D |
| Approval | Decision approving specific content | Approver, fingerprint, scope, expiration |
| Occurrence | A due slot or period the schedule intends to process | Day D's standard payout batch |
| Job | Technical work item executing the occurrence | Work item in the queue |
| Attempt | One execution try of a job | First try or retry |
| Business effect | Business outcome to protect | Creating a payout batch or sending a payment command |

A revision identifies which schedule produced a plan. It should not automatically grant permission to re-execute an already-processed period.

### 2.1. Occurrence keys must reflect business semantics

For the once-daily payout example:

~~~text
UNIQUE(tenantId, merchantId, payoutPurpose, businessDate)
~~~

If the key is only `(scheduleId, revision, scheduledFor)`, changing the run time can create a new occurrence with a different key and still pay out a second time on the same day.

Conversely, a system that genuinely allows multiple batches per day needs to include the batch session or batch type in the identifier according to approved rules. Do not pick an overly broad key that blocks valid runs.

### 2.2. Modification scope must be separated from execution payload

Modifying a schedule does not automatically allow modifying the job type, beneficiary, tenant, amount, or running under another service account's permissions. Those fields require corresponding permissions and workflows.

APIs should have dedicated input models for schedule editing. Do not arbitrarily map every JSON field onto the stored entity, as this can expose internal fields such as `approvedBy`, `activeRevision`, `nextFireAt`, or `bypassApproval`.

## 3. Business invariants when modifying schedules

### 3.1. Right subject, right object, right change type

"View schedule" permission differs from "change time," "enable catch-up," "pause," or "change time zone." Every API must check permissions by schedule, tenant, target object, and the fields being modified.

Someone permitted to adjust the time within an allowed window is not automatically allowed to turn a daily schedule into a continuous schedule.

### 3.2. No lost updates or overwriting newer decisions

Every change must bind to the schedule's expected version. If two people read version 12 concurrently, only one change may commit on top of that version. The other must review the current state rather than silently overwriting.

Version checking must occur inside the same conditional update or transaction protecting the record. Comparing versions only in the UI does not prevent concurrent requests.

### 3.3. Approval binds to immutable content

~~~text
ApprovedChange
    = scheduleId
      + baseVersion
      + normalizedScheduleSpec
      + effectiveAt
      + affectedScope
      + catchUpPolicy
      + approvalPolicy
~~~

Components that alter meaning must be stored or bound via a fingerprint. Editing the time, time zone, effective time, or catch-up after approval must require creating a new proposal or re-approving under policy.

Do not use an `approved=true` flag that persists after the payload has changed.

### 3.4. Old revisions must not keep generating work outside their effective window

A revision has a clear effective window, typically expressed as a half-open interval:

~~~text
effectiveFrom <= scheduledFor < effectiveTo
~~~

New revisions replace the future portion under policy. Intervals of the same schedule must not overlap unless intentionally modeled. Schedulers using stale data must be blocked when attempting to save or claim an occurrence that is no longer valid.

Cache-invalidation events are helpful for reducing latency, but they are not proof that all schedulers have stopped using the old revision.

### 3.5. A change does not grant permission to bypass business limits

Changing the time or creating a new occurrence must not bypass payout approvals, limits, balances, duplicate-payout prevention rules, or merchant lock states.

If there is a condition to "only run after the permitted time," the worker must check it on the server when claiming work or creating the effect. A message already sitting in the queue is not proof that execution time is valid.

### 3.6. Modifying a schedule must not erase accountability for already-spawned work

Canceling future plans and handling in-flight jobs are two different decisions. Do not flip all old jobs to `CANCELLED` merely so the UI shows the new schedule has taken effect.

Preserve evidence of which occurrences were replaced, which were claimed, and which effects already occurred or have unknown outcomes.

## 4. Authorizing and approving changes

### 4.1. Permissions by action and data field

Authorization can be structured as follows:

| Operation | Controls to consider |
| --- | --- |
| Change time within permitted window | Object schedule edit permission, version, and frequency limits |
| Change time zone or business date | Dedicated permission and preview of impact on periods |
| Increase frequency | Frequency thresholds, resource budgets, and business limits |
| Enable or edit catch-up | Time span, period count, capacity, and appropriate approval |
| Pause sensitive tasks | Protection priority, pause duration limit, and notification channels |
| Extend or postpone end time | Permission to alter expiration, not just cron expression edit rights |
| Change beneficiary or job type | Separate business workflow; do not bundle into time-edit permission |
| Approve or force-apply | Independent permission, exception conditions, and audit |

For permission-revocation schedules, beneficiaries should not be able to postpone expiration themselves merely because they own the object. Object ownership does not imply permission to modify every control attribute of that object.

### 4.2. Maker-checker for high-impact schedules

A flow may look like:

~~~text
DRAFT → PENDING_APPROVAL → APPROVED → COMMITTED
                         ↘ REJECTED
                         ↘ EXPIRED
~~~

`COMMITTED` here means the revision and effective window have been authoritatively stored; the revision may only begin applying in the future. Do not confuse proposal states with job states.

Approvers need to see the old configuration, new configuration, effective time, projected runs added or removed, catch-up policy, and target scope. A screen showing only "change cron" is insufficient to evaluate impact.

If two distinct people are required, the server must compare the actual initiator and approver identities. Do not merely hide the self-approve button in the UI.

### 4.3. Re-verify before commit

Approval cannot remain valid indefinitely on top of a changed underlying state. Before committing, verify:

- The schedule is still at the approved base version.
- The canonicalized content and scope still match the approval decision.
- The decision has not expired or been revoked.
- The approver meets the decision's validity policy.
- Current business conditions still permit the change.

If a version change renders the proposal stale, return a conflict and require re-evaluation. Do not automatically merge a sensitive change onto a newer version just to save steps.

## 5. Checking time semantics, not just syntax

A syntactically valid schedule expression can still produce dangerous plans. Check actual outcomes within a bounded preview window.

### 5.1. Attributes must be checked together

A canonicalized configuration might include:

~~~json
{
  "scheduleType": "DAILY_LOCAL_TIME",
  "localTime": "08:00",
  "timeZone": "Asia/Ho_Chi_Minh",
  "startDate": "2026-11-24",
  "endDate": null,
  "misfirePolicy": "SKIP",
  "catchUpPolicy": "NONE",
  "maxOccurrencesPerBusinessDay": 1
}
~~~

This is an example of a business-declarative model. Not every system needs to let users enter free-form cron. If cron is used, its syntax, field count, and interpretation must belong to a defined system dialect; do not take browser parse results as authoritative decisions.

The server must validate:

- Schedule type, value domains, time zone, and start/end date relationships.
- Maximum frequency, minimum interval if any, and run count within the preview horizon.
- Allowed time windows, business days, and holidays per policy.
- Catch-up limits and behavior when the scheduler misses a scheduled time.
- Expected cost and limits on objects a single run may touch.
- Business-specific conditions, such as not running before data cutoff time.

Limit input length, preview occurrence count, and computation time so large expressions or time spans cannot exhaust API resources.

### 5.2. Once per day differs from at least 24 hours apart

Changing from 09:00 on day D to 08:00 on day D+1 creates a 23-hour gap.

If the invariant is "one payout batch per business day," the change may be valid. If the invariant is "two batches must be at least 24 hours apart," this change does not meet the condition.

Model the real constraint and check against the corresponding timestamps. Do not use calendar day counts to infer elapsed duration, or vice versa.

### 5.3. Time zones and non-existent or repeated times

For local-time schedules, store the time zone alongside the local-time intent and compute concrete execution instants using that zone's rules.

Some time zones have seasonal clock transitions, causing a local time to not exist or occur twice. Policy must state clearly whether to skip, shift, or pick which occurrence, and use occurrence identifiers clear enough to avoid unintended duplicate runs.

Changing the time zone can change the business date even if the displayed clock time stays the same. Time zone rule updates can also affect future schedules; this is a controlled operational change requiring plan re-evaluation when affected.

### 5.4. Effective time and past timestamps

`effectiveAt` is verified by the server against policy and a trusted time source. Do not accept a past timestamp and automatically interpret it as "run all missed periods."

For forward-only changes, policy may require a buffer between commit time and effective time. If a user wants catch-up, require an explicit request with permitted scope and period limits.

Define exact boundaries, such as the new revision applying to scheduled times from `effectiveAt` onward. Periods due before the boundary are handled under a separate backlog policy, rather than silently deleted or re-run.

## 6. Safe change flow from API to revision

### 6.1. Requests contain only fields the caller is allowed to edit

Example change proposal:

~~~http
POST /schedules/sch_318/change-proposals
Content-Type: application/json

{
  "expectedVersion": 12,
  "idempotencyKey": "change-merchant-time-781",
  "newSpec": {
    "scheduleType": "DAILY_LOCAL_TIME",
    "localTime": "08:00",
    "timeZone": "Asia/Ho_Chi_Minh",
    "catchUpPolicy": "NONE"
  },
  "effectiveAt": "2026-11-24T00:00:00+07:00",
  "reason": "Agreed adjustment to operating hours"
}
~~~

Tenant and target object are verified from the session and server data. Do not allow callers to set the approver, approval status, or computed time fields such as `nextFireAt`.

If using PATCH, explicitly define the meaning of missing fields, `null` fields, and empty values. For example, `endDate: null` may mean removing an end limit, which is a high-impact change rather than a formatting detail.

Disallowed fields must be rejected or handled per an explicit input contract. Do not persist them via mass assignment.

### 6.2. Previews must show the diff

Preview output should show:

- Old and new configurations after canonicalization.
- Runs added, removed, or moved within the displayed window.
- Affected business dates and already-existing occurrences.
- Number of periods eligible for catch-up along with limits.
- Unsatisfied invariants or approval requirements.
- Baseline data version and calculation timestamp.

A preview does not lock the entire system. Its results can go stale when the schedule or occurrences change; the commit step must still re-check authoritative conditions.

### 6.3. Atomic commit and durable event recording

The code below is Java-style pseudocode for an already-approved proposal. Locking, deduplication, and repository functions must be implemented appropriately for the database.

~~~java
ChangeReceipt commitScheduleChange(Actor actor, CommitCommand command) {
    return transaction.execute(() -> {
        TenantId tenantId = authorization.resolveTenant(actor);

        ChangeProposal proposal = proposals.lockByTenantAndId(
            tenantId, command.proposalId()
        );
        authorization.requireCanCommitChange(actor, proposal);

        CommandSlot slot = commandDedup.claimOrLoad(
            tenantId, actor.requesterScope(), "COMMIT_SCHEDULE_CHANGE",
            command.idempotencyKey(), proposal.approvedFingerprint()
        );
        if (slot.isCompleted()) {
            authorization.requireCanViewSchedule(actor, proposal.scheduleId());
            return slot.previousReceipt();
        }

        Schedule schedule = schedules.lockByTenantAndId(
            tenantId, proposal.scheduleId()
        );
        concurrency.requireVersion(schedule, proposal.baseVersion());
        approvals.requireValidFor(proposal, schedule, actor);

        ScheduleSpec spec = validation.revalidateApprovedSpec(proposal);
        policy.requireAllowedEffectiveAt(proposal.effectiveAt());
        policy.requireBusinessInvariants(schedule, spec, proposal);
        timeline.requireNoConflictingCommittedChange(schedule, proposal);

        // Update effective windows and add revision in the same transaction.
        ScheduleRevision revision = timeline.commitRevision(
            schedule, spec, proposal.effectiveAt()
        );
        schedule.incrementVersion();
        proposals.markCommitted(proposal, revision.id());

        audit.recordScheduleDiff(actor, schedule, proposal, revision);
        outbox.append(ScheduleRevisionCommitted.from(schedule, revision));

        ChangeReceipt receipt = ChangeReceipt.committed(
            schedule.id(), revision.id(), revision.effectiveFrom()
        );
        commandDedup.complete(slot, receipt);
        return receipt;
    });
}
~~~

Idempotency must have a unique constraint within the chosen scope, compare fingerprints, and handle concurrent requests. The same key with different content must not create a new revision. The branch returning a prior result must still verify view permissions.

A simple design might allow only one pending future change per schedule. If multiple changes are allowed, a timeline model and corresponding conflict rules are needed; do not let approved revisions overlap arbitrarily.

The revision, effective window, version, proposal state, audit, and outbox must commit consistently. If the transaction rolls back, do not emit notifications claiming the change was accepted.

### 6.4. Do not depend on a one-off cache-clear call

After commit, a publisher emits events for schedulers to refresh data. The publisher can crash or events can be redelivered; therefore use an outbox and idempotent consumers.

Safety invariants must not depend on "all nodes were told to refresh." When a scheduler saves an occurrence or a worker claims work, check the authoritative record to block invalid revisions.

If a future revision has committed, its effective window must suffice for making the right decision even if a process updating a display status to "active" lags behind.

## 7. Races between schedule modification and scheduler occurrence creation

### 7.1. Typical scenario

~~~text
T1: Scheduler A reads revision 12, run time 09:00.
T2: API commits revision 13, run time 08:00 starting day D.
T3: Scheduler A uses the stale snapshot to create a 09:00 occurrence for day D.
T4: Scheduler B creates an 08:00 occurrence for day D under the new revision.
~~~

If each scheduler trusts only an in-memory snapshot, two jobs can appear for the same day. Controls are needed both at planning time and when claiming execution.

### 7.2. Saving occurrences under authoritative conditions

When materializing an occurrence, the scheduler needs an operation protected by a transaction, lock, or equivalent condition:

1. Read the schedule's current timeline and version.
2. Verify the revision being used still applies to the scheduled time.
3. Determine the period's business key, not just the technical timestamp.
4. Create the occurrence via a unique constraint or update the existing plan per rules.
5. Record the job-enqueue event within the same durable boundary.

If the version changed since the snapshot used for calculation, the scheduler must recompute or re-verify before writing. Do not write anyway and hope duplicate runs will simply be ignored.

### 7.3. Already-planned occurrences must be reconciled

If day D's occurrence already exists at 09:00 while still in `PLANNED` state, the system can move it to 08:00 per the approved change. Moving it must conditionally update the revision, timestamp, and `planVersion`.

Old messages carrying a prior plan version must be ignored by workers or routed to reconcile against the current record. Do not let an old message overwrite the new timestamp.

If all future occurrences cannot be scanned and updated inside the schedule-edit transaction, an incremental reconciliation mechanism can be used. During that window, checks at job claim time must block invalidated plans. "Pending reconcile" must never mean allowing both the old and new plans to run.

### 7.4. Do not stuff revision into the key to avoid conflicts

If a new occurrence conflicts with an existing business key, inspect that occurrence's state:

- Still planned: can be replanned via permitted state transitions.
- Claimed: apply the policy for handling in-flight work.
- Succeeded: do not create additional effects for the same period.
- Outcome unknown: reconcile before deciding.
- Cancelled before effect: recreate or reopen only under audited rules.

Adding revision to the key merely so the insert stops failing can mask business bugs instead of solving them.

## 8. Already-created or running jobs must be handled separately

| Work state | Applicable policy | What must not be assumed |
| --- | --- | --- |
| Occurrence not yet created | Generate from current timeline | Stale snapshots can still be used arbitrarily |
| `PLANNED`, unclaimed | Conditionally move or cancel per new revision | Queue messages vanish automatically upon schedule edit |
| `CLAIMED`, no effect yet | Re-verify plan; revoke or continue per policy | Revoking a lease means the old worker has already stopped |
| External command sent | Preserve evidence and handle per external contract | Changing the time can undo an already-sent command |
| `SUCCEEDED` | Preserve history, protect business key | Editing the schedule grants permission to re-run the same period |
| `UNKNOWN` | Reconcile, maintain related obligations | Not seeing success means an effect definitely did not occur |

At job claim time, the worker must check the occurrence, plan version, permitted time, and current invariants. The claim operation must be atomic to prevent two workers from claiming the same slot.

If leases or fencing tokens are used, they only protect places that actually verify the token. A payment gateway unaware of internal tokens still needs an effect key or dedicated duplicate-effect protection.

For work already claimed before the change boundary, the system must publish a clear policy: continue the accepted obligation, or require re-checking before the effect point. Do not expect a schedule-change notification to reach every running worker in time.

## 9. Catch-up, pausing, and resuming schedules

### 9.1. Distinguishing schedule changes from catch-up requests

A misfire occurs when the system misses a scheduled time, such as during scheduler downtime. Handling policies may skip periods, coalesce into one run, or execute periods within limits.

Modifying a schedule must not automatically grant permission to catch up all past timestamps. A catch-up request should specify separately:

~~~text
scheduleId
revision or business decision to use
permitted period range
catch-up purpose
maximum occurrence count
rate and capacity limits
requester, approver
~~~

Each period must still have a stable business key. Replaying a catch-up request must not recreate already-succeeded periods.

If input data or calculation policies for past periods differ from the present, determine the snapshot or business version to use for processing. Picking the "current revision" does not prove it is the right way to process all old periods.

### 9.2. Resuming a schedule does not mean running the entire backlog

When unpausing, explicitly decide whether to:

- Continue from the next period.
- Process a bounded number of still-eligible periods.
- Create a catch-up request requiring approval.

Limits must be enforced on the server, even when users call the API directly. Bulk edits followed by resuming must not bypass the tenant's catch-up budget.

### 9.3. Do not let schedule edits disable expiration controls

For permission revocation, account locking, or resource expiration schedules, access control should evaluate expiration at the point where permissions are used if that is a system invariant. Do not rely solely on a future cleanup job to remove access.

If the permission-cleanup job lags, an expired permission must still be rejected at the check point under policy. That way, editing or pausing the scheduler cannot become a way to extend permissions past expiration.

Pausing a protective schedule requires an expiration time and proper monitoring. If emergency exceptions are allowed, store the exception as an explicit, scoped decision rather than silently editing configuration so no one notices a control was delayed.

## 10. Abuse paths via APIs and configuration

### 10.1. Modifying internal fields or exceeding scope

Values such as `approvedBy`, `tenantId`, `jobType`, `runAs`, `activeRevision`, and `nextFireAt` must not become free-form fields on a time-change endpoint.

Clients may propose permitted timestamps and configurations. The server determines approval status, revision, execution permissions, and next run time from verified data.

Auxiliary APIs also need protection: preview, clone schedule, create template, bulk edit, toggle, and the "run now" button. Cloning a schedule and enabling it can create duplicate effects if the business key binds only to the schedule ID.

### 10.2. Revision churn and resource exhaustion

An attacker with limited permissions could continuously edit the schedule time to force replanning, emit numerous refresh events, or generate computation load.

Mitigations include per-tenant and per-principal change rate limits, pending proposal caps, preview occurrence caps, catch-up period caps, and processing budgets. Throttling repeated operations must not drop audit trails or let unverified changes slip through.

Priority levels should not come solely from the request. Callers must not self-assign "urgent" to skip the approval queue or exceed resource limits.

### 10.3. Shifting schedules to evade business conditions

If reporting, fraud checks, or approvals are expected to finish before payout, the payout worker must verify evidence of required completion. Never merely assume "the schedule is always set after the check hour."

Similarly, approval deadlines, hold periods, or permission expirations must be conditions enforced in the respective business logic. Someone changing a time must not accidentally or intentionally turn a timing assumption into a workflow bypass.

### 10.4. Deleting and recreating schedules

Deleting a schedule and creating a new one can bypass deduplication if all history is tied to the old technical ID. Business keys must continue protecting the objects and periods the business cares about.

Keep enough history to know which schedule processed a period. If a schedule-replacement operation exists, it must link the old and new schedules per rules rather than erasing evidence just to avoid conflicts.

## 11. Testing logic attack scenarios

Tests must observe revisions, timelines, occurrences, jobs, and final effects. A successful response does not prove the old schedule lost its ability to spawn work.

| Scenario | How to trigger | Outcome to prove |
| --- | --- | --- |
| Cross-tenant schedule edit | Swap schedule ID or target object in request | Cannot read, preview, edit, or approve out of scope |
| Mass assignment | Add `approvedBy`, `runAs`, `nextFireAt` | Internal fields cannot be controlled by the client |
| Time-edit privilege escalation | Use the same endpoint to enable catch-up or change job type | Field- and action-level authorization checks apply |
| Self-approval | Proposer calls the approve API directly | Blocked when policy requires independence |
| Edit after approval | Change time zone, effective time, or catch-up after approve | Fingerprint mismatch; requires re-evaluation |
| Two concurrent changes | Two requests using the same expected version | No lost update; only one valid change commits |
| Commit retry | Same key and payload sent multiple times | One revision and one logical outcome |
| Key reuse with wrong content | Same key with a different proposal or configuration | Rejected as conflict |
| Past effective time | Send an old `effectiveAt` to trigger catch-up | Unapproved past periods are not automatically executed |
| Too dense or too large | Valid expression generating too many periods | Bounded by policy and budget |
| Time zone shifts the date | Keep clock time, change time zone | Preview and re-verify business date |
| Special local times | Period falls in a non-existent or repeated hour | Follows defined policy; no unintended duplicates |
| Scheduler holds stale cache | Commit new revision then let an old node materialize | Conditional save blocks or recomputes old plan |
| Occurrence already queued | Change time after old message was sent | Worker checks plan version and current time |
| Intra-day time change | Old period succeeded; new schedule still has a run time on the same day | Business key blocks second payout |
| Cancel racing with claim | Worker claims job during replan or cancel | Outcome follows atomic state transitions and effect-point policy |
| External command outcome unknown | Edit schedule when job times out after sending payment | Reconcile; do not treat schedule edit as proof the command never ran |
| Resume after many days | Resume schedule with a large backlog | Catch-up policy and limits are upheld |
| Clone or recreate schedule | New schedule targeting same merchant and period | Cannot bypass invariants using a new schedule ID |
| Lost refresh event | Stop publisher or drop a cache notification | Authoritative checks still block invalid plans |
| Attempt to postpone expiration control | Shift permission revocation job | Expired permissions are still denied at point of use under policy |
| Revert to old version | Try updating back to old configuration to roll back | Creates a new change with version and approval; does not rewind history |

Concurrency tests should run against the system's real database and control snapshot reads, revision commits, materialization, and claims. For time, use a controllable clock in tests to place execution precisely before, at, and after `effectiveAt`.

There is no need to wait hours of wall-clock time to test a day boundary. What needs to be proven is how the system classifies periods and transitions state at those boundaries.

## 12. Auditing, metrics, and post-change reconciliation

### 12.1. Evidence that must be linkable

Each change should be traceable through:

~~~text
scheduleId
  ├── proposalId + proposer + reason + baseVersion
  ├── canonicalized configuration diff + fingerprint
  ├── approval decision + approver + expiration
  ├── revisionId + effective window + post-commit version
  ├── eventId + change event delivery history
  └── occurrences moved, skipped, kept, or needing reconciliation
        └── related jobs, attempts, and business effects
~~~

Keep proposal, approval, commit, and effective times as distinct data points. Do not overwrite old history with the new configuration and lose the ability to explain why an occurrence was created.

Schedule-edit permission must not allow editing or deleting approval evidence and execution outcomes. Retention periods must match replay windows, post-audit, and business reconciliation needs.

### 12.2. Metrics reflecting correctness

Useful metrics include:

- Number of changes rejected due to permissions, version, fingerprint, or invariants.
- Time from commit until schedulers observe the new revision.
- Number of materializations or claims blocked due to stale plans.
- Number of future occurrences still needing reconciliation.
- Number of missed periods, catch-up periods, and throttled capacity.
- Number of business key conflicts and actual duplicate effects.
- Age of work items with unknown or unresolved outcomes.
- Number of sensitive schedules paused beyond permitted limits.

A node using stale cache that gets blocked before creating an effect shows the control layer worked. Distinguish that from cases where duplicate payouts occurred.

### 12.3. Reconciliation must not legitimize bad data

Reconciliation tasks can look for occurrences outside revision intervals, stale plan versions, periods with multiple jobs, or changed schedules with ambiguous backlogs.

When correcting errors, record the decision and evidence. Do not alter the `scheduledFor` of an already-occurred effect just to make it look aligned with the new revision. Scheduled time, actual time, and detection time must be kept separate.

## 13. Incident handling and controlled rollback

If a schedule change shows signs of error:

1. Identify the affected tenant, schedule, revision, and periods.
2. Restrict new job creation or claims strictly within the at-risk scope.
3. Inspect which occurrences are only planned, claimed, succeeded, or have unknown outcomes.
4. Reconcile external effects before replaying or creating replacement periods.
5. Create a corrective change with the current version, reason, and appropriate approval.
6. Reconcile future plans while tracking incomplete old obligations.
7. Re-verify business invariants and record remediation outcomes.

Rolling back configuration does not mean deleting the new revision and resetting the version number to an old value. It is a subsequent change with its own timeline and effective window. Already-sent commands or processed periods are not automatically undone when configuration reverts to an earlier hour.

In the example of changing payout time from 09:00 to 08:00, a correct outcome would be: the new revision is approved for day D, day D's unexecuted occurrence is conditionally replanned, old messages lack the plan version needed to execute, and the merchant still receives only one standard payout for the day. If that period already succeeded, the system preserves evidence and blocks the second batch rather than creating a new occurrence at the new time.

Protecting schedule modifications requires connecting configuration permissions with execution state. Revisions, effective windows, approvals, business keys, and claim-time checks ensure time modifications cannot become a way to bypass workflows or create effects outside approved intent.
