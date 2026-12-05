# Limitations of char and String.length()

## 1. Why doesn't char represent every Unicode character?

In Java, the primitive `char` type is 16 bits wide and represents a UTF-16 code unit. It is not enough to directly represent every Unicode value. Code points outside the Basic Multilingual Plane (BMP) require two char units, called a surrogate pair.

Similarly, `String.length()` returns the number of UTF-16 char units in the string, not the number of Unicode code points and certainly not the number of characters the user sees. Therefore, a string can have a length of 2 yet contain only one code point; or have multiple code points yet be perceived by the user as one displayed character.

This lesson focuses on the limitations of char and String.length, how to safely iterate Unicode, and choosing APIs based on the type of unit to count. Code point APIs such as `String.codePointAt()`, `codePointCount()`, `offsetByCodePoints()`, and `StringBuilder.appendCodePoint()` have existed since Java 5 and still apply in modern Java.

After this lesson, you will be able to:

- Distinguish UTF-16 code unit, Unicode code point, and grapheme cluster.
- Explain why char and String.length cannot count every displayed character.
- Identify surrogate pairs and lone surrogates.
- Iterate a String by code point without splitting a surrogate pair in half.
- Distinguish char indexes from code point indexes.
- Use BreakIterator when character boundaries by locale are needed.
- Understand Unicode normalization and its effect on string comparison.
- Distinguish the number of UTF-16 units from the number of bytes when encoding.
- Choose a handling approach suitable for the Java 5 baseline and modern JDKs.

## 2. Three concepts to separate

| Concept | Definition | Example |
| --- | --- | --- |
| UTF-16 code unit | A 16-bit unit represented by Java char | An ordinary char or half of a surrogate pair |
| Unicode code point | A Unicode code value from U+0000 to U+10FFFF | U+0041 is A; U+1F600 is an emoji |
| Grapheme cluster | A text unit that a reader usually perceives as one character | A base letter plus combining marks; an emoji with modifier or ZWJ sequence |

A grapheme cluster can consist of one or more code points. A code point can require one or two UTF-16 code units. Therefore, these three counts do not necessarily equal each other.

Examples:

~~~text
A
- 1 code point
- 1 UTF-16 code unit
- 1 grapheme cluster

U+1F600
- 1 code point
- 2 UTF-16 code units
- 1 grapheme cluster

e + combining acute accent
- 2 code points
- 2 UTF-16 code units
- thường hiển thị như 1 grapheme cluster
~~~

When speaking of "string length", one must determine whether one needs the number of UTF-16 units for Java index operations, the number of code points for Unicode analysis, or the number of grapheme clusters to count displayed characters. There is no single count suitable for every purpose.

## 3. char is a UTF-16 unit

The `char` type in Java is an unsigned 16-bit integer type with a value range from 0 to 65535. In Unicode text, it usually represents one UTF-16 code unit.

For code points belonging to the BMP and outside the surrogate range, one char can represent the full code point. For supplementary code points, two chars are needed:

- High surrogate lies in the range U+D800 to U+DBFF.
- Low surrogate lies in the range U+DC00 to U+DFFF.
- The two values combine according to UTF-16 rules to represent a code point greater than U+FFFF.

~~~java
char latin = 'A';
char high = (char) 0xD83D;
char low = (char) 0xDE00;

System.out.println((int) latin); // 65
System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
~~~

You cannot assign code point U+1F600 directly to a char variable because that value exceeds the 16-bit range. Use int to store code points, or use a String/char[] containing surrogate pairs when representing UTF-16 text.

## 4. String.length() counts code units, not code points

`String.length()` returns the number of UTF-16 char units in the String. For content consisting only of ordinary BMP characters, this number usually matches the number of code points. For supplementary characters, one code point occupies two char units so length increases by 2.

~~~java
String text = new String(Character.toChars(0x1F600));

System.out.println(text.length()); // 2
System.out.println(text.codePointCount(0, text.length())); // 1
~~~

`Character.toChars(int)` and `String.codePointCount(int, int)` exist since Java 5. The example creates a String from a supplementary code point and then compares the two ways of counting.

This is not a bug in String.length. The method was designed to return the number of char units, matching the indexes used by traditional String APIs. The mistake lies in interpreting the result as the number of Unicode characters or user-visible characters.

## 5. Why does Java use char indexes?

String APIs such as `charAt(index)`, `substring(begin, end)`, `indexOf()`, and `length()` use indexes measured in UTF-16 units. This keeps the indexing model consistent for Java string data and allows access to each char unit.

Consequences:

- `charAt(i)` returns a char, which may be half of a surrogate pair.
- `substring(a, b)` slices by char index and does not automatically ensure the cut point lies between two code points.
- `indexOf(char)` searches for a char unit; the overload taking String searches for a substring by sequence of code units.
- `length()` indicates the end position under the char indexing system.

~~~java
String text = new String(Character.toChars(0x1F600));

char first = text.charAt(0);
char second = text.charAt(1);

System.out.println(Character.isHighSurrogate(first)); // true
System.out.println(Character.isLowSurrogate(second));  // true
~~~

If we take `text.substring(0, 1)`, the result only contains the high surrogate without the low surrogate. That is an unpaired, incomplete UTF-16 string. Avoid slicing strings arbitrarily by length when data may contain supplementary code points.

## 6. Surrogate pairs and the code point combining formula

Given high surrogate H and low surrogate L, the code point is calculated according to UTF-16 rules:

\[
\text{codePoint} =
0x10000 + ((H - 0xD800) \ll 10) + (L - 0xDC00)
\]

In normal code, use Character's APIs instead of implementing the formula manually:

- `Character.isHighSurrogate(char)` checks for a high surrogate.
- `Character.isLowSurrogate(char)` checks for a low surrogate.
- `Character.isSurrogatePair(char, char)` checks for a valid pair.
- `Character.toCodePoint(high, low)` combines the pair into a code point.
- `Character.charCount(codePoint)` returns the number of chars needed to represent a valid code point.

~~~java
char high = (char) 0xD83D;
char low = (char) 0xDE00;

if (Character.isSurrogatePair(high, low)) {
    int codePoint = Character.toCodePoint(high, low);
    System.out.println(Integer.toHexString(codePoint)); // 1f600
}
~~~

These APIs help avoid confusing a surrogate with a complete character. However, merely combining surrogate pairs is still not enough to count grapheme clusters because a cluster can contain multiple code points.

## 7. Iterating a String by code point

Do not iterate char by char if the goal is to process each Unicode code point. You can use `codePointAt(index)` and increment the index by `Character.charCount(codePoint)`.

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.println(Integer.toHexString(codePoint));

    index += Character.charCount(codePoint);
}
~~~

The loop reads one code point at the char index position, then jumps 1 or 2 char units depending on the code point. Do not simply increment index by 1 after each read if you want to keep surrogate pairs intact.

A String can contain an unpaired lone surrogate. In that case codePointAt returns the value of that char unit as an individual code value; it does not automatically fix malformed data. If input comes from an untrusted source, decide whether to accept, replace, or reject invalid UTF-16 strings according to system requirements.

## 8. codePointAt, codePointBefore, and codePointCount

The code point methods use char indexes as start/end positions:

| Method | Meaning |
| --- | --- |
| `codePointAt(index)` | Returns the code point starting at char index |
| `codePointBefore(index)` | Returns the code point immediately before char index |
| `codePointCount(begin, end)` | Counts code points in the char range [begin, end) |
| `offsetByCodePoints(index, offset)` | Shifts position by a number of code points, returning a char index |

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

int count = text.codePointCount(0, text.length()); // 3
int first = text.codePointAt(0);                   // U+0041
int last = text.codePointBefore(text.length());     // U+0042

int charIndexOfThirdCodePoint =
        text.offsetByCodePoints(0, 2);              // 3
~~~

In this example, three code points occupy a total of four char indexes: A uses one, the emoji uses two, and B uses one. The position of the third code point is char index 3.

A method name having "codePoint" does not mean every index parameter is measured in code points. begin/end/index are still UTF-16 indexes; only offset is the number of code points to shift.
## 9. offsetByCodePoints helps move without splitting surrogate pairs

When needing to find the position after a number of code points, use `offsetByCodePoints(index, offset)` instead of adding directly to a char index.

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

int startOfSecond = text.offsetByCodePoints(0, 1);
int afterSecond = text.offsetByCodePoints(startOfSecond, 1);

System.out.println(startOfSecond); // 1
System.out.println(afterSecond);   // 3
System.out.println(text.codePointAt(startOfSecond)); // 0x1F600
~~~

This method still accepts an index in UTF-16 units and returns an index in UTF-16 units. Only the offset parameter is the number of code points to move. If the index or target position is outside the string bounds, the method throws IndexOutOfBoundsException.

When slicing a string by number of code points, offsetByCodePoints can be used to compute the end point before passing to substring. This approach keeps surrogate pairs intact, yet can still cut in the middle of a grapheme cluster consisting of multiple code points.

## 10. Using codePointAt and appendCodePoint with StringBuilder

`StringBuilder` has APIs for working with code points:

- `appendCodePoint(int)` appends a valid code point to the end of the builder.
- `codePointAt(index)` reads the code point at the char index.
- `codePointBefore(index)` reads the code point before the char index.
- `codePointCount(begin, end)` counts code points in the range.
- `offsetByCodePoints(index, offset)` shifts position by code points.

~~~java
StringBuilder builder = new StringBuilder();
builder.append("Status: ");
builder.appendCodePoint(0x1F600);

String result = builder.toString();

System.out.println(result.length()); // 10 đơn vị UTF-16
System.out.println(result.codePointCount(0, result.length())); // 9 code point
~~~

In the example, the prefix "Status: " has 8 code units and one emoji code point occupies 2 code units, so length is 10; the total number of code points is 9. The example also shows one should not equate code point count with length.

The code point APIs on StringBuilder exist since Java 5. If processing Unicode content, prefer these methods instead of manually combining surrogates with arithmetic.

## 11. Grapheme cluster: one displayed character can consist of multiple code points

A code point is a Unicode code unit value, but users usually perceive characters by grapheme cluster. A grapheme cluster can contain:

- A simple single code point.
- A base character plus one or more combining marks.
- An accented letter represented by multiple code points.
- An emoji plus a skin-tone modifier.
- An emoji sequence linked by Zero Width Joiner (ZWJ).
- A pair of regional indicators representing a flag.

For example, the letter "é" can be represented in two ways:

- Precomposed form U+00E9: one code point.
- Decomposed form U+0065 U+0301: letter e and combining acute accent, two code points.

Both usually display identically, yet the number of code points and sequence of UTF-16 code units differ. Similarly, a family emoji can be one grapheme cluster consisting of multiple linked code points.

Therefore:

- `length()` does not count grapheme clusters.
- `codePointCount()` also does not count grapheme clusters.
- To slice or count by displayed characters, an appropriate grapheme segmentation algorithm is needed.

## 12. BreakIterator for character boundaries

`java.text.BreakIterator` provides a mechanism to find text boundaries by character, word, sentence, or line. For character boundaries, use `BreakIterator.getCharacterInstance()`.

~~~java
import java.text.BreakIterator;

String text = "e\u0301";
BreakIterator iterator = BreakIterator.getCharacterInstance();
iterator.setText(text);

int start = iterator.first();
int end;

while ((end = iterator.next()) != BreakIterator.DONE) {
    String cluster = text.substring(start, end);
    System.out.println(cluster);
    start = end;
}
~~~

BreakIterator helps avoid cutting between certain character combinations that users perceive as one unit. However, the result depends on the JDK version, Unicode data, and segmentation rules supported by the implementation. Do not assume every version fully handles ZWJ emojis or all latest grapheme rules.

If a product needs to count displayed characters accurately according to current Unicode standards, specify the Unicode version/segmentation algorithm clearly, test with an appropriate dataset, and consider a specialized library. Do not substitute String.length or codePointCount for BreakIterator and call that result the number of graphemes.

## 13. Unicode normalization: same appearance, different code point sequences

Unicode allows certain characters to be represented by a precomposed code point or by a base character plus combining marks. Therefore, two Strings that look identical may not be equal when using `String.equals()`.

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.length());            // 1
System.out.println(decomposed.length());          // 2
~~~

`java.text.Normalizer` provides Unicode normalization. This API was added in Java 6, so it should be explicitly noted when the module uses Java 5 as its historical baseline.

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);

System.out.println(normalized.equals(composed)); // true
~~~

NFC typically combines composable sequences into a precomposed normalized form; NFD decomposes into a canonically equivalent form. NFKC and NFKD also apply compatibility equivalence, which can alter representations more broadly. Choose the form according to the application's data rules; do not arbitrarily normalize every string.

Normalization can change length and codePointCount. If storing index positions, offsets, or annotations attached to text, determine whether they belong to the pre-normalization or post-normalization version of the string.

## 14. String comparison and business rules

`String.equals()` compares content by UTF-16 code unit sequence. It does not automatically apply canonical equivalence, normalization, locale collation, or case-insensitive rules.

Before comparing user-entered text, determine the requirement:

- Exact comparison by code sequence: use equals.
- Canonically equivalent comparison: normalize both to the same form and then compare.
- Case-insensitive comparison: use appropriate case folding rules; do not assume toUpperCase with the system locale is sufficient for all languages.
- Language-specific sorting: use Collator with the appropriate locale instead of comparing code unit order.

Do not use normalization or strip accents if doing so alters the meaning of an identifier. For usernames, business keys, or authentication data, the canonicalization policy must be defined consistently at both creation and lookup.

## 15. String.length is not the number of bytes

String stores text according to Java's UTF-16 model; the byte count depends on the charset used during encoding. The same string can produce different byte counts when encoded as UTF-8, UTF-16, or another charset.

~~~java
String text = "A" + new String(Character.toChars(0x1F600));

int utf16Units = text.length();
int codePoints = text.codePointCount(0, text.length());
int utf8Bytes = text.getBytes("UTF-8").length;

System.out.println(utf16Units); // 3
System.out.println(codePoints); // 2
System.out.println(utf8Bytes); // 5
~~~

In the example, the letter A uses one UTF-8 byte and emoji U+1F600 uses four UTF-8 bytes, totaling 5 bytes. length is 3 UTF-16 units and codePointCount is 2.

If a payload limit by bytes is needed, encode with the target charset and measure the byte count or use CharsetEncoder. Do not use length as a size limit for HTTP payloads, files, or network messages.

In Java 5, `getBytes("UTF-8")` can be used; this method declares UnsupportedEncodingException. UTF-8 is a standard charset supported by Java runtimes, yet code still has to handle the checked exception per the API signature. Newer JDKs have StandardCharsets.UTF_8 to avoid String-based charset names; StandardCharsets was added in Java 7.

## 16. Handling input data with unpaired surrogates

A Java String can contain a surrogate char without its corresponding pair. This can happen when a string is constructed manually from char[], sliced between a surrogate pair, or comes from invalid data.

~~~java
String malformed = new String(new char[] {
        (char) 0xD83D,
        'A'
});

System.out.println(malformed.length()); // 2
System.out.println(malformed.codePointCount(
        0, malformed.length())); // 2
System.out.println(Character.isHighSurrogate(
        malformed.charAt(0))); // true
~~~

A lone surrogate does not form a valid UTF-16 pair. Code point methods do not automatically fix it; when no matching pair exists, the char unit is counted separately in the code point result.

At data entry or encoding boundaries, decide an explicit policy: reject malformed strings, substitute with a replacement character, or preserve them to handle at a lower layer. Do not silently strip surrogates, as that can alter data and misalign text positions.
## 17. Slicing strings by code point

If the requirement is to limit the number of code points, do not use `substring(0, max)` because max here will be interpreted as a char index. Compute the end point using `offsetByCodePoints()`.

~~~java
public static String truncateByCodePoints(String text, int maxCodePoints) {
    if (text == null) {
        return null;
    }
    if (maxCodePoints < 0) {
        throw new IllegalArgumentException("maxCodePoints must be >= 0");
    }

    int count = text.codePointCount(0, text.length());
    if (count <= maxCodePoints) {
        return text;
    }

    int end = text.offsetByCodePoints(0, maxCodePoints);
    return text.substring(0, end);
}
~~~

This method does not cut between a surrogate pair. However, it can still cut between a base character and a combining mark, or between components of a ZWJ emoji. If the requirement is to limit the number of displayed grapheme clusters, use appropriate grapheme boundaries instead of codePointCount.

One must also define a policy for strings containing lone surrogates. codePointCount still counts an unpaired unit as a separate value; if the system requires valid Unicode text, validate before slicing.

## 18. Slicing by grapheme cluster with BreakIterator

When the UI needs to limit the number of user-perceived characters, BreakIterator can provide boundaries via the character instance.

~~~java
import java.text.BreakIterator;

public static String truncateByCharacterBoundary(
        String text, int maxSegments) {

    if (text == null) {
        return null;
    }
    if (maxSegments < 0) {
        throw new IllegalArgumentException("maxSegments must be >= 0");
    }

    BreakIterator iterator = BreakIterator.getCharacterInstance();
    iterator.setText(text);

    int boundary = iterator.first();
    int segments = 0;

    while (segments < maxSegments) {
        int next = iterator.next();
        if (next == BreakIterator.DONE) {
            return text;
        }
        boundary = next;
        segments++;
    }

    if (iterator.next() == BreakIterator.DONE) {
        return text;
    }

    return text.substring(0, boundary);
}
~~~

This is an example illustrating how to slice by boundaries provided by BreakIterator. In real applications, test with the languages and emojis the product supports; do not treat every BreakIterator implementation as a complete implementation of every version of the latest extended grapheme cluster rules.

If an ellipsis needs to be added, it must be counted toward the display limit according to UI conventions. An ellipsis can be one code point or three separate periods; this choice affects the displayed character count.

## 19. Counting and processing according to the exact goal

Before choosing an API, state the requirement precisely:

| Requirement | Unit to use | API or approach |
| --- | --- | --- |
| Position to call charAt/substring | UTF-16 code unit | length, charAt, substring |
| Count code points | Unicode code point | codePointCount |
| Iterate code points | Unicode code point | codePointAt + charCount |
| Shift position by code point | Unicode code point | offsetByCodePoints |
| Append a code point to a builder | Unicode code point | appendCodePoint |
| Slice by character boundary | Character boundary/grapheme per implementation | BreakIterator |
| Canonically equivalent comparison | Normalized string | Normalizer then equals |
| Count payload sent over network | Bytes after encoding | Charset/CharsetEncoder |

Do not use an API merely because its name contains the word "character". For example charAt returns a char, codePointAt returns a code point, and BreakIterator finds text boundaries. They serve different classes of problems.

## 20. Limitations when displaying and aligning columns

Even a grapheme cluster is not synonymous with one display column in a terminal. CJK characters often occupy two columns; combining marks may occupy zero separate columns; emojis may display as one or two columns depending on font and environment.

Therefore:

- String.length does not measure display width.
- codePointCount does not measure display width.
- BreakIterator does not provide terminal column counts.
- Formatter width is also not a measurement of East Asian display width.

If table alignment in a terminal is needed, a display width measurement policy matching the terminal/font and Unicode data is required. If displaying in a graphical UI, let the layout engine and font shaping determine actual dimensions instead of aligning manually with length.

## 21. Java 5 APIs and additions in later versions

The module uses Java 5 as the baseline for initial features, while keeping only knowledge that remains valuable today. It is necessary to distinguish when an API appeared so as not to accidentally use a newer API in code that must run on Java 5.

| API | Version | Notes |
| --- | --- | --- |
| `Character.toChars()` | Java 5 | Converts a code point into one or two chars |
| `Character.charCount()` | Java 5 | Number of char units needed for a code point |
| `Character.codePointAt()/toCodePoint()` | Java 5 | Reads and combines code points |
| `String.codePointAt()/codePointCount()` | Java 5 | Reads and counts code points |
| `String.offsetByCodePoints()` | Java 5 | Shifts position by number of code points |
| `StringBuilder.appendCodePoint()` | Java 5 | Appends a code point |
| `BreakIterator` | Java 1.1 and later | Iterates text boundaries |
| `java.text.Normalizer` | Java 6 | Unicode normalization |
| `StandardCharsets.UTF_8` | Java 7 | Standard charset constant, replacing String charset names |
| `String.codePoints()` | Java 8 | IntStream of code points; not present in Java 5 |

APIs added after Java 5 can still be used in applications running modern JDKs, but runtime baselines must be checked. For example, Java 5 in the lesson uses APIs present in Java 5; the Normalizer and StandardCharsets sections explicitly note their version milestones.

Unicode properties and segmentation rules are updated with each JDK. The same new code point may be classified or processed differently on older and newer runtimes. When Unicode compatibility is part of the product contract, pin the JDK baseline and test on the exact deployment runtime.

## 22. Common mistakes

| Incorrect statement or practice | Consequence | Proper practice |
| --- | --- | --- |
| Treating a char as any Unicode character | Cannot directly represent supplementary code points | Use int code point or String containing surrogate pair |
| Treating String.length as user-visible character count | Miscounts emojis and combining sequences | Determine whether code points or grapheme clusters are needed |
| Iterating char and processing each char independently | Splits surrogate pairs in half | Iterate codePointAt and increment char index by charCount |
| Using substring by number of code points | Can cut between a surrogate pair | Compute char index with offsetByCodePoints |
| Thinking codePointCount counts graphemes | Counts combining marks and emoji components separately | Use BreakIterator or appropriate segmentation |
| Thinking BreakIterator handles emojis identically across all JDKs | Results can vary by Unicode data/runtime | Test on baseline JDK and real data |
| Comparing two visually identical strings with equals | Different code unit sequences so returns false | Normalize per policy then compare |
| Using length as a byte limit | Payload may exceed limit | Encode with target charset then measure bytes |
| Ignoring lone surrogates | Invalid data may propagate to other layers | Validate and apply an explicit policy |
| Basing display width on code point count | Misaligns columns with CJK/emoji | Use display width rules per environment |

## 23. Practice exercises

An application accepts a user's display name and needs to limit the name to 12 displayed characters. The data may contain accented letters, combining marks, emojis, and non-BMP characters.

**Questions:**

1. Why does using `name.length() <= 12` fail to meet the requirement?
2. If wanting to limit to 12 code points, which APIs are appropriate?
3. Why can substring(0, 12) cut between a surrogate pair?
4. How to iterate each code point without splitting surrogates?
5. How many code points and typically how many grapheme clusters does a letter e plus combining acute have?
6. Why is codePointCount still not the number of displayed characters?
7. Which API can be used to find character boundaries?
8. Why is it necessary to test BreakIterator on the exact deployment JDK?
9. Are two visually identical NFC and NFD strings guaranteed to make equals return true?
10. If an external API limits requests by UTF-8 bytes, which quantity needs to be measured?
11. If data contains a high surrogate without a low surrogate, what should the system decide?
12. Can the String.codePoints API be used on Java 5?

### Guided answers

1. length counts UTF-16 code units, not grapheme clusters.
2. codePointCount combined with offsetByCodePoints to find the cut point.
3. substring indexes are char indexes; position 12 may fall between high and low surrogates.
4. Use codePointAt(index), then increment index by Character.charCount(codePoint).
5. Two code points, usually one grapheme cluster.
6. A grapheme can consist of multiple code points, such as combining sequences or ZWJ emojis.
7. BreakIterator.getCharacterInstance().
8. Boundaries depend on Unicode data and JDK implementation.
9. No. equals compares code unit sequences; both must be normalized to the same form if business logic requires canonical equivalence.
10. The number of bytes after encoding with UTF-8.
11. Reject, replace, or keep according to the defined text validation policy.
12. No. String.codePoints was added in Java 8.

## 24. Checklist for handling Unicode in String

Before manipulating text, check:

1. **Unit:** does the requirement need UTF-16 units, code points, grapheme clusters, or bytes?
2. **Index:** does the API accept a char index or a code point offset?
3. **Surrogate:** can the data contain supplementary pairs or lone surrogates?
4. **Iteration:** are you iterating with codePointAt and charCount when code points are needed?
5. **Slicing:** can the cut point bisect a surrogate or grapheme?
6. **Display:** do you need to count user-visible characters or align columns?
7. **Boundary:** does BreakIterator satisfy the product's languages and emojis?
8. **Normalization:** is NFC/NFD needed and is this rule consistent during read/write?
9. **Equality:** exact code unit comparison or canonically equivalent?
10. **Encoding:** is byte size limit measured after encoding?
11. **Runtime:** does the API belong to the Java baseline that needs to be supported?
12. **Unicode version:** does the deployment JDK have suitable Unicode data?
13. **Tests:** do tests cover supplementary code points, combining marks, ZWJ emojis, regional indicators, and malformed surrogates?

`char` is a UTF-16 code unit; `String.length()` counts those units to serve Java's traditional indexing system. When needing to work at the Unicode code point level, use the code point APIs available since Java 5; when needing displayed character boundaries, use appropriate segmentation such as BreakIterator and test on the target runtime. Clearly identify the unit to count before slicing, comparing, limiting payloads, or aligning text. These distinctions remain essential when processing String in modern Java.
