# Entropy detection

## Learning objectives

After this lesson, learners can:

- Explain **entropy detection** (detecting via the disorder/information density of strings) and its role in **automated data classification**, especially when locating seemingly random strings such as API keys, tokens, credentials, or secrets.
- Compute **Shannon entropy** of a string, understand bits-per-character units, and recognize limitations on short samples, Vietnamese text, differing alphabets, compressed data, and encrypted data.
- Distinguish **high entropy** from **sensitive data**, **password strength**, **anonymity**, **encryption**, and **token validity**.
- Design pipelines combining entropy with **schemas, contextual keywords, format indicators, specialized validators, lineage, processing purposes, and human reviewers**.
- Set thresholds by data family, evaluate **false positives/false negatives**, handle indeterminate data, and avoid writing raw secrets into detector logs.
- Translate detection results into **classification labels, access rights, masking/redaction, sharing limits, retention, and copy handling** at appropriate levels.
- Practice testing with synthetic strings and verify that detectors do not miss low-entropy data requiring protection.

This lesson belongs to the **Automated Classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The overall goal is inventorying, labeling, defining purpose, reducing unnecessary collection, and protecting data across APIs, logs, copies, test data, retention, and deletion. Entropy detection is **a supplementary technique** within that system, not a complete decider of lawfulness or label assignment.

## 1. What is entropy detection?

In data scanning, **entropy detection** evaluates the *observed* distribution and unpredictability of characters in a string. It is commonly used to **suggest that a string might be randomly generated data**, such as certain tokens, API keys, session secrets, text-encoded binary values, or long identifier strings.

Examples:

- `AAAAAAAAAAAAAAAAAAAAAAAA` has an obvious repetitive structure, so character entropy is very low.
- `ABABABABABABABABABABABAB` has two characters appearing evenly; character entropy remains low despite length.
- A long synthetic string containing many fairly evenly distributed characters can have higher entropy, yet **does not prove** it is a secret token.
- The hash of a public file can also look random. A hash **is not automatically** a credential.
- Structured ID document numbers, phone numbers, and email addresses may have lower entropy yet remain data requiring classification and protection.

Core point:

> **High entropy is a signal to investigate; low entropy is not proof that data is safe.** Scanners should emit a *candidate finding* with rationale and confidence rather than turning a number into a decision allowing sharing.

### Business objective example

A development team wants to know if a code or config change accidentally exposed an API key into a repository, CI log, or test dataset. The detector uses:

1. Field keywords such as `api_key`, `secret`, `access_token`.
2. Format/prefix features of known tokens when dedicated detectors exist.
3. Entropy of the value portion within context.
4. Valid exclusions such as synthetic placeholders, checksums, or registered test fixtures.
5. Follow-up check decisions: **block export paths when risk is sufficiently high**, route for review, or continue analysis without logging raw secrets.

The detector is **one link** in data governance and does not replace secret management in vaults, IAM, rotation, security reviews, or purpose-based classification.

## 2. Shannon entropy: formula and interpretation

Given a string composed of symbols from the alphabet under consideration, let `p(c)` be the relative frequency of character `c`. **Empirical character-level Shannon entropy** is estimated as:

\[
H(X)=-\sum_{c\in\mathcal A} p(c)\log_2 p(c)
\]

Where:

- `\mathcal A` is the set of distinct characters observed in the string;
- `p(c) = count(c)/N`, with `N` being the total character count;
- base-2 logarithm gives units in **bits per character**;
- characters with zero occurrences have probability 0 and contribute nothing to the sum.

### Hand-calculation examples

| String | Character frequencies | Empirical entropy | Valid conclusion |
| --- | --- | --- | --- |
| `AAAA` | A: 4/4 | `0` bits/char | No character variation in sample |
| `ABAB` | A: 2/4, B: 2/4 | `1` bit/char | Two characters appear evenly |
| `AABC` | A: 2/4, B: 1/4, C: 1/4 | `1.5` bits/char | Less uniform distribution than four distinct characters |
| `ABCD` | A/B/C/D: 1/4 each | `2` bits/char | All four appear evenly; does not prove a random generator |

For `AABC`:

\[
H=-\left(\frac12\log_2\frac12 + 2\cdot\frac14\log_2\frac14\right)
=1.5\text{ bits/char}
\]

**Note:** this is entropy **estimated from character frequencies of a sample**, not a direct measure of the value's true secret bits. `ABCD` has H = 2 bits/char, yet if an attacker knows the string is literally "ABCD", that value offers no uncertainty or security.

### Alphabet-imposed upper bounds

If characters are drawn from an alphabet of `K` elements under an ideal uniform distribution, the maximum character-level entropy is:

\[
H_{max}=\log_2 K
\]

| Hypothetical alphabet | `K` | Ideal maximum entropy | Notes |
| --- | ---: | ---: | --- |
| Decimal digits | 10 | `log₂(10) ≈ 3.32` bits/char | Long digit strings are not inherently secrets |
| Hex characters | 16 | `4` bits/char | Many digests/checksums also have near-uniform distributions |
| Classic Base64, ignoring padding | 64 | `6` bits/char | Padding and source data affect distribution |
| Two characters A/B | 2 | `1` bit/char | Length does not raise H under repetition |

A long hex token cannot exceed 4 bits/char under a 16-character hex model. Consequently, **a global threshold of 4.8 bits/char will miss the entire hex family**, even for genuinely randomly generated tokens.

## 3. What entropy cannot prove

### 3.1. Does not prove a string is a secret

The following objects can have high entropy without being secrets:

- Public file or commit hashes/checksums.
- UUIDs, long object IDs, or auto-generated product SKUs.
- Base64 of public images, documents, or compressed data.
- Character sequences produced by test data generators.
- Strings encoded from encrypted content in a potentially public format.

Auto-assigning `RESTRICTED` to all of them generates excessive **false positives**, wasting review effort or blocking legitimate workflows.

### 3.2. Does not prove low-entropy data is safe

A weak password like `password123` is still a **credential** despite low character entropy and high guessability. Phone numbers, personal IDs, names, birth dates, addresses, and account numbers follow clear formats yet remain identifying data or harmful if disclosed.

Hence, **PII/identity detection** must combine data categories, schemas, contextual regexes, validators, and business assessment. Entropy is a supplementary signal, not a replacement for dedicated detectors of identifying, financial, or sensitive content.

### 3.3. Does not directly measure cryptographic strength

**Secret strength** depends on generation source, length, *generation process* entropy, predictability, usage scope, and key protection. A string with near-uniform character distribution can still come from a predictable algorithm or a small list.

Conversely, a high-entropy ciphertext/digest string does not prove the encryption algorithm, key management, or authentication system is secure. DLP should never treat `H > t` as a "cryptographic audit."

### 3.4. Does not make data anonymous

Random-looking hashes or tokens can **link records belonging to the same individual**. Mapping tables between pseudonyms and real identities, or cross-referencing against external sources, may exist. A value of `H = 5` bits/char does not prove data is anonymized.

Classification decisions must weigh **purpose, re-identifiability, permissions, context, and derived data**, rather than inferring directly from entropy.

## 4. At what granularity should entropy be measured?

A long document may contain thousands of ordinary Vietnamese characters and **a single 40-character secret token**. Computing entropy across the entire document dilutes the token's score among surrounding text so it fails to stand out.

Granularities to choose from:

| Level | Benefits | Limitations |
| --- | --- | --- |
| **Whole file/document** | Can detect files with unusual overall structure | Misses short secrets embedded in text; compressed files are noisy |
| **Single JSON/YAML/DB field** | Field name and schema aid context | Text fields holding multiple distinct tokens need deeper parsing |
| **Candidate token** | Suits keys, access tokens, secrets inside text | Candidate extraction may miss unfamiliar formats |
| **Sliding window** | Finds random segments in long strings | Many windows, raises false positives; loses context |
| **OCR chunk/page** | Detects values in unstructured documents | OCR character errors, line joins, or extra spaces |
| **Log/event line** | Ties to field name, service, endpoint, event type | Logs may hold mixed attributes of differing types |

**Reasonable practice:** start from schemas or candidate tokens; use sliding windows on hard-to-parse sources only with justification and resource caps. Avoid drawing conclusions from whole-file entropy while ignoring field level.

### Careful normalization and encoding

Always specify whether entropy is computed over:

- **Unicode characters**: e.g., accented Vietnamese text can be represented across multiple code points.
- **UTF-8 bytes**: an accented character may take multiple bytes; bits/byte results **are not directly comparable** to bits/character.
- **Post-Base64/hex decoded strings**: requires knowing whether decoded output is text, compressed bytes, or another structure.
- **Strings with padding/whitespace stripped**: alters the input and affects the measurement.

For instance, `"ế"` can be represented in different Unicode normalization forms. If a detector configures thresholds on UTF-8 bytes while comparing against ASCII-character settings, results are easily misinterpreted. When normalizing, store **version and processing rules**; preserve originals for comparison without putting raw secrets into report evidence.

## 5. Candidate extraction before computing entropy

**Candidate extraction** selects segments worth evaluating. A strong detector does not blindly compute H on every string in the system; it combines signals from **location, field type, format patterns, and context**.

### Candidate sources

1. **Field names:** `api_key`, `secret`, `client_secret`, `authorization`, `session_token`, `private_key`, `password`.
2. **Format indicators:** tokens with distinctive prefixes/suffixes, long hex strings, Base64/Base64URL, bearer tokens, or supported provider secret structures.
3. **Location:** config files, environment variables, CI/CD outputs, source code, logs, HTTP headers, bodies, or attachments.
4. **Data type/schema:** fields declared as `credential`, `token`, `identity_number`, or already labeled.
5. **Surrounding context:** strings immediately after `Authorization:`, key-value pairs, or error messages containing connection strings.
6. **Provenance:** values originating from a secret manager, token generator, public documentation, or approved fixture set.

Do not assume any string near the word `key` is a secret: `primary_key` in a database typically describes a data key, and `keyboard` is unrelated to credentials. Conversely, a key can be missed if placed under `value` or inside unstructured prose.

### Structures needing dedicated recognizers

- **Private key/PEM:** structure and delimiters are more reliable than entropy alone.
- **Provider-formatted tokens:** if documentation defines prefixes/lengths/characteristics, dedicated detectors outperform generic thresholds.
- **JWT:** typically segmented; a JWT **is not automatically a secret**, though a bearer token can carry usage authority. Assess by context and never log raw tokens during investigation.
- **Password fields:** must be protected by function even when values are short or predictable.
- **Personal identifiers:** use schemas and appropriate format validators; entropy is rarely the primary signal.
- **Images/PDFs/scans:** require parsers/OCR to locate candidates in content; parser failure never implies data is safe.

## 6. Entropy thresholds should not be a single global value

A common mistake is setting `entropy > 4.0` for every string and claiming "all secrets found." Thresholds must be tailored by **candidate family, length, alphabet, and source**.

Illustrative test framework:

| Candidate family | Signals to examine | Risk of a generic threshold |
| --- | --- | --- |
| Long hex | Length, `0-9a-f`, field context, checksum vs. key | Maximum hex entropy is only ~4 bits/char |
| Base64/Base64URL | Allowed chars, length, padding, structure, context | Base64-encoded compressed files/images get flagged falsely |
| Mixed alphanumeric-symbols | Length, token structure, context | Build artifacts or dummy strings may resemble secrets |
| UUID/hash | Format and intended use | Many IDs/hashes have high entropy without granting access |
| User-chosen passwords | Field function, secret type | Character entropy is unreliable for strength/sensitivity |
| Identity numbers | Schema, country/context, checksum if present | Low entropy yet still requires protection and policy controls |
| OCR/free text | Region, parser confidence, language, structure | Stray punctuation/spaces and OCR errors distort candidates |

Numbers such as **3.5 bits/char for long hex** or **4.3 bits/char for long Base64** are sometimes used as experimental starting points in illustrative code, yet **are not standard thresholds or recommendations for direct production rollout**. Use synthetic or authorized datasets with ground-truth labels to measure precision/recall and stability by source.

### Threshold correlation with length

Character entropy estimated from a 4-character string is far less stable than from a 40-character string. With `N` characters, at most `N` distinct characters can be observed, so empirical H is capped by `log₂(N)` regardless of source alphabet size. For example, a 4-character string cannot have empirical H above 2 bits/char.

Therefore, detectors should:

- Set **minimum lengths** per candidate family, barring specialized structures with separate evidence.
- Analyze length alongside entropy; never rely solely on H.
- Avoid directly comparing bits/char against bits/byte.
- Test against corpora containing short tokens, non-ASCII, prefixes, padding, repeated codes, and compressed payloads.
- Monitor when providers change token formats or applications change schemas.

## 7. Multi-signal scoring instead of single rules

A practical design can use a **composite score or policy**:

| Signal | Example | Value in classification |
| --- | --- | --- |
| `context` | `client_secret` field, HTTP Authorization header | Can be very strong even with low entropy |
| `format` | Valid provider prefix or private key structure | Reduces false positives when paired with context |
| `entropy` | Candidate with high character distribution for its family | Assists in detecting random strings lacking prefixes |
| `length` | Candidate of sufficient length | Prevents conclusions from overly short samples |
| `schema_label` | Field declared as credential/PII | Increases confidence via authoritative metadata |
| `source` | Secret manager, config, CI log, fixture | Adjusts priority and exposure risk |
| `validator` | Format or structural validity check | Can confirm structure; never test real tokens against unauthorized external services |
| `allowlist` | Officially registered dummy values/test sets | Cuts noisy alerts; requires abuse prevention |
| `lineage` | Output derived from a classified source field | Prevents downgrades when strings change form |

Never turn an **allowlist** into "ignore every string in repository X." A change in a test fixture or a public file can still introduce a real secret. Exclude only by **narrow scope, rationale, approver, and expiration**, while keeping strong detectors active.

### Suggested decision flows

- **Confirmed sensitive by schema/context:** apply appropriate protection even with low entropy; if leakage risk exists, trigger incident workflows.
- **High-confidence candidate:** block export/publish per policy and require secure verification.
- **Medium-confidence candidate:** mark `REVIEW_REQUIRED`, restrict data export, do not auto-publish.
- **Low-confidence artifact:** may log statistical metadata to improve detectors, without auto-downgrading source labels.
- **Parser error/missing label:** route to supplementary verification based on risk; never infer "not found" as "no sensitive data."

**Review state** and **classification label** are two independent dimensions: `REVIEW_REQUIRED` is not a label lower than `PUBLIC`.

## 8. Entropy detection pipeline architecture

```mermaid
flowchart TD
  A["Sources: repo, DB, API, log, docs, object"] --> B["Identify activity/purpose, owner, scope"]
  B --> C["Bounded parser and field/token extraction"]
  C --> D["Schema, pattern, prefix, context detectors"]
  C --> E["Family-specific entropy detector"]
  D --> F["Combine signals + provenance + policy"]
  E --> F
  F --> G{"Sufficient basis for conclusion?"}
  G -- "Known sensitive" --> H["Protect/label; block egress if policy violated"]
  G -- "Uncertain" --> I["REVIEW_REQUIRED, restrict sharing"]
  G -- "No hit" --> J["Keep source label; check other detectors"]
  H --> K["Audit metadata without raw secret"]
  I --> K
  J --> K
  K --> L["Metrics, calibration, review, detector improvement"]
  H --> M["Masking, retention, copies, deletion per policy"]
  I --> M
```

An important point: scanners may read highly sensitive data to classify it. The **scan jobs, worker memory, queues, metrics, and evidence store themselves** must be governed as processing activities with clear purpose, permissions, recipients, and retention.

### Common deployment points

| Location | Objective | Notes |
| --- | --- | --- |
| Pre-commit/CI | Alert when credentials slip into source or artifacts | Never print raw secrets to build logs; provide false-positive handling |
| API/egress DLP | Prevent sensitive data from crossing boundaries against policy | Inspect payloads after transformation and before transmission |
| Data catalog/inventory | Suggest data categories and labels for fields/tables | Scan authorized metadata/samples; do not over-copy real data |
| Object storage/file scan | Detect files or attachments holding secrets | Control parsers/OCR, cost, and read permissions |
| Log pipeline | Prevent tokens from entering monitoring | Filter prior to emission; do not rely on post-collection scanning |
| ETL/warehouse | Detect new ID/token columns after JOIN/transform | Lineage, field-level checks, and copy controls |
| AI/OCR/RAG pipeline | Detect tokens/PII in prompts, outputs, chunks | Control source data, retrieval ACLs, and vendor transmissions |

Scanning only after data has already been sent to a vendor is **too late** to protect the egress boundary. Policy enforcement must sit before the boundary requiring control; destination scanning is solely a supplementary detection measure.

## 9. Illustrative Python code for Shannon entropy

The following example uses **dummy strings only**, reads no real files, and sends nothing to external services. Units measured are **bits per Python character** (Unicode code point), not secret strength.

```python
import math
from collections import Counter


def shannon_entropy(text: str) -> float:
    """Empirical character-level entropy in bits per character."""
    if not text:
        return 0.0

    counts = Counter(text)
    n = len(text)

    return -sum(
        (freq / n) * math.log2(freq / n)
        for freq in counts.values()
    )


samples = (
    "AAAA",
    "ABAB",
    "AABC",
    "ABCD",
)

for value in samples:
    # Synthetic test data only; never print real credential values.
    print("length=", len(value), "H=", round(shannon_entropy(value), 3))

# Expected H values: 0.0, 1.0, 1.5, 2.0
```

### Items to document in tests

- Calculation unit (Unicode character vs. byte), normalization rules, and algorithm version.
- Candidate extraction method, padding/prefix handling, and minimum length.
- Test cases covering repeated characters, small alphabets, Base64, hex, Unicode, and very short segments.
- Procedure for comparing against real data if authorized: preserve permissions, never copy raw secrets into test reports.
- Accuracy and coverage across sources/data types, not merely checking four mathematical examples.

If evaluating bytes, switch explicitly to counting bytes `0..255` and label outputs as `bits/byte`. **Do not** retain character-based thresholds when switching to bytes without recalibrating.

## 10. Example detector combining entropy and context

The pseudocode below demonstrates **routing logic**, not a complete secret scanner. Thresholds in the code are **illustrative values for unit tests**, not for immediate production use.

```python
import re

SECRET_FIELD_HINTS = (
    "password", "secret", "api_key", "access_token",
    "session_token", "private_key", "credential"
)

HEX = re.compile(r"[0-9a-fA-F]+")
B64 = re.compile(r"[A-Za-z0-9+/]+={0,2}")


def entropy_hint(value: str, family: str) -> bool:
    """Return a review hint, not a final classification."""
    n = len(value)
    h = shannon_entropy(value)

    if family == "hex":
        return n >= 24 and HEX.fullmatch(value) is not None and h >= 3.5

    if family == "base64":
        return n >= 24 and B64.fullmatch(value) is not None and h >= 4.3

    return n >= 24 and h >= 4.0


def assess_field(field_name: str, value: str, family: str) -> dict:
    # Input comes from an authorized workflow; never log the value.
    reasons = []

    if any(hint in field_name.lower() for hint in SECRET_FIELD_HINTS):
        reasons.append("SENSITIVE_FIELD_CONTEXT")

    if entropy_hint(value, family):
        reasons.append("ENTROPY_CANDIDATE")

    # Never return the value or verbatim excerpts.
    return {
        "status": "REVIEW_REQUIRED" if reasons else "NO_ENTROPY_FLAG",
        "reason_codes": reasons,
        "value_length": len(value),
        "entropy_bits_per_character": round(shannon_entropy(value), 2),
    }


# Dummy string, not a real key:
example = assess_field("api_key", "DEMO_PLACEHOLDER_VALUE", "generic")
assert example["status"] == "REVIEW_REQUIRED"
```

**Interpretation:** because the field name is `api_key`, the detector routes to review even though the value is a predictable placeholder. That **does not confirm the placeholder is a real secret**; the review step distinguishes real keys, test fixtures, and misnamed fields. `NO_ENTROPY_FLAG` only states **no signal came from these two illustrative checks**, not "safe/public."

### Intentional limitations of the example

- The function does not parse PEM, JWT, hyphenated tokens, Base64URL, multi-line secrets, or provider-specific structures.
- Production `family` detection requires trusted logic; never let data senders self-declare types to bypass scanning.
- Lacks structural validators, low-entropy PII detection, repeat-token checks, compression checks, or public-source checks.
- Lacks timeouts, chunking, scan caps, parser error controls, deduplication, or false-positive evaluation; add these for real deployment.
- Real secret detections require **isolation, access restriction, and revocation/rotation where appropriate**; never "verify" by attempting logins with the token.
- In production, avoid storing detailed entropy alongside other features if doing so leaks structural traits that could be abused; retain only metadata needed for audit and calibration.

## 11. False positive and false negative test matrix

| Synthetic input | What might entropy signal? | Proper handling |
| --- | --- | --- |
| `AAAAAAAAAAAAAAAAAAAAAAAA` | Low | Never conclude public if field is password/secret |
| `ABABABABABABABABABABABAB` | Low | Never treat as proof of non-sensitive data |
| Public file hash | Possibly high | Compare structure, source, role; avoid blocking solely on entropy |
| Random UUID | Possibly high | Assess as identifier; may link to person without being a secret |
| Base64 of public image | Possibly high | Use context, file type, and parser; do not assume token |
| Dummy API key in `api_key` field | Very strong context, possibly low entropy | Review, confirm fixture; do not expose real values if found |
| Weak password in `password` field | Character entropy may be low | Still a credential; protect per data category |
| ID document number | May be low/formatted | Use validator/PII detector and contextual labeling |
| OCR with space-split token | Token entropy drops or candidate splits | Improve parser/OCR and format-aware detectors |
| Secret with distinctive prefix | May or may not pass threshold | Prioritize specialized format/context validators |
| Pseudonyms linked via mapping | Possibly high | Govern as person-related data; do not treat as anonymous |
| Random string in test fixture | Possibly high | Narrow, approved exception; still test other detectors |
| Error log with `Authorization` header | Strong context | Prohibit raw headers at source; do not wait for high H |
| Unreadable PDF parser failure | No candidates | Insufficient-evidence state; review or OCR per policy |

Test suites need **negative cases** (avoiding false flags on valid strings), **positive cases** (flagging/controlling target protection classes), and **uncertain cases** (requiring review). Never optimize so every test forces an immediate binary decision.

## 12. Calibrating and measuring detector quality

### Precision, recall, and F1

Given a fully labeled test set:

- **TP**: target candidate truly needing detection that is flagged;
- **FP**: non-target candidate falsely flagged;
- **FN**: target candidate needing detection that is missed;
- **TN**: valid non-target candidate not flagged.

Metrics:

\[
Precision=\frac{TP}{TP+FP},\qquad
Recall=\frac{TP}{TP+FN}
\]

\[
F1=\frac{2\cdot Precision\cdot Recall}{Precision+Recall}
\]

For example, if a detector flags 50 candidates of which 40 are true and misses 10 others, then `Precision = 40/50 = 80%` and `Recall = 40/(40+10) = 80%`. These are **illustrative figures**, not performance benchmarks of any specific product.

**Caution:** the definition of "true" must be settled upfront (an active access secret? a misplaced credential? a personal identifier? data labeled RESTRICTED?). Changing the target while keeping the dataset or metrics static yields misleading results.

### Tracking quality per family

Never report only a single overall precision/recall. Break metrics down across:

- Hex, Base64, Base64URL, structured tokens, PEM, and password context.
- Code/configs, CI logs, databases, documents, OCR, analytics events, and AI prompts.
- String lengths, character sets, and languages.
- Structured, unstructured, or parser-failed data.
- Production, test, public repos, and vendor environments.
- Source data, derived data, and masked fields.

A low false-positive rate on code repositories does not mean a scanner performs well on Vietnamese scanned PDFs. Nor should global thresholds be lowered merely to hit recall on a simple-token test set.

### Cost and latency

Scanning every byte of large files or every real-time message incurs cost. Enforce **size caps, timeouts, appropriate streaming/chunking, protected deduplication fingerprints, permitted sampling, and safe error handling**. For high-volume outputs, avoid routing all candidates to broad-access review queues; record only metadata and links to permission-controlled assets.

## 13. Applying entropy detection to data classification

In automated classification, entropy usually generates **a finding** rather than a final label:

```text
Candidate:
  kind: possible_secret
  confidence: medium
  reason_codes: [HIGH_ENTROPY_HEX, CONFIG_FIELD_CONTEXT]
  asset_id: CONFIG-EXAMPLE
  field_path: settings.auth
  raw_value: <not stored in report>

Policy decision:
  review_status: REVIEW_REQUIRED
  provisional_restriction: limit_egress
  owner: application-security
  next_step: verify_and_remediate_securely
```

Labels like `CONFIDENTIAL` or `RESTRICTED` (in sample policies) must rest on **content, access capability, purpose, exposure risk, and context**, not entropy alone. If a detector spots a potentially active token in a public place, prioritize incident response per organizational policy: curb exposure, verify securely, revoke/rotate as needed, and trace copies.

### Suggested handling matrix

| Finding | Governance status | Measures to consider |
| --- | --- | --- |
| Field confirmed as secret | `CONFIRMED_SENSITIVE` or equivalent | Block unauthorized logs/exports, protect secret, consider rotation if exposed |
| High-entropy candidate with strong context | `REVIEW_REQUIRED` / high alert level | Restrict export, secure review, keep metadata evidence |
| High-entropy candidate on public hash | Potentially `FALSE_POSITIVE` after review | Narrow exception with owner, rationale, and expiration |
| Low-entropy PII/ID | Classified by dedicated PII detectors | Masking, minimization, and purpose-based permissions |
| Parser error or missing label | `REVIEW_REQUIRED` | Never auto-publish; apply supplementary methods |
| Candidate in logs/tests/backups | Identify copies and recipients | Remediate generated copies, restrict access and retention |

**An actually exposed secret is never "fixed" merely by changing its catalog label.** You must address distribution channels, access rights, storage locations, revocation capability, and the value's lifecycle.

## 14. Minimization, masking, and redaction after detection

Token detection is only valuable if the system takes **appropriate protective action**:

1. **Before collection:** drop fields not serving the purpose; exclude raw Authorization headers from log schemas.
2. **During processing:** grant least-privilege scan access; avoid replicating candidates into queues/debug files.
3. **Before egress:** block or redact values per policy; never wait until vendors/processors receive raw data.
4. **At display:** use masked views and separate permissions for raw/originals.
5. **When storing evidence:** keep `asset_id`, field path, finding type, reason codes, timestamp, and policy version; omit raw values from broad-access tickets.
6. **At remediation and end-of-life:** inventory where the value appeared—logs, caches, artifacts, backups, tests, and third-party copies—and execute policy actions.

### Technical distinctions

- **Masking:** obscures data on display while potentially retaining raw values in the backend; offers no protection if APIs return raw strings.
- **Redaction:** removes values from shared copies; verify text layers/metadata and embedded objects in PDFs/documents.
- **Tokenization:** replaces values with mapped tokens; vaults/mappings must be protected and purpose-bound.
- **Pseudonymization:** replaces identifiers while preserving linkability; not automatically anonymous.
- **Encryption:** protects at rest/in transit under proper conditions; authorized decryptors can still read if permissions are overly broad.

For **credentials**, preferred handling is **never logging**, using secret managers/vaults, and shrinking the number of systems receiving the value. Masking is only a supplementary layer when displaying status to operators.

## 15. Entropy detection in logs, backups, and test data

### Logs and telemetry

Requests can contain `Authorization`, cookies, reset tokens, or identifying fields. During failures, HTTP libraries may dump raw headers/bodies. If a scanner inspects logs only **after delivery to monitoring**, content has already crossed the boundary.

Priority design:

- Define a **log field allowlist** at the source: request ID, status, error code, timestamp, outcome, policy version.
- Strip/redact secrets and excess personal data prior to collector ingestion.
- Use entropy scanners as a **secondary detector** for unexpected log paths, not as a replacement for sanitizers.
- Test debug mode, stack traces, error reporters, retries, and tracing.
- Set view, export, retention, and processor/subprocessor controls on logs based on potential contents.

### Backups and archives

Config files, databases, or logs may be backed up intact, including secret candidates. When remediating an exposed value, never assume source deletion removes it from snapshots. Document copy storage, restore permissions, retention cycles, post-restore handling, and approved technical limits.

If an active credential is discovered in backups, appropriate revocation/rotation lowers misuse risk, yet copies must still be governed and retention/deletion policies enforced.

### Test/staging data

Test suites should use **synthetic credentials** and clearly marked dummy values, never active API keys or production data. This allows calibrating detectors without keeping real secrets in test suites or CI logs.

If a test fixture intentionally includes random strings to test entropy, register a **narrow exception by asset + version + purpose**; avoid broad allowlists ignoring all random strings in a test directory.

## 16. Derived data and AI/RAG: entropy signals are insufficient

In derived-data pipelines, entropy detection faces special cases:

| Flow | Potential data | Why entropy alone is insufficient |
| --- | --- | --- |
| Document OCR | ID numbers, QR codes, misread text | Identifiers may have low entropy; OCR distorts candidates |
| ASR/transcripts | Speakers reading tokens, phone numbers, or case IDs | Needs context, structure, and recognition confidence |
| Chunking/RAG | Document content, code snippets, access tokens | Chunking can split secrets and strip context |
| Embeddings | Numeric vectors from sensitive content | Vectors cannot be classified by character entropy |
| AI summaries | Tokens, identifiers, or inferred info from sources | May reproduce sensitive content or synthesize new details |
| Prompts/tool calls | Source data sent to models/providers | Check permissions and minimize **before** sending |
| AI outputs/caches | Summaries or answers containing confidential data | Check outputs/retention; never share caches cross-tenant |
| Synthetic test data | Random strings or key-like shapes | Distinguish fixtures while checking for leaked real keys |

### Safe RAG flow example

~~~mermaid
flowchart TD
  DOC["Docs/code with source label and ACL"] --> EXTRACT["Parser / OCR and candidate extraction"]
  EXTRACT --> SCAN["Pattern + context + entropy detectors"]
  SCAN --> CLASS["Review/label; avoid logging raw candidates"]
  CLASS --> INDEX["Index: source ID, tenant, policy, version"]
  USER["User + workflow/purpose"] --> AUTH["Authenticate and authorize retrieval"]
  AUTH --> FILTER["Filter chunks by ACL, tenant, and purpose"]
  INDEX --> FILTER
  FILTER --> PROMPT["Minimal prompt to approved model/provider"]
  PROMPT --> OUT["Inspect output, sources, and labels"]
  OUT --> CACHE["Scoped cache with appropriate retention"]
  INDEX --> LIFE["Track source edits/deletions, reindex, permissions"]
  CACHE --> LIFE
~~~

If a chunk loses permission metadata, a low H or absence of detected secrets **does not authorize putting that chunk** into a prompt. Source-asset permissions must be enforced before retrieval. When a source is upgraded, revoked, or deleted, update related chunks/indexes/caches via lineage.

## 17. Response workflow for a high-risk detection

Suppose a CI pipeline reports a credential-like candidate inside a config file included in a public artifact. The workflow must ensure **risk reduction before discussing raw content details**:

1. **Establish context:** detection location, owner, field/path, project, recipients, timestamp, and entropy/context indicators; never copy raw values into tickets.
2. **Evaluate evidence safely:** inspect within an authorized environment to distinguish real secrets, fixtures, or non-privileged codes; never test credentials against external services without authorization.
3. **Curb further exposure:** block publishing, fix code/config/log schemas, narrow permissions, or pause integrations depending on risk.
4. **If real credential exposure is possible:** coordinate with owners/security under incident procedures; revoke/rotate or disable appropriately, and assess signs of abuse.
5. **Trace copies:** repository history, artifacts, CI logs, monitoring, tickets, backups, test environments, and copies sent to providers.
6. **Root cause analysis:** why did the secret enter code/logs, which detector missed it, and which policy went unenforced?
7. **Verify remediation:** retest detectors, secret scanning, log sanitizers, and egress gates with dummy data; update inventory and retention.
8. **Record minimal evidence:** finding ID, scope, owner, actions, status, rule version, and test results; do not retain raw secrets unnecessarily.

If the candidate is merely a public file hash, close it as a false positive **after confirmation**, recording rationale and exception scope. Never suppress all alerts of that type or lower global thresholds just to "clean the dashboard."

## 18. Governance: labels, purpose, owner, and retention

An entropy finding should link to the **data inventory and processing activity**, rather than becoming a disconnected alert table:

| Metadata | Example value | Role |
| --- | --- | --- |
| `finding_id` | `ENT-EXAMPLE-001` | Identifies the detection event |
| `asset_ref` | `CONFIG-ASSET-EXAMPLE` | Traces back to asset/authorization |
| `field_path` | `app.auth.client_secret` | Pinpoints location without logging raw secret |
| `candidate_family` | `generic_token` or `hex` | Selects suitable detector/threshold |
| `signal_reasons` | `FIELD_CONTEXT`, `ENTROPY_CANDIDATE` | Explains why it was flagged |
| `estimated_entropy` | Bits/char, algorithm version | Aids calibration, not a final label |
| `classification_ref` | Policy-defined label level | Connects access and data handling |
| `activity_id` | Approved purpose | Prevents out-of-purpose use |
| `review_status` | `REVIEW_REQUIRED` | Alert processing state |
| `owner` | App/security/data team | Establishes accountability |
| `egress_impact` | CI artifact, logging, API | Identifies where exposure may occur |
| `retention_ref` | Evidence retention policy | Prevents holding secrets in scanning tools |
| `rule_version` and `evidence_ref` | Version and evidence ID | Verifies decisions when rules change |

What must be retained is **evidence of the decision**, not the sensitive value itself. Data containing secrets must remain classified by actual risk and purpose; moving an alert to `CLOSED` does not downgrade the source file.

### Illustrative policy configuration example

```yaml
detector_policy:
  name: entropy-assisted-secret-review
  version: 1
  candidate_sources:
    - config_fields
    - approved_ci_artifacts
    - authorized_data_catalog_samples

  signal_types:
    - schema_and_context
    - structured_format
    - family_specific_entropy
    - lineage

  # Minima and thresholds must be calibrated against a test corpus.
  family_examples:
    hex:
      min_length_for_entropy_hint: 24
      sample_threshold_bits_per_character: 3.5
    base64:
      min_length_for_entropy_hint: 24
      sample_threshold_bits_per_character: 4.3

  decision:
    known_secret_context: "REVIEW_REQUIRED"
    high_confidence_candidate: "LIMIT_EGRESS_AND_REVIEW"
    missing_label_or_parser_error: "REVIEW_REQUIRED"
    no_entropy_flag: "DO_NOT_ASSUME_PUBLIC"

  evidence:
    raw_candidate_in_log: false
    require_owner: true
    require_rule_version: true
    allowlist_requires_approval: true

  lifecycle:
    review_retention_ref: "SECURITY-FINDING-RETENTION"
    linked_asset_retention_ref: "ASSET-SPECIFIC-POLICY"
```

This is an **illustrative template**, not a standard configuration for a commercial scanner. Thresholds are not industry standards. Implementation requires calibrating against counting algorithms, corpora, false positives/negatives, scanner permissions, and real data conditions.

## 19. Common mistakes

1. **Using a single H threshold to decide data sensitivity.** Causes false positives on hashes/compressed files and false negatives on PII/weak passwords.
2. **Using the same threshold for hex, Base64, and Unicode.** Alphabets have different maximum entropies.
3. **Computing entropy over an entire file instead of candidates.** Secrets get diluted in large content.
4. **Ignoring sample length.** Empirical entropy on short strings causes skew.
5. **Confusing bits/character with bits/byte or cryptographic strength.** Units and objectives differ.
6. **Treating random-looking hashes or tokens as anonymous.** Mappings and linkable data can still identify individuals.
7. **Running detectors only on code repositories.** Forgets logs, CI artifacts, APIs, backups, scanned docs, DBs, OCR, and prompts.
8. **Writing raw secrets into detection reports.** Scanners create additional risk stores.
9. **Overly broad allowlists.** Overlooks real secrets merely because they sit in a test folder or look like fixtures.
10. **Confusing review state with labels.** `NO_ENTROPY_FLAG` is not `PUBLIC`.
11. **Blocking every high-entropy string without a review path.** Disrupts operations over valid UUIDs, digests, and artifacts.
12. **Believing TLS or destination masking fixes leaks.** Raw secrets already crossed the control boundary.
13. **Failing to define scanner purpose and owner.** Broadly scans or copies data without business justification.
14. **Ignoring derived paths.** OCR text, RAG chunks, caches, and debug logs retain source data after file edits/deletions.
15. **Failing to calibrate and measure drift.** Changing token formats, schemas, and document sources degrade coverage.
16. **Using entropy to judge password strength.** Strength depends on generation, guessability, and authentication controls.
17. **Failing to remediate exposed secrets.** Labeling does not replace revocation/rotation and copy-scope assessment.
18. **Not testing parser failures.** Unreadable files get treated as safe or skip review.

## 20. Practical exercise: detector for a support platform and CI

A development team manages customer support APIs, email jobs, attachments, and AI/RAG tools. They have these **synthetic** inputs:

- **A:** `api_key` field in a config file holding a predictable placeholder string.
- **B:** `checksum_sha256` field containing a long hex string from a public guide.
- **C:** HTTP `Authorization` header logged verbatim to debug logs on request timeout.
- **D:** `customers` table with `phone` and `identity_number` under a defined schema.
- **E:** Scanned PDF containing ID images; OCR produces text and a RAG index.
- **F:** CI artifact containing a long Base64 string from a public illustration image.
- **G:** Test fixture holding a long random string to test the scanner.
- **H:** Dashboard requiring only weekly ticket totals, yet ETL exports full customer records and partial logs.

### Requirements

1. Identify which cases risk **false positives/false negatives** if relying solely on entropy.
2. Sketch candidate extraction by schema/context/format for A–H.
3. Explain how to compute H, its unit, and why hex and Base64 need different thresholds/lengths.
4. Design policies at egress points: CI publish, log collector, email, BI, and RAG.
5. Propose data that should **not be collected or transmitted** to achieve minimization.
6. Build a test suite with three positive cases, three negative cases, and two indeterminate cases needing review.
7. Construct finding metadata without raw values and a remediation plan if a real secret appears in CI logs.

### Suggested answers

| Case | Assessment | Handling |
| --- | --- | --- |
| **A** | `api_key` field name is highly notable; placeholder entropy may be low | Flag/review by context; verify fixture, do not print raw value |
| **B** | Public hash can have high entropy | Inspect field + source; do not auto-treat as credential |
| **C** | Authorization header is high-risk regardless of length/entropy | Never log raw; remediate emitted logs, handle incident |
| **D** | Phone numbers and IDs can have low entropy | Use data-category detectors + schemas, labels, and proper permissions |
| **E** | OCR text still holds identifiers; RAG chunks require ACLs | Classify by source, purpose, tenant; retain lineage and delete derived copies |
| **F** | Base64 of public image can have high entropy | Identify file type/source; do not block merely for high H |
| **G** | Synthetic fixture may resemble a secret | Narrow, versioned, approved exception; still run other detectors |
| **H** | ETL exceeds statistical purpose | Export counts/aggregates only; drop raw profiles and excess logs |

**Three positive tests:** detect `client_secret` field with synthetic placeholder and route to review; block pipeline from logging Authorization headers; classify ID number fields via schema despite low entropy. **Three negative tests:** do not auto-flag public hashes, Base64 of public images, or scoped approved fixtures as secrets. **Two review tests:** unreadable PDF parser failure; novel token candidate lacking trusted format/provenance.

When a real credential is exposed in CI, restrict permissions, verify safely, revoke/rotate where appropriate, and inspect repositories, build artifacts, logs, backups, and relevant processors. Never copy credentials into tickets or reports.

## Key takeaway

**Entropy detection is a candidate-detection tool, not proof that data is a secret, safe, or anonymous.** Shannon entropy describes character distribution, yet must be weighed alongside **alphabet, length, context, and source**. A sound classification system pairs entropy with schemas, patterns, validators, lineage, and human review; handles missing info per policy rather than defaulting to `PUBLIC`. Every finding must lead to **appropriate permissions and purposes, data minimization, masking/redaction, egress controls, retention, and copy governance** across logs, backups, tests, processors, and AI/RAG. Never store raw secrets inside the detection tool itself.
