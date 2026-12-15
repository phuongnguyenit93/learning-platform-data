# Privileged Access Management (PAM): Controlling Special Permissions in the IAM Identity Lifecycle

An operations engineer has a valid SSO account to read system dashboards. When an incident occurs, the engineer needs production administrative access for 30 minutes to fix a configuration. If the enterprise pre-grants permanent Administrator rights, a compromised account or an employee who has changed roles can continue wielding overly broad permissions. If it only enables MFA without bounding scope, duration, and session logging, the enterprise still struggles to answer: **who executed which command, under which privilege, on which system, during which window, and has that privilege been revoked yet?**

**Privileged Access Management (PAM)** is the set of policies, processes, and technologies to **discover, grant, protect, monitor, and revoke privileged access** to systems, data, accounts, and workloads. PAM focuses on operations capable of altering security posture or causing major impact: identity administration, policy changes, server operations, secret access, cloud configuration edits, data deletion, or managing other accounts.

This lesson belongs to the **Privileged access** chapter of the **Identity Lifecycle** module in **Identity and Access Management (IAM)**. It connects PAM with **Joiner–Mover–Leaver (JML)**: verifying privilege recipients, granting least privilege, updating or removing privileges on role transfers, and blocking access after leaving the organization. PAM also integrates with **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reconciliation** to reduce **residual access**.

> **Core principle:** Administrative privileges must have a **verified principal, legitimate purpose, specific scope, expiration, appropriate authentication level, monitoring, and revocation evidence**. Managing privilege does not mean merely storing root passwords in a vault.

## 1. What Is PAM and What Does It Protect?

**PAM** governs **privileged access**: the capability to perform sensitive actions on a system or resource set. This may be granted via dedicated accounts, roles, groups, credentials, sessions, or delegation mechanisms.

Examples of privileges:

- Creating, disabling, or granting Administrator rights to accounts.
- Changing Identity Provider (IdP), SSO, MFA, or Conditional Access configurations.
- Managing domain accounts, directories, and privileged groups.
- Accessing servers with root/Administrator or equivalent rights.
- Reading secrets, private keys, certificates, or tokens that can open broad access.
- Modifying cloud IAM policies or granting permissions to other principals.
- Deploying or modifying production services, or accessing sensitive databases.
- Viewing highly sensitive data beyond normal job needs.
- Administering PAM systems, vaults, logs, and recovery infrastructure.

Not every account named `admin` holds identical privileges; check **effective permissions** on real resources. Conversely, an account not named admin can still be dangerous if permitted to mint tokens, alter admin groups, edit pipelines, read vaults, or grant itself permissions.

### 1.1. Why Are Privileged Accounts High-Risk Targets?

A standard account might read only the user's own data. A privileged principal can:

- Create or modify other accounts.
- Alter logging or monitoring systems.
- Access data across multiple tenants.
- Create persistent credentials and hidden access paths.
- Modify policies to expand its own permissions.
- Disrupt systems or cause data loss.

Therefore, **compromising a privileged principal** typically has a much larger blast radius than compromising a least-privileged user.

### 1.2. How PAM Differs From Authentication, Authorization, and Provisioning

| Activity | Question | Role in PAM |
|---|---|---|
| **Identity proofing** | Is this truly the declared person/workload? | Binds privileged accounts to accountable identities. |
| **Authentication** | Has the accessor proven their identity? | IdP, MFA, passkeys, workload credentials. |
| **Authorization** | Which actions on which resources may the identity perform? | RBAC/ABAC, role scope, policies, approvals. |
| **Provisioning** | How are accounts, roles, and credentials created/updated/removed? | PAM, IAM/IGA, SCIM/APIs/connectors, and targets. |
| **Privileged session control** | How are admin sessions opened, monitored, and terminated? | Proxy/broker, session recording, command controls if supported. |
| **Audit/reconciliation** | Do privileges and sessions actually still exist? | Readback from PAM/targets and independent evidence. |

**MFA is an authentication layer, not all of PAM.** An MFA-protected admin account can still be overprivileged, operate in the wrong scope, or survive after Leaver.

## 2. Classification of Privileged Subjects

### 2.1. Privileged Human Accounts

A person may use:

1. **Everyday work account:** email, chat, business apps.
2. **Dedicated administrative account:** accessing production systems or directories.
3. **Temporary elevation on one identity:** activating an eligible role for a short duration.
4. **Rescue/emergency account:** used only under break-glass procedures.

Separating standard and administrative accounts reduces the risk of misusing privileges in daily operations. However, separating accounts **does not replace MFA, policies, network isolation, session controls, and readback**.

### 2.2. Shared and Built-In Accounts

Examples: `root`, local Administrator accounts, or operational accounts shared by multiple people through PAM.

Risks:

- Hard to attribute actions when multiple people know the same password.
- Credentials may have been copied outside the vault.
- Permission changes in the IdP do not automatically revoke known passwords.
- Commands may run over direct SSH/RDP bypassing the broker.

PAM can **check out secrets**, **inject credentials invisibly to users**, or **broker sessions** to tie operators to individual identities, depending on the product. If users still know and retain shared passwords, attribution and revocation via PAM locking alone are limited.

### 2.3. Non-Human Privileged Identities

Includes:

- Service accounts running applications or agents.
- CI/CD deployment principals.
- Cloud service principals/workload identities.
- Kubernetes service accounts with sensitive rights.
- Database integration users.
- Admin bots, automation jobs, backup accounts.
- API clients permitted to modify IAM or secrets.

These principals may not use human SSO interfaces. They require appropriate **workload identity, trust, credential lifecycle, owner, and API permission** models.

### 2.4. Classification by Impact and Scope

| Type | Example | Primary Hazard |
|---|---|---|
| Identity administrator | Administers IdP/IAM/Directory. | Grants permissions to others, alters authentication. |
| Infrastructure administrator | Root/Administrator on servers. | System control, data access, persistence. |
| Cloud administrator | Edits cloud IAM roles/policies. | Escalation, cross-account impact. |
| Database administrator | Administers DBs and backups. | Bulk data view/edit, audit alteration. |
| Secrets administrator | Administers vaults/keys. | Exposed credentials granting access to other systems. |
| Application administrator | Manages tenants, app roles. | Local permission changes outside IAM. |
| Workload deployment principal | Pipeline/CD identity. | Alters code/artifacts, changes production. |
| Emergency principal | Break-glass. | High privilege during reduced normal controls. |

**Prioritize classification by actual capability, not merely role name.** A `read-only` role can remain sensitive if permitted to read all data or read secrets.

## 3. Core Concepts: Standing Privilege, JIT, JEA, and PIM

### 3.1. Standing Privilege

**Standing privilege** is special permission existing continuously without requiring activation per session or task.

Its advantage is immediate availability; its risks include:

- Compromised accounts can exercise privilege at any time.
- Old roles go unremoved after Mover.
- Hard to distinguish legitimate business need from out-of-duty actions.
- Difficult to time-bound and trace per use.

Not every standing privilege is strictly forbidden. Some systems require continuous principals for operations; however, risk mitigations, scope, and dedicated lifecycles must be evaluated.

### 3.2. Just-in-Time (JIT) Privileged Access

**JIT** grants or activates privilege **when legitimately needed** and **automatically terminates per conditions/duration**. It can operate via role activation, temporary group membership, short-lived credentials, or brokered sessions.

Example:

```text
ACTIVE Engineer
  -> Requests production-read-only permission
  -> Checks eligible role + ticket + MFA + policy
  -> Approval if needed
  -> Activates permission for 30 minutes on exact project
  -> Session controlled
  -> Expires / revoked
  -> Readback + audit
```

**JIT does not mean access stops immediately if target components retain old sessions/tokens.** Verify expiry at enforcement points and handle surviving sessions/credentials.

### 3.3. Just Enough Administration (JEA)

**JEA** or the **just enough privilege** principle restricts **the exact necessary operations** instead of granting full Administrator.

Examples:

- Allowed to restart one service, not edit IAM policies.
- Allowed to read production logs, not download the entire database.
- Allowed to deploy one app in a specific namespace, not administer the whole cluster.
- Allowed to reset one account via Helpdesk workflow, not receive Global Admin.

JIT solves **when privilege is granted**; JEA solves **what privilege may do**. Both should be combined.

### 3.4. PAM and Privileged Identity Management (PIM)

In some ecosystems, **PIM** focuses on managing **privileged roles, eligible/active conditions, activation, approval, and duration**; **PAM** is broader, potentially covering vaults, credentials, sessions, and privileged operations.

However, product names and feature sets vary by vendor. When designing, list **actual capabilities** rather than inferring from PAM or PIM labels.

### 3.5. Eligible vs. Active

| State | Meaning | Key Test |
|---|---|---|
| **Not assigned** | Not eligible to receive role. | Cannot self-activate. |
| **Eligible** | Permitted to request activation per policy. | Holds no active privilege until activated. |
| **Activation pending** | Waiting for approval or conditions. | Must not open rights before approval. |
| **Active** | Privilege effective within scope and duration. | Can operate only within scope. |
| **Expired** | Active grant duration elapsed. | Enforcement point rejects sensitive actions. |
| **Revoked** | Revoked early or on schedule. | Sessions/tokens cannot continue beyond policy. |

When an employee undergoes Mover/Leaver, IAM must check both **active roles and eligible roles**, not just currently active ones.

## 4. Components of a PAM Architecture

A PAM architecture may include:

- **Identity source / IdP:** identifies and authenticates administrators.
- **PAM policy engine:** validates access requests, scope, duration, approval, and risk.
- **Privileged account inventory/discovery:** finds sensitive accounts and credentials.
- **Credential vault/secrets manager:** stores and manages secrets with tight access controls.
- **Credential rotation service:** changes credentials on targets and updates managed copies.
- **Session broker/proxy:** connects to targets via authorized sessions.
- **Session monitoring/recording:** records behaviors and events within approved scope.
- **Target connector:** interacts with servers, databases, directories, cloud IAM, SaaS.
- **PAM audit/log:** logs requests, approvals, activations, executions, rotations, and outcomes.
- **IAM/IGA, SIEM, incident response:** connects to lifecycle, reviews, and investigations.

Not every deployment needs the same product for all components. Specialized systems may manage privileges via cloud IAM and short-lived credentials without “password checkout.”

### 4.1. Overall Diagram

```mermaid
flowchart LR
    HR["HRIS / Contractor registry"] --> IAM["IAM / IGA<br/>Joiner–Mover–Leaver"]
    IAM --> IDP["IdP / SSO + MFA"]
    IAM --> PAM["PAM policy / workflow"]
    U["Employee / Admin"] --> IDP
    IDP --> PAM
    PAM --> VAULT["Vault + Credential rotation"]
    PAM --> BROKER["Session broker / JIT activation"]
    VAULT --> TARGET["Server / DB / SaaS / Cloud / Directory"]
    BROKER --> TARGET
    PAM --> AUD["Audit / SIEM / Reconciliation"]
    TARGET --> AUD
    IAM --> AUD
```

The diagram describes **logical responsibilities**; not all network connections must traverse the vault and broker. Identify **non-PAM access paths** and control bypasses appropriately.

### 4.2. Propagating Decisions to Enforcement Points

PAM policy may decide `ALLOW` to activate a role, but the target must **genuinely receive and enforce** the new role. There are two distinct concerns:

1. **Control plane:** PAM/IAM decides and governs permissions.
2. **Data plane:** hosts, databases, APIs, SaaS, or cloud platforms permit/deny operations.

If the control plane reports revoked while the data plane still accepts old tokens/sessions, the organization still has residual access.

## 5. Discovering and Inventorying Privileged Access

The first step is not locking passwords away, but **knowing which special permissions exist**.

### 5.1. Subjects to Inventory

- Human admin accounts, secondary accounts, and local administrators.
- Built-in/shared/default privileged accounts.
- Directory/IdP groups carrying admin rights, including nested groups.
- Cloud root or tenant/org administrators, roles, policies.
- SaaS application admins and directly assigned permissions.
- Database, backup, monitoring, hypervisor/virtualization admins.
- CI/CD runners, service principals, and deployment credentials.
- SSH keys, API keys, secrets, certificates, and long-lived tokens.
- Break-glass identities.
- Delegated privileges, eligible roles, and permissions capable of **self-elevation**.

### 5.2. Sample Privileged Access Inventory

```json
{
  "principalId": "admin-person-1045",
  "principalType": "HUMAN_ADMIN",
  "linkedIdentityId": "person-1045",
  "targetSystem": "production-cluster-a",
  "resourceScope": "namespace-finance",
  "privilege": "deploy-release",
  "assignmentType": "JIT_ELIGIBLE",
  "ownerTeam": "platform-operations",
  "reviewState": "CURRENT",
  "sourceOfGrant": "iam-approved-role",
  "observedAt": "2026-12-01T09:00:00+07:00"
}
```

Completely fictional data. Real inventories should include **source, effectiveAt, expiry, approval, direct/indirect rights, credential state, and readback capability** per business requirements.

### 5.3. Privilege Paths and Indirect Elevation

An identity without a Global Admin role may still:

- Add itself to an administrative group.
- Edit another role's policy.
- Create or issue secrets for a stronger account.
- Manage deployment pipelines running with high privileges.
- Alter token issuers or lists of trusted principals.

Therefore, inventories should analyze **privilege escalation paths**, not merely list roles named `Administrator`. This involves analyzing permissions and dependencies, requiring care regarding data-source completeness.

### 5.4. Onboarding Into PAM

A target account onboarded into PAM should have:

1. Clear purpose and owner.
2. Risk level classification.
3. Supported credential/session types.
4. Requester authentication flow.
5. Grant/revocation rules.
6. Rotation mechanism and post-rotation verification.
7. Session monitoring if applicable.
8. Evidence that non-PAM bypass paths are restricted or documented exceptions.
9. Resilience testing during PAM outages.

**“The account is in the vault” does not mean every admin session goes through PAM.**

## 6. Governing Admin Identities and Linking With IAM

### 6.1. Binding Admin Accounts to Accountable Humans

A person may have:

```text
HR/IAM Identity:
  person-1045

Normal account:
  lan.nguyen@example.invalid

Privileged account:
  adm-lan-nguyen

PAM/JIT grants:
  prod-read-only, eligible
  finance-deploy, active 30 minutes
```

The goal is managing **one identity lifecycle** spanning multiple accounts and rights, rather than treating `adm-lan-nguyen` as an entirely independent person.

Linking must use stable IDs and verified sources; do not rely solely on mutable display names or emails.

### 6.2. Why Attribution Matters

If 10 engineers know the `root` password, server logs can only record `root`. It is impossible to conclude who executed an action without additional evidence.

A safer model:

- Each engineer authenticates with a personal identity at PAM.
- PAM grants access or brokers sessions with correlation IDs.
- Target accounts are managed and secrets remain hidden where feasible.
- Sessions/command results are logged per policy, tied to the requester.
- Credentials rotate as needed to diminish old copies.

However, **session recording does not guarantee absolute non-repudiation**; you must protect log integrity, bypass paths, timestamps, and access to the logging system.

### 6.3. Separating User and Administrative Environments

Some organizations use dedicated admin devices or environments (e.g., privileged workstations) to lower phishing and malware risks during admin sessions.

Policies may require:

- Phishing-resistant MFA for privileged principals.
- Managed devices meeting baseline compliance.
- Permitted networks/access channels.
- Never using admin sessions for routine email/web browsing.
- No arbitrary copying of sensitive data via clipboard/file transfer.
- Separating production and staging environments.

These are **risk-based compensating controls**; do not trust a client-asserted `managedDevice=true` flag.

## 7. Credential Vaults and Managing Privileged Secrets

### 7.1. What Problem Does a Vault Solve?

A **privileged credential vault** stores and controls access to secrets—such as admin passwords, SSH private keys, database credentials, or API credentials supported by the product.

Goals:

- Reduce secrets sitting in files, chats, scripts, or multiple people's memories.
- Check who retrieves secrets and for what purpose.
- Limit direct plaintext exposure to users when possible.
- Manage credential rotation and versioning.
- Audit checkouts, injections, revocations, and changes.
- Protect vault backups, recovery, and resilience.

**A vault does not guarantee a secret was never copied earlier.** If exposed, handle via rotation/revocation and verify target status.

### 7.2. Password Checkout vs. Password Injection

| Mechanism | Characteristics | Risks/Controls |
|---|---|---|
| **Checkout** | User permitted to retrieve/view secret per policy. | Can be copied; requires limits, rotation, and audit. |
| **Injection** | PAM fills secret into session without showing value to user. | Reduces direct exposure yet does not stop all in-session actions. |
| **Session proxy/broker** | User accesses target through broker. | Limits bypasses, protects sessions and logs. |
| **Dynamic credentials** | Creates short-lived credentials for a specific purpose. | Needs TTL, revocation, cleanup, and scope limits. |
| **Federated role/session** | Uses identity federation for temporary rights instead of static passwords. | Needs audience, session policy, and post-expiry blocking. |

In many modern architectures, **short-lived credentials or workload federation** fit better than static passwords, though PAM governance is still needed for sensitive permissions.

### 7.3. Rotation and Verification

A valid rotation flow:

1. Identify targets, credentials, and dependent workloads.
2. Verify authorization to rotate the credential per policy.
3. Generate new credential via a secure mechanism.
4. Update target via supported interface.
5. Sync credential to vault or consumers via safe strategy.
6. **Verify the new credential works** within valid scope.
7. **Invalidate the old credential** per approved cutover plan and window.
8. Log audit and monitor login errors/disruptions.
9. On failure, execute controlled rollback or recovery without leaking secrets into logs.

Do not declare rotation complete merely because the vault updated a value. Perform **scoped readback/test access** and confirm old secrets are invalid when policy requires.

### 7.4. Differences Between Passwords, SSH Keys, and API Tokens

- **Password:** rotation usually updates the value on the target account.
- **SSH key:** may need removing old public keys from authorized principals/hosts or rotating certificates; not just swapping the private key in the vault.
- **API key:** must revoke/disable the old key at the issuer and update consumers.
- **OAuth access token:** may expire automatically or require introspection/revocation; not identical to password rotation.
- **Certificate/private key:** needs re-issuance, trust/deployment updates, revocation where feasible, and chain/caching handling.
- **Cloud workload identity:** can use short-lived tokens, role bindings, and issuer trust instead of static secrets.

Every credential must be classified by **scope, consumers, TTL, revocation method, and coverage**.

## 8. On-Demand Privileged Access Workflows

A JIT workflow may include:

1. User authenticated via IdP/SSO.
2. User requests **role, target, scope, duration, and justification**.
3. PAM verifies identity/lifecycle state is ACTIVE.
4. PAM checks **eligible role**, ticket, device, risk, and conditions.
5. Requires **step-up MFA** or approval when policy demands.
6. Checks **SoD** and ensures no self-approval.
7. PAM activates permissions or issues temporary credential/session.
8. User operates through a controlled channel.
9. Upon expiration, PAM revokes/expires rights and handles sessions/credentials appropriately.
10. Readback target and retain audit/evidence.

### 8.1. Sequence Diagram

```mermaid
sequenceDiagram
    participant U as Engineer
    participant IDP as IdP / MFA
    participant PAM as PAM / Policy
    participant APPROVER as Approver
    participant TARGET as Target / Cloud IAM
    participant AUDIT as Audit

    U->>IDP: Authenticate identity
    IDP-->>U: Verified session
    U->>PAM: Request JIT(role, scope, TTL, reason)
    PAM->>PAM: Check ACTIVE, eligible, SoD, risk
    PAM->>APPROVER: Request approval if needed
    APPROVER-->>PAM: Authorized decision
    PAM->>IDP: Require step-up if policy demands
    IDP-->>PAM: Evidence meeting assurance
    PAM->>TARGET: Activate temporary grant/credential
    TARGET-->>PAM: Enforcement result
    PAM-->>U: Permit properly scoped session
    U->>TARGET: Admin operations within duration
    PAM->>TARGET: Revoke/expire on timeout
    TARGET-->>PAM: Readback effective permissions
    PAM->>AUDIT: Approval + session + revocation evidence
```

Approval/step-up order may vary by product; the goal is **no active privilege before mandatory conditions are met**.

### 8.2. Conceptual JIT Request

```json
{
  "requestId": "pam-req-20261201-017",
  "subjectId": "person-1045",
  "target": "production-cluster-a",
  "role": "namespace-release-operator",
  "scope": "namespace-finance",
  "requestedMinutes": 30,
  "reason": "Approved maintenance task",
  "changeTicket": "CHG-042",
  "requestedAt": "2026-12-01T09:00:00+07:00"
}
```

Fictional data. Never turn self-reported `requestedMinutes` into actual access if it exceeds policy limits. PAM must enforce **policy maximum TTL**, approval, and resource scope.

### 8.3. Eligible Roles Do Not Self-Activate

A principal may be eligible to request a permission yet **must not use it** until PAM verifies all conditions.

Pseudocode example:

```text
PERMIT privilegedActivation if:
  subject.lifecycleState == ACTIVE
  AND subject eligibleFor requestedRole
  AND role.scope contains requestedTarget
  AND requestedTTL <= policy.maxTTL
  AND requiredApproval.valid == true
  AND session.assurance satisfies policy
  AND SoD is not violated
```

**A PERMIT activation result does not authorize every action on the target.** Once granted, the target must still enforce authorization with actual scope and duration.

## 9. Least Privilege, RBAC, ABAC, and Resource Scope

### 9.1. RBAC for Special Privileges

A role may specify:

```text
role: production-observer
  - deployments.read
  - logs.read

role: namespace-release-operator
  - deployments.read
  - deployments.update
  - rollouts.restart

role: cluster-security-admin
  - iam.policy.manage
  - cluster.security.configure
```

Permission sets are **examples**, not product roles. Grant the **least-privileged role meeting the task** and restrict by namespace/project/tenant.

### 9.2. Context-Bounded ABAC

Privilege policies may evaluate:

- Subject ACTIVE and tied to the right owner/team.
- Requested action and sensitivity level.
- Target belonging to the right tenant/project/environment.
- Verified device/network posture or risk level.
- Valid remaining JIT duration.
- Approval and change ticket matching target.
- Session with sufficiently fresh MFA.
- Incident mode or authorized exceptions.

Example:

```text
ALLOW production.deploy when:
  subject.ACTIVE
  AND activeJitRole == namespace-release-operator
  AND target.namespace == activeGrant.namespace
  AND activeGrant.expiresAt > trustedClock.now()
  AND session.mfaFreshness satisfies policy
  AND changeApproval.authorizedFor(target, action)
```

All attributes must come from **trusted sources**; never trust client-supplied `X-Role: admin` or `isEmergency=true`.

### 9.3. Permission Scope and Deny-by-Default

| Request Example | Effective Privilege | Expected Outcome |
|---|---|---|
| Restart service in Finance namespace. | JIT role only in Finance namespace, valid. | ALLOW if conditions met. |
| Edit cluster-wide policy. | Only has namespace release role. | DENY. |
| Operate in tenant B. | Grant issued only for tenant A. | DENY. |
| Use unactivated eligible role. | No active privilege. | DENY. |
| Use privilege after expiry. | Grant expired. | DENY per policy. |
| Add self to admin group. | Lacks group admin rights. | DENY and log appropriate audit. |

**Successful login does not replace resource-level authorization checks.**

## 10. Approval, Separation of Duties, and Recertification

### 10.1. Approval Must Be Meaningful

A PAM approval must identify:

- Who is requesting?
- Which role/action is granted?
- On which target/resource?
- For how long?
- Which reason and ticket?
- Who is authorized to approve?
- Any conflicts with existing permissions?
- When does approval expire or get canceled?

Generic approvals like “make user admin” are insufficient when policy only allows an incident-response session on one specific resource.

### 10.2. Separation of Duties (SoD)

**SoD** prevents one person from proposing, approving, and executing sensitive operations where policy mandates separation.

Example:

```text
DENY approvePrivilegedAccess when:
  approver.subjectId == request.requester.subjectId

DENY payment.approve when:
  subject.id == payment.createdBy
```

Approval authority must be checked at decision time. If a manager or approver has undergone Mover/Leaver, workflows must not route approvals to someone lacking current authority.

### 10.3. Access Review and Attestation

PAM should support periodic and event-driven reviews:

- Who is **eligible** for high roles?
- Who holds **standing privileges** and why?
- Are unused accounts still holding permissions?
- Are service principals lacking owners?
- Do stale permissions survive after Mover/Leaver?
- Have break-glass exceptions outlived their deadlines?
- Are roles/credentials provisioned via non-PAM paths?

**Clicking “Approve” on a review does not automatically remove old permissions.** Findings require remediation and readback on enforcement systems.

## 11. Privileged Session Management

### 11.1. Session Broker/Proxy

PAM can mediate opening administrative sessions over SSH, RDP, database consoles, web administration, or other protocols depending on the product.

Benefits:

- Verifies user prior to the session.
- Enforces target, duration, and action-type bounds.
- Avoids exposing passwords directly where feasible.
- Binds session ID to request/approval.
- Monitors or logs necessary events.
- Terminates sessions upon revocation or when policies detect risk conditions.

However, a broker **cannot automatically prevent** users from connecting directly if network/local credentials still allow it. Design preferred admin paths and restrict bypasses.

### 11.2. Session Recording Is Not the Whole Audit

A system may record:

- Connect/disconnect timestamps.
- Authenticated identity and target account.
- Target resource/host.
- Ticket/approval/JIT role.
- Commands or events per supported protocol.
- Video/session recording if supported by policy and product.
- Risky operation detections.
- Termination cause and revocation outcome.

**Not all actions are visible in session recordings**: end-to-end encrypted protocols, connections outside the broker, API tokens created inside sessions, and actions via secondary jobs may evade coverage.

### 11.3. Privacy and Limits on Session Recording

Admin session recordings may contain:

- Personal information.
- Secrets/tokens displayed in terminals.
- Customer data or commands containing passwords.
- Sensitive business data.

Policies must govern **purpose, viewing permissions, retention, encryption, masking, investigative access, and approvals**. Never treat recordings as suitable long-term storage for raw secrets.

### 11.4. Session Termination and Enforcement of Revocation

When JIT expires:

1. PAM updates active grant status.
2. Target role or credential is revoked per supported interfaces.
3. Broker disconnects sessions where appropriate.
4. Standalone session/API tokens are handled per practical capability.
5. Readback verifies access is genuinely blocked.
6. Audit records the final timestamp when target denied access.

Do not report “all permissions revoked” solely because PAM marked a request `EXPIRED` while tokens at the target remain usable.

## 12. Preventing Paths That Bypass PAM

PAM only controls paths that are integrated or blocked via additional measures.

### 12.1. Common Bypass Paths

- Direct SSH/RDP using still-known accounts/credentials.
- Unrotated local administrator passwords.
- Self-created API keys or tokens outside the vault.
- Unsynchronized direct roles/permissions in SaaS.
- Cloud console logins under another identity.
- Sessions surviving even though the broker closed the request.
- Overprivileged service principals.
- Nested groups continuing to grant privilege.
- Uninventoried break-glass accounts.
- Permissions to edit IAM policies or self-grant privileges.

### 12.2. Controls

- Restrict administrative network paths to approved channels/bastions.
- Rotate or eliminate unnecessary static credentials.
- Separate standard accounts and administrative accounts.
- Inventory all roles/direct grants/groups/credentials at targets.
- Enforce policies directly at cloud/API/resources.
- Monitor privileged activity outside PAM.
- Inspect sessions/tokens post-revocation.
- Review service identities and privilege escalation paths.

**PAM evidence does not replace effective access evidence at the target.**

## 13. Integrating PAM With IdP, SSO, and MFA

### 13.1. IdP Authenticates the Requester

An administrator may log into PAM using SAML or OIDC:

1. User opens PAM portal.
2. PAM/SP/RP redirects to registered IdP.
3. IdP authenticates per policy.
4. PAM validates assertion/ID Token, issuer/audience/time, and account linking.
5. PAM identifies identity and eligible roles.
6. For sensitive actions, PAM requires MFA/step-up and approval per policy.
7. PAM grants appropriately scoped permissions or sessions.

**SSO only authenticates**; it does not prove the user is authorized for production admin. PAM must check current role, JIT, identity state, and request details.

### 13.2. Verifying the Subject Source

For example, linking keys in OIDC are typically **`(iss, sub)`** paired with tenant scope; in SAML, configured issuer + persistent subject identifier may be used.

Do not link admin rights solely by email because emails can change or be reused. In multi-tenant applications, issuer and tenant must be verified properly.

### 13.3. MFA and Authentication Freshness

A policy may require:

- Risk-appropriate MFA when logging into PAM.
- Step-up to activate Global Admin.
- Fresh authentication within a short window prior to special actions.
- Compliant administrative devices.
- Rejecting self-asserted `mfa=true` in requests.

SAML AuthnContext or OIDC `acr`/`amr`/`auth_time` can assist policies if IdP and PAM **share consistent semantics and validation**.

Completed MFA **does not replace permissions and approvals**. A user with full MFA who is not eligible must still be denied role activation.

## 14. PAM, SCIM, and Account Provisioning

**SCIM** helps sync objects like Users/Groups to targets if supported by the product. SCIM or APIs/connectors can be used to:

- Create secondary admin accounts after approved Joiner.
- Update attributes and groups on Mover.
- Disable/deprovision accounts on Leaver.
- Sync eligible groups/roles if target supports.
- Reconcile user/group lists.

However, SCIM **is not a universal JIT session protocol** and does not implicitly wipe all roles/tokens/secrets at targets.

### 14.1. Distinguishing Governance Layers

| Layer | Example | What Not to Assume |
|---|---|---|
| Identity | Employee ACTIVE/TERMINATED in HRIS/IAM. | Target updated roles. |
| Directory/IdP | Admin group removed. | SaaS direct grants removed. |
| SCIM/connector | User `active=false` succeeded. | Sessions/API tokens invalidated. |
| PAM | JIT request expired. | Target session closed. |
| Target IAM | Role assignment removed. | Copied credentials unusable. |
| Resource server | API DENIES old action. | All paths outside check scope are clean. |

### 14.2. Provisioning and Privileged Access Approval

Pre-provisioning an account does not mean immediate usage rights:

- Account may exist for enrollment.
- Role may exist only in eligible state.
- JIT activation requires policy and approval.
- PAM still needs to verify the operator is a valid identity.
- Leaver accounts must not be restored by an old late-arriving SCIM event.

## 15. PAM in Joiner–Mover–Leaver

PAM must track **identity, account, entitlement, credential, and session lifecycles**, not merely maintain a password table.

### 15.1. Joiner — Granting Privilege From a Minimal Baseline

When a new engineer joins:

1. HRIS or HR source verifies identity and start date.
2. IAM creates standard account, IdP entry, and MFA methods.
3. PAM inventories/determines potentially needed roles per job.
4. Sensitive permissions are granted as **eligible** or secondary admin accounts per policy; never auto-grant active Global Admin.
5. Training, approval, and SoD are checked upon request.
6. Administrative rights are scoped to exact target/scope and duration.
7. Audit logs who approved, why, which rights, and post-grant checks.

**Before the effective time**, having an account in the directory or IdP does not authorize exercising privilege.

### 15.2. Mover — Revoking Old Rights Before Privilege Creep

An engineer transfers from Database team to Platform team:

- HRIS updates team/manager/position.
- IAM/IGA computes new **desired privileged entitlements**.
- PAM removes obsolete eligible/active roles.
- Shared credentials may require rotation if previously known.
- New Platform permissions are granted per policy and approval.
- Old sessions, direct grants, and API tokens must be evaluated.
- Target readback proves old Database permissions are gone.
- SoD is re-evaluated if old + new roles ever overlapped conflictually.

Do not treat adding Platform roles as completing Mover while Database roles remain active or eligible.

### 15.3. Leaver — Blocking All Personal Privilege Paths

When Leaver becomes effective:

1. Receive authoritative event and cutoff timestamp.
2. IdP blocks new authentications per policy.
3. PAM revokes eligible roles, active grants, and pending approvals.
4. Terminate or invalidate PAM-controlled sessions where appropriate.
5. Remove admin accounts/roles/groups/direct grants at targets.
6. Revoke personal credentials, API keys, SSH keys, tokens, local logins.
7. Rotate **shared secrets the departing person may have known** per risk evaluation.
8. Transfer owners of still-valid service accounts/workloads/resources.
9. Perform readback across cloud/SaaS/directory/servers and unobservable paths.
10. Record closure evidence, findings, and owner-assigned exceptions.

If IdP is disabled while a cloud/API access token remains valid, Leaver **has not proven complete privilege closure**.

### 15.4. JML Matrix

| Event | PAM Desired State | Must Verify at Target |
|---|---|---|
| Joiner | Minimal eligible after proofing/approval. | No active privilege before effective date. |
| Mover | Remove old eligible/active; grant scoped new. | Old roles and sessions no longer permit forbidden actions. |
| Leaver | Revoke personal privileges, accounts, credentials. | Admin paths DENIED; no secret/token reuse. |
| Contractor expiry | Sponsor/approval invalid. | No privilege remaining after contract end. |
| Rehire | Recompute rights and proofing per policy. | Do not auto-restore historical grants. |
| Service decommission | Remove workload privilege when duty ends. | Roles/secrets/service accounts properly revoked. |

### 15.5. Handling Late, Duplicate, and Out-of-Order Events

An IAM pipeline might receive:

```text
Version 50: engineer ACTIVE, team=database
Version 51: engineer ACTIVE, team=platform
Version 52: engineer TERMINATED
```

If version 51 arrives after version 52 and the connector unconditionally “opens Platform role,” the system could **re-grant privilege to a Leaver**.

Verify:

- Stable subject ID and authoritative source.
- Explicit semantics for version/effectiveAt.
- Idempotency for duplicate events.
- Never re-activating permissions from stale events.
- Readback of target state.
- Reconciliation mechanisms when targets or connectors fail.

## 16. Service Accounts, Workloads, and Machine Identities in PAM

### 16.1. Why Machine PAM Differs From Human PAM

A deployment pipeline may need continuous event-driven production permissions via CI/CD; one cannot copy-paste “human clicks MFA every job run.”

Instead:

- Authenticate workloads via trusted platform-supported mechanisms.
- Use short-lived credentials with issuer/audience binding where feasible.
- Restrict roles by project/namespace/service.
- Maintain owner teams and service catalogs.
- Audit jobs/runs, workload principals, and targets.
- Rotate/revoke credentials and roles upon workload retirement.
- Periodically review high-privilege service identities.

### 16.2. Workload Policy Example

```text
ALLOW deployment.apply when:
  subject.type == WORKLOAD
  AND subject.workloadId == invoice-cd
  AND subject.environment == production
  AND token.issuer in trustedSet
  AND token.audience == deployment-api
  AND resource.namespace == finance
  AND subject has deployment.apply permission in scope
  AND workload.lifecycleState == ACTIVE
```

The `subject.workloadId` value must be verified from workload identity, never trusting arbitrary caller headers/JSON.

### 16.3. CI/CD and Secrets

Special risks:

- Static secrets in source code or build logs.
- Build agents holding overly broad IAM policy edit or vault read permissions.
- Developers able to edit pipelines to run as privileged identities.
- Production tokens used in staging.
- Repos or runners changing owners without removing old rights.
- Credentials copied into artifacts or caches.

Tests must confirm **those permitted to edit pipelines cannot inadvertently elevate deployment roles**, and job credentials restrict audience, scope, TTL, and environment.

### 16.4. Human Owner Leaver, Workload Still Valid

If the engineer who created a service principal leaves:

1. Revoke the **human's** permissions on vaults, source repositories, and cloud.
2. Confirm the workload is still running and identify the new owner team.
3. Assess credentials the person accessed; rotate when needed.
4. Keep the service account if the workload is valid; do not delete merely on HRIS Leaver.
5. Add approvals/reviews for the new owner.
6. Remove machine privileges when the **workload is decommissioned** via a dedicated process.

Human identity lifecycles and **workload lifecycles** are related yet distinct.

## 17. PAM Across Cloud, Kubernetes, Databases, and SaaS

### 17.1. Cloud IAM

Clouds typically feature roles/policies, permission boundaries, resource-based policies, short-lived credentials, and federation. PAM should evaluate:

- Root accounts and emergency protection controls.
- Rights to modify IAM policies, trust relationships, and secrets.
- Roles across accounts/subscriptions/projects.
- Indirect privileges via ability to create new principals.
- Session/role activation TTLs and revocation policies.
- Cloud audit logs and readback of effective permissions.

**Do not check only direct role assignments:** permissions can originate from groups, organization policies, trusts, delegated rights, and platform-specific settings.

### 17.2. Kubernetes

A cluster may contain:

- User/group RBAC from IdP.
- Kubernetes ServiceAccounts and RoleBinding/ClusterRoleBinding.
- Admission controls and namespace policies.
- Workload secrets and tokens.
- CI/CD principals permitted to deploy or edit RBAC.

PAM must check **namespace vs. cluster-wide scope**, who can edit RoleBindings, token minting/reading capability, and escalation paths. Avoid granting `cluster-admin` to every engineer simply to fix deployment errors.

### 17.3. Databases

Database admins can:

- Manage users/roles.
- Read/modify large tables.
- Alter backups, replication, or auditing.
- Create credentials and grant other permissions.

PAM solutions may include session brokers, password rotation, temporary roles, statement logging, and data access policies. However, **having DB auditing does not prove all data access was blocked**, especially if accounts have access outside the broker.

### 17.4. SaaS Administrators

Many SaaS apps have **internal admin roles** distinct from IdP groups. On Leaver:

- Block new SSO logins.
- Deprovision accounts via SCIM/API when supported.
- Remove direct roles and delegated access.
- Revoke app sessions, refresh tokens, and API keys where capable.
- Read back admin assignments directly from the SaaS.
- Handle break-glass/local admin accounts.

If a SaaS supports only **manual role changes**, PAM/IGA needs owners and remediation evidence; do not conclude completion from an IdP change alone.

## 18. Break-Glass and Emergency Access

**Break-glass** is a mechanism to use special privileges in emergencies when normal authentication or approval flows are unavailable, such as a major IdP outage.

Goal: **prevent locking the organization out of recovery** while avoiding creating an ungoverned “backdoor.”

### 18.1. Minimum Requirements

- Approved list of emergency principals/accounts.
- Credential protection policies and reasonably independent recovery options.
- Bounded scope and purpose, used only under defined emergency conditions.
- Control over who can activate; use dual control or appropriate approval where possible.
- Near-real-time audit/alerts to independent parties.
- Rotate/reseal credentials after use when needed.
- Post-incident review confirming special privileges did not remain open outside process.
- **Approved drills** ensuring recovery works when IdP/PAM fails.

### 18.2. Avoid Creating a PAM Single Point of Failure

If all rescue accounts can only be unlocked via the very IdP that is down, recovery fails. Design must consider **availability, backup, escrow, recovery, and abuse controls**.

There is no universal break-glass model across all products. On platforms supporting emergency accounts, protection, MFA, monitoring, and testing depend on product guidance as well as risk policy.

### 18.3. Emergency vs. Bypass

| Scenario | Valid? | Conditions |
|---|---|---|
| Break-glass during an approved incident. | Possible. | Identity/owner, trigger, audit, bounds, and review. |
| Developer sets `isEmergency=true` in HTTP header. | No. | Never trust caller-asserted data to bypass authorization. |
| Using root account for daily work. | Usually inappropriate. | Review and replace with least-privileged roles. |
| Skipping logging when using emergency accounts. | High risk. | Requires telemetry/compensating controls per design. |
| Reusing old secret after a drill. | Depends on policy; assess. | Rotate/verify and re-seal appropriately. |

## 19. Common PAM Risk Scenarios

| Risk | Mechanism | Control/Verification |
|---|---|---|
| **Standing Global Admin** | Overly broad and always ready. | JIT/JEA, scope, review, and readback. |
| **Credential disclosure** | Password/API key copied outside vault. | Rotation/revocation, secret scanning, and audit. |
| **Session bypass** | User connects directly without broker. | Network restrictions, target audits, inventory bypasses. |
| **Privilege escalation path** | User edits role/pipeline to self-elevate. | Effective privilege analysis, SoD, and policy enforcement. |
| **Expired activation still active** | JIT expires while target token stays usable. | Revoke sessions/tokens, TTL, and resource testing. |
| **Stale Mover role** | Old role stays eligible or direct grant remains. | JML change processing and reconciliation. |
| **Leaver admin remains** | IdP locked while local/SaaS admin survives. | Multi-target deprovisioning + readback. |
| **Shared secret exposure** | Departed user still knows shared password. | Rotate shared secret when risk requires. |
| **Unowned service principal** | Principal lacks owner or clear workload. | Service catalog, reviews, and decommission workflows. |
| **Overbroad vault access** | Reader sees all secrets. | Per-secret RBAC/ABAC, separation of duties. |
| **Log tampering** | Admin has permission to delete/edit audit. | Independent log authorization, integrity protection. |
| **Break-glass abuse** | Emergency account used out of bounds. | Dual control where feasible, monitoring, and review. |
| **Cross-tenant grant** | Tenant A role used on B. | Tenant-aware policies and target tests. |
| **Insecure failover** | PAM/IdP failure drops authorization. | Controlled recovery, never fail-open by default. |

## 20. PAM Auditing and Evidence

### 20.1. Events to Record

- Privileged accounts/roles discovered, onboarded, or changing owners.
- User logins to PAM and step-up outcomes.
- JIT requests, roles, targets, scopes, durations, reasons/tickets.
- Approvers, timestamps, policy versions, and SoD results.
- Credential checkouts/injections, rotations/revocations.
- Sessions opened/terminated, target accounts, and connection paths.
- Key events or recording references per policy.
- Expirations, early revocations, and readback results.
- Break-glass activations and reviews.
- Mover/Leaver deprovisioning, exceptions, and remediations.

### 20.2. Sample Audit Record

```json
{
  "eventType": "PRIVILEGED_ACCESS_ACTIVATION",
  "requestId": "pam-req-20261201-017",
  "subjectId": "person-1045",
  "privilegedAccountRef": "admin-person-1045",
  "targetSystem": "production-cluster-a",
  "scope": "namespace-finance",
  "role": "namespace-release-operator",
  "activationStart": "2026-12-01T09:00:00+07:00",
  "activationExpires": "2026-12-01T09:30:00+07:00",
  "policyId": "prod-jit-access",
  "policyVersion": "v7",
  "approvalRef": "approval-421",
  "sessionRef": "pam-session-9001",
  "result": "ACTIVATED"
}
```

Example contains no secrets. Logs **must not** contain passwords, private keys, recovery codes, raw ID/access tokens, session cookies, or unprotected sensitive session payloads.

### 20.3. Protecting Audit Integrity and Authorization

- Separate PAM administration permissions from audit edit/delete permissions.
- Synchronize clocks to correlate event sequences.
- Apply retention and storage controls per requirements.
- Restrict who can view recordings and HR details.
- Monitor log gaps or log forwarding failures.
- Prevent privileged users from deleting evidence of their own activities.
- When exporting logs, minimize PII/secrets and retain correlation IDs.

Recording a privileged session can prove activity inside that channel, yet **does not prove no activity occurred outside the channel**.

## 21. KPIs, SLOs, and Measuring PAM Effectiveness

| Metric | What It Measures | Meaning |
|---|---|---|
| **Privileged account coverage** | Share of privileged principals inventoried/owned. | Governance coverage. |
| **Standing privilege ratio** | Share of special privileges always active. | Opportunity to reduce permanent privileges. |
| **JIT activation coverage** | Share of eligible tasks using JIT. | Adoption of just-in-time grants. |
| **Privilege activation duration** | How long privileges actually remain active. | Alignment with task need. |
| **Expired active grants** | Overdue grants still accepted by targets. | Indicator of residual access. |
| **Secret rotation compliance** | Credentials rotated per policy and verified. | Not just vault password change counts. |
| **Session attribution coverage** | Share of sessions linked to clear human/workload owners. | Investigation readiness. |
| **Privileged Leaver revocation latency** | From Leaver effective time until target denies. | Post-departure residual risk. |
| **Mover privilege drift** | Old roles still active/eligible after Mover. | Privilege creep. |
| **Unowned privileged identities** | Service/admin accounts lacking valid owners. | Accountability and lifecycle gaps. |
| **Break-glass usage/review** | Activations, reasons, and post-reviews. | Detects off-purpose emergency use. |
| **PAM bypass detections** | Admin activity outside controlled channels. | Enforcement scope and threat detection. |
| **Unknown coverage** | Targets/sessions/credentials whose status cannot be read. | Prevents concluding beyond observability. |

**Percentage of passwords in a vault does not fully reflect PAM maturity.** Measure revocation, bypass paths, fresh secrets, active grants, and effective privileges.

## 22. Testing PAM: From Policy to Effective Access

### 22.1. Test Layers

| Layer | Contents |
|---|---|
| **Policy unit test** | Eligible, scope, TTL, MFA, approval, SoD, break-glass. |
| **Connector integration** | Create/remove grants, rotate secrets, and readback. |
| **Identity lifecycle E2E** | Joiner/Mover/Leaver, secondary accounts, target privileges. |
| **Session test** | Open/terminate/timeout, broker, reconnect, auditing. |
| **Security negative test** | Wrong tenant, expired role, Leaver account, bypass, forged context. |
| **Resilience test** | IdP/PAM/vault outage, approved break-glass recovery. |
| **Reconciliation test** | Desired-vs-actual, direct roles, and indirect permissions. |
| **Operational test** | Key/password rotation, logging, alerts, and cleanup. |

### 22.2. Essential PAM Matrix

| ID | Scenario | Expected |
|---|---|---|
| `PAM-01` | ACTIVE user, eligible in scope, valid approval/MFA. | JIT grant activated with exact TTL. |
| `PAM-02` | Ineligible user. | DENY activation. |
| `PAM-03` | Request targets out-of-scope resource. | DENY. |
| `PAM-04` | User self-approves request. | DENY if SoD requires independence. |
| `PAM-05` | Session lacks step-up when policy requires. | Do not activate or force step-up. |
| `PAM-06` | Grant expires while old session remains open. | Block per revocation/expiry policy; log finding if privilege remains. |
| `PAM-07` | Mover still holds old eligible role. | Role revoked and read back. |
| `PAM-08` | Leaver still holds direct admin role in SaaS. | Detected, remediated, and verified DENY. |
| `PAM-09` | Secret rotated in vault yet target accepts old secret. | Test FAILS; rotation incomplete. |
| `PAM-10` | User connects directly with credentials outside broker. | Bypass blocked or detected as designed. |
| `PAM-11` | Staging workload uses credentials on production. | DENY. |
| `PAM-12` | API token has wrong audience or tenant. | DENY. |
| `PAM-13` | Break-glass activated per sandbox procedure. | Privilege active, audited/alerted, and closed per plan. |
| `PAM-14` | Old Mover event arrives after Leaver. | Do not re-activate role. |
| `PAM-15` | PAM cannot read target due to connector error. | UNKNOWN/exception, never report false completion. |
| `PAM-16` | Shared account lacks full attribution. | Report coverage gap and remediate. |
| `PAM-17` | Approval expired or ticket mismatches target. | DENY. |
| `PAM-18` | Production role granted via nested group outside PAM. | Detect and handle out-of-policy effective privilege. |

**Negative tests PASS only if improper access is blocked.** A test checking only that the PAM portal shows `REVOKED` is insufficient if the resource still accepts sessions/tokens.

### 22.3. TTL Boundary Scenarios

If a JIT grant is valid for:

```text
validFrom <= trustedClock.now() < expiresAt
```

Test **before, right at, and after expiry**, along with clock skew/caching per policy. Avoid relying on wall-clock real time in unit tests; use mock clocks or fixtures where supported.

### 22.4. Testing Rotation in a Sandbox

A rotation test scenario:

1. Create a test account/secret and record old value in an isolated environment.
2. PAM rotates credential per policy.
3. Verify authorized client connects with the new credential.
4. Verify old credential **is rejected by the target** after the cutover window.
5. Check audit logs and dependent consumers.
6. Clean up test secrets and accounts.

Never use real production credentials for destructive testing without approval, rollback, and outage mitigation plans.

## 23. End-to-End Walkthrough: Engineer Transfers Teams and Later Leaves

### 23.1. Context

The company operates:

- IdP/SSO managing user authentication.
- IAM/IGA receiving events from HRIS.
- PAM managing JIT roles and production sessions.
- Cloud IAM and databases holding separate roles.
- CI/CD using service principals to deploy.

Engineer **Mai** previously belonged to the Database team with eligible role `db-maintainer`. After Mover to Platform, Mai only needs namespace-scoped deployment rights. Sometime later, Mai undergoes Leaver.

### 23.2. Before Mover

```yaml
subjectId: person-mai
lifecycleState: ACTIVE
team: database
privilegedAssignments:
  - role: db-maintainer
    state: ELIGIBLE
    target: production-db
  - role: db-readonly
    state: ACTIVE
    target: reporting-db
    expiresAt: "2026-12-01T10:00:00+07:00"
```

YAML data is only an illustrative model.

### 23.3. Mover Occurs

HRIS updates team to Platform:

```json
{
  "eventId": "mover-2026-091",
  "subjectId": "person-mai",
  "sourceVersion": 91,
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "oldTeam": "database",
  "newTeam": "platform"
}
```

IAM must:

1. Remove obsolete Database eligible roles.
2. Handle any open active DB sessions per risk level.
3. Check direct grants/secrets issued outside PAM.
4. Compute new Platform permissions with new scope/approval.
5. Never auto-grant Global Admin.
6. Read back PAM and target; test that old Database actions DENY.
7. Retain evidence of application time and any exceptions.

**Adding Platform roles while leaving Database eligible is privilege creep**, even if no Database session is currently open.

### 23.4. Leaver Occurs

When Mai becomes a Leaver:

- IdP locks new authentication.
- PAM revokes all Mai's eligible/active roles and pending approvals.
- PAM-managed sessions are terminated per policy.
- Database/cloud/SaaS admin assignments are read back and blocked.
- Shared credentials Mai knew are evaluated for rotation.
- API tokens, SSH keys, and local admins outside PAM are reviewed.
- Deployment service principals may remain valid for workloads, yet team ownership must be handed over if Mai was previously accountable.
- IAM logs findings if targets cannot verify sessions/tokens.

### 23.5. Expected vs. Observed Table

| Item | Desired After Leaver | If Observed Differs |
|---|---|---|
| IdP human account | No new logins per policy. | Investigate account lifecycle. |
| PAM eligible roles | No personal eligible roles left. | Revoke roles/update policies. |
| PAM active grants | No active privileges left. | Revoke and inspect targets. |
| DB/cloud admin direct grants | None left. | Remediate outside PAM. |
| Old sessions/tokens | No access beyond approved risk. | Block/revoke and report residual access. |
| Shared secrets Mai knew | Handled per risk policy. | Rotate/restrict when at risk. |
| CI/CD service principal | Continues if workload valid and re-owned. | Transfer/rotate; do not rush deletion. |
| Audit/evidence | Correlation and readback exist. | Mark UNKNOWN if lacking visibility. |

## 24. PAM Policy Workflow Patterns and Pseudocode

### 24.1. Illustrative Declarative Policy

```yaml
policyId: prod-jit-access
version: v7
scope:
  environment: production
  allowedRole: namespace-release-operator
subjectRequirements:
  lifecycleState: ACTIVE
  eligibilityRequired: true
  managedDeviceRequired: true
activation:
  approvalRequired: true
  stepUpRequired: true
  maxDurationMinutes: 30
  selfApprovalAllowed: false
session:
  brokerRequired: true
  auditRequired: true
revocation:
  stopNewSessions: true
  terminateBrokeredSessions: true
  targetReadbackRequired: true
onError:
  missingRequiredEvidence: NO_GRANT
```

This is a **pseudoconfig**, not a specific vendor's schema. Capabilities like session termination and target readback depend on the product; if unsupported, define corresponding mitigations/exceptions.

### 24.2. JIT Granting Pseudocode

```text
requestPrivilege(principal, target, role, duration, ticket):
    subject = verifyPrincipalFromTrustedSession(principal)
    require(subject.lifecycleState == ACTIVE)

    entitlement = lookupApprovedEligibility(subject, role, target)
    require(entitlement.exists && entitlement.notExpired)

    policy = loadApprovedPolicy(role, target)
    require(duration <= policy.maxDuration)
    require(scopeAllowed(entitlement, target))
    require(ticketAuthorizedFor(ticket, subject, target))
    require(separationOfDutiesSatisfied(subject, ticket))

    if policy.requiresFreshMFA:
        require(verifiedStepUpSession(subject))

    if policy.requiresApproval:
        require(independentApprovalForExactScope(subject, target, role))

    activation = grantAtTargetWithBoundedExpiry(
        subject, target, role, duration
    )

    require(activation.confirmedByTarget)
    recordAuditWithoutSecrets(activation)
    return activation
```

Explanation:

- Do not use `principal.subjectId` from unauthenticated request bodies.
- Do not trust client-supplied `approval=true`.
- Do not grant permissions if eligibility/approval/target confirmation is incomplete.
- Rollback/remediation is required if target grants access yet audit logging or subsequent steps fail.
- Grants and target readback can be asynchronous; manage `PENDING`, `FAILED`, `UNKNOWN` states rather than reporting false success.

### 24.3. Privilege Expiration Pseudocode

```text
expireActivation(activationId):
    activation = loadActivation(activationId)
    markActivationRevocationInProgress()

    revokeTargetGrant(activation.target, activation.grantRef)
    terminateBrokeredSessionIfSupported(activation.sessionRef)
    revokeOrLimitRelatedTokensWhenSupported()

    actualState = readBackTargetPrivilege(
        activation.target, activation.subjectId
    )

    if actualState confirms NO_EFFECTIVE_PRIVILEGE:
        markClosedWithEvidence()
    else if actualState shows privilege:
        openResidualPrivilegeIncidentOrFinding()
    else:
        markUNKNOWNAndEscalateCoverageGap()
```

This is **conceptual logic**. For credentials/tokens that cannot be revoked immediately, document TTLs/resource-side blocks and approved risk levels.

## 25. Anti-Fail-Open and PAM Operational Design

### 25.1. When PAM/IdP/Vault Fails

Distinguish clearly:

- **Do not issue new privileges** when unable to verify policy/identity.
- **Already open sessions** are governed by session and risk policies; do not falsely promise killing everything when services lose connectivity.
- **Vault unavailable:** operators must not fall back to sharing passwords in chat as standard practice.
- **Break-glass:** controlled recovery, independent of the failing component where possible.
- **Logging unavailable:** policy is needed for sensitive actions; do not arbitrarily drop auditing.
- **Target connector failed:** do not report revocation complete without readback.
- **Directory/SCIM lagging:** do not assume subject stays ACTIVE just because of a stale cache.

### 25.2. Dangerous Operational Mistakes

| Mistake | Consequence |
|---|---|
| PAM marks `EXPIRED` while target holds active role. | Residual access. |
| Connector retries stale event after Leaver. | Can re-grant admin roles. |
| Secret rotated in vault without updating target. | Outage or old secret persists. |
| Vault backup contains old credentials without recovery policy. | Can resurrect secrets or fail recovery. |
| Monitoring only session broker, ignoring API direct grants. | Bypasses go undetected. |
| Admin has permission to edit their own PAM logs. | Erodes audit trustworthiness. |
| Break-glass never drilled. | Unsure if recovery works during emergencies. |
| Service account lacks owner after engineer departs. | Special privileges persist with no accountability. |

## 26. Checklist for Deploying PAM in IAM Identity Lifecycle

1. Is **privileged access** clearly defined by effective permissions, not just account names?
2. Is there an inventory of human admins, shared/built-in accounts, service principals, credentials, and emergency accounts?
3. Does every privileged principal have an **owner, purpose, target, scope, and review date**?
4. Are admin accounts linked to **stable identity IDs** and JML states?
5. Are everyday work accounts separated from privileged accounts per risk policy?
6. Are mechanisms in place to reduce **standing privilege** via JIT/JEA where feasible?
7. Are **eligible** and **active** distinguished and checked after Mover/Leaver?
8. Do privilege requests include **role, target, scope, TTL, justification, and ticket**?
9. Are approvals authoritative, independent when needed, and SoD-checked?
10. Is MFA/step-up verified by IdP/PAM using trustworthy semantics?
11. Are dedicated device/network/risk policies applied to sensitive operations?
12. Does the vault protect secrets, restrict reads, and manage lifecycle rotation?
13. Do exposed or shared credentials have target-side revocation/rotation plans?
14. Are short-lived credentials or appropriate identity federation prioritized for workloads?
15. Does session brokering/recording cover target protocols without **creating the illusion all paths are recorded**?
16. Are controls in place restricting direct SSH/RDP/API outside PAM channels?
17. Are session and token termination/revocation capabilities aligned with risk levels?
18. Are permissions enforced at the **target/resource** rather than trusting PAM state alone?
19. Are roles/admins scoped by **tenant, project, namespace, and environment**?
20. Are **privilege escalation paths** (policy edits, pipelines, trusts) inventoried?
21. Are direct grants/nested groups outside IdP/SCIM reviewed?
22. Does **Joiner** enforce proofing, least privilege, and effective start dates?
23. Does **Mover** remove old eligible/active roles, direct permissions, and related sessions?
24. Does **Leaver** revoke human admins, credentials, JIT, break-glass assignments, and personal tokens?
25. Are shared secrets known by a Leaver evaluated for rotation based on risk?
26. Are still-valid service accounts/workloads transferred to new owners rather than blindly deleted?
27. Are duplicate/late/out-of-order JML events handled to prevent re-activation?
28. Is break-glass designed with reasonable independence, logging, alerting, and recovery?
29. Are logs and session recordings protected from modification by monitored users?
30. Is **privileged revocation latency** measured at targets with SLA alerts?
31. Are expired roles/sessions, cross-tenant attempts, self-approval, credential leaks, and bypasses tested?
32. Is target acceptance of new vs. old secrets verified during rotation testing?
33. Are PAM/IdP outages tested to ensure admin operations do not fail-open?
34. Does reconciliation distinguish **MATCH/MISMATCH/UNKNOWN** by coverage?
35. Are owners, remediation SLAs, and readback evidence maintained for residual privileges?
36. Is completion marked only when **effective permissions are correct**, not simply when workflow returns `SUCCESS`?

## 27. Case Studies

### Case A — Eligible Privilege Remains After Mover

An engineer moves from Database to Platform. The IAM team kills the active database session, yet PAM keeps `db-admin` in the eligible roles list.

**Question:** Why is Mover incomplete?

**Hint:** An eligible role remains a path to activate privilege. Recompute desired entitlements, revoke old eligible roles, check activation policies, and read back at the target.

### Case B — Vault Rotated, Old Password Still Works

The PAM system saves a new password for a shared account. Minutes later, a user still logs into the target successfully using the old credential.

**Question:** Can rotation be marked PASS?

**Hint:** No. Verify rotation applied at the target, handle parallel/exception credentials, and block old passwords per policy; vault state is not final proof.

### Case C — Session Recording Without Knowing Who Acted

Five people know the root password and can SSH directly to the server. PAM only records sessions opened through its gateway.

**Question:** What is the major limitation?

**Hint:** Direct SSH bypasses PAM; auditing covers only a slice. Enforce identity attribution, secret management, bypass restrictions, and target-level monitoring.

### Case D — Leaver Retains API Token

An employee is disabled in the IdP and locked in PAM, yet a previously generated cloud token is still accepted by admin APIs.

**Question:** Which components must be verified?

**Hint:** Cloud API/resource server, token issuer/audience/TTL, revocation policies, direct privileges, and effective access results; do not check only IdP/PAM.

### Case E — Service Account Created by Departed Employee

A production pipeline uses a service principal whose personal owner just left. Operations wants to delete the principal immediately.

**Question:** What must be done first?

**Hint:** Identify the workload/owner team, privilege scope, credential exposure, transfer ownership, and deprovision only when the workload is no longer valid.

### Case F — Break-Glass Entirely Dependent on Failing IdP

An IdP outage prevents all admins and emergency accounts from logging in because PAM only authenticates via that same IdP.

**Question:** What went wrong?

**Hint:** Recovery design shares the same single point of failure. Establish approved break-glass procedures and drill reasonably independent recovery without turning it into an unmonitored backdoor.

### Case G — JIT Expired, Target Role Unremoved

An engineer held an admin role for 15 minutes. PAM shows `EXPIRED`, yet the Kubernetes RoleBinding remains and the API still permits workload edits.

**Question:** What should the completion condition be?

**Hint:** Target readback/authorization must prove permissions are blocked, handle sessions/tokens, and open findings if effective rights remain.

## Conclusion

**Privileged Access Management (PAM)** is a central IAM capability for governing high-impact permissions **from discovery, granting, usage, and monitoring through revocation**. PAM combines **inventory, least privilege, JIT/JEA, strong authentication, approval/SoD, vaults, credential rotation, session controls, and auditing**. Its value lies in curbing standing privileges, binding special rights to accountable identities, enforcing strict scope/time bounds, and verifying target enforcement.

In the **Joiner–Mover–Leaver** model, PAM must track standard accounts, secondary admin accounts, **eligible/active** rights, sessions, tokens, shared secrets, and workload identities. **IdP/SSO** authenticates principals, **SCIM/connectors** sync accounts/groups, **RBAC/ABAC** express privilege conditions, and **PAM alongside target policies** govern activation and enforcement. Only when **auditing/reconciliation** holds resource-level evidence and documents unverified exceptions can an organization reduce **residual access** while preserving safe operations and recovery.
