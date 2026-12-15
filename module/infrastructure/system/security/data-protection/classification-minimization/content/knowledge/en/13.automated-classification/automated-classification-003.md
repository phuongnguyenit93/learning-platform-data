# Regex detection — Detecting sensitive data with regular expressions

## 1. What is regex detection and what role does it play in automated classification?

**Regex detection** is a technique that uses **regular expressions** to find character sequences matching a defined pattern within text or data fields. In data classification and minimization, regex is typically the **candidate detection** step for information types such as email addresses, phone numbers, identifiers, payment card numbers, access-key-like values, or internal structural patterns.

For example, a support message might contain:

~~~text
Customer: "Please check order ORD-1042; contact email is demo@example.invalid."
System: "I will check the order status within your authorized scope."
~~~

A regex pattern can recognize a string having the **form of an email address**. However, it **does not prove** whether the email is real, whom it belongs to, whether processing is permitted, or what label the entire conversation requires. The address `demo@example.invalid` is merely a synthetic example, not real contact data.

Regex detection is normally **one layer** in an **automated data classification** system:

- **Detection:** find strings with a matching syntactic form.
- **Validation:** additionally check length, prefixes, checksums, context, or business format rules.
- **Classification:** assign data category, sensitivity level, and confidence to a span, field, message, or dataset.
- **Policy decision:** combine labels with purpose, subject, recipient, and permissions to decide whether data may be read, stored, shared, masked, or deleted.
- **Enforcement:** enforce restrictions across APIs, databases, ETL, DLP, logs, or file stores.

Thus, "regex matched" **does not mean** "confirmed PII," and "no match" **does not mean** "data is safe to make public."

### Learning objectives

After this lesson, learners can:

1. Explain the strengths and limitations of regex in automated sensitive data detection.
2. Construct structured candidate detection patterns using groups, boundaries, and appropriate flags.
3. Combine regex with contextual checks, validators, and classification policies to reduce **false positives/false negatives**.
4. Design pipelines that do not leak sensitive values in scan results or logs.
5. Assess performance, **Regular Expression Denial of Service (ReDoS)** risk, and deliberately obfuscated inputs.
6. Detect data across logs, chat, extracted PDF/text, ETL, and copies while respecting purpose and permission scopes.
7. Build test suites, quality metrics, review workflows, and rule version management.

## 2. Which data types suit regex?

Regex excels when data has a **relatively stable character structure**. It is weaker when understanding business semantics or textual context is required.

| Information type | What can regex detect? | Limitations to keep in mind |
|---|---|---|
| Email | `local-part@domain` form with simple rules | Does not verify account existence or ownership; real email syntax is more complex |
| Phone number | Common lengths, leading prefixes, digit groupings | Varies by country, format, carrier prefix, and era; does not prove number is active |
| Identifier | Alphanumeric strings following a specific pattern | Easily confused with order IDs, batch IDs, employee IDs, or random numbers |
| Payment card number | Digit sequences of plausible lengths | Must add checksum/context checks; avoid storing raw values |
| Order ID | Prefix and length per business convention | IDs can link to personal data via other systems |
| API key/secret | Variable assignment forms, known prefixes, or token structures | Not all secrets have fixed formats; many valid random strings are not secrets |
| Date/time | ISO formats or internal conventions | Does not distinguish date of birth, order date, or public date |
| IP address | Candidate IPv4/IPv6 forms | Simple regex cannot validate values or determine sensitivity level |
| Bank code/IBAN | Structure and length per system | Requires country/rule-specific validators, not regex alone |
| Contract terms or personal status | Certain related keywords | Cannot reliably grasp meaning from surface text forms alone |

Regex can also act as a **preprocessing filter** for costlier methods: rapidly scanning fields or segments likely to contain target formats before forwarding them to validators or contextual analyzers. However, for data lacking clear formal indicators, scanning only regex-selected segments will miss everything else.

## 3. Regex components to master

The examples below use common Python `re` syntax and compatible engines; **each engine differs in lookbehind, Unicode, flags, timeouts, and feature support**. Always verify compatibility with the target production engine before deployment.

| Component | Meaning | Example |
|---|---|---|
| `\d` | Digit character as defined by the engine | `\d{4}` |
| `[0-9]` | ASCII digits 0 through 9 | `[0-9]{4}` |
| `[A-Za-z]` | ASCII Latin letters | `[A-Za-z]{2,}` |
| `\s` | Whitespace per engine definition | `\s*` |
| `?`, `*`, `+` | Optional, zero or more, one or more | `[0-9]+` |
| `{m,n}` | Repetition count within range | `[0-9]{9,12}` |
| `(?:...)` | Non-capturing group | `(?:\+84|0)` |
| `|` | Alternation between branches | `(?:email|e-mail)` |
| `^`, `$` | Start/end of line or string depending on flags | `^ORD-[0-9]+$` |
| `(?<!...)` | Negative lookbehind when supported by engine | Must not immediately follow a character in the specified group |
| `(?!...)` | Negative lookahead | Not followed by a prohibited pattern |
| `\b` | Word boundary per engine definition | May behave unexpectedly with Unicode or punctuation |

### 3.1. Distinguishing text search from full-value validation

Suppose you want to detect order IDs formatted as `ORD-1042`:

~~~regex
ORD-[0-9]{4,8}
~~~

Within a paragraph, `search` finds candidates. However, to verify that an **entire field** contains only an order ID, use the equivalent of `fullmatch` or anchor the full string properly:

~~~python
import re

ORDER_ID = re.compile(r"ORD-[0-9]{4,8}")

assert ORDER_ID.fullmatch("ORD-1042") is not None
assert ORDER_ID.fullmatch("ghi chú ORD-1042") is None
~~~

Using `search` with a loose pattern on long strings may yield accidental substring matches. Using `fullmatch` on an entire chat message will miss information embedded mid-sentence. Distinguish **single-field validation use cases** from **unstructured text scanning use cases**.

### 3.2. Boundaries and character selection

In Python, `\d` can match Unicode digits beyond `0–9`. If a format only permits ASCII digits, `[0-9]` expresses the requirement more precisely. Similarly, `\b` relies on the engine's word-character definition; hyphens, plus signs, and Unicode letters can alter boundaries unexpectedly.

For phone numbers containing `+84`, test the plus sign, adjacent digits, and tokenization rules explicitly. Never assume placing `\b` on both ends handles all international numbers accurately.

## 4. Illustrative candidate patterns

The following patterns are **for technical illustration only** and do not cover all regions, providers, or format versions. Do not deploy to production without appropriate tests and validators.

### 4.1. Email

A simple pattern for common email addresses:

~~~regex
(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w.-])
~~~

This pattern helps detect email-like strings in text, yet can **miss valid special addresses** and **accept invalid strings** (e.g., misplaced dots). When verifying an email as contact data, use an appropriate parser/validator and verification workflow. Regex also cannot tell whether an address is public or private data requiring protection.

### 4.2. Normalized Vietnamese mobile numbers

After normalizing formatting, a basic candidate pattern for Vietnamese mobile numbers starting with `0` or country code `+84` and a common leading digit:

~~~regex
(?<![0-9+])(?:\+84|0)[35789][0-9]{8}(?![0-9])
~~~

Synthetic candidate examples: `0300000000` and `+84300000000`. This pattern does not support spaces/hyphens and **does not cover all phone number types, prefixes, allocation policies, or future changes**. Specifically, a valid leading digit does not guarantee the remaining number is allocated.

Prudent implementation approach:

1. Detect spans suspected to be contact numbers.
2. Normalize separator characters **within the identified candidate span**.
3. Validate numbers using a dedicated library and appropriate region settings if required by business logic.
4. Combine context such as "contact number", "call back", or field `contact_phone`.
5. Label under contact-information protection policy; do not store raw numbers in detector logs.

Do not strip all punctuation and whitespace across **an entire chat** to hunt for numbers, as doing so can accidentally merge unrelated digit sequences.

### 4.3. Long digit sequences and identifiers

A candidate detector might search for 12 consecutive digits:

~~~regex
(?<![0-9])[0-9]{12}(?![0-9])
~~~

However, **never automatically declare it to be a national ID number**. Twelve digits could also be a transaction number, tracking code, random number segment, or test string. Context is required—such as field names, document headings, nearby keywords, validity rules, and source verification.

### 4.4. Payment card numbers

Digit sequences within lengths typical of payment cards can be candidates. The workflow must:

- Identify card-like spans and strip permitted separators.
- Check length and structure against business/issuer rules if needed.
- Use the **Luhn checksum** as a supplementary signal where appropriate.
- Combine transaction context or field names.
- If real card data is present, **never log it, store it in test fixtures, or send it to unapproved systems**.

Passing Luhn **does not prove** a number is a real or active payment card. Nor do all financial codes use Luhn.

### 4.5. Secrets and authentication credentials

Assignment structures can be detected:

~~~regex
(?i)(?:api[_-]?key|access[_-]?token|secret)\s*[:=]\s*["']?[A-Za-z0-9_-]{16,}
~~~

This pattern illustrates **variable-name context + sufficiently long value**. It misses many secret styles, can confuse test strings with real credentials, and depending on the engine/configuration may need additional rules to prevent overly long matches. For providers with defined token formats, dedicated detectors based on **verified patterns** can be built and updated when formats evolve.

When a real secret exposure is suspected:

- Do not display or write the matched value into error-tracking systems.
- Flag for handling via security procedures and reduce the number of people authorized to view the value.
- Evaluate secret revocation/rotation based on assessment, rather than merely relabeling the file.
- Do not send the secret to external models or inspection services without approval.

## 5. Pipeline: detection → validation → classification → control

Regex delivers the most value when placed properly within a data system. A sound pipeline:

~~~mermaid
flowchart TD
    A["Data sources<br/>API, DB, chat, file, log"] --> B["Identify owner, purpose,<br/>and permitted scan scope"]
    B --> C["Controlled preprocessing<br/>extract text and preserve offsets"]
    C --> D["Regex detectors<br/>find candidates"]
    D --> E["Validators + business context<br/>reduce false results"]
    E --> F{"Sufficient evidence<br/>to classify?"}
    F -->|"Insufficient"| G["needs_review<br/>cautious protection"]
    F -->|"Sufficient"| H["Data category + sensitivity level<br/>confidence + rule version"]
    G --> I["Policy: purpose, recipient,<br/>access, masking, DLP"]
    H --> I
    I --> J["Minimal output<br/>for authorized recipients"]
    I --> K["Audit metadata + lineage<br/>no raw matches stored"]
    K --> L["Re-scan when schema,<br/>purpose, or rules change"]
~~~

**Pre-scan checkpoint:** a DLP service is also a data processor. You must bound source read permissions, purpose, processing location, and data retention within the pipeline. Do not copy an entire production database to an external scanning service when checks can run inside a trusted zone or on minimized samples.

### 5.1. Separating three outcome categories

| Outcome | Meaning | Action |
|---|---|---|
| `candidate_match` | String resembles sensitive data in form | Not final; run validator/context |
| `confirmed_by_policy` | Sufficient evidence under approved ruleset | Apply label and enforce policy for field/span/asset |
| `unknown/needs_review` | Missing info, unreadable file, or conflicting signals | Do not assume Public; protect cautiously and route for review |

Never record a `safe` status solely because **a regex set found nothing**. A document containing confidential business plans, prose-described personal info, or scanned ID images can still be highly sensitive.

## 6. Illustrative code: candidate detector without logging raw data

The example below uses standard Python to demonstrate **compiling patterns once**, scanning text, and returning **candidate type + positions**. This is a **teaching template**; it lacks validators, diverse normalization, policies, full timeouts, or quality evaluation for direct production use.

~~~python
import re
from dataclasses import dataclass

EMAIL_RE = re.compile(
    r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w.-])"
)

VN_MOBILE_RE = re.compile(
    r"(?<![0-9+])(?:\+84|0)[35789][0-9]{8}(?![0-9])"
)

ORDER_RE = re.compile(r"(?<![A-Za-z0-9])ORD-[0-9]{4,8}(?![A-Za-z0-9])")

PATTERNS = [
    ("email_candidate", EMAIL_RE),
    ("vn_mobile_candidate", VN_MOBILE_RE),
    ("order_reference_candidate", ORDER_RE),
]

@dataclass(frozen=True)
class Finding:
    category: str
    start: int
    end: int

def detect_candidates(text: str) -> list[Finding]:
    # Example scans moderately sized inputs only.
    # This limit does not replace timeouts/resource controls.
    if len(text) > 20_000:
        raise ValueError("input requires chunked scanning")

    findings = []
    for category, pattern in PATTERNS:
        for match in pattern.finditer(text):
            findings.append(Finding(
                category=category,
                start=match.start(),
                end=match.end()
            ))

    return sorted(findings, key=lambda f: (f.start, f.end, f.category))

sample = "Liên hệ demo@example.invalid, đơn ORD-1042."
result = detect_candidates(sample)

# Process only category and span; do not log match.group() or sample.
assert any(f.category == "email_candidate" for f in result)
assert any(f.category == "order_reference_candidate" for f in result)
~~~

**Important limitations of the example:**

- `start` and `end` are offsets on the scanned Python string; they **do not automatically correspond** to UTF-8 byte offsets, JavaScript code units, or normalized text.
- Findings can overlap or nest; masking requires defining span-merging logic and precedence.
- The 20,000-character limit is a simple illustration; real pipelines must manage memory, chunk overlap, size caps, time budgets, and finding caps.
- To avoid missing values across chunk boundaries, use **controlled overlap windows** or structural parsers.
- `Finding` does not constitute a protection decision; subsequent steps are validation, context, labeling, and policy decisions.
- Returning offsets can suffice for masking, yet offsets themselves become metadata requiring protection if linked to the original text.

### 6.1. Span-based masking example

Once findings approved for redaction are available, apply masking to the **actual exported copy**, not only in the UI.

~~~text
input:
  "Liên hệ demo@example.invalid, đơn ORD-1042."

candidate findings:
  email_candidate: [9, 29)     # illustrative positions, must be computed from actual string
  order_reference_candidate: [35, 43)

policy:
  external_support_view:
    email_candidate -> [EMAIL_REDACTED]
    order_reference_candidate -> keep_if_authorized
~~~

The offsets in this illustration **are not runtime outputs** and vary with preprocessing; in real systems, never hardcode them. Use `match.start()/end()` on the exact displayed text, merge overlapping/nested spans, and build the masked output.

Notably, **masking does not equate to permission to process**. If a recipient lacks authority to read a thread, never grant access to the full chat even if emails are masked.

## 7. Adding validation to reduce false positives

A regex can match syntax while being semantically wrong. Validation should be tailored by data type.

| Candidate | Applicable validator | What the validator does not prove |
|---|---|---|
| Email | Proper syntax parser; domain verification when legitimate purpose exists | Owner, consent, or permission to contact |
| Phone | Country-aware parser, number type, length/prefix checks | Number is active or belongs to the sender |
| Internal transaction ID | Cross-check format version and environment | Scanner has permission to look up the ID |
| Payment card | Length, Luhn checksum, context | Card is real/active or permitted for storage |
| Account ID | Business schema/source, identifier type | Low privacy impact when linkable to other data |
| Secret | Provider prefix/format, declaration location, conditional entropy | String is currently an active credential |
| IP | Address parser, distinguishing IPv4/IPv6 | IP always identifies a specific individual |
| Date | Calendar parser, format, and timezone where needed | Whether value is a birth date or sensitive data |

### 7.1. Two-stage example for long digit sequences

~~~text
candidate = regex_find_digit_sequence(document)
if not candidate:
    return no_candidate_from_this_detector

context = inspect_context_without_unnecessary_disclosure(candidate.position)
format_ok = run_applicable_format_validator(candidate)

if format_ok and context.indicates_sensitive_identifier:
    return sensitivity_finding_with_evidence
elif format_ok or context.is_ambiguous:
    return needs_review
else:
    return not_confirmed_by_this_rule
~~~

`not_confirmed_by_this_rule` **does not mean the document is non-sensitive**. The data may require another detector or be classified via source metadata.

### 7.2. Context can change the label

The string `ORD-1042` in a public format guide is a technical example. The exact same string in a customer thread can trace back to transaction records. A UUID-formatted customer ID may look non-sensitive in form, yet remain a linkable identifier.

Therefore, beyond regex matches, consider:

- `dataset_id` and `field_name` (sourced from CRM, payments, support).
- Roles of sender, recipient, and purpose ID.
- Nearby keywords, bounded in scope so verbatim sensitive passages are not copied.
- Relationships between the candidate and other records within authorized context.
- Origin: synthetic data, test fixture, or verified production.
- Data owner and labels already assigned at the source.

Never use context to **auto-downgrade** simply because a sentence contains the word "test." A real secret may have been pasted into a test document.

## 8. Regex, Unicode, and obfuscated content

Unstructured data can contain diacritics, emoji, special whitespace, Latin-lookalike Unicode homoglyphs, zero-width characters, escape sequences, or encodings.

Examples of variants that **may look identical to human readers** yet differ at the character-string level:

~~~text
Email: demo@example.invalid
Email: demo [at] example [dot] invalid
Email: demo@exa​mple.invalid     # may contain invisible characters
Number: 0300000000
Number: 030 000 0000
Number: +84 30 000 0000
Code:   O R D - 1 0 4 2
~~~

Standard regexes detect only the variants explicitly described. Improving coverage requires a **normalization strategy**, while ensuring distinct data is not turned into false matches.

### 8.1. Issues to handle

1. **Unicode normalization:** NFC/NFKC can help, yet NFKC may alter compatibility characters; never apply blindly.
2. **Case folding:** can change representations or code-point counts; offset mapping is needed if masking the original output.
3. **Whitespace and separators:** allow justified variants while avoiding normalization that merges digits across sentences or fields.
4. **Zero-width characters and homoglyphs:** can be used to evade detectors; requires careful handling and false-positive assessment.
5. **HTML/JSON escaping:** data may be encoded as entities, Unicode escapes, or nested strings; track decoded layers and avoid unsafe double decoding.
6. **Multilingual formats:** contact number syntax, dates, and person names vary; never generalize one region's rule across the entire system.
7. **Metadata and image/audio:** regex cannot read images or audio directly; appropriate extraction is needed prior to scanning, and extracted outputs must be protected.

### 8.2. Original view vs. detection view

A reliable design may maintain:

- **Original:** original copy in an authorized store for evidence when needed.
- **Detection view:** normalized/parsed view for regex scanning.
- **Offset mapping:** mapping from detected offsets back to original offsets to support accurate masking.
- **Result metadata:** data category, label, rule version, and verification status.

Long-term storage of the detection view is unnecessary. For classification alone, it can be processed ephemerally in memory, subject to audit needs and applicable obligations.

## 9. ReDoS and safe regex design

Regexes executed over untrusted text pose a **Regular Expression Denial of Service (ReDoS)** risk: a pattern with expensive backtracking ties up CPU excessively on a single string.

Example of a pattern **to avoid** on untrusted input:

~~~regex
^(a+)+$
~~~

Nested repetition groups and ambiguous branches can cause backtracking engines to try vast numbers of partitions when a string nearly matches before failing at the end. This illustrates the dangerous construct class, not a data recognition rule.

### 9.1. Performance safety checklist

- **Bound input size** and the number of documents/jobs scanned concurrently.
- **Compile patterns once** where the engine permits, reusing patterns safely.
- Avoid nested quantifiers, overly ambiguous alternations, and unnecessary backreferences.
- Use **bounded character classes and lengths** when business formats allow.
- Consider linear-time or safer engines (e.g., RE2 for supported features), verifying compatibility; RE2 omits features such as lookaround and backreferences.
- Apply **time budgets, cancellation, or timeouts** where supported by the engine/library; Python's standard `re` does not natively provide timeouts for all operations.
- Never accept **user-supplied arbitrary regexes** and run them on critical data without sandboxing and resource controls.
- Monitor processing duration, timeout rates, match counts, and text sizes per rule.
- Test against long strings, repetitive strings, unusual Unicode, and near-matching inputs.
- On rule failure, transition scan status to `incomplete/needs_review` rather than marking data safe.

### 9.2. Do not let the detector create a new leak

Even when regex runs fast, scan findings themselves are high-value information. A `findings` table containing full emails, card numbers, or tokens **can become a second sensitive data store**.

Store `category`, `asset_ref`, `offset`, `severity`, `rule_version`, `validation_status`, and minimal evidence; keep matched values in memory or a specialized zone only with clear justification. Never log raw `match.group(0)` or send matches to general analytics systems.

## 10. Mapping detection results to labels and policies

Each organization must define its own classification levels. Reference example:

| Finding | Suggested label per sample policy | Why a single regex cannot conclude it |
|---|---|---|
| Email in customer support chat | `Restricted` | Must verify context, account type, and identifiability |
| Mobile number with customer account | `Restricted` | Digit sequence could be a business code from pattern alone |
| Order ID linked to customer | `Confidential` | ID alone may not expose person; assess lookup linkability |
| Partner-specific discount terms | `Confidential` | May match zero regexes yet still be a trade secret |
| Potentially active access secret | `Restricted` or stricter secret protection policy | Regex sees only a candidate, not liveness or scope |
| Published press release | `Public` if approved | May still contain personal emails or other sensitive fields |
| Conflicting detector outputs | `unknown/needs_review` | Insufficient evidence, must not default to Public |

Never label an entire dataset Public solely because zero matches were found. Labels can derive from **owner, contracts, data source, semantics, or security impact**, not merely character patterns.

### 10.1. Labels at multiple granularities

- **Span:** character range containing sensitive data.
- **Message/record:** may contain multiple spans and metadata.
- **Column:** label inferred from field type, scan sample, and owner confirmation.
- **Dataset/table:** protection label of the asset or container.
- **Document/attachment:** content may include text layers, images, metadata, and embedded files.
- **Derived output:** reports, summaries, views, vector indexes, or exports requiring re-evaluation.

A document with one Restricted span usually requires **protection at the corresponding level** when granting whole-document read access, unless true partitioning and enforcement exist. To downgrade a masked copy, evaluate **linkability, remaining fields, and metadata**; never auto-downgrade simply because detectors find no matches on the masked version.

## 11. Deploying regex detection across the data lifecycle

### 11.1. At collection time

APIs can constrain schemas and reject **unnecessary fields**, combining detectors to warn when users inadvertently paste secrets into free-text fields.

For example, a support `issue_description` field might contain a token; the system does not need to store the token in the ticket to answer the question. A policy can replace the token with a warning, key-rotation instructions, or special handling.

**Regex detection does not replace business validation.** If email is a mandatory account identifier, use an appropriate validator; if the purpose does not need email, the better solution is **not requesting user input** rather than scanning and storing it.

### 11.2. At storage, databases, and data catalogs

A job can scan **purpose-scoped data samples** to propose column labels for data owner confirmation. Scanning more records is not always better; data read for classification is itself sensitive and introduces risk.

Record:

- Source dataset and fields, sample size/type inspected.
- Rule/validator versions, sampling method, and boundaries.
- Results by **information category**, not a list of every raw value.
- Provisional label, owner, `needs_review/confirmed` status.
- Re-scan triggers when schema, source, or purpose changes.

### 11.3. ETL, analytics, and data warehouses

Regex can catch newly added payload columns or free text appearing in pipelines. However, pipelines should never execute `SELECT *` and rely on detectors to strip unexpected fields: the safer rule is **schema allowlisting/projection**.

Workflow:

1. Identify columns genuinely needed for reporting.
2. Apply source policies and purpose-based permissions.
3. Use detectors as a **supplementary check layer** in ETL or data testing.
4. If disallowed fields appear, block or quarantine the stream appropriately.
5. Record lineage, reviews, and handling for temporary data/error queues.
6. Never move PII-containing copies to general dashboards or shared exports without authorization.

### 11.4. Chat, email, files, and unstructured content

A single message can contain multiple data types; regex must coordinate with semantics and attachment scanning. For scanned PDFs, images, audio, or video, extract text/transcripts **within authorized purpose**, then classify original, extracted, and derived outputs.

If a file cannot be parsed, its state is `unscanned/needs_review`, **not Public**. Text extracted for scanning must not be pushed into logs or training datasets by default.

### 11.5. Logs, monitoring, and backups

Logs and backups are easily overlooked as "operational data." Regex can audit log samples to spot inadvertently recorded emails, tokens, or addresses.

Controls in priority order:

1. **Never log sensitive data at the source.**
2. Redact or project fields before emitting logs.
3. Apply detectors to monitor and catch regressions.
4. Protect logs, traces, snapshots, and backups according to actual content.
5. Maintain retention, restore controls, and location-aware deletion workflows.

Never use periodic scanning to justify logging full request bodies or retaining copies indefinitely.

## 12. Rule set governance and change control

A solid regex collection requires metadata and a lifecycle, not an unowned list of strings.

Illustrative **rule manifest** example:

~~~yaml
ruleset_id: customer-data-detection
version: 2026-11-30
owner: data-security-team
rules:
  - rule_id: email_candidate_v2
    category: personal_contact
    engine: python_re
    pattern: '(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w.-])'
    scope: text_content
    validator: contextual_email_review
    candidate_only: true
    proposed_level: restricted
    on_uncertain: needs_review
  - rule_id: order_ref_candidate_v1
    category: transaction_reference
    engine: python_re
    pattern: '(?<![A-Za-z0-9])ORD-[0-9]{4,8}(?![A-Za-z0-9])'
    scope: text_content
    validator: authorized_business_context
    candidate_only: true
    proposed_level: confidential
runtime_controls:
  max_input_characters_per_item: 20000
  max_findings_per_item: 500
  failure_mode: needs_review
  raw_matches_in_logs: prohibited
governance:
  change_review: required
  regression_suite: required
  language_coverage_review: required
  privacy_review_for_new_data_sources: required
~~~

Limit values are **design illustrations** and must be tuned to real systems. `contextual_email_review` and `authorized_business_context` are hypothetical validator names with no underlying implementation. Rule versions trace which rules evaluated which data and identify assets needing re-scans when rules change.

### 12.1. Rule change workflow

- Define the need: new data type, new format, false negative fix, or false positive reduction.
- Author patterns and validators with explicit purpose, data scope, and engine.
- Build positive/negative cases, long strings, Unicode, unusual formats, and unsupported files.
- Evaluate **precision/recall per category**, user impact, and operational impact.
- Conduct security review (ReDoS, log leakage), access controls, and retention.
- Deploy with monitoring; alert-only mode can precede blocking in lower-risk areas.
- Establish a rollback path and a re-scan plan for affected assets.
- Store approval evidence and ownership; never alter historical data labels outside workflow.

## 13. Quality testing and key metrics

### 13.1. Confusion matrix

Using a test set labeled by authorized personnel:

| Outcome | Meaning |
|---|---|
| **True positive (TP)** | Data belongs to target class and rule detects it |
| **False positive (FP)** | Rule flags it, yet data does not belong to target class |
| **False negative (FN)** | Data belongs to target class, yet rule misses it |
| **True negative (TN)** | Data does not belong to class and rule does not flag it |

Two core metrics:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

Suppose on a synthetic test set:

- `TP = 80`, `FP = 20` → **precision = 80%**.
- `FN = 10` → **recall = 80/90 ≈ 88.9%**.

High precision does not mean few misses; high recall does not mean few false blocks. Evaluation must break down **by data type, source, language, severity, and export scenario**. Never claim "99% regex accuracy" without clear definitions and representative sample sets.

### 13.2. Recommended test suite

| Case | Illustrative input | Expectation |
|---|---|---|
| Simple email form | `demo@example.invalid` | Email detector returns candidate; validator inspects further |
| Masked/text-style email | `demo [at] example [dot] invalid` | Basic regex may miss; test clarifies limitations |
| Normalized phone number | `0300000000` | Candidate from illustrative mobile rule |
| Spaced phone number | `030 000 0000` | Normalized rule misses; pipeline needs a dedicated strategy |
| Order ID | `ORD-1042` | Order-reference rule detects; not auto-treated as PII |
| Random 12-digit string | `123456789012` | Not auto-concluded as an ID number |
| Token in logs | `access_token=[REDACTED]` | System must avoid logging real values; do not require matching literal placeholders |
| Secret in prose | "I accidentally pasted my access key" | Regex may not see a value; semantics still provide a signal |
| Contract record | "Private 14% discount for Partner A" | Can be Confidential despite having no email/phone |
| Long near-match string | Thousands of repeated chars + differing final char | Does not hang CPU; honors time budget and error handling |
| Unreadable PDF/image | Attachment without text layer | Status `unscanned/needs_review` |
| Unaccented Vietnamese | "so dt lien he..." | Diverse context tests, never infer Public due to no match |
| Cross-tenant record | Email found by detector in another tenant's record | Detector must never be used to bypass source read permissions |
| New field from ETL | `SELECT *` emits a new email column | Schema contract must block exporting outside allowlist |
| Detector execution error | Rule timeout/exception | Marked `incomplete`, never auto-passed |

### 13.3. End-to-end policy testing

Do not test only `re.search`:

- Is a Restricted span masked **before the API response** when the recipient may only view a reduced version?
- Is an unauthorized report blocked even when no emails remain in the output?
- Does an export to a new vendor trigger purpose and recipient review?
- Do matched values appear in audits, APM, or error queues?
- Do copies produced by OCR or data science carry labels, retention, and owners?
- When original data is deleted, are indexes, copies, embeddings, or derived outputs handled per policy?

## 14. Practical scenario: finding PII and secrets in support data

A platform has the following tables:

~~~text
support_tickets(
  ticket_id, customer_id, issue_description, created_at
)

support_messages(
  message_id, ticket_id, sender_type, content
)

ticket_attachments(
  attachment_id, ticket_id, mime_type, object_ref
)
~~~

The support team wants to build an **automated classification** system to protect tickets and prevent sensitive data from entering logs/BI. Synthetic messages:

~~~text
M1: "My order ORD-1042 hasn't arrived."
M2: "Notification email: demo@example.invalid."
M3: "Contact number formatted as 0300000000."
M4: "I attached photos of the invoice and shipping label."
M5: "I accidentally sent an API key in the previous message, please guide me on rotating it."
M6: "Provide the monthly late-delivery rate; no individual customer details needed."
~~~

The system includes an OCR service to extract text from images, a BI reporting job, an external LLM provider summarizing tickets, and an APM system that previously logged request bodies.

### 14.1. Requirements

1. Identify which information types can be recognized via regex and which require validators/context/OCR.
2. Write at least **two candidate detectors** and describe each detector's strengths and limitations.
3. Point out **three false positives** and **three false negatives** that could occur when scanning support data.
4. Design the source-to-label workflow: `candidate → validation → classification → policy`.
5. Assign provisional labels to each message and attachment; explain why a chat thread may require higher protection than a single message.
6. Identify where data should **not be collected, masked, access-restricted, or kept out of logs** instead of merely adding more regexes.
7. Propose a minimal dataset for BI: e.g., ticket count by type and time, without raw messages.
8. Plan tests for ReDoS, Unicode, chunked data, malformed formats, and tenant isolation.
9. Identify destinations and copies: chat DB, OCR, APM, LLM, object store, warehouse, backups, and test environments.
10. Describe retention and deletion when support purposes end or valid processing requests arrive.

### 14.2. Solution guide

| Content | Detection signal | Further assessment |
|---|---|---|
| M1 order ID | Format regex `ORD-...` | ID can link to identity; evaluate by context, `Confidential` in sample policy |
| M2 email | Candidate email regex | Verify contact context and view permissions, potentially `Restricted` |
| M3 phone number | Normalized phone regex | Region parser/validator and context, potentially `Restricted` |
| M4 invoice photo | Text regex insufficient | Authorized OCR or content scan; unscanned files stay `needs_review` |
| M5 API key mention | Risk-indicator keywords, insufficient to spot prior value | Inspect authorized history, keep secrets out of logs, execute revocation workflow if needed |
| M6 stats request | May contain zero PII in text | Report must be aggregated, do not export raw transcripts |

**False positives** examples: a 12-digit tracking code mistaken for an ID number; dummy email-like strings in test docs classified as real customer emails; session IDs sharing secret-like prefixes. **False negatives** examples: `[at]`-obfuscated emails, spaced phone numbers, invoice images holding info invisible to text scanners.

A solid design does not stop at rule matching: when an email is detected in a ticket, ensure the API exposes it only to authorized users; BI receives aggregated data; OCR/LLM vendors are evaluated as recipients; temporary data, logs, and copies follow appropriate retention.

### 14.3. Grading criteria

Solutions pass when learners separate **syntax, validation, meaning, label, authorization decision, and data lifecycle**. Writing a massive regex without tests, `needs_review` handling, or output protection **is not considered a complete solution**.

## 15. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating every match as real data | False positives, unwarranted business blocking | Validators and context |
| Treating no-match as safe data | Missed non-patterned PII, contracts, scanned files | Other detectors, semantic review, unknown state |
| Using regex as an authorization layer | Unauthorized users may still read data | Authorization by actor, purpose, tenant, and record |
| Overly broad patterns for phone/IDs | False matches on tracking and random numbers | Constrain format, region, and context |
| Overly narrow patterns | Misses Unicode, spaces, new formats | Test variants, controlled normalization |
| Failing to manage Unicode/offsets | Misaligned masking, leaving chars exposed | Offset mapping, test original/normalized text |
| Regex with dangerous backtracking | CPU pinned by untrusted input | ReDoS review, time budgets, suitable engines |
| Logging `match.group(0)` | Creates a second plaintext sensitive store | Log only category, rule, and outcome |
| Sending entire files to vendors to scan | Expands recipients and processing scope | Define purpose, bound files, review vendors |
| Detecting email then storing forever | Violates minimization objective | Do not collect if unneeded; purpose-bound retention |
| Masking only in the UI | API payloads and caches/logs already hold plaintext | Projection/redaction before response |
| Skipping files/images/audio | Sensitive data remains in attachments | Controlled extraction/quarantine |
| Scanning production copies in QA | Creates additional real-data risk | Scan at source or use synthetic data |
| No rule versioning | Cannot trace why results occurred, hard to re-scan | Rule registry, versions, owners, review, rollback |
| Measuring only a single accuracy number | Hides severe per-category errors | Precision/recall, performance, end-to-end tests |
| Forgetting logs, warehouse, backups, vendors | Labels and data fail to span full lifecycle | Inventory, data map, retention, deletion propagation |

## 16. Safe regex detection implementation checklist

- [ ] Defined scan purpose and authorized dataset scope.
- [ ] Assigned owners and policy versions for every rule.
- [ ] Clearly separated candidate matches, validated findings, and classification decisions.
- [ ] Documented active regex engine behavior: lookaround, Unicode, flags, runtime limits.
- [ ] Used format-appropriate patterns without equating regex to full validation.
- [ ] Handled false positives/negatives via context and `needs_review`.
- [ ] Normalized inputs safely while preserving offset mappings for masking.
- [ ] Built handling for images, scanned PDFs, audio/video, and unscannable formats.
- [ ] Tested for ReDoS, long inputs, chunk boundaries, and unusual Unicode.
- [ ] Excluded raw matched values from logs, telemetry, and dashboards.
- [ ] Classification results include minimal metadata: category, rule version, status, asset ref, provenance.
- [ ] Applied labels at span, field, message, file, dataset, or output levels per context.
- [ ] Combined scan outputs with permissions by actor, tenant, purpose, recipient, and action.
- [ ] Enforced masking/DLP before data leaves trust boundaries, not only in UI.
- [ ] Enforced schema allowlists in APIs/ETL; never rely on regex to catch every new column.
- [ ] Governed logs, caches, queues, staging, QA, backups, and derived data.
- [ ] Evaluated classification/OCR/AI vendors as data recipients where data is shared.
- [ ] Covered both sources and valid copies in retention, deletion, and permission revocation.
- [ ] Maintained positive/negative test suites, integration tests, and per-category metrics.
- [ ] Triggered label and data-lineage re-reviews on rule updates or misclassifications.

**Key takeaway:** Regex detection is a powerful tool for **rapidly spotting structured data candidates**, yet it does not decide what data may be collected, published, or used. Effective data protection combines **regex + validation + context + classification + policy enforcement + minimization**, while controlling accuracy, ReDoS, logs, recipients, and the lifecycle of every copy.
