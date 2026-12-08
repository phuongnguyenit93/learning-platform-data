# Scheduled action ownership

## 1. Objectives and scope

In the **Schedulers** chapter, scheduled action ownership answers the questions: who is responsible for an action that will run in the future, who is allowed to manage it, and whose principal permissions does the system rely on when executing?

A schedule can outlive a login session, an administrator's tenure, or the ownership relationship of a target object. If the system only records the creator and then lets the scheduler execute indefinitely using a service account with broad permissions, a revoked permission can continue creating business effects.

After this lesson, learners can:

- Distinguish between the creator, the business owner, the execution authority principal, and the worker processing a run.
- Bind a schedule to a specific tenant, target object, action, and management permissions.
- Design a lifecycle for ownership transfer, pausing, and handling schedules that lose a responsible principal.
- Prevent stale runs from continuing to create effects after a schedule or ownership changes.
- Coordinate transactions, versions, leases, and idempotency to protect business invariants.
- Test schedule hijacking, unauthorized ownership transfer, replay, and execution using expired permissions.

The data models, states, and APIs in this lesson are an illustrative design. Actual policies must be determined from business requirements and the acceptable tolerance for permission revocation latency.

## 2. Four distinct questions about ownership

Do not collapse every type of "owner" into a single ambiguous field:

| Role | Meaning | What must not be inferred automatically |
| --- | --- | --- |
| Creator (`createdBy`) | The principal that created the schedule, for traceability. | Having permission to modify the schedule or view results forever. |
| Business owner (`ownerPrincipalId`) | The principal responsible for and permitted to manage the schedule under policy. | Having permission on all data the schedule might reference. |
| Execution authority principal (`executionPrincipalId`) | The principal or delegation that the action relies on when running. | Having the same permissions as the worker's service account. |
| Worker holding the lease | The temporary process assigned to process a single run. | Having business authority merely because it acquired the lease. |

In addition, the source data owner and the result recipients may be different principals. Transferring schedule ownership does not automatically transfer dataset ownership or recipient access permissions.

For example, someone with permission to change the run time of a report is not necessarily allowed to point the report to another tenant's data. Someone with permission to export data is not necessarily allowed to hand off the schedule to an arbitrary account.

OWASP recommends denying by default when explicit authorization is absent and checking permissions on every request. For scheduled actions, this principle must be applied at the appropriate creation, modification, ownership transfer, activation, and execution gates. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 3. Running scenario: a tenant's recurring report

Suppose tenant `T-17` has schedule `SCH-204` that exports a daily revenue report from dataset `SALES-17` to internal destination `DEST-08` managed by the tenant.

Initially:

```text
Schedule: SCH-204
Tenant: T-17
Creator: user-an
Current owner: user-an
Execution model: Check current permissions of the owner
Execution authority principal: user-an
Source data: SALES-17
Destination: DEST-08
Status: ACTIVE
```

Later, An leaves the responsible team and Binh takes over the work. Potential mistakes include:

- The system only changes the recipient email address while still executing with An's old permissions.
- The schedule keeps running even though An has lost read access to the data.
- An still has permission to modify the schedule because An is recorded as the creator.
- Binh is assigned as the owner without having permission to export the data or write to `DEST-08`.
- A worker that fetched the schedule before the ownership transfer still publishes the file using the old configuration.
- The scheduler replays the same reporting period and creates multiple unintended publications.

In the illustrative design, output is generated in a private storage area. **Publishing** is a database change that grants access to the report through an authorization-checking gate. File attachments are not sent directly via email in the example's primary flow.

This choice helps define the effect-creation gate clearly: a temporary file does not mean it has been published to recipients.

## 4. Business invariants to uphold

| Invariant | Condition to guarantee |
| --- | --- |
| Correct tenant | The schedule, owner, execution authority principal, data, and destination belong to permitted tenant relationships. |
| Accountable principal exists | An active schedule must have a valid owner under the chosen model. |
| No borrowing worker privileges | A worker's technical permissions do not substitute for the authorization basis of a business action. |
| No privilege escalation via ownership transfer | The ownership recipient must hold the required permissions; changing `ownerId` does not automatically grant data permissions. |
| Version binding | The run is bound to the exact configuration and ownership version that were verified. |
| Block stale effects | After the defined revocation point, runs carrying stale authority or configuration must not publish new results. |
| Deduplication | A logical run period does not create multiple publications due to retries or multiple schedulers. |
| Traceability | The history of creator, ownership transfers, authorizer, and each run is not rewritten when the owner changes. |

For the publishing step, the condition can be expressed as follows:

```text
mayPublish = scheduleIsActive
          AND sameTenantRelations
          AND runOwnerMatchesCurrentOwner
          AND runOwnershipEpochMatches
          AND runScheduleRevisionMatches
          AND currentExecutionAuthorityIsValid
          AND currentSourceAndDestinationPermissions
          AND currentWorkerLeaseIsValid
          AND occurrenceNotAlreadyPublished
```

Conditions involving state and versions must be checked together with an atomic write mechanism. A check performed when the scheduler scans schedules does not protect an action that takes place many minutes later.

## 5. Choosing the owner and execution authority model

### 5.1. Schedule based on a user's current permissions

In this model, the owner must still hold permissions at the time of the execution and publishing decisions. If the account is disabled or loses permissions, the schedule must not continue creating new effects under the old permissions.

This model fits when a schedule is an extension of personal operations. It also requires a handover process before a responsible person leaves their position.

The running scenario uses this model and keeps `executionPrincipalId` aligned with the current owner. The worker still logs in with its own service account, but the business basis for permitting the report export is the owner's current permissions.

### 5.2. Organizational schedule with bounded delegation

A long-lived operational schedule may belong to a team or organizational unit and execute using a separately provisioned service principal. In that case, distinguish:

- Who is allowed to manage the schedule on behalf of the organization.
- Which actions and which scope the service principal is permitted to perform.
- The expiration and revocation mechanism for the delegation.
- Who receives alerts when the schedule is stopped or no longer has sufficient permissions.

Do not use a system-wide administrative account as the default authority for every schedule. Also do not automatically convert a personal schedule into an organizational model merely because the creator was locked out.

If the owner is a group, that group must be a stable management principal in the permission model. A member leaving the group does not mean deleting the group; each member's management permissions must still be checked against their current status.

### 5.3. A login session is not a long-term ownership mechanism

Do not store the creator's password, session cookie, or long-lived access token in the schedule for the scheduler to reuse. A login session is proof of an authentication context, not an indefinite delegation contract.

If the system uses durable delegation, there must be a record with an explicit scope, purpose, expiration, and revocation conditions. If it uses current permissions, permissions must be queried or verified according to the specified freshness policy.

## 6. Data model and version types

A schedule record may include:

```json
{
  "scheduleId": "SCH-204",
  "tenantId": "T-17",
  "createdBy": "user-an",
  "ownerPrincipalId": "user-binh",
  "executionMode": "OWNER_CURRENT_PERMISSIONS",
  "executionPrincipalId": "user-binh",
  "ownershipEpoch": 8,
  "scheduleRevision": 13,
  "actionType": "EXPORT_DAILY_SALES_REPORT",
  "sourceId": "SALES-17",
  "destinationId": "DEST-08",
  "timeZone": "Asia/Ho_Chi_Minh",
  "localRunTime": "02:00",
  "status": "ACTIVE"
}
```

Three version values typically serve three distinct purposes:

| Field | When does it increment? | What does it protect against? |
| --- | --- | --- |
| `scheduleRevision` | A configuration or control-state change affects run validity. | Prevents tasks from using a superseded or paused configuration. |
| `ownershipEpoch` | The ownership/delegation basis is changed or revoked under policy. | Prevents runs using old ownership authority from continuing to create effects. |
| Run's `leaseGeneration` | A new worker takes over after the lease is reissued. | Prevents a stale worker from writing results after losing technical processing rights. |

These are design conventions, not mandatory field names. Every relevant update path must increment the appropriate version. Merely adding a column without checking it at the effect-creation gate provides no protection.

Useful data constraints include:

- Tenant-scoped foreign keys so schedule `T-17` cannot be linked to an out-of-tenant owner or destination against policy.
- A unique constraint for the logical run period.
- Forbidding clients from arbitrarily writing `createdBy`, `ownershipEpoch`, the execution authority principal, or the tenant.
- Preserving historical identities when an account becomes inactive; avoid cascading deletes that erase schedule and run trails.
- Checking account status and permissions at the policy layer; a foreign key only proves a record exists, not that the principal is still permitted to act.

Do not move a schedule to another tenant via an ordinary `tenantId` update. Cross-tenant data migration requires a dedicated workflow; in this illustrative design, a schedule's tenant is immutable.

## 7. Creating and managing schedules via API

### 7.1. Creating a schedule

```http
POST /api/schedules
Content-Type: application/json

{
  "actionType": "EXPORT_DAILY_SALES_REPORT",
  "sourceId": "SALES-17",
  "destinationId": "DEST-08",
  "timeZone": "Asia/Ho_Chi_Minh",
  "localRunTime": "02:00"
}
```

The server derives identity and tenant from the authenticated context, then verifies:

1. The caller has permission to create this schedule type.
2. They have permission to export the source dataset within the requested scope.
3. They have permission to use the destination, and the destination is allowed to hold that data type.
4. The execution model and owner comply with policy.
5. The frequency, data scope, and resource limits fall within granted permissions.

In the personal model, the server can set the owner to the caller. If creating on someone else's behalf is allowed, that must be an explicit permission and must verify the target principal, rather than trusting an `ownerId` field in the request body.

### 7.2. Authorization by management action

Ownership should be expressed through specific operations:

| Operation | Additional checks required |
| --- | --- |
| View schedule | Permission to read the schedule and the level of configuration detail allowed to be seen. |
| Change timing | Schedule management permission, frequency, and run limits. |
| Change source/destination | Permission on the new source, new destination, and approval conditions if any. |
| Pause/cancel | Schedule control permission and rules for handling in-flight tasks. |
| Transfer ownership | Handover permission, valid recipient, and tenant scope. |
| Run now | Effective execution permission, deduplication, and rate/operation limits. |
| View/download results | Current data permission; not merely schedule view permission. |

A generic update endpoint that accepts all attributes can introduce mass assignment vulnerabilities. Use restricted update schemas or dedicated endpoints for sensitive changes such as ownership transfer.

"Run now" must also pass through the same set of business checks. Do not let it become a shortcut that bypasses an owner losing permissions or a blocked schedule.

## 8. Ownership transfer as a stateful workflow

Simply updating `ownerId` can leave the execution authority principal, destination, or running tasks in an inconsistent state. A handover workflow must determine both the manager and the validity of already-created runs.

### 8.1. Proposing an ownership transfer

Example:

```http
POST /api/schedules/SCH-204/ownership-transfers
Content-Type: application/json

{
  "newOwnerPrincipalId": "user-binh",
  "expectedScheduleRevision": 12,
  "reason": "Handing over report ownership"
}
```

The server checks the caller's handover permission, that the recipient belongs to the same tenant, account status, and eligibility to take over the action scope. The proposal is bound to the current owner, recipient, configuration revision, critical content, and acceptance deadline.

In this design, a valid proposal moves the schedule into `PAUSED_TRANSFER` and increments `scheduleRevision`. Because the publish gate checks the current status and revision, a run currently generating a file cannot be published using the pre-pause configuration.

Do not hold a transaction or database lock while waiting for the recipient to accept.

### 8.2. Accepting and recording the ownership transfer

When Binh accepts, the server executes a short transaction:

1. Lock the schedule and the proposal in a defined order.
2. Verify the acceptor's identity, expiration, and proposal status.
3. Verify the old owner and revision still match the handover payload.
4. Re-verify that the recipient is active and has permissions on the data and destination.
5. Update the owner and execution authority principal according to the chosen model.
6. Increment `ownershipEpoch` and `scheduleRevision`.
7. Write audit logs and notification events through a durable mechanism.

The example keeps the schedule in `PAUSED` after a successful transfer. Binh must review the configuration and then activate the schedule via a separate permission-checked operation. This policy prevents automatic mass catch-up runs immediately upon handover.

If independent approval is required, that check must bind to the exact transfer content. Do not accept `approved=true` from the client in place of approval evidence.

### 8.3. Handling stale runs and the former owner's permissions

Unpublished runs carrying an old epoch will be blocked or marked invalid. Their temporary files must be handled according to a cleanup policy; do not overwrite the owner name in run history to make the run look as if the new owner authorized it.

The former owner can no longer use the owner role to modify the schedule after handover. If they still hold another independent permission, such as tenant administrator, the system still evaluates that permission under policy. Do not equate losing ownership with stripping all unrelated permissions.

Results already published before handover are a historical fact. Continued access to those results relies on current data permissions and retention policies. The system cannot revoke bytes that a user already legitimately downloaded earlier.

## 9. Schedule lifecycle and handling an invalid owner

```mermaid
stateDiagram-v2
    [*] --> PAUSED: Create schedule and await activation
    PAUSED --> ACTIVE: Check permissions and activate
    ACTIVE --> PAUSED: Authorized pause
    ACTIVE --> PAUSED_TRANSFER: Propose ownership transfer
    PAUSED_TRANSFER --> PAUSED: Accept or conclude handover
    ACTIVE --> PAUSED_AUTHORITY: Owner or permissions no longer valid
    PAUSED_AUTHORITY --> PAUSED: Restore permissions or hand over
    PAUSED --> ARCHIVED: Retire schedule
    PAUSED_AUTHORITY --> ARCHIVED: Retire schedule
    ARCHIVED --> [*]
```

This diagram shows the example's primary state transitions. Any additional administrative paths must also preserve the same invariants.

Scenarios requiring clear policies:

| Event | Handling under the current-permissions model |
| --- | --- |
| Owner is disabled | Block new effects, mark pending handling, and notify the responsible role. |
| Owner loses data permissions | Block runs/publications requiring those permissions; do not substitute the worker's broad permissions. |
| Destination is revoked or scope changes | Re-evaluate and stop publishing when policy is no longer satisfied. |
| Owner leaves the tenant | Do not automatically move the schedule's tenant; require handover or schedule retirement. |
| Owner group no longer exists | Transition to a state awaiting handling by authorized administration. |
| Data source changes ownership | Re-evaluate access relationships; do not inspect only the schedule owner. |
| Authorization service fails | Do not treat an error as allowed; defer or fall back according to the defined policy. |

A periodic sweep job can detect orphaned schedules, but it does not replace the execution-time authorization gate. In the interval between two sweeps, the schedule must still be prevented from creating unauthorized effects.

An administrative workflow to take over an orphaned schedule requires dedicated permissions, a reason, and an audit trail. Do not use a default rule like "if owner does not exist, transfer to an admin account," as it can silently expand allowed scope.

## 10. From schedule to run period: keeping business identity stable

A schedule is a recurring definition; an **occurrence** is a specific logical run period. Retries and worker handoffs must not automatically create a new business period.

Example for the November 22 daily revenue report:

```text
scheduleId = SCH-204
occurrenceKey = DAILY_SALES:2026-11-22
runId = RUN-901
ownerPrincipalId at run creation = user-an
ownershipEpoch at run creation = 7
scheduleRevision at run creation = 12
```

The reporting period is determined by the schedule rule and business date. Do not generate the key using `now()` on every retry, because each attempt would look like a new period.

An illustrative unique constraint:

```sql
ALTER TABLE schedule_occurrence
ADD CONSTRAINT uq_schedule_occurrence
UNIQUE (tenant_id, schedule_id, occurrence_key);
```

Do not add `ownershipEpoch` or the attempt number to this key just to allow re-creation after handover. The same business period must still be recognized as the same period, even if the owner or worker has changed.

If the business prohibits duplicate effects even across different schedules, add a key at the appropriate business action level. Uniqueness by `scheduleId` only protects within that schedule's scope.

Time policies to define:

- Time zone and business date boundaries.
- How to handle repeated or non-existent local times due to daylight saving time transitions.
- Catching up, skipping, or coalescing missed periods during downtime.
- How to handle pending periods when the time zone or frequency is modified.
- Whether re-running a blocked period after ownership transfer is permitted or requires a separate authorized business operation.

Upon handover, the illustrative design does not automatically resurrect old runs. Any catch-up must apply current permissions, current configuration, and that period's deduplication rules. If an intentional supplementary export is needed, distinguish it with an explicit business action and historical link rather than randomizing the key to bypass deduplication barriers.

## 11. Leases and distributed locks do not replace ownership

A lease helps workers coordinate who is currently processing a run. It does not prove that the user or organization behind the run still has permission to perform the action.

A typical scenario:

```text
1. Worker A acquires lease generation 5 and begins generating the file.
2. A pauses long enough for the lease to expire.
3. Worker B takes over with lease generation 6.
4. A resumes and attempts to publish the file.
```

The effect-writing point must reject A because of the stale lease generation. Relying solely on a lock TTL on A's side is insufficient: a stalled process cannot prevent itself from continuing after waking up.

Similarly, if the owner changed from epoch 7 to 8, a worker holding a valid lease that carries epoch 7 must still be prevented from publishing results under the old authority.

Maintain two independent checks:

```text
current leaseGeneration -> is the worker still the assigned processor?
current ownershipEpoch  -> is the run's ownership/delegation basis still valid?
```

If using a fencing token in another system, the effect-receiving system must actually verify the token per the defined protocol and bind it to an atomic data write. A token only written to logs or checked in worker memory does not stop stale effects. Fencing also does not automatically prevent all duplicate effects; business identity and idempotency are still required.

For a local database, row locks and transactions can be combined to verify the schedule, run, and publication write. PostgreSQL documents row locking with `SELECT ... FOR UPDATE` under explicit locking; competing flows must follow consistent locking rules. [PostgreSQL Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).

Do not hold a database lock throughout a long report-generation process. Split it into a short decision step, temporary processing, and a short verification/publish step.

## 12. The publish gate: Java pseudocode

The report flow in the example has three stages:

1. **Run creation:** verify the schedule, permissions, and run period; save a snapshot of configuration, owner, and epoch inside a transaction.
2. **Temporary artifact generation:** the worker reads data within the permitted scope and creates a private file bound to the run and input version.
3. **Publishing:** re-verify permissions, status, epoch, revision, and lease before recording access permissions for the result.

If policy requires stopping data reads immediately upon revocation, the read layer must also verify current permissions or valid credentials to the required strictness. Blocking only publication does not prove that a task stopped reading immediately across all systems.

The code below is Java pseudocode, not a standalone program. It assumes the schedule, run, publication metadata, and authorization policy needed for the decision are coordinated within the same transactional mechanism. The temporary file has already been verified and is not directly accessible externally.

```java
PublicationReceipt publishReport(PublishCommand command) {
    return transactions.required(() -> {
        // All flows modifying the same data follow a consistent lock order.
        Schedule schedule = schedules.lockById(command.scheduleId());
        ReportRun run = runs.lockById(command.runId());

        workerPolicy.requireAllowed(schedule.tenantId(), schedule.actionType());
        relations.requireRunBelongsToSchedule(run, schedule);

        // Return the existing internal receipt without creating another publication.
        if (run.isPublished()) {
            return publications.existingReceipt(run.publicationId());
        }

        schedule.requireState(ScheduleState.ACTIVE);
        run.requirePendingPublication();
        run.requireOwner(schedule.ownerPrincipalId());
        run.requireOwnershipEpoch(schedule.ownershipEpoch());
        run.requireScheduleRevision(schedule.revision());

        Principal authority = authorityResolver.requireCurrentOwner(schedule);
        authorization.requireActivePrincipal(authority, schedule.tenantId());
        authorization.requireExportPermission(authority, run.sourceScope());
        authorization.requireDestinationPermission(
            authority, run.destinationId());
        relations.requireAllowedTenantAndDestination(schedule, run);

        StagedArtifact artifact = stagedArtifacts.requireVerifiedForRun(
            command.artifactId(), run.id(), run.inputDigest());

        Instant decisionTime = clock.instant();
        run.requireCurrentLease(command.leaseGeneration(), decisionTime);
        run.requirePublicationWindowAt(decisionTime);

        // Unique per business run period, not per attempt count.
        Publication publication = publications.insertUniqueForOccurrence(
            run, artifact, authority.id(), decisionTime);

        runs.markPublished(run, publication.id(), decisionTime);
        audit.appendReportPublished(schedule, run, publication);
        outbox.appendPublicationAvailable(publication);

        return PublicationReceipt.created(publication.id());
    });
}
```

Invariants to maintain when implementing:

- The run's source data, destination, and configuration must come from the verified snapshot, not from substitute parameters in the publish request.
- Locking the schedule serializes the publish gate with ownership transfer or pause if those flows use the same mechanism. Other write paths must not bypass this rule.
- The publication record, run state, audit, and outbox commit or roll back together; return success only after commit.
- The internal receipt of a published run is not a license to download the file. The result-reading endpoint still checks the caller's current permissions.
- Unique constraint conflicts must be handled by reconciling the period and content after proper rollback, rather than generating a new key to retry.
- Do not call external services or hold a transaction waiting for human input inside the publish gate.

If permissions reside in another service, a remote permission read is not automatically atomic with the local commit. Decision timing, credential freshness, and revocation mechanisms must be designed accordingly. Immediate revocation cannot be guaranteed merely by adding a permission-check call before a write statement.

## 13. Effective boundaries of pausing and handover

The contract must answer: "After a pause or ownership transfer API succeeds, what effects can still occur?"

For the local publish gate in the example, one can define:

> The pause/transfer transaction and the publish transaction use the same schedule lock. If the permission or state change commits first, a publication using stale permissions or configuration is rejected. If the publication commits first, it is a result that already existed before the change.

This is an explainable and testable ordering. It does not delete previously published results and does not revoke data already downloaded.

A cancel request that only sets a flag not checked at the effect-writing gate will not guarantee this. Similarly, an "owner changed" event may arrive late; the worker must still check the authoritative source according to the revocation contract.

If instead of internal publishing, the action sends email attachments, transfers money, or calls an external system, the boundary differs. A command already accepted by an external party may not be cancellable. Operation tracking, idempotency, and corresponding cancellation/reconciliation/remediation mechanisms are needed; do not promise that changing the owner will undo effects already dispatched.

Report read access also needs its own gate. For sensitive data, issuing public URLs or long-lived signed URLs can render application-level revocation ineffective over that download path. The example design uses private storage and access through current permission checks; if a different access path is used, its revocation limits must be stated explicitly.

## 14. Testing logic attack scenarios

Testing must cover management APIs, the scheduler, workers, and the publishing point. Hiding the ownership transfer button in the UI does not prove the backend enforces permissions properly.

| Scenario | How to reproduce in the test environment | Expected verification outcome |
| --- | --- | --- |
| Schedule hijacking via identifier | Send a request to edit someone else's schedule in the same tenant without permission. | Rejected; knowing `scheduleId` does not grant management permissions. |
| Cross-tenant bypass | Use schedule `T-17` with an owner, data, or destination from another tenant. | Policy-violating relationships are blocked at the API and execution gate. |
| Mass assignment | Add `ownerPrincipalId`, `executionPrincipalId`, or `ownershipEpoch` to the schedule-time update API. | Privileged fields cannot be updated through an unauthorized path. |
| Former creator after handover | Have the original creator edit the schedule after handover based solely on `createdBy`. | No implicit permissions are granted from creation history. |
| Under-privileged recipient | Transfer the schedule to an account lacking source export or destination permissions. | Handover/activation does not complete under policy. |
| Forged handover acceptance | Have the proposer submit acceptance on behalf of the recipient. | Backend verifies the principal and required evidence. |
| Concurrent handover | Two competing proposals or two acceptances on the same revision. | Only one valid change succeeds; owner is not silently overwritten. |
| Locked owner | Disable the owner after the scheduler emits a notification but before the effect gate. | Worker does not substitute its own permissions to continue. |
| Revoked data permissions | Keep the schedule active but revoke source/destination permissions. | Current gate rejects the effect; schedule gets appropriate status and alert. |
| Stale run after transfer | Hold a worker at file generation, transfer ownership, then let the worker resume. | Old epoch/revision cannot publish new results. |
| Pause while running | Commit pause before the publish transaction. | Publishing is blocked per the declared effective boundary. |
| Publish before pause | Let the publish transaction commit first. | Result is recorded in the correct order; does not falsely claim it was never published. |
| Stale worker after lease expiry | Reissue a new lease generation and let the old worker write. | Stale generation cannot create effects. |
| Two schedulers due simultaneously | Both create an occurrence for one business period. | Unique constraint preserves one occurrence per contract. |
| Lost response after commit | Stop the worker after commit but before receiving/sending acknowledgment. | Retry returns the existing publication; does not create additional effects. |
| Change owner to bypass deduplication | Replay an old period under the new epoch. | Does not create a new period merely because the owner changed. |
| Run now to bypass blocked state | Call the run-now endpoint when the owner lost permissions or schedule awaits handover. | Authorization gates and business state still apply. |
| Authority source failure | Induce a timeout on permission checks. | Does not default to allow; handles per the defined failure policy. |
| Download result after losing permission | Use a known receipt or file identifier after permissions are revoked. | Download gate checks current permissions; not just who created the run. |
| Catch-up after handover | Accumulate multiple missed periods and reactivate. | Catch-up policy, limits, and current permissions apply; no uncontrolled burst. |

For race conditions, use barriers or synchronization points to produce repeatable read/write orderings. Two sequential operations cannot verify concurrent publishing and ownership transfer.

Beyond return codes, verify the current owner, epoch, revision, run state, occurrence count, publication count, and outbox. If temporary files remain after a run is blocked, verify they cannot be accessed outside the authorization gate.

## 15. Auditing and practical exercise

### 15.1. Tracing accountability over time

History should link:

- Tenant, schedule, business period, and run.
- Original creator, previous/new owner, and the principal performing the handover.
- Execution model and the identity serving as the basis for permitting the action.
- Configuration revision, ownership epoch, and lease generation used.
- Reason for ownership transfer, pause, activation, or handling an orphaned schedule.
- Permission check outcome and the time of the effect decision.
- Publication record or external operation, retries, and reconciliation results if any.

Do not overwrite old run history with the new owner's name. Knowing who is currently responsible and who authorized a past effect are two distinct traceability needs.

Monitor signals such as active schedules with invalid owners, schedules blocked due to permissions, runs carrying stale epochs, writes rejected due to stale leases, and abnormal catch-up counts. Do not write access tokens or full report contents into diagnostic logs.

### 15.2. Exercise

Schedule `SCH-204` currently belongs to An at epoch 7. Worker A has generated a temporary file for the November 22 period with revision 12. Meanwhile, an administrator proposes transferring the schedule to Binh; the schedule moves to `PAUSED_TRANSFER`, Binh accepts, and the epoch increments to 8. Worker A receives a retry message and attempts to publish the file.

Determine:

1. If Worker A still holds a valid lease, can it publish?
2. Is it acceptable to simply change `ownerId` in the run from An to Binh to continue?
3. If an occurrence is recreated with epoch 8 in the idempotency key, what is the risk?
4. What must be done before Binh reactivates the schedule?

Resolution guidance:

- A lease only proves technical processing authority. The epoch 7 / revision 12 run does not satisfy current permissions and state, so it must not publish a new result.
- Do not rewrite the historical identity of the run. To proceed, follow the policy for handling old periods, use the current authorization basis, and maintain linked audit trails.
- Putting the epoch in the unique key can allow the same business period to create multiple effects. The period key must remain stable across retries and handovers.
- Verify Binh's current permissions, source, destination, configuration, and catch-up policy; then activate via an authorized operation. Do not automatically re-run all old periods merely because there is a new owner.

Scheduled action ownership must go hand in hand with a clear, revocable execution authority basis. When authorization checks are bound to schedule revisions, ownership epochs, and atomic effect-creation gates, the scheduler can continue operating across handovers, retries, and personnel changes while upholding business rules.
