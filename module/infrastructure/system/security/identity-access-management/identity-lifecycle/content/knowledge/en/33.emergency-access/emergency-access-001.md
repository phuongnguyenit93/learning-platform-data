# What Is Emergency Access in IAM Identity Lifecycle Management?

**Emergency access** is a mechanism that allows **an authorized subject to perform necessary actions in an emergency situation** to respond to a security incident, restore services, protect data, or maintain critical operations when normal access processes cannot meet the need. The objective is not to grant unconditional administrative privileges, but to **maintain the capability to handle severe situations with appropriate scope, authority, credential protection, monitoring, and revocation**.

For example, an **Identity Provider (IdP)** outage may prevent all administrators from signing in via **Single Sign-On (SSO)**. The organization may need a pre-prepared emergency access path to restore the configuration. In another case, the service is still running, but the responder needs **temporary permission to modify production configuration**; **Privileged Access Management (PAM)** and **Just-in-Time (JIT)** workflows can grant bounded privileges with expedited approval.

Both examples involve emergency access, but **not every emergency access is break-glass** and **not every break-glass can use a single generic configuration**. In **Identity and Access Management (IAM)** following **Joiner–Mover–Leaver (JML)**, emergency access must be tied to a still-valid identity, appropriate least privilege, personnel accountability, and effective post-incident revocation. It coordinates with **IdP, SSO, SCIM, RBAC/ABAC, service identity, auditing, and reconciliation** to prevent residual privileges.

## 1. What Problem Does Emergency Access Solve?

Security policies typically require strong authentication, pre-approval, access via managed networks, PAM, and role-appropriate permissions. These are essential controls. However, when those very components fail, the system risks **having no valid recovery path left**.

Emergency access resolves the tension between:

- **Confidentiality/integrity:** preventing unauthorized individuals from using elevated privileges.
- **Availability:** responders must be able to restore services even when an IAM component fails.
- **Accountability:** knowing who requested, approved, and used which privileges, and what actions were taken.
- **Post-incident control:** privileges, sessions, tokens, and exceptions must be revoked or reverted.

An emergency mechanism that only consists of high-privilege credentials without an accountable owner, usage scenario, or monitoring is a **security risk**, not a complete recovery solution.

## 2. Distinguishing Emergency Access Mechanisms

| Mechanism | Appropriate Scenario | Key Considerations |
| --- | --- | --- |
| **Emergency access** | Umbrella term for privileges used in incident response | Requires trigger, scope, owner, audit, and closure procedure |
| **Break-glass access** | Normal administrative path is no longer available | Must be independent of the failed component and specially protected |
| **Just-in-Time (JIT)** | Elevated privileges need rapid activation while the PAM system is still operational | Bounded by time, scope, and activation conditions |
| **Just Enough Administration (JEA)** | Operator only needs a restricted set of recovery operations | Restricts commands/actions and resources |
| **Privileged Access Management (PAM)** | Manages and monitors elevated privileges for both normal and emergency use | PAM itself can be a failure point; requires a fallback plan |
| **Incident response authorization** | Grants privileges according to incident response team role and duties | Privileges must be bound to the incident and authority |
| **Account recovery** | Restores control over a single account | Does not automatically grant system administrator privileges |

**Break-glass is a form of emergency access**, typically used to bypass a failing dependency via an approved fallback mechanism. **JIT is not synonymous with break-glass**: granting temporary 30-minute admin privileges through PAM when all services are operating normally is time-bound privileged access, not necessarily an emergency-path activation.

## 3. Scenarios That May Trigger Emergency Access

| Scenario | Why It May Be an Emergency | Preferred Approach |
| --- | --- | --- |
| IdP/SSO outage | Cannot sign in to administration portals | Pre-tested independent recovery path |
| Misconfigured MFA/conditional access | Legitimate admins are locked out | Platform-appropriate emergency account mechanism |
| PAM outage | Cannot grant privileges through normal workflow | Controlled runbook and alternative procedure |
| Indicators of production compromise | Need to isolate resources or revoke credentials promptly | Incident-scoped response privileges |
| Critical data or service failure | Need infrastructure recovery operations | JIT/JEA if still operational |
| Loss of admin privileges due to misconfiguration | Cannot revert the change | Governed recovery identity |
| Loss of connectivity to approval system | Online approval is unavailable | Predefined out-of-band procedure |

Events such as wanting to work faster, forgetting a routine password, or wanting to bypass change management **do not automatically constitute an emergency access situation**. The organization must define **severity levels, activation conditions, and authority** before use is needed.

## 4. Emergency Access Lifecycle

```mermaid
flowchart TD
    A[Detect incident] --> B[Classify severity and privilege need]
    B --> C{Can standard admin path be used?}
    C -->|Yes| D[Controlled PAM / JIT / JEA]
    C -->|No| E[Evaluate break-glass activation]
    D --> F[Check eligibility, scope, SoD]
    E --> F
    F --> G[Approve per runbook or emergency authority]
    G --> H[Retrieve and activate credential/privilege]
    H --> I[Execute recovery actions]
    I --> J[Log, monitor, and update incident]
    J --> K[Restore service and verify]
    K --> L[Close sessions, revoke, rotate, revert exceptions]
    L --> M[Readback, post-incident review, and improve]
```

**Every stage must have evidence.** If an incident renders part of the monitoring system unavailable, there must be a plan to store logs independently or recover evidence. Never put passwords or tokens directly into incident tickets.

## 5. Defining Activation Conditions and Authority

An emergency access policy should specify:

1. **Trigger:** which incident types and which emergency severity levels qualify.
2. **Eligibility:** which individuals or groups may participate in response.
3. **Authority:** who may approve activation or accept risk.
4. **Resource scope:** which systems, tenants, environments, or data domains may be affected.
5. **Allowed actions:** account recovery, policy repair, service restart, or specific operations.
6. **Duration:** how long privileges are needed, termination conditions, and expiry.
7. **Compensating controls:** monitoring, dual control, or post-event approval if permitted by a special mechanism.
8. **Logging:** incident ID, user identity, steps taken, and outcome.
9. **Recovery/cleanup:** closing sessions, handling secrets, and reviewing all changes.
10. **Exception process:** what to do if approvers are unavailable or the approval system itself is down.

**Not every system needs the exact same two levels of approval or the same duration.** Rules must fit response capability, risk level, internal regulations, and platform characteristics. However, a requester should never be allowed to arbitrarily set `isEmergency=true` and receive privileges.

## 6. Least Privilege in Emergency Situations

**Least privilege does not disappear just because an incident is underway.** Privileges should be granted **just enough to resolve the specific issue**, even though in some situations a recovery account must hold broad privileges to repair broken configurations.

Examples:

| Task | Preferred Privilege | Privilege That Should Not Be Default |
| --- | --- | --- |
| Read logs to diagnose | Read-only logs within the project | Global administrator |
| Restart a failing service | Restart the specific service/host | Permission to modify all services |
| Roll back a deployment | Deploy/rollback for the specific application | Owner of the entire cluster |
| Lock compromised credentials | Rotate/revoke credentials within incident scope | Read all unrelated secrets |
| Restore IAM tenant configuration | Controlled recovery privilege | Routine use of super-admin after the incident |

If PAM is still operational, **JIT combined with JEA** is generally preferable to break-glass. If the PAM/IdP path fails, recovery privileges may need to be broader, but **usage path, custodians, duration, monitoring, and post-incident review** must be commensurately strict.

## 7. Protecting and Recovering Emergency Credentials

Break-glass credentials are an attractive target because they can often bypass some dependencies of normal administrative paths. Design requirements include:

- **Separation:** do not reuse the same password or account for day-to-day operations.
- **Controlled storage:** vault, secure physical media, or approved mechanism.
- **Fallback retrieval path:** not wholly dependent on the service likely to fail.
- **Retrieval logging:** who retrieved it, when, and based on which incident.
- **Strong protection:** authentication method and protective mechanisms appropriate to platform capabilities.
- **Risk-based rotation:** especially after use or suspected exposure.
- **Custodian reconciliation:** update upon Mover/Leaver personnel changes.
- **Periodic testing:** ensure usability in real situations without leaking credentials.

**Do not store raw secrets in wikis, tickets, chats, or repositories.** Runbooks should document how to retrieve credentials through secure mechanisms, not contain the secrets themselves.

## 8. Emergency Access and MFA

MFA reduces the risk of privileged account abuse. However, the emergency path must consider **common points of failure**: if the MFA method also depends entirely on the unavailable IdP or service, the break-glass account may become unusable.

The solution depends on the platform and threat model:

- Prioritize strong, resilient authentication methods.
- Evaluate which conditional access constraints could cause a lockout.
- When exceptions are necessary, exempt only **specifically defined subjects and policies**, rather than disabling controls broadly.
- Compensate by restricting credential retrieval, monitoring, alerting, and post-incident review.
- Test the fallback sign-in path under failed-dependency scenarios.

**Exempting a conditional access rule does not mean exempting all security requirements.** Emergency access policy must be reviewed as a critical component of the recovery architecture.

## 9. Governing Approval, SoD, and Dual Control

A person tasked with resolving an incident should not unilaterally approve all emergency privileges beyond their assigned scope. **Segregation of Duties (SoD)** prevents concentration of decision-making and execution authority.

For example, a scenario may require:
- Incident commander confirms severity.
- Resource owner or security owner approves sensitive privileges.
- Responder receives privileges aligned to the task.
- Another party monitors or reviews critical changes post-incident.

**Dual control** may require two independent individuals to participate in retrieving credentials or authorizing special operations. In a genuine emergency, the organization may need to rely on a pre-designed **out-of-band delegation or post-incident review mechanism**, rather than depending on a single unreachable person.

Do not turn `urgent=true` into a shortcut to bypass SoD; clearly record the basis for any exception, its scope, accountable owner, and when normal controls are restored.

## 10. Emergency Access Runbook

A runbook usable under high pressure must separate **operational instructions** from **access secrets**.

| Section | Required Content |
| --- | --- |
| **Activation criteria** | List of triggers and severity thresholds |
| **Scope** | Recoverable tenant, environment, and resources |
| **Accountable roles** | Incident commander, custodian, approver, reviewer |
| **Communications** | In-band and out-of-band channels |
| **Credential retrieval** | How to use the protected store, without plaintext secrets |
| **Recovery actions** | Objective and minimum acceptable steps |
| **Success verification** | Indicators that services/authorization are functioning again |
| **Evidence capture** | Incident ID, timestamps, changes made |
| **Access closure** | Revoke/rotate/session cleanup/policy rollback |
| **Post-incident review** | Owner, deadline, remediation, and lessons learned |

The runbook must have an appropriate fallback copy when wiki/ticketing systems fail, but **credential locations and secret details should not be publicly exposed to all employees**.

## 11. Emergency Access in Joiner

During the **Joiner** stage, a new hire should only receive baseline privileges for their primary duties. Joining an incident response team **does not automatically mean** holding standing active super-admin privileges.

The process should:

1. Verify identity and relationship from HRIS.
2. Confirm competencies, training, and response role.
3. Separate **eligible** status from **active privilege**.
4. Designate custodians or approvers according to authority.
5. Establish appropriate authentication methods and monitoring.
6. Test privileges in controlled drills.
7. Record owner and review schedule.

For example, a new engineer joins the on-call rotation, but only when an incident is confirmed can they request permission to restart production systems, and only in their assigned environment.

## 12. Emergency Access in Mover

**Mover** changes duties, response groups, and credential access:

| Change | Risk | Required Action |
| --- | --- | --- |
| Transfer from SRE to Product | Retains emergency production privileges | Remove eligibility and roles no longer needed |
| Change operations team | Residual privileges in old tenant | Narrow scope to new tenant |
| No longer incident commander | Retains approval capability | Remove delegation and update runbook |
| Leave vault custodian role | Former holder still knows secret | Evaluate rotation and transfer custody |
| Roll off on-call rotation | Unexpired JIT privileges | Revoke/close sessions per policy |

If someone who knows a recovery password transfers departments, **merely removing an IdP group does not make them forget the credential**. Vault access, physical media, out-of-band access, and rotation must be evaluated based on risk assessment.

## 13. Emergency Access in Leaver

When an administrator or credential custodian leaves the organization, IAM must handle both regular accounts and **independent emergency paths**:

1. Disable normal account/SSO and remove business roles.
2. Remove emergency access eligibility, approval authority, and delegation.
3. Revoke access to vaults, recovery documents, and physical media.
4. Rotate or replace credentials that the individual may still know.
5. Check secondary accounts, active sessions, and valid tokens.
6. Transfer custody to another authorized individual.
7. Test that emergency access remains usable for authorized personnel.
8. Save readback results and revocation evidence.

**Leaver cannot wait for a quarterly access review campaign.** For access paths independent of the IdP, one cannot rely solely on `SCIM active=false` to conclude that emergency credentials have been invalidated.

## 14. How Do IdP, SSO, SCIM, and RBAC/ABAC Relate?

| Component | Role | Limitation to Remember |
| --- | --- | --- |
| **IdP/AD** | Authentication, account and group management | Emergency path may need to be independent of a failing IdP |
| **SSO/OIDC/SAML** | Federated sign-in for regular applications | Does not automatically terminate all RP sessions when IdP is disabled |
| **SCIM/connector** | Provision/deprovision Users/Groups | Does not automatically revoke all local emergency accounts |
| **RBAC** | Represents response roles and recovery privileges | Overly broad roles create a large blast radius |
| **ABAC/PBAC** | Checks tenant, incident, time, environment | Depends on trusted attribute sources and PEP |
| **PAM/JIT** | Grants elevated privileges at the right time with monitoring | Must account for outages of PAM itself |
| **IGA/JML** | Computes eligibility and manages lifecycle | Must read actual state at the target |
| **Audit/reconciliation** | Detects usage, residual privileges, and drift | Does not replace enforcement at the resource |

**An OIDC ID token is not an access token for calling APIs.** A successfully authenticated emergency session does not mean permission checks on individual resources can be skipped. APIs must still verify the credential's audience, scope, identity, and application policy.

## 15. Illustrative Policy for Response Privileges

For systems where PAM/JIT remains operational, a short-lived grant policy can be defined:

```text
PERMIT emergency_restart IF
    subject.lifecycle_status == "active"
    AND subject.emergency_eligibility == "approved"
    AND incident.status == "active"
    AND incident.severity IN allowed_severity_levels
    AND resource.service_id IN incident.approved_resources
    AND subject.identity_id IN incident.responders
    AND action == "restart"
    AND request_time < privilege.expiry
ELSE DENY
```

This is **pseudocode**, not a mandatory policy language. Incident data, resource scope, eligibility, and expiry must come from authoritative server-side sources; **the client must never self-declare incident severity to escalate privileges**.

Runtime policies must handle incident closure or Mover/Leaver events occurring before privilege expiry. Privileges in existing access tokens or caches may require short TTLs, revocation, or current-state checks.

## 16. Service Identity and Emergency Access

Automated workloads may participate in recovery processes, but **should not run daily using break-glass credentials**. If a job uses a high-privilege key as a fallback for IdP outages, the key could leak from pipelines or logs and become a long-term backdoor.

Separate:

- **Normal workload identity:** technical account with minimal scope, clear owner, and credential lifecycle.
- **Recovery automation:** dedicated job with specific recovery duties and guardrails.
- **Human emergency operator:** individual authorized to trigger/manage recovery privileges.
- **Audit identity:** independent trail showing who initiated the job and what it executed.

When the engineer who created a workload becomes a Leaver, change the owner and revoke personal access to secrets and CI/CD. **Do not blindly delete an operational service account**, nor leave a high-privilege technical account without an owner.

## 17. Terminating Emergency Privileges and Post-Incident Handling

An incident can only be closed from an access standpoint after verifying:

| Component | Question to Verify |
| --- | --- |
| **Admin session** | Have privileged sessions expired or been terminated? |
| **Access/refresh token** | Can tokens issued during the incident still call APIs? |
| **Role/group/ACL** | Are any temporary permissions still left attached? |
| **API key/secret** | Were new secrets created that are not yet under governance? |
| **Emergency account** | Has it been returned to a protected state and kept out of routine use? |
| **Conditional access exception** | Have temporary exemption rules been reverted? |
| **Security monitoring** | Have temporarily disabled alerts/logs been re-enabled? |
| **Identity custody** | Are owner, approver, and custodian assignments appropriate? |
| **Resource changes** | Do recovery configurations match the target without leaving excess privileges? |

**Changing a password does not necessarily invalidate all tokens or sessions immediately.** For self-contained JWTs, examine how resource servers evaluate state, revocation mechanisms, and token lifetimes. For sensitive systems, perform **negative authorization tests** after revocation.

## 18. Auditing and Alerting

Every emergency access use must leave a trail:

- Incident ID, trigger, severity, and reason.
- Requester, approver, executor, and target identity.
- Resource/tenant/environment and activated privileges.
- Activation and termination timestamps.
- Credential retrieval from vault/fallback mechanism.
- Changes to policies, roles, accounts, data, or secrets.
- Recovery outcome, credential rotation, and session cleanup.
- Privilege readback, remaining exceptions, and remediation ownership.
- Link to post-incident review and improvement actions.

Send **high-priority alerts** whenever an emergency account signs in or exhibits activity not tied to a valid incident. Logs must have integrity protection and, where feasible, reside outside the scope that the operator can arbitrarily alter or delete. Never write passwords, OTPs, tokens, cookies, or private keys into logs.

## 19. Drills and Readiness Assurance

A plan on paper can fail during a real incident. Drills should test **end-to-end**:

| Drill Scenario | Success Criteria |
| --- | --- |
| Primary IdP unavailable | Recovery path works without depending on the failing IdP |
| PAM disconnected | Fallback procedure operates according to policy |
| Primary approver absent | Authorized alternate is available |
| Custodian has Mover/Leaver event | Can no longer retrieve credentials |
| Ineligible user requests privilege | Blocked or unable to activate |
| User attempts action outside incident scope | Denied if platform supports it, or detected and handled |
| Incident ends | Privileges revoked; sessions and tokens handled |
| Credential change | Recovery path remains usable for authorized personnel |
| Primary audit interrupted | Plan preserves and recovers evidence |
| Runbook or catalog changes | Owners and operational paths remain accurate |

**Do not conduct drills by intentionally crashing production** without an appropriate plan and approval. Use test environments, safe non-destructive actions, or tightly controlled limited exercises.

## 20. Common Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Using break-glass for routine tasks | Bypasses PAM/approval and increases credential exposure risk | Separate standard paths from emergency paths |
| Emergency account depends on failing SSO | Cannot recover | Design independent fallback path and test periodically |
| Storing passwords in wikis/tickets | Secret leakage | Secure custody store and retrieval controls |
| No clear owner/custodian | Nobody maintains or takes accountability | Inventory and JML |
| Granting full privileges to everyone on-call | Large blast radius | Scoped eligibility and JIT/JEA |
| Disabling MFA or policy tenant-wide | Broad vulnerability | Narrowest exception with compensating controls |
| No incident ID | Actions cannot be traced | Mandate recording and auditing per policy |
| Forgetting to revoke tokens/sessions | Residual privileges | Cleanup and negative testing |
| Former employee still knows credential after Leaver | Backdoor outside IdP | Rotation and custody review |
| Never testing the recovery path | Process may fail when needed | Periodic drills and verification |
| Using emergency account for CI/CD | Long-lived technical backdoor | Dedicated workload identity |
| Counting only activation frequency | Fails to measure control quality | Metrics on revocation latency and recovery effectiveness |

Do not confuse **low emergency access usage** with a good architecture: an untested fallback path may fail precisely when the organization needs it most.

## 21. Measuring Effectiveness

Useful metrics:

- **Emergency access availability:** percentage of drills where the recovery path works.
- **Activation latency:** time from valid decision to obtaining response privileges.
- **Unauthorized activation alerts:** activations not tied to an incident or lacking authority.
- **Privilege scope deviation:** operations exceeding approved resources/actions.
- **Emergency access usage frequency:** frequency and root causes of emergency-path usage.
- **Time to revoke:** time to revoke privileges after incident closure.
- **Residual privileged entitlement:** lingering admin rights, groups, ACLs, or tokens.
- **Custody coverage:** percentage of credentials with an owner, custodian, and protective mechanism.
- **JML drift:** Mover/Leaver personnel who still retain emergency activation capability.
- **Post-incident review completion:** percentage of uses with post-incident review and remediation.
- **Runbook freshness:** currency of contact lists, instructions, and dependencies.

Reporting should separate **service recovery success** from **privilege revocation success**. Production may be restored while dangerous privileged sessions remain open.

## 22. Self-Check Questions

**Scenario A:** The IdP is down, but the break-glass account also requires authentication through that same IdP. Does the mechanism meet its objective? **No**, unless there is an appropriate, tested fallback path.

**Scenario B:** An engineer only needs to read logs, yet requests `global-admin` because the incident is severe. Should it be granted by default? **No.** Prioritize privileges sufficient for the task unless a specific recovery justification exists.

**Scenario C:** A Leaver employee previously knew the emergency account password, but their SSO account is disabled. Can this be considered safe? **No.** Handle the independent credential and custodian permissions.

**Scenario D:** A production job uses the break-glass password nightly to start up. Is this a sound architecture? **No.** Workloads need dedicated technical identities with appropriate scope and lifecycle.

**Scenario E:** The response team closes the incident and removes the role, but the API still accepts the old access token. Can cleanup be closed? **Not yet.** Verify effective privileges and handle tokens according to the platform.

**Scenario F:** Both the IdP and the online approval system fail. The runbook requires signing in via the IdP to approve break-glass. What needs improvement? **Design an out-of-band fallback authority** that is pre-approved and rehearsed.

## Key Takeaways

**Emergency access** is **controlled access for response or recovery when critical operations face an incident**, not a way to bypass policies for routine work. It can use **JIT/JEA/PAM** when those services remain operational, or **break-glass** when an independent fallback path is required. The design must include **activation triggers, authorized subjects, privilege scope, credential protection, monitoring, revocation, and drills**. Within **Joiner–Mover–Leaver**, manage who can activate privileges and hold secrets, and reconcile **IdP/SSO, SCIM, RBAC/ABAC, service identity, sessions/tokens, and audit** so emergency privileges are **ready when needed without becoming residual privileges after the incident**.
