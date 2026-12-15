# Internal Data Export Control

Within the **Internal Data Use** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, exporting data is an operation that can transform information originally held inside a controlled system into **standalone copies that are easy to forward, edit, and hard to revoke**. CSV download buttons, PDF reports, SQL queries, database snapshots, log files, or analytical notebooks can all serve as export paths.

For example, staff handling certificate issuance only need to know **which learners meet course completion criteria**. If the Export function automatically downloads all names, emails, scores, assignments, support notes, and access histories, the export contains far too much unneeded data. The file could be mis-sent, sit indefinitely on a laptop, or auto-sync elsewhere. **Having both the exporter and the recipient belong to the organization does not automatically make the activity in-purpose or safe.**

**Internal data export control** is the set of decisions and measures defining **purpose, authorization, record scope, data fields, recipients, transmission channels, retention, traceability, and revocation/deletion mechanisms** for an export. It connects **Privacy by Design** with purpose limitation, minimization, transparency, data subject rights, sharing, retention, and privacy impact assessments.

> **Key message:** Having permission to view a screen does not mean having permission to download all the data behind that screen. An export should hold only **the minimum data for an authorized purpose, generated and delivered to the right person, inside a protected environment, with clear expiry and handling accountability**.

**Legal boundary:** Sensitive data categories, processing conditions, rights, notification duties, and PIA/DPIA requirements vary by law and context. Roles, thresholds, workflows, and timeframes in this lesson are governance illustrations; **do not assume they are universal legal requirements**.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **viewing data, querying, downloading exports, internal sharing, and transferring to third parties**.
2. Identify export paths across **CSV, XLSX, PDF, JSON, APIs, BI, SQL, notebooks, ETL jobs, backups, logs, and screenshots**.
3. Evaluate needs by **purpose, data, permissions, subjects, recipients, channels, and retention**.
4. Apply **least privilege, RBAC/ABAC, row/column permissions, view/export separation**, and risk-tiered approvals.
5. Minimize exported data via **row filtering, column allowlisting, aggregation, precision reduction, masking, and pseudonymization**.
6. Describe limitations of **anonymization, hashing, DLP, watermarks, and link revocation**.
7. Design an export service with **policy enforcement, schema allowlists, secure file delivery, auditing, and retention**.
8. Write acceptance criteria for happy paths, unauthorized access, overly broad exports, retries, permission changes, and expired exports.
9. Support subject rights and handle incidents involving mistaken exports or data leaks.
10. Use templates, traceability matrices, risk registers, scenarios, and checklists to improve operations.

## 2. Definitions and Boundaries of Internal Data Export

**Data export** is generating or transferring a data representation out of its original control boundary so another person, system, or task can use it. The output does not have to be a file: an API, query result set, clipboard copy, or new analytics store can also function as an export.

**Internal** describes an organizational scope within an operating model. It does not guarantee data is used strictly in-purpose, involves no external recipients, or incurs no privacy obligations.

| Action | Example | Risk profile |
| --- | --- | --- |
| In-app viewing | Staff views progress for an assigned course. | Source-level access controls can still be enforced. |
| Report download | Downloading a CSV of learner lists. | Creates copies easy to duplicate, over-retain, and mis-send. |
| Manual copying | Copying tables, taking screenshots, printing paper. | Hard to monitor and revoke. |
| BI/SQL queries | Query results containing personal profiles. | Can bypass product UI restrictions. |
| Scheduled export jobs | Daily auto-generated reports. | Copies accumulate while recipients or permissions change. |
| Internal system transfer | ETL from learning system to warehouse. | Expands purpose, storage locations, viewers, and retention. |
| Backup/recovery | Cloning a database for debugging. | Copies may hold all data and permissions. |
| External vendor transfer | Sending files to a research partner. | Requires external sharing workflows and applicable conditions. |

**Do not control only the Export button.** If an account is blocked from CSV downloads yet can still read the entire table via SQL, paginated APIs, notebooks, or snapshots, the underlying risk remains unsolved.

### 2.1. Exporting Is Not Wrong by Default

Certificate reconciliation, learner support, incident investigation, or fulfilling individual rights may require an export. The goal is **enabling valid needs within an assessed scope**, not banning all copies and forcing staff into workarounds.

## 3. Why Do Exports Carry Privacy Risk?

In the source application, an organization can enforce class/course permissions, mask fields, log access, expire data, and honor deletion requests. Once a user downloads a file:

- Data may sit on unmanaged devices.
- Files get forwarded to broad email lists or workspaces.
- Recipients may link the data with other purposes.
- Exports can outlive permission revocation.
- Inaccurate or corrected data persists in stale files.
- Erasure/restriction requests struggle to locate every copy.
- Fields unneeded for the task cause privacy exposure.
- Contents get fed into external AI, analytics, or cloud tools.
- Repeated scheduled files grow the risk surface over time.

**Internal operations can severely impact individuals without any external attack.** For instance, an instructor of Course A accidentally exports Course B's grades, or recruiting uses progress data meant solely for learning.

## 4. Export Paths That Must Be Inventoried

### 4.1. Human-Triggered

- In-product Download, Export, Print actions.
- CSV, XLSX, PDF, JSON, email attachments.
- Extracts from dashboards, report builders, or BI tools.
- SQL clients and notebooks.
- Support/ticketing tools or internal CRMs.
- Downloading logs, APM traces, crash dumps, and investigation files.
- Copy/paste, screenshots, data conversions, or paper prints.
- Admin consoles and file browsers over object storage.

### 4.2. System-Automated

- Scheduled reports, email digests, sync APIs.
- ETL/ELT, CDC, data warehouse exports, datamart copies.
- Service accounts executing bulk queries.
- Backups, snapshots, clones to test environments.
- Queues, internal webhooks, file shares, data lakes.
- AI/ML pipelines, feature stores, and evaluation datasets.
- CI artifacts, debug files, test results, and notebook outputs.

### 4.3. Inventory Failure Paths Too

Export files can reside in **temp directories, processing queues, job failure logs, dead-letter queues, caches, previews, backups, or vendor buckets**. Failure paths must be controlled alongside success paths.

### 4.4. Minimum Inventory Metadata

Every export path needs an **owner, trigger point, source, purpose, data categories, subject scope, recipients, destination, frequency, retention, authorization, and verification method**.

## 5. Start from Purpose and Business Need

A request saying “give me a list of all learners” is insufficient to grant access. Write:

> “To achieve [specific outcome], [authorized role] needs [minimal fields and records] for [course/cohort/period], delivered to [approved destination], used until [when], and excluded from [out-of-scope purposes].”

Example:

> “To reconcile certificate issuance for Course X in Period Y, staff managing Course X need scoped learner IDs, course IDs, and certificate eligibility statuses inside the managed workspace. Do not export support notes, login history, or other courses' data.”

This is an **example request needing evaluation**, not confirmation that a legal basis is complete.

### 5.1. A Purpose Can Often Be Met with Less Data

| Need | Option to consider first | Why? |
| --- | --- | --- |
| Measure completion rates | Aggregated counts by course/period. | No need for everyone's name/email list. |
| Reconcile certificates | Minimal fields scoped to assigned classes. | Reduces columns and affected learners. |
| Assist a ticket | Data tied to the ticket/requester. | No need for every learner's full history. |
| Troubleshoot technical bugs | Error metadata and fake data. | Avoids unneeded production clones. |
| Test algorithms | Synthetic sets or assessed de-identified data. | Reduces uncontrolled access/copy risks. |
| Investigate suspicious logins | Relevant bounded event signals. | Avoids copying all out-of-scope logs/records. |

### 5.2. Purpose Changes Require Review

Data exported for course operations **cannot automatically be used for hiring scoring, marketing, model training, or commercial sharing**. When purpose, recipients, sources, inferred data, or duration change, open a workflow review.

### 5.3. View Permission Does Not Mean Copy Permission

Read access is a **technical capability**. Export permission for an activity is a decision tied to **specific context, purpose, data, recipients, and conditions**.

## 6. Classify Data Before Exporting

| Data category | Learning platform examples | Concerns |
| --- | --- | --- |
| Identifiers | Name, email, phone, learner ID. | Linkability and disclosure risk. |
| Academic | Progress, scores, assignment contents, certificates. | Expectations, rights, and misuse harm. |
| Support | Tickets, free-text notes, attachments. | Sensitive/third-party info may appear. |
| Legally or contextually sensitive | Health records, children, biometrics, private hardships. | Special processing conditions and scope reduction. |
| Inferred | Risk labels, predicted scores, segments. | Bias, consequences, and usage rights. |
| Security | IPs, fraud signals, auth logs. | Distinct purpose, narrow rights, retention. |
| Aggregated | Group completion rates. | Small groups and overlapping-report inference. |
| Pseudonymized | Codes replacing names or emails. | Re-linkable via crosswalks or auxiliary sources. |

Do not treat column names or a “non-sensitive” label as sufficient. A nameless dataset can still re-identify people via **rare courses, age, timestamps, and auxiliary data**.

### 6.1. Fields Excluded by Default

Never include **tokens, passwords, OTPs, health notes, out-of-scope individuals' data, ad IDs, full prompts, raw clickstreams, or free-text support notes** by default in an export needing only certificate status. If a rare valid need exists, route through a **purpose- and risk-controlled workflow**.

## 7. Export Lifecycle

Workflows should cover:

1. **Request** — purpose, requester, desired outcome.
2. **Scope definition** — subjects, rows, columns, timeframe, frequency.
3. **Permission and condition check** — role, resource, purpose, decision.
4. **Data reduction** — use dashboards/aggregates if enough; filter rows/columns.
5. **Risk-tiered approval** — authorized approver and conditions.
6. **Generation** — policy enforcement, schema, error handling, temp files.
7. **Distribution** — secure destination, right person, permissions, expiry.
8. **In-purpose use** — no arbitrary reuse or distribution.
9. **Traceability and monitoring** — minimal necessary metadata.
10. **Deletion/expiration/restriction** — post-purpose, matching retention/exceptions.
11. **Verification** — copies, recipients, audits, and request closure.
12. **Re-review** — when extra exports are needed or purposes change.

Never grant permanent download privileges to solve a short-term reconciliation request.

## 8. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| **Requester** | State purpose, scope, recipients, duration; use and delete per conditions. |
| **Data owner/Product owner** | Verify genuinely needed data and business need. |
| **Privacy/Legal/DPO per actual role** | Assess purpose, rights, obligations, risks, and PIA/DPIA when needed. |
| **Security/IAM** | Assess permissions, boundaries, channels, DLP, audits, and incident response. |
| **Engineering/Data platform** | Build policy enforcement, row/column filters, file limits, and tests. |
| **BI/Analytics** | Aggregate data, reduce granularity, and check outputs. |
| **Operations/SRE** | Run jobs, storage, retention, backups, and monitoring. |
| **Approver** | Make scoped, conditional decisions within authority. |
| **Recipient/custodian** | Protect files, avoid out-of-purpose use, and dispose when need ends. |

Never assume “the requester is a team lead” means any data may be exported. For high-risk exports, consider **separating requester/approver**, four-eyes review, and step-up authentication per policy.

### 8.1. Reference RACI

| Activity | Requester | Data owner | Privacy/Security | Engineering | Approver |
| --- | --- | --- | --- | --- | --- |
| Describe purpose | **R** | C | C | C | I |
| Confirm data and scope | C | **R** | C | C | I |
| Assess conditions/risk | C | C | **R/C** | C | A per org |
| Authorize | C | C | C | C | **A** |
| Generate data and verify | I | C | C | **R** | I |
| Distribute/use within scope | **R** | C | C | **R** systems | I |
| Clean copies/close request | **R** file holder | C | C | **R** systems | I |

Organizations must adapt actual authority; the table illustrates coordination, not unified statutory duties.

## 9. Data Export Request Record

A sufficiently clear request needs:

- **Request ID, requester, team, and owner.**
- **Specific purpose** and the decision/report using the output.
- **Assessed or pending basis and processing conditions**.
- **Dataset/source** and location, noting whether inferred or sensitive data exists.
- **Expected volume, rows, columns, timeframe**, and filters.
- **Recipients**, actual list of accounts/groups.
- **Channel and destination**: managed workspace, service, file server.
- **Frequency and duration**: one-off or recurring, when it terminates.
- **Lower-data alternatives** and why rejected if inapplicable.
- **Technical conditions**: permissions, masking, logs, quotas, file expiry.
- **Approvals, conditions, risk review, and test evidence**.
- **Deletion/revocation accountability** and copy reconciliation.

Unexplained “N/A” or “Internal” entries are insufficient. If recipients or purpose remain unclear, keep status at `NeedsInformation`.

## 10. Risk Classification to Select Control Levels

| Reference tier | Scenario characteristics | Potentially appropriate controls |
| --- | --- | --- |
| **Lower in context** | Aggregated numbers, low re-identification risk, proper-role recipients. | Role-based self-service and output checks. |
| **Medium** | Identifiable data within assigned classes, clear purpose. | Row/column permissions, record limits, audits, expiry. |
| **High** | Large volume, sensitive data, cross-system, or expanded purpose. | Specialist review, data reduction, per-request approval, channel controls. |
| **Very high/unqualified** | Full production dumps, undefined recipients, unassessed basis/purpose. | Block, redesign, or assess further prior to processing. |

Evaluate **data categories, identifiability, subject count, recipients, storage locations, revocability, harms, duration, and unverified assumptions**. This scale aids prioritization, not compliance certification.

## 11. Decision Workflow Before Exporting

Ask in order:

1. Is there a defined purpose and appropriate processing conditions?
2. Can **in-source viewing, a metric, or a dashboard** replace a detailed file?
3. Does the requester have authority and current need for the dataset?
4. Are row/column bounds, timeframe, and subject groups clearly limited?
5. Do sensitive fields or inferred data need separate review?
6. Do recipients genuinely need it and where will they store it?
7. Are transmission channel, devices, permissions, and retention appropriate?
8. Are PIA/DPIA, new-purpose, or vendor reviews triggered?
9. Are there unintended intermediate copies, logs, caches, or backups?
10. Can we verify actual output matches scope and delete when need ends?

Outcomes may be **allow scoped**, **allow conditionally**, **require data reduction**, **defer**, or **deny**. Never approve requests automatically merely because they are “for work.”

## 12. Authentication, Authorization, and Purpose

**Authentication** verifies who is acting. **Authorization** determines what they may do on which resources. **Purpose limitation** asks whether exporting serves the defined purpose.

### 12.1. RBAC and ABAC

**RBAC** distinguishes roles like learner, instructor, analyst. Yet an “instructor” role does not mean viewing every course. **ABAC** or resource policies can check assigned classes/courses, permission state, data category, purpose, risk tier, and target destination.

### 12.2. Separate View, Export, and Bulk Export Permissions

Someone may view individual profiles for support yet **hold zero permission to download thousands of profiles**. Export permissions should be separate from viewing, and high-volume or sensitive-field exports may require extra conditions.

### 12.3. Never Trust Client-Asserted Parameters

A request carrying `role=admin`, `include_all_students=true`, or another class's `course_id` **is not authorization evidence**. The backend must resolve permissions from trusted sources and check each resource, not just the UI.

### 12.4. Service Accounts and Temporary Access

Scheduled jobs should never run as super-admins when one view suffices. Use **permissions scoped by source, purpose, and duration**; for emergencies, design break-glass with logging, justification, and post-review.

### 12.5. Permission Changes While a Job Runs

An async export job might start while an instructor still holds access and finish after they switched classes. Design **download-time re-verification** or invalidate the export if conditions no longer hold.

## 13. Row- and Column-Level Minimization

### 13.1. Row-Level Scope

If an exporter manages Course A, only learners in **Course A and the needed timeframe** belong in scope. The backend must verify relationships at the right time rather than trusting user-supplied filters.

### 13.2. Column-Level Scope

Certificate reconciliation may need learner ID, course ID, and eligibility result. Do not pull along email, address, notes, per-click timestamps, or phone numbers from the underlying database entity.

### 13.3. Reducing Precision and Frequency

If monthly completion reports suffice, do not export second-level timestamps. If an existing dashboard meets the need, avoid generating daily files for many people.

### 13.4. Do Not Overlook Free Text and Third Parties

A column named `notes` can contain third-party info; filtering rows by `learner_id` does not prove contents pertain only to that learner. Evaluate **free-text fields, attachments, and group data**.

### 13.5. Purpose-Bound Data Contracts

Enforce **field and source allowlists**, blocking silent column additions when source schemas evolve. Never default export endpoints to `SELECT *` or full-object serialization.

## 14. Aggregation and Reduced-Identifiability Data

When the goal is measuring course completion rates, **aggregated data** should be evaluated before exporting personal records.

| Export style | Data leaving source | Risks to check |
| --- | --- | --- |
| Raw per-learner events | IDs, timestamps, progress, behaviors. | Linkability, copy count, privacy impact. |
| Per-course learner list | Identifiable records in narrow scope. | Authorization and minimal columns. |
| Course-level rates | Group-level outcomes. | Small groups or overlapping filters may infer individuals. |
| Analysis inside controlled env | No raw exports, reports only. | Query rights and output checks. |
| Pseudonymized data | Codes replacing names; may stay linkable. | Mapping tables, stable codes, auxiliary sources. |

### 14.1. Masking Differs from Pseudonymization and Anonymization

- **Masking** hides values at one display point; originals may persist in APIs/storage.
- **Pseudonymization** removes direct identifiers yet can re-link via mappings or auxiliary data.
- **Anonymization** requires evaluating identifiability in context against applicable legal criteria.

**Deleting names, hashing emails, or using pseudonyms does not prove data ceased to be personal data.**

### 14.2. Small Groups and Overlapping Reports

If a class has only three learners, reporting how many “need special support” can expose attributes when cross-checked with the class roster. Suppressing one tiny cell can still be deduced from row/column totals. Evaluate **output sets, recipients, and auxiliary sources**, rather than applying one universal threshold everywhere.

## 15. Architecture of a Controlled Export Service

An export service should cover:

1. **Request intake:** requester, purpose, dataset, fields, timeframe, recipients.
2. **Policy decision:** resource, purpose, risk, and approval checks.
3. **Data scoping:** server-side row/column bindings; never trust clients.
4. **Output review:** sensitive data, small groups, linkability, reduction level.
5. **Generation:** schema-compliant output, protected temp files, error handling.
6. **Delivery:** authorized destinations, expiring files/links, download controls.
7. **Audit metadata:** decision, requester/downloader, dataset/version, row/column counts, timestamps.
8. **Lifecycle:** TTLs, copy controls, erasure/restriction, and recovery.
9. **Monitoring:** detecting anomalies and policy drift.

### 15.1. Never Generate Files Before Checking Permissions

If the app generates a sensitive CSV in a bucket first and checks user permissions afterward, data already escaped its source. **Authorize before querying and generating files**, and handle permission changes prior to download.

### 15.2. Notes for Asynchronous Exports

Temp artifacts, failed jobs, retries, dead-letter queues, and file metadata can all hold data. Design **authorized temp storage, TTLs, failure cleanup, and no payload logging**.

### 15.3. Never Assume Revoking a Link Recalls All Data

Once a user downloads a file, copies on machines, emails, or external workspaces do not vanish when the link expires. Restrict recipients, purpose, and retention **from the start**.

## 16. Export Formats and Secondary Risks

| Format | Risks to remember | Controls |
| --- | --- | --- |
| **CSV** | Easy to copy; user-entered text can execute as spreadsheet formulas. | Field allowlists, formula-injection defenses, test with fake data. |
| **XLSX** | Hidden sheets, comments, metadata, formula tables, copies. | Check sheets, fields, metadata, and file permissions. |
| **PDF** | Copyable text, metadata, attachments, or layers. | Strip fields, inspect content/metadata and distribution channels. |
| **JSON** | Nested objects holding out-of-scope fields. | Response schemas, never serialize entire records. |
| **Images/screenshots** | Leaks visible UI, third parties, hard to revoke. | Restrict display permissions and provide safe-handling guidance. |
| **Database dumps** | Vast scope, secrets, or mapping tables. | Block unless needed; special review, data/target/store reduction. |

**No file format is automatically safe.** Beyond file contents, filenames and paths can leak info too. Avoid embedding full names, personal statuses, emails, or tokens into filenames.

### 16.1. Formula Injection Is a Secondary Hazard to Prevent

If a CSV cell starts with user-supplied text that spreadsheets interpret as a formula, opening the file can trigger unintended behavior. **Export as text or apply escaping appropriate for target applications**, test with fake values, and consider the receiving environment. This is a file-safety control, not a substitute for privacy controls on purpose and scope.

## 17. Devices and Export Storage Locations

### 17.1. Managed Devices

Exports downloaded to unmanaged laptops can auto-sync to external clouds, sit in Downloads, or be shared via personal accounts. Policies must specify **approved devices and storage per data category**.

### 17.2. Managed Workspaces

Prefer environments offering per-user/group permissions, **revocation, audit trails, link controls, expiry, and deletion**. Still inspect real configurations; a folder named “Internal” can still have overly broad or external permissions.

### 17.3. Email, Chat, and File Servers

Internal emails get forwarded, keep attachments indefinitely, hit wrong groups, or get opened on personal devices. If dashboards or controlled links meet the goal, **prefer them over attaching personal-data files**.

### 17.4. Screenshots, Copy/Paste, and Paper Prints

Hiding a Download button alone does not remove all risks. Combine **appropriate display permissions, guidance, device controls, proportionate monitoring, and violation handling**—without excessive employee surveillance creating new privacy risks.

### 17.5. Retention Applies at the Destination Too

If a server job deletes files after one day yet staff keep downloaded copies for years, a governance gap persists. Define **file custodians, approved storage, retention limits, and disposal verification**.

## 18. Controlling BI Tools, SQL, and Notebooks

An analyst with BI access can query columns the application never exposes. The core question is **permissions on source data**, not merely permissions on shared dashboards.

### 18.1. Purpose-Bound Views

Instead of granting full-table access, create **views or datasets restricted by rows/columns per approved purpose**. For example, a reconciliation view returning only `learner_scoped_id`, `course_id`, and `completion_status` for authorized courses.

This is **one technical layer**, not a determination that the reconciliation activity itself has a valid processing condition.

### 18.2. Queries and Result Sets

BI tools often retain **query histories, cached results, scheduled deliveries, snapshots, and exported files**. These persist after source tables change, expire, or become restricted. Review retention and permissions across the entire chain.

### 18.3. Broad Query Privileges

If staff write custom SQL on source data, separate **data exploration permissions from export creation permissions**. Policies should cover query volume, field types, third-party data, purpose catalogs, and where outputs save.

### 18.4. Notebooks and Auxiliary Files

Notebooks can store:

- Data rows printed to stdout.
- Result tables in HTML exports or notebook metadata.
- Chart images with learner labels.
- Temporary CSVs, checkpoints, and model artifacts.
- AI prompts and replies used while analyzing datasets.
- Exception traces holding data or tokens.

Data teams must govern **environments, artifacts, access rights, exports, expiry, and deletion**, not just source databases.

### 18.5. Avoid Real Data When Unneeded

To test queries, prototype reports, or build dashboards, prefer **synthetic data, fake data, or properly assessed reduced-identifiability datasets**. Copying production to test is a separate processing activity requiring scope and conditions.

## 19. ETL, CDC, Snapshots, and Technical Copies

Not all exports start with a user clicking a button. Automated jobs can transfer **more data than all manual files combined**.

### 19.1. ETL/ELT and Data Warehouses

An analytics pipeline needing only per-course completion totals yet pulling **all emails, scores, notes, timestamps, and device IDs** requires a minimization review.

Maintain:

- Purpose-based data mappings.
- Field allowlists and contract versions.
- Per-dataset/consumer permissions.
- Secondary-store retention and deletion.
- Tests when new columns appear at the source.
- Detection of out-of-purpose raw payload writes.

### 19.2. CDC Can Propagate New Columns Downstream

When a source table gains a field, CDC or auto-replication can push it into the warehouse. **Existing in the source table does not authorize every consumer to receive it.**

Change reviews must check schema diffs, new sensitive fields, consumers, and filter rules before syncing.

### 19.3. Snapshots/Backups for Migrations or Debugging

Database snapshots carry vast scope: personal data, logs, crosswalks, and separately retained records. Never take a snapshot for a minor bug if lower-data options exist.

When genuinely needed, review:

- Purpose, conditions, and approvers.
- Data/source scope.
- Storage zone, encryption, and permissions.
- Where files are moved or copied.
- Time limits/exceptions and deletion methods.
- Backup/restore scenarios and previously erased records.

### 19.4. Service Accounts and Scheduled Exports

Scope permissions by **purpose, dataset, and destination**; never grant long-lived superuser access to a job needing one course's metrics. Watch for drift when owners change, schedules alter, or target systems are replaced.

## 20. DLP: Detecting and Constraining Data Flows

**Data Loss Prevention (DLP)** comprises technologies/workflows that detect, alert on, or block data leaving defined boundaries across endpoints, email, cloud, browsers, or other channels.

### 20.1. What DLP Can Help With

- Alerting on files containing high-risk data categories.
- Restricting downloads to unmanaged devices per policy.
- Blocking attachments sent to out-of-scope recipient groups.
- Monitoring unusual export record counts.
- Flagging or blocking uploads to unapproved services.
- Limiting copy actions from high-risk workspaces where supported.
- Partially detecting sensitive info via patterns, labels, or rules.

### 20.2. DLP Does Not Replace Purpose Governance

A file holding emails may be valid for one workflow yet improper for another. Character-matching DLP **cannot fully know purpose, authority, expectations, or processing basis**.

DLP may miss:

- Sensitive inferred data lacking obvious keywords.
- Encrypted exports the tool cannot inspect.
- Screenshots or printouts in certain contexts.
- Transformed data or small cohorts enabling inference.
- Authorized accounts using data out of purpose.

Thus DLP is **one layer in defense in depth**, complementing minimization, permissions, export policies, training, monitoring, and incident handling.

### 20.3. Balancing Detection with Employee Privacy

Monitoring to prevent data leakage can itself process employee personal data. Define purpose, scope, proper notices, permissions, retention, and proportionate measures; **never default to capturing every action of every person**.

### 20.4. Handling False Positives and False Negatives

DLP can wrongly block valid reports or miss sensitive content. Provide:

- Exception review channels so staff do not seek workarounds.
- Authorized reviewers with logged decisions.
- Mechanisms avoiding logging raw sensitive data into broad-access alerts.
- Periodic evaluation of accuracy, errors, and bypasses.
- Expiration conditions for exceptions.

## 21. Audits and Export Evidence

A well-governed system answers **who exported what, why, under which decision, to where, and when**. Yet audits should not become a **second warehouse stuffed with personal data**.

### 21.1. Audit Metadata to Consider

- Request/decision ID, purpose reference, and policy version.
- Requester identity within necessary scope.
- Service account and file-generating system.
- Dataset/source and list of exported fields.
- Row/course/class scope, timeframe, record count.
- Timestamps for request, approval, generation, download, expiry, and deletion.
- Identified recipient/destination.
- Approval/denial status and classification reason.
- File/object reference ID and lifecycle status.
- Relevant test/control results if traceability requires.

### 21.2. Never Audit via Full Payloads

If logs hold **entire CSVs, queries with raw data, or download-token links**, auditing creates new risk. Log appropriate metadata, protect logs, and set retention.

### 21.3. Trails Do Not Replace Authorization

Audits show an action happened; they do not stop an improper file from being created. Enforce **controls before exporting**, then use audits for monitoring, accountability, and investigation.

### 21.4. Do Not Promise Absolute Traceability

Downloaded files can be photographed, copied, or moved to unmanaged devices. Export service audits capture **creation/download events**, not every downstream copy. State monitoring limits accurately.

## 22. Risk-Tiered Approvals and Exceptions

### 22.1. When Is Extra Approval Needed?

Deeper review may be needed when:

- Exporting many individuals or multiple identifiers.
- Sensitive, children's, or third-party data is present.
- Used for a new purpose or high-impact decisions.
- Exporting to broad recipient groups or hard-to-revoke environments.
- Spanning multi-year history or joined sources.
- Involving AI/profiling or re-identifiable datasets.
- Lacking retention, custodians, or rights-handling plans.

Exact processes and thresholds must be defined by the organization; never treat these examples as statutory thresholds.

### 22.2. Decisions Must State Exact Scope

“Allow exporting course data” is too broad. Good decisions specify **purpose ID, dataset, columns, rows, subjects, recipients, duration, download limits, channel, conditions, and approver**.

### 22.3. Temporary Access and Expiration

For one-off needs, grant access **strictly during the required business window** or via an expiring link; then revoke and inspect files. For recurring tasks, build controlled pipelines rather than leaving manual file-pulling rights active indefinitely.

### 22.4. Break-Glass

For genuine emergencies, emergency mechanisms can have separate scope, short time limits, usage tagging, owner alerts, and post-review. Never turn the word “urgent” in a ticket into a bypass around all processing conditions.

### 22.5. Denial Is a Valid Outcome

If purpose is unclear, data excessive, recipients undefined, or safeguards insufficient, authorized approvers may **require redesign, aggregation, deferral, or denial**. Never force every workflow to end in Approved.

## 23. Exported Data and Data Subject Rights

Exact rights, conditions, and exceptions depend on applicable law. However, **an export does not fall outside the personal data lifecycle just because it is a file**.

### 23.1. Access and Copy Requests

When providing copies to data subjects, verify requester/authority proportionately, gather exact data, strip third-party info or apply proper limits. This is a **dedicated export workflow**, not an uncontrolled internal download button.

### 23.2. Rectification

If a score is corrected in the app, a file already sent to another team may hold the old score. Identify where exports are used and how to update/restrict them **within necessary and permitted scope**, especially when data affects decisions.

### 23.3. Erasure and Restriction

Rights requests can impact exports, analytics stores, inferred results, caches, printouts, and vendors. Never claim “deleted” just because the source database deletion succeeded. Know **recipients, manageable files, and retention exceptions**.

### 23.4. Consent Withdrawal or Objection

If a purpose relies on consent or carries objection/restriction rights, systems must know **which exports/jobs** are affected by status changes. Scheduled file deliveries must not proceed on stale state once conditions change within blocking scope.

### 23.5. Accurate Subject Identification

Exporting by self-declared names or emails risks matching the wrong person. Use **trusted mappings, identity verification, and third-party data checks**, especially for DSARs and irreversible operations.

## 24. Retention, Deletion, and Copy Governance

### 24.1. Source Retention and Export Retention Can Differ

Source databases follow business retention schedules; temporary reconciliation exports **should not inherit the same long retention** if the copy's need is shorter. Set approved durations or criteria rather than filling in an arbitrary number “just to populate the field.”

### 24.2. Places to Check

| Where data may linger | Risk | Control or question |
| --- | --- | --- |
| File staging store | Temp files, failed builds. | TTLs, ACLs, cleanup, and logs. |
| Download channel | Links, caches, download history. | Access limits, expiry, no exposed tokens. |
| Laptops/devices | Downloads, copies, sync. | Device policies and custodian accountability. |
| Email/chat | Attachments, forwarded threads. | Limit channels, recipients, retention. |
| Managed workspace | Over-shared or overdue files. | Review ACLs and clean per policy. |
| BI/result cache | Query results and scheduled exports. | Retention, permissions, and recipient checks. |
| Notebooks/CI | Artifacts, checkpoints, stdout. | Ban or reduce real data outside need. |
| Backups | Old versions resurfacing post-restore. | Cycles/exceptions and state re-application. |
| Vendors | Copies or recipient-side storage. | Conditions, accountability, and disposal evidence. |
| Printouts | No technical TTL. | Custody, storage, secure shredding when done. |

### 24.3. Never Promise Instant Deletion of Every Copy When Unverifiable

Backups, evidence, or statutory holds follow distinct rules. Separate **revoking access, deleting active operational data, excluding from exports, preventing reprocessing, backup cycles, and valid exceptions**.

### 24.4. Restore and Replay

A backup can reintroduce previously deleted/restricted data. Design mechanisms to **restore current effective state**, block out-of-purpose replay jobs, and check post-restore.

## 25. Transparency, Choice, and Purpose Limitation

### 25.1. Internal Use Must Still Match Purpose

If notices and assessed activities only describe displaying progress to learners and class instructors, sending progress files to marketing or recruiting can be a **new purpose requiring review**, even though recipients are colleagues.

### 25.2. Never Default to Consent for Every Activity

Consent may be an appropriate basis/condition in some contexts; other contexts rely on other bases and rights. Export teams must **rely on exact purpose-specific decisions**, rather than demanding a blanket checkbox or treating “saw the notice” as consent.

### 25.3. Historical Data

Permission to export for a new purpose does not automatically cover all data collected years ago. Before using legacy data for new analytics or AI, evaluate **original collection context, purpose, conditions, transparency, rights, retention, and inferred data**.

### 25.4. Never Alter Policy to Fit Improper Operations

If an audit reveals an export job running outside approved scope, never simply add a row to the inventory to “legitimize” it. **Mitigate impact, assess the processing, fix configs/code, and update records per proper decisions**.

## 26. Third Parties and the Boundary of “Internal”

A department might call a SaaS tool an “internal workspace” because employees log in with corporate SSO. Yet the vendor may still **receive and process data** under specific roles and contracts.

### 26.1. Questions to Ask

- Who operates and legally owns the receiving platform?
- Does the vendor have rights to access or reuse data for other purposes?
- Are there subprocessors or new storage regions?
- What transfer conditions apply under law?
- What data actually leaves the system and what copies exist?
- How are retention and deletion/DSARs supported at the recipient?
- Do APIs/SDKs or workspaces collect unexpected metadata?

### 26.2. App-to-SaaS Exports

Sending a learner CSV to a campaign manager, ATS, or vendor AI tool can constitute **external sharing**, even though an employee clicked export. Review purpose, conditions, and vendor—not just internal export approvals.

### 26.3. Do Not Rely on Domain Names

URLs containing “internal” or “corp” are not sole proof data stays in the right zone or is accessible only internally. Assess **actual data flows and contracts/permissions**.

## 27. AI, Inferred Data, and Export Reuse

A dataset exported to notebooks/AI can produce **new copies or inferred outcomes about individuals**. Assess:

- Model usage purpose: lesson recommendations, group analysis, or other decisions?
- What data enters prompts, feature stores, training, and evaluation?
- Are sensitive data or third parties inside files/notes?
- Do AI vendors/logs receive or retain payloads?
- Can outputs identify learners or affect opportunities?
- When source data is wrong, can results be corrected or invalidated?
- When purpose ends, how are data and copies/model artifacts handled?
- Are PIA/DPIA or new-purpose reviews required under law and risk?

**Pseudonyms or embeddings do not guarantee anonymity.** Never train models casually on existing learning data just because analysts hold warehouse access.

## 28. Privacy Risk Assessment and PIA/DPIA

A clear risk scenario describes **action → enabling condition → affected group → harm**.

Example:

> “To reconcile Course A, staff exported a CSV containing all learners platform-wide plus support notes. Because the endpoint lacked row/column security and email went to a broad list, unauthorized staff accessed academic outcomes and private disclosures, causing out-of-purpose exposure and hard-to-revoke copies.”

### 28.1. Likelihood

Consider **permissions, number of export paths, copy count, defaults, accessibility, frequency, source controls, devices, and recipients**.

### 28.2. Impact

Consider **person count, sensitivity, re-identification, wrong decisions, children, recoverability, external leakage, and scope of impacted rights**.

### 28.3. PIA/DPIA Screening

When a new activity involves sensitive data, large scale, multi-source joining, high-impact automated decisions, or complex recipients, screen and conduct assessments per **applicable legal and workflow conditions**. No universal row-count threshold in this lesson dictates when a DPIA is mandatory.

### 28.4. Inherent Risk vs. Residual Risk

- **Inherent:** prior to controls.
- **Proposed controls:** field reduction, recipient limits, approvals, file expiry, DLP.
- **Residual:** assessed only after controls are **actually implemented and tested**.

Never lower risk ratings simply because a security ticket is marked `planned`.

## 29. Sample Risk Register

~~~yaml
privacy_export_risk:
  risk_id: PRIV-EXP-007
  scenario: "Out-of-class-scope export in certificate reports"
  data_subjects:
    - learner
  affected_data:
    - scoped_learner_reference
    - course_completion_status
    - possible_support_notes_if_unfiltered
  threat_event: unauthorized_or_excessive_internal_export
  potential_harms:
    - unintended_disclosure_to_staff_outside_scope
    - unsupported_secondary_use
    - outdated_records_affecting_decisions
  initial_risk:
    likelihood: needs_evidence
    impact: needs_evidence
    uncertainty: medium
  existing_controls:
    - authenticated_staff_accounts
  planned_controls:
    - server_side_course_authorization
    - field_allowlist_for_certificate_export
    - download_expiry
    - minimal_audit_metadata
    - export_regression_tests
  residual_risk:
    status: pending_implementation_and_validation
  owner: assigned_export_data_owner
  privacy_review: pending_if_required
  approval_gate: blocked_until_requirements_pass
  review_triggers:
    - new_recipient
    - new_field
    - new_purpose
    - larger_dataset
    - changed_destination
~~~

**Illustrative sample**, not real assessment data. Items marked `pending` require decisions/evidence or remain blockers; never lower scores artificially to boost approval rates.

## 30. Purpose-Bound Export Policy Template

One technical helper is binding export requests to an **assessed policy**, not just an `export_allowed` toggle.

~~~yaml
export_policy:
  policy_id: course_certificate_reconciliation_v1
  status: draft_requires_approval
  purpose: reconcile_certificates_for_assigned_courses
  requester:
    allowed_roles:
      - authorized_course_operations
    subject_relation: assigned_course_only
  source:
    dataset: course_completion
    data_owner: assigned_learning_data_owner
  allowed_columns:
    - learner_scoped_reference
    - course_id
    - certificate_eligibility_status
    - certificate_issue_day
  prohibited_without_new_review:
    - health_support_notes
    - unrelated_course_history
    - raw_email
    - authentication_secrets
    - device_activity_stream
  row_scope:
    condition: current_assigned_courses_and_approved_period
  output:
    preferred_mode: controlled_workspace
    allowed_formats:
      - csv_with_safe_cell_handling
      - managed_report
    prevent_unapproved_external_sharing: true
    file_expiry_ref: approved_schedule_required
    recipient_scope: designated_course_operations_team
  safeguards:
    require_authenticated_user: true
    enforce_server_side_authorization: true
    require_approval_for_high_risk_variants: true
    exclude_raw_payload_from_audit_log: true
    link_download_to_current_authorization: true
  lifecycle:
    custodian: assigned_requester
    retention_policy_ref: pending
    deletion_evidence_ref: pending
  privacy_review:
    purpose_conditions: pending
    residual_risk_review: pending
  release_gate:
    active: false
    blockers:
      - confirm_purpose_and_legal_conditions
      - confirm_retention_and_delivery
~~~

### 30.1. Why Leave Status as Pending?

This is a **schema example**, not a signed policy. A YAML key named `approved` or a field `active=true` **does not establish valid processing conditions**. Authorized decision-makers must decide per workflow, and systems must verify actual enforcement.

### 30.2. Policies Must Be Versioned

When adding fields, changing recipients, exporting deeper history, or changing purpose, the current policy does not automatically cover changes. **Reconcile version, conditions, and change records.**

## 31. Pseudocode for a Controlled Export Service

~~~text
function requestDataExport(request, authenticatedActor):
    purposePolicy = loadApprovedExportPolicy(request.purposeId)

    if purposePolicy is missing or not active:
        return EXPORT_NOT_ALLOWED

    if not actorAuthorizedForPolicy(authenticatedActor, purposePolicy):
        return GENERIC_FORBIDDEN

    requestedScope = validateRequestedScope(request, purposePolicy)

    if not subjectAndResourceScopeAllowed(
        authenticatedActor,
        requestedScope,
        purposePolicy
    ):
        return GENERIC_FORBIDDEN

    if request.columns contains fieldsOutside(
        purposePolicy.allowedColumns
    ):
        return REQUIRES_REVIEW_WITHOUT_LOGGING_FIELD_VALUES

    if requiresAdditionalApproval(request, purposePolicy):
        if not approvalValidForExactRequestVersion(request):
            return HOLD_FOR_APPROVAL

    if not destinationPermitted(request.destination, purposePolicy):
        return DESTINATION_NOT_ALLOWED

    queryPlan = buildServerSideScopedQuery(
        purposePolicy,
        requestedScope,
        request.columns
    )

    result = executeWithLimits(queryPlan)

    if resultFailsOutputRiskChecks(result, purposePolicy):
        return HOLD_FOR_SAFE_REVIEW

    exportRef = createProtectedExpiringExport(
        result,
        purposePolicy,
        authenticatedActor
    )

    auditMetadataWithoutRawData({
        requestId: request.id,
        policyVersion: purposePolicy.version,
        exportRef: exportRef.id,
        rowCount: result.rowCount,
        fieldSet: request.columns,
        actorRef: authenticatedActor.scopedId
    })

    return exportRef
~~~

### 31.1. Before Generating the File

Purpose, permissions, rows/columns, risks, and download destination must be checked before writing data to file storage. For async jobs, ensure **the decision remains valid when the job executes**.

### 31.2. When Downloading the File

~~~text
function downloadProtectedExport(exportRef, authenticatedActor):
    metadata = loadExportMetadata(exportRef)

    if metadata is expired or revoked:
        return NOT_AVAILABLE

    if not currentActorAuthorizedToDownload(
        authenticatedActor,
        metadata
    ):
        return GENERIC_FORBIDDEN

    if not policyVersionStillAllowsDownload(metadata):
        return REQUIRE_REVIEW_OR_REGENERATION

    recordMinimalDownloadMetadata(metadata, authenticatedActor)

    return streamProtectedFileWithApprovedResponseHeaders(metadata)
~~~

### 31.3. Pseudocode Alone Is Insufficient for Production

Add real authentication, parameter validation, async handling, transactions, replay protection, race-condition safety, rate limits, file-state reconciliation, key/storage security, file-object permissions, monitoring, and specific obligations.

Do not read the pseudocode as saying **every automated export requires the exact same approval workflow**; control strictness depends on assessed purpose, data, and risk.

## 32. Approval and Export Flowchart

~~~mermaid
flowchart TD
    A["Data export need"] --> B["Describe purpose, recipients, scope"]
    B --> C["Check purpose/conditions and source data"]
    C --> D{"Can dashboards or aggregates suffice?"}
    D -- "Yes" --> E["Prefer lower-data option"]
    D -- "No/Insufficient" --> F["Limit rows, columns, time, granularity"]
    E --> G["Classify risk, verify permissions"]
    F --> G
    G --> H{"Conditions for export met?"}
    H -- "Unclear" --> I["Add info, review, or redesign"]
    I --> B
    H -- "No" --> X["Deny/do not enable"]
    H -- "Yes, needs approval" --> J["Approver decides within scope"]
    H -- "Yes, self-service allowed" --> K["Source-level policy enforcement"]
    J --> L{"Approval matches exact request?"}
    L -- "No" --> X
    L -- "Yes" --> K
    K --> M["Generate minimal export into protected zone"]
    M --> N["Verify downloader and receiving channel"]
    N --> O["Log audit metadata, monitor"]
    O --> P["Purpose ends: delete/restrict, verify"]
    P --> Q["Periodic review and on changes"]
~~~

### 32.1. Non-Skippable Checkpoints

- Block **before file generation** if permissions/conditions are unmet.
- Never turn “view data” into “export data” automatically.
- For risky exports, verify **approver and decision scope**.
- Track **temp files, released files, recipients, and expiry**.
- Never count a user clicking “Delete” in the UI as proof all copies vanished.

## 33. Acceptance Criteria in Gherkin

~~~gherkin
Feature: Course-scoped certificate data export

  Scenario: Staff exports assigned course
    Given staff holds active permission for course A
    And certificate reconciliation purpose conditions are met
    When staff requests progress export for course A
    Then server fetches only records for course A and approved period
    And file contains only fields from the reconciliation contract
    And contains no support notes or other courses' data
    And export has appropriate permission and expiration rules

  Scenario: Staff alters course parameter
    Given staff holds permission only for course A
    When request asks to export course B
    Then API denies access to course B data
    And error response leaks no course B learner info

  Scenario: Request adds sensitive column
    Given policy allows only learner ID and certificate status
    When request includes support_health_note
    Then out-of-contract column is excluded from the file
    And system logs neither that column's values in logs nor responses
    And scope change routes to workflow review

  Scenario: File expires
    Given export has expired or been revoked
    When user reopens the link
    Then system does not serve the file
    And denial is logged with minimal metadata

  Scenario: Permissions change while job runs
    Given an export job is processing
    And course permission is revoked prior to download
    When user attempts to download the file
    Then system re-checks current conditions
    And does not deliver the file if permission is no longer valid

  Scenario: Data exported and user rectifies info
    Given an export contains individual progress data
    When source data is validly rectified
    Then workflow identifies affected exports and recipients
    And handles exports per permission scope, retention, and approved decisions
~~~

**The scenarios above illustrate test behavior**, not replacing basis, retention, and rights assessments. A passing UI test does not prove SQL, notebooks, export APIs, and scheduled jobs comply too.

## 34. Export System Test Matrix

| Test category | Scenario | What to verify |
| --- | --- | --- |
| **Authorization** | User swaps `course_id`, `tenant_id`, `learner_id`. | No export outside authorized resources and roles. |
| **Schema** | Request adds unknown fields or nested objects. | Excluded from files/logs outside scope. |
| **Minimization** | Only statistics needed. | Non-person-specific option exists. |
| **Volume** | Export count exceeds scope. | Quotas and appropriate approval/review apply. |
| **Temporary rights** | Permission expires between generation and download. | Re-checked or denied appropriately. |
| **File delivery** | Link forwarded or expired. | Blocks unauthorized/unconditional access. |
| **Audit** | Successful/failed exports. | Accurate metadata; no raw files or tokens logged. |
| **Format** | CSV contains formula-like values. | Safe spreadsheet-handling applied. |
| **BI/SQL** | Querying via channels outside UI. | Dataset/view permissions and export boundaries hold. |
| **Jobs** | Scheduled exports or service accounts. | Consumers, fields, frequency, and owner match. |
| **Errors and retries** | Job failure, partial files, DLQ. | No leaked data copies or indefinite temp files. |
| **Storage** | File placed in wrong bucket/workspace. | Appropriate ACLs, storage zone, and retention. |
| **DLP** | Alerts or exceptions. | No sensitive alert logs created; proper review exists. |
| **DSAR** | Source data rectified/erased/restricted. | Affected exports can be traced. |
| **Backup/restore** | Restoring expired files. | Current policies re-applied. |
| **Vendors** | SaaS tool receives export. | Recipient role/conditions reviewed, not assumed internal. |
| **Privacy drift** | Adding columns/recipients/SDKs. | Change triggers and policy versioning fire. |

### 34.1. Tests Should Use Fake Data

Create fake profiles with colliding names, different classes, fake sensitive fields, and canary values. Never export real learners' data into test environments to prove controls work.

### 34.2. Test at Real Boundaries

Inspect actual output files and payloads from exporters, download endpoints, object storage, logs, BI caches, and jobs. Checking only UI previews is insufficient.

## 35. Out-of-Scope Export Incident Workflow

When an export contains out-of-scope individuals' data, goes to the wrong recipient, or was generated out of purpose, apply the following steps per policy and law.

### Step 1 — Detect and Record

Record **timestamp, source, data categories, system, recipients, or suspected scope**, without pasting sensitive files into broad-access tickets.

### Step 2 — Contain

Where appropriate, **stop jobs, invalidate links, restrict permissions, or block subsequent exports**. Never destroy evidence subject to preservation obligations before authorized teams decide.

### Step 3 — Determine Actual Contents

Identify **which fields, whose records, how many subjects, which exports, since when**, and whether sensitive/children's/third-party data is present. Investigations must preserve minimal access.

### Step 4 — Identify Destinations

Audit **generation storage, downloaders, devices, email/chat, file servers, cloud, BI/notebooks, backups, vendors, and secondary copies**. Never assume a file went unread just because one service shows no download event.

### Step 5 — Assess Impact and Obligations

Security/Privacy/Legal and owners assess consequences to individuals, processing conditions, risks, and notification duties if any. **Never say no reporting is needed because “it stayed inside the company.”**

### Step 6 — Handle Copies

Per decisions: revoke permissions, require copy deletion/restriction, handle data in secondary stores and recipients, and retain controlled evidence if obligated.

### Step 7 — Fix Root Cause

Fix **row filters, column allowlists, IAM, export code, link expiry, recipient groups, DLP, or policies**; add regression tests.

### Step 8 — Verify and Close

Verify no more improper exports occur via the same path, confirm data handling and residual risk, record owners, lessons, and review triggers.

### 35.1. Do Not Just Fix the Query

If the file was already generated or sent, patching SQL today only stops future exports. **Assess data that already left scope and actual copies.**

### 35.2. Balancing Accountability and Employee Privacy

Investigations do not need broad copies of employee activity history. Collect only necessary scoped evidence, with an accountable owner and appropriate retention.

## 36. End-to-End Example: Certificate Issuance Reconciliation

An operations team of 12 manages multiple courses. They request a **“Download list of all learners and results”** feature for monthly certificate verification.

### 36.1. Step A — Purpose

Only **learners eligible for certificates in assigned courses and periods** need reconciliation. The purpose does not need multi-year academic records, support notes, or unrelated courses.

### 36.2. Step B — Initially Proposed Data

| Column | Initially proposed | Reference decision |
| --- | --- | --- |
| Scoped learner ID | Yes. | Keep if genuinely needed for reconciliation. |
| Course and term | Yes. | Keep. |
| Eligibility status | Yes. | Keep. |
| Certificate issue date | Yes. | Keep if needed. |
| Email | Yes. | Check if needed or if internal reference ID works. |
| Per-assignment scores | Yes. | Drop if only reconciling status. |
| Assignment contents | Yes. | Exclude from this feature. |
| Support notes | Yes. | Exclude from routine exports. |
| IP/login history | Yes. | Unneeded for reconciliation purpose. |
| Academic prediction label | Yes. | Different purpose; never include by default. |

### 36.3. Step C — Resource-Based Permissions

Staff member X is assigned Courses A and B; they must **not export Course C** even if they know `course_id`. Support admins may view certain details for troubleshooting yet do not automatically hold rights to download everything.

### 36.4. Step D — Delivery Method

Compare:

- Course-level stats dashboards for routine viewing.
- Row/column-bounded files for reconciliations truly needing exports.
- Managed workspaces or authenticated, TTL-bound links with narrow recipients.
- Do not send daily files if reconciliation is only periodic.

### 36.5. Step E — Decision

Example conditional decision: **export only approved columns, only for assigned courses, into a controlled workspace, with file custodians and post-reconciliation disposal schedule, metadata audits, and endpoint tests**.

This is not a legal decision for a specific product; actual conditions must be verified by the organization.

### 36.6. Step F — Testing

Attempt changing `course_id` to an unassigned course, requesting `notes`, opening expired links, changing permissions mid-job, calling direct APIs, and recovering temp files. Inspect logs and buckets too, not only the download page.

## 37. Bypass-Prone Situations

### 37.1. Download Button Disabled on Dashboard, API Left Open

Staff can call endpoints directly or query the same data via BI. Enforce **controls on the server and source data**, not CSS/hidden buttons.

### 37.2. Splitting Exports to Evade Quotas

If the system only caps rows per file, someone can export repeatedly across pages. Check **cumulative volume within a time window or per need**, balancing business operations and risk.

### 37.3. Validly Authorized File Gets Forwarded

The initial recipient may be authorized while subsequent recipients are not. Govern **sharing mechanics, time limits, handling culture, proportionate DLP**, and permission revocation.

### 37.4. New Fields Auto-Exported via `SELECT *`

A schema update adding special support columns can slip into legacy exporters. Use **allowlists and schema contract tests**, triggering reviews on change.

### 37.5. File Generated for Someone Who Lost Permissions

A slow job completes after course assignment changes. Re-check **permissions at delivery time** or per defined policy.

### 37.6. “Aggregated Data” Yet Individuals Remain Identifiable

A report containing a single-learner group or overly granular filters can leak individual attributes. Assess **small groups, auxiliary data, and overlapping reports**.

### 37.7. Incident Export Stored Indefinitely

An incident file may require workflow retention, yet should not sit forever in a Downloads folder. Define **investigation purpose, exceptions, and end-of-life**.

## 38. Practice Exercises

### Scenario A — Exporting Whole Company to Email One Class

A staff member handling only Course A wants to download names, emails, and grades for all courses to filter manually.

**Question:** Why should this request be narrowed?

**Hint:** The purpose only needs Course A learners and essential fields; filter at source instead of exporting the whole table. Assess sending channel and communication purpose.

### Scenario B — BI Report Public by Link

A dashboard restricts viewing to the right group, yet export generates a URL anyone with the link can download.

**Question:** Which controls are missing?

**Hint:** Must check downloader/conditions on download, link expiry, auditing, and forwarding risk; never treat a long URL as sufficient protection.

### Scenario C — Experimental Data in Notebooks

An analyst exports 100,000 rows of learner data to a personal notebook environment to test a model.

**Question:** Is there a less intrusive option?

**Hint:** Fake/synthetic data or managed workspaces, field reduction, permissions, retention, and AI purpose review if inferred data arises.

### Scenario D — Auto-Expanding Recipient Lists

A job emails certificate reports to a mailing list. After re-orgs, the group includes people no longer managing courses.

**Question:** Which conditions must be monitored?

**Hint:** Current role/resource permissions, recipient group reviews, send schedules, old attachments, and controlled links.

### Scenario E — Deleted Data Reappears

An old export includes a learner whose erasure request was already fulfilled within scope. An employee re-imports the old file into CRM.

**Question:** At which layers is protection needed?

**Hint:** Export lifecycle, custodian accountability, import checks, erasure/restriction status, replay, and copies—not just deleting the source DB.

### Scenario F — File Protected by Shared Password

Staff emails sensitive data internally and shares the password in the same email thread.

**Question:** Is this sufficiently controlled?

**Hint:** No. Check recipients, necessity, channel, permissions, expiry, and forwarding risk; a file password alone does not address purpose or copies.

### Scenario G — Export to Support Incident Investigation

SRE needs logs for a suspect account; they request the entire database because “it's faster.”

**Question:** How to meet the need while reducing risk?

**Hint:** Fetch only relevant logs/metadata within the needed timeframe, account, and systems; authorized emergency mechanisms and minimal evidence.

### Scenario H — Assumed Internal Partner

An employee uploads a CSV to a SaaS tool accessed via corporate SSO to build a dashboard.

**Question:** Why must scope be reviewed?

**Hint:** The vendor may be an external recipient; evaluate purpose, transferred fields, contracts, processing region, permissions, retention, and transferred data.

### Scenario I — AI Labels in Reports

The Data team adds a “dropout likelihood” column to progress reports sent to all instructors.

**Question:** What needs reviewing?

**Hint:** Purpose and inferred data, accuracy, harms, permissions, recipients, retention, PIA/DPIA when needed; never treat a new column as a minor tweak.

### Scenario J — Chunked Exports Bypassing Limits

Per-file limit is 1,000 records. A user generates 50 consecutive files across different pages.

**Question:** Is per-file volume control enough?

**Hint:** Check cumulative scope and frequency by requester/purpose within an appropriate window, chunking behavior, and legitimate business patterns.

## 39. Metrics and Monitoring

| Metric | Reference measurement | Avoid misinterpretation |
| --- | --- | --- |
| **% exports with purpose/owner** | Exports with defined purpose/owner / total inventoried exports. | Do not omit SQL, jobs, notebooks, and APIs from denominator. |
| **% exports data-minimized** | Row/column/aggregation alternatives evaluated. | Do not just count checkboxes. |
| **Out-of-scope denials** | Server blocks out-of-scope courses/tenants/users. | Distinguish test traffic from real incidents. |
| **High-risk export count** | By data, scale, destination, and purpose. | Risk tiers must reflect context. |
| **File expiry coverage** | Files with expiry/owner / files needing governance. | Revoking links does not delete downloaded copies. |
| **Row/column control coverage** | Export flows with valid tests and policies. | Do not check UI alone. |
| **Export cleanup time** | Time from purpose end to verified handling in scope. | Valid retention exceptions and backups exist. |
| **Out-of-scope recipients** | Verified incidents/near misses. | Zero does not prove zero risk if unmeasured. |
| **Change reviews completed** | Schemas, recipients, SDKs, purposes, regions. | Fewer reviews isn't good if changes skipped review. |
| **DSAR and export lineage** | Affected exports traceable and handled. | Never claim tracking of all unmanaged copies. |

**Never build a monitoring system more intrusive than the activity it aims to protect.** Choose proportionate audit metadata, log permissions, and retention with clear purpose.

## 40. Common Misconceptions

| Misconception | Why wrong/incomplete | Better practice |
| --- | --- | --- |
| “Internal, so anyone can receive the file.” | Needs and purposes differ. | Need-to-know, role/resource authorization. |
| “View permission means full export permission.” | Exports create hard-to-revoke copies. | Separate view, export, bulk export permissions. |
| “Logged in is enough.” | Fails to check resource, purpose, and recipient. | Server-side authorization. |
| “Small CSV exports are safe.” | Can hold sensitive info or rare cohorts. | Assess data and harms, not just file size. |
| “Hashed emails are anonymous.” | Values can still be linked or guessed. | Evaluate pseudonymization and auxiliary sources. |
| “We have DLP so no review needed.” | DLP misses false negatives and lacks full purpose context. | Defense in depth and contextual approvals. |
| “Disabling the Download button suffices.” | SQL/API/notebooks/snapshots offer other paths. | Control at source and data boundaries. |
| “Files in internal buckets are safe.” | ACLs, links, retention, broad permissions may fail. | Test access and lifecycles. |
| “Deleting the link recalls all copies.” | Downloaded files remain. | Govern destinations and custodians. |
| “Audits prevent data leaks.” | Audits record trails; they don't block every leak. | Enforce before export. |
| “Aggregated data is never personal.” | Small groups, overlapping inference. | Check re-identification risk. |
| “Approved legacy jobs run forever.” | Purposes, rights, schemas, recipients evolve. | Versioning and change control. |
| “Backups don't count as exports.” | Snapshots are massive copies. | Govern storage, purpose, and recovery. |
| “Recipient uses SSO so not a vendor.” | SSO doesn't decide legal role. | Identify receiving entity and sharing conditions. |
| “Primary DB deleted so old files don't matter.” | Copies persist independently outside source. | Traceability, retention, and export handling. |

## 41. Self-Check Questions

**Q1.** Why does view permission not automatically include export permission?

*Hint:* Exporting creates standalone copies easy to forward and hard to control via source permissions/retention; requires separate purpose and scope checks.

**Q2.** If a file goes only to a colleague, are privacy issues guaranteed absent?

*Hint:* No. Internal sharing still faces purpose limits, need-to-know, data scope, and processing obligations.

**Q3.** Why can an ID-only export still involve personal data?

*Hint:* Codes may be stable or have mapping tables and linkability to individuals.

**Q4.** What does row-level security achieve?

*Hint:* Restricts records by authorized resources/subjects, e.g., only courses an instructor manages.

**Q5.** What does a column-level allowlist achieve?

*Hint:* Prevents unneeded fields, like private support notes or auth data, from entering files.

**Q6.** Can DLP replace purpose assessment?

*Hint:* No. DLP flags/blocks certain patterns yet lacks full context of conditions and harms.

**Q7.** Why is disabling a link insufficient to guarantee data deletion?

*Hint:* Files may already be downloaded, copied, emailed, or stored in backups.

**Q8.** In an async export, what must be checked at download time?

*Hint:* Permissions, approval status, and whether conditions still hold; the requester might have lost access.

**Q9.** Is purpose review needed when the same dataset is reused for a recruiting model?

*Hint:* Likely a new purpose with distinct harms and conditions. Never treat DB read access as AI permission.

**Q10.** If testing reveals an export included other people's data, is fixing the SQL query enough?

*Hint:* No. Investigate generated files/destinations, impact, obligations, copy handling, and regression tests.

**Q11.** Is class-aggregated data always impossible to re-identify?

*Hint:* No. Small classes, overlapping filters, and auxiliary sources can deduce individuals.

**Q12.** Does an approved report stay valid automatically after adding a sensitive column?

*Hint:* Not automatically. Requires data contract/versioning and change review.

## 42. Internal Data Export Control Checklist

### 42.1. Before Generating Exports

- [ ] Specific purpose and usage outcome described.
- [ ] Requester and data owner identified.
- [ ] Activity falls under assessed processing conditions or routed for review.
- [ ] Non-file options evaluated: dashboards, in-source queries, aggregates.
- [ ] Dataset, source, subjects, timeframe, and volume clarified.
- [ ] Appropriate row-level and column-level scopes defined.
- [ ] Sensitive, third-party, children's, and inferred data checked where relevant.
- [ ] Small-group/re-identification risks evaluated for aggregates or pseudonyms.
- [ ] Recipients/storage destinations and expiry defined.
- [ ] Risk tier and approval conditions decided.
- [ ] Never equate read access with export sufficiency.

### 42.2. During Generation and Distribution

- [ ] API enforces server-side authorization, never trusting client-asserted roles/filters.
- [ ] Data scope and contracts enforced prior to file creation.
- [ ] Quotas and controls cover repeated exports by need/risk.
- [ ] Formats checked, including spreadsheet formula-injection risks where relevant.
- [ ] Filenames, logs, and URLs expose no unneeded data or tokens.
- [ ] Temp files/failed jobs/retries have protections and expiry.
- [ ] Files delivered via approved channels/devices and workspaces.
- [ ] Permissions checked at download time when required by design.
- [ ] Never auto-send attachments to broad groups or public links.
- [ ] Audits log necessary metadata without duplicating raw datasets.

### 42.3. Post-Export and Upon Changes

- [ ] File custodians understand permitted purpose and conditions.
- [ ] Appropriate retention and disposal mechanisms cover exports, workspaces, caches, jobs, and backups.
- [ ] Exports remain traceable within governed system scope.
- [ ] Access, rectification, erasure, or restriction requests account for related exports.
- [ ] Reviews trigger when adding fields or changing recipients, purposes, vendors, schemas, or regions.
- [ ] Scheduled jobs and service accounts undergo periodic permission reviews.
- [ ] SQL, BI, notebooks, and API paths tested alongside export buttons.
- [ ] Proportionate drift monitoring and DLP avoid excessive employee surveillance.
- [ ] Runbooks exist for mis-sent or out-of-scope exports.
- [ ] Blockers are never flipped to approved via manual overrides.
- [ ] Post-incident, controls are re-tested with remediation evidence.
- [ ] Content/conditions updated to match applicable law and policy rather than clinging to stale templates.

## 43. Summary

**Internal data export control** means preserving privacy boundaries even after data leaves its source application. Those boundaries include **specific purpose, minimal data, right recipients and resources, secure channels, defined expiry, traceability, rights handling, and mistake remediation**.

Never focus only on the CSV download button. **BI, SQL, APIs, notebooks, ETL, snapshots, backups, scheduled jobs, and AI** can all spawn copies or new processing purposes. Combine **source/row/column permissions, risk-tiered policies and approvals, destination limits, DLP as a supporting layer, metadata audits, and controlled file lifecycles**.

Within **SECURITY_DATA_PROTECTION_PRIVACY**, this puts **Privacy by Design** into practice across the entire personal data lifecycle: purpose specification, collection/use minimization, transparency notices, choice where applicable, rights support, sharing boundaries, retention/deletion, and risk-based impact assessment.

**Final takeaway:** A good export is not measured by how fast it downloads or how many columns it packs, but by whether it **delivers just enough info for the right job, strictly to authorized people, with a clear endpoint and verifiable running controls**.
