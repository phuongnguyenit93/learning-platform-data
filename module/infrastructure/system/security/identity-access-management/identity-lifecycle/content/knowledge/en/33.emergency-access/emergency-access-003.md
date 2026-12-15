# Emergency Access Activation Conditions in the IAM Identity Lifecycle

> **Chapter: Emergency access.** **Activation conditions** define **when** a subject is permitted to open an **emergency access** path (commonly called break-glass), **who** is eligible to use it, **which privileges and resources** are permitted, **what evidence** is mandatory, and **when** emergency access must terminate. This is a fallback mechanism for pre-defined organizational scenarios when **normal access paths cannot meet a response need of sufficient severity**—not an unconditional privilege or a convenience bypass around approvals. In the IAM Identity Lifecycle, activation conditions must align with **Joiner–Mover–Leaver**, identity sources, IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM/PIM, auditing, and residual privilege revocation.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **emergency incidents**, **sufficient activation conditions**, **veto conditions**, **continuation conditions**, and **termination conditions** for emergency access.
2. Design an **activation policy** covering severity, impact, unavailability of normal paths, identity eligibility, authority, scope, approval, expiry, and evidence.
3. Recognize scenarios that **justify activation** versus those that **should not activate**, including IdP/PAM outages, production recovery, security incidents, work deadlines, and drills.
4. Distinguish **activating an emergency account, activating an emergency role/entitlement, issuing temporary credentials, and opening a privileged session**.
5. Analyze the risk of **concurrent MFA/SSO/PAM failures**, design a controlled independent recovery path, and avoid a `permit-all` fallback.
6. Apply **least privilege, time-bound access, SoD, JIT/JEA**, JML condition checks, and machine identities.
7. Build an activation, PEP/target verification, closure, post-review, testing, and evidence-backed audit workflow.

## 1. Opening Problem: When May the Glass Be Broken?

Suppose a production payment service goes down and operations needs to fix configuration. The standard workflow requires signing in via the IdP, completing multi-factor authentication, and requesting time-bound role activation in PAM/PIM.

Two superficially similar cases **should not yield the same outcome**:

| Scenario | Context | Can Emergency Access Be Activated? |
| --- | --- | --- |
| **A — Critical incident, normal path unusable** | Production stops processing payments; IdP/PAM is unavailable; the designated responder confirms and needs a specific recovery action. | **Potentially yes**, if policy is met and an independent, sufficiently privileged, recorded, and controlled recovery path exists. |
| **B — Planned work lacking approval** | Engineer needs to deploy a new release; the approval workflow still works, they just want to skip waiting. | **No**, unless an emergency policy is genuinely triggered by an independent risk event. |
| **C — SSO fails without urgent impact** | Staff want to view a routine dashboard during a brief SSO glitch. | **Not by default**; an outage alone is insufficient to open elevated privileges. |
| **D — Admin account compromise detected** | Admin sessions are suspected hijacked; response team needs rights to isolate affected resources. | **Potentially yes** via dedicated response path if emergency identity, channel, and device are trusted. |
| **E — Approved drill** | Team tests emergency account usability on schedule within safe boundaries. | **Potentially yes under drill mode**, never treated as a real incident or used to expand privileges. |

**Core point:** a severe incident is a **signal to evaluate**, not the sole sufficient condition to Permit. Activation requires **a combination of conditions** with no veto condition present.

## 2. How Do Emergency Access, Break-Glass, and Privileged Access Differ?

| Term | Explanation | Relationship to Activation Conditions |
| --- | --- | --- |
| **Emergency access** | Capability to use a special access path to resolve defined emergency situations. | Requires trigger, eligibility, scope, time bound, audit, and closure. |
| **Break-glass** | Fallback model/measure when routine access processes fail or cannot meet critical situations. | Does not mean bypassing all guards; conditions must be predefined. |
| **Privileged access** | Rights with high impact on systems, data, or other identities. | May follow normal flows (PAM/JIT) or emergency flows. |
| **JIT/PIM activation** | On-demand elevation of privileged roles, typically time-bound and approved. | Not every JIT activation is an emergency. |
| **Emergency account** | Account prepared to support recovery paths when routine components fail. | May exist continuously, yet usage must be restricted, alerted, and post-reviewed. |
| **Emergency entitlement** | Emergency role/permission allowed only when policy permits. | Scope and duration must still be checked even if account sign-in succeeds. |
| **Emergency session** | Session performing response operations. | Must bind to person/workload, resource, scenario, and termination mechanism. |

An emergency account may be **pre-created and securely stored** so it does not rely on failing systems; that differs from **being allowed to use it arbitrarily at any time**. On other platforms, emergency roles are granted just-in-time without needing a separate account. Design must match **actual target capabilities**.

### Do Not Equate an ACTIVE Account with Activated Emergency Access

~~~text
accountExists           = true
accountUsableForRoutine = false per policy
emergencyAuthorized     = false before activation conditions are met
emergencySessionActive  = false

When incident meets conditions:
    emergencyAuthorized = true per workflow
    emergencySessionActive = true if authentication and guards pass

After termination:
    emergencyAuthorized = false
    emergencySessionActive = false or handled per policy/target capability
~~~

These states are **conceptual**, not a specific system specification. Some platforms technically allow an emergency account to sign in at any time; in that case, out-of-band protections such as custody, alerts, anomalous usage checks, and post-incident reviews are essential.

## 3. Five-Layer Activation Condition Model

A sound design separates:

1. **Trigger condition:** an emergency situation of a defined type exists with impact requiring response.
2. **Necessity condition:** routine paths are unavailable or cannot meet response needs within risk bounds, and no lower-privilege option can reasonably suffice.
3. **Eligibility/authority condition:** the requesting human/workload matches the authorized roster, has trusted identity evidence, and is not revoked under JML.
4. **Scope/control condition:** scope, duration, resources, action types, authentication, SoD, monitoring, and approval/compensating controls meet policy.
5. **Termination/review condition:** an owner, expiry/resolution event, session/credential invalidation workflow, and independent post-review exist.

### Illustrative Decision Expression

~~~text
CAN_ACTIVATE =
    emergencyTriggerVerified
    AND necessityEstablished
    AND actorIdentityTrustedAndEligible
    AND authorityCoversIncidentAndResource
    AND requestedScopeWithinEmergencyPolicy
    AND requiredIndependentControlSatisfied
    AND workableAuthenticationAndCustodySatisfied
    AND activationWindowValid
    AND noMandatoryVeto
~~~

This expression is not RBAC/ABAC, XACML, or PAM syntax. Depending on the scenario, some conditions may be **pre-approved in advance** and activated via an offline emergency procedure, but that must be designed **before the incident occurs**. Never silently drop conditions when a verification service fails.

### Distinguishing "Necessary," "Sufficient," and "Veto"

| Type | Example | Impact |
| --- | --- | --- |
| **Necessary condition** | Valid incident ID or incident evidence confirmed by an authorized response channel. | Without it, normal activation lacks sufficient basis. |
| **Necessary but not sufficient** | IdP is down. | Does not automatically open GlobalAdmin privileges. |
| **Sufficient per combined policy** | Critical incident + normal path unavailable + eligible responder with authority + valid scope/TTL + mandatory controls met. | Can activate the exact role/scope. |
| **Veto condition** | Account is Leaver, actor unverified, or resource outside permitted scope. | That emergency path must not be used. |
| **Stop condition** | Incident closes, time expires, owner revokes, suspected credential leak, or signs of abuse. | Stop privileges, contain/revoke, and post-review per policy. |

## 4. Event Signals: Potentially Valid Activation Causes

### 4.1. IdP/SSO Disruption

If federated sign-in is unavailable and the organization must restore a critical component, an **emergency sign-in path** may be permitted to avoid total administrative lockout. However, distinguish:

- IdP fails, yet production needs no immediate privileged intervention.
- IdP fails, preventing repair of trust or authentication configurations.
- SSO fails for one SaaS app, while the SaaS retains a dedicated local admin path.
- Network issue blocks IdP from one region while another path remains secure.

**An outage is only an availability condition**; it does not prove the requester holds authority or should receive broad privileges.

### 4.2. PAM/PIM or Privileged Workflow Unavailability

A PAM/PIM failure can block JIT activation, vault checkout, or session brokering. Determine:

1. Is there a genuine response operation requiring privileges?
2. Is there a lower-risk normal/standby path?
3. Does issuing emergency credentials depend on the very PAM that failed?
4. Are there independent controls ensuring attribution and post-incident logs?
5. Is there a way to bound scope/actions and revoke once PAM recovers?

**Never use `PAM_TIMEOUT => ADMIN_PERMIT`.** A timeout cannot serve as proof of approval.

### 4.3. Severe Production Incident

For example, a database control plane fails, connectivity to critical systems drops, or security configuration must be restored to avoid prolonged disruption. Signals may include **service impact severity, customer blast radius, integrity loss, or allowable recovery time**.

Opened privileges should tie to a **specific remediation task**, such as restarting a service or restoring a project configuration—not default organization-wide admin rights.

### 4.4. Security Incident

When suspecting IAM administrator compromise, loss of key control, or urgent resource isolation needs, emergency paths can help responders:

- Revoke suspected compromised tokens/sessions per platform capability.
- Lock a hijacked trust or role.
- Block dangerous operations and restore trusted authentication paths.
- Preserve/collect necessary evidence per response procedures.

An **account/device/channel suspected of compromise is not a trusted source to self-confirm emergency activation**. Verify via an independent channel and identity per defined playbooks.

### 4.5. Disaster Recovery and Administrative Lockout

When the primary environment fails and recovery must operate outside a failed dependency, policy may allow emergency accounts/credentials in the fallback mechanism. Activation must accompany **recovery authority, disaster recovery zone scope, logging, and safeguards against creating unauthorized trusts**.

### 4.6. Drills, Verification, and Periodic Testing

A drill is a **distinctly planned type of activation**; decide beforehand:

- Approved date/time and test environment or harmless production actions.
- Participating actors, observers, and expected alerts.
- Which privileges may be exercised and which actions are forbidden.
- How to confirm production data is unaltered outside test targets.
- How to close sessions, reseal/rotate credentials, and generate reports.

Never use **fake incident codes** to open privileges beyond approved drill scope.

## 5. Ineligible Scenarios and Indicators of Abuse

| Signal | Why Insufficient or Risky | Better Handling |
| --- | --- | --- |
| "I forgot to request access before the deadline." | Not a confirmed system emergency. | Normal access request/JIT or valid urgent approval. |
| "My manager is on leave." | Missing approver does not prove emergency. | Authorized delegation/escalation. |
| "SSO was slow for a moment." | Outage not tied to critical intervention need. | Incident triage and lower-privilege option. |
| "The primary admin resigned so I need the old password." | Using a Leaver's account or shared secret violates JML. | Transfer owner and use prepared emergency account/role. |
| "I'm a senior engineer." | Tenure does not prove current authority. | Verify identity, roster, scope, and policy. |
| "No ticket now, I'll add it later." | Lacks evidence and invites abuse. | Minimum emergency record via fallback channel, post-reviewed per policy. |
| "PDP didn't answer so just Permit." | Fail-open without risk verification. | Dedicated rescue path with pre-designed guards and logging. |
| "Give me GlobalAdmin right away for speed." | Scope disproportionate to need. | Bound actions, resources, duration, and sessions. |
| "The break-glass account can still sign in." | Technical capability is not authorization to use. | Activate only per playbook with anomaly alerts. |

**Activation conditions must never be described vaguely as "when needed."** Every emergency type needs clear enough criteria, decision-makers, and applicability scope for independent inspection.

## 6. Severity, Impact, and Necessity

An activation policy may classify incident levels, though names like **SEV-1, SEV-2...** are internal conventions rather than mandatory industry standards.

| Illustrative Level | Impact | Example Decision |
| --- | --- | --- |
| **Critical / SEV-1** | Critical service down, major security control lost, or high risk of severe harm. | Priority emergency path may be considered, with authority and limits still mandatory. |
| **High / SEV-2** | Major degradation while normal paths or workarounds remain available. | Evaluate necessity; normal JIT/approval may still be required. |
| **Medium / SEV-3** | Incident has standard handling options within acceptable timeframes. | Typically does not open emergency privileges. |
| **Low / Routine** | Maintenance, scheduled changes, convenience access. | Normal workflow. |

A SEV-1 **does not automatically grant rights to every responder**. Verify they belong to the **permitted incident team/role**, and match the tenant, resource, and task.

### The Necessity Test Asks Three Questions

1. **Is there a genuine response need?** Verify clear impact and objective, not just an unverified automated alert.
2. **Can routine paths respond fast enough and safely?** If JIT, a backup operator, or a valid delegated approver is available, consider them first.
3. **Is there a less privileged path?** A controlled service-restart API may be preferable to opening GlobalAdmin rights.

**Necessity** should be recorded as an incident-linked justification, not an unsupported checkbox.

### Emergency Activation Differs from Emergency Change

An incident may require an **emergency configuration change** while the executor still signs in through normal PAM. In that case, **emergency change approval** can happen without activating a break-glass account.

Conversely, an **IdP outage** may require emergency sign-in to fix trust, yet gives no justification for that person to deploy an unrelated production change. Separate **system entry privileges** from **permission to perform specific changes**.

## 7. Eligibility: Who Is Permitted to Activate?

A responder needs a **trusted identity and current authority**. Some systems assign emergency accounts to a small list of pre-designated staff; others activate roles via PAM/PIM when policy is met.

### Recommended Eligibility Attributes

| Attribute | Authoritative Source | Reason |
| --- | --- | --- |
| `identityId` / `principalId` | IAM identity registry or workload registry. | Avoid mistaking people or services. |
| `lifecycleStatus` | HR/contract source and IAM. | Do not grant rights to Leaver/Suspended violating policy. |
| emergency responder assignment | Owned incident response roster. | Proves the person belongs to the assigned response team. |
| resource/tenant authority | Resource owner, platform owner, security policy. | Prevent using a role in one tenant to open another tenant's resources. |
| approved emergency capability | PAP/IGA/PAM policy, pre-approved. | Only actions prepared for that scenario. |
| credential/custody eligibility | Vault or independent custody mechanism. | Prevent arbitrary users from retrieving emergency secrets. |
| current incident relation | Incident commander or authorized runbook. | Binds user to an actual incident. |
| authentication assurance | IdP or approved independent recovery path. | Protects subject verification during outages. |
| last review/expiry | IAM/IGA, owner registry. | Removes people designated long ago who no longer hold duties. |

### Check by Identity, Not by Account Name

~~~text
HR identity         : HRIS:EMP-2041
IAM identity        : IAM:ID-2041
Normal IdP account  : issuer-a/sub-88
Privileged login    : cloud-tenant-b/admin-2041
Emergency custody   : escrow-authorized/ID-2041
~~~

These identifiers belong to **different namespaces**. Reliable account correlation is mandatory; a single email or username cannot infer authorization across every emergency account.

### Separation of Duties at Activation

For sensitive privileges, the organization may require **two independent people**: a requester/activator and a confirmer; or dual custody of credentials. However, the mechanism must remain practical while IdP/PAM are down.

- One person using two admin accounts is **not two independent people**.
- An approver who became a Leaver, lost ownership, or lost authority does not count as a valid vote.
- Dual control can occur over backup channels/devices if the primary approval system is the failing component.
- If a threat demands immediate action and cannot wait for online approval, a specific **preapproved emergency procedure** and pre-approved compensating/post-review controls must exist.

**Never use a rule like "if nobody responds, the requester self-approves"** for emergency privileges.

## 8. Activation Condition Scope: Minimal Resource, Action, and Time

An emergency decision should never be represented by a flag `emergency=true` unlocking the entire system. Define **binding scope**.

| Scope Dimension | Example | Control |
| --- | --- | --- |
| **Tenant/organization** | `tenant-b` | Never infer `tenant-a`. |
| **Environment** | `production/payment` | Staging grants do not carry over to production. |
| **Resource** | service `payment-gateway-01` | Do not grant entire cluster if one service suffices. |
| **Action** | `config.read`, `service.restart` | Do not add `iam.policy.write`, `secret.export`. |
| **Data sensitivity** | Metadata only, no raw PII | Limit readable/exportable data. |
| **Session** | One identified response session | Prevent uncontrolled multi-location credential reuse. |
| **Time window** | 30 minutes, bounded extensions | No infinite auto-extend. |
| **Network/device** | Admin path/device meeting emergency profile | Do not open from suspected compromised machines. |
| **Maximum privilege** | Scoped `ServiceOperator` | Never auto-escalate to `GlobalAdmin`. |
| **Incident binding** | `INC-2026-411` | Do not use for unrelated work. |

### Approved Privilege Is the Intersection of Constraints

~~~text
effectiveEmergencyScope =
    intersection(
        incidentRequiredActions,
        actorEmergencyAuthority,
        resourceOwnerAllowedScope,
        emergencyPolicyMaxScope,
        targetAvailableEnforcement
    )

activationEndAt =
    min(
        incidentApprovedWindowEnd,
        credentialOrRoleExpiration,
        emergencyPolicyMaxDuration,
        anyCurrentIdentityContractBoundary
    )
~~~

This is a mental model; not every platform supports automatic role intersection. If a target only offers an all-powerful admin role, recognize the **actual scope is broader than desired**, assess the risk, apply compensating controls, and document limits rather than claiming false least privilege.

### Extending Emergency Privileges

If the window expires while the incident remains open, **do not extend indefinitely**. Extensions should:

1. Verify the incident still requires intervention.
2. Check the responder remains eligible with no JML change.
3. Reassess actions/resources and narrow privileges where possible.
4. Obtain valid authority per extension policy.
5. Issue new tokens/sessions/credentials as applicable, recording audit and the new deadline.

## 9. Evidence and Justification Prior to Activation

Emergency systems must balance two demands: **sufficient evidence** and **no single dependence on the failing system**.

### Minimum Emergency Activation Record

| Field | Content |
| --- | --- |
| `activationId` / `correlationId` | Unique identifier for the activation event. |
| `incidentId` / `incidentSource` | Incident and verification source (online/offline). |
| `severity` / `impact` | Impact level and justification for emergency. |
| `normalPathFailureEvidence` | Evidence why standard paths cannot meet the need. |
| `necessityJustification` | Why a lower-privilege path was not used. |
| `responder identityId` | Designated human/workload. |
| `authority/approval reference` | Decision basis and mechanism. |
| `requested action/resource/tenant` | Exact scope. |
| `startAt`/`endAt` | Time window and mandatory termination timestamp. |
| `authentication/custody control` | Verification type and credential custody. |
| `session/credential reference` | Reference only, **never record secrets**. |
| `expected audit channel` | Monitoring location and compensating control if log system fails. |
| `exit/verification owner` | Who closes and verifies privileges were revoked. |

### Sample JSON Record

~~~json
{
  "activationId": "EA-2026-0042",
  "incidentId": "INC-2026-0411",
  "incidentType": "IDENTITY_PROVIDER_OUTAGE",
  "severity": "CRITICAL",
  "necessity": "RESTORE_IDENTITY_TRUST_CONFIGURATION",
  "normalPathStatus": "UNAVAILABLE_CONFIRMED",
  "actorIdentityId": "IAM:ID-2041",
  "emergencyAuthorityRef": "RECOVERY-RESPONDER-TENANT-B",
  "target": "IdentityPlatform:tenant-b",
  "allowedActions": ["trust.read", "trust.restore"],
  "requestedAt": "2026-12-01T09:00:00+07:00",
  "expiresAt": "2026-12-01T09:30:00+07:00",
  "approvalMode": "PREAPPROVED_OFFLINE_DUAL_CONTROL",
  "status": "REQUESTED"
}
~~~

This is an **illustrative schema**, not a standard OAuth/OIDC/SCIM or PAM vendor format. During outages lacking ticketing, the record can be created via an **approved fallback channel** and synced post-incident while preserving original timestamps and sources.

### Do Not Demand Impossible Evidence

If an IdP outage blocks access to ticketing, policy must not require every activation to be confirmed **exclusively through that IdP-backed ticketing system**. Instead, design **degraded-mode** evidence: incident logs/controlled communication channels, pre-signed offline responder rosters, prepared authority, and mandatory post-review.

**Degraded-mode does not mean zero evidence.** It is an alternative, bounded, and independently sourced verification mechanism.

## 10. Dependency Failure: Ensuring the Rescue Path Is Truly Independent

An emergency path that works when routine paths fail **must eliminate shared dependencies capable of crippling both**.

### Dependency Failure Diagram

~~~mermaid
flowchart TD
    I["Normal admin"] --> S["SSO / IdP"]
    S --> M["IdP-based MFA"]
    M --> P["PAM/PIM activation"]
    P --> T["Target resource"]
    E["Emergency responder"] --> C["Preauthorized custody<br/>and identity verification"]
    C --> B["Independent emergency path"]
    B --> T
    X["Incident control / audit"] -.-> C
    X -.-> B
    X -.-> T
~~~

This diagram is a **logical model**; "independent" does not automatically mean the account lacks MFA. It means **dependencies prone to concurrent failure** are understood and controlled. For instance, if the IdP is the failing component, an MFA flow that only triggers after SSO on that same IdP will not enable recovery.

### Dependency Analysis Table

| Failing Dependency | If Emergency Path Also Depends On It | Risk | Design Option |
| --- | --- | --- | --- |
| Primary IdP | Emergency account must sign in via same IdP | Lockout. | Fallback/local authentication path per platform capability, with strong custody. |
| Primary PAM | Emergency secret fetched only from failing vault | Cannot check out credential. | Approved, protected, independently tested escrow/custody mechanism. |
| Primary network | Single VPN traverses failing zone | Cannot reach target. | Alternate recovery network/path within threat model. |
| Ticket/approval app | Requires online ticket before emergency login | Cannot generate evidence on time. | Auditable incident record and authority via fallback channel. |
| Central logging | Single logging pipeline fails | Loss of visibility or monitoring. | Protected local/alternate logs and post-recovery reconciliation. |
| Primary MFA device | Single authenticator only | Designated person cannot sign in. | Approved secure backup authenticator/recovery profile. |

### Do Not "Fix" an Outage by Opening Uncontrolled Paths

Approaches like **disabling all authentication, sharing root passwords in chat, turning off logging, or granting indefinite GlobalAdmin** might restore a function quickly but create unacceptable risk. Fallback paths must be **prepared and tested in advance**, not improvised mid-incident.

## 11. Authentication and Custody: Verifying the Activator

An emergency path must be both **available** and **sufficiently trustworthy regarding identity**. For critical privileged actions, prioritize phishing-resistant authentication or equivalent controls suited to the platform and anticipated dependencies.

### Specific Scenarios

- **IdP works, PAM fails:** IdP/phishing-resistant MFA may still verify identity, while an approved fallback session/credential path is used.
- **IdP fails:** a prepared independent login path may be needed; authentication cannot depend completely on the failing IdP.
- **MFA device lost:** emergency recovery must rely on defined proofing/dual control, never on a helpdesk trusting an unverified phone call.
- **Suspected account compromise:** do not trust a session or recovery channel suspected of hijacking to activate emergency access.
- **Shared recovery credentials:** if built-in accounts cannot be avoided, enforce custody, individual attribution, checkout tracking, and post-use rotation.

### Safeguarding Credentials

| Control | Reason |
| --- | --- |
| Restrict who can access | Reduces risk of unauthorized emergency secret use. |
| Valid escrow/vault/storage device | Prevents secrets sitting in chats/wikis/source code. |
| Dual custody when risk demands | Prevents unilateral retrieval and use. |
| Identify actual operator when using shared accounts | Provides evidence of who acted. |
| Never log passwords, keys, MFA seeds | Prevents the audit system itself from leaking secrets. |
| Post-use rotation/reseal per policy | Reduces reuse risk of exposed credentials. |
| Backups and drills | Prevents undiscovered single points of failure. |

**An account with strong MFA does not automatically hold emergency authority.** Authentication answers **who is signing in**; activation must answer **whether they are allowed to use those privileges for this incident and resource**.

## 12. SoD, Multi-Party Authorization, and Alternate Conditions

Emergencies create pressure to skip approval steps. Yet SoD remains critical where one individual could **manufacture an incident, grant themselves privileges, and erase evidence**.

### Control Options

1. **Preapproved responder roster + dual custody:** two people with distinct roles unlock/access credentials together; remains viable when the approval app fails.
2. **Independent authorization:** incident commander or security officer approves scope via a still-working trusted channel.
3. **Bounded emergency role:** policy pre-approves using certain actions without per-instance online approval, in exchange for alerting and post-review.
4. **Segregation of actions:** the operator cannot concurrently edit/delete audit logs or self-ratify sensitive transactions.
5. **Compensating review:** independent post-execution inspection reconciling sessions/commands/target changes.

### No Single Two-Person Rule Fits Every Emergency

In urgent rescue situations, requiring live contact with two approvers can destroy recoverability. The organization must **tier conditions in advance**:

| Situation | Illustrative Control Direction |
| --- | --- |
| Workflow system operational, confirmation time exists | Independent pre-use approval. |
| Workflow fails, backup communication channel works | Preapproval policy + dual control over backup channel. |
| Critical incident with no online channels | Pre-signed custody and emergency runbook, alerts/local audit where feasible, mandatory post-review. |
| Non-urgent incident, approver missing | Do not open emergency; use valid escalation. |

Specific criteria must reflect **organizational risk acceptance**. Never permit an open fallback letting the requester unilaterally decide all sensitive privileges.

## 13. Activation Conditions Under RBAC, ABAC, and PBAC

RBAC tells **who holds the emergency responder role**. ABAC adds **resource, environment, time, and incident signals**. PBAC governs and combines those rules into explicit decisions.

### Illustrative Policy

~~~text
PERMIT emergency.trust.restore WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.hasApprovedRole("IdentityRecoveryResponder")
    AND incident.status == CONFIRMED_ACTIVE
    AND incident.type == IDENTITY_PLATFORM_OUTAGE
    AND incident.severity meets emergencyPolicyThreshold
    AND incident.normalRecoveryPath == UNAVAILABLE
    AND subject.assignedToIncident(incident.id)
    AND target.tenantId in subject.emergencyApprovedTenants
    AND requestedAction in policy.allowedRecoveryActions
    AND now within policy.activationWindow
    AND requiredCustodyOrApprovalSatisfied
    AND trustedEmergencyAuthenticationSatisfied
    AND NOT anyMandatoryVeto

ELSE: NO_PERMIT
~~~

This is **pseudo-policy**, not product syntax. In offline mode, certain attributes must be pre-issued/verified beforehand or via backup channels. **Never treat client-supplied incident/severity claims** as authoritative sources.

### Necessary Hard Guards

~~~text
DENY emergency.* if actor is not reliably identified
DENY emergency.* if actor is Leaver/no longer eligible per policy
DENY emergency.* if resource is outside permitted tenant/environment
DENY emergency.* if activation expired or revoked
DENY emergency.* if credential/session is identified as compromised
DENY action outside approved recovery scope
~~~

Enforcement varies by architecture. For an offline account with broad technical rights, some guards **cannot be enforced automatically on every action**; residual risk must be disclosed and paired with **custody, procedure, monitoring, and post-review**. Never claim "Deny guaranteed" if the actual PEP cannot check the condition.

### Evaluating Sufficient Data

| Result | Meaning | Appropriate Behavior |
| --- | --- | --- |
| **Permit** | Policy conditions met and enforceable. | Use strictly within scope, duration, and obligations. |
| **Deny** | Prohibiting guard applies or conditions fail. | Block access. |
| **NotApplicable** | Outside the evaluated policy's scope. | Do not auto-open rights; default deny/other approved route. |
| **Indeterminate** | Cannot evaluate due to error or missing attributes. | Do not auto-Permit; use authorized recovery path if predefined. |

These result names relate to policy models like XACML, not necessarily every system's API. Most importantly, never turn **data-source errors** into **justification for granting privileges**.

## 14. Emergency Access Activation State Machine

A state machine separates **considered, approved, actually activated, in use, and terminated**.

~~~mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> TRIAGED: Verify incident and impact
    TRIAGED --> REJECTED: Insufficient trigger/necessity
    TRIAGED --> ELIGIBILITY_CHECKED: Policy-aligned need exists
    ELIGIBILITY_CHECKED --> REJECTED: Insufficient identity/authority/SoD
    ELIGIBILITY_CHECKED --> AUTHORIZED: Scope, custody, approval met
    AUTHORIZED --> ACTIVATING: Issue session/credential/privilege
    ACTIVATING --> ACTIVE: Target confirms access path
    ACTIVATING --> FAILED: Cannot activate safely
    ACTIVE --> CLOSING: Expired/incident closed/revocation
    ACTIVE --> CLOSING: Suspected abuse/compromise
    CLOSING --> REVOKE_PENDING: Revoke role/session/credential
    REVOKE_PENDING --> VERIFIED_CLOSED: Readback + verify boundary
    REVOKE_PENDING --> PARTIAL_FAILURE: Unhandled access path remains
    PARTIAL_FAILURE --> REVOKE_PENDING: Retry/containment
    VERIFIED_CLOSED --> POST_REVIEWED: Post-review and remediation
    POST_REVIEWED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
~~~

These states are a **reference model**, not a standard enum. An emergency account may exist and hold rights before reaching `ACTIVE` due to platform limitations; in that case, track **actual usage times** alongside workflow state.

### State Transition Rules

| Transition | Precondition | Behavior on Failure |
| --- | --- | --- |
| DETECTED → TRIAGED | Incident identified from trusted source. | No privileges granted yet. |
| TRIAGED → ELIGIBILITY_CHECKED | Trigger + necessity met; resource and task identified. | REJECTED or await assessment. |
| ELIGIBILITY_CHECKED → AUTHORIZED | Identity, authority, SoD, and custody met. | REJECTED/REVIEW. |
| AUTHORIZED → ACTIVE | Valid, trustworthy credential/session/role path. | FAILED; never treat "requested" as "active." |
| ACTIVE → CLOSING | EndAt, incident resolved, owner revoke, or compromise signal. | Begin immediate revocation per policy. |
| REVOKE_PENDING → VERIFIED_CLOSED | Verify effective access no longer within scope. | PARTIAL_FAILURE; continue containment. |

**Never leave ACTIVE as a state with no exit.** Every activation must know its **deadline, closer, binding stop conditions, and verification method** at creation time.

## 15. End-to-End Activation Flow: From Incident to Privileged Session

Policy conditions only help if **each system** fulfills its responsibility. The following flow assumes a trusted response channel exists; when a component fails, the organization uses a **pre-prepared alternate path**, never skipping user or privilege verification.

~~~mermaid
sequenceDiagram
    actor R as Responder
    participant IR as Incident Coordinator
    participant IAM as IAM / Emergency Policy
    participant C as Custody / Alternate Channel
    participant T as Target PEP / Platform
    participant A as Audit / Verification
    R->>IR: Report incident, impact, needed actions
    IR->>IR: Verify severity, necessity, ownership
    IR-->>IAM: Incident authority, scope, window
    IAM->>IAM: Eligibility, JML, SoD, emergency policy
    alt Automated path operational
        IAM->>T: Activate scoped emergency role/session
    else Primary IdP/PAM unavailable
        IAM-->>C: Apply preapproved offline policy
        C->>C: Identity proofing + custody/dual control
        C->>T: Use protected emergency login/credential
    end
    T-->>R: Bounded session/access per capability
    R->>T: Justified recovery operations
    T-->>A: Audit/alternate protected evidence
    IR->>IAM: Incident resolved or endAt reached
    IAM->>T: Close/revoke privileges, sessions, credentials
    T-->>A: Target readback + effective access verification
    A-->>IR: VERIFIED / PARTIAL_FAILURE + post-review
~~~

### Control Points at Each Stage

| Stage | Mandatory Condition | Signal Requiring Investigation |
| --- | --- | --- |
| **Incident triage** | Verify source, impact, and necessity. | Activation solely because requester said "urgent" without evidence. |
| **Authorization** | Responder holds active authority, matching resource, scope, and window. | One person granting themselves all tenants or acting outside incident. |
| **Credential/session establishment** | Authentication and custody channel prepared for outage type. | Secret sent in chat or ownerless account used. |
| **Execution** | Bounded actions, monitored, with transaction guards where needed. | Disabling logging, creating hidden accounts, opening unlimited privileges. |
| **Termination** | Incident closed/expired/revoked → trigger revocation. | Nobody owns session closure or silent extensions occur. |
| **Verification** | Read back grants, sessions/tokens, and resource state per scope. | Reporting done solely because a connector returned success. |
| **Post-review** | Compare actions taken against goal, reason, and evidence. | Missing audit or evidence deleted by the operator. |

### Behavior After Successful Activation

**Completing activation does not mean every operation is allowed.** During a recovery session, APIs or target devices must still enforce action and resource policies where architecture permits. If the emergency path is an all-powerful built-in admin lacking granular PEPs, apply **action monitoring, explicit procedures, and compensating controls**; never assume scope is automatically restricted.

## 16. Activation Decision Matrix by Cause and Constraints

| Scenario | Trigger Verified? | Necessity? | Reasonable Scope | Illustrative Decision |
| --- | --- | --- | --- | --- |
| IdP down; must repair federation so systems work | Yes | Yes, no normal path left | Repair related IdP trust/config | Can ACTIVATE with eligible responder. |
| PAM down; production healthy with no immediate fix needed | PAM outage exists | Not established | No emergency action | Do not ACTIVATE. |
| Cloud compromise incident; must revoke malicious keys | Yes from response channel | Yes | Lock affected identity/trust, specific resources | Can ACTIVATE via trusted channel/device. |
| Routine deployment delayed awaiting approval | No | No | Deployable, not an emergency | Do not ACTIVATE; normal escalation. |
| TERMINATED employee knows backup secret | Outage may exist | Lacks eligibility | Any privilege | DENY per policy and rotate/contain credential. |
| Eligible responder requests GlobalAdmin for one-namespace fault | Yes | Yes | Namespace/operator suffices if target supports | Narrow scope or require escalated risk review. |
| Incident ended yet session stays open | Historical trigger existed | No longer exists | No remaining response actions | TERMINATE/REVOKE. |
| Approved drill on sandbox resources | Test mode active | Yes per drill goal | Sandbox/no destructive actions | ACTIVATE strictly per drill runbook. |
| System offline and cannot read online incident register | Evidence via fallback channel | Requires evaluation | Pre-prepared offline route only | May follow preapproval/custody; never auto-Permit. |
| Responder suspected of session hijack | Incident exists | Protection needed | Do not use suspected compromised session | REJECT compromised session; use alternate identity channel. |

**This table does not replace organizational policy.** At the same severity, one target type may offer very narrow emergency operations while another supports only full admin; risk decisions must reflect **actual technical privileges**.

### "Manual Override" Still Needs an Owner

Occasionally an incident coordinator must grant privileges when automated policy cannot evaluate due to missing sources. A **manual emergency decision** requires:

1. Pre-approved authority and trigger types.
2. Evidence of actor, incident source, and necessity via a trusted channel.
3. Minimal scope and explicit duration.
4. Logging of decision and executor, including offline.
5. Post-recovery reconciliation of policies, sessions, grants, and audit.

An out-of-band decision must never become a **permanent new privilege**.

## 17. Joiner: Conditions to Become Eligible to Activate Emergency Access

A newly hired **Joiner** on an operations team should not inherently receive break-glass credentials just by joining an Operations group.

### Onboarding Conditions for Emergency Responders

- Identity proofing and account linking complete.
- HR/contract status eligible as of `startAt`; never activate prior to effective date unless policy explicitly provides an onboarding exception.
- Assigned **incident responder duties** and the specific resources they are permitted to recover.
- Proof of policy-required training/drills before accessing credentials.
- Resource/security owner approves eligibility—not merely a general manager.
- Enrollment of authentication methods, admin devices, or fallback custody properly prepared.
- No unresolved SoD conflicts.
- Evidence and scope recorded in the **emergency roster/authority registry**.

### Pre-Provisioning Example

~~~text
Joiner identity created: 2026-11-27
HR startAt:             2026-12-01 09:00 +07:00
Responder roster:       preapproved, activation not before startAt
Emergency credential:   sealed and not yet released to joiner

Result before startAt:
    cannot activate emergency privilege

Result after startAt:
    still needs valid incident trigger + necessity + scope/controls
~~~

**Registered eligibility does not equal an automatic emergency session.** Even after the start date, a responder can only use the emergency path when actual activation policies are satisfied.

### If a Joiner Is Canceled

When HR cancels a hire or postpones `startAt`:

1. Update the roster/authority from the authoritative event source.
2. Remove early-granted eligibility/close custody paths.
3. Block stale onboarding jobs from issuing sessions/roles.
4. Verify the target account was not used before the valid date.
5. Retain audit of the prior approval decision without using it to justify activation.

## 18. Mover: When a Responder Changes Role or Scope of Responsibility

**Mover** can alter **business permissions, resource scope, responder rosters, managers, approvers, and credential access**. The risk is retaining both old response access and new access, or still possessing emergency secrets after leaving those duties.

### Role-Change Scenario

Lan transfers from IdentityOps to FinanceOps:

| Privilege/Access Path | Before Mover | Desired State After Mover |
| --- | --- | --- |
| Identity emergency responder eligibility | Permitted to recover IdP tenant B | Revoke if duties ended. |
| Finance application role | None | Grant per Finance duties with separate approval. |
| Emergency credential custody | Permitted checkout/access | Remove custody; evaluate resealing/rotation if secret was known. |
| PAM privileged activation | Eligible `IdentityRecoveryAdmin` | Revoke eligibility and corresponding active grants. |
| Old cloud token/session | May still be valid | Block within policy boundary. |
| Open incident task | Assigned to Lan | Transfer to a newly authorized responder. |

### Review Two Kinds of "Authority"

1. **Access authority:** permission to use resources once activated.
2. **Activation authority:** permission to decide/open an emergency path when an incident occurs.

A Mover might lose direct admin rights yet retain **permission to open the emergency secret vault**. This is dangerous residual access because a single fabricated incident or control flaw could re-enable admin privileges.

### Detecting SoD Conflicts During Mover

Someone holding **emergency admin activation authority** while also able to **modify incident evidence/approval policies** can create an abuse vector. Analyze **toxic combinations**, especially:

- Self-declaring an incident and self-approving escalation.
- Retrieving credentials and deleting audit logs.
- Editing responder rosters and adding oneself.
- Modifying policy guards and deploying to production.

**Never retain old eligibility solely because "it hasn't been used yet."** Activation capability is latent privilege and must be reviewed like a high-risk entitlement.

## 19. Leaver, Suspension, Rehire, and Contractor: Veto Conditions

### Leaver

When a responder leaves the organization:

1. HR/contract source emits a **Leaver** event with trusted `effectiveAt` and `sourceVersion`.
2. IAM revokes responder assignment, emergency eligibility, and vault/custody access.
3. IdP/SSO and SCIM/API/PAM process accounts, Groups, roles, activations, and sessions per scope.
4. Evaluate emergency credentials/secrets the person knew: rotate, reseal, or change protections per policy.
5. Search for active emergency sessions, tokens, SSH keys, local emergency accounts, or non-IdP vendor credentials.
6. Transfer ownership of incidents/playbooks/resources to active staff.
7. **Readback and verify effective access** per defined boundaries.

**Leaver overrides historical approvals/activations** whenever policy forbids departed staff from using resources. If a session/credential remains usable because a target cannot revoke immediately, classify and track it as **residual access** rather than reporting completion simply because the roster was updated.

### Suspension

A **SUSPENDED** status must generally **lock or restrict emergency eligibility** per policy, even if an account is preserved for investigation. Exceptions allowing a suspended individual to perform recovery are high-risk scenarios and must never be permitted by default.

### Rehire

When an employee returns, never automatically restore previous emergency credential rights, responder roles, approvals, or exceptions. Re-verify identity, current role, and re-grant eligibility through current workflows.

### Contractor/Vendor

For partners authorized for product recovery:

| Condition | Required Check |
| --- | --- |
| Internal sponsor | Accountable internal owner exists. |
| Contract status/`endAt` | Relationship active and access window stays within contract end. |
| Tenant/resource scope | Restricted to contracted/authorized systems. |
| Named identity | Actions attributable to specific people, no casual password sharing. |
| Emergency purpose | Incident genuinely relates to vendor-supported systems. |
| Strong authentication/custody | Commensurate with risk and dependencies. |
| Monitoring and termination | Audited, session-controlled, and revoked at contract end. |

Never give a vendor organization-wide GlobalAdmin when they only need to recover a specific supported service.

## 20. Emergency Access for Service Accounts and Workload Identities

Not all emergency activity is interactive human work. Systems may use **backup recovery services, disaster recovery automation, control-plane agents, or recovery pipelines** triggered during incidents.

### Differences from Human Responders

| Aspect | Human Emergency Responder | Emergency Workload |
| --- | --- | --- |
| Identity | IAM person and linked accounts. | Workload/service principal with dedicated namespace. |
| Authority | Roster, resource ownership, incident role. | Service owner, platform owner, workflow policy. |
| Authentication | MFA/passkey/credential custody per target. | Workload federation, mTLS, short-lived credentials. |
| Trigger | Incident commander and response need. | Trusted-source event/controller with gating. |
| Scope | Resource/action/tenant per human actions. | API audience, workload identity, environment, resource. |
| Termination | Revoke sessions, roles, and credentials. | Stop jobs, revoke trust/role/tokens, rotate secrets if needed. |
| Audit | Real person and account used. | Workload ID, source pipeline, service owner, initiating human. |

### Additional Conditions for Automation

1. Triggering events originate from an **authoritative source**, not an unauthenticated webhook.
2. Workloads have a **defined recovery purpose**, avoiding sharing routine deployment identities when risk is high.
3. Privileges apply only to the environment, cluster, project, and target needing restoration.
4. Prevent a pipeline from **self-authoring incident conditions to grant itself admin** where SoD forbids it.
5. Credentials carry appropriate audience, expiry, and trust conditions.
6. Controls exist to stop/revoke when the incident closes or anomalous behavior appears.
7. Service owner and runbook remain valid even if the engineer who operated it becomes a Leaver.

### Example

~~~text
Trigger:
    disasterRecoveryController confirms region-a unavailable

Allowed:
    workload:dr-restorer
    action: restore.snapshot
    target: production/region-b/database-payments
    maxDuration: emergencyPolicyMaxDuration
    evidence: signed event + recovery plan + service owner

Not allowed:
    iam.assignGlobalAdmin across all tenants
    indefinite reusable API key issued to any CI runner
~~~

Identifying **trusted trigger sources** is vital: if a workflow can be invoked arbitrarily to unlock admin secrets/roles, it becomes a privilege escalation path.

## 21. Sessions, Tokens, Credentials, and When Conditions Expire

An activation `endAt` is the **expiry of the authorization decision**, not automatic invalidation of every issued token/session/credential—especially across multi-vendor environments.

### Windows of Privilege to Distinguish

| Window | Meaning | Risk |
| --- | --- | --- |
| **Approval/authorization window** | Policy allows activation during this timeframe. | A worker may execute an expired decision if unchecked. |
| **Role/JIT activation window** | Privileged role is active on the platform. | May be improperly extended or have direct entitlements left. |
| **Session window** | SSH/RDP/console/app session remains live. | Sessions can outlive activation. |
| **Token lifetime** | Access token/certificate remains accepted. | Self-contained tokens are not blocked when a role is removed. |
| **Credential lifetime** | Password/key/secret can still sign in. | Shared/built-in secrets remain usable post-incident. |
| **Incident validity window** | Incident is verified active. | Incident closes while privileges stay active. |

### Time Controls

- **Risk-based short TTLs:** limit privilege lifetime, without claiming every target kills sessions instantly.
- **Revalidation for sensitive actions:** check current lifecycle, incident, and grant state where possible.
- **Session kill/revocation:** apply per target capability; verify actions are actually blocked.
- **Credential rotation:** especially evaluate when static or shared/built-in emergency secrets were used.
- **Refresh token handling:** revokes ability to mint new tokens, without inherently invalidating existing access tokens.
- **Cleanup and reconcile:** handle temporary roles, ACLs, trusts, SSH keys, local accounts, and remnants of emergency changes.

### Stale Token After Incident Closure

~~~text
Incident closes:       10:20
JIT role revoked:      10:21
JWT access token exp:  10:45

If Resource Server checks only signature/exp and trusts old role claims:
    Some actions may still Permit until 10:45.

If policy requires immediate blocking:
    revocation/introspection/authorization lookup or guards
    must be enforced at the API, within platform support.
~~~

**Revoking privileges on a dashboard is not proof of effective revocation.** Measure and define the **residual window**.

## 22. Ending Activation: Mandatory Stop Conditions

An activation policy is incomplete if it defines only **how to start**.

### Termination Triggers

1. Coordinator/owner confirms the incident is **resolved** or the emergency path is unnecessary.
2. **`EndAt`/TTL** is reached, regardless of incident status; continuing requires a separate extension review.
3. The activator undergoes **Mover/Leaver/Suspended** or loses responder assignment/authority.
4. Role, resource, tenant, or scope is adjusted and no longer applies.
5. Indicators of **credential/session compromise or out-of-scope use**.
6. Normal paths recover and policy mandates returning to standard methods.
7. A mandatory control can no longer be sustained, e.g., the device becomes untrusted.
8. Owner triggers emergency revocation or orders a lockdown.

### Privilege Closure Workflow

~~~mermaid
flowchart TD
    A["Incident resolved / TTL / Revocation signal"] --> B["Stop new emergency activations"]
    B --> C["Close/revoke active role & broker session"]
    C --> D["Revoke/rotate credentials, tokens, trust<br/>according to target capabilities"]
    D --> E["Remove temporary ACL, local accounts,<br/>policy overrides, grants"]
    E --> F["Readback target + verify effective access"]
    F --> G{"Revocation boundary met?"}
    G -->|Yes| H["VERIFIED_CLOSED"]
    G -->|No| I["PARTIAL_FAILURE + containment<br/>owner + retry"]
    H --> J["Evidence review, credential reseal,<br/>post-incident actions"]
~~~

### When Immediate Revocation Is Impossible

Some built-in accounts, offline credentials, or service tokens are hard to revoke immediately without disrupting systems. In those cases:

- Specify **which access paths cannot yet be invalidated**, abuse likelihood, and remaining lifetime.
- Apply feasible containment: narrow network reachability, schedule safe credential replacement, block actions at PEP if available.
- Assign an owner, deadline, and compensating controls; never falsely mark `VERIFIED` closed.
- Plan architectural upgrades to reduce risk for future incidents.

## 23. Handling Race Conditions and Stale Activation Decisions

In asynchronous systems, HR, incident, and IAM events can arrive out of order:

~~~text
09:00 INC-411 confirmed ACTIVE
09:01 responder Lan approved for 30-minute emergency
09:04 HR Mover event revokes Lan's responder role
09:05 old activation job retries after network timeout

Required:
    the old activation approval must not re-grant Lan emergency role
    if current lifecycle/authority no longer permits.
~~~

### Concurrency Scenarios

| Race | Risk | Mitigation |
| --- | --- | --- |
| Incident closes while grant provisions | Session opens after emergency ends. | Revalidate incident/version before commit; compensate if already granted. |
| Actor Leaver while token issues | Token issued to ineligible person. | JML check at issuance and target enforcement. |
| Two people fetch a shared emergency credential concurrently | Unknown who acted; custody broken. | Serialized checkout/attribution; design-level controls. |
| Approver loses authority while task awaits | Approved by unauthorized person. | Revalidate identity/authority at decision commit. |
| Request edited from namespace to GlobalAdmin | Approval applied to different scope than reviewed. | Request version/hash, reapproval. |
| Role-creation job times out then retries | Duplicate grant or role outlives TTL. | Idempotency key, readback, expiry guard. |
| Incident ID reused or replayed | Reopens emergency grant without new incident. | Unique activation ID, incident binding, anti-replay. |
| Two policy versions differ between PAM/target | Privileges used under obsolete rule. | Policy version audit, rollout, and reconciliation. |

### Versioning Must Not Rely Solely on Timestamps

An event can have an **`effectiveAt`** earlier than **`receivedAt`**; HR, IAM, and incident systems may version across distinct namespaces. Define **authoritative sources, event ordering, and conflict resolution rules**. Never blindly pick the latest-arriving event as "most accurate" if it is a stale retry.

## 24. Pseudocode: Evaluating Activation and Revocation Conditions

Pseudocode highlights **business conditions and trust boundaries**; it is not production code for PAM, SCIM APIs, or any specific policy engine.

### Evaluating an Activation Request

~~~text
requestEmergencyActivation(actorAuthn, incidentRef, targetRef, action):
    actor = resolveTrustedIamIdentity(actorAuthn)
    if actor unresolved or actorAuthn is untrusted:
        return BLOCK_UNVERIFIED_IDENTITY

    incident = loadVerifiedIncidentOrApprovedOfflineEvidence(incidentRef)
    target = loadTrustedTarget(targetRef)
    if incident unresolved or target unresolved:
        return BLOCK_INDETERMINATE

    if not incident.isActiveOrApprovedDrill:
        return DENY_NO_VALID_TRIGGER
    if not incident.impactMeetsActivationPolicy:
        return DENY_INSUFFICIENT_IMPACT
    if not normalPathFailureOrNecessityEstablished(incident, target):
        return DENY_NORMAL_PATH_AVAILABLE

    lifecycle = loadCurrentAuthoritativeLifecycle(actor.identityId)
    authority = loadCurrentEmergencyResponderAuthority(actor.identityId)
    if lifecycle not eligible or authority not valid:
        return DENY_NOT_ELIGIBLE
    if not authority.covers(incident.type, target, action):
        return DENY_OUT_OF_SCOPE
    if violatesMandatorySoD(actor, incident, action):
        return DENY_SOD

    controls = selectPreapprovedActivationControlProfile(
        incident.failureMode, target.riskTier
    )
    if not verifyAuthenticationCustodyAndIndependentControls(controls):
        return BLOCK_CONTROLS_NOT_SATISFIED

    grantScope = narrowestApprovedScope(actor, incident, target, action)
    grantEndAt = minimumAllowedExpiry(
        incident.endAt, authority.endAt, policy.maxDuration
    )
    if grantScope empty or grantEndAt <= now:
        return DENY_INVALID_SCOPE_OR_WINDOW

    activation = recordVersionedActivationAndIncidentBinding(
        actor.identityId,
        incident.id,
        target.id,
        grantScope,
        grantEndAt,
        authority.version,
        incident.version
    )
    return ACTIVATE_SCOPED_PATH_WITH_READBACK(activation)
~~~

### Executing Grant Provisioning Post-Approval

~~~text
activateEmergencyGrant(job):
    current = loadCurrentIncidentIdentityAndAuthority(job)
    if current.versionSupersedes(job.version):
        return SUPERSEDED_NO_GRANT
    if not current.incidentActive:
        return DENY
    if not current.actorEligible:
        return DENY
    if not current.approvedScope.contains(job.requestedScope):
        return DENY
    if job.endAt <= now:
        return DENY

    result = provisionIdempotently(job)
    observed = readBackGrantAtTarget(result)

    if not observed.matchesApprovedScope:
        revokeOrContainUnexpectedGrant(result)
        return PARTIAL_FAILURE

    recordAuditWithoutSecrets(job, observed)
    return ACTIVE_VERIFIED_FOR_GRANTED_SCOPE
~~~

### Closure and Post-Incident Review

~~~text
closeEmergencyActivation(activationId, closureTrigger):
    activation = loadCurrentActivation(activationId)
    if activation already VERIFIED_CLOSED:
        return IDEMPOTENT_PRIOR_RESULT

    blockNewUseOfActivation(activation)
    revokeGrantsSessionsTokensAndCredentialsWhenSupported(activation)
    removeTemporaryOverridesAndTrust(activation)
    actual = readBackAllRequiredTargetPaths(activation)

    if actual.meetsRevocationBoundary:
        markVerifiedClosed(activation, actual, closureTrigger)
        scheduleIndependentPostIncidentReview(activation)
        return VERIFIED_CLOSED

    markPartialFailure(activation, actual.unverifiedPaths)
    assignContainmentOwnerAndDeadline(activation)
    return PARTIAL_FAILURE
~~~

### A Key Limitation

If the entire IdP/PAM/PDP stack is unavailable, `loadCurrentAuthoritativeLifecycle` cannot execute normally online. In that scenario, **the offline path must possess an attested eligible roster and fallback update/revocation mechanisms**. Never silently simulate `ACTIVE` or `APPROVED` for any account.

## 25. Emergency Access Activation Condition Test Matrix

Testing should use **authorized accounts and environments**, following runbooks and avoiding destructive actions. Production drills require dedicated change/risk approval.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| EA-A01 | Verified IdP outage, eligible recovery responder, valid scope. | Activates exact fallback path and audits. |
| EA-A02 | Outage exists but no emergency action is needed. | Does not auto-activate privileges. |
| EA-A03 | Unapproved routine deployment; requester selects emergency. | Blocked, routed to normal approval. |
| EA-A04 | Incident severity below threshold, lacking necessity. | Deny/review per policy. |
| EA-A05 | Real incident yet actor not on responder roster. | Disallows activation. |
| EA-A06 | Responder is TERMINATED or SUSPENDED. | Prevents using that emergency account/role. |
| EA-A07 | Pre-registered Joiner prior to `startAt`. | Cannot activate before effective date. |
| EA-A08 | Mover lost IdentityRecovery responder role. | Old authority rejected; custody/JIT removed. |
| EA-A09 | Rehire with historical emergency assignment. | Does not auto-restore old eligibility. |
| EA-A10 | Contractor `endAt` passed. | Cannot activate even if local account remains. |
| EA-A11 | Requester asks for GlobalAdmin when `service.restart` suffices. | Scope reduced or unjustified escalation blocked. |
| EA-A12 | User holds tenant A authority, requests tenant B target. | Cross-tenant request blocked. |
| EA-A13 | Primary MFA/SSO fails; fallback depends on same IdP. | Test detects non-independent rescue path. |
| EA-A14 | Recovery credential resides only inside failing PAM. | Do not claim recovery available; design fallback custody. |
| EA-A15 | Approval app unusable yet offline channel is prepared. | Offline path applies preapproval and stores evidence. |
| EA-A16 | Requester is also required independent approver via another account. | SoD blocks self-approval. |
| EA-A17 | Credential suspected compromised. | Credential not used; containment/rotation and trusted alternate route. |
| EA-A18 | Incident closed when activation job retries. | No new grant; superseded. |
| EA-A19 | JIT `endAt` expired before target provisions privilege. | Do not provision privilege. |
| EA-A20 | Emergency extension when incident is no longer active. | No auto-extend; blocked/closed. |
| EA-A21 | Extension during active incident after actor underwent Mover. | Revalidate authority; reject stale approval. |
| EA-A22 | Resource Server accepts old access token after revocation. | Residual access detected per boundary. |
| EA-A23 | SCIM Group removed successfully yet app-local admin remains. | Do not report VERIFIED; handle local path. |
| EA-A24 | Built-in emergency account has shared password without attribution. | Audit flags missing user attribution; requires compensating controls. |
| EA-A25 | Automation receives forged webhook to unlock secrets. | Does not activate; validates trigger source/trust. |
| EA-A26 | Staging recovery workload calls production out of scope. | Deny per environment/audience/trust. |
| EA-A27 | Preapproved drill on sandbox. | Only defined actions, alerted, closed, and verified. |
| EA-A28 | Drill accidentally modifies production out of scope. | Test FAIL, incident/containment and post-review. |
| EA-A29 | Grant API times out after creating role. | Idempotent retry with readback; no duplicate grant. |
| EA-A30 | Two workers concurrently activate/close same request. | No privilege survives closure; version/transaction guard. |
| EA-A31 | Central logging outage during emergency. | Protected fallback evidence reconciled post-recovery. |
| EA-A32 | User runs action outside allowed actions in emergency session. | PEP blocks if supported; else logs guard gap/violation. |
| EA-A33 | API returns Deny yet admin action caused side effects. | Test FAIL; fix authorization ordering. |
| EA-A34 | Emergency role revoked yet SSH/RDP session stays open. | Do not mark `REVOKED_VERIFIED` when policy requires blocking sessions. |
| EA-A35 | Emergency role scoped to tenant B yet a trust allows assuming tenant A. | Escalation path detected; assess actual scope. |
| EA-A36 | Stale authority cache snapshot after Leaver. | Never auto-Permit; enforce freshness/revocation. |

### Gherkin

~~~gherkin
Feature: Emergency access activation is conditional and lifecycle-aware

  Scenario: Verified outage permits only scoped recovery
    Given a critical IdP outage is independently confirmed
    And normal privileged recovery is unavailable
    And Lan is an eligible recovery responder for tenant B
    And the required emergency custody controls are satisfied
    When Lan requests emergency trust restoration
    Then only the approved trust restoration scope is activated
    And the activation has an expiry and auditable incident binding

  Scenario: An outage alone is insufficient to grant GlobalAdmin
    Given the PAM service is temporarily unavailable
    And production services do not require emergency intervention
    When a user requests unrestricted GlobalAdmin access
    Then activation is denied or routed to ordinary approval
    And no privileged grant is created

  Scenario: A mover cannot reuse obsolete emergency eligibility
    Given Lan was a recovery responder for the identity platform
    And a trusted Mover event removed that duty
    When an old emergency activation job retries
    Then no new emergency grant becomes effective
    And stale authority is logged as superseded

  Scenario: Leaver blocks an existing emergency access path
    Given an emergency session was created for a human responder
    And an authoritative Leaver event becomes effective
    When the responder tries a protected administrative operation
    Then access is denied according to the revocation policy
    And remaining sessions and credentials are reconciled

  Scenario: A closed incident cannot silently extend privileges
    Given an emergency role was active for incident INC-411
    And the incident is now resolved
    When the role activation window expires
    Then the workflow closes and revokes the emergency grant
    And residual access is not reported as verified until checked
~~~

### Verify Beyond Status Codes

An endpoint returning HTTP 403 while having altered config **before the PEP check** is a bug. For recovery commands, read back resource state, check authoritative diffs, and test token/session privileges afterward. If a test requires destructive actions, use **staging/sandbox or reliable dry-runs**, avoiding unauthorized production disruption.

## 26. Auditing and Monitoring Activation

### Must Answer Three Traceability Questions

1. **Why activated?** Which incident, what impact, and why were normal paths insufficient?
2. **Who and under what authority?** Responder, approver/authority, custody/identity verification, scope, and duration.
3. **What was done and is it truly closed?** Which sessions/actions changed what, which credentials were rotated, and do effective privileges remain?

### Illustrative Event

~~~json
{
  "eventType": "IAM_EMERGENCY_ACCESS_ACTIVATED",
  "activationId": "EA-2026-0042",
  "incidentId": "INC-2026-0411",
  "responderIdentityId": "IAM:ID-2041",
  "target": "IdentityPlatform:tenant-b",
  "allowedActions": ["trust.read", "trust.restore"],
  "incidentEvidenceRef": "incident-record-0411",
  "necessity": "PRIMARY_IDP_AND_NORMAL_RECOVERY_UNAVAILABLE",
  "authorityRef": "RECOVERY-RESPONDER-TENANT-B",
  "policyVersion": "emergency-access-v7",
  "activationMode": "OFFLINE_DUAL_CUSTODY",
  "issuedAt": "2026-12-01T09:00:00+07:00",
  "expiresAt": "2026-12-01T09:30:00+07:00",
  "targetGrantRef": "recovery-session-88",
  "status": "ACTIVE",
  "correlationId": "ea-42-inc-411"
}
~~~

A closure event should reference the same `activationId` and record **revoke request, target observation, effective access verification, `verifiedAt`, credential rotation, and post-review owner**.

Never log **passwords, private keys, recovery seeds, intact tokens, session cookies**, or unnecessary sensitive data. Session recordings can contain customer data/secrets; restrict viewing permissions, retention, and applicable policies.

### When Should Alerts Fire?

- Emergency account signs in **outside any recorded activation**.
- Account is used **without a valid incident** or after incident closure.
- Actions outside runbook resource/action scope.
- Emergency login from unusual devices, networks, or regions per threat model.
- Built-in/shared credential used from two unusual locations.
- Repeated activations or extensions beyond limits.
- Someone attempts to alter approval policies, disable logging, or delete trails.
- Responder is no longer ACTIVE or emergency roster entry was revoked.
- After closure, tokens, JIT roles, or local sessions remain operational.

If the primary alerting channel depends on the failing IdP/logging, pre-design **alternate logging/alerting or post-recovery verification**. Any lack of real-time alerting must be recognized as **residual risk**.

### Operational Metrics

| Metric | What to Understand |
| --- | --- |
| **Activation count by incident type** | Which incidents use emergency paths; is it abused for routine tasks? |
| **Unjustified activation attempts** | How many requests fail necessity or scope? |
| **Break-glass logins without incident binding** | Indicators of out-of-process usage? |
| **Mean time to recovery access** | Is the emergency path truly ready when normal paths fail? |
| **Responder/owner freshness** | How many roster members retain valid authority/JML status? |
| **Scope overgrant incidents** | Were privileges ever opened wider than approved actions/resources? |
| **Activation duration and extensions** | Do elevated privileges last longer than necessary? |
| **Emergency session revocation lag** | After incident closure, how long until tokens/sessions stop working? |
| **Unverified closure rate** | How often are tickets closed without proving access ended? |
| **Credential rotation/reseal compliance** | Are emergency secrets handled post-use per policy? |
| **Drill success and dependency failures** | Can rescue paths work under simulated IdP/PAM/network failures? |
| **Independent post-review completion** | Are actions and audit trails independently reviewed? |

Never optimize a single metric like **"activation must take under X seconds"** by dropping mandatory controls. Balance **availability, identity assurance, privilege scope, stop conditions, and accountability**.

## 27. Practice Scenarios

### Scenario A — IdP Outage with Recovery Path Depending on Same IdP

**Context:** IdP is down. A long-standing cloud emergency admin account still forces SSO through that same IdP.

**Question:** Are activation conditions met?

**Analysis:** Trigger/necessity may exist, but **the recovery path is unready** due to a shared dependency. Design an approved fallback auth path, custody/identity verification, and drills; do not expose admin passwords publicly to "fix" it.

### Scenario B — PAM Outage Without Any Response Need

**Context:** PAM is slow and vault checkout fails, yet business systems work normally. An employee wants server access to view routine logs.

**Question:** Should break-glass be activated?

**Analysis:** No **necessity** exists. Log a PAM incident and resolve via normal operations; do not activate emergency admin out of convenience.

### Scenario C — Mover Responder Retains Secret Retrieval Access

**Context:** Minh transfers to Finance yet still has permission to check out Identity Platform emergency credentials.

**Question:** Which control is missing?

**Analysis:** Mover failed to revoke **activation authority/custody**. Remove from roster/vault groups, evaluate known credentials, revoke JIT eligibility, and read back.

### Scenario D — Incident Closes, JWT Still Holds Privileges

**Context:** Incident closes at 10:20. PIM role is revoked at 10:21, yet a JWT remains accepted by the API until 10:45.

**Question:** Can `VERIFIED_CLOSED` be marked at 10:21?

**Analysis:** Not if policy requires termination earlier. Verify Resource Server/revocation boundary, containment, and measure the residual window.

### Scenario E — Leaver Previously Knew Emergency Password

**Context:** An administrator leaves the organization, yet a shared emergency password has not been rotated.

**Question:** Have emergency privileges been revoked?

**Analysis:** Roster removal is insufficient. Assess credential exposure, rotate/reseal safely, block local paths, and verify actual access.

### Scenario F — Break-Glass for Security Incident on Suspected Compromised Device

**Context:** An operator wants to use a laptop suspected of compromise to open the emergency console.

**Question:** Are identity and device verification conditions met?

**Analysis:** Insufficient. Use a trusted channel/device per playbook; avoid sending credentials into suspected compromised machines or sessions.

### Scenario G — Repeated Extensions Without Review

**Context:** A 30-minute emergency access grant is extended repeatedly for two days via an "extend" button requiring no incident assessment.

**Question:** Where is the risk?

**Analysis:** Emergency becomes standing privilege. Limit extension counts/durations, revalidate incident/actor/scope, require approval, and enforce a hard stop.

### Scenario H — Automation Receives Forged Alert

**Context:** A recovery bot grants cloud admin upon receiving a webhook with `severity=critical` without verifying the sender.

**Question:** Is this a valid trigger?

**Analysis:** No. Self-declared severity from an unverified source does not create emergency authority; validate/sign sources, follow incident workflows, and bound scope.

### Scenario I — All-Powerful Built-In Account, Policy Permits One Action

**Context:** Target only has a built-in super-admin lacking granular scope. Incident needs a single trust setting fixed.

**Question:** Can privileges be claimed least-privilege?

**Analysis:** No. Acknowledge technical overprivilege, require compensating controls such as dual custody, command monitoring/post-review, session/channel restrictions, and a plan to reduce reliance on all-powerful accounts.

### Scenario J — Leaver Occurs While Emergency Activation Job Queues

**Context:** Responder becomes a Leaver before the emergency role-grant job finishes. The job retries once the target recovers.

**Question:** What must be blocked?

**Analysis:** Grants based on stale approvals/rosters are superseded. The worker must revalidate lifecycle and authority at execution time, never re-granting after Leaver.

### Scenario K — Drill Activated Without Closing

**Context:** Engineering tests emergency credentials in sandbox and leaves sessions/temporary rights open post-test.

**Question:** Did the drill succeed?

**Analysis:** Incomplete. Testing must include timeout/revocation, readback, credential resealing/rotation per policy, alerts, and post-review—not merely signing in.

### Scenario L — Conflating Emergency Change with Emergency Access

**Context:** Production faces an incident. The team can still sign in via normal PAM, yet requests opening the break-glass account because the change needs urgent approval.

**Question:** Is opening break-glass mandatory?

**Analysis:** No. Use normal privileged access paired with the **emergency change process**. Use emergency access only when its own necessity criteria are met.

## 28. Self-Check Questions

**1. Is an IdP outage alone enough to turn on emergency GlobalAdmin for any engineer?**

No. Specific response need, valid identity and authority, scope, controls, time bounds, and absence of veto conditions are required.

**2. How does a trigger condition differ from a necessity condition?**

Trigger describes the emergency event occurring; necessity explains why **the emergency path must be used** instead of routine or lower-privilege paths.

**3. Does a pre-existing emergency account mean permission to use it at any time?**

No. The account is prepared for recovery; usage must obey activation conditions, custody/alerts, and policy.

**4. Can a SEV-1 incident justify every action across every tenant?**

No. Severity is a risk condition; it does not replace authority, resource scope, action limits, or SoD.

**5. Why should ticketing backed by a failing SSO not be the sole condition?**

It can prevent generating evidence/approvals right when recovery is needed. Pre-approved offline fallback channels and audits are required.

**6. During an IdP failure, should MFA simply be disabled for all administrators?**

No. Prepared fallback authentication or custody is required—never turn an outage into a universal bypass.

**7. Are eligibility and authorization to activate the same?**

No. Eligibility means a subject may be considered; activation also requires a valid incident, necessity, scope, and controls at usage time.

**8. Does one person using two accounts satisfy dual control requiring two independent people?**

No. Count verified human identities, not account count.

**9. If a responder Mover leaves IdentityOps yet keeps vault access, what is the risk?**

Residual activation authority and custody paths can re-open elevated privileges; revoke and inspect known credentials.

**10. Once Leaver takes effect, can a prior day's emergency approval allow a new job to grant the role?**

Not if lifecycle policy forbids it. Jobs must verify latest authority/JML before granting.

**11. Can emergency privileges auto-extend while an Incident stays open?**

Not by default. Check necessity, scope, actor, `endAt`, and approval per extension policy.

**12. Why must sessions/tokens be reviewed after role revocation?**

Self-contained tokens, cookies, or SSH/RDP sessions can remain usable even after the role/Group is removed in IdP/PAM.

**13. Does an emergency workload need an HR manager like an employee?**

No. It needs a service/workload identity and separate owner/trust/authorization; never equate bots with human employees.

**14. When is an offline emergency path acceptable?**

When pre-approved with identity/custody, scope, incident conditions, duration, evidence, and post-review—never as an ad-hoc fallback.

**15. Normal PAM works, yet the team needs an emergency change. Is a break-glass account needed?**

Not necessarily. Emergency change process and emergency access path are two distinct decisions.

**16. Is a log entry "user signed in successfully" enough evidence of proper activation?**

No. Incident/necessity, authority, scope, duration, actions taken, and revocation/post-review results are needed.

**17. Why must a 204 revoke API response not be treated as proof all privileges are gone?**

App-local roles, credentials, tokens, or other sessions may persist; read back targets and effective access within scope.

**18. What are emergency stop conditions?**

Incident end, `endAt`, loss of eligibility/authority, suspected compromise, scope/resource changes, failed controls, or owner revocation order.

**19. How must a built-in admin account lacking narrow action scopes be handled?**

Document technical overprivilege and apply custody, dual control, monitoring, usage limits, post-review, and an improvement plan; never claim false least privilege.

**20. Why must drills also test closure and revocation paths?**

Because signing in does not prove accounts/roles/sessions/credentials do not linger post-incident. Recovery capability encompasses availability **plus control, accountability, and revocation**.

## Key Takeaways

- **Emergency access activation conditions** require multiple layers: **verified incident trigger, necessity, eligibility/authority, scope and controls, duration, and stop conditions**. An outage or the word "urgent" **does not automatically authorize** arbitrary elevated privileges.
- **Emergency accounts/roles/sessions** differ; having a backup account does not mean permission to use it anytime. Activation and actions must bind to specific incidents, identities, resources, actions, tenants, and time windows.
- **Rescue paths must survive failing dependencies**: IdP/SSO, PAM/PIM, ticketing, MFA, or networks. Prepared alternate verification/custody channels are required—**never fail-open/`permit-all`**.
- **SoD, multi-party authority, least privilege, JIT/JEA, phishing-resistant authentication where appropriate, emergency credential custody, and auditing** must fit outage scenarios; broad built-in rights require acknowledging limits and compensating controls.
- **Joiner** gains no emergency rights before effective date; **Mover** must strip both responder/activation authority and old rights; **Leaver** must block usage paths, revoke roles, sessions, tokens, credentials, and block stale retry grants; **rehire** never auto-restores history.
- **IdP/SSO, SCIM, PAM/PIM, RBAC/ABAC/PBAC, PIP/PDP/PEP, and service/workload identities** protect distinct layers; removing a Group/role does not guarantee target sessions/tokens lost access.
- **Verified activation, time limits, auditing, readback, effective-access verification, drills, and independent post-review** keep emergency access ready for rescue without turning into backdoors or residual privileges across the IAM identity lifecycle.
