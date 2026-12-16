# Checking String Length by Characters, Unicode Code Points, and Bytes

In **DATA_QUALITY**, a string that looks like "one character" on screen is not necessarily stored as **one unit of length**. For instance, the letter **é** may be a single Unicode code point `U+00E9` or two code points `U+0065 U+0301` (letter e plus combining acute accent). They can render identically while having different **code point** counts and UTF-8 byte lengths. Similarly, the emoji **😀** typically takes one Unicode code point, two Java UTF-16 code units, and four UTF-8 bytes; the flag **🇻🇳** is a single visual glyph built from two code points.

Without specifying whether "length" means **visible grapheme clusters, Unicode code points, UTF-16 units, or encoded bytes**, a validity rule may reject valid data, accept data exceeding storage limits, or produce divergent outcomes between PostgreSQL and Java.

This lesson in the **Validity** chapter of the **DATA_QUALITY** module teaches how to design and enforce length rules aligned with business purpose: UIs, exchange protocols, database columns, and downstream systems. It integrates data profiling, completeness and validity checks, anomaly detection, error handling, and pipeline monitoring with **SQL/Java**, while clarifying why character counts alone cannot prove accuracy or uniqueness.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **byte**, **UTF-16 code unit**, **Unicode code point**, and **grapheme cluster** (user-perceived character).
2. Calculate and explain lengths of ASCII, accented letters, emoji, flags, and strings with combining marks.
3. Choose the right metric for rules like "at most N characters" or "at most M UTF-8 bytes," specifying unit, normalization, and NULL policy.
4. Use **PostgreSQL** `char_length` and `octet_length` for profiling and byte-limit enforcement.
5. Use **Java 17** `String.length()`, `codePointCount()`, `Pattern("\\X")`, and UTF-8 encoding to measure each unit.
6. Explain the consequences of **Unicode normalization**, whitespace, malformed surrogates, truncation, and representation changes across data quality dimensions.

## 2. Four Concepts Often Conflated as "Characters"

| Unit | Definition | Tool Example | When to Use |
|---|---|---|---|
| **Byte** | 8-bit storage/wire unit; byte count depends on encoding | PostgreSQL `octet_length(text)` in UTF-8 DB; Java UTF-8 encoder | Message limits, byte-bound columns/fields, APIs, storage |
| **UTF-16 code unit** | 16-bit unit in UTF-16 representation; code points outside BMP usually take **two** units | Java `String.length()` | Working with UTF-16 string indices/APIs; do not use as display character count |
| **Unicode code point** | An abstract Unicode code value, e.g., U+00E9 or U+1F600 | Java `codePointCount`; PostgreSQL `char_length` on UTF-8 (counts encoded characters) | Code-point length limits, analyzing decoded content |
| **Extended grapheme cluster** | Sequence of code points users typically perceive as one unit per Unicode segmentation rules | Java regex `\\X`; Unicode grapheme segmentation libraries | Display name limits, UI character counters, cluster-aware manipulation |

**No single "length" function satisfies every requirement.** A string of three code points can render as a single emoji, and an accented letter can be represented by multiple code points. Grapheme clusters align closely with user-perceived characters, yet are **not identical to terminal cells, glyphs, or rendered width**; fonts, OS, and text shaping engines also affect rendering.

### 2.1. Unicode Code Points Differ from UTF-16 Code Units

Unicode separates the **abstract code value** of a character from its **encoding into storage units**. In UTF-8, one code point uses one to four bytes. In UTF-16, code points in the **Basic Multilingual Plane (BMP)** use one code unit, whereas supplementary code points outside BMP use a **surrogate pair** of two code units.

Consequently:

- Java `"A".length()` = **1** and code point count = **1**.
- Java `"😀".length()` = **2** while code point count = **1**.
- `"e" + combining acute` has **2 code points**, forming **1 grapheme cluster**.

This also means **a Java char index** can land between the two code units of a surrogate pair. Never call `substring(0, n)` assuming it safely preserves n user-perceived characters.

### 2.2. One Visual Cluster Can Contain Many Code Points

A flag such as **🇻🇳** comprises **two regional indicator code points**. The emoji **👩‍💻** consists of **woman (U+1F469)**, **zero-width joiner (U+200D)**, and **laptop (U+1F4BB)**. These sequences contain multiple code points yet typically render as **one grapheme cluster**.

Browsers, terminals, or fonts lacking ligature/emoji support may render multiple glyphs. Therefore, data contracts must define the **measurement unit using Unicode algorithms**, not merely what looks like one symbol on a single machine.

## 3. Measurement Table: Same Content, Different Lengths

Assume data is stored as **valid UTF-8** without malformed bytes and segmented using **extended grapheme clusters**. The table illustrates sample strings:

| Data | Main Code Points | Java UTF-16 Units | Code Points | Grapheme Clusters | UTF-8 Bytes |
|---|---|---:|---:|---:|---:|
| `ABC` | U+0041 U+0042 U+0043 | 3 | 3 | 3 | 3 |
| **é** (precomposed, NFC) | U+00E9 | 1 | 1 | 1 | 2 |
| **é** (e + combining mark) | U+0065 U+0301 | 2 | 2 | 1 | 3 |
| **😀** | U+1F600 | 2 | 1 | 1 | 4 |
| **🇻🇳** | U+1F1FB U+1F1F3 | 4 | 2 | 1 | 8 |
| **👩‍💻** | U+1F469 U+200D U+1F4BB | 5 | 3 | 1 | 11 |
| Empty string `""` | None | 0 | 0 | 0 | 0 |

Row **é** is built from **e** plus a combining mark; its **byte sequence differs** from precomposed **é**. The two strings can look identical in a UI. If an application enforces a **2-byte UTF-8 limit**, NFC é (2 bytes) passes, whereas e + combining acute (3 bytes) fails if the data is **unnormalized**.

**Lesson from the table:** Never estimate byte length by multiplying character count by a constant such as 1, 2, or 4. For UTF-8, actual byte length is the **total bytes produced after encoding the exact input string**, not the visible character count.

## 4. Defining Length Rules Before Writing Code

Suppose a `short_label` field has this illustrative contract:

| Attribute | Example |
|---|---|
| **Target** | `short_label` of an ingested catalog row |
| **Data Type** | Valid Unicode text decoded from UTF-8 |
| **Required?** | Yes: `NULL` and empty string count as missing |
| **Valid Length** | **1–3 Unicode code points** |
| **Transport Limit** | At most **4 UTF-8 bytes** |
| **Normalization** | For now, evaluate **raw decoded value**; do not auto-convert to NFC |
| **Metric Grain** | One physical row in the defined snapshot |
| **Units and Condition** | `1 <= codepoints <= 3 AND utf8_bytes <= 4` |
| **Outcome Handling** | NULL → UNKNOWN for length measurement; empty string → FAIL for violating minimum 1 |

The thresholds **3 code points and 4 bytes** serve purely to illustrate measurement differences, **not as recommended limits for person names or user input**.

Under this contract, across the seven non-NULL strings in the table above:

- `ABC`, **é**, **e + combining acute**, and **😀** satisfy both limits.
- **🇻🇳** and **👩‍💻** pass the **code point** limit yet **fail the byte limit**.
- Empty string fails the minimum bound.
- NULL cannot be measured for code points/bytes; it is still tracked as **missing data** for a required field.

Length check outcome: **4 PASS, 3 FAIL, 1 UNKNOWN** over **8 records**. Among the **7 non-NULL records**, PASS rate = **4/7 ≈ 57.14%**. If measuring "present and within length" across all 8 records, use a **different metric name and denominator**; never call 4/7 "57.14% of all records valid."

### 4.1. When Should You Measure Grapheme Clusters?

If a business requirement states **"users may enter at most 20 visible characters,"** code points may misalign with user expectations: a ZWJ emoji or base + combining mark occupies multiple code points while perceived as one unit.

In that case, specify the rule in **extended grapheme clusters** and record the **Unicode standard version / segmentation library**. Simultaneously enforce a separate **byte** cap to protect downstream systems. Bounding graphemes alone does not bound bytes, because a single cluster can contain many code points and bytes.

Do not apply the same "user-perceived character" logic to an **ASCII transaction code**, where the contract may require exact `[A-Z0-9]{n}` and byte bounds. Context dictates the unit, not the column name.

## 5. Three Common Traps in Length Measurement

### 5.1. NULL, Empty, and Whitespace-Only

Three distinct values:

- **NULL:** No value to measure; for length validity this may be **UNKNOWN**, while for required-field completeness it is **FAIL**.
- **Empty string `""`:** A value exists with length **0**; if min = 1, it is **FAIL** on the length rule.
- **Spaces-only string `"   "`:** Has **3 code points and 3 UTF-8 bytes**, passing a naive length check while carrying no meaningful content.

Therefore, a contract generally needs a separate **presence/content rule**, such as "must not be Unicode whitespace-only," alongside a length rule with explicit units. PostgreSQL `BTRIM(text)` by default strips **ASCII spaces** at both ends, not all Unicode whitespace characters. Java `isBlank()` follows its own rules. If you need to accept or reject NBSP, zero-width space, or other separators explicitly, document the handled character set rather than assuming identical defaults across systems.

### 5.2. Unicode Normalization: NFC vs. NFD

Unicode allows certain text to have **canonically equivalent** representations:

- **NFC:** é is typically one code point U+00E9, **2 UTF-8 bytes**.
- **NFD:** e + U+0301 is two code points, **3 UTF-8 bytes**.

If the contract mandates **normalize to NFC before storing and checking**, both inputs yield the same normalized string prior to measurement. If the contract mandates **preserving raw input**, length outcomes can diverge despite identical appearance.

A safe workflow stores (or securely references) **`raw_value`**, applies normalization **per an approved policy**, records **`normalization_form/version`**, and measures **the exact value that will be stored or transmitted**. Do not automatically apply compatibility forms such as **NFKC** without business approval: compatibility transformations can alter symbols, representations, and identifier keys.

**Note on uniqueness:** After normalization, two previously distinct byte sequences can become equal. If normalization is part of key definition, enforce uniqueness on the **consistently normalized value**, while avoiding merging distinct entities solely due to visual similarity.

### 5.3. Naive Truncation Can Corrupt Data

Raw byte truncation can **slice mid-way through a multi-byte UTF-8 sequence**, producing invalid UTF-8. Truncating by UTF-16 code units can split a surrogate pair; truncating by code points can detach combining marks from base letters or break a ZWJ emoji apart.

Handling principles:

1. Specify the **permitted truncation boundary**: grapheme cluster to preserve user characters; code point if contracted and display effects are acceptable.
2. Truncate at a **valid boundary**, then **UTF-8 encode and re-measure bytes**.
3. Never arbitrarily truncate phone numbers, transaction codes, identifiers, or financial fields: truncation can **alter meaning**, cause key collisions, or break reconciliation.
4. When a limit cannot be met without losing meaning, **reject with a reason or route to a remediation workflow** instead of silently altering data.

Valid length is never proof of **accuracy**: a 10-character string can still be the wrong customer ID.

## 6. Data Profiling Before Setting Thresholds

Before enforcing rules, profile over a **dataset with explicit scope and observation timestamp**:

- Total records `total_rows`, NULL count, and empty-string count.
- `char_length`/code-point distribution: min, max, P50, P95, P99.
- `octet_length` distribution in target encoding: min, max, percentiles.
- Violation rates for `min_codepoints`, `max_codepoints`, or `max_utf8_bytes`.
- Count of strings **not in the chosen normalization form**.
- Differences across **source, app version, language, field, and time window**.

An ASCII-only source may show bytes = code points on every row. Once a new source starts sending Vietnamese text or emoji, byte distributions shift dramatically even if visual length barely changes. Never assume immediately that the new data is invalid: determine whether the limit is a **true requirement** or an outdated assumption of a legacy system.

For person names, addresses, and free text, prefer **limits backed by business or technical justification** rather than turning historical percentiles into hard boundaries. Observing that "most names are under 30 code points" **does not prove** a 31-code-point name is invalid.

## 7. PostgreSQL Practice: Measuring Code Points and UTF-8 Bytes

In a PostgreSQL database with `server_encoding = 'UTF8'`:

- `char_length(text)` (or `character_length`) counts **characters of the decoded text string**, matching code points in UTF-8, **not grapheme clusters**.
- `octet_length(text)` counts **bytes of the text representation in the database encoding**, here UTF-8.
- `length(text)` measures character length; **never use it instead of `octet_length`** for byte-bound protocol limits.
- `octet_length(bytea)` counts raw binary bytes. Invalidly encoded byte payloads must be checked/decoded before treating them as text.

Confirm encoding with:

~~~sql
SHOW server_encoding;
-- This demonstration requires UTF8.
~~~

### 7.1. Creating Font-Independent and Copy-Safe Sample Data

PostgreSQL supports Unicode escape literals `U&'...'`. For code points outside BMP, `\+XXXXXX` takes **six hex digits** after the plus sign. The example below self-contains the values from Section 3.

~~~sql
WITH samples (row_id, raw_value) AS (
    VALUES
        ('R1', 'ABC'::text),
        ('R2', U&'\00E9'),                      -- precomposed é
        ('R3', U&'e\0301'),                    -- e + combining acute
        ('R4', U&'\+01F600'),                  -- 😀
        ('R5', U&'\+01F1FB\+01F1F3'),         -- 🇻🇳
        ('R6', U&'\+01F469\200D\+01F4BB'),    -- 👩‍💻
        ('R7', ''::text),
        ('R8', NULL::text)
),
profile AS (
    SELECT
        row_id, raw_value,
        char_length(raw_value) AS codepoints,
        octet_length(raw_value) AS utf8_bytes
    FROM samples
),
checks AS (
    SELECT *,
        CASE
            WHEN raw_value IS NULL THEN 'UNKNOWN'
            WHEN codepoints BETWEEN 1 AND 3
              AND utf8_bytes <= 4 THEN 'PASS'
            ELSE 'FAIL'
        END AS length_result
    FROM profile
)
SELECT
    row_id, codepoints, utf8_bytes, length_result
FROM checks
ORDER BY row_id;
~~~

Expected output:

| row_id | codepoints | utf8_bytes | length_result |
|---|---:|---:|---|
| R1 | 3 | 3 | PASS |
| R2 | 1 | 2 | PASS |
| R3 | 2 | 3 | PASS |
| R4 | 1 | 4 | PASS |
| R5 | 2 | 8 | FAIL |
| R6 | 3 | 11 | FAIL |
| R7 | 0 | 0 | FAIL |
| R8 | NULL | NULL | UNKNOWN |

**Key takeaway:** R5 and R6 **do not exceed three code points** yet exceed the byte limit. Substituting `char_length` for `octet_length` would miss those failures. R3 shows a single decomposed accented letter takes **two code points**.

Built-in PostgreSQL functions in this example **do not measure grapheme clusters**. If the business needs grapheme counts, use a library or service implementing a versioned Unicode segmentation algorithm; never infer grapheme count from `char_length`.

### 7.2. Pass Rate and Coverage

Keeping the three CTEs `samples`, `profile`, and `checks` above, replace the final SELECT with:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE raw_value IS NULL) AS null_rows,
    COUNT(*) FILTER (WHERE raw_value = '') AS empty_rows,
    COUNT(*) FILTER (WHERE length_result = 'PASS') AS passed,
    COUNT(*) FILTER (WHERE length_result = 'FAIL') AS failed,
    COUNT(*) FILTER (WHERE length_result = 'UNKNOWN') AS unknown,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE length_result = 'PASS')
        / NULLIF(
            COUNT(*) FILTER (WHERE length_result IN ('PASS', 'FAIL')),
            0
        ), 2
    ) AS length_pass_pct
FROM checks;
~~~

Result: **total_rows = 8, null_rows = 1, empty_rows = 1, passed = 4, failed = 3, unknown = 1, length_pass_pct = 57.14**.

This is the **PASS rate among values eligible for length evaluation**. For required fields, also measure **completeness** (NULL, empty string, and whitespace-only per policy). If you want a KPI for "rows both present and within length," define its numerator/denominator explicitly rather than renaming this metric ambiguously.

**Column type consideration:** PostgreSQL `varchar(n)`/`character varying(n)` limits **character count**, not **UTF-8 bytes** or grapheme clusters. `char(n)` also involves space padding that affects measurements. Never use `varchar(3)` as a guarantee of "at most three bytes."

## 8. Java 17 Practice: Four Measurements on the Same String

In Java:

- `String.length()` returns **UTF-16 code units**.
- `codePointCount(0, length())` returns **Unicode code points across UTF-16 pairs**; for strings with malformed surrogates, detect invalid encoding separately.
- `Pattern.compile("\\X")` matches individual **extended grapheme clusters** using the Java runtime's Unicode data/rules.
- Use a UTF-8 encoder to count bytes. For invalid UTF-16 input, configure it to **report errors** rather than silently substituting replacement characters.

The Java 17 code below uses the same eight values as the SQL example. Save the source file as UTF-8 and compile with `javac -encoding UTF-8` if the environment does not default to UTF-8.

~~~java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class UnicodeLengthProfile {
    private static final Pattern GRAPHEME =
        Pattern.compile("\\X");

    record Row(String id, String value) {}
    enum Outcome { PASS, FAIL, UNKNOWN }

    static int graphemeCount(String text) {
        Matcher matcher = GRAPHEME.matcher(text);
        int count = 0;
        while (matcher.find()) {
            count++;
        }
        return count;
    }

    static int utf8ByteCount(String text)
            throws CharacterCodingException {
        // REPORT: do not silently replace malformed surrogates with ?.
        return StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .encode(CharBuffer.wrap(text))
            .remaining();
    }

    static Outcome checkRawLength(String text)
            throws CharacterCodingException {
        if (text == null) return Outcome.UNKNOWN;
        int points = text.codePointCount(0, text.length());
        int bytes = utf8ByteCount(text);
        return points >= 1 && points <= 3 && bytes <= 4
            ? Outcome.PASS : Outcome.FAIL;
    }

    public static void main(String[] args)
            throws CharacterCodingException {
        List<Row> rows = List.of(
            new Row("R1", "ABC"),
            new Row("R2", "é"),
            new Row("R3", "e\u0301"),
            new Row("R4", "😀"),
            new Row("R5", "🇻🇳"),
            new Row("R6", "👩‍💻"),
            new Row("R7", ""),
            new Row("R8", null)
        );

        for (Row row : rows) {
            String text = row.value();
            if (text == null) {
                System.out.println(row.id() + " value=NULL result=UNKNOWN");
                continue;
            }

            int utf16Units = text.length();
            int codePoints = text.codePointCount(0, text.length());
            int graphemes = graphemeCount(text);
            int utf8Bytes = utf8ByteCount(text);
            String nfc = Normalizer.normalize(
                text, Normalizer.Form.NFC);

            System.out.printf(Locale.ROOT,
                "%s utf16=%d points=%d graphemes=%d " +
                "utf8=%d nfc_points=%d result=%s%n",
                row.id(), utf16Units, codePoints, graphemes,
                utf8Bytes, nfc.codePointCount(0, nfc.length()),
                checkRawLength(text));
        }
    }
}
~~~

Expected output:

~~~text
R1 utf16=3 points=3 graphemes=3 utf8=3 nfc_points=3 result=PASS
R2 utf16=1 points=1 graphemes=1 utf8=2 nfc_points=1 result=PASS
R3 utf16=2 points=2 graphemes=1 utf8=3 nfc_points=1 result=PASS
R4 utf16=2 points=1 graphemes=1 utf8=4 nfc_points=1 result=PASS
R5 utf16=4 points=2 graphemes=1 utf8=8 nfc_points=2 result=FAIL
R6 utf16=5 points=3 graphemes=1 utf8=11 nfc_points=3 result=FAIL
R7 utf16=0 points=0 graphemes=0 utf8=0 nfc_points=0 result=FAIL
R8 value=NULL result=UNKNOWN
~~~

**Explanation:** `R3` has **two code points before normalization** and **one code point after NFC**. The program evaluates the **raw value** per the contract in Section 4. If the business switches to checking **post-NFC**, recompute **both code points and bytes of the NFC string**, store a new contract version, and update the storage policy accordingly.

### 8.1. Why Not Just Use `getBytes`?

In Java, `text.getBytes(StandardCharsets.UTF_8).length` returns encoded byte count and works **when the UTF-16 string is known valid**. However, on invalid surrogates, default encoding APIs may **replace malformed data**. The `CharsetEncoder` above configures `CodingErrorAction.REPORT` to fail explicitly, keeping invalid data out of the pipeline rather than measuring replaced values.

A `CharacterCodingException` should be classified as a **representation/encoding error** and routed for investigation—never labeled "too long" or treated as PASS.

### 8.2. Why Can the Same Text Yield Different Results Across Runtimes?

If PostgreSQL counts `char_length` while Java uses `String.length()`, the two systems measure **different units**. If one normalizes to NFC and the other does not, their inputs **differ in representation**. If systems count graphemes under different Unicode versions, results can diverge on newer emoji sequences or updated segmentation rules.

The solution is a **shared metric contract**: input representation, normalization, Unicode segmentation version, measurement unit, encoding, and edge cases. Back it with **golden test cases** covering accented Vietnamese, emoji, combining marks, NULL, and malformed surrogates.

## 9. Choosing Checks by Data Type

| Field Type | Appropriate Length Unit | Additional Conditions |
|---|---|---|
| **ASCII Business Code** | Code points or bytes when contract locks ASCII | Allowed-character regex; uniqueness within business scope |
| **Person / Display Name** | Grapheme clusters for UI limits, plus bytes for protocols | Unicode policy, normalization, multilingual support; do not silently truncate |
| **Message Body** | Protocol bytes or specific technical unit | Account for **actual encoding**, framing, and overhead if limit is total payload |
| **Storage Filename** | Target API/FS byte limits if applicable | Check forbidden chars, normalization, and path traversal separately |
| **External Reference Code** | Per partner contract: bytes, code points, or ASCII | Never guess; inspect encoding/serialization |
| **String with Compound Emoji** | Grapheme clusters if limit means "user characters" | Code points and bytes still need separate caps |
| **Raw Bytes from Source** | Byte length before decoding, then encoding check | Never run string parsers on malformed bytes without preserving evidence |

**Payload limits differ from field-value limits.** A 4-byte UTF-8 value can occupy **more than 4 bytes in JSON** due to quotes, character escaping, or metadata. If a protocol caps **total message size**, measure **bytes of the serialized payload**, not just the unserialized text field.

## 10. Data Quality: Which Dimension Is Actually Measured?

A length rule directly supports **validity**: does the value fall within agreed bounds? Yet other dimensions require dedicated checks:

| Quality Dimension | Role of Length Checks | Misconceptions to Avoid |
|---|---|---|
| **Completeness** | NULL/empty or whitespace-only strings can violate required fields | Zero NULLs does not prove all records/partitions arrived |
| **Validity** | Code-point/grapheme/byte length meets defined rules | Valid length does not prove valid format, domain, or semantics |
| **Accuracy** | Can flag suspicious truncation or encoding mismatch | Valid length does not prove a code matches real records |
| **Consistency** | Compare whether two systems share normalization/encoding/unit | Different byte sequences can be Unicode-equivalent; visually similar strings can differ in meaning |
| **Uniqueness** | Normalization/casefolding can affect matching keys | Never merge users merely because normalized strings match |
| **Timeliness** | Overlong records can be rejected and slow ingestion | Length itself does not measure SLA or event latency |

For example, two systems both accept the name **"é"**, yet one stores NFC and the other stores NFD. A raw byte comparison triggers false consistency alerts. Define **comparison semantics** before declaring a mismatch.

## 11. Operationalizing Rules in Pipelines: Checking at the Right Layer

Recommended workflow:

~~~mermaid
flowchart TD
    A["Receive raw bytes + source metadata"] --> B{"Valid encoding decode?"}
    B -- "No" --> X["Quarantine encoding error; preserve raw/evidence"]
    B -- "Yes" --> C["Verify structure, fields, and data types"]
    C --> D{"Applicable field present?"}
    D -- "No" --> M["Completeness FAIL or validity UNKNOWN per contract"]
    D -- "Yes" --> E["Normalize per versioned policy"]
    E --> F["Measure code point / grapheme / byte in target unit"]
    F --> G{"Meets bounds and content rules?"}
    G -- "No" --> Q["Record rule failure; quarantine or request fix"]
    G -- "Yes" --> H["Continue validity, accuracy, uniqueness, consistency"]
    X --> R["Metric results + reason_code + owner"]
    M --> R
    Q --> R
    H --> R
    R --> I["Monitor by source, version, window; controlled backfill"]
~~~

Store a **raw_value hash or secure reference**, lengths in each unit, `rule_id/version`, `normalization_form`, `encoding`, `event_at`, `evaluated_at`, PASS/FAIL/UNKNOWN outcome, and reason code. Avoid writing sensitive personal data into check logs unnecessarily.

Error codes can be separated into:

- **ENCODING_INVALID**: raw bytes failed decoding or Java received malformed UTF-16.
- **VALUE_MISSING**: required value absent.
- **CODEPOINT_TOO_SHORT / CODEPOINT_TOO_LONG**: code-point bounds violated.
- **GRAPHEME_TOO_LONG**: user-cluster limit exceeded.
- **UTF8_BYTES_TOO_LONG**: encoded byte budget exceeded.
- **NORMALIZATION_POLICY_VIOLATION**: required normalization form not satisfied (if mandated by contract).

Separating reason codes clarifies ownership: **the encoding producer**, **the normalization integration layer**, **the business team setting limits**, or **the downstream system enforcing byte bounds**.

## 12. Monitoring Metrics and Thresholds

A practical metric suite includes:

1. **UTF-8 byte-limit failure rate** = present eligible values violating byte limit / present eligible values.
2. **Code-point-limit failure rate** = present eligible values violating min/max code points / present eligible values.
3. **Missing-value rate** = required records missing a value / total records obligated to have a value.
4. **Normalization mismatch rate** = strings not in required form / normalizable in-scope strings.
5. **Encoding error count** = events that could not be validly decoded; keep raw bytes for investigation.
6. **Length distribution** = P50/P95/P99 and max bytes per source/version to detect unusual shifts.

**Denominator matters:** byte-limit failure rate must exclude undecodable values, while encoding errors are tracked separately at raw ingest. When the denominator is 0, display **N/A** rather than setting error rate to 0.

Thresholds should come from **technical contracts and business risk**. If a downstream API accepts at most 64 UTF-8 bytes, that is a **hard limit**. If P95 bytes climb sharply over days, set a **trend-warning threshold** to catch sources shifting to multi-byte text. Never treat historical P95 as proof that all longer values are invalid.

When tracking trends, record **time window, time zone, data snapshot, rule version, and Unicode/runtime version**. Upgrading the JDK or grapheme segmentation library can alter results on unchanged data; log version transitions.

## 13. Common Design Mistakes

| Mistake | Why It Is Wrong | Remedy |
|---|---|---|
| Treating `String.length() <= n` as n visible characters | Java counts UTF-16 code units | Choose `codePointCount` or graphemes per business need |
| Treating `char_length <= n` as n bytes | PostgreSQL `char_length` does not measure bytes | Use `octet_length` on UTF-8 text for byte limits |
| "One emoji is always one code point" | Flags and ZWJ emoji use multiple code points | Test real cases and grapheme segmentation |
| "An accented letter is always one code point" | NFD forms use combining marks | Define normalization prior to counting |
| Measuring length before decoding | Unknown Unicode content will be stored | Validate encoding then decode properly |
| Truncating by bytes or UTF-16 units | Can corrupt text or split character clusters | Truncate at valid boundaries or reject if lossy |
| Counting whitespace-only strings as populated | Length > 0 does not prove useful content | Separate completeness/content rules from length |
| Assuming `varchar(n)` guarantees n bytes | PostgreSQL counts characters, not bytes | Add explicit byte/storage limit rules |
| Using `getBytes` and silently replacing invalid sequences | Loses evidence of encoding corruption | Configure encoder REPORT for invalid strings |
| Validating raw while storing normalized | Measurements mismatch stored data | Specify exact normalization stage and version |
| Confusing "within length" with "accurate" | Wrong values can still fit length limits | Reconcile against trusted sources and business rules |

## 14. Hands-on Exercise

An API accepts a `display_tag` field under this contract:

- At most **2 grapheme clusters** to fit the UI.
- At most **8 UTF-8 bytes** after **NFC** normalization.
- `NULL` and empty strings are forbidden; the API stores the **NFC** value.
- Never truncate strings; reject violations with the appropriate error.

Inputs:

| Code | Input String | Description |
|---|---|---|
| A | `Hi` | Two ASCII letters |
| B | `é` | U+00E9 |
| C | `e` + U+0301 | Letter e plus combining acute |
| D | `😀😀` | Two separate emoji |
| E | `🇻🇳` | One Vietnam flag |
| F | `👩‍💻` | ZWJ compound emoji |
| G | `ABC` | Three ASCII letters |
| H | `""` | Empty string |

**Questions**

1. For A through H, compute **grapheme count**; identify which exceed the 2-cluster limit.
2. After **NFC**, do B and C have the same code-point and byte sequence? What is each string's byte length?
3. How many code points, UTF-16 code units, grapheme clusters, and UTF-8 bytes does E have?
4. Does F exceed the **8-byte** limit? Can `String.length() == 5` be interpreted as five user characters?
5. D consists of two 😀 emoji. What is their total UTF-8 byte length? Does D pass both limits?
6. Why cannot `LEFT(display_tag, 2)` or `substring(0, 2)` be applied mechanically to keep "two characters"?
7. If today the UTF-8 byte-limit FAIL rate increases while the grapheme-limit rate stays flat, give at least three hypotheses to check before concluding there is a defect.

### Suggested Answers

1. A = **2**, B = **1**, C = **1**, D = **2**, E = **1**, F = **1**, G = **3**, H = **0**. G exceeds the grapheme limit; H violates the non-empty rule.
2. **Yes**, after NFC both B and C become precomposed **é**, **1 code point, 2 UTF-8 bytes**. Before NFC, C had **2 code points, 3 bytes**.
3. E has **2 code points**, **4 UTF-16 code units**, **1 grapheme cluster**, and **8 UTF-8 bytes**.
4. F has **11 bytes**, so it **FAIL**s the 8-byte limit; Java `String.length() == 5` counts UTF-16 code units, not five user characters.
5. D has **8 UTF-8 bytes** (4 + 4) and **2 graphemes**, so it **PASS**es both limits.
6. Those functions operate on **different measurement/slicing units**, potentially splitting surrogate pairs, code points, or combining marks. Truncation requires grapheme-aware rules and post-encode byte checks; under this contract, **auto-truncation is forbidden**.
7. Possible causes: source began sending more emoji/multi-byte text; normalization policy changed; encoding/serializer changed; a new source has a different locale; or anomalous data / field-mapping bugs appeared. Inspect the applicable cohort, rule history, sample size, and raw inputs.

## 15. Key Takeaways

- **Bytes** measure encoded size, **UTF-16 code units** measure Java string storage, **code points** measure Unicode code values, and **grapheme clusters** approximate user-perceived characters.
- **One visual cluster can span many code points**; **one code point can span many bytes**. Never interchange these units.
- In UTF-8 PostgreSQL, use **`char_length`** for encoded character count and **`octet_length`** for bytes; in Java use **`codePointCount`**, grapheme segmentation, or a UTF-8 encoder per contract.
- **Normalization, NULL, whitespace, malformed encoding, and post-serialization byte limits** must be specified explicitly.
- Quality metrics must record **numerator, denominator, window, encoding, normalization, and rule version**, not just a "too long" message.

In **DATA_QUALITY**, unit-accurate length validation is part of **validity**; it is reliable only when aligned with data semantics and target systems. Combining Unicode representation checks, profiling, rules across completeness, accuracy, consistency, uniqueness, and timeliness, and evidence-backed SQL/Java results prevents integration bugs and improves data quality reproducibly.
