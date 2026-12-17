# Vendor monitoring

Many critical organizational operations depend on vendors: cloud infrastructure, data centers, software, data processing services, technical support, payments, logistics, and outsourced services. Pre-contract due diligence provides an understanding of initial capabilities and risks, but it does not guarantee the vendor will maintain quality and controls throughout the engagement. Services may evolve, staff may turn over, new vulnerabilities may emerge, subcontractors may be added, and financial or operational conditions may deteriorate.

**Third-party monitoring (vendor monitoring)** is the continuous or periodic tracking activity to verify that a vendor fulfills obligations, maintains controls, and meets agreed service levels, while detecting changes, incidents, and emerging risk signals that could affect the organization. Monitoring combines operational data, metrics, control reports, evidence, vendor communications, and independent assessments commensurate with criticality.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, risk appetite definition, impact assessment, and treatment selection through residual risk tracking. Vendor monitoring connects those activities to third parties involved in processing data or delivering services. The goal is to maintain up-to-date risk visibility, ensure accountability is fulfilled, and provide grounds to continue, adjust, restrict, or terminate a service relationship.

## Learning objectives

After this lesson, learners will be able to:

- Explain the purpose and principles of vendor monitoring across the service relationship lifecycle.
- Tier vendors based on criticality, data, access rights, substitutability, and disruption impact.
- Identify contractual obligations, controls, SLAs, KPIs, KRIs, and evidence to monitor.
- Design a risk-based monitoring plan covering cadence and trigger events.
- Evaluate vendor control reports, certifications, test results, and operational data.
- Track incidents, vulnerabilities, service changes, subcontractors, and concentration risks.
- Analyze deviations, require remediation, escalate, and accept residual risk.
- Maintain traceable monitoring records, metrics, and reports.
- Prepare monitoring for renewal, transition, or service termination.

## 1. What is vendor monitoring?

Vendor monitoring is the process of collecting and evaluating information during service delivery to determine whether the vendor continues to meet agreed requirements and whether risk remains acceptable. It can include tracking SLAs, inspecting control reports, reviewing incidents, verifying evidence, on-site assessments, checking subcontractors, and reviewing changes.

Examples:

- Tracking availability, response times, and recovery times of a cloud service.
- Reviewing access control reports and support access logs of a data-processing vendor.
- Checking whether the vendor reports incidents within contractual deadlines.
- Verifying that findings in the vendor's assurance reports have been remediated.
- Tracking changes in data processing locations or additions of subcontractors.
- Assessing financial capacity, key personnel, and service continuity when a vendor faces disruption.

### Monitoring differs from initial due diligence

Pre-engagement due diligence creates a point-in-time assessment to support vendor selection and approval. Monitoring updates that assessment throughout the engagement as risks and service conditions change. A previously compliant vendor may fall short after changing architecture, migrating data, suffering an incident, or engaging additional subcontractors.

### Monitoring is more than SLA tracking

SLAs typically measure service quality such as uptime or response time. However, a service can meet its SLA while harboring security weaknesses, poor access management, or failing incident notification duties. Monitoring must cover service performance, information security controls, compliance, resilience, and business risk.

### Monitoring is the service-consuming organization's responsibility

The vendor is accountable for fulfilling its obligations, yet the organization must still manage risks associated with the outsourced service. Outsourcing does not automatically transfer governance accountability, data protection duties, or oversight obligations away from the organization.

## 2. Why is vendor monitoring needed?

### Detecting control degradation

Controls may be well implemented at contract start but degrade due to changes in staffing, configurations, tools, processes, or subcontractors. Monitoring identifies signs of degradation before they escalate into major incidents.

### Verifying service commitments

Metrics and periodic reports reveal whether the vendor meets deadlines, quality, capacity, and reporting duties. This data supports contract management, billing, renewals, and service scope adjustments.

### Managing information security and data risks

Vendors may access systems, data, privileged accounts, or operational environments. Tracking access rights, vulnerabilities, encryption, logs, and incident handling reduces risks of data leakage, alteration, or loss.

### Managing changes and dependencies

Vendors may change locations, platforms, subcontractors, support models, or processing workflows. These changes can alter legal scope, data exposure, architecture, and risk levels. Monitoring provides a mechanism to detect and assess impact.

### Ensuring continuity and recovery capability

A vendor may experience infrastructure outages, staff shortages, insolvency, or cyberattacks. Tracking recovery test results, continuity plans, redundancy capacity, and dependencies helps the organization prepare response options.

### Supporting decisions to continue or change relationships

Monitoring data supports decisions to require remediation, restrict privileges, increase inspections, amend clauses, transition services, or terminate contracts. Data-driven decisions avoid arbitrary reactions or waiting until an incident strikes.

## 3. Monitoring scope and lifecycle

Monitoring should be designed across the third-party relationship lifecycle, from classification to service conclusion.

### Before service commencement

The organization assigns a service owner, criticality tier, data scope, access rights, dependencies, obligations, and monitoring criteria. Contract clauses must stipulate rights to receive reports, incident notifications, inspection rights, subcontractor governance, remediation, and termination support.

### During implementation and handover

Verify actual service scope, accounts, connections, data, configurations, integration points, and activated controls. Establish a baseline to compare performance and risk in future periods.

### During operations

Track metrics, reports, controls, incidents, changes, and corrective actions at a risk-based frequency. Conduct periodic reviews and supplemental assessments upon significant events.

### At renewal or contract amendment

Evaluate monitoring outcomes, open findings, residual risk, service changes, clauses, and alternatives. Do not auto-renew merely because the service is running; confirm current conditions and risk levels.

### During transition or termination

Track data migration plans, revocation of accounts and access, return or deletion of data, asset handover, record retention, and confirmation that dependencies are resolved. Risks can persist after termination if data, copies, or access rights are not revoked.

## 4. Risk-based vendor tiering

Not every vendor needs identical monitoring frequency and depth. Tiering directs resources toward parties capable of causing major impact.

### Tiering criteria

- **Service criticality:** does the service support essential processes or important systems?
- **Data:** does the vendor process personal data, sensitive data, trade secrets, or specially regulated data?
- **Access rights:** does it have remote access, privileged accounts, keys, source code, or production access?
- **Dependency level:** can the organization keep operating if the service is disrupted?
- **Substitutability:** are other vendors or viable internal alternatives available, and how long is transition?
- **Connectivity scope:** how many systems, legal entities, or units connect to the service?
- **Sub-outsourcing:** to what extent does the vendor rely on subcontractors or external platforms?
- **History and capability:** are there incidents, recurring findings, financial distress, or capacity shortfalls?
- **Obligations and audit rights:** do contracts carry specific terms on data, notification, audits, or service continuity?

### Example tiering

| Tier | Illustrative characteristics | Reference monitoring approach |
|---|---|---|
| Critical | Supports essential services, processes sensitive data, holds privileged access, or hard to replace | Frequent metric tracking, periodic control reviews, independent assessments, and executive reporting |
| High | Involves important data, deep integrations, or major disruption impact | Quarterly or risk-based periodic reviews, tracking findings and changes |
| Medium | Limited scope, controlled, and relatively feasible alternatives | Appropriate periodic reviews focusing on SLAs, incidents, and core obligations |
| Low | Minimal data, no critical access, limited impact | Periodic confirmation, event tracking, and basic clause oversight |

Tiers and frequencies are illustrative only. Organizations must define thresholds, scoring methodologies, and approval authorities aligned with their risk appetite.

### Do not rely solely on scores

A vendor with a low composite score can still be critical if it holds sensitive data or represents a single point of dependency. Mandatory escalation criteria are needed, such as production admin access, processing sensitive data, supporting essential services, or lacking alternatives within a tolerable timeframe.

### Reassessing tiers

Tiering must be updated when services expand, data changes, new permissions are granted, subcontractors change, major incidents occur, or dependencies shift. Do not keep the initial tier static throughout the contract if conditions change.

## 5. Defining requirements and obligations to monitor

Monitoring plans must stem from vendor commitments and risks the organization must control.

### Sources of requirements

- Master agreements, addenda, SLAs, and data processing agreements.
- Organizational information security policies and standards.
- Legal or regulatory requirements applicable to the activity.
- Customer or partner obligations the organization must flow down to the vendor.
- Initial due diligence results and risk acceptance decisions.
- Remediation plans, post-audit commitments, or exception conditions.
- Architecture documentation, service descriptions, and responsibility matrices.

### Translating requirements into monitoring criteria

Requirements should convert into inspectable criteria. For instance, "the vendor protects access" must translate into account management practices, MFA, access approvals, periodic reviews, logging, revocation, and supporting evidence.

### Separating responsibilities of both parties

In shared service models, vendor and customer may jointly own different control layers. Establish a responsibility matrix defining who configures, operates, monitors, and supplies evidence. Do not assume the vendor owns configurations or data controlled by the organization.

### Linking to the risk register

Each obligation or monitoring checkpoint should link to relevant Risk IDs, Control IDs, System IDs, and owners where appropriate. If one vendor supports multiple systems, distinguish shared risks from service-specific impacts to avoid omissions or double counting.

## 6. Designing the monitoring plan

A monitoring plan describes what to track, who executes it, using which data sources, at what frequency, and when action is required.

### Plan components

| Component | Question to answer |
|---|---|
| Vendor and service | Who is being monitored and what service do they provide? |
| Criticality | What is the tier and its rationale? |
| Scope | Which systems, data, locations, legal entities, and processes are involved? |
| Obligations | Which contractual, policy, and compliance criteria need tracking? |
| Risks | What are the critical risk scenarios and residual risks? |
| Metrics | Which KPIs, KRIs, SLAs, and alert thresholds are used? |
| Evidence | Which reports, logs, certifications, test results, or attestations are required? |
| Frequency | Continuous, monthly, quarterly, annual, or event-driven? |
| Owner | Who collects, reviews, confirms, and approves? |
| Escalation | What conditions trigger reporting, remediation demands, or service restrictions? |
| Record retention | Where is it stored, who accesses it, and what is the retention period? |

### Choosing frequency by risk

Frequency depends on criticality, rate of change, detectability, exposure, and tolerable latency. Availability metrics may be tracked continuously or monthly; independent control reports may be reviewed periodically; subcontractor changes must be notified in advance or promptly upon occurrence per contract.

### Combining periodic and event-driven monitoring

Scheduled reviews maintain oversight cadence. Event-driven monitoring enables rapid reaction to incidents, location shifts, critical vulnerabilities, M&A activity, subcontractor changes, or signs of financial distress. Both approaches complement each other.

### Setting acceptance criteria and alert thresholds

Every metric requires a defined formula, data source, measurement period, threshold, breach handling, and decision authority. Simply writing "track SLA" without defining measurements and thresholds produces reports that cannot drive decisions.

### Defining exemptions or reduced monitoring

If a vendor has low criticality or processes no data, lighter monitoring can apply. However, rationale, approver, and reassessment conditions must be documented; never exempt a vendor from monitoring solely due to low contract spend.

## 7. Tracking SLAs, KPIs, and KRIs

SLAs, KPIs, and KRIs offer distinct perspectives. Use them appropriately and pair them with qualitative evidence.

### SLA — Service Level Agreement

SLAs define committed service levels, such as uptime, response times, recovery times, request turnaround, or incident notification timelines. Define measurement logic, excluded maintenance windows, data sources, calculation rules, and breach remedies.

### KPI — Key Performance Indicator

KPIs track operational execution effectiveness, such as on-time ticket resolution rate, change success rate, action completion time, or on-time report delivery rate. KPIs evaluate operational capability and quality.

### KRI — Key Risk Indicator

KRIs reflect rising risk signals, such as overdue critical vulnerabilities, unreviewed privileged accounts, recurring incidents, control failure rates, or concentration on a single subcontractor. KRIs warn before impacts materialize or escalate.

### Example indicators

| Category | Indicator | How to use |
|---|---|---|
| SLA | Service availability rate | Compare against contract threshold and analyze downtime |
| SLA | Incident response and recovery time | Check by severity and start/stop timestamps |
| KPI | On-time support request rate | Evaluate task execution efficiency |
| KPI | On-time periodic report delivery rate | Track reporting discipline and data dependencies |
| KRI | Overdue critical vulnerabilities | Alert on unaddressed exposure |
| KRI | Information security incidents by severity | Track trends and impact |
| KRI | Reviewed support account rate | Assess access control effectiveness |
| KRI | Overdue assurance findings | Track lingering control risk |
| KRI | Dependency concentration on one vendor or subcontractor | Identify concentration risk |

### Avoiding manipulated or misleading metrics

An SLA may look green if the vendor excludes maintenance windows or certain outages under contract definitions. Understand formulas and cross-check with actual service experience. Low incident counts can also stem from under-reporting; check organizational logs, complaints, alerts, and events.

### Distinguishing point results from trends

Meeting targets in one period does not prove risk remains low. Track trends, volatility, recurring incidents, and exposure windows. If a metric improves due to a formula change, record it to prevent invalid comparisons.

## 8. Monitoring information security controls

Vendor monitoring must verify controls tailored to service type, access level, and processed data.

### Identity and access management

Track vendor accounts, privileged rights, MFA, remote access, approvals, reviews, and revocations. Verify that shared accounts, emergency accounts, and service accounts are properly governed.

### Vulnerability and patch management

Monitor discovery, triage, remediation, and verification workflows. Inspect severity, exploitability, age, affected systems, and open exceptions.

### Data protection and encryption

Check classification, access rights, encryption at rest and in transit, key management, retention, deletion, and backup handling. For data-processing services, verify primary data, backups, and support environments if in scope.

### Logging and monitoring

Track log scope, retention, time synchronization, retrievability, and alerting mechanisms. Verify whether the vendor reports significant events on time and supplies sufficient investigation data.

### Change management

Verify whether changes to configuration, architecture, versions, data flows, access rights, and environments are assessed, approved, tested, and notified per conditions.

### Backup and recovery

Track backup outcomes, integrity checks, restore testing, RTO/RPO targets, and fallback dependencies. A "backup succeeded" log does not prove data can be restored completely.

### Incident response

Assess notification workflows, investigation coordination, evidence preservation, recovery support, and root cause analysis. Track post-incident commitments and verify recurrence prevention measures.

### Personnel and awareness

For services where vendor staff access data or systems, monitor permitted background checks, training, confidentiality commitments, staff turnover, and access revocation upon offboarding.

## 9. Evaluating vendor assurance reports and certifications

Vendors may supply audit reports, certifications, penetration test summaries, or control reports. These documents are valuable, but scope and limitations must be checked before relying on them.

### Check entity and scope

Confirm covered legal entities, services, systems, locations, processes, and subcontractors. A corporate-level report may exclude the specific service or data center used by the organization.

### Check reporting period and issue date

Identify the audit period, issue date, gap between period end and present, and subsequent material events. An outdated report may not reflect current architecture or controls.

### Read opinion type

Distinguish point-in-time design reports from period-based operating effectiveness reports. Review opinions, exceptions, findings, scope limitations, and management responses.

### Check complementary user entity controls

Some reports list controls the customer must execute itself for the overall control model to meet objectives. The organization must identify those responsibilities and verify implementation; never assume the vendor covers everything.

### Check findings and actions

Assess severity, scope, remediation status, and verification evidence. If findings relevant to the used service remain open, evaluate residual risk and demand concrete plans.

### Supplement assessments when reports are insufficient

If a report excludes critical scope, periods, or controls, request supplemental evidence, vendor attestations, separate independent assessments, or exercise contractual inspection rights. Never treat a certificate as blanket assurance over all risks.

## 10. Monitoring subcontractors and the supply chain

Prime vendors may engage subcontractors, platforms, or other services to deliver obligations. Risks can emerge at any link in the chain.

### Maintain a subcontractor inventory

Record name, service, location, data types, access rights, criticality, and relationship to the prime vendor. Clarify who can alter subcontractors and notice or approval rules.

### Track changes

Require prior notice or contractual timeframe notice when adding, replacing, or terminating subcontractors. Assess impact on data, locations, access rights, obligations, and auditability.

### End-to-end accountability

Contracts must clarify how the prime vendor accounts for subcontractor actions, security flow-down, incident notification, audit rights, and remediation. Do not assume obligations flow down completely merely because the vendor signed a subcontract.

### Concentration risk

Multiple vendors may share the same platform, data center, or identity provider. An outage at a shared subcontractor can disrupt several services simultaneously. Organizations must identify concentration points and evaluate fallback options.

### When full details cannot be obtained

If a vendor withholds certain details as trade secrets, determine minimum information needed to evaluate risk, such as service type, location, certifications, or independent audit results. Document limitations and evaluate whether transparency matches criticality.

## 11. Tracking incidents, vulnerabilities, and material changes

Monitoring needs reactive mechanisms when events substantially alter risk levels.

### Information security incidents

When a vendor reports an incident, identify affected services, data, systems, timing, scope, impact, and notification duties. Track investigation, evidence preservation, recovery, updates, and preventive actions.

### Critical vulnerabilities

Request vendor details on affected components, exploitability, interim mitigations, patch timelines, and verification evidence. Assess whether the organization must isolate connections, restrict privileges, or temporarily shift services.

### Architecture or location changes

Changes to cloud regions, data centers, processing locations, encryption models, or interfaces can shift obligations and risk. Conduct impact assessments before changes take effect if contracts require notice or approval.

### Access and personnel changes

Monitor support staff, administrators, service accounts, and subcontractors. When personnel change, access must be updated or revoked per process and evidence.

### Financial or operational decline

Signals such as delayed payroll, key staff layoffs, restructuring, disputes, prolonged outages, or ownership changes can threaten service continuity. Assess continuity and transition plans.

### Triggering reassessment

Material events must initiate a new risk assessment or update existing files. Do not wait for the annual review cycle if conditions change substantially.

## 12. Periodic evaluations and service review meetings

Periodic reviews consolidate fragmented data and align decisions between vendor and organization.

### Pre-meeting preparation

- Gather prior-period SLAs, KPIs, KRIs, and operational reports.
- Aggregate incidents, vulnerabilities, changes, findings, and open actions.
- Review assurance reports, certifications, and test results.
- Check new subcontractors, locations, access rights, and dependencies.
- Identify items requiring decisions, resources, or escalation.
- Distribute agenda and data beforehand so owners can prepare.

### Meeting agenda

1. Service health and SLA outcomes.
2. Incidents, root causes, impacts, and lessons learned.
3. Information security controls and material changes.
4. Vulnerabilities, assurance findings, and remediation plans.
5. Subcontractors and supply chain dependencies.
6. Continuity, recovery, and testing capability.
7. Residual risks, exceptions, and threshold breaches.
8. Actions, owners, deadlines, and next decisions.

### Minutes and tracking

Minutes must document attendees, reviewed data, decisions, disagreements, actions, owners, deadlines, and escalation items. Track actions in a system with unique IDs; never leave them solely in meeting notes.

### Review cadence

Critical vendors may require monthly or quarterly reviews; lower-criticality vendors may follow longer cycles. Cadence must match risk, rate of change, and contract requirements. Severe incidents may necessitate ad-hoc meetings.

## 13. Managing deviations, remediation, and escalation

When a vendor misses requirements, the organization must respond systematically to reduce risk and ensure effective action.

### Classifying deviations

Deviations include missed SLAs, missing evidence, control failures, vulnerability discoveries, clause breaches, late notifications, unapproved changes, or recurring incidents. Each type requires defined severity, impact, and handling path.

### Requiring remediation plans

Plans should specify root cause, impact scope, corrective actions, recurrence prevention, owner, resources, interim milestones, due date, and verification evidence. A vague promise to "improve" cannot close an issue.

### Interim measures

While awaiting remediation, the organization may restrict access, heighten monitoring, reduce shared data, pause features, shift partial workloads, or activate fallback plans. Measures must be risk-assessed and approved per authority.

### Verifying completion

Never close findings based solely on vendor self-reported status. Inspect evidence, test outputs, or appropriate independent reports. If remediation is partial, keep open items tracked and assess residual risk.

### Escalation

Escalation triggers include severe incidents, mandatory obligation breaches, repeated SLA misses, overdue actions, withheld evidence, unauthorized changes, or risks exceeding appetite. Escalation paths run from service manager to vendor manager, risk owner, executive leadership, and risk committee per authority matrix.

### Accepting residual risk

If immediate remediation is infeasible, the risk owner must assess residual risk and submit to authorized approvers. Decisions must document scope, duration, compensating controls, review triggers, and exit plans. Unremediated vendor issues never constitute automatic risk acceptance.

## 14. Concentration risk and substitutability

An organization may rely on one vendor across multiple services or on a shared subcontractor. An incident at a concentration point can disrupt many systems simultaneously.

### Identifying concentration

Analyze by vendor, parent company, subcontractor, platform, geographic region, data center, technology, and key personnel groups. Identify indirect links rather than viewing only direct contracting vendors.

### Assessing cascading impact

Determine which services, processes, legal entities, and customers are impacted if a shared vendor or platform fails. Evaluate impacts on data, payments, identity, support, backups, and monitoring.

### Substitutability

Evaluate feasibility of switching to another vendor or internal operation, transition duration, compatibility, data portability, format dependencies, and staffing capacity. An alternative has value only if planned and appropriately tested.

### Concentration reduction plans

Mitigate via diversification, redundancy, portable designs, independent backups, transition support clauses, or reducing dependency scope. Weigh cost, complexity, and new risks introduced by managing multiple vendors.

### Do not confuse multi-vendor with independent redundancy

Two vendors may rely on the same underlying platform, subcontractor, or region. Verify true supply chain independence before concluding concentration risk is reduced.

## 15. Managing monitoring records and evidence

Monitoring records must allow the organization to trace which vendors were monitored, which criteria applied, who reviewed them, what was found, and what decisions were made.

### Core records

- Vendor, service, and tier inventory.
- Contracts, SLAs, addenda, and responsibility matrices.
- Monitoring plans, KPIs, KRIs, and alert thresholds.
- SLA, operational, security, and continuity reports.
- Assurance reports, certifications, penetration tests, and test results.
- Subcontractor lists, locations, and related changes.
- Incident logs, vulnerability logs, and change logs.
- Service review minutes and decisions.
- Findings, remediation plans, verification evidence, and status.
- Risk assessments, exceptions, and risk acceptance decisions.
- Renewal, transition, and service termination files.

### Evidence quality

Evidence should record source, timestamp, scope, creator, reviewer, and result. An SLA chart without metric definitions or data sources may be insufficient proof. A certificate lacking service scope cannot prove all relevant controls are covered.

### Protecting information

Vendor files may contain personal data, contract terms, technical weaknesses, and trade secrets. Classify, restrict access, store securely, share on a need-to-know basis, and retain audit trails.

### Data linking

Link records with Supplier ID, Contract ID, Service ID, System ID, Risk ID, Control ID, Incident ID, and Action ID where appropriate. Stable identifiers enable aggregation and prevent confusing similarly named vendors.

## 16. Metrics for evaluating monitoring effectiveness

Metrics should reflect oversight quality and risk control capability, not merely counts of meetings held or reports received.

| Dimension | Reference indicator | Meaning |
|---|---|---|
| Coverage | Share of critical vendors with approved monitoring plans | Measures program coverage |
| Timeliness | Share of reports and reviews completed on schedule | Tracks monitoring discipline |
| SLA | Share of service metrics meeting thresholds | Assesses commitment quality |
| Security | Overdue critical vulnerabilities and open control findings | Identifies unaddressed risk |
| Incidents | Incident count by severity and notification time | Evaluates detection and coordination |
| Remediation | Share of corrective actions verified on time | Evaluates issue resolution effectiveness |
| Evidence | Share of evidence requests fulfilled completely and on time | Evaluates accountability |
| Supply chain | Share of critical vendors with updated subcontractor lists | Tracks chain transparency |
| Concentration | Number of critical services dependent on one vendor or platform | Identifies concentration points |
| Renewal | Share of critical contracts risk-reviewed prior to renewal | Ensures data-driven decisions |
| Exit readiness | Share of critical services with reviewed transition/exit plans | Evaluates exit capability |

Every metric requires a formula, denominator, data source, frequency, owner, and threshold. Never rely on a single metric to conclude a vendor is safe or unsafe.

### Reporting by criticality

Leadership needs visibility specifically into critical vendors, threshold breaches, severe incidents, overdue actions, and unassessed changes. Aggregate reporting must not mask critical issues inside portfolio-wide averages.

## 17. Roles and responsibilities

Effective monitoring requires coordination among service owners, vendor managers, risk owners, and control functions.

| Role | Responsibility |
|---|---|
| Business / Service owner | Accountable for service objectives, outage tolerance, and business outcomes |
| Vendor / Third-party manager | Manage relationship, contracts, review schedule, obligations, and vendor communication |
| Risk owner | Manage risk scenarios, evaluate residual risk, and escalate |
| Control owner | Track relevant controls and confirm operational evidence |
| System / Data owner | Confirm systems, data, access rights, and technical impact |
| Security / GRC | Set security criteria, assess risk, and track findings |
| Legal / Compliance / Privacy | Review obligations, contracts, data, and sharing rights |
| Procurement | Coordinate selection, commercial terms, and renewals |
| Action owner | Execute remediation actions and supply evidence |
| Executive sponsor / Risk committee | Decide issues beyond delegated authority, resources, and acceptance levels |
| Vendor | Fulfill obligations, report, notify changes, and remediate per contract |

### Distinguishing vendor manager and risk owner

The vendor manager coordinates the relationship and contract execution. The risk owner is accountable for managing a risk scenario. The two roles collaborate but do not replace each other. One vendor may involve multiple risk owners if it supports multiple services or processes multiple data types.

### Illustrative RACI

| Activity | Service owner | Vendor manager | Risk owner | Security / GRC | Vendor |
|---|---|---|---|---|---|
| Vendor tiering | A | R | C | C | I |
| Establish monitoring plan | A | R | C | R/C | C |
| Deliver service reports | I | C | I | I | A/R |
| Verify security controls | C | C | C | A/R | R/C |
| Assess incident risk | C | C | A/R | R/C | R/C |
| Track corrective actions | C | R | A | C | R |
| Renewal decision | A | R | C | C | I |

This RACI is illustrative only. Organizations must adapt it to structure, authority, and contract terms; never assign ultimate accountability for internal organizational risk decisions to the vendor.

## 18. Vendor monitoring process

The following workflow converts requirements and risks into operational oversight activities.

### Step 1: Confirm inventory and tiering

Identify vendor, service, legal entity, systems, data, and criticality. Review tiering rationale and owners.

### Step 2: Identify obligations and criteria

Compile contracts, SLAs, policies, legal requirements, and approval conditions. Translate into criteria, metrics, and required evidence.

### Step 3: Assess risks and dependencies

Review scenarios, impact, access rights, data, subcontractors, substitutability, and concentration risk. Set alert thresholds.

### Step 4: Build monitoring plan

Select activities, data sources, frequencies, owners, reviewers, approvers, and escalation paths. Set periodic schedules and event triggers.

### Step 5: Collect data and evidence

Gather reports, SLA metrics, assurance reports, certifications, logs, test outputs, and change notices. Verify source, scope, and period.

### Step 6: Evaluate results

Compare against criteria, analyze trends, identify deviations, emerging risks, and incomplete evidence. Link to the risk register and issue tracker.

### Step 7: Communicate and verify with vendor

Request explanations, supplemental data, or confirmations. Document comments, disagreements, commitments, and deadlines.

### Step 8: Require remediation or interim measures

Assign action owners, completion criteria, deadlines, and evidence. For high risk, impose restrictions or additional controls per authority.

### Step 9: Escalate and decide

Escalate upon threshold breaches, severe incidents, obligation breaches, or overdue actions. Authorized decision-makers decide whether to continue, restrict, accept risk, change, or terminate.

### Step 10: Review and update records

Update tiering, risk ratings, control status, subcontractors, actions, evidence, and next review date. Retain decisions and history.

## 19. Practical scenario: monitoring a cloud service vendor

An enterprise uses a cloud platform to store customer data and run transactional applications. The vendor is classified as critical because it handles important data, holds infrastructure admin privileges, and is hard to replace quickly.

### Establishing the plan

The organization defines criteria: service availability, incident notification time, support access management, vulnerability handling, encryption, recovery testing, subcontractors, and assurance reporting. Each criterion has an owner, data source, frequency, and threshold.

### Periodic tracking

Monthly, the service owner reviews SLA and incident reports; security/GRC reviews critical vulnerabilities, support privileges, and change notices; the vendor manager tracks actions and contract schedules. Quarterly, the team reviews assurance reports, certification scope, open findings, and recovery test results.

### Detection and assessment

In one period, the vendor reports a critical vulnerability in a management component. No patch is ready yet, but a temporary mitigation exists. The organization identifies affected systems, exploitability, data, exposure window, and mitigation effectiveness. The risk owner assesses residual risk and requires verification evidence.

### Remediation and decision

The vendor supplies a patch timeline, temporary mitigations, and test results. The organization increases monitoring, restricts support privileges, and tracks until patching is verified. If the vendor misses milestones or temporary mitigations fail, the issue escalates to consider service restrictions or transition options.

### Lesson learned

Holding certifications and meeting SLAs do not eliminate the need to track specific vulnerabilities. Monitoring must combine periodic reporting with event-driven assessment and residual-risk-based decisions.

## 20. Practical scenario: data-processing vendor engaging a subcontractor

A customer care service vendor engages another firm to support analytics and store interaction records. The sub-entity can access customer data and hosts infrastructure in a different location than the prime vendor.

### Change discovery

During a review cycle, the vendor manager receives notice that the vendor wishes to add a subcontractor. The organization identifies shared data, purpose, location, access rights, retention, deletion capability, and applicable clauses.

### Impact assessment

The risk owner evaluates risks of unauthorized access, out-of-scope data transfers, auditability challenges, or delayed incident reporting. Legal/privacy verifies contract obligations and data processing conditions. Security inspects access controls, encryption, logs, and access revocation evidence.

### Approval conditions and monitoring

If approved per contract, the organization updates the subcontractor inventory, mandates obligation flow-down, incident notification, audit rights, and periodic evidence. The monitoring plan adds checks on access rights, processing location, and subcontractor assessment outcomes.

### When conditions are unmet

If the vendor provides insufficient information or cannot guarantee obligation flow-down, the organization must request supplements, restrict data scope, or object to the change under contract rights. Decisions must be logged with risk assessment and approver.

## 21. Renewal, transition, and service termination

Monitoring must support lifecycle decisions, not merely track active contracts.

### Pre-renewal review

Before renewal, evaluate SLAs, incidents, findings, actions, residual risk, service changes, business value, vendor capability, and alternatives. Identify clauses to amend, inspection rights, notices, and new responsibilities.

### Decision to continue

Continuation is appropriate when the vendor meets requirements, residual risk stays within limits, and a suitable monitoring plan exists. Record approver, rationale, and conditions.

### Conditional continuation

If issues remain yet are manageable, the organization may mandate a remediation plan, interim controls, deadlines, and revocation triggers. Continuation must be approved per authority and does not waive breach remedies.

### Preparing transition

Transition plans must cover data, formats, usage rights, integrations, parallel run time, staffing, support, and testing. Evaluate outage or data loss risks during migration.

### Termination and revocation

Verify accounts, keys, tokens, connections, and support access are revoked; data and copies are returned or deleted per conditions; assets are handed over; required records are preserved; and relevant subcontractors are addressed. Archive confirmation and termination evidence.

### Post-termination tracking

Certain obligations survive termination, such as confidentiality, investigation support, record retention, or data deletion. Assign an owner to monitor surviving obligations and final closure conditions.

## 22. Common mistakes

**Monitoring only SLAs.** Meeting SLAs does not prove security controls are effective. Monitor risks, data, access rights, incidents, and dependencies.

**Monitoring all vendors identically.** This wastes resources or overlooks critical vendors. Tier based on impact and exposure.

**Relying solely on self-reporting.** Vendor reports must be checked for scope, source, period, and independent evidence when appropriate.

**Treating certifications as comprehensive assurance.** Certifications have specific scopes, periods, and exceptions. Verify whether the actual service is covered.

**Failing to track subcontractors.** Risks may sit deep in the supply chain. Maintain inventories, change notices, and flow-down conditions.

**No thresholds or actions for metrics.** A dashboard without definitions and escalations does not aid decisions. Every metric needs an owner, threshold, and response plan.

**Failing to verify corrective actions.** Vendor-reported "completed" status does not prove issues were resolved effectively.

**Failing to assess changes.** Relocating sites, platforms, or support models can alter risk and obligations. Trigger assessments before or immediately upon changes per agreement.

**Ignoring concentration risk.** Multiple services may rely on one platform or subcontractor. Evaluate simultaneous impact and substitutability.

**Auto-renewing contracts.** Long tenure does not guarantee risk remains acceptable. Review monitoring data before renewing.

**No exit preparation.** When a vendor suffers an incident or terminates abruptly, the organization may fail to retrieve data or revoke access. Maintain transition plans and suitable testing.

**Treating outsourcing as accountability transfer.** The organization must still manage risks to its services, data, and obligations. Define clear responsibilities.

## 23. Self-check questions

1. What is vendor monitoring and how does it differ from pre-contract due diligence?
2. Why is SLA tracking alone insufficient to evaluate vendor risk?
3. Which criteria should be used to tier vendors?
4. Distinguish SLA, KPI, and KRI with examples.
5. Which information fields should a monitoring plan define?
6. When reviewing a vendor assurance report, how should scope, period, and opinion type be checked?
7. Why must complementary user entity controls be verified by the organization itself?
8. Which vendor changes should trigger a risk reassessment?
9. How should subcontractors and concentration risk be monitored?
10. When a vendor has unremediated critical findings, how should the organization track and escalate?
11. Which conditions must be verified prior to contract renewal?
12. Why must a service exit plan include access revocation and data handling?

## Conclusion

Vendor monitoring is systematic oversight to verify that obligations, service quality, and risk controls are maintained throughout the engagement. Programs must tier by criticality, derive criteria from contracts and risks, and combine SLAs, KPIs, KRIs, assurance reports, operational evidence, and event-driven monitoring. Organizations must track security controls, incidents, vulnerabilities, changes, subcontractors, and concentration risk; assign owners, set thresholds, require remediation, and escalate under proper authority. Monitoring outputs must inform renewal, transition, or termination decisions—including revoking access, returning or deleting data, and tracking surviving obligations. When linked to the risk register and contract records, monitoring sustains current visibility, controls residual risk, and enables evidence-based accountability.
