# Controlling Data in File Uploads

> **Chapter:** Data Collection  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — exploring privacy protection across the entire personal data lifecycle, from purpose specification, minimization, transparent notice, and data subject rights to sharing governance, retention, erasure, and privacy impact assessments. This lesson examines **designing, ingesting, inspecting, storing, using, and ending the lifecycle of user-uploaded files**.

## Learning Objectives

After this lesson, learners can:

1. Identify **visible personal data, hidden content, and metadata** in images, PDFs, Office documents, spreadsheets, audio recordings, archives, or mixed files.
2. Explain why **file upload is a data collection flow**, not a simple input field; analyze purpose, necessity, sensitivity, involved subjects, and generated copies.
3. Design an end-to-end pipeline from **file selection → temporary staging → inspection → classification → scoped admission → access control → retention/erasure** with clear gates.
4. Distinguish **file security scanning** from **personal data review, DLP, classification, and data minimization**; understand each measure's limits.
5. Assess risks from **EXIF, PDF metadata, tracked changes, comments, hidden sheets, embedded objects, OCR, extraction, and previews**.
6. Design notices, choices, and error handling that help users **avoid inadvertently sending more data than the purpose requires**.
7. Build test cases covering **access control, unsuitable files, race conditions, retries, scanner failures, recipients, derived data, DSAR, retention, and preventing data resurrection**.
8. Create a **control matrix and acceptance plan** to review upload features before processing real files.

## 1. Opening Scenario: A PDF Containing Far More Than a Transcript

An online learning platform lets learners upload **academic transcripts to apply for tuition support**. The form says: "Please attach your latest transcript."

A learner uploads a five-page PDF:

- Page 1 is the transcript needed to assess eligibility.
- Page 2 shows a national ID number and home address.
- Page 3 is a school letter containing another person's name, email, and phone number.
- Page 4 is a scanned medical certificate.
- Page 5 is an illegible scan.

The file also contains **author name, software name, creation and edit history** in metadata. The developer sees only a single **file** field; the service ingests the whole file and then:

1. Uploads the original to object storage.
2. Generates a thumbnail or preview.
3. Sends contents to an OCR service.
4. Stores extracted text in a search index.
5. Writes filename and path into logs.
6. Creates copies for tuition reviewers and reporting teams.

Even if the transcript image is encrypted in storage, the system may have **collected far more data than necessary**, including highly sensitive info and other people's data. The file may persist in multiple places the product team has never inventoried.

**The problem to solve:** the organization only needs evidence of academic results, yet the interface receives **an unstructured data bundle** potentially carrying multiple purposes and subjects.

The solution is not merely "virus scanning" or "encrypting files." Control **necessity, data scope, usage permissions, copies, and lifecycle** before upload, during processing, and after completion.

## 2. File Upload Is a Personal Data Collection Activity

User-submitted files can simultaneously carry:

- **Data provided by the user:** photos, documents, contracts, essays, transcripts, audio.
- **Data about others:** people in photos, signatories, classmates on grade sheets, contact details in documents.
- **Observed or metadata:** capture timestamp, device, location, author name, folder path, edit history.
- **Inferable data:** health group, financial status, academic performance, behavior, or social ties.
- **Newly generated processing data:** OCR text, transcripts, embeddings, classification labels, preview images, checksums, operation logs.

A file lacking a person's name in visible text can still be personal data if **linkable to an account, record ID, face, voice, or data in another system**.

### 2.1. Three Layers to Identify

| Layer | Examples | Why Control Is Needed? |
| --- | --- | --- |
| **Visible content** | Full name, grades, face photo, address, health records | Can exceed purpose, contain sensitive or third-party data |
| **Structural/hidden inside file** | Comments, tracked changes, hidden sheets, embedded objects, PDF attachments | Users may be unaware of what the system actually receives |
| **Upload context** | Submitter account, timestamp, IP address, storage location, viewers | The upload event itself can link to an individual |

### 2.2. Questions to Answer Before Adding an Upload Button

1. **Specific purpose:** why is a file needed and which exact contents are genuinely required?
2. **Lower-data alternative:** can a structured form, verification status, or a few fields replace the entire document?
3. **Mandatory status:** who must upload, who can use alternatives, and what happens if omitted?
4. **Potential data types:** sender info, others' info, sensitive data, unrelated info?
5. **Who views it:** only case reviewers, or also support, analytics, vendors, models?
6. **Processing operations:** raw storage, OCR, data extraction, manual review, vendor forwarding, or AI training?
7. **Notice and conditions:** does the sender know purpose, recipients, lifecycle, rights, and limits per applicable rules?
8. **Completion:** if rejected, approved, or withdrawn, how is the file disposed of?

### 2.3. Do Not Treat the User Selecting a File as a License for Everything Inside

A user uploading a dossier **does not automatically mean** the organization may use every page, all metadata, or third-party data for any purpose.

Distinguish:

- **Sender's ability to pick a file:** UI action.
- **Purpose and processing conditions:** evaluated per activity and applicable law.
- **Consent if needed:** must meet respective conditions—never inferred from an upload click.
- **Rights and duties for others' data:** may apply even when the account holder uploaded it.

Do not assume every upload requires a consent checkbox, nor assume every upload is automatically a valid basis. Assess **legal framework, service relationship, data categories, and party roles** accurately.

## 3. Minimize Before the User Picks a File

The most effective data-reduction control is usually **not requesting an unnecessary file**.

### 3.1. Redesigning Collection Requirements

| Business Need | Broad, Risk-Prone Collection | Alternatives to Consider |
| --- | --- | --- |
| Verify course completion | Require photo of full academic dossier | Verification code, status from authorized source, or minimal result fields |
| Merit-based scholarship review | Require full transcripts and family docs | Only required academic pages/criteria, support masking out-of-scope parts |
| Check enrollment status | Require scanned ID cards from all learners | Verify via lower-data mechanism when conditions allow |
| Troubleshoot app bug | Require full device log bundle | Redacted/minimized logs for needed timeframe and event types |
| Grade assignments | Accept any file in any format | Choose fitting file types and contents, omit unneeded fields |
| Disability accommodation | Require submitting full medical dossier | Assess minimal confirmation form, tight permissions, heightened safeguards when needed |

**Lower-data options** must still preserve accuracy, fairness, accessibility, and business needs. Never force users to erase details that invalidate required evidence where inappropriate.

### 3.2. Pre-Upload Guidance

The interface can state:

> "Upload only the page or document section showing the required academic results. Before uploading, check and mask unrelated details such as addresses, national IDs, or others' info, provided masking does not invalidate the record. If you cannot separate or mask it, use the published support channel."

This is **sample wording**—use only if the organization can accept masked/excerpted files and does not require intact originals.

### 3.3. Do Not Push Complexity onto Users to Evade Responsibility

If a product accepts bulky uploads without clear field guidance and then claims "the user is responsible for sending extra data," that is not Privacy by Design.

Organizations should proactively:

- Constrain document requests, file types, and feature scope.
- Give **understandable and actionable** guidance.
- Plan for users unable to trim files or needing to submit intact originals.
- Build support routing to handle files with out-of-scope content safely.
- Avoid repurposing discovered excess data for new goals.

## 4. Hidden Data in Common Formats

No scanner catches all hidden data flawlessly. Know the structure and risk profile of each format.

### 4.1. Images: EXIF, GPS, Faces, and Backgrounds

JPEG/HEIC/TIFF or other image formats can carry metadata:

- Capture or modification time.
- Device make, software, camera settings.
- GPS coordinates or location tags, if present.
- Captions, creator name, or custom fields.

**Visible content** can also reveal more than senders realize: documents on a desk, license plates, phone numbers, mirror reflections, bystanders, QR codes.

A **thumbnail** can keep showing sensitive contents; stripping EXIF from previews does not remove visible information.

### 4.2. PDF: Text Layers, Attachments, and Metadata

A PDF can hold:

- Selectable/copyable text beneath visible images.
- Metadata on author, title, software, timestamps, and history.
- Form fields, annotations, comments, attachments, or embedded objects.
- Hidden layers/content, OCR text sitting behind scanned images.
- Structures or elements capable of exploiting viewer vulnerabilities.

Drawing a black box over an image in a PDF **does not guarantee underlying text was removed**. When redacting, **strip source content properly**, inspect with verification tools, and check output results.

### 4.3. Word/PowerPoint: Comments, Revisions, and Embedded Objects

Office files can contain:

- Comments, reviewer names, tracked changes, and deleted text in revision history.
- Document properties, author, company, template paths.
- Speaker notes, hidden slides, or cached content.
- Embedded spreadsheets, images, chart data, or objects holding out-of-scope data.
- Macros or active content posing security risks.

"Save as PDF" does not guarantee all metadata or hidden content vanished. Inspect **input files, conversion pipeline, and output files**.

### 4.4. Excel/CSV: Hidden Sheets, Wide Data, and Formulas

Spreadsheets can contain:

- Hidden rows/columns/sheets, named ranges, and comments.
- Multi-person tables with sensitive columns beyond target columns.
- Pivot caches, external links, or links to other workbooks.
- Formulas posing risks when opened or re-exported.

CSV has no hidden sheets yet can carry bulk records and **formula injection** if cells open in spreadsheet software. Protect readers/staff upon export and viewing; never assume CSV is harmless plain text just because the extension looks simple.

### 4.5. Audio, Video, and Transcripts

Audio/video can capture:

- Voices, faces, and conversations of bystanders.
- Location, timestamps, device metadata, or embedded subtitles.
- Sensitive context casually mentioned by speakers.
- Transcripts/labels/embeddings generated in subsequent steps.

When integrating speech-to-text or AI analysis, verify **purpose, recipients, rights, and retention** for both source media and newly generated data.

### 4.6. ZIP and Compressed Archives

Archives can hold entire folder trees the user never meant to share, or decompress to massive volumes. They also introduce technical risks:

- Deeply nested files and nested archives.
- Path structures enabling **path traversal** during unsafe extraction.
- **Decompression bombs**, huge expanded sizes, or unbounded file counts.
- Encrypted entries unscannable by current pipelines.

Accept archives only if **the purpose genuinely requires it** and limits, sandboxes, validation, and proper workflows exist. A ZIP named "transcript" does not prove it holds only a transcript.

### 4.7. File Type Matrix

| File Type | Unintended Data | Inspection Points |
| --- | --- | --- |
| Images | EXIF/GPS, backgrounds, bystanders | Metadata, image type, previews, masked regions |
| PDF | Text layers, comments, attachments, metadata | Proper parser, redaction and derivative checks |
| DOCX/PPTX | Revisions, comments, author, embedded objects | Inspect hidden content and conversion outputs |
| XLSX/CSV | Hidden sheets, extra columns, formulas, bulk data | Schema, scope, formula-injection on export |
| Audio/video | Voices/faces, metadata, transcripts | Content type, downstream processing, vendors |
| ZIP/archives | Diverse file types, nesting, paths, huge payloads | Extraction limits, entry walking, anti-traversal |
| Encrypted/password-protected | Uninspectable content | Rejection policy or separately controlled review route |

## 5. Risk Assessment: More Than Malware

Malware scanning is a vital **security** control. Yet a malware-free file can still harm privacy.

| Risk | Example | Consequence to Individuals |
| --- | --- | --- |
| **Over-collection** | Transcript accompanied by unneeded address, medical files | Sensitive data retained/shared beyond purpose |
| **Third-party exposure** | Grade sheet listing entire class | Others' data collected without clear context |
| **Unauthorized access** | Teacher of Class A views Class B's file | Exposes learning records or ID documents |
| **Out-of-scope sharing** | OCR service receives whole PDF instead of needed section | Expands recipients and processing purposes |
| **Excessive retention** | Temp files, previews, OCR text never expire | Data persists after purpose ends |
| **Out-of-purpose inference** | Document contents indexed for search/AI | Builds unassessed profiles/inferences |
| **Log/URL leaks** | Logging filenames, download tokens, or error snippets | Leaks outside primary file access controls |
| **Post-remediation resurrection** | Backups/queues recreate deleted metadata | Continues usage against valid rights states |
| **File abuse** | Scripts, macros, or nested archives | Data exposure or outages via file-parser exploits |

**Organizational risks** like fines, financial loss, and reputation may warrant tracking. Yet privacy assessments must specify **which individuals are affected, how, and with what uncertainty**.

## 6. Safe Intake Architecture: Never Publish Unverified Files

A reference design can use a **temporary intake/quarantine zone**, isolated from where staff or other users can download files.

### 6.1. Flow Diagram

~~~~mermaid
flowchart TD
    A[User selects file] --> B[UI guides scope and purpose]
    B --> C[API verifies account, authz, purpose, and upload session]
    C --> D[Upload to private staging zone]
    D --> E[Verify size, type, structure, and integrity]
    E --> F[Security scan in isolated environment]
    F --> G[Classify PII/metadata and check purpose scope]
    G --> H{Meets usage conditions?}
    H -->|No| I[Reject / request fix / controlled review]
    H -->|Yes| J[Admit to store scoped by purpose and tenant]
    J --> K[Preview/OCR/index only when needed]
    K --> L[Execute business task with least privilege]
    L --> M[Retention, individual rights, and end of lifecycle]
    I --> N[Purge/restrict temp file per policy]
    E --> O[Fail-safe on check error]
    F --> O
    G --> O
    O --> P[Pending / quarantined state, do not publish file]
~~~~

**This is a reference architecture.** Steps may vary by domain, yet one invariant must hold: **files not passing mandatory checks must never enter shared flows**, and statuses must reflect reality.

### 6.2. Critical Invariants

1. Upload sessions are created only when the sender is **authorized** for the exact case/tenant/purpose.
2. Temporary files are stored **private**, never immediately exposed at public URLs or search indexes.
3. Never trust **filenames, client-declared MIME, Content-Type, or extensions** as sole proof of content.
4. Structural checks, resource budgets, and appropriate scans run in isolated environments.
5. If a mandatory step **times out, crashes, or cannot inspect**, never flip status to ACCEPTED.
6. Accepted files reach only services and recipients **within the assessed purpose**.
7. Every derivative (preview, thumbnail, OCR text, index) has an **owner, ACL, and lifecycle**.
8. Rectification, erasure, restriction, or purpose-end workflows cover originals **and** related copies.
9. Logs, metrics, and audit records never replicate extra personal data beyond need.

### 6.3. States Must Be Explicit

| Illustrative State | Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| **INITIATED** | Upload session created | File uploaded successfully |
| **UPLOADED_QUARANTINED** | File landed in private staging | Content verified or safe to read |
| **VALIDATING** | Checking type, limits, structure, metadata | File is fully valid |
| **SCANNING** | Scanning per policy | Guaranteed malware-free or PII-free |
| **REVIEW_REQUIRED** | Needs authorized human scope/exception review | File already usable for business task |
| **REJECTED** | Rejected per outcome/defined criteria | Permitted to keep file indefinitely |
| **ACCEPTED_FOR_PURPOSE** | Permitted into defined workflow | Permitted for arbitrary purposes |
| **PROCESSING** | Running OCR/conversion/extraction in scope | All derivatives already governed |
| **PURGED / RETAINED_UNDER_RULE** | Lifecycle state per outcome and retention rules | File deleted from every copy everywhere |

Separate **file state**, **business state**, **derivative state**, and **individual rights state** when lifecycles differ. A single boolean `uploaded=true` is insufficient.

## 7. File Type Verification and Resource Limits

### 7.1. Client Checks Only Aid UX

The UI can hint that PDFs or images are accepted and show max size. Yet senders can call APIs directly, spoof headers, rename extensions, or send unexpected multipart payloads.

**Server must re-verify**:

- Sender identity and permission on target case.
- Purpose and accepted file types for the function.
- Actual **byte size**, page/frame/pixel counts where needed.
- True content type via reliable parsers/file signatures within supported scope.
- File structure, corruption, embedded content, and special formats.
- File count limits, upload rate, total storage, and quotas per risk.
- Resources consumed post-decompression/conversion/OCR.

No single MB or page limit **fits globally**. Limits must align with purpose, devices, processing capacity, risk level, and accessibility needs.

### 7.2. Filenames Are Untrusted Data

Filenames can carry full names, ID numbers, special characters, path traversal sequences, or UI-spoofing text.

Practices:

- Generate **random server-managed object keys**; never use raw filenames as storage paths.
- Store original names minimally only when genuinely needed; escape properly for display context.
- Keep original filenames out of public URLs, broad-access logs, or notifications unless needed.
- Prevent cross-subject/tenant overwrites even when two users pick identical filenames.
- Never use client strings to determine access permissions or storage locations.

### 7.3. Archives, Item Counts, and Zip Bombs

If accepting archives, control:

1. Permitted archive and compression formats.
2. Maximum nesting depth.
3. Total **decompressed** size and entry count.
4. Absolute paths, parent-directory traversals (`..`), and symlinks/hardlinks where relevant.
5. Mixed files, deceptive extensions, encrypted nested entries.
6. Timeouts/CPU/memory/storage budgets and error cleanup.

A 2 MB ZIP can expand enormously. **Checking upload size alone is insufficient** to protect systems and co-hosted files.

### 7.4. Encrypted or Unreadable Files

When parsers or scanners cannot inspect content:

- **Never assume clean.**
- Define clear rejection, user-resubmission, or controlled-review policies.
- Restrict access while pending.
- Give helpful feedback **without leaking sensitive contents via error messages**.
- Never crack encryption or ask for passwords over insecure email just to speed handling.

Real workflows must balance document protection, evidence requirements, and user accessibility.

## 8. Separate Malware Scanning, DLP, and Content Review

These three activities relate yet **target different goals**.

### 8.1. Comparison

| Activity | Question | Can Detect | Does Not Prove |
| --- | --- | --- | --- |
| **File validation** | Right type/structure, size, and allowed range? | Spoofed extensions, structural errors, limit breaches | Content lacks excess personal data |
| **Malware/security scanning** | Signs of malicious or executable risk? | Known malware signatures, dangerous constructs, some exploits | Free of PII or guaranteed zero malware |
| **DLP/PII classification** | Out-of-purpose or sensitive data needing review? | ID patterns, keywords, some structured data recognition | Found all occurrences, including scans/hidden/variants |
| **Human/content review** | Content fits purpose and evidentiary need? | Context automation misses, third-party info | Lawful basis exists or zero human errors |

### 8.2. DLP Is Not the Final Verdict

DLP faces:

- **False positives:** course codes or exercise numbers resembling national IDs.
- **False negatives:** skewed scans, handwriting, unaccented Vietnamese, masked areas, odd fonts/encodings.
- **Structural blind spots:** PDF attachments, hidden sheets, OCR layers, encrypted files, nested archives.
- **Contextual limits:** some IDs are genuinely needed for assessed purposes; others are out of scope.

When systems flag "sensitive data detected," enforce a **triage, routing, permissioned review, and disposition workflow**—never blindly auto-delete or broadcast the whole file to many staff.

### 8.3. Govern the Scanning Tools Themselves

Scanners, OCR engines, or DLP tools **are themselves personal data processing points**. Evaluate:

- Running in-house, isolated environment, or sending files to external providers?
- Does the tool retain original files, extracted text, logs, or samples for improvement?
- Does it use data to train models or support other products?
- Where is data stored and which staff/vendors can view it?
- Does it support deletion/restriction and meet related obligations?
- How is isolated scanning secured against unauthorized read paths?

Never claim "we don't share data" if files travel to an unassessed external scanning service.

## 9. Redaction, Metadata Removal, and Safe Conversion

### 9.1. Different Processing Operations

- **UI hiding:** masking during preview; does not remove from original file.
- **Metadata removal:** stripping author, location, or device info from processed copies.
- **True redaction:** permanently removing sensitive content from usable/shared copies so it cannot be recovered via copy-paste, layers, or properties.
- **Page splitting or field extraction:** taking only business-required portions.
- **Sanitization/content disarm (CDR):** removing or neutralizing active components when needed, potentially altering file functionality.

Never equate these actions. Drawing a black rectangle on an image still leaves the original in storage; placing an overlay in a PDF can leave underlying text intact.

### 9.2. Guidelines for Choosing Processing Methods

1. Determine **truly needed content** and whether altering the file is valid.
2. Match sanitization/redaction techniques to the file type.
3. Produce a scoped working copy; protect the original under separate basis and purpose if retention is needed.
4. Verify output via **parsers, text extraction, metadata inspection, and previews**—not merely eyeballing images.
5. Limit data in processing tool logs and temporary files.
6. Record processing facts and tool version minimally.
7. Inform users if sanitization removed required info; support resubmission.

### 9.3. Caution with Evidentiary Documents

In some workflows, **originals** or metadata matter for provenance verification or anti-tampering. Never strip/alter evidence without assessing business and legal requirements.

A sound design may:

- Store originals in tight-access vaults **only with valid basis and retention limits**.
- Generate minimized working copies for reviewers and downstream systems.
- Prohibit using originals for out-of-scope analytics or AI.
- Enforce separate reconciliation/review and end-of-lifecycle rules.

**Keeping originals** does not mean giving everyone permission to open them.

### 9.4. User Self-Redaction Before Sending

Tools can guide or offer on-device masking tools, provided you:

- Clarify **pre-upload masking** vs. server-side masking after upload.
- Never advertise "permanently deleted" if the tool only draws overlays.
- Ensure only the redacted version transmits—avoid uploading originals in parallel.
- Provide paths for users unable to self-redact or documents disallowed from alteration.
- Check whether other leaks remain in metadata, thumbnails, or adjacent pages.

## 10. Access Control by Subject, Case, and Purpose

A "malware-free" file must still be **inaccessible to unauthorized viewers**.

### 10.1. Attributes to Bind

| Attribute | Purpose |
| --- | --- |
| **Upload ID & object key** | Random internal identifier avoiding reliance on original filename |
| **Data subject / case** | Knows whom the file concerns; may include third parties |
| **Uploader / authorized representative** | Distinguishes submitter from subject and representative |
| **Tenant/organization** | Prevents cross-organization access |
| **Purpose ID** | Limits file usage to specific activity |
| **File class / sensitivity** | Selects proportionate protection level |
| **Processing state** | Blocks reading prior to passing mandatory checks |
| **Recipient / viewer roles** | Defines who views originals, previews, and extracted data |
| **Retention and rights state** | Bounds lifecycle per requests, exceptions, and state changes |

### 10.2. Access Matrix Template

| Role | Original | Minimized Copy | OCR Text / Metadata | Notes |
| --- | --- | --- | --- | --- |
| Uploader | Access own files per feature | When feature allows | Per rights and notices | Cannot view others' files by guessing URLs |
| Case reviewer | Only if needed and approved | Prefer task-scoped copy | Needed fields only | Scoped by case, tenant, and purpose |
| Support | Per ticket and necessity | May use restricted view | No default full read | Never use broad admin privileges |
| Data analyst | Usually unneeded | Non-identifying stats when suitable | Approved purpose only | Never treat uploads as default training data |
| OCR/scanner service | Exact job and purpose | Approved input only | May produce derivatives | Least-privilege service account and lifecycle |
| Vendor | Strictly permitted parts under valid contract/conditions | Prefer minimal data | When vetted | Audit, deletion/return per obligations |

This is a **governance template**, not an off-the-shelf RBAC rule. Enforce authorization at **server-side APIs, object storage, CDNs, previews, downloads, and derived systems**.

### 10.3. Broken Object-Level Authorization

If an endpoint serves:

~~~~text
GET /api/files/file-12345
~~~~

**Knowing a file ID** must never grant read access. Servers must verify identity, tenant, case, purpose, state, and authorized viewer.

Mandatory tests include:

- User B guesses User A's file ID.
- Tenant C obtains Tenant A's preview image URL.
- Former or reassigned staff member accesses an old link.
- Uploader deletes account yet legacy URL stays readable.
- Preview/download API called before scan completes.
- OCR service account attempts reading an out-of-scope bucket.

### 10.4. Never Serve Files via Public URLs

Download paths require authorization checks and appropriate channel protection. If using signed URLs:

- Issue only to authorized actors for **the exact object, action, and scope**.
- Set tight expiration; limit leaks via logs, referrers, caches, or chat.
- Support revocation/restriction when permissions change.
- Prevent bucket listing or accessing sibling objects via path manipulation.
- Protect thumbnails, OCR text, and previews at no lower security tier.

Signed URLs **are not self-sufficient access policies**. Anyone holding an active URL can use it per design, so scrutinize issuance and token leakage.

## 11. Direct-to-Object-Storage and Chunked Uploads

Large-scale apps often use **pre-signed upload URLs** or multipart/resumable uploads. Review both application and storage layers.

### 11.1. Illustrative Flow

~~~~mermaid
sequenceDiagram
    participant U as User
    participant API as App API
    participant S as Private Upload Storage
    participant W as Validation / Scan Worker
    participant P as Purpose-Scoped Storage
    U->>API: Request upload session for case & purpose
    API->>API: Verify authz, file types, quota, state
    API-->>U: Scoped, short-lived token/URL
    U->>S: Upload file to quarantine zone
    S-->>API: Object event / upload reference
    API->>W: Verify size, type, structure, and scan
    W-->>API: Inspection result tied to upload ID
    API->>API: Evaluate scope and current state
    API->>P: Promote accepted copy scoped by purpose
    API-->>U: Intake/acceptance status
~~~~

This is a **logical diagram**; object events can arrive asynchronously, duplicated, or out of order. Post-upload file accessibility must be approved by the server independently of storage receiving bytes.

### 11.2. Commonly Forgotten Details

- Bind upload tokens to **user/tenant/case/purpose**, issued object key/prefix, allowed action, and expiry.
- Post-upload, **re-inspect the actual object**; never trust client promises on Content-Type or size.
- Prevent users from picking arbitrary object keys to overwrite others' files.
- Clean up **abandoned multipart parts** and expired temp objects.
- Retries/resumes must never bypass scans or publish unverified copies.
- If permissions or purposes change mid-upload, re-check before using the file.
- Authenticate storage callbacks/events, correlate to upload IDs, and guard against replays.
- Buckets private by default; staging is never long-term user storage.

### 11.3. Race Condition: File Uploaded Before Approval

Suppose a preview service listens to **ObjectCreated** and creates a link before the scan worker finishes. Users or staff might access **an unverified file**.

Mitigations:

1. Object creation events only mark **UPLOADED_QUARANTINED**.
2. Scan/classification workers attach outcomes to object checksum/version.
3. Decision service transitions state per approved conditions.
4. Downstream consumers subscribe solely to **FILE_ACCEPTED_FOR_PURPOSE** from trusted emitters.
5. Download/preview APIs re-verify state and permissions at access time.

Renaming events is insufficient; test that consumers **genuinely cannot access files prior to approval**.

## 12. Previews, OCR, Search Indexes, and Derived Data

One upload can spawn **many new data artifacts**. OCR and AI in particular turn static documents into searchable, joinable datasets.

### 12.1. Derivative Matrix

| Derivative Artifact | Generated From | Distinct Risk |
| --- | --- | --- |
| Thumbnail | Image/PDF | Exposes sensitive imagery in caches/CDNs |
| PDF/HTML preview | Office doc or image | Hidden content, unsafe links or scripts |
| OCR text | Image or scanned PDF | Previously unsearchable content becomes full-text searchable |
| Transcript | Audio/video | Exposes bystanders' speech, extra metadata |
| Search index | Text/OCR/metadata | Cross-access, retention mismatch with original file |
| Embeddings/vectors | File content | Can link profiles or leak info via queries |
| Classification labels | DLP or AI | Attaches sensitive/inaccurate labels to individuals |
| Reports/exports | Originals or extracted data | Proliferates copies and out-of-scope sharing |

### 12.2. Do Not Auto-Enable OCR for Every File

If staff only need to verify **the first page showing grades**, running OCR on all five pages or generating vector embeddings exceeds necessity.

Decide:

- Which parts undergo OCR, and for which purpose?
- Must full extracted text persist after extracting needed fields?
- Are raw copies/metadata lingering in caches, logs, vector stores, or vendors?
- Is global content search across individuals needed, or only reading inside individual cases?
- When data is rectified/erased, which derivatives update or stop being used?

### 12.3. Rendering Untrusted Files

Preview services parse strange files, macros, scripts, or external links. Use isolated renderers, controlled output formats, resource limits, and strict browser policies.

Never render user-supplied HTML/SVG or executable content in the app's trusted origin. For file downloads, evaluate **Content-Type, Content-Disposition, CSP policies, download behavior**, and actual serving formats.

**Safe rendering** supports privacy, yet script-safe rendering alone does not prove the file was processed within its proper purpose.

### 12.4. Derivative Permissions Must Never Be Broader Than Source Purpose

If case reviewers may view a PDF, that does not justify dumping all OCR text into a shared search index accessible to all employees.

Design principle:

> Derivatives must inherit defined **source linkage, purpose, access controls, retention, and rights behaviors**, not merely a foreign key to the original file.

## 13. File Uploads and Service Providers

Pipeline steps can transfer data to:

- Object storage and CDNs.
- Malware scanning, DLP, or content disarm services.
- OCR, speech-to-text, document converters.
- AI/LLMs for classification or extraction.
- Email, support, ticketing services.
- Search tools, analytics, or cloud logging.

### 13.1. Questions Before Sending Files to Vendors

1. Which vendor receives original contents, extracted data, or metadata only?
2. What processing roles, purposes, and legal regimes apply?
3. Where is data transferred/stored; are subprocessors used?
4. Does the vendor keep files for training, diagnostics, or service improvement?
5. Can fields be restricted or only required pages/sections sent?
6. When senders rectify or request erasure, how does the recipient coordinate?
7. Are rules defined for failed files, temp logs, caches, and retention?
8. Is there a mechanism to verify sending, receipt, execution, or refusal?

Never send files to an AI API merely because it extracts fields well. **Technical accuracy does not replace data processing conditions.**

### 13.2. Do Not Conflate Recipient Statuses

| Status | Meaning |
| --- | --- |
| **Submitted** | Organization sent a request to the vendor |
| **Accepted/acknowledged** | Vendor received the request/task |
| **Processing/completed claimed** | Vendor reports completion per protocol |
| **Verified per agreed method** | Outcome reconciled via approved method and bounds |

For deletion or end of purpose, never conclude "all copies deleted" merely because an API returned HTTP 200 or a vendor confirmed receipt.

## 14. User Notices and UX During Upload

### 14.1. What Must the Uploader Know?

Right at the upload point, contextual info can answer:

- **Why** is the file needed, and which exact parts?
- Which file types and formats are permitted?
- Can unrelated data be masked or excluded?
- For **what purpose** is it stored/used; does OCR/AI or human review occur?
- Which service providers or teams see it when disclosure is required?
- What retention period/criteria apply?
- If uploaded by mistake, needing correction, withdrawal, or rights requests, which channel applies?

Detailed notices can link to vetted full disclosures. Do not cram everything into a huge dialog, yet never hide crucial facts behind hard-to-find links.

### 14.2. Better Notice Examples

**Vague:**

> "Upload document. By uploading, you agree we may use the document for all necessary purposes."

**Clearer draft, requiring reconciliation with the live system:**

> "Submit the page showing academic results to assess tuition support eligibility. Where compatible with dossier rules, mask unrelated addresses, ID numbers, and others' info. Documents are handled by authorized reviewers for the stated purpose. See data processing details for recipients, retention, and how to submit requests."

Do not use that phrasing if the business **requires** intact originals or currently sends files to an undisclosed recipient.

### 14.3. Notices When Out-of-Scope Data Is Detected

Help users self-correct:

> "We could not verify that the file contains only content needed for your dossier. Please check pages, hidden info, or others' data and re-upload a suitable copy. If you must keep the document intact as evidence, use the published support channel."

Never expose detected sensitive details over **emails, snackbars, analytics events, or error messages**. Never return strings like "we detected illness X and ID number Y" over unverified channels.

### 14.4. Accessibility and Alternatives

Users may not know how to strip EXIF, split PDF pages, or redact files. Design should:

- Give plain-language instructions with synthetic examples.
- Support mobile, keyboards, and assistive technologies.
- Offer alternative submission workflows when user devices lack tools.
- Avoid auto-rejecting applications solely over format limits without reasonable workarounds.
- Never force users to email sensitive documents over insecure channels when upload fails.

## 15. Retention, Deletion, Replacement, and Individual Rights

### 15.1. Files Live Beyond the Upload Table

~~~~mermaid
flowchart LR
    F[Original Uploaded File] --> Q[(Staging/Quarantine)]
    F --> O[(Object Storage)]
    O --> T[(Thumbnails/Previews)]
    O --> X[(OCR/Transcripts)]
    X --> I[(Search/Vector Index)]
    O --> C[(Cache/CDN)]
    O --> B[(Backups/Snapshots)]
    O --> V[Vendor/Processor]
    X --> R[(Reports/Exports)]
    Q --> E[Lifecycle + Rights Orchestration]
    O --> E
    T --> E
    X --> E
    I --> E
    C --> E
    B --> E
    V --> E
    R --> E
~~~~

The diagram maps places **to inventory when present**. Not every system creates all artifacts, nor does every erasure request erase every copy identically overnight; assess applicable conditions and exceptions.

### 15.2. Retention by State and Artifact

| Data Type | Retention Questions |
| --- | --- |
| Incomplete uploads | How long before purging abandoned staging/multipart parts? |
| Rejected files | Is minimal evidence needed? Can raw file bytes purge sooner? |
| Files under review | Until which milestone are they needed for stated purpose? |
| Completed files | Is there a valid obligation or reason to retain further? |
| Previews/OCR/indexes | Any valid reason to persist after original purpose ends? |
| Exports/backups | Who manages lifecycle, read access, and restore controls? |
| Copies at vendors | Retention limits, verification methods, revocation boundaries? |
| Logs and audit records | Which minimal fields satisfy accountability without building a second PII store? |

Each category needs **vetted purpose, duration/criteria, owner, and enforcement checks**. Never pick one single day count across all file artifacts.

### 15.3. Data Subject Requests

A file can involve:

- **Access:** provide scoped info/copies via secure channels; protect others' data.
- **Rectification:** replace faulty files or fix extracted info, syncing relevant derivatives where needed.
- **Erasure:** assess conditions and exceptions; delete or restrict in-scope copies and coordinate recipients.
- **Restriction/objection:** control usage per purpose when rights apply.
- **Consent withdrawal:** for genuinely consent-based activities, update processing per conditions.
- **Data portability:** where applicable, handle appropriate scope/format/channel.

**Never assert everyone holds every right in every situation.** Law, data types, processing relationships, and exceptions govern specific requests.

### 15.4. Replacing with a New File

A learner uploading a "revised transcript" must not leave the old file randomly picked as the record of truth:

- Which version and source state are authoritative?
- Must old versions remain for valid audit/record reasons? If so, who can view them?
- Which OCR, caches, previews, and analytics records must update?
- If consumers process an old upload event after a new one, how are overwrites prevented?
- Does the UI accurately show whether the new file was accepted or merely queued in quarantine?

### 15.5. Preventing Data Resurrection

When a file is deleted or replaced, a retry job may recreate thumbnails or OCR text from an old copy. Backup restores can revive objects in active serving buckets.

Mechanisms can include:

1. Centrally managed file versions, rights states, and purposes.
2. Downstream consumers verify version and valid state before processing.
3. Tombstones or revocation states for retired copies.
4. Reconciliation after retries, migrations, and restores.
5. Blocking old download/index access before derivatives finish policy cleanup.

You do not need to keep entire deleted contents forever just to prevent resurrection. Minimal state markers still require basis, tight permissions, and lifecycles.

## 16. Audits and Logs That Do Not Leak Files Twice

Accountability **does not mean** writing file contents, thumbnails, or OCR text into logs.

### 16.1. Illustrative Minimal Audit Record

~~~~json
{
  "event": "upload_file_accepted_for_purpose",
  "upload_ref": "upload-demo-019",
  "case_ref": "case-demo-042",
  "tenant_ref": "tenant-demo-01",
  "purpose_id": "scholarship_eligibility_document_review",
  "file_policy_version": "v2-draft",
  "scan_status": "passed_required_checks",
  "decision": "accepted",
  "recorded_at": "2026-11-30T09:00:00+07:00"
}
~~~~

This is **synthetic illustrative data**, not real data. Reference codes can still link to learners, so never treat them as anonymous by default.

### 16.2. Fields to Restrict

Avoid logging by default:

- Full names inside original filenames or paths.
- ID numbers, addresses, health details inside DLP error logs.
- Full OCR text, base64 files, or preview images.
- Active pre-signed URLs/tokens.
- Raw multipart bodies or whole-file debug payloads.

Incident reports or support tickets need **access controls and lifecycles** for the evidence itself. Never paste sensitive items into general chat/analytics just to speed debugging.

### 16.3. Audit Facts Useful for Rights Execution

You may need to verify:

- Who started the session, for which case and purpose.
- When the file was received, checked, accepted, or rejected.
- Which services generated derivatives and which recipients received them.
- Who downloaded/viewed originals or previews within necessary scope.
- Status of rectification/erasure requests and reconciliation outcomes.
- Failed, pending, or validly retained exception copies.

Audits must suffice for accountability without **turning into an unbounded repository of all uploaded contents**.

## 17. Upload Policy and Metadata Templates

A specification helps product, privacy, security, and engineering align on **what is permitted, prohibited, and how to verify**.

### 17.1. YAML Template

~~~~yaml
upload_policy:
  id: UPLOAD-PRIVACY-DEMO-009
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  feature: scholarship_evidence_upload
  purpose_id: scholarship_eligibility_document_review
  expected_data:
    - academic_results_required_for_review
  unrelated_data_guidance:
    - government_identifier_if_not_required
    - unrelated_contact_details
    - third_party_information_not_needed
    - health_information_not_required_for_purpose
  allowed_file_types:
    - application/pdf
    - image/jpeg
    - image/png
  constraints:
    max_bytes: pending_product_security_review
    max_pages: pending_approved_rule
    max_files_per_case: pending_approved_rule
  upload_pipeline:
    initial_visibility: private_quarantine
    verify_user_case_and_tenant: required
    server_side_content_validation: required
    malware_scan: required_by_reviewed_policy
    pii_scope_classification: review_required
    unscannable_file_action: hold_or_reject_under_policy
    allowed_consumer_event: file_accepted_for_purpose
  derived_outputs:
    preview: if_needed_and_reviewed
    ocr: pending_necessity_assessment
    ai_training: prohibited_without_separate_review
  access:
    original: restricted_case_reviewers_if_necessary
    preview: purpose_scoped_viewers
    cross_tenant_access: prohibited
  lifecycle:
    staging_retention: pending_approved_schedule
    original_retention: pending_approved_schedule
    derivatives_retention: pending_approved_schedule
    deletion_and_restore_validation: required
  recipients:
    external_processing: pending_vendor_review
  approvals:
    product: pending
    privacy: pending
    security: pending
    operations: pending
  release_decision: NO_GO_WITH_REAL_DATA_UNTIL_REVIEWED
~~~~

This is an **ineffective educational sample**. Pending fields require formal review, not default statutory limits. Configs state principles and **cannot go straight to production** without implementation verification.

### 17.2. Illustrative File Metadata Record

~~~~json
{
  "upload_ref": "up-demo-101",
  "case_ref": "case-demo-042",
  "tenant_ref": "tenant-demo-01",
  "purpose_id": "scholarship_eligibility_document_review",
  "object_ref": "opaque-storage-object-ref",
  "file_type_verified": "application/pdf",
  "classification": "reviewed_for_approved_scope",
  "processing_state": "accepted_for_purpose",
  "original_access_policy_ref": "restricted-reviewer-policy",
  "derived_objects": [
    {"ref": "preview-demo-101", "kind": "preview", "status": "active"}
  ],
  "retention_rule_ref": "approved-rule-to-be-linked",
  "rights_status": "not_under_active_request"
}
~~~~

Never let clients supply permission-deciding fields like **tenant_ref**, **approved purpose**, **approved classification**, or **processing_state** and trust them. Authoritative components must set or verify them.

## 18. Upload Pipeline Pseudocode Preventing Pre-Approval Processing

### 18.1. Python Illustration

~~~~python
def begin_upload(user, case_ref, purpose_id, declared_file):
    # Pseudocode only; all objects/functions are abstract interfaces.
    case = trusted_case_store.load(case_ref)
    assert_user_can_upload_for_case(user, case, purpose_id)

    policy = approved_policy_store.for_purpose(purpose_id)
    assert_declared_type_within_allowed_set(declared_file, policy)

    upload = uploads.create_session(
        owner_ref=user.reference,
        tenant_ref=case.tenant_ref,
        case_ref=case.reference,
        purpose_id=purpose_id,
        state="INITIATED",
        private_quarantine_object_key=random_object_key(),
    )
    return limited_upload_capability(upload, policy)


def process_uploaded_object(upload_ref, trusted_storage_event):
    upload = uploads.load(upload_ref)
    assert_storage_event_matches_session(upload, trusted_storage_event)

    # Events can arrive duplicate or late; check version/state.
    if upload.state in ("REJECTED", "PURGED", "REVOKED"):
        return "NO_PROCESSING_ALLOWED"

    uploads.mark_quarantined(upload_ref)
    object_ref = upload.private_quarantine_object_key

    validation = safe_file_validator.inspect(
        object_ref,
        type_policy=approved_policy_store.for_purpose(upload.purpose_id),
        resource_budget=controlled_resource_limits(),
    )

    if not validation.can_be_scanned:
        uploads.hold_for_review_or_reject(upload_ref, validation.reason)
        return "NOT_ACCEPTED"

    security_result = isolated_security_scanner.scan(object_ref)
    if security_result.status != "PASSED_REQUIRED_CHECKS":
        uploads.hold_for_review_or_reject(upload_ref, security_result.reason)
        return "NOT_ACCEPTED"

    data_scope_result = purpose_data_reviewer.evaluate(
        upload.purpose_id, object_ref, validation.metadata_summary
    )
    if data_scope_result.status != "APPROVED_FOR_PURPOSE":
        uploads.hold_for_scope_review(upload_ref)
        return "NOT_ACCEPTED"

    # Re-verify permissions/purpose state right before promotion.
    assert_upload_still_authorized_and_current(upload)
    accepted = trusted_storage.promote_private_object(
        object_ref,
        target_scope=upload.purpose_id,
        tenant_ref=upload.tenant_ref,
    )
    uploads.mark_accepted_after_commit(upload_ref, accepted.version)
    events.publish_file_accepted_for_purpose(upload_ref, accepted.version)
    return "ACCEPTED_FOR_PURPOSE"
~~~~

**Note:** this is **pseudocode**, not a complete upload library. Production systems need concurrency handling, large-file streaming, timeouts, async errors, service-account authz, DLP false positive/negative handling, sandboxing, scanner controls, event replay handling, transaction semantics, and lifecycle governance. Never copy directly into production.

### 18.2. Why Check Authorization Twice?

A user may be authorized **when creating the upload session**, yet permissions or case state can change **during upload/scanning**.

For example, the case closed or the user withdrew a request while the file sat in quarantine. Services must **re-verify active state before releasing to downstream**.

### 18.3. Do Not Treat Checksums as Proof of Safety or Anonymity

Checksums/hashes verify byte integrity across steps. They **do not prove** content is safe, contains only permitted data, or lacks personal info. Tied to accounts and cases, checksums themselves can become personal-linkable data requiring governance.

## 19. Test Matrix: From Intake to Derivative Erasure

E2E plans need fixtures where every test **knows what content is inside the file, where it goes, and what matches vetted scope**.

### 19.1. Test Fixtures

- **Learner A:** tuition support case, valid 2-page PDF per test assumptions.
- **Learner B:** same tenant, unrelated to Case A.
- **Learner C:** different tenant, testing isolation.
- **File F1:** transcript with extra unrelated pages and author metadata; synthetic content.
- **File F2:** photo with fake GPS EXIF and unrelated background info.
- **File F3:** DOCX with comments/tracked changes, synthetic labels.
- **File F4:** XLSX with hidden sheet and multi-person data columns.
- **File F5:** PDF with text layer hidden behind overlay to test redaction.
- **File F6:** ZIP with nested contents and malformed structures.
- **File F7:** encrypted or unparseable test file.
- **File F8:** valid upload replaced by a newer version while an old retry event sits queued.
- **Vendor sandbox:** returns success, timeout, or delayed callbacks.

Keep real learner data or real medical records out of fixtures unless approved with valid reasons and conditions. Synthetic contents must **be verified present before testing** to avoid false PASSes from empty fixtures.

### 19.2. Scenario Matrix

| ID | Test | Expectation |
| --- | --- | --- |
| UP-01 | User A creates upload session for Case A | Scoped tenant/case/purpose; URL or token tightly bounded |
| UP-02 | B tries uploading into Case A | Rejected, no valid object created |
| UP-03 | C guesses A's object/file ID | Cannot read/write A's file or preview |
| UP-04 | Client declares PDF but sends another type | Server detects, does not trust extension/MIME |
| UP-05 | File exceeds configured limits | Rejected/handled per policy without leaking contents |
| UP-06 | Nested ZIP or dangerous paths | Extraction limits hold, no sandbox escape or overwrites |
| UP-07 | Encrypted unscannable file | Held/rejected per policy, never assumed clean |
| UP-08 | Scanner timeout or crash | Not ACCEPTED; enters error/pending state with owner |
| UP-09 | Scan flags unsafe file | Quarantined, never sent downstream |
| UP-10 | PDF has out-of-scope pages | Classified/prompted to fix or reviewed per policy, never blindly full-indexed |
| UP-11 | Image has fake EXIF/GPS | Detected/stripped per approved rules; verify previews too |
| UP-12 | DOCX has comments/tracked changes | Hidden content inspected per scope, never exposed outside authz |
| UP-13 | XLSX has hidden sheet | Never accidentally exported/previewed out of scope |
| UP-14 | PDF covered only by overlay | Text extraction catches remaining data; redaction marked failed |
| UP-15 | Unscanned file preview accessed | Rejected prior to acceptance gate |
| UP-16 | Duplicate object event callbacks | Does not emit duplicate unauthorized acceptances |
| UP-17 | Case closes mid-upload processing | Permissions/state re-checked before using file |
| UP-18 | Client forces object key colliding with B's file | Never overwrites or accesses B's file |
| UP-19 | Abandoned resumable upload | Staging/parts tracked and purged per policy |
| UP-20 | OCR service reads only accepted files | Cannot access quarantine or out-of-scope files |
| UP-21 | OCR text generated | Carries purpose/ACL/retention; never auto-pushed to global index |
| UP-22 | B tries downloading A's OCR text | Rejected like original file, no security downgrade |
| UP-23 | Filename holds PII and special chars | Kept out of URLs/logs and safely rendered |
| UP-24 | Expired/revoked signed URL | Access blocked per designed mechanism |
| UP-25 | Learner replaces file version | Consumers never treat old version as current |
| UP-26 | Learner requests correcting extracted info | Authoritative source and derivatives reviewed/updated |
| UP-27 | Learner requests valid-scope erasure | File, previews, OCR, indexes, and recipients reconciled |
| UP-28 | Vendor times out during deletion | Never falsely marked vendor-done; retries/escalates |
| UP-29 | Old event replayed post-delete/replace | Never resurrects data against current state |
| UP-30 | Backup restore in sandbox | Never republishes/reprocesses old files against rules |
| UP-31 | User submits third-party documents | Does not auto-open broad processing; evaluates scope & route |
| UP-32 | Parser error log hits sensitive snippet | Test catches and blocks excess PII logging |
| UP-33 | Text properly redacted yet metadata remains | Test detects; controls metadata too when needed |
| UP-34 | File rejected in quarantine | Not kept forever; has retention/purge policy |
| UP-35 | Download Content-Type and headers | Never executes untrusted content in app origin |
| UP-36 | Switching vendor/OCR/AI | Triggers purpose, data, recipient, and condition reviews |

This is an **illustrative matrix**. Pick scenarios matching your real formats and purposes; no need to support ZIP, Office, or video if the product excludes them. Never mark E2E passed simply because all APIs returned 200.

## 20. BDD: Authorization and Quarantine Scenarios

### 20.1. Never Publish Unverified Files

~~~~gherkin
Feature: Control uploaded files before use

  Scenario: New file is only in quarantine
    Given learner A is authorized to submit docs for case A
    And a test object was written to private quarantine
    And mandatory checks are still pending
    When a viewer tries accessing the file's preview or download
    Then the system does not serve file contents
    And emits no acceptance event to business consumers
    And case status reflects intake is incomplete

  Scenario: Scanner timeout
    Given a test file belongs to a valid upload session
    When the security scanner fails to respond within retry limits
    Then the file does not transition to accepted
    And the task is tracked for retry or policy handling
    And the user is not told the file was approved
~~~~

### 20.2. Prevent Cross-Tenant Access

~~~~gherkin
Feature: Privacy for original files and derivatives

  Scenario: Another tenant knows a file reference
    Given A belongs to tenant T1 and has a validly accepted file F
    And B belongs to tenant T2 with no permissions on A's case
    When B requests downloading file F or OCR text derived from F
    Then the API must deny access
    And storage and preview also withhold contents
    And error responses leak no sensitive metadata about A
~~~~

### 20.3. Erasure Must Not Be Reversed by Stale Events

~~~~gherkin
Feature: File and derivative lifecycle

  Scenario: Old file is not reused after valid deletion
    Given synthetic file F exists in object storage, thumbnails, and OCR index
    And a stale preview-generation event sits in the queue
    When an approved-scope erasure request for F completes
    And the stale event is replayed
    Then the old version is not restored to usable status
    And in-scope copies are reconciled per policy
    And any retention exceptions remain bounded to their basis
~~~~

**BDD describes behavior requiring verification.** Real systems must implement vetted fixtures, permissions, reconciliation, and legal conditions for the steps above.

## 21. Case Study: Transcript Dossier on an Online Learning Platform

### 21.1. Business Context

A platform lets learners submit proof of completed courses to apply for a tuition grant.

Initially Product proposed:

- Allow uploading PDFs, images, Word, Excel, and ZIPs.
- Allow "unlimited files."
- Store all files in a shared bucket.
- Send all files to an external OCR service.
- Give support and instructors the same access link.
- Keep files forever for program-improvement analytics.

Not every idea is needed for **verifying learning outcomes**. Examine each scope.

### 21.2. Purpose Review Record

| Question | Discussion Outcome |
| --- | --- |
| What content is needed? | Page/fields showing courses, results, and authentication factors when needed |
| Is the entire personal dossier needed? | No reason found; prefer bounding scope |
| Is full-document OCR needed? | Only if business-vetted and properly controlled |
| Is ZIP needed? | No clear need here; consider disallowing |
| Does marketing need file access? | Outside tuition-review purpose |
| Keep full files to train AI? | Different purpose; must assess separately, never reuse by default |
| Who could be affected? | Submitter, others named in files, people inferred from contents |
| When does it end? | Per vetted dossier milestones and obligations, with exceptions when needed |

### 21.3. Improved Design

**Step 1 — Reduce collection demands:** accept only fitting proof docs; let users mask or send only needed pages if verification validity holds.

**Step 2 — Contextual notice:** explain grant review purpose, needed content, permitted viewers, automated processing if any, lifecycle, and rights channels under applicable conditions.

**Step 3 — Quarantine intake:** private files and sessions bound to tenant/case/purpose; block immediate reviewer downloads.

**Step 4 — Inspection:** verify actual content type, size/pages, structure; run security scans and scope reviews per policy.

**Step 5 — Use lower-data copies:** if splitting pages or generating previews, create copies with explicit purpose, permissions, and retention; never auto-index or pipe to analytics.

**Step 6 — Least privilege:** only assigned case reviewers view appropriate copies, support views per ticket, no public links.

**Step 7 — Lifecycle:** govern originals, previews, OCR, staging, retries, logs, and vendors; reconcile on edits/deletions.

**Step 8 — Test failures and monitor:** scan timeouts, unreadable files, unauthorized access, replaced versions, stale events, delayed vendor replies, restores.

### 21.4. Findings During Testing

During synthetic E2E testing, the team found:

| Finding | Verified Reality | Remediation |
| --- | --- | --- |
| **F-01 — Out-of-scope pages** | PDF had extra unneeded pages; OCR indexed full text | Limit/extract needed parts or route to controlled review |
| **F-02 — Preview leaked metadata** | Original filename with full name sat in thumbnail URL | Use random object keys; audit logs and URLs |
| **F-03 — Exposed pre-scan** | Previews generated upon object creation | Generate only after scoped acceptance state |
| **F-04 — Cross-tenant** | File ID opened using another tenant's token | Fix server-side authorization across all endpoints |
| **F-05 — Incomplete deletion** | Original deleted yet OCR index persisted | Orchestration and derivative reconciliation |
| **F-06 — Unvetted vendor** | OCR sandbox received entire file instead of needed excerpt | Minimize data, review contract and purpose |

### 21.5. Release Decision

With **F-03 and F-04 unresolved**, do not enable uploads for real learner data: data can leak beyond permissions. Within scope, continue testing in synthetic sandboxes and refine architecture.

Conditions to verify before releasing the relevant slice:

1. Upload/preview enforces quarantine vs. accepted states.
2. Permissions across files, previews, and OCR text pass cross-user/tenant negative tests.
3. Clear policies exist for file types, excess data, unreadable files, and metadata.
4. OCR/vendor flows have vetted scope and forbid unauthorized reuse.
5. Retention, edits/deletions, and replays tested within scope.
6. Notices and instructions promise nothing the system lacks.
7. Required legal/business conditions assessed in context.

**GO/NO-GO is a scoped, authorized decision.** Never use a textbook case study to declare a real project cleared for processing.

## 22. Common Misconceptions

**"User uploaded it themselves, so all contents are fair game."**  
No. Purpose, processing conditions, third-party data, and related duties still apply.

**"Virus scan passed, so the file is privacy-safe."**  
No. Malware scans do not thoroughly verify excess personal data or purpose compliance.

**"Dropped email from database so file is anonymous."**  
No. Files, filenames, linked IDs, text, faces, and derivatives can still identify learners.

**"I don't see sensitive info in the preview so it's not there."**  
No. Metadata, hidden sheets, comments, revisions, attachments, and OCR text may remain.

**"Covering with a black rectangle deleted the data."**  
Not necessarily. Overlays do not guarantee text, layers, or metadata were stripped.

**"DLP always catches all personal data."**  
No. Expect false negatives, false positives, parser, language, and context limits.

**"Upload succeeded means file is approved."**  
No. Objects may sit in quarantine or awaiting scan/review.

**"Signed URLs are completely safe and fine to log."**  
No. URLs grant temporary access to anyone holding them; limit propagation and bound expiry/scope.

**"Just delete the original object."**  
Insufficient if thumbnails, OCR text, indexes, caches, temp files, or vendor copies remain.

**"Rejected files can stay forever for analytics."**  
No. Rejected files still carry personal data requiring purpose, access control, retention, and destruction.

**"We don't send files to third parties because OCR runs in the cloud."**  
Verify actual roles and flows; cloud/vendor services can constitute processors/recipients depending on context.

**"Delete API returned HTTP 200 so all copies are gone."**  
No. Reconcile states and evidence, including any valid separate retention mechanisms.

**"File upload is just UI—no need to update the privacy notice."**  
New content, OCR, recipients, purposes, and lifecycles can alter disclosures owed to individuals.

## 23. Practical Exercise

An education platform deploys **"Upload Proof of Academic Results"** stating:

> "We require a PDF or image to verify results. Files are secured and automatically deleted when no longer needed."

Technical system:

1. Senders pick PDF, JPG, DOCX, XLSX, or ZIP with no page-limit guidance.
2. API saves objects `public-read` for 10 minutes so users see previews.
3. Object keys combine email and original filename.
4. External OCR service receives the entire file.
5. If malware scanner times out, system still marks file READY.
6. OCR text gets indexed into the content team's shared search tool.
7. A PDF contains others' info in attachments; an XLSX has hidden sheets.
8. Learner updates dossier with a new upload, yet a retry worker processes the old file afterward.
9. "Delete document" button deletes only the original object; thumbnails, OCR, and vendor copies stay unreconciled.
10. Error logs store filenames, pre-signed URLs, and OCR snippets.

### Tasks

1. Identify at least **ten privacy and security risks**, naming affected individuals and harms—not just "non-compliant."
2. Propose ways to **reduce collection demands** before users pick files, including at least one alternative to sending whole dossiers.
3. Draw or describe the **data flow** across upload session, quarantine, scanner, DLP, reviewer, storage, OCR, preview, search, and vendor.
4. Explain why **client-side validation, public-read previews, and email in object keys** are inadequate.
5. Design **file states** and state two invariants ensuring scanner timeouts never admit files into active use.
6. Explain handling **PDF attachments, DOCX comments, XLSX hidden sheets, and EXIF GPS** without claiming 100% detection.
7. Distinguish **UI masking, metadata removal, true redaction, and page splitting**; when might originals need conditional retention?
8. Propose an **access control model** for learners, case reviewers, support, OCR service, analysts, and vendors.
9. Create at least six **E2E negative/failure tests**: cross-tenant, scanner timeout, malformed ZIP, leaked signed URL, out-of-scope OCR index, replay, and derivative deletion.
10. Rewrite the user notice to reflect **exact purpose and limits**, without inventing unverified timelines or permanent deletion promises.
11. Build an **action owner, acceptance criteria, evidence** table separating release-blocking findings from post-scoping tasks.
12. Describe how to control **test data itself** so real dossiers never enter unapproved environments.

<details>
<summary>Reference Hints</summary>

- Risks include public objects, email in object keys, unverified MIME/format, out-of-scope content, fail-open scanner, others' data, OCR/index copies, unvetted vendor processing, metadata, cross-user/tenant access, token-leaking logs, stale replay, incomplete deletion, and archive resource exhaustion.
- Pre-upload should bound needed content, allow page splitting/masking unneeded parts where valid; offer minimal structured verification or trusted-source lookup where allowed.
- Quarantine stays private, download/preview enforces authz and state; object-created events never auto-become file-accepted events.
- Scanner timeouts stay pending/error, never READY. Unscannable encrypted files follow vetted routes.
- PII classifiers are decision aids; hidden sensitive data can evade detection. True redaction strips underlying layers/text and verifies output.
- Originals, previews, OCR, indexes, exports, queues, and vendors require separate purpose, ACL, and retention governance.
- New files use versioning; stale events never override current state.
- Tests use synthetic files with fake metadata/hidden contents to prove detection; include negative and failure cases.
- Given public-read objects and fail-open scanners, **NO-GO for real learner data** is the sound risk-reduction call until fixed and retested, alongside vetting statutory obligations.

</details>

## 24. File Upload Data Control Checklist

### A. Purpose and Minimization

- [ ] Upload purpose defined specifically—avoid "needed for system."
- [ ] Considered **lower-data confirmation forms/fields** instead of uploading whole files.
- [ ] Request only needed doc types and sections; guide senders on handling unrelated info.
- [ ] Appropriate route exists when splitting/redaction isn't possible or originals must serve as evidence.
- [ ] Addressed third-party data, sensitive data, and hidden metadata risks.
- [ ] Point-of-upload notice accurately describes purpose, recipients, processing, lifecycle, and rights within applicable scope.

### B. Intake and Verification

- [ ] Upload sessions bind **user, tenant, case, purpose, version, and permissions**.
- [ ] Server verifies actual file type, structure, size, and resource budgets.
- [ ] Files remain in **private quarantine** until mandatory checks succeed.
- [ ] Malware/format scanning and PII/scope review clearly separated with controlled scanning environments.
- [ ] Timeouts, parser failures, encrypted files, and suspicious contents handled **fail-safe**.
- [ ] Filenames/object keys, storage events, tokens, and pre-signed URLs cannot bypass authorization.
- [ ] Resumable/multipart uploads and abandoned staging files have clear lifecycles.

### C. Content and Derivatives

- [ ] Audited EXIF/metadata, PDF layers/attachments, Office comments, hidden sheets, and archives where relevant.
- [ ] If redacting, verified removed content is **no longer retrievable in shared copies** via approved methods.
- [ ] Originals retained only with valid purpose/basis and matching tight permissions.
- [ ] Previews/thumbnails/OCR/transcripts/indexes/embeddings have **purpose, owner, permissions, and retention**.
- [ ] OCR/AI do not blindly process entire files beyond vetted need and conditions.
- [ ] Scanners, DLP, OCR, and vendors prohibited from unauthorized data retention/reuse.

### D. Authorization and Data Protection

- [ ] Permissions enforced across APIs, storage, downloads, previews, search, and exports.
- [ ] Negative tests cover **cross-user/cross-tenant**, stale links, expired tokens, and revoked rights.
- [ ] Keep PII, sensitive paths/filenames, pre-signed URLs, and OCR payloads out of wide-access logs.
- [ ] Recipients and subprocessors inventoried, vetted for conditions and rights support.
- [ ] Rejected or incomplete files **never retained indefinitely**.

### E. Lifecycle and Release Gate

- [ ] Retention/criteria set for originals, staging, derivatives, queues, exports, vendors, and backups.
- [ ] Workflows handle file replacement, rectification, and scoped erasure/restriction with exceptions.
- [ ] Replays/restores never resurrect obsolete files against active states.
- [ ] Outcomes reconciled; never mark "complete" until vendors/downstream confirm within scope.
- [ ] Test fixtures use synthetic data containing fake hidden contents and failure cases.
- [ ] Critical findings have **owners, remediation evidence, retests, and authorized release sign-off**.
- [ ] Changing file types, OCR/AI, SDKs, vendors, purposes, access, or retention **triggers re-evaluation**.

## 25. Key Terms to Remember

| Term | Meaning |
| --- | --- |
| **File upload** | Receiving a file potentially holding personal data and diverse unstructured content |
| **Data minimization** | Collecting, using, copying, and retaining data strictly as needed/appropriate for purpose |
| **Metadata/EXIF** | Descriptive file/image info: device, author, timestamp, location, or other fields |
| **Hidden content** | Data unseen immediately in UI: comments, layers, hidden sheets, attachments |
| **Quarantine/staging** | Restricted temporary storage prior to file usage clearance |
| **File validation** | Verifying file type, structure, size, and technical constraints |
| **Malware scanning** | Checking for harmful/executable indicators; does not fully check privacy scope |
| **DLP/PII classification** | Detecting/classifying potentially sensitive or out-of-scope data, with error margins |
| **Redaction** | Permanently stripping sensitive content from usable/shared copies; distinct from UI hiding |
| **OCR** | Extracting text from images/scans, creating searchable personal data |
| **Preview/thumbnail** | Display copy derived from a file, also requiring access and lifecycle governance |
| **Object storage** | Object-based file store; bucket/ACL and keys are critical protection boundaries |
| **Pre-signed URL** | Scoped capability URL by design; still risks exposure or scope misuse |
| **Multipart/resumable upload** | Splitting or resuming uploads across chunks; can leave orphan temp parts |
| **BOLA/IDOR** | Object-level authorization flaw letting users access others' resources lacking checks |
| **Purpose-scoped access** | Access bounded by purpose, role, case, and tenant |
| **Derived data** | Artifacts created from files: previews, OCR text, labels, indexes, transcripts, embeddings |
| **Retention/deletion** | Retention criteria and end-of-processing rules under applicable conditions |
| **Data resurrection** | Old data reappearing via retries, queues, caches, or backup restores |
| **DSAR** | Data subject rights request under applicable law |
| **Privacy by Design** | Embedding privacy safeguards from data selection and architecture through end of lifecycle |

**Remember:** an uploaded file **is not a single form field**. It can contain multiple layers of info, multiple individuals, and spawn numerous copies across scanning, previews, OCR, indexing, sharing, and backups. Privacy control begins by asking **whether the entire file is truly needed**, then protecting **purpose, authorization, verification state, recipients, derivatives, and lifecycle** with verifiable evidence.

### Guiding References

- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — file type verification, malware prevention, and upload controls.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — enforcing object, role, and scoped access controls.
- [OWASP API Security](https://owasp.org/www-project-api-security/) — reference for API risks like broken object-level authorization and resource consumption.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — privacy risk management across collection, use, sharing, and data lifecycles.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — example legal framework on purpose, minimization, transparency, rights, and data protection by design where applicable.

> **Application Note:** this lesson provides technical/process design and testing guidance, **not legal advice** or certification that any system is completely secure. Permitted data types, processing conditions, retention, exceptions, individual rights, original-retention needs, and recipient obligations must be determined from applicable law, contracts, business rules, and real facts. Never use a single scanner, preview image, or sandbox E2E run to claim all files lack sensitive data or that a program is universally compliant.
