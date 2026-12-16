# Unicode and Text Normalization with `Normalizer` and `Locale`

## Learning Objectives

After this lesson, learners can:

1. Distinguish **byte, UTF-8, UTF-16 code unit, Unicode code point, grapheme cluster**, and display character; understand why Java string length does not always equal user-perceived character count.
2. Explain **canonical equivalence** and **compatibility equivalence**, and properly use the four forms `NFC`, `NFD`, `NFKC`, and `NFKD` via `java.text.Normalizer`.
3. Correctly normalize Vietnamese strings with **precomposed and combining diacritics** without accidentally stripping diacritics or merging two distinct people's names.
4. Use `Locale.ROOT` when language-neutral processing is required, and understand differences from `Locale.forLanguageTag("tr-TR")`, zero-argument `toLowerCase()`, and `equalsIgnoreCase()`.
5. Identify differences among **letter case**, **Vietnamese diacritics**, **special whitespace**, **invisible characters**, **emoji with ZWJ/variation selectors**, and potential character spoofing (confusables).
6. Design **field-level normalization profiles** (identifiers, person names, search labels, free text, email/phone) with **versions, scope of applicability, raw data, and transformation evidence**.
7. Handle **malformed UTF-16 strings and UTF-8 decode errors** in error-reporting mode rather than silently replacing bytes/characters and declaring the data valid.
8. Build a **Java 17** program with fixtures, UTF-16 validation, code-point Unicode processing, collision audits, invalid/suspicious classification, and assertion verification.
9. Combine checks for **completeness, validity, accuracy, consistency, uniqueness, and timeliness** so normalization is never used to "sweep defects under the rug" in data pipelines.
10. Design **boundary tests, drift monitoring, migration procedures, and rollouts** for new normalization rules at scale, across multiple locales, or under privacy constraints.

**Context:** This is a standalone lesson in the **Implementation with Java** chapter of the **DATA_QUALITY** module. The module evaluates data across those six quality dimensions, practicing data profiling, rule/metric design, anomaly detection, defective-record handling, and pipeline monitoring with **SQL/Java**. A customer name, address, product code, or description can appear syntactically valid yet break joins, searches, uniqueness, and matching if pipelines process Unicode inconsistently.

> **Core principle:** **Normalizing representation** does not mean **altering semantics**. `Normalizer.normalize(text, NFC)` is often a good baseline when the contract allows canonical equivalence; `NFKC`, diacritic stripping, case conversion, whitespace collapsing, and invisible-character removal are **distinct transformations** that can collapse two distinct business values into the same key. Apply them only under a **versioned field-level policy**.

**Scope & limitations:** Examples use JDK 17 and synthetic data without accessing real PII. Normalization and flagging schemes shown here are **illustrative**, not legal rules or identity policies to apply automatically to every system. When normalizing emails, phone numbers, international addresses, or Unicode security confusables in production, apply **domain analysis, authoritative references, and dedicated libraries/workflows**.

## 1. The DQ Problem: Identical Visually, Different Byte/Code Sequences

Two visually identical values can hold different code points:

```text
Value A: "Café"
  U+0043 U+0061 U+0066 U+00E9

Value B: "Cafe\u0301"
  U+0043 U+0061 U+0066 U+0065 U+0301
```

In A, the final character is precomposed `é` (`U+00E9`). In B, it is `e` (`U+0065`) followed by combining acute accent `U+0301`. Visually they usually render identically; `String.equals` sees them as **different** because their UTF-16 code-unit sequences differ. After **NFC**:

```java
import java.text.Normalizer;

String a = "Café";
String b = "Cafe\u0301";

System.out.println(a.equals(b)); // false

String n1 = Normalizer.normalize(
    a, Normalizer.Form.NFC
);
String n2 = Normalizer.normalize(
    b, Normalizer.Form.NFC
);

System.out.println(n1.equals(n2)); // true
```

In practice, this occurs when data comes from **different input software, export/import tools, system migrations, copy-paste, keyboards/IMEs, PDFs, web forms, or inconsistent transform chains**.

### 1.1. Impact Across the Six Quality Dimensions

| DQ Dimension | Example Risk from Improper Unicode Handling |
| --- | --- |
| **Completeness** | Joins on names/codes fail to match, breaking source–target links and causing false missing records |
| **Validity** | Order ID fields contain fullwidth digits or control characters that poorly designed regexes fail to catch |
| **Accuracy** | Stripping diacritics turns `Đỗ` into `Do`, potentially linking two different individuals wrongly |
| **Consistency** | Two pipelines using NFC/NFKC or differing locales generate divergent canonical keys |
| **Uniqueness** | `Café` and `Cafe + combining acute` get counted as two keys instead of one when the contract permits NFC |
| **Timeliness** | Slow reprocessing/backfills after normalization rule changes cause stale current states and SLA misses |

Do not treat every post-normalization collision as a "duplicate entity record." **Spelling equivalence** does not prove **same person or product** when authoritative identifiers are absent.

### 1.2. Pipelines Without Rule Versions Are Hard to Reproduce

```text
Producer A: NFC v1 + preserve case
Producer B: NFKC v2 + lowercase default locale
Consumer C: trims ASCII spaces only
Master data: compares bytes after UTF-8 encoding
```

The same string can yield different keys across components. Before optimizing or merging data, establish **raw provenance → input encoding → normalization policy/version → output code points → decision**.

## 2. Representation Layers You Must Distinguish

### 2.1. A Byte Is Not a Code Point

UTF-8 encodes Unicode into bytes. For instance, `é` (`U+00E9`) encodes in UTF-8 as two bytes `C3 A9`; `e` + combining acute produces different UTF-8 bytes. Two visually identical strings still have **different bytes and hashes** unless normalized properly for scope.

A **SHA-256 hash over bytes** can verify integrity, yet does not prove two texts share the same meaning or identity. If Unicode normalization runs before hashing, the hash also depends on the chosen **normalization profile and encoding**.

### 2.2. Java `String` Uses UTF-16 Code Units

In Java, `String.length()` returns **UTF-16 code units**, not Unicode code points or grapheme clusters. A code point outside the Basic Multilingual Plane (BMP) typically requires a **surrogate pair**, making `length()==2` for a single code point.

```java
String icon = "😀";

System.out.println(icon.length()); // 2 UTF-16 units
System.out.println(
    icon.codePointCount(0, icon.length())
); // 1 Unicode code point
```

Never use `charAt(i)` as a "complete Unicode character" iterator: it may grab **half of a surrogate pair**. Use `codePoints()`, `codePointAt`, and `Character.charCount` when processing by code point, **after validating that the UTF-16 string is well-formed**.

### 2.3. A Grapheme Cluster Is What Users Usually Perceive

A cluster like `e` + acute accent, or the emoji `👩🏽‍💻`, can comprise **multiple code points while rendering roughly as one symbol**. Hence:

```text
number of UTF-16 code units
  ≠ number of code points
  ≠ number of user-perceived grapheme clusters
  ≠ screen width in pixels or terminal columns
```

Do not validate "name at most 20 display characters" with `String.length()<=20` and claim it satisfies the UI requirement. If the business requires a grapheme-cluster limit, use a **Unicode-version-compliant grapheme segmentation algorithm** and test UI/locales rather than counting code points alone. JDK's `BreakIterator` supports some segment types, yet you must **verify emoji/ZWJ support for your actual JDK/Unicode version**.

### 2.4. Java Can Hold Malformed UTF-16

A `String` can contain an **unpaired high surrogate** such as `"\uD800"`, even though it is not a valid Unicode scalar value. When encoding with default APIs, libraries may **silently replace or throw** depending on configuration. A data quality pipeline must verify **well-formed UTF-16** before canonicalizing, encoding, or evaluating identity.

## 3. Canonical Equivalence vs. Compatibility Equivalence

### 3.1. Canonical Equivalence

Certain code points can be represented in *precomposed* or *decomposed* form while remaining **canonically equivalent** under Unicode—for example `Café` vs. `Cafe\u0301`. `NFC`/`NFD` handle this equivalence class.

### 3.2. Compatibility Equivalence

Other characters differ **in presentation or historical semantics**, for example:

```text
Fullwidth "Ａ" (U+FF21)
ASCII     "A" (U+0041)

Circled "①" (U+2460)
Digit   "1" (U+0031)
```

`NFKC`/`NFKD` fold these into compatible forms. That helps for **broad search or normalizing domains where variants are allowed to equate**, yet can cause errors when product codes, multiple-choice answers, registration names, or technical symbols must distinguish them.

### 3.3. Four `Normalizer` Forms

| Form | Full Name | Typical Effect | Recommendation |
| --- | --- | --- | --- |
| `NFC` | Canonical Decomposition, followed by Canonical Composition | `e + \u0301` → `é` when a precomposed char exists | Usually suitable as canonical representation **when contract permits** |
| `NFD` | Canonical Decomposition | `é` → `e + \u0301` | Useful for inspecting marks; **does not** strip diacritics on its own |
| `NFKC` | Compatibility Decomposition, followed by Canonical Composition | `Ａ` → `A`, `①` → `1` | Use only when **compatibility folding** is valid |
| `NFKD` | Compatibility Decomposition | Decomposes both compatibility forms and marks | Useful in controlled feature steps; risks losing distinctions |

Do not call `NFKC` "a better NFC." It is a **broader equivalence relation** that can increase collisions.

#### 3.3.1. Calling All Four `Normalizer.Form` Modes Directly

```java
import java.text.Normalizer;

String decomposedAccent = "Cafe\u0301";
String precomposedAccent = "Café";
String circledNumber = "①";

String nfc = Normalizer.normalize(
    decomposedAccent, Normalizer.Form.NFC
);
String nfd = Normalizer.normalize(
    precomposedAccent, Normalizer.Form.NFD
);
String nfkc = Normalizer.normalize(
    circledNumber, Normalizer.Form.NFKC
);
String nfkd = Normalizer.normalize(
    circledNumber, Normalizer.Form.NFKD
);

System.out.println(
    nfc.equals(precomposedAccent)
); // true
System.out.println(
    nfd.equals(decomposedAccent)
); // true
System.out.println(
    nfkc.equals("1") && nfkd.equals("1")
); // true: compatibility decomposition
```

**These assertions merely illustrate Unicode relationships on known examples.** An `NFKC`/`NFKD` result `①→1` **does not authorize equating two identifiers** when business contracts preserve symbol differences.

### 3.4. `NFC` Is Typically Stable for Unifying Canonical Representations

```java
String raw = "Cafe\u0301";
String nfc = Normalizer.normalize(
    raw, Normalizer.Form.NFC
);

System.out.println(nfc); // typically prints "Café"
System.out.println(
    Normalizer.isNormalized(
        nfc, Normalizer.Form.NFC
    )
); // true
```

Check the **idempotency** invariant:

\[
NFC(NFC(x)) = NFC(x)
\]

within the same implementation/Unicode data version and for valid inputs. A pipeline that changes on a second pass signals impure transformation rules or shifting environment/operation ordering.

### 3.5. `NFKC` Can Create Additional Collisions

```java
String fullwidth = "ＫＨ－００１";
String ascii = "KH-001";

System.out.println(
    Normalizer.normalize(
        fullwidth, Normalizer.Form.NFC
    ).equals(ascii)
); // false

System.out.println(
    Normalizer.normalize(
        fullwidth, Normalizer.Form.NFKC
    ).equals(ascii)
); // true
```

For **identifiers** whose rule accepts only ASCII `[A-Z0-9-]+`, the safe approach may be **flagging fullwidth input as `INVALID_FORMAT`** and requesting a justified fix, rather than auto-merging into `KH-001`. For **search autocomplete**, `NFKC` can serve as **a separate feature**, yet **never as the primary business key**.

## 4. Java `Normalizer` API and What It Does Not Do

### 4.1. Imports and Forms

```java
import java.text.Normalizer;

String canonical = Normalizer.normalize(
    input, Normalizer.Form.NFC
);
boolean alreadyNfc = Normalizer.isNormalized(
    input, Normalizer.Form.NFC
);
```

`Normalizer.normalize` returns a normalized string and **never mutates the input in place** because `String` is immutable. Handling `null` is the caller's job; do not pass null and treat a thrown exception as a structured DQ decision.

### 4.2. `Normalizer` Does Not Perform Case Conversion

```java
String a = Normalizer.normalize(
    "ABC", Normalizer.Form.NFC
);
String b = Normalizer.normalize(
    "abc", Normalizer.Form.NFC
);

System.out.println(a.equals(b)); // false
```

Case conversion is a **separate step**, governed by policy and locale. Java `Normalizer` does not fold emails, person names, identifiers, or tokens to lowercase.

### 4.3. `Normalizer` Does Not Strip Vietnamese Diacritics

`NFD` produces a decomposed sequence where **diacritics remain in the string**. Only when the caller **deliberately removes combining marks** does accent stripping happen—an **irreversible transformation that can corrupt identity**. Never say "NFD = accent-free."

### 4.4. `Normalizer` Does Not Solve Unicode Confusables

Latin `a` and a visually identical letter from another script can remain distinct code points after NFC/NFKC. Never use `equals(nfkc(a),nfkc(b))` as anti-spoofing protection for usernames or homoglyph checks. Sensitive domains require **identifier security profiles, script restrictions/confusable detection, and authoritative review**.

## 5. Vietnamese Unicode: Mark Ordering, Letter Đ, and Accent-Stripping Risks

### 5.1. An Example with Multiple Combining Marks

`Nguyễn` contains `ễ`, which can be encoded as:

```text
composed:
  "Nguyễn" [N g u y ễ n]

decomposed:
  "Nguye\u0302\u0303n" [N g u y e COMBINING CIRCUMFLEX COMBINING TILDE n]
```

`NFC` converges both forms to the same canonical string, whereas `String.equals` beforehand returns false. Store both raw and canonical versions to explain why collisions appear in uniqueness statistics.

### 5.2. Combining Mark Order Also Matters

Unicode normalization defines canonical ordering rules for combining marks, though **not every ordering or mark combination** renders or carries the same semantics. Do not reorder marks using ad-hoc regexes; rely on standard `Normalizer` rather than hand-coding Vietnamese mark tables.

### 5.3. `Đ/đ` Is Not Just "D/d + an Ordinary Accent"

Vietnamese `Đ` and `đ` are distinct letters. `NFD` followed by stripping all combining marks **does not by default** convert `Đ` to `D`. Therefore:

```text
"Đỗ" -> after some naive mark-stripping:
   "Đo" or "đo" after lowercasing,
   NOT necessarily "Do"/"do".
```

A system needing **accent-insensitive search** may add an explicit `đ→d` mapping, yet that is a **business search feature**, not canonical identity truth. `Đỗ` and `Do` can belong to two different people.

### 5.4. Never Use Accent-Folded Names to Confirm Identity Matches

```text
identity_source_id: independent verified ID
display_name_raw: "Đỗ"
name_nfc: "Đỗ"
name_search_folded: "do" (only if approved)
person_id: NOT DERIVED from search-folded name
```

In data matching, accent-folded names increase candidate recall while also raising the **false-positive rate**. Combine authoritative sources, DOB/address/verified IDs under proper permissions and approved purposes; never auto-merge solely because search keys match.

## 6. Locale Is a Language Policy, Not a Cosmetic Option

### 6.1. Avoid Zero-Argument `toLowerCase()` in Stable Keys

`String.toLowerCase()` without a `Locale` depends on the JVM/process **default locale**. The same dataset can yield different keys when services run under different environment locales. In language-neutral pipelines, consider:

```java
import java.util.Locale;

String key = text.toLowerCase(Locale.ROOT);
```

`Locale.ROOT` is language-neutral and suits some technical case normalizations **when the contract is genuinely case-insensitive**. Yet `toLowerCase(Locale.ROOT)` is not **full Unicode case folding** and is **not right for every name or language**.

### 6.2. Turkish I Is a Mandatory Test Case

Turkish distinguishes dotted and dotless I. Example:

| Input | `toLowerCase(Locale.ROOT)` | `toLowerCase(Locale.forLanguageTag("tr-TR"))` |
| --- | --- | --- |
| `I` | `i` | `ı` (dotless i) |
| `İ` | `i + U+0307` | `i` |
| `ı` | `ı` | `ı` |
| `i` | `i` | `i` |

```java
Locale turkish = Locale.forLanguageTag("tr-TR");

System.out.println(
    "I".toLowerCase(Locale.ROOT)
); // i
System.out.println(
    "I".toLowerCase(turkish)
); // ı
System.out.println(
    "İ".toLowerCase(Locale.ROOT)
); // i + COMBINING DOT ABOVE (U+0307)
System.out.println(
    "İ".toLowerCase(turkish)
); // i
```

If one ingestion worker uses `Locale.ROOT` while another uses a Turkish default locale, two keys can **alter collision/uniqueness groups**. Pin the locale tag and version in transform metadata; never mutate the JVM-wide default locale to fix a single field.

### 6.3. `equalsIgnoreCase` Is Not Equivalent to Locale-Aware Lowercasing

`String.equalsIgnoreCase` performs Java's case-insensitive comparison, **not language-specific collation**, does not guarantee full Unicode case folding, does not apply NFC/NFKC, and does not capture all linguistic equivalences. Avoid:

```java
if (name1.equalsIgnoreCase(name2)) {
    // WRONG: conclude same person.
}
```

Even when two strings are case-insensitively equal, they can still represent **two different people or products**. Separate **search comparators** from **authoritative identity**.

### 6.4. German `ß` Illustrates the Limits of Lowercasing

`"Straße".toLowerCase(Locale.ROOT)` does not become `"strasse"`. Some search/collation systems treat them as equivalent in a given scope, yet **Java's simple `toLowerCase` does not perform full Unicode case folding or language-specific collation**. When full Unicode case folding is needed, use a separately specified, versioned, and tested implementation rather than assuming `toLowerCase` suffices.

## 7. Unicode Whitespace: Not Every "Space" Is `U+0020`

### 7.1. Table of Important Whitespace Characters

| Representation | Code Point | Example / Meaning | Risk |
| --- | --- | --- | --- |
| ASCII SPACE | `U+0020` | Standard space | Recognized by most regexes/trims |
| TAB | `U+0009` | Tab delimiter | May be a structural delimiter |
| NO-BREAK SPACE | `U+00A0` | Keeps words from wrapping | `trim()`/`strip()` may not remove it |
| NARROW NO-BREAK SPACE | `U+202F` | Narrow non-breaking space | Appears in measurements / locale formats |
| IDEOGRAPHIC SPACE | `U+3000` | Fullwidth space | Needs international data policy |
| ZERO WIDTH SPACE | `U+200B` | Zero-width break opportunity | Not an ordinary space separator |
| ZERO WIDTH JOINER | `U+200D` | Joins script forms / emoji | **Must not be stripped blindly** |
| ZERO WIDTH NON-JOINER | `U+200C` | Controls joining in certain scripts | Stripping can alter meaning |
| BYTE ORDER MARK / FEFF | `U+FEFF` | Stream-start BOM or content char | Must distinguish stream signature from text content |

Never define "invisible character = error." Many code points control word wrapping, glyph joining, rendering, or reading order. You can **detect and flag for review** without blindly deleting them.

### 7.2. `trim()` and `strip()` Differ

```java
String withNbsp = "\u00A0A\u00A0";
String withSpace = " A ";

System.out.println(withSpace.trim());  // A
System.out.println(withSpace.strip()); // A

System.out.println(
    withNbsp.trim().equals("A")
); // false

System.out.println(
    withNbsp.strip().equals("A")
); // false
```

In Java, `trim()` strips code units up to `U+0020` per specification, whereas `strip()` uses `Character.isWhitespace`. `U+00A0` is `SPACE_SEPARATOR` yet `Character.isWhitespace(U+00A0)` is false, while `Character.isSpaceChar(U+00A0)` is true.

**Do not assume replacing `trim()` with `strip()` handles all Unicode whitespace.** Whenever a business contract calls for collapsing a set of spaces, enumerate and test that exact set of code points.

### 7.3. Regex `\s` Also Has Different Semantics

In Java regex, which code points `\s` matches depends on Unicode character-class flags and may not match `Character.isWhitespace` or `Character.isSpaceChar`. When a field needs an explicit policy:

```java
// Example: only ASCII space and horizontal TAB
String simple = text.replaceAll("[ \\t]+", " ");

// Example Unicode space separator category
// requires explicit business approval.
String categoryZs = text.replaceAll(
    "\\p{Zs}+", " "
);
```

```text
ASCII space collapse ≠ all Unicode whitespace collapse
Unicode category Zs ≠ default ignorable characters
Zero-width controls ≠ spaces to delete blindly
```

### 7.4. Whitespace Collapsing Fits Only Certain Fields

For **display names**, a policy may allow:

```text
"  Nguyễn  Văn\u00A0An  "
-> "Nguyễn Văn An"
```

yet for **source code, tokens, digital signatures, formatted poetry/text, addresses, file paths, or passwords**, collapsing whitespace can **corrupt data**. Field classification and approval are required before transforming.

## 8. Invisible Characters, Combining Marks, and Emoji: Detection Differs from Deletion

### 8.1. Zero Width Space `U+200B`

```java
String a = "a\u200Bb";
String b = "ab";

System.out.println(a.equals(b)); // false
System.out.println(
    Normalizer.normalize(
        a, Normalizer.Form.NFC
    ).equals(b)
); // false
```

Copy-paste can accidentally slip `U+200B` into an **identifier**; if the ID has an ASCII whitelist, that can be `INVALID_FORMAT`. In **free text of a language** where `U+200B` marks word boundaries, never delete it mechanically.

### 8.2. ZWJ `U+200D` and Joined Emoji

`👩🏽‍💻` is a cluster of Unicode components including **ZWJ**. If a pipeline strips all format characters (`Character.FORMAT`) to "clean" text, emoji can break apart or render differently; in several scripts, ZWJ/ZWNJ also control letter shaping.

```java
String joined = "👩🏽‍💻";

System.out.println(
    joined.length() > joined.codePointCount(
        0, joined.length()
    )
); // true: contains supplementary code points
```

NFC normalization **must not be used to assume every grapheme cluster has one code point**. Never strip `U+200D`, `U+200C`, or variation selectors globally.

### 8.3. Variation Selectors Can Change Rendering

A symbol code point combined with `U+FE0F` can render in emoji style in some environments, differing from text presentation. Even if an app allows matching regardless of variation selectors, that is a **separate search/presentation feature**; never strip `U+FE0F` from original text or integrity fingerprints.

### 8.4. Visually Similar Characters from Different Scripts

A name can mix Latin letters with lookalike characters from another script. NFC/NFKC will often miss confusables. Particularly for usernames, transaction identifiers, and security-sensitive fields, check:

- Allowed scripts per field/domain.
- Mixed-script confusables and spoofing risk.
- Unicode normalization policies and approved character repertoires.
- Human review/corrective workflows for suspicious cases.

**Never turn confusable detection into an instruction to auto-merge "lookalike" names.** Valid international names can legitimately use multiple scripts; decisions must reflect domain and permissions.

### 8.5. Never Strip Combining Marks Blindly

A regex stripping `\p{M}` after `NFD` deletes **valid Vietnamese diacritics** and essential marks in many scripts. Stripped strings can also create **collisions** with other names. If accent-insensitive search is desired, build a **secondary search feature** while preserving primary/display NFC and separate authoritative identifiers.

## 9. UTF-8 Decoding: Validate Bytes Before Forming a Java `String`

### 9.1. Turning Bytes into `String` Can Hide Source Corruption

A producer may send malformed UTF-8. If the decoder uses replacement mode, invalid bytes turn into `U+FFFD REPLACEMENT CHARACTER`. The pipeline then sees a seemingly "valid" `String` yet **has lost the original bytes**; subsequent canonicalization cannot recover them.

### 9.2. Use `CharsetDecoder` with `REPORT` for Strict Ingest

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
    throws CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
}
```

When `CharacterCodingException` occurs, assign `INVALID_ENCODING` with **byte offset / line / source-object evidence if the parser provides it**, rather than inserting replacement characters and claiming the source was valid. You may retain raw bytes in restricted storage per retention policy with a digest/ref, without dumping full PII bytes into logs.

### 9.3. Example of Malformed Byte Sequences

```java
byte[] invalid = new byte[] {
    (byte) 0xC3, (byte) 0x28
};
try {
    decodeUtf8Strict(invalid);
    throw new AssertionError("Expected invalid UTF-8");
} catch (CharacterCodingException expected) {
    // Mark INVALID_ENCODING; no canonical key.
}
```

Sequence `C3 28` does not encode valid UTF-8 because the byte following `C3` is not a continuation byte. **Do not treat a decoding failure as a retryable error** when the bytes will not change; route it with error code and owner.

### 9.4. BOM at Boundaries Differs from BOM Inside Payloads

A UTF-8 BOM consists of bytes `EF BB BF` at the start of a stream; file parsers may have a contract handling it as an **encoding signature**. However, `U+FEFF` appearing **inside a name, ID, or text** needs separate evaluation. Never run a global `text.replace("\uFEFF","")` without checking position and input contract.

## 10. Well-Formed UTF-16 in Java

### 10.1. Validating Surrogate Pairs Accurately

```java
static boolean isWellFormedUtf16(String s) {
    if (s == null) return false;
    for (int i = 0; i < s.length(); i++) {
        char c = s.charAt(i);
        if (Character.isHighSurrogate(c)) {
            if (i + 1 >= s.length()
                || !Character.isLowSurrogate(
                    s.charAt(i + 1)
                )) {
                return false;
            }
            i++; // Consume the matching low surrogate.
        } else if (Character.isLowSurrogate(c)) {
            return false;
        }
    }
    return true;
}
```

**A high surrogate not followed by a low surrogate**, or an isolated low surrogate, is invalid. Iterating via `codePoints()` does not replace this check, since Java can represent unpaired surrogates as values to inspect; validate before applying downstream transforms.

### 10.2. Converting Back to Bytes Can Corrupt Identity Under Replacement Encoding

```java
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static byte[] encodeUtf8Strict(String s)
    throws CharacterCodingException {

    ByteBuffer out = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .encode(CharBuffer.wrap(s));

    byte[] bytes = new byte[out.remaining()];
    out.get(bytes);
    return bytes;
}
```

Verify **decoder/encoder modes, encoding metadata, and the full pipeline**. Calls like `getBytes(StandardCharsets.UTF_8)` replace malformed sequences by default. Never compute identity hashes or signatures from replacement-altered bytes without detecting transform loss.

### 10.3. Do Not Confuse `INVALID_ENCODING` with `INVALID_BUSINESS_VALUE`

```text
malformed UTF-8 byte sequence -> INVALID_ENCODING
unpaired UTF-16 surrogate     -> INVALID_TEXT_REPRESENTATION
valid Unicode but wrong ID    -> INVALID_FIELD_FORMAT
valid text but suspicious ZWSP -> REVIEW_SUSPICIOUS_CHARACTER
NFC-canonical duplicates       -> DUPLICATE_CANONICAL_KEY
NFKC-only collision             -> COMPATIBILITY_COLLISION_REVIEW
```

Error groups need distinct codes to **remediate at the right source**. A record with valid UTF-8 whose characters break the order-ID policy is not "UTF-8 corrupt."

## 11. Field-Level Policies: One Function Cannot Fit Every Column

| Field | Illustrative Baseline | What **Not** to Do Automatically | Intended Use |
| --- | --- | --- | --- |
| Order ID | UTF-8/UTF-16 check, NFC, `[A-Z0-9-]+` whitelist | No NFKC on fullwidth, no auto diacritic/case stripping | Exact business key |
| Person display name | NFC, preserve diacritics, `Đ`, legitimate scripts | No diacritic stripping, no name-based merging | Display / identity evidence |
| Search name | NFC + optional lowercase per locale/case policy | Never treat as person ID | Candidate / search feature |
| Product name | NFC, optional NFKC per reviewed catalog policy | Never merge SKUs arbitrarily | Catalog search / fuzzy match |
| Free text | NFC when contract allows, preserve structure | Never strip ZWJ/ZWNJ/newlines | Text storage / display |
| Formatted description | Preserve raw; canonicalize at appropriate layer | Never collapse all whitespace | Rich text / doc content |
| Email | Use dedicated parser/semantic policy | Never strip dots/`+` tags or lowercase local-parts globally | Contact / review evidence |
| Phone number | Country/extension/provider-aware parser | Never strip punctuation with regex as an ID | Normalized contact candidate |
| Security username | Allowed scripts/confusable/security profile | Never treat NFC as anti-spoofing | Access / security identity |
| Canonical hash/signature | Documented encoding + normalized byte contract | Never mutate bytes before verification | Integrity / authentication |

**Transformation order affects outcomes:** lowercasing can introduce combining marks; canonicalizing after case conversion keeps outputs in the intended form. If policy is `NFC → lowercase(Locale.ROOT) → NFC`, pin **both order and version** rather than switching to `NFKC → lowercase` and assuming identical output.

### 11.1. Never Fix Business Unit Differences via Normalization

Codes `"0012"` and `"12"` can be **two distinct identifiers**. A phone number with a leading zero **does not self-identify its country**. A `ß` is not automatically equal to `ss` in every system. Only business semantics and authority define valid equivalences.

### 11.2. When Multiple Key Forms Are Needed, Name Them Explicitly

```text
raw_value                (immutable evidence)
nfc_value                (canonical representation)
search_key_root_v1       (case-normalized search feature)
search_key_locale_tr_v1  (language-specific feature)
compatibility_key_v1     (optional NFKC, collision reviewed)
business_identity_key    (authoritative ID, not name-derived)
```

A bare `normalized_value` column lacking profile and version cannot explain why two rows joined today yet failed to join last week.

## 12. Decision Matrix for Choosing `Normalizer`/`Locale` by Scenario

| Scenario | Recommended Action | Never Assume |
| --- | --- | --- |
| `Café` vs. `Cafe\u0301` | NFC to unify canonical equivalents | That two records are the same person |
| `Nguyễn` precomposed vs. decomposed | NFC to compare identical representation | That stripping all marks gives true identity |
| `KH-001` vs. `ＫＨ－００１` | NFKC creates a compatibility key for **review** | That fullwidth IDs should auto-convert to standard source keys |
| `①` vs. `1` | NFKC may fold for search | That two product codes/symbols are always equivalent |
| `I` vs. `ı` | Evaluate `tr-TR` locale separately | That default JVM locale is the business standard |
| `"A\u00A0B"` vs. `"A B"` | Collapse selected spaces if field policy permits | That `strip()` removes NBSP |
| `"a\u200Bb"` vs. `"ab"` | Flag `U+200B` in identifier profiles | That stripping all Unicode FORMAT chars is safe |
| Emoji `👩🏽‍💻` | Preserve grapheme sequence and display tests | That one displayed emoji equals one code point |
| Invalid UTF-8 input | Decoder `REPORT`; quarantine | That replacement characters represent original source content |
| Unpaired UTF-16 surrogate | Reject/record invalid representation | That `Normalizer` makes malformed strings valid |
| Mixed-script confusable ID | Security policy, review | That NFKC catches all spoofing |
| `Straße` vs. `STRASSE` | Tested language-specific search collation/casefold | That `toLowerCase(Locale.ROOT)` covers all case folding |

## 13. End-to-End Fixture: 20 Synthetic Values

Each record has `row_id`, `field_kind`, and `raw_value`. The fixture is designed to contain **two NFC canonical equivalence groups**, **three compatibility-only collisions** (including NBSP), **one ID field violating the whitelist**, and **one malformed UTF-16 string**. All data is synthetic, not real names or phone numbers.

| ID | Field | Input Content (escaped where needed) | Purpose |
| ---: | --- | --- | --- |
| 1 | `PERSON_NAME` | `Nguyễn Văn An` | Precomposed name |
| 2 | `PERSON_NAME` | `Nguye\u0302\u0303n Văn An` | Decomposed name, NFC-equivalent to row 1 |
| 3 | `PERSON_NAME` | `Nguyen Van An` | Stripped diacritics, **not** same NFC |
| 4 | `PERSON_NAME` | `Đỗ` | Contains `Đ` and tilde mark |
| 5 | `PERSON_NAME` | `Do` | Must not auto-merge with row 4 |
| 6 | `ORDER_ID` | `KH-001` | Valid ASCII ID |
| 7 | `ORDER_ID` | `ＫＨ－００１` | Fullwidth; NFC differs, NFKC matches row 6; invalid per whitelist |
| 8 | `LABEL` | `Café` | Precomposed label |
| 9 | `LABEL` | `Cafe\u0301` | NFC-equivalent to row 8 |
| 10 | `FREE_TEXT` | `A\u00A0B` | NO-BREAK SPACE |
| 11 | `FREE_TEXT` | `A B` | Standard SPACE |
| 12 | `FREE_TEXT` | `a\u200Bb` | ZERO WIDTH SPACE |
| 13 | `FREE_TEXT` | `ab` | Does not share NFC with row 12 |
| 14 | `SEARCH_TOKEN` | `I` | Turkish I locale check |
| 15 | `SEARCH_TOKEN` | `ı` | Dotless i; `tr-TR` locale can match row 14 |
| 16 | `FREE_TEXT` | `👩🏽‍💻` | Multi-code-point grapheme with ZWJ |
| 17 | `LABEL` | `①` | Compatibility char |
| 18 | `LABEL` | `1` | NFKC matches row 17, NFC differs |
| 19 | `FREE_TEXT` | `"\uD800"` | Unpaired high surrogate ⇒ `INVALID_TEXT_REPRESENTATION` |
| 20 | `FREE_TEXT` | `\uFEFFabc` | `U+FEFF` inside content, requires context review |

### 13.1. What We Will Verify from the Fixture

```text
Captured Java String values:                    20
Well-formed UTF-16:                             19
Malformed UTF-16:                                1 (row 19)
Strict ASCII order-ID format failures:           1 (row 7)
NFC equivalent collision groups:                 2 (rows 1/2, 8/9)
NFKC-only new collision pairs:                   3 (rows 6/7, 10/11, 17/18)
Selected-space collapse:
  "A\u00A0B" == "A B" after explicit transform      true
  "a\u200Bb" == "ab" after selected-space collapse false
Turkish lowercasing:
  "I" and "ı" equal after tr-TR lowercase          true
ROOT lowercasing:
  "I" and "ı" equal after ROOT lowercase            false
```

An **NFC collision group** is a group of values with identical canonical representation **within the same field**—not records of the same entity. A **compatibility-only collision** means **matching only after NFKC**; it must be reviewed before ever serving as a business key.

## 14. Designing a Step-by-Step Validation and Normalization Pipeline

### 14.1. Do Not Start with `String.toLowerCase().replaceAll(...)`

A stable pipeline should have clear stages:

```mermaid
flowchart TD
    A["Trusted bytes + declared encoding/source version"] --> B{"Strict UTF-8 decode"}
    B -->|"Malformed"| Q["INVALID_ENCODING: quarantine bytes ref"]
    B -->|"Decoded"| C{"Valid UTF-16/scalar sequence?"}
    C -->|"No"| R["INVALID_TEXT_REPRESENTATION"]
    C -->|"Yes"| D["Field & locale policy selection"]
    D --> E["NFC canonical representation"]
    E --> F["Domain validation and suspicious-char audit"]
    F --> G{"Field profile"}
    G -->|"Identifier"| H["Exact whitelist/business key"]
    G -->|"Person name"| I["Preserved display, reviewable match features"]
    G -->|"Search"| J["Optional lower/locale/NFKC features"]
    G -->|"Free text"| K["Preserve layout and grapheme semantics"]
    H --> L["Collision audit + DQ evidence"]
    I --> L
    J --> L
    K --> L
    L --> M["Versioned outcome/review/release gate"]
```

**Never let NFKC/casefold/search features overwrite raw bytes.** They are distinct representations serving distinct purposes.

### 14.2. Contract for Every Profile

```text
profile_id and version
field_kind and tenant/dataset scope
source_encoding and parser version
well-formedness/invalid-code-point policy
base Unicode normalization form
case normalization and locale tag (if any)
allowed/disallowed character classes
whitespace and invisible character handling
canonical validation regex/domain rules
collision type and decision policy
raw+canonical evidence refs and retention
source manifest and evaluation cutoff
```

Writing only `"normalize=true"` in a profile does not tell you whether the system uses NFC, NFKC, or accent stripping. **Profile version is part of result identity**, especially when materializing keys, building unique indexes, or computing historical DQ metrics.

### 14.3. Separate Detection Results from Remediation Actions

| Phenomenon | Suggested State | Safe Action |
| --- | --- | --- |
| NFC-equivalent strings | `CANONICAL_EQUIVALENCE` | Reconcile duplicates per **key contract**, preserve raw |
| NFKC-only collision | `COMPATIBILITY_COLLISION` | Do not auto-merge; domain review |
| Fullwidth ID violating whitelist | `INVALID_ID_FORMAT` | Route to validation finding / quarantine |
| Unpaired surrogate | `INVALID_TEXT_REPRESENTATION` | Do not generate canonical key |
| `U+200B` in free text | `REVIEW_INVISIBLE` if policy requires | Preserve content, review per domain |
| `U+200D` in emoji | `VALID_PRESERVED_FORMATTING` | Do not strip |
| Truncated UTF-8 | `INVALID_ENCODING` | Quarantine raw bytes ref, never replace blindly |
| Accent-insensitive name match | `CANDIDATE_ONLY` | Verify additional identity evidence |

**Collision ≠ duplicate customer** and **invalid format ≠ invalid encoding**. Keep finding codes separate so teams fix the right layer.

### 14.4. Important Testing Invariants

\[
NFC(NFC(x))=NFC(x)
\]

\[
\operatorname{isWellFormedUtf16}(x)=false
\Rightarrow \text{no canonical business key}
\]

For **ASCII-only IDs**:

```text
Valid identifier:
  "KH-001" => VALID and key "KH-001"

Compatibility-only spelling:
  "ＫＨ－００１" => INVALID_FIELD_FORMAT, not auto-merge
```

For **free text**, there is no invariant that "stripping invisible characters is safe." Test real samples for each script and locale before enabling transforms.

## 15. Java 17: Program Normalizing and Auditing 20 Records

The program below uses **JDK 17** and the standard library only. For self-study, you can save the class as `UnicodeQualityAuditDemo.java` in a **separate practice environment**; that file **is not created within this Worker task's scope**. The program touches no database, files, network, or real PII.

It performs:

1. Constructs 20 fixture strings, including Unicode variants and an unpaired surrogate.
2. Classifies **well-formedness** before calling `Normalizer`.
3. Normalizes valid strings to `NFC`, keeping raw inputs and profile/state.
4. Flags fullwidth `ORDER_ID` violating the whitelist, and invisible characters requiring review in free text.
5. Groups strings **within the same field kind** sharing an NFC value.
6. Computes **compatibility-only pairs** matching under NFKC yet differing under NFC.
7. Compares `Locale.ROOT` vs. Turkish locale, selected-space collapsing, and emoji UTF-16/code-point counts.
8. Tests invalid UTF-8 with a `REPORT` decoder.
9. Asserts all counts and characteristic pairs without performing any auto-merge.

### 15.1. Complete Java Code

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class UnicodeQualityAuditDemo {
    enum Kind {
        PERSON_NAME,
        ORDER_ID,
        LABEL,
        FREE_TEXT,
        SEARCH_TOKEN
    }

    enum State {
        VALID,
        INVALID_TEXT_REPRESENTATION,
        INVALID_ID_FORMAT,
        REVIEW_INVISIBLE
    }

    record Row(
        int id,
        Kind kind,
        String raw
    ) {}

    record Audit(
        Row row,
        State state,
        String nfc,
        String profileVersion
    ) {}

    record CanonKey(
        Kind kind,
        String value
    ) {}

    record Summary(
        int captured,
        int wellFormed,
        int invalidUtf16,
        int invalidIdFormat,
        int reviewInvisible,
        int nfcCollisionGroups,
        int nfkcOnlyPairs
    ) {}

    static final Locale TURKISH =
        Locale.forLanguageTag("tr-TR");
    static final String PROFILE_VERSION =
        "unicode-nfc-field-demo-v1";

    static List<Row> fixture() {
        return List.of(
            new Row(
                1,Kind.PERSON_NAME,"Nguyễn Văn An"
            ),
            new Row(
                2,Kind.PERSON_NAME,
                "Nguye\u0302\u0303n Văn An"
            ),
            new Row(
                3,Kind.PERSON_NAME,"Nguyen Van An"
            ),
            new Row(4,Kind.PERSON_NAME,"Đỗ"),
            new Row(5,Kind.PERSON_NAME,"Do"),
            new Row(6,Kind.ORDER_ID,"KH-001"),
            new Row(7,Kind.ORDER_ID,"ＫＨ－００１"),
            new Row(8,Kind.LABEL,"Café"),
            new Row(9,Kind.LABEL,"Cafe\u0301"),
            new Row(10,Kind.FREE_TEXT,"A\u00A0B"),
            new Row(11,Kind.FREE_TEXT,"A B"),
            new Row(12,Kind.FREE_TEXT,"a\u200Bb"),
            new Row(13,Kind.FREE_TEXT,"ab"),
            new Row(14,Kind.SEARCH_TOKEN,"I"),
            new Row(15,Kind.SEARCH_TOKEN,"ı"),
            new Row(16,Kind.FREE_TEXT,"👩🏽‍💻"),
            new Row(17,Kind.LABEL,"①"),
            new Row(18,Kind.LABEL,"1"),
            // Construct malformed UTF-16 without
            // embedding a lone surrogate in the source.
            new Row(
                19,Kind.FREE_TEXT,
                String.valueOf((char) 0xD800)
            ),
            new Row(20,Kind.FREE_TEXT,"\uFEFFabc")
        );
    }

    static boolean wellFormedUtf16(String s) {
        if (s == null) return false;
        for (int i=0;i<s.length();i++) {
            char ch=s.charAt(i);
            if (Character.isHighSurrogate(ch)) {
                if (i+1>=s.length()
                    || !Character.isLowSurrogate(
                        s.charAt(i+1)
                    )) {
                    return false;
                }
                i++;
            } else if (Character.isLowSurrogate(ch)) {
                return false;
            }
        }
        return true;
    }

    static String nfc(String text) {
        if (!wellFormedUtf16(text)) {
            throw new IllegalArgumentException(
                "Malformed UTF-16 text"
            );
        }
        return Normalizer.normalize(
            text,Normalizer.Form.NFC
        );
    }

    static String nfkc(String text) {
        if (!wellFormedUtf16(text)) {
            throw new IllegalArgumentException(
                "Malformed UTF-16 text"
            );
        }
        return Normalizer.normalize(
            text,Normalizer.Form.NFKC
        );
    }

    static String searchKey(
        String text,Locale locale
    ) {
        // Explicit order and locale; not a
        // substitute for full Unicode case folding.
        String canonical=nfc(text);
        return nfc(canonical.toLowerCase(locale));
    }

    static boolean hasReviewInvisible(String s) {
        return s.codePoints().anyMatch(
            cp -> cp==0x200B || cp==0xFEFF
        );
    }

    static State classify(Row row) {
        if (!wellFormedUtf16(row.raw())) {
            return State.INVALID_TEXT_REPRESENTATION;
        }
        String base=nfc(row.raw());
        if (row.kind()==Kind.ORDER_ID
            && !base.matches("[A-Z0-9-]+")) {
            return State.INVALID_ID_FORMAT;
        }
        if (row.kind()==Kind.FREE_TEXT
            && hasReviewInvisible(base)) {
            return State.REVIEW_INVISIBLE;
        }
        return State.VALID;
    }

    static List<Audit> audit(List<Row> rows) {
        List<Audit> result=new ArrayList<>();
        for (Row row:rows) {
            State state=classify(row);
            String canonical =
                state==State.INVALID_TEXT_REPRESENTATION
                    ? null : nfc(row.raw());
            result.add(new Audit(
                row,state,canonical,PROFILE_VERSION
            ));
        }
        return result;
    }

    static Map<CanonKey,List<Integer>> groupsNfc(
        List<Audit> rows
    ) {
        Map<CanonKey,List<Integer>> groups=
            new HashMap<>();
        for (Audit a:rows) {
            if (a.nfc()==null) continue;
            CanonKey key=new CanonKey(
                a.row().kind(),a.nfc()
            );
            groups.computeIfAbsent(
                key,k->new ArrayList<>()
            ).add(a.row().id());
        }
        return groups;
    }

    static int countNfcCollisionGroups(
        List<Audit> rows
    ) {
        int count=0;
        for (var ids:groupsNfc(rows).values()) {
            if (ids.size()>1) count++;
        }
        return count;
    }

    static int countNfkcOnlyPairs(
        List<Audit> rows
    ) {
        // O(n^2) ONLY for the 20-row test fixture.
        // Never use all-pairs for large production data.
        int count=0;
        for (int i=0;i<rows.size();i++) {
            Audit a=rows.get(i);
            if (a.nfc()==null) continue;
            for (int j=i+1;j<rows.size();j++) {
                Audit b=rows.get(j);
                if (b.nfc()==null
                    || a.row().kind()!=b.row().kind()) {
                    continue;
                }
                if (a.nfc().equals(b.nfc())) {
                    continue; // Already NFC-equivalent.
                }
                if (nfkc(a.nfc()).equals(nfkc(b.nfc()))) {
                    count++;
                }
            }
        }
        return count;
    }

    static String collapseSelectedSpaceSeparators(
        String source
    ) {
        // EXPLICIT OPTIONAL PROFILE:
        // ASCII SPACE/TAB and Unicode category Zs.
        // Do not remove ZWSP/ZWJ/ZWNJ or newlines.
        String text=nfc(source);
        StringBuilder out=new StringBuilder();
        boolean previousSpace=false;
        for (int offset=0;offset<text.length();) {
            int cp=text.codePointAt(offset);
            offset+=Character.charCount(cp);
            boolean chosenSpace =
                cp==' ' || cp=='\t'
                || Character.getType(cp)
                    ==Character.SPACE_SEPARATOR;

            if (chosenSpace) {
                if (out.length()>0 && !previousSpace) {
                    out.append(' ');
                }
                previousSpace=true;
            } else {
                out.appendCodePoint(cp);
                previousSpace=false;
            }
        }
        if (out.length()>0
            && out.charAt(out.length()-1)==' ') {
            out.setLength(out.length()-1);
        }
        return out.toString();
    }

    static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {

        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    }

    static Audit item(
        List<Audit> audits,int wantedId
    ) {
        for (Audit a:audits) {
            if (a.row().id()==wantedId) return a;
        }
        throw new IllegalArgumentException(
            "Unknown fixture ID: "+wantedId
        );
    }

    static void expect(
        String what,Object actual,Object expected
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                what+": expected="+expected
                    +" actual="+actual
            );
        }
    }

    static void require(
        String what,boolean condition
    ) {
        if (!condition) {
            throw new AssertionError(what);
        }
    }

    static Summary summarize(List<Audit> audits) {
        Map<State,Integer> counts =
            new EnumMap<>(State.class);
        for (Audit a:audits) {
            counts.merge(a.state(),1,Integer::sum);
        }
        int invalidUtf16=counts.getOrDefault(
            State.INVALID_TEXT_REPRESENTATION,0
        );
        return new Summary(
            audits.size(),
            audits.size()-invalidUtf16,
            invalidUtf16,
            counts.getOrDefault(
                State.INVALID_ID_FORMAT,0
            ),
            counts.getOrDefault(
                State.REVIEW_INVISIBLE,0
            ),
            countNfcCollisionGroups(audits),
            countNfkcOnlyPairs(audits)
        );
    }

    public static void main(String[] args) {
        List<Audit> audits=audit(fixture());
        Summary s=summarize(audits);

        expect("captured",s.captured(),20);
        expect("well-formed UTF-16",s.wellFormed(),19);
        expect("malformed UTF-16",s.invalidUtf16(),1);
        expect("invalid order ID",s.invalidIdFormat(),1);
        expect("review invisibles",s.reviewInvisible(),2);
        expect("NFC collision groups",s.nfcCollisionGroups(),2);
        expect("NFKC-only pairs",s.nfkcOnlyPairs(),3);

        expect(
            "row 7 strict format",
            item(audits,7).state(),
            State.INVALID_ID_FORMAT
        );
        expect(
            "row 19 no NFC value",
            item(audits,19).nfc(),null
        );

        // Two canonical equivalences.
        expect(
            "Vietnamese composed vs decomposed",
            item(audits,1).nfc(),item(audits,2).nfc()
        );
        expect(
            "Café composed vs decomposed",
            item(audits,8).nfc(),item(audits,9).nfc()
        );
        require(
            "Accentless name is not same NFC",
            !item(audits,1).nfc().equals(
                item(audits,3).nfc()
            )
        );
        require(
            "Đỗ is not Do",
            !item(audits,4).nfc().equals(
                item(audits,5).nfc()
            )
        );

        // Three additional compatibility-only pairs.
        require(
            "fullwidth order ID NFC remains distinct",
            !item(audits,6).nfc().equals(
                item(audits,7).nfc()
            )
        );
        expect(
            "fullwidth order ID NFKC",
            nfkc(item(audits,6).nfc()),
            nfkc(item(audits,7).nfc())
        );
        require(
            "NBSP text NFC remains distinct",
            !item(audits,10).nfc().equals(
                item(audits,11).nfc()
            )
        );
        expect(
            "NBSP text NFKC compatibility",
            nfkc(item(audits,10).nfc()),
            nfkc(item(audits,11).nfc())
        );
        require(
            "circled number NFC distinct",
            !item(audits,17).nfc().equals(
                item(audits,18).nfc()
            )
        );
        expect(
            "circled number NFKC compatibility",
            nfkc(item(audits,17).nfc()),
            nfkc(item(audits,18).nfc())
        );

        // Optional whitespace normalization,
        // NOT applied to raw/free-text baseline.
        expect(
            "NBSP collapses only when explicitly requested",
            collapseSelectedSpaceSeparators(
                item(audits,10).nfc()
            ),
            collapseSelectedSpaceSeparators(
                item(audits,11).nfc()
            )
        );
        require(
            "ZWSP does not collapse",
            !collapseSelectedSpaceSeparators(
                item(audits,12).nfc()
            ).equals(
                collapseSelectedSpaceSeparators(
                    item(audits,13).nfc()
                )
            )
        );

        // Compare locale-dependent search keys.
        require(
            "Turkish I/dotless-i search equivalent",
            searchKey("I",TURKISH).equals(
                searchKey("ı",TURKISH)
            )
        );
        require(
            "ROOT I/dotless-i search distinct",
            !searchKey("I",Locale.ROOT).equals(
                searchKey("ı",Locale.ROOT)
            )
        );
        expect(
            "Turkish capital dotted I lowercases to i",
            searchKey("İ",TURKISH),"i"
        );

        String emoji=item(audits,16).nfc();
        expect("emoji UTF-16 units",emoji.length(),7);
        expect(
            "emoji code points",
            emoji.codePointCount(0,emoji.length()),4
        );

        for (Audit a:audits) {
            if (a.nfc()!=null) {
                require(
                    "NFC idempotent for row "+a.row().id(),
                    nfc(a.nfc()).equals(a.nfc())
                );
            }
        }

        // Strict malformed UTF-8 detection.
        boolean invalidBytesRejected=false;
        try {
            decodeUtf8Strict(new byte[] {
                (byte) 0xC3,(byte) 0x28
            });
        } catch (CharacterCodingException expected) {
            invalidBytesRejected=true;
        }
        require("invalid UTF-8 rejected",invalidBytesRejected);

        Map<CanonKey,List<Integer>> groups =
            groupsNfc(audits);
        List<List<Integer>> collisionIds =
            new ArrayList<>();
        for (var entry:groups.entrySet()) {
            if (entry.getValue().size()>1) {
                collisionIds.add(
                    List.copyOf(entry.getValue())
                );
            }
        }
        collisionIds.sort(
            Comparator.comparingInt(ids->ids.get(0))
        );
        expect(
            "NFC duplicate group IDs",
            collisionIds,
            List.of(List.of(1,2),List.of(8,9))
        );

        System.out.printf(
            Locale.ROOT,
            "captured=%d well_formed=%d "
                + "invalid_utf16=%d invalid_order_id=%d "
                + "review_invisible=%d "
                + "nfc_collision_groups=%d "
                + "nfkc_only_pairs=%d%n",
            s.captured(),s.wellFormed(),s.invalidUtf16(),
            s.invalidIdFormat(),s.reviewInvisible(),
            s.nfcCollisionGroups(),s.nfkcOnlyPairs()
        );
        System.out.println(
            "NFC collision IDs: "+collisionIds
        );
        System.out.println(
            "No identity merge performed. "
                + "Collisions require field-specific policy."
        );
    }
}
```

### 15.2. Expected Summary Output

```text
captured=20 well_formed=19
invalid_utf16=1 invalid_order_id=1
review_invisible=2
nfc_collision_groups=2
nfkc_only_pairs=3

NFC collision IDs: [[1, 2], [8, 9]]
No identity merge performed.
Collisions require field-specific policy.
```

**Meaning of the denominators:** `well_formed=19` means 19 strings have valid UTF-16, **not** that 19 strings satisfy all business rules. Row 7 has valid UTF-16 yet **invalid `ORDER_ID` format**. Rows 12/20 are flagged `REVIEW_INVISIBLE` per the fixture; do not assume their bytes are corrupt or must be deleted.

### 15.3. Why Does the NFKC Analysis Also Include Rows 10/11?

`NFKC` converts not only fullwidth characters and circled numbers, but also normalizes `U+00A0 NO-BREAK SPACE` into `U+0020 SPACE`. The three **new** pairs compared to NFC in the fixture are:

| Pair | Field | Prior Difference | NFKC Result |
| --- | --- | --- | --- |
| 6–7 | `ORDER_ID` | ASCII vs. fullwidth | `KH-001` |
| 10–11 | `FREE_TEXT` | NBSP vs. SPACE | `A B` |
| 17–18 | `LABEL` | `①` vs. `1` | `1` |

In this lesson, counting all three cases is **a mandatory test**: if you measure compatibility collisions only on fullwidth/circled numbers, you underestimate the impact of switching `NFC` to `NFKC` on text fields.

### 15.4. What the Program Intentionally Leaves Unimplemented

- Does not identify customers by name or label; **collisions are findings only**.
- Does not run `Normalizer` on malformed UTF-16; row 19 gets no canonical key.
- Does not overwrite raw strings with normalized strings in source capture.
- Does not use `NFKC` as a business identity key.
- Does not generate real personal data or send network traffic.
- Does not implement full grapheme segmentation for every language/emoji.
- Does not provide full Unicode case folding or confusable detection.
- Does not apply the fixture's `O(N^2)` all-pairs loop to large datasets.
- Does not certify production outputs or run Content QA / refactoring.

In real implementations, replace these limits with **source authority, field profiles, artifact evidence, security/retention controls, scalable architecture, and independently labeled tests**.

## 16. Counting Code Points and Inspecting Strings Without Breaking Surrogate Pairs

### 16.1. Printing Code Points in a Safe Debug Helper

```java
import java.util.Locale;

static String codePointsOf(String text) {
    if (!isWellFormedUtf16(text)) {
        return "MALFORMED_UTF16";
    }
    StringBuilder out=new StringBuilder();
    text.codePoints().forEach(cp -> {
        if (out.length()>0) out.append(' ');
        out.append(
            String.format(
                Locale.ROOT,"U+%04X",cp
            )
        );
    });
    return out.toString();
}
```

**This is a conceptual standalone snippet**; `isWellFormedUtf16` appeared in section 10 (or use `wellFormedUtf16` from the full program). If compiling as a standalone class, define or import the matching helper. Never print raw PII alongside code-point dumps into public logs; restrict debugging to authorized environments.

### 16.2. Iterating by Code Point Instead of `char`

```java
String emoji="👩🏽‍💻";

for (int offset=0; offset<emoji.length();) {
    int cp=emoji.codePointAt(offset);
    // inspect cp; preserve grapheme semantics
    offset+=Character.charCount(cp);
}
```

`codePointAt` does not handle malformed UTF-16 safely on its own; **validate well-formedness** first. Iterating by code point still does not prevent **splitting inside grapheme clusters** when truncating or wrapping UI text.

### 16.3. Using `Character.getType` with Specific Intent

`Character.getType(cp)==Character.NON_SPACING_MARK` identifies one group of combining marks; `Character.SPACE_SEPARATOR` identifies one class of Unicode spaces; `Character.FORMAT` spans formatting/control characters. **Never delete an entire category blindly.** An allowlist policy for `ORDER_ID` differs completely from policies for person names or free text.

## 17. Auditing Collisions by Field Without Mixing Error Categories

### 17.1. A Pair Can Appear Under Multiple Transformations

Rows 1/2 **already collide under NFC**; if they also match under NFKC, that is **not a new compatibility-only pair**. Definitions:

```text
NFC_COLLISION:
  same(field_kind, NFC(a)) == same(field_kind, NFC(b))

NFKC_ONLY_COLLISION:
  NFC(a) != NFC(b)
  AND NFKC(a) == NFKC(b)
  AND same field_kind/scope
```

Separating the two conditions gives the fixture **2 NFC groups** and **3 pairs appearing only after NFKC**, avoiding summing them indiscriminately into "5 duplicated entities."

### 17.2. Canonical Collisions Differ from Business Duplicates

Rows 1/2 share the same NFC name, yet in a real customer table **two people can share a name**. Using `canonical_name` alone as a uniqueness business key causes false FAILs and false merges. For `ORDER_ID`, uniqueness typically lives on `(tenant_id,canonical_order_id,source_version_id)` backed by source manifests, retry semantics, and content fidelity.

### 17.3. Ratios Require Proper Denominators

In the fixture:

```text
raw strings captured                       = 20
strings well-formed for Unicode NFC         = 19
NFC collision groups                        = 2
NFC collision rows (two pairs)              = 4
extra rows within NFC groups               = 2
NFKC-only pair comparisons                  = 3
invalid UTF-16 rows                         = 1
invalid strict order-ID format rows         = 1
review-invisible rows                       = 2
```

To compute the **NFC extra-row share** across well-formed strings in the fixture:

\[
\frac{2}{19}\times 100\%\approx 10.53\%.
\]

**Never call 10.53% a "duplicate customer record rate"**: the denominator mixes multiple field kinds and only illustrates canonical-value multiplicity.

## 18. Integrating Java Normalizers with PostgreSQL Without Confusing Collations

### 18.1. Java `String` Equality Does Not Imply Identical Database Collations

In Java, `String.equals` compares UTF-16 code units. In SQL, text comparisons, sorting, unique indexes, and equality predicates depend on **database collations, ICU/OS providers, deterministic vs. nondeterministic settings, and database versions**. Never assume:

```text
Java.equals(nfc(a), nfc(b))
  == every SQL text equality/collation comparator
```

When business identity requires **exact canonical byte equality**, define an explicit contract for **UTF-8, NFC form, case policy, collation/comparator, and key version**, backed by cross-layer tests. An accent-insensitive collation can treat strings outside NFC as equal—useful for **search**, yet dangerous for **exact source keys**.

### 18.2. Audit Schema Storing Raw References and Versioned Canonical Outputs

```sql
CREATE TABLE dq_unicode_normalization_audit (
    normalization_run_id TEXT NOT NULL,
    source_row_ref       TEXT NOT NULL,
    tenant_id            TEXT NOT NULL,
    field_kind           TEXT NOT NULL,
    raw_secure_ref       TEXT NOT NULL,
    canonical_nfc        TEXT,
    optional_search_key  TEXT,
    profile_version      TEXT NOT NULL,
    java_runtime_version TEXT NOT NULL,
    source_encoding      TEXT NOT NULL,
    validation_state     TEXT NOT NULL
        CHECK (validation_state IN (
            'VALID',
            'INVALID_ENCODING',
            'INVALID_TEXT_REPRESENTATION',
            'INVALID_ID_FORMAT',
            'REVIEW_INVISIBLE',
            'EVALUATION_ERROR'
        )),
    evaluated_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        normalization_run_id,source_row_ref,field_kind
    ),
    CHECK (
        validation_state NOT IN (
            'INVALID_ENCODING',
            'INVALID_TEXT_REPRESENTATION'
        )
        OR canonical_nfc IS NULL
    )
);
```

**Why not store malformed bytes in a `TEXT` column?** PostgreSQL `TEXT` obeys the database encoding and is not an arbitrary raw byte store; malformed UTF-8 or unpaired UTF-16 must never be coerced into fake strings for storage. Keep **access-controlled raw byte/object refs** in quarantine and error metadata in the audit table. `raw_secure_ref` is a **controlled locator**, not a public download URL.

### 18.3. Once Java Emits Canonical Text, SQL Counts Collisions by Scope

```sql
SELECT
    normalization_run_id,
    tenant_id,field_kind,profile_version,
    canonical_nfc,
    COUNT(*) AS source_value_n,
    COUNT(*)-1 AS extra_value_rows
FROM dq_unicode_normalization_audit
WHERE validation_state IN (
        'VALID','INVALID_ID_FORMAT','REVIEW_INVISIBLE'
    )
  AND canonical_nfc IS NOT NULL
GROUP BY
    normalization_run_id,
    tenant_id,field_kind,profile_version,
    canonical_nfc
HAVING COUNT(*)>1
ORDER BY tenant_id,field_kind;
```

**This query counts canonical-value collisions, not confirmed duplicate customers.** It can include **invalid ID-format rows for profiling**; for **release-grade identifier uniqueness**, restrict to `field_kind='ORDER_ID' AND validation_state='VALID'` and reconcile against the expected manifest/source version. SQL results vary by **collation**: pin comparators or use exact byte/hex comparisons before declaring exact equality.

### 18.4. Avoid Mixing Profiles in the Same Group

```sql
-- WRONG: ignores field kind and normalization version.
SELECT canonical_nfc,COUNT(*)
FROM dq_unicode_normalization_audit
GROUP BY canonical_nfc
HAVING COUNT(*)>1;
```

That query can merge one tenant's order IDs with another tenant's product labels, or mix outputs from **two semantically different normalization versions**. In data quality analysis, group by **tenant/dataset/field/profile/source snapshot**, not text value alone.

### 18.5. Canonical Bytes for Cross-System Verification Across Differing Collations

When checking **exact normalized UTF-8 bytes** in SQL, convert validated text once source/DB encodings are confirmed:

```sql
-- PostgreSQL example: inspect UTF-8 byte representation
-- of already-validated canonical text.
SELECT
    source_row_ref,
    encode(
        convert_to(canonical_nfc,'UTF8'),'hex'
    ) AS canonical_utf8_hex
FROM dq_unicode_normalization_audit
WHERE canonical_nfc IS NOT NULL
  AND profile_version='unicode-nfc-field-demo-v1';
```

This is a **byte representation inspection**, not proof of source authority. When storing normalized bytes/hashes for comparison, record **digest algorithm, locale/profile version, and source refs**. SHA-256 or hex encoding **never means** "the value is non-sensitive" or "these two records are the same person."

## 19. Designing Evidence Records and Check Results

### 19.1. Evidence Envelope

A normalization check needs enough metadata to reproduce:

```text
evaluation_run_id,tenant_id,dataset_id,source_record_id
source_file/object/version and byte-range reference
source_encoding and strict-decode decision
field_kind,raw_secure_ref
normalizer_form and profile_version
java_runtime_build, Unicode data version if available
locale language tag and case operation
whitespace/visible-control policy
canonical output secure reference or bounded digest
input validation state and reason code
collision candidate group and membership
rule_id,rule_version,evaluator_build
as_of/source snapshot/manifest version
approval/review status and downstream decision
```

**Never invent a `"Unicode vX.Y"` metadata value if the JDK does not expose it authoritatively.** When exact Unicode data version is unavailable, pin **JDK vendor/build, normalizer library build, test corpus, and rule-spec hash**, marking unknown if needed.

### 19.2. Versioned Transformation Lineage

```mermaid
flowchart TD
    A["Source bytes + encoding contract"] --> B["Strict decoder v1"]
    B --> C["Raw text + source record version"]
    C --> D["NFC profile v1"]
    D --> E["Display/store canonical text"]
    D --> F["Search feature policy v1"]
    F --> G["Candidate retrieval only"]
    D --> H["Exact identifier validation"]
    H --> I["Authoritative key and uniqueness audit"]
    A --> J["Immutable raw evidence ref"]
    B --> K["Failure/unknown evidence"]
    I --> L["DQ gate + versioned publication"]
    G --> L
    J --> L
    K --> L
```

Never treat a search feature as an **identity source** just because it is named `normalized_text`. `raw_text` and `nfc_value` are two representations of the same source observation; **`validation_state`** is a separate verdict.

### 19.3. Each Transform Can Emit Multiple Output Attributes

| Attribute | Role |
| --- | --- |
| `raw_secure_ref` | Traces back to original bytes under ACL/retention |
| `text_nfc` | Canonical representation preserving diacritics and many format chars |
| `search_key` | Case/compatibility/punctuation-folded feature per separate policy |
| `business_key` | Authoritative verified business key |
| `validation_state` | `VALID`/`INVALID`/`REVIEW`/`UNKNOWN` per rule |
| `collision_group_id` | Post-transform technical candidate group |
| `resolution_state` | Resolved business identity or pending |
| `profile_version` | Reproducibility / rollback / migration |

Never interpret a `collision_group_id` as a **merged entity ID**.

## 20. Data Quality: Connecting Normalization to the Six DQ Dimensions

### 20.1. Completeness

Suppose a manifest lists 10,000 source customer IDs, yet only 9,900 records passed strict decoding and normalization. `COUNT(DISTINCT nfc_name)` over those 9,900 records may look clean while failing to prove 100% source processing. Track:

```text
expected source partitions/files/rows
observed/captured rows
strict-decode success/failure rows
canonicalization success/failure rows
distinct source identity coverage
replay/backfill window and cutoff
```

**A pipeline that drops invalid strings must never report "all rows are NFC valid"** when 100 rows were discarded prior to checking.

### 20.2. Validity

`Normalizer.normalize` returning an NFC string does not prove `ORDER_ID` is valid. Even after NFC, it can still hold fullwidth characters, `U+200B`, or non-whitelisted characters. Validity must check:

```text
well-formedness -> normalization -> field format/domain
-> allowed chars/script -> source-authority constraints
```

Especially for strictly formatted identifiers, never use `NFKC` to "fix" fullwidth input without raising a validation finding.

### 20.3. Accuracy

An NFC-normalized name can still be **misspelled**, and a lowercased email can still belong to the wrong customer. Accuracy requires authoritative references/verification and provenance. Accent folding supports candidate matching, never identity verification.

### 20.4. Consistency

Java service A uses `NFC + Locale.ROOT`, while Java service B uses `NFKC + Turkish default`. The two services generate different canonical keys from identical raw inputs. Monitor:

- JDK/vendor/version/locale rules.
- Profile versions and normalization ordering.
- Collision counts per version.
- Data-product/tenant/field-specific exceptions.
- Golden test corpora across Java/SQL/search indexes.

When two systems diverge in semantics, DQ must report **`CONSISTENCY_POLICY_DRIFT`** rather than picking a winner by output counts.

### 20.5. Uniqueness

NFC unifies raw variants for accurate uniqueness checks. Still, **person names are not unique business keys**; emails can be shared or reassigned; phone numbers change owners. `NFKC` broadens equivalence classes, so measure **new collisions** before rollout.

### 20.6. Timeliness

If normalizer v2 takes hours to backfill 500 million records while the search index stays on v1, new events may fail to match old records. Plan staged migrations, dual-write/dual-read if policy allows, **cutover watermarks, and synchronized source/consumer versions**. Fast normalization completion does not make data **fresh enough** if producer events arrive late.

## 21. Security and Privacy: Normalization Does Not Replace Authorization

### 21.1. Unicode Confusable Attacks

NFC/NFKC are not complete defenses against homoglyphs, mixed-script spoofing, or bidirectional text attacks. For security-sensitive identifiers, policies may enforce **allowed scripts, reserved names, confusable checks, bidi restrictions, and challenge/review workflows**, surfacing clear contextual messages. Never block legitimate international names with a misapplied ASCII regex.

### 21.2. Never Solve Injection with Normalization

An NFC/NFKC-normalized string can still trigger **SQL injection, XSS, command injection, or path traversal** in unsafe sinks. Enforce **parameterized SQL, context-aware output encoding, path validation, and access controls**; normalization never substitutes for these defenses.

### 21.3. Protect Both Raw and Canonical Forms Together

Canonical representations can still be **PII**. An accent- and case-folded `search_key` can still link back to a real person's name. Enforce:

- Data classification and purpose limitation.
- Restricted read permissions on raw, normalized, and search features.
- Encryption and secret management for tokenization.
- Matching retention/expiry for **raw data, canonical forms, indexes, cached copies, and exports**.
- Never use raw names, emails, or phones as metric labels.
- Audit reads, exports, and merges by tenant and legitimate purpose.

Unsalted hashes of emails do not automatically **anonymize** data; email/phone dictionaries are guessable, and keyed tokens can still retain linkability.

### 21.4. Never Log PII into Exception Logs

On invalid UTF-8/UTF-16, logs should record:

```text
error_code=INVALID_TEXT_REPRESENTATION
source_record_ref=restricted:id
field_kind=PERSON_NAME
source_object_version=...
profile_version=...
byte_offset_or_code_unit_offset=... if available
review_owner=...
```

Never print `raw_value` or raw bytes to broad monitoring systems, even for debugging. Use synthetic reproductions, restricted viewers, or controlled evidence refs.

### 21.5. Prevent Unicode "Text Bombs" and Unbounded Transforms

When accepting free-form input, bound **bytes per source record, code points, normalized output size, regex complexity, memory/CPU budgets, and repeated combining sequences** per contract. Some transforms expand code-point counts and consume excessive memory. On budget breach, emit **`TOO_LARGE/UNASSESSED/ERROR`** with evidence rather than truncating mid-surrogate/grapheme and using the fragment as an official key.

## 22. Performance and Scale: Normalize Row-by-Row While Preserving Scope

### 22.1. Common Cost Drivers

For \(N\) records of lengths \(L_i\), canonicalizing each string typically scales with total **code units/code points and transformations** processed. In practice, also measure:

- Byte decoding, validation, and normalization allocations.
- String copies, hashing/indexing, object overhead, and GC pressure.
- Multiple feature versions (NFC/NFKC/case variants) per raw value.
- Records heavy in combining marks, emoji, and long text.
- I/O reading object files, serialization, network shuffles, and sink writes.
- Skew when a single normalized key appears millions of times in uniqueness checks.

Never claim `Normalizer` runs in \(O(1)\) just because the Java API is one method call. CPU tuning helps little if pipelines are bottlenecked by I/O, network, or index write amplification.

### 22.2. Avoid Holding All Source Strings in RAM

The 20-row program uses `List<Row>`, `Map<Key,List<Integer>>`, and all-pairs for readability. At hundreds of millions of records, use:

```text
source streaming / bounded batch
  -> strict byte decode
  -> well-formedness + field policy
  -> normalized output/event with version
  -> partition by (tenant,field,profile,key)
  -> scalable exact group audit or index lookup
  -> bounded evidence samples + full restricted refs
  -> quality verdict and checkpoint
```

Computing compatibility-only collisions across a huge population via **\(O(N^2)\) all-pairs** is infeasible. Instead, **group by NFKC value**, count distinct NFC values per group, and evaluate collision candidates—still separating exact NFC from NFKC-only and bounding hot groups.

### 22.3. Indexes Depend on Profile Version

An index on `(tenant_id,canonical_value)` may hold NFC v1 data. Switching the source to NFKC can cause previously distinct keys to **collapse into one**, breaking unique indexes or introducing new duplicate groups. Never mutate indexes in place unchecked:

1. Measure changed keys, newly colliding groups, and affected records.
2. Assess impact on joins, survivorship, reporting, and ownership.
3. Build a new index/column for the **new `profile_version`**.
4. Dual-run old and new on a fixed snapshot.
5. Switch consumers only after tests and approvals pass.
6. Retain rollback/old versions for the policy retention window.

### 22.4. Bound Normalization Buffers

Retaining raw strings, NFD, NFC, NFKC, lowercase variants, and accent-folded forms for every row inflates memory quickly. Materialize **only actively used features** with explicit lifecycles/retention; for debugging, prefer short-lived secured evidence refs.

### 22.5. Avoid Ambiguous Regexes and Catastrophic Backtracking

Normalization does not replace sound validation pattern design. Complex regexes on long text cause latency spikes. Enforce **input size, regex semantics, and time/memory bounds**; for strict identifiers, a simple `[A-Z0-9-]+` allowlist suffices once business-approved.

## 23. Managing Locale and Unicode Versions Across Multiple JVMs

### 23.1. Never Rely on the Default Locale

Worker JVMs across regions or containers can have differing default locales. The same source `I` lowercases differently under `toLowerCase()` without a Locale. A stable search rule pins:

```text
Locale.ROOT (if language-neutral) or BCP47 tag
case transform semantics
normalization before/after case conversion
JDK vendor and build
Unicode/CLDR data source version when authoritative
profile/rule version
```

Even environments on the same Java major version can update Unicode tables across JDK patch releases. Never assume every Unicode edge case stays invariant across runtime upgrades.

### 23.2. Golden Corpora Must Cover Challenging Locales

A minimal test suite should include:

| Group | Example | Must Preserve |
| --- | --- | --- |
| Vietnamese | `Nguyễn` composed/decomposed | NFC canonical equivalence |
| Vietnamese Đ | `Đỗ` vs. `Do` | No false merge |
| Turkish | `I,İ,i,ı` | Locale-specific casing |
| German | `Straße` vs. `STRASSE` | Never assume lowercase equals full casefold |
| Greek | Sigma variants with contextual casing | Verify spec/runtime, avoid hand-rolled rules |
| East Asian | Fullwidth vs. ASCII | Measure NFKC-only collisions |
| Emoji | ZWJ, skin tones, variation selectors | Never strip format chars globally |
| Unicode spaces | NBSP, NNBSP, `U+3000`, ZWSP | Classify spaces vs. format controls properly |
| Bad encoding | Truncated UTF-8, lone surrogates | Reject/report instead of silent replacement |

**Never test ASCII English alone:** a pipeline can score nearly 100% PASS on ASCII while breaking on Vietnamese or international names.

### 23.3. A Profile Right for Search Is Not Right for Auth

A Turkish UI search may want locale-specific casing. Global usernames need a **different identifier security policy**. If both layers share `search_key` for user authorization, a locale change alters access control. **Identity/authentication keys demand stricter policies than search features**, backed by security review.

### 23.4. Avoid Process-Wide Default-Locale Mutation

```java
// Risky in server applications: affects other code.
Locale.setDefault(
    Locale.forLanguageTag("tr-TR")
);
```

Never mutate global JVM state just to handle one Turkish field. Pass explicit locales into transform functions so one tenant's request never alters JVM-wide behavior.

## 24. Changing Normalization Policies: Measure Collisions Before Rollout

### 24.1. Migrating from NFC v1 to NFKC v2 Can Be a Schema Migration

Changing:

```text
old: NFC + strict ID validation
new: NFKC + selected whitespace collapse
```

can make `KH-001` collide with `ＫＨ－００１` or `A NBSP B` collide with `A SPACE B`. If that key is a unique business identifier, consequences include:

- Unique constraint violations during backfill.
- Wrongly merged entities.
- Previously invalid rows silently "fixed" without source approval.
- Divergent search/join results between old and new caches/indexes.
- Historical reports shifting distinct key counts.

Never dismiss a profile change as "just code formatting"; it **changes the definition of equivalence**.

### 24.2. Pre-Migration Checklist

1. Business owner approves **which field scopes** permit compatibility folding.
2. Pin source snapshot, encoding, old/new profiles, and Java runtime build.
3. Dry-run both policies, saving `old_nfc` and `new_nfkc` under access controls.
4. Measure **same-key, changed-key, newly-colliding, now-invalid, now-valid, and inconclusive** counts per tenant/field.
5. Verify newly colliding pairs using authoritative identifiers and source context.
6. Classify impacts: search-only, uniqueness constraints, entity matching, auth keys, reporting.
7. Prepare schema/index migrations, dual read/write, and cutover milestones.
8. Design idempotent replays/reconciliation, downstream invalidation, and rollbacks.
9. Record approvals, versions, effective times, and post-rollout drift alerts.

### 24.3. Never "Fix" Raw Sources During Backfill

Migration jobs may generate `canonical_v2` in a new dataset without overwriting raw source strings and erasing evidence. If producers must fix original data, corrections need a **new source event/version and justification**, not merely a normalizer disagreement.

### 24.4. When Changing Locales

Switching `Locale.ROOT` to `Locale.forLanguageTag("tr-TR")` on search keys merges `I` and `ı`. That can make sense for Turkish search, yet be dangerous for **global order IDs** or auth usernames. Test whether **authorized profiles** permit the swap in that slot, and never apply a new locale to unrelated tenants.

## 25. Monitoring Normalization Drift

### 25.1. Metrics Must Specify Grain and Scope

| Metric | Grain / Unit | Meaning |
| --- | --- | --- |
| `unicode_raw_rows_n` | Source records/fields | Raw denominator per manifest |
| `unicode_decode_failures_n` | Raw byte records | UTF-8 / encoding failures |
| `unicode_utf16_malformed_n` | Java String fields | Lone surrogates and malformed UTF-16 |
| `unicode_field_invalid_n` | Field / validation rule | Codes failing whitelist / format |
| `unicode_nfc_changed_n` | Fields | Input differs from NFC output |
| `unicode_nfc_equivalent_group_n` | Canonical values per field | Multiple raw forms sharing NFC |
| `unicode_nfkc_only_collision_pair_n` | Candidate pairs in frame | Extra collisions introduced by compatibility |
| `unicode_invisible_review_n` | Fields | Characters flagged for policy review |
| `unicode_norm_output_growth_ratio` | Input/output bytes or code points | Expansion / memory budget |
| `unicode_profile_mismatch_n` | Evaluated comparisons | Systems running mismatched profile versions |
| `unicode_unknown_locale_n` | Records | Missing/unsupported locale |
| `unicode_rule_coverage_pct` | Expected fields/rules | Actual validation coverage |
| `unicode_evaluation_latency_p95` | Runs/partitions | Tail latency |
| `unicode_hot_collision_group_max` | Values/group | Skew during indexing / duplicate audits |
| `unicode_monitor_freshness_seconds` | Collector heartbeat | Whether the monitor is alive |

**Never** use raw strings, customer names, phones, or emails as metric labels. **Row-level** findings belong behind restricted evidence refs; tenant/locale aggregates may also need small-cell privacy suppression.

### 25.2. Denominators in the Fixture

```text
20 captured
19 well-formed UTF-16
 1 malformed UTF-16
 1 invalid strict ORDER_ID format (well-formed text)
 2 review-invisible (well-formed text)
 2 NFC collision groups, 4 rows affected
 3 NFKC-only candidate pairs
```

`invalid order ID` and `review invisible` lie within the 19 well-formed strings; never sum `19+1+2+2` into total raw rows. `2 NFC groups` and `3 NFKC-only pairs` have **different grains** and must never share a denominator as a "customer duplicate rate."

### 25.3. Key Signals Requiring Alerts

- Sudden spike in `INVALID_ENCODING` after an exporter update.
- Rise in `NFKC-only collisions` on `ORDER_ID` after rolling out normalization v2.
- `Locale.ROOT`/`tr-TR` output drift between two workers running the same `profile_version`.
- Spike in `U+200B` or `U+FEFF` inside identifiers after a new integration.
- Sudden Unicode normalization expansion causing queue backlogs or memory pressure.
- Records flipping from INVALID to VALID via compatibility folding **without business approval**.
- Zero error counts while the collector is **stale** or ingestion source files are incomplete.

### 25.4. Never Promote Approximate Counts to Release-Grade Gates

At large scale, sampling or sketches can **estimate** distinct canonical keys and spot hotspots. Still, critical uniqueness gates on order IDs require **exact checks or `UNASSESSED`** when data is incomplete; an approximate count near raw count does not prove zero collisions. `NFKC` grouping is only a **candidate set for review**.

## 26. Runbook for Investigating Unicode Defects in Pipelines

### 26.1. When Two Records Look Identical Yet Joins Fail

1. Pin tenant/field/source record versions and query snapshots.
2. Compare code points and UTF-8 bytes using an authorized debug tool without logging raw PII.
3. Verify both sides share encoding, NFC/NFKC, case/locale, and whitespace profiles.
4. Classify as **canonical equivalent**, **compatibility-only**, **confusable**, or **truly different values**.
5. If legitimately canonical-equivalent, emit a finding/proposed canonical key with version.
6. For business identities, verify the **authoritative ID** before merging or publishing.
7. Reconcile expected vs. actual keys and report downstream impact.

### 26.2. When Duplicate Keys Spike After Migration

```text
Incident: NORMALIZATION_NEW_COLLISIONS
Old policy: NFC v1
New policy: NFKC v2
Affected: by tenant/field/profile
Input: pinned source snapshot + runtime build
Evidence: old/new keys, raw variants refs
Unknown: whether pairs are same business entity
Decision: withhold sensitive identifier merges
Owner: data product steward + DQ rule owner
```

Actions must separate **technical equivalence** from **source-authority corrections**. If NFKC collapses two distinct IDs into one, never drop the second record just to satisfy a unique constraint; retain conflict evidence and seek approval.

### 26.3. When Codes Contain `U+200B` or BOM

1. Locate the code point: start of field, mid-field, or start of file stream.
2. Inspect encoding/producer/parser: was `U+FEFF` a BOM mistakenly ingested as content?
3. Enforce field-specific allowed repertoires: strict `ORDER_ID` may FAIL; free text may only REVIEW.
4. Never strip all invisible characters dataset-wide without assessing ZWJ/ZWNJ/variation selectors.
5. Fix the root cause at producer/parser and add to the regression corpus.

### 26.4. When Default Locale Causes Divergent Keys Across Environments

1. Pin JVM vendor/build, default locale, explicit locale flags, and input string code points.
2. Reproduce using `I/İ/i/ı` and affected corpus entries.
3. Separate **search semantics** from **business key semantics**.
4. Switch APIs to explicit locales per approved profile rather than JVM-wide `Locale.setDefault`.
5. Recompute affected keys, indexes, join outcomes, and alerts under a rollout version.
6. Never rewrite history without a publication/restatement policy.

### 26.5. When Invalid UTF-8 Was Replaced with `U+FFFD`

If an earlier library decoded in replacement mode:

- Never assume `U+FFFD` was literally entered by the user.
- Recover raw bytes / source object versions if still within retention.
- Audit decoder modes and producer encoding declarations.
- Reprocess under strict `REPORT`, logging errors with byte-offset evidence.
- Quantify affected reports/keys; request producer corrections where needed.

If raw bytes **are gone**, report **`CANNOT_RECONSTRUCT_SOURCE`** rather than claiming full reproducibility.

### 26.6. When Canonicalizers Slow Down or Run Out of Memory

Check raw byte/field size distributions, source batch completeness, regex complexity, Unicode expansion ratios, allocations, heap/GC, hot normalized keys, caches, and sink I/O. Enforce reasonable input limits per field contract, stream/partition workloads, use bounded evidence, and keep retries idempotent. **Never slice halfway through a surrogate pair or truncate identity keys** just to hit latency targets.

## 27. `Locale`, `Collator`, and Three Distinct Comparison Types

### 27.1. Byte Equality, Canonical Unicode, or Natural Language Comparison?

| Comparison | Use For | Semantics |
| --- | --- | --- |
| `String.equals` on raw | Byte/text evidence post-decode; exact code-unit match | Does not merge composed/decomposed |
| `String.equals` on NFC | Canonical-equivalent representations within same profile | Does not ignore case or compatibility |
| `String.equals` on NFKC | Compatibility-equivalent features | Can fold semantically distinct symbols |
| `toLowerCase(Locale.ROOT)` then compare | Some case-insensitive technical search keys | Not full Unicode case folding |
| `Collator.compare` per Locale | Linguistic text sorting/comparison | May differ from exact identifier equality |
| Authoritative business ID | Real customer/order identity | Requires source, scope, version, and business evidence |

Never replace an **exact primary key comparator** with an approximate collation merely because users find it "natural." Conversely, sorting customer display names for users often requires **`Collator`** rather than raw UTF-16 code-unit ordering.

### 27.2. Java `Collator` Supports Linguistic Text Comparison

```java
import java.text.Collator;
import java.util.Locale;

Locale vietnamese=Locale.forLanguageTag("vi-VN");
Collator col=Collator.getInstance(vietnamese);

col.setStrength(Collator.SECONDARY);
col.setDecomposition(
    Collator.CANONICAL_DECOMPOSITION
);

int order=col.compare("Nguyễn","Nguyen");
// The ordering depends on the collator's rules/data.
// Do not treat compare()==0 as verified same person.
```

`PRIMARY/SECONDARY/TERTIARY` strengths control comparison sensitivity under collation rules; exact equivalence depends on Locale and implementation. **Never claim concrete `compare` outcomes for a language without running a golden corpus on your actual JDK.** Java `Collator` never replaces identity sources of truth.

### 27.3. Choosing the Right Comparator for Each Purpose

Examples:

```text
Security username:
  exact allowed-character profile + identity authority

Order ID:
  strict format + approved normalization + exact key

Customer display list:
  locale-aware collation for sorting

Customer search:
  one or more versioned case/compatibility features

Entity matching:
  candidates + independent verification, not name-only merge
```

An app can run **multiple comparators over the same raw value**, which does not grant all of them authority to define uniqueness.

### 27.4. `Collation equality` and `Canonical equality` Are Two Boundaries

If a database uses an accent-insensitive collation on a unique index, two NFC-distinct texts may be treated as duplicates depending on configuration. Meanwhile Java `equals(nfc(a),nfc(b))` may see them as distinct. Build a **cross-language conformance suite** and an aligned canonical comparison contract; never swap SQL or Java comparators without migration tests.

## 28. Testing Strategy for `Normalizer` and `Locale`

### 28.1. Golden Corpora Must Have Independent Expected Outputs

A strong test suite covers:

1. **Normal/clean** values, not solely defective data.
2. Canonical-equivalent pairs like composed/decomposed Café and Nguyễn.
3. Compatibility collisions like fullwidth, NBSP, and circled numbers.
4. Hard negatives: `Đỗ`/`Do`, distinct IDs, shared names.
5. Locale-sensitive cases: Turkish I, German `ß`, and other scripts.
6. Zero-width chars, BOM, ZWJ, variation selectors, combining marks.
7. Malformed UTF-8 and UTF-16, NULL, empty/blank strings.
8. Very long strings, repeated combining marks, normalization expansions.
9. Cross-tenant, cross-field, cross-version, and cross-snapshot group boundaries.
10. Ingestion replays, index rebuilds, JDK upgrades, and profile migrations.

**Never generate expected outputs by running the algorithm under test and saving its output as an oracle**, because normalizer bugs get baked into expectations. Rely on **Unicode specifications, independently reviewed examples, source contracts, and approved business labels**.

### 28.2. Property-Based Invariants

```text
For well-formed x:
  NFC(NFC(x)) == NFC(x)
  NFKC(NFKC(x)) == NFKC(x)

For malformed UTF-16 x:
  no release-grade canonical key

For strict ORDER_ID:
  canonical conforms to whitelist
  invalid fullwidth remains finding, not silent fix

For arbitrary field partitions:
  no cross-field or cross-tenant collision grouping

For versioned policy:
  same input + same runtime/profile/snapshot
  -> same canonical result and reason code

For security:
  no automatic entity merge from name/search key
```

**Idempotence does not mean losslessness.** `NFKC(NFKC(x))=NFKC(x)` holds even though `①` became `1` and the original symbol cannot be recovered from normalized output.

### 28.3. Metamorphic Tests Must Not Simulate False Equivalences

For example, **adding a valid combining mark** alters output in known ways; tests verify **code points and forms**. Reordering source rows must not change collision group membership within the same snapshot/profile. Yet **changing `field_kind`** from `SEARCH_TOKEN` to `ORDER_ID` **is allowed to change validation outcomes**; tests must not force differing fields under one rule.

### 28.4. Test Strict Decoders and Normalizers Separately

A pipeline testing only decoded `String`s cannot prove the producer **did not send malformed bytes**, since decoding may have replaced them. Test decoders on corrupt byte sequences, checking exceptions, failed states, and retention refs; then test normalizers on **well-formed strings**.

### 28.5. Performance Benchmarks Must Preserve Correctness Coverage

Compare v1 vs. v2 on **identical source snapshots and expected frames**:

```text
equal captured input rows and byte lengths
equal strict-decoder coverage
same or explained validation findings
changed canonical keys counted and versioned
new collisions reviewed
field-specific positive/negative golden cases
throughput/CPU/memory/GC/latency measurements
JDK/runtime/locale/index version metadata
```

A 30% faster implementation that **drops 5% of invalid records** is an unacceptable optimization. A normalizer reporting fewer collisions due to wrong Locale/encoding is likewise worse if business equivalence shifted.

## 29. 90-Case Test Matrix for Unicode, `Normalizer`, and `Locale`

Each case should record **`field_kind`, input encoding, source record/version, normalizer form, locale/profile version, expected status, expected code points, and observed result**. Business-meaningful cases also require owner/reviewer sign-off beyond string assertions.

| ID | Test Scenario | Expected Result |
| --- | --- | --- |
| T01 | Precomposed `Café` vs. `Cafe\u0301` | Raw `equals=false`, NFC equality `true` |
| T02 | Precomposed `Nguyễn` vs. `Nguye\u0302\u0303n` | NFC canonical equivalent |
| T03 | `Nguyễn Văn An` vs. `Nguyen Van An` | Different NFC, no auto identity merge |
| T04 | `Đỗ` vs. `Do` | NFD + mark removal does not default `Đ→D` |
| T05 | `NFC(NFC(x))` on well-formed string | Idempotent |
| T06 | `NFKC(NFKC(x))` on well-formed string | Idempotent, yet may lose distinctions |
| T07 | `NFD` of `é` | Decomposed base `e` + combining acute |
| T08 | `NFD` followed by global `\p{M}` removal | Test flags diacritic loss / semantic risk |
| T09 | `NFKC` on fullwidth `ＫＨ－００１` | NFKC → `KH-001`, NFC stays distinct |
| T10 | Strict `ORDER_ID` with fullwidth | `INVALID_ID_FORMAT`, no silent fix |
| T11 | `①` vs. `1` | NFC differs, NFKC matches |
| T12 | NBSP `A\u00A0B` vs. SPACE `A B` | NFC differs, NFKC matches |
| T13 | Counting NFKC-only collisions using fullwidth only | Test misses NBSP collision ⇒ FAIL |
| T14 | Unicode composition of multiple combining marks in `ễ` | Proper canonical ordering/composition |
| T15 | Supplementary code point `😀` | `String.length=2`, code points `1` |
| T16 | Emoji `👩🏽‍💻` | UTF-16 length `7`, code points `4`, no naive split |
| T17 | ZWJ in emoji | Do not strip FORMAT chars globally |
| T18 | ZWNJ in joining scripts | Preserve/review per domain |
| T19 | Variation selector `U+FE0F` | Do not strip blindly; can affect rendering |
| T20 | `U+200B` in `a\u200Bb` | NFC does not equate to `ab` |
| T21 | `Character.isWhitespace(U+00A0)` | `false` |
| T22 | `Character.isSpaceChar(U+00A0)` | `true` |
| T23 | `strip()` on `"\u00A0A\u00A0"` | Does not strip NBSP per test |
| T24 | `trim()` on `" A "` | Strips outer ASCII spaces |
| T25 | Explicit SPACE/TAB/Zs collapse on `A\u00A0B` | Becomes `A B` if profile permits |
| T26 | Selected-space collapse on `a\u200Bb` | Does not become `ab` |
| T27 | Newline inside free text | Not collapsed if profile covers horizontal space only |
| T28 | Tab inside strict ID | `INVALID_FIELD_FORMAT` |
| T29 | Leading/trailing Unicode space in person name | Transform only when field contract permits |
| T30 | `U+FEFF` at start of UTF-8 stream | Parser handles per encoding contract |
| T31 | `U+FEFF` inside content | Do not strip dataset-wide blindly |
| T32 | UTF-8 bytes `C3 28` | `REPORT` decoder throws `CharacterCodingException` |
| T33 | Truncated multibyte UTF-8 sequence | `INVALID_ENCODING` |
| T34 | Replacement-mode decoder hiding corrupt bytes | Test classifies loss/unknown, never exact PASS |
| T35 | Unpaired high surrogate `U+D800` | `INVALID_TEXT_REPRESENTATION` |
| T36 | Unpaired low surrogate | `INVALID_TEXT_REPRESENTATION` |
| T37 | High surrogate followed by low surrogate | Well-formed pair |
| T38 | High surrogate followed by high surrogate | Invalid first code unit |
| T39 | Strict `REPORT` UTF-8 encode of unpaired surrogate | `CharacterCodingException` |
| T40 | `String.codePoints()` without prior validation | Test requires well-formedness guard |
| T41 | Using `String.length()` as grapheme count | Misinterpretation caught |
| T42 | Grapheme segmentation of ZWJ emoji | Verify with Unicode/JDK corpus, never `charAt` |
| T43 | `Normalizer.normalize(null,...)` | Input validation / null state, never PASS |
| T44 | Empty string in mandatory ID | `INVALID`/`INCOMPLETE` per contract |
| T45 | `I` lowercased with `Locale.ROOT` | `i` |
| T46 | `I` lowercased with `tr-TR` | `ı` |
| T47 | `İ` lowercased with `Locale.ROOT` | `i + combining dot U+0307` |
| T48 | `İ` lowercased with `tr-TR` | `i` |
| T49 | `I` and `ı` lowercased with `tr-TR` | Same search key per policy |
| T50 | `I` and `ı` lowercased with `ROOT` | Distinct search keys |
| T51 | Two JVMs with differing default locales | Detect output/profile drift, not same policy |
| T52 | `toLowerCase()` without Locale on persisted IDs | Regression FAIL; require explicit policy |
| T53 | `equalsIgnoreCase` used for verified identity | Rejected; differs from collation/authority |
| T54 | `Straße` vs. `STRASSE` | ROOT lowercase is not full case folding |
| T55 | Vietnamese `Collator` sorting names | Linguistic sort order, never person ID |
| T56 | `Collator` PRIMARY equating distinct texts | Never auto-merge business identities |
| T57 | Latin/other-script confusable lookalike | NFC/NFKC insufficient against spoofing |
| T58 | Bidi controls in sensitive usernames | Security profile/review, never assume safe |
| T59 | Strict format regex `[A-Z0-9-]+` | `KH-001` VALID, fullwidth INVALID |
| T60 | Lowercasing all email local-parts | Test blocks rule lacking provider/domain authority |
| T61 | Stripping dots/`+` tags across all email providers | Test blocks false identity equivalence |
| T62 | Converting leading `0→+84` on phones without region | Test blocks contextless conversion |
| T63 | Running NFC then lowercase without re-normalizing | Regression for post-casing combining marks |
| T64 | Swapping NFC for NFKC without bumping version | Policy drift/error |
| T65 | Mixing `tr-TR` and `ROOT` outputs in one key state | Detect inconsistency / version mismatch |
| T66 | Fixture raw strings = 20 | Captured count = 20 |
| T67 | Fixture well-formed UTF-16 | 19 rows |
| T68 | Fixture malformed UTF-16 | 1 row (19) |
| T69 | Fixture invalid strict `ORDER_ID` | 1 row (7), despite valid UTF-16 |
| T70 | Fixture `REVIEW_INVISIBLE` | 2 rows (12, 20) |
| T71 | Fixture NFC collision groups | 2 groups: (1,2), (8,9) |
| T72 | Fixture NFKC-only pairs | 3: (6,7), (10,11), (17,18) |
| T73 | NFC extra row share 2/19 | ≈10.53%, never called duplicate-customer rate |
| T74 | `PERSON_NAME` and `ORDER_ID` share text | Never group across field kinds |
| T75 | TENANT-A and TENANT-B share canonical key | Never merge uniqueness across tenants |
| T76 | Two differing profile versions share text | Never group blindly across versions |
| T77 | Invalid ID retains canonical text for profiling | Never admit as approved business key |
| T78 | Unpaired surrogate row has canonical value | Test FAIL; must be NULL / no key |
| T79 | NFC reveals new collision yet actual count drops | Record finding, do not delete source |
| T80 | Source manifest 100 rows, processed 99 | Full-scope DQ PASS prohibited |
| T81 | Source decode failed before normalization | Error retained in raw population/denominator |
| T82 | Accent-insensitive SQL collation vs. Java `equals` | Cross-language conformance test required |
| T83 | Normalized key hashed without profile version | Reproducibility/integrity test FAIL |
| T84 | Assuming raw bytes SHA-256 equals canonical bytes | Invalid without byte contract |
| T85 | Metric label holds raw email/name/phone | Privacy control FAIL |
| T86 | NFKC compatibility key auto-merges two people | Business identity / false-merge test FAIL |
| T87 | Index rebuilt v2 while consumers still on v1 | Dual-run/cutover/consistency checks required |
| T88 | JDK update shifts test corpus output | Review Unicode data/runtime impact |
| T89 | Collector stale while dashboard shows zero invalid | `UNKNOWN`/`MONITOR_STALE`, not green |
| T90 | Faster query drops invalid source partitions | Reject optimization; correctness/coverage first |

### 29.1. Key Mutation Tests

**Mutation A — invalid source:** Replace raw row 19 with an unpaired low surrogate instead of a high surrogate. Result **remains `INVALID_TEXT_REPRESENTATION`**, no canonical value is emitted, and the error code stays accurate.

**Mutation B — new compatibility collision:** Add a fullwidth ID matching a valid ASCII ID. Under `NFC + strict ID`, fullwidth stays **invalid**; under `NFKC`, it creates a **newly colliding candidate** and must never silently overwrite the existing record.

**Mutation C — `tr-TR` locale leaks into identity keys:** Run source token `I` across two JVMs using `Locale.ROOT` and `tr-TR` while writing the same policy version. Tests must catch the **semantic mismatch** and fail/rollback the gate instead of blaming customers for key mismatches.

**Mutation D — split emoji:** Replace text-preserving transforms with stripping all `Character.FORMAT`. Tests must catch **loss of `U+200D`** in `👩🏽‍💻` and reject the rule if free text requires preservation.

### 29.2. Positive Controls

A validator returning `INVALID` for everything still "catches" most negative cases. Include positive controls such as **valid strict ID `KH-001`**, **composed/decomposed `Café` sharing NFC**, **accented names preserved**, **ZWJ emoji preserved**, and **NBSP text preserved in the base NFC profile**. Only when both positive and negative controls pass do you have proof the policy works.

## 30. Practice Exercises

### 30.1. Group A — Unicode and Normalization Forms

1. Distinguish **UTF-8 bytes**, **UTF-16 code units**, **code points**, and **grapheme clusters** using `Café` and `👩🏽‍💻`.
2. Why can `"Café".equals("Cafe\u0301")` return false while rendering identically? Show how to compare canonical equivalence properly.
3. Explain the four forms `NFC`/`NFD`/`NFKC`/`NFKD`, highlighting the difference between canonical and compatibility equivalence.
4. Compare NFC and NFKC on `KH-001` and `ＫＨ－００１`; if `ORDER_ID` allows ASCII only, how should it be handled?
5. Why shouldn't `①` and `1` automatically be treated as the same product code even if NFKC matches?
6. Explain why `NFD` does not mean "strip diacritics" and why `Đỗ` stays distinct from `Do` under naive accent removal.
7. For precomposed `Nguyễn Văn An` and `Nguye\u0302\u0303n Văn An`, what does NFC produce? Is it sufficient to merge two customer profiles?
8. Count **NFC collision groups** and **NFKC-only collision pairs** in the 20-row fixture, explaining why both are not summed as one duplicate type.

### 30.2. Group B — Locale, Whitespace, and Special Characters

9. How does lowercasing `I` differ between `Locale.ROOT` and `tr-TR`? Why is zero-arg `toLowerCase()` risky?
10. Explain lowercasing `İ` under `ROOT` vs. `tr-TR`; why must some profiles re-normalize after case conversion?
11. Can `equalsIgnoreCase` replace full Unicode case folding, locale-aware collation, or identity verification?
12. Do `"Straße"` and `"STRASSE"` converge after `toLowerCase(Locale.ROOT)`? What tool fits language-aware text comparison?
13. Why do both `String.strip()` and `String.trim()` fail to remove outer NBSP in `"\u00A0A\u00A0"`?
14. For `A\u00A0B` and `A B`, what equalities result from NFC, NFKC, and explicit selected-space collapsing? Should it apply globally to free text?
15. Why don't `a\u200Bb` and `ab` equate under NFC alone? Should all Unicode `FORMAT` characters be stripped?
16. Explain ZWJ, variation selectors, and `👩🏽‍💻`. Why is `String.length()` insufficient for UI length limits?

### 30.3. Group C — Java Code and Strict Decoding

17. Write a Java method checking whether a `String` is well-formed UTF-16, including unpaired low surrogates.
18. Write `normalizeNfcStrict(String)` rejecting `null` and malformed UTF-16 rather than emitting a fake key.
19. Write `searchKey(String,Locale)` performing `NFC → lowercase(locale) → NFC`; give a case where it must not serve as a business ID.
20. Write a check for `ORDER_ID` permitting only `[A-Z0-9-]+` after NFC, keeping fullwidth inputs flagged invalid.
21. Write a method counting code points in a well-formed string and state `length()` vs. code-point count for `"😀"`.
22. Use `Character.getType` to select only Unicode `SPACE_SEPARATOR` plus explicit ASCII SPACE/TAB for optional whitespace collapsing without stripping `U+200B`/ZWJ. State conditions for use.
23. Write a strict UTF-8 Java decoder using `CodingErrorAction.REPORT`; what should the DQ outcome be for bytes `C3 28`?
24. Someone calls `new String(bytes, UTF_8)` then NFC, yielding `U+FFFD`. Why can't you claim the encoding error was fixed? What evidence must be preserved?

### 30.4. Group D — SQL, Collisions, and Policy Governance

25. Why aren't two rows sharing `PERSON_NAME.nfc_value` guaranteed to be the same person? Separate collision groups from authoritative entity IDs.
26. Design an SQL `GROUP BY` query counting collisions by `tenant,field_kind,profile_version,canonical_nfc` while excluding NULL canonical values.
27. A table holds `INVALID_ENCODING` rows with `canonical_nfc=NULL`. Why must they not form a "duplicate NULL key group"?
28. If the database collation is accent-insensitive while Java uses `String.equals(nfc(...))`, what risks arise in unique indexes and reconciliation?
29. Compute captured, well-formed, malformed, strict-ID-invalid, review-invisible, and NFC extra-row share in the fixture.
30. A team wants to upgrade NFC v1 to NFKC v2. List the three new collision types in the fixture and required pre-rollout steps.
31. If the search index uses `Locale.ROOT` while a batch job defaults to `tr-TR`, how do you detect and fix the policy drift?
32. When a Unicode/JDK upgrade alters some normalized outputs, what must be stored to compare history and rebuild indexes safely?

### 30.5. Group E — Monitoring, Security, and Synthesis Scenarios

33. Why can't SHA-256 of raw UTF-8 bytes prove canonical-equivalent strings share a hash or business identity?
34. State the differences among **`Normalizer`**, **`Collator`**, **confusable detection**, and **authoritative identity matching**.
35. A user registers a mixed-script/homoglyph lookalike of `admin`. Are NFC/NFKC enough to protect logins? What else is required?
36. A text field contains `U+200D` inside an emoji; a new cleaning rule strips `FORMAT` characters. Specify a regression test and the impact.
37. If the source expected 10,000 records yet Java normalized only 9,900 with zero collisions, may we declare full-scope exact uniqueness PASS?
38. A metric shows `unicode_decode_failures_n=0` on a day the collector stopped sending data. What is the right dashboard status, and which signals expose it?
39. When a migration lowers distinct canonical keys, why can't that be assumed a quality improvement? Propose required evidence/reports.
40. Draft a **Unicode/Locale audit report for the fixture** covering source scope, profile/runtime/encoding, invalid/review counts, NFC/NFKC collisions, business decisions, unmeasured performance, owners, and next steps.

## 31. Guided Solutions

### 31.1. Group A — Questions 1–8

1. **UTF-8 bytes** are encoded stream data; **UTF-16 code units** are Java `char` units; **code points** are Unicode scalar values; **grapheme clusters** are user-perceived glyphs. Precomposed `Café` has 4 code points while `Cafe\u0301` has 5; emoji `👩🏽‍💻` has **7 UTF-16 units, 4 code points**, and typically renders as one cluster depending on the renderer. Never use `String.length()` for every notion of "character."
2. The strings differ in code units (`é=U+00E9` vs. `e=U+0065 + U+0301`). Compare `Normalizer.normalize(a,NFC).equals(Normalizer.normalize(b,NFC))` when the contract allows **canonical equivalence**; never conclude identical business entity from spelling alone.
3. `NFC` = canonical decomposition/composition; `NFD` = canonical decomposition; `NFKC` = compatibility decomposition/composition; `NFKD` = compatibility decomposition. **`NFKC`/`NFKD`** fold fullwidth, circled numbers, and compatibility variants, potentially erasing distinctions that NFC/NFD preserve.
4. NFC of fullwidth `ＫＨ－００１` stays distinct from ASCII `KH-001`; NFKC turns it into `KH-001`. Under an `[A-Z0-9-]+` whitelist, flag fullwidth as **`INVALID_ID_FORMAT`** and route via approved producer/source correction rather than auto-merging.
5. `①` can represent a numbered bullet or symbol while `1` is a digit. NFKC folding **does not prove the domain treats them as identical SKUs/IDs**; audit compatibility collisions before migration.
6. `NFD` only **separates base letters and combining marks**, never deleting them. Regex mark removal is **lossy**, and `Đ` does not decompose to `D` canonically. `Đỗ` and `Do` can be different people, so never auto-merge on folded names.
7. Both `Nguyễn Văn An` forms are NFC-equivalent; **insufficient** to prove both profiles belong to the same person. Require verified source IDs, corroborating attributes, matching policies, and risk-based review. Names are **features**, not authoritative person keys.
8. NFC yields **two groups**: (1,2) in `PERSON_NAME` and (8,9) in `LABEL`. NFKC-only yields **three new pairs**: (6,7) fullwidth ID, (10,11) NBSP/SPACE, and (17,18) circled digit. Pairs already equivalent under NFC are not recounted as **new NFKC collisions**, and collision pairs do not mean duplicate entities.

### 31.2. Group B — Questions 9–16

9. `I.toLowerCase(Locale.ROOT)` → `i`; under `tr-TR` → `ı` (dotless i). Without a Locale argument, `toLowerCase()` relies on the **JVM default locale**, risking drift across workers for persisted keys.
10. `İ.toLowerCase(ROOT)` → `i + U+0307`; `İ.toLowerCase(tr-TR)` → `i`. Case conversion can emit combining marks, so `NFC → lowercase(locale) → NFC` keeps output normalized consistently; do not equate lowercasing with full Unicode case folding.
11. **No.** `equalsIgnoreCase` is neither full Unicode case folding / locale-aware collation nor identity authority, nor does it normalize composed/decomposed text. Use purpose-appropriate comparators and separate business evidence.
12. `"Straße".toLowerCase(ROOT)` retains `ß`, whereas `"STRASSE"` becomes `strasse`; they do not equate. For linguistic sorting/search, use **locale-configured `Collator`** or versioned, tested casefold/collation tools—**never to confirm same person**.
13. `trim()` strips code units up to `U+0020`; `strip()` checks `Character.isWhitespace`, where `U+00A0` is `SPACE_SEPARATOR` yet `isWhitespace=false`. Define explicit policies for Unicode spaces rather than relying on either API blindly.
14. NFC keeps `A\u00A0B` distinct from `A B`. NFKC converts NBSP to SPACE; optional selected-space collapsing also yields `A B`. **Do not apply by default to free text** because NBSP controls line wrapping; follow field contracts.
15. `U+200B` is a zero-width format character untouched by NFC, so `a\u200Bb` stays distinct from `ab`. Never strip all `FORMAT` chars globally since **ZWJ/ZWNJ, bidi marks, and controls** may be essential for rendering; review or allowlist per field.
16. ZWJ joins emoji components into one glyph; variation selectors alter text vs. emoji rendering. `👩🏽‍💻` has four code points across seven UTF-16 units, typically rendering as one emoji. UI limits need grapheme policies/segmentation and tests, not `length()` alone.

### 31.3. Group C — Questions 17–24

17. Java surrogate-pair check:

```java
static boolean wellFormedUtf16(String s) {
    if (s==null) return false;
    for (int i=0;i<s.length();i++) {
        char c=s.charAt(i);
        if (Character.isHighSurrogate(c)) {
            if (i+1>=s.length()
                || !Character.isLowSurrogate(
                    s.charAt(i+1)
                )) return false;
            i++;
        } else if (Character.isLowSurrogate(c)) {
            return false;
        }
    }
    return true;
}
```

Never ignore lone low surrogates or pair a high surrogate with non-low-surrogates; flag `INVALID_TEXT_REPRESENTATION`.

18. Strict NFC in Java:

```java
static String normalizeNfcStrict(String s) {
    if (!wellFormedUtf16(s)) {
        throw new IllegalArgumentException(
            "INVALID_TEXT_REPRESENTATION"
        );
    }
    return java.text.Normalizer.normalize(
        s,java.text.Normalizer.Form.NFC
    );
}
```

This snippet depends on `wellFormedUtf16` from answer 17. Production systems should return a **structured result** with reason code and source ref rather than relying solely on exception messages, and never log raw PII.

19. Java:

```java
static String searchKey(
    String s,java.util.Locale locale
) {
    String nfc=normalizeNfcStrict(s);
    if (locale==null) {
        throw new IllegalArgumentException(
            "LOCALE_REQUIRED"
        );
    }
    return normalizeNfcStrict(
        nfc.toLowerCase(locale)
    );
}
```

Use only for policy-governed search profiles; **never** use name-search keys or locale-lowercased usernames as authoritative customer identities.

20. Strict order ID in Java:

```java
static boolean validOrderId(String raw) {
    if (!wellFormedUtf16(raw)) return false;
    String canonical=normalizeNfcStrict(raw);
    return canonical.matches("[A-Z0-9-]+");
}
```

`validOrderId("KH-001")` is true; `validOrderId("ＫＨ－００１")` is false. To separate encoding vs. format errors, return an enum state rather than a boolean; never NFKC inputs just to make invalid fullwidth IDs pass.

21. Java:

```java
static int countCodePoints(String s) {
    if (!wellFormedUtf16(s)) {
        throw new IllegalArgumentException(
            "INVALID_TEXT_REPRESENTATION"
        );
    }
    return s.codePointCount(0,s.length());
}
```

`"😀".length() == 2`, `countCodePoints("😀") == 1`. This is still **not the grapheme cluster count** for arbitrary Unicode text.

22. Use `Character.getType(cp)==Character.SPACE_SEPARATOR` combined with explicit ASCII SPACE/TAB per profile, iterating `codePoints()` and collapsing cleanly; **do not** treat `U+200B` or `U+200D` as `Zs`. Apply only when field contracts allow layout flattening; preserve raw for free text and format-sensitive inputs.

```java
static boolean selectedSpace(int cp) {
    return cp==' ' || cp=='\t'
        || Character.getType(cp)
            ==Character.SPACE_SEPARATOR;
}
```

23. Strict decoder:

```java
static String strictUtf8(byte[] bytes)
    throws java.nio.charset.CharacterCodingException {

    return java.nio.charset.StandardCharsets.UTF_8
        .newDecoder()
        .onMalformedInput(
            java.nio.charset.CodingErrorAction.REPORT
        )
        .onUnmappableCharacter(
            java.nio.charset.CodingErrorAction.REPORT
        )
        .decode(
            java.nio.ByteBuffer.wrap(bytes)
        ).toString();
}
```

Bytes `C3 28` must raise **`INVALID_ENCODING`** (via `CharacterCodingException`), emit no canonical ID, and securely preserve raw byte refs and source-offset evidence.

24. Replacement decoding already turned invalid bytes into `U+FFFD` prior to normalization; NFC cannot recover original input bytes. Preserve **source object/version, raw bytes or restricted locator, encoding metadata, decoder mode, byte offsets, and error code**, alongside producer correction policies. If raw bytes are lost, mark **`CANNOT_RECONSTRUCT_SOURCE`** rather than claiming byte verification.

### 31.4. Group D — Questions 25–32

25. Two rows sharing `PERSON_NAME.nfc_value` only show **Unicode-equivalent name spelling**, whereas two people can share a name. Authoritative entity IDs come from trusted sources and identity verification, never name/search keys alone. Canonical collisions are **candidate evidence**, not merge approvals.

26. Scoped SQL:

```sql
SELECT
    normalization_run_id,
    tenant_id,field_kind,profile_version,
    canonical_nfc,
    COUNT(*) AS row_n,
    COUNT(*)-1 AS extra_rows
FROM dq_unicode_normalization_audit
WHERE canonical_nfc IS NOT NULL
GROUP BY
    normalization_run_id,
    tenant_id,field_kind,profile_version,
    canonical_nfc
HAVING COUNT(*)>1
ORDER BY tenant_id,field_kind;
```

**Note:** Verify collations/comparators if exact Java-byte semantics are needed. This SQL measures **canonical-value frequency**, not confirmed duplicate-person identity.

27. Here `NULL` means **no canonical value could be produced** due to invalid bytes/UTF-16, not a business key literally named NULL. Count **`INVALID_ENCODING`/`INVALID_TEXT_REPRESENTATION`** separately, reconcile against expected source records, and never group NULLs as a "duplicate identifier" or silently drop them from denominators.

28. Accent-insensitive collations can equate `Nguyễn` and `Nguyen` or other variants depending on rules, whereas Java `equals(NFC)` separates them. DB unique constraints may reject keys Java considers distinct, or SQL `GROUP BY` may disagree with Java analytics. Pin **collation/DB/JDK versions**, maintain a conformance corpus, enforce exact-canonical comparison policies, and run migration tests.

29. Fixture has **20 captured, 19 well-formed UTF-16, 1 malformed (row 19), 1 invalid strict `ORDER_ID` (row 7), 2 review-invisible (rows 12, 20)**. There are **2 NFC collision groups** spanning 4 rows, 2 extra rows (`group_size − 1`), giving a `2/19 ≈ 10.53%` share among well-formed fields—**not** a duplicated-customers rate.

30. NFKC-only collisions span three types: **fullwidth ID ↔ ASCII** (6/7), **NBSP ↔ SPACE** (10/11), and **circled digit ↔ plain digit** (17/18). Before rollout, require source snapshots, old/new dual-runs, field/tenant profile approvals, review of newly colliding IDs, exact join/index impact, data lineage, versioned indexes, staged consumer cutover, and a rollback/incident plan.

31. Collect input code points, outputs from both jobs, locale tags / default locales, JDK builds, and profile versions; reproduce with the **Turkish I golden corpus**. Switch to **explicit locales** per field policy (`ROOT` for language-neutral, `tr-TR` for specific profiles), **never JVM-wide `Locale.setDefault`**. Diff materialized keys/indexes and cut over only after approvals and regression pass.

32. Record raw bytes / source version / encoding, profile spec/version, `Normalizer` form, Locale tag, case conversion order, JDK vendor/build, Unicode data version **when authoritatively available**, evaluator build, golden corpus expectations, and index/consumer versions. Dual-run on a fixed snapshot, count changed keys/collisions, and rebuild versioned projections without silently overwriting history.

### 31.5. Group E — Questions 33–40

33. UTF-8 bytes of precomposed `Café` and `Cafe\u0301` differ before NFC, so SHA-256 over raw bytes usually **differs**; integrity hashes do not perform Unicode equivalence. Hashing canonical UTF-8 yields matching digests for identical canonical text, yet still **never proves two customers are the same entity**; you need source authority and collision/security semantics. Never use unsalted hashes to "anonymize" guessable names or emails.

34. **`Normalizer`** transforms *representation* under canonical/compatibility forms. **`Collator`** compares/sorts text under Locale rules; **confusable detection** assesses visually spoofing scripts/glyphs; **authoritative entity matching** confirms two records belong to the same business entity via trusted sources and approvals. They answer **four different questions** and never replace each other.

35. No. NFC/NFKC do not fully block mixed-script homoglyphs, bidi controls, or spoofing. Require **identifier character repertoires, script restrictions, confusable/security policies, validation/authorization, and anomaly reviews**; never use fuzzy search keys for login identities. Design carefully to accommodate legitimate international names.

36. Mutation: run `NFC`/preserving profile on `👩🏽‍💻` and assert code points retain `U+200D` with expected UTF-16/code-point counts. A new rule stripping `Character.FORMAT` drops ZWJ, **altering rendering and grapheme semantics**, failing the regression test whenever preservation is required. Never "fix" it by stripping all invisible code points.

37. No. 100 of 10,000 expected source rows were dropped; exact uniqueness on the remaining 9,900 **does not prove full-scope uniqueness**. Report **99% source capture/normalization coverage**, invalid/unassessed counts, and manifest reconciliation; critical gates must **`BLOCK`/`UNASSESSED`** per contract, never PASS.

38. `0 decode failures` when the collector received no data should show **`MONITOR_STALE`/`UNKNOWN`**, never "zero violations." Track collector heartbeats, expected events/partitions, source ingestion freshness, evaluation run status, last successful sample, and missing-telemetry alerts.

39. Fewer distinct canonical keys may simply mean the new NFKC/locale rule **collapsed two distinct IDs together**, not cleaner data. Reports must show old/new normalized keys, changed rows, **newly-colliding group counts**, producer identity refs, invalid→valid flips, affected indexes/joins, golden labels, review/approval, and consumer diffs.

40. Reference report:

```text
DATA_QUALITY / Unicode normalization (synthetic only)
Evaluation run: UNICODE-DEMO-20
Source: 20 predefined Java String observations
Encoding assumption for source strings:
  decoded Java UTF-16; separate strict UTF-8 unit test
Base form: NFC
Profile: unicode-nfc-field-demo-v1
Case/locale features: explicit Locale.ROOT and tr-TR
JDK runtime: PIN ACTUAL VENDOR/BUILD FOR PRODUCTION

Population:
  20 captured
  19 well-formed UTF-16
   1 malformed UTF-16 (row19)
   1 invalid strict ORDER_ID format (row7)
   2 REVIEW_INVISIBLE (rows12,20)

Canonical-value profiling:
   2 NFC collision groups: (1,2) and (8,9)
   4 collision rows, 2 extra rows
   3 NFKC-only new candidate pairs:
     (6,7) fullwidth; (10,11) NBSP; (17,18) circled

Interpretation:
  person-name collisions: NOT verified same person
  fullwidth ID: INVALID under strict field contract
  free-text NBSP/ZWSP/ZWJ: preserve/review per profile
  NFC outputs: technical representation, not identity
  no auto merge, deletion or source overwrite performed

Performance and coverage:
  full fixture inspected by in-memory demo
  production source manifest: NOT VERIFIED
  actual latency/CPU/GC/P95: NOT MEASURED
  runtime Unicode/locale parity: NEEDS CONFORMANCE TEST

Owners:
  source producer and data steward
  Java/SQL data platform owner
  DQ rule and field-policy owner
  security/privacy identity reviewer where relevant

Next:
  pin golden corpus, policy/runtime/encoding metadata
  establish source manifest and strict-decoder evidence
  dry-run compatibility search-key policy separately
  review collisions, reject malformed/invalid IDs
  benchmark scalable pipeline before production cutover
```

**This is a fixture report, not a production sign-off.** Never replace `NOT MEASURED` with fabricated P95/speedups, and never promote **candidate collisions** into **duplicate business entities** without authoritative sources.

## 32. Implementation Checklist for Unicode/`Normalizer`/`Locale` in Java

### 32.1. Inputs, Encoding, and Scope

- [ ] Maintain independent source manifests/snapshots/partitions/record IDs; never derive expected from observed data.
- [ ] Producers declare true encoding rather than guessing from host default charsets.
- [ ] Strict decoders configure `REPORT` for malformed/unmappable bytes where lossless ingest is required.
- [ ] Retain raw bytes/objects/versions under access control and retention policies.
- [ ] Malformed byte sequences log `INVALID_ENCODING` with source refs instead of silent `U+FFFD` replacement.
- [ ] Validate Java `String`s for well-formed UTF-16 before emitting canonical business keys.
- [ ] Classify lone high/low surrogates separately; never assume source input is valid.
- [ ] Check NULL, empty, whitespace-only, and missing required fields per field contract.
- [ ] Every run records as-of, source cutoff, expected/processed/error counts, and finalization state.
- [ ] Never publish full-scope quality PASS when expected sources/partitions were skipped.

### 32.2. Normalization and Unicode Semantics

- [ ] Choose `NFC`/`NFD`/`NFKC`/`NFKD` with justification and pin in `profile_version`.
- [ ] Separate canonical equivalence from compatibility equivalence.
- [ ] Every transform preserves **input/output evidence and version** without overwriting raw sources.
- [ ] Test composed/decomposed Vietnamese variants, especially multiple combining marks.
- [ ] Preserve `Đ/đ` semantics; never assume accent stripping turns `Đ` into `D`.
- [ ] Never use accent-stripped names as authoritative person keys.
- [ ] Never apply NFKC by default to identifiers with strict domain whitelists.
- [ ] Track **newly-colliding groups** when moving from NFC to NFKC, including NBSP/fullwidth/circled digits.
- [ ] Pin `normalization order`, including case conversion and post-casing re-normalization.
- [ ] Distinguish Unicode scalars/well-formedness, code points, and grapheme clusters.
- [ ] Never equate `String.length()` with "number of displayed characters."
- [ ] Never delete `ZWJ`/`ZWNJ`/variation selectors across all fields simply because they are invisible.
- [ ] Specify whitespace policies explicitly for SPACE/TAB/NBSP/NNBSP/Zs/ZWSP and newlines.
- [ ] Never treat `trim()`/`strip()`/`\s` as universal definitions of Unicode whitespace.
- [ ] Enforce allowed-script/confusable/bidi policies on security/identifier fields where risk demands.

### 32.3. Locale, Comparators, and Cross-System Consistency

- [ ] Never call zero-arg `toLowerCase()`/`toUpperCase()` on persisted keys requiring stability.
- [ ] Use `Locale.ROOT` for language-neutral technical casing **when approved**.
- [ ] Use explicit BCP47 locale tags like `tr-TR` when fields carry language-specific casing.
- [ ] Include golden cases and expected outputs for Turkish `I/İ/i/ı`.
- [ ] Include German `ß` / Greek sigma / Vietnamese tests to guard against assuming lowercase = full casefold.
- [ ] Never treat `equalsIgnoreCase` as complete case folding or identity authority.
- [ ] Use `Collator` for linguistic compare/sort, never as an automatic business uniqueness comparator.
- [ ] Run Java/SQL/search-index comparator/collation conformance tests on identical inputs.
- [ ] Pin JVM vendor/build, normalizer/profile version, and locale; record Unicode/CLDR data version when authoritative.
- [ ] Never call process-wide `Locale.setDefault` to alter rules for a single field.
- [ ] Runtime or policy changes require dual-run golden corpora and collision impact diffs.

### 32.4. Data Quality Gates and Identity Governance

- [ ] DQ metrics separate **raw, decoded, well-formed, canonicalized, valid, reviewed, and rejected**.
- [ ] Never sum multi-dimensional status counts into a fake raw-row total.
- [ ] Keep `INVALID_ENCODING` separate from `INVALID_ID_FORMAT` and `REVIEW_INVISIBLE`.
- [ ] Never auto-classify technical canonical collisions as duplicate customers.
- [ ] Block cross-field/tenant/source/version grouping unless explicitly permitted by contract.
- [ ] Exact key uniqueness uses full namespace/grain and expected source sets.
- [ ] Never let invalid key outputs silently enter approved uniqueness indexes.
- [ ] Tag compatibility/search keys as **feature/candidate only**.
- [ ] Every identity merge/correction requires source authority, reviewer/policy, and lineage.
- [ ] Critical DQ gates support **`FAIL`, `UNASSESSED`, `EVALUATION_ERROR`, `REVIEW_PENDING`**—not bare boolean PASS/FAIL.
- [ ] Reconcile source coverage and processing coverage independently of normalized row counts.
- [ ] Enforce matching retention and access controls on raw, canonical, and search outputs.
- [ ] Keep raw PII and guessable hashed identifiers out of logs, metrics, and alerts.

### 32.5. Performance, Operations, and Policy Changes

- [ ] Measure bytes/input, code points/field, normalized output sizes, allocations/GC, and P95/P99.
- [ ] Bound maximum field size and normalization expansion ratios per field policy.
- [ ] Never hold all-pairs or all raw text variants in memory at large scale.
- [ ] Group/index properly by `tenant,field,profile,canonical value`.
- [ ] Monitor hot-key skew and keep bounded evidence samples alongside full restricted refs.
- [ ] Use incremental processing with idempotency, checkpoints, and immutable input versions.
- [ ] Maintain source manifests, full-scope completeness gates, and collector freshness monitoring.
- [ ] Rebuild indexes/caches with proper dual-read/write/cutover so v1/v2 never mix in one key space.
- [ ] NFKC/locale migrations require dry runs, change-impact analysis, approvals, and rollbacks.
- [ ] Never report fewer distinct keys as an automatic quality improvement.
- [ ] Include positive tests for ASCII IDs, Vietnamese NFC, and preserved emoji.
- [ ] Include negative tests for surrogates, invalid encoding, fullwidth IDs, confusables, and locale mismatches.
- [ ] Maintain an independent golden corpus rather than generating expectations from the code under test.
- [ ] Alert on version drift, stale collectors, and unassessed partitions rather than showing green zero-violation dashboards.
- [ ] Benchmark against **identical snapshots and rules**, prioritizing correctness/coverage before speed.
- [ ] When production measurements have not run, report **`NOT_MEASURED`/`NOT_VERIFIED`** rather than guessing latencies or speedups.
- [ ] Maintain incident runbooks, downstream artifact lists, and accountable owners for source corrections and false merges.

## 33. Synthesis Scenario: A Batch Completed Unicode Processing Yet Still Cannot PASS

### 33.1. Scenario

An order data product receives records containing customer names and display labels; a Java service applies NFC before loading into PostgreSQL:

```text
Run: UNICODE-DEMO-20
Base profile: unicode-nfc-field-demo-v1
Inputs: fixture rows 1-20

Rows 1/2:
  Two Vietnamese name spellings -> same NFC representation.
  Do not conclude same person.

Rows 6/7:
  ASCII KH-001 vs fullwidth version.
  Row7 is invalid for strict ORDER_ID.
  NFKC candidate collision exists; no silent correction.

Rows 8/9:
  Café composed/decomposed -> same NFC label.
  Can normalize representation, preserve source provenance.

Rows 10/11:
  NBSP vs normal SPACE -> different NFC.
  NFKC compatibility would collapse, but free text is preserved.

Rows 12/20:
  Invisible-character review; no automatic deletion.

Row 16:
  Emoji with ZWJ preserved; valid representation.

Row 19:
  Malformed UTF-16; cannot generate release-grade text key.
```

### 33.2. Decisions That Must Remain Separate

| Question | Decision per Fixture |
| --- | --- |
| "Did NFC transform every string?" | **No:** row 19 has malformed UTF-16 |
| "Are there records violating business formats?" | **Yes:** row 7 strict `ORDER_ID` |
| "Are two identical NFC names the same customer?" | **Unknown:** candidate only |
| "Can we switch all data to NFKC?" | **Not by default:** 3 newly colliding pairs |
| "Should emoji and free-text invisibles be deleted?" | **Not by default:** preserve/review |
| "Were all 20 rows evaluated in the fixture code?" | Yes, within **20 synthetic observations** |
| "Is production source completeness proven?" | **Not yet:** no production manifest/evidence |
| "Were business keys published?" | **No:** demo audits only; no sink writes |

**If the organization sets "every order ID must be strict VALID and every source string well-formed" as a critical batch gate**, this batch must **`BLOCK`** due to row 7 and row 19—even though normalization succeeded on the other 18 strings and unified two canonical-equivalent pairs. If gating only a subset, state **scope and exceptions** explicitly. This is a **policy illustration**, not a universal default rule.

### 33.3. How to Report to the Data Steward

> Under NFC v1 profile, the synthetic batch of 20 observations has 19 well-formed strings; one string has a malformed surrogate and one `ORDER_ID` violates the whitelist. Two groups are equivalent under NFC, and three pairs equate only under NFKC. None of these pairs are verified as identical business entities. Recommend preserving raw evidence, resolving source validation failures before release, and using compatibility folds solely as search candidates once approved by field owners.

### 33.4. Why Is "Just Call `Normalizer`" Insufficient?

Because `Normalizer` cannot check **corrupt source bytes, business identity, locale-specific casing, access rights, completeness, timeliness, approvals, or downstream effects**. Those belong to other stages of the data quality pipeline. A sound Java program needs **validation states, provenance, versioned profiles, and the discipline to withhold conclusions when evidence is missing**.

## 34. Takeaways

Java provides `java.text.Normalizer` for Unicode normalization (`NFC`/`NFD`/`NFKC`/`NFKD`) and `Locale` for language-dependent operations such as case conversion. **NFC unifies canonically equivalent Unicode representations**, whereas **NFKC also folds compatibility characters** such as fullwidth forms, NBSP, and circled numbers; broader folding can erase critical identifier distinctions. `Locale.ROOT` avoids default-locale dependence for certain technical keys, yet is neither full Unicode case folding nor identity verification.

For Vietnamese text, unifying precomposed and decomposed `Nguyễn` is helpful, while **stripping diacritics or turning `Đ` into `D` is not canonical normalization** and never proves two customers are the same person. Special whitespace, `U+200B`, ZWJ/ZWNJ, variation selectors, emoji, confusables, and malformed UTF-16/UTF-8 require **distinct validation policies** rather than "cleaning" by deleting every invisible character.

In the **DATA_QUALITY** fixture of **20 strings**, there are **19 well-formed UTF-16 strings, 1 malformed**, **1 invalid `ORDER_ID` format**, **2 fields needing invisible-character review**, **2 NFC collision groups**, and **3 compatibility-only pairs**. No auto-merge or production publication is performed. These numbers verify the example's rules and do not replace expected source manifests or real benchmarks.

A trustworthy workflow is **strict decode and well-formedness → per-field/locale profile selection → NFC representation → separate optional search/compatibility features → validity/collision/source coverage audits → business authority/approvals → versioned publication and monitoring**. **Unicode normalization truly improves data quality only when it preserves provenance, semantics, access control, and the boundary between "looks the same in spelling" and "is genuinely the same entity."**
