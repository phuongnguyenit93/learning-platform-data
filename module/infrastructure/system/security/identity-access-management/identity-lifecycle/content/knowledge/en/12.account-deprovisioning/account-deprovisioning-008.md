# Remediating Ownerless Accounts: Identification, Accountability, and Safe Revocation in IAM

An **ownerless account** is an account existing in a system for which the organization **cannot identify a person or unit validly accountable** for maintaining, authorizing, monitoring, and ending that account's lifecycle. This is a core issue of **account deprovisioning**: accounts lacking owners easily remain active after employees resign, contractors finish engagements, applications retire, or project teams disband.

However, **merely missing an `ownerId` field does not mean an account must be deleted immediately**. A user account may still be accurately linked to an active employee while the application management record lacks an owner; a service account may be running a critical production process even though its creator has left the organization. Conversely, an account with an owner assigned on paper can still represent **residual access** if that owner no longer holds authority or the usage basis is no longer valid.

This lesson belongs to the **Account deprovisioning** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. It situates ownerless-account remediation across **Joiner–Mover–Leaver (JML)**, connecting HR/contract data, **IdP, SSO, SCIM, RBAC/ABAC**, human identities and service accounts, reviews, and audit evidence.

**Central message:** The goal is not "filling in the owner column," but **proving the account has a valid subject and purpose, an actually accountable party, right-sized permissions, and a revocation mechanism when eligibility ends**. If this cannot be proven, reduce risk and handle per policy while ensuring essential services are not accidentally broken.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **ownerless account**, **orphan account**, identity-uncorrelated account, and valid account missing metadata.
2. Identify subject types, grant sources, and accountable parties for human accounts, machine accounts, emergency accounts, and partner-federated accounts.
3. Detect suspect accounts by reconciling across **HR/VMS, IAM, IdP, target apps, service catalogs, vaults, and logs**, rather than inspecting a single data field.
4. Evaluate risk and operational dependencies to choose among **owner re-verification, ownership transfer, privilege reduction, temporary suspension, credential revocation, or deprovisioning**.
5. Design a remediation workflow with **accountable assignees, deadlines, approvals, mitigating controls, and readback outcomes**.
6. Analyze lifecycle failures that cause ownerless accounts and propose preventive controls across **Joiner, Mover, and Leaver**.
7. Assess completion via effective permissions, session/token states, target application status, and audit evidence.

## 2. Account, Subject, and Owner Are Distinct Concepts

To remediate accurately, separate four entities:

| Concept | Question to Answer | Example |
|---|---|---|
| **Subject / identity** | Which person or workload does the account represent? | Employee Minh; invoice-sync job |
| **Account** | Access record in which system? | User in IdP, Git, cloud, database |
| **Owner** | Who is accountable that the account remains needed and governed? | Application manager, sponsor, service owner |
| **Entitlement** | What can the account do, and on which resources? | Read Project A data; run jobs on staging |

One person can have multiple accounts. One application can have multiple service accounts. An owner may be a **designated individual or a role/unit with clear accountability mechanisms**, per policy, provided an authorized party exists to respond and approve. Avoid setting `owner=IT` if "IT" has no intake team, handover process, or clear approver.

### 2.1. Easily Confused Forms of "Ownerless"

| Form | Description | Example | Investigation Direction |
|---|---|---|---|
| **Owner metadata missing** | Owner field empty / unsynced | App account has valid user, yet catalog owner is blank | Check mappings, metadata sources |
| **Owner departed** | Owner left the organization or changed roles | Service account custodian resigned | Find successor, review credentials and permissions |
| **Owner unresponsive** | Owner named, yet cannot confirm need | No one accepts responsibility for an old job | Escalate and assess dependencies |
| **Identity correlation missing** | Account not mapped to exact subject | Local user lacks `personId` or external ID | Resolution, reconciliation, and verification |
| **Orphan account** | No confirmed valid subject/relationship or purpose remains | Account of contractor whose contract expired | Consider revocation per policy |
| **Stale entitlement** | Account remains valid, yet a permission lacks basis | Transferred employee still keeps old role | Revoke permission without deleting account |
| **Unowned workload credential** | Secret/API key still works, unclear who manages it | Pipeline key after project shutdown | Trace workload, owner, and secret lifecycle |

**Do not conflate:** missing an owner is a **risk signal**; an orphan account is a substantiated conclusion of **lacking a valid subject/purpose or relationship**. Verify before making a final decision.

## 3. Why Do Accounts Become Ownerless?

Recurring scenarios across the IAM lifecycle include:

- **Joiner:** Accounts created manually without recording identity, sponsor, or service owner.
- **Mover:** Employee changes departments; machine accounts stay tied to old manager, new owner never transferred.
- **Leaver:** Account owner or sponsor leaves the organization, yet secondary accounts bypass revocation flows.
- **Contractor/partner changes:** Contract expires while federated identities persist or local accounts go uninventoried.
- **System migrations:** Legacy accounts migrated to new systems lose `externalId`, owner, or grant source.
- **Application retirement:** Service partially shut down while cloud accounts, API keys, or backup automation remain.
- **Incomplete integrations:** SCIM syncs users in App A yet lacks support for local accounts in App B.
- **Shared access:** Multiple people share credentials, preventing attribution of actions or accountability.
- **Catalog drift:** CMDB, IAM, and vaults use different names for the same service or owner.

One account can suffer multiple issues simultaneously: for instance, departed owner, broad admin rights, and non-expiring tokens. In such cases, do not merely patch metadata; evaluate **all actual access capabilities**.

## 4. Valid Owners for Each Account Type

Do not apply the same owner rule to every account. Classify first.

| Account Type | Common Owner and Authoritative Source | Critical Conditions |
|---|---|---|
| **Employee account** | HR employee identity; manager and application owner per duty | Active employment relationship, role-appropriate permissions |
| **Contractor account** | Individual identity, contract, sponsor, and app owner | Expiration date, valid sponsor, project scope |
| **Partner/federated account** | Partner organization and internal sponsor, relying system | Federation trust, mapping, and internal access term |
| **Service account** | Service owner, operations team, and workload catalog | Machine purpose, technical owner, credentials/permissions |
| **Break-glass account** | Designated authorized security/operations unit | Emergency usage procedure, credential protection, periodic checks |
| **Shared/legacy account** | Interim accountable app owner and phase-out/control plan | Assess traceability and replacement with individual accounts |
| **Privileged admin account** | Human subject or system owner per PAM policy | Privilege scope, approvals, sessions, and auditing |
| **Automation/bot account** | Workflow owner and credential administrator | Do not confuse the bot with the employee who built it |

### 4.1. The Owner Is Not the "Account Creator"

A DevOps engineer creates the service account `svc_invoice_sync` to run a job. After that engineer changes jobs, **the service account may still be needed by the system**, but ownership must tie to the **active service and accountable unit**, not permanently to whoever ran the CREATE command.

### 4.2. Owner Differs from User

An external contractor uses an account backed by an internal sponsor. The user is the contractor, while the sponsor is the person holding business accountability inside the organization. The two roles have different responsibilities. Transferring sponsors does not necessarily mean issuing a new identity; verify relationships and permissions.

### 4.3. Emergency Accounts Must Be Specially Governed

Break-glass accounts may not tie to an everyday user, yet **must not be ownerless from a governance standpoint**. An authorized group/role with specific custodians, usage procedures, and checks for credentials, logs, and alerts is required. Do not automatically delete this account merely because no employee ID is visible; assess emergency-readiness requirements.

## 5. Detecting Ownerless Accounts

Reliable detection requires **cross-source reconciliation** and confidence scoring, rather than scanning an empty column and auto-disabling everything.

### 5.1. Reconciliation Sources

| Source | Useful Information | Limitations to Remember |
|---|---|---|
| **HR** | Employee status, manager, Mover/Leaver changes | Does not always cover contractors or workloads |
| **VMS / Contracts** | Sponsor, engagement, contractor expiration date | Does not prove all application accounts were revoked |
| **IAM/IGA** | Identity–account mapping, roles, requests, certifications | May miss out-of-band provisioned accounts |
| **IdP/SSO** | Accounts, groups, federated identities, login status | Does not fully cover local accounts and app tokens |
| **Target apps / SCIM/API** | Actual users, roles/groups, status, external ID | Connector capabilities and states may vary |
| **Cloud / Git / databases** | Local accounts, service principals, keys, ACLs | Must distinguish machine identities, admins, and users |
| **CMDB / service catalog** | Service owner, dependent systems, operational status | Catalog data may be stale |
| **Secret manager / vault / PAM** | Credentials, owners, rotation, secret access rights | May not know if secret copies were extracted |
| **Access logs** | Last used, source address, called services | Infrequent use does not prove the account is unneeded |

### 5.2. Detection Rules

Suggested conditions can include:

1. `ownerId` is empty, owner does not exist, or owner is in Leaver status.
2. Account cannot be mapped to a valid `personId`, engagement, or workload ID.
3. Manually created account lacks request, sponsor, or service owner.
4. Account remains active after employment relationship and permitted period ended.
5. Service account lacks a current owner or its service is retired.
6. Privileged permissions remain active without an owner/approval log.
7. Accounts and tokens persist even though the application catalog shows retirement.
8. Owner is recorded as a generic group lacking an accountable assignee and review process.

These rules produce an **investigation list**; they are not sufficient to determine every account must be deleted. Verify **exact account ID, target system, and source data** before taking disruptive action.

### 5.3. Detection Report Example

~~~text
Account inventory snapshot:
------------------------------------------------------------
target        accountId        owner        status
------------------------------------------------------------
CRM           CRM-2028         (null)       ACTIVE
Git           git-binh         U-1040       ACTIVE
Cloud         svc-reporting    U-0912*      ACTIVE
VPN           vpn-external-7   sponsor-X*   ACTIVE

* U-0912: left the organization
* sponsor-X: engagement expired

Outcome:
- CRM-2028: check identity mapping/owner metadata
- git-binh: check role and engagement, insufficient basis for orphan yet
- svc-reporting: find replacement service owner, assess secrets
- vpn-external-7: prioritize verifying expiration and revoking permissions
~~~

Evaluation rules should rely on **stable technical identifiers** (`accountId`, `personId`, workload ID) rather than display names or emails alone.

## 6. Risk Triage and Remediation Prioritization

Not all ownerless accounts carry equal risk. Consider **effective permissions, exposure, identity status, credential type, and impact of blocking the account**.

| Factor | Assessment Guidance |
|---|---|
| **Privileges** | Admin, production, ability to create users/secrets, access to sensitive data |
| **External reachability** | Internet, VPN, federation, public API endpoints |
| **Contract/user status** | Leaver, expired contractor, invalid sponsor |
| **Credential type** | Shared passwords, long-lived API keys, SSH keys, user-created tokens |
| **Usage evidence** | Anomalous activity, recent usage, request origin |
| **Production dependency** | Finance jobs, backups, CI/CD, customer-facing services |
| **Revocability** | API/readback available, manual-only, un-cancellable active sessions |
| **Owner and inventory quality** | Unclear subject, missing service mapping, unverifiable source |

An expired contractor's user account holding admin access to an Internet-facing system typically warrants **high priority for early protection and revocation** per policy. A service account running production backups that lost its owner also merits high priority, yet **hasty disablement** could eliminate data recovery capabilities. Simultaneously **reduce credential risk and verify dependencies**, rather than applying one uniform action everywhere.

### Never Use "No Recent Logs" as the Deletion Decision

A job may run quarterly; break-glass accounts are used only in incidents; systems may have incomplete logging. **Observed inactivity** is a useful signal, yet does not prove **absence of dependencies or future need**. Cross-check run schedules, dependencies, service owners, and logging coverage.

## 7. Safe Remediation Workflow From Discovery to Closure

~~~mermaid
flowchart TD
    A["Inventory / access review<br/>detects suspect account"] --> B["Collect account ID, target,<br/>subject type, permissions, logs"]
    B --> C{"Identity / workload<br/>and valid source identifiable?"}
    C -->|No| D["Investigate, classify risk,<br/>and check dependencies"]
    C -->|Yes| E["Reconcile owner,<br/>engagement, and purpose"]
    D --> E
    E --> F{"Still needed and authoritative<br/>owner confirms?"}
    F -->|Yes| G["Transfer/assign owner properly<br/>re-review permissions and expiration"]
    F -->|No| H["Plan revocation<br/>and protect related services"]
    F -->|Unclear| I["Escalate, bound risk,<br/>and hold pending state"]
    I --> F
    G --> J["Execute via IdP/SCIM/API/PAM<br/>or controlled process"]
    H --> J
    J --> K["Read back account state,<br/>entitlements, sessions, credentials"]
    K --> L{"All conditions<br/>and evidence met?"}
    L -->|Yes| M["Save decision and audit<br/>close finding"]
    L -->|No| N["Track errors/exceptions<br/>owner and deadline"]
    N --> J
~~~

**Note:** The `Unclear` branch must never default to "keep indefinitely." The item must have an assigned investigator, review milestone, and risk-proportional mitigating controls.

### Step 1 — Lock Investigation Scope

Record which system holds the account, the account ID, current status, grant source, account type, current owner evidence, and reason flagged. Avoid modifying/deleting before knowing precisely **which object is being affected**.

### Step 2 — Recover Subject or Workload Context

- For human accounts, cross-check mappings from IdP, HR/VMS, requests, and target accounts.
- For federated users, check external subject ID and internal sponsor; do not infer from partner emails.
- For service accounts, inspect service catalogs, workload configs, pipelines, job schedules, dependencies, vaults, and runbooks.
- For break-glass accounts, cross-check emergency account policies and special custodians.

If an account was **improperly reused** or shows conflicting mappings, route to investigation. Never merge identities or assign an existing account to a new person solely due to a matching username.

### Step 3 — Determine the Business Decision

Three common paths exist:

1. **Keep and fix ownership:** Account is still needed, a valid owner accepts accountability, and permissions are reviewed.
2. **Restrict / temporarily suspend during investigation:** Insufficient data, high risk, or need to stop abuse while unable to safely terminate the entire account yet.
3. **Revoke / deprovision:** No remaining valid need or relationship; apply revocation per urgency and dependencies.

An account may be kept while overly broad **entitlements** are revoked immediately. The owner decision and the permission decision are **two separate steps**.

### Step 4 — Execute and Verify

Update owner, expiration, and permissions through authoritative management systems; sync where needed and **read back state at the target**. For deprovisioning, check sessions/tokens, direct permissions, credentials, and independent access paths.

### Step 5 — Save Evidence and Prevent Recurrence

Close the finding once the decision is executed and proven; simultaneously fix root causes like missing SCIM mappings, workflows failing to transfer ownership, or service catalogs lacking successor owners.

## 8. Remediation Decision Matrix by Account Type

| Situation | Usually Appropriate Handling | Criteria to Decide |
|---|---|---|
| Human user account active, HR confirms actively working, owner field blank | Re-link identity/manager and review permissions | Prove right person and access basis |
| Departed person's account, no valid engagement remains | Disable/deprovision, revoke permissions and sessions/tokens | Verify account belongs to exact person per policy |
| Contractor contract expired, local account remains | Revoke or suspend per end milestone, reconcile | Contract/sponsor source and target |
| Service account running production, owner resigned | Appoint new owner, evaluate permissions and credentials, handover plan | Confirm workload, dependencies, accepting owner |
| Service account for retired project, no confirmed dependencies | Revoke credentials/permissions and deprovision after checks | Evidence of no further need and evaluated impact |
| Break-glass lacking employee ID | Confirm special governance owner; verify controls and logs | Emergency account policy |
| Shared admin account without personal attribution | Restrict risk and plan replacement with individual identities | Dependencies, management/PAM capability |
| Account has listed owner who denies accountability | Escalate and recheck source, temporarily restrict per risk | Do not assume listed owner is valid |
| Account retains old project entitlements while subject still works | Revoke old permissions, keep valid account | Determine grant provenance and new duties |

## 9. How to Transfer Ownership Properly

For accounts still needed, **transferring ownership** is a governance transaction requiring confirmation, not randomly typing a name into a metadata field.

### 9.1. Criteria for Selecting a New Owner

- Holds **authority** over the application, service, or task using the account.
- Capable of **confirming purpose, permission scope, duration, and operators**.
- Accepts accountability for handling access reviews, incidents, credential changes, and deprovisioning.
- Does not violate **Segregation of Duties (SoD)** or approval rules.
- Has a succession mechanism when that person changes roles or leaves the organization.

For service accounts, ownership should connect to the **active service** and an operationally capable team, not merely whoever wrote the script. For contractors, the new sponsor must be confirmed via contract/project processes, not arbitrary user selection.

### 9.2. Transfer Steps

1. Confirm account ID, account type, and resources the account accesses.
2. Gather remaining justification, duration, and critical dependencies.
3. Identify the new owner from an authoritative source and process.
4. New owner **accepts responsibility**; additional approvals if policy requires.
5. Update owner in the **authoritative data source**, then sync to IAM, catalog/vault as appropriate.
6. Review and remove permissions exceeding need; handle secrets, passwords, certificates, and tokens per risk.
7. Verify the owner displays accurately in required systems and complete related actions.
8. Schedule review or expiration; store decision evidence.

**Never treat transferring owner as "case closed."** If the account still holds unneeded admin rights, exposed secrets, or an unidentified workload, those issues must still be resolved.

## 10. Remediating Ownerless Service Accounts

Service accounts combine **high risk with high operational impact**. An ownerless account may be running backups, pushing data, executing CI/CD, reading secrets, or calling production APIs. Blind deletion/disablement can bring services down.

### 10.1. Investigating Dependencies

Determine:

- Which workload, container, VM, pipeline, or job uses the account?
- Which systems/resources does the account call, and over what protocols?
- Are there infrequent schedules, month-end batches, or disaster-recovery procedures?
- Where are credentials stored? Vault, secret manager, config files, or deployment systems?
- Who can view, copy, reissue, or rotate credentials?
- Is a replacement account or safer workload identity mechanism supported by the platform?
- Are current permissions broader than the intended purpose?

Log data only assists analysis; **lack of logs does not prove an account is safe to delete**.

### 10.2. Practical Remediation Order

A controlled approach:

1. Assign an **investigation owner** and risk rating immediately upon detection.
2. Confirm dependent systems, business purpose, and future operational owner.
3. Remove unnecessary permissions if possible without disrupting valid functionality.
4. Hand over ownership, documentation, and credential management procedures to the custodian.
5. Assess whether the departed person may hold copies of old secrets; **rotate/revoke** per risk level and non-disruptive plan.
6. If the account is no longer needed, schedule disablement/revocation per approved change and verify dependent apps.
7. Read back account, permissions, secret/version, job status, and audit evidence.

**Technical preferences where appropriate:** Workload identity or short-lived credentials, environment-scoped least privilege, controlled rotation, separating secret administration from application usage rights.

### 10.3. Machine Accounts Must Not Become Human Accounts

Do not attach a new employee's `personId` as the "subject" of a service account just to give it an owner. Separate **machine subject / workload ID**, **accountable owner**, and **authorized administrators**. These links have different lifecycles.

## 11. IdP, SSO, SCIM, and Local Accounts: Why Fixing Just One Place Fails

An ownerless account may appear in the IdP while **missing from the IAM catalog**, or conversely exist only locally inside an application.

~~~mermaid
flowchart LR
    H["HR / VMS / engagement source"] --> I["IAM / IGA<br/>Identity + account mapping"]
    C["Service catalog / CMDB<br/>Workload + owner"] --> I
    I --> D["IdP / SSO<br/>Accounts + groups"]
    I --> S["SCIM / API / alternate flow"]
    D --> A["Apps and data<br/>Local accounts + entitlements"]
    S --> A
    A --> R["Readback & reconciliation<br/>Actual state"]
    R --> I
    I --> V["Audit / review<br/>Owner, decision, expiry"]
~~~

Capabilities and limitations:

| Component | What Does It Support? | What Can It Not Automatically Guarantee? |
|---|---|---|
| **IdP** | Authentication, accounts, groups, attributes | Does not cover all app accounts and credentials |
| **SSO** | Trusted identity sessions across apps | Does not automatically create owners or revoke all sessions |
| **SCIM** | Syncs users/groups where app supports it | Does not always cover local admins, API keys, direct ACLs, sessions |
| **RBAC** | Binds permissions to roles | Does not prove the role still has a valid purpose |
| **ABAC** | Evaluates attributes and context | Wrong attributes / stale owners cause wrong decisions |
| **PAM / vault** | Manages privileges, secrets, sessions | Does not replace workload inventory and owner decisions |
| **Target app** | Effective permissions and actual user state | May contain accounts/permissions outside IAM |

### 11.1. Owner Is Not a Standard Attribute in Every System

Many applications lack an arbitrary owner field or do not support syncing owner metadata via SCIM. In such cases, the **ownership management source** may reside in IAM/IGA or a catalog, linked to target accounts by stable IDs. Do not force unsupported fields into arbitrary mappings that cause automated data loss.

### 11.2. Actual Deprovisioning

If an account requires revocation:

1. Identify the exact target account from verified mappings.
2. Send disable/delete or revoke commands per the system's API and policy.
3. Inspect related groups, roles, direct grants, tokens, keys, and sessions.
4. Read back state in the application, not merely checking whether the request was sent.
5. Store outcomes and handle partial failures.

**Disable does not mean deleting data**, and **deleting a user does not mean deleting every independent credential**. Retaining or deleting records must follow retention policies and business obligations.

## 12. Permissions and Auditing After Finding an Owner

An account whose ownership was transferred while still holding permissions beyond its purpose is not yet fully remediated. Evaluate:

- **RBAC:** Which roles are assigned? Did the new owner confirm necessary roles?
- **ABAC:** Are `status`, `project`, `environment`, `region`, and `expiry` attributes accurate?
- **SoD:** Do the owner and approver have a Segregation of Duties conflict?
- **Direct permissions:** Are there ACLs/resource policies, nested groups, shared permissions, or local accounts unrecorded by IAM?
- **JIT/PAM:** Do any short-lived privileged rights have unexpected remaining duration/active sessions?
- **Credentials:** Can old tokens/SSH keys/certificates continue working after the owner changed?

### Example of Effective Permissions

~~~text
Account: svc-invoice-export
Old Owner: U-0788 (resigned)

Grants:
  - storage.invoice.read@production   (needed for current job)
  - storage.customer.export@production (no current justification)
  - cloud.project.admin                (directly granted role)

Conclusion:
  Transferring ownership does not automatically legitimize the two unneeded permissions.
  Dependencies must be checked, invoice read kept if approved,
  unjustified export/admin permissions revoked, and state re-verified.
~~~

Measure **desired permissions** per policy alongside **effective permissions** at the application. With multiple grant sources, removing one role does not remove access if another direct grant remains.

## 13. Handling Cases Where Owner Cannot Be Identified Yet

Some accounts cannot be tied to a subject or service immediately. This requires **risk management**, not marking the case done.

### 13.1. Time-Bound Investigation Process

- Create a finding with account ID, target, access type, permissions, discovery timestamp, and risk level.
- Assign an authorized **interim investigation owner** (e.g., application/IAM/security operations), distinct from the permanent operational owner.
- Inspect dependencies, logs, workload configs, HR/VMS data, and provisioning records.
- Set a resolution deadline, escalation path, and mandatory decision criteria.
- Apply approved mitigating controls: network restrictions, temporary credential locks, revoking sensitive permissions, increased monitoring, or risk-based access blocking.
- When evidence suffices, choose **valid owner transfer or deprovisioning**; if still insufficient, keep the finding open with controls and review schedule.

If signs indicate account compromise or unauthorized access, coordinate with **security incident response procedures**. Preserving evidence and execution order may take precedence over routine ownership workflows.

### 13.2. Distinguishing Case Status from Account Status

| Case Status | Meaning | What Could the Account State Be? |
|---|---|---|
| `DISCOVERED` | Suspect account just discovered | Active/inactive/unknown |
| `TRIAGING` | Classifying subject, permissions, and dependencies | Possibly still active under controls |
| `OWNER_VALIDATION` | Awaiting sponsor/service-owner confirmation | Active/limited |
| `CONTAINED` | Risk mitigation applied | Possibly restricted, investigation ongoing |
| `TRANSFER_PENDING` | Ownership transfer awaiting confirmation | Must not assume owner already exists |
| `DEPROVISION_PENDING` | Revocation decided, insufficient evidence yet | May still retain access |
| `VERIFIED_REMEDIATED` | All required criteria and readback met | Owner/permissions right or access revoked |
| `EXCEPTION_TRACKED` | Approved and tracked exception | Should not pretend to be fully remediated |

These states are a reference model, not a standard schema of an IAM product. Crucially, **do not equate an assigned case with a safe account**.

## 14. Pseudocode for Evaluating Ownerless Accounts

Below is **pseudocode illustrating evaluation logic**, not to be used directly to disable production accounts.

~~~python
def recommend_ownerless_account_action(account, identity, workload, policy):
    # Prefer refusing automated decisions when critical data is missing.
    if not account.target_id or not account.account_id:
        return "INVESTIGATE_IDENTITY_MAPPING"

    if account.has_suspected_compromise:
        return "ESCALATE_SECURITY_INCIDENT"

    if account.is_break_glass:
        return "VERIFY_EMERGENCY_GOVERNANCE"

    if account.kind == "HUMAN":
        if identity is None:
            return "INVESTIGATE_HUMAN_IDENTITY"

        if identity.has_active_valid_engagement:
            if not account.owner_is_authoritative:
                return "VALIDATE_OR_TRANSFER_OWNER"
            return "REVIEW_ENTITLEMENTS"

        if identity.has_no_valid_engagements:
            return "PLAN_REVOKE_AND_VERIFY"

        return "PENDING_ENGAGEMENT_CHECK"

    if account.kind == "SERVICE":
        if workload is None or not workload.dependencies_confirmed:
            return "INVESTIGATE_WORKLOAD_DEPENDENCIES"

        if workload.is_retired:
            return "PLAN_DEPROVISION_WITH_DEPENDENCY_CHECK"

        if not workload.owner_has_accepted_responsibility:
            return "TRANSFER_SERVICE_OWNERSHIP"

        return "REVIEW_PRIVILEGES_AND_CREDENTIALS"

    return "MANUAL_CLASSIFICATION_REQUIRED"
~~~

**Never write automated logic like `if owner == null: delete_account()`.** Remediation must consider subject type, valid relationships, dependencies, privilege level, and deployment state; execution itself requires **approval, idempotency, logging, and readback**.

## 15. Example Case Data and Remediation Evidence

A remediation record may contain the **minimum data sufficient for auditing**, with no passwords or secrets:

~~~json
{
  "caseId": "ORPHAN-2026-027",
  "target": "production-reporting",
  "accountId": "svc-report-export",
  "accountType": "SERVICE",
  "finding": "OWNER_DEPARTED",
  "previousOwnerId": "U-0788",
  "riskLevel": "HIGH",
  "workloadId": "WL-240",
  "dependenciesConfirmed": true,
  "decision": "TRANSFER_AND_REDUCE_PRIVILEGES",
  "newOwnerId": "TEAM-DATA-PLATFORM",
  "ownerAcceptance": "CONFIRMED",
  "actions": [
    "OWNER_MAPPING_UPDATED",
    "UNNEEDED_ADMIN_ROLE_REVOKED",
    "EXPOSED_CREDENTIAL_ROTATED"
  ],
  "verification": {
    "targetReadback": "PASS",
    "effectivePermissionsReview": "PASS",
    "credentialStatusCheck": "PASS",
    "serviceHealthCheck": "PASS"
  },
  "caseStatus": "VERIFIED_REMEDIATED"
}
~~~

This is an **educational example**. Real systems need timestamps, actors, policy versions, change IDs, and evidence sources while protecting data from unauthorized parties. Copying credential contents into audit records is unnecessary to prove rotation occurred.

### Readback Criteria by Decision Type

| Decision | Minimum Evidence to Seek |
|---|---|
| Transfer owner | New owner confirmed; authoritative source and related systems display accurately |
| Reduce privileges | Effective permissions in target app no longer hold excess grants |
| Temporarily restrict | Blocking/restriction policy applied to controlled access paths |
| Revoke account | Account cannot access against policy; target status and sessions/tokens compliant |
| Rotate secret | Old credential invalid per system mechanism; workload uses new credential and operates normally |
| Deprovision workload | Dependencies stopped per workflow; unneeded permissions, keys, and accounts handled |
| Close case | No mandatory actions lack results; exceptions governed transparently |

## 16. Practice Scenario 1: Contractor Leaves Project Yet Account Remains Active

**Context:** Contractor Binh was granted access to Project A's repository and ticketing tool for three months by an internal sponsor. The contract expired two weeks ago; the sponsor transferred departments and no longer manages the project. In the ticketing app, `ownerId` is blank. The account remains active; repo permissions were granted directly outside IAM.

### Incorrect Handling

- Merely changing the account's owner to helpdesk so the field is no longer blank.
- Assuming IdP blocked login so repo and tokens need no checking.
- Failing to reconcile VMS/contracts or check local accounts.
- Closing the case immediately after updating metadata.

This approach hides **residual access** and leaves unclear who approved keeping permissions.

### Appropriate Handling

1. Verify Binh via identity mapping and match account IDs in IdP, ticketing, and repo.
2. Check VMS source: Project A contract ended; is there another active valid engagement?
3. If no basis remains, decide to revoke per policy; the investigation owner handles until completion.
4. Revoke groups/roles, local accounts, direct repo permissions, and related tokens per each system's mechanism.
5. Verify readback per target, including whether tokens or sessions remain usable.
6. Close only when all mandatory items pass or have approved, properly tracked exceptions.
7. Fix root workflow so sponsor role changes or contractor expirations inventory and handle accounts more automatically.

**Note:** If Binh still has a valid Contract B, compute permissions per B and revoke only what belongs to A; do not mistakenly delete access sponsored by B.

## 17. Practice Scenario 2: Ownerless Service Account Running Production

**Context:** Account `svc_daily_invoice` runs an end-of-day invoice reconciliation job in production. Its creator resigned. CMDB lacks an owner; the old credential sits in the secret manager. An audit discovers the account holds invoice read rights and admin rights over some system configurations.

### If Disabled Immediately

The job may stop; financial reporting, invoicing, or reconciliation breaks. That is an operational risk, yet does not prove the old admin rights are valid.

### Appropriate Handling

1. Assign an interim investigation owner, flag risk, and identify the actual workload.
2. Inspect schedules, calling systems, service catalog, permissions, and who previously accessed the secret.
3. The new operations team accepts ownership, confirming the job's purpose and duration.
4. Compute desired permissions; remove unnecessary admin roles if dependency checks allow.
5. Assess the old secret: if the departed person might have a copy, plan **rotate/revoke** without disrupting the system.
6. Update service owner mapping in the governance source; reduce permissions and update secrets via change control.
7. Run appropriate verification confirming the job still operates, old credentials are disabled per requirement, and effective permissions are correct.
8. Record evidence, review schedule, and automated detection if the new owner leaves their role.

**Conclusion:** Successful remediation can mean **keeping the account with a valid owner, least-privilege permissions, and safely managed credentials**. Findings do not always have to end in account deletion.

## 18. Practice Scenario 3: Break-Glass Account Without Employee ID

**Context:** Cloud management has an emergency account not linked to any regular employee. A scanner flags the account as "orphan" because no `personId` is found.

**Analysis:** The scan result is an **audit alert**, not proof of an unauthorized account. If this is an official break-glass account, cross-check against emergency account policy, workflow owner, credential custodians, periodic checks, and usage logs.

Appropriate actions may include:

- Tagging the account with the right **subject type / governance capability** in inventory.
- Identifying the administrative owner and emergency usage approval mechanism.
- Evaluating credential protection, alerts, and logging.
- Revoking/adjusting if the account is actually no longer part of approved emergency plans.

Deleting an account for lacking an employee ID can destroy recovery capability when IdP/SSO fails. Conversely, keeping an ownerless, unaudited break-glass account is also unacceptable.

## 19. Preventing Ownerless Accounts Within Joiner–Mover–Leaver

### 19.1. At Joiner or Service Account Creation

- Mandate linking **identity or workload ID** and an **authoritative owner** at creation.
- Record grant basis, sponsor/manager, and contractor expiration dates.
- Store account–identity–target mapping from provisioning time, including app-assigned IDs.
- Avoid shared accounts when auditable individual identities can be used.
- Establish least-privilege permission packages, expirations, and access review schedules.

### 19.2. At Mover

- When an individual changes teams, projects, or roles, update ownership of service accounts they are accountable for.
- Verify there is a successor owner and accepting assignee.
- Recompute new permissions and revoke old permissions lacking basis; do not just add permissions.
- Sync new sponsors or application owners to necessary governance systems.

### 19.3. At Leaver

- Query not only personal accounts, but also **service accounts, vaults, API keys, repos, and resources** owned/managed by the Leaver.
- Identify resources requiring handover before the custodian leaves the organization.
- Revoke personal admin rights over workloads; handle secrets that may be known or copied.
- Disable/deprovision accounts with no remaining purpose and reconcile at applications.
- Raise alerts for resources whose owner still points to a Leaver identity.

**Especially important preventive mechanism:** An account with a valid owner today can become ownerless tomorrow. **Owner departed / role changed** events are needed to automatically trigger reassignment or review workflows.

## 20. Auditing and Remediation Quality Metrics

An audit record should answer:

1. Which account was flagged, at which target, based on which detection rule?
2. Was the subject or workload accurately linked, and via which verification source?
3. Who were the old owner and new owner, and who was accountable for the decision?
4. What were effective permissions, credentials, and dependencies before remediation?
5. Was the decision keep, transfer owner, restrict, or deprovision; was appropriate approval obtained?
6. In which systems were commands executed, and what were **readback** results?
7. Are there unhandled sessions/tokens, direct roles, or exceptions?
8. When was the finding closed, and are recurrence checks in place?

| Metric | Purpose | Common Pitfalls |
|---|---|---|
| **Ownerless-account rate** | Percentage of accounts confirmed lacking owners | Do not mix valid account types lacking inapplicable fields |
| **Time to verified remediation** | From discovery to evidence-backed remediation | Do not use ticket assignment time as completion milestone |
| **Orphan account count** | Accounts lacking valid identity/engagement/workload | Requires full inventory to avoid misclassification |
| **Owner reassignment acceptance** | New owner accepted responsibility and system recorded it | Typing an ownerId is not acceptance |
| **Residual privileged access** | Remaining privileged rights lacking basis | Check effective permissions, direct grants, and tokens |
| **Service account coverage** | Percentage of machine accounts with owner, workload, and credential policy | Do not rely solely on `svc_` account prefixes |
| **Exception aging** | How long unresolved findings stay open | Every exception needs owner, deadline, and controls |
| **Readback coverage** | Percentage of actions verified at target | API 2xx does not replace target result |
| **Owner drift recurrence** | Accounts losing owners again after remediation | Exposes Mover/Leaver workflow gaps |

Remediation thresholds must fit risk levels, systems, and organizational policy; no fixed SLA fits every industry or account type.

## 21. Self-Check Exercises

### Question 1 — Empty OwnerId While User Remains Employed

A CRM account has `ownerId=null`. IdP shows the account maps to an active HR employee, and CRM permissions match their current role.

**Ask:** Must it be deprovisioned immediately?

**Hint:** Insufficient basis. Verify mapping, authoritative owner/manager data, and effective permissions, then fix metadata/sync processes per policy. However, record the finding and verify the result rather than ignoring it.

### Question 2 — Service Account Without Logs for 90 Days

A quarterly batch account has a departed owner. There are no usage logs for 90 days.

**Ask:** Can we conclude it is unneeded and delete it?

**Hint:** No. Investigate run schedules, dependencies, and service owner; absence of logs does not prove absence of need. Then decide between owner transfer or controlled deprovisioning.

### Question 3 — Merely Changing Owner and Closing Finding

A production account holds admin roles no longer serving the current job. A new operations team accepted ownership.

**Ask:** Has the finding been safely remediated yet?

**Hint:** Not necessarily. Inspect and revoke excess permissions, assess credentials, read back target, and store evidence. Transferring owner solves only one dimension of the problem.

### Question 4 — Break-Glass Detected as "Orphan"

An automated tool cannot find a `personId` for an infrastructure emergency account.

**Ask:** Should the account be deleted?

**Hint:** Not automatically. Check account type, owner governance, credential protection, logs, periodic checks, and emergency policy. Deprovision only if confirmed unneeded or replaced per approved plan.

### Question 5 — Contractor Left Organization, Token Still Valid

A contractor's account is disabled in the IdP, yet a personal access token for the reporting tool still works.

**Ask:** Can the case be closed?

**Hint:** No if the token sits within revocation scope. Block/revoke the token or permissions at the application and verify actual results.

### Question 6 — One Person With Two Valid Engagements

A contractor's Project A contract ends, yet they remain on Project B. A single account is used to log in, and Project A's sponsor resigned.

**Ask:** What must be handled?

**Hint:** Confirm Sponsor B, link engagement, recompute permissions for B only, revoke Project A entitlements, and transfer owner per process. Do not delete the entire identity by default while B remains valid.

## 22. Ownerless Account Remediation Checklist

- [ ] **Identify account:** Target, stable account ID, account type, and current status confirmed?
- [ ] **Identify subject:** Reliable human identity, engagement, or workload; avoided matching by email/name?
- [ ] **Authoritative source:** HR/VMS, service catalog, sponsor, or app owner basis for decision?
- [ ] **Classify finding:** Missing metadata, owner departed, unresponsive owner, or true orphan?
- [ ] **Assess risk:** Privileges, Internet-facing, long-lived tokens, sensitive data, and anomalous signals?
- [ ] **Assess impact:** Production dependencies, periodic jobs, emergency accounts, or retention obligations?
- [ ] **Remediation owner:** Accountable investigator, review milestone, and escalation path assigned?
- [ ] **Operational owner:** If keeping account, does new owner hold authority and accept accountability?
- [ ] **Permissions:** Desired vs. effective permissions evaluated across RBAC/ABAC, nested groups, and direct grants?
- [ ] **Secrets/credentials:** Credentials potentially known or controlled by old owner evaluated; rotated/revoked as needed?
- [ ] **Execution:** Actions to assign owner, restrict, disable/deprovision executed via IdP/SCIM/API/PAM or alternate flow?
- [ ] **Sessions/tokens:** Sessions, refresh tokens, API keys, SSH keys, and independent paths in scope handled?
- [ ] **Readback:** Evidence at every target and effective permissions confirmed accurate; not just ticket/API success?
- [ ] **Audit:** Decision, approver, owner, timestamps, policy, outcome, and exceptions recorded?
- [ ] **Prevent recurrence:** Triggers on Mover/Leaver or service-owner change, access reviews, and owner-drift alerts in place?
- [ ] **Close finding:** No mandatory unverified items or hidden exceptions remaining?

**Key takeaway:** **An ownerless account is neither an account category allowed to persist indefinitely nor an unconditional delete signal.** Proper remediation **verifies subject and purpose, evaluates permissions and dependencies, establishes an accountable owner or revokes unjustified rights**, and then **verifies actual state** across IdP, SCIM, applications, sessions/tokens, and related service accounts. Executing these steps closes the **account deprovisioning** loop, supports auditing, and reduces residual access across **Joiner–Mover–Leaver**.
