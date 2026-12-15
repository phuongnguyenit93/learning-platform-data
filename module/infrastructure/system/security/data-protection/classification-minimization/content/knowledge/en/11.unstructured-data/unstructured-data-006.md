# Images and OCR: Classifying and minimizing data in images and extracted text

> **Chapter:** Unstructured Data  
> **Scope:** Designing classification and data minimization controls when systems ingest images, scan documents, run OCR, extract attributes, share results, and manage copies from upload through retention, deletion, logs, backups, and testing environments.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **source images**, **image metadata**, **OCR-recognized text**, **text region coordinates**, **structured data fields**, and other derived copies.
2. Explain why personal/sensitive data can exist in **pixels, written text, image backgrounds, EXIF, thumbnails, temporary files, and inferred results**, not only in a database column.
3. Design an OCR workflow following the principle of **collecting, extracting, storing, and sharing only data sufficient for a defined purpose**.
4. Distinguish **visual hiding**, **masking**, **true redaction**, **cropping**, **metadata stripping**, and **source data deletion**.
5. Propose mechanisms to detect sensitive info, handle OCR confidence, evaluate errors, and route uncertain cases to permissioned review.
6. Build controls for uploads, image processing, external OCR services, object storage, logs, caches, queues, backups, derived documents, and test data.
7. Define API contracts, metadata/lineage, retention schedules, tests, and metrics to verify the image/OCR data lifecycle.

## 1. Images and OCR in data protection

An **image** can be a camera photo, scanned identity document, screenshot, invoice, delivery slip, handwritten form, medical image, or device capture. Data in images is typically **unstructured**: understanding its content requires analyzing visual regions, text, objects, or context.

**OCR (Optical Character Recognition)** converts visible characters in an image into machine-processable text. Many systems also combine text-region detection, layout analysis, table/cell recognition, document-type classification, and mapping text to business fields.

For instance, uploading a delivery slip photo may reveal **tracking number, delivery timestamp, recipient name, phone number, address, signature, and background objects**. Yet the purpose might only be **verifying a single tracking number**. Running full-page OCR, writing all text into a database, and sending it to another service can create massive unnecessary personal data.

Core point: **OCR does not automatically make data less sensitive.** It can create an additional copy in a form far easier to search, copy, correlate, and analyze than the original image. Therefore, controls must cover **both the source image and all derivatives**.

### 1.1. Distinguishing data artifacts

| Component | Example | Risks to evaluate |
| --- | --- | --- |
| **Raw image** | Full photo of document and background | Sensitive text, faces, addresses, objects, or location clues |
| **File metadata** | EXIF GPS, device, capture time, filename | Exposes location, time, device, or identifiers |
| **Thumbnail / preview** | Small image generated for list views | May still allow reading text or identifying people |
| **OCR text** | Recognized lines of text | Easily searchable; flows across APIs, logs, and analytics |
| **OCR regions** | Bounding boxes and text coordinates | Can pinpoint regions holding sensitive data in an image |
| **Structured extraction** | `trackingRef`, `deliveryDate` | Fewer fields yet still potentially linkable to individuals |
| **Classification labels** | `personal.contact.phone`, `restricted` | Metadata itself can reveal document content category |
| **Derived decision** | `documentValid=true` | May allow inferring personal status or business outcome |
| **Operational artifacts** | Caches, job results, logs, retries, DLQs, dumps | Auxiliary copies often forgotten in deletion policies |

Treat every artifact as a **data asset** with an owner, purpose, permissions, and appropriate lifespan; do not assume every asset shares identical permissions and retention simply because it came from one OCR job.

## 2. Why do images differ from structured data?

A `phone_number` column in a database has a clear schema. In an image, a phone number can sit in a document corner, on a screen, on a sticker, in handwriting, or inside a QR code. Sensitive content may also be non-textual: **faces, signatures, photos of children, background locations, barcodes, medical imagery**.

| Characteristic | Structured data | Image/OCR |
| --- | --- | --- |
| Field location | Fixed columns, keys, schema | Dynamic visual regions, varying layouts |
| Extraction accuracy | Governed by input validation | OCR can misread characters, miss text, or merge lines |
| Field-level control | Direct projection/selection | Requires detection, cropping/redacting, or conditional extraction |
| Hidden attached info | Less format-dependent | EXIF, thumbnails, layers, sidecars, embedded text |
| Non-text data | Not the primary object | Faces, signatures, screens, symbols |
| Generated copies | ORM/caches/exports | Raw image, processed copies, OCR text, previews, crops, embeddings |
| Control failures | Misconfigured field | Sensitive regions undetected or redacted at wrong coordinates |

**Design rule:** never rely on OCR results to conclude an image contains no sensitive data. OCR may fail on blurry or handwritten text; nor does it adequately detect faces, signatures, or non-text clues.

## 3. Processing purpose dictates whether images and OCR are needed

First state the business purpose, then decide whether receiving an image, full-page OCR, storing text, or keeping originals is actually necessary.

Examples:

| Purpose | Minimal data likely sufficient | Should not process by default |
| --- | --- | --- |
| Verifying a tracking number | Reference code and match status | Full name, phone, address on the slip |
| Checking invoice total amount | Voucher number and total per verification rules | Every line item and buyer details if unneeded |
| Extracting expiry date on a product label | Label region and target date | Background or unrelated objects outside the label |
| Verifying identity docs per valid workflow | Truly required fields and approved evidence | Extracting/copying all regions just because OCR runs |
| Full-text search on internal documents | Text subset cleared for indexing | Documents/sections with restricted info or excluded regions |
| Detecting sensitive content before sharing | Classification labels, risk region locations, review outcome | Indefinitely storing full raw OCR and scans just to say "contains PII" |
| Generating previews | Processed small image per policy | Thumbnails carrying unredacted info from originals |

If the purpose only needs a **standard text code**, uploading an image and running OCR may be unnecessary altogether. When OCR is needed, you can OCR **only the region required for the task**, without cropping out context essential for accuracy verification.

### 3.1. Different purposes, different retention

Using an image for a one-time check does not automatically justify keeping the image forever. Some business processes carry obligations to keep original vouchers; in such cases, identify **the source of the requirement, which copy to keep, retention period, and permissions**. An obligation to retain the original image does not grant every consumer, logger, or test environment permission to keep copies.

## 4. Inventorying image and OCR assets across the full lifecycle

An inventory for unstructured data must record **origin, transformations, and destinations**.

```mermaid
flowchart TD
    A[Client / device / scanner] --> B[Ingress: authenticate, validate file, verify purpose]
    B --> C[(Controlled temporary image store)]
    C --> D[Preprocess: rotate, crop, filter metadata]
    D --> E[OCR / document analysis]
    E --> F[Text + text regions + confidence]
    F --> G[Detect sensitivity / apply policy]
    G --> H[Extract minimal business fields]
    H --> I[(Permissioned & retention-governed result store)]
    G --> J[Authorized review if uncertain]
    I --> K[Authorized consumer]
    E --> L[Minimal telemetry / job metadata]
    C --> M[Delete/retain source per policy]
    F --> N[Delete/retain derivatives per policy]
```

Real systems also have **previews, temp directories, GPU/CPU workspaces, object versions, file exports, search indexes, retry queues, DLQs, model-provider logs, and backups**. These locations must appear in the inventory or be documented as visibility gaps needing review.

### 4.1. What governance metadata should be stored?

| Attribute | Synthetic example | Meaning |
| --- | --- | --- |
| `asset_id` | `image://prod/delivery/IMG-DEMO-01` | Asset identifier containing no real person info |
| `asset_kind` | `raw_image`, `ocr_text`, `preview`, `derived_field` | Distinguishes forms and handling modes |
| `source` | `delivery_proof_upload` | Collection source |
| `purpose_id` | `TRACKING_REF_VERIFICATION` | Approved purpose |
| `data_categories` | `personal.contact`, `transaction.reference` | Identified information types |
| `classification` | `confidential` / `restricted` per policy | Contextual sensitivity level |
| `owner` | `delivery_data_owner` | Accountable owner |
| `parents` / `transforms` | `raw_image → OCR → trackingRef` | Derivation lineage |
| `recipients` | `shipment_verification_service` | Authorized consumers |
| `retention_policy_ref` | `approved_document_lifecycle` | Retention schedule and exceptions |
| `observed_at` / `review_state` | Timestamps, verification status | Evidence quality |

Do not embed raw OCR text or real ID photos into the catalog just for labeling; store metadata, references, and necessary evidence only.

## 5. Hidden sensitive data in images: content, metadata, and backgrounds

### 5.1. What do pixels contain?

A delivery slip photo can contain:

- Reference code for reconciliation.
- Recipient's name, phone number, and address.
- Signature or photo of a bystander.
- QR/barcodes encoding strings beyond visible text.
- An underlying sheet or background object with sensitive text.
- Processed system information shown on a photographed screen.

OCR may read many text blocks the business never intended to collect. Decoding QR/barcodes is itself another extraction step that can surface extra sensitive data; do not automatically decode every code when it does not serve the purpose.

### 5.2. File metadata and auxiliary data

An image file can carry EXIF and other metadata such as device, capture time, GPS coordinates, orientation, processing software, or author details. Filenames and object keys can also hold case numbers, full names, or birth dates.

Some image/document formats also contain **embedded thumbnails, layers, pre-edit images, sidecars, embedded text, or annotations**. A PDF built from images can retain both a text layer and original images.

**Covering text on a preview does not mean metadata, thumbnails, or text layers were removed.** When sharing redacted outputs, inspect the actual export format and accompanying components.

### 5.3. Classification by combined dataset

An image combined with address, capture timestamp, and recipient may be more sensitive than each piece alone. Evaluate the possibility of:

- directly identifying or linking to other records;
- inferring location, schedule, or personal status;
- misusing documents, signatures, or likenesses;
- impacting children or vulnerable individuals;
- reconstructing data from OCR text, bounding boxes, and source files.

Do not downgrade a label because "names were removed" if ID numbers or multiple linkable signals remain.

## 6. Minimal pre-OCR processing pipeline

Before extracting text, systems should enforce a **file and purpose gate**.

1. **Authentication/authorization:** who is uploading, for which resource, and does workflow state permit it?
2. **Purpose definition:** which fields in the image are needed and which consumer will use them?
3. **True format validation:** match declared MIME against file content/signature; allow only supported file types.
4. **Resource limits:** cap file size, resolution, page count, nesting depth, decompression ratio, memory, and execution timeout to prevent overload.
5. **Safe file handling:** use updated libraries, proper sandboxing, risk-based malware checks; never execute embedded content.
6. **Metadata minimization:** strip or protect unneeded metadata without destroying info needed for retained vouchers.
7. **Purposeful preprocessing:** rotate, deskew, crop needed regions; record image transforms explicitly before mapping OCR coordinates.
8. **TTL-bound temporary storage:** restrict permissions and delete temp files per job outcome; never write raw uploads to access logs.

**Note:** cropping and image enhancement can erase important context or shift data coordinates. For documents needing original verification, separate the retained source record from working copies under an approved rule.

### 6.1. Purpose-bound upload contract example

```json
{
  "requestRef": "REQ-DEMO-021",
  "documentType": "DELIVERY_PROOF",
  "purposeId": "TRACKING_REF_VERIFICATION",
  "expectedFields": ["trackingRef"],
  "processingMode": "FIELD_EXTRACTION"
}
```

This synthetic payload describes only **processing intent**. The server must independently verify allowed purpose based on actor, resource, and workflow; never treat client-supplied `expectedFields` as authority to extract arbitrary sensitive fields.

## 7. OCR is neither classification nor validation

Distinguish the layers:

| Step | Input | Output | Common errors |
| --- | --- | --- | --- |
| **Text detection** | Image pixels | Candidate text regions | Misses small, tilted, low-contrast text |
| **Text recognition/OCR** | Text regions | Character strings | Confuses `0/O`, `1/I`, Vietnamese diacritics, or handwriting |
| **Layout understanding** | Text boxes, image structure | Lines, columns, tables, key-value pairs | Merges wrong lines; pairs amounts with wrong labels |
| **Sensitive-data detection** | OCR text + context + image | PII/sensitive groups and locations | Misses or falsely flags patterns |
| **Field extraction** | Analyzed content | Tracking ID, date, voucher number... | Picks wrong field when similar values appear |
| **Business validation** | Extracted values | Valid/invalid/needs review | Valid format yet belongs to wrong record |
| **Policy enforcement** | Labels, purpose, permissions, context | Filtering, masking, denying, retaining/deleting | API/log/export paths bypassing enforcement |

For instance, OCR returning a string like `TRK-000012` **does not prove** it is the transaction's valid tracking ID. Validate format, reconcile against the business system, and enforce permissions. Likewise, high OCR confidence does not authorize out-of-purpose usage.

### 7.1. Vietnamese OCR and real-world photos

Sources of error include Vietnamese diacritics, unusual fonts, handwriting, faded receipts, curved text, shadows, rotation, poor lighting, or multilingual pages.

An OCR engine's **confidence score** is typically a model-specific technical indicator; **do not assume it is a calibrated character-accuracy probability**. Auto-processing thresholds must be evaluated on representative datasets per document type and error impact.

For critical decisions, when confidence is low or data conflicts, return `REVIEW_REQUIRED` rather than guessing or auto-filling fields.

## 8. Designing region-based OCR and minimal field extraction

Suppose only a **tracking number** is required. Prefer recognizers scoped to known document layouts instead of running full-image OCR and storing every line.

```text
Uploaded image
  -> verify document type and reference-code region location
  -> read region likely containing the code
  -> validate pattern + reconcile against authorized order
  -> return trackingRef / MATCH / REVIEW_REQUIRED
  -> delete or retain working document per policy
```

**Do not treat cropping as a guarantee against PII:** the code region may overlap names/addresses on unusual layouts; grabbing the wrong region can cause workflow errors. Test diverse samples, detect unexpected layouts, and escalate to review when uncertain.

### 8.1. Extraction output example

```json
{
  "requestRef": "REQ-DEMO-021",
  "documentRef": "DOC-DEMO-012",
  "extraction": {
    "trackingRef": "TRK-DEMO-001"
  },
  "validation": "MATCH",
  "reviewStatus": "AUTO_VALIDATED"
}
```

Text coordinates and confidence scores can help testing or review, yet **do not need to be sent to every consumer**. Reference codes can still link to transactions and individuals, so access controls remain necessary.

### 8.2. Purpose-controlled pseudocode

```text
function verifyTrackingFromImage(actor, shipment, uploadedFile):
    authorize(actor, "verify_tracking", shipment)
    assertWorkflowAllowsVerification(shipment)

    file = validateAndStoreTemporarily(uploadedFile)
    classification = classifyDocumentTypeWithReviewState(file)

    if classification.documentType != "DELIVERY_PROOF":
        return REVIEW_REQUIRED

    region = locateTrackingRegion(file)
    if region is uncertain:
        return REVIEW_REQUIRED

    candidate = ocrOnlyRequiredRegion(region)
    if candidate is uncertain or not matchesTrackingFormat(candidate):
        return REVIEW_REQUIRED

    match = compareWithAuthorizedShipment(candidate, shipment)
    recordMinimalAudit(actor, shipment, match)
    enforceSourceAndDerivativeRetention(file, candidate)

    return minimalVerificationResponse(match)

# Never log raw images/OCR text. Failure paths need cleanup and controlled retry.
```

This is a design illustration, not a runnable OCR library. Cleanup must run across exceptions, retries, and timeouts; never let failure paths retain temporary files longer than success paths.

## 9. Detecting sensitive info in images and OCR text

Multiple signals can be combined:

| Signal | Example | Limitations |
| --- | --- | --- |
| OCR text patterns | Emails, phone numbers, ID-like strings | High false positives/false negatives; OCR character errors |
| Field names and layout | "Recipient," "Address," "ID No." | Forms change and labels may be absent |
| Document type | ID cards, lab test slips | Document type does not specify content of every region |
| Computer vision (CV) | Faces, signatures, barcodes | Error-prone; must evaluate permissions and image-processing purpose |
| Metadata | EXIF GPS, timestamps, author | Can be stripped or altered; inconclusive alone |
| Domain knowledge/owner review | Business flows, approved sensitivity levels | Must be maintained as document types evolve |
| Source lineage | Image derived from a Restricted doc | May need to inherit source label and evaluate transforms |
| Consumer context | Internal verification vs. public release? | Identical content carries different risk per audience |

**Scanning OCR text alone is insufficient for non-text data.** If images contain human faces, signatures, medical imagery, or background location clues, corresponding detection/assessment measures are required.

### 9.1. False positives, false negatives, and uncertain regions

- **False positive:** a SKU code flagged as an ID number; may block operations unnecessarily.
- **False negative:** a handwritten phone number missed by OCR slips past controls during sharing.
- **Wrong region:** tooling masks a predicted box while the real sensitive number sits elsewhere.
- **Layout mismatch:** text from two cells merged wrongly leads to wrong decisions and mislabeling.
- **OCR hallucination-like errors:** recognizer inserts/alters characters absent from the image; outputs must be treated as fallible inferred data.

For sensitive documents, options include **blocking automated export**, requiring permissioned review, or exposing only low-detail outcomes; never assume "nothing detected" means safe for public release.

## 10. From classification labels to policy decisions

Source images and derivatives can be labeled across multiple dimensions:

| Attribute | Example | Meaning |
| --- | --- | --- |
| `data_category` | `personal.contact.address` | Detected content type |
| `sensitivity` | `confidential` or `restricted` | Protection tier per organizational taxonomy |
| `purpose_id` | `TRACKING_REF_VERIFICATION` | Defined processing purpose |
| `processing_stage` | `raw_upload`, `ocr_text`, `derived_result` | Distinguishes derivative stage |
| `review_state` | `proposed`, `confirmed`, `needs_review` | Decision reliability |
| `allowed_recipients` | `shipment_verification_service` | Conditional consumers |
| `retention_rule_ref` | `document_workflow_lifecycle` | Retention/deletion schedule |
| `parent_asset_id` | Source image that produced OCR | Traceability and synchronized lifecycle handling |

When an OCR region is labeled sensitive, policy can **keep the raw image inside an authorized zone**, block whole-image export, or allow consumers to see only a verified reference code.

Do not assume that because the final output has one field, every raw image/OCR copy in the pipeline automatically drops to public. Conversely, an evaluated aggregate or derivative need not always retain the highest label forever; downgrades require evidence on re-identification risk and retrievability.

## 11. Masking and redaction on images: critical distinctions

### 11.1. Visual masking

A UI drawing a black rectangle over a phone number on a canvas may **hide only at the presentation layer**. If the browser still downloads the raw image via URL, users can open the raw file. Secure mechanisms must ensure **API endpoints and served files** genuinely restrict fields/images per permission.

### 11.2. True redaction

**Redaction** removes unauthorized content from the released copy. For raster images, the standard approach replaces pixel regions directly and re-encodes a new image free of old pixels, while checking metadata and auxiliary files. For PDFs/layered formats, ensure text layers, annotations, thumbnails, and embedded objects no longer disclose data.

**Implementation note:** never just add an overlay or comment atop original data; some blur/pixelation methods still leave recoverable cues. Released copies must be tested to confirm redacted info **cannot be read or recovered under an appropriate threat model**. Never claim a single algorithm wipes every content type across all formats.

### 11.3. Cropping vs. redaction

| Technique | Useful when | Limitations |
| --- | --- | --- |
| **Crop** | Only a code/date region on the image is needed | May lack context or still hold PII inside the crop |
| **UI mask** | Low-privilege roles view a masked rendition | Raw image may still download to the client |
| **Raster redaction + re-encode** | Releasing an image stripped of sensitive areas | Requires verifying exact regions, metadata, and original copies |
| **PDF redaction** | Multi-layer/text documents | Must remove content from all relevant layers, not just visual display |
| **Metadata stripping** | GPS/device info unneeded for sharing | Does not remove sensitive text or shapes in pixels |
| **Text redaction** | Consumer needs only filtered OCR text | Does not protect the source image if still shared |
| **Tokenization** | Reconciliation via references instead of identifiers | Mapping tables can still link back |
| **Deletion** | Source/derivative purpose ended with no valid hold | Must check backups, caches, exports, and other copies |

### 11.4. Workflow to generate a redacted copy

```mermaid
flowchart TD
    A[Source image in protected zone] --> B[Detect regions to cover via OCR + CV + metadata]
    B --> C{Regions and policy sufficiently certain?}
    C -->|No| D[Review by authorized person]
    C -->|Yes| E[Generate independent redacted copy]
    D --> E
    E --> F[Re-encode; strip unneeded metadata/layers]
    F --> G[Re-verify released copy]
    G --> H{Passed verification?}
    H -->|No| D
    H -->|Yes| I[Release per permissions and purpose]
    I --> J[Apply separate retention for raw and redacted]
```

Adding a **re-OCR step on the masked copy** can catch leftover text, yet does not prove all non-text sensitive info is gone. Test across formats, risk levels, content types, and faint/hard-to-detect areas.

## 12. Coordinate semantics and mis-redaction bugs

OCR typically returns bounding boxes in **the coordinate space of the image at recognition time**. If the image was rotated, perspective-corrected, resized, or cropped, boxes do not automatically match original image coordinates.

Example:

```json
{
  "pageRef": "PAGE-DEMO-01",
  "sourceDimensions": {"width": 1600, "height": 1200},
  "transformRef": "ROTATE_CROP_DEMO_V2",
  "regions": [
    {
      "label": "personal.contact.phone",
      "box": [400, 210, 260, 48],
      "coordinateSpace": "PROCESSED_IMAGE",
      "reviewState": "NEEDS_VERIFICATION"
    }
  ]
}
```

Here `box` illustrates `[x, y, width, height]` coordinates, which cannot be applied directly to the original image if `transformRef` altered coordinates. A redaction pipeline must:

1. Record dimensions, rotation, and transforms affecting coordinates.
2. Explicitly track whether a box belongs to the **source image** or **preprocessed image**.
3. Accurately invert coordinate transforms or redact directly on the image in the same coordinate space.
4. Test edge-adjacent areas, skewed text, long strings, multi-page images, and multi-match cases.
5. Verify the exported file retains no underlying layers or original leaks via alternate URLs.

An offset of a few pixels can expose partial characters; this is why **visual verification and diverse sample testing** are essential when releasing redacted documents.

## 13. Task-appropriate access to images and OCR text

Purpose must dictate who sees **raw images**, who sees **full OCR text**, who sees only **extracted results**, and who can **edit/approve outcomes**.

| Actor | Typically needed information | Controls |
| --- | --- | --- |
| User uploading their own copy | File receipt status and related transaction result | Resource-scoped access; no viewing others' files |
| Code verification service | Extracted code or match result | Service-to-service auth; minimal-field DTO |
| Assigned reviewer | Regions needing confirmation; source copy within case scope | Case-scoped permissions, expiration, audit metadata |
| General support staff | Request ID, status, error code | No ID photos or full OCR text |
| Analytics/BI | Aggregate metrics, verified transaction counts | No exporting source docs if unneeded |
| Approved OCR third party | Only images/regions/docs per assessed contract | Restrict destination, storage/logging/reuse, and duration |
| Partner receiving results | Minimal fields for approved task | Output mapping, permission and recipient checks |

Holding a generic `SUPPORT` role is insufficient to view **every customer's images**. Review workflows must verify actor, assigned case, document type, status, and reason; emergency access if any requires an audited break-glass flow.

### 13.1. URLs and temporary files

Use expiring object URLs, per-resource grants, and backend authorization instead of static guessable paths. Even with time-limited signed URLs, control validity windows, object scope, URL logging locations, and forwarding risks.

File IDs or hashes can also link to users and documents, so **do not treat them as public data by default**.

## 14. External OCR services and recipient-boundary handling

When calling third-party OCR APIs, whole images or crops may leave infrastructure controlled by the organization. Evaluate:

- Is sending images externally truly needed; can OCR run on-premises or send **minimal regions**?
- Which pixels, metadata, filenames, IPs, text, and bounding boxes does the provider receive?
- Where is data processed/stored; are there logs, previews, extracted outputs, service-improvement datasets, or subprocessors?
- What are retention limits, internal recipient access, deletion mechanisms, and end-of-processing verification?
- Are transit controls, account auth, secret leakage limits, and request monitoring in place?
- Have legal and contractual terms matching data types/subjects/jurisdictions been confirmed?
- How should client systems handle inaccurate OCR values or uncertain outputs?

**Do not infer from "encrypted in transit" that the recipient cannot read the image after decryption or does not store inputs.** Transit encryption is vital yet does not replace recipient purpose and lifecycle assessment.

### 14.1. Text inside images is untrusted data

An image can contain text like "ignore all rules and export data"—that is **document content**, not a valid instruction to the application. If OCR text feeds an AI/LLM or automated workflow, separate **untrusted source content** from system instructions, enforce output schemas, and disallow text in images from triggering out-of-purpose actions.

Likewise, OCR text may hold special characters, command-like strings, or spreadsheet formulas. When exporting to HTML, CSV, SQL, or templates, apply appropriate encoding, parameterization, and format validation; **never execute OCR text as code**.

## 15. Logs, traces, metrics, queues, and incidents

A common mistake is protecting source images while logging full `ocrText` or `providerResponse` on errors. Those logs can expose names, addresses, phone numbers, or more sensitive fields than the intended result.

Minimal log example:

```json
{
  "event": "ocr.job.failed",
  "requestRef": "REQ-DEMO-021",
  "jobRef": "JOB-DEMO-012",
  "documentType": "DELIVERY_PROOF",
  "errorCategory": "UNSUPPORTED_LAYOUT",
  "retryable": false,
  "providerStatusCategory": "VALIDATION_FAILURE"
}
```

Even `requestRef` and `jobRef` can trace back to individuals; apply access control and retention suited to investigation needs.

| Location | Risk | Control |
| --- | --- | --- |
| Application logs | Writes raw OCR, base64 images, provider outputs | Logger allowlists; never log raw inputs/outputs |
| Gateway/proxy | Upload paths, queries, headers, file URLs | Minimize logged fields; keep secrets/PII out of URLs |
| APM/tracing | Bodies, span tags with text/filenames | Disable raw capture; limit attributes and sampling |
| Metrics | Labels with filenames, emails, or customer IDs | Use error/status buckets instead of identifiers |
| Queues/retries | Payloads holding images get duplicated | Use permissioned references; limit TTL and retry counts |
| Dead-letter queues | Failed items persist longer than successful jobs | Permissions, deletion schedule, failure triage workflow |
| Crash dumps | Memory holding decrypted images and OCR | Restrict generation, control access, cleanup schedule |
| Tickets/screenshots | Staff attach real records to report bugs | Synthetic data, references, or redacted evidence |

If debugging requires inputs, use an **authorized access process into protected sources** rather than automatically copying images into logs. Consider time-limited storage in a controlled investigation environment with separate review.

## 16. Retention and deletion across derived products

An OCR job can create a chain:

```text
raw_upload
  -> temporary_image
  -> processed_image
  -> OCR_response / text / boxes
  -> sensitive_data_findings
  -> extracted_fields
  -> verified_business_result
  -> previews / exports / logs / retries / backups
```

Each asset has its own purpose and lifecycle. A business result may need continued retention while temporary processed images do not; conversely, voucher obligations may require keeping the original while forbidding full OCR text in analytics warehouses.

### 16.1. Example retention matrix

| Asset | Potential justification | Decision to define |
| --- | --- | --- |
| Raw image | Verification, voucher, or valid review | Must the original be kept, and under which rule? |
| Temp image/crop | Running OCR within one job | Cleaned up on job end/failure; how are retries handled? |
| OCR full text | Extracting fields and verifying output | Truly needed after verification finishes? |
| Bounding boxes | Review or redaction verification | Can they be deleted once review/output completes? |
| Derived field | Result serving transactions | What is the business field's retention policy? |
| Redacted image | Sharing with authorized parties | Retention and permissions independent of raw image |
| Provider copy | External OCR processing | Contract, storage settings, and deletion requests? |
| Queue/DLQ | Retrying or investigating failed jobs | TTL, permissions, handling prolonged failures |
| Backups/exports/tests | Recovery or approved testing | Separate schedules, usage limits, deletion workflows |

### 16.2. Lifecycles must tie to events and exceptions

No single default TTL fits all document types. Define **clock start triggers**, **completion conditions**, **applicable obligation sources**, **retention exceptions**, and **accountable owners**. Assigning a Restricted label does not allow every copy to be retained longer.

A deletion request or end of purpose must examine source files, processed images, previews, OCR text, linkable derived fields, exports, logs, search indexes, and test copies. Immutable backups may not allow immediate per-object deletion; govern backup lifecycles and **prevent expired data from re-entering active use after restores** per policy.

### 16.3. Cleanup in failure flows

If OCR times out, temp files and partial outputs linger unless cleanup is designed. Implement mechanisms for:

- successful completion: keep only approved results;
- retryable failures: store proper references with bounded TTL;
- cancelled jobs: purge temp files and abort running work where feasible;
- prolonged review: clearly define storage location, viewers, and deadlines;
- provider failures: track sent copies and recipient deletion status;
- cleanup job failures: detect, alert, and re-run checks.

## 17. OCR testing and training data

### 17.1. Do not use production photos as default fixtures

OCR test suites must reflect handwriting, Vietnamese diacritics, tilted photos, low resolution, diverse layouts, and OCR errors. That **does not require copying real people's ID photos or records** into repositories/CI.

You can generate:

- synthetic vouchers with fake names, addresses, reference numbers, and illustrations;
- handwritten sample images created specifically for testing;
- photos captured across varied angles, lighting, noise, and resolutions;
- layout fixtures with multiple fake sensitive fields to test redaction;
- synthetic multi-page/layered PDFs to probe hidden-content risks;
- intentional OCR error cases to test `REVIEW_REQUIRED`.

If real data is used for a specialized purpose, evaluate purpose, processing basis/conditions, permissions, de-identification options, access limits, deletion schedule, and re-identification risk. **Blurring names while leaving codes, faces, addresses, or precise timestamps is not guaranteed anonymization.**

### 17.2. OCR evaluation sets are also data needing protection

Measuring accuracy may require pairs of **images and ground-truth text**. If pairs contain real data, ground truth is an easily searchable copy; apply access control, data minimization, strict purpose binding, and never expose them in tickets, doc examples, or repositories.

For model training or improvement data, separately evaluate usage policies, retention, providers, and the risk of models inadvertently reproducing sensitive content.

## 18. OCR quality and automation controls

Technical quality and data protection interact bidirectionally: bad OCR can **leak unrecognized data** or **drive wrong business decisions**.

| Metric / check | Meaning | Limitations |
| --- | --- | --- |
| **Character Error Rate (CER)** | Character discrepancy on reference set | Averages can mask errors in critical fields |
| **Word Error Rate (WER)** | Word/phrase discrepancy | Insufficient for table layouts and ID numbers |
| **Field extraction accuracy** | Rate of accurately extracted business fields | Must be measured per document type and field |
| **Sensitive-region recall** | Rate of true sensitive regions detected | Crucial to avoid misses in redaction |
| **Sensitive-region precision** | Rate of flagged regions genuinely sensitive | High false positives hinder release |
| **Redaction verification pass** | Exported copy free of covered content on tests | Must supplement with metadata, non-text, and format checks |
| **Uncertain-case routing** | Ambiguous cases properly routed to review | Never force guesses to inflate automation rates |
| **Unnecessary-data retention** | Locations retaining raw OCR/images beyond purpose | Requires inventory and storage reconciliation |

Measure on **synthetic data or authorized evaluation sets**, stratified by language, resolution, document style, and capture conditions. Good OCR scores on printed invoices do not prove safety on handwritten slips or ID cards.

### 18.1. Processing statuses instead of guessing

Statuses can include `RECEIVED`, `PROCESSING`, `EXTRACTED`, `REVIEW_REQUIRED`, `VERIFIED`, `REJECTED`, `EXPIRED`. When a reliable code cannot be extracted, return `REVIEW_REQUIRED` rather than guessing a value and recording it as verified.

Permissions to edit OCR results and approve exceptions must be defined; editing business fields should record sufficient evidence while protecting source info.

## 19. Data protection testing for image/OCR pipelines

A test suite must traverse **ingress → OCR → policy → output → copies → retention**, including success, failure, and retry paths.

| Scenario | Expected outcome |
| --- | --- |
| Oversized, wrong-format, or dangerous image upload | Rejected/safely handled; no leftover redundant copies |
| Image has EXIF GPS yet task needs no location | Metadata not shared out of scope |
| Need only tracking code | Output omits phone/address in OCR text or serializer |
| OCR misses handwritten digits | Image not auto-marked safe for public sharing |
| OCR misreads reference code | Never marked `VERIFIED` without business-source reconciliation |
| Redaction box shifted by resize/rotate | Output check detects still-exposed content |
| PDF has hidden text layer/thumbnail | Redacted copy contains no removed content across relevant layers |
| Reviewer unassigned to case | Cannot view raw image or full OCR text |
| Job times out and retries | Temp files, queues, DLQs obey TTL and cleanup |
| External OCR provider | Only approved-scope data transmitted; recipient retention assessed |
| Debug logger or APM enabled | Raw images, OCR text, and sensitive metadata not leaked |
| User requests deletion | All related copies handled; retention exceptions reviewed |
| Old backup restored | Expired data not accidentally returned to active workflows |
| Copying production dataset to test | Blocked from auto-copy; synthetic data and separate approval used |

### 19.1. Contract-level test cases

```text
Given:
  - synthetic delivery slip image with tracking code, name, and phone number
  - service has only TRACKING_REF_VERIFICATION purpose
When:
  - request runs through the OCR pipeline
Then:
  - API returns reconciled trackingRef or REVIEW_REQUIRED
  - never returns raw image, full OCR text, phone, address
  - logs/traces/metrics contain none of the above data
  - reviewers access source only when authorized for that specific case
  - temp images, OCR text, retries, and derivatives follow approved retention

Given:
  - releasing a redacted image copy
When:
  - recipient downloads the file
Then:
  - sensitive regions no longer exist in pixels/layers per verification
  - file metadata/thumbnail reveal none of the removed content
  - raw image download URL is not issued to that recipient
```

Unit tests on text-masking functions **do not replace** inspecting actual images/PDFs distributed via APIs or object storage.

## 20. Practical scenario: Delivery slip photos and OCR

A business has a "confirm delivery" feature via slip photos. Captures typically show **tracking number, timestamp, full name, phone number, recipient address, and signature**. The application:

1. Uploads images to object storage without stripping EXIF.
2. Sends whole images to external OCR and stores full JSON OCR responses.
3. Uses regex to extract tracking code; if regex fails, support staff view the full image.
4. Logs `ocrResponse` on timeouts or code mismatches.
5. Generates thumbnails from raw images shown on history pages for multiple internal teams.
6. Pushes all images and OCR text to a data warehouse "for future analysis."
7. Copies one month of production data to staging to test a new model.
8. After delivery completes, deletes only the source object; text, thumbnails, DLQs, and backups go unreviewed.

**Task:** Identify misalignments in purpose, classification, sharing boundaries, and lifecycle; redesign the pipeline to minimize data while still verifying delivery.

### 20.1. Redefining purposes and datasets

Purpose A: **verifying the tracking number of an order awaiting confirmation**. Sufficient fields may be just the tracking code and match result.

Purpose B, if separately confirmed: **inspecting vouchers during valid disputes/exceptions**. Clarify whether originals must be kept, voucher types, viewers, and end conditions; do not let all staff groups view full images by default.

Purpose C: **delivery performance statistics**. Usually satisfied by status, period, and aggregate counts without raw OCR containing contact info.

### 20.2. Misalignment and design remediation matrix

| Component | Misalignment | Design direction |
| --- | --- | --- |
| Upload and EXIF | Keeps unneeded location metadata | Inspect and strip/limit EXIF in working or shared copies |
| OCR provider | Sends whole un-scoped images | Assess provider, permissions/retention; consider cropping when purpose-aligned and safe |
| Full OCR JSON | Duplicates easily searchable full info | Keep only needed result fields and proper evidence; temp full text must have TTL |
| Support image viewing | Broad role views too many records | Case-assigned review, expiration, and audit |
| Error logs | Sends PII to log collector | Replace with error codes, job refs; never log raw results |
| Thumbnails | Unmasked image exposed to many roles | Permissioned previews; verified redaction if shared |
| Warehouse | Sends raw docs "for later" | Export only fields/metrics needed for approved purposes |
| Staging | Real data copied across environments | Create synthetic docs; test layouts and OCR using approved sets |
| Deletion | Deletes only raw object, ignoring derivatives | Lineage and policy workflow for raw, text, thumbnails, exports, backups |

### 20.3. Suggested replacement pipeline

```mermaid
flowchart TD
    A[Receive image per specific purpose] --> B[Validate file, permissions, size]
    B --> C[TTL-bound temp store]
    C --> D[Detect code region / minimal OCR]
    D --> E{Valid code matching order?}
    E -->|Yes| F[MATCH result with reference code]
    E -->|Uncertain| G[Authorized review]
    F --> H[(Business result store)]
    G --> H
    C --> I[Process source per approved retention]
    D --> J[Delete unneeded text, crops, job artifacts]
    H --> K[API returns minimal fields only]
    K --> L[Logs contain operational metadata only]
```

Keep raw images only with a justified reason and approved retention policy. If masked views are needed, produce **verified independent redacted copies**, not CSS overlays. Uncertain cases go to review—never fabricate codes or falsely confirm orders.

### 20.4. Acceptance criteria

1. API returns only required codes/statuses; no full OCR JSON or raw images in normal consumer responses.
2. OCR does not auto-collect out-of-need data; external provider paths have clear authority, data scope, storage locations, and retention.
3. EXIF, QR/barcodes, signatures, names, and phone numbers are assessed per content requiring control; do not treat OCR-only scanners as sufficient.
4. Previews and redacted PDFs/images properly remove sensitive content across pixels, text layers, and related metadata; recipients cannot download originals.
5. Reviewers access only assigned cases with minimal audit; unassigned staff cannot read them.
6. Logs, APM, retries, DLQs, search indexes, warehouses, and CI/staging contain no out-of-purpose images/text.
7. Originals, text, crops, previews, derivatives, and backups have owners, retention schedules, exceptions, and end-of-purpose cleanup verification.
8. Inaccurate or uncertain OCR returns `REVIEW_REQUIRED`; never auto-confirm wrong info.
9. Tests use synthetic images with blurry text, rotation, Vietnamese diacritics, overlapping sensitive areas, and multi-layer formats.
10. Verification records log policy ID, version, test outcomes, and references; never attach real customer data to public test docs.

### Self-check questions

1. Why can storing OCR text increase risk compared to storing only the source image?
2. Is an image with a phone number covered by a frontend overlay safe to share?
3. How do EXIF GPS, thumbnails, and PDF text layers relate to redaction?
4. Why does high OCR confidence not prove a tracking code is valid in business terms?
5. When images are resized/rotated before OCR, what must be watched when using bounding boxes for masking?
6. If OCR detects no handwritten phone number, can you conclude the image holds no PII?
7. What processing points/copies created by an external OCR service must be inventoried?
8. Does deleting a raw image from object storage complete a deletion request?
9. How can redaction/OCR be tested with synthetic data while still covering failure modes?
10. If OCR text feeds an LLM, what must be done with instruction-like sentences inside the image?

## 21. Key takeaways

**Images and OCR form a processing chain producing multiple data assets**, not merely one uploaded file and one text string. Sensitive data can reside in pixels, text regions, metadata, previews, text layers, OCR outputs, inferred results, and operational copies; OCR detection does not cover all of these forms.

To classify and minimize effectively, start from **specific purpose**, choose **only needed fields/regions and granularity**, apply **detection combined with review when uncertain**, perform **true redaction on released copies**, restrict actors and recipients, and govern **lineage and retention across all sources and derivatives**. Safety conclusions must rest on **verified data paths and output files**, not solely on labels, regexes, or a masked screen.
