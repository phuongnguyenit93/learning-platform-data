# Control evidence

In information security risk governance, an organization may publish policies, deploy tools, and assign owners for many controls. However, merely having a control name in an inventory or a verbal confirmation that a control is operating is insufficient to prove the control meets its objective. The organization needs evidence showing that the control is properly designed, implemented across the right scope, and operating effectively over the evaluation period.

**Control evidence** is verifiable information collected and retained to support conclusions about the objective, design, implementation, operation, and effectiveness of a control. Evidence can take the form of documents, configurations, logs, transaction records, test results, direct observations, or attestations from accountable parties. The value of evidence depends on relevance, reliability, completeness, timeliness, and traceability.

This lesson covers how to define evidence requirements, select sources, collect and verify quality, record outcomes in control records, and manage evidence to support risk assessments, audits, and information security improvements.

## 1. What is control evidence?

Control evidence is data or information enabling an assessor to verify an assertion about a control. For example, if a control requires every administrative account to have multi-factor authentication (MFA) enabled, evidence may include the in-scope account list, MFA configuration, exception reports, authentication logs, and account test results.

Evidence must answer one or more questions:

- Does the control have a clear objective designed to address the associated risk?
- Has the control been implemented on the right systems, data, users, and vendors?
- Did the control actually operate during the evaluation period?
- How were exceptions, errors, or failures detected and handled?
- Did control outcomes meet established criteria?
- Who executed, who reviewed, when, and over what scope?

A document may serve as evidence for one assertion without proving every aspect of a control. An MFA policy proves the organization mandated the requirement; it does not prove MFA was enabled for all accounts or successfully enforced on every sign-in session.

## 2. Why is control evidence needed?

Evidence moves an organization from assertions to substantiated conclusions. Systematic evidence management supports:

1. **Verifying control effectiveness:** checking whether the control meets its objective and scope.
2. **Assessing residual risk:** determining how much risk reduction can legitimately be credited to the control.
3. **Supporting decision-making:** giving risk owners, leadership, and approvers information when choosing to treat or accept risk.
4. **Serving audits and compliance:** enabling independent assessors to reproduce scope, methods, results, and rationale.
5. **Detecting deviations:** identifying non-functioning controls, overdue exceptions, omitted scope, or unreliable data.
6. **Tracking improvements:** comparing results across periods and verifying corrective actions achieved their goals.
7. **Clarifying accountability:** establishing who created, approved, reviewed, and is accountable for information.

Without evidence, an organization struggles to distinguish genuinely effective controls from paper controls. This can lead to understating residual risk or accepting risks based on unverified assumptions.

## 3. Evidence tied to design, implementation, and operation

When assessing controls, at least three dimensions must be distinguished. Each requires appropriate types of evidence.

| Dimension | Question | Example evidence |
|---|---|---|
| Design | Is the control designed to address the right risk and meet its objective? | Policies, standards, control descriptions, process diagrams, entitlement matrices, configuration criteria |
| Implementation | Has the control been configured, applied, and covered the right targets? | System configurations, asset lists, account lists, deployment records, contracts and handover minutes |
| Operating effectiveness | Did the control operate consistently during the evaluation period? | Logs, scheduled run reports, tickets, transaction approvals, test results, exception-handling evidence |

For example, a quarterly access review control may have:

- Design: procedures specifying system scope, reviewers, evaluation criteria, and deadlines.
- Implementation: system and owner lists defined; tool configured to generate review campaigns.
- Operating effectiveness: records of review cycles, decisions to retain/revoke access, handling tickets, on-time completion evidence, and independent checks.

A control may be well-designed yet unimplemented; implemented yet inconsistently operated; or operated regularly yet poorly designed for the risk. Conclusions must state which dimension was tested and the limitations of the evidence.

## 4. Types of control evidence

No single type of evidence fits every control. Cross-check multiple sources when criticality requires it.

| Evidence type | Description | Example |
|---|---|---|
| Policies and procedures | Define objectives, responsibilities, frequency, and execution methods | Access management policy, change management procedure |
| Technical configurations | Active settings or applied parameters | MFA configuration, firewall rules, encryption policies |
| System logs | Records of events and actions inside systems | Sign-in logs, privilege change logs, backup logs |
| Automated reports | Tool-generated outputs from queries or schedules | Privileged account report, vulnerability report, configuration compliance report |
| Transaction records | Evidence of a specific action or decision | Change approval form, access provisioning ticket, incident handling record |
| Direct observation | Assessor observes the control activity during execution | Observing access provisioning or recovery drills |
| Interviews/attestations | Information from operators or owners | Confirming responsibilities, explaining exceptions, confirming scope |
| Test results | Evidence of control tested against defined criteria | Restore test results, access testing, alert testing |
| Third-party evidence | Information provided by vendors or independent organizations | Assurance reports, certifications, SLAs, vendor audit reports |
| Physical evidence | Records of control status at sites or equipment | Entry/exit logs, equipment inspection logs, camera records per policy |

Interviews are often useful for understanding processes, but verbal statements alone rarely prove a control operated. Use interviews to guide testing, then corroborate with configurations, logs, transaction records, or observation.

## 5. Criteria for evaluating evidence quality

Evidence is useful only when it directly supports the conclusion being drawn. Collectors should assess the following criteria:

### 5.1. Relevance

Evidence must relate to the control objective, scope, evaluation period, and assertion being verified. An MFA report from a test environment does not prove MFA is enabled in production. A successful backup report does not prove data is recoverable without restore testing.

### 5.2. Reliability

Understand how the evidence was generated, by which system or person, whether it can be modified, and whether source controls exist. Automated logs from protected, time-synchronized systems generally have higher reliability than manually entered spreadsheets, though configuration, scope, and log-modification permissions still need checking.

### 5.3. Completeness

Evidence must cover the entire scope under conclusion. A report showing only accounts with MFA enabled does not reveal whether any accounts were excluded from the query. Verify total account counts, list sources, filter criteria, and exception cases.

### 5.4. Timeliness

Evidence must match the evaluation period. A configuration screenshot from last year may not reflect the current state. For continuously changing controls, obtain sufficiently recent data or a continuous record spanning the full period.

### 5.5. Authenticity and integrity

There must be basis to confirm evidence comes from the stated source and was not altered outside controls. Use restricted access, digital signatures, hashes, timestamps, immutable storage, or appropriate version control.

### 5.6. Traceability and reproducibility

An assessor must know which control the evidence supports, where it came from, when and by whom it was collected, and which query or method was used. For automated reports, retain query parameters or generation instructions so results can be reproduced when needed.

### 5.7. Contextual sufficiency

A screenshot may show a configuration value yet lack system name, environment, timestamp, or operator. Evidence must carry enough context for others to understand what it proves and what it does not prove.

## 6. Completeness and reliability: do not equate volume with quality

A file with thousands of rows is not automatically good evidence. The organization must evaluate whether the evidence covers the right population, is representative, and is trustworthy.

For example, a control requires reviewing all privileged accounts quarterly. A report listing 90 reviewed accounts is insufficient to conclude without knowing whether the population is 90 or 120 accounts. Reconcile against independent inventories and verify whether service accounts, emergency accounts, vendor accounts, and disabled accounts are in scope.

Similarly, an email confirming “review completed” cannot replace decision records. Better evidence includes the entitlement list at review time, approvers, each permission retained or revoked, handling tickets, and completion confirmation.

When evidence is incomplete, state the limitations and investigate further. Do not turn lack of evidence into a conclusion that the control definitely failed; nor treat lack of evidence as proof that the control is effective. Conclusions must reflect exactly what was verified.

## 7. Planning evidence collection

Before requesting documents or exporting data, the assessor should determine what needs to be proven. This reduces collecting excessive irrelevant data and avoids missing key evidence.

An evidence collection plan should define:

1. **Control and objective:** control ID, linked risk, and outcome to achieve.
2. **Assertion to test:** design, implementation, operation, effectiveness, or multiple dimensions.
3. **Scope:** systems, environments, units, accounts, transactions, sites, and vendors.
4. **Evaluation period:** start/end dates or state snapshot date.
5. **Data sources:** source systems, owners, tools, and storage locations.
6. **Method:** document review, configuration inspection, sampling, observation, interview, or testing.
7. **Acceptance criteria:** conditions for concluding pass, fail, or needing follow-up.
8. **Preparer and reviewer:** responsibility for collection, verification, and result approval.
9. **Protection requirements:** data classification, access rights, encryption, masking, and retention periods.

Short plan template:

| Field | Example |
|---|---|
| Control | Quarterly privileged access review |
| Objective | Ensure privileged access aligns with duties and is approved |
| Assertion | Control operated completely in the most recent quarter |
| Scope | All production systems in the approved inventory |
| Evaluation period | Most recent quarter |
| Sources | IAM, CMDB, tickets, approval records |
| Method | Population reconciliation, sample checking, and revocation verification |
| Criteria | 100% of in-scope entitlements have decisions; inappropriate access handled per internal SLA |
| Owner | IAM; independent reviewer from risk governance/assurance |

## 8. Process for collecting and verifying evidence

### Step 1: Define the assertion to prove

Write a specific, testable assertion. For example: “All interactive human administrative accounts in production scope used approved MFA during the evaluation period.” This assertion is clearer than “MFA is deployed”.

### Step 2: Define population and scope

Retrieve the asset, account, or transaction inventory from an authoritative source. Define inclusion/exclusion criteria and special-case handling. Record source and extraction time.

### Step 3: Select appropriate evidence sources

Prefer sources that directly demonstrate control activity. For configuration assertions, inspect configurations. For assertions about operation over time, inspect logs or transaction records. For recovery capability assertions, require restore test results rather than backup job reports alone.

### Step 4: Collect using defined methods

Request data or run controlled queries. Record collector, timestamp, source system, filters, queries, and format. For observations or interviews, record participants, content, and context.

### Step 5: Verify source and integrity

Verify source identity, access rights, timestamps, versions, and modifiability. Where appropriate, compute hashes or save read-only exports to detect later alterations. Never alter source data to make evidence look more complete.

### Step 6: Reconcile and cross-check

Compare independent sources. For instance, reconcile the IAM account list against the system catalog and authentication logs; reconcile change tickets against deployment logs; reconcile backup reports against restore test results.

### Step 7: Analyze deviations and exceptions

Identify missing, late, non-compliant, or unsubstantiated items. Distinguish data errors, query errors, approved exceptions, and genuine control failures. Every exception needs an approver, rationale, scope, expiration date, and compensating measures if required by procedure.

### Step 8: Conclude and independently review

Evaluate evidence against defined criteria. Conclusions may be pass, partial pass, fail, or insufficient evidence per organizational methodology. Reviewers verify reasonableness, scope, and rationale before approval.

### Step 9: Retain and link records

Store evidence alongside control ID, evaluation period, outcome, findings, and actions. Ensure authorized personnel can retrieve it and follow how the conclusion was reached.

## 9. Sampling evidence

When populations are large, assessors may sample instead of checking every element. Sampling requires a clear method and scope. Samples must align with the objective, risk, and required confidence level.

Common sampling approaches:

- **Random sampling:** every element in the population has a defined chance of selection; suited to reducing selection bias.
- **Risk-based sampling:** prioritizes privileged accounts, critical systems, emergency changes, or transactions with anomalous indicators.
- **Stratified sampling:** divides the population into groups such as system, unit, privilege level, or transaction type, then samples within each group.
- **Full-population testing:** applied when populations are small, controls are critical, or deviations carry severe consequences and full testing is feasible.

When sampling, record:

1. Population and source used to generate it.
2. Selection criteria, method, and sample size.
3. Time period and covered groups.
4. Inspection results per element and exceptions.
5. Limitations when extrapolating from sample to population.

No single sample size fits every control. Size and method depend on control frequency, risk level, expected deviation rate, desired confidence, and applicable assessment rules. If deviations appear in a sample, evaluate root cause, spread, and whether to expand the sample or test the full population.

## 10. Example: evidence for privileged account MFA control

An organization mandates that all accounts with administrative access to production environments must use MFA. The control runs continuously and is reviewed monthly.

### 10.1. Assertion to test

“All human and interactive administrative accounts within production scope are protected by an approved MFA method during the evaluation period; all exceptions are documented, approved, and time-bound.”

### 10.2. Evidence to collect

| Evidence | Purpose | Checks to perform |
|---|---|---|
| MFA policy and standard | Verify requirements and scope | Version, effective date, account groups, allowed exceptions |
| Privileged account inventory | Establish population | Reconcile IAM, management systems, CMDB, and vendor accounts |
| MFA configuration | Verify implementation | Which accounts are enabled/disabled, methods used, any excluded groups |
| Authentication logs | Verify operation | Successful/failed logins, MFA method, bypass or recovery events |
| Exception list | Verify exception control | Rationale, approver, compensating measures, expiration date, status |
| Remediation tickets | Verify deviation handling | Detection time, handler, result, and re-verification |
| Test results | Verify enforcement | Attempt access on in-scope accounts and confirm MFA is prompted |

### 10.3. How to reconcile

First, pull the privileged account list from IAM and reconcile against the production system catalog to find omitted accounts. Next, inspect MFA configurations across the full population or an appropriate sample. Then, cross-check period logs to verify enforcement actually occurred. Finally, inspect each exception and remediation ticket.

If configuration reports show 98% of accounts have MFA enabled, you cannot conclude the control passes if policy requires 100% and the remaining two percent are privileged accounts without compensating controls. Determine whether those accounts are in scope, hold valid exceptions, and what risk arises.

### 10.4. Illustrative conclusion

Suppose the organization discovers three vendor accounts with administrative privileges missing from the IAM report. Two have MFA enabled, while one does not and lacks an approved exception. An appropriate conclusion is that the control has a population completeness gap and at least one non-compliant case. Open a corrective action, verify the scope of other accounts, and re-assess residual risk.

Do not simply write “MFA achieved 98%” while ignoring accounts missing from the data source. Population completeness is a vital part of the conclusion.

## 11. Evidence for common control domains

| Control domain | Commonly used evidence | Verification notes |
|---|---|---|
| Access management | Account lists, entitlement matrices, approvals, logs, review records | Reconcile population and check actual permissions |
| Change management | Tickets, approvals, test results, deployment logs, rollbacks | Check emergency changes and out-of-process changes |
| Vulnerability management | Scan reports, classifications, SLAs, patching tickets, rescan results | Check omitted assets and overdue vulnerabilities |
| Backup and recovery | Backup schedules, job logs, copy lists, restore tests | Job success does not prove successful recovery |
| Monitoring and response | Alert rules, logs, incident tickets, on-call schedules, drill results | Verify alerts are handled within deadlines |
| Encryption and key management | Encryption configs, key inventories, access rights, key usage logs | Verify key lifecycle, privilege separation, and recovery |
| Physical security | Access logs, badge lists, visitor logs, camera checks | Check integrity and retention periods |
| Vendors | Contracts, SLAs, assurance reports, periodic reviews, incident logs | Verify service scope and report coverage period |
| Training and awareness | Target rosters, content, completion status, quizzes | Course completion alone does not prove behavior changed |

## 12. Managing digital evidence and traceability

Digital evidence can be generated across many systems and change continuously. Organizations must ensure source, timestamp, scope, and handling history can be established.

Metadata that should be recorded alongside evidence:

- Unique evidence ID and linked control ID.
- Source system name, environment, and owner.
- Collector, provider, and collection timestamp.
- Data coverage period and time zone if relevant.
- Query, filters, report version, or export method.
- Hash or integrity verification mechanism when needed.
- Storage location, classification, access rights, and retention period.
- History of review, approval, supplementation, or replacement.

For logs, inspect time synchronization, administrative privileges, retention policies, completeness, and tamper/delete capability. For screenshots, retain system name, environment, timestamp, and executor. Standalone screenshots can help but generally require corroboration against source data.

### 12.1. Cryptographic hashes and immutable storage

Cryptographic hashes help detect whether a file was altered relative to the version recorded when the hash was computed. However, a hash does not independently prove origin, content accuracy, or that the file originated from a valid system. Combine with access controls, timestamps, signatures, or source confirmation procedures when appropriate.

Immutable storage or tamper-resistant mechanisms can enhance preservation of logs and records. Adoption must weigh cost, retrievability, privacy, retention periods, and sensitive-data handling workflows.

## 13. Protecting data within evidence

Control evidence may contain personal data, credentials, IP addresses, internal configurations, architecture diagrams, customer details, or vulnerability specifics. Over-collection or misdirected sharing creates additional risk.

Management principles include:

1. **Minimal collection:** capture only data needed to substantiate the assertion.
2. **Classification and labeling:** define sensitivity level and handling requirements.
3. **Access restriction:** grant access only to those with a job need; review rights periodically.
4. **Data masking or pseudonymization:** when real values are unnecessary, use masked or pseudonymized data while preserving testability.
5. **Encryption at rest and in transit:** apply measures commensurate with sensitivity.
6. **Time-bound retention:** comply with legal, contractual, investigative, and organizational policies.
7. **Secure disposal:** when retention expires and no hold applies, delete or destroy per approved procedures.

Do not send full logs, account lists, or configuration images over unapproved channels merely for assessment convenience. Masked extracts excluding unrelated data may be provided as long as sufficient information remains for verification.

## 14. Evidence from vendors and third parties

Many controls are partially or wholly operated by vendors. Organizations may use assurance reports, certifications, audit results, or service attestations, but must verify scope and limitations.

When reviewing third-party reports, ask:

- Which services, legal entities, locations, and systems does the report cover?
- Does the evaluation period overlap or cover the period the organization needs to verify?
- Do the control criteria and objectives align with the organization's requirements?
- Are there any exceptions, findings, or qualified opinions?
- Are subservice organizations in scope, and what method handles those dependencies?
- Are there bridge letters or evidence of material changes after the reporting period?
- Which complementary user entity controls must the organization itself operate?

An independent certification or report does not automatically prove every organizational requirement is met. Accurately determine service scope, coverage period, criteria, and remaining customer responsibilities.

## 15. Control conclusions and handling findings

After testing, the assessor must draw a clear conclusion rather than merely listing received documents.

A conclusion structure may include:

| Element | Content |
|---|---|
| Assertion | What is being tested? |
| Scope and period | Which systems, objects, and timeframe? |
| Method | Document review, config inspection, sampling, observation, or testing? |
| Evidence | Which sources were collected and verified? |
| Result | Pass, partial pass, fail, or insufficient evidence per applied methodology |
| Deviations | Description of cases, scope, causes, or limitations discovered |
| Impact | Which risks or obligations are affected by control failure? |
| Actions | Owner, measures, deadline, and completion criteria |
| Review | Verifier and conclusion approval date |

When deviations are found, distinguish:

- Control is not appropriately designed.
- Control is designed but not yet implemented.
- Control is implemented but fails to operate properly or cover full scope.
- Evidence is insufficient to conclude, even though control failure is not confirmed.
- Approved exception, though validity, expiration, and compensating measures need evaluation.

These cases lead to different actions. If evidence is lacking, supplement data or perform testing. If the control failed, execute corrective actions and re-assess residual risk. If design is inadequate, redesign the control rather than merely telling operators to comply better.

## 16. Evidence records and storage structure

Organizations should manage evidence by control ID and evaluation period so records can be retrieved, compared, and traced historically. An evidence register entry may include:

| Field | Content |
|---|---|
| Evidence ID | Unique identifier |
| Control ID | Supported control ID |
| Control objective | Control objective |
| Assertion | Assertion to prove |
| Evidence description | Description of content and evidence type |
| Source/system | Originating source and related system |
| Scope/period | Scope and data coverage period |
| Collected by/at | Collector and timestamp |
| Method/query | Method, query, filters, or observation approach |
| Integrity/reference | Hash, version, path, or storage reference |
| Sensitivity/access | Data classification and authorized access groups |
| Review result | Inspection result and deviations |
| Reviewer/approval | Reviewer and approver |
| Retention/disposition | Retention period and end-of-life handling |

Separate originals, working copies, and masked versions if required by procedure. Never overwrite original evidence when updating results; save new versions and change history. Storage paths should be stable with managed access rights.

## 17. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Control owner | Defines objective, scope, frequency, and ensures control operation |
| Control operator | Executes activities, generates, and retains evidence per procedure |
| System/data owner | Provides source data, confirms scope, and protects information |
| Risk governance | Links evidence to scenarios, residual risk, appetite, and treatment plans |
| Information security team | Guides technical requirements, verifies configurations, and specialized controls |
| Assurance/audit function | Independently evaluates methods, evidence, and conclusions per assigned scope |
| Vendor manager | Collects, reviews, and tracks third-party evidence |
| Legal/compliance/privacy | Advises on obligations, access rights, retention, and evidence sharing |
| Approver | Reviews material findings, exceptions, and risk acceptance decisions per authority |

The control operator typically generates evidence; the reviewer needs enough independence to check reasonableness. For critical controls, avoid having the same person create, verify, and approve results without additional checks.

## 18. Metrics for tracking evidence quality

Several indicators help organizations monitor evidence readiness and quality:

- Percentage of critical controls with complete evidence in the period.
- Percentage of evidence collected on time.
- Percentage of records with clear source, timestamp, scope, and collector.
- Number of population completeness or reporting scope deviations.
- Percentage of evidence requiring re-collection due to source or query errors.
- Number of repeat findings caused by controls lacking operating evidence.
- Average time to furnish evidence upon request.
- Percentage of corrective actions verified by independent evidence.

Metrics require definitions, denominators, data sources, and measurement frequencies. Do not use document counts or screenshot counts as a direct proxy for quality. A small set of direct, complete, trustworthy evidence can be far more valuable than a large repository unconnected to control objectives.

## 19. Common mistakes

- **Using policies as operating evidence:** policies show requirements were defined, not that controls were executed.
- **Relying solely on screenshots:** images may lack context, source, timestamp, and integrity; corroborate with source data.
- **Not verifying the population:** reports may omit accounts, systems, or transactions outside filters.
- **Collecting wrong-period evidence:** stale evidence does not reflect status during the evaluation period.
- **Relying solely on interviews:** verbal confirmations must be backed by records, logs, configurations, or appropriate testing.
- **Confusing backups with recoverability:** successful backup logs do not prove data can be restored.
- **Not saving queries and filters:** subsequent assessors cannot reproduce reports or verify scope.
- **Ignoring exceptions:** accounts, systems, or vendors excluded from reports may carry major risks.
- **Sampling without methodology:** convenience samples may skip high-risk groups and fail to represent the population.
- **Failing to protect evidence data:** logs and configuration screenshots can expose sensitive info or credentials.
- **Not linking to conclusions:** storing documents without stating which assertion they support makes records hard to use.
- **Marking a control passing without sufficient evidence:** insufficient evidence must be recorded accurately and investigated further.

## 20. Self-check exercise

An organization states that all production changes must be approved prior to deployment, tested, and have a rollback plan. During the evaluation period, the control team provides a spreadsheet of 40 changes and a manager's email confirming “all changes were approved.” There is no complete population list from the change management system and no deployment logs.

Assess evidence quality and propose next testing steps:

1. Which assertions do the current spreadsheet and email prove?
2. Which points regarding completeness, reliability, and timeliness remain unverified?
3. Which additional evidence sources must be collected?
4. If sampling, how should the population and method be defined?
5. How should the interim conclusion be recorded?

**Suggested answer:**

- The spreadsheet may be a working list or summary, and the email is a management attestation; they do not prove all changes were logged and approved at the right time.
- It is unknown whether those 40 changes represent all production changes, which source produced the spreadsheet, whether it is editable, when approvals occurred relative to deployments, and whether emergency changes were included.
- Pull the full population from the change management system and reconcile against deployment logs, pipelines, configuration management systems, and tickets. Inspect record samples to verify pre-deployment approvals, test results, and rollback plans.
- The population should be drawn from an appropriate independent source. Stratify by system, risk level, or change type; prioritize testing emergency and high-impact changes. Record method, sample size, and extrapolation limits.
- The initial conclusion should be “insufficient evidence to confirm operating effectiveness across the full scope,” while requesting supplemental data and testing. Do not conclude the control passes based solely on an email confirmation.

## 21. Connecting control evidence to the risk governance lifecycle

Control evidence bridges design, operation, and governance decisions. When collected properly, evidence supports control verification, residual risk assessment, deviation detection, corrective action implementation, and audit substantiation.

```text
Identify risk and control objective
                ↓
      Design control and criteria
                ↓
    Implement and operate control
                ↓
      Collect control evidence
                ↓
 Verify source, scope, and quality
                ↓
    Conclude control effectiveness
                ↓
  Update residual risk and actions
                ↓
      Retain, monitor, audit
```

A strong evidence record shows which assertion is tested, where the evidence came from, what timeframe and scope it covers, who collected and reviewed it, what the outcome is, and what limitations remain. When an organization maintains this chain of information, control and risk decisions can be explained, re-verified, and improved over time.
