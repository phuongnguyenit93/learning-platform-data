# Processing Strings Containing Non-BMP Code Points

## 1. Context of the Comprehensive Lab

A service receiving display names, product labels, or message content may encounter characters such as 🚀, 𝄞, or historical scripts. These characters have code points **outside the Basic Multilingual Plane (BMP)**, i.e., greater than U+FFFF. In Java, `String` uses UTF-16, so a non-BMP code point is represented by **two `char` code units (a surrogate pair)**.

If an application slices a string at an arbitrary `char` index, builds strings `char` by `char`, or checks length solely with `String.length()` while treating it as "the number of Unicode characters", data can be sliced in half across a surrogate pair.

This lesson belongs to the **Comprehensive Practice** chapter of module **JAVA_VERSION_JAVA5**. It combines Java 5 knowledge still useful in modern Java: `Character`, `String`, `StringBuilder`, loops, charset APIs, and error handling. The goal is to build a utility that validates UTF-16 strings, iterates by code point, slices by code point count, and tests UTF-8 round-trips—without relying on legacy APIs or assuming every "user-perceived character" consists of a single code point.

### Expected Outcomes

After this lab, you can:

1. Explain the difference between a UTF-16 code unit, a Unicode code point, and a grapheme cluster.
2. Recognize non-BMP characters and how valid surrogate pairs are formed.
3. Iterate strings without splitting surrogate pairs.
4. Convert code point indices to UTF-16 indices before calling `substring()`.
5. Detect lone high surrogates or lone low surrogates.
6. Build strings from Unicode scalar values and reject invalid surrogate code points.
7. Test UTF-8 byte length separately from UTF-16 length and code point count.
8. Know when slicing by code point is still insufficient to preserve a displayed character cluster.

## 2. Key Vocabulary

| Concept | Unit and Range | Connection to Java |
|---|---|---|
| Unicode code point | Value in U+0000 to U+10FFFF | Type `int` when manipulated via `codePointAt()` |
| Unicode scalar value | Code point excluding surrogate range U+D800–U+DFFF | Values to accept when constructing valid text |
| BMP | U+0000 to U+FFFF | Most BMP code points use one UTF-16 code unit; surrogates are not valid scalars |
| Supplementary code point | U+10000 to U+10FFFF | Requires two UTF-16 code units |
| UTF-16 code unit | 16-bit unit | One `char` element, the indexing unit of `String` |
| Surrogate pair | One high surrogate and one low surrogate | Two `char` values encoding one supplementary code point |
| Grapheme cluster | User-perceived character cluster per Unicode segmentation | May consist of multiple code points |
| UTF-8 byte | Storage/transmission unit in UTF-8 encoding | Byte count does not necessarily equal `char` count or code point count |

Do not equate these three length measures:

- **UTF-16 length:** `String.length()`.
- **Code point count:** `String.codePointCount(0, text.length())`.
- **Grapheme cluster count:** requires Unicode text segmentation algorithms; code point count does not satisfy this requirement.

Most `String` APIs take UTF-16 code unit offsets. Several Java 5 APIs were added to work by code points, yet the indices they take or return can still be UTF-16 indices. Read each method's contract carefully.

## 3. BMP and Supplementary Planes

Unicode has a valid code point range from U+0000 to U+10FFFF.

- BMP: U+0000–U+FFFF.
- Supplementary planes: U+10000–U+10FFFF.
- Surrogate range: U+D800–U+DFFF, reserved for UTF-16 encoding; **not Unicode scalar values**.

Examples:

| Text | Code Point | UTF-16 `char` Count | UTF-8 Byte Count |
|---|---|---:|---:|
| `A` | U+0041 | 1 | 1 |
| `é` (precomposed form) | U+00E9 | 1 | 2 |
| `中` | U+4E2D | 1 | 3 |
| `🚀` | U+1F680 | 2 | 4 |
| `𝄞` | U+1D11E | 2 | 4 |

The table describes single code points. A string that looks like one character can contain multiple code points, such as a base letter with a combining mark or an emoji with a modifier.

Java 5 APIs handling surrogate-pair encoding can still operate on code points standardized in later Unicode versions. However, classification methods like `Character.isLetter(int)` depend on the JDK's Unicode database, so you cannot assume Java 5 recognizes all modern characters.

## 4. Why Does a Non-BMP Code Point Take Two chars?

UTF-16 encodes a code point `U` greater than U+FFFF by:

1. Subtracting 0x10000 to get a 20-bit value.
2. Taking the high 10 bits plus 0xD800 as the high surrogate.
3. Taking the low 10 bits plus 0xDC00 as the low surrogate.

For 🚀 (U+1F680):

~~~text
U        = 0x1F680
U'       = 0xF680
high     = 0xD800 + (U' >> 10)   = 0xD83D
low      = 0xDC00 + (U' & 0x3FF) = 0xDE80

UTF-16 = D83D DE80
~~~

When programming, **you do not need to compute surrogates manually**. Java already provides `Character.toChars(int)` and `StringBuilder.appendCodePoint(int)`.

~~~java
int rocket = 0x1F680;
char[] pair = Character.toChars(rocket);
String symbol = new String(pair);

System.out.println(symbol.length());  // 2
System.out.println(pair.length);      // 2
~~~

Two `char` values form **one** code point. Never treat either half of a surrogate pair as an independent text character.

## 5. Observing String.length and codePointCount

Consider text containing `A`, 🚀, and `B`:

~~~java
String text = "A" + new String(Character.toChars(0x1F680)) + "B";

System.out.println(text.length());                    // 4
System.out.println(text.codePointCount(0, text.length())); // 3
System.out.println(text.charAt(0) == 'A');            // true
System.out.println((int) text.charAt(1));              // 55357 = 0xD83D
System.out.println((int) text.charAt(2));              // 56960 = 0xDE80
System.out.println(text.codePointAt(1));               // 128640 = 0x1F680
~~~

Index map:

~~~text
UTF-16 index:      0      1        2      3
                  'A'   high     low     'B'
                       \________/
                           🚀

Code point index:  0       1                2
                  'A'      🚀               'B'
~~~

In this string:

- `length() == 4` because Java counts UTF-16 code units.
- `codePointCount(0, length()) == 3` because the surrogate pair counts as one code point.
- `charAt(1)` and `charAt(2)` are the two halves of the pair.
- `codePointAt(1)` combines both halves into U+1F680.

Note: `codePointAt(2)` starts at the low surrogate, so it does not "look backward" to combine with the high surrogate at index 1; it returns the numeric value of the low surrogate code unit. To retrieve the code point at the **second code point position**, you must first compute the proper UTF-16 index.

## 6. Key Java 5 APIs

| API | Role |
|---|---|
| `String.codePointAt(int)` | Get the code point starting at a UTF-16 index |
| `String.codePointBefore(int)` | Get the code point preceding a UTF-16 index |
| `String.codePointCount(int, int)` | Count code points within a range bounded by UTF-16 indices |
| `String.offsetByCodePoints(int, int)` | Advance a UTF-16 index by the specified number of code points |
| `Character.charCount(int)` | Number of UTF-16 code units required for a code point: 1 or 2 |
| `Character.toChars(int)` | Encode a code point into a `char[]` |
| `Character.isHighSurrogate(char)` | Check for high surrogate |
| `Character.isLowSurrogate(char)` | Check for low surrogate |
| `Character.isSupplementaryCodePoint(int)` | Check for non-BMP code point |
| `Character.isValidCodePoint(int)` | Check if a value is within the Unicode code point range |
| `StringBuilder.appendCodePoint(int)` | Append a code point to the buffer, creating a surrogate pair when needed |

The argument to `codePointAt` is a **char index**, not a code point index. The second argument to `offsetByCodePoints` is the number of code points to shift; the return value is once again a UTF-16 index.

`Character.isValidCodePoint` still returns true for code points in the surrogate range. To accept **Unicode scalar values**, you must also verify the value is outside U+D800–U+DFFF.

## 7. Common Mistake When Iterating Char by Char

The loop below is incorrect if the intent is "each step corresponds to one Unicode code point":

~~~java
for (int i = 0; i < text.length(); i++) {
    char c = text.charAt(i);
    System.out.println(Integer.toHexString(c));
}
~~~

For `A🚀B`, it prints four values including two surrogate halves, rather than three code points.

Another bug is creating a string containing only `text.charAt(i)` at a position in the middle of a surrogate pair. The result may be a string containing a lone surrogate, which is not well-formed Unicode text. When encoding to UTF-8, depending on the encoder/error policy, an exception or character replacement may occur.

Do not use a `char`-based loop for code-point-level logic such as counting, slicing, or checking non-BMP code points.

## 8. Proper Code Point Iteration Loop

Java 5-compatible loop pattern:

~~~java
for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.println("U+" + Integer.toHexString(codePoint));

    index += Character.charCount(codePoint);
}
~~~

On a well-formed UTF-16 string, each step traverses exactly one code point. `Character.charCount` returns 2 for a supplementary code point and 1 for BMP.

You can also use `String.codePointBefore(index)` when iterating backward, as long as indices are updated consistently before/after. For example:

~~~java
for (int index = text.length(); index > 0;) {
    int codePoint = text.codePointBefore(index);
    index -= Character.charCount(codePoint);
    System.out.println("U+" + Integer.toHexString(codePoint));
}
~~~

These loops assume the input has been verified as well-formed. When a string contains an unpaired surrogate, the API does not automatically throw an error; an unpaired surrogate may be returned as an integer value. Therefore, this lab validates input first.

## 9. Why Can substring Corrupt Characters?

`String.substring(beginIndex, endIndex)` uses **UTF-16 indices**.

With `A🚀B`:

~~~java
String text = "A" + new String(Character.toChars(0x1F680)) + "B";

String broken = text.substring(0, 2);
String correct = text.substring(0, 3);
~~~

- `broken` contains `A` and the high surrogate of 🚀 without the low surrogate.
- `correct` contains `A` and the complete 🚀.

The indices 2 and 3 in the example are UTF-16 positions, not code point counts. If a user asks to "take the first two code points", the code point offset must be converted to a UTF-16 offset before calling substring.

## 10. Converting Code Point Index to UTF-16 Index

Correct approach:

~~~java
String text = "A" + new String(Character.toChars(0x1F680)) + "B";

int startCharIndex = text.offsetByCodePoints(0, 0);
int endCharIndex = text.offsetByCodePoints(0, 2);

String firstTwoCodePoints =
    text.substring(startCharIndex, endCharIndex);

System.out.println(endCharIndex); // 3
System.out.println(firstTwoCodePoints.codePointCount(
    0, firstTwoCodePoints.length())); // 2
~~~

`offsetByCodePoints(0, 2)` returns 3 because it must step over one `char` for `A` and two `char`s for 🚀.

When slicing a range not starting at 0:

~~~java
int start = text.offsetByCodePoints(0, startCodePointIndex);
int end = text.offsetByCodePoints(start, codePointCount);
String result = text.substring(start, end);
~~~

Validate `startCodePointIndex`, `codePointCount`, and total code points before calling. Never add a code point count directly to a UTF-16 index if the span may contain supplementary code points.

## 11. Length Boundaries Must Be Defined from Product Requirements

A requirement like "name at most 20 characters" is ambiguous. It could mean:

- At most 20 UTF-16 code units (a limit of certain APIs or storage).
- At most 20 Unicode code points.
- At most 20 grapheme clusters (user-perceived characters).
- At most a certain number of UTF-8 bytes to fit a protocol or storage column.

These four measurements can produce different results. Do not substitute code point count for byte-length checking if the actual transport limit is bytes. Do not substitute code point iteration for grapheme segmentation if the goal is truncating a display name without splitting an emoji cluster.

This lesson performs **slicing by Unicode code point**, without promising to preserve grapheme clusters.

## 12. Invalid Input: Unpaired Surrogates

A Java String can still contain an isolated high surrogate or low surrogate, such as from an incorrect `substring` cut or an invalid `char[]`. `String` does not enforce well-formed UTF-16 contents automatically.

Example constructing malformed data without writing raw surrogates directly in source:

~~~java
String loneHigh = String.valueOf((char) 0xD83D);
String loneLow = String.valueOf((char) 0xDE80);
String pair = new String(Character.toChars(0x1F680));

System.out.println(loneHigh.length()); // 1
System.out.println(loneLow.length());  // 1
System.out.println(pair.length());     // 2
~~~

`codePointAt(0)` on a lone surrogate returns the numeric value of the surrogate code unit instead of throwing an exception. Thus, `codePointCount` is not a well-formed UTF-16 validator.

When processing Unicode scalar values for text data, reject or handle errors per the input contract; never silently treat lone surrogates as valid characters.

## 13. Algorithm to Validate Well-Formed UTF-16

A string valid with respect to surrogate pairs must obey:

1. Every high surrogate must be immediately followed by a low surrogate.
2. No isolated low surrogate may appear.
3. All non-surrogate `char`s are accepted as standalone UTF-16 code units.

~~~java
public static boolean isWellFormedUtf16(String text) {
    if (text == null) {
        throw new IllegalArgumentException("text is null");
    }

    for (int i = 0; i < text.length(); i++) {
        char current = text.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i++; // Bỏ qua low surrogate đã ghép cặp.
        } else if (Character.isLowSurrogate(current)) {
            return false;
        }
    }

    return true;
}
~~~

Time complexity: O(n) in UTF-16 code units; auxiliary memory O(1).

This validator only checks surrogate structure and does not cover every protocol validation rule. For example, a system might forbid NUL, control characters, or require normalization per specific domain rules.

## 14. Validating Unicode Scalar Values When Building Strings

`Character.isValidCodePoint(int)` checks the range U+0000–U+10FFFF. However, surrogate values lie in this range; they are not scalar values.

Use both conditions:

~~~java
public static boolean isUnicodeScalarValue(int value) {
    return Character.isValidCodePoint(value)
            && !(value >= 0xD800 && value <= 0xDFFF);
}
~~~

When building a string:

~~~java
public static String fromCodePoints(int[] values) {
    if (values == null) {
        throw new IllegalArgumentException("values is null");
    }

    StringBuilder result = new StringBuilder();

    for (int i = 0; i < values.length; i++) {
        int codePoint = values[i];

        if (!isUnicodeScalarValue(codePoint)) {
            throw new IllegalArgumentException(
                "Invalid scalar at index " + i
            );
        }

        result.appendCodePoint(codePoint);
    }

    return result.toString();
}
~~~

`StringBuilder.appendCodePoint` and `Character.toChars` generate the proper two `char`s for supplementary code points. Manually appending a single surrogate `char` into a builder does not produce a valid scalar.

## 15. Capstone Problem: API to Build

Suppose a service receives display names and needs to handle UTF-16 text safely. Build a utility class `UnicodeCapstone` with the following methods:

| Method | Contract |
|---|---|
| `isWellFormedUtf16(String)` | Returns true if there are no unpaired surrogates |
| `isUnicodeScalarValue(int)` | Accepts Unicode scalar values |
| `codePointLength(String)` | Returns code point count, rejecting malformed strings |
| `codePoints(String)` | Returns an `int[]` of code points in order |
| `sliceByCodePoints(String, int, int)` | Slices from a code point offset for a code point count |
| `fromCodePoints(int[])` | Builds a string from Unicode scalar values |
| `utf8ByteCount(String)` | Counts UTF-8 bytes, failing on malformed input |
| `toCodePointList(String)` | Formats U+XXXX values for debugging |

Design rules:

- Null String or int[] parameters are invalid inputs, throwing `IllegalArgumentException`.
- Strings containing lone surrogates are rejected.
- Negative indices, negative lengths, or ranges exceeding total code points are rejected.
- Empty slices are valid when start equals total code points and count equals 0.
- Do not use Java 8+ APIs such as `String.codePoints()` in the Java 5 version.
- Do not use `String.length()` as a substitute for code point count.

## 16. Complete Solution — UnicodeCapstone.java

Save the following as `UnicodeCapstone.java` in a Java practice project. No external libraries are needed; the code uses standard APIs present since Java 5.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.util.Locale;

public final class UnicodeCapstone {

    private UnicodeCapstone() {
    }

    public static boolean isWellFormedUtf16(String text) {
        if (text == null) {
            throw new IllegalArgumentException("text is null");
        }

        for (int i = 0; i < text.length(); i++) {
            char current = text.charAt(i);

            if (Character.isHighSurrogate(current)) {
                if (i + 1 >= text.length()
                        || !Character.isLowSurrogate(text.charAt(i + 1))) {
                    return false;
                }
                i++;
            } else if (Character.isLowSurrogate(current)) {
                return false;
            }
        }

        return true;
    }

    public static boolean isUnicodeScalarValue(int value) {
        return Character.isValidCodePoint(value)
                && !(value >= 0xD800 && value <= 0xDFFF);
    }

    private static void requireWellFormed(String text) {
        if (!isWellFormedUtf16(text)) {
            throw new IllegalArgumentException(
                "Malformed UTF-16: unpaired surrogate"
            );
        }
    }

    public static int codePointLength(String text) {
        requireWellFormed(text);
        return text.codePointCount(0, text.length());
    }

    public static int[] codePoints(String text) {
        requireWellFormed(text);

        int[] result =
            new int[text.codePointCount(0, text.length())];

        int output = 0;

        for (int index = 0; index < text.length();) {
            int cp = text.codePointAt(index);
            result[output++] = cp;
            index += Character.charCount(cp);
        }

        return result;
    }

    public static String sliceByCodePoints(
            String text, int startCodePoint, int count) {

        requireWellFormed(text);

        int total = text.codePointCount(0, text.length());

        if (startCodePoint < 0 || count < 0
                || startCodePoint > total
                || count > total - startCodePoint) {
            throw new IndexOutOfBoundsException(
                "Invalid code point range"
            );
        }

        int startUtf16 =
            text.offsetByCodePoints(0, startCodePoint);

        int endUtf16 =
            text.offsetByCodePoints(startUtf16, count);

        return text.substring(startUtf16, endUtf16);
    }

    public static String fromCodePoints(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("values is null");
        }

        StringBuilder result = new StringBuilder();

        for (int i = 0; i < values.length; i++) {
            if (!isUnicodeScalarValue(values[i])) {
                throw new IllegalArgumentException(
                    "Invalid scalar at index " + i
                );
            }
            result.appendCodePoint(values[i]);
        }

        return result.toString();
    }

    public static int utf8ByteCount(String text)
            throws CharacterCodingException {

        requireWellFormed(text);

        CharsetEncoder encoder =
            Charset.forName("UTF-8")
                .newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        ByteBuffer encoded = encoder.encode(CharBuffer.wrap(text));
        return encoded.remaining();
    }

    public static String toCodePointList(String text) {
        int[] values = codePoints(text);
        StringBuilder out = new StringBuilder();

        for (int i = 0; i < values.length; i++) {
            if (i > 0) {
                out.append(" ");
            }

            String hex =
                Integer.toHexString(values[i]).toUpperCase(Locale.US);

            out.append("U+");
            for (int width = hex.length(); width < 4; width++) {
                out.append('0');
            }
            out.append(hex);
        }

        return out.toString();
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        String rocket = new String(Character.toChars(0x1F680));
        String sample = "A" + rocket + "B";

        check(sample.length() == 4, "UTF-16 length");
        check(codePointLength(sample) == 3, "code point length");

        check(sample.codePointAt(1) == 0x1F680, "rocket point");
        check(sample.offsetByCodePoints(0, 2) == 3, "offset");

        String prefix = sliceByCodePoints(sample, 0, 2);
        check(prefix.equals("A" + rocket), "safe slice");

        check(isWellFormedUtf16(prefix), "slice is well formed");
        check(sliceByCodePoints(sample, 3, 0).equals(""),
              "empty slice at end");

        int[] values = codePoints(sample);
        check(values.length == 3, "three scalar values");
        check(values[0] == 0x41, "A");
        check(values[1] == 0x1F680, "rocket");
        check(values[2] == 0x42, "B");

        check(fromCodePoints(values).equals(sample), "round trip");
        check(utf8ByteCount(sample) == 6, "UTF-8 byte count");

        String loneHigh = String.valueOf((char) 0xD83D);
        String loneLow = String.valueOf((char) 0xDE80);

        check(!isWellFormedUtf16(loneHigh), "lone high");
        check(!isWellFormedUtf16(loneLow), "lone low");
        check(!isUnicodeScalarValue(0xD800), "surrogate scalar");
        check(!isUnicodeScalarValue(0x110000), "out of range");

        boolean badUtf16Rejected = false;
        try {
            sliceByCodePoints(loneHigh, 0, 1);
        } catch (IllegalArgumentException expected) {
            badUtf16Rejected = true;
        }
        check(badUtf16Rejected, "reject malformed UTF-16");

        boolean badScalarRejected = false;
        try {
            fromCodePoints(new int[] { 0xD800 });
        } catch (IllegalArgumentException expected) {
            badScalarRejected = true;
        }
        check(badScalarRejected, "reject surrogate scalar");

        boolean badRangeRejected = false;
        try {
            sliceByCodePoints(sample, 2, 2);
        } catch (IndexOutOfBoundsException expected) {
            badRangeRejected = true;
        }
        check(badRangeRejected, "reject invalid range");

        System.out.println("text=" + sample);
        System.out.println("UTF-16 units=" + sample.length());
        System.out.println("code points=" + codePointLength(sample));
        System.out.println("UTF-8 bytes=" + utf8ByteCount(sample));
        System.out.println("points=" + toCodePointList(sample));
        System.out.println("prefix=" + prefix);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

### Explaining Key Decisions

- `requireWellFormed` separates input policy from utility methods.
- `codePoints` iterates code point by code point, advancing the index with `Character.charCount`.
- `sliceByCodePoints` calls `offsetByCodePoints` twice to preserve surrogate pairs.
- `count > total - startCodePoint` avoids integer overflow from `start + count`.
- `fromCodePoints` rejects both out-of-range values and surrogate code points.
- `utf8ByteCount` configures the encoder with `CodingErrorAction.REPORT` instead of silently replacing bad input.
- `check` is an explicit assertion; it does not depend on Java's `-ea` flag.

`toCodePointList` is for debugging only. It does not replace Unicode normalization, grapheme segmentation, or context-specific input security checks.

## 17. Running and Verifying Results

With a JDK providing the Java compiler:

~~~text
javac UnicodeCapstone.java
java UnicodeCapstone
~~~

Corresponding output:

~~~text
text=A🚀B
UTF-16 units=4
code points=3
UTF-8 bytes=6
points=U+0041 U+1F680 U+0042
prefix=A🚀
ALL CHECKS PASSED
~~~

If the console lacks font support or an appropriate output encoding, the two lines containing 🚀 may render differently than expected. Also verify the sequence `U+0041 U+1F680 U+0042` and the assertions; a font rendering issue does not necessarily indicate a bug in the String's in-memory representation.

You do not need to run on an actual Java 5 runtime to understand the mechanism, yet the code above only uses syntax and standard APIs present since Java 5. When a project targets a specific release, compile and test on that exact target to catch runtime and console configuration differences.

## 18. Why Does UTF-8 Byte Length Differ from UTF-16 Length?

UTF-8 uses 1–4 bytes per Unicode scalar value; UTF-16 uses one or two 16-bit code units.

For `A🚀B`:

~~~text
A          -> 41
🚀         -> F0 9F 9A 80
B          -> 42

UTF-8 bytes: 41 F0 9F 9A 80 42
Tổng: 6 byte
UTF-16 code units: 4
Unicode code points: 3
~~~

Do not call `String.length()` the "byte count" of a string. A Java String is not measured in UTF-8 bytes until an encoding step occurs.

`Charset.forName("UTF-8")` works in Java 5. `StandardCharsets.UTF_8` was added in Java 7; it can be used in modern applications, but not in Java 5-compatible examples.

If an application stores into a byte-limited column or sends payloads over a byte-limited protocol, check size **after encoding** with the actual charset.

## 19. Strict Encoding and Data Errors

When encoding a malformed string containing a lone surrogate, an encoder can apply one of these policies:

- `REPORT`: raise an error.
- `REPLACE`: substitute malformed sequences with replacement bytes.
- `IGNORE`: drop malformed parts.

This lab selects `REPORT` to prevent silent data loss. Even though `requireWellFormed` already rejects lone surrogates, explicit encoder configuration still documents the policy if the input-handling layer changes.

For a strict round-trip, the decoder should also use `CodingErrorAction.REPORT` when receiving invalid UTF-8 bytes:

~~~java
Charset utf8 = Charset.forName("UTF-8");

String decoded = utf8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT)
    .decode(encodedBytes)
    .toString();
~~~

The example assumes `encodedBytes` is a `ByteBuffer` positioned properly for reading. After encoding with `CharsetEncoder.encode`, the resulting ByteBuffer is typically ready for reading; when using a manually written ByteBuffer, call `flip()` before decoding.

Distinguish UTF-16 input errors (surrogates) from UTF-8 input errors (byte sequences) and font rendering issues. These three concerns belong to different layers.

## 20. Code Points Are Not User-Perceived Characters

One grapheme cluster may comprise **multiple code points**:

- The letter `e` and combining acute accent U+0301 can render like the precomposed letter é U+00E9.
- An emoji with a skin tone modifier consists of multiple code points.
- A family or profession emoji may use Zero Width Joiner (U+200D).
- Flag emojis are typically represented by pairs of regional indicator code points.

The `sliceByCodePoints` method preserves surrogate pairs, yet **can still slice in the middle of a grapheme cluster**. For example, it can separate `e` from its combining mark or split a ZWJ emoji sequence.

If the requirement is "limit to 20 user-visible characters", choose a library or API performing grapheme segmentation according to the Unicode version to support. Java has long provided `BreakIterator`, though emoji/ZWJ segmentation accuracy depends on the JDK version and supported rule sets; do not assume older implementations satisfy modern emoji standards.

This lesson only commits to **UTF-16 surrogate pair and Unicode code point safety**, not preserving every grapheme cluster.

## 21. Unicode Normalization Differs from Code Point Iteration

Two strings can look identical yet contain different code points:

~~~text
Dạng precomposed:  U+00E9
Dạng decomposed:   U+0065 U+0301
~~~

They may be equivalent under Unicode canonical equivalence, yet not equal via `String.equals` because their UTF-16 code unit sequences differ.

When a system needs to compare text under a normalization policy:

- Determine whether Unicode NFC/NFD is needed and in which business context.
- Normalize at one consistent boundary rather than letting each service decide independently.
- Do not treat normalization as protection against all forms of spoofing.
- For identifiers, add character allowlist rules and comparison policies.

`java.text.Normalizer` was added in Java 6, not Java 5. When targeting modern Java, you can use `Normalizer.normalize(text, Normalizer.Form.NFC)` as required. This is separate from code point iteration; do not silently insert normalization into a slicing method whose contract only states string slicing.

## 22. Complexity and Optimization

Iterating code points by advancing a UTF-16 index with `Character.charCount` runs in O(n) time and avoids allocating a code point array if only counting or streaming internally.

Typical costs:

| Operation | Notes |
|---|---|
| `length()` | Gets UTF-16 code unit count; no code point traversal |
| `codePointCount(0, n)` | Must scan the span to count surrogate pairs |
| `offsetByCodePoints` | Must scan from start index by code point count |
| `toCharArray()` | Creates a copy of `char` data |
| `codePoints(String)` in this lesson | Allocates an `int[]` array requiring extra memory |
| `substring` | Returns a substring by UTF-16 indices; internal copy/sharing cost varies by JDK |

Do not write a loop calling `offsetByCodePoints(0, i)` for every `i` from 0 to n when sequential traversal is the goal; repeatedly scanning from the beginning can degrade to O(n²). Maintain a single UTF-16 index and advance with `Character.charCount`.

Do not materialize an entire code point array for every request if the workload only needs validation or counting. For very large strings, bound input size and allocate resources judiciously.

## 23. Testing Special Boundaries

Minimum test groups:

| Input | Data | Expected Result |
|---|---|---|
| Empty string | `""` | 0 UTF-16 units and 0 code points |
| ASCII | `"ABC"` | 3 units, 3 code points |
| Non-surrogate BMP | `"中"` | 1 unit, 1 code point |
| Supplementary | `"🚀"` | 2 units, 1 code point |
| Mixed | `"A🚀B"` | 4 units, 3 code points |
| Two consecutive supplementary | `"🚀𝄞"` | 4 units, 2 code points |
| Lone high surrogate | `(char) 0xD83D` | isWellFormedUtf16 returns false |
| Lone low surrogate | `(char) 0xDE80` | isWellFormedUtf16 returns false |
| Two consecutive high surrogates | `0xD83D, 0xD83D` | isWellFormedUtf16 returns false |
| High + BMP | `0xD83D, 'A'` | isWellFormedUtf16 returns false |
| Slice across supplementary | First two code points of `A🚀B` | `"A🚀"`, no lone surrogate |
| Empty slice at end of string | start == total, count == 0 | Empty string |
| Negative index | start == -1 | Throws IndexOutOfBoundsException |
| Out-of-bounds range | start + count > total | Throws IndexOutOfBoundsException |
| Surrogate scalar | 0xD800 | fromCodePoints rejects |
| Above Unicode max | 0x110000 | fromCodePoints rejects |
| UTF-8 length | `A🚀B` | 6 bytes |

Never rely on an ASCII-only test suite because any confusion between `char` and code point stays hidden. Test supplementary code points at the beginning, middle, and end of strings.

## 24. A Business Bug Example and Its Fix

Suppose a service truncates a display name to at most 2 code points:

~~~java
// Sai: maxlength được hiểu là UTF-16 char count.
String unsafe = displayName.substring(
    0, Math.min(2, displayName.length())
);
~~~

For `A🚀B`, that code returns `A` plus an isolated high surrogate, producing malformed output.

Fix:

~~~java
int total = UnicodeCapstone.codePointLength(displayName);
int count = Math.min(2, total);

String safe = UnicodeCapstone.sliceByCodePoints(
    displayName, 0, count
);
~~~

The fixed code protects surrogate pairs and avoids out-of-range access. If the UX limit is two grapheme clusters, replace `sliceByCodePoints` with an appropriate grapheme segmentation mechanism rather than merely renaming the method.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `length()` = code point count | Miscounts when supplementary chars exist | Use `codePointCount` |
| `charAt(i)` always returns a whole character | Gets half of a surrogate pair | Use `codePointAt` with a proper UTF-16 index |
| Incrementing `i++` for every code point | Steps into low surrogate | Advance by `Character.charCount` |
| Passing code point index directly to substring | Cuts at wrong boundary | Use `offsetByCodePoints` |
| Treating `isValidCodePoint` as scalar validator | Permits surrogate values | Exclude U+D800–U+DFFF |
| Expecting `codePointCount` to catch malformed UTF-16 | Lone surrogates go unreported | Validate surrogate pairing separately |
| Assuming code point count equals grapheme count | Splits combining marks/ZWJ | Use grapheme segmentation |
| Using UTF-16 length to bound bytes | Exceeds transport byte limit | Encode and count bytes |
| Assuming default encoder reports all errors | May silently replace bad data | Configure `CodingErrorAction.REPORT` |
| Using Java 8-only methods in Java 5 examples | Fails to compile targeting Java 5 | Use Java 5 code point APIs |
| Normalizing without a policy | Alters data/code point counts unexpectedly | Normalize under an explicit contract |
| Testing only ASCII | Misses surrogate slicing bugs | Test supplementary and malformed inputs |

## 26. Extension Exercises

**Exercise A — Exact limit:** Write a method taking a valid string and maximum code point count. If the string is longer, return the prefix with at most that many code points; if shorter, return it unchanged. Never split a surrogate pair.

**Exercise B — Find code point:** Write a method returning the UTF-16 index of the first occurrence of a given code point. Do not use `String.indexOf(char)` to search for supplementary code points; validate the scalar and iterate by code point.

**Exercise C — Round-trip:** Given `"🚀𝄞"`, convert to `int[]` and rebuild the String. Verify `equals` and code point count.

**Exercise D — Malformed input:** Write a test constructing two consecutive high surrogates. Verify the validator returns false and slice throws `IllegalArgumentException`.

**Exercise E — UX:** Construct an example with a combining accent or ZWJ emoji and demonstrate that slicing by code point can split a grapheme cluster. Identify the library/segmentation strategy needed for a real product requirement.

### Answer Hints

- A: compute total via `codePointLength`, take `Math.min`, then call `sliceByCodePoints(text, 0, count)`.
- B: advance a UTF-16 index using `charCount`, comparing `text.codePointAt(index)` against the target code point.
- C: use `codePoints` and `fromCodePoints`; two supplementary code points take four UTF-16 units.
- D: use `String.valueOf((char) 0xD83D) + String.valueOf((char) 0xD83D)`.
- E: segmentation choice must follow the Unicode grapheme cluster specification and supported version; it cannot be solved with `codePointCount` alone.

## 27. Capstone Completion Checklist

- [ ] Explain why `A🚀B` has `length() == 4` yet 3 code points.
- [ ] State the exact UTF-16 surrogate pair for U+1F680.
- [ ] Use the `codePointAt` + `charCount` loop.
- [ ] Implement slicing using `offsetByCodePoints`.
- [ ] Handle empty ranges, negative indices, and out-of-bounds properly.
- [ ] Detect lone high/low surrogates.
- [ ] Distinguish `isValidCodePoint` from Unicode scalar validation.
- [ ] Construct strings using `appendCodePoint`.
- [ ] Verify UTF-8 byte counts and strict error policies.
- [ ] Explain the difference between a code point and a grapheme cluster.
- [ ] Include tests for supplementary characters at the start, middle, and end of strings.
- [ ] Avoid Java 8+ APIs in code required to be Java 5-compatible.

## 28. Summary and Practical Application

**Java's `char` unit is a UTF-16 code unit, not always a Unicode code point.** Characters outside the BMP require two `char`s. When building Unicode handling from Java 5 through modern Java, use `codePointAt`, `Character.charCount`, `codePointCount`, and `offsetByCodePoints` appropriately.

A real input-handling system should separate four policies: UTF-16 well-formedness, code point/range logic, Unicode normalization if applicable, and grapheme segmentation for UI concerns. Never substitute `String.length()` or `charAt()` mechanically for any of these policies.

The capstone solution demonstrates a utility using only still-useful APIs: never splitting surrogate pairs, never emitting surrogate scalars, and distinguishing byte length from code point count. For internationalized products, continue verifying Unicode versions, security policies, and grapheme cluster support of the chosen runtime or library.

## 29. References

- [String — Java SE 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/String.html): `codePointAt`, `codePointCount`, `offsetByCodePoints`.
- [Character — Java SE 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/Character.html): surrogate utilities, `toChars`, and `charCount`.
- [StringBuilder — Java SE 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/StringBuilder.html): `appendCodePoint`.
- [CharsetEncoder — Java SE 8 API](https://docs.oracle.com/javase/8/docs/api/java/nio/charset/CharsetEncoder.html): handling malformed input.
- [Unicode Standard — Character Encoding](https://www.unicode.org/versions/latest/): code points, surrogates, and normalization by Unicode version.
- [Unicode UAX #29 — Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme cluster boundaries.
