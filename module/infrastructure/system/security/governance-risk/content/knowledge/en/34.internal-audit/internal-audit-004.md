# Audit Planning

Internal audit delivers value only when it focuses on the right issues, defines clear objectives, and gathers appropriate evidence. If the wrong scope is selected, critical systems are omitted, or sufficient competence is not assigned, an audit may consume time without helping the organization understand its risks. **Audit planning** is the process of determining what needs to be audited, why it needs auditing, what scope and criteria will be used, who will execute it, what resources are required, and how results will be reported.

In information security risk governance, internal audit provides independent assurance and appropriate advisory services on governance, risk management, and control. The audit plan must be grounded in an understanding of organizational objectives, assets, risks, technology changes, incidents, obligations, and prior monitoring results. Planning must also protect independence, avoid unnecessary duplication, and adapt when context changes.

This lesson presents two levels of planning: the annual or periodic overall internal audit plan, and the plan for an individual audit engagement. The two levels are linked but serve different decisions. The overall plan determines priorities and resource allocation; the engagement plan defines how a specific assignment will be executed.

## Learning objectives

After this lesson, learners can:

- Explain the purpose and principles of risk-based internal audit planning.
- Distinguish the overall audit plan from the individual engagement plan.
- Build and update an audit universe.
- Assess risks to establish priorities and develop an audit plan.
- Define objectives, scope, criteria, methodology, and resources for an audit engagement.
- Address independence, objectivity, competence, and dependencies during planning.
- Design an audit program, schedule, communication mechanism, and planning workpapers.
- Adjust the plan when significant risks or changes emerge.

## 1. What is audit planning?

**Audit planning** is the systematic preparation activity to define priorities, objectives, scope, approach, criteria, resources, and audit schedules. Planning keeps the audit team focused on matters meaningful to organizational objectives while providing a baseline to evaluate work progress and quality.

In internal audit, planning typically occurs at two levels:

| Planning level | Primary question | Common outputs |
|---|---|---|
| Overall audit plan | Which areas need auditing in the upcoming period, in what priority order, and with what resources? | Audit universe, risk assessment, annual or multi-year plan, resource reserve |
| Engagement plan | For a specific assignment, which objectives, scope, criteria, and procedures need to be tested? | Audit charter/engagement brief, objectives, scope, audit program, schedule, and assignments |

The two levels must be connected. An engagement enters the overall plan due to risk rationale or governance requirements. Upon starting the assignment, the audit team must investigate more deeply to confirm risks, refine objectives, and design appropriate procedures.

### 1.1. Purpose of planning

Planning helps to:

- **Focus on material risks:** prioritize systems, processes, or units capable of significantly affecting objectives.
- **Define the work:** clarify audit questions, scope, criteria, and expected deliverables.
- **Use resources rationally:** allocate personnel, skills, time, tools, and specialists.
- **Reduce surprises:** identify data limitations, dependencies, scheduling conflicts, and access issues early.
- **Protect independence:** detect conflicts of interest and define objectivity safeguards.
- **Establish communication baselines:** align expectations with leadership and the auditee.
- **Support tracking:** establish milestones, review checkpoints, and adjustment criteria.

### 1.2. Planning is not a formality

A plan that merely lists unit names and target dates does not adequately convey prioritization rationale or execution approach. The plan must explain why objects were selected, which risks will be examined, which objectives will be tested, and whether resources are sufficient.

Nor is the plan an immutable commitment. Emerging risks, severe incidents, system changes, leadership requests, or resource constraints can alter priority order. Changes must be evaluated, approved per governance mechanisms, and documented with rationale.

## 2. Principles of internal audit planning

Planning must be rooted in objectives and risks while preserving independence, objectivity, and a disciplined approach.

### 2.1. Risk-based approach

Audit resources are finite, whereas an organization has many systems and processes. Therefore, the plan must prioritize areas with high likelihood or significant impact on objectives, areas undergoing major change, areas with weak controls, or areas lacking independent assurance.

An area with a high risk score need not be audited the same way as another. Depending on the nature of the issue, a comprehensive audit, thematic audit, follow-up review, or specialist advisory engagement may be warranted.

### 2.2. Alignment with strategy and organizational context

The plan must consider:

- Strategic objectives and business model changes.
- Information assets, sensitive data, and critical services.
- Technology architecture, cloud, integrations, and vendors.
- Information security, privacy, and business continuity risks.
- Legal, contractual, standard, and customer requirement changes.
- Incidents, losses, complaints, and warning indicators.
- Prior audit, compliance inspection, and monitoring results.

The plan must reflect current risks rather than relying solely on last year's audit list.

### 2.3. Independence and objectivity

Internal audit needs positioning and reporting lines that support objective execution. Planners must examine whether an auditor previously designed, operated, or held management accountability for the activity being audited.

If a threat to objectivity exists, safeguards must be defined, such as assigning someone else, engaging an independent specialist, or disclosing and managing conflicts per policy. Auditors should not independently evaluate work they are personally responsible for operating without appropriate safeguards.

### 2.4. Adequacy and flexibility

The plan must cover critical domains over an appropriate cycle while retaining capacity to respond to unexpected events. If 100% of available resources are locked into fixed engagements, the audit function may fail to address emerging risks in time.

### 2.5. Coordination without losing independence

Internal audit may engage with risk management, compliance, information security, internal control, external audit, and oversight bodies to understand completed work and reduce duplication. However, relying on another party's results requires evaluating scope, competence, objectivity, and evidence quality. Responsibility for internal audit conclusions remains with the internal audit department.

## 3. Building the audit universe

The **audit universe** is a structured list of units, processes, systems, activities, or themes that may be reviewed in internal audit work. It serves as the foundation for risk assessment and plan development.

The audit universe is not limited to departments. In information security, objects may include:

- Identity and access management processes.
- Asset management, data classification, and data flows.
- Software development, change management, and deployment.
- Infrastructure, cloud, network, and endpoint operations.
- Vulnerability, patch, and secure configuration management.
- Incident monitoring, detection, response, and recovery.
- Backup, recovery, and business continuity.
- Vendor, outsourced service, and integration management.
- Privacy, data retention, and data disposal.
- Information security governance, policies, and risk management.

### 3.1. Defining object boundaries

An audit object must have a description clear enough to distinguish it from other objects. For example, "information security" is too broad; it can be divided into access management, vulnerability management, event monitoring, and incident response.

Each object may be described using:

| Field | Content |
|---|---|
| Object ID | Unique identifier |
| Name and description | Activity, system, or process under review |
| Owner | Unit or role accountable for management |
| Objectives | Business outcomes or obligations to achieve |
| Assets and data | Related information, technology, and data components |
| Dependencies | Related vendors, systems, units, or services |
| Key risks | Scenarios that could affect objectives |
| Existing controls and assurance | Existing management, monitoring, and assessment mechanisms |
| Last audit | Timing, scope, and results |
| Significant changes | Technology, staffing, process, or obligation changes |

### 3.2. Gathering information sources

The audit universe should be constructed from multiple sources:

- Org charts, process catalogs, and system catalogs.
- Asset inventories, data classifications, and architecture diagrams.
- Risk registers and risk treatment records.
- Control assessment results and continuous monitoring outputs.
- Incident reports, near misses, and remediation plans.
- Prior audit results and recommendation status.
- Strategic changes, technology projects, and vendor contracts.
- Legal obligations, contracts, and customer commitments.
- Discussions with leadership and process owners.

No single source should be treated as exhaustive. For instance, a system catalog may not reflect all SaaS services independently subscribed to by business units or data flows processed by vendors.

### 3.3. Maintaining the audit universe

The catalog must be updated when new systems, M&A, vendor changes, process changes, incidents, or obligation changes occur. Maintainers, update sources, and review cycles must be defined.

A good audit universe is traceable to objectives and risks. It helps the audit department identify coverage gaps, recently audited areas, and areas lacking independent assurance.

## 4. Risk assessment for prioritization

After defining the audit universe, the audit department assesses each object's risk to decide where to focus resources. This assessment serves audit planning; it may reference the organization's risk register but does not necessarily match management's risk scores identically.

### 4.1. Assessment factors

Commonly considered factors:

| Factor | Guiding questions |
|---|---|
| Business impact | If an incident occurs, which objectives, customers, or services are affected? |
| Likelihood | Are there indicators, trends, or conditions making an event likely? |
| Data sensitivity | What personal data, trade secrets, or critical data does the object process? |
| Degree of change | Are there new systems, major transformations, restructuring, or new vendors? |
| Complexity | Are there numerous integrations, platforms, environments, or dependent parties? |
| Control quality | Are controls designed and operated effectively? |
| Incident history | Have there been incidents, deviations, losses, or recurring findings? |
| Obligations | Are there significant legal, contractual, or supervisory requirements? |
| Time since last audit | Has it been long without independent review, or have changes occurred since the audit? |
| Other assurance levels | Is there independent monitoring reliable enough to supplement coverage? |

Factors must be tailored to context. Avoid mechanical scoring when factors differ in importance or input data is unreliable.

### 4.2. Scoring methodology

Organizations may use qualitative or quantitative scales. For instance, each factor is scored from 1 to 5, where higher scores indicate greater concern. Weights may be applied to reflect each factor's relative importance.

Illustrative example:

| Factor | Weight | Assessment score | Weighted score |
|---|---:|---:|---:|
| Operational impact | 30% | 5 | 1.50 |
| Data sensitivity | 20% | 4 | 0.80 |
| Degree of change | 15% | 5 | 0.75 |
| Incident and finding history | 15% | 3 | 0.45 |
| Control quality | 20% | 2 | 0.40 |
| **Total** | **100%** | | **3.90/5** |

The weighted score equals weight multiplied by assessment score. This is only an example of prioritization, not a universal scoring scale for every organization. Each level's meaning, missing-data handling, and exception review mechanisms must be clearly defined.

### 4.3. Considering qualitative factors

A composite score can mask a single severe risk. For example, a system with little change and no prior incidents may still warrant audit priority if it processes highly sensitive data or carries mandatory obligations.

Therefore, planners must also consider:

- Risks exceeding thresholds or carrying very high impact.
- Emerging events lacking historical data.
- Missing controls or lack of independent assurance.
- Rapid changes rendering older assessments obsolete.
- Requests from the board of directors or audit committee.

Rationale for prioritizing or deprioritizing must be recorded so approvers understand how decisions were made.

### 4.4. Residual risk and existing assurance

When evaluating an object, consider residual risk after controls and existing assurance levels. If reliable independent monitoring exists, the audit department may adjust scope or timing after assessing the quality and independence of that activity.

Priority should not be lowered simply because a unit has numerous policies or reports. Verify whether controls operate in practice, generate evidence, and are reliably tested.

## 5. Developing the overall audit plan

The overall plan defines engagements scheduled for a period—typically one year or a multi-year cycle depending on governance mechanisms. The plan must demonstrate the link between risks, priorities, resources, and coverage.

### 5.1. Ranking and selecting engagements

After risk assessment, the audit team may group objects into high, medium, and low priority tiers. However, ranking should not be the sole criterion. Consider:

- Obligations or mandatory inspection requirements.
- Emerging risks or significant changes.
- Overdue audit recommendations or recurring issues.
- Requests from leadership and the audit committee.
- Coverage in prior cycles.
- Execution feasibility and specialist availability.
- Timing aligned with business and operational cycles.

### 5.2. Resource allocation and reserves

Resources must be estimated in person-days, skills, travel time, tools, specialists, and technical support. Reserve capacity must be set aside for ad hoc tasks, incidents, or urgent requests. If the plan commits 100% of available resources to fixed engagements, the audit department will struggle to respond to emerging risks.

Where specialist competence is lacking, training, suitable internal specialists, or co-sourcing/outsourcing may be used. Outsourcing must consider competence, confidentiality, conflicts of interest, and record ownership. Accountability for managing internal audit work must remain clear.

### 5.3. Example overall plan

| Engagement | Priority rationale | Estimated effort | Key skills |
|---|---|---:|---|
| Identity and access management | Broad privileged access, high staff turnover | 20 person-days | IAM, processes, controls |
| Cloud vendor management | Third-party service and data dependency | 18 person-days | Cloud, contracts, third-party risk |
| Information security incident response | Recent incident and open recommendations | 15 person-days | Incident response, SOC |
| Backup and recovery | Critical services, need to verify recovery capability | 12 person-days | Infrastructure, BCP/DR |
| Application change management | Multiple major releases during the year | 16 person-days | SDLC, DevOps, change management |

Efforts and items above are illustrative only. Actual plans must reflect organizational risk assessment, size, resources, and approval mechanisms.

### 5.4. Approving and communicating the plan

The plan must be submitted to the authorized body per governance mechanisms, typically including internal audit leadership and the appropriate oversight body. The approval package should state:

- Risk assessment basis and prioritization principles.
- List of engagements, high-level objectives, and timeline.
- Required resources and capabilities.
- Reserve allocation for ad hoc work.
- Uncovered areas and rationale.
- Resource or scope constraints that may affect assurance levels.
- Mechanism for updates and re-approval upon significant changes.

Once approved, the plan must be communicated to stakeholders at an appropriate level of detail. Detailed procedures need not be disclosed upfront if doing so could impair testing objectivity.

## 6. Planning for an individual audit engagement

Once an engagement is selected, the audit team must conduct a preliminary assessment to define specific objectives and scope. This bridges enterprise-level priorities to an executable work program.

### 6.1. Understanding the audit subject

The audit team gathers information on:

- Objectives, functions, and processes of the unit.
- Organizational structure, roles, and responsibilities.
- Related systems, applications, data, and architecture.
- Vendors and internal or external dependencies.
- Applicable policies, standards, procedures, and obligations.
- Identified risks and treatment approaches.
- Existing controls, monitoring activities, and reporting.
- Incidents, changes, complaints, and prior inspection results.

This understanding helps the team pinpoint areas to test and assumptions to verify. Do not rely solely on unit-supplied documentation without checking currency and operating evidence.

### 6.2. Defining audit objectives

Audit objectives describe the questions the audit must answer. Objectives must be specific, assessable, and risk-linked.

Example of an unclear objective:

> Assess the security level of the HR system.

Clearer objective:

> Assess whether provisioning, modification, and revocation of access to the HR system are approved within authority, executed on time, and monitored with traceable evidence.

The second objective helps identify specific activities and evidence to inspect.

### 6.3. Defining scope

Scope establishes engagement boundaries:

- Units, systems, processes, and locations.
- Data types and user groups.
- Timeframe under review.
- Related third parties or integration interfaces.
- Inclusions and exclusions.

Scope should be broad enough to achieve objectives yet clear enough to control time and resources. If an important component is excluded, document the rationale and impact on conclusions.

### 6.4. Defining audit criteria

Audit criteria are the basis for comparing actual conditions against requirements or expectations. Criteria may come from:

- Internal policies, standards, and procedures.
- Legal obligations or regulatory mandates.
- Contractual clauses and service commitments.
- Standards or reference frameworks adopted by the organization.
- Approved control objectives and risk acceptance levels.
- Well-defined governance practices or technical requirements.

Criteria must fit the scope and be verifiable. If using a reference framework, specify the version and applicable sections. Do not treat every recommendation in a standard as a mandatory obligation if the organization has not adopted it or it lies outside scope.

### 6.5. Engagement-level risk assessment

The audit team identifies what could prevent achieving audit objectives or distort conclusions. Examples:

- Incomplete data scope.
- Logs not retained for sufficient duration.
- Auditee operates many legacy systems.
- A key control depends on a vendor.
- Signs of fraud or unauthorized access.
- Auditors lack required specialist skills.
- Audit schedule coincides with peak operational periods.

This assessment helps determine appropriate procedures, resources, and quality controls.

## 7. Designing the audit program

An **audit program** is the set of procedures designed to gather evidence and answer audit objectives. The program must link objectives, risks, criteria, controls, and procedures.

### 7.1. Planning matrix

| Risk | Audit objective | Criteria | Controls to examine | Planned procedures |
|---|---|---|---|---|
| Unneeded accounts retain access | Assess timely access revocation | Identity management policy and offboarding process | HR notification, account disabling, reviews | Reconcile sample termination records with revocation timestamps |
| Privileged access granted improperly | Assess access approval and limits | Access delegation and approval rules | Access approvals, least privilege, monitoring | Inspect provisioning records and role configurations |
| Anomalous activity goes undetected | Assess access monitoring | Logging and alert handling requirements | Log collection, alerts, investigations | Verify log sources, rules, and handling records |

### 7.2. Types of audit procedures

- **Inquiry (interviews):** understand processes, responsibilities, and exception handling.
- **Observation:** watch activities performed in practice.
- **Document inspection:** inspect policies, approvals, logs, reports, and records.
- **Configuration inspection:** verify technical settings and scope of application.
- **Reperformance:** re-execute a control step to verify results.
- **Data analysis:** identify trends, exceptions, duplicate records, or anomalous activity.
- **Sampling:** select units from a population for testing using an appropriate method.

Procedures must be selected based on objectives. Interviews explain how work is done but do not replace evidence that controls operated. A single observation does not prove an activity was consistently performed throughout the period.

### 7.3. Defining evidence to collect

For each procedure, specify:

- Evidence or data required.
- Generating source and provider.
- Scope and timeframe.
- Evaluation criteria.
- How completeness and reliability will be verified.
- How it will be stored, protected, and referenced in workpapers.

If an evidence source is uncertain, establish alternative procedures or document limitations. For example, if application logs do not record approvers, reconcile the request management system against provisioning logs.

### 7.4. Adjustable audit programs

An audit program is a structured work plan, not a rigid checklist unaffected by new findings. If initial testing reveals serious deviations, the team may expand samples, test related systems, or shift focus. Material changes must be explained and approved per audit department procedures.

## 8. Resources, competence, and independence

The plan must specify who will execute, which skills are required, and whether specialist support is needed.

### 8.1. Assessing competence

An information security audit may require knowledge of:

- Risk governance and internal control.
- Identity, access rights, and authentication management.
- Networking, infrastructure, cloud, and application security.
- Data management, privacy, and encryption.
- Software development, DevSecOps, and change management.
- Monitoring, investigation, and incident response.
- Vendor management and contract clauses.
- Auditing, sampling, data analytics, and reporting.

Not every team member needs every skill. The team lead must assess team capabilities and supplement with specialists as needed.

### 8.2. Conflicts of interest and objectivity

Before assigning staff, ask whether an auditor:

- Was previously responsible for designing or operating controls under audit.
- Has reporting relationships or personal interests with the auditee.
- Participated in a project whose outcomes will be evaluated.
- Faces pressure or constraints that could influence conclusions.

If a threat exists, document it and apply safeguards. Reassign staff or add independent review only when those measures adequately mitigate the threat; otherwise, disclose limitations and reconsider the approach.

### 8.3. Engaging specialists and external parties

Specialists can assist with deep technical checks, code review, configuration testing, or vendor assessments. When using them, define scope, methodology, access rights, confidentiality, conflicts of interest, quality management, and ownership of results.

When relying on another party's work, the audit team must evaluate its competence, objectivity, scope, and reliability. External reports should not be used as conclusive evidence without reviewing limitations.

## 9. Scheduling, communication, and coordination

### 9.1. Realistic scheduling

The schedule must account for:

- Preparation and document collection time.
- System access and availability of evidence providers.
- Business cycles, financial close periods, or peak times.
- Testing, analysis, and finding verification time.
- Quality review and draft discussions.
- Auditee response windows.

Do not set schedules so tight that teams skip verification or lack time to handle unexpected findings. Establish progress checkpoints and escalation mechanisms when engagements risk delay.

### 9.2. Communicating with the auditee

Before kickoff, the audit team should communicate objectives, scope, target schedule, points of contact, and information to prepare. An opening meeting confirms process understanding, roles, and access limitations.

Communication should be clear without prematurely disclosing every sample or detailed procedure if doing so could impair test objectivity. Data requests must specify format, timeframe, data fields, source, and due date.

### 9.3. Coordinating with other assurance activities

Before designing procedures, understand activities by risk management, compliance, information security, internal control, and external audit. Coordination can reduce duplicate requests and leverage appropriate results.

However, evaluate whether the scope and quality of other work meet audit objectives. If relying on a vendor assessment report, verify the assessment period, covered services, criteria, exceptions, and finding handling.

## 10. Planning documentation and approval

Planning records demonstrate that audits were selected and designed on a sound basis. Depending on engagement size, records may include:

| Record | Content |
|---|---|
| Rationale | Basis for including the assignment in the plan or ad hoc request |
| Preliminary understanding | Objectives, processes, systems, data, and dependencies |
| Risk assessment | Key risks, concern levels, and recent changes |
| Objectives and scope | Audit questions, boundaries, and timeframe |
| Criteria | Policies, requirements, contracts, or reference frameworks |
| Risk and control matrix | Linkage among risks, objectives, controls, and procedures |
| Audit program | Testing steps and evidence to collect |
| Resources | Staffing, skills, specialists, tools, and time |
| Independence and conflicts | Objectivity assessment and safeguards |
| Schedule | Milestones for execution, communication, review, and reporting |
| Approvals | Reviewer, approver, and approved version |

Records must be stored with access controls. Planning documents may contain system diagrams, weaknesses, sensitive data, and audit procedure details and must be protected accordingly.

## 11. Adjusting the plan upon change

The audit plan must be updated when new information alters priorities or assignment feasibility.

### 11.1. Trigger events

- Severe information security incident or near miss.
- Discovery that a critical control is not operating.
- Major changes in systems, data, vendors, or processes.
- Changes in laws, contracts, or supervisory mandates.
- Critical audit recommendations becoming overdue.
- Changes in structure, key personnel, or business model.
- Resource or skill shortages impairing execution capability.
- New requests from authorized governing bodies.

### 11.2. Adjustment process

1. Record the new event or information.
2. Assess impacts on risks, priorities, and the active plan.
3. Consider modifying scope, timing, resources, or assignments.
4. Analyze impacts on other engagements and overall coverage.
5. Submit for approval per governance mechanisms.
6. Update plan version and notify stakeholders.
7. Document rationale, decisions, and impacts of changes.

If resources are insufficient to audit a high-risk area, clearly report the assurance gap and potential impact. Do not quietly drop an assignment from the plan without notifying the proper authority.

## 12. Integrated example: planning an access management audit

A financial institution operates a customer management system, an HR system, and a reporting platform. Over the past year, it expanded remote work, integrated additional SaaS services, and modified HR processes. Monitoring reports noted several privileged accounts lacking clear owners.

### 12.1. Rationale for inclusion in the plan

The object is prioritized because:

- It holds sensitive customer and HR data.
- The number of systems and service accounts increased.
- Staffing and vendor changes occurred.
- Privileged accounts without identified owners appeared.
- Prior audits noted access review issues.

### 12.2. Objectives and scope

**Objective:** evaluate whether provisioning, modification, review, and revocation of access rights are managed within authority, aligned with business need, and supported by operating evidence.

**Proposed scope:**

- Three systems processing critical data.
- User accounts, privileged accounts, and service accounts.
- Provisioning, modification, and revocation requests over six months.
- HR change notification and vendor access management processes.

Other systems are documented as out of scope and may be considered in future plans. Exclusions must be approved if they could affect assurance levels.

### 12.3. Risks, criteria, and procedures

| Risk | Criteria | Planned procedures |
|---|---|---|
| Access granted without proper authority | Access policy and approval matrix | Sample requests, reconcile approvers and provisioned rights |
| Accounts no longer needed remain active | Offboarding and revocation process | Reconcile sample HR records against deactivation logs |
| Privileged accounts lack owners | Privileged account management standard | Inspect account lists, owners, purpose, and recent activity |
| Vendor access exceeds scope | Contracts, access agreements, and third-party policy | Inspect external accounts, expiration dates, approvals, and logs |

### 12.4. Resources and schedule

The team needs an audit lead, an auditor experienced in processes and controls, and an IAM specialist to assist with configuration and log testing. Expected schedule:

1. Preliminary understanding and opening meeting.
2. Gather system, account, and process inventories.
3. Detailed risk assessment and finalize the audit program.
4. Document inspection, interviews, and testing.
5. Verify findings and discuss with the unit.
6. Quality review and report issuance.

If during testing the team discovers an active privileged account without an owner, it must evaluate urgency and escalate per the critical issue reporting procedure rather than waiting for the exit meeting.

### 12.5. Planning outputs

Planning records must show why the area was prioritized, specific objectives and scope, applicable criteria, planned procedures, resources, limitations, and communication mechanisms. Upon approval, the team has a basis to begin work and adjust if new evidence alters assessments.

## 13. Common audit planning errors

| Error | Consequence | Mitigation |
|---|---|---|
| Repeating last year's plan | Misses changes and emerging risks | Update audit universe and assess risks periodically |
| Selecting easy-to-execute tasks | High-risk areas may go unexamined | Document prioritization criteria and selection rationale |
| Overly broad scope | Lacks time for deep testing and clear conclusions | Split objectives, bound scope, and state exclusions |
| Vague objectives | Unfocused procedures and hard-to-evaluate results | Write objectives as verifiable questions |
| Unclear criteria | Conclusions lack foundation or consistency | Confirm source and version of criteria prior to testing |
| Relying solely on interviews | Perceptions unverified by evidence | Combine records, observation, data, and testing |
| Lacking specialist skills | Misses technical risks or misinterprets evidence | Assess competence and assign specialists |
| Failing to consider independence | Conclusions may be tainted by conflicts of interest | Assess objectivity before assignment |
| Unrealistic schedules | Skips verification and quality review | Estimate resources and build time buffers |
| No reserve resources | Struggles to respond to incidents or new requests | Maintain capacity for ad hoc work |
| Omitting limitations | Readers interpret conclusions more broadly than scope | Clearly state missing data, exclusions, and impacts |
| Failing to update the plan | Assignments no longer fit current risks | Establish triggers and adjustment approval mechanisms |

## 14. Planning checklist

Before approving the overall plan:

- Does the audit universe cover critical processes, systems, and dependencies?
- Were risks assessed using current data and information?
- Were obligations and governance requirements considered?
- Are priority rationales and uncovered areas clearly documented?
- Are resources, skills, and reserves realistic?
- Is there an adjustment mechanism when risks change?

Before starting an audit engagement:

- Are objectives and scope clear and verifiable?
- Do audit criteria have appropriate sources and versions?
- Have key risks and related controls been identified?
- Does the audit program link to objectives and required evidence?
- Does the team have sufficient competence, tools, and access rights?
- Have independence and conflicts of interest been reviewed?
- Have schedule and communication points of contact been agreed?
- Are workpaper retention and information protection clear?

## 15. Self-check

### Question 1

A system has never had an incident, yet processes sensitive customer data and just migrated to a new cloud vendor. Why might it still require audit priority?

**Guidance:** absence of incident history does not prove low risk. Data sensitivity, architectural changes, vendor dependency, and new controls must be considered. Historical data may simply be insufficient to assess likelihood.

### Question 2

Distinguish the audit universe, overall audit plan, and audit program.

**Guidance:** the audit universe is the catalog of auditable objects; the overall plan selects priority engagements and allocates resources for a period; the audit program describes specific procedures to achieve an engagement's objectives.

### Question 3

An auditor who previously configured a system directly is assigned to audit it. What must the team consider before assigning the task?

**Guidance:** evaluate self-review threats and conflicts of interest, consider assigning another person or applying appropriate safeguards, disclose limitations if necessary, and ensure conclusion objectivity.

### Question 4

During an audit, the team discovers an active privileged account with no owner. Should it wait until the final report is issued to notify management?

**Guidance:** assess urgency and report promptly per the critical finding escalation process. The team continues verifying, documenting evidence, and tracking action; information requiring immediate remediation should not be delayed.

### Practical exercise

Select an object such as access management, vendor management, backup and recovery, or incident response. Plan an audit engagement:

| Element | Requirement |
|---|---|
| Priority rationale | State risks, changes, or requirements warranting audit |
| Objectives | Write two or three verifiable audit questions |
| Scope | Specify systems, units, data, and timeframe |
| Criteria | State policies, procedures, obligations, or reference frameworks |
| Risks and controls | Link at least two scenarios to related controls |
| Procedures | Select interviews, record inspection, observation, data analysis, or sampling |
| Resources | Specify skills, performers, and duration |
| Independence | Identify conflict risks and safeguards |
| Schedule | Establish milestones for prep, testing, verification, and reporting |
| Limitations | State potentially inaccessible data or scope and its impact |

Upon completion, ask someone else to review the plan and answer: do they understand why the assignment was selected, which questions the audit will answer, on what criteria, and what evidence will be collected? If not, clarify the links among risks, objectives, scope, and procedures.

## Key takeaways

Audit planning enables internal audit to select the right priorities and design executable engagements grounded in organizational objectives and risks. Overall planning starts from the audit universe and risk assessment; individual engagement planning defines objectives, scope, criteria, procedures, resources, and schedule. Independence, evidence quality, resource constraints, and adaptability must be considered throughout. A sound plan establishes the basis for credible conclusions and helps the organization strengthen governance, risk management, and control.
