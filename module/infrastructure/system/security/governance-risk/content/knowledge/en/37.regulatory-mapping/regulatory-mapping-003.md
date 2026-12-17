# Control crosswalk

## 1. What is a control crosswalk?

A **control crosswalk** is a structured method for establishing and maintaining relationships between requirements from regulations, standards, contracts, or policies and the control objectives and controls applied by the organization. A crosswalk helps identify which requirement is fulfilled by which control, which part the control covers, where evidence resides, and which gaps remain to be addressed.

In information security governance, an organization often has to satisfy multiple requirement sources simultaneously. Requirements may use different wording while pointing to similar objectives, such as access rights management, data protection, event logging, vendor management, or incident response. If each requirement source is managed independently, the organization easily creates duplicate control tables, misses obligations, or produces inconsistent evidence.

A control crosswalk creates a linkage layer enabling the organization to see:

- Which specific requirements apply to which organizational entities, services, systems, or data types.
- Which control objectives must be achieved to fulfill the requirements.
- Which internal controls are designed or operated to achieve those objectives.
- Whether controls cover the requirement fully or only partially.
- What evidence supports the conclusion and who is responsible for providing it.
- Which requirements remain unfulfilled, unverified, or require a treatment decision.

For example, an access management requirement may be supported by an access control policy, provisioning and revocation processes, MFA, periodic access reviews, and privileged activity monitoring. A single control like MFA may also support multiple requirements across authentication, account protection, and remote access.

In the **SECURITY_GOVERNANCE_RISK** module, a control crosswalk connects regulatory mapping with the risk register, control library, treatment plans, and evidence records. It helps leadership understand obligation scope, owners, and fulfillment status to make informed decisions.

## 2. Distinguishing requirement source, requirement, and control

When building a crosswalk, distinguish three information layers:

| Layer | Meaning | Example |
|---|---|---|
| Source | The document or agreement generating the requirement | Applicable regulation, standard, customer contract, internal policy |
| Requirement | Specific obligation or outcome extracted from the source | Access rights must be restricted to job needs and reviewed upon role changes |
| Control | Concrete activity the organization designs and operates to achieve the requirement | System owner approves access; IAM provisions role-based access; access is reviewed periodically |

A standard title or clause number should not be treated as a control. Requirement sources must be decomposed into assessable requirements. Afterward, the organization determines appropriate control objectives and controls.

For example, the phrase "protect sensitive information" is too broad for direct crosswalking. More specific requirements are needed: data is classified, access rights are restricted, data is protected in transit or at rest, access activities are logged, and incidents are handled per procedure. Each requirement can link to one or more controls.

## 3. A crosswalk does not equal compliance certification

A crosswalk shows relationships between requirements and controls; it does not by itself prove the organization has met the requirements. Linking a control to a clause does not mean the control is deployed, operating effectively, or covering the full scope.

Distinguish between:

- **Mapped:** a relationship between requirement and control has been identified.
- **Designed:** the control is designed with an appropriate objective and scope.
- **Implemented:** the control has been deployed within the defined scope.
- **Operating:** the control is actively operating per procedure and frequency.
- **Effective:** appropriate evidence shows the control achieves its objective under real-world conditions.
- **Compliant:** the organization has fully assessed applicable requirements and has grounds to conclude fulfillment against defined criteria, scope, and assessment period.

A control may be mapped yet not implemented. An implemented control may lack operating evidence. A well-operating control may still satisfy only part of a requirement if the clause demands additional activities or scope.

Therefore, a crosswalk is a traceability and analysis tool. Compliance conclusions must rest on assessments of applicability scope, criteria, control status, evidence, and related obligations. Mapping does not replace legal counsel or decisions by competent authorities.

## 4. Relationship types in a control crosswalk

Relationships between requirements and controls are usually many-to-many:

- One requirement may need multiple controls to address different components.
- One control may support multiple requirements from different sources.
- One requirement may be only partially met by existing controls.
- One control may be relevant yet insufficient to fulfill an entire obligation.
- One requirement may require coordinated processes, technologies, contracts, and evidence.

For example, an employee and vendor access management requirement may link to:

1. Identity and access management policy.
2. Provisioning, modification, and revocation processes.
3. MFA for remote and privileged access.
4. Periodic access reviews and reviews upon role changes.
5. Access activity monitoring and logging.

Conversely, an access revocation process can support requirements from internal policies, customer contracts, and data protection regulations. The crosswalk must explicitly record each relationship rather than copying the same description across disconnected spreadsheets.

### 4.1. Mapping relationship types

| Relationship | Meaning | When used |
|---|---|---|
| Direct mapping | Control directly addresses the core content of the requirement | Control performs the exact required activity |
| Supporting mapping | Control supports part of an objective or enables the requirement to be met | An auxiliary process, log, or monitoring mechanism |
| Partial coverage | Control covers only part of the scope or requirement components | Not yet applied to all systems, users, or data types |
| Inherited mapping | Control is provided by a shared platform, service, or vendor | Cloud service, data center, or centralized identity platform |
| Not mapped | No suitable control identified yet | New or unanalyzed requirement |
| Not applicable | Rationale shows the requirement does not apply within the defined scope | Organization does not perform activities covered by the clause |

The labels above are examples. Organizations must define meanings and usage rules in their internal methodology. Do not use "Not applicable" merely because evidence is missing or no control has been found yet.

### 4.2. Control-to-control mapping

Besides requirement-to-control relationships, organizations can build a **control-to-control crosswalk** to compare frameworks, standards, or control catalogs against one another. For example, an internal access review control can be linked to multiple control references across different frameworks.

Mapping between two frameworks only shows similarity in topic or objective. Content, scope, frequency, subjects, and evidence may differ. Do not claim two controls are fully equivalent without analyzing each component.

## 5. Identifying requirement sources and applicability scope

Before building a crosswalk, the organization needs to determine which sources are relevant and why. Sources may include:

- Legal regulations and regulatory authority requirements where the organization operates.
- Obligations under licenses, business conditions, or industry mandates.
- Customer contracts, data processing agreements, and service commitments.
- Standards or frameworks that the organization voluntarily adopts or commits to achieving.
- Internal policies, procedures, and standards.
- Requirements from parent companies, partners, or third-party assurance programs.

Not all sources carry the same nature. A mandatory regulation, a contract clause, and a voluntary framework differ in basis of applicability and consequences. The crosswalk must record source type, applicability basis, and confirming owner.

### 5.1. Questions to determine applicability

For each requirement source, examine:

1. Which legal entity or unit is in scope?
2. Which countries, regions, or industries does the organization operate in that are relevant?
3. What products, services, or data processing does the organization perform?
4. Is the organization's role data controller, processor, vendor, or customer?
5. Which data types, systems, and subjects are referenced?
6. Has the obligation's triggering condition occurred?
7. From what date is the obligation effective, and does it change by version?
8. Are there exceptions, thresholds, or applicability conditions requiring verification?

Applicability conclusions should have documented rationale and appropriate confirmers, typically including Legal, Compliance, Risk Governance, and business owners. Do not infer that a regulation applies solely from industry name or office location.

### 5.2. Distinguishing not applicable from undetermined

| Status | Meaning | Handling |
|---|---|---|
| Applicable | Basis establishes the requirement applies | Bring into mapping and assessment scope |
| Not applicable | Basis establishes applicability conditions are not met | Record rationale, evidence, and confirmer |
| Pending determination | Insufficient information to conclude | Assign verifier and target determination date |
| Partially applicable | Only part of legal entities, services, data, or activities are in scope | Specify applicable and non-applicable portions |

Pending determination must not be treated as Not applicable. If unclear, keep the requirement on the pending list and track until concluded.

## 6. Decomposing requirements into crosswalkable units

A single clause may contain multiple obligations. Mapping an entire clause to a single control risks omitting critical components.

For example, a composite requirement might include:

- Identifying user identities.
- Approving access based on business need.
- Granting least privilege.
- Conducting periodic access reviews.
- Revoking access upon termination or role change.
- Retaining evidence and handling exceptions.

Decompose into separate requirement statements, each assessable and linkable to specific controls. Retain references to the original clause so context is preserved.

### 6.1. Writing clear requirement statements

A good requirement statement typically specifies:

- The subject or entity bound by the requirement.
- The action or outcome to be achieved.
- Scope of systems, data, or activities.
- Frequency, timing, or triggering conditions if any.
- Outcomes or evidence to maintain.
- Exact reference to the original source.

Example lacking clarity: "Manage access rights."

Decomposed example: "The organization must approve access rights to systems processing customer data based on role and business need prior to provisioning; access modifications must be approved; rights no longer needed must be revoked per procedure."

Do not add obligations not required by the source. When interpreting for mapping, preserve the original text's meaning and distinguish extracted content from internal guidance.

## 7. Building a control library as the crosswalking baseline

A control library is the organization's standardized catalog of controls. It enables multiple teams to share definitions and avoid duplicate records for the same activity.

Each control should include:

| Field | Content |
|---|---|
| Control ID | Stable identifier |
| Control title | Concise control name |
| Control objective | Objective of the control |
| Control description | Activity, performer, scope, and frequency |
| Control type | Administrative, technical, or physical |
| Control function | Preventive, detective, corrective, or recovery |
| Control owner | Accountable person or role |
| Scope | Covered systems, data, units, and environments |
| Frequency | Continuous, event-driven, or periodic |
| Implementation status | Planned, implemented, operating, or retired by convention |
| Evidence source | Logs, reports, tickets, minutes, or test results |
| Dependencies | Dependent systems, processes, or vendors |
| Review date | Date for reviewing description and effectiveness |

Control IDs must remain stable even if display names change. If a control is replaced or retired, retain version history and effective dates so prior-period mappings remain traceable.

### 7.1. Verifiable control descriptions

A useful structure is:

> **[Role]** performs **[activity]** for **[scope]** at **[frequency/condition]** using **[tool/process]**; **[reviewing role]** checks results, exceptions are handled per **[process]**, and evidence is stored at **[source]**.

Example: "The identity administration team reviews privileged access on production systems monthly, reconciling against HR rosters and job requirements; system owners approve retained access; invalid rights are revoked and review reports are stored in the access management system."

Such a description enables assessing scope, frequency, accountability, and evidence. A line like "ensure secure access rights" is insufficient to identify the actual control activity.

## 8. Designing the control crosswalk structure

A crosswalk may be stored in spreadsheets, a GRC system, or a database. Regardless of tool, separate sources, requirements, controls, and mapping links to support many-to-many relationships.

### 8.1. Core entities

| Entity | Role | Example ID |
|---|---|---|
| Source | Original document or agreement | SRC-PRIV-01 |
| Requirement | Decomposed obligation | REQ-ACCESS-03 |
| Control | Internal control | CTL-IAM-02 |
| Mapping link | Relationship between requirement and control | MAP-REQ-CTL-008 |
| Evidence | Evidence supporting assessment | EVD-IAM-2026-Q4-01 |
| Assessment | Coverage and effectiveness assessment result | ASM-MAP-2026-01 |
| Gap/action | Gap and remediation action | GAP-REG-004 |

### 8.2. Fields of a mapping link

Each requirement-control link should record:

- Requirement ID and Control ID.
- Relationship type: direct, supporting, partial, inherited, or standardized type.
- Objective and portion of content addressed.
- Coverage scope: legal entities, services, systems, data, users, and environments.
- Coverage level and rationale.
- Control design, implementation, and operating status.
- Evidence references and assessment period.
- Limitations, exceptions, and assumptions.
- Confirmer, assessment date, and change history.

### 8.3. Avoid collapsing status into a single label

A single field "compliant = yes" rarely gives enough information. Separate at least:

1. Requirement applicability.
2. Mapping status between requirement and control.
3. Control coverage of the requirement.
4. Design effectiveness.
5. Implementation status.
6. Operating effectiveness.
7. Evidence status and assessment conclusion.

Separating statuses highlights cases where a link is mapped yet the control is unimplemented, implemented yet untested, or operating well yet covering only part of the obligation.

## 9. Assessing coverage and fulfillment level

Coverage indicates how much of a requirement a control addresses within the defined scope. The following qualitative scale can be used:

| Level | Label | Meaning |
|---|---|---|
| 0 | None | No suitable control exists or none identified |
| 1 | Partial | Control addresses only some components or part of the scope |
| 2 | Substantial | Most of the requirement is supported, but gaps remain to address |
| 3 | Full | Applicable components and scope are covered per defined criteria |
| N/A | Not applicable | Requirement does not apply, with rationale and confirmer |
| TBD | To be determined | Insufficient information to assess |

This scale is an example only. "Full" does not automatically mean "Compliant"; operating status, effectiveness, and evidence must still be verified. Organizations must also define how to evaluate a requirement containing multiple components.

### 9.1. Component-level coverage

Suppose a requirement mandates approved access provisioning, periodic reviews, and revocation on role change. The control library currently has:

- An approved access provisioning process.
- Quarterly access reviews.
- An employee offboarding process, not yet covering vendors.

The requirement is not fully covered because revocation applies to only one group. The crosswalk must record Partial coverage, specify the missing piece as vendor access, and open a gap for remediation.

### 9.2. Scope-level coverage

A control may meet a requirement for production systems while not yet applying to development, service accounts, or cloud environments. Verify actual scope rather than inferring from the control's name.

### 9.3. Avoid mechanical coverage scoring

If using a 0–3 score, define what each level means. Do not average requirement scores to conclude overall compliance if obligations carry different materiality or mandatory conditions. An unmet critical requirement cannot be masked by many completed low-materiality requirements.

## 10. Verifying evidence for mapping

Each significant link needs appropriate evidence supporting its conclusion. Evidence may include:

- Approved policies, procedures, and configuration standards.
- Inventories of assets, data, accounts, and vendors.
- System configurations, coverage reports, and logs.
- Access tickets, change approvals, and review minutes.
- Test results, exercises, independent assessments, and finding remediation.
- Contracts, vendor assurance reports, and service monitoring records.
- Training records, accountability acknowledgments, and awareness assessment results.

Evidence needs source, timestamp, scope, confirmer, and traceability. A policy document proves a requirement was stipulated, not that the procedure was executed. A configuration report proves state at collection time, yet may not prove continuous operation across the entire period.

### 10.1. Evidence quality checks

Evaluate evidence with these questions:

1. Does it relate directly to the requirement and control?
2. Does it cover the right systems, legal entities, data, and period?
3. Is the source trustworthy and protected against unauthorized modification?
4. Is the evidence complete, current, and traceable?
5. Is there an accountable person confirming it?
6. Are there unreflected exceptions or gaps?

If evidence is missing, status should be unverified or pending supplementation. Lack of evidence must not be treated as proof that the control does not exist; equally, it must not be treated as proof that the control operates well.

## 11. Identifying and managing compliance gaps

A compliance gap is the distance between an applicable requirement and actual control status or evidence. Gaps can occur at multiple layers:

| Gap type | Example | Remediation direction |
|---|---|---|
| Applicability gap | Not yet determined whether an obligation applies to a new service | Verify scope with Legal/Compliance and service owner |
| Requirement gap | Clause not yet decomposed into assessable obligations | Clarify requirement statement and source reference |
| Mapping gap | Requirement not yet linked to suitable controls | Analyze objective and create mapping link |
| Design gap | Existing control does not fully address requirement content | Redesign or add control |
| Implementation gap | Control is designed but not deployed | Create treatment action and deployment plan |
| Operating gap | Control is deployed but not executed properly or consistently | Fix process, accountability, and monitoring |
| Evidence gap | Insufficient evidence yet to verify | Identify source, owner, and evidence retention method |
| Scope gap | Certain systems, units, or data types are uncovered | Expand scope and re-assess |

Each gap needs an ID, related requirement, related control, severity, impact, owner, action, due date, and closure criteria. If a gap creates risk exceeding appetite or involves a time-bound obligation, escalate per governance procedures.

## 12. Process for building a control crosswalk

### Step 1. Define objective and scope

State why the crosswalk is needed: assessing a regulatory source, preparing for an audit, customer assessments, managing multiple frameworks, or tracking a compliance program. Define legal entities, services, systems, data, units, and assessment period.

### Step 2. Build the requirement source catalog

Record source, document type, version, effective date, owner, applicability basis, and applicability determination status. Use controlled source documents and preserve exact references.

### Step 3. Determine applicability

Analyze applicability conditions by activity, legal entity, region, data, and contractual relationship. Record rationale and confirmer. Place unclear items on a pending determination list.

### Step 4. Decompose requirements

Extract clauses and split them into assessable requirement statements. Preserve references to original clauses without losing conditions, exceptions, or deadlines.

### Step 5. Standardize the control library

Review existing internal controls, remove duplicate descriptions, and standardize IDs, objectives, scope, owners, frequency, and evidence. Distinguish current controls from planned controls.

### Step 6. Create mapping links

Link each requirement to appropriate controls. Record relationship type, objective, coverage scope, limitations, and rationale. If no control exists, mark unmapped and open a gap.

### Step 7. Assess coverage and statuses

Assess coverage per component and scope. Separately inspect design, implementation, operation, and evidence. Do not replace these statuses with one single label.

### Step 8. Confirm with owners

Requirement owners, control owners, Legal, Compliance, and business owners confirm their respective areas of responsibility. Record disagreements, assumptions, and missing information.

### Step 9. Establish gaps and treatment plans

Prioritize gaps by obligation, risk level, deadline, impact, and feasibility. Assign owners, resources, deadlines, and acceptance criteria. Consider interim measures if needed.

### Step 10. Approve and maintain

Approve scope, mapping results, exceptions, and treatment plans per authority. Schedule reviews and update triggers when requirement sources, controls, services, or scope change.

```mermaid
flowchart TD
    A[Define objective and scope] --> B[Build requirement source catalog]
    B --> C[Determine applicability]
    C --> D[Decompose requirements]
    D --> E[Standardize control library]
    E --> F[Create mapping links]
    F --> G[Assess coverage and evidence]
    G --> H[Confirm with owners]
    H --> I[Establish gaps and treatment plans]
    I --> J[Approve and maintain]
```

## 13. Practical example: crosswalking access management requirements

### 13.1. Context

An online service enterprise processes customer data and uses vendors for infrastructure support. The organization has internal requirement sources, customer contracts, and a selected reference information security framework. These sources all address identity and access management, though wording and scope are not identical.

To illustrate the methodology, the requirements below are written generically without citing specific laws or standards. In actual application, compare against effective texts and confirmed applicability scope.

### 13.2. Decomposed requirements

| Requirement ID | Hypothetical source | Requirement statement |
|---|---|---|
| REQ-ACC-01 | Internal policy | Access rights must be approved by role and business need before provisioning |
| REQ-ACC-02 | Customer contract | Access to customer data must be restricted to authorized individuals |
| REQ-ACC-03 | Reference framework | Privileged accounts must be properly managed and monitored |
| REQ-ACC-04 | Internal policy | Access rights must be reviewed periodically and upon role change or termination |
| REQ-ACC-05 | Customer contract | Vendor access must be controlled and traceable |

### 13.3. Control library

| Control ID | Control | Owner | Function |
|---|---|---|---|
| CTL-IAM-01 | Role-based provisioning after owner approval | IAM team | Preventive |
| CTL-IAM-02 | Periodic access reviews and reviews upon personnel changes | System owners | Preventive/corrective |
| CTL-PAM-03 | Privileged account management, MFA, and just-in-time access | PAM team | Preventive |
| CTL-LOG-04 | Logging and alerting of privileged access activities | InfoSec monitoring team | Detective |
| CTL-TP-05 | Approval, restriction, and revocation of vendor access | Vendor management and IAM | Preventive/corrective |

### 13.4. Illustrative crosswalk table

| Requirement | Linked control | Relationship | Initial coverage | Notes |
|---|---|---|---|---|
| REQ-ACC-01 | CTL-IAM-01 | Direct | Substantial | Not yet confirmed whether all applications use the centralized process |
| REQ-ACC-02 | CTL-IAM-01, CTL-IAM-02 | Direct/Supporting | Partial | Need to verify data export privileges and service accounts |
| REQ-ACC-03 | CTL-PAM-03, CTL-LOG-04 | Direct/Supporting | Partial | Some emergency accounts are not yet in the PAM inventory |
| REQ-ACC-04 | CTL-IAM-02 | Direct | Partial | Missing review evidence across all in-scope systems for the period |
| REQ-ACC-05 | CTL-TP-05, CTL-LOG-04 | Direct/Supporting | Partial | Logs from some support sessions are not centrally forwarded |

This table shows one control can link to multiple requirements and one requirement may need multiple controls. Coverage is recorded as Partial or Substantial to reflect gaps needing verification; compliance must not be concluded merely from having links.

### 13.5. Gaps and actions

Illustrative gaps:

1. Privileged account inventory does not yet include emergency accounts.
2. Some applications are not yet enrolled in the centralized access review process.
3. Logs from some vendor support sessions are not forwarded to the monitoring system.
4. Complete evidence is missing for the most recent access review period.

Actions may include expanding the PAM inventory, onboarding applications, standardizing logging, reviewing access within scope, and sampling checks. Each gap requires an owner, deadline, closure criteria, and evidence. The risk owner assesses interim residual risk; if exceeding appetite, interim measures and appropriate approvals are required.

## 14. Mapping across multiple frameworks and avoiding control duplication

An organization may need to crosswalk multiple requirement sources. Instead of building a separate control set per source, maintain one internal control library and link multiple requirements to the same control when content genuinely aligns.

Benefits of this approach:

- Reduces duplicate control descriptions.
- Shares evidence when scope and assessment period are compatible.
- Identifies when one control change impacts multiple requirements.
- Consolidates gaps and prioritizes investment around shared objectives.
- Maintains history and accountability in one authoritative data source.

However, do not force differing requirements into the same control merely to reduce counts. A requirement may demand its own deadline, scope, approval, or evidence. Add separate controls or mapping links if existing controls do not fully satisfy it.

### 14.1. When can evidence be reused?

Evidence may be reused if:

- Same systems, legal entities, data, and scope.
- Same assessment period or suitable evidence timestamp.
- Evidence directly addresses the exact content of each requirement.
- Source, integrity, and confirmer are trustworthy.
- No separate requirements exist regarding format or retention duration.

For example, an access review report may support multiple access-management requirements if the report covers the right subjects and period. However, a report covering only employees cannot prove vendor access was reviewed.

## 15. Managing versions, deadlines, and requirement source changes

Regulatory mapping is not a one-time activity left static. Requirement sources can be amended, replaced, expired, or phased in. Controls and business scope also change.

For each source, store:

- Source name and type.
- Issuing authority or issuer.
- Number, version, or issue date if applicable.
- Effective date and expiration date if determinable.
- Scope of legal entities, services, activities, or data.
- Tracking owner and official reference source.
- Most recent verification date and change history.

When a source changes, identify which requirements are affected, which mapping links need review, which controls need modification, and which gaps arise. Do not overwrite old content without retaining versions, because the organization needs to explain its assessment basis for each period.

### 15.1. Review trigger events

- New instruments, amendments, replacements, or new guidance from an authoritative source.
- Organization launching new services, markets, or legal entities.
- Changes in data processing roles or contractual relationships.
- Major changes in architecture, vendors, or data flows.
- Controls redesigned, suspended, or retired.
- Audits, independent assessments, or incidents revealing gaps.
- Changes in applicability conclusions or obligation interpretations.

## 16. Roles and responsibilities

- **Legal/Compliance owner:** identifies sources, applicability conditions, obligation interpretations within specialist scope, and notifies of changes.
- **Regulatory mapping owner:** maintains methodology, data structure, versions, and crosswalk consistency.
- **Requirement owner:** confirms interpretation and scope of requirements within their domain.
- **Risk owner:** reviews risks arising from gaps, decides treatment within authority, and monitors residual risk.
- **Control owner:** confirms control description, scope, operating status, and evidence.
- **Business/data owner:** provides information on services, data, processes, and impacts.
- **Information security team:** advises on controls, architecture, threats, and technical evidence.
- **Internal audit or independent assurance function:** independently evaluates methodology, processes, and evidence per assigned scope.
- **Competent leadership:** approves resources, risk acceptances, and gap treatment decisions above thresholds.

Do not assign full mapping accountability to a compliance team if that team lacks sufficient knowledge of systems and control operations. Mapping requires confirmation from both those who understand requirement sources and those who own controls.

## 17. Control crosswalk data model example

The YAML example below illustrates separating sources, requirements, controls, and mapping links. Values are hypothetical data for learning purposes, not conclusions regarding any specific regulation.

```yaml
sources:
  - source_id: SRC-INT-ACCESS-01
    title: Internal Access Management Policy
    source_type: Internal policy
    version: 2.0
    effective_date: 2026-01-01
    applicability_status: Applicable
    owner: Risk Governance Department

requirements:
  - requirement_id: REQ-ACC-01
    source_id: SRC-INT-ACCESS-01
    reference: Section 4.2
    statement: >-
      Access rights must be approved by role and business need before
      provisioning; access no longer needed must be revoked.
    applicability: Applicable
    requirement_owner: IAM Process Owner

controls:
  - control_id: CTL-IAM-01
    title: Role-based provisioning after approval
    objective: Grant appropriate access only to approved identities
    description: >-
      The IAM team provisions access after receiving system owner approval;
      requests and provisioning results are stored in the access management system.
    control_owner: IAM Team
    function: Preventive
    implementation_status: Operating
    scope:
      - In-scope production systems
    evidence_sources:
      - Provisioning tickets
      - Access change logs
      - Role matrix

mapping_links:
  - mapping_id: MAP-001
    requirement_id: REQ-ACC-01
    control_id: CTL-IAM-01
    relationship: Direct
    coverage: Partial
    coverage_rationale: >-
      Provisioning process exists, but revocation scope for vendor accounts
      and service accounts requires verification.
    design_assessment: Adequate
    implementation_status: Operating
    operating_effectiveness: Pending assessment
    evidence_refs:
      - EVD-IAM-REQUEST-2026-Q4
      - EVD-IAM-CHANGELOG-2026-Q4
    limitations:
      - Evidence missing for all service accounts
    assessed_by: Requirement owner and control owner
    assessed_date: 2026-12-03

gaps:
  - gap_id: GAP-ACC-01
    requirement_id: REQ-ACC-01
    mapping_id: MAP-001
    description: Access revocation for service accounts not yet fully verified
    owner: Application Owner
    action: Inventory and review service account access rights
    due_date: 2027-01-31
    status: Planned

review:
  next_review_date: 2027-03-31
  triggers:
    - Policy changes
    - Addition of production systems
    - Control owner changes
    - Related audit findings or incidents
```

In real implementations, use unique identifiers, traceable evidence references, and standardized status lists. Dates, versions, and conclusions in the example illustrate structure only. Do not copy them as compliance conclusions unless verified.

## 18. Reporting crosswalk results

Leadership reporting should reflect both mapping completeness and control quality. Metrics to track include:

- Total sources and requirements in scope.
- Number of Applicable, Not applicable, and Pending determination requirements.
- Number of requirements lacking mapping links.
- Number of requirements with None, Partial, Substantial, and Full coverage.
- Number of controls lacking owners or undefined scope.
- Number of mapping links lacking evidence or overdue for assessment.
- Number of control gaps by severity and deadline.
- Number of gaps involving time-bound obligations or risks exceeding appetite.
- Number of mappings impacted by source or control changes.

When presenting percentages, state the denominator and criteria. For example, "95% of requirements mapped" does not mean 95% of requirements are met. Separately report mapping status, coverage, implementation, operating effectiveness, and evidence status.

### 18.1. Summary table example

| Metric | Illustrative value | Interpretation |
|---|---:|---|
| Requirements in scope | 120 | Total after applicability determination |
| With mapping link | 105 | Has at least one related control |
| Full coverage | 62 | Requires continued verification of effectiveness and evidence |
| Partial/Substantial coverage | 43 | Portions of content or scope still missing |
| Unmapped | 15 | Needs analysis for suitable controls |
| Open gaps | 28 | Multiple gaps may relate to one requirement |
| Mappings lacking evidence | 19 | Insufficient basis for conclusion |

These numbers illustrate presentation only. Do not sum groups if they use different counting units; one requirement may have multiple mapping links and one gap may impact multiple requirements.

## 19. Common mistakes when building a control crosswalk

| Mistake | Consequence | Improvement |
|---|---|---|
| Mapping by clause title without decomposing | Obligation components missed | Create assessable requirement statements and retain source references |
| Treating mapped as compliant | Creates false sense of fulfillment | Separately assess coverage, implementation, operation, and evidence |
| Treating frameworks and regulations as equal | Confuses nature and applicability basis | Explicitly record source type, obligation, and applicability basis |
| Using Not applicable when unclear | Masks undetermined obligations | Use Pending determination and assign a verifier |
| Forcing one control to cover an entire requirement | Overlooks missing scope or activities | Assess coverage per component |
| Duplicating controls per framework | Increases burden and creates conflicting descriptions | Maintain a standard control library and many-to-many mapping links |
| Reusing evidence across different scopes | Evidence does not support conclusion | Verify legal entity, system, period, and subjects |
| Not saving source versions | Cannot explain prior-period mapping basis | Manage version, effective date, and change history |
| Reporting only mapping percentages | Leadership misses actual gaps | Also report coverage, effectiveness, evidence, and gaps |
| No owner for requirements or controls | Mapping is not confirmed or updated | Assign requirement owners and control owners |
| Mechanically averaging coverage scores | Critical obligations are masked | Apply prioritization rules and escalate by severity |

## 20. Practice exercise

An e-commerce platform company has internal requirement sources, enterprise customer contracts, and requirements from an information security framework to which it has committed. All sources address customer data protection, access management, and access activity logging.

Upon review, the company has MFA for employees, a ticket-based provisioning process, and a SIEM system. However, service accounts lack a complete inventory; some vendors access via shared accounts; logs from one application are not sent to the SIEM; and access review minutes cover only full-time employees.

Perform the following tasks:

1. Identify the sources and distinguish source types and applicability bases.
2. Decompose at least four assessable requirement statements.
3. Build a control library with IDs, objectives, owners, scope, and evidence.
4. Build a requirement-to-control mapping table, specifying direct or supporting.
5. Assess coverage per requirement and state the rationale.
6. Identify at least four compliance gaps.
7. Propose owners, actions, due dates, and closure criteria for each gap.
8. State how to verify applicability, evidence, and fulfillment status prior to reporting.

**Analysis hints:** Do not treat the three requirement sources as having identical binding nature. Determine which contract clauses and framework commitments genuinely apply to which services, legal entities, and assessment periods. Requirements may include pre-provisioning access approval, privileged account protection, machine identity management, access activity logging, and access reviews upon role changes. MFA and tickets help, yet do not cover shared or service accounts. The SIEM cannot support detection for an application not sending logs. Gaps should cover service account inventory, individual vendor identities, log integration, and expanding access review scope. Once actions complete, verify actual scope, logs, configurations, and review records; conclude fulfillment only when evidence matches each requirement.

## 21. Pre-approval checklist for a crosswalk

- [ ] Objective, legal entities, services, systems, and assessment period are defined.
- [ ] Requirement sources include version, effective date, and owner.
- [ ] Applicability is determined with rationale and confirmer.
- [ ] Requirements are decomposed, preserving references to original clauses.
- [ ] Control library has stable IDs and verifiable descriptions.
- [ ] Mapping links state purpose, relationship type, and scope.
- [ ] Coverage is evaluated by component and covered subjects.
- [ ] Design, implementation, operation, and evidence are separated.
- [ ] Evidence includes source, timestamp, scope, and confirmer.
- [ ] Gaps have severity, owner, action, deadline, and closure criteria.
- [ ] Not applicable conclusions are substantiated, not used in place of Pending.
- [ ] Versions, change history, and review dates are stored.
- [ ] Reporting does not equate mapping rate with compliance rate.
- [ ] Requirement owners, control owners, and approvers have confirmed.

## 22. Conclusion

A control crosswalk creates structured links among requirement sources, requirements, control objectives, controls, and evidence. For reliable mapping, an organization must accurately determine applicability, decompose requirements, maintain a standardized control library, specify relationship types, and evaluate coverage against actual scope. Mapping status must be separated from design, implementation, operating effectiveness, and compliance conclusions. When gaps are assigned owners, actions, and verification criteria, the crosswalk becomes a tool for managing obligations, reducing duplication, prioritizing improvements, and accounting to leadership, customers, or auditors.
