# Data Quality and Integrity

Data is the foundation for organizations to operate services, manage assets, assess risks, and make decisions. A report may look polished yet still lead to flawed decisions if input data is missing, stale, inconsistent, or altered outside of control. In an information security environment, data inaccuracies can also cause systems to grant wrong permissions, miss alerts, miscalculate risk levels, fail obligations, or fail to prove activities occurred.

**Data quality** is the degree to which data meets defined usage requirements in a specific context. **Data integrity** is the degree to which data is maintained accurately, completely, consistently, and reliably throughout its lifecycle, while being protected against unauthorized modification, destruction, or processing. The two concepts are closely linked: data integrity is a vital condition for good quality, while quality must be evaluated against specific intended uses.

In the SECURITY_GOVERNANCE_RISK module, data quality and integrity governance connects asset identification, impact assessment, control selection, owner assignment, and evidence retention. Organizations must identify which data is critical, what quality must be met, who is accountable, how discrepancies are detected, and how to respond when data is no longer trustworthy.

## 1. What are data quality and data integrity?

Data quality describes how well data fits a usage need. A dataset may suffice for general trend analysis yet lack the accuracy needed for financial transactions or access provisioning decisions. Thus, quality is not an absolute attribute; it depends on purpose, users, timing, and risk level.

Data integrity focuses on ensuring data is not corrupted or altered without authorization during creation, entry, storage, transmission, transformation, usage, and retention. Integrity also relates to lineage, change history, and verifiability.

For example, the HR system is the data source for employment status. If termination dates are not updated accurately or sync slowly to the identity management system, former employees' accounts may remain active. In that case, HR data quality directly impacts access control effectiveness and security risk.

Another example is transaction data. If amounts are altered during transmission, aggregation, or storage without a trace, financial reports can be wrong and the organization may lose accountability. Integrity must be protected across application, database, integration, and operational process layers.

### Data quality is not just accurate data

Data can be accurate yet incomplete; complete yet outdated; valid in format yet factually wrong. Therefore, multiple dimensions must be evaluated simultaneously.

For example, a birth date of 2000-05-10 may match the format and fall within a valid range, yet still differ from the individual's source record. Format checks verify syntactic validity only, not factual accuracy.

## 2. Distinguishing quality, integrity, and other security properties

These concepts are related but not synonymous.

| Concept | Focus | Example question |
|---|---|---|
| Data quality | Is the data fit for its intended use? | Is customer data complete, accurate, and up-to-date? |
| Data integrity | Is data maintained accurately, completely, and free from unauthorized alteration? | Can data changes be detected and traced? |
| Confidentiality | Is data protected from unauthorized access or disclosure? | Who is allowed to view the record? |
| Availability | Is data available when needed? | Can the system retrieve data on time? |
| Authenticity | Is the data or source genuine as claimed? | Did the record actually originate from a trusted source system? |
| Non-repudiation | Is there sufficient evidence to attribute performed actions? | Can it be proven who signed or approved the transaction? |

A system may protect confidentiality well yet still store inaccurate data. A data copy may be available yet altered. A digital signature can help verify origin and detect changes to signed content, but does not by itself prove the initial information was accurate.

Therefore, a data governance program must combine quality requirements with security controls, privacy, access management, backups, and auditing.

## 3. Data quality dimensions

Organizations must select quality dimensions suited to each data type. Common dimensions include:

| Quality dimension | Meaning | Verification example |
|---|---|---|
| Accuracy | Values reflect reality or an authoritative source | Reconcile shipping address against verified record |
| Completeness | Required fields or records are not missing | Every privileged account has an owner |
| Consistency | The same information does not conflict across systems or rules | Customer ID matches between CRM and billing system |
| Timeliness | Data is available within a timeframe matching needs | Termination status synced before access revocation deadline |
| Validity | Values conform to defined types, domains, formats, or rules | Valid transaction date and currency code in allowed list |
| Uniqueness | No duplicate records beyond permitted cases | One employee ID maps to one active profile |
| Integrity | Data and relationships are protected from unauthorized change or corruption | Transactions cannot be edited without an audit trail |
| Traceability | Origin, history, and transformations can be determined | Trace from report metric back to source record |

These dimensions can overlap. For instance, integrity often encompasses consistency and completeness requirements; however, separating dimensions helps organizations define specific measurement rules and responsibilities.

Not every dimension is equally important for all datasets. Location data for dispatch may require high timeliness; transaction data requires accuracy, integrity, and traceability; asset inventories require completeness and currency.

## 4. Identifying critical data and intended uses

Not every data field can be governed with the same control rigor. Organizations need to identify critical data based on the impact if data is wrong, missing, stale, or altered.

Questions to assess criticality:

- Which business decision or process does the data support?
- If the data is wrong, who or which operations are impacted?
- Does the data involve access permissions, money, customers, obligations, or safety?
- Can discrepancies be detected before causing harm?
- How long does it take to recover or recreate the data?
- Is the data shared with other systems or third parties?
- Are there legal, contractual, or retention requirements involved?

Examples of critical data in information security governance:

| Data group | Impact if inaccurate or missing |
|---|---|
| Asset inventory | Missing systems needing protection or risk assessment |
| HR data | Delayed access revocation, wrong provisioning, or unidentifiable owners |
| Account and permission lists | Excessive privileges or overlooked privileged accounts |
| Risk register | Miscalculated risk levels and remediation priorities |
| Control register | Unable to identify controls, owners, or evidence |
| Event logs | Flawed investigations, missed events, or inability to reconstruct timelines |
| Transaction data | Financial discrepancies, disputes, and compliance breaches |
| Obligation register | Overlooked compliance requirements or mandatory deadlines |

A critical data field is often called a Critical Data Element (CDE). Organizations must define CDEs, owners, authoritative sources, quality rules, acceptance levels, and discrepancy handling processes.

## 5. Defining quality requirements by intended use

Quality requirements must be established before measuring. Collecting only readily available metrics without knowing which decisions depend on the data may lead organizations to measure many things while missing what matters.

A quality requirement should state:

- Data name and definition.
- Intended use and dependent processes.
- Authoritative source (system of record).
- Data owner and data steward.
- Quality dimensions to control.
- Check rules and calculation methods.
- Pass, warning, and fail thresholds.
- Check frequency.
- Evidence source and storage location.
- Actions when thresholds are breached.

For example, employment status data is used to revoke access permissions. A requirement could be: every termination status change must be recorded from the authoritative HR source and delivered to IAM within the internally approved window; records missing an employee ID or effective timestamp must be routed to a remediation queue; sync failures must trigger an alert with an assigned owner.

One should not set a single uniform threshold for all data. Acceptance levels must reflect impact, rate of change, detectability, and risk appetite.

## 6. Data profiling

Data profiling analyzes the structure, content, and relationships of data to understand its current state, detect anomalous patterns, and establish baselines.

Common profiling checks:

- Record counts and percentage of missing fields.
- Minimum, maximum, mean values, and distributions.
- Distinct value counts and duplicate records.
- Out-of-domain or malformed values.
- Primary key, foreign key relationships, and orphan records.
- Update frequency and latency.
- Distributions by source, unit, or time.
- Unusual shifts in volume or data patterns.
- Percentage of records rejected or quarantined.

For example, an account table has 100,000 records. Profiling reveals 4% lack an owner, 1.5% have employee IDs missing from HR, and some accounts have duplicate identifiers. These findings must be analyzed by impact: privileged accounts missing owners may require priority remediation over retired test accounts.

Profiling helps detect and describe issues, but does not independently determine the correct value. Fixing data requires an authoritative source, business rules, an approver, and a change trail. Default values should not be auto-populated solely to lower missing-data rates.

## 7. Data quality rules

A data quality rule translates a requirement into testable conditions. A rule should include an ID, definition, scope, measurement method, and failure action.

| Category | Objective | Example |
|---|---|---|
| Required field | Mandatory fields cannot be missing | Every critical asset must have an owner |
| Domain/range | Values belong to a valid set or range | Risk levels accept only values from the approved scale |
| Format | Values follow a defined format | Asset ID follows a standardized naming pattern |
| Referential integrity | Reference relationships are valid | Every Control ID must reference an existing control |
| Uniqueness | No duplicate identifier keys | Each vendor ID is unique |
| Cross-field | Related fields must be logical | End date is not earlier than start date |
| Cross-system | Data aligns across systems | HR status and account status reconcile |
| Timeliness | Data is updated within deadlines | HR changes sync within internal SLA |
| Reconciliation | Counts or totals match between source and target | Source transaction total matches post-load data total |
| Integrity verification | Detect tampering or corruption | File hash matches reliably recorded value |

Each rule needs a business owner who understands its meaning and a technical owner for implementation. The data owner confirms semantics and thresholds; technical teams implement checks; GRC or data governance monitors results per the organizational model.

If a rule changes, record version, rationale, approver, and effective date. Changing thresholds can alter quality conclusions in reports, so it must be managed as a controlled change.

## 8. Quality checks across data lifecycle stages

Checking closer to data creation or modification makes root cause identification easier. However, organizations must also check later stages since errors can arise during integration, transformation, or storage.

| Stage | Quality risk | Suggested control |
|---|---|---|
| Creation | Wrong entry, missing fields, or invalid values | Form validation, standard reference lists, and guidance |
| Ingestion | Dropped records, wrong types, or wrong source | Schema validation, record counts, and source verification |
| Transmission | Packet loss, alteration, or duplication | Channel encryption, checksums, controlled retries, and transaction IDs |
| Transformation | Logic errors, rounding, or mis-mapping | Pipeline testing, pre/post reconciliation, and versioning |
| Storage | Corruption, unauthorized edits, or broken links | Least privilege, constraints, backups, and audit logs |
| Usage | Misinterpretation or out-of-purpose use | Data catalog, definitions, access control, and training |
| Sharing | Wrong recipient, missing fields, or wrong version | Data contracts, approvals, and pre-sharing checks |
| Retention/deletion | Over-retention or accidental deletion | Retention policy, legal holds, and deletion verification |
| Long-term archiving | Loss of readability or verifiability | Durable formats, periodic checks, and metadata preservation |

A sound quality check system does not inspect only at ingestion. It monitors transformation and consumption to detect data that becomes stale or unfit.

## 9. Protecting integrity at the database layer

Databases provide multiple mechanisms to ensure structural consistency and integrity.

### 9.1. Constraints

Constraints prevent invalid data from being written:

- Primary key: ensures primary keys are non-null and unique.
- Foreign key: ensures references point to existing records.
- NOT NULL: prevents mandatory fields from being missing.
- UNIQUE: prevents duplicate values within a defined scope.
- CHECK: validates value conditions.
- Data type: restricts stored data types.

Illustrative SQL example:

~~~sql
CREATE TABLE control_owner (
    owner_id       VARCHAR(40) PRIMARY KEY,
    display_name   VARCHAR(200) NOT NULL,
    email          VARCHAR(320) NOT NULL UNIQUE,
    active         BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE control_record (
    control_id     VARCHAR(40) PRIMARY KEY,
    owner_id       VARCHAR(40) NOT NULL,
    status         VARCHAR(20) NOT NULL,
    review_date    DATE,
    CONSTRAINT fk_control_owner
        FOREIGN KEY (owner_id) REFERENCES control_owner(owner_id),
    CONSTRAINT ck_control_status
        CHECK (status IN ('DRAFT', 'ACTIVE', 'RETIRED'))
);
~~~

Constraints prevent certain structural errors but do not prove factual accuracy. An email may be valid and unique yet belong to someone no longer employed. Business rules and source reconciliation are still required.

### 9.2. Transactions and consistency

Database transactions must be designed so related changes either complete fully or are not partially applied. ACID properties are commonly used to describe transactions:

- Atomicity: operations within a transaction succeed together or are aborted together.
- Consistency: transactions transition data from one valid state to another per constraints.
- Isolation: concurrent transactions do not produce erroneous results beyond the chosen isolation level.
- Durability: committed changes persist as guaranteed by the system.

ACID alone does not ensure correct business logic. A transaction can be fully ACID-compliant yet write wrong values if the application supplies bad data.

### 9.3. Audit logs and change history

For critical data, record who changed it, what changed, when, from where, and via which mechanism. Logs must be protected against unauthorized alteration or deletion; log administration privileges should be separated from data modification privileges where appropriate.

Not every data field needs full history logging. Log scope should reflect impact, traceability needs, privacy, storage capacity, and retention periods.

## 10. Verifying integrity with hashes and signatures

Cryptographic hashes help detect whether data or files have changed relative to a reference value. When hashing identical content with the same algorithm, content changes typically yield a different hash value.

For example, an organization can compute a SHA-256 hash of an export file and store that hash in a separate control system. When verification is needed, recompute the hash and compare it against the reliably recorded value.

~~~text
Data file
    |
    v
Compute SHA-256
    |
    v
Store hash in protected location
    |
    v
Upon verification: recompute hash
    |
    +--> Match: content matches reference value
    |
    +--> Mismatch: investigate alteration or corruption
~~~

Hashes only prove current content matches the stored reference value. If an attacker can alter both the file and the hash value, comparison is no longer trustworthy. Thus, reference values must be protected with access control, signatures, MACs, or appropriately isolated storage.

Digital signatures use a private key to sign and a corresponding public key to verify, supporting integrity and signer origin verification. A Message Authentication Code (MAC) uses a shared secret to authenticate messages between key-holding parties. Plain hashes do not authenticate the sender; nor do they prove the initial content was accurate.

Mechanisms must be chosen based on objectives, trust model, and key lifecycle. Key management, certificate revocation, signing authorization, and signing device protection are also part of integrity controls.

## 11. Integrity in integrations and data pipelines

Data frequently crosses multiple systems: source apps, queues, APIs, ETL/ELT, data warehouses, and reports. Each hop can introduce dropped records, duplicates, type mismatches, or logic errors.

Common controls:

- Define schemas and versions for exchanged data.
- Validate structure, types, domains, and required fields.
- Attach unique transaction or event IDs.
- Check record counts before and after transmission.
- Reconcile control totals or monetary sums where appropriate.
- Design retry mechanisms that avoid unintended duplicate records.
- Log erroneous records and route them to a quarantine zone.
- Archive pipeline runs, code versions, and runtime parameters.
- Verify source, timestamp, and outcome for every load.
- Monitor latency and completion status.

### Data reconciliation example

A transaction system sends 10,000 records to a data warehouse. The pipeline must verify:

1. Does the received record count match the source count?
2. Are there duplicate transaction IDs?
3. Do transaction value totals match per business rules?
4. Were any records rejected or quarantined?
5. Are failed records remediated and reprocessed properly?
6. Does the final report clearly show when the data was last updated?

Count reconciliation alone does not prove individual records are accurate. Key checks, monetary sums, distributions, sampling, and detailed reconciliation may be needed based on risk level.

## 12. Data lineage and provenance

Data lineage describes where data originates, how it is transformed, which systems it passes through, and where it is consumed. Lineage helps analyze impact when sources change or discrepancies emerge.

A lineage map may include:

- Data creation source.
- Accountable person or system.
- Collection timestamp and method.
- Transformation, cleansing, and aggregation steps.
- Intermediate and target systems.
- Applied business rules.
- Schema versions, pipeline code, and configurations.
- Reports, decisions, or services consuming the data.

Example:

~~~text
HR System
   |
   v
Identity Integration
   |
   v
IAM Account Status
   |
   v
Access Review Dashboard
   |
   v
Control Monitoring / Risk Reporting
~~~

If HR data is wrong or delayed, the organization can trace impacts to account status, access review reports, and risk metrics. Without lineage, locating discrepancy origins and affected data scope is far harder.

Lineage must be maintained when systems or pipelines change. Outdated diagrams not reflecting live data flows create a false sense of control.

## 13. Master data and reference data governance

Master data is core data describing shared entities like customers, employees, vendors, products, or assets. Reference data consists of standard lists used to classify or interpret data, such as country codes, status types, risk ratings, or currencies.

If each system maintains an unsynchronized version, the organization may create multiple identifiers for the same entity or differing interpretations of the same status.

Required practices:

- Designate authoritative sources for each data domain.
- Define identifier keys and record matching rules.
- Manage lists of allowed values.
- Specify who can create, edit, merge, or retire records.
- Retain change history and effective dates.
- Reconcile consuming systems.
- Handle duplicates and conflicts per approved rules.

For example, the employee directory may be managed in the HR system; IAM uses that data to grant and revoke access. IAM should not independently alter an employee's employment status. If the HR source is wrong, escalate to the HR domain data owner and log impacts on dependent systems.

## 14. Preventive, detective, and corrective discrepancy controls

Quality and integrity controls can be grouped into three categories.

### 14.1. Preventive controls

Stop bad data or unauthorized edits before acceptance:

- Forms with field and domain validation.
- Database constraints.
- Role-based access control and least privilege.
- Segregation of creator and approver for critical transactions.
- Schema validation and data contracts.
- Master data change approvals.
- Input validation and source authentication.

### 14.2. Detective controls

Detect discrepancies during or after data processing:

- Profiling and periodic rule checks.
- Source-to-target data reconciliation.
- Duplicate or anomaly detection.
- Audit logs and alerts on sensitive changes.
- Hash or signature verification.
- Latency and error rate monitoring.
- Sample reviews and data owner attestations.

### 14.3. Corrective controls

Restore data and processes to a trustworthy state:

- Quarantine non-conforming records.
- Restore from authoritative sources or trusted copies.
- Remediate data per approved procedures.
- Rerun pipelines after fixing root causes.
- Notify affected systems and users.
- Assess impacts on decisions that consumed bad data.
- Update rules, controls, and training.

A mature program combines all three groups. Detecting without fixing creates a growing error backlog; fixing data without addressing root causes allows issues to recur.

## 15. Managing exceptions and non-conforming data

Not every erroneous record can be dropped automatically. Some cases require specialist verification or must be kept for later handling.

Organizations should define:

- Conditions for placing data into quarantine.
- Assignees and remediation deadlines.
- Rules for fixing, dropping, or reloading.
- Ways to preserve original data and history.
- Conditions permitting continued processing.
- Notification methods to consuming systems.
- Handling data that cannot be fixed or lacks an authoritative source.
- Recording exceptions and approvers.

For example, an asset record missing an owner should not be automatically assigned to the nearest system manager. The record should be flagged incomplete, routed to an authorized unit to confirm the owner, and restricted from reports requiring clear accountability.

Quarantine zones need restricted access, retention limits, reason codes, source, timestamps, and processing status. Quarantine should not become an indefinite dumping ground for bad data. Track metrics on record age, error counts, and recurrence rates.

## 16. Measuring data quality

Metrics must align with usage objectives and carry clear definitions. Illustrative formulas:

~~~text
Completeness =
(Records with all required fields populated
 / Total records in scope) x 100%
~~~

~~~text
Validity =
(Values satisfying validity rules
 / Total values checked) x 100%
~~~

~~~text
Uniqueness =
(Non-duplicate records by defined key
 / Total records in scope) x 100%
~~~

~~~text
Reconciliation rate =
(Records or control totals matching criteria
 / Total records or control totals to reconcile) x 100%
~~~

~~~text
Data latency =
Timestamp data becomes available for use
- Timestamp data was created or updated at source
~~~

Standardize time zones, start markers, and end markers when calculating latency. For event-based data, measure per record or percentiles across the dataset.

~~~text
Error rate =
(Records failing rules
 / Total records checked) x 100%
~~~

Do not collapse all dimensions into a single score without weightings and explanations. A dataset with 99.9% completeness containing one discrepancy in a field governing access rights may still pose high risk.

## 17. Designing quality thresholds and alerts

Thresholds must reflect discrepancy impact, detectability, and usage needs.

Three tiers can be used:

- Pass: data lies within approved limits; continue usage and monitoring.
- Warning: quality is degrading or trending toward limits; analyze root cause and intensify monitoring.
- Fail: threshold or critical rule breached; quarantine, restrict use, remediate, and escalate.

Illustrative example for privileged account data:

| Level | Illustrative condition | Action |
|---|---|---|
| Pass | 100% of in-scope accounts have an owner and approved source | Continue scheduled reviews |
| Warning | Records missing metadata without active privileged rights | Verify and populate within deadline |
| Fail | Active privileged account lacks an owner or provisioning basis | Restrict/revoke per procedure, investigate, and escalate |

Actual thresholds must be set by the data owner, risk owner, and authorized roles. Avoid setting 100% thresholds across every dimension if valid exceptions exist, though exceptions require rationale, approver, scope, and expiration.

## 18. Data contracts and cross-system accountability

A data contract is an agreement between data providers and consumers regarding structure, semantics, quality, timing, usage rights, and change notifications.

A data contract may specify:

- Dataset, table, or event name.
- Schema, types, and required fields.
- Business definitions of each field.
- Keys and uniqueness rules.
- Frequency, latency, and update windows.
- Quality rules and thresholds.
- Data source and owner.
- Data classification and access permissions.
- Error record handling.
- Versioning and change notifications.
- Availability and support commitments.
- Evidence and monitoring methods.

For example, the HR system supplies employee status change events to IAM. The data contract must specify employee ID, status, effective timestamp, event type, uniqueness rules, and sync deadlines. If the schema changes, consuming systems must be notified with an appropriate transition window.

Data contracts reduce reliance on tribal knowledge between teams. However, they do not replace designating authoritative sources, access control, and change management.

## 19. Data governance roles and responsibilities

Data quality is a shared responsibility, yet must not become an unnamed responsibility. Roles must be assigned by data domain and activity.

| Role | Responsibilities |
|---|---|
| Data owner | Accountable for purpose, definitions, quality, and decision rights for the domain |
| Data steward | Maintains definitions, rules, metadata, monitors errors, and coordinates fixes |
| Data custodian/platform owner | Protects storage platforms, backups, access permissions, and technical operations |
| Data producer | Creates or delivers data per agreed schemas and quality rules |
| Data consumer | Uses data for intended purposes, reports errors, and avoids over-interpretation |
| Application/system owner | Manages systems creating, processing, or storing data |
| Security | Designs security, integrity, access, logging, and response controls |
| GRC/compliance | Tracks obligations, risks, evidence, and reporting |
| Internal audit | Independently assesses governance, controls, and evidence within scope |

### Illustrative RACI

| Activity | Data owner | Data steward | IT/custodian | Security | Consumer |
|---|---|---|---|---|---|
| Define data | A | R | C | C | C |
| Define quality rules | A | R | C | C | C |
| Implement technical checks | C | C | A/R | C | I |
| Provision access and protect integrity | C | I | R | A/R | I |
| Monitor quality errors | A | R | R | C | C |
| Approve critical data fixes | A | R | C | C | I |
| Report data risks | A | R | C | R | I |

RACI must fit the organizational model. For critical data, clearly identify who approves modifications and who verifies outcomes. Platform operators do not automatically hold authority to decide data's business meaning.

## 20. Embedding data quality into architecture and development

Quality and integrity should be designed upfront rather than fixed only after data lands in a warehouse.

Integration points:

- During design: identify CDEs, authoritative sources, schemas, and rules.
- During development: test validation, constraints, and transformation logic.
- During integration: check data contracts, versions, and reconciliation.
- During release: confirm critical rules and alerting mechanisms.
- During operations: periodic profiling, latency, and error tracking.
- During change: assess impacts on consumers, reports, and controls.
- During decommissioning: transition, retain, and dispose of data per valid basis.

~~~text
Source
  |
  v
Schema and source validation
  |
  +--> Fail / Quarantine --> Issue queue --> Data owner review
  |
  v
Transformation checks
  |
  v
Reconciliation and integrity checks
  |
  +--> Fail / Quarantine --> Remediation
  |
  v
Publish to consumer
  |
  v
Monitoring, lineage and evidence
~~~

For high-impact data, failing records should not pass downstream without a decision. Depending on context, systems may halt the entire batch, quarantine failed records, or allow controlled continuation. Choices depend on isolation capability, transactional integrity, and consumer impact.

## 21. Handling data quality or integrity incidents

A data incident can stem from application bugs, misconfiguration, human error, broken integrations, media failure, malware, or unauthorized access.

A handling process should include:

1. Detect and log discrepancy indicators.
2. Identify affected datasets, systems, timeframes, and users.
3. Preserve original data, logs, and related evidence.
4. Assess trustworthiness of current data.
5. Restrict usage or propagation of bad data.
6. Identify authoritative source or trusted backup.
7. Restore, fix, or recreate data per approval.
8. Reconcile post-remediation and verify consuming systems.
9. Assess impact on past decisions, transactions, and obligations.
10. Conduct root cause analysis and improve controls.

Do not immediately overwrite bad data upon detection if evidence preservation or investigation is needed. Define how original data, corrected data, approvers, and timestamps are retained.

If bad data was used to grant access, approve transactions, or report risks, assess those affected decisions. Restoring data does not automatically undo past consequences.

## 22. Evidence and auditability

Evidence must prove quality requirements are defined, controls are implemented, and outcomes are monitored.

| Category | Examples |
|---|---|
| Definitions and policies | Data dictionary, quality standards, data classification |
| Assignments | Data owner designations, RACI, and approval authority |
| Rules | Rule catalog, versions, thresholds, and test cases |
| Profiling | Reports on missing rates, duplicates, invalid domains, and latency |
| Operations | Pipeline logs, validation outputs, reconciliations, and tickets |
| Integrity | Audit logs, hashes, signatures, inspection reports, and key controls |
| Remediation | Fix requests, approvals, before/after data, and verification results |
| Monitoring | Dashboards, alerts, KPI/KRI/KCI, and trend reports |
| Changes | Schema versions, change approvals, and consumer notifications |
| Incidents | Incident records, impact scope, decisions, and lessons learned |

Evidence needs source, timestamp, scope, creator or verifier, and traceability. Protect sensitive data in records, apply least privilege, and enforce appropriate retention periods.

A point-in-time dashboard screenshot can illustrate status, but does not prove quality was sustained across a full period. For periodic controls, retain historical results and discrepancy handling records.

## 23. Managing vendors and third-party data

When vendors create, store, or transform data, clarify quality and integrity responsibilities in contracts and oversight activities.

Items to clarify:

- Data ownership and origin.
- Schemas, definitions, and quality rules.
- Update frequency and acceptable latency.
- Notification mechanisms for missing or inaccurate data.
- Access control and change history.
- Rights to request evidence and audits.
- Backup, recovery, and handling corrupted data.
- Subcontractors and onward data flows.
- Data export formats and portability.
- Retention, return, and deletion obligations upon termination.

Vendor certifications or assurance reports can provide evidence, but scope, period, and relevant actual controls must be verified. The organization still must verify whether received data meets its requirements.

## 24. Practical example: HR data quality for access revocation

An organization uses its HR system as the employee data source and IAM for access provisioning. When employees leave or transfer departments, HR emits events for IAM to update accounts and permissions.

### 24.1. Risks

If HR data lacks identifiers, has stale statuses, wrong effective dates, or dropped events, IAM may fail to revoke access on time. Consequences include invalid accounts retaining access or valid employees being wrongly locked out.

### 24.2. Quality requirements

| Data field | Requirement |
|---|---|
| Employee ID | Mandatory, unique, and stable |
| Employment status | Belongs to approved status list |
| Effective date | Valid value and consistent with history |
| Department | References current unit directory |
| Manager ID | References valid employee/manager when required |
| Event ID | Unique to detect duplicate events |
| Updated timestamp | Standardized time source and time zone |

### 24.3. Controls

- Validate schema and mandatory fields upon event receipt.
- Reconcile Employee ID against HR source.
- Monitor latency from effective date to IAM update.
- Use Event ID to detect duplicate events.
- Quarantine events with missing or invalid data.
- Alert when sync breaches approved thresholds.
- Log receipt, processing, errors, and confirmation.
- Sample-review HR status against account status.

### 24.4. Metrics

- Percentage of events with all mandatory fields.
- Percentage of valid Employee IDs.
- Percentage of events processed on time.
- Count of overdue quarantined events.
- Count of accounts mismatched with HR status.
- Rate of duplicate or dropped events.
- Median and high-percentile sync latency.

### 24.5. Discrepancy handling

If a departed employee's account remains active, verify source, effective date, and account status; restrict or revoke permissions per procedure; inspect access logs during the exposure window; fix the sync flow; and re-verify. Do not fix just a single record while ignoring whether other accounts were similarly affected.

## 25. Practical example: Transaction data integrity in pipelines

An e-commerce platform ingests transactions from multiple services into a data warehouse for revenue reporting. Pipelines can introduce discrepancies via dropped events, duplicate loads, wrong currency mappings, or faulty value transformations.

Controls to consider:

- Unique transaction IDs and idempotency rules.
- Versioned schemas and type checks.
- Source-to-target record count reconciliation.
- Value total reconciliation by currency and period.
- Checks for missing keys or invalid references.
- Recording pipeline code versions and run parameters.
- Quarantining failed records rather than silently dropping them.
- Re-checking after backfills or reruns.
- Recording timestamps when data is ready for reporting.

For example, the source holds 50,000 transactions while the warehouse holds 49,970. The team must determine whether the missing 30 records stemmed from transmission failures, rule rejections, or unreached load windows. If rerunning the pipeline, ensure no duplicates are created. After handling, reconcile counts and totals again, sample-check, and update affected reports.

## 26. Common mistakes

- Measuring only completeness. Populated records can still be wrong, stale, duplicated, or inconsistent.
- Equating format validity with factual accuracy. Values may fit types yet mismatch sources or business logic.
- Failing to identify authoritative sources. Multiple systems may hold conflicting values; it must be clear which source verifies and fixes them.
- Auto-fixing data without rules. Risks losing original context or introducing new errors. Requires approval and history logging.
- Checking only at ingestion. Errors can arise during transformation, storage, sharing, and usage.
- Using hashes as proof that data is accurate. Hashes help detect changes against a reference value; they do not prove initial content is accurate or the sender is valid.
- Not managing schema changes. Consumers may misinterpret or drop fields when sources change.
- Ignoring failed records in pipelines. Must quarantine, monitor, and resolve; never silently drop records.
- Collapsing all dimensions into one score. Aggregate scores can mask critical discrepancies.
- Failing to assess impact on past decisions that used bad data. Fixing current data does not address past consequences.
- Lacking owners for quality rules. Rules become stale and exceptions persist uncontrolled.

## 27. Case study exercise

An IT asset management firm draws data from three sources: procurement system, configuration management platform, and identity management tool. Risk reports show:

- 8% of assets lack an owner.
- Some devices appear twice under different IDs.
- OS status updates slowly in the asset repository.
- Some retired assets remain listed as active.
- Risk dashboards use aggregated data lacking clear lineage.

### Tasks

1. Identify critical data and dependent processes.
2. Categorize issues by quality dimension.
3. Propose authoritative sources per data field.
4. Write at least five testable quality rules.
5. Propose metrics, thresholds, and alerting mechanisms.
6. Assign data owner, steward, custodian, and consumer.
7. Propose handling for duplicates, missing owners, and stale data.
8. Identify evidence needed to prove remediation outcomes.
9. Assess impact of inaccurate data on the risk register and management decisions.

### Analysis guidance

IT assets are critical data because they support vulnerability management, accountability assignment, impact assessment, and control prioritization. Issues include: missing owners is completeness; duplicate device IDs is uniqueness; delayed OS status is timeliness; retired assets marked active involves accuracy and consistency; missing lineage is traceability.

Authoritative sources may differ per field. Procurement can be authoritative for contracts and purchase dates; CMDB for configurations and technical status; IAM for identities and permissions. Avoid designating one system as authoritative for every attribute if it does not originate that data.

Rules may include: every critical asset must have an owner; device identifier unique within scope; asset status belongs to allowed list; configuration update date does not exceed threshold; every dashboard record traces back to source and timestamp; retired assets are excluded from active counts without an exception.

Duplicate records must be reconciled via reliable attributes before merging. Missing owners must be routed to an authorized unit for confirmation. Stale data must be synced or flagged low-confidence. Post-remediation, re-verify reports and assess whether prior risk decisions require adjustment.

## 28. Self-check questions

**Question 1.** By which principle is data quality evaluated?

- A. Every dataset must share the same quality threshold.
- B. Data must be fit for its intended use and defined requirements.
- C. Data merely needs to be non-empty.
- D. The system merely needs backups.

Answer: **B**. Quality depends on purpose, context, users, and risk level.

**Question 2.** A data field passes format validation yet disagrees with the source record. What issue does this reflect?

Suggested answer: The value is syntactically valid yet factually inaccurate. Distinguish validity from accuracy.

**Question 3.** Does a hash prove the initial data is accurate?

Answer: **No**. A hash supports detecting changes relative to a trusted reference value; it does not confirm initial content accuracy or a valid data origin.

**Question 4.** Why designate an authoritative source for each data field?

Suggested answer: To establish a verification reference and know where to request fixes when systems disagree; preventing different teams from patching the same data with conflicting values.

**Question 5.** Does data profiling automatically fix data?

Answer: **No**. Profiling surveys and detects patterns, gaps, or anomalies. Fixing data requires rules, authoritative sources, approvers, and change history.

**Question 6.** Why monitor data in pipelines after ingestion?

Suggested answer: Because data can be dropped, duplicated, mis-transformed, or become stale during transmission, transformation, and consumption.

**Question 7.** What should be done when bad data is discovered to have been used in access provisioning decisions?

Suggested answer: Fix or restore data per procedure, identify affected scope and timeframe, review provisioned decisions/access, address resulting risks, and retain evidence.

---

Governing data quality and integrity enables organizations to rely on trustworthy data when operating, assessing risk, and proving control execution. When critical data has authoritative sources, quality requirements, check rules, owners, integrity controls, lineage, and remediation workflows, organizations can detect discrepancies early, limit impact, and maintain accountability across the data lifecycle.
