# Risk ID and Classification

A **Risk ID** (risk identifier) is a unique code used to identify and retrieve a risk record throughout its management lifecycle. **Risk classification** is the systematic organization of records into groups and attributes agreed upon by the organization to support analysis, aggregation, prioritization, and reporting.

In the **SECURITY_GOVERNANCE_RISK** module, Risk IDs and taxonomy connect risks to assets, processes, obligations, controls, owners, and treatment plans. A stable identifier ensures all parties are referring to the same risk across multiple assessments; a clear taxonomy helps leadership identify where risks concentrate, which causes recur, and which control domains require improvement.

Identification and classification serve two distinct purposes. The Risk ID answers “Which risk record is this?” The taxonomy answers “Which category does this risk belong to, and what are its characteristics?” An identifier does not replace the scenario description, assessment, or treatment decision; classification labels likewise do not replace root-cause and consequence analysis.

## 1. Why Do We Need Risk IDs and a Taxonomy?

As the number of risks grows, managing them via free-form titles or disconnected spreadsheets easily leads to duplication, poor traceability, and inconsistent reporting. The same risk may be recorded under multiple names; a risk may change owners or ratings without anyone knowing whether it is an existing record or a brand-new risk.

Risk IDs and taxonomy support:

- Uniquely identifying each risk record and avoiding confusion between records.
- Tracking changes, assessments, approvals, and actions over time.
- Linking risks to assets, processes, obligations, controls, incidents, and findings.
- Detecting duplicate risks or risks sharing a common cause.
- Aggregating risks by domain, source, impact type, or organizational unit.
- Comparing trends across periods independently of naming variations.
- Supporting reporting for risk owners, leadership, and oversight functions.
- Identifying where to prioritize resources and strengthen controls.

A well-managed Risk ID should remain stable even if the risk title, owner, severity level, classification group, or status changes. If a new ID is generated on every reassessment, the organization loses history and cannot tell whether a risk decreased, increased, or was simply re-logged differently.

## 2. Distinguishing Risks from Incidents, Issues, Findings, and Controls

Before assigning an ID, determine what object is being recorded. Related governance objects should not share the same ID sequence or type.

| Object | Meaning | Example ID |
|---|---|---|
| Risk | Uncertain scenario that could affect objectives | **RSK-001245** |
| Incident | Event that has occurred and requires handling | **INC-000872** |
| Issue / problem | Existing problem or weakness requiring remediation | **ISS-000311** |
| Audit finding | Finding from an assessment or audit activity | **FND-000094** |
| Control | Control measure designed or operated | **CTL-000208** |
| Asset | Managed asset | **AST-000571** |
| Treatment action | Action within a risk treatment plan | **ACT-000456** |

For example, a ransomware attack that disrupted a system is an incident. The future possibility of a critical system being encrypted or losing recoverability is a risk. An unpatched server is an issue or weakness. Backup and recovery procedures are a control. A backup testing plan is a treatment action if established to address a specific risk.

One incident may trigger or alter multiple risk records. One risk may relate to multiple incidents at different times. Linking objects via separate references preserves relationships without conflating statuses and accountabilities.

## 3. Principles for Designing a Risk ID

A sound identifier should meet the following principles:

1. **Unique:** no two current or historical records share the same ID within the management scope.
2. **Stable:** the ID does not change when the title, owner, risk level, or classification changes.
3. **Non-reusable:** IDs of closed or archived records are never reassigned to new risks.
4. **Readable and communicable:** users can cite the ID in reports, meetings, and connected systems.
5. **Free of volatile meaning:** avoid encoding risk severity, status, or owner into the ID.
6. **Extensible:** the format supports growing record volumes and system integration.
7. **Free of sensitive data:** do not embed personal names, customer names, addresses, or confidential details in the ID.
8. **Governed:** clearly define who creates IDs, who validates them, how collisions are handled, and how history is retained.

The identifier should be a reference key, not a container for all risk attributes. Attributes like high/low severity, department, assessment year, or risk type can change and belong in dedicated data fields.

## 4. Choosing an Appropriate ID Structure

Organizations can choose simple sequential IDs or prefixed IDs. For example:

~~~text
RSK-000001
RSK-000002
RSK-000003
~~~

Here `RSK` denotes a risk record and the numeric part is a unique sequence number. This structure is readable, independent of taxonomy, and sustainable long term.

Some organizations use scoped IDs:

~~~text
SEC-RSK-000123
ORG-RSK-001245
~~~

Prefixes should reflect scope or record type only if that convention is stable. Avoid putting volatile classification groups in the ID—such as `CYBER-HIGH-2026-001`—because the risk may be reclassified, its severity may change, and the record still needs to keep the same ID.

| Structure | Pros | Cons |
|---|---|---|
| RSK-000123 | Simple, stable, easy to use | Requires looking up the record to see contents |
| ORG-RSK-000123 | Useful across multiple units or systems | Requires uniform prefix governance |
| UUID or GUID | Very low collision probability, integration-friendly | Hard to read and discuss verbally |
| Group + number composite | Convenient when groups are stable | Prone to obsolescence when taxonomy or structure changes |

For organizations spanning multiple systems, a unique technical ID can be used in the backend alongside a short display ID for users. Both IDs must be stably mapped rather than creating two independent identities for the same record.

## 5. Information That Should Not Be Embedded in a Risk ID

Avoid embedding mutable attributes in the identifier:

- **Severity level:** HIGH, MEDIUM, LOW can change after assessment or treatment.
- **Status:** OPEN, CLOSED, ACCEPTED change over the lifecycle.
- **Owner:** personnel may change roles or hand over duties.
- **Unit:** organizational structures may be reorganized.
- **Assessment year:** a single risk can persist across multiple years.
- **Taxonomy group:** classification may be adjusted as understanding evolves.
- **Asset name:** a scenario may span multiple assets or assets may be replaced.

For example, an ID like `RSK-HIGH-IT-2026-004` becomes problematic when the risk drops to Medium, transfers from IT to a business unit, or is reassessed the following year. A stable ID like `RSK-001245` preserves history while attributes are updated in separate fields.

## 6. Rules for Assigning, Managing, and Preserving IDs

The ID assignment process should be centrally governed or enforced through an automated mechanism guaranteeing uniqueness.

A basic workflow:

1. Submitter provides a risk description and minimum required information.
2. Risk management focal point checks whether a record already exists.
3. Determine whether the object is a risk, incident, issue, or finding.
4. If it is a new risk, the system assigns the next sequential ID or generates a unique identifier.
5. Record the ID in the register and capture creator, creation date, and submission source.
6. Link the record to relevant assets, processes, obligations, and related objects.
7. Preserve the ID across reassessments, handovers, treatments, and record closure.
8. Retain history if records are merged, split, or superseded.

Do not let multiple teams increment sequence numbers independently if they write to the same risk register. If multiple intake channels exist, use a centralized ID issuance service, database unique constraints, or managed ID range partitioning. Checking manually by looking at the last number fails when two teams create records concurrently.

An ID assigned to a record that is later cancelled due to entry error should be retained in history with an appropriate status or marked unused. Do not erase the trail and reissue that ID to another record.

## 7. When to Create a New Risk ID

Create a new ID when the organization determines there is an independent risk scenario requiring tracking, potentially with its own owner, assessment, controls, or treatment decision.

Cases typically requiring a new ID:

- A scenario has distinctly different causes or events needing separate management.
- A new risk is identified from changes to systems, processes, vendors, or obligations.
- A closed risk re-emerges in a new context with a new scenario and decision, per organizational rules.
- Part of a risk is split out due to significantly different impact, owner, or treatment approach.
- A new risk source creates independent consequences requiring separate assessment.

It is not necessary to create a new ID merely because:

- The risk severity level changed.
- Ownership was handed over.
- The title or wording was clarified.
- The classification group was updated.
- Treatment actions or deadlines changed.
- Additional related incidents occurred while the underlying risk scenario remains the same record.

The decision to create a new record versus update an existing one should be based on independent manageability and reporting needs, avoiding risk duplication just because units phrase things differently.

## 8. Merging, Splitting, and Linking Risk Records

When multiple records are found describing the same scenario, the organization should consider merging them. When one record contains multiple scenarios with different owners or treatments, splitting may be needed.

**Merging:** select one primary record, retain the primary ID, and record links from the legacy IDs to the retained ID. Document the reason, approver, execution date, and assessment history. Do not delete legacy records as if they never existed.

**Splitting:** generate new IDs for each split record, record the source ID, and explain which portion of the scenario, assets, or consequences was split out. The prior history should indicate the timing and reason for the split.

**Linking:** two risks may share dependencies or a common cause while still requiring separate records. Use relationship fields such as `related_risk_ids`, `parent_risk_id`, or `dependency` to represent the connection.

For example, “customer data loss” and “CRM system outage” may both stem from a vendor failure but carry different consequences, controls, and accountable owners. Do not merge solely because of a shared origin if managing them separately yields better decisions.

## 9. What is a Risk Taxonomy?

A **risk taxonomy** is a system of categories, definitions, and attributes used to classify risks under a unified structure. A taxonomy helps users log risks in a common language and enables aggregation from multiple perspectives.

A taxonomy may include:

- **Top-level categories:** broad risk domains supporting governance and reporting.
- **Subcategories:** more granular topics within each domain.
- **Definitions:** boundaries and scope of each category.
- **Tagging rules:** how to select a primary category and secondary tags.
- **Inclusion/exclusion examples:** helping contributors apply categories consistently.
- **Taxonomy owner:** person accountable for maintaining and approving changes.
- **Versioning and history:** documenting when categories or definitions change.

A taxonomy is not a pre-built list of risk titles. It is a classification structure for organizing real-world risk scenarios. Do not force every record into a single label if the organization needs multi-dimensional insights; instead, select one primary category and apply secondary tags per rules.

## 10. Commonly Used Top-Level Risk Categories

Organizations can design their taxonomy around their operating model and objectives. Example in information security risk governance:

| Top-Level Category | Typical Scope | Example |
|---|---|---|
| Governance and strategy | Direction, oversight, risk appetite, and accountability | Lack of clear authority for risk acceptance decisions |
| People and organization | Staffing, awareness, access rights, and behavior | Employees sharing information with unintended recipients |
| Process and operations | Procedures, changes, approvals, and workflow execution | System changes deployed without testing |
| Technology and cybersecurity | Infrastructure, applications, networks, identity, and vulnerabilities | Administrative account compromised |
| Data and privacy | Collection, use, sharing, retention, and disposal of data | Personal data accessed beyond authorized purpose |
| Third-party and supply chain | Vendors, outsourcing, and service dependencies | SaaS provider experiencing an outage |
| Compliance and legal | Laws, licenses, contracts, and policies | Failure to meet incident notification obligations |
| Continuity and resilience | Backups, recovery, redundancy, and disruption | Unable to restore data within RTO |
| Physical and environmental | Facilities, hardware, power, and environmental conditions | Fire or power outage in the server room |

This is a reference structure. Organizations may combine or split categories to suit size, industry, and reporting requirements. Avoid creating too many narrow subcategories that make selection difficult and fragment the data.

## 11. Multi-Dimensional Classification

A risk can be viewed from multiple angles. A single `category` field is often insufficient for deep analysis. Independent dimensions may be used:

| Classification Dimension | Question | Example Values |
|---|---|---|
| Risk domain | Which domain does the risk belong to? | Technology, data, compliance, third-party |
| Originating source | Where does the risk originate? | Internal, external, vendor, environmental |
| Cause | What condition could lead to the event? | Misconfiguration, lack of monitoring, insufficient capability |
| Event | What could happen? | Account takeover, data exposure, disruption |
| Impact type | Which objective is affected? | Confidentiality, integrity, availability, legal, financial |
| Asset / process | Which object is affected? | Customer data, CRM, payment processing |
| Scope | Where or to whom does the risk occur? | Unit, location, region, customer segment |
| Time horizon | When could the risk materialize or require action? | Short-term, medium-term, long-term |
| Treatment status | What stage is it in? | Newly logged, assessing, treating, accepted, closed |
| Rating level | What is the risk level per methodology? | Low, Medium, High, Very High |

These dimensions should not be mixed into a single flat list. “Third-party” is a source or risk domain; “data leakage” is an event; “High” is a rating; “In treatment” is a status. If a taxonomy mixes them as peer labels, filtering and reporting become inconsistent.

## 12. Classifying by Source, Cause, Event, and Consequence

These four elements are related yet answer different questions:

- **Source:** the actor or environment where the risk originates—such as an employee, threat actor, vendor, or natural disaster.
- **Cause:** the condition or weakness contributing to the event—such as MFA not enabled, missing approval steps, or unpatched devices.
- **Event:** what could happen—such as an account takeover or service disruption.
- **Consequence:** the impact on objectives—such as exposed data, halted transactions, or breached obligations.

Example:

> A service provider (source) operates a system with a non-redundant component (cause/condition). That component fails (event), preventing the customer service platform from processing transactions within committed SLAs (consequence).

Separating these elements helps the organization place controls at the right point. Vendor controls address the source and accountability; redundancy addresses the weakness; monitoring detects the event; continuity plans reduce consequences.

## 13. Classifying by CIA and Impact Type

In information security, risks can be tagged by the security attribute affected:

- **Confidentiality:** risk of information being disclosed to unauthorized entities.
- **Integrity:** risk of information or systems being altered, destroyed, or processed inaccurately.
- **Availability:** risk of information or services being unusable when needed.

Beyond CIA, impacts can be classified by other objectives:

- Financial.
- Legal and compliance.
- Contractual and service levels.
- Business operations.
- Customers and individual rights.
- Reputation and trust.
- Human safety.
- Strategy and competitiveness.

A single record may carry multiple impact tags. For instance, ransomware can affect availability through system downtime, integrity if data is altered, and confidentiality if attackers exfiltrate data before encrypting it. Record the impacts actually relevant rather than assuming every attribute is affected in all cases.

## 14. Selecting a Primary Category and Secondary Tags

For consistent reporting, each risk should have one primary category from the taxonomy while supporting multiple secondary tags.

The **primary category** represents the governance domain best aligned with the record's primary cause or accountability. **Secondary tags** capture relevant dimensions such as CIA, source, assets, obligations, processes, or impact types.

For example, a risk of SaaS vendor compromise might have:

- Primary category: Third-party and supply chain.
- Secondary tags: Technology/cybersecurity; data and privacy.
- Source: Vendor.
- Event: Support account compromised.
- Impact: Confidentiality and integrity.
- Assets: Customer data, CRM.
- Related obligation: Security and data processing clauses.

The rule for selecting the primary category should rely on the question: “Which unit or function holds primary accountability for managing this risk?” If multiple units share responsibility, designate a Risk Owner and coordinating parties; do not resolve ambiguity by assigning multiple primary categories.

## 15. Writing Consistent Risk Descriptions

Risk titles should be concise, convey the scenario, and avoid overly broad labels. Detailed descriptions should state cause, event, and consequence.

Suggested structure:

**Due to [cause/condition], [event] could occur to [asset/process], leading to [consequence to objectives].**

Poor examples:

- “Cybersecurity risk.”
- “Weak system.”
- “Non-compliance.”
- “Vendor risk.”

Clearer examples:

- “Because administrative accounts lack strong authentication and access rights have not been reviewed, an attacker could compromise CRM admin privileges, leading to unauthorized access and export of customer data.”
- “Because the centralized identity service lacks a tested fallback option, an outage at the provider could prevent multiple internal applications from authenticating users, disrupting order processing.”
- “Because the workflow for receiving vendor incident notifications lacks a backup point of contact, the organization may fail to assess and notify within applicable commitments.”

A good description can be assessed and treated. Avoid putting solutions into the risk title, such as “Need to deploy MFA”; that is a treatment action, not a risk scenario.

## 16. Distinguishing Classification from Risk Scoring

Taxonomy answers which group a risk belongs to; risk assessment determines likelihood, impact, and risk rating under the chosen methodology. The two activities are related but do not replace each other.

| Attribute | Taxonomy / Classification | Risk Assessment |
|---|---|---|
| Purpose | Organizing and aggregating | Estimating exposure and prioritizing |
| Values | Category, type, tags, attributes | Likelihood, impact, inherent/residual rating |
| When does it change? | When understanding or taxonomy structure changes | When scenario, controls, data, or context change |
| Example | Third-party; availability; customer data | Possible likelihood; high impact; medium residual risk |

Do not use labels like “high risk” or “low risk” as taxonomy categories. Severity is an assessment outcome and can change. Likewise, never assume one taxonomy category always has higher severity than another; ratings must be based on scenarios and criteria.

## 17. Linking Risk IDs to Assets, Processes, Obligations, and Controls

The risk register must allow tracing relationships between risks and governance objects. Relationships are typically many-to-many:

- One risk can affect multiple assets and processes.
- One asset can be subject to multiple risk scenarios.
- One obligation can relate to multiple risks.
- One control can mitigate multiple risks.
- One risk may require multiple controls and treatment actions.
- One incident may relate to multiple risk records.

Use dedicated IDs for each object and reference fields to link them. Do not embed Asset IDs or Control IDs into the Risk ID, because relationships change when assets are replaced or controls are redesigned.

Example data structure:

~~~yaml
risk_id: RSK-001245
title: CRM account takeover and customer data exfiltration
primary_category: technology_cyber
secondary_tags:
  - data_privacy
  - third_party
  - confidentiality
asset_ids:
  - AST-000571
process_ids:
  - PRC-000018
obligation_ids:
  - OBL-000042
control_ids:
  - CTL-000208
risk_owner: business_system_owner
status: under_treatment
~~~

This illustrates a field structure and is not a mandatory format for all systems. Organizations must standardize field names, allowed values, and relationship management rules.

## 18. Managing the Taxonomy and Versioning

The taxonomy must be maintained under change control. If categories or definitions change arbitrarily, historical data becomes difficult to compare.

The taxonomy owner should manage:

- Name, code, and definition of each category.
- Parent categories, subcategories, and inheritance rules.
- Inclusion and exclusion criteria.
- Typical examples and common edge cases.
- Version, effective date, and change history.
- Migration approach for legacy records to the new taxonomy.
- Proposers, reviewers, and approval authority.

When changing the taxonomy, assess impacts on reports, dashboards, intake forms, and system integrations. Historical tags can be preserved alongside a mapping table to the new taxonomy to support comparisons over time.

Do not change the meaning of an active category code without incrementing the version or recording history. If a category is split into two subcategories, review legacy records to determine how to reclassify them; do not automatically assign all of them to one branch without sufficient information.

## 19. Detecting and Handling Duplicate Risks

Duplication often arises when units record the same scenario in different wording or log the same issue at different levels.

Potential indicators include:

- Different titles but identical causes, events, and consequences.
- Same affected assets and processes.
- Same controls and treatment plans.
- Same Risk Owner or accountable unit.
- Records created from the same incident or finding.

However, two risks in the same category are not necessarily duplicates. For instance, “WAN link loss” and “DNS provider outage” both affect availability, yet have distinct causes, controls, and treatment approaches.

Duplicate handling workflow:

1. Compare scenarios, causes, events, consequences, and scope.
2. Determine which record is primary or whether separate management is warranted.
3. Consult the relevant Risk Owners.
4. Decide to keep separate, merge, or establish a parent-child relationship.
5. Record rationale, approver, and history.
6. Update links across reports and connected systems.

Never delete duplicate records without preserving an audit trail. Legacy references should redirect to the primary record so users can still trace them.

## 20. Minimum Structure of a Risk Register

A risk register is a controlled repository for risk records. Its structure must suffice to identify, classify, assess, assign, and monitor risks.

| Field Group | Reference Fields | Purpose |
|---|---|---|
| Identification | Risk ID, risk title | Unique identification and easy lookup |
| Description | Cause, event, consequence | Understand the scenario |
| Classification | Primary category, secondary tags, source, CIA | Aggregation and analysis |
| Scope | Assets, processes, units, locations | Identify affected objects |
| Accountability | Risk owner, contributors | Assign responsibility |
| Assessment | Inherent likelihood/impact/rating | Record pre-control risk level |
| Controls | Control ID, status, evidence | Understand existing measures |
| Residual assessment | Residual likelihood/impact/rating | Record post-control risk level |
| Treatment | Treatment option, action, due date | Track execution |
| Decision | Approval, acceptance, exception | Document authority |
| Status | New, assessed, under treatment, accepted, closed | Lifecycle management |
| History | Created date, updated date, review date, version | Trace changes |

Not every organization must use these exact field names. Select fields aligned with the management methodology, ensure mandatory fields are not left blank, and ensure users understand input requirements.

## 21. Example of a Complete Risk Register Record

The table below illustrates how Risk IDs and taxonomy work alongside assessment fields. Levels and IDs are hypothetical data to demonstrate formatting.

| Field | Illustrative Value |
|---|---|
| Risk ID | **RSK-001245** |
| Title | CRM account takeover and customer data exfiltration |
| Description | Because accounts are inadequately protected and export privileges are overly broad, an attacker could compromise CRM access, leading to customer data exposure |
| Primary category | Technology and cybersecurity |
| Secondary tags | Data/privacy; third-party; confidentiality |
| Source | External threat actor |
| Cause | Incomplete MFA coverage; export privileges not reviewed |
| Event | Account compromised and data accessed or exported without authorization |
| Consequence | Privacy impact, contractual obligations, remediation costs, and reputational damage |
| Assets | AST-000571 – customer data / CRM |
| Risk owner | CRM business owner |
| Related controls | CTL-000208 – MFA; CTL-000209 – data export monitoring |
| Inherent rating | High |
| Residual rating | Medium, following control verification |
| Treatment | Mitigate |
| Status | In treatment |
| Review date | Per organization-defined cycle |

The risk description enables readers to grasp cause, event, and consequence. The primary category supports reporting; secondary tags enable viewing the risk from other angles. The Risk ID remains constant when ratings or statuses change.

## 22. Examples of Classifying Scenarios in Governance and Risk

| Risk ID | Scenario | Primary Category | Secondary Tags | Impact Type |
|---|---|---|---|---|
| RSK-001101 | Administrative account compromised due to missing authentication controls | Technology/cybersecurity | IAM, confidentiality, integrity | Data and systems |
| RSK-001102 | SaaS provider suffers outage during peak business hours | Third-party/supply chain | Availability, continuity | Operations and contracts |
| RSK-001103 | Personal data shared beyond specified purpose | Data/privacy | Compliance, confidentiality | Legal and customers |
| RSK-001104 | Risk acceptance decision lacks evidence of authority | Governance/strategy | Accountability, compliance | Governance and audit |
| RSK-001105 | Backups fail to restore when primary system fails | Continuity/recovery | Availability, data integrity | Operations and financial |

These examples show how different primary categories can share similar secondary tags. Risks RSK-001102 and RSK-001105 both affect availability but require separate management due to differing causes and treatments.

## 23. Reporting and Aggregation by Taxonomy

A taxonomy enables diverse reporting views:

- Risk counts and severity levels by primary category.
- High risks or risks exceeding appetite by unit and Risk Owner.
- Risks associated with critical assets.
- Risks sharing a common source, cause, or vendor.
- Risks tied to legal and contractual obligations.
- Risks undergoing overdue treatment or lacking controls.
- Residual risk grouped by CIA impact.
- Trends in newly opened, escalated, reduced, merged, and closed records.

Do not merely count records per category. A category with many low-level records is not necessarily more important than one with a single severe risk. Reports should combine counts, severity, concentration, trends, impact, and treatment status.

When comparing across periods, check whether the taxonomy or definitions changed. If categories were split or renamed, the report must explain how historical data was mapped to avoid fabricating artificial trends.

## 24. Quality Metrics for Risk IDs and Classification

Risk register data quality can be monitored through metrics:

| Metric | Interpretation | Purpose |
|---|---|---|
| Percentage of records with unique Risk ID | Records with valid IDs divided by total records | Detect missing or duplicate IDs |
| Percentage of records with primary category | Records assigned a valid primary category | Measure classification completeness |
| Percentage of secondary tags following rules | Records with valid secondary tags when applicable | Assess multi-dimensional consistency |
| Percentage of descriptions with cause–event–consequence | Records meeting description structure | Assess scenario quality |
| Count of suspected duplicate records | Records showing signs of duplication | Prioritize review |
| Percentage of records with Risk Owner | Records with an accountable owner | Assess assignment coverage |
| Percentage of records reviewed on time | Records updated on schedule | Assess currency |
| Percentage of taxonomy changes with history | Changes approved and logged | Assess taxonomy governance |

Each metric needs a definition, formula, data source, owner, and action threshold. For example, a high primary-category completion rate does not guarantee a good taxonomy if users pick categories arbitrarily or category definitions overlap.

## 25. Roles and Responsibilities in Managing Risk IDs and Taxonomy

| Role | Responsibilities |
|---|---|
| Risk methodology / taxonomy owner | Maintains definitions, classification rules, and taxonomy versions |
| Risk register administrator | Manages ID issuance, duplicate checks, access control, and data quality |
| Risk owner | Confirms descriptions, scope, classification, and updates assessments |
| Asset / System owner | Provides asset, system, and dependency information |
| Compliance / Legal | Supports obligation classification and applicability scoping |
| Control owner | Links controls and provides evidence |
| Submitting unit | Supplies complete information and responds when clarification is needed |
| Leadership / governance level | Approves methodology and material taxonomy changes |
| Internal audit | Independently assesses governance quality and risk register reliability |

One individual may hold multiple roles in a small organization, but permissions to create, edit, approve, and delete data must be controlled. Major actions such as merging, splitting, or closing risk records should leave an audit trail and have appropriate approval.

## 26. Common Mistakes

- Using the risk title as the ID and changing the ID whenever the wording is edited.
- Embedding severity, status, owner, or year into the ID.
- Reusing IDs from closed records.
- Allowing multiple teams to issue sequence numbers independently without a uniqueness mechanism.
- Using Risk IDs for incidents, issues, controls, and findings.
- Generating a new ID for every change in severity or ownership.
- Merging two risks simply because they share a taxonomy category.
- Combining source, cause, event, consequence, and rating into a single field.
- Creating too many granular subcategories or overlapping definitions.
- Failing to distinguish primary categories from secondary tags.
- Classifying based on who logged the risk rather than agreed criteria.
- Failing to preserve history during merges, splits, or taxonomy updates.
- Counting record volume without checking description quality and accountability.
- Leaving links to assets, obligations, and controls as untraceable free text.

## 27. Practical Workflow for Creating a Risk ID and Classification

A workflow may follow this sequence:

1. Receive submission and identify the object being recorded.
2. Check existing records for duplicate or related scenarios.
3. Write the description using the cause–event–consequence structure.
4. Identify scope, assets, processes, and stakeholders.
5. Assign a unique Risk ID according to rules.
6. Select the primary category from the taxonomy.
7. Apply secondary tags across source, cause, CIA, impact, and obligation dimensions.
8. Designate the Risk Owner and coordinating parties.
9. Link related assets, obligations, controls, incidents, or findings.
10. Route the record to assessment and treatment per organizational methodology.
11. Perform data quality checks, save history, and include in reporting.
12. Review periodically to catch duplicates, missing information, or outdated classifications.

~~~mermaid
flowchart TD
    A[Receive risk proposal] --> B[Determine record type]
    B --> C[Check for duplicate or related records]
    C --> D[Write cause-event-consequence scenario]
    D --> E{New independent risk?}
    E -->|No| F[Update or link existing record]
    E -->|Yes| G[Assign unique Risk ID]
    G --> H[Select primary category and secondary tags]
    H --> I[Link assets, obligations, controls]
    I --> J[Assign Risk owner]
    J --> K[Assess, treat, and monitor]
    F --> K
    K --> L[Review quality and history]
~~~

The workflow must define who has authority to issue IDs, who confirms classifications, and when approval is required. If a record lacks sufficient information, save it in a pending-clarification state per internal rules; do not assign arbitrary classifications or ratings just to complete a form.

## 28. Self-Review Checklist

| Question | What to Verify |
|---|---|
| Is the recorded object genuinely a risk? | Distinguished from incident, issue, finding, control, and action |
| Is the Risk ID unique and stable? | Non-duplicate, non-reusable, free of volatile attributes |
| Does the description state cause, event, and consequence? | Specific scenario capable of being assessed and treated |
| Is the primary category appropriate? | Matches taxonomy definitions and rules |
| Are secondary tags placed in the right dimensions? | Separates source, cause, CIA, impact, scope, and status |
| Is there a Risk Owner? | Clear accountable person and authority |
| Are links traceable? | Valid Asset ID, Obligation ID, Control ID, and related references |
| Are duplicates or relationships documented? | Kept separate, merged, split, or linked with rationale |
| Do changes have history? | Editor, timestamp, reason, and approval |
| Does the taxonomy have versioning and an owner? | Definitions, parent–child hierarchy, and history |
| Do reports reflect severity and trends? | Not merely counting records by category |
| Is data reviewed periodically? | Missing, duplicate, or stale records are addressed |

## 29. Learning Outcomes Self-Check

Upon completing this lesson, learners should be able to:

1. Explain the role of Risk IDs and risk taxonomy in risk management.
2. Distinguish a risk from an incident, issue, finding, control, asset, and treatment action.
3. Design a unique, stable identifier free of volatile attributes.
4. Determine when to create a new ID, update, link, merge, or split records.
5. Explain taxonomy structure and multi-dimensional classification.
6. Distinguish risk domain, source, cause, event, consequence, and rating.
7. Write risk descriptions using the cause–event–consequence structure.
8. Link records to assets, processes, obligations, and controls.
9. Maintain taxonomy versions and change history.
10. Use metrics and checklists to improve risk register quality.

Stable Risk IDs allow an organization to track a risk across its entire lifecycle; a consistent taxonomy reveals patterns and trends across records. When IDs, descriptions, classifications, accountabilities, and links are managed under control, the risk register becomes a reliable source of truth supporting decisions, treatment prioritization, and accountability in information security risk governance.
