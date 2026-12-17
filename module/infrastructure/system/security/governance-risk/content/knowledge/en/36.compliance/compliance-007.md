# Compliance monitoring

An organization may issue information security policies, sign contracts with vendors, and assign compliance responsibilities, yet those measures do not by themselves prove obligations are being met. Regulations can change, systems can expand, staff can change roles, vendors can alter services, and a control that once worked well can degrade over time. If checked only at year-end or during an audit, the organization may discover issues too late.

**Compliance monitoring** is the planned, continuous or periodic tracking activity to determine whether an organization is meeting applicable legal, regulatory, contractual, policy, and committed obligations. This activity collects data, inspects controls, evaluates evidence, identifies deviations, and routes issues to accountable personnel for treatment.

Within SECURITY_GOVERNANCE_RISK, compliance monitoring links obligations with risks, controls, owners, evidence, and corrective actions. The goal is to help the organization detect non-fulfillment early, assess impact, fulfill obligations on time, and provide reliable information to leadership, customers, competent authorities, and audits.

## 1. What is compliance monitoring?

Compliance monitoring is part of compliance governance. It identifies which obligations apply, tracks related controls and activities, evaluates outcomes against defined criteria, and handles deviations.

A compliance monitoring program typically answers:

- Which obligations must the organization comply with?
- To which legal entities, units, services, systems, data, or activities do obligations apply?
- Who is responsible for deployment and who monitors?
- Which controls help meet each obligation?
- What data and evidence show controls are operating?
- Which frequencies or events must trigger inspections?
- How are deviations detected, classified, reported, and remediated?
- When is escalation, notification, or specialist advice needed?

Compliance monitoring is not just checking whether documents exist. The organization must assess actual execution in practice, scope coverage, deadlines, evidence quality, and effectiveness of deviation handling.

### Compliance is a state that must be maintained

Compliance is not a state achieved once and preserved automatically. An organization may meet requirements at assessment time yet become non-conforming after:

- New regulations or guidance are issued.
- Business operations, products, or markets change.
- Data processing scope expands.
- Architecture, platforms, or vendors change.
- Controls no longer operate as designed.
- Certifications, licenses, or approvals expire.
- Incidents, complaints, or findings indicate unmet obligations.

Therefore, monitoring must be integrated into daily operations and change governance processes.

## 2. Objectives and benefits

Compliance monitoring helps the organization maintain capability to meet obligations and reduce non-compliance risk.

- **Early detection:** identify deviations before issues spread or deadlines expire.
- **Reduce legal and contractual risk:** track obligations, deadlines, conditions, and evidence.
- **Protect customers and data:** verify critical controls remain maintained.
- **Increase accountability:** clearly define obligation, control, and action owners.
- **Support decisions:** supply data on fulfillment levels, exceptions, and residual risk.
- **Audit readiness:** maintain traceable records and evidence.
- **Coordinate resources:** prioritize obligations with high impact, near deadlines, or large exposure.
- **Improve controls:** use monitoring outcomes to fix causes, processes, and technology.

Effective monitoring also helps distinguish issues stemming from missing design, incomplete deployment, inconsistent operation, or insufficient evidence. Each type requires a different treatment approach.

## 3. Distinguishing compliance monitoring from related activities

Governance, assessment, and assurance activities may use the same data yet differ in objectives and responsibilities.

| Activity | Purpose | Characteristics |
|---|---|---|
| Compliance management | Overall management of obligations and compliance program | Includes obligation identification, assignment, controls, advisory, monitoring, and improvement |
| Compliance monitoring | Tracking fulfillment of obligations periodically or continuously | Focuses on data, indicators, inspections, deviations, and actions |
| Compliance assessment | Evaluating fulfillment level at a point in time or scope | Can be self-assessment or specialist assessment |
| Internal audit | Providing independent assurance on governance, risk, and controls | Independent evaluation, does not replace operational compliance responsibility |
| External audit / inspection | Evaluation by external parties or competent authorities | Per criteria, scope, and authority of the assessor |
| Control testing | Testing design, deployment, or operating effectiveness of controls | A method usable in monitoring or audit |
| Risk monitoring | Tracking risk levels and changes in likelihood/impact | May include compliance risks and non-compliance risks |
| Regulatory change management | Tracking and assessing changes in laws, regulations, and guidance | Provides inputs to update obligations and controls |

### Monitoring does not replace independent audit

Obligation owners and the compliance department may perform monitoring as part of management responsibility. Internal audit may independently assess the design and effectiveness of the program. If the same individual both operates and provides independent assurance over their own activities, conflicts of interest must be addressed.

### Monitoring does not equate to certification

A dashboard showing all green metrics does not automatically prove the organization complies with all obligations. Metrics may lack scope, data may be inaccurate, or obligations may remain unidentified. Conclusions must rest on appropriate criteria, scope, and evidence.

## 4. Compliance universe: identifying all applicable obligations

The compliance universe is the structured collection of obligations and commitments an organization must consider within its operating scope. It is the foundation of a monitoring program. If obligations are omitted, the organization may monitor known items well yet fail to meet other important requirements.

### Sources of obligations

Common sources:

- Laws and statutory instruments applicable to operations.
- Regulations, guidance, requests, or decisions of competent authorities.
- Licenses, business conditions, and industry requirements.
- Contracts with customers, partners, and vendors.
- SLAs, security addenda, data processing clauses, and service commitments.
- Standards or frameworks the organization commits to adopt.
- Internal policies, charters, standards, and processes.
- Public commitments or statements to customers.
- Risk acceptance decisions, exceptions, and approval conditions.

Not every source has the same legal nature. Clearly document mandatory statutory obligations, contractual obligations, voluntary commitments, and internal requirements to determine authority and consequences when unmet.

### Determining applicability

An obligation should enter the applicable catalog only after determining:

- Legal entity or unit bearing the obligation.
- Related activity, product, service, or industry.
- Data types and the organization's role in data processing.
- Geographic scope and involved parties.
- Conditions or thresholds triggering the obligation.
- Effective date, deadlines, and transition periods.
- Exemptions or non-applicability cases, if substantiated.

Do not conclude an obligation does not apply merely because the related activity has not yet been seen. Rationale regarding scope and confirmation from an authorized person are needed.

### Example

An enterprise providing digital services may face obligations from data protection laws, customer data processing agreements, availability SLAs, internal access management policies, and security requirements of a committed framework. Obligations may overlap yet do not necessarily match in subjects, notification deadlines, or evidence.

## 5. Obligations, controls, and evidence

To monitor, the organization must translate requirements into testable activities. Basic linkage chain:

~~~text
Obligation source
      |
      v
Specific requirement and applicable scope
      |
      v
Risk if unmet
      |
      v
Controls and operational activities
      |
      v
Owner and frequency
      |
      v
Indicators and evidence
      |
      v
Monitoring results
      |
      v
Deviations / actions / reporting
~~~

### Example of linkage

| Component | Example |
|---|---|
| Obligation source | Contract clause requiring incident notification within agreed timeframe |
| Requirement | Identify, assess, and notify in-scope incidents |
| Risk | Late notification or missing information may lead to disputes and loss of trust |
| Control | Incident triage process, notification matrix, and on-call focal points |
| Owner | Incident response manager along with legal/compliance |
| Indicators | Percentage of incidents assessed within internal SLA; number of overdue cases |
| Evidence | Tickets, timelines, triage decisions, notices, and delivery confirmations |
| Result | Pass, deviation, insufficient evidence, or needs further assessment |

### Obligations may require multiple controls

A data protection requirement may need data classification, access control, encryption, logging, vendor management, handling data subject requests, and incident response. Do not assign a single control to a complex obligation if that control does not cover all conditions.

### One control can support multiple obligations

An access management process can support multiple legal, contractual, and internal requirements. However, check the scope, frequency, account types, evidence, and specific conditions of each obligation before concluding a shared control satisfies all completely.

## 6. Organizational models for compliance monitoring

An organization may select a centralized, decentralized, or hybrid model. The model must fit size, complexity, number of obligations, and governance structure.

### Centralized model

A compliance department manages the obligations catalog, monitoring methodology, assessment schedule, reporting, and escalation. Advantages are consistency and ease of aggregation. A limitation is the central department may lack deep understanding of technical or business operations if coordination is weak.

### Decentralized model

Units own and monitor obligations within their own scope. Advantages are proximity to actual operations and fast detection. A limitation is interpretations, scales, and evidence quality may be inconsistent.

### Hybrid model

A central compliance department sets methodology, maintains the compliance universe, and aggregates; business units, IT, information security, legal, and vendors are responsible for executing controls and reporting. This model often fits when obligations span multiple functions.

### Role of governance lines

A common division of responsibilities:

- Operational line: business units, IT, information security, and control owners execute activities, self-monitor, and handle deviations.
- Oversight line: risk management, compliance, and specialist functions establish methodology, advise, track, and challenge results.
- Independent assurance line: internal audit independently evaluates adequacy and effectiveness of governance, risk, and controls.

Specific titles and structures may vary across organizations. What matters is that responsibilities are not left vacant and independence is protected.

## 7. Forms of monitoring

Monitoring can be executed continuously, periodically, or event-driven. A mature program typically combines multiple forms.

### Continuous monitoring

Collect and analyze data frequently or near real-time to detect anomalous conditions. Examples:

- Alerting on privileged accounts without MFA enabled.
- Monitoring log sources that stop sending.
- Alerting on overdue vulnerabilities by severity.
- Tracking expiring certificates or licenses.
- Detecting vendors failing to submit control reports on schedule.

Continuous monitoring depends on data, configurations, thresholds, and alert-handling capability. Alerts without assignees or responders will not yield effective monitoring.

### Periodic monitoring

Executed on a schedule such as monthly, quarterly, semi-annually, or annually. Examples:

- Access rights reviews.
- Vendor assessments.
- Training record checks.
- Exception and acceptance reviews.
- Incident record sampling.
- Verification of license or certification conditions.

Frequency must be based on obligations, risk level, rate of change, and detectability. Do not apply the same cycle to every requirement.

### Event-driven monitoring

Triggered when changes or events occur that affect obligations:

- Issuance or amendment of regulations.
- Launch of new products or services.
- Changes in vendors or data flows.
- Expansion of operational scope.
- Occurrence of incidents, complaints, or breaches.
- Detection of control degradation.
- Changes in legal or contractual roles.
- Formal requests from customers or competent authorities.

### Comparison

| Form | Timing | Example | Operational requirements |
|---|---|---|---|
| Continuous | Streaming or near real-time | Misconfiguration alerts | Data sources, thresholds, recipients, and responses |
| Periodic | Scheduled | Quarterly access reviews | Schedule, population, evidence, and confirmer |
| Event-driven | When trigger appears | Obligation change or incident | Detection mechanism, impact assessment, and escalation |

## 8. Building a compliance monitoring plan

A monitoring plan turns the obligations catalog into activities with performers, deadlines, and evidence.

### Plan contents

- Obligations and requirements to monitor.
- Scope of legal entities, units, systems, data, and services.
- Risks if unmet.
- Controls and activities to track.
- Obligation owners and control owners.
- Methods, data sources, and evidence.
- Frequency or triggers.
- Indicators, thresholds, and pass/fail criteria.
- How deviations are classified and escalated.
- Reporting and action deadlines.
- Reviewers and approvers.

### Obligation – control – monitoring matrix

| Obligation | Control | Monitoring method | Frequency / trigger | Evidence |
|---|---|---|---|---|
| Only appropriate persons access data | Approved provisioning and access reviews | Reconcile accounts, permissions, and approvals | Periodic and upon role change | Permission lists, tickets, logs |
| Protect critical logs | Collect, protect, and alert on log sources | Check source status and configuration | Continuous | Dashboards, source logs, alerts |
| Meet vendor requirements | Assess and monitor third parties | Inspect records, reports, and SLAs | Scheduled and upon incident/change | Contracts, reports, minutes |
| Notify incidents per obligations | Triage, escalation, and notification matrix | Inspect incident timelines and notifications | Every incident | Tickets, decisions, sent copies |
| Maintain certifications or licenses | Track expiration dates and conditions | Reconcile records, deadline alerts | Continuous and before renewal milestones | Certificates, licenses, renewal records |

## 9. Monitoring metrics and criteria

Metrics help turn obligations into trackable signals. Select metrics reflecting outcomes or control states rather than merely counting activities.

### Leading and lagging indicators

- **Leading indicators:** warn before deviations happen, e.g., percentage of unreviewed accounts or days remaining before renewal due dates.
- **Lagging indicators:** reflect issues that already occurred, e.g., number of missed notification deadlines or audit findings.

Combining both types helps the organization both forecast and evaluate outcomes.

### Metric examples

| Metric | Illustrative measurement | Meaning |
|---|---|---|
| Percentage of obligations with owners | Obligations with owner / total applicable obligations | Clarity of responsibility |
| Percentage of controls monitored on schedule | Controls with completed monitoring / total controls due | Plan execution level |
| Percentage of valid evidence | Records meeting criteria / inspected records | Evidence quality |
| Number of overdue obligations | Count obligations or actions past due | Backlog issues |
| On-time gap remediation rate | Gaps closed on time / gaps due | Remediation effectiveness |
| Number of threshold breaches | Count KRIs exceeding limits in period | Risk signals |
| Percentage of changes impact-assessed | Changes with compliance assessment / total in-scope changes | Integrating compliance into change management |
| Percentage of critical vendors assessed | Vendors assessed on schedule / vendors due | Third-party oversight |

### Threshold design

Each metric should have:

- Definition and formula.
- Data source and accountable person.
- Collection frequency.
- Warning level and mandatory escalation level.
- Actions when hitting or exceeding thresholds.
- Rules for handling missing or erroneous data.

Thresholds must be based on obligations and risk levels. Do not set internal thresholds that alter legal or contractual deadlines.

## 10. Collecting and evaluating compliance evidence

Monitoring results are trustworthy only when backed by appropriate evidence. Evidence may be documents, system data, logs, tickets, reports, interviews, confirmations, or test results.

### Evidence evaluation criteria

- **Relevant:** evidence directly supports the requirement being monitored.
- **Complete:** covers the right scope, population, and time period.
- **Accurate:** data matches the origin and is not distorted upon export.
- **Reliable:** origin, creator, and collection method can be verified.
- **Timely:** evidence was created at a meaningful time relative to the obligation.
- **Intact:** measures exist to detect or prevent unauthorized modification.
- **Traceable:** linkable to obligations, controls, owners, and actions.

### Distinguishing documentation from operating evidence

An approved policy proves the organization established a requirement. It does not prove employees executed the activity. To prove operation, logs, tickets, reports, confirmations, and test results may be needed.

For example, a process requiring quarterly access reviews is design evidence. The period's review report, account list, approvals, and access revocation tickets are operating evidence.

### Protecting evidence

Compliance evidence may contain personal data, trade secrets, credentials, or sensitive configurations. Classify, restrict access, protect integrity, set retention periods, and dispose per policy. Do not share entire logs or raw data if only a portion is needed as proof.

## 11. Regulatory change monitoring

Changes in laws and regulations can create new obligations or alter how the organization must perform existing ones. Regulatory change monitoring is the activity of tracking authoritative information sources, assessing impact, and updating the compliance program.

### Tracking sources

- Issuing authorities and competent regulators.
- Legal portals and official gazettes.
- Sector regulators.
- Official notices or guidance.
- Professional bodies or industry associations where appropriate.
- Legal counsel and specialist units.
- Notices from customers or partners regarding new contractual requirements.

Secondary reference sources can help detect changes, yet texts and effective dates must be verified from authoritative sources before updating obligations.

### Change management process

1. Monitor and record changes.
2. Verify source, version, issue date, and effective date.
3. Identify potentially affected subjects and activities.
4. Analyze new obligations or amended content.
5. Assess gaps relative to current controls.
6. Assess risks and compliance deadlines.
7. Assign owners and implementation plans.
8. Update policies, processes, contracts, and training.
9. Verify deployment prior to the compliance date.
10. Retain evidence and update the compliance universe.

### Classifying changes

Changes can be classified by:

- Impact on scope and obligations.
- Urgency and effective date.
- Number of units, systems, and data affected.
- Deployment cost and complexity.
- Risk level if delayed.

Do not wait for an annual policy review cycle if a change has an earlier applicability deadline.

## 12. Monitoring contract and customer compliance

Contracts and customer commitments can create specific obligations regarding security, privacy, notification timing, availability, auditing, and vendor management.

### Content to monitor

- Service and data scope.
- Security and access rights clauses.
- Incident notification deadlines.
- Agreed SLAs, RTO/RPO, or service targets.
- Audit rights and report delivery.
- Subcontractor requirements.
- Data processing or storage locations.
- Data retention and disposal periods.
- Termination support obligations.
- Renewal conditions and expiration dates.

### Managing the contract portfolio

Each material contract should be linked to a business owner, service owner, security obligations, vendors, assessment schedule, and evidence. Alerts are needed when clauses approach deadlines or services change.

### Example

A contract requires notifying the customer when an in-scope incident occurs within an agreed timeframe. The organization needs a triage process, decision focal points, contact details, legal review mechanism, and notification dispatch evidence. Monitoring can inspect exercises, occurred incidents, and capability to meet deadlines.

Do not apply a single generic deadline to all customers if contracts contain differing terms. Look up the exact active contract and version.

## 13. Monitoring vendor and third-party compliance

Outsourcing does not automatically transfer all compliance responsibility to vendors. The organization must understand which portion of obligations remains its own and how to monitor controls executed by third parties.

### Monitoring content

- Risk assessment before vendor selection.
- Security, audit rights, and incident notification clauses.
- Control reports or certifications per scope.
- Changes in services, processing locations, and subcontractors.
- Incidents, vulnerabilities, and remediation plans.
- SLAs and operational metrics.
- Vendor access rights.
- Revocation of access when personnel or contracts change.
- Data retention, return, and disposal upon service termination.

### Evidence

May include contracts, addenda, risk assessments, assurance reports, meeting minutes, access logs, SLA reports, incident notices, and data disposal confirmations.

### Dependency risk

Multiple services may depend on the same vendor or infrastructure. Monitoring must aggregate concentration levels, substitutability, recovery time, and impact if the vendor fails to perform. A single vendor report does not automatically cover all systems and responsibilities of the organization.

## 14. Handling compliance deviations and breaches

When monitoring detects non-fulfillment, the organization must distinguish deviations, missing evidence, obligation breaches, and related incidents. Each case may require a different handling process.

### Types of findings

- Missing necessary control.
- Control designed yet not deployed.
- Control not operating at required frequency or scope.
- Insufficient evidence to verify.
- Missed obligation or deadline.
- Unmet contract or commitment.
- Unapproved or overdue exception.
- Inaccurate or incomplete report.
- Vendor failing to perform clauses.
- Signs of breach or incident needing investigation.

### Severity classification

Severity must be based on:

- Nature and source of the obligation.
- Criticality of the violated requirement.
- Number of individuals, customers, systems, or data affected.
- Duration and extent.
- Legal, financial, operational, and reputational impact.
- Likelihood of recurrence and root cause.
- Likelihood of penalties, disputes, or loss of right to provide services.
- Notification obligations or remediation deadlines.

Do not use an internal scoring scale to override classifications or deadlines stipulated in specific obligations.

### Handling process

1. Record the finding, source, and timestamp.
2. Verify facts, scope, and related obligations.
3. Preserve evidence and contain impact if needed.
4. Classify severity and identify deadlines.
5. Escalate to owners and specialist functions.
6. Assess notification or reporting obligations.
7. Analyze causes and related controls.
8. Build a remediation plan, assignee, and completion deadline.
9. Verify effectiveness after remediation.
10. Update the compliance register and report status.

### Distinguishing breaches from missing evidence

Not finding a record does not automatically prove an activity did not occur. However, if the obligation requires retaining records, lacking evidence may itself be a deficiency. Both actual execution and proof obligations must be verified.

## 15. Exceptions and compliance risk acceptance

Some internal controls may have exception processes, yet exceptions cannot automatically waive legal or contractual obligations.

### Conditions for considering exceptions

- Identify the exact requirement and obligation source.
- Check whether the requirement permits exceptions.
- Assess risks and impacts.
- Identify authorized approver.
- Have compensating measures and duration.
- Track conditions and expiration dates.
- Revisit when context changes.

### Internal acceptance does not replace authorization from rights holders

Managers may accept a level of operational risk within delegated scope, yet cannot erase mandatory obligations or rights of customers, partners, and competent authorities through internal decisions. When unclear, consult legal or compliance.

## 16. Compliance monitoring reporting

Reports must provide information suited to recipients and support decisions. Leadership needs to see fulfillment levels, risks, and issues needing treatment; operational owners need to see obligations, evidence, and specific actions.

### Governance report content

- Obligation scope and reporting period.
- Status of identified and assigned obligations.
- Monitoring results by group or unit.
- Deviations, breaches, exceptions, and unverified items.
- Overdue obligations or actions.
- Legal, contractual, and operational scope changes.
- Residual risk and appetite breaches.
- Remediation status and post-remediation effectiveness.
- Vendor risks and material dependencies.
- Decisions or resources needing leadership review.

### Illustrative dashboard

| Perspective | Metric or information |
|---|---|
| Obligations | Total applicable obligations, newly arisen, needing verification |
| Responsibility | Percentage of obligations with owners and controls |
| Monitoring | Activities due, completed, and overdue |
| Evidence | Percentage of records sufficient, missing, or needing verification |
| Deviations | Counts by severity, source, and aging |
| Remediation | Open actions, overdue, verified effective |
| Changes | New regulations/contracts and impact assessment progress |
| Third parties | Critical vendors, due reports, and open issues |
| Acceptance / exceptions | Active decisions, expiring soon, or exceeding conditions |

Dashboard colors only aid visibility. State clearly the definition, data source, update timestamp, and limitations of each metric.

## 17. End-to-end compliance monitoring process

A process can be implemented in twelve steps.

### Step 1: Define the compliance universe

Collect obligation sources, commitments, and internal requirements. Determine applicability, scope, conditions, and effective dates.

### Step 2: Standardize and classify obligations

Record ID, source, content, obligation type, legal entity, activities, and materiality. Link similar obligations while preserving distinct conditions.

### Step 3: Assign owners

Designate persons accountable for tracking obligations, control owners, and consulting or approving roles.

### Step 4: Assess compliance risk

Evaluate likelihood of non-fulfillment, impact, scope, and dependencies. Prioritize obligations with severe consequences or near deadlines.

### Step 5: Link controls

Identify policies, processes, technology, and activities helping fulfill obligations. Clearly document missing parts or specific requirements.

### Step 6: Build the monitoring plan

Select methods, frequency, data sources, evidence, metrics, thresholds, and pass/fail criteria.

### Step 7: Execute monitoring

Collect data, inspect samples, observe, interview, analyze logs, or verify records per plan.

### Step 8: Evaluate results

Compare actual status against obligations and criteria. Classify as pass, deviation, insufficient evidence, or undetermined.

### Step 9: Handle and escalate

Assign findings, assess impact, determine notification obligations, and deploy temporary measures when needed.

### Step 10: Remediate and verify

Track plans, verify completion evidence, and test operating effectiveness.

### Step 11: Report

Aggregate results, trends, material issues, residual risk, and decisions needed by governance levels.

### Step 12: Review and improve

Update the compliance universe, methodology, metrics, controls, and monitoring schedule per changes or lessons learned.

### Process flow

~~~text
Identify obligation sources
          |
          v
Determine applicability and scope
          |
          v
Assign owners and assess risks
          |
          v
Link controls, metrics, evidence
          |
          v
Plan and execute monitoring
          |
          v
Evaluate results and detect deviations
          |
          v
Escalate, remediate, and verify
          |
          v
Report, update, and improve
~~~

## 18. Roles and responsibilities

Compliance monitoring requires coordination among management, compliance, legal, information security, and operational units.

| Role | Typical responsibility |
|---|---|
| Board / Risk committee | Oversees overall compliance levels and material issues |
| Executive management | Allocates resources, resolves cross-unit issues, and receives reports |
| Compliance department | Maintains methodology, compliance universe, monitoring schedule, and reports |
| Legal | Interprets legal obligations, advises on changes and disputes |
| CISO / Information security | Manages security controls and provides technical evidence |
| Obligation owner | Tracks obligations within assigned scope and reports changes |
| Control owner | Executes controls, retains evidence, and remediates deviations |
| Unit manager | Ensures resources and operational accountability |
| Vendor management | Tracks third-party obligations and controls |
| Privacy / Data owner | Evaluates data protection obligations and measures |
| Internal audit | Independently assesses compliance program and controls |

### Illustrative RACI

RACI stands for Responsible (executes), Accountable (ultimately accountable), Consulted (advises), and Informed (notified).

| Activity | Obligation owner | Compliance | Legal | Control owner | Governance level |
|---|---|---|---|---|---|
| Identify obligations | R | A/R | C | C | I |
| Determine applicability | R | A/C | R/C | C | I |
| Assess risks | R | A/C | C | C | I |
| Design monitoring | R | A | C | R | I |
| Execute controls | A/C | C | I | R | I |
| Assess deviations | R | A/R | C | C | I |
| Decide actions | R | C | C | R | A per authority |
| Material reporting | C | R | C | C | A |
| Verify remediation | R | A/C | C | R | I |

The matrix must be tailored to organizational structure. Compliance can coordinate and challenge results, yet does not automatically replace the responsibility of units owning operations.

## 19. Real-world example: monitoring access rights management

### Context

An organization processes customer data and has an obligation to ensure only authorized persons can access data. Internal policy requires access provisioning upon approval, applying least privilege, and periodic access reviews.

### Monitoring design

The organization establishes links across obligations, risks, and controls:

- Obligation: protect data and restrict access appropriately.
- Risk: inappropriate accounts may access data.
- Controls: provisioning approvals, MFA, PAM, periodic reviews, and access revocation.
- Owners: data owners, IAM, and application managers.
- Metrics: unreviewed privileged accounts, overdue rights, accounts lacking MFA.
- Evidence: permission lists, tickets, logs, and review reports.

### Execution

Monthly, the IAM team reconciles accounts against HR sources and vendor rosters. Quarterly, application owners confirm access rights. Systems continuously alert on privileged accounts lacking MFA or log sources stopping transmission.

### Findings

Monitoring detects a vendor account still retaining privileges after the support contract ended. The team verifies contract end date, usage logs, and revocation tickets. Access is revoked per procedure, evidence is preserved, and similar account scope is reviewed.

### Remediation and verification

Root cause shows the contract termination process did not automatically trigger access revocation. The organization updates vendor offboarding procedures, links contract events with IAM, and sets tracking metrics. Post-deployment, monitoring samples terminated contracts to verify access is revoked on time.

## 20. Real-world example: monitoring incident notification obligations

A service processes data for multiple customers with distinct contractual clauses on incident notification. Deadlines and focal points may differ across contracts.

The organization builds a customer-specific obligations catalog linked to services and data types. The incident response process includes steps to identify affected customers, look up contract clauses, consult legal, and record notification dispatch timestamps.

Periodic monitoring checks:

- Whether the active contracts catalog is updated.
- Whether contact focal points and approvers remain accurate.
- Whether playbooks cover differing deadlines.
- Whether exercises test clause lookup capability.
- Whether incident records capture triage, decision, and notification timestamps.

When an incident occurs, the response team uses the obligations matrix to identify affected customers and corresponding deadlines. Post-incident, compliance inspects records and evaluates whether the process met clauses. An internally set timeframe does not replace looking up the exact clauses for each customer.

## 21. Integrating compliance monitoring with change management

Any significant change can create new obligations or alter compliance scope. Monitoring must integrate with:

- Project management and product launches.
- System and architecture change management.
- Procurement and vendor selection.
- Contract management and renewals.
- Data management and privacy.
- Personnel and role changes.
- Geographic or market expansion.
- Business process changes.

### Compliance checkpoints in change management

Before approving a change, determine:

- Which obligations are affected?
- Do data, user, and third-party scopes change?
- Are there new requirements on security, retention, notification, or reporting?
- Are current controls still appropriate?
- Do contracts, policies, or training need updating?
- Who is responsible and what evidence must be generated?
- Are risk assessments or exception approvals needed?

If a change is deployed before compliance assessment, the organization may create gaps that monitoring only discovers afterward.

## 22. Managing data and compliance monitoring tools

Tools can support managing obligations, schedules, evidence, metrics, alerts, and actions. However, tools do not decide on their own which obligations apply or prove accurate results if input data is unreliable.

### Tool components

- Compliance universe and obligations repository.
- Obligation – risk – control matrix.
- Monitoring schedule and task assignment workflows.
- Evidence repository and metadata.
- Metric dashboards and alerts.
- Gap, exception, and action management system.
- Legal and contractual change tracking.
- Integrations with GRC, IAM, SIEM, ticketing, and vendor management.

### Data governance requirements

- Owners for each field and data source.
- Version and change history maintenance.
- Checks for missing, duplicate, or outdated data.
- Recording update timestamps and sources.
- Restricting view, edit, approve, and delete permissions.
- Data export and traceability mechanisms.
- Checking integrations and handling when data sources stop working.

### Controlled automation

Automation is useful for metrics with clear data sources and deterministic criteria, such as expiration dates, MFA status, or log sources. Conclusions requiring legal interpretation, impact assessment, or risk acceptance decisions still require review by authorized persons.

## 23. Managing exceptions, overdue items, and recurring issues

A monitoring program must track not only current-period outcomes but also backlog issues.

### Exceptions

Each exception needs an ID, related requirement, rationale, scope, approver, compensating measures, duration, and review conditions. Determine whether an exception is permitted under the obligation source or is merely a deviation from internal policy.

### Overdue items

When monitoring activities or corrective actions become overdue:

1. Record the deadline and reason for delay.
2. Identify risk during the waiting period.
3. Apply temporary measures if needed.
4. Escalate per severity and charter.
5. Set a new deadline and approver.
6. Track until completion and verification.

Do not automatically extend a legal or contractual obligation via internal decision.

### Recurring issues

If the same deviation appears across multiple periods, perform root cause analysis and examine whether:

- Controls were designed incorrectly.
- Responsibilities are unclear.
- Data sources are incomplete.
- Tools do not support the activity.
- Resources or skills are insufficient.
- Metrics fail to detect the issue.
- Prior recommendations only treated symptoms.

Recurring issues may indicate the governance system has not yet resolved the root cause.

## 24. Metrics for evaluating the monitoring program

In addition to per-obligation metrics, the organization must evaluate overall program effectiveness.

| Metric | Meaning |
|---|---|
| Percentage of obligations identified and assessed for applicability | Compliance universe coverage |
| Percentage of obligations with owners | Clarity of responsibility |
| Percentage of obligations linked to controls | Degree of translating requirements into operations |
| Percentage of monitoring completed on schedule | Operational discipline |
| Percentage of evidence meeting requirements | Record quality |
| Time to detect deviations | Early detection capability |
| Time from detection to escalation | Coordination effectiveness |
| On-time gap remediation rate | Treatment effectiveness |
| Percentage of actions verified effective | Issue closure quality |
| Number of recurring deviations | Degree of addressing root causes |
| Percentage of changes compliance impact-assessed | Integration of monitoring into change management |
| Number of approaching obligations or contracts without plans | Proactiveness |

Do not use a single overall percentage to declare "compliant." Analyze by obligation type, materiality, scope, and evidence quality.

## 25. Common risks and mistakes

- **Incomplete compliance universe:** missing new obligations, contracts, or in-scope activities.
- **Not determining applicability:** mistakenly including obligations or excluding obligations without basis.
- **No owner:** obligations exist in the catalog yet nobody is accountable.
- **Monitoring only policies:** failing to inspect actual operational activities.
- **Inappropriate frequency:** inspecting too infrequently relative to rate of change or obligations.
- **Relying solely on dashboards:** data is wrong or missing yet statuses still show green.
- **Not tracking legal changes:** continuing to apply outdated versions.
- **Overlooking individual contracts:** using one generic process for all customers despite differing terms.
- **Believing vendors carry full responsibility:** failing to monitor the organization's share of obligations.
- **Confusing missing evidence with zero breach:** ignoring record retention obligations or concluding too hastily.
- **Not classifying deviations:** severe issues fail to escalate on time.
- **Closing gaps without verification:** relying solely on verbal confirmation or ticket closure.
- **Prolonged exceptions:** temporary decisions become permanent states.
- **Not integrating change management:** new obligations arise while monitoring remains unupdated.
- **Focusing on volume:** counting completed activities instead of evaluating outcomes.
- **Not protecting evidence:** sensitive data is accessed or shared improperly.

## 26. Compliance monitoring checklist

When building or reviewing a program, confirm:

- Compliance universe includes relevant obligation sources.
- Applicability, legal entities, scope, and effective dates have been determined.
- Obligations are classified by nature and materiality.
- Each obligation has an owner and backup when needed.
- Obligations are linked to risks and controls.
- Monitoring methods, frequencies, and triggers are defined.
- Metrics have definitions, data sources, thresholds, and actions.
- Evidence has appropriate scope, timeframe, and metadata.
- Processes exist to track legal and contractual changes.
- Vendor oversight and inherited controls are covered.
- Deviations are classified, escalated, and remediated.
- Exceptions have authority, duration, and review conditions.
- Corrective actions are verified for effectiveness.
- Reports to leadership reflect risks and decisions needed.
- Tools, data, and access rights are governed.
- The program is reviewed and improved based on events, results, and lessons learned.

## 27. Conclusion

Compliance monitoring is systematic tracking to determine whether an organization is meeting applicable legal, regulatory, contractual, policy, and committed obligations. An effective program starts from a complete compliance universe, determines applicability and scope, assigns owners, links obligations to risks and controls, and then designs suitable methods, frequencies, metrics, and evidence.

Organizations must combine continuous, periodic, and event-driven monitoring; track legal, contractual, and vendor changes; verify evidence; handle deviations and escalate promptly; and report and improve. Dashboards or certifications do not replace verifying individual obligations. When monitoring is integrated into operations and change governance, the organization can detect issues early, maintain accountability, and manage compliance risk based on evidence.
