# Exceptions with Owner, Expiration, and Evidence

In practice, an endpoint or system sometimes cannot immediately satisfy a mandated input/output control. For example, a legacy integration may not yet support a new schema, a file upload pipeline may not yet be moved to isolated storage, or a key client may need extra time to stop sending a disallowed request field. If the organization permits continued operation during remediation, that decision must be governed as an **exception** with an explicit scope, accountable person, expiration date, and verifiable evidence.

An exception is a bounded approval to temporarily deviate from a defined control requirement. It does not turn a weak configuration into a secure one, does not automatically waive legal or contractual obligations, and does not replace fixing the root cause. The purpose of the workflow is to make residual risk visible, ensure it is accepted by an authorized party for a fixed period, enforce compensating controls, and establish an exit plan.

An exception without an owner leaves nobody accountable for bringing the system back into compliance. Without an expiration date, temporary deviations easily become permanent. Without evidence, approvers and auditors cannot verify that the scope, compensating controls, and remediation match commitments. Therefore, the three pillars—**owner, expiration, and evidence**—are foundational requirements of any exception record.

## 1. When Should an Exception Be Created?

Create an exception when an approved control requirement cannot be met within the expected scope or timeline, and the organization needs to make a deliberate decision regarding residual risk. Examples in input/output security:

- A legacy endpoint still binds a client-sent `role` field while mass-assignment removal awaits a scheduled release.
- A consumer cannot yet reject an older schema version because a partner producer needs time to upgrade.
- An integration must temporarily accept a legacy content type while clients migrate to the standard format.
- A file upload pipeline has not yet completed synchronous malware scanning integration; during transition, files remain quarantined and are never served to users.
- A legacy system cannot yet replace command concatenation with a separated-argument API, requiring process isolation and privilege restrictions during remediation.
- A logging stream temporarily needs to retain an approved sensitive field for a specific investigation, with strict retention and access controls.

Do not create exceptions for every implementation bug or invalid request. If an invalid request is properly rejected per policy, that is normal operation. If an unassessed bug exists or a control was disabled outside established processes, handle it first as an incident or process violation; never use retroactive exceptions to rubber-stamp unapproved actions.

An exception is appropriate only when backed by a concrete business or technical justification, bounded scope, and mitigations sufficient for authorized evaluation. If the risk is unacceptable or cannot be reduced to an allowable level, halt the flow, reject the integration, or choose an alternative design. A project deadline alone never proves a risk is acceptable.

## 2. Required Fields in an Exception Record

Each exception should have a unique ID and capture at minimum the following information:

| Field | Required content |
|---|---|
| ID and status | Exception ID; Draft, Pending Approval, Approved, Rejected, Expired, Closed, or Revoked |
| Control requirement | Policy/control ID, version, and specific clause being deviated from |
| Scope | Affected modules, endpoints, environments, tenants, data types, producers/consumers, and versions |
| Deviation description | Expected control, actual behavior, target behavior, and specific gap |
| Justification | Technical/business cause, external dependencies, and why immediate remediation is not possible |
| Owner | A specific individual accountable for tracking, deploying mitigations, and closing the exception |
| Requester and approver | Proposer, approving role, and approval record |
| Risk assessment | Assets, threat scenarios, likelihood, impact, and residual risk |
| Compensating controls | Temporary safeguards, implementation owner, completion date, and verification method |
| Validity window | Start date, expiration date, review milestones, and early termination triggers |
| Remediation plan | Tasks, assignees, milestones, dependencies, and target completion date |
| Evidence | Verifiable documentation, tickets, test results, configurations, logs/audits, or approvals |
| History | Scope edits, extensions, reviews, approvals, revocations, and closure records |

The record must contain enough detail that someone outside the original discussion understands exactly what the exception permits, in which environments, until when, and who is accountable. Avoid vague explanations like "awaiting upgrade" without naming dependent components, milestones, and delay impacts.

## 3. What Is the Owner Accountable For?

The owner must be a clearly named individual with sufficient authority to coordinate work and either understand the system or mobilize the right engineering teams. Teams, managers, and backup contacts may be listed alongside, but a team name cannot substitute for a primary accountable individual. The owner should not be the approver; separating these roles prevents requesters from self-approving their own risk.

The owner is responsible for:

1. Confirming the exact scope of the deviation and all affected endpoints, data, tenants, and environments.
2. Maintaining the risk assessment and notifying stakeholders if changes increase impact or exploitability.
3. Implementing compensating controls on time and retaining evidence proving they operate effectively.
4. Tracking the remediation plan, updating progress, and resolving dependencies.
5. Requesting a review/extension prior to expiration if genuinely necessary, backed by new rationale and evidence.
6. Closing the exception once standard controls are deployed and verified, or triggering a halt/revocation if it becomes unacceptable.

If the owner leaves the organization or changes roles, assign a new owner and document the handoff. Never leave an exception in `Approved` status without active ownership. If no replacement owner exists, escalate the exception and potentially suspend the associated operation.

## 4. Risk Assessment and Compensating Controls

Risk assessments must describe concrete threat scenarios rather than simply applying labels like "High" or "Medium". For an endpoint that still accepts a permission field from clients, specify which accounts an attacker can use, which fields bind, which resources or tenants could be impacted, and what side effects might occur. For an unbounded parser, describe CPU/memory exhaustion potential, service blast radius, and queue blockage risks.

Assessments should consider:

- **Assets and data:** personal data, secrets, financial records, accounts, files, logs, tenant resources, or downstream systems.
- **Attack path:** public vs. internal endpoint, authentication level, producer origin, network reachability, and exploitation prerequisites.
- **Likelihood:** ease of exploitation, endpoint prevalence, caller count, and automation potential.
- **Impact:** unauthorized read/write, privilege escalation, injection, XSS, data leaks, denial of service, command execution, or compliance breaches.
- **Blast radius:** environments, tenants, users, integrated systems, and propagation via events/APIs.
- **Residual risk:** risk remaining after compensating controls are applied, along with assumptions and limits of those controls.

Compensating controls must directly mitigate the identified threat scenario. Examples:

| Deviation | Potential compensating controls |
|---|---|
| Legacy endpoint has not removed a sensitive field | Block the field at the gateway or binder, allowlist fields per route, enforce authorization in the service, monitor anomalous requests |
| Cannot yet reject legacy schema versions | Permit only specific versions, set strict time limits, validate against controlled legacy schemas, isolate producers, monitor legacy message ratios |
| Complete file scanning not yet ready | Store in quarantine, block public access, cap types/sizes, scan manually or via an alternate service before release |
| Cannot yet replace legacy shell invocation | Run under a least-privileged account, remove intermediate shell if possible, allowlist executables/arguments, isolate filesystem and network, audit invocations |
| Cannot yet strip a sensitive field from logs | Mask/encrypt the field, restrict log readers, shorten retention, disable external exports, monitor log access |

Not every control is sufficient. For example, log monitoring alone does not prevent mass assignment; rate limiting alone does not fix XSS; caller authentication does not make an unbounded parser safe against oversized payloads. If compensating controls do not meaningfully reduce risk, the exception must not be approved.

## 5. Approvals Must Be Independent and Authorized

The approver must hold authority to accept the relevant risk category and blast radius. The owner or requester supplies facts and plans; the approver decides whether to accept the residual risk. For exceptions affecting sensitive data, administrative privileges, production environments, or contractual obligations, involve appropriate security, privacy, compliance, legal, or business risk roles per organizational policy.

The approval process should explicitly confirm:

- The deviation and scope are accurately understood.
- The risk assessment is well-founded, covering impact and residual risk.
- Compensating controls have assigned implementers, deadlines, and verification methods.
- An owner and remediation plan are designated.
- Expiration dates and halt conditions are defined.
- No mandatory legal, contractual, or policy obligations are waived without proper authority.

Never rely on a generic "agreed" checkbox lacking identity, timestamp, and approved content. Maintain traceable approval records capturing the approver, role, timestamp, record version, and approved scope. If scope or risk changes significantly, require re-approval; prior approval does not automatically extend to new endpoints, tenants, or data types.

## 6. Expiration, Reviews, and Extensions

Every exception must have an explicit start date and expiration date. The validity period should reflect the time actually needed for remediation, not the maximum period a team might procrastinate. Select the shortest practical duration based on risk level and dependencies; higher-risk exceptions or those with weaker compensating controls require more frequent reviews.

Configure reminders prior to expiration, such as 30 days and 7 days out depending on change cycles. The owner must present remediation progress, evidence that compensating controls remain active, and justification if closure is delayed. An extension is a fresh decision, never an automatic action. Each extension requires:

- Explaining why work remains unfinished and what caused slippage from the prior plan.
- Updating the risk assessment, scope, dependencies, and compensating controls.
- Attaching fresh evidence proving mitigations continue to work.
- Establishing a new expiration date, concrete milestones, and authorized re-approval.
- Incrementing an extension counter to flag chronically prolonged exceptions.

Never renew exceptions indefinitely on a recurring loop without higher-level sign-off. If an exception expires without standard controls restored, it must transition to overdue/expired status and trigger escalation or predefined halt actions. Never silently continue operating as if approval remains valid.

Trigger early off-cycle reviews when risk-altering events occur: newly discovered exploitable vulnerabilities, endpoint/schema changes, added producers, expanded tenants, changes in processed data, environment promotions, legal/contractual shifts, security incidents, or compensating control failures.

## 7. Evidence Must Be Verifiable

Evidence consists of artifacts or data sufficient for reviewers to confirm the exception stays within scope, compensating controls operate, and remediation progresses. Each piece of evidence must include its source, timestamp, author or generating system, relevant version, and link to the exception. Never write simply "checked" or "configured" without verifiable artifacts or results.

Examples of suitable evidence:

- Pull requests, tickets, and commits demonstrating progress toward removing disallowed request fields.
- Approved OpenAPI/JSON Schemas, validator versions, and contract test results.
- Deployed gateway/middleware configurations showing environment, timestamp, and active routes.
- Test results proving sensitive fields are rejected or files stay quarantined.
- Dashboards/alerts or redacted log queries proving active monitoring throughout the exception window.
- Risk review minutes, approval records, control owner confirmations, and extension logs.
- Final standard implementation deployments, regression tests, and confirmation that temporary compensating controls were retired upon closure.

Standalone screenshots can be helpful but are rarely sufficient without context, timestamps, and sources. Prefer traceable artifacts such as commits, pipeline runs, policy versions, test reports, or audit events. Store evidence with proper access controls, integrity protections, and retention policies. Never attach raw requests, tokens, passwords, sensitive files, or unnecessary personal data to exception records.

## 8. Exception Lifecycle and States

A straightforward workflow can use the following states:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingApproval
    PendingApproval --> Approved
    PendingApproval --> Rejected
    Approved --> UnderReview
    UnderReview --> Approved: continue within validity
    UnderReview --> Closed: standard control verified
    Approved --> Expired: expired
    Approved --> Revoked: risk increased or compensating control failed
    Expired --> PendingApproval: request approved extension
    Expired --> Revoked: cannot continue
    Rejected --> [*]
    Closed --> [*]
    Revoked --> [*]
```

Each state must carry operational meaning:

- **Draft:** gathering information; deviation deployment is not yet authorized.
- **Pending Approval:** owner, scope, assessment, and initial evidence are complete; awaiting authorized decision.
- **Approved:** permitted to operate strictly within documented scope and validity window, subject to compensating controls.
- **Under Review:** undergoing periodic review or evaluating new events; may remain active during review if unexpired and no halt trigger fires.
- **Rejected:** denied; must remediate or halt the affected flow.
- **Expired:** past expiration date; no longer authorized to operate under prior approval.
- **Revoked:** terminated early because risk, scope, or compensating controls changed.
- **Closed:** standard control has been deployed and verified, rendering the exception unnecessary.

Manage states in a searchable, reportable register. Never delete closed records; retain history for auditing, trend analysis, and preventing recurring deviations. Record closure dates, verifiers, final evidence, and links to the remediating changes.

## 9. Example Exception Record for a Legacy Endpoint

Suppose a legacy service's `PATCH /accounts/{id}` endpoint still binds a `role` field from requests. The team has identified this as a mass assignment risk but needs a transition window to upgrade clients and ship a new DTO. The record may look like this:

```yaml
exceptionId: EXC-IO-2026-014
control: API-INPUT-ALLOWLIST-01
title: Temporarily maintain legacy account update endpoint
status: PendingApproval
scope:
  service: account-api
  endpoint: PATCH /accounts/{id}
  environment: production
  tenants: [tenant-group-a]
  fields: [role]
deviation:
  expected: Clients only update displayName and email via the profile endpoint.
  actual: Legacy binder still accepts role; service needs transitional controls.
risk:
  scenario: Caller authorized to update profile attempts to alter role via request.
  impact: Account privilege escalation if service checks fail to block it.
  residual: Reduced by gateway deny rule and service-level role checks.
owner:
  name: Nguyen Example
  team: Account Platform
  remediationTicket: SEC-4821
validity:
  start: 2026-12-15
  expires: 2027-01-31
  reviewOn: 2027-01-07
compensatingControls:
  - deny role field at gateway
  - enforce role immutability in profile service
  - alert on rejected role update attempts
evidence:
  - gateway-policy-version: account-api-policy-18
  - test-report: SEC-4821-contract-test-42
  - approval-record: pending
```

This is a structural example, not an approved record. Before transitioning to `Approved`, the team must attach compensating control deployment outputs, a full risk assessment, authorized approvals, and confirmed expiration dates. If the gateway deny rule does not cover every ingress path or the service exposes another write path for `role`, residual risk must be re-evaluated.

Once the new DTO ships, tests prove `role` cannot be updated through the profile endpoint, and telemetry confirms legacy clients have migrated, the owner may request closure. The verifier inspects the final evidence, confirms legacy paths are removed or locked down, and transitions the status to `Closed`.

## 10. Tracking the Register and Governance Metrics

The exception register should support filtering by owner, control, system, risk tier, status, and expiration date. Governance teams can monitor:

- Counts of Approved, Pending Approval, Expired, and Revoked exceptions.
- Counts of overdue exceptions or exceptions lacking valid owners.
- Average extension counts and repeatedly extended exceptions.
- Exception age, time from creation to closure, and on-time closure rate.
- Exceptions grouped by control family, endpoint, data classification, and environment.
- Percentage of compensating controls with up-to-date evidence and milestone completion rates.

Metrics must never become targets that incentivize closing records on paper. For instance, lowering exception counts by flipping statuses to `Closed` without verifying standard controls destroys governance credibility. Audit sample records, evidence, and live endpoint state to ensure the register reflects reality.

Automation can send pre-expiration reminders, escalate overdue records, block pipelines or deployments when required exceptions expire, and generate periodic reports. Automation is effective only when owner, validity, status, and scope data remain accurate. Never allow pipelines to auto-extend or auto-approve exceptions merely because remediation tickets remain open.

## 11. When Must an Exception Be Revoked or Halted Immediately?

Exceptions must be evaluated for early revocation if initial assumptions break down or compensating controls fail. Examples: a vulnerability proves more broadly exploitable than expected, an endpoint becomes Internet-exposed, new sensitive data enters the flow, a new tenant is onboarded, a gateway policy is removed, alerts stop firing, or the owner can no longer fulfill commitments.

Procedures must predefine actions upon expiration or revocation: blocking endpoints, disabling features, quarantining files, rejecting legacy schemas, restricting tenants, rolling back to safe versions, or obtaining emergency incident approvals. Never leave operators to decide unilaterally to run indefinitely out of fear of service disruption. If an immediate halt causes major impact, escalate through predefined emergency mechanisms, recording the decision-maker and timestamp.

Exceptions are not incident handling mechanisms. If unauthorized access, data leakage, injection, or command execution has already occurred, trigger incident response and preserve evidence. Exception records can provide context for investigations but do not substitute for incident reporting and response workflows.

## Checklist Before Approving and Closing an Exception

- [ ] Unique ID, deviated control, and concrete description of actual vs. required behavior.
- [ ] Endpoint, environment, tenant, data, and caller scope are tightly bounded.
- [ ] Named individual owner, supporting team, and authorized approver are designated.
- [ ] Threat scenarios, impacts, and residual risks are evaluated with evidence.
- [ ] Compensating controls directly mitigate the risk, have owners, and are verifiable.
- [ ] Start date, expiration date, review schedule, and revocation triggers are defined.
- [ ] Remediation ticket/milestones exist with an owner and target completion date.
- [ ] Evidence specifies sources, timestamps, versions, and traceable links.
- [ ] Extensions undergo fresh assessment and re-approval; never auto-renewed.
- [ ] Upon closure, standard controls are deployed and verified via tests/evidence.
- [ ] Upon expiration, overdue status, or compensating control failure, escalation/halt actions are clear.
- [ ] Records, approval history, and evidence are retained per audit and retention policies.

Exceptions with an owner, expiration, and evidence transform temporary deviations into controlled risk decisions. Ownership maintains accountability for remediation and closure; expiration prevents indefinite sprawl; evidence verifies compensating controls, approval decisions, and fixes. When any of these three elements is missing, the organization cannot prove the exception is properly governed.
