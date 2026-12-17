# Compliance control

An organization operates in an environment with many obligations it must meet. Obligations can come from laws, regulator rules, licenses, contracts, customer commitments, internal policies, or standards the organization voluntarily adopts. In information security, these obligations may relate to data protection, access control, record retention, incident notification, vendor management, continuity, and the ability to demonstrate compliance.

Knowing an obligation exists is not enough to ensure the organization meets that obligation. The organization must translate each requirement into activities with an accountable person, a process, tools, deadlines, and evidence. A **compliance control** is a control designed and operated to help an organization meet, maintain, and demonstrate fulfillment of relevant compliance obligations.

In information security governance, compliance controls connect external requirements and internal commitments to daily risk management operations. Controls must be properly scoped, assigned owners, operated consistently, monitored for effectiveness, and updated when obligations change. Compliance outcomes must also be reported so leadership knows which obligations are being met, which have gaps, and what decisions must be made.

## Learning objectives

After this lesson, learners can:

- Explain compliance controls and their role in governance.
- Distinguish compliance obligations, requirements, risks, controls, evidence, and compliance status.
- Identify obligation sources and assess which obligations apply to the organization.
- Translate requirements into control objectives, activities, responsibilities, and evidence.
- Build a mapping matrix linking obligations, risks, controls, and evidence.
- Design appropriate preventive, detective, corrective, and reporting controls.
- Track legal, contractual, and standard changes to update controls.
- Assess control effectiveness, handle deviations, and report compliance posture.

## 1. What is a compliance control?

A compliance control is a management measure designed to prevent, detect, or correct failure to meet compliance obligations. Controls may be policies, processes, approvals, access provisioning, technical configurations, automated monitoring, record reviews, or independent confirmation activities.

For example, if an organization has an obligation to allow only authorized persons to access sensitive data, related controls may include:

- Process to determine and approve access needs.
- Role-based access control and least privilege principles.
- Strong authentication for high-privilege accounts.
- Logging and access monitoring.
- Periodic access reviews and revocation of unneeded privileges.
- Retaining evidence of approvals, reviews, and exception handling.

One obligation typically requires multiple controls to fulfill completely. Conversely, one control can support multiple obligations if its scope and criteria fit. Document these linkages to avoid missing requirements or creating redundant controls.

### Components of a compliance control

| Component | Question to answer |
|---|---|
| Obligation | What must the organization meet? |
| Control objective | What outcome proves the requirement is met? |
| Control activity | What action does the organization execute to achieve the objective? |
| Scope | Which units, systems, data, processes, or subjects are in scope? |
| Owner | Who is responsible for designing and maintaining the control? |
| Performer | Who executes the specific activity? |
| Frequency / trigger | When or upon what event is the control executed? |
| Evidence | Which records prove the activity and outcome? |
| Monitoring | Who inspects quality and effectiveness? |
| Deviation handling | What happens when the control fails? |

### Compliance controls are not just documentation

An approved policy is evidence of design or management commitment. It does not yet prove employees execute properly, systems are configured appropriately, or obligations are met in practice. Assessing compliance controls must examine design, implementation, operation, and outcomes.

## 2. Distinguishing obligations, requirements, risks, and controls

These concepts are tightly linked yet serve different roles in compliance management.

| Concept | Meaning | Example |
|---|---|---|
| Compliance obligation | Responsibility the organization must or has committed to perform | Protect personal data per applicable requirements |
| Requirement | Specific content needing fulfillment within the obligation | Restrict data access by authority |
| Compliance risk | Likelihood the organization fails to meet the requirement and suffers consequences | Overly broad access leads to breach of data protection obligation |
| Control objective | State to achieve to reduce risk and meet the requirement | Only approved persons can access data |
| Compliance control | Specific activity helping achieve the objective | Access approval, role-based provisioning, and periodic review |
| Evidence | Information proving the control is executed and achieves results | Approval forms, provisioning logs, review results |
| Compliance status | Conclusion on fulfillment level within a defined scope and point in time | Compliant, partially compliant, non-compliant, or insufficient evidence |

Do not treat having a control as definitive proof that the obligation is met. A control may be inadequately designed, incompletely deployed across scope, or operating ineffectively. Likewise, lacking evidence does not necessarily prove the activity never occurred, yet renders the organization unable to demonstrate execution as required.

## 3. Sources of compliance obligations

Obligations can originate from many sources. The organization needs to identify the source, scope, version, and competent interpreter.

### Laws and regulations

Includes acts, decrees, circulars, sector regulations, regulator decisions, and directives from competent authorities. Applicable scope must be determined by entity type, activity, data, geography, and effective date.

### Licenses and operating conditions

Some activities may only be conducted when meeting conditions or obligations tied to a license. Changes in business model, services, or data processing scope can trigger new requirements.

### Contracts and service commitments

Contracts with customers, vendors, and partners may stipulate requirements on security, incident notification deadlines, data location, inspection rights, retention duration, recovery capability, or investigation support.

### Internal policies and standards

An organization may set requirements higher than the legal minimum or commit to comply with a standard, code of practice, or control framework. Once approved and adopted, these requirements become internal benchmarks that must be managed.

### External standards and frameworks

Examples include standards for information security management, privacy, service management, business continuity, or industry assurance requirements. Distinguish voluntary standards, contract clauses referencing standards, and regulatory mandatory requirements.

### Requirements from customers and stakeholders

Customers may request assurance reports, access controls, storage locations, or incident handling processes. Distinguish which requirements have become contractual commitments, which serve as vendor assessment criteria, and which are expectations open to negotiation.

## 4. Determining whether an obligation applies

Not every regulation or standard applies to every organization. Misidentifying scope can cause two problems: missing genuinely applicable obligations or imposing unnecessary controls.

### Factors to consider

- Type of legal entity and business activities.
- Industry, licenses, and competent regulators.
- Operating locations and service delivery regions.
- Types of data collected, stored, processed, or shared.
- Role of the organization in data processing or service delivery.
- Customer types and data subject groups.
- Vendors, partners, and related processing chains.
- Contract clauses, commitments, and accepted standards.
- Issue date, effective date, transition clauses, and new changes.

### Applicability assessment process

1. Collect relevant texts, contracts, and requirements from authoritative sources.
2. Identify activities, data, services, and legal entities in scope.
3. Analyze applicability conditions and stipulated exceptions.
4. Compare against the actual operating model.
5. Seek input from legal or sector specialists when interpretation is needed.
6. Record conclusions as applicable, not applicable, or needs clarification.
7. Retain rationale, approver, and assessment date.
8. Schedule reviews when activities or regulations change.

### Do not interpret legal requirements beyond authority

The GRC team can coordinate identifying and translating requirements into controls. Matters requiring legal interpretation, determining reporting obligations, or legal impact assessments should be routed to legal or competent specialists. Records must clearly state assumptions and items pending confirmation.

## 5. Building a compliance obligations register

The compliance obligations register is a centralized management source helping the organization know which requirements it must meet, from where, and who is accountable.

### Recommended data fields

| Field | Content |
|---|---|
| Obligation ID | Unique identifier |
| Source | Document name, contract clause, standard, or policy |
| Version / date | Version, issue date, and effective date |
| Requirement content | Short, accurate interpretation of what must be met |
| Applicable scope | Legal entity, unit, service, data, system, and geography |
| Conditions / exceptions | Trigger conditions, exceptions, or limits |
| Owner | Accountable unit or role |
| Related controls | Codes of controls used to fulfill |
| Evidence | Records required to prove fulfillment |
| Status | Compliant, partially compliant, non-compliant, not assessed, or unclear |
| Risks / gaps | Remaining issues and severity |
| Review date | Most recent assessment and next assessment |

### Register quality

The register needs reliable sources, non-duplicative content, clear scope, and confirmed owners. Each obligation must trace back to its origin. If a clause contains multiple distinct requirements, split them into assessable requirements rather than combining them into an overly broad line.

### Version management

Do not record only the document name while omitting version and effective date. When a document is amended, identify which clauses changed, effective timing, transition requirements, and impact on current controls.

## 6. Translating obligations into control objectives

Language in regulations or contracts is often at the principle level. The organization must translate it into objectives that can be operated and inspected.

### Conversion example

Obligation: only authorized persons may access sensitive data.

Control objectives:

- Each account has a clear identity and owner.
- Access rights tie to approved business need.
- Privileged rights are subjected to heightened control and monitoring.
- Unneeded privileges are revoked promptly.
- Granting, changing, and revoking access are traceable.

From objectives, the organization defines specific activities, frequency, responsibilities, supporting systems, and evidence.

### Criteria of good control objectives

- Tied directly to the requirement.
- Observable or measurable.
- Clear scope and object.
- Defines expected outcome.
- Verifiable with evidence.
- Has an accountable owner.

### Avoiding overly broad objectives

An objective such as "ensure data security" is too broad to inspect. Split it into specific objectives such as data is classified, access rights are approved, sensitive operations are logged, backups are protected, and deletion requests are processed per procedure.

## 7. Designing types of compliance controls

Organizations typically combine multiple control types to manage obligations.

### Preventive controls

Prevent non-conforming behavior before it occurs.

Examples:

- Approval before provisioning access.
- Segregation of duties and applying least privilege.
- Blocking data transmission to unapproved destinations.
- Reviewing security clauses before signing contracts.
- Mandatory training before assigning sensitive duties.

### Detective controls

Identify non-compliance or signs of control failure.

Examples:

- Monitoring anomalous access.
- Reconciling account lists with HR records.
- Alerting when vendors access outside permitted windows.
- Sampling approval records.
- Tracking reporting deadlines and contractual obligations.

### Corrective controls

Reduce consequences and bring operations back to compliant state.

Examples:

- Revoking improper privileges.
- Remediating misconfigurations.
- Executing notifications per approved processes.
- Updating processes and retraining.
- Addressing root causes and verifying effectiveness.

### Directive controls

Communicate requirements and guide behavior.

Examples: policies, internal standards, data handling rules, and guidelines for vendors.

### Compensating controls

Used when a primary control cannot be fully deployed or is infeasible for a defined timeframe. Compensating controls must reduce risk equivalently to an acceptable level, and have an owner, duration, evidence, and proper approval. Do not treat a temporary measure as a permanent solution if the obligation demands a specific outcome.

## 8. Designing verifiable controls

A compliance control must be clear enough that operators understand how to execute it and assessors can determine whether it works.

### Design elements

- Control ID and name.
- Supported obligations and requirements.
- Control objective.
- Risk if the control fails.
- Description of activity and execution sequence.
- Scope of assets, systems, units, and subjects.
- Owner, performer, reviewer, and approver.
- Frequency or trigger event.
- Pass criteria and exception handling.
- Required systems, data, and permissions.
- Evidence, storage location, and retention period.
- Monitoring metrics and reporting process.

### Frequency and trigger events

Some controls run on a schedule, such as quarterly access reviews. Others are event-triggered, such as provisioning access, personnel changes, contract signing, vendor changes, or incidents. Define from which event deadlines are calculated and how to detect when an event is not routed to the right person.

### Manual, automated, and hybrid controls

| Type | Characteristics | Example |
|---|---|---|
| Manual | Human executes assessment or approval | Data owner confirms access rights |
| Automated | System executes per configured rules | System disables account upon HR event |
| Hybrid | Technology handles standard steps, human reviews exceptions | Tool detects anomalous access, analyst investigates and escalates |

With automated controls, configuration, administrative permissions, rule changes, input data quality, and error monitoring still must be managed. Automation does not eliminate the control owner's accountability.

## 9. Obligation and control mapping matrix

Compliance mapping helps prove each requirement has suitable controls and each control has a clear purpose.

### Matrix structure

| Obligation | Requirement | Control objective | Control | Evidence |
|---|---|---|---|---|
| Data protection | Only authorized persons access | Rights match business need | Access approval and reviews | Access requests, provisioning logs, review minutes |
| Incident management | Handle and report per applicable requirements | Incidents triaged and escalated on time | Response process and deadline timers | Incident records, detection timestamps, decisions, and notices |
| Vendor management | Control third-party access | Only approved and time-bound access | Request-based provisioning and session monitoring | Contracts, approvals, session logs, and revocation results |
| Record retention | Ensure records are retained and retrievable | Records possess integrity and availability | Retention policy and repository controls | Retention configs, access logs, recovery tests |

### Uncovering gaps

The matrix can reveal:

- Obligations lacking supporting controls.
- Controls not covering the full requirement or scope.
- Controls lacking an assigned owner.
- Activities lacking appropriate evidence.
- A control mapped to multiple requirements that actually fulfills only partially.
- Overlapping controls increasing cost without increasing effectiveness.

### Assessing fulfillment levels

Statuses such as compliant, partially compliant, non-compliant, not assessed, or not applicable can be used. Each status requires definitions and evidence criteria. "Not applicable" must have rationale regarding scope, conditions, or exceptions and be confirmed by an authorized person.

## 10. Owners and responsibilities

Compliance is an organization-wide responsibility, yet each obligation and control needs a specific owner.

| Role | Responsibility |
|---|---|
| Board / Risk committee | Oversees material compliance levels, risks, and matters needing decision |
| Executive management | Sets expectations, provides resources, and accounts for compliance management system |
| Legal | Interprets legal obligations, tracks changes, and advises on impact |
| Compliance / GRC | Maintains obligations register, assessment methodology, matrix, and reports |
| CISO / Information security | Translates information security requirements into controls and monitors risks |
| Obligation owner | Tracks requirements and ensures relevant units fulfill them |
| Control owner | Designs, operates, maintains, and improves controls |
| Performer | Executes activities per process and retains evidence |
| Unit manager | Allocates resources, confirms responsibilities, and handles deviations |
| Internal audit | Independently evaluates governance, risk, and controls |
| Vendor management | Tracks third-party commitments, evidence, and obligations |

An obligation may involve multiple units. Designate one coordinating focal point while clearly documenting units performing each part. Avoid vague responsibilities like "the entire technology department" without identifying accountable individuals.

## 11. Operating compliance controls

Good design must be translated into regular work.

### Preparation

Performers must know the objective, scope, deadlines, input data, tools, and pass criteria. Access rights must suffice to do the work yet be restricted by duty.

### Execution

Activities must be performed per instructions. If an exception arises, performers log and escalate instead of bypassing the requirement on their own.

### Review

For sensitive activities, appropriate independent checking is needed. Reviews must examine scope, accuracy, and exception handling results.

### Recording

Evidence must be saved immediately or within stipulated timeframes, tagged with obligation ID, control ID, execution period, and accountable person.

### Exception handling

Exceptions require rationale, scope, duration, compensating measures, and approver. If an exception causes the organization not to meet a mandatory obligation, escalate to legal and competent governance levels to decide.

## 12. Monitoring and measuring compliance controls

Monitoring helps detect skipped controls, degraded effectiveness, or controls no longer fitting obligations.

### Continuous monitoring

Automated alerts, data reconciliations, exception reports, permission tracking, and configuration state checks may be used. Manage data quality, integration errors, and unaddressed alerts.

### Periodic self-assessment

Control owners confirm activities executed, available evidence, exceptions, deviations, and changes during the period. Self-assessments should be supported by sampling or independent verification when risk levels demand it.

### Independent inspection

Compliance, risk management, or internal audit may inspect design and operation. Clearly delineate objectives, scope, and independence level of each activity.

### Reference metrics

| Metric | Meaning |
|---|---|
| Percentage of obligations with owners | Measures clarity of responsibility |
| Percentage of requirements mapped to controls | Detects design gaps |
| Percentage of controls with valid evidence | Assesses ability to prove fulfillment |
| Percentage of controls executed on schedule | Tracks operational discipline |
| Number of compliance deviations by severity | Tracks material issues |
| Deviation resolution time | Measures remediation speed |
| Number of obligations unassessed after change | Tracks risks caused by changes |
| Percentage of corrective actions verified | Measures treatment effectiveness |
| Number of active and expiring exceptions | Tracks temporary exposure |

Metrics need definitions, formulas, data sources, owners, and reporting frequencies. High percentages do not automatically prove compliance if input scope is incomplete or evidence is unreliable.

## 13. Managing obligation changes

Obligations can change due to new texts, amendments, new contracts, service expansion, geographic shifts, technology, or data processing models. Compliance controls must be updated when applicability bases change.

### Change tracking sources

- Regulators and official publication sources.
- Legal databases or reliable regulatory tracking services.
- Contract amendment notices and customer requirements.
- Standards bodies or framework-issuing organizations.
- Business, product, HR, technology, and procurement units.
- Audit, inspection, vendor assessment, and incident results.

### Change impact assessment process

1. Record change information and source.
2. Verify authenticity, version, and effective date.
3. Identify affected obligations and scope.
4. Cross-check obligations register and current controls.
5. Analyze gaps and emerging risks.
6. Define owner and update plan.
7. Revise policies, processes, configurations, contracts, or training if needed.
8. Verify implementation and retain evidence.
9. Report fulfillment status prior to the applicability date.

### Managing transition periods

If a requirement has a future effective date, set implementation milestones, dependencies, testing, and buffer time. Do not wait until the effective date to begin impact assessment.

### Retaining history

The register must store detection date, assessment date, applicability decision, approver, control changes, and evidence. History helps explain why a requirement applied or did not apply at a given point in time.

## 14. Compliance evidence

Evidence helps the organization prove obligations are translated into activities and activities have been executed.

### Types of evidence

- Approved policies, standards, and processes.
- Contracts, addenda, and commitments with customers/vendors.
- Applicability assessment records and legal opinions.
- Approval requests, provisioning logs, and review results.
- Technical configurations, system logs, and monitoring reports.
- Training records, competency checks, and awareness confirmations.
- Incident records, escalation decisions, and notifications.
- Inspection, audit, testing, and remediation reports.
- Meeting minutes, governance decisions, and exception approvals.

### Evidence quality criteria

| Criterion | Question |
|---|---|
| Relevant | Does the evidence support the exact requirement and control? |
| Complete | Does it cover the full scope and period needing proof? |
| Reliable | Are generation source and modification rights controlled? |
| Accurate | Is data accurate and consistent with the origin source? |
| Timely | Does the evidence belong to the required period? |
| Traceable | Can performer, timestamp, object, and outcome be identified? |
| Intact | Is it protected from unauthorized modification or deletion? |
| Available | Can authorized persons retrieve it when needed? |

### Missing evidence

If an activity was purportedly performed yet lacks proper records, assess whether this is a retention shortfall, control shortfall, or both. The organization must not fabricate hypothetical records or backdate entries. Existing independent evidence can be collected, limitations clearly documented, and retention improvement actions established.

### Protecting sensitive evidence

Compliance evidence may contain personal data, credentials, configurations, vulnerabilities, and contract clauses. Enforce access control, encrypt where appropriate, retain per schedules, and share only necessary portions for assessment purposes.

## 15. Handling deviations and compliance violations

When controls fail or an obligation shows signs of violation, the organization must react per severity and applicable processes.

### Identifying and recording

Detection sources may be monitoring, self-assessment, complaints, audits, regulator inspections, incidents, or vendor feedback. Record timestamp, source, scope, and initial details.

### Preventing ongoing impact

Depending on the situation, suspend access, isolate systems, halt data flows, preserve evidence, or restrict activities. Emergency measures must follow authority and avoid destroying necessary evidence.

### Assessing obligations and impact

Legal, compliance, information security, and business units must identify related requirements, reporting deadlines, impact on individuals/customers, contractual obligations, and competent authorities. Do not guess notification deadlines or content without verifying applicable rules.

### Root cause analysis

Determine whether the issue stems from control design, resource shortage, operational error, bad data, unassessed changes, vendors, or intentional conduct. Examine broader scope to detect similar issues.

### Remediation and verification

Build a plan with owner, deadline, temporary measures, expected outcomes, and evidence. After deployment, verify effectiveness and assess residual risk.

### Escalation and reporting

Severe violations, mandatory reporting obligations, major customer impacts, or actions exceeding authority must be escalated immediately per process. Retain decisions, rationale, and approvers.

## 16. Exceptions and risk acceptance

Some internal requirements may allow exceptions per process. However, not every legal or contractual obligation can be waived by internal decision.

### Distinguishing control exceptions from obligation waivers

A control exception permits an alternative execution method within policy or delegated authority. An obligation waiver can exist only if permitted by the obligation source or via a valid decision from a competent authority. Do not use internal approvals to unilaterally eliminate external obligations.

### Exception record

An exception record should contain:

- Affected requirement or control.
- Rationale and scope of exception.
- Start and end dates.
- Risk and impact on obligations.
- Compensating controls.
- Owner and approver.
- Revocation or termination conditions.
- Monitoring and review evidence.

### Risk acceptance

Decisions accepting residual risk must follow organizational appetite, limits, and authority. If risk involves mandatory obligations, assess separately whether risk acceptance is permitted and which reporting or remediation obligations still persist.

## 17. Integrating compliance controls with risk management

Compliance and risk management support each other. An obligation can create risk if unmet; a risk may require multiple controls, including compliance controls.

### Linking with the Risk Register

The Risk Register should link compliance risks to obligations, controls, owners, status, evidence, and actions. When a control fails, reassess inherent and residual risk.

### Linking with the Control Register

The Control Register must record supported obligation IDs, objectives, activities, frequency, owner, performer, evidence, and test results. Thereby, the organization can identify which controls support multiple obligations and which risks lack suitable controls.

### Linking with change management

Changes to systems, products, vendors, data, or processes can alter compliance scope. Change management processes need steps to assess obligation impact and confirm controls before moving changes into operation.

### Linking with vendor management

The organization must define which obligations are executed by vendors, which remain the organization's responsibility, and which evidence must be received. Outsourcing operations does not automatically shift all compliance responsibility to vendors.

## 18. Reporting compliance posture

Compliance reports must support decisions. They should show both fulfillment levels and gaps needing management.

### Report content

- Obligation scope and reporting period.
- New, amended, or upcoming effective obligations.
- Assessed obligations and fulfillment status.
- Key controls and inspection results.
- Deviations, violations, exceptions, and residual risk.
- Corrective actions, owners, and deadlines.
- Overdue or above-authority issues.
- Decisions needing leadership or committee review.
- Data limitations and areas lacking sufficient evidence.

### Reporting by governance tier

The Board and executive management typically need trends, severity, impact, residual risk, and decisions required. Control owners need details on activities, exceptions, evidence, and actions. Operational teams need sufficiently specific information to perform the work.

### Avoiding misleading reports

Do not declare "full compliance" simply because no violations were recorded. State assessed scope, timing, criteria, limitations, and unexamined obligations clearly. Zero findings does not equate to zero risk.

## 19. Process for building and maintaining compliance controls

An end-to-end process can be deployed in ten steps:

1. Identify obligation sources from laws, contracts, standards, and policies.
2. Define applicable scope and retain rationale.
3. Break obligations into assessable requirements.
4. Identify risks if requirements are unmet.
5. Establish control objectives for each requirement.
6. Design activities, frequency, scope, and pass criteria.
7. Assign owner, performer, and reviewer.
8. Deploy tools, processes, training, and evidence retention mechanisms.
9. Monitor, inspect, report, and handle deviations.
10. Review when obligations, activities, or environments change.

### Management flow

Obligation source → applicability scope assessment → specific requirements → risks → control objectives → design and assignment → operation and evidence → monitoring and assessment → remediation and updates.

## 20. Practical example: customer data access controls

An organization provides digital services processing customer data. Applicable obligations require the organization to protect data and restrict access by authority. The organization must translate requirements into operable and provable controls.

### Obligations and objectives

Obligations require protecting data from unauthorized access. The objective is that only authenticated, approved accounts with business need have data access within necessary scope.

### Controls

- Data owners confirm necessary roles and permissions.
- Managers approve requests before provisioning access.
- Standardized role-based provisioning systems.
- Privileged accounts use strong authentication and enhanced monitoring.
- Access logs are retained and protected.
- Owners review access periodically and upon personnel changes.
- Unneeded privileges are revoked and confirmed.

### Evidence

Evidence includes role catalogs, access requests, approvals, provisioning logs, authentication configurations, access logs, review results, and revocation requests.

### Monitoring

Metrics may include percentage of accounts with owners, percentage of pre-approved requests, unreviewed privileged rights, access revocation time, and overdue exceptions.

### Deviations

If an account is found with excessive privileges, verify data scope, duration, executed activities, and accessibility. Revoking access is the immediate action; the organization still needs to analyze root cause, assess impact, and inspect similar accounts.

## 21. Practical example: vendor management obligations

An enterprise engages a vendor to operate a cloud platform containing business data. The contract requires the vendor to protect information, limit accessing personnel, notify incidents per clauses, and support supplying evidence during assessments.

### Translating requirements into controls

| Requirement | Control objective | Activity | Evidence |
|---|---|---|---|
| Only authorized personnel access | Vendor access is restricted | Approve roster, time-bound provisioning, and reviews | Personnel roster, requests, access logs |
| Notify incidents per contract | Organization receives information promptly | Define focal points, channels, and notification process | Clauses, incident records, notification timestamps |
| Support assessments | Fulfillment level can be verified | Request assurance reports and address findings | Reports, responses, and remediation plans |
| Protect data | Data is processed per commitments | Review configurations, processing locations, and safeguards | Configuration reports, assurance docs, and review records |

### Responsibilities remaining with the organization

Even when the vendor performs an activity, the organization still needs to monitor obligations under its responsibility. Clearly define who evaluates vendor evidence, who handles findings, who decides risk acceptance, and who tracks contract clauses.

## 22. Role of the three lines in compliance controls

The three-lines model helps delineate management and oversight roles.

| Line | Role regarding compliance controls |
|---|---|
| Line 1 — Operational units | Executes activities, maintains controls, retains evidence, and handles deviations |
| Line 2 — Compliance, GRC, risk management, and information security | Establishes methodology, advises, monitors, challenges, and aggregates posture |
| Line 3 — Internal audit | Independently assesses governance, risk management, and control effectiveness |

Line delineation does not mean shifting compliance responsibility away from operational units. Line 1 remains accountable for managing its operations and controls; Line 2 supports and monitors; Line 3 provides independent assurance.

## 23. Common mistakes

**Listing laws without translating into activities.** An obligations catalog does not prove the organization has controls meeting the requirements.

**Assuming every requirement applies identically.** Scope depends on legal entity, activity, data, geography, and specific conditions.

**Assigning responsibility solely to legal or GRC.** Operational units must own and execute controls within their operations.

**Using a single policy to prove all requirements are met.** Policy demonstrates intent and design; implementation and operating evidence are required.

**Not updating when obligations change.** Old controls may no longer meet new requirements or effective dates.

**Mapping requirements too broadly.** A line reading "data protection" does not show which controls satisfy access rights, retention, sharing, or incident handling.

**Overlooking vendors.** Outsourcing does not automatically transfer all compliance responsibility.

**Accepting exceptions without proper authority.** Internal exceptions cannot unilaterally waive legal or contractual obligations.

**Treating missing evidence as zero risk.** Lacking records can prevent the organization from proving execution and must be addressed.

**Evaluating compliance solely by percentages.** High rates may rest on incomplete samples or data; scope and evidence quality must be examined.

**Closing deviations when only documentation is finished.** Verify that the new control operates and the cause has been addressed.

## 24. Compliance control review checklist

Before concluding an obligation is supported by controls, a checklist may be used:

1. Is the obligation source authentic and the right version?
2. Has applicable scope been defined and approved?
3. Have requirements been split into assessable content?
4. Have risks if unmet been analyzed?
5. Are control objectives measurable and verifiable?
6. Do control activities clearly describe scope, frequency, and criteria?
7. Have owner, performer, and reviewer been assigned?
8. Are permissions and resources appropriate?
9. Has evidence to be retained been defined and protected?
10. Are monitoring and effectiveness testing in place?
11. Are mechanisms for exceptions, deviations, and escalation in place?
12. Are obligation changes and effective dates tracked?
13. Are vendor-related obligations managed?
14. Is compliance status based on complete scope and evidence?
15. Have results been reported to competent authorities?

## Self-check

**Scenario:** A company providing online services uses an external vendor to host customer data. The contract requires limiting access of vendor personnel, retaining access logs, and notifying incidents within an agreed timeframe. The company has a signed contract and a generic vendor assurance report, yet lacks a list of permitted personnel, has not reviewed logs, and has not defined an incident notification focal point.

Determine:

- Which specific obligations and requirements must be entered into the catalog?
- Which control objectives must be established?
- Which preventive, detective, and corrective activities are appropriate?
- Which evidence must be collected from the vendor and internally?
- Who should be the obligation owner and each control owner?
- How should incidents and contract changes be tracked?

**Suggested answer:** The catalog must record access limitation, log retention, and incident notification requirements, along with contract source, scope, deadlines, and owners. Control objectives are that only approved personnel access, access activities are logged and monitored, and incident notices reach the right focal point on time. Preventive controls include an authorized roster, approvals, and time-bound permissions; detective controls include log reviews, alerts, and roster reconciliations; corrective controls include access revocation, investigation, and executing notification processes. Evidence includes contract addenda, personnel rosters, approvals, session logs, review results, incident records, and notification timestamps. The service owner or vendor manager can coordinate the obligation; system owner, information security, and response focal point own respective controls. Track contract changes, vendor personnel, data scope, and periodic inspection results.

## Conclusion

Compliance controls translate compliance obligations into activities that can be operated, monitored, and proved. Organizations must identify the right sources and applicable scope, interpret requirements into control objectives, assign owners, design suitable activities, and retain reliable evidence. Controls must be monitored when obligations, technology, vendors, or business models change. When deviations are detected, organizations must assess impact, address root causes, escalate per authority, and verify effectiveness. Thereby, compliance becomes part of information security governance and operations, rather than merely a periodic paperwork exercise.
