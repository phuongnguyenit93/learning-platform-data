# What is Security Governance

## Introduction: Information Security Needs Direction and Oversight

An organization can purchase modern protection tools, hire skilled specialists, and deploy numerous technical processes, yet still face severe risks if no one decides which information needs priority protection, what level of risk is acceptable, who is accountable for exceptions, and how leadership will monitor the outcomes.

For example, an enterprise stores customer data on a cloud platform. The business unit wants to grant access to a partner to shorten order processing times. The IT department is concerned about overly broad data sharing. The legal department needs to determine data protection obligations. If each department makes independent decisions based on its own goals, the organization may both slow down business operations and expose data. The organization needs a mechanism to establish shared objectives, decision-making authority, accountability, and oversight methods.

That is the role of **security governance (quản trị an toàn thông tin)**. Governance helps leadership direct how the organization protects information, assign accountability, make risk decisions, and verify whether those decisions are executed effectively.

In the **SECURITY_GOVERNANCE_RISK** module, this content establishes the foundation for identifying assets, defining risk appetite, assessing impact, selecting response measures, and monitoring residual risk. Those activities must be tied to policies, clear accountability, and sufficiently reliable evidence to support management decisions and audits.

## 1. The Concept of Security Governance

Security governance is the system of principles, structures, roles, decision-making rights, policies, and oversight activities that an organization uses to direct and control information security.

This system helps the organization answer fundamental questions:

- **What objectives need to be achieved?** How must information security support the organization's mission, services, customers, and strategy?
- **What needs to be protected?** Which information assets, systems, processes, and third-party relationships are critical to operations?
- **What level of risk is acceptable?** How much disruption, financial loss, reputational harm, or legal impact is the organization willing to bear?
- **Who has authority and accountability?** Who approves policies, who owns risks, who implements measures, and who provides independent oversight?
- **How do we know protection is effective?** What reports, metrics, assessment results, and evidence does leadership need to adjust decisions?

Information security governance is not a single meeting or an isolated policy document. It is how an organization sets direction, delegates accountability, makes decisions, and exercises oversight across its operations.

### How Do Governance, Management, and Operations Differ?

These three layers of activity are closely related but answer different questions:

| Activity Layer | Primary Question | Example |
| --- | --- | --- |
| Governance | What outcomes must the organization achieve, what risks does it accept, and who is accountable? | Leadership approves risk appetite, the information security policy, and reporting mechanisms. |
| Management | How is direction translated into programs, budgets, and plans? | The CISO and departments develop risk treatment plans, allocate resources, and track progress. |
| Operations | How is day-to-day work executed? | Technical teams configure access permissions, monitor alerts, patch vulnerabilities, and handle incidents. |

For example, leadership decides that customer data is a critical asset and requires every access grant to have owner approval. That is governance direction. Management designs the provisioning workflow and sets turnaround time targets. The operations team configures systems, provisions access per approvals, and retains logs. Having only technical configuration without direction and accountable parties makes it difficult for the organization to demonstrate that its approach aligns with the accepted level of risk.

## 2. Why Does an Organization Need Security Governance?

**Aligning information security with organizational objectives.** Protection measures must fit the services, data, customers, and criticality of each operation. Governance helps prevent spreading investment thinly across low-impact controls while critical assets remain inadequately protected.

**Clarifying accountability and decision-making authority.** When a risk arises, the organization needs to know who assesses it, who proposes treatment, who has the authority to accept residual risk, and who tracks commitments. Clear accountability ensures decisions are made at the right level and at the right time.

**Prioritizing resources based on risk.** Budget, staffing, and time are always limited. Governance provides a basis for comparing impact, urgency, and treatment cost, thereby selecting a sound investment order.

**Creating consistency across departments.** Shared policies and principles enable units to apply compatible protection approaches while allowing exceptions to be reviewed and approved in a controlled manner.

**Supporting compliance and building trust.** An organization needs to demonstrate that it understands its obligations, has assigned accountable parties, and is controlling the relevant risks. Customers, partners, regulators, and auditors may require evidence of these commitments.

**Increasing adaptability and resilience.** Technologies, threats, vendors, and business models change continuously. Oversight mechanisms help detect when old assumptions no longer hold and adjust policies or investment levels in time.

## 3. Foundational Principles

A sound governance mechanism typically reflects the following principles:

1. **Strategic alignment:** information security objectives derive from the organization's business goals, services, and obligations.
2. **Risk-based approach:** protection levels and treatment priorities reflect likelihood and consequences for the organization.
3. **Clear accountability:** every significant decision and risk has an accountable party.
4. **Proportionality:** controls must fit asset value, potential impact, legal requirements, and feasibility.
5. **Verifiability:** decisions, approvals, exceptions, and oversight results must leave appropriate evidence.
6. **Continuous improvement:** policies and controls are reviewed when the organization, technology, risks, or obligations change.

These principles help avoid two extremes: over-protecting to the point of impeding operations, or accepting risk without clearly understanding the consequences and accountability.

## 4. Key Components of a Governance System

### 4.1. Direction, Objectives, and Strategy

Leadership defines the outcomes that information security must support. Objectives should tie to what the organization wants to maintain or protect, such as service continuity, data accuracy, confidentiality of customer information, ability to meet obligations, or supply chain reliability.

Objectives must be clear enough to translate into plans and be tracked. For example, an objective to "protect critical data" needs to be specified through data scope, owners, access requirements, retention periods, backup methods, and verification procedures.

### 4.2. Organizational Structure and Roles

Governance must determine who proposes, who approves, who executes, who oversees, and who is informed. Depending on organizational size, roles may be held by an individual or a group, but responsibilities must be delineated.

| Role | Common Responsibilities |
| --- | --- |
| Board of directors or highest leadership level | Set direction, oversee critical risks, review the adequacy of the information security program, and require accountability. |
| Executive management | Translate direction into priorities, budgets, objectives, and cross-functional decisions. |
| Information security committee or risk council | Coordinate cross-departmental issues, review reports, resolve conflicts, and escalate decisions to the proper authority. |
| CISO or head of information security | Provide expert advice, build the program, consolidate situational reports, and propose risk management measures. |
| Asset or process owner | Determine asset value, protection requirements, and authorized users. |
| Risk owner | Take responsibility for monitoring a risk, selecting or proposing a response option, and reporting residual risk. |
| IT and operations teams | Implement, maintain, and record the operation of assigned controls. |
| Legal, privacy, and compliance | Advise on obligations and assess the impact of legal, contractual, or internal regulatory requirements. |
| Internal audit or independent assurance function | Independently evaluate the design and effectiveness of governance, risk management, and controls. |
| Employees and third parties | Comply with applicable requirements, protect information within their scope of work, and report issues as required. |

**The asset owner and the risk owner do not have to be the same person.** The asset owner focuses on the asset's value and protection requirements. The risk owner is accountable for a situation that could affect objectives. In practice, both roles may be assigned to the same person if it fits the organizational structure and authority.

An important principle is that responsibility for managing risk typically rests with the unit owning the affected operation. The information security department provides specialist support and program oversight; it cannot replace the accountability of leadership or operational owners.

### 4.3. Policies and Regulatory Framework

Policies translate leadership direction into requirements the organization can apply. A documentation hierarchy typically includes these tiers:

| Document Type | Purpose | Example |
| --- | --- | --- |
| Policy | States organization-wide commitments, principles, scope, and mandatory requirements. | Information security policy, information classification policy. |
| Standard | Sets specific and uniform requirements to implement a policy. | Password, encryption, and server configuration standards. |
| Procedure | Describes the sequence, roles, and control points when executing work. | Access provisioning, modification, and revocation procedures. |
| Guideline | Provides recommendations or suitable implementation approaches in specific situations. | Secure remote work guidelines. |

A useful policy must define its scope of application, accountable owner, core requirements, approval authority, exception handling, verification mechanism, and review cycle. Documents must be communicated to those who need to follow them and updated when context changes.

### 4.4. Risk Governance

Governance establishes how the organization makes risk decisions. Risk assessment and treatment activities provide the information needed to ground those decisions.

A basic workflow includes:

1. Identify assets, processes, data, and objectives requiring protection.
2. Identify threats, vulnerabilities, and scenarios that could cause harm.
3. Analyze likelihood and impact according to an agreed methodology.
4. Compare results against the organization's risk criteria and risk appetite.
5. Select a treatment option: mitigate, avoid, transfer, or accept the risk.
6. Assign owners, resources, deadlines, and tracking metrics.
7. Evaluate residual risk after applying measures and report according to authority.

**Risk appetite** expresses the type and amount of risk an organization is willing to accept in pursuit of its objectives. **Risk tolerance** specifies acceptable thresholds that can be used to monitor and trigger action. Both concepts must be interpreted in context; a single figure across all risk types is rarely useful enough.

For example, an organization may accept brief downtime on a test system while setting a very low threshold for exposing customer personally identifiable information (PII). When risk exceeds thresholds, there must be an escalation mechanism and an authorized decision-maker. Risk acceptance must document the rationale, scope, approver, review deadline, and conditions requiring re-evaluation.

### 4.5. Resources and Capabilities

Direction is ineffective without staffing, budget, knowledge, and tools. Leadership needs to consider specialist capabilities, training, workload distribution, vendor dependencies, and the ability to sustain controls. Resource allocation should be based on the criticality of objectives and the risks to be addressed.

### 4.6. Measurement, Monitoring, and Assurance

Governance requires reliable information to know whether the program is meeting its objectives. Organizations can combine:

- **KPIs (Key Performance Indicators):** show how well an activity or control is performed, e.g., percentage of employees completing mandatory training.
- **KRIs (Key Risk Indicators):** show risk exposure or trends, e.g., number of critical systems with overdue critical vulnerabilities.
- **Incident and loss reports:** show events that occurred, impact levels, root causes, and lessons learned.
- **Assessments and audits:** provide evidence on the design, implementation, and effectiveness of controls.

Metrics must tie to decisions. If a metric increases or crosses a threshold, the report must indicate who needs to act, by when, and which level must be notified. Counting policies or purchased tools is insufficient to prove that risk has been reduced.

### 4.7. Culture and Communication

Policies are only effective when stakeholders understand and apply them. Leadership needs to communicate expectations, encourage early issue reporting, enable staff to ask questions, and ensure departments coordinate when business goals conflict with protection requirements. Information security culture is shaped through daily decisions and behaviors, not just periodic training courses.

## 5. Decision-Making Authority and Accountability

A governance system must clearly specify which types of decisions are made at which level. For example:

- Leadership approves strategy, organization-wide policies, risk appetite, and risk acceptance cases exceeding standard authority.
- Operational or risk owners decide on options within their assigned budget and authority.
- The CISO or specialist function proposes standards, evaluates adequacy, and reports issues needing attention.
- Operations teams execute approved measures and record results.
- Audit or independent assurance functions assess whether mechanisms are designed and operating as intended.

A RACI matrix can help describe responsibilities:

- **R (Responsible):** the person who directly performs the work.
- **A (Accountable):** the person ultimately accountable with authority to approve the outcome.
- **C (Consulted):** those who need to be consulted.
- **I (Informed):** those who need to be informed.

Illustrative example for approving a data access exception:

| Task | Data Owner | CISO / InfoSec | Unit Manager | Operations Team |
| --- | --- | --- | --- | --- |
| State the need and scope of the exception | R | C | A | I |
| Assess risk and compensating controls | C | R | A | C |
| Approve exception within authority | C | C | A | I |
| Configure and record the change | I | C | A | R |
| Monitor, review, and close the exception | R | C | A | R |

This matrix is only an example. Organizations must adapt it to their structure, delegation of authority, and risk level. For decisions with high impact or exceeding thresholds, approval authority must be escalated to an appropriate level; proposers and approvers should also be separated where doing so reduces conflicts of interest.

## 6. Governance Operating Cycle

Information security governance is a continuous cycle:

1. **Understand context:** identify objectives, assets, stakeholders, obligations, and changes that may affect risk.
2. **Set direction:** approve objectives, policies, risk appetite, assessment criteria, and authority.
3. **Assign and resource:** allocate owners, budgets, staffing, deadlines, and reporting requirements.
4. **Implement and manage:** units conduct risk assessments, apply controls, and run processes.
5. **Monitor and challenge:** leadership reviews metrics, incidents, exceptions, assessment results, and residual risk; demands explanation when outcomes deviate from targets.
6. **Adjust and improve:** update policies, priorities, resources, or risk appetite when evidence shows change is needed.

This cycle must run at multiple cadences. Some operational metrics are tracked daily or weekly; critical risks may be reviewed in periodic meetings; policies and strategy are reviewed on a scheduled cycle or upon major changes. Frequency must match the pace of change and the impact level of the risk.

## 7. Practical Scenario: Granting Partner Access to Customer Data

An enterprise wants to give a logistics partner access to part of its order data to reduce processing time. The data may include name, phone number, delivery address, and order status. Governance steps can be applied as follows:

**Step 1 — Define objectives and assets.** The business unit describes the expected benefit; the data owner identifies the data fields to share, purpose of use, and sensitivity level.

**Step 2 — Identify risks and obligations.** Relevant teams examine the likelihood of the partner accessing beyond scope, account compromise, data retention beyond purpose, or delayed incident notification. Legal and privacy functions advise on applicable obligations.

**Step 3 — Compare against risk appetite.** If sharing PII has a high impact, the decision must meet the corresponding approval threshold. The organization should not treat time-saving benefits as an automatic justification to accept any level of risk.

**Step 4 — Select options and assign accountability.** The organization can restrict data fields, grant access only for the needed duration, use dedicated accounts, require strong authentication, log access, and specify partner obligations in the contract. A risk owner is assigned to monitor execution.

**Step 5 — Approve and retain evidence.** Records must capture the purpose, data scope, assessment results, measures, approver, duration, and conditions for revoking access.

**Step 6 — Monitor and review.** The organization monitors access activity, incidents, condition violations, and exception expiration. When the contract ends or the processing purpose changes, access rights must be reviewed and revoked appropriately.

This scenario shows that governance helps departments make a well-founded decision. The information security department provides assessments and solutions; the operational owner and authorized level are accountable for the business decision and accepted risk.

## 8. Evidence for Governance Activities

Governance must leave an adequate trail so authorized personnel, auditors, or stakeholders can understand how decisions were made and what the outcomes were. Common evidence types include:

| Evidence | What Can It Demonstrate? |
| --- | --- |
| Charter or decision establishing the council/committee | Oversight structure, membership, scope, and authority. |
| Approved policies and version history | Requirements ratified, approver, and effective date. |
| Meeting minutes and decisions | Issues reviewed, choices made, and accountable parties. |
| Asset inventory and risk register | Scope of assets, risks, owners, severity levels, and treatment status. |
| Risk acceptance and exception records | Rationale, scope, authority, expiration, and review conditions. |
| Risk treatment plans | Measures, resources, owners, timelines, and expected outcomes. |
| KPI, KRI, and incident reports | Trends, target achievement, threshold breaches, and required actions. |
| Audit findings and remediation tracking | Findings, impact severity, owners, and closure evidence. |
| Training and communication records | Requirements were disseminated and relevant groups were instructed. |

A record is valuable when its content is complete, its source is clear, it is timestamped, it identifies an accountable party, and it is traceable. The organization must also protect the integrity and access rights of this evidence itself.

## 9. Common Mistakes

- **Treating information security as solely an IT matter.** Risks often stem from business decisions, people, vendors, and processes; leadership and operational owners must participate.
- **Having policies without anyone executing them.** Documents must be accompanied by roles, resources, guidance, communication, and verification mechanisms.
- **Failing to define risk appetite.** Without criteria, units easily assess the same situation differently and struggle to know when to escalate to senior leadership.
- **Accepting risk verbally.** Decisions lacking scope, rationale, approver, and expiration are difficult to track or audit.
- **Measuring activities instead of outcomes.** The number of training courses or deployed tools does not by itself prove that risk has decreased.
- **Failing to review decisions.** Risks can change when systems, vendors, data, or business models change.
- **Lack of independence in oversight.** Those who execute controls should not be the sole source of assurance regarding the effectiveness of those same controls.

## 10. Self-Check for a Security Governance Mechanism

When reviewing an organization, try answering the following questions:

1. Are information security objectives tied to the organization's operational goals and critical assets?
2. Who has the authority to approve policies, risk appetite, and residual risk acceptance?
3. Does every critical risk have an owner, a treatment plan, a deadline, and a reporting mechanism?
4. When metrics breach thresholds or an incident occurs, who must act and to what level is the decision escalated?
5. Does the organization have evidence to trace policies, approvals, exceptions, monitoring results, and corrective actions?
6. Are decisions reviewed when context or risk levels change?

If any question cannot be answered clearly, that is a sign the governance mechanism needs clarification or reinforcement.

## Conclusion

Security governance establishes how an organization directs, delegates authority, holds accountability, and oversees information security. It connects leadership objectives with risk management activities and daily operations. An effective governance mechanism helps the organization know which assets to prioritize for protection, what level of risk is acceptable, who has decision-making authority, and what evidence demonstrates that commitments are being fulfilled.

When these foundations are clear, asset identification, impact assessment, response selection, and residual risk monitoring can proceed consistently, with accountable parties, serving both management decisions and audits.
