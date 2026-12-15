# Pattern matching in automated data classification

## 1. What is pattern matching and what problem does it solve?

**Pattern matching** is a method for identifying data segments that conform to predefined rules regarding **strings, structures, formats, keywords, or context**. In automated data classification, pattern matching results serve as **signals** indicating that an asset likely contains a category of information requiring review, such as contact details, identifiers, secrets, contract clauses, or internal information.

For example, a scanner detects the phrase **“access_token=”** followed by a character string shaped like a configuration value. This is a signal requiring inspection: the value might be a real secret, an illustrative string, or content quoted from a tutorial. **A pattern match does not prove the value is an active secret**, much less automatically determine the classification label of the entire document.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, pattern matching supports the workflow **inventory → sensitive data signal detection → impact and purpose assessment → label proposal → control assignment → lifecycle re-verification**. It is especially useful when an organization must inspect numerous files, log lines, API payloads, CSV exports, or unstructured documents that administrators cannot review manually item by item.

A well-functioning system does not merely "find strings"; it must also know **where the match occurred, which rule matched, what scope was scanned, how reliable the signal is, who may view the evidence, and what actions are permitted next**.

### Learning objectives

After this lesson, learners can:

1. Distinguish pattern matching from value validation, contextual classification, and authorization decisions.
2. Design keyword rules, regexes, format checks, and supplementary conditions to reduce false alerts.
3. Build a detection pipeline with input controls, scan coverage tracking, evidence metadata, and review workflows.
4. Understand false positives, false negatives, precision, recall, and the limitations of confidence scores.
5. Apply measures to prevent ReDoS and handle oversized documents, Unicode, logs, and copies containing sensitive data.
6. Translate signals into proposed labels and purpose-bound controls that are verifiable and traceable.

## 2. Pattern matching is not classification

Separate four layers of responsibility:

| Layer | Question answered | Example result |
| --- | --- | --- |
| **Detection** | Does any segment match a defined pattern? | A string matches a token-like pattern. |
| **Validation** | Does the string have a more valid structure under additional rules? | Length and character set satisfy a format validator. |
| **Contextual assessment** | What does the value mean in the document, and what impact would exposure cause? | The string sits in a production config file, not an illustrative tutorial. |
| **Classification & enforcement** | Which label should be assigned and what access/sharing/retention applies? | Propose a high protection label; restrict sharing and require owner review. |

A phone number pattern can match **test data**, publicly approved contact info, or personal numbers in customer records. An asset's overall label must depend on combined content, purpose, recipients, and organizational policy. You cannot conclude that every phone-number-like string is personal data of a verified individual.

Conversely, a business strategy document or sensitive note may **contain no easily detectable patterns at all**. Matching no regex is not proof that a document is safe. This is why pattern matching must be combined with asset metadata, context-based classification, and authorized review.

## 3. Common pattern types

| Type | Mechanism | Example use case | Caution points |
| --- | --- | --- | --- |
| **Exact match** | Matches a literal word or phrase. | Detecting a “CONFIDENTIAL” label in a header. | Does not understand negation context; may appear in tutorials. |
| **Keyword dictionary** | Matches words/phrases from a dictionary and variants. | “Internal”, “non-public”, “trade secret”. | Polysemy, diacritics vs. unaccented Vietnamese, multiple languages. |
| **Regular expression (regex)** | Formal pattern of characters, positions, classes, and repetitions. | “token=” fields or fixed-format codes. | False positives, false negatives, performance, and ReDoS. |
| **Format + validation** | Preliminary match followed by length, checksum, or format checks. | Certain identifier types, account numbers, or card numbers. | A valid checksum does not prove identity or ownership. |
| **Context window** | Inspects words appearing near the match. | “API key”, “production”, “example”, “redacted”. | Context may span across lines, tables, or attachments. |
| **Compound rule** | Combines multiple signals with AND/OR, proximity, and weights. | Contact number + address + transaction info. | Requires defining combination logic and conflict resolution. |
| **Location/metadata rule** | Examines source, logical path, existing labels, owner. | Files in an internal contracts repository. | Storage location does not guarantee accurate content or labels. |
| **Allowlist/exception rule** | Identifies illustrative cases or approved sources. | Synthetic datasets with fixed reference codes. | Overly broad exceptions can conceal real values. |

In practice, strong rules combine **detection + supplementary validation + context + scope limits + review decision**, rather than relying on a single regex.

### Good rules specify the unit of application

A pattern may match at **a database field, a paragraph, a PDF page, an Excel cell, an attachment, or an entire document package**. The effective label may apply at a different granularity. For example, a single line holding a secret inside a configuration file can warrant protecting the entire file, whereas a re-evaluated aggregated report may not need to inherit every label of its source data.

## 4. Designing regex: from expressions to evidence

Regex is helpful when there are **clear formal indicators**, such as an internal code formatted as “DOC-” followed by six digits, or a configuration assignment with key “access_token”. However, regex must be positioned as finding **candidates for verification**, not deciding whether data is real or fake.

### 4.1. Illustrative patterns

| Target | Illustrative regex | Meaning and limitations |
| --- | --- | --- |
| Hypothetical document ID | \bDOC-[0-9]{6}\b | Detects DOC- and six digits; does not prove the document exists. |
| Token-like assignment | (?i)\baccess[_ -]?token\s*[:=]\s*[A-Za-z0-9_-]{12,64}\b | Probes for strings with secret-like keys; may match sample code in guides. |
| Internal label | (?i)\bCONFIDENTIAL\b | Detects a protection-level keyword in Latin text; does not verify the file's label. |
| Example order ID | \bORD-[A-Z0-9]{8}\b | Matches a **hypothetical** order ID convention; must be checked against actual schemas. |

**Note:** the expressions in this table are **teaching regexes**, not standard recognizers for all personal data, secrets, or documents. Support for **\b** word boundaries and **(?i)** flags varies across regex engines, especially with Unicode; always test with the actual deployment runtime. When embedding regex inside Java/JSON/YAML strings, escaping rules also depend on the enclosing format.

### 4.2. Components to understand

- **Character class:** [A-Z], [0-9] for character sets.
- **Quantifier:** {6} for exactly six characters; {12,64} for 12 to 64 characters.
- **Anchor:** ^, $ for start/end of string or line depending on runtime mode.
- **Boundary:** \b reduces certain mid-word matches, though it does not handle all Unicode or punctuation cases.
- **Grouping:** (?:...) for non-capturing alternation groups; (...) when intentional capture is needed.
- **Alternation:** foo|bar for two alternatives.
- **Flag:** case-insensitive, multiline, Unicode-aware depending on the engine.

Avoid expanding a concise regex into dozens of nested groups just to eliminate every edge case. When logic involves multiple conditions, **separating preliminary matching from a code-based validator is usually easier to verify**.

### 4.3. Post-matching validation

For a field with a digit-verification algorithm, you can:

1. Match candidates with plausible length and characters.
2. Normalize permitted separator characters.
3. Validate structure and checksum if a real format standard genuinely applies.
4. Check context: is the field in a real record or a test document?
5. Return a **signal with rationale** to the classifier.

A valid checksum **does not verify the owner, an active account, or permitted processing**. Candidates failing checksums may still be sensitive data mistyped during entry; never assume they can be made public.

## 5. Context determines the value of a match

A rule needs more than "a token-like string exists"—it must examine **surrounding signals and data provenance**.

### 5.1. Supporting signals

For instance, a key-assignment match warrants closer attention if it appears in a config file, sits near the word “production”, or is used by a service connector. Yet these conditions **do not prove the secret is still active**. When a real secret is suspected, verify via secure workflows; never test tokens against unauthorized external services to "check" them.

### 5.2. Signals that reduce certainty

Words like “sample”, “example”, “dummy”, “redacted”, or “placeholder” may indicate illustrative data. However, a file named “test” can still hold an accidentally pasted production token. **Never use a single exception keyword to suppress all alerts.**

### 5.3. Context windows and document structure

A signal may sit at the start of a line, its context on the next line, and related data inside a table or attachment. A fixed 30-character window may be too narrow; an overly wide window creates false correlations. Choose windows based on format, extraction design, and empirical testing.

| Match | Hypothetical context | Preliminary assessment |
| --- | --- | --- |
| DOC-123456 | Format illustration in a training guide. | Pattern present, not significant sensitivity signal without other data. |
| access_token=EXAMPLETOKENONLY1234 | Documentation page annotated "dummy value". | Pattern signal present; may route to review or lower priority under sufficiently strict rules. |
| access_token=... | Config file deployed to production environment. | Must protect and inspect secret via authorized process. |
| Name + contact number + address | Customer delivery table in an export file. | Assess combined identifiers, purpose, and exposure scope. |

**Do not expose raw sensitive matches in broad display outputs** merely to explain why a detector fired; storing signal type, location, or an evidence reference suffices in many cases.

## 6. Normalizing data before matching: benefits and risks

Real-world content may contain **Unicode, accented Vietnamese, mixed casing, non-standard whitespace, separators, OCR output, and visually similar homoglyphs**.

### 6.1. Steps that may be needed

- **Determine encoding:** decode properly and log errors when unreadable. Never treat unreadable files as non-sensitive.
- **Segment content:** prose, tables, PDF pages, OCR-extracted images, headers, and attachments.
- **Normalize newlines and whitespace** provided meaning and reference positions are not lost.
- **Case folding/Unicode normalization** for appropriate rules, tested against character transformations.
- **Handle separator formatting** (spaces, hyphens) where data-type standards permit.
- **Preserve source/location info:** so findings trace back to the exact page, cell, or paragraph.

### 6.2. Do not normalize blindly

Normalization can collapse two distinct strings into the same form; for tokens, secrets, or case-sensitive codes, lowercasing can destroy the value. Stripping all punctuation can also turn invalid strings into apparently valid patterns.

**Good design:** apply signal-specific normalizers. Keep original content in a protected store; the detection layer can operate on temporary transformed views, with strict control over access, lifetime, and errors. Never log both raw and normalized data.

### 6.3. Distinguishing no-match from unscanned

| Status | Meaning |
| --- | --- |
| **SCAN_COMPLETE_NO_MATCH** | Supported-scope content was fully scanned with no matches under the current ruleset. |
| **MATCH_FOUND** | One or more pattern signals were found. |
| **PARTIAL_SCAN** | Only part of the asset was scanned, e.g., some pages/attachments. |
| **UNSUPPORTED_FORMAT** | Tool could not extract the file type. |
| **SCAN_FAILED** | Read error, timeout, quota exceeded, or parser failure. |

Even **SCAN_COMPLETE_NO_MATCH** does not mean the data is proven safe: rulesets have limits and do not cover all sensitive information. For PARTIAL_SCAN, UNSUPPORTED_FORMAT, or SCAN_FAILED, interim protection and policy-defined handling of coverage gaps are required.

## 7. Pattern matching pipeline in automated classification

~~~mermaid
flowchart TD
    A["New asset or changed version"] --> B["Inventory, owner, purpose, source"]
    B --> C["Controlled format / text / OCR extraction"]
    C --> D{"Full scope extracted?"}
    D -- "No" --> E["Record scan status and apply interim protection"]
    D -- "Yes" --> F["Signal-specific normalization"]
    F --> G["Match regex / dictionary / metadata"]
    G --> H["Validator + context + exceptions"]
    H --> I["Signals, reason codes, coverage, rule version"]
    E --> J["Impact-based review queue"]
    I --> K{"Eligible for auto-decision?"}
    K -- "No / conflict" --> J
    K -- "Yes per policy" --> L["Proposed/confirmed label by authority"]
    J --> M["Authorized reviewer evaluates"]
    M --> L
    L --> N["Enforce access, DLP, sharing, retention"]
    N --> O["Verify enforcement + audit"]
    O --> P{"Content, rules, or purpose changed?"}
    P -- "Yes" --> B
    P -- "No" --> Q["Periodic review"]
~~~

### Inputs and outputs require a clear contract

**Inputs:** asset ID, version, source, format type, scan purpose, access policy, and the content subset permitted for analysis.

**Outputs:** scan status, rule ID/version, signal type, safe match location, bounded match count, validation status, properly scoped confidence level, and review reason list. Returning every matched string verbatim is not required.

**Enforcement:** target systems must still enforce access rights, field/record limits, sharing conditions, retention, and copy-protection policies. A label stored in a catalog while export permissions remain unchanged **is not an effective control**.

## 8. Java example: preliminary detector that avoids logging sensitive values

The following Java example detects **token-like key-assignment phrases** in short text. This is strictly a teaching detector: it does not verify real secrets, scan binary documents, or replace secret management tools.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class ExamplePatternDetector {
    private static final int MAX_SCAN_CHARS = 100_000;
    private static final int MAX_SIGNALS = 100;

    private static final Pattern TOKEN_ASSIGNMENT = Pattern.compile(
        "(?i)\\b(?:api[_ -]?key|access[_ -]?token)\\s*[:=]\\s*" +
        "([A-Za-z0-9_-]{12,64})\\b"
    );

    public record Signal(String type, int start, int end, String reasonCode) {}

    public static List<Signal> detect(String text) {
        if (text == null) {
            throw new IllegalArgumentException("text is required");
        }
        if (text.length() > MAX_SCAN_CHARS) {
            // Do not silently truncate and report SCAN_COMPLETE.
            throw new IllegalArgumentException("scan exceeds approved limit");
        }

        List<Signal> signals = new ArrayList<>();
        Matcher matcher = TOKEN_ASSIGNMENT.matcher(text);
        while (matcher.find() && signals.size() < MAX_SIGNALS) {
            // Store only position and signal type; DO NOT store matcher.group(1).
            signals.add(new Signal(
                "POSSIBLE_SECRET_ASSIGNMENT",
                matcher.start(),
                matcher.end(),
                "token_like_assignment"
            ));
        }
        return List.copyOf(signals);
    }
}
~~~

### Reading the example properly

- Java regex strings require **double backslashes in string literals** so the regex engine receives \b and \s. The example uses a non-capturing group for the key name and a capturing group for the candidate, yet **does not return the captured value**.
- **MAX_SCAN_CHARS** prevents unbounded input from entering a single scan step directly. Production systems must handle large files per policy, e.g., chunking/streaming or queuing; partial scans must report PARTIAL_SCAN.
- **MAX_SIGNALS** caps output volume; if further matches exist beyond the cap, the orchestration layer must report a **truncated result** status. The snippet above illustrates only the detector and **does not yet emit coverage status**.
- **start/end** indices are UTF-16 code units in a Java String, not raw byte offsets in the original file. When scanning after OCR/normalization, positions must be mapped appropriately for reviewers.
- Lengths, key names, and character sets are illustrative only; real secrets may follow other structures or contain characters outside the pattern.
- Never use this method to validate token existence or liveness. Suspected secret exposure must go through authorized security procedures.

### Testing example with synthetic data

~~~text
Input 1: "access_token=EXAMPLETOKENONLY1234"
  => 1 POSSIBLE_SECRET_ASSIGNMENT (signal only, real secret not confirmed)

Input 2: "This guide document contains no access configuration."
  => 0 matches under this rule

Input 3: Unextractable scanned PDF
  => UNSUPPORTED_FORMAT or SCAN_FAILED, never "non-sensitive"
~~~

Do not feed dummy values from examples into a production system and treat them as secrets needing revocation; the goal is to illustrate **signal structure and evidence handling**.

## 9. Multi-pattern combination rules and label precedence

Multiple matches in a document do not justify summing arbitrary scores. A **rule registry** should govern conditions, scopes, and outcomes.

### 9.1. Three combination modes

**OR:** any single high-impact signal appearing is enough to require review. For example, potential exposure of a privileged secret or a file containing indicators of special private information.

**AND:** related signals must co-occur to propose an asset type. For instance, "customer reference ID" + "contact info" in the same table/paragraph helps identify a profile dataset, provided context and scope are checked.

**Proximity/context:** signals must appear near one another within a calibrated window, or within the same cell/record/attachment. This avoids correlating a keyword in the introduction with an unrelated value in an appendix dozens of pages away.

### 9.2. Policy-as-data template

~~~yaml
# Illustrative rule: requires calibration and approval before deployment.
rule_id: possible_token_assignment_v1
description: "Detect assignment-like strings that might contain a secret"
rule_version: 1
detector_type: regex_plus_context
applies_to:
  content_types:
    - text/plain
    - application/x-yaml
    - text/markdown
  source_scope: approved_repositories_only
preprocessing:
  preserve_case_of_candidate: true
  normalize_whitespace_only_where_appropriate: true
pattern_ref: approved_token_assignment_pattern
validators:
  - bounded_candidate_length
  - context_and_placeholder_review
signals:
  on_match: possible_secret_assignment
  on_scan_failure: incomplete_coverage
label_handling:
  on_match: request_security_review
  do_not_auto_downgrade: true
  interim_protection_ref: pending_secret_review_policy
evidence:
  allowed_fields:
    - asset_ref
    - asset_version
    - detector_version
    - rule_id
    - match_location_ref
    - reason_code
  excluded_fields:
    - raw_candidate_value
    - full_request_body
review_triggers:
  - new_asset_version
  - rule_update
  - new_external_recipient
~~~

This YAML file is a **policy specification**, not a format automatically executed by a specific platform. Production implementation requires translating rules into detectors, validating configuration, reviewing changes, and verifying enforcement.

### Inheritance and exception rules

A file previously labeled Confidential is vital information. If a new detector finds no match, **do not auto-downgrade**: sensitive content may not fit the pattern, parts of the file may be unscanned, or policy/purpose may require higher protection. Downgrading or publishing must go through an authorized workflow.

Exceptions for sample files should have **narrow, explicit scope** (ID, version, source, expiration) rather than a blanket exception for the keyword “test” everywhere. When a file changes or moves to another environment, the exception may no longer hold.

## 10. Accuracy: false positives, false negatives, and measurement

When pattern matching generates signals for a sensitive data category, results must be evaluated on a **clearly labeled reference dataset**, including hard cases and non-matching data.

| Outcome | Document truly has signal needing protection | Document has no signal per criteria |
| --- | --- | --- |
| **Detector reports match** | True positive (TP) | False positive (FP) |
| **Detector reports no match** | False negative (FN) | True negative (TN) |

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
FNR       = FN / (FN + TP)
~~~

For multi-label problems, **positive** must be clearly defined (e.g., "potentially contains a secret" vs. "requires Confidential or higher"). Do not apply binary formulas without explanation across a Public/Internal/Confidential/Restricted scale.

### Example on a test set

Suppose 200 synthetic documents were evaluated by reviewers, of which 40 truly contain sensitive signals per test criteria. The detector returns:

| | Has true signal | No true signal |
| --- | ---: | ---: |
| **Match** | TP = 36 | FP = 9 |
| **No match** | FN = 4 | TN = 151 |

This yields **precision = 36/45 = 80%**, **recall = 36/40 = 90%**, **FPR = 9/160 ≈ 5.6%**. Despite 90% recall, **four sensitive documents were still missed**. If those hold production secrets or high-impact data, consequences can be severe. Thus, the **severity of FNs and FPs** must be assessed, not just average rates.

### Coverage must be measured separately

If the system scans only 70% of a document's pages, precision/recall on the scanned portion does not reflect the whole file. Track **scan coverage** by file, page, attachment, and source. You must also test "hard" data: scanned images, unaccented Vietnamese, homoglyphs, compressed/embedded files, or truncated content.

You cannot measure recall by reviewing only flagged files. You must **sample unflagged items as well**, using independent reference labels, to uncover false negatives.

## 11. Performance and safety of regex on untrusted data

Detectors often process user-submitted text or externally supplied content. Poorly written regexes can cause **ReDoS (Regular Expression Denial of Service)**: matching time explodes on pathological strings, exhausting resources.

### 11.1. Risk sources

- Nested quantifiers with ambiguous search branches, such as the classic **(a+)+** failing near the end of a string.
- Overlapping multi-branch alternations; expressions using multiple “.*” wildcards over long text.
- Large files or continuous streams lacking caps on character count, match count, time, and concurrent scans.
- Multiple regexes running sequentially over tens of MBs of OCR text without resource controls.
- Patterns edited directly via a UI or by untrusted users without review.

### 11.2. Design mitigations

1. **Prefer linear, simple, length-bounded regexes**, minimizing ambiguous constructs.
2. **Bound input size and result counts**, explicitly reporting PARTIAL_SCAN/TRUNCATED upon cutoff.
3. **Enforce processing budgets and cancellation**, isolating heavy scan jobs from critical API serving paths; do not confuse an outer timeout with instant regex engine self-cancellation.
4. **Test patterns against long strings and adversarial inputs** in a controlled test environment.
5. **Disallow arbitrary pattern configuration by unauthorized users**; review rule versions before rollout.
6. **Monitor scan duration, errors, queue depth, and unprocessed documents**.
7. **Use appropriate regex engines or algorithms** when complexity guarantees are needed for a defined pattern set.

Never mitigate performance risk by **silently truncating content** while reporting "full scan complete." Any interruption must update result status, sharing conditions, and processing queues per policy.

## 12. From match to label: impact- and purpose-based policy

Suppose an organization uses an illustrative **Public → Internal → Confidential → Restricted** label scale. Pattern matching can propose signals for identifiers, internal data, or secrets; **there is no universal one-to-one mapping** from signal to label.

| Scenario | What does the detector report? | Assessment and action steps |
| --- | --- | --- |
| Document titled "Internal", ordinary work guidelines. | Internal-level keyword. | Confirm content and publication status; may suggest Internal. |
| CSV with names, contacts, addresses, and transactions of many individuals. | Multiple identifier signals + customer data context. | Assess aggregate impact, purpose, permissions, and appropriate high protection label. |
| Config file potentially holding an active secret. | Token-like assignment + source context. | Apply interim protection, route for secret inspection, do not publish or downgrade. |
| Aggregated report with large groups approved for release. | No direct identifiers. | Re-evaluate inference risk and publication policy; do not assume Public. |
| Scanned PDF with unreadable final pages. | No match in successfully scanned portion. | PARTIAL_SCAN, handle coverage gap; do not infer a low label. |

**Classification is a governance step; authorization is an enforcement step.** Once a label is approved, the system must still control who can view, for what purpose, to which recipients data may be shared, and how long it is retained. Labels do not replace assessments of personal data processing conditions or contractual obligations.

## 13. Data map and protecting data inside the matching pipeline itself

~~~mermaid
flowchart LR
    S["Sources: DB, file, email, API"] --> I["Inventory + permission check"]
    I --> P["Parser / extractor / OCR"]
    P --> N["Bounded normalizer"]
    N --> M["Matcher + validator"]
    M --> D["Signals, version, coverage"]
    D --> R["Review / label policy"]
    R --> E["Source/destination enforcement"]
    P -. "Necessary metadata only" .-> L[("Pipeline logs")]
    D -. "Minimal evidence" .-> A[("Audit store")]
    P -. "Scheduled temp text" .-> T[("Controlled cache")]
    E --> X["Export / sharing / retention"]
~~~

A classification pipeline can generate **OCR text, thumbnails, snippets, caches, message queues, dead-letter queues, embeddings, and logs**. If these contain original data or allow content reconstruction, they must be added to the inventory/data map with governed access, labels, and retention. **Do not protect only the original file while letting the scanning pipeline create a new sensitive data store.**

### 13.1. Scope and processing basis

Before scanning, define the purpose and permissions of the classification system. A scanner may need to read sensitive data to perform its approved task, yet **that grants no authority to copy all data to external providers or repurpose it**.

### 13.2. Evidence minimization

Results should record **asset_ref, version, rule_id/version, signal type, location_ref, count, reason_code, scan status, timestamp, and review decision reference**. Keep snippets only when clear technical/business grounds exist; snippets require dedicated permissions and retention schedules. Avoid logging matcher.group() or full request bodies.

### 13.3. Logs, tests, and backups

Matched data can leak into error messages, traces, retry queues, or backups. Test with synthetic data; logs should use error codes and reference IDs. For backups, define retention schedules, restore permissions, and handling of expired data after restoration.

## 14. Operating a rule registry and change management

Pattern matching tends to grow in rule count over time. Without governance, organizations struggle to know **which rule triggered an alert**, when a detector changed, who approved it, and whether rules cancel one another out.

### Minimum rule metadata

| Attribute | Meaning |
| --- | --- |
| **rule_id, version** | Identifier and version, enabling decision reproducibility. |
| **owner** | Team accountable for rule purpose and quality. |
| **data_category** | Type of data/signal targeted by the rule. |
| **source/content_type** | Supported formats and source scope. |
| **pattern_ref** | Reference to the approved expression. |
| **preprocessing** | Normalization rules and extraction limits. |
| **validators/exception_scope** | Checks and narrowly scoped exceptions. |
| **signal & proposed_action** | Signal type and review/enforcement policy. |
| **evaluation_result** | Precision/recall/FN on test corpus and evaluation date. |
| **review_triggers** | Events requiring rule re-evaluation. |

### Change lifecycle

1. Owner proposes a new rule and describes the scenario to detect.
2. Security/privacy or authorized team reviews impact and permitted data processing.
3. Create a reference-labeled test set using synthetic or authorized data.
4. Test accuracy, failure modes, and performance on long inputs/diverse formats.
5. Configure threshold policies, uncertainty states, and review conditions.
6. Deploy with versioning, change records, and rollback capability.
7. Monitor false positives/negatives, performance, coverage, and enforcement effectiveness.
8. Re-evaluate when formats, regulations, data categories, languages, environments, or needs change.

**Never roll out a new rule to mass-publish previously highly protected files.** When engines or policies change, outputs may shift, yet permissions must only change via approved workflows.

## 15. End-to-end example: detecting sensitive data in a delivery document store

### Context

An operations unit manages a document repository containing these assets:

| Asset | Content | Preliminary assessment |
| --- | --- | --- |
| **A – Delivery guide** | Procedures, dummy order ID examples, and "CONFIDENTIAL" in an explanation. | Keyword may trigger a high-label false positive. |
| **B – Delivery CSV** | Order ID, name, phone, address, delivery time. | Combination of info can identify many individuals; impact assessment needed. |
| **C – Config file** | Unverified access_token-like string of unknown liveness. | Potential secret signal, needs routing to authorized handler. |
| **D – Scanned PDF** | 10 pages, extractor reads 7, contains receipt photos. | No match across 7 pages says nothing about the remaining 3 pages. |
| **E – Regional report** | On-time delivery metrics by region, including one small group. | No direct identifiers, yet small-group inference is possible. |

### Decision workflow

**A:** do not use "CONFIDENTIAL" in body text as sole proof that the file itself belongs to Confidential; inspect whether it is a guide, its audience scope, and publication decision.

**B:** detectors may flag contact numbers/addresses; the classifier must consider **intended purpose, record volume, linkability, and authorized recipients**. If only statistics are needed, minimize data before moving to the analytics store.

**C:** restrict sharing per policy and alert security staff to verify safely. Do not record raw token-like values in tickets or logs. If real secret exposure is confirmed, execute revocation/rotation procedures and inspect related copies.

**D:** mark PARTIAL_SCAN, run supplementary OCR/scanning or authorized review; prohibit downgrading due to absence of matches.

**E:** route to review for **granularity, small groups, external data linkage, and export permissions**. Having no phone-number matches is insufficient to conclude the report can be made public.

### Expected output from scanner

~~~yaml
asset_ref: delivery-document-sample-01
asset_version: 3
scanner_version: "1.0"
scan_status: partial_scan
coverage:
  pages_total: 10
  pages_scanned: 7
signals:
  - rule_id: possible_contact_pattern_v2
    signal_type: possible_contact_information
    location_ref: page-3
    count_limited: 2
  - rule_id: token_assignment_pattern_v1
    signal_type: possible_secret_assignment
    location_ref: page-6
    count_limited: 1
classification_proposal: requires_review
effective_protection: pending_review_policy
reason_codes:
  - incomplete_scan
  - possible_sensitive_signals
evidence:
  raw_matched_values_stored: false
  full_document_copied_to_audit: false
~~~

**This is synthetic data illustrating the schema**; it does not imply assets A–E are a single file or that the metrics represent a real scan. In implementation, audit records must reference the exact asset/version and reflect actually processed data.

## 16. Testing pattern matching before deployment

| Test case | Synthetic data or scenario | Expectation |
| --- | --- | --- |
| **Basic positive** | Dummy config string matching pattern. | Fires signal for correct rule, logs no raw value. |
| **False positive** | Guide document with keywords or dummy token. | Signal recorded, yet review/context does not auto-conclude real secret. |
| **False negative** | Sensitive data formatted in a way current regex misses. | Test suite reveals gap; logged to rule backlog. |
| **Unicode/Vietnamese** | Text with diacritics, without diacritics, combining characters. | Normalizer and boundaries behave per each rule's spec. |
| **Incomplete OCR** | Scanned PDF with blurry or unreadable pages. | Reports PARTIAL_SCAN, never SCAN_COMPLETE_NO_MATCH. |
| **Oversized file** | Input exceeding limit. | Bounded scan; status/re-processing routing recorded. |
| **Pathological regex** | Long, near-matching string failing at the end. | Verified time/resource caps, does not stall API path. |
| **Multiple matches** | Many matching dummy strings in one file. | Count cap and explicit truncated-result status. |
| **Overbroad exception** | File named "test" containing synthetic severe signal. | Not skipped merely because of "test" name or keyword. |
| **Version change** | Approved file receives newly added content. | Triggers re-scan/re-review; does not rely on stale decision. |
| **Data protection** | Synthetic sensitive-looking string in source. | Does not leak into logs/traces/tickets or unauthorized exports. |
| **Enforcement** | High label proposed while storage still has a public link. | Mismatch alert raised and permissions remediated before completion. |
| **Reviewer permissions** | Account outside review group accesses evidence. | Denied, no exposure of snippets or original content. |
| **Backup/test/retention** | Expired or restored synthetic OCR text. | Appropriate lifecycle/permission limits, post-restore reconciliation. |

### Acceptance criteria should be separated

**Detection correctness:** accurate rules, accurate scope, handling of special strings, and bounded match counting.

**Coverage correctness:** distinguishing complete scans, missing pages, unsupported formats, errors, or truncation.

**Security of pipeline:** no secrets/raw data in logs; bounded scanner/reviewer/exporter permissions; controls for untrusted documents.

**Policy correctness:** appropriate signals routed to review/label proposals without auto-downgrading protection; owner and version evidence retained.

**Operational correctness:** latency, retry, deduplication, timeout, backlog handling, and updates when documents/rules change.

## 17. Common mistakes and fixes

| Mistake | Why it is wrong | Improvement |
| --- | --- | --- |
| Regex match equals real personal data/secret. | Regex only identifies shape. | Validators, context, review, and impact assessment. |
| No match means the file is Public. | Patterns do not cover all sensitive content. | Separate no-match from classification decision; consult policy/owner. |
| OCR failed yet reported clean. | No evidence for unscanned portions. | Report coverage and incomplete status. |
| Writing one regex for all formats. | Engines, file structures, Unicode, and encodings differ. | Split rules by data type and test per format. |
| Auto-downgrading based on a new detector. | Risk of exposing data due to false negatives or rule edits. | Require downgrade approval, maintain interim protection. |
| Using the word "example" as a global allowlist. | Real secrets may reside in test/example files. | Asset/version/scope-bounded exceptions with review and expiry. |
| Logging full matches for debugging. | Creates a secondary sensitive data store. | Log only signal type, location, reason, and authorized reference. |
| Uncontrolled input regexes. | Risks long processing times and ReDoS. | Restrict rule sources, resources, safe patterns, and testing. |
| Optimizing only precision. | Risks missing many sensitive assets. | Measure recall, FN, coverage, and error impact. |
| Optimizing only recall. | Flood of alerts, reviewer fatigue. | Measure FP, precision, context, and risk-based routing. |
| Equating labels with access rights. | Labeling does not automatically block links or exports. | Test enforcement across storage, APIs, DLP, and sharing. |
| Failing to govern scanner logs/caches/backups. | Sensitive data gets replicated inside the pipeline. | Inventory, access control, retention, deletion, and copy audits. |
| Ignoring document version changes. | Old labels do not reflect new content. | Trigger rescan/review on content version and rule version changes. |

## 18. Practical exercise: designing a detector for a document repository

**Context.** An operations team manages a repository containing Markdown guides, delivery CSVs, scanned PDFs, config files, and summary reports. They want to introduce a pattern scanner to **propose labels, detect secrets, and reduce the risk of over-purpose data sharing**.

The team's preliminary rule is: "If a file contains a phone-number-like string or the word CONFIDENTIAL, mark it Confidential; if nothing matches, mark Public. Run regex on up to the first 10,000 characters and log every full match for verification."

### Requirements

1. Identify **at least six unsafe or inaccurate flaws** in the initial design, including incomplete scans, synthetic data, and logging.
2. Propose **two pattern-matching rules**: one for an internal reference code following a hypothetical format, and one for a secret-like string. Describe scope, validators, supporting sources, and review conditions; covering every format in existence is unnecessary.
3. Design a minimal signal schema containing rule ID/version, signal type, location, coverage, and status, **without containing raw secrets**.
4. Draw a data map from source files through parser/OCR, matcher, review queue, labels, DLP, logs, backups, and retention jobs.
5. Create a test suite **covering true matches, false matches, missed cases, Unicode, incomplete scanned PDFs, and long inputs causing slowdowns**.
6. Propose criteria for when a document may be auto-labeled under policy, when review is mandatory, and when downgrades are blocked.
7. Calculate precision/recall from the 200-document table in Section 10, then explain why 80% precision or 90% recall is insufficient to auto-publish files.
8. Outline a procedure when a potentially real secret is detected in a file already shared with a third party; distinguish investigation, revocation, label updates, and copy handling.

### Reference analysis guide

The **"no match = Public"** rule misses all non-patterned sensitive information and unscanned data. Truncating at the first 10,000 characters while reporting "full scan complete" is wrong. Logging every full match can leak data. "CONFIDENTIAL" inside a guide may simply be an example, while an actually sensitive document might omit the word. Fields like addresses and transaction history can create high impact when combined even if individual regexes fail to detect them fully.

A sound workflow separates **match, validation, context, and owner review**, using a PARTIAL_SCAN state and interim protection. Never use a matcher to self-verify active secrets; escalate to authorized personnel for assessment and revocation/rotation if needed. Review and enforcement must cover **the entire file, copies, recipients, and ongoing sharing channels**.

From the Section 10 table, precision is **36/(36+9) = 80%**, and recall is **36/(36+4) = 90%**. Although many alerts are accurate, four missed sensitive documents can still cause major consequences; document type and impact level must be weighed, not just a single ratio.

## 19. Pattern matching design checklist

1. **Is the detector's purpose clear?** Which data category is being sought, and for which use case and decision?
2. **Are scan units and source scope clear?** Columns, records, files, pages, attachments, images/OCR, logs, or derived data?
3. **Do rules have versions and owners?** Are regexes, validators, normalizers, and applicable contexts known?
4. **Are performance bounds enforced?** Checked for ReDoS, large inputs, timeouts, match caps, and truncation statuses?
5. **Is coverage recorded truthfully?** No confusion between no-match and unscanned, failed scan, or unsupported format?
6. **Are false positives/false negatives evaluated?** Is there a representative reference set, including unflagged documents?
7. **Are signals separated from labels?** No automatic upgrades/downgrades purely from matches without context and policy?
8. **Are review thresholds impact-based?** Are suspected secrets, conflicting outcomes, downgrades, or external shares handled separately?
9. **Is evidence minimized?** Are raw matches, tokens, request bodies, and sensitive snippets kept out of logs/tickets?
10. **Are scanner and reviewer permissions least-privilege?** Is access to source assets, evidence, and exports controlled?
11. **Are labels enforced?** Do DLP, APIs, sharing links, search, backups, and exports obey decisions?
12. **Are pipeline copies governed?** Do OCR text, caches, queues, indexes, staging/test, and backups have retention and deletion?
13. **Are re-scan triggers configured?** Triggered when content, rules, parsers, languages, recipients, or purposes change?
14. **Are decisions explainable?** Are asset/version, rule/version, reason codes, review status, and inspection evidence traceable?

**Pattern matching is a structured detection tool, not a certification that data is accurately classified or safe to publish.** Its true value lies in **well-defined and tested patterns, evaluated context, transparent coverage, bounded access, and linkage to labels, purpose, minimization, and controls at every processing point**. By managing both errors and scanner-generated data, organizations can scale automated classification without turning the pipeline itself into a concentration and leak point for sensitive information.
