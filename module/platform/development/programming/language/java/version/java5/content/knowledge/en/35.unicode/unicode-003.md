# High and Low Surrogate Pairs

## 1. Why does Unicode need surrogate pairs?

Java uses UTF-16 to represent strings. The `char` type is a 16-bit code unit (UTF-16 code unit), not always a complete Unicode character.

Unicode has code points from `U+0000` to `U+10FFFF`. Values belonging to the Basic Multilingual Plane (BMP), outside the range reserved for surrogates, are represented by one `char`. Supplementary code points outside the BMP require two UTF-16 code units combined into a surrogate pair:

- **High surrogate**: the first code unit of the pair.
- **Low surrogate**: the second code unit of the pair.
- A valid pair represents a code point from `U+10000` to `U+10FFFF`.

This mechanism allows UTF-16 to retain 16-bit code units while still representing the entire Unicode range. It also explains why `String.length()` can be greater than the number of code points in a string.

This lesson belongs to the **Unicode** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on identifying and combining/splitting surrogate pairs, distinguishing code units from code points, using `Character`/`String`/`StringBuilder` APIs to iterate over text, checking non-well-formed UTF-16 strings, and avoiding splitting a supplementary character in half. These Unicode APIs were introduced in Java 5 and remain valuable in modern Java.

## 2. Distinguishing code unit, code point, and user-visible character

Three concepts are often collectively called "characters", yet they are not the same:

| Concept | Meaning | Example |
|---|---|---|
| UTF-16 code unit | A 16-bit `char` unit in a Java string | High surrogate or low surrogate |
| Unicode code point | A value in the Unicode range | `U+1F600` |
| Grapheme cluster | A text unit that the user usually perceives as one character | An emoji with a variation selector or a ZWJ emoji sequence |

For example, a face emoji has code point `U+1F600`. UTF-16 needs two code units to represent it. However, a composite emoji may consist of multiple combined code points; therefore, even `codePointCount()` is not an exact count of visible characters.

In Java:

- `char` stores one UTF-16 code unit.
- `int` is commonly used to store one Unicode code point.
- `String` is a sequence of UTF-16 code units.
- A valid surrogate pair consists of two `char`s yet represents one code point.

When processing text, choose the right unit for the problem. Use `char` when needing to manipulate code units; use `int`/code point when needing to process supplementary Unicode characters; use grapheme segmentation when needing to slice or count by user-visible characters.

## 3. Value ranges of high surrogates and low surrogates

UTF-16 reserves two value ranges within the BMP:

| Type | Code unit range | Role |
|---|---|---|
| High surrogate | `U+D800` to `U+DBFF` | Starts a pair |
| Low surrogate | `U+DC00` to `U+DFFF` | Ends a pair |

A high surrogate only pairs with a low surrogate immediately following it. A low surrogate is only valid in a pair when preceded immediately by a high surrogate.

Code units in the surrogate range do not independently represent a Unicode scalar value. They are technical components for encoding supplementary code points in UTF-16.

For example, code point `U+1F600` is represented by:

~~~text
High surrogate: U+D83D
Low surrogate:  U+DE00
Code point:     U+1F600
~~~

You cannot arbitrarily pair any two surrogates. The pair must be in high-then-low order and each value must belong to the proper range.

## 4. Formula for combining a pair into a code point

Given high surrogate `H` and low surrogate `L`, the code point is computed by the formula:

\[
CP = 0x10000 + ((H - 0xD800) \ll 10) + (L - 0xDC00)
\]

Where:

- `H - 0xD800` extracts the index of the high surrogate in the 10-bit range.
- `L - 0xDC00` extracts the index of the low surrogate in the 10-bit range.
- Shift the high part left by 10 bits and combine the low part.
- Add `0x10000` to translate from supplementary index to the code point range.

Example:

~~~java
char high = '\uD83D';
char low = '\uDE00';

int codePoint = Character.toCodePoint(high, low);

System.out.printf("U+%X%n", codePoint); // U+1F600
~~~

`Character.toCodePoint(high, low)` is the standard API to combine a pair. Only call it after knowing the two code units form a valid pair, or after checking with `Character.isSurrogatePair(high, low)`.

You can check the condition:

~~~java
if (Character.isSurrogatePair(high, low)) {
    int codePoint = Character.toCodePoint(high, low);
    // xử lý codePoint
}
~~~

Do not use manual addition in business code if the standard API already expresses the intent accurately. The formula is useful for understanding how encoding works and verifying results in the lesson.

## 5. Formula for splitting a code point into a surrogate pair

For a code point `CP` in the supplementary range `U+10000` to `U+10FFFF`, let:

\[
V = CP - 0x10000
\]

Then:

\[
H = 0xD800 + (V \gg 10)
\]

\[
L = 0xDC00 + (V \mathbin{\&} 0x3FF)
\]

Java provides `Character.toChars(int)` to convert a code point into one or two `char`s:

~~~java
int codePoint = 0x1F600;

char[] units = Character.toChars(codePoint);

System.out.printf("%04X %04X%n",
    (int) units[0],
    (int) units[1]
);
~~~

Output:

~~~text
D83D DE00
~~~

`Character.toChars()` returns a `char[]`. If the code point is in the BMP, the array has one element; if it is supplementary, the array has two elements.

You can create a String directly:

~~~java
String face = new String(Character.toChars(0x1F600));
System.out.println(face);
~~~

This approach avoids manually concatenating escapes or computing surrogates. Before converting data coming from outside, confirm the code point belongs to the allowed range and is not a lone surrogate value.

## 6. Code point and Unicode scalar value

A Unicode code point is a value in the range `U+0000` to `U+10FFFF`. Within that range, the values `U+D800` to `U+DFFF` are reserved for surrogates and are not Unicode scalar values.

This distinction is important when receiving code points from APIs, configuration files, or network data:

- `Character.isValidCodePoint(cp)` checks `0 <= cp <= 0x10FFFF`.
- The check above does not specifically exclude the surrogate range.
- A Unicode scalar value must be a valid code point and lie outside `U+D800..U+DFFF`.

Example helper:

~~~java
static boolean isUnicodeScalarValue(int codePoint) {
    return Character.isValidCodePoint(codePoint)
        && (codePoint < 0xD800 || codePoint > 0xDFFF);
}
~~~

Use the scalar value check when the application requires an independent Unicode value that can be validly encoded, such as before calling `Character.toChars()` or when validating protocol data.

Do not confuse an integer in the code point range with a properly encoded UTF-16 string. A code point is a value; a string is a sequence of code units and can contain unpaired surrogates.

## 7. Identifying surrogates using the Character API

`Character` provides methods to identify surrogates without writing numeric comparisons manually:

| API | Meaning |
|---|---|
| `Character.isHighSurrogate(ch)` | `ch` belongs to the high surrogate range |
| `Character.isLowSurrogate(ch)` | `ch` belongs to the low surrogate range |
| `Character.isSurrogate(ch)` | `ch` belongs to either surrogate range |
| `Character.isSurrogatePair(high, low)` | Two `char`s form a pair in proper order |
| `Character.toCodePoint(high, low)` | Combines the pair into a code point |
| `Character.charCount(codePoint)` | Number of `char`s needed for the code point: 1 or 2 |
| `Character.isValidCodePoint(codePoint)` | Code point is in the Unicode range |

Example:

~~~java
char first = '\uD83D';
char second = '\uDE00';

System.out.println(Character.isHighSurrogate(first)); // true
System.out.println(Character.isLowSurrogate(second)); // true
System.out.println(Character.isSurrogatePair(first, second)); // true
System.out.println(Character.charCount(0x1F600)); // 2
~~~

These APIs avoid repeating magic numbers in code. When needing to distinguish Unicode scalar values from surrogate code points, combine `isValidCodePoint` with excluding the surrogate range as in the previous section.

## 8. String.length() and charAt() operate by UTF-16 code unit

`String.length()` returns the number of UTF-16 code units, not the number of code points:

~~~java
String face = new String(Character.toChars(0x1F600));
String text = "A" + face + "B";

System.out.println(text.length()); // 4
~~~

The string has four code units: `A`, high surrogate, low surrogate, `B`; yet it has only three code points.

`charAt(index)` returns a `char` at the code unit position:

~~~java
char high = text.charAt(1);
char low = text.charAt(2);

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
~~~

If each `charAt()` is treated as a complete character, the program will process a supplementary character as two separate parts. That can break counting, substring slicing, character checking, or display.

`charAt()` is still appropriate when the problem genuinely needs code units, for example checking surrogate pairs or operating at the UTF-16 level. When needing code points, use `codePointAt()`.

## 9. Reading code points with String.codePointAt()

`String.codePointAt(index)` returns the code point starting at the specified UTF-16 index. If the position is a high surrogate and the next code unit is a low surrogate, the API combines the two code units into one code point. If there is no valid pair, it returns the value of the code unit at that position.

~~~java
String face = new String(Character.toChars(0x1F600));

int cp = face.codePointAt(0);

System.out.printf("U+%X%n", cp); // U+1F600
~~~

The index of `codePointAt()` is still a UTF-16 index, not the ordinal position of the code point. For a string with a supplementary character at the start, the first code point starts at index `0`, while the next code point may start at index `2`.

Related methods:

- `codePointAt(index)` reads forward from index.
- `codePointBefore(index)` reads the code point ending immediately before the boundary.
- `codePointCount(beginIndex, endIndex)` counts code points in a UTF-16 range.
- `offsetByCodePoints(index, codePointOffset)` calculates the boundary after shifting by a number of code points.

These methods are present in Java 5 and form the foundation for handling supplementary characters without manually combining surrogates.

### Iterating with Stream in Java 8+

Java 8 added `String.codePoints()` to create an `IntStream` containing code points:

~~~java
text.codePoints().forEach(codePoint ->
    System.out.printf("U+%X%n", codePoint)
);
~~~

Distinguish from `String.chars()`: `chars()` creates a stream of UTF-16 code unit values, so a surrogate pair still appears as two elements. `codePoints()` combines valid pairs into a single code point element. If Java 5 compatibility is required, use the `codePointAt()` loop combined with `Character.charCount()` in the next section.

## 10. Iterating a string by code point from left to right

To iterate over an entire string by code point, use `codePointAt()` and increment the index by `Character.charCount()`:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.printf("U+%X%n", codePoint);

    index += Character.charCount(codePoint);
}
~~~

Output:

~~~text
U+41
U+1F600
U+42
~~~

Do not increment the index by a fixed `1`, because a supplementary code point occupies two code units. `Character.charCount(codePoint)` returns `1` for values in the BMP and `2` for supplementary code points.

If the string contains unpaired surrogates, Java's code point APIs still treat the lone code unit as a single value; they do not automatically validate the entire string. If the application requires well-formed UTF-16, validate before processing.

## 11. Iterating backward using codePointBefore()

When iterating from the end of a string to the beginning, use `codePointBefore(index)` and step back by the number of code units of the code point just read:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = text.length(); index > 0;) {
    int codePoint = text.codePointBefore(index);

    System.out.printf("U+%X%n", codePoint);

    index -= Character.charCount(codePoint);
}
~~~

Output:

~~~text
U+42
U+1F600
U+41
~~~

`codePointBefore(index)` checks the code unit immediately before the boundary. If the preceding code unit is a low surrogate and the code unit before it is a high surrogate, the two parts are combined into one code point.

When iterating backward, the `index` variable is always the boundary behind the read portion. Do not use `charAt(index - 1)` and step back one unit if supplementary code points need to be processed.

## 12. Counting and shifting by code point

Use `codePointCount(beginIndex, endIndex)` to count code points in a range:

~~~java
String face = new String(Character.toChars(0x1F600));
String text = "A" + face + "B";

int codeUnits = text.length();
int codePoints = text.codePointCount(0, text.length());

System.out.println(codeUnits); // 4
System.out.println(codePoints); // 3
~~~

To get the boundary after a number of code points:

~~~java
int end = text.offsetByCodePoints(0, 2);
String firstTwoCodePoints = text.substring(0, end);
~~~

`offsetByCodePoints` takes an initial UTF-16 index and the number of code points to shift, returning a new UTF-16 index. The result can advance by two units for a supplementary code point.

The ranges passed to `codePointCount` still use UTF-16 indexes. Ensure boundaries lie within `[0, length()]`; do not pass a code point count as if it were a character index.

## 13. Avoiding splitting a surrogate pair in half

Operations based on UTF-16 indexes can produce non-well-formed strings if they slice between a high and low surrogate.

Example:

~~~java
String face = new String(Character.toChars(0x1F600));

String broken = face.substring(0, 1);

System.out.println(broken.length()); // 1
System.out.println(Character.isHighSurrogate(broken.charAt(0))); // true
~~~

`substring(0, 1)` takes the high surrogate but omits the low surrogate. The result is still a Java `String`, yet the UTF-16 sequence no longer has a complete pair.

If you want to slice by code point, compute the boundary with `offsetByCodePoints`:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

int end = text.offsetByCodePoints(0, 2);
String firstTwo = text.substring(0, end);
~~~

The resulting segment consists of `A` and the full supplementary code point.

Slicing by code point can still split a grapheme cluster into multiple parts. If the goal is not to split a character perceived by the user as one unit, segmentation by grapheme cluster is needed rather than just code point.

## 14. Building strings from code points with StringBuilder

`StringBuilder` supports `appendCodePoint(int)` to append a code point without manually constructing a surrogate pair:

~~~java
StringBuilder result = new StringBuilder();

result.append('A');
result.appendCodePoint(0x1F600);
result.append('B');

String text = result.toString();

System.out.println(text.codePointCount(0, text.length())); // 3
~~~

`appendCodePoint()` automatically writes one code unit for a BMP value or two code units for a supplementary code point. It is suitable when processing `int` values representing code points.

Before appending data coming from untrusted sources, check that the value is within the Unicode range and is not a surrogate code point if the contract requires Unicode scalar values. Do not append an arbitrary high or low `char` and assume the builder automatically validates pairs.

`StringBuilder` still indexes by UTF-16. `length()`, `charAt()`, `insert()`, `delete()`, and `replace()` do not automatically switch to a code point indexing system.

## 15. Checking whether a string has well-formed surrogate pairs

A Java `String` can contain unpaired surrogate code units. If data must be well-formed UTF-16, the entire string can be checked:

~~~java
static boolean isWellFormedUtf16(String value) {
    if (value == null) {
        return false;
    }

    for (int i = 0; i < value.length();) {
        char current = value.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= value.length()
                    || !Character.isLowSurrogate(value.charAt(i + 1))) {
                return false;
            }

            i += 2;
        } else if (Character.isLowSurrogate(current)) {
            return false;
        } else {
            i++;
        }
    }

    return true;
}
~~~

Rules of the loop:

- Encountering a high surrogate: there must be a low surrogate immediately after it; if so, advance two code units.
- Encountering a low surrogate that was not consumed as the second part of a pair: it is a lone low surrogate.
- Encountering a code unit outside the surrogate ranges: advance one code unit.

Check examples:

~~~java
String valid = new String(Character.toChars(0x1F600));
String isolatedHigh = String.valueOf('\uD83D');
String isolatedLow = String.valueOf('\uDE00');

System.out.println(isWellFormedUtf16(valid));        // true
System.out.println(isWellFormedUtf16(isolatedHigh)); // false
System.out.println(isWellFormedUtf16(isolatedLow));  // false
~~~

The function above checks the well-formedness of a UTF-16 string; it does not check whether the content is permitted in the domain. For example, a string with valid surrogate pairs can still contain control characters that the application does not accept.

## 16. Why can a Java String still contain unpaired surrogates?

`String` is a sequence of code units. The API allows representing non-well-formed UTF-16 data, such as a string created from a `char[]` containing a lone high surrogate.

This can occur when:

- Slicing a string at a boundary lying between a surrogate pair.
- Reading or concatenating code unit data from unvalidated sources.
- Building a string using `char` without checking pair order.
- Receiving data from a system with different malformed input handling rules.

Do not assume every `String` is a valid sequence of Unicode scalar values. If data crosses system boundaries or is used as an identifier, clearly define well-formedness requirements and validate at the point of entry.

When a `CharsetEncoder` or `CharsetDecoder` processes malformed data, the result depends on the configured `CodingErrorAction` policy. If bad data must be rejected rather than silently replaced, configure the `REPORT` behavior and handle `CharacterCodingException`.

## 17. UTF-16 code point is not synonymous with grapheme cluster

A code point can be an independent character, yet it can also be just one component of a displayed character:

- A letter with combining marks can consist of multiple code points.
- An emoji with a variation selector can consist of multiple code points.
- A family or profession emoji can consist of multiple emojis joined by a zero-width joiner.
- A flag can consist of two regional indicator code points.

Therefore:

| Goal | Appropriate unit |
|---|---|
| Reading/writing UTF-16 | Code unit |
| Processing supplementary Unicode characters | Code point |
| Counting or slicing by user-visible characters | Grapheme cluster |
| Byte limits during network transmission | Bytes according to the chosen charset |

`String.codePointCount()` does not count grapheme clusters. If the UI needs a "20 characters" limit as perceived by the user, use a grapheme segmentation algorithm matching the Unicode version supported by the product.

Do not use `length()` or `codePointCount()` as a direct measure of visible character count in all languages.

## 18. Byte encoding and handling malformed input

A surrogate pair is UTF-16's representation mechanism in Java `String`; it is not a pair of UTF-8 bytes. When converting a string to bytes, the charset determines how it is encoded.

For modern data interchange, UTF-8 is typically the common choice. You can use `StandardCharsets.UTF_8` (Java 7+) instead of relying on the machine's default charset:

~~~java
import java.nio.charset.StandardCharsets;

byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

If strict checking for malformed UTF-16 or malformed byte sequences is needed, use `CharsetEncoder`/`CharsetDecoder` and configure `CodingErrorAction.REPORT`. The `REPLACE` policy can substitute bad data with a replacement character; that is useful for some interfaces but unsuitable if data must be preserved accurately.

Example of an encoder rejecting a string with unpaired surrogates (the `StandardCharsets` API is from Java 7):

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    ByteBuffer bytes = encoder.encode(CharBuffer.wrap(text));
    // sử dụng bytes
} catch (CharacterCodingException e) {
    // từ chối dữ liệu UTF-16 malformed
}
~~~

If decoding untrusted bytes, configure `StandardCharsets.UTF_8.newDecoder()` with the same two `REPORT` policies before calling `decode()`.

Do not infer that a surrogate pair in Java is always written as two bytes. A supplementary code point is encoded into multiple UTF-8 bytes according to UTF-8 rules; byte length depends on the code point and charset.

## 19. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Treating `char` as a complete Unicode character | Misprocesses supplementary code points | Use `int` code points and the `codePointAt` API |
| Using `length()` to count code points | Result is larger than code point count when surrogate pairs exist | Use `codePointCount()` |
| Iterating with `charAt(i++)` | Processes high and low surrogates as two independent values | Increment index by `Character.charCount(cp)` |
| Combining surrogates in wrong order | Creates non-well-formed UTF-16 | Check high before low using `isSurrogatePair` |
| Calling `toCodePoint` with two arbitrary chars | Computes a value not reflecting a valid pair | Check pair before combining |
| Using `isValidCodePoint` to accept scalar values | Can accept values in the surrogate range | Exclude `U+D800..U+DFFF` |
| Slicing `substring` between a surrogate pair | Creates strings with lone surrogates | Compute boundaries using `offsetByCodePoints` |
| Using code point count to count displayed emojis | Splits a grapheme into multiple parts | Use grapheme segmentation |
| Assuming every String is well-formed | Overlooks malformed UTF-16 from external sources | Validate when the contract requires it |
| Confusing surrogate pairs with UTF-8 bytes | Incorrect encoding/decoding | Choose an explicit charset and use encoder/decoder |
| Inserting `char` directly for emojis | Only writes half of the pair | Use `appendCodePoint` or `Character.toChars` |

## 20. Practical example: iterating and truncating a string by code point

The following example truncates a string to at most `maxCodePoints` code points. It does not split surrogate pairs in half, though it does not guarantee keeping grapheme clusters intact:

~~~java
public final class CodePointTruncator {

    public static String truncate(
            String value,
            int maxCodePoints) {

        if (value == null) {
            throw new IllegalArgumentException(
                "value không được null"
            );
        }

        if (maxCodePoints < 0) {
            throw new IllegalArgumentException(
                "maxCodePoints phải không âm"
            );
        }

        int count = value.codePointCount(0, value.length());

        if (count <= maxCodePoints) {
            return value;
        }

        int end = value.offsetByCodePoints(0, maxCodePoints);
        return value.substring(0, end);
    }

    public static void main(String[] args) {
        String input = "A"
            + new String(Character.toChars(0x1F600))
            + "BC";

        String result = truncate(input, 2);

        System.out.println(result);
        System.out.println(
            result.codePointCount(0, result.length())
        );
    }
}
~~~

The result has two code points: `A` and `U+1F600`. The emoji's surrogate pair is kept intact because the boundary was calculated with `offsetByCodePoints`.

In applications displaying text to users, if the limit is the number of visible characters, replace the code point strategy with grapheme segmentation. This example only solves the UTF-16 surrogate pair problem.

## 21. Self-check exercises

### Exercise 1 — High and low surrogates

What range are high surrogates in? What range are low surrogates in?

**Answer:** High surrogates from `U+D800` to `U+DBFF`; low surrogates from `U+DC00` to `U+DFFF`.

### Exercise 2 — String length

A string contains character `A`, code point `U+1F600`, and character `B`. What do `length()` and `codePointCount()` return respectively?

**Answer:** `length()` is 4 UTF-16 code units; `codePointCount()` is 3 code points.

### Exercise 3 — Combining a pair

Which API checks whether two `char`s are a valid high/low surrogate pair and which API combines them into a code point?

**Answer:** `Character.isSurrogatePair(high, low)` checks; `Character.toCodePoint(high, low)` combines.

### Exercise 4 — Splitting a code point

Which API converts a code point into one or two `char`s?

**Answer:** `Character.toChars(codePoint)`.

### Exercise 5 — Iterating a string

Why must a code point loop increment the index by `Character.charCount(codePoint)`?

**Answer:** BMP code points occupy one code unit, supplementary code points occupy two. Incrementing by a fixed one will stop in the middle of a surrogate pair.

### Exercise 6 — Slicing a string

Why can `substring(0, 1)` corrupt a string starting with a supplementary character?

**Answer:** Index 1 may lie between the high and low surrogates; substring only takes one code unit. Use `offsetByCodePoints` to compute boundaries by code point.

### Exercise 7 — Scalar value

Is `Character.isValidCodePoint(0xD800)` sufficient to conclude it is a Unicode scalar value?

**Answer:** No. The range `U+D800..U+DFFF` is the surrogate range and is excluded from Unicode scalar values. An additional exclusion check is needed.

### Exercise 8 — Grapheme cluster

Does `codePointCount()` accurately count the number of displayed emojis in every string?

**Answer:** No. A grapheme cluster can consist of multiple code points, such as an emoji with a variation selector or a ZWJ sequence. Grapheme segmentation is required.

## 22. Takeaways for application in modern Java

**High surrogate and low surrogate are two UTF-16 code units combined into one supplementary code point.** High lies in `U+D800..U+DBFF`, low lies in `U+DC00..U+DFFF`. A valid pair must follow the exact order high then low. Use `Character.isSurrogatePair`, `Character.toCodePoint`, and `Character.toChars` instead of manual combining/splitting in application code.

`String.length()`, `charAt()`, and `String`/`StringBuilder` indexes operate in UTF-16 code units. When needing to process code points, use `codePointAt`, `codePointBefore`, `codePointCount`, `offsetByCodePoints`, and increment indexes with `Character.charCount`. Java String can contain unpaired surrogates; validate well-formed UTF-16 at data boundaries if the contract requires it.

Code point is still not synonymous with grapheme cluster. When needing to count or slice by user-visible characters, use grapheme segmentation. When converting to bytes, choose an explicit charset and configure encoder/decoder according to the malformed input policy. These principles help handle supplementary Unicode safely in modern Java.
