# Unstructured data labeling: Labeling unstructured data

A `customer_email` field in a database is relatively straightforward to catalog and attach policies to. Yet when that same email address appears in a support email, screenshot, PDF file, call recording, chat message, or content summarized by an AI model, determining **where the data resides, how sensitive it is, and who may use it** becomes far more complex. This is the challenge of **unstructured data labeling** — assigning verifiable labels to unstructured data and maintaining label effectiveness throughout the lifecycle.

This lesson belongs to the **Unstructured Data** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides designing classification and data minimization policies, from inventory, sensitivity labels, usage purposes, and sharing scope to masking, collection restrictions, retention, data deletion, as well as protecting logs, copies, and test data.

After this lesson, learners will be able to:

- Explain the differences between **content detection**, **level classification**, **metadata labeling**, and **policy enforcement**.
- Design label taxonomies for documents, emails, chats, images, audio, video, and mixed-format content.
- Combine manual labeling, automated rules, and model-assisted classification with mechanisms to handle confidence and errors.
- Determine labels at file, span, region, page, and derived-data levels; manage labels during extraction, sharing, summarization, or search indexing.
- Link labels with purposes, access control, masking, DLP, retention, and deletion requests.
- Test end-to-end to ensure labels are not lost when moving data across APIs, object storage, email, backups, or AI pipelines.

## 1. What is unstructured data?

**Unstructured data** is content not organized primarily under a row-column schema or fixed fields designed for direct querying. Examples include free-form text, documents, emails, images, audio recordings, videos, or mixed content.

"Unstructured" **does not mean completely devoid of structure**. PDFs have pages, emails have subjects/senders/attachments, images have metadata, audio recordings have timestamps, and chats have authors and threads. The difficulty is that **sensitive semantics typically live inside the content**, not merely in filenames or schemas.

| Asset type | Typical content | Where can sensitive data hide? |
|---|---|---|
| Office/PDF documents | Contracts, invoices, reports, HR files | Document body, tables, comments, revisions, metadata, attachments |
| Email | Correspondence, support requests, transaction confirmations | Subject, body, headers, signatures, attachments, quoted threads |
| Chat/tickets | Bug reports, complaints, live exchanges | Free-form messages, excerpts, uploaded files, screenshots |
| Images/scans | Photos of IDs, forms, field scenes | Text inside photos, faces, license plates, location cues, EXIF |
| Audio | Support calls, voice notes | Spoken words, names, account numbers, context, and metadata |
| Video | Meetings, walkthroughs, support recordings | Video frames, shared screens, speech, subtitles |
| Attached source code/logs | Debug files, configs, incident attachments | API keys, passwords, tokens, internal paths, customer data |
| Generated/derived content | Summaries, OCR outputs, transcripts, embeddings, indexes | Information re-extracted, inferred, or traceable back to source data |

Both the document and its metadata need inspection. A file named `report-final.pdf` can hold ID numbers inside its content, while `report-private-customer-name.pdf` already leaks sensitive info right in the filename.

### 1.1. Why is unstructured data hard to control?

There are five critical traits:

1. **Context-dependent semantics.** A string of digits could be an order number, test code, or personal ID number. Pattern detectors cannot decide completely from format alone.
2. **Multiple storage sites and copies.** The same document can exist in email, shared drives, chat, tickets, downloads, and cloud archives.
3. **Continuously changing content.** Users add notes, quotes, attachments, or insert new images; old labels may become invalid.
4. **One document holds multiple sensitivity tiers.** The title may be public, middle paragraphs internal, and an appendix highly restricted.
5. **Multiple formats and hidden layers.** OCR, image layers, hidden sheets, comments, transcripts, thumbnails, caches, and metadata can carry info absent from visual previews.

Therefore, unstructured labeling must combine **content detection + context understanding + policy + traceability**.

## 2. What is a "label" and how does it differ from a "tag"?

A **label** is attached to data or a slice of data to describe governance attributes meaningful for decision-making: classification level, information type, permitted purpose, sharing conditions, or retention state.

A security label might be `CONFIDENTIAL`; a data category label might be `PERSONAL_CONTACT`; a purpose label might be `CUSTOMER_SUPPORT`. **Do not cram every meaning into one single string.**

| Concept | Example | Role |
|---|---|---|
| **Content detection** | Detects a string formatted like an email | Produces a signal: content *may* belong to a sensitive type |
| **Data category** | `PERSONAL_CONTACT`, `FINANCIAL`, `CREDENTIAL` | Describes the nature of the information |
| **Classification level** | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `SECRET` | Guides protection intensity |
| **Processing purpose** | `SUPPORT_TICKET_RESOLUTION` | Bounds what the data may be used for |
| **Handling label** | `NO_EXTERNAL_SHARE`, `MASK_BEFORE_EXPORT` | References supplementary controls |
| **Lifecycle label** | `RETENTION_POLICY_42`, `HOLD_ACTIVE` | Connects retention and deletion policies |
| **Ad hoc tag** | `project-sunrise`, `invoice` | Aids search; does not necessarily carry policy force |

A user-defined "important" tag is not equivalent to an approved governance label. Labels used to **grant/restrict permissions** require provenance, versioning, and change-authority governance.

### 2.1. A label is not a protection mechanism

Writing `classification: SECRET` into metadata does not encrypt a file, block outbound email, or delete copies. Labels have value only if enforcement points—storage, APIs, DLP, sharing systems, search tools, and retention workflows—**read labels from trusted sources and enforce policies**.

Conversely, a system with strong disk encryption yet no labels struggles to know which documents may be exported to vendors or when they must be deleted.

## 3. Designing a multi-dimensional label taxonomy

A viable design can separate at least six dimensions:

| Dimension | Question to answer | Illustrative values |
|---|---|---|
| **Classification level** | If disclosed/altered/lost, how severe is the impact? | `INTERNAL`, `CONFIDENTIAL`, `SECRET` |
| **Data category** | What kind of information does content hold? | `PERSONAL_CONTACT`, `HEALTH_CONTEXT`, `ACCESS_SECRET` |
| **Processing purpose** | Why was it collected/used? | `SUPPORT_CASE_HANDLING` |
| **Sharing restriction** | Who and which channels may receive it? | `INTERNAL_ONLY`, `APPROVED_VENDOR_ONLY` |
| **Lifecycle** | When does purpose end and deletion occur? | Reference to retention rule and start trigger |
| **Source and confidence** | Who/which tool set the label, and is it verified? | `manual_verified`, `auto_pending_review` |

Names and scales are illustrative; each organization must define an **official taxonomy**, default levels for unknown data, approvers, escalation/downgrade rules, and tool mappings.

### 3.1. Classify by impact, not just keywords

Not every text containing the word "password" holds credentials. Conversely, a string with zero keywords can still be an access key. Classification should rely on:

- **Content type:** financial, personal info, security info, trade secrets.
- **Disclosure impact:** effects on users, organization, partners, or system security.
- **Scale and linkability:** a single email differs from an export of hundreds of thousands of records; small records can become sensitive when joined.
- **Purpose, context, recipients:** an email needed for a ticket is not cleared for marketing analytics.
- **Current obligations:** commitments, contracts, and regulations identified by authorized personnel.

A `SECRET` classification label does not equate to a "technical secret": an M&A document may be `SECRET` without holding any token; a token may require special policy even inside a file otherwise labeled `INTERNAL`.

### 3.2. Distinguishing confidence from sensitivity level

A detection system may return `confidence=0.65` that an image holds contact info; that **does not mean the sensitivity label is 65% of `CONFIDENTIAL`**. Classification tiers are policy decisions; confidence reflects detection certainty.

Store separately:

- `proposed_label` — level/type suggested by tooling.
- `confidence` — signal certainty on a defined scale.
- `review_state` — needs verification or approved.
- `final_label` — effective label confirmed by an authorized workflow.

Without sufficient evidence, mark `UNKNOWN` or `PENDING_REVIEW` and apply conservative defaults for high-risk data. **Never default unscannable documents to `PUBLIC`.**

## 4. Choosing labeling granularity: file, region, or derived content?

Not all tools support labels at identical granularity.

| Labeling unit | Example | Pros | Limitations |
|---|---|---|---|
| **Whole asset/file** | `contract-123.pdf` is `CONFIDENTIAL` | Easy to enforce in file stores | May over-restrict non-sensitive sections |
| **Page/slide/section** | Page 7 of PDF holds personal record | Permits sharing filtered portions | Hard to preserve when reordering/copying pages |
| **Paragraph / text span** | Characters 120–143 are an email | Supports precise masking | Offsets shift during OCR or edits |
| **Image region / frame** | Rectangle holding ID number | Enables targeted redaction | OCR/detection accuracy varies |
| **Audio/video timestamp range** | 01:20–01:38 reads contact number | Aids cutting/muting | Words and timestamps can drift |
| **Index fragment/chunk** | Document slice fed to search/RAG | Controls retrieval per slice | Easy to lose source linkage or bleed sensitive context across chunks |

If a file contains a `SECRET` passage and the system **cannot isolate and enforce policies per section**, the asset typically needs protection aligned with the most sensitive content. Once a **verified derived copy with sensitive content removed** is produced, a new label can be evaluated for that derivative.

Never downgrade the source file merely because a preview UI masked a few characters.

### 4.1. Label inheritance and sticky labels

When copying, exporting, converting, OCR'ing, transcribing, or transforming, outputs should record **the source, data slices used, active label, and inherited policies**. Examples:

- PDF → page images: image content can carry the same sensitivity as the source PDF page.
- Image → OCR text: OCR text can hold sensitive data previously locked in pixels.
- Audio → transcript: transcripts require classification, never defaulting to `PUBLIC`.
- Ticket → summary: if a summary retains emails or sensitive situations, protection must remain commensurate.
- File → embeddings/vectors: vectors are not automatically anonymous or non-invertible; retrieval terms and linkability must be assessed.

**Sticky label** refers to labels or obligations traveling with data across transfers and transformations. Propagation must be enforced, tested, and given explicit exceptions; never assume every downstream system understands labels automatically.

## 5. Unstructured data labeling workflow

```mermaid
flowchart TD
    A["Sources: email, files, chat, images, audio, video"] --> B["Register asset, owner, origin, and purpose"]
    B --> C["Controlled format and content detection"]
    C --> D["Safe extraction: text, OCR, transcripts, metadata"]
    D --> E["Detect data categories and sensitive signals"]
    E --> F["Propose label + confidence + provenance"]
    F --> G{"Manual verification needed?"}
    G -- "Yes" --> H["Reviewer checks in protected environment"]
    G -- "No" --> I["Apply auto-decidable policy"]
    H --> J["Approve / edit / escalate / quarantine"]
    I --> K["Record versioned label and source linkage"]
    J --> K
    K --> L["Enforce access, DLP, masking, retention"]
    L --> M["Track copies and re-evaluate on changes"]
```

The workflow in the diagram is a framework. If the organization forbids moving a document type outside a trusted environment, **do not upload documents to external AI/OCR tools just to assign labels**. Extraction and detection must run inside an appropriate zone under approved purpose and processing terms.

### Step 1: Inventory unstructured data sources

Start from actual stores and channels: object storage, file servers, shared drives, emails, tickets, chats, document management platforms, CRM attachments, multimedia stores, and app exports.

Each source requires `source_id`, owner, collection channel, purpose, recipient groups, and retention policy. Copies downloaded to employee workstations or emailed can sit outside the source system; the data map must represent key sharing paths.

### Step 2: Identify format and content layers

Check true MIME/file type, containers, versions, and potential embedded objects. For example:

- PDFs may be text-based, scanned images, or hybrid.
- DOCX/XLSX/PPTX may hold notes, hidden content, revisions, tables, and embedded media.
- ZIPs may hold nested child files; cap nesting depth, size, and safe decompression.
- Emails have quoted history and separate attachments.
- Images have EXIF and text readable only via OCR.
- Videos have subtitles, audio tracks, and time-varying frames.

**Never fully trust user-supplied file extensions.** Extraction pipelines need resource limits, controls for dangerous or encrypted/unreadable files, and quarantine mechanisms rather than silent skipping.

### Step 3: Detect information requiring labels

You can combine:

- **Rule-based:** pattern matching, field names, formatting cues for IDs/tokens, structured blocks inside text.
- **Dictionary/keyword:** internal terminology, project lists, or controlled document tags.
- **Entity detection/ML:** detecting person names, addresses, financial details, contextually sensitive content.
- **OCR/ASR:** extracting text from images and speech from audio to generate further signals.
- **Trusted metadata sources:** owners, business folders, author-set labels, sharing agreements, data maps.
- **Manual review:** low-confidence cases, high-impact cases, or data leaving trust boundaries.

Detection signals **can err**. Product codes can mimic ID numbers; blurry images can miss account numbers; abbreviations, multiple languages, and handwriting degrade detection quality. A model concluding "no sensitive data" is not definitive proof either.

### Step 4: Finalize official labels and record evidence

Documents must carry an appropriate label, review state, rationale, and source. Store partial evidence like `detection_type=CONTACT_EMAIL`, `page=2`, `span_ref=...`; **there is no need to copy raw real emails** into catalogs or audits.

When manual and automated labels conflict, establish clear rules: notify reviewers, assess impact, temporarily keep the higher protection level if needed. Never default to "last write wins" or let arbitrary users self-downgrade.

### Step 5: Integrate with enforcement points

Labels must drive enforcement systems:

- Automated or conditional **access restrictions**, display, and downloads.
- **DLP** checking outbound emails, sharing links, external uploads, or exports.
- **Masking/redaction** before building lower-sensitivity shareable copies.
- **Purpose limitation** restricting recipients and tasks.
- **Retention/deletion** applied per asset type, purpose, and obligations.
- **Audit** recording actions, actors, decisions, and policy versions without duplicating sensitive content.

## 6. Example metadata design for an unstructured file

Scenario: a support ticket holds a PDF containing contact details and a screenshot. The file is needed to resolve the ticket, yet the raw copy should not go to the analytics team.

Illustrative YAML schema example; all IDs, names, and values are synthetic:

```yaml
asset_id: support/ticket-5821/attachment-2
file_type: application/pdf
asset_role: support_attachment
source:
  origin: customer_upload
  ingress_point: support-ticket-api
  source_id: helpdesk/customer-attachments
  parent_record_id: ticket-5821

ownership:
  data_owner: customer-support-owner
  technical_custodian: helpdesk-platform
  security_reviewer: product-security

classification:
  effective_level: CONFIDENTIAL
  policy_version: DATA_LABELING_V3
  status: VERIFIED
  categories:
    - PERSONAL_CONTACT
    - SUPPORT_CASE_DETAIL
  basis:
    - "Content contains submitter contact details"
    - "Attached image relates to support request"

detected_regions:
  - region_id: pdf-page-1-text-span-7
    type: CONTACT_EMAIL
    proposed_level: CONFIDENTIAL
    review_state: VERIFIED
  - region_id: pdf-page-2-image-3
    type: SCREENSHOT_WITH_ACCOUNT_CONTEXT
    proposed_level: CONFIDENTIAL
    review_state: VERIFIED

allowed_purposes:
  - support_case_resolution
allowed_consumers:
  - assigned_support_agents
sharing_policy_ref: SUPPORT_ATTACHMENT_SHARING_V2
retention_policy_ref: SUPPORT_CASE_ATTACHMENT_V2

handling:
  restricted_external_share: true
  require_redaction_for_analytics: true
  log_file_contents: false
  label_propagation_required: true

lineage:
  derived_assets:
    - support/ticket-5821/redacted-summary-v1

review:
  approved_by: support-data-steward
  last_reviewed_on: "2026-11-30"
  recheck_on_content_change: true
```

Metadata should not store **raw sensitive content** or base64 copies of attachments. `region_id` points to a region within one file version; when files are edited or OCR re-runs, offsets and coordinates shift, so tie them to a `content_version` or policy-managed digest.

### 6.1. Multi-level labels do not allow arbitrary partial sharing

If most of a document is `INTERNAL` while one page holds `CONFIDENTIAL` data, you can build a **verified redacted copy** and reassess that copy's protection level. However, users must never simply hide a visual slice in a PDF viewer while leaving layers, text extraction, thumbnails, version history, or source files exposed.

Redaction must **remove information from the shared output**, not merely draw a black rectangle over extractable text.

## 7. Manual and automated labeling: choosing a hybrid strategy

| Strategy | Best suited when | Pros | Control points needed |
|---|---|---|---|
| **Manual labeling** | Low volume, high value, or deep context required | Business-explainable | Slow, inconsistent, labeler-dependent |
| **Rule-based auto-labeling** | Info has clear cues and stable rules | Easy to test and monitor | False positives/negatives; misses variants |
| **ML-assisted labeling** | Rich content, multiple languages/formats | Spots complex contextual signals | Data-dependent quality, drift, hard to explain |
| **Metadata inheritance** | Copies or derivatives with trusted provenance | Preserves linkage and reduces effort | Can mislabel if source changed |
| **Hybrid + human review** | Large scale alongside sensitive edge cases | Balances speed and control | Needs review thresholds, owners, SLAs, audits |

A safe strategy can triage cases as follows:

- **Severe secret cues:** quarantine/restrict access immediately and trigger verification; if exposed credentials, invoke incident response and evaluate revocation.
- **High confidence, clear policy, low risk:** auto-apply labels per approved policy with post-hoc sampling audits.
- **Low confidence or high impact:** `PENDING_REVIEW`, holding conservative protection until authorized humans decide.
- **Unreadable or extraction failure:** record `UNSCANNED`, restrict sharing, create a handling task, never auto-treat as non-sensitive.

### 7.1. Precision, recall, and mislabeling costs

- **False negative (miss):** content holds secrets yet gets a low label; risks exposure on sharing.
- **False positive (false alarm):** non-sensitive doc gets a high label; impedes collaboration and raises review cost.
- **Precision:** among parts predicted sensitive, the proportion genuinely sensitive.
- **Recall:** among genuinely sensitive parts, the proportion detected by the system.

When using ML to assist labeling, evaluate sample sets stratified by file type, language, scan quality, source, sensitivity level, and model version. **Never rely on one aggregate accuracy metric.** Rare documents holding live secrets matter disproportionately despite small volume.

### 7.2. Human review must protect both people and data

Reviewers assigned to inspect sensitive documents need **task-scoped permissions**, guidance forbidding copying content into unauthorized tools, and minimal visible context. If tooling displays snippets, avoid exposing entire records unnecessarily.

Reviewer decisions need IDs, versions, rationales, and change trails; never copy documents into tickets or internal chats simply to ask how to label them.

## 8. Label-driven sharing authorization and DLP

A label is useful when it directly governs permitted actions.

Illustrative policy matrix (**example**):

| Label | Internal viewing | Partner sharing | Device export | AI/analytics pipelines |
|---|---|---|---|---|
| `PUBLIC` | Yes, per system rights | If cleared for publication | Per policy | Per purpose and applicable terms |
| `INTERNAL` | By role | Requires recipient controls | Group-controlled | Needed content only |
| `CONFIDENTIAL` | Need-to-know | Specific approval/conditions | Restricted and audited | Minimization, redaction, recipient review |
| `SECRET` | Very restricted | Blocked by default without authorized exception | Strict controls | Keep inside approved zones unless vetted |
| `UNKNOWN/UNSCANNED` | Appropriate quarantine or restriction | Disallowed by default | Per safe mechanisms | Verify before sensitive processing |

Labels alone do not prove processing is lawful; still confirm **purpose, processing conditions, permissions, recipients, and data scope**. The illustrative table grants no default sharing permission for any data.

### 8.1. Download authorization pseudocode

```text
authorizeDocumentShare(actor, assetId, purposeId, recipient):
    asset = catalog.getVerifiedAsset(assetId)
    purpose = purposeRegistry.getApproved(purposeId)

    if asset is missing or asset.labelState in ["UNKNOWN", "UNSCANNED"]:
        deny("Document is not classified or cannot be scanned safely")

    if purpose is missing:
        deny("Processing purpose is not approved")

    if not accessPolicy.allows(actor, asset, purpose):
        deny("No authorization for this purpose")

    if not recipientPolicy.allows(asset.effectiveLabel, purpose, recipient):
        deny("Recipient is not approved for this data")

    if not processingConditions.satisfied(asset, purpose, recipient):
        deny("Required processing conditions are absent")

    if asset.requiresRedactionFor(recipient):
        result = createRedactedDerivedCopy(asset, purpose)
        if not verifyRedaction(result):
            deny("Redaction cannot be verified")
        output = result
    else:
        output = asset

    if not receiverCanEnforceControls(recipient, output.effectiveLabel):
        deny("Recipient cannot enforce handling requirements")

    registerLineageAndRetention(output, asset, purpose, recipient)
    auditMetadataOnly(actor.id, asset.id, purpose.id, recipient.id)
    deliverUnderApprovedControls(output, recipient)
```

This pseudocode illustrates a protection flow, not a deployable component. Production systems also require record-level permission checks, defense against file changes between approval and delivery (*time-of-check/time-of-use*), version consistency, temp-file protection, and partial-delivery failure handling.

**Principle:** `classification` and `purpose_id` must originate from trusted metadata; clients must never self-downgrade `CONFIDENTIAL` to `PUBLIC` or supply fake purposes to bypass policy.

## 9. OCR, transcripts, and difficult formats

### 9.1. Scans and images

Text inside images does not appear in standard text searches. OCR extracts signals yet suffers errors from low resolution, skew, language, handwriting, or complex layouts.

If OCR detects no ID number, that does not prove the scanned page contains none. High-risk documents require combining raw image review, OCR quality metrics, detected regions, and unreadable-document rules.

### 9.2. Audio and video

Call recordings may contain spoken contact info, while video frames showing screens may hold tokens or sensitive records. Transcripts and subtitles **do not cover all** visual content; conversely, scanning video frames misses spoken audio.

Considerations may include:

- Segmenting/detecting spoken segments.
- Recognizing on-screen text in frames where appropriate.
- Tying labels to **timestamps**.
- Evaluating source, participant, and purpose metadata.
- Restricting exports or clips containing sensitive segments.

Do not collect extra voice prints or biometric traits merely for labeling without an approved purpose and processing conditions.

### 9.3. Multi-version files, hidden content, and archives

Original documents may carry revisions, comments, embedded objects, and prior versions. An "edited" copy does not remove old content from version history or other copies. Archives may contain nested files and password-protected contents.

Pipelines need explicit statuses:

- `SCANNED` — declared scope inspected successfully.
- `PARTIALLY_SCANNED` — only some components/layers were scanned.
- `UNSCANNED` — could not inspect due to encryption, format errors, or resource limits.
- `REVIEW_REQUIRED` — needs manual handling or dedicated workflow.

Never silently skip files when scans fail. Crucially, never unpack infinitely or execute macros/embedded scripts inside labeling systems.

## 10. AI, RAG, search indexes, and embeddings

Semantic search and AI systems turn documents into numerous **derived assets**: OCR text, chunks, embeddings, index entries, caches, prompt contexts, and answers. This is where labels easily get lost if pipelines label only input files.

Illustrative flow:

```mermaid
flowchart LR
    A["Source document with label"] --> B["Extractor/OCR"]
    B --> C["Chunks with source_id + label"]
    C --> D["Embedding/vector index"]
    C --> E["Keyword search index"]
    D --> F["Permission & purpose-filtered retrieval"]
    E --> F
    F --> G["Minimal context set"]
    G --> H["Model / answering app"]
    H --> I["Controlled output"]
    A -. "Retention/deletion" .-> J["Deletion lineage"]
    C -. "Track derivatives" .-> J
    D -. "Delete vectors/index" .-> J
    E -. "Delete index entry" .-> J
```

Key considerations:

1. **Pre-ingest:** is data allowed into that AI system or provider? Were purpose, recipients, scope, retention, and processing terms verified?
2. **Chunking:** label metadata, source ID, and permissions must stay attached to every chunk or be resolved via trusted source lookups. A chunk is never public simply because text was split from its file.
3. **Embeddings:** vectors are derived data; never claim anonymity or non-invertibility without assessment. Indexes require access control and retention.
4. **Retrieval:** filter permissions **before** placing content into answer contexts; never rely solely on prompts saying "do not disclose."
5. **Output:** answers/summaries can repeat sensitive source data. Restrict fields, mask content, verify recipients, and audit appropriately.
6. **Deletion and updates:** when a document expires, loses permissions, or requires deletion, handle chunks, vectors, cached contexts, indexes, and saved outputs per policy.

**Prompt injection** is another risk: untrusted document text can hold instructions trying to manipulate apps. Labeling governs data access yet **does not replace** separating source data from system control instructions.

### 10.1. Labels of generated outputs

An AI-generated summary does not default down to `INTERNAL`. Assess actual output: if it includes personal info or exposes business secrets, it may still need a high label. If the summary contains only verified aggregate content, it can be reclassified per workflow.

Never use a single "output contains no emails" check to conclude safety; data can still reveal individuals through attribute combinations or inference.

## 11. Masking, redaction, and creating safe derivatives

A customer support workflow may need to share a "bug summary" with engineering without passing photos containing emails, phone numbers, or ID documents.

Comparison:

| Technique | Effect | Critical limitation |
|---|---|---|
| **Display masking** | Hides part of values in UI | Originals persist; other exports/APIs may return plaintext |
| **Verified redaction** | Removes sensitive content from released copy | Must verify text layers, metadata, images, thumbnails, history |
| **Pseudonymization/tokenization** | Replaces identifiers with policy-linkable values | If keys/mappings exist or source links remain, still needs protection |
| **Aggregation** | Produces group statistics | Small groups and attribute combinations can leak info |
| **Anonymization** | Aims to eliminate identifiability per context and criteria | Requires risk assessment; not achieved simply by dropping names |

Workflow to create a shared copy:

1. Define **sharing purpose** and fields to retain.
2. Build the derivative inside a trusted environment.
3. Strip unneeded data from **both content and metadata**.
4. Inspect using both visual rendering and layer-appropriate extraction.
5. Reassess the new label and inference risks.
6. Attach lineage, owner, recipients, and retention to the derivative.
7. Maintain protection of the original; never use creating a redacted copy as an excuse to drop source controls.

**Never merely draw an overlay box over a PDF and treat it as safe removal.** Verify the actual output file retains none of the removed data.

## 12. Retention and deletion by purpose, not format

A PDF, email, and audio recording may all hold contact details yet be retained for different purposes. **File format does not determine retention duration.**

Example support workflow:

| Asset | Purpose | Lifecycle conditions to define |
|---|---|---|
| Ticket and source documents | Resolving support request | Ticket close trigger, hold duties, approved duration |
| Minimized summary | Passing needed technical info | End of bug investigation, sharing limits, separate retention |
| OCR text / transcript | Assisting ticket search/handling | May delete earlier if unneeded post-extraction |
| Search index / embeddings | Retrieving permitted content | Sync updates/deletions when source data or permissions change |
| File-processing logs | Pipeline observability | Omit sensitive content; use separate operational retention |
| Backups and version history | Recovery or record preservation | Cycles, permissions, exceptions, post-restore handling |
| Exports to recipients | Purpose-specific sharing | Recipients, storage terms, deletion evidence if needed |

A valid deletion request may require tracing originals, OCR copies, versions, thumbnails, indexes, vectors, and copies. Without lineage, locating all derivatives from a current file path alone is very difficult.

### 12.1. Distinguishing deletion, obligation holds, and recovery

When record-keeping duties or valid legal holds apply, clearly define **scope, authorized owner, review deadline, and usage limits**; never retain all unstructured data indefinitely just in case disputes arise.

Immutable backups follow independent rotation cycles. Protect backups, restrict access, and design mechanisms to **reapply deletions or permission changes** upon restore. Never declare "completely deleted" merely because a document disappeared from the UI.

### 12.2. Deleting a label is not deleting content

If someone deletes `classification` metadata from object storage, the file does not become public. Conversely, if the original file is deleted while an OCR index still holds its text, the data persists. Manage **both labels and assets along with all derived copies**.

## 13. Operational rules for involved teams

| Role | Core responsibility |
|---|---|
| **Data/business owner** | Defines purpose, needed data level, recipients, and retention |
| **Security owner** | Validates classification risks, safeguards, sharing, DLP, and authorized exceptions |
| **Privacy/legal/compliance** | Evaluates processing terms, contextual obligations, and relevant requirements |
| **Data steward / catalog owner** | Maintains taxonomy, metadata, lineage, statuses, and label provenance |
| **Engineering/ML/IT operations** | Implements ingestion, scanners, policy enforcement, indexing, retention, deletion, and tests |
| **Document creator / reviewer** | Labels at creation, verifies edge cases, reports changes |
| **Authorized risk owner** | Decides exceptions within delegated limits and tracks remediation |

Do not let someone authorized to share documents unilaterally **downgrade labels and approve external sharing** without controls. Enforce separation of duties, approvals, and conflict-of-interest reviews.

### 13.1. When must re-labeling occur?

Re-evaluate when:

- Files are edited, gain attachments, receive new versions, or change context.
- OCR/transcription/model pipelines are upgraded, shifting detection outputs.
- Content is translated, summarized, merged, or used to build new datasets.
- Processing purposes or recipients change.
- Previously non-sensitive fields become identifying when joined with new sources.
- Leaks occur or wrong labels are discovered.
- Classification policies, retention rules, or applicable laws change.

Review workflows must preserve history: **who changed, from which label to which label, reason, evidence, timestamp, and content version**.

## 14. End-to-end testing for unstructured labeling

A few unit tests on an email regex do not prove the whole system is safe. Test the complete path **ingest → classify → store → search → share → delete**.

| Test | Test data | Expected outcome |
|---|---|---|
| **PDF text layer** | Synthetic PDF with email in text layer | Scanner detects, labels, and blocks policy-violating sharing |
| **PDF scan/OCR** | Scan image with synthetic contact info | Detects or flags review-needed when OCR is uncertain |
| **Image + EXIF** | Test image with location metadata | Metadata assessed; minimized when shared |
| **Email attachment** | Routine body with sensitive attachment | Not classified by subject alone; attachment inspected |
| **Comments/revisions** | Document with sensitive comments or revisions | Not missed and not leaked via exports |
| **Archive with child files** | Safe ZIP holding synthetic PDF and image | Child files inspected within bounds; not skipped for nesting |
| **Unscannable file** | Encrypted or malformed file | Marked `UNSCANNED`, sharing restricted, never downgraded |
| **False positive** | ID-like digit string that is a product code | Review/override mechanism prevents permanent false blocks |
| **False negative** | Unusual sensitive format | Test suite captures blind spot and triggers proper review |
| **PDF redaction** | PDF with synthetic sensitive text layer | Post-redaction extraction finds none of the removed values |
| **ACL/DLP** | Unauthorized account requests `CONFIDENTIAL` file | Blocked at API/share/export with audit |
| **Label downgrade** | Regular user tries changing `SECRET` to `PUBLIC` | Denied or requires approval |
| **Copy creation** | Copy/convert PDF to images and OCR text | Labels and provenance preserved or safely reassessed |
| **RAG retrieval** | Synthetic chunk holding sensitive ID | Unauthorized users cannot retrieve chunk or see it in answers |
| **Embedding/index deletion** | Delete test document | Chunks, indexes, vectors, and caches handled in scope |
| **Backup restore** | Restore snapshot holding expired file | Deletion/permission rules reapplied before opening access |
| **Log pipeline** | Scanner hits malformed file with test sensitive markers | Logs/errors/DLQs omit raw content |
| **Schema/model drift** | Upgrade extractor or classifier version | Impact assessment and regression tests run prior to risky changes |
| **Vendor sharing** | Export doc to unapproved recipient | Blocked for missing purpose/recipient approval |
| **Retention** | File and derivatives reach expiration | Processed properly with evidence; retried on failures |

Use **synthetic data clearly identifiable as test data**. Avoid creating new real sensitive content just to benchmark tools. High-risk tests must run in controlled environments.

### 14.1. Measurement metrics

Track not only how many documents are labeled, but also **coverage and protection effectiveness**:

- Percentage of unstructured assets with owner, purpose, label, and retention.
- Percentage of files fully scanned, partially scanned, and unscanned.
- Precision/recall on vetted benchmark sets by format and sensitivity category.
- Manual review turnaround time and overdue decisions.
- Count of labels altered or downgraded without approval.
- Count of sharing/export flows properly blocked by DLP vs. leakage incidents.
- Percentage of derived assets/chunks/indexes retaining valid provenance, labels, and policies.
- Count of OCR, transcript, export, or cache copies lacking retention.
- Percentage of deletion requests clearing documents, derivatives, and related copies.
- Incidents originating from scanner logs, OCR services, AI tools, or test data.

A metric claiming "100% of files labeled" is inadequate if labels fail to update when content changes, scanned PDFs go unread, or unauthorized users still pull content from indexes.

## 15. Common mistakes

1. **Treating unstructured data as unclassifiable.** Metadata, content detection, and review can always be combined.
2. **Equating keywords with sensitive data.** Keywords are signals, not substitutes for context and impact.
3. **Labeling only at file level and ignoring high-risk spans/regions.** Shared copies may still carry sensitive appendices or images.
4. **Checking only visual surfaces.** Comments, text layers, EXIF, transcripts, revisions, and attachments get missed.
5. **Trusting OCR/ML unconditionally.** Negative results on blurry or unreadable files do not equal safety.
6. **Defaulting `UNSCANNED` to `PUBLIC`.** Opens permissions on uninspected data.
7. **Letting users self-downgrade labels to send files.** Lacks authority and evidence checks.
8. **Labeling without enforcement.** Object storage, email, chatbots, and export gates still share freely.
9. **Covering PDF visuals without stripping text layers.** Data remains copyable or extractable.
10. **Forgetting labels during conversion, OCR, translation, or summarization.** Derived assets become sharing backdoors.
11. **Assuming embeddings are anonymous by default.** They still require inference assessment and usage limits.
12. **Using sensitive content for training/analytics out of purpose.** Possessing a file does not authorize new processing purposes.
13. **Retaining exports and OCR copies indefinitely.** Retention must follow purpose, copies, and obligations.
14. **Deleting only source files.** Search indexes, vectors, thumbnails, copies, and backups retain data.
15. **Using tickets/logs as sensitive evidence vaults.** Metadata and evidence should limit content and access.
16. **Ignoring false negatives.** Few alerts may simply mean high-risk data is slipping past unnoticed.

## 16. Applied exercise: labeling multi-format support records

**Context:** A customer support system ingests emails, scanned PDFs, screenshots, call recordings, and ZIP archives. Some documents sit in object storage while others are indexed for search. Support uses an internal chatbot to summarize tickets, and operations needs aggregate issue counts. An external vendor asks for sample datasets to help troubleshoot technical issues.

Test documents:

- PDF A holds a bug description and one scanned page containing synthetic emails and phone numbers.
- Image B is an account screen capture with location metadata.
- Audio C mentions spoken order codes and contact details.
- ZIP D holds bug reports, a config file with dummy token strings, and a password-protected document.
- A chatbot-generated summary quotes a contact number.
- Search index holds source chunks from PDFs and transcripts.

**Practical requirements:**

1. Draw the data map from intake channels to storage, OCR/transcription, labeling service, search index, chatbot, exports, backups, and accessible recipients.
2. Design a taxonomy with at least four dimensions: classification level, data category, processing purpose, and handling restriction.
3. Propose asset-level and span/region-level labels for each document; indicate where manual review is needed due to scanner blind spots.
4. Draft a YAML metadata record for PDF A covering source ID, owner, labels, detected regions, version, allowed purposes, sharing, retention, and lineage.
5. Describe how to generate a technical report free of contact info, while verifying redaction on both images and text layers.
6. Design controls for chatbot chunk retrieval: pre-retrieval authorization, limiting prompt context, and preventing replies from leaking contact numbers.
7. Propose handling for the ZIP containing unreadable documents and dummy tokens, distinguishing quarantine from assumed safety.
8. Design a vendor data-sharing workflow: assess purpose, recipients, minimal fields, obligations, and derivative labels.
9. Establish retention/deletion rules for originals, transcripts, OCR, vector indexes, exports, and backups; explain reapplying deletions on restore.
10. Propose at least eight tests to detect lost labels, unauthorized downgrades, OCR errors, incomplete redaction, cross-permission retrieval, and overdue copies.

**Solution guidance:** Scanned PDFs require OCR or image review and must not be marked clean if OCR fails. Images can hold sensitive info in both pixels and metadata. Audio requires reviewing speech and timestamps. ZIPs must scan child files within safe bounds; unreadable files need `UNSCANNED`. Dummy tokens in configs test scanners without needing live secrets. Chatbots must enforce access control prior to retrieval and inspect outputs; embeddings are never auto-downgraded. Data sent to vendors should be minimal approved derivatives with lineage. Deletion must cover indexes, vectors, caches, and copies within policy scope.

**Key takeaway:** *Unstructured data labeling* is the process of determining, attaching, and maintaining **governance-meaningful labels** across documents, emails, chats, images, audio, video, and derived data. Labels must bind to content, origin, version, purpose, and accountability—not serve as decorative file tags. Reliable labeling combines automated detection, risk-based review, access/DLP enforcement, masking, collection minimization, retention, deletion, and copy tracing—spanning OCR, search, AI/RAG, logs, backups, and test data.
