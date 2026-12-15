# Just-in-Time Provisioning Right Before a Task

## 1. What does just-in-time provisioning right before a task mean?

In PAM — Privileged Access Management, **provisioning access right before a task** means setting up or activating privileges when the subject is ready to perform a legitimate job, rather than maintaining those privileges continuously in advance.

This is one way to implement **JIT — just-in-time access**. A user's account may exist long-term, but administrative roles, sensitive credentials, or the ability to open a session are only provided within the required window.

For example, an engineer normally only has permission to monitor application status. When it is necessary to restart a production service as part of incident response, the system evaluates conditions, grants the capability to perform the action on that specific service, confirms the access is effective, and only then allows the task to start. The privilege is revoked upon completion or expiration.

The goal is to reduce **standing privilege** and narrow the window in which access can be abused. However, a short duration is not enough: access must also be restricted by resource, action, data, and the ability to grant further privileges.

### Distinguishing JIT and JEA

- **JIT** answers: when may the subject use a privilege, for how long, and under what conditions?
- **JEA — just-enough administration** answers: exactly what actions may the subject perform and on what scope?

If a system-wide administrative role is granted for five minutes for a task that only needs to view status, the duration is short, but the scope of privilege is still too broad. Provisioning at the right time should go together with provisioning at the right level.

## 2. Approval, provisioning, and effective access are different things

An approved request does not mean access has been granted; an API acknowledging a request does not necessarily mean the access is usable at the target either.

| Concept | Meaning | Example |
|---|---|---|
| Eligibility | Subject is within the scope allowed to request access | Engineer belongs to a group permitted to request an application operations role |
| Access request | Describes the task, resource, action, and duration needed | Request to restart the payment service |
| Approval or policy decision | Approves the request under defined conditions | Executed within an agreed maintenance window |
| Provisioning | Creates or changes the permission grant state | Creates a role assignment, adds temporary permission, issues an appropriate credential |
| Effective access | The enforcement point has recognized and applied the permission | The target system accepts the valid action within the granted scope |
| Task start | Human or workload performs the assigned work | Sends the service restart operation |
| Revocation | Removes or terminates the granted capabilities | Removes the grant, terminates the session, or handles tokens according to the target's mechanism |

A task taking place in the afternoon can be approved in advance without provisioning access in the morning. When the subject is ready to begin, the system re-checks that conditions remain valid before provisioning.

The gap that needs to be minimized is the interval from when **access is actually granted** to **the time it is needed**, rather than merely making the approval action faster.

### An old request is not an indefinite basis

Between the time of approval and the time of provisioning, the user may change roles, the device may lose trusted status, or the resource may change ownership. Mutable information should be re-checked at provisioning time and at the start of use based on risk level.

If the scope of the task changes, an approval decision should not be reused for a different request without corresponding evaluation.

## 3. Defining a temporary access grant unit

Each provisioning action needs a clearly managed object. This can be called a **grant** or an **access lease**: a record linking a single access issuance to a specific subject, resource, scope, and expiration.

At a minimum, it is necessary to know:

- Which person or workload is the subject.
- Which principal actually receives the privilege.
- The target resource and environment.
- The approved task or role.
- Conditions for issuance and use.
- When provisioning is allowed to begin.
- A fixed expiration deadline for the grant.
- The request ID, approval decision, and related session.
- What changes were created on the target system.
- How to revoke it and how to verify the outcome.

One should not merely log "enabled admin for person A". That description is insufficient to know which permissions must be removed, whether it affects other requests, and how much access remains afterward.

Conceptual record example:

```json
{
  "leaseRef": "lease-581",
  "requestRef": "incident-581",
  "subjectRef": "person-028",
  "principalRef": "idp:operator-028",
  "resourceRef": "payments-production-service-a",
  "allowedTasks": [
    "read-service-status",
    "restart-designated-service"
  ],
  "approvedWindowStart": "2026-12-02T14:00:00Z",
  "approvedWindowEnd": "2026-12-02T14:30:00Z",
  "expiresAt": "2026-12-02T14:18:00Z",
  "grantRef": "target-assignment-reference",
  "state": "PROVISIONING"
}
```

This is an illustrative data example, not a schema or configuration of a product. The list of tasks must be mapped to an actual authorization mechanism; the `expiresAt` field in the record does not by itself cause permissions on the target system to expire.

Do not record passwords, tokens, or private keys in the provisioning record.

## 4. A provisioning flow right before the task

### Step 1: Express the need as a scoped task

The request must describe the need clearly enough to determine least privilege:

- What to do: view status, restart, change a configuration, or perform maintenance?
- Where: which specific resource, resource group, tenant, or environment?
- When: permitted window and required duration?
- Who: personal identity or workload performing it?
- Why: related task, change request, or incident?
- Can it be completed with a restricted task, or does it need a broader context?

"Need production admin access" is usually too broad. "Restart service A of the payment application during the incident response window" enables building a clearer grant.

For JEA, parameters are also part of the scope. Permission to restart a designated service differs from permission to run an arbitrary command with user-supplied paths or scripts.

### Step 2: Evaluate conditions and make the grant decision

Depending on risk, the system evaluates eligibility, task, resource, duration, access source, authentication, and independent approval.

Not every task requires a manual approver. Tasks already permitted by policy can be auto-approved, provided conditions are enforced and evidence is captured. For sensitive tasks, prevent one person from expanding scope, self-approving, and deleting trails.

### Step 3: Wait for the subject to be ready, do not activate early

If the request is pre-approved, keep it in a waiting state. When the human or workload prepares to execute, re-check conditions and approval expiration.

If the task is canceled or the user never starts, the system should not maintain a privilege provisioned hours earlier simply because the request was once approved.

### Step 4: Create the grant record and termination mechanism

Before or during provisioning, durably record the lease, scope, expiration deadline, and how to locate the grant on the target. Revocation tracking should not live solely in the memory of a running process.

If the target supports native permission expiration, leverage it through an appropriate design. If an orchestrator is needed to remove access, there must be durable persistence and reconciliation so nothing is forgotten when a process fails.

Do not assume recording the grant and changing permissions on another system always occur within a single atomic transaction. The design must handle states where one side succeeded while the other is unconfirmed.

### Step 5: Provision at the enforcement system

The system performs the required change, such as creating a time-bounded role assignment or issuing a properly scoped short-lived credential.

The provisioning component holds sensitive privilege because it can grant access to others. This component's permissions must also be restricted by resource domain and managed grant types; do not directly trust arbitrary roles or paths submitted by the requester.

### Step 6: Confirm effective access before starting

Confirm that the grant has been applied to the right principal, resource, and scope. For systems with propagation delay, it may be necessary to wait before permitting the task.

Verification must use an appropriate method, such as checking grant status or a non-mutating permission check. Do not perform destructive actions just to test whether access exists.

If verification has not succeeded, do not report "ready" or allow the task to run using a broader fallback administrative privilege.

### Step 7: Execute and monitor

The subject uses the access through the defined path. Record the request ID, lease, session, principal, and target events. Monitor for out-of-scope actions or changes in access conditions.

### Step 8: Revoke early upon completion or at expiration

Task completion, cancellation, signs of an incident, or expiration can all be reasons to terminate access. There is no need to hold access until the maximum duration when the work is already done.

Revocation must cover the specific grant, credentials, tokens, and related sessions. Afterward, confirm the actual state against the stated target.

## 5. Timing illustration: approve early, provision right before work

Suppose a job is approved in the morning but will only be executed during an afternoon window. The milestones below are examples, not actual operational metrics.

| Timestamp | Event | Access state |
|---|---|---|
| 09:00 | Operator submits request | No privilege for the task yet |
| 09:02 | Request approved for the 14:00–14:30 window | Permitted to request activation under approved conditions |
| 14:03:00 | Operator is ready; system re-evaluates and sets deadline 14:18:00 | Provisioning workflow starts, not yet reported ready |
| 14:03:05 | Grant takes effect at target in the example | Privilege exists until the set deadline |
| 14:03:10 | Verify grant matches scope | Task may begin |
| 14:03:12 | Task starts | Uses granted privilege |
| 14:08:00 | Task completes | Triggers early revocation and verifies result |
| 14:18:00 | Maximum deadline of grant if not ended early | Expiration or revocation mechanism must handle per design |

This example sets the expiration deadline before provisioning, so provisioning latency does not push the deadline later. If provisioning is retried, do not automatically create a new full window starting from the retry attempt.

One way to express the deadline of a grant is:

```text
Expiration deadline =
    earliest of:
        - Activation deadline per policy
        - End of the approved work window
        - Validity expiration of the subject or task
```

This is a policy expression, not a formula guaranteeing every session has stopped at that time. Enforcement capability depends on roles, tokens, sessions, and revocation mechanisms at the target.

If the deadline is nearly reached before access is verified, the grant can be canceled or require re-evaluation. Do not silently extend it to compensate for latency.

## 6. Common provisioning mechanisms and their limits

| Mechanism | Permission or capability created | What to verify |
|---|---|---|
| Temporary role assignment | Permissions for a principal on a resource | Scope, effective time, expiration capability, and permission removal |
| Temporary group membership | Permissions inherited from a group | Nested groups, latency, and how sessions or tokens pick up permissions |
| Dynamically issued account or credential | Identity or access means serving the task | Account permissions, credential expiration, dependencies, and how to stop sessions |
| Short-lived token | Ability to call APIs within token scope | Audience, scope, revocation capability, and permissions that can be further delegated |
| Session opened via PAM | A privileged session on a target account | Roles of the target account, other access paths, and ability to terminate sessions |
| Temporary network path opened | Ability to reach an administrative interface | This is connectivity permission; identity and privilege at the target still must be managed |

If PAM only opens a session to a persistently existing administrative account, privilege on the target account remains standing. That mechanism may make the operator's **use** of privilege temporary, but one should not claim all standing privileges have been eliminated from the system.

Similarly, opening a network port for 15 minutes does not by itself restrict a user to only restarting one service. Authorization at the target and JEA still need to be designed.

## 7. Grant scope must stay intact from approval to execution

A request must not be approved for resource A and then changed to resource B right before provisioning while still using the old decision.

The decision must be bound to critical attributes:

- Subject and receiving principal.
- Clearly identified resource or resource group.
- Role or task, including security-relevant parameters.
- Environment, tenant, and administrative domain.
- Work window and maximum deadline.
- Access conditions and renewal mechanism.

Mutable data must be re-evaluated at appropriate points. For instance, a resource group adding a sensitive machine after approval can make the actual scope broader than intended.

Do not let users submit an arbitrary role name and have the system grant it using the orchestrator's administrative credential. Business needs must be mapped through a controlled permission catalog and policy.

### Accounting for pre-existing permissions

If a user already holds a broad administrative role beforehand, adding a narrow temporary grant does not make effective permissions narrow. Final permissions may be the union of multiple grant sources.

Before claiming a session only has task-level permissions, inspect baseline permissions, groups, other roles, and identity-switching capabilities. Revoking the current request's grant does not automatically remove those independent permission sources either.

## 8. Latency, retries, and indeterminate states

Provisioning privileges is a sensitive state-changing operation. It can partially fail or have an unknown outcome if the connection drops.

### 8.1. API timeout does not mean access was not granted

The orchestrator may receive no response even though the target system already created the grant. Blindly re-creating it can produce duplicate grants, prolong access, or complicate revocation.

There must be a way to correlate a request with the outcome on the target, such as an operation identifier or idempotency/deduplication mechanism when supported by the platform. When the outcome is unknown, reconcile before treating the grant as cleanly failed or attempting to create a new permission.

### 8.2. Retries do not automatically extend access

The same grant attempt must preserve the decided scope and expiration deadline. If new time is needed, that is a change that must be evaluated under policy, not an implicit side effect of a retry operation.

### 8.3. Grant created but not yet verified

This is a state where privilege may already exist on the target even though the interface has not reported ready. Continue reconciling or revoking according to deadline, rather than ignoring it just because the user has not started the task.

### 8.4. Failed revocations must be tracked to resolution

Do not transition the state to "revoked" simply because a role removal request was sent. Record the response and verify according to system capabilities.

A reference state model:

```text
APPROVED_WAITING
    -> PROVISIONING
    -> VERIFYING
    -> ACTIVE
    -> REVOKING
    -> REVOKED

If provisioning outcome is unknown:
    PROVISIONING / VERIFYING -> RECONCILING
        -> Confirm grant and proceed if still valid
        -> Or handle revocation per policy

If revocation is incomplete:
    REVOKING -> REVOKE_PENDING
        -> Reconcile, retry with controls, and handle by risk level
```

These states are an illustrative model. Final states must clearly signify how far grants, sessions, and tokens have been processed.

## 9. Design revocation together with provisioning

Do not wait until the end to ask "how do we remove access?". Before provisioning, know:

- Which grant belongs to this issuance.
- When it must terminate.
- Whether the target system has a native expiration mechanism.
- Who or which component performs revocation.
- How to handle orchestrator downtime.
- How to handle resulting sessions, tokens, and credentials.
- How to confirm the outcome.
- How to preserve resilience when errors occur.

If multiple requests involve the same principal and role, know which issuance owns which change. Do not remove all members of a group or delete valid permissions of another task just to end one lease.

If the target does not support independent grants per issuance, a clearly designed mechanism for managing overlapping permissions is needed. Do not rely on a single "enabled" flag and assume it can adequately distinguish every task and deadline.

### Distinguishing permission termination from activity termination

Some systems only check permissions at session creation; others check on every request. Tokens may also have their own lifetimes and validation mechanisms.

Therefore:

- Removing a role may block new requests without necessarily terminating an active session.
- Expiring a password does not necessarily invalidate already-issued tokens.
- Stopping an interactive session does not necessarily stop background tasks already launched.
- Revocation does not reverse data already read, exported, or modified.

Targets must be described according to actual mechanisms. If a system cannot immediately stop a type of session or token, document the remaining access and corresponding limits.

## 10. Applying to humans and workloads

### 10.1. Humans performing administrative work

Requests must be tied to personal identity, task, authentication conditions, and session. Readiness may be when the user chooses to start work and satisfies conditions.

The administrative environment matters too. Short-lived access does not protect credentials or sessions if they are placed on an already compromised machine.

### 10.2. Workloads or automation pipelines

Workloads do not have a human entering MFA for each run. Use appropriate workload identity authentication and execution conditions instead of copying human flows.

A pipeline can receive properly scoped credentials or roles right before a deployment step. Tie the grant to the run, environment, resource, and task; restrict a workload from requesting arbitrary permissions for itself.

The pipeline completion event is a signal to revoke, but should not be the sole mechanism. If the process is canceled or the pipeline runner fails, permissions still need deadlines and reconciliation.

### 10.3. Avoid using personal tokens for long-running automation

If a background task uses an employee's token, provisioning and revocation can become improperly coupled to human lifecycle. Consider dedicated workload identities and per-run provisioning where supported by the platform.

Do not automatically re-grant access simply because a previous run had access. Each time access is needed, corresponding conditions must be met.

## 11. Situations that change while waiting or running

| Situation | Handling to design |
|---|---|
| User does not start after approval | Keep access unprovisioned or end unused grant per policy |
| Task canceled before provisioning | Do not create grant; if provisioning started, reconcile and clean up what was created |
| User changes groups or contract ends | Re-evaluate eligibility, block new activations, and handle existing access |
| Resource or scope changes | Re-evaluate decision and approved limits |
| Task finishes early | Revoke early, do not wait for maximum duration |
| Task needs more time | Request extension or new grant per policy; do not auto-extend indefinitely |
| Suspicious behavior detected | Isolate and revoke according to risk level while preserving evidence |
| PAM or orchestrator fails | Do not automatically open broad privileges; apply designed expiration, reconciliation, and recovery |

Emergency access may need a separate flow to ensure resilience. That flow still needs identity, scope, usage conditions, expiration, and post-use review. Do not turn every failure of the JIT mechanism into a reason to grant untracked standing administration.

## 12. Evidence to retain for a provisioning event

A useful evidence chain must account for **requested** access, **decided** access, and **actually existing** access.

| Milestone | Information to correlate |
|---|---|
| Request submission | Subject, principal, task, resource, timestamp, and reason |
| Decision | Policy or approver, approved scope |
| Ready to start | Re-checked conditions and timestamp |
| Provisioning | Lease, target grant, change type, expiration deadline |
| Verification | Effective access check result, latency, or unresolved errors |
| Usage | Session or run, actions, resources, and outcomes |
| Termination | Revocation reason, status of grant, credentials, tokens, and sessions |
| Reconciliation | Discrepancy states, retry actions, and final outcome |

Do not write secret values into logs. Session logs or operation results may contain sensitive data, so they also need restricted viewer access and protection against unauthorized modification or deletion.

Useful metrics include time from readiness to effective access, time access existed before task start, number of unrevoked grants, number of unused grants, and extent of permissions exceeding task needs. Do not measure only provisioning speed while ignoring how long access lingers after work ends.

## 13. Comprehensive example: restarting a production service

An engineer needs to restart payment service A to resolve an identified error.

### Desired scope

- Only service A in the assigned production environment.
- Only view status and restart via an appropriate task mechanism.
- Do not grant an arbitrary administrative shell, permission to read all secrets, or permission to modify the identity system.
- Access is granted when the engineer is ready to start and meets conditions.
- Fixed expiration deadline; revoke early if finished early.
- Correlation across request, identity, grant, session, and service events.

### A handling flow expressible in pseudocode

```text
receive_request(person, task, resource):
    determine_scope_per_policy()
    evaluate_and_store_decision()
    hold_waiting_state_if_not_started()

when_subject_ready(request):
    recheck_conditions_and_scope()
    fix_deadline_without_auto_extending_on_retry()
    persist_lease_and_reconciliation_info_durably()
    provision_exact_privilege_at_target()
    verify_privilege_is_effective()
    report_ready_only_when_verification_passes()

when_completed_expired_or_canceled(lease):
    revoke_only_changes_belonging_to_lease()
    handle_sessions_tokens_credentials_per_target_mechanism()
    verify_or_hold_pending_processing_state()
    store_result_without_secrets()
```

This is pseudocode explaining responsibilities, not a runnable program or a complete transaction design.

### Limitations to note

Even permission to restart the exact service can cause disruption. Operational conditions, fault tolerance, and application recovery plans are needed.

If the task mechanism effectively allows running arbitrary scripts with high privilege, the desired scope is not enforced. If sessions stay alive after the grant expires, access termination goals need adjustment or additional controls.

## 14. Verification before considering the flow compliant

In an authorized environment or exercise, evaluate:

| Scenario | Expected outcome |
|---|---|
| Request approved but subject not ready | No privilege usable for the task yet |
| Subject starts with valid conditions | Properly scoped grant created and verified before task |
| Resource or role changed after approval | Old decision cannot be used to expand access |
| Provisioning has latency | Does not report ready before confirming effective access |
| API timeout after grant may have been created | Reconciles, does not duplicate or auto-extend deadline |
| Task completes early | Revocation workflow triggered and tracked |
| Orchestrator restarts | Lease and revocation obligations are not lost |
| Role removed while session or token remains active | Remaining portion detected and handled per stated goal |
| Two overlapping requests exist | Revoking one lease does not delete valid permissions outside that lease |
| User has administrative permissions from another source | Does not claim effective permissions are JIT-only without addressing that source |

These are verification suggestions for learners, not a claim that tests were executed on a live system.

## 15. Common mistakes

- Provisioning access immediately upon approval even though work starts hours later.
- Limiting only time while still granting overly broad roles.
- Treating an acknowledgment of the provisioning request as proof that access is effective.
- Storing the expiration deadline only in the UI with no enforcement or revocation mechanism.
- Scheduling permission removal solely in the memory of a single process.
- Creating a new grant on every timeout without reconciling the old state.
- Resetting the full duration after every retry.
- Removing a role and concluding all sessions and tokens have lost validity.
- Forgetting to handle baseline permissions or roles granted from other sources.
- Auto-extending when the task is unfinished without re-evaluation.
- Letting the orchestrator grant any role based on user-submitted input.
- Handling JIT failures by opening unrestricted standing administrative access.

## 16. Practice scenario

A team built a JIT request portal. After approval, users are added to an admin group for 30 minutes. In practice:

- Permissions are added immediately at approval, even when the user starts 20 minutes later.
- The UI reports success upon sending the request, without checking whether group membership is effective.
- Every retry resets the 30-minute timer.
- The group removal schedule resides only in the memory of the portal server.
- Admin sessions can continue after group removal.
- Some users still hold equivalent permissions through another group.

Analyze:

1. Which interval represents time where privilege exists before it is needed?
2. Why is this not yet a just-in-time provisioning flow right before the task?
3. Which states need to be distinguished among approval, provisioning, verification, and usage?
4. How do you prevent the expiration deadline from being extended by retries?
5. What information must be stored durably to revoke after a system failure?
6. How should baseline permissions and still-active sessions be handled?
7. What evidence suffices to show a grant ended according to target goals?

Hint: redesign from a lease with clear scope and deadline, activate only when ready, verify at the enforcement point, and track revocation obligations to completion.

## 17. Takeaways

Provisioning access right before a task means granting privileges when there is an actual need and the subject meets conditions, with just-enough scope and an explicit expiration deadline. Pre-approval does not force pre-provisioning.

A reliable flow must connect request, decision, target grant, effective access, usage session, and revocation outcome. JIT reduces the time privilege exists; JEA and least privilege reduce potential impact; reconciliation, evidence, and termination mechanisms ensure those boundaries hold even during failures.
