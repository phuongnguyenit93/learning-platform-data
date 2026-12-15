# Unicode 17.0 Support in Java 26

## Objectives

After this lesson, you can:

- Identify the Unicode version that Java 26 uses and which data areas were updated.
- Recognize new Unicode 17.0 characters and scripts using the `Character` API.
- Distinguish between a UTF-16 code unit, a Unicode code point, and an extended grapheme cluster.
- Iterate over strings containing supplementary characters without splitting a surrogate pair.
- Use `Normalizer` to handle Unicode-equivalent representations.
- Understand the role of the Unicode Bidirectional Algorithm in `java.text.Bidi`.
- Use the `\X` regex to work with extended grapheme clusters.
- Test and deploy Unicode applications on JDK 26 without confusing data support with font rendering capability or external systems.

## 1. Java 26 Updates to Unicode 17.0

JDK 26 upgrades the Unicode data used by Java from Unicode 16.0 to Unicode 17.0. This is an update to text-processing data and rules in the platform APIs; it is not a preview feature and requires no JVM flags.

Unicode 17.0 adds 4,803 characters, bringing the total number of encoded characters to 159,801. The additions include:

- Four new scripts: **Sidetic**, **Tolong Siki**, **Beria Erfe**, and **Tai Yo**.
- Eight new emoji.
- Additional characters, symbols, and additions to existing blocks.

JDK 26 updates the following main areas:

| Java API | Supported Unicode Component |
|---|---|
| `java.lang.Character` | Unicode Character Database (UCD), including names, categories, scripts, and character properties |
| `java.text.Bidi` | Unicode Standard Annex #9 – Unicode Bidirectional Algorithm |
| `java.text.Normalizer` | Unicode Standard Annex #15 – Unicode Normalization Forms |
| `java.util.regex` | Unicode Standard Annex #29 – Extended Grapheme Clusters |

These APIs use Unicode 17.0 data in JDK 26. This enables Java to recognize and correctly process new characters, properties, and segmentation rules according to this version of the standard.

This is a JDK runtime update. External libraries, databases, operating systems, browsers, or other services do not automatically move to Unicode 17.0 just because an application runs on Java 26.

## 2. Four New Scripts and Recognizing Them with Character

Unicode 17.0 adds four scripts that JDK 26 introduces in `Character.UnicodeScript`:

| Script | Enum constant |
|---|---|
| Sidetic | `Character.UnicodeScript.SIDETIC` |
| Tolong Siki | `Character.UnicodeScript.TOLONG_SIKI` |
| Beria Erfe | `Character.UnicodeScript.BERIA_ERFE` |
| Tai Yo | `Character.UnicodeScript.TAI_YO` |

These enum constants are available starting in Java 26. Applications can check the script of a code point using `Character.UnicodeScript.of(int)`.

Example with the Sidetic letter U+10940:

~~~java
int codePoint = 0x10940;

System.out.println(Character.isDefined(codePoint));       // true
System.out.println(Character.isLetter(codePoint));        // true
System.out.println(Character.getName(codePoint));         // SIDETIC LETTER N01
System.out.println(Character.UnicodeScript.of(codePoint)); // SIDETIC
~~~

You can create a Java string containing this code point with `Character.toChars()`:

~~~java
String sidetic = new String(Character.toChars(0x10940));
System.out.println(sidetic);
~~~

Do not assume that the font in use has a Sidetic glyph. The API can recognize the code point even if the font or terminal cannot render the character shape correctly.

### Iterating by code point

`Character` methods that accept `int` can handle supplementary code points. For example:

~~~java
String text = "A𐥀B";

text.codePoints().forEach(codePoint -> {
    System.out.printf(
        "U+%X: %s%n",
        codePoint,
        Character.getName(codePoint)
    );
});
~~~

Use `Character.UnicodeScript.of(codePoint)` when you need to check a script. Do not take an individual `char` from a string and assume it always corresponds to a complete Unicode character.

## 3. Distinguishing Code Units, Code Points, and Grapheme Clusters

A common source of bugs when processing Unicode is treating `char`, code point, and user-perceived character as the same concept.

Java stores `String` in UTF-16. Therefore, `String.length()` returns the number of UTF-16 code units, not the number of Unicode code points or user-perceived characters.

Three concepts need to be distinguished:

- **UTF-16 code unit:** a 16-bit unit represented in Java by `char`.
- **Unicode code point:** a code value in the range U+0000 to U+10FFFF.
- **Extended grapheme cluster:** a sequence of code points treated by Unicode rules as a text unit close to a user-perceived character.

A code point in the Basic Multilingual Plane (BMP) usually takes one code unit. A code point outside the BMP requires a surrogate pair consisting of a high surrogate and a low surrogate, i.e., two code units.

For example:

~~~java
String text = "A𐥀B";

System.out.println(text.length());                    // 4 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
~~~

The string has three code points: the letter A, the Sidetic letter, and the letter B. Because the Sidetic code point lies outside the BMP, it is represented by two UTF-16 code units.

### Counting grapheme clusters

A displayed character can consist of multiple code points. For example, the letter `é` can be represented in two ways:

- U+00E9: LATIN SMALL LETTER E WITH ACUTE.
- U+0065 followed by U+0301: LATIN SMALL LETTER E and COMBINING ACUTE ACCENT.

The two code points in the second form are typically rendered as a single text unit. A family emoji formed by individual emoji joined with Zero Width Joiner (ZWJ) can also be a single grapheme cluster composed of multiple code points.

Therefore:

| Measurement | What does it count? | API |
|---|---|---|
| UTF-16 length | Code units | `String.length()` |
| Code point count | Unicode code points | `String.codePointCount()` or `String.codePoints()` |
| Grapheme cluster count | Extended grapheme clusters | Regex `\X` |

Do not use `String.length()` to limit the number of characters a user sees, such as display name length or message content. Determine whether the business requirement intends to limit code units, code points, or grapheme clusters.

## 4. Safely Iterating Over Supplementary Characters

Do not iterate over a Unicode string by treating each `charAt(i)` as an independent character:

~~~java
for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    // ch may only be one half of a surrogate pair.
}
~~~

With supplementary code points, the loop above sees the high surrogate and low surrogate at two separate positions. If you check `Character.isLetter(char)`, the result can be wrong because the `char` overload does not handle supplementary characters.

Use `codePoints()`:

~~~java
String text = "A𐥀B";

text.codePoints().forEach(cp -> {
    if (Character.isLetter(cp)) {
        System.out.println(Character.getName(cp));
    }
});
~~~

Or iterate manually with `Character.codePointAt()` and advance the index by the number of code units of the code point:

~~~java
for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    process(codePoint);

    index += Character.charCount(codePoint);
}
~~~

`process(int)` is application logic. `Character.charCount(codePoint)` returns 1 or 2 depending on whether the code point requires a surrogate pair.

When processing data that may contain unpaired surrogates, define a clear input policy. Iterating by code point does not automatically turn a malformed UTF-16 string into valid text.

## 5. Recognizing Unicode 17 with Character

`Character` provides many checks based on the UCD:

- `Character.isDefined(int)`: whether the code point is assigned in the JDK's Unicode data.
- `Character.getName(int)`: the Unicode name of the code point.
- `Character.getType(int)`: the general category such as letter, mark, number, or punctuation.
- `Character.isLetter(int)`, `isDigit(int)`, `isWhitespace(int)`: character property checks.
- `Character.UnicodeScript.of(int)`: the script of the code point.
- `Character.isEmoji(int)`, `isEmojiPresentation(int)`, and other emoji methods: emoji property checks.

For example, before Unicode 17.0, a new code point could be treated as unassigned by an older runtime. On JDK 26, code points assigned by Unicode 17.0 are recognized according to the new data.

~~~java
int sideticLetter = 0x10940;

if (Character.isDefined(sideticLetter)) {
    System.out.println(Character.getName(sideticLetter));
    System.out.println(Character.getType(sideticLetter));
    System.out.println(Character.UnicodeScript.of(sideticLetter));
}
~~~

The results of these methods depend on the Unicode version supported by the runtime. If the same application runs on multiple JDKs, the check result for a new code point may differ across runtimes.

### Do not use char overloads for general Unicode

Methods that only accept `char` cannot process supplementary characters. When processing user data, prefer the `int` overloads or APIs that work by code point.

For example:

~~~java
int codePoint = 0x10940;

boolean letter = Character.isLetter(codePoint);
boolean defined = Character.isDefined(codePoint);
~~~

These overloads preserve correct semantics when the code point lies outside the BMP.

## 6. Unicode Normalization with Normalizer

The same text can have multiple Unicode-equivalent code point sequences. This affects comparison, searching, data keys, and duplicate detection.

`java.text.Normalizer` supports the four normalization forms defined in UAX #15:

| Form | Meaning |
|---|---|
| NFC | Canonical Decomposition followed by Canonical Composition |
| NFD | Canonical Decomposition |
| NFKC | Compatibility Decomposition followed by Canonical Composition |
| NFKD | Compatibility Decomposition |

Example of the two representations of the letter `é`:

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false

String normalizedComposed =
    Normalizer.normalize(composed, Normalizer.Form.NFC);

String normalizedDecomposed =
    Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(normalizedComposed.equals(normalizedDecomposed)); // true
~~~

NFC is usually appropriate when canonical representations need to be unified before comparison or storage, if that is the system's rule.

NFKC/NFKD also apply compatibility decomposition. They can lose certain differences in presentation or compatibility meaning. Do not apply NFKC to all types of data without evaluating the impact, especially for content that must be preserved verbatim, passwords, identifiers, or signed data.

### Normalization is not encoding conversion

`Normalizer` does not convert UTF-8 to UTF-16 or vice versa. It transforms a sequence of code points into a Unicode normalization form. Byte encoding is still performed using a charset such as UTF-8 through I/O APIs.

Normalization also does not replace case folding, collation, language-specific search rules, or confusable detection. These have their own semantics and require explicit policies.

## 7. Unicode Bidirectional Algorithm with Bidi

A paragraph can mix left-to-right (LTR) scripts and right-to-left (RTL) scripts. For example, Arabic or Hebrew text can contain numbers and Latin product names.

UAX #9 defines the Unicode Bidirectional Algorithm to determine the display order of bidirectional text runs. In Java, `java.text.Bidi` provides information about the runs and embedding levels of the text.

For example:

~~~java
import java.text.Bidi;

String text = "Invoice رقم 123";

Bidi bidi = new Bidi(
    text,
    Bidi.DIRECTION_DEFAULT_LEFT_TO_RIGHT
);

System.out.println("Mixed: " + bidi.isMixed());
System.out.println("Run count: " + bidi.getRunCount());

for (int run = 0; run < bidi.getRunCount(); run++) {
    int start = bidi.getRunStart(run);
    int limit = bidi.getRunLimit(run);
    byte level = (byte) bidi.getRunLevel(run);

    System.out.printf(
        "Run %d: [%d, %d), level=%d, text=%s%n",
        run,
        start,
        limit,
        level,
        text.substring(start, limit)
    );
}
~~~

Even embedding levels indicate left-to-right direction; odd levels indicate right-to-left direction. Runs indicate regions of text that share the same directional level during bidi processing.

JDK 26 updates Bidi data and rules to Unicode 17.0/UAX #9. This handles new characters and directional properties according to the standard version.

`Bidi` provides algorithmic information and run order; it is not a complete glyph-rendering engine. Font shaping, line layout, alignment, and final rendering remain the responsibility of the UI toolkit or renderer.

### Security notes for bidirectional text

Directional control characters can make the display order differ from the storage order. This can be abused to mislead readers about filenames, source code, logs, or identifiers.

Do not blindly strip all formatting characters. Define rules per context:

- Display untrusted data in a way that makes control characters identifiable.
- Protect logs and admin interfaces from text that reverses display order.
- Validate identifiers according to product policy, not solely based on display direction.
- Do not treat `Bidi` as a phishing detector or security filter.

## 8. Segmenting Grapheme Clusters with Regex `\X`

Java regex supports the extended grapheme cluster matcher `\X` and the grapheme boundary matcher `\b{g}`. In JDK 26, segmentation rules are updated to Unicode 17.0 UAX #29.

Example of counting grapheme clusters:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

static int graphemeCount(String text) {
    Matcher matcher = Pattern.compile("\\X").matcher(text);
    int count = 0;

    while (matcher.find()) {
        count++;
    }

    return count;
}
~~~

You can test a string with a combining mark:

~~~java
String decomposed = "e\u0301";

System.out.println(decomposed.length()); // 2 UTF-16 code units
System.out.println(
    decomposed.codePointCount(0, decomposed.length())
); // 2 code points
System.out.println(graphemeCount(decomposed)); // 1 grapheme cluster
~~~

A family emoji joined with ZWJ can also consist of multiple code points while being segmented as a single extended grapheme cluster:

~~~java
String family =
    "\uD83D\uDC68\u200D" +
    "\uD83D\uDC69\u200D" +
    "\uD83D\uDC67\u200D" +
    "\uD83D\uDC66";

System.out.println(family.length()); // 11 UTF-16 code units
System.out.println(
    family.codePointCount(0, family.length())
); // 7 code points
System.out.println(graphemeCount(family)); // 1 grapheme cluster
~~~

This is why a "10-character" limit must be defined precisely. If the UI enforces a 10-grapheme-cluster limit while the backend uses `String.length()`, the two layers can produce different results.

### Using grapheme boundaries

`\b{g}` matches a grapheme cluster boundary. It can be useful when finding a boundary to split a string without breaking a cluster into multiple parts.

However, when slicing a string, check the index returned by the matcher and ensure you do not split a cluster. Do not use `substring(0, n)` with `n` computed in code points or grapheme clusters when the index passed to `substring` must be a UTF-16 offset.

## 9. Unicode Regex and Character Properties

Java regex supports Unicode scripts, blocks, general categories, and binary properties. For example:

~~~java
Pattern letters = Pattern.compile("\\p{L}+");
Pattern emoji = Pattern.compile("\\p{IsEmoji}");
Pattern sidetic = Pattern.compile("\\p{IsSidetic}+");
~~~

With JDK 26, supported properties are based on Unicode 17.0 data. Therefore, characters belonging to the new scripts can be recognized via their corresponding script properties.

Pay attention to `\w`:

- By default, `\w` uses the traditional ASCII-compatible character set.
- To use Unicode definitions for predefined character classes, enable `Pattern.UNICODE_CHARACTER_CLASS` or the inline flag `(?U)`.

~~~java
Pattern unicodeWord = Pattern.compile(
    "\\w+",
    Pattern.UNICODE_CHARACTER_CLASS
);
~~~

Do not confuse `\w` with every notion of a "letter" in Unicode. Depending on business requirements, you may need `\p{L}`, `\p{IsAlphabetic}`, script properties, or custom identifier rules.

For usernames or identifiers, regex is only part of validation. You must clearly define allowed characters, accepted scripts, normalization, combining marks, length, and anti-spoofing policies.

## 10. What Unicode 17.0 Does Not Solve Automatically

Updating the Unicode database in the JDK does not mean every display and storage system fully supports the new characters.

| Component | What to check |
|---|---|
| Font | Whether glyphs exist for the new code points |
| Terminal/console | Whether the font and terminal render supplementary characters properly |
| Database | Database character set, collation, and Unicode version |
| Browser/client | Client-side fonts, renderer, and Unicode data |
| Message broker/API | Charset and byte/code unit limits |
| Search engine | Normalization, tokenization, collation, and indexing |
| Validation | Code point, grapheme cluster, and script rules |
| Logging/monitoring | Ability to store, display, and filter bidirectional text |

Java 26 does not automatically upgrade database collations or Unicode data in external libraries. An application may recognize a new character while the database still treats it as unassigned or searches it differently.

Similarly, `Character` API recognition of a code point does not guarantee that a font can draw its glyph. Users may see boxes, replacement symbols, or unintended shapes even when the data is stored correctly.

## 11. Designing Unicode Text Validation and Storage

When building an API that accepts text, clearly define the processing layers:

1. **Charset decoding:** decode bytes into a String using an explicit charset, typically UTF-8.
2. **Input validation:** verify that the string has valid UTF-16 structure and contains no data forbidden by the contract.
3. **Normalization:** choose NFC/NFKC or no normalization according to business rules.
4. **Character validation:** validate code points, categories, scripts, and required properties.
5. **Length policy:** enforce limits by bytes, UTF-16 code units, code points, or grapheme clusters.
6. **Storage/search:** verify that the database and search engine apply the same policy.
7. **Display/logging:** handle bidi controls and non-printable characters appropriately for the context.

Do not apply the same rule to every data field. For example:

- Passwords typically need to preserve the exact string entered by the user according to the authentication policy; do not normalize them automatically unless specified by the protocol.
- Display names can use grapheme clusters to limit UI length.
- Identifiers may require NFC, script restrictions, and confusable policies.
- Free-form text content needs data preservation and proper encoding handling.
- Logs may need control characters escaped so operators read them in the true order.

## 12. Testing Unicode 17.0 on JDK 26

You should have a test suite covering these groups:

| Data group | Test objective |
|---|---|
| BMP | Basic characters and combining marks |
| Supplementary | Surrogate pairs, code points outside the BMP |
| New scripts | Sidetic, Tolong Siki, Beria Erfe, Tai Yo |
| Emoji | New emoji and emoji sequences with modifiers/ZWJ |
| Bidi | Mixed LTR/RTL text, numbers, and directional controls |
| Normalization | NFC/NFD and compatibility forms |
| Grapheme | Combining marks, emoji sequences, and cluster boundaries |
| Invalid input | Unpaired surrogates or invalid byte sequences |

Example test for the new scripts:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class Unicode17Test {
    @Test
    void recognizesSideticLetter() {
        int cp = 0x10940;

        assertTrue(Character.isDefined(cp));
        assertTrue(Character.isLetter(cp));
        assertEquals(
            Character.UnicodeScript.SIDETIC,
            Character.UnicodeScript.of(cp)
        );
    }

    @Test
    void recognizesScriptNamesAddedInJava26() {
        assertEquals(
            Character.UnicodeScript.TOLONG_SIKI,
            Character.UnicodeScript.forName("Tolong Siki")
        );

        assertEquals(
            Character.UnicodeScript.BERIA_ERFE,
            Character.UnicodeScript.forName("Beria Erfe")
        );

        assertEquals(
            Character.UnicodeScript.TAI_YO,
            Character.UnicodeScript.forName("Tai Yo")
        );
    }
}
~~~

Example test for grapheme clusters:

~~~java
@Test
void countsCombiningSequenceAsOneCluster() {
    String text = "e\u0301";

    assertEquals(2, text.codePointCount(0, text.length()));
    assertEquals(1, graphemeCount(text));
}
~~~

In CI, run tests using the exact JDK 26. If supporting multiple JDKs, note that results from `Character.isDefined`, scripts, categories, and regex properties may differ when the runtime uses an older Unicode version.

## 13. JDK Compatibility and Feature Status

Unicode 17.0 support in Java 26 is a Java SE data update, not a preview or incubator feature.

| Component | Java 25 | Java 26 |
|---|---|---|
| Unicode data in `Character` | Unicode 16.0 | Unicode 17.0 |
| New `Character.UnicodeScript` values | Four new scripts not yet present | Four new enum constants present |
| `Normalizer` | Prior Unicode data | UAX #15 updated to Unicode 17.0 |
| `Bidi` | Prior Unicode data | UAX #9 updated to Unicode 17.0 |
| Regex grapheme | Prior Unicode data | UAX #29 updated to Unicode 17.0 |

No `--enable-preview`, `--add-modules`, or special JVM flags are required. These APIs belong to the `java.base` module.

If code directly references new enum constants such as `Character.UnicodeScript.SIDETIC`, the application requires a runtime that has the corresponding API. Running that binary on a JDK older than 26 may fail at link time. If multiple JDKs must be supported, you can use a runtime adapter or avoid directly referencing new enum constants in code that must run on older runtimes.

## 14. Implementation Checklist

- [ ] Identify the JDK runtime and Unicode version the application uses.
- [ ] Use `int` overloads or `codePoints()` when processing supplementary characters.
- [ ] Do not treat `String.length()` as the number of user-perceived characters.
- [ ] Clearly define limits in terms of bytes, UTF-16 code units, code points, or grapheme clusters.
- [ ] Choose a normalization form according to business requirements; do not normalize all data mechanically.
- [ ] Use `Bidi` for text direction processing while still controlling bidi spoofing at the display layer.
- [ ] Use `\X` if you need to count extended grapheme clusters.
- [ ] Verify Unicode property regexes and the `UNICODE_CHARACTER_CLASS` flag.
- [ ] Test the four new scripts and new emoji on JDK 26.
- [ ] Confirm that fonts, databases, search engines, and clients support the required data.
- [ ] Check for result differences when running on older JDKs.
- [ ] Do not confuse a Unicode data update with a default charset change or a change to UTF-16.

## Conclusion

Java 26 updates Unicode data to version 17.0, adding 4,803 characters and four scripts: Sidetic, Tolong Siki, Beria Erfe, and Tai Yo. The `Character`, `Bidi`, `Normalizer`, and regex APIs are updated according to the UCD and annexes UAX #9, #15, and #29. When processing text, distinguish between UTF-16 code units, code points, and extended grapheme clusters; use `int`-accepting APIs for supplementary characters and regex `\X` when grapheme segmentation is needed. Unicode 17.0 support is a stable platform API in JDK 26, though fonts, databases, clients, and external libraries still need to be verified separately.

## References

- [Oracle JDK 26 Release Notes – Support for Unicode 17.0](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [Java SE 26 API – Character](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html)
- [Java SE 26 API – Character.UnicodeScript](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.UnicodeScript.html)
- [Java SE 26 API – Normalizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html)
- [Java SE 26 API – Bidi](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Bidi.html)
- [Java SE 26 API – Pattern](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html)
- [Unicode 17.0.0 – Unicode Consortium](https://www.unicode.org/versions/Unicode17.0.0/)
- [Unicode 17.0 Release Announcement](https://blog.unicode.org/2025/09/unicode-170-release-announcement.html)
