# Break-Glass Account – Emergency Access Account in the IAM Lifecycle

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **break-glass account** is, when it is permitted to be used, and why it is not a regular administrative account.
- Distinguish **emergency accounts**, **break-glass procedures**, **Just-in-Time (JIT) privilege**, **Privileged Access Management (PAM)**, backup accounts, and provider self-recovery privileges.
- Identify scenarios requiring emergency access such as **IdP/SSO outages, MFA failures, accidental administrator lockouts, federation breakage, IAM policy errors**, and production incidents.
- Design the creation, governance, secret storage, authentication, authorization, activation, monitoring, and revocation of emergency accounts following **least privilege, separation of duties, and defense in depth**.
- Build a **pre-/during-/post-incident control flow**: incident confirmation, usage authorization, logging, post-incident review, rotation, remediation, and reconciliation.
- Analyze the trade-off between **recovery capability when the identity system fails** and **the risk of creating a standing privileged bypass path**.
- Connect break-glass accounts with **Joiner–Mover–Leaver (JML)**, **IdP, SSO, SCIM, RBAC/ABAC/PBAC**, service accounts, session recording, and auditing.
- Apply checklists, scenario tables, runbook templates, and tests to reduce **residual access** after emergency situations.

## 1. What Is a Break-Glass Account?

A **break-glass account (emergency access account)** is an identity or account **prepared and governed separately** so authorized personnel can restore system control in exceptional situations when **standard sign-in or privilege-granting paths are unavailable or cannot meet incident response timelines**.

The name comes from the idea of **"breaking the glass in an emergency"**: this privilege is not for day-to-day operations. Once used, the organization must **detect it, preserve evidence, investigate if needed, and return the system to a normal controlled state**.

Examples:

- A federation configuration error prevents all administrators from signing into the identity management console via SSO.
- A conditional access policy change accidentally blocks all IAM administrator accounts.
- The cloud administration path is disrupted, and the organization needs a pre-prepared backup account to repair the configuration.
- The PAM gateway becomes unavailable while the on-call team must restore production services.
- MFA or hardware security keys for administrators suffer a widespread failure, requiring an approved fallback option.

**A break-glass account is not an account "allowed to do anything without control."** It is part of **privileged availability and recovery** design, accompanied by safeguards commensurate with the risk of those privileges.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, break-glass sits at the intersection of **identity management, privilege, authentication, authorization, and the Joiner–Mover–Leaver lifecycle**. It must be compatible with **IdP/SSO, SCIM, RBAC/ABAC, service accounts, audit, and reconciliation** architectures while avoiding total dependence on the very components that could fail during an incident.

### 1.1. The Balancing Problem

A break-glass account that is too difficult to use may **fail to rescue the system when needed**. An account that is too easy to use can become a **bypass around IAM** and get abused daily.

~~~text
Recovery capability         <---- trade-off ---->          Security control
Can sign in when SSO fails                           Not open indefinitely
Can retrieve credentials when PAM fails              Secrets not broadly leaked
Not dependent on a single person                     Accountability and audit
Not accidentally locked by automation                Does not become an orphan account
~~~

The goal is **access when genuinely needed, by the right person, and for the right purpose**, followed by terminating exceptional usage and verifying system state.

## 2. Distinguishing Break-Glass Accounts from Other Mechanisms

| Mechanism | When Used | Key Difference |
| --- | --- | --- |
| **Regular admin account** | Routine administrative work | Follows standard sign-in, approval, and monitoring workflows |
| **PAM/JIT privileged access** | Plannable administrative needs | Typically requires an operational broker, approval, TTL, and entitlement system |
| **Break-glass account** | Standard admin path stops working or extreme emergencies | Must remain usable under designed failure modes, with a dedicated procedure |
| **Emergency access procedure** | End-to-end response workflow | Encompasses people, accounts, credentials, decisions, operations, and post-review |
| **Backup administrator** | Alternate administrator person | May still depend on the same IdP/SSO and MFA, so not an independent break-glass |
| **Recovery key / token** | Recovering a specific component | Not necessarily an account capable of establishing an admin session |
| **Service account** | Running applications, bots, jobs | Machine identity and lifecycle, not an interactive human account |
| **Disaster recovery environment** | Infrastructure/data recovery | May need break-glass, but does not replace account governance |
| **Root/local superuser** | Highest privilege on target system | Only an account/privilege type; requires special controls if used for emergencies |

### 2.1. Break-Glass Does Not Always Mean Super-Admin

An emergency account should only hold **privileges sufficient to achieve the defined recovery objective**. Some situations require cloud tenant administration, while others only require fixing federation configuration or restoring access to a single service.

**Broad privileges require specific justification.** Do not create a standing global administrator if a narrower, reliable recovery capability resolves the failure mode.

### 2.2. Standing Accounts vs. Temporarily Activated Privileges

Possible design patterns include:

1. **Pre-existing backup account**, with protected credentials used only during an incident.
2. **Pre-existing account whose emergency privileges are activated procedurally**, if supported by the platform and independent of systems prone to failure.
3. **Dedicated recovery credentials/capabilities**, such as a recovery identity or independent admin capability supported by the provider.
4. **Physical/offline access methods** per the threat model, especially for on-premises systems.

No single design fits every IdP, cloud, database, or network device. What matters most is **testing against the exact outage type the design is meant to survive**.

## 3. Valid Activation Scenarios

Break-glass should have a **pre-approved catalog of use cases**, rather than letting each individual define "emergency."

| Failure Mode | Symptom | Emergency Usage Objective |
| --- | --- | --- |
| **IdP outage** | Unable to establish SSO admin sessions | Access independent recovery console per platform capability |
| **Federation misconfiguration** | Broken trust/redirect/certificate | Restore federation configuration or admin path |
| **MFA outage** | Admins cannot complete standard factors | Use protected independent factor/recovery option |
| **Conditional access lockout** | New policy locks out all admins | Sign in with emergency identity to repair the policy |
| **PAM/bastion outage** | Cannot reach targets through proxy | Execute controlled fallback administration procedure |
| **Directory disaster** | AD/LDAP or replicated directory fails | Restore service using fallback administrative path |
| **Cloud control-plane incident** | Normal admin path lost | Use architecturally supported recovery path |
| **Critical production incident** | Immediate fix needed; standard approval unavailable | Time- and scope-bounded emergency privileges with post-review |
| **Credential compromise / admin lockout** | Admin credentials revoked or locked by mistake | Restore administration via another trusted channel |

### 3.1. Insufficient Justifications

- Wanting to skip approval wait times for scheduled changes.
- Forgetting a work account password.
- Not wanting to enable MFA or use PAM in daily operations.
- Wanting "convenient" admin rights when running a deployment.
- Missing the SLA on a non-urgent access request.
- Wanting to bypass SoD or data protection policies rejected by an owner.
- Wanting to access another tenant's data without authorization.

**Break-glass is not a faster default provisioning workflow.**

### 3.2. Incidents May Still Require Confirmation

When systems are operating normally, the workflow may require confirmation from an incident commander, security on-call, or authorized approver. However, **dependency failure** must be analyzed: if the approval tool itself is down, a mandatory online approval requirement can render the fallback useless.

Pre-authorized delegations, dual control, or offline mechanisms with post-hoc auditing can be designed depending on risk. Do not pretend failed systems can still return real-time approvals.

## 4. Threat Model for Emergency Accounts

Answer: **what must survive, who might abuse it, and which controls still function during an incident?**

### 4.1. Common Threats

| Threat | How It Happens | Impact |
| --- | --- | --- |
| Credential exposure | Password saved in tickets/chats or overly broad vault | Attacker gains privileged access |
| Former staff still knows secret | Leaver retained a recovery copy | Residual access outside SSO |
| Bypassing monitoring | Direct login instead of PAM | Reduced accountability |
| Emergency account used daily | Admin wants fewer steps | Standing privilege and credential sprawl |
| Disabled by automation | SCIM/offboarding or global policy disables it by mistake | Cannot recover during IdP outage |
| Account takeover via recovery | Weak password/factor recovery | High-privilege takeover |
| Single person controls all factors | No SoD or independent custody | Difficult to detect abuse |
| Uncontrolled secret copies | Copied to personal laptops, wikis, or shell history | Hard to revoke completely |
| No independent audit | SIEM/PAM fails concurrently | Loss of access trail |
| Over-privileged access | Account holds global admin + all data access | Large blast radius |

### 4.2. Trust Boundary

~~~mermaid
flowchart LR
    OP["On-call incident responder"] --> CHECK["Verify incident and authority"]
    CHECK --> CUSTODY["Credential custody / dual control"]
    CUSTODY --> AUTH["Emergency authentication path"]
    AUTH --> TARGET["Management plane / target"]
    TARGET --> REC["Native audit / emergency evidence"]
    REC --> POST["Post-incident review and reconciliation"]
    HR["HRIS / JML state"] --> CHECK
    POLICY["Security / PAM policy"] --> CHECK
    POLICY --> POST
~~~

**This is a logical flow.** During an incident, components such as ticketing, PAM, or the IdP may be down; the runbook must specify the **approved alternate path**, minimum evidence capture, and post-recovery synchronization.

## 5. Security and Availability Design Principles

### 5.1. Independence – Avoid Single Points of Failure

An emergency account that authenticates through **the very same federated SSO** experiencing an outage will not resolve that outage. A recovery secret stored exclusively in a vault unlocked by **the same IdP** may likewise be unreachable.

Build a dependency map:

~~~text
Normal administration:
  Workstation -> IdP -> MFA provider -> PAM -> Cloud console

Emergency path (example):
  Designated responder
    -> independent credential custody
    -> supported native/recovery authentication
    -> minimal management functions
    -> local/native evidence
~~~

**Do not equate "IdP-independent" with "removing strong authentication."** Use independent protection methods supported by the platform—such as properly managed backup hardware factors—rather than a guessable password shared among many people.

### 5.2. Separation of Duties – Prevent Single-Person Control Over Everything

Roles can be separated as follows:

- **Emergency access custodian:** safeguards credentials/factors.
- **Incident commander or approver:** confirms emergency conditions.
- **Authorized operator:** executes recovery actions.
- **Independent reviewer:** inspects actions and evidence.
- **IAM/PAM owner:** manages the account, testing, and rotation.
- **Auditor/security:** monitors usage and exceptions.

In smaller organizations, some roles may overlap based on risk, but **compensating controls and independent post-incident review are needed wherever feasible**.

### 5.3. Least Privilege and Time-Bounded Use

- Access only targets and actions required for recovery.
- Do not use the account to read business data unrelated to the incident.
- Minimize the duration of usable sessions, privileges, and credentials.
- Separate emergency accounts by **failure domain** where needed.
- Restrict network/device sources or access media if doing so does not jeopardize recovery path availability.
- After the incident, revoke temporary grants/capabilities, terminate sessions, and verify state.

### 5.4. Deny by Default, with Pre-Designed Exceptions

Under normal conditions, use of a break-glass account should be **restricted and strongly alerted**. During an incident, privileges are used only under **approved scenarios**. If a policy engine/PIP fails, the organization needs an explicit fallback rather than **defaulting to PERMIT for everyone**.

## 6. Creating and Managing the Break-Glass Account Lifecycle

Do not improvise an emergency account after all administrators are already locked out. It must be **prepared in advance**, with an owner and governance process.

### 6.1. Attributes to Govern

| Attribute | Example | Reason |
| --- | --- | --- |
| **emergencyAccountId** | `emg-cloud-tenant-a-01` | Stable identifier, not merely email-based |
| **accountType** | `BREAK_GLASS_INTERACTIVE` | Distinguishes from routine accounts |
| **targetRealm/tenant** | `cloud-tenant-a` | Bounds recovery scope |
| **failureScenario** | `FEDERATION_OUTAGE` | Which failure mode the account addresses |
| **accountableOwner** | `iam-security-team` | Organizational accountability |
| **credentialCustodian** | Controlled role/group | Who can access secrets |
| **authorizedResponders** | Valid on-call group | Personnel permitted to use it |
| **privilegeScope** | `identity-policy-recovery` | Prevents arbitrary privilege grants |
| **authenticationMethod** | Platform-supported recovery method | Reliability and availability |
| **approvalMode** | `dual-control-or-offline-exception` | Handling when online tools fail |
| **loggingSources** | `native-audit`, `security-log` | Evidence sources |
| **lastVerifiedAt** | Timestamp | Most recent test |
| **lastCredentialRotationAt** | Timestamp | Tracks secrets/factors |
| **accountStatus** | `READY`, `IN_USE`, `REVIEW_REQUIRED` | Operational state |
| **policyVersion** | `emergency-access/v3` | Applicable policy |

**These fields are an illustrative model**, not a standard schema. Implementations must use attributes actually supported by the platform.

### 6.2. Why Is at Least One Accountable Owner Needed?

An ownerless emergency account is easily neglected: credentials expire, factors are lost, privileges drift, logging turns off, or departed staff still know secrets.

The owner is responsible for **checking readiness, testing, rotation, permissions, exceptions, and post-incident review**—which does not mean that entity may sign in arbitrarily at any time.

### 6.3. Are Two Backup Accounts Better Than One?

Many organizations need **redundancy to avoid a single point of failure**, such as two independent emergency identities/custody routes. However, each additional account increases the **attack surface and governance overhead**.

There is no universal required count. Determine based on tenants, failure domains, coverage, factor accessibility, and operational capacity so that one faulty credential does not break the entire recovery plan.

### 6.4. Account Names Are Not a Security Control

Using hard-to-guess usernames does not replace strong authentication, logging, narrow privileges, and custody. Nor should real usernames/secrets of emergency accounts appear in public guides.

## 7. Credential Custody and Recovery When PAM/Vault Fails

**Credential custody** defines how emergency secrets or authentication factors are generated, stored, retrieved, rotated, and audited.

### 7.1. Design Requirements

- **Never store plaintext passwords** in email, wikis, tickets, or group chats.
- Use a protected vault/secret store, or an approved offline/recovery option if the vault could fail concurrently.
- Separate permissions to **view, use, modify, and delete** credentials where architecture allows.
- Maintain a **handover procedure** when a custodian/owner undergoes Mover or Leaver.
- Map **hardware devices/MFA factors**, including replacement procedures if lost or broken.
- Define accessibility during **network loss, power outages, or IdP unavailability**.
- Log **who retrieved it, when, and for which incident**; for offline use, ingest into audit afterward.
- Rotate or invalidate secrets at risk of exposure per risk assessment and platform support.

### 7.2. Does "Splitting the Secret" Apply?

Some organizations use **dual control**: two people or two devices must participate together to retrieve a credential. This reduces the risk of unilateral misuse, but can increase **recovery friction** if both individuals are unreachable.

If adopting this approach, test scenarios where **on-call staff cannot arrive, someone is a Leaver, a device is misplaced, or a data center is isolated**. Never claim dual control automatically guarantees security or availability.

### 7.3. Short-Lived Credentials vs. Long-Lived Secrets

Short-lived credentials are encouraged where supported. However, **an independent emergency account** sometimes requires a durable sign-in mechanism to survive outages of token-issuing services.

Therefore, do not mechanically enforce "all break-glass passwords expire daily" if doing so renders the account unusable in an emergency. Instead, govern **strength, custody, rotation when needed, test cadence, and alerting** per platform guidance and the threat model.

## 8. MFA and Fallback Authentication Options

A privileged account carries high risk if protected only by a password. Yet if every factor depends on **the same outaged MFA service**, break-glass will fail.

### 8.1. Factor Selection Principles

- Prefer **strong, phishing-resistant**, and appropriately independent authentication methods where supported.
- Maintain **backup factors** to avoid single-device or single-custodian failures.
- Do not force every rescue method through the same federation/conditional access that caused the lockout.
- Scope MFA/conditional access exemptions accurately to the **failure scenario** and specific accounts.
- Test whether routine policy updates accidentally **disable the emergency path**.
- Tie usage clearly to the actual human operator and authorization step, not solely the emergency account.

### 8.2. Options Without Strong MFA

If a legacy system does not support suitable factors, assess residual risk and apply **compensating controls**: access location restrictions, dual custody, physical controls, anomaly alerts, recording/native logs, usage time limits, and post-incident review.

No option is perfect, but **"it's an emergency so authentication isn't needed"** is a false conclusion.

## 9. Break-Glass in Cloud, IdP, On-Premises, and Applications

| Environment | Recovery Capability to Consider | Design Notes |
| --- | --- | --- |
| **Cloud tenant** | Management plane access during SSO/federation failure | Supported native emergency identity or recovery path |
| **IdP/SSO** | Repair policy, federation, factors/conditional access | Prevent the account from being locked by the same rule |
| **Active Directory/LDAP** | Recover directory/DC | Domain/local recovery identity, physical/network boundary |
| **Linux/Windows host** | Access during PAM/bastion outage | Host/native logs, credentials, and non-PAM connections must be governed |
| **Database** | Fix schema/grants or restore service | Audit, transaction controls, and narrow recovery privileges |
| **Network equipment** | Restore routing/firewall | Console/recovery access with custody and change logs |
| **Kubernetes/control plane** | Restore cluster when identity integration fails | Admin recovery capability, API audit, and credential lifetime |
| **Critical SaaS admin** | Restore application configuration/owner | Consider native admin fallback and support recovery |
| **Secrets management** | Recover vault/key service | Independent recovery/quorum/key custody if supported |

**There is no single "enterprise-wide break-glass account" that naturally accesses every platform.** Each system has its own identity store, boundary, and recovery mechanism.

### 9.1. IdP Outage and Circular Dependency Chains

Failure example:

~~~text
IdP fails
  -> Admin cannot access PAM
  -> Break-glass password is stored only in a vault unlocked via SSO
  -> Cannot retrieve credential
  -> Cannot sign into IdP to fix the outage
~~~

This is a **circular dependency** problem. The solution must be designed upfront with custody and authentication methods that do not share the same failure point, paired with appropriate compensating controls.

### 9.2. Local Emergency Accounts Carry Distinct Risks

Local accounts can survive domain/SSO downtime, yet can also be used outside PAM and hinder attribution when credentials are shared. Apply hardening, key management, network access controls, local logging, rotation, and incident-based user mapping.

## 10. Usage Workflow: Before, During, and After an Incident

~~~mermaid
sequenceDiagram
    autonumber
    actor O as Incident operator
    participant IC as Incident authority
    participant C as Credential custodian
    participant SYS as Emergency target
    participant AUD as Evidence / Audit
    participant IAM as IAM / Reconciliation

    O->>IC: Confirm incident and recovery need
    IC-->>O: Authorization/exception per policy
    O->>C: Request recovery credential/factor
    C->>AUD: Record custody event, incidentRef
    C-->>O: Release access factor per procedure
    O->>SYS: Emergency authentication
    SYS->>AUD: Native login/action events when available
    O->>SYS: Scoped recovery actions
    O->>IC: Report outcome, recovery milestone
    O->>SYS: Close session and exit emergency mode
    IC->>IAM: Post-incident review and revoke/rotate
    IAM->>SYS: Verify residual privileges/sessions
    IAM->>AUD: Record closure/evidence and lessons learned
~~~

This is a **reference flow**, not steps guaranteed to be online at all times. When audit/ticketing components suffer an outage, responders must use a **protected offline recording method**, then synchronize and verify post-recovery.

### 10.1. Preconditions to Start

- An incident or failure mode within permitted scope exists.
- Target, required tasks, impact level, and accountable owner are identified.
- Standard admin path is confirmed failed or unable to meet urgent requirements.
- Operator and custodian hold valid identities/authority on the current roster.
- Explicitly record **why normal PAM/JIT cannot be used**.
- Time limit and post-incident review mechanism are defined.

### 10.2. During Use

- Use the account strictly for **recovery purposes**.
- Make only necessary changes; do not read/extract out-of-scope data.
- Log sign-in timestamp, purpose, key commands/changes, target, and outcome.
- Monitor native audit, SIEM, or session recording if still operational.
- Notify the incident response team of high-risk actions.
- Avoid transferring credentials to others via unapproved channels.
- Assess new system state before executing subsequent privileged changes.

### 10.3. Upon Completion

- Sign out and **terminate emergency sessions**; verify no target connections remain alive.
- Revoke temporary JIT privileges/capabilities and newly created credentials.
- Rotate or replace credentials/factors per risk and policy—especially if disclosed.
- Verify IAM/SSO/conditional access configurations are restored to valid state.
- Compare desired-vs-observed privileges, account roles, cloud grants, local accounts, and service tokens.
- Preserve logs, recordings, and incident evidence.
- Have an independent reviewer assess scope, SoD, timing, and outcome.
- Return status to **READY** only after verifying the fallback path remains usable.

## 11. Break-Glass State Models

Separate **account state** from **single-use activation state**.

### 11.1. Account Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> READY: Test and custody verified
    READY --> IN_USE: Authorized emergency activation
    IN_USE --> POST_USE_REVIEW: Session ended
    POST_USE_REVIEW --> READY: Review + rotation/verification passed
    POST_USE_REVIEW --> REPAIR_REQUIRED: Credential/permission issue
    REPAIR_REQUIRED --> READY: Fixed and tested
    READY --> DECOMMISSION_PENDING: Recovery design replaced
    DECOMMISSION_PENDING --> DECOMMISSIONED: Alternate path verified
    DECOMMISSIONED --> [*]
~~~

These states are a **logical pattern**, not a universal standard. `READY` does not mean multiple people are holding the credential; it indicates the recovery path has been verified per policy.

### 11.2. Usage Lifecycle

~~~text
EMERGENCY_REQUESTED
  -> AUTHORITY_VERIFIED
  -> CREDENTIAL_RELEASED / SESSION_OPENED
  -> RECOVERY_ACTIONS
  -> SESSION_CLOSED
  -> ACCESS_REVOKED_OR_SECURED
  -> EVIDENCE_VERIFIED
  -> POST_INCIDENT_REVIEW
  -> CLOSED

When lacking authority or invalid scenario:
  DENIED / EXCEPTION_REQUIRED
~~~

**Never mark CLOSED merely because the user closed a console window.** Tokens, background jobs, target sessions, or privilege changes may still remain open.

## 12. Least Privilege in Recovery Privileges

### 12.1. Partitioning Duties

An organization may require distinct capabilities:

| Capability | Example | Separate When Possible |
| --- | --- | --- |
| Federation/SSO recovery | Repair trust or sign-in policy | Avoid reading business data |
| Directory recovery | Repair membership or directory service | Limit domain/forest scope |
| Cloud control-plane recovery | Remove policy locking out admins | Do not automatically open all tenants |
| Database recovery | Repair permissions or DB state | Require native audit and SoD |
| PAM/vault recovery | Repair entitlement orchestration | Require independent custody |
| Network recovery | Repair firewall/routing | Essential devices and configs only |

Not every platform supports narrow recovery roles. Where only broad privilege tiers exist, **tighten controls around eligible users, storage, duration, behavior, monitoring, and post-incident review**.

### 12.2. Do Not Use Break-Glass to "Re-Grant Every Role"

An emergency may require fixing a policy causing lockouts. Once the policy is restored, do not leave broad admin roles open for the entire response team. Every temporary privilege must have an **owner, reason, remediation deadline, and revocation evidence**.

## 13. Where Do JIT/PAM, Approval, and Break-Glass Differ?

Under normal conditions:

~~~text
Admin -> IdP/SSO + MFA -> PAM/JIT approval
      -> narrow privilege with TTL -> target -> logging -> revoke
~~~

During an incident where IAM/PAM fails:

~~~text
Authorized responder -> emergency custody / authentication path
                     -> recovery privilege -> target
                     -> native/offline evidence -> post-review
                     -> restore PAM/JIT -> revoke/rotate
~~~

### 13.1. Do Not Depend on PAM to Rescue PAM Itself

If credentials can only be retrieved while PAM is running, the account will not help during a PAM outage. Maintain a dedicated **PAM recovery mechanism** or appropriate backup trust chain, without opening unconditional direct access.

### 13.2. Approval May Still Be Required

Depending on severity:

- **Online approval:** used when workflow tools are functional and time permits.
- **Physical/offline dual control:** two people confirm/hold factors.
- **Preauthorized emergency role:** on-call group pre-approved by policy, used with mandatory post-review.
- **Incident commander exception:** a bounded emergency mechanism with clear accountability.

**There is no universal rule forcing every break-glass event to obtain online pre-approval prior to access**, because the approval system itself may be part of the outage.

## 14. Attribution: Shared Accounts vs. Who Actually Acted

An emergency account is sometimes designed as a backup technical account rather than tied directly to one individual like daily accounts.

If logs only show `emergency-admin` signed in, the organization may not know **who actually performed the actions**.

### 14.1. Evidence Chain to Preserve

~~~text
Incident ID
  -> Incident authority / commander
  -> Responder identityId
  -> Credential custodian identityId
  -> Credential release/custody event
  -> Emergency account ID
  -> Target login/session ID
  -> Native activity/change logs
  -> Post-incident reviewer
  -> Credential/privilege restoration evidence
~~~

### 14.2. Multiple People Holding the Credential Simultaneously

If two people know the same password at once, distinguishing the actor via timestamps alone may be unreliable. Establish **session separation procedures, user accountability, credential checkout, and logs**; where the platform allows, prefer **brokered/session attribution or individual recovery identities**.

**A break-glass account must never become a shared-admin credential stored across multiple workstations.**

### 14.3. Credential Release Differs from Session Login

A vault unlock event may occur without the user signing in, or a sign-in may occur from a leaked secret copy without any checkout event. Both datasets must be **reconciled**, never assumed identical.

## 15. Auditing, Alerting, and Session Recording

An emergency session warrants stronger monitoring than normal sessions whenever possible, because privileges are typically high and standard controls may be temporarily bypassed.

### 15.1. Evidence Layers

| Layer | Event Example | Limitation |
| --- | --- | --- |
| **Credential custody** | Who received the factor/secret | Does not prove it was used |
| **IdP/native authentication** | Sign-in/failure/device/IP | May be missing if that system is outaged |
| **PAM/session recording** | Terminal/session video | May be bypassed or unavailable |
| **OS/native target audit** | Commands, processes, config changes | Depends on target logging |
| **Cloud control-plane audit** | API calls and outcomes | Not a screen recording |
| **Database audit** | DDL/DML/grants/commit outcomes | May lack human ID if using a shared account |
| **Incident journal** | Accountable person, reason, timeline | May be recorded offline and ingested later |
| **SIEM/detection** | Anomaly alerts and correlation | May be delayed or unavailable |

### 15.2. Alerts That Should Trigger

- Any **successful authentication** to any emergency account outside announced test windows.
- Multiple **failed login attempts** on an emergency account.
- Changes to credentials/factors, recovery methods, roles, or conditional access exceptions.
- Access outside an incident window or from an unusual device/network source.
- Concurrent use of the account from multiple locations.
- Missing native audit/recording when policy expects it.
- Emergency account disabled, deleted, owner changed, or missing a factor.
- Usage not reviewed/closed within organizational SLA.

**Enabling alerts must be paired with designated recipients and response procedures**, not merely dumping logs where nobody monitors them.

### 15.3. When SIEM or PAM Also Fails

Use target-side auditing, protected local logs, and an offline incident journal as needed, then **forward and reconcile post-recovery**. Record status should distinguish **COMPLETE, PARTIAL, and UNAVAILABLE**, never marking success without captured evidence.

## 16. Break-Glass Accounts in Joiner–Mover–Leaver

**Joiner–Mover–Leaver** normally governs **workforce identities**: new hires, role transfers, and departures. A break-glass account, however, is typically a **technical emergency identity** with its own lifecycle, while the **humans authorized to use it** still change according to JML.

Distinguish:

1. **Emergency account lifecycle:** creation, testing, custody, readiness, usage, restoration, and decommissioning.
2. **Responder lifecycle:** who is on-call/custodian, whether they hold valid authority and training, and whether they experience Mover/Leaver.
3. **Temporary privilege lifecycle:** privileges/roles/sessions activated specifically per incident.
4. **Credential lifecycle:** authentication factors, recovery keys, secrets, backup factors, and issued copies.
5. **Target resource lifecycle:** whether the tenant, service, or target system still exists and its owner remains valid.

### 16.1. An Anti-Pattern Example

~~~text
Person A creates emergency-admin account while IAM Lead.
A keeps a copy of the password on a personal device.
A transfers departments, then leaves the organization.
SCIM only removes A's normal account.
Emergency-admin continues working with the same password.

Outcome:
  - A's offboarding may report COMPLETE
  - Yet A may still know the emergency credential
  - No evidence of rotation or revoked access to copies
~~~

Lesson: **A person's Leaver event does not automatically revoke the ability to use a technical emergency account.** Custody, factors, and handover evidence must be managed separately.

## 17. Joiner: Adding Qualified Emergency Responders

When a new employee joins IAM/SRE/SOC, designating them as eligible to use break-glass must be a **separately approved and verified step**, never granted automatically just because they hold an "Administrator" role.

### 17.1. Recommended Process

1. HRIS/identity registry confirms the new hire, `identityId`, `workerType`, employment relationship, and `effectiveAt`.
2. Identity proofing completes to the required level.
3. IdP/SSO creates the work account and normal authentication methods.
4. Security/IAM owner determines whether the person holds **emergency responder eligibility**.
5. An authorized reviewer approves the role, target scope, and SoD conditions.
6. The employee completes training: when to use, incident reporting, custody, evidence capture, and secret handling.
7. The new hire is added to the **current responder/custodian roster**, without necessarily knowing the secret prior to use.
8. Rehearse the procedure under control; never let untrained staff use recovery credentials independently.
9. Audit and access certification re-verify eligibility periodically.

### 17.2. Preboarding Does Not Permit Retrieving Emergency Credentials

Having an IdP account prior to the start date does not entitle someone to receive break-glass factors. Check **`effectiveAt` and eligibility**, and restrict access to vaults/offline custody.

### 17.3. Is the New Hire an Account Owner or Operator?

The **accountable owner** of an emergency identity may be a team; the **operator** is the actual person acting during an incident; the **custodian** holds the access factors. Never collapse roles solely because people sit in the same department.

## 18. Mover: Role Changes Must Not Leave Old Rescue Access Behind

When an on-call responder transfers from IAM to another team, they may no longer hold administrative recovery duties. Updating HRIS/SCIM without addressing custody still leaves them knowing secrets or holding factors.

### 18.1. Mover Flow

~~~mermaid
flowchart TD
    HR["HRIS: Mover event"] --> IGA["IGA: determine new eligibility"]
    IGA --> ACCESS["Review responder list, owner, and delegation"]
    ACCESS --> CRED["Inspect accessed secrets/factors"]
    ACCESS --> ROLE["Remove obsolete emergency privileges"]
    CRED --> ROT["Rotate/rekey per policy and risk"]
    ROLE --> VERIFY["Readback / effective access verification"]
    ROT --> VERIFY
    VERIFY --> AUD["Audit: custody transfer and closure"]
~~~

### 18.2. Distinctions to Maintain

- **Removing a person's role** in an admin tool does not automatically revoke a password they already learned.
- **Changing the owner** in a registry does not automatically change the emergency credential.
- **Rotating a credential** does not prove old copies were invalidated if the target still accepts another key.
- Keeping an **account READY** may remain appropriate if the organization still needs recovery, but accountability must transfer and users must be restricted.

### 18.3. Mover During an Active Incident

If a responder experiences a Mover event mid-incident, determine **which portions of work their authority still covers**. Handover can be coordinated via the incident commander, rather than continuing to use credentials solely because a session has not yet expired.

## 19. Leaver: Blocking Access Paths for Departed Personnel

A responder/custodian Leaver event is a high-risk event for emergency access.

### 19.1. Leaver Revocation Checklist

- Remove personal entries from on-call teams, incident escalation, and emergency account custodian rosters.
- Remove vault view permissions, recovery key usage, and MFA factor administration.
- Identify **which secrets/factors the former staff member accessed**; schedule appropriate rotation/rekeying.
- Retrieve or replace physical tokens, reseal offline materials, and check permissions to modify recovery info.
- Check copies of credentials or alternate recovery methods still in effect.
- Remove privileged cloud/PAM/local account access associated with the individual.
- Revoke the Leaver's own sessions/tokens and personal credentials.
- Hand over ownership and emergency testing responsibilities.
- Reconcile **effective access capability** rather than only whether an ID is disabled.

### 19.2. Do Not Blindly Delete Shared Recovery Accounts

If an account is the **enterprise recovery identity**, a manager's Leaver event usually **does not mean deleting the account** and rendering the entire company unable to recover. Instead, **remove the person, rotate/rekey credentials, and transfer custody**, preserving rescue capability.

### 19.3. Multiple Employment Relationships

A person may end a contract with legal entity A while retaining valid responsibilities at B. Access to tenant-A must be revoked; access to tenant-B must be evaluated against the corresponding relationship and policy. Never use a shared email address to decide all entitlements.

## 20. Break-Glass and Service/Workload Accounts

**Service accounts, bots, CI/CD identities, and workload federation** carry separate privileges and should not be treated as human accounts for rescue sign-in.

### 20.1. Core Differences

| Type | Purpose | Evidence and Governance |
| --- | --- | --- |
| **Interactive emergency account** | On-call human intervenes in management plane | Operator attribution, custody, session/audit, post-review |
| **Recovery automation identity** | Executes pre-prepared recovery playbook | Workload principal, job ID, artifact hash, API audit, owner |
| **Routine service account** | Runs regular production tasks | Least privilege, credential rotation, inventory |
| **Cloud managed identity** | Workload obtains tokens to call APIs | Issuer/audience/scope, permissions at resource |
| **Break-glass script/tool** | Recovery tool, not necessarily an identity | Requires actor authentication and separate capability control |

### 20.2. When Automation Needs Emergency Privilege

An automated recovery workflow may need elevated privileges when normal control systems are down. This creates distinct risk: if automation is compromised, elevated privileges can execute **non-interactively**.

Require:

- Explicit **workload owner and resource owner**.
- Predefined incident conditions, targets, actions, and TTL.
- Controlled workload or artifact attestation.
- No long-lived global admin secrets stored in routine pipeline variables.
- API-level audit and job provenance, without assuming human session video exists.
- Safe failure testing, workflow kill switches, and post-incident review.
- Owner handover, key/trust review, and rotation when maintainers undergo Mover/Leaver.

### 20.3. Never Use Emergency Accounts as Application Identities

A production application must never routinely run on an administrator's emergency credentials for convenience. This creates **a single point of failure, hinders least privilege, complicates rotation, and obscures accountability**.

## 21. IdP/SSO, SCIM, and Break-Glass: Avoiding Two Extremes

### 21.1. Accidental Blocking by Automation

A native emergency account may need **controlled exclusions from certain policies/federation/automation** to survive expected failure modes—but never exclusion from all governance.

Examples:

- Account does not depend on SSO during an SSO outage.
- May be exempted from a conditional access rule that locks out all admins, per platform guidance.
- Not deprovisioned by SCIM for lacking an HR employee record if it is a specialized technical account.
- **Must still have an owner, inventory, credential lifecycle, monitoring, access review, and audit**.

**"Technical exception to survive outages" is completely different from "an ungoverned account."**

### 21.2. Authentication Is Not Authorization

A break-glass account signing in successfully only proves **it holds a credential accepted by the target**. It does not prove a valid incident exists or that the user is authorized.

Runbooks, custody, incident verification, and post-review serve as additional control layers. Where supported by the platform, **PDP/PEP/RBAC/ABAC** still restrict actions/resources to recovery scope.

### 21.3. SCIM Does Not Revoke Every Emergency Path

SCIM manages users/groups per target capabilities. If an emergency account is a native/local account outside SCIM, procedures require a **separate native lifecycle and reconciliation**. Never conclude all privileges are gone just because SCIM `/Users` returns inactive.

### 21.4. Sessions and Tokens

Even after a password is rotated, a previously issued **access token, cookie, API credential, or target session** may remain valid. Handle session/token revocation, short TTLs, introspection/current-state checks where supported, and inspect still-live access paths.

## 22. PBAC/RBAC/ABAC and Enforcing Emergency Access Policies

Usage conditions can be expressed via policy, while distinguishing **authority to use in an emergency** from **technical privileges inherent in a native account**.

### 22.1. Illustrative Policy Logic

~~~text
ALLOW emergency.activate WHEN
    incident.isConfirmed
    AND incident.category in allowedRecoveryScenarios
    AND responder.isCurrentlyAuthorized
    AND responder.relationship.isActive
    AND target in emergencyAccount.approvedTargets
    AND action within approvedRecoveryPurpose
    AND emergencyAccount.status == READY
    AND requiredCustodyEvidenceIsSatisfied
ELSE DENY
~~~

This pseudocode applies only while information sources and policy engines remain available. When they suffer an outage, procedures need a **pre-prepared authorized fallback**.

### 22.2. Pattern for Coordinating Online and Offline Modes

| Condition | Control Policy | Notes |
| --- | --- | --- |
| Normal IAM/PAM | JIT/PAM/PEP, manager/security approval per risk | Do not use break-glass |
| IdP/SSO down, independent credential store up | Native emergency sign-in + incident custody | Protect factors and perform post-review |
| PAM + workflow down | Offline dual control or preauthorized responder | Never fabricate online approvals |
| SIEM down | Native logs, offline journal, post-ingestion | Evidence may be PARTIAL |
| Target cannot verify identity | Do not treat login success as sufficient | Evaluate supported recovery measures |
| Suspected compromise of emergency credential | Quarantine/rotate/recover per runbook | Maintain alternate recovery option to avoid lockout |

### 22.3. Never Rely on Stale Role Claims to Protect Accounts

If a user has experienced Mover/Leaver, an `EmergencyResponder` claim in an old token cannot be the sole basis. When online sources are unavailable, the organization must maintain a **controlled, up-to-date roster/custody**; post-incident review reconciles against actual HR status.

## 23. Closing Sessions and Revoking Privileges Post-Emergency

Once recovery work completes, an emergency account or grant must not be left in an **in-use** state.

### 23.1. Layers to Check

1. **Session:** sign out, terminate RDP/SSH/console sessions, and verify no reconnects.
2. **Token:** revoke/invalidate where supported; examine residual lifetimes.
3. **Credential:** rotate/rekey or verify secrets were not exposed per policy.
4. **Temporary role:** remove entitlements added to users, groups, or workloads.
5. **Resource policy:** revert temporary openings on firewalls, IAM, ACLs, and tenants.
6. **Trust settings:** verify federation/conditional access are safely restored.
7. **Owner/delegation:** remove temporarily granted emergency coordination privileges.
8. **Automation:** stop jobs/tunnels and delete temporary artifacts/secrets no longer needed.
9. **Evidence:** record full incident details, changes, logs, outcomes, and post-review.
10. **Readiness:** test that the account remains ready for the next incident if not decommissioned.

### 23.2. Do Not Equate "Logout" with "Done"

Someone signing out of a cloud console may have created long-lived access keys or granted another admin role. **New privileges can outlive the emergency session.**

Therefore, **diff privileges and configurations before vs. after**, and inspect API audits, role grants, local accounts, and generated credentials.

## 24. Post-Incident Review, Rotation, and Secret Lifecycle

### 24.1. After Every Use

A post-use review may require:

- Verifying the incident and justification complied with policy.
- Identifying the **actual operator**, account, target, and timeframe.
- Reconciling logs and changes performed.
- Evaluating whether out-of-scope resources were accessed.
- Checking whether extra sessions/tokens/roles/credentials remain.
- Assessing credential exposure and whether urgent rotation/rekeying is needed.
- Recording rotation/change events and verifying the new setup works.
- Updating runbooks and identified weaknesses.
- Independent reviewer sign-off to close the record.

### 24.2. Rotation Is More Than Changing a Password

Components may include:

- Native password.
- Hardware security key or MFA recovery method.
- Recovery codes/seed/certificate.
- API keys or client secrets used in recovery workflows.
- SSH keys and host trusts.
- Copies of offline recovery materials.

Changing a password while leaving an old alternate factor unexamined can leave **residual access paths**. Depending on the platform, perform revocation, re-enrollment, or replacement of recovery factor sets.

### 24.3. Rotation Must Be Tested

If the emergency account cannot sign in after rotation, the organization has inadvertently broken its recovery path. Use a **controlled verification procedure** to avoid lockouts and maintain an independent fallback.

### 24.4. When Secret Compromise Is Suspected

Immediately assess who may have viewed/copied the credential, check for anomalous sign-ins, restrict usage, replace credentials/factors safely, and open a security incident per policy. Never delete original evidence before investigation.

## 25. Designing an Emergency Access Runbook

A runbook must be **executable while part of the infrastructure is failing**, not just a link to a portal that may be unreachable.

### 25.1. Sample Runbook (Without Real Credentials)

~~~yaml
runbookId: IAM-EMERGENCY-ACCESS-01
version: 3
purpose: Restore critical administrative access
scenario: SSO_OR_FEDERATION_LOCKOUT
scope:
  - identity-management-tenant
incidentRequirement:
  severity: critical
  incidentRefRequired: true
authorizedRoles:
  - incident-commander
  - emergency-responder
  - credential-custodian
approvalMode:
  normal: approved-online-workflow
  fallback: documented-offline-dual-control
authentication:
  recoveryMethodRef: controlled-recovery-custody
  mustNotDependOnFailedIdP: true
recording:
  preferred: native-audit-and-managed-session
  fallback: protected-offline-journal-and-native-logs
postUse:
  - terminate-privileged-session
  - review-changes-and-new-privileges
  - revoke-temporary-grants
  - rotate-or-resecure-credentials
  - verify-emergency-readiness
  - independent-post-incident-review
~~~

This is **sample metadata, containing no secrets or specific bypass instructions**. The `mustNotDependOnFailedIdP` property must be verified by actual testing, not mere declaration.

### 25.2. Questions a Runbook Must Answer

- Which scenarios permit activation?
- Who decides and who executes?
- When IdP/PAM/ticketing/SIEM fail, how is the right runbook located?
- Where are credential materials stored under governance (without writing secrets directly)?
- How is the operator verified?
- Which targets are allowed and which actions need extra approval?
- Is there an option if **the primary recovery path cannot be used**?
- When does it end, who reviews, and what minimum evidence must be saved?
- If a factor/custodian is lost, who is responsible for fixing the plan?
- Are expiry, newly granted privileges, unrevoked roles, and account readiness checked?

### 25.3. Runbooks May Need a Controlled Offline Copy

If all instructions live solely in a wiki requiring SSO, nobody can open them during an SSO outage. A **version- and custody-governed offline copy** can be prepared; it should not contain plaintext passwords or unnecessarily sensitive data.

## 26. Periodic Testing and Failure-Mode Drills

**An untested break-glass account should never be considered ready.**

### 26.1. Types of Testing

| Type | Objective | Safety Requirement |
| --- | --- | --- |
| **Inventory review** | Account/owner/custodian still accurate | Do not disclose secrets |
| **Authentication test** | Recovery method still works | Control duration, target, and scope |
| **Dependency outage exercise** | Rescue path works if SSO/PAM fail | Use lab/simulation or controlled test |
| **MFA/factor recovery test** | Approved option works if one factor fails | Do not destroy all working factors |
| **Privilege scope test** | Account has enough recovery rights, not excess | Do not alter production outside plan |
| **Alert test** | Usage triggers SOC notification | Distinguish tests from real incidents |
| **Audit/replay test** | Session/native logs captured and reviewable | Control evidence access permissions |
| **Rotation test** | New credential works, old one fails | Avoid lockouts |
| **Leaver/Mover test** | Former staff lose custody/ability to use | Based on identity/secret lifecycle |
| **Restore-to-normal test** | End emergency session and remove grants | Target readback and reconciliation |

### 26.2. Avoid "Tests" That Break Production

Do not deliberately break real federation or disable all administrators in production just to prove recovery works. Prioritize **labs, staging, chaos scenarios with guardrails, or drills under approved change procedures**.

For systems without full simulation environments, test at an acceptable risk level with a rollback plan and accountable owner.

### 26.3. What to Measure

- Can the account sign in using the supported fallback method?
- Does it depend on an identity provider being simulated as failed?
- How many people/devices are needed, and are they available on the on-call schedule?
- Do alerts reach accountable personnel?
- Is evidence complete without leaking secrets?
- Post-test, are privileges/sessions revoked and does the account return to READY?

### 26.4. Test Cadence

There is no universal interval for every organization. Cadence depends on **risk level, tenant/IdP change velocity, policy, on-call team, and audit requirements**. Retest after significant changes: MFA updates, federation changes, vault migrations, owner Mover/Leaver, or conditional access edits.

## 27. Hypothetical Real-World Incident: All IAM Admins Locked Out

### 27.1. Context

An enterprise uses SSO for cloud admins. During a rollout, a new conditional access policy blocks the entire administrator group from the management console. Operations cannot roll back via standard channels.

### 27.2. Response Steps

1. SOC/on-call detects numerous login denials and identifies the incident as qualifying for an emergency use case.
2. Incident commander verifies scope, logs an incident ID, and selects the approved runbook.
3. Two custodians/authorized responders (per policy) confirm the request to use the recovery identity.
4. The on-call engineer uses the **pre-prepared native fallback authentication path**, independent of the failing federation.
5. Operations are restricted strictly to locating the faulty policy and restoring the admin path.
6. Native control-plane auditing records sign-in and changes; if PAM/SIEM are unavailable, a protected journal is also maintained.
7. Once normal admins can operate, inspect temporary privileges/exceptions.
8. Close emergency sessions, handle credentials/factors, and inspect active tokens and role changes.
9. An independent reviewer examines the event, root cause, and potential abuse.
10. Perform a readiness test and return to standard JIT/PAM workflows.

**These steps are an educational scenario**, not vendor-specific operational instructions. Actual recovery details must follow organizational products, policies, and runbooks.

### 27.3. What Can Go Wrong

- Recovery password sits in a vault signed into via the broken SSO.
- Emergency account is itself blocked by the new conditional access policy.
- Factor custodian became a Leaver without handover.
- Account was deprovisioned by automation treating it as an inactive employee.
- In the rush, the operator enables admin rights for multiple groups and forgets to remove them.
- No audit exists because all logging depended on the failed PAM.
- Post-recovery, the account gets locked out by a failed MFA test with no secondary option.

The solution is not merely "keeping an admin account," but a **complete architecture for recovery, custody, privileges, evidence, and lifecycle**.

## 28. Hypothetical Scenario: PAM Outage and Target System Access

A production database needs incident remediation, yet the PAM gateway is down. A security-approved fallback access path exists.

### 28.1. Safe Approach

- Incident confirms PAM is down and why restoration cannot wait for PAM recovery.
- Verify permitted targets/operations; do not use an all-powerful account spanning unrelated DBs.
- Access via the emergency path with credential custody and actor attribution.
- Enable native DB/OS auditing within available capabilities.
- Log actions against the change/incident ID.
- After PAM recovers, close fallback privileged connections, handle DB grants/keys, and verify sessions.
- Mark evidence **PARTIAL** if normal session recording was unavailable.
- Security reviews all changes and confirms no uncontrolled direct access remains.

### 28.2. Post-Incident Risk

A direct management port opened to rescue the DB may remain open after the incident. **Temporarily opened network paths/ACLs/tunnels are also residual access**, not just accounts and passwords.

## 29. Auditing and Event Data

A sample **break-glass usage event** should enable investigating who used it, when, why, which privileges, and what resulted.

~~~json
{
  "eventType": "EMERGENCY_ACCESS_USED",
  "incidentRef": "INC-2026-1041",
  "emergencyAccountRef": "emg-cloud-tenant-a-01",
  "operatorIdentityRef": "person-1042",
  "custodianIdentityRefs": ["person-501", "person-608"],
  "targetResourceRef": "cloud-tenant-a-management",
  "recoveryScenario": "FEDERATION_LOCKOUT",
  "authorizationMode": "PREAUTHORIZED_WITH_DUAL_CONTROL",
  "sessionRef": "emg-session-771",
  "privilegeScope": ["identity-policy-recovery"],
  "startedAt": "2026-11-23T10:15:00+07:00",
  "endedAt": "2026-11-23T10:47:00+07:00",
  "nativeAuditStatus": "AVAILABLE",
  "recordingStatus": "PARTIAL",
  "temporaryGrantsRemoved": true,
  "credentialFollowup": "REVIEWED",
  "postIncidentReviewRef": "review-884"
}
~~~

This is **illustrative data**, not a standard schema. Specifically, the boolean `temporaryGrantsRemoved=true` should only be set when real evidence exists; never accept it solely from operator self-attestation without verification.

### 29.1. Decision Differs from Execution

~~~text
Break-glass approved / authorized = YES
Actual emergency login = FAILED
Restoration operation = NOT_PERFORMED
Evidence status = LOGIN_FAILURE_RECORDED
~~~

And:

~~~text
Emergency login = SUCCEEDED
Restoration operation = SUCCEEDED
Temporary admin role cleanup = INCOMPLETE
Incident status = OPEN_EXCEPTION
~~~

Never mark the entire workflow `SUCCESS` solely because sign-in eventually succeeded. **Cleanup and evidence are mandatory outputs as well.**

### 29.2. Data That Should Not Be Stored

- Passwords, OTPs, recovery codes, private keys.
- Raw access/refresh tokens, session cookies.
- Secret details about factor storage locations unless needed and protected.
- Personal data or business data unrelated to the incident.

Audit logs store **references and sufficient traceability evidence**, with appropriate encryption, access control, retention, and chain of custody.

## 30. Reconciliation After Emergency Access

**Reconciliation** proves the post-incident state matches **desired access** and leaves no residual emergency privileges.

### 30.1. Three Layers to Reconcile

~~~text
DESIRED:
  Emergency account ready, with owner and approved recovery privileges
  Temporary grants = none outside active incident
  Responder roster = current personnel
  Emergency sessions = closed

OBSERVED:
  Accounts/roles, network paths, secrets/factors, sessions/tokens
  Native/cloud IAM grants and local privileged accounts
  Credential access logs and actual audit events

EFFECTIVE:
  Can former staff still use the recovery path?
  Were new roles/tokens/tunnels/capabilities left behind?
  Is the account still usable for the next incident?
~~~

### 30.2. Classifying Drift

| Drift Type | Example | Action |
| --- | --- | --- |
| **RESPONDER_DRIFT** | Leaver still listed in custody roster | Revoke, rotate/rekey, and review |
| **PRIVILEGE_DRIFT** | Regular user retains cloud admin post-incident | Remove role, review scope |
| **CREDENTIAL_DRIFT** | Old secret/alternate factor remains valid | Rotate/revoke per risk |
| **SESSION_RESIDUAL** | SSH/RDP/browser session remains alive | Terminate and verify |
| **NETWORK_PATH_RESIDUAL** | Direct port/tunnel remains open | Close temporary path |
| **ACCOUNT_NOT_READY** | Recovery account disabled or MFA broken | Fix and retest |
| **AUDIT_GAP** | Usage lacks native evidence | Incident exception and remediation |
| **OWNER_GAP** | Custodian/owner became Leaver | Assign owner, review privileges |
| **OVER_PRIVILEGED_EMERGENCY_ACCOUNT** | Account assigned overly broad role without justification | Narrow scope and test availability |

### 30.3. When Can an Incident Be Closed?

An incident may be marked operationally recovered once the service functions. Yet **security cleanup** may remain incomplete. Separate **service restored, emergency usage closed, privilege revoked, evidence preserved, and post-review completed** so exceptions are not hidden.

## 31. Break-Glass Operational Metrics

| Metric | Meaning | Pitfall to Avoid |
| --- | --- | --- |
| **Emergency account readiness coverage** | Percentage of targets/failure scenarios with tested recovery paths | Counting accounts only |
| **Test success rate** | Drills succeeding under exact scenarios | Testing login only when all systems are healthy |
| **Dependency independence** | Recovery path does not depend on the outaged component | One shared vault/IdP for every path |
| **Unauthorized use attempts** | Uses without an incident or authority | Treating every usage as valid |
| **Usage alert latency** | Time from login to SOC/owner receiving alert | Logs with nobody acting on them |
| **Time to restore admin access** | Time from incident to safe admin path | Granting overly broad rights for speed |
| **Post-use review completion** | Uses with timely independent review | Closing case right after login |
| **Credential resecure latency** | Time from usage end to policy rotation/verification | Treating password change alone as enough |
| **JML custody revocation latency** | Time from Mover/Leaver until former user loses access | Removing only IdP group |
| **Residual privilege count** | Roles/tokens/sessions/tunnels remaining post-incident | Failing to check effective access |
| **Break-glass drift incidents** | Disabled accounts, missing factors/owners, or wrong scope | Skipping periodic drills |
| **Audit completeness** | Captures actor, target, incident, session, action, outcome | Storing secrets in logs |
| **Unplanned emergency usage** | Uses outside approved use cases | Normalizing emergency use for daily work |

No single SLA applies to all systems. Set targets based on **criticality, recovery time objectives, environment, dependencies, and platform capabilities**.

## 32. Negative Test Matrix and Failure Scenarios

| Scenario | Expectation |
| --- | --- |
| User outside responder roster requests credential | Denied, audited |
| Leaver custodian attempts old vault/token | Retrieval blocked or escalated/rotated |
| IdP outage where emergency account relies on same SSO | Test detects unready design |
| PAM outage where vault opens only through PAM | Circular dependency detected; use approved fallback |
| Primary factor lost | Protected, tested backup option exists |
| Emergency account disabled by global SCIM rule | Readiness drift alert |
| Sign-in to emergency account outside incident | Alert and handle as suspected abuse |
| Account used for routine tasks | Policy violation and remediation |
| Operator accesses wrong tenant/resource | Blocked by scope or high-level audit/exception |
| User alters `incidentRef` on client to self-justify | Backend/authority never trusts client |
| Incident commander unavailable | Defined authority fallback or deny unauthorized access |
| Recorder/SIEM fails | Native audit/offline evidence, marked PARTIAL |
| Post-emergency logout but new cloud role remains | Residual privilege detected |
| Password rotated but alternate factor still held by former staff | Full credential/factor lifecycle check |
| SSH tunnel left open after PAM outage | Detect/close network path |
| Emergency account holds running app secret | Design flaw detected; separate service identity |
| No account owner and stale contacts | Block READY status, fix owner, and test |
| Two people use shared credential concurrently | Alert, correlation, and SoD/custody review |
| Emergency passed yet exception never expired | Mandatory cleanup/reconciliation |
| Account disabled before another recovery path exists | Block decommission, evaluate continuity |
| Test restore in production causes unplanned change | Test failed; preserve evidence and improve guardrails |
| Reviewer evaluates their own high-privilege actions | Independent review per SoD |
| Account logs in successfully but lacks permission to fix config | Readiness failure; fix policy/role with approval |

### 32.1. End-to-End Test

~~~text
Approved failure scenario
 -> named responder / custodian eligibility
 -> independent credential/factor retrieval
 -> native recovery authentication
 -> minimal privileged action
 -> audit / incident correlation
 -> session closure / credential resecure
 -> cleanup temporary IAM/network grants
 -> effective access verification
 -> independent review
 -> account readiness retest
~~~

A test verifying only **sign-in** does not prove the recovery path can **repair the fault and return to a safe state**.

## 33. Design and Operations Checklist

| Question | Required Evidence |
| --- | --- |
| Are failure scenarios requiring break-glass defined? | Threat model, BCP/DR plan |
| Does the account have an owner, target scope, and clear purpose? | Emergency identity inventory |
| Does recovery work when IdP/SSO fail? | Dependency map and test |
| Can credentials be retrieved when PAM/vault fail? | Approved custody fallback |
| Is a strong, available auth method/factor in place? | Factor readiness test |
| Is there a plan if a custodian or device is lost? | Backup custody test |
| Is the responder list current per JML? | Identity/HRIS roster |
| Are permissions and SoD enforced under normal conditions? | Policy/approval runbook |
| Is there a solution when online approval cannot be used? | Offline/preauthorized authority |
| Are admin privileges limited to recovery goals? | Role/permission mapping |
| Is the account prevented from routine automation use? | Service account inventory |
| Do all usages and factor/role changes trigger alerts? | Native/cloud audit and SOC delivery |
| Are logs captured when SIEM/session recording fail? | Native/offline evidence |
| Are actor/custodian/technical account distinguished? | Incident correlation IDs |
| Are evidence retention and protection in place? | Access controls, audit policy |
| Is the runbook version-governed and reachable during outages? | Offline-safe instructions |
| Has federation/conditional access lockout been tested? | Exercise evidence |
| Is the account verified not disabled by faulty automation? | SCIM/IAM exclusion review |
| Are newly created tokens/sessions/roles checked post-incident? | Post-use diff |
| Are temporary SSH tunnels and firewall rules handled? | Target/network reconciliation |
| Is rotation/rekeying performed if secrets/factors were exposed? | Credential follow-up record |
| Are alternate recovery methods protected? | Recovery method inventory |
| Does an independent person perform post-incident review? | Incident review approval |
| Are there SLAs for residual privileges and exceptions? | Owner/remediation tracking |
| Is retesting scheduled after major changes/custodian Leaver? | Readiness change triggers |
| Before decommissioning, is a replacement recovery path tested? | Replacement verification |
| Are restored/closed/verified states separated? | Incident workflow states |

## 34. Common Misconceptions

1. **"Break-glass is an admin account used whenever you want speed."** Only for authorized emergency scenarios.
2. **"An account signing in via the failing SSO can still rescue SSO."** Proper independence is required.
3. **"Putting passwords in a wiki for all admins is safe and convenient."** Credential custody requires protection.
4. **"Strong passwords eliminate the need for other risk controls."** Monitoring, SoD, and post-review are still needed.
5. **"No MFA is mandatory for every break-glass account."** Prefer strong, independent methods wherever possible.
6. **"Dual control automatically increases availability."** It can become a single point of failure if responders are unreachable.
7. **"Emergency accounts should be exempt from all IAM governance."** Technical exceptions still need owners, audits, and reviews.
8. **"SCIM disabling other users means emergency accounts were handled."** Native accounts have their own lifecycle.
9. **"A Leaver no longer knows the credential because they lost email."** Secrets may have been copied.
10. **"Rotating the password ends all tokens/sessions."** Sessions, keys, and alternate factors must be handled.
11. **"When using break-glass, every action is valid."** Scope and purpose still apply.
12. **"System recovery means the incident is finished."** Cleanup, reconciliation, and post-review remain.
13. **"No recording means no audit is needed."** Native logs and offline evidence still matter.
14. **"Any root account is break-glass even without an owner/runbook."** That is merely an ungoverned high-privilege account.
15. **"Using emergency accounts for CI/CD is simpler."** It mixes human recovery with service workloads.
16. **"Two accounts sharing one broken factor count as redundancy."** Redundancy must account for failure domains.
17. **"During an MFA outage, drop all authentication policies."** Select a controlled fallback instead.
18. **"Long-unused accounts can be deleted without testing replacements."** That can destroy recovery capability.
19. **"Having a login audit proves exactly who acted."** Shared accounts require attribution/custody evidence.
20. **"Automated alerts alone are sufficient."** Recipients, response workflows, and reviews are required.

## 35. Self-Assessment Questions

1. How does a break-glass account differ from PAM/JIT and regular admin accounts?
2. Name three incidents within emergency scope and three scenarios where it should not be used.
3. Why does storing recovery credentials solely in an SSO-protected vault create a circular dependency?
4. Does independence mean dropping MFA? Explain.
5. Which roles can participate in custody, operations, and post-incident review?
6. Why must account lifecycle, responder JML, and credential lifecycle be managed separately?
7. When a custodian experiences a Mover event to another department, which permissions and factors must be reviewed?
8. When a responder experiences a Leaver event, why is disabling the IdP account insufficient?
9. Why should a shared emergency account not be immediately deleted when its creator leaves?
10. How do you prevent an emergency account from becoming a routinely running service account?
11. In a cloud tenant, what signs indicate the emergency path might be blocked by conditional access itself?
12. Which fields should an audit table include to link an actor to a technical emergency account?
13. How does native auditing differ from PAM session recording?
14. Someone logs out after creating a new access key: what must the closure procedure address?
15. Does rotating a password automatically revoke access tokens or other recovery factors?
16. What test proves an account can recover from a federation outage rather than merely signing in when SSO is healthy?
17. What must be done when both SIEM and ticketing are unavailable?
18. Why must temporary network/tunnel permissions be checked after service restoration?
19. What risks arise from an emergency account holding standing global admin privileges?
20. Outline the minimum post-use review steps.
21. Which sources are included in desired-vs-observed privilege reconciliation for break-glass?
22. Why is "100% break-glass login test success" insufficient to prove recovery capability?
23. When credential exposure is suspected, how should evidence preservation and rotation be handled?
24. Describe the risks of dual control when only one person holds a backup factor.
25. Define the criteria to transition an account from `POST_USE_REVIEW` back to `READY`.

## 36. Key Takeaways

A **break-glass account** is a **pre-prepared, protected, and tested emergency access identity or account** used to restore administrative control when normal paths such as **IdP/SSO, MFA, federation, or PAM** are unavailable. It differs from daily administrative accounts in its **exceptional usage purpose, fallback authentication/custody design, authority, scope limits, monitoring, and post-incident review**.

In **Joiner–Mover–Leaver** identity management, simultaneously govern **the emergency account, responders/custodians, credentials/factors, temporary privileges, sessions/tokens, and resource access**. **IdP/SSO** handles standard authentication, **SCIM/APIs** manage supported accounts/entitlements, **RBAC/ABAC/PBAC and PEPs** restrict actions where available, while **PAM, native audit, incident evidence, and reconciliation** detect abuse and residual privileges. To operate safely, the rescue mechanism must be **independent of the failure point it recovers without standing outside security governance**. Closing an incident is not merely regaining sign-in access—it requires **revoking temporary access paths, securing credentials, verifying zero residual privileges, preserving evidence, and confirming the account remains ready for the next emergency**.
