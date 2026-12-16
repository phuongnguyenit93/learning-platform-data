# Standardizing Whitespace, Control Characters, and Invisible Characters

## Learning Objectives

After this lesson, learners can:

1. Distinguish **visible whitespace**, **control characters**, **invisible format characters**, and **combining marks** in Unicode, without equating every "invisible" character with garbage data.
2. Explain why visually identical strings with different Unicode code points cause errors in **key matching, search, grouping, uniqueness, reconciliation, and display**.
3. Design **field-specific normalization policies**: when to trim, collapse spaces, convert space types, normalize to NFC, preserve line breaks, strip, or quarantine suspicious characters.
4. Detect anomalous bytes/Unicode code points, handle **invalid UTF-8**, and manage database-disallowed characters while preserving raw evidence.
5. Perform data profiling and controlled normalization with **PostgreSQL** and **Java 17+**, avoiding misapplication of regex, `trim()`, or Unicode normalization.
6. Measure change rate, review rate, **canonical-key collisions**, and impacts on data quality dimensions; implement **versioning, audit, rollback, monitoring**, and testing exercises.

**Context:** This lesson belongs to the **Data Standardization** chapter of the **DATA_QUALITY** module. The module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking formats alone. Learners practice data profiling, rules and metrics, anomaly detection, error-record handling, pipeline monitoring, and quality control using SQL/Java.

**Core idea:** Standardization does not mean "deleting everything the eye cannot see." An invisible character may be **input noise**, or it may carry **linguistic meaning**, form a valid emoji, or control display direction. You must define the **field's purpose, approved policy, traceability, and quarantine conditions** before transforming anything.

## 1. The Real Problem: Two Strings Look Identical Yet Are Not Equal

Suppose a directory table contains the labels:

```text
R1: "  Trần Văn An  "
R2: "Trần Văn An"
R3: "Trần\u00A0Văn An"
R4: "Trần\u200BVăn An"
R5: "Trần Văn\tAn"
```

**Convention in examples:** The notation `\uXXXX` represents **one Unicode code point** in escaped notation, not six literal characters of backslash and letters in the source data. `\t` is a tab. In R3, `\u00A0` is **NO-BREAK SPACE (NBSP)**; in R4, `\u200B` is **ZERO WIDTH SPACE (ZWSP)**.

In the UI, R1–R5 may look nearly identical. However:

- R1 has leading/trailing spaces; R2 does not.
- R3 uses NBSP instead of a regular space between two words.
- R4 has an invisible line-break opportunity character between `Trần` and `Văn`; it is **not** a normal space.
- R5 has a tab, often rendered as wide spacing or differently depending on the environment.

With exact string comparison, `GROUP BY`, or raw-text lookup, these values may be treated as distinct. A `COUNT(DISTINCT label)` report can count multiple distinct labels for a single visual appearance. Conversely, **blindly collapsing everything into one value** is also dangerous: they might belong to **different entities** that happen to share a name after normalization.

### 1.1. Typical Defect Examples

| Symptom | Data or Root Cause | Consequence |
| --- | --- | --- |
| Searching for a name returns no results | Regular space differs from NBSP | Missed matches in search/filter/lookup |
| Two visually identical codes fail to JOIN | Key contains U+200B or U+FEFF | Missing reconciliation / false foreign key |
| Sudden spike in distinct value counts | Mixed Unicode space characters | Skewed cardinality and profiling |
| A field unexpectedly wraps in logs | Embedded Tab, CR, LF in data | Hard to read, potential log forging |
| Displayed string appears reversed | Bidi control characters | Readers may misinterpret display order |
| Product codes `00123` and `123` merge | Numeric cast or wrong-scope trim | Loss of distinct valid identifiers |
| Emoji "breaks" into multiple icons | Stripping ZERO WIDTH JOINER | Altered display/meaning |
| Accented letters get corrupted | Stripping combining marks or indiscriminate NFKC | Loss of linguistic information |

**Do not infer "data error" from "different bytes,"** and do not infer "same identity" from "same visual shape." The first task is *identification*, and only then *policy decision*.

## 2. Unicode Foundations: Characters, Code Points, and Bytes

A Unicode string has multiple representation layers:

1. **Code point:** values such as `U+0020`, `U+00A0`, `U+200B`.
2. **Encoding:** how code points are stored as bytes, typically UTF-8.
3. **Grapheme cluster:** the unit a user perceives as "one character," which can consist of **multiple code points**.
4. **Rendering:** fonts, browsers, applications, and bidi/line-break rules determine what appears on screen.

For example, the letter `á` can be represented as:

```text
U+00E1                LATIN SMALL LETTER A WITH ACUTE
U+0061 U+0301         LATIN SMALL LETTER A + COMBINING ACUTE ACCENT
```

Two strings can be **Unicode canonically equivalent** yet differ in bytes and code point length. **NFC** can normalize them to the same form; that does not mean the combining mark `U+0301` is garbage to be stripped. Vietnamese and many other languages use combining marks validly.

**Three counts can differ:** UTF-8 byte count, Unicode code point count, and the grapheme cluster count users see. PostgreSQL `length(text)`/`char_length(text)` counts characters per database representation, while `octet_length(text)` counts bytes. Java `String.length()` counts **UTF-16 code units**; `codePointCount` counts code points, which still does not equal grapheme cluster count.

### 2.1. Catalog of Characters to Recognize

| Character | Code | Group/Function | Key Consideration |
| --- | --- | --- | --- |
| SPACE | `U+0020` | Ordinary space | Commonly trimmed/collapsed in **single-line labels** |
| HORIZONTAL TAB | `U+0009` | Spacing control | Can be a valid delimiter in TSV |
| LINE FEED | `U+000A` | Newline control | Must preserve in multi-line text |
| CARRIAGE RETURN | `U+000D` | Return control | `CRLF` pair is common in Windows files |
| NO-BREAK SPACE | `U+00A0` | Non-breaking space | Can be valid in language/typography |
| FIGURE SPACE | `U+2007` | Digit-width space | Useful in certain numeric formatting |
| NARROW NO-BREAK SPACE | `U+202F` | Narrow non-breaking space | Meaningful in some languages' typography |
| IDEOGRAPHIC SPACE | `U+3000` | Full-width space | Can be valid in East Asian data |
| ZERO WIDTH SPACE | `U+200B` | Invisible break opportunity | Not inherently equal to SPACE or empty string |
| ZERO WIDTH NON-JOINER | `U+200C` | Controls character joining | Orthographically meaningful in some scripts |
| ZERO WIDTH JOINER | `U+200D` | Controls character ligature/joining | Crucial in many emoji sequences and scripts |
| WORD JOINER | `U+2060` | Invisible non-break | Not a space; do not strip globally |
| ZERO WIDTH NO-BREAK SPACE/BOM | `U+FEFF` | Common as BOM at start of file | Mid-string must inspect origin, never strip blindly |
| SOFT HYPHEN | `U+00AD` | Conditional hyphenation hint | Can affect layout; requires policy |
| LEFT-TO-RIGHT MARK / RIGHT-TO-LEFT MARK | `U+200E`/`U+200F` | Direction control | Can be necessary in bidirectional text |
| Bidi embedding/override/isolate | `U+202A–U+202E`, `U+2066–U+2069` | Display order control | Can be abused to mask content; requires review |
| COMBINING ACUTE ACCENT | `U+0301` | Combining mark | **Do not** treat as "invisible character to delete" |

**Separate two concepts:**

- Code points with the Unicode **`White_Space`** property do not necessarily match what a given library calls "whitespace."
- **Format characters (`Cf`)** such as ZWJ, ZWNJ, ZWSP, and bidi controls are not equivalent to a set of "bad characters." Validity depends on **language and field purpose**.

### 2.2. Control Characters Are More Than Line Breaks

Unicode controls include **C0** characters (e.g., `U+0000–U+001F`), `DEL U+007F`, and **C1 `U+0080–U+009F`**. They can enter via protocols, legacy files, hardware, copy/paste errors, or broken decoding.

Examples:

```text
"Alice\u000AADMIN=true"     -- injects LF into logged data
"code\u0000suffix"        -- NUL in input data before DB insert
"A\u0009B"                -- tab, possibly a delimiter in TSV
```

When reading from files or network streams, distinguish **characters allowed by the source format** from **characters allowed by the target field**. Tab is a meaningful delimiter in TSV but typically should not appear inside a transaction code. LF must be preserved in multi-line notes but may be prohibited in `customer_code`.

**PostgreSQL note:** the `text` type does not accept the NUL character (code point U+0000). You cannot "store first and replace in SQL" U+0000 via normal queries; it must be detected and handled at the **bytes/decoder/ingestion layer before writing**. PostgreSQL with UTF8 encoding also rejects invalid UTF-8 byte sequences inserted into `text`.

### 2.3. "Invisible" Characters Can Change Semantics

Some family/profession emojis use `U+200D ZERO WIDTH JOINER` to combine multiple emojis into **one displayed grapheme**. Blindly deleting ZWJ turns one icon into several icons and can alter meaning.

In cursive/joining scripts, ZWNJ/ZWJ control letterforms or word boundaries. For international person names, **globally deleting `U+200C` or `U+200D` is a transformation that risks corrupting names**.

Bidi controls can be valid in mixed Arabic/Hebrew and Latin text, yet can also cause readers to **misread** character order. For **machine codes, identifiers, and log-displayed strings**, detect and strictly control them; for **multilingual prose**, apply an appropriate policy instead of a global ban.

## 3. Why `trim()` and `\s` Are Not Enough

Runtimes define whitespace differently:

| Approach | Typical Scope | Limitation |
| --- | --- | --- |
| Java `String.trim()` | Strips leading/trailing code units `<= U+0020` | Ignores NBSP/ZWSP; may strip C0 controls at edges |
| Java `String.strip()` | Uses `Character.isWhitespace` at both ends | Does not treat certain NBSPs (`U+00A0`, `U+2007`, `U+202F`) as whitespace |
| Java `Character.isSpaceChar` | Detects space categories per Unicode | Differs from `isWhitespace`; does not replace explicit policy |
| Default Java regex `\s` | Depends on Unicode flag and Java regex spec | Does not catch all format characters; may differ from SQL |
| PostgreSQL `btrim(text)` | Strips regular spaces at edges by default | Does not handle all NBSP/ZWSP automatically |
| PostgreSQL `[[:space:]]` in regex | Whitespace class per engine/collation | Do not assume equivalence with Java or invisible detection |
| `Unicode NFC` | Canonical equivalence normalization | Does **not** replace NBSP with SPACE or delete ZWSP |
| `Unicode NFKC` | Compatibility normalization | Can alter symbols/identifiers without business approval |

**Never write a one-liner `TRIM(UPPER(...))` and call it comprehensive Unicode standardization.** Behavior is engine-dependent and mutates source information. Before using regex, specify the exact **set of code points** eligible for normalization on that field, and how each remaining group is handled.

### 3.1. How Do NFC and NFKC Differ?

- **NFC:** normalizes character composition per Unicode canonical rules. Suitable as a **contracted step** for much Vietnamese text to reconcile accented input methods.
- **NFD:** decomposes to canonical base and combining characters; useful in specialized text workflows, though decomposed marks must not be arbitrarily stripped.
- **NFKC/NFKD:** applies compatibility normalization; for instance, converting compatibility variants like fullwidth letters/digits or circled numbers into base forms.

NFKC can be helpful if the contract mandates unifying compatibility variants, but it is **not a semantically lossless transformation**. Never default to NFKC for **legal codes, passwords, auth tokens, digital signatures, audit strings, or products requiring original representation**.

**Warning:** Unicode normalization does not resolve **visually similar characters (confusables)**. Latin `A` and a lookalike from another script remain distinct code points. Spoofing prevention for names/IDs requires dedicated controls, not randomly deleting all non-ASCII characters.

## 4. Standardization Policy Must Be Field-Specific

A policy table aligns ingestion, SQL, Java, dashboards, and validation:

| Field | Permitted per Policy | Avoid Doing Automatically |
| --- | --- | --- |
| **Vietnamese single-line label** (`display_label_vi`) | NFC; trim SPACE; convert listed tab/NBSP to SPACE; collapse multiple SPACEs | Stripping ZWJ/ZWNJ, removing Vietnamese accents, picking canonical names by gut feel |
| **International person name** | NFC if approved; inspect code points and retain raw | Removing all `Cf` characters, deleting ZWNJ, stripping language-specific spaces |
| **Multi-line notes** | Unify CRLF/CR to LF per contract; NFC as needed | Collapsing all newlines to SPACE; stripping all formatting |
| **Order/transaction ID** | Prohibit/flag chars outside approved whitelist; ASCII trim if source specifies | Casting to numeric (drops leading zeros); deleting invisible chars and merging IDs |
| **SKU/part number** | Standardize strictly per identifier specification | Auto-uppercasing/removing hyphens/slashes; merging distinct SKUs |
| **Standard country/unit code** | Map via versioned catalog; validate domain | Treating uppercase as full standardization |
| **Address** | Standardize with address references while keeping raw; fix obvious technical spacing | Stripping diacritics, merging near-duplicate addresses into one location |
| **Email** | Validate/sanitize per contract, retain raw | Blindly lowercasing entire address or removing invisible chars without checking standards/providers |
| **Raw CSV/TSV** | Preserve bytes/files, parse per format, validate encoding | Stripping tabs/newlines before the parser splits columns |
| **Password, API token, signature** | Validate per dedicated rules without arbitrary alteration | Trimming, NFC, NFKC, or silently replacing whitespace unless protocol requires |

A complete policy should answer:

1. **Field and purpose:** `display_label_vi` for display, `external_id` for key matching, or multilingual `free_text`?
2. **Permitted code points:** defined via whitelist or versioned Unicode rules.
3. **Approved transformations:** trim, replacement, collapse, NFC, newline normalization.
4. **Characters to preserve:** combining marks, ZWJ in emoji, joining script context, specialized spaces.
5. **Conditions requiring review/quarantine:** NUL, out-of-policy controls, bidi override, unexpected characters in keys.
6. **Version, owner, and effective date** of the policy.
7. **Raw retention, change evidence, rollback capability**, and handling of canonical key collisions.

### 4.1. There Is No "One String-Clean Function" for Every Column

Examples:

```text
raw_name:       "  Trần\u00A0Văn   An  "
canonical_name: "Trần Văn An"      -- acceptable for display_label_vi

raw_sku:        "00123"
canonical_sku:  "123"              -- NOT acceptable if leading zeros are part of the ID

raw_note:       "Dòng 1\r\nDòng 2"
canonical_note: "Dòng 1\nDòng 2"  -- acceptable if newline policy is LF

raw_name:       "👩\u200D💻"
canonical_name: "👩💻"             -- changes visual meaning; DO NOT do automatically
```

Even when two `canonical_name` strings match, that **does not prove two customers are the same person**. Standardization only creates a *representation for comparison/display*, whereas entity merging requires dedicated keys/evidence.

## 5. A Safe, Traceable Standardization Pipeline

A controllable architecture:

```mermaid
flowchart TD
    A["Source bytes/JSON/CSV"] --> B["Encoding check & decoder"]
    B -->|Invalid UTF-8 / NUL policy| C["Quarantine source + evidence"]
    B -->|Valid| D["Store raw_text + source_ref"]
    D --> E["Code point profiling"]
    E --> F{"Per-field policy + version"}
    F -->|Prohibited / risky| G["REVIEW / REJECT, do not publish canonical"]
    F -->|Permitted| H["NFC / mapping / collapse / trim"]
    H --> I["Check invariants & collisions"]
    I -->|Collision / lost meaning| G
    I -->|Pass| J["Publish canonical + lineage + metrics"]
    J --> K["Downstream join/search/report"]
    G --> L["Owner verification / audited correction"]
    L --> I
```

### 5.1. Step 1: Decode Properly, Never Silently Replace Bad Bytes

A corrupted UTF-8 file may contain byte sequences that do not form valid code points. If a decoder **silently replaces errors with U+FFFD REPLACEMENT CHARACTER**, users may see `` in loaded data. That is a **signal to investigate**, though a legitimate U+FFFD actively sent by a source can also exist; seeing `` in the DB alone does not conclusively prove the source bytes were malformed.

In a strict pipeline:

- Verify the source's encoding and decoder mode.
- Use **error-reporting mode** rather than silent replacement when data preservation is required.
- For bad bytes, log **file/offset, source ID, error code, and raw byte evidence** in an access-controlled store.
- Never coerce source data into another encoding and repair it untraceably.
- Handle BOM at **start of file** per file format, rather than assuming every `U+FEFF` in any field is a valid BOM.

### 5.2. Step 2: Profile Before Modifying

Classify separately:

```text
ASCII_SPACE / HORIZONTAL_TAB / CR / LF
UNICODE_SPACE_NBSP / NARROW_NBSP / FIGURE_SPACE / IDEOGRAPHIC_SPACE
ZERO_WIDTH_SPACE / JOINER / NON_JOINER / WORD_JOINER
BIDI_CONTROL / BOM_MID_FIELD / SOFT_HYPHEN
OTHER_C0_C1_CONTROL / INVALID_ENCODING
COMBINING_MARK (track if needed, do not default to error)
```

Store distributions by `source_system`, `field_name`, `producer_version`, `partition`, and `snapshot_id`. Input patterns can shift after an upstream changes its input or CSV-export library.

### 5.3. Step 3: Apply Only Approved Transformations

For a **single-line Vietnamese label**, assume the policy:

1. Accept values that are valid Unicode post-decoder.
2. Apply **NFC** to standardize accent representation.
3. Map **approved spaces** to SPACE: tab, CR, LF, NBSP, FIGURE SPACE, NARROW NBSP, IDEOGRAPHIC SPACE. Mapping CR/LF to SPACE is **only appropriate** for this single-line field.
4. Collapse consecutive SPACEs into a single SPACE.
5. Trim leading and trailing SPACEs.
6. If encountering ZWSP, ZWJ, ZWNJ, WORD JOINER, misplaced BOM, bidi controls, or other controls: **flag for review**, do not auto-publish canonical.
7. Retain **raw**, **canonical candidate**, `normalization_version`, and change list.

A different policy for **multi-line notes** can retain LF instead of converting it to SPACE. A policy for **machine identifiers** can choose `REJECT` upon seeing tab/NBSP instead of replacing them.

### 5.4. Step 4: Verify Invariants

A controlled normalization function should satisfy:

- **Idempotence:** `normalize(normalize(x)) = normalize(x)` for policy-accepted inputs.
- **Determinism:** same raw, field, policy version, and Unicode environment → same canonical.
- **Raw preservation:** canonical is derived; raw remains re-inspectable.
- **No silent ID merging:** normalization that turns two distinct raw keys into one canonical must undergo collision checks.
- **Clear classification:** `UNCHANGED`, `NORMALIZED`, `REVIEW`, `REJECT`, or `MISSING_INPUT`.
- **Point-in-time policy:** changing Unicode version, mappings, or case rules can alter results and must be versioned.

Do not equate `changed=true` with severe quality defects like `REJECT`. Extra whitespace may be safely fixed per contract; a bidi override in a transaction ID may warrant halting publication immediately.

## 6. Scenarios Requiring Different Handling

| Input | Field | Illustrative Policy | Outcome |
| --- | --- | --- | --- |
| `"  Trần  Văn An  "` | `display_label_vi` | Collapse SPACE, trim | `NORMALIZED` to `"Trần Văn An"` |
| `"Trần\u00A0Văn An"` | `display_label_vi` | Approved NBSP → SPACE | `NORMALIZED` |
| `"Trần\u200BVăn An"` | `display_label_vi` | ZWSP not auto-remediated | `REVIEW` |
| `"A\tB"` | `external_id` | ID cannot contain tab | `REJECT/REVIEW`, do not collapse to `"A B"` |
| `"Dòng 1\r\nDòng 2"` | `multi_line_note` | CRLF → LF, keep line breaks | `NORMALIZED` per dedicated policy |
| `"👩\u200D💻"` | International `display_name` | ZWJ may carry emoji meaning | Keep or review per context |
| `"Nguyê\u0303n"` | Accented name | Approved NFC | May alter code point form while keeping meaning |
| `"00123"` | SKU | Preserve verbatim | `UNCHANGED` |
| `"123\u202E4"` | `transaction_id` | Bidi override disallowed | `REJECT/REVIEW` with safe evidence |
| U+0000 in input bytes | Field loading to PostgreSQL `text` | Detect at ingestion | `REJECT` before DB write |

**Policy for a character depends on the field.** Do not design a `removeInvisibleChars(input)` helper applied across all columns without knowing data semantics. Indiscriminate "cleaning" can make outputs look prettier while **destroying accuracy and uniqueness**.

## 7. PostgreSQL: Reproducible Unicode Test Data

The following examples use PostgreSQL with **UTF8 database encoding**. No out-of-scope tables are created; `WITH ... VALUES` blocks serve as illustrative query inputs.

```sql
WITH sample(id, source_system, raw_label) AS (
    VALUES
        (1, 'crm',
            '  Trần' || chr(160) || 'Văn   An  '),
        (2, 'crm', 'Trần Văn An'),
        (3, 'crm',
            'Trần' || chr(8203) || 'Văn An'),
        (4, 'import',
            'Công' || chr(9) || 'ty A'),
        (5, 'import',
            'Nhóm' || chr(8239) || 'B')
)
SELECT
    id,
    source_system,
    raw_label,
    char_length(raw_label) AS codepoint_length_in_utf8_database,
    octet_length(raw_label) AS utf8_bytes,
    encode(convert_to(raw_label, 'UTF8'), 'hex') AS utf8_hex
FROM sample
ORDER BY id;
```

**Explanation:**

- `chr(160)` is NBSP `U+00A0`; `chr(8203)` is ZWSP `U+200B`; `chr(9)` is TAB; `chr(8239)` is NARROW NBSP.
- `octet_length` typically exceeds `char_length` when Vietnamese or multi-byte Unicode characters are present.
- `encode(convert_to(...,'UTF8'),'hex')` gives a comparable byte representation. Never judge strings solely by UI rendering.
- Once `text` is loaded into PostgreSQL, it has already passed the database's encoding constraints; diagnosing **invalid bytes before ingestion** must happen at the file/decoder layer. You cannot simulate U+0000 inside PostgreSQL `text` via `chr(0)` hoping to clean it later.

### 7.1. Positional Code Point Analysis

In UTF8 PostgreSQL, `ascii` on a Unicode character returns its code point; `substr(text, position, 1)` extracts one character by position. We can detect notable characters:

```sql
WITH sample(id, raw_label) AS (
    VALUES
      (1, 'Trần' || chr(160) || 'Văn'),
      (2, 'Trần' || chr(8203) || 'Văn'),
      (3, 'A' || chr(9) || 'B' || chr(10) || 'C'),
      (4, 'X' || chr(8239) || 'Y'),
      (5, 'R' || chr(8205) || 'S')
),
codepoints AS (
    SELECT
        s.id,
        g.pos,
        ascii(substr(s.raw_label, g.pos, 1)) AS cp
    FROM sample AS s
    CROSS JOIN LATERAL
        generate_series(1, char_length(s.raw_label)) AS g(pos)
)
SELECT
    id,
    pos,
    'U+' || lpad(upper(to_hex(cp)), 4, '0') AS codepoint,
    CASE
      WHEN cp IN (9, 10, 13)
        THEN 'TAB_CR_LF'
      WHEN cp IN (160, 8199, 8239, 12288)
        THEN 'UNICODE_SPACE'
      WHEN cp IN (8203, 8204, 8205, 8288, 65279)
        THEN 'INVISIBLE_FORMAT_NEEDS_POLICY'
      WHEN cp BETWEEN 0 AND 31
        OR cp BETWEEN 127 AND 159
        THEN 'CONTROL_REVIEW'
      ELSE 'OTHER'
    END AS character_class
FROM codepoints
WHERE cp IN (
        9, 10, 13, 160, 8199, 8239, 12288,
        8203, 8204, 8205, 8288, 65279
    )
   OR cp BETWEEN 0 AND 31
   OR cp BETWEEN 127 AND 159
ORDER BY id, pos;
```

**Note:** This is an **illustrative diagnostic list**, not exhaustive of all Unicode properties. It does not detect every format/bidi control in the Unicode standard. In production, maintain an approved code point catalog and test versions as needed (e.g., adding `U+202A–U+202E` and `U+2066–U+2069` when controlling bidi).

For very large tables, generating one row per **code point of every row** can consume significant CPU/RAM. Profile via reasoned sampling, partitions, or inspection streams to scope issues, then enforce efficient rules at ingress; do not blindly run character expansion across the entire warehouse every minute.

## 8. PostgreSQL: Standardizing a Single-Line Vietnamese Label

Assume **policy `LABEL_VI_SINGLE_LINE_V1`**:

- Normalize to NFC.
- TAB, CR, LF, NBSP, FIGURE SPACE, NARROW NBSP, IDEOGRAPHIC SPACE → SPACE.
- Collapse consecutive SPACEs into one SPACE and trim leading/trailing edges.
- Control characters **other than** tab/CR/LF, unhandled invisible format characters, or bidi controls → **REVIEW**. Do not publish canonical values from data requiring review.
- Do not modify raw, change casing, strip accents, or apply NFKC.

### 8.1. Explicit Mapping Instead of Trusting Regex `\s`

```sql
WITH sample(id, raw_label) AS (
    VALUES
      (1, '  Trần' || chr(160) || 'Văn   An  '),
      (2, 'Trần Văn An'),
      (3, 'Trần' || chr(8203) || 'Văn An'),
      (4, 'Công' || chr(9) || 'ty A'),
      (5, 'Nhóm' || chr(8239) || 'B')
),
diagnostic AS (
    SELECT
        s.id,
        COUNT(*) FILTER (
            WHERE c.cp IN (
                8203, 8204, 8205, 8288, 65279,
                8206, 8207, 8234, 8235, 8236, 8237,
                8238, 8294, 8295, 8296, 8297
            )
        ) AS invisible_or_bidi_count,
        COUNT(*) FILTER (
            WHERE (c.cp BETWEEN 0 AND 31
                    AND c.cp NOT IN (9, 10, 13))
               OR c.cp BETWEEN 127 AND 159
        ) AS disallowed_control_count
    FROM sample AS s
    LEFT JOIN LATERAL (
        SELECT ascii(substr(
            s.raw_label, g.pos, 1
        )) AS cp
        FROM generate_series(
            1, char_length(s.raw_label)
        ) AS g(pos)
    ) AS c ON true
    GROUP BY s.id
),
mapped AS (
    SELECT
        s.id, s.raw_label,
        translate(
            s.raw_label,
            chr(9) || chr(10) || chr(13)
            || chr(160) || chr(8199)
            || chr(8239) || chr(12288),
            repeat(' ', 7)
        ) AS mapped_whitespace
    FROM sample AS s
),
normalized AS (
    SELECT
        m.id, m.raw_label,
        normalize(
            btrim(regexp_replace(
                m.mapped_whitespace, ' +', ' ', 'g'
            )),
            NFC
        ) AS canonical_candidate
    FROM mapped AS m
)
SELECT
    n.id,
    n.raw_label,
    CASE
        WHEN d.invisible_or_bidi_count > 0
          OR d.disallowed_control_count > 0
            THEN NULL
        ELSE n.canonical_candidate
    END AS publishable_label,
    CASE
        WHEN d.invisible_or_bidi_count > 0
          OR d.disallowed_control_count > 0
            THEN 'REVIEW'
        WHEN n.canonical_candidate IS DISTINCT FROM n.raw_label
            THEN 'NORMALIZED'
        ELSE 'UNCHANGED'
    END AS normalization_outcome,
    d.invisible_or_bidi_count,
    d.disallowed_control_count,
    'LABEL_VI_SINGLE_LINE_V1' AS normalization_version
FROM normalized AS n
JOIN diagnostic AS d USING (id)
ORDER BY n.id;
```

**Expected result:**

- R1: `"  Trần Văn   An  "` → `"Trần Văn An"`, `NORMALIZED`.
- R2: remains `"Trần Văn An"`, `UNCHANGED`.
- R3: contains `U+200B`, `REVIEW`, `publishable_label=NULL`; does not guess whether ZWSP should become SPACE or be stripped.
- R4: TAB is converted to SPACE per policy, `"Công ty A"`.
- R5: NARROW NBSP is converted to SPACE per policy, `"Nhóm B"`.

**Key takeaways:**

1. `translate` maps each character in the second argument to the corresponding position in the third argument. Here **seven** characters map to **seven spaces**.
2. `regexp_replace(...,' +',' ','g')` collapses only **ASCII SPACE** after approved spaces have been mapped to SPACE. We do **not** rely on the Unicode scope of `[[:space:]]`.
3. `normalize(..., NFC)` requires PostgreSQL Unicode normalization support and UTF8 database encoding. If unavailable in your environment, apply versioned NFC in the application/ETL tier rather than assuming the function exists.
4. The risk checklist is **not exhaustive of all Unicode**; expand per security policy, scripts/languages, and data versions.
5. Strings already inside PostgreSQL `text` cannot contain NUL; NUL and malformed UTF-8 must be detected **prior to ingestion**.
6. `publishable_label=NULL` in the example is solely a **signal blocking canonical publication**. It does not mean setting raw to NULL or deleting the record. Keep raw and evidence for investigation.

### 8.2. Never Run Direct `UPDATE` on Raw

A harmful pattern:

```sql
-- DO NOT run this kind of update on raw data.
-- UPDATE raw_contacts
-- SET external_id = btrim(external_id);
```

The problem is losing visibility into which characters the original `external_id` contained and how many distinct IDs existed before trimming. Especially if the column is a referenced key for another table, updating in place can cause **collisions**, broken foreign keys, or falsify identity facts.

Use a derived layer:

```text
raw_value       -- immutable or fully versioned
canonical_value -- published only when outcome permits
policy_version
outcome
reason_codes
source_snapshot_id
run_id
evaluated_at
evidence_ref
```

## 9. Detecting Collisions After Key Normalization

For IDs/SKUs, **two distinct raw keys can collapse into one canonical key**. This is a **uniqueness and referential integrity** risk far greater than a display bug.

Suppose a system **has an approved policy** stating that leading/trailing ASCII SPACEs on `external_ref` are input noise:

```text
raw_ref = "A-001"
raw_ref = " A-001 "
=> canonical_ref = "A-001"
```

These could be the same code entered twice, or two rows for distinct entities entered erroneously. **Normalization cannot decide whether to merge or which row to keep.**

### 9.1. SQL to Detect Multiple Raw Keys Sharing a Canonical Key

```sql
WITH sample(id, raw_ref) AS (
    VALUES
      (1, 'A-001'),
      (2, ' A-001 '),
      (3, 'B-002'),
      (4, 'B-002'),
      (5, '00123'),
      (6, '123')
),
standardized AS (
    SELECT
        id,
        raw_ref,
        btrim(raw_ref, ' ') AS canonical_ref
    FROM sample
    -- Illustrates approved policy only: trim outer ASCII SPACEs.
),
groups AS (
    SELECT
        canonical_ref,
        COUNT(*) AS row_count,
        COUNT(DISTINCT raw_ref) AS raw_variant_count,
        ARRAY_AGG(id ORDER BY id) AS evidence_row_ids
    FROM standardized
    GROUP BY canonical_ref
)
SELECT
    canonical_ref,
    row_count,
    raw_variant_count,
    evidence_row_ids,
    CASE
      WHEN row_count > 1 AND raw_variant_count > 1
        THEN 'CANONICAL_COLLISION_DIFFERENT_RAW'
      WHEN row_count > 1
        THEN 'DUPLICATE_CANONICAL_KEY'
      ELSE 'UNIQUE_CANONICAL_KEY'
    END AS collision_class
FROM groups
ORDER BY canonical_ref;
```

Result:

- `A-001` has two distinct raw values and one canonical → `CANONICAL_COLLISION_DIFFERENT_RAW`.
- `B-002` has two identical raw rows → `DUPLICATE_CANONICAL_KEY`, not necessarily caused by trimming.
- `00123` and `123` must **remain two distinct canonical keys** because policy forbids stripping leading zeros.

If a key is unique only **within a tenant/source**, group by `(tenant_id, canonical_ref)` rather than globally. If the field is a customer name label, name collisions **do not prove duplicate entities**; dedicated business IDs and an entity-resolution contract are required.

### 9.2. Collisions Differ from Harmless Formatting Changes

A string changing (`raw != canonical`) is a **change**, not necessarily a duplicate. A `collision` exists only when **multiple records or multiple raw values** map to the same canonical within the **key scope**. Report:

| Metric | Interpretation |
| --- | --- |
| `normalization_changed_rows` | Rows where canonical differs from raw per policy |
| `canonical_collision_groups` | Canonical key groups with multiple raw variants or rows per definition |
| `rows_in_collision_groups` | Rows belonging to those at-risk groups |
| `incomplete_key_rows` | Rows missing an ID, unable to participate in checks |
| `review_required_rows` | Rows with characters/transforms needing a decision |
| `published_canonical_rows` | Rows passing rules, ready for downstream use |

**Safety rule:** Never update primary keys, foreign keys, or unique indexes based on canonicalization without calculating the **colliding key set**, rollout order, rollback plan, and downstream consumer impact.

## 10. Java 17+: Policy-Driven Standardization and Outcome Classification

This snippet illustrates a **Vietnamese single-line label**. It:

- Preserves raw intact.
- Applies **NFC** and maps only the listed whitespace set.
- Distinguishes `UNCHANGED`, `NORMALIZED`, `REVIEW`, `MISSING_INPUT`.
- Upon seeing unapproved control/format characters, **withholds canonical publication**, retains **code-point-level** evidence, and avoids logging sensitive raw text directly.
- Avoids using `String.trim()` or `replaceAll("\\s+", " ")` as a blanket policy.

```java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public class UnicodeLabelStandardizer {
    enum Outcome {
        UNCHANGED, NORMALIZED, REVIEW, MISSING_INPUT
    }

    record Result(
        String raw,
        String publishableCanonical,
        Outcome outcome,
        List<String> reasonCodes,
        String policyVersion
    ) {}

    private static final String POLICY =
        "LABEL_VI_SINGLE_LINE_V1";

    // Only map approved whitespace for single-line labels.
    static boolean toOrdinarySpace(int cp) {
        return cp == 0x0020
            || cp == 0x0009   // TAB
            || cp == 0x000A   // LF
            || cp == 0x000D   // CR
            || cp == 0x00A0   // NBSP
            || cp == 0x2007   // FIGURE SPACE
            || cp == 0x202F   // NARROW NBSP
            || cp == 0x3000;  // IDEOGRAPHIC SPACE
    }

    static boolean needsManualReview(int cp) {
        if (Character.getType(cp) == Character.FORMAT) {
            // Includes many format chars like ZWSP/ZWJ/ZWNJ/bidi.
            // Do not delete: requires linguistic context decision.
            return true;
        }
        // C0/C1 controls excluding mapped TAB/LF/CR.
        if (Character.getType(cp) == Character.CONTROL
                && !toOrdinarySpace(cp)) {
            return true;
        }
        return false;
    }

    static String hexCodePoint(int cp) {
        return String.format("U+%04X", cp);
    }

    static Result standardize(String raw) {
        if (raw == null) {
            return new Result(
                null, null, Outcome.MISSING_INPUT,
                List.of("NULL_VALUE"), POLICY
            );
        }

        String nfc = Normalizer.normalize(
            raw, Normalizer.Form.NFC
        );
        Set<String> reasons = new LinkedHashSet<>();

        // Pre-scan: do not publish if characters require review.
        for (int i = 0; i < nfc.length();) {
            int cp = nfc.codePointAt(i);
            i += Character.charCount(cp);
            if (needsManualReview(cp)) {
                reasons.add(
                    "REVIEW_CODEPOINT_" + hexCodePoint(cp)
                );
            }
        }
        if (!reasons.isEmpty()) {
            return new Result(
                raw, null, Outcome.REVIEW,
                List.copyOf(reasons), POLICY
            );
        }

        StringBuilder canonical = new StringBuilder();
        boolean pendingSpace = false;
        for (int i = 0; i < nfc.length();) {
            int cp = nfc.codePointAt(i);
            i += Character.charCount(cp);
            if (toOrdinarySpace(cp)) {
                // Leading/trailing spaces are not appended.
                if (canonical.length() > 0) {
                    pendingSpace = true;
                }
                continue;
            }
            if (pendingSpace) {
                canonical.append(' ');
                pendingSpace = false;
            }
            canonical.appendCodePoint(cp);
        }

        String value = canonical.toString();
        Outcome outcome = value.equals(raw)
            ? Outcome.UNCHANGED : Outcome.NORMALIZED;
        if (value.isEmpty()) {
            // Whitespace-only fields need a separate completeness rule.
            reasons.add("BLANK_AFTER_NORMALIZATION");
        }
        return new Result(
            raw, value, outcome, List.copyOf(reasons), POLICY
        );
    }

    public static void main(String[] args) {
        String nbsp = new String(Character.toChars(0x00A0));
        String zwsp = new String(Character.toChars(0x200B));

        Result first = standardize(
            "  Trần" + nbsp + "Văn   An  "
        );
        System.out.println(first.publishableCanonical());
        // Trần Văn An
        System.out.println(first.outcome());
        // NORMALIZED

        Result suspicious = standardize(
            "Trần" + zwsp + "Văn An"
        );
        System.out.println(suspicious.outcome());
        // REVIEW
        System.out.println(suspicious.publishableCanonical());
        // null: not yet published

        // "a" + COMBINING ACUTE ACCENT is NFC-normalized to "á".
        Result accent = standardize("a" + (char) 0x0301);
        System.out.println(accent.publishableCanonical());
        // á
    }
}
```

### 10.1. Why Scan by Code Point Instead of by `char`?

Java `String` uses UTF-16; a code point outside the Basic Multilingual Plane (such as many emojis) uses **two `char` values**, known as a surrogate pair. Iterating with `charAt(i)` and removing characters by code unit can **corrupt a valid code point**. Use `codePointAt(i)` and advance the index with `Character.charCount(cp)` to avoid splitting valid surrogate pairs.

**Limitation:** A code point still does not guarantee **a single grapheme cluster**. Combining marks/variation selectors and emoji ZWJ sequences can span multiple code points. The code **does not interfere with grapheme structure**; it intentionally preserves characters outside the approved mapping or returns REVIEW for format characters.

### 10.2. Why Not Use `Character.isWhitespace` as the Whole Policy?

Certain NBSPs (`U+00A0`, `U+2007`, `U+202F`) are normally **not** considered whitespace by `Character.isWhitespace`. Meanwhile, `String.trim()` relies on an outdated character threshold. Hence we use an **explicit set of code points** approved for `LABEL_VI_SINGLE_LINE_V1`, avoiding silent library-version decisions.

**Align SQL and Java:** SQL uses `translate` with the same codes, and Java uses `toOrdinarySpace` with the same list. If a policy update adds another space type, bump the **policy version**, update both engines, and re-run tests. If Java returns REVIEW while SQL returns NORMALIZED, treat that as a **rule implementation inconsistency**, not a cue to accept one arbitrarily.

### 10.3. Extending to Identifier Keys

For `external_id` or `transaction_id`, **do not reuse** the label function above. A different contract example:

```text
EXTERNAL_ID_V1:
- accept only [A-Z0-9_-] (character set per approved domain)
- allow or disallow leading/trailing SPACE: must be stated explicitly
- never auto-convert lowercase/uppercase if namespace is case-sensitive
- never strip ZWSP/ZWNJ/ZWJ/BOM to turn an invalid ID into a different ID
- any normalization capable of collision must pass uniqueness/owner gate
```

If a legitimate source generates IDs strictly from an ASCII whitelist, finding `U+200B` in an ID usually signals an **input contract violation**, not a reason to strip it and JOIN onto another transaction.

## 11. Data Quality Metrics for Character Standardization

A standardization job should log at least:

| Metric | Formula / Illustration | Meaning |
| --- | --- | --- |
| `target_rows` | Total rows in snapshot and scope | Initial denominator |
| `non_null_input_rows` | Rows with non-null raw field | Separates completeness from formatting |
| `profiled_rows` | Rows successfully checked for code points/encoding | Inspection coverage |
| `normalization_changed_rows` | Rows permitted to normalize whose canonical differs from raw | Transformation scope |
| `unchanged_rows` | Rows passing policy without needing changes | Not synonymous with accuracy |
| `review_rows` | Rows containing characters/transforms needing human verification | Withhold canonical before approval |
| `reject_rows` | Rows violating mandatory policy or failing decoding | Require remediation/quarantine |
| `blank_after_normalization_rows` | Non-null raw yet empty canonical | Potential post-trim completeness failure |
| `ascii_space_trim_count` | Rows with leading/trailing SPACE that were trimmed | Identifies input noise |
| `unicode_space_conversion_count` | Rows containing mapped Unicode spaces | Source defect analysis |
| `unexpected_control_count` | Rows with out-of-policy control chars | Data/log security risk |
| `invisible_format_review_count` | Rows containing format chars requiring review | Detects sources emitting ZWSP/ZWJ/bidi |
| `canonical_collision_groups` | Canonical key groups colliding within scope | Uniqueness/reference risk |
| `normalization_error_rows` | Engine/decoder failures | Do not count as "unchanged" |

Ratios should state their **denominators**:

\[
\text{Changed share}=
\frac{\text{normalization\_changed\_rows}}
{\text{profiled\_non\_null\_rows}},
\]

\[
\text{Review share}=
\frac{\text{review\_rows}}
{\text{profiled\_non\_null\_rows}},
\]

\[
\text{Profile coverage}=
\frac{\text{profiled\_rows}}
{\text{target\_rows}}.
\]

If the denominator is 0, the ratio is **`NULL`/unevaluatable**, never 0% errors or 100% clean. Outcomes should be **mutually exclusive at the row level** to verify totals, whereas reason codes like `HAS_NBSP`, `HAS_TAB`, `HAS_BIDI` **can co-occur**; never sum reason counts and call that the unique failing row count.

### 11.1. SQL Aggregation by Normalization Outcome

Suppose inspection results are stored in:

```text
dq_string_normalization_results(
    run_id TEXT,
    snapshot_id TEXT,
    field_name TEXT,
    source_system TEXT,
    row_ref TEXT,
    normalization_version TEXT,
    outcome TEXT,      -- UNCHANGED/NORMALIZED/REVIEW/REJECT/MISSING_INPUT/ERROR
    raw_fingerprint TEXT,
    canonical_fingerprint TEXT,
    reason_codes TEXT[]
)
```

```sql
SELECT
    source_system,
    field_name,
    normalization_version,
    COUNT(*) AS target_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'UNCHANGED'
    ) AS unchanged_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'NORMALIZED'
    ) AS normalized_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'REVIEW'
    ) AS review_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'REJECT'
    ) AS rejected_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'MISSING_INPUT'
    ) AS missing_input_rows,
    COUNT(*) FILTER (
        WHERE outcome = 'ERROR'
    ) AS evaluation_error_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'NORMALIZED'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE outcome IN (
                    'UNCHANGED', 'NORMALIZED', 'REVIEW', 'REJECT'
                )
            ), 0
        ), 2
    ) AS normalization_changed_pct_on_profiled_nonnull,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE outcome = 'REVIEW'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE outcome IN (
                    'UNCHANGED', 'NORMALIZED', 'REVIEW', 'REJECT'
                )
            ), 0
        ), 2
    ) AS review_pct_on_profiled_nonnull
FROM dq_string_normalization_results
WHERE run_id = 'dq-normalize-20261210-01'
  AND snapshot_id = 'contacts-20261210-v1'
GROUP BY source_system, field_name, normalization_version
ORDER BY source_system, field_name, normalization_version;
```

**Denominator note:** In this example, `ERROR` and `MISSING_INPUT` records are excluded from the `profiled_nonnull` denominator; always report those counts and the profile coverage rate too so unevaluated data is not hidden. `REVIEW` and `REJECT` have input data held back by policy, so they stay in the denominator when measuring changed/review shares over inspected data.

If `normalization_results` contains duplicate rows due to retries, `COUNT(*)` will inflate results. Enforce one active outcome per `(run_id,snapshot_id,field_name,row_ref,normalization_version)` or select the valid revision.

## 12. Standardization Can Alter Other Quality Dimensions

### 12.1. Uniqueness

If after `BTRIM` multiple keys become `A-001`, `COUNT(DISTINCT canonical_key)` drops. That may reveal upstream input defects or collisions induced by the normalization rule itself. Report **raw key counts, canonical key counts, collision group counts, and affected rows**.

**Do not** conclude "canonical-key collision means we can deduplicate." Identifiers must obey namespaces and source evidence; two distinct raw IDs may represent two distinct entities despite matching after transformation.

### 12.2. Referential Integrity

A child key containing NBSP will fail to JOIN against a parent key with SPACE. If canonicalization is approved and identical on both sides, the JOIN may succeed. However:

- There could be **multiple parent canonical keys** due to collisions.
- Child and parent may use **different policy versions**.
- Fixing keys on one side without updating relationships can create orphans or wrong joins.

The right process reconciles **key mappings**, checks uniqueness/coverage, and aligns versions across both sides; do not just strip whitespace in one table and declare relationships fixed.

### 12.3. Accuracy

Standardizing labels usually makes data **easier to read and compare**, but does not confirm that a person's name or address is **factually true**. A label with exactly one SPACE between words can still be the wrong name. Conversely, removing ZWNJ from a valid name makes data **less accurate**.

### 12.4. Completeness and Validity

Raw `"   "` is not storage `NULL`, yet after trimming it becomes empty. If the field requires substantive content, flag `BLANK_AFTER_NORMALIZATION` and trigger the related **completeness** rule.

A string with `U+200B` in a machine ID can be a **validity violation** under the whitelist, even if a user sees it as a normal ID.

### 12.5. Consistency and Timeliness

If Java and SQL apply different whitespace rules, two pipelines will emit different canonicals, causing a **consistency mismatch**. If a heavy normalization job slows publication past SLA, it also degrades **timeliness**. Measure both change counts and processing latency rather than optimizing one dimension at the expense of others.

## 13. Security: Invisible Characters Are a Signal, Not the Entire Defense

Bidi, newline, control, and confusable characters can enable:

- **Log forging:** newlines or CRs can make user data appear as a new system log entry.
- **Display spoofing:** direction control characters can make a string look reversed from its true order.
- **Identifier spoofing:** visually identical code points trick viewers into confusing two keys.
- **Parser confusion:** unquoted tabs/newlines can shift CSV/TSV columns.
- **Search ambiguity:** inconsistent canonicalization causes search results to differ across systems.

Mitigations:

1. **Context-appropriate escaping in logs and UI**; never render raw controls as commands or formatting.
2. Enforce **schema input validation**; normalization does not replace parameterized queries, output encoding, and authentication.
3. For sensitive IDs, use owner-managed whitelists and confusable controls where needed rather than silent ID mutation.
4. Log safe evidence: code point, position, field name, source row ID, rule version. Avoid logging full PII or tokens.
5. Keep raw data in a store with proper permissions, retention, and auditing; never rely on plain hashes as proof of anonymization.

**Example of evidence without exposing the full value:**

```json
{
  "run_id": "dq-normalize-20261210-01",
  "rule_id": "DQ.TEXT.LABEL_VI_UNICODE_STANDARDIZATION",
  "rule_version": "1.0.0",
  "normalization_version": "LABEL_VI_SINGLE_LINE_V1",
  "dimension": "VALIDITY",
  "scope_type": "FIELD",
  "scope_key": {
    "dataset": "customer_labels",
    "row_ref": "row-128",
    "field_name": "display_label_vi"
  },
  "snapshot_id": "labels-20261210-v1",
  "outcome": "REVIEW",
  "reason_codes": ["REVIEW_CODEPOINT_U+200B"],
  "codepoint_evidence": [
    {"codepoint": "U+200B", "position_codepoint": 5}
  ],
  "raw_evidence_ref": "restricted-evidence:label-128-v1",
  "as_of": "2026-12-10T05:00:00Z",
  "owner": "crm-data-steward",
  "remediation_state": "OPEN"
}
```

**Code point positioning:** `position_codepoint` is a code-point index, which may not equal **byte offset**, Java UTF-16 index, or display column. When recording evidence, state the coordinate system (0-based or 1-based) and mapping version. In the JSON above, the position is illustrative; production code must compute it directly from raw rather than hardcoding.

## 14. Operations and Remediation Workflow

```mermaid
flowchart TD
    A["Ingest + raw evidence"] --> B["UTF-8/encoding check"]
    B -->|Fail| C["REJECT: byte/decoder error"]
    B -->|Pass| D["Field-level codepoint profiling"]
    D --> E{"Applicable policy?"}
    E -->|Missing or ambiguous| F["POLICY_NOT_READY"]
    E -->|Available| G["Normalize allowed chars + NFC"]
    G --> H{"Disallowed / suspicious?"}
    H -->|Yes| I["REVIEW/REJECT + evidence"]
    H -->|No| J["Collision + idempotence check"]
    J -->|Risky collision| I
    J -->|Pass| K["Publish versioned canonical"]
    K --> L["Metrics + monitoring + downstream"]
    C --> M["Owner verifies & fixes source"]
    F --> M
    I --> M
    M --> N["Audited backfill/reprocess"]
    N --> D
```

### 14.1. Quarantine at the Right Level

- For a **display label** with NBSP per an approved rule: publish canonical, retain raw, and record `NORMALIZED`.
- For a **transaction ID** containing ZWSP: do not collapse it onto another ID; hold the record in review to protect financial operations tied to that key.
- For **multi-line notes**: newlines are data; escape properly in logs and render cleanly rather than treating them as semantic errors.
- For **emojis or international names** containing ZWJ/ZWNJ: apply field/language-approved policy before altering anything.
- For **bad bytes/NUL in input payloads**: quarantine before the database layer if the target cannot represent them faithfully.

Downstream steps may read **raw** for auditing, but must not use a **canonical under REVIEW** for JOINs/merges. Document which tasks may proceed when canonicals are unapproved.

### 14.2. Monitoring by Source and Version

A useful alert includes:

```text
rule_id, normalization_version, dataset, field,
source_system, producer_version, partition/snapshot,
target_count, profiled_count, normalized_count,
review_count, unexpected_control_count,
canonical_collision_groups, sample_evidence_ref,
as_of, owner, severity
```

For example, a sharp rise in `review_rows` right after an application updates its Excel export library warrants investigation. The new library may be emitting NBSP/ZWSP or valid formatting conventions may have changed. **Do not** aggressively loosen an "invisible-remover" just to silence alerts; identify the source and its impact on identifiers.

### 14.3. Policy Changes Require Controlled Rollout

Suppose v1 trims only ASCII SPACE, and v2 adds NBSP → SPACE mapping:

1. Run v2 in **shadow/dry-run** mode on a reproducible snapshot.
2. Compare changed row counts, collision groups, JOIN/uniqueness errors, and review queues between v1 and v2.
3. Confirm impact on keys already consumed downstream, caches/indexes, and historical reconciliations.
4. Obtain data owner sign-off, documenting rationale and test cases.
5. Publish v2 with its version; if backfilling, keep raw and `previous_canonical`/run metadata for rollback.
6. Monitor post-rollout; never merge v1 and v2 metrics into an unannotated single trend line.

## 15. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Relying only on `trim()` | NBSP/ZWSP remain, distinct counts still skew | Profile code points, explicit policy |
| Using `\s+` and assuming all invisibles are handled | Misses `Cf` chars or runtimes differ on character classes | Define code-point list and test SQL–Java parity |
| Stripping all `Cf` characters | Breaks emoji ZWJ, ZWNJ in scripts | Review per field/script, never strip globally |
| Stripping all combining marks | Drops Vietnamese accents, corrupts names | Use NFC, never delete combining marks |
| Applying NFKC to every field | Merges symbols/codes with distinct meanings | Use only under tested contracts |
| Converting CR/LF to SPACE in notes | Loses paragraph structure | Separate multiline policy, CRLF→LF if approved |
| Stripping tabs in TSV before parsing | Shifts columns and breaks delimiters | Parse file format before cleaning fields |
| Mixing byte, code point, and grapheme indexes | Wrong evidence positions | Specify index/offset unit explicitly |
| Treating U+FFFD as always a decode error | False conclusions when sent intentionally by source | Inspect raw bytes/decoder logs |
| Running SQL to strip U+0000 in PostgreSQL `text` | Cannot insert NUL strings into `text` | Block/inspect before the DB |
| Modifying raw in place | Destroys evidence, blocks rollback | Immutable raw + derived canonical |
| Normalizing IDs such that two keys collapse | Violates uniqueness, FKs, merges people | Collision gate + owner approval |
| Comparing strings by UI glyph | Misses byte/code-point differences | Hex/codepoint diagnostics |
| Treating changed row count as error row count | Conflates permitted fixes with review items | Separate outcomes and reasons |
| Measuring only published rows | Hides REJECT/REVIEW from denominator | Report target/profile coverage and outcome counts |
| Not versioning Unicode/policy | Results shift across runtimes, hard to trace | Version rules, policies, and source snapshots |
| Logging raw control characters | Log forging or data leakage | Escape and use secure evidence refs |
| Retries inserting duplicate results | Dashboards overcount failures | Idempotent keys / approved revisions |

## 16. Case Study Exercise

A pipeline ingests contacts and customer codes from a CRM app. There are two fields:

- `display_label_vi`: a **single-line Vietnamese** label using policy `LABEL_VI_SINGLE_LINE_V1` as in Section 8.
- `external_ref`: a **character-sensitive identifier**, composed of letters/digits/hyphens per source spec. Unexpected characters must not be auto-fixed; trim leading/trailing ASCII SPACE **only if** the source confirms it as export noise; check for collisions before using as a key.

Illustrative input set:

| Row | `display_label_vi` (escaped) | `external_ref` (escaped) |
| --- | --- | --- |
| 1 | `"  Trần  Văn An  "` | `"A-001"` |
| 2 | `"Trần\u00A0Văn An"` | `" A-001 "` |
| 3 | `"Trần\u200BVăn An"` | `"B-002"` |
| 4 | `"Nhóm\tB"` | `"00123"` |
| 5 | `"Dòng 1\nDòng 2"` | `"123"` |
| 6 | `"👩\u200D💻"` | `"C-003"` |
| 7 | `"  "` | `"D-004\u202E"` |

*Strings are shown escaped to reveal invisible characters. In real systems, inputs contain the actual code points.*

### Questions

1. Under `LABEL_VI_SINGLE_LINE_V1`, which rows are `NORMALIZED`, which are `REVIEW`, and which trigger `BLANK_AFTER_NORMALIZATION`?
2. Why can `Trần\u00A0Văn An` and `Trần Văn An` share a canonical label yet not imply two customers are the same person?
3. For `Trần\u200BVăn An`, should you **delete ZWSP**, **convert it to SPACE**, or **flag REVIEW**? What condition changes that decision?
4. If all newlines in a multi-line note are converted to SPACE, what happens? Propose a policy for multi-line notes.
5. Why can deleting `U+200D` from the emoji string in row 6 alter its meaning? Should the single-line Vietnamese label policy be applied to all international names?
6. Two raw keys `"A-001"` and `" A-001 "` become the same canonical under ASCII trimming. State the **collision group**, required evidence, and why you must not auto-merge the two customers.
7. Why does `"00123"` differ from `"123"` when an ID is a string? Why is casting to integer unsafe?
8. Row 7 contains a bidi override character in the ID. Why must we `REJECT/REVIEW` and record the code point instead of "just deleting it"?
9. Write PostgreSQL SQL to detect TAB, NBSP, and ZWSP by code point and return 1-based positions without relying on visual inspection.
10. Write a Java test for `Normalizer.Form.NFC` on `a` + `U+0301`; compare with `NFKC` and explain when compatibility normalization is disallowed.
11. A batch has **1,000 rows**: **900 UNCHANGED**, **60 NORMALIZED**, **25 REVIEW**, **10 REJECT**, **5 MISSING_INPUT**. Compute the changed and review rates over the **profiled non-null** set; explain why you should not use 1,000 as an unannotated denominator.
12. If after upgrading to policy v2, canonical collision groups jump from 1 to 40, what would you check before broad rollout? Propose a rollback mechanism.

### Guiding Answers

- Under the single-line label policy: rows **1, 2, 4, 5** are normalized as spaces/newlines are mapped per rules; **rows 3 and 6 are REVIEW** due to `U+200B` or `U+200D`; row **7** becomes empty after trimming and must trigger the completeness rule `BLANK_AFTER_NORMALIZATION`. For **multi-line notes**, do not reuse this policy and erase LF.
- Two labels sharing a canonical are strictly **representation normalization**, not identity confirmation; merging requires IDs/evidence.
- For ZWSP without semantic authorization, **REVIEW** is safe; once the owner confirms it is pure noise for a specific field, a versioned mapping may be defined.
- Key `A-001` after trimming has **two raw variants**, requiring `source_row_refs` retention and uniqueness checks; `00123`/`123` must stay distinct if IDs preserve leading zeros.
- Bidi overrides can make strings display out of order and mislead key inspection; never silently mutate identifier data.
- The profiled non-null set has `900+60+25+10=995` rows; changed rate `60/995≈6.03%`, review rate `25/995≈2.51%`. The `5` missing inputs should be reported under separate completeness/coverage metrics.
- When collisions spike after v2, inspect key scope, newly mapped space types, sources/tenants, uniqueness, FKs, raw-vs-canonical diffs, and downstream behavior; do not run backfills that break existing keys without owner approval and a rollback plan.

## Pre-Deployment Standardization Checklist

- [ ] Defined field type, purpose, language/script, security level, and policy owner.
- [ ] Distinguished raw bytes, Unicode code points, UTF-16 code units, and grapheme clusters.
- [ ] Checked UTF-8 decoding at ingress; caught NUL before loading PostgreSQL `text`.
- [ ] Profiled ASCII whitespace, NBSP/NARROW NBSP, tabs, CRLF, ZWSP/ZWJ/ZWNJ, bidi controls, and format chars.
- [ ] Avoided assuming all invisible characters are meaningless; preserved combining marks and valid emoji sequences.
- [ ] Defined explicit per-field mappings rather than a single `trim()+regex` across all columns.
- [ ] Separated single-line labels, multi-line notes, free-form international names, and machine identifiers.
- [ ] Selected NFC/NFKC per contract, recording policy/Unicode/runtime versions where needed.
- [ ] Flagged `REVIEW`/`REJECT` for risky characters instead of silently stripping them.
- [ ] Preserved immutable raw, derived canonical, reason codes, evidence refs, and evaluation timestamps.
- [ ] Verified idempotence/determinism and tested accented and invisible-character cases.
- [ ] Measured canonical key collisions prior to joins/merges and protected uniqueness/foreign keys.
- [ ] Protected sensitive data in logs, dashboards, and evidence stores; escaped display outputs.
- [ ] Counted outcomes with explicit denominators, publishing profile coverage and missing inputs.
- [ ] Used shared test fixtures across PostgreSQL and Java to prevent canonical divergence.
- [ ] Rolled out via shadow/dry run, monitored changes, and prepared versioned rollout/rollback.
- [ ] Retained historical error results post-remediation; logged history and re-evaluated new snapshots.

## Key Takeaways

**Standardizing whitespace, control characters, and invisible characters** is trustworthy only with **per-field policies**, not an instruction to delete everything unseen. SPACE, NBSP, TAB, and CRLF can be mapped in **single-line labels** if business rules allow; ZWSP, ZWJ, ZWNJ, bidi controls, and combining marks must be understood in light of **language and field purpose** before any transformation. **Preserve raw data**, control decoders, version rules, measure **changed/review/collision** counts with clear denominators, and quarantine unverified cases. In **DATA_QUALITY**, SQL and Java help detect and standardize representations, but business correctness lies in **never altering identifiers accidentally, never erasing meaningful information, and never losing evidence needed for audit or recovery**.
