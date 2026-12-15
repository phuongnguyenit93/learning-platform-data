# Operational Break-Glass: Controlled Emergency Access in IAM

## 1. What Is Break-Glass and What Problem Does It Solve?

In **Identity and Access Management (IAM)**, *break-glass access* is a pre-prepared emergency access mechanism enabling designated personnel to recover or protect systems when routine administrative paths fail. The name evokes breaking glass to reach firefighting equipment: it is an exception mechanism for **clearly defined situations**, paired with constraints and post-use review.

For example, an organization administers infrastructure via an **Identity Provider (IdP)**, **Single Sign-On (SSO)**, **Multi-Factor Authentication (MFA)**, and **Privileged Access Management (PAM)**. During an SSO outage, operators may be unable to sign in to fix the IdP itself or federation settings. If emergency accounts also depend on the broken IdP, that rescue path fails to work. Conversely, pre-creating a full-privilege admin account with a shared password, no time limit, and no monitoring introduces a severe attack vector.

The goal of **operational break-glass** is preserving the ability to recover essential functions **while maintaining identity verification, privilege limits, and an audit trail**. This model directly ties into the **Joiner – Mover – Leaver (JML)** identity lifecycle: designate who may hold emergency access, review upon role changes, and immediately strip access from anyone leaving the organization. It also connects to **IdP, SSO, SCIM, RBAC/ABAC, service accounts, sessions, auditing**, and minimizing **residual access**.

### Learning Objectives

After this lesson, you will be able to:

1. Recognize when break-glass is legitimate and distinguish it from ordinary fallback authentication.
2. Design emergency identities and access channels that do not fail alongside the IdP/SSO/PAM being recovered.
3. Structure workflows for activation, approval, usage, monitoring, reversion, and privilege revocation.
4. Identify controls that must stay intact even during severe incidents.
5. Design drills, operational metrics, and post-incident permission-correctness verification.

## 2. Distinguishing Break-Glass from Other Access Flows

| Flow | Purpose | When Used | Privileges / Duration |
|---|---|---|---|
| **Routine administrative access** | Daily operations and configuration changes | Normal SSO + MFA + PAM / approval | Least privilege, role/task-scoped |
| **Just-in-time (JIT) elevation** | Temporary privilege boost while normal IAM works | Authenticated user identity, approval/policy | Specific scope, short TTL |
| **Fallback authentication** | Prove identity via a backup method or IdP | Primary method/IdP down with valid alternate route | Per published assurance and policy |
| **Break-glass** | Regain control over critical systems during emergencies | Confirmed emergency, dedicated roles/procedures | Strictly limited people, purpose, duration; heightened monitoring |
| **Disaster recovery / failover** | Restore functions and data on standby infrastructure | RTO/RPO and recovery runbooks | May require break-glass privileges to execute |

Break-glass is an **operational capability** spanning identities, authentication methods, access channels, human procedures, auditing, and incident closure. It is **not** merely an admin account stored somewhere else.

### 2.1 Valid Scenarios vs. Invalid Uses

Scenarios that may warrant break-glass:

- IdP/SSO or MFA service outage prevents administrators from using normal login paths to recover them.
- PAM, directory/AD DS, or policy distribution failures prevent authorized operators from reaching resources to remediate.
- Widespread federation, certificate, or conditional-access misconfiguration locks out the entire admin group.
- A security event requires isolating identities or rapidly revoking access while normal administrative paths are disabled.
- Regional infrastructure connectivity loss requires administering systems via an approved backup console.

Scenarios that are **not** valid justifications:

- Users wanting to skip MFA, approvals, or standard access request wait times.
- Deploying new features or fixing low-severity bugs during business hours.
- An account lacking permissions because policy legitimately denied it.
- Hiding who performed an action or avoiding audit logs.

Whenever routine operational paths remain usable, organizations should use them alongside managed JIT elevation. Break-glass must be treated as an alarmed exception.

## 3. Safety Objectives: Available When Primary Systems Fail

A break-glass plan must satisfy all of the following concurrently:

1. **Reachability**: designated personnel can actually reach the emergency path when primary IdP, MFA, PAM, or networking fails.
2. **Authentication assurance**: the activator is still verified, avoiding a shared password granting blanket control to anyone.
3. **Least privilege and scope**: permits only enough actions to stabilize/recover specific systems.
4. **Accountability**: ties activity to incident ID, operator, timestamps, resources, commands/changes, and approver when feasible.
5. **Revocability**: ability to terminate privileges immediately post-incident, rotate exposed credentials, and kill lingering sessions.
6. **Resilience**: credential vaults, console networks, and logging systems sit outside the failure domain of the service being rescued.
7. **Recoverability**: runbooks and periodic tests prove the emergency path works within target timeframes.

**Dependency independence** matters more than account quantity. Two admin accounts that both log in through the broken IdP double the accounts without creating a rescue path.

### 3.1 Architectural Illustration

```mermaid
flowchart TB
    O["Designated operator"] --> N["Routine admin flow"]
    N --> SSO["SSO / IdP"]
    SSO --> MFA["MFA / Conditional Access"]
    MFA --> PAM["PAM / JIT approval"]
    PAM --> ADMIN["Admin plane / target system"]
    O -. "verified incident" .-> BG["Break-glass procedure"]
    BG --> ID["Dedicated emergency identity"]
    BG --> ESC["Credential escrow / independent auth"]
    ID --> CON["Emergency console / independent admin path"]
    ESC --> CON
    CON --> ADMIN
    BG --> INC["Incident record + approvals"]
    CON --> LOG["Independent audit / session recording"]
    INC --> LOG
    ADMIN --> REV["Recover + revoke + reconcile"]
```

This is a logical diagram, not a single mandated implementation standard. The console mechanism may be a cloud management plane, recovery interface, out-of-band management, or protected local accounts. **Evaluate every dependency**: if both credential vault and logs require signing into the broken SSO, recovery or auditing capability can be lost.

### 3.2 Failure Domain Analysis

| Dependency | Design Questions to Answer |
|---|---|
| IdP / directory | Does the emergency identity call into the broken IdP/directory to authenticate? |
| MFA provider | Does the emergency factor share a push/SMS/phone service with the failing flow? |
| PAM / vault | Does retrieving emergency credentials require logging into the down PAM/SSO? |
| Network / VPN | Do operators have a path to reach the console if corporate VPN, proxy, or DNS fails? |
| KMS / HSM / secret store | Do decryption keys depend on a service that is no longer available? |
| Admin plane | Does the provider/cloud/cluster offer a management plane independent of the rescued workload? |
| Audit / SIEM | Can actions be logged immediately or buffered durably and shipped once SIEM recovers? |
| People / process | Can approvers, operators, and security contacts communicate outside SSO? |

A proper plan requires a documented **dependency map**, not just a checklist of account names.

## 4. Choosing a Break-Glass Identity Model

### 4.1 Dedicated Emergency Access Accounts

On many platforms, a dedicated **emergency access account** can be prepared in the tenant or management plane strictly for recovery. Principles:

- Minimal account count aligned with fault tolerance and auditability; avoid sprawling admin paths.
- Never use a daily employee account as the sole emergency identity.
- Separate credential custody, activation, approval, and post-review where feasible.
- Ensure sufficient rights for **defined recovery tasks**; avoid blanket system-wide superuser rights by default.
- Strong authentication compatible with how the platform supports emergency access.
- Monitor every sign-in and action, including failed attempts.
- Assign owners, alternates, test schedules, credential lifecycles, and checks upon personnel changes.

Not all platforms support admin rights that activate only during incidents. Where standing privileges must exist, apply **compensating controls**: lock credential retrieval, harden devices, trigger high-priority alerts, restrict network paths, and review periodically.

### 4.2 Independent Local/Console Accounts

Some environments maintain local recovery accounts on appliances, hypervisors, database admin consoles, or cloud control planes. These work when directory/SSO is down, but local credentials must be governed as a **separate identity lifecycle**:

- Distinct names/IDs scoped to defined resources; never share one password across multiple hosts.
- Protect credentials in an approved vault/escrow or emergency mechanism usable offline when needed.
- Restrict network paths to the console; enforce physical security and MFA where supported.
- Audit usability and enforce credential rotation policies.
- If the platform lacks native session logging, establish an independent mechanism recording who acted and what changed.

**Never enable local admin accounts fleet-wide just "in case."** Recoverability must balance against blast radius if credentials leak.

### 4.3 Out-of-Band Console Paths

Accounts alone cannot save a system if the network path is unreachable. Critical infrastructure may need a separately secured out-of-band management path, such as hardware management consoles or dedicated management interfaces. Verify:

- Network paths and access policies are independent of the primary network.
- Consoles enforce dedicated authentication, authorization, and auditing; never expose admin ports publicly unnecessarily.
- Operators already possess required devices, documentation, tokens/keys, and physical access before an incident.
- The backup path does not itself become a single point of compromise.

### 4.4 Emergency Privileges Differ from Daily Operations

A break-glass account used to fix an IdP may need federation config rights or admin-recovery powers; by default, it does not need to read customer data, alter billing, or export production datasets. Design **minimal privilege sets per recovery objective**:

| Emergency Goal | Potentially Needed Privileges | Privileges to Consider Excluding |
|---|---|---|
| Repair SSO/IdP config | Manage federation/config and approved emergency keys | Accessing unrelated business data |
| Recover PAM | Administer PAM config and recovery path | Bulk-exporting unnecessary secrets |
| Rescue network infrastructure | Management plane access for affected region | Tenant-wide rights unrelated to the incident |
| Lock compromised identities | Disable sessions/accounts, revoke access | Bulk-creating new identities outside incidents |
| Recover directory | Appropriate recovery tools per procedure | Arbitrary bulk modification of all groups/ACLs |

RBAC can define roles for emergency operators. ABAC can constrain operations by resource, device, emergency state, and time—**provided those conditions remain verifiable when the control plane is broken**.

## 5. Credential Custody: Who Holds It and Who Can Use It?

### 5.1 Never Store Credentials in Chat or Everyday Docs

Break-glass credentials are sensitive secrets. Never place passwords, recovery codes, private keys, access tokens, or secrets in lesson Markdown, repositories, public tickets, group chats, or application logs. Runbooks should contain only **approved retrieval procedure pointers**, owners, and how to fetch credentials through a dedicated protected system.

Protection methods may include secret vaults with emergency-access workflows, procedural offline sealing, multi-party custody, or dedicated hardware security devices. Practical choices depend on sensitivity, offline needs, vault reliability, and governance maturity.

### 5.2 Dual Control and Separation of Duties

For high-risk systems, consider separating roles:

1. Person confirming the incident and authorizing activation.
2. Operator using privileges to recover.
3. Security observer/approver monitoring and receiving alerts.
4. Independent post-reviewer auditing after completion.

**Dual control / two-person rules** reduce single-actor abuse risk. However, procedures must include pre-approved exceptions for true emergencies or unreachable approvers; exceptions must be flagged, alerted, and mandatorily post-audited. Never design an approval requirement executable only by users signed into the broken SSO.

### 5.3 Time Boxing and Session Controls

When break-glass activates, specify the **usage window**, reason, target resources, and planned actions. Measures include:

- Granting credentials/privileges strictly for short durations where platforms support it.
- Binding consoles to trusted device or network-path allowlists.
- Tagging sessions with the incident ID and operator identity.
- Monitoring commands/config changes appropriately, alerting on out-of-scope data or resource access.
- Revoking sessions/tokens and disabling temporary privileges immediately upon completion.

Never leave access open indefinitely just because the incident has not been formally closed. Re-evaluate need and extend via documented decisions instead.

## 6. Activation Workflow: From Detection to Rescue Access

The workflow must be **fast enough to meet RTO** while still verifying authorized personnel and usage scope.

```mermaid
flowchart TD
    A["Admin access failure detected"] --> B{"Normal IAM/PAM path usable?"}
    B -- "Yes" --> N["Use standard admin / JIT workflow"]
    B -- "No" --> C["Incident commander verifies severity and scope"]
    C --> D{"Pre-approved activation criteria met?"}
    D -- "No" --> E["Continue investigating / escalate incident"]
    D -- "Yes" --> F["Record incident ID, owner, scope, time box"]
    F --> G["Approve and verify operator via available procedure"]
    G --> H["Open independent credential/console + enable alerts"]
    H --> I["Execute recovery actions within scope"]
    I --> J{"System stabilized?"}
    J -- "No" --> K["Monitor, re-evaluate scope / time limit"]
    K --> I
    J -- "Yes" --> L["Revoke sessions/rights, rotate credentials"]
    L --> M["Reconcile JML, audit, and post-incident review"]
```

### 6.1 Minimum Activation Gate

Before unlocking privileges, on-call responders must confirm:

- **Incident ID** and start time; evidence that routine admin paths are genuinely unavailable.
- **Recovery objective**: which component needs repair and which actions are in scope?
- **Operator**: operator identity verified via independent procedure; confirm they remain authorized personnel.
- **Decision maker**: approver or pre-approved exception condition.
- **Constraints**: time limit, resources, communication channel, logging requirement, and stop conditions.
- **Emergency auth**: credentials/methods operational despite the primary dependency failure.

A plea of "urgent" does not substitute for evidence of subject, purpose, and scope.

### 6.2 Timeline-Based Runbook Scenario

Suppose at 01:20, an SSO misconfiguration locks the on-call team out of the IdP console:

1. **01:20–01:25** – Synthetic logins/telemetry confirm widespread SSO failure; operator tries standard login within retry bounds and logs evidence.
2. **01:25–01:30** – Incident commander classifies severity, assigns operator and security contact; opens incident record over an independent channel.
3. **01:30** – Activates emergency console using escrowed credentials per procedure; starts audit/alerts.
4. **01:30 onward** – Inspects/restores only the relevant federation config; logs timestamps and results of each change.
5. **Upon service recovery** – Verifies real SSO, MFA, token issuance, admin rights, and disabled accounts.
6. **Before closing incident** – Terminates emergency sessions, revokes privileges, rotates secrets if policy requires, and reviews audits and JML backlogs.

Timestamps are **procedural examples only**, not mandated SLAs. Operations teams must test to verify whether their platform's RTO can be met.

## 7. Controls That Must Never Be Disabled in Emergencies

### 7.1 Never Open Access to All Users

Break-glass does not mean fail-open. When the IdP or PDP fails, applications must never automatically drop JWT verification, allow all roles, accept forged signatures, or bypass tenant checks. Only accounts and resources specified in the emergency procedure fall within exception scope.

### 7.2 Never Equate Authentication with Full Authorization

An emergency account authenticating via an independent console should still hold only specific permissions. If uncertain what rights an account holds, constrain operations strictly to prepared rescue functions.

### 7.3 Never Downgrade to Uncontrolled Weak Factors

Falling back from strong MFA to shared passwords or sending OTPs over chat elevates social-engineering risk. Select strong, independent methods supported by the platform; where assurance exceptions exist, tightly bound scope, devices, duration, and monitoring.

### 7.4 Protect Logging and Evidence

If SIEM/log pipelines fail, never silently discard trails. Depending on the platform:

- Buffer logs locally to durable storage with restricted access and forwarding upon recovery.
- Use a pre-prepared independent audit channel.
- Maintain a real-time incident log noting operator, commands/changes, and supporting evidence.
- Restrict high-risk actions that cannot be audited when logging guarantees are absent.

Manual logs supplement technical logs during pipeline outages, but never replace platform-native logging when available.

### 7.5 Check for Compromised Break-Glass Accounts

If emergency credentials show signs of exposure, do not use them as if safe. Trigger credential-incident procedures: restrict/revoke or rotate, inspect for anomalous activity, switch to another prepared recovery path if available, and investigate fully.

## 8. Tying Break-Glass to the Joiner – Mover – Leaver Lifecycle

### 8.1 Joiner: Onboarding Emergency Responders

New hires join break-glass responder rotations only after HR onboarding, identity verification, training, role assignment, and approval. Joining an operations team does **not automatically** grant custody of emergency credentials.

Access records should include:

- Stable employee identity from HR/IAM, manager, and accountable owner.
- Business justification, system scope, and permitted incident types.
- Training/approval prerequisites, authentication devices/keys, and emergency contact channels.
- Review expiration, revocability, and enrollment state in vaults/consoles.

### 8.2 Mover: Role Changes Trigger Immediate Break-Glass Review

An employee transferring out of the IAM team to another group must not retain break-glass retrieval or approval rights if no longer required. Changing groups in the primary directory/IdP may not automatically strip access in independent vaults, out-of-band systems, or local consoles.

Therefore, the IAM orchestrator must track **desired entitlements** and issue revocations to **every emergency path**. SCIM can sync some targets, while offline systems or specialized vaults may require separate procedures and readbacks.

### 8.3 Leaver: Emergency Paths Must Be Revoked in Parallel

When an operator departs, the biggest risk is being blocked from the primary IdP while still knowing passwords or holding recovery keys for emergency consoles.

Leaver procedures must:

1. Identify all credentials, security keys, escrowed secrets, approval memberships, and local/emergency accounts ever granted to the operator.
2. Revoke vault/console access, reassign escrow custodians, revoke sessions, remove memberships, and reclaim devices where appropriate.
3. **Rotate** shared credentials or secrets the person could have known, per policy and protection level.
4. Verify state at every target, including systems without SCIM.
5. Record completion evidence; if a target cannot be verified, keep it pending/escalated and restrict access paths where possible.

**Key point:** emergency access has an identity lifecycle too. If custodian lists are not updated on Leaver events, independence from SSO turns into persistent residual access.

### 8.4 Service Accounts and Machine Identities

Some recovery automation relies on service accounts or automation tokens to restore infrastructure. Those identities require owners, scopes, expiry/rotation, and secret custody. Never treat unowned machine accounts as ad-hoc break-glass paths.

If automation fails because the IdP/token endpoint is down, maintain a controlled recovery scenario for workload identities; **never** switch to an unmonitored, all-powerful static API key. Post-incident, inspect and revoke temporary credentials issued.

## 9. PAM, JIT, and Privileged Administration When PAM Loses Connectivity

PAM typically brokers privilege requests, approvals, session recording, and auditing. During a PAM outage, operators may be unable to open sessions to systems needing repair. Break-glass can use dedicated paths:

- **Pre-provisioned emergency accounts** on target systems with independently protected credentials.
- **Break-glass mode** supported by the platform/PAM with separate conditions and audits.
- **Out-of-band consoles** authenticating independently of PAM.

Emergency paths require **compensating controls** since routine PAM features may be missing—for instance: two-person oversight, alternate session recording, incident ID tagging, reduced privileges, real-time alerts, and post-recovery review of all changes.

### Avoiding Unrecoverable Dependency Loops

A dangerous dependency cycle:

```text
To fix the IdP, you must log into PAM
To log into PAM, you need SSO via the IdP
To fetch emergency credentials, you must log into the vault via SSO
```

For genuine break-glass capability, at least one verified path must **break the dependency loop** while still protecting credentials.

## 10. Auditing Break-Glass Usage

### 10.1 Data to Record

A solid incident record and audit trail should answer:

| Field | Meaning |
|---|---|
| Incident ID, severity, trigger | Why break-glass was activated |
| Requester, operator, approver | Who is accountable at each step |
| Emergency identity / account ID | Which identity performed actions |
| Activation/closure timestamps | Actual privilege exposure window |
| Authentication method and source | Which independent sign-in path was used |
| Scope / target resources | Resources and permissions covered |
| Session ID / correlation ID | Links console activity, target systems, and audits |
| Changes performed | Configs, account states, permissions, network, secrets altered |
| Extension/exception rationale | Why time limits were extended or approvers bypassed |
| Closure and verification | Revocation, rotation, logout, readback, and post-review |

Audit trails need integrity protection, accurate timestamps, restricted access, and appropriate retention. **Never write passwords, raw tokens, private keys, or recovery codes** into incident reports.

### 10.2 Illustrative Incident Record Sample

```yaml
# Illustrative internal template; contains no credentials and is not a standard schema.
incidentId: INC-2026-0042
severity: SEV1
reason: "Administrative SSO unavailable"
activation:
  requestedBy: operator-id-17
  approvedBy: incident-commander-id-03
  emergencyIdentity: iam-recovery-admin-01
  startedAt: "2026-11-23T02:00:00Z"
  scope:
    - "Restore IdP federation configuration"
  sessionRecord: "audit-reference-only"
closure:
  endedAt: null
  accessRevoked: false
  credentialRotationChecked: false
  reconciliationCompleted: false
```

Values illustrate state tracking only, not real data or executable config. At closure, closure fields must be populated from real verification evidence. Never mark complete before readback.

### 10.3 Auditing Failed Activation Attempts Too

Attempts to retrieve credentials outside incidents, multiple failed logins, out-of-hours access, unusual role edits, or using emergency accounts on out-of-scope systems must trigger alerts. Without detecting out-of-process usage, break-glass accounts become an unmonitored backdoor.

## 11. Recovering IdP, Directory, and Authentication Paths with Break-Glass

### 11.1 IdP/SSO Outage

Suppose the primary IdP stops issuing new tokens. Administrators must check:

1. Is the emergency console path truly independent of the broken IdP?
2. Can the management plane and recovery tools be reached via still-secure authentication?
3. Does the root cause lie in DNS, TLS certificates, DB, MFA, federation, signing keys, or policies?
4. If failing over the IdP, are issuer, metadata, JWKS/signing keys, and account states consistent?
5. Post-recovery, are new tokens, SSO sessions, refreshes, MFA, admin logins, and enforcement policies working accurately?

Never "fix" by disabling JWT signature checks, allowing arbitrary issuers, or disabling MFA tenant-wide. Those actions collapse security boundaries for all users.

### 11.2 Directory/AD Outage

Break-glass using local/console identities can assist directory repair when LDAP bind or Kerberos logon fails. However, verify:

- Which node/replica holds trustworthy data.
- How far **disabled account** states and privileged roles have replicated.
- Whether restore/failover procedures risk resurrecting Leaver users or old roles.
- Whether identity state must be reconciled against HR/IAM journals post-recovery.

A successful directory repair does not automatically prove all app tokens/sessions have been revoked.

### 11.3 PAM Outage

When PAM cannot broker sessions or grant JIT privileges, break-glass may use separately held target accounts. Once PAM returns, check:

- Which sessions bypassed PAM and which commands executed.
- Which credentials were used and require rotation.
- Which temporary roles/ACLs were modified and must revert.
- Missing logs and how to attach them to the incident.

### 11.4 Incidents Involving Compromised Accounts

If IdP or admin accounts are suspected compromised, operators must not reuse potentially tainted credentials or unverified replicas. Security procedures may require isolation, evidence preservation, dedicated clean recovery paths, key rotation, and inspecting circulating tokens/sessions. Break-glass must coordinate with incident response, never replace it.

## 12. Break-Glass Does Not Replace Permission Revocation

For self-verifying JWTs, issued tokens may continue being accepted until `exp` if resource servers lack supplemental revocation mechanisms. With app sessions and standalone SaaS credentials, residual windows also depend on each product.

Accordingly, when break-glass is used to disable a compromised account or a Leaver, verify:

- Has the IdP blocked new logins and token issuance?
- Have refresh tokens/sessions been revoked or bounded?
- Have sensitive APIs received revoke/deny events or updated account state?
- Have RBAC/ABAC, groups, and SCIM targets converged?
- Have related service credentials/API keys been revoked?
- Do any admin sessions or emergency privileges linger post-recovery?

**Never treat disabling at one point as proof access is blocked at all enforcement points.**

### Post-Revocation Status Table

| System | State to Verify | How to Record |
|---|---|---|
| Primary IdP | Account disabled, appropriate session/token revocation | Readback/audit |
| Directory | Latest user and group state | Check source and replication |
| PAM | Role/JIT grants and sessions closed | PAM audit/readback |
| API gateway | Policy/deny events, token validation | Appropriate request tests |
| SaaS via SCIM | Actual account and groups at target | Target confirmation |
| Vault / recovery accounts | Retrieval access revoked, secrets rotated | Vault audit/custody record |
| Service accounts | Temporary tokens/keys and roles revoked | Credential inventory/readback |

## 13. Detailed Operational Runbook

### Phase A — Detection and Activation Decision

1. Verify system health and routine admin paths; distinguish user error from IdP/SSO/PAM outages.
2. Record incident ID, priority, impact, detection timestamp, and root-cause hypothesis.
3. Verify operator identity and current authorization, including confirming they have not been revoked via JML.
4. Check activation criteria and scope of work requiring emergency privileges.
5. Record approval and exception conditions if an approver is unavailable; trigger independent alert channels.

### Phase B — Opening Emergency Access

1. Retrieve credentials per custody procedure without exposing secrets over normal channels.
2. Access the designated console/management plane via valid authentication.
3. Start session recording or alternate audit channels; tag with the incident ID.
4. Verify granted roles/scopes and time-box constraints.
5. If sign-in fails, identify the broken dependency; never loosen policies or open public access arbitrarily.

### Phase C — Bounded Remediation

1. Capture necessary configurations/states and take pre-change snapshots/evidence within safe bounds.
2. Apply minimal changes needed to restore service; log who acted, when, and why.
3. Test E2E functionality: logins, token issuance, admin MFA, policies, and critical operations.
4. Monitor security events during recovery, especially account/role changes and token revocations.
5. If scope or duration must expand, re-evaluate and record formal approval.

### Phase D — Closing Privileges and Reverting

1. Close all break-glass sessions; revoke JIT/temporary rights, sessions/tokens, and temporary network paths.
2. Rotate credentials/recovery material accessed or at risk of exposure per policy.
3. Revert temporary configs/ACLs/network rules no longer serving an approved purpose.
4. Confirm routine SSO/PAM paths work; test designated accounts and permissions.
5. Reconcile JML identities, SCIM, disabled accounts, and residual permissions.
6. Compile audits/evidence; Security or an independent reviewer inspects changes.
7. Close the incident record with closure evidence; record lessons learned and update runbooks.

### Phase E — Post-Incident Review

Conduct a post-incident review focusing on:

- Did break-glass trigger appropriately and meet RTO?
- Which dependencies slowed credential retrieval, authentication, or console access?
- Did usage stay within scope?
- Were there audit gaps, approval exceptions, or unclosed sessions?
- Do any Leavers/Movers, temporary users, or service accounts retain unintended access?
- What changes are needed for drills, on-call staffing, technical design, and telemetry?

## 14. Metrics, SLOs, and Alerting

Never rely solely on "we have a break-glass account" to claim recoverability.

| Metric | Meaning |
|---|---|
| **Emergency access success rate** | Share of drills/valid activations successfully reaching the target management plane |
| **Activation time** | Time from activation decision to verified session |
| **Recovery contribution** | Time from gaining access until target function recovers |
| **Dependency independence pass rate** | Share of outage scenarios where the emergency path still works |
| **Unauthorized use attempts** | Out-of-scope, out-of-window, or wrong-identity emergency account uses |
| **Audit completeness** | Completeness of login, session, change, and closure evidence |
| **Privilege exposure duration** | Total duration emergency accounts/sessions hold active rights |
| **Credential rotation completion** | Share of activations reviewed and credentials rotated/revoked on time |
| **Leaver/Mover entitlement lag** | Time from HR change until break-glass rights are revoked/adjusted |
| **Post-incident reconciliation completeness** | Share of targets confirming JML, role, and session state post-incident |
| **Drill coverage and failure rate** | Drilled scenarios, remaining defects, last test date |

For instance, an organization might set an **RTO to restore usable admin rights within 30 minutes**, depending on system criticality. This SLO means something only if drilled with IdP/PAM/MFA genuinely isolated. Fast activation with missing audits or un-revocable rights remains a critical flaw.

### Mandatory Alerts to Consider

- Any **break-glass sign-in**, successful or suspicious.
- Credentials read from escrow outside valid incidents.
- Emergency accounts modifying roles, enrolling new factors, or changing passwords out of process.
- Sessions exceeding time boxes or opening out-of-scope admin connections.
- A Leaver still holding credential retrieval rights, console access, or emergency security keys.
- Audit sink interruptions while a break-glass session is active.
- Failure to complete credential rotation, session revocation, or post-incident review on schedule.

Categorize metrics by severity and system; never include personal data or secrets in metric labels.

## 15. Periodic Drills Proving the Emergency Path Works

Break-glass **must never be tested for the first time during a real incident**. Game days should use test environments or approved drill mechanisms that faithfully simulate real dependencies without causing dangerous impact.

| Scenario | Acceptance Condition | Evidence |
|---|---|---|
| IdP/SSO disconnected | Operator reaches emergency console without the broken IdP | Authentication trace, activation time |
| Primary MFA provider outage | Emergency path does not share the broken factor channel | Dependency review, login result |
| PAM unavailable | Can access systems needing recovery within scope | Session ID, actual permissions |
| Directory/AD unavailable | Emergency identity does not need the broken LDAP bind | Console sign-in result, audit |
| Primary VPN/DNS lost | Backup management path remains available and secured | Network route, TLS/auth result |
| Vault/secret store outage | Independent custody plan works under simulated failure | Escrow procedure log |
| Authorized operator transfers (Mover) | Loses credential retrieval after role change | Vault/console permission readback |
| Operator departs (Leaver) | Old credentials unusable, memberships revoked | Denied access, rotation record |
| Break-glass session exceeds time limit | Auto-terminates or alerts/escalates per policy | Session closure, alert |
| Account/role data unsynced | Sensitive rights not granted from stale replica | Policy decision + state version |
| SIEM outage during emergency session | Logs preserved via proper path and shipped post-recovery | Audit buffer/replay evidence |
| Incident recovery complete | Temporary credentials/sessions/ACLs revoked and audited | Closure checklist/readback |

### Safe Drill Methodology

1. Define scope, test accounts, non-production-impacting resources, and stop conditions.
2. Record baseline permissions and normal SSO/PAM functionality.
3. Inject controlled dependency faults with a guaranteed revert path.
4. Activate break-glass following real human procedures without skipping incident logging.
5. Perform an authorized, harmless recovery action; verify permissions and audits.
6. Measure timings, failures, unexpected dependencies, and evidence completeness.
7. Close sessions, verify zero lingering temporary privileges/credentials, and update runbooks.

### Sample PASS/FAIL Criteria

- **PASS** if the designated operator accesses the console with IdP and PAM isolated, executes an in-scope action, full audit exists, and access closes on time.
- **FAIL** if login succeeds only by failing to attribute the actor, disabling authentication, using prohibited shared secrets, or leaving admin sessions open post-incident.
- **FAIL** if a Leaver/Mover operator can still unlock secrets or sign into emergency access with old credentials.

## 16. Common Anti-Patterns

**"Store break-glass passwords in the wiki so everyone can find them."** Turns the rescue channel into a public secret. Use dedicated custody, least-privilege access, and auditing.

**"Having two SSO admins is enough."** If both rely on the same failing IdP, directory, MFA, or PAM, neither provides an independent emergency path.

**"Break-glass means turning off MFA, token validation, and policies."** An approved exception does not mean abandoning all controls. Keep strong authentication and permission boundaries matching the platform.

**"No need for logs while rescuing the system."** Missing audits impede investigation and can mask abuse. Maintain independent/durable logging and evidence.

**"Only senior admins know the password, so it's fine."** Passwords linger after Movers/Leavers with zero attribution of who used them. Enforce managed identities, escrow, and rotation.

**"Keep privileges active after activation for faster access next time."** Lingering post-incident privileges expand compromise exposure. Revoke and verify.

**"Fixing SSO and logging back in means we're done."** Tokens/sessions, JML backlogs, target rights, emergency credentials, and audit gaps still require reconciliation.

**"Approvals required via an app that logs in through the broken SSO."** Creates a circular dependency that can block rescue altogether. Maintain independent approval/recording channels.

**"Every service shares the exact same emergency global admin account."** Widens blast radius if secrets leak and muddies auditing. Scope and isolate per resource group.

**"Skip drills for fear of impacting production."** Drills can run in controlled environments. Skipping tests leaves emergency paths untrustworthy.

## 17. Operational Readiness Checklist

### Design and Preparation

- [ ] Defined list of **valid activation triggers**, decision makers, and recovery objectives?
- [ ] Auth/console path truly independent of IdP, MFA, directory, PAM, and networks prone to co-failing?
- [ ] Emergency identities have clear owners, scope, and least-privilege policies?
- [ ] Credentials secured with an approved retrieval path usable when SSO/PAM/vault fail?
- [ ] Operator verification and backup approval paths avoid shared dependencies?
- [ ] Auditing, alerting, session tracking, and independent incident communications ready?
- [ ] Periodic tests with measured activation times and failover behavior?

### During an Incident

- [ ] Incident ID, severity, operator, approver, scope, and time box recorded?
- [ ] System-wide authentication/authorization never disabled?
- [ ] Every emergency action backed by documented rationale and evidence?
- [ ] JML, Leavers, privileged roles, credentials, and active tokens/sessions tracked?
- [ ] Out-of-scope changes re-approved?

### Post-Incident

- [ ] All emergency sessions closed, temporary rights and network rules revoked?
- [ ] Secrets, tokens, and recovery material evaluated and rotated/revoked as needed?
- [ ] Break-glass holders reconciled with HR/IAM per Joiner–Mover–Leaver?
- [ ] SCIM/RBAC/ABAC states, admin roles, and residual access verified?
- [ ] Changes audited, log gaps handled, closure confirmed, and runbook updated?

## 18. Case Studies and Review Questions

### Case A — SSO Fails and PAM Locks Along with It

At 02:00, the IdP stops issuing admin tokens. PAM uses the same IdP for sign-in, preventing operators from opening sessions to repair the IdP. The vault storing emergency credentials also requires SSO.

**Task:** Identify the dependency cycle, propose custody architecture and an independent console path, and list evidence required before certifying readiness for similar incidents.

*Hint:* Dependency map, independent auth method, escrow, security observer, and drills with IdP/PAM down.

### Case B — Departed Employee Still Knows Recovery Credentials

An operator previously authorized to retrieve network-admin recovery passwords left the company last week. The primary IdP disabled the account, yet the local console kept the old credential with no rotation log.

**Task:** Pinpoint the Leaver gap, list immediate remediation steps, and identify process changes to prevent recurrence.

*Hint:* Ownership, secret exposure, rotation, console memberships, vault rights, session revocation, and target readback.

### Case C — Proper Activation but Missing Logs

Operations recovers a database after a critical outage using an emergency admin account. Service resumes, yet SIEM stopped ingesting logs for 40 minutes and operators remember only roughly when changes occurred.

**Task:** Explain why the incident cannot be closed yet, how to recover/reconstruct evidence, and what safeguards should be prepared beforehand.

*Hint:* Independent logging, local durable buffers, correlation IDs, change records, session recording, and post-incident inspection.

### Case D — Break-Glass Turned into a Bypass Path

Due to an MFA provider outage, a team proposes posting a shared admin password for all engineers in chat and disabling MFA checks tenant-wide until the provider recovers.

**Task:** Explain the risks, propose an appropriate alternative path, and design scope/duration/audit constraints.

*Hint:* Dedicated emergency identities, independent auth, least privilege, credential custody, approvals, and alerts.

### Case E — Role Change While Directory Replicas Lag

An admin had IAM rights revoked via a Mover event, but the backup directory has not received the update. During an IdP outage, this person attempts to access the emergency console using stale membership.

**Task:** Outline mechanisms to block access using stale entitlements and conditions required for valid emergency privilege grants.

*Hint:* Freshness, identity lifecycle records, authoritative allowlists of authorized personnel, fail-closed for special privileges, and post-replication checks.

## 19. Key Takeaways

**Operational break-glass** is an IAM rescue capability prepared **before** IdP, SSO, MFA, directory, PAM, or administrative paths fail. It requires an independent access channel, accountable emergency identities, secret and privilege controls, full auditing, scoped activation procedures, revocation mechanisms, and periodic drills. Within the **Joiner–Mover–Leaver** lifecycle, review carefully who can still unlock emergency credentials after role transfers or departures. A good outcome is not merely restoring admin login, but **recovering the system and proving zero emergency or user residual permissions remain outside policy**.
