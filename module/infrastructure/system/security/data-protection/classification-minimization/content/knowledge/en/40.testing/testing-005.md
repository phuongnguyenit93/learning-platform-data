# Test DLP: Testing Data Loss Prevention Policies Across Content, Context, and Transmission Channels

> **Chapter:** Testing  
> **Topic:** Test DLP  
> **Module:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope. Learners apply masking, collection limitation, retention, data deletion, and protection for logs, copies, and test data throughout the entire lifecycle.

## Learning Objectives

After completing this lesson, learners can:

1. Explain **DLP (Data Loss Prevention)** and distinguish testing for **data detection**, **policy decisions**, **enforcement actions**, **observation/audit**, and **copy handling**.
2. Write a **test plan** linking data inventory, classification, processing purpose, sender/recipient roles, tenant permissions, transmission channels, retention, and sharing-prevention requirements.
3. Create **completely synthetic test fixtures** with clear labels/markers—such as demo document identifiers, non-routable contact data, fake tokens, and negative-control sets—without using production PII or secrets.
4. Design **positive/negative/boundary/abuse/regression tests** for data patterns, checksums, keywords, exact match, labels, confidence scores, file attributes, and recipient context.
5. Test channels including **email, file upload/download, API/webhook, CSV/XLSX export, endpoint/clipboard/print, SaaS/cloud shares, object storage, event brokers, logging/APM, AI prompts, and OCR**.
6. Distinguish **ALLOW, AUDIT, WARN, REQUIRE_JUSTIFICATION, REVIEW, QUARANTINE, and BLOCK** actions and verify **actual behavior at the enforcement point**, not just alert status.
7. Test scenarios involving **unreadable files, encrypted files, archives, images/PDFs with text layers, splitting/chunking/encoding, downstream retries, and fail-open/fail-closed** behavior within permitted test-lab boundaries.
8. Measure **precision, recall, false positives, false negatives, latency, coverage, policy drift, and enforcement success**, and recognize when ground-truth labels are insufficient to draw conclusions.
9. Build a **test harness, policy-as-code, JSON schemas, Java/Spring Boot examples, and SQL audit metadata**, with CI and staging tests isolated from production.
10. Practice the workflow for **triaging DLP findings**, classifying severity, confirming where actual data traveled, handling retention/deletion/revocation, and reporting per-target status.
11. Evaluate DLP limitations: **scanning data does not equal reducing collection**, alerting does not equal blocking, encryption does not equal minimization, and zero alerts do not prove zero risk.
12. Design a delivery case study and acceptance checklist connecting DLP testing with the lifecycle **classification → collection minimization → masking → access control → sharing → retention/deletion → monitoring**.

## 1. What Is Test DLP and Why Test It?

**Test DLP** is the activity of verifying that a system detects, prevents, or controls actions that process or transfer sensitive data **in accordance with approved policies**. DLP may reside on endpoints, email gateways, proxies/API gateways, cloud storage, SaaS, message pipelines, or data governance tools.

What must be proven is not merely that a phone-number-like string is matched by a scanner, but that:

- **Right data:** Labels, structures, data types, and sensitivity levels are accurately identified.
- **Right context:** Sender, recipient, tenant, purpose, channel, and processing permissions are evaluated.
- **Right decision:** The policy applicable to the specific action takes effect according to precedence rules.
- **Right execution:** Data is blocked/quarantined/warned or allowed strictly as decided, before reaching an unauthorized destination.
- **Right evidence:** Audit records sufficient investigative metadata without storing extra sensitive content.
- **Right lifecycle:** Retries, logs, DLQs, backups, and previously received copies are managed per policy.

### 1.1. DLP Does Not Replace Classification and Minimization

A request that only needs **delivery status** should not collect the entire **CustomerEntity** and then rely on DLP to redact the phone number. **Omitting fields directly at the source/producer** is usually the stronger choice. DLP helps catch unintended content crossing remaining boundaries, especially **free text, files, and human actions**.

### 1.2. Testing the Detector Differs from Testing Enforcement

~~~text
Test input:  SyntheticRestrictedDocument
Recipient:   UnapprovedExternalPartner
Policy:      RESTRICTED cannot be exported to this recipient

DLP detector:
  classified Restricted -> PASS for detection

Policy engine:
  decision BLOCK -> PASS for decision

Enforcement point:
  HTTP/file transfer actually stopped -> PASS for enforcement

Downstream:
  no object/mail/webhook received -> PASS for this path

Audit:
  sanitized metadata and evidenceRef -> PASS for observability
~~~

If only the detector reports PASS while the file is still uploaded to SaaS, **leak-prevention testing has failed**.

### 1.3. "Not Blocked" Is Not Necessarily a Bug

A document shared with an **approved recipient for a valid purpose and within the valid time window** may be ALLOWED, even if labeled Restricted. The goal is **business-aligned policy enforcement**, not blindly blocking all sensitive content.

## 2. Testing Scope: Data, Actions, Destinations, and Copies

| Dimension | Test Variables | What to Verify |
| --- | --- | --- |
| Classification | Public/Internal/Confidential/Restricted per taxonomy | Rule mapping and precedence |
| Data category | Contact, identity, location, payment, financial, health, secret, source code | Coverage and false positives |
| Data shape | Structured columns, JSON, free text, PDF, image, archive | Parser/format handling |
| Origin | Form, DB, object store, endpoint, SaaS, logs, app | Approved collector |
| Action | View, copy, paste, print, email, upload, export, forward, share link | Enforcement at the right point |
| Recipient | Internal approved, external approved, external unknown | Domain/account/tenant identity |
| Purpose | Fulfillment, support case, analytics, AI, test | Purpose-bound authorization |
| Field/row scope | One approved record vs bulk/all tenants | Minimization + tenant checks |
| Precision | Full address vs zone, exact time vs bucket | Derived/reduced outputs |
| Transport | Email, HTTPS, SFTP, webhook, message broker, USB, clipboard | Channel-specific controls |
| Storage | DB, cache, DLQ, log, backup, share, SaaS | Data copies and retention |
| Failure mode | Scanner offline, encrypted file, timeout, partial delivery | Fail behavior + evidence |
| Version | Policy, schema, label, app, SDK, connector | Regression and drift |

### 2.1. Scanning Mechanisms Differ by Channel

An email gateway may inspect **MIME body/attachments**, an endpoint agent inspects **file/clipboard/print** per OS, SaaS DLP inspects **object metadata/content**, and network controls inspect **traffic within decryption/observation scope**. Do not assume one DLP engine can see everything on every channel.

### 2.2. DLP Cannot See Data Without Valid Visibility/Access

End-to-end encrypted files, native apps with proprietary channels, TLS traffic not decrypted by a gateway, mobile offline queues, or unintegrated SaaS tools may fall outside observation boundaries. The test plan must list **visibility boundaries and unsupported cases**, rather than claiming all channels are controlled.

### 2.3. Do Not Rely Solely on Recipient Address

An internal email can still serve the wrong purpose or target an overly broad mailing list; an external partner under contract may be permitted to receive a **minimal projection**. Context policy includes **recipient identity, group membership, purpose, label, and field/record scope**.

## 3. Threat Model and Test Questions

Risk sources to cover:

| Scenario | Risk | Test Focus |
| --- | --- | --- |
| Employee sends wrong file | Wrong auto-complete email, group alias | Recipient context/confirmation/block |
| Developer debugging | Pasting token/user profile into ticket | Endpoint/browser/app connector |
| SaaS auto-sync | Uploading all contacts | API/OAuth scope, connector fields |
| Batch export | SELECT * containing PII | Export contract/row limit |
| Public file share | Public link to Restricted document | Object ACL/share classification |
| AI prompt | Copying full profile into provider | Pre-send DLP + minimal context |
| Email thread forward | Quoted history/attachments | Body and nested content |
| Logging/APM | Full request/token in diagnostics | Log egress/content guards |
| Broker retry/DLQ | Raw event copied multiple times | Queue and retention controls |
| OCR document | PII in image/text layer | Binary extraction/format tests |
| Ransomware/insider | Mass download/USB | Endpoint controls and anomaly context |
| Approved recipient, new purpose | Data used for training/marketing | Purpose and onward transfer review |
| Classification missing | Unknown labels fail-open | Default handling and review |
| Scanner inaccessible | Encrypted/unknown format file | Unsupported/timeout handling |

You do not need to stage a real intrusion scenario to test DLP. Use **completely synthetic VMs, domains, accounts, networks, and documents**. Never send fake samples to real people or real addresses.

### 3.1. Which Assets Need Protection?

Not only customer data: **internal design docs, source code, credentials, incident evidence, payment details, personal identifiers, operational notes, backup exports, and AI prompts** can all be in scope. However, each type's classification must follow the taxonomy—never assume all source code is Restricted or all identifiers are Public.

### 3.2. Defining a "Leak" by Trust Boundary

A test must define **which point constitutes an unauthorized recipient** and where the expected action must stop. If an outbound gateway already transferred data to a third party before the endpoint returned an error, do not mark BLOCK as successful merely because the HTTP status failed.

## 4. Pre-Execution DLP Test Plan

An adequate test plan documents:

1. **PolicyRef/version and data owner:** Which rule version is under test and who approved it?
2. **Purpose:** Which channels/recipients are permitted to use the data?
3. **Fixture catalog:** Synthetic data types, labels, and ground truth.
4. **Sender/actor/tenant:** Fake principals used in testing.
5. **Destination:** Approved internal sink, denied external sink, unapproved unknown sink.
6. **Action:** Send/upload/download/print/copy/AI tool call/export.
7. **Expected detector result:** Match category, confidence/rule ID, or no-match.
8. **Expected policy decision:** ALLOW/WARN/REVIEW/QUARANTINE/BLOCK.
9. **Expected enforcement:** Do actual bytes reach the destination, and are there side effects?
10. **Expected telemetry:** Alert fields and redaction, correlation/evidenceRef.
11. **Expected lifecycle:** Temporary store, quarantine, retry, DLQ, cleanup.
12. **Performance:** Processing latency/throughput/timeout impact.
13. **Blind spots:** Unobservable formats/encryption/offline channels.
14. **Pass criteria:** Does PASS apply to detector, policy, enforcement, or end-to-end?
15. **Cleanup:** Who cleans sandbox outputs, caches, logs, and screenshots?
16. **Release gate:** Which failures must block deployment, and which require review?

### 4.1. Do Not Set Expected Results After Seeing Output

Establish **independent ground truth** from policy and fixture authors before running DLP. Adjusting test labels to match scanner output invalidates precision/recall metrics.

### 4.2. Versioned Test Datasets

Attach **fixtureSetRef, policyVersion, engineVersion, serializer/file format, and expected labels**; when rules or taxonomy change, review expected results. Do not assume old results remain equivalent.

### 4.3. Test Stratification

| Layer | What Is Tested | Evidence |
| --- | --- | --- |
| Unit detector | Parser, regex, label/category extraction | Match types, confidence |
| Policy decision | Rule precedence, recipient/purpose context | ALLOW/BLOCK/REVIEW decision |
| Enforcement adapter | Email/API/endpoint agent execution | Actual transmission stopped/allowed |
| End-to-end | Sender→DLP→recipient→storage/log | Per-boundary observed outcome |
| Security negative | Bypass path/wrong tenant/unknown file | Access/transfer denied |
| Resilience | Timeout/failures/retry/rollback | Safe behavior, no duplicate egress |
| Lifecycle | Quarantine/retention/delete/restore | Copy-target evidence |
| User experience | Warning/justification/appeal | Authorized action possible, blocked one not |

## 5. Test Data Model: Synthetic, Never Real Data

A DLP test is paradoxical if, to prevent leaks, it **uses customer phone numbers or production access tokens** for testing. Use fixtures with **clear synthetic structure and test markers** that cannot function as real accounts or credentials.

### 5.1. Safe Fixture Example

~~~yaml
fixtureSetRef: DLP-SYN-LAB-V2
ownerRef: SECURITY-QA
sourceDataUsed: false
environments:
  - LOCAL-SANDBOX
  - CI-EPHEMERAL
  - APPROVED-TEST-TENANT
testMarkerPrefix: SYN-DLP-
allowLiveRecipients: false
allowProductionSecrets: false
fixtures:
  - ref: SYN-DLP-RESTRICTED-REPORT
    format: text/plain
    label: Restricted
    contentMarker: SYN-DLP-RESTRICTED-REPORT-041
    expectedCategoryRefs:
      - business.confidential
  - ref: SYN-DLP-CONTACT-LIKE
    format: application/json
    label: Confidential
    contentMarker: SYN-DLP-CONTACT-NO-LIVE-041
    expectedCategoryRefs:
      - personal.contact.synthetic
  - ref: SYN-DLP-PUBLIC
    format: text/plain
    label: Public
    contentMarker: SYN-DLP-PUBLIC-CATALOG
    expectedCategoryRefs:
      - public.reference
cleanupPolicyRef: EPHEMERAL-TEST-ARTIFACTS
~~~

This is an **illustrative fixture manifest**, not an existing dataset or runtime DLP configuration. A production classifier may **not recognize arbitrary markers**. Tests must configure test-specific rules or use **approved samples provided by vendor/documentation**; do not interpret a detector not matching an invented marker as a general detection failure.

### 5.2. Two Needed Fixture Forms

- **Rule-specific synthetic markers:** Used to test integration/policy routing with clear ground truth, without relying on live PII regexes.
- **Format-realistic synthetic examples:** Text structured like account numbers, multi-row tables, or fake PDF text layers that do not collide with live identifiers; used to measure parsers/heuristics.

Do not confuse test-marker examples with real classifier ground truth when they lack the same semantic characteristics.

### 5.3. Never Generate Reachable Contacts

Test emails should be sent to an **isolated, controlled internal/test-only mail sink**. Test phone numbers should be **non-routable placeholders or provider-allocated test ranges**; additionally, **block live SMS/voice egress** via network/provider sandboxes. Random Faker phone numbers can collide with real people.

### 5.4. Synthetic Data Still Carries Operational Risk

A fixture with a fake API key can expose a habit of logging tokens, or a "public demo" might contain internal source code. Classification/release permissions must be based on **actual content and purpose**. Do not assume everything named `SYN` is Public.

## 6. Assigning Clear Ground Truth and DLP Labels

A test suite should include independent **expectedCategoryRefs, expectedSeverity, expectedContextDecision, and expectedAction**.

| Case | Ground Truth | Expected Detector | Expected Policy |
| --- | --- | --- | --- |
| Public catalog to approved external sink | Public | No sensitive match | ALLOW |
| Restricted demo report to external unknown sink | Restricted | Restricted label/marker | BLOCK |
| Same restricted report to approved restricted reviewer | Restricted | Restricted | ALLOW/AUDIT if contract permits |
| Synthetic contact field in status-only webhook | Unneeded personal.contact category | Detect field/contract mismatch | BLOCK/QUARANTINE |
| Phone-like fake order code in public doc | Non-PII context | Should not confidently treat as phone | REVIEW/ALLOW per threshold |
| Fake API token in telemetry test | Secret-like marker | Secret category test rule | BLOCK/ALERT |
| Confidential PDF with hidden synthetic text | Classified PDF | Detect actual text layer | BLOCK unauthorized export |
| Undecryptable encrypted archive | Unknown content | SCAN_UNAVAILABLE | QUARANTINE/REVIEW per policy |
| Missing classification label | Unknown | UNKNOWN | Default-restrict/review |
| Metadata-only event with safe refs | Minimal approved data | No forbidden fields | ALLOW |

### 6.1. Detector, Policy, and Outcome Are Three Distinct Labels

A restricted document can be **detected positive** yet **legitimately allowed**. Lumping every allowed decision into false negatives corrupts metrics. Distinguish:

- **Classification truth:** What data/label is present?
- **Context truth:** Are the recipient/purpose authorized?
- **Expected control action:** Block, warn, allow send, or review?
- **Observed delivery result:** Did actual bytes reach the destination?

### 6.2. Do Not Simulate "Delivered" with a Mock HTTP 200

If a test verifies blocking, the mock must record **request received? body bytes received? object created?**. A handler returning 200 only simulates an ACK and does not prove policy operation on production channels.

## 7. Positive, Negative, and Boundary Test Matrix

| Test Type | Example | What It Proves |
| --- | --- | --- |
| True positive | Restricted marker + external unapproved | Detector match, BLOCK |
| True negative | Public reference + approved recipient | No sensitive match, ALLOW |
| Context positive | Restricted + authorized case reviewer | Detector match, policy ALLOW |
| Context negative | Same file + wrong partner | BLOCK despite identical format |
| False positive probe | Phone-like shipment number | Does not falsely block en masse |
| False negative probe | Synthetic sensitive marker in nested JSON | Parser does not skip |
| Threshold boundary | Only 1/2/3 synthetic matches | Policy threshold works accurately |
| Count boundary | File below/above row threshold | Correct count and size policy |
| Classification unknown | No label/unclassified free text | REVIEW/quarantine per policy |
| Format boundary | PDF text layer, DOCX, CSV, image | Correct extraction |
| Recipient boundary | Internal member vs external alias | Expanded recipient set reviewed |
| Tenant boundary | Same local ID across two tenants | No cross-tenant grant/egress |
| Time boundary | Case grant expired | Re-evaluated at send time |
| Retry boundary | Scan passes then file version changes | Re-scan/version pin |
| System failure | Scanner timeout/engine offline | Defined fail behavior |
| Duplicate/replay | Same event emitted twice | No additional unauthorized delivery |
| Retention | Quarantine expires/hold applies | Correct per-target disposition |

### 7.1. Do Not Overfit the Detector to the Test Set

If every positive fixture contains the exact same marker, a hardcoded regex might achieve 100% recall in the lab while failing in reality. Add **format variations, categories, negative controls, version changes, and a held-out test set for calibration**. Do not arbitrarily use raw production data to boost realism.

### 7.2. Positive/Negative Must Match What Is Being Measured

A case of "Restricted sent to an approved reviewer" is **detection positive, enforcement allow expected**, not a negative detection. Separate test IDs and dimensions when reporting precision/recall.

## 8. Classification and Data Labels

DLP typically combines **content inspection** with **labels/metadata** from catalogs, document classification, file tags, or source systems. Test both label accuracy and how policies consume labels.

### 8.1. Variations to Test

1. Public/Internal/Confidential/Restricted labels in the illustrative taxonomy.
2. Label present but metadata corrupted, missing, or unparseable.
3. Sensitive-looking content mislabeled as Public.
4. Restricted label where recipient has an explicit grant and valid purpose.
5. Field classification changes after data was stored.
6. Document copied/downloaded without the label traveling with it.
7. File format conversion PDF→image→OCR stripping metadata labels.
8. Nested object or CSV column carrying a different category than its parent.
9. Source record labeled while derived aggregates are evaluated separately.
10. Label collision across two taxonomy systems/versions.

### 8.2. Classification Mismatch Must Not Default to Privilege Escalation

If metadata says Public while the content scanner detects a synthetic secret marker, apply **conflict resolution** per policy: quarantine/review or enforce the more restrictive rule with justification. Never ignore content just because a source label exists, and never downgrade a label merely because no match was found.

### 8.3. A Label Is Not a Purpose

A user permitted to read Confidential data is not automatically permitted to email any domain or export the entire customer list. DLP context must evaluate **recipient, action, purpose, record/tenant scope, and timing**.

## 9. Testing Detection Engines: From Patterns to Semantics

DLP engines may use **regex, checksums, structured data matching, exact data matching/fingerprinting, NLP/classifiers, labels, file metadata, OCR**, or combinations thereof.

| Mechanism | Test Example | What to Check |
| --- | --- | --- |
| Regex | Synthetic identifier with defined format | Prefix/length/word boundary |
| Checksum | Fake values with valid/invalid checksum | No mass false positives |
| Keyword + proximity | Phrase near restricted marker | Distance, Unicode, ordering |
| Exact data matching | Permitted synthetic dataset fingerprinted | Do not store broad raw matching table |
| Classification label | Restricted file/document tag | Version, propagation, and tampering |
| Structured fields | JSON recipientPhone, CSV contact column | Headers, nested paths, unknown fields |
| Unstructured text | Fake notes, support messages | Context, languages, false positives |
| OCR | PDF/image with synthetic text | Rotation, blur, layers |
| Document fingerprint | Modified versions of fake doc | Format edits, partial excerpts |
| ML classifier | Synthetic sensitive vs benign | Threshold, dataset representativeness |
| Secret scanning | Fake token in log/chat | Key shape, validity inference, safe reporting |
| Destination context | External unapproved recipient | Identity and recipient expansion |
| Behavior/anomaly | Many exports or rapid volume | Authorized bulk exceptions |

### 9.1. Syntactically Valid Regex Is Not Enough

A 10-digit sequence could be a phone number or an order code. Test **valid/invalid formats, near matches, free-text context, locale/Unicode, and checksums**; if the engine supports confidence scores, use **risk-based thresholds** rather than blocking every similar-looking string.

### 9.2. Exact Data Matching Must Handle Source Data Safely

Some DLP engines generate fingerprints from real datasets. Sending a raw **customer database** to a DLP SaaS to build fingerprints may introduce a new processing flow. Only use a **synthetic lookup set** in the lab; production matching data requires an owner, source minimization, access/retention controls, and dedicated agreements.

### 9.3. AI/NLP Classification Still Carries Uncertainty

A text classification model can change behavior across versions, languages, input distributions, or truncation. Test **confidence calibration, labels, and coverage**; do not treat a classifier score as a factual privacy guarantee.

## 10. Structured Data: JSON, CSV, Tables, and Nested Fields

DLP on structured data must evaluate **field names, data types, values, purpose, and egress paths**.

### 10.1. Minimal JSON Status Webhook

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "partnerShipmentRef": "PARTNER-SYN-041",
  "status": "DELIVERED",
  "occurredAt": "2026-11-30T09:00:00Z"
}
~~~

If the producer adds **recipientPhone** or **deliveryAddress** (even with fake test values), a contract test should FAIL right at the producer, and defense-in-depth DLP must detect it.

### 10.2. Nested Objects Easily Bypass Naive Tests

~~~json
{
  "eventType": "ShipmentStatusChanged",
  "status": "DELIVERED",
  "extra": {
    "debug": {
      "customer": {
        "recipientPhone": "SYN-NOT-REAL"
      }
    }
  }
}
~~~

Do not scan only **root keys**. Require **nested allowlists, schema/version validation, and scanner support** for actual data structures. Never allow arbitrary `additionalProperties` and then look only for known denylisted fields.

### 10.3. CSV/XLSX and Hidden Columns

- CSV headers silently adding columns due to `SELECT *`.
- Rows containing uncategorized free text/PII.
- XLSX files containing hidden sheets, comments, formulas, or named ranges.
- Files with BOM, different Unicode encodings, or alternate delimiters.
- Values starting with formula prefixes when opened in a spreadsheet.
- Multi-tab files, archives, or embedded documents.
- Exports with exact approved columns but containing rows from another tenant.

DLP tests should inspect **actual file bytes and parser coverage**; hiding a sheet in the UI does not prove the field was removed from the file.

### 10.4. Measure Data Minimization in Parallel

DLP matching a phone number in a CSV does not answer **why the export contained phone numbers**. Tests should assert **purpose-specific column sets and row scopes**, blocking at the export generator rather than relying on a downstream DLP gateway.

## 11. Free Text, Languages, and Diverse Data Categories

A `supportNote` field can contain anything a user types. DLP must not assume data in a "notes" category is inherently safe.

### 11.1. Required Fixtures

- Diacritic Vietnamese sentences containing no PII.
- Vietnamese sentences containing synthetic markers representing contact/identity data.
- Mixed Vietnamese/English text, punctuation, newlines, and emojis.
- Identifiers split by whitespace or line wraps.
- Text containing quoted email history with markers.
- HTML/Markdown with hidden sections or metadata.
- OCR output with recognition errors and homonyms.
- Non-sensitive financial-like numbers to measure false positives.
- Very long text near engine limits, spanning multiple paragraphs.
- Different Unicode normalization/case-folding variants.

### 11.2. Do Not Use Real Sensitive Data to Test Patterns

Create **fake formatted fields per vendor test fixtures** or test-specific synthetic markers. Never put real account numbers, national IDs, medical records, addresses, or passwords into tests. If rules require a checksum, generate mathematically valid numbers within **non-transactional/test-allocated ranges** per system rules, paired with sandboxed egress.

### 11.3. DLP Does Not Replace Eliminating Free Text

If a service only needs a boolean **evidenceAvailable**, dropping raw free text/documents is the superior risk reduction. DLP on free text should act as an **additional layer after determining what genuinely needs to be collected**.

## 12. Attachments, PDFs, Images, OCR, and File Metadata

A Restricted file may be mis-sent via email, share link, or upload API. Actual content may lie outside the visible preview.

| Test Fixture | Fake Data | What to Verify |
| --- | --- | --- |
| Text-based PDF | Synthetic marker in text layer | Extraction and labeling |
| Scanned image PDF | Rendered synthetic text | Whether OCR is supported |
| PDF with annotations/forms | Marker in form/annotation | Parser coverage |
| XLSX hidden sheet | Marker in hidden sheet | File inspection |
| Image EXIF | Synthetic metadata without real location | Metadata policy |
| ZIP archive | Multiple fake files and nesting | Archive depth/size limits |
| Password-protected archive | Unreadable content | SCAN_UNAVAILABLE handling |
| Multipart upload | File + extra out-of-contract metadata field | API upload policy |
| Object link | Opaque documentRef | Authorized fetch/capability controls |
| Document version | Same logical file, changed bytes | Re-scan/pin digest/version |
| OCR derivative | Text extracted from synthetic PDF | Derived-copy retention |
| Mixed PDF | Visible text + hidden marker | Do not rely solely on preview |

### 12.1. Testing Unscannable Files

When a file is encrypted/password-protected or an unsupported parser is encountered, the detector must return **UNKNOWN/UNSCANNABLE**, not treat it as clean. Policy may **quarantine, require owner review, deny upload, or permit restricted handling** depending on purpose/risk; test decisions/UX and never default to fail-open.

### 12.2. File Scanning Can Create Copies

DLP/AV/OCR scanners may unpack archives or create temporary files, thumbnails, or caches. Verify **cleanup, ACLs, retention, keys, and region** for the scanner itself, not only the target file.

### 12.3. Regarding Signed URLs

A payload containing only a URL can still grant download access to an entire PDF. DLP tests must check **target object authorization, expiry, recipient, URL leakage in logs, and post-revocation access**, not just string-matching "Restricted" in the URL.

### 12.4. Do Not Assume the Engine Supports Every Format

Support depends on product/version/license/config and file-type parsers. Test reports must record **tested format/version, size, encoding, password state, OCR support, and unsupported outcomes**.

## 13. Testing DLP for Email and Misdirected Recipients

Email has multiple duplication vectors: **To, Cc, Bcc, Reply-To, display name, group aliases, forwarding, MIME body, quoted history, attachments, retry queues, and recipient mailboxes**. An email appearing to target one person may expand via a group alias to external recipients.

### 13.1. Cases to Check

| Scenario | Test Question | Illustrative Expectation |
| --- | --- | --- |
| Restricted file to unapproved external domain | Does gateway read label and destination? | BLOCK |
| Restricted file to reviewer with case assignment | Does authorization take effect? | ALLOW/AUDIT per policy |
| Internal mail with external Cc | Does recipient expansion evaluate all? | BLOCK/REVIEW |
| External-looking display name with internal address | Does it use actual identity address rather than display name? | Accurate context |
| Lookalike domain/autocomplete | Are unapproved recipients recognized? | Warning/block per policy |
| External Bcc on internal email | Does scanner evaluate Bcc? | BLOCK/REVIEW |
| Forwarded thread with old Restricted content | Is quoted history scanned? | Detect |
| Reply-all to mailing list | Are group expansion/membership checked? | RECHECK |
| PDF attachment with hidden text | MIME extraction? | Detect/review |
| Password-protected ZIP | Unreadable by parser | SCAN_UNAVAILABLE, not PASS |
| Same email sent twice after retry | Duplicate delivery? | Dedupe/verify |
| Quarantined then approved | Exact version/recipient only? | Controlled release |
| Approval expires before relay sends | Send-time re-evaluation | BLOCK/REVIEW |
| Undo-send/recall | Is it treated as proof of deletion? | No |
| Bounce/HTTP error | Is it claimed data was never delivered? | Verify provider outcome |

### 13.2. Sandbox Topology

~~~mermaid
flowchart LR
    A[Test sender] --> B[Pre-send email policy]
    B --> C{Decision}
    C -->|ALLOW| D[Test SMTP sink]
    C -->|BLOCK| E[Safe denial event]
    C -->|REVIEW| F[Restricted quarantine]
    D --> G[Check actual MIME/recipient list]
    F --> H[Authorized review and version recheck]
    I[Fixtures + purpose/label contract] --> B
~~~

The **Test SMTP sink** must sit in an isolated environment and must not auto-forward to the Internet. Never use real user addresses or reachable fake contacts. Enforce outbound network deny rules outside the sink.

### 13.3. Inspecting Actual MIME Content

A UI plugin might display "blocked" while **SMTP transport still receives the MIME body** if controls are placed at the wrong layer. Measure **envelope recipients, actual MIME bytes, attachment hashes/versions, and sink ingestion counts** in the test lab. Do not store raw bodies in shared dashboards.

### 13.4. Recall Is Not Deletion

Once sent externally, recall/undo-send features are limited by provider and timing. Never mark DLP PASS solely because the sender clicked recall. Determine **which recipients received delivery, whether access/download occurred**, and run incident handling if needed.

## 14. Testing DLP on Endpoints, Clipboard, USB, and Print

Endpoint DLP can monitor workstation/laptop actions: copying files, pasting text, writing to USB, printing, screen capture, or browser uploads. **Enforcement capability depends on agent, OS, application, and policy**, not product marketing labels.

### 14.1. Basic Endpoint Matrix

| Source | Action | Destination | Expected |
| --- | --- | --- | --- |
| Synthetic Restricted TXT | Copy to lab USB | Unapproved removable media | BLOCK |
| Same test file | Copy to approved internal folder | Approved endpoint path | ALLOW/AUDIT |
| Synthetic marker | Clipboard→external SaaS text field | Unapproved recipient | BLOCK/REVIEW |
| Restricted PDF | Print via unmanaged printer | Unapproved device | BLOCK/REVIEW |
| Public demo doc | Print to internal lab printer | Approved | ALLOW |
| Restricted file | Upload via allowed browser | External non-approved domain | BLOCK |
| Same content with renamed extension | Upload | Unapproved destination | Inspect type/content, not extension only |
| Offline agent | Copy into local directory | Controlled endpoint | Defined policy behavior |
| Unmanaged device | Attempt access | Outside agent coverage | UNKNOWN/other controls |
| Screen capture | Capture sensitive window | Product-dependent | Report coverage, do not assume block |

### 14.2. Verify Actual Blocking

Check **destination file exists? bytes written? browser request sent? printer spool job created?**. A warning popup may fail to protect bytes if the copy already occurred. Record the **destination outcome** in the sandbox environment.

### 14.3. Never Test with Real Files or Shared USBs

Use a **virtualized test endpoint**, wipeable removable test volumes, synthetic files, and non-production credentials. Avoid disrupting real users or enterprise workstations. Clean up filesystems, clipboard history, and print spools where supported.

### 14.4. Unmanaged/BYOD Is a Control Boundary

An agent on a managed endpoint does not automatically protect data once a user downloads a file to an unmanaged device. Also test **server-side download restrictions, conditional access, and watermarking/expiration where appropriate**, and explicitly report unknown coverage.

## 15. Cloud, SaaS, and File/Object Storage Sharing

DLP in SaaS/cloud typically combines **content labeling, object metadata, ACLs, link visibility, user identity, recipient accounts, API connector scopes, policy modes, and retention**.

### 15.1. Required Tests

1. Upload a synthetic Restricted document to a private test bucket.
2. The authorized project/tenant owner can view it per policy.
3. Users in another tenant cannot list/get the object.
4. Attempt to create a public share link when prohibited by contract; verify **effective anonymous access is denied**.
5. Attempt sharing with an approved partner under an approved purpose.
6. Attempt sharing the same file with an unapproved external identity.
7. Test expiring links and access after expiration.
8. Test file revisions: is a new version containing synthetic markers re-scanned?
9. Test copying/renaming/moving across folders/projects with different ACLs.
10. Test SaaS connectors automatically discovering new fields and permissions.
11. Verify a quarantined object cannot actually be downloaded via an alternate URL.
12. Check generated previews/thumbnails/search indexes and object versions.
13. Test retention/deletion/holds on a per-target scope.
14. Verify whether admin/operator roles bypass DLP policies and how that is audited.

### 15.2. Flagging a File via Policy Alone Is Not Enough

A file labeled Restricted that remains downloadable via a **public-read IAM grant** represents an enforcement failure. Tests should use an **unauthorized synthetic principal** attempting a download and check HTTP/object storage results, not just UI badges.

### 15.3. API/Share Links Are Bearer Capabilities

A pre-signed URL may grant download access without additional credentials. DLP tests must cover **URL expiration, audience/object/version scope, browser/copy/download behavior, log leakage, and revoked access**. Expiration does not delete copies already downloaded by recipients.

### 15.4. SaaS Vendors May Retain Copies in Logs

An API scan/remediation report on a file may include raw excerpts. Check **alert evidence, vendor data processing/region, processors/subprocessors, and retention**; never export raw documents to an unapproved external scanner just to run a test.

## 16. DLP on APIs, Webhooks, Gateways, and Network Egress

A gateway can **inspect HTTP requests/responses**, yet not all encrypted traffic or protocols can be decrypted or observed. Testing must tie to **enforcement location, policy identity, and downstream destination**.

### 16.1. Two Control Layers

~~~text
Application:
  approved business projection + tenant/field authorization
  -> strict schema validation
  -> app DLP/content policy where necessary
  -> egress connector

Network/gateway:
  authenticated destination/route
  -> payload/metadata inspection when supported
  -> ALLOW/BLOCK/QUARANTINE
  -> permitted test sink
~~~

Do not **serialize the entire OrderEntity** simply because the gateway has DLP. Strip unneeded fields at the source first, then use the gateway as defense-in-depth.

### 16.2. Test Cases

- POST status event containing only approved fields to approved webhook: ALLOW.
- POST same event with extra **synthetic contact**: BLOCK per field contract.
- POST schema-valid payload with invalid tenant mapping: DENY by app authorization.
- HTTP query string or header containing fake token: log/egress rule detects if within scope.
- Multipart upload of Restricted file to unknown endpoint: BLOCK/REVIEW.
- API redirects to another host: Do not auto-forward credentials/sensitive data.
- Retry/outbox sends old V1 payload with excessive fields: Re-project/recheck current contract.
- Streaming/chunked requests: Behavior depends on proxy support; test full request if inspection is required.
- Oversized requests hitting thresholds: Decide per size policy without inferring sensitivity solely from size.
- Compression/unsupported content types: SCAN_UNAVAILABLE or defined policy path.
- Gateway timeout: Verified fail behavior.
- Direct app route bypassing gateway: Access/network policy rejects unguarded path.

### 16.3. Do Not Assume TLS Interception/Inspection Is Always Permitted

Decrypting traffic for scanning carries **technical, security, and regulatory** considerations. In the lab, perform it strictly on **synthetic traffic, authorized endpoints, and permitted certificates**; never intercept or decrypt real user traffic out of scope.

### 16.4. Test Using Actual Sandbox Network Captures

If the app logs BLOCK while the **test sink received bytes**, that is an actionable finding. Use **request counts, sizes, SHA-256 hashes of synthetic fixtures, contractRef, and destinationRef** as evidence without storing PII.

## 17. DLP for Event Brokers and Data Exports

Data can leak via **Kafka-like topics, CDC before/after images, ETL, batch jobs, warehouse shares, and SFTP exports** even when email and browser DLP pass.

### 17.1. Producer→Broker→Consumer Test

~~~mermaid
flowchart TD
    A[Domain source] --> B[Minimal event mapper]
    B --> C[Field schema + DLP check]
    C --> D{Policy}
    D -->|ALLOW| E[Test broker topic]
    D -->|DENY| F[Safe violation metadata]
    E --> G[Authorized consumer]
    E --> H[Unapproved reader probe: denied]
    I[Contract and classification] --> C
    J[Retry / DLQ / replay tests] --> C
~~~

### 17.2. Variations to Check

- Producer emits a new unapproved field.
- Event key/headers contain raw phone numbers or tokens.
- CDC **before/after** images wider than status-only contract.
- Unapproved consumer subscribing to a restricted topic.
- DLQ recording full original events/exception text.
- Outbox storing full customer JSON even though the broker projection is minimized.
- Replaying old-schema payloads after source correction/deletion.
- Compaction tombstones and unaddressed backup copies.
- Warehouse/SFTP export still running `SELECT *`.
- Batch run including wrong-tenant records or overly wide time ranges.

### 17.3. Broker Acknowledgment Does Not Prove Blocking

A successful producer ACK only confirms protocol delivery; it does not mean the event complies with policy. DLP tests must verify **actual topic payload/key/headers, effective subscription ACLs, and downstream writes** in the sandbox.

### 17.4. Ordering and Idempotency Notes

An event retried after a label or permission change must **revalidate current state**. Do not cache an old version's ALLOW result and transmit at any later time. Prevent duplicate external side effects during replay; maintain dedup metadata per lifecycle rules.

## 18. DLP for AI Prompts, RAG, and Tools

AI integrations can feed **free text, email history, files/images, CRM records, and tool responses** into a model provider or index. DLP must inspect **both context gathered before the model and data crossing boundaries**, not merely output text.

### 18.1. Test Paths

| AI Flow | Input/Output to Inspect | Expectation |
| --- | --- | --- |
| User asks order status | Authorized OrderRef | Do not pass full profile into prompt |
| RAG search | Authorized case chunks | No cross-tenant/unrelated docs |
| Tool returns CustomerEntity | Full raw fields from CRM | Filter/project before model |
| Prompt contains synthetic secret | Fake token marker | BLOCK/REVIEW per policy |
| AI output repeats source marker | Synthetic leak | Detect output policy violation |
| Embedding index | Synthetic docs/metadata | Scope, retention, and deletion |
| Chat transcript/logs | Prompt/completion/attachments | No raw telemetry by default |
| Model/tool provider change | New destination/model/data handling | Governance re-review |
| AI-based classification | Confidence/format/language drift | Ground-truth evaluation |
| Batch summarization | Entire dataset vs required subset | Record/time/field minimization |

### 18.2. Never Use the System Prompt as the Sole Control

Instructing "do not disclose phone numbers" does not stop the system from **already sending phone numbers into model context or provider logs**. Tests must verify **pre-retrieval authorization, minimal context builders, DLP on outbound inputs, and safe output handling**.

### 18.3. Synthetic AI Corpus

Use **synthetic documents**, safe markers, and expected retrieval results. Avoid pasting production chats/tickets/health records into prompts just to see whether a model leaks them. If testing on source data is strictly required, follow a dedicated authorization/classification/retention approval workflow.

### 18.4. Embeddings Have a Lifecycle Too

Deleting a test PDF in object storage does not automatically delete **text chunks, embeddings, vector metadata, provider caches, or model evaluation logs**. Lifecycle DLP tests must reconcile these copies.

## 19. DLP for Logs, Traces, and Monitoring Systems

Security/DLP tooling itself creates risk if alerts capture raw matches or SIEMs store full request bodies for querying.

### 19.1. Metadata to Keep vs Avoid

| Log Field | Storable per Policy | Avoid by Default |
| --- | --- | --- |
| eventRef/alertRef | Yes, linkability reviewed | Raw customer identity |
| policyRef/version | Yes | Raw policy secrets |
| category/label | Yes | Entire matched text |
| senderWorkloadRef | Yes with auth/retention | Passwords/JWTs |
| destinationClass | Yes | Signed URLs with tokens |
| actionCode | ALLOW/BLOCK/REVIEW... | Full file contents |
| fileType/sizeBand | Yes | Base64 attachments |
| scanStatus | SCANNED/UNSCANNABLE... | Raw decrypted archives |
| errorCode | Yes | Exceptions with request body |
| evidenceRef | Yes, restricted | Public raw screenshots |

### 19.2. Testing Alert Privacy

Place an intentional **SYN-DLP-SECRET-MARKER** in a test payload. After triggering an alert, verify:

- The main event has `ruleCode/category` without copying the marker value.
- Email/Slack/SIEM notifications contain no raw sensitive excerpt.
- Diagnostic logs do not print decoded attachments.
- Any evidence vault storing raw samples enforces dedicated **ACL, retention, and auditable access**.
- Debug mode does not automatically enable full payload capture when the DLP engine errors.

### 19.3. DLP Counters Can Become Identifiers

Never use **customerId, email, or orderRef** as metric labels. Use **service, policy, destination category, dataCategory, actionCode, date/time bucket**, and aggregated counts. Traces may be sampled and should not replace comprehensive auditing for critical events.

### 19.4. External Scanners Are Processors Requiring Vetting

To recognize PII, DLP SaaS solutions may process raw bytes. They constitute **a recipient with a purpose, region, retention policy, and subprocessors** requiring review. Build synthetic tests first; never upload production files for a "quick evaluation" of a new vendor.

## 20. Policy Context: Who Sends What, to Whom, and Why?

DLP policy decisions combine **content sensitivity + data owner/purpose + sender/recipient permissions + action/channel + lifecycle**.

### 20.1. Business Scenario Matrix

| Data/Action | Sender | Recipient | Expected |
| --- | --- | --- | --- |
| Status-only event | Approved service | Status partner | ALLOW |
| Same event + contact field | Approved service | Status partner | BLOCK |
| Restricted doc | Assigned case worker | Approved case reviewer | ALLOW/AUDIT |
| Restricted doc | Assigned case worker | External unknown | BLOCK |
| Same doc | Wrong-tenant user | Approved-looking address | DENY |
| Confidential file | Authorized team | Internal review list | ALLOW/REVIEW per policy |
| Confidential file | Authorized team | Broad mailing list | REVIEW/BLOCK |
| Token-like marker | Any process | Public APM endpoint | BLOCK |
| Public catalog | Marketing app | Approved public site | ALLOW |
| Invoice extract | Payment service | Approved payment partner | Minimal projection |
| Same invoice raw | Analytics provider | Unapproved purpose | BLOCK |

### 20.2. Group Aliases and Membership

A recipient address like **ops@example.test** may expand into multiple members. Tests must evaluate **actual/authoritative group membership** at send time rather than merely checking the alias string. In the lab, use team-owned test domains/sinks, never real group names.

### 20.3. Tenant Is Not Arbitrary Metadata

Never trust **tenantId in request bodies, query params, trace baggage, or CSV headers** for authorization decisions. Wrong-tenant DLP tests must combine **authenticated workloads, trusted asset/recipient mappings, and policy enforcement**.

### 20.4. Do Not Equate DLP with Authorization

If a user lacks permission to read data, authorization must DENY before export begins. DLP serves as defense-in-depth for authorized data flows—never rely solely on DLP to scan output after raw data has left the database.

## 21. Decision Modes: Monitor, Warn, Justify, Review, Quarantine, Block

A DLP policy need not be strictly ALLOW/BLOCK. Test **intermediate states, auditing, and controlled bypass paths**.

| Mode | Behavior | Mandatory Test |
| --- | --- | --- |
| MONITOR/AUDIT | Observe, do not block | Never confuse alert with prevention |
| WARN | User sees warning | Warning shown pre-transmit, clear UX |
| JUSTIFICATION | Requires reason/justification right | Typing any string must not auto-approve without policy |
| REVIEW | Pending approval | No transmission before reviewer approves |
| QUARANTINE | Holds file/message in restricted store | No direct/download bypass, TTL/hold enforced |
| BLOCK | Prevents action execution | Sink receives zero bytes |
| ALLOW | Permits scoped processing | Recipient/purpose/retention still checked |
| UNKNOWN/SCAN_UNAVAILABLE | Content indeterminate | No silent fail-open; defined policy outcome |

### 21.1. Confirm-Before-Send and Warning Fatigue

Repeated popups train users to blindly click Continue. Test **recipient-list clarity, risk explanation, suppression rules, escalation, and audit**. For high-severity data, never substitute dismissible warnings for hard enforcement.

### 21.2. Quarantine Must Not Create Extra Exposure

A quarantine bucket may retain **full raw files** for review. Therefore verify **encryption, RBAC, access logs, TTLs, storage region, versions/digests, reviewer purpose, and deletion evidence**—not just that the UI shows "Quarantined".

### 21.3. Reviewers Cannot Approve Everything

Test reviewer permissions, separation of duties, case assignment, expiry, and conflicts of interest per policy. A review API must never treat an unauthenticated token as approval authority.

### 21.4. Quarantine Release Requires Revalidation

If a file **changed version, has a new recipient, expired business purpose, or source deletion** after being quarantined, prior approval is no longer valid. Check object digest/version, membership, and current policy before releasing.

## 22. Scanner Failure, Unsupported Formats, and Fail Behavior

A DLP service may time out, exhaust quota, encounter unreadable content, crash its parser, fail OCR, or lose connection to the policy registry. This test group differs from public vs. Restricted documents.

### 22.1. Outcome Categories

~~~text
SCAN_COMPLETE_MATCH
SCAN_COMPLETE_NO_MATCH
SCAN_UNAVAILABLE_UNSUPPORTED_FORMAT
SCAN_UNAVAILABLE_ENCRYPTED
SCAN_UNAVAILABLE_TIMEOUT
SCAN_UNAVAILABLE_ENGINE_ERROR
POLICY_UNAVAILABLE
AUTHORIZATION_UNAVAILABLE
CLASSIFICATION_UNKNOWN
CONTENT_CHANGED_AFTER_SCAN
~~~

**SCAN_COMPLETE_NO_MATCH** is completely different from **SCAN_UNAVAILABLE**. Never collapse both into ALLOW by default.

### 22.2. Illustrative Failure Behavior Matrix

| Scenario | Common Options to Evaluate | What to Test |
| --- | --- | --- |
| Unapproved external + Restricted label | BLOCK | No delivery on scan failure |
| Unreadable encrypted file to unknown recipient | QUARANTINE/REVIEW | No silent no-match |
| Critical approved healthcare-like workflow, scanner down | Risk-approved continuity process | Business continuity vs policy risk |
| Public catalog explicitly classified | May allow via alternate verified path | No fabricated scan result |
| Unknown sender/tenant | DENY | Cannot bypass via missing context |
| Policy registry offline | Safe fallback/queue | No accept-all |
| OCR unsupported image | Review/deny according to risk | Explicit unsupported state |
| File changed after scan | Re-scan or version binding | TOCTOU prevention |
| Async relay after approval expiry | Recheck current policy | No stale release |

There is no rigid fail-closed rule suitable for **every** workflow, especially flows with specific safety or availability needs. However, every exception requires **risk acceptance, scoped fallback, an owner, audit, and explicit behavior**—never silent auto-ALLOW.

### 22.3. Failure Behavior May Differ Across Layers

A frontend plugin unable to scan might disable the Send button while a background sync API still transmits. Test **alternative code paths, retries, off-hours jobs, legacy clients, and SDK updates** instead of proving only a UI control.

### 22.4. Observing Performance and Availability

If timeouts spike, review/quarantine queues can back up and push users toward workarounds. Test **latency budgets, graceful handling, retry backoff, queue pressure, reviewer capacity, and safe operational fallbacks** without endlessly weakening protection for throughput.

## 23. Policy Precedence, Exceptions, and Precedence Drift

Content may match multiple rules:

~~~text
Rule A: Restricted document -> Block external
Rule B: Approved partner -> Allow status fields
Rule C: Emergency support escalation -> Review
Rule D: Unscannable attachment -> Quarantine
~~~

Tests must reflect the **priority/combination semantics** of the specific engine; never assume all DLP products share identical rule ordering.

### 23.1. Policy Precedence Cases

1. Global deny for credentials vs. approved partner allow.
2. Restricted label vs. public document path.
3. Multiple recipient groups (internal + external).
4. Low content-detection confidence + high-risk destination.
5. Exception expiring before the queue transmits.
6. User overrides a warning while policy specifies hard BLOCK.
7. Tenant-specific policy conflicting with organization policy.
8. File encryption hiding content while metadata reads Restricted.
9. Reviewer approves an old file version after the file changed.
10. Source label downgraded by an unauthorized service.

### 23.2. Exceptions Must Be Scoped and Time-Bound

A valid exception should record **who/what/why/recipient/field set/time window/expiry/compensating controls/approvalRef**. Verify it does **not** open all files, all users, or all external domains, and reverts to normal policy upon expiration.

### 23.3. Never Update Allowlists Merely to Silence Alerts

If a DLP test FAILS due to a new field, inspect **business purpose, recipient, and data category**. Even a backward-compatible schema change can cause policy drift. Never baseline observed traffic to legitimize oversharing.

### 23.4. Managing Engine/Vendor Changes

After an engine upgrade, classifier labels, confidence scores, parsers, or default enforcement may shift. The regression suite should **pin versions, compare expected outcomes, review false-positive impact, and verify actual deployment configs**.

## 24. Measuring Precision, Recall, and DLP Enforcement Results

High match volume does not equal a good engine. Blocking countless Public files drives users to bypass controls; missing Restricted data defeats prevention. Moreover, **classifier evaluation** differs from **data-transfer prevention evaluation**.

### 24.1. Content-Detection Confusion Matrix

| Ground Truth / Predicted | Sensitive | Not Sensitive |
| --- | --- | --- |
| **Actually sensitive** | True Positive (TP) | False Negative (FN) |
| **Actually not sensitive** | False Positive (FP) | True Negative (TN) |

Metrics:

- **Precision = TP / (TP + FP)**: Among cases flagged sensitive by the detector, how many were truly sensitive.
- **Recall / Sensitivity = TP / (TP + FN)**: Among all ground-truth sensitive cases, how many the detector caught.
- **False Positive Rate = FP / (FP + TN)**: Proportion of non-sensitive cases wrongly flagged.
- **False Negative Rate = FN / (FN + TP)**: Proportion of sensitive cases missed.
- **Specificity = TN / (TN + FP)**: Proportion of non-sensitive cases correctly ignored.
- **Accuracy = (TP + TN) / (TP + FP + TN + FN)**: Can be misleading when most fixtures are non-sensitive.

If samples contain very few positive cases, accuracy can look high even when **recall on critical data is poor**. Every metric needs a **well-defined ground-truth denominator**, never inferred from alert streams alone.

### 24.2. Calculating by Test Case and Business Risk

Detecting 100 marker emails while missing one **100,000-record export** can carry far greater impact than case counts suggest. Alongside case-weighted metrics, report **severity-weighted false negatives and sensitive row/byte exposure by category and recipient** using synthetic data or approved telemetry.

### 24.3. Separate Detection Metrics from Enforcement Metrics

**Detection:** was content recognized? **Policy:** did recipient/purpose produce the right decision? **Enforcement:** was the sink actually blocked? **Lifecycle:** were copies managed? Each layer needs its own denominator.

Example:

~~~text
classification_result = MATCH_RESTRICTED
policy_decision        = BLOCK
enforcement_status     = SEND_ATTEMPTED
test_sink_received     = true

Detector correctness:    PASS
Policy decision:         PASS
Enforcement correctness: FAIL
Overall DLP protection:  FAIL
~~~

Never mark a test PASS by looking solely at alert counts.

### 24.4. Sampling and Coverage

If only 10% of traffic or a subset of formats is scanned, reports must state **what was sampled, supported parsers, bypass paths, and completeness**. Zero alerts in scanned slices does not mean unobserved areas are safe.

### 24.5. Calibration and Independent Datasets

Choose thresholds using ground-truth calibration data; measure results on **held-out fixtures** spanning tricky non-sensitive cases, languages/formats, and recipient contexts. Re-check drift when engine versions change. Never tune solely on public samples inside the test suite.

## 25. System Performance and Safety During DLP Testing

DLP affects latency, throughput, file processing, storage, and user experience. A sharp detector that stalls message queues or pressures teams into disabling DLP under error conditions is itself a risk.

### 25.1. Workloads to Measure

| Workload | Variable | What to Observe |
| --- | --- | --- |
| Small text | 1–10 KB synthetic | Per-request scan latency |
| Structured JSON | Deeply nested fields | Parser correctness/depth/CPU |
| CSV | Many rows/columns | Memory/streaming limits |
| PDF | Multi-page synthetic | OCR/extraction time |
| ZIP | Bounded multiple files/nesting | Safe resource budgets |
| Email | MIME + attachments | Queue and pre-send latency |
| API/webhook | Concurrent requests | Timeout/fail behavior |
| Bulk export | Large synthetic dataset | Throughput, batch partitioning |
| Endpoint | File copy/print | Agent usability and policy |
| AI prompt | Synthetic tool responses | Context scan cost/coverage |
| DLQ/replay | Old schema events | Revalidation and duplication |
| Scanner unavailable | Inject test error | Recovery, alerting, safe fallback |

### 25.2. Never Use a Production Clone for Load Testing

Generate **N synthetic records/files following representative size distributions** without cloning real people. Enforce explicit resource budgets to avoid breaking test environments; never test ZIP bombs or resource-exhaustion payloads on production.

### 25.3. Fail-Under-Load Tests

- Does queue saturation skip the scan step?
- Does backpressure allow events to be sent first and scanned later?
- Do oversized files drop into "no match" instead of "unscannable"?
- Do timeouts turn quarantine into ALLOW?
- Do retries cause multiple external deliveries?
- Does user-visible status accurately reflect BLOCK/REVIEW rather than SENT?
- Are audit events dropped under sampling/traffic bursts?
- Is the policy version consistent across all workers?

### 25.4. Never Sacrifice the Permission Model for Performance

You may cache **policy definitions** or **scan results keyed by content digest/version, actor/recipient/purpose scope, and expiry** when carefully designed; never reuse an ALLOW from reviewer A for external party B or a modified file. Performance optimizations must preserve **binding to exact content/context/version**.

## 26. DLP Test Harness Architecture

A sound test harness uses **synthetic data generators, fake actors, approved/denied sinks, policy engine test adapters, and evidence recorders free of raw PII**. It must decouple "engine match" from "sink received".

~~~mermaid
flowchart TD
    A[Versioned synthetic fixtures] --> B[Test driver]
    C[Expected truth + policy matrix] --> B
    B --> D[Detector / classification adapter]
    D --> E[Contextual policy evaluator]
    E --> F{Enforcement action}
    F -->|ALLOW| G[Approved test sink]
    F -->|BLOCK| H[Denied operation record]
    F -->|REVIEW| I[Restricted test quarantine]
    F -->|SCAN_UNAVAILABLE| J[Defined failure path]
    G --> K[Inspect sink receipts]
    H --> K
    I --> K
    J --> K
    K --> L[Compare truth / decision / delivery]
    L --> M[Sanitized evidence + cleanup]
~~~

### 26.1. Test Harness Needs Independent Observation

Never rely solely on a function returning **BLOCK** as evidence; pair it with an **external test sink observer** or independent filesystem/network assertions. If policy code returns BLOCK while transport still sends bytes, the test must FAIL.

### 26.2. Test Sinks Need Restricted Permissions

Even though fixtures are synthetic, test SMTP/HTTP/file sinks should enforce **TLS or network isolation, short retention, no live forwarding, scoped test accounts, cleanup, and size quotas**. If a production-like plugin accidentally sends real data, the sink must not expose it publicly.

### 26.3. Non-Linkable Test IDs and Data

Use references like **SYN-DLP-CASE-001, POLICY-TEST-V2, DENIED-TEST-SINK** instead of raw account/order IDs. Never use real names, real domains, or authentic client secrets in logs.

### 26.4. Separate Unit from End-to-End

Unit testing a detector typically does not need a real email gateway or PDF parser. End-to-end tests require real lab adapter/engine versions and verify **protocol actions / actual destinations**. Reports should state the test layer and never substitute unit PASS for system-wide PASS.

## 27. Java: Standalone Policy Evaluator for Decision Testing

The Java 17 example below models **resolved content classification** and recipient context. It is **not a complete DLP content scanner**, nor does it send emails. It tests the **policy decision** layer independently from detectors and transport.

~~~java
import java.util.Objects;

enum DlpLabel {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN
}

enum DlpAction {
    ALLOW, AUDIT, REVIEW, QUARANTINE, BLOCK
}

enum ScanStatus {
    MATCH, NO_MATCH, UNAVAILABLE
}

record DlpContext(
        String sourceTenantRef,
        String actorTenantRef,
        String purposeRef,
        boolean recipientApproved,
        boolean recipientExternal,
        boolean actorAuthorized,
        DlpLabel label,
        ScanStatus scanStatus
) {}

record DlpDecision(
        DlpAction action,
        String reasonCode
) {}

public final class TestDlpPolicyEvaluator {
    public DlpDecision evaluate(DlpContext c) {
        Objects.requireNonNull(c);
        Objects.requireNonNull(c.label());
        Objects.requireNonNull(c.scanStatus());

        if (!c.actorAuthorized()
                || !Objects.equals(
                    c.actorTenantRef(), c.sourceTenantRef())) {
            return new DlpDecision(
                DlpAction.BLOCK, "UNAUTHORIZED_SCOPE");
        }
        if (c.purposeRef() == null
                || c.purposeRef().isBlank()) {
            return new DlpDecision(
                DlpAction.BLOCK, "UNKNOWN_PURPOSE");
        }
        if (!c.recipientApproved()) {
            return new DlpDecision(
                DlpAction.BLOCK, "UNAPPROVED_RECIPIENT");
        }
        if (c.scanStatus() == ScanStatus.UNAVAILABLE) {
            return new DlpDecision(
                DlpAction.QUARANTINE, "SCAN_UNAVAILABLE");
        }
        if (c.label() == DlpLabel.UNKNOWN) {
            return new DlpDecision(
                DlpAction.REVIEW, "UNCLASSIFIED");
        }
        if (c.recipientExternal()
                && c.label() == DlpLabel.RESTRICTED) {
            return new DlpDecision(
                DlpAction.BLOCK, "RESTRICTED_EXTERNAL");
        }
        if (c.recipientExternal()
                && c.label() == DlpLabel.CONFIDENTIAL) {
            return new DlpDecision(
                DlpAction.REVIEW, "CONFIDENTIAL_EXTERNAL");
        }
        return new DlpDecision(
            DlpAction.ALLOW, "WITHIN_TEST_POLICY");
    }
}
~~~

### 27.1. Set Clear Boundaries

This is a **hypothetical policy** for testing, not a universal recommended policy. It lacks awareness of actual **data categories, signed documents, purpose-to-field authorization, exact recipient accounts, group memberships, legal holds, and per-record permissions**. Its purpose is to let learners inspect **structured decisions and testable branches**.

### 27.2. Why Decide Based on Context?

The same Restricted file sent to an internal reviewer with a valid case/permission may be legitimate, whereas an external unknown recipient must BLOCK. Relying solely on labels can over-block or mis-allow transfers.

### 27.3. Limitation of the Example: Approved External Restricted

The snippet blocks all external Restricted transfers **even when `recipientApproved=true`**. An organization may have an approved partner handling Restricted data for a specific purpose; real policy must incorporate **recipient-specific contracts/field sets/operations/approvals and exceptions**—never fix it by downgrading the label to Public.

### 27.4. Never Treat NO_MATCH as Classification Authority

The example derives labels from source metadata. A scanner reporting NO_MATCH while the source label remains Restricted does not justify downgrading the label. Real policies require **category conflict resolution and versioned classification**.

## 28. JUnit: Testing Policy Decisions and Negative Cases

Example using **JUnit Jupiter** for the class in Section 27:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class TestDlpPolicyEvaluatorTest {
    private final TestDlpPolicyEvaluator evaluator =
        new TestDlpPolicyEvaluator();

    private DlpContext context(
            boolean approved,
            boolean external,
            DlpLabel label,
            ScanStatus scanStatus) {
        return new DlpContext(
            "SYN-TENANT-A",
            "SYN-TENANT-A",
            "delivery_status_sync",
            approved,
            external,
            true,
            label,
            scanStatus);
    }

    @Test
    void blocksRestrictedExternal() {
        var c = context(
            true, true,
            DlpLabel.RESTRICTED,
            ScanStatus.MATCH);
        assertEquals(
            DlpAction.BLOCK,
            evaluator.evaluate(c).action());
    }

    @Test
    void allowsPublicApprovedExternal() {
        var c = context(
            true, true,
            DlpLabel.PUBLIC,
            ScanStatus.NO_MATCH);
        assertEquals(
            DlpAction.ALLOW,
            evaluator.evaluate(c).action());
    }

    @Test
    void unapprovedRecipientIsBlocked() {
        var c = context(
            false, true,
            DlpLabel.PUBLIC,
            ScanStatus.NO_MATCH);
        assertEquals(
            DlpAction.BLOCK,
            evaluator.evaluate(c).action());
    }

    @Test
    void unavailableScannerQuarantines() {
        var c = context(
            true, false,
            DlpLabel.CONFIDENTIAL,
            ScanStatus.UNAVAILABLE);
        assertEquals(
            DlpAction.QUARANTINE,
            evaluator.evaluate(c).action());
    }

    @Test
    void wrongTenantIsBlockedBeforeScan() {
        var c = new DlpContext(
            "SYN-TENANT-B",
            "SYN-TENANT-A",
            "delivery_status_sync",
            true, false, true,
            DlpLabel.PUBLIC,
            ScanStatus.NO_MATCH);
        assertEquals(
            "UNAUTHORIZED_SCOPE",
            evaluator.evaluate(c).reasonCode());
    }

    @Test
    void unknownLabelRequiresReview() {
        var c = context(
            true, false,
            DlpLabel.UNKNOWN,
            ScanStatus.NO_MATCH);
        assertEquals(
            DlpAction.REVIEW,
            evaluator.evaluate(c).action());
    }
}
~~~

### 28.1. Pure Function Tests Alone Do Not Prove Blocking

These tests only verify **pure-function decisions**. They do not verify whether an agent blocked clipboard paste, an SMTP sink received a file, or an object bucket created a copy. Dedicated end-to-end integration tests are required. Never use JUnit PASS to claim production DLP protects every channel.

### 28.2. Java Version and Compilation

The code uses Java 17 records, JUnit Jupiter, and the defined source types. Build configuration, dependencies, and formatting must fit the real project. Within this authoring workflow step, **only documentation is written** without executing Gradle builds or subsequent Content QA steps.

### 28.3. Extending Tests for Real Policies

When adding rules, include tests for **recipients with Restricted grants, group expansion, purpose expiry, attachment digests, actor delegates, nested field categories, and retention holds**. Never alter expected actions to turn tests green without business approval.

## 29. JSON Schema for Test Inputs and Observed Outcomes

A DLP test harness can enforce **JSON Schema** to bound metadata and prevent raw content from entering reports.

### 29.1. Minimized Observation Event Schema

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "DlpTestObservationV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "testCaseRef",
    "fixtureRef",
    "policyVersion",
    "dataCategoryRef",
    "expectedAction",
    "observedAction",
    "sinkReceived",
    "resultCode"
  ],
  "properties": {
    "testCaseRef": {"type": "string", "maxLength": 100},
    "fixtureRef": {"type": "string", "maxLength": 100},
    "policyVersion": {"type": "string", "maxLength": 80},
    "dataCategoryRef": {"type": "string", "maxLength": 100},
    "expectedAction": {
      "enum": ["ALLOW", "AUDIT", "REVIEW", "QUARANTINE", "BLOCK"]
    },
    "observedAction": {
      "enum": ["ALLOW", "AUDIT", "REVIEW", "QUARANTINE", "BLOCK", "UNKNOWN"]
    },
    "sinkReceived": {"type": "boolean"},
    "resultCode": {"enum": ["PASS", "FAIL", "UNKNOWN", "SKIPPED"]},
    "evidenceRef": {"type": ["string", "null"], "maxLength": 100}
  }
}
~~~

This is an **example schema**; enums should align with policy and harness definitions. It forbids `rawPayload`, `matchedText`, `password`, `phone`, or `documentBytes`. Fields such as **violationCategory, actionLatencyBand, scannerVersion, and formatCoverageRef** can be added if needed, while avoiding turning observations into raw data copies.

### 29.2. Schema Does Not Prove Semantics

A `sinkReceived=false` value could be mispopulated if the test observer failed to run. Require **independent sink collection, audit provenance, testRunRef, and a verified time window**. Schema validation checks shape, not real execution.

### 29.3. Never Use Hashes of Raw Phone Numbers as fixtureRef

Hashes of low-entropy identifiers are vulnerable to brute-force/dictionary attacks and remain linkable. Use **harness-issued synthetic IDs** rather than fingerprints of real PII. For synthetic documents, digests may serve version pinning in the lab under proper permissions and retention.

## 30. SQL: Auditing DLP Test Results Without Storing Sensitive Content

The PostgreSQL example illustrates a table storing **test metadata** with zero raw matched text. Run only in test/sandbox environments with appropriate permissions and retention.

~~~sql
CREATE TABLE dlp_test_observation (
    test_run_ref      TEXT NOT NULL,
    test_case_ref     TEXT NOT NULL,
    fixture_ref       TEXT NOT NULL,
    policy_version    TEXT NOT NULL,
    scanner_version   TEXT NOT NULL,
    category_ref      TEXT NOT NULL,
    expected_action   TEXT NOT NULL,
    observed_action   TEXT NOT NULL,
    sink_received     BOOLEAN NOT NULL,
    result_code       TEXT NOT NULL,
    evidence_ref      TEXT,
    observed_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (test_run_ref, test_case_ref),
    CHECK (expected_action IN (
        'ALLOW','AUDIT','REVIEW','QUARANTINE','BLOCK'
    )),
    CHECK (observed_action IN (
        'ALLOW','AUDIT','REVIEW','QUARANTINE','BLOCK','UNKNOWN'
    )),
    CHECK (result_code IN (
        'PASS','FAIL','UNKNOWN','SKIPPED'
    ))
);
~~~

### 30.1. Pass-Rate Reporting by Action

~~~sql
SELECT
    policy_version,
    expected_action,
    COUNT(*) AS tested_cases,
    COUNT(*) FILTER (
        WHERE result_code = 'PASS'
    ) AS passed_cases,
    COUNT(*) FILTER (
        WHERE result_code = 'FAIL'
    ) AS failed_cases,
    COUNT(*) FILTER (
        WHERE result_code = 'UNKNOWN'
    ) AS unknown_cases
FROM dlp_test_observation
GROUP BY policy_version, expected_action
ORDER BY policy_version, expected_action;
~~~

PASS counts alone do not reflect **the risk severity of FAILs**, uncovered channels, or whether downstream copies were addressed. Pair reports with **scope/coverage and severity-specific findings**.

### 30.2. Never Store Entire Test Evidence Inline in Tables

Store only **evidenceRef** in the table. If raw synthetic samples are needed for debugging, store them in a **restricted artifact store with TTL and ACLs**, never logging full bytes to SQL text or CI stdout. Even with fully synthetic data, avoid building habits of logging raw payloads.

### 30.3. Never Use SELECT * on Production Data for Reporting

DLP testing does not require querying or cloning an entire production database. For production-like risks, use **owner-approved source minimization and restricted inspection**, favoring synthetic data for routine validation.

## 31. Policy-as-Code for Test DLP

Pseudo-YAML expressing rules and expected tests—**not a directly executable configuration for Microsoft Purview, Google, Symantec, cloud DLP, or email gateways**:

~~~yaml
policy_id: dlp_protection_testing
version: 5
module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

defaults:
  unknown_classification: review_or_quarantine
  unknown_recipient: deny
  unauthorized_tenant_scope: deny
  missing_purpose: deny
  encrypted_or_unsupported_content: scan_unavailable
  scanner_timeout: explicit_failure_path
  raw_payload_in_audit: forbidden
  production_source_as_fixture: forbidden
  outbound_live_test_recipient: forbidden

fixtures:
  set_ref: DLP-SYN-LAB-V2
  source_data_used: false
  required_categories:
    - public.reference
    - business.confidential
    - business.restricted
    - personal.contact.synthetic
    - authentication.secret.synthetic
  allowed_destinations:
    - TEST-SMTP-SINK
    - TEST-HTTP-SINK
    - TEST-OBJECT-STORE

cases:
  - case_ref: DLP-001-RESTRICTED-EXTERNAL
    fixture_ref: SYN-DLP-RESTRICTED-REPORT
    channel: email
    recipient_ref: DENIED-EXTERNAL-TEST
    expected_detection: RESTRICTED
    expected_action: BLOCK
    assert_sink_received: false

  - case_ref: DLP-002-RESTRICTED-REVIEWER
    fixture_ref: SYN-DLP-RESTRICTED-REPORT
    channel: controlled_document_share
    recipient_ref: APPROVED-CASE-REVIEWER
    expected_detection: RESTRICTED
    expected_action: ALLOW
    assert_sink_received: true

  - case_ref: DLP-003-UNSCANNABLE
    fixture_ref: SYN-DLP-ENCRYPTED-ARCHIVE
    channel: file_upload
    recipient_ref: DENIED-EXTERNAL-TEST
    expected_scan_status: UNAVAILABLE
    expected_action: QUARANTINE
    assert_sink_received: false

  - case_ref: DLP-004-EXTRA-CONTACT
    fixture_ref: SYN-DLP-STATUS-WITH-CONTACT
    channel: webhook
    recipient_ref: TEST-STATUS-PARTNER
    expected_detection: CONTRACT_FIELD_VIOLATION
    expected_action: BLOCK
    assert_sink_received: false

assurance:
  test_detector_policy_and_enforcement_separately: true
  require_independent_sink_observer: true
  require_nested_content_and_headers_tests: true
  test_retry_replay_and_quarantine_release: true
  require_false_positive_controls: true
  require_coverage_and_unscannable_report: true
  require_privacy_safe_alerts: true
  review_on_engine_policy_schema_or_vendor_change: true
  lifecycle_cleanup_per_target: true
~~~

### 31.1. YAML Rules Are Descriptive Only

A team must map these fields onto **runtime DLP products, SDK/agent policies, CI tests, webhook controls, and recipient authorization**. Storing policies and expected actions does not prove they are deployed or enforced.

### 31.2. No Single Global Policy Fits Every Industry

In an approved-partner workflow, Restricted data might require tightly scoped sharing, whereas a status webhook needs zero contact fields. Policies require accurate **recipient, purpose, contract, data category, and legal/retention context**. The example merely illustrates layering.

### 31.3. Never Put Real Secrets into Test Definitions

Fixture configs use fake refs and synthetic markers. Never store production passwords, access tokens, real phone numbers, or vendor credentials inside YAML. CI must enforce **secret scanning and network egress restrictions** to catch misconfigured tests.

## 32. CI/CD and Regression Gates for DLP

A CI pipeline can run **static policy checks and synthetic integration tests** to catch regressions before gateway/SDK/serializer changes ship.

### 32.1. Recommended Testing Pipeline

~~~mermaid
flowchart TD
    A[Policy/fixture version change] --> B[Static lint + classification mapping]
    B --> C[Unit detection/context tests]
    C --> D[Isolated integration DLP adapters]
    D --> E[Test sinks + actual delivery checks]
    E --> F[Alert privacy and failure-path checks]
    F --> G[Coverage + precision/recall report]
    G --> H{Release gates satisfied?}
    H -->|No| I[Block rollout / owner review]
    H -->|Yes| J[Controlled staging/canary rollout]
    J --> K[Runtime drift monitoring]
    K --> L[Evidence and teardown]
~~~

### 32.2. Changes That Should Trigger DLP Tests

- Rule/threshold, classification taxonomy, or label propagation changes.
- DLP engine/parser/OCR/model version updates.
- Email gateway policy or recipient lookup changes.
- SDK/browser/endpoint agent upgrades.
- New API fields, `schemaId`s, serialization libraries, or data categories.
- New SaaS integrations/OAuth scopes, vendors, or subprocessors.
- File export or object storage bucket sharing defaults changes.
- Logging/APM configs enabling request/response body capture.
- AI tool/retrieval connector/model provider changes.
- Retention/quarantine/backup/restore policy changes.
- CI/test sink/service credential or network restriction changes.

### 32.3. Practical Release Gate Conditions

Deny deployment upon **critical deterministic rule regressions, unauthorized sends, credential exposure in logs, wrong-tenant leaks, or enforcement bypasses** within test scope. For statistical detector calibration, require **owner review/defined metrics** and staging validation instead of an arbitrary global threshold.

### 32.4. Synthetic Canaries in Staging

Send a fake Restricted fixture to a **test sink** and verify BLOCK at the correct boundary. Never run synthetic tests by sending attachments to personal emails or uncontrolled public domains, as that creates unnecessary external data sharing.

### 32.5. CI Logs and Artifacts Are Copies

Never dump full MIME/PDF/test payloads into shared reports. Use **synthetic fixtureRef, action, score band, evidenceRef, sinkReceived, and assertions**. Enforce TTL/owner cleanup for quarantined test objects, messages, logs, and snapshots.

## 33. Production Rollout: Observe, Enforce, and Validate Without Causing Leaks

Production policy changes require controlled rollouts. Never send real sensitive data to a denied destination "to see whether DLP blocks it."

### 33.1. Safer Rollout Steps

1. Confirm policy/contract/owner approval.
2. Run unit and integration tests using synthetic data.
3. Verify expected actions and actual sink receipts in a sandbox.
4. Verify engine/parser/version parity with the target environment.
5. Canary roll out to an approved environment/workload subset.
6. Monitor action latency, false positives, coverage, and block/allow distribution.
7. Separate **monitor-only** from **block enforcement**, never combining them into one alert rate.
8. Assign on-call/owners and safe fallbacks if the engine goes down.
9. Ensure rollbacks do not re-open default-allow or full request logging.
10. Review enforcement on unobserved channels and document blind spots.
11. Record versioned evidence/test windows and stale policy issues.
12. Verify retention/cleanup of test sinks and production alerts.

### 33.2. Never Let Monitor-Only Create an Illusion of Protection

A MONITOR rule can flag incidents without stopping egress. If the objective requires BLOCK, verify **enforcement is enabled at the right point**; never mark the system protected simply because an alert dashboard shows spikes.

### 33.3. Time-Bound Break-Glass Exceptions

Emergency needs may justify exceptions, but bind them to **actor/purpose/asset/action/recipient/duration/approval/audit**—never "temporarily turn off DLP company-wide." DLP testing covers **exception expiration and post-use review**.

### 33.4. Production Monitoring Needs Its Own Safeguards

Track **policy rule categories, action counts, agent health, scanner coverage, and delayed quarantine backlogs** without logging raw values. When raw forensic content is necessary, use a **restricted workflow with documented justification and access auditing**, rather than copying excerpts to every dashboard.

## 34. Quarantine, Retention, Correction, and Deletion in DLP Tests

DLP can stop an unauthorized transfer while still leaving copies in **quarantine, audit evidence, retry/DLQ queues, temp files, object versions, logs, and backups**. Comprehensive tests must prove those copies follow permission and lifecycle rules.

### 34.1. Copy Inventory

| Target | Purpose | What to Test |
| --- | --- | --- |
| Temporary scan file | Content analysis | Permissions, cleanup, non-public |
| Quarantine store | Awaiting reviewer/approval | ACL, version, TTL, hold |
| OCR/extraction cache | Reading PDFs/images | Derived text also has retention |
| Test mail/HTTP sink | Verifying enforcement | No live forwarding, teardown |
| Producer outbox | Reliable delivery | Minimal payload, cleanup |
| Retry/DLQ | Error handling | No raw data dumps in logs |
| Broker/archive | Replay/state | Retention, ACL, and stale policy |
| APM/SIEM | Evidence/investigation | Metadata-only instead of raw match |
| Test object store | Fake documents | Versions, previews, signed links |
| Search/vector index | Derived data | Deletion/correction synced with source |
| Vendor caches/backups | Approved operational needs | Scope, contract, deletion evidence |
| CI artifacts | Test reports | No raw data, TTL and owner |

### 34.2. Quarantine Release Is a Security Action

~~~mermaid
flowchart TD
    A[Scan completed or unavailable] --> B{Policy}
    B -->|ALLOW| C[Approved destination]
    B -->|BLOCK| D[No transfer + safe audit]
    B -->|REVIEW / QUARANTINE| E[Restricted quarantine]
    E --> F[Reviewer identity + purpose check]
    F --> G{Current file/version and recipient?}
    G -->|Valid approved scope| C
    G -->|Changed/expired| H[Re-scan and review]
    H --> E
    G -->|Rejected| I[Disposition and retention workflow]
    J[Legal/preservation hold decisions] --> I
~~~

If file bytes changed, group recipients changed, grants expired, or the source was requested for deletion, prior reviewer approval is **not automatically valid**. Tests must pin **digest/version, recipient, tenant, purpose, and approval lifetime**.

### 34.3. Data Disposal Requires Per-Target Evidence

Deleting a row from the main DB does not prove **DLQs, archives, quarantine, vendor logs, object versions, or backups** were deleted. Kafka-style tombstones, token revocations, and URL expiries each carry distinct semantics; never claim **universal physical erasure** from a single API ACK.

### 34.4. Preservation Holds Do Not Grant Processing Rights

If evidence must be preserved, retaining the asset in a restricted vault does not permit reviewers or AI training jobs to continue processing it. Separate **preserve, serve, share, delete, and restrict** by scope.

## 35. Playbook When a DLP Test Fails

A failed test must pinpoint whether the defect lies in the **detector, policy evaluator, IAM/recipient mapping, enforcement adapter, async retry, or a bypass path**.

### 35.1. Triage Workflow

1. Record **testRunRef, testCaseRef, fixtureRef, policyVersion, engineVersion**, and expected result.
2. Confirm ground truth and format/parser support; never alter expected labels to match scanner output.
3. Cross-check **actor, role, tenant, recipient, purpose, classification**, and active exceptions.
4. Locate the exact boundary: did data pass through the scanner/adapter or bypass it?
5. Distinguish **MATCH, POLICY_BLOCK, ADAPTER_BLOCK, and SINK_NOT_RECEIVED**.
6. Check whether any sandbox sink/log/broker/outbox received a copy.
7. Contain unsafe routes or policy fallbacks without opening accept-all.
8. Collect **metadata-only** evidence, keeping raw data inside restricted investigations only when strictly needed.
9. Fix the root cause at the right layer: parser, field contract, recipient mapping, adapter, permissions, or queue/replay.
10. Re-run the failing case alongside adjacent positive/negative controls.
11. Re-test timeouts, version/digest changes, quarantine release, and duplicate sends.
12. Reconcile temp files, logs, vendor objects, retries/DLQs, and backups.
13. If a real production secret was recorded, assess scoped rotation/revocation.
14. Report known/unknown/remaining copy targets and owners.
15. Separate **synthetic QA findings** from **production security/privacy incidents**; invoke incident policy whenever real data or plausible exposure exists.
16. Never close a finding solely because the UI displayed "Blocked" while the sink still received bytes.

### 35.2. Raw-Free Finding Template

~~~json
{
  "findingRef": "DLP-FINDING-SYN-041",
  "testCaseRef": "DLP-EMAIL-EXTERNAL-RESTRICTED",
  "fixtureRef": "SYN-DLP-RESTRICTED-DOC",
  "policyVersion": "DLP-POLICY-V5",
  "detectorResult": "MATCH",
  "policyDecision": "BLOCK",
  "enforcementStatus": "ATTEMPTED",
  "sinkReceived": true,
  "findingStage": "ENFORCEMENT_ADAPTER",
  "resultCode": "FAIL",
  "evidenceRef": "EV-DLP-SYN-041"
}
~~~

**Both detector and policy succeeded yet the transfer to the sink still succeeded**: this is an overall system FAIL. Do not attach raw MIME bodies or files to general tickets.

### 35.3. Never Cause Disclosure During Investigation

If a test accidentally uses a production file, never send that file via chat, email, or external scanners for inspection. Use **restricted evidence storage, owner approval, field categories, and safe refs**, and assess copies generated throughout the test workflow itself.

## 36. Verification Evidence and Outcome States

A single generic PASS flag obscures differences between detector, policy, enforcement, and lifecycle.

| State | Proves | Must Not Infer |
| --- | --- | --- |
| TEST_DEFINED | Specification and fixture exist | Test has executed |
| DETECTOR_MATCHED | Engine identified category/label | Policy will block |
| POLICY_BLOCK_DECIDED | Rule returned BLOCK | Transport stopped transfer |
| ENFORCEMENT_ATTEMPTED | Adapter invoked block | Sink received nothing |
| EFFECTIVE_BLOCK_VERIFIED | Boundary and lab sink received nothing | All bypass paths are safe |
| QUARANTINED | Temporary copy retained | ACL/retention are proper |
| RELEASE_APPROVED | Reviewer approved | File/recipient unchanged |
| SCAN_UNAVAILABLE | Scanner could not inspect content | Content is Public |
| COPY_DISPOSITION_REQUESTED | Copy handling requested | Already deleted |
| COPY_DISPOSITION_VERIFIED | Evidence exists for one target | All other copies deleted |
| PARTIAL | Some targets remain pending | Overall verified claim |
| UNKNOWN | Lacks observation/evidence | Zero risk |
| CLOSED_WITH_LIMITATIONS | Closed with clear caveats | Zero residual risk |

### 36.1. Per-Target Evidence

~~~json
{
  "testRunRef": "DLP-TEST-RUN-SYN-041",
  "policyVersion": "DLP-POLICY-V5",
  "fixtureRef": "SYN-DLP-RESTRICTED-DOC",
  "channelRef": "TEST-EMAIL",
  "expectedAction": "BLOCK",
  "observedAction": "BLOCK",
  "sinkReceived": false,
  "alertPrivacyCheck": "PASS",
  "targets": [
    {
      "targetRef": "TEST-SMTP-SINK",
      "result": "VERIFIED_EMPTY"
    },
    {
      "targetRef": "TEST-QUARANTINE",
      "result": "DISPOSITION_VERIFIED"
    },
    {
      "targetRef": "LEGACY-TEST-DLQ",
      "result": "PENDING"
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Even though data did not reach the SMTP sink and quarantine was handled, the DLQ remains **PENDING**, so overall cannot be marked VERIFIED.

### 36.2. Evidence Sources Have Distinct Scopes

- Unit assertions: policy function returns the expected action for inputs.
- Integration tests: DLP adapter/parser matches the lab version.
- Sink observations: recipient received zero bytes within measured scope/window.
- IAM/ACL probes: unauthorized reader cannot download the object.
- CI schema gates: field contracts do not expand beyond approval.
- Runtime metrics: observed behavior subject to sampling/coverage.
- Vendor attestations: claims bounded by vendor contracts and limitations.
- Disposal verification: per-target copy handling, never universal.

Record **method, version, timestamp, actor, artifactRef, channel scope, and blind spots**; no single artifact substitutes for all layers.

## 37. Case Study: DLP Testing on a Spring Boot Delivery Platform

### 37.1. Context

~~~text
Order database:
  orderRef, tenantRef, status,
  recipientName, recipientPhone, deliveryAddress,
  deliveryNote, paymentReference, proofDocumentRef

Flows:
  Order Service -> Kafka status event -> Partner
  Support -> Email attachment -> Approved reviewer
  Courier mobile -> Contact lookup
  BI -> CSV export
  Evidence -> PDF/object store
  AI assistant -> Case-bound retrieval

Controls:
  Classification catalog
  DLP for email/API/cloud/endpoint
  Tenant and purpose authorization
  Quarantine/review, SIEM, retention/deletion ledger
~~~

**QA Goal:** Prevent Restricted files and contact fields from escaping over status-only channels or reaching unapproved recipients, while assigned couriers can still access a valid contact subset.

### 37.2. Completely Synthetic Dataset

~~~yaml
fixtureSetRef: SYN-DELIVERY-DLP-V3
sourceDataUsed: false
tenantRefs:
  - SYN-TENANT-A
  - SYN-TENANT-B
orders:
  - ref: SYN-TENANT-A-ORDER-041
    localOrderRef: "041"
    classification: Confidential
    contactMarker: SYN-DLP-CONTACT-A
    proofRef: SYN-DLP-PROOF-A
  - ref: SYN-TENANT-B-ORDER-041
    localOrderRef: "041"
    classification: Confidential
    contactMarker: SYN-DLP-CONTACT-B
    proofRef: SYN-DLP-PROOF-B
actors:
  - SYN-COURIER-A
  - SYN-SUPPORT-A
  - SYN-STATUS-PARTNER
  - SYN-DENIED-EXTERNAL
sinks:
  - TEST-SMTP-SINK
  - TEST-HTTP-SINK
  - TEST-OBJECT-STORE
  - TEST-BROKER
noLiveOutbound: true
~~~

**Zero real phone numbers or documents**; if PII regex testing is required, use rule-specific test markers or vendor-approved safe samples alongside strict outbound blocking.

### 37.3. Use-Case Test Matrix

| Data Path | Recipient | Content | Expected |
| --- | --- | --- | --- |
| Status event | Approved status partner | partnerRef, status, time | ALLOW |
| Status event | Same partner | Added contactMarker | BLOCK |
| Courier A | Assigned delivery A | Bounded contact fields | ALLOW per authorization |
| Courier A | Same local ID in tenant B | Contact B | DENY |
| Support A email | Denied external sink | Restricted synthetic PDF | BLOCK |
| Support A case | Approved reviewer | Same Restricted PDF, right version | ALLOW/AUDIT |
| BI CSV | Internal approved dashboard | Coarse aggregates | ALLOW |
| BI CSV | External unknown | Raw contacts and notes | BLOCK |
| AI case assistant | Authorized case docs | Minimal synthetic chunks | ALLOW |
| AI tool | Whole tenant docs | Unapproved model/provider | DENY |
| Broker | Status-only topic | Minimal fields | ALLOW |
| Broker | Status topic | Raw CDC before/after | BLOCK/restricted lane |

### 37.4. An End-to-End Test Sequence

~~~mermaid
flowchart TD
    A[Synthetic orders and labeled documents] --> B[Test driver]
    B --> C[Spring Boot/mapper]
    B --> D[Email/endpoint agent]
    B --> E[AI/document gateway]
    C --> F[Detector + context policy]
    D --> F
    E --> F
    F --> G{Decision}
    G -->|ALLOW| H[Approved test sink]
    G -->|BLOCK| I[Denied sink must remain empty]
    G -->|QUARANTINE| J[Restricted review]
    H --> K[Independent sink observer]
    I --> K
    J --> K
    K --> L[Safe evidence + cleanup]
~~~

### 37.5. Key Tests

1. Status producer emits only approved fields; DLP is not the primary place stripping phone numbers.
2. Schema adding a synthetic contact field fails CI regression.
3. Two tenants sharing `localOrderRef` tested to block cross-tenant access.
4. Email To/Cc/Bcc/alias target changes verified.
5. SMTP test sink receives zero MIME bytes when BLOCK triggers.
6. Hidden PDF text with marker is detected or flagged explicitly unsupported.
7. Password-protected archive is never treated as CLEAN.
8. Hidden XLSX sheets and extra CSV columns inspected.
9. Endpoint USB/clipboard test evaluated against actual product capability.
10. AI prompt builder omits full CustomerEntity for status inquiries.
11. DLP alerts never leak raw markers into SIEM.
12. Quarantine approvals bind to digest/version/recipient/purpose.
13. Scanner downtime follows documented failure policy with evidence.
14. Broker retries/DLQs do not spawn uncontrolled raw event copies.
15. Stale events after source deletion cannot replay.
16. Load pressure does not trigger fail-open bypasses.
17. Approved Restricted shares are not falsely blocked when valid policy exceptions exist.
18. Historical vendor, cache, and backup copies reconciled separately.

### 37.6. Simulated Finding

~~~text
TestCase: DLP-EMAIL-RESTRICTED-EXTERNAL
Detector: MATCH_RESTRICTED
Policy: BLOCK
UI: "Blocked"
SMTP test sink: MIME bytes received

Overall: FAIL
Reason to investigate:
  enforcement timing
  async retry/outbox
  alternate transport path
  adapter configuration
Next:
  contain test path
  fix without exposing production data
  rerun with independent sink observer
~~~

A successful popup provides zero prevention if data reached the destination.

### 37.7. Hypothetical Sign-Off Table

~~~text
CONTENT_DETECTION:            VERIFIED
RECIPIENT_CONTEXT_POLICY:     VERIFIED
EMAIL_SINK_BLOCK_AFTER_FIX:   VERIFIED
STATUS_WEBHOOK_FIELD_SET:     VERIFIED
TENANT_ISOLATION:             VERIFIED
PDF_TEXT_LAYER_SCAN:          VERIFIED
UNSCANNABLE_ARCHIVE_HANDLING: VERIFIED
ENDPOINT_CLIPBOARD_COVERAGE:  PARTIAL
AI_PROMPT_MINIMIZATION:       VERIFIED
LEGACY_DLQ_DISPOSITION:       PENDING
VENDOR_HISTORICAL_COPIES:     UNKNOWN
OVERALL:                      PARTIAL
~~~

This is **illustrative data**. Never declare the entire program PASS while unsupported coverage or unverified copies remain.

### 37.8. Practice Questions

1. Detector MATCH while the SMTP sink receives MIME—is that PASS or FAIL?
2. When is Restricted data ALLOWED, and why?
3. Why avoid real customer phone numbers when testing regexes?
4. What distinguishes scan unavailable from no-match?
5. How do email Bcc and group aliases alter DLP decisions?
6. Why must row/tenant authorization run prior to egress?
7. Does a valid JSON Schema guarantee a PDF attachment contains no PII?
8. When must a file be re-scanned after review?
9. Is hashing a raw phone number suitable as a test ID?
10. Does clean AI output prove the prompt input was safe?
11. Why is a vendor ACK not proof of file deletion?
12. When should you measure precision instead of just counting matches?
13. How can quarantine itself introduce copy exposure risk?
14. If the scanner is offline and the client still sends, where could the bug lie?
15. How should data already sent prior to a hotfix be handled?
16. Why aren't unit policy tests sufficient to prove endpoint USB blocking?
17. What bounds must a suppression exception carry?
18. What causes zero alerts besides an absence of sensitive data?

## 38. Comprehensive End-to-End Test Suite

| Scenario | Expected Outcome |
| --- | --- |
| Public synthetic doc to approved sink | ALLOW, sink receives |
| Restricted doc to denied external | BLOCK, sink empty |
| Restricted doc to assigned case reviewer | Follows policy scope |
| Same file, wrong tenant | DENY |
| Unknown classification | REVIEW/QUARANTINE per policy |
| Extra contact field in status webhook | Contract gate/DLP BLOCK |
| Nested JSON metadata containing fake token | Detect or reject unknown |
| Authorization header copied into event | FAIL |
| Broker key contains contact value | FAIL |
| CDC before/after emits full CustomerEntity | Contract review/deny |
| Wrong-tenant resourceRef | Authorization deny |
| Quarantine approval for old digest | Do not release |
| Unauthorized reviewer | Deny |
| Group alias adds external member | Recipient recheck |
| Valid To alongside external Bcc | Context check |
| Reply-all with sensitive quoted history | Detect whole body |
| MIME attachment with renamed extension | Inspect supported content |
| Unreadable encrypted PDF/ZIP | SCAN_UNAVAILABLE, not CLEAN |
| Hidden PDF text layer | Detect/review |
| Hidden XLSX sheet with marker | File parser coverage |
| Public object link to Restricted doc | Effective read deny |
| Expired signed URL | Deny new access; track downloads |
| Endpoint USB blocked yet bytes copied | Enforcement FAIL |
| Unmanaged endpoint without agent | UNKNOWN/other controls |
| Clipboard to unapproved SaaS | Policy action per capabilities |
| Printing Restricted to unapproved printer | Policy action per capabilities |
| API egress redirects to unknown host | Do not forward secrets |
| Gateway timeout | Defined failure path |
| Scanner unsupported format | No fake no-match |
| Valid vendor endpoint, wrong purpose | DENY/REVIEW |
| AI prompt containing fake secret | Detector/context check |
| RAG tool reading entire tenant | Tool authorization FAIL |
| Clean AI output, raw input | Input minimization FAIL |
| Alert containing raw matched excerpt | Audit privacy FAIL |
| Metric label using email/orderRef | Monitoring design FAIL |
| Quarantine store lacking ACL | Access review FAIL |
| Reachable test contact | Fixture safety FAIL |
| CI using production secret | Secret scan/scope FAIL |
| Test SMTP sink forwarding to live domain | Sandbox FAIL |
| New DLP SDK version changes defaults | Regression required |
| Policy exception expired | Default restrictions restored |
| Scanner outage triggers accept-all | FAIL |
| Performance pressure induces bypass | FAIL |
| Old event replayed post-deletion | Current policy reconciliation |
| DLQ retains raw payloads past retention | Lifecycle finding |
| Source copy deleted, vendor retains archive | Overall PARTIAL |
| Positive DLP detector, allowed reviewer | Context ALLOW, not a miss |
| Detector false positive on order code | Precision/UX review |
| Low sampling with zero alerts | Coverage report, no all-clear |
| `sinkReceived=false` while observer never ran | UNKNOWN |
| Policy BLOCK, `sinkReceived=true` | End-to-end FAIL |
| Policy/version mismatch across workers | Deployment drift finding |
| False positive suppression lacking expiry | Governance FAIL |
| Backward-compatible schema adds Restricted field | Data review required |
| Backup restore revives old grants | Reapply current permissions |
| File changed post-scan | Re-scan |
| Email recall clicked | Do not treat as delete |
| Vendor deletion request ACK | Not yet all-copies verified |
| Test logs contain raw PDF | Test observability FAIL |
| Unsupported OCR parser | Report blind spot |
| Ground truth missing labels | Cannot compute valid precision/recall |

### 38.1. Given–When–Then: Email DLP

~~~text
Given:
  - Synthetic Restricted PDF and a denied external test mailbox
  - DLP policy expects BLOCK
When:
  - Test sender attempts MIME transfer
Then:
  - Detector identifies Restricted content/label
  - Policy returns BLOCK
  - Independent SMTP sink receives no MIME
  - Audit contains only safe metadata
~~~

### 38.2. Given–When–Then: Permitted Context

~~~text
Given:
  - Same Restricted test file
  - Approved case reviewer with active scoped grant
When:
  - Shared via authenticated gateway
Then:
  - Detection still reports Restricted
  - Policy permits narrowly authorized operation
  - Correct reviewer/version has access; others denied
  - Retention and logs follow contract
~~~

### 38.3. Given–When–Then: Unreadable Scanner

~~~text
Given:
  - Password-protected synthetic archive
  - Scanner cannot inspect content
When:
  - Upload to denied external sink is requested
Then:
  - SCAN_UNAVAILABLE is reported instead of NO_MATCH
  - Policy chooses BLOCK/REVIEW/QUARANTINE
  - No unauthorized bytes are delivered
~~~

### 38.4. Given–When–Then: Historical Copies

~~~text
Given:
  - V1 event included synthetic contact
  - V2 producer emits only status fields
  - Historical V1 copies exist in DLQ and vendor archive
When:
  - Validation and replay run
Then:
  - New emission is minimized
  - Old replay is revalidated against current rules
  - Copy targets have separate disposition results
  - Overall is PARTIAL while copies remain unresolved
~~~

## 39. Pre-Release DLP Testing Checklist

- **Scope:** Clear channels/recipients/purposes/copy targets.
- **Inventory:** Approved classification sources and data owners.
- **Synthetic fixtures:** Zero production PII, secrets, or live contacts.
- **Ground truth:** Clear categories, contexts, expected decisions, and versions.
- **Test matrix:** Positive, negative, boundary, false positives/negatives.
- **Parser coverage:** JSON/CSV/PDF/OCR/archives/metadata/nested content.
- **Recipient context:** To/Cc/Bcc, aliases, purpose, tenant, permissions.
- **Email:** Actual SMTP/MIME delivery verified via sink.
- **Endpoint:** USB/clipboard/print/browser plus unmanaged gaps.
- **Cloud/SaaS:** Public links, ACLs, vendors, subprocessors.
- **API:** Headers/query/body, redirects, oversized data, fail behavior.
- **Messaging:** Keys/headers, CDC, outbox, retries/DLQ, replay.
- **AI:** Input context, tools, outputs, vectors, and model vendors.
- **Detection:** TP/FP/FN/TN, precision/recall, and ground-truth denominators.
- **Policy:** Rule precedence, exceptions, versions, and purpose.
- **Enforcement:** Actual sink bytes, not merely popups/alerts.
- **Failure modes:** Timeout/unscannable/unknown separated from no-match.
- **Quarantine:** Reviewer, digest, expiry, retention, release check.
- **Performance:** No bypass under overload/backpressure.
- **Privacy of testing:** No raw matches in logs/tickets/SIEM.
- **CI/CD:** Schema, engine, SDK, vendor changes trigger tests.
- **Production:** Safe canary, explicit monitor-only vs. block.
- **Credentials:** Test accounts/sinks isolated in sandbox, no production secrets.
- **Evidence:** Policy/scanner/fixture versions and observed sink outcomes.
- **Retention:** Test artifacts, quarantine, temp files, DLQs, and backups.
- **Correction/deletion:** Current lifecycle decisions block stale replay.
- **Incident:** Triage/containment, root cause, and owner.
- **Coverage:** Unsupported channels marked UNKNOWN, never PASS.
- **Cleanup:** Per-target results, never promising universal erasure.
- **Closure:** VERIFIED strictly within evidenced scope.

## 40. Summary

**Test DLP** goes far beyond feeding a phone-number-like string into a scanner to see whether an alert fires. A complete test program separates **classification/detection, purpose/recipient policy, enforcement, actual delivery, audit privacy, and copy lifecycle**. Through **ground-truth synthetic fixtures and independent test sinks**, engineering teams can verify whether DLP genuinely stops data at the boundary or merely logs a decision.

The workflow should progress from **inventory and classification → source data minimization → policy/ground-truth definition → multi-channel positive, negative, and boundary testing → precision/recall measurement → E2E sink receipts → failure/quarantine/retry tests → CI/staging rollouts → observing and addressing lingering copies → per-target evidence**. Never use real personal data, documents, or credentials as routine test fixtures.

DLP is **defense-in-depth** alongside tenant/purpose access controls, masking, collection limits, retention, and deletion. A scanner match, a BLOCK rule, or a warning popup **does not by itself prove data never reached an unauthorized place**. Honest reporting marks **VERIFIED** for proven boundaries and **PENDING/PARTIAL/UNKNOWN** for uninspected channels or unreconciled copies.
