# Target-Account Comparison in Account Reconciliation

In **Identity and Access Management (IAM)**, **target-account comparison** is the activity of comparing the account state and access permissions **currently existing at a target application** against the state that **should exist** according to authoritative data sources and organizational policies. This is a core step of **account reconciliation**: identifying missing accounts, extra accounts, incorrect attributes, inappropriate permissions, or incomplete provisioning/deprovisioning results.

Within the **Joiner–Mover–Leaver (JML)** lifecycle, comparison adds value across all three stages. For Joiners, it confirms the account was created with the right permissions; for Movers, it finds leftover permissions from old positions; for Leavers, it proves the account or entitlements no longer allow access. Merely seeing a successful **SCIM** workflow or updated groups in the **IdP** is insufficient to conclude that the target system's state matches.

## 1. Source Account, Target Account, and Desired State

| Concept | Meaning | Example |
| --- | --- | --- |
| **Source identity** | Human or workload subject managed by the organization | Employee with `personId=EMP-2084` |
| **Authoritative source** | System supplying reliable business events or attributes | HRIS confirms the employee changed departments |
| **Target account** | Account existing on a specific app/directory/SaaS | User `u-884` on CRM |
| **Desired state** | Account status, attributes, and permissions required by policy | Active account, role `ticket-reader` in group A |
| **Observed state** | Actual state read back from the target system | Active account, holding both `ticket-reader` and `billing-admin` |
| **Reconciliation result** | Discrepancy and handling decision | Revoke unjustified `billing-admin` |

**HRIS is not always the source of truth for every permission.** HR may be authoritative for employment status, department, and effective dates; whereas IAM policies, data owner approvals, or application catalogs determine valid entitlements. Therefore, desired state must be **computed from multiple sources according to their responsibilities**, rather than simply copying an HR field to an application.

## 2. Factors to Compare

A target account is more than a username and an `active` flag. Comparison scope may include:

1. **Existence and linking:** does the account exist, belong to the right identity, and avoid duplication or orphaning?
2. **Status:** do `enabled`, `disabled`, `suspended`, `locked`, or `deleted` match policy?
3. **Attributes:** are email, department, organization, groups, manager, tenant, or account type accurate and sufficiently fresh?
4. **Roles/groups:** are **RBAC** group or role permissions sufficient and within scope?
5. **Direct entitlements:** are ACLs, local permissions, application roles, and special privileges controlled?
6. **ABAC conditions:** do user/resource attributes, project, region, and effective dates reflect current context?
7. **Credentials and sessions:** does a disabled account still have an access path via API keys, sessions, or tokens?
8. **Ownership and expiration:** do service accounts, temporary access, and partner accounts have valid owners and expiration dates?

Not every connector provides all the above data. It is essential to explicitly state **what was verified and what lacks observability**, applying alternative checks or exception management when needed.

## 3. Two-Way Comparison Model

Let:

- `D` be the **desired** set of accounts/entitlements per policy at a point in time.
- `A` be the **actual** set of accounts/entitlements read from the target system.

Once mappings are normalized, items can be classified:

```text
missing = D - A       # Missing required accounts or permissions
extra   = A - D       # Extra unjustified accounts or permissions
match   = D ∩ A       # Objects present in both sets
```

This is only a simplified model. **Presence in both sets does not guarantee all attributes match**: an account present in both source and target may still have the wrong status, wrong groups, or wrong permission scope. Implementations must compare each normalized field/entitlement based on policy and effective state.

Examples:

| Target account | Desired | Observed | Conclusion |
| --- | --- | --- | --- |
| Lan's CRM | Active, `ticket-reader`, team A | Active, `ticket-reader`, team A | Matches compared scope |
| Lan's ERP | No longer has `invoice-approver` | Still has `invoice-approver` | **Excess permission (residual access)** |
| Lan's Analytics | Has `analytics-reader` | Lacks role | **Missing access** |
| Departed user's CRM | Disabled | Active | **Account active contrary to source status** |
| Service `report-job` | Owner `team-data`, read-only | No owner, `admin` | **Orphan and over-privileged** |

Do not automatically delete every permission appearing in `extra` before checking approval sources or valid exceptions. A valid, approved temporary permission may belong in set `D` even if absent from the standard permission baseline.

## 4. Account Linking Keys: Avoiding Wrong-Person Comparisons

Before comparing, the system must determine which account on the target application belongs to which identity. Linking keys may include an internal identity ID, application account ID, external ID stored during provisioning, federation issuer and subject, or a governed mapping table.

**Do not use email as the sole key without appropriate safeguards.** Emails can change when employees switch departments, be reused, or fail uniqueness across environments. For SSO accounts, the `sub` value generally must be interpreted within the context of `iss`; the same `sub` string from two different issuers does not necessarily represent the same person.

Illustrative link record:

```json
{
  "identityId": "EMP-2084",
  "targetSystem": "customer-crm",
  "targetAccountId": "u-884",
  "externalId": "iam-2084-crm",
  "sourceRelationship": "employee",
  "lastObservedAt": "2026-11-23T01:00:00Z"
}
```

This is an illustrative schema, not a mandatory SCIM schema. When multiple accounts show signs of matching the same identity, route them to an **ambiguous correlation** workflow instead of auto-merging and revoking the wrong access.

## 5. Target-Account Comparison Workflow

```mermaid
flowchart TD
    A[HR / contract / owner source emits JML event] --> B[Compute desired state per RBAC/ABAC and approvals]
    B --> C[Collect accounts, groups, roles from target application]
    C --> D[Normalize linking keys and attributes]
    D --> E[Compare desired with observed]
    E --> F{Discrepancy detected?}
    F -->|No| G[Record result and reconciliation timestamp]
    F -->|Yes| H[Classify missing / extra / wrong status / unknown owner]
    H --> I[Assess risk, approve exception if needed]
    I --> J[Provision / deprovision / fix mapping]
    J --> K[Readback at target and verify access]
    K --> E
```

### Step 1 — Compute Desired State

IAM/IGA aggregates **Joiner–Mover–Leaver** events, contract status, effective dates, baseline roles, approved permissions, and unexpired exceptions. **RBAC** policies generate role-based entitlements; **ABAC** adds project scope, branch, data sensitivity, or session state.

Data **effective at the time of reconciliation** must be used. A Mover event entered today taking effect next week does not necessarily require removing permissions today; conversely, an already-effective Leaver event must be prioritized per security SLA.

### Step 2 — Read Actual Data at the Target Application

Collect state via administrative APIs, **SCIM**, dedicated connectors, application exports, or controlled manual processes. Record snapshot timestamp, count of accounts read, tenant/unit scope, and pagination or read-permission errors.

**Retrieved data is not guaranteed to be complete.** For instance, an API may return only active users, omit local roles, or be truncated by pagination. Missing data must be treated as uncertainty; never infer an account does not exist before completing queries.

### Step 3 — Normalize and Correlate Data

Normalize different representations, such as `enabled=true` and `active=true` when truly equivalent per integration contract, or application role names to IAM entitlement IDs.

Do not merge states with different meanings. `suspended` may differ from `disabled`; group-inherited permissions differ from direct grants; an `admin` role across two applications does not necessarily carry the same impact. Every mapping needs versioning, an owner, and rules for handling unknown values.

### Step 4 — Classify Discrepancies

Classify results into **missing account**, **unexpected account**, **missing grant**, **excess entitlement**, **attribute mismatch**, **status mismatch**, **orphan account**, or **unverified**. One event can generate multiple discrepancies: e.g., a CRM user remains active and keeps an admin role after Leaver.

Prioritize by impact. An active admin account after the subject's departure usually requires more urgent handling than an unsynced display name attribute. Even so, missing access matters because it disrupts operations after Joiner/Mover.

### Step 5 — Remediate and Re-Verify

For missing access, provision per policy; for excess access, deprovision or lock per policy. Execute via IdP, **SCIM/connector**, or application API, tracking status and retrying safely. For suspected orphan accounts, verify owner and business dependencies before deletion.

After fixing, **read back directly from the target** and test permission enforcement when necessary. An HTTP 200 or "resolved" ticket only proves the request was accepted/completed at one step, not that entitlements are actually right.

### Step 6 — Record Audit and Track Exceptions

Store correlation ID, identity, target system, policy version, desired/observed states, each discrepancy, exception approver, remediation operation, readback, and resolution time. Avoid logging passwords, tokens, private keys, or unnecessary personal data.

If the system does not support reading effective access, explicitly mark **cannot fully verify**, apply compensating checks, and place remaining items into an exception list with an owner and due date.

## 6. Joiner, Mover, Leaver: Different Comparison Focuses

| Stage | What to compare | Failures easily overlooked |
| --- | --- | --- |
| **Joiner** | New account exists, enabled at the right time, appropriate initial groups and permissions | User created successfully yet missing roles; or activated too early |
| **Mover** | New attributes, new roles, old permissions removed, shared permissions kept | Only adding new permissions causing privilege accumulation |
| **Leaver** | Account disabled, groups/ACLs revoked, sessions and tokens handled | IdP locked while SaaS remains active or tokens still call APIs |

Mover example: Ha transfers from finance to data analytics. HRIS records the new department; IdP removes the `finance` group; yet the ERP application still holds the directly assigned `invoice-approver` entitlement. Comparing only IdP groups makes the state look right. **Reading permissions in ERP** reveals the residual access needing revocation.

Leaver example: a contractor's contract ends. SCIM sets the account to `active=false`, yet the application does not check account status on requests using old sessions. **Account-state** reconciliation might pass, but the **goal of preventing access** remains unproven. Session/token inspection and access policy checks at enforcement points must be coordinated.

## 7. Account Reconciliation for Service Accounts

Non-human accounts may not appear in HRIS. Desired state must originate from the **service catalog, deployment systems, owners, runtime environments, and API permission policies**. When an employee owning a workload leaves, verify the service account still has a valid owner and credentials are no longer under the departed person's control.

Important questions:

- Does the service account still have a workload actively using it?
- Are the current owner and deployment environment accurate?
- Are API scopes, roles, and credentials still needed, unexpired, and securely stored?
- Are there long-lived keys, shared accounts, or unjustified administrative permissions?
- If no longer used, can it be deprovisioned without breaking business dependencies?

Do not automatically delete a service account simply because no employee ID is found in HR; that indicates the need for **a different reconciliation mechanism**, not conclusive proof of an unauthorized account.

## 8. Mistakes When Comparing Target Accounts

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Comparing solely by email | Mis-linked identities or missed accounts when email changes | Use stable IDs and governed mappings |
| Comparing only user counts | Fails to catch extra or missing roles | Reconcile each account and entitlement |
| Trusting IdP groups as all permissions | Misses local application ACLs/roles | Read back from the target application |
| Using stale snapshots | False alerts or missed Mover/Leaver changes | Record timestamps, control lag, and re-reconcile |
| Ignoring pagination/API errors | Treats missing data as disappeared accounts | Verify completeness of input data |
| Auto-deleting suspected orphan accounts | Disrupts workloads or causes data loss | Check owner, dependencies, and approvals |
| Fixing and closing tickets without readback | Unknown whether actual permissions changed | Read back and run controlled access verification |
| Not managing exceptions | Residual access persists | Assign owner, deadline, compensating controls, and audit |

## 9. Metrics to Evaluate Reconciliation Quality

Useful metrics:

1. **Coverage:** percentage of in-scope systems, accounts, and entitlements that can be observed and reconciled.
2. **Match rate:** percentage of accounts/entitlements matching desired state at measurement time; specify denominator and scope.
3. **Residual access count:** number of unjustified permissions or accounts still in effect.
4. **Missing access count:** number of required permissions not yet granted.
5. **Time to reconcile:** time from JML event until target state is verified as matching.
6. **Orphan rate:** percentage of accounts without a reliably identified identity or owner.
7. **Exception aging:** count of overdue exceptions and backlog age.
8. **Readback completeness:** percentage of reconciliation results backed by complete evidence from the target app.

Do not merely report "99% sync success" while ignoring the remaining 1%. One admin account belonging to a departed user can pose higher risk than thousands of compliant standard accounts. Segment metrics by **sensitivity level and impact**.

## 10. Self-Check Scenarios

**Scenario A:** The IdP no longer holds the `finance` group for a transferred employee, but ERP still stores the `invoice-approver` role. Is reconciliation based solely on the IdP enough? **No.** Entitlements must be read directly in ERP to identify and revoke residual access.

**Scenario B:** An API returns 200 but outputs only the first page of 100 users. Can accounts absent from the first page be considered non-existent? **No.** Pagination must be completed and data scope verified.

**Scenario C:** An account matches no `personId` in HRIS, yet is used by an infrastructure team's backup job. Should it be deleted immediately? **No.** It may be a service account; reconcile against the workload catalog and owner.

**Scenario D:** SCIM sets `active=false` for a Leaver account, but old access tokens are still accepted by the API. Can the overall deprovisioning goal be considered achieved? **Not yet.** Account status changed, yet access capability and remaining token validity windows must be verified.

**Scenario E:** A user holds temporary access beyond their baseline role, which has not expired and was approved by the data owner. Is it definitely excess access? **No.** Desired state must include justified, time-bound exceptions before computing discrepancies.

## Takeaways

**Target-account comparison** compares an identity's and permissions' **desired state** against the **observed state** at each application, not merely comparing source data or provisioning command results. You must link accounts to the right subject, reconcile status/attributes/roles/entitlements, detect excess and missing access, and then **read back and verify after remediation**. In IAM, coordinating **HRIS, IdP/SSO, SCIM, RBAC/ABAC, service identity management, and auditing** enables the **Joiner–Mover–Leaver** workflow to curb orphan accounts, privilege accumulation, and residual access.
