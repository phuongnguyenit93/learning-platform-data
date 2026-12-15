# Assessing the Impact of New Unicode Versions on Character Classification and String Processing

## 1. Objectives and Java 24 Context

Java applications process Unicode daily: entering usernames, searching Vietnamese text, splitting text, recognizing letters/digits, rendering emoji, validating identifiers, and sorting strings. Operations such as `Character.isLetter`, `Character.isDigit`, the `\p{L}` regex, `java.text.Normalizer`, and `java.text.Bidi` depend on the **Unicode database bundled inside the JDK**.

Starting in **Java 24**, update **JDK-8319993 — Support for Unicode 16.0** upgrades several standard library components to **Unicode 16.0**. This is a change to **character data and processing rules**, not a new language syntax or preview API. Existing Java code may remain unchanged line-for-line, yet classification results for certain code points, regexes, or text segmentation **change when running on the newer JDK**.

This lesson belongs to the **Standard Library Additions** chapter in module `JAVA_VERSION_JAVA24`, focusing on these decisions:

1. Distinguishing **Unicode version** from **Java version**, and understanding which API groups are affected.
2. Verifying when a code point transitions from **unassigned** to **letter, digit, or emoji**.
3. Processing strings by **UTF-16 code unit, Unicode code point, and extended grapheme cluster** appropriately for each scenario.
4. Using Unicode regexes, Unicode normalization, case handling, and bidirectional text properly.
5. Designing **regression and migration tests** when upgrading Java 23 → 24 or Java 25 → 26, avoiding inadvertent relaxation of security policies just because the JDK recognizes more characters.

### Accurate Unicode Version Table (as of November 2026)

| JDK | Primary Unicode data of `Character` | Significance |
| --- | --- | --- |
| **Java 22–23** | **Unicode 15.1** | Baseline prior to Java 24's Unicode upgrade. |
| **Java 24** | **Unicode 16.0** | **JDK-8319993**: adds 5,185 characters, updates UCD and UAX #9/#15/#29. |
| **Java 25** | **Unicode 16.0** | Does not automatically jump to Unicode 17 just because Java increments its major version. |
| **Java 26** | **Unicode 17.0** | **JDK-8346944**: adds 4,803 characters, updates UCD and UAX #9/#15/#29. |
| **Java 27** | **Unicode 17.0** | Still based on Unicode 17.0 per Java 27 `Character` documentation. |

**Important:** Unicode 18.0 and the Unicode Consortium's own release schedule **do not mean every JDK released that same year already supports Unicode 18**. Choose versions based on the **target JDK's Javadoc and release notes**, rather than guessing from OS font update dates.

> Java 24 is a **non-LTS** release past its regular update cycle. For new projects, choose a still-supported JDK (such as Java 25 LTS), while noting that **Java 25 still uses Unicode 16.0**, whereas Java 26/27 have updated to 17.0. The standard APIs used in this lesson **still apply**; only the data they reference may change.

## 2. What Was Updated in Unicode 16.0?

The Oracle JDK 24 release notes confirm:

- `java.lang.Character` uses **Unicode Character Database (UCD) 16.0**, adding **5,185 characters**, bringing the total assigned characters to **154,998**.
- There are **seven new scripts**: **Garay**, **Gurung Khema**, **Kirat Rai**, **Ol Onal**, **Sunuwar**, **Todhri**, and **Tulu-Tigalari**.
- `java.text.Bidi` updates rules supporting **Unicode Standard Annex #9** (Unicode Bidirectional Algorithm).
- `java.text.Normalizer` updates data supporting **Unicode Standard Annex #15** (Unicode Normalization).
- `java.util.regex` updates recognition of **extended grapheme clusters** per **Unicode Standard Annex #29**.

In **Java 26**, Unicode 17.0 adds another **4,803 characters** (total **159,801**) and four scripts: **Sidetic**, **Tolong Siki**, **Beria Erfe**, and **Tai Yo**. When writing test suites, record both the **Java version** and the **underlying Unicode version**, avoiding fixed expectations across all Java 24+ releases.

### Where Does the Unicode Version Have Impact?

| Class / API | Data/rules used | Potential impact on Unicode upgrade |
| --- | --- | --- |
| `Character.isDefined(int)`, `getName(int)`, `getType(int)` | Unicode code point assignment, name, general category | A code point transitions from `UNASSIGNED` to an assigned character category. |
| `Character.isLetter(int)`, `isDigit(int)`, `isAlphabetic(int)` | Unicode character properties | Input filters, tokenization, or number parsing may accept additional characters. |
| `Character.UnicodeScript.of(int)` | Script property | Newly recognizes Garay, Todhri, etc. once the new script enters the JDK. |
| `Character.isEmoji(int)` and emoji methods | Unicode Emoji properties | New emoji may be recognized as emoji even if fonts/UIs cannot render them yet. |
| `java.util.regex.Pattern` | Unicode categories, scripts, binary properties, grapheme segmentation | `\p{L}`, `\p{Nd}`, `\p{IsGaray}`, `\X` may yield different results. |
| `Normalizer.normalize(..., NFC/NFD/NFKC/NFKD)` | UAX #15 | New characters/combinations follow the new Unicode data. |
| `java.text.Bidi` | UAX #9, bidirectional properties | Run/bidi layout for some new scripts may differ. |
| `String.toLowerCase`/`toUpperCase` | Case mappings, with optional locale | May handle casing for new scripts; locale consistency is required. |

**Not all `String` behaviors depend on the Unicode version.** For instance, `String.length()` still returns the count of **UTF-16 code units**, and `String.equals()` still compares exact code units; the JDK learning a new code point **does not make** differently encoded strings equal.

## 3. Verification Example: Garay Letter, Garay Digit, and New Emoji

Let us use three code points added by Unicode 16.0:

| Code point | Official Unicode Name | Properties in Unicode 16.0 |
| --- | --- | --- |
| **U+10D50** | **GARAY CAPITAL LETTER A** | Uppercase letter `Lu` in the `GARAY` script. |
| **U+10D40** | **GARAY DIGIT ZERO** | Decimal digit `Nd`, numeric value **0**, `GARAY` script. |
| **U+1FAE9** | **FACE WITH BAGS UNDER EYES** | Emoji 16.0, general category **`So`** (Other Symbol). |

**On JDK 23/Unicode 15.1**, those code points are unassigned; **on JDK 24/Unicode 16**, they have official names and properties. This provides an easily verifiable example of **standard library outputs changing without any change in Java source code**.

### Use `int codePoint`, Not Only `char`

All three lie **outside the Basic Multilingual Plane (BMP)**. In Java, `char` is a 16-bit **UTF-16 code unit**; a supplementary code point requires **two `char`s (a surrogate pair)**. Therefore:

```java
int capitalA = 0x10D50;
String garay = new String(Character.toChars(capitalA));

System.out.println(garay.length()); // 2 UTF-16 code units
System.out.println(garay.codePointCount(0, garay.length())); // 1
System.out.println(Character.isLetter(capitalA)); // true on JDK 24
```

**Avoid** calling `Character.isLetter(garay.charAt(0))`, because that is only the *high surrogate*, not the complete Garay character. `Character` overloads accepting **`int codePoint`** handle both BMP and supplementary characters.

### Assertions That Must Hold in a JDK 24 Test

- `Character.isDefined(0x10D50)` → `true`; `Character.isLetter(0x10D50)` → `true`.
- `Character.isUpperCase(0x10D50)` → `true`; script is `GARAY`.
- `Character.isDigit(0x10D40)` → `true` and `Character.digit(0x10D40, 10)` → `0`.
- `Character.isEmoji(0x1FAE9)` → `true`; `Character.getType(0x1FAE9)` equals `Character.OTHER_SYMBOL`.
- Representing a code point via `String.valueOf(...)` or `new String(Character.toChars(cp))` **does not mean the terminal font supports that glyph**.

**Emoji property differs from grapheme:** `isEmoji` identifies **the property of a single code point**, not every **multi-code-point emoji sequence** such as flags or zero-width-joiner sequences. To split user-perceived clusters, **extended grapheme cluster** rules are required.

## 4. UTF-16, Code Point, and Grapheme Cluster Are Not the Same

An application can measure string length in three ways:

| Unit | Java Counting API | Meaning |
| --- | --- | --- |
| **UTF-16 code units** | `text.length()` | Number of `char` elements; supplementary code points take **2** units. |
| **Unicode code points** | `text.codePointCount(0, text.length())` or `text.codePoints()` | Number of code point units as iterated over Java's UTF-16 representation; combining marks can be separate code points. |
| **Extended grapheme clusters** | Regex `Pattern.compile("\\X")` and `Matcher.find()` | A text segmentation unit per UAX #29; may consist of multiple code points. |

**Key examples:**

| String | Code units (`length`) | Code points | Grapheme clusters |
| --- | ---: | ---: | ---: |
| `"A"` | 1 | 1 | 1 |
| `"e\u0301"` (e + combining acute) | 2 | 2 | 1 |
| `"🇻🇳"` (two regional indicators) | 4 | 2 | 1 |
| `"👩‍💻"` (woman + ZWJ + laptop) | 5 | 3 | 1 |
| `"🫩"` (U+1FAE9) | 2 | 1 | 1 |

The grapheme cluster counts above follow **Java 24's `\X` segmentation**, not a guarantee that fonts/UIs will draw a single glyph. When capping the number of "user-perceived characters," counting `String.length()` is usually **inappropriate**, and counting code points may still fall short.

**Invalid UTF-16 data case:** Per Javadoc, `String.codePointCount` and `String.codePoints()` **still count/emit each lone surrogate as one unit**. A lone surrogate is not a valid Unicode scalar value, so untrusted input must be validated for well-formedness rather than assuming "countable code points" means a valid Unicode string.

### Avoid Splitting a Surrogate Pair or Combining Sequence

```java
String value = new String(Character.toChars(0x1FAE9));

// Do not do this: substring(0, 1) grabs only the high surrogate.
String broken = value.substring(0, 1);

// If slicing by code point:
int end = value.offsetByCodePoints(0, 1);
String intactCodePoint = value.substring(0, end);

// If slicing by grapheme cluster, use Matcher with \\X
// and take the cluster's start()/end() bounds.
```

**`offsetByCodePoints` can still split a multi-code-point grapheme**, such as cutting between `e` and its combining acute accent or between emoji components. For UI handling, cursors, truncation, and search highlighting, use a **grapheme-aware** strategy suited to the UI and Unicode version.

## 5. Regex: Unicode Classification and the `\d`, `\w`, `\s` Trap

In `java.util.regex.Pattern`, distinguish **classes based on Unicode properties** from **predefined character classes that default to ASCII**:

| Java Regex | Meaning on Java 24 | Behavior on Unicode Updates |
| --- | --- | --- |
| `\\p{L}` | Characters with Unicode general category **Letter** | May match newly added letters. |
| `\\p{Nd}` | Unicode decimal digits | May match newly added digits. |
| `\\p{IsGaray}` | Garay script characters | Recognizes Garay starting in JDK 24. |
| `\\p{IsEmoji}` | Code points with Emoji property | May match newly added Unicode emoji. |
| `\\d` (default) | **ASCII `[0-9]`** | Does not automatically match new Unicode digits. |
| `\\d` with `Pattern.UNICODE_CHARACTER_CLASS` | Unicode decimal digits | Matches corresponding Unicode digits. |
| `\\w`, `\\s` (default) | Groups with ASCII-bounded definitions per `Pattern` | Should not be assumed to match all Unicode letters/spaces. |
| `\\X` | **One extended grapheme cluster** per UAX #29 | Segmentation results may change under updated rules. |
| `\\b{g}` | Extended grapheme cluster boundary | Useful for finding cut points that do not break graphemes. |

**Java string escaping note:** regex `\p{L}` must be written as **`"\\p{L}"`** in Java source; regex `\X` becomes **`"\\X"`**. Writing `"\p{L}"` in Java source is a **compile-time escape syntax error**.

### Demo Verifying the Difference Between `\d` and Unicode Digits

```java
String garayZero = new String(Character.toChars(0x10D40));

boolean asciiDigit = Pattern.compile("\\d")
        .matcher(garayZero).matches();

boolean unicodeDigit = Pattern.compile(
        "\\d", Pattern.UNICODE_CHARACTER_CLASS)
        .matcher(garayZero).matches();

boolean unicodeCategory = Pattern.compile("\\p{Nd}")
        .matcher(garayZero).matches();

System.out.println(asciiDigit);       // false
System.out.println(unicodeDigit);     // true on JDK 24
System.out.println(unicodeCategory);  // true on JDK 24
```

This snippet belongs **inside a method** with `import java.util.regex.Pattern;`. If a protocol specifies **ASCII digits only**, deliberately use `[0-9]`, default `\\d`, or an explicit allowlist. If a system permits **Unicode digits**, define how each code point converts to a numeric value and **the policy on mixing digit systems**; do not merely enable `UNICODE_CHARACTER_CLASS` and assume all input is safe.

**A helpful difference during JDK upgrades:** `"\\p{IsGaray}"` may fail to compile on JDK 23 because the script is unknown; Java 24 knows the Garay script. Thus, when using new script names, build and test the application on the **minimum required JDK version**.

## 6. Complete Java Example: Unicode 16.0 Audit

The program below uses only **standard Java APIs**, runs directly on **JDK 24+**, and requires no `--enable-preview`, `--add-modules`, or external dependencies.

Create the file **`UnicodeUpgradeAudit.java`**:

```java
import java.text.Bidi;
import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class UnicodeUpgradeAudit {
    private static String textOf(int codePoint) {
        return new String(Character.toChars(codePoint));
    }

    private static int graphemeCount(String text) {
        Matcher matcher = Pattern.compile("\\X").matcher(text);
        int count = 0;
        while (matcher.find()) {
            count++;
        }
        return count;
    }

    private static void describe(int codePoint) {
        String text = textOf(codePoint);
        System.out.printf(Locale.ROOT,
                "U+%04X name=%s, defined=%s, letter=%s,"
              + " digit=%s, emoji=%s, type=%d, script=%s, len=%d%n",
                codePoint,
                Character.getName(codePoint),
                Character.isDefined(codePoint),
                Character.isLetter(codePoint),
                Character.isDigit(codePoint),
                Character.isEmoji(codePoint),
                Character.getType(codePoint),
                Character.UnicodeScript.of(codePoint),
                text.length());
    }

    private static void showLengths(String label, String text) {
        System.out.printf(Locale.ROOT,
                "%s: UTF16=%d, codePoints=%d, graphemes=%d%n",
                label, text.length(),
                text.codePointCount(0, text.length()),
                graphemeCount(text));
    }

    public static void main(String[] args) {
        System.out.println("JDK: " + Runtime.version());

        int garayLetter = 0x10D50; // GARAY CAPITAL LETTER A
        int garayDigit = 0x10D40;  // GARAY DIGIT ZERO
        int newEmoji = 0x1FAE9;    // FACE WITH BAGS UNDER EYES
        describe(garayLetter);
        describe(garayDigit);
        describe(newEmoji);

        String digit = textOf(garayDigit);
        System.out.println("Garay zero numeric value = "
                + Character.digit(garayDigit, 10));
        System.out.println("Garay script regex = "
                + Pattern.compile("\\p{IsGaray}")
                        .matcher(textOf(garayLetter)).matches());
        System.out.println("ASCII-only \\d = "
                + Pattern.compile("\\d").matcher(digit).matches());
        System.out.println("Unicode \\d = "
                + Pattern.compile("\\d", Pattern.UNICODE_CHARACTER_CLASS)
                        .matcher(digit).matches());
        System.out.println("New emoji property = "
                + Pattern.compile("\\p{IsEmoji}")
                        .matcher(textOf(newEmoji)).matches());

        showLengths("e + combining accent", "e\u0301");
        showLengths("Vietnam flag", "🇻🇳");
        showLengths("woman technologist", "👩‍💻");
        showLengths("new Unicode 16 emoji", textOf(newEmoji));

        String composed = "café";
        String decomposed = "cafe\u0301";
        System.out.println("Raw equals = "
                + composed.equals(decomposed));
        System.out.println("NFC equals = "
                + Normalizer.normalize(composed, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(
                        decomposed, Normalizer.Form.NFC)));

        String mixed = "item=" + textOf(garayLetter) + "-42";
        Bidi bidi = new Bidi(mixed, Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT);
        System.out.println("Bidi mixed = " + bidi.isMixed());
        System.out.println("Bidi runs = " + bidi.getRunCount());
    }
}
```

**Compile and run with JDK 24:**

```bash
java -version
javac -version
javac --release 24 UnicodeUpgradeAudit.java
java UnicodeUpgradeAudit
```

On Windows PowerShell, run each command individually without line-continuation syntax. When using **JDK 25**:

```bash
javac --release 25 UnicodeUpgradeAudit.java
java UnicodeUpgradeAudit
```

When using JDK 26 or 27, compile with `--release 26`/`--release 27` respectively **if the installed JDK has that compiler version**; you do not have to recompile source to test a `.class` file built on Java 24 on a newer runtime, as long as the APIs are present.

### Selected Expected Output Lines on **JDK 24**

```text
Garay zero numeric value = 0
Garay script regex = true
ASCII-only \d = false
Unicode \d = true
New emoji property = true
e + combining accent: UTF16=2, codePoints=2, graphemes=1
Vietnam flag: UTF16=4, codePoints=2, graphemes=1
woman technologist: UTF16=5, codePoints=3, graphemes=1
new Unicode 16 emoji: UTF16=2, codePoints=1, graphemes=1
Raw equals = false
NFC equals = true
```

**These are expected outputs from the APIs and Unicode 16.0 data**, not a live execution log. The `Bidi mixed`/`Bidi runs`, Unicode name, and runtime version lines are still printed, though the example avoids pinning them to one fixed output string to prevent environment formatting dependencies.

**Why does the code not call `Character.isLetter(char)`?** For code points outside the BMP, `charAt(0)` holds only half of a surrogate pair. Use `int codePoint` with `Character`, and `String.codePoints()`/`offsetByCodePoints` to traverse/slice strings without splitting a code point.

## 7. Unicode Normalization: `Normalizer` and `NFC/NFD/NFKC/NFKD`

Unicode can represent the same text using multiple canonically equivalent code point sequences:

```text
"café"  : c a f é      (U+00E9)
"café" : c a f e ◌́  (U+0065 U+0301)

String.equals()      → false
Normalizer NFC       → same canonical form → true
```

`java.text.Normalizer` provides:

| Form | Meaning | When to use? |
| --- | --- | --- |
| **NFC** | Canonical decomposition, then **canonical composition** | Common Unicode storage/interchange form; sensible for consistent search and comparison per system policy. |
| **NFD** | Canonical decomposition | Analyzing diacritics/combining marks when algorithms require it. |
| **NFKC** | Compatibility decomposition then composition | Only when policy **permits folding** compatibility characters; may alter presentational meaning. |
| **NFKD** | Compatibility decomposition | Used in specialized processing pipelines with clear specifications, not blindly for text storage. |

**For usernames and Vietnamese text**, enforce a consistent **normalization policy** at ingestion and search time, testing accented strings in both NFC and NFD. Do not normalize only half the data after already storing byte-compared records that appear distinct.

```java
import java.text.Normalizer;

String raw = "cafe\u0301";
String nfc = Normalizer.normalize(raw, Normalizer.Form.NFC);

boolean alreadyNfc = Normalizer.isNormalized(
        nfc, Normalizer.Form.NFC); // true

System.out.println("café".equals(nfc)); // true
```

**Do not confuse normalization with other concepts:** NFC does **not** strip accents, does **not** map all lookalike characters to the same letter, and does **not** replace case folding or anti-spoofing (*confusables*) checks. NFKC is stronger with compatibility folding, so use it only when **the protocol or policy** specifies it. Never silently change the normalization policy of **passwords, digital signatures, HMAC inputs, or existing identifier keys**, as doing so can alter hashes/keys.

### Why Can a Unicode Update Affect Normalization?

JDK 24 updates UAX #15 data to cover characters added in Unicode 16.0. However, Unicode maintains a **Normalization Stability** policy, so do not assume **all old strings** will spontaneously change their NFC form upon a JDK upgrade. Investigation should focus on **newly added characters**, new combinations, or other pipeline components (case mapping, tokenization, sorting). Test with **actual system-stored strings** rather than reasoning broadly from version numbers.

## 8. Casing Classification and Locale

`Character.toLowerCase(int)` returns a **single code point**, so it cannot cover all case conversions requiring **multiple code points** or locale sensitivity. `String.toLowerCase(Locale)`/`toUpperCase(Locale)` supports **context-sensitive and locale-sensitive mappings**, making it more suitable when transforming natural-language strings.

```java
import java.util.Locale;

String input = "I";
System.out.println(input.toLowerCase(Locale.ROOT));    // i
System.out.println(input.toLowerCase(
        Locale.forLanguageTag("tr")));                  // ı
```

**In Java**, avoid calling the **zero-argument** `toLowerCase()` to build storage keys or stable identifiers, because that overload uses the **process's default locale**, which can differ across CI, production, and user devices. If the goal is a language-independent technical key, `Locale.ROOT` is a baseline choice, though systems still need **normalization, multi-character Unicode case-folding handling, script rules, and a security profile**.

**Especially during Unicode upgrades:** new scripts bring uppercase/lowercase letters recognized by `Character` and `String`. Consequently, a `Character.isLetter` identifier check or case conversion may accept or transform code points previously classified as `UNASSIGNED`.

## 9. Bidirectional Text Handling with `Bidi` and New Scripts

**Garay** is a new script written **right-to-left (RTL)**. When an application embeds an RTL name, ID, or snippet inside Vietnamese/English (LTR) text, the **visual display order** does not always match the logical code point storage order.

`java.text.Bidi` applies the **Unicode Bidirectional Algorithm (UAX #9)** to analyze *bidi runs*:

```java
import java.text.Bidi;

String rtlPart = new String(Character.toChars(0x10D50));
String line = "Code: " + rtlPart + " 123";
Bidi bidi = new Bidi(line, Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT);
System.out.println("mixed = " + bidi.isMixed());
System.out.println("runCount = " + bidi.getRunCount());
```

**Do not use `new StringBuilder(text).reverse()` to "fix" RTL display.** Bidi determines **presentation order**, while data retains logical storage order. Real UIs also require shaping engines, fonts, layout, and UI framework bidi rules. Java `Bidi` is **not a complete solution for glyph rendering or defending against Unicode bidi attacks in logs/terminals**.

**When handling multi-script input/logs:** inspect bidi control characters, apply appropriate escaping, and restrict formatting in input fields; do not allow Unicode bidi controls to manipulate critical UIs unchecked. This is a **display security** concern that cannot be solved by banning all RTL characters.

## 10. Changing the Unicode Version Can Alter Validation and Security

A classic example:

```java
boolean valid = userInput.codePoints()
        .allMatch(Character::isLetter);
```

On JDK 23, Garay `U+10D50` is an unassigned code point and is **not** accepted by `Character.isLetter`. On JDK 24, that code point becomes a valid uppercase letter in Unicode 16.0. Hence, **the same input** can flip from `false` to `true` when upgrading the JDK, even though no code changed.

### Do Not Rely on "Defined Unicode Letters" as the Sole Security Policy

| Concern | Risk of using only `Character.isLetter`/`\p{L}` | Safer Design |
| --- | --- | --- |
| **Usernames / account IDs** | Allowed character set silently expands with Unicode updates | Define a versioned **identifier profile**; test scripts, normalization, and confusables. |
| **Filenames / paths** | NFC/NFD strings can look identical yet have different bytes | Pick a canonical form, use filesystem APIs, and check path traversal independently. |
| **Tokens / protocol identifiers** | Parsers accidentally accept digits/letters from new scripts | For ASCII protocols, enforce an **explicit ASCII allowlist**. |
| **Search / indexing** | New terms recognized differently, segmentation shifts | Reindex as needed; test sample queries before/after JDK upgrade. |
| **Authorization / policy strings** | Discrepancies across services/JDK versions create inconsistencies | Use canonical representations and versioned validation everywhere. |
| **RTL / emoji display** | UI/logs misread direction or split graphemes | Test bidi, grapheme clusters, escaping, and font fallback. |

**`Character.isJavaIdentifierStart(int)` is not a username validation API.** A code point valid for naming **Java variables** is not necessarily appropriate for account names, filenames, URLs, or business codes. Profiles such as **Unicode UAX #31** (identifiers) and **UTS #39** (security/confusables) can inform design, but constraints must match the actual use case.

### Do Not Blindly "Switch Every `\d` to Unicode" or "Add `(?U)` to Every Regex"

Formats such as **JSON numbers**, IPv4, many network protocols, and order codes specify **ASCII digits**. If `UNICODE_CHARACTER_CLASS` is enabled indiscriminately, a parser could begin accepting Garay or other script digits even though the format forbids them. Practical rule:

- **ASCII protocols**: use `[0-9]`, `[A-Za-z]`, or a spec-compliant `Pattern`.
- **Natural language**: consider `\p{L}`, `\p{Nd}`, and grapheme/locale segmentation.
- **Security identifiers**: enforce a **dedicated policy, version bounds, normalization, script-mixing rules**, and confusable test cases instead of relying on generic `isLetter`.
- **Regexes must parse on the minimum JDK**: Unicode 16's `\p{IsGaray}` is not portable down to JDK 23.

## 11. Test Plan for Applications Upgrading Java 23 → 24 or 25 → 26

### 11.1. Build a Data and Expectation Matrix

| Test Case | JDK 23 / Unicode 15.1 | JDK 24–25 / Unicode 16 | JDK 26–27 / Unicode 17 |
| --- | --- | --- | --- |
| `Character.isDefined(0x10D50)` | **false** | **true** | **true** |
| `Character.isLetter(0x10D50)` | **false** | **true** | **true** |
| `Character.isDigit(0x10D40)` | **false** | **true** | **true** |
| `Character.isEmoji(0x1FAE9)` | **false** | **true** | **true** |
| Regex `\p{IsGaray}` | Script absent; regex may be **invalid** | **Valid** | **Valid** |
| New **Tolong Siki** code points in Unicode 17 | **Unassigned** | **Unassigned** | **Assigned** |
| NFC of common Vietnamese strings | Needs regression tests on real data | No change assumed; **test** | No change assumed; **test** |
| `\X` with ZWJ emoji / combining marks | Test segmentation | Test segmentation | Test segmentation |

**Do not treat the table above as an exhaustive changelog.** Unicode changes must be evaluated per property/code point and per product data field. New code points in Java 26, including new scripts, can change validation/indexing outputs yet again.

### 11.2. Separate Standard Library Tests from Product Data Tests

1. **Version audit**: run `java -version` in staging/prod. Confirm the Unicode table from the release's `Character` Javadoc.
2. **Golden data**: maintain a corpus of NFC/NFD strings, accented Vietnamese text, multi-script digits, emoji, ZWJ sequences, RTL text, and unassigned characters.
3. **API classification**: log `isDefined`, `getType`, `UnicodeScript`, `isLetter`, `isDigit`, and `isEmoji` on **code points**.
4. **Regex tests**: explicitly test `[0-9]`, `\\d`, `\\p{Nd}`, `\\p{L}`, `\\X`, and the `UNICODE_CHARACTER_CLASS` flag.
5. **Normalization**: ensure the app's NFC/NFKC rules are consistent across **ingestion, storage, and comparison**.
6. **UI / locale tests**: test grapheme/RTL rendering, length counting, line wrapping, search/highlighting, sorting, and case conversion.
7. **Security / data migration**: check usernames, identifier allowlists, filenames, tokens, confusables, case-folding/normalization, and contracts across microservices.
8. **Regression/rollout**: run the exact same data on both old and new runtimes, separating **expected** changes from **unexpected** ones before canary/reindexing.

### 11.3. Avoid Two Common Testing Fallacies

- **Same Java source, different Unicode data** can yield different outputs. `javac --release 23` does **not** force a Java 26 JVM to use Unicode 15.1. `--release` only controls the compile-time API/bytecode target, not the runtime Unicode database.
- A newer font or OS may render a new glyph even while **the JDK still uses older Unicode data**. **Being able to display it** does not prove `Character.isDefined` changed, or vice versa.

## 12. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Character.isLetter` begins accepting previously rejected input | Unicode 16/17 assigned a new code point | Version your input policy; do not use a single `isLetter` check for everything. |
| `Character.isDigit` accepts unfamiliar digits | New Unicode decimal digits exist | If the protocol is ASCII-only, restrict to `[0-9]`; for Unicode numbers, design explicit parsing. |
| `String.length()` reports 2 for an emoji | Emoji is outside BMP; UTF-16 uses two code units | Use `codePointCount` or grapheme segmentation depending on the goal. |
| Slicing with `substring(0, 1)` produces a broken character | Split inside a surrogate pair | Use `offsetByCodePoints` or slice along `\\X`. |
| One accented letter counts as two | Base letter + combining mark is 2 code points | Use grapheme clusters for UI input length. |
| Regex `\\p{IsGaray}` throws an error on older JDKs | JDK does not know the Garay script yet | Require JDK 24+ minimum runtime or adjust versioned allowlists. |
| Regex `\\d` does not match `U+10D40` | Default `\\d` is ASCII-only | Use `\\p{Nd}` or `UNICODE_CHARACTER_CLASS` if policy permits Unicode digits. |
| `Normalizer.NFC` does not strip accents | NFC is **not** accent removal / transliteration | Pick a dedicated accent-insensitive search strategy when required. |
| Two visually identical strings fail `equals` | Differing Unicode normalization, variation selector, or confusable | Inspect code points and normalization policy; do not assume NFKC fixes everything. |
| New emoji renders as a box | Font/UI lacks the glyph | Update font/rendering; do not blame `Character`. |
| Using `StringBuilder.reverse` scrambles RTL text | Confusing logical order with visual order | Use `Bidi`/UI text renderer per UAX #9. |
| Upgrading Java 25 → 26 changes search results | Unicode 16 → 17 affected classification/segmentation | Test golden datasets, consider reindexing, and verify locale settings. |
| Assuming `--release 24` freezes Unicode 16 on JDK 27 | `--release` only applies to compile target | Manage runtime and Unicode-dependent behavior with tests and policies. |

## 13. Self-Check Exercises

1. **Versions:** Which Unicode version do Java 24 and 25 use? **16.0**. Java 26 and 27? **17.0**, per each release's `Character` documentation.
2. **Garay:** Why does `Character.isLetter(0x10D50)` change from `false` in Java 23 to `true` in Java 24? Because **Unicode 16 assigns this code point as a Garay uppercase letter**.
3. **Digit:** `Character.isDigit(0x10D40)` is `true` in Java 24 while `Pattern.compile("\\d")` does not match — is this a contradiction? **No**; `\\d` defaults to ASCII, whereas `Character` checks Unicode decimal digits.
4. **Sequences:** Why does `"👩‍💻"` consist of three code points yet only one `\\X` match? Because it is **one extended grapheme cluster** joined by ZWJ.
5. **Normalization:** Does `Normalizer.normalize(x, NFC)` always remove Vietnamese diacritics? **No**; NFC performs canonical composition/decomposition, not diacritic removal.
6. **Locale:** Why is `"I".toLowerCase()` unsuitable for normalizing identifiers across machines? It depends on the **default locale**; use an explicit locale/policy.
7. **Security:** If username validation allows any `Character.isLetter`, can upgrading the JDK expand the accepted character set? **Yes**; use a **versioned policy and appropriate profile**.
8. **UI:** Does a font rendering a new emoji imply the runtime updated its Unicode database? **No**; font rendering and `Character` are separate layers.
9. **Bidi:** Should `reverse()` be used on RTL Garay strings? **No**; proper bidi algorithms and UI renderers are required.

### Pre-Upgrade JDK Checklist

- [ ] Verify the Unicode version **for the actual runtime JDK**, not the Unicode Consortium release date or OS version.
- [ ] Test new code points (Garay `U+10D50`, Garay digit `U+10D40`, emoji `U+1FAE9`) using **`int` overloads**.
- [ ] Distinguish **UTF-16 length**, **code point count**, and **grapheme count**.
- [ ] Deliberately choose ASCII vs. Unicode regexes: `[0-9]`, `\\p{Nd}`, `\\p{L}`, `\\X`.
- [ ] Ensure normalization and case conversion use explicit policies and `Locale`.
- [ ] Test bidi handling, fonts, and emoji rendering.
- [ ] Audit validation, search indexes, identifiers, and microservices running different JDK versions.
- [ ] Never allow a Unicode update to silently alter authentication/authorization policies.
- [ ] Run golden test suites on both pre- and post-upgrade JDKs and triage every difference.

## Official and Still-Applicable Documentation

1. [Oracle — Consolidated JDK 24 Release Notes, **Support for Unicode 16.0** (JDK-8319993)](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): 5,185 new characters, seven scripts, and UAX #9/#15/#29 updates.
2. [Oracle — Java SE 24 `Character`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Character.html): Unicode 16.0, Unicode code point/UTF-16, letter/digit/emoji properties, `UnicodeScript`.
3. [Oracle — Java SE 24 `Pattern`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/regex/Pattern.html): `\\p{...}`, `\\d`/`UNICODE_CHARACTER_CLASS`, `\\X`, and `\\b{g}`.
4. [Oracle — Java SE 24 `Normalizer`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/text/Normalizer.html): NFC/NFD/NFKC/NFKD and UAX #15.
5. [Oracle — Java SE 24 `Bidi`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/text/Bidi.html): UAX #9 bidirectional text algorithm.
6. [Oracle — JDK 26 Release Notes, **Support for Unicode 17.0** (JDK-8346944)](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): 4,803 new characters, four new scripts.
7. [Oracle — Java SE 27 `Character`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html): verifies Java 27 is based on Unicode 17.0.
8. [Unicode Consortium — Unicode 16.0.0](https://www.unicode.org/versions/Unicode16.0.0/): release details, Garay, and new scripts.
9. [Unicode Consortium — Garay NamesList](https://unicode.org/charts/nameslist/n_10D40.html): verifies `U+10D40` Garay digit zero and `U+10D50` Garay capital letter A.
10. [Unicode Consortium — UAX #29: Unicode Text Segmentation](https://www.unicode.org/reports/tr29/), [UAX #15: Unicode Normalization Forms](https://www.unicode.org/reports/tr15/), [UAX #9: Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/): technical rules that remain applicable on newer Unicode versions.
11. [Unicode Consortium — UTS #39: Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/) and [UAX #31: Unicode Identifiers and Syntax](https://www.unicode.org/reports/tr31/): references when designing validation/identifier policies; do not replace application requirements.
12. [Oracle — Java SE 24 `String`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/String.html): `length`, `codePointCount`, `codePoints`, and unpaired surrogate handling.
