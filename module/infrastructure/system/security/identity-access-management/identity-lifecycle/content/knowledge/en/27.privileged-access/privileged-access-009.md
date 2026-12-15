# Privileged Review: Reviewing and Recertifying Privileged Access in IAM

An administrator moves into a sales role yet remains in a production admin group. A service account holds permission to wipe an entire tenant's data even though the app only needs to read one table. A break-glass emergency account sits unused for months while many people know its access key. None of these cause login errors; systems even run smoothly. The danger is that **privileged access continues existing without proven current necessity and control**.

**Privileged review** is the inventory, evaluation, and recertification of access rights capable of administering systems, changing security configurations, extracting sensitive data at scale, granting rights to others, or disrupting services. Reviews must answer not just **who holds access**, but **whether it is genuinely needed, valid right now, which paths expose it, whether its scope is narrow enough, and whether it was cleanly revoked when no longer needed**.

This lesson belongs to the **Privileged access** chapter, topic **Privileged review**, in module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module covers **Joiner–Mover–Leaver (JML)** identity lifecycle management—from verification and account creation through provisioning, review, and revocation on role transfers, integrating **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and minimizing residual access.

After this lesson, learners will be able to:

- Define privileged review and distinguish it from login checks, log audits, or standard access reviews.
- Identify the complete inventory of **accounts, roles, groups, tokens, secrets, sessions, delegations, and privilege escalation paths** to review.
- Design eligibility criteria, **independent reviewers, evidence packages, recertification decisions, and remediation actions**.
- Read **effective privileges** rather than direct roles alone—covering inherited roles, nested groups, transitive grant rights, and residual sessions.
- Connect reviews with **Joiner–Mover–Leaver, PAM/JIT, IdP/SSO, SCIM, workload identities, and SoD**.
- Verify revocations on enforcement systems, manage exceptions, and build reports and risk-control metrics.

## 1. What Is Privileged Review and Why Do It?

**Privileged access** is the capability to perform actions with greater security, operational, or data impact than routine business access. It can belong to an individual, service account, process, workload, or permission combination enabling privilege escalation.

**Privileged review** is an evidence-based assessment determining:

1. **Identity and owner:** who is this principal, which human/workload does it belong to, and who is accountable?
2. **Effective permissions:** what actions can it execute, on which resources, via which access paths?
3. **Legitimate need:** do current duties require this access, and are scope and duration appropriate?
4. **Risk:** can permissions escalate, destroy, export data, re-grant privileges, or violate separation of duties?
5. **Protections:** are MFA, PAM, JIT, session controls, logging, credential management, and conditional bounds enforced?
6. **Decision:** retain, narrow, convert to JIT, replace role, suspend, or revoke?
7. **Verification:** have changes taken effect across targets and all related access paths?

Reviews matter because **permissions properly granted in the past may no longer be valid today**. Changing duties, ending projects, expiring vendor contracts, migrated accounts, shared keys, or evolving app permission models can all render privileges excessive.

### 1.1. Simple Examples

| Situation | On the Surface | Privileged Review Question |
| --- | --- | --- |
| Employee still in Domain Admins group. | Account logs in normally. | Does current position require domain admin rights? |
| Engineer holds Owner on cloud subscription. | Member of the dev team. | Need subscription Owner or narrow Contributor on a resource group? |
| Service principal can manage all secrets. | Pipeline runs fine. | Which secrets does the workload use, and who is the valid owner? |
| Break-glass account rarely used. | No anomalous activity. | Are controls, monitoring, testing, and accountable custodian intact? |
| Departed employee keeps local admin account. | Primary IdP disabled. | Is local access locked and are sessions/tokens still valid? |

**Zero login activity does not prove privilege was revoked.** Reviews must inspect action capability and credential/session status.

## 2. Distinguishing Privileged Review From Related Activities

| Activity | Core Question | Limitation if Used Instead of Privileged Review |
| --- | --- | --- |
| **Access review / recertification** | Is access still needed and approved? | Inspecting ordinary roles alone misses indirect privilege paths. |
| **Privileged review** | Are special rights, usage paths, owners, SoD, and real controls appropriate? | Requires deeper scope than plain user-role assignments. |
| **PAM session monitoring** | Which actions ran inside privileged sessions? | Sees only PAM-routed sessions, missing bypass paths. |
| **Vulnerability assessment** | What technical flaws exist? | Does not prove users still need admin rights. |
| **Configuration audit** | How are policies/groups/roles configured? | Does not automatically answer business basis or expiration. |
| **Identity lifecycle review** | Did Joiner/Mover/Leaver update accounts right? | Can miss secondary accounts and independent workloads. |
| **Incident investigation** | How did a specific incident happen? | Scoped to a point-in-time event, not periodic recertification. |

A sound privileged review **draws data from PAM, IAM/IGA, logs, and configurations**, without equating itself to any single source.

## 3. What Counts as Privilege Across Platforms?

Not only accounts named admin carry privilege. **Impact can matter more than role names.**

| System Type | Example Rights to Review | Notable Risks |
| --- | --- | --- |
| **Directory / AD DS** | Domain Admins, Enterprise Admins, group/OU management, password resets, ACL edits. | Takeover or escalation across many accounts. |
| **IdP / IAM / IGA** | Global admin, MFA management, authenticator resets, add apps, alter access policies. | Bypassing org-wide auth and grant controls. |
| **Cloud IAM** | Owner, Administrator, policy edits, role assignments, credential creation. | Escalation across accounts/subscriptions/projects. |
| **Kubernetes** | `cluster-admin`, editing RoleBindings/ClusterRoleBindings, reading Secrets, sensitive pod exec. | Expanding cluster/namespace rights or hijacking workloads. |
| **Databases** | Superuser, CREATE USER, GRANT, DROP, system-wide read/write. | Data extraction, destruction, or self-granting rights. |
| **Business SaaS** | Tenant admin, user/role management, mass export, audit settings. | Data leaks and authorization changes outside IAM. |
| **Secrets/KMS/PKI** | Read/write all secrets, edit key policies, sign/rotate keys, issue certs. | Credential theft or trust control. |
| **CI/CD** | Edit deployment pipelines, approval gates, production secrets, signing pipelines. | Pushing malicious code/images to production. |
| **Network/security** | Firewall admin, editing WAF, SIEM, or EDR policies. | Disabling defenses, opening access paths. |
| **Internal apps** | Create users, edit roles, override approvals, alter tenant config. | SoD conflicts, out-of-scope data access. |

**Permissions to manage permissions** are inherently special. Someone without an “admin” role name who can self-assign admin or edit trust/policy still wields escalation capability and belongs in review scope.

### 3.1. Classify by Impact, Not Labels

An internal risk classification may examine:

- **Identity control:** can reset MFA, change owners, create/lock users, or grant roles.
- **Credential control:** can read secrets, mint tokens, issue keys, or sign with sensitive keys.
- **Data control:** can read/export/modify/delete large or sensitive data sets.
- **Operational control:** can halt services, change production settings, or alter network routes.
- **Audit control:** can delete logs or disable monitoring.
- **Privilege escalation:** can create or impersonate principals, change policies, or assume stronger roles.

One permission may fall into multiple categories. Organizations must build their own **privileged entitlement catalog and risk tiers** instead of relying on a static role-name list.

## 4. Accounts, Rights, and Paths to Include in Scope

Privileged reviews fail from the start if they only export ordinary admin accounts.

| Object | Example | Must Verify |
| --- | --- | --- |
| **Named privileged account** | alice-admin, dba-operator. | Linked to exact Person/Engagement and duties. |
| **Secondary account** | Backup admin account, dedicated prod account. | Included in inventory and JML lifecycle? |
| **Shared/emergency account** | break-glass, recovery accounts. | Who manages, usage rules, rotation, audits, and drills? |
| **Service account** | svc-backup, svc-sync. | Workload, owner, credentials, and real scope. |
| **Workload identity** | Service principal, managed identity, K8s ServiceAccount. | Trust scope, role bindings, and owner. |
| **Directory group** | Admin groups, nested groups. | Effective members, inherited rights, non-direct members. |
| **Cloud role/policy binding** | Subscription Owner, cloud permission sets. | Scope, role assumption, trust policy, transitive grants. |
| **App-local role** | Admin granted directly inside SaaS. | Outside IdP groups/SCIM/IGA? |
| **Delegated access** | Access delegated by another owner. | Does delegation have expiry and revocation workflows? |
| **API credential / PAT** | Long-lived access tokens, API keys, certificates. | Owner, rights, expiry, and revocation capability. |
| **Active session** | PAM sessions, app admin sessions. | Can sessions survive after role revocation? |

Ownerless accounts, items skipped in exports, or accounts unmapped to subjects/workloads **must never be assumed harmless**. Define verification workflows and risk mitigations.

## 5. Effective Privileges: Actual Rights Matter More Than Assigned Roles

**Assigned privilege** is a right tied directly to a principal/account in one record. **Effective privilege** is the actual capability usable after evaluating direct rights, inheritance, group relations, conditions, trusts, and activated privileges.

~~~text
Principal A
    ├── Direct app role: reports-reader
    ├── Directory group: operations-team
    │      └── Nested group: production-operators
    │             └── Permission: change deployment
    ├── Cloud role: assume deployment-admin (conditional)
    ├── Delegation: manage secrets for project-X
    └── Old PAT: broadly scoped app token

=> Checking only Direct app role misses multiple privileged paths.
~~~

### 5.1. Sources That Expand Privilege

1. **Nested groups:** indirect members gain rights missing from direct member lists.
2. **Role hierarchy:** senior roles inherit junior permissions per provider design.
3. **Role assumption/delegation:** principals assume stronger roles via trust conditions.
4. **Policy attachment/inheritance:** org, account, project, resource policies, or direct grants combine.
5. **Owner/control-plane rights:** users editing policies or managing credentials can construct escalation paths.
6. **Local grants:** databases/SaaS hold standalone rights outside IdP groups and IGA.
7. **Active sessions/tokens:** stale privileges remain enforceable via sessions/PATs after membership changes.

Not every system uses simple permission addition. **Explicit denies, resource policies, permission boundaries, session policies, ABAC conditions, or SoD** can narrow or widen actual rights beyond role names.

### 5.2. Reading Direct Rights and Testing Executability

For instance, Cloud account A lacks direct Owner yet holds permission to **assign Owner to itself**. Privileged review must flag this **escalation path** rather than concluding Reader-only is safe.

For sensitive systems, use organization-approved **privilege graph/path** analysis to uncover escalation routes. Testing effective rights must stay within authorized scope, avoiding destructive operations or unneeded data access.

## 6. Inventory: Discovering All Privileges Needing Review

Before a review cycle, build a **unified inventory** with reconciled principal IDs and data sources.

~~~mermaid
flowchart LR
    HR["HRIS / contracts<br/>Person + Engagement + JML"] --> IGA["IGA / Identity correlation"]
    IDP["IdP / Directory<br/>Groups + admin roles"] --> IGA
    PAM["PAM / JIT<br/>Privileged sessions + secrets"] --> IGA
    CLOUD["Cloud / K8s / DB / SaaS<br/>Actual grants"] --> IGA
    KEYS["Service registry / token issuer<br/>Workload + credential owner"] --> IGA
    IGA --> INV["Privileged access inventory<br/>Effective scope + owner + risk"]
    INV --> REV["Review + Attestation"]
    REV --> REM["Remediation + Reconciliation"]
    REM --> AUD["Audit / Exceptions / KPIs"]
~~~

### 6.1. What Each Inventory Row Should Answer

| Field | Purpose |
| --- | --- |
| **principalId, accountId** | Account/principal identifier at the provider. |
| **subjectId / engagementId** | Human and current engagement link, for human accounts. |
| **workloadId / ownerTeam** | Owner and application for non-human identities. |
| **targetSystem / tenantId** | System, org, environment, or cloud account. |
| **privilegeId / permissionSet** | Exact privilege and execution capabilities. |
| **resourceScope** | Affected resources/namespaces/projects. |
| **grantSource / inheritancePath** | Direct, group, role, delegation, policy, or PAM origin. |
| **assignmentStatus / accessMode** | Standing, eligible, time-bound, JIT active, disabled... |
| **approvedPurpose / approvalRef** | Business justification/coordination reference. |
| **owner / reviewerCandidate** | Privilege owner and independent reviewer. |
| **grantedAt / effectiveAt / expiresAt** | Grant, activation, and expiration timestamps. |
| **lastUsedAt / lastVerifiedAt** | Observed usage and verification data. |
| **riskTier / reviewDueAt** | Risk tier and review schedule. |
| **mfa / pam / logging controls** | Verified protective controls. |

**Never store raw passwords, tokens, private keys, or session cookies** in inventories. Credential fields should only reference authorized secret management systems.

### 6.2. Reconciling Orphan Accounts

Privileged accounts lacking identifiable owners/subjects should be flagged **UNKNOWN_OWNER** or equivalent exceptions—never guess ownership by similar email. Correlation requires **persistent IDs, ownership sources, and linking evidence**.

## 7. Defining Scope and Prioritizing by Risk

Privileged reviews need not inspect every system to equal depth first. Tier by impact and escalation capability.

| Illustrative Tier | Characteristics | Review Focus |
| --- | --- | --- |
| **Critical** | Can take over domain/IdP, alter trusts, mint admin credentials, control signing keys, or delete logs. | Owners, SoD, JIT, standing privileges, sessions/secrets, frequent verification, and urgent remediation. |
| **High** | Production admin, sensitive data, or broad app permission grants. | Scope, approvals, credentials, audits, and direct entitlements. |
| **Elevated** | Deployment/data-edit rights within one project or service. | Task fit, scope, expiration, and inherited rights. |
| **Routine** | Standard low-impact rights. | Handled by general access reviews; classify accurately. |

This is an **illustrative internal scale**, not a regulatory standard tiering. Organizations set criteria: data sensitivity, policy-edit ability, tenant scope, credential-minting ability, blast radius, exposure, and permanence.

### 7.1. Periodic vs. Event-Driven Reviews

Both complement each other:

- **Periodic review:** scheduled per policy and risk tier.
- **Event-driven review:** triggered on Mover/Leaver, owner change, role edit, new app onboarding, credential breach, trust change, classification change, or unknown-source grants.

No fixed **30/90/180-day** cycle fits every system. Cadences reflect organizational risk and compliance needs. **Leavers require revocation at effective time without waiting for periodic cycles.**

## 8. Who Can Serve as Reviewer? Accountability and Independence

Reviews become meaningless if privilege holders simply check **“I still need this”** as the sole proof.

| Role | Responsibility |
| --- | --- |
| **Identity owner / subject** | Explains current duties and work scope; never an independent approver. |
| **Line manager / sponsor** | Confirms employment/engagement and business need. |
| **Application/system owner** | Understands permissions and operational impact. |
| **Data owner** | Confirms required sensitive-data access scope. |
| **Privileged Access/PAM owner** | Evaluates activation, sessions, credentials, and time limits. |
| **Security / IAM governance** | Sets policies, risk, SoD, exception control, and campaign oversight. |
| **Independent reviewer / second approver** | Provides independent assessment for high-risk privileges. |
| **Implementation owner** | Executes grants/revocations per decision without self-legitimizing access. |
| **Audit** | Assesses evidence, completeness, and control efficacy; usually does not replace business approvers. |

### 8.1. Avoiding Self-Review and Conflicts of Interest

Suppose an IdP admin can modify MFA policies and edit reviewer lists. Letting them certify their own rights destroys independence. For high-impact privileges, separate **owner confirming need**, **reviewer assessing permissions**, **executor**, and **outcome verifier** per risk.

**Managers do not always grasp technical permissions.** Managers confirm business need, while app/security owners must translate technical permission scopes. A simple “Approve” checkbox fails if reviewers lack clarity on what rights are held.

### 8.2. When Reviewers Become Leavers/Movers

Review routing must follow current management authority. If a reviewer left, was suspended, or changed roles losing authority, workflows must **reassign** to an authorized reviewer—never route to old accounts or auto-approve due to missing reviewers.

## 9. Evidence Package: What Evidence Should Reviewers See?

Reviews showing only **group names and Approve/Reject buttons** lack crucial context.

### 9.1. Minimum Evidence Table

| Data | Question the Evidence Helps Answer |
| --- | --- |
| **Subject/Engagement/Account** | Exact person or workload? Still valid? |
| **Business purpose** | Do current duties require this access? |
| **Permissions and effective scope** | What actions are possible, on which tenant/resource/environment? |
| **Grant source** | From request, group, inheritance, local role, or manual override? |
| **Approval and policy version** | Who granted it, on what basis, still valid? |
| **Role owner and risk tier** | Who owns the meaning and impact of this role? |
| **Last use / usage patterns** | Any observed usage data, from which log source and window? |
| **MFA/PAM/JIT/session controls** | Verified controls or merely self-declared? |
| **Credential age/rotation metadata** | Credentials valid and properly governed? |
| **SoD and escalation findings** | Any conflicting combos or transitive grant capabilities? |
| **JML changes and expiry** | Mover/Leaver, contract change, or expired assignment? |
| **Existing exceptions / incidents** | Any vulnerabilities or urgent remediation items? |

### 9.2. Limits of Usage Evidence

**LastUsedAt** is never sole proof to keep or revoke rights:

- Valid break-glass accounts may go unused for long stretches.
- Frequent use of a privileged role does not prove tenant-wide scope is needed.
- Missing logs might mean incomplete log collection, not zero activity.
- Users may exercise rights out of broken processes or convenience rather than real need.

Base reviews on **job purpose, permission impact, owner authority, and technical evidence**. Usage data supports decisions rather than replacing them.

## 10. End-to-End Privileged Review Workflow

~~~mermaid
flowchart TD
    A["Define review scope<br/>risk tier + dueAt"] --> B["Discovery / inventory<br/>accounts + roles + tokens + delegations"]
    B --> C["Identity correlation<br/>Person/Engagement or Workload/Owner"]
    C --> D["Compute effective privileges<br/>scope + escalation paths"]
    D --> E["Prepare evidence package<br/>usage + approval + JML + controls"]
    E --> F["Independent reviewer<br/>confirm need + SoD"]
    F --> G{"Decision"}
    G -->|"Justified Keep"| H["Set next review/expiry<br/>record attestation"]
    G -->|"Reduce/Convert to JIT"| I["Remediation per policy"]
    G -->|"Revoke / Suspend"| I
    G -->|"Unclear"| J["Owner-assigned exception<br/>bounded risk + deadline"]
    I --> K["Provision/Deprovision<br/>IdP/SCIM/PAM/app/cloud"]
    K --> L["Readback + verify effective access<br/>sessions/tokens/secrets"]
    L --> M{"Verified?"}
    M -->|"Yes"| N["Close review + audit"]
    M -->|"No"| J
    J --> L
    H --> N
~~~

### 10.1. Phase 1 – Preparation

1. Define systems, tenants, environments, risk tiers, and review periods.
2. Pull inventories and correlate identities via stable IDs.
3. Compute direct, inherited, delegated, and escalation privileges.
4. Verify owners and assign proper reviewers.
5. Collect appropriately fresh evidence packages.
6. Flag **Leavers, orphans, suspected leaked credentials, and unusual new grants** for urgent runbooks instead of waiting for periodic completion.

### 10.2. Phase 2 – Attestation

1. Reviewers examine current duties and actual permissions.
2. Verify owner, engagement, risk, SoD, and protective conditions.
3. Choose explicit decisions: **keep, narrow, convert to JIT, revoke, or investigate**.
4. Record concrete reasons, scopes, durations, and approvers.
5. For high-risk rights, trigger additional independent review steps per policy.

### 10.3. Phase 3 – Remediation and Verification

1. Create technical tasks to enforce decisions.
2. Revoke/modify roles via proper provider mechanisms: directory, SCIM, local APIs, cloud IAM, PAM.
3. Revoke rights across **groups, direct roles, delegations, and credentials** within scope.
4. Handle active sessions/tokens if policy and capabilities require.
5. Read back states on every target, verifying **effective permissions**.
6. Close only with evidence, or log incomplete remediation exceptions with owners and deadlines.

## 11. Review Decisions and Execution

| Decision | Meaning | Concrete Action |
| --- | --- | --- |
| **RETAIN** | Access remains needed and controls fit. | Save reason, owner, scope, expiry, and next review date. |
| **REDUCE_SCOPE** | Task still needed, yet scope is too broad. | Narrow actions, resources, tenants, or environments. |
| **REPLACE_ROLE** | Current role is not minimal. | Swap for approved role; check SoD and inherited rights. |
| **CONVERT_TO_JIT** | Needed only during specific tasks. | Drop standing privilege; enforce time-bound, approved JIT/PAM. |
| **REVOKE** | No justification remains. | Delete/disable assignment and verify at targets. |
| **SUSPEND_PENDING_REVIEW** | Uncertain need or risk detected. | Restrict access per policy; set owner, deadline, and restore rules. |
| **INVESTIGATE** | Owner/identity/permission data ambiguous. | Open exception, gather evidence, never auto-approve. |
| **ACCEPT_EXCEPTION** | Risk accepted within approved scope and window. | Record authorized approver, reason, compensating controls, and expiry. |

**Retain does not mean infinite extension.** If access originally carried `expiresAt`, reviews must confirm whether and why to extend. For special rights, set **re-check checkpoints** and JML-driven revocation hooks.

### 11.1. Never Issue Unscoped “Revoke”

When revoking a role, know **all sources granting it**. Deleting one IdP group fails if apps hold direct local admin roles or service principals hold other tokens. Conversely, wiping an entire production account used by a valid workload can cause outages; design replacements or safe narrowing first.

## 12. Reviewing Standing Privileges vs. Just-in-Time Privileges

**Standing privilege** is special privilege permanently available without per-need activation. **JIT eligible access** is the ability to request/activate privilege within defined durations and conditions.

| Mechanism | What to Review |
| --- | --- |
| **Standing admin** | Is continuous access needed? Can it narrow or move to JIT? |
| **JIT eligibility** | Is the user still eligible to activate this privilege? |
| **JIT activation** | Which activations occurred, durations, approvals, scopes, and sessions? |
| **PAM vault access** | Who can view/retrieve credentials or open admin sessions? |
| **PAM session policy** | MFA, recording/logs, time limits, command restrictions, and termination? |
| **Emergency roles** | Used outside emergencies? Test schedules and post-reviews? |

**Never assume “zero standing admin” means zero risk** if users can self-activate admin without proper controls. Reviews must inspect **eligibility, activation mechanics, and constraints**.

### 12.1. Inspecting Real Duration of Privileges

A 60-minute JIT role lowers exposure, yet if **refresh tokens, session cookies, or direct grants** outlive 60 minutes, nominal bounds remain unenforced.

Compare **activation ended** against **privilege no longer usable**. Depending on products, this may require revoking sessions, tokens, or re-checking API roles after expiry.

## 13. Break-Glass and Emergency Rights: Special Reviews

**Break-glass** accounts exist to restore administration during severe failures like IdP/PAM outages. Thus they must exist despite rare use; the fix for zero login logs is not deleting them.

### 13.1. Break-Glass Review Contents

- **Purpose:** strictly which incident classes?
- **Owners and activation approvers:** who manages and authorizes use?
- **Credential custody:** protected against unauthorized access, verifiable who used it?
- **Dependency isolation:** are backup accounts independent of the very IdP/PAM they must rescue?
- **MFA or appropriate protections:** avoid single points of failure while ensuring risk control.
- **Monitoring:** does every use alert security/on-call and log reliably?
- **Testing:** tested on approved schedules without destructive operations?
- **Post-use:** investigated, rotated/recovered, and activity reviewed after use?
- **Expiry/ownership:** custodians still valid and handed over on Mover/Leaver?

### 13.2. Do Not Conflate Break-Glass With Routine Admins

A broad emergency account may be required for continuity, yet **must never handle everyday tickets**. Any non-emergency use must trigger alerts and investigations. Reviews may keep the account while **rejecting current credential storage, custodian count, or monitoring**—requiring control remediation rather than marking Retain.

## 14. Reviewing Service Accounts and Workload Identities

Non-human accounts rarely appear in HRIS and are easily overlooked in department-based access reviews.

### 14.1. Evidence for Non-Human Identities

| Attribute | What to Verify |
| --- | --- |
| **principalId / serviceAccountId** | Which technical principal and platform? |
| **workloadId / applicationId** | Which job, pipeline, daemon, or app uses it? |
| **ownerTeam / technicalOwner** | Who maintains, approves, and receives alerts? |
| **resourceScope / permissionSet** | Minimal needed rights or tenant-wide admin role? |
| **credential type** | Managed identity, federated token, or which key/cert/secret? |
| **rotation / expiry / last use** | Credentials still safe and monitored? |
| **environment** | Dev, staging, or production privileges? |
| **deployment/trust configuration** | Which workloads may assume or use the principal? |
| **decommission plan** | On service retirement, who revokes rights and credentials? |

### 14.2. Example: Overprivileged Pipeline

A pipeline only deploys **orders-api** into namespace **orders-prod**, yet uses a service principal holding **Owner** over the entire cloud subscription.

Review should:

1. Confirm which jobs truly use the service principal.
2. Identify needed operations: read artifacts, update deployments, read specific secrets.
3. Enumerate actual rights including role assignments, secret access, and transitive grants.
4. Design resource- and action-scoped roles, testing in permitted environments.
5. Migrate to workload identities/short-lived tokens where platform and threat model fit.
6. Revoke excess Owner role and confirm pipeline works with new permissions.
7. Verify no old credentials or trusts can invoke broad rights.

**Never keep a departed employee's rights active just to keep a pipeline running.** Workloads need dedicated principals and owners.

### 14.3. Owner Transfers or Leaves the Organization

When a workload custodian undergoes Mover/Leaver:

- Transfer **ownerTeam** and operational accountability to an approved owner.
- Inspect whether credentials were shared or tied to personal PATs.
- Rotate or revoke secrets under reasonable risk using managed machine identities.
- Re-check roles/permissions against current workload needs.
- Avoid rushing deletion of business-critical workloads, while enforcing restrictions if owners remain unclear.

## 15. Privileged Review in Joiner–Mover–Leaver

### 15.1. Joiner: Do Not Grant Admin Upon Account Creation

New hires may be pre-provisioned in directories or IdPs before start dates. Account existence **is not grounds to activate special roles**.

Recommended flow:

1. HRIS verifies Person, Engagement, Start date, worker type, and department.
2. IAM resolves subject ID and maps accurate accounts across providers.
3. Assess whether duties truly require special privileges or narrow roles suffice.
4. Owners approve role/scope; Security/PAM check SoD and extra safeguards.
5. If needed, grant **eligibility** ahead while allowing activation only once engagement is effective and conditions pass.
6. Enable MFA/step-up, session monitoring, and policy expirations.
7. Reconcile actual permissions and schedule risk-based reviews.

**Never turn on standing admin simply because staff belong to IT.** Helpdesk, app deployment, and domain administration require distinct scopes.

### 15.2. Mover: Re-Certify Immediately Upon Role Changes

When staff change departments, projects, managers, or relationship types:

- Recompute **required privileges** for new duties.
- Identify standing roles, JIT eligibilities, and local grants from prior duties.
- Reassign approval owners and pending review routes.
- Revoke unjustified permissions, handling old sessions/tokens as needed.
- Grant new privileges only after eligibility, SoD, and scope approvals.
- Verify at apps/clouds/resources instead of checking only IdP groups.

For instance, someone transferring from **Database Operations** to **Product Management** may still view dashboards yet **loses justification to administer production databases**. Adding viewer roles alone turns old DBA rights into residual access.

### 15.3. Leaver: Urgent Revocation Without Waiting for Review Cycles

When engagements end, block the individual's ability to exercise privilege:

| Scope | What to Check |
| --- | --- |
| **Directory/IdP** | Disable account, privileged groups, and secondary admins. |
| **Cloud/IAM/PAM** | Roles, eligibility, active elevations, sessions, and role assumptions. |
| **SaaS/SCIM** | App-local admins, User active states, groups, and delegated grants. |
| **Credentials** | Related API keys, PATs, secrets, certificates, and tokens. |
| **Workload ownership** | Hand over owners/credentials for still-valid jobs. |
| **Incident visibility** | Signs of privileged use near or after termination time? |

**Successful IdP disable does not close admin sessions across every SaaS** or cancel issued access tokens. Each access path requires provider-specific handling and reconciliation.

### 15.4. Rehire, Contractors, and Suspensions

- **Rehire:** verify same Person under a new Engagement; never auto-reactivate old grants/secrets.
- **Contractor:** special privileges must track contracts, sponsors, scopes, and end dates.
- **Suspended/On leave:** policies may pause privileges; re-evaluate upon return rather than auto-reopening all roles.
- **Manager change:** changing approvers does not automatically give the new manager the old manager's privileges.

## 16. Connecting Privileged Review With IdP, SSO, SCIM, and PAM

Privilege information often spans multiple systems:

| System | Data Provided to Reviews | What Must Be Checked Elsewhere |
| --- | --- | --- |
| **HRIS / contracts** | Employment status, manager, position, effective date. | Does not show actual SaaS roles. |
| **IGA** | Requests, approvals, SoD, expected entitlements, review workflows. | Must reconcile provisioned rights at targets. |
| **IdP / directory** | Accounts, groups, app assignments, sign-ins, and MFA. | Misses app-local roles or PATs. |
| **SSO SAML/OIDC** | Authentication and claim/role snapshots at issuance. | Does not prove old-session roles were revoked. |
| **SCIM** | User/Group provisioning and provider update status. | Does not standardize all admin permissions, local sessions, or secrets. |
| **PAM/PIM** | Vault access, eligible roles, elevations, sessions, credential controls. | May miss direct access paths bypassing PAM. |
| **Application/resource API** | Direct admin roles, behavior, and permission execution. | Must map exact subjects and approval sources. |

### 16.1. Why Not Rely Solely on SSO Claims?

An OIDC token may contain **groups** claims at login time; even after group removal, the token remains valid until expiration. SaaS apps may also store roles in standalone sessions. Reviews must inspect **session/token lifetimes, API rights, invalidation mechanisms, and direct non-IdP assignments**.

### 16.2. Why SCIM Success Is Insufficient

A PATCH removing a member from a SCIM Group may return success, yet:

- The app holds directly granted local roles.
- Rights are inherited from another group.
- Old sessions still cache roles.
- Standalone API keys still hold admin scopes.
- Provider replication lags across regions.

**Reviews must close only to the verified scope**, or document uninspected access paths and owner-assigned exceptions.

## 17. SoD, Toxic Combinations, and Escalation Paths

**Separation of Duties (SoD)** prevents one person from both executing and approving conflicting steps inside a transaction or workflow.

| Permission Pair | Risk | What to Check |
| --- | --- | --- |
| Create vendor + approve payment. | Financial workflow fraud. | Business-aligned static/dynamic SoD. |
| Create user + self-assign admin role. | Control-plane privilege escalation. | Separate executors and reviewers. |
| Manage logs + delete sensitive logs. | Conceal activity traces. | Restrict rights, protect logs independently. |
| Manage keys + approve key usage. | Secret/PKI abuse. | Dual control and auditing where fit. |
| Edit CI pipeline + bypass approval gate. | Uncontrolled artifacts pushed to prod. | Protect workflows, signing, independent approvals. |

### 17.1. Reviewing Inherited and Transitive Grant Rights

A principal may hold seemingly harmless permissions that combine into escalation paths—e.g., editing role bindings plus creating workloads using those bindings. Reviews must evaluate **ability to re-grant, impersonate, assume roles, or modify policies**—not merely data CRUD.

### 17.2. DSD and Real Transactions

**Dynamic SoD** can prevent simultaneously activating conflicting roles in one session or transaction if apps support it. Yet static-group systems often cannot tell whether one person executes both steps of a transaction. Enforce SoD inside **workflows/transactions** and auditing, never claiming removing one group eliminated all risks.

## 18. Reviewing Dormant Accounts and Unused Privileges

**Dormant privileged access** is a surviving right or account showing no usage signs over a policy-defined period.

### 18.1. Dormancy Is a Signal, Not a Final Verdict

Reviews must classify:

- **Obsolete duty role:** eligible for revocation.
- **Incident-only role:** verify purpose, controls, and planned drills.
- **Infrequent scheduled service account:** check job schedules and log completeness.
- **Migrated account:** confirm decommissioned with no legacy paths left.
- **Missing logs:** never treat empty `lastUsedAt` as unused.

### 18.2. Handling Inactive Privileges

1. Check current owner and duties.
2. Determine observation window and log coverage.
3. Assess impact of revoking or narrowing scope.
4. If unjustified, revoke via approved workflow.
5. For break-glass, check owner/continuity rather than deleting blindly.
6. Reconcile sessions, credentials, and roles at providers post-action.

## 19. Reviewing Privileged Credentials, Secrets, and Sessions

Privileges can ride on artifacts absent from User/Group inventories:

- Shared service account passwords/secrets.
- API keys, Personal Access Tokens (PATs), refresh tokens.
- SSH keys, certificates, and machine-bound credentials.
- OAuth client credentials, cloud access keys.
- Checked-out PAM credentials or active sessions.
- Offline recovery tokens, break-glass credentials.

### 19.1. Credential Review Questions

| Question | Why It Matters |
| --- | --- |
| Where is the secret stored and who can fetch it? | Secret read access can equal principal impersonation. |
| Does the credential have an explicit owner/workload? | Prevents ownerless shared secrets. |
| Are TTL/rotation appropriate? | Shrinks window an exposed credential stays usable. |
| Are copies sitting in CI logs, code, or tickets? | Copies bypass PAM/secret managers. |
| Does the token hold exact scope/audience/issuer? | Determines which APIs/resources the credential accesses. |
| On account revocation, does the provider invalidate the credential? | Prevents residual access paths. |
| Who can mint new tokens/secrets? | Any escalation path via credential creation? |

Never require reviewers to **view raw passwords or export private keys** to prove existence. Use protected metadata: IDs, owners, statuses, `rotationAt`, `expiresAt`, `lastUseAt`, and vault/issuer verification.

### 19.2. Long-Lived Sessions After Role Revocation

When ending JIT elevation or Leaver, never just strip groups assuming active sessions die. Check whether products support **session termination, token revocation, per-request re-evaluation, or shorter token lifetimes**. Where unsupported, log technical limits and mitigations.

## 20. Making Decisions When Reviews Risk Service Disruption

Revoking privileged access can occasionally impact production. That is no excuse for eternal privileges, yet never delete machine accounts before mapping dependencies.

### 20.1. Safe Change Sequence

1. **Confirm target need:** which functions do tasks/workloads still require?
2. **Propose narrower replacement rights** with owner approval.
3. **Test** in authorized environments/flows without destructive probing.
4. **Migrate dependencies** to new principals or narrow roles per change plan.
5. **Revoke broad rights** per approved schedule.
6. **Read back effective permissions** at providers and verify valid jobs run.
7. **Monitor post-change** with controlled rollback if needed.
8. **Close exceptions** only once excess risk is removed or validly accepted with deadlines.

### 20.2. Do Not Legitimize Permanent Exceptions

If a job still depends on an overbroad admin role, reviews may record a time-bound **exception** to implement a fix. Exceptions need owners, risk statements, mitigations, completion deadlines, and proper acceptors—never mark Retain forever simply because “cannot fix right now.”

## 21. Event-Driven Reviews: Detecting Abnormal Privilege Changes

Alongside periodic cycles, trigger reviews on signals:

| Event | Required Review |
| --- | --- |
| **Manager/department/job changes** | Check privileged eligibility and old rights; reassign authorized reviewer. |
| **Employee/Contractor Leaver** | Immediate revocation, inspect independent privileges, active sessions, and PATs. |
| **Service account owner change** | Confirm workload still needed, hand over secrets and rights. |
| **New admin role grant** | Check approval, SoD, scope, expiry, and creation source. |
| **Abnormal JIT activation** | Inspect reason, device, timing, session, and behavior. |
| **Privilege escalation path found** | Assess impact, block path, and fix policies. |
| **Key/token suspected leaked** | Revoke or rotate suitably, assess impacted resources. |
| **Role definition changed** | Re-evaluate all principals inheriting new permissions. |
| **SaaS vendor alters permission model** | Update mappings and effective access review. |
| **Trust/SSO or federation config edit** | Inspect issuers, scopes, client roles, and unintended login paths. |

### 21.1. Late Events Must Never Re-Grant Privileges

Suppose Mover needed to remove an admin role yet the connector timed out. Then HRIS emits Leaver and the account is disabled. A retrying stale Mover job must never restore the admin role. Enforce **source versions, effectiveAt, idempotency, and current authoritative state checks** prior to permission writes.

## 22. Cross-System Recertification and Reconciliation

**Reconciliation** compares **expected privileged access** against **actual effective access** at target systems.

### 22.1. Common Drifts

| Drift | Example | Remediation Flow |
| --- | --- | --- |
| **Excess privilege** | Mover still holds database admin. | Prioritize revocation, inspect sessions and residue cause. |
| **Missing approved privilege** | PAM approved yet JIT role failed to activate. | Fix exact connector/policy, never grant global admin. |
| **Orphan principal** | Cloud service principal has no owner. | Investigate, contain risk, identify workload or decommission. |
| **Direct local grant** | SaaS has admin role outside IdP groups. | Inventory and revoke/standardize governance. |
| **Stale eligibility** | Mover can still request old JIT admin. | Recompute eligibility and policies. |
| **Expired assignment active** | Temporary role stays usable past `expiresAt`. | Revoke and verify at API/resource. |
| **Session/token drift** | Role removed yet token keeps old scope. | Mitigate sessions/tokens and log time boundaries. |
| **Group nesting** | Indirect member stays admin. | Determine effective membership and all grant paths. |

### 22.2. Never Close a Review From One Layer Succeeding

~~~text
Review decision: REVOKE
    ↓
IGA remediation task: SENT
    ↓
SCIM Group PATCH: HTTP 204
    ↓
Application local role: still ACTIVE
    ↓
PAM session: still open
    ↓
Effective access: NOT YET REVOKED
~~~

To verify revocation, combine **account/role/group states** and **relevant execution paths**. If one system cannot be verified, state the limitation explicitly rather than inferring from another system.

## 23. Case Study 1: Mover Retains Production Privileges

**Fictional context:** Minh was an SRE permitted to modify production policies via cloud role **ProductionAdmin**. On **12/01**, Minh moves to Product Analytics, needing only operational dashboard read access. HRIS records Mover on time, yet one cloud assignment sits outside the IGA connector.

| Timestamp | Event | Status/Risk |
| --- | --- | --- |
| **11/30 16:00** | HRIS records Mover, effectiveAt = 12/01 08:00. | Business basis established. |
| **12/01 08:00** | IGA computes dropping privileged eligibility and SRE role. | Expected privilege excludes ProductionAdmin. |
| **12/01 08:02** | IdP group SRE removed. | Proves only that this group changed. |
| **12/01 08:05** | Cloud inventory still sees direct ProductionAdmin assignment. | Privilege drift from direct grant path. |
| **12/01 08:07** | Reviewer and Security confirm Minh no longer holds prod ops duties. | Decision REVOKE, not Retain. |
| **12/01 08:10** | IAM/cloud owner revokes direct role; inspects active tokens/sessions. | Assess old-privilege window. |
| **12/01 08:13** | Cloud readback shows role gone; authorized simulation/tests confirm admin actions denied. | In-scope revocation evidence obtained. |
| **12/01 08:15** | Log outcome, manual grant source, and controls blocking re-grant. | Systemic remediation. |

### 23.1. Lessons

1. **Account still authenticating normally** does not mean rights remain valid.
2. **Removing IdP groups is insufficient** when direct cloud roles exist.
3. Reviews must read **effective privileges** from enforcement sources.
4. Movers require **event-driven** action rather than waiting for periodic cycles.
5. Determine why privileges were granted outside IGA and how many similar principals exist.
6. Close reviews after **revoke verified**, not after sending tickets.

## 24. Case Study 2: Ownerless Privileged Service Principal

**Fictional context:** service principal **svc-data-export** previously ran a data transfer job. The job migrated to a new system, yet the principal keeps read access to all databases and access-key creation rights. Its creator engineer left two months ago.

### 24.1. Review Findings

| Evidence | Outcome |
| --- | --- |
| Service catalog | No active production jobs registered using principal. |
| Owner mapping | Owner points to a Leaver employee; no current ownerTeam. |
| Cloud IAM | Broad data roles and credential-creation rights. |
| Last used | Zero activity in 45 days; logs have coverage gaps. |
| Secret manager | One unrotated credential with unknown consumers. |
| PAM/IGA inventory | Principal omitted from human-account review cycles. |

### 24.2. Handling Workflow

1. **Never assume empty `lastUsedAt` guarantees disuse**; verify job schedules, service catalogs, and related owners.
2. Assign an interim investigation owner with a clear deadline.
3. Use authorized checks to confirm whether workloads still depend on it.
4. If retired completely, revoke roles and credentials, and disable/decommission principal per policy.
5. If still needed, transfer owner, design narrow roles, and use managed credentials before stripping broad rights.
6. Re-verify cloud rights, tokens/secrets, and logs; confirm zero out-of-scope usage paths remain.
7. Log incident and improve **workload owner handover on Leaver**.

**Lesson:** privileged reviews must cover **non-human identities**, not just HRIS employee lists.

## 25. Case Study 3: Break-Glass Account Kept While Controls Change

**Fictional context:** security reviews tenant-wide account `emergency-admin`. It rarely logs in, yet multiple admins know the same password with no dedicated usage alerts.

The right decision **is not necessarily deleting the account**, as recovery when IdP/PAM fails remains vital. Instead:

1. Define permitted emergency use cases.
2. Evaluate single points of failure and who can retrieve credentials.
3. Move credentials into proper storage, shrink custodians, and record usage evidence.
4. Set alerts to accountable teams whenever the account is used.
5. Test recovery safely with approvals.
6. Run post-use reviews and rotate on use or suspected exposure per policy.
7. Set next review deadline, owner, and evidence.

The decision can be **RETAIN WITH REMEDIATION**: preserve emergency capability while rejecting current protections. Never mark **COMPLIANT** while major control gaps stay open without approved exceptions.

## 26. Pseudocode for Orchestrating Privileged Review

~~~text
startPrivilegedReview(scope, reviewPolicy):
    targets = discoverAuthorizedPrivilegedTargets(scope)
    inventory = collectDirectAndDerivedPrivilegeGrants(targets)
    correlated = linkToVerifiedPersonsEngagementsOrWorkloadOwners(inventory)

    for privilege in correlated:
        if privilege.identityMappingIsAmbiguous:
            openIdentityExceptionAndConsiderRiskMitigation(privilege)
            continue

        effective = calculateEffectivePrivilegeAndEscalationPaths(privilege)
        risk = assessPrivilegeRisk(effective, reviewPolicy)

        if privilege.subjectIsTerminated or privilege.credentialCompromised:
            triggerUrgentRevocationRunbook(privilege)
            continue

        evidence = createLeastDataEvidencePackage(
            privilege, effective, risk, usageCoverage, approvals, controls
        )
        reviewer = assignIndependentEligibleReviewer(evidence)
        requestAttestation(reviewer, evidence, reviewDueAt(risk))

onReviewDecision(decision):
    verifyReviewerAuthorityAndNoSelfApproval(decision)
    verifyDecisionIsCurrent(decision.subject, decision.target)

    if decision.action == "RETAIN":
        recordReasonScopeExpiryAndNextReview(decision)
    else if decision.action in ["REVOKE", "REDUCE", "CONVERT_TO_JIT"]:
        planAuthorizedSafeRemediation(decision)
        executeViaCorrectProviderAndTrackEachTarget(decision)
        verifyEffectiveAccessCredentialAndSessionState(decision)
    else:
        openTrackedExceptionWithOwnerDeadlineAndCompensatingControls(decision)

    recordImmutableAuditReferencesWithoutSecrets(decision)
~~~

This is **architectural pseudocode**, not runnable software. Real implementations handle pagination, retries, idempotency, rate limits, versions/ETags, concurrency, reviewer rights, change management, and per-target states. Most importantly: **newer Mover/Leaver events must override stale attestations or old retries**.

### 26.1. Reject Attestations Based on Stale Snapshots

Suppose a reviewer keeps access at 09:00 based on ACTIVE employee data, while HRIS issued a late-arriving Leaver effective at 08:30. Workflows must **re-check authoritative state when applying decisions**, preventing stale approvals from reopening revoked roles.

## 27. Audit Logs and Recertification Evidence

Privileged reviews must prove **inspected scope, evidence shown to reviewers, decisions, approvers, remediation steps, and final state**.

### 27.1. Fields to Include

| Field | Purpose |
| --- | --- |
| **reviewId / campaignId / eventId** | Distinguishes review cycle and triggering event. |
| **principalId / subjectId / engagementId / workloadId** | Identifies exact human or machine identity. |
| **targetSystem / tenantId / accountId** | Specifies system, tenant, and account. |
| **privilegeId / effectivePermissionSet / scope** | Describes evaluated permissions. |
| **grantSource / inheritancePath** | Direct, indirect, delegated, or eligible JIT origin. |
| **riskTier / policyVersion / sodResults** | Risk evaluation basis. |
| **reviewerId / reviewerRole / approvalRef** | Proves authority and independence. |
| **evidenceSnapshotAt / sourceVersions** | Shows which data was viewed and its freshness. |
| **reviewDecision / reason / decisionAt** | Conclusion and explicit justification. |
| **remediationTaskId / providerResponse** | Traces technical modifications. |
| **verifiedAt / verificationMethod** | Evidence that permissions match expected state. |
| **exceptionId / owner / dueAt** | Tracks exceptions, risk limits, and deadlines. |

Internal audit event example with fictional identifiers:

~~~json
{
  "eventType": "PRIVILEGED_ACCESS_REVIEW_COMPLETED",
  "reviewId": "priv-review-202612-041",
  "principalId": "cloud-principal-715",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "targetSystem": "production-cloud",
  "tenantId": "tenant-a",
  "privilegeId": "ProductionAdmin",
  "resourceScope": "subscription-prod-a",
  "grantSource": "DIRECT_ROLE_ASSIGNMENT",
  "riskTier": "CRITICAL",
  "evidenceSnapshotAt": "2026-12-01T01:05:00Z",
  "reviewerId": "security-reviewer-2088",
  "decision": "REVOKE",
  "decisionReason": "Mover: no longer has production operations duties",
  "remediationTaskId": "iam-revoke-772",
  "providerResult": "SUCCESS",
  "effectiveAccessResult": "REVOKED_VERIFIED",
  "verifiedAt": "2026-12-01T01:13:00Z",
  "exceptionId": null
}
~~~

This schema is an **illustrative example**, not a standard format of IAM/PAM or any provider. `REVOKED_VERIFIED` requires inspection evidence; changing a status string in a log creates no technical assurance.

### 27.2. Protecting Review Data

Evidence packages may contain staffing positions, admin catalogs, escalation paths, or sensitive credential metadata. Share strictly on **need-to-know**, audit who viewed them, and enforce valid retention. Never embed raw passwords, private keys, tokens, or session cookies in tickets, exports, or screenshots.

## 28. Metrics Measuring Privileged Review Effectiveness

| Metric | Suggested Formula/Method | What It Reflects |
| --- | --- | --- |
| **Privileged inventory coverage** | Discovered & correlated in-scope principals/grants ÷ evidence-backed estimated total. | Catalog completeness. |
| **Owner coverage** | Privileged principals with valid owners ÷ total inspected principals. | Orphan accounts. |
| **Review completion on time** | Reviews with valid decisions on time ÷ total due. | Review discipline. |
| **Reviewer independence coverage** | High-risk reviews meeting independence rules ÷ total in scope. | Self-approval risk. |
| **Excess privilege findings** | Grants exceeding need, over-scoped, or unapproved. | Privilege creep and broad roles. |
| **Standing-to-JIT conversion** | Standing grants converted to JIT post-review ÷ eligible grants. | Shrinking privilege windows. |
| **Mean/percentile revoke latency** | From decision/effective time until verified revocation. | Risk-reduction speed. |
| **Mover/Leaver privileged residue** | Grants/credentials/sessions verified still valid post-cutoff. | Residual access. |
| **Dormant privileged grants** | Unused unjustified grants in period, accounting for log coverage. | Potential excess rights. |
| **SoD/escalation findings** | Unresolved escalation paths or conflicting combos. | Transitive/self-grant risk. |
| **Exception aging** | Overdue, ownerless, or unmitigated exceptions. | Security debt. |
| **Remediation verified rate** | Reduce/Revoke/JIT decisions with proper readback ÷ total needing fixes. | Whether reviews drive real changes. |
| **Non-human privileged owner coverage** | Service principals with valid workload/owner/credential policies. | Machine account risk. |
| **Break-glass control verification** | Emergency accounts with timely owners, monitoring, drills, and post-reviews. | Controlled continuity. |

Never set targets based solely on fast **Approvals** or closed tickets. A campaign with **100% attestation** yet **0% revocation verification** does not prove access is safe.

### 28.1. Data Scope and Limitations

Reports must explicitly state **which providers were checked, which lacked APIs, which accounts lacked logs, which tokens cannot be instantly revoked, and actual verification scope**. Avoid claiming “zero residual privilege” when blind spots remain.

## 29. Common Mistakes in Privileged Reviews

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| **Pulling admin lists only from IdP** | Misses local roles, cloud IAM, service accounts. | Multi-source inventory, compute effective grants. |
| **Reviewers certifying their own access** | Conflict of interest. | Separate reviewers from privilege holders. |
| **Showing role names without permissions** | Decisions blind to impact. | Include scopes and effective access in evidence packages. |
| **Retaining because previously granted** | Legitimizes privilege creep. | Verify current duties and approvals. |
| **Immediately wiping all recently unused accounts** | Can break break-glass or valid batch jobs. | Assess purpose, run schedules, log coverage. |
| **Keeping admin out of fear of breaking prod** | Unbounded broad privileges. | Safe change plans and time-bound exceptions. |
| **Ignoring JIT eligibility** | Principals can self-activate special rights. | Review both eligibility and activations. |
| **Checking only direct Group membership** | Misses nested groups, role assumptions. | Compute effective privilege and escalation paths. |
| **Trusting SCIM 200/204 as complete** | App-local admins or tokens retain rights. | Readback and check sessions/APIs. |
| **Not updating reviewers on Mover** | Decisions made by unempowered users. | Current manager/owner mappings. |
| **Waiting for review cycles on Leaver** | Departed staff retain sensitive rights. | Immediate event-driven revocation. |
| **Skipping credentials and PATs** | Residual non-SSO rights persist. | Inventory credentials and token lifecycles. |
| **Failing to track exception states** | Incomplete tasks marked done. | Owner-assigned exceptions with deadlines and compensating controls. |
| **Collecting raw secrets as evidence** | Creates new credential leaks. | Store only protected metadata/references. |

## 30. Checklist for Conducting Privileged Reviews

1. Is there a **catalog of privileged roles/permissions** by impact and risk tier, not just admin names?
2. Are **human admins, secondary accounts, break-glass, service/workload principals, API keys, PATs, and delegations** inventoried?
3. Are accounts reliably linked to **subjectId + engagementId** or **workloadId + ownerTeam**?
4. Are **direct, inherited, nested group, role-assumption, local grants, and escalation paths** collected?
5. Are exact **resource/tenant/environment scopes**, transitive grant rights, and time validity recorded?
6. Are review scope and cadences prioritized by **risk**, not user headcount alone?
7. Are **event-driven** reviews triggered on Mover, Leaver, owner change, new grants, incidents, and role edits?
8. Do reviewers see full context: **permissions, purpose, owner, approval, usage coverage, credentials, and SoD**?
9. Are mechanisms enforced against **self-review/self-approval** and to replace disqualified reviewers?
10. Does each Retain/Reduce/Revoke/JIT decision record **reason, scope, expiry, and authority**?
11. Are **JIT eligibility, active elevations, PAM vault access, and privileged sessions** all evaluated?
12. For break-glass, are **purpose, credential custody, monitoring, testing, and post-reviews** verified?
13. For service principals, are **owners/workloads, least scope, credential lifecycles, and decommission plans** verified?
14. Does **Joiner** avoid standing admin grants before Start dates or approvals?
15. Does **Mover** revoke old roles and update owners/reviewers rather than only granting new roles?
16. Does **Leaver** revoke rights across IdP, directory, cloud, SaaS, PAM, and scoped credentials/sessions/tokens?
17. Are rehires treated as **new engagements**, avoiding auto-restoration of old privileges?
18. Are **SoD, role hierarchies, local admins, policy/secret/credential edit rights**, and escalation paths checked?
19. Are **safe change** processes used when narrowing production workload rights instead of keeping perpetual admin?
20. Are **stale events, post-Leaver Mover retries, and stale-snapshot attestations** prevented?
21. After Reduce/Revoke decisions, are **roles/groups read back and effective access checked** at targets?
22. Are surviving **app sessions, OAuth tokens, PATs, API keys, certificates** handled per capability?
23. Do unverified exceptions carry **owners, risk tiers, deadlines, mitigations, and alerts**?
24. Are audits saved for **reviewers, evidence versions, decisions, approvals, remediations, and verification outcomes** without exposing secrets?
25. Are **coverage, completion, excess privilege, revoke latency, orphan/service accounts, SoD, and remediation verified rates** measured?
26. Do reports honestly disclose **unobservable systems, rights, and access paths** instead of claiming absolute safety?

**Key takeaway:** **Privileged review is the recertification of special privileges based on current need, impact scope, and real evidence**, not merely checking admin lists or periodic sign-offs. Review **both humans and workloads, direct and inherited rights, standing and JIT, break-glass, tokens/credentials, and escalation capabilities**. Connecting reviews with **Joiner–Mover–Leaver, IdP/SSO, SCIM, PAM, RBAC/ABAC, and SoD** enables timely narrowing or revocation. Ultimate value lies not in recorded **RETAIN/REVOKE** decisions, but in **verified effective rights**, governed exceptions, and accountability backed by reliable audit trails.
