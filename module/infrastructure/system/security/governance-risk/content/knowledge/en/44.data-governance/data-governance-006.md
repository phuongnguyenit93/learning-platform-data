# Data Retention

## Lesson Objectives

After this lesson, learners can:

- Explain data retention, its purposes, and the risks of keeping data too long or deleting it too early.
- Identify data, owners, usage purposes, storage locations, and retention start trigger events.
- Build a data retention schedule based on obligations, business needs, risks, and contractual requirements.
- Distinguish operational storage, records archiving, backups, legal holds, and data deletion.
- Design controls for access, protection, review, disposal, and verification of expired data.
- Manage exceptions, legal holds, vendors, and evidence proving data retention and deletion.

## 1. What is data retention?

**Data retention is determining which data must be kept, for what purpose, for how long, where, who may access it, and when it must be deleted or transitioned to an appropriate storage state.** It is part of data governance and information security risk management, spanning the entire data lifecycle from creation/collection through usage, storage, long-term retention, and disposal.

Organizations need to keep data long enough to run operations, fulfill legal and contractual obligations, handle disputes, conduct audits, investigate incidents, or protect legitimate interests. However, indefinite retention increases the volume of data exposed to unauthorized access, leakage, misuse, storage costs, and management overhead. Premature deletion can destroy needed records, hinder investigations, violate retention obligations, or leave the organization unable to prove past decisions.

For example, an e-commerce platform holds order data, contact information, access logs, customer support records, and backups. Each category has distinct purposes, durations, and requirements. Transaction records may require retention for accounting or contractual obligations; contact data used for support may no longer be needed once the purpose ends; security logs need sufficient duration to detect and investigate anomalies; backups need their own rotation cycles.

Data retention is not simply setting one number of years for all data. Organizations must define retention bases, scope, start trigger events, renewal conditions, deletion hold mechanisms, and evidence proving data is handled on schedule.

## 2. Purposes and risks of data retention

### Valid purposes

Common retention rationales include:

- **Business operations:** supporting transactions, customer service, service operations, and relationship management.
- **Legal/regulatory obligations:** maintaining records for durations and conditions mandated for specific data types or activities.
- **Contracts and commitments:** fulfilling terms with customers, partners, vendors, or service conditions.
- **Accounting, finance, and auditing:** proving transactions, decisions, approvals, and control outcomes.
- **Information security:** detecting, investigating, tracing, and responding to incidents.
- **Disputes and investigations:** preserving relevant records when claims, legal requests, or legal holds arise.
- **Historical archiving:** preserving records of long-term value per approved archiving policies.

Each purpose must be specified concretely. Phrases like "might be useful in the future" are not clear enough to justify indefinite retention of all data.

### Risks of retaining too long

- Increases data volume exposed during unauthorized access or incidents.
- Creates extra data accessible by internal accounts, contractors, or vendors.
- Drives up costs for storage, backups, search, protection, and fulfilling individual requests.
- Increases the risk of stale, inaccurate, or out-of-purpose data continuing to be used.
- Complicates identifying data to produce, preserve, or delete upon request.
- Expands blast radius and investigation costs when incidents occur.

### Risks of deleting too early

- Failing to meet mandatory retention periods or contractual obligations.
- Losing records needed for audits, reconciliations, disputes, or investigations.
- Inability to reconstruct operations or prove controls were executed.
- Disrupting services or workflows relying on historical data.
- Deleting data subject to a legal hold or evidence preservation order.

The goal is controlled, time-bound retention while ensuring data is deleted or anonymized when no valid basis remains to keep it.

## 3. Distinguishing related concepts

Several activities may share storage infrastructure yet carry different objectives and durations.

| Concept | Purpose | Key characteristics |
|---|---|---|
| Data retention | Keep data for a justified, controlled period. | Tied to purpose, data category, start event, and expiration date. |
| Archiving | Preserve infrequently accessed records needed long-term or for lookup. | Requires integrity, readability, access control, and duration management. |
| Backup | Support data recovery after loss, corruption, or encryption. | Has backup schedules, rotation cycles, restore testing, and copy expiration rules. |
| Legal hold | Preserve data relevant to disputes, investigations, or official requests. | Suspends deletion workflows within defined scope until validly released. |
| Deletion/disposal | Remove data when purpose or period expires and no keep requirement remains. | Select methods matching media, copies, and verifiability. |
| Anonymization | Transform data so individuals are no longer identifiable under applicable criteria. | Must assess re-identification risk and auxiliary data; dropping names alone is rarely anonymization. |

Backups are not archives. Backups rotate for recovery over a window; archives are structured for record preservation and controlled retrieval. Backups should not serve as an excuse to retain expired data indefinitely.

## 4. Building a data retention policy and schedule

A data retention policy defines principles, roles, requirements, and management approach. A retention schedule operationalizes those principles by record group or data category.

### Policy contents

A policy should cover:

- Purpose and scope of application.
- Data minimization and retention limitation principles.
- Data classification and owner assignment methods.
- Basis for setting durations: legal, regulatory, contractual, business, and security needs.
- Approval authority for retention schedules and exceptions.
- Data protection requirements during retention.
- Procedures for review, archiving, deletion, disposal, and verification.
- Legal hold and hold release mechanisms.
- Managing data in backups, archives, test systems, and vendors.
- Evidence, monitoring, breach reporting, and discrepancy handling.

### Fields in a retention schedule

| Field | Meaning |
|---|---|
| Record/data category | Record group or data type. |
| Description | Content and scope description. |
| Business purpose | Business or processing purpose. |
| Source/system | Storage system, repository, application, or vendor. |
| Data owner | Person accountable for data purpose and requirements. |
| Classification | Classification tier and sensitivity. |
| Retention basis | Legal, regulatory, contractual, business, or security basis. |
| Retention period | Defined and approved retention duration. |
| Trigger/start event | Event initiating the countdown. |
| End-of-period action | Delete, anonymize, continue justified retention, or review. |
| Legal hold | Identification and suspension of disposal. |
| Storage/copies | Primary locations, copies, archives, and relevant vendors. |
| Disposal evidence | Proof of completed deletion/destruction. |
| Review owner/date | Reviewer and last updated date. |

### Illustrative retention schedule example

| Data category | Purpose | Basis for setting duration | End-of-period action |
|---|---|---|---|
| Transaction records | Reconciliation, support, and transaction proof. | Applicable legal/accounting obligations and contracts. | Delete or archive per active record requirements. |
| Customer support records | Resolving inquiries and complaints. | Support purpose, resolution timeframes, and related obligations. | Delete unneeded data; hold disputed records if applicable. |
| Security access logs | Detecting and investigating anomalous behavior. | Risk level, investigation needs, requirements, and commitments. | Rotate/securely destroy after approved period. |
| HR records | Managing employment relationships and obligations. | Applicable regulations, contracts, and HR record policies. | Delete or archive by record group and respective basis. |
| Backups | Recovery after incidents. | Recovery objectives, backup cycles, and business needs. | Rotate or expire per backup policy; handle holds if applicable. |
| Test data | Development, testing, and change validation. | Testing needs and data usage limits. | Delete upon completion; prioritize synthetic/anonymized data. |

The table above does not prescribe specific year counts. Actual durations must be verified against current laws, sector rules, record types, organizational roles, and contract clauses. Do not apply one blanket duration to all data merely because they reside in the same system.

## 5. Determining retention periods and start trigger events

Retention periods only operate consistently when the organization knows when the clock starts. The same data type can have different start events depending on purpose and obligation source.

Common start events:

- Date data was created or collected.
- Date a transaction or contract concluded.
- Date a customer/employee/vendor relationship terminated.
- Date a ticket or case closed.
- Date a document was published or approved.
- End of an accounting or reporting period.
- End of warranty, claim window, or specified obligation period.

For example, support record retention may start from ticket closure date; contract retention from termination or completion of obligations; log retention from creation date. Start triggers must be recorded in the retention schedule and implemented consistently in systems.

When a record carries multiple retention bases, analyze each obligation. Part of the data may need longer retention than the rest. Avoid retaining an entire dataset solely because one sub-field or sub-document requires longer retention, if safe separation is possible.

### Selecting an appropriate period

A duration-setting process may include:

1. Identify data type and specific purpose.
2. Identify relevant legal, regulatory, contractual, and industry requirements.
3. Identify justified business needs and time required to achieve purpose.
4. Assess risks of keeping versus deleting data.
5. Define start trigger event, duration, exceptions, and expiration action.
6. Consult legal/compliance, data owner, and operational teams.
7. Approve, publish, and implement the retention schedule.
8. Review when obligation sources or purposes change.

Where multiple periods apply, explicitly document which basis governs the final duration and why. If a basis cannot yet be determined, flag for verification and assign an owner; do not pick an arbitrary duration.

## 6. Data classification and ownership

Retention schedules work only when the organization knows what data exists and who is accountable. Maintain a data inventory or record catalog linked to storage systems.

Information to collect:

- Data group name and description.
- Purpose of collection, creation, and use.
- Relevant data subjects or entities.
- Classification tier, sensitivity, and protection requirements.
- Source systems, copies, storage locations, and transmission flows.
- Accessible users, roles, and vendors.
- Data owner and system operator.
- Retention basis, duration, and start trigger event.
- Deletion, archiving, backup, and legal hold mechanisms.

### Roles and responsibilities

| Role | Primary responsibilities |
|---|---|
| Data owner | Defines purpose, classification, retention needs, and periods; approves business requirements. |
| Data steward | Maintains descriptions, quality, metadata, and performs assigned reviews. |
| IT/system owner | Implements retention configurations, access permissions, archiving, backups, and deletion in systems. |
| Legal/compliance | Identifies and interprets obligations, durations, legal holds, and record-keeping conditions. |
| Information security | Defines protection requirements, monitoring, encryption, access controls, and evidence. |
| Records management | Manages records, classification, archiving schedules, and disposal per regulations. |
| Privacy/data protection | Advises on processing purposes, minimization, individual rights, and deletion/anonymization requests. |
| Procurement/vendor management | Embeds retention, return, deletion, and evidence obligations into vendor contracts. |
| Authorized approver | Approves policies, schedules, exceptions, and risk decisions within authority. |

In small organizations, one person may hold multiple roles. However, identify who holds ultimate accountability and maintain independent review for sensitive decisions, especially retention extensions or legal holds.

## 7. Controlling data during the retention period

Unexpired data still requires protection aligned with classification and risk. Retaining data does not mean everyone may access it.

Key controls include:

- **Least privilege:** grant access only for business needs and review periodically.
- **Appropriate authentication:** protect accounts, especially for sensitive repositories and admin accounts.
- **Encryption:** protect data in transit and at rest per requirements, managing keys and key access.
- **Logging:** record access, exports, permission changes, deletions, and admin actions.
- **Environment separation:** avoid copying live data to dev/test unless necessary; use synthetic or anonymized data when appropriate.
- **Integrity protection:** restrict unauthorized edits; use version control or appropriate record storage mechanisms.
- **Monitoring and alerts:** detect anomalous access, bulk downloads, or out-of-process deletions.
- **Copy management:** identify copies, caches, exports, endpoints, and external repositories.
- **Periodic review:** inspect backlogs, access permissions, and continued retention necessity.

For records needing long-term integrity assurance, organizations may need metadata, timestamps, version control, and mechanisms proving records were not altered without authorization. Select measures suited to the record's value and requirements.

## 8. Archives, backups, and data copies

A major challenge in data retention is that data often exists across multiple locations outside primary systems. Retention schedules must address both originals and copies.

### Archive

Archives preserve infrequently accessed records that must still be retained. Define formats, long-term readability, access rights, integrity, metadata, storage locations, and durations. If formats or platforms lose support, establish a migration plan preserving content and history.

### Backup

Backups support recovery after data loss or incidents. Define:

- Which data is backed up and frequency.
- Version count or copy retention cycles.
- Rotation periods and expiration of outdated copies.
- Encryption, authorization, and tamper/deletion protection mechanisms.
- Restore testing and verification that data is usable.
- Handling data under legal hold or deletion requests while still in backups.

When data is deleted from primary systems, backups may retain copies until rotation expires. Policies must clearly state this window, restrict restoring deleted data, and specify handling if a backup is restored. Post-restore, deletion and hold requirements must be re-applied per procedure.

### Exports, caches, and user-created copies

Export files, downloaded spreadsheets, email attachments, caches, endpoint copies, and data in collaboration tools can sit outside source systems. Define accountability and controls so copies are not forgotten after primary data expires.

## 9. Secure data deletion and disposal

Once expired and lacking any valid retention basis, data must be deleted, anonymized, or destroyed via suitable methods. Data deletion must be managed as a controlled activity since errors can destroy records or disrupt services.

### Pre-deletion conditions

Before execution, verify:

- Data has reached expiration per the approved schedule.
- Retention purpose has ended or is no longer needed.
- No legal hold, investigation, or dispute applies.
- No legal, regulatory, or contractual obligation requires continued retention.
- Data owner and authorized roles approved per procedure.
- Scope of data, copies, and related systems has been identified.

### Deletion/disposal methods

Methods depend on media type, architecture, and sensitivity:

- Logical deletion via controlled application or storage functions.
- Secure deletion or media sanitization per approved technical procedures.
- Physical media destruction when required and matching classification.
- Cryptographic erasure in suitable models where it renders data unrecoverable, while assessing key copies and other data copies.
- Anonymization or aggregation if remaining purposes can be met without identifiable data.

A UI "delete" action does not always remove every copy. Data may linger in recycle bins, prior versions, snapshots, backups, caches, logs, devices, or subcontractors. Procedures must state scope and handling for such copies.

### Verification and recording

After deletion, obtain appropriate evidence such as job logs, system reports, vendor confirmations, media destruction certificates, or sampling checks. Evidence should show:

- Data and scope processed.
- Systems/locations and related copies.
- Method and execution timestamp.
- Executor and verifier.
- Outcomes, exceptions, and items unable to be deleted immediately.
- Request ID or retention schedule basis.

Do not store deleted sensitive content inside the disposal record itself. Retain only metadata necessary to prove the activity occurred.

## 10. Legal holds and suspension of disposal

A legal hold is an order suspending deletion or modification of data relevant to disputes, investigations, special audits, or official requests. The objective is preserving information potentially needed for subsequent review and proof.

### Triggering a legal hold

Legal holds can be triggered upon receiving dispute notices, preservation orders, internal investigations, regulatory requests, or legal directives per procedure.

A hold notice must specify:

- Case/reference ID and issuing authority.
- Relevant subjects, individuals, systems, timeframes, and data categories.
- Data owners, system owners, and vendors required to coordinate.
- Scope of paused deletion, modification, or rotation.
- Effective time, confirmation method, and monitoring mechanism.
- Integrity preservation and access restriction methods.

### Execution and monitoring

Upon receiving a hold, relevant teams identify in-scope data, pause automated deletion or rotation jobs that could destroy data, preserve records, and confirm execution. For vendor-managed data, issue formal contractual requests and confirm the vendor applied the hold.

Do not pause deletion across the entire organization if a hold applies only to one case or record group. Overly broad holds inflate retention risk and costs. Clearly scope held data and review if scope changes.

### Releasing a legal hold

Only authorized persons or functions per procedure may release a hold. Upon receiving release confirmation, the data owner must:

1. Record release timestamp and rationale.
2. Check whether other holds still apply.
3. Resume normal retention schedules for data no longer held.
4. Recalculate expiration dates if required by policy.
5. Delete/dispose of expired data per procedure.
6. Retain release evidence and follow-up actions.

A legal hold does not authorize using data for unrelated business purposes. Access and usage must remain restricted.

## 11. Vendor and third-party data

When outsourcing data processing or storage, ensure retention requirements are reflected in contracts and verifiable.

Items to specify or verify:

- Types of data the vendor may receive, create, store, and process.
- Purpose, location, duration, and retention conditions.
- Notification duties upon legal holds or preservation requests.
- Return, deletion of data and copies upon service termination.
- Handling of backups, snapshots, logs, caches, and subcontractor data.
- Deletion deadlines after valid requests and completion confirmation methods.
- Audit rights or receipt of deletion/destruction evidence.
- Vendor's own record-keeping obligations and isolation from organizational data.
- Notification mechanism if technical limits or other obligations prevent immediate deletion.

Do not rely solely on "the vendor will delete data upon contract end." Specify which data, which copies, what timeframe, what exceptions, and what evidence will be provided.

If the vendor uses subcontractors, verify flow-down obligations and how the organization receives confirmation. Contracting directly with a prime vendor does not eliminate supply chain risk management needs.

## 12. Data retention operational workflow

A unified workflow ensures retention and disposal do not rely on ad-hoc team actions.

```mermaid
flowchart TD
    A[Collect/create data] --> B[Classify and assign owner]
    B --> C[Define purpose and retention basis]
    C --> D[Add to retention schedule]
    D --> E[Retain and protect per classification]
    E --> F[Review purpose, duration, and legal hold]
    F --> G{Expired and no active hold?}
    G -->|No| E
    G -->|Yes| H[Verify approval and scope]
    H --> I[Delete/anonymize/destroy or justified archive]
    I --> J[Verify and retain evidence]
    J --> K[Update inventory and close record]
```

Operational steps:

1. **Ingest or create data:** record source, purpose, and target system.
2. **Classify:** determine data category, sensitivity, and protection requirements.
3. **Assign owner:** identify party accountable for purpose and duration.
4. **Determine basis and schedule:** link to obligation sources, durations, and start triggers.
5. **Controlled retention:** apply access permissions, encryption, logging, and copy management.
6. **Review:** verify continued need, duration, legal holds, and exceptions.
7. **Approve end-of-period handling:** verify conditions for deletion, anonymization, or continued archiving.
8. **Execute and verify:** process data, verify outcomes, and log evidence.
9. **Update records:** update inventory, retention schedules, statuses, and exceptions.

For systems supporting automation, deletion rules must be tested and include safeguards blocking deletion during active holds. Where manual approval is needed, maintain work queues, owners, and escalation mechanisms for overdue items.

## 13. Controls and audit evidence

Auditors or assessors must see both design and operating effectiveness of the retention program.

| Control | Evidence available |
|---|---|
| Data retention policy | Approved policy document, version, effective date, and scope. |
| Retention schedule | Data catalog, durations, bases, trigger events, and owners. |
| Data inventory | System lists, data types, locations, flows, and copies. |
| Legal hold process | Notice templates, hold lists, application and release confirmations. |
| Automated deletion controls | Retention configs, expiration rules, execution logs, and test results. |
| Manual deletion/disposal | Requests, approvals, certificates, logs, and executor confirmations. |
| Backup management | Backup policy, rotation cycles, expiration reports, and restore results. |
| Vendor management | Retention clauses, deletion requests, return/deletion confirmations, and subcontractor evidence. |
| Periodic reviews | Review minutes, findings, exceptions, and corrective actions. |

A policy document alone does not prove data is retained for the right duration. Sampling from the inventory, tracing to systems, and inspecting configurations and actual deletion records may be required. Conversely, technical logs alone do not prove durations were validly approved. Combine evidence per control objective.

## 14. Metrics for tracking data retention programs

Metrics help detect data backlogs, unimplemented schedules, and delayed deletion activities.

| Metric | Meaning | Notes |
|---|---|---|
| Percentage of data categories with a retention schedule | Retention schedule coverage. | Denominator must come from a verified inventory. |
| Percentage of data with an owner | Clarity of accountability. | Exclude named owners lacking authority/processes. |
| Volume of overdue unprocessed data | Expired data not yet deleted, anonymized, or validly held. | Break down by sensitivity and system. |
| On-time deletion job completion rate | Retention schedule execution effectiveness. | Check evidence, not just job status. |
| On-time legal hold application rate | Ability to preserve relevant data. | Track vendor confirmations too. |
| Backup rotation compliance rate | Alignment of backups with policy. | Account for snapshots, offline copies, and third-party copies. |
| Count of overdue retention exceptions | Unreviewed or unresolved exceptions. | Tie to approver and expiration date. |
| Percentage of vendors with deletion/return evidence | Obligation verification upon service end. | Categorize by service criticality. |

Each metric needs a definition, data source, frequency, owner, and alert threshold. Avoid setting targets to "delete as much as possible"; metrics must reflect justified and timely handling.

## 15. Integrated example: Customer data retention

An online service provider processes account info, orders, support inquiries, and access logs. Data resides in the core application, an analytics warehouse, a customer support system, and a vendor-operated backup platform.

### Grouping data

| Group | Purpose | Storage location | Retention questions |
|---|---|---|---|
| Account info | Authentication and service delivery. | User database. | Upon account closure, which data must be kept and which deleted/anonymized? |
| Order records | Fulfillment, reconciliation, and transaction proof. | Order/accounting system. | Which obligations set duration and start triggers? |
| Support requests | Resolving complaints and customer care. | Ticketing platform. | After ticket closure, is data needed for disputes or service quality? |
| Security logs | Detecting and investigating anomalous access. | Log/SIEM platform. | What duration suffices for investigation and fits obligations? |
| Backups | Incident recovery. | Vendor backup store. | How are rotation, protection, and deleted data handled? |

### Defining schedules and controls

Legal/compliance verifies obligation sources and applicable durations for transaction records. Service owners define support and operational needs. Information security specifies log retention, backup protection, and access requirements. Teams align on start triggers and end-of-period actions per data type.

When a customer closes an account, systems do not delete all data immediately. Certain records must stay under obligations; unneeded details can be deleted or anonymized per schedule; disputed data may face legal holds. Decisions must be logged by data group to avoid keeping entire profiles longer than required.

### Verifying deletion and backups

After deletion jobs run, teams inspect core system logs, the analytics warehouse, support platform, and vendor deletion queues. Backups retain copies during the defined rotation cycle; the organization checks access permissions, expiration dates, and processes preventing deleted data from reappearing on restore without re-applying deletion. Vendor confirmations link request IDs, scope, and execution timestamps.

This example shows retention must be designed by data and purpose while accounting for copies and third-party dependencies. Deleting records from the primary app is only part of the workflow.

## 16. Common mistakes in managing data retention

- **One duration for all data:** ignoring differences in purpose, obligations, and risk across record types.
- **No start trigger event:** teams calculate periods differently or do not know when data expires.
- **Keeping "just in case":** lacking clear purpose or basis, inflating volume and risk.
- **Deleting on schedule without checking holds:** risking destruction of evidence needing preservation.
- **Deleting only in primary systems:** missing backups, snapshots, exports, caches, logs, or subcontractors.
- **Confusing backups with archives:** failing to distinguish purpose and cycles for each copy type.
- **Not verifying deletion jobs:** jobs report success while data persists elsewhere.
- **Not controlling backup restores:** deleted data resurfaces after restoration.
- **Failing to update vendor contracts:** lacking rights to demand return, deletion, and evidence.
- **Legal holds without owners:** no one tracks scope, changes, or hold releases.
- **Excessive evidence retention:** disposal certificates contain copies of the sensitive content destroyed.
- **Not reviewing retention schedules:** laws, purposes, and systems evolve while schedules remain outdated.

## 17. Applied exercise

An organization provides an HR records management platform. Data includes employee profiles, contracts, payroll, support requests, access logs, attachments, and backups. Data resides on internal infrastructure and a cloud service. Operations proposes keeping all data for ten years "just in case"; legal notes certain record categories carry specific durations and the organization is handling a labor dispute requiring preservation of some documents.

**Requirements:**

1. Group data and identify purpose, owner, storage location, and sensitivity level.
2. Identify sources to check when building a retention schedule; do not invent legal durations without basis.
3. Propose start trigger events for each record group.
4. Distinguish operational data, archives, backups, and legal hold data.
5. Design a deletion suspension workflow for dispute-related documents and a hold release mechanism.
6. Propose handling across core systems, cloud storage, exports, logs, and backups.
7. Identify evidence needed to prove deletion/destruction and at least four monitoring metrics.

**Analysis guidance:**

- Do not apply a blanket ten-year period to all data types without corresponding basis; split records by purpose and obligation.
- Legal/compliance verifies current requirements; data owners determine business needs; IT and vendors determine implementation feasibility.
- Legal holds apply strictly to relevant record scope, with case ID, issuer, owner, and confirmation that deletion jobs are paused.
- Non-held data follows normal schedules; upon release, check for overlapping holds prior to deletion.
- Backups need rotation cycles and rules for handling deleted data upon restore.
- Deletion evidence must record scope, method, timestamp, executor, and outcome without storing unnecessary sensitive content.

## Key Takeaways

- Data retention defines which data is kept, why, for how long, where, who is accountable, and when end-of-life handling occurs.
- Retaining too long inflates risk and cost; deleting too early risks breaching obligations or losing needed evidence.
- Retention schedules must link data categories, bases, durations, start triggers, owners, locations, and expiration actions.
- Archives, backups, legal holds, deletion, and anonymization serve different goals; manage them distinctly while linking them in the data lifecycle.
- Protect data during retention via authorization, encryption, logging, and reviews.
- Deletion must address primary systems, copies, backups, exports, caches, and vendors, with verified evidence.
- Legal holds require defined scope, authorized issuers, application, monitoring, and release workflows.
- Legal durations must be verified against current sources and context; never apply a single blanket period to all data.

Effective data retention management helps organizations keep necessary records, cut redundant data, and prove how data is protected, retained, and destroyed. When retention schedules tie to purpose, obligations, owners, and operational evidence, organizations control data risk across its lifecycle and satisfy governance and audit expectations.
