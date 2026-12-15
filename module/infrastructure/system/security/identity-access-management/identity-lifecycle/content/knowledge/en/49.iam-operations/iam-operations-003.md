# Handling Provisioning Failure in IAM: Diagnosis, Recovery, and Access Reconciliation

## 1. What Is Provisioning Failure?

**Provisioning** is the process of turning an identity and access management decision into actual state on target systems: creating accounts, updating attributes, assigning groups/roles, granting resource permissions, or activating an identity. In a broader operational sense, **deprovisioning** is the process of disabling or revoking permissions that are no longer valid. Both belong to **identity lifecycle** management.

**Provisioning failure** occurs when a valid change from a source system **is not executed completely, on time, or into the desired state** on one or more target systems. Failures can appear overtly as HTTP 403/429 or silently when a connector reports success yet application roles remain missing, wrong permissions are granted, or a terminated user can still sign in.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this topic ties directly to **Joiner–Mover–Leaver (JML)**: verifying and creating accounts for new hires, updating/revoking permissions upon role changes, and deprovisioning and auditing upon employment termination. This document connects **Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, service accounts, and audit**, emphasizing the reduction of **residual access**.

After this lesson, readers can:

1. Distinguish request transmission failures, target processing failures, source data errors, and effective access drift.
2. Investigate using correlation IDs, JML data, connector states, logs, and actual application states.
3. Choose between retries, reconciliation, mapping fixes, manual handling, or escalation without granting out-of-policy permissions.
4. Prioritize deprovisioning failures during Leaver events, revoke tokens/sessions, and verify independent access paths.
5. Build runbooks, audit evidence, and tracking metrics to close failures based on **verified state**.

> **Scope:** This is a reference runbook, not vendor-specific admin commands. HTTP statuses, retry strategies, SCIM payloads, API limits, and SLA criteria must be mapped against the actual capabilities of deployed systems and internal policies.

## 2. Architecture and Where Provisioning Can Fail

An IAM deployment typically involves multiple data sources, orchestrators, and target applications. **Provisioning is not identical to SSO**: a user may authenticate via the IdP successfully yet lack an account or permissions inside an application. Conversely, an application with local accounts, sessions, or independent API keys may still allow access even after the IdP is disabled.

~~~mermaid
flowchart LR
    HR[HRIS / Contractor Source] --> EVT[JML Event]
    EVT --> ORCH[IAM Orchestrator]
    POLICY[RBAC / ABAC / Approval] --> ORCH
    ORCH --> IDP[IdP / Directory]
    IDP -->|SSO: OIDC / SAML| APP1[SaaS Application]
    ORCH -->|SCIM| APP1
    ORCH -->|API / Connector| APP2[Internal Application]
    ORCH -->|Controlled Task| APP3[Manual Application]
    ORCH -->|PAM / Workload| APP4[Cloud / Service Account]
    ORCH --> AUDIT[Audit / SIEM]
    IDP --> AUDIT
    APP1 --> AUDIT
    APP2 --> AUDIT
    APP3 --> AUDIT
    APP4 --> AUDIT
    ORCH <--> RECON[Actual - Desired Reconciliation]
~~~

Typical failure points:

| Layer | Failure Example | Consequence |
|---|---|---|
| **Authoritative source** | HRIS missing person ID, wrong effective date, expired contractor sponsor | Cannot determine who should hold what permissions |
| **JML event** | Dropped webhook, duplicate delivery, out-of-order arrival, unprocessed event | Orchestrator's desired state becomes stale |
| **Policy / approval** | Non-existent job code mapping, SoD conflict, missing approval | Workflow must halt provisioning |
| **IdP / Directory** | Unable to create user/group, duplicate identifier, connector permission error | SSO and group sync impacted |
| **SCIM / API** | Expired token, schema error, 429, 5xx, timeout, broken pagination | Target did not receive change or outcome is unknown |
| **Target application** | User created but role missing; wrong active flag; local grant not removed | Effective access differs from desired permissions |
| **Sessions and tokens** | Stale tokens, sessions, caches, or API keys unrevoked | Leaver/Mover can still exercise old permissions |
| **Observability / audit** | Missing correlation ID, no target state readback, premature ticket closure | Silent failures and prolonged residual access |

**Key distinction:** *request accepted*, *operation applied*, and *effective access verified* are three separate milestones. A 2xx response or `job status = SUCCESS` does not replace checking the actual state when access carries risk.

## 3. State Model per Request and per Target System

In multi-application environments, a JML event may succeed at the IdP and Application A while failing at Application B. Never assign a single "done" state to the entire event before mandatory targets are verified.

| State | Meaning | Operational Action |
|---|---|---|
| `RECEIVED` | Event received from an authoritative source | Validate schema, source, version, and subject |
| `VALIDATED` | Identity, policy, and approvals meet criteria | Compute desired state and change plan |
| `PENDING` | Not yet sent or waiting for timing/approval conditions | Track owner and deadline |
| `IN_PROGRESS` | Connector actively executing | Monitor job ID, timeout, and target |
| `APPLIED` | API/connector reported application | Read back actual state at target |
| `VERIFIED` | Target reached desired state per verification criteria | Record evidence and close target |
| `FAILED_RETRYABLE` | Transient error, eligible for retry | Bounded retry with idempotency |
| `BLOCKED` | Invalid data/approval/mapping/identity | Do not grant permissions; route to right owner |
| `UNKNOWN` | Timeout or lost response, execution status unclear | Query actual state before resending |
| `EXCEPTION_OPEN` | Remaining drift requiring out-of-band handling | Assign owner, deadline, and risk mitigation |

An event is marked complete only when **all mandatory targets are VERIFIED**, or when organizational procedure explicitly defines completion with exceptions and an approver. For Leavers, never record "all access revoked" while any sensitive application remains `UNKNOWN` or `EXCEPTION_OPEN`.

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATED: Source / identity / approval valid
    RECEIVED --> BLOCKED: Invalid input
    VALIDATED --> IN_PROGRESS: Processing time reached
    IN_PROGRESS --> APPLIED: Connector reported success
    IN_PROGRESS --> UNKNOWN: Timeout / lost response
    IN_PROGRESS --> FAILED_RETRYABLE: 429 / transient error
    IN_PROGRESS --> BLOCKED: Invalid / insufficient permissions
    FAILED_RETRYABLE --> IN_PROGRESS: Controlled retry
    UNKNOWN --> APPLIED: Reconciled as applied
    UNKNOWN --> IN_PROGRESS: Verified not applied and safe retry
    APPLIED --> VERIFIED: Target state matches
    APPLIED --> EXCEPTION_OPEN: Actual vs desired mismatch
    BLOCKED --> VALIDATED: Fix source + approval
    EXCEPTION_OPEN --> VERIFIED: Remediate and verify
    VERIFIED --> [*]
~~~

**Operational invariant:** every step must trace back to `event_id`, immutable `subject_id`, `target_id`, desired action, and event version. Do not use email alone as an identifier key because emails can change or be reused.

## 4. SOP-PF01 — Incident Intake and Triage

**Trigger:** connector reports FAILED, overdue job, actual–desired drift alert, user lacks permissions after Joiner/Mover, or a Leaver is found with an active account/permissions.

**Initial owner:** IAM Operations. Depending on the case, may route to HR/sponsor, application owner, platform team, PAM, or SOC.

1. Create or open the relevant ticket and attach `event_id`, `correlation_id`, `subject_id`, `target_system`, timezone-aware timestamp, event type, and execution status.
2. **Confirm authoritative source:** did HRIS or the contractor source emit the event for the right person, type, and effective time? Are there newer JML updates?
3. **Classify JML:** Joiner (under-provisioned, delayed onboarding), Mover (wrong addition/revocation), Leaver (remaining permissions requiring urgent priority), or service account/privileged access.
4. Check whether the request was sent, what connector logs show, what the target responded, and whether status is failed, timeout, retrying, partially applied, or successful-but-drift.
5. Assess **impact and risk**: critical application, privileges, PII, admin rights, number of affected accounts, potential residual access.
6. Identify owners for each target and assign remediation deadlines plus temporary access-blocking measures if Leaver or out-of-policy permissions are detected.
7. Do not directly edit IAM state from unverified logs, do not manually reopen HR/Security-suspended accounts, and do not arbitrarily escalate connector permissions.

### 4.1. Diagnosis via Four Questions

| Question | Required Output |
|---|---|
| **What change should have happened?** | Desired state from JML, RBAC/ABAC policy, approvals |
| **How far did the change get?** | Queue/job/connector logs and API responses |
| **What is the actual state at the target?** | Account, groups/roles, tokens/sessions, local grants, and effective access |
| **Why is it wrong and what safe action applies?** | Root cause, retry/repair, owner, verification |

## 5. Data Collection and Building the Evidence Chain

A single line saying "SCIM sync failed" cannot tell whether the error caused missing permissions or residual access. Evidence must connect completely from **grant/revocation intent** to **actual state**.

### 5.1. Fields to Collect

| Data Group | Suggested Fields |
|---|---|
| Event | `event_id`, `event_type`, `source_system`, `source_version`, `effective_at` |
| Identity | `subject_id`, IdP user ID, SCIM `externalId`, application user ID |
| Approvals | Requester, approver, policy ticket, grant/expiry, exception cases |
| Connector | `connector_id`, job ID, attempt count, request/correlation ID, endpoint/action, status |
| Timing | Request time, response time, next retry, last verified, timezone |
| Target | Account enabled, group membership, direct roles, nested groups, application-local privileges |
| Security | Session/token revocation state, key ownership, PAM grants, security hold |
| Audit | Evidence references, actor, verification result, exception owner and deadline |

**Data rule:** keep API tokens, secrets, passwords, MFA codes, and sensitive HR content out of tickets. If request/response logging is needed, redact data and keep only fields supporting investigation. Correlation IDs should be propagated from source through connectors to logging systems whenever possible.

### 5.2. Illustrative JML Event

~~~json
{
  "event_id": "iam-jml-example-0042",
  "event_type": "MOVER",
  "subject_id": "person-1042",
  "source_system": "HRIS",
  "source_version": 18,
  "effective_at": "2026-11-24T09:00:00+07:00",
  "attributes": {
    "department": "Finance",
    "job_code": "FIN_READER"
  },
  "approval_ref": "access-request-321",
  "correlation_id": "corr-example-042"
}
~~~

This is **mock** data. In actual deployments, the orchestrator must check version ordering, source of truth, event signature/trust, and authorization decisions before calling APIs.

## 6. SOP-PF02 — Classifying SCIM/API Responses

SCIM is a standardized API protocol for user/group management between supporting systems; not every application implements all operations or fields identically. For every failure, read the **structured response body, status code, request ID, and actual vendor capabilities**. The table below uses common HTTP interpretations; specific products may use proprietary error codes.

| Signal | Causes to Check | Handling |
|---|---|---|
| **400 Bad Request** | Schema-invalid payload, missing required field, wrong type, invalid filter/patch path | Check target schema/capabilities, fix mapping and validation; do not infinitely retry same payload |
| **401 Unauthorized** | Missing/expired connector token, broken auth config | Inspect credentials via admin channel, rotate via secret manager, retry once fixed |
| **403 Forbidden** | Missing API scope/role or blocked by target policy | Inspect connector permissions and approvals; grant only minimum needed scope |
| **404 Not Found** | User/group not found or wrong resource/endpoint | Check IDs, mapping, endpoint; verify actual state before creating/retrying |
| **409 Conflict** | Duplicate username, externalId/unique field; uniqueness constraint | Match immutable identity; do not auto-merge accounts by email |
| **412 Precondition Failed** | ETag/version changed between read and write | Re-read resource and version, compute diff, and retry safely |
| **422 Unprocessable Content** | Syntactically valid data failing app business rules, if API uses this code | Check specific validation/rules, fix source or request approval |
| **429 Too Many Requests** | API/tenant rate limit exceeded | Honor `Retry-After`, jittered backoff, and queue management |
| **5xx / 502 / 503 / 504** | Target service error or overload | Bounded retry; reconcile actual result before sending operations with duplication risk |
| **Timeout / connection reset** | No response received, unclear whether request was processed | Set `UNKNOWN` state, GET/readback at target before retrying |
| **2xx with drift** | Vendor accepted request, async processing, cache, bad mapping, out-of-band grants | Re-read actual state, inspect async jobs, and resolve effective access |
| **No request sent** | Stuck queue, dropped webhook, bad filter, stopped scheduler | Investigate event pipeline, checkpoints, and replay with versioning/idempotency |

Not every API/SCIM endpoint uses 422 or supports ETag/If-Match. **Do not infer capabilities from HTTP status alone**; verify documentation, response bodies, and declared controls of the application.

### 6.1. Understanding 2xx Statuses Accurately

- **201 Created:** resource may be created, yet additional roles or groups might not be granted yet; perform full readback.
- **200 OK / 204 No Content:** request processed per endpoint semantics, but does not prove effective access or caches have updated.
- **202 Accepted:** if the endpoint supports asynchronous processing, track the job/status until completion; never close the ticket at accepted.
- **SCIM PATCH / PUT / POST:** verify the exact user/group and desired attributes. Specifically, disabling an account differs from permanently deleting data; target behavior varies by provider.

### 6.2. Readback and Identity Matching

SCIM typically includes fields like target-assigned `id` and client-supplied `externalId` to link with the source identity. A timed-out create request might have created the user; immediately sending another POST risks creating duplicates. Query by managed mapping/identifier keys first, then decide whether to create, patch, or repair the link.

Never assume two accounts belong to one person solely because names, email addresses, or usernames match. For conflicts, verify identity proofing and mapping first, especially with email reuse, company transfers, rehires, or multi-tenant setups.

## 7. SOP-PF03 — Investigating Data, Policy, and Identity Mapping Errors

4xx errors and many "succeeded-but-wrong" errors originate from source data or mappings. The orchestrator must establish the **right subject and right desired state** before modifying target permissions.

1. **Validate source:** check whether HRIS/sponsor updated the correct JML type, required attributes, effective dates, and stable ID.
2. **Validate schema:** field names, types, valid values, unique constraints, timezones, Unicode normalization, and null/empty rules.
3. **Validate mapping:** how department/job code/location/employment type translate into RBAC roles/ABAC conditions; are mappings missing, overly broad, or expired?
4. **Validate approvals:** do sensitive permissions, privileges, exceptions, and SoD have proper approvals; do temporary permissions have expiration dates?
5. **Validate target identity:** are IdP object ID, SCIM `externalId`, target user ID, local accounts, and duplicate objects properly distinguished?
6. **Block erroneous processing:** missing/ambiguous identity, missing approval, SoD conflict, or invalid source state must transition to `BLOCKED`. Never "temporarily fix" by assigning an admin role or disabling validation.
7. **Fix at the data-owning source:** HR fixes personnel data; IAM fixes policies/mappings via change process; application owners fix target configs. Then replay the valid event version.

**Example:** a Mover switches from Support to Finance, yet HR sends `job_code = FIN-READ` while the mapping expects `FIN_READER`. The connector operates fine, but computing the new permissions fails. The fix is standardizing the mapping via the authorized owner, recomputing permissions, granting the approved `finance-reader`, and revoking invalid Support grants. Never "temporarily grant broad permissions" and forget about it.

## 8. SOP-PF04 — Handling Retries and Transient Integration Errors

Network errors, 429s, and 5xxs are common. Retries help if **state and event ordering are protected**; otherwise they risk duplicate accounts, overwriting newer permissions, or re-enabling Leavers.

### 8.1. Principles

| Rule | Reason |
|---|---|
| **Idempotency** | Re-running the same event creates no duplicate accounts or grants |
| **Check-before-retry** | Timeout does not confirm request failure; requires GET actual state |
| **Backoff + jitter** | Prevents request storms on overloaded targets; honor `Retry-After` on 429 |
| **Retry budget** | Halts infinite loops, creates escalation and DLQ/tickets |
| **Version guard** | Stale Mover events do not overwrite newer events or reactivate Leavers |
| **Target-level progress** | Avoids resending the entire workflow if one application is already VERIFIED |
| **Per-attempt audit** | Distinguishes requests, responses, actual state, and post-retry outcomes |
| **Least privilege** | Never grant broader connector permissions just to bypass transient errors |

### 8.2. When Not to Auto-Retry?

- **400/422 due to invalid payload:** requires schema/mapping or source data fixes.
- **403 due to missing approval/scope:** requires reviewing connector permissions; do not repeatedly retry with the same credentials.
- **409 due to identity conflict:** requires manual reconciliation and merge/link decisions per policy.
- **User already became a Leaver or has a security hold:** retrying old Joiner/Mover events may reopen access; must be blocked by version/state.
- **Request with unidentified target:** never create anew based solely on email or non-unique identifiers.

### 8.3. Sample Retry Flow

~~~text
process_target(event, target):
    validate_event_source_and_version(event)
    assert_authoritative_identity_mapping(event.subject_id, target)

    current = read_actual_state(target, event.subject_id)
    desired = compute_desired_state(event, policy, approvals)
    plan = diff(current, desired)

    if plan.is_empty:
        verify_effective_state(target, desired)
        mark_target_verified()
        return

    if not safe_to_apply(plan, event, latest_lifecycle_state):
        block_and_escalate()
        return

    result = apply_change_idempotently(target, plan)
    if result.is_timeout_or_unknown:
        mark_target_unknown()
        reconcile_before_retry()
    else if result.is_transient_error:
        schedule_bounded_retry_with_backoff()
    else if result.is_validation_or_policy_error:
        block_and_route_to_owner()
    else:
        verify_effective_state(target, desired)
        close_target_or_open_exception()
~~~

Pseudocode expresses only the decision flow. Real implementations must define concurrency locks per `subject_id + target`, deadlines, timeouts, lease mechanisms, event versioning, lifecycle invariants, and required verification actions.

## 9. SOP-PF05 — Reconciling Desired State with Actual State

**Reconciliation** is the core capability for detecting and fixing silent provisioning failures. Unlike merely checking connector logs, reconciliation asks: **does the application currently hold the exact right accounts, groups, roles, and effective access?**

### 9.1. Computing Desired State

Desired state is constructed from authoritative sources:

- Employment/contractor relationship, JML state, and effective dates.
- Baseline roles from **RBAC**, contextual conditions from **ABAC**.
- Special permissions approved by data owners/PAM, scope, and expiration.
- Separation of duties (SoD) rules, restriction lists, security holds.
- Revocation requirements during Mover/Leaver or temporary grant expiry.

### 9.2. Reading Actual State

Actual state must include at least: account enabled/disabled, SCIM user ID, group memberships, direct roles, inherited roles, local accounts, resource permissions outside the IdP, status of relevant sessions/tokens, and privileged grants. For apps lacking API support, application owners must provide verification evidence per procedure.

### 9.3. Classifying Drift

| Drift | Example | Risk Level and Action |
|---|---|---|
| **Missing account** | Joiner Active in IdP but app lacks user | Create/link with right identifier; check approvals and controlled retry |
| **Missing entitlement** | User has account but lacks approved group | Fix group/role mapping and verify access |
| **Excess entitlement** | Mover still holds admin in former unit | Prioritize revocation, check sessions and SoD |
| **Orphan account** | App account lacks valid subject/sponsor | Verify mapping then disable/revoke per workflow |
| **Stale deprovision** | Leaver disabled in IdP yet SaaS active | Prioritize blocking direct access paths and revoking tokens |
| **Unexpected reactivation** | Old connector sets active=true after Leaver | Event-ordering incident; block and fix version guard |
| **Data mismatch** | Wrong department causes ABAC to apply wrong access | Fix source mapping/attributes, re-verify effective access |

If an application reports "success" yet actual differs from desired, the target is **not VERIFIED**. Fixing drift also requires approval evidence and an accountable owner, especially for privileged permissions.

## 10. SOP-J01 — Provisioning Failure During Joiner

**Objective:** new personnel are verified, possess a unique identity, and receive least-privilege access at the right time.

### 10.1. Symptoms and Impact

- HR emitted the Joiner event, yet IdP lacks the user or the user is inactive past effective time.
- IdP has the user, yet SCIM has not created the SaaS account, or user was created without proper groups.
- SSO succeeds, yet the application returns "user not found" or missing permissions.
- Duplicate accounts created due to webhook/retry reruns.
- MFA enrollment incomplete or app receives wrong attributes causing role mapping failure.

### 10.2. Handling Procedure

1. Confirm the new hire is HR/sponsor verified, has reached their start date, and is authorized for account creation. Do not activate early due to urgent tickets.
2. Match subject ID → IdP ID → target/SCIM `externalId`; check whether duplicate or pending accounts exist.
3. Isolate failure at source, IdP, SCIM, policy, or application step; review status and error details per target.
4. For data errors, fix attributes or mappings at the source of truth; for retryable errors, rerun per target at the proper version.
5. Assign **minimum RBAC roles** and valid **ABAC** conditions; sensitive permissions need approval—never grant admin "so the user can get in."
6. Verify SSO/MFA and actual entitlements at the application. Never use one successful IdP sign-in to declare the entire Joiner complete.
7. Close the ticket once mandatory apps are VERIFIED; if non-critical apps remain failed, log an exception with owner and deadline per policy.

**Example:** a Support employee is created in the IdP, yet SaaS ticketing returns 409 due to an account colliding on a former employee's email. The operator must not overwrite an arbitrary account by email; instead match `externalId`/immutable ID, verify ownership of the old account, apply rehire policy or create/link appropriately, and verify the new hire's role.

## 11. SOP-M01 — Provisioning Failure During Mover

**Objective:** new approved permissions are granted and invalid old permissions are revoked on time.

### 11.1. Commonly Missed Risks

If a workflow only **adds** roles for the new department yet fails at **removing** old roles, the user holds two permission sets simultaneously. This is **residual access**, which can create SoD conflicts or out-of-duty data exposure. Thus, Mover is both a provisioning and a deprovisioning event.

### 11.2. Handling Steps

1. Snapshot current permissions at IdP and apps, including direct grants, nested groups, special privileges, and approved grants.
2. Confirm the **latest** Mover event, effective date, old/new roles, desired state, and special permission approvals.
3. Compute the **delta** between old/new: keep, remove, add; check SoD and temporary permissions.
4. Inspect individually failed targets: group removal failure, role mapping error, un-updated claims, stale tokens/sessions, or API timeouts.
5. Prioritize revoking risky old grants per policy; allow dual-role transition periods only with owner approval, time bounds, and monitoring.
6. Grant approved new permissions via idempotent workflows; update erroneous policies/attributes at the source rather than issuing uncontrolled manual grants.
7. Verify actual roles and active sessions/tokens. If apps cache entitlements, wait for propagation or revoke/refresh sessions as needed.
8. Record both the **grant delta** and **revocation delta**. Do not close the ticket while old roles are not VERIFIED revoked.

### 11.3. Practical Example

| Scope | Before Transfer | Desired After Transfer | Detected Failure |
|---|---|---|---|
| IdP group | `support-base` | `finance-base` | Adding new group succeeded |
| Ticketing | `support-editor` | No remaining Support permissions | Connector role removal returned 503 |
| Finance app | No access | Approved `finance-reader` | SCIM grant succeeded |
| Session/token | Old session holds Support claims | Unable to use old Support permissions | Session not refreshed |

This case is **not Mover-complete** even though the Finance app works. IAM must fix the ticketing revocation error, handle old sessions if required, and reconcile effective access in both apps.

## 12. SOP-L01 — Deprovisioning Failure During Leaver

**Objective:** promptly block all invalid access paths, revoke sessions/keys/permissions, and prove state at each relevant application. This typically carries higher risk than Joiner missing-permission errors.

### 12.1. Danger Signals

- HR reports Terminated yet IdP, VPN, PAM, or apps remain enabled.
- SCIM disable user returns 401/403/429 or target unreachable.
- IdP is disabled yet SaaS still allows local login, old sessions, or API tokens.
- Non-SSO roles/grants remain: cloud IAM, app groups, SSH keys, repository access.
- An old Joiner/Mover job retries after Leaver and unexpectedly re-enables the account.

### 12.2. Reference Response Order

1. **Validate Leaver command:** exact subject ID, authoritative source, effective time, urgent vs scheduled.
2. **Prioritize blocking entry points:** disable or block sign-in at IdP, VPN, PAM, and organization-managed central access points. For urgent Leavers, do not wait for SaaS SCIM recovery before blocking other paths.
3. **Revoke independent access paths:** revoke sessions/refresh tokens where supported, API tokens, personal access tokens, SSH keys, admin rights, and local accounts per inventory. Locking SSO does not automatically end application sessions.
4. **Handle failed SCIM/API targets:** retain `PENDING_REVOKE` or `EXCEPTION_OPEN`, perform bounded retries. If a critical app remains accessible, trigger an approved manual disablement path with the app owner/SOC.
5. **Enforce event ordering:** all old jobs must check the latest lifecycle state and must never write `active=true` after Terminated.
6. **Reconcile actual state:** verify inactive account, invalid roles/grants removed, tokens/sessions handled, local accounts, and non-SCIM systems.
7. **Hand over data per policy:** transfer document, workflow, or data ownership via authorized delegation; do not keep a Leaver account active just for handover.
8. **Log audit and exceptions:** every failed app needs an owner, remediation deadline, and risk mitigation; never record "Leaver fully offboarded" without sufficient evidence.

### 12.3. SCIM Disable PATCH Example

~~~http
PATCH /scim/v2/Users/target-user-84 HTTP/1.1
Authorization: Bearer [REDACTED]
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "replace",
      "path": "active",
      "value": false
    }
  ]
}
~~~

This example **illustrates SCIM 2.0 structure**, not an instruction to send directly to a live system. The `active` field reflects user state on the SCIM resource, while whether an app terminates live sessions, clears tokens, or handles inherited permissions **depends on the vendor**. Verify separately at the target.

### 12.4. Do Not Conflate Disable, Delete, and Retain

- **Disable/deactivate:** halts access capability, typically keeping the account to preserve history.
- **Revoke grants/tokens:** removes active permissions and access paths, which may require separate execution from disablement.
- **Delete/erase:** deletes resources/data under retention, legal, and privacy policies; do not apply by default immediately upon Leaver.

Do not use DELETE indiscriminately as a workaround for 409 or deprovisioning without understanding storage consequences and application dependencies.

## 13. SOP-X01 — Service Accounts and Workload Identities

Non-human accounts also have a provisioning lifecycle: create identity, grant roles/trust, establish secrets/certificates, rotate, transfer owners, and revoke. Failures can break production jobs or leave secrets/permissions exposed too long.

1. Identify **technical and business owners**, purpose, dependent systems, environments, permission scope, and deadlines.
2. Separate workload accounts from personal employee accounts; never attach personal admin privileges to run scripts.
3. For creation or update errors, inspect trust relationships, service principals, cloud IAM permissions, vault secret versions, resource names, and quotas.
4. When rotating secrets/certificates, update every workload instance per change plans, avoiding accidentally invalidating active versions before apps are ready.
5. When an owner leaves, transfer ownership and re-review grants/credentials; simultaneously revoke all personal access paths of the Leaver. Never delete a production service account solely because its creator left.
6. When a workload is retired, verify zero dependencies remain, then disable identities, trusts, roles, secrets, keys, and target permissions; record evidence.
7. Prefer **managed identities** or **workload federation / short-lived credentials** when platform-supported to reduce static key risks.

**Example:** a CI/CD deployer returns 403 after rotating connector credentials. Do not immediately escalate to admin scope; inspect required actions, service principal policy, secret version, and approved permissions. After fixing, test the minimal action in the proper environment and reconcile audits.

## 14. Safe Recovery When Multi-Step Workflows Partially Succeed

IAM workflows rarely have distributed ACID transactions across IdPs, SaaS apps, and cloud IAM. Hence a model of **partial success** and risk-aware **compensating actions** is needed.

### 14.1. Why Not Always Rollback?

- For **Joiner**, creating Account A succeeded while B failed: keep Account A at approved permissions, block activation per policy, or place in pending; no need to immediately delete A.
- For **Mover**, old permissions were removed while new ones failed: may cause disruption, yet blindly re-granting sensitive old permissions risks SoD violations.
- For **Leaver**, IdP locked while SaaS SCIM failed: **never rollback the IdP lock** just to make states look "consistent." Keep blocking other entry points and remediate the failing app.

Therefore, the strategy should be **roll forward to a valid desired state** or **owner-approved** compensating actions. Never establish rules that automatically undo all changes when one target fails.

### 14.2. Multi-Target Processing Diagram

~~~mermaid
flowchart TD
    A[Valid JML Event] --> B[Compute desired state and delta]
    B --> C[Send commands to each target]
    C --> D{Target response}
    D -->|Success| E[Readback actual state]
    D -->|Timeout| F[Unknown: query state before retry]
    D -->|Transient| G[Backoff and bounded retry]
    D -->|Permanent / Policy| H[Blocked, fix source and approval]
    E --> I{Actual = desired?}
    I -->|Yes| J[Target VERIFIED]
    I -->|No| K[Drift ticket / reconcile]
    F --> E
    G --> C
    H --> K
    K --> B
    J --> L{All mandatory targets verified?}
    L -->|Yes| M[Close event + audit]
    L -->|Not yet| N[Keep open, owner + deadline + monitoring]
~~~

This diagram is conceptual logic. For Leavers, **do not** wait until the final step across all targets before blocking critical access paths.

## 15. Technical Mechanisms to Prevent Repeat Failures

### 15.1. Event Versioning and Ordering

Events may arrive duplicated or out of order. Processing must record `source_version` or a clearly defined sequence, check latest state, and maintain a **fence** so an older Mover cannot overwrite a newer Leaver. Do not rely solely on client-asserted timestamps without an ordering guarantee.

### 15.2. Idempotency and Unique Mapping

Use `event_id` to prevent duplicate processing and `subject_id`/`externalId` to match identities. Before resending POST create after a timeout, GET/search by normalized keys; before PATCH, read the resource/version if required. Avoid infinite "create user" retries that spawn duplicate accounts or stacked grants.

### 15.3. Queues, Dead-Letter Queues, and Backpressure

When target apps rate-limit APIs, bound concurrent workers per tenant, prioritize sensitive Leavers per policy, honor `Retry-After`, and apply jittered backoff. Events exceeding the retry budget move to a **dead-letter queue (DLQ)** with owner alerts and deadlines; never let a DLQ become a graveyard.

### 15.4. Periodic and Event-Driven Reconciliation

Combine event-driven provisioning with scheduled reconciliation, especially in systems allowing admins to edit permissions locally. Run reconciliation after role catalog updates, connector recoveries, SCIM outages, and Leaver events. For apps lacking API read support, require manual confirmation checklists and accountable owners.

### 15.5. Protecting Connector Credentials

SCIM/API connector credentials often carry administrative power over many users. Store them in a vault, enforce least privilege, run controlled rotations, monitor logins, and keep secrets out of logs. Handle 401/403 errors via owners and change management; never use an operator's personal token as a long-term fix.

### 15.6. Rate Limits, Timeouts, and Circuit Breakers

Limit requests per target/tenant, enforce explicit timeouts, temporarily trip non-urgent flows when targets destabilize, and maintain ordered recovery queues. For Leavers, ensure alternate access-blocking channels through owners or IAM/SOC per policy when targets are unresponsive.

## 16. Runbook Templates by Priority Level

Levels below are illustrative only; organizations must define their own SLAs/SLOs based on data classification, platforms, and risk.

| Reference Level | Scenario | Handling Direction |
|---|---|---|
| **P0** | Urgent Leaver still accesses critical resources; old job reactivates departed user | Block entry points, escalate IAM/SOC, verify independently, and track all targets |
| **P1** | Leaver deprovision failed at key app; Mover retains old admin violating SoD | Revoke via controlled alternate path, owner resolves immediately per SLA |
| **P2** | Joiner missing default app permissions disrupting work | Fix data/connector, verified retry, update ticket |
| **P3** | Low-sensitivity drift detected in review with no impact | Schedule reconciliation, revoke, and confirm by deadline |

### Incident-Time Operations Checklist

1. **Detect:** identify failed event and target, JML type, affected users/apps.
2. **Triage:** assess residual access, SoD, privileges, and actual reachability.
3. **Contain:** for Leaver or excess rights, immediately block controllable entry paths.
4. **Diagnose:** inspect source/approvals, connector logs, request IDs, API responses, and actual state.
5. **Repair:** fix source/mapping/policy/credentials, run idempotent retry, or use approved manual paths.
6. **Verify:** reconcile accounts/roles/grants and relevant sessions/tokens at each target.
7. **Close:** complete audit; any remaining exceptions have owners, risk levels, deadlines, and compensating controls.

## 17. Audit, Metrics, and Incident Closure Criteria

### 17.1. Operational Metrics

| Metric | Meaning and Usage |
|---|---|
| **Provisioning success rate** | Ratio of targets reaching VERIFIED, split by Joiner/Mover/Leaver |
| **Time to verified provisioning** | Latency from effective time until all mandatory targets verify |
| **Deprovisioning latency** | Latency from Leaver effective time until access paths are blocked and confirmed |
| **Unknown/partial-success count** | Number of lost-response or partially succeeded jobs needing reconciliation |
| **Retry backlog / DLQ age** | Events awaiting recovery and wait duration |
| **Drift count/age** | Permissions where actual differs from desired and residual age, segmented by sensitivity |
| **Orphan account count** | Accounts lacking authoritative subject/sponsor links |
| **Unauthorized privilege regrant** | Permissions wrongly re-granted due to retries/event ordering |
| **Manual exception closure** | Manual tasks verified at the target, not merely marked done |

When measuring SLAs, distinguish event emission time, `effective_at`, and target verification time; never count a `200 OK` as completion. For multi-system Leaver events, measure time to **block critical entry paths** separately from time to **revoke all permissions** to expose gap risk.

### 17.2. Minimum Audit Record

~~~yaml
ticket_id: IAM-PROVISION-EXAMPLE-402
event_id: iam-jml-example-0042
event_type: MOVER
subject_id: person-1042
source_system: HRIS
source_version: 18
effective_at: "2026-11-24T09:00:00+07:00"
correlation_id: corr-example-042
approval_refs:
  - access-request-321
policy_version: iam-policy-v12
desired_snapshot_ref: desired-state-402
actual_before_ref: actual-before-402
targets:
  - system: finance-app
    operation: grant-finance-reader
    api_result: APPLIED
    verification: VERIFIED
    evidence_ref: app-event-1901
  - system: support-app
    operation: revoke-support-role
    api_result: RETRIED
    verification: VERIFIED
    evidence_ref: app-event-1902
actual_after_ref: actual-after-402
exceptions: []
completed_at: "2026-11-24T09:07:00+07:00"
~~~

The sample above is **mock data** and contains no secrets. In operations, evidence must trace from events and approvals to per-target actions, responses, readbacks, effective access, and exceptions. Enforce log viewing permissions, personal data protection, and retention per organizational rules.

### 17.3. Acceptance Criteria

| Question | Joiner | Mover | Leaver |
|---|:---:|:---:|:---:|
| Subject, source, version, and time accurately identified? | ✓ | ✓ | ✓ |
| Necessary RBAC/ABAC policies and approvals applied? | ✓ | ✓ | Per scope |
| IdP/SCIM accounts in desired state? | ✓ | ✓ | ✓ |
| Newly granted permissions verified at target? | ✓ | ✓ | N/A |
| Invalid old permissions removed? | As applicable | ✓ | ✓ |
| Direct rights, inherited roles, and local grants reconciled? | ✓ | ✓ | ✓ |
| Tokens/sessions/secrets/PAM handled where needed? | Per policy | Per risk | ✓ |
| Every mandatory target has VERIFIED evidence? | ✓ | ✓ | ✓ |
| Open exceptions have owner, deadline, and controls? | ✓ | ✓ | ✓ |

## 18. Practice Scenarios

### Scenario A — Joiner SCIM POST Timeout

HR confirms a Joiner and the IdP creates the account successfully. The connector sends a POST user request to a SaaS app and times out. Unclear whether SaaS created the user.

**Approach:** mark target `UNKNOWN`; query the app by managed mapping/persistent ID. If the exact user exists, verify groups/roles and move to VERIFY. If absent, retry idempotently. If email collides with someone else, stop to verify identity mapping. Never repeatedly POST new requests creating duplicate users.

### Scenario B — Mover Finance Grant Succeeded, Support Removal Failed

The Finance app returns 200; the Support app returns 503 during role revocation. The user moved to Finance yet can still view Support data.

**Approach:** treat Mover as not VERIFIED, prioritize reducing residual access, perform bounded revoke retries, and use owner-approved removal paths when needed; inspect stale sessions/tokens and actual access. Do not rollback approved Finance permissions just to make the event look "consistent."

### Scenario C — Leaver SCIM 429 With Local Token

A contractor's contract ends. SCIM returns 429 on SaaS disablement, while the app still accepts a contractor-created API token.

**Approach:** block IdP/VPN/PAM and revoke the token directly in SaaS via authorized admin channels; mark target pending revocation, retry per `Retry-After`, verify inactive account and rejected token. Report full exceptions to IAM/SOC; never mark offboarding done while the token works.

### Scenario D — Stale Mover Event Re-Enables Leaver

HR emitted Mover version 17 followed by Leaver version 18. The connector failed and retried event 17 after processing version 18, accidentally setting the user active.

**Approach:** immediately block access, inspect logs, and fix the version guard/ordering so stale events cannot apply over Terminated states. Reconcile all reactivated grants and inspect similar accounts before closing the incident.

### Scenario E — Service Account Loses Permissions After Rotation

Connector credentials just rotated; the cloud IAM provisioning job returns 403. The app owner suggests running it with a personal admin account.

**Approach:** reject approaches that lose accountability and arbitrarily escalate privileges; check service identity, secret version, scope, and permissions per policy; fix credentials or minimum approved roles. Then retry and verify target state using an owned service identity.

## 19. Operational Principles to Remember

1. **Provisioning failure is a gap between desired state and actual state**, covering both missing and excessive permissions.
2. **A successful API response does not prove accurate effective access**; always read back and verify at target applications.
3. **JML dictates priority order:** Joiners usually lack permissions, Movers must both grant new and revoke old, and Leavers must block access and eliminate residual rights.
4. **Retries must be idempotent and version-guarded:** timeouts mean unknown state, and stale events must never reactivate departed personnel.
5. **Fix at the right authoritative source:** HR fixes personnel state, IAM fixes policies/mappings, and application owners handle target accounts/permissions per approvals.
6. **Privileged access and service accounts require dedicated owners:** protect connector secrets, PAM, API tokens, and local non-SSO permissions.
7. **Close incidents with evidence:** trace events, decisions, operations, verification results, and any open exceptions.

An effective provisioning failure workflow ensures IAM not only "pushes" grant/revoke commands, but **proves the system reached an access state matching the current identity lifecycle**. This protects legitimate users during Joiner/Mover transitions and minimizes residual access exposure during Leavers.
