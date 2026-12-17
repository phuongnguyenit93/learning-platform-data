# Audit Evidence Process

Audit evidence is information collected and evaluated to support conclusions on whether governance, risk management, and controls are appropriately designed, implemented, and operating. In information security, evidence may include approved policies, risk assessment records, access permission lists, system logs, incident tickets, recovery test results, vendor contracts, or attestations from accountable owners.

A sound audit evidence process helps evaluators substantiate conclusions with information that has clear provenance, relevance, and sufficient reliability. The process also helps the organization protect sensitive data, avoid altering original evidence, trace who provided and processed evidence, and retain records for subsequent reviews and audits.

In the **SECURITY_GOVERNANCE_RISK** module, evidence management connects policy requirements with actual operations: the organization must not only assign responsibilities and risk responses, but also prove that decisions, controls, and actions occurred. This lesson presents the process from planning through end-of-retention handling.

## 1. What is audit evidence?

Audit evidence is the information used by an evaluator to form judgements and conclusions against defined objectives, criteria, and scope. Evidence must help answer a specific question, such as:

- Was the access control policy approved under proper authority and is it still in effect?
- Was employee access granted based on valid requests and approvals?
- Are privileged accounts reviewed at the prescribed frequency?
- Was vendor risk assessed before the service processed data?
- Were backups tested for restoration and were findings addressed?
- Were risk acceptance decisions properly authorized, time-bound, and reviewed?

Evidence is not limited to documents supplied by the audited unit. It can come from systems, direct observation, independent confirmation, sample testing, or data analysis. Evaluators must examine information quality, the context in which it was generated, and its link to audit criteria.

Distinguish among:

- **Audit evidence:** information used to support conclusions.
- **Audit documentation (workpapers):** records maintained by the audit team documenting objectives, procedures, samples, reviewed evidence, analysis, and conclusions.
- **Operational records:** records generated during day-to-day operations, such as tickets, approval logs, or access review reports. Operational records can become audit evidence when relevant to the objective and verified.

The mere existence of a document does not prove a control is effective. Policies describe what the organization requires; minutes, logs, and test results demonstrate that requirements were executed in practice.

## 2. Principles for managing evidence

The process must ensure evidence is collected purposefully, handled responsibly, and preserved without degrading reliability.

Core principles:

1. **Relevant to objective:** collect only information needed to answer audit questions.
2. **Sufficient and appropriate:** quantity and quality of evidence must support the conclusion.
3. **Clear provenance:** record the providing system, individual or unit, timestamp, and collection method.
4. **Preserve integrity:** avoid altering original sources; any extraction, filtering, transformation, or redaction must be logged.
5. **Traceable:** each piece of evidence carries a reference ID linking to criteria, audit procedures, and conclusions.
6. **Secure and minimized:** collect only necessary data, restrict access, and redact information not required for the objective.
7. **Objective:** distinguish observed facts from provider explanations and evaluator judgements.
8. **Controlled retention:** define retention duration, storage location, access rights, and end-of-retention disposal.

Control rigor should match evidence sensitivity. An internally public policy may require only version and source tracking. Evidence containing personal data, sensitive logs, or material usable in dispute investigations requires stricter access controls and chain-of-handling history.

## 3. Common evidence types in information security audits

Each evidence type has distinct strengths and limitations. Evaluators should select sources suited to the question being answered.

| Evidence type | Examples | Can support conclusions on |
|---|---|---|
| Governance documents | Policies, standards, procedures, approval decisions | Design, authority, and established requirements |
| Transaction records | Access provisioning tickets, change approvals, exception requests | That a specific activity was requested and processed |
| System logs | Login logs, permission changes, administrative events | System-recorded activity over a period of time |
| Control reports | Access review reports, vulnerability reports, backup reports | Control execution outcomes or monitoring activities |
| Configurations and exports | Account lists, MFA settings, asset inventories | State at the time of extraction |
| Direct observation | Observing operations, workflows, or physical conditions | How activities occurred at the moment of observation |
| Inquiry and confirmation | Owner explanations, vendor attestations | Context, accountability, and details requiring further corroboration |
| Testing or reperformance | Restore tests, privilege checks, reperforming a control step | Effectiveness of part of a design or operation |
| Third-party evidence | Assurance reports, certifications, independent assessment results | Controls evaluated externally within a defined scope |

One type of evidence should not be assumed universally superior to all others. Value depends on the question, source generation, controls over the source, and verifiability. Inquiry is helpful for understanding processes but generally requires corroboration with records or observation. Screenshots show point-in-time state but rarely prove an entire control cycle.

## 4. Linking evidence to audit criteria and objectives

Before requesting documents, evaluators must clarify what they intend to conclude. Otherwise, collection easily turns into a long list of files that fail to answer the core issue.

An audit objective should be translated into specific criteria and test questions.

Example for access review controls:

- **Objective:** determine whether access rights are appropriately reviewed and adjusted.
- **Criteria:** internal policy or standard requires system owners to review access periodically and remediate unneeded privileges.
- **Test questions:** do in-scope systems have complete permission lists; are reviews performed on schedule; do reviewers hold proper authority; are inappropriate privileges revoked?
- **Expected evidence:** system inventory, account lists, review schedule, owner sign-offs, revocation tickets, and change logs.

A mapping matrix can be built:

| Objective / criteria | Audit question | Expected evidence | Test procedure |
|---|---|---|---|
| Access is approved | Does each permission have rationale and proper approval? | Tickets, approvals, permission lists | Sample and reconcile users, roles, privileges, and approvals |
| Periodic review | Do owners review on schedule? | Schedules, minutes, review sign-offs | Reconcile required review periods against completed reviews |
| Access revocation | Are unneeded permissions handled? | HR change lists, revocation tickets, logs | Trace sample from change event to permission status |
| Privileged access | Are sensitive rights under enhanced control? | Privileged account lists, approvals, logs | Verify owner, purpose, approval, and periodic review |

Each collected piece of evidence should map to at least one criterion or procedure. If it is unclear which conclusion a piece of evidence supports, reconsider whether it is actually needed.

## 5. Planning evidence collection

Collection planning defines scope, sources, providers, timelines, and verification methods. Planning must align with risk level and audit objectives.

Before starting, define:

- Scope of units, systems, processes, and time periods.
- Objectives, criteria, and material risks to test.
- Which controls require design, implementation, or operating assessment.
- Evidence sources and authorized providers.
- Sensitive data likely to appear and protective measures.
- Testing methods: document review, inquiry, observation, sampling, or reperformance.
- Sample sizes and selection approach.
- Delivery deadlines, communication focal points, and handling of missing data.
- Storage location and access controls for audit records.

An evidence plan should show the linkage among questions, sources, procedures, and expected outputs. An audit matrix or audit program can be used to manage this.

## 6. Submitting evidence requests

Evidence requests must be specific so providers understand exact scope and avoid over- or under-delivering.

A sound request should specify:

1. Request ID and linked audit objective.
2. Name of the required document, dataset, or record.
3. Requested system, unit, and timeframe.
4. Desired format and required data fields.
5. Extraction method or authoritative source if needed.
6. Due date and recipient.
7. Classification level and secure transmission channel.
8. Response procedure if information does not exist or cannot be provided.

For example, a generic request like "send account list" is too vague. A more specific request is: "Provide the list of accounts with active access to the HR management system as of the audit period cutoff date, including account ID, status, account type, permission group, owner, and extraction timestamp. Specify any filters applied and any systems or environments excluded."

Do not request passwords, secret keys, active tokens, or personal data unnecessary for testing. If an authentication mechanism must be verified, use redacted configurations, governance reports, or appropriate test outputs.

If a unit cannot provide evidence, document the reason, confirming person, impacted scope, and alternative options. Absence of a record must not be automatically treated as conclusive proof that a control never operated; investigate whether alternative sources exist or whether a record-keeping issue occurred.

## 7. Collecting evidence by method

### Document review

Check title, ID, version, effective date, owner, approver, scope, and revision history. Verify the document is the official version or extracted from a controlled repository. A draft or copy of unknown provenance must not be treated as active policy.

### System data collection

Record the source system, extractor, timestamp, timezone, filters, scope, format, and any data transformations. If data is exported to spreadsheets, preserve filtering or processing steps so others can reproduce results.

### Direct observation

Record date and time, location or environment, participants, observed steps, and observation limitations. Observation reflects only what occurred during that window; it does not by itself prove the activity was sustained across the entire audit period.

### Inquiry (interviews)

Record interviewee, role, date and time, topic, key responses, and documents to corroborate. Distinguish facts the interviewee knows directly from secondhand information. Where conclusions carry major weight, corroborate events or obtain independent evidence.

### Testing and reperformance

Define procedure, sample, test conditions, performer, expected result, and actual result. Do not alter production systems outside approved scope. If testing could affect services or data, coordinate with the system owner and use appropriate environments, windows, and safeguards.

## 8. Verifying integrity and provenance

Evidence must be traceable to its originating source. Upon receipt, evaluators should log:

- Providing individual or system.
- Date/time received and transmission method.
- File name, format, size, or record ID.
- Data scope and period covered.
- Relevant filters, parameters, or extraction queries/commands.
- File condition and any authorized post-receipt processing.
- Recipient and storage location.

For high-criticality electronic data or material likely to be disputed, organizations may use hash values to verify whether a file changed between storage or handoff events. Hashing only verifies consistency of the dataset copy; it does not prove the original source data was accurate or complete.

Keep source files read-only where appropriate and perform analysis on working copies. If decompression, normalization, filtering, redaction, or format conversion is necessary, document the actions and preserve traceability back to the original.

For evidence supporting incident investigations, disputes, or strict preservation requirements, apply a formal chain-of-custody process. This record logs each collection, access, copy, transfer, storage location, and accountable custodian. Not every routine audit document requires full forensic chain-of-custody; control rigor must fit the nature and risk of the evidence.

## 9. Evaluating evidence quality

Before using evidence to draw conclusions, evaluate whether it is strong enough to support the finding.

| Criterion | Check question |
|---|---|
| Relevance | Does the evidence answer the question or support the criterion under review? |
| Completeness | Are scope, period, systems, or data fields missing? |
| Reliability | Is the originating source trustworthy, controlled, and verifiable? |
| Accuracy | Is the data correct, consistent, and free from extraction distortion? |
| Timeliness | Does the evidence fall within the audit period and reflect the relevant state? |
| Authenticity | Is there basis to verify provenance and creator or approver? |
| Traceability | Are reference ID, source, timestamp, and handling history recorded? |
| Integrity | Are there signs of unexplained alteration or data loss? |

Examples of limitations:

- A screenshot can show a state at a moment in time, but does not necessarily reflect the full period or change history.
- A point-in-time account export may not represent activity across the entire audit period.
- Vendor self-attestations can be useful but require examining supporting evidence and degree of independence.
- Meeting minutes can prove a topic was discussed, but do not necessarily prove actions were executed.
- An approved policy proves a requirement was established, but does not prove employees complied with it.

When evidence is insufficiently reliable, request supplementary sources, verify independently, expand the sample, or restrict conclusion scope. Never fill gaps with assumptions.

## 10. Sampling and determining test scope

In many audits, testing every transaction or account is impractical. Evaluators may select samples based on risk, objectives, and population characteristics.

Before sampling, define:

- **Population:** the entire set of items eligible for selection, e.g., all access grant requests during the period.
- **Sampling unit:** a transaction, account, system, vendor, or review cycle.
- **Period:** the timeframe under inspection.
- **Selection method:** random, risk-based, value-based, transaction-type, or hybrid.
- **Sample size:** determined by objective, risk level, required confidence, and population traits.
- **Exception handling:** expanding the sample, performing extra checks, or assessing impact when deviations appear.

For example, when testing access rights, a sample may include privileged accounts, transferred employees, vendor accounts, and routine user accounts. Selection criteria must fit the objective and be documented. To draw statistical conclusions about an entire population, appropriate statistical sampling methods must be used, with careful attention to extrapolation limits.

No single fixed sample size fits every audit. Selecting too few items risks missing issues; baseless sampling risks drawing false conclusions about the population.

## 11. Reconciling and handling conflicting evidence

Multiple sources may provide differing facts. For instance, a system owner confirms all permissions were reviewed, yet an account export directly from the system reveals accounts with no owner.

When contradictions arise:

1. Document the exact sources and discrepancies.
2. Check timestamps, scope, and generation methods of each source.
3. Verify whether sources describe the same system, period, or definitions.
4. Request explanation from the accountable party.
5. Collect supplementary sources or run independent checks.
6. Record verification outcomes and any parts that remain inconclusive.

Never selectively pick a source that matches an initial hypothesis. Equally, never discard unfavorable evidence solely because the provider disagrees with the outcome. If conflicts remain unresolved, the report must state the limitation and its impact on conclusions.

## 12. Managing third-party evidence

In information security risk governance, organizations frequently rely on cloud providers, SaaS vendors, data centers, data processors, or security service providers. Third-party evidence must be evaluated against actual scope and shared responsibilities.

When receiving reports or certifications, verify:

- Issuing body and independence of the assessing firm.
- Covered services, legal entities, locations, and systems in scope.
- Reporting period or certification validity dates.
- Exceptions, findings, and assessor opinions.
- Subservice organizations or supporting services mentioned.
- Complementary user entity controls (CUECs) that customers must operate themselves, if stated.
- Any gap between the report period and current audit period.
- Any material changes occurring after the report date.

For example, a cloud provider's control report may cover underlying infrastructure while excluding account configuration, access permissions, data classification, or customer-managed applications. The organization must verify its own side of shared responsibilities.

Do not treat a familiar-sounding certification or report name as sufficient evidence for every service offered by a vendor. Verify exact scope and examine exceptions relevant to the services actually used.

## 13. Security and privacy when handling evidence

Audit evidence may contain personal data, financial details, system architecture, access logs, vendor records, or sensitive configuration details. Collection and storage must adhere to need-to-know principles and data protection requirements.

Practical measures:

- Request only data fields required for audit objectives.
- Prefer masked, pseudonymized, or aggregated data where still sufficient for testing.
- Use organization-approved transmission channels.
- Restrict access by role and duration.
- Protect files using appropriate storage controls, access logging, and backups as needed.
- Never include passwords, secret keys, or active tokens in audit records.
- Do not store evidence on unauthorized personal devices or repositories.
- Notify and respond immediately if evidence is misdirected, lost, or accessed without authorization.

If redaction is needed, retain the protected source copy and record how the working copy was redacted, by whom, and why. Redaction must not strip fields required for evaluation.

## 14. Maintaining an evidence register

An evidence register is a catalog tracking requests, receipt, status, quality, and storage location of each piece of evidence. Each item should carry a unique ID linking it to audit procedures and findings.

Reference fields:

| Field | Purpose |
|---|---|
| Evidence ID | Unique reference identifier |
| Audit objective/control | Supported objective or criterion |
| Evidence description | Description of content |
| Source/provider | System, unit, or providing person |
| Period/scope | Timeframe and scope of data |
| Date received/collected | Timestamp of receipt |
| Collector | Person who collected it |
| File reference/location | File name or controlled repository path |
| Extraction/filter | Extraction method, filters, and parameters |
| Classification | Classification level and protection requirements |
| Integrity/validation | Integrity check and verification method |
| Status | Requested, received, supplementation needed, verified, or rejected |
| Workpaper reference | Link to working papers |
| Conclusion/use | Conclusion or procedure using the evidence |

Example:

| Evidence ID | Description | Source | Scope | Status |
|---|---|---|---|---|
| EV-AC-001 | HR system account list | IAM system | At period cutoff | Received; population verification pending |
| EV-AC-002 | Quarterly access review minutes | System owner | Audited quarter | Version verified |
| EV-AC-003 | Access revocation tickets for transferred staff | ITSM | Transaction sample | Reconciled against logs |
| EV-AC-004 | Privileged account report | Admin tool | All in-scope systems | Needs extraction filter clarification |

The register should be updated upon new requests, file receipt, status changes, verification, usage, or end of retention. Avoid placing confidential details directly inside tracking sheets when storing a pointer to a controlled repository suffices.

## 15. Analyzing evidence and forming findings

After collection, evaluators must link facts to criteria and determine impact. A finding typically contains:

- **Criteria:** requirement or benchmark used for evaluation.
- **Condition:** what observations or evidence show actually occurred.
- **Cause:** reason leading to the condition, where sufficiently substantiated.
- **Effect/risk:** actual consequences or potential impact on objectives.
- **Recommendation:** action needed to address the cause and reduce risk.

Example:

- **Criteria:** access rights must be reviewed by system owners at the defined frequency.
- **Condition:** within the tested sample, several privileged accounts lacked review confirmation for the respective period.
- **Cause:** review accountability between operations and business owners was unclear; reports excluded vendor accounts.
- **Effect:** unneeded privileges may persist, increasing unauthorized access risk.
- **Recommendation:** assign one overall accountable owner, incorporate vendor accounts into the review population, track exceptions, and verify revocations.

Do not infer causes when evidence only demonstrates the condition. Cause can be recorded as "undetermined" or further analysis requested. Findings must distinguish verified facts from potential risks.

## 16. Discussing and confirming evidence with the audited unit

Before finalizing findings, discuss them with the relevant unit to validate facts, scope, and context. The goal is to ensure accurate conclusions and allow the unit to provide supplementary evidence.

During factual confirmation:

- Present criteria, evidence, and interpretation.
- Give the unit an opportunity to confirm or respond regarding accuracy.
- Request supplementary records if new information emerges.
- Document responses, new evidence, and the audit team's evaluation.
- Preserve unresolved disagreements along with rationale and impact.
- Do not alter conclusions merely to reach consensus if evidence does not support the change.

A unit acknowledging receipt of a finding does not mean it agrees with the conclusion. The report should document responses or dissenting views if differences persist.

## 17. Storage, retention periods, and end-of-lifecycle handling

Audit evidence and records must be stored in a controlled repository per organizational retention policy, legal obligations, and applicable audit requirements.

Define:

- Official repository and folder structure or record IDs.
- Access rights, custodians, and authorization mechanisms.
- Retention periods by record type and applicable requirements.
- Integrity protection, recoverability, and access logging.
- Handling of working files, copies, and redacted files.
- Legal hold conditions suspending destruction during disputes, investigations, or preservation orders.
- Secure disposal methods when retention expires and disposal is permitted.

Do not apply one arbitrary retention period to all evidence types. Retention must follow organizational rules and applicable obligations. When retention is no longer required and no legal hold applies, data should be disposed of via an approved process.

Before closing the audit file, verify that all evidence referenced in workpapers exists, opens cleanly, is the right version, and has proper access controls. Unfulfilled requests or scope limitations must be documented in the conclusions.

## 18. End-to-end audit evidence process

A practical process can be organized into the following steps:

1. Define audit objectives, scope, and criteria.
2. Build an objective–criteria–evidence–procedure matrix.
3. Identify sources, providers, timeframes, and sampling methods.
4. Submit specific and secure evidence requests.
5. Receive, assign IDs, and update the evidence register.
6. Verify provenance, scope, integrity, and quality.
7. Conduct interviews, observations, sample testing, or reperformance.
8. Reconcile sources, resolve conflicts, and request supplements.
9. Analyze evidence, log findings, and link to criteria.
10. Validate facts with the audited unit.
11. Finalize conclusions, workpapers, and reports.
12. Archive, audit file completeness, and manage retention disposal per policy.

~~~mermaid
flowchart TD
    A[Define objectives and criteria] --> B[Build evidence matrix]
    B --> C[Submit request]
    C --> D[Receive and assign Evidence ID]
    D --> E[Verify provenance, scope, and integrity]
    E --> F{Evidence sufficient and appropriate?}
    F -->|No| G[Request supplement or alternate source]
    G --> D
    F -->|Yes| H[Test sample and reconcile]
    H --> I[Analyze results]
    I --> J[Confirm findings with audited unit]
    J --> K[Finalize conclusions and report]
    K --> L[Archive records and close audit]
~~~

Each step requires an accountable owner and verifiable output. If evidence falls short, document the gap and handling approach; never proceed to conclusions as though full verification occurred.

## 19. Practical example: Auditing the risk acceptance process

Suppose an audit reviews information security risk acceptance decisions over one year. The objective is to determine whether decisions had proper authority, valid rationale, and timely reviews.

**Step 1 — Define criteria:** internal rules require each decision to include risk scenario, rating, acceptance rationale, maintained controls, owner, approver, and review date.

**Step 2 — Define population:** obtain the register of in-scope risk acceptance decisions and reconcile it against the risk register to confirm completeness.

**Step 3 — Select sample:** select high-risk decisions, expiring decisions, vendor-related decisions, and a subset of routine decisions. Document selection methodology and extrapolation limits.

**Step 4 — Collect evidence:** request risk records, impact analyses, treatment plans, approval decisions, authority delegation basis, and review minutes.

**Step 5 — Test:** verify approvers against delegation authority; confirm decision content matches the exact record version; check effective dates, durations, and review evidence.

**Step 6 — Reconcile operations:** verify whether controls cited in the record actually operate and have evidence. If decisions rely on compensating controls, test those controls rather than merely reading descriptions.

**Step 7 — Record findings:** if decisions expired without review, state criteria, inspected records, condition, and impact. Do not conclude all decisions are invalid if the sample does not support that generalization.

**Step 8 — Report and archive:** link every conclusion to an Evidence ID, state limitations, and store files with appropriate access controls.

This example shows evidence must support every component of a decision: which risk was accepted, by whom, under what authority, for how long, and whether conditions were maintained.

## 20. Practical example: Auditing backup and recovery controls

The objective is to determine whether critical data and services are backed up, monitored, and recovery-tested as required.

Evidence may include:

- Inventory of systems and data within backup scope.
- Approved backup policy, standards, and schedules.
- Backup job configurations or status reports.
- Success, failure, and alert logs.
- Tickets handling failed backup jobs.
- Recovery test plans, scenarios, and execution minutes.
- Post-restore data reconciliation results.
- Remediation actions and completion confirmations.

Evaluators must verify that reports cover the right systems and period rather than picking one successful run. If a summary report shows 100% success, inspect calculation logic, excluded jobs, and source data. For recovery tests, check whether restored systems or data met agreed recovery objectives.

If certain systems are excluded from backup scope, determine the rationale, approver, and residual risk. Do not treat having a backup configuration as sufficient evidence of recovery capability.

## 21. Common mistakes

- Collecting large volumes of documents without linking them to audit objectives and criteria.
- Accepting drafts or copies of unclear provenance as official documents.
- Relying on inquiry alone as the sole evidence for a critical control.
- Extrapolating point-in-time screenshots across an entire period without checking time and scope.
- Failing to record filters, parameters, or data extraction methods.
- Failing to establish the population prior to sampling.
- Using convenience samples to make conclusions across the entire population.
- Editing source files without retaining originals or processing history.
- Collecting sensitive data beyond audit necessity.
- Ignoring conflicting evidence or unfavorable responses.
- Using vendor reports without verifying scope, period, and exceptions.
- Concluding root causes when evidence only demonstrates the condition.
- Failing to link findings to Evidence IDs and workpapers.
- Storing evidence in uncontrolled locations or retaining it past expiration.
- Closing files while referenced evidence is missing or unretrievable.

## 22. Audit evidence process self-check list

| Stage | Check question |
|---|---|
| Planning | Are audit objectives, criteria, scope, and period clear? |
| Procedure design | Does each question have an appropriate evidence source and test method? |
| Request | Does the request state system, period, fields, format, and due date? |
| Receipt | Does each item have an Evidence ID, source, provider, and receipt date? |
| Integrity | Are extraction method, filters, transformations, and file checks documented? |
| Quality | Is evidence relevant, sufficient, reliable, accurate, and timely? |
| Sampling | Are population, sampling unit, method, and generalization limits recorded? |
| Security | Are access rights, redaction, and transmission channels appropriate? |
| Analysis | Are conclusions linked to specific criteria and evidence? |
| Confirmation | Have facts been discussed and responses or disagreements recorded? |
| Retention | Is evidence readable, traceable, protected, and retained for the right duration? |
| Closure | Are gaps, limitations, and open requests reflected in conclusions? |

## 23. Learning outcomes self-check

After completing this lesson, learners should be able to:

1. Explain audit evidence and distinguish evidence, operational records, and workpapers.
2. Link objectives, criteria, audit questions, and required evidence.
3. Plan and submit specific evidence requests.
4. Collect evidence via documents, systems, observation, inquiry, testing, and third-party sources.
5. Document provenance, scope, timestamps, extraction methods, and handling history.
6. Evaluate relevance, completeness, reliability, accuracy, timeliness, and integrity.
7. Design samples and state limits when generalizing results.
8. Protect sensitive data and manage access rights to evidence.
9. Use evidence to formulate findings, validate facts, and support conclusions.
10. Maintain an evidence register and retain records per defined duration and authority.

An effective audit evidence process allows every conclusion to be traced back to specific criteria, procedures, sources, and evidence. When provenance, quality, security, and handling history are controlled, the organization can clearly explain what was tested, what limitations remain, and why audit conclusions are sound.
