# Code Points, UTF-16 Code Units, and User-Perceived Characters

*Status verified against Java 26 and Unicode 17.0 as of November 27, 2026.*

When processing text, the word "character" can refer to three different units:

1. **UTF-16 code unit**: a 16-bit unit represented in Java by the `char` type.
2. **Unicode code point**: a Unicode code value, for example U+1F600.
3. **Extended grapheme cluster (EGC)**: a cluster of code points that usually corresponds to one character a user perceives when reading, selecting, or deleting text.

These three units do not always have the same count. String.length() counts UTF-16 code units; String.codePointCount() counts code points; and the number of user-perceived characters requires grapheme cluster segmentation.

Java 26 uses Unicode 17.0 for character data, normalization, and text segmentation. JDK 26 also supports Extended Grapheme Clusters in regex according to Unicode Standard Annex #29. This is a standard API capability, not a preview or incubator feature.

## 1. Three Levels of Text Representation

| Unit | Meaning | Typical Java API | Use when |
|---|---|---|---|
| UTF-16 code unit | A 16-bit char value | String.length(), charAt(), chars() | String indexing, UTF-16-level operations |
| Unicode code point | A Unicode code value | codePointAt(), codePoints(), codePointCount() | Classifying, iterating, and processing individual code points |
| Extended grapheme cluster | A cluster of code points per Unicode segmentation rules | BreakIterator.getCharacterInstance(), regex \X | Counting, selecting, moving the cursor, or deleting user-perceived characters |

For example, a Vietnamese accented letter can be stored as a single precomposed code point or as a base letter plus combining marks. An emoji outside the Basic Multilingual Plane requires two UTF-16 code units. A family emoji can consist of multiple emoji and joiner characters while still being segmented into a single grapheme cluster.

Do not use `char` as a synonym for "Unicode character". A `char` is a UTF-16 code unit; it is not sufficient on its own to represent a code point outside the Basic Multilingual Plane and does not fully represent a user-perceived character.

## 2. UTF-16 Code Units and Surrogate Pairs

Java represents `String` contents in UTF-16. A code point in the Basic Multilingual Plane (BMP), from U+0000 to U+FFFF, typically uses one code unit. Supplementary code points, from U+10000 to U+10FFFF, are represented by two code units called a surrogate pair:

- High surrogate: U+D800 to U+DBFF.
- Low surrogate: U+DC00 to U+DFFF.

For example, the emoji 😀 has code point U+1F600. In UTF-16, it requires a high surrogate and a low surrogate. Therefore, String.length() returns 2 even though there is only one code point.

```java
String face = new String(Character.toChars(0x1F600));

System.out.println(face.length());                 // 2 code units
System.out.println(face.codePointCount(0, face.length())); // 1 code point
System.out.printf("U+%X%n", face.codePointAt(0));  // U+1F600
```

Character.toChars(int) converts a code point into one or two `char`s. Use this method when you need to create a String from a code point outside the BMP. Do not cast a code point greater than U+FFFF to `char`, because casting loses information.

### Why can charAt() return only half a character?

```java
String face = new String(Character.toChars(0x1F600));

char first = face.charAt(0);
char second = face.charAt(1);

System.out.println(Character.isHighSurrogate(first)); // true
System.out.println(Character.isLowSurrogate(second)); // true
```

charAt() returns the code unit at the specified index. If the index points to a high surrogate, the result is only the first half of the pair. This matches the API contract because `String` indices are UTF-16 indices, not code point indices.

`Character` methods that accept `char` also cannot classify a complete supplementary code point. When processing code points, use the `int` overloads, such as Character.isLetter(int) or Character.getType(int).

## 3. Iterating Code Points Properly

`String` provides APIs to iterate over code points instead of iterating unit by unit:

- codePointAt(index) reads the code point starting at the UTF-16 index.
- codePointBefore(index) reads the code point immediately before the UTF-16 index.
- codePointCount(beginIndex, endIndex) counts code points in the range specified by UTF-16 indices.
- offsetByCodePoints(index, offset) finds the UTF-16 index after shifting by a number of code points.
- codePoints() creates an IntStream containing the code points.

Example of iterating through all code points:

```java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

text.codePoints().forEach(cp ->
        System.out.printf("U+%04X%n", cp)
);
```

The result is three code points: A, U+1F600, and B. If you use text.chars(), the stream receives four code unit values: A, high surrogate, low surrogate, and B.

| API | Values iterated |
|---|---|
| chars() | Each UTF-16 code unit converted to int, surrogates preserved as-is |
| codePoints() | Combines valid surrogate pairs into one code point; other code units are emitted individually |

An important note: codePointAt() takes a **UTF-16 index**, not a code point index. Similarly, codePointCount() takes two UTF-16 bounds. offsetByCodePoints() takes an initial UTF-16 index and returns a new UTF-16 index. These APIs help avoid splitting a surrogate pair when advancing by code points, but they do not solve splitting between a base character and a combining mark.

### Avoid iterating by char when Unicode processing is needed

The following pattern only iterates over code units:

```java
for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    // ch might be one half of a surrogate pair
}
```

If the goal is to classify or process each code point, use:

```java
text.codePoints().forEach(cp -> {
    if (Character.isLetter(cp)) {
        // Process a letter Unicode code point
    }
});
```

This handles supplementary code points. However, it still processes each code point individually; a letter with combining marks can have multiple code points and will pass through the lambda multiple times.

## 4. A Code Point Is Not Synonymous with a User-Perceived Character

Unicode allows a writing unit to be represented by multiple code points. For example, the letter ấ can be represented by:

- One precomposed code point: U+1EA5.
- Three code points: U+0061 LATIN SMALL LETTER A, U+0302 COMBINING CIRCUMFLEX ACCENT, and U+0301 COMBINING ACUTE ACCENT.

Two strings can look identical while having different numbers of code units and code points:

```java
String composed = "\u1EA5";         // ấ: one code point
String decomposed = "a\u0302\u0301"; // a + circumflex + acute

System.out.println(composed.length());   // 1
System.out.println(decomposed.length()); // 3

System.out.println(composed.codePointCount(0, composed.length())); // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 3
```

In text reading and editing contexts, both are usually considered a single user-perceived character. Unicode models this unit as a **grapheme cluster**. Extended Grapheme Cluster is the recommended default rule in UAX #29 for determining the boundaries of such clusters.

Some common cases:

- Base letter plus combining marks: a + circumflex + acute.
- Emoji plus skin-tone modifier.
- Flag formed from two Regional Indicator code points.
- Emoji sequence with Zero Width Joiner (ZWJ), such as a family emoji.

A grapheme cluster is a rule-based approximation for a "user-perceived character", not a guarantee that every cluster corresponds to exactly one glyph or one linguistic unit in all contexts. Some languages or tasks may require custom segmentation rules.

## 5. ZWJ Emoji Example: Multiple Code Points, One Grapheme Cluster

A family emoji can be represented by four person emoji joined by three U+200D ZERO WIDTH JOINERs:

```java
String family = new StringBuilder()
        .appendCodePoint(0x1F468) // man
        .appendCodePoint(0x200D)  // ZWJ
        .appendCodePoint(0x1F469) // woman
        .appendCodePoint(0x200D)
        .appendCodePoint(0x1F467) // girl
        .appendCodePoint(0x200D)
        .appendCodePoint(0x1F466) // boy
        .toString();

System.out.println(family.length()); // 11 UTF-16 code units
System.out.println(family.codePointCount(0, family.length())); // 7 code points
```

Under Unicode 17 Extended Grapheme Cluster rules, this emoji sequence is segmented as one grapheme cluster. That illustrates three different counts:

| String | UTF-16 code units | Code points | Extended grapheme clusters |
|---|---:|---:|---:|
| A | 1 | 1 | 1 |
| 😀 | 2 | 1 | 1 |
| Precomposed ấ (U+1EA5) | 1 | 1 | 1 |
| a + circumflex + acute | 3 | 3 | 1 |
| Family emoji using ZWJ in the example above | 11 | 7 | 1 |

If an application limits the number of "characters" a user enters, using the number of grapheme clusters is more appropriate than String.length() or codePointCount(). If limiting storage capacity or payload size, measure the byte count under the specific charset; grapheme count is not byte count.

## 6. Counting and Splitting Grapheme Clusters with BreakIterator

Java 26 provides BreakIterator.getCharacterInstance() to find character boundaries. Java 26's default implementation follows Unicode Extended Grapheme Cluster breaks in UAX #29.

Example of splitting a string into grapheme clusters:

```java
import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class GraphemeSegments {
    static List<String> splitGraphemes(String text) {
        BreakIterator iterator =
                BreakIterator.getCharacterInstance(Locale.ROOT);
        iterator.setText(text);

        List<String> clusters = new ArrayList<>();
        int start = iterator.first();

        for (int end = iterator.next();
             end != BreakIterator.DONE;
             start = end, end = iterator.next()) {
            clusters.add(text.substring(start, end));
        }

        return List.copyOf(clusters);
    }

    static int countGraphemes(String text) {
        return splitGraphemes(text).size();
    }
}
```

The indices returned by BreakIterator are offsets into the UTF-16 string. Because the boundaries are determined by grapheme clusters, using them with substring(start, end) extracts whole clusters without splitting inside a surrogate pair or combining sequence under the active segmentation rules.

You can use BreakIterator for:

- Moving the cursor by user-perceived character.
- Deleting one grapheme cluster with the Backspace key.
- Selecting a cluster when dragging the mouse or navigating with the keyboard.
- Counting visible characters in an input field.
- Truncating text by a grapheme cluster limit.

Do not use BreakIterator.getWordInstance() to count characters. Word iterators and character iterators analyze two different kinds of boundaries. Also do not use the character iterator for a source code tokenizer; the API documentation targets the default iterators for natural-language text.

## 7. Using Regex \X and Boundary \b{g}

Java regex supports two constructs for Extended Grapheme Clusters:

- \X: matches one extended grapheme cluster.
- \b{g}: matches at an extended grapheme cluster boundary.

In a Java string literal, you must write two backslashes to pass \X to the regex engine:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class RegexGraphemes {
    private static final Pattern GRAPHEME = Pattern.compile("\\X");

    static List<String> split(String text) {
        List<String> result = new ArrayList<>();
        Matcher matcher = GRAPHEME.matcher(text);

        while (matcher.find()) {
            result.add(matcher.group());
        }

        return List.copyOf(result);
    }
}
```

You can use \X when you want to leverage the regex API in a string-processing pipeline. BreakIterator is often easier to read when the application needs to work directly with boundary positions and offsets. Both approaches are based on Extended Grapheme Clusters; check the runtime's Unicode version if segmentation results must be consistent across multiple JDKs.

Do not confuse \b with \b{g}. \b is a word boundary according to regex word-character definitions; \b{g} is a grapheme cluster boundary. They serve different purposes.

## 8. Choosing the API by the Unit You Need to Process

| Requirement | Recommended API | Reason |
|---|---|---|
| Get the code unit at a UTF-16 position | charAt(index) | Returns a single char |
| Read the code point at a UTF-16 offset | codePointAt(index) | Combines valid surrogate pairs |
| Iterate code points | codePoints() | Avoids handling two surrogate halves separately |
| Count code points | codePointCount(begin, end) | Counts code points in a UTF-16 range |
| Advance index by code points | offsetByCodePoints(index, offset) | Does not split a surrogate pair |
| Count/split user-perceived characters | BreakIterator.getCharacterInstance() or regex \X | Based on Extended Grapheme Clusters |
| Measure UTF-8 payload | getBytes(StandardCharsets.UTF_8).length | Counts bytes after encoding |

Example of selecting the first two code points in a mixed string:

```java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

int end = text.offsetByCodePoints(0, 2);
String firstTwoCodePoints = text.substring(0, end);
```

`end` is the UTF-16 offset after A and the emoji. This does not split inside a surrogate pair. However, if the first two code points are `a` and combining circumflex, `substring` can still end in the middle of a grapheme cluster. When you need to slice by user-perceived characters, use boundaries from BreakIterator or \X.

## 9. Unicode Normalization Is a Separate Issue from Grapheme Segmentation

Two strings can look identical yet have different code point sequences. For example, precomposed `ấ` and the form `a` plus two combining marks typically have a canonical equivalence relationship.

String.equals() compares exact sequences of code units; it does not automatically normalize Unicode. If business logic needs to compare canonically equivalent forms, you can normalize both to the same form using Normalizer:

```java
import java.text.Normalizer;

String composed = "\u1EA5";
String decomposed = "a\u0302\u0301";

System.out.println(composed.equals(decomposed)); // false

String normalizedA =
        Normalizer.normalize(composed, Normalizer.Form.NFC);
String normalizedB =
        Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(normalizedA.equals(normalizedB)); // true
```

Common forms:

- NFC: canonical decomposition followed by canonical composition; typically useful for storing text in a compact normalized form.
- NFD: canonical decomposition.
- NFKC and NFKD: include compatibility decomposition/composition; can lose meaningful distinctions in some texts.

Normalization is not grapheme segmentation. It can change code point sequences, but it is not a tool for counting user-perceived characters. Do not arbitrarily normalize binary data, tokens, signatures, passwords, or opaque identifiers; apply it only when the data contract and security policy allow.

Java 26 updates Normalizer data to Unicode 17.0 and UAX #15. When exact compatibility across systems is required, standardize on the normalization form and Unicode version or test on the target runtime.

## 10. UTF-8 Byte Count Is Not Character Count

`String` is a UTF-16 sequence at the API level. When transmitted over a network or written to a file, text is usually encoded into bytes using UTF-8. One Unicode scalar value can take from one to four UTF-8 bytes; one grapheme cluster can contain multiple scalar values and therefore take even more bytes. A lone surrogate is not a valid scalar value for UTF-8 encoding.

```java
import java.nio.charset.StandardCharsets;

String text = "A" + new String(Character.toChars(0x1F600));

int utf16Units = text.length();
int codePoints = text.codePointCount(0, text.length());
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length;

System.out.println(utf16Units);
System.out.println(codePoints);
System.out.println(utf8Bytes);
```

Use an explicit charset such as StandardCharsets.UTF_8 when encoding/decoding exchanged data. Do not use the grapheme cluster count to check byte limits of an HTTP payload or database column. If a form needs to limit both user experience and storage size, apply two independent checks: grapheme cluster count and byte count after encoding.

## 11. Unicode 17.0 in Java 26 and Compatibility

JDK 26 upgrades Unicode support to **Unicode 17.0**:

- Character uses Unicode Character Database 17.0, adding 4,803 characters and four new scripts.
- Normalizer supports the corresponding version of Unicode Standard Annex #15.
- Bidi includes updates per Unicode Standard Annex #9.
- java.util.regex supports Extended Grapheme Clusters per UAX #29.

This affects recognition of new characters, letter/digit classification, character names, normalization, and grapheme boundaries. A new code point may be recognized differently between JDK 25 and JDK 26 because the two releases use different Unicode versions.

When deploying across multiple runtimes:

1. Document the JDK release and the Unicode version supported by the runtime.
2. Use the same JDK version in testing and production if logic depends on new Unicode properties.
3. Test characters from new scripts, combining marks, emoji modifiers, regional indicators, and ZWJ sequences.
4. If the client and server use different Unicode versions, do not assume they always count or segment every new string identically.
5. Consider upgrading the JDK when you need support for characters added after Unicode 17.0.

Unicode continues to be updated independently of Java releases. Therefore, "a valid code point" and "the runtime knows the properties of that code point" are two distinct issues. Do not hard-code character lists or assume every JDK has identical Unicode data.

## 12. Testing Edge Cases

A text test suite should include at least the following cases:

- ASCII: one code unit, one code point, one grapheme cluster.
- Supplementary code point: one code point, two UTF-16 code units.
- Precomposed accented letters and decomposed forms.
- Emoji with skin-tone modifier.
- Flags formed from two Regional Indicators.
- Emoji ZWJ sequences.
- Strings with consecutive combining marks.
- UTF-16 containing unpaired surrogates if input data is untrusted.
- Empty strings and strings containing only combining marks.

Do not test counts alone. Check boundaries when slicing strings, moving the cursor, backspacing, and enforcing input field length limits. For user text, a bug that cuts inside a surrogate pair or combining sequence can corrupt rendering even when the code runs without throwing an exception.

A Java `String` can contain unpaired surrogates. codePoints() combines valid surrogate pairs; an unpaired surrogate is emitted as an individual value. If the system requires well-formed Unicode text, validate UTF-16 before encoding or storing it. Do not assume that calling codePoints() automatically validates the string.

You can check surrogate pairs by iterating over code units:

```java
static boolean isWellFormedUtf16(String text) {
    for (int i = 0; i < text.length(); i++) {
        char ch = text.charAt(i);

        if (Character.isHighSurrogate(ch)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i++; // Skip the paired low surrogate.
        } else if (Character.isLowSurrogate(ch)) {
            return false; // Low surrogate without a preceding high surrogate.
        }
    }
    return true;
}
```

If you need the encoder to report errors instead of silently replacing invalid data, use `CharsetEncoder` with `CodingErrorAction.REPORT`. The policy for handling unpaired surrogates must be defined before writing data to other systems.

## 13. Checklist for Choosing the Right Unit

- [ ] Need UTF-16 storage/index-level operations? Use `char` and String.length() knowing these are code units.
- [ ] Need to handle all code points, including supplementary characters? Use `int`, codePoints(), and `Character` overloads accepting `int`.
- [ ] Need to count user-perceived characters? Use Extended Grapheme Clusters via BreakIterator or regex \X.
- [ ] Need to advance position without splitting a surrogate pair? Use offsetByCodePoints().
- [ ] Need to slice complete grapheme clusters? Use BreakIterator boundary offsets or \X results.
- [ ] Need to compare canonically equivalent text? Choose a normalization form and use the appropriate Normalizer.
- [ ] Need to limit payload size? Count bytes after encoding with the agreed-upon charset.
- [ ] Need to process new Unicode characters? Check the Unicode version supported by the target JDK.
- [ ] Need consistent Unicode data between client and server? Pin the runtime/version or use a Unicode library with an explicit data version.

## References

1. [Oracle Java SE 26 API – Character](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html)
2. [Oracle Java SE 26 API – String](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html)
3. [Oracle Java SE 26 API – BreakIterator](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/BreakIterator.html)
4. [Oracle Java SE 26 API – Pattern](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html)
5. [Oracle Java SE 26 API – Normalizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html)
6. [JDK 26 Release Notes – Support for Unicode 17.0](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
7. [Unicode Standard Annex #29 – Unicode Text Segmentation](https://www.unicode.org/reports/tr29/)
8. [Unicode Standard Annex #15 – Unicode Normalization Forms](https://www.unicode.org/reports/tr15/)
