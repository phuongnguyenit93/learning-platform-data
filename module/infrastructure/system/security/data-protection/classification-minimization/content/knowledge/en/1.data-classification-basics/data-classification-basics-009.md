# Classification for Unstructured Data

## Learning Objectives

After completing this lesson, learners can:

- Identify **unstructured data** sources and explain why inspecting file names or storage locations alone is insufficient to assess sensitivity.
- Design workflows to inventory, extract, detect, and **assign classification labels** for documents, emails, images, audio, conversations, and logs.
- Combine content, business context, processing purpose, and detector confidence when making decisions.
- Translate labels into protective controls: authorization, masking, sharing limits, retention, deletion, copy protection, and test data.
- Verify classification quality, handle unreadable content, and manage changes across the data lifecycle.

This lesson falls within **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: classification is the foundation for collecting only what is needed, limiting usage purposes, and protecting data across every copy or receiving system.

## 1. What Is Unstructured Data and Why Is It Hard to Classify?

Unstructured data is information not pre-organized into stable columns and data types that systems can inspect directly like a relational table. Content may reside inside free-form paragraphs, file attachments, photographs, audio recordings, or multiple layers of a document. A file having structured metadata **does not mean** the content inside has been classified.

For example, an email has `from`, `to`, and `subject` fields, yet sensitive details may appear in the message body, quoted thread history, embedded images, or attached PDFs. Similarly, a PDF may hold selectable text, scanned pages requiring OCR, annotations, or author metadata.

| Data Source | Where Can Sensitive Info Hide? | Key Points When Classifying |
| --- | --- | --- |
| Email, chat, support tickets | Free text, quoted history, signatures, attachments, shared links | Inspect the entire conversation thread and linked files |
| Attached DOCX, PDF, slides, spreadsheets | Text, tables, images, comments, tracked changes, document properties | Multi-layer extraction; do not read only visible paragraphs |
| Images, screenshots, scans | Text in images, ID cards, faces, QR codes, location metadata | OCR and metadata inspection; image detectors can miss items |
| Audio, video | Speech, captions, on-frame information, voiceprints | May need ASR (speech recognition) and purpose-aligned frame analysis |
| Logs, traces, error dumps | Tokens, cookies, addresses, URL parameters, request payloads, stack traces | Sensitive data can enter observability systems or long-term storage |
| Text corpora for search / AI | Document chunks, summaries, indexes, embeddings, retrieval outputs | Derived data may still reflect source content or permissions |

**Data classification** is determining required protection levels based on content, context, and impact of exposure, tampering, or misuse. **Data minimization** is collecting, processing, retaining, and sharing only the amount of data required for a defined purpose. Both are tightly linked: classification labels specify how data must be protected; purpose assessment determines whether the data should exist at a processing step at all.

## 2. Designing Classification Tiers and Scope

An organization may use the following four tiers as an **internal policy example**. Tier names and counts must be tuned to actual risks, contractual requirements, and legal obligations.

| Illustrative Label | Characteristics | Unstructured Data Examples | Typical Controls |
| --- | --- | --- | --- |
| `PUBLIC` | Approved for broad public release | Published promotional brochures, public announcements | Verify approved release version, integrity |
| `INTERNAL` | For internal operations; exposure causes low or moderate impact | General operational guides, non-sensitive work chats | Authentication, employee or group read permissions |
| `CONFIDENTIAL` | Business, partner, or personal info requiring task-based limits | Unpublished contracts, customer info in support records | Role- and purpose-based permissions, encryption, sharing restrictions, access tracking |
| `RESTRICTED` | Data carrying severe consequences if exposed or abused | Scanned ID documents, secret keys, exceptionally sensitive personal files | Authorized need-to-know only, masking/redaction, export controls, exception approvals |

Do not infer sensitivity solely from **file extension**: two `.pdf` files can be `PUBLIC` for a product brochure versus `RESTRICTED` for a scanned ID card. Likewise, do not treat all personal data as one tier automatically; risk depends on information type, identity linkage, scale, affected individuals, context, and applicable regulations.

Distinguish two layers of information:

- **Detected data category:** ID numbers, contact info, accounts, financial data, health data, access secrets, business info, or contractually protected content.
- **Final protection label:** the outcome of evaluating data category together with context, purpose, impact, and relevant policies.

A single document may contain passages of differing sensitivity. When systems support only **one label per file**, typically apply the highest protection level among relevant contents; if paragraph- or field-level permissions exist, copies, summaries, and excerpts must still be protected under commensurate labels. When a document is cleared for public release after editing, create a **redacted version**, review it independently, and issue a new label for that specific edition; never downgrade the original's label automatically.

## 3. End-to-End Classification Workflow

```mermaid
flowchart TD
    A["Inventory sources and owners"] --> B["Minimal collection, record provenance"]
    B --> C["Extract text / OCR / ASR / metadata"]
    C --> D{"Extraction reliable enough?"}
    D -- "No" --> E["Quarantine or restrict access, route for inspection"]
    D -- "Yes" --> F["Detect sensitive signals"]
    F --> G["Check against context, purpose, and policy"]
    G --> H{"Confident enough to decide?"}
    H -- "No" --> I["Authorized human review"]
    H -- "Yes" --> J["Assign label and rationale"]
    I --> J
    E --> I
    J --> K["Enforce access, sharing, masking, retention"]
    K --> L["Monitor, reclassify, and delete on time"]
```

### Step 1 — Inventory Assets and Data Paths

Record storage repositories, source types, owners, accountable departments, receiving systems, processing purposes, authorized accessors, retention periods, copy locations, and external recipients. Inventory may span object storage, shared drives, email, tickets, chat apps, logs, backup stores, test systems, and search indexes.

Each asset needs a stable identifier to track versions, extracts, and derived outputs. You do not need to duplicate entire contents into the inventory table; metadata on origin, ownership, labels, and policies usually suffices for governance.

### Step 2 — Controlled Extraction

Select appropriate extractors: parsers for text files, OCR for images or scanned pages, ASR for audio, metadata readers for images/documents. For emails, inspect attachments and forwarded messages. For PDFs, check pages lacking a text layer.

OCR/ASR processing can itself generate an extra copy containing sensitive data. Therefore, temporary storage, queues, recognition outputs, and pipeline logs must be protected and deleted per policy. If an extraction service is a third party, verify permission to transmit data, purpose, processing location, and retention before use.

**Unreadable does not mean safe:** locked, corrupted, unknown-format, or low-OCR-accuracy files must receive `REVIEW_REQUIRED` status and restricted access while awaiting inspection commensurate with the flow's risk level.

### Step 3 — Detecting Sensitive Signals

Combine multiple techniques because every technique has limitations:

| Technique | Best Suited For | Typical Limitations |
| --- | --- | --- |
| Pattern rules, regex, checksums | Formatted ID numbers, codes, tokens with recognizable prefixes | Easily mistakes random numbers; whitespace or OCR typos cause misses |
| Dictionaries and business terms | Confidential project names, contract terms, specialized forms | Requires keyword maintenance; prone to over-matching |
| Named Entity Recognition (NER) | Person names, locations, organizations, contact info in free prose | Output depends on language, context, and text quality |
| Secret detectors | API keys, private keys, tokens, credentials | Cannot guarantee catching every secret type, especially custom secrets |
| Content / ML classifiers | Case topics, document types, sensitive narrative passages | Probabilistic error rates; requires validation on real datasets |
| Manual inspection | Edge cases, special documents, disputed labels | Labor-intensive; reviewers must themselves hold proper authorization |

A detection finding should record `type`, `source_location` (e.g., `attachment.pdf, page 2`), `confidence`, detector version, and an explanation **with sensitive info masked**. Never write entire passages containing real data into logs just to explain a decision.

### Step 4 — Context-Based Label Decisions

A detector spotting a number sequence resembling an identifier is insufficient for a conclusion. Ask: which workflow does this document belong to? Whom is the data about? Is it tied to a name, address, or other profile? Has the processing purpose been defined? Who are valid recipients? What are the consequences of exposure, alteration, or misuse?

Establish escalation to human reviewers when findings conflict, confidence is low, label downgrades are requested, or purpose is unclear. Reviewers need valid authorization and must record decision, rationale, and timestamp. When access secrets are detected, beyond labeling, trigger secret remediation, revocation, or rotation workflows as appropriate.

### Step 5 — Labeling and Policy Enforcement

Labels should accompany assets via metadata or storage-supported labeling mechanisms, while also stored in a governance catalog linked to the exact version. Do not rely on filenames like `_private.pdf` to enforce protection.

At upload, open, search, download, email-send, API-call, and export gates, policies must check **user + role + purpose + label + action**. Labels can change as contents are appended or policies evolve, so rescanning and permission re-application must be supported.

## 4. End-to-End Example: Support Ticket with Scanned Attachment

A customer emails support saying "I want to update my contract details" and attaches `id-doc.pdf`. The attachment contains a scanned page with name, portrait photo, ID number, and address. OCR recognizes text on the scan; the detector flags "direct identity information," while context indicates this file supports **verifying a support request**.

Illustrative decision: mark the original file `RESTRICTED`, limit access to the assigned handling team, display only masked ID digits in general UIs, and prohibit using contents for model training or org-wide search indexing. Retention must follow approved business and legal requirements; never retain indefinitely by default after ticket closure.

A *mock* metadata record containing no real personal data:

```yaml
asset_id: CASE-482-ATTACHMENT-01
source: "support-ticket/CASE-482/id-doc.pdf"
owner: "support-operations"
purpose: "verify-contract-update-request"
classification: RESTRICTED
detected_categories:
  - identity_document
  - direct_identifier
evidence:
  location: "page=1, OCR"
  excerpt: "[MASKED_ID_NUMBER]"
  detector_version: "dlp-policy-v3"
review:
  required: true
  reason: "high-impact-identity-record"
controls:
  access_roles: ["assigned_case_handler", "authorized_privacy_reviewer"]
  export: "approval_required"
  display: "masked_by_default"
  searchable_org_wide: false
  ai_training: false
retention_policy_ref: "support-identity-proof-policy"
```

In this example, `retention_policy_ref` points to an approved policy; the example value **does not create an actual retention duration**. Likewise, `confidence` from OCR or detectors is merely a signal to decide whether review is needed, not absolute proof that all sensitive data was caught.

If a ticket must be handed off to another team, pass only fields needed for the next task, such as ticket ID, change type, and verification status. Do not automatically copy scanned files into every email, report, or dashboard.

## 5. Classification by Content Unit and Derived Data

An unstructured asset can have nested layers: **email → attachment → page → paragraph → entity**. Maintain two pieces of information: the sensitivity of the smallest controllable unit and the overall protection tier of the container holding it.

- **Mixed content:** one page with public info and some identifiers. If sharing the whole page, protect according to the most sensitive part; if sharing a redacted version, verify redacted content cannot be recovered from underlying text layers, comments, revision history, or embedded source files.
- **Compound documents:** ZIP archives, multi-attachment emails, and dossiers must be inspected component by component. When repackaged, the package label reflects the risk of included components.
- **Summaries / translations:** though shorter than the original, they can reveal equivalent information. Classify by actual content and sharing context; avoid automatic label downgrades.
- **Chunks and embeddings in RAG:** each chunk must preserve source ID, label, access rights, and policy version. Vector indexes, answer caches, and retrieval results must be treated as sensitive derived data. Retrieval must filter permissions on source data **before placing content into model context**, even if the user guesses the right keywords.
- **Images and speech:** an OCR dump or transcript may lose critical context. Keep links to the original for authorized review; store intermediate outputs only when genuinely necessary.

For example, a `CONFIDENTIAL` contract file is split into 40 chunks for a search engine. Users lacking permission to read the contract must not see those 40 chunks merely because they sit in a new search system. If the source document has access revoked or is deleted per policy, related chunks, embeddings, indexes, and caches must be handled consistently.

## 6. From Labels to Minimization and Lifecycle Controls

Classification works only when protection decisions are enforced consistently at every data touchpoint.

| Stage | Label-Driven Controls |
| --- | --- |
| Collection | Accept only needed fields, pages, or attachments; explain purpose; block excess collection where possible |
| Storage | Attach owner, label, purpose, retention; encrypt as required; restrict access; protect originals and metadata |
| Display and processing | UI masking, redaction on export, role- and purpose-based authorization, restrict downloads/copying |
| Sharing | Verify recipient, data scope, contracts, and legal requirements; grant time-bounded access when appropriate; log decisions |
| Logs and observability | Avoid logging sensitive payloads, secrets, prompts, or full answers; filter/mask before writing; restrict log access |
| Testing and analytics | Prefer synthetic data; if using de-identified copies, check re-identification risk and access controls |
| Backups and recovery | Inherit labels, encryption, permissions, and retention; restrict restore privileges; handle deletion requests as feasible |
| End of purpose | Apply approved retention, delete or anonymize per policy; process source files, extracts, caches, indexes, and related copies |

**Masking** typically hides part of a value at display, such as `****1234`; underlying data may still live in source systems. **Redaction** removes unshareable content from exported editions and must verify non-recoverability. **Anonymization** requires assessing re-identification risk from combined sources; replacing names with pseudonyms does not automatically guarantee anonymous data.

Retention cannot apply one fixed day count to every document: durations depend on purpose, retention obligations, legal bases, and corporate policy. Upon expiration, deletion workflows must track copies and derived data; technical limitations of backups must be documented, governed, and handled under approved procedures.

For AI systems, enforce authorization and classification checks before passing data into prompts, search tools, or external services. UI masking fails to protect data if raw originals are still sent intact into prompts or written to logs.

## 7. Automation and Fail-Safe Error Handling

Automated pipelines can use the following illustrative decision table:

| Situation | Recommended Action |
| --- | --- |
| Content approved for public release, no sensitive signals, clear provenance | May assign `PUBLIC` via approval workflow |
| Unpublished contract clauses detected, consistent context | Assign at least `CONFIDENTIAL` per organizational policy |
| Access secrets or sensitive identity documents detected | Assign `RESTRICTED`, restrict sharing flows, route for appropriate handling |
| Multiple detectors yield conflicting results or low confidence | Route to human reviewer; hold temporary access restrictions |
| Unparseable file, failed OCR, or blurry scan | Mark `REVIEW_REQUIRED`; block from automatic public flows |
| User requests label downgrade or external sharing permission | Inspect new content, purpose, approval authority, and record audit trail |

`REVIEW_REQUIRED` should be a **processing state**, not a fifth classification tier. When needed, an asset can carry both a conservative interim protection label and a pending-review state. Never allow public access automatically simply because detectors returned no matches.

Define an incident path: who receives alerts, response SLAs matching risk level, how to lock sharing, how to fix labels, how to remediate already-exported copies, and how to update rules to prevent recurrence. Automatic reclassification should trigger when new document revisions arrive, access rights shift, classifiers upgrade, or policies update.

## 8. Testing Classification Quality

Build test suites with synthetic or authorized data, including difficult cases: unaccented Vietnamese, OCR errors, varied file formats, mixed documents, email quotes, lookalike number strings, skewed photos, and metadata payloads.

| Test Case | Expectation |
| --- | --- |
| Brochure approved for publication | `PUBLIC` once release workflow confirms and no hidden sensitive content remains |
| Non-sensitive internal operational notes | `INTERNAL`; no automatic public sharing |
| Unpublished contract | `CONFIDENTIAL`; accessible only to authorized personnel |
| Scanned ID document in ticket | `RESTRICTED`; OCR, masking, and export restrictions |
| Log containing synthetic test token | Detect secret and block logging/further spread; handle at appropriate protection level |
| PDF parser failure or overly blurry scan | `REVIEW_REQUIRED`; do not auto-assign a low label |
| Search chunks taken from restricted document | Inherit source permission links; retrieval enforces authorization |

Metrics to track:

- **Precision:** among items flagged sensitive, what fraction are genuinely sensitive? Low precision creates false alarms and friction.
- **Recall:** among genuinely sensitive items, what fraction are detected? Low recall causes leaks/misses.
- **False negatives by severity:** specifically track missed high-risk data such as secrets and identity documents.
- **Human-review rate, turnaround time, pipeline latency, and reclassification volume:** indicate operational scalability as data grows.
- **Inventory coverage:** percentage of repositories and assets with owner, label, purpose, retention, and corresponding controls.

During evaluation, split datasets by source type, language, and input quality; use ground-truth labels confirmed by accountable reviewers. Never rely on a single overall accuracy figure: a dataset full of low-sensitivity files can mask missed `RESTRICTED` items.

## 9. Common Mistakes

1. **Classifying by file extension or folder name:** misses sensitive content in images, scanned PDFs, comments, logs, and attachments.
2. **Treating zero-detection scans as safe:** parsers or OCR can fail; regex lists never cover all natural language and custom secrets.
3. **Labeling without enforcing permissions:** originals are restricted while summaries, search chunks, or shared links widen access.
4. **Cosmetic masking:** hiding characters on UI or drawing rectangles over PDFs without removing copyable text layers.
5. **Collecting first and thinking about retention later:** accumulating scans, transcripts, logs, and test copies long after the initial purpose finishes.
6. **Routing sensitive documents through external services by default:** creates new processors and copies before purpose, scope, and permissions are controlled.
7. **Downgrading labels without approval:** especially after editing, publishing, or changing owners.

## 10. Short Practice Exercise

Suppose a team builds a customer-request intake portal with three assets:

- **A:** a form-filling guide approved for public posting.
- **B:** an internal email discussing a UI bug, linking to staging and containing no secrets.
- **C:** an ID document photo attached to a ticket, OCR-processed and split into text for internal search.

Determine the label, authorized readers, data to retain, and one case requiring reclassification.

**Reference Answer:** A can be `PUBLIC` after checking the published version; B is typically `INTERNAL` and shared only with relevant staff; C should be handled at `RESTRICTED` under the example policy, limited to ticket handlers and disallowed from org-wide search. Retain from C only fields needed for verification, governing the original file and OCR outputs under approved retention. If C is redacted for transfer to another department, thoroughly inspect the exported edition before assigning a new label or permissions to that **derived copy**; the original's label remains preserved.

## Key Takeaway

Unstructured data classification is an **ongoing process**: inventorying sources, understanding multi-format content, using context for decisions, recording traceable labels, and enforcing policies across originals, copies, and derived data. Good execution both reduces leak risk and helps organizations determine what data genuinely needs to be collected, shared, and retained.
