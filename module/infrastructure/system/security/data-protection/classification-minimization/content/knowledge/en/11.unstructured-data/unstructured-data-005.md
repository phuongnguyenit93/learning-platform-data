# PDF and office files: classification, minimization, and data protection in documents

**PDF and office files** are documents such as `.pdf`, `.docx`, `.xlsx`, `.pptx`, and similar formats containing information as text, tables, images, charts, forms, notes, or embedded objects. They are typically categorized as **unstructured data** in data governance, even though well-defined structures such as XML, spreadsheets, PDF text layers, and metadata may exist inside the file.

This lesson belongs to the **Unstructured Data** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. Within this scope, learners must not only identify sensitive content on a document page, but also **inventory storage locations, assign classification labels, define purpose and sharing scope, minimize data before release, govern masking/redaction, retention, and deletion**, including copies in logs, caches, previews, backups, and testing environments.

> **Key point:** What is visible when opening a file is not necessarily all the data the file contains. Covering a line with a black rectangle, hiding a worksheet, or clearing content on screen does not reliably remove information from the actual file.

## 1. How do unstructured documents differ from database records?

With schema-bound data tables, applications typically know which columns hold `customer_id`, `phone`, and `address`. In documents, that same information can appear inside **paragraphs, screenshots, tables, annotations, footnotes, comments, file properties, or embedded files**. A contract file may contain multiple signers, account numbers, stamps, old versions, and appendices.

| Characteristic | Schema-bound data | PDF/Office file |
| --- | --- | --- |
| Data field boundaries | Usually clearly defined by schema. | Can span multiple paragraphs, pages, objects, or embedded files. |
| Finding sensitive info | Inspect by column, schema, value rules. | Combine text analysis, metadata, image/OCR, file structure, and review. |
| Reducing data before sharing | Projection, column/row filtering, aggregation. | Create an export with only needed content, true redaction, strip metadata and extra objects. |
| Copies | Replicas, ETL, events, exports. | Originals, edited versions, previews, thumbnails, OCR copies, exported PDFs, attachments, downloads. |
| Deletion and expiration | By key/record and related systems. | By file, version, path, derived copies, recipient storage, and backups. |

**"Unstructured" does not mean unclassifiable by machines.** Systems can still extract text, run DLP label scans, read Office structures, and attach metadata. However, automated detection is rarely complete, especially with scanned images, encrypted files, complex layouts, and data inferred from multiple parts.

## 2. Where information can be overlooked in PDFs

A PDF can contain **multiple information layers** beyond the printed page surface:

| Location/component | What can it contain? | Risk when sharing |
| --- | --- | --- |
| **Text layer** | Selectable, searchable, extractable text. | Content "covered" by shapes can still be copied or searched. |
| **Raster images** | Photos of documents, signatures, addresses, QR codes. | Scanning only the text layer misses text inside images without OCR. |
| **Annotations/comments** | Review notes, reviewer names, internal exchanges. | Sending drafts with comments that recipients do not need. |
| **Form fields** | Form field values, personal info, unflattened data. | Content may remain in fields even if rendered UI differs. |
| **Metadata / XMP** | Author, creating app, modification dates, project name. | Exposes identities, internal context, or file creation history. |
| **Embedded files** | Spreadsheets, images, XML, appendices, or embedded source files. | A "public" PDF may actually carry another sensitive document inside. |
| **Layers/optional content** | Content toggleable by layer or viewer configuration. | Less visible information can still be extracted. |
| **Incremental revisions** | Updates appended to the PDF per format mechanics. | Old data may remain in the file version unless properly removed. |
| **Digital signatures/document structure** | Verification info, certificates, signer names, signed scope. | Modifying the file can break signature verification; identifier data may be unintentionally exposed. |

### Scanned PDFs are not automatically safe

A PDF consisting of scanned photos typically **has no searchable text layer**, yet still carries full images of account numbers, ID numbers, medical records, or signatures. If OCR runs, a **derived text copy** can appear in memory, search databases, classification tools, or caches.

Conversely, an OCR-processed PDF with a text layer can retain hidden text behind scanned images. Release workflows must inspect **both the visual rendering and the text layer**, not just one of the two.

### Why drawing a black box is not redaction

If a black rectangle is placed **over** an account number in a PDF, the underlying text can still remain intact beneath it. Text selection tools, copy-paste, text extraction, or other operations can retrieve the value. **True redaction** must strip the covered content from the output file's data using an appropriate tool/mode, not merely change visual presentation.

After redaction, recheck **text layers, image regions, annotations, attachments, metadata, and recovery of old versions**. Never declare "definitely deleted" merely because a preview looks clean.

## 3. Hidden and redundant data in Microsoft Office

`.docx`, `.xlsx`, and `.pptx` files belong to document formats capable of holding multiple parts and metadata. Deleting content on one page or sheet does not necessarily sanitize other structures.

| Document type | Commonly overlooked places | Risk example |
| --- | --- | --- |
| **Word / DOCX** | Track Changes, comments, headers/footers, footnotes/endnotes, hidden text, document properties, custom XML, embedded objects. | A contract sent to a customer includes edited negotiation clauses or legal comments. |
| **Excel / XLSX** | Hidden/very hidden sheets, hidden rows/columns, named ranges, formulas, cached values, pivot caches, data connections, external links, notes/comments. | A report showing only total revenue has a hidden sheet containing per-employee salaries. |
| **PowerPoint / PPTX** | Speaker notes, hidden slides, comments, alt text, embedded files, data-linked charts, metadata. | A public slide deck includes speaker notes discussing unpublished plans. |
| **PDF** | Text layers, comments, form fields, annotations, embedded files, metadata, revisions. | A report covering account numbers with shapes still allows copying the text. |
| **Macro-enabled files** (`.docm`, `.xlsm`, `.pptm`) | Macro code and automated behavior depending on format/config. | Untrusted documents pose safety risks to environments opening them. |
| **Legacy/other formats** | Embedded structures and features vary by format/tool. | Current analyzers may read incompletely or skip content. |

**Note:** "Hidden" in Excel or PowerPoint is a visibility state, **not a security mechanism**. Anyone possessing the file and suitable tools can typically inspect the contents inside.

### Places outside what the author currently sees

- **Metadata:** author name, company, paths, template names, creation/modification timestamps.
- **In-file edit history:** unaccepted/unrejected tracked changes or unresolved comments.
- **Embedded objects:** spreadsheets inside slides, documents inside Word, chart source data, auxiliary files.
- **External links:** can expose internal paths, machine names, or connection configs; some links also trigger requests when opened.
- **Alt text and captions:** needed for accessibility yet may hold data not intended for publication.
- **Formulas and calculation caches:** a file displaying rounded numbers can still reveal underlying details via formulas/data sources.
- **Thumbnails/previews:** may reflect old pages or slides, creating a derived copy that must be checked per how the file was generated.

Not all of these structures exist in every file. The inventory task is to **identify which structures are actually present and potentially hold data needing protection**.

## 4. Assigning data categories and classification levels to documents

A single document can simultaneously contain **personal data**, **financial data**, **contractual data**, **trade secrets**, **authentication data**, and **published content**. The output file's classification label must be based on **actual content and impact if disclosed, altered, or unavailable**, not merely on the file extension or folder name.

Example **illustrative** classification policy:

| Document | Data categories | Example label | Rationale |
| --- | --- | --- | --- |
| Published product brochure | Commercial/Public content | Public for the approved version. | Content is cleared for public reading; drafts and source data may still carry different labels. |
| Signed customer contract | Personal + contractual + financial (if present) | Confidential. | Contains names, addresses, transaction terms, and signatures. |
| Payroll sheet with bank accounts | Financial + personal + HR | Restricted or equivalent high label. | Exposes financial information and employee privacy. |
| Internal total revenue report | Financial + business | Internal or Confidential depending on context. | Could reveal unpublished business figures. |
| Published statistical report | Aggregate data | Public **after review**. | Must check small groups, metadata, and publication authority. |
| Scanned verification ID file | Identity + personal, potentially highly sensitive | High label per policy. | Contains identification data and images needing strict control. |

### Do not label Public simply because it was converted to PDF

Converting a payroll table from `.xlsx` to `.pdf` does not lower its sensitivity. Similarly, removing names from a PDF may still be insufficient if case codes, amounts, addresses, dates, and context allow inferring the individuals involved.

If a file contains parts with different sensitivity levels, there are two paths:

1. **Keep the original file within a restricted scope** matching the most sensitive content per policy.
2. **Create a controlled derived copy** containing only the portion needed for sharing, reassess sensitivity after extraction/redaction, and approve it.

File label evaluation must account for **hidden content and embedded objects**, not just the first page.

## 5. What should the data inventory record for a PDF/Office file?

A **document register** can be part of the data inventory. Raw content does not need to be copied into the inventory table; sufficient metadata is needed to locate files, classify them, and manage purpose.

| Metadata field | Meaning | Example |
| --- | --- | --- |
| `asset_id` | Stable ID of the document/document set. | `contract_2026_042` |
| `document_type` | Scanned PDF, text PDF, DOCX, XLSX, PPTX... | `pdf_scanned` |
| `source` | Creator/system or upload channel. | Contract signing portal |
| `business_owner` | Who decides purpose and sharing permissions? | Contract Operations |
| `technical_owner` | Who manages the storage and processing platform? | Document Platform |
| `purpose` | Why does the file exist and require processing? | Contract execution/reference |
| `data_categories` | Present or potentially present data types. | Personal + Contractual |
| `classification` | Current label and review status. | Confidential / approved |
| `embedded_content` | Are there images, forms, embedded files, comments, revisions? | `attachments_review_required` |
| `locations` | Primary store and copies/previews/indexes/backups. | Object store, search index, backup |
| `recipients` | Authorized roles/recipients. | Authorized contract staff |
| `retention` | Basis, start trigger, duration/expiry action. | Per policy and applicable obligations |
| `deletion_process` | How removal works across stores, derivatives, and post-restore? | Workflow by asset ID and lineage |
| `version` / `lineage` | Which source spawned it, what transformations occurred? | `contract_2026_042_redacted_v1` |
| `evidence_ref` | Traces of scans, approvals, and verification. | Scan result and review IDs |

Sample document governance YAML (illustrative values):

```yaml
asset_id: contract_2026_042
file_type: application/pdf
document_class: contract
source_system: contract_portal
business_owner: contract_operations
technical_owner: document_platform
data_categories: [personal, contractual, financial]
classification:
  level: CONFIDENTIAL
  review_state: approved
purpose: "Store transaction records and support contract execution"
locations:
  primary: protected_document_store
  derivatives:
    - searchable_text_index
    - authorized_preview_cache
  backups: managed_backup_policy
allowed_recipients:
  - authorized_contract_staff
retention:
  basis: "Applicable policy and actual obligations"
  event_start: "Event defined in the record"
  disposition: "Delete/restrict/retain with justification"
lineage:
  parent_asset: null
  output_variants:
    - contract_2026_042_redacted_v1
review_triggers:
  - new_recipient
  - new_embedded_attachment
  - new_processing_purpose
  - retention_change
```

**Never store national ID numbers, account details, signatures, or document payloads inside inventory entries** just for examples. Those values belong in appropriately permissioned stores; the inventory needs only descriptions and references.

## 6. Building a data map for originals and derivatives

An uploaded file rarely stops at object storage. Pipelines often create **multiple derived copies** for viewing, searching, inspection, or sharing.

```mermaid
flowchart LR
    U["User / ingesting system"] --> IN["Upload gateway"]
    IN --> Q["Quarantine / format & safety checks"]
    Q --> ORG[("Permissioned original store")]
    ORG --> T["Controlled text extraction / OCR"]
    T --> IDX[("Search index / metadata")]
    ORG --> V["Render preview / thumbnail"]
    V --> CACHE[("Preview cache")]
    ORG --> R["Review and create minimized/redacted copy"]
    R --> OUT[("Approved export")]
    OUT --> EXT["Recipient / partner"]
    ORG --> BK[("Policy-governed backup")]
    IDX --> E["Delete/expire by lineage"]
    CACHE --> E
    OUT --> E
    BK --> E
```

Paths in the diagram indicate **places where data can exist** depending on architecture. Not every pipeline needs to generate OCR or thumbnails for every file by default.

For each edge, record:

- **What content:** full file, OCR text, preview pages, metadata, or minimized copy?
- **Who receives it:** which service, team, partner, or processing tool?
- **Why:** previewing, classifying, searching, signing, accounting, sharing, or investigating?
- **Sensitivity:** does it inherit the original's label; does sensitivity change after transformation?
- **How long copies persist:** what retention applies to caches, indexes, logs, temporary storage, and backups?
- **How it terminates:** when the original is deleted or permissions change, are derivatives invalidated/deleted accordingly?

**Lineage matters more than filenames.** `contract-final-v3-clean.pdf` does not prove the file was sanitized. Systems should use controlled IDs/versions and store transformation/approval evidence.

## 7. Safe and minimal file ingestion workflow

PDF/Office files from external sources are **untrusted inputs**, both in content and technical structure. Before admitting them into user-facing stores, design a controlled pipeline:

### Step 1 — Constrain right at the intake gate

Identify file types genuinely required for the purpose, and enforce limits on size, page count, file count, and upload permissions. Do not permit every format merely for convenience. Verify extension, MIME type, and actual structural signatures; **do not trust client-supplied filenames**.

If only transaction proof is needed, consider a schema-bound data API or confirmation form instead of forcing users to upload **an entire bank statement**.

### Step 2 — Quarantine untrusted files

Place files in a restricted **quarantine** zone without public direct URLs. Validate structure, bound decompression/parsing resources, handle errors, and record an upload ID. Restrict executing macros, active content, or opening in desktop apps with broad privileges.

Malware scanning helps yet **does not guarantee a file is completely safe**; encrypted/password-protected files or unreadable formats require a dedicated handling status rather than assuming "scan found nothing means safe."

### Step 3 — Extract and detect data

Analyze metadata, text layers, pages, tables, notes/comments/embedded objects, external links, and hidden content per supported format. Run OCR only with a clear purpose, as it creates an additional text copy that may hold sensitive information.

DLP tools and pattern matching can flag emails, ID numbers, account numbers, or financial indicators; evaluate **false positives and false negatives**, especially in images or context-heavy text.

### Step 4 — Decide labels and permissions

Determine data categories, classification, owner, purpose, recipients, retention period, and safeguards. When content cannot be inspected or information is lacking, **do not downgrade the label** just because scanning failed. Hold in a review queue or reject ingestion depending on policy.

### Step 5 — Generate the needed copy, not raw redistribution

If a consumer needs only two figures from an invoice, extract and verify **those two fields** instead of letting the whole team download the PDF. When a shareable document is needed, generate a new document excluding out-of-purpose data. Prefer an **allowlist export template** when feasible rather than trying to "black out everything" on the original.

### Step 6 — Verify and admit into permissioned storage

Test the output content (including metadata, hidden structures, text layer, images, and embedded files), reclassify if appropriate, approve the exact version, and only then share. Record lineage and restrict preview/OCR/temp copies per policy.

```mermaid
flowchart TD
    A["Receive PDF/Office file"] --> B["Check permissions, file type, size"]
    B --> C{"Can process safely within limits?"}
    C -- "No" --> Z["Reject / quarantine / manual review"]
    C -- "Yes" --> D["Quarantine, scan, and extract metadata"]
    D --> E["Analyze content + hidden data + OCR if needed"]
    E --> F{"Sufficient evidence to classify?"}
    F -- "No" --> Z
    F -- "Yes" --> G["Assign category, classification, owner, purpose"]
    G --> H["Remove/minimize data or generate export"]
    H --> I["Independently verify output and approve"]
    I --> J["Store and share within scope; track lifecycle"]
```

## 8. Purpose-based minimization: one file should not serve every recipient

For example, a business receives a **PDF invoice** containing name, address, tax ID, bank account number, product items, prices, and signatures. Different parties need different data:

| Recipient/purpose | Data genuinely needed | Minimization approach |
| --- | --- | --- |
| Transaction accounting | Voucher number, date, amount, tax type, and info required by applicable obligations. | Extract needed fields and store original voucher in a permissioned vault. |
| Reconciliation staff | Transaction ID, amount, currency, order reference. | Schema-bound reconciliation table; do not share full PDFs. |
| Customer care | Order code, processing status, amount if relevant to the inquiry. | Permissioned UI; withhold bank details if unnecessary. |
| Revenue analytics team | Date/period, product group, aggregated amounts. | Aggregated dataset; evaluate small groups. |
| Archival service provider | Data required to store per processing agreement. | Encryption, permissions, access limits, storage region, and retention. |
| Partner receiving summary | Specific lines and fields within contract scope. | Verified and approved minimized/redacted export. |

**Do not assume** all invoices share identical statutory retention rules or may always be deleted immediately. Distinguish the obligation to keep an original record from **avoiding duplicating that original for every consumer**.

### Prefer collecting schema-bound data when the goal is known

If only `invoice_number`, `date`, and `total_amount` are needed, consider a three-field input UI or extraction with review. Retaining raw files should occur only with valid purpose/evidence; uploading a file does not mean replicating it into the data warehouse.

## 9. Masking, redaction, anonymization, and format conversion

These techniques **cannot be substituted arbitrarily for one another**.

| Technique | Core meaning | Removes original data everywhere? |
| --- | --- | --- |
| **Display masking** | Shows only part of a value to the viewer. | No; the original usually remains in the system. |
| **True redaction** | Strips selected content from the **output** document using format-appropriate methods. | Only for the processed and verified output; does not delete sources, caches, or backups. |
| **Pseudonymization/tokenization** | Replaces identifiers with reference values; typically remains linkable. | No; usually still data needing protection per context. |
| **Anonymization** | Transforms data so individuals are no longer identifiable under applicable assessment. | Must assess re-identification risk; not achieved simply by dropping names. |
| **Selective extraction** | Pulls only needed fields/sections to build a new copy. | Significantly narrows sharing scope; source file still requires governance. |
| **Converting DOCX/XLSX to PDF** | Changes presentation format; may strip some editing features. | Does not guarantee removing all sensitive content, metadata, notes, or embedded files. |

### A verifiable redaction workflow

1. Identify **exactly which data types must be removed**, the scope, and the target audience.
2. Keep the source file in a permissioned location; create a **working copy** or new export.
3. Apply redaction that **truly removes content**, never using shapes, color-matching, or hidden text.
4. Remove comments, unresolved tracked changes, metadata, or embedded files **no longer needed by the recipient**.
5. Inspect **visible surfaces and extractable data**; for PDFs, check text layers, images, annotations, and internal revisions.
6. Perform independent verification if sensitivity is high; record results/IDs without storing sensitive excerpts in review reports.
7. Approve **the exact file/version** before sending; confirm channel and sharing duration.

**Do not claim every "Save as PDF" tool safely sanitizes documents.** Export settings, application versions, supported objects, and source content all affect the output. When digital signatures exist, editing/converting can invalidate signature verification; establish a business decision and store signed originals separately.

## 10. Checking Office files before sharing

### 10.1. Word: removing drafts and internal traces

For a `.docx` contract, review at minimum:

- Have displayed content and **Track Changes** been finalized per workflow?
- Are comments, reviewer names, notes, and hidden text needed in the shared copy?
- Do headers/footers, appendices, footnotes/endnotes, fields, and custom properties contain unpublished info?
- Are there embedded objects, external links, images, or other source files?
- After exporting to PDF, do sensitive text layers or metadata remain?

If a partner needs **the final signed version**, produce the exact approved version; do not send an open editable file full of legal comments and negotiation history out of convenience.

### 10.2. Excel: checking data not visible on the active worksheet

For `.xlsx` spreadsheets:

- Hidden/very hidden sheets, hidden rows/columns, named ranges, notes/comments, data validations, and embedded tables.
- Formulas, chart source data, pivot caches, external links, queries, and data connections.
- Sheets holding personal, financial, HR, or detailed source data even when the screen shows only summaries.
- Permissions to edit formulas or cells affecting published figures.
- Which fields can become a **separate summary report** instead of sharing a live workbook.

If recipients only need quarterly total revenue, generate **an export containing only the required results**. `Hide Sheet` or `Protect Sheet` does not remove data from distributed files.

### 10.3. PowerPoint: notes and embedded objects

For `.pptx` slides:

- Do speaker notes contain internal plans, customer data, or presenter-only comments?
- Do hidden slides and embedded files hold out-of-scope content?
- Could alt text, comments, metadata, external link paths, and original uncropped images leak info?
- Do PDF exports include notes or unintended parts depending on export options?
- Do figures placed on slides exceed authorized publication scope?

Create a **publication slide deck** from approved content; do not treat "hide slide" as preventing recipients from reading it.

## 11. OCR text and search engines expand data footprint

OCR, full-text search, semantic search, or AI assistants help locate content inside documents; at the same time, they can **replicate sensitive data** into places users do not directly see.

A pipeline can produce:

1. **Original** PDF or DOCX.
2. **Extracted text** including text inside images or forms.
3. **Index** holding tokens, snippets, metadata, page coordinates, and access permissions.
4. **Previews** or thumbnails.
5. **Chunks** or derived representations used for search.
6. **Logs** of parser errors, search results, or requests.
7. **Backups** of all the above.

### Classification must follow derived copies

If OCR extracts an account number from a Confidential scan, the OCR text **does not automatically become Public**. If a search index holds full text while only the original file store enforces endpoint permissions, users risk discovering sensitive snippets via search.

Required controls:

- **Inherit/reassess labels** on extracted text, indexes, chunks, and previews based on actual content.
- Enforce **consistent access permissions** across original files, search results, and previews.
- Index only the subset of fields/sections genuinely serving the purpose.
- Restrict sending content to third-party OCR/AI services; verify recipients, contracts, and retention.
- When a file expires or its permissions change, **remove or update corresponding derivatives**, including caches.
- Check for leakage via snippets, autocomplete, summaries, and logs.

**Technical limitation:** OCR can misread characters, scramble lines, or miss faint regions. Automated DLP can miss text in low-quality images or encrypted files. Never treat "no sensitive info detected" as definitive proof to publish data.

## 12. Metadata, access permissions, sharing links, and versions

### Read permission and sharing permission are distinct actions

Someone authorized to view a file for a task is not automatically authorized to **download originals, export PDFs, copy public links, or send to third parties**. Design permissions by role, asset, purpose, and action.

| Action | Required controls | Notes |
| --- | --- | --- |
| View content | Authentication, asset-level permissions, display scope. | Previews must also obey file permissions. |
| Download original | Separate download right if appropriate, audit logging. | Downloading creates a copy on the recipient's device. |
| Create minimized copy | Authorized selector of fields/sections and processing tools. | Never auto-assign a lower label without verification. |
| Publish/share externally | Approval, channel, recipient list, expiration. | "Unguessable" URLs do not replace authentication when restriction is required. |
| Edit/overwrite file | Version control, check signed documents. | Avoid silent edits to important evidentiary records. |
| Remove/delete | Authorization, valid basis, handling all controllable derivatives. | Must account for backups, indexes, and downloaded copies. |

**Expiring links** help bound access duration, yet do not delete already-downloaded files and do not replace revoking permissions when needed. Tokens in URLs/logs or misdirected links create risk; delivery channels and monitoring must be protected.

### Versioning

A document may have `draft_v1`, `review_v2`, `signed_v3`, `shared_redacted_v3`. Each version can have **different content, permissions, labels, signatures, and retention**. A version removed from the UI may still reside in version history.

Do not record only `filename: final.pdf`; track IDs, hashes/checksums for technical integrity if used, version, owner, effective date, and derivation source. Hashes help verify file identity yet **do not prove content was sanitized or cleared for sharing**.

## 13. Lifecycle, retention, and deletion of originals/derivatives

A file containing personal data may need retention for contracts, vouchers, or business obligations; previews, OCR copies, exports, or temporary files **do not necessarily share the same retention**.

| Copy type | Purpose | Lifecycle questions |
| --- | --- | --- |
| Approved stored original | Transaction record, evidence, or operations. | What is the retention basis and clock start trigger? |
| Drafts/revisions | Collaboration and review. | Still needed after the official version is finalized? |
| OCR text/index | Content search. | When the file is deleted/permissions change, how is the index purged or filtered? |
| Previews/thumbnails | Quick viewing. | Are TTLs and invalidation mechanisms appropriate? |
| Temp conversion files | Technical processing. | Cleaned up on error, timeout, or cancelled jobs? |
| Exported/shared files | Delivery to approved recipients. | Link expiry, server-side export cleanup, recipient retention? |
| DLP scan/logs | Diagnostics and control evidence. | Do logs store sufficient field/ID names instead of raw content? |
| Backups/snapshots | Incident recovery. | Duration, permissions, handling deleted data post-restore? |
| Dev/test fixtures | Testing. | Can synthetic files be used and expired right after tests? |

### Deletion requires lineage

A deletion/expiration request should start from **asset ID** and trace:

```text
Original document
  ├── OCR text
  ├── Search index entries
  ├── Previews / thumbnails
  ├── Review copies
  ├── Export files and download links
  ├── Temporary conversion outputs
  ├── Authorized recipient copies (per feasibility/agreement)
  └── Backups / snapshots (per retention policy)
```

Do not claim "completely deleted everywhere immediately" while recipient copies or immutable backups persist. Document **cleared targets, targets not immediately deletable, retention basis, expiry dates, and verification methods**, especially since restoring old backups could resurface removed documents.

When vouchers must be retained under valid obligations, restrict purpose/access rather than deleting everything immediately. That does not justify keeping unnecessary OCR files, previews, logs, or exports indefinitely.

## 14. Controlling logs, backups, and testing environments

### Safer logging: intentional metadata

Never write file content into parser error logs or traces. For upload/conversion diagnostics, minimal metadata usually suffices:

```json
{
  "event": "document_conversion_completed",
  "document_ref": "doc_42e8",
  "job_ref": "job_913c",
  "source_format": "docx",
  "output_format": "pdf",
  "scan_result": "reviewed",
  "elapsed_ms": 1420,
  "outcome": "success"
}
```

Even `document_ref` can link back to individuals; logs need restricted access and retention. Avoid recording raw extracted text, failed OCR fragments, attachments, or full request payloads in default logs.

### Backup and restore

Backups can retain both originals and pre-redaction drafts. When restoring:

1. Verify repository permissions and configurations after restore.
2. Reapply deletions/expirations, classification changes, and permission updates since the backup timestamp.
3. Verify indexes and caches do not serve stale content against policy.
4. Reconcile critical files and digital signatures where present; do not arbitrarily alter preserved evidentiary files.
5. Record verification completion evidence before returning the restored service to operation.

### Testing

Prefer **synthetic PDF, DOCX, XLSX, PPTX** with fake data preserving realistic structural test cases:

- PDFs with text layers, scanned images, and synthetic form fields.
- DOCX with comments/tracked changes and synthetic data in headers/footers.
- XLSX with hidden sheets, formulas, and synthetic pivot/linked data.
- PPTX with speaker notes, hidden slides, and synthetic embedded files.
- Corrupted, oversized, encrypted files, or features unsupported by parsers.

Do not copy real contracts, payroll tables, or customer records into test environments simply for examples. If an unavoidable exception follows an approved workflow, apply minimization, environment safeguards, expiration, and inventory tracking for the copy.

## 15. Technical design: generating purpose-safe PDF exports

A strong pattern is **generating publishable documents from required data** rather than exporting live operational files and trying to strip content piecemeal.

### Business example

Support needs to send a customer a **refund confirmation**. Source transaction data may hold card/token details, reconciliation notes, internal error codes, and handler details. The customer document needs only **order code, refund amount, currency, date, and verified status**.

An output data contract:

```json
{
  "document_type": "refund_confirmation",
  "order_reference": "ord_982",
  "refund_reference": "ref_31d",
  "amount_minor": 250000,
  "currency": "VND",
  "confirmed_at": "2026-11-30T06:00:00Z",
  "status": "CONFIRMED"
}
```

Data in the example is entirely synthetic. `amount_minor` requires an explicit minor-unit convention per currency and verified values from a trusted source.

### Pipeline pseudocode

```text
function generateCustomerRefundPdf(orderId, caller):
    authorize(caller, "download_refund_confirmation", orderId)

    refund = getVerifiedRefundSummary(orderId)
    assert refund.status == "CONFIRMED"

    allowed = {
        orderReference: refund.orderRef,
        refundReference: refund.ref,
        amount: formatMoney(refund.amountMinor, refund.currency),
        confirmedAt: refund.confirmedAt,
        status: refund.status
    }

    document = renderApprovedTemplate("refund_confirmation_v1", allowed)
    validateOutput(document, expectedFields=allowed.keys)
    assert noUnexpectedEmbeddedContent(document)
    assert noUnexpectedMetadata(document)

    assetId = registerDerivedDocument(
        source=refund.reference,
        purpose="customer_refund_confirmation",
        classification=approvedClassification,
        retention=approvedRule
    )

    return protectedDownload(assetId, caller)
```

This is **illustrative pseudocode**, not code guaranteeing a secure PDF. `validateOutput` must be implemented with real checks suited to the rendering library and output format. Ensuring accurate downloader identity, avoiding untrusted value injection, and preventing accidental metadata insertion remain system responsibilities.

**Advantage of allowlist template generation:** reduces the chance of comments, hidden sheets, tracked changes, or embedded objects from source files leaking into outputs. Still, templates and generated metadata/artifacts must be reviewed.

## 16. Test plan and acceptance criteria for PDF/Office

A test plan should combine **positive cases** (expected shared data present) and **negative cases** (no out-of-purpose content leaked).

| Case | What to test | Expected outcome |
| --- | --- | --- |
| PDF covered with shapes | Extract text and inspect covered content. | Detects failed redaction; blocks publication. |
| Scanned PDF with ID numbers in image | Combine image/OCR scanning and review as needed. | Does not treat "empty text extraction" as safe. |
| PDF with embedded files | Inventory and evaluate embedded attachments. | Does not release if attachment exceeds sharing scope. |
| DOCX with Track Changes/comments | Inspect revisions and comments. | Shared copy contains no internal history beyond purpose. |
| XLSX with very hidden sheet | Parse workbook structure. | Does not send raw file if sheet holds sensitive data. |
| PPTX with speaker notes | Inspect notes and hidden slides. | Published copy does not inadvertently include internal notes. |
| Export DOCX/XLSX to PDF | Inspect text, images, metadata, and output layout. | Does not assume conversion strips protected data. |
| Password-protected file | Handle restricted scan capability. | Routes to review/reject per policy; never "auto approved." |
| Source permissions changed or deleted | Check previews, indexes, caches, links. | Derivatives updated/deleted per workflow. |
| Old backup restored | Verify deletion status and published copies. | Does not serve stale copies violating policy upon restore. |
| Unauthorized user downloads original | Test server-side authorization, not just UI. | Access denied directly at the server. |
| Parser/converter error logs | Inspect log fields and exception content. | No raw file content or secrets exposed. |

**No single regex or OCR tool suffices to prove every file is clean.** For high-impact data, combine human review, appropriate tooling/formats, and verification of **the actual outgoing output copy**. Outputs must be retested after every converter or template update.

## 17. Anti-patterns that commonly cause data leaks

**"A PDF contains only what the eye can see."** False: text layers, annotations, form data, attachments, and metadata exist. Black-box overlays can still expose text.

**"Converting DOCX to PDF removes all edit history."** Cannot be assumed without verifying content, export settings, comments/metadata, and accompanying objects.

**"Hiding a sheet or slide equals access control."** Hidden sheets/slides do not protect data once a recipient possesses the file.

**"OCR'd data is just metadata."** OCR text can contain all personal data and secrets from the source image; it must be classified and restricted like a data copy.

**"DLP scan found nothing, so it's Public."** Scans, encryption, or unsupported formats can cause tools to miss content. Public decisions require purpose, publication authority, and review evidence.

**"A secret link is secure enough."** Links can be forwarded, logged, guessed, or leaked. Restricted documents require proper authorization and link lifecycle governance.

**"Deleted from object storage means we're done."** Indexes, previews, OCR, exports, old versions, partners, and backups may still retain data. Data maps and lineage are required.

**"Keep originals in every environment for easier debugging."** Production copies in staging and personal machines expand risk. Prefer synthetic fixtures and minimal data.

**"Deleting all PDFs immediately is maximum minimization."** Some records must be kept for obligations/contracts. Minimization must distinguish **originals required to retain** from **temporary or redundant copies**, preserving evidence properly.

## 18. Case study: sharing payroll and contracts with partners

**Hypothetical scenario:** an enterprise has two files:

- `payroll-2026.xlsx` containing per-employee salaries, payout bank accounts, total cost formulas, a hidden sheet with HR records, and an external connection updating data.
- `vendor-contract.docx` containing approved terms, plus Track Changes, negotiation comments, and an embedded PDF appendix with personal contact details.

The business team needs to **send total salary cost by department** to a consulting firm, and **send the approved contract** to the vendor. Someone suggests simply hiding the bank-account sheet, converting the DOCX to PDF, and sending both via unauthenticated sharing links.

### Learner tasks

1. Identify data categories and classification labels **of the sources**. Should either file be treated as Public? Why?
2. Inventory at least five places where data can exist: original file, versions, exports, previews, caches, logs, backups, partners...
3. Propose a purpose-aligned **minimization** plan for the payroll file; if only department totals are needed, are names or bank accounts needed?
4. Propose a sanitization/verification workflow for the shared contract, covering Track Changes, comments, metadata, embedded files, and post-export PDF content.
5. Describe access controls, approvers, link expiration, retention, and incident response if mis-sending is detected.
6. Propose at least four tests to detect hidden data or leaks from derived copies.

### Suggested solution guide

- Source payroll may contain **Financial + HR + Personal data**, requiring a high protection label per policy. The contract may contain contractual, commercial, and personal info; it cannot be marked Public simply because it is shared with one partner.
- For total-cost consulting, **create a new dataset/report** with only department names and totals if approved; check if small departments could reveal individual salaries, grouping if needed. Never send the source workbook.
- The shared contract must have its version locked, edit history and comments resolved, embedded appendix stripped or reviewed, metadata checked, and an approved PDF exported. After export, verify text/images and file structure, not just rendered pages.
- Sharing rights are granted to the specific partner/personnel by purpose and duration; store originals in a protected vault, track exports, and maintain revocation procedures within feasible bounds.
- Test for hidden sheets/connections, comments/tracked changes, embedded PDFs, text extraction after masking or conversion, metadata, and unauthenticated link access.
- If a leak is detected, halt sharing within controllable bounds, assess sent/downloaded data, notify accountable owners, and trigger appropriate incident response. Never claim removing a link revokes downloaded copies.

**Self-assessment point:** A strong answer identifies **exact version/exact recipient/exact needed data**, while highlighting copies generated beyond the original file and how to restrict/handle them.

## 19. Pre-publication or pre-sharing review checklist

- [ ] Defined the specific **purpose** for receiving, storing, converting, and sharing the document.
- [ ] File has an approved **owner, data categories, classification level, and recipients**.
- [ ] Inspected **visible and hidden content** per format: metadata, comments, revisions, embedded objects, hidden sheets/slides.
- [ ] Scanned PDFs processed as needed; empty text extraction is not treated as safety proof.
- [ ] If redaction is needed, used **true content removal** and verified the output rather than shape overlays.
- [ ] Considered **creating an extracted/allowlist copy** instead of sending the original when only part of the content is needed.
- [ ] Safe boundaries enforced when ingesting untrusted files, including malformed, unusual, or encrypted files.
- [ ] Previews, OCR, indexes, temp files, logs, exports, downloads, and backups tracked in the appropriate data inventory/data map.
- [ ] Access, original download, publishing, edit, and deletion permissions separated by need.
- [ ] Assessed **re-identification** risk of aggregated or minimized copies.
- [ ] Defined retention/expiry by purpose and obligation; no indefinite retention across all derivatives.
- [ ] Workflow exists to update permissions/delete derivatives when the original changes or is no longer cleared for sharing.
- [ ] Real personal/financial data excluded from test files when synthetic data meets the goal.
- [ ] Tests and evidence cover **the exact final file version sent**, not just the source prior to conversion.

**Conclusion:** PDF and office files can contain far more data than what is rendered visually, and OCR, conversion, previewing, searching, or sharing can spawn unexpected copies. Effectively protecting unstructured data requires **inventorying hidden content and derivatives, classifying by actual content, limiting data by purpose, verifying redaction, enforcing permissions, and managing retention/deletion across the entire document lifecycle**.
