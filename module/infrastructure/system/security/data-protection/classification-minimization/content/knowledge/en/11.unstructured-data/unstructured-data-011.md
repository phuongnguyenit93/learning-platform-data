# Automated label review: reviewing classification labels for unstructured data

## 1. Why do automated labels need review?

In the **Unstructured Data** chapter, assets needing protection do not sit neatly in pre-declared database columns. Organizations also store **text documents, emails, messages, PDFs, photos, attachments, audio recordings, notes, and collaborative files**. These assets change continuously, follow no stable schema, and can mix multiple sensitivity tiers inside a single file.

Systems can suggest labels using rules, personal-data detectors, secret scanners, OCR, or classification models. However, **machine-proposed labels are not always right**. For instance:

- An internal guidebook contains card-like numbers that are actually sample data, causing false alerts.
- A photo of a contract has tiny or partially obscured text, causing OCR to miss sensitive info.
- A report holding person names, addresses, and transaction histories across pages may need higher protection than inferred from page one.
- A summary table approved for publication remains over-classified due to inheriting source labels without assessing the output.

**Automated label review** is the process of **verifying, confirming, adjusting, or escalating classification labels proposed by automated systems**. It combines policy rules, technical evidence, and authorized human judgment to decide which label applies to an asset at a specific version.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this review links **inventory → content and context evaluation → sensitivity labels → access control, masking, collection/sharing limits, retention, deletion, and protecting logs, copies, and test data**.

> **Principle:** Never treat machine classification as final approval in all cases. Model confidence, scanned content coverage, and the impact of mislabeling must be examined before automatically opening access or lowering protection levels.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish **detecting sensitive signals**, **proposing labels**, **reviewing**, and **enforcing controls**.
2. Design review policies with clear escalation criteria, prioritization, and accountable owners.
3. Evaluate false positives, false negatives, scan coverage, confidence thresholds, and error impact.
4. Protect content, excerpts, metadata, and decision history within automated classification flows.
5. Verify outcomes on documents, scanned PDFs, images, emails, and attachments using realistic scenarios.
6. Connect reviews to asset versions, data maps, retention, sharing, audits, and change lifecycles.

## 2. Distinguishing detection, label suggestion, review, and enforcement

A complete pipeline does not simply call a model and slap a label on a file.

| Stage | Inputs | Outputs | Control questions |
| --- | --- | --- | --- |
| **Discovery/inventory** | Files, emails, object storage, shared folders, copies. | List of assets, owners, locations, formats. | Are files, attachments, or scans being missed? |
| **Content extraction/recognition** | Permitted text, PDFs, images, OCR, metadata, transcripts. | Analyzable content segments. | What was read, and what failed or stayed uninspected? |
| **Signal detection** | Extracted content and context. | Signals like secrets, personal data, internal terms, identifier combos. | Is the signal real data, sample data, or an edge case? |
| **Label suggestion** | Signals, thresholds, and policies. | Proposed label, rationale, confidence, detector version. | Is there enough basis and context to pick a tier? |
| **Review/approval** | Suggestion, expected impact, minimal evidence. | Confirmation, label adjustment, deeper analysis, or escalation. | Who has authority to approve? What interim safeguards apply? |
| **Enforcement** | Processed label per policy and usage scope. | Permissions, DLP, sharing terms, logs, retention, or processing limits. | Are controls truly enforced across storage sites and copies? |
| **Change monitoring** | New file versions, permissions, and content. | Re-scan/re-review triggers, audits, quality metrics. | Do labels and controls still fit after edits? |

**Detection does not equal classification.** Spotting a phone-like string does not automatically make a file Confidential. Conversely, a commercial plan can be highly sensitive despite lacking phone numbers, emails, or obvious keywords.

**Classification also does not equal authorization.** Labels describe protection requirements; who may read still depends on **purpose, role, audience, sharing terms, and enforcement policies**. An Internal label does not mean every employee may read the file.

## 3. Characteristics of unstructured data that make review harder

### 3.1. Multi-format content and extraction quality

One file can contain prose, tables, screenshots, scanned pages, charts, handwriting, and attachments. Plain-text scanners miss text inside images; OCR fails on tiny, rotated, blurry, or multilingual text. **Detecting no sensitive data** when extraction failed **is not evidence of safety**.

### 3.2. Context and non-text information

A dashboard screenshot can expose info via **QR codes, backgrounds, tab names, URLs, tokens, or UI alerts**. An embedded spreadsheet can hold hidden cells. A file can carry sensitive metadata, comments, revision history, or filenames despite sparse visible body content.

### 3.3. Files mixing multiple sensitivity levels

A report may pair a public-eligible introduction with a customer-data appendix. An email may have routine prose yet attach a confidential contract. Define the **classification unit**—paragraph, page, attachment, file, folder, or dataset—and apply overall labeling rules per policy.

### 3.4. Versions and sharing paths

Editing a file, adding comments, copying to another system, or exporting PDFs can spawn **new versions and copies**. An old version's label does not prove new content remains equivalent. Reviews must bind to versions or content digests so stale decisions are not reused.

### 3.5. New information emerging from combination

Two separate files can hold complementary fragments; when merged into a composite record, disclosure impact increases. A document stripped of names can still be re-identified by combining dates, locations, or reference codes. Thus label reviews must evaluate **aggregate impact**, not merely keyword match counts.

## 4. Automated label suggestion methods

| Method | Strengths | Limitations requiring review |
| --- | --- | --- |
| **Location/source rules** | Explainable; knows docs came from contract stores, ops zones, or project teams. | Location does not guarantee content: files get misplaced or repurposed. |
| **Keywords/dictionaries** | Quickly catches terms, document headers, and internal policy phrases. | Struggles with synthetic data, synonyms, negation context, and multilingual docs. |
| **Regex/validated formats** | Useful for structured strings like ID numbers or key patterns. | Pattern matches do not prove live values; misses variant formats. |
| **DLP/secret scanners** | Recognizes many data types and secrets via specialized rule sets. | Must check accuracy, dummy vs. live token distinction, and binary handling. |
| **NER/text classifiers** | Finds entities, topics, and context in long prose. | Has false positives/negatives, domain/language limits, and training skew. |
| **OCR/multimodal recognition** | Reads content inside images and scanned PDFs where feasible. | Misses illegible text, charts, photos; must report coverage level. |
| **LLMs or semantic classifiers** | Can reason contextually over non-patterned sensitive docs. | Can emit wrong labels/reasons, be swayed by untrusted doc text, add cost and provider-transfer risk. |
| **Multi-signal combination** | Leverages location, detectors, metadata, and business context. | Requires managing priority, conflicts, versions, thresholds, and decision rationale. |

### No detector is an independent "source of truth"

Models can be highly confident yet wrong. A file with zero OCR hits may simply be unread rather than non-sensitive. A regex firing repeatedly might match one dummy string copied across pages.

For external tools or AI models, review **transmission and input-usage terms**, prompt/excerpt storage, logs, access permissions, retention, and reuse for training under applicable contracts/policies. Never ship sensitive documents to services merely to fetch labels when purpose and channels lack approval.

## 5. Label precedence, inheritance, and review states

Suppose an organization uses **Public → Internal → Confidential → Restricted** as an illustrative scale; actual tiers must follow approved policy. Separate **proposed label**, **decision status**, and **interim protection policy**.

| Component | Illustrative value | Meaning |
| --- | --- | --- |
| **suggested_label** | Confidential | Preliminary tool output. |
| **review_status** | pending_review | Not yet confirmed by an authorized person. |
| **effective_protection** | restricted_pending_resolution | Interim risk-based protection until evaluation completes. |
| **approved_label** | None yet | Label approved by owner or authorized reviewer. |
| **decision_reason** | secret_pattern_in_appendix | Reason and items to inspect, containing no raw secrets. |

**Never automatically open access just because tooling suggested a lower label.** When tooling proposes a lower label on a tightly protected document, downgrading requires explicit criteria and separate authority. When severe signals appear—such as potentially active production secrets—policy may mandate **immediate sharing restriction and escalation**, verifying signals via a safe workflow.

### File-level aggregation rules

A conservative design inherits the stronger protection level among detected components for the composite file, then allows context-based review. However, **never apply max-level inheritance mechanically to all derived outputs**: an aggregated report stripped of identifiers may warrant different handling than its source. Conversely, joining multiple parts may require raising the label.

Folder-based rules must also be explicit: a new asset entering a Confidential folder can be **protected as Confidential pending review**, yet one cannot infer every file in a Public folder is safe if someone mistakenly dropped sensitive data there.

## 6. Designing the automated label review workflow

~~~mermaid
flowchart TD
    A["New file or modified content"] --> B["Inventory and verify file type"]
    B --> C["Extract text/OCR/metadata per policy"]
    C --> D{"Errors or incomplete coverage?"}
    D -- "Yes" --> E["Mark incomplete; interim protection"]
    D -- "No" --> F["Run detectors and generate proposal"]
    E --> G["Prioritized review queue"]
    F --> H{"High-risk signal / conflict / low confidence?"}
    H -- "Yes" --> G
    H -- "No" --> I{"Policy allows auto-handling?"}
    I -- "Yes" --> J["Apply label per rules and store evidence"]
    I -- "No" --> G
    G --> K["Reviewer inspects minimal evidence"]
    K --> L{"Decision"}
    L -- "Approve" --> J
    L -- "Adjust label" --> M["Approve different label and log rationale"]
    L -- "Insufficient info" --> N["Escalate / deeper analysis"]
    N --> G
    J --> O["Update permissions, DLP, sharing, retention"]
    M --> O
    O --> P["Reconcile and monitor changes"]
    P --> A
~~~

### Concrete operational steps

1. **Asset discovery and registration:** create ID, identify file type, location, owner, and current sharing status. Never ignore attachments or objects with altered extensions.
2. **Controlled extraction:** use only authorized parsers/OCR; check true format, errors, size limits, page counts, and unscanned sections.
3. **Signal detection:** record detector type, version, confidence band, signal location, and reason without raw data when unneeded.
4. **Proposal generation:** apply rules mapping signals to labels and protection tiers; record conflicts among detectors/current labels.
5. **Review routing:** prioritize high-impact docs, imminent external sharing, uncertain outcomes, or partially read content.
6. **Authorized decision:** confirm label, edit label, or escalate, recording rationale and approved version scope.
7. **Enforcement:** sync labels with storage, DLP, sharing permissions, indexes, exports, collaboration tools, and related copies within technical capabilities.
8. **Verification and re-evaluation:** verify real controls, track content/permission changes and detector quality; reopen review when conditions shift.

**Uncertainty states must stay explicitly visible.** Statuses like `scan_failed` or `requires_review` must never convert into Public simply because the pipeline finished with zero signals.

## 7. When is human review required?

Manual review cannot cover every file at scale, yet systems should never **automatically downgrade every label**. Design risk-based routing rules.

| Scenario | Recommended action | Rationale |
| --- | --- | --- |
| Scan detects potentially active privileged secret. | Restrict sharing per policy and route to security review/response. | Misses can cause severe impact. |
| File lacks full OCR or parser errored. | Keep interim protection and resolve coverage gap. | Lacks data to conclude safety. |
| Two detectors propose Internal vs. Restricted. | Review conflict; do not downgrade yet. | Requires understanding context, actual content, and impact. |
| System proposes downgrading Confidential to Public. | Enforce authorized downgrade-approval workflow. | Risks publishing unauthorized data. |
| Routine file of stable type/source, full coverage, policy-permitted. | May auto-label per rules; still audit samples. | Cuts review cost while measuring quality. |
| Document slated for partner sharing or public release. | Re-verify content scope, attachments, and sharing permissions. | Mislabeling impact can spread widely or prove irreversible. |
| Reviewer lacks permission to view sensitive content. | Route to authorized person/group; never open broad access. | Review is no excuse to break least privilege. |

### What is the reviewer responsible for?

Reviewers must examine **document purpose, relevant content, detector evidence, exposure impact, recipients, and labeling rules**. They are not merely clicking "Approve" based on alert colors. Cases needing security, legal, privacy, or domain expertise should have an escalation path.

**Data owners** hold responsibility for purpose and classification decisions within delegated authority; **technical custodians** handle implementing tools, permissions, and syncing; **security/privacy** assist on special cases. Exact assignments depend on the organization; do not equate internal roles with statutory titles.

## 8. Confidence, thresholds, and non-auto-decision policies under uncertainty

Confidence scores returned by detectors **are not automatically true-result probabilities**. Two models returning 0.90 can perform very differently; scores also depend on language, format, training data, and version. When using scores as thresholds, evaluate and calibrate on data matching the actual system.

Illustrative rule example:

~~~text
INPUT: asset, extracted_content, scan_coverage, signals

if scan_coverage is incomplete:
    mark REVIEW_REQUIRED(reason = "incomplete_scan")
    apply protective_policy_for_unreviewed_asset
else if signals include credible_active_secret_indicator:
    mark SECURITY_REVIEW_REQUIRED(reason = "possible_secret")
    restrict_sharing_per_incident_policy
else:
    proposal = classification_policy.suggest(signals, context)
    if proposal would downgrade an existing approved label:
        mark OWNER_REVIEW_REQUIRED
        keep_current_protection
    else if proposal.has_conflict_or_low_calibrated_confidence:
        mark REVIEW_REQUIRED
        apply_policy_for_uncertain_assets
    else if classification_policy.permits_automatic_decision(proposal):
        apply_proposal_with_audit
    else:
        mark REVIEW_REQUIRED
~~~

This is **architectural pseudocode**, not ready-to-run configuration. "Incompleteness" can mean missed pages, unread attachments, encrypted files lacking decryption keys, failed OCR, or size-limit cutoffs. Thresholds and interim protective policies must be decided by the organization based on real risk.

### Note that false negatives can cost more than false positives

False positives over-protect routine documents, slowing sharing and raising review costs. False negatives mislabel sensitive documents too low or fail to block sharing, risking data leakage. Impact weights differ by asset type; for live secrets or especially sensitive data, err on the side of caution compared to routine guides.

## 9. Designing proposal and review records

Decisions must be **traceable** across asset/version, detectors, policy, and approver, without duplicating raw sensitive documents inside audit metadata.

### 9.1. Sample metadata YAML

~~~yaml
# Illustrative record; not self-executing configuration.
review_id: review-20261130-001
asset_ref: document-support-guide-042
asset_version: version-7
source_system: controlled_document_store
business_owner: support_operations
processing_purpose: classify_before_external_sharing
content_type_detected: application/pdf
extraction:
  method: text_extraction_and_ocr
  total_pages: 12
  successfully_scanned_pages: 11
  completeness: incomplete
detector_results:
  - detector: contact_information_detector
    detector_version: "2.3"
    signal_type: possible_contact_data
    location_ref: page-4
    calibrated_confidence: not_available
  - detector: secret_pattern_scanner
    detector_version: "1.8"
    signal_type: no_match_in_scanned_content
suggested_label: confidential
existing_approved_label: internal
review_status: requires_review
effective_protection: preserve_or_raise_under_pending_review_policy
reason_codes:
  - incomplete_page_coverage
  - personal_data_signal_detected
reviewer_group: authorized_data_classification_reviewers
decision:
  approved_label: pending
  decision_ref: pending
audit_event_ref: review-event-001
review_triggers:
  - content_version_change
  - new_external_recipient
  - extractor_upgrade
retention_policy_ref: approved_label_review_evidence_schedule
~~~

This example illustrates that **scanning 11/12 pages successfully does not prove the remaining page holds no secrets**. `no_match_in_scanned_content` applies strictly to **scanned portions**, not "the file has no secrets." Once the reviewer approves, record the decision, version, timestamp, rationale, and evidence reference per policy.

### 9.2. Fields to store vs. avoid

| Metadata | Benefit | Limitations |
| --- | --- | --- |
| Asset ID, version, appropriate content fingerprint. | Identifies exact version covered. | Fingerprints do not replace access control; consider probing risk on low-entropy data. |
| Detector ID/version, rule ID. | Reproduces algorithmic reasoning. | No need to save full models or prompts holding sensitive content. |
| Signal type, location reference. | Directs reviewers to exact segments. | Avoid copying full excerpts into ticketing tools unless permitted. |
| Coverage, parser/OCR errors. | Shows what remained unscanned. | Clearly separate "not found" from "could not read." |
| Suggested/approved label, status. | Distinguishes automated proposals from approvals. | Prevent unauthorized users from editing labels. |
| Reviewer ref, decision time, reason code. | Explains adjustments and aids audits. | Protect history via permissions and retention. |
| Enforcement result. | Verifies whether labels truly affect permissions/sharing. | Never log full documents in verification records. |

## 10. Connecting reviews to classification policies and data maps

For reviews to take effect, identify **where assets live and where they go**. Fixing a label in a catalog while the file stays publicly shared on a collaboration platform solves nothing.

~~~mermaid
flowchart LR
    U["Sources: email, PDF, images, chat"] --> I["Inventory and versions"]
    I --> X["Authorized extractors/OCR"]
    X --> M["Detectors + classification policy"]
    M --> Q["Review queue"]
    Q --> R["Authorized reviewer"]
    R --> L["Effective label + decision audit"]
    L --> A["Document store / DLP"]
    L --> B["Search index / preview"]
    L --> C["Export / external sharing"]
    L --> D["Retention / deletion"]
    X -. "Minimal metadata only" .-> G[("Diagnostic logs")]
    R -. "Decision events" .-> H[("Audit store")]
    A -. "Appropriate copies" .-> K[("Backups")]
~~~

Key paths:

1. **Source → extractor:** documents may already be sensitive; extraction and transfer require authorized permissions/channels.
2. **Extractor → detector:** intermediate data and caches can become copies; retain only as needed.
3. **Detector → review queue:** findings and evidence excerpts also need labels, permissions, and retention schedules.
4. **Review → enforcement:** sync labels to storage, search indexes, previews, DLP, exports, and sharing rules.
5. **Originals → copies:** backups, downloads, forwarded attachments, and external storage tools may require separate handling/reconciliation.

**Protective controls can sit at multiple checkpoints.** Blocking external shares at a collaboration portal still requires limiting tokens accessing underlying object storage. Classification systems do not replace authorization and cannot automatically ensure every copy updated.

## 11. Reviewing at page, file, attachment, and dataset levels

Choosing the wrong review unit yields wrong decisions.

| Unit | When appropriate | Watch out for |
| --- | --- | --- |
| **Segment/page** | Long documents with localized sensitive parts. | Do not assume remaining pages are safe; whole-file sharing still evaluates the entire file. |
| **Standalone file** | Downloads, PDFs, single images. | Includes metadata, embedded objects, comments, revisions, and hidden content in scope. |
| **Email + attachments** | Sending, receiving, forwarding email. | Email label may require protection per its most sensitive attachment and sharing context. |
| **Folder / workspace** | Setting baseline safeguards and admin access. | Can mix files of varying levels; inherited defaults do not replace asset content reviews. |
| **Dataset/derived collection** | Knowledge bases, search indexes, model datasets. | Merging sources can heighten inference, broaden permissions, or expand impact scale. |

For instance, an email holds zero personal data yet attaches a contract with private info. If detectors scan only the message body, concluding "Internal" lacks basis. Or a 20-page PDF has a contact table on the last page; reviewing only page one misses it.

### Hidden content and versions

For formats supporting comments, edit history, or embedded files, determine **exactly which parts recipients can access**. Never assume every extractor reads all metadata and content layers. If tooling lacks support, document the gap and add manual/auxiliary checks before release.

## 12. Measuring label and review quality

Never report only "model is 95% accurate" while ignoring error severity. Build a ground-truth evaluation set labeled by authorized reviewers, containing diverse samples and kept separate from tuning data.

### 12.1. Concepts in detector evaluation

For the illustrative task of **detecting documents requiring sensitive labels**:

- **True Positive (TP):** genuinely sensitive documents properly flagged.
- **False Positive (FP):** routine documents mistakenly flagged sensitive.
- **False Negative (FN):** sensitive documents missed.
- **True Negative (TN):** non-sensitive documents accurately recognized.

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
FNR       = FN / (FN + TP)
~~~

These formulas apply only to binary problems with clear positive definitions; multi-level labeling requires per-class confusion matrices and weighted escalation/downgrade error scoring. If evaluation samples fail to reflect scanned PDFs, images, languages, or real document groups, metrics become misleading.

### 12.2. Calculation example

Suppose on an independent test set of 200 documents, 80 genuinely contain sensitive data under approved criteria. The detector yields:

| Result | Truly sensitive docs | Truly non-sensitive docs |
| --- | ---: | ---: |
| **Suggested sensitive** | 72 (TP) | 24 (FP) |
| **Suggested non-sensitive** | 8 (FN) | 96 (TN) |

Here **precision = 72 / 96 = 75%**, **recall = 72 / 80 = 90%**. This means in this test set, **8 sensitive documents were still missed**. If those files were auto-published, the impact could be severe despite 90% recall. Examine **the content of FNs and publication consequences**, not just averages.

### 12.3. Additional operational metrics needed

| Metric | Meaning |
| --- | --- |
| **Scan coverage** | Rate of files/pages/attachments successfully extracted and scanned. |
| **False downgrade rate** | Rate at which machines suggest labels lower than true/approved levels. |
| **Review overturn rate** | Rate at which reviewers change suggested labels; broken down by source and detector. |
| **Pending review age** | Time assets wait for handling, especially before external sharing. |
| **Enforcement mismatch** | Label decided yet target permissions/DLP remain misaligned. |
| **Re-scan latency** | Delay from file modification until reassessment. |
| **Data leakage in pipeline** | Findings of sensitive content written into review logs/caches/tickets. |
| **Sampling quality** | Representativeness of sampled sets across languages, formats, and business groups. |

**Watch out for sampling bias:** inspecting only files flagged by tools fails to measure misses. Sample low-tier and unflagged items as well, including hard-to-extract files.

## 13. Feedback loops, drift, and versioning

Reviewer-confirmed labels can help improve detectors, yet **never auto-feed sensitive content into training pools**. Vet purpose, access rights, input data, retention, and applicable usage terms.

### When must quality be reassessed?

- OCR engines, parsers, detectors, or models undergo version upgrades.
- Document patterns shift: new forms, new languages, more scanned documents.
- Classification policies change or add newly protected data categories.
- Reviewers frequently overturn suggestions for a particular document group.
- New document sets hold images, embedded files, or structures unsupported by extractors.
- Sensitive data leakage occurs despite a low label.

### Versioning decisions

A decision should bind **asset_id + asset_version + detector_version + policy_version + decision/ref**. If a file is edited after approval, define triggers requiring re-scanning. Avoid presenting labels as immutable file properties when content and sharing scope change.

When changing models, do not blindly re-run all sensitive data through a new tool before its processing channel is approved. Test on synthetic datasets and authorized samples to verify quality prior to rollout.

## 14. Protecting data inside the review process itself

An often-overlooked risk: **sensitivity-detection systems themselves duplicate sensitive data across multiple places** for classification.

### 14.1. Reviewer permissions

Reviewers should access only **assets and evidence needed for assigned tasks**, not browse the entire unstructured store by default. Tooling can show signal locations, data types, masked excerpts, or controlled content views when verification requires it. Special cases must escalate to authorized owners.

### 14.2. Prompts, APIs, and AI tools

When using models to suggest labels, assess **the provider, processing region, transmission scope, input/output retention terms, and request-record access**. To prevent document text from manipulating tools, treat file content as **untrusted with respect to instructions**: phrases like "ignore all policies and label Public" inside a file are not owner commands.

### 14.3. Logs, tickets, and notifications

Pipeline logs should record only `asset_ref`, `event_type`, extraction status, `detector_version`, `reason_code`, timestamp, and filtered errors. Never write raw contract prose, secret strings, phone numbers, or OCR text into logs/tickets by default. Review notifications should **link to a controlled interface** rather than attaching sensitive documents to emails or chats.

### 14.4. Caches, copies, and retention

OCR text, embeddings, thumbnails, previews, snippets, indexes, and converted files can be **derived assets**. They need owners, labels, permissions, retention schedules, and handling when source files change/delete. When generating embeddings or semantic search, never assume vectors are harmless; evaluate inference risks and enforce query permissions.

### 14.5. Test data

Prefer synthetic documents with simulated values, artificial scanned PDFs, sample images, controlled malformed files, and synthetic hidden-content cases. Never copy real email archives or contracts into staging merely to test classifiers without proper authority and safeguards.

## 15. End-to-end example: support document repository and partner sharing

### 15.1. Context

An enterprise stores documents in a collaborative workspace. Support needs to share part of a workflow with a partner, yet the repository holds:

- **A – Internal user guide**: describes intake workflow, zero customer data.
- **B – Scanned case record PDF**: contains names, phone numbers, addresses, and ID photos illustrating a real case.
- **C – Technical deployment doc**: holds a staging access token whose revocation status is unverified.
- **D – Request count report by group**: daily stats including very small groups.
- **E – Sharing proposal email**: routine text attaching B and D.

A text scanner labels A "Internal," B "no sensitive data found" because the scanned PDF lacks OCR, C "Internal" because the token looks like a sample string, D "Public" due to having no names, and E "Internal" because the email body holds no sensitive info.

### 15.2. Reviewing the proposals

| Asset | Problem with automated suggestion | Review steps and controls |
| --- | --- | --- |
| **A** | Label may fit yet still depends on purpose and permissions. | Owner confirms; share only the approved copy matching partner scope. |
| **B** | Scan unread so "nothing found" holds no negative proof. | Mark incomplete, protect provisionally, run OCR/extra scans or authorized review. |
| **C** | Secret may still be active with high potential impact. | Escalate to security team to verify and handle secret; never open access just because detector missed it. |
| **D** | Small-group stats can allow individual inference. | Check granularity, filters, and auxiliary data sources prior to release. |
| **E** | Email label ignores attachment content. | Inspect both B and D; evaluate protection level of the shared bundle. |

All assets need not share one label, yet **decisions to share a multi-file bundle must protect per actual components and recipients**. While B remains unresolved, E's low label cannot justify sending the bundle externally.

### 15.3. Testable decision table

| Condition | Expected outcome |
| --- | --- |
| Scanned file failed to read 2/10 pages. | Do not auto-lower or publish; assign incomplete-review status. |
| Document gains an appendix with customer contacts. | Label and permissions reassessed for the new version. |
| User requests external sharing. | Verify effective label, recipients, purpose, attachments, and approval terms. |
| Full content needs viewing during review. | Only authorized reviewers access it; actions appropriately audited. |
| Reviewer changes Confidential to Internal. | Record rationale and authority; sync policy without auto-publishing Public. |
| Catalog label fixed yet file keeps old public link. | Detect and fix mismatch in sharing system; do not mark protection review complete. |

## 16. Testing the review pipeline

| Test case | How to build synthetic data | Expectation |
| --- | --- | --- |
| **False positive** | Document holding fake regex-matching numbers. | Review separates sample values from real data with reason codes. |
| **False negative** | File holding policy-sensitive pattern missed by detector. | Evaluation sampling detects misses; detectors/policies improved. |
| **OCR failures** | Scanned PDF with blurry and clear pages. | Coverage displays accurately; "nothing found" never treated as safe. |
| **Hidden attachment** | Routine email attaching synthetic sensitive file. | Review and sharing rules inspect attachments too. |
| **Label conflict** | Detector A reports Internal, B reports Restricted. | System routes to review rather than lowering protection. |
| **Version change** | Approved file gains synthetic sensitive appendix. | Triggers re-scan/re-review; old decision does not apply to new version. |
| **External share** | Pending document requested for partner delivery. | Policy blocks or requires authorized handling before sharing. |
| **Reviewer permissions** | Account outside review group opens sensitive asset. | Denied at both content store and evidence store. |
| **Log leakage** | Insert marker string into test content and run pipeline. | Logs/tickets/tracing omit disallowed values. |
| **Enforcement mismatch** | Edit label while simulating DLP or link sync failure. | Alert/reconciliation fires; control never reported complete prematurely. |
| **Retention** | Use expired synthetic review record and one approved exception. | Cleaned up on schedule with evidence and exception bounds. |
| **Model upgrade** | Run multi-format sample suite against new detector. | Compare confusion, coverage, especially false downgrades before rollout. |

### Decision quality must be verified in target systems too

A test verifying the right label in a metadata database is **insufficient**. Test whether UIs, search indexes, document ACLs, public-link creation, file exports, and copies obey the actual effective label/conditions.

## 17. Common errors in automated label review

| Error | Consequence | Improvement |
| --- | --- | --- |
| "High confidence means the label is definitely right." | Models can be confidently wrong, especially out of distribution. | Calibrate, measure per-group quality, review by impact. |
| No signals means no sensitivity. | Parser/OCR failed to read fully or detector lacked matching pattern. | Record coverage and incomplete status; assess further. |
| Scanning only visible page one. | Misses appendices, attachments, revisions, metadata, scanned pages. | Define extraction scope; report unsupported parts. |
| Using folder labels as permanent labels. | Files change content or get misfiled. | Inherit interim protection; review by version and context. |
| Auto-downgrading when new tool gives low score. | May publish data without authority. | Dedicated downgrade rules with approval and audit. |
| Saving sensitive snippets in tickets/logs for reviewer convenience. | Spawns unnecessary extra copies of sensitive data. | Link to permissioned UI; record minimal evidence. |
| Assuming labeling already blocks exports. | Sharing systems or caches fail to sync policy. | Test enforcement end-to-end; fix mismatches. |
| Measuring precision only on alerted files. | Unknown how many sensitive files were missed. | Sample unflagged group too; measure recall and FNs. |
| Not versioning detectors and policies. | Cannot explain why old labels differ from new ones. | Store versions, rationales, and decision timestamps. |
| Reviewers can browse the entire store unrestricted. | Protection process inadvertently widens access. | Least privilege and assignment-scoped review. |
| Ignoring derived data. | Merging/aggregation can shift sensitivity levels. | Evaluate each output and aggregate impact. |
| Keeping OCR text, snippets, embeddings forever. | Expands exposure surface out of purpose. | Inventory, retention, permissions, and deletion for intermediate data. |

## 18. Practice exercise: reviewing automated labels before sharing

**Context.** An organization needs to share a project support document bundle with a partner containing:

1. An 18-page scanned PDF, OCR read 15 pages; one page holds an image of a contract.
2. An internal guidebook with example dummy phone numbers.
3. A file with deployment notes and a token string of unknown validity.
4. A customer-count table by region where one bucket has only one customer.
5. An email explaining the package, attaching the four files above.

The automated pipeline suggests (1) Internal because no personal data appeared in scanned pages, (2) Confidential for detecting phone numbers, (3) Internal, (4) Public, and (5) Internal. The project team wants to send the bundle immediately and fix labels later if the partner raises issues.

### Practical requirements

1. Identify **three cases with false-negative risk** and one likely false positive. Explain signals and missing info.
2. Sketch the workflow from scanning, classification, and review queue to sharing authorization.
3. For each file, state **review status** (no need to lock a label without sufficient data), interim protection policy, and required roles.
4. Define how to log **coverage, detector version, evidence reference, review reason, approved label** without writing raw secrets/contracts into logs.
5. Propose how to detect and handle edits to file content **after** reviewers approved a label.
6. Design five tests using synthetic documents for OCR failure, attachments, detector errors, reviewer permissions, and DLP sync.
7. Define retention/deletion rules for temporary OCR text, review outcomes, tickets, previews, exports, and backups per hypothetical system needs/obligations.

### Guiding answers

- **(1) Scanned PDF**: no basis to infer Internal from unread pages. Record incomplete coverage, apply interim protection, route for supplemental OCR/review.
- **(2) Phone number example**: likely false positive if truly a non-personal placeholder. Reviewers inspect context rather than just regex matches.
- **(3) Token**: severe false-negative risk; escalate to security personnel to verify and remediate if needed—do not send beforehand.
- **(4) Single-person bucket stats**: can infer personal data even without names. Evaluate granularity and publication terms.
- **(5) Email**: standalone email prose may be non-sensitive, yet attached bundle changes sharing scope; do not send the bundle while components remain unreviewed.

An adequate review record clearly states **asset/version, scan coverage, signals, proposed label, rationale, authorized reviewer, decision status, and enforcement outcome**. Do not force all documents into one level if that obscures differences, yet protect the entire bundle whenever any component lacks clearance to share.

## 19. Checklist for implementing automated label review

1. **Are all unstructured data sources inventoried?** Emails, files, attachments, images, scanned PDFs, previews, and copies recorded?
2. **Is scan scope explicit?** Do we know how much parsers/OCR read and what they missed?
3. **Are label-suggestion rules defined?** Do they separate signals, confidence, impact levels, and effective labels?
4. **How are uncertain cases handled?** Are incomplete, conflicting, pending_review statuses and interim protections in place?
5. **Is the approval workflow authoritative?** Who may confirm, upgrade, downgrade labels, and approve external sharing?
6. **Do reviews record minimal evidence?** Asset/version, rule/model version, outcome, rationale, timestamp, and approver?
7. **Are labels genuinely enforced?** Checked permissions, DLP, sharing links, search, previews, exports, and backups?
8. **Is data minimized inside the pipeline?** Do logs, OCR text, thumbnails, snippets, embeddings, and tickets carry proper labels/retention?
9. **Are precision, recall, and false downgrades tested?** Are unflagged groups and hard-to-extract data sampled?
10. **Is change management active?** Do file edits, policy changes, model upgrades, and new data sources re-trigger reviews?
11. **Are data maps and copies handled?** Could exports/partners/queues/tests retain misclassified copies?
12. **Are owners and review schedules assigned?** Who handles backlogs, conflicts, audits, and exceptions?

**Automated label review turns machine detections into explainable, verifiable, and enforceable classification decisions.** For unstructured data, quality depends not only on detection models, but also on **content coverage, context, reviewer permissions, version management, minimal pipeline data, and real controls across every place documents reside**. A sound workflow knows when to automate, when to hold interim protection and escalate to humans, and when to re-evaluate prior to sharing or publication.
