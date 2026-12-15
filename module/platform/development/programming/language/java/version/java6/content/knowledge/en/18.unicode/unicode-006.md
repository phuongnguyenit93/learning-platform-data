# Differences Between Unicode Normalization and Case Conversion in Java

**Unicode normalization** and **case conversion** are two transformations with **different goals, different rules, and different consequences**. One resolves equivalent Unicode representations at the character level; the other changes letter casing according to uppercase/lowercase rules, which may be language-dependent. They should not be used interchangeably.

For example, `"é"` (character `U+00E9`) and `"e\u0301"` (the letter `e` followed by combining acute accent `U+0301`) look alike yet are two different code sequences. `Normalizer.normalize(..., NFC)` brings them to the same form. Meanwhile, `"TITLE".toLowerCase(Locale.ROOT)` becomes `"title"`, but **does not automatically normalize combining marks to NFC**, and NFC normalization **does not convert uppercase letters to lowercase**.

In current Java, use `java.text.Normalizer` for NFC/NFD/NFKC/NFKD, `String.toLowerCase(Locale)`/`toUpperCase(Locale)` for letter case transformation, and appropriate comparison APIs for your application's intent. **Starting from JDK 26**, `String.equalsFoldCase` also supports *full Unicode case folding* for case-insensitive comparison. The core APIs have been present in Java 17+ and remain supported in JDK 27.

This lesson focuses on the differences, actual Java 17+ behavior, order of operations when both are needed, Vietnamese/Turkish/ß cases, and risks when using transformations to build identifier or search keys.

## 1. Objectives

After this lesson, you will be able to:

1. Explain why two visually identical strings can still return `equals()==false`.
2. Distinguish **canonical equivalence** and **compatibility equivalence**; pick NFC, NFD, NFKC, or NFKD appropriately.
3. Distinguish normalization from `toLowerCase`, `toUpperCase`, and **case folding**.
4. Choose properly between `Locale.ROOT` and a user locale when converting case.
5. Know the limitations of `equalsIgnoreCase` in Java 17+ and the `equalsFoldCase` API introduced in JDK 26.
6. Design comparisons and searches with clear policies, avoiding lost Vietnamese accents, key collisions, and security bugs.
7. Compile and run a Java 17+ program to directly verify commonly confused cases.

## 2. Mental Model: Unicode Codes, Representation, Letter Case

A Java `String` holds a sequence of **UTF-16 code units**. Unicode also has concepts of **code point**, **combining mark**, and **grapheme cluster** (the unit a user perceives as one character). These levels are not always identical:

- Precomposed `"é"`: one code point `U+00E9`.
- `"e\u0301"`: two code points `U+0065 U+0301`.
- Both can display as `é` in supporting fonts and UIs.
- `String.equals` compares **exact UTF-16 code unit sequences**, not visible strokes or Unicode equivalence.
- `String.length()` counts **UTF-16 code units**, not the number of natural-language “letters”.
- A code point outside the Basic Multilingual Plane is normally represented by a **surrogate pair** (two `char`s), and a grapheme can consist of multiple code points.

Three operations to keep distinct:

| Operation | Question Addressed | Example |
| --- | --- | --- |
| **Unicode normalization** | Do two code point sequences represent the same content under a **normalization form**? | `"é"` vs. `"e\u0301"` via NFC/NFD. |
| **Case conversion** | What is the uppercase/lowercase form of this text under language rules? | `"Java"` → `"java"`, `"straße"` → `"STRASSE"` when uppercased. |
| **Caseless comparison / case folding** | Under what rules are two strings considered equal when ignoring case differences? | `"Fuß"` and `"FUSS"` have full case-fold equivalence from JDK 26. |

A string can already be in NFC while still containing uppercase letters; a lowercased string can still not be in NFC. “Looking alike” also does not guarantee Unicode canonical equivalence: visually similar characters from different scripts can still differ in code and meaning.

## 3. What Is Unicode Normalization?

The Unicode Standard defines multiple representations for some characters or sequences that can be normalized to a canonical form. `java.text.Normalizer` implements **Unicode Standard Annex #15 (UAX #15)** via the four values of `Normalizer.Form`.

| Form | Name | Characteristics | Useful Situations |
| --- | --- | --- | --- |
| **NFD** | Canonical Decomposition | Decomposes precomposed characters into canonical components; orders combining marks per rules. | Inspecting code points, deliberate processing of combining marks. |
| **NFC** | Canonical Decomposition then Composition | Normalizes to canonical **composed form when possible**; preserves compatibility distinctions. | Stable representation for general text data, canonical comparison. |
| **NFKD** | Compatibility Decomposition | Includes compatibility decomposition; can turn ligatures/styled letters into other forms. | Certain search/matching tools with a policy accepting loss of compatibility distinctions. |
| **NFKC** | Compatibility Decomposition then Composition | Normalizes to composed form while also folding certain compatibility characters. | Input normalization under an explicitly defined profile, such as certain search/identifier rules. |

**Canonical** does not mean “strip accents”. For `"é"` and `"e\u0301"`, NFC brings them to one form, NFD to the decomposed form. Both still **preserve the acute accent**.

**Compatibility** can alter distinctions meaningful to an application. For example, the ligature `"ﬃ"` (`U+FB03`) has compatibility decomposition `"ffi"`; NFC generally **does not** convert `ﬃ` into `ffi`, whereas NFKC does. Unicode normalization **is not a reversible encoding** from arbitrary original data: if exact original code points are needed, keep the raw original.

### 3.1. Using `Normalizer` in Java

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;

// Snippet integrated inside a method having String variable input:
String nfc  = Normalizer.normalize(input, Form.NFC);
String nfd  = Normalizer.normalize(input, Form.NFD);
String nfkc = Normalizer.normalize(input, Form.NFKC);
String nfkd = Normalizer.normalize(input, Form.NFKD);

boolean alreadyNfc = Normalizer.isNormalized(input, Form.NFC);
```

- `normalize(CharSequence, Form)` returns the transformed `String` per the form.
- `isNormalized(CharSequence, Form)` checks whether data is already in that form.
- `null` for input or form throws `NullPointerException`; API validators should define a policy for missing inputs before calling.
- Most use cases should **choose one consistent form** rather than converting across all forms every time.
- `Normalizer.normalize` does not convert case, strip accents, transliterate, sanitize HTML, or check for Unicode spoofing.

### 3.2. Testing with Unicode Escapes to Avoid Font Dependency

```java
// Two different code point sequences representing the character é.
String composed   = "\u00E9";   // U+00E9
String decomposed = "e\u0301";  // U+0065 U+0301

System.out.println(composed.equals(decomposed)); // false

String canonicalA = Normalizer.normalize(composed, Form.NFC);
String canonicalB = Normalizer.normalize(decomposed, Form.NFC);
System.out.println(canonicalA.equals(canonicalB)); // true
```

This is a **code snippet** requiring imports `Normalizer` and `Form`; the standalone program is in section 8. Note that `Normalizer` operates on **already-decoded Unicode data**. If a file was read with the wrong charset, normalizing **cannot fix** code points corrupted during decoding.

### 3.3. Length and Indices Can Change

NFD can increase the number of code points/code units by decomposing precomposed characters; NFC can decrease them. NFKC/NFKD can change character counts through compatibility mappings. Do not apply offsets or cursor selections from the original string onto the normalized string as if length stayed constant.

For example, editor cursor positions use UTF-16 offsets; if you save a position on the unnormalized version and pass it to the NFC version, the position can shift. Either map offsets or normalize only at storage/comparison boundaries while keeping the text the editor renders, depending on design.

## 4. Uppercase and Lowercase Conversion Solves a Different Problem

`String.toLowerCase(Locale)` and `String.toUpperCase(Locale)` perform **case mapping**. They are not Unicode normalization:

```java
import java.util.Locale;

// Java 17+ illustrative snippet:
String lower = "TITLE".toLowerCase(Locale.ROOT); // "title"
String upper = "Stra\u00DFe".toUpperCase(Locale.ROOT); // "STRASSE"
```

Case mapping can:

- Expand one character into multiple characters: uppercasing `ß` can produce `SS`.
- Depend on **locale**: Turkish has distinct rules for `I`, `i`, `İ`, `ı`.
- Depend on **context within the string**: for instance, lowercasing Greek sigma can vary by word position.
- Change the number of UTF-16 code units. There is no guarantee lowercase/uppercase is a 1:1 transformation.
- Not necessarily leave the result in NFC, NFD, or any specific normalization form.

Do not convert case character-by-character with `Character.toLowerCase(char)` and assume it equals `String.toLowerCase(Locale)`: even the code-point overload on `Character` cannot replace full-string case mapping, especially for 1:N or context-sensitive mappings.

### 4.1. Why Is `Locale` Needed?

The no-argument overload `"TITLE".toLowerCase()` uses **the process's `Locale.getDefault()`**. That makes results environment-dependent. In the Turkish locale:

```java
String tr = "TITLE".toLowerCase(Locale.forLanguageTag("tr"));
String root = "TITLE".toLowerCase(Locale.ROOT);
```

- `root` is `"title"`.
- `tr` contains the character **`ı`** (`U+0131`, dotless i), which differs from `"title"` in the root locale.
- `Locale.forLanguageTag("tr")` works on Java 17+; no newer locale API is needed.

**Choose the right policy:**

- **User-facing display text**: use the language/user locale when case conversion needs to feel linguistically natural.
- **Protocol keys, field names, configs, or machine identifiers using language-independent rules**: if lowercasing is genuinely required, use `Locale.ROOT` instead of the default locale.
- **General case-insensitive string/name comparison**: consider case folding or a collator; do not assume `toLowerCase(Locale.ROOT)` is full Unicode caseless equivalence.

**Do not use `Locale.ROOT` as a claim that lowercasing equals Unicode full case folding.** They are different concepts and rule sets.

## 5. Case Conversion Is Not Case-Insensitive Comparison

When asked for “case-insensitive comparison”, many developers immediately think of:

```java
a.toLowerCase(Locale.ROOT).equals(b.toLowerCase(Locale.ROOT))
```

That is a **self-chosen convention**: you are comparing **the outputs of a specific lowercase operation**. It does not guarantee correct Unicode caseless matching in all cases, nor is it natural-language comparison.

### 5.1. `equalsIgnoreCase` (Java 17+)

`String.equalsIgnoreCase(String)` performs simple case-insensitive comparison **without a locale**. It does not normalize to NFC/NFD before comparing, and does not support all full Unicode case folding cases, especially multi-code-point mappings.

Example:

```java
String x = "Stra\u00DFe";
String y = "STRASSE";
System.out.println(x.equalsIgnoreCase(y)); // false on tested JDK 24
```

`"ß"` and `"SS"` cannot be treated as equivalent using simple code-point comparison like `equalsIgnoreCase`. Furthermore, `equalsIgnoreCase` on `"É"` and `"e\u0301"` also returns `false` due to differing representation forms. This reveals **two independent axes of difference**: Unicode canonical representation and case.

### 5.2. Full Unicode Case Folding: Java 26+ API

**JDK 26** introduces `String.equalsFoldCase(String)`, `compareToFoldCase(String)`, and the comparator `String.UNICODE_CASEFOLD_ORDER`; JDK 27 continues supporting them. They apply **Unicode full case folding** (which maps one code point to multiple code points), providing **locale-independent** case-insensitive comparison.

```java
// Snippet specific to JDK 26+, does NOT compile with --release 17.
String a = "Fu\u00DF";
String b = "FUSS";

boolean simple = a.equalsIgnoreCase(b); // false
boolean folded = a.equalsFoldCase(b);   // true
int ordering = a.compareToFoldCase(b);  // 0
```

The results above are confirmed from **JDK 26/27 API documentation**; the runtime environment for section 8 uses JDK 24, so methods introduced in 26 were **not execution-tested** there. Do not present `equalsFoldCase` as available on Java 17, 21, 24, or 25.

**Important:** Unicode case folding does not automatically imply **normalization**. If the task also requires canonically equivalent sequences like `"é"` and `"e\u0301"` to compare equal, include a **separate normalization step with a consistent form** before caseless comparison per system policy. To produce a **case-folded key string** (not just check equality), choose a library/encoding rule supporting full Unicode folding; `equalsFoldCase` is only a comparison method and does not provide `String.toFoldCase()`.

### 5.3. Locale-Aware Comparison Differs from Case Folding

`java.text.Collator` is the API for locale-sensitive string comparison and sorting. For UIs searching or sorting names according to cultural rules, consider `Collator.getInstance(locale)` with appropriate strength/decomposition settings.

```java
// Java 17+ illustrative snippet, not a standalone program.
java.text.Collator collator = java.text.Collator.getInstance(
        Locale.forLanguageTag("vi-VN"));
collator.setStrength(java.text.Collator.PRIMARY);
int order = collator.compare("A", "a");
```

- `PRIMARY` can fold case/diacritic differences per the locale's collator rules; this is a **natural-language collation policy**, not `String.equals()`.
- Ordering/comparison results can depend on collation data, locale, and JDK/CLDR; do not use it as a hash identity key unless you have defined a durable rule.
- Do not use `equalsIgnoreCase` or `equalsFoldCase` in place of `Collator` when natural user-facing sort order is required.

## 6. Comparing Four Common Goals

| Goal | Recommended Approach | Unsuitable When |
| --- | --- | --- |
| **Preserve exact code unit content** | `String.equals` on original strings. | Wanting to unify composed/decomposed equivalents. |
| **Canonically equivalent matching, case-sensitive** | Normalize both to **NFC**, then `equals`. | Wanting to ignore uppercase/lowercase. |
| **Ignore case under a simple policy** | Java 17+: normalize first, then consider `equalsIgnoreCase` or `Locale.ROOT` lowercase with known limits. | Needing full Unicode case folding / locale-specific rules. |
| **Full Unicode caseless matching** | JDK 26+: NFC-normalize both sides, then `equalsFoldCase` per tested policy. | Needing natural linguistic sorting, or running Java older than 26. |
| **Compatibility transformation** | `NFKC` or `NFKD` only when product spec accepts merging compatibility characters. | Needing to preserve original characters/presentation styles. |
| **Linguistic sorting/search** | `Collator` with suitable locale/strength/decomposition. | Needing a stable byte-for-byte identity key across runtimes. |
| **“Accent-free” search** | Design a **secondary search index** handling combining marks and language exceptions. | Needing to store/reassign source values without losing accents. |

**Order of thought:** define “equality” by **business semantics** first, then select the transformations and APIs. “Normalize first, lowercase second” is not a universal solution for every language/script or security profile.

## 7. Why Can Case Conversion Disturb Normalization?

Suppose a string has accented uppercase letters, combining characters, and non-1:1 case rules. Case mapping transforms a code point sequence, and the output is **not guaranteed by `String.toLowerCase`** to remain in NFC. Thus, for an index/lookup choosing the **NFC + lowercase** policy, **re-normalize to NFC at the end** if the key must stay canonical:

```java
// Java 17+ snippet, intentionally a simple lowercase policy,
// NOT full Unicode case folding:
static String simpleSearchKey(String input) {
    String nfc = Normalizer.normalize(input, Normalizer.Form.NFC);
    String lower = nfc.toLowerCase(Locale.ROOT);
    return Normalizer.normalize(lower, Normalizer.Form.NFC);
}
```

To use it, import `java.text.Normalizer` and `java.util.Locale`. This helper produces a **secondary key** for use cases accepting this simple rule; it is not guaranteed suitable for all scripts, does not replace full case folding from JDK 26, and does not replace the display original.

**Rules to establish as a data contract:**

1. Which form? NFC or NFKC? Never change implicitly on a whim.
2. Is case ignored? If yes, using which algorithm and which Unicode data version?
3. Is it locale-dependent? If yes, which locale applies to each value?
4. Are accents stripped? If yes, this is a **lossy** change, no longer canonical normalization.
5. Is the key used for authentication, uniqueness, and database indexes? If yes, the collision policy must be explicit.
6. When upgrading JDK/libraries, Unicode mapping behavior can change; maintain regression tests and a migration plan for long-lived stored keys.

When data flows across multiple services (Java, JavaScript, Python, database collations), the same text can be normalized/case-folded differently if each service invents its own policy. It is best to share and test a single normalization layer at ingestion/indexing boundaries.

## 8. Complete Java 17+ Program: Verifying 13 Outcomes

Create **`UnicodeNormalizationVsCaseDemo.java`**. The following program does not depend on terminal settings, Vietnamese display fonts, or external libraries. We use Unicode escapes to verify exact code points; the code runs on Java 17+.

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;
import java.util.Locale;
import java.util.stream.Collectors;

public final class UnicodeNormalizationVsCaseDemo {
    private static String points(String s) {
        return s.codePoints()
                .mapToObj(cp -> String.format(Locale.ROOT, "U+%04X", cp))
                .collect(Collectors.joining(" "));
    }

    public static void main(String[] args) {
        String composed = "\u00E9";
        String decomposed = "e\u0301";
        System.out.println("raw.equals=" + composed.equals(decomposed));
        System.out.println("nfc.equals=" + Normalizer.normalize(composed, Form.NFC)
                .equals(Normalizer.normalize(decomposed, Form.NFC)));
        System.out.println("nfd.codepoints=" +
                points(Normalizer.normalize(composed, Form.NFD)));
        System.out.println("nfc.check.decomposed=" +
                Normalizer.isNormalized(decomposed, Form.NFC));

        String ffiLigature = "\uFB03";
        System.out.println("ligature.nfcEqualsFfi=" +
                Normalizer.normalize(ffiLigature, Form.NFC).equals("ffi"));
        System.out.println("ligature.nfkcEqualsFfi=" +
                Normalizer.normalize(ffiLigature, Form.NFKC).equals("ffi"));

        System.out.println("turkish.lower.points=" +
                points("TITLE".toLowerCase(Locale.forLanguageTag("tr"))));
        System.out.println("root.lower=" +
                "TITLE".toLowerCase(Locale.ROOT));
        System.out.println("sharp.upper=" +
                "Stra\u00DFe".toUpperCase(Locale.ROOT));
        System.out.println("sharp.equalsIgnoreCase=" +
                "Stra\u00DFe".equalsIgnoreCase("STRASSE"));

        String capitalAccent = "\u00C9";
        System.out.println("case.only.equals=" +
                capitalAccent.equalsIgnoreCase(decomposed));
        System.out.println("nfc.then.case.equals=" +
                Normalizer.normalize(capitalAccent, Form.NFC)
                        .equalsIgnoreCase(
                                Normalizer.normalize(decomposed, Form.NFC)));
        System.out.println("nfc.keeps.case=" +
                Normalizer.normalize("CAF\u00C9", Form.NFC));
        System.out.println("removeMarks.Dang=" +
                Normalizer.normalize("\u0110\u1EB7ng", Form.NFD)
                        .replaceAll("\\p{M}+", ""));
    }
}
```

Run from the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 UnicodeNormalizationVsCaseDemo.java
java UnicodeNormalizationVsCaseDemo
```

**Actual stdout verified with `javac/java` on JDK 24:**

```text
raw.equals=false
nfc.equals=true
nfd.codepoints=U+0065 U+0301
nfc.check.decomposed=false
ligature.nfcEqualsFfi=false
ligature.nfkcEqualsFfi=true
turkish.lower.points=U+0074 U+0131 U+0074 U+006C U+0065
root.lower=title
sharp.upper=STRASSE
sharp.equalsIgnoreCase=false
case.only.equals=false
nfc.then.case.equals=true
nfc.keeps.case=CAFÉ
removeMarks.Dang=Đang
```

### Reading Results by Group

**Lines 1–4: canonical equivalence**

- `raw.equals=false`: precomposed `é` and `e + U+0301` do not share the same UTF-16 unit sequence.
- `nfc.equals=true`: normalizing both to NFC resolves the canonical representation difference.
- `nfd.codepoints=U+0065 U+0301`: NFD decomposes `U+00E9` into `e` and combining acute accent.
- `nfc.check.decomposed=false`: `e\u0301` is not in NFC, even though it renders as an accented letter.

**Lines 5–6: canonical vs. compatibility**

- `ligature.nfcEqualsFfi=false`: NFC is not responsible for folding compatibility ligature `ﬃ` into `ffi`.
- `ligature.nfkcEqualsFfi=true`: NFKC has a compatibility mapping for this character. Do not infer that NFKC suits all storage cases.

**Lines 7–10: uppercase/lowercase**

- `turkish.lower.points` contains `U+0131`, dotless `ı`; locale-specific uppercasing/lowercasing is a distinct choice.
- `root.lower=title` with `Locale.ROOT`.
- `sharp.upper=STRASSE`: case mapping can expand one code point into multiple characters.
- `sharp.equalsIgnoreCase=false`: simple comparison is not equivalent to full Unicode case folding.

**Lines 11–13: two separate axes and accent removal**

- `case.only.equals=false`: ignoring case with `equalsIgnoreCase` alone does not resolve `É` vs. `e\u0301`.
- `nfc.then.case.equals=true`: after NFC, simple case-insensitive comparison suffices for this specific example.
- `nfc.keeps.case=CAFÉ`: NFC **does not lowercase**; it preserves uppercase.
- `removeMarks.Dang=Đang`: stripping combining marks from NFD of `Đặng` **does not** turn `Đ` into `D`. Stripping accents is a different transformation, not canonical normalization.

### Why Does the Example Use `codePoints()`?

`String.codePoints()` creates an `IntStream` of Unicode code points, avoiding confusion between a Unicode code point and a UTF-16 `char`. Surrogate pairs are handled as one code point. `String.length()` does not measure the number of graphemes the user sees, especially with combining marks and emoji sequences.

### Are the Results Environment-Dependent?

In the test, cases using Unicode escapes and `Locale.ROOT`/`Locale.forLanguageTag("tr")` produce the printed output. Other mapping/collation cases can be affected by the JDK's Unicode data version, so **re-test when changing runtimes if persisted keys depend on them**. This program uses no APIs introduced only in JDK 26, so it is compatible with Java 17+.

## 9. Vietnamese: Accents, the Letter đ, and Proper Normalization

Vietnamese has many combinations of vowel-shaping marks (circumflex, horn, breve) and tone marks. Unicode can represent some accented letters with one precomposed code point or multiple mark-combining code points.

Example:

```text
"ấ"                  (one precomposed code point)
"a" + U+0302 + U+0301  (a + circumflex + acute, decomposed form)
```

NFC normalizes to the composed form when Unicode defines an appropriate canonical mapping. NFD separates into components and orders combining marks per rules. **Both preserve meaning and accents**.

**Stripping accents for search is a third operation**, usually done by: NFD → delete combining marks → handle exceptions if the product requires, such as `đ/Đ`. For example, `Đặng` after removing combining marks via `\p{M}` becomes `Đang`; `Đ` does not automatically become `D`. If you want `Dang`, you must **explicitly add a `Đ` → `D` mapping** and decide whether losing distinctions between words is acceptable.

```java
// Intentionally LOSSY snippet for a secondary search index.
// Do not use to replace stored personal names.
static String stripCombiningMarks(String value) {
    return Normalizer.normalize(value, Normalizer.Form.NFD)
            .replaceAll("\\p{M}+", "");
}
```

- `\p{M}` is the Unicode combining marks group, not “everything looking like an accent” or a transliteration mapping.
- Deleting marks can **collapse distinct words into the same form**, causing confusion and key collisions.
- In multilingual text, combining marks are sometimes essential content rather than decoration.
- Search UI can maintain a separate “accent-free” index while preserving the original for display, profiles, and audits.

**Do not treat case conversion as accent removal.** `"ĐẶNG".toLowerCase(Locale.forLanguageTag("vi"))` produces the appropriate lowercase form without stripping accents, and `Normalizer.normalize("ĐẶNG", NFC)` neither lowercases nor strips accents.

## 10. Case Folding, Collation, and Other Search Rules

### 10.1. Case Folding Is a Transformation for Matching

Case folding removes uppercase/lowercase differences according to Unicode. It has its own **technical specification** in Unicode `CaseFolding.txt` data. JDK 26+ `String.equalsFoldCase` performs full folding comparison; it is not `toLowerCase(Locale.ROOT)` under a new name.

If still supporting Java 17, there are two options:

- For controlled character sets/locales and tested cases, use an NFC + `equalsIgnoreCase`/limited lowercasing pipeline.
- If **full Unicode folding** is needed on older JDKs, use an appropriate Unicode library (such as ICU4J) with a defined version and policy rather than building a few-line `replace` table for every language.

Do not inadvertently create a lowercased “canonical identifier” and later change the policy in a subsequent release: doing so can cause two previously distinct accounts or filenames to collide onto the same key.

### 10.2. Collation Serves Natural-Language Sorting

Users searching or sorting personal names in Vietnamese or Turkish do not only care about ignoring case. They also care about accent weights, alphabetical order, and cultural preferences.

`Collator` can be configured with `PRIMARY`, `SECONDARY`, `TERTIARY`, and decomposition modes, yet its purpose is **locale-sensitive sorting/comparison**, not the Unicode normalization algorithm, and it does not produce a durable standardized String key for databases. Test against actual locales and JDK data.

**Do not compare strings by how they look in a GUI**: fonts can render identical shapes for different code points; Unicode confusables (similar-looking Latin and Cyrillic letters, etc.) are not merged by default by NFC or lowercasing.

### 10.3. NFKC Is Not a Complete Security Filter

NFKC can merge compatibility characters, but **it does not address all Unicode spoofing/confusables, mixed-script attacks, or bidi controls**. If you define usernames, domains, identifiers, or security-constrained data, apply a **domain-appropriate standard profile** (such as rules for usernames/domains) and explicit validation, rather than assuming `NFKC + toLowerCase` blocks impersonation.

Vietnamese accents or language-specific letters can carry meaning. Arbitrary accent stripping or folding can produce **false positives**, **false negatives**, or authorization bugs.

## 11. Practical Applications: Storage, Comparison, Indexing, and UI

### 11.1. Display Strings and Key Strings Are Two Data Layers

A commonly useful design:

```text
User input
    |
    +----------------------------> originalDisplayName
    |                              (preserves entered content)
    |
    +--> domain validation
             |
             +--> policy-defined normalization
                       |
                       +--> comparison/search key
                                  (versioned + collision checks)
```

Keep `originalDisplayName` for display or audit when needed; derive secondary search keys per published policy. If you want data stored strictly in NFC, explicitly make that the system contract and apply it consistently before writing, not only during search.

### 11.2. Locale-Independent Machine Keys

Some protocol or configuration keys only allow ASCII: in that case, it is best to **validate ASCII per protocol rules** and handle case within the allowed domain, rather than applying broad Unicode algorithms to a domain that forbids Unicode.

For keys permitting Unicode, consider:

- Which Unicode normalization form is accepted?
- Is there a case-insensitive policy?
- Is case folding full Unicode or simple handling?
- Are compatibility forms accepted?
- What policy version metadata is stored for migrations?
- If two distinct values collapse to the same key after normalization/folding, is that an error or a merge?

Store keys consistently in the database and compute them the same way in lookups, uniqueness constraints, caches, and deduplication jobs. Do not normalize at the API yet forget the DB constraint.

### 11.3. Database Collation Differs from `Normalizer`

Many databases have their own case-insensitive or accent-insensitive collations. They may not behave identically to Java Normalizer, `equalsIgnoreCase`, or JDK 26 `equalsFoldCase`. If the application normalizes in Java while the DB compares under a different collation, uniqueness and query behavior can diverge. Test end-to-end.

### 11.4. Ordering and Idempotence

Unicode normalization with a fixed form is **idempotent**: applying the same form again to already normalized data produces no further changes.

```java
// Java 17+ illustrative snippet:
String once  = Normalizer.normalize(input, Normalizer.Form.NFC);
String twice = Normalizer.normalize(once, Normalizer.Form.NFC);
boolean same = once.equals(twice); // true
```

Do not assume transformations in a pipeline can be reordered arbitrarily or that the whole pipeline is automatically idempotent in all cases. When combining compatibility normalization, locale-aware case mapping, mark stripping, and application transforms, **lock down the order** and write stability tests before using it as a key.

## 12. Common Mistakes

| Misconception | Why Wrong | Right Approach |
| --- | --- | --- |
| `toLowerCase()` “normalizes Unicode” | It converts case per default locale; does not run NFC/NFD. | Use `Normalizer` for canonical/compatibility forms. |
| `Normalizer.normalize(..., NFC)` “ignores uppercase/lowercase” | NFC preserves case differences. | Add a caseless comparison step per policy. |
| `equalsIgnoreCase` handles all Unicode cases | It is simple comparison, not full 1:N folding. | On JDK 26+ consider `equalsFoldCase`; older JDKs use suitable tools. |
| `toLowerCase(Locale.ROOT)` always equals full Unicode folding | Case mapping and case folding have different definitions. | Use simple conversion only when it meets product spec. |
| Using default `toLowerCase()` for protocol keys | Depends on default locale (e.g., Turkish). | Use `Locale.ROOT` if policy is locale-neutral and case mapping is permitted. |
| Thinking NFKC and NFC are the same | NFKC handles compatibility; NFC mainly canonical. | Choose form based on required information preservation. |
| NFD strips accents automatically | NFD **decomposes** while keeping combining marks. | Stripping marks is a separate, **lossy** operation if business requires it. |
| Stripping Vietnamese accents turns every `đ` into `d` | `đ` does not decompose into `d + mark`. | Define explicit mapping if search index needs it and accepts loss. |
| Checking UTF-16 `length()` as visible character count | Surrogate pairs and combining marks exist. | Distinguish code units, code points, and grapheme clusters. |
| Relying on glyph/font to compare identity | Two different codes can look alike. | Use domain-aware validation, not visual rendering. |
| Normalizing after computing text offsets and reusing old offsets | Length and positions can shift. | Normalize at the right stage or map positions. |
| Applying NFKC to all user input | Can merge characters that had distinct meanings. | Require explicit identifier/search policy and collision tests. |
| Changing policy without migration | Stored keys can break when upgrading JDK/Unicode data. | Version policy, test, and have a migration process. |
| Using `Collator.PRIMARY` as an identity key | Locale/collation data can change. | Use keys/collations defined for the domain; do not conflate them. |
| Thinking `equalsFoldCase` exists in Java 17 | This API was introduced in **JDK 26**. | Keep Java 17 samples on existing APIs; upgrade toolchain or use a library if needed. |

## 13. Implementation Checklist

- [ ] Distinguished canonical equivalence, compatibility equivalence, and case-insensitive matching?
- [ ] Specified NFC/NFD/NFKC/NFKD form for the exact purpose?
- [ ] Confirmed input/output obey UTF-8 or encoding contract before normalizing?
- [ ] Deliberately chose `Locale.ROOT` vs. user locale?
- [ ] Checked Turkish `I/İ/ı` and German `ß` cases if supporting multilingual text?
- [ ] Considered Java 17 `equalsIgnoreCase` vs. Java 26+ `equalsFoldCase`?
- [ ] Decided whether to normalize **before** caseless comparison?
- [ ] Avoided treating accent stripping/transliteration as canonical Unicode normalization?
- [ ] Preserved original text when normalization or accent folding risks information loss?
- [ ] Tested index/uniqueness conflicts and collisions after all transformations?
- [ ] Synchronized policies across Java application, database, search engine, and clients?
- [ ] Checked text offsets after transformation if editor UI highlights or selects ranges?
- [ ] Maintained regression tests for JDK/Unicode data/collation library upgrades?
- [ ] Applied domain-appropriate anti-spoofing policies if strings relate to accounts/security identifiers?

## 14. Practice Exercises

**Exercise A — Canonical equivalence:** replace `"é"` with a Vietnamese character like `"ấ"` and its equivalent decomposed sequence. Print code points before/after `NFD` and `NFC`; confirm both forms give `equals()==false` initially yet equal after NFC.

**Exercise B — Compatibility:** test a full-width Latin character or compatibility Roman numeral. Compare `NFC` and `NFKC`; document semantic differences that could arise in real data.

**Exercise C — Locale:** with `"TITLE"`, use `Locale.ROOT` and the Turkish locale. Print `codePoints()`, not just font output.

**Exercise D — Case folding:** if you have JDK 26+, test `"Fuß".equalsFoldCase("FUSS")` and `equalsIgnoreCase`. On JDK 17, explain why the new method cannot be called; do not hand-write a case-folding table for a few characters and claim full Unicode support.

**Exercise E — Secondary index:** implement `simpleSearchKey(...)` with NFC + lowercase ROOT + NFC; test composed/decomposed, uppercase inputs, and differences from full case folding. Keep the display original.

**Exercise F — Vietnamese:** NFD `"Đặng"` then strip `\p{M}`, observing `"Đang"`. Explain why an explicit mapping is needed to get `"Dang"`; describe collision risks in accent-free search.

**Exercise G — Stable data:** design a migration plan for switching search keys from NFC + lowercase ROOT to NFKC + full Unicode folding. Describe how to detect conflicts and update indexes without losing original names.

## 15. Self-Check Questions

**Question 1.** Does NFC turn `"CAFÉ"` into `"café"`?

**Answer:** No. NFC unifies canonical representations; it does not change case. Lowercasing requires separate case conversion.

**Question 2.** Does NFD of `"é"` delete the acute accent?

**Answer:** No. It creates `U+0065 U+0301` — the acute accent remains present as a combining mark.

**Question 3.** When can `"é".equals("e\u0301")` become `true`?

**Answer:** `equals` itself is false for two different code unit sequences. After normalizing **both** using the same NFC or NFD form, `equals` returns true.

**Question 4.** Why should `"TITLE".toLowerCase()` not be used for a multilingual protocol key?

**Answer:** The no-argument overload uses the default locale; for instance, Turkish produces dotless `ı`. If the spec calls for locale-neutral lowercasing, choose `Locale.ROOT`.

**Question 5.** Do NFC and NFKC unify the ligature `ﬃ` with `ffi` identically?

**Answer:** No. NFC preserves this compatibility distinction; NFKC folds them.

**Question 6.** Is `equalsIgnoreCase` full Unicode case folding?

**Answer:** No. Java 17+ `equalsIgnoreCase` uses simple code-point rules. JDK 26+ provides `equalsFoldCase`, supporting full Unicode folding including mapping `ß` to `ss` during comparison.

**Question 7.** Does `equalsFoldCase` automatically NFC-normalize all input data?

**Answer:** Do not assume so. It defines comparison based on case folding; if you also want composed/decomposed canonical equivalence unified, add an explicit consistent normalization step.

**Question 8.** Why is stripping `\p{M}` after NFD on Vietnamese not Unicode normalization?

**Answer:** Because it is **accent information deletion**, which can change words/meanings and cause collisions; NFD does not delete marks.

**Question 9.** Should display names be NFKC-normalized and the originals discarded in a user-management app?

**Answer:** Only when an explicit data policy allows it and information loss has been evaluated. Usually you should keep the original display name and maintain normalized secondary indexes/keys for search or identity.

## 16. Current Official References

- [Normalizer — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Normalizer.html): `normalize`, `isNormalized`, and normalization contracts.
- [Normalizer.Form — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Normalizer.Form.html): NFC/NFD/NFKC/NFKD.
- [String — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): `toLowerCase`, `toUpperCase`, `equalsIgnoreCase`, and case folding APIs (from JDK 26).
- [Character — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html): code points, Unicode categories, and case information.
- [Collator — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Collator.html): locale-sensitive collation.
- [Unicode Standard Annex #15 — Unicode Normalization Forms](https://unicode.org/reports/tr15/): standard foundation for the four forms.
- [Unicode Default Case Algorithms](https://www.unicode.org/versions/latest/core-spec/chapter-3/#G33992): differences between case mapping and folding.
- [Java SE 26 new APIs](https://docs.oracle.com/en/java/javase/26/docs/api/new-list.html): confirms `String.equalsFoldCase`/`compareToFoldCase` were added in Java 26.

**Key takeaway:** Unicode normalization addresses **canonical/compatibility representation**, case conversion addresses **letter case forms**, and case folding addresses **caseless equivalence**. They are not synonymous and cannot be swapped arbitrarily. Use `Normalizer` for NFC/NFD/NFKC/NFKD, `String.toLowerCase/toUpperCase(Locale)` per language or `Locale.ROOT` where appropriate, and the right caseless API for your Java version. Before using results as login/search/database keys, define a collision policy, preserve original data when needed, and test with real Unicode inputs.
