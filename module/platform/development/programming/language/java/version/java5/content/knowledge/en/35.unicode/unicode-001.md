# Distinguishing Graphemes, Code Points, and UTF-16 Code Units

## 1. Why distinguish the three concepts?

When processing Java strings, a character seen by the user may be formed by one or more Unicode code points; each code point in turn is represented by one or two UTF-16 code units (char). Therefore, the following three counts do not necessarily yield the same result:

- **Grapheme cluster:** the unit closest to a character that the user perceives when reading or moving the cursor.
- **Unicode code point:** a value in the Unicode code space, from U+0000 to U+10FFFF.
- **UTF-16 code unit:** a 16-bit unit represented by Java using the char type.

This difference directly affects String.length(), charAt(), substring slicing, input length validation, display name limits, emoji processing, and conversion to bytes for storage or network transmission.

Java 5 already supports code points outside the BMP through surrogate pairs and provides APIs such as codePointAt, codePointCount, offsetByCodePoints, Character.toChars, and StringBuilder.appendCodePoint. These APIs remain the foundation needed in modern Java.

After this lesson, you will be able to:

- Distinguish between a visible character, a code point, and a UTF-16 code unit.
- Explain why String.length() can be greater than the number of code points.
- Iterate over a string by code point instead of reading each char.
- Slice a string by code point without splitting a surrogate pair in half.
- Recognize cases where slicing by code point still splits a grapheme cluster.
- Distinguish the number of code units from the number of bytes when encoding UTF-8.
- Handle invalid Unicode strings and normalize text when needed.

## 2. Grapheme cluster, code point, and UTF-16 code unit

### 2.1. Grapheme cluster: the unit the user sees

A grapheme cluster is a sequence of code points treated as a single character unit in text operations. A grapheme cluster may consist of:

- A single code point, for example the letter A.
- A base letter plus a combining mark, for example e and a combining acute accent.
- An emoji composed of multiple code points, such as a family emoji joined by ZERO WIDTH JOINER.
- A flag created from two regional indicator code points.

| Content | Code points | Typical grapheme clusters |
| --- | ---: | ---: |
| A | 1 | 1 |
| e + combining acute accent | 2 | 1 |
| Single non-BMP emoji | 1 | 1 |
| Family emoji with ZWJ | Multiple code points | 1 |

The number of grapheme clusters depends on Unicode segmentation rules and the version of Unicode data used by the library. One cannot deduce the number of user-visible characters solely from String.length() or codePointCount().

### 2.2. Unicode code point

Unicode assigns each position in the code space a value called a code point, written in the form U+XXXX. The code space runs from U+0000 to U+10FFFF.

Code points from U+0000 to U+FFFF belong to the Basic Multilingual Plane (BMP). Code points from U+10000 upward belong to supplementary planes.

A related concept is the **Unicode scalar value**: a code point that is not in the surrogate range U+D800 to U+DFFF. Surrogate values are reserved for the UTF-16 encoding scheme, not independent Unicode character values for interchange.

### 2.3. UTF-16 code unit and the char type

In Java, char is a 16-bit UTF-16 code unit. A BMP code point is usually represented by one char; a supplementary code point requires two chars forming a surrogate pair:

- High surrogate is in U+D800 to U+DBFF.
- Low surrogate is in U+DC00 to U+DFFF.
- The two units in the proper order form a supplementary code point.

Therefore, a char is not always equivalent to a complete Unicode character. String stores strings by UTF-16 code unit, while code point APIs help process surrogate pairs as a single code point value.

## 3. Example: one emoji, two code units

A supplementary code point can be created without depending on the encoding of the source code file:

~~~java
int smile = 0x1F600;
String text = new String(Character.toChars(smile));

System.out.println(text.length()); // 2 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 1 code point
System.out.println(Integer.toHexString(text.codePointAt(0))); // 1f600
~~~

The value U+1F600 is represented by a surrogate pair. Therefore:

- length() returns 2 because the string has two chars.
- codePointCount(0, length()) returns 1.
- codePointAt(0) returns the code point value 0x1F600.

If we read each char, we only get the high surrogate at position 0 and the low surrogate at position 1. These two values should not be processed as two independent characters.

## 4. Java 5 APIs for working by code point

Java 5 added the necessary APIs to process supplementary characters.

| API | Effect |
| --- | --- |
| String.codePointAt(index) | Gets the code point starting at the UTF-16 index. |
| String.codePointBefore(index) | Gets the code point immediately before the UTF-16 index. |
| String.codePointCount(begin, end) | Counts the number of code points in the UTF-16 index range. |
| String.offsetByCodePoints(index, offset) | Finds the UTF-16 index after shifting by a number of code points. |
| Character.charCount(codePoint) | Returns 1 or 2 code units needed to represent the code point. |
| Character.toChars(codePoint) | Converts a code point into one or two chars. |
| Character.isHighSurrogate(ch) | Checks whether a char is a high surrogate. |
| Character.isLowSurrogate(ch) | Checks whether a char is a low surrogate. |
| Character.isSurrogatePair(high, low) | Checks whether two chars form a valid surrogate pair. |
| StringBuilder.appendCodePoint(codePoint) | Appends a code point to the builder. |

The indexes of String APIs are still UTF-16 indexes. For example, codePointAt(2) takes code unit position 2, not the third code point.

### 4.1. Iterating a string by code point

Do not use a charAt(i) loop if the goal is to process each code point:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int i = 0; i < text.length();) {
    int codePoint = text.codePointAt(i);
    System.out.println("U+" + Integer.toHexString(codePoint));
    i += Character.charCount(codePoint);
}
~~~

The loop increments the index by the number of code units used by the current code point. The result has three code points: the letter A, the emoji, and the letter B; the number of UTF-16 code units is four.

### 4.2. Iterating backward

When going backward, use codePointBefore and step back by charCount:

~~~java
for (int i = text.length(); i > 0;) {
    int codePoint = text.codePointBefore(i);
    System.out.println(Integer.toHexString(codePoint));
    i -= Character.charCount(codePoint);
}
~~~

codePointBefore(i) reads the code point ending immediately before UTF-16 index i. This approach avoids processing the high and low surrogates as two separate values when the pair is valid.

## 5. Slicing a string: by code unit, code point, and grapheme

### 5.1. substring uses UTF-16 indexes

The methods substring, subSequence, charAt, and setCharAt operate by UTF-16 index. If a supplementary string is sliced in the middle of a surrogate pair, the result may contain a lone surrogate:

~~~java
String emoji = new String(Character.toChars(0x1F600));

String broken = emoji.substring(0, 1);
System.out.println(broken.length()); // 1
System.out.println(Character.isHighSurrogate(broken.charAt(0))); // true
~~~

broken only contains the high surrogate, no longer a complete UTF-16 pair. This is usually not the desired result when slicing displayed text.

### 5.2. Slicing by number of code points

Use offsetByCodePoints to find the UTF-16 index corresponding to the number of code points to keep:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";
int codePointsToKeep = 2;

int end = text.offsetByCodePoints(0, codePointsToKeep);
String prefix = text.substring(0, end);

System.out.println(prefix.codePointCount(0, prefix.length())); // 2
~~~

The resulting segment contains A and the emoji, without splitting the surrogate pair in half. Before calling, ensure the requested number of code points is within range. If the offset goes past the start or end of the string, offsetByCodePoints throws IndexOutOfBoundsException.

### 5.3. Slicing by code point can still split a visible character

For example, the letter é can be represented in two ways:

- Precomposed form: U+00E9.
- Decomposed form: U+0065 (e) followed by U+0301 (combining acute accent).

The decomposed form has two code points but usually displays as one grapheme cluster. If sliced after the first code point, the result only has e and the combining mark is separated from the base letter.

Emoji can also consist of multiple code points combined with variation selectors, skin-tone modifiers, regional indicators, or ZERO WIDTH JOINER. Therefore, slicing by code point only guarantees not splitting a surrogate pair; it does not guarantee keeping a grapheme cluster intact.

## 6. Counting and iterating grapheme clusters

BreakIterator provides text boundary analysis. With getCharacterInstance, you can iterate segments according to the character boundaries supported by the JDK:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

String text = "A e\u0301 B";
BreakIterator iterator =
        BreakIterator.getCharacterInstance(Locale.US);
iterator.setText(text);

int start = iterator.first();
for (int end = iterator.next();
        end != BreakIterator.DONE;
        start = end, end = iterator.next()) {
    String cluster = text.substring(start, end);
    System.out.println(cluster);
}
~~~

The start and end positions are still UTF-16 indexes; BreakIterator determines the boundaries to extract each segment. This API is useful for text operations along character boundaries and belongs to Java SE.

However, segmentation behavior depends on the JDK version and Unicode data. If a product needs to accurately support the latest extended grapheme clusters, especially complex ZWJ emoji sequences, check the behavior on the target runtime. A library implementing a newer version of the Unicode Grapheme Cluster Boundary rules (UAX #29) may be needed if UI requirements exceed what BreakIterator supports on that runtime.

Do not use codePointCount() as the count of visible characters in limits for usernames, messages, or UI if the business requirement is actually the number of grapheme clusters.

## 7. Unicode normalization: same appearance, different strings

Two strings can look identical yet have different code point sequences. For example, a precomposed é and a letter e plus a combining acute accent:

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false
~~~

If business logic requires comparing canonically equivalent forms, normalize to the same normalization form before comparing:

~~~java
import java.text.Normalizer;

String left = Normalizer.normalize(
        composed, Normalizer.Form.NFC);
String right = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);

System.out.println(left.equals(right)); // true
~~~

java.text.Normalizer was added in Java 6, not a Java 5 API. This is still a current Java SE API and its version should be noted if used in code. NFC generally brings canonically equivalent sequences to precomposed form when possible; NFD produces decomposed form. NFKC/NFKD also apply compatibility mappings and can change meaningful distinctions in some data domains.

Normalization does not solve all Unicode comparison issues:

- It does not eliminate visually similar characters with different code points (homoglyphs/confusables).
- It does not replace case-insensitive comparison rules.
- It does not automatically resolve language differences or collation.
- Compatibility normalization should not be applied to all data without considering business requirements.

For identifiers, accounts, or search keys, define a consistent normalization form and comparison rule across all layers; do not let each service choose a different approach on its own.

## 8. UTF-16 code units are not bytes

Java String works in UTF-16 code units, but files and protocols usually store bytes using a charset such as UTF-8. The number of bytes after encoding does not equal String.length() and does not necessarily equal the number of code points either.

~~~java
String text = "A" + new String(Character.toChars(0x1F600));

System.out.println(text.length()); // 3 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 2 code points

byte[] bytes = text.getBytes("UTF-8");
System.out.println(bytes.length); // 5 bytes
~~~

In this example:

- A uses one UTF-16 code unit and one UTF-8 byte.
- The emoji uses one code point, two UTF-16 code units, and four UTF-8 bytes.
- In total there are three code units, two code points, and five bytes.

The getBytes("UTF-8") overload and new String(bytes, "UTF-8") constructor are Java 5 compatible but declare UnsupportedEncodingException; UTF-8 is a required charset on the Java platform. Since Java 7, StandardCharsets.UTF_8 is a more convenient charset constant and avoids string-based charset names.

Do not use length() to check database column byte limits, HTTP payload sizes, or file lengths. Encode using the exact protocol charset first and then check the byte count.

### 8.1. Handling invalid UTF-16 data when encoding

A Java String can contain a lone surrogate if created by slicing operations or malformed data. For protocols that require rejecting bad data rather than silently replacing it, configure CharsetEncoder to report errors:

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;

CharsetEncoder encoder = Charset.forName("UTF-8").newEncoder();
encoder.onMalformedInput(CodingErrorAction.REPORT);
encoder.onUnmappableCharacter(CodingErrorAction.REPORT);

ByteBuffer encoded = encoder.encode(CharBuffer.wrap(text));
byte[] bytes = new byte[encoded.remaining()];
encoded.get(bytes);
~~~

These NIO charset APIs exist since Java 5. REPORT causes the encoder to throw CharacterCodingException when encountering a malformed UTF-16 sequence or an unmappable character, instead of using a replacement sequence.

## 9. Important practical rules

1. Use length() when needing the number of UTF-16 code units, such as indexes for charAt or substring.
2. Use codePointCount() when business requirements count code points.
3. Use codePointAt() and Character.charCount() when iterating over code points.
4. Use offsetByCodePoints() to find slicing boundaries by code point.
5. Use BreakIterator or an appropriate grapheme library when the UI needs to operate on user-visible characters.
6. Use normalization intentionally when comparing canonically equivalent strings.
7. Encode with the charset specified by the protocol; check byte length after encoding.
8. Check surrogate pairs if data may come from untrusted sources or has been sliced.
9. Do not write manual surrogate arithmetic if the Character API already provides the corresponding operation.

## 10. Common mistakes

| False assumption | Reality |
| --- | --- |
| A char is always a complete Unicode character. | char is a UTF-16 code unit; supplementary code points use two chars. |
| String.length() returns the number of user-visible characters. | It returns the number of UTF-16 code units. |
| codePointCount() returns the number of grapheme clusters. | It counts code points; a grapheme can consist of multiple code points. |
| charAt(i) always returns a code point. | It only returns a 16-bit char. |
| substring(0, n) is always Unicode-safe. | n is a UTF-16 index and may fall in the middle of a surrogate pair. |
| Slicing by code point always keeps emoji or accented letters intact. | A grapheme cluster can contain multiple code points. |
| Two visually identical strings are always equal via equals(). | Composed and decomposed forms can differ in code point sequence; consider normalization. |
| String.length() is the number of UTF-8 bytes. | Byte length is only determined after encoding with a specific charset. |
| codePointAt() validates the entire UTF-16 string. | It reads the code point at a position; lone surrogates can still appear in String. |
| Normalization eliminates all Unicode spoofing. | Homoglyphs/confusables and identifier rules require separate handling. |

## 11. Self-check exercises

**Question 1.** Why can a supplementary emoji increase String.length() by 2?

**Answer:** Because UTF-16 represents that code point using a high surrogate and a low surrogate, i.e., two code units.

**Question 2.** What is the difference between length() and codePointCount(0, length())?

**Answer:** length() counts UTF-16 code units; codePointCount counts code points in the range.

**Question 3.** How should the index be incremented when iterating over code points?

**Answer:** Read with codePointAt(index) then increment the index by Character.charCount(codePoint).

**Question 4.** Why can substring(0, 1) produce an invalid Unicode string?

**Answer:** If position 1 lies between a high and low surrogate, the resulting string contains only half of a surrogate pair.

**Question 5.** Is slicing by code point sufficient for visible character limits?

**Answer:** Not yet. A combining sequence or ZWJ emoji can consist of multiple code points while being one grapheme cluster.

**Question 6.** Why might two strings displaying the same letter é not be equal according to String.equals()?

**Answer:** One string may use U+00E9, while the other uses U+0065 and U+0301. NFC normalization can bring them to the same canonical form.

**Question 7.** If a string has 3 UTF-16 code units, is it guaranteed to be 3 UTF-8 bytes long?

**Answer:** No. The byte count depends on the code points and charset; one must encode and then measure the byte array.

## Key takeaways

A grapheme cluster is close to the character the user sees; a code point is a value in the Unicode code space; a UTF-16 code unit is the 16-bit unit represented by Java char. String.length() counts code units, codePointCount() counts code points, and neither method directly counts grapheme clusters. Iterate by code point using codePointAt and Character.charCount; slice by code point using offsetByCodePoints, but use grapheme segmentation when visible characters must be kept intact. UTF-8 length must be measured after encoding, not deduced from length(). Normalization and surrogate validation should be applied according to data requirements.

### References

- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): UTF-16 indexes, code point iteration, count, and offset.
- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): code point, surrogate pair, and supplementary character.
- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): appendCodePoint and mutable string operations.
- [Java SE API — BreakIterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html): character and text boundary analysis.
- [Java SE API — Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html): Unicode normalization forms (Java 6+).
- [Java SE API — CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): character encoding and malformed data handling policies.
- [Unicode Standard Annex #29](https://www.unicode.org/reports/tr29/): Unicode text segmentation and grapheme cluster rules.
