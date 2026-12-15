# Unicode 16.0 in `Character`, Text Normalization, and Regular Expressions

> **Update Scope — 2026-11-29.** **JDK 24** upgrades `java.lang.Character` Unicode data to **Unicode 16.0**. **JDK 25 LTS** still uses **16.0**, whereas **JDK 26 and JDK 27** have upgraded to **Unicode 17.0**. Therefore, you must not state "Unicode 16.0 is the latest Unicode version in Java today." The APIs `Character`, `String.codePoints()`, `java.text.Normalizer`, and `java.util.regex.Pattern` continue to be supported on current JDKs; **only the character data, properties, and Unicode rules may change across JDK releases**. This is an **official** feature, not preview, requiring no `--enable-preview`. The content focuses on knowledge that remains applicable when writing Java 24–27 and upgrading multilingual applications.

## 1. What Did Unicode 16.0 Change in Java 24?

Unicode is a standard describing **code points**, character names and properties, text representation, and rules such as **normalization**, **bidirectional text**, and **grapheme segmentation**. Given the exact same Unicode string, different Java versions can have **different** knowledge about newly assigned code points, what letter/digit/symbol category they belong to, which script they belong to, and how regular expressions match them.

According to [Oracle JDK 24 Release Notes — Support for Unicode 16.0](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) and [Unicode Consortium — Unicode 16.0](https://www.unicode.org/versions/Unicode16.0.0/):

- **Unicode 16.0 adds 5,185 characters**, bringing the total assigned characters at release to **154,998**.
- Adds **7 new scripts**: **Garay, Gurung Khema, Kirat Rai, Ol Onal, Sunuwar, Todhri**, and **Tulu-Tigalari**.
- Updates the **Unicode Character Database** (UCD): affecting `Character.isDefined`, `isLetter`, `getType`, `getName`, `UnicodeScript`, and many property lookup methods.
- Updates data for **`java.text.Normalizer`** (Unicode Standard Annex #15), **`java.text.Bidi`** (#9), and **`java.util.regex`** (especially extended grapheme clusters per #29).
- Changing Unicode data can cause **the exact same version of application code** to produce different results between older and newer JVMs, even without modifying source code or regexes.

### Version Milestones to Remember

| Java/JDK | Unicode version supported by `Character` | Status/Significance |
|---|---|---|
| **JDK 21 LTS** | **15.0** | Reference baseline when upgrading an older LTS app; lacks characters assigned afterward. |
| **JDK 22–23** | **15.1** | Intermediate releases, not a recommended baseline for new apps. |
| **JDK 24** | **16.0** | First Java release supporting Unicode 16.0. |
| **JDK 25 LTS** | **16.0** | Suitable LTS baseline to test Unicode 16.0 examples. |
| **JDK 26** | **17.0** | Upgrades Unicode data again, adding new scripts/characters. |
| **JDK 27** | **17.0** | Unicode 17.0 remains the `Character` data of Java 27. |

**Do not confuse:** `javac --release 25` restricts **the API and class-file target** at compile time, **it does not lock the Unicode data version at runtime**. A class compiled with `--release 25`, running on JDK 27, still uses **Unicode 17.0** from the JDK 27 JVM for `Character`, `Pattern`, and `Normalizer`. For consistent results across nodes, test on the **actual runtime** and standardize data conventions.

### Production Impact

- **Search/usernames:** recognizing additional letters and scripts can change validation results, search tokenization, and sorting/indexing.
- **Regular expressions:** `\p{L}`, `\p{IsGaray}`, `\w` in Unicode mode, or `\X` can match different character sets/boundaries depending on the version.
- **Vietnamese text:** the same accented letter can appear as a **precomposed character** or as **base character + combining marks**; consistent normalization is required.
- **Multilingual UIs:** never count or slice text based on the assumption "one `char` equals one user-perceived character."
- **Input security:** the addition of new characters/scripts does not mean all of them should be allowed in usernames, paths, domains, or identifiers; clear policies and spoofing tests are needed.

## 2. Three Different Units: `char`, Unicode Code Point, Grapheme Cluster

Java stores `String` as **UTF-16 code units**. With just one character outside the **Basic Multilingual Plane (BMP)**, counting via `String.length()` already differs from the number of Unicode code points. With accented letters, emoji, and complex sequences, **the code point count may also differ from the number of user-perceived characters**.

| Unit | Perspective | Applicable Java API | Example |
|---|---|---|---|
| **UTF-16 code unit** | 16-bit `char` unit. | `String.length()`, `charAt(i)`. | A character outside the BMP = **two** `char`s (surrogate pair). |
| **Unicode code point** | Value `U+0000...U+10FFFF` (with **Unicode scalar values** excluding surrogates). | `codePointAt`, `codePoints()`, `codePointCount`, `Character.isLetter(int)`. | Garay `U+10D50` = **one** code point, but two `char`s. |
| **Extended grapheme cluster** | Text unit typically perceived by users as a single character. | `Pattern.compile("\\X")` in **Java source**; actual regex is `\X`. | `a` + combining acute accent = **two** code points, but **one** grapheme cluster. |

### Two Concrete Examples

```text
String A: Garay character U+10D50
    UTF-16 char units : 2
    Unicode codepoints: 1
    Grapheme clusters : 1

String B: "a" + U+0301 COMBINING ACUTE ACCENT
    UTF-16 char units : 2
    Unicode codepoints: 2
    Grapheme clusters : 1
```

**Rule of thumb:** use `char` for low-level UTF-16 processing, use **`int codePoint`** for Unicode properties, and use **grapheme segmentation** for deleting/selecting/slicing user-perceived characters. A grapheme **does not equal display width**: a grapheme may occupy one or more terminal columns depending on the font and renderer.

### Watch Out for Invalid Surrogates

A Java `String` can contain an **unpaired surrogate** (a lone `char` in `U+D800...U+DFFF`). `String.codePoints()` yields that lone surrogate value rather than silently fixing the data. `Character.isValidCodePoint(cp)` only checks the range **0..0x10FFFF**, **it does not** exclude surrogate code points; checking for a valid Unicode scalar value requires excluding them explicitly:

```java
static boolean isUnicodeScalar(int cp) {
    return Character.isValidCodePoint(cp)
            && !(cp >= Character.MIN_SURROGATE
                    && cp <= Character.MAX_SURROGATE);
}
```

This is useful at API or parser boundaries, especially when input has not been properly decoded/validated. **UTF-8 decoding and Unicode normalization are two separate steps**: normalization does not fix invalid UTF-8 byte sequences.

## 3. Using `Character` to Recognize New Characters from Unicode 16.0

A specific code point added in Unicode 16.0 is **U+10D50 — GARAY CAPITAL LETTER A**, belonging to the `GARAY` script. Because it is greater than `U+FFFF`, it cannot fit in a single `char`.

### 3.1. Complete Java Example

Create the file **`UnicodeCharacterDemo.java`**:

```java
import java.util.Locale;

public final class UnicodeCharacterDemo {
    public static void main(String[] args) {
        int codePoint = 0x10D50; // GARAY CAPITAL LETTER A (Unicode 16.0)
        String garay = new String(Character.toChars(codePoint));

        System.out.printf(Locale.ROOT,
                "U+%05X, name=%s%n",
                codePoint, Character.getName(codePoint));
        System.out.println("Script: "
                + Character.UnicodeScript.of(codePoint));
        System.out.println("Assigned: " + Character.isDefined(codePoint));
        System.out.println("Letter: " + Character.isLetter(codePoint));
        System.out.println("Uppercase: " + Character.isUpperCase(codePoint));

        System.out.println("UTF-16 units: " + garay.length());
        System.out.println("Code points: "
                + garay.codePointCount(0, garay.length()));

        // Each element in the stream is an int code point, not a char.
        garay.codePoints().forEach(cp ->
                System.out.printf(Locale.ROOT,
                        "Codepoint=U+%05X%n", cp));

        if (Character.UnicodeScript.of(codePoint)
                != Character.UnicodeScript.GARAY) {
            throw new AssertionError("Garay script not recognized");
        }
    }
}
```

**Bash (Linux/macOS) or PowerShell (Windows):**

```bash
java -version
javac --release 25 UnicodeCharacterDemo.java
java UnicodeCharacterDemo
```

Expected output on **JDK 25–27**:

```text
U+10D50, name=GARAY CAPITAL LETTER A
Script: GARAY
Assigned: true
Letter: true
Uppercase: true
UTF-16 units: 2
Code points: 1
Codepoint=U+10D50
```

**Do not judge test success by whether the console renders the glyph:** your font/terminal might not support Garay even when `Character` recognizes it properly. On JDK 21 (Unicode 15.0), Unicode 16.0 is not yet integrated so the same code point can be seen as unassigned/unknown; furthermore, **the constant `UnicodeScript.GARAY` does not exist on that baseline**, which is why the example is compiled with `--release 25`.

### 3.2. Choosing Between `char` and `int` Overloads

| Operation | Should use | Why |
|---|---|---|
| Check any code point | `Character.isLetter(int cp)` | Supports characters outside the BMP. |
| Get Unicode script | `Character.UnicodeScript.of(int cp)` | Based on runtime UCD data. |
| Get Unicode category | `Character.getType(int cp)` | Returns `UPPERCASE_LETTER`, `NON_SPACING_MARK`, `DECIMAL_DIGIT_NUMBER`, etc. |
| Get Unicode name | `Character.getName(int cp)` | Useful for diagnostics, not an identity verification mechanism. |
| Create a string from a code point | `new String(Character.toChars(cp))` | Works for both BMP and supplementary characters. |
| Count code points in a `String` | `s.codePointCount(0, s.length())` | Differs from `length()` when surrogate pairs are present. |
| Iterate string properties | `s.codePoints().allMatch(Character::isLetter)` | Avoids splitting supplementary characters; remember combining marks are **not letters**. |

**Do not use `Character.isLetter(s.charAt(i))` to validate all languages**: you may inspect half of a surrogate pair and draw the wrong conclusion. Also do not treat `Character.isDefined` as a rule meaning "allowed in usernames": it only reflects Unicode data, not the security or business validity of an identifier.

## 4. What Is Text Normalization, and Why Does It Matter for Vietnamese?

A visually identical character can be represented in Unicode by multiple **canonically equivalent** code point sequences. In Vietnamese, this happens frequently with accented letters:

```text
Sequence 1: "má"
  U+006D LATIN SMALL LETTER M
  U+00E1 LATIN SMALL LETTER A WITH ACUTE

Sequence 2: "má" (m + a + combining acute)
  U+006D LATIN SMALL LETTER M
  U+0061 LATIN SMALL LETTER A
  U+0301 COMBINING ACUTE ACCENT

Visual display: usually identical
String.equals(): different before normalization
Normalized to NFC: identical
```

**`String.equals` compares raw UTF-16 contents** and does not automatically apply Unicode canonical equivalence. This creates bugs in logins, lookups, cache keys, deduplication, text search, or name-matching APIs when one system sends NFC input and another generates NFD.

Java provides **`java.text.Normalizer`** along with the four forms defined by [Unicode Standard Annex #15](https://www.unicode.org/reports/tr15/). This API has existed for a long time and **remains the current standard API** on JDK 25/27. Java 24 only **updated the Unicode data/rules** it uses — it did not add a new `Normalizer` class.

### 4.1. The Four Normalization Forms

| Form | Full Name | Purpose | Notes |
|---|---|---|---|
| **NFC** | Canonical Decomposition followed by Composition | Canonically equivalent sequences are brought to an appropriately composed form. | Usually suitable as the **text interchange/storage form** when a system has no special policy. |
| **NFD** | Canonical Decomposition | Decomposes precomposed characters into base character + combining marks where mappings exist. | Useful for analyzing diacritics, though marks must be preserved if keeping original content. |
| **NFKC** | Compatibility Decomposition followed by Composition | Beyond canonical, also merges many compatibility characters. | **Can erase stylistic/typographic distinctions**; use only if business rules require it. |
| **NFKD** | Compatibility Decomposition | Decomposes both canonical and compatibility mappings. | Suitable for specialized processing pipelines, **not a default for arbitrary data**. |

For example, **LATIN SMALL LIGATURE FI** `U+FB01` has a compatibility decomposition into two characters `"fi"`: **NFKC/NFKD** converts it, while **NFC/NFD** keeps them distinct. Do not treat converting from NFC to NFKC as a "lossless operation."

### 4.2. Java APIs to Use

```java
import java.text.Normalizer;

String original = "ma\u0301"; // m + a + COMBINING ACUTE ACCENT
String normalized = Normalizer.normalize(
        original, Normalizer.Form.NFC);
boolean alreadyNfc = Normalizer.isNormalized(
        original, Normalizer.Form.NFC);
```

`Normalizer.normalize(CharSequence, Form)` returns a `String`; `isNormalized` checks the selected form without manually comparing against a normalized copy. **Neither method mutates the source data in place.**

### 4.3. Practical Rules for Production

1. **Choose a normalization form by data type**: e.g., use NFC for display names/general text when canonical comparison is needed.
2. **Apply at the appropriate boundary**: at input ingestion, before comparison, or before generating a search index; ensure services share the same rule.
3. **Retain a separate display copy if business requires it**: the search/canonical key need not be the exact original string the user expects to see.
4. **Do not arbitrarily alter passwords/character keys during migration**: password authentication, cryptographic signatures, and protocol-specific strings must follow their own canonical format; suddenly changing normalization can alter hashed/signed bytes.
5. **Do not strip combining marks to "normalize"**: NFD and removing `\p{M}` are two different operations; stripping diacritics can change the meaning of words in many languages.

## 5. Complete Example: NFC, NFD, NFKC, and Vietnamese Data

Create the file **`UnicodeNormalizationDemo.java`**:

```java
import java.text.Normalizer;
import java.text.Normalizer.Form;

public final class UnicodeNormalizationDemo {
    public static void main(String[] args) {
        String composed = "má";    // U+006D U+00E1
        String decomposed = "ma\u0301"; // U+006D U+0061 U+0301

        System.out.println("Raw equals: "
                + composed.equals(decomposed));

        String cNfc = Normalizer.normalize(composed, Form.NFC);
        String dNfc = Normalizer.normalize(decomposed, Form.NFC);
        System.out.println("NFC equals: " + cNfc.equals(dNfc));
        System.out.println("NFC codepoints: "
                + dNfc.codePointCount(0, dNfc.length()));

        String cNfd = Normalizer.normalize(composed, Form.NFD);
        System.out.println("NFD codepoints: "
                + cNfd.codePointCount(0, cNfd.length()));
        System.out.println("Input already NFC: "
                + Normalizer.isNormalized(decomposed, Form.NFC));

        // Compatibility mapping is not canonical mapping.
        String ligature = "\uFB01";  // LATIN SMALL LIGATURE FI
        String nfcLigature = Normalizer.normalize(ligature, Form.NFC);
        String nfkcLigature = Normalizer.normalize(ligature, Form.NFKC);
        System.out.println("NFC ligature equals fi: "
                + nfcLigature.equals("fi"));
        System.out.println("NFKC ligature equals fi: "
                + nfkcLigature.equals("fi"));

        if (composed.equals(decomposed)
                || !cNfc.equals(dNfc)
                || !"fi".equals(nfkcLigature)) {
            throw new AssertionError("Normalization result mismatch");
        }
    }
}
```

Run **the same source** on JDK 25/27:

```bash
javac --release 25 UnicodeNormalizationDemo.java
java UnicodeNormalizationDemo
```

Expected output:

```text
Raw equals: false
NFC equals: true
NFC codepoints: 2
NFD codepoints: 3
Input already NFC: false
NFC ligature equals fi: false
NFKC ligature equals fi: true
```

**Why is `NFC codepoints = 2` while `NFD codepoints = 3`?** `"má"` consists of `m` and precomposed `á`; under canonical decomposition, `á` becomes `a + ◌́`. Both forms represent the same canonical content, yet have different code point counts.

### 5.1. What `Normalizer` Does Not Solve

`Normalizer` does **not**:

- Determine whether two usernames are **linguistically equal** in every case: `Locale`, case folding, collation, and business rules are separate issues.
- Strip all lookalike (*confusable*) characters, zero-width characters, or bidi controls.
- Convert accented/cased text to "accent-free/case-insensitive" form.
- Guarantee text after normalization has a fixed display length.
- Fix UTF-8 errors, unpaired surrogates, or code points outside the application's contract.
- Replace validating usernames/filenames/URLs/hosts against their dedicated specifications.

For **password authentication**, follow the normalization/encoding policy of the chosen protocol and password hashing scheme; switching a `String` to NFC at login without migrating existing password verifiers can **lock users out**.

## 6. Normalizing Before Comparison, Indexing, and Searching

Suppose a system stores Vietnamese document names from multiple devices. Two versions use combining marks differently, so raw string search misses matches.

### Suggested Pipeline for Canonical Comparison

```text
Input UTF-8 / database text
        |
        v
Valid decoding (UTF-8 decoder / API boundary)
        |
        v
Validate data rules (length, codepoints, control chars, policy)
        |
        v
Normalizer.normalize(text, NFC)
        |
        +------> Store original/display text if product requires it
        |
        +------> Canonical/search representation
                        |
                        v
             Compare/index/query with same rules
```

Application example:

```java
import java.text.Normalizer;
import java.util.Locale;

static String canonicalSearchKey(String input) {
    if (input == null) {
        throw new IllegalArgumentException("Missing text");
    }
    String nfc = Normalizer.normalize(input, Normalizer.Form.NFC);
    return nfc.toLowerCase(Locale.ROOT);
}
```

This is a **snippet** for a **search key** when a product intentionally chooses simple comparison, not a Unicode **full case folding** solution or global identity rule. `Locale.ROOT` avoids depending on the **server's default locale**, yet it may still differ from a database collation or language-specific user expectation.

**Transform order is also part of the data contract**: if multiple services use `NFC → lowercase`, standardize the pipeline (and consider re-normalizing to NFC after transforms when required by the design), and maintain test vectors alongside schema/version. Never assume `equalsIgnoreCase` or `toLowerCase(Locale.ROOT)` performs full case folding for every language. When meaningful locale-aware sorting is needed, consult `java.text.Collator` with explicit locale and strength configuration, not raw code point comparison.

### When Is NFKC Appropriate?

**NFKC** can help search problems that want compatibility characters folded together, but **should not be silently applied to original stored data**. For instance, ligature `ﬁ` and `fi` merge under NFKC, altering the original text; mathematical symbols or typographic variants can also collapse together. For **secure identifiers**, you need a dedicated *profile* referencing Unicode UAX #31/#39 or an application standard; do not treat NFKC as sufficient anti-spoofing.

To update an existing database, check for **unique collisions** where two previously distinct strings share the same canonical form after migration. Do not place a new unique constraint on a normalized key before resolving duplicates and planning rollback.

## 7. Unicode Regular Expressions in `java.util.regex.Pattern`

`Pattern` is Java's standard regex API, **not a new JDK 24 API**. However, it relies on **Unicode properties** from `Character` data at runtime; since Java 24 supports Unicode 16.0, newly added characters and scripts can also be classified and matched by Unicode patterns.

### 7.1. Character Class Types

| Java regex | Meaning | Notes |
|---|---|---|
| `\p{L}` | Letters (Unicode General Category = Letter). | Excludes **combining marks**; NFD can cause `\p{L}+` not to match what reads as a single word. |
| `\p{M}` | Combining marks: Mn, Mc, Me. | Do not allow arbitrary sequences of marks in usernames/security identifiers. |
| `\p{Nd}` | Decimal digit characters, not just `0-9`. | Number parsing and business rules must decide whether all Unicode digits are supported. |
| `\p{IsAlphabetic}` | Unicode binary Alphabetic property. | Not necessarily identical to `\p{L}` or `Character.isLetter`. |
| `\p{IsGaray}` / `\p{sc=Garay}` | **Garay Unicode script**, recognized in JDK 24+. | Script property can differ in character membership from a Unicode block. |
| `\p{InGaray}` | Garay Unicode **block**. | A block is a **code range**, not guaranteed that every code point inside is assigned/belongs to the script. |
| `\p{Lu}` / `\p{Ll}` | Uppercase / lowercase letters per General Category. | Not full Unicode case folding. |
| `\p{IsEmoji}` / `\p{IsExtended_Pictographic}` | Unicode emoji-related properties. | Properties apply to **code points**, not proving an entire **emoji sequence** is valid. |
| `\N{GARAY CAPITAL LETTER A}` | Character name escape looked up from Unicode data. | Name only exists on JDKs supporting that code point. |
| `\X` | An **extended grapheme cluster** per Unicode Annex #29. | Use when advancing by user-perceived text units rather than a single `char`. |
| `\b{g}` | An **extended grapheme cluster boundary**. | Different from `\b` — word boundary. |

**Distinguish Script and Block:** `\p{IsGaray}` queries the **Unicode Script property**; `\p{InGaray}` checks whether a code point lies in the **Unicode block**. A block may contain unassigned code points, while a script can span multiple blocks; do not assume the two expressions are always equivalent.

### 7.2. `\w`, `\d`, `\s` Default to ASCII Semantics

In Java `Pattern`, when Unicode character class mode is **not** enabled:

```regex
\w   = [A-Za-z_0-9]
\d   = [0-9]
\s   = [ \t\n\x0B\f\r]
```

That default suits many **ASCII-only** protocols, but does not cover Vietnamese text or Unicode 16.0 scripts. To make predefined character classes use Unicode semantics:

```java
Pattern unicodeWord = Pattern.compile(
        "^\\w+$", Pattern.UNICODE_CHARACTER_CLASS);

// Inline flag equivalent to UNICODE_CHARACTER_CLASS:
Pattern inlineUnicodeWord = Pattern.compile("(?U)^\\w+$");
```

In Java source, **`"\\w"` is a Java String containing the regex `\w`**: the backslash must be escaped. In Markdown tables above, we display the regex directly; when typing into Java source you must write **two backslashes**.

`UNICODE_CHARACTER_CLASS` does not simply mean "allow every code point": `\w` in Unicode mode has a specific definition covering letters/digits, combining marks, connector punctuation, and join controls. It still does **not** automatically produce a **secure identifier policy**. If a protocol demands ASCII-only identifiers, keep the ASCII grammar explicit rather than turning on Unicode mode casually.

### 7.3. `CASE_INSENSITIVE` Differs from `UNICODE_CASE`

For Java regex:

- `Pattern.CASE_INSENSITIVE` / `(?i)`: enables case-insensitive matching; **defaults to ASCII-only case folding**.
- `Pattern.UNICODE_CASE` / `(?u)`: makes case folding **Unicode-aware**, though **`CASE_INSENSITIVE` is still required** to actually turn on case-insensitive matching.
- `Pattern.UNICODE_CHARACTER_CLASS` / `(?U)`: makes predefined and POSIX classes use Unicode properties; **also implicitly enables `UNICODE_CASE`**. For case-insensitive matching, you still need `CASE_INSENSITIVE`/`(?i)`.

Example:

```java
Pattern insensitive = Pattern.compile(
        "^việt$", Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);

boolean match = insensitive.matcher("VIỆT").matches(); // true
```

**Do not** call `toLowerCase()` without a `Locale` when creating comparison keys: it uses the server's **default locale** and can produce different results (for example, Latin scripts involving the letter I). For user-facing search in a specific language, also consider **locale-aware collation**; Unicode-case regex does not replace every language's casing rules.

## 8. Regex and Normalization: Why Not Enable `CANON_EQ` by Default?

`Pattern.CANON_EQ` allows matching **canonically equivalent** strings despite differing representations of combining marks.

```java
String decomposed = "ma\u0301"; // m + a + combining acute
String patternText = "má";      // m + composed á

boolean raw = Pattern.compile(patternText)
        .matcher(decomposed).matches(); // false

boolean canonical = Pattern.compile(
        patternText, Pattern.CANON_EQ)
        .matcher(decomposed).matches(); // true
```

**However, do not use `CANON_EQ` by default for search/validation on untrusted input**: the `Pattern` Javadoc warns it can degrade performance and pose **high memory usage risks**, even `OutOfMemoryError` given enough combining marks. Complex regexes also risk catastrophic backtracking independently of normalization.

**More resilient pattern in most services:**

```java
import java.text.Normalizer;
import java.util.regex.Pattern;

String expected = Normalizer.normalize("má",
        Normalizer.Form.NFC);
String input = Normalizer.normalize("ma\u0301",
        Normalizer.Form.NFC);

boolean equivalent = Pattern.compile(
        Pattern.quote(expected)).matcher(input).matches(); // true
```

`Pattern.quote` is helpful when **a literal value comes from data**: it prevents `.`, `*`, `(`, `[` in user input from being interpreted as regex syntax. This is a separate step, not normalization or identity validation. If you only need to compare **two literal strings**, `expected.equals(input)` after normalization is even **simpler** and usually needs no regex.

### Does Normalized Data Need `CANON_EQ`?

Normally **no**: if both sides are normalized to **the same form** before comparison, `Pattern.CANON_EQ` usually adds no value. Ensure, however, that **ingestion, indexing, and querying** use the same form/version, and that resource limits remain enforced.

## 9. `\X`: Handling Graphemes Instead of Slicing Text by `char`

When a user presses Backspace, "delete the last character" usually should delete **both the base letter and its combining marks**, or an entire emoji sequence, rather than chopping off one `char` and leaving a broken glyph.

```java
String combining = "a\u0301";
System.out.println(combining.length()); // 2 UTF-16 units

var matcher = Pattern.compile("\\X").matcher(combining);
long clusters = matcher.results().count(); // 1 extended grapheme cluster
```

`\X` was supported by Java `Pattern` prior to JDK 24; **Unicode Annex #29** data is updated per release. JDK 24/25 uses Unicode 16.0; JDK 26/27 uses 17.0, so new emoji sequences or marks may segment differently in certain cases.

### Does `\X` Solve Every Concept of "Character"?

No. An extended grapheme cluster is **Unicode's default segmentation unit**, but caret placement, highlighting, line-breaking, display width, or language-specific tokenization still have additional rules. For instance:

- Emoji using **ZWJ**, skin-tone modifiers, or regional indicators often comprise **multiple code points** yet render as one grapheme.
- A grapheme is **not guaranteed to occupy a single terminal cell** or correspond to a single font glyph.
- `\X` is not a "word matcher": use a tokenizer, `BreakIterator`, or language rules when **word segmentation** is the goal.
- `String.length()` counts UTF-16 units; `s.codePointCount(...)` counts code points; `\X` counts **grapheme clusters**.

**Do not slice strings with `substring(0, s.length() - 1)`** when the UI requirement is deleting one user-perceived character: that can leave an **unpaired surrogate** or an orphaned combining mark. Use segmentation and the `start()`/`end()` bounds of each `Matcher.find()` to compute boundaries.

## 10. Complete Java Example: Regex, Garay Script, Vietnamese Text, and Graphemes

Create **`UnicodeRegexDemo.java`**:

```java
import java.text.Normalizer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public final class UnicodeRegexDemo {
    private static final Pattern GRAPHEME = Pattern.compile("\\X");

    private static long graphemeCount(String value) {
        return GRAPHEME.matcher(value).results().count();
    }

    public static void main(String[] args) {
        String vietnamese = "Nguyễn_2026";
        String garay = new String(Character.toChars(0x10D50));
        String decomposed = "a\u0301";

        boolean asciiWord = Pattern.compile("^\\w+$")
                .matcher(vietnamese).matches();
        boolean unicodeWord = Pattern.compile(
                "^\\w+$", Pattern.UNICODE_CHARACTER_CLASS)
                .matcher(vietnamese).matches();

        boolean garayScript = Pattern.compile("\\p{IsGaray}")
                .matcher(garay).matches();
        boolean garayByName = Pattern.compile(
                "\\N{GARAY CAPITAL LETTER A}")
                .matcher(garay).matches();

        boolean nfdLettersOnly = Pattern.compile("\\p{L}+")
                .matcher(decomposed).matches();
        String nfc = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);
        boolean nfcLettersOnly = Pattern.compile("\\p{L}+")
                .matcher(nfc).matches();

        boolean unicodeIgnoreCase = Pattern.compile(
                "việt", Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE)
                .matcher("VIỆT").matches();

        String combined = garay + decomposed;
        Matcher matcher = GRAPHEME.matcher(combined);
        int count = 0;
        while (matcher.find()) {
            count++;
            System.out.printf(
                    "Grapheme %d: UTF-16 start=%d end=%d%n",
                    count, matcher.start(), matcher.end());
        }

        System.out.println("ASCII \\w: " + asciiWord);
        System.out.println("Unicode \\w: " + unicodeWord);
        System.out.println("Garay script: " + garayScript);
        System.out.println("Garay name: " + garayByName);
        System.out.println("NFD \\p{L}+: " + nfdLettersOnly);
        System.out.println("NFC \\p{L}+: " + nfcLettersOnly);
        System.out.println("Unicode ignore-case: " + unicodeIgnoreCase);
        System.out.println("Combined code points: "
                + combined.codePointCount(0, combined.length()));
        System.out.println("Combined graphemes: "
                + graphemeCount(combined));
        System.out.println("Combined UTF-16 units: "
                + combined.length());

        if (asciiWord || !unicodeWord || !garayScript || !garayByName
                || nfdLettersOnly || !nfcLettersOnly || !unicodeIgnoreCase
                || graphemeCount(combined) != 2) {
            throw new AssertionError("Unexpected Unicode behavior");
        }
    }
}
```

Compile and run:

```bash
javac --release 25 UnicodeRegexDemo.java
java UnicodeRegexDemo
```

Expected output (grapheme lines reflect loop order; here there are two matches):

```text
Grapheme 1: UTF-16 start=0 end=2
Grapheme 2: UTF-16 start=2 end=4
ASCII \w: false
Unicode \w: true
Garay script: true
Garay name: true
NFD \p{L}+: false
NFC \p{L}+: true
Unicode ignore-case: true
Combined code points: 3
Combined graphemes: 2
Combined UTF-16 units: 4
```

**Why does Garay use two UTF-16 units?** Because `U+10D50` is a supplementary code point. **Why is `a + combining acute` only one grapheme?** Because UAX #29 rules group combining marks into the same cluster. **Why does `\p{L}+` fail to match the decomposed form?** Because combining mark `U+0301` has category Mark (`Mn`), not Letter (`L`).

### What Not to Infer from the Example

- `\p{IsGaray}` matches a **Unicode script**, not validation of a real person's name or whether a character is displayable on every system.
- `\w` in Unicode mode matches many non-ASCII characters; that does **not** mean it is the best regex for every username.
- `Pattern` itself is immutable and can be used across threads, but **`Matcher` is stateful and not thread-safe**. Create a separate matcher per input/request.
- `\X` works for counting/splitting graphemes in the example, yet **should not double as a byte storage length limit** or normalization algorithm.

## 11. Designing a Clear Unicode Input Policy

Applications typically need at least **three representations** serving different purposes:

| Representation | Purpose | Example Rule |
|---|---|---|
| **Display text** | Preserve input for accurate display in context. | Normalize to NFC per data contract; optionally retain raw input for auditing. |
| **Canonical/search key** | Compare/search per product policy. | NFC → fixed case mapping if appropriate → NFC again; document version and locale rule. |
| **Protocol identifier** | URL path, account ID, domain, file name, or security ID. | Use a **dedicated grammar/profile**; do not blindly reuse the search key as a validated ID. |

### Example Simple Policy for Display Labels

**`DisplayLabelPolicy.java`** illustrates a policy for a **business label**. This is not a standard for email addresses, internationalized Unicode usernames, filesystem paths, or domain names.

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Pattern;

public final class DisplayLabelPolicy {
    // Starts with a letter; followed by letters, marks,
    // Unicode digits, underscore, space, or hyphen.
    private static final Pattern LABEL = Pattern.compile(
            "\\p{L}[\\p{L}\\p{M}\\p{Nd}_ -]*");

    record Result(String display, String canonicalKey) { }

    static Result accept(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing label");
        }
        // Cap cost early before normalizing and running regex.
        if (raw.length() > 1024) {
            throw new IllegalArgumentException("Input too long");
        }
        String display = Normalizer.normalize(
                raw, Normalizer.Form.NFC);

        // codePoints() can retain an unpaired surrogate as an int.
        boolean invalidScalar = display.codePoints()
                .anyMatch(cp -> cp >= 0xD800 && cp <= 0xDFFF);
        if (invalidScalar) {
            throw new IllegalArgumentException("Invalid UTF-16");
        }

        int codepoints = display.codePointCount(0, display.length());
        int bytes = display.getBytes(StandardCharsets.UTF_8).length;
        if (codepoints < 1 || codepoints > 64 || bytes > 256
                || !LABEL.matcher(display).matches()) {
            throw new IllegalArgumentException(
                    "Label does not meet policy");
        }

        String key = Normalizer.normalize(
                display.toLowerCase(Locale.ROOT),
                Normalizer.Form.NFC);
        return new Result(display, key);
    }

    public static void main(String[] args) {
        Result first = accept("ma\u0301");
        Result second = accept("má");
        System.out.println("Equivalent display: "
                + first.display().equals(second.display()));
        System.out.println("Equivalent key: "
                + first.canonicalKey().equals(second.canonicalKey()));

        try {
            accept("a/../../b");
            throw new AssertionError("Unsafe label was accepted");
        } catch (IllegalArgumentException expected) {
            System.out.println("Invalid label rejected: true");
        }
    }
}
```

Run on **JDK 25+**:

```bash
javac --release 25 DisplayLabelPolicy.java
java DisplayLabelPolicy
```

Output:

```text
Equivalent display: true
Equivalent key: true
Invalid label rejected: true
```

### Limitations of the Sample Policy

1. It **does not check confusables/mixed-script spoofing**. Two distinct code points that look nearly identical can still pass validation and yield two separate IDs.
2. It only rejects characters outside a **specific grammar**, not satisfying all security requirements for filenames, SQL, HTML, URLs, or domains.
3. `Locale.ROOT` handles case according to Unicode mappings, which is **not full case folding** for every language or a substitute for `Collator`.
4. Constraining **code points** and **UTF-8 bytes** is not the same as bounding **graphemes**. For a UI requirement of "at most 30 user-perceived characters," specify and test segmentation explicitly.
5. `LABEL` is an illustrative *positive allowlist policy*; it may reject valid strings in other scripts. That is a **business choice**, not a Unicode defect.
6. **Formats at other endpoints** need their own policies. Never reuse one generic regex to validate usernames, emails, domains, file paths, and HTML text.

When upgrading the runtime from Unicode 16.0 to 17.0, a previously **unassigned** code point can become a **Letter** and pass `\p{L}`. Therefore, migration tests must include both **allowed cases** and **must-reject cases**, not only Unicode normalization checks on common Latin characters.

## 12. Migrating from Unicode 16.0 (JDK 24/25) to 17.0 (JDK 26/27)

Unicode 17.0 adds **4,803 characters** and four new scripts — **Sidetic, Tolong Siki, Beria Erfe, Tai Yo** — per [Oracle JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html). This can expand the set of code points considered `Letter` or `Assigned`; Java regexes using the UCD will reflect those changes.

**A very concrete example:** **U+11DB0 — TOLONG SIKI LETTER I** newly appeared in **Unicode 17.0**.

- On **JDK 25/Unicode 16.0**, `Character.isDefined(0x11DB0)` is `false` and `\p{L}` does not match this code point.
- On **JDK 26/27/Unicode 17.0**, `Character.isDefined(0x11DB0)` is `true` and `\p{L}` matches this code point.
- `U+10D50` (GARAY CAPITAL LETTER A) existed since **Unicode 16.0**, so it is recognized by **both JDK 25 and 27**.

### Runtime Test Without Using Constants Added After JDK 25

Create **`UnicodeVersionDifference.java`**:

```java
import java.util.regex.Pattern;

public final class UnicodeVersionDifference {
    public static void main(String[] args) {
        int garay16 = 0x10D50;      // Unicode 16.0
        int tolongSiki17 = 0x11DB0; // Unicode 17.0
        String candidate = new String(
                Character.toChars(tolongSiki17));

        System.out.println("Garay assigned: "
                + Character.isDefined(garay16));
        System.out.println("Tolong Siki assigned: "
                + Character.isDefined(tolongSiki17));
        System.out.println("Tolong Siki isLetter: "
                + Character.isLetter(tolongSiki17));
        System.out.println("Tolong Siki regex Letter: "
                + Pattern.compile("\\p{L}")
                        .matcher(candidate).matches());
    }
}
```

Compile once with JDK 25+:

```bash
javac --release 25 UnicodeVersionDifference.java
```

**Run A:** execute with `java` from JDK 25, then **Run B** execute with `java` from JDK 27 on the **same class file**. For concrete commands, replace `/path/to/jdk25`, `/path/to/jdk27` with your actual JDK paths:

```bash
/path/to/jdk25/bin/java UnicodeVersionDifference
/path/to/jdk27/bin/java UnicodeVersionDifference
```

PowerShell on Windows:

```powershell
& "C:\path\to\jdk25\bin\java.exe" UnicodeVersionDifference
& "C:\path\to\jdk27\bin\java.exe" UnicodeVersionDifference
```

The paths above are **instructional placeholders**, not real paths pre-existing on your machine. Key results:

| Metric | JDK 25 | JDK 27 |
|---|---|---|
| Garay assigned | `true` | `true` |
| Tolong Siki assigned | `false` | `true` |
| Tolong Siki isLetter | `false` | `true` |
| Tolong Siki regex Letter | `false` | `true` |

**This is a test of the JVM's Unicode data**, not a change in source logic. Note that a Unicode update will **not scramble normalization of all existing strings**: Unicode has a [Normalization Stability Policy](https://www.unicode.org/policies/stability_policy.html) guaranteeing that normalized strings consisting of characters assigned in prior versions continue to produce stable normalization results in future versions. The clearest changes are **newly assigned characters**, some updated properties/segmentation, and application code relying on those properties.

### Which Differences Can Break Data?

1. **Validation becomes broader:** `\p{L}` accepts new characters; this is expected if the product supports all Unicode letters, but may violate an older policy if identifiers require a restricted character set.
2. **Search/tokenization changes:** `\w` in Unicode mode, `\p{Is...}`, grapheme boundaries, or tokenizers may classify new data differently.
3. **Names/case mappings/sort orders differ:** newly supported scripts can change `Character` outputs and locale-based sorting/collation; test on realistic datasets.
4. **Old data does not necessarily change:** do not automatically re-normalize an entire database **just because** Unicode moves from 16 to 17, unless there is a clear goal, testing, collision checks, and migration plan.
5. **Multiple processes running different JDKs:** a Java service, search index worker, and database ICU collation may use different Unicode versions; clearly define who owns canonicalization/index formats.

## 13. Safety When Validating Untrusted Unicode Strings

### 13.1. Canonical Equivalence Does Not Solve Confusables

NFC folds **`"á"`** and **`"a + ◌́"`**, but **does not fold** **Latin `a` U+0061** with **Cyrillic `а` U+0430**: they are two distinct code points that can look nearly identical. This creates *homograph/mixed-script spoofing* risks in usernames, package names, domains, or display labels.

`Character.UnicodeScript.of(cp)` helps **analyze scripts**, yet you cannot simply reject everything containing **two scripts**: many valid texts mix Latin, CJK, digits, combining marks, and symbols belonging to `COMMON`/`INHERITED`. A reliable filter must reference [Unicode UTS #39 — Security Mechanisms](https://www.unicode.org/reports/tr39/) and a product-appropriate profile; Java SE `Normalizer` is **not** a full confusable-skeleton library.

### 13.2. Risks to Check

| Risk | Mechanism | Current Strategy |
|---|---|---|
| **Canonical duplicates** | Accented strings in NFC/NFD have different bytes yet look identical. | Normalize per contract before creating canonical keys; test unique collisions. |
| **Confusable identifiers** | Latin/Cyrillic/Greek lookalikes, zero-width characters, misleading diacritics. | Apply a reviewed identifier/mixed-script policy; audit sensitive fields. |
| **Bidi controls** | Directional control characters can reorder displayed text. | Decide whether permitted per field; escape/control display, not just `\p{L}` regex. |
| **Unpaired surrogates** | `String` contains invalid UTF-16; code point APIs yield lone surrogates. | Validate Unicode scalars; configure decoder with clear malformed-input handling. |
| **Overlong combining sequences** | Long/expensive to normalize or regex-match, impacting CPU/RAM. | Limit size **before normalization**, cap bytes/codepoints/graphemes as needed, monitor processing time. |
| **Regex ReDoS** | Backtracking on bad patterns with long inputs. | Avoid nested ambiguous quantifiers, precompile/benchmark, enforce input/time budgets architecturally. |
| **`Pattern.CANON_EQ` resource use** | Canonical equivalence expands many permutations across marks. | Prefer normalizing input/pattern to a common form; avoid `CANON_EQ` on untrusted patterns. |
| **Lost accents from deleting `\p{M}`** | Accented NFD strings lose marks, potentially changing names/meanings. | Do not strip marks by default; if accent-insensitive search is a feature, keep the display value and a separate policy. |
| **Encoding mismatch** | UTF-8 bytes decoded with another charset produce replacement chars that cannot be "normalized" back. | Standardize on `UTF-8` from bytes to text and define error handling for malformed input. |

### 13.3. Limit Early Before Normalizing and Running Regex

For data arriving over the network or uploads, enforce **max bytes at the transport/parser layer** and reasonable bounds before executing complex regexes. `Normalizer.normalize` and matchers take time and memory proportional to input; checking max length only **after** normalization is not enough to stop an oversized input payload.

Updated snippet for `DisplayLabelPolicy.accept`:

```java
if (raw.length() > 1024) { // early cap by UTF-16 units
    throw new IllegalArgumentException("Input too long");
}
// After raw check: normalize NFC, validate scalars, codepoints, bytes,
// regex, and business policy as in DisplayLabelPolicy.
```

This is an **illustrative limit** for short labels, not a universal Unicode threshold. For long text content, solutions can use a **streaming parser and per-resource limits**, rather than hardcoding 1024 UTF-16 units for every file. In particular, **user-supplied regex patterns** must be treated as data with their own risks, never interpolated directly into system expressions.

## 14. Diagnosing Common Unicode Issues

| Symptom | Typical Cause | Resolution |
|---|---|---|
| Two Vietnamese strings look alike yet `equals` is `false` | One is NFC, one is NFD; different code point sequences. | Inspect code points and apply `Normalizer.normalize(..., NFC)` at the right boundary. |
| `String.length()` is larger than UI "character" count | UTF-16 surrogate pairs or combining sequences. | Pick `codePointCount` or `\X` as appropriate; do not treat `length` as grapheme count. |
| `charAt(i)` sees only half a non-BMP character | `char` is a single UTF-16 code unit. | Use `codePointAt`, `codePoints`, or `Character.toChars`. |
| Regex `\w+` fails to match the name `Nguyễn` | `\w` defaults to ASCII in Java `Pattern`. | Use `UNICODE_CHARACTER_CLASS` / `(?U)` or an explicit Unicode grammar. |
| Regex `\p{L}+` fails to match NFD text | Combining acute accent has category `Mn`, not `L`. | Normalize to NFC first, or design a grammar accepting marks in valid positions. |
| `\p{IsGaray}` is rejected / fails to match on older JVMs | Unicode 16 is not yet supported; script/character is too new. | Check version/runtime; use JDK 24+ for Unicode 16, JDK 25 LTS or newer. |
| Regex validator changes outcome from JDK 25 → 27 | Unicode 16 → 17 updated UCD data. | Compare against a fixed test corpus and inspect newly assigned code points. |
| `CANON_EQ` regex spikes CPU/RAM | Canonical-equivalence matching is expensive on unusual inputs/marks. | Prefer normalizing input and pattern beforehand; bound input/regex complexity. |
| `equalsIgnoreCase` or `toLowerCase` disagrees with DB collation | Case mappings, locale, and DB collation are out of sync. | Define canonical-key pipeline, locale, collation, and end-to-end tests. |
| Strings after NFC still look identical to another identifier | Confusable characters from different scripts. | Use an identifier security profile/mixed-script policy, not normalization alone. |
| Accents/emoji break after string slicing | Sliced across a surrogate pair or combining/ZWJ sequence boundary. | Use code point/grapheme boundaries per UI requirements. |
| Console cannot display Garay/Tolong Siki | Font or terminal lacks glyphs even though JVM recognizes the code point. | Verify `Character.getName`, code point/category, then check font rendering separately. |
| Data from `byte[]` shows replacement character `�` | Malformed UTF-8 input or wrong charset during decoding. | Check encoding/decoder and input error handling; do not expect NFC to fix encoding. |
| Search index duplicates after enabling NFKC | Compatibility mappings merged previously distinct strings. | Check collisions, preserve display strings, and plan data migration. |

### Inspecting Code Points Instead of Looking at Glyphs

When debugging two strings that look alike, print code points of **public test data**:

```java
String text = "ma\u0301";
text.codePoints().forEach(cp ->
        System.out.printf("U+%04X %s%n", cp, Character.getName(cp)));
```

Output:

```text
U+006D LATIN SMALL LETTER M
U+0061 LATIN SMALL LETTER A
U+0301 COMBINING ACUTE ACCENT
```

**Do not log full names, chat contents, sensitive identifiers, or production tokens** solely to investigate Unicode issues. If telemetry is needed, collect only aggregated metrics and samples approved by security policy.

## 15. Testing and JDK Upgrade Procedure

### 15.1. Minimum Unicode Test Suite

| Test | Input | Condition/Criteria |
|---|---|---|
| **Unicode 16.0 newly assigned** | `U+10D50` Garay | `isDefined`, `getName`, `UnicodeScript`, and `\p{IsGaray}` work on JDK 24+. |
| **Unicode 17.0 difference** | `U+11DB0` Tolong Siki | Unassigned on JDK 25; recognized as Letter on JDK 26/27. |
| **Supplementary code point** | Garay `U+10D50` | `String.length() == 2`, `codePointCount == 1`. |
| **NFC vs NFD** | `"má"` and `"ma + U+0301"` | Raw values differ; `Normalizer.normalize(NFC)` produces equal strings. |
| **NFKC compatibility** | `U+FB01` ligature | `NFKC` yields `"fi"`, `NFC` does not. |
| **Regex ASCII vs Unicode** | `"Nguyễn_2026"` | Default `\w+` fails; `UNICODE_CHARACTER_CLASS` matches. |
| **Regex script/name** | Garay `U+10D50` | `\p{IsGaray}` and `\N{...}` match on JDK 25+. |
| **Regex + marks** | `"a + U+0301"` | `\p{L}+` does not match NFD; matches after NFC. |
| **Extended grapheme** | `"a + U+0301"` | `codePointCount == 2` yet `\X` matches **1 cluster**. |
| **Malformed UTF-16 input** | Unpaired surrogate | Rejected at boundary by application policy, never silently accepted. |
| **Oversized input** | Thousands of combining marks | Capped before normalization and regex, preventing resource exhaustion. |
| **Security confusable** | Latin `a` vs Cyrillic `а` | Not treated as equal merely due to NFC; dedicated identifier rules trigger. |
| **Index uniqueness** | Two distinct byte inputs with the same canonical key | Explicit collision handling; never silently overwrite records. |

### 15.2. A/B Testing JDK 25 LTS and JDK 27

Testing workflow when upgrading the runtime:

1. **Record the exact JDK vendor/build and corresponding Unicode version** from the release's `Character` documentation; do not infer Unicode version from the compiler's `--release` flag alone.
2. **Compile a JDK 25–compatible artifact** and run **that exact artifact** on both JDK 25 and JDK 27.
3. **Maintain a test corpus** covering NFC/NFD Vietnamese text, emoji sequences, Unicode 16.0 scripts, Unicode 17.0 new code points, case mappings, and inputs that must be rejected.
4. **Log classification outputs**: `Character.getType`, `isDefined`, `UnicodeScript.of`, `Pattern.matcher.matches`, grapheme count, canonical key, and index collisions.
5. **Separate expected changes from regressions**: `U+11DB0` being recognized as a Letter in JDK 27 is **expected per Unicode 17**, not a JVM bug.
6. **Check storage/DB layers**: unique indexes, collations, search engines, and external normalizers may use a different Unicode version than the JVM.
7. **Test performance on hard inputs**: high-branching/backtracking regexes, long combining-mark runs, emoji/ZWJ text, and large payloads; do not compare performance from a single short string.
8. **Roll out with rollback**: version your canonicalization policy, and avoid changing runtime + search analyzer + database collation simultaneously without a migration plan.

**Distinguish semantics from safety:** do not freeze Unicode 16 forever just to keep a regex passing. Updating Unicode data helps applications support new languages; however, **validation and sensitive identifiers must rely on explicit policies** rather than implicitly depending on a code point happening to be unassigned in an older JVM.

### 15.3. Review Questions

1. Which Unicode version do Java 24 and Java 25 use? Which do Java 26 and 27 use? When compiling with `javac --release 25` and running on JDK 27, which Unicode version does `Character` use?
2. Why does Garay character `U+10D50` have `String.length() == 2` yet `codePointCount == 1`?
3. Distinguish UTF-16 code unit, Unicode code point, and extended grapheme cluster. For `"a + U+0301"`, what is each count?
4. How does NFC differ from NFD? What can NFKC change that NFC does not?
5. Why does `Normalizer.normalize` not replace checking for mixed-script confusables?
6. Which characters does regex `\w` match by default? How do you enable Unicode character class mode via flag and inline syntax?
7. Does `CASE_INSENSITIVE` automatically enable Unicode-aware case folding? Does `UNICODE_CASE` automatically enable case-insensitive matching?
8. Does `\p{L}` match combining mark `U+0301`? Why does `\p{L}+` fail on an NFD string yet succeed after NFC?
9. How do `\p{IsGaray}`, `\p{InGaray}`, and `\p{sc=Garay}` differ?
10. What risks does `Pattern.CANON_EQ` pose on untrusted input? What comparison approach for canonical equivalence is usually more efficient and controllable?
11. An app uses `\p{L}+` as a username allowlist. After upgrading JDK 25 → 27, `U+11DB0` becomes a Letter. Which security policies need review?
12. When deleting a character in a UI, why should you avoid `substring(0, s.length()-1)` and consider `\X` instead?
13. Why **cannot** password normalization before hashing be changed arbitrarily in a live system?
14. Why does Unicode normalization neither fix UTF-8 decoder errors nor guarantee console font support for new scripts?
15. If two strings map to the same canonical key after NFKC, what must be done with unique indexes and existing data before deployment?

## 16. Official Documentation and Key Takeaways

### Oracle Java SE Documentation

- [Oracle — JDK 24 Release Notes: Support for Unicode 16.0](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **5,185 new characters**, seven scripts, and updates to `Character`, `Normalizer`, `Bidi`, and regex grapheme segmentation.
- [Oracle — `java.lang.Character`, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Character.html): confirms **Unicode 16.0** as Java 24's UCD.
- [Oracle — `java.lang.Character`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): using `char`, Unicode code points, `isDefined`, `getType`, `UnicodeScript`; **JDK 25 remains Unicode 16.0**.
- [Oracle — `java.lang.Character`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html): comparison table **JDK 24/25 = Unicode 16.0** and **JDK 26/27 = Unicode 17.0**.
- [Oracle — JDK 26 Release Notes: Support for Unicode 17.0](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): next **Unicode 17.0** milestone in Java SE, updating `Character`/`Normalizer`/`Bidi`/`Pattern`.
- [Oracle — `String`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `codePoints`, `codePointAt`, `codePointCount`, `length`, and UTF-16 representation.
- [Oracle — `java.text.Normalizer`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html): the four forms `NFC`/`NFD`/`NFKC`/`NFKD` and `normalize`/`isNormalized` behavior.
- [Oracle — `java.util.regex.Pattern`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html): Unicode classes, `\p`, `\X`, `\b{g}`, `(?U)`, `UNICODE_CASE`, and `CANON_EQ` risks.
- [Oracle — `java.util.regex.Pattern`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Pattern.html): verify Unicode regex syntax remains supported in current JDKs.
- [Oracle — `java.text.Collator`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Collator.html): **locale-sensitive** comparison/sorting, distinct from canonical normalization and Unicode case mapping.
- [Oracle — `java.text.Bidi`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Bidi.html): Unicode bidirectional text processing; relates to UAX #9 but is not input authorization or confusable detection.

### Unicode Standards

- [Unicode Consortium — Unicode 16.0.0 Release](https://www.unicode.org/versions/Unicode16.0.0/): added scripts/blocks/characters and UCD changes.
- [Unicode Consortium — Unicode 17.0.0 Release](https://www.unicode.org/versions/Unicode17.0.0/): new characters/scripts in JDK 26–27, including **Tolong Siki**.
- [Unicode — Garay Unicode names list](https://www.unicode.org/charts/nameslist/n_10D40.html): verifies **U+10D50 GARAY CAPITAL LETTER A**.
- [Unicode — Tolong Siki Unicode names list](https://www.unicode.org/charts/nameslist/n_11DB0.html): verifies **U+11DB0 TOLONG SIKI LETTER I**.
- [Unicode UAX #15 — Unicode Normalization Forms](https://www.unicode.org/reports/tr15/): canonical/compatibility normalization, stability, `NFC`/`NFD`/`NFKC`/`NFKD` rules.
- [Unicode UAX #29 — Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): extended grapheme cluster boundaries for `\X`/`\b{g}`.
- [Unicode UTS #18 — Unicode Regular Expressions](https://www.unicode.org/reports/tr18/): Unicode classes/properties, grapheme matching, and regex conformance levels.
- [Unicode UAX #31 — Unicode Identifiers and Syntax](https://www.unicode.org/reports/tr31/): designing profile-based identifier character sets.
- [Unicode UTS #39 — Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/): confusables, mixed-script handling, and identifier security considerations.
- [Unicode — Character Encoding Stability Policy](https://www.unicode.org/policies/stability_policy.html): **normalization stability**, distinguishing UCD updates when adding code points from keeping normalization of existing strings stable.

### Most Important Takeaways

1. **Java 24 upgraded Unicode to 16.0**, while **Java 26/27 now use Unicode 17.0**; record the exact runtime version when testing text features.
2. **A `char` is neither a Unicode code point nor a grapheme cluster**. For multilingual data, use `int` overloads on `Character`, `String.codePoints()`, and `Pattern "\\X"` as appropriate.
3. **NFC/NFD handle canonical equivalence**, while NFKC/NFKD can fold compatibility characters. Normalization does **not** solve case folding, collation, mixed-script spoofing, or encoding errors.
4. **Java regex requires deliberate Unicode mode:** `\w`, `\d`, `\s` default to ASCII; `UNICODE_CHARACTER_CLASS` / `(?U)` uses Unicode properties. `CASE_INSENSITIVE` and `UNICODE_CASE` have separate effects.
5. **Do not use `CANON_EQ` by default on untrusted input**. Typically normalize to a single form, validate with an explicit grammar, and limit input size before running regex.
6. **When upgrading JDKs**, test NFC/NFD Vietnamese text, Unicode 16 Garay, Unicode 17 Tolong Siki, graphemes/emoji, case mappings, canonical-key collisions, and inputs that policy **must reject**.
