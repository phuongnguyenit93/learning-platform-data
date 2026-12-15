# Data Owner

In the **Data protection** chapter, the **data owner** is the role accountable for governing a dataset or data domain within the organization: defining business purpose and usage value, sensitivity level, protection requirements, valid access permissions, retention periods, sharing rules, and risk decisions within delegated authority. The data owner must ensure that someone operates the controls and that evidence exists to verify requirements have been met.

For example, an online learning platform stores learner profiles, submissions, academic results, and payment history. The backend may be operated by Engineering, the database managed by DBAs, while authority to decide who may use academic results for grading, analytics, or partner exports belongs to the assigned business governance responsibility. **Having database administration privileges does not automatically grant authority to dictate every use of the data inside that database.**

In the **SECURITY_SECURITY_ASSURANCE** module, the goal is to evaluate with evidence whether a system meets security objectives: from risk analysis, security requirements, and controls to testing, auditing, finding remediation, and continuous assurance across development and operations. Therefore, this lesson does not stop at putting an individual's name in an "Owner" column. It goes further: **Has the accountable party been properly identified; have they established enforceable protection requirements; are controls implemented by other teams effective; and what evidence supports that conclusion?**

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the **data owner** role and distinguish it from data steward, data custodian, system owner, data product owner, risk owner, and personal-data protection roles under applicable frameworks.
2. Identify the **owned object**, scope, data sources, classification level, sharing flows, and lifecycle of each dataset.
3. Assign accountability, decision rights, and operational responsibilities using an appropriate RACI model, avoiding orphaned data or multiple parties claiming final decision authority.
4. Translate data objectives into measurable security requirements and controls for access, integrity, data minimization, encryption, retention, backup, sharing, and disposal.
5. Understand the boundaries of a data owner's authority: internal approval **does not replace** legal obligations, does not grant technical access on its own, and does not erase proven risks.
6. Design the traceability matrix **risk -> data owner decision -> control -> test/evidence -> assurance conclusion**.
7. Establish a data ownership register and evidence package capturing owner, source, version, period, scope, acceptance criteria, and reassessment schedule.
8. Handle scenarios involving derived data, data lakes, shared datasets, system migrations, third parties, incidents, and emergency access.
9. Distinguish **control failure**, **evidence gap**, exceptions, and residual risk for honest reporting.

## 2. What Is a Data Owner?

### 2.1. An Accountability Role, Not Absolute Proprietary Ownership

A **data owner** is typically a business or governance role assigned accountability by the organization for a data domain or dataset. Within delegated authority, the data owner decides or participates in decisions regarding:

- For what **purposes** data is collected and used.
- How data is **classified** based on the impact of disclosure, corruption, or unavailability.
- Which groups of subjects **need access**, for what purpose, and under what conditions.
- Which data may be **shared with other systems, organizations, or vendors**.
- Requirements for **quality, integrity, availability, and retention period**.
- Which controls must be deployed to meet risks and obligations.
- Who must assess impact and update decisions when changes or incidents arise.
- What evidence and reporting are required to verify assurance levels.

The word "ownership" in data governance **does not equate to absolute legal property ownership**. One must not assume a data owner may sell, publish, delete, or process personal data at will. Data subject rights, organizational obligations, and contractual terms continue to apply under the relevant legal scope.

### 2.2. What Scope Is "Owned"?

Governance units may include:

- **Data domain:** Learner information, grading data, payment data.
- **Dataset/data product:** Learner table, progress report, analytics data mart.
- **Sensitive data element:** Identifier codes, contact details, restricted fields.
- **Data flow/use case:** File export flow, analytics SaaS integration, machine learning pipeline.
- **Derived data:** Metric sets, aggregates, or prediction sets generated from source data.

Accountability should typically be established at the **data domain** level, then supplemented with dataset-level owners/points of contact and permission rules for sensitive data elements or use cases. Not every column requires a separate data owner, but scenarios where data is used for new purposes must have an identified accountable person.

### 2.3. One Person May Hold Multiple Roles, Yet Responsibilities Must Remain Distinct

In small organizations, a Product Manager might serve as business owner, data owner, and risk owner within delegated authority. However, it must be documented **what they decide, which controls another team operates, and who performs independent assessment**. A data owner should not assume a control passes simply because they approved the plan.

## 3. How Data Owner Differs from Related Roles

| Role | Focus | Typical Decisions or Activities | Must Not Be Assumed |
|---|---|---|---|
| **Data owner** | Accountability for value, purpose, rules, and risk of a data domain | Approves usage/sharing scope, classification, protection requirements, access reviews | Not automatically a DBA or legal proprietor of every record |
| **Data steward** | Day-to-day care of definitions, metadata, quality, and data processes | Maintains data dictionary, lineage, quality rules, supports classification | Does not unilaterally approve security exceptions beyond authority |
| **Data custodian** | Technical safekeeping and operation of data/infrastructure | Backups, storage, encryption config, DB permissions, logging | Does not automatically have permission to use data for other purposes |
| **System/application owner** | Ensuring systems processing/storing data operate per requirements | Implements app controls, releases, availability, and incident response | Does not decide all business policies for data passing through the system |
| **Data product owner** | Value and lifecycle of a data product | Quality, SLA, consumers, version/data contracts | Does not replace the source data owner or privacy obligations |
| **Information/security owner** | A role an organization may define close to data owner | Classification and control requirements per policy | Do not assume identical role titles mean the same thing across organizations |
| **Risk owner** | Accountable for residual risk treatment plans per delegation | Accepts, mitigates, avoids/transfers risk within authority | Not every data owner has authority to accept risk above thresholds |
| **Security/GRC/CISO** | Sets policy, supports risk assessment, evaluates, and monitors | Baselines, assurance, findings, escalation | Does not replace the business owner in deciding data usage purposes |
| **Privacy/Legal/DPO where applicable** | Interprets and oversees personal data obligations per organization/law | Advises on roles, purposes, retention, data subject rights | Must not be equated with data owner or data controller |
| **Data subject** | Individual to whom personal data relates | Exercises rights protected under applicable law | Not an internal "data owner" in the RACI sense |
| **Data controller/processor** | Legal roles regarding determining purposes/means and processing data under specific frameworks | Allocation of responsibilities and obligations with partners | Should not be translated one-to-one into data owner/data custodian |
| **Assessor/auditor** | Verifies claims/controls within assigned scope | Evaluates evidence, tests, reports findings | Cannot turn a failing result into pass merely because an owner agrees |

**A critical boundary:** under personal data protection legal frameworks, *controller* and *processor* are legal roles with specific definitions and consequences that may vary by law and processing activity. **Data owner** here is an internal governance title. The two role systems may relate, but do not replace each other.

### 3.1. Illustrative Scenario

A learning platform uses a cloud provider to store its grade database:

- The Academic Business Owner may be the **data owner** for academic results.
- DBA/Cloud Platform acts as the **data custodian** within technical operations scope.
- The Learning API team is the **application owner** for read/write grade flows.
- Privacy/Legal evaluates **obligations** when personal data is processed.
- The Risk owner approves residual risk within **authority**.
- The Cloud provider has **separate service responsibilities** defined by contract and the shared responsibility model.

If the data owner approves a group of instructors to view grades, the backend must still check **permissions per class/learner**, rather than simply granting full-DB read access to the instructor group.

## 4. Why Data Must Have a Clearly Designated Owner

### 4.1. Ownerless Data Creates Decision Gaps

When no one is accountable:

- Data is retained "in case it's useful later" without purpose, retention period, or classification.
- IT staff do not know who can approve access to sensitive records.
- Granted permissions are not reviewed after users change positions.
- Export files and derived datasets remain in object storage with no deletion plan.
- Datasets are shared with vendors without clarifying data boundaries and obligations.
- Data incidents lack someone to determine impact, priority, and communication contacts.
- Audits gather configurations yet lack business criteria to conclude "appropriate access."

### 4.2. Unclear Ownership Leads to Overlapping Responsibilities

A data lake holds learner, payment, and customer support data. If Data Engineering is treated as the "owner of everything" because they run the pipeline, they may be forced to make decisions **concerning business purpose and sensitivity** where they lack authority. Conversely, if Product claims ownership, operational and privacy duties may be overlooked.

The solution is to **separate data ownership from custody, system ownership, and legal roles**, while clearly specifying who holds final accountability for each decision type.

### 4.3. Ownership Is a Prerequisite Supporting Assurance

An auditor may ask: "Why is the support team allowed to read learner contact details?" A credible answer must trace back to:

1. **Business purpose and requirements** established by the data owner.
2. **Data classification** and applicable obligations.
3. **Access rules** by role, action, object, and time.
4. **Approvals and provisioned entitlements** following proper process.
5. **Actual runtime controls** deployed.
6. **Test/log/review evidence** showing the control operates.
7. **Exception/risk records** if deviations exist.

An owner name in a spreadsheet only supports step one; it does not prove the following six steps.

## 5. Foundations of Data Ownership: Objectives, Data, Risk

A data owner must understand **their data** before issuing protection requirements.

### 5.1. Discovery Questions

1. What does the data represent, and where is it created and collected?
2. Who are the creators, who are legitimate users, and who could be impacted?
3. Does it contain personal data, trade secrets, academic results, or system security information?
4. How does the data affect **confidentiality, integrity, and availability**?
5. Is the data aggregated, inferred, transformed, used for model training, or reused?
6. Which systems, tenants, services, storage, backups, data lakes, and partners does it traverse?
7. How long is the data needed, and when is it archived or deleted?
8. What consequences could an improper change cause to users, operations, and contractual obligations?
9. Who decides sharing and who enforces permissions?
10. What information remains unclear and requires investigation prior to approval?

### 5.2. How Data Ownership Differs from Risk Ownership

The data owner is accountable for **clarifying data requirements and impact**. The party authorized to accept residual risk may be the data owner or a higher tier, depending on risk governance.

For instance, a data owner may assess that sharing learner profiles with a new analytics system increases data exposure impact. If the risk exceeds delegated thresholds, they must not self-accept it merely because they own the dataset; **escalation** to the proper authority and consultation with Privacy/Legal (where applicable) are required.

### 5.3. CIA and Beyond CIA

| Attribute | What the Data Owner Must Define | Example |
|---|---|---|
| **Confidentiality** | Who may know the data and disclosure limits | Individual grades are not displayed to unauthorized parties |
| **Integrity** | What makes data accurate and who may alter it | Only assigned instructors update grades through the workflow |
| **Availability** | When data must be ready; at what level it must recover | Exam schedules or grades must be accessible during publication windows |
| **Authenticity/provenance** | Are creation/modification sources and system sources verified? | Grades are generated via a controlled grading workflow |
| **Accountability** | Can key changes and decisions be traced? | Record who modified grades, timestamp, reason, approval |
| **Privacy/purpose limitation** | Is personal data processed strictly for valid purposes and conditions? | Do not automatically use submissions to train new models |
| **Data quality/fitness for use** | Completeness, formatting, timeliness, and consistency rules | Summary grades contain no duplicate records or wrong semesters |
| **Resilience** | Maintain recovery and portability when dependencies fail | Perform restore tests for gradebooks and submission files |

**Security assurance** primarily evaluates protection objectives and controls, yet may require quality/lineage evidence because corrupted data impacts integrity and business decisions.

## 6. Data Classification as a Key Governance Duty

### 6.1. What Is the Goal of Classification?

Classification guides selecting controls commensurate with impact if security is lost. Tiers may be defined by the organization, for example:

| Illustrative Tier | Characteristics | Expected Handling |
|---|---|---|
| **Public** | Approved for public release | Control integrity and publication authority |
| **Internal** | Supports internal work; disclosure causes limited impact | Need-to-know access, sharing controls |
| **Confidential** | Sensitive information or significant impact upon disclosure | Specific permission scoping, storage/transit protection, appropriate audit |
| **Restricted** | Data/assets with severe impact if disclosed or altered | Stronger controls per baseline, thorough review, export limits, and monitoring |

This is an **illustrative internal classification scheme**, not a universal classification mandate prescribed by a single standard for every organization. A dataset may carry multiple dimensions such as confidentiality level, integrity requirement, recovery time, and a personal data flag.

### 6.2. What Does the Data Owner Do?

- Determine the business meaning and impact of the data.
- Propose or approve classification per assigned policy.
- Reconcile actual data against metadata/data dictionaries.
- Document sharing rules and minimum applied safeguards.
- Request re-evaluation when new data, new purposes, or new processing technologies emerge.
- Ensure classification authority **does not override** mandatory legal or contractual conditions.

### 6.3. When a Dataset Contains Multiple Data Types

An export file combining learner grades, emails, names, and support notes may carry higher impact than individual fields alone. The data owner and Privacy/Security must determine the **classification of the combined output**, avoiding treating each field as "low sensitivity" and permitting full export.

A statistical dataset labeled "anonymous" is not guaranteed to resist re-identification if indirect identifiers, overly small filters, or auxiliary data exist. Downgrading classification requires an appropriate methodology and evaluation; **renaming fields or hashing IDs does not automatically create anonymous data**.

## 7. Data Inventory and Owner-Assigned Data Catalog

### 7.1. Minimum Catalog Entries

A data ownership register may record:

- **Data domain ID**, dataset ID, name, and description.
- Accountable **data owner**, backup owner, and role-based contact details.
- **Data steward/custodian/system owner** and relevant technical teams.
- **Source of truth** and originating data sources.
- **Data classification** and personal/sensitive data categories, if any.
- Approved **business purposes**; prohibited uses or uses requiring review.
- **Systems/tenants/environments** storing or processing it; data lake, object storage, and backup locations.
- **Data subjects** or affected parties where appropriate.
- Key **data consumers, recipients, and vendors/subprocessors**.
- **Retention, archival, deletion rules** and related obligations.
- **Access policies**, control mappings, and key tests.
- **Owner review dates, change triggers, approvals, exceptions, and findings**.

Do not place secrets or full PII into the catalog solely to define ownership. The catalog should describe metadata and source references under appropriate permissions.

### 7.2. Orphaned Datasets

An orphaned dataset is a dataset lacking a clear accountable owner or whose owner left the role without a replacement. They can be uncovered via catalogs, storage inventories, data warehouse queries, ETL pipelines, repositories, and cloud billing.

Upon discovery:

1. Identify the source system, contents, sensitivity, and access paths.
2. Assign an **interim custodian/quarantine owner** and restrict access if needed.
3. Locate the business domain and management level authorized to appoint a data owner.
4. Record the decision, classification, retention, and existing permissions.
5. Review actors who used the data while it lacked an owner.
6. Enroll the dataset in a review program or decommission/delete it per process if no valid purpose remains.

Do not immediately delete ownerless data upon discovery without checking **business integrity, retention obligations, backups, and ongoing investigations**.

### 7.3. Who Owns Derived Data?

For example, Learning Analytics produces a **dropout risk score** from learning history and grading data. Derived data may reveal new sensitive insights. A data product owner may be needed for the analytics output, yet source ownership and related legal responsibilities **do not vanish** simply because data was ETL'd into another table.

Policies should specify inheritance of **classification, use restrictions, retention, and approvals**, along with reviews when processing purposes change.

## 8. Data Flow, Lineage, and Trust Boundaries

Protection for a dataset cannot be approved without knowing where it goes.

### 8.1. Sample Data Flow

~~~mermaid
flowchart LR
    L["Learners / Instructors"] --> API["Learning Java API"]
    API --> DB[("Operational Database")]
    DB --> EVT["Event/ETL Pipeline"]
    EVT --> DW[("Analytics Warehouse")]
    DW --> SAAS["Analytics Vendor"]
    API --> JOB["Export Queue/Worker"]
    JOB --> OBJ[("Private Object Storage")]
    DB --> BAK[("Protected Backup")]
    API --> LOG["Audit Logging"]
    OBJ --> LOG
~~~

The data owner must identify:

- Authoritative **creation/modification points** of data.
- Where data can be **replicated, cached, exported, backed up, aggregated, or transformed**.
- **Trust boundaries**: client-server, tenant, app-worker, organization-vendor.
- Who enforces **object-level authorization**, who manages keys/storage, and who is responsible for deletion.
- Which **approval workflow** is triggered when usage purposes change.
- Whether derived copies update accurately and remain traceable if source data is corrected.

Data flow diagrams aid threat modeling; they **do not prove on their own** that security controls operate properly. They must be reconciled with runtime configurations, pipeline inventories, permissions, tests, and logs.

### 8.2. Lineage and Accountability

**Data lineage** describes source relationships, transformations, locations, and destinations of data. It supports impact assessment: "If a grade file is found to have been accessed without authorization, which downstream datasets and vendors also received copies?"

The data owner typically answers **why data is used, whether usage is permitted, and what the impact is**, while data stewards/custodians/engineering provide **evidence of actual paths and safeguards**.

### 8.3. Point-in-Time Snapshots Do Not Replace Cross-Period Evidence

An architecture diagram approved two quarters ago may omit a new vendor, a legacy batch pipeline, or recently added object storage. Maintain **data flow versioning**, change review triggers, and verification against live paths proportional to risk.

## 9. Assigning and Transitioning Data Ownership

### 9.1. Assigning by Data Domain and Authority

A recommended process:

1. Identify the **data domain/dataset and intended purpose**.
2. Determine the business unit authorized to make decisions.
3. Appoint **one accountable data owner** for each critical decision, with a designated delegate for absences.
4. Document boundaries with system owners, data stewards, IT custodians, and Privacy/Security.
5. Confirm classification, access policy, data quality, retention, and risk treatment.
6. Assign evidence sources, review schedules, and change triggers.
7. Create the data register, maintain versions, and notify implementing teams.
8. When ownership transfers, hand over **open findings, exceptions, approvals, vendor data flows, and pending decisions**.

One person may own multiple datasets; there is no need to create excessive job titles. What matters is **never leaving critical decisions unowned**.

### 9.2. When Two Business Units Share Usage

Training Operations owns grading rules; Learner Support wants partial data access to assist learners. Both do not necessarily become co-equal owners of the dataset. You can define:

- **Accountable data owner** of the grading domain.
- **Consumer/business purpose owner** for the support workflow.
- **Custodian/Engineering** implementing field and permission limits.
- **Privacy/Legal** reviewing purpose, processing basis, and obligations.
- **Risk owner** deciding exceptions/residual risk per delegation.

If an organization chooses cross-departmental co-ownership, it must specify **conflict resolution mechanisms, final approver, and escalation rights**; "everyone can approve" is unacceptable because no one takes accountability.

### 9.3. Ownership Changes with Product Transitions

When a product team disbands or a dataset transfers to another unit, hand over **decision rights and obligations**, not just update the owner's email in a catalog. Review audit schedules, data SLOs, retention, shared data, prior approvals, and open findings.

## 10. RACI for the Data Lifecycle

R = Responsible, A = Accountable (per delegation), C = Consulted, I = Informed.

| Activity | Data owner | Data steward | Custodian/Engineering | Security/GRC | Privacy/Legal | Risk owner |
|---|---|---|---|---|---|---|
| Usage purpose and scope | A/R | C | C | C | C | I |
| Data classification per policy | A | R (supports) | C | C | C | I |
| Schema, lineage, metadata design | C | A/R (assigned governance) | R (technical) | C | C | I |
| Business access requirements | A/R | C | C | C | C | I |
| Implement authorization/IAM | C | C | A/R | C | I | I |
| Owner access review | A/R (business need) | R (coordinates) | R (provides effective access) | C | C | I |
| Design/verify encryption, backup | C (objectives) | I | A/R | C | C | I |
| Share data with vendor | A (purpose & scope) | R (coordinates) | R (integration) | C | C (obligations) | I or A (when risk decision needed) |
| Decide residual risk above baseline | C or R (proposes) | C | C | C | C | A |
| Remediate technical findings | C (impact/priority) | R (metadata mgmt) | A/R (relevant systems) | C/retest | C (if applicable) | I |
| Independent assurance conclusion | C | C | C | A/R (or separate assessor) | C | I |
| Archive/delete per obligations | A (policy/purpose) | R (tracks) | R (executes) | C | C | I |

This table is an **example**, not a standard mandate. The organization must designate a clear **A** person or tier for each actual activity. When security assurance is independently evaluated, the party building a control and the party concluding on that control should not be treated by default as the same role.

## 11. Approval Authority Does Not Equal Execution Authority

### 11.1. Business Decisions vs. Security Enforcement

A data owner may approve a business need: "Instructors of class 42 may view class 42 gradebooks for grading and publication." Engineering must translate this into **authorization rules** in the backend, workers, and download endpoints, while the IAM team may provision relevant permission groups.

**Data owners must not directly grant database admin access** to end users without proper authorization and policy flow. An email saying "data owner approves" is only the approval piece, not evidence of secure runtime access.

### 11.2. Decision Matrix

| Actor | Action | Data Object | Allowed Conditions | Must Be Denied |
|---|---|---|---|---|
| Learner A | View grades | A's grades | Valid account, data published per rules | Another learner's grades |
| Instructor of class 42 | Enter grades | Class 42 | Assigned and within allowed window | Class 43 or locked classes |
| Support staff | View contact | Contact records in support scope | Assigned ticket/duty, permitted fields | Restricted grades/notes without permission |
| Report worker | Read data | Approved dataset in export job | Job has verified scope and worker enforcement | Reading out-of-scope classes |
| Data analyst | Use data | Approved aggregated dataset | Appropriate purpose and duration, controlled access | Accessing raw PII when unnecessary |
| Vendor | Receive events | Contractually permitted fields | Scoped API token, required terms | Other data or processing for new purposes |
| Platform admin | Manage infra | Storage/DB | Per job duty and privileged process | Using data personally or exceeding duties |

Data owner policies provide **inputs** to permission rules; application authorization must enforce from **trusted identity/entitlement sources**, not from a client-declared parameter.

### 11.3. Reviewing Existing Access

An approval granted during provisioning **is not valid indefinitely**. The data owner or delegate must verify whether permissions still align with purpose, data, and time; custodians supply **effective permissions**, access histories, and grants from groups, local accounts, cloud roles, or SaaS. Review cadence depends on classification and permission churn.

If a data owner confirms "no longer needed" yet IAM has not revoked access, the control has not met **implementation/operating requirements**. Target acknowledgment and verification of access removal are required.

## 12. Data Owners and Confidentiality Protection Requirements

### 12.1. Risks to Consider

- **Cross-object/cross-tenant access** via APIs.
- **Overly broad reports** exporting data across multiple classes.
- **Sharing file links** beyond authorized boundaries.
- **Operator/vendor privileges** exceeding business duties.
- **Leaking sensitive data into logs, caches, or analytics systems**.
- **Exporting data into test environments** lacking equivalent protection.
- **Exposing backup copies or long-retained data**.
- **Re-identification risks in aggregated data** if anonymization design is insufficient.

### 12.2. Verifiable Requirements

A data owner may require:

1. Only authorized roles and business relationships may access classified data.
2. Authorization must check **actor + action + object + tenant + state** on the server.
3. Exported datasets must contain the **minimum fields** for the approved purpose.
4. Files/copies in storage cannot be read via unauthorized paths.
5. Appropriate logging/auditing exists for sensitive actions without storing secrets or excessive PII.
6. User, vendor, and service identity permissions are reviewed according to risk.
7. Tokens, secrets, and data in transit/at rest are protected commensurate with classification.
8. Capability exists to revoke permissions or cut off sharing flows during an incident.

Each requirement needs a **control owner, enforcement point, test, evidence, and criteria**. A line reading "Confidential data must be protected" is insufficient if no one knows which configurations to check or how.

## 13. Data Owners and Integrity / Reliability Requirements

Not all data risks involve disclosure. Incorrect grade changes can harm learner rights even when no unauthorized party reads the data.

### 13.1. Integrity Protection Questions

- Who is the **authoritative** source for a value?
- Which business rules determine **valid** data?
- Who is allowed to **modify** it and when?
- Are approvals, signatures, or reconciliations required for critical operations?
- If multiple services write concurrently, how are conflicts and ordering handled?
- Are migrations, batch processing, ETL, and replay/duplicates controlled?
- Are before/after logs, versioning, and change-source traceability captured?
- Is there a way to detect, correct, notify, or rollback corrupted data?

### 13.2. Integrity Controls Go Beyond Input Validation

Academic results example:

| Risk | Suggested Control | Verification |
|---|---|---|
| Student submits a request to alter grades | Authorization and workflow checks | Negative tests and DB side effects |
| Entering grades outside allowed grading windows | State machine and time-window policy | Boundary tests, approval records |
| ETL duplicates grade records | Idempotency and appropriate identifier keys | Reconciliation, duplicate tests |
| Two conflicting grade versions exist | Source of truth and versioning/lineage | Before/after checks, comparison |
| Migration drops several learners | Migration integrity checks | Row-level counts, sampling, scoped checksums |
| Admin modifies grades and deletes audit logs | Separation of duties, audit protection | Privileged tests, log integrity checks |

A data owner can **set business criteria** ("no official grade may change without an audit trail and authority"), while code, database constraints, and telemetry must be implemented and assessed by engineering teams.

## 14. Availability, Backup, and Disaster Recovery from a Data Ownership Perspective

A data owner must know the **impact of data unavailability** and appropriate recovery levels. Successful backup jobs alone do not prove a critical dataset can be fully restored.

### 14.1. Decisions Needed

- Which data is **critical**, and which business dependencies rely on it?
- What are the **RPO** (acceptable data loss) and **RTO** (recovery time objective) per BIA/risk?
- Are there requirements to restore the exact version, preserve relationships, integrity, and audit trails?
- Do backups contain the right dataset scope and required decryption keys?
- Could recovery be needed due to ransomware, cloud region outage, or operator error?
- Who approves restoring older data when there is risk of overwriting newer records?
- How should data past its retention period be handled inside backups?
- Which scenarios have been rehearsed and what remains unproven?

### 14.2. Evidence for Claims

**Claim:** "In-scope official academic results are recoverable within approved thresholds."

**Required evidence:** Dataset inventory, RPO/RTO from the business owner, backup configurations, permissions and keys, restore test results, actual recovery duration, post-restore completeness/integrity reconciliation, test condition limitations, and findings.

A successful backup snapshot without a restore test only partially supports the claim. When an actual restore is needed, the data owner clarifies the **data point and acceptable loss level** within authority; Operations executes per the approved runbook.

## 15. Usage Purpose, Retention, and Personal Data Obligations

### 15.1. Data Owners Cannot Unilaterally Authorize Every Usage

For personal data, the organization may have to satisfy lawfulness, transparency, purpose limitation, collection limitation, protection, individual rights, and vendor management requirements depending on **laws, contracts, data types, and processing activities**. The data owner is the business point of contact, but does not replace legal roles defined by applicable regulations.

Example: Learning Product wants to send learners' free-form essays to an AI analytics tool to "improve experience." The academic results data owner must check:

1. Does the new purpose fall within **approved purposes**?
2. Is full original text needed or only non-identifying features/aggregates?
3. Do the texts contain personal data or sensitive information?
4. What processing bases/conditions, notices, contracts, and data subject rights apply?
5. How does the vendor store, reuse, train on, share, and delete data?
6. Is there capability to halt processing or revoke permissions when required?
7. Must derived models, outputs, and re-identification risks be checked?
8. Who holds authority to make the decision after privacy/security assessment?

Do not slap an "analytics" label on data and assume every dataset can be used for any objective. **Each new purpose can alter risk, legal requirements, and the control baseline.**

### 15.2. Owner-Backed Retention Schedules

Retention periods should reflect **purpose, obligations, and genuine business need**. Keeping records indefinitely "just in case" increases risk across production, data lakes, logs, backups, and vendor systems.

| Illustrative Data Type | Retention Questions | Coordinating Roles |
|---|---|---|
| Active learner profiles | How long needed to deliver the service? | Academic data owner, Privacy |
| Graduation/certificate records | Are there academic record retention obligations? | Data owner, Legal/Records Management |
| Learner profile access logs | How long needed for investigation/audit, and is PII excessive? | Security/SecOps, data owner, Privacy |
| Temporary export files | When do files and download links expire from need? | Business owner, Platform |
| Backup copies | How do retention cycles affect restore and deletion capabilities? | Operations, Security, Privacy |
| Test data | Are real data copies needed? When are they deleted? | Engineering, data owner, Privacy |
| Data at vendors | Duration, deletion/return mechanisms, and subprocessors? | Vendor owner, Legal/Privacy |
| Derived datasets | New purpose, sensitivity, and lifespan? | Data product owner, source data owner |

This is a set of **questions**, not a mandatory retention table. The organization must establish practical rules and **document exception scopes** when copies must be retained due to mandatory obligations or legal holds.

### 15.3. Retention Differs from Deletion

A record disappearing from the UI does not mean it has been deleted from warehouses, caches, vendors, logs, or backups. Distinguish:

- **End of purpose:** Data is no longer needed for the original activity.
- **Archive:** Moved to a controlled different access scope and purpose.
- **Retention obligation:** Data must be retained under applicable conditions with restricted access.
- **Deletion/anonymization:** Data removed or transformed per approved requirements and methods.
- **Legal hold:** Deletion suspended for specified data under a valid process.

The data owner provides or decides business justification and coordinates with obligation managers; **custodians execute and confirm results**, and assessors inspect evidence. Never declare "all copies deleted" based solely on one database row deletion command.

## 16. Sharing Data with Partners and Vendors

### 16.1. Data Sharing Is a Conditional Risk Decision

A data sharing request must examine:

- **Who receives it?** Organization, vendor, subprocessor, users in another tenant.
- **Why is it needed?** Business purpose and processing limits.
- **Which data?** Dataset, fields, granularity, time window.
- **How?** API, file transfer, stream, webhook, warehouse share.
- **Where and for how long?** Storage/processing region, retention period, backups.
- **What controls?** AuthN/AuthZ, encryption, minimization, logging, quotas, incident contacts.
- **Upon termination?** Sever transfer, revoke tokens, return/delete data per obligations.
- **Who decides?** Data owner, risk owner, and Legal/Privacy per delegation.

### 16.2. Data Sharing Agreements and Contracts

Recipients may require terms covering usage purpose, security, permission limits, subcontractors, incident notification, audit cooperation, retention period, deletion, and termination assistance. **Internal data owners can confirm business-permitted scope**, but do not replace Procurement/Legal when contractual or other obligations must be fulfilled.

A signed agreement proves **commitment** only. To evaluate effectiveness, inspect **actual payloads**, OAuth/API scopes, tenant configurations, transfer logs, and in-scope vendor evidence.

### 16.3. Example of Overly Broad OAuth Permissions

A learning progress analytics vendor only needs aggregated fields, yet its token is granted permission to read all learner profiles. This can be a **least privilege control failure** even if the vendor holds strong assurance reports.

Actions to consider:

1. Narrow purpose and data contract per the data owner.
2. Restrict API scopes and dataset exposure at the source.
3. Test that the token cannot read out-of-scope objects/endpoints.
4. Review copies transmitted prior to permission tightening.
5. Record finding, impact, remediation timeline, and retest.
6. Review permissions when the vendor introduces new subprocessors or features.

### 16.4. Sharing Data Does Not Transfer Full Ownership

The Consumer Analytics team may own a dashboard and derived data SLAs, yet must still respect **source classification and purpose limitations**. Contracts, data lineage, and mechanisms for handling source policy changes must be designed upfront to prevent conflicts once data replicates across teams.

## 17. Derived Data, Data Products, and AI Models

### 17.1. Decision Authority at Each Layer

A pipeline:

~~~mermaid
flowchart LR
    A[("Source Grades and Progress")] --> B["ETL and Data Checks"]
    B --> C[("Analytics Dataset")]
    C --> D["Feature Preparation"]
    D --> E["Predictive Model"]
    E --> F[("Predictions for Academic Advising")]
    A -. "Data owner: Academic Affairs" .-> O["Source ownership and policy"]
    C -. "Data product owner" .-> P["Derived quality/SLA/purpose"]
    F -. "Business purpose owner" .-> Q["Rules for using predictions"]
~~~

The diagram illustrates responsibility separation. **Never assume** derived data is less sensitive than the source; inferred outputs can sometimes expose sensitive insights or create greater impact.

### 17.2. Rules to Define

- What **use restrictions** may the source data owner impose on derived outputs?
- Who validates new purposes and impacts on affected individuals?
- When the source dataset changes or must be deleted, how are derived data and models handled?
- Are provenance, input quality, bias, or relevant prediction errors checked?
- Who decides to feed predictions into a business action?
- Are permissions restricted for training data, inference logs, and model artifacts?
- When aggregated data is re-identified or combined with other sources, what protection triggers activate?

### 17.3. Data Ownership Does Not Transfer by Folder Name

If a dataset is copied from an "academic" folder to an "analytics" folder, residing in storage managed by Analytics **does not automatically transfer business/legal accountability**. Owner changes must be recorded per policy with approval and obligation handover; lineage and metadata must reflect the source and changes.

## 18. Data Ownership in SDLC and Architecture Changes

### 18.1. Application Changes Can Alter Data Risk

Whenever adding an API, table, event, AI feature, export, vendor, or backup, check **which data owners are affected**.

| Activity | Data Owner Question | Evidence to Link |
|---|---|---|
| Add field to user profile | Is the new field necessary and aligned with purpose? | Data dictionary, privacy/security review |
| Open new reporting API | Who may view each class/tenant/field? | Authorization requirements, negative tests |
| Build data lake | Which data is copied, and who manages lineage? | Data flow, data catalog, access design |
| Add event or webhook | Does the payload leak unnecessary PII? | Event schema, payload test, vendor scope |
| Data migration | Are any records lost, duplicated, or corrupted? | Mapping, counts, reconciliation, rollback |
| Spin up test environment | Is real data used, and who is permitted? | Test-data policy, anonymization assessment |
| Modify retention | Can copies/backups/vendors enforce it? | Retention schedule, deletion tests |
| Change assessment schema | Which metric is authoritative, and who approves? | Versioned data contract, quality checks |
| Onboard AI vendor | New purpose, data, model, and obligations? | Risk assessment, legal/privacy review, contractual requirements |

### 18.2. Data Contracts and Control Requirements

A **data contract** can define schema, owner, semantics, allowed consumers, classification, quality expectations, change compatibility, and error handling between producer and consumer. A data contract **does not replace** legal contracts or access policies; it codifies the conditions the data owner requires technically.

For example, a schema change flipping "grade" status from provisional to official without notifying consumers can corrupt business integrity. Approval/versioning and downstream condition testing are required.

### 18.3. Release Conditions Involving the Data Owner

A release exporting sensitive data externally may need to demonstrate:

1. Data flow and purpose have been reviewed.
2. Classification is updated for new data.
3. Authorization and data minimization meet criteria.
4. Contractual/privacy obligations are reviewed where applicable.
5. Tests and evidence are tied to the build/artifact/deployment.
6. Remaining findings/risks are remediated or approved within authority.
7. Logging, incident response, flow kill-switches, and offboarding exist.

Avoid turning every minor change into heavy manual approval. Establish **risk-based triggers**: changing purpose or recipients always demands deeper review than an internal formatting change that does not affect semantics or permissions.

## 19. Incident Response: Role of the Data Owner During a Data Incident

### 19.1. What Does the Data Owner Contribute?

Upon an alert of unauthorized access to learner data:

- Identify the **dataset and business impact level**.
- Clarify who the data belongs to, its purpose, sensitivity, and valid usage scope.
- Help identify affected user groups and business processes.
- Confirm priorities for containment/integrity restoration.
- Coordinate with Privacy/Legal to understand applicable obligations.
- Coordinate with Engineering and Incident Response to check downstream systems and third parties.
- Propose service recovery conditions or export restrictions while evidence is incomplete.
- Update data policies/controls from post-incident lessons learned.

**The data owner does not independently declare an event a "data breach" under law** or decide external notifications without relevant authority/expertise. CISO/IR, Legal/Privacy, and leadership hold responsibility per the approved process.

### 19.2. Coordination Flowchart

~~~mermaid
flowchart TD
    A["Data access / corruption alert"] --> B["Security/IR verifies indicators"]
    B --> C["Custodian/Engineering preserves evidence, contains impact"]
    B --> D["Data owner defines scope and impact"]
    D --> E["Privacy/Legal assesses obligations if applicable"]
    C --> F["Investigate source, copies, downstream"]
    E --> G["Notification / response decisions per authority"]
    F --> H["Fix + retest + data checks"]
    G --> H
    H --> I["Reassessment, residual risk, update controls"]
~~~

### 19.3. Scenarios Without Complete Logs

If an export API previously permitted cross-class access yet logs are incomplete, you cannot conclude whether data leaked solely from the **absence of records**. You must:

- Verify the vulnerability scope and potential exposure window.
- Assess log completeness, integrity, and cross-referencing options from other sources.
- Inspect actual files/jobs/responses, recipients, and downstream copies.
- Distinguish **proven data exposure**, **unknown**, and **no evidence observed**.
- Feed the uncertainty level into risk/incident decisions.

The data owner supports impact assessment; technical and obligation conclusions require the appropriately authorized teams.

## 20. Data Ownership Assurance: Proving the Role Is Effective

### 20.1. From Owner Name to Assurance Claim

A claim may read:

> **Within the scope of critical data domains on the learning platform and the specified assessment period, each domain has an approved accountable owner with defined classification and usage/protection requirements; key permissions and sharing flows are verified against approved criteria, and exceptions and unremediated findings are explicitly documented.**

Avoid writing "all organizational data is completely secure." Good claims specify **scope, period, controls, and uncovered areas**.

### 20.2. Claim-Argument-Evidence

**Claim:** The "academic results" data domain is governed and protected per approved requirements across production API, database, worker, and export storage.

**Argument:**

1. The domain, assets, classification, and purpose are defined by the data owner.
2. In-scope data flows and copies are inventoried and linked to owners.
3. Data access/export/modification/retention requirements have specific test criteria.
4. Engineering/Platform enforce authorization, storage protections, logging, backups, and selected controls.
5. Security/QA evaluate behavior and evidence across design, implementation, and operating effectiveness.
6. Findings and residual risks are tracked/resolved under authority.
7. Change triggers prompt reassessment when purpose, data flows, or permissions shift.

**Evidence:**

- Versioned and approved data ownership register.
- Data classification and data dictionary, lineage/data flows.
- Security requirements, threat models, use/abuse cases.
- IAM/data access reviews, approval records, and effective permissions.
- API negative tests, export job/file tests, runtime configs.
- ETL/data quality checks, restore tests where relevant.
- Vendor data-sharing records, contract/retention controls.
- Audit log health, incident/finding/retest history.
- Assessment report with scope, period, limitations, and reviewer.

### 20.3. Three Verification Layers

| Layer | Question | Example Evidence | Cannot Be Inferred |
|---|---|---|---|
| **Design effectiveness** | Has the data owner set objectives, classification, and controls aligned with risk? | Risk assessment, policy, data flow, approval | Does not prove proper implementation |
| **Implementation effectiveness** | Do rules and controls actually exist along in-scope paths? | IAM/config, code, schema, tests in specified environment | Does not prove stability across the period |
| **Operating effectiveness** | Did ownership, approvals, access reviews, retention, and monitoring work properly during the period? | Access review records, logs, sampled changes, deletion/recovery tests | Does not prove out-of-scope parts or missing-log paths |

Signing a data policy approval belongs to governance/design evidence; it **does not replace** verifying whether production data is properly accessed or deleted on schedule.

### 20.4. Traceability Chain

~~~mermaid
flowchart TD
    A["Data domain + accountable owner"] --> B["Purpose, classification, obligations"]
    B --> C["Risk scenarios and data requirements"]
    C --> D["Controls + technical owners"]
    D --> E["Test/evidence: API, storage, access, retention"]
    E --> F{"Passed within scope and period?"}
    F -->|"Yes"| G["Scoped assurance claim"]
    F -->|"Failed"| H["Finding -> remediation -> retest"]
    F -->|"Missing evidence"| I["Evidence request / scope gap"]
    H --> D
    I --> E
    G --> J["Residual risk / decision under proper authority"]
    J --> K["Monitoring + reassessment triggers"]
    K --> B
~~~

## 21. Evidence Standards and Testing for Data Owner Controls

### 21.1. Required Evidence Attributes

| Criterion | Question | Insufficient Example |
|---|---|---|
| **Relevance** | Does evidence prove the right policy and data claim? | Encryption policy used to prove class-level authorization |
| **Completeness** | Are datasets, copies, downstream, and tenants covered? | Inspecting only the operational DB while ignoring the data lake |
| **Scope** | Which data, environments, and actors are evaluated? | Testing in staging while claiming production |
| **Freshness/period** | Are data and decisions still valid within the period? | Old classifications from before PII was added |
| **Provenance** | Who generated it, from what source, tool, and query? | An export file with unknown origin |
| **Integrity** | Can unauthorized alterations be checked? | A review spreadsheet edited without history |
| **Reliability** | Are collection sources and systems trustworthy? | A scanner missing untagged buckets |
| **Representativeness** | Is the sample valid for the conclusion? | Selecting only a few successful requests |
| **Repeatability** | Can someone else cross-check and rerun it? | Staff saying "we already checked it" |
| **Confidentiality** | Does the evidence leak the very data needing protection? | Attaching the full learner list to a public ticket |

### 21.2. Illustrative Test Matrix

| Test ID | Data Owner Requirement | Check Performed | Expected Result | Evidence |
|---|---|---|---|---|
| DO-01 | Critical domains have owners | Reconcile catalog against actual domain list | No unowned critical domains; exceptions assigned | Catalog, approval, exception |
| DO-02 | Classification reflects data | Sample datasets by risk, inspect schema/payload | Accurate classification and aligned controls | Dictionary, controlled payload |
| DO-03 | Unauthorized parties cannot read grades | Instructor of class 42 requests class 43 data | Deny, no data-leak side effects | API test, job/file trace |
| DO-04 | Bulk export includes only approved fields | Compare export schema and data contract | No out-of-scope fields exported | Payload/schema diff |
| DO-05 | Vendor data within contractual scope | Review IAM/OAuth, test APIs | Token cannot read out-of-scope data | Token scope, negative test |
| DO-06 | Departed accounts revoked | Reconcile leaver events against effective permissions | Access ends per policy and SLA | IAM export, access test |
| DO-07 | Official data not altered outside workflow | Attempt update with invalid role/state | Deny and no DB modification | Test, change/audit log |
| DO-08 | Dataset is recoverable | Restore test with integrity check | Meets approved RPO/RTO and completeness | Restore report, comparison |
| DO-09 | Retention-expired data is handled | Sample and verify deletion/valid hold | No out-of-policy data; exceptions documented | Deletion, backup/vendor evidence |
| DO-10 | New data flows are reviewed | Inspect releases adding webhooks | Approvals and controls exist before data transfer | PR, assessment, runtime test |
| DO-11 | Data owner changes are handed over | Check ownership transitions | New owner receives open findings/approvals | Change record, review |
| DO-12 | Sensitive data telemetry works | Synthetic event containing no real PII | Logs/alerts route to proper path and owner | Event, SIEM rule/ticket |
| DO-13 | Derived data maintains purpose limits | Review lineage/data products | Derived outputs have owner, scope, and policy | Data contract, lineage |
| DO-14 | Terminated vendor has no ongoing flows | Revoke tokens and stop scheduled jobs | No new exports; legacy data handled per agreement | Revoke test, job logs, vendor record |

A pass cannot be concluded merely because a test ID exists. **Datasets, timestamps, actual results, build/config, scope, reviewer, and limitations** are required.

### 21.3. Conclusion Categories

- **Pass / supported:** Control meets criteria within scope/period and evidence is sufficient.
- **Fail / unsupported:** Verified deviation exists; a finding must be recorded.
- **Insufficient evidence:** Missing sources, coverage, tests, or unreliable data; must not be treated as pass.
- **Not applicable:** Requirement does not apply to scope with justification and review triggers.
- **Exception/accepted residual risk:** Separate governance decision; **never turns a failed test into a pass**.

When a specific audit framework uses different statuses, the organization must follow that program's rules rather than applying an arbitrary vocabulary.

## 22. Sample Data Ownership Register Linked to Assurance

Below is **illustrative YAML** for a domain; it does not reflect real data or verified evidence.

~~~yaml
domain_id: DATA-ACADEMIC-RESULTS
name: "Academic Results"
description: "Grades, submission status, and academic outcomes"
accountable_data_owner:
  role: "Academic Business Owner"
  approval_reference: "Internal governance decision - placeholder"
backup_owner:
  role: "Academic Operations Manager"
data_steward:
  role: "Academic Data Steward"
custodians:
  - "Learning Backend Team"
  - "Database and Cloud Operations"
system_owners:
  - "Learning Platform Service Owner"
classification:
  level: "Confidential - illustrative scheme"
  privacy_flags: ["Check applicable personal-data obligations"]
scope:
  environments: ["production"]
  source_of_truth: "Academic records domain"
  systems:
    - "learning-api"
    - "academic-database"
    - "export-worker"
    - "private-export-storage"
  excluded:
    - "Historical partner systems pending inventory"
purposes:
  approved:
    - "Teaching, marking and learner progress reporting"
  new_uses_require_review: true
access_rules:
  - requirement_id: "DO-AC-01"
    objective: "Only authorized actor can access class records"
  - requirement_id: "DO-AC-02"
    objective: "Export includes only approved fields and classes"
  - requirement_id: "DO-INT-01"
    objective: "Official grades have authorized change history"
retention:
  rule_reference: "Approved academic retention schedule - placeholder"
  backup_and_vendor_rules: "Must be assessed separately"
shared_responsibilities:
  business_policy: "Accountable data owner"
  technical_controls: "Backend, Platform and Data Engineering"
  independent_assurance: "Security Assurance Reviewer"
risk_scenarios:
  - "Cross-class data disclosure"
  - "Unauthorized grade modification"
  - "Excessive vendor analytics export"
control_ids:
  - "CTRL-APP-AUTHZ-01"
  - "CTRL-DATA-EXPORT-01"
  - "CTRL-DATA-INTEGRITY-01"
evidence_requirements:
  - "Versioned authorization tests and job/file side effects"
  - "Access review with effective permissions"
  - "Data classification and lineage review"
  - "Retention/deletion and restore evidence as applicable"
assessment:
  period: "Define actual review period"
  result: "Pending verification"
  limitations:
    - "No claim for uninventoried historical partner systems"
  open_findings: []
review:
  trigger_events:
    - "New data purpose or recipient"
    - "New dataset, tenant, export or provider"
    - "Incident, critical finding or owner change"
  next_review: "Schedule according to risk-based policy"
~~~

**Note:** Do not use placeholder values as real approval records. Domain ownership must link actual IDs across GRC systems, data catalogs, control registers, and evidence repositories. If the system also stores uninventoried data, record a **scope gap** rather than excluding it to claim "fully passing."

## 23. Case Study: Learner Data Owner and Java Export Path

### 23.1. Context

An online learning platform has:

- **Academic Data Owner**: Accountable for academic results.
- **Learning Backend Team**: Operates the Java API and authorization.
- **Data/DB Team**: Manages databases, backups, and pipeline integrity.
- **Platform Team**: Manages queues/workers, IAM, and private object storage.
- **Analytics Team**: Uses approved aggregated datasets.
- **Security Assurance/Privacy**: Defines checks and obligations.
- **Vendor SaaS**: Receives an approved metric set.

The data owner specifies:

> Instructors may only export gradebooks for classes currently assigned to them; files may only contain fields serving instruction; all sensitive exports must leave an audit trail; data shared with Analytics/Vendors must stay within approved scope.

This is an **approved business rule**. Turning it into a control requires subjects, objects, enforcement points, and evidence.

### 23.2. Threat/Risk Model

| Risk | Condition and Consequence | Control Owner |
|---|---|---|
| R-DATA-01 | Instructor enters another class's `classId`, exporting data without permission | Backend/Authorization |
| R-DATA-02 | Job payload scope is tampered with; worker reads entire DB | Backend + Worker |
| R-DATA-03 | Signed URL can be reused without authorization | Platform/Storage |
| R-DATA-04 | Export includes emails, notes, or unnecessary data | Backend/Data |
| R-DATA-05 | Vendor is issued an overly broad OAuth token | IAM/Integration |
| R-DATA-06 | Data quality/ETL bugs distort grade reports | Data Engineering |
| R-DATA-07 | Missing logs to investigate anomalous exports | SecOps/Platform |
| R-DATA-08 | Ownership is not updated when the Academic Head changes | Data Governance |
| R-DATA-09 | Export files and vendor copies are retained past expiry | Custodian/Vendor owner |

These risk scenarios are **analytical hypotheses**, not assertions that a real system has defects.

### 23.3. Java Authorization Policy Sketch

The following snippet illustrates how a **technical control enforces the data owner's policy**, not a complete file-generation function:

~~~java
public ExportRequestId requestGradesExport(
        AuthenticatedPrincipal actor,
        long classId) {

    // Permissions are determined from the verified identity
    // and class relationship at an organization-trusted source.
    if (!gradeAccessPolicy.canExportGrades(actor.userId(), classId)) {
        throw new AccessDeniedException("Export not permitted");
    }

    // Schema is determined server-side per the data contract,
    // never accepting an arbitrary column list from the client.
    var fields = approvedExportSchema.forClassGrades();

    // Actor, class, and fields scope must be bound
    // into the job; worker/download still require controls.
    return gradesExportService.scheduleAuthorizedExport(
            actor.userId(), classId, fields);
}
~~~

This illustrative code only checks the decision on the **request creation path**. It **does not prove** the worker preserves scope, download authorization, revoked-permission handling, data classification, storage safety, or that the actual field list matches the runtime schema. Those parts must be verified separately.

### 23.4. Required E2E Tests

1. Instructor A has access to class 42 -> exports exact class 42 dataset with only approved schema fields.
2. A requests class 43 without permission -> denied; **no out-of-bounds job/file/DB side effects**.
3. A has access to class 42 yet attempts to request restricted fields -> backend strips or rejects per data contract.
4. A's permission is revoked between job creation and download -> behavior follows **published revocation policy**, tested with clear boundaries.
5. A tampered-scope job payload -> worker refuses to process out-of-scope data, with logs and handling details.
6. Actor unauthorized for the file -> cannot download via protected paths; verify signed URL/ACL per design.
7. Analytics/Vendor tokens cannot read raw grades outside approved scope.
8. Logs capture actor, action, dataset, timestamp, outcome, and necessary correlation IDs without storing full grade payloads or secrets.
9. When export fails midway, temporary files are never public and are properly cleaned up.
10. Upon new releases, test evidence links to the exact **build/artifact/deploy**.

The data owner decides the **right objects/fields/purposes** without needing to write Java tests directly. Backend/QA develop tests; Security Assurance evaluates evidence; the risk owner handles residual risk above thresholds.

### 23.5. Conclusions Must Not Exceed Testing Scope

Suppose the tests above pass in staging, yet production has an additional legacy batch export missing from the inventory. Appropriate reporting:

> Tested export paths meet criteria for the documented release and environment. **Insufficient evidence** exists for the legacy batch export and unverified production configurations. Verify these paths before issuing a claim covering all of production.

Never declare "the data owner confirmed it, so all exports are safe." **Owner approval and assurance conclusions are two distinct steps.**

## 24. Handling Findings, Exceptions, and Residual Risk

### 24.1. Distinguishing Issue Types

| Status | Example | Action |
|---|---|---|
| **Control failure** | API exports unauthorized class data | Containment, risk analysis, fix, and retest |
| **Evidence gap** | Missing logs or inventory for a legacy bucket | Locate source, narrow claim, add verification |
| **Governance ownership gap** | Critical dataset lacks a clear data owner | Assign owner, review access/purpose/retention |
| **Policy exception** | Temporary need to share dataset outside approved baseline | Review conditions/risks, approve under authority, time-bound |
| **Accepted residual risk** | Compensating controls leave an identified impact | Record with scope, time limit, monitoring, and risk owner |

A data owner may discover issues, propose fixes, or approve **within delegated authority**. Never assume a data owner may accept risks above appetite or waive mandatory requirements.

### 24.2. Finding Example: Export Missing Tenant Check

**Observation:** A test sends a valid `classId` belonging to tenant B from an instructor account in tenant A; the endpoint returns tenant B learner data.

**Evidence:** Test fixture, redacted response, access decision, DB query/worker trace, build/deployment, execution timestamp.

**Impact:** Cross-tenant data exposure. Investigate whether real data was accessed previously, without assuming a breach did or did not occur.

**Remediation:** Add tenant boundary checks from a trusted source, fix queries and worker/file paths, add regression tests, review similar routes, and retest production per process.

**Data owner:** Determine affected dataset/business impact, priorities, impacted information scope, and conditions for reopening the feature in coordination with Security/Privacy/IR.

**Assurance reviewer:** Conclude only after inspecting evidence, stating scope and limitations. A merged pull request does not prove production controls pass.

### 24.3. Time-Bound Exceptions

A migration project needs to share a restricted dataset to a temporary environment. An internal exception may be considered if policy allows and obligations do not prohibit it, provided the record includes:

- Dataset, purpose, recipients, environment, and duration.
- Risks and rationale for not using standard secure methods.
- Privacy/Legal review where applicable.
- Compensating controls that are **implemented and verified**.
- Approval under proper authority and tracking owner.
- Expiry date, termination triggers, and deletion/revocation plan.
- Tests, logs, handling evidence, and residual risk.

**No exception turns a control failure into a Pass.** An exception may allow work to proceed under defined conditions, yet the deviation must still be reported honestly.

## 25. Continuous Data Ownership Assurance

### 25.1. When Must Reassessment Occur?

Key triggers:

- Adding data types, sensitive fields, or user groups.
- Feeding data into a new data lake, analytics system, AI/ML pipeline, or vendor.
- Changing classification or processing purpose.
- Assigning a new owner, organizational restructuring, or discovering an orphaned dataset.
- Opening an API/bulk export, share link, or modifying authorization mechanisms.
- Changing storage location, region, backup, retention, or deletion methods.
- Incident occurrence, excessive permissions, data corruption, or failed restore test.
- Changes in contractual terms or applicable legal obligations.
- Open findings, expiring exceptions, or a control ceasing to operate.

### 25.2. Lifecycle Monitoring

| Phase | Data Owner Responsibility | Evidence/Output |
|---|---|---|
| Data discovery | Confirm domain, owner, source, and use cases | Inventory, catalog, classification |
| Design | Agree on purpose, risks, and requirements | Data flow, risk treatment, data contract |
| Development | Review changes affecting data use/protection | PR/change, schema review, security tests |
| Release | Accept new requested scope per risk | Decision record, deploy/test mapping |
| Operations | Review access, quality, retention, data sharing | Access diffs, quality dashboards, deletion evidence |
| Incidents | Support scope/impact and priority measures | Incident record, affected dataset map |
| Audit/assurance | Confirm criteria and explain evidence gaps | Evidence catalog, assessment |
| Decommission | Confirm which data to retain/return/delete | Exit plan, revoke/deletion/retention records |

Data owners do not perform every operation themselves. **An effective program distinguishes the accountable party from control executors**, establishing a review cadence sustainable alongside change.

### 25.3. Automated Signal Sources

Supporting sources may include:

- Data discovery/catalog scanners detecting new datasets or schemas.
- Cloud/IAM policy diffs and access analytics.
- DLP events or data egress alerts within approved scope.
- CI/CD schema/payload tests, contract tests, and export authorization tests.
- ETL lineage and data quality rule failures.
- Retention/deletion job results and deletion request queues.
- Backup/restore test summaries.
- Supplier change notifications and incident reports.
- Data access review approvals and remediation tickets.

Automation does not replace the data owner in deciding **business purpose and impact level**. The evidence pipeline itself also requires checks for completeness, scope, provenance, and operational health.

## 26. Metrics for Data Ownership and Assurance

| Metric | Purpose | Limitation |
|---|---|---|
| % critical data domains with accountable owner and backup | Clarity of accountability | An owner's name does not prove active reviews |
| % datasets with classification and source of truth | Inventory coverage | Scanners may miss shadow datasets |
| % shared datasets with approved purpose/recipient | Sharing control | Having approval does not prove payload accuracy |
| % critical data controls with valid evidence | Security assurance coverage | Stale or wrong-period evidence may be miscounted |
| % access reviews completed with verified revocation | Access control effectiveness | Checking "review done" does not prove effective access changed |
| % retention/deletion jobs quality-checked | Lifecycle control | Job success does not cover backups/vendors |
| Count of orphan datasets detected/resolved | Reduce ownership gaps | Few orphans may reflect weak discovery |
| Count of overdue data protection findings by risk | Outstanding risk | Closing tickets without retesting skews numbers |
| % data-sharing changes reviewed pre-release | Reduce new-purpose risk | Changes bypassing workflows may be missed |
| Count of vendor scopes exceeding approved purpose | Detect overly broad sharing | Scopes indicate potential access; actual usage needs checking |
| Restore success by dataset and RPO/RTO targets | Data availability | Drills may not test severe scenarios |
| % remediations retested in target environment | Fix quality | Staging passes do not automatically cover production |
| % owner changes with findings/permissions handover | Transition governance | Handover notes do not prove findings were fixed |

### 26.1. Avoiding Unfounded "100% Compliant" Metrics

If a dashboard reports 100% of datasets have an owner, ask:

1. Which storage locations, data lakes, backups, vendors, and derived datasets are in the **denominator**?
2. Is the assigned owner **still in role and holding decision authority**?
3. Have classification, purpose, and retention actually been reviewed?
4. Are there datasets outside the inventory being ignored?
5. Does it distinguish **catalog coverage** from **control effectiveness**?
6. Are critical findings/evidence gaps presented separately?
7. Are the review period and recent changes reflected?

A polished percentage does not substitute for reporting **meaningful risks and uncertainties**.

## 27. Common Mistakes

**"Whoever administers the database owns the data."** Not necessarily. Data custodians handle technical operations, whereas business purpose and impact belong to the delegated responsibility of the data owner.

**"The data owner can do anything with the data."** False. Internal decisions are constrained by law, contracts, purpose, policies, and authority.

**"If a dataset has two owners, either can approve."** No, if final accountability and conflict resolution mechanisms are absent.

**"Data ETL'd to another warehouse belongs to the new infrastructure owner."** Not automatically. Lineage, purpose, obligations, and handover decisions must be documented.

**"Filling in an owner name in the catalog means security passes."** Insufficient. Requirements, controls, tests, evidence, and operating reviews are required.

**"Policy requires encryption, so seeing encryption enabled is enough."** Does not prove key management, decryption permissions, data in transit, or logs/copies are properly protected.

**"Vendor has a certification, so they can receive data beyond purpose."** No. Certifications have scopes; data senders must still enforce data limits and sharing obligations.

**"Data with hashed IDs is anonymous data."** Not by default; linkability and re-identification risks may need assessment.

**"Data owner approving access means the server automatically knows how to enforce permissions."** Approvals must translate into controls at the right PEPs; APIs, workers, files, and tenant boundaries must be tested.

**"Successful backups mean data is recoverable."** Restore tests, integrity verification, and timing against targets are required.

**"Deleting an account means all data copies are deleted."** Must check caches, warehouses, vendors, backups, logs, and retention exceptions.

**"No incidents prove data protection passes."** Lack of telemetry or detection capability can hide deviations.

**"No evidence means the control definitely fails."** Missing evidence is a distinct status, though it cannot be reported as Pass either.

**"Risk owner signed acceptance, so skip logging the finding."** Acceptance does not fix technical reality or erase mandatory obligations.

**"Data only needs an owner when newly created."** Owners, purposes, recipients, and risks evolve continuously; trigger-based reviews are necessary.

## 28. Practical Exercises

### Exercise A — Distinguishing Owner and Custodian

A university uses a cloud database for learner records. DBAs hold full access permissions, the Product Manager wants to share grades with recruiting partners, and the Academic Office wants to keep all data indefinitely.

Identify:

1. Reasonable data domains and business owners per organizational delegation.
2. Custodian, system owner, Privacy/Legal, and risk owner.
3. Who approves purposes, and who implements database permissions?
4. Which conditions must be checked before sharing with partners?
5. What evidence proves only the approved data is shared?
6. If disagreement arises over retention, who resolves it and via what process?

**Hint:** Holding SQL permissions does not confer authority over release scope; a data owner's name does not replace legal bases or required agreements.

### Exercise B — Building a Data Ownership Catalog

A platform holds datasets: learner profiles, submissions, academic results, email notification logs, analytics event streams, and summary report data.

Create a table for each dataset covering:

- Domain ID/description, accountable owner, steward, custodian.
- Classification and valid purposes.
- Source of truth, consumers, downstream copies.
- Access requirements, retention/archival rules, and review triggers.
- Key risk scenarios.
- Tests and evidence used to conclude controls pass.

**Hint:** Email logs may contain PII; summary reports may still disclose small groups. Never assume all "analytics" data is public.

### Exercise C — Derived Data and AI

The Analytics team wants to use learner essays to build a dropout prediction model. The development team claims "the documents are already stored in company cloud storage, so we can use them."

Analyze:

1. How does the new purpose differ from the original collection purpose?
2. Which owners are needed for source data, features, model artifacts, and outputs?
3. How should sharing rules, field limits, and retention be defined?
4. What privacy/legal obligations require assessment by specialists?
5. What are the data flows and re-identification, data leakage, and integrity risks?
6. What evidence demonstrates the data usage aligns with the decision?

**Hint:** Never approve solely because a dataset sits inside an organizational cloud account. Inferred data can be sensitive even after stripping learner names.

### Exercise D — Authorization Aligned with Data Owner Decisions

The academic results data owner specifies each instructor may only export data for classes they teach. The Java API checks the `TEACHER` role but does not verify `classId`; a worker creates files in object storage.

Design:

- A security invariant and at least three testable requirements.
- Positive test for an assigned class.
- Negative tests for another class and another tenant.
- Side-effect tests for queue/file/storage.
- Evidence linked to build, deployment, IAM, and policy version.
- Criteria to close the finding after remediation.
- An assurance claim statement with scope/period and limitations.

**Hint:** An HTTP 403 is insufficient if the worker still exports the file; the data owner supplies the permission policy, engineering implements it, and assessors verify it.

### Exercise E — Retention and Deletion

A learner support tool stores emails, tickets, notes, and copies of learner rosters. The vendor contract expires; Product deletes data in the primary app, yet backups remain and scheduled export jobs keep running.

Establish a procedure to:

1. Define in-scope datasets/copies.
2. Distinguish stopping access, halting data transfers, and deleting/retaining data.
3. Identify Legal/Privacy and contracts needing review.
4. Revoke credentials and disable jobs across relevant systems.
5. Collect evidence from storage, backups, and the vendor.
6. Document what cannot be verified instead of claiming full deletion.
7. Update catalogs, risk registers, and review triggers.

### Exercise F — Assurance with Evidence Gaps

A review yields the following data:

- 20 critical datasets are listed in the catalog; 18 have active owners.
- 16 had classifications reviewed during the period; 4 were not updated.
- All have encryption-at-rest enabled in one cloud account.
- Only 12 have corresponding negative access tests.
- 2 datasets at a vendor lack data-flow maps.
- One export file was proven downloadable by an unauthorized actor.

Prepare a report addressing:

1. Which claims are supported and which remain unproven?
2. Which issues are control failures, evidence gaps, and ownership gaps?
3. Which risks must be addressed first and why?
4. What should the data owner, custodian, Security, Privacy, and risk owner do?
5. What tests/retests and additional evidence are needed?
6. Can you report "100% of data is protected"?

**Hint:** Two ownerless datasets and untested paths require remediation/investigation. The unauthorized downloadable file is a **proven control failure**. One cloud encryption screenshot does not prove every system, flow, and access permission.

## 29. Checklist for Evidence-Backed Data Ownership Implementation

Use this checklist to review completeness; **checking every box is not a certification that the system is secure**.

- [ ] Critical data domains/datasets, purposes, and data sources are clear.
- [ ] Each critical decision has an accountable owner and backup/escalation mechanism.
- [ ] Data owner, steward, custodian, system owner, risk owner, and legal roles are distinguished.
- [ ] Owner register/catalog exists with versioning and update schedules.
- [ ] Classification scheme aligns with impact and applicable obligations.
- [ ] Data dictionary, source of truth, and lineage exist for critical flows.
- [ ] Reviews exist for derived data, analytics, AI/ML, and aggregated datasets.
- [ ] Purposes, consumers, and recipients are approved within scope.
- [ ] Access policies translate into actual controls across APIs/workers/storage.
- [ ] Object/tenant/field-level authorization, bulk exports, and side effects are tested.
- [ ] Data owner participates in defining integrity rules, quality expectations, and impact.
- [ ] Availability, backup/restore targets match dataset impact.
- [ ] Retention, archival, deletion, backups, and vendor copies have clear owners and responsibilities.
- [ ] Data sharing/vendor agreements and shared responsibilities are reviewed against obligations.
- [ ] Review triggers exist for changes in purpose, schema, sensitive data, vendor, owner, or incidents.
- [ ] Design, implementation, and operating evidence exist commensurate with risk.
- [ ] Evidence has provenance, scope, period, integrity, completeness, and limitations.
- [ ] Test matrix and build/deploy mappings exist for application controls.
- [ ] Pass, Fail, Insufficient evidence, N/A, and authorized exceptions are clearly distinguished.
- [ ] Findings capture impact, owner, containment, remediation, and retest.
- [ ] Risk acceptance does not mask control failures or mandatory obligations.
- [ ] Monitoring/detection and incident coordination align with roles.
- [ ] Metrics track owner coverage, access reviews, data sharing, retention, and evidence gaps.
- [ ] Assurance conclusions clearly state **what is proven** and **what remains untested**.

## 30. Key Takeaways

- **A data owner is an accountable governance role for data within the organization**, not automatically an absolute legal proprietor or database administrator.
- Data owners establish **purpose, scope, classification, protection requirements, sharing criteria, and lifecycle** within authority; stewards and custodians support or execute.
- **Business approval authority does not replace technical controls**: authorization, least privilege, encryption, logging, backups, retention, and testing must still operate at real boundaries.
- **Data ownership must follow the data and its lineage**, including copies, derived data, reports, AI/ML, vendor systems, and backups; changing storage does not automatically shift accountability.
- **Personal data carries distinct obligations under applicable laws**; internal data owners are not equivalent to controllers/processors or DPOs.
- Assurance requires appropriate evidence of **design, implementation, and operating effectiveness**, with provenance, period, scope, coverage, and limitations.
- **Ownership gaps, control failures, and evidence gaps are distinct**; all must be handled honestly per risk and must never be self-reported as Pass.
- Data owner and risk owner may be one or multiple people, yet **residual risk decisions must follow delegation**, without erasing findings or mandatory obligations.
- Mature programs sustain the loop: **data domain + owner -> risk -> requirements -> controls -> test/evidence -> assurance decision -> remediation -> monitoring/reassessment**.
