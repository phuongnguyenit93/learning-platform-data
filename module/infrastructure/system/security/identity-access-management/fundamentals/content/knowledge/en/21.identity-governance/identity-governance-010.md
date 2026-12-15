# Exception Management

## 1. What is an IAM exception?

**Exception management** is the process of identifying, evaluating, approving, enforcing, monitoring, and terminating approved deviations from a standard IAM requirement or policy within a defined scope.

For example, policy requires enterprise applications to integrate single sign-on via the organization's identity provider. A legacy application does not yet support integration but must remain operational during a transition period. The organization may evaluate an exception for that specific application and necessary user group, accompanied by compensating controls, an accountable owner, review milestones, and an exit plan.

An exception is not a blanket exemption. It applies only to the approved policy requirement, identities, resources, actions, timeframe, and conditions. Allowing local login in an application does not mean bypassing that application's data access controls.

In this article, "exception" refers to governance and policy exceptions, not error-catching and handling mechanisms in a programming language.

NIST CSF 2.0 places managing, assessing risk impacts, recording, and tracking changes and exceptions under outcome ID.RA-07. Implementation examples also mention reviewing, approving, and re-evaluating accepted risks. This is governance guidance; specific processes must still be defined by the organization. [NIST Cybersecurity Framework — ID.RA-07](https://csrc.nist.gov/Projects/Cybersecurity-Framework/Filters).

## 2. Distinguishing exceptions from similar situations

| Situation | Characteristic | Handling approach |
|---|---|---|
| Standard access grant | Request falls within current policy | Use standard access request and approval workflow |
| Managed exception | Proposed deviation from policy, evaluated and decided under proper authority | Track scope, conditions, risks, and exception lifecycle |
| Unauthorized drift | Actual configuration or permissions deviate from policy without valid decision | Remediate drift; do not automatically treat as an exception |
| Operational incident | Connector failure or unresponsive application | Resolve incident and assess whether emergency mechanism is needed |
| Emergency access | Special mechanism used to handle a defined situation | Apply emergency workflow with evidence and post-use review |
| Policy change | Many cases indicate a general requirement needs adjustment | Perform policy change management; do not bulk-renew to mask issues |

A long-standing permission does not automatically become valid. Similarly, one team frequently requesting exceptions does not prove the policy requirement should be dropped. Root causes, feasibility, and actual risks must be examined.

If non-compliant accounts are discovered prior to approval, record the actual timeline accurately. A subsequent decision can authorize operation from a new point forward, but should not be backdated to make unauthorized periods look pre-approved.

## 3. Common IAM exception scenarios

Exceptions can appear across multiple parts of the identity lifecycle:

- Legacy applications not yet supporting SSO or required authentication methods.
- Workloads still relying on long-lived credentials while migrating to a better mechanism.
- One person temporarily needing to perform two duties normally required to be separated.
- Contractor accounts needing to persist past the initial end date for work handover.
- Incident response tasks needing higher privileges than standard roles for a brief period.
- Systems not yet supporting automated revocation or lacking reconciliation data.

These examples are situations requiring evaluation, not a pre-approved list. Before opening an exception, check whether standard policy can be met through a narrower scope, different role, appropriate account, or process change.

Temporary access is also not always an exception. If policy already permits on-demand administrative privileges with approval and short duration, granting via that mechanism is normal operation. Only when departing from a specific requirement must an exception be defined.

## 4. What questions must an exception record answer?

### 4.1. Which policy is proposed to be varied?

The record must cite the requirement code or identifier, version, and relevant control details. "Request security exception" is too broad. A better description is: application A does not yet integrate with the identity provider per the SSO requirement of the current policy version.

Separate what is proposed to vary from what must still be obeyed. An exception to the SSO requirement does not implicitly alter account durations, least-privilege rules, data access permissions, or audit accountability.

### 4.2. Who and which resources are in scope?

Identify managed identities or groups, target accounts, applications, environments, roles, and actions. A scope of "entire department" may be wider than the few individuals conducting handover.

If using a group to enforce an exception, control group membership. Approval for five people does not justify adding a sixth person later. Depending on policy, adding members may require re-evaluation or a new decision.

### 4.3. Why cannot the standard approach be met?

Justification requires evidence and considered alternatives: technical constraints, vendor dependencies, migration timelines, or operational impact. "More convenient," "users dislike it," or "manager requested urgently" do not explain why departing from policy is necessary.

Assess both the risk of allowing and the impact of disallowing. This comparison guides practical solutions without removing authorization requirements for acceptance.

### 4.4. Who is accountable and when does it end?

The record needs an exception owner, resource owner, evaluator, authorized risk acceptor, implementer, and monitor. Roles may be held by a team, provided accountability is clear enough to contact and act.

Temporary exceptions need start time, end time, review milestones, and exit criteria. Beyond an expiration date, include a remediation plan with assignees and verifiable milestones. Writing only "until upgrade completes" allows an exception to persist indefinitely with no one accountable for progress.

## 5. Risk assessment and compensating controls

### 5.1. Describe risk through concrete scenarios

Do not merely enter a "medium" label on a form. Explain which actor could exploit which weakness and to what consequence. For example, local logins bypassing the central identity system may prevent termination revocations from syncing automatically.

Factors to consider include data sensitivity, privilege level, system reachability, affected identity count, duration, and detection or revocation capability. Risk also depends on other permissions held by the same identity, not solely the permission in one standalone request.

Scoring models can support comparisons under internal methodology, but numbers do not replace reasoning. No universal formula proves that adding one monitoring measure reduces every risk type by exactly one tier.

### 5.2. Compensating controls must address the risk

A **compensating control** is a measure used to reduce risk when standard controls cannot yet be fully met. It requires an objective, owner, verification method, and response when it ceases operating.

| Gap or risk | Measures to consider | Limitations to evaluate |
|---|---|---|
| Local accounts not auto-revoked | Account inventory with owners, reconciliation, and termination-triggered revocation flow | Still carries latency and human execution dependency |
| Application reachable only via control gateway | Strong auth at gateway, restricted connection paths, blocking direct target access | Meaningful only if no path bypasses the gateway |
| Workload still uses long-lived secrets | Store in secret manager, restrict permissions, control readers, and rotate appropriately | Does not fully eliminate secret copying or leakage risk |
| Two sensitive duties temporarily by same person | Shorten duration, add independent review of business outcomes | Post-hoc review does not always replace preventive blocking |
| Elevated privilege needed for a task | Grant for exact task and duration, monitor usage, maintain termination capability | Privileges still carry impact while active |

Measures in the table are options to evaluate, not automatic proof of equivalent protection. For example, IP allowlisting does not replace identity authentication; log monitoring aids detection but does not itself block an erroneous operation.

When approving conditionally, confirm mandatory controls are deployed and tested before activating the exception. A plan stating "alerts will be enabled" is not equivalent to active alerts with a responder.

### 5.3. Residual risk must be accepted under proper authority

**Residual risk** is the risk remaining after accounting for controls. Accepting risk does not make risk vanish; it records that an authorized party agrees to operate under defined conditions.

Security teams can assess and recommend, while policy must specify who is authorized to accept risk. Administrators able to edit configurations do not automatically hold authority to decide every exception.

If a request exceeds an approver's exemption authority, escalate to the proper level or choose a compliant alternative. Do not use a routine approval signature to substitute for authority the signer lacks.

## 6. Lifecycle of an exception

```mermaid
flowchart TD
    A[Propose and define scope] --> B[Assess alternatives and risk]
    B --> C{Authorized decision}
    C -->|Deny| D[Do not activate exception]
    C -->|Conditional approval| E[Deploy and verify controls]
    E --> F{Approved conditions met?}
    F -->|Not yet| G[Hold pending or re-evaluate]
    F -->|Yes| H[Activate within exact scope]
    H --> I[Monitor and review periodically or by event]
    I --> J{Still valid?}
    J -->|Yes| I
    J -->|No or expired| K[Terminate and remediate permissions or config]
    K --> L[Verify target state]
    L --> M[Close record with evidence]
```

Illustrative internal states may include `REQUESTED`, `UNDER_REVIEW`, `APPROVED`, `ACTIVE`, `ENDING`, and `CLOSED`. Distinguish an approved exception from one deployed with all prerequisites met; never report active compliance while mandatory controls remain absent.

Similarly, administrative expiration does not prove the configuration was removed from the application. Tracking **decision validity** separately from **execution progress** may be needed to surface cases expired yet technically unclosed.

Any significant change in scope, permissions, subjects, duration, or conditions requires impact assessment. Do not edit old record contents directly and reuse prior approval signatures for different contents. Preserving versions and history clarifies which decision applies to which configuration.

## 7. Example: legacy application not integrated with SSO

Suppose a production scheduling application does not yet support SSO and is scheduled for replacement. Organizational policy requires SSO for applications in this scope. Operations proposes continuing local accounts during transition.

An exception proposal can be narrowed as follows:

- Apply only to the specified application and environment, with an approved list of operational identities.
- Use individual accounts linked to central identities; no shared shift account.
- Assign only roles needed for operations; evaluate admin accounts separately.
- Restrict access paths through a controlled gateway if architecture allows, while verifying no direct out-of-scope paths exist.
- Establish termination event sources, revocation executors, account reconciliation, and alerting.
- Include a migration plan, progress checkpoints, and a specific expiration date.

The record must still describe residual risk: local accounts may not sync status instantly with the identity system, and the application may have logging or session limitations. Additional controls must be evaluated against those limits.

An illustrative record structure might look like:

```yaml
exceptionId: iam-exception-028
revision: 1
policyRequirement: central-sso-for-workforce-applications
resource: production-scheduling-legacy
environment: production
scopeReference: approved-identities-revision-1
owner: production-application-owner
riskAcceptanceReference: risk-decision-142
startsAt: '2026-12-01T09:00:00+07:00'
endsAt: '2026-12-15T09:00:00+07:00'
nextReviewAt: '2026-12-08T09:00:00+07:00'
compensatingControls:
  - named-local-accounts
  - controlled-access-path
  - offboarding-and-account-reconciliation
exitPlanReference: migration-plan-073
activationStatus: pending-verification
```

Field names and values here are illustrative only, not a product schema. References must point to verifiable evidence; the string `controlled-access-path` alone does not prove access paths were restricted.

When the end date arrives, the outcome is not just changing record status. Operations must execute the approved plan: migrate users to the new application, shut down the old access path, or bring the system into policy compliance. Then verify related accounts, configurations, and access paths before closing.

## 8. Enforcing exceptions within exact scope

### 8.1. Avoid exclusions broader than the decision

A policy-level exclusion configuration can impact more applications or controls than intended. Before applying, inspect what is actually bypassed, which policies still apply, and access possibilities via other paths.

Do not resolve an exception for a few accounts by turning off a policy organization-wide. If the platform lacks narrow enough scoping, feed that constraint back into risk assessment and option selection; do not claim exact-scope enforcement when the tool only supports broader settings.

### 8.2. Control exclusion groups and configurations

Exclusion groups, allowlists, or exception configuration records can effectively alter access rights. Restrict who can edit them, log history, and reconcile against approved lists.

Where possible, link each configuration to an exception ID and decision version for traceability. Deployment retries must check whether the decision remains valid; stale jobs must not re-add a member after an exception has ended.

### 8.3. Do not skip runtime authorization checks

An authentication-method exception does not implicitly grant extra data permissions. Applications must still check subject, resource, and action against applicable rules. Exception conditions must translate into enforceable configurations or controls rather than sitting only in comments.

For workloads, scope must bind to the exact service identity and needed resources. Do not copy secrets or use a shared admin account simply because migration is incomplete.

## 9. Re-evaluation, renewal, and revocation

### 9.1. Time-based and event-driven reviews

Review milestones depend on risk level and duration. Beyond schedules, re-evaluate upon changes such as beneficiary role transfer, contract termination, application owner change, incident detection, or compensating control failure.

Questions to answer: does the need persist, did scope expand, did risk change, is there evidence controls are working, and is the exit plan progressing?

If monitoring data cannot be read, do not assume no anomalies occurred. Log the observation gap and act per approved conditions; for certain exceptions, losing a mandatory control may require suspension or revocation.

### 9.2. Renewal is a new decision

Renewals must rely on current state, usage history, control effectiveness, and remediation progress. State why completion was delayed, the new plan, and who approved the next period. Never extend expiration dates automatically just because no one responded.

If the planned exit becomes unfeasible, escalate before expiration for an authorized decision. While waiting, do not treat an expired exception as still valid. Temporary continuation requires a new valid basis and clear deadline.

Repeated renewals signal a need to revisit investment, architecture, or policy. They do not automatically mean the exception must be denied, yet they must be surfaced and explained rather than becoming repetitive administrative paperwork.

### 9.3. Closure requires actual evidence

Exit plans must specify actions, executors, timing, and verification methods. Depending on the case, this may require removing exclusion group members, revoking roles, disabling credentials, closing legacy access paths, or confirming standard controls are active.

An expired exception does not always require deleting an account. If the account holds other valid roles, terminate only the policy deviation or exception-linked relationship per the approved plan. Conversely, if full access termination is required, address relevant permission sources, sessions, and credentials per system capability.

If revocation fails, the record must display the remaining backlog, risk, and assignee. Never mark closed complete merely because commands were sent or the end date passed.

## 10. Emergency accounts and cases beyond short-term exceptions

**Break-glass** is a pre-staged emergency access mechanism for situations where normal administrative paths are unavailable. Emergency accounts may exist long-term by design, while each usage still requires control and review.

Therefore, do not mechanically apply short expiration dates to delete all emergency accounts while ignoring access recovery goals. Where differing from standard policy, document scope, design rationale, owner, protection methods, monitoring, and re-testing schedule.

Microsoft Entra provides dedicated guidance for emergency access accounts, covering protecting authentication methods, avoiding dependencies that could block access during incidents, and monitoring usage. This exemplifies specialized design; it should not be stretched into allowing every privileged account to exempt itself from policy. [Microsoft Entra emergency access account guidance](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

For other long-term operational exceptions, explicitly decide whether a case is a managed architectural pattern or an unfinished transition gap. Even without short-term expirations, they still require current approval basis and re-evaluation; a "permanent" label does not replace risk governance.

## 11. Governance evidence and metrics

A useful exception register must show which exceptions are active, where, who is accountable, and which residual risks are accepted. Information should link to decisions, configurations, and verification results rather than just a list of closed tickets.

Trackable metrics include:

- Active exceptions by policy type, system, and risk level.
- Exceptions overdue or administratively expired yet technically unclosed.
- Exceptions lacking owners, control evidence, or past review checkpoints.
- Exception age, renewal counts, and remediation milestone progress.
- Actual excluded identities and resources compared against approved scope.
- Latency from revocation decision to verified completion at the target.

Metrics require context. Reducing exception counts by deleting records while leaving exclusion configs intact reflects no improvement. Conversely, rising counts may occur because the organization newly discovered and recorded previously unmanaged cases.

Protect records appropriately because they can reveal weaknesses, privileged accounts, and special access paths. Store only necessary data; omit passwords or tokens from exception forms. Record, decision, and configuration changes require history for investigation and auditing.

## 12. Self-check scenarios

**Is a ticket saying "risk accepted" enough to add an entire department to an exclusion group?**

Not yet. Verify the acceptor holds authority, the decision remains valid, the identity group is within scope, and activation prerequisites are met. Configuration must not exceed approved contents.

**The compensating control is log monitoring, but the log feed disconnected. Does the exception continue unchanged?**

Assess immediately per accepted conditions and response workflows. No logs does not prove no issues. If monitoring was a mandatory condition, losing it may require suspension, revocation, or a new authorized decision.

**An exception expired, yet stopping access could disrupt work. Can it be auto-renewed?**

Do not auto-renew out of silence or fear of disruption. Exit plans must be prepared upfront, and any continuation need must be re-evaluated and approved under proper authority. If termination is failing, record remaining risk and escalate rather than reporting completion.

**Removed the user from one exclusion group. Is it certain all of that user's exceptions have ended?**

Not yet. Verify configurations and access paths within scope, including other groups, direct grants, or relevant target accounts. Closure evidence must reflect what was actually checked.

**What should be done when an exception has been renewed repeatedly?**

Evaluate why remediation stalled, current risk, control quality, and plan feasibility. Decisions on investment, architecture changes, or policy review via separate workflows may be needed. Do not just bump the expiration date while keeping all old assumptions.

Exception management is effective when an organization can explain what deviates from policy, why it was permitted, who is accountable, what conditions keep the decision valid, and what evidence confirms the exception has ended.
