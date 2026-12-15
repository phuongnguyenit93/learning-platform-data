# Format-preserving masking

## Learning objectives

After this lesson, learners can:

- Explain **format-preserving masking**: obscuring or replacing sensitive content while keeping part of the **display shape** required by a receiving system, such as length, separator positions, or character classes.
- Distinguish **shape preservation**, **schema validation**, **semantic validity**, **checksum validity**, and **format-preserving encryption (FPE)**; never equate them with anonymity guarantees.
- Choose among **static masking, dynamic masking, redaction, synthetic data, tokenization, pseudonymization, and FPE** based on purpose, data classification, recipient, permissions, and retention.
- Evaluate residual risks when preserving **prefixes, suffixes, BIN/IIN, area codes, dates, lengths, separators, Luhn checks, uniqueness, linkability**, and rare attributes.
- Design **masking contracts** per field, action, and recipient; never open a raw-data sharing path just because the output looks like real data.
- Implement simple and safe shape-preserving masking transforms in **Java/Python**, distinguishing them from controlled valid fake-data generation and cryptography.
- Protect access paths across **APIs, UI, exports, databases, ETL/BI, logs, test/staging, OCR, AI/RAG, caches, and processors**.
- Test with **synthetic data**, covering formats, join keys, inference risk, unauthorized access, unexpected inputs, and copies.
- Record control and lifecycle evidence **without placing original raw values into audits or logs**.

This lesson belongs to the **Masking and redaction** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module covers data inventory, sensitivity labeling, purpose/sharing scope limits, masking, collection minimization, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle. **Format-preserving masking** is a useful technique to reduce exposed information when a recipient still requires a specific format, yet **is not an automatic basis permitting retention, processing, or sharing of data**.

## 1. What is format-preserving masking?

**Format-preserving masking** transforms a value so sensitive content is obscured or replaced while **a defined set of representation traits** is preserved per contract. Those traits may include:

- Total character count.
- Character count per segment.
- Hyphens, spaces, parentheses, and delimiters.
- Positions of numeric vs. alphabetic characters.
- Uppercase/lowercase conventions.
- Patterns permitted by a regular expression.
- Potentially business/checksum constraints if specifically designed.

**Preserving format** has no single universal guarantee. You must specify **which format** and **how it is verified**.

### Example with a fake non-identifying code

Suppose a simulated application uses codes:

```text
Fake source code: QRS-4827-ZX
Expected pattern: [A-Z]{3}-[0-9]{4}-[A-Z]{2}
Shape mask:       XXX-0000-XX
Redacted form:    [REDACTED]
```

- `XXX-0000-XX` preserves length and separators; letter/digit characters stay in the right positions.
- `[REDACTED]` strips the entire structure, which is usually better when the recipient **does not even need to know the format**.
- Fixed mask output **must not be relied on for uniqueness, lookups, or foreign keys**, as many original codes collapse to the same string.
- This example is **not a citizen ID, bank account, or real phone number**.

### Distinguishing purposes

| Purpose | Preferred direction | Rationale |
|---|---|---|
| Display processing status | Do not emit sensitive code | Format is unneeded |
| UI hinting "this is a 3-4-2 char code" | Shape mask with placeholders | Matches what the viewer needs |
| Report needing only counts | Aggregation | Do not emit individual codes |
| Test layout and form validation | Purpose-built synthetic fixtures | Real data unneeded |
| Business tests needing cross-table links | Consistent synthetic dataset or controlled token mapping | Fixed masks break relationships |
| Legacy system requiring formatted value domain | Evaluate appropriate tokenization/FPE and domain checks | Simple masks may fail checksums/uniqueness |
| Partner needing status only | Share status per authorization | Do not emit real or fake codes unnecessarily |
| Auth error logs | Event code, reason code, correlation ref | No need to keep credential suffixes/formats |

**Never choose masking simply because data exists to be masked.** If a task does not need a field, **omitting the field** is usually better.

## 2. "Preserving format" has many distinct layers

A requirement saying "output preserves input format" is too vague to implement and test.

| Layer | Example | What must be proven |
|---|---|---|
| **Length** | Output string has the same character count | Counted by character/code point or byte/UTF-16? |
| **Separator positions** | Keep `-` at positions 4 and 9 | Are special characters accepted? |
| **Character classes** | Digit slots remain ASCII digits, letters remain ASCII A–Z | Distinguish Unicode digits/letters |
| **Regex-compatible shape** | Matches `[A-Z]{3}-[0-9]{4}-[A-Z]{2}` | Regex is anchored and checked on output |
| **Field-level validation** | Meets length, prefix, enum, range | Specific business validator must accept it |
| **Checksum/consistency** | Passes Luhn or relevant check digit | Must compute on output, not blindly copy old checksum |
| **Cross-field consistency** | Area code matches other attributes | Record-wide consistency rules exist |
| **Uniqueness** | Two records still hold distinct codes | Fixed masks fail this |
| **Referential integrity** | Child-table keys still match | Governed mapping/tokens or synthetic data |
| **Temporal validity** | Birthdates, expiry dates respect relationships | Not merely matching `YYYY-MM-DD` |
| **Recipient/API semantics** | Receiving service handles the right code type | Valid shape does not prove correct workflow |

A mask `0000-0000` preserves "four digits – four digits" yet may be rejected by prefix, check-digit, uniqueness, or non-zero rules. **Never claim "valid" after checking regex alone.**

### "Preserving length" also requires definition

In Unicode, UTF-8 byte count, code point count, and visible grapheme count **are not always equal**. Accented characters can be encoded as precomposed characters or combining sequences. Masking by byte index or naive `substring` can slice inside multi-byte sequences, corrupting input or leaking unexpected parts.

For fields with **strictly defined ASCII formats**, validate input and output within the exact ASCII domain. For person names, addresses, or free-form Unicode text, **never blindly apply an ASCII "replace each character with X" rule**.

## 3. Distinguishing masking from format-preserving encryption

The names sound similar, yet their properties differ sharply.

| Property | Typical format-preserving masking | Format-preserving encryption (FPE) |
|---|---|---|
| Goal | Obscure/replace content while keeping some display traits | Encrypt a message within a defined format domain |
| Secret/key | May use no key; sometimes uses mapping | Relies on cryptographic keys and appropriate algorithms |
| Recovering original | Not required; placeholders are usually irreversible | Decryptable with the proper key in reversible designs |
| Uniqueness | Fixed substitution easily collides | A properly defined domain permutation preserves input distinctness under identical conditions |
| Format | May keep only length/regex | Must properly define input/output domains, radix, and constraints |
| Checksum/semantics | Not guaranteed automatically | Does not guarantee cross-domain checksums or arbitrary business rules |
| Linkage risk | Prefix/suffix/stable mappings can link | Deterministic/tweak reuse and small domains still pose risks |
| Personal data | Often still personal-related | Ciphertext still requires evaluation under threat model and key permissions |
| Anonymity conclusion | Cannot be inferred | **Cannot** be inferred |

FPE does not mean "a custom hash function outputting same-length digits." Format-preserving cryptography requires approved algorithms/implementations, key management, tweaks, value domains, structural leakage analysis, and independent testing. **Never invent custom FPE via modulo hashing or digit-by-digit substitution to protect real data.**

### An easily confused case

A requirement to "keep card number length and spaces" can be satisfied by `XXXX XXXX XXXX XXXX`. That result is **not a valid card number**, which may be desired for a UI. A legacy system demanding digits-only and a valid checksum presents a different problem. Never solve the second problem by accidentally generating numbers that look like real accounts without test-domain controls and isolation.

## 4. Threat modeling before choosing masking

Before picking a transform, determine **who reads the output, what else they know, and what they can do with the remaining format traits**.

### Potential leak vectors

- **Length:** length can disclose document type, country, or internal structure.
- **Prefix/BIN/IIN:** can suggest issuer or source data group.
- **Suffix:** "last four digits" can increase recognition and linkage when the recipient holds auxiliary data.
- **Separators/positions:** delimiter placement can distinguish identifier types.
- **Case/charset:** rare patterns help identify products or systems.
- **Deterministic output:** identical input yielding identical mask lets observers track users across events.
- **Small domains:** status codes, dates, or ranges of a few thousand values are easy to guess/enumerate.
- **Frequency:** repeated mask counts and temporal sequences can expose behavior.
- **Context:** timestamps, locations, tenants, event types, or remaining text can identify despite masked fields.
- **Mapping/key access:** recipients or operators might reverse back to raw values.
- **Differencing:** comparing masked versions against prior/later exports or other systems.

### Recipient model

| Recipient | Potential auxiliary data | Decision direction |
|---|---|---|
| Account owner | Already knows part of their own code | May show suffix if purpose/UX need and policy allows |
| Support staff | Knows ticket, email, transaction time | Masked view per assignment only; never export raw |
| Analytics vendor | Holds behavioral data and other IDs | Prefer aggregates; avoid stable identifiers |
| Log reader | Sees traces, IPs, event times, tenant | Do not log raw credentials or unnecessary suffixes |
| Test provider | Knows schema but needs no real profiles | Synthetic data not derived directly from real people |
| Broad publication | Combinable with unlimited public data | Very strict risk assessment; usually avoid record-level masking |

**Masking only reduces certain visible information**; it does not establish authority to transfer data to a new recipient.

## 5. Deciding what format parts to keep or drop

A habit of "keeping the last 4 digits" may help confirm an account, yet is not a good default for every application.

| Format part | May keep when | Should NOT keep when |
|---|---|---|
| Separators | UI or validator needs layout | It distinguishes sensitive ID types beyond purpose |
| Total length | Form/layout tests need it | Length exposes rare categories |
| Leading chars | Prefix is non-sensitive and truly needed | Prefix reveals region/issuer/group |
| Trailing digits | Authorized viewer needs visual confirmation | Logs, analytics, public exports, unneeded recipients |
| Area/region code | Delivery processing with approved purpose | Summary dashboards needing no detailed geography |
| Month/day | Period-based need exists | Combining with other fields causes singling out |
| Country code | Business flow needs it | Broad buckets suffice |
| Stable pseudonym | Approved linkage is required | Recipient need not know it is the same person across calls |
| Check digit | Target validator truly requires it | Display-only views; check digits add unnecessary precision |

A contract may demand **full masking**, preserving length without prefix, or **omitting the field**. These choices must follow purpose, permissions, and policy rather than developer preference.

## 6. Static masking, dynamic masking, and synthetic data

Three scenarios require separation:

### Static data masking

A dataset is **transformed into a new copy** for use in an approved environment, such as test/staging or a data mart. That copy still requires permissions, retention, and source/copy checks.

- Entire datasets may need **relationally consistent** transformation.
- Unique constraints, foreign keys, or valid timelines may need preservation.
- Never treat data masking as automatic authorization to copy production PII onto developer laptops.
- If masked data remains linkable/re-identifiable, it still needs commensurate protection.

### Dynamic data masking

Original values stay at the source; **views/APIs** return a masked version based on **user, role, action, purpose, and resource**.

- Viewers might see only `XXX-0000-XX`.
- Specially approved services may read needed values through a separate path.
- UI-only masking **does not protect raw responses** if the backend returns full values and the frontend hides them.
- Authorization must be enforced in backend/queries/serializers, not merely in UI component conditions.

### Synthetic data

Data generated for testing without necessarily originating from real records. Preferred when tests only require accurate **schemas, formats, fake distributions, and functional links**.

- Can be configured to satisfy validations and business relationships.
- Avoid generating near-copies of real records or using real datasets as leaking seeds.
- Test systems must never hit production SMS, email, payment, or identity endpoints.
- Synthetic data still requires evaluation if generated from real-source models/datasets: do not assume zero personal relevance automatically.

### Selection table

| Need | Preferred option |
|---|---|
| Display an entered code to a user | Permission-appropriate dynamic masking |
| Log verification activity | Do not log code; use `caseRef` and outcome |
| Test format regexes | Synthetic pattern fixtures |
| Test JOINs and uniqueness | Consistent synthetic datasets / controlled token mappings |
| BI statistics | Aggregates instead of record-level masked codes |
| Legacy compatibility requiring value domains | Evaluate specialized tokenization/FPE and test fixtures |
| Share with processors | Minimal output per recipient contract, usually without raw codes |

## 7. A masking architecture driven by source, permissions, and recipients

```mermaid
flowchart TD
  R["Request: actor, action, purpose, resource, recipient"] --> PDP{"PDP: tenant, role, relationship, label, purpose?"}
  META["Data inventory + classification + field policy"] --> PDP
  AUTH["IAM + assignment + recipient approval"] --> PDP
  PDP -- "DENY / REVIEW" --> STOP["Do not emit field or payload"]
  PDP -- "ALLOW" --> READ["Query projection / row filter at source"]
  READ --> SELECT{"Does recipient truly need the field?"}
  SELECT -- "No" --> DROP["Omit field / aggregate"]
  SELECT -- "Yes" --> MASK["Mask per field + format contract"]
  MASK --> VALID["Output schema + residual risk checks"]
  VALID --> PEP["PEP: API/UI/export/egress"]
  PEP --> REC["Recipient with separate permissions + retention"]
  PEP --> AUD["Audit metadata, no original values"]
  REC --> LIFE["Revoke, delete, reconcile copies"]
```

**Where masking happens matters.** If the API returns raw and browser JavaScript masks it afterward, raw data already traversed network/browser storage/DevTools. If an ETL loads full production tables into a warehouse and creates masked views afterward, the warehouse already holds raw. For purposes not needing raw, it is best **not to read or transfer** it.

### Enforcement points

- **Query/service:** read only permitted records/fields.
- **Masking component:** use versioned rules per field and action; ignore client-supplied `mask=false`.
- **Serializer/exporter:** never serialize source entities or nested objects outside the allowlist.
- **Gateway/egress:** verify destinations and schemas before sharing.
- **Sinks:** logs, caches, indexes, email/notifications, BI, and processors have independent controls.

## 8. Simple method: character-class substitution

When the problem is a **UI placeholder** and valid patterns are clearly described, you can replace:

- ASCII uppercase letters → `X`.
- ASCII lowercase letters → `x`.
- ASCII digits → `0`.
- Separators preserved at defined positions.
- Unexpected characters → reject or handle per policy, never passing raw through.

Example:

```text
Fake input:       QRS-4827-ZX
Mask output:      XXX-0000-XX
Input regex:      ^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$
Output regex:     ^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$
```

Pros: no keys/mappings needed; output retains no original letter/digit values per pattern. Cons: **many inputs map to one output**, no uniqueness/JOIN support; patterns still reveal structure. For high security needs or overly sensitive field structures, **fixed replacement `[REDACTED]` or field omission** may fit better.

### Do not use for free-form data

Names, addresses, messages, Unicode codes, documents, and free text lack safe fixed patterns; character-by-character substitution preserves word lengths, spaces, sentence structure, and punctuation—often enough to leak private traits. For free-form data, **source/context redaction** or excluding text from outputs is usually right.

## 9. Java example: preserving pattern for a simulated code

The Java snippet below **does not implement FPE**, does not generate real transactional data, and does not guarantee anonymity. It only ensures outputs match the pattern of a simulated code type for approved UI/testing.

```java
package example.masking;

import java.util.regex.Pattern;

public final class FormatMasker {
    // Fake test domain: AAA-1234-ZZ, ASCII only.
    private static final Pattern DEMO_CODE = Pattern.compile(
        "^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$"
    );

    private FormatMasker() {}

    public static String maskDemoCode(String value) {
        // Never include value in exceptions or logs.
        if (value == null || !DEMO_CODE.matcher(value).matches()) {
            throw new IllegalArgumentException("INVALID_DEMO_CODE_FORMAT");
        }

        StringBuilder masked = new StringBuilder(value.length());
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);

            if (c >= 'A' && c <= 'Z') {
                masked.append('X');
            } else if (c >= '0' && c <= '9') {
                masked.append('0');
            } else if (c == '-') {
                masked.append('-');
            } else {
                throw new IllegalArgumentException(
                    "UNSUPPORTED_DEMO_CODE_CHARACTER"
                );
            }
        }

        String result = masked.toString();
        if (!DEMO_CODE.matcher(result).matches()) {
            throw new IllegalStateException("MASK_CONTRACT_FAILED");
        }
        return result;
    }
}
```

Checking with fake data:

```java
// Pseudocode assertions for unit tests.
assert FormatMasker.maskDemoCode("QRS-4827-ZX")
    .equals("XXX-0000-XX");
assert FormatMasker.maskDemoCode("ABC-9130-DE")
    .equals("XXX-0000-XX");

// Two different inputs yield the same output => DO NOT use as unique key.
```

### Important limitations

1. The regex describes a narrow **demo** domain, not a national standard or real system format.
2. `value.length()` counts UTF-16 code units in Java; this domain accepts ASCII only, avoiding grapheme issues.
3. Outputs keep shape yet **lack uniqueness**.
4. Provides neither reversible mapping nor encryption.
5. Does not establish whether the field should be returned to the recipient; evaluate policy before calling.
6. Does not solve multi-field consistency or check digits.
7. Error messages do not echo input, though callers must also refrain from printing raw requests in exception handlers.

If outputs are used for verification checks or distinguishing users, fixed masks cannot fulfill the function. Reanalyze requirements rather than "quick-fixing" by leaking unauthorized secret portions.

## 10. Python: schema-driven transform and output check

A Python version aiding simple test writing:

```python
import re

DEMO_PATTERN = re.compile(r"[A-Z]{3}-[0-9]{4}-[A-Z]{2}", re.ASCII)

def mask_demo_code(value: str) -> str:
    # For synthetic demo codes only, not FPE.
    if not isinstance(value, str) or DEMO_PATTERN.fullmatch(value) is None:
        raise ValueError("INVALID_DEMO_CODE_FORMAT")

    output = "".join(
        "X" if "A" <= char <= "Z" else
        "0" if "0" <= char <= "9" else
        "-" for char in value
    )

    if DEMO_PATTERN.fullmatch(output) is None:
        raise RuntimeError("MASK_CONTRACT_FAILED")

    return output

assert mask_demo_code("QRS-4827-ZX") == "XXX-0000-XX"
assert mask_demo_code("ABC-9130-DE") == "XXX-0000-XX"
assert len(mask_demo_code("QRS-4827-ZX")) == len("QRS-4827-ZX")
```

Note that `else "-"` is safe only because **the regex rejected every character other than `-`** at separator positions. If the regex is widened to allow more characters, update the mapping and tests accordingly; never silently turn an unexpected character into a hyphen and mask a bug. For Unicode inputs or control characters, policy must decide rejection or normalization before masking, without letting raw data enter error logs.

### Do not build a "mask anything" library using character regexes

Domains such as dates, country codes, account numbers, or addresses have validity constraints far beyond character classes. **A generic domain-ignorant function** can corrupt semantics or leak attributes needing protection. Designing rules per **field/schema/version** is far more reliable.

## 11. Preserving shape does not guarantee valid checksums

Many codes use **check digits/checksums** to catch entry errors. Fields may require:

- A specific length.
- Accepted prefixes.
- ASCII digit sets.
- A check digit computed from remaining digits.
- Values outside reserved or blocked ranges.
- Consistency with type, region, date, or business status.

A mask of all zeros may **match a regex** yet fail checksum or prefix checks. Conversely, a code passing a checksum **does not mean** it is a real account, authorized for use, or safe test data.

### Testing levels

```text
Shape check    -> Letters/digits/separators/length right?
Syntax check   -> Accepted by regex/schema validator?
Domain check   -> Prefix/range/checksum/country/issuer valid?
Business check -> Consistent with record, state, tenant, timeline?
Safety check   -> Doesn't collide with real data/trigger real products?
Privacy check  -> Linkability/inference/recipient risks?
```

**Do not write generators producing real-looking IDs with valid checksums just to "test conveniently" on production systems.** When an integration requires valid values, prefer **test credentials, sandbox prefixes, reserved namespaces, and vendor-published fixtures**, with clear isolation and permissions.

### When business-valid formats are mandatory

Clarify what "valid format" includes:
1. Accepted by parsers/serializers.
2. Accepted by application validators.
3. Referential integrity remains intact.
4. Triggers no real transactions or real notifications.
5. Cannot be unauthorizedly identified or linked to real individuals.
6. Retention/cleanup and test access zones are defined.

Without proving these, never label a dataset "safe for testing" merely because it was masked.

## 12. Consistency, uniqueness, and join keys

A system spans multiple tables:

```text
customers(customer_ref, contact_code)
orders(order_ref, customer_ref)
tickets(ticket_ref, customer_ref)
```

Using `XXX-0000-XX` for **every contact code** breaks JOINs on contact codes. Conversely, keeping real `customer_ref` or generating stable tokens from real data leaves the test dataset linkable to real people.

### Differing requirements

| Requirement | Satisfied by placeholder masks? | Recommendation |
|---|---|---|
| UI displaying only character positions | Yes | Static placeholder |
| Testing char types/length | Yes, if pattern aligns | Synthetic tests |
| Column uniqueness | Usually no | Synthetic generator/mapping |
| Cross-table JOINs | Not with fixed masks | Consistent synthetic data or token vault |
| Searching by last4 | Requires evaluation | Usually avoid giving last4 to unneeded viewers |
| Deterministic repeatability | Only with defined mapping rules | Assess linkage/re-identification |
| Controlled reversibility | Not with placeholders | Dedicated token vault/FPE design |
| Absolute anonymity | Never assume automatically | Separate threat model/risk review |

### Rules for relational test data

- Generate **synthetic primary keys** in a dedicated test domain.
- Update all corresponding foreign keys using the same controlled mapping.
- Never keep production email/phone in hidden columns to patch JOIN failures.
- Never send raw IDs/mappings to broad-access test environments.
- When relying on production snapshots, require approvals, transformation pipelines, residual-risk reviews, and separate retention.
- Never treat **stable HMAC/email hashes** as proof of anonymity.

Especially in multi-tenant systems, mappings and join keys must not cause **cross-tenant collisions or expose relationships** outside permitted scope.

## 13. Deterministic masking and small value-domain limits

A **deterministic** transform produces the same output for the same input in a given context. That aids synchronization yet raises **linkability**.

For instance, if the same token appears across support, orders, BI, and logs, someone viewing multiple systems can stitch a customer's activity together without seeing their name. If the input domain contains only a few thousand values, guessing or enumerating is cheap.

### Common mistakes

- **Hashing then taking modulo** to produce same-length digit strings and calling it FPE. This suffers collisions, bias, and lacks equivalent cryptographic guarantees.
- **Keeping clear prefixes** that disclose groups/issuers/tenants.
- **Using a single company-wide fixed seed** so every test dataset shares identical pseudonyms.
- **Letting every service look up token → raw**, negating tokenization's access reduction.
- **Forgetting domain separation/tweaks** and key policies when context isolation is needed.
- **Ignoring small value domains**: FPE does not add entropy to the original input.
- **Not versioning mappings/algorithms**, making safe reconciliation between old and new outputs impossible.

### When is a reversible format-preserving transform warranted?

Only when there is an approved need to **recover the original** in a specific workflow. In that case, you need:

- Estimation of the data domain and attack surface.
- Controls over who may encrypt, decrypt, and query mappings.
- Evaluated libraries/protocols rather than homegrown crypto.
- Key management, rotation, tweak/context, and separation by tenant/purpose.
- Audits of decrypt/lookup calls, rate limits, and brute-force assessment.
- Retention for ciphertexts, keys, token vaults, caches, and backups.
- Verification that ciphertexts fit recipient domain and semantic needs.
- Export restrictions ensuring recipients lack keys or raw data unless authorized.

**Reversible masking is not an anonymity guarantee:** while permissions or keys exist to recover values, data remains linkable to individuals.

## 14. Tokenization vaults and lookup controls

Tokenization replaces values with tokens matching the target field's pattern while a separate system stores the mapping.

```mermaid
flowchart TD
  SRC["Source holding sensitive data"] --> POL{"Purpose + field + action permitted?"}
  POL -- "No" --> DROP["Do not tokenize/do not emit field"]
  POL -- "Yes" --> VAULT["Token service per domain + namespace"]
  VAULT --> TOKEN["Contract-compliant token for approved system"]
  TOKEN --> APP["Recipient / application without raw"]
  APP --> LOOKUP{"Lookup needed and authorized?"}
  LOOKUP -- "No" --> DENY["Deny"]
  LOOKUP -- "Yes" --> VAULT
  VAULT --> AUD["Audit lookup metadata"]
  VAULT --> RET["Mapping/keys/backup retention"]
```

### Required controls

- **Separate token-creation and raw-lookup permissions**.
- Use appropriate namespaces/tenants/purposes.
- Never send mappings to BI/tests/logs or clients.
- Token formats must exclude direct IDs, secrets, or unnecessary metadata.
- Control collisions, uniqueness, reserved values, lifecycle, and key rotation.
- Prevent token-lookup endpoints from acting as **oracles** confirming whether a person/code exists.
- Enforce rate limiting and record-level permissions, not generic roles alone.
- Log audit metadata on detokenization without logging raw values.
- Dispose of mappings/backups when purpose ends or on valid requests.

A token vault helps **limit where raw is needed**, yet creates another asset to govern. Storing pattern-matched tokens can mislead readers into thinking they are real codes; clear metadata and boundaries prevent tokens from entering unauthorized production flows.

## 15. Choosing controls by field type

### Phone numbers

Keeping prefixes or suffixes can reveal regions/carriers or help recognize the same person. If the UI only needs to indicate "phone present," showing **`Verified contact number on file`** can beat a string of asterisks. If an owner confirmation screen needs a few trailing digits, check permissions and necessity.

**Never use callable fake numbers** in test/staging; use sandboxes, carrier-approved reserved numbers, or block real outbound channels.

### Emails

Replacing characters while keeping `@domain` can reveal rare organizations/agencies. Preserving full domains is a sharing decision with risk; even `x***@example.test` can point to the same person with context.

If only presence verification is needed, return a boolean/status. For email validation testing, use synthetic addresses on appropriate reserved test domains without emailing the public Internet.

### Accounts/cards/payment details

Preserving formats with valid checksums can cause other systems to treat fake numbers as real. Never build a "Luhn-valid" generator for production payment gateways; use provider test credentials/fixtures and test isolation. In logs, **never write card numbers or credentials merely because they were masked**. Suffix display rules must follow necessity, policy, and applicable sector requirements.

### Identity/document numbers

Structure, length, prefixes, or embedded dates can carry sensitive details. Evaluate legal/operational rules in scope; never assume keeping prefixes is allowed. If a processor only needs `verificationStatus`, drop the entire identifier field from payloads.

### Birthdates, timestamps, locations

`YYYY-MM-DD` is a pattern, yet dates must remain valid and combining them with region/gender/occupation can re-identify individuals. Use age bands/months/quarters when exact dates are unneeded. **Generalization/aggregation** usually fits better than digit-by-digit format-preserving substitution.

### Asset codes, order IDs, and internal identifiers

Not every ID is harmless. An identifier may encode tenant, timestamp, sequence, region, or customer; sending a masked ID can still reveal which system owns the data. Use **opaque references** and need-to-know lookup permissions when business identifiers are required.

## 16. Field-level policy and data-viewing permissions

Output formatting must tie to permission decisions, not hard-coded per field.

| Role/destination (simulated) | Action | Expected output |
|---|---|---|
| User unrelated to record | Read | Do not return field/record |
| Support agent assigned to case | Read status | `verificationStatus`; code may be unneeded |
| Account owner confirming a code | Read masked | Masked per purpose; step-up if policy requires |
| Authorized reviewer | Review restricted evidence | Separate access path, audited, no raw logs |
| BI team | Aggregate | Approved statistical metrics |
| Status-only vendor | Receive webhook | Status field, opaque request reference if needed |
| Test engineer | Validate pattern | Synthetic fixtures |
| Observability collector | Ingest technical logs | Event codes, timings, no sensitive IDs |

Granting `read_masked` does not grant `read_raw`, `export_original`, `share_link`, or `detokenize`. Using masked outputs in UI does not permit **bulk exporting** an entire tenant.

### Do not trust clients requesting `masked=false`

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "includeRawIdentifier": true,
  "purpose": "debug"
}
```

Fields like `includeRawIdentifier` or client-supplied `purpose` are **requests**, not proof of permission. The backend must resolve subject, tenant, relationship, purpose, and policy from trusted sources. When policies/classifications are missing, never fall back to returning raw.

## 17. Dynamic masking in UI, API, and database

### Wrong: hiding only on the frontend

```mermaid
flowchart LR
  DB["DB holds raw"] --> API["API returns raw JSON"]
  API --> DEV["Browser network/devtools sees raw"]
  DEV --> UI["UI replaces with XXX-0000-XX"]
  DEV --> CACHE["Browser cache/extensions/analytics"]
```

Once sensitive data reaches the browser, UI masking does not protect against users inspecting responses. Use **server-side authorization and projection**, returning masked values in API responses when recipients are permitted only masked views.

### Querying at the source

- Enforce **row/tenant/record** scope before returning results.
- Never `SELECT *` and serialize broad entities for recipients needing only a few fields.
- DB/view masking can help some architectures; inspect **other query privileges, backups, replication, and audit/query logs**.
- Database masking features often alter query output by role without altering stored values.
- Avoid ORM `toString()` or debug logs printing raw entities.
- If a service must read raw to transform it, that service needs matching **need-to-know, memory/logging hygiene, and secret handling**.

### Masking placement in the pipeline

| Location | Advantage | Risk |
|---|---|---|
| Backend query/view | Prevents raw from entering responses | Other query roles or admin bypasses |
| Service mapper/DTO | Policy per recipient and workflow | Raw entity entered process; logging/caching must be controlled |
| Serializer | Blocks out-of-contract fields when properly configured | Alternate serializers, fallbacks, nested objects may slip |
| API gateway | Common egress control layer | Often lacks full source/field/purpose context |
| Frontend | UX presentation support | Too late if API already sent raw |
| BI/dashboard | Role-based display | Warehouse may still hold full source |
| Collector/log viewer | Masks on view | Raw may already sit in backend logs |

It is best to **combine layers**, starting by neither reading nor emitting unneeded fields.

## 18. Format-preserving masking in ETL/BI

ETLs often demand schema compatibility between source and target systems. That tempts teams into **moving full production tables after masking**.

### Risks

- ETLs may write raw to staging before transforming.
- Data warehouses receive masked IDs alongside other direct identifiers in hidden columns.
- Stable masks across tables enable tracking users.
- Fixed masks break uniqueness, JOIN accuracy, and statistical distributions.
- Prefixes, regions, and event times still expose rare individuals.
- Snapshots/source backups still hold raw.
- Ad-hoc BI queries, small groups, and differencing enable inference.
- Analytics teams may open exports to new recipients without review.

### Design direction

1. Determine whether reports need **individual-level rows or aggregates only**.
2. Extract only needed fields/records, at the source when possible.
3. For schema testing, prefer synthetic datasets.
4. If joins are needed, use scoped, permissioned mappings or synthetic relational IDs.
5. Prohibit bringing raw keys/mappings into data marts outside purpose.
6. Verify shape **and semantic/business constraints** of target data.
7. Set retention for staging, masked outputs, logs, backups, and exported files.
8. Require contracts for new recipients; never assume masked data is public.
9. Monitor schema drift and source classification changes.
10. If BI needs only statistics, stick to aggregates rather than record-level pseudonyms.

### Minimization-oriented SQL example

```sql
-- Simulated query: report needs counts only, no raw identifiers.
SELECT
    report_month,
    broad_case_category,
    COUNT(*) AS case_count
FROM approved_case_activity
WHERE tenant_scope = :authorized_scope
  AND report_month BETWEEN :start_month AND :end_month
GROUP BY report_month, broad_case_category;
```

The output reduces exposed statistics, yet **is not automatically anonymous** if groups are tiny or multiple reports can be queried/combined. Review disclosure risk appropriately.

## 19. Format-preserving masking for test/staging

Testing often needs data **resembling real structures**, without any automatic justification to use real personal data.

### What do test suites actually need?

| Test type | Needs format? | Needs raw production? |
|---|---|---|
| Code input form display | Yes | No |
| Regex/length validation | Yes | No |
| Error message checks | Yes, valid/invalid cases | No |
| Uniqueness and FK tests | Consistent relationships | No; well-designed synthetic suffices |
| Legacy parser tests | Supported domain patterns | No, if sandbox/test fixtures exist |
| Load/performance | Realistic size/complexity distributions | Not necessarily |
| Duplicate detection tests | Purpose-built synthetic scenarios | No real profiles needed |
| Privacy incident flow tests | Fake canaries | No real credentials needed |
| External vendor API tests | Test endpoints and test identities | Never use production recipients/credentials |
| Rare-group report tests | Synthetic data with edge groups | No real records needed |

### Synthetic datasets must not trigger unintended channels

- Never use reachable real emails/phones without sandboxes.
- Never use financial card/ID numbers that production systems might process as real.
- Never grant production API keys to test jobs.
- Configure email/SMS/payment/provider sinks in test environments.
- Never use "anonymized" as an excuse to skip reviewing a production snapshot.
- Never log full production before/after values during transformation or testing.

### Data utility vs. privacy trade-off

Overly simple transforms collapse unique columns into identical values, ruining tests. Preserving too many prefixes/suffixes/original links raises linkability. The answer is not "mask less carelessly," but **crafting dedicated test fixtures per required invariant**, processing real copies only with clear purpose and authorization.

## 20. Masked outputs still require classification and retention

A format-preserving output can retain:

- Quasi-identifiers (length, prefix, time, region).
- Stable pseudonyms.
- Sensitive details in other fields.
- Mappings/keys enabling raw lookups.
- Source lineage linking to individuals.
- Derived attributes, behaviors, or membership.
- Third-party personal data in free text.

Therefore, never auto-downgrade `RESTRICTED` to `PUBLIC`. Classification decisions must evaluate **residual risk, purpose, recipient, re-identification potential, and mapping/key protection**.

### Four separate lifecycles

1. **Raw source:** retained per operational purpose/obligation.
2. **Masked/tokenized output:** separate purpose/recipient/retention and usage limits.
3. **Mapping/keys/vault:** sensitive assets with lookup permissions, key rotation, backups, and separate expiration.
4. **Operational copies:** logs, queues, caches, exports, indexes, backups, processor copies.

Deleting masked copies does not delete the source; deleting the source does not delete downloaded outputs; deleting mappings does not prove outputs are anonymous if quasi-identifiers or other mappings/keys remain.

## 21. API responses and recipient-scoped sharing contracts

A recipient needing a verification result may not need any masked identifier at all.

### Excess payload

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "maskedIdentityCode": "XXX-0000-XX",
  "maskedPhone": "000-000-0000",
  "documentType": "RARE_DOCUMENT_CLASS",
  "rawDocumentRef": "RESTRICTED-DOC-EXAMPLE"
}
```

Even when masked, `documentType`, `rawDocumentRef`, or the mere presence of an identifier may exceed the recipient's need.

### More minimal payload

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED"
}
```

`requestRef` remains a linkable reference. Recipients require a contract covering purpose, permissions, retention, copies, field sets, and handling upon source updates/deletions. **Masking is a field-level transform, not a substitute for transfer minimization or external sharing controls.**

### Recommendations by sharing channel

- **Internal support view:** masked representation only when genuinely needed and properly case-assigned.
- **Partner webhook:** status and opaque reference; avoid sending masked codes if unneeded.
- **Email/SMS:** information sufficient for verified recipients, avoiding out-of-purpose prefixes/suffixes.
- **CSV/PDF export:** field allowlists, hidden sheet/text layer/metadata checks; recipient approval.
- **Public dashboard:** aggregates and disclosure risk reviews, not merely per-record masking.

## 22. Log redaction: keeping format in logs may be unnecessary

A logger might try writing `XXXX-XXXX-1234` for "easy debugging." Yet **a log line is already linkable** via trace ID, IP, timestamp, and actor. If you only need to know whether an operation succeeded or failed, omit masked codes too.

### Better event

```json
{
  "event": "identity_format_validation",
  "outcome": "FAILED",
  "reasonCode": "INVALID_PATTERN",
  "fieldCode": "DEMO_IDENTIFIER",
  "correlationId": "CORR-EXAMPLE-107"
}
```

Avoid:

```text
log.warn("Invalid identifier: {}", rawIdentifier)
log.info("Masked identifier for debugging: {}", maskedLastFour)
log.error("Request={} response={}", request, response)
```

Logging pipelines also include **MDC, SQL bind parameter capture, HTTP access logs, tracing attributes, APM agents, DLQs, and crash reports**. Masking only an application DTO does not sanitize those paths.

### Principles

- **Never log raw credentials/secrets** or save suffixes just because you can.
- Use event codes, field codes, validation error codes, safe source refs, and timestamps.
- If investigation is needed, access sources via restricted workflows instead of enabling broad raw logging.
- Audit masking policy/decisions without storing old/new raw fields.
- Protect log storage/retention/processors like any other sensitive asset.

## 23. OCR, images, free text, and format-preserving masking

The earlier examples assumed cleanly structured formatted fields. For **OCR, documents, images, audio, and free text**, preserving too much format leaks significant details.

### Scenarios

- **OCR text:** replacing digits with 0 while keeping positions, lengths, field labels, and layout can reveal document structure.
- **PDFs:** drawing covering boxes or swapping fake chars while text layers/revisions/attachments remain raw.
- **Images:** masking a region while EXIF, background cues, QR codes, or other areas stay identifiable.
- **Free text:** replacing letters with X while preserving word lengths, punctuation, and rare event sequences.
- **Audio/video:** replacing names in transcripts does not remove voices, faces, or audio sources.
- **JSON blobs:** nested fields may hold raw values outside field-recognition rules.

### When is full redaction better?

Without a business need to preserve structure, **complete omission/removal** of content or emitting only status codes is safer. For documents released externally, verify outputs stripped **text layers, metadata, embedded objects, thumbnails, and caches** properly—not just rendered pixels.

**"Format-preserving" on a PDF page does not mean the PDF is safely redacted.** Those are two independent layers.

## 24. AI/RAG/embeddings: do not treat masking as the final shield

An AI app might mask inputs when building prompts or search docs, yet must still check **permissions and purpose before retrieval**.

### Risk points

- Retrieval pulls chunks from another tenant and masks afterward → data already crossed boundaries into process/model.
- Masking identifiers directly while leaving rare event descriptions intact in text.
- Prompt templates embedding raw entities alongside masked fields.
- Provider logging/tracing storing raw prompts prior to masking.
- Embeddings retain source linkability; never automatically anonymous.
- Caches sharing one masked ID key across multiple tenants.
- Model tool calls passing `includeRaw=true` and bypassing rules.
- Outputs with citations/titles exposing original names or metadata.
- Exports from AI workflows retaining an unmasked hidden field.

### Better design

1. Resolve **caller, purpose, tenant, resource ACL, and action**.
2. Retrieve only permitted documents/chunks.
3. Project fields before building prompts; drop unneeded fields.
4. Apply masking/redaction per contract if partial formatting is genuinely needed.
5. Inspect outputs/citations and destinations/providers.
6. Never log prompts/chunks/raw tool responses by default.
7. Attach source lineage, version, retention, and cache/index invalidation/deletion.
8. Review providers, subprocessors, and input use for training/eval as separate purposes.
9. When sources change/delete, evaluate derived copies; never promise masking made everything anonymous.

For instance, a chatbot needing only `verificationStatus` should call an authorized status API rather than **sending masked document codes into the model**.

## 25. Masking policy by field and purpose

A policy should specify:

- Source asset, field ID, type, and classification.
- Permitted purpose and action.
- Recipient/role and tenant/compartment.
- Format traits preserved and parts required to be obscured.
- Conditions for **omit/redact** instead of mask.
- Whether validity/checksums/uniqueness are required.
- Whether outputs need reversibility or cross-row consistency.
- Output format/schema and source version.
- Mitigations for linkage/re-identification risks.
- Logging/egress/retention and copies.
- Owner, approver, policy version, tests, and review triggers.

### Illustrative YAML for a fake code

```yaml
format_preserving_masking_policy:
  policy_id: MASK-DEMO-CODE-EXAMPLE-V1
  state: DRAFT_FOR_REVIEW
  owner_role: support-data-owner
  processing_activity_ref: ACT-SUPPORT-CASE-STATUS
  purpose_ref: show_authorized_code_shape

  source:
    asset_ref: DEMO-CASE-RECORDS
    field_ref: demo_code
    classification_ref: RESTRICTED-CASE-METADATA
    source_of_truth_ref: APPROVED-CASE-SERVICE

  subject_and_scope:
    required_action: read_masked_code_shape
    require_tenant_scope: true
    require_case_relationship: true
    allowed_audience:
      - authorized_case_support_view
    cross_tenant_transfer: forbidden

  output:
    transformation: non_reversible_fixed_placeholder
    input_pattern: "^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$"
    output_pattern: "^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$"
    mask_letters_as: X
    mask_digits_as: "0"
    preserve_separators: true
    preserve_prefix: false
    preserve_suffix: false
    preserve_source_uniqueness: false
    do_not_use_as_lookup_key: true
    unknown_fields: reject
    invalid_source_format: omit_and_flag_metadata_only

  alternatives:
    recipient_does_not_need_field: omit
    logging_context: omit
    high_risk_external_release: deny_or_review
    test_dataset: use_synthetic_fixtures

  privacy:
    raw_values_in_logs: false
    source_retention_ref: CASE-SOURCE-RETENTION
    masked_output_retention_ref: MASKED-VIEW-CACHE-RETENTION
    mapping_required: false
    recipient_sharing_review_required: true

  governance:
    policy_version: 1
    reviewer_role: privacy-and-data-governance
    approval_ref: null
    unit_test_ref: null
    egress_test_ref: null
```

**This is a learning sample policy, not executable syntax for Spring Boot or any masking engine.** `DRAFT_FOR_REVIEW` and `approval_ref: null` mean **unapproved**—never infer production deployment is authorized. Sample strings are not real identifier standards.

### Never treat configuration values as proof

Declaring `preserve_suffix: false` means little if another serializer or logger still emits `last4`. Test **final payloads at every egress path**. Likewise, `raw_values_in_logs: false` holds only when producers/SDKs/collectors are configured and verified.

## 26. Output contracts and API validation

A JSON Schema validates the masked field's shape, yet does not verify who may receive that field.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "MaskedCaseDemoView",
  "type": "object",
  "additionalProperties": false,
  "required": ["caseRef", "demoCodeMasked"],
  "properties": {
    "caseRef": {
      "type": "string",
      "maxLength": 64
    },
    "demoCodeMasked": {
      "type": "string",
      "pattern": "^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$",
      "maxLength": 11
    }
  }
}
```

Output:

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "demoCodeMasked": "XXX-0000-XX"
}
```

**Testing must confirm:**

1. Output format is preserved at the chosen level.
2. No raw values or prohibited suffixes/prefixes remain.
3. No extra fields appear in nested responses/error paths.
4. Caller matches tenant/case/action/purpose.
5. When callers do not need the field, the API **omits** it instead of returning needless masked strings.
6. Response caches are never shared across users/tenants.
7. Exports, logs, APM, and webhooks do not use a different raw serializer.
8. Retention/recipients and source lineage are preserved.

`additionalProperties: false` works only if the JSON Schema is **actively enforced**; it does not replace source-level authorization, prevent IDOR, or stop leaks in another API.

## 27. When policies or formats change

A schema may evolve from `AAA-1234-ZZ` to `AAA-123456-ZZ`, or business owners may add a sensitive field.

### Change process

1. Identify owner, purpose, field classification, and new format specification.
2. Check whether recipients **still need the field** or if it can be dropped.
3. Version the policy/masking contract and output schema.
4. Update input/output specs, separator handling, validators, and test fixtures.
5. Check character lengths, Unicode, invalid values, null/empty, and edge cases.
6. Check impact on uniqueness, FKs, BI, UI layouts, and consumers.
7. Test masking across error paths, exports, logs, and test data.
8. Review residual disclosure risk: does the new format expose prefixes or dates?
9. Roll out under control; block unknown formats lacking rules.
10. Handle stale caches/outputs and alert on policy drift.
11. Audit policy version/approver without storing raw values.
12. Reconcile recipients, backups, and processors holding legacy data.

### Never fall back to raw

```text
BAD:
  if format_known:
      return mask(value)
  else:
      return value  # leaks data when new schema arrives
```

Replace with:

```text
SAFER:
  if format_known AND authorization_allowed:
      return mask(value)
  if policy_requires_field_but_format_unknown:
      return omit_field_and_raise_metadata_alert
  return omit_field
```

Real policies may return `DENY/REVIEW` for the entire request when safe contracts cannot be met. Never print raw values inside "unsupported format" messages.

## 28. Residual risk assessment after masking

A masked view preserving only format can still enable:

- **Singling out:** rare values/events isolating an individual.
- **Linkability:** stable masks repeating across systems or exports.
- **Inference:** prefixes, lengths, geography/dates, and unmasked fields revealing info.
- **Membership:** codes or patterns indicating someone belongs to a sensitive group.
- **Enumeration:** trying every value in a small domain.
- **Re-identification:** joining masked data with public sources, logs, or vendor copies.
- **Unauthorized access:** an unauthorized account still harvesting thousands of masked rows.
- **Secondary use:** outputs used for training/marketing lacking separate purpose.

### Risk matrix

| Hazard | Example | Supplemental control |
|---|---|---|
| Prefix leaks issuer | Keeping first three chars tied to org | Drop prefix unless needed |
| Suffix enables linkage | Many events share last4 | Mask fully or omit from logs |
| Small-group aggregates | Single-person bucket | Suppression/aggregation review |
| Stable token across tenants | Token links activities | Scoped tokenization design and access limits |
| Lookup oracle | API confirms whether token exists | Authorization, rate limits, response disclosure policy |
| Exposed mapping/key | Uncontrolled detokenization | Key/vault IAM, audits, rotation |
| Schema drift | New field goes unmasked | Default deny/omit, contract tests |
| Raw at recipient | ETL moves source before masking | Project/mask before trust boundary |
| Backup/restore | Old raw data resurrected | Current policy and deletion reconciliation |
| File metadata | Hidden sheets/text layers retain raw | Inspect real outputs, not just UI |
| New recipient | Output shared publicly | Recipient/purpose review prior to egress |

Never call outputs "anonymous" or `PUBLIC` without an **independent context-appropriate assessment**; format-preserving masking creates no default legal guarantee.

## 29. Auditing masking: proving rules without storing raw values

An audit event for emitting masked data typically needs only:

```yaml
masking_audit_event:
  event_id: MASK-EVENT-EXAMPLE-001
  occurred_at: "2026-11-30T09:30:00+07:00"

  source:
    asset_ref: CASE-EXAMPLE-104
    field_ref: demo_code
    source_version: 8
    classification_ref: RESTRICTED-CASE-METADATA

  request:
    actor_ref: SUPPORT-AGENT-EXAMPLE-02
    action: read_masked_code_shape
    tenant_ref: TENANT-EXAMPLE-A
    purpose_ref: ACT-SUPPORT-CASE-STATUS

  decision:
    policy_ref: MASK-DEMO-CODE-EXAMPLE-V1
    policy_version: 1
    result: ALLOW_MASKED
    output_contract_ref: MASKED-CASE-VIEW-V1

  delivery:
    recipient_ref: AUTHORIZED-CASE-UI
    event_outcome: RESPONSE_PREPARED
    downstream_copies_state: NOT_APPLICABLE_TO_THIS_EVENT

  privacy:
    raw_input_logged: false
    masked_value_logged: false
    audit_retention_policy_ref: MASKING-AUDIT-RETENTION
```

`RESPONSE_PREPARED` **does not prove the recipient received it**; and logging `raw_input_logged: false` does not replace real testing. Audits should record **field ref, policy, decision, owner, action, source version, output contract, and outcome** rather than duplicating old/new raw and masked values unnecessarily.

### When audits need to trace back a decision

Store references to sources or evidence stores with matching permissions, retention, and integrity. Never push originals onto event buses or SIEMs just to explain decisions later. Traceability IDs can still link data and require access controls.

## 30. Retention, deletion, and restores for masked copies

Masking can create additional **output assets**:

- Test/staging snapshots.
- Caches of masked UI views.
- CSV/PDF exports or reports.
- Events/webhooks and DLQs.
- BI materialized views.
- Search indexes or RAG chunks.
- Token mappings, key vaults, and backups.
- Logs, traces, incident tickets, and observability vendors.
- Copies at processors or subprocessors.

### Never assume masked copies are harmless

Datasets with stable tokens or quasi-identifiers need separate retention/ACLs. Placeholder-masked copies may carry lower risk yet still contain sensitive business or other fields.

### When the source expires retention

1. Identify source assets and output versions via lineage.
2. Check retention obligations, holds, and remaining purposes.
3. Delete/restrict sources per policy; never keep raw merely because masked outputs exist.
4. Handle token vaults/mappings/keys under separate purpose/retention.
5. Invalidate dependent caches, indexes, RAG, and reports.
6. Reconcile files, logs, exports, processors, and backups as feasible.
7. Record verified scope; never claim everything deleted while items remain pending.
8. When restoring old snapshots, reapply classification/access/deletion decisions **before serving**.

**Revocation and deletion differ:** revoking permission to view masked values does not erase already-downloaded copies. Understand what recipients may have saved and which workflows apply.

## 31. Testing format-preserving masking

A strong test suite checks **formats, non-disclosure of content, business behavior, and permissions** using synthetic data.

### Test matrix

| Test case | Expected result |
|---|---|
| Input `QRS-4827-ZX`, demo schema | Output `XXX-0000-XX` |
| Two different inputs | May produce same mask; never use mask as unique key |
| Format mismatch | Omit/deny/review per policy; never echo input |
| Null/empty | Explicit handling rule; never fall back to raw |
| Lowercase in uppercase-only field | Validator rejects or normalizes per approved rule |
| Unicode digits/accented letters | Never silently apply ASCII regex and pass raw through |
| Very long strings | Length bounded, no excessive CPU/memory |
| Misplaced separators | Rejected/omitted |
| Sensitive prefix | Prefix dropped when no purpose exists |
| Secret last4 in logs | No raw/suffix logged if logs need neither |
| Mask passes regex yet fails checksum | Tests distinguish syntax from domain validity |
| Fixed mask on `UNIQUE` column | Test catches collisions |
| JOIN via masked foreign key | Test catches broken consistency; use synthetic mapping |
| Stable token across tenants A/B | Test evaluates linkability and scope |
| User lacks role/assignment | Neither masked field nor record returned |
| Tenant A requests tenant B record | `DENY`, no existence/metadata leak |
| `read_masked` role requests raw export | `DENY` at API/worker |
| Client sends `includeRawIdentifier=true` | Grants no permission |
| New schema field `identityText` | Output contract blocks excess field |
| DTO masked while mapper logs raw entity | Logging test fails |
| Frontend masks while API returns raw | Integration test fails |
| DB masking view leaves `SELECT` raw open | Permissions and bypass tests catch it |
| BI needs only `COUNT` yet keeps stable tokens | Reviewed; prefer aggregates |
| ETL staging stores raw before masking | Lineage/copy-policy test catches it |
| Nested JSON holds another raw ID | Schema/content validation catches it |
| PDF draws cover while text layer stays | Blocked from release; redaction validation fails |
| CSV export has hidden sheet/raw metadata | Blocked from release |
| Processor receives masked code outside purpose | Egress contract blocks field |
| RAG retrieves unauthorized chunk | Blocked before prompt, not masked post-retrieval |
| AI provider logs keep raw prompt | Connector/provider config test catches and reconciles |
| Mapping lookup with wrong action | `DENY`; metadata audited |
| Key rotation shifts format out of contract | Version/change tests and backward compatibility |
| Source label upgraded | Output grants and caches re-evaluated |
| Backup restore holds pre-mask raw | Current policy reapplied before serving |
| Source retention expires while test snapshot stays | Cleanup/reconciliation with owner/policy |
| Debug exception prints raw value | Input not logged; metadata-only error |

### Testing across four layers

1. **Transformation unit tests:** input/output patterns, lengths, character classes, exceptions, and collisions.
2. **Authorization/API tests:** subject, role, tenant, purpose, resource/action, and response schemas.
3. **Pipeline/recipient tests:** ETL, files, logs, webhooks, caches, processors, RAG, and all sinks.
4. **Lifecycle tests:** source changes, retention, revocation, backup restores, and copy reconciliation.

A unit test `masked.matches(regex)` cannot prove data is no longer personally linkable or unrecoverable.

## 32. Property-based tests with synthetic data

For simple format domains, generate many fake inputs to verify:

- Output length is exact.
- Character classes align at letter/digit/separator positions.
- Output does not contain raw input.
- No exception messages log input.
- Valid inputs never yield invalid outputs.
- Invalid inputs never fall back to raw.
- No unexpected locale-dependent behavior shifts.

### Pseudocode assertions

```text
GIVEN generated synthetic inputs matching AAA-9999-AA
WHEN mask_demo_code is called
THEN every output matches ^[A-Z]{3}-[0-9]{4}-[A-Z]{2}$
 AND output character count equals input character count
 AND output punctuation positions equal the required schema
 AND raw input is absent from output, logs, and error messages

GIVEN caller lacks permission to view a case
WHEN masked code API is requested
THEN no masked or raw field is returned
 AND backend does not disclose cross-tenant metadata

GIVEN output shape passes regex
 BUT downstream requires a checksum, uniqueness, or FK
WHEN compatibility tests run
THEN shape-only mask is rejected for that use case

GIVEN new source schema includes a sensitive nested field
WHEN API/export is produced
THEN unknown fields are omitted/blocked
 AND the new field does not appear in any recipient payload
```

### Do not treat "raw input absent" as the sole guarantee

A mask can still expose enough prefix/suffix to link even without containing the full original string. Output matching input can also happen in all-placeholder domains or poorly designed algorithms. Testing requires **threat models, field semantics, and recipient context**, not merely substring comparison.

## 33. Metrics and drift controls

| Metric | Meaning |
|---|---|
| `masking_rule_coverage` | How many fields/outputs have owner/purpose/policy/version |
| `unknown_format_rejections` | New source formats lacking rules |
| `mask_output_schema_violations` | Outputs failing pattern/contract checks |
| `raw_field_egress_attempts` | Attempts emitting raw where only masked is allowed |
| `masking_bypass_findings` | Direct API/DB/log/export paths bypassing masking |
| `stable_linkage_risk_findings` | Tokens/suffixes linking datasets outside purpose |
| `format_checksum_failures` | Legacy validators receiving invalid data |
| `uniqueness_collision_failures` | Masking breaking unique constraints |
| `referential_integrity_breaks` | Broken synthetic/transform relationships |
| `tenant_scope_denials` | Blocked cross-tenant paths |
| `policy_version_drift` | Places running mismatched rule versions |
| `masked_output_retention_overdue` | Masked outputs kept past retention |
| `mapping_lookup_policy_denials` | Attempts to look up raw outside authority |
| `raw_log_or_backup_copy_findings` | Raw appearing on secondary paths |
| `processor_deletion_pending` | Recipients not yet verified on copy disposal |
| `restore_reintroduced_raw_assets` | Restores re-exposing pre-mask data |

Never log raw values into metric labels to measure rules. Use **field type, policy version, event code, category, outcome, and counts**, ensuring metadata retains access control and retention.

### Monitoring when formats change

When a producer adds new delimiters, lengths, Unicode characters, or meaningful prefixes, trigger a **change review**. Never blindly run old rules and accept outputs with altered meaning. If a format is unrecognized, **never return raw to "keep the app running."**

## 34. Implementation roadmap for existing systems

A legacy product may use identifiers across UI, logs, APIs, and test data. Execute a controlled migration:

1. **Inventory:** fields, sources, labels, purposes, owners, endpoints, downstream copies.
2. **Determine format needs:** shape only, regex, checksum, uniqueness, FK, or reversible?
3. **Evaluate recipients:** UI, support, BI, vendors, tests; do they truly need the field?
4. **Drop unneeded fields:** prioritize omission/aggregation before designing masks.
5. **Threat model:** prefixes/suffixes, stable linkage, small domains, mapping access, auxiliary data.
6. **Choose method:** placeholder mask, synthetic data, redaction, token vault, or evaluated FPE.
7. **Define policies/schemas:** field IDs, output patterns, errors, authz, versions, retention.
8. **Move enforcement to the source:** backend/queries/mappers, not frontend alone.
9. **Test:** unit, property, business validators, cross-tenant, egress, logs, backups.
10. **Migrate consumers:** publish versions, update contracts if formats change, evaluate compatibility.
11. **Disable legacy raw outputs:** old API/export/log paths, service account permissions, debug flags.
12. **Handle historical copies:** BI, tests, logs, vendors, archives, and backups per policy.
13. **Monitor:** metrics/alerts, schema drift, and linkability risk.
14. **Re-review on change:** labels, purposes, recipients, schemas, keys/mappings, or models/providers.

### Avoid migrations that break business operations

If the system needs uniqueness/FKs, do not blindly convert all codes to `XXX-0000-XX`. If the system only displays strings, do not build an over-engineered token vault. **Matching technical requirements to the minimum necessary level** saves cost and reduces risk.

## 35. Common design mistakes

1. **Assuming format-preserving masking is always FPE.**
2. **Using hash-modulo to "roll your own FPE"** without proving cryptographic strength, uniqueness, or small-domain safety.
3. **Preserving only length and declaring checksums valid.**
4. **Keeping old checksums after altering digits**, producing invalid codes.
5. **Using masked placeholders as unique keys**, causing every record to collide.
6. **Using masked codes as foreign keys** without managing mappings.
7. **Keeping prefixes/suffixes out of habit**, leaking regions, issuers, or linkability.
8. **Hashing emails and calling them anonymous**, ignoring dictionaries and stable linkage.
9. **Treating FPE ciphertexts as public**, even when recipients hold keys/mappings or auxiliary sources.
10. **Masking on the frontend after the API returned raw.**
11. **Masking only dashboards**, while data warehouses and exports hold the source.
12. **Letting clients request `mask=false`** without checking role/tenant/purpose.
13. **Failing to separate view and export permissions**, allowing an agent to download thousands of masked records.
14. **Skipping cross-tenant checks**, leaking data despite masked fields.
15. **Masking card/ID numbers and sending them to production gateways** without sandboxes.
16. **Using reachable fake emails/phones** in tests.
17. **Copying production snapshots to test environments to mask there**, crossing trust boundaries with raw data.
18. **Treating regex passes as safe synthetic data**, skipping domain/business checks.
19. **Ignoring Unicode/normalization**, mishandling lengths and character classes.
20. **Preserving overly detailed free-text/image/PDF structure**, still leaking info.
21. **Drawing black rectangles on PDFs while text layers stay raw.**
22. **Allowing serializers to emit nested objects outside contracts**, leaving new fields unmasked.
23. **Logging raw on invalid format**, turning errors into sensitive copies.
24. **Using company-wide stable tokens**, linking activity across systems/tenants.
25. **Leaving detokenization APIs unguarded**, turning tokens into raw lookup paths.
26. **Not versioning keys, mappings, and format contracts**, making old outputs unexplainable.
27. **Forgetting backups/restores**, resurrecting raw data.
28. **Ignoring retention of masked outputs**, keeping fake codes and linkable copies indefinitely.
29. **Upgrading source labels without re-evaluating masked views**, leaving old permissions open.
30. **Sending masked codes to vendors lacking need**, violating purpose even when masked.
31. **Assuming outputs lacking raw substrings are anonymous**, ignoring inference.
32. **Not reviewing metric accuracy after masking**, corrupting BI and tests.
33. **Recording inaccurate outcomes**, reporting all copies deleted after clearing one cache.
34. **Treating `masked=true` in JSON as proof of protection**, without inspecting payloads.
35. **Setting rules "if format mismatches, return verbatim,"** causing severe fail-open leaks.
36. **Using realistic-looking codes in unintended test transactions**, triggering real side effects.
37. **Failing to separate storage and mapping permissions**, letting output readers look up raw.
38. **Setting longer retention because data is "masked,"** without specific purpose.
39. **Overlooking processor/AI provider logs**, leaving source data retained elsewhere.
40. **Not testing schema drift and exceptions**, checking only happy paths.

## 36. Capstone exercise: format-preserving masking for a support platform

A support and verification platform holds these assets:

- **A — `customer_profile`:** email, phone, address, account ID.
- **B — `support_case`:** case ID, tenant, status, assigned agent.
- **C — `identity_document`:** document images for a specialized verification activity.
- **D — `identity_ocr_text`:** OCR content from C.
- **E — `verification_status`:** approved business outcome.
- **F — `demo_reference_code`:** simulated code field in format `AAA-1234-ZZ`, used by some legacy UIs.
- **G — `analytics_report`:** weekly ticket metrics, currently holding stable customer hashes.
- **H — `test_dataset`:** production snapshot transformed by replacing all digits with 0.
- **I — `logs_and_backups`:** logs, traces, archives, and snapshots.
- **J — `processors`:** OCR vendors, support SaaS, and model providers potentially holding copies.

Requirements:

1. Support agents may view F for matching cases, but have no permission to read C/D.
2. Legacy UI requires displayed fields to match `AAA-1234-ZZ`.
3. Test jobs want uniqueness and FKs preserved when generating fake data from H.
4. BI only needs weekly resolved ticket counts.
5. Downstream partners only need E, yet the API sends A, C, D, and masked F.
6. Format error logs currently print raw F values for debugging.
7. A developer proposes `SHA256(email) % 10^N` and calls it FPE and anonymous.
8. A guest downloads another tenant's masked CSV.
9. RAG retrieves C/D and masks outputs after the model already received the prompt.
10. A pre-policy backup snapshot still contains raw source data.
11. Field F is about to change patterns, adding a new prefix meaningful to business sources.
12. A new recipient wants to use masked F to join with external datasets.

### Tasks

1. Build an **inventory and field classification** for A–J: owner, purpose, label, source, recipient, retention, and copies.
2. For each requirement, choose **omit, redaction, shape-only masking, synthetic data, aggregation, tokenization, or FPE requiring review**.
3. Write Java/Python functions for F: `AAA-1234-ZZ` → `XXX-0000-XX`, handling malformed inputs fail-safely.
4. Explain why fixed masks **cannot satisfy uniqueness/FKs** and how to generate synthetic relational fixtures.
5. Draft a YAML policy for masked UI fields distinguishing `read_masked` from `read_raw`/`export`.
6. Propose appropriate outputs for vendors needing only status E and BI needing only counts.
7. Critique the hash-modulo proposal: collisions, dictionaries, predictability, lack of FPE guarantees, and linkability.
8. Design tests covering **shape, regex, checksum/domain, business validity, privacy, egress, tenant, and retention**.
9. Propose remediation for legacy raw logs, test snapshots, and backup restores.
10. Establish a change-review process when F's format and recipients change.

### Solution guidance

| Item | Handling | Why |
|---|---|---|
| **Support UI F** | Dynamic mask `XXX-0000-XX` when authorized | Preserves UI pattern without exposing raw |
| **C/D** | Do not read/return to unneeded support | Masking does not replace need-to-know |
| **Test H** | Synthetic IDs/relationships/fixtures | Replacing all digits with 0 breaks uniqueness/FKs |
| **BI G** | Periodic aggregates after disclosure review | Stable hashes are unneeded and remain linkable |
| **Vendor E** | Only `requestRef` and `verificationStatus` if sufficient | Masked A/C/D/F remain out-of-purpose data |
| **Raw log F** | Drop raw fields; safe reason codes and source refs | Viewer-side redaction is too late |
| **Hash modulo** | Never call it FPE/anonymization | Lacks cryptographic guarantees, has collisions/linkability |
| **Guest cross-tenant** | `DENY` at resource/query/export | Masked output does not grant tenant access |
| **RAG C/D** | Block unauthorized retrieval before prompts | Masking after model calls is too late |
| **Backup raw** | Retention/reconciliation/restore controls | New deletions/masks do not edit old snapshots |
| **New format F** | Version and review rules/schemas | New prefixes may leak information |
| **New recipient** | Separate purpose, threat model, and contract | Stable formats enable cross-dataset linkage |

### Suggested tests

**Three positive tests:** assigned support agent receives masked F; UI parser accepts `XXX-0000-XX`; synthetic generator creates consistent independent keys without calling production integrations.

**Six negative tests:** support reads raw C/D; guest fetches another tenant's CSV; malformed F input returns raw; hash-modulo treated as FPE/anonymized; vendor API includes out-of-contract F; ORM/logs dump raw F; RAG sends C before masking; backup restore replays raw payloads.

**Relational test:** replacing all codes with `XXX-0000-XX` causes collisions; test detects this and switches to synthetic mapping.

**Lifecycle test:** source F expired and deleted per retention while test snapshots and logs/archives retain raw—must record pending and reconcile before reporting completion.

### Self-check questions

1. Does length-preserving masking automatically satisfy checksums?
2. Is a regex-matching masked ID automatically a unique key?
3. Do FPE and format-preserving masking carry the same cryptographic guarantees?
4. Does hashing an email and taking modulo automatically make it FPE or anonymous?
5. Does masking in the UI after the API returned raw protect raw from the browser?
6. Can keeping prefixes/suffixes disclose data or create linkability?
7. May someone permitted to view a masked field automatically export the whole tenant?
8. Does deleting source raw automatically delete already-created masked exports and backups?
9. Does BI needing only `COUNT` always need record-level stable pseudonyms?
10. Can a masked output be published to any recipient without purpose review?

**Answers:** Questions 1, 2, 3, 4, 5, 7, 8, 9, and 10 are **no**; question 6 is **yes**. A shape-preserving artifact alone proves neither business validity, uniqueness, anonymity, nor sharing rights.

## Key takeaway

**Format-preserving masking obscures or replaces sensitive content while maintaining defined representation traits**, such as length, separators, and character classes. **Preserving shape, preserving checksums/validity, preserving uniqueness/relationships, FPE reversibility, and guaranteeing anonymity are distinct problems.** Begin with **purpose, classification, recipients, permissions, fields, and record scope**, choosing **omission or aggregation** whenever values are unnecessary; use masking only when format truly helps. For UI/testing, placeholders or synthetic data usually suffice; where reversibility or referential integrity is needed, tokenization/FPE and mappings must be rigorously evaluated rather than cobbled together with hash-modulo. Finally, test **actual outputs and every path through APIs, UI, DB, ETL, logs, exports, AI/RAG, processors, caches, and backups**; govern retention, revocation, and copies. **Data that looks real is not automatically valid, masked data is not automatically anonymous, and permission to view masked data is not permission to share data.**
