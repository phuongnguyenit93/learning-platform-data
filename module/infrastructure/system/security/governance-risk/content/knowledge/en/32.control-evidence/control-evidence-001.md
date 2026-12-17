# What is Control Evidence

## Introduction: Controls Must Leave Verifiable Traces

An organization mandates that all administrative accounts must be reviewed periodically. When asked whether this control is operating, the operations team responds that they perform reviews regularly and have recorded no significant issues. However, without the list of accounts at the time of review, the confirmer, the review criteria, the results, the inappropriate permissions identified, and evidence of remediation, an assessor cannot verify that assertion. A policy may be well-defined and a tool may be fully configured, yet the organization still has not proven that the control operated in practice.

**Control evidence** is information, documentation, records, or observation results that can be used to demonstrate how a control is designed, implemented, and operated within a defined scope and time period. Evidence enables management, risk governance, compliance, and audit functions to verify that control activities occurred, results were recorded, and deviations were addressed.

Within the **SECURITY_GOVERNANCE_RISK** module, control evidence connects control objectives to actual activities and risk management outcomes. It enables the organization to demonstrate that measures to protect assets, data, services, and processes have been executed; supports the assessment of control effectiveness; provides a basis for updating inherent risk and residual risk; and establishes an audit trail to account for decisions, exceptions, and corrective actions.

A document sitting in a folder does not automatically constitute sufficient evidence. Evidence must be relevant to the control objective, have a clear provenance, reflect the proper period and scope, be reliable enough for inspection, and be protected against unauthorized modification or access. An assessor must be able to understand what the evidence demonstrates, who created it, when, for which target, and how the results were handled.

## 1. What is Control Evidence?

Control evidence is a verifiable trace of an activity, state, or outcome related to a control. It may be in electronic or paper form, generated automatically or manually, and originate from internal systems or third parties.

Examples:

- A list of reviewed accounts together with owner confirmations and permission revocation requests.
- System logs showing that MFA is enforced for in-scope accounts.
- Change tickets containing the requester, approver, test results, and deployment timestamp.
- Backup reports together with restore test results.
- SIEM alerts, triage records, and escalation decisions.
- Training records, participant lists, and assessment results.
- Vendor review reports together with issues tracked through to closure.

Evidence can demonstrate different aspects of a control:

1. **Design:** what objective the control is defined and designed to achieve.
2. **Implementation:** the scope across which the control has been put into operation.
3. **Operation:** whether the control is performed accurately, completely, and on time during the period.
4. **Outcome:** how the control detects, prevents, limits, or handles deviations.
5. **Monitoring and improvement:** how effectiveness is monitored and how issues are recorded and resolved.

### 1.1. Evidence Differs from Assertions

An assertion is a statement or explanation from an individual or unit, such as "all changes are approved." Evidence is the inspectable record used to verify that assertion, such as a list of changes during the period, timestamped approval records, and reconciliation results against actual changes.

Assertions can help guide testing, but they are generally insufficient to prove operating effectiveness without supporting documentation. Conversely, a raw data file without explanation can also be difficult to use. Useful evidence requires context and a clear link to the control objective.

### 1.2. Evidence Differs from Prescriptive Documentation

Policies, standards, and procedures generally indicate what the organization intends to control and how it should be done. They are evidence of design or governance frameworks, but they do not necessarily prove that the control operated.

For example, a procedure requiring quarterly access reviews proves that the requirement has been established. Only the specific quarter's review report, the list of inspected accounts, owner confirmations, and records of handling inappropriate permissions provide evidence of execution.

### 1.3. Evidence Does Not Equal a Conclusion

Evidence is input data used by an assessor to reach a conclusion. A report may show that certain activities were performed, but that may not be enough to conclude that the entire control is effective. Conclusions also depend on scope, the testing period, sampling methodology, completeness, reliability, and evaluation criteria.

## 2. Why is Control Evidence Important?

**Proving that controls were executed.** Evidence shows that activities were not merely documented on paper but actually occurred in practice.

**Evaluating control effectiveness.** Assessors can inspect design, coverage scope, consistency, and operating outcomes.

**Supporting risk decisions.** Control evidence helps determine whether reductions in likelihood or impact are justified, thereby supporting residual risk assessment.

**Tracking issues and remediation.** Alert records, exceptions, tickets, and verification results help track issues until resolved.

**Meeting governance and compliance requirements.** The organization can demonstrate adherence to policies, contractual obligations, and applicable requirements.

**Supporting audits and independent assessments.** Traceable evidence allows assessors to reconstruct activities rather than relying solely on interviews.

**Preserving knowledge during personnel changes.** Structured records help successors understand control activities, issue history, and prior decisions.

**Detecting weaknesses in the control itself.** Collecting evidence can reveal that a control lacks data, fails to cover certain assets, or is not executed on schedule.

Evidence is not an end in itself. The organization needs to retain enough to prove and improve controls while avoiding generating large volumes of records that do not serve decisions or inspections.

## 3. Types of Control Evidence

There are multiple ways to categorize evidence. When designing records, the organization should classify evidence by control objective, source, format, timing, and the aspect being demonstrated.

### 3.1. Design Evidence

Design evidence shows that a control has been defined, approved, and designed to address the risk appropriately.

Examples:

- Approved policies and standards.
- Descriptions of control objectives and scope.
- Process diagrams and responsibility matrices.
- Security architecture designs.
- Expected access control matrices.
- Baseline configuration documentation and testing criteria.
- Risk assessments and control selection decisions.

This type of evidence answers the question: what is the control designed to do, where does it apply, and who is responsible?

### 3.2. Implementation Evidence

Implementation evidence shows that a control has been configured, put into use, or applied across a specific scope.

Examples:

- MFA configuration reports.
- Lists of servers with EDR agents installed.
- Firewall rule deployment records.
- Lists of personnel provisioned with role-based permissions.
- Encryption deployment results for in-scope devices.
- Control acceptance sign-off records after putting a system into operation.

A configuration snapshot at a single point in time can prove the state at the moment of capture, but it does not by itself prove that the configuration was maintained throughout the entire period.

### 3.3. Operating Evidence

Operating evidence shows that a control was executed during the period according to the defined frequency, responsibilities, and criteria.

Examples:

- Confirmed quarterly access review reports.
- Daily backup logs.
- Change tickets with approvals and test results.
- Alert handling reports against SLAs.
- Monthly transaction reconciliation records.
- Vendor account review records upon contract termination.

For periodic controls, multiple periods or an appropriate sample must be inspected to assess consistency. A single record may prove one execution, but it does not necessarily prove the entire cycle.

### 3.4. Outcome Evidence

Outcome evidence demonstrates what happened after the control was executed:

- Inappropriate access permissions were revoked.
- Vulnerabilities were remediated and verified.
- Alerts were investigated and escalated into incident records.
- Backups were successfully restored.
- Discrepant transactions were adjusted and approved.
- Audit actions were closed after re-testing.

Outcomes help evaluate whether the control produced the expected effect, though they still need to be reconciled against the objective and scope.

### 3.5. Monitoring and Improvement Evidence

Examples:

- Dashboards tracking control metrics.
- Exception and non-operating control reports.
- Management review meeting minutes.
- Root cause analyses and remediation plans.
- Re-test results after defect fixes.
- History of detection rule tuning.

This type of evidence shows whether the organization monitors effectiveness and responds when controls degrade.

### 3.6. Direct and Indirect Evidence

**Direct evidence** records the activity or state under inspection close to the originating source. Examples include system logs recording login events, change approval records within a workflow system, or restore test execution results.

**Indirect evidence** supports inference without directly recording the activity. Examples include a manager's confirmation email stating the team reviewed permissions, or a summary report without underlying source data.

Direct evidence generally carries higher verification value if the source is trustworthy and the scope is appropriate. Indirect evidence remains useful when combined with other sources, but a general confirmation statement should not replace records of critical activities.

### 3.7. Automated and Manual Evidence

| Type | Examples | Points to Verify |
| --- | --- | --- |
| Automated | IAM logs, EDR reports, backup results, workflow records | Originating source, configuration, access permissions, integrity, and completeness |
| Manual | Checklists, review minutes, sign-off signatures, reconciliation spreadsheets | Performer, timestamp, criteria, supporting evidence, and independent verification |

Automated evidence is not inherently more trustworthy. If a tool is misconfigured, lacks coverage, or allows privileged users to alter logs, automated data can still be unreliable. Manual evidence can be valuable if the process is controlled and properly verified.

## 4. Attributes of Good Evidence

Evidence must satisfy attributes suited to its intended use. The following criteria can be used for evaluation:

| Attribute | Meaning | Verification Question |
| --- | --- | --- |
| Relevance | Directly tied to the control objective and risk | Does the evidence prove the exact thing that needs to be verified? |
| Completeness | Covers the required subjects, period, and activities | Are any systems, accounts, periods, or exceptions omitted? |
| Accuracy | Content accurately reflects events and values | Is the data erroneous, missing, or misentered? |
| Authenticity | Originating source and validity can be determined | Who created it, from which system, and can it be verified? |
| Integrity | Not modified or deleted without authorization and without leaving a trace | Are there access controls, timestamps, or change logs? |
| Timeliness | Created and stored within the appropriate timeframe | Does the evidence reflect the right assessment period? |
| Traceability | Can be traced from evidence to control, risk, and source | Are there reference IDs and record paths? |
| Understandability | Assessor understands the content and context | Are definitions, units, scope, and necessary explanations provided? |
| Reproducibility | Sufficient information exists to repeat or verify the test | Are criteria, input data, and methodology documented? |

Not every type of evidence needs to satisfy every attribute to the same degree. For example, an approval record must authenticate the approver and timestamp; a dataset used for coverage verification must include scope, filters, and extraction rules.

### 4.1. Evidence Must Match the Assessment Period

If a control is assessed for Q2, a Q1 report may provide context but does not prove the control operated in Q2. If out-of-period evidence is used, an explanation must be provided as to why it remains relevant, and additional evidence must be supplied for the missing timeframe.

### 4.2. Evidence Must Reflect the Proper Scope

A configuration report for 80 servers does not prove that a control covers 100 servers if the asset inventory lists 100 servers. Denominators, scope, and exceptions must be reconciled. If certain systems cannot apply the control, this must be explicitly documented and the associated risk assessed.

### 4.3. Evidence Must Have Context

A screenshot without a date, system name, performer, or description of the action can be difficult to verify. A metrics report without field definitions or filters can also be misinterpreted. Minimum context must be sufficient for others to understand what the evidence represents.

## 5. Evidence for Each Stage of a Control

A control is typically evaluated across design, implementation, and operation. Evidence should be selected according to the questions of each stage.

### 5.1. Design Testing

Assessors may inspect:

- Control objective.
- Risks or requirements addressed by the control.
- Owner and performer.
- Frequency or triggering conditions.
- Completion criteria and exception handling.
- Segregation of duties and authority.
- Input data and output results.

For example, an access review procedure must define who generates the list, who confirms permissions, who approves exceptions, the deadline for handling excess permissions, and how evidence is stored.

### 5.2. Implementation Testing

Assessors may inspect:

- Configuration on actual production systems.
- List of in-scope assets and accounts.
- Deployment or acceptance sign-off records.
- Access permissions of operators.
- Post-deployment verification results.
- Exceptions and uncovered components.

For example, if policy requires MFA for administrative accounts, the list of administrative accounts must be reconciled against the MFA status report to identify omitted accounts.

### 5.3. Operating Testing

Assessors may inspect:

- Execution records for each period.
- Input data used.
- Performer and approver.
- Inspection results and exceptions.
- Deviation remediation actions.
- Evidence of completion and verification.
- Timeliness and consistency.

For example, for quarterly access reviews, one must inspect the account list at the time of review, owner confirmations, flagged permissions, revocation tickets, and completion confirmations.

## 6. Control Evidence Management Lifecycle

Evidence should be managed across a lifecycle to ensure it remains usable for operations, assessments, and audits.

~~~mermaid
flowchart TD
    A[Link evidence to control objective] --> B[Define type, source, and scope]
    B --> C[Collect or generate evidence]
    C --> D[Verify quality and context]
    D --> E[Store, set permissions, and index]
    E --> F[Use for monitoring/assessment]
    F --> G[Record conclusions and actions]
    G --> H[Review retention period and secure disposal]
    H --> I[Track history and traceability]
~~~

### 6.1. Identifying Evidence Needs

Before collecting, determine:

- Which control and objective need to be demonstrated?
- Which risks, assets, and scope are involved?
- Will the evidence be used for operations, management, compliance, or audit?
- What is the required assessment period and frequency?
- Who needs to create, confirm, review, and approve?
- What types of data must be retained and for how long?

### 6.2. Collection

Collect from the designated source, recording the timestamp, performer, scope, and method. For extracted data, save the query, filters, extraction time, and source system if these affect the result.

### 6.3. Quality Verification

Verify whether the evidence is within the right period, within scope, complete, authentic, and understandable. If missing data or errors are found, record them and request supplementation; do not assume the missing portion was performed.

### 6.4. Storage and Indexing

Tag evidence with Control ID, Risk ID, assessment period, system, owner, and reference ID. Store it in an approved location with appropriate access controls. Use a consistent structure so others can locate it without depending on the creator.

### 6.5. Usage and Recording Results

When using evidence for an assessment, document which evidence was reviewed, which criteria were applied, the results, and any limitations. If deficiencies are found, create an action or issue with an owner, due date, and status.

### 6.6. Retention and Disposal

Retention periods must follow retention policies, legal/contractual obligations, and intended use. Upon expiration, data must be securely destroyed or anonymized per policy. If there is a record preservation requirement or legal hold, the corresponding mechanism must be followed.

## 7. Linking Evidence to Risk, Control, and Objective

To ensure evidence is traceable, the organization must maintain linkages between objectives, risks, controls, activities, and evidence.

A reference chain may include:

~~~text
Business / Security objective
  -> Risk ID and risk scenario
    -> Control ID and control objective
      -> Control activity / frequency
        -> Evidence ID and evidence source
          -> Test procedure and result
            -> Finding / action / decision
~~~

Example:

| Component | Example |
| --- | --- |
| Objective | Protect customer data from unauthorized access |
| Risk ID | R-CRM-014 |
| Risk scenario | Privileged account is compromised and used to export data |
| Control ID | AC-PRIV-03 |
| Control objective | Only approved personnel hold privileged access and permissions are reviewed periodically |
| Control activity | System owner reviews permission list every quarter |
| Evidence ID | EV-AC-PRIV-2026-Q2 |
| Evidence | Permission list, review confirmation, revocation ticket, and verification result |
| Test result | 1 no-longer-needed account was revoked within the deadline |
| Follow-up | Investigate root cause of provisioning and update offboarding procedure |

The codes above are illustrative only. The organization must use a consistent naming convention. Each piece of evidence may relate to multiple controls, but the relationship and intended use must be clearly described.

### 7.1. Evidence Matrix

An evidence matrix can help track requirements and collection status:

| Control ID | Control Objective | Required Evidence | Period | Owner | Status |
| --- | --- | --- | --- | --- | --- |
| AC-01 | Access review | Permission list, confirmation, remediation tickets | Q2 | IAM owner | Collected |
| CHG-02 | Change approval | Request, approval, testing, deployment | Q2 | IT owner | Missing test sample |
| BKP-03 | Data recoverability | Backup logs and restore test results | Q2 | Backup owner | Under verification |
| LOG-04 | Anomalous activity detection | Rules, alerts, triage, and SLA | Q2 | SOC owner | Collected |

An evidence matrix does not replace original records. It serves as an index indicating what evidence is required, who is responsible, and the fulfillment status.

## 8. Evidence Examples by Information Security Control Domain

### 8.1. Access Management

Objective: only authorized individuals hold permissions aligned with their duties.

Evidence may include:

- Account and permission lists at the time of extraction.
- Access requests and approvals.
- Role or group change records.
- Periodic access review results.
- Permission revocation tickets when staff leave or transfer roles.
- Inactive account and privileged account reports.

Points to verify: whether the list covers all user, service, and privileged accounts; whether approvers had appropriate authority; whether flagged permissions were revoked and verified.

### 8.2. Change Management

Objective: system changes are evaluated, approved, tested, and deployed in a controlled manner.

Evidence may include:

- Change requests and impact assessments.
- Pre-deployment approvals.
- Test results and rollback plans.
- Deployment logs and executor identity.
- Post-change verification results.
- Emergency change records and post-implementation reviews.

Points to verify: whether approval preceded deployment; whether emergency changes underwent post-implementation review; whether actual changes matched the approved scope.

### 8.3. Backup and Recovery

Objective: data can be restored as required.

Evidence may include:

- Backup policy and schedule.
- Execution result logs for each run.
- Error reports and remediation tickets.
- Restore test results.
- Actual times compared against RTO/RPO.
- Evidence of privilege segregation and backup protection.

A "backup succeeded" report does not prove that data can be restored. Restore test results are critical evidence for verifying recoverability.

### 8.4. Monitoring and Incident Response

Objective: suspicious events are detected, triaged, and handled on time.

Evidence may include:

- Log source inventory and coverage scope.
- Detection rule versions.
- Alerts and timestamps.
- Triage, investigation, and escalation records.
- Response tickets and containment actions.
- SLA reports and post-incident lessons learned.

Points to verify: whether data is transmitted continuously; whether alerts are acknowledged by an assignee; whether severe events are escalated within SLA.

### 8.5. Vulnerability Management

Objective: vulnerabilities are identified, prioritized, and remediated within deadlines.

Evidence may include:

- Scan reports and asset inventories.
- Severity and exploitability classifications.
- Remediation tickets and exception approvals.
- Evidence of patching or compensating controls.
- Rescan results after remediation.
- Overdue vulnerability reports.

Points to verify: whether assets are covered; whether remediated vulnerabilities are re-verified; whether exceptions have an owner, expiration date, and valid approval.

### 8.6. Training and Awareness

Objective: employees understand and fulfill their information security responsibilities.

Evidence may include:

- Training plans and curriculum content.
- Lists of required participants.
- Completion records and test scores.
- Phishing simulation or awareness exercise results.
- Follow-up actions for non-completers.

An email distribution list for training does not prove recipients completed or understood the material. Participant lists, scores, and incomplete cases must be reconciled.

### 8.7. Vendor Management

Objective: third-party risks are assessed and monitored.

Evidence may include:

- Pre-contract risk assessments.
- Information security clauses and right-to-audit provisions.
- Assurance reports or relevant certifications.
- Incident reports and change notifications.
- Periodic reviews and action tracking.
- Permission revocation records upon service termination.

Vendor reports are external sources; one must check scope, period, assessor, exceptions, and alignment with the specific service the organization uses.

## 9. Evaluating the Reliability of Evidence Sources

Reliability depends on the originating source, generation method, change controls, and independence. Assessors should examine:

- **Provenance:** which system or individual generated the evidence?
- **Competence and responsibility:** does the creator understand the process and hold assigned responsibility?
- **Independence:** is the evidence verified by someone other than the performer?
- **System controls:** are access, modification, and deletion of data controlled?
- **Generation method:** was the report generated automatically, entered manually, or aggregated from multiple sources?
- **Completeness:** can the entire dataset and excluded records be identified?
- **Consistency:** does the data align with other sources and prior periods?
- **Reproducibility:** can another person repeat the query or inspection?

For example, a report exported directly from a system with role-based access control and access logs is generally easier to verify than a spreadsheet manually compiled by an individual. Even then, filters, extraction time, and source completeness still need to be checked.

### 9.1. Internally Generated Evidence

Evidence generated by the unit operating the control is an important source, but assessors must consider potential bias or lack of independence. Reliability can be increased by:

- Reconciling with independent source data.
- Inspecting random samples.
- Observing or reperforming a step.
- Obtaining confirmation from an authorized individual.
- Inspecting change logs and access permissions.

### 9.2. Third-Party Evidence

Third-party evidence can offer an independent perspective, but scope and timeframe must be verified. A certification or assurance report may not cover all services, locations, subsystems, or periods relevant to the organization.

Users must read the scope, exceptions, opinion, testing period, and customer responsibilities sections of the report. If gaps exist, the organization must supply additional evidence or its own controls.

## 10. Collecting and Inspecting Evidence

### 10.1. Defining Population and Sampling

Before selecting a sample, one must know the population: all accounts, all changes, all alerts, or all backups in the period. Without a reliable population, the sample may not be representative.

Sampling methods may include:

- Random selection to reduce selection bias.
- Risk-based selection for critical transactions or assets.
- Time-based selection to cover the start, middle, and end of the period.
- Selection of exceptions, failures, or overdue items.
- Full inspection when the population is small or consequences of deviation are very high.

Sampling method and sample size must align with the objective, risk level, control frequency, and assessment methodology. There is no single fixed sample size suitable for every control.

### 10.2. Inspecting Evidence

For each sample item, the assessor may:

1. Verify whether the record belongs to the population and assessment period.
2. Check source, timestamp, and identifier.
3. Reconcile against control criteria or requirements.
4. Verify performer and approver.
5. Inspect outcomes and exceptions.
6. Verify whether corrective actions were completed if applicable.
7. Record results, limitations, and evidence references.

### 10.3. Inquiry, Observation, and Reperformance

Documentary evidence may be supplemented by:

- **Inquiry:** asking operators how controls are executed and exceptions handled.
- **Observation:** watching the control activity at the time it occurs.
- **Inspection:** examining documents, logs, configurations, and records.
- **Reperformance:** independently re-executing a check or reconciliation to confirm results.

Inquiry alone is generally insufficient to prove continuous control operation. Observation only demonstrates activity at the moment observed; it must be combined with prior-period records or other data when assessing an entire period.

### 10.4. Handling Missing or Inconsistent Evidence

If evidence is incomplete, lacks a clear source, or contradicts other data:

- Clearly document what is missing and its impact on the conclusion.
- Request source data or explanation from the unit.
- Reconcile with an independent source if available.
- Expand the sample or reperform the test where appropriate.
- Record an exception or finding if criteria are not met.
- Do not fill in missing values or treat missing evidence as a pass.

Missing evidence does not always prove a control was not executed. However, the organization cannot assert effectiveness without an adequate verifiable basis.

## 11. Integrity, Security, and Retention of Evidence

Control evidence may contain sensitive information: account lists, network addresses, vulnerabilities, customer data, personnel records, incident costs, and vendor details. Therefore, evidence management itself must be controlled.

### 11.1. Classification and Access Restriction

- Classify evidence according to sensitivity level.
- Grant access only to individuals with a business need.
- Segregate creation, confirmation, approval, and deletion permissions where appropriate.
- Use an approved repository with access controls.
- Do not share personal data or confidential information beyond the intended purpose.
- Log access, downloads, and modifications as needed.

### 11.2. Protecting Integrity

Depending on the data type, the organization may use:

- Append-only logs or tamper-evident/immutable storage.
- Strict permissions and strong authentication.
- Timestamps and access logs.
- Hashes or digital signatures to detect changes.
- Backups and restore testing.
- Approval workflows for modifying or destroying records.

Hashes can help detect whether data changed compared to a recorded value, but they do not by themselves prove the original source is trustworthy or that the creator was authorized. They must be combined with source controls and chain of custody.

### 11.3. Chain of Custody

For evidence that may serve investigations or disputes, record who collected it, when, source, extraction method, storage location, handoffs, and recipients. This helps prove the evidence was not altered outside controlled processes during handling.

### 11.4. Retention Periods

Retention periods must be based on:

- Organizational records management policy.
- Applicable legal and regulatory obligations.
- Contractual terms.
- Audit, investigation, and risk management needs.
- Personal data processing purposes.
- Preservation requirements during disputes or investigations.

Evidence should not be retained indefinitely. Once valid purposes and retention periods expire, records must be securely destroyed or anonymized per procedure. If a legal hold or preservation order applies, destruction must be suspended per authorized directive.

## 12. Managing Evidence in Systems and Repositories

An evidence repository must allow users to search, inspect, and trace records without losing context.

### 12.1. Recommended Metadata

| Field | Meaning |
| --- | --- |
| Evidence ID | Unique reference identifier |
| Evidence title | Short descriptive name |
| Control ID | Associated control |
| Risk ID / Scenario ID | Associated risk and scenario |
| Evidence type | Design, implementation, operating, outcome, or monitoring |
| Source system | System or creator |
| Scope | Asset, unit, account, or process |
| Period covered | Period reflected by the evidence |
| Created/extracted date | Creation or extraction date |
| Owner/collector | Responsible owner and collector |
| Reviewer/approver | Reviewer or confirmer |
| Method/filter | Generation, query, or sampling method |
| Classification | Information classification level |
| Retention date | Expiration date or retention rule |
| Version/hash | Version or integrity checksum if applicable |
| Location/reference | Storage location or reference path |
| Status | Collecting, verified, missing, expired, or archived |

### 12.2. Naming Conventions and Folder Organization

Naming conventions should be consistent, including control code, period, and evidence type. Example:

~~~text
EV-AC-PRIV-2026-Q2-access-review.xlsx
EV-CHG-BASE-2026-04-change-sample.pdf
EV-BKP-RESTORE-2026-Q2-test-report.pdf
~~~

The names above are illustrative only. Do not include personal data or sensitive information in filenames. Avoid generic names like `final.xlsx`, `evidence-new.pdf`, or `screenshot1.png`, as they hinder traceability and cause version confusion.

### 12.3. Versioning and History

If evidence is updated or supplemented, maintain version history or a change log. Do not overwrite a version already used for an audit conclusion without preserving the original and the reason for modification.

If erroneous evidence is discovered, flag it, document the reason and confirmer, and provide a replacement version. The old version may need to be retained to explain the assessment history.

## 13. Evidence and Control Effectiveness Assessment

Evidence forms the basis for assessing effectiveness, provided appropriate criteria are applied.

### 13.1. Assessing Design Effectiveness

Questions:

- Does the control address the right cause or event in the scenario?
- Are the objective, scope, and responsibilities clear?
- Are frequency and criteria aligned with the risk level?
- Are there mechanisms for handling exceptions and failures?
- Is there appropriate segregation of duties?

Evidence typically includes policies, procedures, designs, responsibility matrices, and approval records.

### 13.2. Assessing Implementation

Questions:

- Has the control been configured or put into use?
- Does actual scope match required scope?
- Are any assets, accounts, or units omitted?
- Do operators have appropriate permissions and guidance?

Evidence typically includes configurations, asset lists, deployment results, and acceptance sign-offs.

### 13.3. Assessing Operating Effectiveness

Questions:

- Was the control executed at the required frequency during the period?
- Did performers and approvers hold the proper roles?
- Were exceptions detected and handled?
- Were results verified and documented?
- Is there evidence that the control operated consistently?

Evidence typically includes per-period execution records, logs, tickets, test results, and corrective actions.

### 13.4. Evidence and Residual Risk Levels

If the organization rates residual risk lower than inherent risk due to controls, evidence is required to demonstrate that the controls actually operate and reduce likelihood or impact. For example, an MFA report only proves configuration within the reported scope; it must be reconciled against the account list to determine coverage. A successful backup report does not prove data can be restored; restore test results are required.

If evidence is missing, outdated, or unreliable, risk reduction should be evaluated conservatively. Scores should not be lowered merely because a control was purchased, configured, or described in policy.

## 14. Evidence Across Risk Governance Activities

Control evidence connects to multiple steps in the risk management lifecycle:

| Activity | Typical Evidence | Governance Value |
| --- | --- | --- |
| Risk identification | Incident reports, findings, asset assessments, threat intelligence | Explains sources and basis for scenario formation |
| Risk assessment | Data, assumptions, methodology, and assessment results | Enables reconstruction of likelihood, impact, and risk level |
| Risk treatment | Plans, approvals, tickets, implementation results | Tracks actions and progress |
| Residual risk assessment | Control test reports, exceptions, and testing results | Verifies post-control risk level |
| Risk acceptance | Submission records, analysis, decisions, and conditions | Demonstrates authority and rationale for acceptance |
| Exception management | Requests, effective/expiration dates, compensating controls, renewals | Tracks time-bound deviations |
| Monitoring | Dashboards, alerts, reviews, and metrics | Identifies changes and overdue items |
| Audit | Test programs, samples, results, and findings | Provides basis for independent assessment |

## 15. Roles and Responsibilities in Evidence Management

| Role | Responsibility |
| --- | --- |
| Control owner | Define required evidence, ensure control execution, and maintain records |
| Control operator | Generate or collect operational records, record results and exceptions |
| Evidence owner | Responsible for source, quality, access permissions, and retention of evidence |
| Risk owner | Use evidence to assess risks and make treatment decisions |
| GRC/risk management | Define standards, monitor evidence status, and link to risk register |
| IT/System owner | Ensure data sources, logs, access permissions, and extraction capabilities |
| Legal/Privacy/Compliance | Advise on usage rights, protection, retention, and data sharing |
| Internal control/assurance | Inspect design, operation, and adequacy of records |
| Internal audit | Perform independent assessments and retain audit evidence per procedure |
| Approver/management | Review results, accept risks, or require actions per authority |

The evidence creator, confirmer, and assessor may be distinct roles. For critical controls, consider segregation of duties to reduce the risk of self-creation, self-confirmation, and self-conclusion without independent verification.

## 16. Metrics for Tracking Evidence Quality

Organizations may track several metrics:

| Metric | Meaning | Question |
| --- | --- | --- |
| Evidence coverage | Percentage of controls with required evidence | Are there controls lacking necessary records? |
| Evidence completeness | Percentage of records meeting mandatory fields | Are records missing period, scope, owner, or results? |
| Evidence timeliness | Percentage of evidence created/stored on time | Are there delays in recording? |
| Evidence rejection rate | Percentage of evidence rejected due to inadequacy or omissions | Are there collection quality issues? |
| Traceability rate | Percentage of evidence linked to Control ID/Risk ID | Can we trace from risk to records? |
| Overdue evidence requests | Number of overdue evidence requests | Which units need support or escalation? |
| Stale evidence count | Number of records past period or no longer reflecting current state | Is outdated data being used? |
| Remediation evidence closure | Percentage of actions with completion verification evidence | Are fixes being re-tested? |

Metrics require definitions, denominators, reporting periods, sources, and owners. Upload volume rates should not be optimized without verifying quality and relevance.

## 17. Common Mistakes

- **Treating policies as operating evidence.** Policies show requirements, not that activities were executed.
- **Storing files without context.** Unclear which control, period, scope, or creator the file relates to.
- **Using screenshots as sole evidence.** Screenshots may lack source, timestamp, scope, and verifiability.
- **Failing to reconcile against the population.** A sample report does not prove all in-scope assets were covered.
- **Using out-of-period evidence.** Old records do not reflect activity within the current assessment period.
- **Confusing configuration with effectiveness.** Enabling a tool does not prove alerts were handled or control objectives met.
- **Missing edit history.** Overwritten records make it impossible to reconstruct decisions.
- **Failing to protect evidence.** Unauthorized individuals can view, alter, or delete records.
- **Retaining excessive sensitive data.** Over-collection increases privacy risk and management overhead.
- **Failing to record missing evidence.** Gaps are hidden and conclusions become unfounded.
- **Using verbal confirmations for critical records.** No independent basis for verification.
- **Failing to link to the risk register.** Evidence exists but does not support risk assessment or decisions.
- **Closing actions on commitments alone.** No evidence verifying remediation outcomes.
- **Measuring only file counts.** Does not reflect reliability, completeness, or traceability.

## 18. Self-Check for a Control Evidence Package

When preparing or reviewing control evidence, ask:

1. Which control objective and risk scenario is the evidence tied to?
2. Does it demonstrate design, implementation, operation, or outcome?
3. Are the originating source, responsible owner, and timestamp identifiable?
4. Do the period and scope match the assessment objective?
5. Has it been reconciled against the population of assets, accounts, or transactions?
6. Is the data complete, accurate, authentic, and intact?
7. Are the extraction method, filters, and sampling approach reproducible?
8. Can an assessor understand the context and criteria?
9. Are exceptions, deviations, and corrective actions documented?
10. Is the evidence linked to a Control ID, Risk ID, and assessment period?
11. Are access permissions, classification, and retention period appropriate?
12. Are necessary version and change histories maintained?
13. Can one trace from the control conclusion back to the source records?
14. Does the evidence provide sufficient basis to support the residual risk conclusion?

If these cannot be answered clearly, record the gap and request supplementation or perform alternative testing. Controls should not be concluded effective based solely on a record lacking source or proper scope.

## Conclusion

Control evidence consists of verifiable information and records demonstrating how a control is designed, implemented, and operated. Evidence may take the form of policies, configurations, logs, reports, tickets, test results, or review records; each type must be applied to the appropriate purpose and assessment period.

Good evidence must be relevant, complete, accurate, authentic, intact, timely, and traceable. Organizations must manage evidence across its lifecycle—from defining requirements, collecting, verifying, storing, and using, through to retention or secure disposal. When evidence is linked to control objectives, Risk IDs, Control IDs, owners, and remediation outcomes, the organization can assess effectiveness on a sound basis, update residual risk, and justify decisions to management and auditors.
