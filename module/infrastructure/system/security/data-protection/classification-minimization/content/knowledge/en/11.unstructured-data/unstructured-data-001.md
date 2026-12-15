# Document discovery – Discovering and inventorying unstructured documents

**Document discovery** is the process of **identifying where documents exist, who owns them, what types of information they contain, why they were created or copied, and who can access them**. The outcome of this process is a traceable inventory to support classification, minimization, access governance, retention, and data deletion. This is not merely searching for files by name, nor does it mean collecting all content into a centralized repository.

For example, a customer support case may appear as a PDF attached to a ticket, photos of identity documents sent via email, a CSV file exported from an operational system, a scanned copy stored on a shared drive, and a draft in a personal folder. These locations may have different access permissions, copies, retention periods, and protection levels. Inventorying only the primary database will miss a significant portion of data.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, document discovery provides inputs for **data inventory, sensitivity labeling, identifying processing purposes, limiting sharing, and data minimization**. From discovery results, learners can propose masking/redaction, collection restrictions, retention governance, and data deletion, while protecting logs, copies, and test data throughout the lifecycle.

> Document discovery helps reveal **what exists and where it resides**. Finding a file does not by itself prove that the file must continue to exist, is permitted for a new purpose, or has been accurately classified.

## 1. Characteristics of unstructured documents

**Unstructured data** generally does not follow a fixed tabular schema. Content may be text, images, audio, or document sets combining multiple formats. Some files have internal structure such as DOCX, email, or PDF, yet identifying business fields and sensitive content remains harder than querying a clearly named database column.

| Document type | Examples | Content that may need detection | Challenges |
| --- | --- | --- | --- |
| **Text and office documents** | TXT, DOCX, ODT, PDF | Full name, email, address, contracts, price lists, customer content | May contain tables, annotations, comments, revision history, or embedded components. |
| **Spreadsheets and exports** | XLSX, CSV, TSV | Contact lists, transactions, identification numbers, financial data | Multiple sheets, hidden columns, formulas, and metadata; CSV files may lack a clear schema. |
| **Email and conversations** | Emails, chat archives, support tickets | Sender/recipient, body content, attachments, third-party information | One thread can involve multiple recipients, forwards, and copies. |
| **Images and scans** | JPEG, PNG, TIFF, scanned PDFs | Photos of documents, shipping labels, vouchers with written text | Requires suitable image/text recognition methods; small or blurry content is easily missed. |
| **Audio/video** | Audio recordings, meetings, screen recordings | Speech, conversations, displayed information | Cannot rely solely on filenames; extraction can generate additional sensitive data. |
| **Compressed files or data packages** | ZIP, TAR, multi-file exports | Copies of multiple document types | Contains child files, paths, nested archives, passwords, or unexpected content. |
| **System-generated files** | Logs, dumps, temp files, error reports | Tokens, request bodies, customer data, or operational information | Generated automatically; hard to spot in business inventories. |

**Metadata** such as name, size, modification date, owner, and access permissions is usually easier to retrieve than content. However, relying solely on metadata cannot determine whether a file contains personal information or secrets. Conversely, opening or copying all content for analysis can introduce additional risk. Therefore, discovery requires **progressive inspection layers**, prioritizing minimal data and least privilege.

## 2. How does document discovery differ from other activities?

| Activity | Core question | Relationship to discovery |
| --- | --- | --- |
| **Data inventory** | What data assets exist, who manages them, and why? | Discovery supplies the list and evidence of actual documents. |
| **Data mapping / lineage** | Where does data flow from and to, and through which copies? | Discovery finds storage locations, then links them into flows. |
| **Data classification** | What sensitivity/risk level does a document carry? | Discovery provides inputs for classification; automated scanning is only a signal requiring verification rules. |
| **Content indexing/search** | How do we search content to serve users? | Search tools can assist discovery, but indexing can create copies of sensitive information. |
| **DLP (Data Loss Prevention)** | Is sensitive content being transferred or used against policy? | Discovery results can supply labels/rules to DLP; DLP does not replace a complete inventory. |
| **eDiscovery/investigation** | How do we find and preserve documents relevant to a scoped matter? | May use similar techniques, but purpose, obligations, and evidence preservation differ from ongoing inventory operations. |
| **Data minimization** | Does that data need to be collected, copied, or retained? | Discovery highlights redundant copies and over-use cases that need remediation. |
| **Retention/deletion** | When and where must data be retained or deleted? | Discovery identifies places where data still persists to apply policy. |

A search platform may return the content of every file, but that does not mean it records **the owner, purpose, recipients, retention period, and deletion path**. Conversely, a catalog listing systems may fail to see manual exports sitting on employee workstations. Both results need to be reconciled.

## 3. Scoping: where can documents reside?

Surveying should begin from **business workflows**, then expand to places where documents are created, copied, shared, and temporarily stored.

| Source | Document forms encountered | Discovery questions |
| --- | --- | --- |
| **File servers and NAS** | Contracts, scans, department shared files | Who owns the folder, who can read it, and are there legacy folders with no active custodian? |
| **Cloud object storage** | PDFs, images, backups, exports, staging | Which buckets/containers exist, and do they have versioning, replication, lifecycle rules, and shared URLs? |
| **Collaborative cloud drives** | Docs, office files, shared folders | Who is the owner, what link permissions exist, are there external members, and where are versions and deleted files kept? |
| **Email** | Message bodies, attachments, forwards | Should content be scanned or only metadata; how are personal mailboxes and third-party recipients handled? |
| **Tickets, CRM, support** | Bug descriptions, attached images, exports | Can free-text fields contain data beyond the intended purpose? |
| **Messaging/collaboration apps** | Files, notes, document excerpts | Which channels receive shared data, and which members or guests have access? |
| **Git and CI/CD systems** | Documentation, configs, artifacts, build logs | Were tokens/secret keys or real files accidentally committed/uploaded? |
| **Workstations and user devices** | Downloads, temp folders, scans, exports | How far do device and privacy policies permit surveying? |
| **Backups, archives, and snapshots** | Historical copies of the above sources | At what granularity can data be searched or deleted; does a restore bring back old data? |
| **Dev/test and analytics tools** | Test datasets, notebooks, intermediate files | Was production data copied without approval? |

It should not be assumed that administrative privilege over a system means **permission to read every piece of content** inside it. Before running discovery, determine the authorized scope, restricted data, provider responsibilities, and access control mechanisms.

### Places frequently overlooked

- Compressed files and documents embedded inside other files.
- Exports sent via email or downloaded to workstations.
- Trash bins, old versions, snapshots, backups, and error storage areas.
- Files forwarded to partners or residing in third-party tools.
- Temporary files generated by OCR, PDF conversion, image processing, ETL, and indexing.
- Error logs containing text snippets or dumps generated during document processing.

A complete inventory must have a way to record **unscanned scope** rather than silently treating those locations as containing no data.

## 4. Planning discovery by risk and purpose

Discovery is itself a data processing activity: the scanning process itself may access sensitive information and generate indexes, search results, logs, or temporary copies. Therefore, approval is required for the **discovery purpose**, scope, operators, data collected from sources, and retention period of the results.

Before starting, define:

1. **Required outcome:** finding all document assets, detecting files with signs of sensitive data, or supporting a retention review?
2. **Sources and boundaries:** systems, folders, tenants, accounts, or environments permitted to scan; whether exclusions apply.
3. **Owners and authority:** data owner, technical owner, security/privacy reviewer when needed, and approver for content reading.
4. **Method:** collect metadata first, inspect content selectively, scan at the source where possible, and minimize copying.
5. **Data categories to identify:** contact data, identity documents, access secrets, transaction records, contract documents, or other classes per policy.
6. **Scanner safeguards:** least privilege, service authentication, secure transport, rate limits, and isolation of file processors.
7. **Result storage:** metadata, labels, confidence levels, and redacted evidence; do not automatically store full text.
8. **Lifecycle:** retention of discovery results, buffers, OCR output, indexes, logs, error files, and deletion procedures.
9. **Evaluation criteria:** percentage of sources scanned, unreadable cases, false positives/false negatives, and review workflow.

Do not "read everything first and classify later" without evaluating the consequences of sending real documents to an analytics platform or an OCR/AI provider. Prioritize **processing near the source and sending only controlled metadata/labels** when that meets the objective.

## 5. Multi-tier discovery workflow

A practical workflow typically consists of five major phases: source inventory, metadata collection, controlled content inspection, classification, and post-discovery handling.

~~~mermaid
flowchart TD
    A["Define purpose and authorized sources"] --> B["List repositories, folders, and metadata"]
    B --> C["Check owner, ACL, sharing, and lifecycle"]
    C --> D{"Is content inspection needed?"}
    D -->|No| E["Record catalog based on metadata and review-needed status"]
    D -->|Yes| F["Scan safely with limits and no over-collection"]
    F --> G["Detect data types and sensitive signals"]
    G --> H{"Sufficient confidence and within scope?"}
    H -->|Unclear| I["Authorized review; record uncertainty"]
    H -->|Yes| J["Propose labels and handling measures"]
    I --> J
    E --> K["Link asset, copies, purpose, and owner"]
    J --> K
    K --> L["Approve, enforce, and monitor"]
    L --> M["Review on changes, retention, and deletion"]
~~~

### Step 1 – Repository discovery

Compile a list of authorized repositories and integration points: file shares, cloud drives, object storage, tickets, email archives, backups, staging, and other locations. Record the owner, scope, connection method, and limits. If a source cannot be scanned, mark it **NOT_SCANNED** with the reason and responsible handler instead of marking it "no sensitive data."

### Step 2 – Metadata collection

For each document, first consider recording **internal reference ID, file type, size, created/modified timestamps, owner, logical location, access permissions, sharing status, current retention, and relationship to the source**.

Filenames, paths, and metadata can also contain private information, such as a person's name or case number. Do not automatically put them into public logs or dashboards visible to everyone.

### Step 3 – Content inspection when justified

Select processors by file type and safe configuration. You can inspect actual MIME/type, file structure, extracted text content, scanned images, or embedded components. For password-protected, corrupted, unsupported, or encrypted documents, record the status **UNREADABLE / NEEDS_REVIEW** rather than concluding they contain no sensitive data.

### Step 4 – Propose classification and verify

Detector outputs are **signals**. Labels can be based on organizational rules regarding data types, context, sharing permissions, and exposure impact. Uncertain cases must be routed to an authorized reviewer, with restricted content-reading permissions.

### Step 5 – Act and verify effectiveness

For eligible documents, enforce permission restrictions, labels, purpose, retention, and deletion paths. For redundant files, unauthorized copies, or exposed secrets, execute remediation workflows commensurate with risk. Monitor outcomes, processing errors, and changes at the source.

## 6. Metadata to store in the data catalog

The discovery catalog must be **sufficient for governance** without turning into a new repository copying sensitive content.

| Metadata group | Reference fields | Meaning |
| --- | --- | --- |
| **Asset identification** | assetId, repositoryRef, documentRef, versionRef | Distinguishes documents and versions. |
| **Logical location** | sourceSystem, containerRef, locationType | Locates documents without exposing sensitive paths. |
| **Document type** | format, mimeType, size, languageHint | Selects appropriate analyzers and resource limits. |
| **Ownership** | dataOwner, technicalOwner, steward | Who is responsible for content, operations, and review. |
| **Access permissions** | aclSummary, sharingScope, externalRecipients | Identifies out-of-scope sharing. |
| **Purpose** | purposeRefs, businessProcessRef | Why the document was created and stored. |
| **Classification** | sensitivity, confidence, rationale, reviewer | Proposed/confirmed level and basis of assessment. |
| **Content findings** | findingTypes, countBands, reviewStatus | Risk types without storing full text or sensitive values. |
| **Lifecycle** | createdAt, lastModified, retentionPolicyRef, expiryTrigger | Determines when review/deletion is needed. |
| **Copies/lineage** | sourceAssetRef, duplicateGroup, derivedFrom | Tracks where the document originated and what copies exist. |
| **Scan progress** | lastScanAt, scanVersion, coverageStatus, scanErrors | Prevents mistaking stale scan results for current state. |
| **Post-discovery handling** | actionStatus, owner, decisionRef, evidenceRef | Tracks access control, remediation, or exceptions. |

### Sample metadata YAML

This is a reference structure for a catalog, not a mandatory format for any specific software.

~~~yaml
documentAsset:
  assetId: DOC-REF-0081
  repositoryRef: support-attachments
  documentRef: opaque-object-reference
  format: PDF
  sourceSystem: support-service
  environment: production
  dataOwner: support_operations
  technicalOwner: support_platform
  purposeRefs:
    - SUPPORT_RESOLUTION
  sharingScope: authorized_support_staff
  classification:
    proposedLevel: CONFIDENTIAL
    reviewStatus: PENDING_REVIEW
    findingTypes:
      - contact_data
      - free_text
    confidenceBand: MEDIUM
    rationale: "Ticket attachment document may contain personal data"
  lineage:
    sourceAssetRef: support-ticket-asset
    copyType: uploaded_attachment
    duplicateGroupRef: null
  retentionPolicyRef: SUPPORT_ATTACHMENT_RETENTION
  scan:
    scanState: COMPLETED_WITH_LIMITATIONS
    parserVersionRef: DOCUMENT_SCANNER_V1
    unprocessedParts:
      - scanned_image_page
    lastScanAt: "2026-11-30T07:00:00Z"
  reviewTriggers:
    - permission_change
    - file_version_change
    - new_processing_purpose
    - retention_change
~~~

A state like **COMPLETED_WITH_LIMITATIONS** indicates that the technical job ran but had unprocessed components. Do not convert it into a "safe document" or an approved label. In a real environment, a designated person must evaluate the missing parts and enforce permissions in the meantime.

## 7. Detecting sensitive information in document content

A scanner can search for signals such as emails, phone numbers, identification numbers, card format patterns, access keys, or business keywords. However, **a pattern match is not sufficient to conclude data is sensitive**, and **no pattern match does not prove a document is safe**.

| Method | Can help detect | Limitations |
| --- | --- | --- |
| **Regex and patterns** | Well-structured strings, emails, phone numbers, ID formats | High false positives without context; split or masked characters will not match. |
| **Dictionaries and business rules** | Document labels, form templates, case-related keywords | Variations in phrasing, language, and proper names reduce effectiveness. |
| **Checksum/format checks** | Certain codes with internal validation rules | A string passing a check still does not prove it is real data. |
| **NLP/NER/classifiers** | Person names, addresses, paragraph context | Prone to errors from domain shift, multilingual text, abbreviations, or context. |
| **OCR/image recognition** | Text in scans, receipt photos, shipping labels | Image quality and layout affect accuracy; small or blurry text is easily missed. |
| **Structure and metadata analysis** | Sheet names, fields, forms, annotations, embedded files | May overlook hidden or unsupported content. |
| **Selective manual review** | Complex cases, high-level labels, hard-to-recognize patterns | Labor-intensive; requires access limits and avoiding excessive evidence copying. |

### Distinguishing precision and recall

- **Precision:** among the findings flagged, how many cases genuinely match the search definition?
- **Recall:** among the cases that actually exist, how many did the system detect?

Increasing the number of test patterns can improve recall, but it also introduces more false positives. A detector with good precision does not guarantee high recall, especially with scanned documents, unaccented Vietnamese text, corrupted characters, or data embedded in images. Test against **synthetic datasets or approved samples**, clearly documenting supported formats and languages.

### Unstructured content can contain unexpected data

A ticket description field may be necessary for support purposes, yet users may upload identity documents, account numbers, passwords, third-party information, or screenshots containing tokens. The fact that the field is approved **does not mean all user-entered content is appropriate**.

Discovery needs to detect anomalies and support data reduction workflows: user guidance, attachment restrictions, deleting/redacting unnecessary fields, blocking out-of-purpose sharing, and reviewing permissions.

## 8. Handling hard-to-read documents, embedded files, and scans

A document may have both extractable text and unextractable parts. For example, a scanned PDF containing images; a DOCX with screenshots; a spreadsheet with hidden sheets; an email with a ZIP attachment.

When designing the pipeline:

1. **Identify format based on actual content and appropriate metadata**, not solely trusting user-supplied extensions.
2. **Enumerate embedded components** when supported by the tool, with limits on nesting depth, child file count, and total size to avoid unbounded processing.
3. **Isolate parsers** to reduce the impact of malformed or malicious documents; use maintained parsers and least privilege.
4. **Run OCR only when authorized and useful**; OCR can generate new text containing sensitive data, so temporary outputs and logs must be protected/deleted.
5. **Flag unreadable parts**, such as password-protected files, unprocessed image pages, or unsupported formats.
6. **Limit storing full extracted text**; if only labels/findings are needed, prefer returning metadata and redacted evidence.
7. **Do not send sensitive files to third-party services by default** just to improve analysis; evaluate recipients, purpose, conditions, and retention.

For documents with signs of malicious content, do not allow the scanner to execute macros, scripts, or embedded components. The processor should read data in a safe mode with resource limits and error handling.

## 9. Post-discovery classification: labeling based on content and context

Detection and classification are two separate steps. A file containing strings that look like emails may be an example in technical documentation; a document without emails may still disclose pricing strategy or operational secrets.

Example with a reference label model:

| Discovered document | Initial proposed level | Questions to confirm |
| --- | --- | --- |
| Published user guide | PUBLIC if approved for publication | Are there embedded components, notes, or unapproved drafts? |
| General runbook without secrets | INTERNAL | Are there sensitive paths or configurations? |
| Support ticket containing emails and private details | CONFIDENTIAL | Are there document photos or especially sensitive data requiring a higher level? |
| Scanned file of identity documents | RESTRICTED per illustrative policy | Does collection have a valid basis and dedicated purpose, and who needs read access? |
| File containing production tokens | RESTRICTED | Who was the secret exposed to, and does it require revocation/rotation and incident handling? |
| Aggregated report by region | Potentially INTERNAL after assessment | Could small groups or combined sources reveal individuals? |

Labels such as PUBLIC, INTERNAL, CONFIDENTIAL, and RESTRICTED are **examples**, not mandatory standards. The authorized unit must record the level, rationale, reviewer, and handling method. When evidence is insufficient, use **PENDING_REVIEW** with cautious sharing permissions.

**Labels follow actual content and effective access scope:** a file exported from production to test can still contain the same sensitive data; a compressed or encrypted PDF still holds the original content after decryption. Removing the name column from an export does not by itself prove the data is anonymized.

## 10. Duplicates, versions, and document lineage

A document may appear in multiple places through emailing, drive syncing, downloading, backing up, or report exporting. Without identifying copy relationships, an organization struggles to restrict sharing and execute complete deletion.

### Relationship types to distinguish

| Relationship | Example | Notes |
| --- | --- | --- |
| **Identical copy** | A PDF file copied intact into two folders | Hashes can help detect byte-for-byte identical content if used securely. |
| **Modified version** | Contract draft, signed version, redacted version | Hashes differ; requires source metadata, version, and owner. |
| **Format conversion** | DOCX exported to PDF | Nearly identical content but different bytes; may have different metadata/annotations. |
| **Extracted copy** | OCR text of a scanned document | The new copy can hold sensitive information just like the original, even with fewer images. |
| **Excerpt-only copy** | A portion of content pasted into a ticket or chat | Can expose information yet will not be recognized by a whole-file hash. |
| **Snapshot/backup** | Historical copy of a folder | Cannot always delete individual documents immediately; requires separate lifecycle governance. |

Content hashing helps detect byte-identical copies, but it **is not an anonymization mechanism**, nor does it prove two files differing by a few characters are the same document. Identical filenames also do not prove identical content. Fuzzy matching results require data-combination risk assessment and can produce false matches.

### Data map of a support file

~~~mermaid
flowchart TD
    U["Customer sends attachment"] --> T["Support ticket + attachment store"]
    T --> A["Agent views file per permissions"]
    T --> I["Controlled search index"]
    T --> B["Backup / archive"]
    T --> E["Export during investigation"]
    E --> S["Staging file"]
    S --> R["Internal report"]
    T --> L["Processing log, no payload"]
    I --> D["Index retention / purge"]
    B --> F["Backup lifecycle"]
    S --> C["Temporary file cleanup"]
    R --> G["Export retention"]
~~~

For each arrow, record: **purpose, transferred fields/content, recipient, classification, permissions, retention period, and how it is handled when the document is modified or deleted**. If the file has been transferred to a partner, the inventory must also record that destination; one cannot assume all copies reside inside the organization.

## 11. Protecting the document discovery pipeline itself

Discovery can become a tool for exfiltrating large volumes of sensitive data if granted overly broad permissions or allowed arbitrary full-text downloads.

| Risk | Safeguard |
| --- | --- |
| **Over-privileged scanner account** | Use a dedicated service identity, scoped read permissions, and appropriate grant durations; disallow modify/delete outside its mandate. |
| **Source content copied into index** | Prefer storing only metadata/labels; if content indexing is needed, enforce separate access control, retention, and policy. |
| **Snippets containing PII in results** | Redact, restrict viewers, and do not display full text to roles that do not need it. |
| **Scanner logs record raw files** | Log documentRef, status, error codes, and statistics instead of payloads, tokens, or extracted content. |
| **Buggy parsers or malicious documents** | Isolate processors, restrict resources, safely handle compressed/embedded files, and keep components updated. |
| **External OCR/AI providers** | Assess purpose, recipient, processing location, contracts, retention, and permissions before sending content. |
| **Temp files, caches, queues, and DLQs** | Restrict fields/content, access permissions, TTL, cleanup on errors, and orphan-handling mechanisms. |
| **Discovery results broadly shared** | Enforce catalog access control; separate metadata-viewing permissions from evidence/original-content viewing permissions. |
| **Performance impact on sources** | Rate-limit scans, restrict execution windows, limit document size, and support job cancellation. |
| **Inaccurate detections** | Record confidence, errors/limitations, authorized review, and reclassification capability. |

In particular, **filenames, paths, locations, owner IDs, and snippets** can all be sensitive data. Do not treat a catalog as PUBLIC merely because it "only stores metadata."

### Safer log event

~~~json
{
  "event": "document_scan_completed",
  "documentRef": "doc-opaque-81",
  "repositoryRef": "support-attachments",
  "scanStatus": "REVIEW_REQUIRED",
  "findingCategory": "CONTACT_DATA",
  "parserVersion": "scanner-v1",
  "durationMs": 183
}
~~~

The example contains no document content, emails, identification numbers, original paths, or tokens. However, the reference ID can still trace back to an individual when combined with the catalog; logs must be classified and governed by context-appropriate access controls and retention.

## 12. Designing discovery results and reviewing findings

An automated finding can be used to **prioritize human review** or trigger a temporary control. Before taking high-impact actions such as deleting files, locking group-wide access, or publishing a lower label, appropriate policy and confidence levels are required.

### Statuses to distinguish

- **DISCOVERED:** document identified, content not yet fully inspected.
- **SCANNED:** analyzer ran within supported scope.
- **PARTIAL:** only partially scanned; contains unprocessed embedded files/images/formats.
- **UNREADABLE:** unable to extract or decrypt content within current permissions and tooling.
- **FINDING_REVIEW_REQUIRED:** signals of sensitive data or risk detected, requiring verification.
- **CLASSIFIED:** sensitivity level decision approved.
- **REMEDIATION_PENDING / RESOLVED:** remediation in progress or verified complete.

Avoid using a single `sensitive: false` flag for all cases where no pattern is found. A negative result is meaningful only within the **scope of the detector and the content actually readable**.

### Post-finding decision example

A CSV file is found containing many email-like strings and resides in a folder shared with external users.

1. The scanner records the **proposed label** and flags the sharing permission scope, without writing all emails into logs.
2. The data owner verifies the purpose: does the file need to exist in this shared folder?
3. If only aggregate counts are needed, the team generates a summary and **stops sharing the original list**.
4. The owner checks external links, export history, partner recipients, and related copies.
5. Apply permission revocation, retention, or incident-handling workflows appropriate to the investigation findings.
6. Store minimal evidence of the decision, approver, status, and review date.

One cannot automatically delete a document immediately just because emails were detected: retention obligations or valid business needs may exist. Decisions must be based on **purpose, processing conditions, and applicable policy**, not merely pattern counts.

## 13. Minimization, retention, and deletion after discovery

Document discovery is truly useful for data protection only when findings translate into **concrete usage and lifecycle decisions**.

| Finding | Follow-up question | Actions to consider |
| --- | --- | --- |
| Attachment contains unnecessary fields | Does the business process need the full data? | Redact, request re-submission with less data, restrict permissions. |
| Multiple identical exports | Does each copy still have a valid purpose? | Reduce copies, govern recipients, delete per workflow when no longer needed. |
| Legacy folder with no owner | Who is responsible for content and retention obligations? | Assign an owner, temporarily restrict sharing, evaluate retention. |
| Scanned identity documents in test | Is real data needed for testing? | Prefer synthetic data; if an exception applies, approve, protect, and delete. |
| PDF with customer info uploaded to external AI tool | Are the basis, recipient, and purpose appropriate? | Assess the flow, control uploads, minimize data, handle already-sent copies. |
| Secrets in documents or logs | Can the secret be exploited? | Prevent generation, restrict access, evaluate rotation/revocation and incident response. |
| Backups containing expired files | How are backups managed and restored? | Follow backup lifecycle, restrict restores, and re-apply valid changes/deletions. |

### When a document is modified or deleted

1. Identify the authoritative system or version-managed source repository.
2. Consult the data map to locate search indexes, previews, caches, OCR copies, exports, attachments, backups, and recipients.
3. Process the original and copies according to specific policies and obligations; distinguish logical deletion, expiration, and deletion across physical stores.
4. Record the status of each target, errors, exceptions, and responsible owners.
5. Verify that restoring from snapshots or replaying queues does not cause validly processed data to reappear out of control.

**There is no single retention period for all PDF or DOCX documents.** Retention must be tied to purpose, record type, obligations, and policy. Nor should "potential future analytical value" be used as an excuse to retain all scans or exports indefinitely.

## 14. Example of a safe discovery pipeline

The pseudocode below emphasizes permission boundaries and avoiding unnecessary content copies. This is not a complete program; each system needs corresponding parsers, ACLs, storage mechanisms, and error handling.

~~~text
function discoverRepository(repositoryRef, approvedJob):
    assert jobHasAuthorizedPurpose(approvedJob, "DOCUMENT_DISCOVERY")
    assert repositoryInApprovedScope(repositoryRef, approvedJob)

    for document in listDocumentsMetadataOnly(repositoryRef):
        if jobCancelled() or limitsExceeded():
            stopSafelyAndRecordCoverage()
            break

        docRef = createOpaqueReference(document)
        metadata = getMinimalMetadata(document)
        access = summarizeEffectiveAccess(document)

        catalog.upsert({
            documentRef: docRef,
            repositoryRef: repositoryRef,
            format: metadata.format,
            sizeBand: metadata.sizeBand,
            sharingScope: access.sharingScope,
            scanState: "DISCOVERED"
        })

        if not approvedJob.allowsContentInspection(document):
            catalog.mark(docRef, "METADATA_ONLY")
            continue

        try:
            with openReadOnlyStream(document) as stream:
                findings = inspectWithResourceLimits(
                    stream,
                    approvedDetectors = approvedJob.detectors,
                    saveFullText = false,
                    executeMacros = false
                )
            catalog.recordFindingSummary(
                docRef,
                types = findings.categories,
                confidence = findings.confidence,
                coverage = findings.coverage,
                reviewRequired = findings.hasSensitiveSignal
            )
        catch UnsupportedOrEncryptedDocument:
            catalog.mark(docRef, "UNREADABLE_REVIEW_REQUIRED")
        catch ParserFailure:
            catalog.mark(docRef, "SCAN_ERROR")
        finally:
            cleanupTemporaryArtifacts(docRef)

    scheduleOrphanCleanup()
    publishCoverageAndErrorMetricsWithoutDocumentContent()
~~~

**Technical note:** The `finally` block is not guaranteed to run if the process is terminated abruptly; an independent mechanism is needed to clean up orphan artifacts. Scanner results can fail, miss items, or fail to read entire files; output data must explicitly record coverage. Checking effective access permissions in systems with layered ACLs can be more complex than the `summarizeEffectiveAccess` function in the example.

Do not use the discovery pipeline as a backdoor to grant analysts view access to documents they are not permitted to open at the source. If content inspection is needed for governance, separate authorization and controls are required, and result visibility must be managed.

## 15. Verifying discovery coverage and quality

A "successful scan run" does not mean all documents were found or all sensitive content was accurately identified. Metrics and limitations must be recorded:

| Metric/check | Meaning | Signals requiring investigation |
| --- | --- | --- |
| **Inventoried sources / expected sources** | Completeness of repository inventory | Sources not yet authorized or lacking connectors. |
| **Files discovered by source/type** | Actual asset distribution | Abnormal spikes in exports/temp files after a release. |
| **Actual content scan rate** | Portion of content processed by parsers | Many files read metadata-only yet reported as fully scanned. |
| **PARTIAL/UNREADABLE files** | Detector blind spots | Many image scans, archives, or password-protected documents. |
| **Findings needing review rate** | Verification workload | Backlog leaving `PENDING_REVIEW` labels unhandled. |
| **Precision/recall on approved samples** | Content signal quality | Parser version changes increasing misses or false alerts. |
| **Files with unusually broad sharing** | Risk of readers exceeding purpose | `CONFIDENTIAL` files with public links or external recipients. |
| **Copies without an owner** | Accountability gap | Nobody responsible for deletion or granting permissions. |
| **Expired files or missing retention** | Risk of retention beyond need | Exports and staging files lacking expiry. |
| **Catalog update lag** | Do results reflect current source state? | Document permissions/deletions changed while labels and indexes remain out of sync. |

### Key test cases

1. PDF document with text pages and scanned pages: system clearly records which parts were read and which lack OCR.
2. ZIP containing sensitive documents and unsupported files: scanner enforces depth limits and does not assume the entire ZIP is safe.
3. File containing dummy emails in a guide: detector can raise a signal without automatically concluding it is a real customer record.
4. File containing dummy tokens with a test marker: system detects within detector scope without logging raw tokens.
5. Document switched from private to public link: sharing permission change is detected and triggers review.
6. Scanner job interrupted mid-run: catalog records `PARTIAL/INTERRUPTED`; temporary files are cleaned up by a sweeper.
7. User without content-read permission: cannot read full text from the catalog, index, or scanner snippets.
8. File deleted at source: index/cache are updated and backups are governed per lifecycle; full deletion is not reported without evidence.
9. New files added after a scan: incremental scanning or an appropriate review schedule exists; stale snapshots are not treated as current state.

Use **synthetic documents, test identifiers, and dummy tokens** in tests. If real samples must be used under a justified exception, they must be approved, restricted, and deleted per policy; do not pass their full text through inappropriate tools.

## 16. Practical scenario: distributed support documents

A retail enterprise discovers the following storage locations:

~~~text
support-drive:
  Invoice PDFs, ticket attachments, scanned vouchers
team-email:
  Customer emails, attachments, forwarding chains
analytics-staging:
  Full ticket CSV exports for quality inspection
search-index:
  Support document content excerpts
backup-archive:
  Snapshots of support-drive and email archive
test-repository:
  Subset of production documents copied to reproduce bugs
~~~

The security team is given the objective: **"Identify documents containing contact data, identity documents, or authentication secrets, and propose appropriate retention and sharing scopes"**. Some documents may contain all three types of information; some scanned files cannot yet have text extracted by current tooling.

### Requirements

1. Identify **sources, owners, permissions, and purposes** to record in the discovery plan.
2. Propose a **progressive scanning workflow** and how to mark unreadable files.
3. Describe what metadata should be recorded in the catalog **without copying original content**.
4. Classify the assets by content and context, noting cases requiring review.
5. Identify copies and sharing paths to address when a document must be deleted or have permissions revoked.
6. Specify controls for the scanner, OCR, logs, test environment, and external recipients.

### Reference solution guide

**Step 1 – Scope and authority.** Record `repositoryRef`, owner, document groups, user permissions, scanner permissions, and discovery purpose. Do not unilaterally scan personal mailboxes or out-of-scope folders. Scan results lacking permissions should be recorded as `NOT_SCANNED` or `ACCESS_DENIED`.

**Step 2 – Two-tier scanning.** First enumerate metadata, permissions, and copies; then inspect content within approved scope using appropriate parsers. For scanned files with unread pages or nested ZIPs exceeding limits, record `PARTIAL/UNREADABLE` with the reason and require review—never automatically treat them as "non-sensitive."

**Step 3 – Minimal catalog.** Store only `documentRef`, `sourceRef`, owner, format, sharing status, proposed label, finding types, confidence, coverage, `retentionPolicyRef`, and an authorized reference path. Do not store full emails, identification numbers, tokens, or uncontrolled snippets in the results table.

**Step 4 – Content-based classification.** Support files containing emails may require `CONFIDENTIAL` in the reference matrix; identity documents or tokens may require `RESTRICTED`. Masked files or files moved to test do not automatically drop in level. Aggregated data may be evaluated separately after inference-risk assessment.

**Step 5 – Handling copies.** The data map must include drives, emails, staging CSVs, indexes/snippets, archives, backups, and test repositories. If the source is deleted or permissions change, identify downstream targets to update/process per policy; record backup exceptions and retention obligations instead of claiming all copies have vanished.

**Step 6 – Remediation and verification.** Prioritize removing redundant CSVs, restricting sharing permissions, using synthetic data in tests, not logging document content, and auditing temporary OCR file paths. If real tokens are detected, execute the incident workflow, evaluate secret invalidation/rotation, and audit all places where the token may have been copied.

## 17. Self-assessment checklist

- Did I distinguish **document discovery, data inventory, classification, and data mapping**?
- Does the scan scope have a clear **purpose, permissions, owner, sources, and boundaries**?
- Did I account for **file servers, cloud storage, email, tickets, backups, tests, exports, logs, and temp files**?
- Is catalog metadata sufficient to **trace assets and sharing permissions**, without unnecessarily duplicating sensitive information?
- Are detector outputs treated as **signals with limited confidence and scope**, rather than automatic final conclusions?
- Are scanned, encrypted, embedded, unsupported, or unreadable files assigned **clear statuses**?
- When running OCR or content scanning, are **temp files, indexes, logs, providers, permissions, and retention** controlled?
- Are identical copies, versions, format conversions, excerpts, and backups distinguished?
- Are users permitted to view metadata but not content properly restricted from **snippets and search results**?
- Are sensitivity labels evaluated by **content and context**, not just filename, format, or environment?
- After discovery, is there a workflow for **minimization, review, sharing, retention, deletion, and exception handling**?
- Are there metrics on **coverage, unreadable files, scan errors, review backlogs, sharing permissions, and overdue copies**?

**Expected learning outcome:** learners can design a document discovery workflow in environments with unstructured data, select safe scopes and detection methods, record useful metadata without over-copying content, propose justified classifications, connect copies to a data map, and implement and verify access control, masking/redaction, retention, and deletion decisions across document stores, logs, copies, and test environments.
