# Data Owner and Steward

Data Owner and Data Steward are two foundational roles in data governance. The Data Owner is accountable for the data within their assigned scope, including intended use, criticality, access rules, required quality, and decisions on issues exceeding operational authority. The Data Steward supports the execution of those rules in day-to-day operations: maintaining definitions, metadata, quality standards, discrepancy handling procedures, and coordinating across data-consuming units.

These two roles must work closely together. Having only a Data Owner without anyone performing stewardship functions may prevent policies from reaching operations. Having only a Data Steward without a Data Owner accountable for decisions may leave issues regarding access, purpose, quality, or risk stalled because no one has the authority to finalize a course of action.

In information security risk management, clearly defining data owners and stewards helps the organization know who is accountable for protecting data, who approves access, who determines sensitivity levels, who handles inaccurate data, and who accepts residual risk. Roles must be tied to specific data domains, assets, processes, systems, and evidence; accountability must be exercised in daily operations.

## Who is a Data Owner?

A Data Owner is an individual or management role accountable for an assigned data domain, dataset, or data group. The Owner is typically someone who understands the business purpose and has the authority to make decisions on how data is used, protected, shared, and maintained.

The Data Owner does not necessarily administer the database directly or manipulate individual records. Their primary responsibility is ensuring data is managed in accordance with the organization's objectives, obligations, risk appetite, and rules. The Owner must ensure there is someone executing stewardship work, appropriate controls are in place, and oversight mechanisms exist.

For example, the HR Director may serve as the Data Owner for the HR data domain because that unit defines the business purpose, usage needs, and quality requirements for employee records. The platform team may store and operate the HR system, but does not independently decide business purposes or usage rights for HR data.

## Who is a Data Steward?

A Data Steward is a person or role assigned to manage data at the operational level. Stewards work closely with data and business processes to translate the Owner's policies and decisions into actionable, trackable, and verifiable rules.

A Steward may be responsible for:

- maintaining data definitions, business terminology, and metadata;
- defining quality rules, thresholds, and measurement methods;
- monitoring errors, missing, duplicate, or inconsistent data;
- coordinating data remediation and root cause analysis;
- maintaining classifications, sensitivity labels, and lineage information;
- reviewing access requests against approved rules;
- coordinating with engineering, information security, privacy, and consuming units;
- updating the catalog, data dictionary, and processing records;
- reporting issues, exceptions, and trends to the Data Owner.

Stewards typically do not have the authority to independently alter processing purposes, expand sensitive access rights, or accept risks beyond their delegated authority. When encountering situations requiring a decision, the Steward must provide facts and recommendations for the Owner or authorized delegate to review.

## Distinguishing Data Owner, Data Steward, and related roles

Roles in data governance may overlap, but responsibilities must not be conflated:

| Role | Focus | Key decisions or work |
|---|---|---|
| Data Owner | Accountability and business decisions | Purpose, criticality, usage rules, quality requirements, access rights, and risk acceptance within authority |
| Data Steward | Day-to-day data management | Definitions, metadata, quality rules, error monitoring, and remediation coordination |
| Data Custodian | Technical operations and data safekeeping | Storage, backups, technical permissions, configuration, recovery, and platform controls |
| Data Architect | Designing data structures and flows | Data models, integration, architectural standards, and platform design |
| Data Consumer/User | Using data for permitted purposes | Accessing and using data per policy, reporting errors, and protecting data |
| Privacy Officer/DPO (if applicable) | Specialized privacy advisory and oversight | Guiding obligations, impact assessments, and advising on data processing per assigned role |
| Information Security | Risk management and information security controls | Security classification, protection standards, monitoring, and incident response |

The Data Owner is accountable for business decisions regarding data; the Data Custodian is responsible for implementing technical measures per approved requirements. The Data Steward bridges both sides through rules, metadata, and operational processes. One person may hold multiple roles in smaller organizations, provided responsibilities are clearly documented and self-approval of conflicting decisions is avoided.

The Data Owner is also not automatically synonymous with the data subject, data creator, system administrator, or Data Controller under a specific legal framework. These are distinct concepts. The organization's legal role in processing activities must be determined according to applicable law and the actual determination of processing purposes and means.

## Data domains and ownership scope

A data domain is a grouping of data organized around a shared business area or subject matter, such as customer, HR, product, vendor, finance, or operations. Defining domains helps distribute accountability by business context and prevents situations where multiple groups assume someone else owns a dataset.

A domain should have:

- a clear name and description;
- boundaries and included data types;
- a Data Owner and a designated backup during absence;
- a Data Steward or stewardship team;
- source systems and consuming systems;
- key terms, definitions, and critical data elements;
- classification levels and protection requirements;
- quality rules and monitoring metrics;
- processes for access, sharing, modification, and retention;
- links to related risks, controls, and obligations.

Domains should not be divided solely along departmental org charts if data flows across multiple units. For instance, customer data may be created by sales, updated by customer care, processed by billing, and analyzed by product teams. One Owner must be assigned ultimate accountability for the domain, or clear data boundaries and decision rights must be established between Owners.

### Defining ownership scope

When assigning a domain, the organization needs to answer:

1. Which business purpose does the data serve?
2. Which unit has authority to decide usage purposes and rules?
3. Which systems create, store, transform, or share the data?
4. Which data is considered the authoritative source (system of record)?
5. Are there copies, derived data, or aggregated data requiring management?
6. Which unit is responsible for quality at each point in the flow?
7. Who approves access permissions and external sharing?
8. Who is responsible for handling related incidents and requests?

A domain may have multiple stewards across units or systems, but requires a unified mechanism to resolve shared definitions and rules. Otherwise, the same data field may carry different meanings across reports and systems.

## Responsibilities of the Data Owner

### 1. Defining business purpose and value

The Owner determines what the data is used for, what outcomes are required, and which use cases are permitted. Purposes must be described specifically enough to evaluate necessity, access scope, and risk. When purposes change, the Owner must assess impacts on privacy, obligations, quality, retention, and data recipients.

### 2. Approving data rules and standards

The Owner approves critical definitions, business rules, quality criteria, classification levels, and usage standards. Stewards may draft and propose them, but the Owner is accountable for ensuring rules align with business needs and are enforced.

### 3. Deciding access permissions and sharing

The Owner defines user groups, purposes, and permitted access levels; approves or delegates approval per the access matrix; and reviews data sharing requests and exceptions. Decisions must comply with access control policies, least privilege, and segregation of duties requirements.

### 4. Accountability for quality

The Owner defines required quality levels for critical data, prioritizes issue resolution, and ensures resources are allocated for remediation. The Owner must understand the impact of inaccurate data on decisions, transactions, reports, customers, and compliance obligations.

### 5. Ensuring risk and control management

The Owner collaborates with information security, privacy, and risk management to identify data risks, ensure appropriate controls exist, monitor residual risk, and escalate when issues exceed risk appetite or authority.

### 6. Approving retention, archiving, and disposal

The Owner validates business needs and collaborates with legal/compliance to determine retention periods. When data reaches end of purpose or retention expiry, the Owner ensures a decision is made to delete, anonymize, restrict storage, or retain under valid obligations. Decisions must be backed by rationale and evidence.

### 7. Ensuring resources and oversight

The Owner designates stewards, allocates necessary capacity and time, reviews quality/risk reports, and tracks overdue actions. Accountability is not fulfilled merely by appointing a steward if the Owner fails to oversee operations and resolve escalated decisions.

## Responsibilities of the Data Steward

### 1. Maintaining definitions and metadata

The Steward maintains the business glossary, data dictionary, data element descriptions, formats, units of measure, validity rules, lineage, and relationships across datasets. Definitions must be clear, consistent, and versioned upon change.

For example, "customer last active date" could be interpreted as login date, transaction date, or support interaction date. The Steward must clarify the business definition, calculation logic, and data source so reports do not yield conflicting figures.

### 2. Monitoring data quality

The Steward helps define check rules, executes or monitors measurements, analyzes trends, and manages issues. The Steward must distinguish between source data errors, integration errors, transformation errors, and usage errors, then route them to the responsible team for remediation.

### 3. Coordinating access permissions per policy

The Steward helps verify the purpose, scope, and details of access requests; checks whether requests comply with domain rules; records decisions; and conducts periodic access reviews if assigned. Final approval must belong to the Owner or authorized delegate.

### 4. Managing issues and exceptions

The Steward logs issues, impact severity, affected systems, assignees, and deadlines. The Steward tracks progress, verifies outcomes, archives evidence, and escalates if issues become overdue or exceed impact thresholds.

### 5. Coordinating across units

The Steward serves as the business point of contact when data traverses multiple systems or units. The Steward helps standardize terminology, identify authoritative sources, coordinate discrepancy resolution, and communicate definition changes to users.

### 6. Maintaining records and evidence

The Steward updates the catalog, glossary, data lineage, quality rules, change history, issue logs, and required evidence. Records must allow tracing who changed data or definitions, when, and based on which decision.

## Responsibilities across the data lifecycle

Data Owner and Data Steward must collaborate throughout the entire lifecycle:

1. **Proposal and collection:** Owner approves purpose and need; Steward describes data, sources, and input rules.
2. **Creation and entry:** Owner sets quality criteria; Steward monitors missing, malformed, or duplicate data.
3. **Storage and classification:** Owner confirms sensitivity and business needs; Steward maintains metadata and classification labels; Custodian implements technical controls.
4. **Usage and sharing:** Owner decides purpose and permissions; Steward coordinates requests, metadata, and usage monitoring; users comply with conditions.
5. **Transformation and integration:** Owner confirms business definitions and meanings; Steward tracks lineage, mappings, and post-transformation quality.
6. **Retention:** Owner approves retention periods per business need and obligations; Steward tracks maturing data; Custodian enforces policy on platforms.
7. **Deletion or anonymization:** Owner confirms basis and scope; Steward tracks lists; Custodian executes and provides technical evidence.
8. **Incidents and improvement:** Owner decides priorities and risk; Steward helps identify affected data, sources, and users; specialist teams investigate and remediate.

~~~mermaid
flowchart TD
    A[Data Owner defines purpose and rules] --> B[Data Steward translates into metadata and operational criteria]
    B --> C[Data Custodian implements on systems]
    C --> D[Users utilize data per permissions]
    D --> E[Steward monitors quality and issues]
    E --> F{Threshold exceeded or decision needed?}
    F -->|No| E
    F -->|Yes| G[Escalate to Data Owner and relevant specialists]
    G --> H[Decide, remediate, or accept risk]
    H --> B
~~~

The diagram illustrates the feedback loop between decision-making, operations, and oversight. The Owner does not need to handle every minor error, but must set clear thresholds so the Steward can resolve issues within delegated scope and escalate promptly.

## Data quality governance

Data quality is the degree to which data is fit for its intended use. A dataset may be good enough for trend analysis yet insufficient for billing or mandatory reporting. The Owner must set quality levels based on use cases and impact.

Common quality dimensions:

- **Accuracy:** data correctly reflects the real-world entity or event.
- **Completeness:** required fields or records are not missing.
- **Consistency:** the same data does not conflict across systems or reports.
- **Timeliness:** data is updated within a timeframe matching needs.
- **Validity:** data conforms to formats, value domains, and business rules.
- **Uniqueness:** no duplicate records beyond permitted exceptions.

The Data Owner must approve thresholds and acceptance criteria; the Data Steward builds measurement rules, monitors metrics, and coordinates fixes. For example, for bank account data used in payments, accuracy and validity may be critical criteria; for aggregated behavioral analytics data, timeliness may matter more than certain optional fields.

### Data quality issue handling process

1. Detect via automated checks, user feedback, or source reconciliation.
2. Log the issue with ID, description, data, system, timestamp, and scope.
3. Classify severity by business, information security, and compliance impact.
4. Identify origin and root cause.
5. Assign responsible team to fix at the source or in the pipeline.
6. Verify results and check affected derived data.
7. Update metadata, rules, or processes to prevent recurrence.
8. Close the issue with evidence and notify data consumers.

One should not merely fix records in the final report if the root cause resides in the source system. Remediation should occur at the appropriate creation or transformation point so errors stop propagating.

## Metadata, glossary, and data lineage

Metadata is information describing data, such as name, definition, type, source, owner, classification, retention period, and access rules. A business glossary standardizes business terms; a data dictionary describes fields and structures; data lineage shows how data travels from source through transformation steps to consumption points.

The Data Steward typically maintains or coordinates these artifacts, while the Owner approves definitions and rules carrying business meaning. Useful metadata must:

- have clear definitions, avoiding ambiguous wording;
- link to domains and accountable parties;
- record source and update timestamps;
- indicate classification levels and usage restrictions;
- describe relationships, transformations, and lineage;
- maintain change history and approval status.

When data definitions change, impacts on reports, integrations, contracts, controls, and users must be assessed. Renaming a field may have minimal impact; changing business meaning or metric calculation logic can distort decisions and already-published reports.

## Data access and sharing management

The Data Owner is accountable for determining who may use data, for what purpose, and at what level. Decisions should be based on classification, job need, obligations, risk, and the principle of least privilege.

The Steward supports the process by:

- checking the requested domain and dataset;
- verifying purpose, users, systems, and duration;
- checking the request against the approved access matrix;
- stating usage conditions and sharing restrictions;
- tracking expiring permissions or discontinued needs;
- coordinating periodic reviews and handling exceptions.

The Custodian or system administrator enforces permissions on the platform. Owner approval does not substitute for proper configuration, testing, and logging. Likewise, the Custodian should not independently decide business purpose merely because they have technical ability to grant permissions.

For sensitive data, consider segregation of duties, dual approval, masking, tokenization, encryption, export controls, and access monitoring. External sharing must be reviewed for basis, contracts, scope, and safeguards prior to execution.

## Data classification, privacy, and information security

The Owner must ensure data within the domain is classified per organizational policy. The Steward maintains labels, metadata, and scope information so users and systems apply proper controls.

Classification may be based on:

- impact if data is disclosed;
- impact if data is modified or lost;
- availability requirements;
- personal or sensitive data;
- trade secrets, financial, or contractual information;
- legal obligations and customer requirements;
- sharing scope and authorized access groups.

Data Owner and Steward must collaborate with privacy and information security to define purposes, processing bases, retention periods, individual rights, sharing flows, and safeguards. Labeling data does not automatically prove compliance; operational controls and evidence are required.

## Handling data-related incidents and requests

When an incident occurs, the Owner helps determine business value, scope, and consequences; the Steward helps trace definitions, sources, lineage, records, and consumers; the Custodian provides logs, configurations, and technical evidence; information security coordinates response per procedure.

The Data Owner must be notified when:

- data in the domain is unauthorizedly accessed, disclosed, altered, or lost;
- inaccurate data impacts transactions, reports, or decisions;
- data sources or pipelines are disrupted;
- access rights exceed scope or data is shared with unintended parties;
- a vendor reports an incident affecting data;
- an individual or authority request requires a business decision.

The Steward helps assess which data is affected, severity, origin, and recipients. Notification decisions, legal obligations, and communications must be executed alongside legal/privacy per established roles and procedures.

## RACI between Data Owner and Data Steward

RACI clarifies who executes (Responsible), who is ultimately accountable (Accountable), who is consulted (Consulted), and who needs to be informed (Informed). The table below is an example; organizations must tailor it to actual structures and authority matrices.

| Activity | Data Owner | Data Steward | Data Custodian | Security/Privacy/Legal |
|---|---|---|---|---|
| Define domain usage purpose | A | R/C | I | C |
| Approve critical business definitions | A | R | C | C |
| Maintain glossary and metadata | A | R | C | C |
| Set quality thresholds | A | R/C | C | C |
| Monitor and coordinate data quality issues | A | R | R/C | C |
| Approve data access | A | R/C | C | C |
| Configure permissions on systems | I/A per model | C | R | C |
| Classification and protection requirements | A | R/C | C | C |
| Assess risks and controls | A for domain risk | R/C | C | R/C |
| Decide retention/deletion per business need | A | R/C | R on execution | C |
| Accept residual risk | A within authority | C | C | C |
| Report domain metrics | A | R | C | I/C |

An activity should have one clear Accountable role. If multiple Data Owners are involved, decision rights must be assigned for each data segment or a co-approval mechanism established. Everyone should not be marked as A, which obscures ultimate accountability.

## Coordination and dispute resolution mechanisms

Disputes often arise when units interpret definitions, quality, purposes, or usage rights differently. A resolution mechanism may include:

1. Steward logs the issue, contested definitions, and affected systems/reports.
2. Parties provide examples, data sources, and impacts of each interpretation.
3. Steward proposes a shared definition or rule based on existing standards.
4. Data Owner decides within the domain scope and notifies stakeholders.
5. If the issue spans multiple domains, carries strategic impact, or exceeds authority, escalate to the Data Governance Council or designated governance body.
6. Update glossary, catalog, procedures, systems, and communicate changes.

Decisions must record rationale, approver, effective date, and affected systems. If immediate consensus cannot be reached, document interim handling and a resolution deadline; conflicting definitions should not persist without warning users.

## Required competencies

The Data Owner needs to understand business objectives, data value and risks, decision rights, related obligations, and resource allocation capacity. The Owner needs actual authority to approve rules and resolve conflicts.

The Data Steward needs:

- understanding of business domain and terminology;
- knowledge of data structures, metadata, and lineage;
- skills in quality analysis and root cause investigation;
- ability to bridge business and technical teams;
- foundational understanding of classification, access control, privacy, and security;
- skills in managing issues, documentation, and evidence;
- ability to report, explain, and escalate issues.

Training should be grounded in actual domain data. Stewards must know how to explain a rule, inspect an error, trace a source, and track remediation; Owners must know how to make decisions when quality, cost, privacy, and usage needs conflict.

## Metrics for tracking Owner and Steward effectiveness

Metrics should measure governance rigor and outcomes, not merely count documents or meetings.

| Metric | Purpose | Tracking role |
|---|---|---|
| Percentage of domains with assigned Owner and Steward | Accountability coverage | Data Governance Office |
| Percentage of critical data elements with definitions and metadata | Data understanding and traceability | Steward |
| Percentage of quality rules meeting thresholds | Quality fit for purpose | Steward, Owner accountable |
| Number of overdue quality issues by severity | Issue resolution capacity | Steward tracks, Owner escalates |
| Average issue resolution time | Coordination and remediation efficiency | Steward |
| Percentage of access rights reviewed on schedule | Access governance effectiveness | Owner/Steward coordinate |
| Percentage of critical data classified | Protection control coverage | Steward, Security |
| Number of unapproved exceptions or data sharing flows | Out-of-policy usage risk | Owner |
| Percentage of metadata updated after changes | Alignment between records and reality | Steward |
| Percentage of corrective actions verified | Root cause remediation effectiveness | Owner/Steward and assurance |

Each metric needs a definition, formula, data source, frequency, owner, and threshold. For example, the percentage of domains with an Owner should not rely solely on filling in a name; it must be verified that the assignee understands and accepts accountability, holds decision authority, and has time to execute.

## Example: Governing the customer data domain

An enterprise has customer data generated from its website, sales app, CRM system, and support platform. Sales, customer care, finance, and analytics all use the data. Previously, the same "last active date" field was calculated differently across reports; some records lacked identifiers, and data sharing requests lacked clear approvers.

The enterprise designates the Sales Director as Data Owner of the customer domain because that unit owns the primary business purpose and rules. A data governance specialist serves as Data Steward, coordinating with CRM, customer care, and the data team. The platform team acts as Data Custodian, responsible for storage, backups, and enforcing technical permissions.

The Owner approves the definition of "last active customer" based on an agreed business event, defines mandatory fields, and sets quality thresholds for customer IDs. The Steward updates the glossary and data dictionary, creates rules to detect records missing IDs, tracks duplicate rates, and coordinates fixes in source systems. New access requests must specify purpose, data group, duration, and users; the Owner approves against the access matrix.

When a report is found sharing contact data with a vendor without approval records, the Steward logs an issue, identifies the scope and recipient, and escalates to the Owner alongside privacy/legal for review. Sharing is paused per procedure until a valid decision is made. After remediation, the Steward updates the catalog, sharing conditions, and evidence; the Owner reviews quality and exception reports in periodic governance meetings.

This example shows the Owner is accountable for domain decisions and outcomes, the Steward maintains rules and coordinates work, while the Custodian implements them on systems. When all three roles collaborate, the organization can trace from data definitions to usage rights, controls, and evidence.

## Common mistakes

- **Assigning Owners on paper:** assignees lack authority, resources, or awareness of their accountability.
- **Equating Owner with system administrator:** platform operators are given business decisions outside their role.
- **Handing all responsibility to the Steward:** the Steward ends up deciding purpose, permissions, and risks beyond authority.
- **Failing to define domain boundaries:** multiple units claim ownership or no one takes accountability for shared data.
- **Having no backup:** issues stall when the Owner or Steward is absent.
- **Measuring quality without purpose:** applying a single blanket threshold to all use cases.
- **Patching data in final reports:** failing to fix root causes at the source or in pipelines.
- **Maintaining metadata without updating it:** definitions and lineage fail to reflect live systems.
- **Approving access without expiration:** permissions persist after the need ends.
- **Failing to log decisions:** unable to explain who approved what and on what basis.
- **Failing to escalate issues:** serious exceptions and overdue issues do not reach authorized decision-makers.
- **Treating a RACI chart as sufficient:** responsibilities are documented but lack processes, evidence, and monitoring metrics.

## Self-check for the Data Owner and Data Steward model

Before confirming a domain is fully governed, verify that the domain has clear boundaries and purpose; the Data Owner holds authority and has accepted accountability; the Data Steward has time and competence to execute; Data Custodian and related roles are delineated; definitions, metadata, lineage, and classification are maintained; quality rules have thresholds and assignees; access and sharing have approval workflows; retention, deletion, and incidents have owners; issues have severity levels, deadlines, and escalation mechanisms; decisions and exceptions have evidence; and metrics are reported periodically. If you cannot determine who decides, who executes, and who verifies a data issue, domain governance accountability is not yet clear.
