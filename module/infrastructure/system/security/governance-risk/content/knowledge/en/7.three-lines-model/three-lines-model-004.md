# Third line in internal audit

In the Three Lines Model, the **third line** is the internal audit function. This function provides independent and objective assurance on the adequacy and effectiveness of governance, risk management, and controls. Through methodical, evidence-based evaluation, internal audit helps the governing body and executive management understand whether objectives, policies, and control measures are operating as intended.

Internal audit plays a distinct role in information security risk governance. Operating teams and specialist functions may track risks, design controls, monitor alerts, and remediate issues daily. Nevertheless, the organization still needs an independent perspective to evaluate how those responsibilities are fulfilled. The third line provides this perspective by examining both design and operating effectiveness, identifying gaps, and reporting findings to the proper authority.

In the **SECURITY_GOVERNANCE_RISK** module, this topic connects the delineation of responsibilities with risk assessment, treatment selection, and residual risk tracking. Audit reports, test evidence, and remediation tracking results help leadership make decisions and demonstrate that governance mechanisms are being overseen.

## 1. What is the third line?

The third line is the internal audit function within the Three Lines Model. It independently evaluates how the organization governs and handles risk, providing evidence-based opinions on the effectiveness of processes and controls. Its goal is to support the governing body in fulfilling oversight responsibilities and help executive management improve operations.

Internal audit is neither the department that operates daily controls nor the party deciding risk acceptance on leadership's behalf. The third line examines whether those with management accountability have appropriately identified risks, designed measures, executed controls, and resolved issues.

For example, the infrastructure team is responsible for provisioning, modifying, and revoking system administrative access. The information security department may issue standards and monitor compliance. Internal audit independently assesses whether access is approved under proper authority, granted based on job need, periodically reviewed, promptly revoked, and supported by complete evidence.

### Purpose of the third line

The third line establishes a systematic assurance mechanism to answer questions such as:

- Does the governance structure clearly distinguish risk owners, control operators, and monitors?
- Are risk identification, analysis, and treatment processes aligned with approved objectives and risk appetite?
- Are critical controls properly designed and consistently operated?
- Are residual risks, exceptions, and overdue items reported to the right level?
- Is the information leadership uses for decision-making complete, accurate, and timely?
- Do corrective actions address root causes and get verified with evidence?

Audit results help the organization see gaps between stated requirements and operational reality. The value of the third line lies in evaluation quality, honest reporting, and the usefulness of findings for governance decisions.

## 2. Position of the third line in the Three Lines Model

The Three Lines Model delineates governance and risk management roles. The first line directly owns and manages operational risk. The second line provides expertise, support, monitoring, and challenge on risk management. The third line provides independent assurance on governance, risk management, and controls.

| Line | Core responsibility | Example in information security |
|---|---|---|
| Line 1 – Operations and business | Own risks arising in operations; design and operate controls | System administration team provisions access, patches, backs up, handles alerts, and logs changes |
| Line 2 – Specialist and oversight functions | Support, set methodologies, track, challenge, and monitor risk | Information security department issues standards, monitors compliance, and aggregates risks |
| Line 3 – Internal audit | Independently evaluate and report on effectiveness of governance, risk management, and controls | Audit independently tests access management, vulnerability handling, and incident monitoring |

The three lines coordinate and exchange information, yet accountability for managing risk remains with executive management and operational units. The third line evaluates how they fulfill that accountability. The model also does not require every organization to have three separate departments; what is necessary is that roles and assurance mechanisms are defined appropriately for size, complexity, and risk.

```mermaid
flowchart TD
    B[Board of Directors / Governing Body]
    B --> M[Executive Management]
    M --> L[Line 1: Own risk and operate controls]
    M --> R[Line 2: Risk management and information security]
    B --> I[Line 3: Internal Audit]
    L <--> R
    R --> M
    I --> B
```

The diagram depicts high-level relationships. Internal audit needs a functional reporting channel to the appropriate governing body to maintain independence. Executive management still provides administrative support and day-to-day operational coordination under approved arrangements.

## 3. Independence and objectivity of internal audit

To provide reliable assurance, internal audit requires organizational independence and individual objectivity in every engagement. Organizational independence establishes the standing and reporting lines that allow the audit function to perform its work without inappropriate interference. Objectivity is an unbiased mental attitude, grounded in evidence and free from interests or preconceptions swaying conclusions.

### Organizational independence

An appropriate arrangement typically includes:

- **Internal audit charter:** defines purpose, authority, responsibility, scope of work, organizational positioning, and access rights.
- **Functional reporting to the governing body:** the head of internal audit can communicate directly with the board or audit committee regarding plans, resources, results, and material issues.
- **Access rights:** audit can access records, systems, personnel, and assets necessary within engagement scope, in accordance with security and legal rules.
- **Appropriate resources:** adequate budget, staffing, professional competence, and tools to execute the approved plan.
- **Protection of scope and conclusions:** scope restrictions, reporting delays, or changes to conclusions require justification and must be addressed through governance mechanisms.
- **Governing body oversight:** reviewing the charter, audit plan, resources, effectiveness, and constraints affecting independence.

In many organizations, the head of internal audit may report administratively to the CEO for day-to-day matters while reporting functionally to the board or audit committee. Specific arrangements depend on organizational structure, but the functional channel must be strong enough for audit to raise material findings without obstruction from audited units.

### Objectivity in each audit engagement

Auditors must identify and disclose conflicts of interest. Someone who directly designed or operated a control should not be the sole person providing independent assurance on that control. If previously involved in related advisory or operational work, the lead must assess self-review threats and apply safeguards, such as assigning another auditor or requiring an independent review.

Objectivity also requires auditors to:

- Define evaluation criteria before drawing conclusions.
- Collect relevant, sufficient, and verifiable evidence.
- Consider both supporting information and information that may refute initial hypotheses.
- Discuss facts with the audited unit to verify accuracy.
- Distinguish facts, root causes, impacts, and professional judgment.
- Document scope or evidence limitations that may affect conclusions.

Independence does not mean working in isolation. Internal audit must engage with executive management and operating units to understand processes, verify facts, and discuss recommendations. What must be protected is the right to form professional conclusions based on evidence.

## 4. Assurance scope of the third line

Internal audit can evaluate many aspects of governance, risk management, and controls. Scope should be based on risk, organizational objectives, regulatory requirements, prior audit results, and changes in the operating environment.

In information security, commonly examined topics include:

- **Governance:** strategy, policies, roles, approval authority, reporting, and leadership oversight.
- **Risk governance:** assessment methodologies, risk registers, risk appetite, treatment decisions, and residual risk acceptance.
- **Asset and data management:** inventory, classification, ownership, retention, sharing, and data disposal.
- **Identity and access:** account lifecycle, authentication, privileged access, segregation of duties, and access reviews.
- **Infrastructure and application protection:** configuration, patching, vulnerability management, change management, software development, and network protection.
- **Monitoring and response:** logging, alerting, detection, investigation, incident handling, and communications.
- **Continuity and recovery:** BIA, RTO/RPO, backups, recovery plans, and exercises.
- **Vendors and supply chain:** due diligence, security clauses, service monitoring, right-to-audit, and exit plans.
- **Compliance and privacy:** adherence to legal, contractual, and internal policy requirements.

Internal audit may test control design, sample transactions or configurations, observe processes, interview operators, and analyze data. Scope must specify systems, units, time periods, risk types, and evaluation criteria.

### Assurance and advisory

Internal audit may provide two categories of services:

| Service | Objective | Boundary of responsibility |
|---|---|---|
| Assurance | Provide an independent opinion on governance, risk, or controls based on criteria and evidence | Audit is accountable for methodology and conclusions; executive management remains accountable for risk management |
| Advisory | Provide perspective, analysis, or recommendations to improve processes and controls | Audit does not assume decision authority, final design, or operations on behalf of executive management |

For example, internal audit may advise on risks to consider when the organization builds an access management process. However, system owners and executive management must decide on the design, approve it, and operate the process. If audit assumes management responsibility for that process, its ability to evaluate it independently later will be impaired.

## 5. Risk-based audit planning

Audit resources are always finite, so planning must focus on areas with the greatest potential impact on organizational objectives. A **risk-based audit plan** is built from understanding strategy, objectives, material risks, and the maturity of the control system.

Inputs may include:

- Business strategy and information security strategy.
- Risk registers, risk appetite, and threshold-breaching risks.
- Major changes in systems, data, vendors, and operating models.
- Incidents, losses, complaints, and indicators of fraud.
- Prior audit results, self-assessments, and second-line reviews.
- Legal, contractual, and customer commitment requirements.
- Criticality of assets and processes to operations.

When ranking audit topics, likelihood, impact, rate of change, control coverage, time since last audit, and governing body attention can be considered. Scoring aids comparison but does not replace professional judgment. A topic carrying regulatory mandates or breaching risk thresholds may require auditing even if its aggregate score is not high.

The plan must state objectives, planned scope, timing, resources, and prioritization rationale. The plan is submitted for approval by the authorized body and updated when risks change materially. Internal audit must communicate the impact of resource shortages or scope changes on its ability to provide assurance.

## 6. Executing an internal audit

A methodical audit typically proceeds from objective setting to remediation tracking. The sequence can be adapted to audit scale and type.

### Define objectives, scope, and criteria

Before testing, the audit team determines the questions to answer, systems and time periods under review, stakeholders, key risks, and evaluation criteria. Criteria may come from internal policies, technical standards, contracts, laws and regulations, or approved procedures.

For example, the objective of a privileged account management audit might be to assess whether account provisioning, usage, monitoring, and revocation are managed according to policy and approved risk levels. Scope might cover critical systems over a defined period.

### Understand processes and identify risks

Auditors learn workflows, roles, systems, approval points, and controls. Process diagrams, interviews, observation, data analysis, and document reviews can be used. Understanding the process helps pinpoint where controls may fail or be bypassed.

### Collect and evaluate evidence

Evidence may include:

- Account lists and access permissions at the time of audit.
- Access requests, approvals, and change records.
- Sign-in logs, privileged account usage, and alerts.
- Periodic access review minutes and account revocation evidence.
- Authentication configurations, password management, and credential storage.
- Exception records, risk approvals, and remediation plans.

Auditors may sample items, test entire populations where appropriate, reconcile multiple sources, or re-perform a control step. Evidence must be evaluated for authenticity, completeness, accuracy, timeliness, and origin. Isolated screenshots may be insufficient if the system, timestamp, performer, and scope cannot be verified.

### Formulate findings

A clear audit finding typically includes:

1. **Criteria:** the requirement or standard used for evaluation.
2. **Condition:** what the auditor observed or verified.
3. **Cause:** the reason for the gap, if identified.
4. **Impact or risk:** potential consequences for organizational objectives.
5. **Recommendation or action:** appropriate treatment to reduce risk and address root cause.

For example: policy requires quarterly privileged account reviews, yet record inspection shows several critical systems lack review evidence for the past two quarters. The cause may be unassigned ownership and lack of centralized reporting. The risk is that inappropriate access persists long-term, enabling unauthorized access or privilege abuse. Actions must specify owners, review scope, deadline, and completion evidence.

### Discuss, report, and follow up

Before issuing the report, audit discusses facts with the audited unit to verify accuracy and understand context. Management responds with root causes, planned actions, owners, and deadlines. Internal audit evaluates the adequacy of management responses and documents differing views if unresolved.

The report must state objectives, scope, methodology, conclusions, findings, priority levels, limitations, and management actions. Post-issuance, audit tracks progress and verifies remediation evidence per defined methodology. An issue should only be closed once actions are implemented and risk is addressed to an appropriate level; a mere assertion of completion may be insufficient.

## 7. Reporting findings and escalating issues

Internal audit must communicate findings in a way that helps recipients grasp severity and decide on action. A useful report does not just list defects; it shows root causes, scope, impact, accountability, and residual risk levels.

Each finding should include:

- Brief description and reference ID for tracking.
- Criteria and supporting evidence.
- Impact scope and severity rating.
- Verified root cause or hypothesis needing further investigation.
- Risk to objectives, assets, or obligations.
- Management action, owner, and deadline.
- Tracking status and verification evidence.

High-severity issues, signs of violation, or items with major potential impact must be reported promptly via escalation mechanisms. If executive management accepts a risk level that internal audit considers potentially beyond appetite or acceptance thresholds, the head of internal audit must raise it with the appropriate governing body. The governing body is responsible for reviewing and deciding on action within its authority.

Internal audit does not decide risk acceptance on executive management's behalf. Audit's role is to clearly state the basis, assessment, and potential consequences, and to report when management decisions do not align with organizationally approved risk levels.

## 8. Coordinating with the first line, second line, and other assurance providers

Internal audit must understand the work of other functions to avoid duplication and spot assurance gaps. The second line may conduct compliance monitoring, risk assessments, configuration checks, or indicator tracking. Operating units may perform control self-assessments. External independent parties may conduct audits or assessments under contract.

Internal audit may consider the work of others when it evaluates whether:

- the work's objectives and scope align with the assurance question;
- performers possess adequate competence and objectivity;
- methodologies, criteria, and test samples are appropriate;
- evidence is traceable, complete, and reliable;
- limitations or conflicts of interest affect results;
- the work was performed within a timeframe relevant to the current assessment.

Coordination can support **assurance mapping**, showing which topics have been tested, who performed testing, coverage levels, and remaining gaps. However, internal audit must independently assess whether it can rely on that work and remains responsible for its own conclusions. Using second-line results does not turn the second line into internal audit, nor does it automatically replace independent assurance.

External audit providers, regulators, or certification bodies may supply supplemental assessments. They have their own scopes, objectives, and responsibilities. Internal audit must understand the limitations of each report before using it as input for an overall evaluation.

## 9. Tracking remediation actions and residual risk

Audit findings only drive improvement when addressed. Each action requires an owner, deadline, resources, completion criteria, and evidence. Actions should target root causes rather than merely fixing symptoms observed in the test sample.

For example, if dormant accounts persist because the offboarding workflow is out of sync, deleting only the accounts found during the audit does not fix the root cause. HR workflows must be linked with identity management, revocation timing defined, automation applied where appropriate, and similar accounts checked across a broader scope.

When management proposes not implementing a recommendation or accepting residual risk, the rationale, impact assessment, and authorized approver must be recorded. Internal audit reviews the appropriateness of the decision, tracks conditions, and reports if risk breaches thresholds or deadlines are extended. Audit does not own remediation actions; execution accountability remains with executive management and relevant units.

A finding tracking system should have clear statuses such as newly issued, action agreed, in progress, pending verification, closed, or overdue. Repeat findings, overdue actions, and common root causes should be aggregated so leadership can recognize systemic issues.

## 10. Example: internal audit evaluating privileged access management

Suppose an organization operates multiple systems storing customer data and processing transactions. Administrative accounts can alter configurations, access data, and create major impact if misused.

**Context and audit objective:** internal audit includes privileged access management in its risk-based plan. The objective is to assess whether provisioning, use, monitoring, review, and revocation of access align with policy and risk appetite.

**Responsibility demarcation:** the first line manages accounts and executes provisioning; the second line sets standards, monitors compliance, and aggregates issues; the third line independently evaluates the design and effectiveness of those activities.

**Audit procedures:** the audit team pulls account lists from critical systems, reconciles them with HR and vendor rosters, samples access requests, inspects approvals, reviews usage logs, checks periodic review evidence, and verifies that separated staff and expired vendor accounts have been revoked.

**Findings:** several shared accounts were not tied to specific individuals; some privileged rights lacked approval evidence; reviews did not cover all systems. Audit identified root causes tied to inaccurate account inventories, missing system owners on certain systems, and inconsistent provisioning processes.

**Conclusions and actions:** audit reported risks of poor activity traceability, potential lingering excessive privileges, and increased likelihood of privilege abuse. Management agreed to establish an account inventory, assign owners, eliminate shared accounts where feasible, enforce strong authentication, and institute periodic reviews. Each action has an assigned owner and deadline.

**Follow-up:** internal audit inspects evidence after the deadline, re-samples items, and verifies system scope coverage. If high-risk exceptions or overdue actions remain, the issue is escalated to the proper authority.

In this example, internal audit does not provision access, operate privileged access management tools, or approve risks on behalf of owners. The third line's value lies in delivering an independent conclusion on access management effectiveness and verifying remediation.

## 11. Measuring internal audit effectiveness

To evaluate the third line, the governing body must examine both work quality and contribution to governance improvement. The number of audits or findings alone does not prove effectiveness.

Indicators that may be used:

| Indicator | Meaning | Interpretation notes |
|---|---|---|
| Risk-based audit plan completion rate | Execution level of the approved plan | Must account for reprioritization due to emerging risks |
| Percentage of audits with approved scope and objectives | Clarity of engagement mandate | Does not replace assessing methodology and evidence quality |
| Report issuance turnaround after fieldwork | Speed of communicating results | Must balance speed with accuracy and fact verification |
| Overdue remediation action rate | Management's timeliness in resolving findings | Primarily an executive management responsibility; audit tracks and reports |
| Percentage of actions verified with evidence | Reliability of finding closure | Must assess quality and scope of re-testing |
| Repeat or recurring findings | Sign that root causes were not resolved | Must analyze severity and context |
| Critical risk coverage | Extent to which key risks are examined by audit | Must document unaudited risks and rationale |
| Audit quality assessment | Adequacy of methodology, competence, and standards conformance | Combine internal reviews and appropriate external assessments |

Indicators require definitions, data sources, frequency, owners, and usage guidelines. For instance, a high plan completion rate that ignores a newly emerged risk may not reflect effective auditing. Plans should be adjusted when risks shift, and material changes must be reported and approved under proper authority.

Quality must also be assessed via objectivity, evidence reliability, ability to uncover root causes, report clarity, and usefulness of information to the governing body. Audited unit feedback can inform collaboration quality, but should not be the sole determinant of quality or independence.

## 12. Common misconceptions

- **"The third line is responsible for managing all risks."** Executive management and operating units still own risk; internal audit independently evaluates how they fulfill their responsibilities.
- **"Internal audit must check every activity every year."** Scope and frequency must be based on risk, resources, and applicable requirements; absolute assurance across every activity is not possible.
- **"Having an audit report means the risk is resolved."** Reports state findings and evaluations; management must execute actions and supply remediation evidence.
- **"Internal audit can design and operate controls and then self-certify."** Assuming management responsibility creates self-review threats and impairs independence.
- **"The third line does not need to coordinate with the second line."** Coordinating and relying appropriately on other functions' work reduces duplication and identifies gaps, provided audit independently evaluates reliability.
- **"All findings must carry the same priority."** Priority must reflect impact, likelihood, scope, and residual risk.
- **"Closing a finding only requires management confirming it is done."** Appropriate evidence and risk-proportionate verification are required before concluding an issue is resolved.

## 13. How to build and maintain a third-line function

An organization can build or improve its internal audit activity following this sequence:

1. **Establish a charter:** define internal audit's purpose, authority, responsibilities, scope, and reporting mechanisms.
2. **Protect independence:** establish functional reporting to the governing body, access rights, resources, and conflict-of-interest handling.
3. **Understand objectives and risks:** stay current on strategy, assets, risk appetite, changes, and incidents.
4. **Build a risk-based plan:** identify priority topics, objectives, scope, timing, and resources.
5. **Execute methodically:** gather evidence, test against criteria, evaluate findings, and verify facts.
6. **Report clearly:** present conclusions, impact, root causes, priorities, and management responses.
7. **Track remediation:** verify actions, report overdue items, and escalate threshold-breaching risks.
8. **Assess quality and improve:** develop auditor competence, review methodologies, and adapt plans to change.

The third line delivers value when it maintains independence, understands risks accurately, and reaches evidence-backed conclusions. When internal audit reports candidly, tracks remediation, and coordinates appropriately with other functions, the governing body gains stronger oversight basis, executive management sees where to improve, and the organization can govern information security risk responsibly.
