# Compliance risk

Compliance risk is the possibility that an organization fails to meet an applicable obligation or commitment, thereby affecting operational objectives, finances, legal standing, the rights of customers and employees, reputation, or the ability to continue delivering services. Obligations may originate from laws, regulatory rules, licenses, contracts, internal policies, or commitments formally accepted by the organization.

In the **SECURITY_GOVERNANCE_RISK** module, compliance risk must be identified alongside affected assets, processes, and objectives. The organization must determine which requirements actually apply, who is accountable for execution, which controls fulfill the requirements, what evidence proves compliance, and how gaps are remediated when detected. Managing compliance risk is therefore an integral part of governance and risk management, not merely a pre-audit paperwork check.

## 1. What is compliance risk?

An organization operates within multiple obligation frameworks. It may be required to protect personal data, satisfy licensing conditions, fulfill incident notification duties, meet contractual security clauses, retain records for mandated periods, or enforce issued internal policies.

Compliance risk arises when there is a possibility that an applicable obligation goes unidentified, is misinterpreted, is under-implemented, is executed inconsistently, or lacks adequate evidence. Consequences extend beyond fines. Organizations may face mandated remediation, compensation claims, service suspension, loss of operating rights, contract termination, litigation, or loss of trust.

For example, an enterprise processes customer data through a SaaS platform. The contract requires the vendor to report incidents within an agreed timeframe; applicable regulations may impose separate obligations on the enterprise. If contracts and internal procedures fail to specify who receives notifications, who assesses impact, and who decides on stakeholder notifications, the organization may miss deadlines or provide inaccurate information.

Compliance risk can relate to:

- **Legal and regulatory obligations:** statutes, decrees, circulars, sector rules, orders, or directives from competent authorities.
- **Licenses and operating conditions:** licensing conditions, operating scope limits, and ongoing maintenance requirements.
- **External contracts and commitments:** security agreements, data processing agreements, service levels, audit clauses, and customer requirements.
- **Internal policies and rules:** information security policies, codes of conduct, standards, procedures, and delegations of authority.
- **Adopted commitments or codes:** industry standards, codes of practice, frameworks, or voluntary programs once formally committed to by the organization.

Not every standard or guideline is automatically a legal obligation. A voluntary standard can become binding on an organization when incorporated into a contract, license, internal policy, or formal commitment. Verify the basis and scope before classifying.

## 2. Distinguishing compliance risk from related concepts

Compliance risk relates to legal risk, operational risk, information security risk, and reputational risk, though it is not identical to them.

| Concept | Focus | Example |
|---|---|---|
| Compliance risk | Failure to meet applicable obligations or commitments | Failing to execute contractual data protection requirements properly |
| Legal risk | Consequences or uncertainty involving rights, liabilities, disputes, and application of law | Facing a lawsuit or ambiguous contract terms |
| Operational risk | Processes, people, systems, or external events disrupting operations | Transaction processing system goes down |
| Information security risk | Harm to confidentiality, integrity, or availability of information and systems | Account takeover resulting in data exposure |
| Reputational risk | Loss of trust or damage to organizational standing | Customers churn following a data incident |
| Ethics and conduct risk | Behavior violating ethical norms or established codes of conduct | Employee uses customer data for personal purposes |

One event can generate multiple risk types simultaneously. For example, unauthorized employee access to customer data may be an information security incident, an internal policy violation, a breach of data protection duties, and a trigger for legal, financial, and reputational risks. When logging records, identify one primary scenario and related consequences to prevent double counting or omitted accountability.

Also distinguish an **occurred non-compliance/breach** from **compliance risk**. A breach is an already identified non-compliant event or state. Risk is the possibility of that event occurring or recurring and its potential consequences. Detecting a breach must trigger incident/issue handling while updating risk assessments to prevent recurrence.

## 3. Sources of compliance obligations

To manage risk, organizations must identify sources generating obligations. Each source differs in scope, accountable parties, and verification methods.

| Source of obligation | Questions to clarify | Information security examples |
|---|---|---|
| Legislation | Which statutes apply to this legal entity, activity, and data? | Personal data protection or information system security requirements |
| Regulatory rules | Which regulator oversees this and what specific rules apply? | Reporting mandates or operating conditions in a regulated sector |
| Licenses | Which conditions must be maintained to continue operating? | Storage, control, or reporting conditions |
| Contracts | What has the organization committed to customers, partners, or vendors? | Incident notification deadlines, audit rights, encryption requirements |
| Internal policies | Which rules has the organization formally issued and approved? | Access reviews, data classification, device management |
| Voluntary standards or codes | To what extent has the organization formally adopted or publicly claimed compliance? | Information security standards referenced in contracts or certification programs |
| Public commitments | What promises have been made to customers or the public? | Commitments regarding security, retention times, or service levels |

When logging an obligation, record the source, document or clause name, version, effective date, applicable entities, and rationale concluding relevance. For legal requirements, legal counsel or qualified specialists must confirm interpretation and applicability. Risk managers should never assume a rule applies simply because the topic sounds similar.

## 4. Determining which obligations truly apply

A requirement should enter the obligations register only when there is a substantiated basis confirming it applies to in-scope legal entities, activities, locations, data, or services.

An applicability assessment process can examine:

1. **Legal entities and locations:** which organization or subsidiary bears the obligation; where do activities take place?
2. **Industry and licensing:** does the organization operate in a sector subject to licensing conditions or sector supervision?
3. **Processing role:** is the organization a data controller, processor, service provider, or service consumer?
4. **Data types and subjects:** what data is collected, stored, transmitted, or shared; whom does it concern?
5. **Contractual scope:** which services, systems, customers, or regions do clauses govern?
6. **Timing:** is the requirement currently in force, in a transition period, or upcoming?
7. **Exemptions and limits:** are there validly confirmed exemptions or scope boundaries?

Applicability outcomes should clearly record “applicable”, “not applicable”, or “needs verification”, along with rationale, validator, and review date. Never exclude an obligation simply because the organization currently lacks a process to satisfy it. Lacking a control is a gap requiring remediation, not grounds to declare an obligation non-applicable.

When uncertain, escalate questions to legal, compliance, privacy, or competent specialists. Pending verification, apply prudent safeguards proportionate to risk while documenting assumptions and accountability.

## 5. Classifying compliance risk

A taxonomy helps organizations arrange risks consistently for aggregation, comparison, and reporting. A single risk may be classified across multiple dimensions.

**By obligation domain:**

- Personal data protection and privacy.
- Information security and cybersecurity.
- Records management, retention, and data destruction.
- Licensing, operating conditions, and regulatory reporting.
- Contractual, confidentiality, and service-level obligations.
- Intellectual property and software licensing.
- Labor, HR, and employee access rights.
- Procurement, vendors, and supply chain.
- Finance, transactions, and anti-fraud where applicable.
- Internal policies, ethics, and codes of conduct.

**By cause or origin:**

- Failure to identify or update obligations.
- Misinterpreting requirements or applicability scope.
- Inadequate control design.
- Processes unexecuted or executed inconsistently.
- Staff lacking competence or awareness.
- Systems unable to support requirement fulfillment.
- Vendors or third parties failing obligations.
- Missing monitoring, records, or reporting mechanisms.
- Failure to ingest legal, contractual, or technology changes promptly.

**By consequence:**

- Sanctions, remediation orders, or operating restrictions.
- Disputes, damages, or contract termination.
- Service disruption and remediation costs.
- Harm to individual or customer rights.
- Data loss, reduced integrity, or loss of access.
- Loss of reputation, trust, or business opportunities.

A useful taxonomy requires definitions and classification rules so two units do not label identical risk types differently. Organizations can use one primary category plus secondary tags to represent multiple dimensions, while defining aggregation rules to avoid double counting.

## 6. Identifying compliance risk scenarios

An obligations list tells the organization what it must do; a risk scenario describes what could happen to prevent meeting that obligation.

A useful structure is:

**Source of obligation → specific requirement → cause or weakness → non-compliance event → consequence to objectives.**

Example:

> A customer contract requires notification of data incidents within an agreed deadline. Vendor notifications arrive at an unmonitored mailbox, and internal procedures designate no backup contact. When an incident occurs, the organization receives information late and risks missing the notification deadline, resulting in contractual disputes and lost trust.

This scenario identifies:

- Obligation: incident notification clause in the contract.
- Scope: services and customer data under the contract.
- Cause: inadequate contact points and notification intake mechanism.
- Event: incident information fails to reach accountable staff in time.
- Consequence: missed deadline, remediation costs, reputational risk.

Additional example scenarios:

| Domain | Non-compliance scenario | Potential consequences |
|---|---|---|
| Personal data | Data collected or shared beyond stated purposes | Complaints, remediation orders, sanctions, loss of trust |
| Records retention | Data deleted before mandatory retention expires or kept past limits without basis | Loss of evidence, breach of obligations, elevated privacy risk |
| Access management | Departed employee accounts remain active | Unauthorized access, data exposure or alteration |
| Licensing | Service changes scope without reviewing licensing terms | Ordered to halt or modify operations |
| Vendor contracts | Subcontractor processes data without meeting approval conditions | Breach of commitments, loss of data control, disputes |
| Software usage | Software deployed beyond license entitlements | Disputes, unbudgeted fees, usage disruption |
| Reporting | Incidents or changes not reported within deadlines | Sanctions, remediation mandates, reduced credibility |

Avoid writing scenarios merely as “non-compliance with law” or “risk of fines”. Scenarios must specify the requirement, activity, weakness, and consequence so owners can select controls.

## 7. Identifying causes and risk-amplifying factors

Compliance risk rarely stems solely from employees not knowing rules. Causes often lie in governance design, systems, contracts, or how the organization handles change.

Common factors include:

- Incomplete or ownerless obligation inventories.
- No mechanism to track legal, contractual, and licensing changes.
- Unclear responsibilities across legal, compliance, business, and technology.
- Requirements interpreted on paper yet never translated into controls or processes.
- Processes exist on paper yet are impractical or lack tools and resources.
- Staff and vendors lack role-based training.
- Data needed to prove compliance is incomplete or unreliable.
- Contracts omit requirements or lack subcontractor oversight mechanisms.
- Exceptions linger indefinitely, auto-renew, or lack compensating controls.
- Testing occurs only before audits rather than through ongoing operational monitoring.

When analyzing causes, separate direct causes, contributing factors, and systemic causes. For instance, an employee sending data to the wrong person may be the direct event; missing sharing controls and missing training are contributing factors; unclear classification and sharing approval processes may be the systemic cause.

Never stop at “human error” without examining process design, permissions, tooling, and oversight.

## 8. Assigning obligation owners and governance accountability

Every obligation needs a single point of contact responsible for tracking fulfillment. Organizations can distinguish obligation owners, risk owners, and control owners.

- **Obligation owner:** accountable for tracking requirements, identifying executing units, and ensuring obligations translate into operations.
- **Risk owner:** accountable for monitoring risk scenarios and deciding or escalating treatment options within authority.
- **Control owner:** designs, operates, and furnishes evidence for specific controls.
- **Compliance / legal function:** advises, tracks changes, guides interpretation, and oversees per organizational structure.
- **Internal audit:** independently assesses governance, risk management, and controls; does not execute obligations on management's behalf.

Example allocation:

| Role | Typical responsibilities |
|---|---|
| Board / senior leadership | Approve direction, oversee critical risks, and ensure resources |
| Legal | Analyze statutory sources, applicability scope, and legal obligations |
| Compliance | Maintain methodology, track obligations, aggregate status, and issue alerts |
| Process / business unit owner | Implement requirements in operations and manage in-scope risks |
| CISO / information security | Guide security requirements, assess risk, and monitor related controls |
| Data / system owner | Define assets, access rights, controls, and evidence |
| Procurement / vendor management | Embed obligations in contracts and monitor vendors |
| Internal audit | Conduct independent evaluations and report findings |

A compliance function can coordinate or oversee, yet cannot absorb operational execution across every business unit. Activity owners remain accountable for operating controls within their domain.

## 9. Assessing likelihood and impact

Once scenarios are defined, organizations analyze likelihood and consequences to set priorities. Criteria must be pre-defined and applied consistently.

**Likelihood** may be evaluated based on:

- Frequency of related activities or transactions.
- Complexity and volatility of requirements.
- History of breaches, findings, and incidents.
- Level of automation and process controllability.
- Staff and vendor competence and dependency depth.
- Legal, technology, or business model shifts.

**Impact** must examine multiple aspects:

- Sanctions, fines, or remediation orders.
- Loss of licenses, operational restrictions, or suspension.
- Disputes, damages, and contract termination.
- Harm to rights of individuals, customers, or employees.
- Operational disruption and recovery costs.
- Loss of reputation, trust, and business opportunities.
- Prolonged reporting, investigation, and remediation burdens.

Organizations may use qualitative, semi-quantitative, or quantitative scales. For instance, likelihood scales may run rare, unlikely, possible, frequent, and almost certain; impact scales from negligible to severe. Every tier must carry concrete descriptions so assessors do not invent interpretations.

Never assess impact solely by monetary fines. A breach can severely harm individuals, revoke operating licenses, or cripple operations even before fine amounts are known.

## 10. Assessing inherent risk and residual risk

To understand control impact, distinguish risk states:

- **Inherent risk:** risk level prior to factoring in existing controls, under the chosen assessment method.
- **Current risk:** risk level after accounting for controls actually operating today.
- **Residual risk:** risk level remaining after executing planned treatments.

Never calculate residual risk using unimplemented plans. If a new procedure is scheduled for rollout next month, it cannot yet be credited as an operating control. Verify design, deployment, and operation before lowering ratings.

For compliance obligations, exercise caution with composite scores. A low-likelihood breach carrying catastrophic consequences can still warrant top priority. Mandatory obligations must never be neglected merely because an average score looks low.

## 11. Comparing against risk appetite and tolerance

Risk appetite expresses the types and levels of risk an organization accepts in pursuing objectives. Risk tolerance sets operational or metric thresholds. For compliance risk, distinguish accepting risk from granting exemptions from obligations.

An organization may accept residual risk after implementing suitable controls, yet that acceptance never extinguishes legal or contractual obligations. An internal approver cannot authorize the organization to violate mandatory rules.

For instance, an organization may accept brief outage risk on a system within agreed limits, yet cannot simply approve skipping a mandatory notification duty. Where compliance cannot yet be met, pursue paths to achieve compliance, seek formal guidance or valid waivers from authorities where such mechanisms exist, modify operations, or cease the activity.

When assessments breach thresholds, specify escalation recipients, escalation deadlines, and required actions.

## 12. Designing controls to meet obligations

Compliance controls are policies, procedures, systems, monitoring activities, or other mechanisms enabling the organization to meet obligations and spot deviations.

Controls can be grouped by function:

| Control type | Purpose | Examples |
|---|---|---|
| Preventive | Stop breaches before they occur | Approval before data sharing; contract term verification |
| Detective | Identify deviations or breaches | Unusual access alerts; access reviews; record audits |
| Corrective | Remediate detected deviations | Revoke access, fix data, complete records, adjust processes |
| Recovery | Restore operations and limit consequences | Restore services, notify and support affected individuals |
| Monitoring | Track effectiveness over time | Metric reports, periodic checks, independent evaluations |

A control should define:

- Which obligation or risk it supports.
- Control owner and operator.
- Frequency or triggering event.
- Inputs and execution conditions.
- Completion criteria and exception handling.
- Required evidence and storage location.
- Effectiveness testing method and reviewer.

For example, periodic access review requirements must specify in-scope systems, account data sources, approving owners, deadlines, handling of excess rights, and completion evidence. Merely sending reminder emails does not prove the control operated.

## 13. Compliance risk treatment options

Following assessment, select treatments matching obligations and authority.

1. **Avoid or cease activity:** refrain from or terminate activities generating unmanageable risk or unmeetable obligations.
2. **Comply and mitigate:** adjust processes, systems, contracts, staffing, or controls to fulfill requirements and lower breach likelihood.
3. **Transition or replace:** select an alternative vendor, technology, or operating model better suited to requirements.
4. **Share part of liability or loss:** allocate liability via contracts or insurance where appropriate; this does not remove the organization's underlying obligation.
5. **Accept residual risk:** only for risk portions permissible under policy and authority, after mandatory obligations are satisfied.

For mandatory obligations, “accept risk” cannot legitimize non-compliance. Determine how to achieve compliance, obtain official guidance or valid exemptions if laws provide them, alter operations, or halt the affected activity.

Treatment plans should state actions, owners, resources, deadlines, dependencies, completion evidence, and target residual risk. Verify results before closing actions.

## 14. Managing regulatory changes and new obligations

Obligations shift when laws, regulations, contracts, licenses, standards, or business models change. Without an intake mechanism, registers and controls rapidly grow stale.

A change management workflow can include:

1. Monitor official and relevant notification sources.
2. Log changes, sources, publication dates, and effective dates.
3. Identify impacted legal entities, services, data, and units.
4. Perform gap analysis between new requirements and current state.
5. Assess transition impact and interim risk.
6. Assign obligation owners and control owners.
7. Plan updates to policies, contracts, processes, systems, and training.
8. Track progress and verify evidence prior to effective dates.
9. Update obligation registers and risk records.

Never save a regulatory newsletter and call monitoring complete. Translate updates into scoping decisions, responsibilities, actions, and deadlines. Complex rules require specialist confirmation of interpretation and applicability.

## 15. Managing vendor compliance risk

Vendors may process data, run systems, or execute parts of organizational obligations. However, outsourcing does not automatically transfer compliance accountability.

Before engaging a service, determine:

- What data and activities the vendor processes.
- Which obligations pertain to the service and which party executes them.
- Storage, processing, and transfer locations where relevant.
- Critical subcontractors and dependencies.
- Security, incident notification, retention, deletion, and audit clauses.
- Control evidence the vendor can supply.
- How changes and contract breaches are monitored and handled.

Vendor assessments must link back to corresponding obligations. Check scope, period, exceptions, and customer-side responsibilities in vendor assurance reports or certifications.

If a vendor breaches an obligation, evaluate impact on the organization, preserve evidence, issue notifications or remediation per applicable rules, and enforce contractual accountability.

## 16. Handling breaches and non-compliance events

When a breach is detected or suspected, organizations need mechanisms for intake, triage, preservation, impact assessment, reporting, and remediation to curb consequences, satisfy duties, and prevent recurrence.

Handling steps may include:

1. Intake findings from staff, customers, systems, vendors, audits, or regulators.
2. Log time, source, scope, and initial details.
3. Preserve records, logs, and relevant artifacts.
4. Evaluate whether an information security event, contract breach, or statutory breach occurred.
5. Route to appropriate specialist roles and authorized decision makers.
6. Determine impact, affected parties, and mandatory deadlines.
7. Decide containment, remediation, notification, or regulatory cooperation steps as required.
8. Analyze root causes and update risk records.
9. Track corrective actions through completion evidence.
10. Capture lessons learned and update controls, training, or contracts.

Not every incident is automatically a statutory breach; nor does every non-compliance start from a technical incident. Evaluate against exact obligations and facts. Whether regulators, customers, or individuals must be notified depends on applicable laws, contracts, and circumstances. Escalate legal questions to specialists and track deadlines immediately when duties may trigger.

## 17. Building compliance obligations registers and risk registers

These two registers connect yet serve distinct roles.

The **compliance obligations register** tracks obligations and how the organization meets them. Reference fields:

| Field | Purpose |
|---|---|
| Obligation ID | Unique identifier of obligation |
| Source and reference | Statute, clause, or policy |
| Specific requirement | Substance to fulfill |
| Applicability scope | Entity, unit, system, data, or service |
| Effective date | When obligation applies |
| Applicability decision | Applicable, not applicable, or needs verification |
| Obligation owner | Person accountable for tracking |
| Control / process | Fulfilling processes and controls |
| Evidence | Substantiating records |
| Review date | Next review date |
| Change status | Change or update state |

The **compliance risk register** tracks non-compliance risk scenarios and treatments. Reference fields:

| Field | Purpose |
|---|---|
| Risk ID | Risk code |
| Obligation ID | Link to related obligation |
| Risk scenario | Non-compliance scenario |
| Cause | Root causes and contributing factors |
| Impact | Potential consequences |
| Inherent rating | Inherent risk rating |
| Existing controls | Operating controls |
| Residual rating | Residual risk rating |
| Risk owner | Person accountable for the risk |
| Treatment plan | Treatment approach |
| Due date / status | Deadline and status |
| Evidence / reference | Supporting assessment and treatment records |

Linking both registers enables tracing from obligation to controls and risks, or from risks back to requirements. One obligation can tie to multiple risks; one risk can impact multiple obligations.

## 18. Monitoring and reporting compliance risk

Monitoring must combine leading indicators, lagging indicators, and qualitative reviews. Never rely solely on counting occurred breaches, as that data surfaces problems only after damage arrives.

Reference metrics include:

| Category | Metric | Meaning |
|---|---|---|
| Obligation coverage | % of applicable obligations with assigned owners and controls | Surfaces unmanaged obligations |
| Updates | Count of obligation changes unassessed by deadline | Tracks risk of missing new mandates |
| Execution | % of compliance activities completed on time | Tracks process execution |
| Evidence | % of controls with complete, traceable evidence | Evaluates provability |
| Exceptions | Count of overdue or unapproved exceptions | Surfaces lingering risk |
| Remediation | Count of overdue findings or remediation actions | Tracks gap closure |
| Events | Count of breaches, complaints, or obligation-linked incidents | Tracks consequence trends |
| Vendors | % of critical vendors assessed as required | Tracks third-party risk |

Every metric requires a definition, formula, data source, owner, cadence, and action threshold. High percentages do not prove compliance if underlying populations are incomplete or formulas are unclear.

Leadership reporting should spotlight critical obligations, new changes, risks breaching thresholds, breaches or incidents, exceptions, remediation progress, and required decisions. Reports must convey impacts on objectives and treatment options rather than merely listing clauses or document counts.

## 19. Evidence demonstrating compliance

Evidence must show requirements were operationalized and executed across the required scope and period.

Evidence types may include:

- Obligations inventory with verified applicability decisions.
- Approved policies, standards, and procedures.
- Role assignment and training completion records.
- Tickets, approvals, logs, and control reports.
- Access review, data classification, and vendor assessment outputs.
- Incident, complaint, breach, and corrective action records.
- Independent audit reports, test results, and meeting minutes.
- Contracts, addenda, and counterparty confirmations.

Evidence requires provenance, timestamps, scope, creator or approver, and traceability. A policy document proves a rule was issued, not that staff were trained or controls operated. A point-in-time screenshot does not automatically prove operation across an entire review period.

Link each obligation to its controls and records. When evidence is missing, classify whether it is a record-keeping gap, a missing control, or unverified; never assume an activity occurred or did not occur without basis.

## 20. End-to-end example: compliance risk in customer data processing

An online service provider collects customer contact details and transaction histories. Data sits in a SaaS-hosted CRM platform. Support staff, marketing, and vendor support hold varying access levels.

**Step 1 — Identify obligations:** the organization identifies legal and contractual requirements governing collection, use, protection, sharing, retention, and disposal. Legal or specialists confirm applicability scope.

**Step 2 — Record requirements:** each obligation enters the obligations register with source, substance, scope, effective date, owner, and required evidence.

**Step 3 — Identify scenarios:** marketing exports customer data and shares it via an unapproved channel. Files risk unauthorized access beyond stated purposes.

**Step 4 — Assess:** evaluate data types, customer volume, permissions, sharing history, control strength, and consequences to customers, contracts, and the organization.

**Step 5 — Treat:** restrict export permissions, require approvals, enforce controlled sharing channels, enable logging, and train users. Assess the vendor on support access, storage, and data deletion.

**Step 6 — Verify:** inspect configurations, permission lists, approval tickets, sharing logs, and review results. Controls still in planning are not credited as operating.

**Step 7 — Monitor:** track export counts, overdue access reviews, exceptions, findings, and incidents. Changes in vendors or processing purposes trigger re-assessment.

If unauthorized sharing is detected, handle the specific event, identify affected data and individuals, preserve evidence, evaluate notification obligations, and remediate per applicable rules. Simultaneously update the risk register to address causes and recurrence likelihood.

## 21. Practical example: contractual incident notification obligation

An enterprise engages a data hosting vendor. Contracts mandate vendor notification within an agreed timeframe upon detecting incidents affecting customer data. The organization must assess incidents and execute downstream actions per contracts and applicable rules.

Questions to resolve:

- Which incident types and data fall under the clause?
- When does the clock start?
- Through which channel and contact does the vendor notify?
- Who receives, acknowledges, and routes the alert internally?
- Who assesses scope, impact, and follow-on notification duties?
- What evidence proves detection time, notification time, and actions?
- What fallback activates if the primary contact is unavailable?

Controls may include on-call contacts, monitored intake mailboxes/systems, backup contact rosters, incident triage workflows, and periodic drills. Evidence includes contracts, contact rosters, drill results, tickets, and notification timestamps.

Residual risk must be evaluated if vendor dependency or intake mechanisms retain gaps. Contractual vendor commitments alone fail if the organization lacks intake and response readiness.

## 22. Overall compliance risk management process

Activities can be structured as a continuous cycle:

1. Establish context, legal entities, services, and objectives.
2. Gather obligation sources and verify applicability.
3. Log obligations into the obligations register.
4. Assign obligation owners and executing units.
5. Translate requirements into processes, controls, and evidence.
6. Identify non-compliance scenarios and log them in the risk register.
7. Analyze likelihood, impact, and risk levels.
8. Compare against appetite, thresholds, and mandatory duties.
9. Select treatment options, owners, and deadlines.
10. Test control effectiveness and evaluate residual risk.
11. Monitor metrics, changes, incidents, exceptions, and findings.
12. Report, review, and improve upon changes or new issues.

~~~mermaid
flowchart TD
    A[Context and objectives] --> B[Identify obligation sources]
    B --> C[Determine applicability]
    C --> D[Register obligations and owners]
    D --> E[Translate requirements into controls]
    E --> F[Identify risk scenarios]
    F --> G[Analyze and assess]
    G --> H{Threshold breached or unmet?}
    H -->|Yes| I[Create treatment plan and escalate]
    H -->|No| J[Monitor controls]
    I --> J
    J --> K[Collect evidence and monitor]
    K --> L{Change or breach?}
    L -->|Yes| B
    L -->|No| J
~~~

This cycle must integrate with change management, procurement, project management, vendor management, incident response, and asset management. Reviewing obligations solely during an annual audit risks missing changes throughout the rest of the year.

## 23. Common mistakes

- Treating compliance solely as pre-audit file preparation.
- Assuming every standard or guideline is a statutory obligation.
- Logging requirements without specifying legal entities, activities, and applicability scope.
- Using vague statements like “must comply with law” instead of concrete requirements and controls.
- Dumping all responsibility onto compliance or legal teams.
- Failing to distinguish obligation owners, risk owners, and control owners.
- Assessing impact solely by fines while overlooking individual rights, licenses, contracts, and operations.
- Treating a policy's existence as proof a control operates.
- Using risk acceptance to legitimize failing mandatory obligations.
- Failing to track legal, contractual, and vendor changes.
- Failing to remediate systemic causes after detecting a breach.
- Double counting one event across multiple risk categories without aggregation rules.
- Failing to check evidence completeness and provenance.
- Setting metrics without thresholds or breach actions.

## 24. Compliance risk self-review checklist

| Question | Suggested evidence or action |
|---|---|
| Are obligation sources fully identified? | Legal, contractual, licensing, and policy inventories |
| Has applicability been verified? | Applicability decisions, scope, and specialist sign-off |
| Does every obligation have an owner? | Obligations register and role assignments |
| Are requirements translated into controls? | Policies, standards, procedures, and control matrices |
| Are risk scenarios specific? | Risk register showing causes, events, and consequences |
| Are risk ratings substantiated? | Likelihood and impact rating criteria |
| Are any mandatory obligations currently unmet? | Gap analysis, remediation plans, and executive reporting |
| Are exceptions valid and current? | Rationale, approvals, expiration dates, and compensating controls |
| Are vendors evaluated? | Contracts, due diligence, evidence, and monitoring |
| Are new changes ingested? | Change logs, impact assessments, and rollout plans |
| Is evidence complete and traceable? | Control records, logs, tickets, and reports |
| Are breaches and findings remediated to root cause? | Event records, corrective actions, and closure verification |
| Does leadership receive needed insights? | Risk reports and decision minutes |

## 25. Learning outcomes self-check

Upon completing this lesson, learners should be able to:

1. Explain compliance risk and distinguish it from legal, operational, information security, and reputational risks.
2. Identify sources of obligations across laws, regulations, licenses, contracts, policies, and commitments.
3. Determine applicability by legal entity, activity, data, role, and timing.
4. Classify risks by obligation domain, cause, and consequence.
5. Write risk scenarios linking requirements, weaknesses, events, and impacts.
6. Distinguish obligation owners, risk owners, and control owners.
7. Assess likelihood, impact, inherent risk, and residual risk.
8. Select treatment options aligned with mandatory obligations and authority.
9. Track changes, vendors, breaches, and compliance evidence.
10. Maintain obligations and risk registers to support reporting, monitoring, and improvement.

Effective compliance risk management ensures an organization knows which obligations apply, who is accountable, what risks may arise, and what evidence proves fulfillment. When obligations connect to assets, processes, controls, and governance decisions, organizations spot gaps earlier, prioritize resources, and reduce the likelihood of breaches disrupting operational goals.
