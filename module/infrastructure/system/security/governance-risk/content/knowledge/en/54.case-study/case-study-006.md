# Case Study: Building an Information Security Compliance Program

A compliance program helps an organization identify obligations to fulfill, translate obligations into policies and controls, assign responsibilities, collect evidence, and track execution. In information security risk governance, compliance is not merely preparing documentation for assessments. The program must tie requirements to actual operations, identify gaps, treat risks, and give leadership visibility into where the organization stands.

This case study simulates a digital services company building a compliance program after expanding operations, processing more customer data, and adopting additional cloud vendors. The scenario illustrates setting scope, building an obligation register, assessing risks, designing controls, assigning roles, managing evidence, and reporting progress. Organization names, figures, deadlines, and thresholds in the scenario are hypothetical for educational purposes.

## 1. Organizational Context

An Tin Company provides an order management and customer care platform for retail businesses. The company has around 420 employees, offices in two cities, and a distributed engineering team. The platform runs on cloud infrastructure and integrates with payment gateways, email delivery services, CRM systems, and several operational support vendors.

Over three years, the company rapidly grew its customer base and expanded processed data categories. The platform currently stores account details, contact information, transaction histories, support requests, and customer-uploaded files. Business units use this data to support orders, reconciliation, and reporting.

Previously, compliance activities occurred in silos. InfoSec maintained access policies and vulnerability handling; legal tracked contracts; operations managed backups; HR ran training; each team stored evidence separately. When large customers demanded proof of controls, the company spent significant time gathering documents and discovered several processes lacked clear owners.

Executive management decides to build a unified compliance program to:

- Identify legal, contractual, and internal obligations relevant to operations.
- Know which systems, data, business units, and vendors fall in scope.
- Assess gaps and prioritize remediation by risk.
- Assign owners for each obligation and control.
- Produce traceable, up-to-date, and verifiable evidence.
- Provide reliable reporting to leadership, customers, and audits.

## 2. Initial Problems and Warning Signs

During the first review, the project team notes several issues:

| Indicator | Initial State | Governance Risk |
|---|---|---|
| Decentralized obligations | Requirements scattered across contracts, policies, spreadsheets, and individual emails. | Obligations may be missed or applied inconsistently. |
| Unclear scope | No inventory linking systems and vendors to each obligation. | Hard to know which controls apply where. |
| Ambiguous owners | Some controls list department names with no ultimately accountable person. | Work stalls or no one confirms outcomes. |
| Fragmented evidence | Screenshots, logs, minutes, and policies stored in multiple repositories. | Hard to prove completeness, versions, and timestamps. |
| Untested controls | Policies exist without periodic execution verification. | Organization may confuse control design with actual effectiveness. |
| Prolonged exceptions | Some shared accounts and legacy components accepted across multiple cycles. | Residual risk is not re-evaluated on time. |
| Inconsistent reporting | Units use different definitions for the same metric. | Leadership struggles to compare and prioritize resources. |

The project team realizes that adding another policy folder or preparing documents right before an assessment will not fix root causes. The program must span from obligations to controls, from owners to evidence, and from findings to remediation actions.

## 3. Establishing Program Governance

Executive management appoints a senior sponsor and forms a coordination group comprising representatives from info-sec, legal, compliance, technology, operations, HR, procurement, and business owners. The group agrees every obligation must have an accountable person, applicability scope, corresponding controls, and retained evidence.

### 3.1. Role Structure

| Role | Program Responsibility |
|---|---|
| Program sponsor | Ensures direction, resources, and resolves priority conflicts; reviews critical risks. |
| Compliance program lead | Coordinates planning, maintains the obligation register, tracks progress, and consolidates reports. |
| Legal/compliance | Interprets requirements, determines applicability scope, reviews changes, and advises on obligations. |
| CISO or security lead | Translates requirements into info-sec controls, tracks risks, and evaluates effectiveness. |
| Control owners | Execute controls, provide evidence, and remediate deficiencies within assigned scope. |
| Business/data owners | Define purpose, criticality, data, and operational impacts. |
| Vendor management | Tracks third-party obligations, contracts, assessments, and evidence. |
| Internal audit | Conducts independent assessments per plan and reports findings; does not replace control execution. |
| Risk committee | Reviews threshold breaches, critical exceptions, and residual risks. |

### 3.2. Distinguishing Execution and Verification Responsibilities

Control operators can provide evidence of work done, yet self-certifying effectiveness without proper checks creates blind spots. The company distinguishes:

- Control designer: defines objective, method, and requirements.
- Control operator: performs the activity on schedule or upon events.
- Control owner: holds ultimate accountability for execution and effectiveness.
- Verifier: independently validates or reviews per established mechanisms.

In smaller organizations, one person may wear multiple hats, though conflicts of interest and verification limits must be recognized. Critical controls should have appropriate independent verification.

## 4. Defining Program Scope

The team does not begin by declaring all company activities under one identical scope. They define scope based on services, data, obligations, and risks.

### 4.1. Service and Process Scope

Initial scope includes:

- Order management platform and customer portal.
- Authentication services, APIs, and production databases.
- File storage and notification services.
- Customer support, ticket handling, and transaction reconciliation workflows.
- Development, testing, deployment, and operations environments.
- Employees, contractors, and vendors with access to in-scope systems or data.

Office tools not directly operating the service are logged as supporting systems, with applicable requirements determined accordingly. This prevents overlooking auxiliary systems while keeping scope manageable.

### 4.2. Data Scope

The team inventories data comprising account info, contact info, order histories, support content, customer files, and system logs. Each category is linked to an owner, purpose, classification, storage location, recipients, and planned retention period.

### 4.3. Vendor Scope

Vendors are classified by access privileges, data types, dependency level, and service impact. Infrastructure, authentication, and data storage providers are assessed first; services with minimal access or no customer data may be reviewed at lower risk tiers.

### 4.4. Recording Out-of-Scope Items

Every excluded component needs rationale, a confirmer, and re-evaluation conditions. "Not relevant" is insufficient unless it is confirmed the component neither processes data, connects to, nor affects in-scope services.

## 5. Building the Compliance Obligations Register

Once scope is set, the team builds an **obligations register**. This consolidates legal requirements, contracts, chosen standards, and internal policies the company commits to uphold.

### 5.1. Obligation Sources

The team reviews sources:

- Applicable laws and regulations by operating location, service type, and processed data.
- Contracts with customers, partners, vendors, and service commitments.
- Security requirements in RFPs or commercial agreements.
- Standards or management frameworks voluntarily adopted or committed to customers.
- Approved internal policies, procedures, and requirements.
- Insurance conditions, bank requirements, or payment partner rules if applicable.

Not every standard automatically becomes a legal obligation. The team records source, mandatory or voluntary nature, scope, and confirmer. For laws and regulations, legal counsel or qualified specialists must verify current texts, effective status, and applicability to the specific context.

### 5.2. Obligations Register Structure

| Field | Description |
|---|---|
| Obligation ID | Unique identifier. |
| Requirement source | Regulation, contract, standard, or policy. |
| Clause/requirement | Concise statement of what must be met, with reference. |
| Nature | Legal, contractual, voluntary standard, or internal. |
| Scope | Related services, data, units, systems, and vendors. |
| Owner | Person accountable for explaining or ensuring fulfillment. |
| Related controls | Existing controls or controls to build. |
| Evidence | Supporting documents or data. |
| Frequency | Continuous, event-driven, monthly, quarterly, or annual. |
| Status | Unassessed, compliant, partially compliant, non-compliant, or insufficient evidence. |
| Review date | Most recent check date and next scheduled date. |

### 5.3. Illustrative Obligation Examples

| ID | Hypothetical Source | Summary Requirement | Primary Scope |
|---|---|---|---|
| O-01 | Customer A Contract | Restrict customer data access by job need and retain access review evidence. | CRM, customer portal, support staff. |
| O-02 | Internal Policy | Privileged accounts must be approved, protected, and periodically reviewed. | Production systems and infrastructure. |
| O-03 | Vendor Agreement | Vendors must notify of incidents per contractual timelines and support investigation. | Cloud infrastructure and data processing services. |
| O-04 | Applicable Privacy Requirements | Process personal data for defined purposes and maintain a process for individual requests. | Customer and employee data. |
| O-05 | Business Continuity Policy | Critical services must have backups and tested recovery capabilities. | Order platform and databases. |

The rows above are internal examples, not citations or replacements for specific legal clauses. In practice, companies must record exact verified sources and obligation content.

## 6. Translating Obligations into Controls

One obligation is often supported by multiple controls; one control can likewise support multiple obligations. The team builds an **obligation-to-control mapping** matrix to show these links.

Example:

| Obligation | Control | Control Owner | Evidence |
|---|---|---|---|
| O-01: restrict data access | AC-01: role- and need-based access provisioning | Application owner | Permission matrix, access requests, and approvals. |
| O-01: access reviews | AC-02: periodic account review | System manager | Review reports, exceptions, and revocation confirmations. |
| O-02: protect privileged accounts | IAM-03: MFA and privileged session management | IAM lead | Configurations, coverage reports, and auth logs. |
| O-03: vendor incident notice | VRM-02: notice clauses and intake workflow | Vendor manager | Contracts, contact directories, and exercise records. |
| O-04: handle individual requests | PRIV-04: intake, verify, and track requests | Privacy lead | Request log, handling timestamps, and outcomes. |
| O-05: recovery capability | BCM-05: backups and recovery exercises | Service owner | Backup policy, logs, and exercise minutes. |

### 6.1. Testable Control Descriptions

Each control should specify:

- Objective and risks addressed.
- Applicable systems, data, and units.
- Operator, owner, and verifier.
- Execution method and frequency.
- Pass criteria, exceptions, and failure actions.
- Required evidence, retention period, and storage location.

For instance, "periodic access review" is too vague. A better description is: "Each quarter, the system manager exports account and permission lists for in-scope applications, sends them to business owners to confirm need, flags unneeded accounts, submits revocation requests, and archives the report with completion sign-offs."

### 6.2. Control Design vs. Operating Effectiveness

Control design describes how an activity should occur. Control operation proves the activity actually occurred and met objectives during the period. A policy requiring access reviews is design evidence; review reports, disposition decisions, and revocation confirmations demonstrate operation.

The program must assess both. If a control is well designed yet lacks an executor or retained evidence, a gap remains.

## 7. Gap Assessment and Compliance Risk

The team compares required obligations and controls against actual state. "Compliant" is recorded only when appropriate evidence exists, scope is complete, and test results meet criteria.

### 7.1. Status Classification

| Status | Interpretation |
|---|---|
| Compliant | Requirement met across scope and review period; appropriate evidence exists. |
| Partially compliant | Part of scope or criteria met, yet identifiable gaps remain. |
| Non-compliant | Evidence shows the requirement is unmet. |
| Insufficient evidence | Cannot conclude due to missing, incomplete, or unreliable evidence. |
| Not applicable | Verified rationale confirms the requirement does not apply to specific scope. |

Do not use "insufficient evidence" to evade conclusions. This status requires an assignee to supply data, a deadline, and a verification method.

### 7.2. Gap Examples

An Tin's initial review reveals:

| Control | Actual State | Gap |
|---|---|---|
| AC-01: role-based provisioning | Role matrix exists for main apps, yet two support tools lack it. | Incomplete scope; support tool rights unreviewed. |
| AC-02: quarterly access reviews | Reports exist for past two quarters; some service accounts lack confirmed owners. | Unable to prove all accounts have valid business need. |
| IAM-03: MFA for privileged accounts | Enabled for most admins; one emergency account holds an exception. | Exception lacks expiration date and dedicated monitoring. |
| VRM-02: vendor incident notice | Contracts include clauses, yet contact directory is outdated. | Actual workflow may miss coordination timelines. |
| BCM-05: recovery | Daily backups exist, yet full-service recovery exercises have not occurred. | Unproven whether RTO/RPO can be met. |

### 7.3. Risk Assessment

Compliance gaps can create legal, contractual, operational, financial, privacy, or reputational risks. Instead of merely counting non-compliant controls, the team must articulate scenarios and consequences.

Example:

> Due to the exempted privileged account lacking an expiration date and enhanced monitoring, the account could continue to be used beyond need, leading to unauthorized access or modification of customer data and difficult accountability tracing.

Assess likelihood and impact per organizational methodology. When using qualitative scales, record assessment period, evidence, assumptions, and confidence level. For obligations with severe consequences, consider dedicated escalation rules even if probability is rated low.

## 8. Prioritizing Remediation Plans

Not every gap can be fixed simultaneously. The team prioritizes based on:

- Severity and nature of the obligation.
- Impact on customers, personal data, and essential services.
- Likelihood and current risk level.
- Verified contractual or legal deadlines.
- Exposure level and system scope.
- Feasibility of interim controls.
- Cost, dependencies, and remediation duration.

### 8.1. Phased Plan

An Tin divides work into three waves:

| Phase | Priorities | Expected Outcomes |
|---|---|---|
| 0–30 days | Verify privileged accounts, resolve ownerless accounts, update vendor incident contacts. | Reduce access risk and improve coordination capability. |
| 31–60 days | Complete access review scope, test personal data request process, plan recovery exercise. | Expand coverage and generate operating evidence. |
| 61–90 days | Conduct recovery exercise, reassess vendors, verify control effectiveness, update records. | Confirm critical controls and assess residual risk. |

These timelines are hypothetical for the scenario. Actual deadlines must reflect risk severity, capacity, and verified obligations.

### 8.2. Action Plan

| ID | Action | Owner | Hypothetical Due Date | Completion Criteria |
|---|---|---|---|---|
| A-01 | Assign owners to all privileged accounts and revoke unneeded ones. | IAM lead | Day 15 | 100% of in-scope accounts have owners or are disabled per approval. |
| A-02 | Set expiration and monitoring for the MFA exception. | Security lead | Day 20 | Exception has approver, expiration, compensating controls, and review schedule. |
| A-03 | Update directory and rehearse vendor incident notification process. | Vendor manager | Day 30 | Contacts verified and exercise results archived. |
| A-04 | Finalize personal data request handling process. | Privacy lead | Day 45 | Intake channel, handler, deadline tracking, and closure evidence exist. |
| A-05 | Rehearse recovery of critical services. | Service owner | Day 75 | Measured RTO/RPO, issues, and remediation actions recorded. |

Each action must link to its corresponding obligation, control, and risk. If deadlines shift, owners must state rationale, impact, and interim safeguards rather than merely changing dates in a table.

## 9. Managing Exceptions and Residual Risk

Cases may arise where a control cannot deploy immediately due to technical limits, vendor dependencies, or major operational impact. Organizations must manage exceptions via a formal process.

An exception record must capture:

- Unmet requirement or control.
- Affected systems, data, and scope.
- Rationale and evidence supporting the exception request.
- Current risk, consequences, and assessment limitations.
- Operating compensating measures.
- Risk owner and authorized approver.
- Start date, expiration date, and re-evaluation conditions.
- Remediation plan or alternative approach.

In An Tin's scenario, an emergency account cannot immediately enable MFA due to legacy technical dependencies. The company does not simply mark "accepted." The team requires the account to activate only under dual approval, logging, session monitoring, and post-use review; the exception carries a short expiration and an authentication replacement plan.

Residual risk must be evaluated after considering operating controls. If exceeding appetite or tolerance, escalate to authorized roles per policy. Risk acceptance does not waive legal or contractual obligations; legal counsel must determine whether an exception is permissible.

## 10. Building an Evidence Repository

Compliance programs require evidence showing controls are designed and operating. An Tin establishes an evidence repository with role-based access, naming conventions, versioning, retention periods, and review schedules.

### 10.1. Criteria for Good Evidence

Evidence should be:

- Directly tied to the requirement or control.
- Covering the exact system, unit, period, and sample assessed.
- Showing source, creation/extraction timestamp, and confirmer.
- Sufficient for another person to re-verify conclusions.
- Protected against tampering or inappropriate access.
- Traceable to actions, approvals, and results.
- Retained per applicable schedules and rules.

### 10.2. Evidence Examples by Control

| Control | Weak Evidence | Stronger Evidence |
|---|---|---|
| Access reviews | Email saying "reviewed." | Point-in-time account list, owner sign-offs, exceptions, revocation requests, and completion results. |
| MFA | Configuration screenshot of one account. | Coverage report across all in-scope accounts, exception list, and sample checks. |
| Backups | Backup policy. | Configurations, job logs, error alerts, test samples, and recovery minutes. |
| Training | Course catalog. | In-scope roster, completion status, content, assessment scores, and follow-up on non-completers. |
| Vendors | Contract with security clauses. | Active contract, risk assessment, control reports, open issues, and remediation confirmations. |
| Individual requests | Request form template. | Request register, receipt date, verification, decision, action, and response date. |

### 10.3. Evidence Lifecycle Management

Each piece of evidence must link to:

1. Obligation ID and Control ID.
2. Applicable system, unit, and period.
3. Creator, confirmer, and timestamp.
4. Version or extraction source.
5. Storage location and authorized access group.
6. Retention period and end-of-retention disposition.

Avoid storing isolated screenshots if native reports or logs are more verifiable. Evidence must suffice for verification without over-collecting unnecessary personal data or sensitive secrets.

## 11. Tracking Control Effectiveness

A compliance program cannot rely solely on document checks. The team must determine whether controls execute on schedule, across full scope, and achieve objectives.

### 11.1. Testing Methods

- **Interviews:** ask operators about execution, exceptions, and issues.
- **Document inspection:** review policies, procedures, contracts, approvals, and minutes.
- **Observation:** watch actual operations where appropriate.
- **Configuration checks:** verify technical state and applied scope.
- **Sampling:** select transactions, accounts, or events using justified methods.
- **Re-performance:** re-execute a control step or reported result.

Methods must match control types. Interviews alone cannot prove a configuration is active fleet-wide; a configuration screenshot cannot prove a process ran continuously.

### 11.2. Sample Testing

Suppose access reviews must occur quarterly. The team samples accounts from a complete cutoff-date list, inspects owner confirmations, reconciles against live permissions, and confirms unneeded accounts were revoked.

If the sample reveals an account marked revoked that remains active, the team must expand testing to determine scope. Do not merely fix the sampled account and close the finding without knowing the root cause and impact on other accounts.

## 12. Program Governance Metrics

An Tin establishes metrics to track coverage, control health, and remediation progress. Metrics need definitions, formulas, data sources, owners, frequencies, and action thresholds.

| Metric | Illustrative Calculation | Purpose |
|---|---|---|
| Obligation coverage | Obligations with owners and controls / total in-scope obligations. | Track register completeness. |
| Evidence coverage | Controls with valid in-period evidence / total controls requiring evidence. | Detect missing records. |
| Control pass rate | Passing controls / assessed controls. | Track compliance health; read alongside assessment scope. |
| Overdue actions | Remediation actions past due without approved extension. | Identify prolonged gaps. |
| Expiring exceptions | Exceptions needing re-decision next period. | Prevent indefinite exceptions. |
| Finding resolution time | Median time from opening to verified remediation. | Track remediation responsiveness. |
| Vendor review rate | Assessed critical vendors / total critical vendors. | Track third-party risk. |
| Critical control effectiveness testing rate | Critical controls tested / total critical controls requiring testing. | Measure assurance coverage. |

For example, if 84 of 100 controls requiring evidence have valid in-period records, evidence coverage is 84%. This number does not mean 84% of obligations are met; inspect evidence quality, control criticality, and remaining gaps.

Do not set 100% targets for every metric without examining its nature. Some metrics require full compliance as mandatory conditions; others reflect maturity and require improvement roadmaps. Thresholds must be approved and tied to concrete actions.

## 13. Leadership Reporting

Executive management does not need to inspect every log or control file. They need to know whether the program controls critical obligations, which gaps threaten objectives, and which decisions are required.

Periodic leadership reports should cover:

- Summary of scope and obligation changes.
- Overall status, trends, and data limitations.
- Unmet critical obligations or controls.
- Risks exceeding appetite, exceptions, and acceptance decisions.
- Overdue remediation actions, causes, and owners.
- Evidence status and issues potentially affecting assessments.
- Budget, staffing, or cross-unit directive needs.

### 13.1. Example Executive Message

> The program has identified 100 obligations in initial scope and assigned owners to 92. Among 60 critical controls assessed, 48 passed, 8 partially passed, and 4 failed. Priority gaps involve privileged access, vendor incident notifications, and service recoverability. Two actions are overdue due to technical dependencies; owners proposed interim safeguards and revised completion dates. Executive management is requested to approve resources for recovery exercises and require entities to finish account confirmations prior to the next review cycle.

This message is a hypothetical example. Real reports must use finalized figures, state denominators, and explain statuses per approved definitions.

## 14. Audits and Independent Assessments

Audits provide independent evaluation of whether the program is designed and operating per selected criteria. Audits do not replace control owners and should not assume operational tasks.

Before an assessment, An Tin prepares:

- Scope, criteria, review period, and system inventory.
- Obligation register and obligation-to-control matrix.
- Approved policies, procedures, and versions.
- Operating evidence, test results, and selected samples.
- Findings, exceptions, risk acceptances, and remediation plans.
- Decision logs, approvers, and change history.

Upon receiving findings, audited units must verify facts, understand criteria, assess root cause and scope, and create remediation plans. If disagreeing with conclusions, provide evidence and arguments per process; never delete or alter original records to make outcomes appear favorable.

### 14.1. Root Cause Analysis

A finding of "missing access review evidence" may stem from:

- No review procedure or schedule.
- Procedure exists, yet no operator assigned.
- Review performed, yet evidence not retained.
- Incomplete account inventory.
- System lacks required export capability.
- Managers failed to confirm results on time.

Each cause demands a different fix. Retraining staff will not solve the problem if systems lack complete data or no one was assigned responsibility.

## 15. Managing Obligation and Scope Changes

Compliance obligations can change when launching new services, entering markets, processing new data types, signing new contracts, changing vendors, or facing regulatory updates. The program needs mechanisms to detect and assess changes.

A change management workflow may include:

1. Intake change notifications from legal, business, procurement, product, or vendors.
2. Verify source, effective date, and applicability scope.
3. Identify affected obligations, systems, data, and units.
4. Assess gaps and emerging risks.
5. Update controls, contracts, policies, or training.
6. Assign executors, deadlines, and evidence.
7. Verify implementation and report outcomes.

Do not assume every update to a standard or regulation applies to all services. Legal and program owners must determine scope and effective dates, then update records under control.

## 16. Lessons from the An Tin Scenario

After a hypothetical three-month rollout, An Tin has a centralized obligations register, defined service and data scope, owners for critical controls, and a controlled evidence repository. Remediation actions link to risks, and reporting uses unified definitions.

The scenario highlights several lessons:

### 16.1. Start from Actual Obligations and Scope

Without knowing which requirements apply to which services, data, and vendors, organizations easily under- or over-build controls. Scope requires rationale and confirmation.

### 16.2. Assign Ownership to Named Individuals

Listing department names cannot guarantee execution. Define owners, operators, verifiers, and risk approvers.

### 16.3. Prove Controls Are Operating

Policies are a starting point. Operating evidence and effectiveness checks prove controls run in practice.

### 16.4. Prioritize by Risk

Gap counts do not fully reflect severity. One exception involving privileged access may demand fixing ahead of multiple low-impact documentation gaps.

### 16.5. Keep Exceptions Time-Bound

Exceptions require rationale, compensating controls, approvers, deadlines, and re-evaluation triggers. Otherwise, temporary exceptions become default states.

### 16.6. Use Reporting to Drive Decisions

Reports must convey issues, impacts, options, and required actions. Attractive metrics cannot substitute for explaining gaps and residual risks.

## 17. Post-Setup Program Operating Model

So the program does not stall after its initial assessment, An Tin establishes an operating cycle:

1. Monitor obligation sources and changes.
2. Update the obligations register.
3. Map scope and controls.
4. Assign owners to operate controls.
5. Collect and protect evidence.
6. Test effectiveness and gaps.
7. Assess risks and create actions.
8. Approve, treat, or accept risks.
9. Report, track, and cycle back to obligation reviews.

This cycle must be backed by review calendars, task trackers, evidence repositories, exception workflows, and escalation mechanisms. Every step needs an accountable person and completion criteria.

### 17.1. Illustrative Operating Cadence

| Frequency | Activities |
|---|---|
| Monthly | Update remediation actions, expiring exceptions, metrics, and new events. |
| Quarterly | Review critical controls, access permissions, evidence, and threshold-breaching risks. |
| Annually | Review full obligations register, scope, policies, and independent assessment plan. |
| Event-driven | Assess upon new services, new contracts, regulatory changes, incidents, or critical vendor changes. |

Actual frequencies must match risk severity, obligations, and pace of change. High-risk controls may need tracking more often than the general schedule.

## 18. Governance Decisions in the Case Study

The An Tin scenario can guide discussion of these decisions:

| Decision | Appropriate Decision Maker | Required Basis |
|---|---|---|
| Which services fall in program scope | Sponsor, service owners, and compliance lead | Service inventory, data, contracts, and dependencies. |
| Which obligations apply | Legal/compliance with relevant owners | Requirement sources, scope, and effective dates. |
| Which gaps to prioritize | Risk owner, security lead, and business owner | Scenarios, likelihood, impact, appetite, and evidence. |
| Whether exceptions are acceptable | Authorized person per policy | Residual risk, compensating controls, duration, and obligations. |
| Whether controls pass | Control owner and appropriate verifier | Criteria, scope, operating results, and evidence. |
| Whether budget increases are needed | Executive management or delegated authority | Costs, benefits, delay risks, and options. |

Good decisions clearly record who decided, based on what information, what was accepted, for how long, and what conditions trigger re-review.

## 19. Common Mistakes When Building a Compliance Program

**Starting by buying a tool.** Tools support workflows and evidence, yet cannot replace defining obligations, scope, and accountability.

**Equating compliance with certification.** Certification or assessment against one standard reflects specific scope and criteria. Organizations must still manage other obligations and sustain operational controls.

**Copying control lists without context.** A control fits only when tied to actual obligations, assets, risks, and operating realities.

**Failing to assign individual owners.** Listing department names allows work to stall or leaves exceptions unowned.

**Treating documents as operating evidence.** Policies prove requirements are designed; logs, minutes, test results, and sign-offs show operations occurred.

**Rating compliant when data is missing.** Missing evidence must be logged and assigned; never infer that a control operated.

**Counting controls instead of assessing risk.** Many controls may be complete while a critical risk remains. Prioritize by impact and likelihood.

**Leaving exceptions open-ended.** Exceptions must be reviewed and closed when acceptance conditions no longer hold.

**Failing to update upon change.** Obligations, contracts, services, and data shift. Stale registers cease reflecting actual operations.

**Scrambling for audits at the last minute.** Evidence must be generated and stored while controls operate, not reconstructed after the review period ends.

## 20. Compliance Program Checklist

### Governance and Scope

- [ ] Sponsor, program lead, and coordination mechanism established.
- [ ] Service, system, data, entity, and vendor scope defined.
- [ ] Inclusion/exclusion criteria and confirmers established.
- [ ] Execution, ownership, verification, and approval roles assigned.

### Obligations and Controls

- [ ] Obligation sources verified and nature documented.
- [ ] Obligations carry IDs, scope, owners, and review schedules.
- [ ] Obligations mapped to controls and evidence.
- [ ] Controls define objectives, frequency, pass criteria, and operators.
- [ ] Gaps classified per unified definitions.

### Risk and Remediation

- [ ] Gaps translated into concrete risk scenarios.
- [ ] Likelihood, impact, appetite, and tolerance considered.
- [ ] Remediation plans carry owners, deadlines, and completion criteria.
- [ ] Exceptions have approvals, compensating controls, and expiration dates.
- [ ] Residual risks reported to appropriate authorities.

### Evidence and Assurance

- [ ] Evidence includes source, timestamp, scope, and confirmer.
- [ ] Repository enforces permissions, versioning, and retention schedules.
- [ ] Controls tested for effectiveness using appropriate methods.
- [ ] Audit findings include root cause analysis and remediation plans.

### Reporting and Improvement

- [ ] KPIs/KRIs define formulas, sources, frequencies, and action thresholds.
- [ ] Reports highlight trends, critical gaps, and required decisions.
- [ ] Mechanisms exist to update obligations and scope upon change.
- [ ] Program reviewed periodically and improved based on results.

## 21. Discussion and Application Questions

1. Why must An Tin define service and data scope before building a control inventory?
2. How do a contractual obligation and a voluntary standard requirement differ in source and management?
3. When should a control be marked "insufficient evidence" rather than "partially compliant"?
4. Why is an MFA policy insufficient to prove privileged accounts are protected?
5. If a vendor has not confirmed incident notification contacts, how should the company assess and treat the risk?
6. Who holds authority to accept an exception for an emergency account, and what must the record contain?
7. What can an 84% evidence coverage metric tell—and not tell—us?
8. If a remediation action is overdue due to technical dependencies, what information must be updated for the risk committee?
9. How can independent auditing be ensured without transferring control operating accountability to internal audit?
10. Which events must trigger a review of the obligations register and program scope?

## 22. Scenario Conclusion

A compliance program is effective when obligations are accurately identified, applicability scope is clear, controls are assigned to owners, evidence reflects actual operations, and gaps are treated by risk severity. A program consisting merely of policy lists or audit document binders fails to tell leadership which risks persist.

The An Tin case study illustrates the continuous workflow to sustain: identify obligations, map scope, design and operate controls, retain evidence, test effectiveness, assess risks, remediate or accept under authority, then report and update upon change. When this chain runs continuously, compliance integrates into risk governance and business operations—helping the organization protect data, sustain services, and demonstrate accountability.
