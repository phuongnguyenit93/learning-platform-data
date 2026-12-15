# Scheduled Rotation

Scheduled rotation is the proactive changing by PAM of the password for a managed account according to a defined time-based policy. The goal is to limit how long a password can continue to be used, reduce reliance on manual changes, and produce evidence of the credential lifecycle.

In a Privileged Access Management system, an account may belong to a server, database, network device, or sensitive service. A proper rotation must maintain consistency between the password on the target system, the value in the vault, and the credential consumers. Reaching the scheduled job run time does not mean the change has succeeded.

This lesson focuses on passwords of privileged accounts managed by PAM. Policies for regular user accounts must be evaluated in their own context; do not generalize that every password must rotate on the same cadence. For tokens, certificates, or workload identities, renewal and expiration mechanisms may differ from password changes.

## 1. Objectives and Scope of Periodic Rotation

After this lesson, learners can:

- Distinguish between run schedule, due time, password age, and maintenance window.
- Design rotation cadences based on risk, target system capabilities, and application dependencies.
- Describe the rotation flow from precondition checks through target, vault, and consumer confirmation.
- Handle concurrent runs, missed schedules, network failures, and ambiguous outcomes without causing credential drift.
- Build metrics and evidence to verify whether rotations actually complete on time.

Periodic rotation helps manage the lifecycle, but it does not replace least privilege, JIT/JEA, session monitoring, and access revocation. A new password remains dangerous if the account has overly broad permissions or is shared across unrelated workloads.

If a password is suspected to be compromised, do not wait for the next scheduled run. Trigger the appropriate incident response process, while also evaluating tokens, sessions, or permissions created using that credential. Changing a password does not automatically close every already-authenticated session.

## 2. Time Milestones That Must Not Be Equated

| Concept | Meaning |
| --- | --- |
| Schedule | Rule defining when a task is evaluated or triggered |
| Due time | Timestamp by which a credential must be rotated under policy |
| Maintenance window | Time range permitted for changes that may impact services |
| Last attempt | Most recent time the system attempted execution |
| Last verified success | Most recent time sufficient confirmation of success was obtained per defined criteria |
| Password age | Duration the current password has been effective, based on trustworthy data |
| Overdue | Past the policy completion deadline without an acceptable result |

A failed attempt must not make a password appear newer. Updating `last_attempt` and using it in place of `last_success` can hide many days without a successful rotation.

If the target has changed but consumers have not yet updated, track credential age at the target and end-to-end workflow completion separately. Do not force both into a single shared success field.

If it is unknown when the current password became effective, the state should be unverified along with a remediation plan. The object creation date in the vault does not by itself prove the password age on the target.

## 3. Choosing an Appropriate Schedule Type

### 3.1. Fixed-Time Schedules

For example, a group of accounts is processed during an agreed maintenance window on a specific day of the week. The advantage is easier coordination of staffing and dependencies; the limitation is that failures must be tracked separately so they do not silently wait until the next cycle.

Rules must specify the time zone, how non-existent dates in monthly calendars are handled, and behavior when the window falls during a period when the system disallows changes. Do not assume every scheduler interprets cron or monthly calendars identically.

### 3.2. Schedules Based on Last Verified Success

Illustrative example: due after a defined interval measured from the last successful rotation. This ties cadence to credential age, but requires rules for maintenance windows and acceptable delay tolerances.

A conceptual formula might be:

```text
due_at = verified_password_effective_at + policy_interval
eligible_window = approved_window_that_can_meet(due_at, policy_rules)
```

This is not a complete formula for all implementations. You must define whether `due_at` is the earliest time a change is permitted or the deadline by which it must complete. If it is a hard deadline, waiting until the first window after the due time can violate policy.

### 3.3. Combining Age Limits and Maintenance Windows

A design can run a frequent evaluator, identify accounts approaching their due time, and schedule them into an appropriate window before the hard deadline. When no window can meet the deadline, raise an alert or time-bounded exception rather than deferring indefinitely.

Values such as cadence, warning thresholds, and windows should be chosen by the organization based on risk and operational capacity. This lesson does not prescribe a single number of days for all accounts.

### 3.4. Time Zones and Clock Changes

Store absolute timestamps unambiguously and retain the policy's time zone metadata when explaining schedules. Time zones with seasonal clock changes can produce skipped or repeated hours; scheduler behavior must be explicitly defined.

Use an appropriate trustworthy time source and detect large clock skew. Do not let a clock change cause the same account to be processed twice or skip overdue checks.

## 4. Designing Policies by Account Type

| Account Group | Characteristics to Consider | Design Direction |
| --- | --- | --- |
| Interactive administrative accounts | Active checkouts or open sessions | Coordinate with active usage and post-disclosure policy |
| Service accounts | Dependent applications, jobs, or connection pools | Inventory consumers and update mechanisms before enabling schedule |
| PAM integration accounts | Used to manage other accounts | Avoid losing management paths or creating circular dependencies |
| Emergency accounts | Must remain usable when part of infrastructure fails | Rotate and verify per runbook, maintaining proper recovery paths |
| Shared accounts across multiple nodes | May be synchronized or used by multiple components | Define the unit of rotation and confirmation order across parties |

Choose cadences based on impact if the credential is exposed, privilege level, disclosure frequency, detection capability, technical limits, and disruption cost. Accounts without an owner or with unknown dependencies are not yet ready for a broad automated change schedule.

Do not let multiple PAM objects independently manage the same physical password without coordination. For example, a domain account referenced by multiple targets may still represent a single credential to rotate; changing it independently per machine can cause conflicts.

## 5. Readiness Preconditions Before Enabling a Schedule

### 5.1. Account Profile and Dependencies

Identify the target, principal ID, owner, environment, privilege level, and credential storage location. List all known consumers along with how they reload, restart, or re-fetch values.

For infrequent tasks, know the next scheduled run time or have an active verification method. An application functioning normally right after rotation does not prove a weekly batch job has received the new password.

### 5.2. Change Capability at the Target

Verify the connector supports the exact platform and operation required. Distinguish changing a password using the current credential from resetting it with another administrative identity; permissions and evidence for the two paths may differ.

Identify constraints such as length, allowed character set, password history, minimum age, maximum lifetime, and account lockout thresholds. The new candidate must be generated using a suitable cryptographic random mechanism and be compatible with all involved parties.

Do not weaken password strength or reuse a predictable password pattern to make automation convenient. At the same time, do not assume a string valid on the target will be handled properly by every consumer if they have escaping bugs or configuration limits.

### 5.3. Connectivity and Trust

Test from the exact assigned connector, not just from an administrator's workstation. Verify endpoints, host identity, and integration account permissions.

Connection errors should not be interpreted as an incorrect password and retried repeatedly. Classify network, authentication, authorization, policy, and system state errors separately.

### 5.4. Recovery Plan

Before enabling a schedule, define how to reconcile if the vault and target diverge, who handles it, what permissions are required, and when to halt issuance. Do not keep the sole recovery credential on a path that depends on the very account being rotated.

If the platform allows only one active password and consumers cannot update seamlessly, a maintenance window may be required. Do not promise zero disruption when the architecture does not provide the conditions for it.

## 6. Reference Rotation Flow

```mermaid
flowchart TD
    S[Scheduler identifies account due] --> E[Check preconditions and window]
    E -->|Preconditions not met| H[Record reason and track deadline]
    E -->|Preconditions met| L[Coordinate single task for account]
    L --> P[Prepare protected candidate]
    P --> T[Change password at target]
    T --> V[Verify state at target]
    V --> U[Update current version in vault]
    U --> C[Update and confirm consumers]
    C --> D[Check completion criteria and audit]
    T -->|Uncertain outcome| R[Controlled reconciliation]
    V -->|Cannot verify| R
    C -->|Consumer errors remain| PART[Track partial completion state]
```

This is a reference logical sequence. The order of some steps depends on target, vault, and consumer capabilities. The invariants to preserve are: never lose the candidate after the target has changed, never mistakenly issue an unverified version, and never report completion while required dependencies remain in error.

### 6.1. Preparing Durable State

Create an operation ID, bind the account, target, known current version, and applicable policy. The new candidate must be protected and have a proper recovery path before performing external changes.

Do not hold the candidate only in memory, change the target, and hope writing to the vault succeeds afterward. If the process stops after the target changes, the system may lose the value needed for access.

Conversely, storing a candidate does not mean marking it as the active password. Distinguish a staged version from a version verified at the target.

### 6.2. Changing and Verifying

Execute using a connector with appropriate permissions, track the outcome, and verify using a platform-supported method. Limit authentication attempts and choose verification operations with minimal impact.

If there is replication delay across nodes or endpoints, define the scope requiring verification and the allowed wait time. Do not rely on one convenient endpoint while ignoring where consumers actually authenticate.

### 6.3. Updating Consumers and Closing the Task

Once the new version is eligible for use, update consumers according to plan. This may involve refreshing secret references, reloading configuration, establishing new connections, or performing a controlled restart.

Confirm consumers are using the new credential to the degree of observability the architecture provides. An existing connection remaining active does not prove a new connection can authenticate.

Mark the entire workflow complete only when defined criteria are met for the target, vault, and required consumers. Technical successes at individual steps should still be recorded separately for accurate failure handling.

## 7. Load Distribution and Concurrency Control

### 7.1. Do Not Pile All Accounts Into the Same Minute

If thousands of accounts become due simultaneously, connectors, the vault, authentication systems, and applications can suffer load spikes. Group by environment, target type, and processing capacity; set appropriate concurrency limits.

Jitter can spread start times across an allowed interval. This interval must stay within the window and must not push expected completion past the hard deadline. Do not add unbounded random delays and still report that the schedule meets policy.

Avoid rotating all recovery accounts or accounts sharing a critical dependency at the same time. Consider blast radius rather than only limiting total job count.

### 7.2. Single Orchestration Flow for the Same Credential

Scheduler runs, manual triggers, and incident rotations should go through a shared coordination mechanism or equivalent constraint. A manual job should not silently race with a scheduled job.

Object-level locks, version checks, and task states can be used. If using time-bounded leases, handle the case where an old worker continues running after its lease expires.

Fencing is effective only if the executing component or target system can actually validate the authority of the latest task. Do not assume a lock column in a database prevents all stale operations on an external target.

Rotation identifiers should identify the same change intent. Resubmissions of the same task should reference the existing operation rather than turning into multiple new password changes.

### 7.3. When a Window Is Missed

If the scheduler or connector goes down, rules are needed for recovery: skip, bounded catch-up, reschedule into a new window, or raise an exception. The choice depends on policy and urgency.

Do not replay all missed schedule ticks as consecutive password changes. Usually you should evaluate the current credential state and whether rotation intent is still needed, rather than mechanically re-running every missed timestamp.

If overdue, rescheduling must be recorded as late or an exception with an owner, reason, and remediation time. Do not edit the schedule to erase evidence of policy violation.

## 8. Retries, Timeouts, and Ambiguous States

### 8.1. Classifying Failure Points

| Failure Point | Knowable State | Handling Approach |
| --- | --- | --- |
| Before sending change to target | No evidence target changed | Fix preconditions, bounded retry, or controlled reschedule |
| Target explicitly rejects | Rejection result for specific operation | Identify invalid policy, permissions, or conditions; do not retry infinitely |
| Lost response after sending change | Unknown whether target changed | Preserve candidate and operation, reconcile before new change |
| Target verified, vault version not switched | New password may already be active at target | Complete sync per known state, avoid issuing old version |
| Vault switched, consumer still failing | Partial completion | Update or recover consumer, do not treat as target unchanged |
| Lost permissions or account locked | Cannot safely continue checks | Stop retry loop, alert, and handle per runbook |

A timeout does not prove the target did not change. If transitioning from password A to B and the response is lost, immediately generating C to retry can complicate reconciliation and cause further errors.

Candidate B and task state must be protected well enough to determine the outcome. Confirmation methods may include supported checks, target logs, or reconciliation via an appropriate administrative account.

### 8.2. Bounded Retries

Retries must have attempt limits, backoff intervals, deadlines, and stop criteria. Distinguish transient errors from configuration or permission errors that cannot self-heal.

Backoff and jitter reduce load spikes but do not replace state checking. In particular, retrying a password change operation may not be idempotent: password history or minimum age may prevent repeating the exact same operation as the first time.

If state cannot be determined within limits, transition to `reconciliation_required` or an equivalent state with an owner and alert. Do not mark it successful just to clear the error queue.

### 8.3. Partial Completion

For example, target and vault are using B, but an application still caches A. State must show which steps succeeded and which consumers are still pending.

Do not automatically revert the target to A just because a consumer has not reloaded. A may be rejected by password history, suspected compromised, or already abandoned by other consumers. Usually you need to drive remaining parties forward to a consistent state, within platform capabilities.

If rollback is truly required, it is a conditional and verified change operation, not merely resetting a version pointer in the vault.

## 9. State Tracking and Illustrative Policy

A tracking model might use the following states:

| Illustrative State | Meaning |
| --- | --- |
| `scheduled` | Intent exists to execute per schedule or due time |
| `deferred` | Not yet run due to a documented condition |
| `prechecked` | Preconditions checked at the corresponding time |
| `candidate_prepared` | Candidate protected, not yet considered active |
| `target_change_attempted` | Target modification attempted, awaiting observed result |
| `target_verified` | Sufficient evidence that the new credential works at the target |
| `consumers_pending` | Dependencies not yet confirmed updated |
| `succeeded` | Meets policy completion criteria |
| `failed` | Deterministic failure, including scope and failed step |
| `reconciliation_required` | Insufficient information to conclude final state |

State names matter less than their semantics and transition conditions. A `failed` task may still have modified the target; step and outcome fields must preserve that fact.

The educational configuration below is not a product schema:

```yaml
rotation_policy:
  policy_id: managed-production-passwords
  scope_ref: approved-production-account-group
  owner_group: pam-platform-operations
  schedule:
    mode: due_time_with_maintenance_window
    timezone: Asia/Ho_Chi_Minh
    interval_profile_ref: approved-password-age-profile
    window_profile_ref: production-maintenance-windows
    missed_window_action: alert_and_reschedule_with_owner
  execution:
    serialization_scope: managed_credential
    concurrency_profile_ref: connector-capacity-profile
    retry_profile_ref: bounded-rotation-retries
    require_target_verification: true
    consumer_plan_ref: approved-dependent-services
  completion:
    criteria_profile_ref: target-vault-consumer-consistency
    overdue_action_ref: privileged-credential-escalation
  evidence:
    audit_profile_ref: privileged-password-lifecycle
```

References must map to concrete details in the implementation design: intervals, load limits, verification criteria, and accountable owners. Do not treat declaring `require_target_verification: true` as proof that the connector actually performs the check.

## 10. Schedules and Out-of-Band Events

Scheduled rotation can coexist with post-checkout, post-session, or incident-driven rotation. Rules are needed to avoid redundant changes while ensuring security requirements remain met.

If an event-driven rotation just succeeded, the scheduler should re-evaluate the due time under policy. With fixed schedules, a next check milestone may still apply; with password-age schedules, the due timestamp may shift.

Do not automatically treat a change made outside PAM as a PAM success without verification and synchronization. An administrator changing a password directly can put the vault out of sync even if the new password satisfies age rules.

For active checkouts or sessions, define when deferral is allowed, when rotation must still proceed, and the user impact. Deferral exceptions must be time-bounded and must not become a way to keep a password indefinitely.

During a suspected compromise, prioritization decisions must also consider service impact scope. Emergency changes need coordination but must not be mechanically blocked simply because the regular scheduled time has not arrived.

## 11. Audit and Operational Metrics

### 11.1. Evidence Chain

Each rotation must link policy, account, target, operation, and per-step outcomes. Useful fields include:

- Account ID, target ID, environment, and owner.
- Policy ID, version, and corresponding due milestone or schedule run.
- Timestamps for queuing, start, change attempt, verification, and completion.
- Identity of scheduler, worker, or initiator.
- References to old version and candidate or new version as appropriate.
- Target outcome, vault update outcome, pending consumers, and sanitized error codes.
- Deferral reason, exception, accountable owner, and remediation deadline.

Do not log old or new passwords, requests containing secrets, decryption keys, or raw connector response dumps into audit logs. Version references suffice for correlation without exposing values.

If using an event queue, monitor disconnects, duplicate events, and gaps. A scheduler audit entry proving dispatch does not replace target evidence.

### 11.2. Measuring What Matters

| Metric | Interpretation |
| --- | --- |
| Due and overdue accounts | Ability to meet policy across actual account scope |
| Verified password age | Credential age limit, without substituting last attempt |
| End-to-end completion rate | Includes mandatory consumer criteria, not just change command success |
| Queue delay and processing duration | Helps detect insufficient windows or connector capacity |
| Errors by target group and connector | Identifies integration or permission issues |
| Tasks requiring reconciliation | Scope of unresolved ambiguous states |
| Unmigrated consumers | Risk of disruption or continued use of old credentials |
| Lockout count or authentication error spikes | Sign of problematic retries, configuration, or dependency updates |

A high success rate can mask a group of critical accounts that are consistently skipped. Reports should show denominators, excluded accounts, exceptions, and criticality levels.

Alert on the absence of new runs or new outcomes, not only errors actively emitted by workers. A stopped scheduler may emit no errors at all.

## 12. Scenario: Rotating the Orders Application Account

A database account has four consumers: two application groups, one long-running worker, and one periodic job. Policy requires completion within an owner-approved window, with this run's deadline at 02:30.

### Step 1: Before the Window

The team confirms all consumers, reload methods, and concurrency limits. The connector has a valid management path; the vault holds current version A; no other task is changing the same credential.

A candidate B is prepared within an appropriate protection boundary and bound to a specific operation. B is not yet considered the active credential.

### Step 2: Target Changes but Response Is Lost

At 02:01, the connector sends the change request to B and times out. The worker preserves an unknown state, does not immediately generate C to retry, and does not report completion.

Using a supported verification method, the team determines B is effective at the target. The vault switches the current version based on the known outcome and proceeds with the consumer plan.

### Step 3: One Consumer Still Holds A

The two application groups pick up the new configuration and the periodic job is verified per plan, but the long-running worker still caches A. The job remains in partial completion; the target change timestamp is recorded, but the workflow is not closed.

The team reloads the worker per runbook and tests a new connection. They do not merely observe the task continuing to run on an old connection.

### Step 4: Completion with Evidence

At 02:09, the target, vault, and four consumers meet criteria. The operation is closed with distinct timestamps, without using the retry timestamp as the password effective time.

If the consumer were not remediated before 02:30, reporting must reflect the incomplete portion and the deadline breach as defined by policy. Do not alter criteria mid-flight to achieve a clean number.

## 13. Acceptance Testing Before Broad Rollout

The following cases are for design and testing in an approved environment; do not induce failures on production accounts.

| Case | Pass Condition |
| --- | --- |
| Scheduled run within window | Correct account, target, policy, and load limits |
| Due but precondition fails | Reason, alert, and deadline handling present; not silently skipped |
| Scheduler stops and recovers | Does not lose overdue state or run consecutive changes for every missed tick |
| Two workers pick up the same account | Does not create two uncontrolled competing changes |
| Manual run overlaps schedule | Coordinated with the existing operation |
| Target rejects new password | Does not erroneously promote candidate to current |
| Timeout after sending change | Preserves unknown state and reconciles before new change |
| Target changed but vault write fails | Recovery path exists for candidate to complete sync |
| Consumer fails to reload | Clear partial completion state, does not report full success |
| Old password has transition grace period | Revocation criteria understood properly, not inferred from new password working |
| Connector loses permissions or account locks | Bounded retries, avoids cascading impact |
| Policy or time zone change | New schedule calculated accurately without unintended duplicate runs |
| Logs and tracing on error branches | No leakage of passwords, candidates, or protection material |
| Vault restored from old backup | Target reconciled before re-enabling automated schedule |

Verifying the new password works does not always prove the old password is invalid everywhere. If the platform has a transition period or replication lag, test using supported methods and limit attempts to avoid lockouts.

Completing testing requires owner sign-off, documented known limits, and failure-handling runbooks. Then expand in appropriate groups, observing impact before broad rollout.

## 14. Common Mistakes and Practice Exercise

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Using `last_attempt` to calculate password age | Strings of failures still appear compliant | Separate attempts from target results and verified completion |
| Enabling schedule before consumers are known | Applications lose connectivity after change | Inventory and test update procedures beforehand |
| Trying a new password on every retry | Increases drift and complicates investigation | Preserve operation, candidate, and reconcile failure point |
| Scheduling all accounts at the same timestamp | Overloads connectors or authentication services | Group, limit concurrency, and spread across window |
| Moving schedule to erase overdue status | Loses evidence of policy adherence | Keep history and manage exceptions accountably |
| Treating running old sessions as zero impact | Misses failures of new connections | Test authentication path and new consumers |
| Rolling back only via vault pointer | Vault and target may diverge | Change and verify actual state across parties |
| Treating rotation as revoking all access | Misses surviving sessions, tokens, and grants | Manage access lifecycle with appropriate target mechanisms |

Design a rotation policy for an interactive administrative account and a service account with three consumers:

1. Choose the schedule type, time zone, meaning of due time, and missed-window handling.
2. Define which data determines password age and when it must be treated as unknown.
3. List readiness preconditions, connector permissions, password constraints, and recovery plan.
4. Diagram the flow across candidate, target, vault, and each consumer; mark where partial changes can occur.
5. Describe coordination when scheduler, operator, and incident process request rotation concurrently.
6. Write handling for timeout after the target may have changed the password.
7. Choose completion evidence and overdue metrics without logging secret values.
8. Design boundary tests for retries, consumer caches, and backup restoration.

A design meets requirements when it can explain which password is effective, who still depends on the old version, and what evidence confirms the rotation completed. The schedule is the starting point of the workflow; the required outcome is that the credential changes on time and all parties return to a consistent state.
