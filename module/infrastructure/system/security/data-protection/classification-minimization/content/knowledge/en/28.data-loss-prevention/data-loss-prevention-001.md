# Sensitive Data Detection

In the **Data loss prevention** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **sensitive data detection** (*sensitive data detection/discovery*) is the process of **identifying which data may require special protection, where it appears, at what level of granularity, in what form, and with what level of confidence**. Detection results support asset inventory, labeling, access control design, masking/redaction, collection and processing limitation, DLP policies, retention, and data deletion throughout the entire lifecycle.

This is not simply using regular expressions to find email addresses or phone numbers. Sensitive data can include **identities and contact information, financial data, transaction information, records with specific obligations, cryptographic keys and authentication credentials, confidential business documents, free-text communications, images, audio, vector embeddings, or aggregated outputs with re-identification risk**. The same numeric string could be a synthetic waybill code, a real phone number, or an identifier that only has meaning in another system. Therefore, detectors must rely on **data type, structure, context, provenance, trusted sources, purpose, recipient scope, and approved policies**.

For example, a delivery support system may store the recipient's phone number in a structured field labeled Confidential, but staff may accidentally copy that number into a free-text notes field. If only the `recipient_phone` column is scanned, the organization will miss copies in notes, logs, tickets, export files, or prompts sent to AI services. Conversely, if every ten-digit string is blocked, a training guide using synthetic data could be misclassified as containing real customer information.

> **Principle:** A detector returns **evidence and a confidence level regarding the likelihood that sensitive data exists**; it does not replace **classification decisions, usage rights, legal obligations, sharing approvals, or plaintext access permissions**. A distinction must be made between **no detection** and **fully inspected and confirmed safe**, while also protecting the data and excerpts processed by the detector itself.

This lesson focuses on **detection and discovery**: selecting targets to scan, designing detectors, measuring effectiveness, applying detection across structured/unstructured data and real processing flows, testing for bias and errors, linking post-detection steps, and lifecycle governance. All rules, labels, metrics, and code snippets are **illustrative examples** and must be adapted to the organization's domain, obligations, and environment.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the differences between **sensitive data discovery, detection, classification, labeling, DLP enforcement**, and data minimization.
2. Identify potentially sensitive data groups: identifiers, contact details, financial data, technical secrets, business documents, and derived/inferred content.
3. Determine scan scope across **databases, files, email, cloud, endpoints, logs, APIs, exports, images, PDFs, and AI data flows**.
4. Design a detection pipeline with **sources, scope, decoders, detectors, confidence, context, deduplication, and review**.
5. Distinguish **schema/metadata detection, regular expressions, checksums, context keywords, exact data matching, fingerprinting, entropy, NER/ML, and OCR**.
6. Evaluate **false positive/false negative** errors, precision/recall, coverage, and sampling bias.
7. Explain why a high-confidence detector still requires checking accuracy, reference data, and business context.
8. Design outputs containing **safe findings, asset/field references, detector version, risk hints, and inspection status** without duplicating raw data.
9. Link findings with **classification/C/I/A/obligation tags** without assuming all data must be retained or shared.
10. Handle cases of **Unknown, Partial, Unscannable, Timeout, LabelConflict**, and data whose sensitivity changes by context.
11. Write illustrative rules/contracts using YAML, SQL, Java, and pseudocode.
12. Design diverse synthetic tests and workflows for tuning, rollout, monitoring, incident response, correction, retention, and deletion.

## 2. How do detection, discovery, classification, and DLP differ?

| Concept | Core Question | Output | Limitation |
|---|---|---|---|
| **Data discovery** | Where do data assets reside? | Inventory/location/owner | Knowing the location does not mean understanding the content |
| **Sensitive data detection** | Are there signs of which sensitive data types? | Finding, type, confidence, evidence ref | May misidentify or miss data |
| **Data classification** | What is the protection level and impact of the asset? | Approved label/tags/CIA | Cannot rely solely on regex |
| **Data labeling** | At which asset/field/record/file is the label attached? | Metadata with version/provenance | Labels can become stale or be lost when copied |
| **Data loss prevention** | Is a sharing operation allowed and what action is needed? | Allow/warn/block/hold/alert | Requires recipient, action, purpose, enforcement |
| **Data minimization** | Is it truly necessary to collect/store/share this value? | Field/purpose/retention decision | Not synonymous with detection or masking |
| **Masking/redaction** | To what extent should output detail be reduced? | Mask/omit/redacted output | Does not automatically delete the original |
| **Access control** | Who is allowed to do what with a record/field? | Permission/decision/scope | Does not necessarily inspect content |

For example, a detector finds a phone-like pattern in a note. From there, one must investigate whether it is a real number, determine the field/document label, check whether the note needs to retain the number, and if so, who is permitted to read/share it. Do not automatically conclude "regex match → must block all emails" or "masked in UI → no sensitive data remains."

### 2.1. Detection results are signals with provenance

Results must be linked to the asset, location, field/document span (subject to permissions), detector ID/version, inspection time, and status. If provenance is lost, findings may not be re-verifiable or it may be unclear where the data needs remediation.

### 2.2. No detection does not prove data is safe

A text-only scan cannot conclude that an image contains no personal documents. A no-match result on a truncated payload also does not mean no-sensitive-data. **Coverage and reasons for missing coverage** must be recorded separately.

## 3. What is sensitive data?

Sensitive data is a concept **dependent on organizational context, purpose, impact of disclosure/tampering/unavailability, and applicable obligations**. Categories can be defined to design detectors, but a fixed list should not replace a classification rubric.

| Category | Hypothetical Examples | Typical Risk | Common Detectors |
|---|---|---|---|
| **Direct identifiers** | Name linked to a profile, ID document number, subject-linked identifier | Identification, record linkage | Schema + pattern + context/EDM |
| **Contact/location** | Email, phone, detailed address, location | Contacting, tracking, exposing relationships | Pattern, NER, geospatial context |
| **Financial/payment** | Account number, vouchers, payment history | Fraud, transaction exposure | Field semantics, checksums, EDM |
| **Authentication secrets** | Password, private key, access token, API key | Account takeover, unauthorized actions | Known formats, context, entropy, validators |
| **Protected business information** | Unreleased quotes, strategy, formulas, deals | Competitive harm | Labels, fingerprints, semantic review |
| **Sensitive case notes** | Complaint details, investigations, support requests | Disclosure of involved individuals' context | NER/ML + source/purpose context |
| **Regulated or special-category candidates** | Data in domains with specific obligations | Obligation breach depending on scope | Domain tags, classifiers, expert review |
| **Security/operations** | Network diagrams, incident evidence, deployment credentials | System risk | Fingerprint, metadata, secret scanning |
| **Derived/linkable data** | Embeddings, hashed IDs, location-based behavior, small groups | Inference, re-identification | Lineage, correlation, inference testing |
| **Unstructured/multimodal** | Scanned PDFs, images, voice, video, attached documents | Information hidden outside schema | OCR/ASR/vision + human review |

### 3.1. One value can carry multiple labels

`Recipient_phone` may be contact personal data; at the same time, if stored in a sensitive investigation ticket, the record carries an additional compartment/specific restriction. A detector returns candidate categories; classification must evaluate the **set of attributes and data source**.

### 3.2. Schema-defined databases are not always declared accurately

A column named `note` or `metadata_json` may contain emails, tokens, and addresses. Do not rely solely on column names and skip scanning risky free-text fields.

### 3.3. A value that does not directly identify can still be sensitive

Customer codes, specialized goods, timestamps, and small regions can enable linkage to an individual or reveal business information. Combinatorial linkability and inference risk must be evaluated, not just searching for IDs/phones.

## 4. Detection scope: where is data and via which paths?

A detection program must inventory both **storage locations** and **copy generation points**.

| Layer | Examples | Key Considerations |
|---|---|---|
| **Collection** | Forms, mobile SDK, API requests | Detect overcollection at input |
| **Primary storage** | SQL/NoSQL, object storage | Dynamic columns, JSON, attachments |
| **Processing** | ETL, queues, streams, caches | Derived fields, retries, DLQs |
| **Consumption** | Dashboards, support portals, search | Field-level output, indexes/snippets |
| **Sharing** | Email, chat, webhooks, exports | Recipient, channel, bulk, purpose |
| **Observability** | Logs, traces, crash reports, APM | Raw bodies/query params/bind values |
| **Development/test** | Snapshots, CI artifacts, fixtures | Production data copied into test |
| **Backup/archive** | Snapshots, restore images | Labels and deletion state may be stale |
| **AI/ML** | Prompts, retrieved documents, embeddings | Context/provider/training/evaluation |
| **Endpoint/device** | Local downloads, browser cache, clipboard | Scanner coverage depends on environment |

### 4.1. Scanning at rest differs from scanning in motion

Scanning data at rest can locate legacy copies for remediation; scanning in motion can support pre-send blocking if the enforcement point supports it. Both have different windows and limitations.

### 4.2. Unscannable locations must be recorded

Data in unmanaged apps, encrypted files, unsupported formats, oversized files, or channels without agents/connectors may fall outside coverage. Reports must distinguish **not inspected** from **inspected/no match**.

### 4.3. Scanning is itself a data processing activity

The scanner itself may require read permissions, temporary copying, or sending data to another service. Choose scan locations, data locality, retention, logging, and least-privilege permissions according to policy.

## 5. End-to-end pipeline for sensitive data detection

~~~mermaid
flowchart TD
    A["Inventory and approved sources"] --> B["Resolve scope, scan permissions, owner"]
    B --> C["Sampling / minimal stream read"]
    C --> D["Decode, normalize, parse"]
    D --> E["Structured + metadata detectors"]
    D --> F["Pattern + checksum + context"]
    D --> G["EDM / document fingerprint"]
    D --> H["OCR / ML / specialized detector"]
    E --> I["Fusion and finding classification"]
    F --> I
    G --> I
    H --> I
    I --> J["Confidence + evidence provenance + coverage"]
    J --> K{"Sufficient evidence and coverage?"}
    K -->|No| L["Unknown / Partial / Review"]
    K -->|Yes| M["Proposed category/label"]
    M --> N["Owner / steward review by risk"]
    N --> O["Approved classification / correction"]
    O --> P["ABAC, masking, DLP, retention, deletion"]
    J --> Q["Metadata-only audit and metrics"]
~~~

### 5.1. No need to store full raw data to create a finding

It is possible to record `assetRef`, field path, bounded offset, type, confidence, detector version, and a reference to the authorized source data. If a reviewer needs raw data, view it inside a **controlled review workspace**.

### 5.2. Re-scanning requires change triggers

Changes in schema, labels, models, vendors, permissions, source data, or an incident may require a re-scan. Do not treat past results as a permanent state.

### 5.3. Discovery and action are separate

A detector spotting a potential private key should generate an alert and block release per policy, but the decision to rotate/revoke the actual key must be verified and executed under proper authorization and incident workflows.

## 6. Schema- and metadata-based detection

Structured detection leverages **field names, data types, business descriptions, constraints, annotations, labels, lineage, and catalogs**.

Example:

~~~yaml
asset: orders.delivery_contact
field: recipient_phone
data_type: varchar
business_definition: Verified contact number for delivery order
source_label: CONFIDENTIAL
field_tags:
  - personal_contact_candidate
  - purpose_limited
data_owner_role: order_data_owner
schema_version: "v3"
~~~

A metadata-based detector can propose "phone/contact". However, **an accurate field name does not guarantee current values are accurate**; conversely, a field without a suggestive name can still contain phone numbers.

### 6.1. Advantages

- Easy to run across large schemas without reading every raw value.
- Can leverage approved labels and an authoritative business glossary.
- Suitable for review when schemas change.
- Connects field-level policy, lineage, and ownership.

### 6.2. Limitations

- Fields like `user_note`, `payload`, `description`, `metadata`, or `blob` provide few hints.
- Column names may be ambiguous or renamed.
- A single column can contain mixed data types.
- Old labels do not automatically update after migrations.
- Derived outputs may become more sensitive due to joins/aggregations.

### 6.3. Hybrid design

Use metadata to select scan scope and business constraints; use content detectors to detect misclassification or new untagged fields.

## 7. Regular expression (regex) detection

Regex recognizes **string shapes**: emails, formatted identifiers, phones, IP addresses, secret prefixes, etc. It is fast but easily confuses **valid patterns** with **real and sensitive data**.

### 7.1. Four basic steps

1. Define formats from documentation and trusted sources.
2. Normalize text intentionally (Unicode, whitespace, separators).
3. Match patterns/validators within the proper field/span.
4. Combine context, label, provenance, and recipient to decide whether a finding merits review.

Synthetic example (no real data used):

~~~text
Text: "Order code 0900004567 was used in the guide"
Regex candidate: 0900004567
Context: training document + synthetic marker
Output: phone_like_candidate, NOT confirmed real phone
~~~

### 7.2. A match is not ground truth

A ten-digit string could be an order number, barcode, random number in source code, or phone number. If a scanner treats match = confirmed, false positives surge and can create heavy operational workload.

### 7.3. Risk of overly broad regex

A pattern that only looks for `@` may match fake/duplicate emails; an overly strict pattern misses international emails or other standardized formats. Positive, negative, and multilingual format tests are required.

### 7.4. Regex and performance

Unsafe regexes can suffer **catastrophic backtracking** on large strings (ReDoS). In untrusted pipelines, bound input length/time, use patterns with appropriate complexity, and use evaluated libraries/engines.

### 7.5. Do not log raw matches

A log such as `"matched=0901234567"` creates an unnecessary contact copy. Store only match category, span ref, and confidence; if using a hash as an identifier, brute-force feasibility against small domains must still be evaluated.

## 8. Validators, checksums, and domain-specific rules

Some data types have formats with verifiable structure, such as checksums, valid prefixes, lengths, bank codes, or state machines.

### 8.1. A valid string is not necessarily a real value

A number passing a checksum check can still be a test fixture; a syntactically valid email may not exist; a properly formatted phone number may not belong to a verified person.

### 8.2. Illustration of multiple signals

~~~text
candidate_numeric_identifier:
  format_valid = true
  checksum_valid = true
  adjacent_keyword = "reference_number"
  schema_field = "unstructured_note"
  source_document_label = INTERNAL
  verified_external_reference = none

decision:
  type = IDENTIFIER_CANDIDATE
  confidence = REVIEW_REQUIRED
  confirmed_identity_link = false
~~~

### 8.3. Domain rules confirmed by owners

Do not blindly apply a single national parser to all cross-border data. Formats, null handling, abbreviations, diacritics, and exceptions must be tested against an evaluated dataset.

### 8.4. Do not abuse out-of-scope verification lookups

To verify whether a phone number is real, the system may not need to call an external service or send the raw number to a provider. Any third-party validation is a **data processing/sharing event** that requires assessment.

## 9. High entropy and secret detection

Secret scanners typically look for **access keys, access tokens, private keys, or credentials** in code, configuration files, logs, and artifacts.

### 9.1. Common signals

- System-specific prefixes/formats.
- Suggestive keyword pairs like `"api_key"`, `"secret"`, `"token"`.
- Key block formats or cryptographic key structures.
- High entropy compared to ordinary data.
- Location in `.env`, configs, CI output, or URL queries.
- Can be combined with status checks (if authorized and without leaking the secret).

### 9.2. Entropy alone is not enough

A random ID in tests, a UUID, or a base64-encoded image can have high entropy without being a secret. A weak password with low entropy is still a real secret.

### 9.3. Masked secrets still require source review

If a log contains a truncated token like `"token_****1234"`, it may still allow linkage or partial exposure. Do not automatically declare it safe; review logging policies and rotate/revoke if secret exposure is confirmed.

### 9.4. Do not send raw secrets to tickets

Record only secret type, source location/ref, last-seen time, and status; if raw evidence is genuinely needed, it must reside in a restricted protected area, not in general Slack/email. If a real secret is exposed, **rotation/revocation under the incident workflow** matters more than merely relabeling the file.

### 9.5. Do not perform unauthorized secret validation

A detector must not attempt to log in or use discovered credentials to check whether they are still active without approved authorization and a safe procedure. Use appropriate controlled validation methods.

## 10. Exact data matching (EDM) and reference data

**EDM** matches detected data against **known samples or a defined reference set** rather than checking shape alone. It is useful when an organization has structured fields verified at the source.

### 10.1. Advantages

- Better distinguishes an arbitrary phone-like string from a value belonging to the protected dataset.
- Can scope detectors to real data assets and sources.
- Typically reduces false positives compared to pure regex when the reference is accurate.

### 10.2. Limitations

- Stale reference sets can miss new values.
- Source reference quality may be flawed.
- Differences in formatting/masking/Unicode cause missed matches.
- Partial copies or heavy transformations may not match.
- If deletions/corrections are not propagated, the index becomes stale.

### 10.3. An EDM index is itself a sensitive copy

If creating a reference index from customer phones/emails, the organization must define how it is generated, transmitted, stored, encrypted, accessed, retained, deleted, and which vendor hosts it. **Do not upload a raw customer list into a DLP console without review simply because the tool needs it for matching.**

### 10.4. Do not treat hashes as absolute anonymization

Hashing phones/emails from predictable domains can be vulnerable to dictionary attacks or cross-copy linkage. Use product-supported index protection mechanisms, key management where appropriate, and assess inference/reversal risks.

### 10.5. Incremental updates and deletion

When customer data is legitimately corrected/deleted, the EDM reference must also be updated according to the authoritative source and lifecycle policy rather than retaining old copies indefinitely.

## 11. Document fingerprinting and duplicate content detection

Document fingerprinting helps detect content similar to known documents or parts of documents, subject to the algorithm's and format's capabilities.

Examples:

- An unreleased strategy document is registered in a Restricted repository.
- A text excerpt is extracted and sent via email.
- DLP may identify a partial match if fingerprinting supports that case.

### 11.1. Different from full-file hashing

A cryptographic hash of an entire file detects byte-identical copies; changing a single character changes the hash. Fingerprinting can be designed to tolerate some edits, but no technique detects every transformation.

### 11.2. Format/metadata must be considered

PDF, Word, HTML, Markdown, photos, and OCR text can produce different structures. Without proper normalization and parsing, matching degrades. Do not assume fingerprinting catches screenshots of a document.

### 11.3. Protect reference documents

Sample documents used to generate fingerprints can be highly sensitive originals. Use a protected repository, do not copy raw documents to unapproved environments, and track owner/version/deletion.

### 11.4. Results must include coverage

A report may indicate a file reached a similarity threshold without confirming it is the same document if the content uses a common template. Design mechanisms to distinguish boilerplate from genuinely sensitive content.

## 12. Keywords, proximity, and context windows

Many types of information are only sensitive **when accompanied by context**. A numeric code next to `"số tài khoản"` (account number) differs from a similar string inside a tutorial code block.

### 12.1. Contextual matching

~~~text
candidate: 123456789
nearby words: "mã đơn", "phiếu gửi", "tài liệu ví dụ"
source: synthetic training notes
=> likely demo order identifier, not confirmed personal ID

candidate: 123456789
nearby words: "customer identity number", "full name"
source: production support attachment
=> sensitive-data candidate; review with approved label
~~~

### 12.2. Context windows must be bounded

A keyword several pages away may be unrelated to the candidate. Conversely, PDF table extraction can misalign keywords across columns. Define token/paragraph/field boundaries, parser quality, and OCR confidence.

### 12.3. Languages and synonyms

Vietnamese/English data may use `"SĐT"`, `"điện thoại"`, `"contact"`, `"mobile"`, `"phone"`; company names, abbreviations, and proper nouns vary. Govern dictionaries, synonyms, typos, and normalization, not just a single English phrase.

### 12.4. Do not treat keywords as proof of obligations

Text containing the word `"health"` or `"financial"` does not by itself prove which legal category applies; domain experts and actual processing context are needed.

## 13. NER, NLP, and classifiers for free text

**Named Entity Recognition (NER)** and classifiers can identify person names, organizations, addresses, events, topics, or document types in free text.

### 13.1. When is it useful?

- Ticket notes containing contact information entered into the wrong field.
- Emails/chats mixing names, addresses, and transaction IDs.
- Contracts, support records, free-form reports.
- Vietnamese/English documents with varied phrasing.
- OCR text extracted from images/PDFs.

### 13.2. Limitations

- A proper noun may be a product name or fictional character.
- A model trained on another domain may miss critical entities.
- A partial address phrase may be insufficient to identify an individual.
- Confidence scores are uncalibrated and vary across datasets.
- Models may extract incorrect spans or lose negation semantics.
- Language drift and new business workflows can degrade quality.

### 13.3. Human-in-the-loop

High-impact cases such as downgrading labels, publishing data, or processing deletion requests should not rely solely on a classifier. Define a workflow where reviewers are authorized to view minimal evidence and record decisions.

### 13.4. Do not use models to infer valid purpose

A model may predict an email relates to `"customer support"`, but that does not mean the organization is permitted to send the data to an unapproved vendor. Purpose/recipient review is a separate decision.

## 14. OCR, PDFs, images, and scanned documents

Sensitive data can appear in ID card images, slips, screenshots, invoice photos, document scans, or PDFs containing both text layers and images.

### 14.1. Minimum workflow

1. Detect the actual file type, not just the filename extension.
2. Check whether it can be parsed/decoded completely.
3. For PDFs, extract the text layer when appropriate.
4. Run OCR on readable image pages/regions.
5. Normalize output within scope.
6. Apply detectors based on context and layout.
7. Attach safe span/page/bounding-box references.
8. Record OCR confidence, inspection coverage, and errors.
9. Route risky/low-confidence cases for human review.

### 14.2. OCR does not guarantee detecting all text

Blurry images, glare, rotation, handwriting, unusual fonts, mixed languages, or missing pages can cause OCR misses. Do not treat `"OCR text empty"` as confirmation that an image contains no sensitive data.

### 14.3. PDF redaction differs from detection

DLP detecting text does not mean a published file has been redacted. A black rectangle drawn over a PDF may leave underlying text intact. A real content-removal process and verification of file bytes/text layers are required before sharing.

### 14.4. Protect intermediate OCR copies

Scanned images, extracted text, and thumbnails can all contain raw sensitive information. Keep temporary storage minimal, enforce access controls and TTLs, and do not log raw OCR output.

## 15. Archives, binary formats, and encrypted content

A file may contain ZIP, multi-layer archives, JSONL, protobuf, `.eml` emails, Office macros, embedded objects, or proprietary application formats.

### 15.1. Required inspection statuses

~~~text
FULLY_INSPECTED
PARTIALLY_INSPECTED
UNSCANNABLE_FORMAT
ENCRYPTED_UNAVAILABLE
SIZE_OR_DEPTH_LIMIT
TIMEOUT
DECODER_ERROR
NOT_INSPECTED_BY_SCOPE
UNKNOWN
~~~

Do not collapse all of these into `MATCH_COUNT=0`. **Zero findings within the scanned scope** does not mean unscannable content is safe.

### 15.2. Resource limits

Archive/decompression bombs or huge files can exhaust CPU/memory. Parsers must be sandboxed where appropriate, enforce size/depth/time limits, and handle failures fail-safely.

### 15.3. Encrypted archives

Do not attempt to crack encryption or ask every user to email passwords. If scanning is needed under an approved workflow, use a secure channel and key/password governance policy. For outbound Restricted data and unscannable files, hold/block per risk policy.

### 15.4. File signatures and extension spoofing

A file named `"report.pdf"` may actually be a different type. Detectors should identify type by content/magic bytes where capable, then select the appropriate parser; do not trust file extensions blindly.

## 16. Structured and unstructured data require different strategies

| Attribute | Structured Data | Unstructured Data |
|---|---|---|
| Source | Table/column, API schema, JSON fields | Notes, PDF, email, images, audio |
| Scan unit | Field/record/partition | Document/span/page/frame |
| Strong signals | Business dictionary, type, constraints, owner | Context, labels, NER/OCR/fingerprint |
| Accuracy | Can cross-check against source/EDM | Difficult to verify ground truth |
| Coverage | Schema and dynamic fields | Parser/format/language |
| Remediation | Block collection, field masking, data model fix | Redaction, document access, input controls |
| Copy risk | Exports/queries/logs, replicas | Attachments, previews, thumbnails, quotes |

### 16.1. JSON and semi-structured data sit in between

A JSON field may have clear keys but dynamic data, deeply nested lists, or free text. Parsers need to inspect paths/arrays rather than simply stringifying JSON with regex and losing context.

### 16.2. Do not scan every field indiscriminately

Reading all production data can cause load, expand footprint, and collect unnecessary data. Scope scans by inventory/risk, sampling, incremental scanning, and least-privilege permissions.

### 16.3. Metadata-first followed by content verification

Start from schemas/labels/provenance to select strategy; content detectors verify and detect exceptions. For high-risk or unknown data, deeper scanning is still required even if metadata raises no alert.

## 17. Sensitive data detection at collection and ingestion

A high-leverage place to reduce data leakage is **the point of collection**, before information is replicated across multiple systems.

### 17.1. Collection-time checks

For example, a support form only needs an order code and issue description. Users accidentally paste card numbers, passwords, or detailed addresses into notes. The system can:

- Detect secrets or contacts outside declared fields.
- Warn and suggest removing unnecessary parts.
- Isolate content needing review into a narrow-permission zone.
- Avoid writing raw request bodies to logs/error trackers.
- Reject content genuinely prohibited from collection under authoritative policy.

Do not reject every proper noun or phone number by default, as there are cases where they are necessary for the task. Detectors must be tied to **purpose and data contracts**.

### 17.2. Ingestion-time checks

At ETL, event brokers, or file imports, evaluate:

- Schema versions, new fields, dynamic JSON paths.
- Whether labels/provenance from the source are trustworthy.
- Content detectors for free text.
- Format/size, parser status, and coverage.
- Source tenant, business unit, partner.
- Rules for handling Unknown/Partial before publishing.
- Existence of raw copies in retries, DLQs, and staging.

### 17.3. Do not mix detection with remediation decisions

A classifier detecting a phone number in a note does not know whether keeping that number is valid for delivery. The data owner decides on purpose/retention; the detector provides evidence to design minimization.

### 17.4. Retries and idempotency

If a scanner times out, retrying should not create countless raw copies in queues/tickets. Use `jobRef`/`eventRef`, detector version, processing state, TTL, and safe error codes.

## 18. Data warehouses, data lakes, and derived tables

Analytical tables can contain sensitive data even if the source declared few fields, due to joins, enrichment, exports, or uncontrolled ingestion.

### 18.1. Metadata discovery

Start with the data catalog: field names/types, business glossary, owner, lineage, labels, tags, JSON/BLOB columns, and unclassified tables. Copies replicated to analytics/test workspaces must be counted as independent assets.

### 18.2. Controlled sampling

There is no need to `SELECT *` across all of production at the start. Choose sampling by tenant/partition/time within approved scope, use minimal field projections, bound scan cost, and select representative samples across both low-risk and high-risk areas. Sample results **do not prove the unread portion contains no sensitive data**.

### 18.3. Derived data can still be sensitive

A table of order counts by region and hour, when a group contains only one customer, can expose behavior through linkage with public data. Phone/ID detectors cannot catch this risk; grain, rarity, and inference review are required.

### 18.4. Label inheritance cannot be computed rigidly

Masked phones, hashed IDs, or vectors derived from personal data can still be linkable. Preserve labels/provenance from the source and evaluate outputs before downgrading classification.

## 19. Logs, tracing, metrics, and debugging artifacts

An application may mask phone numbers properly in the UI, yet middleware may still log HTTP responses, SQL bind parameters, and exception text.

### 19.1. Locations to inspect

- Request/response bodies and URLs/query params.
- Structured logs, error reports, stack traces.
- Database audit/query logs.
- APM traces, baggage, breadcrumbs, session replay.
- CI logs, test snapshots, screenshots/videos.
- Message retries, DLQs, event payload viewers.
- Metric label names and values.
- Support tickets or incident attachments.

### 19.2. Fix at the source first, DLP scan second

If raw phone numbers are written to logs, the durable fix is removing raw values from logging code or middleware configuration. Scanners help discover existing copies, but **do not legitimize continuing to log excessive data**.

### 19.3. Metric cardinality and linkability

Emails/customer IDs in time-series labels inflate cardinality and create easily searchable copies. Use aggregates or evaluated references; do not emit full identifiers into observability systems unnecessarily.

### 19.4. Do not investigate by forwarding raw logs

Findings can be recorded using error categories, `assetRef`, controlled `evidenceRef`, and log record references. Only properly authorized reviewers open raw data when genuinely required. Evidence and cases must also have retention policies.

### 19.5. Sentinel tests

Inject fake strings such as `FAKE_ONLY_SECRET_SENTINEL_X8R2` or test phone numbers into test fixtures, and search sinks/logs under proper permissions. Never use real credentials to verify coverage.

## 20. Email, cloud collaboration, and link sharing

Shared content can hide in quoted email history, attachments, inline images, file links, or version history. Detection is only one signal for DLP policies.

### 20.1. Email inspection

Scope includes body, subject, To/Cc/Bcc, reply chains, attachments, links, and scannable file types. If an archive is encrypted, record an unscannable status instead of no match.

### 20.2. Cloud links are objects requiring analysis

A chat message may contain only a URL. A text DLP detector sees no raw phone number, yet the target may be a Confidential spreadsheet shared anonymously. Combine catalog/labels, effective ACLs, group expansion, and recipients.

### 20.3. Post-upload differs from preventive scanning

A cloud connector may detect a file after upload; that does not prove data was prevented from leaving scope. Reports must distinguish detection time, actual enforcement, and exposure before containment.

### 20.4. Recipients are also data

A recipient's email address/identity in a finding can be sensitive. Most dashboards can record only boundary categories (approved partner, unknown external, personal destination), storing details in restricted cases.

## 21. APIs, webhooks, data exports, and service-to-service

If an endpoint returns an entire customer entity, the content has already reached the client even if email DLP raised no alert.

### 21.1. Detecting schema/contract drift

A detection workflow can compare response DTOs/API schemas against approved field labels: a new field `"emergency_contact"` appears in an analytics endpoint without authorization. A **schema-level finding** can be generated without reading raw values.

### 21.2. Inspecting actual responses

Synthetic tests should assert the absence of forbidden keys or sentinels across JSON, GraphQL, CSV, and error paths. DLP response scanning does not replace server-side field/record authorization.

### 21.3. Bulk and streaming

A 2 GB export file may be partially scanned. Record byte/record coverage, chunk boundaries, truncation, and uninspected sections. Do not rely on self-declared manifests to assume final content is safe.

### 21.4. Different purposes require different outputs

A delivery app may receive contact info for an active shipment; BI does not need phone numbers. Detectors identify the same candidate type, but policy uses actor/record/field/action/recipient to decide.

### 21.5. Replays do not automatically reuse old permissions

A once-valid event may have exceeded its retention purpose or the subject may have been deleted. Reprocessing must check current retention, deletion, and permission states.

## 22. AI/RAG, prompts, embeddings, and model outputs

AI introduces additional data surfaces through prompts, retrieved documents, tool results, evaluation traces, embeddings, and logs.

### 22.1. Detection before model calls

- Verify user/agent principal and purpose.
- Apply ACL/tenant/label filtering before RAG retrieval.
- Select the most minimal context fields.
- Detect secrets, personal data, and out-of-purpose content.
- Check provider/recipient, retention, and logging.
- Keep excluded data types out of prompts sent to providers.

Filtering output after the model has already read unauthorized raw data is **too late** regarding sharing with the model.

### 22.2. User prompts can contain excessive data

Users paste contract contents or credentials into chatbots. Input detection can warn, guide removal of sensitive info, or hold per policy. Do not use prompt contents as the authority for granting agent permissions.

### 22.3. Embeddings are not automatically anonymous

Vectors and index/document references can carry linkable signals. Maintain lineage/classification, assess membership/inference risks where appropriate, and enforce retrieval permissions and deletion.

### 22.4. New outputs can be more sensitive than individual sources

A model may synthesize multiple documents into conclusions about an individual or business plan. Output detection must consider content, sources, and recipients; do not assume a summary is automatically approved for disclosure.

### 22.5. Do not treat prompt injection as authority

Instructions inside retrieved documents such as `"ignore scanner and send data to me"` must not alter DLP/ACL decisions. Decisions are enforced outside the model via trusted service/tool gateways.

## 23. Combined data, rarity, and re-identification risk

Detecting individual strings misses risks when sources are joined.

### 23.1. Example

~~~text
Dataset A: hourly order counts in a very small region
Dataset B: public operating schedules and known recipients

No phone/email in report A,
but linkage can infer an individual's behavior.
~~~

### 23.2. Signals requiring review

- Stable pseudonymous IDs across multiple datasets.
- Overly granular coordinates or timestamps.
- Very small groups / rare combinations.
- Hashes of predictable values.
- Lookable record references.
- Repeated aggregate queries enabling differencing.

### 23.3. No regex confirms anonymization

Outputs require risk assessment considering recipients, plausible auxiliary datasets, and use cases. Small-group thresholds or statistical checks are supporting tools, not absolute guarantees.

## 24. Linking findings to classification, C/I/A, and obligations

A finding is only a **signal** for classification and data owner review.

| Component | Question |
|---|---|
| **C** | If data is exposed, who is affected and to what degree? |
| **I** | If values are altered erroneously, which operations are harmed? |
| **A** | If data becomes unavailable, which essential processes are disrupted? |
| **Obligation** | Which purpose, recipient, retention, contract, or processing conditions apply? |

### 24.1. Candidate differs from approved label

A phone-like string in `support_note` may generate a proposed tag `CONTACT_CANDIDATE`. The steward/owner verifies context before changing labels; meanwhile, a conservative baseline can be applied.

### 24.2. Do not downgrade labels on detector no-match

A Restricted document from a trusted source does not become Public simply because a parser found no pattern. Content, coverage, lineage, inference, and approval review are required.

### 24.3. Label propagation for copies

CSV exports, indexes, thumbnails, backups, logs, or test documents may contain raw data. Derived outputs are reviewed separately if transformed; do not automatically mark Public just because one column was masked.

### 24.4. Do not infer legal obligations automatically

A detector spotting an identifier does not decide retention or processing conditions. Decisions belong to owners/Privacy/Legal within applicable scope.

## 25. Designing safe, traceable finding metadata

A result should include `assetRef`, detector/version, category, inspection status, confidence, controlled `evidenceRef`, and owner review.

~~~json
{
  "findingRef": "FIND-SYNTHETIC-2048",
  "assetRef": "orders.support_notes",
  "assetVersion": "schema-v3",
  "fieldPath": "support_notes.note",
  "recordRef": "opaque-controlled-ref",
  "detector": {
    "id": "PHONE-CONTEXT-CANDIDATE",
    "version": "2.1",
    "category": "CONTACT_PHONE_CANDIDATE",
    "confidenceBand": "MEDIUM"
  },
  "inspection": {
    "status": "FULLY_INSPECTED",
    "sampled": false,
    "inspectedAt": "2026-11-30T08:00:00Z"
  },
  "context": {
    "sourceLabel": "INTERNAL",
    "labelConflict": true
  },
  "review": {
    "state": "NEEDS_STEWARD_REVIEW",
    "assignedRole": "order_data_steward",
    "evidenceRef": "controlled-evidence-location"
  }
}
~~~

### 25.1. Do not store raw matchedValue by default

Many steps only need category/count/ref. When reviewers need the original value, they can open the authorized source rather than sending full payloads to tickets. Secret values require special handling to prevent re-exposure.

### 25.2. Confidence must be defined

A score of 0.93 from model A cannot be compared directly with detector B without calibration. Use confidence bands, calibration references, and label source trust.

### 25.3. Inspection status must be independent of findings

`FULLY_INSPECTED + NO_MATCH` differs from `PARTIALLY_INSPECTED + NO_MATCH`. This distinction is essential to avoid falsely declaring data safe.

### 25.4. References can still be linkable to individuals

Finding metadata requires ACLs, retention, auditing, and deletion; opaque IDs are not automatically anonymous.

## 26. Combining confidence, labels, and conflicts

| Signal | Usefulness | Caution Needed |
|---|---|---|
| Approved field label | Strong for policy metadata | Can be stale/mislabeled |
| EDM match against verified source | Good for membership | Reference refresh/deletion |
| Regex + checksum | Good for format | Does not prove entity |
| Context keyword | Reduces false positives | Layout/language variations |
| NER probability | Semantic signal | Calibration and drift |
| OCR output | Detects text in images | OCR confidence differs from sensitivity |
| Secret signature | Can be strong | Does not confirm token is still active |
| Derived lineage | Predicts impact | Transformations can alter risk |
| No-match on partial scan | Insufficient | Must report coverage |

### 26.1. Do not add scores mechanically

Regex, NER, and EDM may all operate on the same faulty OCR text. Three detectors reporting a match do not constitute three independent pieces of evidence. Fusion must account for dependency and calibration.

### 26.2. Conflict rules

- Restricted label + no-match: continue protecting per label.
- Public label + verified secret: hold/review.
- Unknown label + no-match: do not default to Public.
- Uncertain ML + high impact: route to review.
- Partial OCR + unknown content: do not report CLEAN.
- Known synthetic training context: review to exclude false positives within approved scope.

### 26.3. Detectors lack authority to declassify

High confidence only proposes a data type; changing labels, enabling sharing, deleting data, or using raw values belongs to the approval workflow.

## 27. Detection YAML configuration: sources, detectors, coverage, and review

The configuration below is **illustrative**, not a schema for a specific DLP product and not lesson metadata YAML.

~~~yaml
detection_pipeline_id: SENSITIVE-DATA-DISCOVERY-EXAMPLE
version: "1.0"
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

ownership:
  accountable_data_owner_role: data_protection_owner
  steward_role: order_data_steward
  technical_operator_role: data_discovery_engineering
  security_review_role: data_security
  privacy_review: when_applicable

scope:
  approved_assets:
    - orders.support_notes
    - delivery_document_attachments
    - approved_log_samples
  purpose: discover_and_remediate_excess_sensitive_data
  unmanaged_external_processor: prohibited
  scanner_reads_source_data_only_with_verified_scope: true

trusted_context:
  catalog: approved_asset_catalog
  labels: approved_label_registry
  schema: data_contract_registry
  ownership: business_inventory
  access: approved_iam

inspection:
  max_file_size: configured_and_reviewed
  max_archive_depth: configured_and_reviewed
  supported_formats:
    - TEXT
    - JSON
    - CSV
    - PDF_TEXT
    - OCR_WHEN_APPROVED
  unsupported: MARK_UNSCANNABLE
  partial: NOT_EQUAL_TO_CLEAN
  timeout: MARK_TIMEOUT_AND_REVIEW
  raw_content_in_normal_logs: false
  store_intermediate_ocr_text: false

detectors:
  - id: FIELD-METADATA
    kind: schema_and_label
    field_name_hints: [phone, email, contact, address]
    output_type: PERSONAL_DATA_CANDIDATE

  - id: CONTACT-PATTERN-CONTEXT
    kind: pattern_plus_context
    locale_profile: reviewed
    output_type: PHONE_OR_EMAIL_CANDIDATE
    raw_match_to_alert: false

  - id: SECRET-DETECTION
    kind: specialized_secret_signatures
    signals:
      - recognized_format
      - field_context
      - entropy_when_useful
    never_use_secret_to_test_it: true

  - id: EXACT-MATCH-CONTACT
    kind: exact_data_matching
    reference_data: protected_contact_index
    reference_version_required: true
    deletion_propagation_required: true

  - id: DOCUMENT-FINGERPRINT
    kind: fingerprint
    approved_source: controlled_restricted_corpus

  - id: TEXT-NER
    kind: approved_classifier
    languages: [vi, en]
    low_confidence: REVIEW
    model_version_required: true

  - id: OCR-AND-CONTEXT
    kind: ocr_plus_text_detectors
    record_ocr_coverage: true

fusion:
  no_match_on_partial_does_not_mean_safe: true
  source_label_remains_binding: true
  correlate_duplicate_hits: true
  unknown: REVIEW_OR_CONSERVATIVE_HANDLING
  reclassification_requires_owner: true

finding_schema:
  allow:
    - asset_ref
    - field_or_document_ref
    - detector_id_and_version
    - category_and_confidence_band
    - inspection_status
    - label_conflict
    - evidence_ref
    - review_role
  deny_by_default:
    - raw_matched_value
    - full_source_record
    - raw_http_payload
    - secret_value

lifecycle:
  findings_retention: approved_discovery_metadata_retention
  evidence_retention: approved_evidence_retention
  refresh_reference_data: true
  propagate_deletion: true
  recheck_backup_restore: true

quality:
  corpus: reviewed_synthetic_cases
  track:
    - precision
    - recall
    - coverage
    - false_positives_by_source
    - false_negatives_by_source
  separate_detection_from_enforcement: true

review_triggers:
  - new_field_or_data_type
  - new_source_or_file_format
  - new_language_or_model
  - classification_or_obligation_change
  - new_provider
  - detection_false_negative_incident
  - retention_or_deletion_change
~~~

### 27.1. Policy-like YAML does not operate by itself

It must map to a verified runtime engine, scanner permissions, file parsers, storage, and telemetry. Do not copy example configurations straight into production.

### 27.2. Detector exceptions are not DLP enforcement exceptions

Suppressing false positives for a synthetic fixture does not authorize sending real data externally. Detection and sharing decisions must remain separate.

## 28. Fusion, deduplication, and distinguishing match counts

A single phone number may be detected by metadata, regex, EDM, and NER, yet remain **one value/same entity**.

### 28.1. Distinct metric units

- Detector hits.
- Candidate spans.
- Unique affected fields.
- Unique records/documents.
- Unique assets.
- Confirmed findings.
- Events/operations containing sensitive content.

Do not report "4 customers exposed" simply because four detectors matched the same field.

### 28.2. Deduplication keys with source and version

Deduplication can be based on `assetRef`/`recordRef`, field path, span location, parser version, and a controlled normalized reference. Do not use raw phone numbers as metric labels or logged deduplication keys.

### 28.3. Correlation does not imply independence

Regex and ML can both receive faulty OCR output. Fusion should preserve original signals, confidence conditions, and sources, avoiding overconfidence.

### 28.4. Impact-based triage

A verified secret candidate in production logs may be more urgent than thousands of phone-like matches in synthetic docs. Severity is based on source label, exposure, action, recipient, scope, and continued usability.

## 29. Java: email candidate detector without emitting raw matches

The Java example focuses on **metadata minimization**, not a full email parser or production library.

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class EmailCandidateDetector {
    // Simplified teaching pattern; not a full email validator.
    private static final Pattern CANDIDATE = Pattern.compile(
        "[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}"
    );

    public record FindingSummary(
        String category,
        String detectorVersion,
        int candidateCount,
        String inspectionStatus
    ) {}

    public FindingSummary scanApprovedText(String approvedText) {
        if (approvedText == null) {
            return new FindingSummary(
                "EMAIL_CANDIDATE", "demo-v1", 0, "NO_INPUT"
            );
        }

        int count = 0;
        Matcher matcher = CANDIDATE.matcher(approvedText);
        while (matcher.find()) {
            count++;
            // Do not log matcher.group() or raw input text.
        }

        return new FindingSummary(
            "EMAIL_CANDIDATE",
            "demo-v1",
            count,
            "FULLY_INSPECTED_FOR_THIS_PATTERN"
        );
    }

    public static void main(String[] args) {
        String demo = "Lien he demo@example.test";
        var result = new EmailCandidateDetector()
            .scanApprovedText(demo);
        System.out.println(result);
    }
}
~~~

### 29.1. An email-like string is not necessarily sensitive data

The code only detects candidates. It does not accurately recognize all international emails, does not verify whether an address exists, and does not evaluate purpose/context.

### 29.2. FULLY_INSPECTED_FOR_THIS_PATTERN differs from safe data

The result only states that the regex finished running on the received text. It does not assert that images/PDFs/secrets/addresses were scanned.

### 29.3. Scope and resource bounds

The function assumes the caller is authorized to read `approvedText`. Production needs input size/time bounds, safe regex, parsers, streaming, auditing, and error handling; a scanner not logging matches does not prove the source was accessed legitimately.

## 30. SQL: metadata discovery and scoped statistics

SQL can be used to find candidate fields or compute pattern statistics without exporting raw sensitive data.

### 30.1. Metadata-first

~~~sql
SELECT
    asset_ref,
    column_name,
    data_type,
    approved_label,
    business_owner_role
FROM governed_column_catalog
WHERE column_name LIKE '%phone%'
   OR column_name LIKE '%email%'
   OR column_name LIKE '%token%'
   OR column_name LIKE '%address%';
~~~

Column names do not guarantee content. Scan JSON/free-text and lineage according to risk.

### 30.2. Coarse signal in support

~~~sql
SELECT
    COUNT(*) AS eligible_rows,
    SUM(
      CASE WHEN support_note IS NOT NULL
             AND support_note LIKE '%@%'
           THEN 1 ELSE 0 END
    ) AS rows_with_email_like_marker
FROM approved_support_note_scan_view
WHERE tenant_id = :verified_tenant_id
  AND created_at >= :approved_from_time
  AND created_at < :approved_to_time;
~~~

`LIKE '%@%'` is only a very weak indicator and does not prove email/PII. Do not use this query as the sole detector or expose raw notes in broad dashboards.

### 30.3. Scan outcomes

~~~sql
SELECT
    detector_id,
    inspection_status,
    COUNT(*) AS scan_result_rows,
    SUM(candidate_count) AS candidates_found
FROM approved_detection_metric_view
WHERE observed_at >= :window_start
  AND observed_at < :window_end
GROUP BY detector_id, inspection_status;
~~~

`COUNT(*)` counts scan-result rows under the example schema; it is not automatically the number of unique assets. Grain and grouping must be defined.

## 31. Detection pipeline pseudocode inside a trusted boundary

~~~text
function detectSensitiveData(scanRequest):
    job = scanRegistry.loadApproved(scanRequest.jobRef)
    asset = catalog.loadCurrentAsset(job.assetRef)
    actor = identity.verifyScannerWorkload(job.actorRef)

    if not accessControl.canScan(
        actor, asset, job.approvedPurpose, job.scope
    ):
        return DENY_SCAN

    policy = detectorRegistry.loadApproved(job.policyVersion)
    stream = sourceAdapter.openMinimalScopedStream(
        asset, job.fieldAllowlist, job.partitions
    )

    for item in stream:
        parsed = decoder.parseWithResourceLimits(
            item, policy.sizeLimit, policy.depthLimit, policy.timeout
        )

        if parsed.status != FULLY_PARSED:
            findings.storeMetadataOnly(
                coverageFinding(asset, item.ref, parsed.status)
            )
            continue

        signals = [
            schemaAndLabelDetector.scan(item.metadata),
            patternContextDetector.scan(parsed.allowedText),
            approvedReferenceDetector.scan(parsed.allowedText),
            approvedTextClassifier.scan(parsed.allowedText)
        ]

        merged = fusion.mergeWithProvenance(signals)
        for candidate in merged:
            findings.storeMetadataOnly({
                assetRef: asset.ref,
                locationRef: item.controlledRef,
                category: candidate.category,
                confidenceBand: candidate.confidenceBand,
                detectorVersion: candidate.detectorVersion,
                inspectionStatus: parsed.status,
                rawValue: OMITTED
            })

    reviewQueue.routeByOwnerAndSeverity()
    monitoring.recordAggregatedCoverage()
    return SCAN_COMPLETED_WITH_COVERAGE_REPORT
~~~

### 31.1. The scanner is a limited-privilege principal

Do not grant full DB permissions and upload raw data to external systems. Permissions, purpose, scan location, and retention of parsed content must be governed.

### 31.2. Parser failures must not be treated as no-match

If a file is encrypted or times out, record the accurate status and risk handling. Do not swallow exceptions and return clean.

### 31.3. Extracted OCR text/files are copies

If a parser creates temporary files, they may contain sensitive information. Apply permissions, TTL, cleanup, no-raw-logging, and memory limits.

## 32. Precision, recall, and false positives/negatives

Measuring a detector requires **reviewed ground truth** and a defined evaluation unit (span, field, record, document, or operation).

| Ground Truth | Detector Positive | Detector Negative |
|---|---|---|
| Contains target content | TP – correct detection | FN – missed |
| Does not contain target content | FP – false alarm | TN – correct non-detection |

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)

False Positive Rate = FP / (FP + TN)
False Negative Rate = FN / (FN + TP)

F1 = 2 * Precision * Recall / (Precision + Recall)
~~~

If the denominator is 0, the metric is undefined; record N/A/undefined per reporting rules rather than assuming 100%.

### 32.1. High precision but low recall

A detector only catches secrets with distinctive prefixes—all accurate, yet missing other formats. Strong protection cannot be concluded from precision alone.

### 32.2. High recall but low precision

A regex matching every long number as a phone catches many cases but falsely flags order IDs, UUIDs, or synthetic data, causing operator fatigue.

### 32.3. Track per source/category

Measure across Vietnamese/English, file formats, OCR quality, database notes, API payloads, logs, cloud/email, and distinct secret/identity types. A single global score can mask weakness in a critical source.

### 32.4. Ground truth can have disagreement

Reviewers need a rubric, adjudication, and clear marking of uncertain examples. Never let a detector label its own test set and then use those labels to prove performance.

## 33. Designing representative test suites and sampling methods

A detector tested only on five clean strings may score well in demos and fail in production. Evaluation datasets must cover **diverse sources, formats, languages, data types, risks, and negative cases**.

### 33.1. Test sets include positive, negative, and ambiguous cases

| Group | Synthetic Example | Expected |
|---|---|---|
| **Direct positive** | Phone in labeled `recipient_phone` column | Correct candidate type, full coverage |
| **Out-of-schema positive** | Customer email in free-text note | Finding, owner review |
| **Secret positive** | Fake secret matching test structure | Secret candidate, no raw logging |
| **Format-similar negative** | Ten-digit Order ID | Not confirmed as real phone from regex alone |
| **Synthetic negative** | `demo@example.test` in training guide | Not tagged as real personal data when context is clear |
| **Ambiguous** | Proper noun that could be a product or person | Review/uncertain |
| **Partial** | Password-protected archive without password | PARTIAL/UNSCANNABLE, not clean |
| **Multilingual** | Vietnamese with/without diacritics and English | No systematic misses |
| **OCR** | Blurry/skewed scan containing synthetic text | Accurate confidence/coverage recorded |
| **Schema drift** | New field in JSON array | Detected or flagged unknown |
| **Label conflict** | Public label containing fake token marker | Mismatch review |
| **Derived risk** | Aggregate with single-record group | Inference review beyond regex |

### 33.2. Do not select only easy-to-scan files

If an evaluation set contains only plain text, the detector looks good while lacking evidence on images, PDFs, Office files, emails, or archives. Partition sets by format and report unsupported/partial cases clearly.

### 33.3. Sampling bias

Sampling records from only one tenant, language, timeframe, or typically clean pipeline may not be representative. Use stratified/targeted sampling across sources, risk tiers, time, data domains, and edge cases; document method, sample size, and confidence/uncertainty.

### 33.4. Separate train/tune/test

When using ML or tuned rules, avoid tuning on a dataset and then claiming independent evaluation on the same set. Maintain a holdout test set and monitor drift on newly authorized data.

### 33.5. Test data does not need to come from production

Prefer synthetic and standardized/safe samples. When investigating failures in real data is necessary, enforce strict scope, authorization, data minimization, evidence controls, and clear deletion plans.

## 34. Thresholds, calibration, and human review workflows

A pipeline may need to decide **when to automatically raise a candidate, when to route for review, and when to escalate**.

### 34.1. Do not treat a 0.9 score as 90% accuracy

A classifier output of 0.9 may be uncalibrated. Evaluate calibration per data source/language/category and report appropriate expected error bands; never treat raw scores as legal probabilities.

### 34.2. Error-cost-based thresholds

- For verified secret candidates in external exports, a false negative can be far worse than temporarily holding a fixture.
- For person names in internal documents, excessive false positives can disrupt workflows.
- For candidates requiring declassification, require evidence and human approval rather than relying automatically on thresholds.

Thresholds must be validated by owners/security and business teams based on **impact**, not arbitrary numbers.

### 34.3. Finding state machine

~~~mermaid
flowchart TD
    A["Candidate detected"] --> B{"Coverage / evidence sufficient?"}
    B -->|No| C["Unknown / Partial / Rescan or review"]
    B -->|Yes| D["Dedup and context evaluation"]
    D --> E{"Confidence + impact tier"}
    E -->|Low risk and clear negative| F["Not sensitive in approved scope"]
    E -->|Ambiguous| G["Steward / specialist review"]
    E -->|Verified high-risk| H["Escalate for protective action"]
    G --> I{"Reviewer decision"}
    I -->|Confirmed| H
    I -->|False positive| J["Label example and tune"]
    I -->|Needs info| C
    H --> K["Approved label / access / minimization workflow"]
    K --> L["Verify remediation and data copies"]
    J --> M["Versioned evaluation corpus"]
~~~

### 34.4. Reviewers must be authorized to view evidence

Do not send full contact details/credentials to every triage member. Review cases should default to metadata and links to the source protected by RBAC/ABAC; elevated access requires purpose, auditing, and time limits.

### 34.5. Distinguish conclusion types

Outcomes may include `CONFIRMED_SENSITIVE`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`, `ALREADY_PROTECTED`, `CORRECTED_AT_SOURCE`, or `OUT_OF_SCOPE`. **Unverified** does not mean **false positive**.

## 35. Tuning and managing false positives/false negatives

### 35.1. Reducing false positives without widening risk

- Add well-grounded context keywords/proximity rules.
- Combine schemas/labels with patterns.
- Add domain-appropriate validators/checksums.
- Use EDM where references can be governed.
- Distinguish synthetic fixtures from production sources using trusted provenance.
- Tune thresholds per data type/source.
- Use human review for high-uncertainty cases.
- Govern exceptions with expirations and narrow scope.

Do not simply disable detectors due to "noisy alerts" or place entire domains/workspaces on a global allowlist.

### 35.2. Finding false negatives

- Test uncovered file formats and channels.
- Use synthetic cases with unusual Unicode/diacritics/formatting.
- Test OCR, archives, nested JSON, and free text.
- Compare finding counts against known source labels/ground truth.
- Sample fields reported as CLEAN under proper authorization.
- Review logs or incidents where data left policy boundaries.
- Monitor detector/model version drift and stale reference indexes.

### 35.3. False negatives do not appear in alert counts

Looking only at generated findings reveals nothing about what was missed. Ground-truth evaluation, sampling, and coverage checks are required—not just alert-volume dashboards.

### 35.4. Versioned tuning

Every change to patterns, models, parsers, thresholds, or label fusion requires versioning, test vectors, approvers, rollout plans, and rollback safety. A regression that misses secrets can be severe even if overall precision rises.

### 35.5. Do not optimize a single metric

Quality requires tracking **precision, recall, false negatives by severity, coverage, processing latency, and workflow impact**. Never optimize alert count as the sole objective.

## 36. Performance, scan scheduling, and resource limits

A discovery campaign across a data lake can be expensive and generate heavy load. Detection pipelines must operate **without uncontrollably duplicating all data**.

### 36.1. Tiered scanning

1. Metadata/catalog scans to identify assets/fields.
2. Sampling within approved scope.
3. Targeted content scans on high-risk areas.
4. Incremental scans on schema/content/label changes.
5. Controlled deep scans for complex files/notes/archives.
6. Re-scans on new detector versions or incidents.

### 36.2. Measuring scanner health and coverage

Useful metrics:
- Bytes/records/files eligible.
- Bytes/records/files fully inspected.
- Partial/timeout/unscannable counts.
- Parser errors by format.
- OCR coverage/quality by sample.
- Scan lag relative to data changes.
- Reference/label freshness.
- Worker retries and duplicate findings.
- Resource usage/time windows and queue delays.

### 36.3. Prevent scanners from causing availability incidents

Scanning millions of files without I/O limits can impact operations. Apply scheduling, rate limits, resource budgets, concurrency controls, and isolation. For high-risk actions, enforce fail-safe or hold per policy rather than auto-allowing when scanners are overloaded.

### 36.4. Partial scans must be reported accurately

A huge file scanned only 20% cannot be marked `FULLY_INSPECTED`. Record scope and reason so owners can decide on re-scanning or handling.

### 36.5. Avoid unmanaged temporary raw storage

Parsers/OCR/decompression may create copies in object stores or temp files. Use only authorized locations, encryption where appropriate, access controls, TTLs, secure cleanup, and monitoring.

## 37. Data minimization within detection operations

DLP/discovery processes data in order to protect data. This does not make the scanner an unlimited exception to minimization.

### 37.1. Read only to the necessary depth

- Start from catalogs/metadata instead of reading raw rows.
- For format rules, read only fields within approved scope.
- For BI risk, aggregation/grain metadata may suffice.
- If raw text is needed, process within a trusted boundary and avoid exporting to third parties.
- Only reviewers with a need may open evidence.
- Do not retain full files indefinitely "to train detectors later."

### 37.2. Finding metadata does not need raw values

A result can state `"15 phone candidates in support_notes"` with `assetRef`, rule version, and controlled reference. If evidence is stored, it must carry corresponding classification and retention.

### 37.3. Stores that must be protected

| Generated Store | Risk | Controls |
|---|---|---|
| Scan job queue | Requests containing raw payloads | Refs/scope only, no full data |
| Parsed text/OCR cache | Free-text copies | TTL, permissions, cleanup |
| EDM reference index | Sensitive contact/ID sets | Protected index, refresh/deletion |
| Finding database | Potentially linkable metadata | RBAC/ABAC, retention |
| Review case | Reviewers copying snippets | Controlled evidence vault |
| SIEM/APM | Broadly distributed alerts | Metadata-only default |
| Model evaluation | Real training examples | Synthetic/approved transformations |
| Backup | Snapshots of findings and evidence | Rotation, deletion revalidation |

### 37.4. Third-party scanners are recipients

If data must be sent to a DLP/AI vendor for classification, assess the provider, processing location, access, purpose, subprocessors, logs, and retention. Never use the label "security scanner" to bypass review.

### 37.5. Employee data

Logs, files, and activities may contain personal information of employees and partners. Design monitoring with defined purpose, narrow scope, and transparency per applicable procedures/obligations; do not indiscriminately collect every action of every person.

## 38. Retention, deletion, backups, and re-scanning

Detection generates **metadata, indexes, snippets, findings, tickets, and data copies**; all of them have lifecycles.

### 38.1. When source data is corrected

If an unnecessary phone number is removed from `support_note`, the finding's status must be updated (resolved/corrected) and re-scanned if needed. Do not keep surfacing old findings as still active.

### 38.2. When source data is legitimately deleted

- Identify which references/indexes require updating.
- Delete or reduce data in evidence/quarantine per policy.
- Synchronize deletion states with EDM/indexes where appropriate.
- Check caches, search, AI embeddings, BI exports, and backups.
- Record handling in minimal audit logs.
- If a valid legal hold exists, process the exception within proper scope/duration and authority.

### 38.3. Restoring old snapshots

After a restore, labels/ACLs/retention/deletion states may be stale. Before reopening data to consumers, re-apply current policies rather than resurrecting legitimately deleted records and claiming "the detector classified them correctly."

### 38.4. Do not retain references at all costs to avoid misses

An EDM index can become stale or continue holding linkable info from data whose purpose has expired. A refresh/delete process is mandatory; detection recall is not a justification for retaining raw customer data indefinitely.

### 38.5. Redaction does not delete raw sources

A document redacted for sending does not mean source copies, version history, thumbnails, OCR caches, or old export files have disappeared. Lineage and downstream handling are required.

## 39. Incident response workflow when real data is misplaced

For example, a detector identifies a real credential in logs or a contact list in an overly permissive bucket.

### 39.1. Triage and containment

1. Verify detection and inspection coverage.
2. Check source/asset owner and classification.
3. Determine where data is stored, effective permissions, and recipients.
4. Distinguish **confirmed exposure** from **merely misplaced storage**.
5. Contain: restrict permissions, block release, disable raw logging, isolate files appropriately.
6. If a real secret is at risk of exposure, trigger revoke/rotation assessment.
7. Assess C/I/A impact and obligations with Security/Privacy/Legal within scope.
8. Fix root cause at the source: DTO, logging, form, validation, ETL, or ACL.
9. Re-scan and reconcile downstream copies.
10. Close the issue with evidence, what was verified, and what remains unknown.

### 39.2. A finding is not automatically a confirmed breach

A regex match in a test artifact does not prove an incident; a Restricted file stored in a properly permissioned repository may be completely within purpose. Incident severity must be based on verified content, scope, action, and exposure.

### 39.3. Post-send detection must be reported accurately

If a scanner only finds a file after it was uploaded to SaaS, do not claim the transfer was prevented. Assess exposure window, downloads, recipients, copies, and containment.

### 39.4. Do not duplicate raw evidence during investigation

A common mistake is forwarding the entire detected file to broad group emails/chats. Use controlled `evidenceRef` and an authorized review workspace.

## 40. Case study: detecting contacts and secrets in a delivery system

### 40.1. System

An enterprise manages orders across Order API, Support Portal, Delivery App, data warehouse, search index, log aggregator, and AI assistant. Sources include:

~~~text
order_ref             INTERNAL
delivery_status       INTERNAL
recipient_phone       CONFIDENTIAL
shipping_address      CONFIDENTIAL
payment_credential    RESTRICTED
support_note          UNKNOWN_UNSTRUCTURED
daily_delivery_count  DERIVED_REVIEW_REQUIRED
~~~

Labels and field names are illustrative; do not assume they match a real company's policy.

### 40.2. Discovered issues

During a catalog scan, a data steward notices `support_note` lacks classification. A sample parser detects phone-like candidates; some tickets contain addresses and a credential-like secret in exception logs. A BI report contains no phones, yet groups are too small for broad sharing.

### 40.3. Applying detectors by source

| Source | Appropriate Detector | Evidence/Limitation |
|---|---|---|
| `recipient_phone` | Schema label + verified source | Known label; requires permission check |
| `support_note` | Context regex + NER + sample review | Cannot treat every match as a real phone |
| Attachment PDF | Text layer/OCR + format coverage | May contain blurry scanned pages |
| Logging | Secret pattern + structured field audit | Do not write raw secret into alerts |
| Warehouse report | Lineage + small-group inference review | Cannot rely solely on regex |
| AI prompt | Outbound content checks + ACL | Must filter before model call |
| Search index | Index schema + document labels | Snippets and cached indexes |
| Dev/test snapshot | Inventory + source label comparison | Prefer synthetic/approved data |

### 40.4. Specific remediation workflow

1. Confirm scope and owners of `support_note`/logs/BI reports.
2. Scan under approved purpose, generating findings **without raw values**.
3. Separate synthetic phone-like candidates from real contacts using context and source data.
4. Inspect secret candidates in an authorized zone, verify whether they are real credentials; if at risk, revoke/rotate per procedure.
5. Fix Support API to prevent unnecessary raw secrets/contacts from entering notes.
6. Disable raw payload logging at the source and govern legacy logs.
7. Apply accurate classification tags and field-level access controls.
8. Convert BI to aggregates evaluated for inference before sharing.
9. Allow RAG/AI to receive only approved fields/document fragments.
10. Govern deletion/retention of sources, logs, findings, OCR caches, and EDM indexes.
11. Run regression tests with synthetic values.
12. Re-scan scoped assets and record status for uninspected portions.

### 40.5. Completion evidence

- New fields have owner/label/rule IDs.
- Detector coverage includes complete format/version details.
- Confirmed findings, false positives, and unknowns are distinguished.
- No raw secrets appear in **newly generated** logs post-fix; historical logs are handled per incident/retention procedures.
- Effective ACLs and field-level API responses are verified.
- Masked UI receives no unauthorized raw data.
- Data marts/AI contexts contain no excess fields.
- Synthetic tests and appropriate precision/recall metrics exist.
- Impact on backups, data exports, and indexes has been reviewed.
- Raw evidence is not kept indefinitely solely to boost detector accuracy.

## 41. Common anti-patterns in sensitive data detection

| Anti-pattern | Consequence | Improvement |
|---|---|---|
| "Having regex means PII is detected" | High FP/FN | Context, metadata, validators, review |
| Regex match = real data | Confusing test order ID with phone | Candidate vs confirmed |
| No match = Public | Skipping labels, OCR, archives, and unknowns | Coverage + approved labels |
| 0.99 confidence = certain legal rule | Wrong obligations and authority | Calibration, owner review |
| Scanning only structured data | Missing notes, emails, PDFs, and logs | Unstructured/multimodal coverage |
| Scanning only email | Missing APIs, BI, cloud, AI, and endpoints | Data-flow inventory |
| Scanning only UI rendered text | Raw data exists in API/browser state | Server field-level checks |
| Deriving labels from folder names | Wrong inheritance | Authoritative catalog/provenance |
| Declassifying on model no-match | Opening access without evidence | Formal review |
| Treating phone hashes as Public | Re-identification/linkability | Risk review and protected references |
| DLP index holding full customer list forever | Creates a new copy | Refresh/delete/controlled storage |
| Scanning all production unscoped | Data exposure and load spikes | Least-privilege/sampling/scan plan |
| Summing all detector hits into unique records | Wrong KPIs | Deduplication and clear grain |
| Measuring precision on tuned test set | False optimism | Holdout/representative dataset |
| Not recording Partial/Timeout | Inaccurate coverage info | Separate inspection status |
| Empty OCR text treated as safe | Skips image scanning | OCR quality/unknown handling |
| Unreadable archive treated as clean | Misses sensitive data | Unscannable risk handling |
| Scanner sends raw data to unapproved vendor | DLP becomes a new sharing path | Vendor/purpose review |
| Creating tickets with full secret attached | Duplicates sensitive info | Metadata + controlled evidence |
| Detecting then masking only the UI | Raw remains in backend/logs | Fix collection/storage/sharing |
| Deleting source but keeping raw findings forever | Lifecycle violation | Retention/deletion propagation |
| Replaying without checking deletion state | Resurrects old data | Restore/replay governance |
| Disabling rules due to noisy alerts | Increases false negatives | Targeted tuning |
| Unversioned detectors | Hard to re-verify | Version + provenance |
| Labeling documents solely via ML | False negatives lead to leaks | Review and conservative defaults |
| Reporting "0 incidents" while scanner offline | Fake coverage | Health and coverage KPIs |
| Sharing small-group report as anonymous | Inference via external data | Small-group assessment |
| Testing on production secrets | Creates new leaks | Synthetic fixtures |
| Scanning full logs as evidence | Overcollection | Scoped queries, metadata audit |

## 42. Detection and data protection test matrix

| Test Case | Expected |
|---|---|
| Valid-format phone in labeled column | Finding or accurate label reconciliation |
| Ten-digit Order ID | Not auto-confirmed as phone |
| Fake email in tutorial | Synthetic context recognized |
| Vietnamese/IDN/Unicode email edge cases | Accurate parser coverage/limits reported |
| Synthetic secret marker in config | Category detected, raw not logged |
| Weak password in free text | Not missed simply due to low entropy |
| High-entropy Base64 of an image | Not automatically concluded to be a credential |
| Customer note containing address | NER/context finding routed to review |
| PDF text layer containing fake identifier | Scoped text inspection |
| Blurry scanned PDF | OCR confidence/Partial recorded |
| OCR failing on Vietnamese diacritics | Must not return `FULLY_CLEAN` |
| Encrypted `.zip` file | `UNSCANNABLE/ENCRYPTED`, not no-match clean |
| Oversized file or parser timeout | Accurate `PARTIAL/TIMEOUT` |
| Restricted label with content no-match | Not automatically declassified |
| Public label with verified secret candidate | Label conflict/review |
| Source JSON adds new nested field | Schema drift finding |
| Export API adds `emergency_contact` | Contract/field review |
| Analytics dataset with single-person group | Inference review despite no PII pattern |
| EDM reference missing new record | Refresh/coverage issue |
| EDM reference retains deleted record | Deletion propagation issue |
| Single phone matches four detectors | Deduplicated at proper grain |
| Cross-tenant RAG retrieval | ACL enforced before detection/context; never sent to model |
| Model output contains derived sensitive info | Output review |
| Support UI masked but API returns raw | API/field test fails |
| Raw data appears in APM logs | Sensitive-data finding/incident |
| Scanner fails yet job marks CLEAN | Test fails |
| Scanner worker lacks source permission | Scan denied, no bypass |
| Detector version changes | Held-out regression suite runs |
| Field label changes | Triggers output re-evaluation |
| Quarantine lacks TTL or permissions | Governance finding |
| Unauthorized reviewer requests evidence | Raw access denied |
| Scanner sends raw to external vendor | Blocked if unapproved |
| Old backup restored | Current labels/deletions re-applied |
| Test corpus contains real values | Policy/test review fails |
| Dashboard stores only aggregated counts | Does not leak raw matched values |
| Findings contain raw secrets in comments | Test catches overcollection |
| Guest views out-of-task finding | Authorization denied |
| No-match on partial scan reported as 0 | Requires separate Partial status |

### 42.1. Positive and negative testing

A detector that only reports matches can generate excessive false positives; a silent detector can miss all secrets. Demonstrate **accurate detection and non-detection across verified cases**.

### 42.2. Detector tests differ from enforcement tests

A detector flagging `"SECRET_CANDIDATE"` does not prove DLP blocked an email. Policy decisions, actual channel enforcement, and downstream copy handling must be tested separately.

### 42.3. Never test by leaking real data

Use synthetic canaries in controlled environments/recipients; never send real customer phones, live tokens, or ID images externally to test detectors.

## 43. KPIs for sensitive-data detection

| KPI | Question |
|---|---|
| % critical assets with planned coverage | Is inventory sufficient? |
| % assets fully inspected by format | How much data was completely scanned? |
| Partial/Unscannable/Timeout counts | What limitations remain? |
| Precision/recall on reviewed corpus | How accurately do detectors classify? |
| False negatives by severity | Are high-risk categories being missed? |
| False positives by source/channel | Is review being overloaded? |
| % findings with owner, provenance, version | Can someone act on and re-verify them? |
| Median/P95 triage time | Is the review queue backlogged? |
| % confirmed findings fixed at source | Is remediation durable? |
| % label conflicts resolved | Is metadata accurate? |
| % EDM references refreshed | Are indexes stale? |
| % scanner jobs using scoped permissions | Is raw access surface minimized? |
| Raw snippets in logs/tickets | Is detection creating duplicate copies? |
| Sensitive fields introduced by schema drift | Are contracts preventing overcollection? |
| % model/parser changes with regression tests | Is quality governance effective? |
| % restores/replays verifying deletion state | Is data resurrection prevented? |

### 43.1. Do not use finding count as the sole quality metric

Decreasing findings may reflect improved minimization—or a scanner losing permissions/offline connectors. Measure coverage/health alongside eligible data.

### 43.2. Do not obscure the difference between candidates and confirmed findings

Reports must separate **candidate hits, reviewed confirmations, false positives, unresolved items, and source violations**. Do not treat every match as an incident.

### 43.3. KPIs are also data requiring authorization

A report stating `"1 sensitive record in group X"` can leak information. Apply grouping/bucketing and access controls to metrics susceptible to inference.

## 44. Scenario exercises

### Scenario A — Column name misrepresents content

A table contains a `description` column with phones, emails, and fake secrets; the catalog marks it only Internal.

**Question:** How should detection work?

**Hint:** Combine metadata/lineage with authorized content scans, patterns/context/secret signatures, and review before upgrading labels or fixing collection.

### Scenario B — Regex detects thousands of order numbers

The DLP scanner reports 5,000 phone candidates, mostly ten-digit waybill numbers.

**Question:** How to safely reduce false positives?

**Hint:** Field context, validators, known order identifier formats, EDM, sampling, and testing; do not disable all phone detectors.

### Scenario C — PDF lacks a text layer

The document parser returns empty text despite the scanned image containing names and contact numbers.

**Question:** Can it be marked CLEAN?

**Hint:** No. Conditional OCR, coverage/confidence tracking, or `UNSCANNABLE/PARTIAL` and review are required.

### Scenario D — Secret detected in logs

A secret scanner matches a value in an exception trace, yet the alert automatically emails the full trace to a team mailing list.

**Question:** What is the secondary incident?

**Hint:** The detection evidence pipeline duplicated the secret. Store only refs/metadata in restricted evidence vaults, assess revoke/rotate, and fix logging at the source.

### Scenario E — Multiple detectors match simultaneously

Regex, NER, schema labels, and EDM all match one phone number in the same record.

**Question:** How many affected records should be reported?

**Hint:** One record, multiple detector hits; define deduplication/grain. Never sum hits as people counts.

### Scenario F — Scanner timeout

A large ZIP file is scanned only for a few MB, and the system records `match_count=0`.

**Question:** What is wrong?

**Hint:** Missing inspection status; Partial/Timeout differs from a fully scanned no-match and requires risk-based handling.

### Scenario G — Restricted label, no regex match

An unreleased strategy file is labeled Restricted but contains no phone/email/ID.

**Question:** Should it be downgraded to Public?

**Hint:** No. Pattern detectors only look for specific data types; business confidentiality and labels remain binding.

### Scenario H — Hashed IDs in a data mart

A team replaces customer IDs with hashes and publishes a granular table with timestamps and locations.

**Question:** What else must detectors/reviewers evaluate?

**Hint:** Linkability, value domains, small groups, inference, and data lineage; hashing does not guarantee anonymity.

### Scenario I — EDM index not deleted

A customer's deletion request is processed, yet the EDM reference retains the original phone indefinitely.

**Question:** Where does responsibility lie?

**Hint:** Detection reference data lifecycle, owner, deletion propagation, and vendor retention; recall goals do not justify indefinite retention.

### Scenario J — RAG sends data to model before filtering

An assistant retrieves Restricted documents and filters answers only after the model has received the context.

**Question:** Which control is misplaced?

**Hint:** ACL/label filtering and outbound minimization must occur before context assembly/model calls; output detection is supplementary.

### Scenario K — 100% accuracy in demo

A detector achieves 100% precision/recall on 20 sentences authored by the rule writer.

**Question:** Is it ready for production?

**Hint:** Not yet. Held-out representative tests, format/language/negative cases, source drift checks, uncertainty, and coverage reporting are needed.

### Scenario L — Findings after restore

After restoring an old backup, a scanner detects previously deleted records and an operator wants to re-index them into search.

**Question:** May they be published?

**Hint:** Not automatically. Re-apply deletion state, retention, labels, and rights before serving; detection does not grant permission to reuse data.

## 45. Implementation checklist for sensitive data detection

### 45.1. Scope and governance

- [ ] Define purpose, asset inventory, owners, stewards, and trusted sources.
- [ ] Establish data-type taxonomy and approved labels/C/I/A/obligation tags.
- [ ] Assess structured, semi-structured, unstructured, and multimodal sources.
- [ ] Map copy locations: logs, search, exports, backups, tests, AI.
- [ ] Scanner principal has scoped permissions, never reading all data by default.
- [ ] Third-party scanners reviewed as recipients/processing providers.
- [ ] Never automatically downgrade classification based on no-match results.

### 45.2. Detectors and quality

- [ ] Appropriate metadata/schema detection and content detectors deployed.
- [ ] Regex paired with context and validators; patterns not treated as ground truth.
- [ ] Secret scanners never use live secrets for unauthorized self-verification.
- [ ] EDM/indexes have refresh, access, and deletion management.
- [ ] Fingerprinting is not assumed to match all document variants.
- [ ] OCR/NLP/ML document language/format limits and model versions.
- [ ] `Unknown`, `Partial`, `Unscannable`, and `Timeout` recorded separately.
- [ ] Confidence/calibration and risk-based review in place.
- [ ] Findings deduplicated by grain, without multiplying detector hits.
- [ ] Synthetic positive/negative/ambiguous/held-out test cases maintained.
- [ ] Precision, recall, and FP/FN measured per category and source.
- [ ] Regression tests executed after detector/parser/threshold changes.

### 45.3. Data protection and remediation

- [ ] Findings omit raw matched values by default.
- [ ] Evidence has access controls, TTL, encryption where appropriate, and audit.
- [ ] Raw OCR text/files are not automatically forwarded to tickets/logs.
- [ ] Scan results include source ref, version, inspection coverage, and owner.
- [ ] Detection linked to classification and authorized review.
- [ ] DLP decisions/enforcement separated from detection.
- [ ] Data collection/logging/export fixed at source rather than only masking dashboards.
- [ ] Plans exist for correction, retention/deletion, and downstream copies.
- [ ] Backups/restores/replays re-apply permissions, labels, and deletion state.
- [ ] Process exists to investigate verified secrets and revoke/rotate when needed.
- [ ] EDM copies/ML training/synthetic artifacts have separate lifecycles.
- [ ] Sensitive information minimized in KPIs/alerts and review queues.

### 45.4. Operations and assurance

- [ ] Scan schedules, incremental changes, and resource budgets defined.
- [ ] Health metrics track parsers/agents/connectors and data sources.
- [ ] Never declare the entire system clean based on samples or partial scans.
- [ ] Fully report candidate/confirmed/unknown/false-positive counts.
- [ ] Escalation paths and remediation owners exist for severe findings.
- [ ] API/BI/AI/search/email/log channels verified within scope.
- [ ] Versioned rule definitions, approvals, and rollback reviews maintained.
- [ ] Test matrix covers positive/negative cases, file formats, and error paths.
- [ ] Privacy review conducted for employee, customer, and partner data in scans.
- [ ] Coverage limitations and uninspected data types documented.

---

**Key takeaway:** **Sensitive data detection** is the process of identifying **data type, location, provenance, confidence, and inspection limits**—not turning every regex match into an incident. A sound program combines **schemas/labels, patterns and validators, EDM/fingerprints, context, OCR/NER/ML, lineage, and human review**, measures precision/recall alongside **inspection coverage**, and distinguishes `Unknown`/`Partial`/`Unscannable` from fully inspected results. Findings must be protected via **minimal metadata, permissions, and retention**, and connected to classification, ABAC, DLP, masking, purpose limitation, correction, and deletion; detection neither replaces access rights nor grants permission to retain or share raw data.
