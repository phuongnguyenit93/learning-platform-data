# Preparing Evidence for Audit

Within the **Control Evidence** chapter, preparing evidence for audit is the process of identifying, collecting, verifying, organizing, and protecting evidence to demonstrate that a control was designed, implemented, and operated as required within the assessed scope. Evidence must help assessors understand what objective the control serves, which assets or processes it covers, who performs it, when it runs, what results occur, and how deviations are handled.

In the **SECURITY_GOVERNANCE_RISK** module, control evidence connects policies, roles, assets, risks, control activities, and treatment decisions. Strong preparation allows the organization to prove information security risk governance using data with clear provenance, completeness, and auditability, while spotting operational gaps before independent assessment begins. A reliable evidence package accurately reflects events that occurred, traces back to sources, and is shared under appropriate permissions.

## 1. What is Evidence for Audit?

**Evidence** is information or documentation used to support an assertion, conclusion, or assessment. In information security audits, evidence may include approval records, system configs, logs, reports, test results, transaction records, review minutes, extracted data, or attestations from responsible personnel.

**Preparing evidence for audit** encompasses these activities:

1. Understanding control objectives and requirements to prove.
2. Defining scope, assessment period, and in-scope subjects.
3. Identifying evidence types suited to each requirement.
4. Collecting evidence from authoritative sources.
5. Verifying relevance, completeness, accuracy, and integrity.
6. Linking evidence to controls, assets, risks, and execution periods.
7. Indexing, explaining, and storing under access controls.
8. Delivering evidence to assessors through authorized channels.
9. Tracking follow-up requests, findings, and corrective actions.

Evidence is not merely an email attachment. Assessors must understand what the file proves and its limits. For example, a screenshot showing MFA enabled at capture time supports proving current config, yet by itself does not prove all in-scope accounts were protected throughout the entire audit period.

## 2. What Does Evidence Prove?

A control is typically examined across three dimensions: design, implementation, and operation.

| Dimension | Common Audit Questions | Example Evidence |
|---|---|---|
| Design | Is the control suitably designed for the risk and objective? | Policies, procedures, control descriptions, responsibility matrices, criteria, and frequency |
| Implementation | Has the control been put into operation across the right scope? | System configs, asset inventories, IAM configs, deployment records, change approvals |
| Operating effectiveness | Was the control executed consistently during the period and did it produce designed results? | Execution logs, review records, transaction samples, check results, deviation-handling evidence |

These three dimensions relate yet do not substitute for one another. An approved policy proves the organization established a requirement; it does not prove execution in practice. A configuration snapshot proves point-in-time state; it does not necessarily prove continuous operation across the period. Assessing operation requires per-period and in-scope evidence, such as periodic access reviews, execution logs, outcomes, and post-review actions.

## 3. Principles of Reliable Evidence

Evidence should satisfy the criteria below. Required rigor depends on audit objectives, risks, and methodology.

### 3.1. Relevance

Evidence must directly support the requirement or assertion under test. A file with a fitting name that is unrelated to the control, asset, or assessment period fails to prove anything.

### 3.2. Completeness

Evidence must cover the entire defined scope or state explicit limits. If a control applies to 120 servers yet a report lists only 90, the remaining 30 must be explained and their impact on conclusions assessed.

### 3.3. Accuracy

Information must faithfully reflect source data, calculations, timestamps, and statuses. Inspect formulas, filters, queries, time zones, and data transformations.

### 3.4. Provenance

One must know which system generated the evidence, who extracted it, when, how, and which version. Evidence lacking clear provenance is difficult to verify independently.

### 3.5. Integrity

Evidence must be protected against unauthorized alteration or deletion. Access permissions, controlled repositories, operation logs, versioning, and hashes can support integrity verification.

### 3.6. Timeliness

Evidence must belong to the relevant period or point in time. A current configuration does not automatically prove that configuration existed at the start of the period.

### 3.7. Traceability

Assessors must be able to trace from requirement to control, from control to execution instance, from outcome to evidence, and to corrective action.

### 3.8. Readability

Evidence needs context, titles, legends, units, timestamps, and descriptions sufficient for someone outside daily operations to understand.

### 3.9. Confidentiality

Evidence may contain personal data, customer info, sensitive configs, or authentication secrets. Share only necessary portions with authorized parties over secure channels and per retention requirements.

No single evidence type is always best in all cases. Reliability depends on provenance, creation method, source access controls, independence, scope, and inspection objectives.

## 4. Categorizing Evidence Sources

Evidence may arrive from diverse sources. Understand each type's strengths and limits to combine effectively.

| Evidence Type | Examples | Points to Verify |
|---|---|---|
| Governance docs | Policies, standards, procedures, decisions, minutes | Version, effective date, approval, and applicability scope |
| System evidence | IAM, firewall, EDR, SIEM, backup, cloud configs | Source, extraction timestamp, scope, and admin permissions |
| Logs | Login, change, access, job execution logs | Time sync, completeness, editability, and retention period |
| Operational records | Tickets, change requests, access provisioning records, reconciliation minutes | Requester, approver, status, and timestamps |
| Inspection reports | Vulnerability scan reports, restore tests, config reviews | Methodology, scope, tool, version, and results |
| Third-party evidence | Assurance reports, certifications, SLAs, vendor attestations | Scope, period, exceptions, independence, and responsibilities |
| Interviews or confirmations | Responses from control owner, operator, or management | Role, direct knowledge, and supporting evidence |
| Direct observation | Watching a running operation, process, or config | Timestamp, observer, scope, and limits of a single observation |

Explanations or interviews help clarify processes and locate evidence sources, yet critical assertions must be corroborated with documents or supporting data. Likewise, third-party reports are helpful but must be checked for the right service, location, period, and stated exceptions.

## 5. Defining Audit Requirements and Evidence Scope

Before collecting, translate audit requests into verifiable questions.

A request typically contains these elements:
- **Criteria:** policies, standards, regulations, contracts, or control objectives to meet.
- **Control:** activity or mechanism designed by the organization to satisfy criteria.
- **Population:** assets, accounts, transactions, changes, or execution runs in scope.
- **Period:** timeframe under inspection.
- **Procedure:** how the assessor tests.
- **Evidence expected:** type of evidence to furnish.
- **Owner/contact:** person accountable for explaining and supplying.
- **Conclusion criteria:** conditions determining pass, fail, or insufficient evidence.

For example, a request for "periodic access review" must be made concrete:
- Which systems are in scope?
- Which account groups must be reviewed?
- Which months comprise the audit period?
- What are the policy frequency and completion deadline?
- Who performs and who approves?
- What evidence proves the input list was complete?
- Where are review results and revoked permissions logged?
- How are overdue deviations handled?

If an audit request is ambiguous, clarify with the audit lead or requester before bulk exporting. Do not gather large volumes of purposeless data, as that raises exposure risk and management overhead.

## 6. Building a Requirement-to-Evidence Matrix

An evidence matrix links audit criteria to controls and concrete files. Each row should correspond to one request or independently testable component.

| Field | Content |
|---|---|
| Audit ID / Request ID | Audit request identifier |
| Criteria | Criteria or clause to prove |
| Control ID | Linked control identifier |
| Control objective | Control objective |
| Scope | System, asset, unit, or subject |
| Period | Assessed period |
| Evidence required | Type of evidence needed |
| Evidence owner | Party responsible for supplying |
| Source system | Originating system |
| Evidence reference | Filename or path in approved repository |
| Validation | Completeness and accuracy verification outcome |
| Status | Not collected, preparing, awaiting verification, ready, sent, or needs supplementation |
| Gap / action | Gap, remediation owner, and due date |
| Reviewer note | Inspection notes and relevant conclusions |

Simplified matrix example:

| Requirement | Control | Evidence to Prepare | Owner |
|---|---|---|---|
| Admin rights approved | Privileged access provisioning | Request ticket, approval, provisioning log | IAM owner |
| Rights reviewed periodically | Access review | Complete list, owner confirmation, revocation tickets | System owner |
| Vulnerabilities patched on time | Vulnerability management | Scan report, severity, tickets, rescan results | Security operations |
| Backups recoverable | Backup and recovery | Job reports, restore test results, deviations and fixes | Infrastructure owner |
| Changes approved | Change management | Change request, impact assessment, approval, deploy, and check | Change owner |

Matrices should be version-controlled. When scope or requests shift, update owners, required evidence, and change history.

## 7. Planning Evidence Collection

Do not wait until the eve of an audit to hunt for evidence. A collection plan distributes workload, surfaces missing sources, and resolves gaps early.

Recommended steps:

1. **Receive request:** log request ID, requester, period, and deadline.
2. **Analyze criteria:** pinpoint exactly what must be proven.
3. **Map controls:** link request to Control IDs and owners.
4. **Identify sources:** pick authoritative systems or records.
5. **Define population:** build complete list of in-scope subjects and periods.
6. **Assign tasks:** designate owners, reviewers, and due dates.
7. **Collect:** extract or gather docs via authorized procedures.
8. **Verify:** check scope, provenance, timestamps, integrity, and content.
9. **Address gaps:** request supplementation or document limits and actions.
10. **Package:** create index, annotations, versions, and links.
11. **Pre-submission review:** inspect sharing permissions, sensitive data, and consistency.
12. **Track follow-ups:** log questions, responses, new evidence, and status.

Start with high-risk, broad-scope, or multi-system-dependent controls. This creates buffer time to resolve missing data, broken integrations, and third-party confirmations.

## 8. Collecting Evidence from Source Systems

System evidence holds high value when extracted directly from authoritative sources with necessary context preserved.

When extracting, record:
- System name and environment (production, staging, tenant, or account).
- System owner and person performing extraction.
- Extraction timestamp, time zone, and data time window.
- Filters, queries, conditions, and parameters used.
- Record scope and result count.
- Tool or report version if applicable.
- How data was exported and stored.
- Errors, limits, or unretrievable data segments.

For example, when exporting privileged accounts from IAM, log tenant, filtered groups, account status, export time, and total record count. If processed in a spreadsheet, keep the raw export and document all filter or transformation steps. Never submit only an edited sheet lacking reproducibility.

For logs, verify whether systems sync clocks, have log gaps, apply rotation policies, and permit edits or deletions. If logs aggregate via SIEM, understand which sources ship data, ingestion lag, and disconnect-detection methods.

## 9. Verifying Data Completeness and Accuracy

Evidence may look plausible while still missing scope or erring due to filters. Verify prior to use.

### 9.1. Verifying Population

Population is the entire set of subjects eligible for an audit procedure. For example, access review population is all privileged accounts existing during the period, not merely those submitted by a manager.

Verify:
- Is the list source official?
- Does it include all in-scope systems and units?
- Are service accounts, emergency accounts, and vendor accounts included?
- Are there duplicate or excluded records?
- Are inclusion and exclusion criteria explained?
- Do total counts reconcile against asset management or IAM?

### 9.2. Verifying Period

Confirm data starts and ends on the exact audit period. Check time zones, boundary dates, boundary-edge events, and extraction times.

### 9.3. Verifying Accuracy

Reconcile sample records against the source system. Check formulas, fields, units, statuses, and calculations. For summary reports, verify calculation logic and input data.

### 9.4. Verifying Consistency

Compare data across related sources. For example, IAM account lists should reconcile with system inventories, HR records, or active vendor lists. Variances must be explained rather than silently dropped.

### 9.5. Documenting Limitations

If a source cannot deliver complete data, specify what is missing, cause, affected timeframe, and impact on conclusions. Never declare a population complete without basis.

## 10. Evidence for Manual, Automated, and Hybrid Controls

Control type dictates how evidence is prepared.

| Control Type | Typical Evidence Needed | Points to Verify |
|---|---|---|
| Manual | Forms, lists, approvals, minutes, signatures, or confirmations | Who performed, who checked, date/time, and executed steps |
| Automated | Configs, rules, logs, job outputs, versions, and monitoring status | Rules active in period, complete inputs, changes controlled |
| Hybrid (IT-dependent manual) | System-generated data evidence and human review/approval records | Input reports accurate and human review step executed |
| Third-party controls | Assurance reports, SLAs, contracts, assessment results, attestations | Service scope, reporting period, exceptions, and org responsibilities |

For automated controls, prove relevant configs were active during the period and changes were managed. A current config screenshot is insufficient when audit demands historical proof. Change logs, config history, or change control reports may be needed.

For manual controls, provide evidence for each execution or selected sample. A signed procedure does not prove operators executed it every period.

## 11. Proving Frequency and Operation Across the Period

Many controls require daily, monthly, or quarterly execution. Evidence must show activities occurred across all relevant periods, not just at audit time.

Example for quarterly access reviews:
- Population list per period.
- Review dispatch and completion dates.
- Confirmers and roles.
- Retain, edit, or revoke decisions.
- Tickets or logs proving actions executed.
- Independent check or approval if required by procedure.
- List of missed or late periods.
- Handling measures and exception decisions if any.

If an audit inspects 12 months, providing only Q4 minutes fails to prove four-quarter operation. If a period was missed, document it explicitly and assess impact; never backdate documents to fill gaps.

## 12. Evidence of Deviations and Corrective Actions

Evidence does not consist solely of passing outcomes. Deviations and handling are equally vital for evaluating control effectiveness.

A deviation record should contain:
- Finding or ticket ID.
- Linked control and period.
- Description of event or deviation.
- Discovery timestamp and source.
- Impact, severity, and affected assets.
- Accountable owner.
- Corrective action or compensating measure.
- Target date and status.
- Post-remediation verification evidence.
- Risk acceptance decision if any, with proper authority.

If findings exist without remediation evidence, never drop findings from the evidence package to make reports look cleaner. Supply honest records, explain status, and highlight open items.

## 13. Standardizing Filenames, Folder Structure, and Indexing

A structured evidence package helps assessors locate items fast and cuts confusion. Organizations should enforce consistent naming conventions.

Example naming convention:

```text
<AuditID>_<ControlID>_<EvidenceType>_<Scope>_<Period>_<Version>.<ext>
```

Example:

```text
AUD-2026-04_CTL-IAM-03_AccessReview_CoreBanking_2026Q1_v1.xlsx
AUD-2026-04_CTL-IAM-03_Approval_CoreBanking_2026Q1_v1.pdf
AUD-2026-04_CTL-IAM-03_RevocationLogs_CoreBanking_2026Q1_v1.csv
```

Names must identify items clearly without embedding secrets or personal data in filenames.

Reference folder structure:

```text
AUD-2026-04/
  00_Index/
    evidence-register.xlsx
    scope-and-period.md
  01_Governance/
    policies/
    approvals/
  02_Control_Design/
    control-descriptions/
    procedures/
  03_Operating_Evidence/
    IAM/
    Vulnerability/
    Backup/
    Change/
  04_Findings_and_Actions/
  05_Third_Party/
  06_Submission/
```

This structure is illustrative only. Use an organization-approved repository enforcing permissions, encryption, and retention policies. Never create copies in personal folders or public sharing services.

An evidence index should include:
- Evidence ID.
- Audit Request ID.
- Control ID.
- Filename and version.
- Content description.
- Source and extraction date.
- Period and scope.
- Owner.
- Verification status.
- Classification level and sharing rights.
- Notes on limitations or redactions.

## 14. Example Evidence Register Structure

An index table can be organized as follows:

| Evidence ID | Control ID | Filename | Period | Source | Owner | Status |
|---|---|---|---|---|---|---|
| EV-001 | CTL-IAM-03 | AccessReview_2026Q1.xlsx | 2026 Q1 | IAM + workflow | IAM owner | Validated |
| EV-002 | CTL-IAM-03 | Approval_2026Q1.pdf | 2026 Q1 | Workflow | System owner | Validated |
| EV-003 | CTL-IAM-03 | RevocationLogs_2026Q1.csv | 2026 Q1 | IAM logs | IAM operator | Pending review |
| EV-004 | CTL-VUL-02 | VulnerabilityReport_2026Q1.pdf | 2026 Q1 | Scanner | Security operations | Validated |
| EV-005 | CTL-BKP-01 | RestoreTest_2026Q1.pdf | 2026 Q1 | Backup platform | Infrastructure owner | Scope supplementation needed |

Status reflects preparation progress, not audit conclusions. "Validated" means preparers completed internal checks against criteria; the audit lead retains authority to assess independently and request further info.

YAML or JSON schemas can store metadata, provided one uniform format is chosen and systems can parse and version-control it.

```yaml
evidence_id: EV-001
audit_request_id: AUD-2026-04-REQ-07
control_id: CTL-IAM-03
title: Quarterly privileged access review
source_system: IAM workflow
scope: Core banking production privileged accounts
period:
  start: 2026-01-01
  end: 2026-03-31
extracted_at: 2026-04-03T09:30:00+07:00
prepared_by: iam_evidence_owner
validated_by: control_reviewer
status: validated
file_reference: AUD-2026-04/03_Operating_Evidence/IAM/EV-001.xlsx
limitations: []
```

Example values illustrate structure only. In practice, use the organization's real IDs, role names, paths, and timestamps.

## 15. Protecting Evidence Integrity and Provenance

Evidence can be challenged if its source and post-collection immutability cannot be demonstrated.

Appropriate measures include:
- Keeping raw exports read-only or in a controlled repository.
- Limiting create, edit, approve, and delete rights.
- Logging access and modifications.
- Preserving queries, filters, parameters, and export tools.
- Using versions or identifiers for each evidence copy.
- Generating hashes for key files when required by procedure.
- Verifying hashes upon transfer or receipt.
- Documenting every conversion, filter, aggregation, or redaction step.
- Never editing originals directly; creating logged working copies.
- Retaining originals and submitted copies per retention policy.

PowerShell example to compute SHA-256 for a file:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath ".\EV-001.xlsx"
```

Hashes detect content changes after calculation, yet do not prove initial accuracy or source trustworthiness. Pair hashes with provenance, timestamps, permissions, and collection history.

## 16. Handling Screenshots, Logs, and Extracted Data

### 16.1. Screenshots

Screenshots illustrate UI or configs yet easily omit context. Preserve:
- System name, environment, and page or function.
- Capture timestamp and time zone.
- Performer.
- Active filters or displayed scope.
- Explanation of which fields prove the requirement.
- Links to raw data or source reports if available.

Never crop out identifiers, timestamps, or needed scope. If redacting sensitive info, keep the unredacted original in an approved store and note the redacted copy used for audit.

### 16.2. System Logs

Logs must be extracted for defined timeframes and sources. Check:
- Time synchronization and time zones.
- Data gaps or silent sources.
- Filters and query conditions.
- Admin permissions able to edit or delete logs.
- Retention and rotation policies.
- How events link to accounts, systems, and tickets.

Large log dumps lacking queries, filters, or reading guides are hard to inspect. Supply explanations of fields, event codes, and how relevant records are pinpointed.

### 16.3. Spreadsheets and Extracted Data

When using Excel or CSV:
- Keep raw exports.
- Record source, timestamp, and filters.
- Document formulas or processing steps.
- Never delete excluded rows without saving criteria.
- Check record counts before and after processing.
- Reconcile samples against source systems.
- Avoid hidden formulas, uncontrolled external links, and unexplained tabs.
- Protect personal data and sensitive info.

When merging data across multiple systems, document join keys, duplicate handling, and unmatched items.

## 17. Selecting Samples and Proving Scope

Some audit procedures test samples rather than full populations. Retain details explaining how samples were chosen.

Sampling records should state:
- Full population and population-generating source.
- Period and scope.
- Total item count.
- Selection method: random, risk-based, attribute, or judgmental.
- Selection criteria and rationale.
- Sample size and selector.
- Selected items and matching evidence.
- Inspection results per item.
- Detected deviations and impact assessment.

Never swap easy-to-pass cases for items selected by the audit lead. If an item cannot be supplied, document why and let assessors decide on replacements or expanded procedures.

Samples hold value only when populations are complete and methods fit. A good sample from a partial list still drives false conclusions.

## 18. Protecting Sensitive Data When Producing Evidence

Evidence may contain personal data, customer info, trade secrets, security configs, or credentials. Balance auditability with data protection duties.

Before sharing:
1. Identify data classification and authorized recipients.
2. Supply only fields and records needed for audit goals.
3. Redact or strip unnecessary info per policy.
4. Never send passwords, tokens, private keys, secrets, or live credentials.
5. Use approved repositories or transfer channels.
6. Enforce recipient-specific and time-bound permissions.
7. Log who received what, when, and which version.
8. Revoke sharing rights once needs end.
9. Retain evidence of production and request closure.

Redaction must not distort evidence meaning. If masking a field breaks inspectability, consult the audit lead on alternatives such as on-site viewing or supplying partially masked copies while keeping originals in a controlled environment.

Never transmit evidence via personal email, public links, or unapproved storage services. If misdelivery or data leaks occur, handle per organizational incident response procedures.

## 19. Managing Follow-Up Requests and Auditor Questions

Audits commonly generate follow-up queries after initial evidence review. Manage them as tracked items with distinct statuses and owners.

Response workflow:
- Assign a new question or request ID.
- Link to the original audit request and submitted evidence.
- Clarify exact supplemental details sought.
- Assign an owner and due date.
- Identify supplemental data sources.
- Verify consistency with prior submissions.
- Log version and supplementation rationale.
- Update index and submission status.
- Retain Q&A history and discussion outcomes.

If initial evidence contained errors, disclose clearly and submit a corrected version with history. Never silently overwrite submitted files, as that breaks audit trails and undermines trust.

If evidence is absent or non-reproducible, state limits candidly, explain causes, and propose alternative sources or corrective actions. Never fabricate documents, backdate entries, or stage unexecuted control runs.

## 20. Pre-Submission Evidence Package Review

Before sending, conduct an appropriate independent or peer review pass.

### Content and Scope
- Every request has matching evidence or a logged gap.
- Evidence matches period, system, and scope.
- Population, samples, and exclusions are explained.
- Documents do not contradict on counts, dates, or statuses.

### Source and Quality
- Sources are authoritative and documented.
- Exports include timestamp, extractor, and filters.
- Formulas, queries, and transformations are verifiable.
- Logs state time zone, source, and limits.
- Evidence is readable and contextualized.

### Governance and Approval
- Owners and reviewers are identified.
- Sensitive evidence is classified and protected.
- Sharing rights are approved.
- Versions and change history are saved.
- Gaps and findings are not concealed.

### Packaging and Handoff
- Evidence register matches actual files.
- Filenames and paths are consistent.
- Files open cleanly without corruption or missing pages.
- Index accurately describes contents.
- Handoff channel is authorized and logged.
- Recipients, timestamps, and versions are recorded.

## 21. Example: Preparing Evidence for a Privileged Access Review Audit

An organization must prove the privileged access review control on payment systems ran quarterly across the audit year.

**Requirements to Prove**

- In-scope privileged accounts are completely identified.
- Each review cycle ran on schedule.
- Authorized parties confirmed ongoing access need.
- Inappropriate permissions were revoked.
- Deviations were tracked to resolution.
- Evidence was retained and remains traceable.

**Evidence to Prepare**

| Evidence | Content | How to Verify |
|---|---|---|
| Control description | Objective, owner, frequency, scope, and procedure | Reconcile against active policy version |
| System inventory | In-scope payment systems | Reconcile against CMDB or official catalog |
| Quarterly population | Privileged account lists per quarter | Check source, counts, service accounts, and scope |
| Review records | Retain, edit, or revoke confirmations | Check approver, date, and individual decisions |
| Provisioning/revocation logs | Proof permissions changed on systems | Reconcile tickets and IAM logs |
| Deviations and actions | Tickets, owners, deadlines, and outcomes | Check status, timing, and closure evidence |
| Independent review | Reviewer confirming completeness and results | Inspect review trail and criteria |
| Exception history | Approved exceptions, scope, and expiration dates | Verify exceptions remain valid and monitored |

**Population Verification**

The IAM team exports lists from source systems per quarter. The evidence owner logs tenant, filters, export time, record count, and criteria identifying privileged accounts. Lists reconcile against system inventories and vendor records, with all variances explained.

**Execution Verification**

For each quarter, records must show start date, completion date, reviewer, and outcomes. If a quarter finished late, log the delay and handling. Never backdate new minutes to cover missed cycles.

**Action Verification**

If an account was no longer needed, link the revocation decision to its ticket and system log. If a ticket closed yet logs show permissions persisted, evidence is insufficient to conclude remediation succeeded.

**Packaging**

The submission package includes the index, scope description, design docs, four quarterly record sets, deviation reports, and limitation notes. Files undergo permission, version, and sensitive-data checks prior to handoff.

This example shows evidence must connect audit requirements to populations, individual executions, decisions, and remediation results. A folder of scattered screenshots cannot replace that linkage.

## 22. Roles in Evidence Preparation

| Role | Responsibility |
|---|---|
| Audit coordinator | Manage requests, scope, schedules, statuses, and communication |
| Control owner | Explain control objective, design, frequency, and outcomes |
| Evidence owner | Collect, index, verify, and supply evidence |
| Control operator | Provide execution records, logs, and periodic results |
| System / asset owner | Confirm asset scope, data sources, and configs |
| Risk owner | Explain risks, exceptions, deviations, and treatment decisions |
| Data owner | Confirm data classification, scope, and sharing rights |
| Reviewer / QA | Independently verify completeness, accuracy, and traceability |
| Legal / Compliance / Privacy | Review obligations, sharing limits, and retention rules |
| Auditor | Define procedures, select samples, and independently assess evidence |

One person may fill multiple roles in smaller organizations, yet responsibilities must be clearly documented. Evidence preparers should not draw pass conclusions on behalf of auditors; their role is to furnish honest, verifiable information.

## 23. Evidence Management Metrics

Several metrics track readiness and evidence quality:

| Metric | Reference Measurement | Meaning |
|---|---|---|
| % requests with evidence | Requests with indexed evidence / total requests | Measures coverage |
| % validated evidence | Evidence passing internal checks / total collected | Measures preparation quality |
| % on-time evidence | Evidence delivered on schedule / total due | Measures responsiveness |
| % rejected evidence | Evidence returned for edits or additions / total sent | Surfaces quality issues |
| Request turnaround time | Time from request receipt to valid submission | Tracks coordination efficiency |
| % reconciled populations | Populations checked against independent source / total tested | Measures scope reliability |
| % missing operating evidence | Controls lacking periodic evidence / total in scope | Surfaces gaps |
| % recurring findings | Findings repeating same root cause / total findings | Assesses remediation effectiveness |
| % files with complete metadata | Files having source, timestamp, scope, and owner / total files | Measures traceability |

Never optimize metrics by inflating file counts or prematurely marking items ready. Evidence quality lies in provability and collection reproducibility, not file volume.

## 24. Common Mistakes

- **Sending policy docs instead of operating evidence:** docs state what should happen, not what actually occurred.
- **Providing only current snapshots:** fails to prove historical period state.
- **Incomplete populations:** omits in-scope accounts, systems, or transactions.
- **Omitting filters and queries:** prevents others from reproducing data.
- **Missing timestamps or time zones:** obscures which period evidence belongs to.
- **Blurring originals and processed copies:** breaks traceability.
- **Lumping multiple periods into one unbounded report:** obscures execution frequency.
- **Including only passing items:** hides deviations, exceptions, or open actions.
- **Failing to link tickets to logs:** fails to prove remediation actually happened.
- **Over-sharing sensitive data:** raises exposure risks and access violations.
- **Not saving versions:** unclear which copy auditors reviewed.
- **Silently swapping sent files:** breaks handoff trails.
- **Backdating or fabricating evidence:** falsifies records and destroys credibility.
- **Omitting limitations:** misleads readers into assuming full scope coverage.
- **Lacking owners:** follow-up requests stall with no accountability.

## 25. Pre-Handoff Evidence Self-Check

Before delivering an evidence package to audit, verify:

1. Is every audit request linked to criteria and a Control ID?
2. Are period, scope, and population clearly defined?
3. Does evidence prove design, implementation, or operation for the right aspect?
4. Are source, extractor, timestamp, filters, and versions logged?
5. Is data complete, accurate, consistent, and in-period?
6. Are periodic runs proven across the entire audit period?
7. Are deviations, exceptions, and corrective actions presented honestly?
8. Does evidence have an index, filenames, owners, and validation status?
9. Can originals, processed copies, and change histories be distinguished?
10. Is sensitive data protected and shared under proper permissions?
11. Has the package been checked for readable files, versions, and paths pre-send?
12. Are handoffs, follow-up queries, and submitted versions logged?

Preparing evidence for audit enables organizations to prove controls through data with clear provenance, proper scope, and traceability. When requests link to controls, populations, execution periods, outcomes, and corrective actions—and evidence is verified and protected prior to sharing—organizations support independent assessments, uncover governance gaps, and drive improvements grounded in reliable data.
