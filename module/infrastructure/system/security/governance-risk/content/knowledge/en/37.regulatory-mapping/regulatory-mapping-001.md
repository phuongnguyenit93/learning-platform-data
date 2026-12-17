# Regulatory mapping

An organization may be subject to multiple requirements from laws, regulators, licenses, contracts, industry standards, and internal policies. These requirements often use different terminology while aiming at common objectives such as data protection, access control, incident management, business continuity, and vendor oversight. If each department maintains its own separate list, the organization struggles to know which requirements apply to which systems, which controls are addressing them, where the evidence resides, and which gaps need remediation.

**Regulatory mapping** is the process of identifying legal, regulatory, contractual, or standard requirements applicable to the organization, decomposing them into manageable obligations, and linking each obligation to the corresponding processes, controls, owners, and evidence. The output is typically maintained in a mapping matrix or repository to support compliance assessments, risk governance, audits, and change management.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, risk appetite definition, impact assessment, and treatment selection through to residual risk tracking. Regulatory mapping connects external requirements with the organization's internal governance and control system. As a result, the organization can explain which requirements apply, who is accountable, which controls fulfill them, what evidence proves compliance, and what must change when regulations or business operations evolve.

## Learning objectives

After this lesson, learners can:

- Explain the purpose and structure of regulatory mapping in compliance and information security risk governance.
- Distinguish between legal obligations, regulatory authority requirements, contractual clauses, voluntary standards, and internal policies.
- Determine applicability scope based on legal entity, location, activities, data types, industry, and the organization's role.
- Decompose texts or clauses into specific obligations that can be assigned ownership and tested.
- Link obligations to control objectives, internal controls, processes, systems, owners, and evidence.
- Analyze gaps, compliance levels, risks, and remediation plans.
- Design a mapping matrix supporting bidirectional traceability between requirements and controls.
- Manage regulatory sources, versions, changes, and periodic reviews.
- Report mapping status and use the results to prioritize resources.

## 1. What is regulatory mapping?

Regulatory mapping is the activity of establishing a verifiable link between external requirements and how the organization fulfills them. A requirement is usually not fulfilled merely by citing a document. The organization needs to determine whom the requirement applies to, which activities and assets are in scope, what actions must be taken, who is accountable, and what evidence proves execution.

For example, an information protection requirement may be translated into specific obligations such as data classification, access restriction, log retention, vendor management, and incident handling. These obligations can be addressed by multiple different controls and processes. Regulatory mapping records those links and indicates the current fulfillment status.

### Core components

A useful mapping typically includes the following components:

1. **Requirement source:** text, clause, license, contract, or standard.
2. **Applicability scope:** legal entity, country, location, industry, service, data, and activity.
3. **Obligation:** specific behavior or outcome the organization must achieve.
4. **Control objective:** protective or governance outcome that the obligation aims for.
5. **Controls and processes:** how the organization executes the obligation.
6. **Ownership:** individuals accountable for the obligation, control, and evidence.
7. **Evidence:** records demonstrating that the control is designed and operating.
8. **Status and gaps:** level of fulfillment, issues, and required actions.
9. **History and changes:** source version, effective date, review date, and decisions.

### Mapping is more than a document reference table

A list of law, regulation, or standard names helps show which sources exist, but it does not show how the organization fulfills them. Mapping must go further from source to obligation, from obligation to control, and from control to evidence. If a row merely states "addressed by the information security policy" without specifying clauses, controls, and concrete evidence, reviewers cannot verify the conclusion.

### Mapping does not generate legal conclusions by itself

Determining whether a requirement applies may depend on legal interpretation, operational scope, and specific facts. Regulatory mapping helps the organization manage information and evidence; unclear legal matters must be verified by Legal or competent experts. A mapping sheet compiled independently by a technical team should not be treated as a final legal opinion.

## 2. Why does an organization need regulatory mapping?

### Understand applicable obligations

The organization needs to know which requirements relate to its legal entities, services, data, locations, and roles. Mapping helps distinguish truly applicable requirements from content that is purely informational or out of scope.

### Connect compliance with controls

An obligation may be met by multiple controls across different units. Mapping helps identify which controls implement the obligation, preventing a disconnect where Legal tracks regulatory texts while IT tracks configurations with no link between them.

### Detect gaps and risks

When an obligation has no control, a control lacks full coverage, or evidence is missing, the organization can assess the impact and prioritize remediation. Compliance gaps can create legal, financial, operational, data, and reputational risks.

### Reduce duplication and cost

Multiple requirement sources may point toward the same objective. With good mapping, the organization can identify a single control that satisfies multiple obligations, reuse appropriate evidence, and coordinate assessment programs. However, it must verify that the scope and criteria are genuinely equivalent before sharing them.

### Support change and investment

When new regulations are issued or systems expand to another market, mapping shows which obligations change and which controls require adjustment. Leadership can use this data to allocate budget, staffing, and timelines.

### Establish accountability

Mapping helps answer questions from leadership, auditors, and regulators: which requirements apply, who is accountable, where the evidence resides, which gaps remain, and when remediation decisions were made.

## 3. Distinguishing requirement source types

Not every document containing "must" or "should" carries the same binding force. Before mapping, the nature of the source and its binding mechanism must be determined.

| Source type | Characteristics | Illustrative examples | Management approach |
|---|---|---|---|
| Laws | Mandatory rules within the applicable jurisdiction and conditions | Statutes, decrees, regulations in force | Verify validity, scope, and interpretation with Legal |
| Regulatory authority rules | Requirements issued by competent authorities for regulated entities | Circulars, rules, binding directives, or regulatory decisions | Identify regulated entities, deadlines, and oversight mechanisms |
| Licenses or operating conditions | Conditions attached to the right to perform a specific activity | Licensing conditions, service maintenance conditions | Link to legal entities, activities, and accountable persons |
| Contracts | Obligations committed to customers, partners, or vendors | Confidentiality clauses, incident notification, audit rights | Identify parties, duration, service scope, and relevant clauses |
| Voluntary standards or frameworks | Benchmarks chosen or committed to by the organization | ISO, NIST, or industry standards | Record exact version, certification scope, or commitment |
| Internal policies | Requirements established by the organization itself | Access control policy, configuration standards | Manage owners, approvals, exceptions, and internal effectiveness |
| Public commitments | Statements or commitments made to customers, the market, or stakeholders | Service level commitments or data protection commitments | Verify binding force, published content, and how to demonstrate compliance |

### Distinguish mandatory requirements from guidance

A document may contain binding clauses, explanatory notes, examples, or recommendations. The exact portion creating an obligation must be identified. Every item in guidance or reference material should not be labeled "legally mandatory."

### Distinguish standards from law

A voluntary standard can become an obligation if referenced in a regulation, license, contract, or organizational commitment. In that case, the basis creating the obligation and the applicability scope must be recorded. One should not assume every organization is legally required to certify against a standard merely because that standard is widespread.

### Distinguish contractual obligations from legal obligations

A contract clause may require a specific incident notification timeframe or audit right. This clause is binding under the contractual relationship and may be stricter than general legal requirements. Mapping must preserve the separate source and binding mechanism to avoid misinterpretation.

## 4. Determining applicability scope

A regulatory source may apply only to certain legal entities, activities, or data types. Scope cannot be concluded solely from a country name or industry name.

### Legal entity and organizational role

Identify which legal entity delivers services, controls data, processes data on behalf of another party, operates infrastructure, or participates in the supply chain. Within a corporate group with multiple subsidiaries, obligations do not necessarily apply identically to every entity.

### Location and territorial scope

Consider where the organization is incorporated, where services are delivered, where customers or data subjects reside, where data is collected and processed, and where infrastructure is hosted. A cross-border service may fall under multiple regulatory regimes; each activity and relevant connecting factor must be analyzed.

### Industry and activity type

Some requirements apply only to regulated sectors such as finance, healthcare, telecommunications, energy, or critical infrastructure. It must be verified whether the organization falls within the covered entity group, holds a license, or provides a regulated activity.

### Data and related subjects

Determine data types, processing purposes, data subjects, controller or processor roles, sensitivity levels, retention periods, and sharing flows. The same system may process multiple data categories carrying different obligations.

### Products, services, and processes

Specify which activities are regulated: transaction intake, storage, data transmission, customer support, payment processing, device operation, or providing services to third parties.

### Thresholds and applicability conditions

Some regulations may depend on size, transaction type, number of data subjects, revenue level, materiality, or licensing conditions. The basis for determining thresholds, input data, and the confirming reviewer must be recorded.

### Recording applicability conclusions

Each source should carry a status such as applicable, not applicable with rationale, requires verification, or conditionally applicable. For a not-applicable conclusion, record the rationale and approver; do not leave cells blank so readers cannot tell whether it has been reviewed.

## 5. Building a regulatory source inventory

Before decomposing obligations, the organization needs a reliable, version-controlled inventory of sources.

### Input sources

- Legal databases and official portals of competent authorities.
- Instruments, decisions, licenses, and notices sent directly to the organization.
- Contracts, addenda, SLAs, data processing agreements, and audit clauses.
- Lists of standards, certifications, or frameworks to which the organization is committed.
- Internal policies, standards, and procedures.
- Verified legal opinions, change notices, and industry bulletins.
- Audit records, compliance assessments, and prior findings.

### Source metadata fields

| Field | Information to record |
|---|---|
| Source ID | Unique source identifier |
| Source name | Official title and commonly used name |
| Source type | Law, regulation, contract, standard, or policy |
| Issuing authority / party | Competent authority, counterparty, or internal owner |
| Number / reference | Document number, clause, contract, or standard code |
| Version | Applicable version or amendment |
| Issue date | Date issued or signed |
| Effective date | Date applicability begins |
| Expiration date | End date of validity, if any |
| Scope | Legal entities, locations, activities, and subjects |
| Verification source | Link or location of the official document |
| Legal / business owner | Person confirming applicability and person accountable for business operations |
| Review date | Next scheduled review date |
| Status | Draft, in force, amended, expired, or pending verification |

### Checking version and validity

Outdated copies or unattributed summaries should not be used as the sole basis. Official texts, amendments, superseding instruments, effective dates, transitional provisions, and related implementing guidance must be verified. For contracts, addenda, renewals, and amendment clauses must be checked.

### Managing secondary sources

Newsletters, analytical articles, and consultant briefings can help detect changes, but they must be traced back to the official source before concluding obligations. Store both secondary sources and verification sources if they serve different roles.

### Avoiding overly broad collection

The inventory should focus on sources potentially applicable to the organization. A catalog of thousands of unclassified or unverified documents increases noise and can cause actual obligations to be missed.

## 6. Decomposing sources into manageable obligations

A legal clause may contain multiple obligations, conditions, and exceptions. It must be decomposed into granular requirements clear enough to attach owners, controls, and evidence.

### Reading clauses in context

When analyzing a clause, examine definitions, scope, conditions, exceptions, deadlines, roles, and cross-referenced clauses. A single sentence should not be detached from explanatory text or definitions in a way that alters its meaning.

### Writing obligations as actions or outcomes

A well-written obligation typically states:

- Who must perform or ensure something.
- Which object or activity it applies to.
- Conditions or triggering events.
- Deadlines, frequencies, or criteria if specified by the source.
- Required outcomes or records to retain.

Generic structural examples:

- "The organization must maintain appropriate access controls for systems processing in-scope data."
- "Upon detecting an incident meeting reporting thresholds, the responsible unit must notify according to the prescribed timeframe and channel."
- "Relevant records must be retained for the period determined under the applicable obligation."

The sentences above are structural examples only, not citations or assertions regarding a specific statute. Actual obligations must be interpreted from verified sources and applicability conditions.

### Separating obligations from implementation methods

A source may require an outcome without mandating a single technology. Mapping must preserve the obligation intact while separately recording how the organization chooses to satisfy it. An internal technical solution should not be turned into legal text if the source does not require it.

### Separating conditional obligations

If an obligation arises only when an event occurs, a threshold is met, or a specific data type is processed, the triggering condition must be explicitly recorded. This prevents misapplication and supports building event-detection procedures.

### Assigning stable obligation IDs

Each obligation should have its own Obligation ID linked to the Source ID, clause, version, and scope. When a text is amended, preserve history and identify which obligations were added, modified, or retired.

## 7. Model for linking obligations to controls

The goal of mapping is to establish a traceability path from requirements to fulfillment mechanisms and evidence.

### Basic mapping chain

```text
Regulatory / contractual source
          |
          v
Clause or condition
          |
          v
Obligation
          |
          v
Control objective
          |
          v
Control / Process / Policy
          |
          v
System / Asset / Executing unit
          |
          v
Control owner / Evidence owner
          |
          v
Evidence and test results
          |
          v
Compliance status / Gap / Action
```

### One obligation may link to multiple controls

A data protection obligation may require access control, encryption, monitoring, key management, training, and incident response. A single control rarely covers an entire obligation.

### One control may satisfy multiple obligations

An access management process may support multiple requirements from laws, contracts, and standards. However, scope, frequency, subjects, and evidence must be compared. If one source requires quarterly reviews while another requires monthly reviews, a shared control satisfies both only if designed to the stricter standard and covering the appropriate scope.

### Many-to-many mapping

The relationship between obligations and controls is usually many-to-many. Identifiers should be used for Source, Obligation, Control, System, Evidence, and Action rather than copying text across one giant spreadsheet. This structure allows updating a control once without manually editing every duplicated description.

### Maintaining bidirectional traceability

From an obligation, one must be able to trace to controls, owners, and evidence. From a control, one must also see which obligations it supports. Bidirectional traceability helps assess impact when regulations change or when a control fails.

## 8. Determining fulfillment levels and gaps

Having a link between an obligation and a control does not mean the obligation is fulfilled. Design, deployment scope, operating effectiveness, and evidence all must be assessed.

### Assessment dimensions

| Dimension | Question |
|---|---|
| Applicability | Does the obligation apply to this legal entity, activity, and period? |
| Design | Is the control designed to satisfy the obligation's objective? |
| Implementation | Has the control been deployed across the entire required scope? |
| Operating effectiveness | Does the control operate consistently and at the right frequency? |
| Evidence | Is appropriate, sufficient, and traceable evidence available? |
| Ownership | Is there an accountable owner with authority to execute? |
| Timeliness | Are deadlines, cycles, and triggers met? |
| Exceptions | Are exceptions evaluated, approved, time-bounded, and tracked? |

### Suggested mapping statuses

| Status | Meaning |
|---|---|
| Not assessed | Fulfillment level has not yet been evaluated |
| Not applicable | Not applicable, with documented rationale and reviewer confirmation |
| Not mapped | Obligation identified, but no control linked yet |
| Mapped – unverified | Control linked, but evidence has not been verified |
| Partially implemented | Control covers only part of the scope or is incomplete |
| Implemented – evidence pending | Control reported as implemented, but evidence is insufficient |
| Operating effectively | Appropriate evidence shows the control operates per criteria within the tested scope |
| Gap identified | A gap or deviation exists requiring action |
| Remediation in progress | Remediation plan is being executed |
| Accepted / exception approved | A valid exception or risk acceptance decision exists within scope and timeframe |
| Closed / verified | Obligation verified as fulfilled or no longer applicable |

Status names may be tailored, but they must be clearly defined. A single "Compliant" status should not be used for every case without distinguishing self-attestation, implementation, and verification.

### Gap classification

- **Coverage gap:** no control exists for the full obligation or scope.
- **Design gap:** existing control is insufficient to achieve the objective.
- **Implementation gap:** control is designed but not fully deployed.
- **Operating gap:** control is not executed properly or is ineffective.
- **Evidence gap:** evidence is missing to demonstrate execution.
- **Ownership gap:** no owner is assigned or authority is unclear.
- **Timing gap:** deadlines or frequencies are not met.
- **Change gap:** mapping was not updated after sources, systems, or activities changed.

### Non-applicability also requires evidence

If concluding an obligation does not apply, record the conditions examined, supporting data, rationale, and confirming reviewer. When operations change, non-applicability conclusions must be re-reviewed.

## 9. Assessing risk from compliance gaps

Not all mapping gaps carry the same severity. Organizations need to assess consequences and likelihood to prioritize remediation.

### Defining scenarios

Describe the cause, event, and consequence. For example, because the incident detection process lacks a clear owner and trigger, a reportable event might not be identified on time, leading to breach of an obligation and impact on customers.

### Assessing impact

Consider:

- Potential legal consequences or regulatory enforcement actions.
- Fines, compensation, investigation costs, and remediation costs.
- Impact on customers, partners, and individuals' rights.
- Service disruption or operational restrictions.
- Reputation, trust, and business relationships.
- Cascading impacts on related legal entities or systems.
- Human safety or environmental impact if the obligation relates to physical operations.

### Assessing likelihood and exposure duration

Likelihood depends on obligation type, processes, control strength, event frequency, exposure level, and detection capability. An incident reporting obligation might not trigger every day, but without an identification and coordination procedure, when an incident occurs the organization may miss the deadline.

### Prioritizing by obligation nature

Mandatory obligations, fixed deadlines, license conditions, or severe impacts may require high priority even when event likelihood is low. Quantitative risk scores alone should not be used to overlook non-waivable legal conditions.

### Linking with the risk register

A gap may create a risk record or link to an existing risk. Duplicate records for the same scenario should be avoided, while preserving links to each obligation and source. The risk owner manages the scenario; the compliance or legal owner supports obligation definition; the control owner and action owner address controls.

## 10. Designing a regulatory mapping matrix

A mapping matrix is a common tool to represent relationships among sources, obligations, controls, owners, and evidence. Its structure must be detailed enough for verification without becoming overly complex and quickly outdated.

### Core data fields

| Field | Content |
|---|---|
| Source ID | Identifier of the regulatory or commitment source |
| Source reference | Title, number, version, and clause |
| Obligation ID | Identifier of the decomposed obligation |
| Obligation text | Interpretation of the obligation and applicability conditions |
| Applicability rationale | Basis for concluding applicable or not applicable |
| Entity / jurisdiction | Legal entity and territorial scope |
| Business activity | Related activity, service, or process |
| Data / system | In-scope data types, systems, and assets |
| Control ID | Fulfilling control or process |
| Control description | Objective, execution method, frequency, and scope |
| Control owner | Person accountable for the control |
| Evidence reference | Documents, logs, reports, or test records |
| Compliance status | Defined fulfillment status |
| Gap / risk ID | Related gap or risk |
| Action ID / owner | Action, assignee, and due date |
| Approver | Person confirming the conclusion or exception |
| Review date | Next review date |
| Change history | Version and reason for change |

### Condensed mapping example

| Illustrative obligation | Control objective | Internal control | Evidence | Illustrative status |
|---|---|---|---|---|
| Only authorized persons may access in-scope data | Prevent unauthorized access | Access provisioning process, MFA, access reviews, and revocation | Approval tickets, configurations, entitlement lists, logs | Mapped – operating effectiveness check needed |
| Reportable incidents must be identified and escalated on time | Detect and coordinate incidents promptly | Triage process, escalation, and on-call schedule | Incident log, detection timestamp, notifications, and approvals | Gap if trigger or owner is missing |
| Records must be retained for the applicable period | Ensure retention and retrieval | Retention schedule, deletion controls, and archive management | Retention schedule, deletion logs, destruction certificates | Under verification |
| Data processors must perform obligations per agreement | Manage third-party risk | Vendor due diligence, contract clauses, and monitoring | Due diligence, contracts, reports, and review minutes | Depends on verification results |

The table above illustrates structure only. In practice, replace with actual clauses, applicability rationales, and organization-confirmed controls.

### Separating legal text from control descriptions

Verbatim text or exact clause references should be stored in source fields, with obligation interpretation in a separate field and fulfillment mechanisms in control fields. This separation allows updating control descriptions without distorting source content.

### Supporting many-to-many relationships

If one row holds multiple obligations and multiple controls, it is hard to see which control addresses which part. A dedicated junction table between Obligation ID and Control ID can be used, along with relationship type and scope. Each link requires a rationale and verification status.

## 11. Managing evidence for mapping

Mapping is only valuable when traceable to appropriate evidence. Design evidence must be distinguished from implementation and operating evidence.

### Types of evidence

- Policies, standards, procedures, and approval decisions.
- Inventories of assets, systems, data, and legal entities.
- System configurations, entitlement lists, and activity logs.
- Tickets, approvals, review minutes, and training records.
- Monitoring, incident, testing, and recovery reports.
- Contracts, vendor assessments, and external attestations.
- Audit reports, independent inspection results, and remediation outcomes.
- Exception records, risk acceptances, and decisions by competent authorities.

### Checking relevance

Evidence must support the right obligation, system, legal entity, and period. A general policy does not necessarily prove every system has deployed the control. Likewise, a vendor audit report does not automatically prove every service used by the organization falls within the report's scope.

### Checking sufficiency and reliability

Identify the evidence generation source, performer, timestamp, scope, filters, mutability, and review process. If data is aggregated manually, record the methodology and reviewer. If sampling is used, record the sampling method and limitations.

### Managing evidence currency

Evidence can become outdated when policies, configurations, or scope change. Each evidence item should have an owner, collection date, applicable period, review date, and retention period. An old configuration screenshot should not be used to prove a control is currently operating.

### Protecting information

Evidence may contain personal data, trade secrets, customer information, or security details. It must be classified, access-restricted, protected in storage and transit, and shared only on a need-to-know basis.

## 12. Assigning responsibilities and mapping governance

Regulatory mapping typically requires coordination across Legal, Compliance, Risk Management, Information Security, Business Operations, IT, and system owners.

| Role | Responsibilities |
|---|---|
| Legal / Regulatory affairs | Track sources, verify validity, interpret legal matters, and determine applicability scope |
| Compliance owner | Coordinate compliance obligations, mapping methodology, and status reporting |
| Risk owner | Manage risks arising from gaps or unfulfilled obligations |
| Business / Process owner | Confirm activities, processes, legal entities, and business impact |
| System / Asset / Data owner | Confirm systems, assets, data, and technical scope |
| Control owner | Confirm design, implementation, and operation of controls |
| Action owner | Execute remediation actions and provide evidence |
| Evidence owner | Maintain evidence sources and confirm completeness and currency |
| Information security | Support mapping information security requirements to technical and operational controls |
| Internal audit / Assurance | Independently assess mapping quality and evidence per audit plan |
| Leadership / Risk committee | Approve policies, resources, exceptions, and escalated decisions |

### Distinguishing interpreters from executors

Legal may confirm how an obligation is understood, without necessarily operating the control. The control owner is accountable for the control; the evidence owner maintains evidence; the risk owner manages risks. One person may hold multiple roles where appropriate, but records must clearly state responsibilities for each role.

### Illustrative RACI

| Activity | Legal | Compliance | Risk owner | Control owner | Internal audit |
|---|---|---|---|---|---|
| Track sources and amendments | A/R | C | I | I | I |
| Determine applicability scope | A/R | R/C | C | C | I |
| Decompose obligations and map | C | A/R | C | R/C | I |
| Confirm controls and evidence | C | C | C | A/R | I |
| Assess gap risks | C | C | A/R | C | I |
| Plan and execute actions | C | C | A | R | I |
| Independent assessment | I | I | I | I | A/R |

This RACI is an example only. Organizations must adapt it to their structure, authorities, and internal rules. Internal audit should not become the owner of obligations or controls that it will independently assess.

## 13. Process for building regulatory mapping

The following process can be applied when creating or updating mapping for a topic, legal entity, or service.

### Step 1: Define objective and scope

Clarify which legal entities, services, markets, data types, or control programs the mapping serves. Identify the users of the output, cutoff date, and required level of granularity.

### Step 2: Collect sources and verify validity

Gather relevant instruments, contracts, standards, and policies. Verify official sources, versions, effective dates, amendments, superseding instruments, and transitional provisions.

### Step 3: Assess applicability

Examine legal entity, territory, industry, activities, data, role, and thresholds. Record the rationale for each conclusion of applicable, not applicable, or requires verification.

### Step 4: Decompose into obligations

Identify clauses and split them into assignable obligations. Record conditions, triggers, deadlines, exceptions, and required outcomes.

### Step 5: Group obligations by control objective

Group similar obligations such as access management, data protection, incident management, record retention, business continuity, or vendor management. Retain references to each obligation's origin.

### Step 6: Link to existing controls

Identify policies, processes, and technical and operational controls fulfilling the obligations. Record Control ID, scope, frequency, owner, and many-to-many relationships.

### Step 7: Identify evidence

List documents and data capable of demonstrating design, deployment, and operating effectiveness. Check source, period, completeness, and traceability.

### Step 8: Assess status and gaps

Determine mapping status according to defined criteria. Classify gaps across scope, design, implementation, operation, evidence, ownership, or timeliness.

### Step 9: Assess risks and prioritize

Consider mandatory nature, consequences, deadlines, exposure, likelihood, and operational impact. Link to the risk register and define escalation paths.

### Step 10: Develop remediation plans

Assign action owners, deliverables, due dates, resources, interim measures, and completion criteria. If exceptions exist, execute a separate review and approval process.

### Step 11: Review and approve mapping

Legal confirms interpretation and scope where needed; control owners confirm controls; risk owners confirm risks; the compliance owner consolidates and submits to competent authorities per governance rules.

### Step 12: Maintain and update

Establish review schedules, change triggers, source owners, and notification procedures. Update when new texts, amendments, new contracts, system changes, incidents, or findings occur.

## 14. Regulatory change management and mapping lifecycle

Regulatory mapping is not a one-time document left static. Sources may be amended, superseded, or expire; business operations and architecture may also change.

### Monitoring source changes

Establish appropriate monitoring channels such as official portals, regulator notices, contract updates, and standard announcements. Record detection date, reviewer, and verification source. Do not rely solely on emails or secondary newsletters.

### Impact analysis

When a source changes, compare versions to identify new, modified, or deleted obligations or changed deadlines. Query the mapping to locate affected legal entities, activities, systems, controls, and evidence.

### Assessing transition periods

A change may have separate issue dates, effective dates, and transition deadlines. Distinguish when the organization learns of the change, when compliance becomes mandatory, and implementation milestones. Clearly document the basis for the execution schedule.

### Triggering reviews on operational changes

Beyond regulatory text changes, update mapping when:

- Launching new legal entities, markets, branches, or services.
- Collecting new data types or changing processing purposes.
- Moving data or infrastructure to another region.
- Changing vendors, subcontractors, or processing models.
- Changing architecture, systems, data flows, or processes.
- Experiencing incidents, audit findings, or new customer requirements.
- Changing licenses, roles, or operating conditions.

### Managing versions and decision history

Preserve mapping versions, update dates, editors, rationales, and approvals. Do not overwrite history so the organization cannot explain why an obligation was assessed differently in prior periods.

### Handling expired sources

Do not delete expired sources if they remain relevant to prior audit periods, contracts, or historical events. Mark the status, end date, and superseding source; retain historical mappings in accordance with record retention requirements.

## 15. Mapping multiple frameworks and avoiding double counting

An organization may simultaneously have to satisfy multiple sources with similar content. Mapping can reduce duplicate effort when equivalent objectives and scopes are established.

### Grouping by shared objectives

For example, multiple sources may require access control, data protection, incident management, or vendor oversight. The organization can group by Control Objective and link each distinct obligation to the corresponding controls.

### Do not merge distinct obligations merely for similar wording

Two clauses may both mention "access management" while differing in subjects, frequency, deadlines, protection level, or audit rights. Keep separate Obligation IDs and compare conditions before using a shared control.

### Crosswalks between frameworks

A crosswalk is a reference table between requirements or controls of two or more frameworks. It helps locate similar content but does not prove two frameworks are completely equivalent.

| Topic | Framework A | Framework B | Observation |
|---|---|---|---|
| Identity management | Requires provisioning and revocation controls | Requires authentication and account management | Overlap exists, but authentication scope must be checked |
| Incident management | Requires detection and handling | Requires notification under defined conditions | One process may support both, though deadlines may differ |
| Record retention | Requires maintaining records | Requires traceable evidence | Record types and retention periods must be compared |

This is a structural example, not an official crosswalk of any specific standard suite.

### Stricter-rule-first is not always sufficient

If one source requires higher frequency, applying that frequency may satisfy the frequency part of another source. However, subjects, methods, approvers, evidence, and conditions must still be checked. Full compliance cannot be concluded solely because one parameter appears stricter.

### Avoiding double counting

One control may be used to fulfill multiple obligations. Reporting should distinguish unique obligations, unique controls, and unique gaps. Do not count the same remediation action or the same risk multiple times simply because it relates to multiple sources.

## 16. Evaluating and assuring mapping quality

Mapping must be reviewed to ensure it is not only complete in quantity, but also accurate and usable.

### Checking sources and versions

Verify official sources, versions, effective dates, transitional provisions, and supersession status. Identify missing or outdated sources.

### Checking applicability scope

Sample applicable and not-applicable conclusions to inspect rationales, data, and reviewers. Check whether new legal entities, markets, and services have been brought into scope.

### Checking obligation decomposition

Ensure obligations are neither overly generic nor stripped of context. Verify that conditions, deadlines, triggers, exceptions, and responsibilities are fully recorded.

### Checking control links

Cross-check obligations against objectives and controls. If a control covers only part of an obligation, explicitly record the uncovered portion. Check bidirectional links and unlinked records.

### Checking evidence

Verify that evidence matches the right system, legal entity, period, scope, and criteria. Check completeness, source, approvals, and operating effectiveness.

### Checking ownership and actions

Ensure obligations and controls have appropriate owners; gaps have a risk ID or action ID, due date, and status. Review overdue actions and expired exceptions.

### Independent evaluation

For material obligations, Assurance or Internal Audit may test a sample of mappings and evidence. Evaluators must maintain appropriate independence and must not become owners of mappings they assess.

## 17. Reporting regulatory mapping status

Reporting must serve concrete decisions: which sources are new, which obligations are unfulfilled, which risks require escalation, and which resources must be added.

### Report contents

- Number of active sources by type and scope.
- Number of obligations identified, under review, or pending verification.
- Percentage of obligations with linked controls.
- Percentage of obligations with tested evidence.
- Gaps by type, risk level, legal entity, and system.
- Obligations with upcoming or overdue deadlines.
- Exceptions, acceptance decisions, and expiration conditions.
- Remediation actions, owners, progress, and dependencies.
- Regulatory changes and incomplete impact assessments.
- Issues requiring leadership decision or resources.

### Reference metrics

| Metric | Interpretation | Note |
|---|---|---|
| Source coverage | Percentage of in-scope sources inventoried and verified | Denominator and source scope must be defined |
| Obligation mapping coverage | Percentage of obligations linked to controls | A link does not prove control effectiveness |
| Evidence coverage | Percentage of material obligations with appropriate evidence | Period and evidence scope must be checked |
| Verified compliance | Percentage of obligations verified as fulfilled per criteria | Not identical to self-attestation |
| Open gaps | Number of open gaps by severity and type | Avoid double counting the same root cause |
| Overdue actions | Number of overdue remediation actions | Tie to risk level and obligation deadlines |
| Change assessment timeliness | Time from detecting a new source to completing impact analysis | Define start and end milestones |
| Applicability review | Percentage of applicable/not-applicable conclusions reviewed on schedule | Focus on operational changes |
| Repeat findings | Number of repeated findings involving the same obligation or control | Indicates root cause has not been resolved |

### Avoiding misleading compliance percentages

A high percentage can mask a severe unfulfilled obligation. Reports must separately highlight obligations exceeding thresholds, time-bound obligations, overdue exceptions, and high-impact findings. They must also distinguish "mapped," "implemented," "evidenced," and "verified."

### Tailoring reports by audience

Legal needs to see sources and interpretations; control owners need to see controls and evidence; risk owners need to see scenarios and priorities; leadership needs to see material gaps, trends, and decisions. The same underlying data can be presented through different views.

## 18. Practice scenario: mapping data protection obligations

A digital service provider collects customer information for account creation, transaction processing, and after-sales support. Data is stored on a cloud platform and certain support activities are performed by a vendor. The organization needs to map data governance and information security requirements applicable to this operation.

### Identifying sources and scope

The legal/compliance team gathers official sources, customer and vendor contract clauses, and internal policies. Scope is defined by service-providing legal entity, markets, data processing roles, data types, transfer flows, and related systems. Unclear questions on validity or legal scope are routed to Legal for verification.

### Decomposing obligations

The team decomposes requirements into obligations for processing purpose management, access restriction, data protection at rest and in transit, vendor management, incident handling, and retention and deletion based on applicable grounds. Each obligation has an ID, source, clause, conditions, owner, and review date.

### Linking controls

| Illustrative obligation | Related control | Owner | Evidence to examine |
|---|---|---|---|
| Process data only for defined purposes | Processing activity inventory, purpose approval and change process | Data owner / Privacy | Processing records, approvals, and related notices |
| Restrict data access | Role-based provisioning, MFA, reviews, and revocation | System owner / IAM control owner | Entitlement matrix, tickets, logs, and review minutes |
| Protect data at rest and in transit | Encryption, key management, and transport configuration | Security control owner | Configurations, test results, and key management records |
| Manage processors | Due diligence, contract clauses, and vendor monitoring | Vendor manager | Due diligence, contracts, reports, and review minutes |
| Handle incidents | Triage, escalation, investigation, and notification under applicable conditions | Incident owner | Incident log, timeline, decisions, and notification records |
| Retention and deletion | Retention schedule, deletion process, and copy verification | Data owner / Records owner | Retention schedule, deletion logs, and vendor confirmations |

The controls and evidence in the table are illustrative examples for the organization to verify, not assertions that they satisfy a specific statute.

### Gap assessment

Through review, the team discovers that the deletion process does not specify how vendor-held copies are handled; entitlement lists omit certain support accounts; incident records do not link detection timestamps to notification decision timestamps. Gaps are linked to the risk register and assigned owners, action owners, and deadlines.

### Reporting and tracking

The compliance owner consolidates obligations and statuses; Legal confirms interpretation points; data owners and control owners confirm controls; the risk owner evaluates residual risk. Leadership reviews resources for the deletion process and access management integration. Mapping is updated once actions complete with verified evidence.

## 19. Practice scenario: changing customer and vendor requirements

A company provides data processing services to multiple customers. A new contract requires incident notification within a shorter timeframe than existing contracts and grants the customer the right to inspect certain service controls. Simultaneously, the infrastructure provider notifies of a change in processing location and subcontractor usage terms.

### Identifying sources and impact

The vendor manager logs the new contract and the provider's change notice. Legal verifies clauses, signing parties, effective dates, and order of precedence between the master agreement and addenda. Compliance identifies affected services, legal entities, data, and customers.

### Updating obligations

Obligations relating to incident notification, audit rights, processing location management, and subcontractors are created or updated. Each obligation includes triggering conditions, deadlines, owners, and source references.

### Analyzing controls and gaps

Current response procedures may not meet the new timeframe; the subcontractor catalog lacks a location-change approval step; the evidence repository lacks an appropriate package for customer audit rights. Gaps are assessed against risk levels and contractual terms.

### Actions and monitoring

The incident owner updates escalation procedures and runs drills; the vendor manager adds a subcontractor change notification step; the compliance owner prepares a shareable evidence package; Legal confirms contract wording and terms. Mapping explicitly records effective dates and completion deadlines. If requirements cannot yet be met, the organization must evaluate exceptions or negotiate clauses per authority, rather than assuming obligations are waived.

## 20. Common mistakes

**Listing only document titles.** A source list does not show obligations, controls, or evidence. Requirements must be decomposed and linked to actual operations.

**Treating everything in a standard as a legal obligation.** A standard may be voluntary or become binding through contract, regulation, or commitment. Record the basis creating the obligation.

**Assuming one source applies to every legal entity.** Scope may vary by location, activity, data type, and role. Record applicability bases for each entity.

**Interpreting clauses out of context.** Ignoring definitions, exceptions, or related clauses can distort obligations. Review the full context and escalate unclear points to Legal.

**Grouping multiple obligations into one generic row.** Owners and evidence become hard to identify, and gaps are masked. Decompose to a manageable level.

**Assuming having a control means being compliant.** A control may lack scope coverage, fail to operate, or lack evidence. Assess design, implementation, and operating effectiveness.

**Using one piece of evidence for all systems.** Evidence may cover only one environment or period. Verify scope, timeframe, and source.

**Not storing non-applicability rationales.** Blank conclusions or missing reasons cannot be defended. Record the confirming reviewer and re-review triggers.

**Using a crosswalk as proof of equivalence.** Two requirements with similar wording may still differ in conditions and scope. Compare each obligation before concluding.

**Failing to update when regulations or operations change.** Mapping quickly becomes obsolete without source owners and review triggers.

**Evaluating compliance rates without highlighting material exceptions.** A high percentage can mask an unfulfilled critical obligation. Separately report high risks, deadlines, and overdue actions.

**Letting internal audit own the mapping.** This can impair independence when audit assesses that same mapping. Ownership should belong to Legal, Compliance, and management units; audit evaluates independently.

## 21. Self-check questions

1. What is regulatory mapping and how does it differ from a list of regulatory documents?
2. Distinguish between legal obligations, contractual requirements, voluntary standards, and internal policies.
3. Which factors must be examined when determining whether a regulation applies to the organization?
4. Why must a clause be decomposed into smaller manageable obligations?
5. How can one obligation link to multiple controls? Give an example.
6. Distinguish between mapped, implemented, and verified operating effectiveness statuses.
7. List the types of gaps that can appear in regulatory mapping.
8. Why does a "not applicable" conclusion still require rationale and a confirming reviewer?
9. How does a crosswalk help, and why does it not prove two frameworks are fully equivalent?
10. When a regulation is amended, what data must be queried to assess impact?
11. What data fields should be included in a regulatory mapping matrix?
12. Describe how to map an incident notification obligation to processes, owners, and evidence.

## Conclusion

Regulatory mapping transforms legal, regulatory, contractual, standard, and policy sources into manageable obligations linked to controls, owners, and evidence. Reliable mapping requires verifying sources and versions, accurately determining applicability scope, decomposing obligations in context, assessing control design and effectiveness, and clearly recording gaps and risks. The matrix must support bidirectional traceability from sources to obligations, controls, and evidence; maintain history when regulations or operations change; and delineate responsibilities among Legal, Compliance, risk owners, control owners, and action owners. When updated regularly and reported by materiality, regulatory mapping enables the organization to prioritize remediation, allocate resources effectively, and account for compliance posture with verifiable evidence.
