# Sufficient and Appropriate Evidence

Control evidence is verifiable information used to demonstrate that a control has been designed, implemented, and operated as required within a defined scope and timeframe. Evidence helps control owners, risk governance functions, the CISO, and auditors understand how a control actually operates, what issues remain, and where assessment conclusions originate.

**Sufficient** evidence is evidence with the appropriate quantity and scope to support a conclusion. **Appropriate** evidence is evidence with sufficient quality, relevance, and reliability to answer the inspection question. A folder containing hundreds of screenshots may still be insufficient if it fails to prove the right system, right period, or right performer, or if it cannot be verified whether the data was altered. Conversely, a single system record with clear provenance covering the entire assessment period can hold greater value than many fragmented documents.

Within the **SECURITY_GOVERNANCE_RISK** module, sufficient and appropriate evidence is the foundation for proving controls, assessing residual risk, supporting treatment and acceptance decisions, tracking obligations, and accounting to leadership and auditors. The goal is not to collect as many files as possible; the goal is to obtain trustworthy evidence tied to the right control objective and strong enough to support conclusions.

## 1. Why is Control Evidence Important?

A policy or procedure describes how the organization intends to operate a control. Evidence indicates whether the control was actually executed in practice. For example, a policy may require quarterly access reviews, but only review minutes, system data, and exception-handling records demonstrate that the review took place, covered the right accounts, and resolved inappropriate permissions.

Evidence helps the organization:

- verify whether the control is designed to achieve its objective;
- prove that the control was implemented on the right assets and scope;
- assess whether the control operated consistently during the period;
- detect exceptions, deviations, gaps, and ineffective controls;
- determine residual risk and the confidence level of assessments;
- support selecting, prioritizing, and tracking treatment measures;
- demonstrate accountability, decisions, and corrective actions;
- provide a trail so others can review or reperform the inspection.

Missing evidence does not necessarily prove that a control was never executed. However, if the organization cannot demonstrate execution with reliable information, conclusions regarding control effectiveness will be limited. A distinction must be drawn between "the control is not operating" and "there is not yet sufficient evidence to confirm the control is operating."

## 2. Distinguishing Sufficiency and Appropriateness

These two attributes complement each other and must be evaluated together.

| Attribute | Key Question | Example |
|---|---|---|
| Sufficiency | Are there enough quantity, scope, period, and samples to support the conclusion? | Records covering the entire access review period or a representative sample per a defined method |
| Appropriateness | Is the evidence relevant and reliable? | Data exported directly from the system with verified provenance, timestamp, and integrity |

A set of evidence may be:

- sufficient in quantity yet inappropriate because it comes from an unreliable source;
- appropriate in quality yet insufficient because it covers only part of the period;
- both sufficient and appropriate to support a conclusion;
- lacking in both quantity and quality, preventing a reliable conclusion.

### 2.1. Example of Sufficient but Inappropriate Evidence

A control team provides 50 screenshots showing that some accounts were reviewed. However, the screenshots do not display the system name, timestamp, filters, total account count, or performer. It cannot be determined whether the 50 screenshots represent the entire population. High screenshot volume does not overcome issues of provenance, scope, and relevance.

### 2.2. Example of Appropriate but Insufficient Evidence

A report exported directly from the identity management system, with clear timestamps and source traces, demonstrates that an access review occurred. However, the report covers only one month of a six-month assessment period. The evidence may be trustworthy for that month, yet insufficient to draw conclusions for the entire period.

### 2.3. Evaluating Against the Inspection Objective

No single document type is automatically sufficient and appropriate evidence for every control. One must start by asking: what does the control need to prove? Then determine the appropriate evidence type, scope, period, source, quality attributes, and testing approach.

## 3. Attributes of Appropriate Evidence

Evidence quality can be evaluated across several attributes. Depending on the control objective, not every attribute carries equal weight, yet core attributes must be examined.

### 3.1. Relevance

Evidence must relate directly to the control objective and the question under inspection. For example, a current account list can support assessing the current state of access permissions, but it does not by itself prove that access approvals were properly performed in the past.

Verify:

- whether the evidence matches the right control and objective;
- whether it covers the right system, environment, data, and unit;
- whether it covers the right period or event under assessment;
- whether the content proves the conclusion being drawn.

### 3.2. Reliability

Reliability depends on the source, creation method, storage method, and verifiability of the evidence. Information from a system with access controls, logging, and managed export processes is typically more reliable than an ad-hoc spreadsheet of unclear origin. Even so, system sources can be wrong if configurations, clocks, filters, or administrative permissions are improper.

When assessing reliability, examine:

- the originating source of evidence and responsible owner;
- independence of the source relative to the party being inspected;
- how data is collected, exported, and transmitted;
- permissions to modify, delete, or alter data;
- access and change audit trails;
- ability to reconcile with other sources;
- consistency between documentation and actual operations.

### 3.3. Completeness of Scope

Evidence must cover the appropriate subjects, activities, and timeframes. A report may be complete for one server but incomplete for the entire cluster; minutes may contain all signatures yet omit exception accounts.

One should verify total record counts, filter criteria, excluded fields, system scope, reporting period, and how missing data is handled.

### 3.4. Accuracy

Data must accurately reflect the described event or state. For example, timestamps in logs must be consistent with time zones; asset IDs must match the inventory; approvers must match the correct identity and role at the time of the decision.

Accuracy can be verified by reconciling with an independent source, checking several raw records, inspecting transformations, or reproducing the report.

### 3.5. Authenticity and Provenance

One must know which system or individual created the evidence, at what time, through which process, and what processing steps it underwent. A file sent via email does not by itself prove it was exported from the actual system or remained unmodified.

Provenance can be demonstrated through metadata, export logs, record IDs, digital signatures, storage systems, provider identity, collection time, and processing history.

### 3.6. Timeliness

Evidence must match the period and point in time under inspection. A configuration screenshot captured after the assessment date does not by itself prove the configuration existed during the prior period. An expired vendor certification may no longer be appropriate to prove the current state.

Explicitly record the creation date, collection date, data period, effective date, and timeframe supported by the evidence.

### 3.7. Integrity

Evidence must be protected against unauthorized modification or deletion. Depending on criticality, the organization may use restricted access permissions, immutable storage, version control, checksums/hashes, digital signatures, and access logs.

A hash can help detect whether a file changed after hash generation, but it does not by itself prove the initial content was accurate or the originating source was trustworthy. It must be paired with provenance and collection procedures.

### 3.8. Traceability and Reproducibility

Reviewers must be able to trace from conclusions back to original evidence, understand how samples were selected, and understand how checks were performed. If a report is generated from multiple sources, save the queries, filters, data versions, and significant transformations.

### 3.9. Independence and Objectivity

Evidence confirmed by a party independent of the inspected activity can increase reliability. For example, independent test reports or third-party attestations can supplement self-assessment records. However, one must inspect the scope, timeframe, methodology, and limitations of the provider.

## 4. Sources of Control Evidence

Evidence may originate from people, processes, applications, infrastructure, vendors, or independent assessors.

| Source | Examples | Points to Verify |
|---|---|---|
| Technical systems | Authentication logs, configurations, SIEM alerts, EDR reports | Collection scope, time synchronization, filters, admin permissions, and retention |
| Workflow management systems | Tickets, change requests, approvals, workflows | Status, performer, timestamp, history, and record links |
| Formal documentation | Policies, procedures, standards, minutes | Version, effective date, owner, and approval |
| HR records | Employee lists, assignments, training, terminations | Currency, access permissions, and personal data protection |
| Vendor records | Contracts, assurance reports, SLAs, control attestations | Service scope, period, exceptions, subcontractors, and independence |
| Direct observation | Observing a process, configuration, or operation | Timestamp, observer, scope, and repeatability |
| Interviews | Discussions with operators, owners, and managers | Respondent, questions, documentary corroboration, and memory limits |
| Testing | Configuration checks, restore tests, access or process testing | Methodology, environment, input data, performer, and results |
| Independent audit/assessment | Audit reports, penetration tests, compliance assessments | Scope, criteria, timeframe, exceptions, and usage limitations |

### 4.1. Direct and Indirect Evidence

Direct evidence shows that the control took place or directly reflects the inspected state, such as approval logs, test results, or ticket handling records. Indirect evidence supports inference, such as policies describing requirements, training materials, or operator confirmations.

An approved policy proves that the organization issued a rule, but it does not prove employees follow the rule. An interview helps understand a process, but it usually needs to be corroborated by records or observation.

### 4.2. Internal and External Evidence

Internal evidence is generated by the organization itself, such as logs, tickets, and minutes. External evidence may include vendor audit reports, certifications, bank confirmations, or documents from competent authorities.

External evidence may have higher independence, yet relevance still must be checked. A certification that does not cover the exact service, location, or assessment period is insufficient to prove controls of the service in use.

### 4.3. No Absolute Source Hierarchy

System-generated sources are not always more reliable than human-created documents. A log may miss events due to misconfiguration; meeting minutes may be reliable if prepared under a controlled process and independently reconciled. Sources must be evaluated in their specific context rather than applying a rigid hierarchy mechanically.

## 5. Evidence for Each Aspect of a Control

To conclude that a control is effective, design, implementation, and operation must be distinguished.

| Aspect | Question to Answer | Example Evidence |
|---|---|---|
| Design | If performed properly, is the control sufficient to achieve its objective? | Control description, criteria, roles, frequency, approval flow, exception handling |
| Implementation | Has the control been deployed into the relevant environment and scope? | Configurations, asset lists, assignments, deployment records, acceptance sign-offs |
| Operating effectiveness | Was the control executed consistently during the period? | Execution logs, record samples, tickets, approvals, test results, and deviation handling |

A good design document does not prove implementation. A configuration snapshot at one point in time does not prove the control operated throughout the year. Evidence must be chosen to match each question.

### 5.1. Example with Access Review Control

- **Design:** the procedure requires application owners to review permissions quarterly, confirm necessary access, and handle inappropriate access.
- **Implementation:** the system holds the owner list, workflow schedule, account scope, and approval logging mechanism.
- **Operation:** there is evidence that review cycles occurred, complete account lists were sent, decisions were recorded, and inappropriate permissions were revoked on time.

If only a policy and owner list exist, the organization only has evidence of design and partial implementation. To conclude on operation, evidence of actual review executions is needed.

### 5.2. Manual, Automated, and Hybrid Controls

| Control Type | Typical Evidence Required |
|---|---|
| Manual | Records of performer, timestamp, check steps, results, approvals, exceptions, and handling |
| Automated | Configurations, versions, asset scope, execution logs, error alerts, change permissions, and monitoring |
| Hybrid | Evidence of system-generated inputs/outputs and evidence of human review, handling, or approval |

For automated controls, one must verify that logic and configurations were not modified without authorization, the system covers the right targets, and execution errors are detected. For manual controls, one must verify that performers have sufficient competence, input information is complete, and steps are executed per procedure.

## 6. Determining Required Evidence from Control Objectives

Before requesting documents, translate the control objective into specific inspection questions.

For example, the objective "only authorized persons have access to sensitive data" can be broken down into:

1. Is access granted only after proper approval?
2. Are permissions restricted by role and business need?
3. Are permissions reviewed periodically or upon role change?
4. Are permissions no longer needed revoked on time?
5. Is privileged access activity logged and monitored?

Each question requires different evidence. A current permission list can support question 2, yet it is insufficient to prove questions 1, 3, or 4. A login log can prove an access event, yet it does not by itself prove that the permission was approved.

### 6.1. Objective - Control - Evidence Matrix

| Inspection Objective | Control Activity | Appropriate Evidence |
|---|---|---|
| Only approved permissions are granted | Access request and approval workflow | Request tickets, approvals, provisioning logs, identity reconciliation |
| Permissions align with duties | Role-based access review | Permission lists, role matrices, owner confirmations, exceptions |
| Excess permissions are revoked | Offboarding/role-transfer revocation workflow | HR records, revocation tickets, system logs, completion duration |
| Privileged access is monitored | Session logging and review | Session logs, alerts, investigation and handling records |
| Secure configurations are maintained | Configuration and change management | Baselines, scan results, change tickets, approvals, and post-change checks |

This matrix prevents collecting documents by title without knowing what they prove. Each piece of evidence must be linked to an objective or part of an objective.

## 7. Collecting and Verifying Population Completeness

When testing controls that operate multiple times, the population must be defined before selecting a sample. The population is the entire set of units eligible for inspection within a defined scope and period, such as all access requests in a quarter or all daily backups in a month.

### 7.1. Defining the Population

Specify:

- inspection unit: transaction, ticket, account, execution run, server, or event;
- source system and data owner;
- start and end timestamps;
- inclusion and exclusion criteria;
- total record count;
- filters, queries, and transformations;
- missing time intervals or data groups.

A sample cannot be concluded to be representative without knowing whether the population is complete. For instance, a ticket list extracted from one system while some teams handle requests via email may omit significant activity.

### 7.2. Reconciling Completeness

The population can be reconciled against an independent source or control total:

- compare ticket counts with workflow reports;
- reconcile employee lists with the identity system;
- reconcile backup execution counts with the task schedule;
- inspect date ranges and first/last records;
- check for duplicate, missing, or excluded records;
- compare figures with operational or other summary reports.

If the population is incomplete, fix the data source, expand the scope, or qualify the conclusion. Do not sample from an unreliable list and then declare the control effective for the entire period.

### 7.3. Selecting Appropriate Samples

The sampling method depends on the objective:

| Method | When Appropriate | Notes |
|---|---|---|
| Full (100%) | Small population or each event carries high materiality | Resource-intensive but may be necessary for critical transactions |
| Random | Want each unit to have an equal selection chance and reduce selection bias | Requires a complete population and reproducible selection method |
| Stratified | Population has groups differing in risk or characteristics | Sample from each stratum, e.g., privileged vs. regular permissions |
| Risk-based | Want to focus on high-risk transactions, accounts, or exceptions | Does not automatically support statistical extrapolation to the entire population |
| Time-interval | Want to cover multiple points in time or cycles | Must ensure critical periods or phases are not skipped |

There is no single fixed sample size suitable for every control. Sample size should consider frequency, materiality, required confidence level, tolerable deviation rate, prior period results, variability, and inference goals. If statistical conclusions are needed, an appropriate statistical sampling method must be used with assumptions clearly documented.

### 7.4. Documenting Sampling Methodology

Records should state the population, source, total count, selection method, criteria, sample size, selection date, selector, replacement records (if any), and limitations. If the sample was selected manually by judgment, state the rationale and do not interpret the results as a statistical estimate for the entire population.

## 8. Inspecting Technical Evidence

Technical evidence often has high volume and depends on system configuration. One must understand how the data is generated before using it.

### 8.1. System Logs

When using logs, inspect:

- originating source and log-generating device/system;
- scope of logged events;
- time synchronization and time zone;
- filter settings, log level, and retention period;
- access, modification, and deletion permissions;
- log loss or collection interruptions;
- export, storage, and integrity verification methods.

Absence of an event in logs does not equate to the event not happening if configuration does not collect that event or if the log source was interrupted.

### 8.2. Screenshots

Screenshots can be useful to illustrate a state or action at a point in time. However, screenshots usually show only one view and easily lack context. They should include:

- system name and environment;
- capture timestamp and time zone;
- capturer or performing account;
- active filters and displayed scope;
- record ID or link to the original record;
- information on pre-/post-action state.

When possible, retain raw data exports or original records alongside illustrative screenshots. Do not use cropped screenshots missing critical info or unidentifiable sources as sole evidence for a material conclusion.

### 8.3. System-Exported Reports

Save the query or export criteria, date/time, exporting account, scope, record count, and report version. If a report is filtered or transformed in a spreadsheet, keep the original export and document all processing steps.

### 8.4. Configurations and Current State

Configuration screenshots or exports can prove state at collection time. To prove state across the entire period, change history, versioned configs, deployment logs, or periodic monitoring evidence are required.

## 9. Inspecting Manual Evidence and Interviews

For manual controls, one must inspect not only the existence of forms but also proper step execution.

For example, an approval record must show:

- the request or object being approved;
- requester and approver;
- role and authority at the time of approval;
- content and scope of the decision;
- date/time and status;
- conditions or exceptions;
- change trail if the decision was updated.

Interviews clarify how controls operate, yet verbal statements must be corroborated with other evidence when concluding on execution. If an operator states that all requests are pre-approved, a sample of tickets can be selected to compare approval timestamps against provisioning timestamps.

Direct observation also has limits: observed individuals may alter behavior when aware of testing, and a single observation does not prove continuous execution throughout the entire period. Multiple sources and timeframes must be combined.

## 10. Preserving Provenance and Evidence Integrity

For critical evidence, the organization must maintain the ability to prove where the data was collected from and that it was not altered without authorization after collection.

### 10.1. Chain of Custody

Chain of custody is a record documenting the collection, transfer, access, processing, and storage of evidence. Not every control document requires a full forensic procedure, yet for investigation logs, sensitive data, or evidence potentially used in disputes, controlling the custody chain is critical.

Records may document:

- evidence ID and description;
- source, system, and storage location;
- collector, date/time, and method;
- recipients and transfers;
- original, copies, and transformations;
- hash/checksum if applicable;
- access permissions and access history;
- storage location and retention period;
- incidents or deviations during preservation.

### 10.2. Hashes and Digital Signatures

Hashes can help verify whether a file changed compared to a recorded hash value. Digital signatures can help verify the signer and content integrity under certificate and key management mechanisms. Both require proper generation, storage, and verification procedures.

A hash does not prove the accuracy of the initial content. A digital signature also does not by itself prove the signer had business approval authority. One must check provenance, identity, role, and context.

### 10.3. Originals and Working Copies

Keep originals in read-only mode or a controlled repository; perform analysis on working copies. If sensitive data must be redacted, keep the original in a restricted area and store the redacted version with details of the processing performed.

## 11. Security and Privacy of Evidence

Control evidence may contain personal data, credentials, sensitive configurations, access logs, customer data, or architectural details. Collecting evidence does not grant unrestricted access to data.

Management principles:

- collect only data necessary to answer the inspection objective;
- restrict access by role and business need;
- encrypt in transit and at rest when appropriate for sensitivity;
- redact or remove unnecessary data prior to sharing;
- do not include passwords, tokens, secret keys, or credentials in records;
- store in an approved repository with access controls and logging;
- set retention periods per policy and applicable obligations;
- securely delete or destroy upon expiration when no valid need remains;
- control sharing with auditors, vendors, and third parties.

If evidence contains sensitive data, a redacted extract can be provided alongside the ability for authorized personnel to inspect the original. Sufficient information must be retained to verify conclusions without exposing data beyond need.

## 12. Handling Contradictory, Missing, or Anomalous Evidence

Contradictory evidence must not be ignored simply because it conflicts with an initial conclusion.

For example, access review minutes state that all accounts were confirmed, yet system logs show several privileged accounts remained active after employees departed. The assessment team must verify:

- whether both sources share the same scope and timeframe;
- whether logs come from the right system and time zone;
- whether the minutes included privileged and service accounts;
- whether revocation tickets existed but failed to sync;
- whether an approved exception existed;
- who is responsible for resolving the discrepancy and by when.

Findings may show that one source is incomplete, the control has exceptions, or the process failed to operate properly. Document how discrepancies were resolved, supplementary evidence, and impact on conclusions.

### 12.1. When Evidence is Insufficient

If required evidence cannot be collected:

1. pinpoint the exact question not yet proven;
2. request alternative sources or supplementary evidence;
3. assess whether the alternative source holds equivalent reliability;
4. qualify the scope or period of the conclusion if needed;
5. document limitations and impact severity;
6. escalate the issue to the control owner or appropriate management;
7. evaluate impact on residual risk and acceptance decisions.

Do not automatically conclude "pass" when evidence is missing. Neither should one conclude "non-operating" if it is only known that it cannot yet be verified; state the exact degree of uncertainty accurately.

## 13. Control Evidence Management Process

A process may consist of nine steps:

~~~mermaid
flowchart TD
    A[Define inspection objectives and questions] --> B[Define required evidence]
    B --> C[Determine source, scope, and period]
    C --> D[Collect and record metadata]
    D --> E[Verify completeness and quality]
    E --> F{Sufficient and appropriate?}
    F -- No --> G[Request supplementation or qualify conclusion]
    G --> D
    F -- Yes --> H[Analyze, reconcile, and conclude]
    H --> I[Store, protect, and schedule review]
~~~

### Step 1. Define Inspection Objectives and Questions

Clarify the control objective, risks to address, assessment criteria, and conclusion to be drawn. Avoid generic document requests such as "send access control evidence."

### Step 2. Define Required Evidence

Determine which documents or data can prove each part of the objective. Specify required attributes such as system, period, performer, scope, status, approval, and handling results.

### Step 3. Determine Source, Scope, and Period

Select source systems, owners, population, timeframe, and sampling method. Verify whether the source covers all in-scope activities.

### Step 4. Collect and Record Metadata

Record evidence ID, provider, collector, date/time, source, period, version, filters, and storage location. Retain original copies or source links per policy.

### Step 5. Verify Completeness and Quality

Assess relevance, reliability, accuracy, scope, timing, provenance, and integrity. Reconcile totals, samples, and independent sources when needed.

### Step 6. Address Deficiencies

Request supplementation, select alternative sources, expand samples, or document limitations. Never lower criteria merely to mark a control as passing.

### Step 7. Analyze and Conclude

Link evidence to inspection criteria, recording exceptions and rationale. Conclusions should state scope, period, confidence level, and limitations.

### Step 8. Store and Protect

Place evidence into a controlled repository, enforce access controls, protect integrity, and assign retention periods.

### Step 9. Review and Update

When controls, systems, scope, or obligations change, update evidence requirements and testing approaches. Track expired or no-longer-relevant evidence.

## 14. Example: Evidence for Access Review Control

An enterprise requires application owners to review access permissions quarterly. The goal is to ensure users hold only permissions aligned with their duties and unnecessary permissions are revoked.

### 14.1. Inspection Questions

- Is the account population complete and for the right period?
- Do owners have proper confirmation authority?
- Were all accounts and permissions reviewed?
- Were decisions to retain, modify, or revoke permissions recorded?
- Were revocation actions completed on time?
- Were exceptions approved and tracked?

### 14.2. Evidence to Collect

| Question | Primary Evidence | Supporting Evidence |
|---|---|---|
| Complete population? | System-exported account and permission report | Reconciliation against HR roster, service accounts, and app inventory |
| Review performed? | Workflow or review minutes with owner confirmation | Request schedule, completion logs |
| Right approvers? | Owner list and roles at time of review | Responsibility matrix, delegations |
| Decisions executed? | Change/revocation tickets and system logs | Pre- and post-remediation permission reports |
| Exceptions managed? | Exception records, rationale, expiration, and approval | Tracking list and expiration alerts |

### 14.3. Evaluating Sufficiency

Suppose the testing period has 420 accounts, while the system report shows only 390 accounts. The team must not immediately sample from the 390 records. First, determine whether the 30 missing accounts are service accounts, disabled accounts, accounts in another tenant, or data filtered out by mistake. Only after explaining and reconciling the variance can an appropriate population be established.

### 14.4. Evaluating Appropriateness

Signed minutes from an owner prove confirmation occurred, yet one must inspect the attached list, timestamp, scope, and specific decisions. If the minutes state "reviewed" without a permission list or remediation actions, they are insufficient to prove review content.

### 14.5. Conclusion

If the population is complete, reviewers hold authority, samples are chosen via an appropriate method, and deviations are handled with tickets and confirming logs, the team has grounds to conclude the control operated within the inspected scope and period. If 30 accounts remain unexplained, the conclusion must be qualified or supplemental evidence requested.

## 15. Example: Evidence for Backup and Recovery Control

A critical service requires daily data backups and scheduled restore testing.

Different types of evidence prove different aspects:

- task schedules and configurations prove backup schedule design;
- execution logs for each run prove tasks were executed;
- error reports and alerts prove exceptions were detected;
- remediation tickets prove errors were investigated and resolved;
- restore test reports prove data can be restored;
- drill results prove recovery times and sequences meet objectives.

A green dashboard only shows the state displayed at the time of viewing. It does not by itself prove backups are complete, unmodified, stored in an independent location, or successfully restored. Raw data, scope, and test results must be inspected.

## 16. Evidence Register

An evidence register helps the organization manage relationships between controls, testing requirements, evidence, and conclusions.

| Field | Content |
|---|---|
| Evidence ID | Unique identifier |
| Control ID | Control ID being evidenced |
| Objective/assertion | Objective or assertion to verify |
| Evidence description | Description of document or data |
| Source system | Originating system or provider |
| Scope/population | Scope, population, and total count |
| Period | Covered period |
| Collection date | Collection date and time |
| Collector/owner | Collector and owner |
| Method/query | Export method, query, filters, or sampling method |
| Version/hash | Version or integrity verification value if applicable |
| Quality assessment | Relevance, reliability, completeness, accuracy, timeliness |
| Finding/reference | Exceptions, conclusions, and record links |
| Storage/access | Storage location and access permissions |
| Retention | Retention period and review/deletion date |

### 16.1. Sample Metadata Template for Evidence

~~~text
Evidence ID:
Control ID:
Inspection objective:
Evidence description:
Source/system:
Provider:
Collector:
Date/time and time zone:
Period covered:
Scope/population:
Total record count:
Query/filter:
Sampling method:
Version/hash (if applicable):
Relevance assessment:
Reliability assessment:
Completeness assessment:
Accuracy/timeliness assessment:
Exceptions or limitations:
Supported conclusion:
Storage location:
Access permissions:
Retention period:
~~~

## 17. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Control owner | Define control objectives, ensure control operation, and provide evidence |
| Evidence owner/source owner | Ensure source data is complete, accurate, and traceable |
| Control performer | Create execution records, log results, and handle exceptions |
| Risk owner | Use evidence to assess risks and decide on treatment within authority |
| CISO/GRC | Define evidence requirements, monitor quality, and aggregate control status |
| IT/System administrator | Protect logs, configurations, permissions, and data traceability |
| Legal/Privacy | Advise on obligations, privacy, retention periods, and data sharing |
| Internal/External auditor | Independently assess evidence within assigned scope and criteria |

The evidence provider is not necessarily the final quality confirmer. For critical controls, an independent reviewer or reconciliation mechanism should exist to reduce the risk of unverified self-attestation.

## 18. Storage, Retention, and Traceability

Evidence must be stored in an organization-approved location with structure and traceability. Establish:

- naming rules and identifiers;
- folder or repository structure by control, period, and system;
- versioning and change history;
- permissions to view, download, modify, and delete;
- access logs;
- backup and recovery of the evidence repository;
- retention periods per policy and obligations;
- legal hold or preservation procedures during investigations/disputes;
- secure disposal upon expiration.

Evidence should not be kept forever without grounds; retaining too long increases data exposure risk and management costs. Conversely, deleting too early can destroy accountability or violate retention requirements. Retention periods must be determined with legal, compliance, and data owners.

## 19. Metrics for Tracking Evidence Quality

Organizations can monitor evidence quality and readiness through metrics:

| Metric | Interpretation |
|---|---|
| Evidence completeness rate | Percentage of mandatory evidence items fully provided |
| Evidence acceptance rate | Percentage of evidence accepted after quality checks |
| Evidence rejection rate | Percentage of evidence rejected or requiring supplementation |
| Timeliness | Percentage of evidence provided on schedule |
| Traceability | Percentage of evidence with clear source, period, collector, and control links |
| Exception closure | Percentage of deviations handled with verification evidence |
| Stale evidence | Count of outdated or no-longer-relevant evidence |
| Rework rate | Percentage of records requiring re-collection due to wrong scope or missing metadata |

A high metric does not automatically prove good quality. For example, high on-time delivery with irrelevant evidence still fails to support conclusions. Combine quantitative metrics with sample quality reviews.

## 20. Common Mistakes

- **Equating many documents with sufficient evidence:** large volume that fails to prove the objective. Link each document to an inspection question.
- **Using policies alone:** policies prove a rule was issued, not executed. Operating records are needed.
- **Using screenshots alone:** lacks provenance, scope, and history. Original records or traceable exports are needed.
- **Failing to verify the population:** samples drawn from an incomplete list. Reconcile totals and filter criteria.
- **Using wrong-period evidence:** current state used to conclude on the past. Appropriate history and timestamps are needed.
- **Failing to assess source reliability:** ad-hoc data or unclear modification rights treated as trustworthy. Check provenance and change controls.
- **Confusing design with operation:** process docs treated as evidence of active operation. In-period execution evidence is needed.
- **Interviews as sole evidence:** uncorroborated statements. Documents, logs, observations, or transaction checks are needed.
- **Failing to record sampling methodology:** others cannot reproduce it. Save population, selection method, and limitations.
- **Ignoring contradictory evidence:** conclusions suffer from confirmation bias. Investigate and document resolution of conflicts.
- **Failing to protect data:** evidence with sensitive info shared broadly. Minimize data and restrict permissions.
- **Failing to manage versions and retention:** outdated or modified evidence still in use. Metadata, history, and review triggers are needed.
- **Treating hashes as proof of accurate content:** hashes only detect changes post-generation. Verify source and accuracy separately.
- **Omitting conclusion limitations:** missing evidence interpreted as control pass. Accurately describe unverified scope.

## 21. Pre-Acceptance Checklist for Evidence

Before using evidence to draw conclusions about a control, reviewers can verify:

1. Does the evidence relate directly to the inspection objective and questions?
2. Are the originating source, provider, and collector identified?
3. Does the evidence cover the right system, environment, population, and period?
4. Are total counts, filters, queries, and excluded records explained?
5. Is the data accurate, up-to-date, and consistent with other sources?
6. Can authenticity, integrity, and change history be verified?
7. Does the evidence prove the specific design, implementation, or operation under test?
8. Is the sampling method appropriate and reproducible?
9. Have exceptions and contradictory evidence been investigated?
10. Is the evidence protected and shared under proper permissions?
11. Can others trace from the conclusion back to the source records?
12. Have limitations and levels of uncertainty been stated?

If evidence fails an important attribute, request supplementation, seek an alternative source, or qualify the conclusion. Never accept evidence merely because it was submitted on time.

## Conclusion

Control evidence supports reliable conclusions only when it is both sufficient in scope and quantity and appropriate in relevance, reliability, accuracy, timeliness, authenticity, and integrity. Organizations must start from the control objective, determine sources and populations, collect with metadata, verify quality, address exceptions, protect data, and store traceably. When evidence is managed through a consistent process, an enterprise can accurately assess control effectiveness, determine residual risk, and justify decisions on verifiable grounds.
