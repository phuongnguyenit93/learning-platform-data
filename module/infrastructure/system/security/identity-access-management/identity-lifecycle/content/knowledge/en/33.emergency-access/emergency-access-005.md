# Post-Event Approval in Emergency Access: Accountable Post-Incident Review of Emergency Privileges

At 02:15, the centralized authentication system suffered an outage just as operations needed to restore a critical production service. Standard privilege-approval channels were unavailable; the on-call engineer used pre-prepared **emergency access** to resolve the failure. By 03:10, systems were back online and elevated sessions were closed. The next question is not merely "is the outage over?" but also: **Who used elevated privileges, did the event genuinely qualify as an authorized emergency, what actions were taken, who holds independent authority to evaluate them, were privileges truly revoked, and what remediation is required?**

In IAM, **post-event approval (post-event review or ratification)** is an authoritative examination **after emergency access has been used**, grounded in evidence and policy. Its objective is to **assess legitimacy, proportionality, outcomes, drift, and accountability**—not to rubber-stamp "Approved" over whatever transpired.

This lesson belongs to the **Emergency access** chapter, specifically covering **Post-event approval**, in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. The module spans **Joiner–Mover–Leaver (JML)** identity lifecycle management—from verification, account creation, and provisioning to reviews and revocation on role changes—connecting **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access**.

After this lesson, you will be able to:

- Distinguish **pre-approval**, **predefined emergency authority**, **post-event review**, and **risk acceptance decisions**.
- Design the workflow **activate → notify → revoke → preserve evidence → independent review → remediate drift → close case**.
- Identify qualified reviewers, preventing **self-approval** and **Separation of Duties (SoD)** conflicts.
- Collect evidence from **PAM, IdP, SSO, target systems, cloud/APIs, SCIM, and sessions/tokens** without exposing secrets.
- Classify decisions as **valid, valid with remediation, insufficient evidence, or invalid**, and take corresponding actions.
- Link post-event review with **JML, privilege creep, break-glass accounts, service/workload principals, and residual privileges**.
- Build checklists, audit schemas, and KPIs measuring review timeliness, revocation effectiveness, and overdue exceptions.

## 1. What Is Post-Event Approval?

In normal operations, a request for elevated privileges should undergo **identity authentication, condition checks, approval by an authorized person, and scoped/time-bounded issuance** before privileges are used. During a real emergency, however, approval systems may fail or waiting could worsen damage. **Emergency access** is a pre-prepared, pre-governed exception mechanism reserved for explicitly defined scenarios.

**Post-event approval** is the authoritative evaluation and record of **privilege usage that has already occurred**, **not retroactive permission**.

### 1.1. Three Distinct Timeframes to Separate

| Timeframe | Control | What Must Be Proven |
| --- | --- | --- |
| **Pre-event** | Approved emergency access policy and design defining scenarios, principals, owners, and monitoring. | The organization defined when and who may use emergency mechanisms. |
| **During event** | Platform-appropriate authentication, activation logging, privilege bounds, alerts, session tracking, and task-aligned actions. | What the user/process did, when, and within what scope. |
| **Post-event** | Revocation/reconciliation, independent review, justification confirmation, drift classification, remediation, and evidence retention. | Privileges were handled, actions were evaluated, and residual risks have owners. |

**Never assume** that lacking pre-approval lets anyone claim "emergency," perform arbitrary actions, and ask for sign-off afterward. The mechanism is valid only when adhering to the organization's issued **emergency access policy** and pre-delegated authority limits.

### 1.2. "Post-Event Approval" and "Post-Event Review" Are Not Identical

- **Review:** inspecting the event, gathering facts, checking policy alignment, and finding drift.
- **Ratification/approval:** authoritative determination that privilege usage **complied with or is governed under exception policy**, within specific scope and evidence.
- **Risk acceptance:** separate decision regarding **unresolved residual risk** within an approved timeframe and compensating controls.
- **Remediation:** actions eliminating drift, revoking privileges, fixing processes, or addressing impact.
- **Incident investigation:** formal investigation upon suspected abuse, fraud, policy violation, or data exposure.

Organizations may use varied labels, yet **must never collapse them into a single meaningless "Approved" checkbox**. A legitimate event can still contain technical flaws needing fixes; an out-of-policy event does not become compliant just because a manager signs afterward.

## 2. When to Use Emergency Privileges, and When Not To

### 2.1. Situations Typically Requiring Emergency Design

- **IdP/SSO/PAM unavailability** preventing legitimate admins from signing in to recover systems.
- **Severe production incidents** requiring immediate elevated privileges to restore critical services.
- **Active security incidents** requiring urgent resource isolation or credential revocation.
- **Loss of keys or normal access conditions** requiring defined continuity/recovery options.
- **Failure of privilege orchestration components** requiring a safe, independent recovery admin path.

These are **examples of scenarios needing emergency design**, not automatic permission to skip approvals in every instance. Actual usage depends on severity, policy, authority, and controls.

### 2.2. Never Use Post-Event Approval for Routine Operations

| Situation | Appropriate Classification | Reason |
| --- | --- | --- |
| Identity service outage requiring pre-approved backup account. | Potentially emergency access. | Normal approval channels unavailable. |
| Scheduled upgrade deployment where user forgot to request JIT access. | **Not by default** an emergency. | Normal change/access request workflow remains available. |
| Employee wants admin rights due to a HTTP 403 ticket. | Investigate authorization/provisioning. | Convenience or missing rights does not create an emergency. |
| Credential compromise detected requiring urgent locking. | Can trigger emergency response workflow per policy. | Urgent risk containment may outweigh standard approval waits. |
| Leaver needs access back to transfer files. | Never re-enable the old account casually. | Use valid handover/delegation workflows; never restore Leaver privileges. |
| Need to break SoD limits to meet a project deadline. | Requires authorized escalation/exception. | Business deadlines do not inherently justify overriding SoD. |

**Fundamental question:** When normal channels work and time permits, why wasn't **pre-approval + JIT/PAM** used? The answer must appear in the post-event record.

## 3. Types of Emergency Access and Post-Review Implications

| Mechanism | Nature | Specific Post-Review Focus |
| --- | --- | --- |
| **Break-glass account** | Dedicated emergency account for failures of standard mechanisms. | Who retrieved credentials, authentication/attribution, actions, rotation, and protecting fallback path. |
| **JIT emergency elevation** | Short-term activation of elevated roles. | Eligibility, justification, defined approval bypass, duration, and role deactivation. |
| **PAM emergency session** | Privileged session opened via PAM emergency workflow. | Vault checkout, session ID, justified commands/activity, and session closure. |
| **Emergency cloud role** | Cloud role to recover or isolate incidents. | Account/project scope, trusts, role assumptions, policy edits, lingering keys/sessions. |
| **Application-local emergency admin** | Fallback rights in SaaS/apps when SSO fails. | Local roles, passwords/secrets, sessions, rights outside IGA/SCIM. |
| **Emergency service/workload principal** | Technical account for authorized emergency automation. | OwnerTeam, purpose, credentials, API scope, and automation actions. |

Some targets cannot immediately block active sessions/tokens upon role removal. Therefore, post-event review must determine whether **privileges remain usable**, not merely check `enabled=false`.

## 4. Accountability Model and Authorized Approvers

An emergency access record typically involves multiple roles:

| Role | Primary Duty | Independent Control |
| --- | --- | --- |
| **Emergency actor/operator** | Activates and exercises permitted emergency rights. | Never self-concludes their own actions were valid. |
| **Incident commander/on-call lead** | Coordinates incident, logs severity, prioritizes recovery. | Does not inherently hold authority to accept every IAM drift. |
| **System/application owner** | Confirms necessity and resource action scope. | Must inspect used privileges, not solely service restoration. |
| **IAM/PAM owner** | Verifies accounts, activations, groups, tokens, sessions, and revocation state. | Reconciles findings against target sources. |
| **Security/risk reviewer** | Evaluates emergency rationale, violations, SoD, evidence, and risk. | Should be independent of the operator. |
| **Approving authority** | Issues ratification/denial decision per policy. | Qualified authority, no self-approval. |
| **Compliance/legal/privacy** | Participates when sensitive data or regulatory reporting applies. | Grounded in applicable policies and obligations. |
| **Auditor** | Checks completeness and verifiability of controls. | Does not substitute for business approval owners. |

### 4.1. Separation of Duties in Post-Event Review

Distinguish clearly:

~~~text
actor       = person directly exercising emergency privilege
beneficiary = person or workload receiving emergency privilege
reviewer    = person inspecting evidence and impact
approver    = person making the post-event decision
remediator  = person or connector revoking/fixing privileges
verifier    = person/system reconciling effective access
~~~

Specifically:

- **The actor must never self-approve** their own privilege use, even via a secondary admin account.
- **The approver must hold active authority at decision time**, not merely be a former manager.
- **A manager may confirm business need**, while Security/owners may need to assess permissions and incident events.
- **The revocation executor must not unilaterally declare completion** without readback/verification.
- **A reviewer who became Leaver/Mover losing authority** must be rerouted per policy.

### 4.2. One Person, Multiple Accounts

Checking self-approval by `accountId` is insufficient. One person holding a user account, admin account, and local emergency account remains **the same Person**. Systems must correlate **canonical `personId`/`subjectId`**, account namespaces, and **`engagementId`** when enforcing policy.

## 5. Policy Must Be Prepared Before Incidents

**Post-event review is no substitute for establishing policy beforehand.** Prior to any incident, the organization must define:

1. **Valid scenarios** and emergency access activation conditions.
2. **Who may initiate/use it**, and how to verify identity during normal IdP outages.
3. **Privilege types, resource scopes, and maximum durations** per mechanism.
4. **Immediate/near-real-time alerting** to accountable teams, even after fallback logins.
5. **Mandatory evidence**: incident reference, operator, session, actions, config changes, outcomes.
6. **Post-review deadlines** and evaluation authority by severity tier.
7. **SoD, exceptions, and escalation** when approvers are unavailable.
8. **Revocation/rotation/cleanup**: handling roles, sessions, tokens, credentials, and config changes.
9. **Handling insufficient evidence, policy violations, or suspected credential exposure**.
10. **Testing cadence and break-glass reviews** to prevent emergency accounts from failing when needed.

No universal post-review SLA—whether **24 hours, 48 hours, or 7 days**—fits every organization. Use **deadlines set by organizational policy and applicable obligations**. Very high-risk privileges warrant immediate alerting and triage rather than waiting for periodic reviews.

### 5.1. Emergency Scenario Registration State

Illustrative internal design data:

~~~yaml
# Illustrative policy metadata example, not a SCIM/PAM standard.
emergencyPolicyId: EMERGENCY-PROD-RECOVERY
policyVersion: 5
allowedPurposes:
  - RESTORE_IDENTITY_SERVICE
  - CONTAIN_ACTIVE_SECURITY_INCIDENT
eligibleRoles:
  - emergency-identity-operator
activationRequirements:
  emergencyReasonRequired: true
  incidentReferenceRequired: true
  alertOnActivation: true
  namedActorTracking: true
maximumSessionDurationMinutes: 60
postEvent:
  reviewerGroup: security-incident-governance
  independentApprovalRequired: true
  evidenceChecklistVersion: 3
  reviewDuePolicy: risk-based
  requireRevocationReadback: true
~~~

These fields and values **explain how policy is structured**, not fixed duration recommendations or vendor schemas. For IdP-down scenarios, activation and verification rules must avoid **total dependence on the failing system** while bounding risk and maintaining accountability.

## 6. End-to-End Cycle: Activate → Post-Review → Close

~~~mermaid
flowchart TD
    A["Emergency condition detected"] --> B["Activate per emergency policy<br/>actor + incidentId + scope"]
    B --> C["Alert and record activity<br/>session / audit / provider events"]
    C --> D["Execute emergency task<br/>within scope and time"]
    D --> E["End emergency<br/>revoke privileges and close sessions"]
    E --> F["Read back target/IdP/PAM<br/>tokens / local grants / sessions"]
    F --> G["Preserve evidence<br/>and post-review package"]
    G --> H["Independent reviewer<br/>check policy + JML + SoD"]
    H --> I{"Conclusion?"}
    I -->|"Valid"| J["Ratified with scope/evidence"]
    I -->|"Valid but needs fixes"| K["Ratified with actions<br/>owner + dueAt"]
    I -->|"Invalid / suspicious"| L["Rejected / Incident<br/>investigate + mitigate"]
    I -->|"Insufficient evidence"| M["Pending / Unverifiable<br/>exception + deadline"]
    J --> N["Audit + lessons learned<br/>close when criteria met"]
    K --> O["Remediation + verification"]
    L --> O
    M --> O
    O --> N
~~~

### 6.1. Two Parallel Timelines

The **service recovery track** does not have to wait for the **ratification track**. However, **privilege revocation and evidence preservation** must never be delayed waiting for a reviewer's decision. If potential abuse is spotted while a session is open, switch immediately to the appropriate incident response procedure.

### 6.2. Lifecycle Milestones to Separate

| Phase | Example States | Meaning |
| --- | --- | --- |
| **Emergency event** | DETECTED, ACTIVATED, ENDED | Stage of emergency activity. |
| **Privilege access** | ELIGIBLE, ACTIVE, REVOKE_REQUESTED, REVOKED_VERIFIED, UNKNOWN | Whether privileges may still be usable. |
| **Evidence** | COLLECTING, COMPLETE, PARTIAL, UNAVAILABLE | Data sufficiency for post-review. |
| **Post-event review** | PENDING, UNDER_REVIEW, RATIFIED, RATIFIED_WITH_ACTIONS, REJECTED, INDETERMINATE | Conclusion of authorized reviewer. |
| **Remediation** | OPEN, IN_PROGRESS, VERIFIED, OVERDUE | Whether drift was actually resolved. |
| **Exception/incident** | OPEN, MITIGATED, CLOSED | Unclosed risk and investigation outcome. |

An event can be **`review=RATIFIED`** yet **`privilege=UNKNOWN`** because a session could not be observed. Never automatically flip it to **`REVOKED_VERIFIED`** simply because the reviewer signed off.

## 7. Step 1 – Notify and Open the Post-Review Case

As soon as emergency privileges are used, generate a sufficient trail to trigger post-review, even if usage occurs after business hours.

Minimum fields:

- **`eventId`, `incidentId`, `severity`**, and affected systems.
- **`actorSubjectId`, `accountId`, `principalType`**: human, shared emergency account, or workload.
- **`activationAt`**, environment, tenant, target resource.
- **`policyId`/version**, emergency reason, activation path.
- **Privilege/role, `sessionId`, or credential reference** (never raw secrets).
- **Alert recipients, `alertSentAt`, `ackAt`**.
- **Termination event, incident close marker** when available.

### 7.1. Do Not Wait for Users to Remember Forms Post-Incident

Most metadata can be captured automatically from **PAM/IdP/cloud audit/incident platforms**, then enriched by the actor with business context. Operators work under intense pressure; relying solely on recollection days later leads to missing or inaccurate timestamps.

### 7.2. When Alerting Channels Fail

If primary notifications fail during an outage, policy should provide a **fallback alert route** and post-recovery reconciliation. Testing must record delayed alerting; never claim "alert success" solely because configuration exists without delivery/receipt proof.

## 8. Step 2 – Revoke Privileges and Check Sessions/Credentials

Once the emergency task ends or conditions no longer hold, revoke privileges across **the actual effective footprint**.

| Subject | What to Check | Common Mistake |
| --- | --- | --- |
| **JIT/PAM elevation** | Role deactivated, eligibility and sessions per policy. | Assuming JIT clock expiry guarantees API denial. |
| **Break-glass account** | Sessions closed, credentials secured/rotated as needed, account readied for next incident. | Changing password while ignoring active sessions. |
| **IdP/directory groups** | Membership and account state accurate. | Removing group while app-local role stays. |
| **SCIM SaaS** | User/Group updates, app role readback. | Treating 200/204 as total access loss. |
| **Cloud IAM** | Roles/policies/trusts, role assumptions, related credentials. | Removing assignment without checking issued session tokens. |
| **Database/Kubernetes** | Grants, session/role bindings, delegated access in scope. | Omitting local privileges outside IdP. |
| **API/PAT/token** | Whether emergency-scoped tokens/keys stay active per issuer/resource. | Revoking user while PAT remains active. |
| **Workload** | Principal, temporary credentials, owner, which rights ongoing jobs need. | Leaving standing admin rights post-event. |

### 8.1. Record Outcomes Across Three Tiers

~~~text
REVOKE_REQUESTED:
    IAM/PAM issued revocation request.

REVOKE_ACKNOWLEDGED:
    Target/connector acknowledged or processed it.

REVOKED_VERIFIED:
    Read back and verified in-scope access paths no longer hold privilege.
~~~

If a session/token cannot be inspected, record **`UNKNOWN`/`UNVERIFIABLE` with an owner and risk mitigation**, rather than reporting "100% revoked."

### 8.2. Do Not Accidentally Delete the Recovery Mechanism

Break-glass may need to **persist** for business continuity. Distinguish **closing sessions and securing credentials after single use** from **permanently deleting the emergency account**. Retaining the account is justified only while it maintains an owner, policy, safeguards, and testing.

## 9. Step 3 – Preserve Evidence and Verify Integrity

Trustworthy post-review requires an **evidence package** before signing a decision.

### 9.1. Common Evidence Sources

| Source | Evidence to Collect | Limitations to Note |
| --- | --- | --- |
| **Incident/ticket system** | Severity, symptoms, impact, incident commander, timeline. | Narrative added later does not replace raw logs. |
| **PAM** | Vault checkout, session start/end, actor, command/session metadata. | Direct paths bypassing PAM may be invisible. |
| **IdP/SSO** | Auth events, MFA method, emergency account activity. | Sign-in success does not prove all app actions. |
| **SCIM/provisioning** | Group/role change requests, provider responses, retries. | Success does not mean sessions lost privileges. |
| **Cloud/API audit** | Role assumptions, policy/credential changes, resource actions. | Logging coverage may lag or miss specific services. |
| **Application/database logs** | Related operations, affected data/objects. | Requires understanding event semantics and timestamp reliability. |
| **Change management** | Config edits, artifacts, rollbacks, reviews. | Change tickets do not prove actual commands matched description. |
| **Current entitlement readback** | Post-incident role/group/grant states. | Reflects read time only; does not reconstruct full history. |

### 9.2. Questions Evidence Must Answer

1. Were privileges activated **before, during, or after** the qualifying incident timeframe?
2. Who actually controlled the principal? Was it a **shared account** or were credentials known by multiple people?
3. What **actions** did the actor take, on which resources and data?
4. Did actions directly serve **harm containment/recovery**?
5. Were **roles, policies, secrets, trusts, or audit configs** altered beyond purpose scope?
6. Are there signs of **concealment, log tampering, out-of-window, or non-incident usage**?
7. Upon completion, how thoroughly were **sessions/tokens/roles/grants** cleaned up?
8. Are any resources, systems, or access paths **unobservable**?

### 9.3. Preserve Integrity and Privacy

Never copy **raw passwords, API keys, refresh/access tokens, private keys, OTPs, cookies**, or bulk customer data into case files. Store reference IDs, metadata, and restricted-access log links; protect integrity, timestamps, read permissions, and retention per policy.

If a security incident is suspected, enforce **preservation/chain-of-custody** per investigative procedures so remediation does not alter evidence. Never purge audit logs just to "clean up after the emergency."

## 10. Step 4 – Evaluate Necessity, Proportionality, and Compliance

Post-event approvers must evaluate evidence against a **consistent rubric**, not solely whether the system came back online.

### 10.1. Evaluation Dimensions

| Criterion | Check Question | Warning Sign Requiring Investigation |
| --- | --- | --- |
| **Emergency legitimacy** | Did the scenario meet emergency policy? | Using emergency access for planned work. |
| **Actor eligibility** | Did the principal/user belong to permitted groups with valid status? | Leaver or unowned account. |
| **Purpose** | Were actions aimed at valid recovery/response? | Actions unrelated to the incident. |
| **Scope minimization** | Were only necessary privileges and resources used? | Tenant-wide admin when one service sufficed. |
| **Time minimization** | Did start/end match the needed window? | Sessions lingering hours after restoration. |
| **SoD/independence** | Who reviewed, who acted; was there self-approval? | Actor is also approver and verifier. |
| **Evidence completeness** | Are logs, sessions, and readbacks sufficient to conclude? | Unable to identify who used a shared account. |
| **Security hygiene** | Were logs intact, secrets protected, keys rotated per policy? | Key leaked in ticket or audit disabled. |
| **Outcome/integrity** | Did changes match purpose without residual exposure? | Permissive policy still active. |
| **Revocation verification** | Are access paths closed? | Tokens/PATs or local roles remain active. |

### 10.2. Never Let "It Worked" Replace All Other Checks

An action can **restore the system while exceeding privilege scope, disabling logging, or leaving overly broad credentials behind**. Conversely, compliant efforts may fail to restore service for technical reasons. Post-review must treat **decisions/conduct given context at the time**, technical outcome, and post-event risks as separate dimensions.

## 11. Step 5 – Post-Event Decisions and Documentation

### 11.1. Outcomes to Distinguish

| Decision | Meaning | Next Action |
| --- | --- | --- |
| **RATIFIED** | Evidence supports compliance with policy within defined scope. | Save attestation and revocation results; schedule follow-up review if needed. |
| **RATIFIED_WITH_ACTIONS** | Emergency basis valid yet control gaps require fixing. | Assign owner, risk tier, and deadline; track remediation. |
| **REJECTED / NOT_RATIFIED** | Conduct violated policy or lacked authority. | Investigate/respond or apply internal disciplinary/remediation process; clean up rights and impact. |
| **INDETERMINATE** | Insufficient evidence to decide. | Gather missing evidence, apply exception/mitigation, set new review deadline. |
| **ESCALATED_TO_INCIDENT** | Signs of abuse, leakage, or serious violation. | Escalate to Security/incident response; preserve evidence. |

**Post-event approval cannot turn an unauthorized act at execution time into a pre-approved act.** The label `RATIFIED` reflects a post-review conclusion **under policy and evidence**; it does not erase reporting obligations, policy enforcement, or accountability when harm occurred.

### 11.2. Do Not Misclose Conditional Approvals

For instance, a reviewer finds the emergency genuine, yet spots an API key retaining admin privileges. Record:

~~~text
postEventDecision = RATIFIED_WITH_ACTIONS
reason = "Valid recovery scenario; residual credential detected."
remediation = "Revoke key, check scope, and verify API denial."
securityRiskStatus = OPEN
accessVerification = NOT_YET_VERIFIED
~~~

Never report **"case closed/no residual access"** simply because `postEventDecision` contains `RATIFIED`.

### 11.3. What If Not Ratified?

There is no **"undo time"** operation. Assess actual consequences:

- Reconcile executed actions and potentially impacted data.
- Revoke remaining privileges/credentials.
- If suspicious, initiate investigation and preserve evidence.
- Remediate out-of-scope config/data changes, with change review as needed.
- Determine whether it reflects a **policy gap** or violation of existing policy.
- Record findings, accountable owner, deadline, and verified closure.

### 11.4. What If the Reviewer Lacks Evidence?

**`INDETERMINATE` is neither `PASS` nor an automatic guilt conclusion.** Document which sources are missing, why, who can supply them, risk mitigations, deadline, and conclusion limits. Missing emergency system logs must never be patched by fabricating unverified confirmations.

## 12. Step 6 – Remediation, Rollback, and Improvement

An emergency access event can leave **persistent changes**, even after emergency roles are removed:

| Change Type | Example | How to Verify |
| --- | --- | --- |
| **IAM/role** | Added admin group or trust policy. | Compare pre/post config against baseline. |
| **Credential/secret** | Issued extra API key or recovery credential. | Inventory keys and lifecycle; revoke excess keys. |
| **Application configuration** | Disabled a control to recover. | Change record and verification control is re-enabled. |
| **Network rule** | Opened non-standard connection path. | Diff policy/firewall rules against approved baseline. |
| **Data operation** | Modified operational data. | Business/data owner review and integrity check. |
| **Monitoring/logging** | Adjusted collector/logging settings. | Verify restored coverage and inspect gaps. |
| **Workload ownership** | Personal account ran rescue job. | Migrate to governed workload principal. |

Not every emergency change requires full rollback: a config patch may become the new desired state **after authorized change control**. Every change needs an **owner, keep/revert rationale, and verification**.

## 13. Deadlines, Reminders, and Escalation in Post-Review

Separate at minimum:

- **Alert acknowledgement SLA:** from `activationAt` until designated responders acknowledge.
- **Session/privilege revocation SLA:** from when access is no longer needed or expires until `revokedVerifiedAt`.
- **Post-event review SLA:** from `eventEndedAt` or policy milestone until `decisionAt`.
- **Remediation SLA:** from finding/decision until `remediationVerifiedAt`.
- **Incident reporting SLA:** if an incident requires reporting per applicable regulations/policies.

### 13.1. Escalation Never Means Auto-Approve

If a reviewer misses the deadline:

1. Send reminders and verify the reviewer still holds authority.
2. Escalate by **risk tier** to policy-approved alternates.
3. Re-verify SoD: alternates cannot be the actor or beneficiary.
4. While undecided, keep status **PENDING/OVERDUE** with an owner and mitigations.
5. Escalate as an incident if evidence suggests uncontrolled activity or active threats.

There is no **"approved by timeout"** for emergency privilege usage. Delayed reviews must be reported honestly, never auto-ratified.

### 13.2. Clocks and Timezones

Logs from PAM, IdP, and SaaS often store UTC; incident notifications may use local time. Store timestamps with explicit offsets, e.g., `2026-12-01T02:15:00+07:00`, normalize to UTC, and detect **clock skew** across sources. Misordered events from timezone mismatches can trick reviewers into concluding "privileges were used prior to the incident."

## 14. Linking Post-Event Approval with Joiner–Mover–Leaver

Post-review must assess **the actor's status at activation time** and **current status at decision time**. These two points may differ.

### 14.1. Joiner – Ineligible Personnel Cannot Be Arbitrarily Ratified

A new hire may have an IdP account pre-provisioned before their Start date. If they use an emergency role while **their engagement is not yet effective**, check:

1. Which identity-proofing process verified them?
2. Does emergency policy permit **preboarding** staff to participate in response?
3. Who handed out credentials/eligibility, and what authority evidence existed then?
4. Did actions exceed role/tenant/emergency purpose?
5. Have emergency privileges been revoked and the account returned to baseline?

**Actions occurring before Start date are never automatically valid merely because the person later started work.** Post-review must apply the policy active at privilege usage time.

### 14.2. Mover – Emergency Rights May No Longer Fit the Role

An engineer who transferred from SRE to Product may still sit in a **PAM emergency eligible group**. Post-Mover, using old privileges may lack current basis.

| Check | Meaning |
| --- | --- |
| **Effective role at `activationAt`** | Did the actor still belong to the on-call/owner group? |
| **Current role at `reviewAt`** | Have reviewer authority and current policy changed since? |
| **Grant source** | Did eligibility stem from HRIS/IGA, dynamic group, local PAM, or direct role? |
| **Change event history** | Did the Mover event arrive late, retry, or mis-map? |
| **Revocation outcome** | Were obsolete roles/emergency eligibility removed from all targets? |

**Ratification evaluates the time of action**, while **keeping future access** depends on current role. Never use post-event approval to preserve obsolete SRE rights.

### 14.3. Leaver – Do Not Wait for Post-Review to Revoke

If a principal has ended their engagement yet emergency accounts/tokens remain usable:

- Prioritize **blocking access and investigating** per risk tier.
- Reconcile termination `effectiveAt`, account disable, SCIM/group removal, local grants, and active sessions.
- Verify whether the actor was genuinely the departed person or someone else using the account.
- Preserve evidence and catalog all post-termination actions.
- Conduct independent review; never auto-ratify because "they helped save the service."
- Ensure stale Joiner/Mover job retries do not re-grant emergency eligibility.

A Leaver **must not wait for a post-event reviewer** before being disabled. **Revocation is an independent control flow prioritized by lifecycle/security policy.**

### 14.4. Rehire and Contract Transfers

When someone is rehired:

- Verify they are the same **Person**, yet create a **new Engagement**.
- Never auto-restore privileged/emergency roles, approvals, or secrets from previous employment.
- Inspect secondary accounts and local roles lingering from the earlier stint.
- Review current roles, sponsor, and contract dates.
- Never rely on a re-issued email as the sole key for evidence.

### 14.5. Manager or Reviewer Changes Mid-Review

An assigned post-incident reviewer might experience Mover/Leaver before clicking approve. The API must **verify authority at decision time**, not solely at ticket assignment. If the reviewer lost rights, reroute to an authorized person; **never auto-approve** or sign under stale identity.

## 15. Reconciling Post-Review Data Across HRIS, IGA, IdP, SSO, SCIM, and Apps

Emergency access often occurs while an IAM component is broken, so aggregating evidence **solely from that component** is rarely sufficient.

~~~mermaid
flowchart LR
    HR["HRIS / Contract<br/>Person + JML effectiveAt"] --> COR["Identity correlation<br/>Person / Engagement / Workload"]
    PAM["PAM / Break-glass<br/>Activation + session"] --> EVID["Emergency evidence<br/>event + audit timeline"]
    IDP["IdP / SSO<br/>Auth + groups + claims"] --> EVID
    SCIM["SCIM / Directory<br/>Provisioning + readback"] --> EVID
    APP["Application / Cloud / DB<br/>Local grants + API actions"] --> EVID
    COR --> REVIEW["Independent post-event review<br/>policy + SoD + scope"]
    EVID --> REVIEW
    REVIEW --> DEC["Decision + findings"]
    DEC --> FIX["Remediation / revoke<br/>session + credential + policy"]
    FIX --> VER["Effective-access verification"]
    VER --> AUD["Audit + KPI + lessons learned"]
~~~

### 15.1. Role and Limitations of Each System

| Component | Useful Information | What It Does Not Prove Alone |
| --- | --- | --- |
| **HRIS/contract source** | Person, engagement, manager, Start/End, current role. | That target accounts/credentials are blocked. |
| **IGA** | Policy, eligibility, approvals, reviews, expected entitlements. | App-local roles and live tokens. |
| **IdP** | Accounts, groups, auth events, MFA, SSO app mappings. | All sessions and direct grants inside SaaS. |
| **SAML/OIDC SSO** | Issuer, authenticated subject, timestamps, issued claims. | Whether claimed groups remain fresh post-Mover/Leaver. |
| **SCIM** | User/Group lifecycle and update responses. | Whether privileged roles or sessions were immediately revoked. |
| **PAM** | Emergency activations, checkouts, session metadata, vault controls. | Local admin paths outside PAM or unattributed shared accounts. |
| **Cloud/App/API** | Roles/policies, actual actions, authorization states. | Workforce status without HRIS linkage. |

### 15.2. SSO/Tokens Prove Authentication, Not Full Action History

An OIDC token issued pre-Mover can carry stale group claims. An app may maintain sessions after the IdP recovers. Post-review must inspect **issuer, audience, subject, issuance/expiry, session lifetime, and resource policy checks** within scope. Never treat an **ID token** as a substitute for authorization evidence at the target API.

In federation, a `sub` is meaningful only within its `iss` namespace; never merge two principals from distinct issuers based on matching strings. Emails change or get recycled and are not durable identity keys.

### 15.3. SCIM PATCH Success vs. Effective Privilege

For example, SCIM returns HTTP 204 removing a member from an emergency Group, yet the SaaS retains:

- Directly assigned local admin roles.
- Another group inheriting the same permissions.
- Independent API keys/PATs.
- Session cookies holding old roles.

In that case, **post-event review may record a decision**, yet **access revocation remains NOT VERIFIED**. Read back every access path and report residual risk rather than closing prematurely.

## 16. SoD, Independent Reviewers, and Anti-Self-Approval Controls

### 16.1. Combinations to Check

| Combination | Risk | Control |
| --- | --- | --- |
| **Actor = post-event approver** | Self-legitimizing one's own privilege use. | Deny based on canonical Person/subject. |
| **Actor can edit approval policy** | Can alter review standards to guarantee ratification. | Change control, policy versioning, independent reviewer. |
| **Executor can edit/delete audits** | Can hide out-of-scope actions. | Audit integrity, separated log controls. |
| **Reviewer is actor's subordinate under pressure** | Situational conflict of interest. | Independent risk-tier approver/escalation. |
| **Shared emergency account lacks named actor** | Cannot trace controlling individual. | Vault checkout/session binding; investigate if still ambiguous. |
| **Reviewer is an indirect beneficiary** | May approve privileges benefiting them via team/delegation. | Conflict-of-interest checks. |
| **Same person issues exception and verifies self** | No independent compensating control. | Separate risk acceptance and verification per policy. |

### 16.2. Can Emergency Grants Violate SSD/DSD?

In exceptional scenarios, an emergency role may create **SoD privilege combinations** normally forbidden. Policy can define **controlled exceptions** specifying scope, duration, alerts, and independent approval/post-review; it should never disable SoD across all transactions.

Distinguish:

- **SSD:** one person should not hold two conflicting privileges simultaneously outside a valid exception.
- **DSD:** must not execute both conflicting steps on the same transaction/session against policy.
- **Procedural SoD:** a user must not self-activate and self-ratify an unauthorized action.

If an emergency role genuinely needs broad access, document **which paths were exceptional, which rights were used, and when they were revoked**, rather than recording "emergency bypass" as blanket immunity from all controls.

### 16.3. When Independent Approvers Are Scarce

Not every emergency has a review board waiting. Post-review can **start** by gathering evidence and holding `PENDING` status, then escalating to an authorized reviewer. If the organization permits **dual control or cross-tier independent review**, codify it explicitly in policy. **Never allow the actor to self-sign because "nobody else was around."**

## 17. Emergency Access for Service Accounts and Workload Identities

Emergency actions are not always interactive human logins. Pipelines isolating cloud resources, automated runbooks revoking API tokens, or service principals repairing configurations all wield **powerful privileges**.

### 17.1. Technical Principals Require Owners and Purpose

| Attribute | What to Check |
| --- | --- |
| **`principalId`/`workloadId`** | Which machine identity acted. |
| **`ownerTeam`/`technicalOwner`** | Who is accountable for configuration and post-review. |
| **Automation/runbook version** | Which code/procedure ran and who approved that version. |
| **Trigger source** | Which event triggered it and whether policy permitted it. |
| **Credential type/scope** | Managed identity, federated token, key/certificate, and API rights. |
| **Resource/tenant** | Exact affected resources. |
| **Actions/results** | What the job modified/deleted/changed. |
| **Deactivation/rotation** | How privileges/credentials returned to baseline. |
| **Reviewer independence** | Who reviews if the runbook author also owns the job? |

### 17.2. Never Use Long-Lived Personal PATs for System Rescue

If automation temporarily uses an engineer's **Personal Access Token (PAT)** and that person undergoes Mover/Leaver, post-review must determine:

- Whom the token belonged to, when issued, scope, and expiry.
- Which commands used the token, and whether it leaked in logs, tickets, or scripts.
- Whether the workload can migrate to a governed **managed/workload identity or short-lived credentials**.
- When to revoke the PAT while keeping legitimate jobs running.

Never preserve a Leaver's account just to avoid updating automation. **Job ownership and machine principal lifecycles must remain independent of personal account lifecycles.**

### 17.3. Policy-Level Automation Approval vs. Per-Activation Post-Review

An emergency runbook may be **pre-approved at the policy/version level**. After each activation, verify:

1. The emergency trigger was valid.
2. The exact approved runbook version and actor/workload executed.
3. Actual resource changes matched design scope.
4. Generated elevations/credentials were revoked.
5. Outcomes, post-reviews, and exceptions were recorded.

**Auto-execution does not equal auto-ratification**, especially when actions exceed playbooks or logs are missing.

## 18. Data Model for Post-Event Approval Cases

A case file should separate **activation events**, **effective privileges**, **assessments**, **decisions**, and **remediation tasks** so audit history is never overwritten.

### 18.1. Conceptual Entities

| Entity | Key Fields | Purpose |
| --- | --- | --- |
| **EmergencyEvent** | `eventId`, `incidentId`, `trigger`, `severity`, `activationAt`/`endAt`. | One emergency usage instance. |
| **ActorIdentity** | `subjectId`, `personId`/`engagementId` or `workloadId`, `accountId`. | Identifies which human or workload controlled it. |
| **PrivilegeActivation** | `role`, tenant/resource scope, access path, `sessionRef`. | Captures opened access capabilities. |
| **EvidenceReference** | `evidenceId`, `sourceSystem`, `observedAt`, `integrityRef`. | Traces facts without embedding secrets. |
| **ReviewAssignment** | `reviewerId`, `authorityScope`, `assignedAt`, `dueAt`. | Tracks reviewers and deadlines. |
| **ReviewDecision** | `decisionId`, `result`, `reason`, `policyVersion`, `decisionAt`. | Stores justified decision. |
| **RemediationTask** | `taskId`, `target`, `action`, `owner`, `dueAt`, `state`. | Tracks required fixes. |
| **VerificationEvidence** | `verifiedAt`, `observedState`, `method`, `reviewer`/agent. | Proves final state. |
| **RiskException** | `exceptionId`, `riskOwner`, `mitigations`, `expiresAt`. | Governs items not yet closable. |

### 18.2. Example Event JSON (Hypothetical)

~~~json
{
  "eventId": "emg-20261201-007",
  "incidentId": "inc-20261201-identity-outage",
  "policyId": "EMERGENCY-PROD-RECOVERY",
  "policyVersion": 5,
  "activationAt": "2026-12-01T02:15:00+07:00",
  "eventEndedAt": "2026-12-01T03:10:00+07:00",
  "principalType": "HUMAN",
  "actorSubjectId": "person-1042",
  "engagementId": "EMP-5812",
  "accountId": "breakglass-account-a",
  "privilegeId": "emergency-identity-operator",
  "tenantId": "tenant-a",
  "resourceScope": "identity-recovery",
  "sessionEvidenceRefs": ["pam-session-ref-8801"],
  "alertStatus": "ACKNOWLEDGED",
  "revocation": {
    "state": "REVOKED_VERIFIED",
    "verifiedAt": "2026-12-01T03:18:00+07:00",
    "evidenceRef": "verify-8808"
  },
  "postEventReview": {
    "state": "RATIFIED_WITH_ACTIONS",
    "reviewerSubjectId": "person-2088",
    "decisionAt": "2026-12-01T09:30:00+07:00",
    "reason": "Valid recovery; one fallback alert was missing.",
    "remediationTaskRefs": ["fix-alert-103"]
  }
}
~~~

This is an **illustrative internal schema**, not a standard PAM, SCIM, or OAuth API format. IDs and timestamps are entirely hypothetical. In real systems, states may arrive across **multiple asynchronous events**; store event versions and never overwrite prior evidence.

### 18.3. Distinct Mandatory Milestones

~~~text
triggerDetectedAt
activationAt
firstPrivilegedActionAt
incidentContainmentAt
lastPrivilegedActionAt
eventEndedAt
revocationRequestedAt
revokedVerifiedAt
reviewAssignedAt
reviewDecisionAt
remediationVerifiedAt
~~~

**"Incident resolved" differs from "privileged access revoked," which differs from "post-event review completed."** Reports must separate all three timelines to expose residual privilege windows and delayed reviews.

## 19. Controlled Decision Logic (Pseudocode)

~~~text
openPostEventReview(emergencyEvent):
    requireKnownEventAndIncidentReferences(emergencyEvent)
    actor = correlateIdentityUsingTrustedSources(emergencyEvent)
    preserveEvidenceReferencesAndSourceVersions(emergencyEvent)

    if actor is unknown:
        openIdentityExceptionWithRiskMitigation(emergencyEvent)

    collectActivationScopeSessionAndTargetActions(emergencyEvent)
    triggerOrVerifyPrivilegeRevocationWithoutWaitingForApproval()
    approver = chooseIndependentAuthorizedReviewer(
        emergencyEvent.policyId,
        emergencyEvent.riskTier,
        currentReviewerAuthority()
    )
    assignReviewWithDueAtAndImmutableAuditRefs(approver)

evaluatePostEvent(emergencyEvent, authenticatedReviewer):
    verifyReviewerAuthorityNow(authenticatedReviewer)
    rejectSelfApprovalAtCanonicalPersonAndControlLevel()
    evidence = loadEvidenceWithIntegrityAndFreshnessChecks()
    policy = loadApplicablePolicyVersionAtActivationTime()
    current = loadCurrentJmlAndPrivilegeStateForFutureAccess()

    if evidence is insufficient:
        return INDETERMINATE_WITH_OWNER_AND_MITIGATION
    if suspiciousOrUnauthorizedActionsExist(evidence, policy):
        referToSecurityInvestigationAndProtectEvidence()
        return REJECTED_OR_ESCALATED
    if legitimateButControlsNeedRemediation(evidence, policy):
        openTrackedRemediationWithDueAtAndVerification()
        return RATIFIED_WITH_ACTIONS

    recordReasonEvidenceScopeAndDecisionTime()
    return RATIFIED

closePostEventCase(case):
    requireReviewerDecisionOrDocumentedEscalatedResolution()
    requireAllCriticalRemediationVerifiedOrApprovedTimeBoundException()
    requireRevocationEvidenceOrExplicitTrackedUnverifiableRisk()
    attachAuditTimelineAndOwnerSignoff()
    closeOnlyWithinDocumentedAssuranceScope()
~~~

**Pseudocode illustrates logical flow**, not production-ready code. Real implementations must handle request versions, idempotency, audit integrity, concurrent events, timeouts, reviewer permissions, provider failures, and organizational exception policies.

### 19.1. Never Accept Client-Supplied Decisions

Never accept payloads with actor-supplied `reviewApproved=true` or `approverId` as approval proof. Endpoints must derive the **authenticated reviewer**, verify authority/SoD, and bind the decision to **`eventId`, action scope, policy version, and evidence snapshot**.

### 19.2. Which Policy Version Applies?

Separate two perspectives:

- **Evaluating past actions:** use the policy effective **at activation/usage time**, alongside applicable obligations.
- **Governing remaining privileges:** use current policy and state to decide whether to **retain, reduce, or revoke**.

Applying newer policies retroactively without clarifying changes yields inconsistent reviews. Conversely, old policies never justify retaining privileges that are now prohibited.

## 20. Case Study 1 – IdP/SSO Outage and Legitimate Break-Glass

**Hypothetical context:** IdP stopped issuing logins, blocking operations from repairing identity gateway configs via SSO. The organization maintains a policy-governed backup emergency account.

### 20.1. Timeline

| Hypothetical Time | Event | Evidence to Retain |
| --- | --- | --- |
| **02:10** | Monitoring confirms IdP outage. | Incident ref, alert source, impact level. |
| **02:15** | On-call engineer activates valid break-glass. | Actor, account, checkout/activation metadata. |
| **02:16** | Alert dispatched to Security/on-call. | Sent timestamp and acknowledgement. |
| **02:20–03:00** | Actor executes permitted recovery changes. | Session/command metadata, change reference. |
| **03:10** | IdP recovers; emergency session closes. | Service state, session end. |
| **03:18** | PAM and apps verify emergency rights no longer usable out of scope. | Revoke/readback and session evidence. |
| **09:30** | Independent reviewer inspects logs and decides. | Review record, policy version, conclusion, and rationale. |

### 20.2. Correct Conclusion

Suppose all operations matched purpose and sessions closed, yet fallback alerting lagged while secondary monitoring failed. The reviewer may record:

~~~text
Decision: RATIFIED_WITH_ACTIONS
LegitimateEmergency: YES (per evidence and effective policy)
ActionsInScope: VERIFIED
PrivilegeRevocation: VERIFIED
Finding: Alert fallback did not meet policy timing
ActionOwner: Security Operations
FollowUp: Test fallback alert channel and retain evidence
~~~

**Do not call this a "pre-approved bypass"**; it is a usage under an existing emergency mechanism, evaluated and concluded post-event.

### 20.3. What Would Change the Conclusion?

- Unable to link the emergency account to a specific actor.
- Data export operations unrelated to recovery.
- A new admin role remaining persistent post-outage.
- Event occurred outside actual emergency window or used a Leaver's account.
- Logging disabled or unjustified audit policy changes observed.

Such signals require investigation, violation classification, and potentially **non-ratification**, even though the IdP recovered.

## 21. Case Study 2 – Using Emergency Access to Bypass Normal Process

**Hypothetical context:** A team wants to deploy a production change late in the day. No severe incident exists, and IAM/IGA and PAM approvals remain available, yet the operator dislikes waiting for approvers. They trigger emergency access citing "deadline."

| Criterion | Hypothetical Observation | Assessment |
| --- | --- | --- |
| **Emergency situation** | No outage/incident meeting policy. | Lacks emergency justification. |
| **Normal approval path** | Operational. | Lower-risk alternative existed. |
| **Scope** | Full production admin instead of narrow deploy role. | Exceeded least privilege. |
| **Actions** | Changed config outside approved change. | Requires impact and owner check. |
| **Session/token** | Issued token still valid post-deploy. | Needs revocation and verification. |

### 21.1. Proper Handling

1. **Do not auto-ratify** simply because the deployment succeeded.
2. Revoke or restrict remaining privileges; read back target permissions.
3. Diff applied changes against baseline and inspect logs.
4. Security/owners evaluate the policy violation, impact, and appropriate actions.
5. Fix JIT/access request workflows so routine work never resorts to emergencies.
6. Record decision, incident/exception if applicable, remediation, and evidence.

**Lesson:** post-event review must be capable of returning **`NOT_RATIFIED`**, otherwise it devolves into a rubber-stamping formality.

## 22. Case Study 3 – Mover/Leaver and Residual Emergency Privileges

**Hypothetical context:** An engineer moved out of SRE yet retained an emergency eligible role in PAM. They used it during a production incident; later HRIS emitted an effective Leaver event while an API token remained alive.

### 22.1. Questions Never to Skip

1. At activation time, did the engineer **still belong to the emergency-eligible group**?
2. Did the old role persist due to a **stale dynamic group, direct PAM grant, or role-transfer bug**?
3. What actions did they take, and were they directly tied to the incident?
4. Was Leaver `effectiveAt` before or after the actions?
5. Which privileges could the post-Leaver token/session still execute?
6. Who holds independent review authority if their former manager also moved?
7. Was revocation completed across PAM, IdP, cloud, app-local, and API issuers within scope?

### 22.2. Phased Decision Table

| Phase | Objective | Prohibited Inference |
| --- | --- | --- |
| **Pre-Mover** | Check whether emergency rights were validly granted originally. | Because it was once valid, it remains valid now. |
| **Post-Mover, pre-Leaver** | Evaluate eligibility and actions under then-effective policy. | Saving the service excuses residual grants. |
| **Post-Leaver `effectiveAt`** | Block all invalid privileged paths, verify, and investigate. | IdP disabled proves API tokens are revoked. |
| **At post-review** | Establish facts, phased decisions, root causes, and remediation. | Decision allows reopening a terminated engagement's account. |

### 22.3. Expected Outcome

With sufficient evidence, review may acknowledge **useful recovery actions** while still recording **privilege creep, eligibility non-compliance, or residual token windows**. Decisions must detail **what was valid vs. invalid**, act per policy, and fix JML sync—never compressing everything into a boolean `approved=true`.

## 23. Case Study 4 – Workload Rescues System Yet Leaves Cloud Credential Behind

**Hypothetical context:** Automation triggered to isolate a cloud service upon compromise indicators. The runbook was pre-approved, yet during the emergency the job created a new API credential and failed to revoke it upon completion.

### 23.1. Post-Review Splits into Two Conclusions

| Evaluated Item | Evidence | Possible Conclusion |
| --- | --- | --- |
| **Incident trigger** | Security alert, incident, timestamp. | Met conditions to run emergency runbook. |
| **Workload identity** | Service principal, `ownerTeam`, runbook version. | Valid principal with owner. |
| **Used privileges** | Resource action logs, role policy. | Isolation actions stayed in scope. |
| **New credential** | Credential inventory, issuer, scope, `createdAt`. | Unnecessary residual privilege; must revoke. |
| **Cleanup execution** | Revocation request/readback/API access check. | Not VERIFIED until target checked. |
| **Post-event decision** | Independent reviewer, evidence. | May be `RATIFIED_WITH_ACTIONS` per policy, yet risk stays `OPEN`. |

### 23.2. Correct Actions

Instead of hastily deleting a workload needed for investigation, the accountable team:

1. Checks which workloads/jobs use the credential.
2. Migrates valid operations to **managed/workload identities, short-lived tokens, or governed roles** where feasible.
3. Revokes excess credentials and roles per change plan.
4. Reads back effective access and tests within authorized bounds.
5. Adds cleanup steps to the runbook and regression-tests the new version.
6. Records how long the credential persisted unnecessarily, the risk owner, and remediation verification.

**Lesson:** automation successfully completing an emergency task does not guarantee its elevated privileges disappeared.

## 24. Risks from Late Events, Retries, and Decisions on Stale Snapshots

IAM/JML systems are distributed. An emergency event, revoke task, or review decision may arrive out of chronological order.

### 24.1. A Dangerous Scenario

~~~text
02:15  Emergency JIT role activated for Person P-1042.
03:10  Incident ends; system requests revocation.
03:11  Role-revocation connector times out; state UNKNOWN.
03:12  Employee receives immediate-effective Leaver event.
03:15  Retry of an old activation job attempts to re-assign emergency role.
09:30  Reviewer ratifies the 02:15 session based on valid evidence.
~~~

If buggy, a system might interpret the 09:30 ratification as **permission to re-grant the role**. That fundamentally misuses post-event approval.

### 24.2. Necessary Controls

| Control | Purpose |
| --- | --- |
| **Event ID and idempotency key** | Prevent duplicate activation/revocation processing. |
| **Source version/`effectiveAt`** | Prevent old Mover/Joiner events overriding new Leaver events. |
| **Current authoritative JML lookup** | Check subject state before any still-effective grant/elevation. |
| **Review decision bound to past event** | Post-review conclusion is never a new authorization grant. |
| **Separate command domains** | Review API has no permission to issue admin roles directly. |
| **Target readback & retry reconciliation** | Timeouts are not misread as success/failure. |
| **Exception on unverifiable access** | Unclear privileges carry an owner and mitigations. |
| **Audit immutable versioning** | Preserve traceable order of decisions and edits. |

### 24.3. Never Let Ratification Generate Future Validity

A safe design enforces:

~~~text
POST_EVENT_RATIFICATION
  -> updates only review state for the historical eventId
  -> never triggers GRANT, ACTIVATE, or REOPEN_ACCOUNT

NEW_PRIVILEGE_REQUEST
  -> separate workflow checking current JML + eligibility + SoD
  -> pre-approval or separate emergency procedure if valid
~~~

These are **recommended architectural rules**, not standard API names. The goal is separating **historical evaluation** from **future provisioning**.

## 25. Testing the Post-Event Approval Process

Do not wait for a real outage to discover reviewer routing, session records, or revocations fail. Conduct **tabletop exercises, integration tests, and controlled break-glass drills** in safe environments.

### 25.1. Baseline Test Matrix

| Test ID | Condition | Expected |
| --- | --- | --- |
| **PE-01** | Valid emergency activation, complete session record. | Event, alert, and post-review created with owner and deadline. |
| **PE-02** | Actor signs into secondary reviewer account to ratify. | Self-approval rejected via canonical Person. |
| **PE-03** | Reviewer moved and lost authority. | Revalidated and rerouted; reject approval via stale link. |
| **PE-04** | Valid incident, role failed to revoke. | Review decision and revoke state stay separate; exception OPEN. |
| **PE-05** | "Emergency" reason lacks qualifying incident. | No auto-ratify; requires review/investigation. |
| **PE-06** | Session evidence missing due to log collector outage. | `INDETERMINATE` or handled per policy; never infer `PASS`. |
| **PE-07** | Break-glass account closed yet API token remains active. | Residual access alert and remediation. |
| **PE-08** | Leaver occurs post-activation, pre-reviewer decision. | Revoked on time; review does not restore role. |
| **PE-09** | Two review decisions arrive concurrently for same event. | Version/concurrency control prevents two active conflicting results. |
| **PE-10** | Review overdue. | Independent reminder/escalation; never auto-approved. |
| **PE-11** | Revoke API returns HTTP 204; app-local admin stays ACTIVE. | Not `REVOKED_VERIFIED`; direct path must be fixed. |
| **PE-12** | Emergency workload left live credential post-incident. | Cleanup/rotation/readback and post-action risk tracking. |
| **PE-13** | Genuine emergency yet failed to fix underlying problem. | Evaluate conduct per policy; do not use "not restored" as sole criterion. |
| **PE-14** | Post-event approval replayed to trigger new privilege. | Grants nothing; review decision stays bound to historical event. |

### 25.2. Pair Positive and Negative Tests

- **Positive:** policy-compliant emergency event with actor, evidence, independent reviewer, and revoked rights completes cleanly.
- **Negative:** out-of-policy events, self-approvals, missing evidence, or residual tokens are **detected and handled**, never marked complete.
- **Boundary:** right before/after `expiresAt`, manager changes, Mover/Leaver, differing timezones, overdue sessions.
- **Failure injection:** PAM unavailable, SCIM timeout, audit sink failure, late HRIS events, unreachable reviewers.

### 25.3. Tests Must Not Introduce New Risk

Drills should use only **owned test accounts, authorized scenarios, narrow scope, and synthetic data**; verify cleanup via readback. Never break production IdPs, open tenant-wide admin, or access real data just to prove break-glass exists. When production checks are required, use methods approved by security/change owners with strict scope and time bounds.

## 26. Post-Review Reports and Audit Evidence

A post-event approval report must account for both **privilege usage** and **approval/rejection decisions**:

### 26.1. Recommended Audit Fields

| Field | Meaning |
| --- | --- |
| **`eventId`, `incidentId`, `traceId`** | Links activation, incident, and post-event review. |
| **`policyId`/version** | Rules effective at activation. |
| **`actorSubjectId`, `personId`/`engagementId`, `accountId`** | Identifies which principal and human used privileges. |
| **`workloadId`/`ownerTeam`** | Accountability for non-human events if applicable. |
| **`roleId`, `resourceScope`, `accessPath`** | Which privileges, tenant, and access route. |
| **`activationAt`, `actionTimes`, `eventEndedAt`** | Privilege usage timeline. |
| **`evidenceRef`/`sourceObservedAt`** | Log sources, freshness, and integrity. |
| **`reviewerSubjectId`, `authorityRef`** | Who evaluated and why they held approval authority. |
| **`decision`, `reason`, `decisionAt`** | Conclusion and justification. |
| **`sodOutcome`, `exceptionRef`** | SoD, risk, and exceptions. |
| **`revokeRequestId`, `providerResult`** | Actual revocation commands. |
| **`revokedVerifiedAt`, `verificationMethod`** | Evidence privileges are no longer usable in scope. |
| **`remediationTasks`, `owner`, `dueAt`** | Remaining fixes and accountable owners. |

### 26.2. Sample Executive Summary

~~~text
POST-EVENT EMERGENCY ACCESS REVIEW – EXAMPLE
Incident: INC-20261201-IDENTITY-OUTAGE
Review as-of: 2026-12-01 10:00 +07:00
Policy: EMERGENCY-PROD-RECOVERY / version 5

Actor / principal: P-1042 / breakglass-account-a
Activation: 02:15      Session ended: 03:10
Purpose: Restore identity gateway during SSO outage

Emergency legitimacy: Supported by incident evidence
Actions: Within reviewed recovery scope
Post-event decision: RATIFIED_WITH_ACTIONS
Reviewer: Independent security owner

Revocation: REVOKED_VERIFIED at 03:18
Outstanding finding: Alert fallback delayed
Finding owner: Security Operations
Remediation due: per approved policy
Assurance limitation: only listed app/session paths verified
~~~

This sample is **hypothetical data**, not a real enterprise record. Every conclusion needs evidence; if data is missing or scope unchecked, record **`UNKNOWN`/`NOT_VERIFIED`**, never fill in "0 risk."

### 26.3. Snapshots and Post-Review Amendments

If new findings emerge after a reviewer signs off, never overwrite old records as though everything were known earlier. Maintain:

1. Original **decision event** with version, reviewer, and evidence snapshot.
2. **Supplemental finding** with new timestamp and source.
3. **Reopened review/escalation** when findings alter conclusions.
4. Separate **remediation and verification events**.

This lets auditors distinguish **decisions based on available information** from **subsequently discovered facts**.

## 27. KPIs for Post-Event Approval

Organizations should measure **completeness, timeliness, independence, and remediation effectiveness**, not solely "% Approved."

| Metric | Suggested Calculation/Observation | What It Reflects |
| --- | --- | --- |
| **Emergency event capture rate** | Events with cases and owners ÷ events detected across sources. | Inventory completeness. |
| **Alert delivery/ack latency** | Elapsed time from activation to alert/ack per SLA. | Does monitoring work in emergencies? |
| **Post-event review coverage** | In-scope events assigned a review ÷ mandatory events. | Review coverage. |
| **Timely independent review rate** | Qualified reviews completed on time ÷ reviews due. | Discipline and SoD in post-review. |
| **RATIFIED / REJECTED / INDETERMINATE distribution** | Event counts by decision with rationale. | Review quality and issue-detection rate. |
| **Revocation verification rate** | Verified-revoked emergency paths ÷ paths requiring revocation. | Whether privileges actually ended. |
| **Post-event residual privilege count** | Grants/sessions/tokens confirmed persisting past need. | Residual risk. |
| **Revoke verification latency** | `revokedVerifiedAt - endOfNeededAccessAt`. | Exposure window after need ended. |
| **Remediation overdue count** | Findings not `VERIFIED` and past `dueAt`. | Post-emergency control debt. |
| **Evidence completeness rate** | Events with sufficient evidence per risk tier ÷ events needing evidence. | Decision reliability. |
| **Self-approval attempts blocked** | Blocked attempts due to matching actor/approver or conflicts. | Health of independence controls. |
| **Unauthorized emergency usage** | Verified events failing policy criteria. | Using emergencies to bypass normal processes. |
| **Unverifiable access paths** | Access paths where effective access cannot be checked. | Assurance boundaries. |
| **Break-glass readiness** | Drill outcomes, owners/monitoring/credential policies. | Rescue capability under control. |

### 27.1. Never Treat Approval Rate as a Success Metric

A system reporting **100% RATIFIED** could be genuinely well-governed, or reviewers might simply click Approve without independent scrutiny. Examine:

- How many activations occurred, and were they **business-legitimate**?
- How many events **lacked sufficient evidence**?
- How many privileges remained usable post-event?
- How many drifts were fixed and **`VERIFIED`**?
- Is emergency access abused as a substitute for routine access requests?

### 27.2. Denominators and Boundaries

If zero emergencies occurred in a period, never record `0/0` as 100% review success; report **N/A, none occurred**. If PAM observes only 80% of systems, state **coverage explicitly**, never claiming zero enterprise-wide emergency usage.

## 28. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| **Everything emergency is auto-approved afterward** | Post-review loses meaning; abuse becomes habitual. | Independent reviewers empowered to return RATIFIED/REJECTED/INDETERMINATE. |
| **Equating incident resolved with review completed** | Residual privileges/tokens or out-of-scope actions go unexamined. | Separate recovery, revocation, and review states. |
| **Actor self-approves via secondary admin account** | Pseudo-independent self-approval. | SoD by canonical Person and owner/controls. |
| **No alert when break-glass activates** | Fails to catch timely abuse or credential sharing. | Alerts, fallback channels, and periodic tests. |
| **Trusting PAM session ended means all privileges gone** | Local roles, cloud tokens, PATs stay live. | Read back effective access per target/path. |
| **Waiting for post-review before revoking** | Unnecessarily prolongs high-privilege window. | Revoke/mitigate immediately when purpose ends. |
| **Using current policy to judge all historical events** | Wrong conclusions as policies evolve. | Store policy version effective at activation; apply current policy to remaining rights. |
| **Ignoring Joiner/Mover/Leaver** | Ineligible actors or reviewers who lost authority. | Check authoritative lifecycle/`effectiveAt`. |
| **Merging REJECTED with PENDING** | Hides policy violations or missing evidence. | Explicit enums and separate escalation paths. |
| **Exceptions lacking owner/expiry** | Indefinitely legitimizes risk. | Authorized risk acceptance with deadlines and controls. |
| **Deleting logs post-incident** | Destroys investigative and audit proof. | Protect evidence and event history. |
| **Using Leaver accounts for automation** | Residual access outliving personal lifecycle. | Managed/workload identities, transfer owners, and credential lifecycles. |
| **Post-review relying solely on user testimony** | Lacks proof of actual actions. | PAM/API audits, change records, target readbacks. |
| **Skipping post-emergency change checks** | Policies/configs/secrets remain loosened. | Baseline diffs, fixes, and verification. |
| **Re-granting privileges when a case is RATIFIED** | Turns historical review into a new JML-violating grant. | Separate review and activation APIs; verify current sources. |

## 29. Post-Event Approval Implementation Checklist

### 29.1. Policy and Preparation

1. Are **valid emergency scenarios**, authority, risk tiers, scope, and durations defined?
2. Are **pre-approval, emergency exceptions, and post-event approval/review** distinguished?
3. Do break-glass/JIT/PAM mechanisms have owners, eligible identities, credential custody, and test plans?
4. Is there a **fallback alert/notification channel** when normal IdP/PAM/monitoring fail?
5. Are **acknowledgement, revocation, post-review, and remediation** deadlines set by policy?

### 29.2. During Event

6. Does every activation capture **`eventId`, `incidentId`, actor/principal, role, tenant, scope, and timestamps**?
7. Are sessions/commands or actions audited while protecting evidence without leaking secrets?
8. Is the actor verified and mapped to the right Person/Engagement or `workloadId`/owner?
9. Are privileges restricted to **emergency purpose**, least privilege, and minimum duration?
10. When anomalous activity appears, is a dedicated **incident response** track triggered?

### 29.3. Post-Event: Privileges and Evidence

11. Were **PAM/JIT sessions** closed, roles/tokens/PATs revoked, and credentials handled per policy?
12. Are **`REVOKE_REQUESTED`, `ACKNOWLEDGED`, and `REVOKED_VERIFIED`** distinguished?
13. Were **IdP/directory, SCIM, SaaS local roles, cloud/APIs, and sessions** read back in scope?
14. Are **`UNKNOWN`/`UNVERIFIABLE`** paths marked explicitly when actual access cannot be verified?
15. Were changes to configurations, policies, secrets, data, and logging diffed against baseline?
16. Are evidence versions, source timestamps, trace IDs, and integrity protections preserved?

### 29.4. Post-Review and Decision

17. Do reviewers and approvers hold **valid authority independent of actor/beneficiary**, preventing self-approval?
18. Are past actions judged against **policy at activation time** while remaining privileges follow current JML?
19. Are **`RATIFIED`, `RATIFIED_WITH_ACTIONS`, `REJECTED`, and `INDETERMINATE`** distinguished?
20. When reviewers miss deadlines, is **escalation** triggered instead of auto-approval?
21. For invalid actions, are investigation, consequence handling, and evidence preservation enforced?
22. For insufficient evidence, are gaps, owners, deadlines, and risk mitigations recorded?
23. Are ratification decisions bound **strictly to the historical event**, never issuing new grants?

### 29.5. Lifecycle and Improvement

24. Are Joiners blocked from emergency privileges prior to Start date unless policy allows?
25. Are Movers stripped of **old eligibility/roles** with approvers/reviewers updated from trusted sources?
26. Are Leavers blocked across **all emergency paths**, including sessions/tokens and stale grant retries?
27. Are Rehires evaluated under new engagements without restoring old secrets/approvals?
28. Do service/workload principals have proper owners, scopes, credential lifecycles, and cleanup?
29. Do findings/exceptions have **owners, severities, `dueAt`, acceptance authority, and verified closure**?
30. Are drills conducted for **outages, missing logs, timeouts, self-approval, reviewer Mover/Leaver, and residual tokens**?
31. Do KPIs separate **event capture, independent review, revocation verification, and overdue remediation**?
32. Do reports disclose **observability limits** rather than claiming absolute safety?

## 30. Conclusion: Ratifying the Past Never Replaces Controlling the Present

In emergency access, organizations must satisfy two simultaneous needs:

~~~text
TIMELY RECOVERY / RESPONSE
  Pre-prepared emergency paths, valid actor and scope
                   |
                   v
TERMINATE EMERGENCY RIGHTS WHEN NEED ENDS
  Close sessions, revoke credentials/roles, check effective access
                   |
                   v
INDEPENDENT, EVIDENCE-BACKED POST-REVIEW
  Evaluate legitimacy, purpose, scope, time, SoD, impact
                   |
                   v
TRANSPARENT DECISION + DRIFT REMEDIATION
  Ratified / with actions / rejected / indeterminate
                   |
                   v
IAM LIFECYCLE AUDIT AND IMPROVEMENT
  JML, PAM, IdP/SSO/SCIM, role/credential/session, testing
~~~

**Key takeaway:** **Post-event approval is an independent, evidence-based assessment of past emergency privilege usage—never a blank check for unapproved actions**. Systems must know **who used which privileges, when, why, and in what scope**, preserve evidence, and **revoke privileges immediately once no longer needed** without waiting for reviewers. Reviewers may **ratify, require fixes, reject, or conclude insufficient evidence**; every exception needs an owner, deadline, and compensating controls. Connected with **Joiner–Mover–Leaver, IdP/SSO, SCIM, RBAC/ABAC, PAM/JIT, service accounts, and auditing**, post-event review preserves response agility **without turning emergency privileges into residual access or accountability gaps**.
