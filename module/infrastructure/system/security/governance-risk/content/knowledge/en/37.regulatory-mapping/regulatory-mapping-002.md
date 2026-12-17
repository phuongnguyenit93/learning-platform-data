# Requirements and controls

## Lesson objectives

After this lesson, learners can:

- Explain requirements and controls in regulatory mapping activities.
- Distinguish the obligation to be fulfilled from the means the organization chooses to fulfill that obligation.
- Translate a clause from a law, regulation, standard, or contract into a testable requirement.
- Link requirements to objectives, controls, owners, evidence, and applicability scope.
- Evaluate control coverage, gaps, and effectiveness against requirements.
- Maintain a requirement–control map when documents, systems, or organizational operations change.

## 1. Requirements and controls in regulatory mapping

In information security risk governance, a **requirement** is a condition, obligation, or outcome that the organization must achieve or has committed to achieving under an authoritative source. That source may be a statute, legal instrument, regulator rule, license, applicable standard, contract, customer commitment, or internal policy.

A **control** is a policy, procedure, technical mechanism, management activity, or physical measure designed and operated to maintain a desired state, reduce event likelihood, or limit impact. A control is how the organization executes and demonstrates fulfillment of a requirement.

The two concepts are related but not identical:

- A requirement describes what must be achieved or the obligation to be complied with.
- A control describes how the organization fulfills, maintains, and verifies it.
- Evidence demonstrates that the control has been designed, deployed, and operated within the relevant scope and period.

For example, a requirement may stipulate that the organization must protect personal data from unauthorized access. The organization may use role-based access control, multi-factor authentication, periodic access reviews, access monitoring, and violation handling procedures. Authentication logs, access approval records, and review minutes serve as evidence for the corresponding controls.

Having a control on paper does not prove a requirement is fulfilled. A control may fail to cover all systems, operate improperly, or fail to achieve the outcome demanded by the requirement. Conversely, one control may support multiple different requirements.

## 2. Distinguishing requirement source, requirement, control, and evidence

When building a regulatory map, keep four information layers distinct:

| Layer | Question | Example |
|---|---|---|
| Source | Which document or commitment does the requirement come from? | Clause in a law, industry regulation, standard, or contract. |
| Requirement | What must the organization do or what outcome must it achieve? | Only authorized individuals may access customer records. |
| Control | By what mechanism does the organization execute the requirement? | Role-based access control, MFA, access reviews, and access revocation. |
| Evidence | What proves the control is executed and achieves its objective? | Entitlement matrix, access requests, authentication logs, and review records. |

One should not enter the bare document title in the requirement column and consider the map complete. Readers need to know which clause applies, what the specific requirement is, who is accountable, and what evidence demonstrates fulfillment.

Similarly, one should not put just a tool name in the control column without explaining its function. For example, "SIEM system" is merely a technology name; a control must describe activities such as collecting logs from critical systems, detecting anomalous behavior, assigning alert handlers, and retaining handling records.

## 3. Identifying the source and nature of requirements

Requirements can originate from multiple sources with differing binding force. Before adding them to the map, determine the source, scope, version, and basis of applicability.

| Source group | Characteristics to examine | Example |
|---|---|---|
| Laws and legal instruments | Legal obligations, covered entity scope, effective date, transitional clauses, and competent authority. | Regulations on data protection, information security, or record retention. |
| Regulator rules / official letters / guidance | Applicability scope, binding force under the parent instrument, and relationship to higher-level rules. | Sector-specific requirements for regulated organizations. |
| Standards and practice frameworks | Applicable clauses, version, certification scope, or voluntary commitment. | Information security management system standards or control frameworks. |
| Contracts and service commitments | Agreed obligations, beneficiaries, deadlines, and breach handling mechanisms. | Incident notification commitments, data retention periods, or vendor audit requirements. |
| Internal policies | Rules approved by the organization and applied to staff, units, or systems. | Data classification, access management, and incident response policies. |
| Customer / partner requirements | Conditions for participation, service delivery, or information processing by agreement. | Requirements to encrypt data in transit and provide periodic control reports. |

Not every guideline or reference document is a legal obligation. A standard may be voluntary until referenced by a law, license, contract, or organizational commitment that triggers an obligation to apply it. The map must clearly state the basis and nature of each source to avoid conflating law with good practice.

### Minimum source metadata

For each source, store:

- Full title and issuing authority/organization or signing parties.
- Identifier, document number, version, or link to the official text.
- Issue date, effective date, and expiration date if applicable.
- Territorial, industry, organization-type, and subject scope.
- Clauses, annexes, or sections used.
- Designated tracker and most recent review date.
- Status: active, upcoming effective date, amended, expired, or under verification.

Always cross-check against the official source and amendments or supplements. A summary or outdated copy may fail to reflect current obligations.

## 4. Translating clauses into testable requirements

Source documents often contain multiple obligations within a single clause. One clause may require the organization to define responsibilities, deploy measures, retain records, and report within a set timeframe. Keeping an entire long paragraph in one row makes assigning accountability and assessing compliance difficult.

A clause can be decomposed through these steps:

1. Read the clause in full context, including definitions, conditions, exceptions, and cross-referenced clauses.
2. Identify the obligated subject: organization, manager, processor, vendor, or specific role.
3. Identify the required action or outcome: must establish, protect, notify, retain, test, or provide information.
4. Identify the object and scope: data types, systems, activities, individuals, transactions, or third parties.
5. Identify triggering conditions and timeframes: when the obligation arises, frequency, and completion deadlines.
6. Record exceptions, thresholds, conditions, or methods permitted by the text.
7. Write a clear requirement statement that can link to controls and evidence.

Illustrative example, not citing a specific statute:

**Hypothetical source text:** "The unit must periodically review access rights to sensitive data and revoke rights that are no longer needed."

This can be decomposed into:

| Component | Content |
|---|---|
| Subject | System/data managing unit. |
| Action | Review access rights and revoke unnecessary rights. |
| Object | Accounts with access to sensitive data. |
| Frequency | Periodic; the exact frequency must be taken from the applicable source or appropriate internal rules. |
| Desired outcome | Access rights remain aligned with job duties and are approved. |
| Standardized requirement | The organization must periodically review access rights to sensitive data, confirm necessity, and promptly revoke rights that are no longer appropriate. |

Do not add timeframes or frequencies to a requirement if the source does not specify them. If the organization adopts a stricter internal standard to satisfy the obligation, record that separately as an internal control or criterion.

### Using verifiable verbs

Requirements should use clear verbs such as identify, approve, restrict, protect, monitor, retain, test, notify, recover, or review. Avoid vague phrasing like "ensure good security" without stating the target condition.

A requirement can be structured using the template:

> [Subject] must [action/outcome] for [object/scope] when [condition], within [timeframe/frequency if specified by source], and retain [records/evidence if required].

This template aids standardization, but does not replace reading and interpreting the full text. Keep the link to the original clause so reviewers can verify meaning and context.

## 5. Determining applicability scope and relevance

A requirement applies only when the organization, activity, data, or relationship falls within the source's scope. Do not dump every clause from every document into the obligations list without checking applicability.

Questions to consider:

- Does the organization belong to the regulated entity group?
- Which activities or services are in scope?
- Are there conditions regarding size, industry, data type, role, or territory?
- Is the organization a data controller, processor, vendor, or recipient in a specific relationship?
- Does the requirement apply enterprise-wide or only to one unit/system?
- Are there transitional provisions, exemptions, exceptions, or applicability thresholds?
- Does a contract or commitment make the requirement apply more broadly than the statutory scope?

Use clear applicability statuses such as "applicable," "not applicable with rationale," "conditionally applicable," or "pending verification." Each not-applicable conclusion requires a rationale, confirming reviewer, and evidence. Never leave a cell blank so readers cannot tell if a clause was reviewed or missed.

If there are doubts about legal interpretation, escalate to Legal/Compliance specialists for review. Engineering teams can provide architecture, data flows, and operational details, but should not independently conclude legal scope based on system names or assumptions.

## 6. From requirement to objective and control

After standardizing the requirement and determining scope, understand the outcome the requirement seeks. Only then should appropriate controls be selected.

Example with a requirement to restrict unauthorized access:

| Layer | Illustrative content |
|---|---|
| Requirement | Only authorized individuals may access sensitive data. |
| Control objective | Access rights are granted strictly based on need, authenticated, and maintained only for as long as needed. |
| Governance control | Access control policy, data classification, access approval rules, and periodic reviews. |
| Process control | Process for requesting, approving, provisioning, modifying, and revoking access. |
| Technical control | IAM, MFA, role-based access control, privileged account management, and logging. |
| Evidence | Entitlement matrix, request tickets, approvals, review reports, authentication logs, and revocation records. |

Controls can be categorized into:

- **Governance:** policies, responsibility assignment, approvals, vendor management, and oversight.
- **Process:** execution steps, checks, reconciliations, approvals, and exception handling.
- **Technical:** system configurations, authentication, encryption, logging, backups, and detection.
- **Physical:** entry/exit controls, area protection, equipment, and environmental controls.

One requirement may need multiple coordinated controls. One control may also support multiple requirements. The relationship is usually many-to-many; do not force a single control per requirement if the objective requires defense in depth.

## 7. Designing a requirement–control matrix

A mapping matrix links sources, requirements, controls, owners, and evidence. Reference structure:

| Field | Meaning |
|---|---|
| Source ID | Identifier of the regulatory/standard/contract source. |
| Source reference | Clause, section, annex, or page of the source. |
| Version/effective date | Version and effective date. |
| Requirement ID | Unique ID for the standardized requirement. |
| Requirement statement | Testable obligation statement. |
| Applicability | Applicable, not applicable with rationale, conditional, or pending verification. |
| Scope | Related units, systems, data, processes, or locations. |
| Control ID | Linked control identifier. |
| Control description | Description of the control's objective and actual operation. |
| Control owner | Person/department accountable for design and operation. |
| Evidence reference | Records, reports, logs, configurations, or test results. |
| Compliance status | Fulfillment status per defined criteria. |
| Gap/action | Gap, action, assignee, and due date. |
| Review metadata | Reviewer, update date, and mapping version. |

Condensed example:

| Requirement ID | Requirement | Related control | Evidence | Illustrative status |
|---|---|---|---|---|
| REQ-ACC-01 | Access to sensitive data must be approved per authority. | CTL-IAM-01: Access request and approval process. | Request tickets, approver list, provisioning logs. | Partially met: some systems do not retain sufficient approvals. |
| REQ-ACC-02 | Unnecessary access must be revoked promptly. | CTL-IAM-02: Access revocation process on termination/role change. | HR records, account disablement logs, exception reports. | Needs verification: no report yet for contractor accounts. |
| REQ-LOG-01 | Critical access activities must be logged and reviewable. | CTL-LOG-01: Log collection and monitoring. | Log source configs, monitoring reports, alert handling records. | Met: based on completed test sample. |

Statuses in the table are examples only. In practice, define criteria for "met," "partially met," "not met," and "not assessed." Do not conclude compliance merely because a document exists with a title similar to the requirement.

## 8. Assessing coverage and effectiveness

Mapping shows which controls relate to a requirement; assessment determines whether the controls genuinely fulfill the requirement.

### Coverage

Check whether the control adequately covers:

- All in-scope systems, applications, and environments.
- User groups, privileged accounts, service accounts, and contractors.
- Related data types, processing flows, copies, and storage locations.
- Participating units, locations, and vendors.
- The entire assessment period or frequency required by the requirement.

For example, an MFA policy may cover employee accounts while omitting service accounts and cloud management consoles. The access control requirement may not be fully met even though the policy has been issued.

### Design and implementation

Assess whether the control aligns with the objective, has clear accountability and frequency, and has been configured and placed into operation. Distinguish between a procedure documented on paper and a procedure actually executed.

### Operating effectiveness

Check whether the control operates consistently during the period, handles exceptions, and has adequate evidence. Record sampling, configuration checks, observation, interviews, testing, or data reconciliation can be used.

For example, a requirement mandates periodic access reviews. The control may be a quarterly review process. To confirm effectiveness, inspect review schedules, reviewed entitlement lists, confirming reviewers, revocation decisions, and actual revocation evidence. A generic meeting minute is insufficient to prove all rights were reviewed.

### Fulfillment statuses

Statuses can be defined as follows:

| Status | Reference criteria |
|---|---|
| Met | Requirement applies; control is appropriate, covers scope, and has evidence of effectiveness during the period. |
| Partially met | Control exists, but gaps remain in scope, design, implementation, operation, or evidence. |
| Not met | No suitable control exists, or evidence shows the requirement is not being executed. |
| Not assessed | Insufficient information to conclude; must have an assignee and verification deadline. |
| Not applicable | Rationale shows the requirement is out of scope; reason and confirmer must be recorded. |

Status must be tied to a specific assessment point and scope. A requirement may be met on one system but only partially met on another.

## 9. Gap analysis and remediation planning

When a requirement is not fully met, identify the exact gap. Categories include:

- **Missing control:** no measure exists to fulfill the objective.
- **Inadequate design:** control exists but does not address the full obligation or scenario.
- **Scope gap:** control does not cover certain systems, data, users, or vendors.
- **Implementation gap:** control is approved but not yet configured or applied.
- **Operating effectiveness gap:** control is not executed at the required frequency, fails to handle exceptions, or fails testing.
- **Evidence gap:** control may operate, but reliable records to prove it are missing.
- **Interpretation/scope mismatch:** requirement was decomposed or scoped inaccurately.

Do not lump all cases into one "non-compliant" status without root cause analysis. Categorization helps select the right remediation action.

A remediation plan should include:

1. Related requirement and control.
2. Description of the gap, scope, and evidence.
3. Root cause or hypothesis to verify.
4. Specific actions and expected outcomes.
5. Accountable owner, resources, and dependencies.
6. Priority based on risk, obligation, and deadline.
7. Target completion date and interim milestones.
8. Acceptance criteria and method for verifying effectiveness.
9. Interim compensating measures if exposure exists while waiting.

An evidence gap may require improving record storage or retrieval; a design gap may require modifying the control; a breach of a time-bound obligation requires immediate escalation per procedure. Not every gap can be fixed by writing another policy.

## 10. Integrated example: incident handling requirement

Suppose an applicable source requires an organization to maintain an information security incident handling process, assign responsibilities, record events, and notify stakeholders under prescribed conditions or timeframes. This is a general example and does not represent the wording of any specific instrument.

### Requirement decomposition

| Component | Content |
|---|---|
| Subject | Organization and roles assigned to incident handling. |
| Obligation | Establish, maintain, and execute an incident handling process. |
| Scope | Incidents involving in-scope systems, data, or services. |
| Responsibilities | Points of contact for intake, triage, handling, notification approval, and coordination. |
| Records | Incident details, timeline, decisions, and handling actions. |
| Conditions/timeframes | Derived from applicable clauses and related contracts; must be verified per source. |

### Mapping to controls

| Control ID | Control | Evidence |
|---|---|---|
| CTL-IR-01 | Incident intake and triage process with on-call point of contact and escalation mechanism. | Procedure, on-call schedule, tickets, and triage records. |
| CTL-IR-02 | Investigation, containment, eradication, and recovery process. | Investigation logs, containment decisions, handling minutes, and recovery results. |
| CTL-IR-03 | Process for assessing notification obligations and approving notification content. | Obligation matrix, assessment records, approvals, and sent notification logs. |
| CTL-IR-04 | Exercises and post-incident reviews to improve the process. | Exercise plans, results, lessons learned, and improvement actions. |

### Fulfillment assessment

The organization may have issued procedures and conducted exercises, yet failed to clarify who evaluates notification obligations when an incident involves a vendor. In that case, the requirement may only be partially met. Incident scope, shared responsibilities between the organization and vendor, contract terms, deadlines, and evidence of notification decisions must be clarified.

Do not conclude "met" merely because an incident response plan exists. Verify whether the process covers relevant obligations, operated during the period, and can be proven via records.

## 11. Managing many-to-many relationships and avoiding duplication

One control can support multiple requirements. For example, an access management process can support data protection, accountability, and unauthorized access restriction requirements. Conversely, a data protection requirement may need multiple controls: access control, encryption, monitoring, key management, and incident response.

Therefore, separate the requirement catalog from the control catalog and link them via identifiers. This approach helps:

- Update a control once without copying descriptions across multiple rows.
- Identify requirements dependent on a shared control.
- Detect controls without clear requirements or risk objectives.
- Analyze impact when a control fails or changes.
- Generate reports by source, clause, unit, system, or owner.

Do not treat a control linked to multiple requirements as proof that all are fulfilled. Each link must be evaluated against its own objective, scope, and criteria. A control may suffice for one requirement while only partially supporting another.

### Mapping relationship control

When creating links, specify the relationship as:

- **Direct fulfillment:** control directly addresses the requirement's objective.
- **Supporting:** control contributes to fulfillment but requires other controls for completeness.
- **Dependent:** requirement depends on another control or condition operating first.
- **Unrelated:** no well-founded connection; do not create links merely to inflate mapping counts.

## 12. Managing changes to sources and the regulatory map

Requirements and controls may change when texts are amended, standards release new versions, contracts renew, or the organization changes services. The map needs a maintenance process rather than being built once right before an audit.

Events requiring review:

- New sources issued, amended, replaced, or expired.
- Regulators issuing new guidance or requirements.
- Contracts, data processing agreements, or service commitments changing.
- The organization entering new industries, markets, or activities that alter applicability scope.
- Systems, data, processes, or vendors changing.
- Audits, incidents, or control changes showing the old mapping is no longer accurate.
- Changes in structure, responsibilities, or requirement/control owners.

The update process should include:

1. Monitoring official sources and receiving change notices.
2. Recording version, issue date, and effective date.
3. Analyzing new or modified clauses.
4. Identifying added, modified, removed, or re-scoped requirements.
5. Re-evaluating applicability for the organization and units.
6. Identifying controls, evidence, and records needing updates.
7. Assigning actions, owners, and due dates.
8. Independent review, mapping version approval, and history retention.

Do not overwrite history in a way that destroys traceability. At audit time, it must be clear which source versions and map versions the organization used.

## 13. Roles and responsibilities in regulatory mapping

Mapping is a cross-functional activity. A reference model:

| Role | Responsibilities |
|---|---|
| Legal / Compliance | Identify sources, interpret obligations, applicability scope, and legal changes. |
| Risk governance / Information security | Standardize info-sec related requirements, coordinate mapping, and assess gaps. |
| Process / service owner | Confirm actual operations, scope, and unit-owned controls. |
| Control owner | Design, operate, provide evidence, and remediate deficiencies. |
| Architecture / engineering / operations | Provide system details, configurations, data flows, and technical evidence. |
| Vendor management | Identify third-party obligations, service scope, clauses, and related evidence. |
| Competent leadership | Approve policies, resources, priorities, and risk decisions within authority. |
| Internal audit / independent assurance | Independently evaluate completeness, reliability, and effectiveness of mapping/controls per assigned scope. |

Source interpreters and control operators must communicate regularly. Legal can identify an obligation, yet needs engineering to explain system applicability; engineering can describe a control, yet needs Legal to confirm obligation interpretation when legal questions arise.

## 14. Metrics for tracking mapping quality

Metrics help indicate whether the map is maintained and accurately reflects fulfillment status. Reference metrics:

| Metric | Meaning | Note |
|---|---|---|
| % of requirements with applicability determined | Requirements with clear applicability status / total requirements to review. | Do not count "needs verification" as concluded. |
| % of requirements with linked controls | Applicable requirements with at least one linked control / total applicable requirements. | A link does not prove control effectiveness. |
| % of mappings with current evidence | Links with period-appropriate, traceable evidence / total links requiring evidence. | Define an appropriate testing period. |
| % of overdue gaps | Overdue remediation actions / total open actions. | Categorize by risk level and obligation. |
| Time to update after source change | Time from detecting change to completing impact analysis. | Set SLAs aligned with effective date and impact. |
| % of requirements with assigned owner | Requirements with an accountable person / total applicable requirements. | Owners need access and capability to execute. |

Metrics must have definitions, data sources, frequency, owners, and alert thresholds. Do not use a high mapping percentage as sole proof of compliance. A map with 100% mapped requirements can still contain ineffective controls or inappropriate evidence.

## 15. Common mistakes when mapping requirements and controls

- **Equating source with requirement:** entering law or standard titles without specifying clauses and concrete obligations.
- **Copying overly long clauses:** one row holds multiple obligations, making accountability assignment or partial assessment impossible.
- **Inventing obligations:** adding deadlines, frequencies, or technical requirements absent from the source without distinguishing them as internal standards.
- **Skipping applicability assessment:** dumping all clauses into the list without evaluating subject, scope, and conditions.
- **Equating control with tool:** listing a product name without describing the activity, scope, and outcome.
- **Forcing one-to-one mapping:** forcing each requirement to have one control or each control to support one requirement.
- **Cosmetic linking:** attaching a control whose name resembles the requirement without addressing the actual objective.
- **Checking documents only:** policy exists, yet implementation and operating evidence are absent.
- **Ignoring the assessment period:** using current evidence to conclude for a prior period.
- **Not retaining versions:** unable to tell which clauses and controls were in force at the time assessed.
- **No ownership:** requirements or gaps are not tracked to closure.
- **Omitting third-party reviews:** missing obligations executed through vendors or subcontractors.

## 16. Practice exercise

A company provides an online order-processing service. It collects customer contact information and transaction history, uses a cloud provider to store data, and uses another partner to send notifications. Legal receives a request to update the regulatory map following a change in an applicable obligation source. The current map has some rows listing only document titles, and some controls linked to multiple requirements without evidence for the latest assessment period.

**Tasks:**

1. Identify source groups that may generate requirements for the company's operations; distinguish legal obligations, contracts, and voluntary standards.
2. Choose a hypothetical clause on data protection or access management and decompose it into testable requirements.
3. Define applicability scope for the company, the cloud provider, and the notification partner.
4. Propose at least three related controls and state each control's objective.
5. List evidence that can demonstrate design, implementation, and operating effectiveness.
6. Build one mapping row containing source reference, requirement ID, applicability, control ID, owner, evidence, and status.
7. Identify gaps in the current map and outline an update plan when the obligation source changes.

**Analysis hints:**

- Sources may include laws/regulations applicable to data processing, customer contracts, vendor service terms, and internal policies.
- Verify the roles of the company and each vendor in the data flow, data types, service scope, and contractual obligations.
- Controls may include access management, encryption, vendor management, monitoring, incident response, and data request handling.
- Evidence may include configurations, approvals, logs, review results, vendor reports, and incident handling records.
- Do not conclude a requirement is met merely because a control is linked; verify scope and period-appropriate evidence.
- When a source changes, analyze clauses, assess impact, and update controls/evidence while preserving version history.

## Key takeaways

- A requirement is an obligation or outcome to be achieved; a control is how the organization fulfills and maintains it; evidence proves execution.
- Requirement sources may be laws, regulations, standards, contracts, commitments, or policies; clearly record the nature and basis of applicability.
- Read clauses in context, decompose obligations, and identify subject, action, object, condition, timeframe, and exceptions.
- Check applicability before mapping and record rationale for not-applicable conclusions.
- Requirement–control relationships are usually many-to-many; each link needs an appropriate objective, scope, and evidence.
- Assessing fulfillment must examine design, scope, implementation, operating effectiveness, and period-appropriate evidence.
- Gaps require root causes, actions, owners, deadlines, and verification criteria.
- Maintain versions, monitor source changes, and review mapping when the organization or operations change.

Mapping requirements and controls helps the organization translate obligations into accountable, evidenced, and testable activities. The map has value only when it accurately reflects active sources, operating controls, and gaps tracked until resolved.
