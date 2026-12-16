# Unicode Normalization and Preserving Textual Meaning

## 1. Same Displayed Characters, Different Code Point Representations

A sales pipeline in the **DATA_QUALITY** module receives product names from two sources:

| Record | User Sees | Internal Representation |
|---|---|---|
| `p01` | **Cà phê** | Uses precomposed `à` and `ê` characters (*precomposed*). |
| `p02` | **Cà phê** | Uses `a` + combining grave accent, `e` + combining circumflex (*decomposed*). |

Two names may look identical, yet byte or code point comparisons yield different results. During data profiling, JOINs, GROUP BYs, or searches, the system risks double-counting names, splitting one group into two, or missing reference matches. However, the solution is **not** stripping all Vietnamese diacritics, because **Ma** differs from **Má**, **ban** differs from **bán**, and **năm** differs from **nam**.

**Unicode normalization** brings representations recognized by Unicode as canonically equivalent at the code point level into a consistent form. **Preserving textual meaning** means every additional transformation must rely on field context and business rules: never strip accents, merge lookalike characters, alter identifiers, or remove all invisible characters indiscriminately.

In the **Data Standardization** chapter, this technique supports six quality dimensions:

- **Completeness:** does the field have real content or only whitespace/invalid characters?
- **Validity:** do the encoding, code points, script, and characters comply with the contract?
- **Accuracy:** does the standardized text reflect the real-world name, address, or document?
- **Consistency:** are canonically equivalent representations handled uniformly?
- **Uniqueness:** does normalization introduce key collisions or accidentally merge distinct entities?
- **Timeliness:** do decoding errors, reviews, and quarantines delay the pipeline or publication?

An NFC-normalized name **does not prove** the name is factually true; two rows sharing the same NFC name **do not prove** they are the same product. Keep separate measurements and evidence for each quality dimension.

### Learning Objectives

After this lesson, learners can:

1. Distinguish UTF-8, Unicode code points, combining marks, code units, and graphemes.
2. Explain NFC/NFD and how they differ from NFKC/NFKD, understanding the risks of changing meaning.
3. Preserve Vietnamese diacritics, emojis, and multilingual content during normalization.
4. Design distinct policies for display names, business codes, addresses, emails, and search keys.
5. Detect NBSP spaces, invisible characters, bidi controls, replacement characters, invalid UTF-8, and canonical collisions.
6. Practice with PostgreSQL/Java 17, record lineage, run post-normalization checks, compute metrics, and enforce quality gates.

## 2. UTF-8, Code Points, and Graphemes: Three Different Things

| Concept | Meaning | Example |
|---|---|---|
| **Unicode code point** | Numeric ID assigned to a Unicode unit. | `U+0061` is `a`; `U+0300` is combining grave accent. |
| **UTF-8** | Encoding scheme mapping code points to bytes for transmission/storage. | Accented characters can take multiple bytes. |
| **Combining mark** | Accent code point that combines with another character. | `U+0061 U+0300` renders as `à`. |
| **Normalization** | Standardizing representations per Unicode equivalence relations. | NFC composes `a + U+0300` into `à`. |
| **Grapheme cluster** | The unit a user typically perceives as one character. | `à` or emoji `👩‍💻`. |

```text
U+00E0                 à           one precomposed code point
U+0061 U+0300          a + ◌̀      two code points

NFC("a" + U+0300)  =  "à"
NFD("à")          =  "a" + U+0300
```

**UTF-8 does not imply NFC.** Two validly UTF-8 encoded strings can still have different normalization forms. Converting UTF-8 to UTF-16 is also not normalization; it merely changes the byte/code-unit encoding of code points.

### 2.1. One Displayed Character Is Not Always One Code Point

The emoji **👩‍💻** is formed from multiple code points, including the person emoji, **ZERO WIDTH JOINER U+200D**, and the laptop icon. If a cleaning function removes all "zero width" characters, the emoji's visual rendering and meaning can change.

In Vietnamese, tone marks and circumflex/hook/breve diacritics can form clusters of multiple code points. Do not slice strings arbitrarily by byte or code point if the requirement is to limit the number of user-visible **graphemes**.

### 2.2. Length Depends on the Unit of Measurement

- PostgreSQL `octet_length(text)` counts bytes.
- PostgreSQL `char_length(text)` counts characters per code point representation, **not** graphemes.
- Java `String.length()` counts UTF-16 **code units**, not Unicode code points.
- Java `String.codePointCount(...)` counts code points, which is still not grapheme count.

For instance, emoji `👩‍💻` is typically seen by users as **one grapheme**, yet has **three code points** and Java `String.length()` of **5 UTF-16 code units**. Therefore, a "maximum 30 characters" requirement must specify bytes, code points, graphemes, or UI units.

## 3. The Four Unicode Normalization Forms

| Form | Principle | Use Case | Risk |
|---|---|---|---|
| **NFC** | **Canonical** decomposition followed by recomposition per Unicode. | Common storage/comparison form for display text. | Does not fix spelling differences or visual lookalikes. |
| **NFD** | **Canonical** decomposition into base characters and marks. | Specialized processing needing character components. | Stripping marks after NFD destroys meaning. |
| **NFKC** | **Compatibility** decomposition followed by recomposition. | Certain approved search/identifier policies. | Can unify symbols that carry distinct meanings. |
| **NFKD** | **Compatibility** decomposition kept decomposed. | Controlled specialized analysis. | Same semantic-loss risk as NFKC, plus decomposed marks. |

### 3.1. Canonical Equivalence

For example, precomposed `Cà phê` and `Ca` + grave accent, `phe` + circumflex are two representations with **canonical equivalence**. NFC yields a consistent canonical text while preserving the **grave accent and circumflex**.

### 3.2. Compatibility Equivalence Can Alter Content

```text
NFKC("①")  -> "1"       circle disappears
NFKC("²")  -> "2"       superscript becomes ordinary digit
NFKC("Ａ") -> "A"       fullwidth Latin becomes ordinary form
```

These conversions can be useful for a **derived search key**, but are not suitable by default for multiple-choice questions, chemical formulas, mathematical notation, product names, legal documents, or version codes. Some special spaces (such as NBSP) also have compatibility mappings; do not use NFKC as a "fix all Unicode issues" hammer.

### 3.3. Idempotence Does Not Mean Reversibility

\[
\operatorname{NFC}(\operatorname{NFC}(s))
= \operatorname{NFC}(s)
\]

Running NFC a second time makes no further changes to an NFC result. This property is essential for replay/idempotency, yet it does not mean you can recover the **original code point or byte sequence** from the normalized output. For auditing, preserve raw (and when needed, references to source bytes).

**Default principle in this lesson:** use **NFC** for display names when appropriate; every trim/case/NFKC/diacritic-removal step must be a **per-field decision** with versioning, tests, and an owner.

## 4. Vietnamese: Diacritics Carry Meaning, Not Noise

### 4.1. Never Auto-Merge Words of Different Meaning

| String A | String B | Merged by NFC? | Explanation |
|---|---|---|---|
| `Ma` | `Má` | **No** | Acute tone changes the meaning. |
| `ban` | `bán` | **No** | Different tone and lexical meaning. |
| `nam` | `năm` | **No** | Different letter and meaning. |
| `Da` | `Đa` | **No** | `D` and `Đ` are distinct letters. |
| Precomposed `Cà phê` | Decomposed `Cà phê` | **Yes** | Different canonical representation, identical content. |

An accent-insensitive search index can power **suggestions** when users omit accents, but that search key must never silently replace **person names, legal names, original addresses, or identifiers**.

### 4.2. Orthographic Tone Placement Differences Are Not Always Normalization

For example, `hoà` and `hòa` are sometimes associated by readers with different orthographic conventions, yet **NFC does not turn them into the same string**. This pair does not differ merely by precomposed vs. decomposed encoding of the same character. If business rules want to unify tone placement:

1. Maintain an approved Vietnamese orthographic rule and a test suite of words/pairs.
2. Define scope: place names, search text, or self-declared person names?
3. Never apply spelling corrections to identifier fields without authorization.
4. Keep `raw_text`, `nfc_text`, and if applicable, `orthography_version`.

**NFC is not a spellchecker.** An NFC-valid string can still have misspelled names, wrong tones, or wrong semantics.

### 4.3. Case Conversion Is a Separate Step

`Đà Nẵng` and `ĐÀ NẴNG` may need to match in search, yet casing rules are not NFC. Java's `String.toLowerCase(Locale.ROOT)` is not fully equivalent to Unicode full case folding; PostgreSQL `lower(...)` also depends on locale/collation settings. Do not assume identical case-insensitive matching across runtimes without golden tests.

For codes `AbC-01` and `ABC-01`, never convert case if the contract is **case-sensitive**. For certain components of emails, URLs, or domains, normalization must follow **component-specific standards**, rather than lowercasing the whole string arbitrarily.

## 5. Special Whitespace, Invisible Characters, and Visual Confusables

| Code Point | Name or Appearance | Responsible Handling |
|---|---|---|
| `U+0020` | ASCII space. | May be edge-trimmed if field policy permits. |
| `U+00A0` | Non-breaking space (NBSP). | Flag or retain by context; do not default to converting to regular space. |
| `U+200B` | Zero-width space. | Typically warrants review in business codes; may have a role in some scripts. |
| `U+200D` | Zero-width joiner (ZWJ). | May be essential for emojis and scripts; **never delete globally**. |
| `U+FEFF` | BOM / zero-width no-break space in context. | Distinguish a leading-byte BOM from mid-content occurrences. |
| `U+202E` | Right-to-left override. | Can reverse display order; strictly control in codes and logs. |
| `U+FFFD` | Replacement character. | Potential sign of prior decode failure; inspect raw bytes and provenance. |
| `U+0300`… | Combining marks. | Never delete all combining marks; doing so destroys Vietnamese accents. |

### 5.1. Keys Containing "Invisible" Characters

```text
ABCD-01            No invisible character
AB<U+200B>CD-01    Has ZERO WIDTH SPACE after B
```

Two strings can look identical on screen yet **not be the same valid ID** if the contract only permits ASCII. Silently stripping U+200B could turn an untrusted record into the real `ABCD-01` belonging to another record, causing uniqueness collisions or corrupting referential integrity.

Instead, **FAIL the identifier allowlist rule**, quarantine, and trace back to the source. If remediation is desired, use an approved mapping step storing before/after values rather than mutating keys silently.

### 5.2. Confusables Are Not Unified by NFC

Characters in other alphabets can visually resemble Latin `a`, `o`, or `e` while having different code points. NFC is not an algorithm for detecting all **homoglyphs/confusables**. In multilingual names, such characters can be completely legitimate; in SKUs, accounts, authorization keys, or financial codes, they create confusion and security risks.

Apply per-field **script/allowlist** policies, alerts, and evidenced identity reconciliation. Never replace identity decisions with "two strings look alike."

## 6. Normalization Policy Must Be Field-Specific

| Field | Illustrative Policy | What Not to Do |
|---|---|---|
| **Person name** | Keep raw, derive NFC copy; inspect accents/special chars by context. | Strip accents, force NFKC, or merge two people by name. |
| **Product name** | NFC; trim edge ASCII spaces if owner approves. | Strip meaningful symbols, merge SKUs by name. |
| **Address** | NFC; inspect spacing with versioning and ownership. | Alter house numbers, accents, or word order without evidence. |
| **Free-form description** | Permit rich text, emojis, ZWJ; retain original. | Strip all zero-width characters or combining marks. |
| **ASCII business code** | `[A-Z0-9_-]` allowlist per contract; never auto-fix. | Trim, delete invisible chars, or change case before validation. |
| **Search key** | Separate derived column from NFC, with optional case/accent rules per policy. | Use as a unique key or legal value. |
| **Email/URL/domain** | Parse and normalize each component per domain standard. | Lowercase/NFKC the entire string like a free-text name. |
| **Signatures/documents** | Preserve raw bytes, verify signature per contract. | Normalize before comparing signatures/hashes of original bytes. |

**Descriptive rule catalog example (non-executable):**

```yaml
policy_id: catalog-product-display-name
normalization_version: "2026-12-v1"
dataset: staging_product_names
field: product_name_raw
canonical_form: NFC
trim_ascii_edges: true
case_conversion: none
remove_diacritics: false
compatibility_normalization: false
on_replacement_character: manual_review
on_zero_width_space: manual_review
on_nbsp: manual_review
on_bidi_override: quarantine
retain_raw: true
publish_requires_review_resolved: true
owner: "Catalog Governance Team"
approval_status: APPROVED
```

**Note:** `source_product_id` must have its **own policy**. Never reuse a product-name policy to auto-correct identifiers.

## 7. Pipeline Preserving Raw Data and Transformation Evidence

For auditability and reproducibility, store separately:

| Data | Role |
|---|---|
| `raw_bytes_ref` or access-controlled checksum | Inspect source encoding if decode errors occur. |
| `raw_text` | Controlled post-decode string, never overwritten. |
| `normalized_display_text` | NFC/trimmed text approved for the field. |
| `search_key` | Derived value strictly for search, not an ID. |
| `source_system`, `ingest_row_id`, `source_record_id` | Data traceability keys. |
| `normalization_version`, `rule_version` | Versions of transformation and evaluation logic. |
| `reason_code`, `review_state` | Risk type and disposition status. |
| `run_id`, `checked_at`, `approved_by` | Traces run, inspection, and exception approvals. |

```mermaid
flowchart TD
    A["Source bytes + manifest"] --> B["Strict UTF-8 decode"]
    B -->|Error| C["Quarantine + INVALID_ENCODING"]
    B -->|Pass| D["Store raw text + checksum/provenance"]
    D --> E["Field policy / profiling / suspicious chars"]
    E --> F["NFC + approved additional transforms"]
    F --> G{"Needs review or quarantine?"}
    G -->|Yes| H["Owner review / never auto-fix away meaning"]
    G -->|No| I["Publish versioned canonical display"]
    I --> J["Optional separate search key"]
    J --> K["Post-normalization DQ: uniqueness/consistency"]
    H --> L["Metrics + quality gate + replay"]
    C --> L
    K --> L
```

### 7.1. Strict Decoding Before Normalization

Some decoders default to **replacing invalid UTF-8 bytes with U+FFFD ()**. Once bad bytes have been replaced, NFC cannot determine the original code. Receiving text containing U+FFFD may mean the character was intentionally sent or an upstream decoder failed; inspect source bytes and logs.

Proper workflow:

1. Know the source's contracted encoding rather than guessing batch by batch.
2. Decode in **error-reporting** mode for corrupted bytes instead of silently replacing.
3. Retain access-controlled checksums/references to raw bytes.
4. Record `INVALID_UTF8` or `UNMAPPABLE_INPUT` and quarantine undecodable payloads.
5. Run NFC only after obtaining a valid Unicode string with provenance.

PostgreSQL with a UTF8 database guarantees `text` columns contain server-accepted representations; inspecting that column **does not prove** the partner's original bytes were valid. Byte checks must happen at ingestion.

### 7.2. Name Transformations Accurately

- **Canonical normalization:** NFC/NFD.
- **Compatibility normalization:** NFKC/NFKD, which can alter symbols.
- **Whitespace normalization:** trim/collapse spaces, which can alter layout.
- **Case mapping:** upper/lower per language/rules.
- **Transliteration/diacritic removal:** can lose information and meaning.
- **Orthographic correction:** spelling fixes requiring authoritative references/owners.
- **Entity resolution:** deciding whether two names belong to one person/product, requiring non-textual evidence.

Never lump everything into one `cleanText()` step, or you lose visibility into which change caused a collision or corrupted data.

## 8. Practice Dataset: 12 Strings, Four Cases Requiring Review

Assume `product_name_raw` is a **display name**, not an SKU. The policy uses NFC and allows trimming **edge ASCII spaces**; special characters trigger review rather than silent deletion.

| Row | Raw / Representation | Issue or Characteristic | Training Decision |
|---|---|---|---|
| `p01` | Precomposed `Cà phê` | Already in NFC. | `ACCEPT_UNCHANGED`. |
| `p02` | `Ca + U+0300, phe + U+0302` | Canonically equivalent to p01. | `ACCEPT_NFC_CHANGED`. |
| `p03` | `Cà + U+00A0 + phê` | NBSP between two words. | `REVIEW_NBSP`. |
| `p04` | `Ma` | Unaccented word; different meaning from p05. | `ACCEPT_UNCHANGED`. |
| `p05` | `Má` | Acute mark must be preserved. | `ACCEPT_UNCHANGED`. |
| `p06` | `hoà` | Differs in tone placement from p07. | `ACCEPT_UNCHANGED` under NFC. |
| `p07` | `hòa` | Not auto-unified with p06. | `ACCEPT_UNCHANGED` under NFC. |
| `p08` | `AB + U+200B + CD-01` | Zero-width space inside an ID-like string. | `REVIEW_ZWSP`. |
| `p09` | `①` | NFKC converts to `1`. | `REVIEW_COMPATIBILITY`. |
| `p10` | `👩‍💻` | Emoji with meaningful ZWJ. | `ACCEPT_UNCHANGED`. |
| `p11` | `Nguy + U+FFFD + n` | Suspicious replacement character. | `REVIEW_REPLACEMENT`. |
| `p12` | `"  Cà phê  "` | ASCII spaces at both ends. | `ACCEPT_ASCII_TRIM` per policy. |

Across the 12 rows:

- **8 accepted rows** (`p01, p02, p04, p05, p06, p07, p10, p12`).
- **4 rows needing review** (`p03, p08, p09, p11`).
- **1 row changed purely by NFC** (`p02`).
- **1 row changed solely by additional ASCII trimming** (`p12`).
- `p01`, `p02`, and `p12` yield the same display name after NFC+trim, yet **you must not conclude the three rows are the same product**.

A character flagged for review is **not automatically an error**. For instance, the circled digit `①` could be a valid label in a textbook; here it is reviewed because it risks changing meaning if downstream systems misuse compatibility normalization.

## 9. PostgreSQL: Observing NFC, NFKC, and Risk Signals

PostgreSQL provides `normalize(text, form)` in environments supporting Unicode normalization with **UTF8** database encoding. Verify your actual PostgreSQL version/encoding before relying on it; do not assume older DB setups support it.

### 9.1. Standalone `VALUES` Dataset

PostgreSQL's `U&'...'` syntax expresses code points via escapes like `\0300`, `\0302`, `\00A0`, etc. This lets readers distinguish invisible characters even when rendered text looks identical.

```sql
WITH sample(row_id, raw_text) AS (
    VALUES
        ('p01', 'Cà phê'::text),
        ('p02', U&'Ca\0300 phe\0302'),
        ('p03', U&'Cà\00A0phê'),
        ('p04', 'Ma'::text),
        ('p05', 'Má'::text),
        ('p06', 'hoà'::text),
        ('p07', 'hòa'::text),
        ('p08', U&'AB\200BCD-01'),
        ('p09', U&'\2460'),
        ('p10', '👩‍💻'::text),
        ('p11', U&'Nguy\FFFDn'),
        ('p12', '  Cà phê  '::text)
),
forms AS (
    SELECT
        row_id, raw_text,
        normalize(raw_text, NFC) AS nfc_text,
        normalize(raw_text, NFKC) AS nfkc_text,
        normalize(BTRIM(raw_text), NFC) AS proposed_display_text
    FROM sample
),
profiled AS (
    SELECT f.*,
        (raw_text COLLATE "C") IS DISTINCT FROM
            (nfc_text COLLATE "C") AS nfc_changed,
        (raw_text COLLATE "C") IS DISTINCT FROM
            (BTRIM(raw_text) COLLATE "C") AS ascii_trim_changed,
        (nfc_text COLLATE "C") IS DISTINCT FROM
            (nfkc_text COLLATE "C") AS compatibility_sensitive,
        CASE
            WHEN POSITION(U&'\FFFD' IN raw_text) > 0
                THEN 'REPLACEMENT_CHARACTER'
            WHEN POSITION(U&'\202E' IN raw_text) > 0
                THEN 'BIDI_OVERRIDE'
            WHEN POSITION(U&'\FEFF' IN raw_text) > 0
                THEN 'BOM_IN_TEXT'
            WHEN POSITION(U&'\200B' IN raw_text) > 0
                THEN 'ZERO_WIDTH_SPACE'
            WHEN POSITION(U&'\00A0' IN raw_text) > 0
                THEN 'NBSP_PRESENT'
            WHEN (nfc_text COLLATE "C") IS DISTINCT FROM
                 (nfkc_text COLLATE "C")
                THEN 'COMPATIBILITY_SENSITIVE'
            ELSE 'OK'
        END AS primary_review_reason
    FROM forms AS f
)
SELECT
    row_id, raw_text, nfc_text, proposed_display_text,
    nfc_changed, ascii_trim_changed, compatibility_sensitive,
    primary_review_reason,
    CASE
        WHEN primary_review_reason <> 'OK'
            THEN 'REVIEW'
        WHEN nfc_changed OR ascii_trim_changed
            THEN 'ACCEPT_TRANSFORMED'
        ELSE 'ACCEPT_UNCHANGED'
    END AS workflow_decision
FROM profiled
ORDER BY row_id;
```

### 9.2. Interpreting Results Correctly

1. `p02` has `nfc_changed = true`, because NFC composes decomposed characters into precomposed form. `p01` and `p02` share the same `nfc_text`.
2. `p03` has `NBSP_PRESENT`. Although some compatibility mappings convert NBSP into an ordinary space, the policy **does not** blindly apply NFKC to "fix" this string.
3. `p08` has `ZERO_WIDTH_SPACE`, while **p10** with its emoji ZWJ is not flagged by the ZWSP check; the two code points differ and serve distinct roles.
4. `p09` has `COMPATIBILITY_SENSITIVE`. The `nfkc_text` column is purely observational; do not replace `①` with `1` in published data.
5. `p11` has `REPLACEMENT_CHARACTER`, requiring inspection of source and raw bytes.
6. `p12` is edge-trimmed per contract, yet `nfc_changed = false` if the raw string was already NFC. Separate the NFC transformation metric from the trim metric.
7. `COLLATE "C"` is used for **code-level comparison** to prevent search collation rules from masking representation differences. This is **not** a Vietnamese UI sorting policy.

**Never strip all combining marks:** `NFD('Má')` contains the base letter and acute mark; removing all combining marks produces `Ma`, which is **a different word**. NFC does not do that.

### 9.3. Difference Between "Unicode Normalization" and "Accentless Search"

`normalize('Má', NFC)` remains `Má`. An accent-stripping algorithm is a separate step that can build a search key to broaden queries, yet it must never directly serve as a `UNIQUE` key for names or as proof that two people/products are the same entity. If business rules require accent-insensitive matching, store both the **original value** and the **derived lookup key** with policy version.

## 10. PostgreSQL on Real Pipeline Data

Suppose the table has structure:

```text
staging_product_names(
  batch_id          text,
  ingest_row_id     text,
  source_system     text,
  source_product_id text,
  product_name_raw  text,
  ingested_at       timestamptz
)
```

**Input grain:** one receipt/record in a batch; `ingest_row_id` is a technical ID. `source_product_id` is the source-provided code and must be checked under its own contract. Never assume rows sharing a name are the same product, or rows sharing a source ID belong to the same version.

### 10.1. Generating Proposed Names and Recording Quality Rule Outcomes

```sql
WITH scoped AS (
    SELECT batch_id, ingest_row_id,
           source_system, source_product_id,
           product_name_raw
    FROM staging_product_names
    WHERE batch_id = :batch_id
),
classified AS (
    SELECT s.*,
        normalize(BTRIM(product_name_raw), NFC)
            AS proposed_display_name,
        CASE
            WHEN ingest_row_id IS NULL
              OR source_system IS NULL
              OR source_product_id IS NULL
                THEN 'INVALID_RECORD_KEY'
            WHEN product_name_raw IS NULL
                THEN 'MISSING_RAW_NAME'
            WHEN BTRIM(product_name_raw) = ''
                THEN 'EMPTY_NAME_AFTER_APPROVED_TRIM'
            WHEN POSITION(U&'\FFFD' IN product_name_raw) > 0
                THEN 'REPLACEMENT_CHARACTER'
            WHEN POSITION(U&'\202E' IN product_name_raw) > 0
                THEN 'BIDI_OVERRIDE'
            WHEN POSITION(U&'\FEFF' IN product_name_raw) > 0
                THEN 'BOM_IN_TEXT'
            WHEN POSITION(U&'\200B' IN product_name_raw) > 0
                THEN 'ZERO_WIDTH_SPACE'
            WHEN POSITION(U&'\00A0' IN product_name_raw) > 0
                THEN 'NBSP_PRESENT'
            WHEN (normalize(product_name_raw, NFKC)
                    COLLATE "C") IS DISTINCT FROM
                 (normalize(product_name_raw, NFC)
                    COLLATE "C")
                THEN 'COMPATIBILITY_SENSITIVE'
            ELSE 'OK'
        END AS reason_code
    FROM scoped AS s
)
SELECT
    batch_id, ingest_row_id, source_system,
    source_product_id, product_name_raw,
    CASE
        WHEN reason_code = 'OK'
            THEN proposed_display_name
        ELSE NULL
    END AS publishable_display_name,
    CASE
        WHEN reason_code = 'OK' THEN 'PASS'
        WHEN reason_code IN (
            'MISSING_RAW_NAME',
            'EMPTY_NAME_AFTER_APPROVED_TRIM',
            'INVALID_RECORD_KEY'
        ) THEN 'FAIL'
        ELSE 'NOT_EVALUATED'
    END AS dq_outcome,
    reason_code
FROM classified
ORDER BY ingest_row_id;
```

**Why are multiple outcomes needed?**

- `PASS`: name normalization complies with policy. It does not prove the name is factually true or the product is unique.
- `FAIL`: violates an explicit mandatory condition, such as a missing name or required receipt key.
- `NOT_EVALUATED`: requires checking semantic/source-byte evidence before guaranteeing a safe transformation. If policy **strictly prohibits** ZWSP/bidi controls on a field, an independent validity rule should return `FAIL`.
- `NOT_APPLICABLE`: reserved for fields/records outside rule scope per contract (never misuse for unresolved errors).

The `normalize(...)` expression in `classified` only produces a **proposed value**; `publishable_display_name` is left null until eligible for publication. Store raw, reason, and review state in the result table so these rows do not disappear silently.

### 10.2. Canonical Collisions Are Not Duplicate Entities

```sql
WITH canonical AS (
    SELECT
        source_system, source_product_id,
        product_name_raw,
        normalize(BTRIM(product_name_raw), NFC) AS canonical_name
    FROM staging_product_names
    WHERE batch_id = :batch_id
      AND product_name_raw IS NOT NULL
),
variants AS (
    SELECT
        source_system,
        canonical_name COLLATE "C" AS canonical_name,
        COUNT(*) AS received_rows,
        COUNT(DISTINCT
            (product_name_raw COLLATE "C")
        ) AS raw_spelling_variants,
        COUNT(DISTINCT source_product_id)
            AS source_product_ids
    FROM canonical
    GROUP BY source_system, canonical_name COLLATE "C"
)
SELECT *
FROM variants
WHERE raw_spelling_variants > 1
ORDER BY received_rows DESC;
```

The group containing `p01`, `p02`, and `p12` shares a canonical display name across multiple raw variants. That is a checkpoint for **representation consistency**, not an instruction to delete product rows. Determining whether two products are the same entity requires product codes, attributes, reference sources, and a dedicated identity-resolution policy.

Never default to picking the "most frequently sent" name as canonical; wrong data repeated thousands of times can outnumber the true name. Source precedence and lineage must be governed.

### 10.3. ASCII Codes Must Never Be "Auto-Fixed to Match"

Suppose `source_product_id` may contain only uppercase ASCII letters, digits, `_`, and `-`:

```sql
SELECT
    ingest_row_id, source_product_id,
    CASE
        WHEN source_product_id IS NULL
           OR source_product_id = ''
            THEN 'MISSING_ID'
        WHEN source_product_id COLLATE "C"
             ~ '^[A-Z0-9_-]+$'
            THEN 'PASS'
        ELSE 'INVALID_ASCII_IDENTIFIER'
    END AS id_check
FROM staging_product_names
WHERE batch_id = :batch_id;
```

Code `AB<U+200B>CD-01` must **FAIL**. Do not strip U+200B or use NFKC to turn an invalid code into an existing one. If IDs come from a partner legitimately allowing Unicode, define a dedicated code standard/script allowlist rather than applying this example's ASCII allowlist.

## 11. Java 17: Strict UTF-8, NFC, and Per-Field Policies

Java provides `java.text.Normalizer`. The example below:

1. Decodes UTF-8 in **REPORT** mode on malformed bytes.
2. Separates `DISPLAY_NAME` (eligible for NFC/trim) from `BUSINESS_ID` (ASCII allowlist, never auto-fixed).
3. Checks for unpaired surrogates when receiving a `String` not produced by a strict decoder.
4. Records outcome, review reason, and change flags; **never mutates raw input in place**.

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Objects;

public final class UnicodeTextQuality {
    public enum FieldKind { DISPLAY_NAME, BUSINESS_ID }
    public enum Outcome { PASS, FAIL, NOT_EVALUATED }
    public enum Action { KEEP, NORMALIZE, REVIEW, QUARANTINE }

    public record Policy(
        String version, FieldKind fieldKind,
        boolean trimAsciiEdges
    ) {
        public Policy {
            if (version == null || version.isBlank()
                    || fieldKind == null) {
                throw new IllegalArgumentException(
                    "Missing approved text policy");
            }
        }
    }

    public record Result(
        String rowId, String policyVersion,
        String rawValue, String proposedValue,
        Outcome outcome, Action action, String reasonCode,
        boolean nfcChanged, boolean asciiTrimChanged
    ) {}

    // Decode bytes before creating canonical String.
    public static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        Objects.requireNonNull(bytes);
        var decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
        return decoder.decode(ByteBuffer.wrap(bytes)).toString();
    }

    private static boolean validUtf16(String value) {
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            if (Character.isHighSurrogate(ch)) {
                if (i + 1 >= value.length()
                        || !Character.isLowSurrogate(
                            value.charAt(i + 1))) {
                    return false;
                }
                i++;
            } else if (Character.isLowSurrogate(ch)) {
                return false;
            }
        }
        return true;
    }

    private static String trimAsciiSpaces(String value) {
        int left = 0;
        int right = value.length();
        while (left < right && value.charAt(left) == ' ') left++;
        while (right > left && value.charAt(right - 1) == ' ') right--;
        return value.substring(left, right);
    }

    private static boolean allowedAsciiId(String value) {
        if (value.isEmpty()) return false;
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            if (!((ch >= 'A' && ch <= 'Z')
                    || (ch >= '0' && ch <= '9')
                    || ch == '_' || ch == '-')) {
                return false;
            }
        }
        return true;
    }

    private static Result result(
        String rowId, Policy p,
        String raw, String proposed,
        Outcome status, Action action, String reason,
        boolean nfcChanged, boolean trimmed
    ) {
        return new Result(
            rowId, p.version(), raw, proposed, status,
            action, reason, nfcChanged, trimmed);
    }

    public static Result evaluate(
        String rowId, String rawValue, Policy policy
    ) {
        Objects.requireNonNull(policy);
        if (rawValue == null) {
            return result(rowId, policy, null, null,
                Outcome.FAIL, Action.QUARANTINE,
                "MISSING_VALUE", false, false);
        }
        if (!validUtf16(rawValue)) {
            return result(rowId, policy, rawValue, null,
                Outcome.NOT_EVALUATED, Action.QUARANTINE,
                "MALFORMED_UTF16", false, false);
        }

        // ASCII source code: verbatim validation, never auto-trim/NFC.
        if (policy.fieldKind() == FieldKind.BUSINESS_ID) {
            if (!allowedAsciiId(rawValue)) {
                return result(rowId, policy, rawValue, null,
                    Outcome.FAIL, Action.QUARANTINE,
                    "INVALID_ASCII_IDENTIFIER", false, false);
            }
            return result(rowId, policy, rawValue, rawValue,
                Outcome.PASS, Action.KEEP,
                "OK", false, false);
        }

        String nfc = Normalizer.normalize(
            rawValue, Normalizer.Form.NFC);
        String proposed = policy.trimAsciiEdges()
            ? trimAsciiSpaces(nfc) : nfc;
        boolean changedNfc = !nfc.equals(rawValue);
        boolean trimmed = !proposed.equals(nfc);

        if (proposed.isEmpty()) {
            return result(rowId, policy, rawValue, null,
                Outcome.FAIL, Action.QUARANTINE,
                "EMPTY_AFTER_APPROVED_TRIM", changedNfc, trimmed);
        }

        // Review flags: never delete these characters automatically.
        if (rawValue.indexOf(0xFFFD) >= 0) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "REPLACEMENT_CHARACTER", changedNfc, trimmed);
        }
        if (rawValue.indexOf(0x202E) >= 0
                || rawValue.indexOf(0xFEFF) >= 0) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "BIDI_OR_BOM_CHARACTER", changedNfc, trimmed);
        }
        if (rawValue.indexOf(0x200B) >= 0) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "ZERO_WIDTH_SPACE", changedNfc, trimmed);
        }
        if (rawValue.indexOf(0x00A0) >= 0) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "NBSP_PRESENT", changedNfc, trimmed);
        }

        // Use NFKC solely to detect risks; never publish its output.
        String nfkcForReview = Normalizer.normalize(
            nfc, Normalizer.Form.NFKC);
        if (!nfkcForReview.equals(nfc)) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.NOT_EVALUATED, Action.REVIEW,
                "COMPATIBILITY_SENSITIVE", changedNfc, trimmed);
        }
        if (changedNfc || trimmed) {
            return result(rowId, policy, rawValue, proposed,
                Outcome.PASS, Action.NORMALIZE,
                "APPROVED_CANONICAL_TRANSFORM", changedNfc, trimmed);
        }
        return result(rowId, policy, rawValue, rawValue,
            Outcome.PASS, Action.KEEP,
            "UNCHANGED", false, false);
    }
}
```

### 11.1. Running Sample Golden Cases

```java
class UnicodeExample {
    public static void main(String[] args) {
        var policy = new UnicodeTextQuality.Policy(
            "2026-12-v1",
            UnicodeTextQuality.FieldKind.DISPLAY_NAME,
            true);

        var decomposed = UnicodeTextQuality.evaluate(
            "p02", "Ca\u0300 phe\u0302", policy);
        System.out.println(decomposed.proposedValue());
        // Cà phê
        System.out.println(decomposed.nfcChanged());
        // true

        var accent = UnicodeTextQuality.evaluate("p05", "Má", policy);
        var noAccent = UnicodeTextQuality.evaluate("p04", "Ma", policy);
        System.out.println(
            accent.proposedValue().equals(noAccent.proposedValue()));
        // false, Vietnamese diacritics are preserved.

        var circled = UnicodeTextQuality.evaluate(
            "p09", "①", policy);
        System.out.println(circled.reasonCode());
        // COMPATIBILITY_SENSITIVE, not converted to "1".

        var emoji = UnicodeTextQuality.evaluate(
            "p10", "👩‍💻", policy);
        System.out.println(emoji.outcome());
        // PASS; ZWJ inside emoji is preserved.

        var idPolicy = new UnicodeTextQuality.Policy(
            "ascii-id-v1",
            UnicodeTextQuality.FieldKind.BUSINESS_ID,
            false);
        var invalidId = UnicodeTextQuality.evaluate(
            "sku01", "AB\u200BCD-01", idPolicy);
        System.out.println(invalidId.reasonCode());
        // INVALID_ASCII_IDENTIFIER.
    }
}
```

### 11.2. Limitations and Production Requirements

1. `decodeUtf8Strict` throws on decode errors; orchestration must retain raw bytes and record `INVALID_UTF8`, rather than replacing bad bytes with U+FFFD.
2. A Java `String` can contain **unpaired surrogates** if constructed improperly. `validUtf16` catches this prior to normalization; this differs from a string legitimately containing code point U+FFFD.
3. Java `String.strip()` handles Unicode whitespace differently from PostgreSQL's default `BTRIM`. The example intentionally trims **edge U+0020 spaces only** to keep policies consistent.
4. Java and PostgreSQL may bundle different Unicode data versions. Run a **golden corpus with identical inputs** on your actual JDK/DB versions before claiming character-for-character equivalence.
5. Java `String.length()` is not grapheme count; UIs need a grapheme-segmentation algorithm when capping "visible characters."
6. `Action.REVIEW` is a request for semantic inspection, not a verdict that every special character is wrong. Meanwhile, `Outcome.NOT_EVALUATED` reduces evaluation coverage.
7. The code stores raw in `Result` to illustrate lineage; **never log PII** such as person names or real addresses on public metrics channels.

## 12. Equality and Collation Are Not Unicode Normalization

A system may require different kinds of comparison:

| Comparison | Question |
|---|---|
| **Code-point/binary equality** | Are two sequences of code points or bytes technically identical? |
| **Canonical Unicode equality** | Are two strings identical **after NFC**? |
| **Search/locale equality** | Under search and linguistic rules, should they match? |
| **Business identity** | Is there enough evidence that two records denote the **same person/product/address**? |

Two strings can match on search keys without matching on canonical text, and two strings with identical canonical text can belong to two distinct entities. PostgreSQL collations can affect `ORDER BY`, equality, or text uniqueness depending on configuration. SQL `lower(...)` and Java case conversion can diverge across locales/Unicode versions; never rely on them as guaranteed proof of identity without testing.

### 12.1. Separating Columns by Function

| Column | Role | Use as a Unique Key? |
|---|---|---|
| `source_product_id` | Product ID per source contract. | Possibly, once grain and version are defined. |
| `product_name_raw` | Source text evidence. | Not by default. |
| `product_name_nfc` | Representation-standardized display name. | Not by default; multiple products may share a name. |
| `product_search_key` | Search key subject to case/diacritics policy. | No. |
| `normalization_version` | Reproduces and tracks transformation changes. | Store run/policy metadata. |

Never use accent-stripped names as unique keys for person, product, or address names. That is **approximate search**, not evidenced identification.

## 13. Measuring Quality and Standardization Impact

| Metric | Numerator | Denominator | Meaning |
|---|---|---|---|
| **NFC transformation rate** | Raw rows whose representation changed due to NFC | Eligible rows with raw text | Do not automatically treat changes as errors. |
| **Approved transformation rate** | Rows changed by NFC/trim per policy | Inspected and accepted rows | Impact of display policy. |
| **Unicode review rate** | Rows flagged for character/compatibility review | Received rows requiring inspection | Unresolved risk. |
| **Invalid encoding rate** | Byte payloads failing strict contract decode | All received byte payloads | Measures defects before text exists. |
| **Identifier violation rate** | Codes failing approved allowlist | Codes subject to check | Flags join/key hazards. |
| **Canonical collision groups** | Canonical groups with multiple raw variants | Canonical groups in scope | Pinpoints where collisions must be investigated. |
| **Review resolution coverage** | Reviews with owner-approved resolution | Reviews requiring resolution | Measures backlog and certification readiness. |
| **DQ evaluation coverage** | Attempts/records with `PASS/FAIL` | Expected records from manifest | Did we actually evaluate enough data? |
| **Batch presence** | Batches/partitions arrived intact | Scheduled batches/partitions | Detects empty sets / total loss. |

For the 12-row dataset in Section 8:

\[
\mathrm{NFCTransformationRate}=1/12\approx8.33\%
\]

\[
\mathrm{UnicodeReviewRate}=4/12\approx33.33\%
\]

Under the illustrative policy, **8 PASS** and **4 NOT_EVALUATED**:

\[
\mathrm{EvaluationCoverage}=8/12\approx66.67\%
\]

**Do not call 33.33% the error rate:** four rows are under review, lacking grounds for a failure verdict. `p12` changes due to additional trimming, yet **does not raise the NFC transformation rate** if pure NFC did not change its code point representation.

### 13.1. SQL Aggregation Over the Exact Expected Population

Suppose `dq_expected_text_rows` holds one row per `(run_id,ingest_row_id)` for every record that must be checked, and `dq_unicode_results` holds one final result per `(run_id,ingest_row_id,rule_id,rule_version)`.

```sql
WITH expected AS (
    SELECT ingest_row_id
    FROM dq_expected_text_rows
    WHERE run_id = :run_id
),
actual AS (
    SELECT
        ingest_row_id, outcome,
        nfc_changed, ascii_trim_changed, review_reason
    FROM dq_unicode_results
    WHERE run_id = :run_id
      AND rule_id = 'DQ-UNICODE-DISPLAY'
      AND rule_version = :rule_version
),
joined AS (
    SELECT
        e.ingest_row_id,
        a.outcome, a.nfc_changed,
        a.ascii_trim_changed, a.review_reason
    FROM expected AS e
    LEFT JOIN actual AS a USING (ingest_row_id)
)
SELECT
    COUNT(*) AS expected_rows,
    COUNT(*) FILTER (WHERE outcome = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE outcome = 'FAIL') AS failed,
    COUNT(*) FILTER (
        WHERE outcome IS NULL OR outcome = 'NOT_EVALUATED'
    ) AS missing_or_not_evaluated,
    COUNT(*) FILTER (
        WHERE nfc_changed IS TRUE
    ) AS nfc_changed_rows,
    COUNT(*) FILTER (
        WHERE ascii_trim_changed IS TRUE
    ) AS ascii_trimmed_rows,
    COUNT(*) FILTER (
        WHERE review_reason IS NOT NULL AND review_reason <> 'OK'
    ) AS review_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome IN ('PASS','FAIL')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS evaluation_coverage_pct
FROM joined;
```

**Critical condition:** `actual` must have one **final** result per key/rule; retries must not inflate the denominator. Source byte payloads that **fail to decode** must still receive a receipt in the expected population so encoding failures and coverage gaps do not vanish from reports.

For batches with zero expected rows, rates return `NULL/N/A`; reconcile against manifests/batch presence instead of reporting "100% pass." Add a separate anti-join to detect results whose keys are absent from expected.

## 14. Quality Gates, Anomaly Investigation, and Recovery

| Signal | Possible Cause | Suggested Response |
|---|---|---|
| NFC transformations spike after partner SDK update. | Serializer changed how combining accents are emitted. | Compare raw, runtime, producer version; do not assume names are wrong. |
| `U+FFFD` spikes in person/address names. | Decoder replacement error or source genuinely sending it. | Inspect raw bytes, decoder, and upstream; never guess lost letters. |
| NBSP/ZWSP spikes in product names. | Copy-pasted from web/rich text, formatting shift. | Review field policy; store reason and source. |
| SKU contains ASCII-like chars rejected by allowlist. | Homoglyph/zero-width or wrong mapping. | Quarantine, protect joins/uniqueness; never silently strip chars. |
| Search keys collide en masse. | Overly broad case folding or diacritic stripping. | Separate search key from ID; inspect collisions. |
| Emojis lose ZWJ after ETL. | Overly aggressive invisible-char filter. | Compare against raw, fix pipeline, add golden case. |
| Many names change after JDK/DB upgrade. | Unicode library or normalization policy shifted. | Shadow-run, diff, approve migration, store versions. |
| Empty batch, 0 errors. | Data delayed, bad filter, or missing partition. | Check manifest/freshness instead of reporting pass. |

### 14.1. Handling Workflow

1. **Capture bytes and lineage** at ingestion; count payloads failing strict decoding.
2. **Profile** text fields: code points, NFC changes, compatibility risks, NBSP/ZWSP/U+FFFD, length distributions.
3. **Apply per-field policy**: safe transform, review, quarantine, or direct error report.
4. **Preserve reasons and raw** with access controls; never overwrite originals or auto-correct person names.
5. **Run post-normalization checks**: keys, collisions, uniqueness, referential integrity, consistency, and accuracy via independent rules.
6. **Quality gates** scaled to consumer criticality; security key fields need stricter rules than product descriptions.
7. **Idempotent replay** after fixing decoders/policies, creating a new run/version to compare before/after when needed.
8. **Monitor** review backlog, rates by source, affected record counts, batch presence, and publication timeliness.

A fix can be marked "resolved" only when **compliant with the contract and evidenced**, not merely because the FAIL rate dropped. If `NOT_EVALUATED` rises because a filter silently drops rows, dashboards may look cleaner while actual quality degrades.

### 14.2. Reproduce vs. Re-evaluate

- **Reproduce:** identical raw, source, policy, `normalization_version`, relevant runtime versions, and rule version to recreate a previously reported outcome.
- **Re-evaluate:** change policy or Unicode runtime, approve a remediation, or receive corrected bytes/source; record a **new versioned result**, comparing collision counts and content diffs.

For personal data, simultaneously comply with retention, access controls, and deletion requests; "keeping raw for audit" does not authorize indefinite storage or exposing raw values broadly.

## 15. Practice Exercises: Standardizing Without Losing Meaning

### Exercise 1 — Unicode and Vietnamese

1. Identify the row changed under NFC, the row changed under additional ASCII trim, and the four review rows in the 12-row dataset.
2. Why can `p01` and `p02` have identical normalized text yet never justify auto-merging two `source_product_id`s?
3. Explain why `Ma` differs from `Má` and why `hoà` does not automatically become `hòa` via NFC.
4. Analyze the risks of NFKC converting `①` to `1` or NBSP to ordinary space.
5. Why must we not delete all `U+200D` characters from descriptions containing emoji `👩‍💻`?

### Exercise 2 — PostgreSQL

1. Use `normalize(U&'Ca\0300 phe\0302', NFC)` and `normalize('Cà phê', NFC)` to verify canonical equivalence.
2. Write a query counting rows containing `U+00A0`, `U+200B`, and `U+FFFD` separately **without modifying the data**.
3. Explain why `normalize(text,NFC)` is not accent removal and does not verify accuracy.
4. Create two distinct product codes sharing the same NFC name; detect the collision without deleting any rows.
5. Test `AB<U+200B>CD-01` against the ASCII allowlist in Section 10.3.

### Exercise 3 — Java

1. Run `UnicodeTextQuality.evaluate` with `"Ca\u0300 phe\u0302"`; what are the canonical result and `nfcChanged`?
2. Run `Normalizer.normalize` a second time to verify idempotency.
3. For `👩‍💻`, compare `length()`, `codePointCount(...)`, and displayed grapheme count.
4. Feed truncated UTF-8 bytes into `decodeUtf8Strict`: should it throw an error or silently emit U+FFFD?
5. Test an ASCII code containing U+200B, and the two words `Ma/Má`; normalization must never merge them.

### Exercise 4 — KPIs, Security, and Operations

1. Compute the NFC transformation rate, review rate, and DQ evaluation coverage on the 12 rows.
2. If the manifest expects 20 rows yet only these 12 arrived, compute evaluation coverage over the **true population of 20**.
3. List three risks of using `NFKC + lowercase + accent removal` as a unique key for person names.
4. If policy v2 changes NBSP handling, what metadata must be saved and how should shadow-run/rollback work?
5. Design a dashboard separating encoding failures, identifier violations, NFC changes, collision groups, review backlog, and data freshness.

### Reference Answers

| Question | Result |
|---|---|
| Pure NFC transform | **p02**. |
| Policy ASCII trim transform | **p12**. |
| Rows requiring review | **p03**, **p08**, **p09**, **p11**. |
| Must not merge | `Ma ≠ Má`; `hoà` and `hòa` stay distinct after NFC. |
| Emoji `👩‍💻` | Preserve ZWJ; do not apply a global invisible-character filter. |
| ID with U+200B | `FAIL / INVALID_ASCII_IDENTIFIER` under the ASCII policy. |
| NFC transformation rate | `1/12 ≈ 8.33%`. |
| Review rate | `4/12 ≈ 33.33%`. |
| Evaluation coverage | `8/12 ≈ 66.67%` within the 12 raw rows. |

If the manifest expects **20** records and 8 rows never arrived, with 8 `PASS` rows out of 12 received, **coverage on the expected population = 8/20 = 40%**. The four review rows and eight missing rows must not be counted as PASS. The 4/12 Unicode review rate still describes the **received raw set** and must not be relabeled as the true defect rate across all 20 rows.

NFKC can collapse compatibility characters, lowercasing can erase code distinctions, and accent removal collapses `Ma/Má` into one key. Never use a search key as authoritative proof of identity/uniqueness.

## 16. Safe Unicode Standardization Checklist

1. **Verify encoding:** strictly decode UTF-8 per contract, keep raw bytes references; never silently replace bad bytes.
2. **Distinguish length units:** bytes, code points, UTF-16 code units, and graphemes.
3. **Choose the right Unicode form:** NFC/NFD for canonical equivalence; test NFKC/NFKD for semantic-change risks.
4. **Preserve Vietnamese meaning:** never strip accents or alter spelling/tone placement conventions on person/address names.
5. **Assign per-field policies:** names, descriptions, IDs, emails, addresses, and search keys never share one cleaning function.
6. **Handle suspicious characters by context:** NBSP, ZWSP, ZWJ, BOM, bidi controls, replacement characters, and confusables.
7. **Never auto-fix business codes:** enforce allowlists, check uniqueness, and quarantine invalid characters.
8. **Store raw and lineage:** canonical/display/search values are derived, tagged with policy/normalization/rule versions.
9. **Monitor collisions:** matching canonical strings do not prove matching business entities; require separate identity evidence.
10. **Keep denominators clear:** track transform counts, reviews, encoding failures, identifier errors, evaluation coverage, and batch presence.
11. **Test SQL/Java parity:** run identical golden datasets with Vietnamese Unicode, combining marks, emojis, and invalid UTF-8 bytes in real environments.
12. **Operate with control:** owners, quality gates, quarantine, reviews, audits, idempotent replays, and version comparisons.

**Key takeaway:** Unicode normalization is not about forcing **every lookalike string** into a single string. The goal is to bring **Unicode-equivalent** representations into a consistent form without breaking Vietnamese accents, textual meaning, or business keys. Use NFC where appropriate, isolate aggressive transformations into separate policies, retain raw data and lineage, and verify with PostgreSQL/Java. That is how DATA_QUALITY improves validity and consistency while **preserving textual meaning**.
