# Audit Request

During operations, an organization may receive requests for information or evidence from independent auditors, regulators, customers, partners, certification bodies, or service assessors. Requests may concern information security policies, risk registers, access control outcomes, incident management, backups, suppliers, or data processing. If each department answers independently and sends documents in its own way, the organization risks providing inconsistent information, exposing out-of-scope data, or missing deadlines.

An **audit request** is a formal or traceable request from an assessing party to obtain information, documents, evidence, explanations, or access needed to conduct an audit or assessment. Audit request management is the process of receiving, verifying, classifying, scoping, assigning owners, collecting and reviewing evidence, responding with proper authority, tracking follow-up questions, and maintaining records until the request is closed.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, risk appetite definition, impact assessment, and treatment selection through residual risk tracking. Audit request management helps the organization demonstrate those activities to external assessors. A sound process connects requests to risk owners, control owners, action owners, and actual evidence; ensuring responses are well-founded, consistent, approved, and appropriately protected.

## Learning objectives

After this lesson, learners will be able to:

- Explain an audit request and the role of external audit request management processes.
- Distinguish audit requests from routine information inquiries, legal demands, customer assessments, and consulting engagements.
- Classify requests by sender, purpose, sensitivity, deadline, and scope.
- Verify validity, authority, scope, and intake channels before providing information.
- Assign request owners, evidence owners, subject matter experts, and approvers.
- Collect, inspect, approve, and transfer traceable evidence.
- Manage interviews, system access, sampling, follow-up questions, and findings.
- Protect sensitive data, personal data, trade secrets, and security information.
- Track deadlines, exceptions, corrective actions, and audit request closure.

## 1. What is an audit request?

An audit request is a request issued during an audit or assessment asking the assessed entity to provide information necessary for the engagement. A request may ask for a document, dataset, transaction sample, interview, control walkthrough/demonstration, or permission to observe a process.

Examples:

- Provide the access management policy and approval evidence for the current version.
- Provide the list of privileged accounts on a system during the audit period.
- Demonstrate that terminated employee accounts were revoked on time.
- Provide data restore test reports and remaining open issues.
- Explain how the organization assesses supplier risks and tracks exceptions.
- Arrange a discussion with the risk owner regarding the risk acceptance process.
- Allow the auditor to observe a control or inspect configurations within an approved scope.

Requests may arrive as a PBC (Prepared by Client) list, an audit portal entry, official email, questionnaire, regulatory demand letter, or ticket on an assessment platform. Regardless of channel, the organization must log the content, source, owner, deadline, and processing status.

### Audit requests are more than file transfers

A request may require explaining context, confirming an event, demonstrating a workflow, or answering follow-up inquiries. Therefore, management must cover discussions and decisions, not merely storing submitted files.

### Audit requests must align with objectives and criteria

Recipients must understand which audit objective the request supports, which criteria apply, and which period is under review. The same document may serve multiple purposes, yet scope and interpretation can vary.

## 2. Types of external audit and assessment requests

Not every external request belongs to the same audit category. Proper classification clarifies authority, obligations, sharing methods, and response depth.

| Request type | Common sender | Content examples | Key considerations |
|---|---|---|---|
| Financial audit | Independent auditor | Access to financial systems, data changes, segregation of duties | Link IT controls to financial reporting and audit period scope |
| Compliance or regulatory audit | Regulator or authorized body | Compliance evidence, handling records, and reports | Verify authority, deadlines, and record preservation obligations |
| InfoSec assessment | Customer, partner, or assessment firm | Policies, controls, vulnerability management, incident response | Check contract terms, scope, and information protection methods |
| Supplier assessment | Customer or supply chain management unit | Security questionnaires, audit reports, control evidence | Do not disclose other customers' data or out-of-scope information |
| Certification assessment | Certification body or assessor | Management system documents, control records, operating samples | Verify certification scope, sites, and period |
| Due diligence | Investor, partner, or acquirer | Risk governance, incidents, dependencies, and maturity level | Confirm NDAs, intended use, and recipients |
| Contractual service audit | Customer or service client | SLAs, incident reports, test results, and remediation plans | Adhere to audit rights and contractual boundaries |

### Distinguishing audit requests from legal demands

A demand letter from a regulator may be legally mandatory under statutory authority, whereas a customer request may rest on a contract or service agreement. The two must not be handled identically. Basis, signatory, scope, and deadlines must be verified; escalate to legal or compliance when necessary.

### Distinguishing independent audit from customer assessment

Customers may send questionnaires or request evidence to decide whether to continue using a service. This may be a third-party assessment activity, but it is not necessarily an independent audit under professional standards. The organization must label the activity accurately and not describe a self-assessment questionnaire as an independent audit report.

## 3. Principles of audit request management

### Single intake and tracking point

There should be a single coordination point, typically within audit liaison, GRC, compliance, or a designated team. This coordinator logs requests, assigns work, tracks deadlines, and manages communications; they do not necessarily own all evidence or approve every response themselves.

### Evidence-based responses

Every answer must have verifiable support. Where evidence does not exist, limitations must be stated clearly and handling agreed upon. Never speculate, overstate compliance levels, or fabricate new documents to appear as if they existed during the audited period.

### Proper scope and authority

Provide only information aligned with verified purpose and scope. Senders must have sharing rights; approvers must hold authority over the relevant information class and commitments.

### Information protection

Audit evidence may contain personal data, trade secrets, customer data, system configurations, or security weakness details. Apply classification, access restrictions, encryption in transit, approved sharing channels, and appropriate retention periods.

### Maintaining integrity and traceability

Track which document was provided, which version, who approved it, to whom it was sent, when, and through which channel. If an updated version replaces an earlier one, retain history and the reason for update.

### Avoiding interference with auditor independence

The organization has the right to verify authority, protect data, and agree on access scope, but should not pressure auditors to alter conclusions or drop valid findings. Any access restrictions must be justified, documented, and communicated through proper channels.

## 4. Roles and responsibilities in request management

An audit request typically spans multiple departments. Coordinators, evidence owners, specialist responders, and approvers must be clearly defined.

| Role | Responsibilities |
|---|---|
| Audit liaison / Request coordinator | Receive, register, classify, coordinate, and track all requests |
| Request owner | Accountable for handling a specific request from intake through closure |
| Evidence owner | Confirm source, completeness, and accuracy of evidence within their domain |
| Risk owner | Explain risk scenarios, assessments, and risk management decisions within authority |
| Control owner | Explain control design, operation, frequency, and evidence |
| System / Asset owner | Confirm systems, assets, scope, and access conditions |
| Subject matter expert (SME) | Answer domain questions and provide technical or business explanations |
| Legal / Privacy / Compliance | Review obligations, sharing rights, personal data, and contractual limits |
| Information security | Review how security information and sensitive evidence are shared |
| Approver | Approve responses or external sharing per authority matrix |
| Executive sponsor | Resolve high-level escalations and ensure resources and prioritization |
| External auditor / assessor | State objectives, criteria, requests, procedures, and feedback within engagement scope |

### Request owner is not necessarily evidence owner

The request owner coordinates the request. The evidence owner is accountable for data or documents produced within their domain. One request may require multiple evidence owners, but should have one primary request owner to prevent gaps.

### Responders must have relevant expertise

Those answering on risk management processes must understand risk governance; those answering on configurations must understand the system; those answering on contracts must coordinate with legal or vendor management. A central coordinator should not guess answers on behalf of domain owners.

### Approver does not replace content verification

The approver authorizes external release within authority. The evidence owner must still confirm the document's accuracy, origin, and scope. This separation reduces the risk of an approver inadvertently signing off on unverified technical content.

## 5. Receiving and verifying requests

Upon receipt, the first step is verifying the source and understanding the content before assigning tasks or sending data.

### Verify the sender

Check organization name, contact person, role, contact details, authorization letter, or contractual relationship. For sensitive or unusual requests, verify through a known contact channel rather than replying directly to the incoming address.

### Verify basis and purpose

Clarify which contract, audit clause, regulation, engagement letter, or assessment program underpins the request. Identify who will use the results, for what purpose, who the recipients are, and whether reuse or publication restrictions apply.

### Verify scope and period

Check legal entities, units, services, systems, locations, environments, data, and timeframe. If a request asks for "all information security records," clarify record types, objectives, and period rather than sending entire internal folders.

### Verify deadlines and priority

Record receipt date, response due date, timezone if relevant, check-in milestones, and consequences of delay. Identify requests tied to critical findings, legal obligations, or executive decisions to prioritize appropriately.

### Clarify ambiguous requests

If a request fails to specify documents, criteria, or samples, the coordinator must ask the auditor via formal channels. Log answers and scope changes so all parties share the same understanding.

### Check for duplicate requests

A request may overlap with evidence already provided in a prior wave or existing assurance report. Prior documents may be referenced if scope, period, recipients, and usage rights align; do not assume an old report automatically satisfies a new request.

## 6. Registering and classifying requests

Every request needs an identifier and status for end-to-end tracking. A GRC platform, ticketing system, or controlled register may be used.

### Minimum required fields

| Field | Content |
|---|---|
| Request ID | Unique identifier |
| Audit / Assessment ID | Engagement or assessment program ID |
| Request title | Short descriptive title of the request |
| Request source | Organization, sender, and role |
| Basis / authority | Contract, regulation, engagement letter, or request basis |
| Purpose | Intended use of the information |
| Scope | Legal entity, service, system, data, and period |
| Request date | Date received |
| Due date | Response deadline and interim milestones |
| Priority | Priority level and rationale |
| Request owner | Request coordinator/owner |
| Evidence owner(s) | Owners of evidence sources |
| Approver | Response approver |
| Sensitivity | Information classification level |
| Status | Processing status |
| Evidence reference | Location or ID of evidence document |
| Submission log | Version, sender, timestamp, and delivery channel |
| Follow-up / closure | Follow-up questions, outcome, and closure date |

### Classification by request type

- Policy or procedure documents.
- System lists, reports, or datasets.
- Control evidence or transaction samples.
- Interviews or owner confirmations.
- Observation, demonstration, or supervised access.
- Follow-up questions or finding confirmations.
- Requests involving incidents, legal matters, or sensitive data.

### Classification by sensitivity

Information may be public, internal, confidential, personal data, trade secrets, or critical security information. Classification dictates storage, access permissions, redaction methods, and transfer channels.

### Classification by priority

Prioritization should weigh deadlines, risk level, obligations, impact, and dependencies. Do not sort strictly on a first-come email basis; regulatory demands or issues affecting safety, critical services, or sensitive data may require expedited handling.

## 7. Assigning and coordinating requests

Once verified, the request coordinator translates the request into concrete tasks with owners and deadlines.

### Break requests into work items

A large request may contain multiple documents or questions. Split it into items with separate scope, evidence owners, reviewers, approvers, and due dates. This reveals which parts are complete and which are blocked.

### Assign the right owner

Select evidence owners based on the systems, processes, or documents they manage. If a request spans multiple units, designate one primary request owner and a list of collaborating owners.

### Set internal deadlines ahead of external deadlines

Set evidence owner deadlines ahead of the auditor's due date to allow time for review, revision, approval, and delivery. Account for large data extractions, legal reviews, redaction, and source verification.

### Identify dependencies

A response may depend on vendor reports, data extracts, legal approval, or leadership confirmation. Record dependency owners, target dates, and contingency plans if delayed.

### Monitor workload and capacity

When multiple requests run concurrently, the request coordinator must report workload, scheduling conflicts, and late-delivery risks. The executive sponsor can help reprioritize resources or unblock dependencies.

## 8. Collecting and inspecting evidence

Evidence must accurately reflect the subject matter, period, and criteria. Never submit a file merely because its filename sounds relevant.

### Define required evidence

For each request, document the question to answer, evaluation criteria, evidence type, period, and scope. A request regarding operating effectiveness generally requires operational execution records, not merely policies or design diagrams.

### Verify source and integrity

Verify the originating document source, system, extraction timestamp, extractor, filters, scope, and mutability. If data is manually compiled, document the methodology and reviewer.

### Verify completeness

Reconcile total record counts, system lists, date ranges, and filter criteria. For example, a privileged account list must be reconciled against identity sources and systems outside IAM if they are not synchronized.

### Verify suitability

Ensure evidence directly supports the question. A vulnerability scan report alone does not prove vulnerabilities were remediated; tickets, post-fix configurations, and verification re-scan results are needed.

### Verify consistency

Compare content across policies, procedures, reports, interviews, and system data. If documentation specifies one frequency while logs show another, clarify before submitting.

### Confirm with evidence owner

The evidence owner confirms the material comes from the right source, period, and scope and contains no unapproved data. The request owner checks whether the request is completely answered; the reviewer checks quality and consistency.

## 9. Managing PBC lists and evidence per request

A PBC (Prepared by Client) list is the inventory of documents or information the auditee must prepare. It helps both parties align on requests, statuses, and delivered items.

### PBC list structure

| Field | Description |
|---|---|
| PBC reference | Request reference code |
| Auditor request | Request content as phrased by the auditor |
| Clarification | Agreed explanation of scope or criteria |
| Internal task | Internal work required to fulfill |
| Owner | Request owner and evidence owner |
| Internal due date | Internal deadline |
| Auditor due date | External deadline |
| Evidence link / ID | Reference to approved evidence |
| Reviewer / Approver | Reviewer and approver |
| Submitted date | Date submitted |
| Auditor status | Pending review, accepted, follow-up needed, or closed |
| Notes | Questions, limitations, exceptions, and history |

### Status management

Recommended statuses include:

| Status | Meaning |
|---|---|
| New | Newly received, unassigned |
| Clarification needed | Content or scope requires clarification |
| Assigned | Owner and internal deadline assigned |
| In progress | Collecting or preparing evidence |
| Internal review | Checking quality and sharing authorization |
| Pending approval | Awaiting external release approval |
| Submitted | Delivered to the assessing party |
| Follow-up | Auditor requested further explanation or evidence |
| Accepted / Closed by auditor | Auditor confirmed no further information is needed for that item |
| Blocked | Blocked due to dependencies, access, or other issues |
| Rejected / Rework | Evidence did not meet requirements or must be re-prepared |

"Submitted" status does not mean the auditor has accepted the evidence. Close an item only when there is confirmation that the request has been resolved as mutually agreed.

### Version management

Each submission requires a version or evidence ID, date, sender, and change summary. If replacing a previously submitted document, document the reason, notify via the proper channel, and retain both old and new versions per record retention policies.

## 10. Protecting data and sensitive information

An audit request does not automatically authorize sharing all data. The organization must balance legitimate access rights with information protection duties.

### Identify classification and sharing basis

Before sending, determine whether data contains personal data, customer data, trade secrets, credentials, keys, sensitive configurations, vulnerability details, or third-party information. Check contracts, NDAs, legal obligations, and intended use.

### Data minimization

Provide only what is needed to answer the request. Selected samples, aggregations, pseudonymization, or limited extracts may be used if aligned with audit objectives and accepted by the auditor. Do not redact data in a way that strips the evidence of meaning.

### Redaction and anonymization

When redacting, inspect both primary content and metadata, filenames, comments, hidden sheets, free-text fields, and embedded objects. Redaction does not equal full anonymization; assess whether recipients could re-identify subjects from remaining attributes.

### Transfer channels

Use approved portals or sharing channels featuring authentication, restricted access, and activity logging. Avoid sending sensitive files via personal channels or public links. If an auditor-provided channel must be used, verify and inspect its security controls.

### Restrict access rights

Grant access strictly on a need-to-know basis by role, duration, and scope. Revoke access once work concludes or when a recipient leaves the engagement. Monitor downloads and re-sharing where tooling supports it.

### Protect security secrets

Details on architecture, weaknesses, defensive configurations, privileged accounts, and response playbooks can elevate risk if leaked. Coordinate with information security to provide sufficient evaluation visibility while limiting exposure.

### Do not arbitrarily refuse valid requests

If privacy, confidentiality, or contractual concerns arise, escalate to appropriate functions to establish safe sharing, redaction, or restriction grounds. Neither unilaterally reject a valid request nor send full datasets unverified.

## 11. Managing interviews and access rights

Some audit requests involve live discussions, process observation, or supervised access. Preparation ensures accuracy and appropriate scope.

### Interview preparation

- Define objectives, participants, topics, and duration.
- Assign SMEs suited to each topic.
- Prepare reference materials and relevant evidence.
- Agree on note-taking, audio, or video recording rules if applicable.
- Clarify what information may be shared and who holds approval authority.
- Log unanswered questions and follow-up owners.

### Honest and scoped responses

Interviewees must answer based on verified knowledge and evidence. If uncertain, log the question to verify rather than guessing. Never claim a control operates continuously without evidence covering the entire period.

### System access management

If an auditor requires observation or access, define accounts, roles, environments, duration, permitted actions, supervision, and revocation procedures. Prefer dedicated accounts, least privilege, and appropriate environments. Never share passwords or shared accounts.

### Observing and demonstrating controls

Before a walkthrough, agree on scenarios and criteria, without staging outcomes or altering data to create a false impression. Record the system, version, timestamp, operator, and any limitations of the demonstration.

### When access requests exceed scope

If a request could impact production systems, third-party data, or safety functions, evaluate permissions and impact beforehand. Propose alternatives such as supervised observation, controlled extracts, test environments, or independent evidence while documenting limitations and rationale.

## 12. Communicating with auditors and handling follow-up questions

Structured communication prevents misunderstandings and preserves decision trails.

### Single formal communication channel

Designate primary and backup contacts alongside a logged communication channel. Significant exchanges—such as scope changes, deadline extensions, limitation acceptance, or finding confirmations—must be documented in writing.

### Clarifying follow-up questions

When auditors ask follow-up questions, link them to the relevant request ID, previously submitted evidence, missing items, and whether scope has shifted. Record new deadlines and owners.

### Maintaining consistent answers across discussions

When multiple SMEs participate, the request owner should consolidate answers and verify consistency against submitted documents. If a prior answer is found inaccurate, proactively issue a correction through official channels and log the history.

### Managing disagreements

If the organization disagrees with an interpretation or finding, present clear evidence, criteria, and reasoning. Record both parties' perspectives and follow resolution workflows. Do not pressure or ask auditors to delete findings simply because outcomes are unfavorable.

### Tracking commitments and response dates

Every promise to provide documents, clarifications, or complete actions must enter the register. If deadlines cannot be met, notify early with reasons and proposed dates or alternatives; extensions require recipient agreement where applicable.

## 13. Handling findings and issues arising during an audit

Audit requests may lead to findings or questions about control gaps. Organizations must distinguish answering requests from managing findings.

### Fact verification

When an auditor raises an issue, request details on criteria, samples, period, and supporting evidence. The assessed unit must inspect data, confirm scope, and provide counter-evidence if available. Never dismiss a concern with verbal explanations alone.

### Root cause and impact analysis

If a finding is confirmed, analyze root causes, affected systems or units, duration, impact, and recurrence likelihood. Link findings to risk IDs, control IDs, incident IDs, or issue IDs where available.

### Management response

Responses should state agreement or disagreement, rationale, severity, actions, action owners, deadlines, and interim measures. Where disagreeing, clearly identify criteria or evidence not yet considered.

### Do not confuse responding with closing a finding

Submitting an action plan does not mean a finding is remediated. Implementation must be tracked, evidence checked, and effectiveness verified per workflow. Auditors may issue reports before actions finish; the organization must continue tracking post-audit.

### Critical findings or immediate threats

If a request uncovers an immediate severe threat to data, services, obligations, or people, activate internal escalation and incident response channels immediately. Do not wait until the audit concludes to address a risk requiring urgent action.

## 14. Managing deadlines and schedule

Audit timelines are typically fixed and carry multiple dependencies. Schedule management must begin immediately upon intake.

### Backward planning

Working backward from external deadlines, set internal milestones for collection, review, approval, and delivery. Build buffers for clarifications, large datasets, redaction, and external dependencies.

### Monitoring delay indicators

Watch for warning signs:

- Missing evidence owner or unconfirmed assignment.
- Unclear scope or criteria.
- Evidence requiring extraction across multiple systems.
- Incomplete legal or privacy reviews.
- Unresponsive suppliers.
- Incomplete or discrepant data.
- Follow-up requests arriving close to deadlines.

### Early escalation

If a request risks delay, the request owner must alert the coordinator and sponsor, detailing blocked items, impact, options, and required decisions. Never wait until overdue to report.

### Handling urgent requests

Regulatory or incident-related requests may carry special deadlines. Verify authority and route immediately; never arbitrarily delay or send unverified information. Legal, compliance, and leadership must engage according to severity.

## 15. Closing audit requests and archiving records

Requests should be closed only once fully addressed within scope and backed by confirmation trails.

### Closure criteria

- Request content answered or limitations mutually agreed.
- Evidence reviewed and approved prior to release.
- Submission date, sender, recipient, and version recorded.
- Follow-up questions resolved or spun off into tracked action items.
- Resulting findings or actions linked to corresponding records.
- Temporary access rights revoked.
- Records archived per retention policies and applicable obligations.

### Record retention

Records may include the original request, clarifications, assignments, source documents, submitted evidence, approvals, transfer logs, follow-up questions, responses, findings, and closure decisions. Protect records according to classification and retention schedules.

### Documenting limitations and exceptions

If part of the information cannot be shared due to legal, contractual, or security restrictions, document the reason, approver, and proposed alternatives. If the auditor accepts a limitation or withdraws a request, retain confirmation.

### Post-audit lessons learned

After closure, evaluate turnaround times, evidence quality, recurring requests, bottlenecks, and findings. Update the evidence library, improve control processes, and standardize frequently used responses where suitable.

## 16. Tools and evidence repositories

Processes may be supported by GRC platforms, ticketing systems, collaborative documentation, evidence repositories, or audit portals. Tooling does not replace verification and approval accountability.

### Evidence library

An evidence library can store reusable standard artifacts such as policies, diagrams, procedures, control reports, and assessment results. Each item requires an owner, version, effective date, classification, review cycle, and permitted sharing scope.

### Linking instead of uncontrolled copying

Where appropriate, use document IDs or controlled links to avoid conflicting copies. If a point-in-time snapshot must be sent, archive the exact submitted version with metadata for traceability.

### Access control and logging

Repositories must control who can view, download, edit, or share evidence. Access logs and version histories support investigations if errors or improper sharing occur.

### Controlled automation

Workflows can trigger deadline reminders, owner assignments, mandatory field checks, and sensitive-request alerts. Automation should not automatically transmit sensitive data or self-approve responses without adequate controls.

## 17. Metrics for tracking audit request processes

Metrics should reflect speed, quality, security, and outcomes—not merely document counts.

| Dimension | Sample metric | Meaning |
|---|---|---|
| Timeliness | On-time request response rate | Measures ability to meet deadlines |
| Speed | Mean time from intake to owner assignment | Detects coordination bottlenecks |
| Quality | First-pass evidence acceptance rate | Evaluates suitability and completeness |
| Clarification | Follow-up rounds per request | Identifies ambiguous requests or incomplete responses |
| Security | Misdirected sharing or unauthorized access incidents | Tracks evidence handling risk |
| Ownership | Rate of requests with confirmed request and evidence owners | Measures clarity of accountability |
| Overdue | Blocked or overdue requests by root cause | Supports escalation and resource allocation |
| Reuse | Rate of requests fulfilled using current verified library evidence | Evaluates evidence library quality |
| Remediation | Rate of post-audit actions completed and verified on time | Tracks finding resolution |
| Improvement | Recurring issues across audit cycles | Identifies unresolved root causes |

Each metric requires a definition, denominator, data source, frequency, owner, and alert threshold. High on-time response rates do not prove content accuracy; high acceptance rates must also consider whether auditors had adequate scope and access.

## 18. Practical scenario: access management evidence request

An external auditor is evaluating IT controls related to a transaction processing system. The auditor requests the access management policy, privileged account list, access approval evidence, and quarterly review results.

### Intake and clarification

The audit liaison registers the request, verifies the auditor and audit scope, and logs the evaluation period and due date. The request owner asks whether the auditor needs all privileged accounts or a system-based sample, clarifies the definition of privileged accounts, and confirms how service accounts are handled.

### Assignment

- Policy evidence owner supplies the version effective during the period.
- IAM owner extracts account lists and provisioning histories.
- System owner confirms non-IAM accounts and system scope.
- Control owner provides review records and revocation evidence for unneeded access.
- Information security reviews sensitive data and sharing methods.
- Approver authorizes release under established authority.

### Evidence verification

The team reconciles account lists against system sources, verifying extraction timestamps, filters, and service accounts. Samples are drawn using the agreed methodology. For each sampled account, the team checks the request, approval, provisioner, granted permissions, and review evidence.

If the list excludes local administrator accounts, scope must be clarified and supplemental data sources added. Never submit an IAM report as representative of all system accounts without verifying coverage.

### Submission and tracking

After review, files are delivered via the approved portal. The submission log captures version, sender, timestamp, and file list. When the auditor questions an account lacking approval evidence, the request owner links the follow-up to the request ID, verifies facts with the owner, and responds truthfully. If improper provisioning is confirmed, the organization tracks the finding and risk separately rather than merely answering the question.

## 19. Practical scenario: incident report and customer data request

A customer requests the organization's information security incident records from the prior year, including detection times, affected data types, response actions, and remediation outcomes. The request cites a supplier audit clause in the contract.

### Verifying rights and purpose

The vendor manager and legal verify contract terms, service scope, and customer rights. They clarify whether the request covers only incidents affecting that customer's data and services or seeks the entire organization's incident log. Information about other customers or sensitive investigation details does not automatically fall within sharing scope.

### Preparing the response

The incident owner verifies facts and dates; privacy/legal determines shareable content; information security reviews sensitive technical details; and the request owner consolidates the response. Approved reports, scoped summaries, and remediation evidence relevant to the customer's service may be provided.

### Managing limitations

If certain details cannot be shared due to third-party obligations or exposure of active vulnerabilities, the organization states the limitation, basis, and suitable alternatives. Never claim "no incidents occurred" if incidents actually occurred outside the disclosed scope.

### Closing the request

Archive the response, approvals, transmitted files, customer acknowledgments, and follow-up questions. Internal corrective actions continue to be tracked in the risk register or issue tracker even after the audit request closes.

## 20. Common mistakes

**Sending documents immediately upon receiving an email.** Sender, request authority, scope, and purpose may remain unverified. Register and verify before sharing.

**Lacking a single coordination point.** Multiple units may send conflicting answers or miss deadlines. Clear request coordinators and request owners are essential.

**Using one document to answer every question.** A matching filename does not prove alignment with criteria, scope, and period. Cross-check each requirement.

**Confusing policies with operating evidence.** Policies show stated requirements; logs, samples, and execution records prove controls operate.

**Sending out-of-scope data.** Evidence may contain other customers' data, personal data, or trade secrets. Minimize, review, and approve.

**Over-redacting until meaning is lost.** Excessive redaction prevents auditors from verifying links or completeness. Agree on redaction approaches fit for the objective.

**Failing to verify sources and completeness.** Extracts may miss systems, environments, or local accounts. Reconcile sources and scope.

**Letting SMEs send unreviewed answers.** Content may be inconsistent or inadvertently leak sensitive information. Enforce review and classification-based approval.

**Assuming submitted means accepted.** Auditors may request more information or reject evidence. Track statuses until items are formally closed.

**Creating retroactive documents.** Generating new records and presenting them as contemporaneous evidence is misleading. When creating explanations or remediations, accurately record creation dates and document nature.

**Failing to retain submission logs.** Not knowing which version was sent, who approved it, or who received it destroys traceability. Maintain submission logs and version control.

**Equating audit request closure with risk closure.** Answering a request does not mean a finding is remediated. Continue tracking linked risk IDs and action items.

## 21. Self-check questions

1. What is an audit request, and what forms can it take beyond document submission?
2. Why must independent audits, customer assessments, and legal demands be distinguished?
3. How do request coordinators, request owners, and evidence owners differ?
4. What details about the sender and scope must be verified before responding?
5. Which fields does a PBC list need to track a request through closure?
6. Why is an approved policy insufficient to prove operating effectiveness?
7. How can personal data and trade secrets be protected during evidence provision?
8. When an auditor requests system access, what conditions must be defined?
9. If submitted evidence is found inaccurate, what must the request owner do?
10. Why does auditor receipt of an action plan not close the underlying finding?
11. What conditions must be met before closing an audit request?
12. Describe how to handle an incident record request involving multi-customer data.

## Conclusion

An audit request is a traceable request from an assessing party to obtain information, evidence, or access during an audit or assessment. Effective management begins with verifying the source, basis, purpose, scope, and deadlines; followed by registering, assigning request and evidence owners, gathering suitable evidence, conducting quality reviews, and securing approvals before release. Organizations must protect sensitive data, maintain version history, communicate through official channels, and handle follow-ups and findings with proper accountability. An audit request should close only once fulfilled, temporary access is revoked, and records are archived completely. Any resulting risks or corrective actions remain tracked within corresponding governance processes, enabling the organization to demonstrate accountability without compromising information confidentiality and integrity.
