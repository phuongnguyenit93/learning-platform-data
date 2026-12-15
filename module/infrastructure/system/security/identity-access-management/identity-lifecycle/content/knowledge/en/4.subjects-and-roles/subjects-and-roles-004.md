# Contractor in IAM: Managing Contractor Identities Throughout the Access Lifecycle

In **Identity and Access Management (IAM)**, a *Contractor* is a **human subject** working for the organization under a contract, service agreement, or limited engagement, generally without the same employment relationship as a permanent employee. A Contractor may be a consultant, outsourced developer, maintenance technician, independent auditor, or personnel from a service vendor. Depending on policy and applicable law, the boundary between contractor, temporary worker, partner, and employee may vary; what matters in IAM is **the basis of the work relationship, the accountable person, the required permissions, and the valid duration**.

This lesson belongs to the **Subjects and Roles** chapter in the identity lifecycle management module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. Its content connects directly to the **Joiner–Mover–Leaver (JML)** process: verifying the contractor, establishing identity, creating accounts, granting task-based permissions, reviewing, modifying or extending contracts, and revoking access on time. **IdP, SSO, SCIM, RBAC/ABAC, auditing**, and service account governance work together to control the risk of **residual access permissions**.

**Core idea:** A Contractor may need deep access to systems to perform legitimate work. However, that access must be **tied to an individual, an engagement, a sponsor, a data scope, and an approved duration**; it should not persist by default merely because the account still exists.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish contractors from employees, partners, and service accounts from an IAM perspective.
2. Identify the data required to manage contractor identities: real person, vendor organization, contract, sponsor, project, status, and effective dates.
3. Design the journey **onboarding → provisioning → change/extension → offboarding** tied to JML and authoritative data sources.
4. Select appropriately among **federated identity/SSO**, organization-managed accounts, provisioning via SCIM/API, and RBAC/ABAC authorization.
5. Recognize risks from manually granted permissions, orphaned accounts, expired contracts, lingering tokens/sessions, and privileges that no longer serve a project.
6. Propose approval workflows, auditing, and metrics to prove that contractor access is genuinely granted and revoked.

## 2. What Kind of Subject Is a Contractor?

In an access request, the **subject** is the entity performing the action. For a contractor, the subject is usually **an identified individual**, using an identity and authentication method accepted by the organization. This identity may be represented by an internal account or an account in the partner organization's IdP.

| Subject Type | Key Characteristics | Example | Notable Management Points |
|---|---|---|---|
| **Employee** | Works under the organization's HR employment relationship | Full-time operations staff | Lifecycle events typically come from HR |
| **Contractor** | Individual working on a time-bound engagement/contract | External specialist deploying a system | Requires sponsor, vendor/contract, scope, and end date |
| **Partner user** | User from a collaborating organization with access to shared resources | Dealer employee accessing a partner portal | Requires organizational boundaries, partner data isolation, and sharing policies |
| **Service account / workload identity** | Non-human identity used by an application or job | Invoice synchronization process | Requires technical owner, secrets/tokens, machine-to-machine permissions, and dedicated lifecycle |

These categories can **overlap in practice**. For example, a partner specialist may act as a contractor for an internal project while logging in via the partner's IdP. IAM should not infer permission levels solely from a `contractor` label.

### Identity Differs from Account, Role, and Contract

Four related but non-identical concepts:

- **Identity:** A record representing a verified individual linked to a work relationship.
- **Account:** A login or usage record in an IdP, application, source repository, or cloud platform.
- **Role/entitlement:** The actions and resources an individual is allowed to use.
- **Engagement:** The business basis defining the reason, scope, and valid timeframe for access.

A contractor may have **one identity profile** yet multiple accounts across applications. A contract may involve multiple individuals, yet **one shared account should not be used for all of them** merely because they belong to the same vendor.

## 3. Input Requirements for Managing Contractors

Unlike employees whose event source typically comes from HR, contractor profiles may be supplied by a **Vendor Management System (VMS)**, contract management, procurement, project teams, or external workforce management systems. The organization must specify **which source is authoritative** for each attribute; do not assume all information submitted by a vendor is trusted.

| Attribute | Example | Purpose in IAM |
|---|---|---|
| Contractor identifier | Stable internal ID and mapping to external ID | Avoid duplicate records, support reconciliation |
| Verified individual | Full name and verification evidence/conditions per policy | Bind permissions to the right individual |
| Supplying organization | Vendor company or independent individual | Clarify accountability boundaries and authentication source |
| **Sponsor** | Accountable internal project manager | Approve need, certify access, and act when engagement changes |
| Engagement / project | Contract ID, project, statement of work | Explain why access exists |
| Status | Pending, active, suspended, ended… | Determine whether the identity is eligible for access |
| Start and end dates | Approved effective dates | Automate activation/revocation and schedule reviews |
| Scope/data sensitivity | Project A, test environment, de-identified data | Compute access policies |
| Approver/data owner | Application or data owner | Decide permissions outside standard packages |
| Security conditions | MFA, device, training/policy acceptance if required | Verify capability to satisfy access conditions |

**Data principle:** Collect and retain only data needed for identity and security purposes; apply appropriate protection rules, access controls, and retention limits. It is not necessary to copy entire contract documents or identity papers into the IAM system.

### A Sponsor Is Not Just a Metadata Field

The sponsor is the **accountable business point of contact** within the organization. This role typically includes:

- Confirming which engagement the contractor still serves and until what date.
- Approving or recommending access grants within a justified scope.
- Reviewing permissions when duties change, the contract extends, or the individual leaves the project.
- Handling cases where the vendor notifies of a replacement or early termination.
- Supporting audits and access recertification within the sponsored scope.

If a sponsor leaves or transfers roles, IAM must **transfer ownership** and handle contractor identities lacking an accountable person. An empty sponsor field must never become a reason to extend access indefinitely.

## 4. Identification and Authentication Models for Contractors

No single sign-in method fits every contractor. Choices depend on partner trustworthiness, resource sensitivity, governance capabilities, and support requirements.

### 4.1. Organization-Managed Accounts

The organization creates a contractor account in its own managed IdP or dedicated account directory.

**Advantages:** Full control to enforce MFA, conditional access policies, account disabling, and access telemetry according to internal standards.  
**Challenges:** Requires verification, provisioning, support, and revocation processes; risk of retaining accounts after contracts end.

### 4.2. Federated Identity via External IdP

The contractor signs in with an account managed by their service provider organization via **federation/SSO** based on an appropriately configured trust relationship.

**Advantages:** Reduces independent credentials and can leverage user authentication and management at the source organization.  
**Challenges:** The resource-owning organization must still decide **what can be done, on which resources, and until when**. Do not assume the partner verifies users at a level meeting internal requirements; specify identity assurance levels, MFA, attribute claims, handling of external account changes, and access blocking at the receiving system.

**Note:** Even with federated accounts, applications may still store **local accounts/groups/roles**, sessions, and separate tokens. Successful SSO login does not replace authorization checks and revocation.

### 4.3. Accounts in the Target Application

Some systems only allow creating local contractor accounts or support a limited set of administrative APIs. When full IdP/SCIM integration is impossible, an alternative process is required with **an owner, deadline, verified grant/revocation steps, and periodic reconciliation**.

Avoid solving this by sharing an admin account or storing passwords in project documents.

### 4.4. Choosing a Model by Risk

| Scenario | Options to Consider | Mandatory Policy Controls |
|---|---|---|
| External specialist reading project docs | Guest account or federation | Appropriate MFA, contract end date, data partitioning |
| Contractor using multiple internal apps | IdP/SSO + automated provisioning if supported | Engagement-based access bundles, target state reconciliation |
| Specialist needing production operations | Temporary/JIT privileges + appropriate session controls | Approval, operation limits, audit trail, automatic revocation |
| Partner without a compliant IdP | Managed internal account | Verification, MFA, device/access policy, time limit |
| Legacy system without SCIM | Tracked standalone account process | Verification of grant/revocation and local permission review |

## 5. Contractor Joiner–Mover–Leaver Lifecycle

**JML applies to contractors, but root events must reflect contracts and engagements, not just employee records.** A contractor can move between two projects, change sponsors, extend a contract, or have access revoked before the planned end date.

| Event | Trigger Data | What IAM Must Do | Outcomes to Verify |
|---|---|---|---|
| **Joiner** | Approved contract/engagement reaching start date | Verify, create identity/account, enforce security conditions, grant least privilege | Right individual can access only the right engagement |
| **Mover – project change** | Team, project, scope, or sponsor change | Recompute access and check SoD; add new access and revoke old access | No permissions remain from previous project without justification |
| **Extension** | New contract and duration approved | Reconfirm sponsor, need, and all exceptions; update expiry appropriately | Access remains only within valid scope |
| **Suspension** | Engagement paused or control hold requested | Suspend access per policy; preserve records needed for investigation | Suspended permissions cannot be used |
| **Leaver** | Contract ends, leaves project, replaced, or early termination | Revoke apps, groups, sessions, tokens, shared access, and related accounts | Ineligible access paths no longer work |
| **Rejoiner** | Individual returns under a new contract | Verify new relationship, re-evaluate permissions | Do not automatically restore stale permissions |

### Lifecycle Diagram

~~~mermaid
flowchart TD
    A["Authoritative source<br/>VMS / contracts / sponsor"] --> B{"Valid profile and engagement?"}
    B -->|No| X["Await info / deny provisioning"]
    B -->|Yes| C["Verify and link identity"]
    C --> D["Create/update account<br/>IdP / SCIM / API / alternative process"]
    D --> E["Apply RBAC/ABAC<br/>scope + duration + approvals"]
    E --> F["Verify permissions at application"]
    F --> G["Continuous review"]
    G --> H{"New event?"}
    H -->|Engagement change| I["Recompute and replace permissions"]
    I --> F
    H -->|Valid extension| J["Verify, update expiry<br/>and review permissions"]
    J --> F
    H -->|Suspension| K["Suspend access"]
    K --> G
    H -->|Termination| L["Revoke accounts, permissions, sessions/tokens"]
    L --> M["Reconcile each system<br/>and retain evidence"]
    H -->|None| G
~~~

**Common oversight:** "Contract has not expired" does not guarantee all previously granted permissions are still needed. If a contractor stopped working on Project A while continuing on Project B, Project A permissions must be evaluated and revoked at the appropriate change point.

### 5.1. Joiner: Verify Before Enabling Access

An onboarding sequence may include:

1. Receive request from sponsor or authoritative contract source; check contract status, start date, and authorized personnel roster.
2. Verify the individual's identity to a level matching the resources to be accessed; handle name/email collisions or returning contractors.
3. Assign a stable internal identifier linked to the engagement and sponsor; record approved duration and scope.
4. Create/update accounts in the IdP, baseline groups/roles, and target applications once prerequisites are met.
5. Ensure authentication methods satisfy policy, such as MFA and device/session conditions if needed.
6. Verify in practice that the individual can access the right resources while **not** holding privileges beyond requirements.
7. Communicate official sign-in path, support process, and access expiration.

Do not grant production permissions prior to the effective date merely because profile entry finished early. If pre-provisioning is needed, create the account in a state **not yet permitted to access resources** until conditions are met.

### 5.2. Mover: Changing Scope Without Accumulating Permissions

For example, a contractor moves from **Project Migration** to **Project Analytics**. Permissions must be recomputed:

~~~text
Current permissions:
- read logs of migration service
- write configuration of migration-staging environment

Desired permissions for Analytics:
- read authorized summary reports
- no permission to edit migration configuration

Actions:
- add Analytics report read permission
- revoke unjustified Migration log/configuration permissions
- reconcile groups, direct permissions, tokens, and roles in each application
~~~

Only adding new groups while keeping old ones creates **permission creep**. This risk increases when contractors work on consecutive projects.

### 5.3. Extension: Permissions Do Not Self-Extend

An extended contract does not mean every privilege should be extended. Check:

- Whether the new contract is approved, timestamps are valid, and identity maps to the exact individual.
- Whether the sponsor remains accountable and needs have changed.
- Whether roles, resources, sensitivity levels, and SoD remain appropriate.
- Whether exception/JIT access, tokens, keys, or production access require re-approval.

A safer model is **explicitly justified extension**, rather than auto-extending durations without a trusted event. If an extension is not confirmed before expiry, IAM must enforce the established revocation/suspension policy.

### 5.4. Leaver: Terminating Effective Access

When a contract ends or a contractor leaves a project, IAM must proactively process:

1. Mark the engagement/identity as ineligible in the authoritative source.
2. Disable or revoke application groups/roles per policy.
3. Invalidate or expire **sessions, access tokens, refresh tokens, and API keys/credentials** owned or usable by the contractor, according to each system's mechanisms.
4. Remove or transfer access to documents, code repositories, cloud projects, tickets, vaults, remote access, and shared folders.
5. Transfer ownership of necessary work/data to authorized personnel; preserve logs and records for auditing as required.
6. Reconcile post-revocation state; handle applications with provisioning errors, local accounts, or directly granted permissions.

**Distinguish access revocation from data deletion.** Retaining logs, billing records, or work artifacts may follow separate retention obligations. Do not arbitrarily delete evidence or project assets just to complete offboarding.

## 6. Authorizing Contractors with RBAC and ABAC

**RBAC (Role-Based Access Control)** binds permission sets to roles. **ABAC (Attribute-Based Access Control)** applies conditions based on subject, resource, action, and context attributes. For contractors, combining both usually helps avoid granting an overly broad role.

### 6.1. Example Role Packages

| Business Role | Typical Least-Privilege Permissions | Constraints to Consider |
|---|---|---|
| `contractor_project_reader` | Read documents for assigned project | Cannot see other projects' documents |
| `contractor_dev` | Read/write code in approved repos and branches | Does not automatically get Git org admin rights |
| `contractor_support` | View tickets and logs for assigned customers/services | Limit tenant, sensitive data, and duration |
| `contractor_auditor` | Read audit evidence within allowed window | Cannot modify or delete evidence |
| `contractor_ops_jit` | Perform sensitive ops tasks when temporarily activated | Approval, MFA/step-up, duration, and dedicated logging |

Role names are design examples only; each organization must map them to actual application and API permissions. Do not create a generic `contractor_full_access` role for all contractors.

### 6.2. Attributes Supporting ABAC

An access decision can depend on:

- **Subject:** `identity_type=contractor`, `engagement_status=active`, `sponsor_status=active`, `approved_projects`, `role`.
- **Resource:** `project_id`, `classification`, `environment`, `owner`.
- **Action:** `read`, `write`, `deploy`, `approve`.
- **Context:** Valid timeframe, session assurance level, device posture, or policy-based risk evaluation.

Example policy in **illustrative pseudocode**, not a complete production policy:

~~~python
def can_read_project_report(user, report, session, now):
    # Missing data or required conditions => deny
    if user.identity_type != "contractor":
        return False
    if user.engagement_status != "active":
        return False
    if user.sponsor_status != "active":
        return False
    if not (user.start_at <= now < user.end_at):
        return False
    if "project_report_reader" not in user.roles:
        return False
    if report.project_id not in user.approved_project_ids:
        return False
    if not session.is_valid or not session.mfa_satisfies_policy:
        return False
    if not report.is_approved_for_external_access:
        return False
    return True
~~~

Real systems must additionally check data classification, conflicting permissions, immediate revocation capability, synchronization errors, and inherited permissions. **Server-side/API enforcement** is essential: merely hiding a UI button does not block direct API requests.

### 6.3. Privileged Access and Separation of Duties

Contractors operating systems sometimes need permissions that can disrupt services. Controls to consider include:

- **Privileged Access Management (PAM)** to control privileged sessions and usage evidence where supported.
- **Just-in-Time (JIT) access**: activate privileges only during an approved window, expiring automatically.
- **Step-up authentication** for high-risk operations.
- **Separation of Duties (SoD)**: a contractor must not self-provision, self-approve, and self-certify usage of the same privilege when prohibited by policy.
- **Environment scoping:** Staging permissions must not automatically translate into production permissions.

These measures should be calibrated to risk levels and system capabilities rather than forcing the exact same workflow on every need.

## 7. How IdP, SSO, SCIM, and Target Applications Work Together

Three distinct layers are often confused:

1. **Authentication:** Whether the signing-in person proves their identity, typically supported by IdP/SSO and MFA.
2. **Provisioning:** Whether the contractor's account, groups, or profile have been created/updated in the target application; SCIM/API can help automate this.
3. **Authorization:** Whether that person is allowed to perform a specific action on a specific resource, decided by policy and the application.

~~~mermaid
flowchart LR
    V["VMS / contract source<br/>Sponsor + effective dates"] --> I["IAM Lifecycle<br/>Desired permissions"]
    I --> P["IdP / federation / SSO<br/>Authentication and groups"]
    I --> S["SCIM / API / alternative process<br/>Provisioning & revocation"]
    P --> A["Application<br/>Business authorization checks"]
    S --> A
    A --> R["Readback / reconciliation<br/>Actual permissions"]
    R --> I
    I --> L["Logs / audit evidence"]
    A --> L
~~~

**SCIM is an identity synchronization protocol**, not a guarantee that every application fully supports create/update/deactivate/delete, group syncing, and session revocation. Every integration must be tested for capability and actual outcomes. With federation, the receiving organization must still enforce its own access scope and duration.

### Illustrative Failure: Account Locked in IdP but Access Persists

A contractor was disabled in the IdP yet retains an **old application session**, **independent access token**, **local account**, or contractor-managed **API key**. In some systems, these access paths remain valid until expiration or explicit separate revocation.

Therefore, Leaver completion criteria must rest on **effective access no longer being valid within the revocation scope**, rather than merely checking a `disabled=true` flag in the IdP.

## 8. Governing Exceptions and Temporary Access

Not every task can be predicted by standard role packages. A contractor may need emergency access to troubleshoot an incident, run special tests, or read a dataset outside initial scope. Valid exceptions still require structure.

A well-formed exception request should capture:

| Field | Example | Meaning |
|---|---|---|
| Requester and identity | Contractor C-1042 | Avoid anonymous shared permissions |
| Sponsor and data owner | Project manager and data owner | Business-accountable parties |
| Purpose | Analyze service error during release | Tie access to a task |
| Action/resource | Read production logs of service X | Bound permissions |
| Timeframe | From activation to approved expiry | Prevent permanent exceptions |
| Conditions | Appropriate MFA, device, connection, and monitoring | Reduce risk |
| Approval and evidence | Decision, approver, request ID | Auditable |
| Closure | Confirmed revocation status | Close the lifecycle |

For emergencies, the organization may establish a faster approval workflow, yet must still require **logging, an owner, time limits, and post-incident review**. Do not turn emergencies into an excuse to keep admin permissions after an incident ends.

## 9. Identifying and Remediating Residual Access

**Residual access** is access that persists without a valid basis from a contract, project, role, or policy. For contractors, this risk is heightened because contract and vendor changes can occur outside the core HR system.

Common sources of residual access:

| Source of Drift | Example | Corrective Control |
|---|---|---|
| Unmanaged expiration dates | Contractor ends contract yet account stays active | Mandatory expiry and revocation jobs driven by authoritative source |
| Unconditional extensions | Extending contract also extends old admin rights | Re-evaluate scope and re-approve sensitive access |
| Project transfer only adds access | Project A repo/data rights kept after moving to B | Recompute desired permission set, revoke old rights |
| Direct grants outside IAM | Document owner shares directly with personal email | Inventory direct permissions and sharing rules |
| Nested groups and inherited roles | Removing one group leaves access via another group | Analyze sources of effective permissions |
| Partial SCIM/API failures | IdP updated, application did not process | Track failures, controlled retries, readback |
| Lingering sessions/tokens | App does not terminate sessions on account loss | Identify per-target session/token blocking/revocation mechanisms |
| Shared service accounts | Contractor still knows active secret | Inventory, transfer ownership, rotate/revoke secrets per exposure |
| Missing sponsor | Project manager left, nobody recertifies | Sponsor transfer workflow, escalation, and unowned-access handling |
| Rehire reuses old rights | New contract auto-restores previous roles | Compute permissions from new engagement |

**Reconciliation principle:** Compare **desired** permissions per policy against **effective** permissions in each application. Account for all concurrent valid grant sources: roles, groups, direct grants, resource shares, and exceptions. Removing a single group is insufficient to prove a permission has disappeared.

### Illustrative Permission Reconciliation

~~~text
Contractor: C-1042
Engagement: Project-A (ended)

Desired permissions: {}
Actual permissions:
    git/project-A/read
    cloud/staging/deploy
    docs/project-A/read

Discrepancies to remediate:
    git/project-A/read
    cloud/staging/deploy
    docs/project-A/read

Post-revocation:
    application readback + verify related access paths
    record COMPLETED status only when all mandatory items are verified
~~~

If the contractor has a **second active engagement**, do not mechanically delete all accounts/permissions. Accurately determine **which permissions are still sponsored by which relationship**, and revoke only those lacking justification. This is why **identity**, **engagement**, and **entitlement** should be separated in the data model.

## 10. Auditing, Review, and Access Recertification

For contractors, auditing should be able to answer:

- **Who** is the individual behind the request, and which account or session was used?
- **Why** did that person have access? Which contract, project, and sponsor formed the basis?
- **What permissions** were approved and effective at what time?
- **Who approved** them, which policy applied, and were there exceptions or SoD conflicts?
- **When** did access change/expire, and what were revocation outcomes in each application?
- **Are other access paths left** via local accounts, inherited groups, direct shares, tokens, or keys?

### 10.1. Access Reviews Need Sufficient Context

A contractor access review screen should provide at least:

| Information | Why Needed |
|---|---|
| Identity, vendor organization, engagement | Distinguish the right person and right contract |
| Current sponsor/owner | Identify the person accountable for certifying |
| Status and end date | Spot already-expired permissions |
| Application, role, effective permissions | Know the actual accessible scope |
| Grant source and justification | Distinguish standard roles, direct grants, and exceptions |
| Last used timestamp if reliable | Help evaluate unneeded permissions |
| Sensitive rights, environment, and SoD | Prioritize high-risk review |
| Keep/modify/revoke decision and outcome evidence | Verify post-review actions |

A blanket "approve all" click without evidence of current need does not prove access is right. Sponsors must be able to **deny, request revocation, modify expiration**, and track that decisions were executed.

### 10.2. Useful Metrics

| Metric | Interpretation | Notes |
|---|---|---|
| Rate of contractors with valid sponsor | Active contractors with owner / total active contractors | Owner must be genuinely accountable |
| Rate of engagements with explicit end date | Engagements with confirmed start/end / total engagements | Account expiry must not exceed valid basis |
| Valid access provisioning time | From eligible-to-grant time to usable access | Measure applications too, not just IdP |
| Leaver revocation time | From revocation request to effective access blocked | Clearly define scope of sessions/tokens/local accounts |
| Overdue/residual permissions count | Entitlements lacking valid engagement/policy | Include inherited rights and exceptions |
| Sync error remediation rate | Failed SCIM/API events resolved with readback / total errors | Do not equate sending a command with success |
| Access review completion with action | Permissions kept/modified/revoked and verified / permissions due | Separate decision from implementation |

No single SLA threshold fits every environment. Revocation urgency depends on policy, sensitivity, and risk; however, there must be **explicit, measurable, and monitored control targets**.

## 11. Real-World Scenario: Infrastructure Operations Contractor for Six Weeks

**Context:** An external specialist named An is hired to support infrastructure optimization for Project Orion for six weeks. The sponsor is an internal operations manager. An needs to view logs and dashboards in the staging environment and may need to restart a production service if an incident occurs and approval is granted.

### Unsuitable Design

- Provision a shared admin account for all contractors on the project.
- Grant production admin rights from day one to "avoid asking again."
- Omit recording a sponsor or permission expiration date.
- Treat successful SSO login as sufficient security without checking application roles.
- At project end, only disable the IdP account while overlooking log shares, tokens, and application sessions.

Consequences include lost individual accountability, overly long privilege retention, and access paths outside revocation workflows.

### Better Design

**Step 1 – Verification:** Receive request from authoritative contract source; confirm An is the right individual, the sponsor, and the six-week window.

**Step 2 – Identity setup:** Create or link an individual identity for An using SSO/federation and appropriate MFA; attach the `Orion-Operations` engagement with an expiration date.

**Step 3 – Baseline access:** Grant permission to **read Orion staging logs/dashboards**. Do not allow reading other projects' data and do not grant production restart rights by default.

**Step 4 – Sensitive access:** During an incident, An requests restart permission for the specific service with justification, a short time window, and authorized approval. Use JIT/PAM if available and audit actions at the application/API.

**Step 5 – Reconciliation:** IAM verifies existing permissions, newly granted permissions, session/token info, and outcomes in each application; records action trails.

**Step 6 – Mover/Extension:** If An moves to another project or extends the contract, the sponsor must reconfirm permissions, duration, and any exceptions. Orion permissions do not automatically follow into the new contract.

**Step 7 – Leaver:** When six weeks end, the system revokes permissions tied to the Orion engagement, blocks necessary sessions and credentials, hands over work, and verifies at target applications. If An holds another valid engagement, preserve only the permissions genuinely belonging to that engagement.

**Critical checkpoint:** Safety cannot be concluded merely because An can no longer initiate new logins via the IdP. IAM must inspect other permissions and access paths that might still remain active.

## 12. Commonly Debated Design Decisions

### Must Every Contractor Use an Internal Account?

Not necessarily. **Federation** can fit when trust mechanisms and authentication, governance, and revocation conditions meet requirements. Internal accounts can fit when the organization needs direct control or the partner fails to meet requirements. Either way, **authorization and contract duration** remain the responsibility of the access-receiving system.

### Should All Identities Be Deleted Immediately When a Contract Ends?

Access must be **revoked on time** per policy. Permanently deleting identity records, transaction data, or logs may be constrained by retention, investigation, and audit rules. Necessary records can be kept in a no-access state with appropriate data protection.

### If One Person Signs Multiple Contracts, How Many Identities Should They Have?

Design so that **engagements link to the right individual** while still tracing each permission clearly. Do not infer two records are the same person solely from display email; linked systems should rely on trusted identifiers and evidence. One identity can serve multiple engagements, provided permissions and expiration dates bind to each basis. Specific design depends on IdP architecture and organizational policy.

### Can Contractors Use Service Accounts to Run Jobs?

They may be assigned responsibility for a system's **service account**, yet a service account must never be conflated with a personal identity. Machine accounts need a technical owner, least privilege, credential management, and dedicated auditing. When a contractor departs, review whether they knew, held, or used related secrets/tokens; rotate or revoke when policy and risk require.

## 13. Self-Check Exercises

### Scenario A: Contractor Transfers Projects

A partner firm assigns Binh to Project A for two months. After one month, Binh moves to Project B. Binh's account remains active, retains read access to Project A's code repo, and gains write access to Project B's code repo.

**Question:** Why is this a signal requiring investigation? What must IAM do?

**Hint:** Determine whether engagement A has ended or still has valid duties, then **revoke unjustified Project A permissions**. Do not assume an active account makes all old permissions valid. Check groups, direct permissions, inherited permissions, repos, and tokens, then reconcile.

### Scenario B: Contract Expires but SSO Still Has an Active Session

Ha is an external QA specialist. Her contract ends on Friday. On Monday, her IdP account is disabled, yet Ha can still use an open session in the project management tool.

**Question:** Is the Leaver process complete? Where must fixes occur?

**Hint:** It cannot be considered complete while access paths requiring revocation still work. Inspect the project management application, its sessions and tokens, application-layer session revocation or access blocking capabilities, local permissions, and readback evidence.

### Scenario C: Contractor Holds a Machine Account

A contractor previously managed a CI/CD pipeline using a secret stored in project configuration. The contract ended, yet the pipeline continues running normally.

**Question:** Should the service account be deleted immediately? What risks remain?

**Hint:** Do not delete arbitrarily if the account is a valid production dependency. Transfer ownership, identify which secrets the contractor knew/controlled, rotate or revoke secrets per risk, and review permissions and access logs. A machine identity should continue existing only with a valid owner and purpose.

### Consolidation Questions

1. How does a sponsor differ from an access approver?
2. Why might a successful SCIM update still fail to block all old sessions in an application?
3. Should a contractor whose contract was extended automatically retain all admin permissions?
4. What constitutes residual access when a person has two active engagements?
5. What minimum evidence shows that the Leaver process is complete?

Explain your answers based on **provisioning basis, actual system state, and per-engagement scope**.

## 14. Implementation Checklist for Managing Contractors in IAM

Before granting or maintaining permissions for a contractor, verify:

- [ ] **Identity:** Right individual, reliable identity linking, and no shared accounts.
- [ ] **Basis:** Valid contract/engagement from an authoritative source, clear project and purpose.
- [ ] **Owner:** Active sponsor, data owner, and escalation path.
- [ ] **Timeframe:** Start/end dates defined; extensions must be approved and re-verified.
- [ ] **Authorization:** Only actions, resources, environments, and data serving the engagement; RBAC/ABAC/SoD applied appropriately.
- [ ] **Authentication:** IdP/SSO or managed account, MFA, and session policies meet requirements.
- [ ] **Provisioning:** SCIM/API or alternative process tracked; actual permissions read back.
- [ ] **Changes:** Switching project/sponsor recomputes both permissions to grant and permissions to revoke.
- [ ] **Privileges:** Sensitive access has approval, duration, and audit trail; prefer JIT/PAM when appropriate.
- [ ] **Offboarding:** Revoke accounts, groups, direct permissions, shared access, sessions, tokens, and related credentials.
- [ ] **Machine identities:** Service accounts previously operated by the contractor have a new owner, appropriate permissions, and handled credentials.
- [ ] **Auditing:** Evidence of JML events, approvers, per-application state, reconciliation results, and residual access.
- [ ] **Reviews:** Periodically certify that engagements, sponsors, and sensitive entitlements remain needed.

**Key Takeaway:** A Contractor in IAM is not just "an account outside the company." It is **a human identity tied to a work relationship that can change or end**, governed through **trusted verification sources, a sponsor, permission scope, time limits, and revocation evidence**. Properly designing the Joiner–Mover–Leaver lifecycle, coordinating IdP/SSO/SCIM with RBAC/ABAC, and reconciling effective permissions form the foundation for reducing **residual access permissions** while enabling contractors to do their legitimate work.
