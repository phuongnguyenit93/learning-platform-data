# Privileged Access Revocation in the Leaver Lifecycle

A platform engineer previously held production admin permissions, read access to secrets in a vault, and eligibility to activate privileged roles through a Privileged Access Management (PAM) system. When this engineer left the company, the organization locked their account in the Identity Provider (IdP). However, an administrative session on a cloud service remained active, an SSH key stayed in the authorized list, and a local admin account still existed in a legacy application.

This scenario shows that **locking login does not equate to revoking all privileged access**. In **Identity and Access Management (IAM)**, handling a **Leaver** requires discovering, blocking use of, and verifying removal of privileges across every relevant system. This workflow becomes even more critical when a permission can alter policies, grant permissions to others, read secrets, or control infrastructure.

This lesson explains how to identify and perform **privileged access revocation** when an identity leaves the organization or no longer has a privileged need, connecting to the **Joiner–Mover–Leaver (JML)** model, **IdP, SSO, SCIM, RBAC/ABAC, PAM/PIM/JIT**, service accounts, auditing, and reducing **residual access**.

## 1. What Is Privileged Access?

**Privileged access** is access capable of making significant changes to systems, identities, configurations, data, or security controls. This concept depends on **action, resource, and scope**, rather than solely whether a role name contains "Administrator."

Examples of privileged access can include:

- Creating, modifying, or disabling identities and accounts.
- Assigning admin roles, modifying sensitive groups, or editing IAM policies.
- Configuring production environments, networks, servers, clusters, and CI/CD pipelines.
- Reading, issuing, or rotating credentials in a secrets manager.
- Modifying trust policies, creating service principals, or issuing keys for workloads.
- Accessing highly sensitive data, performing bulk data exports, or modifying production databases.
- Altering logging policies, evidence retention, or security detection mechanisms.

A permission may be privileged **only within a specific scope**. Administering a sandbox project vs. administering an entire production tenant carries very different impact; revocation policies should classify privileges by actual risk.

### 1.1. Distinguishing Components Requiring Revocation

| Object | Meaning | Example to handle |
| --- | --- | --- |
| **Identity** | Organizational identity of the subject. | Departed employee; status no longer eligible for access. |
| **Account** | Account in IdP, cloud, application, or local system. | `admin.worker` account and regular login account. |
| **Role / entitlement** | Permissions bound directly or indirectly to an account/principal. | `tenant-admin`, `secrets.read` permissions. |
| **Group membership** | Group relationship that can confer multiple permissions. | Membership in `production-operators`. |
| **Session** | Active session using resources, potentially still valid post-auth. | Admin console, SSH, VPN sessions. |
| **Credential** | Proof for login or obtaining tokens. | Passwords, SSH keys, certificates, client secrets, API keys. |
| **Token / grant** | Bearer of access or ability to obtain access. | Access tokens, refresh tokens, STS tokens. |
| **Delegation / eligible role** | Ability to elevate privilege or act on behalf of others. | PAM/JIT activation rights, approval delegation. |

**Revoking privileged access** is not just deleting a role name from a list. A role removed in the IdP may remain effective via direct grants, nested groups, local accounts, or unrefreshed sessions.

### 1.2. Revoking Access, Locking Accounts, and Deleting Data Are Distinct Actions

- **Revoke entitlement:** invalidate a permission or granting path.
- **Disable account:** prevent continued account usage via the target system's mechanism.
- **Invalidate session/token:** stop sessions or tokens from being accepted, within product capabilities.
- **Rotate credential:** replace secrets that may have been known or copied; old versions must be retired per process.
- **Deprovision account:** remove the account or access links from the system where appropriate.
- **Retain/archive records:** preserve records and audit logs per policy without continuing login access.

Do not immediately purge entire identity records at Leaver if data, transaction history, handover workflows, or audit evidence must be preserved. **Record retention** and **maintaining login access** are separate decisions.

## 2. Why Must Privileges Be Prioritized During Leaver?

Regular access might allow viewing a limited dataset. Administrative privileges can allow **granting additional access, expanding scope, or disabling safeguards**. Thus, any window during which privileged access persists after authority ends substantially amplifies risk.

Risks to distinguish:

1. **Standing privilege:** privileges kept permanently even when only needed occasionally.
2. **Privilege creep:** employee changes roles while old privileges remain.
3. **Indirect privilege escalation:** permissions to edit groups, roles, policies, trusts, or secrets that lead to higher privileges.
4. **Orphan privileged account:** admin account no longer tied to a valid owner.
5. **Active privileged session:** already-authenticated session continuing after account lock elsewhere.
6. **Residual credentials:** previously issued keys or tokens still accepted by target systems.
7. **Shared secrets exposure:** departing person knew a secret still used by applications.
8. **Break-glass misuse:** emergency accounts used as routine access paths without auditing.

**The Leaver objective** is bringing all of a subject's access paths to a state that **no longer allows policy-violating actions**, while keeping legitimate systems and services running through controlled handover.

## 3. How Do Leaver, Mover, and Privilege Expiration Differ?

Privileged access can be revoked due to multiple events:

| Event | Is subject still active? | Desired action |
| --- | --- | --- |
| **HR Leaver** | No longer eligible for access per authoritative source. | Block login; revoke all personal access, especially admin privileges; handle credentials and sessions. |
| **Mover out of admin role** | May remain an employee. | Remove old privileges; retain or grant valid permissions for current role. |
| **JIT privilege expiration** | Yes. | Remove active elevation in the session; close related session/rights per design. |
| **Project end** | Possibly yes. | Revoke privileges on project resources; handle owners and related service accounts. |
| **Suspected account compromise** | Unknown or still active. | Immediately block risky paths per incident response; verify and safely restore upon approval. |
| **Contractor expiration** | Collaboration relationship ends. | Revoke permissions at contract cutoff along with related accounts and secrets. |

Someone still employed who no longer holds Administrator duties **does not necessarily need all accounts locked**. Conversely, someone who left usually needs **both regular and privileged access stopped**. Workflows must separate identity state from individual entitlement state.

## 4. Inventorying Privileges Before a Leaver Event Occurs

To revoke thoroughly, an organization must know what privileges exist and where. **Inventory** should be maintained continuously rather than starting to search on a person's departure day.

### 4.1. Sources for Discovering Privileged Access

| Source | What can be discovered? | Common drift example |
| --- | --- | --- |
| **IdP / Directory** | Roles, groups, accounts, login status, linked apps. | Nested group grants admin access while missing from direct role lists. |
| **PAM / PIM** | Eligible roles, elevation requests, privileged accounts, sessions. | Departing user lacks active roles yet retains eligible roles. |
| **Cloud IAM** | Policies, role assignments, principals, resource bindings, access keys. | Direct grant on a project/subscription bypassing the IdP. |
| **SaaS and internal apps** | Local accounts, app roles, API tokens, delegations. | User locked in SSO while internal admin account still uses a local password. |
| **Secrets manager / PKI** | Keys, certificates, secrets, retrieval permissions. | Departing user previously read a shared secret not yet rotated. |
| **SSH / VPN / bastion systems** | Authorized public keys, remote sessions, host accounts. | Personal SSH key remains configured on servers. |
| **CI/CD and service catalogs** | Bots, pipelines, service principals, owners. | Service account still lists a departed employee as owner. |
| **Business applications** | Approval rights, data export rights, unit delegations. | Transaction-signing authority not modeled as an admin role. |

### 4.2. Minimum Data for a Privilege Assignment Record

A governance system may record:

```yaml
privilegeAssignmentId: grant-1042
subjectId: person-071
targetSystem: production-cloud
accountId: admin-account-071
entitlement: deployment-admin
resourceScope: project-payments-prod
grantPath: PAM_ELIGIBILITY
approvedBy: person-019
reason: "Operating payment system"
grantedAt: "2026-10-01T09:00:00+07:00"
reviewAfter: "2026-12-01"
lifecycleState: ACTIVE
```

This is an **illustrative data structure**, not a universal standard schema. Quality-critical fields are: **subject → account/principal → permission → resource → grant path → owner/approver → expiration**.

One account can have multiple grant paths to the same permission. Systems must observe **effective access**, not just one membership they happen to know about.

## 5. Revocation Rules: Desired Permissions vs. Actual Permissions

To reduce residual access, IAM/IGA systems must distinguish two states:

- **Desired state:** permissions the identity is still allowed to use per HRIS, current role, policies, approvals, and exceptions.
- **Actual state:** permissions target systems currently allow via roles, groups, policies, credentials, accounts, and sessions.

This can be expressed as:

```text
D = valid desired permission set
A = actual effective permission set

To grant  = D - A
To revoke = A - D
Compliant = D ∩ A
```

For a **full Leaver**, interactive personal permissions generally drop to empty per policy while audit records may be retained. This is a **conceptual comparison**, because effective permissions depend on multiple conditions and grant paths; removing one role does not remove access if another role keeps the same permission.

### 5.1. RBAC: Finding Every Role Assignment Path

In **Role-Based Access Control (RBAC)**, permissions can come from:

- Roles assigned directly to a principal.
- IdP or directory groups and **nested groups**.
- Application groups synchronized via connectors.
- Roles on specific resources, tenants, projects, namespaces, or databases.
- Eligible roles activatable through privileged access management systems.

Example:

```text
person-071
├── group: platform-operators
│   └── role: deploy-production
├── group: emergency-responders
│   └── role: production-diagnostics
└── direct grant: database-admin
```

Removing `platform-operators` **does not eliminate** `database-admin`. If `emergency-responders` remains valid after a Mover event, policy requires explicit approval and verification; for Leaver, every personal path must be addressed.

### 5.2. ABAC: Status and Attributes That Can Keep Allowing Access

In **Attribute-Based Access Control (ABAC)**, permissions depend on attributes of subject, resource, action, and context.

Conceptual policy example:

```text
Allow production configuration if:
  subject.employmentStatus == ACTIVE
  subject.privilegedDuty == PLATFORM_OPERATOR
  resource.environment == production
  session.assurance >= requiredLevel
  request has valid, unexpired approval
```

Upon Leaver, `employmentStatus` must be updated from the authoritative source and resource server policies must evaluate sufficiently fresh data. Yet if the system relies on **previously issued tokens carrying stale claims**, tokens may still be accepted until expiration or blocked by an appropriate mechanism.

**Updating attributes** and **blocking a session using old claims** are two checks that must be verified separately.

## 6. Sequence of Actions in Privileged Leaver

Workflows must establish **effective timestamps**, **risk tiers**, and **system dependencies**. Scheduled Leavers differ from emergency access-blocking requests.

### 6.1. Preparation Before the Leaver Timestamp

Before the expected departure date, tasks that do not revoke permissions prematurely can be done:

1. Verify identity, linked accounts, and event source.
2. Inventory roles, groups, admin accounts, credentials, sessions, and PAM/PIM rights.
3. Identify unintegrated apps/sources and manual remediation owners.
4. Plan resource handover and service account ownership transfers.
5. Identify shared secrets needing rotation and appropriate cutover timing.
6. Schedule disabling, revocation, and verification for the effective timestamp.
7. Check whether any privileges extend past the departure deadline.

**Preparing revocation** does not mean deleting accounts early or disrupting work while permissions remain valid. Separate planning time from access-blocking time.

### 6.2. At Effective Time: Prioritize High-Risk Access Paths

Once Leaver takes effect, workflows typically prioritize:

- Blocking logins and issuance of **new credentials/tokens** at appropriate trust points.
- Disabling dedicated admin accounts, PAM/PIM eligibility, and JIT elevation capabilities.
- Revoking direct roles, privileged groups, and app/cloud permissions.
- Terminating active administrative sessions where systems allow.
- Revoking API keys, SSH keys, certificates, refresh tokens, and personal credentials.
- Addressing shared secrets at risk of having been known or copied.
- Scheduling verification tasks at target systems and tracking unresolved exceptions.

Never assume one single technical sequence always fits: on sensitive systems, **revoking permissions at the resource** or blocking at a gateway may need to run in parallel with IdP disabling. The goal is blocking risky access paths **as early as policy requires** without missing post-processing steps.

### 6.3. Post-Effective Time: Verification and Handover

A Leaver should be considered complete under defined criteria only when:

- Mandatory in-scope access paths are blocked with **readback evidence**.
- Systems that cannot be verified are recorded as exceptions with owners and remediation deadlines.
- Resources, schedules, code repos, backups, and service identities are handed over to accountable successors.
- Decision logs and revocation tasks are retained per policy.
- Surplus licenses and accounts are cleaned up after evaluating business dependencies and retention rules.

Never turn "command sent" into "successfully revoked" while a production privilege remains unverified.

## 7. PAM, PIM, and Just-in-Time Elevation

### 7.1. What Do PAM/PIM Manage?

**Privileged Access Management (PAM)** comprises controls for managing privileged credentials, sessions, and permissions. **Privileged Identity Management (PIM)** typically describes managing eligible roles, approvals, and elevation durations in supporting platforms.

A person can hold different states:

- **Eligible:** qualifies to activate a role upon valid request.
- **Active:** role currently activated with effective permissions.
- **Standing:** permanently active role.
- **Expired/Revoked:** permission or elevation capability is no longer valid.

Leaver must inspect **both eligible roles and active roles**, because someone whose active role dropped may still be eligible to re-activate it if workflows still allow.

### 7.2. Layers of JIT Privilege Revocation

Suppose an engineer holds `database-admin` via PAM for a 30-minute elevated session. During an emergency termination mid-session:

1. Disable the ability to create **new elevation requests**.
2. Cancel eligible assignments or activation conditions in governance systems.
3. Revoke the active assignment currently applied to the target.
4. Terminate or invalidate PAM/bastion-managed sessions if supported.
5. Block session-issued credentials/tokens per target capabilities.
6. Read back state in **both** PAM **and** the target resource server/database.

Removing only eligible rights will **not necessarily auto-terminate** an already-activated session. Closing one session also **does not remove** standing roles or direct grants outside PAM.

### 7.3. Handing Over and Revoking Infrastructure Admin Privileges

When a departing person had operational responsibility for live services:

- Transfer resource ownership to an authorized team.
- Ensure successors hold valid permissions before or at the approved transition time.
- Revoke the departing person's **personal privileges**.
- Never repurpose a Leaver's personal identity as an automation account.
- Inspect root, shared admin, break-glass accounts, and separately managed secrets.

Permissions for **valid services** may continue after an employee departs, but must have a new owner and appropriate authentication mechanism; services must never depend on a disabled personal account.

## 8. Sessions, Tokens, and Credentials: The Most Easily Missed Layer

### 8.1. IdP/SSO Does Not Auto-Terminate All App Sessions

**Identity Providers (IdP)** and **Single Sign-On (SSO)** centralize authentication, commonly via SAML or OpenID Connect. When the IdP locks a user, **new logins** are usually blocked per integration; however, applications may retain their own session cookies or tokens.

Examples:

- SaaS sessions created before the IdP disabled the account.
- Unexpired access tokens validated locally by APIs using signatures.
- Refresh tokens that may or may not be revocable through issuer mechanisms.
- SSH or VPN sessions that can persist until explicitly disconnected.
- Legacy apps still allowing login with local passwords.

Document **how each application supports revoke/logout/terminate**, how fast changes take effect, and what can be read back.

### 8.2. Access Tokens and Refresh Tokens Differ

An **access token** grants resource access per its lifetime and scope. A **refresh token** allows requesting new access tokens under issuer conditions.

If a system revokes a refresh token while a resource server continues accepting an unexpired access token, privileges can persist for a window of time. For self-contained tokens (e.g., locally verified JWTs), immediate blocking may require additional mechanisms such as session versions, denylists, introspection, or resource/gateway blocking, depending on the product.

Therefore, workflows must specify:

- Which tokens can be directly revoked?
- Do resource servers verify live token status or only signature and expiration?
- Can the account/permissions be disabled at the target resource independently of tokens?
- What is the maximum lifetime of existing tokens or sessions?
- Is there an emergency blocking option and verification method?

**Never place real access tokens, refresh tokens, or private keys into revocation logs**; store reference IDs/fingerprints where needed for investigation.

### 8.3. SSH, VPN, API Keys, and Certificates

| Mechanism | Potential revocation steps | Residual issue |
| --- | --- | --- |
| **SSH authorized keys** | Remove public keys from hosts/bastions or provisioning sources; check effective access. | Open SSH sessions may not drop just because a key was removed. |
| **SSH certificates** | Block new issuance; revoke/deny per deployment mechanism or await expiry. | Target hosts must receive deny state or enforce policy checks. |
| **VPN** | Disable account/auth, terminate sessions, and read back connections. | Active sessions may need explicit terminate commands. |
| **API keys** | Revoke/delete keys at target service; replace keys for valid workloads if needed. | Key copies remain dangerous until old keys are actually rejected. |
| **Client secrets** | Revoke or rotate at issuer/app; update valid workloads. | Secrets may be copied across multiple configuration files. |
| **X.509 certificates** | Block new issuance; revoke per PKI and trust policy. | Targets may not check revocation status immediately or may cache it. |
| **Local admin passwords** | Disable account or rotate credential per policy. | Shared passwords may be known by multiple people; manage lifecycle separately. |

**Rotation** aims to replace a secret; **revocation** stops old credentials from being accepted. In sensitive situations, issuing a new secret while still accepting the old secret **has not completed revocation**.

## 9. IdP, SCIM, and Target Systems Have Different Roles

### 9.1. IdP and Directory

The IdP can manage accounts, groups, linked apps, and login policies. For a Leaver, inspect:

- Status of regular user accounts and separate admin accounts.
- Privileged group memberships, nested groups, and roles capable of elevation.
- Ability to mint new tokens, keys, or authentication methods.
- Applications with login paths independent of the IdP.

Turning off an IdP account is an **important signal and control step**, but insufficient evidence that all privileges have vanished from other systems.

### 9.2. SCIM Supports Provisioning, Not Every Form of Revocation

**System for Cross-domain Identity Management (SCIM)** helps manage objects like Users and Groups across integrated systems. Depending on implementation, IAM may use SCIM to:

- Update user status, such as `active=false` in supporting SCIM models.
- Remove memberships in SCIM-managed groups.
- Sync attribute changes used for access control.

However, SCIM **does not inherently revoke**:

- Previously issued sessions or tokens.
- Separate API keys or SSH keys outside SCIM objects.
- App-internal roles not mapped through the connector.
- Local accounts or direct login paths not managed by SCIM.
- Privilege restoration paths via trust policies, service principals, or cloud configurations.

Reconcile against **actual access state at target applications**, not just SCIM command success responses.

### 9.3. Target Systems Without Automated Provisioning

An application with only a manual admin UI remains in Leaver scope if the departing user holds privileges there. Manual tasks require:

1. Exact account ID and specific privileges to handle.
2. Authorized person permitted to execute revocation.
3. Risk-based deadline.
4. Post-action verification evidence (e.g., current account/role status).
5. Result and independent verifier when required by policy.
6. Escalation mechanism if overdue or impossible to block immediately.

**"Ticket created"** differs from **"privilege blocked."** If a sensitive system cannot be revoked within target timeframes, open a risk exception and enforce approved blocking at another layer.

## 10. Service Accounts, Shared Secrets, and Ownership Issues

An employee may have created or managed a **service account**, bot, workload identity, or CI/CD pipeline. These objects have separate lifecycles and may continue serving production operations after the employee leaves.

### 10.1. Do Not Confuse Personal Access with Workload Access

Example:

- Quan has permission to read secret `payments-sync-key` in the vault.
- The `payments-sync` service uses that secret to integrate with the payment system.
- When Quan becomes a Leaver, **Quan's personal permission** must be revoked.
- The service still needs to run; whether to keep or rotate the service credential must be decided and executed cleanly by the new owner.

Do not **delete the entire service account** just because its creator left. Neither should you skip revoking personal secret access or addressing the possibility that a secret was copied.

### 10.2. Workflow for Leaver-Related Service Accounts

1. Inventory service principals, API keys, certificates, secrets, and workloads the departing user could manage.
2. Confirm whether each service is still active and has a valid purpose.
3. Assign a new **owner team** and accountable individual via the service governance source.
4. Revoke the Leaver's personal access across secrets managers, cloud IAM, and CI/CD.
5. Assess secrets that could have been read, downloaded, or copied; rotate when aligned with risk level.
6. Ensure replacement credentials are deployed safely before disabling old secrets, if policy and circumstances permit.
7. Verify the service still functions properly while old credentials are no longer accepted.
8. Flag accounts lacking valid workloads/owners for revocation via a dedicated workflow.

**Ownership should not rely solely on one employee's email.** Service accounts can assign group, application, and service-catalog owners so staff transitions do not break accountability.

### 10.3. Shared Secrets Must Be Evaluated Separately

If a password or private key was known by multiple people, disabling one personal account **does not remove the ability to reuse that secret**. Determine:

- Who might have accessed the secret?
- How many systems use the secret?
- Can it be revoked or replaced without outage?
- Can it migrate to per-workload or short-lived credentials?
- Are there access logs or anomalous signs requiring investigation?

Long-term remediation usually involves reducing static secret sharing and adopting workload-scoped, short-lived credentials where systems support them.

## 11. Break-Glass Accounts and Emergency Privileges

A **break-glass account** is an emergency mechanism designed to restore operations when normal access paths fail. Because it can carry very high privileges, it requires independent governance, strict protection, and periodic testing.

When someone previously authorized to use break-glass leaves:

- Revoke that person's **access or ability to use it** per workflow.
- Check whether they knew or could have copied any emergency credentials; rotate as needed.
- Reassign approved custodians/owners.
- Verify the system retains a valid recovery path rather than locking everyone out during Leaver processing.
- Monitor emergency access events and investigate any usage after personal eligibility ended.

Do not blindly delete an organization-wide break-glass account just because one ops member left. The goal is **stopping that person's unauthorized access** while keeping properly governed recovery capability intact.

## 12. Approvals and Separation of Duties During Privilege Revocation

**Separation of Duties (SoD)** prevents one person from both creating/retaining unauthorized access and self-certifying that they revoked it.

A Leaver workflow can separate duties as follows:

| Role | Responsibility | Control |
| --- | --- | --- |
| **HR / contractor source** | Confirms event and relationship end time. | Authoritative; data integrity protected. |
| **IAM workflow** | Computes desired access, orchestrates grants/revocations, tracks exceptions. | Cannot arbitrarily bypass policy. |
| **Target system administrator** | Executes removal of roles, accounts, sessions, keys within assigned scope. | Action logs, least privilege. |
| **Resource owner / security** | Confirms risk and sensitive exceptions. | Approval authority independent of Leaver subject. |
| **Reviewer / auditor** | Inspects evidence and post-revocation state. | Reads actual state and history; cannot erase logs. |

Revoking expired access under an approved Leaver workflow may need **immediate automation** to avoid waiting for fresh approvals. Cases **retaining access exceptions past the Leaver cutoff** must be strictly limited and permitted only with valid justification and appropriate authority.

### 12.1. Never Let the Leaver Self-Certify Completion

Do not rely on the departing person's verbal claim that "I deleted all API keys." They may assist with handover, but **revocation evidence** must come from target systems, logs, and authorized verifiers. Secrets that cannot be proven revoked must be rotated or controlled by appropriate alternatives.

## 13. Verifiable Privileged Revocation Workflow

A workflow can be described as:

```mermaid
flowchart TD
    E["Receive valid Leaver event"] --> V["Verify subject, source, effective timestamp"]
    V --> I["Inventory accounts, roles, groups, PAM, keys, sessions"]
    I --> P["Compute desired permissions and risk tier"]
    P --> B["Block new token issuance / login"]
    B --> R["Revoke roles, eligible/active PAM, direct grants"]
    R --> T["Revoke sessions, tokens, SSH, API keys where supported"]
    T --> S["Handle shared secrets and service owners"]
    S --> Q{"Read back all critical systems?"}
    Q -->|"PASS"| A["Log audit, complete, and run post-processing review"]
    Q -->|"FAIL / unclear"| F["Controlled retry, escalation, compensating controls"]
    F --> Q
```

This is a **logical workflow** diagram, not a rigid sequence guarantee for every system. Some actions should run in parallel to block access promptly; reading back results is always mandatory.

### 13.1. Sample Leaver Event

```json
{
  "eventId": "leaver-2026-0142",
  "subjectId": "person-071",
  "eventType": "LEAVER",
  "source": "authoritative-workforce-system",
  "effectiveAt": "2026-12-01T17:00:00+07:00",
  "sourceVersion": 42,
  "priority": "STANDARD",
  "privilegedAccessReviewRequired": true
}
```

This data is illustrative, not a product schema. **Effective time** denotes the business cutoff when access must stop, distinct from when IAM received or executed the event. Workflows must verify event source and publisher authority to avoid forged Leavers locking out someone else's account.

### 13.2. Planning Revocation per Target System

A target plan may look like:

```yaml
subjectId: person-071
effectiveAt: "2026-12-01T17:00:00+07:00"
targets:
  - system: idp
    action: DISABLE_ACCOUNT
    verify: ACCOUNT_DISABLED
  - system: pam
    action: REMOVE_ELIGIBLE_AND_ACTIVE_PRIVILEGES
    verify: NO_PRIVILEGED_ASSIGNMENT
  - system: cloud-production
    action: REMOVE_DIRECT_AND_GROUP_GRANTS
    verify: NO_EFFECTIVE_PRIVILEGED_ACCESS
  - system: vpn
    action: TERMINATE_SESSION
    verify: NO_ACTIVE_SESSION
  - system: legacy-admin
    action: MANUAL_DISABLE
    verify: ADMIN_ACCOUNT_DISABLED
```

This is an **example business specification**, not YAML directly usable in any specific admin tool. In implementation, every action needs a supporting adapter, owner, deadline, retry limit, and readback source.

### 13.3. Idempotency, Event Ordering, and Reprocessing

Events may arrive duplicated or late. Leaver handling must guarantee:

- **Idempotency:** re-running the same request neither creates new permissions nor restores the account.
- **State/version checks:** an older Mover event arriving after Leaver must not reactivate permissions.
- **Controlled retries:** retry only appropriate tasks, avoiding infinite loops; distinguish connectivity errors from policy errors.
- **Partial failure visibility:** one succeeding system must never obscure a failing system.
- **No auto-rollback re-granting:** if cloud revocation succeeded while SaaS failed, never restore cloud roles just to "sync state."
- **Readback:** verify actual outcomes at targets rather than inferring from HTTP status codes.

Pseudocode example:

```text
handleLeaver(event):
  verifyAuthoritativeSource(event)
  current = readCurrentIdentityState(event.subjectId)

  if eventIsStale(event, current):
      recordStaleEvent(event)
      return

  plan = enumeratePrivilegedAccess(event.subjectId)
  blockNewPrivilegedAccess(plan, event.effectiveAt)

  for each target in plan:
      revokeWithIdempotency(target)
      actual = readTargetState(target)
      recordResult(target, actual)

      if actual still permits prohibited access:
          createEscalation(target)

  markCompleteOnlyIfRequiredEvidencePasses()
```

This pseudocode illustrates safety conditions only; production systems must handle job scheduling, per-target atomicity, concurrency, priority policies, and effective timestamps.

## 14. Task States and Failure Handling

Avoid using only two states `SUCCESS/FAILED` for a multi-system workflow. Consider a model such as:

| State | Meaning |
| --- | --- |
| `SCHEDULED` | Waiting for the effective timestamp. |
| `IN_PROGRESS` | Executing revocation tasks. |
| `APPLIED` | Command accepted/executed per target response; insufficient evidence on its own. |
| `VERIFIED` | Readback confirms privilege is no longer effective per criteria. |
| `FAILED_RETRYABLE` | Transient failure that can be safely retried. |
| `MANUAL_ACTION_REQUIRED` | Must be handled by an appropriately authorized person. |
| `RISK_EXCEPTION_OPEN` | Cannot block per target goal yet; has owner and mitigation plan. |
| `CLOSED` | Meets closure conditions per policy and required evidence. |

These states are **design examples**. Organizations may use different definitions, provided they distinguish **command issued** from **access actually blocked**.

### 14.1. Effective Permission Reconciliation

Suppose a `secrets.read` role is granted via two paths:

```text
person-071
├── group: platform-admins → secrets.read
└── direct grant: vault-secret-operations → secrets.read
```

If only `platform-admins` is removed, the permission persists via the direct grant. Readback must inspect **effective access** via target permission data and inspectable grant paths; verifying that one group is empty is insufficient.

### 14.2. When Tokens or Sessions Cannot Be Blocked Immediately

A target API might not support immediate revocation of already-issued self-contained tokens. In that case:

1. Determine exact resource scope and remaining time the token can be used.
2. Apply alternate blocking mechanisms supported at resource/gateway/policy layers if available.
3. Alert and constrain access based on risk during the remaining window.
4. Record owner, remediation deadline, and verification results at each milestone.
5. Improve future architecture with short-lived tokens, session state checks, or proper revocation support.

Never report "all privileges revoked" just because the IdP is locked if there is no evidence that target tokens/sessions are invalid.

## 15. Complete Example: Leaver of a Cloud Administrator

Suppose employee Ha leaves at 17:00 on December 1, 2026. Ha administered production cloud, held a regular daily login account, a separate admin account, PIM eligible roles, and managed a CI/CD pipeline.

### 15.1. Pre-Leaver Inventory

| Access path | Initial state | Risk to handle |
| --- | --- | --- |
| Employee IdP account | Active | Can perform new logins. |
| Separate admin account | Active | Can operate on production. |
| PIM eligible role | Eligible | Can activate privileges even if not currently active. |
| Direct cloud admin grant | Active | Can bypass elevation workflow. |
| Cloud console session | Open | Can keep operating after role changes. |
| Personal SSH key on bastion | Still authorized | Can open remote access sessions. |
| Personal API token | Unknown | May be used with automation or APIs. |
| CI/CD service principal | Active | Needs new owner; avoid breaking valid pipeline. |
| Pipeline secret in vault | Ha had read access | Needs rotation assessment and read-access revocation. |

### 15.2. Execution Plan

**Before 17:00:** verify HRIS data, inventory permissions and target systems, prepare pipeline ownership handover, and schedule revocation for the exact cutoff. If an urgent request arises earlier, use a separate authorized process.

**At 17:00:** block regular and admin logins in the IdP; revoke active/eligible PIM roles; remove direct cloud grants; close terminable sessions; remove SSH keys; disable personal tokens/credentials per each system's capabilities. Orchestrate actions by priority to minimize production privilege exposure time.

**Post-revocation:** read back PIM, cloud IAM, bastion, token/session, and local app state. Transfer the service principal and CI/CD workflow to the designated owner; evaluate rotating secrets Ha could access. Store evidence and handle unverified targets.

### 15.3. Sample Result Matrix

| Target | Required outcome | Readback conclusion |
| --- | --- | --- |
| IdP | Both regular and admin accounts can no longer log in. | `VERIFIED` once exact identity and login paths are locked. |
| PIM | No active or eligible privileges remain for Ha. | `VERIFIED` when no valid assignments remain. |
| Cloud IAM | No direct/group grants remain for Ha's principals. | `VERIFIED` when no effective privileges remain. |
| Bastion | Key removed; session gone; access path blocked. | `VERIFIED` after checking corresponding mechanisms. |
| API tokens | No personal tokens accepted; document exception if unrevocable immediately. | May require `RISK_EXCEPTION_OPEN`. |
| CI/CD service identity | Has valid owner and assessed credentials. | Reported as separate handover; not treated as Ha's personal access. |

Locking only the IdP account while missing PIM eligible roles, direct grants, or SSH keys means **Leaver has not met privileged revocation criteria**.

### 15.4. What If Ha Transfers Roles Instead of Leaving?

If Ha moves to an analytics team while remaining employed, only privileges no longer appropriate should be revoked under **Mover**. The regular account may stay active and receive new role-appropriate permissions. The deciding factor is **valid desired permission state**, not the word "admin" in an old title.

## 16. Auditing and Revocation Evidence

An audit record for privileged access revocation should identify:

1. **Subject:** durable identifier of the person or workload, including linked accounts.
2. **Event source:** HRIS, contract, or authoritative decision; ID and effective timestamp.
3. **Decision:** privileges to revoke, related policies/roles/SoD, and exception approvers if any.
4. **Target:** system, account/principal, privilege, resource, and grant path.
5. **Execution:** actor or connector that ran, timestamp, and outcome.
6. **Verification:** readback state from target, inspection time, and valid evidence.
7. **Exceptions:** accountable owner, risk tier, deadline, and mitigating controls.
8. **Closure:** who confirmed closure and post-Leaver follow-up items.

Illustrative JSON example:

```json
{
  "eventId": "iam-revoke-6102",
  "subjectId": "person-071",
  "sourceLeaverEvent": "leaver-2026-0142",
  "effectiveAt": "2026-12-01T17:00:00+07:00",
  "target": "production-cloud",
  "entitlement": "deployment-admin",
  "action": "REVOKE",
  "requestStatus": "APPLIED",
  "verification": {
    "status": "VERIFIED",
    "checkedAt": "2026-12-01T17:02:00+07:00",
    "effectivePrivilegePresent": false
  }
}
```

This illustrates the concept only, not a product schema. Systems may store evidence as query IDs, change records, or appropriate API outputs. Logs must be **tamper-resistant** and access-restricted since they can contain sensitive details about systems and HR relationships.

### 16.1. Metrics for Tracking Effectiveness

| Metric | Meaning |
| --- | --- |
| **Privileged deprovisioning latency** | From Leaver effective time until target no longer permits privileged access. |
| **Verified revocation coverage** | Percentage of privileged grant paths with passing readback. |
| **Residual privileged grant count** | Number of privileged grants remaining past revocation deadline. |
| **PAM eligible residue** | Cases where departed role holders still retain elevation eligibility. |
| **Privileged active-session residue** | Privileged sessions not yet terminated or verified. |
| **Orphan privileged account count** | Admin accounts lacking a valid identity/owner. |
| **Shared-secret review coverage** | Percentage of Leaver-related sensitive secrets evaluated and handled. |
| **Manual-revocation overdue** | Overdue manual privilege-removal tasks. |
| **Exception resolution time** | Time to close exceptions retaining risky access paths. |

Separate **business effective timestamp**, **system ingestion time**, **command dispatch time**, and **when the target actually denied access**. A single "fast ticket closure" metric does not show whether privileges were blocked on time.

## 17. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Lock IdP account and declare Leaver done. | Local SaaS, tokens, sessions, SSH keys remain usable. | Inventory all targets and verify each path. |
| Remove only active roles in PIM. | Eligible roles can still be reactivated. | Revoke both activation eligibility and active sessions. |
| Remove only primary group membership. | Direct grants or nested groups preserve access. | Analyze effective access and grant provenance. |
| Rotate secret while keeping old version active. | Exposed secret can still be used. | Ensure old credential is revoked/invalidated. |
| Delete every service account Ha created. | Valid workloads break. | Hand over owner and assess credentials separately. |
| Skip reviewing break-glass. | Departed user still knows emergency admin path. | Revoke usability, rotate, and audit. |
| Fully trust HTTP success responses. | Command not yet effective or target updates asynchronously. | Read back and reconcile actual permissions. |
| Confuse revocation with audit deletion. | Investigation and compliance evidence lost. | Separate access rights from record retention. |
| Let Leaver self-confirm all rights removed. | Lacks independent verification. | Collect results directly from targets/authorized verifiers. |
| Roll back and restore permissions when one target fails. | Reopens prohibited access paths. | Handle errors per system; avoid policy-violating rollbacks. |
| Assign no owner for unrevoked exceptions. | Residual access goes unmanaged. | Escalation, risk-based SLAs, and periodic reconciliation. |
| Miss the employee's separate admin account. | Privileged account stays active despite regular lock. | Link identity to all accounts and revoke by identity. |

## 18. Scenario Exercises

### Scenario A — Unexpired Admin Token

A departed employee's IdP is locked. A production API continues accepting a previously issued access token for 30 minutes because it validates only signature and expiration.

**Question:** Why is IdP account status insufficient? What options exist to bound risk?

**Hint:** check token revocation capability at issuer/resource, API/gateway permission-status validation, principal or policy blocking where supported, TTL tracking, and monitoring until no access path remains.

### Scenario B — PIM Eligible Role

An Administrator leaves the operations team and holds no active PIM roles. The system still allows them to activate `production-admin` at any time.

**Question:** Has privileged revocation completed?

**Hint:** no; **eligible assignments** must be deleted or disabled and all related direct grants/sessions verified.

### Scenario C — Shared Secret and Pipeline

An engineer knew a production deployment pipeline's client secret. The engineer departs, and the new team wants to delete the service principal immediately.

**Question:** How can you reduce old-secret risk while keeping the valid pipeline running?

**Hint:** assign a new owner, inspect the workload, issue replacement credentials via secure channels, update and test the pipeline, revoke the old secret, remove personal access, and record results.

### Scenario D — Access Granted from Multiple Sources

An employee is removed from `platform-admins` yet retains a direct `database-admin` grant in a legacy database.

**Question:** Why did group removal report success while Leaver remains incomplete?

**Hint:** IAM had not reconciled effective access across all grant sources. Revoke the direct grant and verify the target actually denies admin actions.

### Scenario E — Emergency Account

Someone authorized to access break-glass credentials departs. Out of caution, an IT staffer proposes deleting the system's sole recovery account outright.

**Question:** What is the operational risk, and how should it be resolved?

**Hint:** revoke the departing user's access and ability to know the credential, rotate the credential per procedure, designate new custodians, review monitoring, and preserve valid recovery capability.

## 19. Execution and Verification Checklist for Privileged Revocation

Before closing a Leaver with privileged access, verify:

1. Is there a **Leaver event from an authoritative source** with a clear effective timestamp?
2. Is **organizational identity → all accounts/principals** mapped accurately?
3. Are direct roles, groups, nested groups, inherited roles, and indirect privileges listed?
4. Are **separate administrative accounts** beyond the regular account handled?
5. Are both **PAM/PIM eligible and active assignments** removed?
6. Is the ability to **log in, obtain credentials, or mint new tokens** blocked?
7. Are active console, VPN, SSH, bastion, SaaS sessions, and tokens checked?
8. Are related API keys, SSH keys, certificates, client secrets, or personal credentials revoked?
9. Have **shared secrets** the departing person may have known been evaluated for rotation?
10. Are local accounts and apps without SCIM support reviewed?
11. Is **effective access** computed across cloud IAM, databases, SaaS, and sensitive targets?
12. Are paths to **self-re-grant permissions** via policies, groups, or trust relationships controlled?
13. Is ownership of **service accounts, bots, pipelines, and workloads** handed over without keeping Leaver personal access?
14. Are **break-glass** eligibilities handled while preserving recovery capability?
15. Is each target read back, distinguishing **APPLIED from VERIFIED**?
16. Do unrevoked targets have an **owner, SLA, alert, and risk-reduction plan**?
17. Are stale late-arriving events and retries prevented from **reactivating permissions**?
18. Does the audit record include actor, source, decision, actions, readback, and exceptions?
19. Are logs protected against secret leakage and unauthorized modification/deletion?
20. Is completion marked only when **policy-defined Leaver closure criteria** are met?

## Conclusion

**Privileged access revocation in the Leaver lifecycle** ensures a person or identity no longer eligible **cannot continue exercising privileges** through any managed access path. Locking the IdP account is one step, but you must also check **direct and inherited permissions, PAM/PIM roles, sessions, tokens, SSH keys, API keys, local apps, and shared secrets**.

A trustworthy IAM workflow combines **authoritative event sources**, **desired permissions under RBAC/ABAC**, provisioning via **SCIM/connectors**, **PAM/JIT** controls, and **effective-state readback** at target systems. At the same time, it properly transfers ownership of **service accounts/workloads**, protects emergency recovery capabilities, and preserves audit evidence. Only when residual privileged paths are discovered, revoked, or governed as exceptions until verified complete can an organization minimize post-Joiner–Mover–Leaver privilege risk.
