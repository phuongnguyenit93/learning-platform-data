# The Basic Multilingual Plane (BMP) and Supplementary Code Points

## 1. Unicode code points and how Java represents text

Unicode assigns a numeric value to each character in its code space. This value is called a **code point**, usually written in the form U+XXXX, for example U+0041 for the letter A and U+1F600 for the grinning face emoji.

Java represents strings using UTF-16. Therefore, the **char** type stores a 16-bit UTF-16 **code unit**, not always a complete code point. Code points in the BMP region are represented by one code unit; supplementary code points outside the BMP require two code units called a surrogate pair.

This difference is very important when processing international text. A piece of code using String.length() or String.charAt() may work properly with basic Latin letters but fail when encountering characters outside the BMP. Java has provided code point APIs since Java 5 and continues to support them in modern versions.

After this lesson, you will be able to:

- Distinguish between a code point, a UTF-16 code unit, and a byte in an encoding.
- Identify the BMP range and the supplementary region.
- Explain the roles of high surrogates and low surrogates.
- Read, iterate, and create code points using the Character and String APIs.
- Avoid assuming a char always represents a complete Unicode character.
- Understand why String indexes are still calculated in UTF-16 code units.

## 2. The Unicode code space

Unicode has a code space from U+0000 to U+10FFFF. It can be divided into two conceptual regions:

| Region | Range | Characteristics |
| --- | --- | --- |
| BMP (Basic Multilingual Plane) | U+0000 to U+FFFF | Code points belonging to the basic plane; most are represented by one UTF-16 code unit |
| Supplementary planes | U+10000 to U+10FFFF | Code points outside the BMP; in UTF-16 represented by two code units |

The BMP contains many widely used scripts, symbols, diacritics, and control characters. Common characters such as Latin letters, most precomposed Vietnamese letters, basic CJK characters, and many symbols lie in the BMP.

The supplementary planes add historical characters, mathematical symbols, musical symbols, emoji, and many other scripts. A modern text-processing application needs to be able to encounter code points in both regions.

### 2.1. Surrogates are not independent text characters

Within the BMP, the range U+D800 to U+DFFF is reserved for surrogates. These values do not represent ordinary Unicode characters (Unicode scalar values); they are used in UTF-16 to encode supplementary code points.

Division of the surrogate range:

- U+D800 to U+DBFF: high surrogate.
- U+DC00 to U+DFFF: low surrogate.

A high surrogate followed by a low surrogate forms a UTF-16 pair representing a code point from U+10000 to U+10FFFF. A surrogate standing alone is an unpaired UTF-16 sequence; it should not be treated as a valid Unicode character for data interchange.

### 2.2. Code space diagram

```text
Unicode code space
U+0000 ---------------------------------------- U+10FFFF
  |                    |                             |
  |        BMP         |      Supplementary          |
  |      U+0000        |       U+10000               |
  |      ...           |       ...                   |
  |      U+D7FF        |       U+10FFFF              |
  |      surrogate     |                             |
  |      U+D800-DFFF   |                             |
  |      ...           |                             |
  |      U+FFFF        |                             |

UTF-16:
BMP scalar value         -> one 16-bit code unit
Supplementary code point -> high surrogate + low surrogate
```

The diagram shows the relationship between the Unicode code space and how UTF-16 represents it. The surrogate range lies within the BMP numerically, but is reserved for the surrogate pair encoding mechanism.

## 3. BMP: Basic Multilingual Plane

The BMP is the first plane of Unicode, consisting of code points with values from U+0000 to U+FFFF. An ordinary BMP code point is represented by exactly one Java char.

Examples:

| Character | Code point | UTF-16 code unit |
| --- | --- | --- |
| A | U+0041 | 0041 |
| é | U+00E9 | 00E9 |
| 中 | U+4E2D | 4E2D |
| € | U+20AC | 20AC |

In Java:

```java
String text = "A\u00E9\u4E2D\u20AC";

System.out.println(text.length()); // 4
System.out.printf("U+%04X%n", (int) text.charAt(0));
System.out.printf("U+%04X%n", (int) text.charAt(1));
```

The example above has four code units and all four are BMP code points outside the surrogate range. Therefore, in this case length() happens to equal the number of code points.

Do not generalize that result to all strings. When there are supplementary code points, one code point occupies two code units so length() is greater than the number of code points.

## 4. Supplementary code points and surrogate pairs

Code points from U+10000 upward cannot be represented by a single char. UTF-16 uses two code units:

1. High surrogate in U+D800 to U+DBFF.
2. Low surrogate in U+DC00 to U+DFFF.

The two code units combine according to the formula:

```text
codePoint = 0x10000
          + ((highSurrogate - 0xD800) << 10)
          +  (lowSurrogate  - 0xDC00)
```

In Java applications, there is no need to compute this formula manually if the Character APIs can be used:

- Character.isHighSurrogate(char)
- Character.isLowSurrogate(char)
- Character.isSurrogatePair(char, char)
- Character.toCodePoint(char, char)
- Character.toChars(int)

Example using emoji U+1F600:

```java
String emoji = "\uD83D\uDE00";

System.out.println(emoji.length()); // 2 UTF-16 code units
System.out.printf("U+%X%n", emoji.codePointAt(0)); // U+1F600
```

The emoji string has two chars, yet represents one code point. The two Unicode escapes are the high surrogate and low surrogate of that UTF-16 pair, respectively.

## 5. char is a code unit, not always a complete character

Java char is 16 bits wide. It can store a BMP code unit or half of a surrogate pair. Therefore, char should not be called the type that stores every Unicode character.

Consider two strings:

```java
String bmp = "A";
String supplementary = "\uD83D\uDE00";

System.out.println(bmp.length());            // 1
System.out.println(supplementary.length());  // 2

System.out.println(bmp.codePointCount(0, bmp.length())); // 1
System.out.println(supplementary.codePointCount(
        0, supplementary.length())); // 1
```

Both strings have one code point, yet the number of UTF-16 code units differs.

### 5.1. length() and codePointCount()

| API | What does it count? | For a string containing U+1F600 |
| --- | --- | --- |
| String.length() | Number of UTF-16 code units | 2 |
| String.codePointCount(begin, end) | Number of code points in the index range | 1 |
| Character.charCount(codePoint) | Number of UTF-16 code units needed for the code point | 2 |

codePointCount() takes start and end indexes in UTF-16 code units, just like other index-based String APIs. The returned result is the number of code points in that segment.

An unpaired surrogate is treated as a single value during Java's code point iteration. If an application requires text to contain valid Unicode scalar values, it must check and reject lone surrogates instead of assuming the code point counting API automatically validates data.

## 6. Reading code points from a String

The codePointAt() and codePointBefore() methods help read code points instead of getting individual chars:

```java
String text = "A\uD83D\uDE00B";

int first = text.codePointAt(0);
int middle = text.codePointAt(1);
int last = text.codePointBefore(text.length());

System.out.printf("first=U+%X%n", first);
System.out.printf("middle=U+%X%n", middle);
System.out.printf("last=U+%X%n", last);
```

Output:

```text
first=U+41
middle=U+1F600
last=U+42
```

codePointAt(1) recognizes the high surrogate at index 1 and the low surrogate immediately after it, then returns the code point U+1F600. codePointBefore() works in the reverse direction from the end position.

If only charAt(1) is used, the result is the high surrogate, not the code point U+1F600.

## 7. Iterating a String by code point

Do not iterate over a string that may contain supplementary code points by incrementing the index by one unit at a time:

```java
for (int i = 0; i < text.length(); i++) {
    char unit = text.charAt(i);
    processChar(unit);
}
```

This loop iterates over each UTF-16 code unit. With a surrogate pair, it calls the processing method twice for the two halves of the same code point.

You can iterate by code point using codePointAt() and Character.charCount():

```java
String text = "A\uD83D\uDE00B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);
    processCodePoint(codePoint);
    index += Character.charCount(codePoint);
}
```

Character.charCount(codePoint) returns 1 for code points in the BMP and 2 for supplementary code points. The index is still an offset in UTF-16 code units; the step size skips the entire surrogate pair in one go.

### 7.1. String.codePoints() in Java 8+

Java 8 added String.codePoints(), returning an IntStream containing code points:

```java
String text = "A\uD83D\uDE00B";

text.codePoints().forEach(codePoint -> {
    System.out.printf("U+%X%n", codePoint);
});
```

This API is convenient when combined with Stream. This is an addition from Java 8; if Java 5 compatible source code is needed, use the codePointAt() and Character.charCount() loop above.

## 8. Creating strings from code points

When the input data is an int code point, use Character.toChars() to convert it into one or two UTF-16 chars:

```java
int codePoint = 0x1F600;
char[] units = Character.toChars(codePoint);
String emoji = new String(units);

System.out.println(emoji);
System.out.println(units.length); // 2
```

Character.toChars() returns an array with one element for a BMP code point and two elements for a supplementary code point. The method checks whether the value is within the code point range supported by Java; out-of-range values cause IllegalArgumentException. If the application requires Unicode scalar values, the surrogate range must still be excluded as shown in the check function below, because checking code point range and checking scalar value are two different conditions.

Code points can be appended to a StringBuilder:

```java
StringBuilder builder = new StringBuilder();
builder.append('A');
builder.appendCodePoint(0x1F600);
builder.append('B');

String result = builder.toString();
System.out.println(result);
```

appendCodePoint() automatically creates the corresponding UTF-16 representation. There is no need to manually combine high and low surrogates with bit operations.

## 9. Checking surrogate pairs and invalid data

When processing data coming from external sources, it may be necessary to detect valid surrogate pairs and lone surrogates:

```java
char high = '\uD83D';
char low = '\uDE00';

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
System.out.println(Character.isSurrogatePair(high, low)); // true

int codePoint = Character.toCodePoint(high, low);
System.out.printf("U+%X%n", codePoint);
```

To check whether a value is a Unicode scalar value, in addition to the code point bounds, the surrogate range must be excluded:

```java
static boolean isUnicodeScalarValue(int value) {
    return value >= Character.MIN_CODE_POINT
            && value <= Character.MAX_CODE_POINT
            && (value < 0xD800 || value > 0xDFFF);
}
```

This distinction is useful at protocol boundaries, stored data, or when validating input. The concept of a code point in the Unicode code space includes the reserved surrogate range; a Unicode scalar value excludes that range.

### 9.1. Lone surrogates

A Java string can contain a high surrogate without a following low surrogate, or a low surrogate without a preceding high surrogate. This can occur when UTF-16 data is sliced mid-pair, created from malformed data, or arrives from a source that does not validate validity.

Example:

```java
String broken = "\uD83D";

System.out.println(broken.length()); // 1
System.out.println(broken.codePointCount(0, broken.length())); // 1
System.out.printf("U+%X%n", broken.codePointAt(0)); // D83D
```

Java's code point APIs do not automatically fix or remove lone surrogates. If the application requires valid Unicode scalar data, it must validate the string according to its own policy before saving or sending it.

## 10. String indexes remain UTF-16 offsets

APIs such as charAt(), substring(), indexOf(), and length() use indexes in UTF-16 code units. Code point APIs such as codePointAt() and codePointCount() do not change String's indexing convention.

Example:

```java
String text = "A\uD83D\uDE00B";

System.out.println(text.length()); // 4 code units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
System.out.println(text.charAt(1)); // high surrogate

int nextIndex = text.offsetByCodePoints(0, 2);
System.out.println(nextIndex); // 3: UTF-16 offset của B
```

offsetByCodePoints(index, count) moves by the number of code points but returns a UTF-16 index. Therefore, do not take the result of codePointCount() and use it directly as a character index for substring().

If you need to slice a string by code point, compute the offset using offsetByCodePoints() before calling substring():

```java
String text = "A\uD83D\uDE00B";
int start = text.offsetByCodePoints(0, 1);
int end = text.offsetByCodePoints(start, 1);
String oneCodePoint = text.substring(start, end);
```

The snippet above extracts the second code point, even though it occupies two UTF-16 code units.

## 11. Code points, grapheme clusters, and visible characters

A code point does not always correspond to one character the user sees. A displayed character may consist of:

- A single code point.
- A base character and one or more combining marks.
- Multiple code points combined into an emoji sequence, such as variation selectors, skin tone modifiers, or zero-width joiners.

For example, the letter é can be represented by a single code point U+00E9 or by e U+0065 combined with combining acute accent U+0301. These two representations may look identical, yet have different numbers of code points.

Therefore:

- length() counts UTF-16 code units.
- codePointCount() counts code points.
- Neither necessarily counts the number of characters perceived by the user or the number of display cells on the UI.

When needing to count visible characters, place a cursor, or slice text by user-visible units, grapheme clusters must be processed according to Unicode Text Segmentation. Counting code points is a more accurate step than counting chars, but is not yet sufficient for all UI operations.

## 12. Encoding and code point are two different concepts

A code point is a value in the Unicode code space. UTF-16 is a way of representing code points as 16-bit code units. UTF-8 is another encoding, representing code points as one to four bytes.

Example U+1F600:

| Representation layer | Form |
| --- | --- |
| Unicode code point | U+1F600 |
| UTF-16 | High surrogate D83D, low surrogate DE00 |
| UTF-8 | Four bytes F0 9F 98 80 |

String.length() does not return the number of UTF-8 bytes. getBytes(UTF_8) returns the encoding bytes, whereas codePointCount() counts code points in the String segment.

Do not use the number of UTF-16 code units to calculate network transfer capacity or file byte count. Encode using the protocol-specified charset and then compute the byte length of the result.

## 13. Common mistakes

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Thinking a char is always a complete Unicode character | char only holds one UTF-16 code unit | Use code point APIs when supplementary handling is needed |
| Using length() to count code points | length() counts UTF-16 code units | Use codePointCount() |
| Iterating each char and processing independently | Can split a surrogate pair in half | Use codePointAt() and Character.charCount() |
| Slicing a string in the middle of a surrogate pair | substring index is a UTF-16 offset | Compute positions with offsetByCodePoints() |
| Manually combining surrogates with unchecked formulas | Can create wrong-order or out-of-domain pairs | Use Character.toChars() and toCodePoint() |
| Treating a lone surrogate as a Unicode scalar value | Surrogates are reserved for UTF-16 | Validate and exclude U+D800..U+DFFF when scalars are required |
| Thinking code point equals user-visible character | A grapheme can consist of multiple code points | Use Unicode text segmentation when operating by grapheme |
| Confusing code points with UTF-8 bytes | Encoding produces a different byte count from code units/code points | Encode by charset and then compute byte length |
| Using code point index directly for substring | String APIs still use UTF-16 offsets | Convert using offsetByCodePoints() |

## 14. Self-check exercises

1. State the code point ranges of the BMP and supplementary planes.
2. Why is U+D800..U+DFFF within the BMP range yet not a Unicode scalar value?
3. What types of surrogates are used to represent a supplementary code point?
4. For the string A + surrogate pair U+1F600 + B, compare length() and codePointCount().
5. Use codePointAt() to read U+1F600 from a string containing the surrogate pair.
6. Write a loop to iterate over a String by code point using Character.charCount().
7. Use Character.toChars() to create a string from code point U+1F600.
8. Why can charAt(1) return a high surrogate instead of the complete emoji?
9. Use offsetByCodePoints() to extract the second code point using substring.
10. Distinguish between code point, grapheme cluster, and UTF-8 byte.
11. Explain how to handle a high surrogate without an accompanying low surrogate.
12. Which Java version introduced the String.codePoints() API, and what option works with Java 5?

## 15. Principles for application in modern Java

- Treat char as a UTF-16 code unit; do not assume it always represents a code point.
- Use codePointAt(), codePointBefore(), codePointCount(), and offsetByCodePoints() when operating by code point.
- Use Character.charCount(), isHighSurrogate(), isLowSurrogate(), isSurrogatePair(), toCodePoint(), and toChars() instead of manual surrogate combining.
- Remember String indexes remain UTF-16 offsets, even when operating with code points.
- Validate lone surrogates if data must conform to Unicode scalar values.
- Use String.codePoints() from Java 8 when wanting to process with IntStream; use Character/String API loops for Java 5 code.
- Distinguish code points from grapheme clusters when counting or slicing visible characters.
- Distinguish code points from UTF-8/UTF-16 bytes when handling I/O and capacity.

## References

- [Java SE 25 API – Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html) — code points, surrogates, toChars(), toCodePoint(), and charCount().
- [Java SE 25 API – String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html) — UTF-16 indexing, codePointAt(), codePointCount(), offsetByCodePoints(), and codePoints().
- [Java SE 25 API – StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html) — appendCodePoint() to build strings from code points.
- [Unicode Standard – The Unicode Standard](https://www.unicode.org/versions/latest/) — code space, BMP, supplementary planes, and Unicode terminology.
- [Unicode Standard – UTF-16](https://www.unicode.org/versions/latest/core-spec/chapter-3/#G54330) — how supplementary code points are encoded using surrogate pairs.
