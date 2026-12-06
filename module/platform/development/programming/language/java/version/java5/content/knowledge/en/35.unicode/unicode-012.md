# Code Point Processing vs. User-Perceived Character Segmentation

## 1. Two different questions when processing text

When processing Unicode, one must determine whether the algorithm is working with **Unicode code values** or with **text units that the user perceives as one character**.

- Code point processing answers the question: which Unicode code values does the string contain?
- Grapheme segmentation answers the question: where are the character boundaries that the user usually perceives?

The two goals are not equivalent. An emoji can consist of multiple code points yet display as one character. An accented letter can be stored as one precomposed code point or as a base letter plus combining marks.

In Java, the `Character`, `String.codePointAt`, `codePointCount`, and `Character.charCount` APIs support code point processing. `BreakIterator` and specialized Unicode libraries support finding text boundaries. Choosing the right level helps avoid splitting surrogate pairs in half, detaching accents from letters, or breaking emoji sequences when slicing, reversing, or placing a cursor.

## 2. UTF-16 code unit, code point, and grapheme cluster

Three units to distinguish:

| Unit | Meaning | Commonly used in Java |
| --- | --- | --- |
| UTF-16 code unit | A 16-bit unit in a string | `char`, `String` indexes |
| Unicode code point | A code value from U+0000 to U+10FFFF | `int`, `codePointAt` |
| Grapheme cluster | A sequence of code points segmented as one character unit | `BreakIterator`, ICU4J, regex `\X` on suitable JDKs |

A BMP code point typically occupies one code unit. A supplementary code point requires two code units: a high surrogate and a low surrogate. A grapheme cluster can consist of one or more code points, and therefore can occupy one or more code units.

There is no one-to-one mapping among these three units. `String.length()` counts code units; `codePointCount()` counts code points; the number of grapheme clusters must be computed by a character boundary segmenter.

## 3. A code point is a code value, not a glyph

A Unicode code point identifies a character or text component in the Unicode standard. It does not directly specify the pixel shape that the user sees.

How it displays also depends on:

- Whether the font has a corresponding glyph.
- Text shaping engine and script rules.
- Diacritic combination, ligatures, and contextual shaping.
- Renderer, platform, and language configuration.
- Emoji presentation and environment support.

One grapheme cluster can be rendered using multiple glyphs; conversely, multiple characters can be combined by a font into a single ligature. Therefore, "one code point", "one grapheme cluster", and "one glyph" are three distinct concepts.

When a product requirement states "limit to 20 characters", determine whether that means 20 code points, 20 grapheme clusters, or 20 other units such as bytes. Do not guess from the word "character".

## 4. Iterating code points with codePointAt and charCount

Code point APIs exist since Java 5. When iterating a String by code point, the index is still a UTF-16 offset; after reading a code point, increment the offset using `Character.charCount`.

~~~java
String text = "A\uD83D\uDE00B";

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);

    System.out.printf("U+%04X%n", codePoint);

    offset += Character.charCount(codePoint);
}
~~~

With the string above, the loop reads three code points: U+0041, U+1F600, and U+0042. Offset advances 1, 2, then 1 code unit respectively.

String's code point methods still operate on UTF-16. If a string contains lone surrogates, `codePointAt` may return that surrogate value itself as an int; `codePointCount` also counts this lone code unit as one element. If the contract requires well-formed text, validate surrogate pairs separately before applying the algorithm.

This iteration avoids splitting valid surrogate pairs in half. It does not yet determine whether a combining mark or emoji modifier belongs to the same grapheme cluster.

## 5. Counting code points is not counting displayed characters

`String.codePointCount(beginIndex, endIndex)` counts the number of code points in a UTF-16 segment. Example:

~~~java
String supplementary = "\uD83D\uDE00";
String decomposed = "e\u0301";

System.out.println(supplementary.length()); // 2 code units
System.out.println(supplementary.codePointCount(
        0, supplementary.length()));        // 1 code point

System.out.println(decomposed.length());    // 2 code units
System.out.println(decomposed.codePointCount(
        0, decomposed.length()));            // 2 code points
~~~

Both strings have length 2, yet their structures differ:

- The supplementary emoji is one code point using two code units.
- The letter e plus combining acute accent is two BMP code points.

The second string is usually displayed as one grapheme cluster. Therefore, codePointCount cannot substitute for counting user-visible characters.

## 6. Grapheme clusters and Unicode segmentation rules

Unicode Standard Annex #29 defines text boundary rules, including Extended Grapheme Cluster (EGC). EGC is designed to be close to the character unit perceived by users in many text operations.

The rules consider Unicode properties and neighboring context, such as:

- Combining a base character with combining marks.
- Certain Hangul Jamo combinations.
- Regional indicators forming flag pairs.
- Emoji modifiers attached to a base emoji.
- Emojis joined by Zero Width Joiner (ZWJ).
- Certain rules for control characters and CR/LF.
- Complex script rules added and adjusted across Unicode versions.

EGC is a text segmentation rule, not glyph recognition or a guarantee that every user perceives every sequence identically in all contexts.

## 7. Combining marks: one visible character can consist of two code points

The letter é can be represented in two Unicode ways:

- NFC precomposed form: U+00E9.
- Decomposed form: U+0065 followed by U+0301 (combining acute accent).

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.codePointCount(0, composed.length()));   // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
~~~

Two strings can look identical yet have different code point counts. If slicing the decomposed string after the letter e, the combining mark may be left behind or attached to the wrong position.

An operation by grapheme cluster keeps the base character and combining mark in the same segment. If business logic requires normalized comparison or storage, normalization is a separate concern and must be specified clearly.

## 8. Emojis can consist of multiple code points

Many emojis are not a single code point. For example:

- Emojis with skin-tone modifiers.
- Emojis with variation selectors to choose presentation.
- Profession or family emojis joined by ZWJ.
- Flags formed from two regional indicators.
- Keycap sequences consisting of a character, variation selector, and combining enclosing keycap.

Therefore, iterating code points can return multiple values for a single grapheme cluster. Slicing after the first code point can leave behind a modifier or selector without its base component.

Do not hard-code a fixed code point count for emojis. Emoji sequences and segmentation rules expand across Unicode versions.

## 9. Hangul and scripts with combining rules

A grapheme cluster is not only a base character plus combining accent. Hangul can be represented by L, V, and T Jamo combined into one syllable. Some other scripts have diacritics, spacing marks, or conjuncts that need segmentation per Unicode rules.

If merely grouping combining marks with a simple rule, an application can miss these structures.

Use a Unicode-based grapheme segmentation implementation instead of writing heuristics like "attach every character belonging to combining marks to the preceding character". When supporting multiple languages, test with data representative of the scripts the product accepts.

## 10. Regional indicators, emoji modifiers, and ZWJ

Some cases where simple code point algorithms commonly fail:

~~~text
Cờ:             regional-indicator-A + regional-indicator-B
Emoji có màu da: emoji-base + skin-tone modifier
Emoji ZWJ:      emoji-A + ZWJ + emoji-B
Keycap:         digit + variation-selector + combining-keycap
~~~

Each component can be its own code point, yet EGC rules can group them into a single cluster.

For example, two regional indicators are typically grouped into one flag. A ZWJ sequence can combine multiple emojis into one cluster. Reversing or slicing between components changes the meaning or display.

## 11. BreakIterator in Java

Java provides `BreakIterator` in package `java.text` to find text boundaries. `getCharacterInstance` returns an iterator for character boundaries:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

String text = "A\uD83D\uDE00e\u0301";

BreakIterator iterator =
        BreakIterator.getCharacterInstance(Locale.ROOT);
iterator.setText(text);

int start = iterator.first();
for (int end = iterator.next();
     end != BreakIterator.DONE;
     start = end, end = iterator.next()) {
    String segment = text.substring(start, end);
    System.out.println(segment);
}
~~~

The start/end values are UTF-16 offsets in the String. They can be used with `substring(start, end)` to extract the segment identified by the iterator.

`BreakIterator` is a standard API requiring no extra dependencies. However, segmentation results depend on the JDK version and the Unicode data used by the runtime. If requirements must cover exact extended grapheme clusters of a specific Unicode version, verify runtime behavior or choose a library with corresponding support. The example uses `Locale.ROOT`, available since Java 6; on older runtimes, an appropriate existing Locale can be passed.

## 12. Counting segments with BreakIterator

The number of segments returned by the iterator can be counted by counting boundaries after the initial position:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

static int countCharacterSegments(String text) {
    BreakIterator iterator =
            BreakIterator.getCharacterInstance(Locale.ROOT);
    iterator.setText(text);

    int count = 0;
    iterator.first();

    while (iterator.next() != BreakIterator.DONE) {
        count++;
    }

    return count;
}
~~~

The function name uses "character segments" because the result is segments according to the BreakIterator implementation. Do not rename it to "count every displayed Unicode character accurately" without confirming the required Unicode version and semantics.

When processing user input, test the product's actual strings: combining marks, Hangul, flags, emoji modifiers, ZWJ, and supported scripts.

## 13. Java regex \X on JDK 9 and later

Java Pattern supports `\X` to match a Unicode extended grapheme cluster starting from JDK 9. This is a concise option when needing to find clusters in a String:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

Pattern grapheme = Pattern.compile("\\X");
Matcher matcher = grapheme.matcher("A\uD83D\uDE00e\u0301");

while (matcher.find()) {
    System.out.println(matcher.group());
}
~~~

`\X` is Java Pattern regex syntax; in a Java string literal it must be written as `"\\X"`. It is not a regex token present in all Java versions, so the JDK 9+ requirement must be noted clearly.

EGC rules still depend on the Unicode version supported by the JDK. If the application needs uniform segmentation across multiple runtimes or needs to explicitly select a Unicode version, consider ICU4J and manage the dependency version.

## 14. When to choose ICU4J?

ICU4J provides rich Unicode APIs, including BreakIterator for character boundaries. It is useful when:

- Consistent grapheme segmentation behavior across runtimes is needed.
- Following an explicitly selected Unicode version is needed.
- The target JDK does not adequately handle the emoji or script cases needing support.
- The application already uses ICU for locale, normalization, or other Unicode operations.

Example using the ICU4J API:

~~~java
import com.ibm.icu.text.BreakIterator;
import com.ibm.icu.util.ULocale;

BreakIterator iterator =
        BreakIterator.getCharacterInstance(ULocale.ROOT);
String text = "A\uD83D\uDE00e\u0301";
iterator.setText(text);

int start = iterator.first();
for (int end = iterator.next();
     end != BreakIterator.DONE;
     start = end, end = iterator.next()) {
    String cluster = text.substring(start, end);
    System.out.println(cluster);
}
~~~

ICU4J is an external library outside the JDK; dependency management and version updates must follow product policy. Choose an ICU version with Unicode data matching the requirements, then test on the application's Unicode test suite.

## 15. Returned offsets remain UTF-16 indexes

Even when segmenting by grapheme cluster, Java's String/BreakIterator APIs still work with UTF-16 offsets. This is an important point when connecting segmentation results to `substring`, selection, or cursor position in a Java API.

Do not confuse:

- Segment count: number of grapheme clusters found by the iterator.
- Start/end offset: UTF-16 index in the String.
- Code point index: position measured by number of code points.
- Byte offset: position in an encoding such as UTF-8.

When an external API returns a byte offset or code point index, convert explicitly before using with `substring`. Do not pass a code point index directly into a method requiring a UTF-16 index.

## 16. Slicing a string by user character limit

If the requirement is to limit to N grapheme clusters, do not use `substring(0, N)` because N is interpreted as a UTF-16 offset. Also do not use `offsetByCodePoints(0, N)` if the goal is N clusters.

BreakIterator can be used to find the ending offset of the Nth cluster:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

static String takeCharacterSegments(String text, int limit) {
    if (limit < 0) {
        throw new IllegalArgumentException("limit must be non-negative");
    }

    BreakIterator iterator =
            BreakIterator.getCharacterInstance(Locale.ROOT);
    iterator.setText(text);

    int end = iterator.first();
    for (int count = 0; count < limit; count++) {
        int next = iterator.next();
        if (next == BreakIterator.DONE) {
            return text;
        }
        end = next;
    }

    return text.substring(0, end);
}
~~~

This example slices by segments recognized by BreakIterator. If the product contract requires EGC according to a specific Unicode version, use an iterator verified to satisfy that requirement.

One must also define how to handle whitespace, newlines, control characters, and byte limits when data is sent over the network or saved to a database.

## 17. Reversing a string by grapheme cluster

If needing to reverse the order of user-visible units, segment first and then reverse the list of segments. Do not reverse each char or each code point.

~~~java
import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

static String reverseCharacterSegments(String text) {
    BreakIterator iterator =
            BreakIterator.getCharacterInstance(Locale.ROOT);
    iterator.setText(text);

    List<String> segments = new ArrayList<String>();
    int start = iterator.first();

    for (int end = iterator.next();
         end != BreakIterator.DONE;
         start = end, end = iterator.next()) {
        segments.add(text.substring(start, end));
    }

    StringBuilder result = new StringBuilder(text.length());
    for (int i = segments.size() - 1; i >= 0; i--) {
        result.append(segments.get(i));
    }

    return result.toString();
}
~~~

This is an example of a segment-based algorithm. The result is accurate to the extent that the segmentation implementation determines the exact boundaries the product needs. For the latest EGC requirements, verify the JDK or use ICU4J.

Reversing grapheme clusters can still produce text that is unnatural linguistically or in layout. Only use when business logic genuinely requires reversing cluster order.

## 18. Normalization and segmentation solve two different tasks

Unicode normalization such as NFC/NFD standardizes certain equivalent representations. Grapheme segmentation determines cluster boundaries. The two steps do not replace each other.

For example, NFC can convert a base-plus-combining-mark sequence into a precomposed code point if an equivalent form exists. However, not every cluster reduces to one code point; ZWJ emojis and many other sequences still consist of multiple code points.

If the system needs to compare equivalent strings, define a normalization policy. If the system needs to slice, count, or place cursors by cluster, use segmentation. A pipeline may need both, yet the order and purpose must be clear.

## 19. Testing with real-world Unicode cases

A test suite should include:

| Group | Example structure | What to test |
| --- | --- | --- |
| ASCII | `A` | One code point, one cluster |
| Supplementary | High + low surrogate | Two code units, one code point |
| Combining | Base + combining mark | Multiple code points in one cluster |
| Hangul | L + V (+ T) Jamo | Hangul composition rules |
| Flag | Two regional indicators | One flag cluster |
| Emoji modifier | Emoji base + skin tone | Modifier attached to base |
| Variation selector | Base + VS16 | Selector in same cluster |
| ZWJ sequence | Emoji + ZWJ + emoji | An emoji sequence can be one cluster |
| Keycap | Digit + VS + enclosing keycap | One multi-code-point cluster |
| CR/LF | CR followed by LF | Control boundary rules |
| Indic conjunct | Indic script components | Segmentation rules per current Unicode |

Use test data matching the target Unicode version. You can refer to Unicode's GraphemeBreakTest.txt test suite for EGC implementations; do not create a few examples yourself and conclude all scripts and emojis are fully supported.

## 20. Display boundaries also depend on the environment

A grapheme cluster is a useful abstraction for text operations, yet does not guarantee one cluster always corresponds to one glyph or one display cell. Font shaping, fallback fonts, bidi algorithm, and renderers can affect how it displays.

For example:

- One cluster can be rendered using multiple glyphs.
- One ligature can merge multiple characters into one glyph.
- An emoji can display in color or monochrome depending on font and platform.
- Text direction can make the display order differ from the storage order in String.

Therefore, Java code should work with segmentation per the Unicode contract; the UI still needs testing with actual renderers and fonts. Do not use grapheme cluster counts to predict exact pixel width.

## 21. Choosing the abstraction according to the goal

| Goal | Appropriate API/tool |
| --- | --- |
| Read Unicode value at UTF-16 offset | `String.codePointAt` |
| Count code points in a segment | `String.codePointCount` |
| Shift offset by number of code points | `String.offsetByCodePoints` |
| Determine number of code units of a code point | `Character.charCount` |
| Find character boundaries using JDK API | `BreakIterator.getCharacterInstance` |
| Match EGC using Java regex | `Pattern\X` on JDK 9+ |
| Unicode segmentation with explicit data version | Version-appropriate ICU4J |
| Normalize Unicode representation | `java.text.Normalizer` |
| Rendering and shaping | Platform's UI/text rendering stack |

Choose the API according to the unit that business logic genuinely wants to process. Code point APIs are sufficient for algorithms needing code values; grapheme segmentation is necessary for user-facing operations such as slicing, counting, cursor movement, and reversing clusters.

## 22. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using length as character count | Counts UTF-16 code units | Use codePointCount or grapheme segmentation per goal |
| Using codePointCount for displayed character limits | Can cut between combining/emoji clusters | Use verified BreakIterator/ICU4J |
| Using offsetByCodePoints to slice N graphemes | N is code points, not clusters | Obtain boundaries from grapheme iterator |
| Thinking code point is a glyph | Mispredicts display | Separate Unicode values from rendering |
| Reversing code points to reverse emojis | ZWJ/modifiers/flags can be broken | Reverse the list of grapheme clusters |
| Grouping combining marks with heuristics | Misses Hangul, Indic, and emojis | Use a Unicode segmentation implementation |
| Thinking normalization automatically solves segmentation | Multi-code-point clusters still remain | Perform both steps for both goals |
| Using BreakIterator without checking JDK | Unicode data/runtime differences | Test target version or use ICU4J |
| Using regex `\X` on old JDKs | Pattern is unsupported | Only use from JDK 9+ |
| Confusing UTF-16 offset with byte/code point index | Cuts at wrong position | Explicitly note the index unit at each API |
| Treating grapheme cluster as screen width | Wrong with shaping and fonts | Measure layout using actual UI renderer |

## 23. Practice exercises

**Exercise 1 — Three ways of counting.** Create a string with ASCII, supplementary emoji, and letters using combining marks. Print length, codePointCount, and segment count from BreakIterator; explain the three results.

**Exercise 2 — Iterating code points.** Write a codePointAt/charCount loop. Record the code point and UTF-16 offset before each read.

**Exercise 3 — Grapheme segmentation.** Use BreakIterator.getCharacterInstance to split strings with combining marks, Hangul, flags, and emoji modifiers. Observe boundaries on the target JDK.

**Exercise 4 — EGC Regex.** On JDK 9+, use Pattern `\X` to find extended grapheme clusters. Compare results with BreakIterator and explain differences if any.

**Exercise 5 — ICU4J.** Use ICU4J BreakIterator to segment ZWJ emoji sequences and Indic conjuncts. Record the ICU/Unicode version used in tests.

**Exercise 6 — Slicing by limit.** Write a function taking the first N grapheme clusters. Verify it does not cut between base/combining marks or emoji sequences.

**Exercise 7 — Reversing clusters.** Compare reversing each char, reversing code points, and reversing grapheme clusters on strings with family emojis, flags, and decomposed letters.

**Exercise 8 — Normalization.** Compare NFC and NFD before segmenting. Determine whether normalization changes the code point count and why segmentation remains a separate step.

**Exercise 9 — Unicode test suite.** Use Unicode's GraphemeBreakTest matching the target data version to test the implementation. Document which cases the runtime fails to meet and how to handle them.

## 24. Key takeaways

- UTF-16 code unit, Unicode code point, and grapheme cluster are three different units.
- `String.length()` counts code units; `codePointCount()` counts code points; grapheme count requires character boundary segmentation.
- Code point identifies a Unicode value, not a glyph or display unit.
- A grapheme cluster can consist of combining marks, Hangul Jamo, regional indicators, emoji modifiers, variation selectors, or ZWJ sequences.
- Use `codePointAt`, `charCount`, and `offsetByCodePoints` for algorithms at the code point level.
- Use `BreakIterator` for JDK character boundaries; verify Unicode behavior per runtime version.
- Java regex `\X` supports extended grapheme clusters from JDK 9+; ICU4J is suitable when tighter control over Unicode segmentation is needed.
- Slicing, reversing, and moving cursors by user-visible characters require grapheme segmentation, not just code point iteration.
- Normalization and segmentation are two different steps; do not assume NFC/NFD turns every cluster into one code point.
- A grapheme cluster does not guarantee one glyph or pixel width; display also depends on font, shaping, and renderer.
