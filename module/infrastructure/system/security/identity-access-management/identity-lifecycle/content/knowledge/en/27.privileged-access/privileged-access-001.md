# What is Privileged Access? Understanding and Controlling Privileged Access in IAM

**Privileged access** is the capability of a **principal** — a human, service, or workload — to perform actions with **exceptionally high impact** on an organization's systems, data, security, or operations. These actions may include administering other users' accounts and permissions, modifying access policies, reading secrets, deploying code to production, adjusting infrastructure, deleting critical data, or disabling monitoring mechanisms.

Key point: **Privilege is not limited to accounts named `admin` or `root`.** A role capable of granting itself additional permissions, reading token signing keys, modifying deployment pipelines, or changing authorization policies can also be **privileged**, even if the role name is merely `operator` or `maintainer`. You must evaluate the **actual impact if the permission is abused**, rather than relying on the display label.

This lesson belongs to the **Privileged access** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, which studies **IAM identity lifecycle management following Joiner–Mover–Leaver (JML)**: verification, account creation, granting the right access, reviewing, and revoking when roles change or employment/engagement ends. Privileged access connects with **IdP, SSO, MFA, SCIM, RBAC/ABAC, service accounts, auditing**, and especially **reducing residual access** after Mover/Leaver.

**Core message:** Privileged access must be **granted to the right principal, for the right reason, with the right scope, at the right time**, monitored during use, and **genuinely revoked when no longer justified**. Successful authentication or an approved access request **is not sufficient** to assert that a user is allowed to perform every administrative operation.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain **privileged access** and identify high-impact permissions even when the role name does not contain `admin`.
2. Distinguish **privileged identity, privileged account, privileged entitlement, privileged credential**, and **privileged session**.
3. Identify forms of privilege across **directory/IdP, operating systems, cloud, databases, Kubernetes, applications, CI/CD, and secret managers**.
4. Understand **least privilege, separation of duties (SoD), just-in-time (JIT), just-enough access/administration (JEA)**, and time-bound control requirements.
5. Distinguish the responsibilities of **PAM, PIM, IAM/IGA, IdP/SSO, MFA, SCIM, and RBAC/ABAC**.
6. Describe the flow **request → approval → elevation → usage → revocation → audit**.
7. Explain why **sessions, tokens, keys, secrets, permission groups, and direct grants** must be evaluated during Mover/Leaver.
8. Apply privilege control principles to **service accounts, workload identities, automation, and break-glass**.
9. Evaluate risk scenarios: **standing privileges, shared accounts, exposed credentials, ownerless service accounts, privilege escalation, and residual access**.

## 2. What Makes a Permission “Privileged”?

Standard access allows users to perform work within a defined scope, such as reading assigned tickets or updating customer information belonging to their own project. **Privileged access** enables operations that, if misused, can **significantly alter the security posture, integrity, availability, or permissions of other principals**.

A permission should be classified as privileged when it has one or more of the following characteristics:

- **Permission modification:** Creating accounts, assigning administrative groups, granting API permissions, or editing policies.
- **Indirect privilege expansion:** Assigning roles to oneself, modifying a pipeline that runs with high privileges, or altering identity federation configuration.
- **Secret access:** Reading/rotating private keys, service passwords, signing tokens, or decryption keys.
- **Critical system changes:** Updating production configurations, firewalls, DNS, databases, images, or applications.
- **Large-scale data impact:** Exporting, deleting, or restoring sensitive data volumes beyond normal scope.
- **Monitoring impact:** Deleting logs, changing alerts, disabling security controls, or altering audit evidence.
- **Availability impact:** Stopping service clusters, changing backups, deleting resources, or altering access paths for many users.

**Comparison examples:**

| Operation | Can it be a standard permission? | When should it be treated as privileged or high-risk? |
|---|---|---|
| Reading one's own tickets | Yes | When granted permission to view all tickets containing sensitive data |
| Editing assigned project info | Yes | When able to modify permissions of all members |
| Viewing financial reports | Depends on business context | When able to export all data or cross tenant boundaries |
| Creating a new user | Usually an administrative privilege | Especially if able to self-assign roles or bypass approval |
| Managing IdP groups | Usually privileged | A group may grant administration over other systems |
| Deploying to production | Usually privileged | Can introduce new code running with elevated system privileges |
| Reading production secrets | Sensitive privilege | Secrets may allow access to other systems |
| Modifying IAM policies | Highly sensitive privilege | Can open paths to grant unlimited permissions |
| Modifying backup settings | Privileged | Can destroy recovery capability after an incident |

**There is no absolute list** that applies to every organization. For example, reading a low-sensitivity summary report may be normal; reading the same type of report containing nationwide customer information may need to be governed as high-risk access. Classification is based on **resource scope, sensitivity, blast radius propagation, and how the permission is used**.

## 3. Distinguishing Authentication, Authorization, and Privileged Access

A secure system must separate three questions:

1. **Authentication:** Who is the requesting principal, and how have they proven control of the authenticator?
2. **Authorization:** Is that principal permitted to perform **this action on this resource in this context**?
3. **Privileged access control:** If the action has high impact, have the **business justification, authentication assurance level, approval, time/scope limits, and additional monitoring mechanisms** required by policy been satisfied?

~~~text
Valid SSO login                          -> Authentication PASS
Has pre-assigned admin role              -> Must check Authorization
Request to delete production data        -> May require JIT + approval + step-up
Actual operation at the API              -> PEP checks permissions on the resource
Task completed                           -> Remove grant and terminate related sessions
~~~

### 3.1. MFA Does Not Create Privilege

An employee who has authenticated with a passkey or strong MFA **still does not become an administrator** without an appropriate role/entitlement. MFA increases confidence in the authentication session; granting permissions requires a separate basis.

### 3.2. Having an Admin Role Does Not Mean Every Action Is Permitted

A user with the `db_admin` role in **staging** is not implicitly permitted to access **production**. A `tenant_admin` role in tenant A must not be able to create permissions in tenant B. Someone with infrastructure management rights may still **not be permitted to read raw customer data**.

**Authorization must evaluate:** subject, action, resource, tenant/environment, time, JML status, justification, and authentication/session conditions per policy.

## 4. Five Frequently Confused Concepts

| Concept | Meaning | Example |
|---|---|---|
| **Privileged identity** | Identity of a principal that can be granted special permissions | System administrator employee or deployment workload |
| **Privileged account** | Account on a target system with administrative capabilities | Local root account, domain admin, cloud admin |
| **Privileged entitlement** | High-impact grant/permission/role | `iam.role.grant`, `cluster.admin` |
| **Privileged credential** | Authentication material for that account/permission | Private key, admin password, client certificate |
| **Privileged session** | Active session in which special permissions are used | Production admin session via bastion/PAM |

One **identity can have multiple accounts**, and only some accounts carry privilege. An account may hold administrative permissions while a temporary credential has expired; an active session may still exercise permissions elevated earlier.

**Therefore, “removed the role in IAM” does not by itself prove that credentials, sessions, or local accounts have lost access.**

### 4.1. Separating Everyday Accounts and Privileged Accounts

Organizations may use:

~~~text
Human identity: P-2048 (operations engineer)
  ├─ everyday account: user-P-2048
  │    └─ read tickets, email, and dashboards per duties
  └─ privileged persona/account: admin-P-2048
       └─ only activated or used when an admin request is approved
~~~

The two-account model **can reduce risk** because administrative permissions do not exist in everyday sessions, but it is only effective if both accounts have clear **principal mapping, credential/session controls, login policies, and revocation workflows**. Not every platform needs or supports two physical accounts; **temporary elevation on the same identity** may be used according to an evaluated design.

## 5. Common Types of Privileged Access

| Scope | Example Permissions | Impact if Abused |
|---|---|---|
| **Directory/IdP** | Manage users, groups, federation, MFA enrollment | Create/take over identities, grant permissions to others |
| **IAM/IGA/PIM/PAM** | Approve grants, edit policies, administer vaults/sessions | Self-grant permissions, disable controls |
| **OS/Server** | root, local administrator, sudo role | Read/modify system files, services, and credentials |
| **Cloud control plane** | Manage IAM roles/policies, resources, and billing | Escalate privileges, modify/delete infrastructure |
| **Kubernetes/container platform** | Cluster admin, RBAC bindings, secrets | Alter deployments, read secrets, control workloads |
| **Database** | DBA, schema owner, manage roles/backups | Extract or modify data and audit logs |
| **CI/CD/Source control** | Edit protected pipelines, release signing, deploy | Push malicious code or misconfigurations to production |
| **Secret manager/HSM/KMS** | Manage keys, secret policies, signers | Compromise access across many dependent systems |
| **Business applications** | Global admin, cross-tenant export, policy admin | Alter permissions and sensitive data |
| **Network/Security** | Firewall, VPN/ZTNA, EDR, SIEM settings | Open access paths or disable monitoring |
| **Backup/DR** | Delete/restore backups, change retention | Destroy recovery capability or alter restored data |
| **Machine/workload** | High-privilege service principal, automation token | Continuous impact, hard to trace without an owner |

### 5.1. Indirect Privilege

Someone without `production.admin` who can edit a CI/CD workflow running under a production service account can still **cause impact equivalent to production administration**. Permissions to modify **policies, group memberships, token signing keys, or secret access** can also create indirect privilege escalation paths.

When inventorying permissions, ask:

> “What actions can this principal directly **or indirectly** cause if they maximally exercise their current permissions?”

Do not evaluate solely from a list of role names. You must examine **delegation chains, system dependencies, and the ability to re-grant permissions**.

## 6. Standing Privilege vs. On-Demand Privilege

**Standing privilege** is a special permission that is always assigned or always usable without approval/activation at the time of execution. It creates a long “window of risk” because a compromised credential or hijacked session immediately yields impact capability.

**Just-in-Time (JIT) privileged access** grants/activates permissions only for the **required duration**, potentially requiring approval, MFA step-up, a ticket, or risk conditions. **Just-Enough Access/Administration** restricts the **actions and resources** the elevated user can perform, rather than necessarily providing full admin.

| Aspect | Standing privilege | JIT/Scoped elevation |
|---|---|---|
| Duration | Usually assigned long-term | Has explicit start/end timestamps |
| Scope | Can be very broad if poorly governed | Scoped to task/resource/environment |
| Approval at time of use | May not exist | Can be required based on risk |
| Credential abuse window | Long while credential remains valid | Shorter, though not zero |
| Audit | Knows who holds the role; may lack per-use reason | Can bind request/approval/session |
| Revocation | Must remove assignments and access paths | May expire by TTL, but still must check sessions/tokens |
| Operational usability | Easy to act when always available | Needs portal/workflow and incident fallback |

**JIT does not guarantee safety on its own** if users can self-approve, elevate to global admin, or continue using sessions after a grant expires. You must verify **effective access** on the target system.

### 6.1. Just Enough vs. Just in Time

- **Just in Time:** *When can it be used and for how long?*
- **Just Enough:** *Which actions can be performed, and on which resources?*

A request for “30 minutes of root access” is JIT, but **not necessarily just-enough**. For restarting a service, evaluate granting **only permission to restart that specific service**, with appropriate monitoring and constraints.

## 7. Least Privilege, Need-to-Know, and Separation of Duties

Three complementary principles:

### 7.1. Least Privilege

Grant only the **minimum** permissions needed to perform an approved task. Do not default to granting global admin to someone who only needs to view status.

Example of a support technician:

~~~text
Task: Reset authentication method for a verified user

Should not implicitly include:
  - Deleting any user
  - Editing privilege-granting policies
  - Reading token signing keys
  - Administering all tenants

Should consider:
  - Specific operation permissions on users within support scope
  - Identity verification procedure before reset
  - Time limit and audit per support action
~~~

### 7.2. Need-to-Know / Need-to-Use

Someone responsible for backup operations does not inherently need to view decrypted data inside every backup. A database administrator may need to tune indexes without downloading copies of customer data. **Separate platform administration permissions from sensitive data read permissions** whenever technically feasible.

### 7.3. Separation of Duties (SoD)

Separate conflicting functions so that one person cannot **both execute and self-approve** a sensitive action.

| Permission Combination | Why Is It Risky? | Control Direction |
|---|---|---|
| Create user + self-approve admin role | Self-opens permission grant path | Independent approval, role governance |
| Change policy + self-deploy + delete audit | Can conceal unauthorized privilege expansion | SoD, change control, independent logging |
| Create vendor + disburse payment | Risk of fraud | Business duty segregation |
| Manage secrets + edit app using secrets | Can impersonate workload | Role limits, reviews, monitoring |
| Delete backups + administer production | Increases ransomware/incident impact | Privilege separation and immutable backup protection |

**SoD can be static or dynamic.** Under static SoD, a subject cannot be assigned two conflicting roles. Under dynamic SoD, conflicting roles may be assigned, but both conflicting permissions cannot be activated/applied in the same transaction per policy.

## 8. How Do PAM, PIM, and IAM/IGA Differ?

| Component | Primary Goal | Example Responsibilities |
|---|---|---|
| **IAM** | Overall identity, authentication, and authorization | Accounts, IdP/SSO, MFA, access policies |
| **IGA – Identity Governance and Administration** | Governance, lifecycle, review/approval, SoD | Joiner/Mover/Leaver, access certification |
| **PIM – Privileged Identity Management** | Manage **who is eligible and when privileged roles can be activated** | Eligible roles, JIT activation, approval, expiry |
| **PAM – Privileged Access Management** | Protect and control **the use of privileged access/credentials/sessions** | Vault, credential checkout, session broker/recording |
| **Authorization PDP/PEP** | Evaluate and enforce permissions on specific requests | Role, scope, resource policy, step-up |
| **SIEM/Audit** | Monitor and trace sensitive activities | Alerts, change evidence, session events |

The terms **PAM/PIM** may be used by vendors with overlapping scopes. A single product may integrate vaulting, JIT roles, approvals, and session management. When designing, describe **actual capabilities and control points** rather than relying on product labels.

### 8.1. Reference Architecture

~~~mermaid
flowchart TD
    H["HR / VMS<br/>Joiner–Mover–Leaver"] --> I["IAM / IGA<br/>Identity + desired access"]
    I --> IDP["IdP / SSO + MFA<br/>Subject authentication"]
    I --> PIM["PIM / Role governance<br/>Eligibility + activation"]
    T["Ticket / Business approval<br/>Purpose, scope, TTL"] --> PIM
    IDP --> PIM
    PIM --> PAM["PAM / Privileged session<br/>Broker or vault"]
    PAM --> PEP["Target/API PEP<br/>RBAC/ABAC check"]
    PEP --> R["Production resource<br/>Server, cloud, DB..."]
    I --> S["SCIM / API provisioning<br/>Account/group/role"]
    S --> R
    PIM --> A["Audit / Monitoring<br/>Grant + activation"]
    PAM --> A
    PEP --> A
    A --> V["Readback / Reconciliation<br/>Effective access"]
    V --> I
~~~

**The diagram is a logical model.** Many products combine functions or use different mechanisms. **SCIM** synchronizes accounts/groups on supported targets; it **does not automatically revoke all sessions, SSH keys, database roles, or application-specific tokens**.

## 9. Lifecycle of a Privileged Access Request

A valid flow may follow these steps:

1. **Request:** Subject specifies the task, system, action, scope, and duration needed.
2. **Eligibility:** IAM/PIM confirms identity, account/engagement status, baseline role, and permissions allowed to be requested.
3. **Risk evaluation:** Evaluates production environment, sensitive data, SoD, device, timing, and risk signals.
4. **Approval:** Authorized approver grants approval per policy; not every request requires the same approval level.
5. **Step-up:** Strong MFA or fresh authentication may be required for sensitive actions.
6. **Activation/provisioning:** Enables role or issues credential/permission **with bounded scope and TTL**.
7. **Usage:** User performs work via PEP/PAM/target; audit logs actions.
8. **Expiry/revoke:** Expires or is revoked when the task ends, policy changes, or subject is no longer eligible.
9. **Verification:** Checks sessions, tokens, groups, target roles, and actual permissions.
10. **Review:** Reconciles actions, incidents, and necessity of privilege for future use.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Operator
    participant I as IdP / SSO
    participant P as PIM / Approval
    participant M as PAM / Session
    participant T as Target / API
    participant A as Audit / Reconciliation

    U->>I: Authenticate identity
    I-->>U: Valid authentication session
    U->>P: Request access with ticket, scope, TTL
    P->>P: Check eligibility, SoD, owner, policy
    P-->>U: Require approval/step-up when needed
    U->>P: Complete approved conditions
    P->>M: Activate privilege per scope/TTL
    U->>M: Start authorized admin session
    M->>T: Connect/authorize via appropriate mechanism
    T-->>M: Operation result
    M-->>A: Session/action evidence
    P->>T: Revoke grant on expiry or event
    P->>M: Terminate session if policy requires
    A->>T: Readback effective permissions
    T-->>A: Verification result
~~~

**Do not equate** an “activation success” event with the permission being accurately granted at the target, or “revoke requested” with the permission having lost effect. **Readback and verification against the security objective** are required.

## 10. Basis for Granting Access: Eligibility vs. Activation

A system can place an employee in an **eligible** state: allowed to *request* role activation, but not able to use the privilege immediately.

| State | Meaning | Required Conditions |
|---|---|---|
| `NOT_ELIGIBLE` | No basis to request the role | Business/JML approval |
| `ELIGIBLE` | Permitted to submit activation request | Valid job, tenant, role, duration |
| `ACTIVATION_REQUESTED` | Specific request submitted | Ticket, justification, scope |
| `PENDING_APPROVAL` | Awaiting authorized approver | SoD, risk, owner |
| `ACTIVE_UNTIL_T` | Privilege activated until a timestamp | Session/credential compliant with policy |
| `EXPIRED_OR_REVOKED` | Grant no longer valid | Target readback, session handling |
| `EXCEPTION_REVIEW` | Unable to prove privilege was revoked | Owner, compensating controls, deadline |

State names are **modeling examples**, not a standard schema. Users who are **ELIGIBLE** but not yet **ACTIVE** must not be allowed by APIs to perform administrative actions merely because the role appears in an admin profile.

### 10.1. Time-Bound Scope Is More Than Just TTL

A grant should record attributes such as:

~~~text
Subject:       P-2048
Role:          database_maintenance
Environment:   production
Resource:      db-orders-01
Allowed action: index.manage, performance.inspect
Reason:        Approved change CHG-9812
Valid from:    2026-12-05T20:00:00+07:00
Valid until:   2026-12-05T21:00:00+07:00
Approval:      Data Platform owner
Audit ref:     PRV-2026-892
~~~

If an application only stores `role=admin` and drops scope/TTL, effective policy could grant broader permissions than approved. Approval expiration must be bound to **the grant and sessions/credentials** through an appropriate mechanism.

## 11. Strong Authentication for Privileged Sessions

Privileged access is a prime target for **phishing, credential stuffing, key theft, and session hijacking**. A common strategy includes:

- **Strong MFA, prioritizing phishing-resistant methods** for critical administrative operations where conditions permit.
- **Step-up authentication:** Require fresh or stronger authentication when activating sensitive privileges.
- **Conditional access:** Evaluate managed device, security posture, sign-in risk, and environment.
- **Separate administrative context:** Reduce use of administrative credentials in everyday email/web activities.
- **Session timeout and revalidation:** Do not allow a privileged session to live indefinitely.
- **Token validation:** Verify issuer, audience, expiry, privilege scope, and state per design.
- **Recovery controls:** Helpdesk and account recovery must not become an easy bypass for attackers to reset an admin's authenticator.

### 11.1. Phishing-Resistant MFA Does Not Replace Least Privilege

Security keys or passkeys can reduce the risk of credential phishing. However, if an administrator holds permission to delete all backups just to operate a small application, **the privilege is still excessive** despite strong login protection.

### 11.2. Administrative Devices and Browsers

Some organizations use a **Privileged Access Workstation (PAW)** or tightly managed administrative environment to separate privileged operations from everyday web browsing/email. This is an additional control depending on risk level and operational capability, not a guarantee that every session on that machine is safe.

## 12. Managing Privileged Credentials and Secrets

A **privileged credential** can be a root/administrator password, SSH private key, cloud access key, certificate, service principal secret, database password, or token.

Principles:

1. **Do not share human credentials.** Each individual should have a traceable identity.
2. **Store secrets in protected storage:** Vault/secret manager or equivalent, never commit to repositories or tickets.
3. **Limit scope:** Credentials only access the exact target/environment/task.
4. **Rotate per policy and risk events:** Secret exposure, someone who knows the secret leaving the organization, workload changes.
5. **Minimize static credentials:** Prefer identity federation and short-lived credentials/managed identities when supported.
6. **Inventory owners and dependencies:** Do not leave secrets without an accountable owner.
7. **Audit usage:** Know which application/actor retrieved the credential and in which transaction.
8. **Genuine revocation:** Removing a secret from a vault while the credential **remains valid at the target** is insufficient.

### 12.1. “Vault Password” and “Changing Password at Target” Are Two Different Steps

A vault can control **who may view/check out a password**, but if the password was previously copied or stored outside the vault, revoking checkout permissions **does not invalidate old copies**. Organizations may need to **rotate the credential on the target system** and verify the account no longer has access paths.

### 12.2. TLS Certificates, Signing Keys, and Admin Credentials

Do not confuse:

- **TLS certificate/private key:** Protects connections or identifies an endpoint.
- **Token signing private key:** Can affect multiple authentication/federation applications.
- **Client credential:** Authenticates a service to an Authorization Server or API.
- **Human admin authenticator:** Proves an operator controls the session.
- **Privileged role/grant:** Determines **what may be done**, distinct from credentials proving **who the principal is**.

An exposed signing key may have greater impact than a single admin account depending on architecture. Classification must be based on **dependent systems and blast radius**.

## 13. Privileged Session Management

Beyond granting permissions, organizations may need to protect the **session using** those permissions. Capabilities of **Privileged Session Management (PSM)**, depending on platform, include:

| Control | Purpose | Notes |
|---|---|---|
| **Session broker/bastion** | Route access through a controlled point | Does not block direct paths if firewalls remain open |
| **Credential injection/proxy** | Reduce need to expose password/secret to operator | Must protect broker and authorize access to target |
| **Session authorization** | Connect only to right target and duration | Do not reuse one approval for all machines |
| **Activity logging** | Record who acted, when, and on what resource | Avoid logging excessive secrets/PII |
| **Command/action controls** | Block risky operations when platform supports it | Does not implicitly block all protocols or APIs |
| **Session recording** | Support investigation and auditing | Has privacy, retention, and masking requirements |
| **Termination/revocation** | End sessions on timeout/JML/risk | Must verify target actually stopped privileges |
| **Concurrent session limits** | Reduce abuse or unintended access | Does not replace least privilege |

**Session recording is not a complete preventive control.** If an account can delete production in one operation, recording only helps investigate after the incident occurs. Combine **grant conditions, PEP, and action restrictions**.

### 13.1. Privacy and Secrets in Session Recording

Admin sessions may display **passwords, API tokens, customer data, or medical information**. Recording systems require **access restrictions, encryption, masking where capable, retention limits, and approved viewing procedures**. Do not assume recording more data is inherently safer.

## 14. RBAC, ABAC, and PBAC for Privileged Access

**RBAC** defines permission sets by role, e.g., `backup_operator`. **ABAC** uses subject/resource/context attributes, e.g., production environment, service owner, or MFA status. **PBAC** organizes those conditions into evaluated and enforced policies.

Decision example:

~~~text
PERMIT maintenance.restart if and only if:
  subject.kind == HUMAN
  AND subject.accountStatus == ACTIVE
  AND subject.engagementStatus == ACTIVE
  AND role(subject, service_maintainer)
  AND subject is approved for resource.serviceId
  AND request.action == "service.restart"
  AND activation.status == ACTIVE
  AND activation.expiresAt > currentTime
  AND activation.scope includes the exact environment/resource
  AND authenticationAssurance satisfies policy
  AND no SoD/risk policy violation

If required attributes are missing:
  -> DENY or handle safely per policy
~~~

### 14.1. A Single-Tenant Admin Role Is Not a Global Admin

For example, `tenant_admin@tenant-A` can edit internal users of A, but must not be able to edit users in tenant B. The API must verify **subject tenant, grant scope, and resource tenant** using trustworthy backend data.

### 14.2. API Privileges Must Be Checked Per Action

Even if a client hides an “Admin” screen, hiding buttons does not create authorization. Every endpoint that edits policies, grants roles, resets MFA, exports data, or deletes resources must enforce **backend PEP/authorization checks**.

### 14.3. Pseudocode Illustrating Elevation Decisions

~~~python
from dataclasses import dataclass
from datetime import datetime, timezone

@dataclass(frozen=True)
class PrivilegedGrant:
    subject_id: str
    resource_id: str
    action: str
    expires_at: datetime
    approval_valid: bool
    activation_active: bool

def can_execute_privileged_action(subject, grant, resource, action, now):
    """
    Pseudocode: subject/grant/resource data must come from
    trusted systems; never trust client body directly.
    """
    if subject is None or grant is None or resource is None:
        return False
    if not subject["account_active"] or not subject["engagement_active"]:
        return False
    if not subject["assurance_satisfied"]:
        return False

    if not grant.approval_valid or not grant.activation_active:
        return False
    if now >= grant.expires_at:
        return False
    if grant.subject_id != subject["canonical_id"]:
        return False
    if grant.resource_id != resource["id"]:
        return False
    if grant.action != action:
        return False
    if subject["tenant_id"] != resource["tenant_id"]:
        return False

    # Production policy also needs SoD, risk, credential/session,
    # current grant status, and target authorization.
    return True
~~~

**This is not production PAM code.** It illustrates the types of conditions to check; it does not implement token/cryptographic verification, policy combining, state synchronization, or session revocation. In real systems, use appropriate **PDP/PEP, security libraries, and integration tests**.

## 15. Privileged Access in the Joiner Lifecycle

**Joiner** is the process of onboarding new employees, contractors, or technical accounts. Organizations must determine whether **the person truly needs privilege on day one**, rather than defaulting IT staff to broad admin rights.

~~~text
HR/VMS -> identity proofing + engagement
IAM/IGA -> canonical identity + account mapping
IdP/SSO -> authentication + MFA enrollment
Role governance -> duties + privileged eligibility
PIM/PAM -> on-demand elevation, scope/TTL limits
Target -> actual roles/permissions
Audit -> readback and permission state
~~~

### 15.1. Joiner Example: New SRE Engineer

Engineer Lan joins the platform operations team. During the first week, Lan needs to view metrics/logs in staging, but **has no justification for full production admin**.

One design:

1. HR confirms Lan, start date, and manager.
2. IAM creates the identity and account for the right person; enrolls secure authenticators.
3. Grants read/log-observer role per job duties.
4. Places Lan in the **eligible** group for limited production operations if policy/onboarding requires.
5. When a maintenance ticket arises, Lan requests a JIT role with target scope and TTL.
6. Manager/application owner or delegate approves.
7. After activation, target applies the role; PAM/PEP logs session and actions.
8. On expiry, grant is revoked; readback verifies administrative rights are gone.

**Do not clone all permissions from a departing engineer**, because the predecessor may have accumulated exceptions, emergency credentials, or stale privileges over many years.

### 15.2. Activation Conditions Before Start Date

Accounts may be prepared before the start date, but **production access** must respect `engagement.effectiveAt` and policy. Completing MFA enrollment or technical onboarding does not implicitly authorize bypassing the effective date.

## 16. Privileged Access in the Mover Lifecycle

**Mover** occurs when an employee changes teams, duties, projects, locations, roles, or contract types. This is a common source of **privilege creep**: new permissions are granted while old ones are never removed.

Example: employee An transfers from **Platform Operations** to **Analytics**:

| State | Potential Permissions | Action |
|---|---|---|
| Before Mover | `cluster.admin@staging`, `deploy.production` via JIT | Appropriate for old role if approved |
| Desired after Mover | `data.read@project-B`, `analytics.job.run` | Grant per new duties |
| Permissions to revoke | Old PIM eligibility, CI/CD roles, cluster roles, SSH keys | Remove unjustified permissions/credentials |
| Justified exception | Short-term on-call handover | Requires owner, time-bound, review, and SoD check |

### 16.1. Role Change Does Not Automatically End Privileged Sessions

If An has an elevated shell/database session or a token carrying an `admin` claim from before Mover, removing the role in the IdP **may not immediately terminate** access.

You must address:

- **Eligible** and **active** privileges in PIM.
- Roles/groups/ACLs provisioned on targets.
- Privileged sessions via PAM/bastion and direct sessions outside PAM.
- Tokens, refresh tokens, SSH keys, API keys, cloud sessions.
- Permission and group caches in APIs/IdP/directory.
- Direct grants and permissions inherited from other roles.
- Responsibilities for service accounts An previously managed.

**Goal:** Recompute **desired privileged access**, compare against **effective privileged access**, and revoke all permissions lacking current justification.

### 16.2. Multiple Active Engagements

If An changes primary teams but is approved for a 7-day on-call handover duty, do not keep all admin privileges indefinitely. Represent **separate grants per duty, owner, purpose, and expiration**, avoiding confusion between legitimate handover and residual access.

## 17. Privileged Access in the Leaver Lifecycle

**Leaver** is the termination of employment/contract or permissions for an engagement. For privileged access, the process cannot merely change a standard account password or disable the IdP and wait for tokens to expire.

### 17.1. Revocation Layers

~~~mermaid
flowchart TD
    H["HR/VMS<br/>Leaver effective event"] --> I["IAM/IGA<br/>Identify all accounts & grants"]
    I --> P["PIM<br/>Revoke eligibility/active roles"]
    I --> D["IdP / Directory<br/>Disable accounts and groups"]
    I --> M["PAM<br/>Stop session/check-out access"]
    I --> T["Target systems<br/>Role, ACL, local admin"]
    I --> K["Secrets / credentials<br/>Rotate/revoke where needed"]
    I --> A["AS / apps<br/>Session, token, PAT"]
    P --> V["Readback effective access"]
    D --> V
    M --> V
    T --> V
    K --> V
    A --> V
    V --> O{"All required controls<br/>verified?"}
    O -->|Yes| C["Close with audit evidence"]
    O -->|No| X["Pending + compensating controls<br/>owner/expiry/escalation"]
~~~

### 17.2. Questions That Must Be Answered

1. How many accounts are linked to the **canonical identity**? Are there separate admin or local accounts?
2. Does the subject still hold **eligible** roles to re-activate privilege?
3. Are there **active grants** or admin rights existing directly on targets?
4. Have **administrative sessions** been terminated? Can connections still bypass PAM?
5. Which tokens/credentials issued prior to Leaver remain valid?
6. Are there **SSH keys, certificates, API keys, personal access tokens, database passwords**, or secrets the person previously knew?
7. Are there **service accounts** the person managed or had permission to read credentials for?
8. Do applications/partners/cloud tenants have local permissions unsynchronized via SCIM?
9. Has **readback** of effective permissions and owner-assigned exceptions been completed?

**Disabling the IdP is one step, not complete proof of revocation.** If targets accept offline JWTs or have local admins unlinked from the IdP, access paths may persist.

### 17.3. Previously Known Credentials Must Be Risk-Assessed

A departing administrator may have checked out root passwords or kept copies of private keys. Simply removing vault view permissions does not invalidate old copies. Depending on risk and policy, **rotate credentials at targets, revoke keys/certificates, transfer owners, and verify no access paths remain**.

Do not blindly rotate every secret and cause production outages; **inventory dependencies and plan safe changes**, while prioritizing high-impact or potentially exposed credentials.

### 17.4. Engagement Leaver Does Not Necessarily Delete Identity

A contractor holds two contracts, A and B, where A ends first. If `database.admin@A` loses justification while `report.read@B` remains valid, remove **A's privileges**, retain B's properly scoped permissions if policy permits, and ensure B's active account cannot call A's APIs/DBs.

## 18. Service Accounts and Privileged Workloads

Not all privileged access involves a logged-in human. **Workload identities/service accounts** can run jobs, manage infrastructure, deploy apps, sign artifacts, or call APIs via OAuth Client Credentials.

| Characteristic | Human privileged access | Workload privileged access |
|---|---|---|
| Subject | Verified user/contractor | Workload/service principal with its own ID |
| Authenticator | Appropriate MFA/passkey/credential | Managed identity, key, certificate, client auth |
| Approval | Request/manager/role owner | Technical owner/change workflow |
| Purpose | Specific operational task | Defined system task |
| Limits | Target, action, TTL, session | Scope/audience, environment, deployment, TTL |
| Audit | Who, which session, which ticket | Which workload, which deployment, which owner |
| Lifecycle | Joiner–Mover–Leaver | Provision–rotate–retire and transfer owner on staff changes |

### 18.1. Do Not Use Employee Passwords for Jobs

A job with `client_id=deploy-prod` must not use a DevOps engineer's password to log in like a human. Issue an **independent workload identity** with least privilege, owner, and controlled credential management.

### 18.2. Service Principal Privileges Can Be Very Large

A service principal with tenant-wide IAM role modification rights creates an attack path equivalent to a human admin. When inventorying, do not skip **non-human identities** just because they lack a human login screen.

### 18.3. When the Owner Leaves

Workloads may still need to run. Before changing owners/credentials:

1. Verify which systems the workload still serves and obtain authorized ownership transfer.
2. Review existing permissions, secrets known by the former owner, and dependencies.
3. Transfer owner, restrict unjustified permissions, and rotate/revoke per risk.
4. Test production jobs after changes and record audit logs.
5. If the workload is retired, deprovision it and verify targets.

**Do not equate “the service account creator left” with “the service account must be deleted immediately”**; nor leave machine accounts **permanently ownerless**.

## 19. Break-Glass: Emergency Privilege

**Break-glass access** is an access path designed for **emergencies** when normal mechanisms are unavailable or cannot meet recovery time, such as a severe IdP/PAM outage.

Break-glass may be a specially protected account or procedure. It requires:

- **Explicitly defined usage scenarios**, not a convenience bypass around normal workflow.
- **Protected and periodically tested credentials/authenticators**, accessible when normal systems fail.
- **Restricted subjects, targets, and actions** as practically feasible.
- **Independent logging/alerting** and fallback recording if primary logging fails.
- **Approval or post-incident review** per emergency policy.
- **Revocation/rotation and review after use**.
- **Controlled drills** to avoid discovering expired break-glass credentials during a real outage.

### 19.1. Break-Glass vs. Uncontrolled Standing Admin

An emergency account may need to exist beforehand for availability, but it **must not be used as an everyday personal account**. If users rely on break-glass to skip approval waits, the organization undermines privileged access governance.

### 19.2. Do Not Create Arbitrary “Master Bypasses”

A client-supplied header or config variable like `X-Emergency: true` **does not prove an emergency**. Special functionality requires designed authentication, scope, logging, and workflow — never turn infrastructure failures into `PERMIT_ALL`.

## 20. Indirect Privilege Escalation Paths to Inventory

A system can suffer privilege expansion even without anyone logging in directly as `root`. Examples:

| Initial Permission | Potential Impact Path | Governance Question |
|---|---|---|
| Edit IdP group membership | Add self to admin role | Are SoD, role owner, and audit checked? |
| Edit CI/CD workflow | Alter logic running with production credentials | Are pipelines protected and independently reviewed? |
| Read signing keys/token secrets | Forge or impact authentication | Who has access and how is rotation handled? |
| Manage secret vault | Access credentials of other services | Are secret scopes and owners clear? |
| Edit cloud IAM policy | Open permissions for own workload/user | Are approvals, permission boundaries, and audits enforced? |
| Manage K8s RBAC/secrets | Control workloads and extract credentials | Are cluster/namespace policies tight enough? |
| Change backup retention | Reduce recovery capability | Is there SoD with production admin and monitoring? |
| Manage SSO app registration | Alter client redirects/trust/credentials | Are change control and scope limits enforced? |

**Lesson:** “No direct admin permission” **does not prove** a subject cannot cause admin-level impact. Evaluations must calculate **blast radius and indirect privileges** across the architecture.

## 21. Data Model of a Privileged Request

A request needs enough information to decide, execute, and audit. Illustrative example:

~~~json
{
  "requestId": "PRV-2026-0892",
  "subject": {
    "kind": "HUMAN",
    "canonicalId": "P-2048",
    "tenantId": "company-vn",
    "accountStatus": "ACTIVE",
    "engagementStatus": "ACTIVE"
  },
  "requestedAccess": {
    "action": "service.restart",
    "resourceId": "payment-worker-prod-1",
    "environment": "production",
    "role": "service_maintainer",
    "validForMinutes": 30
  },
  "justification": {
    "changeId": "CHG-9812",
    "reason": "Approved maintenance"
  },
  "controls": {
    "requiresStepUp": true,
    "requiresApproval": true,
    "requiresManagedSession": true
  },
  "approval": {
    "status": "PENDING",
    "approverRole": "production-service-owner"
  }
}
~~~

**This is an educational schema example, not a standard API.** Fields `accountStatus` and `engagementStatus` must come from **authoritative sources**; clients cannot supply `ACTIVE` to obtain access. Similarly, `approval.status=PENDING` must not be treated as granted access.

### 21.1. Minimum Metadata for a Grant

Once approved, a grant should record:

- Canonical subject ID and account/target mapping.
- Permitted resource/environment/tenant.
- Specific action/role and expiration.
- Approval basis, approver, risk/SoD outcome.
- Authentication assurance level and device/session conditions.
- Target provisioning mechanism, grant/session IDs.
- Expiration/revocation timestamp and **readback** result.
- Correlation ID linking request, activation, session, revocation, and audit.

There is no need to store **plaintext passwords, OTPs, private keys, or raw tokens** to prove these milestones.

## 22. Risks and Threats to Privileged Access

| Threat | Manifestation | Mitigation |
|---|---|---|
| **Credential theft/phishing** | Admin password or token exposed | Phishing-resistant MFA, credential management, session protection |
| **Standing privilege abuse** | Admin permissions persist unnecessarily | JIT, TTL, certification, and role reduction |
| **Privilege escalation** | Subject grants itself more permissions | SoD, admin policy restrictions, audit |
| **Shared privileged account** | Cannot distinguish who acted | Individual identity, session binding, PAM |
| **Unmanaged SSH/API key** | Key remains usable after Leaver | Inventory, rotation/revocation, TTL |
| **Indirect access** | Modify pipeline or secrets to impact production | Privilege chain analysis, change review |
| **Session hijacking** | Use session/token after user logs out | Session protection, timeout, token lifecycle |
| **Ownerless service account** | High-privilege workload never reviewed | Owner, purpose, rotation, and lifecycle |
| **Cross-tenant privilege** | Admin A operates on tenant B | Tenant-bound grants and API authorization |
| **SoD conflict** | Same person creates, approves, and deletes audit | Independent approval, role separation |
| **Privilege creep after Mover** | Old group still retains admin permissions | Recompute desired vs. effective, readback |
| **Incomplete Leaver** | IdP disabled while local root/secrets remain alive | Multi-target deprovisioning, session/token checks |
| **PAM bypass** | Operator connects directly to target outside broker | Network policy and target enforcement |
| **Break-glass misuse** | Using emergency rights for routine work | Usage restrictions, alerts, and post-use review |
| **Audit tampering** | Someone has permission to delete their own trace | Independent log protection, SoD, and retention |

### 22.1. Prioritizing Controls by Impact

A long list of permissions does not necessarily equal the highest risk. Consider:

- **Privilege impact:** Can it alter critical systems or other users' permissions?
- **Blast radius:** How many tenants/applications can one credential affect?
- **Reachability:** From which environments/methods can the privilege be used?
- **Persistence:** How long do grants/sessions/keys survive?
- **Detectability:** Is the actor recorded and are anomalies detected?
- **Recoverability:** If abused, can systems be recovered and investigated?
- **Business necessity:** Is the permission truly needed for assigned duties?

This helps prioritize **reducing high-impact privileges**, not just reducing the count of accounts labeled admin.

## 23. Defining “Successful Privilege Revocation”

A `removeRole` operation returning **HTTP 200** only proves the target API accepted/processed the request per its contract; it does not guarantee all access paths are blocked.

### 23.1. Effective Access Paths May Include

~~~text
Human / Workload identity
  ├─ IdP account + eligible role
  ├─ Active JIT grant
  ├─ Cloud / directory / DB role
  ├─ Local administrator account
  ├─ Session in PAM, bastion, or target
  ├─ SSH key, certificate, password, API key
  ├─ Refresh/access token, PAT, cloud session
  ├─ Nested group, direct ACL, policy exception
  └─ Ability to modify CI/CD, role policy, or secrets
~~~

### 23.2. Types of Evidence to Distinguish

| Evidence | Demonstrates | Does Not Automatically Demonstrate |
|---|---|---|
| **IAM desired state** | Whether permission should stay or go | Whether target has applied it |
| **PIM role removal** | Eligibility/activation changed | That sessions or local roles definitely ended |
| **IdP disable** | New IdP logins may be blocked | That old tokens/API keys/local logins stopped |
| **PAM session termination** | PAM-managed sessions stopped | Direct SSH paths bypassing PAM |
| **Secret rotation** | Old credential changed at target if successful | That no other credentials remain |
| **SCIM/API response** | Provisioning/deprovisioning call received response | That effective permissions across all resources are right |
| **Target readback** | Actual role/ACL/state on target | That unobservable tokens/sessions were handled |
| **Authorized negative test** | Request is denied within test scope | That no other bypass paths exist |

**Conclusion:** For sensitive permissions, **define completion criteria and end-to-end evidence**, rather than merely counting revoke requests sent.

## 24. Auditing and Monitoring Privileged Access

An audit system must explain **who was granted access, why, when it was used, on which resource, and when it was revoked**.

### 24.1. Events Worth Recording

| Event | Required Data | Avoid |
|---|---|---|
| Privileged request | Subject, role/action, scope, reason, TTL | Passwords, private keys |
| Approval/denial | Approver, SoD, policy version, decision | Unrelated personal data |
| Activation | Grant ID, timestamp, scope, assurance level | Raw tokens |
| Credential checkout | Actor, target, session/reference | Raw secrets |
| Session start/end | Actor, resource, timestamp, outcome | Unnecessary sensitive content |
| Privileged action | Action, resource, outcome, correlation ID | Copying full business data |
| Expiry/revocation | Timestamp, reason, target outcome | Claiming completion before readback |
| JML change | Identity, engagement, effective time, owner | Full HR records |
| Policy/group change | Who changed, before/after, approval source | Credentials and secret data |
| Incident/break-glass | Emergency reason, user, post-use review | Skipping logs “because it was urgent” |

### 24.2. Audit Record Example

~~~json
{
  "eventType": "PRIVILEGE_ACTIVATION",
  "time": "2026-12-05T20:00:00+07:00",
  "actorId": "P-2048",
  "subjectId": "P-2048",
  "target": "payment-worker-prod-1",
  "actionScope": ["service.restart"],
  "environment": "production",
  "grantId": "GRANT-883",
  "requestId": "PRV-2026-0892",
  "approvalRef": "CHG-9812",
  "policyVersion": "privileged-service-v5",
  "expiresAt": "2026-12-05T20:30:00+07:00",
  "result": "ACTIVATED",
  "correlationId": "CORR-107"
}
~~~

This example contains no real credentials and **does not prove the grant has been revoked**; expiration/revocation requires its **own event and readback**. With delegation, auditing also needs to distinguish the **acting actor** from the **represented subject**.

### 24.3. Monitoring Metrics

- **Standing high-risk privileges:** Number of privileged grants existing permanently without current need.
- **JIT adoption / time-to-expire:** Percentage of admin actions via TTL-bounded grants and duration privileges remain open.
- **Approval traceability:** Percentage of grants with policy-compliant requests, owners, and approvals.
- **Privileged MFA coverage:** Adoption rate of strong authentication across actual admin paths.
- **Privileged session coverage:** Share of access with logging/brokering when required.
- **Unowned privileged accounts:** High-privilege accounts lacking an identity/service owner.
- **Stale eligibility after Mover:** Old eligible roles still activatable contrary to policy.
- **Leaver residual access:** Credentials, tokens, sessions, or roles remaining valid after revocation milestone.
- **Time to verified revoke:** From event to target confirming permission is gone.
- **Break-glass use and review:** Emergency uses and post-use review status.
- **SoD violations:** Permission conflicts or invalid approvers.
- **Credential exposure/rotation findings:** Secrets showing exposure, lacking owners, or overdue for policy rotation.

**Do not optimize “activation success” by skipping approvals or widening permissions.** Effectiveness must be measured jointly by **legitimate operational capability and ability to prevent/revoke improper privilege**.

## 25. Practical Scenario A: Residual Admin Role After Mover

**Context:** Binh transfers from Platform Operations to Data Analytics. HR updated the new role and IAM removed the `platform-operators` group. However, Binh remains in the **eligible** set to activate `cloud-admin@production` in PIM. During an incident, Binh could request activation despite no longer having operational duties.

**Problem:** Mover updated only **one group** while missing **privileged eligibility**. If approval relies on stale policy, the account can re-acquire privilege.

**Remediation:**

1. Confirm Mover event and new duty scope.
2. Recompute **desired eligibility** and active grants per new role.
3. Remove unjustified eligibility in PIM and related roles/cloud groups.
4. Check **direct grants**, issued sessions, and tokens.
5. Test that Binh cannot activate `cloud-admin@production` once no longer eligible.
6. Retain readback from PIM and target, along with audit events.

**Lesson:** Revoking **active roles** while leaving **re-activation capability** still creates residual access.

## 26. Practical Scenario B: Leaver Who Knew a Shared Password

**Context:** An administrator leaves the company. The company disables their SSO account, but a legacy database system uses the `db_maint_shared` account whose password the administrator previously checked out from the vault.

**Risk:** Disabling SSO does not invalidate a known password. If the shared account still accepts connections, the former employee retains an access path if network and other controls permit.

**Remediation:**

1. Inventory legacy accounts, people who may have known credentials, and active targets.
2. Assess urgency based on data sensitivity and external reachability.
3. Rotate the password **on the target database**, updating the vault and dependent apps via a safe procedure.
4. Restrict/terminate sessions using old credentials per target capability.
5. Check network/bastion and non-PAM access paths.
6. Consider migrating to **individually named accounts, short-lived credentials, or traceable administration**.
7. Read back that the old credential no longer works and record audit logs.

**Lesson:** A vault cannot revoke a secret **that has left the vault** if the target system still trusts that secret.

## 27. Practical Scenario C: Overprivileged Service Principal

**Context:** A pipeline only needs to deploy one service to staging, yet its service principal holds administrative permissions over the entire production cloud subscription. Multiple team members have permission to edit the pipeline.

**Risk:** Pipeline edit access creates an **indirect privileged path**. Exposed credentials or code changes can affect far more systems than intended.

**Remediation:**

- Verify workload ID, owner, and who can edit the pipeline.
- Migrate credentials to workload federation/managed identity where supported.
- Restrict the role to **staging resources** and required deployment actions.
- Separate staging/production policies and protect production releases.
- Enforce review/approval for sensitive pipeline changes.
- Rotate/revoke old production credentials after verified migration.
- Test that the workload cannot act outside permitted audiences/resources.

**Lesson:** **Privileged principals** can be workloads, and anyone able to **control the workload** must be included in the threat model.

## 28. Practical Scenario D: Break-Glass Used Instead of Normal Process

**Context:** Operations regularly uses emergency accounts to skip JIT requests, claiming tickets are too slow. The account has broad permissions and sparse logging.

**Analysis:** This is no longer genuine break-glass. Frequent exceptions show the **normal workflow has problems**, but the fix is not maintaining uncontrolled privilege.

**What Should Be Done?**

1. Classify which scenarios are true emergencies vs. scheduled operations.
2. Improve JIT workflows, predefined scopes, or automated approvals where risk permits.
3. Restrict who/which devices can use break-glass and enforce alerts.
4. Test availability of emergency credentials on schedule.
5. Periodically review every emergency session; address misuse.
6. Rotate/revoke secrets and check residual privileges after use.

## 29. Practical Scenario E: JIT Expires While Session Continues Operating

**Context:** Khanh is granted `database_admin` for 30 minutes. At 21:00, PIM reports the activation expired, yet a database session opened at 20:40 continues allowing admin operations until 22:00.

**Problem:** **Grant TTL does not necessarily equal the TTL of sessions or tokens trusted by the target.** If policy requires privileges to end at 21:00, revocation is incomplete.

**Remediation:**

1. Define policy for elevated sessions upon grant expiration.
2. Check whether target/session re-evaluates permissions per operation or only at login.
3. Enforce session limits or termination upon expiration per supported mechanisms.
4. Evaluate issued tokens/credentials; do not rely solely on PIM status.
5. Run negative tests post-expiry and save evidence.
6. Update architecture/runbooks if immediate revocation cannot be guaranteed.

**Lesson:** JIT only truly limits the risk window when **the ability to exercise privilege** is also bounded and verifiable.

## 30. Self-Check Questions

**Question 1.** An employee has no `admin` role but can edit a CI/CD pipeline running under a production service account. Should they be treated as having privileged capability?

**Hint:** They may hold **indirect privileged access**; evaluate the pipeline's actual permissions and blast radius.

**Question 2.** A user logs in with SSO and strong MFA. Is that sufficient to delete a production database?

**Hint:** No. Authorization requires task justification, role/grant, target, scope, JIT/approval, and additional conditions.

**Question 3.** What is the difference between JIT and just-enough access?

**Hint:** JIT limits **time**; just-enough limits **actions and scope**. Both should be combined where appropriate.

**Question 4.** PIM reports a role expired, yet an admin session remains open on the target. Can it be considered revoked?

**Hint:** No, if the session can still exercise privileges contrary to policy. Effective readback at the target is required.

**Question 5.** An engineer transfers departments. Besides admin groups, what must be checked?

**Hint:** Eligible/active grants, local roles, direct ACLs, tokens, sessions, SSH/API keys, and related service accounts.

**Question 6.** Why should engineers not log in using a shared `root` account?

**Hint:** Poor attribution, credentials can be copied, hard to revoke individually; use named identities and controlled management.

**Question 7.** When a service principal's administrator leaves the company, should the production principal be deleted immediately?

**Hint:** Not automatically. Assess the workload and dependencies, transfer ownership, review/rotate credentials, reduce permissions, and test functionality.

**Question 8.** Should break-glass always disable all logging for speed?

**Hint:** No. Emergency usability is needed **alongside** auditing and post-use review via independent/secure paths.

**Question 9.** Old tokens still call APIs after Leaver despite IdP disabling. Why?

**Hint:** The API may trust offline-issued tokens; a revocation strategy or current-state check is required as needed.

**Question 10.** Can an administrator of tenant A operate on tenant B if their role name is `admin`?

**Hint:** Not automatically. Scope and resource tenant must be checked at the PEP/API.

**Question 11.** The vault removed password checkout permission for a Leaver. Is the old password definitely invalid?

**Hint:** Not yet. If they know a copy and the target has not rotated it, the old credential may still be valid.

**Question 12.** Does “revoke request sent” equal “no longer has permissions”?

**Hint:** No. Check target state, sessions/tokens, ACLs, credentials, and verification evidence.

## 31. Checklist for Identifying and Controlling Privileged Access

- [ ] **Proper definition:** Is privileged access classified by actual impact rather than role name alone?
- [ ] **Inventory:** Is there an inventory of privileged identities, accounts, roles, credentials, sessions, workloads, and owners?
- [ ] **Mapping:** Are admin/local/cloud accounts accurately mapped to canonical identities or workload IDs?
- [ ] **Least privilege:** Are permissions scoped by action, resource, tenant, and environment?
- [ ] **Standing privilege:** Have unjustified permanent privileges been reduced, considering JIT/JEA?
- [ ] **Eligibility:** Are activatable rights governed separately from active grants with expiry/review?
- [ ] **Approval/SoD:** Are business justification, approvers, and conflict checks aligned with risk?
- [ ] **Authentication:** Are strong MFA, step-up, and device/session conditions enforced on privileged paths?
- [ ] **Credential:** Are passwords/keys/certificates/secrets protected with owners, rotation, and revocation capability?
- [ ] **PAM/PIM:** Are vault, activation, broker/session, and policy not confused as a single control?
- [ ] **PEP/API:** Do all privileged actions enforce backend authorization, including batch/automation paths?
- [ ] **Tenant/resource:** Are permissions not expanded simply due to an `admin` role name or valid token?
- [ ] **Indirect privilege:** Are permissions to modify groups, pipelines, secrets, and policies treated as privileged paths?
- [ ] **Joiner:** Avoid cloning predecessor rights; are accounts/eligible roles tied to the right person, duties, and start date?
- [ ] **Mover:** Are obsolete eligible and active grants, local roles, sessions/tokens, and direct grants removed?
- [ ] **Leaver:** Disabling accounts is only one step; are credentials, roles, sessions, tokens, and target residual rights revoked?
- [ ] **Workload:** Do service accounts have technical owners, scopes, credential lifecycles, and owner-departure plans?
- [ ] **Break-glass:** Is there an emergency procedure with availability testing, alerts, post-use review, and post-use revocation?
- [ ] **Audit:** Are requests, approvals, actors, scopes, activations, actions, revocations, and correlation IDs logged?
- [ ] **Privacy:** Are plaintext passwords, secrets, raw tokens, or excessive session recording contents excluded?
- [ ] **Readback:** Is there evidence effective rights are blocked after TTL/Mover/Leaver rather than trusting API responses alone?
- [ ] **Monitoring:** Are metrics tracked for standing privilege, stale roles, JIT, SoD, ownerless accounts, and residual access?
- [ ] **Exception:** Do all exceptions have an owner, justification, expiration, compensating controls, and closure schedule?
- [ ] **Governance:** Are roles, policies, and privileged access periodically reviewed against JML changes and risk?

## 32. Conclusion

**Privileged access is access capable of high impact on systems, data, other principals, or security mechanisms themselves.** It can exist as **roles, direct grants, accounts, credentials, administrative sessions, or indirect permissions via automation/workloads**, not merely an account named `admin`.

Effective governance starts with **identifying principals and blast radius**, then applying **least privilege, SoD, MFA, scope limits, JIT/just-enough access, credential protection, session management, and auditing**. **IAM/IGA, IdP/SSO, PAM/PIM, SCIM, and RBAC/ABAC** must work together without replacing each other's responsibilities.

For **Joiner**, grant only justified privilege; for **Mover**, remove even the ability to re-activate obsolete permissions; for **Leaver**, verify accounts, roles, sessions, tokens, secrets, and target permissions. **The final result must be verified effective access**, not merely a successful revoke request. That is how identity lifecycle management **grants the right access, reduces abuse risk, and prevents residual access**.
