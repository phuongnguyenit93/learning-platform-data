# Preserving String, char, and Code Point Contracts in Java

## 1. Why does the String contract matter during JVM optimization?

Java defines a clear contract for String and CharSequence: a string is viewed as a sequence of 16-bit char values in UTF-16. Public APIs must preserve that meaning even when the JVM changes how it stores data, optimizes string concatenation, or compiles code.

When handling Unicode, three units must be distinguished:

- **UTF-16 code unit**: a 16-bit char value. This is the indexing unit of String.
- **Unicode code point**: a numeric value identifying a position in the Unicode code space. Java represents a code point as an int.
- **UTF-8 byte**: the data unit when encoding a string for transmission or storage.

A character in the Basic Multilingual Plane (BMP), outside the surrogate range, normally occupies one UTF-16 code unit. A supplementary code point, such as many emojis or musical symbols, is represented by a surrogate pair and occupies two code units.

Therefore, never equate String.length(), the number of code points, the number of glyphs the user sees, and the number of encoded bytes. Each number answers a different question.

## 2. String and char under the Java contract

String is immutable: once created, a string cannot be modified. Operations such as replace, concat, substring, or strip return a new String value or an existing value; they do not modify the content of the original object.

char is a 16-bit primitive type used to represent one UTF-16 code unit. A char can be:

- A code unit representing a BMP code point.
- A high surrogate.
- A low surrogate.

A single char cannot represent every Unicode code point. When you need to hold an arbitrary code point, use int.

Example of creating a String containing an emoji using the code point API:

~~~java
int codePoint = 0x1F600;
String emoji = new String(Character.toChars(codePoint));
~~~

Character.toChars converts a code point into one or two UTF-16 chars. For a supplementary code point, the result is a high-surrogate/low-surrogate pair.

Do not cast a code point to char:

~~~java
int codePoint = 0x1F600;
char truncated = (char) codePoint;
~~~

The cast above keeps only the low 16 bits and loses data. If the goal is to create a String, use Character.toChars or StringBuilder.appendCodePoint.

## 3. length and charAt count code units

String.length() returns the number of UTF-16 code units, not the number of Unicode code points.

String.charAt(index) returns a char at position index. If that position is one half of a surrogate pair, the method returns that exact surrogate; it does not automatically pair them.

Example with the string A + U+1F600 + B:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

System.out.println(text.length());
System.out.println(text.charAt(1));
System.out.println(Character.isHighSurrogate(text.charAt(1)));
System.out.println(Character.isLowSurrogate(text.charAt(2)));
~~~

Output:

~~~text
4
?
true
true
~~~

The second line may display a replacement character or an invisible glyph depending on the console, font, and encoding. The two boolean results show that indices 1 and 2 are two halves of the same code point.

String indexing APIs such as charAt, substring, subSequence, indexOf, lastIndexOf, and getChars all operate on UTF-16 code units. This is part of the contract and does not change when the JVM optimizes memory.

## 4. codePointAt, codePointBefore, and codePointCount

When you need to operate by Unicode code points, use the dedicated APIs:

~~~java
int cp = text.codePointAt(index);
int previous = text.codePointBefore(index);
int count = text.codePointCount(beginIndex, endIndex);
~~~

- codePointAt(index) reads the code point starting at the UTF-16 index.
- codePointBefore(index) reads the code point immediately before the UTF-16 index.
- codePointCount(beginIndex, endIndex) counts code points in the UTF-16 range from beginIndex to endIndex, excluding endIndex.

Note: the index parameter of codePointAt and codePointBefore is still a UTF-16 index. codePointCount also takes both bounds as UTF-16 indices. The API returns a code point count or a code point value, but it does not change String's indexing convention.

If codePointAt encounters a high surrogate immediately followed by a valid low surrogate, it combines the pair into an int. If it encounters an unpaired surrogate, it returns that surrogate's value. codePointCount counts each unpaired surrogate as one code point in the counted range.

## 5. chars and codePoints differ

String provides two stream APIs that are easily confused:

| API | Stream elements | Supplementary code point |
|---|---|---|
| chars() | UTF-16 code units widened to int | Two surrogate elements |
| codePoints() | Unicode code points | One int element |

Example:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

int[] units = text.chars().toArray();
int[] points = text.codePoints().toArray();
~~~

For A😀B:

- chars() has four elements: U+0041, U+D83D, U+DE00, U+0042.
- codePoints() has three elements: U+0041, U+1F600, U+0042.

Use chars() when the algorithm genuinely needs each UTF-16 code unit, such as processing a char-index-based format or a protocol defined in terms of UTF-16. Use codePoints() when the algorithm needs to process each Unicode code point.

Do not mechanically replace chars() with codePoints() if the algorithm is processing UTF-16 offsets. Likewise, do not use chars() when the goal is classifying, counting, or transforming code points.

## 6. Iterating over code points properly

The simplest and most readable approach is to use IntStream:

~~~java
text.codePoints().forEach(codePoint -> {
    processCodePoint(codePoint);
});
~~~

If a standard loop is needed, advance the index by the number of UTF-16 code units of the code point just read:

~~~java
for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);
    processCodePoint(codePoint);
    index += Character.charCount(codePoint);
}
~~~

Character.charCount returns 1 for code points in the BMP and 2 for supplementary code points. For an unpaired surrogate, codePointAt returns the surrogate value in the BMP range, so charCount remains 1.

Do not increment index by 1 after each codePointAt if you want to skip the entire supplementary code point. Doing so would read the low surrogate on the next iteration as a separate value.

Even when using codePoints() or the loop above, you must still decide clearly whether the algorithm accepts unpaired surrogates. A String can contain a non-well-formed UTF-16 sequence; code point traversal does not automatically validate the entire data.

## 7. Converting between code point and UTF-16 index

A supplementary code point occupies two code units, so code point offsets and String indices are not interchangeable.

String.offsetByCodePoints(index, offset) takes:

- index: the starting position in UTF-16 code units.
- offset: the number of code points to move.

The result is a UTF-16 index:

~~~java
int end = text.offsetByCodePoints(0, 2);
String prefix = text.substring(0, end);
~~~

For A😀B, moving past the first two code points gives UTF-16 index 3. substring still takes UTF-16 indices, so prefix contains A and the emoji.

If an external API returns a position in code points, you must convert that position to a UTF-16 index before calling substring or charAt. If the API returns a UTF-16 index, do not convert it again.

Conversions such as codePointCount and offsetByCodePoints may have to scan code units across the traversed range. Do not assume they are O(1) lookups. In performance-sensitive loops, maintain a UTF-16 cursor and advance incrementally with Character.charCount to avoid recounting from the beginning.

## 8. Code point is not synonymous with user-perceived character

A Unicode code point is a logical encoding unit, not always a complete display character.

A glyph or grapheme cluster may consist of multiple code points:

- A base letter combined with combining marks.
- An emoji with a skin-tone modifier.
- A family or profession emoji joined by ZERO WIDTH JOINER.
- A flag formed from two regional indicators.

Therefore, codePointCount is not the number of characters the user sees on screen.

If you need to move a cursor in text, truncate strings by visible characters, or limit UI character counts, you must handle grapheme boundaries. BreakIterator.getCharacterInstance(Locale) is an API in the JDK that can serve as a starting point for finding character boundaries; test combining marks, emoji modifiers, ZWJ, and regional indicators against the Unicode version your application needs to support. For full grapheme segmentation according to modern Unicode, choose an implementation committed to your product's Unicode/UAX #29 version.

Do not use length() or codePointCount to enforce visible glyph limits in the UI.

## 9. String comparison does not automatically normalize Unicode

String.equals compares string contents by code units. It does not automatically normalize Unicode and does not perform locale-sensitive comparison.

For example, the letter é can be represented by:

- One code point U+00E9.
- Two code points U+0065 and U+0301.

These two strings may render identically yet have different code unit sequences, so equals returns false before normalization.

If business logic requires comparison by canonical equivalence, use java.text.Normalizer with a chosen normalization form:

~~~java
String nfc = Normalizer.normalize(value, Normalizer.Form.NFC);
~~~

Only normalize when the data contract requires it. Normalization alters the code unit sequence, which can affect hashes, digital signatures, offsets, storage, identifier keys, or original data that must be preserved verbatim. Do not automatically normalize every string simply to optimize or make comparison easier.

String.compareTo is also not a language-aware lexicographical comparison. When locale-specific display ordering is needed, use Collator with the appropriate locale configuration.

## 10. UTF-16 in String and UTF-8 for data exchange

String represents content in UTF-16 code units. When writing to a file, sending over the network, or storing in a protocol, the data must be encoded into bytes using a specific charset.

Use an explicit charset:

~~~java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

Do not rely on the environment's default charset when data must be portable across machines, containers, JVMs, or operating systems. Use StandardCharsets.UTF_8 for protocols requiring UTF-8.

The three quantities are not the same:

| Quantity for A😀B | Value |
|---|---:|
| UTF-16 code units (String.length) | 4 |
| Unicode code points | 3 |
| UTF-8 bytes | 6 |

If data may contain unpaired surrogates and the application must reject invalid data, use CharsetEncoder with CodingErrorAction.REPORT. Convenience methods such as String.getBytes(Charset) may replace invalid input sequences with the charset's replacement bytes. Choosing REPLACE, IGNORE, or REPORT is a protocol contract decision.

Example of a strict UTF-8 encoder:

~~~java
CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

ByteBuffer encoded = encoder.encode(CharBuffer.wrap(text));
~~~

With REPORT, non-well-formed UTF-16 data throws CharacterCodingException instead of being silently replaced.

## 11. Compact Strings since Java 9 and the API contract

Java 9 introduced Compact Strings in HotSpot. The String storage implementation uses a byte array along with a coder to select an appropriate representation:

- Strings completely representable in Latin-1 can be stored using one byte per character.
- Strings requiring the UTF-16 range use the UTF-16 representation.

The goal is to reduce the memory footprint of many common strings and improve cache efficiency. This is a JVM implementation detail, not an API for applications to manipulate directly.

Compact Strings does not alter the public contract:

- String.length still counts UTF-16 code units.
- charAt still returns a char by UTF-16 index.
- substring still takes UTF-16 indices.
- codePointAt and codePoints still handle surrogate pairs according to Unicode.
- equals and hashCode remain based on String content per the Java contract.

Do not access String internals via reflection, Unsafe, or assume the backing field is char[]. Do not infer internal byte counts from length(), do not hold references to the backing array, and do not depend on the internal coder. The JVM may change storage without changing API behavior.

## 12. Preserving semantics when optimizing performance

When optimizing string processing, first identify the unit that the algorithm must preserve:

| Requirement | Appropriate unit/API |
|---|---|
| Reading or slicing by UTF-16 offset | charAt, substring, getChars |
| Processing each code point | codePointAt, codePointBefore, codePoints |
| Counting code points in a range | codePointCount |
| Advancing by code points | offsetByCodePoints |
| Constructing supplementary code points | Character.toChars, StringBuilder.appendCodePoint |
| Handling UTF-8 bytes | StandardCharsets.UTF_8 |
| Checking invalid UTF-16 data on encode | CharsetEncoder with REPORT |
| Canonical equivalence comparison | Normalizer per business policy |
| Finding visible character boundaries | Appropriate grapheme segmentation |

Practical rules:

1. Preserve the index unit at API boundaries. If an API accepts UTF-16 indices, do not silently switch to code point indices.
2. Do not split between a high surrogate and a low surrogate when keeping a code point intact.
3. Use int for code points and char for a single UTF-16 code unit.
4. Use appendCodePoint when appending a code point to a StringBuilder.
5. Only normalize when the data contract requires it.
6. Choose an explicit charset when converting String to bytes.
7. Check for unpaired surrogates when the protocol does not accept such data.
8. Benchmark on realistic workloads instead of relying on guesses about backing arrays or JIT.

If the goal is speedup, compare implementations that have the same inputs, outputs, and semantics. A char loop may be faster yet incorrect if the requirement is to process each code point. Optimization must not change counting units, boundaries, encoding, or observable data.

## 13. Complete example: inspecting String, char, and code points

**File StringCodePointContractDemo.java:**

~~~java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.stream.Collectors;

public class StringCodePointContractDemo {
    private static String formatCodePoints(int[] values) {
        return Arrays.stream(values)
                .mapToObj(value -> String.format("U+%04X", value))
                .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) {
        String text = "A" + new String(Character.toChars(0x1F600)) + "B";
        int[] units = text.chars().toArray();
        int[] codePoints = text.codePoints().toArray();
        int prefixEnd = text.offsetByCodePoints(0, 2);

        System.out.println("UTF-16 length: " + text.length());
        System.out.println("code point count: "
                + text.codePointCount(0, text.length()));
        System.out.println("charAt(1) is high surrogate: "
                + Character.isHighSurrogate(text.charAt(1)));
        System.out.println("charAt(2) is low surrogate: "
                + Character.isLowSurrogate(text.charAt(2)));
        System.out.println("codePointAt(1): U+"
                + Integer.toHexString(text.codePointAt(1)).toUpperCase());
        System.out.println("chars(): " + formatCodePoints(units));
        System.out.println("codePoints(): " + formatCodePoints(codePoints));
        System.out.println("UTF-16 index after 2 code points: " + prefixEnd);
        System.out.println("UTF-8 byte length: "
                + text.getBytes(StandardCharsets.UTF_8).length);

        String composed = "\u00E9";
        String decomposed = "e\u0301";
        System.out.println("canonically equivalent before NFC: "
                + composed.equals(decomposed));
        System.out.println("canonically equivalent after NFC: "
                + Normalizer.normalize(composed, Normalizer.Form.NFC)
                        .equals(Normalizer.normalize(decomposed, Normalizer.Form.NFC)));

        String unpaired = String.valueOf('\uD83D');
        System.out.println("unpaired surrogate code point count: "
                + unpaired.codePointCount(0, unpaired.length()));
        System.out.println("unpaired value is surrogate: "
                + Character.isSurrogate(unpaired.charAt(0)));
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all StringCodePointContractDemo.java
java StringCodePointContractDemo
~~~

Output:

~~~text
UTF-16 length: 4
code point count: 3
charAt(1) is high surrogate: true
charAt(2) is low surrogate: true
codePointAt(1): U+1F600
chars(): U+0041, U+D83D, U+DE00, U+0042
codePoints(): U+0041, U+1F600, U+0042
UTF-16 index after 2 code points: 3
UTF-8 byte length: 6
canonically equivalent before NFC: false
canonically equivalent after NFC: true
unpaired surrogate code point count: 1
unpaired value is surrogate: true
~~~

The example demonstrates that the String API preserves UTF-16 indices even when using code point APIs. chars() emits two separate surrogates, whereas codePoints() combines them into U+1F600. A string with an unpaired surrogate can still exist in String and is counted by codePointCount as one code point; if a protocol requires valid Unicode scalar values, the application must validate separately.

## 14. Common mistakes

- **Treating length() as the number of visible characters:** length() counts UTF-16 code units.
- **Treating char as any Unicode character:** char holds only a single 16-bit code unit.
- **Using char to hold supplementary code points:** use int or surrogate pairs according to the API.
- **Iterating with charAt and incrementing by 1 when code points are needed:** may process the two surrogate halves as two separate elements.
- **Assuming codePointAt takes a code point index:** its parameter is still a UTF-16 index.
- **Assuming codePointCount counts glyphs:** it counts code points, not grapheme clusters.
- **Assuming codePoints() automatically validates Unicode:** unpaired surrogates are still counted and returned as individual values.
- **Using substring with a code point offset:** convert with offsetByCodePoints before slicing.
- **Splitting a string between a surrogate pair:** can produce a non-well-formed UTF-16 string.
- **Assuming equals automatically normalizes Unicode:** equals compares exact contents; use Normalizer when business logic requires it.
- **Using getBytes() without specifying a charset:** results may depend on environment configuration; specify StandardCharsets.UTF_8 when required by the protocol.
- **Silently replacing malformed data:** use CharsetEncoder with REPORT when invalid data must be rejected.
- **Relying on String's internal byte[] or coder:** those are implementation details, not the application contract.
- **Optimizing char loops without measuring and checking semantics:** benchmark with identical results and processing units before changing implementations.

## 15. Key takeaways

String is an immutable sequence of UTF-16 code units. length(), charAt(), substring(), and String indices use UTF-16 indices. char is one code unit; code points require int and supplementary code points use two surrogates. chars() returns each code unit, while codePoints() returns each code point. A code point is still not the grapheme cluster seen by the user. UTF-8 byte length is a different quantity. Java 9's Compact Strings optimizes storage without changing these API contracts. When optimizing for the JVM, preserve the counting units, indices, encoding, normalization, and surrogate handling that the application commits to.

## 16. References

- [String – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html)
- [CharSequence – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html)
- [Character – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html)
- [Normalizer – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
- [BreakIterator – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html)
- [CharsetEncoder – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html)
- [CodingErrorAction – Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CodingErrorAction.html)
- [JEP 254: Compact Strings](https://openjdk.org/jeps/254)
