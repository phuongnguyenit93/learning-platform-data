# Compliance mapping

## Learning objectives

After completing this lesson, learners will be able to:

- Explain compliance mapping and its role in governance, risk, and compliance (GRC).
- Distinguish compliance obligations, control requirements, internal controls, evidence, and compliance conclusions.
- Translate requirements from laws, regulations, contracts, policies, and standard frameworks into manageable obligations.
- Build an obligation inventory and multi-dimensional mapping matrices across requirements, control objectives, controls, and evidence.
- Evaluate coverage, gaps, equivalence, and limitations of crosswalks.
- Identify owners, applicability scope, frequency, and required evidence for each control.
- Use GRC tools and automation to maintain mappings, track changes, and support reporting.
- Establish review, approval, and version-management processes to ensure mappings are verifiable.

## 1. What is compliance mapping?

**Compliance mapping** is the process of linking compliance obligations and requirements to control objectives, policies, procedures, controls, owners, and evidence that the organization uses to satisfy those requirements. Mapping helps an organization understand where a requirement comes from, which operations it applies to, which controls satisfy it, who is accountable, and what evidence is needed to demonstrate fulfillment.

An organization often must satisfy multiple requirement sources: laws, regulatory rules, contract terms, customer commitments, internal policies, industry standards, and governance frameworks. These sources may use different terminology while demanding the same control outcome—such as restricting access, protecting data, managing changes, or retaining logs. Managing each source in isolation leads to duplicate controls, repeated evidence requests, and overlooked obligations unique to a single source.

Compliance mapping creates traceable links between requirement sources and operational activities. For example, a customer contract clause requires periodic access reviews; the IAM policy states system owners must confirm access; the access review procedure describes execution steps; and the IAM system stores review outcomes and revocation tickets. Mapping connects these elements so managers and auditors can inspect how requirements translate into controls and evidence.

Mapping does not by itself prove compliance. A requirement linked to a control in a spreadsheet may still be unimplemented, lack full scope coverage, or fail to operate effectively. Compliance conclusions require evaluating applicability scope, control design, operational evidence, and proper assessments.

## 2. Why is compliance mapping needed?

As obligations grow, organizations need a unified view to coordinate accountability and resources. Mapping helps:

- **Create traceability:** From obligation source to controls, owners, evidence, and assessment results.
- **Reduce duplication:** Identify diverse requirements supportable by the same control.
- **Detect gaps:** Spot unmapped requirements, unowned controls, or missing evidence.
- **Prioritize remediation:** Focus on high-impact obligations, nearing deadlines, or severe gaps.
- **Support audits:** Provide structure to retrieve records and explain how requirements are met.
- **Improve reporting:** Aggregate status by law, contract, framework, unit, or owner.
- **Support change management:** Assess impact when new laws, contracts, service changes, or standard updates arrive.
- **Improve automation efficiency:** Reuse control data and evidence across multiple monitoring activities.
- **Clarify accountability:** Establish who interprets obligations, designs controls, operates them, and confirms compliance.

Without mapping, every audit may request the same evidence differently, units may interpret the same requirement inconsistently, and leadership struggles to see which systems, processes, or controls are impacted by a regulatory change.

## 3. Foundational concepts

### 3.1. Requirement source (authority/source)

A requirement source is the document or basis establishing obligations the organization must evaluate. Sources include laws, decrees, circulars, decisions, industry regulations, contracts, security addenda, internal policies, or standard frameworks the organization commits to follow.

Each source needs an identifier, version, effective date, scope, owner, and applicability determination method. Do not record only document titles without capturing the specific articles, sections, or paragraphs creating obligations.

### 3.2. Obligation

An obligation describes what the organization must do, avoid, maintain, or prove. Examples: restrict data access, notify incidents within applicable timeframes, retain records for defined periods, or assess vendors before onboarding.

One source clause may contain multiple obligations. Conversely, one obligation may appear across multiple sources.

### 3.3. Control requirement

A control requirement translates an obligation into required protective outcomes or activities. For example, from "only authorized personnel may access data", an organization derives control requirements for access approval, role-based provisioning, periodic access reviews, and revocation when no longer needed.

### 3.4. Control objective

A control objective describes the target outcome, such as provisioning access solely by business need and maintaining traceability of all privilege changes. Objectives connect multiple requirements sharing the same target state.

### 3.5. Control

A control is a policy, procedure, technical configuration, or governance activity designed to modify the likelihood or impact of risk while supporting requirement fulfillment. Controls need purpose, scope, owner, operator, frequency, and effectiveness criteria.

### 3.6. Evidence

Evidence is inspectable information confirming a control was designed, implemented, or operated. Examples: access approvals, access review reports, system logs, exercise minutes, vendor assessment files, or configuration check outputs.

### 3.7. Mapping and assurance

Mapping describes the relationship between requirements and controls. Assurance evaluates confidence that controls are effectively designed and operating. Mapping supports assurance by showing what to inspect and where evidence resides, without replacing actual testing.

## 4. Distinguishing compliance mapping from related activities

| Activity | Focus | Relationship to compliance mapping |
|---|---|---|
| Legal/regulatory inventory | Identify applicable laws and obligations | Provides inputs to mapping |
| Regulatory interpretation | Interpret requirements and applicability scope | Forms basis for accurate obligations |
| Control framework | Organize objectives and controls by topic | Supplies control structure for mapping |
| Control assessment | Evaluate control design and operation | Tests whether mapped controls are effective |
| Gap assessment | Identify unmet requirements or controls | Uses mapping to pinpoint gaps |
| Audit | Independent assessment by defined scope and criteria | Uses mapping to trace and sample |
| Certification/attestation | Issue conclusions under specific programs or criteria | Mapping aids readiness but does not guarantee certification |
| Policy management | Build and maintain internal policies | Translates obligations into internal rules |
| Risk assessment | Assess likelihood and impact of risk scenarios | Prioritizes mapping gaps by risk |

## 5. Mapping scope and principles

### 5.1. Define organizational scope

Before mapping, define in-scope legal entities, units, locations, services, systems, data, and processes. A requirement may apply enterprise-wide or to a single activity. Unclear scope can overstate or overlook obligations.

### 5.2. Define obligation scope

Not every clause in a document applies to every organization. Determine applicability criteria, targets, activities, thresholds, data types, legal roles, and effective dates. For ambiguous points, record assumptions and escalate to legal/compliance specialists for confirmation.

### 5.3. Preserve source provenance

Mapping must preserve references to source clauses or paragraphs. When translating into internal obligations, maintain ties to original text so reviewers can verify context and interpretation.

### 5.4. Distinguish mandatory requirements from best practices

Legal mandates, contract obligations, certification commitments, and best practices carry different binding force. Record source type and binding level clearly. Never present a voluntary framework recommendation as a statutory legal mandate.

### 5.5. Map by outcomes, not merely keywords

Two clauses containing the word "access" may not demand the same control. Compare purpose, target, scope, frequency, conditions, and evidence. Keyword searches only surface candidates; specialists must validate relationships.

### 5.6. Multi-dimensional and traceable

One obligation can link to multiple controls; one control can support multiple obligations. Mapping must represent many-to-many relationships and the rationale behind each link.

### 5.7. Never infer compliance from link counts

A requirement linked to a control may still lack full scope coverage or operational execution. Mapping quality depends on suitability and evidence, not row counts in a matrix.

## 6. Types of sources to map

Organizations must identify source categories relevant to their operations. The list below is illustrative:

| Source group | Examples | Information to manage |
|---|---|---|
| Laws | Statutes, decrees, circulars, and guidelines | Clauses, effective dates, subjects, and applicability |
| Industry regulations | Regulator rules or sector requirements | Industry scope, licenses, deadlines, and oversight mechanisms |
| Contracts | Customer contracts, DPAs, SLAs, NDAs, and security addenda | Clauses, liable parties, terms, and remedies |
| Internal policies | InfoSec, data, IAM, and business continuity policies | Owner, version, scope, and approval date |
| Standards | Technical or management standards adopted by the organization | Version, certification scope, or Statement of Applicability |
| Frameworks | Governance, risk, security, or privacy frameworks | Control IDs, objectives, implementation guidance |
| Customer commitments | Security questionnaires, service commitments, or control requests | Customer, service, terms, and evidence |
| Other internal mandates | Executive decisions, group rules, audit mandates | Approval level, validity, and applicable units |

A source may have multiple versions. Track active versions, upcoming versions, and expired versions retained to explain past decisions.

## 7. Standardizing requirements before mapping

Sources often use varying phrasing. Before linking to controls, translate clauses into clear requirements without losing original obligation meaning.

### 7.1. Split clauses into atomic obligations

One clause may contain multiple actions. For example, a single clause might mandate access restriction, logging, periodic reviews, and revocation. Storing it as one row makes it hard to tell which parts are met.

Split into smaller individually assessable obligations while keeping links to the original clause. Each obligation needs a clear actor, action, object, and testable condition.

### 7.2. Obligation structuring template

A useful template:

**[Accountable actor] must [action or outcome] for [object/scope] within [condition/frequency/deadline], and retain [evidence] when [trigger].**

Illustrative example:

"System owners must review access rights of users with sensitive privileges on an approved cycle, revoke unneeded privileges, and retain review outcomes alongside remediation evidence."

This is an internal control phrasing for management; when applying to a specific legal text, preserve exact original content and conditions.

### 7.3. Record certainty level

When interpretation is unclear, flag status such as "pending legal confirmation", "awaiting business owner", or "approved". Do not turn an assumption into a confirmed obligation.

### 7.4. Store both source text and interpretation

Retain quoted clauses, interpretations, interpreter, interpretation date, approver, and context notes. Never store only condensed paraphrases that strip conditions or exceptions from the original text.

## 8. Data model for compliance mapping

A mapping model needs enough data to manage sources, obligations, controls, evidence, and assessment outcomes. A dedicated GRC tool is not strictly mandatory; organizations can start with a structured data repository provided IDs and relationships are cleanly managed.

### 8.1. Core entities

| Entity | Suggested attributes |
|---|---|
| Authority/Source | Source ID, name, source type, issuer, version, effective date, status |
| Source Clause | Clause ID, chapter/section ref, original text, location, applicability conditions |
| Obligation | Obligation ID, normalized statement, actor, action, scope, deadline, binding level |
| Control Objective | Objective ID, target outcome, topic, risks addressed |
| Control | Control ID, description, type, scope, owner, operator, frequency |
| Mapping Relationship | Obligation ID, Control ID, link type, coverage level, rationale, confirmer |
| Evidence | Evidence ID, source, period, timestamp, provider, storage location, status |
| Assessment | Assessment scope, criteria, design/operating outcomes, findings, assessor |
| Gap/Issue | Gap ID, linked requirement, severity, root cause, action, due date |
| Exception | Exception ID, rationale, scope, compensating controls, approver, expiry date |
| Owner | Role or unit accountable for each entity |

### 8.2. Many-to-many relationships

One obligation can be satisfied by multiple controls—for example, access management requires approval, authentication, review, and monitoring. One access review control can simultaneously support obligations from laws, contracts, and policies.

Therefore, avoid models restricted to one clause per control. Maintain a separate mapping entity to capture relationship metadata and specifics for each link.

### 8.3. Example data structure

~~~yaml
obligation:
  id: OBL-IAM-004
  source_id: SRC-CONTRACT-021
  clause_ref: "Appendix B, section 4.2"
  statement: "Review sensitive access rights per agreed cycle"
  scope:
    service: "Customer platform"
    identities: "Privileged and sensitive access"
  owner_role: "System owner"
  applicability: "Applicable"
  interpretation_status: "Approved"

control:
  id: CTRL-IAM-012
  objective: "Ensure sensitive access remains aligned with job duties"
  description: "System owner conducts access review and tracks revocation"
  owner_role: "Application owner"
  frequency: "Quarterly"

mapping:
  obligation_id: OBL-IAM-004
  control_id: CTRL-IAM-012
  relationship: "Supports"
  coverage: "Partial"
  rationale: "Control covers review; must additionally link access revocation evidence"
  reviewed_by: "GRC control owner"
~~~

This structure is illustrative, not a mandatory schema. Organizations should tailor fields to internal processes, tooling, and data governance rules.

## 9. Compliance mapping process

### Step 1: Define scope and objectives

Identify legal entities, services, units, data, systems, customers, and requirement sources to manage. Clarify mapping goals: obligation management, audit readiness, gap assessment, certification support, or change tracking.

### Step 2: Collect and register sources

Gather laws, contracts, policies, standards, and commitments. Record versions, effective dates, owners, and authoritative storage locations.

### Step 3: Determine applicability

Assess applicability by legal entity, sector, service, data type, customer, and jurisdiction. Document rationale for both applicable and non-applicable conclusions.

### Step 4: Extract and normalize obligations

Split clauses into manageable obligations. Retain source references, conditions, exceptions, deadlines, and interpretation sign-offs.

### Step 5: Build or standardize the control catalog

Define control objectives, control IDs, descriptions, owners, frequencies, scopes, and expected evidence. Reuse existing controls where appropriate; avoid creating duplicate controls solely because sources use different wording.

### Step 6: Execute mapping

Link obligations to objectives and controls. Record link type, coverage level, rationale, assumptions, and confirmer. For partial links, specify the unaddressed portion.

### Step 7: Identify evidence

Tie evidence to controls, assessment periods, and scope. Specify data sources, providers, testing methods, retention periods, and access rights.

### Step 8: Assess design and operation

Inspect whether controls suffice to satisfy obligations, are deployed across scope, and operated during the period. Record findings and limitations.

### Step 9: Remediate gaps

Assess impact, priority, root causes, and remediation measures. Assign owners, due dates, completion criteria, and verifiers.

### Step 10: Approve and publish mappings

Authorized personnel confirm scope, interpretation, mappings, and exceptions. Publish approved versions to consumer teams.

### Step 11: Monitor changes

Monitor new sources, amendments, effective dates, service changes, contracts, systems, and controls. Assess impact and update mappings per change management.

~~~mermaid
flowchart TD
    A[Define scope and objectives] --> B[Register requirement sources]
    B --> C[Assess applicability]
    C --> D[Extract and normalize obligations]
    D --> E[Standardize control catalog]
    E --> F[Map obligations to controls]
    F --> G[Link evidence]
    G --> H[Assess design and operation]
    H --> I{Gaps exist?}
    I -->|Yes| J[Prioritize and remediate gaps]
    I -->|No| K[Approve mapping]
    J --> K
    K --> L[Monitor changes and review]
    L --> C
~~~

## 10. Designing a shared control catalog

A control catalog is a standardized inventory of controls maintained for reuse across multiple requirement sources. This catalog underpins mapping.

### 10.1. Structure of a control

Each control should contain:

- Stable identifier.
- Name and control objective.
- Description of activity to perform.
- Related risks or protection objectives.
- Control type: preventive, detective, or corrective.
- Execution method: manual, automated, or hybrid.
- Scope: legal entity, service, system, data, and location.
- Owner and operator.
- Frequency or trigger conditions.
- Inputs, outputs, and expected evidence.
- Design and operating evaluation criteria.
- Version, effective date, and change history.

### 10.2. Writing testable control descriptions

Overly broad statements like "the organization protects data" cannot be evaluated. A good control states who does what, across which scope, when, under what criteria, and what evidence is retained.

Example:

"Application owners review lists of users holding access to customer data on an approved cycle; confirm ongoing suitability of each entitlement; assign unneeded privileges for revocation; and retain review results alongside revocation evidence."

This clarifies actor, object, frequency, criteria, and outputs. The organization still must specify concrete cycles per risk and applicable obligations.

### 10.3. Distinguishing policy, procedure, and control

Policies state high-level principles and mandates. Procedures describe step-by-step workflows. Controls are specific activities designed to achieve outcomes or mitigate risks. A policy can be supported by many procedures and controls; never map a broad policy as if it proves all activities were executed.

### 10.4. Common controls and specific controls

Common controls can support multiple systems or units, such as centralized identity management. Specific controls apply only to one service or obligation, such as transaction reconciliation per a customer contract. Document scope and boundaries of each control to prevent over-broad application.

## 11. Multi-framework mapping (crosswalk)

A crosswalk is a table or model linking requirements across frameworks, standards, policies, or obligation sources. The goal is identifying overlaps and differences to reuse controls while preserving unique requirements.

### 11.1. Why use a crosswalk?

One IAM control may support requirements across internal policy, customer contracts, and multiple security frameworks. Implementing each source as a separate control duplicates activities and evidence. Crosswalks identify shared controls and missing supplements.

### 11.2. Mapping relationship levels

Mapping links can be categorized as:

- **Equivalent:** Both requirements have equivalent objectives and scope in the evaluated context.
- **Supports:** A control supports fulfilling part or all of a requirement's objective.
- **Partial:** Only part of the requirement is covered.
- **Related:** Topically related, though insufficient basis to claim fulfillment.
- **Not mapped:** No suitable control identified yet.
- **Not applicable:** Requirement determined out of scope, with rationale and approval.

Do not label clauses "Equivalent" just because wording matches. Compare purpose, scope, conditions, frequency, accountability, and evidence.

### 11.3. Crosswalk example

| Obligation A | Obligation B | Shared control | Notes |
|---|---|---|---|
| Approval before granting sensitive access | Only authorized personnel access data | Access approval workflow | Reusable if covering right systems and roles |
| Periodic access review | Confirm access matches job duties | Access review | Must reconcile frequency and scope across sources |
| Log administrative activities | Ensure change traceability | Audit logging | Must verify event types, log protection, and retention |
| Assess vendors | Control data processor risks | Third-party assessment | May need extra rules for data, location, and subprocessors |
| Test recovery capability | Maintain services per commitment | Recovery exercise | Must compare scope, frequency, and success criteria |

This illustrates crosswalk structuring. It does not assert that specific clauses of any law or standard are equivalent.

### 11.4. One shared control does not mean all requirements are identical

Requirements may share access reviews while differing on target population, cycle, approvers, systems, and evidence. A control catalog can reuse a base activity, while mappings note supplementary nuances required per obligation.

### 11.5. Managing differences

When one source demands more than current controls provide, document the delta and add controls or expand scope. Never water down requirements to the lowest common denominator just to maintain one shared control.

## 12. Assessing coverage and gaps

After mapping, evaluate whether linked controls actually satisfy obligations.

### 12.1. Reference coverage statuses

| Status | Meaning |
|---|---|
| Fully covered | Suitable control exists, covers right scope, and has supporting evidence |
| Partially covered | Control meets only part or lacks key conditions |
| Design gap | No suitable control design exists |
| Implementation gap | Control designed but not deployed across full scope |
| Operating gap | Control deployed but operates inconsistently or lacks evidence |
| Evidence gap | Activity exists but evidence is insufficient to verify |
| Not applicable | Not applicable with recorded rationale and approval |
| Under review | Verifying interpretation or scope |

### 12.2. Distinguishing design gaps and operational gaps

Design gaps occur when necessary controls are not yet designed. Implementation gaps occur when designed controls are not deployed across all scope. Operating gaps occur when controls are not executed or miss required frequency. Evidence gaps occur when execution cannot be proven.

Different gaps require different actions. A new policy may partly address a design gap but will not fix an operating gap if operators lack tools or workflows.

### 12.3. Risk-rating gaps

Prioritize based on obligation severity, impact of non-fulfillment, likelihood, deadlines, affected populations, exposure, and detectability. Consider both statutory mandates and contractual commitments.

### 12.4. Remediation plans

Every gap requires:

- Description and linked requirement source.
- Root cause or hypothesis.
- Risk and impact.
- Remediation action.
- Owner and approver.
- Deadline, interim milestones, and resources.
- Interim compensating controls.
- Completion criteria and verification evidence.

## 13. Evidence and traceability

Evidence is essential to mapping because it supports verifying whether controls operate. Links from obligations to controls lacking evidence or verification methods merely state intent.

### 13.1. Types of evidence

- Approved policies, standards, and procedures.
- Entitlement lists, configurations, and system reports.
- Request, approval, and change tickets.
- Activity logs and alerts.
- Meeting, review, and decision minutes.
- Test, exercise, and independent assessment results.
- Training records and awareness attestations.
- Vendor reports, certifications, and assurance reports.
- Remediation evidence and finding closure confirmations.

### 13.2. Attributes of good evidence

Evidence must be:

- Directly relevant to the requirement and control.
- Covering the exact scope, systems, legal entities, and assessment period.
- Attributed with source, timestamp, and provider.
- Having integrity and protected against unauthorized modification.
- Detailed enough for independent inspection.
- Retained per policy and applicable obligations.
- Free of sensitive data beyond what is necessary.

### 13.3. Design evidence vs. operating evidence

An approved policy is evidence of design or governance commitment. Completed access review reports, confirmed entitlement lists, and revocation tickets are operating evidence. Separate these two types so policies alone are never used to claim operational execution.

### 13.4. Evidence reuse

One report can support multiple requirements, provided scope, period, and criteria match each requirement. For example, a recovery test report may support multiple continuity obligations, yet fails to prove all services were tested if report scope only covered one system.

### 13.5. Managing evidence access rights

Evidence repositories can contain configurations, personal data, vulnerability reports, or contracts. Classify, restrict rights, log access, and enforce retention periods. Do not share entire repositories with everyone simply because they participate in an audit.

## 14. Automating compliance mapping in GRC

GRC platforms can store sources, obligations, controls, owners, assessments, findings, and evidence in a unified model. Automation reduces repetitive work and improves tracking, though it must be built around solid processes and clean data.

### 14.1. Functions suitable for automation

- Registering sources and reminding on effective or review dates.
- Importing structured clause lists from documents.
- Suggesting obligation classifications by topic.
- Suggesting clause-to-control mappings based on text.
- Detecting unmapped clauses or unowned controls.
- Creating assessment tasks and deadline reminders.
- Periodically pulling evidence from integrated systems.
- Tracking exceptions, findings, and remediation plans.
- Generating reports by framework, unit, owner, or status.
- Retaining change history and supporting audit retrieval.

### 14.2. Sample workflow

~~~mermaid
flowchart TD
    A[Register new source or new version] --> B[Extract clauses]
    B --> C[Suggest obligations and topics]
    C --> D[Specialist confirms interpretation]
    D --> E[Propose mapping with control catalog]
    E --> F[Owner checks scope and coverage]
    F --> G[Link evidence and assessment]
    G --> H[Approve mapping]
    H --> I[Monitor changes and due dates]
    I --> J[Reporting and audit]
~~~

### 14.3. Human-in-the-loop

Automation can extract, compare, and suggest, but authorized personnel must confirm legal interpretation, applicability, equivalence levels, and compliance conclusions. Tools must not auto-mark an obligation non-applicable simply because keywords failed to match, or auto-mark "compliant" because a mapping link exists.

### 14.4. Automation quality controls

Monitor extraction accuracy, valid mapping rate, false suggestion rate, missed clauses, source versioning, and result traceability. Automated suggestions must track approval status, confirmer, and change history.

## 15. Data integration with other systems

GRC often requires data from multiple systems. Integration keeps mappings reflective of operational reality rather than static records.

| Data source | Usable data | Purpose |
|---|---|---|
| IAM/IGA | Identities, entitlements, access reviews, and provisioning requests | Access control evidence |
| ITSM | Tickets, changes, incidents, and approvals | Activity and remediation traceability |
| CMDB/Asset inventory | Systems, owners, dependencies | Defining control scope |
| SIEM/Logging | Events, alerts, and admin activities | Monitoring evidence |
| Vulnerability management | Vulnerabilities, severity, patch status | Technical control evaluation |
| HRIS | Units, roles, employment status | JML and accountability assignment |
| Procurement/Vendor management | Contracts, vendors, assessments, renewals | Third-party obligation mapping |
| DLP/Data governance | Data labels, sharing flows, detections | Data handling evidence |
| Backup/DR tools | Backup, recovery, and exercise results | Continuity and recovery evidence |
| Document management | Policies, procedures, approvals, and evidence | Versioning and record keeping |

When integrating, define authoritative data sources, shared identifiers, sync frequency, error handling, and correction responsibilities. Do not treat stale or narrow-scope records as current evidence.

## 16. Tracking regulatory and framework changes

Requirement sources may be amended, superseded, supplemented, or repealed. Organizations need change tracking processes to evaluate impacts on obligations and controls.

### 16.1. Trigger events

- New text enacted or new effective date arrives.
- Existing clauses amended, replaced, or repealed.
- New contract or addendum signed.
- Customer updates security requirements.
- Standard or framework releases new version.
- Organization launches new services, legal entities, markets, or locations.
- Changes in data types, processing purposes, or vendors.
- Audit findings or incidents reveal current interpretations are flawed.

### 16.2. Change impact analysis

When a source changes, identify affected clauses, new or revised obligations, linked controls, impacted systems and units, evidence needing updates, compliance deadlines, and required resources.

### 16.3. Managing effective timelines

Track issuance dates, publication dates, effective dates, transition dates, and expiry dates where applicable. "Enacted" status does not necessarily mean obligations are immediately enforceable. Track transition windows and early readiness milestones.

### 16.4. Retaining mapping history

When mappings change, retain prior versions, editors, rationale, basis, and effective dates. This explains conclusions from prior audits and determines which requirements applied at any historical date.

## 17. Managing applicability and exceptions

A requirement may not apply to a specific legal entity, service, or activity. This determination requires justification and must not serve as a shortcut to dismiss difficult gaps.

### 17.1. Non-applicability records

Non-applicability records should capture:

- Source and clause.
- Scope examined.
- Applicability conditions stated in source.
- Reason conditions are unmet.
- Supporting evidence.
- Interpreter and approver.
- Re-review date or conditions invalidating the conclusion.

### 17.2. Control exceptions

If an obligation applies yet the organization cannot fully meet it, this is typically a gap or managed exception, not "not applicable". Record risk, compensating measures, deadline, approver, and remediation plan.

### 17.3. Non-applicability and risk acceptance are distinct decisions

"Not applicable" means the obligation falls outside scope per defined criteria. "Risk acceptance" means the organization recognizes a risk or gap yet decides to proceed under defined conditions and authority. These two statuses must never be used interchangeably.

## 18. Roles and responsibilities

| Role | Responsibility |
|---|---|
| Executive leadership / Risk committee | Approve appetite, policies, material exceptions, and resources |
| Legal/Compliance | Interpret legal sources, determine applicability, and monitor changes |
| GRC program owner | Manage methodology, data model, processes, and mapping reports |
| Control owner | Design, maintain, and confirm controls in scope |
| Control operator | Execute control activities and provide evidence |
| Business/service owner | Define business scope, data, and impacts |
| Information security | Establish security requirements, assess risks, and support controls |
| Privacy/Data Protection | Evaluate personal data obligations and controls |
| IT/System owner | Maintain configurations, systems, integrations, and technical evidence |
| Procurement/Vendor management | Manage contractual obligations and vendor controls |
| Internal audit | Independently assess mappings, controls, and evidence |

Interpreters of obligations must possess appropriate competence. Control owners remain accountable for control operation. Internal audit must preserve independence and never operate or approve controls on behalf of owners.

## 19. Metrics for monitoring compliance mapping effectiveness

Metrics must reflect quality and actual state, not merely counts of mapped rows.

| Metric | Meaning | Note |
|---|---|---|
| Registered requirement source coverage | Completeness of source catalog | Must define denominator and source scope |
| Applicability confirmation rate | Progress completing interpretation | Separate under-review from non-applicable |
| Approved mapping rate | Traceability from requirements to controls | Mappings need rationale and owners |
| Fully assessed obligation rate | Coverage of design and operating checks | Do not count mappings alone |
| Gap count by severity | Scale of compliance risk | Classify into design, implementation, operating, and evidence gaps |
| On-time remediation action rate | Effectiveness resolving gaps | Track closure verification criteria |
| Valid evidence rate | Ability to supply period-appropriate evidence | Verify scope, timestamp, and integrity |
| Overdue mapping reviews | Maintenance quality | Prioritize changed or high-impact sources |
| Source change analysis turnaround | Speed responding to new mandates | Compare against effective deadlines |
| Validated auto-suggestion accuracy | Automation support quality | Analyze missed clauses as well |
| Overturned non-applicability decisions | Interpretation quality | Analyze root causes and impacted scope |

Each metric needs a definition, data source, measurement period, owner, and action threshold. High mapping rates do not equal high compliance if controls are ineffective or evidence is insufficient.

## 20. Records and evidence to retain

An auditable mapping program must retain:

- Authoritative requirement source inventory and versions.
- Copies or references to original clauses.
- Applicability determinations and rationales.
- Normalized obligations and interpretation history.
- Control catalog and control versions.
- Mapping matrices with rationales, coverage levels, and confirmers.
- Control design and operating evidence.
- Assessment outcomes, findings, and gaps.
- Remediation plans, exceptions, and risk acceptance decisions.
- Source change logs and impact analyses.
- Approval, change, and review history.
- Automation logs, integration sources, and sync statuses.

Records must be classified and protected appropriately. Mapping matrices can expose weaknesses, systems, and contractual obligations; restrict access by duty. Ensure assessors can trace back to sources and re-perform evaluations within scope.

## 21. Practical example: Mapping access management requirements

An online platform enterprise has three requirement sources: an internal IAM policy, customer contract security clauses, and a voluntarily adopted control framework. All three address access management, yet differ in scope and phrasing.

### 21.1. Identifying obligations

The GRC team extracts relevant requirements:

- Access must be granted by business need and approved.
- Sensitive privileges must be reviewed periodically.
- Unneeded privileges must be revoked.
- Administrative activities and privilege changes must be logged.
- Third-party access must be limited in scope and duration.

These obligations must tie back to exact source clauses; the list above illustrates extracted requirements.

### 21.2. Building shared controls

The organization defines controls:

| ID | Control | Owner | Evidence |
|---|---|---|---|
| CTRL-IAM-01 | Access requests require business justification and proper approval | System owner | Tickets and approval history |
| CTRL-IAM-02 | Access assigned by role and least privilege | IAM owner | Role matrix and effective entitlement report |
| CTRL-IAM-03 | Sensitive privileges reviewed on schedule | Application owner | Access reviews and revocation actions |
| CTRL-IAM-04 | Inappropriate privileges are revoked | IAM operations | Revocation tickets and system logs |
| CTRL-IAM-05 | Administrative activities logged and protected | Security operations | Centralized logs and check outcomes |
| CTRL-IAM-06 | Third-party access has clear duration and scope | Vendor/service owner | Approvals, accounts, expiry dates, and access logs |

### 21.3. Executing mapping

Access approval requirements link to CTRL-IAM-01 and CTRL-IAM-02. Access review requirements link to CTRL-IAM-03 and may require CTRL-IAM-04 to prove post-review actions. Activity logging links to CTRL-IAM-05. Third-party access requires CTRL-IAM-06 plus authentication and monitoring controls.

### 21.4. Assessing gaps

During assessment, the organization holds approval tickets and entitlement reports but lacks revocation evidence for some unneeded privileges. Mapping shows the requirement has a linked control, yet operational state is incomplete. This is a gap requiring action, not compliant just because a control ID sits in the matrix.

### 21.5. Remediation plan

- Quantify unrevoked privileges and affected systems.
- Prioritize privileged accounts or sensitive data access.
- Assign IAM operations to execute and application owners to verify.
- Retain tickets, revocation logs, and review outcomes.
- Update workflows so access review findings automatically spawn remediation tasks.
- Re-test next cycle and update mapping status.

This example demonstrates compliance mapping links requirements, controls, evidence, and actions. Mapping's value lies in traceability and surfacing gaps, not producing a long matrix of links.

## 22. Common mistakes

- **Keyword-only mapping:** Linking clauses with shared words but differing objectives or scopes.
- **Dropping source references:** Unable to trace back to original clauses and context.
- **Lumping multiple obligations into one row:** Hard to tell which parts are met.
- **Confusing recommendations with mandatory obligations:** Misreporting binding nature.
- **Assuming one control satisfies all requirements:** Ignoring differences in frequency, scope, and evidence.
- **Marking compliant from mapping alone:** Skipping design and operational checks.
- **Using policies as sole evidence:** Failing to prove real control operation.
- **Failing to distinguish design and operating gaps:** Applying remediation that misses root cause.
- **Undocumented non-applicability:** Creating shortcuts to drop hard requirements.
- **No version control:** Mappings pointing to amended or expired clauses.
- **Missing owners:** Obligations and controls sitting in systems with nobody maintaining them.
- **Automating legal conclusions:** Treating tool suggestions as authoritative decisions.
- **Ignoring service and legal entity scope:** Applying conclusions to wrong targets.
- **Reusing out-of-period evidence:** Using stale or out-of-scope evidence for current conclusions.
- **Chasing coverage percentages:** Optimizing mapping counts rather than quality and effectiveness.
- **Not tracking actions:** Logging findings without assignees and deadlines.

## 23. Self-check exercise

**Scenario:** An enterprise provides data hosting and processing services for corporate clients. It needs to manage requirement sources including internal InfoSec policy, customer service contracts, data processing addenda, and a chosen control framework supporting independent assessments. All sources address access management, logging, incident handling, backups, and vendor management. Currently, each department maintains separate spreadsheets; control names conflict, several clauses lack owners, evidence sits across multiple repositories, and active versions are unclear.

Perform the following tasks:

1. Define mapping scope and source categories to register.
2. Propose a data structure managing sources, clauses, obligations, controls, mappings, evidence, and gaps.
3. Select an access management requirement group, split into atomic obligations, and describe how to keep ties to original clauses.
4. Design a shared control catalog and state how to handle controls covering only part of a requirement.
5. Propose coverage statuses and how to distinguish design gaps, implementation gaps, operating gaps, and evidence gaps.
6. Define roles accountable for interpreting obligations, confirming mappings, operating controls, and independent assessment.
7. Propose an automated workflow to detect new sources, remind reviews, and collect evidence.
8. Identify metrics and records required to prove mapping maintenance.

A sound solution builds a versioned source catalog with effective dates; normalizes clauses into testable obligations; uses stable control IDs; retains many-to-many links and mapping rationales; links evidence by period and scope; classifies gaps by root cause; and assigns owners and deadlines. Automation can spot changes, suggest links, and remind tasks, while specialists must validate applicability, interpretation, and conclusions. Reporting must highlight unassessed requirements, partial mappings, missing evidence, and open remediation actions.

## Conclusion

Compliance mapping builds traceable links across requirement sources, obligations, control objectives, controls, owners, evidence, and assessment results. An effective program accurately defines scope and applicability, normalizes obligations, establishes a reusable control catalog, manages many-to-many crosswalks, and separates coverage levels from compliance conclusions. GRC automation tracks sources, suggests mappings, collects evidence, and manages actions, while authorized personnel must confirm critical interpretations and decisions. When mappings are maintained against versions, changes, and real evidence, organizations can manage obligations consistently, spot gaps early, and support evidence-backed audits.
