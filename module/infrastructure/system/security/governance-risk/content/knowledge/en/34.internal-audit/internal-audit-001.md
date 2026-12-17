# Role of Internal Audit

Internal audit is an independent, objective assurance and advisory activity designed to add value and improve an organization's operations. Internal audit helps an organization accomplish its objectives by bringing a systematic, disciplined approach to evaluating governance, risk management, and control. In information security risk governance, internal audit provides an independent perspective on whether the organization appropriately identifies, assesses, treats, monitors, and reports risks.

Internal audit does not manage risks on behalf of management, does not own controls, and does not decide risk acceptance on behalf of authorized decision-makers. Executive management and business units are responsible for designing, implementing, and operating risk management and controls. Internal audit independently evaluates the quality of those activities, reports findings, and tracks remediation.

In the **SECURITY_GOVERNANCE_RISK** module, internal audit helps the board of directors, audit committee, and executive management understand whether policies, risk appetite, roles, processes, treatment measures, and control evidence are operating as intended. This activity connects information security risk governance with accountability, continuous improvement, and enterprise-level oversight.

## 1. What is internal audit?

Internal audit is a function within an organization that performs independent evaluations of activities, processes, systems, and decisions. This activity may provide:

- **Assurance (assurance services):** providing evidence-based evaluations of the adequacy and effectiveness of governance, risk management, and control.
- **Advisory (advisory services):** advising, sharing expertise, or supporting improvement without assuming management responsibility on behalf of executive management.

For example, internal audit may assess whether the privileged access approval process was appropriately designed and operated effectively during the period. Internal audit may also advise on risks to consider when the organization builds a new process, provided the advisory role does not impair independence when performing subsequent assurance engagements.

### 1.1. Objectives of internal audit

The core objective is to help the organization obtain reasonable assurance that:

- governance and oversight mechanisms support objectives;
- material risks are identified and managed;
- controls are appropriately designed, implemented, and operated;
- resources are used responsibly;
- governance information and reporting are reliable;
- the organization complies with legal, regulatory, contractual, and policy obligations;
- deviations and weaknesses are detected, reported, and addressed;
- significant decisions are well-founded and made within proper authority.

In information security, the objective is not merely checking technical tools. Audits must examine governance, accountability, capability, processes, vendors, data, architecture, incident response, and resilience.

### 1.2. How internal audit creates value

Internal audit can create value by:

1. providing an independent perspective on risks that management may not yet have seen;
2. detecting controls that exist only on paper but do not operate in practice;
3. identifying root causes of recurring deviations;
4. assessing whether risk acceptance decisions were made with proper authority and remain appropriate;
5. identifying cross-unit weaknesses or vendor dependencies;
6. tracking remediation and verifying outcomes;
7. helping the board of directors oversee the quality of governance and controls.

The value of an audit does not lie solely in the number of findings. A good audit helps accountable owners understand causes, impact, and necessary actions.

## 2. Distinguishing internal audit from management and control functions

Internal audit has a different role from risk management, information security, compliance, and operations units.

| Function | Primary responsibility | Example in information security |
|---|---|---|
| Executive management and business units | Own risks, make decisions, and ensure controlled operations | Service owner decides how to treat service risks |
| Operations / IT | Design, implement, and operate controls | System administrators provision/revoke access, patch, and perform backups |
| CISO and information security team | Provide expertise, policies, guidance, and information security oversight | Establish access standards, monitor threats, and coordinate response |
| Risk management / GRC | Coordinate methodology, aggregate risks, track appetite, and report | Maintain risk register, appetite, limits, and acceptance workflows |
| Compliance / Legal | Advise on and monitor legal, regulatory, and contractual obligations | Identify data protection and incident notification obligations |
| Internal audit | Independently evaluate governance, risk, and controls | Independently test access management, risk treatment, and evidence |
| External audit / assurance | Provide external assurance according to assigned scope and criteria | Financial statement audit or independent assessment of specific controls |

Internal audit may engage with these functions and use the results of their work after evaluating reliability and scope. However, internal audit remains solely responsible for its own audit conclusions.

### 2.1. The Three Lines Model

The Three Lines Model clarifies how governance, management, and assurance roles coordinate:

- **Governing body:** the board of directors or governing body overseeing the organization, setting direction, and requiring accountability.
- **First line:** management and units directly delivering products and services, operating processes, and owning risks.
- **Second line:** specialist functions such as risk management, information security, compliance, and control that support, monitor, challenge, and provide expertise to management.
- **Third line:** internal audit providing independent and objective assurance over governance, risk management, and control.

These roles coordinate with each other, but responsibilities are not blurred. The first line is responsible for managing operations and risks; the second line supports and monitors; the third line independently evaluates how the preceding roles fulfill their responsibilities.

~~~mermaid
flowchart TB
    GB[Board of Directors / Audit Committee]
    M[Executive Management and Management]
    F1[First line: Business and Operations Units]
    F2[Second line: Risk / CISO / Compliance]
    IA[Third line: Internal Audit]
    EXT[External Assurance Providers]
    GB -->|Direction and oversight| M
    M --> F1
    M --> F2
    F1 <-->|Support, monitoring, challenge| F2
    IA -->|Independent assurance| GB
    IA -.->|Coordination and information sharing| F1
    IA -.->|Coordination and information sharing| F2
    EXT -.->|Supplemental assurance| GB
~~~

The model is a way to interpret roles, not a mandatory organizational chart. Actual structures may vary, but the principles of management accountability and independent assurance must be preserved.

### 2.2. Internal audit does not own controls

Internal audit should not:

- approve access rights or approve changes on behalf of owners;
- operate monitoring systems or perform backups;
- manage the risk register on behalf of GRC;
- decide risk appetite or accept residual risk;
- design and implement remediation measures that it will subsequently have to audit itself;
- assume compliance responsibility on behalf of executive management.

If internal audit participates in design advisory, its role and boundaries must be clearly documented. Executive management still decides, owns, and remains accountable for the chosen solution.

## 3. Independence and objectivity

Independence and objectivity are the foundation enabling internal audit to deliver credible conclusions.

- **Independence:** the positioning and governance mechanisms of the audit function allow it to perform its work without undue interference.
- **Objectivity:** auditors maintain an impartial, unbiased attitude and do not allow personal interests or pressure to influence their judgment.

### 3.1. Reporting lines

To safeguard independence, the Chief Audit Executive (CAE) needs a direct functional reporting line to the board of directors or audit committee in accordance with the organization's governance structure. Administrative reporting lines may support day-to-day operations, but must not impair internal audit's access, scope, budget, or reporting authority.

The audit committee or governing body may oversee:

- approving the internal audit charter;
- reviewing the risk-based audit plan;
- discussing budget, staffing, and capabilities;
- appointing, evaluating, and replacing the CAE in accordance with governance mechanisms;
- receiving reports on significant findings and resource constraints;
- meeting privately with the CAE when needed;
- monitoring cases where executive management accepts risks beyond permitted levels or fails to address significant findings.

### 3.2. Threats to objectivity

| Threat | Manifestation | Safeguards |
|---|---|---|
| Self-review | Auditor evaluates work they previously designed or operated | Assign someone else, perform independent review, or apply an appropriate cooling-off period |
| Familiarity | Overly close relationships with the auditee reduce skepticism | Rotate personnel, perform quality reviews, and disclose relationships |
| Pressure / intimidation | Management exerts pressure to drop findings or alter conclusions | Direct reporting mechanism to the CAE and audit committee |
| Self-interest | Auditor has related financial or career interests | Disclose conflicts and reassign work |
| Bias | Conclusions are influenced by preexisting assumptions or viewpoints | Corroborate evidence, challenge assumptions, and apply quality supervision |

### 3.3. Role conflicts in advisory work

Internal audit may provide advisory input on controls, risks, or process design. However, it must avoid assuming management responsibilities such as deciding solutions, selecting vendors, configuring controls, or accepting risks. If previously involved in advising on a domain, the CAE must assess and apply objectivity safeguards before assigning an assurance engagement in that domain.

### 3.4. Right of access

The internal audit charter must define appropriate access to records, systems, personnel, assets, and information needed to perform engagements, while complying with confidentiality, privacy, and legal requirements. If access is restricted, internal audit must document the scope impact and report it to the appropriate authority.

## 4. Internal Audit Charter

The internal audit charter is a formal document defining the purpose, authority, responsibility, scope, and positioning of the internal audit function. The charter must be approved by the appropriate governing body and reviewed periodically.

The charter typically defines:

- purpose and commitment to comply with applicable professional standards;
- scope of assurance and advisory activities;
- functional and administrative reporting lines;
- authority to access records, systems, assets, and personnel;
- authority for direct communication with the board / audit committee;
- responsibilities of the CAE and auditors;
- principles of independence, objectivity, confidentiality, and ethics;
- handling of conflicts of interest and scope limitations;
- coordination mechanisms with other assurance providers;
- responsibility for reporting significant findings and tracking actions.

The charter helps business units understand what internal audit is authorized to do and which responsibilities remain with executive management. If the charter is unclear, the audit function may be restricted or expected to perform inappropriate management tasks.

## 5. Role of internal audit in governance-risk

Internal audit evaluates whether information security risk governance components operate coherently and support business objectives.

### 5.1. Governance and oversight

Internal audit may examine whether:

- the board receives appropriate and timely risk information;
- roles, authorities, and responsibilities are clearly defined;
- policies are approved, communicated, and reviewed;
- significant decisions are recorded and traceable;
- units have effective reporting, escalation, and oversight mechanisms.

### 5.2. Risk management

Audit topics may include:

- risk identification, classification, and assessment methodology;
- completeness and currency of the risk register;
- appropriateness of appetite, tolerance, and limits;
- inherent risk and residual risk assessments;
- selection and tracking of risk treatment;
- risk acceptance process and approval authority;
- risk aggregation, propagation, and concentration risk;
- monitoring of metrics and risk reporting.

Internal audit evaluates how the organization manages these elements; it does not set appetite levels or approve risk acceptance on behalf of authorized decision-makers.

### 5.3. Information security controls

Scope may include:

- identity and access management;
- privileged accounts and segregation of duties;
- configuration, change, and vulnerability management;
- data protection, encryption, and key management;
- logging, monitoring, and detection;
- backup, recovery, and business continuity;
- incident response and notification;
- vendor and supply chain management;
- secure software development and deployment;
- endpoint and network infrastructure management.

### 5.4. Compliance and accountability

Internal audit may evaluate mechanisms for identifying obligations, tracking regulatory changes, managing exceptions, retaining evidence, and reporting deviations. Audit conclusions must state the scope and criteria applied; internal audit does not replace regulators or legal counsel.

## 6. Risk-based audit planning

The internal audit plan should focus on areas with high risk, materiality, or significant change, rather than merely repeating a fixed inspection schedule.

### 6.1. Building the audit universe

The audit universe is the catalog of units, processes, systems, programs, services, and topics that can be audited. In governance-risk, the catalog may include:

- information security governance and strategy;
- enterprise risk governance and appetite;
- asset management and data classification;
- identity, access, and privileged accounts;
- infrastructure, cloud, and shared platforms;
- change, configuration, and vulnerability management;
- incident response and recovery;
- vendors and third parties;
- privacy and compliance;
- evidence management and control reporting.

The audit universe must be updated when new services, architectural changes, mergers/acquisitions, new vendors, or major shifts in the threat landscape occur.

### 6.2. Assessing audit priority

The CAE may consider:

- inherent and residual risk levels;
- criticality of assets and services;
- financial, customer, legal, and reputational impact;
- rate of technological, process, and organizational change;
- prior audit results and unremediated findings;
- incidents, near-miss events, and threat trends;
- vendor dependency and concentration levels;
- board and executive management areas of concern;
- time elapsed since the last audit;
- results of work performed by other assurance functions.

Prioritization should not rely solely on risk scores in the risk register. Internal audit may need to independently examine the quality of management's assessments, especially when there are signs of risk underestimation or incomplete data.

### 6.3. Flexible planning

Annual or multi-year plans must be adjusted when context changes. A serious incident, an actively exploited vulnerability, a vendor change, or a systemic finding may require an unscheduled audit.

The plan should state scope, objectives, resources, timeline, specialist capabilities, and rationale for prioritization. If resources are insufficient to cover material risks, the CAE must report that limitation to the governing body.

## 7. Process of an internal audit engagement

An audit engagement typically consists of phases from defining objectives to tracking remediation.

~~~mermaid
flowchart TD
    A[Planning and topic selection] --> B[Kickoff and scoping]
    B --> C[Risk and criteria assessment]
    C --> D[Audit program design]
    D --> E[Evidence collection and testing]
    E --> F[Evaluation of findings and causes]
    F --> G[Discussion and fact confirmation]
    G --> H[Reporting conclusions and recommendations]
    H --> I[Tracking remediation actions]
    I --> J[Verification and finding closure]
~~~

### Step 1. Define objectives

Objectives must state what the audit aims to evaluate. For example: "Evaluate whether the privileged access management process is designed and operated to grant only appropriate access, review it periodically, and revoke it on time."

### Step 2. Define scope

Specify units, systems, environments, period, account types, processes, and boundaries. The scope must be clear enough for the auditee to understand what is covered and for internal audit to reach appropriate conclusions.

### Step 3. Define criteria

Criteria may be drawn from internal policies, procedures, contracts, legal obligations, standards, or control frameworks accepted by the organization. The version and applicability of criteria must be identified.

### Step 4. Assess risks and design the program

Identify what could go wrong, key controls, evidence to collect, and testing methods. The audit program must map each procedure to an objective and a risk.

### Step 5. Collect evidence

Document inspection, interviews, observation, data analysis, sampling, configuration checks, and reperformance may be used. Evidence must be sufficient, appropriate, relevant, and traceable.

### Step 6. Evaluate findings

Compare actual conditions against criteria, identifying causes and impacts. Distinguish verified facts from assumptions or opinions.

### Step 7. Discuss with the auditee

Confirm factual accuracy, understand context, and allow management to respond. Discussion does not mean the auditee has the right to remove an evidence-backed finding.

### Step 8. Report

The report states objectives, scope, methodology, conclusions, findings, priority levels, causes, and agreed management actions or responses. Significant findings must be reported through the escalation mechanism.

### Step 9. Follow up and verify

Internal audit tracks progress, inspects remediation evidence, and verifies that actions have addressed root causes and reduced risk. Do not close a finding merely because a unit reports that a ticket has been completed.

## 8. Audit findings and recommendations

A good audit finding must clearly describe the gap between requirements and actual practice, why the gap occurred, and what consequences may result.

| Component | Question | Example |
|---|---|---|
| Criteria | What should happen? | Privileged accounts must be reviewed quarterly |
| Condition | What actually happened? | Several vendor accounts lacked review evidence for two quarters |
| Cause | Why did the deviation occur? | Account inventory lacked owners and the review workflow did not cover external accounts |
| Effect/Risk | What could the deviation cause? | Unnecessary privileges may persist and be abused |
| Recommendation/Action | What needs to be done to address the cause? | Complete the inventory, assign owners, automate review reminders, and verify revocation |

### 8.1. Distinguishing recommendations from management actions

Internal audit may issue recommendations or require management to develop an action plan. Executive management decides how to remediate, assigns owners, and takes accountability for implementation. Internal audit evaluates whether the plan addresses the cause and risk, then verifies the results.

If management chooses to accept the risk instead of implementing a recommendation, the decision must be routed to the proper approval authority. The CAE must evaluate whether the accepted risk level exceeds appetite or limits and report unresolved issues to the appropriate governing level.

### 8.2. Rating finding severity

Finding severity may be based on:

- likelihood and level of impact;
- scope of affected assets, data, and services;
- legal or contractual obligations;
- propagation potential and concentration level;
- duration the weakness has existed;
- recurrence or systemic nature;
- effectiveness of compensating controls.

The rating scale must be defined in the audit methodology. Do not assign a "high" rating solely because a finding relates to cybersecurity, or a "low" rating solely because no incident has occurred yet.

## 9. Role of internal audit in information security topics

Internal audit can audit multiple layers of an information security program.

| Topic | Audit focus | Evidence that may be examined |
|---|---|---|
| Governance | Roles, policies, oversight, and reporting | Charter, meeting minutes, risk reports, decisions |
| Risk management | Identification, assessment, appetite, and treatment | Risk register, methodology, acceptance records, treatment plans |
| Identity and access | Provisioning, reviews, revocation, privileged access | Tickets, logs, account lists, approvals, and review evidence |
| Vulnerability management | Scanning, triage, prioritization, and remediation | Scan reports, SLAs, exceptions, tickets, and retesting |
| Change management | Approval, testing, deployment, and rollback | Change requests, approvals, test results, deployment logs |
| Incident response | Detection, classification, coordination, and lessons learned | Incident records, timelines, notifications, exercises, and CAPA |
| Backup and recovery | Scope, copy protection, and recovery | Backup logs, restore tests, RTO/RPO, and exercise reports |
| Third-party risk | Due diligence, contracts, monitoring, and service exit | Due diligence files, SLAs, assurance reports, exit plans |
| Data protection | Classification, access, encryption, and retention | Data inventory, configurations, logs, privacy assessments |
| Evidence management | Completeness, appropriateness, integrity, and traceability | Evidence register, sources, metadata, access rights, and history |

### 9.1. Auditing the risk acceptance process

Internal audit may verify whether:

- the acceptance decision is tied to a specific residual risk;
- the risk level was assessed according to the approved methodology;
- the approver has the proper authority;
- legal and contractual obligations were reviewed;
- the decision has clear scope, expiration, and conditions;
- an owner, metrics, and review triggers exist;
- expired or threshold-breaching decisions are addressed.

Internal audit does not sign on behalf of approvers and does not decide which risks are accepted. Audit's role is to assess process adequacy and adherence to decisions.

### 9.2. Auditing vendors

Internal audit may evaluate vendor classification, pre-contract due diligence, access rights, performance monitoring, incident management, subcontractors, and exit plans. When relying on vendor assurance reports, audit must check scope, period covered, exceptions, and relevance to the services used by the enterprise.

## 10. Audit evidence and work quality

Audit conclusions must be supported by workpapers and appropriate evidence. Records must demonstrate what the auditor did, which sources were examined, which criteria were applied, and how conclusions were reached.

### 10.1. Collecting evidence

Common methods include:

- **Inquiry:** interviewing and questioning relevant personnel;
- **Observation:** observing a process or operation in action;
- **Inspection:** examining records, documents, configurations, and entries;
- **Reperformance:** independently re-executing a control step to verify results;
- **Data analysis:** analyzing data to find exceptions, trends, and anomalies;
- **Technical testing:** testing configurations, permissions, logs, or technical behavior within authorized scope.

Each method has limitations. Inquiry alone is insufficient to prove an activity took place; point-in-time observation does not prove performance across the entire period; sample testing requires an appropriate method and population.

### 10.2. Sufficient and appropriate evidence

Internal audit must evaluate:

- relevance to audit objectives;
- reliability of the source;
- completeness of the population and sample;
- accuracy and timeliness;
- authenticity and integrity;
- traceability and reproducibility.

If evidence is insufficient, auditors must expand procedures, find alternative sources, or qualify/limit conclusions. Definitive conclusions should not be drawn when evidentiary coverage is lacking.

### 10.3. Workpapers

Workpapers typically record:

- objectives, scope, and criteria;
- risks and controls evaluated;
- audit program and procedures;
- data sources, population, and sampling method;
- evidence collected and test results;
- findings, discussions, and management responses;
- conclusions, reviewer, and completion date.

Workpapers must be protected, access-controlled, retained, and disposed of in accordance with professional standards, laws, and organizational policies.

## 11. Reporting to the board and executive management

Internal audit must communicate results in a manner that helps recipients understand significance and decide on action.

A report may include:

- objectives, scope, period, and methodology;
- overall conclusion;
- significant findings and priority levels;
- root causes and impacts;
- management actions, owners, and due dates;
- overdue or recurring findings;
- scope limitations and resource constraints;
- risks accepted by management that may exceed thresholds;
- issues requiring governing body intervention.

### 11.1. Thematic and trend reporting

Beyond individual engagement reports, the CAE may synthesize cross-cutting trends:

- recurring findings across multiple units;
- common weaknesses in access management or vendor management;
- rate of overdue remediation actions;
- concentration of severe findings;
- prolonged or expired risk acceptance decisions;
- shifts in information security risks;
- audit plan coverage level.

Trend synthesis helps the board see systemic issues that an individual audit alone may not reveal.

### 11.2. Reporting unresolved issues

If executive management accepts a level of risk that the CAE believes exceeds appetite or limits, the CAE must discuss it with management and report it to the appropriate governing body when unresolved. Internal audit does not unilaterally overturn management decisions, but must communicate concerns and the impact of those decisions.

## 12. Tracking remediation and verifying finding closure

Follow-up ensures findings are addressed as committed and risk is actually reduced.

### 12.1. Action statuses

A tracking system may use statuses such as:

- Open: finding has been issued and not yet completed;
- Action planned: management has agreed on a plan;
- In progress: action is being implemented;
- Pending validation: unit reports completion, awaiting verification;
- Closed: internal audit has verified and accepted completion evidence;
- Overdue: past due date;
- Risk accepted/escalated: risk routed to the acceptance or escalation process per authority.

Status names depend on the management system, but "management reported done" must be distinguished from "internal audit verified."

### 12.2. Verifying remediation effectiveness

Internal audit must verify whether:

- the action was implemented across the full intended scope;
- the root cause was addressed rather than merely fixing symptoms;
- the new control operates and generates evidence;
- exceptions still remain;
- residual risk has changed as expected;
- policies, procedures, or training need updating.

If an action only fixes a single instance without addressing the systemic cause, the finding may not yet qualify for closure.

### 12.3. Overdue and recurring findings

Overdue or recurring severe findings may indicate insufficient resources, unclear accountability, unfeasible plans, or management under-prioritizing risk. Internal audit must analyze causes and report according to severity.

## 13. Coordinating with other assurance providers

An enterprise may have multiple assurance sources: risk management, compliance, information security, independent testing, external audit, certification bodies, and regulators. Coordination helps reduce duplication and identify gaps.

Internal audit may:

- build an assurance map;
- understand each party's scope, criteria, and methodology;
- evaluate competence, independence, and work quality;
- rely on appropriate results after checking reliability;
- identify areas lacking assurance;
- coordinate schedules and share information within permitted bounds.

Internal audit should not rely entirely on another party's results without evaluating scope, period, methodology, and quality. Responsibility for internal audit conclusions remains with the internal audit function.

## 14. Competence of internal auditors

Auditing governance-risk requires combining audit competence with understanding of technology, risk, and business operations.

Competencies may include:

- understanding governance, risk management, and internal control principles;
- skills in planning, interviewing, analyzing, and testing evidence;
- understanding information security, architecture, identity, data, and operations;
- understanding vendors, contracts, and compliance obligations;
- critical thinking, professional skepticism, and root cause analysis;
- communication, report writing, and handling disagreements;
- ethics, confidentiality, independence, and objectivity;
- using data analytics and appropriate audit tools.

The CAE must assess team competence and engage specialists when topics exceed current capabilities. Engaging specialists does not transfer responsibility for final conclusions away from internal audit.

## 15. Quality and improvement of the internal audit function

The internal audit function needs quality assurance and improvement mechanisms. Activities may include:

- ongoing supervision of engagements;
- review of workpapers and reports by experienced personnel;
- evaluating achievement of plan objectives;
- collecting feedback from stakeholders;
- tracking time, resources, and productivity;
- periodic internal assessments;
- independent external quality assessments per applicable professional standards;
- improvement plans and outcome tracking.

Quality metrics should not measure only the number of audits or number of findings. They should consider coverage of material risks, evidence quality, timeliness, usefulness of recommendations, effective remediation rate, and satisfaction consistent with independence.

## 16. Standards and reference frameworks

The organization must define the professional standards and audit criteria applied, while considering appropriate scope and versions.

| Reference framework | Role for internal audit |
|---|---|
| IIA Global Internal Audit Standards | Guides purpose, ethics, governance of the function, management, and performance of internal audit services |
| IIA Three Lines Model | Clarifies relationships among governing body, management, support/oversight functions, and internal audit |
| COSO Internal Control / ERM | Supports evaluation of internal control and enterprise risk management |
| ISO/IEC 27001 and ISO/IEC 27002 | Reference criteria when evaluating information security management systems and security controls |
| ISO/IEC 27005 | Reference for information security risk management |
| NIST CSF and NIST SP 800-53 | May serve as reference criteria for information security outcomes and controls |
| COBIT | Supports evaluation of IT governance and management |

Reference frameworks do not automatically become mandatory criteria. Internal audit must determine which criteria the organization has formally adopted, which apply by contract or regulation, and which are used solely for practice benchmarking.

## 17. Example: internal audit of the privileged access management process

An enterprise operates multiple critical systems and uses both internal staff and vendors to support operations. Policy requires privileged access to be approved, limited to job duties, monitored, and reviewed periodically.

### 17.1. Objectives and scope

Objective: assess whether the privileged access management process ensures access is granted with proper authority, used within necessary scope, monitored, and revoked in a timely manner.

Illustrative scope: critical production systems, internal administrator and vendor accounts, and access provisioning, modification, review, and revocation activities over a six-month period.

### 17.2. Audit procedures

- reconcile the privileged account inventory against the identity system and asset inventory;
- inspect access requests and provisioning approvals;
- sample access sessions and review logs;
- inspect periodic access review records;
- reconcile terminated/transferred personnel lists against revocation logs;
- examine emergency accounts and exceptions;
- interview system owners and observe the process.

### 17.3. Illustrative finding

**Criteria:** privileged accounts must have an owner, be approved, be reviewed on schedule, and be revoked when no longer needed.

**Condition:** several vendor accounts lacked a clear owner; review evidence did not cover all accounts; several privileges requested for revocation lacked completion confirmation logs.

**Cause:** the account inventory was out of sync between the identity system and vendor records; the review workflow did not cover service accounts and external accounts.

**Risk:** unnecessary privileges may persist longer than intended, creating unauthorized access paths and increasing blast radius if an account is compromised.

**Management action:** complete the inventory, assign owners, expand the workflow, set revocation SLAs, and reconcile logs after remediation.

### 17.4. Role of internal audit

Internal audit verifies evidence, assesses impact, discusses causes, and reports the finding. Executive management is responsible for selecting solutions, allocating resources, and implementing them. Internal audit tracks and retests after the unit reports completion.

If management proposes accepting residual risk because certain accounts cannot yet be revoked, the decision must go through the risk acceptance process and the proper approval level. Internal audit evaluates process compliance and reports if the accepted risk level does not align with appetite or limits.

## 18. Common pitfalls

- **Treating internal audit as risk owner:** asking auditors to operate the risk register or decide risk acceptance. Management accountability must remain with executive management.
- **Letting internal audit design and operate controls:** then auditing its own work. Independence and objectivity must be protected.
- **Focusing only on paper compliance:** ignoring operating effectiveness. Actual evidence and outcomes must be tested.
- **Planning solely by an old schedule:** failing to update when risks change. Plans must be risk-based and flexible.
- **Overly broad or vague audit scope:** making it hard to gather evidence and conclude. Objectives, systems, period, and criteria must be defined.
- **Using interviews as sole evidence:** basing conclusions on verbal statements. Corroborate with documents, logs, observation, or reperformance.
- **Recommendations addressing only symptoms:** causing findings to recur. Root cause analysis and effectiveness verification are required.
- **Closing findings on management attestation:** without verifying evidence. Internal audit must verify before closing.
- **Omitting scope limitations:** causing readers to interpret conclusions more broadly than supported by evidence. Limitations must be disclosed.
- **Failing to report risks exceeding thresholds:** preventing material issues from reaching governance. Escalation mechanisms are essential.
- **Relying entirely on external reports:** scope may not match. Quality and coverage must be assessed before reliance.
- **Measuring effectiveness by finding count:** incentivizing excessive audits without value. Measure coverage, quality, and remediation outcomes.

## 19. Assessment questions on the role of internal audit

When evaluating an internal audit function in governance-risk, one can check:

1. Does internal audit have an approved charter and clear scope?
2. Does the CAE have a functional reporting line sufficiently independent of executive management?
3. Does internal audit have necessary access to information and personnel?
4. Is there a mechanism to identify and manage conflicts of interest?
5. Are risk management, control operation, and independent assurance roles clearly separated?
6. Is the audit plan risk-based and updated when context changes?
7. Are objectives, scope, criteria, and audit programs documented?
8. Is evidence sufficient, appropriate, relevant, and traceable?
9. Do findings state criteria, condition, cause, and impact?
10. Does executive management assign owners and due dates for remediation actions?
11. Does internal audit verify effectiveness before closing findings?
12. Are significant issues and risks exceeding appetite reported to the appropriate level?
13. Are the quality and competence of the internal audit function evaluated and improved?

If questions regarding independence, access rights, or reporting of significant findings are not satisfied, internal audit's ability to provide objective assurance may be impaired.

## Conclusion

Internal audit provides independent assurance and advisory services on governance, risk management, and control. In governance-risk, this function helps evaluate whether roles, appetite, processes, treatment, risk acceptance, controls, and evidence are operating appropriately. The value of internal audit depends on a clear charter, independent reporting lines, objectivity, professional competence, reliable evidence, and remediation tracking mechanisms. Executive management remains accountable for managing risks and operating controls; internal audit independently evaluates, reports issues, and verifies improvements.
