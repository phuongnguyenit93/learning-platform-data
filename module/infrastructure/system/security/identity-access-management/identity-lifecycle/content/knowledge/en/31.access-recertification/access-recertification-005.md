# Post-Review Access Revocation in Access Recertification: From Review Decision to Blocked Access

**Access revocation** in **Access recertification** is the process of turning a review decision stating that **an entitlement is no longer permitted to remain** into effective changes across **accounts, roles, groups, policies, credentials, or sessions** at the target system, and then **verifying** that the unjustified access path is genuinely blocked. It is not merely flipping a cell in a certification table from `KEEP` to `REVOKE` or unchecking a box in an administrative UI.

For example, a quarterly review finds Lan still in group `production-deployers` despite transferring from Operations to Finance. The application owner selects **REVOKE**. IAM must resolve the exact **person identity → target account → group/role grant**, remove membership at the **authoritative source**, reconcile synchronization down to the application, and inspect other grant paths (direct roles, nested groups, sessions, API tokens) if the goal is removing all production deployment access. Only when verification criteria are satisfied should the decision be recorded as **revocation verified**.

This lesson belongs to the **Access recertification** chapter of module **Security — Identity and Access Management (IAM) — Identity Lifecycle**. The focus is **Joiner–Mover–Leaver (JML)** lifecycle management, integrating **HRIS, IdP, SSO, SCIM provisioning, RBAC/ABAC, PAM, service accounts, auditing, and reducing residual access**. After this lesson, you will be able to distinguish a **review decision** from **revocation execution**, choose the right scope, design workflows that avoid wrongful grants/revocations, handle asynchronous outcomes, and prove *actual effective access*.

> **Principle:** `REVOKE` in recertification results is a **request to change access state**. `SCIM PATCH 200`, `group removed`, or `account disabled` are intermediate evidence. **Completion** must rest on effective access at the target and verification criteria defined for that access type.

## 1. Access Recertification and the Meaning of a Revocation Decision

**Access recertification**, also called **access review** or **access certification**, is the activity where an authorized party confirms whether granted access **remains appropriate for duties, employment/contract relationships, resource scope, and policies**. Outcomes may trigger commands to retain, revoke, narrow scope, request more evidence, or process an exception.

### 1.1. Distinguishing Decisions

| Review Decision | Business Meaning | Appropriate Technical Impact |
| --- | --- | --- |
| **KEEP / CERTIFY** | Access remains justified at review time. | Do not auto-expand access; record evidence, optionally schedule next review. |
| **REVOKE** | A grant/entitlement is no longer retained. | Plan removal of the right grant/grant path and verify. |
| **MODIFY / REDUCE** | Narrower access or shorter duration is needed. | Provision policy-compliant narrow configuration, revoke excess broad portion, verify. |
| **CONDITIONAL KEEP** | Retained only if additional conditions are met. | Per policy: apply conditions/approvals/time-box; if unmet, revoke. |
| **DEFER / NEEDS_INFO** | Insufficient data to reach a valid conclusion. | Keep review incomplete; handle per risk, never default to KEEP. |
| **EXCEPTION APPROVED** | Out-of-baseline retention permitted within explicit bounds. | Attach owner, scope, expiry, compensating controls, and review cycle; never permanent. |

Actual status names vary by IGA/product. **Do not assume every product supports the same keywords or processing rules.** An enterprise may define a policy where “no response after SLA” triggers escalated review or access restriction, but never assume every timeout is an Approve or Revoke bypassing designated owners.

### 1.2. Review vs. Revoke vs. Account Deprovisioning

| Activity | Object | Example |
| --- | --- | --- |
| **Review** | Decision on whether justification remains for access. | Manager evaluates if Lan still needs `report:export`. |
| **Entitlement revocation** | Removing or reducing a specific grant. | Removing Lan from `finance-exporters`. |
| **Account deactivation** | Blocking an account from entering the application. | `User.active=false` or target lock state. |
| **Session/token revocation** | Blocking access paths active prior to the change. | Ending PAM sessions, revoking refresh tokens. |
| **Identity offboarding** | Closing all access paths required upon Leaver. | Disabling IdP, target, local accounts, privileged sessions, and credentials. |
| **Reconciliation** | Comparing desired access against actual access and explaining drift. | Discovering a role still exists via a direct grant. |

**Revoking one role does not mean deleting the account.** An active employee may lose `ProductionAdmin` while still needing SSO and valid read access. Conversely, a Leaver may require blocking every access path even before any periodic recertification runs.

## 2. Revocation Target: What Must Actually Disappear?

A review row is often a shorthand representation of several technical relationships. Before executing `REVOKE`, determine whether the row describes:

| Object Type | Example | Potential Revocation Actions |
| --- | --- | --- |
| **User–role assignment** | Lan → `ERP_PaymentApprover`. | Remove assignment at authoritative app/IGA/connector. |
| **Group membership** | Lan belongs to `ops-prod-deployers`. | Remove membership in IdP or SCIM target at the authoritative source. |
| **Inherited permission** | `ReportEditor >= ReportReader`. | Remove senior role if unjustified; do not arbitrarily delete global hierarchy. |
| **Direct/resource grant** | Lan holds `project-owner` on `project-alpha`. | Remove grant at cloud/resource policy. |
| **Delegation/exception** | 14-day project export privilege. | Cancel delegation or enforce expiry, verify. |
| **PAM/JIT eligibility** | Allowed to request `DBAdmin`. | Remove eligibility; check open activations. |
| **Active privileged session** | SSH/DB session via PAM. | Terminate/restrict session per target capability. |
| **Local account** | `lan-db-admin` not managed by SSO. | Disable/deprovision local account per decision. |
| **Token/credential** | PAT, API key, SSH key, certificate. | Revoke/rotate or narrow scope with evidence. |
| **Service/workload grant** | Job `billing-etl` has read-all access. | Narrow workload role/dataset; do not confuse its lifecycle with a human owner. |

### 2.1. Revoking the Exact Grant Does Not Mean Cutting All Equivalent Access

Suppose Lan receives `report:read` via:
- A direct `ReportReader` role from project A.
- A senior `ReportEditor` role under assignment B.
- Group `all-finance-staff` holding general report read rights.

The reviewer chooses REVOKE on **project A's grant**. Removing that exact grant succeeds, yet Lan can still read reports via B or the general group—and that **may be valid** if those assignments retain justification. Do not strip every source indiscriminately when the review only asked to remove **one grant path**.

Conversely, if the decision is **“Lan must no longer access report X through any path,”** trace and remediate **every path permitting** that action. **Revocation scope must be explicit**: grant-specific or effective-access-specific.

### 2.2. Never Use Display Name as a Key

An identity may have:
- IAM identity: `person-2048`.
- IdP account: `idp-user-581`.
- App SCIM `User.id`: `u-9008`.
- Local privileged account: `lan-admin-2`.
- Display name/email: mutable or reusable.

Removal commands must use verified **target ID/account binding** along with **tenant, provider, and grant source**; never pick the first account matching an email. An identity correlation bug during revocation can **lock out the wrong person**, causing disruption while leaving the intended person's access intact.

## 3. Why Does Residual Access Easily Persist After a Review Cycle?

**Residual access** can remain for one or more reasons:

1. **Decision recorded only in IGA**, with no remediation ticket/connector job created.
2. **Connector failed or lacked permissions** to remove groups/roles at the target.
3. **Grants sit outside IAM**, such as app-direct roles or local accounts.
4. **Role hierarchies/nested groups** provide another inheritance path.
5. **Recertification data came from a stale snapshot**; target/HRIS changed while the reviewer viewed it.
6. **Sessions/tokens/credentials remain valid** after groups/roles are removed.
7. **Asynchronous sync** between IdP, SCIM target, and authorization caches.
8. **Exceptions/JIT/delegations** have not expired or were re-granted.
9. **Unclear ownership** leaves the decision with no executor or accountability.
10. **Premature ticket closure** upon HTTP 200 without readback.

Therefore a **closed loop** is required: *Review → Revocation plan → Execute → Readback → Verify effective access → Close or remediate*.

## 4. Input Data Sources Before Revocation

Before issuing removal commands, IAM/IGA must have **evidence** from authoritative sources:

| Source | What It Provides | Limitation |
| --- | --- | --- |
| **HRIS/contractor registry** | Employment status, manager, department, end date, assignment. | May not hold app-level entitlements. |
| **IAM identity registry** | Person identity and mappings to IdP/target accounts. | Missing or stale bindings need manual review. |
| **IdP/directory** | Groups, app assignments, SSO state. | Excludes some app local/direct grants. |
| **SCIM target** | User/Group per provider capability. | Does not standardize all roles/PAM sessions/entitlements. |
| **Application/cloud/DB IAM API** | Roles, resource policies, local accounts. | Proprietary API/permission models; requires target owner. |
| **PAM/session/credential registry** | Eligibility, activations, sessions, credential checkouts. | May not control every direct path outside PAM. |
| **Approval/review system** | Review decision, certifier authority, snapshot/version. | Does not replace target revocation evidence. |
| **Audit/activity logs** | Usage, last used, actions, and anomalies. | Inactivity in period does not prove access is unneeded. |

### 4.1. Review Snapshot vs. Current State

A review cycle may take a snapshot on 01/11, the reviewer decides on 10/11, yet the account changed roles on 05/11 or received a new grant on 09/11. Acting strictly from the snapshot without checking new state can:
- Remove access **validly approved by a new assignment**.
- Delete a group whose ID/owner changed in the app.
- Miss direct grants created after the snapshot.
- Re-add old access when reconciliation ignores the source.

**Distinguish:** `reviewSnapshotAt`, `decisionAt`, `executedAt`, `verifiedAt`, and `effectiveAt`. If major changes occur between milestones, **revalidate scope** or escalate review per policy.

### 4.2. Authorized Reviewers

- Manager confirms whether the person still needs access for work.
- App/resource owner confirms role and scope accuracy.
- Data owner confirms access to sensitive data.
- Security/IGA confirms SoD, privileges, and policy.

Do not let a beneficiary **self-certify** sensitive privileges when policy requires an independent reviewer. Two accounts of the same human are not two distinct approvers. Define clear **delegation/alternate approvers** when owners are away.

## 5. How Specific Must a REVOKE Decision Be?

A decision can operate at three levels of granularity:

| Granularity | Example | Note |
| --- | --- | --- |
| **Account-level** | “No longer permitted in ERP”. | May require disabling account, sessions, local login, API tokens. |
| **Entitlement-level** | “Remove `InvoiceApprover` role on ERP”. | Must not disable the whole account if valid roles remain. |
| **Effective-permission-level** | “No longer hold `payment:approve` in tenant-vn via any path”. | Must check all assigned/inherited/direct grants. |

Decisions must include **beneficiary, target, permission/role/group, scope, source, and effective deadline**. If a reviewer only sees a label “Finance” without knowing which role, the system must enrich context rather than expanding revocation scope arbitrarily.

### 5.1. REVOKE vs. REDUCE

- **REVOKE:** eliminates an entitlement/access path that no longer has a basis.
- **REDUCE:** replaces a broad grant with a narrower configuration.

For example, `GlobalReportExporter` can be reduced to `FinanceReportReader` in `tenant-vn`. A safe cutover ensures **the valid narrow entitlement exists**, then revokes the broad role and proves valid reads still work while export-all is blocked. Never “roll back” by permanently re-granting GlobalAdmin if the narrow configuration missed one permission.

### 5.2. Exceptions Must Be Structured

Access marked REVOKE by a reviewer yet still needed for a 7-day handover can be retained only if policy allows an **exception with owner, rationale, scope, approval, expiration, and compensating controls**. Never turn the decision into a permanent KEEP just because the app owner promises to handle it later.

## 6. End-to-End Workflow from Certification to Revocation

~~~mermaid
flowchart TD
    S["Review snapshot + authoritative identity binding"] --> C["Certifier: KEEP / REVOKE / REDUCE / EXCEPTION"]
    C -->|REVOKE/REDUCE| V["Validate decision, target, source, policy"]
    C -->|KEEP| K["Record certification + next review"]
    V --> G["Discover direct + indirect grant paths"]
    G --> P["Plan scoped revocation and impact"]
    P --> A{"Approval/SoD/ownership checks required?"}
    A -->|Unmet/unclear| Q["Escalate, manual review or containment"]
    A -->|Passed| X["Execute via IdP / SCIM / app API / PAM / manual"]
    X --> R["Readback actual account/role/group/credential state"]
    R --> E{"Effective access matches desired?"}
    E -->|Yes| F["VERIFIED + immutable audit"]
    E -->|No| M["REMEDIATION_REQUIRED with owner/SLA"]
    M --> X
    Q --> P
~~~

Note: this is a reference path. An **urgent Leaver or dangerous out-of-policy access** may require immediate blocking via an authoritative source **without waiting for a new grant approval**. The approval gate in the diagram refers to **approvals tied to sensitive changes/exceptions**, not an arbitrary veto against mandatory revocation.

### 6.1. Step 1 — Lock Decision and Scope

Record:
- Campaign/review ID and decision ID.
- Reviewer identity, authority, and timestamp.
- Beneficiary IAM identity and target account binding.
- Grant/role/group ID, tenant, and scope.
- Decision: REVOKE or REDUCE, effective deadline.
- Business rationale and risk severity.
- Policy version and verification requirements.
- Accountable execution owner/connector.

### 6.2. Step 2 — Compute Current Desired State

Combine the review decision with:
- Current HR/JML status.
- Active valid assignments.
- Active valid approvals/exceptions.
- Role hierarchy/ABAC scope.
- Permitted grant sources.
- System owner/automation guardrails.

**Never allow a stale batch to overwrite newer desired state** without reconciling. In particular, an entitlement marked REVOKE in an old project may have been re-approved under a new assignment with a different scope—distinguish grant sources clearly.

### 6.3. Step 3 — Execute, Readback, and Close

Execute at the **source authoritative for managing the grant**, capture the target response, and read back to verify. If access already disappeared via another workflow, still prove target state and record **ALREADY_COMPLIANT** or the appropriate outcome, avoiding unnecessary destructive operations.

**Do not equate request accepted with effective revocation.** For admin rights or sensitive data, also check **actual action capability** within the scope required by the review.

## 7. Revoking Group Membership at IdP/SCIM

A common case is a reviewer deciding a User should no longer belong to an **application group**.

### 7.1. Locate the Exact Group and User Before PATCH

IAM may know:
- `targetGroupId = g-prod-23`.
- `targetUserId = u-9008`.
- Group display name `ops-prod-deployers`.

Use **verified IDs at the right SCIM service provider/tenant**, never assuming the IAM person ID equals the SCIM `User.id`. If an ID is missing, look up the target via supported mechanisms, validating uniqueness/source; never remove “the first person matching email.”

### 7.2. PATCH Group Remove Member

Example in **SCIM 2.0** if the provider supports PATCH:

~~~http
PATCH /scim/v2/Groups/g-prod-23 HTTP/1.1
Authorization: Bearer <provisioning-access-token>
Content-Type: application/scim+json
Accept: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"u-9008\"]"
    }
  ]
}
~~~

Here:
- `/Groups/g-prod-23` is the **Group to update**.
- `members[value eq "u-9008"]` is a **SCIM PATCH valuePath** selecting one member by target User ID.
- `remove` requests membership removal.
- Support, response codes, and behavior when the member is absent vary by provider.
- Afterwards, **GET the Group/membership again** and reconcile permissions at the application.

**SCIM does not standardize all role hierarchy semantics, dynamic groups, or product-specific privileges.** A successful Group PATCH does not guarantee local roles, personal access tokens, or old sessions lost access.

### 7.3. Distinguishing IdP Group vs. Target Group

| Source | Where to Remove? | What to Check |
| --- | --- | --- |
| **IdP-authoritative group** | IdP/directory, then await connector provisioning. | IdP membership, target membership, sessions/claims. |
| **SCIM target-authoritative group** | Target API/SCIM per contract. | Target Group ID, member list, local role mapping. |
| **Dynamic group** | Policy/attributes generating membership criteria. | Source attributes/rules; manual removal may auto-re-add. |
| **Nested group** | Child/parent groups or app membership engine. | Effective inheritance path; is removing one branch enough? |
| **App-direct role** | App-specific admin/API. | SCIM Group readback does not replace app role readback. |

**Authoritative source must be clear.** If the IdP is the source and a nightly connector syncs, removing directly at the target may get **re-provisioned**. Fix the right source, monitor downstream, and check for drift.

## 8. Revoking Roles, Direct Grants, and RBAC Inherited Access

### 8.1. Direct Roles

When a review says “remove `ProductionOperator` from Lan,” the usual operation is **deleting Lan's User–Role Assignment** in the specified scope. Never delete the `ProductionOperator` **role definition** system-wide—that would strip access from many other people.

### 8.2. Role Hierarchies Keep Access Alive Indirectly

Suppose:

~~~text
PlatformAdmin >= PlatformOperator >= PlatformViewer

User assignments:
  Lan -> PlatformAdmin
  Lan -> IncidentResponder

IncidentResponder >= PlatformViewer
~~~

Removing `PlatformAdmin` strips inherited operator rights if no other path remains, yet Lan may still keep `PlatformViewer` via `IncidentResponder`. If the goal was only to REVOKE `PlatformAdmin`, viewer rights via the incident role may remain valid. If the goal is **no production access at all**, check the incident role, direct grants, and other policies too.

### 8.3. Do Not Edit Global Hierarchy Edges to Revoke One User

Changing `Senior >= Junior` affects **every user with Senior or ancestor roles**, risking mass over-grant or over-revocation. User-level reviews should usually execute at the **assignment/grant source**. Modify global hierarchy only under a separately evaluated **role design change** with approved impact analysis and target verification.

### 8.4. Direct/Resource Policy Grants

Cloud/DB/Kubernetes platforms can hold privileges via:
- IAM resource policies.
- Database GRANTs.
- Kubernetes RoleBindings/ClusterRoleBindings.
- Delegated permissions or impersonation.
- Owner privileges on resources.
- Service principal role assignments.

Not all of these map to SCIM Groups. Provider-specific inventories, authorized executors, and namespace/resource-scoped readback are required.

## 9. ABAC, Dynamic Entitlements, and Contextual Conditions

**ABAC** decides access based on **subject, resource, action, and environment attributes**. A user may retain `ReportReader` yet be denied reading old data after Mover due to `subject.department == resource.department`.

~~~text
allowRead =
    subject.lifecycleStatus == "ACTIVE"
    AND rolePermissions(subject.roles).contains("report:read")
    AND subject.tenantId == resource.tenantId
    AND subject.department == resource.department
    AND subject.clearanceRank >= resource.classificationRank
~~~

**This is pseudocode**, not a mandatory SCIM/OPA/Cedar/XACML format. Attributes must come from trustworthy sources.

### 9.1. Why ABAC Deny Is Not Entitlement Revocation

A role remaining at the target may be used by another application lacking the same policy; old tokens may still hold claims of the prior department. When recertification determines a **role lacks justification**, **deprovision the role/group** rather than relying solely on a currently denying condition.

### 9.2. Do Not Fake HRIS Attributes to Block Access

To revoke access to an app, never forge `department` from Finance to Unknown or wipe a manager ID to trigger a policy Deny. Modify the **grant/assignment** at the proper source, or apply an account lock/deny policy matching the approved decision.

HRIS data must reflect **HR truth**, not be abused as an ungoverned “permission toggle.”

## 10. Sessions, SSO, and Tokens After Revocation

**IdP/SSO** can block new logins, while **application sessions, OAuth access tokens, refresh tokens, PATs, SSH keys, or certificates** may remain usable.

### 10.1. Example Timeline

~~~text
08:00  User obtains access token with production privileges, exp=09:00
08:10  Reviewer decides REVOKE production access
08:12  IAM removes group at IdP
08:14  SCIM target removes membership
08:15  Resource server checks only JWT signature/exp from old token
09:00  Access token expires if no other control exists

08:14 to 09:00: residual access may exist
unless the application re-evaluates rights or enforces blocking.
~~~

A validly signed token proves the issuer minted it; **it does not prove access remains permitted at the current instant**. Understand actual architecture: short-lived tokens, introspection, revocation, session invalidation, forced reauthentication, or per-request policy evaluation as supported.

### 10.2. Layers to Check When Recertifying Privileged Access

| Layer | Question |
| --- | --- |
| IdP/directory | Have groups/roles/assignments been removed? |
| Application | Do local roles/entitlements remain? |
| PAM | Have eligibility/JIT activations been revoked? |
| Session | Do SSH/RDP/DB/admin UI sessions still permit actions? |
| OAuth tokens | Are access/refresh tokens or grants still valid? |
| API key/PAT | Do personal credentials retain sensitive scopes? |
| Direct resource policy | Are there access paths outside IAM? |
| Effective-access test | Are disallowed actions genuinely blocked? |

Not all products support immediate cancellation of every JWT. Set risk-based **revocation SLAs** and containment where immediate revocation is infeasible.

### 10.3. Do Not Confuse ID Tokens with Access Tokens

In OIDC, an **ID token** is for authentication at the relying party, while an **OAuth access token** is for accessing the resource server. When verifying API access, never accept an ID token as a substitute credential for an access token. Token validation must check issuer, audience, signature, expiration, binding, and policy.

## 11. Revocation Across PAM/JIT and High Privileges

**Privileged Access Management (PAM)** may govern eligibility, activations, credential vaults, and brokered sessions. When a reviewer selects REVOKE on an admin right:

1. Remove **standing privileged grants** or unneeded broad roles.
2. Remove **PAM eligibility** so the user cannot request out-of-policy re-activation.
3. Revoke open **JIT activations** if invalid.
4. Terminate or restrict **privileged sessions** as supported.
5. Inspect checked-out credentials, tokens/SSH keys, or local admin accounts outside PAM.
6. Verify **actual privileged actions** are blocked.
7. Record owner, reason, timestamp, and remediation if residual access persists.

### 11.1. JIT Expiry vs. Verified Revocation

A JIT grant with `expiresAt=10:45` where a session continues until 11:00 executing `service:restart` has **not met the objective** if policy requires access to cease at 10:45. Verify target enforcement rather than only ticket or PAM UI status.

### 11.2. Break-Glass

Break-glass accounts may need to remain available for recovery when IdP/PAM fails. Recertification must evaluate:
- Why needed, who owns it.
- Who can use it and credential custody controls.
- Scope, alerting, logging, rotation, post-use review.
- Whether its access path depends on components subject to the outage.
- Which broad privileges are justified, and whether time-bound exceptions/review cycles exist.

**Never auto-delete a break-glass account** just because logs show rare usage, nor use “emergency” as an excuse for unchecked standing GlobalAdmin.

## 12. Joiner: Fixing Erroneous Grants in the First Review Cycle

In **Joiner**, HRIS/sponsors confirm identity and effective assignments. Baseline access can provision automatically via RBAC/ABAC; sensitive access requires approval.

An initial review may uncover:
- Account created in the wrong tenant.
- `Admin` role assigned instead of `Viewer`.
- Pre-start/onboarding permissions remaining after start date.
- Group assigned to an earlier employee reused.
- Target account matching email yet belonging to a different person.

**How to handle:** verify person–target binding, revoke the erroneous grant at the authoritative source, and avoid locking shared accounts or deleting the entire user when only one role needs removal. If identity correlation is wrong, prioritize **identity correlation review and containment** before destructive operations.

### 12.1. Pre-Start vs. Effective Access

An account may be created early for MFA enrollment, yet production entitlements must obey `effectiveFrom` and approvals. A review finding active production roles prior to start date warrants **blocking/fixing premature entitlements**, even if the employee is still joining.

## 13. Mover: Controlling Privilege Accumulation

**Mover** occurs when an employee changes role, department, location, or project. The classic failure is **new access added while old access stays**.

### 13.1. KEEP / REMOVE / GRANT / REVIEW

| Category | Example | Handling |
| --- | --- | --- |
| **KEEP** | `AllEmployees`. | Retain if still valid. |
| **REMOVE** | `OpsProductionOperator`. | Deprovision per `effectiveAt` and verify. |
| **GRANT** | `FinanceReportReader`. | Provision after policy/approval/SoD. |
| **REVIEW** | `CloudAdmin`, JIT exception, project support rights. | Inspect scope, expiration, and owner. |

A campaign REVOKE decision may overlap with a **Mover event**. Prevent conflicting jobs and record the source event for each change.

### 13.2. Do Not Wait for New Role Approval to Remove Old Roles

If Operations access has lost its basis, IAM must execute revocation per policy **independently** of pending Finance approvals. A 7-day handover, if allowed, must be an **exception with owner, narrow scope, and expiry**, not keeping `OpsAdmin` indefinitely.

### 13.3. SoD When Changing Duties

Moving from payment creation to approval requires checking whether `payment:create` and `payment:approve` conflict via **role hierarchy, direct grants, or groups**. Before activating the new role, **revoke and verify old privileges** per policy, or enforce explicit compensating controls/exceptions where allowed.

## 14. Leaver: Never Let Campaigns Delay Offboarding

When HRIS/contractor sources confirm an effective **Leaver**, the goal is blocking required access paths **within SLA**, without waiting for the next recertification cycle or a reviewer click.

### 14.1. Two Related Workflows with Different Triggers

- **Scheduled recertification**: periodic or risk-based review of granted entitlements.
- **Event-driven deprovisioning**: immediate execution when JML state demands, especially Leavers and sensitive Movers.

Recertification may catch past offboarding failures, yet **never replaces authoritative Leaver sources**.

### 14.2. Leavers Can Have Multiple Accounts

| Type | Control |
| --- | --- |
| IdP SSO account | Block new sign-ins per policy. |
| SCIM User/Group in SaaS | Disable account/remove entitlements and readback. |
| Local app account | Disable independent login/credentials. |
| Privileged account | Revoke admin roles, PAM eligibility, and sessions. |
| OAuth tokens/PATs/API keys | Revoke/expire per system capability. |
| SSH keys/certificates | Revoke, rotate, or block per risk. |
| Delegations/temporary grants | Cancel active grants. |
| Service/workload ownership | Hand over owner, revoke personal management rights. |

**Do not immediately delete every service account** the departed person managed if the workload still serves the business. Revoke **personal** access, assess exposed credentials, transfer ownership, and review workload privileges.

## 15. Service Accounts and Non-Human Identities in Recertification

**Service accounts, workload identities, service principals, and automation identities** may lack an HR employee counterpart while holding broad access. Reviews require an **owner/team and business purpose**.

### 15.1. Workload-Specific Review Questions

1. Is the workload still running with a confirmed business purpose?
2. Who is the current owner team/sponsor?
3. Are granted permissions broader than actually used resources/actions?
4. Are there unneeded long-lived secrets, PATs, or admin roles?
5. Can workload identity federation/managed identities or short-lived credentials be used?
6. Was the account abandoned when a former owner left?
7. Is there a rollback and test plan that avoids business disruption?

### 15.2. Example: Reducing Workload Access

~~~text
Workload: billing-etl
Current: DatabaseSuperuser across entire DB
Actual job:
  - SELECT invoice views of tenant-vn
  - INSERT summary table
  - No schema/user creation, no reading other secrets

Recertification decision: REDUCE
Desired:
  - SELECT on exact valid views/tenant
  - INSERT on exact table
  - No DDL, no role management, no read-all
  - Clear credential trust/owner/expiry
~~~

Do not delete a running account simply upon finding overprivilege. **Provision narrow access first**, test valid job operations, then revoke superuser and verify out-of-scope access fails.

### 15.3. Shared Accounts

For a `root`/`Administrator` account used by multiple people, a review row listing “account owner” is insufficient to identify actual operators. Require IAM-person binding via PAM/session brokers, credential rotation, auditing, and migration toward named privileged accounts.

## 16. Exceptions, Appeals, and Disputed Entitlements

A reviewer may mark REVOKE while the beneficiary argues access is still needed. Proper procedure is not silently dropping the decision; instead:

- Preserve the review decision and rationale.
- Allow the owner/stakeholder to submit an **appeal/new access request** with business justification.
- Re-evaluate eligibility, least privilege, SoD, and risk.
- Approve an exception per authority, scope, effective time, and compensating controls.
- Define when revocation may pause **if policy allows**.
- Audit who allowed retention and why.
- When the exception expires, revoke and readback.

**For Leavers or dangerous privileges under abuse, do not delay containment merely because an appeal is pending**, unless explicitly governed under applicable policy.

### 16.1. Needed Access Where Reviewer Lacks Data

Request evidence, escalate review, or apply safe temporary limitation. Never infer `KEEP` from reviewer non-response, especially for admin rights. For high-impact privileges, **temporary restriction/disabling** may apply when authority and policy permit while safeguarding availability.

## 17. Designing a State Machine to Prevent Premature Closure

A revocation record should reflect technical stages:

| State | Meaning | Must Not Be Interpreted As |
| --- | --- | --- |
| `REVIEW_DECIDED_REVOKE` | Certifier decided to remove access. | Target removed. |
| `PENDING_SCOPE_VALIDATION` | Identity, target, and grant source not yet verified. | Safe to delete by email immediately. |
| `READY_FOR_EXECUTION` | Desired state, scope, and owner defined. | Access gone. |
| `REVOKING` | Executing on IdP/SCIM/app/PAM. | Final API outcome. |
| `PENDING_PROPAGATION` | Source updated, awaiting sync/cache/target. | Immediately Verified. |
| `PENDING_RECONCILIATION` | Awaiting readback and effective-access checks. | All paths blocked. |
| `VERIFIED_REVOKED` | Required revocation criteria verified. | All other user access removed. |
| `ALREADY_COMPLIANT` | Target already lacked grant when checked. | No need to prove state. |
| `REMEDIATION_REQUIRED` | Access remains or error needs owner action. | Decision safely ignored. |
| `EXCEPTION_ACTIVE` | Exception has valid authority and scope/time. | Permanent retention. |
| `SUPERSEDED` | Decision replaced via audited process. | Old batch free to keep running. |

This is an **illustrative model**, not a standard SCIM or IGA status set. Products may use other states, yet must **distinguish decision, execution, and verification**.

### 17.1. State Transition Diagram

~~~mermaid
stateDiagram-v2
    [*] --> REVIEW_DECIDED_REVOKE
    REVIEW_DECIDED_REVOKE --> PENDING_SCOPE_VALIDATION
    PENDING_SCOPE_VALIDATION --> READY_FOR_EXECUTION: binding + owner verified
    PENDING_SCOPE_VALIDATION --> REMEDIATION_REQUIRED: ambiguous identity/source
    READY_FOR_EXECUTION --> REVOKING
    REVOKING --> PENDING_PROPAGATION: source updated
    REVOKING --> REMEDIATION_REQUIRED: connector/permission failure
    PENDING_PROPAGATION --> PENDING_RECONCILIATION
    PENDING_RECONCILIATION --> VERIFIED_REVOKED: desired == actual
    PENDING_RECONCILIATION --> REMEDIATION_REQUIRED: residual access
    REMEDIATION_REQUIRED --> READY_FOR_EXECUTION: remediation plan approved
    VERIFIED_REVOKED --> [*]
~~~

### 17.2. Campaign Closure vs. Remediation Closure

A recertification campaign may have **completed all decisions**, while 12 revocation tasks remain unverified. Reporting must separate:
- `reviewCompletionRate`.
- `revocationExecutionRate`.
- `verifiedClosureRate`.
- `overdueResidualAccessCount`.

Never claim “100% access certified” as evidence that 100% of unneeded access was revoked on time.

## 18. Idempotency, Concurrency, and Race-Condition Handling

IdP, SCIM, and application APIs are often asynchronous. Revocation operations must support **safe retries**, preventing mis-writes or unintended permission changes.

### 18.1. Error-Prone Scenarios

| Scenario | Consequence | Control |
| --- | --- | --- |
| Connector timeout after target removed membership. | Retry may fail with not-found. | Readback state before retry; treat compliant target as workflow success. |
| One reviewer REVOKEs while a manager approves a different new request. | Wrongly removes new valid assignment or re-adds old one. | Separate grant sources and policy versions; re-evaluate desired state. |
| Mover event and campaign revoke same group concurrently. | Two competing jobs or duplicate patches. | Idempotency key, target state reconciliation. |
| Group membership changes concurrently. | Stale snapshot PUT deletes someone else's member. | Targeted element PATCH, concurrency/ETag if supported. |
| Account email gets reused. | Revokes wrong new user. | Stable target ID and authoritative identity binding. |
| Leaver reaches cutoff while exception pending. | Departed user keeps role. | JML state prevails per policy; containment and cancel stale task. |
| Directory sync re-adds user to dynamic group. | Access returns an hour later. | Fix policy/attribute source; monitor re-grants. |
| Reviewer edits decision after command ran. | Conflicting workflow state. | Immutable decision events, supersede + new grant request. |

### 18.2. Desired-State Reconciliation Principle

Conceptual loop:

~~~text
for each revocationTask:
    verify task targets a current identity and target account
    desired = evaluateCurrentAuthorizedAccess(
        lifecycle, approvedAssignments, reviewDecision, exceptions
    )

    actual = readTargetGrantsAndRelevantSessions(task.target)

    if actual already meets desired:
        record ALREADY_COMPLIANT or VERIFIED_REVOKED with evidence
        continue

    plan = calculateScopedRemovals(actual, desired, task.reviewScope)
    validate owner, SoD, target version, concurrency
    execute changes through authoritative source
    read target state again
    if effectiveAccessMatchesPolicy:
        record VERIFIED_REVOKED
    else:
        record REMEDIATION_REQUIRED with owner and deadline
~~~

This is **conceptual pseudocode**, not directly runnable code. Many targets lack APIs to list every credential/session or test every permission; design evidence suited to each system without pretending absolute verification.

### 18.3. Never Use PUT of a Group Array from a Stale Snapshot

If a group has 50 members and a reviewer requests removing 1 person, sending `PUT Group` replacing all `members` from an old snapshot can delete newly added members or re-add someone just removed. Where supported, use **targeted PATCH remove**; when replacement is unavoidable, enforce **version/`If-Match`, reconciliation, and readback**.

### 18.4. Do Not Retry Infinitely

For `401/403`, check credentials/scope; for `429`, apply backoff and rate limits; for timeouts/5xx, read back target state before retrying. Maintain **retry budgets, idempotency, dead-letter/remediation queues**, and owner escalation.

## 19. Verifying Access Is Gone: What to Read and What to Test

### 19.1. Two Verification Layers

**Configuration readback**: grant/account/group/token state on the target reflects desired state.

**Effective-access verification**: an action **previously granted** is now **denied per policy**, not merely hidden in the UI.

| Access Type | Appropriate Readback | Additional Verification |
| --- | --- | --- |
| SCIM Group member | `GET /Groups/{id}` and corresponding members. | App role mapping/effective permission. |
| IdP group | Group membership at IdP and target sync. | New claims/sessions, app access. |
| Local app role | App-specific permission API/admin state. | Denial of out-of-scope actions. |
| Cloud resource grant | Effective IAM policy/role bindings. | Authorized resource-level authorization test. |
| PAM/JIT | Eligibility, activation, session state. | Admin action fails after revocation. |
| API key/PAT | Credential state/revocation log. | Safe test with designated key, if policy allows. |
| Workload role | Service principal/DB grants and owner. | Valid job still works, overprivileged actions denied. |

**Never attempt unauthorized logins, take someone else's credentials, or send destructive requests just to “verify.”** Use sandboxes, authorized test accounts, policy simulation, target logs, and controlled negative tests. For sensitive production privileges, choose evidence that avoids outages or data leaks.

### 19.2. Test Both Positive and Negative Cases

When downgrading `GlobalAdmin` to `ReportReader`:
- **Positive:** user can still read reports within valid scope.
- **Negative:** cannot edit roles, cannot read out-of-tenant data, and cannot run admin actions.
- **Session:** old tokens/sessions cannot bypass the revocation decision.
- **Timing:** access must be blocked before SLA/effective deadline.

A check looking only for increased `403` responses risks **over-revocation** and breaking legitimate duties.

## 20. Audit Evidence and Decision Traceability

Every revocation task should explain:

- **Who** decided REVOKE and under what authority?
- **Which access** in which tenant/resource?
- **Why** justification ended: Mover, Leaver, stale entitlement, SoD, privilege risk?
- **When** decided and due?
- **Which grant source** was modified?
- **Which executor/connector** executed it?
- **What did the target report**, and were there errors/propagation delays?
- **Does actual effective access** now match policy?
- **If not**, who is the owner, what is the remediation, and what is the SLA?

### 20.1. Illustrative JSON Audit Record

~~~json
{
  "campaignId": "AR-2026-Q4-FINANCE",
  "reviewDecisionId": "DEC-4281",
  "revocationTaskId": "REV-2026-0881",
  "decision": {
    "type": "REVOKE",
    "reviewerIdentityId": "person-320",
    "approvedAuthorityRef": "finance-app-owner",
    "decisionTime": "2026-11-23T09:00:00+07:00",
    "reasonCode": "MOVER_OLD_ACCESS"
  },
  "subject": {
    "iamIdentityId": "person-2048",
    "targetAccountId": "u-9008"
  },
  "target": {
    "system": "analytics-app",
    "tenant": "tenant-vn",
    "grantType": "GROUP_MEMBERSHIP",
    "groupId": "g-prod-23"
  },
  "execution": {
    "sourceOfAuthority": "analytics-scim",
    "idempotencyKey": "rev-2026-0881-v1",
    "result": "PATCH_ACCEPTED",
    "requestId": "scim-patch-901"
  },
  "verification": {
    "groupMembership": "ABSENT",
    "effectiveAccess": "DENIED_AS_REQUIRED",
    "verifiedAt": "2026-11-23T09:05:00+07:00",
    "status": "VERIFIED_REVOKED"
  }
}
~~~

**This is an illustrative internal schema**, not a standard SCIM/IGA audit format. `effectiveAccess` may be marked Verified only when designed evidence exists. Never write access tokens, passwords, OTPs, private keys, secrets, or unnecessary PII into events.

### 20.2. SoD and Log Integrity

An access administrator must not arbitrarily alter review decisions or delete logs after granting themselves access. Separate approver/executor/auditor per risk, protect immutable/event history, and audit delegations and exceptional overrides.

## 21. Metrics and Measuring True Closure

| Metric | Suggested Definition | Pitfall |
| --- | --- | --- |
| **Review completion rate** | Review rows with valid decisions / total rows to review. | Does not measure revocation. |
| **Revoke decision rate** | REVOKE decisions / completed decisions. | High is not inherently better; depends on baseline quality. |
| **Execution success rate** | Tasks with successful target operation / tasks to run. | HTTP 200 does not prove access ended. |
| **Verified revocation rate** | Tasks with readback and verification / tasks to revoke. | Do not count `ALREADY_COMPLIANT` without evidence. |
| **Revocation latency** | From effective due time until actual access blocked per policy. | Do not use reviewer click time as blocked time. |
| **Overdue privileged revocations** | Privileges past SLA not yet Verified. | Must stratify risk/containment. |
| **Re-grant recurrence** | Revoked grants reappearing against desired state. | Could stem from dynamic groups or broken source mapping. |
| **Access drift count** | Current grants outside desired state post-review. | Do not omit direct grants or nested/privileged roles. |
| **Incorrect revocation incidents** | Wrongful removal of valid users/access. | Do not optimize solely for REVOKE count. |
| **Unowned service identities** | Non-human accounts lacking valid owners. | Does not imply deleting all workloads. |
| **Unverified session/token residual** | Tokens/sessions usable past revoke deadline. | Do not check IdP login alone. |
| **Exception overdue count** | Exception rights past expiry still unresolved. | Do not let exceptions become standing rights. |

### 21.1. Distinguishing SLAs and Technical Wait Times

Track separately:
- `decisionToExecution` — reviewer picks REVOKE until connector sends command.
- `executionToPropagation` — source update until target sync.
- `propagationToVerification` — target update until verification.
- `deadlineToClosure` — whether access was blocked on time.

High privileges or Leavers typically need **tighter SLAs** than low-sensitivity read entitlements; there is no single threshold valid for every enterprise. **Organizational requirements and target capabilities** must drive deadlines and containment.

## 22. End-to-End Scenario: REVOKE Decision After Mover

**Context:** An enterprise uses HRIS, IAM/IGA, IdP/SSO, and a SCIM-capable Analytics app. Lan has IAM identity `person-2048` and Analytics account `u-9008`. Previously Lan was in Operations and held membership in `ops-prod-deployers`. HRIS recorded Lan moving to Finance, yet the review cycle found the old group still active.

### 22.1. Review Decision

The app owner sees:
- Lan is now in Finance.
- Grant `ops-prod-deployers` no longer has a valid Operations assignment.
- The role carries production deployment permissions.
- No active handover exception exists.

The app owner picks **REVOKE**, attaching decision ID, target Group ID, and a risk-based deadline.

### 22.2. Planning

IAM verifies:
- `person-2048` binds to `u-9008` in the right target/tenant.
- Which SCIM/IdP source manages the grant.
- Whether any direct cloud role or nested group also grants deploy access.
- Whether any PAM JIT activation, access token, or SSH key is active.
- Which Finance entitlements still need retention.

Goal: **lose production deploy**, **keep Finance report read**.

### 22.3. Execution

The connector removes membership at the authoritative source rather than sending a full-group snapshot PUT. If a dynamic group rule still puts Lan into the group, fix the **attribute/policy source** properly. Never delete the entire team's group.

### 22.4. Verification

- IdP/source group no longer contains Lan.
- SCIM target Group membership is absent.
- Effective app/cloud deploy permission no longer exists via other paths.
- Tokens/sessions/PAM grants are checked per risk.
- Lan can still use Finance Reader within scope.
- Evidence has owner/timestamp; remediation opens if drift exists.

### 22.5. If Access Reappears

Two days later, reconciliation detects direct grant `production:deploy` was re-added by legacy automation. This is **re-grant recurrence**, unfixable by endlessly repeating Group PATCHes. Locate the **source automation/policy mapping**, stop out-of-policy provisioning, and audit why the role was re-added.

### 22.6. Lesson

**A right review is insufficient if enforcement is flawed.** Grant source, identity binding, role hierarchy, sessions/tokens, and automation re-grants must be examined together so revoked access **does not reappear on its own**.

## 23. Operational Checklist and Self-Check Exercises

### 23.1. Checklist to Close a REVOKE Decision

- [ ] Decision includes campaign ID, reviewer authority, scope, timestamp, and reason.
- [ ] Exact beneficiary IAM identity and target account/tenant are known.
- [ ] Grant-specific revocation is distinguished from effective-access revocation.
- [ ] Review snapshot and current HR/JML assignments are checked.
- [ ] Direct roles/groups, nested/dynamic memberships, role hierarchies, and resource policies are traced.
- [ ] Valid privileges from other assignments are checked before removal.
- [ ] Authoritative source is used so access is not re-provisioned.
- [ ] For REDUCE, valid narrow access is provisioned/tested before cutover where appropriate.
- [ ] Privileged/PAM eligibility, activations, and active sessions are assessed.
- [ ] OAuth/PATs/API keys, local accounts, credentials, and IdP/SSO sessions are assessed per risk.
- [ ] SCIM/API calls use verified authorization, target ID, idempotency, and concurrency guards.
- [ ] Connector HTTP 200 is not treated as proof access ended.
- [ ] Resource readback and effective permission checks run at target.
- [ ] Positive tests protect valid rights; negative tests block unjustified actions.
- [ ] On target failure, owner, retry budget, containment, and remediation SLA exist.
- [ ] Mover revoke track does not wait on grant track; Leaver executes immediately per authoritative event.
- [ ] Exceptions have approver, scope, expiration, and audit, never indefinite.
- [ ] Service/workload identities follow separate owners/lifecycles and are not deleted because human owner left.
- [ ] Decision, source, executor, action, evidence, and verified timestamp are recorded.
- [ ] `VERIFIED_REVOKED` is marked only when required target state criteria pass.
- [ ] Post-review reconciliation detects direct grants and re-grant recurrence.

### 23.2. Exercise A — Revoke Role While Keeping Valid Read Access

Lan holds direct `ReportReader` from project A and `ReportEditor` from project B, where Editor inherits Reader. A reviewer REVOKEs project A's grant. Afterwards, Lan can still read reports. Is this an error? Distinguish **grant-specific** vs. **effective-access-specific** revocation.

### 23.3. Exercise B — SCIM Group PATCH Does Not Resolve Direct Access

IdP removed `ops-prod-deployers` and the SCIM target reports membership absent, yet Lan still deploys to production via a cloud resource policy. List the **grant paths** to inspect and target evidence needed to close the task.

### 23.4. Exercise C — Stale JWT After Revoke

An access token containing role `ReportExporter` has 40 minutes remaining. IAM removed the role at the target, yet the resource server checks only signature/`exp`. Why has the REVOKE decision not succeeded in terms of **effective-access revocation**? Design short-term and long-term controls.

### 23.5. Exercise D — Mover and Stale Review Snapshot

A campaign snaps data at the start of the month, and a reviewer REVOKEs `project-alpha:read` due to a department transfer. Meanwhile, the user receives approval for a valid new assignment in project-alpha. How do you revoke the **old grant** without deleting the justified new access?

### 23.6. Exercise E — Leaver Does Not Wait for Quarterly Review

HRIS emits an immediate Leaver while the review period ends next month. Which steps must IAM trigger? Why must it not wait for reviewer re-confirmation to disable IdP, local accounts, and PAM sessions?

### 23.7. Exercise F — Service Account Owner Leaves

Workload `billing-etl` holds `DatabaseSuperuser`. Its employee owner leaves, yet the service keeps running. Design how to **hand over ownership, check credential exposure, narrow DB rights to the exact tables and scope, test valid jobs, and then revoke admin**.

### 23.8. Exercise G — Dynamic Group Re-Adds Access

A reviewer decides REVOKE and the connector removes membership, yet the next day an IdP dynamic rule re-adds the user because `department=Operations` is stale. Which source must be updated? Who is responsible for investigating stale attributes and re-provisioning?

### 23.9. Exercise H — Stale Snapshot PUT Corrupts Group

The connector fetches 50 members at 09:00, a reviewer wants to remove one person, and it sends a PUT with 49 members at 09:20. Meanwhile, the owner added two valid members. Why can that operation wipe out others' memberships? How should PATCH, ETag/`If-Match`, and readback be used?

### 23.10. Exercise I — Measuring Campaign Quality

A campaign has 100% of rows decided by reviewers, yet only 80% of REVOKE tasks have target readback and 10 high privileges are overdue. Can “100% of unnecessary access revoked” be reported? Design separate dashboards for **decision, execution, verification, and overdue residual access**.

**Key Takeaway:** **Access revocation in Access recertification** is a **closed-loop** process from the certifier's decision to the **exact grant/grant path** at the target, not a checkbox action in a review table. Verify **identity/account binding, role/group/direct grants, RBAC inheritance, ABAC context, IdP/SSO, SCIM, PAM, credentials/sessions/tokens, and current JML status**, avoiding wrongful removal of valid rights or re-provisioning from other sources. Only when **desired state matches actual effective access** per appropriate criteria—supported by **readback, audit, and remediation ownership**—is a REVOKE decision considered complete.
