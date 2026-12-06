# Assessing Current Processes, Tools, and Team Capabilities

## Learning Objectives

After completing this lesson, learners will be able to:

1. Define the scope of an incident management capability assessment by service, business journey, team, region, dependency, and criticality level.
2. Build an assessment framework covering governance, detection, declaration, command, investigation, mitigation, recovery, communication, postmortem, prevention, and learning.
3. Collect evidence from policies, runbooks, incident records, metrics, alert history, interviews, task walkthroughs, tabletops, and operational reviews.
4. Distinguish between documented procedures and how processes are actually executed during on-call shifts.
5. Evaluate observability, incident tooling, service catalogs, dependency maps, ChatOps, paging, status communication, and audit trails.
6. Assess role-based capabilities such as Incident Commander, Technical Lead, on-call engineer, Service Owner, Scribe, Communications Lead, Support, and specialists.
7. Evaluate on-call coverage, workload, backup, handoff, training, and resource mobilization capacity.
8. Use a maturity rubric to describe the current state based on evidence, avoiding turning maturity scores into leaderboards or individual evaluations.
9. Identify gaps in policy, ownership, process, tooling, data, competency, capacity, and cross-team coordination.
10. Prioritize gaps by likelihood, impact, blast radius, detectability, recovery capability, service criticality, and confidence.
11. Establish a baseline with metric definitions, denominators, time windows, segmentation, and data-quality limitations.
12. Define a target state aligned with risk appetite, business needs, and investment capacity.
13. Translate assessment results into a phased roadmap with owners, sponsors, dependencies, milestones, and acceptance criteria.
14. Establish governance to track adoption, verify effectiveness, update the roadmap, and manage residual risk.

This lesson belongs to the **Adoption Roadmap** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact severity classification, and Incident Command organization through investigation, mitigation, and recovery verification, while developing emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **assessing current processes, tools, and team capabilities** so the organization has a sound basis to prioritize investments and build an appropriate adoption roadmap.

> **Principle:** Assess the current state using evidence, within the context of real services and risks. A maturity score is merely a summary of observations; it does not replace risk analysis, does not measure individual worth, and should not be used to rank teams.

The services, teams, metrics, maturity levels, timeframes, and examples in this lesson are **training assumptions**. Do not treat them as default policies, SLAs, severity models, or targets. Organizations must apply their actual business context, service criticality, incident policy, security/privacy requirements, and existing governance.

---

## 1. Why Assess the Current State Before Building a Roadmap?

An incident management program may have policies, dashboards, and training courses yet still fail to operate effectively during a real incident. For example:
- On-call engineers do not know who has the authority to declare or escalate severity.
- Runbooks have complete steps, but links inside alerts are outdated.
- Monitoring detects component failures but fails to recognize when a customer journey is disrupted.
- Incident Commanders have not practiced coordinating multiple teams.
- Dependency owners are unclear or lack backups.
- Recovery is declared while some tenants or regions are still failing.
- Postmortems generate actions without owners or verification.
- On-call coverage is insufficient during peak hours or holidays.
- Tooling spans multiple systems without a shared incident record.

A current-state assessment distinguishes the gap between paper design and operational execution capability. The output is a baseline for prioritizing investments, not an audit to find someone to blame.

### 1.1. Assessment Questions to Answer

- How does the organization detect service impact?
- Who has the authority to declare, classify, and lead an incident?
- Do teams share a common understanding of severity and escalation criteria?
- Can service owners and dependency owners be found quickly?
- Are runbooks accurate, easy to find, and equipped with stop conditions and recovery verification?
- Does tooling support the incident lifecycle end-to-end?
- Can teams coordinate and communicate when the root cause is not yet clear?
- Is recovery verified by user journey, data, and customer scope?
- Do postmortems produce verified improvements?
- Does the team have the skills, staffing, and backup to sustain response?
- Which risks require immediate containment or remediation?
- Which changes deliver the greatest impact with existing resources?

### 1.2. Assessment Is Not a Document Inventory

Having a runbook does not mean the runbook is usable. Having an incident tool does not mean timelines and ownership are complete. Having a training course does not mean learners can execute the actions. Workflows must be observed and tested through scenarios.

### 1.3. Assess by Risk and Service Context

A payment, identity, or data platform service may require different criteria and assurance levels than a low-criticality internal service. Do not apply the same checklist or maturity target to every service without considering business impact.

## 2. Defining Assessment Scope and Boundaries

Too broad a scope yields generic results; too narrow a scope may miss dependencies and coordination gaps.

### 2.1. Scope Dimensions

- **Organization:** business unit, team, region, vendor/partner.
- **Service:** critical customer-facing services, shared platforms, internal systems.
- **Journey:** login, checkout, payment, order processing, data ingestion.
- **Lifecycle:** detect, declare, command, investigate, mitigate, recover, communicate, learn.
- **Environment:** production, staging, disaster recovery, multi-region.
- **Time:** business hours, after-hours, seasonal peaks.
- **Incident class:** availability, performance, data integrity, security/privacy, dependency, change-related.
- **Stakeholder:** engineering, operations, support, communications, leadership, customers.

### 2.2. Selecting the Service Sample

You can select:
- Critical services with high customer impact.
- Shared dependencies with many consumers.
- Services with recent recurrences or major incidents.
- Newly deployed services or services with recent architecture changes.
- Services with unclear on-call or ownership.
- Several representative services at different maturity levels.

Do not select only volunteer teams or teams with polished documentation. A sufficiently diverse sample is needed to expose systemic risks.

### 2.3. Assessing Dependencies Across Team Boundaries

A service may depend on identity, databases, networks, queues, certificates, the cloud control plane, or vendors. The assessment must include owners and escalation paths for critical dependencies, not just the team directly owning the service.

### 2.4. Explicitly Documenting Out-of-Scope Items

For example:
- Deep security audits conducted separately by Security.
- Disaster recovery certification managed under a separate program.
- Internal vendor processes without access rights.
- HR performance evaluations, which are outside this assessment.

Document boundaries so readers do not interpret the results as a comprehensive certification.

## 3. End-to-End Assessment Framework

Assess the entire lifecycle as well as supporting capabilities.

| Domain | Core Question | Typical Evidence |
| --- | --- | --- |
| Governance & policy | Are authority, severity, and escalation clear? | Policy, RACI, approval records. |
| Service ownership | Is it known who owns the service/dependency? | Service catalog, on-call registry. |
| Detection & observability | Are impact and scope detected? | SLI/SLO, alerts, synthetic, RUM. |
| Triage & declaration | Are signals correlated and incidents declared on time? | Incident timelines, alert history. |
| Incident Command | Are roles, bridge, cadence, and decision logs present? | Incident records, exercise artifacts. |
| Investigation | Are evidence, hypotheses, and parallel workstreams used? | Technical notes, traces, change history. |
| Mitigation | Are guardrails, approvals, and stop/rollback defined? | Runbooks, change records. |
| Recovery | Are end-to-end verification and partial recovery handled? | Recovery evidence, customer signals. |
| Communication | Are SITREPs and approved external updates issued? | Message history, templates. |
| Post-incident learning | Are blameless analysis and verified actions in place? | Postmortems, problem records. |
| Prevention | Are recurrence analysis and systemic remediation active? | Trend reviews, action portfolio. |
| Tooling & automation | Are tools secure, integrated, and auditable? | Integration design, access logs. |
| People & capacity | Are role competency, coverage, and backup sufficient? | Training matrix, schedules, exercises. |
| Data & metrics | Do metrics have definitions, denominators, and quality checks? | Metric registry, dashboards. |

### 3.1. Assess Domains Independently While Identifying Cross-Domain Dependencies

For example, poor alert quality can delay declaration; weak service ownership slows investigation; weak recovery criteria lead to premature incident closure; and weak postmortem actions increase recurrence. Do not treat domains as isolated silos.

### 3.2. Do Not Force All Capabilities Into a Single Overall Score

A program may have strong policy but lack on-call coverage, or have skilled engineers who lack permissions and tooling. An average score can mask a critical gap. Reports should present a domain-level profile alongside critical risks.

## 4. Planning Evidence Collection

A credible assessment requires multiple independent sources of evidence. Single interviews or self-assessments are insufficient.

### 4.1. Evidence Sources

- Incident policy, severity matrix, escalation policy.
- Service catalog, ownership/dependency map.
- Runbooks, playbooks, checklists, communication templates.
- Incident records, timelines, decision logs, handoffs.
- Alert definitions, paging history, dashboards, SLI/SLO.
- Change/deployment records.
- Postmortems, problem records, remediation status.
- Training records, competency matrix, exercise results.
- On-call schedule, coverage, workload, and escalation.
- Tool configuration, integration, and audit logs.
- Support tickets/customer reports, status communication.
- Near misses, security/audit findings, vendor incidents.

### 4.2. Triangulation

Compare at least three perspectives where appropriate:
1. What the official process states.
2. What practitioners describe doing.
3. What incident, exercise, and tool records show actually happened.

If the three sources disagree, that discrepancy is a finding to investigate. Never assume documentation or interviews alone represent the final truth.

### 4.3. Evidence Register

Record source, owner, timeframe, scope, access classification, and the supported finding. Do not copy raw secrets, personal data, or unnecessary customer payloads.

### 4.4. Evidence Quality

Distinguish among:
- Direct observation.
- System-generated record.
- Approved policy/document.
- Interview statement.
- Self-assessment.
- Inference.
- Unknown/unavailable.

State confidence levels and limitations. A small sample does not represent the entire organization.

## 5. Stakeholder Interviews and Work Observation

Interviews help clarify context and how operators make decisions.

### 5.1. Groups to Consult

- On-call engineers.
- Incident Commanders.
- Technical Leads.
- Service/Platform owners.
- Support/Customer Success.
- Communications/PR.
- Security/Privacy/Data.
- SRE/Observability.
- Change/release management.
- Leadership/sponsors.
- Vendor/partner liaisons.

### 5.2. Questions for On-Call Engineers

- How do you identify which alerts require a response?
- Where do you find runbooks and owners?
- When the faulting service is not yet known, what do you do?
- When do you declare or escalate an incident?
- Which mitigations do you have authority to execute?
- Who approves actions with a large blast radius?
- What triggers you to stop?
- What information is needed for a handoff?
- Have there been times you could not follow the process due to tooling, access, or capacity?

### 5.3. Questions for Incident Commanders

- How is severity established?
- How are roles and backups assigned?
- Where is the situation picture updated?
- How is SITREP cadence decided?
- How are decisions recorded and approved?
- When do you split workstreams or separate incidents?
- Who confirms recovery criteria?
- When do you transfer IC and close an incident?

### 5.4. Questions for Service Owners

- Where are service criticality and dependencies updated?
- Are there SLIs/SLOs mapped to customer journeys?
- Are known failure modes and recovery procedures documented?
- Are backup owners and on-call available?
- Are postmortem actions verified?
- Who accepts residual risk?

### 5.5. Observing Task Walkthroughs

Ask role holders to perform:
- Finding the owner from an alert.
- Opening the runbook.
- Creating an incident record.
- Declaring and assigning roles.
- Drafting a SITREP.
- Logging a decision.
- Running a recovery check in a sandbox.
- Handing off to another person.

Record time taken, errors, questions, and steps reliant on memory. Do not coach during measurement unless safety requires it; debrief afterward.

### 5.6. Psychological Safety

Make it clear that the assessment aims to improve the system. Do not turn interviews into individual rankings. Allow participants to surface unknowns and authority or tooling issues without attribution or blame.

## 6. Assessing Governance, Policy, and Decision Rights

### 6.1. Incident Policy

Check whether the policy defines:
- Incident definition and triggers.
- Severity criteria.
- Declaration/escalation authority.
- IC assignment and transfer.
- Roles/responsibilities.
- Communication requirements.
- Mitigation/approval boundaries.
- Recovery/closure criteria.
- Postmortem requirements.
- Exceptions/break-glass.
- Review cadence and policy owner.

### 6.2. Authority Matrix

Identify who has authority to:
- Declare an incident.
- Upgrade/downgrade severity.
- Open a bridge and page responders.
- Pause a rollout.
- Roll back.
- Fail over.
- Disable a feature.
- Change access/routing.
- Publish external status.
- Accept residual risk.
- Close an incident.

Authority may vary by environment, service, impact, and time. Do not rely on a single generic RACI if specific actions require explicit authority.

### 6.3. Escalation Path

Verify primary/backup contacts, after-hours coverage, vendor escalation, and leadership escalation. Test actual paths via appropriate test calls or exercises rather than merely reading a contact list.

### 6.4. Policy Consistency

Compare the policy against:
- Runbooks.
- ChatOps permissions.
- Incident tool states.
- Status page approvals.
- On-call instructions.
- Change management.

If the policy requires approval but a bot allows running an action without checking, that is a control gap.

## 7. Assessing Detection and Observability Processes

### 7.1. Coverage

Check whether signals exist for:
- Availability.
- Latency.
- Error rate.
- Saturation.
- Queue age/backlog.
- Data correctness.
- Critical user journeys.
- Region/tenant/client.
- Dependency health.
- Security/privacy signals where relevant.

### 7.2. Alert Quality

Examine:
- Are alerts actionable?
- Do they have an owner?
- Is there severity/priority mapping?
- Is deduplication/suppression reasonable?
- Is routing accurate?
- Is a runbook link attached?
- Are false positives/false negatives reviewed?
- Is there alert fatigue?
- Are there missing signals?

### 7.3. Time to Detect and Blind Spots

Evaluate the time from impact onset to detection, noting clearly when impact start is estimated. Look for incidents reported by customers before monitoring or segments masked by aggregation.

### 7.4. SLOs and Error Budgets

Check whether SLIs/SLOs are tied to customer journeys and criticality. Do not assume high service uptime means every function is healthy. Examine SLO burn and business impact in context.

### 7.5. Service/Dependency Mapping

Assess:
- Does the catalog include owners and tiers?
- Does the dependency map have runtime evidence?
- Are shared failure domains documented?
- Do critical dependencies have fallbacks?
- Are contacts and escalations up to date?
- Do recent changes update the map?

## 8. Assessing Triage, Declaration, and Severity

### 8.1. Triage

Examine how on-call engineers:
- Acknowledge.
- Validate signals.
- Deduplicate.
- Correlate alerts.
- Determine scope.
- Assign the service owner.
- Record knowns/unknowns.
- Transition from alert to incident.

### 8.2. Declaration

Assess whether teams wait for root cause, whether they declare based on impact and urgency, and whether first detection, impact onset, and declaration are recorded separately.

### 8.3. Severity Calibration

Sample incidents across services and teams. Compare rationales against policy, customer impact, duration, data/security risk, and blast radius. Review severity upgrade/downgrade history and reasons.

### 8.4. Incident Record Quality

Check:
- Service/owner.
- Impact scope.
- Timeline.
- Severity/rationale.
- Roles.
- Workstreams.
- Decisions/actions.
- Communication.
- Recovery evidence.
- Links to changes/dependencies.
- Postmortem/problem linkage.

### 8.5. Do Not Penalize Reporting

Low incident counts or low severities do not automatically prove high maturity. Examine detection coverage, near misses, customer reports, and data completeness.

## 9. Assessing Incident Command and Coordination

### 9.1. Role Clarity

Check the ability to assign:
- Incident Commander.
- Operations/Response Lead.
- Technical Lead.
- Scribe.
- Communications Lead.
- Liaison/Support.
- Security/Data specialist.

Verify whether roles have backups and clear authority.

### 9.2. Situation Management

- Is there a single incident record/source of truth?
- Does the SITREP have a defined cadence?
- Are facts, hypotheses, and unknowns separated?
- Do workstreams have owners and specific questions?
- Does the decision log capture rationale?
- Is there a handoff package?
- Is there a mechanism to transfer IC?

### 9.3. Bridge Discipline

Observe the bridge:
- Who facilitates?
- Who issues commands?
- Are updates concise and evidence-backed?
- Are technical deep dives moved to breakouts?
- Do stakeholder requests have owners?
- Is someone recording the log?
- Are there too many bridges/channels?

### 9.4. Cross-Team Coordination

Verify whether dependency owners, partners/vendors, support, security, and leadership are mobilized on time. Assess the ability to handle multiple related incidents that do not share the same root cause.

## 10. Assessing Investigation and Technical Response

### 10.1. Evidence-Led Investigation

Check whether teams maintain:
- Timeline.
- Hypothesis board.
- Evidence/counter-evidence.
- Change/dependency context.
- Affected/unaffected comparison.
- Confidence labels.
- Test owners/timeboxes.
- Decision impact.

### 10.2. Causal Reasoning

Examine whether teams confuse symptoms with root causes, stop at "human error," or examine system conditions and control gaps.

### 10.3. Workstream Management

Assess whether teams investigate in parallel with coordination, avoiding duplicated effort and updating findings on cadence.

### 10.4. Change Correlation

Check whether deployment/config/vendor changes are linked along the timeline without concluding causation solely from timing.

### 10.5. Knowledge Reuse

Verify whether known errors, problem records, runbooks, and previous postmortems are discoverable during an incident.

## 11. Assessing Mitigation, Recovery, and Closure

### 11.1. Mitigation Safety

- Are preconditions clear?
- Are target and scope defined?
- Is authority/approval appropriate?
- Is blast radius bounded?
- Are stop conditions defined?
- Is rollback/fallback ready?
- Are verification signals defined?
- Are side effects monitored?

### 11.2. Recovery Verification

Assess whether checks cover:
- Critical journeys.
- Region/tenant/client scope.
- Error/latency/saturation.
- Queue/backlog.
- Data integrity/reconciliation.
- Security/privacy status.
- Support/customer signals.
- Stability window.
- Service owner confirmation.

### 11.3. Partial Recovery

Is there a way to represent services/segments that have recovered versus those still degraded? Does the team avoid declaring service restored prematurely?

### 11.4. Closure

Distinguish between mitigation, recovery, resolved, closed, and follow-up. Review reopen rates, closure evidence, and incidents with customer reports after closure.

## 12. Assessing Communication and Stakeholder Management

### 12.1. Internal Communication

- Do SITREPs include facts, impact, unknowns, actions, owners, and next update?
- Are decisions and authority clear?
- Do channels have the right audience?
- Is update cadence maintained?
- Do handoffs preserve continuity?

### 12.2. External Communication

- Who has authority to publish?
- Are templates and versions maintained?
- Is there review/approval?
- Are scope and wording verified?
- Is a next update time included?
- Are corrections and history preserved?
- Does Support receive the same information?

### 12.3. Communication Under Uncertainty

Assess the ability to state "under verification" clearly while still providing impact, workarounds, and next update times. Avoid speculating on root causes or promising unsubstantiated recovery times.

### 12.4. Accessibility and Language

Check whether content is understandable and suited to the audience, language/region, and channel used. Avoid unnecessary internal technical details in customer notices.

## 13. Assessing Post-Incident Learning and Prevention

### 13.1. Postmortem Quality

- Timeline evidence.
- Impact scope.
- Trigger/mechanism/contributing factors.
- System conditions.
- What went well/what was difficult.
- Counterfactuals/uncertainty.
- Action owners.
- Acceptance criteria.
- Follow-up verification.

### 13.2. Problem Management

Verify whether recurring incidents are grouped by failure mode, dependency, or control gap. Are there systemic problem records and cross-team owners?

### 13.3. Action Quality

Distinguish Proposed, Planned, Implemented, and Verified. Check whether actions map to causal factors and include owners, due dates, tests, and outcomes.

### 13.4. Knowledge Feedback

Do postmortems update:
- Runbooks.
- Alerts.
- Service maps.
- Architecture standards.
- Training.
- Dependency inventories.
- Recovery checklists.
- Customer/support guidance.

### 13.5. Learning Culture

Assess whether participants can report near misses, challenge assumptions, and surface process gaps without blame.

## 14. Assessing Tooling and Integration

### 14.1. Incident Management Platform

Examine:
- Incident creation/state lifecycle.
- Severity/ownership.
- Timeline/decision/action logs.
- Role assignment.
- Paging/acknowledgement.
- Related incident/problem linkage.
- SITREP/status updates.
- Audit/history.
- Search/reporting.
- Access control.

### 14.2. Observability Stack

Examine metrics, logs, traces, synthetics, RUM, dashboards, alert routing, correlation, and data retention. Verify that on-call engineers have the right access during incidents.

### 14.3. Communication Tools

Examine chat/bridge/channel creation, guest access, recording policies, retention, message templates, and integration with the incident record.

### 14.4. ChatOps/Webhooks/Automation

Evaluate:
- Authentication/signatures.
- Authorization/least privilege.
- Idempotency/replay.
- Approval/guardrails.
- Secret lifecycle.
- Audit logs.
- Failure handling.
- Manual fallbacks.

### 14.5. Tool Fragmentation

If the timeline lives in one system, actions in another, communication in chat, and recovery in dashboards, evaluate correlation capability and source of truth. Do not assume new tools must be bought; integration, clearer workflows, or ownership may be what is needed.

## 15. Assessing Team Capabilities by Role

### 15.1. Competency Domains

- Incident lifecycle/policy.
- Severity and escalation.
- Command/role management.
- Situation awareness.
- Technical investigation.
- Safe mitigation.
- Recovery verification.
- Communication.
- Postmortem/problem analysis.
- Tooling/security.
- Handoff and collaboration.
- Exercise facilitation.

### 15.2. Role Competency Matrix

| Role | Core Competencies | Verification Method |
| --- | --- | --- |
| Incident Commander | Declare, assign roles, priorities, decisions, SITREP, handoff | Tabletop/major incident simulation. |
| Technical Lead | Hypotheses, evidence, workstreams, mitigation trade-offs | Technical scenario. |
| On-call engineer | Triage, runbook, escalation, safe execution | Hands-on walkthrough. |
| Service Owner | Impact, dependency, authority, recovery, and residual risk | Case review/decision exercise. |
| Scribe | Timeline, decisions, actions, timestamps | Artifact review during exercise. |
| Communications Lead | Audience, verified facts, update cadence, correction | Writing/role-play. |
| Support Lead | Customer guidance, escalation, feedback loop | Support scenario. |
| Security/Data specialist | Security/data impact and evidence handling | Scenario review. |

### 15.3. Competency Levels

These can be described as:
- Awareness: knows the policy and where to find documentation.
- Guided: executes with guidance.
- Independent: executes independently within scope.
- Lead: coordinates/reviews others.
- Coach: trains and drives improvement.

Define concrete behaviors for each level. Do not use self-ratings alone as evidence of competency.

### 15.4. Capacity and Coverage

Evaluate:
- Primary/backup on-call.
- After-hours coverage.
- Concurrent incident capacity.
- Staff rotation/fatigue.
- Escalation depth.
- Specialist availability.
- Training time.
- Handoff quality.
- Vendor/partner response commitments.

Capability is not just skill; it is also time, authority, staffing, and mobilization capacity.

## 16. Reference Maturity Rubric

A rubric describes the level of standardization and repeatability of a capability. It is not a certification, ranking, or uniform target.

| Level | Description | Indicators |
| --- | --- | --- |
| **1. Ad hoc** | Relies on individuals, inconsistent response | Roles/records/runbooks missing; learning mostly via word of mouth. |
| **2. Repeatable** | Basic process exists for some services | Runbooks/contacts exist; application varies across teams. |
| **3. Defined** | Processes and ownership are standardized | Policy, severity, roles, communication, and reviews are clear; exercises exist. |
| **4. Measured** | Effectiveness is measured with evidence | Metrics have definitions; actions are verified; trend reviews and audits occur. |
| **5. Adaptive** | Continuous learning and improvement | Feedback loops, resilience testing, systemic prevention, and governance operate steadily. |

### 16.1. Score by Domain, Not Just a Single Score

An organization may be at Level 4 in observability yet Level 1 in external communication. Report a profile per domain alongside critical gaps.

### 16.2. Evidence Thresholds

Do not raise maturity merely because a document was published. Require evidence of actual use:
- Task walkthroughs.
- Incident samples.
- Exercises.
- Audits.
- Metrics.
- User feedback.

### 16.3. Do Not Use Maturity Scores to Penalize Teams

Low maturity may stem from a new service, shared platform constraints, staffing, or investment history. Use results to allocate support and drive improvement.

### 16.4. Maturity Does Not Equal Low Risk

A standardized process may still contain a single point of failure or architectural risk. Risk assessments must be conducted separately.

## 17. Combined Assessment Methods

### 17.1. Document Review

Read policies, runbooks, templates, service catalogs, training materials, and postmortems. Check versions, owners, links, and consistency.

### 17.2. Incident Record Sampling

Sample across:
- Severity.
- Service/region.
- Incident type.
- Duration.
- Reopened incidents.
- Customer impact.
- Cross-team dependencies.
- Recent and older periods.

Do not pick only successful or well-documented incidents.

### 17.3. Interviews

Interview different roles using standardized questions, recording evidence and unknowns. Avoid leading or blame-oriented questions.

### 17.4. Tabletop/Walkthrough

Use scenarios to test:
- Declaration.
- Command roles.
- Hypothesis handling.
- Communication.
- Mitigation authority.
- Recovery.
- Handoff.

### 17.5. Tool Configuration Review

Inspect permissions, routing, integrations, auditing, retention, and failure modes using appropriate read-only evidence.

### 17.6. Data Analysis

Analyze incident trends, SLOs, time metrics, recurrence, closure/reopen rates, alert noise, and action verification. Verify definitions and denominators before comparing.

### 17.7. Triangulation Workshop

Bring different findings to the same table, distinguishing confirmed, likely, disputed, and unknown items. Assign owners to items needing further verification.

## 18. Gap Analysis and Root/Systemic Factors

### 18.1. Gap Statement

A finding needs:
- Current condition.
- Expected condition.
- Evidence.
- Scope.
- Risk/impact.
- Cause/hypothesis.
- Confidence.
- Owner.
- Recommended next step.

### 18.2. Categorizing Causes

- Policy/decision rights.
- Process/handoff.
- Ownership.
- Tooling/integration.
- Observability/data.
- Competency/training.
- Capacity/staffing.
- Architecture/dependency.
- Governance/incentive.
- Documentation/knowledge.

### 18.3. Do Not Stop at "Needs Training"

If an on-call engineer does not page the right service owner, the service catalog may lack an owner. If rollback is not executed, authority or rollback safety may be unclear. Identify systemic conditions before recommending training.

### 18.4. Distinguish Isolated Issues From Systemic Ones

One incident record missing a timeline may be an isolated mistake. Multiple teams missing timelines because the incident tool does not support it may be a systemic tooling gap. Group by pattern and evidence.

## 19. Prioritizing Gaps and Defining Target State

### 19.1. Risk Scoring Dimensions

- Likelihood.
- Impact.
- Blast radius.
- Criticality.
- Detectability.
- Containment/recovery.
- Data/security consequence.
- Existing controls.
- Exposure.
- Confidence.
- Effort/dependency.

Use the organization's risk matrix. If using scores, publish the calculation method and avoid creating false precision.

### 19.2. Reference Priority Bands

- Critical: requires immediate containment/escalation.
- High: early remediation with sponsor and milestone.
- Medium: placed on the roadmap with an owner.
- Low/Monitor: gather additional evidence and define review triggers.

### 19.3. Target States Must Be Specific

For example, instead of "better incident management":
- Critical services have verified owners/backups and dependency maps.
- Incidents are declared according to impact policy.
- Major incidents have IC and role coverage.
- Critical runbooks include preconditions, stop/rollback criteria, and verification.
- Recovery is verified by critical journeys.
- Postmortem actions have owners and verification.
- Exercises test handoffs and communication.

### 19.4. Separate Minimum Safe Baseline From Advanced Capabilities

First secure:
- Authority/escalation.
- Contact/ownership.
- Incident records/command.
- Critical runbooks.
- Recovery verification.
- Communication.
- Postmortem/action ownership.

Then expand automation, predictive detection, chaos engineering, and advanced analytics according to risk and ROI.

## 20. Building a Phased Roadmap

A roadmap is an ordered portfolio of changes, not a wish list. Every initiative needs an owner, sponsor, dependencies, acceptance criteria, and measurement.

### 20.1. Phase 0: Contain Critical Gaps

Objectives:
- Address risks that could cause immediate major impact.
- Clarify incident declaration and escalation.
- Identify primary/backup owners for critical services.
- Ensure contact/bridge access.
- Verify critical runbooks and recovery checks.
- Remediate dangerous permissions or missing approvals.

Outcomes:
- Critical gap register.
- Temporary guardrails.
- Named owners.
- Risk acceptance/escalation.
- Immediate communication/training.

### 20.2. Phase 1: Establish Baseline

Objectives:
- Complete domain-level assessment.
- Standardize service inventory and severity.
- Select metric definitions.
- Capture incident sample and exercise baseline.
- Identify competency gaps.
- Select pilot services.

Outcomes:
- Assessment report.
- Maturity profile.
- Evidence register.
- Baseline scorecard.
- Prioritized gap backlog.

### 20.3. Phase 2: Standardize Core Process

Objectives:
- Standardize policy, roles, severity, and lifecycle.
- Standardize incident records, SITREPs, decision logs, and handoffs.
- Update critical runbooks.
- Establish postmortem/problem workflow.
- Train IC/on-call/service owners by role.
- Conduct tabletops for pilot services.

Outcomes:
- Approved operating model.
- Versioned runbooks/templates.
- Role competency evidence.
- Exercise findings and remediation.

### 20.4. Phase 3: Integrate Tools and Expand Adoption

Objectives:
- Integrate alerts, paging, incident records, chat, and status.
- Improve service/dependency mapping.
- Add journey-level observability.
- Establish safe ChatOps/webhook controls.
- Expand pilot by criticality.
- Create dashboard/metric governance.

Outcomes:
- Integrated workflows.
- Access/audit controls.
- Adoption coverage.
- Alert quality improvements.
- Cross-team coordination.

### 20.5. Phase 4: Measure, Exercise, and Optimize

Objectives:
- Track verified recovery and customer outcomes.
- Analyze recurrence/systemic patterns.
- Run game days and failover exercises.
- Review action effectiveness.
- Optimize on-call load and alert fatigue.
- Update target state based on risk.

Outcomes:
- Operational scorecard.
- Verified remediation portfolio.
- Exercise cadence.
- Updated roadmap.
- Residual risk review.

### 20.6. Do Not Apply a Fixed Schedule to Every Organization

Phases can run in parallel or vary in duration depending on size, risk, regulatory context, staffing, and dependencies. Do not treat "30/60/90 days" as a mandatory SLA.

## 21. Selecting Pilots and Scaling

### 21.1. Pilot Selection Criteria

- Service criticality sufficient to generate valuable learning.
- Ready owner and sponsor.
- Existing incident/exercise data.
- Cross-functional team participation.
- Measurable baseline.
- Safe environment for practice.
- Scope small enough to complete one feedback loop.

Do not pick only the easiest service. Consider selecting one critical service and one shared dependency to test cross-team coordination.

### 21.2. Pilot Charter

State:
- Problem/risk.
- Scope/service.
- Target outcomes.
- Participants/roles.
- Timeline.
- Dependencies.
- Safety boundaries.
- Metrics/baseline.
- Acceptance criteria.
- Decision to scale.

### 21.3. Exit Criteria

A pilot should only scale when:
- Core workflows are used in exercises or incidents.
- Roles/authority are clear.
- Runbook/task walkthroughs pass.
- Metrics have defined sources/definitions.
- Findings are assigned owners.
- Critical issues are resolved or risks accepted.
- Lessons are incorporated into the rollout package.

### 21.4. Scaling by Pattern

Use service archetypes:
- Customer-facing stateless service.
- Stateful/data service.
- Shared platform/dependency.
- Vendor-managed service.
- Regional/multi-tenant service.

Each archetype has common controls and service-specific details.

## 22. Roadmap Governance and Ownership

### 22.1. Roles

- Executive sponsor: priorities, resources, risk decisions.
- Program/Adoption Owner: manages roadmap, dependencies, and reporting.
- Incident Management Owner: policy and operating model.
- Service Owners: adoption within services.
- Platform/Tool Owners: tooling/observability.
- Training/Learning Owner: competency/training.
- Security/Data/Privacy: control reviews.
- Metrics/Data Owner: baselines and scorecards.
- Independent verifier: verifies acceptance by risk.

### 22.2. Reference RACI

| Activity | Sponsor | Adoption Owner | Incident Mgmt Owner | Service/Platform Owner | Training/Metrics | Verifier |
| --- | --- | --- | --- | --- | --- | --- |
| Approve scope/target | A | R | C | C | C | I |
| Conduct assessment | I | A/R | R | R | C | C |
| Prioritize gaps | A | R | R | C | C | C |
| Update policy/templates | I | C | A/R | C | C | C |
| Service adoption | I | C | C | A/R | C | C |
| Training/competency | I | C | C | C | A/R | C |
| Verify outcomes | I | C | C | C | C | A/R |
| Accept residual risk | A per authority | R | C | C | C | I |

Every decision needs one accountable owner according to actual authority. This table is an example and does not replace policy.

### 22.3. Cadence

- Weekly: critical/high actions and blockers.
- Monthly: adoption coverage, pilot outcomes, and dependencies.
- Quarterly: risk, maturity profile, budget, and roadmap refresh.
- After major incident/exercise: targeted reassessment.
- On architecture/policy change: impact assessment.

Select cadence based on risk and rate of change.

## 23. Measuring Adoption and Effectiveness

### 23.1. Adoption Metrics

- Critical services with owner/backup.
- Critical runbooks reviewed and walkthrough-tested.
- Major incidents with IC/role coverage.
- Incident records with timeline/impact/decision evidence.
- Postmortem actions with owners/acceptance criteria.
- Role competency assessment coverage.
- Exercise findings closed/verified.
- Alerts with owners and runbook links.

### 23.2. Outcome Metrics

- Time to detect/declare/mitigate/verified recovery.
- Customer-impact minutes.
- Critical journey success.
- Recurrence by failure family.
- Reopened rate.
- Data/security impact.
- Recovery verification quality.
- On-call alert load/fatigue.
- Action effectiveness.

### 23.3. Metric Guardrails

- Do not use low incident count as the sole measure of success.
- Do not reward/penalize based on MTTR alone.
- Do not treat training attendance as competency.
- Do not treat an action marked Done as risk reduced.
- Do not let aggregates mask customer segments.
- State denominators, sample sizes, definitions, and missing data.

### 23.4. Leading and Lagging Indicators

Leading: owner coverage, runbook validation, alert coverage, exercise performance, action verification. Lagging: incident impact, recurrence, recovery duration, customer reports. Combine both groups so you do not have to wait for an incident to discover weak controls.

## 24. Managing Dependencies, Risks, and Change

### 24.1. Dependencies

The roadmap may depend on:
- Service catalog.
- Identity/access.
- Observability platform.
- Incident tool.
- Chat/paging integration.
- Security approvals.
- Vendor contracts.
- Staffing/rotation.
- Training environment.
- Data quality.

### 24.2. Risk Register

Record:
- Risk.
- Affected scope.
- Likelihood/impact.
- Existing controls.
- Mitigation.
- Owner.
- Due date.
- Residual risk.
- Escalation/acceptance authority.

### 24.3. Change Impact

Every policy/tool/runbook change must identify:
- Affected services/roles.
- Training/communication.
- Access/permissions.
- Integration compatibility.
- Rollback.
- Effective date.
- Verification.
- Superseded artifacts.

### 24.4. Avoid Change Overload

Do not roll out multiple major changes to on-call teams simultaneously without sequencing, training, and support. Schedule according to release windows and capacity.

## 25. Sample Assessment Scorecard

```yaml
assessment:
  id: "IM-ASSESS-2026-01"
  scope:
    services:
      - "<critical-service>"
      - "<shared-platform>"
    regions:
      - "<region>"
    period: "<start/end>"
  methods:
    - document_review
    - incident_sampling
    - stakeholder_interviews
    - task_walkthrough
    - tabletop
    - metrics_review
  domains:
    governance:
      maturity: "LEVEL_2"
      confidence: "MEDIUM"
      evidence:
        - "<policy-reference>"
        - "<incident-sample>"
      gaps:
        - "<gap-id>"
    detection:
      maturity: "LEVEL_3"
      confidence: "HIGH"
      evidence:
        - "<dashboard-reference>"
        - "<alert-test>"
      gaps: []
    incident_command:
      maturity: "LEVEL_2"
      confidence: "MEDIUM"
      evidence:
        - "<exercise-reference>"
      gaps:
        - "<gap-id>"
    recovery:
      maturity: "LEVEL_1"
      confidence: "LOW"
      evidence:
        - "<record-sample>"
      gaps:
        - "<gap-id>"
  critical_risks:
    - id: "<risk-id>"
      description: "<risk>"
      owner: "<role>"
      containment: "<action>"
  limitations:
    - "<sample-size/data-gap>"
  assessor: "<role>"
  reviewed_at: "<timestamp>"
```

Maturity values are examples. Record evidence and confidence; do not use average scores in place of a critical risk review.

## 26. Sample Prioritized Gap Register

```yaml
gap:
  id: "GAP-IM-014"
  domain: "recovery"
  title: "Recovery is not consistently verified by customer journey"
  current_state: "Some records use component health as recovery evidence"
  expected_state: "Critical journeys and affected segments are verified"
  evidence:
    - "<incident-reference>"
    - "<tabletop-reference>"
  scope:
    services:
      - "<service>"
    roles:
      - "incident-commander"
      - "service-owner"
  risk:
    likelihood: "MEDIUM"
    impact: "HIGH"
    blast_radius: "MULTI_REGION"
    priority: "HIGH"
  intervention:
    type:
      - "runbook"
      - "observability"
      - "training"
    owner: "<service-owner>"
    sponsor: "<sponsor>"
    due_date: "<date>"
    acceptance_criteria:
      - "Recovery checklist approved"
      - "Synthetic coverage validated"
      - "Exercise demonstrates correct closure decision"
  verification:
    method: "walkthrough_and_tabletop"
    verifier: "<independent-role>"
    status: "PLANNED"
  residual_risk: "<description>"
```

## 27. Sample Adoption Roadmap

```yaml
roadmap:
  id: "IM-ADOPTION-2026"
  sponsor: "<executive-sponsor>"
  owner: "<adoption-owner>"
  target_state: "Consistent, evidence-led incident response for critical services"
  phases:
    - name: "Contain critical gaps"
      objective: "Remove immediate authority, ownership and recovery hazards"
      initiatives:
        - id: "INIT-01"
          action: "Confirm critical service owners and backup escalation"
          owner: "<service-management-owner>"
          due: "<date>"
          dependencies: []
          acceptance: "All in-scope critical services have verified primary and backup"
    - name: "Establish baseline"
      objective: "Assess process, tooling, competency and metrics"
      initiatives:
        - id: "INIT-02"
          action: "Complete evidence-based assessment and baseline scorecard"
          owner: "<assessment-owner>"
          due: "<date>"
          dependencies:
            - "INIT-01"
          acceptance: "Findings include evidence, confidence, scope and prioritized gaps"
    - name: "Standardize core process"
      objective: "Make command, communication and recovery repeatable"
      initiatives:
        - id: "INIT-03"
          action: "Approve incident operating model and role-based training"
          owner: "<incident-management-owner>"
          due: "<date>"
          dependencies:
            - "INIT-02"
          acceptance: "Pilot exercise meets defined role and recovery criteria"
    - name: "Integrate and expand"
      objective: "Extend controls and tooling across service archetypes"
      initiatives:
        - id: "INIT-04"
          action: "Integrate alert, incident, communication and audit workflows"
          owner: "<platform-owner>"
          due: "<date>"
          dependencies:
            - "INIT-03"
          acceptance: "End-to-end workflow tested with access and failure controls"
    - name: "Measure and optimize"
      objective: "Verify adoption and reduce systemic risk"
      initiatives:
        - id: "INIT-05"
          action: "Review outcomes, exercises and recurrence trends"
          owner: "<program-owner>"
          due: "<date>"
          dependencies:
            - "INIT-04"
          acceptance: "Outcome review approved and roadmap reprioritized"
  review_cadence: "<cadence>"
  residual_risks:
    - "<risk-reference>"
```

## 28. End-to-End Scenario: Organization Has Tools but Inconsistent Response

**Simulated** scenario: An organization has paging, chat, dashboards, and an incident tool. However, some major incidents lack a clear IC, service owner lookup takes time, SITREPs lack scope, recovery relies on component health, and postmortem actions are frequently overdue.

### 28.1. Collecting Evidence

- Review incidents across multiple severities and services.
- Perform walkthroughs from alert to incident creation.
- Interview on-call engineers, ICs, Support, and Service Owners.
- Inspect the service catalog and dependency map.
- Run tabletop exercises for alert storms and partial recovery.
- Audit action status and verification.
- Review alert routing and access.

### 28.2. Illustrative Findings

| Domain | Finding | Confidence |
| --- | --- | --- |
| Ownership | Backup owners missing on several shared services | High |
| Command | IC assignment depends on whoever is present | Medium |
| Communication | SITREP template does not require unknowns/next update | High |
| Recovery | Some records use component health as evidence | High |
| Learning | Actions marked Done lack a verifier | Medium |
| Tooling | Service map is not linked from incident records | High |

### 28.3. Selected Roadmap

- Immediate: confirm primary/backup owners for critical dependencies; update contacts.
- Next: standardize IC role/assignment and SITREPs.
- Next: fix recovery criteria and link the service map.
- Next: update the action workflow to include verification.
- Post-pilot: expand tabletops and metrics by service archetype.

### 28.4. Verifying Results

Re-run the same scenario and compare:
- Time to identify owner.
- Role coverage.
- SITREP completeness.
- Hypothesis/evidence quality.
- Recovery verification.
- Action ownership.
- Participant feedback.

Do not declare adoption successful merely because the tool has been configured.

## 29. Counter-Scenario: High Maturity Score While Critical Risk Remains

A team achieves Level 4 in process documentation and metrics. However, a shared identity dependency lacks a tested fallback and its backup owner is undefined.

### 29.1. Why Scores Are Not Enough

Maturity describes capability per domain. It does not automatically offset a critical risk. A weakness with a large blast radius must be prioritized even when average scores are high.

### 29.2. How to Address It

- Log a separate risk/gap item.
- Identify the dependency owner and sponsor.
- Test fallback/failover safety.
- Establish temporary containment.
- Define an exercise and acceptance criteria.
- Record residual risk and the accepting authority.

## 30. Counter-Scenario: Team Self-Assesses Higher Than Evidence Supports

Self-assessment indicates all roles are ready. A tabletop shows participants do not know who approves rollback and cannot locate the runbook.

### 30.1. Addressing the Discrepancy

- Do not dismiss participants.
- Check whether self-assessment questions were ambiguous.
- Verify runbook links/access.
- Verify the authority matrix.
- Conduct an independent task walkthrough.
- Distinguish knowledge gaps from process/tool constraints.
- Update assessment confidence.

### 30.2. Lesson

Self-assessment is useful for surfacing perceptions and confidence, but must be triangulated with observed behavior and records.

## 31. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Better Practice |
| --- | --- | --- |
| Reading policy only | Misses actual operational behavior | Combine records, interviews, and exercises. |
| Interviewing leadership only | Lacks on-call/support perspective | Sample across roles and shifts. |
| Assessing only one service | Misses shared dependencies/systemic gaps | Select service archetypes and cross-team dependencies. |
| Single org-wide maturity score | Masks critical domain weaknesses | Report profiles by domain and risk. |
| Ranking teams | Reduces psychological safety | Use assessments to allocate support. |
| Checking attendance only | Does not show actual capability | Conduct scenario/behavior assessments. |
| Inventorying tools only | Fails to test workflows/access | Run task walkthroughs and failure tests. |
| Buying tools before clarifying gaps | Increases fragmentation | Define process/data/ownership first. |
| Setting one target for all services | Misaligned with criticality | Segment by risk and service archetype. |
| Roadmap with only long-term projects | Critical hazards persist | Include an immediate containment phase. |
| No sponsor | Cross-team actions stall | Assign accountable sponsors/owners. |
| Closing initiatives at deployment | Adoption/outcomes remain unverified | Require acceptance criteria, verifiers, and follow-up. |
| Using a single count metric | Gaming/false conclusions | Use balanced metrics and denominators. |
| Omitting limitations | Report creates false certainty | Document confidence, samples, and unknowns. |
| Not updating the roadmap | Plan becomes stale | Review after incidents, exercises, and changes. |

## 32. Assessment and Roadmap Checklist

**Scope and evidence:**

- [ ] Scoped by service, journey, region, team, and dependency.
- [ ] Criticality and risk context documented.
- [ ] Evidence collected from policies, records, tools, interviews, and exercises.
- [ ] Incident sample is diverse.
- [ ] Findings include confidence and limitations.
- [ ] Access/privacy are controlled.

**Process and tooling:**

- [ ] Governance/authority/severity/escalation.
- [ ] Detection/observability/alert quality.
- [ ] Declaration/triage/command.
- [ ] Investigation/mitigation/recovery.
- [ ] Communication/handoff.
- [ ] Postmortem/problem/prevention.
- [ ] Incident tooling/integration/audit.
- [ ] Service catalog/dependency ownership.

**People and capacity:**

- [ ] Role competency matrix.
- [ ] Exercises/task walkthroughs.
- [ ] On-call primary/backup.
- [ ] After-hours/specialist coverage.
- [ ] Workload/fatigue.
- [ ] Training and refresher needs.
- [ ] Authority/tool access.

**Roadmap:**

- [ ] Gaps prioritized by risk.
- [ ] Critical containment has owners.
- [ ] Target state is measurable.
- [ ] Pilot has a charter and exit criteria.
- [ ] Initiatives have sponsors/owners/dependencies.
- [ ] Acceptance criteria and verifiers defined.
- [ ] Baseline/adoption/outcome metrics defined.
- [ ] Governance cadence and residual risk defined.
- [ ] Roadmap has update triggers.

## 33. Practice Exercises and Suggested Answers

### Exercise A — Designing Assessment Scope

An organization has 20 services, 3 shared platforms, and multiple support teams. There is only time to assess a subset of services in the first phase.

**Task:** Choose a sample and justify it.

*Suggested Answer:* Select by criticality, shared dependencies, incident history, architecture archetype, and owner readiness. For example, pick one critical customer journey, one stateful/data service, and one shared platform. Document out-of-scope items and limitations.

### Exercise B — Triangulating Evidence

Policy states every major incident has an IC. Incident records show the IC field is missing; interviews indicate teams usually coordinate in chat.

**Task:** Write the finding and next evidence needed.

*Suggested Answer:* Document the policy expectation, record sample, interview evidence, and unknowns. Observe a tabletop/bridge workflow; check incident tool fields/role assignment. Do not conclude teams are non-compliant before understanding tooling/process constraints.

### Exercise C — Maturity Profile

Detection is Level 4, command is Level 2, recovery is Level 1, and postmortem is Level 3.

**Task:** Should you report an average of Level 2.5?

*Suggested Answer:* A descriptive average can be calculated if needed, but should not be used as a conclusion. Report the domain-level profile and prioritize the recovery gap if critical risk is high.

### Exercise D — Competency Assessment

An IC self-assesses at Level 4, but a tabletop shows role assignment and handoff are unclear.

**Task:** Design a follow-up assessment.

*Suggested Answer:* Run a scenario with role rotation, injecting a severity escalation and shift handoff. Observer checklist measures roles, authority, decision log, incoming acknowledgement, and situation summary.

### Exercise E — Choosing the Right Intervention

On-call engineers do not roll back because they neither know the command nor have approval.

**Task:** Select the intervention.

*Suggested Answer:* Separate skill from authority. Update runbooks/preconditions, clarify approvals/backups, provide sandbox practice, guardrails, and exercises. Do not merely run a training course.

### Exercise F — Prioritizing the Roadmap

Three gaps exist: missing backup owner for identity, dashboards not segmented by tenant, and postmortem template missing a "what went well" field.

**Task:** Prioritize them.

*Suggested Answer:* Evaluate blast radius and service criticality; the missing backup owner for shared identity may require immediate action. Tenant observability may be High if it affects recovery/customer impact. The template improvement is lower priority by risk if it does not mask critical gaps.

### Exercise G — Defining Pilot Exit Criteria

A pilot has configured the incident tool and completed training.

**Task:** List the evidence required before scaling.

*Suggested Answer:* End-to-end exercise, role/authority clarity, runbook walkthrough, recovery verification, audit/access checks, metric definitions, findings/owners, and acceptance criteria. Tool deployment and attendance alone are insufficient.

### Exercise H — Assessment Workshop Drill

Divide into Sponsor, Assessment Lead, IC, On-call, Service Owner, Platform Owner, Support, Training Owner, Metrics Owner, and Observer. The facilitator provides:
1. Severity policy exists, but teams interpret it differently.
2. Alerts generate many duplicates.
3. Service catalog lacks backup owners.
4. Incident records lack impact start times.
5. Recovery is verified using a component dashboard.
6. One team has low MTTR but high reopen rates.
7. Runbook links are outdated.
8. ChatOps bot has admin permissions.
9. Tabletops lack a Scribe.
10. Postmortem actions are overdue.
11. On-call coverage is weak on weekends.
12. Maturity self-assessment is higher than exercise results.

The team must produce scope, evidence register, maturity profile, gap register, risk priorities, target state, pilot charter, and staged roadmap.

**Evaluation Criteria:** Scope has risk rationale; evidence is triangulated; maturity is domain-based; critical risks are not masked by averages; interventions match gaps; owners/sponsors are clear; acceptance/verification and roadmap dependencies are realistic.

### Exercise I — Writing an Executive Assessment Summary

From Exercise H results, write a brief report covering:
- Scope and methodology.
- Three evidence-backed strengths.
- Three critical gaps.
- Risk/impact.
- Immediate containment.
- Roadmap priorities.
- Decisions needed from the sponsor.
- Limitations/unknowns.

*Suggested Answer:* Avoid team rankings and a single overall maturity score. Include evidence, confidence, scope, and action owners.

## 34. Review Questions

1. Why is a current-state assessment necessary before building a roadmap?
2. Which scope dimensions should be considered?
3. Why must shared dependencies be assessed?
4. Which domains are included in an end-to-end assessment framework?
5. What is evidence triangulation?
6. Why are policies and interviews alone insufficient?
7. How do you conduct a task walkthrough safely?
8. Which decision rights should a governance assessment examine?
9. How does a detection assessment evaluate alert quality and journey coverage?
10. How do you evaluate declaration/severity consistency?
11. What should an Incident Command assessment observe?
12. What evidence is required for a recovery assessment?
13. How should a tooling review check authentication, permissions, and auditing?
14. How does a competency matrix differ from attendance records?
15. How do capacity and coverage affect incident response?
16. What are the limitations of a maturity rubric?
17. Why should maturity scores not be used to rank teams?
18. Which fields does a good gap statement require?
19. How do you distinguish a skill gap from an authority or tooling gap?
20. How are gaps prioritized by risk?
21. How should a target state be made measurable?
22. What types of initiatives should roadmap phases contain?
23. What criteria are used to select a pilot?
24. How do adoption metrics differ from outcome metrics?
25. When should the assessment and roadmap be refreshed?

**Expected Outcome:** Learners can **assess current processes, tools, and team capabilities** by defining risk-based scope, collecting and triangulating evidence, evaluating each domain of the incident lifecycle, checking competency/capacity, and describing maturity based on evidence. Results are translated into a gap register, target state, and phased roadmap with sponsors, owners, dependencies, acceptance criteria, and outcome metrics. Organizations can start with critical controls, run pilots, scale by service archetype, and continuously update based on incidents, exercises, and operational evidence.
