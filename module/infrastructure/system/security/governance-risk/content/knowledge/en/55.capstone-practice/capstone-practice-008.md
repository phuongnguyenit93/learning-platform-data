# Collecting Evidence

## Learning Objectives

After completing this practice exercise, learners can:

- Define the purpose, scope, and criteria for evidence collection in Governance, Risk, and Compliance (GRC).
- Distinguish evidence of control design, implementation, and operation.
- Plan evidence collection based on requirements, controls, assessment periods, and risk levels.
- Identify authoritative sources, providers, collection methods, and appropriate evidence formats.
- Verify the relevance, completeness, accuracy, timeliness, integrity, and traceability of evidence.
- Manage metadata, versioning, access rights, retention, and chain of custody for evidence.
- Handle missing, inconsistent, stale, or potentially altered evidence.
- Build an evidence register and evidence package for assessments, audits, and governance decisions.
- Design controlled automated collection incorporating human verification.

## 1. Practice Context

### 1.1. Problem Statement

A digital service enterprise needs to prepare records to evaluate the effectiveness of information security controls. The assessment program covers access management, change management, log monitoring, backup and recovery, vendor management, incident handling, and risk reviews.

Evidence currently sits scattered across IAM, ITSM, SIEM, backup platforms, document repositories, emails, and individual team folders. Some files carry generic names like `report-final.xlsx`; some screenshots lack timestamps or scope; some meeting minutes show a meeting occurred without proving actions completed. The assessment lead must follow up repeatedly and cannot confirm with certainty which evidence is authoritative.

The learner's task is to design and execute a verifiable evidence collection process. The goal is not merely gathering files, but proving how each requirement is met, across what scope, at what point in time, and from what source.

### 1.2. Governance Context

Within the SECURITY_GOVERNANCE_RISK module, evidence supports asset identification, risk assessment, appetite setting, treatment selection, control management, compliance evaluation, risk acceptance, and audits. Evidence helps decision-makers see actual state while enabling independent assessors to verify conclusions.

Evidence may be documents, system records, configuration data, logs, tickets, minutes, test results, supplier reports, or formally recorded attestations. Each type carries different reliability and limitations. A screenshot may show a configuration at a point in time, yet does not by itself prove that configuration applied enterprise-wide throughout the entire assessment period.

### 1.3. Practice Principles

- Every piece of evidence must serve a defined assessment question or criterion.
- The source and scope of evidence must be documented.
- Collect only data necessary for the defined purpose.
- Never alter source contents to make evidence appear compliant.
- Distinguish original source data, extracts, working copies, and redacted copies for sharing.
- Protect evidence according to sensitivity levels and retention obligations.
- Document limitations and unverified points rather than drawing conclusions beyond what evidence supports.

## 2. What Is Evidence in GRC?

**Evidence** is verifiable information used to support or refute an assertion about a requirement, risk, control, activity, or governance decision. In GRC, evidence answers questions such as:

- Has the policy been approved and placed into effect?
- Is the control deployed across the right system scope?
- Did the accountable person execute the control activity during the period?
- Were results reviewed and deviations remediated when found?
- Was residual risk assessed and accepted under proper authority?
- Did the supplier fulfill commitments and supply suitable evidence?

Evidence need not be a formal narrative document. A system record backed by access controls and change history can be more reliable than a manually assembled spreadsheet. Nevertheless, system sources also require checks on completeness, configuration, timing, and mutability.

Evidence always ties to a concrete assertion. For instance, "access rights were reviewed" is an assertion. Evidence may include the access list at review time, reviewer identity, keep/revoke decisions, remediation tickets, and revocation confirmation logs. An email reminding managers to review proves only that a reminder was sent, not that the review was completed.

## 3. Distinguishing Evidence from Related Records

| Component | Role | Example |
|---|---|---|
| Requirement/Obligation | What must be met | Sensitive access permissions must be reviewed periodically |
| Control objective | Control outcome to achieve | Sensitive permissions remain aligned with job duties |
| Control | Activity designed to meet objective | Application owner reviews permissions on cycle |
| Evidence | Information supporting control verification | Permission list, review decisions, revocation tickets |
| Assessment | Evaluation based on criteria and evidence | Conclusion that design is sound, operation incomplete |
| Finding/Gap | Issue identified through assessment | Some permissions lack review evidence |
| Action plan | Remediation or improvement work | Revoke permissions and add automated workflow |
| Risk acceptance | Decision to accept residual risk | Authorized party accepts within defined timeframe |

One record can serve multiple roles, yet must clarify exactly what it is used to prove. Never use a policy document to substitute for operating evidence, or use a request ticket as proof that a change was deployed.

## 4. Three Layers of Evidence: Design, Implementation, and Operation

### 4.1. Design Evidence

Design evidence demonstrates that a control is defined, approved, and designed suitably for its objective.

Examples:

- Approved access management policy.
- Access provisioning procedure specifying requester, approver, and implementer.
- Segregation-of-duties matrix identifying conflicting permission combinations.
- Logging standard specifying events to log, retention period, and access rights.
- Recovery plan stating RTO, RPO, roles, and activation triggers.

Design evidence answers "how is the control designed?". It does not yet prove the control was deployed or operated during the period.

### 4.2. Implementation Evidence

Implementation evidence demonstrates that a control is configured or placed into use across the required scope.

Examples:

- MFA configuration applied to the privileged account group.
- Access approval workflow configured in the IAM system.
- Log sources from critical servers connected to SIEM.
- Backup policies configured for in-scope databases.
- Critical supplier list created in the GRC system.

Implementation evidence must reflect scope and timing. A configuration screenshot from a test environment does not prove the same configuration is deployed in production.

### 4.3. Operating Evidence

Operating evidence demonstrates that the control was executed and produced outcomes during the assessment period.

Examples:

- Access provisioning requests accompanied by approvals and corresponding provisioning logs.
- Completed access reviews with decisions and revocation evidence.
- Alert reports analyzed, assigned, and closed per procedure.
- Completed backups with restore test results.
- Production changes with assessments, approvals, testing, and post-checks.

Operating evidence typically needs to cover the entire period or a justified sample. A single record does not prove a control operated consistently all year.

### 4.4. Comparison Table

| Assessment Question | Primary Evidence Layer | Insufficient Evidence Alone |
|---|---|---|
| Is the process approved? | Design | Unapproved draft |
| Is the configuration deployed? | Implementation | Design document or demo screenshot |
| Did the activity occur during the period? | Operating | Policy or current configuration |
| Were deviations remediated? | Operating and remediation | Finding report lacking remediation ticket |
| Is the control effective? | Combination of design, implementation, operating, and testing | Verbal/written owner attestation alone |

## 5. Attributes of Good Evidence

Good evidence fits the assessment question and allows independent re-verification. Evaluate using the following attributes.

### 5.1. Relevance

Evidence must relate directly to the requirement or control. When assessing access approval controls, a generic training report does not prove approvals occurred.

### 5.2. Completeness

Evidence must cover the right scope, targets, timeframe, and required data fields. An account list showing only active accounts while omitting inherited permissions may be incomplete when assessing effective access.

### 5.3. Accuracy

Data must reflect actual events or states. Check filters, formulas, formatting, time zones, identifiers, and report generation sources.

### 5.4. Timeliness

Evidence must match the assessment period and timing of the assertion. A current configuration screenshot does not prove that configuration existed throughout the prior period.

### 5.5. Authenticity

Determine where evidence originated, who created or exported it, and whether tampering or editing occurred. Signatures, source systems, change history, and metadata help authenticate.

### 5.6. Integrity

Evidence must be protected from unauthorized alteration or deletion. Use restricted access, read-only repositories, versioning, logs, checksums, or digital signatures as needed.

### 5.7. Traceability

Assessors must be able to trace evidence to its source, requirement, control, assessment period, provider, and conclusion. Clear filenames and stable IDs reduce confusion.

### 5.8. Reproducibility

For system-generated reports or queries, save query parameters, filters, extraction timestamps, data sources, and processing steps so others can reproduce or verify results.

### 5.9. Data Minimization

Evidence should contain only the data needed to prove the assertion. Do not collect entire customer databases or authentication secrets when metadata, reference IDs, or masked fields suffice.

## 6. Evidence Collection Process

A standard process breaks into the following steps:

1. Define assessment objectives and criteria.
2. Identify requirements, controls, scope, and period to prove.
3. Compile required evidence list.
4. Identify authoritative sources and providers.
5. Choose collection methods and protection measures.
6. Collect originals or controlled extracts.
7. Record metadata and register in the evidence register.
8. Check quality, completeness, and integrity.
9. Clarify gaps or request supplemental items.
10. Evaluate, approve, and package evidence.
11. Retain, control access, and track expiration.

~~~mermaid
flowchart TD
    A[Define requirements and criteria] --> B[Define scope and period]
    B --> C[Build evidence request list]
    C --> D[Identify sources and providers]
    D --> E[Collect under control]
    E --> F[Record metadata and register]
    F --> G[Check quality and integrity]
    G --> H{Sufficient and suitable?}
    H -->|No| I[Clarify / request supplement]
    I --> E
    H -->|Yes| J[Assess and link conclusion]
    J --> K[Approve evidence package]
    K --> L[Retain and monitor]
~~~

### 6.1. Define Questions Before Requesting Evidence

Never start with "send all IAM documents." Convert requests into verifiable questions, such as:

- Between date A and date B, were privileged permissions approved prior to provisioning?
- Were inappropriate permissions revoked within mandated timelines?
- Do supplier accounts carry expiration dates and owners?
- Are administrative logs forwarded to an independent repository and protected from alteration?

Each question requires criteria, scope, period, and expected evidence.

### 6.2. Define Period and Scope

Specify legal entity, system, environment, location, identity group, data, and timeframe. If scope changed mid-period, record change dates and how separate sub-periods are handled.

### 6.3. Build the Evidence Request List

An Evidence Request List (ERL) is a structured list of evidence to collect. Each item should carry an ID, description, purpose, criteria, provider, source, period, deadline, status, and verifier.

### 6.4. Collect Based on Risk Level

Prioritize evidence for critical controls, out-of-appetite risks, time-bound obligations, systems holding sensitive data, and high-dependency suppliers. For lower-risk controls, sampling or alternative cycles may apply if allowed by assessment methodology.

## 7. Identifying Evidence Sources

Evidence sources must match control nature and hold authoritative standing for the information.

| Source Group | Collectible Evidence | Verification Points |
|---|---|---|
| IAM/IGA/PAM | Identity lists, permissions, approvals, access reviews, privileged sessions | Effective permissions, tenant scope, inherited rights, extraction timestamp |
| ITSM | Change, incident, request tickets, approvals, and closure | Status, approvers, link to deployment logs |
| SIEM/Logging | Events, alerts, queries, monitoring reports | Log sources, coverage, time sync, retention |
| CMDB/Asset inventory | Assets, owners, dependency relationships | Currency and completeness |
| Vulnerability management | Scan results, severity, exceptions, remediation status | Scan scope, timestamp, remediation confirmation |
| Backup/DR | Backup jobs, status, restore tests, DR exercises | Actual results, data, duration, and integrity |
| HRIS | Personnel status, role, hire/termination dates, unit | Access permissions to HR data and purpose |
| Vendor management | Due diligence files, contracts, certifications, periodic reviews | Service scope, validity period, subprocessors |
| Document management | Policies, procedures, approvals, and versions | Effective version, change history |
| Data platform/DLP | Labels, data flows, sharing alerts | Detection scope, rules, and tool limits |
| Minutes and attestations | Decisions, meetings, manual checks | Attendees, authority, actions, and signatures |

### 7.1. Prioritize Authoritative System Sources

Whenever possible, pull evidence directly from source systems or reports generated via controlled processes. Individually compiled summaries can guide orientation yet must reconcile with source data when used as primary evidence.

### 7.2. Identify Source Owners

Every source needs someone accountable for accuracy and availability—for example, IAM owner for permission data; application owner for application scope; HR for staff status; vendor manager for contract records.

### 7.3. Verify Source Covers the Right Entities

A report might omit service accounts, break-glass accounts, legacy systems, or other tenants. Before accepting, compare source scope against assessment scope.

## 8. Evidence Collection Methods

### 8.1. Direct System Extraction

Use approved reporting, query, or API features. Log source, executing account, timestamp, parameters, and filters. Export in formats preserving structure and metadata when feasible.

### 8.2. Controlled Document Retrieval

Retrieve documents from official repositories, ensuring accurate version, approval status, and effective date. Never pull drafts from personal folders when proving active policy.

### 8.3. Direct Observation

Assessors observe an active task or configuration in real time. Record observer, timestamp, environment, steps taken, and outcome. Observation proves only what was observed in that scope and moment.

### 8.4. Interviews and Attestations

Interviews clarify processes, roles, and context. Verbal statements alone rarely suffice to prove operating execution. Record interviewee, role, date, questions, answers, and supporting records; corroborate with other sources when appropriate.

### 8.5. Sample Testing

Select a subset of records from a population for inspection. Document sampling method, population, sample size, criteria, and generalization limits. Avoid letting providers hand-pick easy cases when assessing consistency.

### 8.6. Reperformance

Assessors independently re-execute a control step or calculation to verify results—for example, recalculating ticket handling times or reconciling permission lists against original approvals. Record inputs, formulas, and results.

### 8.7. Third-Party Attestations

Assurance reports, certifications, or supplier letters can support evaluation, yet inspect issuer, scope, period, covered services, exceptions, and complementary user entity controls. Never assume one certification covers every service or obligation.

### 8.8. Screenshots

Screenshots help prove UI states or configurations at a point in time. Record source, environment, URL or screen name, timestamp, capturer, and filters. Avoid relying on screenshots alone when structured reports or logs can be exported.

## 9. Building an Evidence Request List (ERL)

The ERL aligns collectors and providers on exactly what is needed, why, and when.

### 9.1. Suggested Data Fields

| Field | Meaning |
|---|---|
| Evidence Request ID | Unique request identifier |
| Control/Requirement ID | Related control or obligation |
| Request description | Description of evidence to supply |
| Purpose and criteria | Question and criteria to verify |
| Scope | Legal entity, system, environment, data, and unit |
| Period | Assessment period |
| Expected source | Authoritative system or repository |
| Provider/Owner | Provider and source owner |
| Due date | Deadline |
| Status | Not requested, requested, received, clarification needed, verified, accepted |
| Reviewer | Checker |
| Evidence ID | Evidence identifier assigned upon receipt |
| Notes/limitations | Limitations or items needing clarification |

### 9.2. Example ERL for Access Management

| Request ID | Question to Prove | Expected Evidence | Source |
|---|---|---|---|
| ERL-IAM-01 | Who held privileged permissions during the period? | Effective permission list and associated accounts | IAM/PAM |
| ERL-IAM-02 | Were permissions approved prior to provisioning? | Sampled tickets, approvals, and provisioning logs | ITSM/IAM |
| ERL-IAM-03 | Were permissions reviewed? | Access review results, reviewers, and dates | IGA |
| ERL-IAM-04 | Were inappropriate permissions revoked? | Decisions, tickets, and revocation logs | IGA/ITSM/IAM |
| ERL-IAM-05 | Were privileged activities monitored? | Session logs, alerts, and handling records | PAM/SIEM |
| ERL-IAM-06 | Are supplier accounts restricted? | Account list, owners, expiry dates, and approvals | IAM/Vendor management |

### 9.3. Write Specific Requests

"Send IAM logs" is too broad. A better request is: "Provide a report of administrative group membership changes for System X during the assessment period, including actor identity, target account, timestamp, before/after values, ticket, and approver; the report must display filters and extraction time."

Clearer requests raise the chance of getting valid evidence on the first try.

## 10. Evidence Register and Metadata

The Evidence Register tracks each piece of evidence received, checked, and used. It links files, sources, controls, requirements, and conclusions.

### 10.1. Minimum Metadata

- Unique Evidence ID.
- Display name and original filename.
- Description of content and usage purpose.
- Source, system, and provider.
- Collector, verifier, and timestamps.
- Period, scope, legal entity, system, and environment.
- Related Requirement ID, Control ID, and Assessment ID.
- Version, format, size, and storage location.
- Verification status and limitations.
- Classification level, access rights, and retention period.
- Hash or integrity verification info if applicable.

### 10.2. Naming Conventions

Filenames should clarify evidence ID, control, scope, and period. Example:

~~~text
EV-IAM-004_CTRL-IAM-03_ProdAccessReview_2026Q4_v1.xlsx
EV-BCP-012_CTRL-BCP-02_CRM-RestoreTest_2026-11-18_v1.pdf
EV-CHG-021_CTRL-CHG-01_ERP-ChangeSample_2026Q4_v1.csv
~~~

Naming conventions are merely an aid. Register metadata holds formal structured info and relationships. Never put personal data or secrets into filenames.

### 10.3. Example Evidence Register

| Evidence ID | Control ID | Description | Source | Period/Scope | Status |
|---|---|---|---|---|---|
| EV-IAM-004 | CTRL-IAM-03 | Admin access review results | IGA | 2026 Q4 / Production | Verified |
| EV-CHG-021 | CTRL-CHG-01 | Sampled ERP change records | ITSM | 2026 Q4 / ERP | Clarification needed |
| EV-LOG-008 | CTRL-LOG-02 | Log source coverage report | SIEM | 2026-11-30 / Critical systems | Received |
| EV-BCP-012 | CTRL-BCP-02 | CRM recovery test results | Backup/DR | 2026-11-18 / CRM | Verified |
| EV-VND-006 | CTRL-VND-01 | Supplier assurance report | Vendor portal | 2026 / Cloud service | With limitations |

### 10.4. Evidence Statuses

Statuses may include:

- Requested: request sent.
- Submitted: provider uploaded/sent.
- Received: received and stored.
- Under review: being inspected.
- Clarification required: needs clarification or supplement.
- Accepted: meets defined criteria.
- Rejected: unsuitable or unverifiable.
- Superseded: replaced by a newer version.
- Archived: moved to archive per policy.

Never equate "Received" with "Accepted." Receiving a file is only step one; evidence must be verified before supporting conclusions.

## 11. Checking Evidence Quality

### 11.1. Relevance Check

Match content against the assessment question. If evidence covers test environments while the control applies to production, request the right scope.

### 11.2. Completeness Check

Check for all required fields, records, systems, timeframes, and subjects. For permission lists, determine whether service accounts, emergency accounts, nested groups, and inherited rights are included.

### 11.3. Accuracy Check

Cross-check totals, filters, sample records, timestamps, and source data. For calculated reports, verify formulas or reperform partially.

### 11.4. Timeliness Check

Compare evidence creation time against assessment period and control execution dates. A document may still be valid yet fail to prove activity occurred within the period under review.

### 11.5. Authenticity and Integrity Check

Inspect source, creator, version history, signatures, or hashes where appropriate. For extracts, retain query details and export methods.

### 11.6. Scope Check

Compare evidence against in-scope systems, legal entities, and asset inventories. If a source omits a system, record the limitation explicitly and evaluate its impact on conclusions.

### 11.7. Consistency Check

Compare related evidence. For example, a ticket shows access revoked, yet a subsequent IAM report still lists active permissions. This contradiction demands verification rather than picking whichever source looks nicer.

### 11.8. Recording Inspection Results

Every evidence item should document inspection outcome, verifier, date, applied criteria, limitations, and supplemental requests. When accepting evidence with limitations, clearly state which conclusions remain valid and which lack sufficient basis.

## 12. Sampling and Full-Population Testing

Testing every transaction is not always feasible. Sampling cuts effort yet requires transparent methodology.

### 12.1. Defining the Population

The population is the set of items within test scope, such as all privileged access requests during the period. Define source, count, filters, period, and how out-of-scope records are excluded.

### 12.2. Choosing a Sampling Method

- **Random sampling:** every population element has a chance of selection via a defined method.
- **Risk-based sampling:** prioritizes high-value transactions, privileged rights, emergency changes, or anomalies.
- **Stratified sampling:** partitions population into groups, then samples within each group.
- **Full-population testing:** suitable when population is small or risk/criteria demand 100% inspection.

### 12.3. Documenting Methodology

Records must capture population, selection criteria, count, method, selection date, selector, and generalization limits. If the assessed unit self-selected samples, state that explicitly due to bias risk.

### 12.4. Do Not Overgeneralize

Inspecting 10 tickets and finding zero errors does not automatically prove thousands of tickets are all compliant. Conclusions must respect methodology, sample size, population traits, and test objectives.

## 13. Chain of Custody

For sensitive evidence or items potentially used in investigations, disputes, or legal proceedings, manage collection and handoffs traceably.

### 13.1. Details to Record

- Evidence ID and description.
- Source and collection location.
- Collector and role.
- Date, time, time zone, and method.
- Source state at collection time.
- Tools, queries, or devices used where relevant.
- Hash/checksum or integrity verification method if applicable.
- Initial and subsequent storage locations.
- Recipients, transferors, and timestamps.
- Any copying, format conversion, or redaction.
- Rationale and approval for every action.

### 13.2. Preserving Originals

Keep originals or verbatim extracts in a controlled repository. When redacting or producing sharing copies, operate on copies and retain links to originals. Record redacted fields and rationale.

### 13.3. Hashes and Checksums

Hashes detect content alterations between checks. Hashes do not prove the original source is authentic, nor that data was collected completely. Combine hashes with source details, collector, timestamp, and preservation procedures.

### 13.4. Distinguishing Audit Evidence and Forensic Evidence

Audit evidence generally focuses on proving controls, scope, and activity within a period. Forensic evidence may require stricter preservation workflows for investigations or legal procedures. When investigations may be involved, coordinate with forensics and legal prior to taking actions that could alter data.

## 14. Protecting Data Within Evidence

GRC evidence can contain sensitive info like identities, customer data, configurations, network addresses, vulnerabilities, contracts, or investigation details.

### 14.1. Classifying Evidence

Apply organizational data classification policies to the evidence repository. Never assume all evidence is internal or broadly shareable.

### 14.2. Restricting Access Rights

Only authorized personnel with job need may view, download, edit, or share evidence. Separate metadata-edit permissions from content-modification permissions. For sensitive files, enforce strong authentication, access logging, and access reviews.

### 14.3. Redaction and Minimization

Mask names, addresses, identifiers, or unnecessary content before sharing with assessors. Redacted copies must retain enough info to verify assertions and link back to controlled originals.

### 14.4. Do Not Collect Authentication Secrets

Never place passwords, tokens, private keys, or similar secrets inside evidence packages. When proving secret protection, use configurations, metadata, or sanitized test outputs.

### 14.5. Retention and Disposal

Retention periods follow policies, contracts, legal duties, and audit/investigation needs. Upon expiry, dispose via verified procedures; check copies, exports, and supplier repositories as well.

## 15. Managing Missing or Unsatisfactory Evidence

Not every evidence request gets fulfilled smoothly. Categorize issues and handle transparently.

### 15.1. Common Scenarios

- Missing documents or logs for the assessment period.
- Document exists without approval.
- Evidence from wrong environment or legal entity.
- Evidence fails to cover the full period.
- Report lacks identifiable filters or population.
- Corrupted file, missing pages, or unreadable.
- Two sources provide conflicting information.
- Evidence created post-event yet presented as pre-existing.
- Supplier fails to provide records per commitments.
- Evidence contains sensitive data exceeding request scope.

### 15.2. Categorizing Evidence Gaps

| Type | Meaning | Handling Direction |
|---|---|---|
| Missing evidence | Required evidence does not exist | Determine if control executed and check alternative sources |
| Insufficient evidence | Evidence exists yet fails to prove conclusion | Request supplement or re-test |
| Stale evidence | Outdated or outside period | Retrieve in-period version or document limitation |
| Scope mismatch | Wrong system, legal entity, or environment | Clarify right scope and re-collect |
| Integrity concern | Signs of alteration or inauthenticity | Preserve, verify source, and escalate |
| Inconsistent evidence | Sources conflict | Reconcile, investigate root cause, and record results |
| Access restriction | Unauthorized to access source | Find secure delivery mechanism or record limitation |

### 15.3. Never Backdate Evidence

If a control activity was not performed, never fabricate minutes or alter dates to pretend it happened. Perform the control currently, log prior-period deviation, assess impact, and create a remediation plan. Newly created evidence must show its true creation time.

### 15.4. Using Alternative Evidence

When primary sources no longer exist, examine system logs, tickets, independent confirmations, or related data. Assess whether alternative evidence is sufficiently reliable and covers the assertion. Explicitly mark it as alternative evidence along with its limitations.

## 16. Collecting Evidence Across GRC Control Groups

### 16.1. Governance and Policy

Evidence may include:

- Policies and standards with codes, versions, and approvals.
- Approval minutes or decisions.
- Applicability list and communication confirmations.
- Periodic review records.
- Change history and rationale.

Verify policies were effective during the period, communicated to right audiences, and backed by enforcement mechanisms. A signed PDF alone does not prove staff were informed or procedures deployed.

### 16.2. Asset Ownership and Data Governance

Evidence may include asset inventories, owners, data classifications, data flows, sharing approvals, and review records. Check inventory scope, update dates, and newly added/unregistered assets.

### 16.3. Risk Assessment and Risk Treatment

Evidence may include assessment methodology, risk scenarios, scoring rationales, treatment decisions, action plans, risk acceptance approvals, and compensating control evidence.

### 16.4. IAM and SoD

Evidence may include effective permission lists, provisioning tickets, approvals, access reviews, revocation logs, conflict matrices, and exception records. Inspect service accounts, inherited rights, break-glass accounts, and supplier access.

### 16.5. Change Governance

Evidence may include change requests, risk classifications, impact assessments, approvals, test results, rollback plans, deployment logs, and post-implementation checks. For emergency changes, require justification, emergency-path approval, and post-execution review.

### 16.6. Incident Governance

Evidence may include incident IDs, severity tiers, Incident Commander assignments, SITREPs, decision logs, technical evidence, notifications, handoffs, closure criteria, and post-incident reviews. Separate verified facts from hypotheses.

### 16.7. Resilience and Continuity

Evidence may include BIAs, MTPD, RTO, RPO, MBCO, continuity plans, dependency diagrams, backup results, restore tests, DR exercises, and post-exercise actions. A successful backup job report does not replace tested recovery evidence.

### 16.8. Third-Party Governance

Evidence may include due diligence files, contracts, security addenda, subprocessor lists, assurance reports, periodic assessment results, supplier incidents, and exit records. Verify reports cover the exact services and periods used.

### 16.9. Compliance Mapping

Evidence may include requirement sources, clauses, obligation interpretations, control catalogs, mapping matrices, assessment results, exceptions, and operating evidence. Never use mapping counts as sole proof of compliance conclusions.

## 17. Working with Evidence Providers

Evidence collection is collaborative. Unclear requests lacking context waste time and yield unusable files.

### 17.1. State Purpose Clearly

Explain which criteria, period, and scope the evidence verifies. Providers need to know how information will be used and who has access.

### 17.2. Provide Templates and Examples

For recurring requests, use ERL templates, naming rules, metadata, and format examples. Templates should flex across sources while keeping mandatory fields.

### 17.3. Agree on Delivery Channels

Use approved repositories with access control, versioning, and logging. Avoid sending sensitive records via personal email or unmanaged apps.

### 17.4. Track and Send Reminders

Track deadlines, statuses, and accountable owners. When delayed, pinpoint root causes: unclear request, missing access, missing source data, or unexecuted control.

### 17.5. Handling Disagreements

If providers disagree on interpretation or requests, discuss criteria and rationale. Never pressure providers to alter evidence content. Escalate disagreements over applicability or scope to authorized decision-makers.

## 18. Automating Evidence Collection

Automation cuts manual work, boosts cadence, and improves tracking. However, source quality, access rights, data integrity, and human decisions require management.

### 18.1. Activities Suitable for Automation

- Generate evidence requests on schedule.
- Connect APIs to pull permission, change, or backup status reports.
- Collect logs and metadata from source systems.
- Flag files missing fields, periods, or formats.
- Assign IDs, rename, and update the Evidence Register.
- Remind providers and verifiers near deadlines.
- Detect expiring evidence or newer versions.
- Build evidence status dashboards per control.
- Generate redacted extracts per approved rules.

### 18.2. Reference Automation Workflow

~~~mermaid
flowchart TD
    A[Assessment schedule or trigger event] --> B[Generate evidence request]
    B --> C[Route to source owner]
    C --> D[Collect via API / controlled upload]
    D --> E[Validate schema, period, and scope]
    E --> F[Record metadata, ID, and hash]
    F --> G[Queue for verification]
    G --> H{Reviewer accepts?}
    H -->|No| I[Request supplement / log limitation]
    I --> D
    H -->|Yes| J[Link assessment and control]
    J --> K[Approve evidence package]
    K --> L[Retain, report, and monitor]
~~~

### 18.3. Human-in-the-Loop

Systems can confirm file receipt, validate schemas, and match IDs. Authorized humans must still confirm relevance, scope, conclusions, and exception acceptance. Never let tools auto-mark controls "effective" simply upon receiving a file.

### 18.4. Managing Integration Permissions

Accounts or service principals collecting evidence require least privilege, clear API scopes, protected and rotated secrets. Logs must track accesses, extracted data, errors, and accountable persons. Never grant global admin rights merely for collection convenience.

### 18.5. Automated Quality Checks

Automated rules can check:

- Correct requirement and control IDs?
- Matching period and scope?
- Required fields populated?
- File readable and correct format?
- Duplicate or older versions?
- Hash changed post-registration?
- Provider authorized for the source?

These checks do not replace evaluating content and context.

## 19. Assessment Evidence Packages

An evidence package is a structured collection of evidence, metadata, links, and notes needed for assessors to verify a control or requirement group.

### 19.1. Package Structure

~~~text
EVIDENCE-PACKAGE/
  README.md
  scope-and-period.md
  evidence-register.csv
  requirements/
    obligation-list.csv
  controls/
    control-catalog.csv
  evidence/
    EV-IAM-004/
      original/
      working-copy/
      metadata.yml
      validation-notes.md
    EV-CHG-021/
      original/
      metadata.yml
      validation-notes.md
  assessments/
    control-assessment.csv
  findings/
    gap-register.csv
  approvals/
    package-approval.pdf
~~~

This is an illustrative logical structure. Organizations may use GRC platforms or other document stores supporting permissions, versioning, logging, and linking.

### 19.2. Package README

The README should describe:

- Package purpose and scope.
- Legal entity, systems, services, and assessment period.
- Versions of requirement and control lists.
- How to read evidence IDs.
- Sources and verification statuses.
- Limitations, exceptions, and missing evidence.
- Contacts and update dates.

### 19.3. Separating Originals and Working Copies

Originals preserve content exactly as received from sources. Working copies may be filtered, reformatted, or redacted. Document the link between both copies, who acted, and what modifications occurred.

### 19.4. Linking to Conclusions

Every assessment conclusion must point to specific Evidence IDs. When conclusions rely on multiple evidence items, state each item's role and how they support the assertion. If evidence conflicts, document resolution.

## 20. Hands-On Example: Collecting Evidence for Access Reviews

### 20.1. Requirement

Control CTRL-IAM-03 mandates application owners review sensitive access rights on an approved schedule, confirm each permission remains appropriate, and track revocation of unnecessary rights.

Example scope is the production CRM system in Q4. Assessors must verify:

1. Was the population of users and sensitive permissions fully identified?
2. Did authorized individuals conduct the review within the period?
3. Were keep or revoke decisions recorded?
4. Were permissions flagged for revocation actually revoked?
5. Do exceptions carry owners, rationale, and timeframes?

### 20.2. Building the ERL

| Request ID | Evidence to Collect | Source | Provider |
|---|---|---|---|
| ERL-01 | Account list and effective permissions at review time | IAM/CRM | IAM owner |
| ERL-02 | Sensitive permission definition and application scope | Control catalog/CRM | Application owner |
| ERL-03 | Access review records, reviewers, and completion date | IGA | Application owner |
| ERL-04 | List of revocation decisions and rationale | IGA | Reviewer |
| ERL-05 | Tickets and logs proving permissions were revoked | ITSM/IAM | IAM operations |
| ERL-06 | Active exceptions and approvals | GRC | Risk owner |

### 20.3. Collection

The collector requests effective permissions from IAM with explicit filters: production CRM tenant, sensitive permission groups, snapshot date, and inherited-permission calculation method. Access review records are pulled from IGA, including reviewer identities, timestamps, decisions, and notes. Revocation tickets are pulled from ITSM and reconciled against post-action permission state.

### 20.4. Verification

The assessor checks whether the permission population includes service and administrative accounts, then samples revocation decisions to cross-check:

- Revocation decision in the access review.
- Ticket assigned to IAM operations.
- Necessary approval or confirmation.
- Change execution log.
- Post-change effective permission report.

If a ticket closed yet permissions remain active, evidence fails to prove permissions were revoked. Open clarification, identify root cause, and evaluate impact.

### 20.5. Illustrative Conclusion

Suppose records show access reviews occurred on time, yet two permissions marked for revocation lack confirmation logs and still appear in effective permission reports. An appropriate conclusion is that the review operated yet post-review execution remains incomplete; the control cannot be deemed fully effective. Log a gap, assess privilege severity, assign owner remediation, and re-verify.

### 20.6. Illustrative Evidence Register

| Evidence ID | Description | Source | Inspection | Outcome |
|---|---|---|---|---|
| EV-CRM-01 | Effective permission list | IAM | Scope, inherited rights, timestamp | Accepted |
| EV-CRM-02 | Access review record | IGA | Reviewers, date, decisions | Accepted |
| EV-CRM-03 | Revocation tickets | ITSM | Link to decisions and executors | Accepted with limitation |
| EV-CRM-04 | Post-revocation permission log | IAM | Actual permission state | Gap identified |
| EV-CRM-05 | Exception list | GRC | Owners, approvals, expiry dates | Accepted |

## 21. Hands-On Example: Evidence for Recovery Testing

### 21.1. Requirement

Control CTRL-BCP-02 requires critical services undergo scheduled recovery testing with outcomes evaluated against approved RTO/RPO.

### 21.2. Evidence to Collect

- Approved BIA and RTO/RPO/MBCO targets.
- Test plan and scenarios.
- System, data, and dependency scope.
- Test window approval and rollback plan.
- Backup/restore logs and actual durations.
- Data integrity verification results.
- Business owner confirmation.
- Deviations, findings, and remediation actions.

### 21.3. Quality Inspection

Assessors must verify whether testing covered the end-to-end service or just one server. If CRM depends on IAM, DNS, and integration gateways, restoring only the database fails to prove the full service recovered.

Compare actual durations against RTO, data loss against RPO, and sustained functions against MBCO. If reports state "success" without timings or data checks, evidence is insufficient to conclude targets were met.

## 22. Working with Supplier Evidence

Suppliers may provide certifications, assurance reports, test results, policies, or attestation letters. Verify:

- Issuer and authenticity.
- Covered services, legal entities, and locations.
- Reporting period and validity dates.
- Assessed criteria or frameworks.
- Exceptions, findings, and assessor opinions.
- Controls the customer must operate independently.
- Subprocessors and uncovered dependencies.
- Applicability to the specific service the organization consumes.

A report may hold an unqualified opinion yet cover only one data center or one product. Cross-check against contract scope and real architecture. If uncovered gaps remain, gather supplemental evidence or log risks.

## 23. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Evidence requester | Defines questions, criteria, scope, and deadlines |
| Evidence provider/source owner | Supplies accurate records from authoritative sources and explains limitations |
| Control owner | Confirms control purpose, scope, and operation |
| Evidence collector | Collects, logs metadata, stores originals, and updates register |
| Reviewer/assessor | Checks suitability, completeness, accuracy, and forms assertions |
| GRC program owner | Manages methodology, templates, repositories, and reporting |
| Legal/Privacy | Guides sensitive data handling, obligations, and legal preservation |
| Information security | Defines protection requirements and assists checking technical sources |
| Records manager | Manages retention, retrieval, and disposal |
| Internal audit | Conducts independent assessments per audit scope |

During assessments, evidence providers should not decide effectiveness conclusions for controls they operate. Assessors must maintain proper independence and declare conflicts of interest if any.

## 24. Metrics for Monitoring Evidence Processes

| Metric | Meaning | Note |
|---|---|---|
| On-time evidence receipt rate | Coordination and readiness capability | Analyze by source and control group |
| First-pass acceptance rate | Quality of requests and supplied data | Needs clear acceptance criteria |
| Clarification request rate | Clarity and completeness levels | Analyze root causes of gaps |
| Time from request to acceptance | Collection cycle efficiency | Separate wait time and verification time |
| Complete metadata rate | Traceability | Verify source, period, scope, and provider |
| Stale evidence rate | Maintenance quality | Track validity periods and dates |
| Automated source rate | Automation coverage | Does not imply higher reliability without verification |
| Findings due to missing evidence | Proof gaps | Distinguish unexecuted activity vs missing record |
| Evidence retrieval success rate | Assessment readiness | Check permissions and repository availability |
| Evidence repo access violations | Record protection effectiveness | Track investigations and handling |

Metrics need definitions, data sources, measurement periods, owners, and action thresholds. Never optimize first-pass acceptance rates by lowering quality standards.

## 25. Deliverables on Handoff

Upon concluding a collection cycle, the lead should hand over:

- Updated Evidence Request List with statuses.
- Evidence Register with complete IDs and metadata.
- Structured evidence package.
- List of missing, rejected, or limited evidence.
- Quality and integrity inspection results.
- Sampling records and testing methodology.
- Transfer logs or chain of custody where applicable.
- Links connecting evidence, requirements, controls, and assessments.
- List of findings and actions needing remediation.
- Package approval confirmation and retention owner.

Handoffs must clarify what is verified, where evidence is lacking, and which limitations affect conclusions. Never simply drop a folder of files without a register or navigation guide.

## 26. Comprehensive Practice Exercise

### 26.1. Scenario

An enterprise operates a CRM service shared across three business units. During an assessment period, it must substantiate four control groups:

1. Sensitive access permissions are approved and reviewed.
2. Production configuration changes are assessed and approved.
3. Administrative logs are collected and protected.
4. The service can recover to approved targets.

Data sources include IAM, ITSM, SIEM, backup platform, document repository, and the CRM vendor. Some records may hold customer data and sensitive technical details. The period saw one emergency access request, one emergency change, and one recovery test that missed its RTO.

### 26.2. Tasks

1. Define assessment scope, period, legal entities, and environments.
2. Build at least 12 ERL rows covering all four control groups.
3. Identify authoritative sources, providers, and verifiers for each request.
4. Design an Evidence Register with metadata and statuses.
5. Indicate which evidence is design, implementation, and operating.
6. Propose sampling methods for access requests and changes.
7. Design quality checks for completeness, accuracy, timeliness, and integrity.
8. Detail how customer data and sensitive technical info are protected in the package.
9. Handle three exceptions: emergency access, emergency change, and failed-RTO recovery test.
10. Draft preliminary evidence-based conclusions stating limitations and next actions.

### 26.3. Deliverables

Learners must submit:

- Assessment scope and criteria.
- Evidence Request List.
- Evidence Register.
- Evidence package structure.
- Quality check minutes.
- Sampling table and reconciliation results.
- List of gaps/limitations.
- Control assessment notes and proposed actions.
- List of evidence requiring special preservation.

### 26.4. Scenario Handling Hints

Emergency access requires rationale, emergency-path approver, timeframe, and post-review; a ticket alone does not prove compliance. Emergency changes require execution logs, rationale, approvals, and post-deployment review. A failed-RTO recovery test is evidence of a capability gap—never omit it from the package or alter reports to show success. Record actual timings, impacts, interim measures, risk acceptors, and remediation plans.

## 27. Product Self-Assessment Criteria

| Criterion | Satisfactory When |
|---|---|
| Scope | States legal entities, systems, environments, period, and control groups |
| ERL | Every request states question, criteria, source, provider, and deadline |
| Evidence Register | Every item has ID, metadata, status, and links |
| Quality | Checks relevance, completeness, accuracy, timeliness, and integrity |
| Sampling method | States population, selection approach, size, and generalization limits |
| Data protection | Covers classification, permissions, redaction, and retention |
| Exceptions | Records accurate timestamps, authority, risk, and post-reviews |
| Conclusions | Does not overreach beyond what evidence proves |
| Traceability | Others can locate sources, re-verify, and follow reasoning |
| Handoff | Includes package, gap list, accountable persons, and next steps |

## 28. Common Mistakes

- **Collecting files before defining questions:** ending up with many files without knowing what they prove.
- **Using policies alone as evidence:** fails to prove deployment or operation.
- **Omitting period and scope:** using wrong-environment or out-of-period data.
- **Trusting single screenshots:** unverified sources, filters, and completeness.
- **Using opaque summary reports:** impossible to reproduce or verify input data.
- **Confusing Received and Accepted:** treating file receipt as verified proof.
- **Letting providers pick samples:** risks bias and hiding exceptions.
- **Modifying original evidence:** destroys verifiability and integrity.
- **Backdating records:** misrepresents timelines or hides unexecuted activities.
- **Failing to manage copies:** losing track of originals vs redacted or converted copies.
- **Collecting excessive sensitive data:** raises risk and violates data minimization.
- **Skipping chain of custody:** unable to reconstruct transfer of critical evidence.
- **Omitting limitations:** conclusions appear surer than evidence supports.
- **Dropping gap follow-ups:** supplemental requests get forgotten and stall assessments.
- **Automating without verification:** files sync cleanly yet hold wrong or incomplete scope.

## 29. Conclusion

Evidence collection is a planned process producing reliable records to verify requirements, controls, risks, and GRC decisions. Collectors must start from assessment questions and criteria, define exact scope, authoritative sources, providers, and collection methods. Every item requires metadata and checks for relevance, completeness, accuracy, timeliness, authenticity, integrity, and traceability. Originals must be protected; working and shared copies must maintain clear lineage; missing or conflicting evidence must be logged transparently. When ERLs, the Evidence Register, evidence packages, and verification workflows operate consistently, organizations can support independent assessments, make justified decisions, and maintain audit-ready records.
