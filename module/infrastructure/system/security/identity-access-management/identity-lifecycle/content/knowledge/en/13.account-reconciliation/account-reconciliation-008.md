# Automated Drift Remediation in Account Reconciliation

## 1. What Is Automated Drift Remediation?

**Automated drift remediation** is the process by which an IAM system detects that an account state or access permission at a target application **differs from the authorized state under current data sources and policies**, and then automatically executes **a controlled change** to bring the system back to its desired state.

In **Account reconciliation**, three activities must be distinguished:

1. **Collecting actual state (observed state):** reading accounts, groups, roles, activation statuses, and entitlements across IdPs, apps, and infrastructure.
2. **Detecting discrepancies (drift detection):** comparing observed state against **desired state** computed from HRIS, project data, contracts, RBAC/ABAC, approvals, and unexpired exceptions.
3. **Remediating drift (remediation):** deciding to **auto-fix, require approval, or route for investigation**; dispatching operations, reading back state, and storing evidence.

For example, HRIS confirms an employee left, IAM sets the target state to `DISABLED`, yet a SaaS app still reports the account as `ACTIVE`. This is a critical discrepancy. If IAM is confident the right person is mapped and policy permits, the orchestrator can automatically issue the account disable command, then verify the result.

Conversely, if an unknown account appears unlinked to any HRIS identity, **do not auto-delete** simply because no record was found. It might be a service account, break-glass account, customer, contractor managed elsewhere, or a mapping bug. Identify the owning source before acting.

**The goal is not making every field identical**, but ensuring effective access aligns with **valid business justification**, with least-privilege controls and auditability.

## 2. Relationship Between Reconciliation, Provisioning, and Joiner–Mover–Leaver

**Provisioning** attempts to execute changes when business events occur. **Reconciliation** re-inspects actual state, catching missed events, failed syncs, or direct admin permission edits. **Automated drift remediation** closes the feedback loop with a policy-approved corrective action.

| Context | Desired state | Possible discrepancies detected | Potentially appropriate action |
|---|---|---|---|
| **Joiner** | Eligible new hire has account and baseline rights | App lacks account/groups due to failed provisioning | Create or grant approved rights if still eligible |
| **Mover** | Roles and data scope reflect new duties | Old project groups remain, new role absent | Revoke old access; grant new access only after approvals |
| **Leaver** | No access paths contradicting ended relationship | IdP locked yet SaaS remains active | Prioritize locking account, revoking access, and verifying |
| **Access review** | Only recertified entitlements remain active | Expired exception still assigned | Revoke if policy permits, or route to owner |
| **Service account** | Workload has valid owner, purpose, rights, credentials | Bot holds unneeded privileged group | Review owning source; controlled revocation per service impact |

An event processed successfully in a queue **does not prove** target state is right. Conversely, reconciliation can fix drift **even without a new JML event**, such as when an app admin manually adds a user to an over-privileged group.

**Automated drift remediation must not bypass approval workflows.** If policy requires data-owner approval for a permission, reconciliation cannot auto-grant it merely to eliminate a gap.

## 3. Desired State, Observed State, and Authoritative Sources

To auto-fix safely, IAM must know **who manages which attribute** and where trustworthy data resides.

| Data | Common authoritative source | Usage |
|---|---|---|
| Employee status, departure date | HRIS/HCM | Determines Joiner/Leaver, eligibility for active account |
| Contractor contract status | VMS, contract, or approved sponsor | Determines guest/partner rights and expiration date |
| Org unit, position, assignment | HRIS or official assignment system | Computes baseline roles, role-based data scope |
| Approved special access | IGA / access request system | Adds time-bound entitlements beyond baseline roles |
| SoD and access policies | Policy engine / governance | Blocks prohibited permission combinations or conditions |
| Actual accounts/groups/roles | IdP, directory, SaaS, target apps | Observes granted permissions and applied statuses |
| Workload ownership | Service catalog, CMDB, workload platform | Determines service account lifecycle |
| Sessions, tokens, credentials | IdP, PAM, and relevant apps | Evaluates still-active access paths |

**Source of truth is per attribute and subject type**, not necessarily one single system. HRIS can confirm an employee departed, yet lacks the full list of internal SaaS roles. The SaaS application is where that effective access must be **observed**.

### 3.1. Defining Desired State

A conceptual model:

```text
desired_access(identity, target, time) =
    baseline_from_active_relationships
  + approved_role_entitlements
  + valid_time_limited_exceptions
  - explicitly_forbidden_entitlements

desired_account_state =
    active only if authoritative_relationship_is_valid
    and required_identity_controls_are_satisfied
    and security_policy_allows_activation
```

This is **pseudocode**, not a complete algebraic formula for every system. One person with multiple valid relationships may need to retain partial access; deny policies, nested groups, ABAC scopes, and privileged accounts make real computations more complex than set union/difference.

### 3.2. Defining Observed State

**Observed state** may comprise:

- Whether the account exists and is `ACTIVE`, `DISABLED`, or a provider-specific state.
- Which groups the user belongs to, directly and indirectly if supported.
- Roles, permissions, and direct grants inside the app.
- Permissions derived from attributes and ABAC.
- Live sessions, refresh tokens, API tokens, SSH keys, or independent credentials where observable.
- Last read timestamp, API consistency, and sync latency.

Reading back group lists from the IdP is **insufficient** to conclude all apps updated. An app may store local roles, cache SSO claims, or lag on SCIM updates.

### 3.3. A Discrepancy Is Not Always a Violation

For instance, a target system holds `project_reader` beyond baseline roles. If that permission was granted via an **approved, unexpired exception**, auto-removing it is wrong. Thus, check **provenance**, business justification, owner, approvals, effective dates, and revocation conditions.

## 4. Classifying Discrepancies to Choose Actions

Never apply a blanket rule of "extra -> delete, missing -> add" across all of IAM.

| Discrepancy type | Example | Typically appropriate handling |
|---|---|---|
| **Missing account** | Eligible Joiner lacks app account | Auto-create if proofed and approved; prevent duplicates |
| **Unexpected active account** | Effective Leaver yet SaaS remains active | High-priority lock if mapping and source are certain |
| **Missing baseline group** | Active employee lacks common tool group | May auto-add per standard policy |
| **Excess group membership** | Mover still in old project group | Auto-remove if unjustified and mapping is certain |
| **Unexpected privileged role** | Account assigned admin outside workflow | Isolate/revoke per emergency policy or Security review |
| **Out-of-governance direct grant** | App has manually granted role, IGA lacks provenance | Flag exception; verify owner before editing if unsure |
| **Wrong attributes** | App department differs from HRIS | Update HRIS-owned attributes, check permission impact |
| **Duplicate accounts** | Two accounts map to one worker ID | Investigate relationships; do not auto-merge/delete unverified |
| **Orphan account** | No business subject found | Check contractors, service accounts, guests, non-HRIS sources |
| **Stale session/token** | Role removed yet old token still grants access | Revoke session/token if supported; log residual risk |

Classification outcomes can be grouped into:

- **Auto-remediate:** sufficient evidence, policy-authorized action, verifiable.
- **Approval required:** needs data owner, manager, or security sign-off.
- **Manual investigation:** conflicting data, insufficient info, or hazardous impact.
- **Observe only:** lacks execution authority or within acceptable sync window.
- **No action:** difference is purely representational while effective access is already accurate.

## 5. Prerequisites for Safe Auto-Remediation

An orchestrator should auto-fix only after passing these **guardrails**:

1. **Right subject:** firmly identify identity ID, account ID, tenant, and target app; never match solely by display email.
2. **Trusted sources:** HR/contract status and active policies are valid, without missing mandatory fields.
3. **Fresh data:** do not rely on stale snapshots, superseded events, or reads prior to sync delay.
4. **Clear governance authority:** the system knows who owns the group, role, or attribute; never overwrite resources managed by another system.
5. **Policy-approved action:** only changes in the auto-fix catalog; sensitive rights may need separate approval.
6. **Bounded blast radius:** target only the specific account/membership; never delete shared groups or alter multi-user policies.
7. **Error-handling strategy:** idempotency, concurrency checks, bounded retries, and investigation paths for unclear outcomes.
8. **Readback capability:** API supports it or an independent verification mechanism exists within scope.
9. **Auditing:** record diffs, decision rationale, request IDs, policy versions, and outcome evidence.
10. **Circuit breaker:** auto-halt when observing anomalous spikes, faulty source data, or surging change counts.

**If clear subject identification or permission ownership is missing, halt auto-remediation.** The broader the automation rights, the stricter the pre-execution controls must be.

## 6. End-to-End Automated Drift Remediation Flow

General workflow:

1. **Collect snapshots:** read identity state from authoritative sources and account/entitlement state at targets.
2. **Normalize:** map user IDs, group IDs, roles, tenants, account types, and effective dates into a common model.
3. **Compute desired state:** apply RBAC/ABAC, JML events, approved exceptions, deny policies, and time constraints.
4. **Detect drift:** identify meaningful discrepancies, separating access drift from display differences.
5. **Safety evaluation:** check sources, freshness, mapping certainty, SoD conflicts, impact, and auto-fix eligibility.
6. **Minimal plan:** select targeted actions, avoiding editing more than necessary.
7. **Execute:** dispatch operations via appropriate connectors/APIs, monitoring async outcomes or errors.
8. **Verify:** read back state after an appropriate lag and compare against **current** desired state.
9. **Record or escalate:** `VERIFIED` when target reached; `RETRY_PENDING`, `APPROVAL_REQUIRED`, or `MANUAL_REVIEW` when grounds are insufficient.
10. **Periodic reconciliation:** continually catch re-added rights, sync errors, or newly unmanaged accounts.

```mermaid
flowchart TD
    SRC["HRIS / contracts / IGA / policies"] --> DES["Compute desired state"]
    OBS["IdP / SaaS / PAM: read observed state"] --> DIFF["Compare and classify drift"]
    DES --> DIFF
    DIFF --> SAME{"Access-impacting drift?"}
    SAME -->|No| END["Record no remediation needed"]
    SAME -->|Yes| GUARD["Check owner, source, version, scope, approval"]
    GUARD --> SAFE{"Auto-fix eligible?"}
    SAFE -->|No / unclear| REVIEW["Approval or owned investigation"]
    SAFE -->|Yes| PLAN["Plan minimal, idempotent change"]
    PLAN --> EXEC["SCIM / API / connector executes"]
    EXEC --> VERIFY["Readback and re-reconcile"]
    VERIFY --> MATCH{"Observed matches current desired?"}
    MATCH -->|Yes| AUDIT["VERIFIED + audit evidence"]
    MATCH -->|No / unclear| RETRY["Bounded retry or escalation"]
    RETRY --> GUARD
```

**Re-checking current desired state** at the end is mandatory because HRIS or policies may change **while** the system is remediating drift.

## 7. Comparing Desired vs. Actual

At a simple level, assume each account has an explicit entitlement set:

- `D`: desired permission set after policy evaluation.
- `A`: effective permission set at the application.
- `Missing = D - A`: permissions potentially needing grant.
- `Excess = A - D`: permissions potentially needing revocation.

Example:

```text
D = {employee_portal, finance_reader}
A = {employee_portal, sales_reader, export_sensitive}

Missing = {finance_reader}
Excess  = {sales_reader, export_sensitive}
```

If HR confirmed the user transferred Sales → Finance with no unexpired exceptions, `sales_reader` and `export_sensitive` are likely residual access. Yet `finance_reader` **may only be auto-granted** when role mapping and approvals satisfy conditions.

### 7.1. Why Not Compare Permission Name Strings Alone?

Two systems may name the same entitlement differently, or the same group name may carry different scopes across tenants. Map using **stable IDs**, source systems, rule versions, and resource scopes.

Some permissions are **dynamically conditional**: role `report_reader` might permit reading reports of the current department via ABAC. Reconciling only the `report_reader` group without checking `department_id` can miss wrong data scopes.

### 7.2. Desired State May Be Incomplete

If a project team or exception system fails to sync, set `D` may omit validly approved rights. Then `A - D` can flag false drift. Verify **source data completeness** before auto-revoking.

Conversely, failing to fetch all app groups can cause `A` to miss actual permissions. Never treat "API returned no permission" as proof the permission does not exist.

## 8. Auto-Fix Decision Policies

A system can define an **allowed automated action catalog** by drift type and risk.

| Action | When to automate? | When to stop / route for approval? |
|---|---|---|
| **Update HR-owned attributes** | Reliable mapping, no conflict, fresh source | Broad-impact changes, fields owned by another party |
| **Grant baseline groups** | Active Joiner, proofing/approval met, group in baseline | Missing source, inactive user, privileged groups |
| **Remove expired project groups** | Assignment ended, no other basis, right group ID | Multiple unreconciled assignments, special shared-ownership groups |
| **Disable Leaver account** | Effective Leaver, certain account mapping, policy requires | Unclear account identity or another valid relationship remains |
| **Revoke out-of-policy privileged role** | Pre-approved emergency security playbook and verified subject | Validly activated break-glass or insufficient evidence |
| **Delete account** | Data workflow permits, retention and controls completed | Data, ownership, legal hold, or shared systems unassessed |
| **Fix direct permission exceptions** | Exception has clear provenance and expiry, policy allows auto-expire | Missing provenance or disputed approvals |
| **Orphan accounts** | Confirmed source/owner and policy defines handling | Owner unfound or potentially a workload/guest |

**Stopping auto-fix does not mean ignoring the discrepancy.** Uncertain cases need tickets, owners, deadlines, and compensating controls if risk is high.

### 8.1. Illustrative Rule Example

```yaml
rule_id: disable-leaver-account
version: 3
trigger: ACCOUNT_ACTIVE_WHEN_LEAVER
auto_remediate: true
guards:
  authoritative_status: TERMINATED
  effective_at_reached: true
  target_identity_mapping: VERIFIED
  other_active_relationships: NONE
  account_ownership: IAM_MANAGED
action:
  type: ENSURE_ACCOUNT_DISABLED
verify:
  field: active
  expected: false
on_uncertain_mapping: MANUAL_REVIEW
on_failure: RETRY_AND_ESCALATE
```

This is a **conceptual configuration**, not a specific IAM product specification. The `other_active_relationships` field serves as a reminder that ending one contract does not always mean the **entire identity** must be disabled.

### 8.2. Bulk-Change Protection Thresholds

One mapping bug can falsely flag thousands of accounts. Before executing large batches, include:

- **Dry-run / preview:** report projected counts and types of permission changes.
- **Scale limits:** change caps per tenant, organization, or time window.
- **Canary:** test a small subset and inspect readback results, where suitable.
- **Kill switch:** halt auto-fix flows upon anomalous drift counts, missing HR data, or widespread connector errors.
- **Four-eyes approval:** dual sign-off for broad/high-risk operations.
- **Recovery plan:** know which operations can be safely reversed and which cannot.

Do not equate API-level success of a bulk change with business-level safety.

## 9. Remediating Drift Across IdP, SSO, SCIM, and Applications

### 9.1. IdP and Directories

IdPs/directories typically manage **accounts, authentication status, groups, and attributes**. Auto-fix can remediate:

- Leaver accounts remaining `ACTIVE`.
- Transferred employees remaining in old role groups.
- Directory org attributes differing from authoritative HR sources.
- Unjustified static group memberships.

Understand **static**, **dynamic**, and **nested** groups. With dynamic groups, removing a user directly may fail or be re-added automatically by a rule. Fix the source attribute or properly owned policy, then verify the result.

### 9.2. SCIM Provisioning

**SCIM (System for Cross-domain Identity Management)** typically supports managing users and groups in applications. For a verified Leaver account, an illustrative action setting `active=false`:

```http
PATCH /scim/v2/Users/target-user-1042 HTTP/1.1
Host: scim.example.org
Authorization: Bearer <redacted>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
```

Example only; verify the right **target user ID, tenant, and provider capabilities**. An API may return `2xx` before state fully propagates.

**SCIM does not guarantee revoking all sessions or tokens.** Moreover, applications may have internally assigned roles unmanaged via SCIM. Reconciliation must verify entitlements and access paths per the app's actual capabilities.

### 9.3. SSO and Federation

In SAML/OIDC, applications may receive group or role claims from the IdP at sign-in. After updating groups, **old assertions/tokens or session caches** may keep reflecting prior permissions. Combine:

- Blocking new authentication at the IdP on Leaver.
- Logout/revocation, introspection, or access-time policy checks where supported.
- Syncing and reconciling internal application roles.
- Evaluating token and session lag by risk.

**Auto-fixing "groups right at the IdP" does not mean "effective access fixed at the app."**

## 10. Auto-Remediation Orchestrator Pseudocode

A **desired-state controller** model can follow this logic:

```text
function reconcile_identity(identity_id, target_id):
    source = read_authoritative_identity_and_relationships(identity_id)
    if source.missing_or_inconsistent:
        create_manual_review("SOURCE_NOT_TRUSTWORTHY")
        return

    target = resolve_target_account_by_stable_ids(identity_id, target_id)
    if target.ambiguous_or_wrong_tenant:
        create_manual_review("UNSAFE_ACCOUNT_MAPPING")
        return

    desired = compute_desired_state(
        source,
        approved_exceptions(),
        current_policy_version()
    )

    observed = read_target_state(target)
    if observed.stale_or_incomplete:
        schedule_recheck()
        return

    drift = compare_effective_access(desired, observed)
    if drift.is_empty:
        record_no_action()
        return

    plan = classify_and_plan_minimal_changes(drift)

    for action in plan:
        if not passes_auto_remediation_guards(action, source, target):
            create_approval_or_investigation(action)
            continue

        if source.version != read_current_source_version(identity_id):
            mark_superseded(action)
            schedule_reconciliation()
            continue

        execute_idempotently(action, stable_operation_id(action))
        verify_after_consistency_window(action)

    latest_desired = compute_desired_state(read_authoritative_state(identity_id))
    latest_observed = read_target_state(target)
    record_verified_or_open_exception(latest_desired, latest_observed)
```

This is **pseudocode**; production code must address multi-worker concurrency, connector retries, rate limits, approval policies, eventual consistency, and target-specific behaviors.

### 10.1. Why Check the Source Version Twice?

Suppose IAM reads that an employee is in Sales, then HRIS moves them to Finance right before auto-fix grants Sales access. Without checking **source version** before executing, the orchestrator could **re-grant old access**.

Worse, an old Joiner task might run after a Leaver took effect. Stale grant actions must be marked `SUPERSEDED`; the workflow must prioritize the newest state and inspect previously created accounts.

### 10.2. Idempotency and Timeout Handling

`ENSURE_ACCOUNT_DISABLED` suits idempotent thinking: even if retried, the desired state remains disabled. Yet a request may time out **after the target already applied it**. Read back the target before retrying rather than blindly issuing actions with side effects.

With `POST /Users`, retrying without checking can spawn duplicate accounts. Use stable target IDs, provider-supported idempotency mechanisms, and verify you do not mistakenly merge two users solely on matching emails.

## 11. Eventual Consistency, Stabilization, and Avoiding Oscillation

Many IAM and SaaS systems have **data propagation lag**. A read immediately after a write may temporarily return old state; the orchestrator must not immediately fire a reverse operation due to an unsettled snapshot.

### 11.1. Sources of Oscillation

- HRIS updates status while directory has not synced yet.
- SCIM provider processes asynchronously.
- App caches roles or claims in login sessions.
- Two connectors manage the same attribute/group.
- Dynamic group rules recompute and overwrite manual memberships.
- Exception approvals arrive later than the reconciliation schedule.
- Stale workflows retry after policy changes.

### 11.2. Safeguards Against Wrong Fixes

1. **Consistency windows:** wait a span matching known propagation SLA before concluding long-lived drift.
2. **Versioning:** use source versions, policy versions, and target revisions/ETags where supported.
3. **Single writer or clear ownership:** only one system is responsible for writing each attribute or entitlement group.
4. **Stability checks:** require multiple consistent reads for low-severity drift before auto-fixing, when policy permits.
5. **Recompute desired state post-action:** prevent old plans from overwriting newer decisions.
6. **Rate limiting and cooldowns:** avoid rapid back-and-forth edits that spike errors or API limits.
7. **Oscillation alerts:** detect users/groups repeatedly added and removed, and halt workflows to investigate.

**Never delay urgent revocation just to wait out a low-sensitivity consistency window.** For Leavers or privileged rights, policy may demand immediate blocking while continuing async reconciliation.

## 12. Retries, Partial Success, and Unverified States

A reconciliation run might fix the IdP cleanly while failing on another SaaS app. Track **per account, entitlement, and target system**.

| Illustrative task state | Meaning |
|---|---|
| `DRIFT_DETECTED` | Discrepancy spotted needing evaluation |
| `AUTO_FIX_ELIGIBLE` | Passed guardrails for automated action |
| `APPROVAL_REQUIRED` | Needs decision from authorized approver |
| `REMEDIATION_SENT` | Command dispatched; actual state unconfirmed |
| `VERIFYING` | Reading back per target mechanism |
| `VERIFIED` | Observed matches current desired within checked scope |
| `RETRY_PENDING` | Recoverable error; awaiting retry |
| `MANUAL_REVIEW` | Insufficient data or error needing manual handling |
| `SUPERSEDED` | Old plan no longer fits newer source state |
| `FAILED_ESCALATED` | Overdue/retry budget exhausted; has owner and alert |

```mermaid
stateDiagram-v2
    [*] --> DRIFT_DETECTED
    DRIFT_DETECTED --> AUTO_FIX_ELIGIBLE: Guardrails passed
    DRIFT_DETECTED --> APPROVAL_REQUIRED: Approval needed
    DRIFT_DETECTED --> MANUAL_REVIEW: Unclear mapping or source
    AUTO_FIX_ELIGIBLE --> REMEDIATION_SENT: Execute
    REMEDIATION_SENT --> VERIFYING: Read back target
    REMEDIATION_SENT --> RETRY_PENDING: Transient error
    VERIFYING --> VERIFIED: Current desired = observed
    VERIFYING --> RETRY_PENDING: Target not yet met
    VERIFYING --> MANUAL_REVIEW: Cannot verify
    RETRY_PENDING --> AUTO_FIX_ELIGIBLE: Scheduled and guardrails still pass
    RETRY_PENDING --> FAILED_ESCALATED: Retry budget exhausted
    AUTO_FIX_ELIGIBLE --> SUPERSEDED: Source / policy changed
    APPROVAL_REQUIRED --> AUTO_FIX_ELIGIBLE: Approved and re-checked
    VERIFIED --> [*]
    SUPERSEDED --> [*]
```

**Never transition `REMEDIATION_SENT` to `VERIFIED`** solely because a connector returned HTTP `200`. Read or verify state appropriately; if permissions lack full observability, record the unverified scope and assign an owner.

### 12.1. Controlled Retries

- Retry transient errors like `429`, `503` with **backoff, jitter, and `Retry-After`** where applicable.
- For timeouts with unknown outcomes, **read back before retrying** to avoid duplicate accounts or grants.
- For `403` due to missing permissions, fix configuration/authorization rather than looping forever.
- When retry budgets exhaust, route to a **DLQ/exception queue** with owner, deadline, and audit.
- Every retry must confirm the action remains valid under the **latest desired state**.

## 13. Prioritizing Leavers and Dangerous Residual Access

In IAM scenarios, post-Leaver discrepancies usually carry **high risk** because the subject lacks any basis for access.

Examples:

| System | Desired post-Leaver | Observed | Action |
|---|---|---|---|
| IdP | Disabled | Disabled | Verified accurate, no change needed |
| Reporting app | Disabled, no sensitive roles | Active account, `exporter` role present | Prioritize disable + revoke role |
| VPN | No sessions remaining | One active session | Revoke or block access per supported mechanism |
| Collaboration SaaS | No project groups | Group membership remains | Remove membership and read back |
| Source code repo | No personal PATs/SSH keys | Cannot inspect yet | Record risk, alert owner, and verify |
| PAM | No admin rights | Admin role exists | Urgent revocation and root-cause investigation |

**Revoking the IdP account alone is insufficient.** SSO, access tokens, refresh tokens, app sessions, local permissions, direct groups, and independent credentials can leave active access paths open.

### 13.1. When Auto-Fix Cannot Execute

If a SaaS app is unreachable or lacks a revocation API:

- Alert Security or the application owner per SLA.
- Apply compensating controls at controllable layers under proper authority, e.g., blocking at IdP/gateway.
- Record which permissions remain and duration unrevoked.
- Keep retries and manual workflows active until state is verified.
- Never mark **offboarding complete** for failing targets.

Never block an entire network or delete shared resources to handle a single account; compensating measures must also undergo impact assessment.

## 14. Mover, RBAC/ABAC, and Limits of Automated Permission Fixes

### 14.1. Mover Requires Both Granting and Revoking

An employee moves from Sales to Finance:

- **Desired:** retain baseline rights; lose Sales rights; potentially receive approved Finance rights.
- **Observed:** still in Sales group, lacking Finance group.
- **Auto-fix:** remove unjustified Sales access; grant Finance if policy and approvals permit.
- **Guardrail:** prevent auto-fix from auto-granting special payment-approval rights based solely on `department=FIN`.

### 14.2. RBAC and ABAC

With **RBAC**, reconciliation compares roles and groups against current mapping rules. With **ABAC**, access also depends on attributes and context like project, document classification, contract status, and time.

Illustrative policy example:

```text
allow(user, "read", document) when
    user.account_status == "ACTIVE"
    and user.project_id == document.project_id
    and user.tenant_id == document.tenant_id
    and "project_reader" in user.approved_roles
```

If the IdP updated `project_id` while the app still honors an old token claim, updating directory membership alone does not fix access. Check **policy enforcement and session/token permission data** per supported mechanisms.

### 14.3. Separation of Duties (SoD)

Someone allowed to **create payment requests** should not necessarily be allowed to **approve those requests**. If reconciliation spots a newly granted role forming a conflicting combination, block auto-granting and route per SoD policy.

Never "fix drift" by granting another role to work around a business error if that role violates separation of duties.

## 15. Orphan Accounts, Multiple Relationships, and Machine Identities

### 15.1. Accounts Without an Identified Owner

An account lacking an HRIS record may be:

- A contractor managed by VMS/sponsor.
- A guest or customer account from another platform.
- A service account, bot, or workload identity.
- An independently controlled break-glass account.
- A genuinely orphaned employee account or mapping bug.

Hence, **orphan detection and orphan remediation** need separate steps. Alerts, verification deadlines, and policy restrictions can be automated, yet **never auto-merge/delete** before identifying ownership and impact.

### 15.2. One Person with Multiple Contracts/Assignments

If one assignment ends while another stays valid, desired state must reflect the **union of permissions authorized by remaining active relationships**, after applying denies and SoD. Do not disable the entire identity over a single sub-contract termination.

### 15.3. Service Accounts and Workload Identities

For service accounts, the authoritative source is usually the **service catalog, CMDB, or workload platform**, not a person's HR state. Auto-fix must consider owner, purpose, environment, credentials, and production disruption risk.

If a service account's owner departs, a safe action may be **opening an owner-handover and access-review task**, not auto-deleting an account running critical apps. Only when a workload is confirmed decommissioned can rights/credentials be revoked via technical workflows.

## 16. End-to-End Walkthrough: Detecting and Auto-Remediating Drift

Suppose **An** has employee ID `W-4312`, worked in Sales, and transfers to Finance on 01/12. IAM manages `identity-4312` and the linked account in reporting app `reports-saas`.

### 16.1. Step A — Determine Desired State

HRIS confirms the Finance assignment is effective. IGA approved the financial report reader role. IAM computes:

```text
desired.roles = {employee_reader, finance_report_reader}
desired.disabled = false
desired.expires = according_to_active_employment
```

### 16.2. Step B — Read Observed State

The SaaS app returns:

```text
observed.roles = {employee_reader, sales_report_reader, sales_exporter}
observed.disabled = false
```

Discrepancies:

- **Missing:** `finance_report_reader`.
- **Excess:** `sales_report_reader` and `sales_exporter`.

IAM verifies the two Sales rights have no unexpired exceptions and the Finance role has approval. These checks must rest on authoritative sources, not guessing from role names.

### 16.3. Step C — Minimal Remediation Plan

The plan includes:

1. Remove `sales_exporter` and `sales_report_reader` per SaaS mapping and admin permissions.
2. Add `finance_report_reader` if approved and SoD-compliant.
3. Refresh related permissions/sessions as supported by SaaS if old tokens pose risk.
4. Read back state after an appropriate sync window.

**Illustrative** run output:

```json
{
  "reconciliation_id": "recon-2026-0128",
  "identity_id": "identity-4312",
  "target_system": "reports-saas",
  "target_account_id": "reports-9831",
  "source_version": 28,
  "policy_version": "RBAC-FIN-V4",
  "drifts": [
    { "entitlement": "sales_exporter", "action": "REVOKE", "result": "VERIFIED" },
    { "entitlement": "sales_report_reader", "action": "REVOKE", "result": "VERIFIED" },
    { "entitlement": "finance_report_reader", "action": "GRANT", "result": "VERIFIED" }
  ],
  "verified_at": "2026-12-01T03:10:00Z"
}
```

The example assumes operations were verified. In reality, if the app still returns old roles or lacks readback support, record `PENDING` or `UNVERIFIED` rather than picking `VERIFIED`.

### 16.4. Step D — Later, An Leaves the Company

One month later, HRIS emits an effective Leaver. The earlier Finance-granting auto-fix task **must not re-run** if a connector retries from a dead-letter/error queue. The orchestrator must load the latest source version, see Leaver status, cancel the stale grant, disable the account, and revoke related roles/tokens.

This example illustrates why **automatic remediation must always converge toward current state**, rather than blindly finishing every previously queued command.

## 17. Auditing, Observability, and KPIs

Because automated drift remediation directly alters access rights, **every decision and action** must be traceable.

| Audit field | Role |
|---|---|
| `reconciliation_run_id`, `drift_id` | Distinguishes each run and discrepancy |
| `identity_id`, `source_system`, `source_version` | Identifies the subject and authoritative record |
| `target_system`, `tenant_id`, `target_account_id` | Ensures operations hit the exact right target |
| `desired_state` / `desired_hash` | Records desired-state basis |
| `observed_state` / `observed_at` | Shows what the actual system reported and when |
| `policy_version`, `exception_reference` | Explains the decision and exceptions |
| `remediation_action`, `operation_id` | Tracks dispatched operations |
| `guardrail_result` | Why it was auto-fixed vs. routed for approval |
| `execution_status`, `verified_at` | Separates sent, applied, and verified |
| `escalation_owner`, `deadline` | Accountability for incomplete drift |

Do not log access tokens, secrets, sensitive HR files, or unredacted full payloads unnecessarily. Restrict log access and set suitable retention limits.

### 17.1. Useful Metrics

- **Drift detection rate:** count/rate of discrepancies by app, permission type, and source.
- **Auto-remediation eligibility rate:** percentage of drift eligible for auto-fixing.
- **Verified auto-fix rate:** percentage of actions verified successful, not merely API `2xx`.
- **Mean time to remediate (MTTR):** time from detection to verification, segmented by risk.
- **Leaver residual access age:** time access lingers past relationship termination.
- **Reopened drift rate:** discrepancies reappearing after being fixed.
- **False positive remediation rate:** erroneous auto-fix actions caused by bad source data/policies.
- **Manual escalation backlog:** count and age of unresolved exceptions.
- **System coverage:** percentage of targets able to read entitlements and verify state.
- **Oscillation count:** objects flipping back and forth between states multiple times.

KPIs must avoid incentivizing "auto-fixing as much as possible"; a **high auto-fix rate that modifies wrong permissions** can be more dangerous than a slower, controlled process.

## 18. Essential Test Scenarios

| Scenario | Expected outcome |
|---|---|
| Active Joiner missing valid baseline group | Auto-grant if policy allows and approvals pass |
| Effective Leaver yet SaaS account still active | Prioritize disable, verify, and check sessions/tokens |
| One assignment ends while another stays active | Do not wrongly disable identity; remove only unjustified access |
| Account ID and tenant mismatch | Block auto-fix, investigate mapping |
| Duplicate email between two people | Do not auto-merge or delete accounts |
| Manually assigned group with unexpired approval | Do not treat as excess access and auto-remove |
| Dynamic group rule re-adds user | Detect loop, fix source/rule per owner |
| Nested group preserves another grant path | Reconcile effective access; do not conclude from one membership |
| SCIM returns `2xx` yet app role unchanged | Not `VERIFIED` yet; wait/investigate target state |
| App returns snapshots delayed by minutes | Respect appropriate consistency window |
| Old Joiner event retries after Leaver | Do not grant old access; reconcile per new state |
| Policy changes between planning and execution | Recompute desired state, block stale action |
| Auto-fix creates SoD conflict | Block conflicting right and route to approval/investigation |
| Mass drift after HR mapping bug | Halt batch/kill switch, preview, and verify source |
| Admin role appears outside workflow | Execute emergency policy if available or route to Security review |
| Old token remains valid after group removal | Apply feasible session/token controls, log residual risk |
| Service account lacks HR record | Check service catalog/CMDB, do not auto-delete |
| Unable to read entitlements at target | Mark `UNVERIFIED` and assign owner to verify |
| Connector times out after disabling | Readback before retry; do not falsely mark failed |
| Permission reappears after auto-fix | Find competing sync/owner root cause and stop oscillation |

## 19. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Treating every difference as a violation | Deletes valid rights or edits unmanaged attributes | Classify drift, provenance, and ownership |
| Using HRIS as the source for all identity types | Accidentally deletes guests, workloads, break-glass | Define authoritative source per subject type |
| Auto-granting sensitive rights when missing | Bypasses approvals, violates SoD | Block auto-grants when policy requires approval |
| Looking only at IdP status | Misses local access, sessions/tokens, SaaS rights | Reconcile per target and effective access |
| Trusting API success means fixed | Drift persists due to eventual consistency | Readback and `VERIFY` |
| Using email as reconciliation key | Matches wrong person when emails collide/change | Stable identifiers and target account IDs |
| Retrying old actions without checking sources | Re-grants access after Leaver | Source versioning and desired-state recomputation |
| Two connectors writing the same role | Endless add/remove oscillation | Clear ownership, oscillation detection |
| Bulk-deleting "orphan" accounts | Service outages or data loss | Guardrails, reviews, dry-runs, kill switches |
| Not tracking per-target status | Hides SaaS revocation failures | Per-target evidence, retries, and escalations |
| Ignoring multi-assignment status | Wrongly revokes still-valid access | Compute desired across all active relationships |
| Measuring only auto-fix volume | Hides erroneous edits or residual access | Measure verified rate, false positives, residual access |

## 20. Principles to Remember

**Automated drift remediation is the closed feedback loop of Account reconciliation:** detecting differences between current and authorized access, fixing within policy-permitted bounds, and **verifying actual state**.

Core principles:

1. **Compute desired state from authoritative sources** per identity type and attribute, not from emails or IdP groups alone.
2. **Detect and classify drift before fixing**; differences may be valid exceptions, delayed data, or mapping errors.
3. **Enforce guardrails:** right account/tenant, fresh data, clear ownership, valid approvals, and SoD.
4. **Make minimal changes:** auto-fix policy-eligible cases, route uncertain ones to investigation.
5. **Coordinate HRIS, IdP, SSO, SCIM, RBAC/ABAC, and target apps:** actual access can exist outside central groups or accounts.
6. **Prioritize Leavers and high-risk permissions**, without accidentally deleting shared accounts or subjects with other valid relationships.
7. **Build fault tolerance and anti-oscillation:** idempotency, versioning, retries, consistency windows, single writers, and kill switches.
8. **Never grant access on stale data:** every retry and auto-fix plan must verify against latest state.
9. **Store per-target evidence:** separate `SENT`, `APPLIED`, and `VERIFIED`; document unobservable exceptions.
10. **Measure quality over quantity:** reduce residual access duration, wrong edits, recurring drift, and remediation latency.

**Conclusion:** an auto-remediation tool genuinely increases security only when it knows **what is allowed, when it is authorized to act autonomously, and how to prove the final access state is right**. In the IAM lifecycle, that is the foundation for reducing **residual access** without causing erroneous grants or revocations.
