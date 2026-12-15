# File share classification

## 1. Why is file share classification a distinct problem?

A learning platform stores course materials in shared folders, collects assignments from learners, exchanges grading results via spreadsheets, and sends documents to collaborators. The exact same storage space can contain:

- Lecture slides already published for everyone.
- Course content drafts not yet published.
- CSV files containing each learner's name, email, score, and feedback.
- Identity verification document photos for certain certificates.
- ZIP files exported from the registration system accompanied by logs and temporary data.
- Sharing links created for an external vendor and forgotten after the project.

Relying only on the folder name `Training` or extensions `.pdf`, `.xlsx` will not tell you which files may be public, which need strict protection, or who can **actually** view and download them. A document labeled internal can be exposed if it has an "anyone with the link can view" link; a public file may still carry personal info in metadata, comments, or hidden pages.

**File share classification** is the activity of discovering, inventorying, determining sensitivity levels, and attaching handling policies to **files, folders, sharing paths, and related copies**, based on content, purpose, owner, usage context, and effective accessibility.

It is not just renaming folders or color-coding labels. Classification must drive concrete decisions: **who may view/edit/download/share, whether external sharing is allowed, whether masking or removing unnecessary data is required, how long to retain, and where to delete**.

Within the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this is part of the workflow **data inventory → sensitivity labeling → defining purpose and sharing scope → minimization → masking → retention, deletion, and protecting logs, copies, and test data throughout the lifecycle**.

### Learning objectives

After this lesson, learners will be able to:

1. Distinguish file content classification from access permission configuration, folder rights, and sharing link types.
2. Inventory file share types such as SMB/NFS, network drives, cloud drives, document libraries, and collaboration systems.
3. Evaluate the sensitivity of both structured and unstructured content, including metadata, drafts, comments, images, scans, and archives.
4. Determine **effective access** across multiple layers: ACLs, groups, parent folders, sharing permissions, external guests, links, and tokens.
5. Design data labels and handling rules aligned with purpose, owner, recipients, retention, and document state.
6. Apply preventive/detective controls such as least privilege, expiration, DLP, masking, monitoring, and review.
7. Manage synced copies, downloads, old versions, thumbnails, indexes, backups, and test data.
8. Build a remediation workflow for overly broadly shared files without breaking business operations or accidentally deleting data that must be retained.

## 2. What are file shares?

A **file share** is a mechanism a system uses to provide storage, access, or collaboration on files for multiple principals. Common models:

| Model | Conceptual examples | Characteristics to inventory |
| --- | --- | --- |
| **SMB/Windows file share** | Mapped network drives, team folders | Share permissions, NTFS ACLs, groups, inheritance, effective permissions |
| **NFS/POSIX file system** | Exports to servers or applications | Export options, POSIX mode/ACL, identities, client permissions |
| **Cloud drive** | Personal or team file stores on collaboration platforms | Owner, groups, guests, links, edit/comment/view rights, sync |
| **Document library/workspace** | Project spaces, team libraries | Site/library/folder/file-level permissions, inheritance, external sharing |
| **Object storage with file sharing** | Document buckets and access URLs | Bucket policies, object permissions, time-limited signed URLs, metadata |
| **Business apps with attachments** | Support tickets, CRM, learning systems | Record-based access rights, attachment links, downloaded files |
| **Email and exported files** | Attachments, CSV/PDF sent to partners | Loss of control over copies once sent; retention at recipients |

With SMB, effective permissions may depend on both share permissions and filesystem permissions alongside identities/groups. With NFS, examine export configuration, POSIX/ACL rights, and identity mapping. With cloud drives, a "link" may create an access path separate from folder ACLs. **No single effective-permission algorithm applies identically across all platforms**; product-specific semantics must be checked.

### 2.1. Unstructured data sources

Common formats:

- Text, PDF, Word, slides, spreadsheets, HTML, Markdown.
- Images, scanned images, handwriting, diagrams, video, and audio.
- Compressed files, exports, installer packages, or archives.
- Comments, notes, tracked changes, document properties, and version history.
- File paths, shortcuts, thumbnails/previews, and search indexes.

"Unstructured" does not mean completely devoid of schema: spreadsheets have columns, PDFs have metadata, images have EXIF, JSON files have structure. This group is called unstructured because **content inventory and classification cannot rely solely on a predefined database schema**.

### 2.2. Three levels to evaluate

1. **File content:** actual values, personal data, business info, and sensitive components.
2. **Container and access:** folders, shared drives, workspaces, groups, links, and recipients.
3. **Lifecycle and copies:** originals, versions, exports, offline sync, thumbnails, indexes, logs, and backups.

Missing one of these three levels creates blind spots: accurately classifying content while misconfiguring permissions; locking down original file rights while old versions stay exposed; deleting a folder while downloaded or emailed files remain.

## 3. How does data classification differ from access permissions?

A **classification label** expresses the nature and protection requirements of data. An **access permission** is a rule permitting principals to perform actions on a resource. The two layers must be linked yet cannot replace each other.

| Component | Question | Example |
| --- | --- | --- |
| Content label | How sensitive is the data and what obligations apply? | `CONFIDENTIAL`, tag `personal_data` |
| Owner | Who is accountable for purpose, label, retention, and recipients? | Learning Operations |
| Access permissions | Who can view, edit, download, delete, re-share? | Instructors allowed to view scores for assigned classes |
| Link type | Is the link for specific people, org members, or anyone? | `specific_people` link |
| Sharing boundary | Does data leave the organization/tenant/environment? | External guests, accreditation vendors |
| Handling policy | Are download/sync/print permitted; is encryption needed; where enforced? | Block downloads for view-only groups when supported |
| Retention and deletion | When does purpose end, and how are copies handled? | Delete temp exports after reconciliation |

**Example:** `scores.xlsx` carries a `CONFIDENTIAL` label yet its URL is set to "anyone with link can view." The label does not automatically revoke the link; effective access contradicts policy. Conversely, a file approved as public but placed in an internal folder may need exact permissions opened for its target audience rather than blindly stripping all controls.

### 3.1. Classification is a property of data, not just location

A file can be moved from a restricted folder to a public folder. If labeling follows the data, moving it **does not automatically reduce sensitivity**. Copies or files created from original data must also be evaluated:

- Exact copy: preserves applicable protection obligations and labels.
- Combining multiple sources: may increase inference capability or sensitivity.
- Masking or aggregation: assess actual output before lowering the label.
- Deleting pages, hiding sheets, changing formats: insufficient to conclude sensitive data has vanished.

### 3.2. Labels and permissions can change independently

A file can be **reclassified** because content changes; **restricted in access** because staff switch teams; or have **links expire** when a project ends. Systems should log corresponding events and recheck compatibility between content and recipients.

A `RESTRICTED` label must drive concrete handling requirements via policy, while also considering business needs: if authorized users need data to verify certificates, the system can provide a restricted viewing path instead of blocking everyone.

## 4. Building a taxonomy for shared files

An illustrative taxonomy may have four levels:

| Level | Illustrative usage definition | Examples | Suggested handling rules |
| --- | --- | --- | --- |
| **PUBLIC** | Approved for publication by an authorized owner | Published course slides, public guidebooks | Allow release in official channels; check metadata before export |
| **INTERNAL** | Internal use only within designated scope | Unpublished editorial plans, internal meeting schedules | Internal teams per duty; restrict public links |
| **CONFIDENTIAL** | Contains personal, business, or operational info needing restriction | Learner email lists, class gradebooks | Specific recipients, class/team permissions, proper logs, limit exports |
| **RESTRICTED** | Major harm if disclosed or altered; may carry special requirements | Identity documents, auth secrets, highly sensitive investigation docs | Approved stores/systems, least privilege, strict control of external sharing and copies |

Level names and ordering are **illustrative**, not a global standard. Organizations can use other levels or tags, provided definitions, applicability conditions, and handling rules are clearly published.

Beyond general labels, **data category tags** can exist such as `personal_data`, `authentication_data`, `payment_related`, `children_data`, `legal_hold`, or `third_party_confidential`. Tags and levels address different dimensions: a legal tag does not automatically determine every permission or retention period.

### 4.1. Assessing both confidentiality and integrity impact

A gradebook needs **confidentiality** protection because it holds personal info, while also having high **integrity impact** because it affects certificates. A public guidebook may not require secrecy yet still needs protection against unauthorized alteration. Depending on workflow, the inventory can record both dimensions separately.

### 4.2. Classifying mixed content

A PDF with 20 public pages and 1 page containing a photo of an ID document does not become `PUBLIC` simply because most content is public. When parts cannot be controlled separately, protect the whole file at the level appropriate for its most sensitive component.

If the non-sensitive portion must be shared publicly, a strong approach is **creating an export with the sensitive part completely removed**, verifying metadata, comments, and hidden data, then evaluating and labeling the new export. The original retains its own label and permissions.

### 4.3. Classifying by processing purpose

`learner_export.csv` may serve class-roster reconciliation; that purpose does not justify sending full addresses, ID numbers, or unrelated data. Before deciding where to share, ask:

1. What does the recipient need to do?
2. Which columns/rows/pages do they need?
3. Can aggregate results, reference IDs, or masked versions be used?
4. Can view-only access be granted instead of creating downloadable copies?
5. Once the task finishes, are the data and access rights still needed?

Labels protect data that **must exist**; minimization asks **whether that data needs to exist and travel to this recipient**.

## 5. Discovering and inventorying file shares

### 5.1. Defining scope before scanning

Lock down:

- Which systems/tenants, root folders, workspaces, buckets, or storage zones are in scope.
- Production file shares, test shares, historical archives, partner workspaces, and locations synced locally by employees.
- Data types to search for and related processing purposes.
- Technical owner of the platform and data owner of the content.
- Authorized scanning permissions, content inspection depth, and data export limits.

Do not run a scanning tool that pulls all content of every file onto a personal machine "for classification"; the copies created by the tool can themselves become a new leak source. Prioritize APIs/metadata, approved scanning tools, and analysis inside controlled environments.

### 5.2. Inventory metadata first, content when needed

An inventory record can include:

| Attribute | Role |
| --- | --- |
| `asset_id`, `file_id`, `version_id` | Stable identifiers for the asset and version |
| `path`/`workspace_id` | Logical location; may change when moved |
| `name`, `type`, `size` | Identifies document type; insufficient to infer sensitivity |
| `owner`, `steward` | Person accountable for content and policy |
| `created_at`, `modified_at`, `last_reviewed_at` | Lifecycle and freshness of classification |
| `classification`, `data_tags` | Label and data categories |
| `classification_source` | Owner confirmation, DLP rules, inference tool, or inheritance |
| `confidence`/`review_state` | Confidence level and inspection status |
| `direct_permissions`, `inherited_permissions` | Sources of access |
| `sharing_links`, `external_recipients` | Sharing paths beyond standard ACLs |
| `purpose_id`, `retention_policy` | Purpose and lifecycle |
| `data_lineage`, `copy_origin` | Relationship to originals and exports |
| `evidence_ref` | Inspection evidence without raw sensitive content |

File paths are not always durable identifiers: files can be renamed, moved, or synced to another store. If the platform provides stable IDs, use IDs for tracking and store paths as mutable attributes.

### 5.3. Hidden data and derived content

A shared file can expose information beyond what users see on screen:

- **Word/PDF:** comments, tracked changes, author, custom metadata, hidden content layers.
- **Spreadsheets:** hidden sheets, cells outside print area, formulas, external links, pivot caches, chart source data.
- **Images/Video:** EXIF, location, timestamps, background audio, faces, or text on whiteboards.
- **Slides:** speaker notes, uncropped underlying images, off-slide elements, embedded objects.
- **Archives:** child files and folder structures can hold sensitive data despite harmless ZIP names.
- **Preview/search:** thumbnails, OCR text, search indexes can create content copies.

**Renaming extensions, zipping, or converting to PDF does not automatically make data less sensitive.** Even "hiding" text with a colored rectangle in a viewer may only obscure visually without removing sensitive text from the underlying file. When redaction is needed, use a process that genuinely removes content and verify the exported file.

### 5.4. When content cannot be analyzed

Encrypted files, password-protected archives, corrupted files, or unsupported formats can prevent scanning tools from determining content. Proper handling:

1. Record `scan_status: UNKNOWN_CONTENT` and the reason.
2. Inherit minimum protection from location/source if policy specifies, or apply conservative controls pending verification.
3. Assign the owner to verify via authorized means; do not attempt to crack/decrypt the file.
4. Avoid assigning `PUBLIC` simply because the scan found no PII.
5. Set a reassessment deadline, preserve evidence, and avoid leaving files in an "unknown" state indefinitely.

**No sensitive content detected** differs from **proven free of sensitive content**. DLP/ML/OCR tools can all produce false negatives or false positives.

## 6. Effective permissions: who can actually access it?

A file can be shared along multiple paths. Evaluating risk requires examining **effective permissions**, not just what the owner sees in one UI panel.

### 6.1. Permission sources

- Direct permissions on the file.
- Inherited permissions from folders, libraries, sites, or workspaces.
- User groups, nested groups, admin roles, and service identities.
- Network/share-level permissions (e.g., SMB environments) combined with filesystem ACLs.
- Sharing links for **specific people**, **org members**, or **anyone with the link**.
- External guests, accounts that left groups, or leftover permissions from old projects.
- Tenant policies, device conditions, or download/export rights.
- Local syncs, downloaded copies, and externally sent files, which cannot be revoked merely by editing the original file's ACL.

Access breadth and **propagation breadth** also differ: someone granted view access may be able to copy, print, screenshot, or re-share depending on the platform and access method.

### 6.2. Example evaluating permissions across a share

Suppose:

```text
Workspace: TeachingTeam
└── Shared
    ├── PublicCourseOutline.pdf
    ├── DraftAssessment.docx
    └── LearnerScores.xlsx
```

The `TeachingTeam` group has view access to the folder; additionally, `LearnerScores.xlsx` has an `anyone_with_link` sharing link. A folder named `Shared` does not allow inferring that all files carry the same safety level.

| File | Illustrative label | Expected permissions | Violation signals |
| --- | --- | --- | --- |
| `PublicCourseOutline.pdf` | `PUBLIC` after approval | Published on official channel | Comments/metadata not yet checked |
| `DraftAssessment.docx` | `INTERNAL` or higher | Approved editorial team | Broad link created prior to release |
| `LearnerScores.xlsx` | `CONFIDENTIAL`, `personal_data` | Assigned instructors and authorized staff | `anyone_with_link` without recipient limits |

**Remediation decision:** revoke or replace the broad link on the gradebook with permissions for specific people; inspect sharing/download logs and previously sent copies. Do not simply rename the link and assume the entire impact is resolved.

### 6.3. Effective permissions and nested groups

If employee A belongs to group X, group X belongs to group Y, and group Y has folder read access, A can read the file even without appearing in direct ACLs. On some platforms, share permissions and filesystem permissions combine by most-restrictive intersection; on others, sharing links provide a separate grant path. `Deny`, `Allow`, owner, and administrator rights each carry platform-specific semantics.

Do not write a simplistic ACL union/merge rule and claim it computes effective permissions across all systems. Use platform-appropriate APIs/checks, combined with **testing using authorized test identities** when needed.

### 6.4. Recipient and action matrix

| Recipient | View | Edit | Download | Share onward | Remarks |
| --- | --- | --- | --- | --- | --- |
| Verified owner | Per accountability | When needed | When needed | Per policy | Not every owner needs unrestricted sharing |
| Class instructor | Assigned class gradebooks | Only via approved workflow | As needed | Restricted | Must scope by class and term |
| Learner | Their own results | Cannot edit official scores | Per feature | Cannot share class-wide gradebook | Row/file enforcement, not just UI hiding |
| Approved auditor | Minimal record set per engagement | Usually no | May be restricted | Per contract and permissions | Time-bound and recipient-reviewed |
| Public link recipient | Only publication-approved materials | No | Depends on public channel | Can redistribute | Do not use for sensitive personal data |

This is an illustrative policy; actual permissions must match business processes, regulations, and platform capabilities. Blocking downloads in the UI cannot provide absolute protection against copying viewed information.

## 7. Classification and label-based sharing policies

### 7.1. Typical rules

| Label | Public link | Guest sharing | Edit rights | Additional requirements |
| --- | --- | --- | --- | --- |
| `PUBLIC` | Permitted after publication approval | Per purpose | Editors only | Inspect content, version, metadata |
| `INTERNAL` | Disallowed by default | When needed and assessed | Responsible team | Control duration and recipients |
| `CONFIDENTIAL` | No | Approved flows, identified recipients only | Per duty | Restrict exports, audit, mask if possible |
| `RESTRICTED` | No | Only with approved basis/special controls | Very restricted | Appropriate store, review/approval, strict safeguards |

Do not turn this table into a simplistic access-control rule based solely on labels. Recipients must also be checked for **purpose, role, resource, context, and sharing conditions**.

### 7.2. "Specific people" vs. "anyone with the link"

A link bound to specific recipients can require authentication or additional checks. An "anyone with the link" link can be forwarded unintentionally. Link passwords or expiration dates (if supported) are supplementary controls, **not equivalent to identity-based authorization**.

An org-wide internal link may still be too broad if a file is meant for a small team. "Not exposed to the public Internet" does not mean compliant with least privilege.

### 7.3. Access permissions should have a lifecycle

When a collaborator finishes work, a learner leaves a course, an employee transfers teams, or a vendor contract ends, permissions must be revoked or reassessed. Options include:

- Sharing link expiration when supported by the platform.
- Periodic reviews of group and external guest permissions.
- Project-group-based permissions tied to membership lifecycle.
- Automated revocation when business events conclude.
- Auditing existing links lacking owners or active purpose.

Do not let a guest link from years ago linger simply because its creator left the company and nobody knows if the file is still in use.

## 8. Enforceable file share classification workflow

### 8.1. Six-step cycle

```mermaid
flowchart TD
    A["Discover assets and sharing permissions"]
    B["Identify owner, purpose, and data"]
    C["Classify content, metadata, and risk"]
    D["Reconcile labels with effective access"]
    E["Enforce policy: minimize, permissions, DLP, retention"]
    F["Verify, audit, review, and update"]
    A --> B --> C --> D --> E --> F
    F -->|"File/owner/permissions change"| A
```

**Step 1 — Discover:** enumerate shares, folders, files, and sharing paths. Prioritize areas with personal data, external guest rights, public links, and exports from business apps.

**Step 2 — Identify owner and purpose:** does the file serve publication, instruction, support, auditing, certification, or testing? Who approves usage and is accountable for retention?

**Step 3 — Classify:** read content where authorized; combine tags, metadata, rules, and owner review. Never infer labels solely from filename, extension, or regex output.

**Step 4 — Reconcile permissions:** check direct/inherited ACLs, groups, links, guests, syncs/downloads, effective access, and recipients.

**Step 5 — Enforce:** narrow content scope, move to an appropriate store when needed, revoke overly broad links, apply access policies and retention. For sensitive data, do not "strip labels" to silence alerts.

**Step 6 — Verify:** verify effective permissions actually changed, new files do not leak via indexes/previews, copies remain governed, and no functional regressions occurred.

### 8.2. Classification states

A file can hold statuses such as:

- `UNCLASSIFIED`: not yet evaluated; does not mean `PUBLIC`.
- `AUTO_SUGGESTED`: tool predicted a label; needs check per confidence and risk.
- `OWNER_CONFIRMED`: owner confirmed content and label per policy.
- `POLICY_ENFORCED`: label and permissions appropriately applied.
- `NEEDS_REVIEW`: permission/content conflict, unreadable format, or missing owner.
- `RETIRED`: no longer serves business work; retention and copies must be handled.

Organizations may use other status names. What matters is **never equating automated predictions with verified decisions**.

### 8.3. When folders and files have different labels

A project folder may default to `INTERNAL`, while a grade file inside requires `CONFIDENTIAL`. If the platform only supports folder-level labels, sensitive files may need to be separated into a separately governed zone. Do not force every file to adopt the folder's lowest label.

Conversely, a folder containing only public documents may still require protecting **edit rights** against unauthorized modification. Classifying integrity impact helps design different controls for read vs. write access.

## 9. DLP and sensitive data detection

**Data Loss Prevention (DLP)** can help find, alert on, or block certain sensitive data sharing paths per policy. However, DLP does not replace purpose reviews, data owners, or authorization.

### 9.1. Signals that can be combined

| Signal | What it detects | Limitations |
| --- | --- | --- |
| Regex/format | Structured strings like emails, reference numbers, ID patterns | False positives and lacks purpose awareness |
| Keyword/context patterns | Content tied to learner records or vouchers | Can miss alternative phrasing |
| Existing classification labels | Files labeled by owners/tools | Labels may be missing or inaccurate |
| Fingerprints/approved templates | Content matching governed data sources | Requires protecting reference data |
| Authorized OCR/ASR | Text in scanned images or audio/video | Recognition errors, resource cost, increased processing risk |
| Metadata/file origin | File exported from a sensitive source | Does not prove current content remains unchanged |
| Group and recipient relations | Guest/public links on high-label files | May require handling legitimate exceptions |
| Owner review | Confirms business context, purpose, and circumstances | Labor-intensive; requires consistency oversight |

For identifier data, character patterns alone are rarely enough to distinguish valid IDs, synthetic data, or coincidental strings. Context checks, validation rules, and risk-based review are needed.

### 9.2. Minimizing data during scanning

Scanning tools can become sensitive content stores if they save full text and multiple preview pages for every file. Designs should:

1. Scan only assets within authorized scope and permissions.
2. Prefer local scanning or controlled processing environments.
3. Store minimal findings: `file_id`, data type, coarse match location, confidence, policy ID; do not store all matched values by default.
4. If excerpts are needed for review, mask and limit viewers/duration.
5. Enforce separate access control, auditing, and retention for scan metadata.
6. Control data sent to external analytics, OCR, or AI providers; do not allow reuse for training by default.

Do not feed entire user folders into external AI services just to assign labels. **The classification process itself must follow minimization principles.**

### 9.3. Auto-block, warn, and review

A policy can apply tiered responses:

- **Block:** prevent sharing `RESTRICTED` via public links.
- **Require approval:** require owner/authorized team review to share `CONFIDENTIAL` with specific guests.
- **Warn:** alert when sharing an internal folder more broadly than the needed team.
- **Monitor:** log unlabeled files to prioritize review without halting work immediately.

Choosing a tier must consider risk and functional recoverability. Wrongful auto-blocking can disrupt work, while permissive defaults can expose sensitive data. Authorized exception workflows with evidence are essential.

## 10. Masking, redaction, and sharing minimal copies

### 10.1. From source file to recipient copy

Suppose the original spreadsheet contains:

| learner_id | email | course_id | score | identity_document |
| --- | --- | --- | --- | --- |
| L-101 | learner-a@example.test | COURSE-07 | 85 | doc-ref-01 |
| L-102 | learner-b@example.test | COURSE-07 | 92 | doc-ref-02 |

A consultant only needs metrics to evaluate course quality. Sending the raw file with emails and ID document references is **oversharing**. An output can be generated:

```csv
course_id,learner_count,average_score
COURSE-07,2,88.5
```

A group count of two in the example easily enables inference if the recipient knows the class roster. Therefore, before release, evaluate group size, filters, linkability with external info, and statistical disclosure policy. **Aggregation does not automatically equal anonymization.**

### 10.2. Different techniques

| Technique | Effect | Notes |
| --- | --- | --- |
| **Projection/selection** | Export only needed pages, rows, columns | Check hidden sheets, comments, metadata, and embedded objects |
| **Masking** | Hide part of a value for viewers | Backend may still hold original data; do not use masked values for all reconciliations |
| **True redaction** | Remove content from the exported copy | Check text layer, history, attachments, comments after export |
| **Pseudonymization/tokenization** | Replace identifiers with codes | Codes and mapping tables can still link back to users |
| **Aggregation** | Convert individual data into group statistics | Check small groups and cross-report inference |
| **View-only access** | Restrict actions within the platform | Cannot prevent screenshots or manual copying |
| **Watermark** | Helps remind of purpose and trace shared copies | Does not prevent file redistribution |

A PDF "covered with a colored box over names" is not considered redacted if underlying text can still be selected/copied or hidden objects/layers viewed. For safe release, inspect **the final downloaded file**, not just the authoring UI.

### 10.3. Do not merge multiple purposes into one file

If the certification team needs verification photos, the learning team needs scores, and analytics needs metrics, do not build one "master export" containing all three for every group. Separate **data contracts and output files** by purpose; each file receives its own label, permissions, recipients, and retention.

## 11. Copies, sync, versions, and search

### 11.1. Propagation paths after sharing

```mermaid
flowchart LR
  ROOT[("Original file in workspace")]
  LINK["Sharing link"]
  GUEST["Guest / internal group"]
  SYNC[("Synced folder on device")]
  EXPORT[("Downloaded / emailed file")]
  INDEX[("Search index / preview")]
  VERSION[("Version history / snapshot")]
  BACKUP[("Backup")]
  ROOT --> LINK --> GUEST
  ROOT --> SYNC
  GUEST --> EXPORT
  ROOT --> INDEX
  ROOT --> VERSION
  ROOT --> BACKUP
```

After revoking the original link, **downloaded or emailed copies can continue to exist**. The platform can remove online access, yet it cannot automatically revoke every local copy. Thus, identify recipients and establish appropriate notification/revocation workflows within controllable boundaries.

### 11.2. Version history and trash

A grade file edited to delete the email column may still have an older version containing emails. "Edited current file" does not prove all data was removed from version history. Evaluate:

- Permissions to view/restore old versions.
- Retention limits for version history, trash bins, and snapshots.
- Policy-driven deletion mechanisms, including valid legal exceptions.
- Whether search indexes or previews built from older versions get updated.

Version deletion must follow platform features and specific rules; never arbitrarily destroy records subject to preservation obligations.

### 11.3. Sync and personal devices

Granted access can cause files to be downloaded or synced to devices. When staff leave a project, policy must review **device status, accounts, local data, and download rights**. Device management, sync restrictions, or authorized wipe mechanisms may be applied; effectiveness and authority depend on the platform.

Do not promise deletion of all offline copies without verifying devices and enforcement mechanisms. Report clearly what scope was controlled.

### 11.4. Search indexes, previews, and AI assistants

Many systems generate OCR text, thumbnails, and embeddings/indexes for content search. This can create **derived data** needing labels, permissions, purpose, and retention. If source file permissions change, check whether search/assistants still return snippets, content, or search results to unauthorized users.

An internal retrieval/AI system must not treat a file's presence in an index as permission for everyone to read its content. Enforce permissions during query and output, check ACL desync, avoid sending sensitive documents to out-of-scope providers, and assess leakage risk from prompt/response logs.

## 12. Retention, deletion, and legal holds

### 12.1. Shared files have multiple lifecycle clocks

For example:

- Learner assignment files supporting grading and appeals per academic policy.
- Temporary CSV exports for reconciliation needed only for the task duration.
- Contract documents may carry longer retention obligations than drafts.
- Guest links needed only during collaboration.
- Backups, version history, and trash carry separate lifecycle policies.

**Do not set a single fixed TTL for all files** just because they sit in the same folder. Retention must align with purpose, data type, trigger events, and justified exceptions.

### 12.2. Deletion plan for a file

To handle a valid deletion request or expired data:

1. Identify `file_id`, versions, owner, personal data, and related purposes.
2. Check for retention obligations or approved exceptions.
3. Stop sharing/revoke links if purpose has ended.
4. Process the original file and online copies under organizational control.
5. Check version history, trash, search indexes, previews, caches, and traceable exports.
6. Assess backups and restore procedures; do not promise immediate removal from every snapshot when unsupported by the platform.
7. Identify external recipients and appropriate handling request mechanisms.
8. Record evidence of actual state, data retained for valid reasons, and next milestones.

### 12.3. Do not use legal hold as a default label

A dispute or audit requirement can lead to preserving a specific set of files per applicable obligations. This requires **scope, approving authority, basis, review milestones, and end conditions**, not simply setting `legal_hold: true` on every file in a workspace.

Once the hold reason ends, evaluate and reapply expiration handling to overdue data. Do not leave files exempt from deletion indefinitely because an owner forgot to update a flag.

## 13. Practical scenario: course workspace and external auditor

### 13.1. Context

A training team uses a shared workspace:

```text
LearningWorkspace/
├── PublicMaterials/
│   └── CourseOverview.pdf
├── CurriculumDrafts/
│   └── DraftAssessment.docx
├── LearnerRecords/
│   ├── Scores_2026.xlsx
│   ├── CertificateVerifications.zip
│   └── SupportExports.csv
├── VendorReview/
│   └── ExternalAuditPackage.zip
└── Operations/
    ├── FailedUploadLogs.txt
    └── TestDataSnapshot.xlsx
```

Instructors need to edit slides; an external auditor needs to verify completion rates for certain courses; support staff need to troubleshoot upload errors. During collaboration, someone created an "anyone with URL" link to the entire `LearnerRecords` folder.

### 13.2. Asset-by-asset analysis

| Asset | Purpose and potential data | Proposed label for assessment | Priority controls |
| --- | --- | --- | --- |
| `CourseOverview.pdf` | Approved public course info | `PUBLIC` after review | Check author, annotations, version, and metadata |
| `DraftAssessment.docx` | Exam questions before release date | `INTERNAL` or higher per impact | Authoring team only; restrict pre-exam sharing |
| `Scores_2026.xlsx` | Scores, emails, comments | `CONFIDENTIAL`, `personal_data` | Block public links; scope by class and duty |
| `CertificateVerifications.zip` | May contain identity documents | `RESTRICTED` if confirmed to hold sensitive content | Authorized content review, restricted store, do not send raw ZIP |
| `SupportExports.csv` | Support ticket records, may include PII | `CONFIDENTIAL` or higher after analysis | Reduce fields, delete temp exports per policy |
| `ExternalAuditPackage.zip` | Package prepared for partner | Depends on **content after minimization** | Build selected dataset, verify recipients, expire links |
| `FailedUploadLogs.txt` | Error logs risking filenames, tokens, paths | Needs scanning and review | Do not send raw logs; strip unnecessary secrets and PII |
| `TestDataSnapshot.xlsx` | Possibly a production copy | `NEEDS_REVIEW` until verified | Replace with synthetic data or process copy per workflow |

Proposed labels are not final conclusions: actual content and purpose of each file must be verified, including embedded objects, hidden sheets, and unreadable archives.

### 13.3. Remediation roadmap for overly broad link

**Step 1 — Contain:** identify links, files, and accessible recipients; disable or narrow permissions under proper authority to stop further spread. If incident evidence preservation is needed, coordinate with security workflows before destroying traces.

**Step 2 — Assess:** review content, personal/sensitive tags, classification, link lifetime, and observable access/download events. Do not assume a link existing means it was downloaded; also do not assume missing logs prove nobody accessed it.

**Step 3 — Minimize:** the auditor needs only statistics or minimal evidence within approved scope. Create a separate minimized file instead of opening the source folder.

**Step 4 — Share safely:** grant permissions to specific recipients, expiration, appropriate actions, and extra safeguards. Check whether any guests are no longer involved.

**Step 5 — Handle copies:** identify downloads, emails, versions, indexes, exports, and backups within controllable organizational scope; notify and revoke per workflow.

**Step 6 — Verify:** use authorized test identities to confirm unauthorized users lack access; record evidence, owner, review date, and remediation status.

### 13.4. Creating a minimal data package

Suppose the auditor needs completion counts per course/quarter, not per-individual data:

```json
{
  "purpose": "course_completion_external_review",
  "period": "2026-Q4",
  "records": [
    {"courseId": "COURSE-07", "completedLearners": 138},
    {"courseId": "COURSE-12", "completedLearners": 92}
  ]
}
```

This is synthetic data for illustration. Verify the definition of "completed," reconcile sources, check small groups, and verify sharing terms before release. If the auditor requires individual learner records under valid authority and contract, evaluate that request separately and limit the record set rather than granting whole-folder access.

### 13.5. Post-launch controls

- Owners creating new files in `LearnerRecords` must confirm labels and recipients.
- Public links on sensitive documents are blocked or routed for approval per policy.
- Files long lacking an owner or clear purpose enter review rather than automatic immediate deletion.
- Periodic reports highlight high-label files with broad guest access.
- Exports and test snapshots carry separate lifecycle policies.
- Project offboarding revokes guests, group memberships, and reviews synced/downloaded copies.

## 14. Inventory templates and control policies

### 14.1. A file classification record

```yaml
file_asset:
  id: FILE-LEARNER-SCORES-2026
  workspace: learning-records
  owner: learning-operations
  purpose: administer_course_assessment
  data_categories: [personal_data, assessment_results]
  classification:
    level: CONFIDENTIAL
    source: owner_verified
    reviewed_at: "2026-11-30"
  sharing:
    allowed_recipient_groups: [assigned-instructors, authorized-learning-admins]
    public_link_allowed: false
    guest_access: requires_review
    downloading: purpose_limited
  retention:
    policy_ref: learner-assessment-lifecycle
    start_event: assessment_record_finalized
  copies:
    export_review_required: true
    backup_policy_ref: managed-backup-policy
  scan:
    status: reviewed
    evidence_ref: approved-review-ticket
  review_triggers:
    - new_external_recipient
    - content_change
    - link_permission_change
    - owner_change
    - retention_expiry
```

Values are **illustrative**. Do not treat `guest_access: requires_review` as a real control unless the platform implements the corresponding policy, workflow, and enforcement point. Review dates, group names, labels, and retention must match actual records.

### 14.2. Example rule preventing over-permissioning

Pseudocode for a sharing action:

```text
function requestShare(file, actor, recipient, action):
    classification = loadVerifiedClassification(file)
    purpose = loadApprovedPurpose(file, recipient)
    effectiveRecipients = resolveRecipientsAndLinks(file, recipient)

    if classification is UNKNOWN or purpose is UNKNOWN:
        return REQUIRE_REVIEW
    if not isAuthorizedToShare(actor, file, action):
        return DENY
    if not policyAllows(classification, purpose, effectiveRecipients, action):
        return DENY
    if requiresAdditionalApproval(classification, recipient):
        return REQUIRE_APPROVAL

    return ALLOW_WITH_CONSTRAINTS(
        recipients=effectiveRecipients,
        permissions=minimalActions(action),
        expiry=approvedExpiry(file, recipient)
    )
```

**Critical condition:** the real enforcement point must apply constraints before creating the permission/link. `resolveRecipientsAndLinks` must use platform semantics and expand nested groups; never infer permissions from display names. If the system cannot enforce a mandatory constraint, deny or route to an alternative secure sharing flow.

### 14.3. Sharing exception table

| Field | To record |
| --- | --- |
| `request_id` | ID and requester |
| `file_ids` | Specific list of files, not just a general folder name |
| `classification` | Label and data categories |
| `purpose` | Why the recipient needs the data |
| `recipient_identity` | Verified recipient, organization, scope |
| `fields/pages_needed` | Portions genuinely required to share |
| `alternatives` | Why masking/aggregation/view-only are insufficient if raw files are requested |
| `approved_actions` | View, edit, download, onward share |
| `validity` | Expiration, revocation trigger, review milestone |
| `approvals` | Owner, security/privacy where appropriate |
| `evidence_and_closure` | Link, enforced permissions, verification results, and revocation |

Never let a "one-time exception" leave permanent open access. If evidence preservation obligations apply, evaluate separately against purpose and retention policy.

## 15. Testing, metrics, and maintaining classification

### 15.1. Sample control tests

| Test case | Expected result |
| --- | --- |
| `CONFIDENTIAL` file given `anyone_with_link` | Blocked or conflict resolution required before granting |
| Guest with expired contract still in group | Permissions revoked per workflow |
| File inside `INTERNAL` folder contains ID documents | Not automatically assigned a lower label due to folder |
| Spreadsheet has hidden sheet/personal metadata | Detected or routed to owner review |
| ZIP unscannable due to encryption | Not treated as "non-sensitive"; handled as unknown status |
| Redacted PDF downloaded | Removed content cannot be recovered under appropriate checks |
| Original link revoked yet file has old versions | Remaining versions and rights reviewed |
| Minimized export for partner | Contains only needed fields, proper label, and right recipient |
| File permissions changed | Search index/preview and cache stop serving unauthorized content |
| Expired file deleted | Trash, versions, indexes, backups, and exports checked within scope |
| Misconfigured DLP causes false positives | Resolution mechanism exists without breaking legitimate work |
| Test file uses real learner data copy | Detected, routed for workflow remediation or synthetic replacement |

### 15.2. Governance metrics

| Metric | Usefulness |
| --- | --- |
| Percentage of files with verified owner and label | Measures classification coverage |
| Number of high-label files with inappropriate public/guest links | Detects over-sharing risk |
| Number of unscannable or ownerless files | Prioritizes blind-spot investigation |
| Percentage of guest links with expiration and purpose | Evaluates permission lifecycle management |
| Number of exports containing out-of-purpose data | Identifies minimization opportunities |
| Percentage of files and versions with retention policies | Measures lifecycle governance |
| Time to detect and remediate mis-sharing | Measures response capability |
| Percentage of owner/label/permission changes audited and reviewed | Measures maintainability |
| Count of personal data items found in logs, tests, previews | Detects unintended copies |
| Rate of verified permission reductions post-review | Measures enforcement outcome rather than closed-ticket count |

Metrics must be interpreted by purpose and risk: one newly created unclassified file does not carry the same impact as a folder of thousands of ID documents with a public link. Avoid gaming counts by automatically downgrading labels or ignoring hard-to-process files.

### 15.3. Change-driven governance

Events that must trigger re-evaluation:

- Owner changes; staff switch teams or leave the organization.
- File is copied/moved to another workspace or exported.
- New link created, link type changed, guest added, or download rights altered.
- Content gains sensitive fields, comments, or attachments.
- New version is staged for public release.
- Integration of new search/OCR/AI assistants or third-party tools.
- Expiration of project, purpose, retention, or sharing terms.
- Incident detected or unknown-origin data found in tests/logs.

If classification runs only once when a folder is created, policies will quickly diverge from reality.

## 16. Common misconceptions

| Misconception | Problem | Appropriate practice |
| --- | --- | --- |
| "A folder named Public means public data." | Content may still hold PII or secrets | Inspect content and publication approval |
| "A labeled file is already secure." | ACLs/links/guests may be overly broad | Reconcile labels with effective access |
| "Password-protecting a ZIP completes classification." | Actual content and protection remain unknown | Record unknown, owner review, conservative controls |
| "PDFs contain no hidden data." | Text layers/comments/metadata may hold data | True redaction and inspect exported file |
| "Renaming or converting formats lowers the label." | Data may stay intact or remain easy to re-identify | Evaluate transformations and outputs |
| "No PII scanned means it can be marked PUBLIC." | DLP has false negatives and unsupported areas | Combine owner, purpose, context, and evidence |
| "Only internal users have the link so it's safe enough." | Too many staff may lack a need to know | Least privilege per duty |
| "Deleting the link revokes all copies." | Downloads, emails, caches, and indexes may remain | Manage lineage, copies, and revocation workflows |
| "Deleting only the current file suffices." | Versions, trash, backups, previews still hold data | Inventory and process per platform/lifecycle |
| "View-only means it cannot be copied." | Viewers can capture info by other means | Manage recipients and assess residual risk |
| "All aggregate reports are anonymous." | Small groups and multi-dimensional filters enable inference | Assess re-identification prior to sharing |
| "Scanning content to classify carries no risk." | Scanners may store full text/previews | Apply minimization to the scan process itself |
| "Data classification determines retention." | Duration depends on purpose/obligations | Dedicated lifecycle rules per data type |

## 17. Practice exercise

An enterprise uses team shared drives and cloud drives for a partner training program. The project contains: registration records, public slides, class videos, gradebooks, identity verification documents, contract drafts, document upload error logs, reconciliation exports, and test files built from production data. A manager wants to share the "entire project folder" with an accreditation contractor for two weeks.

Perform the following:

1. Identify the file shares, folders, links, groups, guests, and copy stores to inventory.
2. Create a four-level taxonomy with descriptions and permission rules for each level.
3. Propose labels for each file type, noting where content verification is required.
4. Determine effective permissions when a file inherits folder permissions and is also shared via a link.
5. Point out places that may hold hidden data: sheets, comments, video, EXIF, archives, thumbnails, search indexes.
6. Design the minimal package the contractor genuinely needs, separated from the source folder.
7. Specify actions if a public link existed prior to discovery; distinguish "potentially accessible" from "accessed/downloaded."
8. Define conditions for granting guest access, link expiration, view/download rights, and approvers.
9. Describe verification steps after two weeks: links, guest membership, downloaded files, backups, versions, and data remaining at the partner.
10. Design a deletion scenario for an export containing emails after reconciliation, evaluating retention and copies.

**Reference guidance:** do not grant whole-folder access simply because the contractor is authorized to evaluate certain metrics. Separate data needed for sharing by purpose, apply appropriate labels, inspect content/metadata, verify recipients, and enforce expiration. Links/ACLs must be governed alongside DLP and retention. Never claim downloaded files vanished after revoking a link.

### File share classification checklist

- [ ] Inventoried platforms, folders, files, owners, versions, and data sources.
- [ ] Identified file purpose and necessary recipients.
- [ ] Classified content, metadata, hidden sheets, comments, images/scans, archives, and derived data where appropriate.
- [ ] Mechanism exists for unscannable files or undetermined owners.
- [ ] Sensitivity labels and integrity requirements assessed in proper context.
- [ ] Checked effective permissions, inherited rights, groups, guests, and links.
- [ ] Public/guest links restricted and approved commensurate with labels.
- [ ] Evaluated projection, masking, redaction, and aggregation before export.
- [ ] Shared files have clear recipients, permitted actions, expiration, and status.
- [ ] DLP/scanning avoids retaining excessive sensitive content and handles false positives/negatives.
- [ ] Inventoried sync copies, downloads, emails, versions, trash, indexes, previews, backups, and tests.
- [ ] Retention and handling mechanisms exist when purpose ends or valid requests arise.
- [ ] Audits and effective-permission verification run after changes, not just ticket status updates.
- [ ] Owner and review triggers defined when content, labels, groups, or recipients change.

## 18. Key takeaways

**File share classification is data classification in a context of multiple access paths and multiple copies.** A right label with a wrong link still causes risk; a tight ACL with forgotten exports, old versions, or test data still creates exposure points. Therefore, combine **content and metadata → owner, purpose → label → effective permissions and recipients → pre-sharing data minimization → DLP and monitoring → retention, deletion, and copy governance**.

In `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the ultimate goal is not creating as many labels as possible, but ensuring **each person receives only the data slice needed for authorized work, for an appropriate duration, with traceability and cleanup once purpose ends**. Verify against actual files and permissions rather than relying solely on folder names, display labels, or policy descriptions.

**Guiding references:** NIST SP 800-53 on access control, inventory, and information protection; NIST Privacy Framework on personal data risk reduction; administration and sharing-control documentation from your file-share platform provider; OWASP Logging Cheat Sheet to avoid writing unnecessary sensitive data into audits/logs. Labels, schemas, and rules in this lesson are educational examples; during implementation, verify permission semantics, retention, and legal requirements of the specific system.
