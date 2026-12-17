# Responding When Audits Find Gaps

## Introduction: An Audit Finding Is the Starting Point for Governance Action

An internal audit of access management discovers that a vendor support account still holds administrative privileges on a customer platform after a maintenance window ended. Logs show the account signed in multiple times, yet some administrative actions were not fully forwarded to the centralized monitoring system. Operations explains that access was granted for an earlier incident and expected to be revoked afterward. However, the support ticket was closed without a revocation verification step. The audit report records a gap in privileged access management and vendor activity traceability.

This finding is not merely an item to answer in an audit report. It raises governance questions: is the access still used, what data might be affected, can the organization determine what actions occurred, who is accountable, is notification or further investigation needed, and how can sustainable resolution be proven?

**Responding when audits find gaps** is the process of intaking, assessing, containing, investigating, remediating, and verifying a gap identified by audit. The objective is reducing risk, fixing root causes, satisfying audit criteria, and preventing recurrence. A gap may involve control design, control execution, insufficient evidence, unclear accountability, or environmental changes rendering a control inadequate.

Within the **SECURITY_GOVERNANCE_RISK** module, responses must link findings to the risk register, control register, risk owners, control owners, action plans, risk acceptance decisions, and audit evidence. Audit responses must be candid, evidence-based, and tracked until remediation effectiveness is verified. Closing a ticket or sending an explanation does not automatically mean risk has been reduced.

The case study below simulates a digital services enterprise handling an audit finding on vendor access rights. Names, timelines, and figures are hypothetical for educational purposes. In practice, organizations must adapt to their audit criteria, policies, contracts, and legal obligations.

## 1. Organizational Context and Audit Scope

An Phuc Company operates an online customer service platform. The platform stores contact details, support ticket histories, and some transaction data. Infrastructure is operated by an internal IT team; an external vendor provides system maintenance and after-hours incident support.

The vendor is granted remote access accounts with system-scoped administrative privileges. Per procedure, each support engagement requires a ticket, internal approval, an access expiration time, and revocation confirmation upon completion. Administrative activity must be logged and forwarded to centralized monitoring.

Internal audit conducts an audit of privileged access management and vendor oversight. Scope covers:
- Privileged access request, approval, and provisioning procedures.
- Employee accounts and vendor accounts.
- Remote access privileges and authentication mechanisms.
- Administrative activity logs.
- Post-support access revocation procedures.
- Monitoring records and periodic access reviews.
- Responsibilities among system owners, IT, security, and vendor management.

Audit criteria derive from internal access control policies, privileged account standards, remote support procedures, and security clauses in vendor contracts. The audit does not assess compliance with a specific external standard; the focus is determining whether controls are designed and operating per approved internal requirements.

### 1.1. Audit Evidence Collected

Auditors examine:
- Privileged account inventory and owners.
- Support tickets sampled during the period.
- Provisioning approvals and expiration durations.
- Sign-in logs from the remote access gateway.
- Platform administrative logs.
- SIEM log forwarding configurations.
- Periodic access review minutes.
- Vendor assessment records and contract clauses.
- Interviews with operations staff and system managers.

The test sample comprises 25 support tickets using privileged access over three months. The audit finds 4 tickets lack revocation confirmation evidence after completion. Among them, one vendor account remains active at audit time. Additionally, logs from one administrative component were not fully forwarded to the SIEM during a certain period.

### 1.2. Recorded Finding

Audit issues a High-severity finding per the hypothetical internal rating scale:

**Title:** Vendor privileged access controls and logging are incompletely executed.

**Criteria:** Procedures require all vendor privileged access to be approved, time-bound, tied to a ticket, and revoked upon task completion. Administrative actions must be logged and forwarded to monitoring systems as required.

**Condition:** 4/25 tickets lack access revocation evidence; one account remained active after ticket closure. Certain administrative logs were not fully forwarded to the SIEM.

**Preliminary Cause:** Process relies on manual steps; closing tickets does not automatically trigger revocation; confirmation duties among service owner, IT, and vendor manager are unclear. Log configuration lacked monitoring alerts for source loss.

**Effect/Risk:** Access lingering beyond need creates opportunities for unauthorized or out-of-scope access. Missing logs impair detection, investigation, and proof of administrative actions. Customer data and system integrity could be affected.

**Recommendation:** Standardize ticket-based provisioning and revocation, enforce automatic expiration, assign owners, monitor log forwarding, and periodically review vendor accounts.

The finding rests on defined evidence and criteria. It represents a control gap; it does not by itself prove the vendor accessed data unlawfully or that a data breach occurred. The organization must investigate likelihood and scope of impact before concluding on the event.

## 2. Finding Intake and Fact Confirmation

Upon receiving an audit report, the audited unit must acknowledge receipt, assign a focal point, and verify content accuracy. The goal is initiating controlled handling rather than arguing emotionally or rushing into unfeasible deadlines.

### 2.1. Intake Steps

1. Log finding ID, issue date, severity, and accountable lead.
2. Identify involved business units, systems, processes, and vendors.
3. Confirm audit criteria and sample scope.
4. Inspect cited evidence.
5. Separate verified facts from items needing further investigation.
6. Assign Finding Owner and Action Owner.
7. Assess initial response requirements and plan submission deadlines.

### 2.2. Distinguishing Factual Disagreements from Severity Disagreements

The unit may spot an inaccurate fact—for example, an account disabled prior to the audit date while the report used an older snapshot. In such cases, provide timestamped, sourced evidence for auditor review.

The unit may also agree with the condition yet believe the severity rating needs adjustment. This is a risk classification matter; apply agreed criteria, evaluate impact and likelihood, and document differing views if consensus is not reached.

Never ask auditors to alter findings simply because the content looks unfavorable. Responses must rely on facts, criteria, and evidence.

### 2.3. Confirming Scope

In this case, the response team confirms:
- The vendor account cited in the finding remains active.
- The support ticket closed prior to the audit date.
- Access was granted for maintenance, yet no revocation proof exists.
- One log source failed to forward completely to the SIEM.
- No evidence shows customer data was accessed out of scope; further checks are required.

The team does not conclude "no incident occurred" merely because current logs show no anomalies. The logging gap itself limits verification capability.

## 3. Assessing Immediate Severity and Risk

Audit findings must become actionable risk assessments. Audit-assigned severity is a key input, yet the risk owner must evaluate actual impact within the system and operational context.

### 3.1. Immediate Assessment Questions

- Which privileges currently exist and remain active?
- Is the account individual or shared?
- Are MFA and remote access controls enabled?
- Which systems or data can the account access?
- Are any sign-in sessions currently active?
- Are there recent administrative actions needing verification?
- Which logs are available and which are missing?
- Is personal or sensitive data in scope?
- Do contractual or legal notification obligations apply if breach indicators emerge?
- Does immediate revocation risk disrupting services?

### 3.2. Impact Assessment

The team examines three dimensions:
- **Security impact:** likelihood of unauthorized access, modification, or disclosure.
- **Operational impact:** risk that the vendor cannot support urgent needs if access is revoked without a fallback process.
- **Accountability impact:** missing logs reduce ability to determine who acted and what actions occurred.

Risk lies not only in the lingering account but also in detection capability. Broad access paired with incomplete logs heightens investigative uncertainty.

### 3.3. Internal Severity Classification

The hypothetical organization uses four levels:
- **Critical:** immediate risk of severe consequences or indicators of major compromise.
- **High:** critical control non-functional, significant exposure, or potential impact on vital data/services.
- **Medium:** limited-scope weakness with reliable compensating controls.
- **Low:** minor deviation, limited impact, easy to fix.

The finding currently rates High due to post-need active access, administrative privilege scope, and missing logs. If investigation uncovers anomalous actions, unauthorized data access, or intrusion indicators, the event must transition to the appropriate incident response workflow. Audit findings and security incidents may intersect, yet remain distinct management streams.

## 4. Immediate Containment Actions

While investigating root causes, the organization must reduce exposure. Immediate actions aim to bound risk and protect evidence; they do not replace root cause remediation.

### 4.1. Containment in the Case Study

The team executes:
1. Confirm the account remains active and identify its owning person/unit.
2. Check for open access sessions.
3. Revoke privileges for unneeded accounts; if emergency support must remain, issue time-bound, least-privilege access under fresh approval.
4. Revoke or rotate credentials suspected of exposure.
5. Inspect and preserve existing logs prior to altering configurations.
6. Enable heightened monitoring on administrative activities.
7. Restrict remote access by source, time window, and ticket.
8. Notify the vendor of changes and demand confirmation of authorized personnel.

### 4.2. Evidence Preservation

Before disabling or modifying the account, the team records:
- Account status and permission groups.
- Approver and related tickets.
- Provisioning timestamp, last sign-in, and access source.
- System, gateway, and platform logs.
- Log forwarding configuration and gap periods.
- Changes made during containment.

Evidence is stored in an access-controlled repository recording source, collection timestamp, and custodian. If security investigation indicators exist, preservation coordinates with incident response and authorized functions.

### 4.3. Avoiding Disruption to Critical Support

If the vendor supports vital systems, revoking all access indiscriminately can create operational risk. The organization must:
- Identify services dependent on support access.
- Retain only necessary privileges for short durations.
- Use individual accounts, never shared accounts.
- Enforce MFA and per-session approvals where supported.
- Monitor sessions and log actions.
- Assign an internal supervisor and expiration time.
- Prepare alternative support arrangements.

Temporary access must carry an expiration date and owner. Never let an emergency measure become a permanent configuration.

## 5. Root Cause Analysis

After reducing exposure, the team investigates why controls failed. Deleting the current account without fixing the process leaves other accounts prone to lingering after ticket closure.

### 5.1. 5 Whys Analysis

**Problem:** Vendor account retained privileged access after support work finished.

1. Why was access not revoked? Because ticket closure did not trigger revocation.
2. Why did ticket closure not trigger revocation? Because ticketing and IAM systems lack revocation integration.
3. Why does the process still rely on manual steps? Because provisioning owners and completion verifiers were not clearly assigned.
4. Why were responsibilities unclear? Because vendor management focused on access approval, neglecting revocation and verification duties.
5. Why did the process omit the full access lifecycle? Because initial control design was never revisited as remote support and vendor volume grew.

Preliminary conclusion: the cause is not merely staff forgetting to revoke. Processes, system integration, accountability, and monitoring failed to ensure execution and verification of revocation.

### 5.2. Root Cause of Incomplete Logging

- An administrative component was configured for manual log forwarding.
- No alert existed when a log source stopped sending.
- Periodic checks verified the SIEM ran, without verifying completeness per source.
- Technical owners for log sources were absent from inventories.
- Log integration acceptance criteria lacked continuous checks.

The systemic cause is missing controls for log source completeness and health, not an isolated overlooked setting.

### 5.3. Contributing Factors

The team notes:
- Tickets included an "end date" field without a revocation confirmation status.
- The vendor rotated multiple staff members.
- Permissions were granted by group rather than individually in some cases.
- Access review reports excluded remote access accounts.
- No metric tracked time from ticket closure to access revocation.
- Contracts contained generic security clauses without sufficient detail on staff change notice and access revocation.

These factors broaden remediation scope beyond one specific account.

### 5.4. Validating Hypotheses

Each cause requires evidence verification:
- Ticket workflow configuration.
- IAM and gateway logs.
- Approved procedures.
- Responsibility assignment records.
- Sample tickets and access review results.
- Contracts and vendor personnel rosters.
- Log pipeline and alert configurations.

Where evidence is insufficient, record the cause as a hypothesis and assign an investigative action. Never present hypotheses as verified conclusions.

## 6. Building a Corrective Action Plan

A Corrective Action Plan (CAP) turns findings into actions with owners, deadlines, and completion criteria. The plan must address the current condition, root causes, and similar scope.

### 6.1. Three Action Layers

**Immediate correction/containment:**
- Revoke unneeded lingering accounts.
- Review all vendor accounts holding privileged access.
- Add interim monitoring for incomplete log sources.

**Root-cause corrective actions:**
- Integrate ticketing with IAM to generate revocation requests.
- Configure automatic expiration for support privileges.
- Assign owners to approve and verify revocation.
- Create alerts when log sources stop sending or lose data.

**Preventive/systemic improvements:**
- Standardize vendor access lifecycle procedures.
- Update contracts and onboarding/offboarding processes.
- Periodically review privileged accounts.
- Extend controls to other systems with similar support models.
- Train IT, service owners, and vendor managers.
- Add a dashboard metric for access persisting post-ticket closure.

### 6.2. Illustrative Action Plan

| ID | Action | Owner | Hypothetical Due Date | Completion Evidence | Priority |
| --- | --- | --- | --- | --- | --- |
| CAP-01 | Revoke unneeded accounts and verify active sessions | IAM Owner | 1 day | IAM logs, status screenshots, ticket | Urgent |
| CAP-02 | Review 100% of vendor privileged accounts | IT Operations Manager | 5 days | Account list, owners, permissions, and disposition results | High |
| CAP-03 | Add auto-expiration and revocation workflow | IAM Product Owner | 30 days | Configuration, test cases, and test logs | High |
| CAP-04 | Assign owners to all log sources and lost-source alerts | SIEM Owner | 20 days | Source inventory, alert rules, and test results | High |
| CAP-05 | Update remote support process and assign RACI | Vendor Manager | 25 days | Approved procedure, RACI | High |
| CAP-06 | Review vendor clauses and personnel rosters | Procurement/Legal | 30 days | Contract addendum or confirmation, approved roster | Medium |
| CAP-07 | Train operations teams and service owners | IT Manager | 40 days | Materials, attendance, and assessment results | Medium |
| CAP-08 | Test effectiveness after two support cycles | Internal Control Owner | 60 days | Independent sampling results and report | High |

Deadlines in the table are illustrative only. Organizations must set deadlines based on risk severity, resources, and actual obligations.

### 6.3. Criteria for Good Actions

Each action needs:
- Clear description of the issue and expected outcome.
- One ultimately accountable owner.
- Appropriate resources and authority.
- Due date and intermediate milestones.
- Required evidence to produce.
- Independent or appropriately authorized verifier.
- Effectiveness criteria, not merely completion criteria.
- Handling rules if overdue or failing.

### 6.4. Avoiding Token Actions

Actions like "remind staff," "increase vigilance," or "review procedure" are usually insufficient without specifying concrete changes. Training may be needed, yet cannot replace automated technical controls when the cause is manual-step dependency.

## 7. Residual Risk Assessment and Management Decisions

While actions remain incomplete, the organization must understand residual risk and decide how to manage it. Recording an audit finding is not proof that risk is controlled.

### 7.1. Linking Findings to the Risk Register

A finding can link to one or more risk scenarios:
- Third-party accounts retaining access post-need lead to unauthorized access.
- Missing logs delay detection and impair investigation.
- Vendor management processes inadequately control the access lifecycle.
- Manual-step dependency makes controls prone to failure.

The Risk Owner must assess likelihood, impact, existing controls, and residual risk. Finding IDs and Risk IDs should link to avoid disconnected tracking systems.

### 7.2. Treatment Options

The organization can:
- **Avoid:** halt or alter the remote support model if it cannot be adequately controlled.
- **Mitigate:** automate provisioning/revocation, restrict privileges, and enhance monitoring.
- **Transfer/share:** allocate duties and liabilities with the vendor via contracts, insurance, or service mechanisms; organizational governance accountability must still be weighed.
- **Accept:** accept remaining risk within authority, with rationale, duration, and conditions.

In this case, the primary option is mitigate. If support access must persist during transition, access must be least-privilege, short-lived, MFA-protected, session-approved, and heavily monitored.

### 7.3. When Is Risk Acceptance Warranted?

Consider acceptance only when:
- Risk is described and assessed.
- Supplemental measures have been evaluated.
- No mandatory obligation is violated.
- Approver holds authority.
- Owner, expiration, and re-evaluation triggers exist.
- Compensating measures operate during acceptance.

Never use "a remediation plan exists" to implicitly accept risk. Plans and acceptance decisions are distinct artifacts.

### 7.4. Escalation

Escalate when:
- Risk exceeds entity appetite or authority.
- Indicators of unauthorized access or data impact appear.
- Critical actions cannot finish on time.
- Vendor fails to cooperate or provide evidence.
- Notification, investigation, or data preservation obligations arise.
- Units disagree on risk severity or treatment options.

## 8. Cross-Stakeholder Coordination

Finding response requires coordination among audited units, risk owners, control owners, audit, security, legal/privacy, and vendors. Each plays a distinct role.

### 8.1. Key Roles

| Role | Responsibility in Case |
| --- | --- |
| Business/System Owner | Accountable for system and in-scope business decisions |
| Finding Owner | Coordinates finding response and treatment plan |
| Risk Owner | Evaluates risks, treatment options, and residual risk |
| Control Owner | Designs/operates access and logging controls |
| IAM/IT Operations | Revokes privileges, configures IAM, and operates systems |
| Security/SOC | Evaluates anomalies, logs, and incident potential |
| Vendor Manager | Manages vendor staff, access, and obligations |
| Legal/Privacy | Evaluates contractual, data, and notification obligations |
| GRC | Links findings, risk register, action tracking, and reporting |
| Internal Audit | Clarifies criteria, reviews responses, and verifies closure independently |
| Executive Sponsor | Removes blockers and decides matters exceeding authority |

### 8.2. Illustrative RACI

| Activity | System Owner | IAM/IT | Security | Vendor Manager | GRC | Internal Audit |
| --- | --- | --- | --- | --- | --- | --- |
| Finding intake | A | I | I | I | R | C |
| Immediate risk assessment | A | R | R | C | C | I |
| Account containment | A | R | C | C | I | I |
| Log investigation | C | R | A/R | C | I | I |
| Root cause analysis | A | R | R | R | C | I |
| Building CAP | A | R | C | R | C | I |
| Residual risk acceptance | A per authority | C | C | C | C | I |
| Effectiveness verification | C | R provides evidence | C | C | C | A/R per audit plan |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Actual matrices must adapt to organizational structure and charters. Internal Audit maintains independence; audited units remain responsible for implementing and evidencing remediation.

### 8.3. Communicating with Auditors

Responses should:
- Use exact finding IDs and criteria.
- Clarify points of agreement, points needing clarification, and supporting evidence.
- Distinguish completed actions from in-progress actions.
- Provide feasible owners and deadlines.
- Report changes or newly emerging risks.
- Never claim closure before criteria are met.

## 9. Tracking Progress and Evidence

Action tracking must show management what remains open, who is accountable, what blocks progress, and whether risk is rising.

### 9.1. Action Statuses

Recommended statuses:
- **Open:** logged but not yet started.
- **In progress:** currently underway.
- **Pending evidence:** implemented, awaiting evidence.
- **Pending validation:** evidence submitted, awaiting verification.
- **Closed:** completion criteria met and effectiveness verified.
- **Overdue:** past due, needing rationale and handling decision.
- **Reopened:** issue recurred or evidence failed.

Statuses must be uniformly defined. Do not permit owners to mark actions Closed merely because they consider tasks done.

### 9.2. Case Study Evidence Matrix

| Requirement | Evidence | Provider | Verification Method |
| --- | --- | --- | --- |
| Unneeded accounts revoked | IAM record, timestamp, and ticket | IAM Owner | Reconcile accounts and timestamps |
| New access is time-bound | Expiry configuration and test result | IAM Product Owner | Check configuration and test expiration |
| All access has owners | Account inventory and owners | System Owner | Sample and confirm with owners |
| Ticket closure triggers revocation | Workflow and audit log | ITSM Owner | Test sample ticket |
| Logs forwarded completely | SIEM source status, heartbeat, and event sample | SIEM Owner | Compare source and destination |
| Lost log source triggers alert | Rule, alert, and test evidence | SOC/SIEM | Run controlled test |
| Vendor updates personnel | Personnel roster and contract confirmation | Vendor Manager | Reconcile approved roster |
| Process communicated | Procedure, training, and assessment | IT Manager | Sample check and interviews |

### 9.3. Evidence Quality Standards

Evidence must:
- Have clear source and timestamp.
- Cover exact finding scope.
- Be authenticatable and traceable.
- Reflect actual operations.
- Be protected from uncontrolled edits.
- Have an owner and verifier.
- Be protected per classification tier.

Screenshots can assist yet are rarely enough without timestamps, sources, scope, and reconcilability. System logs, configurations, tickets, and test results complement each other.

### 9.4. Protecting Sensitive Information

Audit files may contain usernames, access endpoints, security configurations, and vulnerability details. Share only what auditors and authorized personnel need; use controlled repositories and obey retention limits. Never include passwords, tokens, or secrets in finding responses.

## 10. Verification and Finding Closure

Closure is a criteria- and evidence-based decision. Action executors should not be the sole validators of effectiveness where independent verification is required.

### 10.1. Verification Layers

**Design verification:** is the new control fully described with owner, scope, triggers, and criteria?

**Implementation verification:** have configurations, workflows, permissions, alerts, and procedures entered production?

**Operating verification:** has the control run across enough cycles or representative samples?

**Effectiveness verification:** does the control prevent or detect the exact issue raised in the finding? Do similar issues exist in other systems or vendors?

### 10.2. Closure Criteria in This Case

Recommend closure only when:
- Unneeded lingering accounts are resolved.
- Vendor privileged account lists are reviewed and assigned owners.
- Access is time-bound with revocation mechanisms.
- Ticket closure or expiration triggers revocation or handling alerts.
- Admin logs forward completely with lost-source alerts.
- Procedures and RACI are approved and communicated.
- Operating samples sufficiently prove the control works.
- Residual risk is assessed and handled per authority.
- Evidence is traceable and reviewed by authorized personnel.

### 10.3. Post-Implementation Sample Testing

Once the new workflow launches, verifiers sample new tickets across two support cycles. They check:
- Access granted to the right person and right scope.
- Expiration set.
- Upon ticket completion, access revoked or owner alerted.
- Logs recorded and forwarded to SIEM.
- Exceptions carry approvals and expiration dates.

Checking only one ticket self-selected by the deployment team may yield unrepresentative evidence. Define sampling methods commensurate with risk and scope.

### 10.4. When Must a Finding Be Reopened?

Reopen if:
- Evidence is unauthentic or lacks scope coverage.
- New controls fail to operate as designed.
- Similar lingering accounts persist.
- Logs still drop without alerts.
- Actions closed prior to running sufficient cycles.
- Recurring risk shows root causes remain unresolved.

Reopening requires documenting rationale, evidence, and next action owner.

## 11. Illustrative Handling Timeline

| Milestone | Activities | Expected Output |
| --- | --- | --- |
| Day 0 | Intake finding, assign owners, confirm scope | Finding logged with focal point |
| Day 1 | Revoke unneeded access, preserve logs | Immediate exposure reduced |
| Days 2–5 | Review vendor accounts and assess impact | Scope and accounts requiring action identified |
| Days 5–10 | Root cause analysis and align on CAP | Causes and plan assigned owners |
| Days 10–30 | Implement expiry, workflow, and log monitoring | Controls deployed |
| Days 30–40 | Update procedures, contracts, and training | Accountability clarified |
| Days 40–60 | Monitor operations, sample, and verify | Effectiveness evidence obtained |
| Day 60+ | Propose closure and update risk register | Finding closed or supplemental plan created |

Timelines are illustrative, not universal SLAs. If actions take longer, organizations must establish interim safeguards, report progress, and obtain extensions under proper authority.

## 12. Management Reporting and Oversight

Leadership needs visibility into finding status and remaining risk, not merely closed action counts.

### 12.1. Report Content

- Finding ID, severity, and scope.
- Risk Owner, Finding Owner, and Action Owner.
- Containment status.
- Verified causes and remaining unknowns.
- Residual risk and decisions.
- Open, overdue, and dependent actions.
- Available evidence and next verification steps.
- Issues needing resources or executive decisions.
- Recurrence likelihood and similar findings in other units.

### 12.2. Tracking Metrics

| Metric | Meaning |
| --- | --- |
| Finding aging | Time elapsed since finding issuance |
| Overdue action rate | Percentage of actions past due |
| Repeat finding rate | Percentage of findings recurring by topic or cause |
| Evidence acceptance rate | Percentage of evidence accepted on first submission |
| Closure validation pass rate | Percentage of effectiveness checks passing |
| Time to contain | Time from intake to immediate exposure reduction |
| Risk exposure by severity | Aggregated residual risk by severity tier |
| Exception expiry | Count of expiring or expired exceptions |
| Cross-system remediation coverage | Remediation coverage across similar systems |

Metrics require definitions, denominators, sources, measurement periods, and owners. High finding-closure rates do not equal control effectiveness if findings close prior to verification.

### 12.3. Escalating Overdue Issues

When actions go overdue, management must examine:
- Causes and dependencies.
- Interim risk.
- Compensating measures.
- Missing resources or decisions.
- Impact on audit commitments.
- Whether treatment approaches need adjustment.

Extensions require rationale, approver, revised deadline, and interim safeguards. Do not repeatedly extend deadlines without re-evaluating residual risk.

## 13. Governance Lessons from the Case Study

### 13.1. Findings Signal Control System Health

The unrevoked account is a symptom. Root causes lie in process design, authorization, integration, and monitoring. Fixing only one account leaves risk intact across other accounts.

### 13.2. Distinguish Correction from Corrective Action

Revoking the account is a correction for a specific instance. Automating expiration, linking ticketing to IAM, and assigning owners are corrective actions fixing the root cause. Both layers are required.

### 13.3. Evidence Must Reflect Effectiveness

A configuration screenshot shows a setting exists, yet fails to prove a workflow operates in every scenario. Sampling, logs, and results over operating cycles are needed.

### 13.4. Audit and Incident Response Must Coordinate

Access and logging findings do not automatically mean an intrusion occurred. However, if anomalous activity emerges or impact cannot be ruled out, trigger incident investigation workflows. Both processes can run in parallel and share evidence per access rules.

### 13.5. Management Owns Decisions

Security can propose controls; IT can deploy them; GRC can track them. System Owners and authorized management must still decide how to treat system risks, secure resources, and oversee outcomes.

### 13.6. Remediation Scope Must Expand by Root Cause

If the cause is a shared process, check other systems and vendors using that process. Never confine a CAP solely to the exact account sampled by audit.

## 14. Common Mistakes When Responding to Findings

- **Reflexively disputing findings.** Failing to verify criteria and evidence before responding.
- **Fixing only the sampled case.** Failing to scope similar issues elsewhere.
- **Confusing findings with confirmed incidents.** Concluding intrusion without evidence.
- **Equating no indicators with zero risk.** Ignoring limits from missing logs or weak monitoring.
- **Merely closing tickets.** Failing to fix process or technical root causes.
- **Substituting training for controls.** Using reminders to fix errors that can be automated.
- **Assigning actions without owners.** Diffusing accountability across teams.
- **Setting unfeasible deadlines.** Causing missed plans and lost credibility.
- **Accepting risk outside authority.** Units self-approving issues exceeding appetite.
- **Submitting insufficient evidence.** Missing timestamps, scope, or authoritative sources.
- **Letting executors self-close findings.** Skipping independent verification where needed.
- **Closing before operational checks.** New controls unproven across cycles.
- **Not updating the risk register.** Findings and risks sit in disconnected silos.
- **Concealing overdue items.** Leadership unaware of persisting risk.
- **Not sharing lessons.** Similar weaknesses remain in other units.

## 15. Audit Gap Response Self-Check

Upon receiving a finding, response teams can ask:

1. Does the finding clearly state ID, criteria, condition, cause, and impact?
2. Does audit evidence specify source, timestamp, and scope?
3. Has the unit separated verified facts from hypotheses?
4. Is there immediate risk requiring containment?
5. Is coordination needed with incident response, privacy, or legal?
6. Are Finding Owner, Risk Owner, and Action Owner designated?
7. Have causes been analyzed at process and systemic levels?
8. Does the CAP address the current condition, root causes, and similar scope?
9. Does every action have a deadline, resources, and effectiveness criteria?
10. Is residual risk assessed and approved under proper authority?
11. Is evidence traceable and sufficient in scope?
12. Is there an independent or appropriate verifier?
13. Does post-implementation testing cover sufficient cycles and samples?
14. Are findings, risk registers, and control registers linked?
15. Are lessons applied to similar systems or vendors?

If answers remain unclear, record the gap, owner, and resolution deadline. Never declare a finding remediated merely because an action plan was approved.

## Conclusion

When audits uncover gaps, organizations must intake findings objectively, verify criteria and evidence, assess immediate risk, apply proper containment, analyze root causes, and build verifiable corrective plans. Handling must distinguish fixing current errors from actions eliminating causes and preventing recurrence—while linking findings to the risk register, control owners, residual risk, and acceptance authority.

A finding should close only once actions are deployed, evidence covers full scope, and control effectiveness is verified against agreed criteria. Through this case study on vendor privileged access, accountability clearly extends beyond IT or Security: system owners, vendor managers, GRC, leadership, and audit each hold distinct roles. When roles coordinate, report candidly, and follow actions through to completion, audit findings become opportunities to strengthen risk governance and organizational accountability.
