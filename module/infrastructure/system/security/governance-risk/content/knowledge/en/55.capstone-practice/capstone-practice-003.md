# Building a Risk Register

## Lesson Objectives

After completing this lesson, learners can:

- Explain the purpose and role of a risk register in information security risk governance.
- Distinguish among risks, events, incidents, issues, audit findings, and corrective actions.
- Formulate clear risk statements structured around cause, event, and impact.
- Gather inputs from assets, processes, data, threats, weaknesses, controls, and discovery sources.
- Design a risk register structure featuring identifiers, categorization, ownership, assessment, treatment, approvals, and evidence.
- Assess inherent risk and residual risk using a consistent methodology.
- Link risks to risk appetite, controls, treatment plans, and acceptance decisions.
- Operate, review, and report on the risk register as a living governance tool.

## 1. What Is a Risk Register?

**A risk register is a structured record used to document, describe, classify, assess, assign accountability for, track, and report risks that may affect organizational objectives.** In information security risk governance, the register helps the organization see scenarios that could degrade the confidentiality, integrity, or availability of data and systems, while linking them to business activities, controls, and governance decisions.

A risk register is not merely a table listing technical weaknesses. A vulnerability, audit finding, or incident can serve as an input to identify a risk, but the risk record must describe a potential future situation and its consequences for objectives. For example, discovering an unpatched server is weakness information; the risk may be that an attacker exploits the weakness on an Internet-accessible server, leading to unauthorized access to customer data or service disruption.

The register helps answer key governance questions:

- Which information security risks does the organization face?
- Which objectives, assets, data, services, or organizational units are affected?
- What are the causes and potential events?
- How are impact and likelihood assessed?
- Which controls mitigate the risk and where is effectiveness evidence?
- Is residual risk within approved risk appetite?
- Who owns the risk, who executes actions, and who holds decision-making authority?
- Which treatment plans are overdue or need resources?
- When must reassessment or escalation occur?

A sound register helps leadership prioritize resources, risk owners track accountability, and information security teams provide consistent reporting. The register also establishes an audit trail for audits, compliance reviews, and management reviews.

## 2. Distinguishing the Risk Register from Related Records

GRC systems typically maintain several types of records. They must be linked to one another rather than consolidated into a single type.

| Record | Primary Content | Relationship with Risk Register |
|---|---|---|
| Risk register | Risk scenarios, assessments, owners, controls, treatment, and residual risk. | Central record for managing risks. |
| Asset inventory/CMDB | Assets, systems, data, owners, and dependency relationships. | Provides subjects and context exposed to risk. |
| Vulnerability register | Weaknesses, vulnerabilities, severity, assets, and remediation status. | A vulnerability may increase the likelihood of one or more risks. |
| Incident register | Occurred incidents, timestamps, scope, impact, and response. | Incidents may serve as evidence, causes, or signals to reassess risks. |
| Issue/action log | Existing issues or tasks requiring remediation. | Remediation actions can be linked to a risk. |
| Control register | Control objectives, descriptions, owners, frequencies, and evidence. | Controls modify likelihood or impact and support residual risk assessment. |
| Audit finding register | Findings, criteria, evidence, causes, and audit recommendations. | Findings may reveal ineffective controls or unrecorded risks. |
| Business continuity register | Critical activities, dependencies, and recovery targets. | Provides information on disruption impact and recovery requirements. |

For example, a data leak incident is an event that has occurred. The risk register may be updated to record the risk of recurrence due to overly broad sharing permissions or lack of monitoring. Remediation plans are tracked in the action log; new controls are managed in the control register; evidence and decisions are linked back to the risk record.

Do not create a separate risk record for every alert or ticket if they reflect the same underlying risk scenario. Nor should you merge scenarios with different causes, impacts, or owners simply to reduce record count.

## 3. Distinguishing Risk, Event, Incident, Issue, and Finding

Consistent terminology prevents the register from turning into a catch-all list of incomplete tasks.

| Term | Meaning | Example |
|---|---|---|
| Risk | The possibility of a future event occurring and affecting objectives. | Compromise of a privileged account could lead to configuration changes and data access. |
| Event | Something that has occurred or been observed, not necessarily causing impact. | A login occurred from an unusual location. |
| Incident | An event or series of events that has caused or is likely to cause impact requiring procedural response. | An account was used without authorization to download data. |
| Issue | An existing adverse condition requiring resolution. | A server is running an unsupported software version. |
| Finding | An inspection result showing a criterion or requirement has not been met. | Audit identified missing evidence in access approval records. |
| Action | Work assigned to address a cause, consequence, or control gap. | Enable MFA and review all administrative accounts. |

A finding may lead to an issue and elevate a risk. An incident may indicate a risk has materialized or require reassessing likelihood/impact. The register should link these records via reference IDs rather than losing context during handoffs.

## 4. Structure of a Risk Statement

A risk statement is the core of a risk record. A well-written statement describes the cause, potential event, and impact on objectives.

### Cause – Event – Impact Pattern

Use the structure:

**Due to [cause/condition], [unwanted event] may occur, leading to [impact on assets, data, services, or objectives].**

Example:

"Due to administrative accounts using passwords without MFA protection and being accessible from the Internet, an attacker could compromise an account, leading to system configuration changes and unauthorized access to customer data."

This statement identifies:

- Cause: administrative accounts lack MFA and have an Internet-facing attack surface.
- Event: account may be compromised.
- Impact: configuration changes and unauthorized access to customer data.

### Writing Causes Specifically Enough

Causes may include:

- Technical weaknesses: misconfiguration, outdated software, missing encryption, or overly broad permissions.
- Process weaknesses: missing approvals, no periodic reviews, no verification steps.
- Human factors: skill gaps, mistakes, pressure, or intentional misconduct.
- External factors: threats, suppliers, infrastructure outages, or environmental changes.
- Capacity gaps: shortage of staff, tools, data, or monitoring capabilities.

Avoid overly generic causes such as "people", "technology", or "lack of security." Describe concrete conditions that can be inspected or treated.

### Describing Potential Events

The event should be something that could occur in the future, not merely a restatement of a weakness. Use specific verbs such as accessed without authorization, modified, deleted, disrupted, disclosed, misused, or unrecoverable.

### Stating Impact on Objectives

Impacts may include:

- Loss of confidentiality, integrity, or availability.
- Disruption of processes or services.
- Financial loss, recovery cost, or compensation.
- Impact on customer, employee, or partner interests.
- Failure to meet legal, regulatory, or contractual obligations.
- Loss of trust, reputational harm, or strategic objective impact.
- Inability to substantiate decisions and controls.

Impacts must be tied to context. "Reputational harm" alone is usually insufficient; state which customers, services, obligations, or activities could be affected.

### Avoiding Vague Risk Statements

| Poor Statement | Problem | Clearer Formulation |
|---|---|---|
| Risk of being hacked. | Does not state assets, conditions, specific events, or impacts. | Due to publicly accessible management portals lacking MFA, an attacker could compromise an administrative account, leading to configuration changes and service disruption. |
| Employees do not follow policy. | Labels behavior without describing scenario and consequence. | Due to data-sharing processes lacking recipient checks and tools defaulting to public links, employees could inadvertently share customer records outside authorized scope. |
| System has vulnerabilities. | This is a technical finding, not a risk statement. | Due to Internet-facing servers lacking patches for exploitable vulnerabilities, an attacker could execute unauthorized code, leading to data access and service disruption. |
| Supplier poses high risk. | Does not state dependent service or impact scenario. | Due to the supplier's storage service lacking recovery test evidence and relying on a single deployment region, prolonged outage could prevent the organization from accessing customer records. |

A statement does not need to contain every investigation detail. Supporting evidence, assumptions, and unknowns can be added in separate fields.

## 5. Defining Scope and Context Before Building the Register

A register is only useful when the covered organizational units, processes, assets, and risk types are clearly scoped.

### Defining Scope

Before recording risks, determine:

- Units, subsidiaries, locations, or services in scope.
- Business and information security objectives to protect.
- Relevant systems, applications, data, infrastructure, and suppliers.
- Accountability boundaries between the organization and third parties.
- Assessment timeframe and review frequency.
- Approved assessment methodology and scales.

Scope may begin with one program, service, or unit, then expand. If scope does not cover the entire organization, the register must explicitly note limitations so readers do not mistake it for a complete enterprise inventory.

### Understanding Context and Objectives

Risks only carry meaning when linked to objectives they could affect. For example, the objective "maintain payment service during operating hours" faces risks from connectivity loss, data corruption, administrative takeover, or supplier outages.

### Defining Risk Criteria

Before assessing, agree upon:

- Likelihood and impact scales.
- Method for combining them into a risk level.
- Thresholds for low, medium, high, and critical.
- Risk appetite and risk limits.
- Rules for handling uncertainty and missing data.
- Approval authority for treatment plans and risk acceptance.
- Reassessment and escalation timelines.

Do not alter scoring scales across units without conversion rules. If multiple methodologies must be used, record the methodology applied to each record.

## 6. Sources of Risk Identification

The risk register should be updated from multiple sources to avoid relying on a single workshop or specialist group.

| Source | Exploitable Information | Example Risk |
|---|---|---|
| Asset inventory/CMDB | Assets, owners, criticality, configuration, and dependencies. | Critical server lacks patches or lacks an owner. |
| Data inventory | Data types, classification, locations, flows, and access rights. | Customer data copied to a test environment. |
| Threat intelligence | Threats, tactics, exploitation trends, and targets. | Remote accounts at risk of phishing compromise. |
| Vulnerability assessment | Weaknesses, vulnerabilities, severity, and exploitability. | Critical vulnerability on a public-facing service. |
| Incident/near miss | Occurred incidents, recurrence signs, and control weaknesses. | Phishing emails repeatedly targeting the finance team. |
| Audit/assessment | Findings, unmet criteria, and missing evidence. | Privileged permissions have not been periodically reviewed. |
| Change management | System, application, data, and process changes. | Change deployed without assessing dependencies or rollback. |
| Vendor management | Outsourced services, SLAs, subprocessors, and findings. | Supplier fails to notify incidents per contract terms. |
| Business continuity/BIA | Critical activities, MTPD, RTO, RPO, and dependencies. | Identity service lacks an adequate recovery plan. |
| IAM/PAM | Accounts, permissions, SoD conflicts, and privileged activity. | Service account holds broad permissions without an owner. |
| Employee/customer feedback | Process friction, unusual behaviors, and needs. | Staff use personal sharing channels because approved tools are cumbersome. |

### Risk Identification Workshops

A workshop may include these steps:

1. Select the objective or activity to assess.
2. Identify assets, data, services, and dependencies.
3. Review threats and weaknesses.
4. Describe potential unwanted events.
5. Identify consequences for objectives.
6. Review existing controls and evidence.
7. Record assumptions, unknowns, and sources requiring verification.
8. Assign accountable individuals and next steps.

Representatives from business, asset/data owners, operations, information security, and relevant functions should participate. Do not let a technical team alone evaluate all business impacts if they lack sufficient business context.

## 7. Designing the Risk Register Structure

A risk register needs sufficient fields to manage the lifecycle, yet should not require every detail upon initial intake. Fields can be grouped into identification, description, assessment, controls, treatment, approval, and monitoring.

### Identification and Management Group

| Field | Purpose |
|---|---|
| Risk ID | Unique, stable identifier for linking records. |
| Title | Concise title stating the risk scenario. |
| Status | Status such as new, assessing, treating, monitoring, accepted, or closed. |
| Date identified | Date of identification or logging. |
| Source | Discovery source: audit, incident, vulnerability, change, workshop, or vendor review. |
| Business unit/process | Affected unit or process. |
| Category/taxonomy | Risk group per agreed taxonomy. |
| Related records | IDs of related assets, incidents, findings, vulnerabilities, controls, or actions. |

### Description and Context Group

| Field | Purpose |
|---|---|
| Risk statement | Cause – event – impact statement. |
| Cause | Cause or condition giving rise to the risk. |
| Threat/event | Threat or potential event. |
| Vulnerability/condition | Weakness or susceptible condition. |
| Impact/objective | Potentially affected objectives, assets, data, or activities. |
| Assumptions/uncertainty | Assumptions, limitations, and unverified information. |
| Asset/data/service | Subject at risk and criticality level. |

### Assessment Group

| Field | Purpose |
|---|---|
| Assessment method | Methodology and scale version. |
| Inherent likelihood | Likelihood prior to accounting for control effectiveness. |
| Inherent impact | Impact prior to accounting for control effectiveness. |
| Inherent risk rating | Inherent risk level per methodology. |
| Existing controls | Existing controls and applicability scope. |
| Control effectiveness | Evaluation of control design and operation. |
| Residual likelihood/impact | Remaining likelihood and impact after controls. |
| Residual risk rating | Residual risk level. |
| Risk appetite comparison | Comparison against approved appetite or limits. |

### Accountability and Treatment Group

| Field | Purpose |
|---|---|
| Risk owner | Person accountable for managing the risk. |
| Control owner | Person accountable for related controls. |
| Action owner | Person executing individual treatment actions. |
| Treatment option | Mitigate, avoid, transfer/share, or accept. |
| Treatment plan | Actions, dependencies, and expected outcomes. |
| Due date | Treatment deadline or checkpoint. |
| Resources/dependencies | Required resources, budget, systems, or supplier dependencies. |
| Approval | Approver, authority, timestamp, conditions, and rationale. |
| Acceptance expiry/review date | Expiration or review date for acceptance decision. |

### Monitoring and Evidence Group

| Field | Purpose |
|---|---|
| Key risk indicator | Indicator or condition monitoring the risk. |
| Trigger/reassessment event | Event triggering reassessment. |
| Last reviewed/next review | Most recent and upcoming review dates. |
| Evidence references | Links to evidence and source records. |
| Action status | Status of individual actions. |
| Closure rationale | Basis for closing the record. |
| Change history | History of updates and decisions. |

Not all fields must reside in a single flat table. Risk records, assessments, treatment actions, approvals, and evidence can be split into linked tables or entities. What matters is clear identifiers and relationships.

## 8. Classifying Risks Using a Taxonomy

A risk taxonomy helps the organization group risks consistently to analyze trends, assign owners, and aggregate reports.

Reference categories:

- Information security governance and strategy.
- Asset and data management.
- Identity and access management.
- Application and software development security.
- Infrastructure, network, and configuration.
- Operations, change, and patch management.
- Information security incidents and monitoring.
- Business continuity and recovery.
- Suppliers and supply chain.
- Privacy and data protection.
- Compliance, legal, and contractual.
- People, culture, and training.
- Physical and environmental management.

A risk may relate to multiple groups. Select one primary group for reporting and allow secondary tags when needed. If a taxonomy is overly granular, users struggle to choose accurately; if too broad, reports fail to pinpoint areas needing improvement.

The taxonomy needs definitions, owners, tagging rules, and an update process. Taxonomy changes must consider impacts on historical reports and period-over-period comparisons.

## 9. Assessing Inherent Risk

Inherent risk is the risk level prior to accounting for the effectiveness of applied controls. It illustrates baseline exposure before factoring in control mitigation.

### Assessing Likelihood

Likelihood can be based on:

- Frequency or trend of similar events.
- Asset exposure and attack surface.
- Attractiveness of the target to threats.
- Exploitability of weaknesses.
- Prevalence of attack methods.
- Effectiveness of known preventive measures, depending on whether the methodology accounts for them under inherent risk or controls.
- Level of information uncertainty.

### Assessing Impact

Impact can be assessed across:

- Confidentiality: data may be viewed or disclosed without authorization.
- Integrity: data, configurations, or transactions may be altered.
- Availability: services or data may become inaccessible.
- Customers and people: rights, experience, or safety may be affected.
- Operations: business processes, capacity, and objectives may be disrupted.
- Financial: costs, losses, or compensation obligations.
- Legal/compliance: obligations may not be met.
- Reputation: customer and partner trust may erode.

### Illustrative Rating Scale

An organization may use a five-level scale for likelihood and impact. The following table is illustrative only; adjust for size, industry, data, and approved methodology.

| Score | Likelihood | Impact |
|---:|---|---|
| 1 | Rare: few conditions for occurrence, no significant indicators in the assessment context. | Insignificant: minor impact, handled within routine operations. |
| 2 | Unlikely: may occur but requires multiple simultaneous conditions. | Minor: limited impact, simple workarounds and recovery options exist. |
| 3 | Possible: precedent exists or occurrence conditions are relatively clear. | Moderate: one process/group affected, requiring coordination and additional resources. |
| 4 | Likely: clear exposure conditions or similar events occur frequently. | Major: affects critical services, sensitive data, or multiple units. |
| 5 | Almost certain / very frequent within the assessment context. | Severe: widespread or prolonged impact, or threatens critical objectives/major obligations. |

Scores require justification. Do not default to level 3 simply due to missing data; record confidence, sources, and assumptions. If impact on a specific dimension is exceptionally severe, the methodology may mandate a minimum rating or escalation threshold regardless of overall score.

### Calculating Risk Level

A simple model uses the product of likelihood and impact:

**Risk score = Likelihood × Impact**

On a 1–5 scale, scores range from 1 to 25. The organization may map scores to low, medium, high, and critical bands. Specific bands must be approved; no single split applies to every organization.

Illustrative example:

| Score | Illustrative Band |
|---:|---|
| 1–4 | Low |
| 5–9 | Medium |
| 10–16 | High |
| 17–25 | Critical |

Do not rely solely on multiplication. Consider mandatory thresholds, special impacts, dependencies, and uncertainty. A risk with a modest score that involves human safety, highly sensitive data, or critical obligations may still require escalation.

## 10. Recording Existing Controls

After assessing inherent risk, identify existing controls and the extent to which they genuinely reduce risk.

### Control Information

Each related control should include:

- Control ID and control objective.
- Activity description, scope, and frequency.
- Control type: preventive, detective, or corrective.
- Owner and operator.
- Covered systems, data, and processes.
- Design and operating evidence.
- Testing or effectiveness evaluation results.
- Exceptions, limitations, and dependencies.

### Design Effectiveness and Operating Effectiveness

- **Design effectiveness:** is the control appropriately designed to address the cause or reduce the impact of the risk?
- **Operating effectiveness:** is the control executed consistently, at the right frequency, and backed by evidence in practice?

For example, a policy requiring quarterly access reviews may have a sound design. Yet if no records prove reviews occurred, or inappropriate permissions were not revoked, operating effectiveness is unproven.

### Avoid Counting Non-Existent or Ineffective Controls

Do not log a control in the register solely because it appears in policy. Verify that the control is deployed, covers the appropriate scope, and has evidence. If evidence is missing, mark status as unverified or ineffective.

## 11. Assessing Residual Risk

Residual risk is the risk level remaining after accounting for operating controls and relevant conditions. Residual risk does not automatically drop to zero when controls exist.

### Assessment Steps

1. Identify which controls genuinely apply to the risk.
2. Verify scope and design effectiveness.
3. Review operating evidence within the relevant period.
4. Assess whether controls reduce likelihood, impact, or both.
5. Re-evaluate remaining likelihood and impact.
6. Record assumptions, limitations, and confidence level.
7. Compare residual level against approved appetite and thresholds.

Do not reduce risk scores by an arbitrary percentage merely because multiple controls exist. Controls may depend on one another, fail together from a common cause, or fail to cover the entire scenario.

### Example

Inherent risk: an administrative account could be compromised, leading to configuration changes and data access.

Existing controls:

- MFA for administrative accounts.
- PAM restricting time-bound permissions.
- Centralized session logging.
- Anomalous login alerting.

If MFA and PAM are deployed across all in-scope accounts, have operating evidence, and have been tested, likelihood may decrease. However, impact if a privileged account is still compromised may remain large. The register must reflect residual levels per methodology rather than automatically reducing likelihood and impact equally.

### Inherent Risk and Residual Risk Are Not Two Names for the Same Score

Inherent risk reveals baseline exposure before controls. Residual risk reflects what remains after accounting for actual controls. Store both to see how much controls have reduced risk and whether what remains is acceptable.

## 12. Linking to Risk Appetite

Risk appetite expresses the types and levels of risk the organization is willing to accept in pursuit of objectives. The risk register must compare residual risk against appetite, limits, and escalation thresholds.

Reference statuses:

- Within appetite: residual risk lies within approved levels and continues under monitoring.
- Near threshold: requires heightened monitoring or review of additional measures.
- Outside appetite: requires a treatment plan or an acceptance decision at the appropriate authority level.
- Undetermined: insufficient information to conclude; requires an owner, verification plan, and deadline.

Do not treat "an owner has been assigned" as proof that the risk is within appetite. The owner is accountable for managing the risk, while acceptance requires proper authority and justification.

### Qualitative and Quantitative Thresholds

An organization may define thresholds by:

- Risk score or classification level.
- Data or system type.
- Disruption duration, loss, or number of affected individuals.
- Contractual or regulatory obligations.
- Number of exceptions or duration of existence.
- Special conditions requiring escalation.

Certain risks may be unacceptable regardless of low quantitative scores, such as unlawful acts or breaches of core data protection principles. Such cases must be explicitly stated in policies and criteria.

## 13. Selecting Risk Treatment Options

Following assessment, the risk owner proposes a treatment option. Four common directions:

| Option | Meaning | Example |
|---|---|---|
| Avoid | Stop or alter the activity creating the risk. | Decline to deploy an integration that fails data protection requirements. |
| Mitigate | Deploy or improve controls to reduce likelihood/impact. | Enable MFA, restrict permissions, encrypt, and monitor. |
| Transfer/share | Shift part of consequences or accountability via contracts/insurance/other mechanisms. | Purchase suitable insurance or specify supplier liabilities. |
| Accept | Accept residual risk within valid scope and authority. | Temporarily accept a low risk when treatment cost outweighs benefit, accompanied by monitoring and a review date. |

Transferring does not eliminate all risk. Outsourcing a service may shift certain operational duties, yet the organization retains risk regarding its data, services, oversight, and obligations.

### Designing a Treatment Plan

A treatment plan must include:

- Specific actions and expected outcomes.
- Addressed risk or cause.
- Action owner.
- Deadlines and intermediate milestones.
- Resources, budget, and dependencies.
- Compensating controls during the interim period.
- Required evidence.
- Verification criteria and completion conditions.
- Method for reassessing residual risk.

Actions such as "enhance security" or "strengthen monitoring" are insufficiently specific. Convert them into verifiable tasks, such as "enable MFA for all in-scope administrative accounts, verified via IAM report and login sample testing."

## 14. Risk Ownership and Accountability Assignment

The risk owner is accountable for managing the risk within assigned scope. They do not necessarily execute every technical task directly.

| Role | Responsibility |
|---|---|
| Risk owner | Understands the risk, maintains the record, assesses, proposes treatment, and monitors residual risk. |
| Asset/data/process owner | Provides context, criticality, impact, and business needs. |
| Control owner | Operates controls, provides evidence, and remediates deficiencies. |
| Action owner | Executes specific actions per plan and deadline. |
| Risk coordinator | Manages register quality, coordinates, sends reminders, and reports. |
| Security/risk function | Guides methodology, challenges assessments, and oversees consistency. |
| Legal/compliance/privacy | Evaluates obligations, contracts, privacy, and related requirements. |
| Approver/risk acceptance authority | Approves plans or accepts risk within authority. |
| Assurance/internal audit | Performs independent assessments when in scope and provides findings. |

### Avoiding Conflicts of Duty

Record creators should not self-approve risk acceptance decisions where regulations require independence. Control operators should not be the sole party confirming effectiveness of high-risk controls. Authorized approvers must be defined by risk type and residual level, not merely by job title.

### Illustrative RACI

| Activity | Risk owner | Asset/process owner | Control owner | Security/risk | Approver |
|---|---|---|---|---|---|
| Identify risk | A/R | C | C | C | I |
| Assess impact | A | R/C | C | C | I |
| Assess controls | A | C | R | C | I |
| Propose treatment | A/R | C | C | C | I |
| Approve plan/acceptance | R | C | C | C | A |
| Execute controls | A | C | R | C | I |
| Verify effectiveness | A | C | C | R/C | I |
| Review residual risk | A/R | C | C | C | I |

RACI must be tailored to actual structure. Each activity should have one clear Accountable role; approval rights must match the authority matrix.

## 15. Status and Lifecycle of a Risk Record

The register must show where each record stands in the workflow. A status set may include:

| Status | Meaning | Transition Condition |
|---|---|---|
| Draft | Information being prepared. | Creator completes minimum data and submits. |
| Submitted | Entered into workflow. | Has source, description, asset/activity, and submitter. |
| Triage | Checking validity, duplicates, and scope. | Accepted, returned for info, or rejected with rationale. |
| Assessment | Identifying and assessing. | Has risk statement, assessment, controls, and assumptions. |
| Treatment planning | Developing options and actions. | Has selected option, owner, deadline, and criteria. |
| Pending approval | Awaiting authorized decision. | Record has sufficient justification and proper approval routing. |
| In treatment | Plan approved and underway. | Completion evidence available for verification. |
| Validation | Verifying actions/controls. | Meets criteria or returns to treatment. |
| Monitoring | Residual risk monitored. | Has owner, indicators, triggers, and review date. |
| Accepted | Risk accepted per authority. | Has conditions, timeframe, and review date. |
| Closed | Record meets closure criteria. | Has rationale, evidence, and required decisions. |
| Reopened | Record reopened due to changes or new evidence. | Has reason and assigned accountable person. |
| Rejected/duplicate | Out of scope or duplicate record. | Has rationale and link to original record if any. |

Record status does not equate to risk rating. A record in Monitoring may still be a high risk; a record in Closed does not mean risk equals zero. Track workflow status and risk level separately.

## 16. Illustrative Risk Register Example

The table below illustrates how risks are logged in an online service organization. Ratings and timelines are assumed for practice, not mandatory thresholds for every organization.

| ID | Category | Summary Risk Statement | Asset/Activity | Inherent | Existing Controls | Residual | Owner | Treatment Direction |
|---|---|---|---|---|---|---|---|---|
| R-001 | IAM | Due to some administrative accounts lacking MFA and having broad permissions, an attacker could compromise an account, leading to configuration changes and customer data access. | Cloud platform, customer data | 4×5 = 20, critical | Partial MFA, login logs, incomplete access reviews | 3×5 = 15, high | Platform owner | Mitigate: full MFA coverage, PAM/JIT, access reviews, and monitoring. |
| R-002 | Data governance | Due to test data being copied from production without full anonymization, unauthorized personnel could access customer data, leading to information disclosure. | Dev/test environments | 4×4 = 16, high | Group-based access, data handling guidelines | 3×4 = 12, high | Data owner | Mitigate: synthetic/anonymized data, export controls, and access reviews. |
| R-003 | Vulnerability | Due to Internet-facing servers lacking patches for critical vulnerabilities, an attacker could exploit servers, leading to unauthorized code execution or service disruption. | Application servers | 4×4 = 16, high | Periodic vulnerability scans, firewall, monitoring | 3×4 = 12, high | Application owner | Mitigate: patch per SLA, re-verify, and limit attack surface. |
| R-004 | Vendor | Due to storage services depending on one supplier and lacking adequate recovery test evidence, supplier outage could prevent access to records. | Record storage service | 3×5 = 15, high | Basic SLA, supplier-managed backups | 3×4 = 12, high | Service owner | Mitigate/share: verify DR, data export rights, and fallback alternatives. |
| R-005 | Incident | Due to staff lacking an easy suspicious-email reporting process and inconsistent responses, phishing emails could go undetected early, leading to account compromise. | Corporate email, user identities | 3×4 = 12, high | Email filters, periodic training | 2×4 = 8, medium | Security owner | Mitigate: improve report button, feedback loop, and role-based training. |
| R-006 | Business continuity | Due to identity service being a shared dependency without a tested recovery plan, identity outage could render multiple critical applications inaccessible. | IAM, business applications | 3×5 = 15, high | Configuration backups, vendor support | 3×5 = 15, high | IAM owner | Mitigate: build contingency plan, run exercises, and verify RTO/RPO. |

A summary table provides an overview. Every actual record must fully document rationale, scope, methodology, controls, actions, approvers, timelines, and evidence. Example scores merely illustrate presentation; do not use them directly as your organization's assessment results.

## 17. A Complete Risk Record: Administrative Accounts

The following example illustrates expanding a register row into a manageable, auditable record.

### Identification Information

- Risk ID: R-001.
- Title: Compromise of cloud platform administrative account.
- Source: IAM review and access configuration check.
- Asset: cloud platform storing customer data.
- Owner: platform owner.
- Statement: Due to some administrative accounts lacking MFA protection and holding broad access permissions, an attacker could compromise an account, leading to configuration changes, unauthorized access to customer data, or service disruption.

### Inherent Assessment

- Likelihood: 4 – likely, as privileged accounts have a broad access surface and lack an authentication layer.
- Impact: 5 – severe, as accounts can modify configurations and access extensive data/services.
- Inherent rating: 20/25 on the illustrative scale.
- Assumptions: accounts are active and hold production privileges; need to verify account count and access history.

### Existing Controls

| Control | Scope | Evidence to Inspect | Assessment |
|---|---|---|---|
| MFA | Partial administrative accounts | Account coverage report and authentication configuration | Does not cover all accounts yet. |
| Login logs | Cloud platform | Authentication logs, retention period, and access rights | Need to verify completeness and traceability. |
| Access reviews | Periodic | Owner confirmation records and revocation decisions | Some review cycles are overdue. |
| PAM/JIT | Certain admin groups | Provisioning config, time limits, and session logs | Not applied consistently. |

### Residual Assessment

Because MFA, PAM, and access reviews lack full coverage, residual likelihood is assessed at 3. Impact remains at 5 because if a privileged account is compromised, potential consequences remain severe. Illustrative residual risk is 15/25, rated high and exceeding the organization's assumed threshold.

### Treatment Plan

| Action | Owner | Illustrative Deadline | Completion Evidence |
|---|---|---|---|
| Compile complete inventory of administrative accounts and owners. | IAM owner | 2 weeks | Reconciliation report against asset and identity inventories. |
| Enable MFA for all in-scope administrative accounts. | Cloud platform team | 30 days | Configuration report and sample test results. |
| Deploy PAM/JIT for critical administrative tasks. | IAM/PAM owner | 60 days | Configuration, approvals, and session logs. |
| Review and revoke unnecessary permissions. | System owner | 30 days | Recertification records and revocation logs. |
| Verify alerts for anomalous logins. | SOC owner | 30 days | Alert rules, test results, and tickets. |

### Approval and Monitoring

Because residual risk remains high, the risk owner must submit the plan, resources, and interim measures for review by the authorized decision-maker. If risk acceptance is required during implementation, the record must state scope, rationale, compensating controls, approver, timeframe, and review date.

Close the treatment plan only after evidence is verified and residual risk is reassessed. If residual levels still exceed appetite, the record must undergo continued treatment or be accepted under proper authority; never lower ratings solely because tasks were closed.

## 18. Governing the Register as a Living Process

The risk register must be maintained continuously. Updating it only prior to audits leaves data outdated and inaccurate regarding actual risk posture.

### When to Create or Update Risks

- New system, product, service, or process introduced.
- Changes in architecture, permissions, suppliers, or data flows.
- Incident, near miss, or new attack indicators.
- Audit finding or control test result.
- Critical vulnerability or configuration drift.
- Changes in obligations, contracts, or customer requirements.
- Exercise results failing to meet objectives.
- Risk indicators breaching thresholds or worsening trends.
- Control failures or expired exceptions.

### Review Cycle

Frequency should match risk level, criticality, and rate of change. High or out-of-appetite risks may require more frequent reviews than stable low risks. Alongside periodic reviews, conduct event-driven reassessments.

### Register Quality Checks

The risk coordinator can verify:

- Does the record have a clear, non-duplicate risk statement?
- Are assets, units, and owners still accurate?
- Are assessments justified and aligned with methodology?
- Do controls have effectiveness evidence?
- Does residual risk reflect actual controls?
- Do actions have owners, deadlines, and completion criteria?
- Are acceptance decisions within authority and still valid?
- Does the record have a next review date and trigger?
- Are links to incidents, findings, controls, and evidence intact?

### Change and History Management

All significant changes to scores, owners, statuses, options, or decisions require an audit trail. Never overwrite old values without recording the editor, timestamp, and reason. When changing assessment methodology, record the version and evaluate impacts on historical comparability.

## 19. Evidence and Auditability

The risk register is a governance record; therefore, every conclusion needs valid sources and evidence.

| Item to Prove | Reference Evidence |
|---|---|
| Risk identified from valid source | Scan report, incident ID, audit finding, workshop minutes, or change record. |
| Accurate assets and owners | CMDB, data inventory, assignment records, and owner confirmations. |
| Justified risk statement | Description of causes, threats, weaknesses, impacts, and data sources. |
| Consistent assessment | Methodology, scales, assumptions, data, and assessors. |
| Controls exist and operate | Policies, configurations, logs, test samples, operational reports, and test results. |
| Plan approved | Decisions, approvers, authority, conditions, and timestamps. |
| Actions completed | Tickets, configurations, rescan results, minutes, and owner sign-offs. |
| Residual risk assessed | Control results, post-treatment evaluation, and appetite comparison. |
| Risk validly accepted | Acceptance record, rationale, scope, timeframe, conditions, and review date. |
| Risk properly closed | Verification evidence, closure rationale, and approvals if required. |

Do not store every document by attaching copies to each risk record. Use references to a controlled evidence repository, ensuring authorized access and preventing broken links when documents update.

## 20. Reporting from the Risk Register

The register provides data for governance reporting. Reports should summarize status and highlight decisions needed, not merely count rows.

### Leadership Reporting

Commonly required information includes:

- Count and trend of risks by severity.
- High/critical risks and out-of-appetite risks.
- New, escalated, or reopened risks.
- Overdue actions and dependencies needing unblocking.
- Expiring exceptions/risk acceptances.
- Risk concentration by system, data, unit, or supplier.
- Residual risks and decisions requiring approval.

### Risk Owner Reporting

Owners need a view of assigned risks, assessments, actions, deadlines, evidence, exceptions, triggers, and review dates. Reports should support day-to-day execution.

### Information Security/GRC Function Reporting

The GRC team needs to monitor data quality, records missing owners, overdue assessments, out-of-appetite risks, control status, recurring findings, and trends by taxonomy.

### Register Quality Metrics

| Metric | Interpretation |
|---|---|
| Percentage of risks with owners | Open risks with owners / total open risks. |
| Percentage of records with complete risk statements | Records meeting cause–event–impact structure / sampled records. |
| Percentage of current assessments | Records reviewed on schedule / records due for review. |
| Overdue high risks | Number of high risks with overdue actions. |
| Action verification rate | Completed actions with verified evidence / total actions marked complete. |
| Expired acceptances | Acceptance decisions expired without re-approval or treatment. |
| Evidence linkage rate | Records with valid sources/evidence / in-scope records. |
| Reopen rate | Reopened records / closed records in the period. |

Metrics require definitions, data sources, owners, frequencies, and limitations. Do not set targets to reduce risk counts by deleting or merging records without basis. Rising risk counts may reflect better identification rather than worsening security posture.

## 21. Common Mistakes When Building a Risk Register

- **Turning the register into a vulnerability list:** logging technical weaknesses without stating events and impacts on objectives.
- **Overly generic risk statements:** impossible to identify appropriate owners, controls, or actions.
- **Merging fundamentally different risks:** erasing differences in causes, impacts, and accountability.
- **Creating excessive duplicate records:** every ticket or alert becomes a separate risk record without considering shared scenarios.
- **Not linking assets and processes:** unclear which services or data are affected.
- **Scoring by gut feel:** numbers lack criteria, data, or assumptions.
- **Confusing inherent with residual:** scoring post-control yet labeling it inherent risk, or vice versa.
- **Treating paper controls as effective:** failing to verify actual scope and operation.
- **Reducing residual risk by control count:** failing to evaluate whether controls actually address root causes.
- **Not comparing against appetite:** high risks lack suitable decisions or plans.
- **Missing or nominal owners:** records lack truly accountable individuals.
- **Unmeasurable plans:** vague actions without deadlines or verification criteria.
- **Indefinite risk acceptance:** lacking conditions, expiration dates, or reassessment triggers.
- **Closing records when tickets close:** failing to verify effectiveness and residual risk.
- **Not updating after incidents or changes:** register fails to reflect new context.
- **Reporting only colors and counts:** leadership does not know which decisions or resources are needed.
- **Lacking change history:** unable to explain why scores, owners, or decisions changed.

## 22. Comprehensive Exercise: Building a Risk Register for an Online Service

### Context

An enterprise operates an online ordering platform expanding across multiple regions. The service processes account information, contact data, orders, and payment transactions. Systems run on cloud infrastructure, using a payment provider, an email delivery platform, and a centralized identity service.

During reviews, the team notes:

- Some administrative accounts do not have MFA enabled.
- Application servers have unpatched critical vulnerabilities.
- Customer data was copied to a test environment to troubleshoot bugs.
- The payment provider has not supplied recent recovery exercise evidence.
- Support staff can view more customer records than job duties require.
- No standardized process exists for reporting suspicious emails.
- The centralized identity service has not undergone end-to-end recovery testing.
- Several actions from a previous audit are overdue.

### Tasks

1. Define the service's scope and objectives to protect.
2. Categorize findings into risks, issues, findings, or actions; explain how records link together.
3. Draft at least six risk statements using the cause – event – impact pattern.
4. Assign taxonomy, assets/data/processes, and discovery sources to each risk.
5. Propose likelihood and impact scales; assess inherent risk stating rationale and assumptions.
6. Identify existing controls, scope, and evidence to inspect.
7. Assess residual risk and compare against an assumed approved risk appetite in the exercise.
8. Select treatment options and build a treatment plan with owners, deadlines, resources, and verification criteria.
9. Identify approvers for plans and any risk acceptance cases.
10. Design review dates, KRIs, or triggers for each critical risk.
11. Draft a summary report for leadership and task lists for risk owners.

### Working Table Template

| ID | Risk Statement | Asset/Process | Inherent L×I | Controls/Evidence | Residual L×I | Owner | Treatment/Action | Due/Review |
|---|---|---|---|---|---|---|---|---|
| R-01 | Enter cause – event – impact statement. | Enter assets and activities. | Enter scores and rationale. | Enter controls, scope, evidence. | Enter post-control scores. | Enter accountable role. | Enter option and actions. | Enter deadline and review date. |
| R-02 |  |  |  |  |  |  |  |  |
| R-03 |  |  |  |  |  |  |  |  |
| R-04 |  |  |  |  |  |  |  |  |
| R-05 |  |  |  |  |  |  |  |  |
| R-06 |  |  |  |  |  |  |  |  |

### Analysis Hints

- Administrative accounts lacking MFA can lead to privilege takeover and wide impact; verify account counts, permission scope, and PAM mechanisms.
- Server vulnerabilities are technical inputs; risk statements must describe exploitability, assets, and consequences for services/data.
- Production data in test environments must be examined by data type, access rights, purpose, and anonymization measures.
- Payment provider risks must examine dependency, SLAs, resilience, fallback options, and exercise evidence.
- Access to view customer records must be evaluated against need-to-know, least privilege, and segregation of duties.
- Lack of suspicious-email reporting slows detection; examine tools, culture, and feedback loops.
- Identity service is a shared dependency; link to dependent applications and RTO/RPO targets.
- Overdue audit actions must trace back to related risks and controls; do not merely open a new risk for each overdue task.
- If residual risk exceeds appetite, make treatment or acceptance decisions under proper authority, timeframes, and conditions.

## 23. Risk Register Review Checklist

Before submitting the register for governance reporting, review against this checklist:

- [ ] Register scope and assessment period are defined.
- [ ] Every record has a unique Risk ID and clear title.
- [ ] Risk statements specify causes, events, and impacts.
- [ ] Related assets, data, services, or processes are identified.
- [ ] Identification sources and evidence are traceable.
- [ ] Taxonomy is assigned consistently.
- [ ] Assessment methodology and scale versions are recorded.
- [ ] Inherent likelihood, impact, and ratings are justified.
- [ ] Existing controls have owners, scope, and evidence.
- [ ] Residual risk reflects actual control effectiveness.
- [ ] Risks are compared against approved appetite/thresholds.
- [ ] Risk owners and action owners are clearly assigned.
- [ ] Treatment plans have concrete actions, deadlines, and verification criteria.
- [ ] Approval/acceptance decisions follow authority and include conditions.
- [ ] KRIs, triggers, or next review dates exist.
- [ ] Change history and evidence are properly stored.
- [ ] Closure/reopening conditions are defined.

This checklist supports record quality verification; it does not replace specialist judgment or independent review when risk levels warrant it.

## Key Takeaways

- A risk register is a structured record for identifying, assessing, assigning, treating, and monitoring risks.
- Risk statements should describe causes, potential events, and impacts on objectives.
- Distinguish risks from events, incidents, issues, findings, and actions; link records instead of merging everything into one table.
- Register structure requires identifiers, descriptions, assets, assessments, controls, owners, treatment, approvals, evidence, and review dates.
- Inherent risk reflects pre-control risk; residual risk reflects what remains after accounting for actual controls.
- Scores require methodology, rationale, assumptions, and threshold rules; never replace judgment with mechanical arithmetic.
- Risk owners are accountable for managing risk; action owners execute actions; approvers decide within authority.
- Treatment options include avoid, mitigate, transfer/share, and accept; each requires justification and accountability.
- Out-of-appetite risks must be treated or escalated; acceptance requires authority, conditions, and expiration dates.
- The register must be updated on events, reviewed periodically, and linked to controls, incidents, findings, actions, and evidence.

Building a sound risk register helps an organization transform fragmented findings into a structured risk picture with clear owners and decisions. When risk statements are clear, assessments are consistent, controls are verified, and treatment plans are auditable, the register becomes an ongoing governance tool supporting resource prioritization and accountability before leadership, auditors, and stakeholders.
