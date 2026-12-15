# Privileged Accounts in IAM Identity Lifecycle Management

> **Chapter: Privileged access.** A **privileged account** is an account or identifier granted the capability to perform high-impact operations on systems, data, or other identities—such as creating accounts, granting permissions, modifying security configurations, viewing sensitive data, administering servers, changing cloud infrastructure, or recovering services. Managing privileged accounts is not just about setting strong passwords: an organization must know **which person or workload holds the privilege**, **why it was granted**, **when it takes effect**, **who approved it**, **how it is authenticated**, **how sessions are monitored**, and **how it is revoked across Joiner–Mover–Leaver**. This lesson focuses on reducing standing privileges and residual access using IAM, IdP/SSO, SCIM, RBAC/ABAC, and Privileged Access Management (PAM).

## Learning Objectives

After this lesson, you will be able to:

1. Explain **privileged account** and distinguish it from **privileged access**, **privileged role**, **privileged credential**, **privileged session**, and standard accounts.
2. Identify types of privileged accounts: **named admin, root/built-in, local admin, domain admin, cloud administrator, SaaS super-admin, service/workload, automation, vendor, and break-glass**.
3. Design an inventory linking **human identity ↔ privileged account ↔ role/entitlement ↔ resource**, with owner, purpose, and effective dates.
4. Apply **least privilege**, separation of standard/privileged accounts, **JIT/JEA**, PAM/PIM, phishing-resistant MFA, credential vaults, session management, and risk-based approvals.
5. Structure steps to grant, modify, revoke, and verify privileged access across **Joiner–Mover–Leaver**, even when target accounts, groups, sessions, or tokens synchronize slowly.
6. Distinguish the scopes of responsibility of **IdP, SSO, SCIM, RBAC/ABAC, PAM**, and workload identity governance.
7. Build test matrices, incident response procedures, audit evidence, and metrics for measuring residual privileged access.

## 1. What Is a Privileged Account?

A standard account might read assigned tickets or edit personal profile data. A privileged account can **change other users' permissions, administer resources, alter security protections, or affect multiple systems**.

Examples:

- Employee **Lan** uses a personal account to read documentation; when maintenance is needed, Lan uses a separate approved administrative path to change production configuration.
- **Cloud administrator** holds permissions to assign roles, alter network policies, or manage keys.
- **Directory administrator** can reset accounts, modify privileged groups, and change authentication policies.
- **Database administrator** can read or alter data beyond application user scope.
- **Service identity** of a deployment tool has permissions to swap images, create workloads, or change system configuration.
- **Break-glass account** is reserved for emergencies when normal authentication or privilege elevation flows fail.

All carry high risk, yet **they are not necessarily the same type of account**. A privileged account may be pre-created, bound directly to a person, used by a workload, or elevated **only for a short window**.

### Terms That Should Not Be Conflated

| Term | Meaning | Example |
| --- | --- | --- |
| **Privileged account** | Account/identity capable of or assigned sensitive privilege. | admin-lan, root, cloud-deployer. |
| **Privileged role** | Set of administrative permissions defined in a system. | OrganizationAdmin, DatabaseOperator. |
| **Privileged entitlement** | Specific permission, membership, right, or grant. | Allowed to rotate keys in a production project. |
| **Privileged access** | Capability to execute privileged operations in a context. | Allowed to change firewall rules for 30 minutes. |
| **Privileged credential** | Authentication proof or secret for an account/permission. | Private key, certificate, password, token. |
| **Privileged session** | Interactive or execution session capable of exercising privilege. | SSH session via PAM session broker. |
| **Privileged identity** | Human or workload principal identified and governed as an entity. | Lan's identity or a CI runner's identity. |

**Having an account does not mean currently holding privilege.** A cloud identity may carry no permanent admin rights yet be able to **activate** rights during a JIT window. Conversely, a group or service principal may yield admin-level effects even without “admin” in its account name.

### Privilege Is a Property of Actual Capability

Do not look only for accounts named root or administrator. Examine accounts that can:

1. Grant permissions or reset other users' passwords/MFA.
2. Modify security policies, logging, or monitoring.
3. Read large volumes of sensitive data or perform bulk exports.
4. Alter operating systems, hypervisors, Kubernetes, databases, CI/CD, or networks.
5. Create/revoke credentials, secrets, tokens, and trust relationships.
6. Disable controls or restore systems from backups.
7. Grant themselves higher privileges through **role delegation, service impersonation, or privilege escalation paths**.

An account with permission only to edit a group can **indirectly become admin** if that group grants production permissions. That is why **effective privileges** must be evaluated, not merely displayed role lists.

## 2. Classification of Privileged Accounts

| Account Type | Characteristics | Typical Risks | Governance Direction |
| --- | --- | --- | --- |
| **Named human admin** | Bound to an identified person; may be a dedicated admin account. | Phishing, overbroad grants, unrevoked at Mover. | Clear owner, strong MFA, JIT, per-person audit. |
| **Built-in/root account** | Pre-built account in an OS or platform. | Shared passwords, poor attribution, very broad rights. | Restrict direct use, vaulting, rotation, and session attribution. |
| **Local administrator** | Admin scoped to a specific machine/host. | Lateral movement via shared passwords, uninventoried accounts. | Per-endpoint credentials, config management, local group revocation. |
| **Directory/domain administrator** | Administers directory, identities, and policies. | Can impact many accounts/systems. | Tiered administration, protected access paths, PAM/PIM. |
| **Cloud/tenant administrator** | Administers subscriptions, organizations, resources, and IAM policies. | Self-granting, creating roles/certificates, persistent takeover. | Narrow scope, eligible/JIT, trust checks, and cloud audit. |
| **SaaS super-admin** | Highest administrative privilege inside a SaaS app. | Local accounts outside IdP/SCIM, SSO bypass. | Inventory, SSO if supported, local credential and session revocation. |
| **Database/platform admin** | Administers databases, clusters, or control planes. | Bulk data read/modification, audit tampering. | Separate admin from business data access, command/session controls. |
| **Service/workload identity** | Runs non-interactively: daemons, pipelines, integrations. | Long-lived secrets, shared credentials, orphaned owners. | Federation/short-lived credentials, service owner, rotation. |
| **Automation/deployment bot** | Can deploy, run IaC, or alter configurations. | Supply-chain compromise alters production. | Per-pipeline least privilege, environment binding, approval. |
| **Vendor/third-party admin** | Partner support or time-bound operations. | Access exceeding contract, shared accounts. | Named identity/sponsor, time-bound, session recording where appropriate. |
| **Break-glass/emergency** | Contingency when normal admin paths fail. | Rarely used yet extremely powerful, forgotten. | Emergency procedures, independent storage, testing, and strict post-review. |

A cloud platform may also use **assumed roles**, **temporary credentials**, or **federated sessions** instead of creating a long-lived admin user. **Identities, trusts, roles, sessions, and effective privileges** must still be governed even without a traditional fixed account.

### Interactive vs. Non-Interactive

- **Interactive privileged account:** used by humans to open consoles, RDP, SSH, database clients, or admin applications.
- **Non-interactive privileged identity:** workloads, service principals, CI runners, or agents calling APIs and executing commands programmatically.

Interactive human MFA requirements cannot be copied verbatim onto workloads. Machine identities need **workload identity federation, short-lived keys/certificates or credentials**, bound to environment, audience, scope, and owner, with a dedicated revocation workflow.

## 3. Why Do Privileged Accounts Require Tight Management?

Privileges expand the **blast radius**: compromising one privileged account can affect far more accounts, data, or control planes than a standard account.

### Common Risk Chains

| Risk | Scenario | Impact |
| --- | --- | --- |
| **Credential theft/phishing** | Attacker obtains admin password/session. | Access consoles, alter configs, or grant further rights. |
| **Standing privileges** | User holds admin 24/7 despite operating only hours per month. | Enlarges abuse window and compromise impact. |
| **Shared accounts** | Multiple people share one root password. | Poor attribution; staff changes leave unknown credential holders. |
| **Privilege escalation** | Account can alter IAM policies or assume sensitive roles. | Effective permissions exceed direct permission list. |
| **Lateral movement** | Local admin credential reused across machines. | One compromised host spreads to others. |
| **Dormant/orphan admins** | Employee leaves while SaaS keeps separate admin. | Long-term residual access without an owner. |
| **Uncontrolled automation** | CI/CD bot holds full-privilege production token. | Compromised build code or repo alters infrastructure. |
| **Session/token residue** | PAM grant removed while old session or token remains usable. | Continued operations outside approved time. |
| **Monitoring bypass** | Admin can disable logs and delete evidence. | Hard to detect and investigate incidents. |

**The goal is not to eliminate every high-privilege account.** Many systems need admin accounts for operations and recovery. The goal is **least privilege, existing only when needed, clear ownership, monitoring, and verified revocation**.

## 4. Inventory: Knowing Exactly Which Privileged Accounts Exist

Residual access cannot be reduced if you only manage IdP accounts while overlooking:

- Local root/admin on Linux, Windows, and network devices.
- Built-in emergency accounts in cloud/IdP/SaaS.
- SaaS local administrators without SSO enabled.
- Service principals, IAM roles, certificates, and access keys.
- Kubernetes service accounts, cluster role bindings, secrets.
- Database superusers, automation users, and backup accounts.
- PATs, API tokens, or SSH keys holding special permissions not listed as an “admin account.”

### Minimum Inventory

| Attribute | Meaning |
| --- | --- |
| **accountRef / resource ID** | Unique identifier in the target system's namespace. |
| **system / tenant / environment** | Where the account belongs, production vs. non-production. |
| **principal type** | Human, machine, built-in, shared, vendor, break-glass. |
| **identityId / serviceId** | Link to the real principal in IAM or service registry. |
| **owner / sponsor / approver** | Who is accountable and who can approve. |
| **purpose / business justification** | Why the account exists and what permissions it uses. |
| **roles / effective entitlements** | Direct, inherited, delegated, and trusted permissions. |
| **status** | Active, disabled, eligible, suspended, pending delete... |
| **startAt / endAt / lastUsedAt** | Validity window and signs of disuse. |
| **credential reference** | Reference to secret/key/certificate, never storing plaintext. |
| **MFA / session policy** | Authentication assurance, session broker, session limits. |
| **review / evidence timestamps** | Latest owner and permission verification timestamps. |

Example **internal** inventory record (not a SCIM standard):

~~~json
{
  "accountRef": "cloud:tenant-b:admin-lan",
  "principalType": "HUMAN_PRIVILEGED",
  "identityId": "IAM:ID-2041",
  "owner": "PlatformOperations",
  "system": "CloudControlPlane",
  "tenant": "tenant-b",
  "environment": "production",
  "accessModel": "JIT_ELIGIBLE",
  "eligibleRole": "PlatformOperator",
  "approvedScope": "project-payments",
  "credentialRef": "managed-by-identity-platform",
  "lifecycleStatus": "ACTIVE",
  "reviewedAt": "2026-12-01T08:30:00+07:00"
}
~~~

Never put **passwords, private keys, recovery codes, or access tokens** in inventories or tickets. CredentialRef is only a reference to controlled storage.

### Identity ↔ Account Are Different

~~~text
HR person        : HRIS:EMP-2041
IAM identity     : IAM:ID-2041
Normal IdP user  : issuer-a / sub-77
Privileged user  : cloud:tenant-b:admin-lan
Database login   : db-prod:ops-lan
PAM identity     : pam:subject-2041
~~~

These IDs belong to **different namespaces**; do not match solely by email or username. Account correlation with trustworthy evidence is needed to **accurately revoke all accounts** controlled by a person or workload.

## 5. Lifecycle of Privileged Accounts and Privileges

An account may exist for years, yet admin privileges should **be granted and activated within appropriate scopes and durations**. Therefore, distinguish:

1. **Account lifecycle:** create, verify owner, allow login, lock, delete.
2. **Entitlement lifecycle:** request, approve, assign, modify, expire, revoke.
3. **Credential lifecycle:** issue, store, rotate, revoke, expire.
4. **Session lifecycle:** authenticate, step-up, open session, monitor, terminate, and invalidate.
5. **Identity lifecycle:** Joiner, Mover, Leaver, or corresponding workload lifecycle.

### Conceptual State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Identity + need + approval met
    REQUESTED --> REJECTED: Policy not met
    APPROVED --> PROVISIONED: Create or link account
    PROVISIONED --> ELIGIBLE: Valid account, admin not active yet
    ELIGIBLE --> ACTIVE_JIT: Activation request + MFA + JIT
    ACTIVE_JIT --> ELIGIBLE: Grant expired / session ended
    ELIGIBLE --> SUSPENDED: Suspension / risk
    ACTIVE_JIT --> SUSPENDED: Emergency revocation
    ELIGIBLE --> REVOKED: Leaver / full revocation
    SUSPENDED --> REVOKED: Relationship ended / decision
    REVOKED --> VERIFIED: Readback account + rights + session
    VERIFIED --> [*]
    REJECTED --> [*]
~~~

This is an **educational model**, not mandatory states of a specific PAM/PIM tool. One system may have an ACTIVE account without permanent admin roles; another lacks an ELIGIBLE state. What matters is distinguishing **eligibility to receive privilege** from **currently usable privilege**.

### Standing Privilege vs. JIT

| Model | How It Works | Pros | Risks/Trade-offs |
| --- | --- | --- | --- |
| **Standing privilege** | Account holds admin rights continuously. | Simple, fewer steps to act. | Large abuse window, prone to unreviewed long-lived rights. |
| **Eligible/JIT activation** | User is eligible but only activates rights when needed for a duration. | Reduces time rights are usable. | Needs approval workflow, MFA, session governance, and availability. |
| **Ephemeral credential/session** | Issues short-lived credentials for a session or task. | Reduces long-lived secrets; easier per-session audit. | Must protect issuance channel, actual rights, and issued tokens. |
| **Just Enough Administration (JEA)** | Permits only the small set of needed operations. | Shrinks blast radius even while operating. | Requires careful modeling of commands/APIs/resources. |
| **PAM broker/session manager** | Mediates access and controls privileged sessions. | Supports vault, approval, recording, attribution. | Depends on features and whether all paths actually route through broker. |

**JIT is not automatically least privilege.** If a user activates GlobalAdmin for 15 minutes to run one small command, time is reduced yet **scope remains huge**. Combine JIT with JEA, resource scoping, and condition checks.

## 6. Separating Everyday Accounts and Administrative Accounts

One control pattern is **never using the same standing session/rights** for email, web browsing, and production administration.

Example:

~~~text
identity: ID-LAN-2041
  normal account: lan@company.example
      - email, wiki, tickets
      - no production admin roles

  privileged access path:
      - admin account or role linked to ID-LAN-2041
      - requires MFA/step-up and approval when needed
      - only assigned production scope
      - 30-minute JIT, audited
~~~

This is an architectural pattern, not a mandate that every platform creates two usernames. Some systems use **one verified subject with two separate authentication contexts/sessions** or **time-bound role assumption**. The goal is separating **privilege usage contexts**, reducing credential exposure, and ensuring personal accountability.

### Operational Principles

- Never use routine admin accounts for email, chat, or general web browsing.
- Never share named admin credentials among multiple people.
- Separate production and non-production; do not equate credentials and privileges across them.
- Accounts able to administer the IdP, lock accounts, or alter trust must be protected more strongly than standard accounts.
- Ensure admins cannot self-approve their own privilege requests where SoD requires role separation.
- Maintain sufficient valid recovery paths if IdP/PAM fails, without turning recovery paths into uncontrolled accounts.

## 7. Granting a Privileged Account: From Request to Verification

Provisioning an admin account/right should have justification and evidence.

~~~mermaid
flowchart TD
    A["Business need / Joiner / Mover"] --> B["Resolve identity + proofing<br/>or service/workload owner"]
    B --> C["Select role, action, resource,<br/>tenant, environment, start/end"]
    C --> D["Risk + SoD + approval checks"]
    D --> E{"Eligible?"}
    E -->|No| N["REJECTED / REVIEW<br/>do not grant"]
    E -->|Yes| F["Provision account / eligible role<br/>via proper connector"]
    F --> G["MFA / credential / device controls"]
    G --> H["JIT activation when needed<br/>session policy"]
    H --> I["Readback local account,<br/>role, trust, and effective rights"]
    I --> J{"Matches approved scope/time?"}
    J -->|Yes| K["VERIFIED + audit"]
    J -->|No| L["PARTIAL_FAILURE<br/>reconcile, owner, compensation"]
~~~

### What Information Does a Privilege Request Need?

| Field | Example | Why Needed |
| --- | --- | --- |
| Requester / identity | IAM:ID-2041 | Attributes action to a person or workload. |
| Resource owner | Platform Lead | Accountable for granted scope. |
| Privileged role/permissions | KubernetesNamespaceOperator | Avoids granting GlobalAdmin if only a namespace is needed. |
| Resource scope | prod-cluster / payments namespace | Bounds impact. |
| Business justification | Resolve batch payment incident | Provides business basis and audit trail. |
| StartAt / EndAt | 09:00–09:30 with explicit timezone | Rights expire automatically. |
| Approval/SoD result | ticket/approval reference | Prevents self-approval or excessive privilege. |
| Authentication requirements | phishing-resistant MFA, reauth | Prevents session hijacking and phishing. |
| Monitoring/session requirements | audit, command log/recording | Detects sensitive operations. |

Successful **provisioning** is only a technical outcome. You must read back permissions, verify the account matches the right identity/tenant and scope, and confirm **no escalation paths exist** outside the approved bounds.

## 8. Least Privilege, RBAC, ABAC, and Privilege Policies

### RBAC: Granting the Right Role

Administrative roles should be designed **by task**, rather than bundling all work into a SuperAdmin role:

| Task | Illustrative Permissions | Should Not Implicitly Include |
| --- | --- | --- |
| Read production config | config.read in project | Modifying IAM policies or deleting workloads. |
| Rotate app secret | secret.rotate on assigned secret | Reading all tenant secrets. |
| Deploy a service | deploy.update in namespace | Assigning cluster-wide admin roles. |
| Support user reset | user.resetCredential within scope | Unlocking self and granting admin to self. |
| View security audit | audit.read | Deleting or disabling audit logs. |

Also check **indirect permissions**: a role with only “edit role bindings” can equal admin privilege if it assigns higher rights to the subject itself.

### ABAC/PBAC: Context-Based Restrictions

An illustrative policy:

~~~text
PERMIT production.service.restart WHEN
    subject.lifecycleState == ACTIVE
    AND subject.hasApprovedRole("ServiceOperator")
    AND subject.tenantId == service.tenantId
    AND service.projectId in subject.approvedProjectIds
    AND privilegedGrant.isActiveAt(now)
    AND privilegedGrant.approvedAction includes "service.restart"
    AND session.authenticationProfile meets resource.privilegedProfile
    AND session.isWithinPAMPolicy
ELSE: NO_PERMIT
~~~

These conditions combine **RBAC + ABAC + PBAC**, with duration and assurance. This is not a standard policy syntax of any specific platform.

### Explicit Denies and Hard Guards

~~~text
DENY privileged.* WHEN identity.lifecycleState == TERMINATED
DENY privileged.* WHEN identity.lifecycleState == SUSPENDED
DENY production.* WHEN resource.tenantId differs from subject.tenantId
DENY access.assignRole WHEN requester self-approves violating SoD
DENY privileged.* WHEN JIT grant is expired
~~~

A **role-based Permit** must never override hard Deny conditions. Define combining semantics, enforcing PEPs, and handling of untrusted data per policy.

## 9. Strong Authentication and Admin Session Protection

Privileged accounts are high-value targets for phishing, cookie theft, session hijacking, and credential theft.

### MFA for Privileged Accounts

- Use **MFA methods matching risk and policy**, preferring **phishing-resistant** mechanisms for critical privileges when supported.
- **Passkey/WebAuthn/FIDO2** properly enforcing relying party/origin checks provides stronger phishing resistance than typical OTP entry/push approval.
- **Push number matching** reduces accidental approvals but does not inherently prevent real-time phishing.
- **TOTP and SMS OTP** can be phished/relayed; do not equate their assurance with passkeys.
- Require **reauthentication/step-up** when switching from standard to admin sessions.
- Protect **enrollment, MFA reset, and recovery**; weak helpdesk resets become entry points into admin accounts.

### Privileged Sessions

A privileged session should be managed distinctly:

| Control | Questions to Clarify |
| --- | --- |
| **Session establishment** | Who opens the session, from which device, via which broker/trust? |
| **Session scope** | Which hosts/resources and commands are permitted? |
| **Idle timeout / absolute timeout** | How long inactive or maximum total duration before termination? |
| **Step-up** | Which actions force strong authentication or extra approval? |
| **Recording/logging** | What actions are logged, who can view them, retention time? |
| **Concurrent session limit** | Is there a limit on simultaneous admin sessions? |
| **Revocation** | After Mover/Leaver, can existing SSH/RDP/console sessions be closed? |
| **Credential exposure** | Does the user see the secret directly or via injection/broker? |

**JIT grant expiration does not guarantee previously opened SSH sessions or cloud tokens immediately terminate.** Verify session/credential/token revocation capabilities per platform and acceptable time boundaries.

### Admin Devices and Execution Environment

For sensitive privileges, organizations may use a **Privileged Access Workstation (PAW)**, dedicated admin hosts, restricted admin networks, or session brokers. This separates admin work from higher-risk web browsing/email environments.

Do not treat a single device posture check as an absolute guarantee; posture signals can be stale or spoofed if sources are untrusted. Combine identity, device, session, action, and resource.

## 10. Managing Privileged Account Credentials and Secrets

**Credentials** are often among the most direct attack paths. Common types:

- Passwords for local/root/built-in accounts.
- SSH keys, certificates, or signing keys used for admin access.
- Cloud API keys, service principal secrets, deployment tool tokens.
- Recovery codes and emergency credentials.
- PAM vault credentials checked out/injected per session.
- Short-lived certificates/tokens issued by workload federation.

### Management Rules

1. **Do not store secrets in code, tickets, public wikis, or logs.**
2. Use a proper secret store/vault or identity federation mechanism with strict access control and audit.
3. Prefer short-lived credentials bound to the right audience, role, host, environment, and service when architecture supports.
4. Static credentials must have rotation/revocation processes, especially after incidents, admin changes, or exposure.
5. Avoid sharing the same local administrator password across hosts where individual management is feasible to limit lateral movement.
6. Identify which credentials belong to humans, workloads, built-in accounts, and vendors.
7. Test actual secret checkout, rotation, and revocation, not just checking that the secret manager updated a field.

### A Vault Does Not Solve Everything by Itself

If an account has a vault-managed password yet retains an **uninventoried SSH key**, an **old API token**, or an **existing session**, an unauthorized person can still access via another path. The vault must sit inside a **credential and access-path inventory**, combined with PEP/PAM policies and target verification.

### Avoiding System Disruption During Rotation

For service accounts, rotation must evaluate dependencies: pipelines, daemons, agents, secret sync, certificate chains, and credential refresh mechanics. Manage changes by version, verify apps use the new credential, and revoke old credentials timely. Do not delete all production secrets solely because a human owner left without a service transition plan.

## 11. PAM/PIM, JIT, and Privileged Access Paths

**Privileged Access Management (PAM)** is the set of practices/tools to manage, grant, and control privileged access, typically including **credential vaults, session brokering, approvals, recording, rotation, and revocation**. **Privileged Identity Management (PIM)** typically emphasizes managing time-bound **eligibility/activation** of privileged roles. Feature names and boundaries vary by vendor; the two concepts may overlap.

### Typical JIT Flow

~~~mermaid
sequenceDiagram
    actor U as Identified Admin
    participant IdP as IdP / MFA
    participant PAM as PAM / PIM
    participant IGA as IAM / IGA Policy
    participant Target as Production Target
    participant Audit as Audit
    U->>PAM: Request role/service/action + duration
    PAM->>IGA: Check identity, lifecycle, owner, SoD, approval
    IGA-->>PAM: Allowed / denied per policy
    PAM->>IdP: Require reauthentication/step-up when needed
    IdP-->>PAM: Trusted authentication context
    PAM->>Target: Grant scoped role/credential/session
    PAM->>Audit: Log activation, scope, duration
    U->>Target: Perform operations within permitted scope
    PAM->>Target: Expire or revoke role/session
    Target-->>PAM: Readback state
    PAM->>Audit: Verification and residual access results
~~~

An illustrative flow does not mean every PAM tool automatically kills all sessions, rotates every credential, or receives full HR data. Before relying on a feature, **test it against the target system**.

### Just in Time vs. Just Enough Administration

- **JIT:** *when* the privilege is activated and how long it lasts.
- **JEA:** *what actions are allowed* while the privilege is active.
- **PAM session controls:** *which access path, how it is monitored, and how it is revoked*.

Combining all three for an example: Lan is only permitted to restart the Payments service for 30 minutes, within the assigned namespace, through a strong-MFA audited session; Lan cannot alter cluster-wide IAM policies.

## 12. Privileged Accounts in Joiner

**Joiner** is when privileged accounts and permissions risk being granted too early or too broadly, especially when automatically cloning a predecessor's rights.

### Joiner Workflow

1. Receive record from **HR/authoritative contract source**, with identity key and start date.
2. Perform identity proofing, duplicate checking, and account linking per policy.
3. Determine whether the title/duties truly require privilege; default to **not granting admin** to every technical hire.
4. Resource owner/IGA approves role scope, tenant, environment, duration, and checks SoD.
5. Create or link the admin path; prefer eligible/JIT over standing admin when appropriate.
6. Enroll MFA and administrative devices per risk tier; avoid weak recovery.
7. Prevent pre-provisioned accounts from using business/production rights **before the effective timestamp**.
8. Read back target rights, verifying proper login **and absence of out-of-scope permissions**.

### Pre-Provisioning vs. Activation

~~~text
HR startAt            = 2026-12-01 09:00 +07:00
IAM identity created  = 2026-11-29
Privileged account    = pre-provisioned, disabled/eligible-only
Admin activation      = after startAt + approval + MFA/step-up

Invalid:
    account created => production admin usable from Nov 29
~~~

An account may be prepared in advance to reduce onboarding delay, but controls must **block effective access at the IdP, role/JIT, and target applications**, not merely display a status in IAM.

### Common Joiner Mistakes

- Copying all admin groups from a manager/predecessor.
- Using shared admin accounts because “personal accounts aren't ready yet.”
- Enrolling MFA using an unverified email/phone.
- Granting production rights while the employee is still `PENDING_ACTIVATION`.
- Assigning `GlobalAdmin` to onboard a small application.
- Failing to verify the account linked to the right identity, tenant, and resource.

## 13. Privileged Accounts in Mover

**Mover** can involve changing teams, titles, tenants, projects, operational duties, or service account ownership. The major risk is **privilege accumulation (privilege creep)**.

### Role Transfer Example

Lan was SupportAdmin and transfers to FinanceOps:

| Permission | Before Mover | Desired After Mover | Action |
| --- | --- | --- | --- |
| SupportConsoleAdmin | Yes | No | Revoke. |
| ProductionSSH-OldProject | Yes via JIT | No | Remove eligibility, close/review sessions. |
| FinanceReportReader | No | Yes if approved | Grant scoped role. |
| PayrollAdmin | No | No unless approved | Do not auto-add. |
| Known shared root password | May have accessed | No longer | Rotate/revoke or protect access path per risk assessment. |
| Local vendor admin on SaaS | May exist | No | Reconcile local auth path and revoke. |

**Do not use union “oldRoles ∪ newRoles”** as the default post-Mover state. Compute **current desired access**, retain only justified exceptions, and remove obsolete permissions.

### Critical Questions

- Were any admin roles assigned directly outside IGA/SCIM?
- Was the old group removed in IdP while sessions, JWTs, or cookies still carry old rights?
- Does the transferee still know shared credentials or hold prior SSH keys/secrets?
- Are old JIT eligibilities, delegation/assume-role trusts, API tokens, and certificates still usable?
- Does the new role require stronger MFA, PAM, SoD, or different approvals?
- Have permission changes been **read back at the Resource Server/target**?

### Do Not Mechanically Re-Enroll Everything

Mover does not necessarily require deleting the identity or all authenticators if the same principal and device remain valid. However, **re-evaluate authentication assurance** when moving to a more sensitive scope, and enforce step-up/new credentials if policy demands.

## 14. Privileged Accounts in Leaver

**Leaver** requires treating privilege as **a set of access paths**, not just one IdP account.

### Checklist of Access Paths to Revoke

1. **IdP sign-in** and central authentication sessions.
2. **Named privileged accounts** in directory, cloud, SaaS, databases, and hosts.
3. **Role/Group/JIT eligibility** and directly granted entitlements.
4. **Open PAM checkouts/activations**, broker sessions, or issued credentials.
5. **App-local admin sessions**, console sessions, SSH/RDP sessions.
6. **Access/refresh tokens**, PATs, API keys, SSH keys, certificates, and separately managed trusts.
7. **Shared/built-in credentials** the departing person previously knew or could retrieve.
8. **Vendor/sponsor associations** and indirect admin permissions.
9. **Service account ownership** and secrets tied to the departing individual.

### Leaver Flow

~~~mermaid
flowchart TD
    A["Leaver from HR source<br/>effectiveAt + sourceVersion"] --> B["Resolve identity<br/>and all privileged paths"]
    B --> C["Block sign-in and new grants<br/>in IdP/PAM/IGA"]
    C --> D["Disable named admins<br/>revoke eligible/active roles"]
    D --> E["Close/revoke sessions,<br/>tokens, credentials where supported"]
    E --> F["Revoke Group/local roles<br/>SCIM/API, SSH keys, PATs"]
    F --> G["Evaluate shared secrets,<br/>rotation, and service ownership"]
    G --> H["Readback account/role/session<br/>verify access at target"]
    H --> I{"Policy boundary met?"}
    I -->|Yes| J["REVOKED_VERIFIED<br/>audit + evidence"]
    I -->|No| K["PARTIAL_FAILURE<br/>owner, retry, containment"]
~~~

In practice, many steps must run **in parallel** once Leaver takes effect to minimize residual duration; the diagram helps verify **no layer is missed**.

### IdP Disable vs. API Permission Revocation

A user disabled in the IdP may still have:

- SaaS cookie sessions without logout integration.
- Valid JWT access tokens verified offline by APIs.
- PATs/SSH keys managed independently by target systems.
- Local admin accounts bypassing SSO.
- Ability to use unrotated shared passwords.

Therefore, **SCIM active=false**, **IdP disabled**, or **PAM role revoked** only proves changes within those respective systems. To declare Leaver complete, verify **effective privileged access** across policy-required paths.

### Leaver and Race Conditions

~~~text
v41 JOINER: create admin eligibility
v42 MOVER : remove project-A, add project-B
v43 LEAVER: revoke all privileged access

Execution order:
    v43 finishes first
    job v41 retries after timeout

Requirement:
    v41 must not re-activate eligibility after Leaver
~~~

Place guards on every **privilege-granting operation**: check latest lifecycle state, source and event version, effective time, valid approvals, and idempotency. Do not check only at event ingestion and let an old worker overwrite newer state.

## 15. Suspend, Rehire, Contractors, and Vendors

### Suspend

Temporary suspension needs dedicated policies on when to block and recovery conditions. Accounts may be kept to preserve data/audits while preventing new sessions; issued sessions/credentials must be handled per risk. **Suspend does not implicitly mean deleting the account.**

### Rehire

If a former employee returns in a new role, never **automatically restore prior admin rights, tokens, JIT eligibility, or exceptions**. Verify the person, re-link identity per policy, refresh credentials/enrollment if needed, and grant access per current duties.

### Contractor/Vendor

For contractors/partners:

- Maintain an **internal sponsor/owner** and contract end date.
- Use named individual accounts whenever possible; do not share root passwords for convenience.
- Restrict tenant, resources, commands, support hours, and sessions.
- Enforce policy-compliant approval/step-up and revoke when contracts end or sponsors change.
- Reconcile vendor-created local accounts and credentials outside the IdP.

### Break-Glass Paths After Staff Changes

When someone who knew emergency credentials leaves, evaluate rotating/changing secret custodians per policy **without losing emergency recovery capability**. Verification of emergency paths must be recorded and executed safely, avoiding reckless testing on production.

## 16. Break-Glass and Emergency Privileged Accounts

**Break-glass** provides emergency access when normal administrative flows fail—such as federated IdP outages, PAM/PIM outages, or policy changes locking admins out.

It must **not** become an everyday shortcut and does not mean bypassing all security conditions.

### Baseline Design

| Requirement | Purpose |
| --- | --- |
| Reasonable separation from failing dependencies | Ensures recovery paths work during anticipated IdP/PAM outages. |
| Minimal count and clear owner | Reduces uncontrolled emergency accounts. |
| Secure credential/hardware storage | Limits theft or abuse. |
| Alerting on use | Detects any emergency login rapidly. |
| Approval/justification when workflow allows | Prevents convenience use. |
| Time-bound post-review | Determines who used it, what was done, and why. |
| Rotate/reseal after use per policy | Prevents continued exploitation of exposed secrets. |
| Controlled drills | Confirms emergency paths work when needed. |

A solution relying purely on JIT admins tied to a single IdP risks **lockout** if that IdP fails. Design resilience per risk, without using it as an excuse for an unowned or unaudited secret super-admin.

### Emergency State Must Be Isolated

Not every break-glass account shares identical MFA or SSO with everyday accounts, since one goal is recovering when dependencies fail. **Compensating controls** must be designed intentionally—such as independent credential storage, multi-person access, alerting, and post-review. Do not assume “no MFA” is inherently safe or mandatory; it depends on the platform and threat model.

## 17. Service Accounts, Workload Identities, and Machine Privileges

A **non-human privileged account** may manage more infrastructure than humans—such as CI pipelines deploying to production, secret rotation services managing credentials, and backup services reading sensitive snapshots.

### Differences From Human Accounts

| Aspect | Human admin | Workload/service identity |
| --- | --- | --- |
| Principal | Individual governed by HR/IAM. | Service, job, or workload with a technical owner. |
| Authentication | MFA, passkey, session, PAM per policy. | Federation, client credentials, mTLS, certificates, workload tokens. |
| Lifecycle | Human Joiner–Mover–Leaver. | Service creation, owner/scope change, deployment, decommission. |
| Permissions | Human duties and approvals. | API/action/resource per service purpose. |
| Credentials | Password, device authenticator, key. | Token, signing key, certificate, secret, or trust assertion. |
| Revocation | Remove account/role, session, credential. | Revoke principal, trust, token, role, secret, and dependencies. |

### Security Principles

1. Every workload needs a **service owner**, purpose, and inventory entry.
2. Bind identity to cluster/environment/service where possible; do not reuse production credentials in staging.
3. Grant exact audience, scope, resource, and duration.
4. Prefer **federated/ephemeral identities** over long-lived secrets when supported.
5. Manage key/certificate and token lifecycles separately; do not share passwords across multiple jobs.
6. When a service owner leaves, **transfer ownership and rotate credentials they knew**, rather than blindly deleting an active workload.
7. When a workload is decommissioned, revoke trust, service principal, roles, and credentials, verifying no API access remains.

### Client Credentials and Refresh Tokens

In standard OAuth 2.0 **client_credentials**, the client authenticates with the Authorization Server to obtain a new access token; **refresh tokens are normally not issued** in this flow. Do not add a long-lived bearer refresh token for a workload merely to reduce token endpoint calls.

A workload may use valid API tokens after its owner leaves; therefore, **workload ownership** and operational status must be tracked independently of one person's `employmentStatus`.

## 18. How Do IdP/SSO, SCIM, RBAC/ABAC, and PAM Coordinate?

| Layer | Primary Role | Limits to Remember |
| --- | --- | --- |
| **HR/contract source** | Human Joiner/Mover/Leaver events. | Does not necessarily know local admins, secrets, or target IAM roles. |
| **IAM/IGA** | Identity correlation, desired access, approval, SoD, reviews. | Desired state does not prove target permissions converged. |
| **IdP/SSO** | Authentication, sessions, auth context, federation. | Blocking IdP login does not kill local sessions/PATs. |
| **SCIM/connector** | Provision/disable Users, Groups as supported by app. | No universal standard to automatically revoke all admin credentials or sessions. |
| **RBAC/ABAC/PBAC** | Access decisions based on roles, attributes, policies. | Requires real PEPs inside applications to enforce. |
| **PAM/PIM** | Vault, privilege activation, session brokerage, feature-specific revocation. | JIT expiry does not kill old tokens/sessions without integration. |
| **Resource/API** | Executes operations with actual account/role and token. | May hold direct admin roles, local accounts, and separate caches. |
| **Audit/reconciliation** | Tracks changes, detects residual access and drift. | Successfully sent logs do not prove target blocked access. |

### One Question You Must Ask When Integrating

**Through which paths does the target application accept privileges?** Examples:

- OIDC/OAuth tokens with admin scopes.
- SaaS web sessions with SuperAdmin roles.
- SSH keys/certificates on servers.
- Directory/SCIM groups mapped to admin roles.
- Local passwords/built-in accounts.
- Kubernetes RoleBinding/ClusterRoleBinding.
- Cloud policies/trusts permitting role assumption.

If a system has multiple paths, **Leaver/PAM workflows must cover all of them**, not just one protocol.

## 19. Effective Privilege and Privilege Escalation Paths

Role names do not always reflect full capabilities. **Effective privilege** can come from:

1. Directly assigned roles.
2. Group memberships, nested groups, or inherited permissions.
3. Delegation, role assumption, trust policies.
4. Permissions to alter grant policies, create credentials, or impersonate services.
5. Checked-out or previously retained secrets/tokens.
6. Local admin accounts or rights via application service accounts.
7. Sessions opened before a grant was revoked.

### Indirect Privilege Example

~~~text
User holds permission:
    iam.rolePolicy.write

Even without direct GlobalAdmin,
if the User can edit the policy of a role they can assume,
they can create a path to higher privileges.

=> Evaluate delegated permissions and ability to alter trust/policies.
~~~

### Privilege Path Inventory

~~~mermaid
flowchart LR
    U["Human identity ID-2041"] --> N["Named admin / IdP subject"]
    N --> G["Group / role eligibility"]
    G --> J["JIT active grant"]
    J --> T["Cloud resource / API"]
    N --> S["SaaS local session"]
    S --> T2["SaaS administrative action"]
    U --> V["Known shared credential<br/>or checked-out secret"]
    V --> H["Built-in/local admin"]
    H --> T3["Host / database"]
    W["Workload identity"] --> K["Trust policy + scope"]
    K --> T
~~~

The diagram illustrates paths that may arise, **not implying everyone has shared credentials**. In a secure system, unnecessary paths should be removed, and necessary paths must carry owners/audits/durations.

## 20. Reconciling Privileged Accounts: Desired vs. Observed vs. Effective

An IAM system may report “Lan no longer has an admin role” while the target API still accepts an old token. Therefore, govern three layers:

- **Desired access:** permissions that should exist based on HR, roles, approvals, policies, and effective time.
- **Observed configuration:** accounts, groups, roles, keys, trusts, and states reported by target systems.
- **Effective access:** actions the account/session/token can actually execute when tested against the resource.

| Desired | Observed | Effective | Conclusion |
| --- | --- | --- | --- |
| Operator access via JIT | Role active with right scope | Can only restart approved service | MATCH/VERIFIED. |
| No SupportAdmin after Mover | SupportAdmin group still present | Can edit admin tickets | PRIVILEGE_DRIFT. |
| Leaver has no access | IdP disabled | SaaS local session still usable | RESIDUAL_ACCESS. |
| Role revoked | Role absent in directory | Old JWT still grants API admin | TOKEN/SESSION_RESIDUE. |
| Service still running | Credential rotated successfully | CI pipeline runs normally with new scope | VERIFIED after proper testing. |
| Account gone | Inventory API missing pages/errored | Cannot check | UNKNOWN, do not report VERIFIED. |

### Systematic Reconciliation

1. List identities/services and all direct or inherited accounts/credentials/roles.
2. Identify the authoritative source for each entitlement and approval.
3. Collect **observed** state from IdP, PAM, cloud, SaaS, hosts, directories, and secret managers within assigned scope.
4. Normalize namespaces, tenants, and identity mappings; do not infer from names.
5. Compute **missing/excess grants** within the connector's actual ownership scope.
6. Evaluate indirect privilege paths, active sessions/tokens, and manually assigned rights.
7. Revoke/adjust with idempotency, version guards, and readback.
8. Test appropriate actions in permitted environments to verify **effective access**.
9. Targets that cannot be verified must be marked **UNKNOWN/PARTIAL_FAILURE** with owners and compensating controls.

**Do not turn an inventory read failure into “no admin exists.”** An API returning incomplete pages or an inventory token lacking read rights does not prove accounts do not exist.

## 21. Pseudocode for Managing Privileged Access Requests

The pseudocode below presents a **decision contract**, not production code:

~~~text
requestPrivilegedAccess(subjectRef, targetRef, action, duration):
    identity = resolveTrustedIdentity(subjectRef)
    target = resolveTrustedTarget(targetRef)
    if identity is unresolved or target is unresolved:
        return DENY_AND_REVIEW

    lifecycle = loadAuthoritativeLifecycle(identity.sourceKey)
    if lifecycle is unavailable or lifecycle.status != ACTIVE:
        return DENY
    if lifecycle.endAt exists and now() >= lifecycle.endAt:
        return DENY

    requestedScope = normalizeActionResourceTenant(
        action, target, duration
    )
    if requestedScope exceeds organizationRiskPolicy:
        return DENY

    approval = findCurrentAuthorizedApproval(
        identity,
        requestedScope
    )
    if approval is absent or approval.expired or violatesSoD:
        return DENY

    session = verifyPrivilegedAuthentication(
        identity,
        approvedAuthenticationProfile
    )
    if not session.meetsPolicy:
        return REQUIRE_STEP_UP

    grant = activateMinimalPrivilegeAtomically(
        identity,
        requestedScope,
        maxEndAt = min(approval.endAt, lifecycle.endAt, policyMaxEndAt)
    )
    recordAuditWithoutSecrets(grant, approval, lifecycle.version)

    if not readBackExactPrivilege(grant):
        revokeOrContain(grant)
        return PARTIAL_FAILURE

    return ALLOW_FOR_GRANT_SCOPE_AND_TIME
~~~

Key reminder: **successful authentication, valid approval, and a grant API returning 200** are three distinct signals. To permit operations, verify the grant matches the exact scope and cannot outlive the lifecycle.

### Leaver Revocation With Version Guard

~~~text
onLeaver(event):
    assert isAuthoritativeSource(event.source)
    identity = resolveIdentity(event.sourceKey)
    assert event.version is valid for this identity/source

    markLifecycleTerminatedAt(identity, event.effectiveAt)
    blockNewPrivilegeActivations(identity)

    for path in inventoryAllPrivilegedAccessPaths(identity):
        enqueueIdempotentRevocation(
            identityId = identity.id,
            pathId = path.id,
            lifecycleVersion = event.version,
            correlationId = event.correlationId
        )

    for target in allRequiredTargets(identity):
        result = readBackAccessAndSessions(target, identity)
        recordVerifiedOrPartialFailure(target, result)

onGrantRetry(task):
    current = loadLatestLifecycle(task.identityId)
    if task.sourceVersion < current.authoritativeVersion:
        return SUPERSEDED_WITHOUT_GRANT
    if current.status != ACTIVE:
        return DENY
    return continueWithCurrentApprovalAndPolicy(task)
~~~

**Do not assume all sources share a globally monotonic version.** Define event ordering per identity/source and handle incomparable versions or delayed events. Privilege revocation must **prioritize safety without accidentally deleting** valid resources of other workloads.

## 22. Handling Errors, Conflicts, and Asynchronous Scenarios

### Operational States to Represent

| Operational State | Meaning |
| --- | --- |
| **PENDING_APPROVAL** | Insufficient basis to grant access. |
| **APPROVED_NOT_PROVISIONED** | Approved, but target has not received grant. |
| **ELIGIBLE_NOT_ACTIVE** | Can request JIT, cannot yet exercise admin rights. |
| **ACTIVE_VERIFIED** | Grant matches scope and was read back. |
| **REVOKE_PENDING** | Revocation requested, awaiting readback. |
| **REVOKED_VERIFIED** | Verified in-scope paths no longer hold access. |
| **PARTIAL_FAILURE** | Some targets/credentials/sessions remain unfinished. |
| **MAPPING_CONFLICT** | Unsure which identity owns an account. |
| **UNKNOWN_EFFECTIVE_ACCESS** | Cannot inspect actual permissions on target. |
| **SUPERSEDED** | Stale job/version no longer permitted to write. |

This is an illustrative internal taxonomy, not standard PAM or SCIM statuses.

### Common Errors and Mitigations

| Error | Risk | Mitigation |
| --- | --- | --- |
| API timeout after grant command | Grant may exist; retry creates duplicates. | Readback by target/grant ID before retry; idempotency. |
| Two people edit role concurrently | Permissions overwritten or expanded. | If-Match/versioning, serialized updates, audit. |
| Leaver arrives while admin session open | Session may continue exercising rights. | Block new grants, revoke sessions/credentials where possible, test residual access. |
| PAM revokes role but target misses update | Standing rights remain on target. | Reconciliation, owner, retry, and containment. |
| HR source and IdP state diverge | Granting rights based on stale data. | Field ownership, effectiveAt, sourceVersion, freshness. |
| Secret rotated but worker hasn't reloaded | Outage or worker falls back to old key. | Coordinate dependencies, config readback, and health checks. |
| Nested admin groups | Member gains indirect privilege unseen in direct list. | Compute effective membership/delegation per target model. |
| Untested break-glass account | Unable to log in during a real outage. | Controlled drills, alerting, and post-use review. |

### Behavior When PAM/IdP Fails

Never build a fallback like:

~~~text
if PAM_or_IdP_unavailable:
    grant_global_admin_to_every_operator()
~~~

A valid recovery mechanism must be pre-approved, have dedicated emergency accounts/credentials, restrict users, resources, and logging, and be tested. Do not open broad standing administrators just to mask availability failures of privilege systems.

## 23. Privileged Account Test Matrix

Testing must use **authorized** identities/accounts and environments—never test logins with real credentials of other people, nor create bulk admins in production to test. Test **positive, negative, lifecycle, and distributed failure** cases.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| PA-01 | Named admin with valid identity, approval, sufficient MFA, and active JIT. | Can operate only within granted scope. |
| PA-02 | ACTIVE user lacking business justification. | Cannot self-grant admin. |
| PA-03 | Attempt to use standard account for admin action. | Denied without active rights. |
| PA-04 | User has Operator role without JIT activation. | No effective admin access. |
| PA-05 | JIT expires while session remains open. | Behaves per revocation/session policy; do not ignore residual access. |
| PA-06 | Admin tries editing IAM policy to self-grant out-of-scope rights. | Blocked by JEA/SoD or triggers risk alert. |
| PA-07 | User lacks phishing-resistant MFA required by admin policy. | Privileged action disallowed; step-up if supported. |
| PA-08 | Joiner pre-provisioned before `startAt`. | Production admin rights not activated early. |
| PA-09 | Mover removed from SupportAdmin team. | Old role/group/eligibility revoked and read back. |
| PA-10 | Mover to higher admin group without approval. | New scope not granted. |
| PA-11 | Leaver while admin session is open. | Block new logins/grants, handle old session, and measure residual access. |
| PA-12 | Leaver holds PAT/SSH key independent of IdP. | Credentials handled per scope; do not treat IdP disabled as sufficient. |
| PA-13 | Leaver followed by retried old Joiner job. | Do not recreate privileged account/grant. |
| PA-14 | Rehire with old account. | Do not auto-restore historical admin roles/credentials. |
| PA-15 | SaaS super-admin with local auth only. | Has owner, inventory, MFA/credential, and proper revocation path. |
| PA-16 | Cloud role with indirect permission to self-grant admin. | Detect escalation path; do not falsely report least privilege. |
| PA-17 | Service account owner leaves. | Service safely handed over/rotated, avoiding blind deletion of live workload. |
| PA-18 | Staging workload uses credential to call production API. | Deny per trust/environment/audience. |
| PA-19 | Built-in root credential used off-schedule. | Audit/alert, attribution, and response per policy. |
| PA-20 | Break-glass used in authorized drill. | Alert event, justification, impact check, and post-use review. |
| PA-21 | PAM API returns success but target role unchanged. | Do not mark VERIFIED; reconcile failure. |
| PA-22 | Inventory misses a page or lacks read permission. | UNKNOWN; do not conclude no admin remains. |
| PA-23 | Two-person approval per SoD, requester self-approves. | Do not grant access. |
| PA-24 | PAM broker unavailable. | Do not auto-fallback to unrestricted admin. |
| PA-25 | Admin JWT remains valid after refresh token revocation. | Test exact revocation boundary at API. |
| PA-26 | Local admin credential copied across multiple hosts. | Evaluate separation/rotation and lateral movement risk. |

### Given–When–Then Tests

~~~gherkin
Feature: Privileged accounts follow identity lifecycle

  Scenario: Joiner cannot activate admin rights too early
    Given a verified Joiner identity is pending activation
    And a privileged account is pre-provisioned
    When the identity requests a production admin operation
    Then the operation is denied
    And no effective production privilege is activated

  Scenario: Mover loses obsolete privileged group
    Given an active user has SupportAdmin eligibility
    And an authoritative Mover event removes that eligibility
    When the old account tries a SupportAdmin-only action
    Then the action is denied after the required convergence boundary
    And other approved roles remain within their scope

  Scenario: Leaver cannot reuse an existing privileged session
    Given a named admin has a valid privileged session
    And an authoritative Leaver event becomes effective
    When the admin session attempts an administrative action
    Then the action is denied according to the revocation policy
    And remaining credential and session paths are reconciled

  Scenario: Workload remains controlled after its owner leaves
    Given a production workload has an approved service identity
    And its human owner has left the organization
    When the service ownership workflow runs
    Then a valid new service owner is established
    And exposed human-known credentials are rotated as required
    And the workload retains only approved service privileges
~~~

### Do Not Assert Status Codes Alone

An API returning **403** can still produce side effects if policy checks run too late. For operations altering roles, deploying, restarting, or deleting data, tests must read back resource state; for secrets, verify old credentials are genuinely rejected. When APIs offer no verification mechanism, mark **UNVERIFIED** and define compensating controls.

## 24. Auditing and Monitoring Privileged Accounts

### Minimum Audit Data

| Field | Meaning |
| --- | --- |
| **identityId / serviceId** | Real principal or executing workload. |
| **privilegedAccountRef** | Specific account on host/cloud/SaaS. |
| **target, tenant, environment** | Resources that may be affected. |
| **role/entitlement/action** | Activated privilege and action performed. |
| **approval/justification/SoD result** | Basis for granting access. |
| **authn context / step-up method** | Verify authentication level per policy. |
| **startAt/endAt/activatedAt** | Determine JIT window and expiration events. |
| **sessionRef/grantRef** | Link session and grant without logging secrets. |
| **JML event/sourceVersion/effectiveAt** | Bind privilege to current lifecycle state. |
| **result/readback/verifiedAt** | Prove operation applied within right scope. |
| **correlationId / owner** | Support end-to-end investigation and error handling. |

### Event Example

~~~json
{
  "eventType": "PRIVILEGED_ACCESS_REVOKE_VERIFICATION",
  "identityId": "IAM:ID-2041",
  "privilegedAccountRef": "cloud:tenant-b:admin-lan",
  "targetSystem": "CloudControlPlane",
  "targetScope": "project-payments",
  "role": "PlatformOperator",
  "lifecycleEvent": "LEAVER",
  "sourceVersion": 43,
  "effectiveAt": "2026-12-01T17:00:00+07:00",
  "operation": "REVOKE_ACTIVE_AND_ELIGIBLE_ROLE",
  "observedResult": "REVOKED_VERIFIED",
  "verifiedAt": "2026-12-01T17:00:18+07:00",
  "correlationId": "leaver-2041-v43"
}
~~~

This is an **illustrative internal schema**, not a SCIM/OIDC/PAM standard. Never log passwords, private keys, OTPs, raw refresh/access tokens, cookies, or secrets. Session recordings may contain sensitive data; define recording scope, viewing rights, and retention per policy.

### Metrics to Track

| Metric | Question |
| --- | --- |
| **Standing admin count** | How many accounts still carry permanent privilege? |
| **Privileged accounts without owner** | On which systems do orphan admin accounts exist? |
| **Dormant privileged accounts** | Rarely used accounts still retaining broad permissions? |
| **JIT activation duration** | Do activation durations exceed operational need? |
| **Privileged MFA/assurance coverage** | How many admin paths meet required strong authentication? |
| **Break-glass usage rate** | Are emergency accounts used frequently or outside procedure? |
| **Credential rotation/revocation age** | How long since shared/static credentials were handled? |
| **Privileged session revocation lag** | From revoke/Leaver until sessions are unusable? |
| **Entitlement drift after Mover** | How many old roles remain at targets? |
| **Residual privilege after Leaver** | How many admin paths actually remain active? |
| **Unverified target coverage** | Which systems cannot confirm actual permissions? |
| **Direct privilege grants outside IGA** | Are there local grants outside workflows? |
| **Privilege escalation paths** | Are there trusts/delegations leading to out-of-scope privilege? |

Do not make **lowest number of admin accounts** the sole goal: one ultra-broad super-admin can be riskier than multiple narrowly scoped, clearly identified JIT operator accounts. Measure **scope, duration, principal, controllability, and effective access**.

## 25. Common Mistakes

1. **Looking only for accounts named admin/root.** Misses service principals, group inheritance, trusts, and self-escalating IAM policies.
2. **Using admin accounts for everyday work.** Increases phishing/session theft risk.
3. **Giving all IT staff standing GlobalAdmin.** Excess scope and duration beyond duties.
4. **Sharing passwords across multiple admins.** Breaks attribution and complicates revocation on staff changes.
5. **Enabling JIT without narrowing scope.** Role stays too broad even if duration is short.
6. **Relying on standard OTP/push MFA and assuming phishing-resistance.** Must evaluate methods against policy.
7. **Believing IdP disable or SCIM active=false finishes Leaver.** Local accounts, sessions, PATs, and secrets may remain valid.
8. **Revoking roles only, ignoring active admin sessions.** Residual access can persist.
9. **Failing to manage credentials held by vendors or automation.** Owner leaves while tokens keep working.
10. **Equating owner departure with deleting service accounts.** Can disrupt production workloads without solving credential exposure.
11. **Leaving enrollment/recovery paths unprotected.** Weak helpdesk resets let attackers enroll new admin methods.
12. **Skipping verification of effective rights.** Connector returns 200/204 yet apps retain local roles or old tokens.
13. **Missing sourceVersion guards.** Old Joiner/Mover retries can re-enable privileges after Leaver.
14. **Keeping break-glass accounts without owners, audits, or drills.** Creates both a backdoor and risk of failing recovery when needed.
15. **Checking permissions only in the UI.** APIs, background jobs, and standalone tokens can bypass the PEP.

## 26. Practical Scenarios

### Scenario A — Separate Admin Account, Perpetual Rights

**Context:** Lan has a normal account and a separate `admin-lan`. `admin-lan` holds `OrganizationAdmin` continuously even though Lan only performs maintenance a few times a month.

**Question:** Is separating the accounts secure enough?

**Hint:** No. It reduces some shared-session risks but does not solve **standing privilege**. Consider JIT, JEA, resource/tenant limits, approval, strong MFA, and session auditing.

### Scenario B — Leaver in IdP, Local Super-Admin Still Logs In

**Context:** HR triggers Leaver and the IdP user is disabled. A SaaS app still holds a local super-admin password known to the departing employee.

**Question:** Is offboarding complete?

**Hint:** No. Local auth is a separate access path. Inventory, lock accounts/rotate credentials, terminate sessions, and verify effective access. Do not rely solely on SCIM results.

### Scenario C — Mover Retains Old Production Token

**Context:** Lan transfers out of PlatformOps. PAM roles were revoked, but an SSH certificate issued before Mover is still valid on a host.

**Question:** Where does the privilege still exist?

**Hint:** Tokens/certificates and host verification points may still accept access without proper revocation/TTL. Measure residual access on targets, manage short-lived credentials, and enforce revocation per policy.

### Scenario D — Service Account Owner Leaves

**Context:** A developer owning a CI bot with production deployment rights leaves. The CI bot serves customers and uses a static API key.

**Question:** Is deleting the bot immediately optimal?

**Hint:** Not automatically. Transfer service ownership, verify if the bot is still needed, narrow scope, and rotate/revoke keys the departing person knew; plan to avoid outages and verify effective rights.

### Scenario E — Break-Glass Never Tested

**Context:** The IdP fails and all JIT role activations fail. Operations has an emergency account, yet nobody is sure it can log in.

**Question:** Which controls are missing?

**Hint:** Recovery testing, ownership, and monitored usage procedures. Run appropriate drills, alerting, credential access separation, and post-use review.

### Scenario F — Non-Admin Role With Self-Grant Ability

**Context:** A workload can edit the IAM role policy of the very role it can assume, yet dashboards do not list it in the Administrators group.

**Question:** Should this be treated as a privileged account?

**Hint:** Yes, there is a **privilege escalation path**. Evaluate ability to alter roles/trusts and effective permissions rather than just role names.

### Scenario G — PAM Reports Revoked, RDP Session Still Open

**Context:** Admin rights expired in PAM, yet an already-open RDP session still permits server configuration edits.

**Question:** Should `REVOKED_VERIFIED` be reported?

**Hint:** No, if policy requires stopping privileged actions on expiry. Verify session revocation/target enforcement and residual access; log `PARTIAL_FAILURE` if unable to revoke.

### Scenario H — Contractor Shares Account With Employees

**Context:** A vendor troubleshoots production using a root account shared with internal admins, lacking session attribution.

**Question:** What are the risks and improvements?

**Hint:** Cannot distinguish who did what, hard to revoke on contract end, increases secret exposure. Use individual identities, PAM brokers where suitable, per-session approvals, session logging, time bounds, and shared credential controls.

### Scenario I — Missing Approval Despite Successful SSO

**Context:** Someone logs into the admin console with a passkey, yet lacks approval for rotating a production key.

**Question:** Should it be permitted because MFA is strong?

**Hint:** No. MFA authenticates the user; authorization also requires role, scope, approval, SoD, JIT, and resource conditions.

## 27. Self-Check Questions

**1. How does a privileged account differ from a privileged role?**

An account is an object/identifier used to access; a role is a permission set assignable/activatable for an account. An account does not always hold an admin role, and a role can be granted temporarily.

**2. Why must service identities, PATs, and SSH keys be governed when inventorying privileged accounts?**

Because they can create admin access paths independent of named accounts/SSO and survive after human user rights are removed.

**3. How do standing privilege and JIT differ?**

Standing privilege exists continuously; JIT activates on demand for a bounded duration. JIT should be paired with narrow scope/JEA to reduce blast radius.

**4. Can an account named Operator instead of Admin be a privileged account?**

Yes. Evaluate effective permissions, delegation, and self-escalation capability, not just the name.

**5. Should Mover keep all old groups and roles and simply add new ones?**

No. Compute current desired access, remove invalid rights, and retain exceptions only with approved justification.

**6. Does IdP disabled after Leaver prove all SaaS admin sessions/tokens are invalid?**

No. Verify local accounts, app sessions, PATs, SSH keys, access tokens, and Resource Servers.

**7. Why is a vault-managed credential insufficient on its own to guarantee revocation?**

Because other credentials, checked-out secrets, previously issued tokens, or active sessions may exist outside the vault.

**8. Should break-glass be used as an everyday admin path?**

No. It is an emergency mechanism protected, monitored, drilled, and reviewed separately.

**9. When a service account owner leaves, must the service be deleted immediately?**

Not by default. Manage the workload lifecycle, transfer ownership, rotate/revoke credentials known to the individual, and reduce permissions per risk.

**10. Can a user with strong MFA but no admin approval perform production operations?**

No. Authentication assurance does not replace authorization, SoD, approval, and scope.

**11. After PAM reports a role revoked, what should be read back?**

Depending on the system: account roles/groups, JIT eligibility, active sessions, still-usable credentials/tokens, and effective permissions at the target.

**12. Why are `sourceVersion`/`effectiveAt` important for Leaver?**

To prevent retried old grant tasks or out-of-order events from re-activating revoked rights.

**13. Must Privileged Access Management be a single tool?**

No. PAM is a set of practices and capabilities distributed across vaults, IdPs, policy engines, session brokers, cloud IAM, and audit systems; verify actual capabilities.

**14. If an inventory API returns incomplete pages, can we conclude no admin accounts remain?**

No. That is incomplete evidence; mark `UNKNOWN/UNVERIFIED`, retry, or apply compensating controls.

## Key Takeaways

- **Privileged accounts** are accounts/identities capable of exercising sensitive rights; verify **effective privileges, credentials, sessions, and escalation paths**, not just admin names.
- **Named admins, root/local admins, cloud/SaaS admins, service identities, vendors, and break-glass** have distinct risks and lifecycles; all require owners, inventory, purpose, bounds, and audit.
- **Least privilege, separating admin contexts, JIT/JEA, strong MFA, PAM/PIM, secret management, and session controls** reduce the duration and scope over which privileges can be abused.
- **Joiner** grants admin only to the right person, date, and approval; **Mover** removes old rights and reviews credentials/sessions; **Leaver** must block all active admin paths and prevent old jobs from re-granting.
- **IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM, and Resource Servers** have distinct responsibilities. Disabling an account or revoking one role **does not prove** all tokens, sessions, PATs, SSH keys, and local admins have expired.
- **Machine identities** require service owners, trusts, scopes, credential rotation, and independent workload lifecycles; when a human owner leaves, safely hand over rather than blindly deleting services.
- **Readback, positive/negative testing, desired–observed–effective reconciliation, auditing, and measuring residual access** are essential to properly manage privileged accounts throughout the IAM lifecycle.
