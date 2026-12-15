# Data Exports via Files and Reports

> **Chapter:** Data Sharing and Disclosure  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — learning how to protect privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing governance, retention, deletion, and impact assessments.  
> **Focus:** Designing, executing, and verifying **exporting data into files or reports** so that only necessary data reaches the right person, for the right purpose, at the right time, and within approved permission scope; while managing copies created upon download, delivery, sharing, or integration with external systems.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why exporting files or reports is an activity involving **using, copying, and potentially disclosing personal data**, even when triggered by a logged-in employee.
2. Distinguish **operational exports**, **internal reports**, **enterprise customer reports**, **vendor sharing**, **public publication**, and **data subject rights exports**.
3. Define boundaries of **purpose, processing conditions, recipients, records, data fields, timeframes, granularity, and duration** before generating an export.
4. Apply **row-level and field-level authorization**, data minimization, masking, aggregation, and small-group limits to files and reports.
5. Identify format-specific risks of **CSV, XLSX, PDF, JSON, and ZIP**: hidden data, metadata, spreadsheet formulas, formatting coercion, derived data, and embedded content.
6. Design workflows for **export request → permission check → file generation → temporary storage → secure delivery → expiration/deletion → verification**, including background exports.
7. Protect files in **object storage, email, share links, applications, endpoints, and vendors**, understanding practical limits of TTLs, signed URLs, and access revocation.
8. Design audit metadata, reconciliation evidence, and incident response without building excessive personal data stores.
9. Test risks of **re-identification from aggregate reports, small cohorts, and differencing queries**, without treating name removal as sufficient anonymization.
10. Build test matrices and impact assessments for learning-report export scenarios in multi-tenant SaaS environments.

## 1. Opening Scenario: One Export Button Can Break Permission Boundaries

An online learning platform has a "Learner Progress" dashboard. Instructors may view completed learner counts and average scores in their assigned classes. Product adds an **Export CSV** button so instructors can download reports.

On the UI, the table shows only:

- Class name.
- Learner count.
- Completed count.
- Completion rate.

Yet the system generates the CSV using a shared Data-team query:

~~~sql
SELECT * FROM learner_progress
WHERE tenant_id = :tenant_id;
~~~

The downloaded file contains `learner_id`, emails, per-assignment grades, internal notes, and access history for every learner in the tenant, including classes the instructor does not teach.

There is no hacker. The user is logged in. Product built the button exactly per the "download CSV" ticket. Still, the export **exceeded row-level permissions, field scope, and reporting purpose**.

> **Key Takeaway:** Export security is not proven by showing the Export button only to valid roles. Verify **generated file contents, record scope, data fields, storage locations, recipients, and what happens to the file after download**.

This lesson focuses on the **boundary leaving the system**: every file or report can persist outside the authorization, rectification, deletion, and monitoring controls enforced by the origin database.

## 2. "Data Export" Has Many Forms and Consequences

**Export** is the operation of generating or providing a data representation usable outside the original source. **Disclosure** is making data known or accessible to a recipient. Not every export is external disclosure, yet **every export creates an additional usage path and copy requiring governance**.

| Export Type | Example | Destination | Specific Checks Required |
| --- | --- | --- | --- |
| **Online view report** | Course completion rate dashboard | Authorized internal users | Rows/fields, filters, small groups, caching |
| **Internal file download** | CSV for assigned Data Analyst | Employee's machine/workspace | Task, export permission, storage location, usage expiry |
| **Enterprise customer report** | Contractual class progress XLSX | SaaS customer administrators | Legal roles, tenant, recipients, scope |
| **Scheduled report** | Monthly PDF sent to managers | Scheduled distribution list | Recipient review, changing permissions, retention |
| **Machine-to-machine integration** | JSON/CSV sent via approved API/SFTP | Another system or vendor | Purpose, data contract, agreement, target address |
| **Individual rights export** | Data copy provided to valid requester | Data subject/eligible representative | Verification, rights scope, exceptions, format, right recipient |
| **Website publication/download** | User-shared certificate list | General public or link holders | Publicity level, search indexing, retraction, copying |
| **Investigation dossier** | File inspecting a specific incident | Designated response team | Authority, evidence preservation, access, duration |
| **Backups/recovery** | System snapshot | Operational infrastructure | Do not equate backups with business exports; restrict access and retention |

**Download ≠ permission to onward-share.** Someone authorized to receive a report for a specific job is not permitted to upload it to personal cloud storage, send it to friends, use it for ads, or build new profiles.

### 2.1. Clarify "Who Is the Recipient"

Recipients may include:

- Learners viewing their own data.
- Assigned instructors or support staff.
- Organizational customers using a SaaS service.
- Processors, subcontractors, or vendors.
- Competent authorities under applicable circumstances and conditions.
- The public or anyone holding a URL.

Calling something an "internal report" does not ensure recipients are only those with a need. A company chat channel with hundreds of members or a cloud folder with link-sharing enabled can create far broader disclosure than intended.

### 2.2. File Generation Itself Is a Processing Activity

Even before delivery, the job already **retrieves, aggregates, transforms, and stores** personal data. Without a valid need, do not generate exports merely "to have ready just in case."

## 3. Six Questions to Answer Before Exporting

Every data export request should have concrete answers:

1. **Purpose:** what outcome requires the file/report? Can less intrusive metrics or online views suffice?
2. **Requester and recipient:** who may trigger it, who needs the results, who can access the link?
3. **Source and subjects:** which tenants, classes, learner groups, timeframes, and data sources?
4. **Fields and granularity:** are individual IDs, per-assignment scores, and emails needed, or only statistics?
5. **Conditions and duties:** what lawful bases/conditions, data rights, customer/vendor agreements, legal limits, or controls apply?
6. **Lifecycle:** how is the file generated, encrypted, stored, sent, downloaded, expired, destroyed, and reconciled?

If purpose or recipient cannot be answered, do not enable individual-level exports just because the API supports it.

### 3.1. "Needing Data" Differs from "Wanting a Copy"

A team needing only learner completion rates does not necessarily need `learner_id`. Someone debugging a sync error can use `trace_id` and masked data rather than exporting full learning history.

### 3.2. Approved Purpose Does Not Permit Every Format

A report viewable on a dashboard may not be permitted for **bulk download**, because files expand distribution risk. Separate permissions for `VIEW`, `EXPORT`, `SHARE`, and `PUBLISH` when risks differ.

## 4. Inventory Data Flows Before Designing Exports

You cannot govern disclosure without knowing **where data comes from and where it goes**.

~~~mermaid
flowchart LR
    SRC["Learning DB / Profile DB"] --> Q["Authorized Query"]
    ENR["Enrollment + Role Registry"] --> Q
    POL["Purpose / Export Policy"] --> Q
    Q --> MASK["Row + Field Projection<br/>Minimize / Aggregate"]
    MASK --> JOB["Export Worker"]
    JOB --> OBJ[("Restricted Object Storage")]
    JOB --> AUD[("Evidence / Audit Metadata")]
    OBJ --> DL["Authenticated Download API"]
    DL --> REC["Authorized Recipient"]
    OBJ -.-> TTL["Expiry / Deletion Job"]
    REC -.-> OUT["Local Device / External Copy"]
    OUT -.-> LIMIT["Outside system's automatic<br/>retraction scope"]
    JOB --> VEN["Approved Vendor Transfer"]
    VEN --> VREC["Vendor Receipt / Reconciliation"]
    VREC --> AUD
~~~

The diagram depicts a controllable design; not every export flow needs identical technology. The **Local Device / External Copy** branch highlights that once a file leaves the system, the organization cannot automatically delete or retract all copies.

### 4.1. Data Lineage of a File

A report file may combine:

- Learner profiles.
- Enrollments and class/instructor relationships.
- Grades and progress.
- Payment details.
- Events/telemetry.
- Inferred data or internal labels.

Each source has distinct purposes, retention periods, and access rights. **Joining multiple tables** can create output more sensitive than any individual table.

### 4.2. Easily Overlooked Points

- Temp files on worker machines.
- Browser memory or disk caches.
- Queue payloads containing raw data.
- Job logs printing file paths or sample rows.
- Email attachments and mail archive copies.
- Object storage versioning and backups.
- Previous share paths/links.
- Data warehouse or BI caches.
- CDN/object previews and indexing.
- Vendor batch/import jobs after receiving the file.

## 5. Business Exports vs. Data Subject Rights Exports

Saying "users can download their data" may describe a **product feature** or a **statutory rights fulfillment process**. They can relate, yet are not identical.

### 5.1. Business Exports

Example: an instructor downloads assigned class progress lists to organize lessons. Scope is determined by **class management purpose, role, relationship to learners, necessary data, and applicable obligations**.

### 5.2. Subject Rights Request Exports

When an individual requests access or data provision, verify:

- Does the requester or representative hold valid standing?
- Which specific right is being exercised?
- Which data scope, sources, recipients, and exceptions apply?
- Must third parties' data be protected when providing the output?
- What format, delivery method, and deadline apply under law?
- Are explanations of data, purposes, or related details required beyond raw files?

Under **GDPR**, the right of access (Article 15) and right to data portability (Article 20) carry **different conditions and scopes**. Never treat `Download All` as satisfying every rights request or assume "portability" includes all data and internal inferences.

### 5.3. One Technical Pipeline, Multiple Governance Decisions

File-generation/delivery infrastructure can be shared, yet **policies** must remain separate across:

- `business_export`.
- `subject_access_response`.
- `data_portability_request`.
- `contractual_reporting`.
- `regulatory_disclosure`.

Attaching `dsar=true` on a client request is insufficient; permissions must be decided by an authorized workflow.

## 6. Row-Level and Field-Level Authorization in Exports

Dashboard permissions **do not automatically apply** to export jobs if jobs run under different accounts or queries.

### 6.1. Row-Level Scope

Determine records by:

- Verified tenant.
- Properly related learners or classes.
- Reporting timeframe.
- Active class/assignment status.
- Case/ticket/incident when supporting access applies.
- Limits on data under restriction of processing where conditions apply.
- Special permissions approved per duty.

Example: Instructor T at School-A may export progress only for **assigned classes**, not all of School-A or School-B.

### 6.2. Field-Level Scope

Define a **field allowlist per export action**, potentially narrower than UI view rights:

| Data | Instructor Summary Report | Purpose-Bound Internal Report | Subject Rights Export for Learner |
| --- | --- | --- | --- |
| Course code | May be needed | Use-case dependent | Check request scope |
| Completion count | May be needed | May be needed | Does not replace personal data if right requires |
| Learner name/email | Not by default | Only if needed and permitted | Check request scope and exceptions |
| Per-assignment grades | Usually unneeded for aggregate metrics | Requires specific role and purpose | Check rights, third-party data |
| Billing details | No | Transactional use cases only | Per rights and applicable scope |
| Staff private note | No | Usually restricted | Assess separately; do not auto-exclude/include |
| Device/IP telemetry | No | Approved technical purposes only | Per rights scope and law |
| Sensitive inferences | Not by default | Requires impact review | Do not assume all rights include/exclude |

### 6.3. Scoped Query Pseudocode

~~~text
function createInstructorReport(requester, classId, period):
    assertAuthenticated(requester)
    context = loadTrustedClassAndTenant(classId)

    decision = authorize(
        subject = requester,
        action = EXPORT_CLASS_SUMMARY,
        resource = context,
        period = period,
        purpose = "course_management"
    )

    if decision != ALLOW:
        return DENIED

    rows = queryOnlyAuthorizedClassRows(
        tenantId = context.tenantId,
        classId = classId,
        instructorId = requester.id,
        period = period
    )

    summary = aggregateAndApplyDisclosureControls(rows)
    return serializeOnlyApprovedSummaryFields(summary)
~~~

Critical constraint: `requester.id`, instructor relationship, and tenant must come from trusted sources. Never rely on client-supplied `teacher_id` or `tenant_id`.

### 6.4. Do Not Export Excess Data and Filter Inside the File

The flawed approach is running `SELECT *`, writing the whole file, then stripping columns before sending. Data already entered **memory, temp files, logs, backups, and filtering bug risks**. Minimize right at controlled queries/transforms.

## 7. VIEW, EXPORT, SHARE, PUBLISH, and DELETE Permissions Differ

| Action | Meaning | Distinct Risk |
| --- | --- | --- |
| `VIEW_REPORT` | View results in UI within scope | Responses, caches, screenshots |
| `EXPORT_REPORT` | Create a file usable outside the system | Long-lived copies, bulk exports |
| `DOWNLOAD_EXPORT` | Download a generated artifact | Link holders, permissions at download time |
| `SHARE_EXPORT` | Designate recipients or target systems | Disclosure to others, broader scope |
| `PUBLISH_REPORT` | Publish to wide audiences/public | Indexing, duplication, hard retraction |
| `RESEND_REPORT` | Re-send a file or updated results | Recipients/permissions may have changed; file may be stale |
| `REVOKE_LINK` | Disable further download link usage | Does not delete already-downloaded copies |
| `DELETE_EXPORT_ARTIFACT` | Delete artifact in org-managed storage | Does not equal deleting source data |

An instructor may view a dashboard without downloading granular lists. Someone allowed to download their own report is not automatically allowed to send it to a vendor on behalf of a class.

### 7.1. Separate Permissions by Risk

Require additional approval for:

- Files containing sensitive information.
- Large cohorts or broad scopes.
- Individual-level data rather than aggregates.
- External recipients.
- Downloads to unmanaged devices.
- Exports to new jurisdictions or recipients.
- Exports exceeding normal volume limits.

Two signatures are not needed for every file, yet **permission thresholds and escalations must reflect actual impact**.

## 8. Reducing Data in Files: Pick Output First, Query Second

Never start with "export everything and let the recipient filter." Define **metrics or tasks** first.

### 8.1. Three Output Tiers

**Tier 1 — Aggregate:** completed counts and percentages across sufficiently large classes/groups. Satisfies many operational needs without individual output records.

**Tier 2 — Pseudonymous/limited rows:** reference IDs, statuses, task-specific items. Can still be personal data if linkable to individuals.

**Tier 3 — Identified rows:** names, emails, grades, and private content. Use only with valid need, permissions, and conditions.

### 8.2. Reducing Granularity

| Dimension | Raw Data | More Appropriate Output |
| --- | --- | --- |
| Time | Exact second-level timestamps | Week/month or needed window |
| Location | GPS or raw IP | Broad region/timezone if sufficient |
| Progress | Every lesson open and click | Completion status |
| Grades | Full answers and feedback | Group statistics or task-needed outcomes |
| Identifiers | Full name, email, phone | Reference ID or de-identified when sufficient |
| Device | Full fingerprint and metadata | Platform family/major version if needed |
| Reporting cohorts | Small classes, multi-dimensional filters | Merged groups or suppressed small cells |

**Reducing fields does not make data anonymous.** Metric combinations, rare courses, or small counts can still permit re-identification.

### 8.3. Minimize Copies

If a recipient only needs a monthly report, display it inside a controlled portal instead of emailing attachments monthly. **Generating no file at all** is a valid Privacy by Design option.

## 9. CSV: Simple to Process Yet Full of Risk Corners

CSV is a row/column text format easily exported and opened in spreadsheets. That ubiquity makes CSVs easy to download, forward, or import elsewhere.

### 9.1. Common Risks

- All query columns exported due to `SELECT *`.
- Encoding mismatches corrupting names, numbers, or dates.
- Commas/newlines/quotes inside values misaligning rows.
- Values starting with `=`, `+`, `-`, `@` interpreted by spreadsheets as **formulas**, depending on app and import method.
- Personal data in headers or filenames.
- Empty file whose filename reveals "learners in sensitive group."
- Raw data re-imported and joined with out-of-scope datasets.

### 9.2. CSV Formula Injection

Suppose a learner enters a `display_name` starting with a formula character. Written verbatim into CSV, the downloader's spreadsheet may **interpret the value as a formula**.

~~~csv
learner_ref,display_name,completion_status
L-1,"=SUM(1,1)",COMPLETED
L-2,"Nguyen A",IN_PROGRESS
~~~

`=SUM(1,1)` is just a benign example illustrating **formula parsing**, not an exploit payload. User-controlled strings must never become unintended commands/formulas.

### 9.3. Countermeasures

- Use standards-compliant CSV serialization libraries for quoting/escaping; **never concatenate strings with commas manually**.
- Define clear rules for **text cells interpretable as formulas** based on target apps and import workflows.
- Test opening files in expected spreadsheet tools.
- Inspect text fields after trimming/normalizing, including control characters masking prefixes.
- Do not rely blindly on a single fixed prefix like an apostrophe across all tool versions without testing; some import/round-trip workflows strip or alter prefixes.
- When data must stay unaltered, consider formats/channels with explicit data-type semantics and safe import guides.
- Do not corrupt source data just to evade formulas; handle at the **export layer**, noting format limits.

This addresses file-content safety alongside **privacy and export authorization**.

## 10. XLSX: Inspect Hidden Sheets, Formulas, Comments, and Metadata

Spreadsheets hold far more components than visible cells.

| Component | Risk | Pre-Send Check |
| --- | --- | --- |
| **Hidden/very hidden sheets** | Retain raw data, lookups, external personal rosters | Scan all sheets and data ranges |
| **Hidden rows/columns** | Personal data persists unseen by casual viewers | Inspect file structure, not just visual previews |
| **Cell formulas** | May link/infer or run unexpected logic | Check formulas, external links, user-controlled inputs |
| **Comments/notes** | Hold names, emails, or sensitive internal notes | Scan comments/notes |
| **Named ranges/tables** | Point to sensitive ranges | Inspect workbook metadata |
| **External connections** | Link to unapproved sources | Strip/control connections per need |
| **Document properties** | Author, company, file paths, edit history | Normalize metadata appropriately |
| **Pivot cache** | May retain granular source data | Inspect cached data |
| **Embedded objects/images** | Account screenshots, other documents | Inspect attachments and media |
| **Macros (where format allows)** | Executable code or embedded data | Pick safe formats; inspect actual content |

**Hiding sheets or locking edits does not delete data.** Recipients can use other tools to read everything inside the package.

### 10.1. Never Reuse Full Workbooks and Delete Only the Last Sheet

Teams often use templates holding production data, build a report, and hide `RawData`. A safer pattern is **generating clean workbooks from output allowlists**, never copying unneeded sections in the first place.

### 10.2. Formats and Formulas

If reports only need static values, omit external links and live formulas. If formulas are required, define who adds them, which cells compute, and whether opening the file leaks metadata or connections.

## 11. PDF: Not Automatically a Safe Static Snapshot

PDFs are often used for official reports, certificates, and rights responses. Yet PDFs can hold:

- Extractable text, including supposedly covered text.
- Author, timestamp, tool, or path metadata.
- Annotations/comments and file attachments.
- Form fields, embedded files, or external links.
- Content layers covered by rectangles where **original text remains**.
- Multiple learners on one page, causing out-of-scope disclosure.

### 11.1. Redaction Is Not Drawing Boxes on a Page

When obscuring names or grades, use a **true redaction process stripping data from content streams and related structures**, then verify via text extraction and rendering checks. Drawing black rectangles visually may mask text only superficially.

### 11.2. Metadata Needs Review Too

Report creator names or internal paths in document properties are rarely needed by recipients. Select appropriate metadata and strip parts serving no purpose.

### 11.3. PDF Passwords Do Not Replace Recipient Verification

File passwords add a layer when configured properly, yet sending passwords over the same email/channel or forwarding decrypted copies limits protection. Never use "password-protected" as an excuse to send files to unverified addresses.

## 12. JSON, ZIP, and Other Export Formats

### 12.1. JSON

Strengths: clear structure for integrations and certain data-portability requests. Risks:

- Nested fields/objects serialized outside allowlist.
- `null` or key presence revealing sensitive facts.
- References to other people's IDs inside objects.
- Auto-injected source/trace/header metadata.
- Missing documentation causing recipient misinterpretation.
- Long-term derived data and event histories returned beyond scope.

Maintain **versioned schemas, field allowlists, documented semantics**, and tests when adding fields.

### 12.2. ZIP

ZIP bundles multiple files for large downloads or DSARs. Inspect:

- Every child file and path inside the archive.
- Whether filenames/folders contain personal data.
- Leftover files, logs, temp files, internal manifests.
- Passwords/encryption suited to the delivery method.
- Decompression limits and path traversal when importing external archives.
- File sizes and counts to prevent runaway operations.
- Expired or out-of-scope files accidentally bundled.

### 12.3. There Is No "Universally Safe Format"

CSV, XLSX, PDF, or JSON can all cause disclosure. Pick formats based on **recipient, purpose, usability, minimal data, and safeguards**, not merely developer habit.

## 13. Aggregate Reports Can Still Disclose Personal Information

Teams often assume "we summed it and dropped emails, so privacy risk is gone." This fails when **cohort sizes are tiny or multiple queries can be combined**.

### 13.1. Single-Person Cohort Example

A company has one employee enrolled in `SensitiveTopic`. Report:

| Department | Course | Completed | Avg score |
| --- | --- | --- | --- |
| Team-X | SensitiveTopic | 1 | 98 |

Without any name, the manager knows the sole employee in the group took it and scored 98.

### 13.2. Differencing Attacks

Suppose Report A gives the average score of 6 learners, and Report B filters out 5. Comparing totals reveals the remaining person's score.

There is no **universal group threshold** guaranteeing non-re-identification in every report. Rules must evaluate context, auxiliary knowledge held by recipients, filter permissions, multi-report linkage, and impact.

### 13.3. Illustrative Safeguards

- Group at sufficient granularity or suppress overly small cells.
- Limit filter combinations and drill-down exports.
- Assess inference risk across intersecting reports.
- Scope permissions by role; restrict detailed exports.
- Reduce precision, time resolution, and grouping dimensions if purpose allows.
- Evaluate enhanced aggregation like differential privacy **only with sound design and parameterization**, never as an empty label.
- Enforce output controls in the reporting engine rather than trusting users "not to infer."

### 13.4. "Suppressing One Cell" Is Not Always Enough

If the grand total and all other cells remain visible, recipients can subtract to recover the hidden cell. Check **complementary suppression** or alternative aggregations per context, especially in multi-dimensional tables.

## 14. Checking Permissions at Request Time vs. Download Time

Asynchronous exports create a gap between **job queuing**, **data reading**, **file generation**, and **downloading**.

Example:

~~~text
09:00  Instructor T requests export of class CLASS-7
09:02  Job enters queue
09:10  T is removed from teaching CLASS-7
09:20  Worker starts generating file
09:25  File ready
10:00  T clicks Download
~~~

If permissions were checked only at 09:00, T still receives data after losing authorization.

### 14.1. Checkpoints Requiring Decisions

| Checkpoint | Question |
| --- | --- |
| **Request accepted** | Can the caller request this export type with this scope? |
| **Job starts** | Are permissions, tenant, duties, and processing conditions still valid? |
| **Data query** | Are rows/fields/purposes bound from trusted sources? |
| **Artifact finalized** | Does the file match approved schema, data, and limits? |
| **Download** | Is the current recipient still authorized, and is the file unexpired? |
| **Resend/share** | Does the new recipient hold valid permission and purpose? |
| **Expiry/cleanup** | Where do temp files, copies, and links still exist? |

### 14.2. Never Reuse Stale Authorization Snapshots Indefinitely

Retain a **decision reference/version** for traceability, yet never ignore material permission changes. Policies must define when to revalidate at **execution** and **download** time.

### 14.3. What About Already-Downloaded Files After Permissions Expire?

The system can block future downloads, yet **cannot automatically delete copies sitting on a recipient's device**. Govern post-receipt usage via contracts, policies, and practical controls.

## 15. Export Job Design: States, Idempotency, and Cleanup

An export job may include states:

~~~text
REQUESTED
    -> AUTHORIZATION_PENDING
    -> APPROVED
    -> QUEUED
    -> GENERATING
    -> VALIDATING
    -> READY
    -> DOWNLOADED (optional observation)
    -> EXPIRED
    -> DELETED

Branches:
    DENIED
    FAILED
    CANCELLED
    REVOKED
    QUARANTINED
~~~

**States** must carry clear semantics:

- `APPROVED`: conditions/export type approved within scope.
- `GENERATING`: reading data and building file; temp data may exist.
- `VALIDATING`: inspecting structure, row counts, sensitive fields, metadata.
- `READY`: file stored in managed storage and downloadable under current policy.
- `DOWNLOADED`: a download was logged; does not prevent recipient copying.
- `REVOKED`: blocks further downloads within controlled scope; does not erase already-downloaded copies.
- `DELETED`: artifact in managed locations handled per evidence; does not automatically cover backups, emails, or vendors.

### 15.1. Status Alone Is Not Comprehensive Assurance

A job returning `READY` does not yet prove:

- Recipient remains valid at download time.
- File lacks hidden columns/sensitive metadata.
- File is encrypted appropriately.
- No remnants sit in `/tmp`.
- Vendor ingested accurately or deleted old copies.

Each state requires matching **acceptance criteria and evidence**.

### 15.2. Idempotency

When clients retry due to network drops, do not spawn duplicate data files uncontrollably. Scope `idempotency_key` to requester/tenant/report type/parameters and timeframe, while preventing users from reusing keys to access others' artifacts.

### 15.3. Job Cancellation

When a user cancels an export, verify:

- Can running jobs halt data reads?
- Are temp files deleted cleanly?
- Are issued links invalidated?
- Is there a stop/handling path for data sent to vendors?

Do not promise "Cancel deletes all data" if the workflow cannot enforce it.

## 16. Secure File Export Architecture via Object Storage

A common pattern has workers write files into private object storage, serving downloads via an authenticated backend.

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant API as Export API
    participant PDP as Authorization / Purpose Policy
    participant Q as Queue
    participant W as Export Worker
    participant DB as Authorized Data Sources
    participant S as Restricted Object Storage
    participant D as Download Gateway
    participant AUD as Audit / Cleanup

    U->>API: Request export + scope
    API->>PDP: Verify action, tenant, purpose, scope
    PDP-->>API: Conditional allow / deny
    API->>Q: Job reference (no full data stuffed)
    Q->>W: Run job
    W->>PDP: Revalidate against policy
    W->>DB: Query row/field-restricted data
    DB-->>W: Minimal data
    W->>W: Aggregate, sanitize, validate file
    W->>S: Store private artifact with TTL
    W->>AUD: Evidence + checksum + scope metadata
    U->>D: Request artifact ID download
    D->>PDP: Check current permissions and recipient
    PDP-->>D: Allow / Deny
    D->>S: Fetch file within scope
    S-->>D: File contents
    D-->>U: Authorized download
    D->>AUD: Download outcome metadata
    AUD->>S: Delete artifact upon policy expiry
~~~

### 16.1. Never Store Files in Public Buckets

Default to **private**; scope IAM per service and task, block object listing, avoid guessable paths, and monitor public access controls. A random object ID does not replace authentication/authorization.

### 16.2. Encryption and Key Management

- Protect data in transit.
- Encrypt at rest per context and appropriate standards.
- Restrict roles allowed to decrypt/download.
- Manage keys, rotation, and service privileges per policy.
- If sending encrypted files externally, **deliver keys/passwords via a secure, independent channel where needed**.
- Never assume "encrypted at rest" stops an authorized downloader from misusing data.

### 16.3. Object Metadata

Object names, tags, paths, and alerts must not contain learner emails, ID numbers, or sensitive labels. Use opaque export IDs, storing mappings inside permissioned systems.

## 17. Signed URLs, Share Links, and Revocation Limits

**Pre-signed URLs** or tokenized links simplify downloads, yet when a URL itself acts as authorization, **anyone holding the URL can use it** until expiry.

### 17.1. Common Risks

- URLs copied into out-of-scope emails/chats/tickets.
- Links captured in browser history, proxy logs, or analytics.
- TTLs longer than needed.
- Files downloaded repeatedly by others if URLs lack binding.
- User loses permissions after signing while link stays active.
- Object storage versions persist after download link expires.
- Links sent to wrong addresses.
- Automated link previews or scanners pre-fetching URLs.

### 17.2. Countermeasures

- **Short, proportionate TTLs**, never treating TTLs as permanent authorization.
- Mint URLs only after checking permissions at download-request time.
- Where continuous checks are required, use a **download gateway/proxy** instead of long-lived direct links.
- Restrict object permissions and HTTP methods; never grant list/modify via download links.
- Consider single-use downloads only when semantics are genuinely sound (handling retries, drops, and concurrency).
- Never log full tokens/links in analytics or error monitoring.
- Support revocation via policies, gateways, or object/key controls.
- Govern how downloaded copies must be handled per purpose/conditions.

### 17.3. State Revocation Capability Honestly

**Revoking a link** blocks future downloads. It **cannot guarantee** retracting copies already saved on laptops, email, backups, vendors, or external systems outside your control.

## 18. Emailing Reports: Misdirected Recipients Are a Major Risk

Email attachments are common yet easily forwarded, mistyped, and archived indefinitely in mailboxes.

### 18.1. Pre-Send Controls

| Component | Question |
| --- | --- |
| **Recipient address** | Pulled from a verified, still-valid source? |
| **Data relationship** | Does the recipient have access to the exact tenant/class/learners? |
| **Distribution lists** | Were out-of-scope members added or group aliases changed? |
| **File content** | Does it contain unneeded individual-level data? |
| **Subject/preview** | Does the subject or filename leak sensitive details? |
| **Transport and file protection** | Can a permissioned portal replace attachments? |
| **Recurring schedules** | Are recipient permissions re-verified before every send? |
| **Decline/unsubscribe** | Can future sends halt when conditions change? |
| **Evidence** | Are message IDs, outcomes, and scope logged without copying full payloads? |

### 18.2. Portals Reduce Exposure Risk

Instead of emailing CSVs of all scores, send a **notification that a report is ready** requiring portal login. Download permissions are re-checked live. Still check accessibility, retention, and notices rather than forcing portals blindly when recipients legitimately need copies.

### 18.3. Email "Sent" Differs from "Right Person Received"

A mail provider returning `accepted` does not prove arrival in the right inbox or lack of forwarding. Upon misdelivery, never treat a mail client's "Recall email" as guaranteed retraction.

## 19. Scheduled Reports and Automated Jobs: Permissions Can Drift

Daily, weekly, and monthly batches/emails are easily forgotten after staff switch roles, classes change instructors, or contracts end.

### 19.1. Checks Before Every Run

- Is the purpose still approved?
- Are recipients and roles still valid?
- Have tenant/class assignments changed?
- Did schemas/field sets add sensitive fields?
- Are there subscription cancellations or valid choice changes?
- Did retention, contracts, or vendors change?
- Are stale exports from prior cycles awaiting cleanup?

### 19.2. Avoid Long-Lived Permission Snapshots

A scheduler saving last year's email list and emailing forever leaks data after people leave the organization. Pull lists from **current trusted sources** or run periodic access reviews.

### 19.3. Delays, Retries, and Duplicates

Jobs can retry; prevent unnecessary duplicate sends, avoid "resending" to newly added unapproved recipients, and enforce idempotency per reporting period/scope.

## 20. Sharing with Vendors, SaaS Customers, and External Recipients

A report passed to a vendor can involve multiple legal entities, contracts, and processing regions.

### 20.1. Examine Legal Roles per Activity

Under GDPR, *controller* and *processor* turn on determining purposes/means and processing on behalf; joint controller scenarios need separate evaluation. Vietnamese or other regional terms/rules may differ. **Roles cannot be determined solely from the words "vendor" or "customer."**

A learning platform may:

- Provide training reports to enterprise customers per contract scope.
- Run its own service analytics under a separate defined processing activity.
- Hire email or storage providers to transfer files.
- Use exported data with a new analytics partner only after required conditions are assessed.

### 20.2. External Export Checklist

| Aspect | Question |
| --- | --- |
| Purpose | What does the recipient use it for; is there secondary reuse? |
| Role | Who determines purpose, who processes on behalf, is there joint decision-making? |
| Basis/conditions | Which laws and contracts authorize the export/sharing? |
| Scope | Which records/fields are strictly needed? |
| Processing locations | Where is data stored/read; are there cross-region transfers? |
| Subcontractors | Does the recipient use subprocessors or secondary channels? |
| Security | How are authentication, authorization, transit, storage, and audits handled? |
| Individual rights | How are access/rectification/erasure/restriction requests handled where applicable? |
| Retention | How long does the recipient retain files and copies? |
| Incidents | Who reports, on what timeline/coordination, and with what evidence? |
| Contract end | How are return/deletion, proof, and reuse limits enforced? |

**Contracts do not replace technical evidence.** A clause barring out-of-purpose vendor use does not prove exported files lack extra columns or that the vendor deleted copies.

### 20.3. "Sent" Differs from "Applied"

Distinguish:

- `TRANSFER_REQUESTED`.
- `TRANSFER_ACCEPTED`.
- `TRANSFER_COMPLETED`.
- `VENDOR_INGESTED`.
- `VENDOR_REJECTED`.
- `RETENTION_OR_DELETE_APPLIED`.

An HTTP 202 or email "received" only proves receipt, not deletion/restriction at the destination.

## 21. Publishing Certificates and Learning Portfolios: Privacy by Default

A platform may let users generate links to share certificates or portfolios. This differs from internal exports.

### 21.1. Design Choices Requiring Clarity

- Default `private` or public?
- Who may view: designated recipients, anyone with link, or public?
- Does the link contain identifiers, grades, study dates, or sensitive info?
- Are search engines permitted to index?
- Are there expirations and disablement mechanisms?
- When users change choices, how are old links and caches/search handled?
- Must full data display, or only selected certificate elements?
- Can others screenshot, download, and reshare?

### 21.2. Understand Public Link Limits

An "unlisted" link is not necessarily **private** if anyone with the URL can access it. URLs can be forwarded or appear in logs/referrers. Never equate "unlisted" with authenticated, recipient-scoped access.

### 21.3. Do Not Promise All Internet Copies Can Be Deleted

Disabling a LearningHub link blocks system access, yet cannot delete screenshots, printouts, downloads, or third-party caches already captured. Explain retraction limits honestly.

## 22. Export Retention and Deletion: Data Lives Beyond the Source DB

An export is a **new copy**. Database retention policies do not automatically delete downloaded files or infrastructure copies.

### 22.1. Places to Audit

| Persistence Point | Example | Applicable Mechanisms |
| --- | --- | --- |
| Worker memory/temp disk | In-flight files, failed files | Post-job cleanup, file TTLs, filesystem permissions |
| Object storage | Artifacts ready for download | Lifecycle expiration, access controls, versioning review |
| CDN/gateway cache | Downloaded or previewed copies | Cache-control and invalidation where feasible |
| Browser/local device | Downloaded files | Device/retention policies and limitation notices |
| Email attachments | Recipient mailboxes, archives | Replace with portals where appropriate; recipient policies |
| Data warehouse/export cache | Report snapshots | TTLs and scope reviews |
| Vendor imports | Ingested files or records | Contracts, stop/delete workflows, reconciliation |
| Backups | Snapshots of objects/datasets | Backup retention and restore checks |
| Audit evidence | Export metadata, decisions, outcomes | Minimal retention per accountability needs |

### 22.2. Do Not Store "Temporarily" Forever

A `/tmp/exports` folder or `reports-archive` bucket easily becomes an infinite data store without owners/TTLs. Set explicit retention per export type based on purpose/conditions and requirements; verify cleanup jobs actually run.

### 22.3. Does Source Deletion Cascade to Artifacts?

Evaluate per rights, scope, retention duties, and actual workflows. Never assume all historical exports must vanish immediately or may stay forever. For controlled artifacts, know **which data, whose, for what purpose, and which copies** exist so they can be handled when conditions apply.

### 22.4. Restores and Changed Permissions

A backup restoring a file predating a permission revocation or erasure fulfillment can resurrect copies. Test restores alongside **replaying/reconciling newer decisions** and block downloads until permissions are re-verified.

## 23. Auditing and Evidence: Proving Scope Without Copying Whole Files

To account for who received which file and under what scope, the organization needs solid evidence—without dumping full personal data into audit logs just to prove an export occurred.

### 23.1. Illustrative Audit Metadata

~~~json
{
  "export_id": "EXPORT-EXAMPLE-304",
  "processing_activity_id": "course_progress_reporting",
  "purpose_id": "course_management",
  "requester_role_ref": "instructor-ref-17",
  "tenant_ref": "school-a",
  "scope_ref": "class-7-period-2026-11",
  "action": "EXPORT_CLASS_SUMMARY",
  "field_set_id": "class_completion_summary_v3",
  "policy_version": "2026.11",
  "format": "csv",
  "row_count": 12,
  "artifact_ref": "restricted-object-ref-304",
  "artifact_integrity_ref": "restricted-checksum-ref-304",
  "request_at": "2026-11-30T03:10:00Z",
  "generated_at": "2026-11-30T03:12:00Z",
  "expires_at": "SET_BY_APPROVED_RETENTION_POLICY",
  "status": "READY",
  "download_recipient_verified": false,
  "raw_personal_payload_logged": false
}
~~~

Synthetic data for learning. `requester_role_ref`, `scope_ref`, and `artifact_ref` may still link to individuals, requiring permissions and retention.

### 23.2. Evidence Categories

- **Decisions:** action, purpose, scope, recipients, policy version, and conditions.
- **Execution:** job ID, source/scope, row/field counts, validation outcomes.
- **Artifacts:** object reference, format, version, checksum/integrity where appropriate.
- **Delivery:** download or transfer timestamps, verified recipient, outcomes.
- **Lifecycle:** TTLs, revocations, cleanups, reconciliation outcomes.
- **Exceptions/incidents:** detected excess data, wrong recipients, remediation, re-testing.

### 23.3. Avoid Overstating Conclusions

- `EXPORT_CREATED` does not prove the file was downloaded.
- `DOWNLOAD_STARTED` does not confirm the recipient received the full file.
- `EMAIL_SENT` does not guarantee delivery to the right person.
- `LINK_REVOKED` does not erase already-downloaded copies.
- `ARTIFACT_DELETED` does not mean copies in email, vendors, and backups are gone.
- `CSV_SANITIZED` does not prove recipient authorization or lawful sharing.

## 24. RACI for Export and Sharing Activities

An export task may span Product, Data, Engineering, Privacy, Legal, Security, Operations, Vendor, and Business Owners. Clarify accountability per **deliverable**.

| Deliverable | Suggested A | Suggested R | Key C/I |
| --- | --- | --- | --- |
| Define reporting purpose and need | Processing Owner | Product/Business Analyst | Privacy, Legal |
| Determine applicable export/sharing conditions | Processing Owner | Privacy + Legal | Data Owner, DPO if any |
| Specify row/field scope and minimal data | Data/Processing Owner | Engineering + Data Team | Privacy, Security |
| Design file schema and content sanitization | Engineering Owner | Export/Reporting Team | Data Owner, Security |
| Assess recipients/vendors and contracts | Vendor/Processing Owner | Vendor Ops + Legal | Privacy, Security |
| Protect object storage, links, and download APIs | Security/Platform Owner | Platform + Engineering | Privacy |
| Implement cleanup, retention, and backup controls | Data Platform Owner | Operations + Engineering | Privacy, Legal |
| Fulfill data rights requests | Privacy Rights Owner | Rights Team + Service Owners | Legal, DPO where applicable |
| Handle misdirected/leaked exports | Incident Owner | Security + Privacy + Operations | Legal, Business Owner |
| Verify audits, tests, and release gates | Engineering/Control Owner | QA + Data + Security | Privacy |
| Periodically review report templates and recipients | Processing Owner | Data Owner + Privacy | Security, Legal |

Each row needs **one A with authority over that deliverable** and capable R's. This is an illustrative RACI; the organization's legal duties do not transfer personally onto the named A.

### 24.1. Separate Activity Owners from File Creators

A Data Engineer may be R for a PDF-generation job, yet cannot decide **legal justification and recipients**. A Processing Owner may be A for purpose, yet holds no authority to bypass technical controls or mandatory reviews.

## 25. Export Contract Template

An **export contract** is a versioned specification of data categories, scope, fields, formats, recipients, conditions, and lifecycle. It stops reporting teams from quietly expanding datasets over time.

~~~yaml
export_type: class_completion_summary
export_version: "3.0"
processing_activity_id: course_progress_reporting
purpose_id: course_management

legal_and_governance:
  applicable_conditions_ref: APPROVED_REVIEW_REQUIRED
  controller_processor_role_ref: ACTIVITY_ROLE_ASSESSMENT_REQUIRED
  approval_policy_ref: APPROVED_EXPORT_POLICY_REQUIRED

request:
  action: EXPORT_CLASS_SUMMARY
  allowed_requester_roles:
    - assigned_instructor
    - authorized_tenant_reporting_admin
  require_trusted_tenant_context: true
  require_current_class_assignment: true
  max_scope: assigned_classes_only
  requested_period: bounded

data:
  source: learner_progress
  row_scope: verified_tenant_and_assigned_class
  allowed_fields:
    - class_reference
    - course_category
    - reporting_period
    - learner_count
    - completed_count
    - completion_rate
  prohibited_fields:
    - raw_email
    - phone_number
    - private_support_note
    - precise_ip
    - device_fingerprint
    - raw_auth_token
  aggregate_only: true
  small_group_disclosure_control: REQUIRED

formats:
  - csv
  - pdf

delivery:
  channel: authenticated_download
  recipient_revalidation_at_download: true
  private_object_storage: true
  artifact_ttl: APPROVED_RETENTION_REQUIRED
  allow_public_link: false
  allow_unapproved_email_attachment: false

security:
  validate_row_field_and_group_scope: true
  prevent_csv_formula_interpretation: true
  sanitize_document_metadata: true
  audit_download_without_full_payload: true

governance:
  accountable_owner: course_reporting_owner
  review_on:
    - new_field_or_filter
    - new_recipient_or_vendor
    - tenant_role_change
    - retention_change
    - legal_or_policy_change
~~~

Values marked `REQUIRED` signify **missing approved decisions or configurations**. Never deploy the raw template to production and treat it as compliant.

### 25.1. Why Versioning Matters

If `v3.0` adds group average scores, small-group inference and source fields must be reviewed. A job built for an older version must not silently switch to the new schema skipping assessment.

## 26. File Generation and Download APIs: Pseudocode Preventing Common Bugs

### 26.1. Export Request

~~~http
POST /v1/reports/class-completion/exports
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "class_id": "class-7",
  "period": "2026-11",
  "format": "csv"
}
~~~

The server must not trust that `class-7` belongs to a valid tenant just because the client passed the ID. Never let clients pass `include_private_notes=true` to expand field sets.

### 26.2. Job Submission Pseudocode

~~~text
function requestReportExport(auth, input):
    actor = requireAuthenticatedActor(auth)

    reportPolicy = loadApprovedExportContract(
        "class_completion_summary",
        currentVersion = true
    )

    scope = resolveAndVerifyScope(
        actor,
        input.class_id,
        input.period,
        reportPolicy
    )

    decision = authorize(
        subject = actor,
        action = EXPORT_CLASS_SUMMARY,
        resource = scope,
        purpose = reportPolicy.purposeId
    )

    if decision != ALLOW:
        return DENIED

    export = createExportRecord(
        actorReference = actor.auditRef,
        scopeReference = scope.ref,
        contractVersion = reportPolicy.version,
        format = input.format,
        status = QUEUED
    )

    enqueueOnlyExportReference(export.id)
    return { export_id: export.id, status: QUEUED }
~~~

### 26.3. Worker Pseudocode

~~~text
function generateExport(exportId):
    job = loadExportRecord(exportId)
    policy = loadPinnedOrCurrentPolicyAsRequired(job)

    if not revalidateExportAuthorization(job, policy):
        mark(job, REVOKED_OR_DENIED)
        return

    rows = queryOnlyAuthorizedRows(job.verifiedScope, policy)
    output = applyFieldAllowlistAndAggregate(rows, policy)

    if violatesSmallGroupDisclosureControls(output, policy):
        mark(job, QUARANTINED)
        return

    file = serializeSafely(output, policy.format)
    validateFilePackage(file, policy)

    objectRef = storePrivateArtifact(
        file,
        retention = policy.approvedArtifactRetention
    )

    saveArtifactReferenceAndMinimalEvidence(job, objectRef)
    mark(job, READY)
~~~

### 26.4. Download Pseudocode

~~~text
function downloadExport(auth, exportId):
    actor = requireAuthenticatedActor(auth)
    job = loadExportMetadata(exportId)

    if job.status != READY or job.isExpired():
        return NOT_AVAILABLE

    if not authorizeCurrentRecipient(actor, job):
        return NOT_AVAILABLE

    if not artifactStillMatchesApprovedPolicy(job):
        return NOT_AVAILABLE

    recordMinimalDownloadAudit(actor, job)
    return streamPrivateArtifact(job.artifactRef)
~~~

**This is design pseudocode**, not production code. Real systems need transactions, concurrency handling, error handling, object cleanup, permission sync, retries, checksums, and error policies avoiding leaking whether another user's export exists.

### 26.5. Preventing IDOR/BOLA on Downloads

Endpoint `GET /exports/{id}` must verify the caller is permitted to access that specific export. A random export ID **does not replace** owner/tenant/recipient/action checks.

## 27. Hazards When Feeding Files into AI, BI, or Notebooks

Post-export, recipients may upload files into:

- Spreadsheets or BI tools.
- Data notebooks.
- AI assistants or analytics services.
- Marketing tools.
- Personal cloud drives.
- Code repositories or support tickets.

A file generated for **classroom reporting** must not casually be used for model training, advertising, or personal projects.

### 27.1. Treat Every New Recipient as a Data-Flow Change

Before uploading a file into a new tool, verify:

- Are the tool and account approved?
- Is the new purpose valid, with required processing conditions and notices?
- Can aggregated, synthetic, or reduced files be used instead?
- How does the recipient retain data, reuse it, or share with subprocessors?
- Are rights, retention, and deletion/halting governed?
- Do AI/BI outputs retain personal data or sensitive inferences?

### 27.2. Never Treat "Internal Use Only" as Exempt from Governance

A BI dashboard open company-wide or a broadly shared notebook can still disclose data beyond duties. Enforce **need-to-know, dataset permissions, export rights, and purpose limitations**.

## 28. Misdirected or Over-Exported Incidents: Evidence-Backed Response

An export can leak data when:

- Wrong tenant/class selected.
- Emailed to the wrong person.
- Share link made public.
- Sheets hidden rather than stripping raw data.
- CSV includes sensitive fields or formula values.
- Download API skips owner checks.
- Recurring job sends to departed employees.
- Vendor receives files outside the data contract.
- Artifacts remain undeleted past expiry.
- Small-group reports expose individual data.

### 28.1. Illustrative Response Workflow

1. **Detect and log:** identify which file, when, who requested, source, and possible recipients.
2. **Stop continuation:** halt jobs, disable downloads/links, restrict permissions and channels where possible.
3. **Preserve evidence:** secure audit metadata and needed artifacts safely without redistributing the file broadly.
4. **Assess scope:** data types, numbers/subjects, sensitive groups, copies, and download counts.
5. **Assess impact:** individual risks, identifiability, consequences, and control levels.
6. **Legal/Privacy review:** determine incident notification/reporting duties under applicable law and contracts.
7. **Contact recipients where appropriate:** request halting use, deletion/retraction, and confirming actual scope.
8. **Technical remediation:** fix row/field policies, recipient checks, export schemas, or retention.
9. **Regression testing:** check all similar paths, including caches and recurring exports.
10. **Bounded closure:** document what is known, what remains unverifiable, and next steps.

### 28.2. Never Promise "Fully Retracted"

If a file was downloaded or emailed, disabling a link does not prove copies disappeared. Incident reports must distinguish:

`LINK_REVOKED` ≠ `REMOTE_FILE_DELETED` ≠ `ALL_COPIES_VERIFIED_GONE`.

### 28.3. Incidents Can Stem from Overly Broad Design

Do not merely blame an employee who "clicked Export." If a dashboard lets every Support agent download all learners without a case, review permissions and design rather than only mandating retraining.

## 29. Privacy Risk Assessment for Files and Reports

A risk matrix aids prioritization, yet **cannot replace checking mandatory legal conditions**.

| Scenario | Potential Consequence | Measures to Review |
| --- | --- | --- |
| Cross-tenant report | Exposing another customer's learners | Row/tenant policies, negative tests |
| Export has extra columns | Sensitive data beyond purpose | Field allowlists and file inspection |
| Overly small reporting cohort | Inferring grades/personal traits | Suppression, filter limits, aggregation reviews |
| Download link forwarded | Unauthorized party gets file | Authenticated gateway, TTL, revalidation |
| File emailed to wrong person | Exposing contents to outsiders | Recipient verification, portal instead of attachments |
| Worker holds temp files indefinitely | Multiplies copies and exposure surface | Artifact lifecycle and cleanup tests |
| Vendor retains data past term | Extended processing of profiles | Contracts, retention, reconciliation |
| Export relies on stale roles | Departed staff keep receiving data | Per-cycle revalidation and recipient checks |
| PDF masked with black boxes | Sensitive text remains extractable | True redaction and structural checks |
| XLSX hidden raw sheet | Granular data exposed | Generate clean workbooks, inspect all parts |
| CSV formula interpretation | Recipient tool executes/interprets unexpected cells | Safe serialization, spreadsheet import tests |
| DSAR sent to wrong person | Personal data hits unauthorized party | Identity verification, secure delivery |
| Backup restores deleted artifact | Old export becomes accessible again | Restore tests and policy reconciliation |

### 29.1. Prioritization Rule

An export exposing sensitive data of one individual can cause severe harm, even as a single file. Never use record counts or corporate financial impact as the sole yardstick.

### 29.2. PIA/DPIA Where Needed

Conduct deeper impact assessments when scale, data types, profiling, vulnerable groups, sharing, transfers, or expected impacts pose high risk and applicable law requires it. **A signed DPIA file does not prove export configs and download permissions actually work**; technical evidence is required.

## 30. End-to-End Export Test Matrix

| Test Case | Expected Outcome |
| --- | --- |
| Learner A requests business export of B | Server refuses to generate out-of-scope file |
| Instructor T exports assigned class | Only valid class/tenant/period scope |
| T swaps `class_id` to another class | Denied pre-query or reveals no data |
| T picks out-of-scope filters | Returns no counts/previews outside row scope |
| Tenant A uses Tenant B's export ID | Download denied despite knowing ID |
| Recipient loses access mid-job | Revalidated per policy before creation/download |
| CSV contains cell starting with `=` | Not interpreted as unintended formula in target tools |
| Values contain commas, quotes, newlines | File parses cleanly without row shift |
| XLSX has hidden sheets/pivot caches | Contains no raw data outside allowlist |
| PDF redaction applied | Redacted text unextractable upon check |
| JSON adds new nested field | Schema allowlist blocks unapproved field |
| ZIP contains multiple files | No extra files, sensitive paths, or metadata |
| Stats group of 1 person | Suppressed/limited per tested policy |
| Two overlapping reports | Does not expose suppressed data via trivial differencing within assessment scope |
| Download link expires | Cannot download further via managed path |
| Link revoked | New downloads blocked; does not claim received files deleted |
| Object bucket set public | Security test detects/blocks release |
| Exporter uses role bypassing RLS | Batch path still enforces policies; no out-of-scope files |
| Worker crashes mid-write | Temp/partial file unreleased; cleanup succeeds |
| Request retried multiple times | Does not spawn uncontrolled duplicate files |
| Recurring job with departed recipient | Does not send new cycle to unauthorized user |
| Email distribution group changes members | Recipient scope verified per policy |
| Vendor returns Accepted only | Does not mark Applied without evidence |
| Data erased at source | Existing artifacts handled per applicable rights/retention |
| Backup restores old artifact | Expired or revoked download rights stay blocked |
| Export auditing | Captures action, scope, recipient, outcome; no full payloads logged |
| Browser/SDK tracking downloads | Never leaks URL tokens or file contents to analytics |
| User switches tenant mid-session | Cannot accidentally download other tenant's artifact/recipient |
| Admin downloads file for investigation | Task, temp access, scope, audit, and retention aligned |
| Report contains children's data | Impact-appropriate permissions, conditions, and data reduction |

### 30.1. Test Completeness

A `PASS` record must capture:

- Build/export contract version.
- Policy version and role/tenant.
- File format.
- Field set and filter conditions.
- Environment and storage location.
- **Actual file inspection results**, not just API status.
- Timestamp, owner, evidence, and untested limits.

Do not conclude production passes based solely on a unit test over a mock file without testing object storage, vendors, or permission changes.

### 30.2. Critical Negative Tests

Test **unauthorized users**, cross-tenant IDs, revoked permissions, out-of-allowlist fields, small-cohort reports, and workers running with elevated roles. These cases catch flaws invisible on the happy path.

## 31. Comprehensive Scenario: Progress Reports for LearningHub Customers

### 31.1. Hypothetical Context

`LearningHub` serves two enterprise customers: `School-A` and `School-B`. School-A asks for monthly progress reports for its training coordinator. Product initially proposes exporting:

~~~csv
tenant_id,learner_id,full_name,email,course_id,score,progress,staff_note,last_login_ip
school-a,L-1,Example A,example-a@test.invalid,C-101,82,COMPLETED,internal-note,192.0.2.10
~~~

This is **completely synthetic data**. `staff_note` and `last_login_ip` are unnecessary for viewing completion rates. Email and name may also be unnecessary if the report is purely statistical.

### 31.2. Actual Business Purpose

The customer wants to know:

- For each course, how many learners are enrolled.
- How many completed during the month.
- Completion rate.
- Which classes need extra support.

Per-assignment details of individual learners, IP addresses, or support notes are not required.

### 31.3. Data Redesign

| Component | Initial Plan | Data-Minimized Plan |
| --- | --- | --- |
| Subjects | All learners in tenant | Only enrollments/courses within approved report scope |
| Fields | Name, email, grade, IP, notes | Class/course reference, counts, completion rate |
| Timeframe | All history | Requested monthly period |
| Recipients | Legacy distribution email | Recipient registry verified per cycle |
| File delivery | Attached CSV | Authenticated portal with time-limited download |
| Storage | Shared bucket without TTL | Private storage with retention/cleanup |
| Permissions | Tenant admin role suffices | `EXPORT_SUMMARY` action + live scope/role |
| Small cohorts | Export everything | Small-cohort inference and differencing controls |
| Evidence | Log `export done` | Contract, policy, file validation, download/cleanup audits |

### 31.4. SaaS Customer Decisions Needed

Never conclude School-A can receive all data simply because they are "the customer." Determine each party's legal roles for the activity, contract scope, customer admin authority, and applicable conditions. If a new request expands purposes or fields, **review before executing**.

### 31.5. Small-Group Risk

Suppose `CLASS-7` has just one learner; a completion report for that class still reveals that person's status. LearningHub must apply inference-reduction rules and consider linking across monthly reports.

### 31.6. Release Workflow

1. Processing Owner confirms purpose/scope.
2. Privacy/Legal reviews duties and party roles.
3. Data Owner builds dataset/reporting contract.
4. Engineering constrains rows/fields and standardizes files.
5. Security/Platform protects artifacts/links/recipients.
6. QA runs negative tests and inspects supported CSV/PDF/XLSX files.
7. Operations configures retention and monitoring.
8. Authorized approver reviews evidence and approves release.
9. Every reporting cycle re-verifies recipients and permission status.
10. Schema, vendor, purpose, recipient, or duration changes reopen review.

### 31.7. Hypothetical Post-Release Incident

The team discovers an XLSX using an old template held a hidden `RawLearners` sheet with all of School-A's emails. Two accounts downloaded the file.

Remediation goes beyond "delete the sheet and re-upload." Do:

- Block downloads of the defective file and check similar files.
- Identify **the two downloading accounts**, without guessing who opened the content.
- Assess data categories, scope, and impact.
- Coordinate with recipients to halt further use/disclosure and obtain appropriate confirmation.
- Assess incident, notification, and reporting duties if applicable.
- Generate clean files from schema allowlists, never copying legacy workbooks.
- Inspect hidden sheets, pivot caches, metadata, and temp files.
- Document audits, findings, owners, remediation, and re-tests.

**Conclusion:** a report file can breach protective boundaries even when dashboards are sound, unless serialization and delivery are designed as part of privacy engineering.

## 32. Practical Exercises

### Exercise A — Selecting Minimal Data

An organizational customer asks: "Give me a report of departments with low completion rates to arrange extra training."

Available fields:

`employee_id`, `full_name`, `email`, `phone`, `department`, `course`, `completion_status`, `score`, `precise_login_time`, `device_ip`, `support_note`.

Complete:

1. Describe purpose and measurable output.
2. Select fields genuinely needed in the final report.
3. Identify fields excluded by default.
4. Design the report when a department has only one employee.
5. Determine who may request/download per role and active permissions.
6. Choose delivery mechanism and retention.
7. List data sources/recipients to check in the data map.
8. Write tests ensuring sensitive fields cannot enter the file.

### Exercise B — Designing an Asynchronous Export System

Requirements:

- Users may choose CSV or PDF.
- File generation may take several minutes.
- Links must expire and permissions may change while jobs run.
- Reports must contain no out-of-class learner info.
- Failed jobs must clean up temp files.
- System must account for who requested and downloaded.

Design:

1. Job states and meanings.
2. Authorization checkpoints.
3. Minimal queue payloads.
4. File storage paths and permissions.
5. Download mechanism avoiding exposing others' exports.
6. Cleanup/TTL and backup considerations.
7. Audit metadata and retention.
8. Test when requester loses access mid-job.
9. Test when user retries or cancels.
10. How to state revocation capability honestly.

### Exercise C — Analyzing an Incident

An admin emails a monthly report CSV containing a class's emails and grades to a mistyped address. Ten minutes later, the staffer notices and clicks "Recall" in their mail client.

Answer:

- Can you conclude the recipient has not viewed the file?
- What evidence must be gathered, and within what limits?
- Should you send another email attaching the original file to ask the recipient?
- How do you prevent recurrence in future reporting cycles?
- What do Privacy/Legal/Security/Business Owners assess?
- How do you determine whether notification duties arise?
- Which design measures reduce recurrence risk?
- What cannot be guaranteed after the file left the organization?

### Analysis Hint

**The focus is not complicating file downloads**, but defining **permission scope, needed fields, affected groups, valid recipients, and copy lifecycles**. Incidents must be assessed on evidence, never assuming Recall or link expiration erased every copy.

## 33. Implementation Checklist for File and Report Exports

### Purpose and Processing Conditions

- [ ] Purpose and recipients defined per export type.
- [ ] Distinguished business exports, customer reports, vendor transfers, publications, and subject rights.
- [ ] Lawful basis/conditions and legal/contractual obligations assessed where applicable.
- [ ] Evaluated whether aggregate reports or portals can replace individual files.
- [ ] Export contracts and data maps have owners/versions; schema changes trigger review.

### Record and Field Scope

- [ ] Tenant, class, case, owner, and timeframe verified from trusted sources.
- [ ] `VIEW`, `EXPORT`, `SHARE`, `PUBLISH`, and `DELETE` separated where needed.
- [ ] Field allowlists enforced at query/transform; never export `SELECT *`.
- [ ] No files, sheets, nested fields, pivot caches, or metadata carry excess data.
- [ ] Small groups, filters, differencing, and re-identification risks assessed.
- [ ] Derived/sensitive data evaluated separately.

### Formatting and Content Inspection

- [ ] CSVs serialized cleanly and tested for formula safety.
- [ ] XLSXs contain no out-of-scope hidden raw sheets, comments, external links, or caches.
- [ ] PDF redaction strips underlying content, not just visual boxes.
- [ ] JSON uses versioned schemas and field allowlists.
- [ ] ZIPs omit temp files/logs and sensitive metadata.
- [ ] Actual files inspected, not merely trusting `READY` API status.

### Storage, Delivery, and Revocation

- [ ] Artifacts stored privately with least privilege and appropriate encryption.
- [ ] Download links scoped and verify current recipients.
- [ ] Never leak URL tokens in logs/analytics or use unintended public links.
- [ ] Email recipients and distribution lists verified periodically.
- [ ] TTL/cleanup active for temp files, objects, caches, and links.
- [ ] Vendor, email, backup, and derived-data retention evaluated in scope.
- [ ] Revocation/deletion claims reflect technical reality; never promise all downloaded copies gone.

### Operations and Evidence

- [ ] Export jobs have clear states, idempotency, cancel/retry, and owners.
- [ ] Authorization re-checked as needed at job run and download.
- [ ] Audit metadata covers action, scope, recipient, policy, artifact, and outcome.
- [ ] Never log raw personal content/tokens/files for general auditing.
- [ ] Tests cover BOLA/IDOR, cross-tenant, field leaks, small cohorts, file metadata, and downloads.
- [ ] Misdelivery/over-export response process and incident-duty review ready.
- [ ] Periodic reviews inspect recipients, permissions, vendors, data, and lingering files.
- [ ] High-risk flows escalated for deeper impact assessment per applicable law.

## Reference Materials

- **GDPR — Regulation (EU) 2016/679:** [Official text at EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Review purpose/minimization/security principles, right of access (Article 15), right to data portability (Article 20), protection by design (Article 25), and related duties where applicable.
- **EDPB:** [Official guidelines of the European Data Protection Board](https://www.edpb.europa.eu/) for transparency, rights, controller/processor roles, and impact assessments under GDPR.
- **OWASP API Security Top 10:** [OWASP API Security](https://owasp.org/API-Security/) — testing BOLA/IDOR, excessive object/field exposure, download authorization, and export endpoints.
- **OWASP Cheat Sheet Series:** [Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/) — deny-by-default, least privilege, per-request permission verification, and secondary data paths.
- **OWASP CSV Injection:** See [OWASP](https://owasp.org/www-community/attacks/CSV_Injection) to understand handling user-controlled content in CSVs opened in spreadsheets; always test exact target workflows.
- **NIST Privacy Framework:** [NIST](https://www.nist.gov/privacy-framework) — reference framework for privacy risk governance and lifecycle controls.
- **Vietnam:** Cross-check Personal Data Protection Law No. **91/2025/QH15**, implementing regulations, sector laws, and conditions active **at processing time**. Never rely solely on a sample export contract or technical config to conclude all duties are fulfilled.

These materials support study. **Disclosure authority, rights scope, sharing/transfer conditions, retention, and incident duties depend on law, activity type, and actual legal roles**; assess per context rather than applying one fixed matrix to every organization.

## Key Takeaways

**Exporting data via files and reports is a processing and potential disclosure activity, not merely a CSV/PDF generation feature.** Start from **purpose and recipient**, query only **necessary records and fields**, weigh aggregation and small-cohort inference risks, and inspect **actual file structures** prior to release. Never let hidden XLSX sheets, fake PDF redactions, CSV formula interpretation, or auto-serialized new JSON fields break permission boundaries. Manage **background jobs, object storage, downloads, emails, share links, vendors, retention, and backups** as a unified control chain; use minimal audits and negative tests to prove results. Finally, **revoking a link does not delete already-downloaded copies**, and a file validly shared for one purpose is not automatically permitted for another. Privacy by Design ensures minimal data reaches the right person from the outset, rather than trying to chase copies once spread.
