# IAM Runbook: Identity and Access Lifecycle Operations

## 1. Objectives and Scope

An **IAM runbook** is a set of actionable, verifiable, and traceable operational instructions for operations teams managing the **identity lifecycle** in an Identity and Access Management (IAM) system. A useful runbook must answer: what event triggers the workflow, who holds approval authority, where permissions are modified, how to verify the actual state, and what to do if a step fails.

Within the scope of **IAM operations**, this lesson focuses on the **Joiner–Mover–Leaver (JML)** model:

- **Joiner:** verify new personnel, create identities/accounts, grant least-privilege access appropriate to the job, and verify sign-in.
- **Mover:** update identities and permissions when changing teams, switching job titles, taking temporary assignments, or changing access conditions.
- **Leaver:** block access on time, revoke permissions/sessions/keys, handle remaining accounts, and retain audit evidence.

The runbook connects **HR sources or contractor management systems**, **Identity Provider (IdP)**, **Single Sign-On (SSO)**, **SCIM**, **RBAC/ABAC**, service accounts, target application systems, and auditing systems. The timelines, approval roles, and alert thresholds below are **reference templates**; in actual operations, they must be replaced with organizational policies, legal requirements, and the integration capabilities of each application.

After completing this lesson, readers should be able to build JML processing flows, define completion criteria based on **effective access**, handle provisioning/deprovisioning failures, and collect evidence to detect **residual access**.

## 2. Distinguishing Objects and Runbook Components

A single person may have one corporate identity, multiple application accounts, multiple assigned permissions, and multiple active sign-in sessions. Therefore, disabling an IdP account cannot be treated as proof that all access has been revoked.

| Concept | Operational Meaning | Example |
|---|---|---|
| **Identity** | Profile representing a subject; linked to a persistent identifier | `person-1042`, `contractor-803` |
| **Account** | Login record or local account in a system | IdP account, CRM account, Git account |
| **Entitlement** | Permission to access resources or perform operations | Group `finance-read`, role `invoice-approver` |
| **Session/token** | Issued authentication or authorization proof, which may remain valid after group changes | Browser session, refresh token, API token |
| **Authoritative source** | Trusted data source for emitting events about people/roles | HRIS, contractor management system with sponsors |
| **IdP / SSO** | System for authentication and providing cross-application sign-in sessions | OIDC or SAML SSO |
| **SCIM** | Protocol for provisioning and syncing users/groups to supported applications | Create user, update groups, set `active: false` |
| **RBAC / ABAC** | Permission policies by role / by attributes and context | Department role / restrictions by region, data level |
| **PAM** | Privileged access management, typically with approval and time limits | Time-bound admin elevation |

### 2.1. Reference Data Flow

```mermaid
flowchart LR
    HR[HRIS or contractor source] --> ORCH[IAM Orchestrator]
    ORCH --> IDP[IdP and Directory]
    IDP --> SSO[SSO: OIDC or SAML]
    SSO --> APP[Business application]
    ORCH --> SCIM[SCIM or provisioning API]
    SCIM --> APP
    ORCH --> PAM[PAM and secret management]
    ORCH --> LOG[Audit log / SIEM]
    IDP --> LOG
    APP --> LOG
    PAM --> LOG
```

**Checkpoints:**

1. **HRIS** is typically the authoritative source for employment status and effective dates, but **not** the authoritative source for all application permissions; permissions also depend on resource owners and policies.
2. **IdP/SSO** manages centralized authentication, but some applications maintain local accounts, separate tokens, or manually granted permissions.
3. **SCIM** supports provisioning and synchronization, though delete/disable behavior depends on the application. A successful API update needs to be reconciled against the application-side state.
4. **RBAC** builds the baseline permission set by role; **ABAC** adds conditions such as unit, region, data type, device, or time. Effective access may depend on issued sessions/tokens.
5. **Audit log/SIEM** records evidence of requests, approvals, actions, responses, and verification results; do not store passwords, tokens, or raw secrets in tickets/logs.

## 3. Operational Contract: Inputs, Responsibilities, Outputs

### 3.1. Trigger Events

IAM operations must start from an event/ticket with a clearly identified source and identity. Do not rely solely on an email address as the matching key because emails can change, be reused, or overlap across multiple systems.

| Event Type | Minimum Fields to Validate | Desired Outcome |
|---|---|---|
| `JOINER` | `subject_id`, sponsor/manager, verification status, start date, unit, groups/roles, contract or scope | Valid account, holding only approved permissions |
| `MOVER` | `subject_id`, old/new roles, effective time, approver, existing special permissions | Revoke old permissions no longer valid; grant valid new permissions |
| `LEAVER` | `subject_id`, termination time, urgency level, authorized requesting unit | Block sign-in, revoke sessions/keys/permissions across all relevant targets |
| `SUSPEND` / `REACTIVATE` | Reason, scope, approver, duration, restoration conditions | Controlled suspension or restoration, without automatically restoring old permissions against policy |
| `ACCESS_REVIEW` | Review scope, owner, cutoff date, current entitlement list | Keep/revoke decisions, executed actions, evidence |

An event record should have a unique `event_id`, `source_system`, immutable `subject_id`, `event_type`, `effective_at` with timezone, change version, correlation ID, approver, and policy basis. Access to sensitive fields must be restricted under the least-privilege principle.

### 3.2. Responsibility Assignment

| Role | Responsibility |
|---|---|
| **HR / authoritative identity source** | Confirm employment relationship and Joiner/Mover/Leaver timing; fix erroneous input data |
| **Direct manager / sponsor** | Confirm business need and permission duration; take responsibility for contractors/sponsored individuals |
| **Application or data owner** | Approve sensitive permissions, separation of duties (SoD), and data-scope exceptions |
| **IAM Operations** | Execute workflows, sync IdP/SCIM, handle errors, and retain technical evidence |
| **Security / PAM / SOC** | Set privileged access controls, respond to incidents, and monitor anomalies |
| **Auditor / Compliance** | Independently inspect logs, processing SLAs, exceptions, and traceability |

Control principle: requesters must not self-approve their own privileged permissions; exceptions must have a risk owner, rationale, expiration date, and review mechanism.

### 3.3. General Pre-Run Conditions

- Validate the event source, integrity, freshness, and effective time; handle duplicate or out-of-order events.
- Match `subject_id` to target accounts using a persistent identifier such as `externalId`/object ID; if ambiguous, **halt provisioning** and route to manual verification.
- Compute the **desired state** (correct permissions that should exist) from roles, attributes, approvals, and policies; compare with the **actual state** (currently held permissions).
- Check least privilege, SoD, MFA/device conditions, temporary permission expiry, and impact on applications that do not support SCIM.
- Initialize a ticket/trace with a unique ID; log actions with the human or agent actor without putting secrets into logs.

## 4. Lifecycle States and Safety Rules

A reference state model:

```mermaid
stateDiagram-v2
    [*] --> Pending: Joiner confirmed
    Pending --> Active: Eligible + provisioning succeeded
    Active --> Active: Mover / role update
    Active --> Suspended: Temporarily suspended
    Suspended --> Active: Re-verified + approved
    Pending --> Terminated: Cancelled before start date
    Active --> Terminated: Leaver
    Suspended --> Terminated: Leaver
    Terminated --> Archived: Retention ended / archived
```

`Mover` is an attribute/permission change event, not necessarily a separate state. `Terminated` indicates that access has been closed, **not** that the user's data has been deleted; data may need to be retained under retention/investigation policies. Reactivation must follow a new valid request and must not automatically restore all historical groups and privileges.

Apply the following invariants to every workflow:

1. **Default deny:** if unverified or unapproved, do not grant new permissions.
2. **Least privilege:** grant only permissions required for the job and with appropriate time bounds.
3. **Idempotency:** re-running the same event does not create duplicate users/groups or duplicate grants.
4. **Event ordering:** older events must not overwrite newer states; urgent `LEAVER` events must take priority to block access.
5. **Verification of effectiveness:** a `200 OK` result from the orchestrator or API does not prove that the user actually lost permissions.
6. **Fail closed for sensitive grants:** when identity is uncertain or approvals are missing, pause provisioning and open a controlled exception.
7. **Reconcilable evidence:** every change must be traceable back to the request, approval, operation, and target state at inspection time.

## 5. SOP-J01 — Onboarding Intake and Verification of a Joiner

**Trigger:** HR or sponsor creates a new-hire event with a start date. **Accountable parties:** authoritative identity source verifies information; IAM Operations executes; manager and application owner approve permissions beyond the default baseline.

**Steps:**

1. Receive `JOINER`, verify channel signature/authorization, check `event_id`, immutable identifier, contract status, and `effective_at`.
2. Detect duplicate identities before creating a new one. Cases with identical names/emails, email changes, or rehires require a separate reconciliation workflow; never merge two people solely by email.
3. Verify that the person needs an account under organizational policy (e.g., HR confirms the profile, sponsor confirms the contractor). Collect only necessary data; do not put identity documents into public tickets.
4. Compute baseline roles and access conditions from verified `department`, `job_code`, `location`, `employment_type`, or relevant attributes.
5. Compile the list of permissions requiring data-owner approval if outside the baseline role; check SoD conflicts before moving to provisioning.

**Completion criteria:** the identity has exactly one authoritative record, target account mapping is unambiguous, and the source and approvers are traceable. If conditions are not met, keep the `Pending` state and open an information-completion ticket.

## 6. SOP-J02 — Account Creation, Provisioning, and Joiner Verification

**Trigger:** SOP-J01 passes requirements and the authorized activation time arrives.

1. Create or link the IdP account using the unique identifier. Set the activation state according to the effective date and pre-start-date access policy.
2. Assign default groups/roles via **RBAC**, then apply **ABAC** policies for conditional data/resources. Never infer admin permissions from generic job titles.
3. Set appropriate authentication requirements: MFA, authentication method enrollment flow, device/sign-in policy, and account recovery mechanism. Do not send temporary passwords over insecure channels.
4. Sync users and groups to applications via SCIM or an equivalent connector. For applications that do not support automated provisioning, create a tracked task for the application owner to execute.
5. Verify actual permissions at the IdP **and each target application**: account is in the right state, approved groups/roles are present, no broader permissions exist; verify the SSO flow using authorized testing procedures.
6. Record completion time, reconciliation status, and succeeded/failed applications. Close the ticket only when all mandatory checks pass or open exceptions have an assigned owner and deadline.

**Example:** A new customer support employee needs SSO into the ticketing system and the `ticket-reader` permission. The workflow may assign the `support-base` group, create the application account via SCIM, and then verify they can only view tickets within the permitted scope. Being able to sign in via SSO is **not enough** to conclude that data permissions were provisioned correctly.

**Mistakes to avoid:** treating IdP provisioning success as success in every application; enabling JIT provisioning without checking default role policies; granting broad groups "just to get it done quickly" and forgetting to revoke them.

## 7. SOP-M01 — Changing Role, Unit, or Assignment (Mover)

**Trigger:** a valid `MOVER` event with new roles/attributes and an effective time. **Objective:** the final permission state reflects the new job; old permissions no longer needed are revoked.

1. **Snapshot current state:** list applications, groups, roles, direct permissions, inherited permissions, special privileges, active sessions/tokens, and existing exceptions. Cross-check against inventory to find permissions granted outside the IdP.
2. **Compute delta:** determine sets of permissions to **keep**, **revoke**, and **grant**. Distinguish common baseline permissions from role-specific ones from the prior position; verify SoD requirements.
3. **Obtain approvals:** data owners confirm high-risk new permissions; the workflow must handle cases where old and new roles conflict during a transition period.
4. **Execute in a controlled sequence:** revoke high-risk old permissions before or concurrently with granting new ones per transition policy. If a parallel overlap period is needed, require separate approval, an expiry date, and monitoring rather than keeping permissions indefinitely.
5. **Refresh effectiveness:** sync groups/claims with the IdP and applications; for systems using tokens or permission caches, perform session revocation/refresh as needed so old roles do not remain effective.
6. **Reconcile:** verify target accounts, direct permissions, nested groups, locally assigned roles, and access results against restricted resources. Record any permissions that cannot be revoked automatically.

**Example transfer from Support to Finance:**

| Before Transfer | Desired After Transfer | Verification Action |
|---|---|---|
| `support-base`, ticket viewing access | No longer able to view Support tickets | Remove group, revoke local role, check tokens/sessions |
| No invoice access | `finance-reader` scoped to approved unit | Approve, assign role, verify data boundaries |
| Baseline SSO access | Maintained if still valid | Keep baseline permissions, verify sign-in policy |

A common mistake is adding `finance-reader` without removing `support-base`: the new grant succeeds, but residual access still allows viewing Support data. The runbook must verify both the **removal delta** and the **addition delta**.

### 7.1. Temporary Permissions and Handover

For acting coverage, secondments, or on-call rotations, attach `valid_from`, `expires_at`, approver, and permission scope. Schedule expiration in a system capable of enforcing it, then reconcile the revocation. Do not treat an expiration reminder inside a ticket as proof that permissions were removed.

## 8. SOP-L01 — Standard Leaver and Emergency Termination

**Trigger:** an authoritative source emits `LEAVER`. This may be a scheduled departure, contractor end of term, or termination requiring immediate blocking. Execution timing must rely on timezone-normalized `effective_at`; emergency situations may invoke a prioritized security workflow.

### 8.1. Preparation for a Scheduled Leaver

1. Verify the HR/sponsor source and effective time. Do not revoke early in violation of policy and disrupt work before the departure time.
2. Pull the complete inventory: IdP, SaaS, VPN, servers, source code, cloud IAM, devices, API tokens, SSH keys, admin roles, delegated permissions, local accounts, mailing lists, and accounts owned by the departing person.
3. Identify data, mailboxes, repositories, calendars, workflows, and service accounts requiring handover; designate recipients per approval. Handing over data is **different** from keeping access open for the leaver.
4. Prepare closure workflows for non-integrated target accounts, identifying owners and required evidence.

### 8.2. Execution at Termination Time

Detailed order varies by system, but prioritize **rapidly blocking access** first, then completing cleanup and archival:

1. Mark the identity invalid in the orchestrator, block IdP/SSO sign-in, and disable access policies, VPN, and centralized entry points.
2. Revoke active sessions/refresh tokens where supported; invalidate or disable personal tokens, API keys, SSH keys, certificates, and privileged elevation entitlements bound to the subject.
3. Send deprovisioning via SCIM or target APIs, e.g., switching the user to `active: false` where the application supports it. For applications supporting only manual disablement, create a mandatory task with an owner and deadline.
4. Remove groups, roles, direct permissions, permissions on systems using local accounts, and grants outside SSO. For cloud/service principals, verify owners and dependent secrets so no alternate access paths are missed.
5. Revoke approval authority, delegated permissions, admin sessions, and related physical access if covered under cross-departmental procedures.
6. Verify **at each target system** that the account is disabled or holds no remaining permissions; also check live sessions/tokens according to each system's mechanism. Any failed target must become a remediation item with an owner.
7. Retain verification results; hand over data under retention, legal, and privacy policies. Delete identities/data only after organizational retention/deletion criteria are satisfied.

**Emergency Leaver:** an authorized unit initiates an immediate lock command, prioritizing IdP, VPN, PAM, and critical applications; preserves logs and evidence; and then reviews all connected systems and out-of-band permissions. If the SCIM sync path is failing, do not wait for the connector to recover before blocking entry points that can be locked directly. Coordinate SOC, HR, and application owners according to incident response authority.

**Note on tokens:** blocking SSO does not automatically terminate active logged-in sessions inside an application; access tokens may remain valid until expiration, or an application may not support revocation. For critical systems, use dedicated session/token revocation mechanisms and verify application-side controls.

### 8.3. Leaver Ticket Closure Criteria

A ticket reaches **verified** status only when: the event matches the right person/time; login paths are blocked; the target application list is reconciled; relevant grants, sessions, and tokens are handled; evidence is stored; and non-automatically revocable permissions have a monitored exception ticket. If any application remains unhandled, do not record "all access revoked."

## 9. SOP-S01 — Suspend, Reactivation, and Identity Correction

**Suspend** temporarily blocks access during a period with a valid reason (e.g., extended leave, suspected account compromise, contract under verification). The runbook must record the reason, approver, start time, impact scope, and ending conditions. For suspected compromise, coordinate incident response to revoke tokens, rotate secrets, and preserve logs.

**Reactivate** requires re-verifying the subject's status, current manager, and currently permitted entitlements. Do not blindly restore all grants held prior to suspension, especially privileged roles and expired temporary permissions.

**Identity data corrections** (changing full name, email, department) must preserve the stable identifier key. Update mappings in SCIM/IdP and target accounts using the proper key; do not create a new user simply because an email or display name changed. If duplicates or mis-mappings are found, pause automation on the affected accounts, investigate, and fix with evidence.

## 10. SOP-R01 — Periodic Review and Residual Access Detection

Access review is a continuous control in IAM operations; the source of truth for roles can change even when no JML event was successfully emitted.

1. **Define scope and cadence:** for example, standard permissions quarterly, privileged permissions or critical systems on shorter cycles **if required by policy**.
2. **Collect actual state:** list users, groups, roles, direct grants, inherited permissions, keys/tokens, local accounts, service accounts, and active status in applications.
3. **Compute desired state:** cross-check HR/sponsor, team, role, RBAC/ABAC policies, approvals, and permission expiration dates.
4. **Assign appropriate decision-makers:** managers confirm business need, resource owners confirm data access, Security confirms privileges and SoD.
5. **Execute revocations:** do not stop at marking `reject` on a review sheet; verify that the connector or operator actually removed the grant in the application.
6. **Reconcile and evidence:** store snapshot data, decisions, execution dates, errors, exceptions, risk acceptances, and remediation deadlines.

Priority indicators: **orphan** accounts (no valid sponsor), departed personnel with enabled accounts, roles from former departments, unapproved admin permissions, long-unused accounts with high privileges, unowned service accounts, nested groups granting out-of-policy access, direct permissions not synced from the IdP, and expired grants.

**Distinguish three outcomes:** "revocation requested" → "API/ops team reported execution" → "effective access verified." A mature access review program measures through to the third stage.

## 11. SOP-P01 — Privileges, Break-Glass, and Service Accounts

### 11.1. Human Privileged Access

- Use individually attributable accounts; separate administrative duties from daily work sessions where appropriate.
- Prefer **just-in-time (JIT)** access, proper-level approvals, strong MFA, automatic expiration, and activity logging under PAM policy.
- Enforce SoD checks to prevent the same person from both creating and self-approving sensitive transactions.
- During Mover/Leaver, also review PAM entitlements, admin groups, owner permissions, SSH keys, cloud role assumptions, and existing privileged sessions.

### 11.2. Break-Glass (Emergency Access)

Use only when normal workflows are unavailable or an incident requires service restoration. The runbook must define activation conditions, authorized personnel, secure authentication, secret storage locations, time limits, logging, and post-event reviewers. After each use, revoke sessions, rotate secrets/keys if exposure is possible, audit changes made, and close the post-incident record. Break-glass accounts are not a "permanent exception" from auditing.

### 11.3. Non-Human Identities (Service Accounts / Workload Identities)

Service accounts have their own lifecycle: **create → scope → rotate credentials → transfer owner → revoke**. Do not force the assumption that every service account belongs to an active employee; there must be continuous accountability via a **business owner and technical owner**.

1. Register purpose, system/application, owner, resource scope, review date, and operational dependencies.
2. Prefer short-lived federated workload identities (such as OIDC federation or managed identities) over long-lived static keys when infrastructure supports them.
3. When secrets are needed, store them in a secret manager/vault, restrict read access, schedule rotation, and monitor access; never hardcode them in repositories or tickets.
4. When teams change or an owner leaves the organization, transfer ownership and re-evaluate grants rather than disabling a production-running account by default; for accounts directly tied to a leaver, revoke personal credentials and migrate to proper mechanisms.
5. When an application is decommissioned, verify zero remaining dependencies, then disable the identity, secrets, roles, trust policies, and connections; retain final-state evidence.

## 12. Reliable Workflow Orchestration

Events from webhooks, queues, or HR batches can be duplicated, delayed, or delivered out of order. Syncing to multiple targets can also succeed partially. Therefore, workflows must persist per-target progress and provide safe replay mechanisms.

```json
{
  "event_id": "evt-2026-0042",
  "event_type": "MOVER",
  "subject_id": "person-1042",
  "source_system": "HRIS",
  "source_version": 18,
  "effective_at": "2026-11-24T09:00:00+07:00",
  "new_attributes": {
    "department": "Finance",
    "job_code": "FIN_READER"
  },
  "approval_ref": "access-request-321"
}
```

This is **mock** data; do not hardcode sample dates/times, roles, or identifiers as production rules.

```text
on_event(event):
    verify_source_and_schema(event)
    if already_processed(event.event_id):
        return previous_result(event.event_id)

    lock_subject(event.subject_id)
    current = load_subject_lifecycle_state(event.subject_id)
    if event_is_stale(event, current):
        record_audit("SKIPPED_STALE", event)
        return

    if not identity_mapping_is_unambiguous(event.subject_id):
        record_exception("IDENTITY_MISMATCH", event)
        stop_without_granting_access()

    desired = evaluate_policy_and_approvals(event)
    plan = diff(read_actual_access(), desired)
    assert_no_unapproved_or_conflicting_grants(plan)

    for target in plan.targets:
        apply_idempotent_change(target, plan[target])
        verify_actual_state(target, plan[target].expected_state)
        record_target_result(target)

    if all_required_targets_verified():
        mark_event_completed()
    else:
        queue_reconciliation_and_escalation()
```

This is **illustrative pseudocode**: real systems must define locking/transactions, timeouts, retries, failure thresholds, per-target states, and protection for urgent `LEAVER` events. A late-arriving `MOVER` must never accidentally reactivate a terminated identity; versioning and state rules must block this.

**Mandatory design points:**

- **Idempotent operations:** use `event_id` along with the user's immutable key and SCIM `externalId`; check before recreating or re-granting.
- **Partial failure:** each target has a `PENDING/APPLIED/VERIFIED/FAILED` state; one successful target does not close the entire workflow.
- **Bounded retries:** honor `Retry-After`, use exponential backoff with jitter for transient errors; avoid retrying when input data or approvals are invalid.
- **Reconciliation:** periodically pull actual state from targets and compare with desired state; generate owner-assigned drift tickets instead of relying solely on event logs.
- **Token/cache awareness:** when changing permissions or offboarding, perform appropriate invalidation and wait for/verify actual propagation according to the application's model.

## 13. SOP-E01 — Handling Errors and Exceptions in IAM Operations

| Symptom | Initial Diagnosis | Safe Action and Closure Criteria |
|---|---|---|
| SCIM `401`/`403` | Expired connector credentials, missing permissions, or policy block | Check connector config and permissions via admin channel; reissue secret via vault; rerun task and verify target |
| SCIM `409 Conflict` | Possible duplicate account or key conflict | Match `externalId`/immutable ID; do not auto-merge by email; resolve mapping then rerun |
| SCIM `429` | Rate limited | Honor `Retry-After`, backoff with jitter, prioritize critical deprovisioning, verify after retry |
| API `5xx`, timeout | Target error or **unclear** whether operation was applied | Query target state before resending; perform idempotent retry, set alerts and deadlines |
| User/role mismatch between IdP and app | Provisioning failure, nested groups, locally assigned roles, stale cache/claims | Compare actual–desired, fix root cause, and verify via effective access |
| Leaver still has active session access | Token/session lives independently of IdP | Revoke session/token at the app, block remaining access paths, escalate to Security if abuse is indicated |
| Wrong identity linkage | Reused email, duplicate user, or attribute change | Pause automation for affected records, trace original ID, isolate wrong grants, and retain evidence |
| App lacks automated offboarding support | Missing API/SCIM or connector permission limits | Open manual task for app owner, apply approved interim blocking controls, track until verified |

**General incident workflow:** record impact scope → prioritize blocking risky access paths → identify drifted targets → perform controlled remediation → verify actual state → close evidence. Do not blindly "rollback" operations by re-granting all old permissions: old permissions may already violate policy, especially during `LEAVER` or when account compromise is detected.

### 13.1. SCIM Desync Incident During Mass Leavers

Suppose a SaaS SCIM connector repeatedly returns `429` during an offboarding window:

1. Mark unverified targets as `PENDING_REVOKE`; do not report completion.
2. Immediately block controllable IdP/SSO, sessions, and tokens; identify which SaaS apps still allow local logins or independent API keys.
3. Disable directly in the SaaS via authorized admin channels if risk warrants it; record the operator and evidence.
4. Process the queue by priority while respecting rate limits; after recovery, reconcile all accounts where `desired = disabled`.
5. Close the exception only when targets are confirmed disabled and residual permissions are resolved.

This example illustrates that the runbook must address **risk during the sync delay window**, rather than merely saying "retry later."

## 14. Monitoring, Internal SLAs, and Audit Evidence

### 14.1. Metrics to Observe

| Metric | Meaning and Usage |
|---|---|
| **Provisioning latency** | From authorized creation/grant time until mandatory applications reach `VERIFIED` |
| **Deprovisioning latency** | From leaver effective time until critical access paths are blocked and verified |
| **Reconciliation drift** | Number of identities/permissions where actual differs from desired, categorized by sensitivity and residual age |
| **Orphan account count** | Accounts not matching a valid subject/sponsor, requiring investigation |
| **Failed target / retry backlog** | Unsynced apps, connector errors, wait durations, stuck jobs |
| **Access review closure** | Rate of review decisions executed and verified at the target application |
| **Privileged exceptions** | Privileged access, break-glass uses, and exceptions that are overdue or lack post-review |

**Example priority classification for organizations to tailor:**

| Level | Scenario | Response Direction |
|---|---|---|
| P0 | Urgent leaver can still sign in to a sensitive system | Block access immediately via available control points; SOC/IAM handle concurrently; independent verification |
| P1 | Scheduled leaver stuck at a critical application | Assign owner, use alternate revocation path, and track until verified |
| P2 | Joiner missing default permissions in a non-critical application | Fix mapping/connector, update ticket, and verify |
| P3 | Review discovers low-sensitivity stale unused permissions | Schedule revocation with deadline, track drift |

Operations units should publish their **own SLOs/SLAs** (e.g., time to lock primary entry points, time to complete deprovisioning across all targets, exception handling time) with clear owners and measurement methods. No single fixed minute threshold fits every system or contract type.

### 14.2. Auditable Execution Record Template

```yaml
ticket_id: IAM-EXAMPLE-321
event_id: evt-2026-0042
subject_id: person-1042
event_type: MOVER
source_system: HRIS
effective_at: "2026-11-24T09:00:00+07:00"
requester_ref: source-record-321
approval_refs:
  - approver-record-17
policy_version: iam-policy-v12
desired_state_ref: desired-snapshot-321
actual_state_before_ref: actual-before-321
targets:
  - system: ticketing
    action: revoke-role
    verification: VERIFIED
    evidence_ref: audit-event-771
  - system: finance-app
    action: grant-role
    verification: VERIFIED
    evidence_ref: audit-event-772
exceptions: []
actual_state_after_ref: actual-after-321
completed_at: "2026-11-24T09:07:00+07:00"
```

This template contains only reference IDs; detailed logs must comply with access controls, retention periods, personal data protection, and audit integrity. In production, do not record tokens, passwords, MFA codes, secret keys, or sensitive HR files in this artifact.

**To prove a request is complete**, the minimum evidence chain must link: original event → source and timestamp → applicable approvals/policies → per-target changes → responses → effective access verification → exceptions and accountable owners (if any remain).

## 15. Case Exercises and Runbook Acceptance Criteria

### Scenario A — Mover Without Old Permission Revocation

An employee transfers from Support to Finance. The IdP added the `finance-reader` group, but the ticketing application still allows viewing Support data through a previously assigned direct role. The proper remediation is to trace the direct grant in actual state, check transition approvals (if any), revoke the Support role, handle active sessions/tokens, and record evidence in both the IdP and ticketing application. Seeing the new group in the IdP alone is insufficient to close `MOVER`.

### Scenario B — Leaver With SSO Disabled but API Token Still Usable

A contractor's contract ends. The IdP locked the account, yet a previously generated API token still successfully calls the application API. The operator must identify the token owner, revoke the token in the application, verify the endpoint rejects requests after revocation, review other keys/tokens, and add this step to the deprovisioning checklist. IdP lock evidence alone does not satisfy completion criteria.

### Scenario C — Service Account Loses Its Owner

An employee who owned an automated workflow leaves the organization. The runbook must identify the service account and dependent secrets, transfer ownership per approval, re-evaluate permissions, and rotate credentials if risk exists; simultaneously revoke all personal grants belonging to the departed employee. Immediately deleting every service account created by the employee could disrupt systems; keeping their personal credentials indefinitely is also unsafe.

### Acceptance Checklist by Event Type

| Control | Joiner | Mover | Leaver |
|---|:---:|:---:|:---:|
| Event from authoritative source, unique identifier, clear timestamp | ✓ | ✓ | ✓ |
| Complete approvals and RBAC/ABAC/SoD policies | ✓ | ✓ | When needed |
| Desired state computed and compared against actual state | ✓ | ✓ | ✓ |
| All mandatory targets have verified results | ✓ | ✓ | ✓ |
| Privileges, direct permissions, local accounts reconciled | ✓ | ✓ | ✓ |
| Sessions/tokens/keys handled per event and risk | Per policy | Per policy | ✓ |
| Exceptions have owner, deadline, risk level, and evidence | ✓ | ✓ | ✓ |
| Audit records link event–action–outcome | ✓ | ✓ | ✓ |

A **complete IAM runbook** does not end at clicking "Create user," "Add group," or "Disable account." It ends when the operator can prove that access matches the current lifecycle state, permissions no longer valid have been revoked, and any remaining discrepancies are tracked to resolution.
