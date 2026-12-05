# appendCodePoint and Non-BMP Unicode Data

## 1. Why does StringBuilder need appendCodePoint?

In the Java API model, String and StringBuilder are indexed by UTF-16 code units (char). Many common code points lie in the Basic Multilingual Plane (BMP) and are represented by one char; code points outside the BMP require two chars forming a surrogate pair.

Therefore, a character such as the emoji 😀 may be seen by the user as one symbol, yet in StringBuilder it occupies two char units.

appendCodePoint(int) takes a Unicode code point and appends the corresponding UTF-16 representation to the builder. This method is useful when input data is already represented as code point numbers, such as when reading from a code table, parser, protocol, or Unicode processing algorithm.

Points to distinguish:

- append(char) appends one UTF-16 code unit.
- append(int) appends the integer representation in decimal form.
- appendCodePoint(int) appends the character corresponding to the Unicode code point.

Do not replace appendCodePoint with append(int) when the int variable holds a code point.

## 2. Code unit, code point, and displayed character

These three concepts are not identical:

| Concept | Meaning | Example |
| --- | --- | --- |
| UTF-16 code unit | A 16-bit char unit in Java | A BMP code point usually takes 1; a non-BMP code point takes 2 |
| Unicode code point | A value in the Unicode code space from U+0000 to U+10FFFF | U+0041, U+1F600 |
| Grapheme cluster | The text unit a reader usually perceives as one character | Letter with combining diacritic, emoji with modifier, or ZWJ emoji sequence |

Example:

```java
String text = "A😀e\u0301";

System.out.println(text.length()); // 5 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 4 code points
```

The string consists of:

- A: one code unit and one code point.
- 😀: one code point outside the BMP, using two code units.
- e combined with combining acute accent U+0301: two code points, usually displayed as one grapheme cluster é.

Therefore, length() does not count code points and codePointCount() does not count grapheme clusters either. If a UI needs to count user-visible characters, a Unicode-appropriate grapheme segmentation algorithm is needed, not just length() or codePointCount().

## 3. How appendCodePoint works

StringBuilder.appendCodePoint(int codePoint) appends the UTF-16 representation of the code point:

- A code point in the BMP is appended as a single char.
- A code point outside the BMP is converted into a high surrogate and low surrogate and both are appended.
- A value outside the valid code point domain causes the method to throw IllegalArgumentException.

Example:

```java
StringBuilder builder = new StringBuilder();
builder.appendCodePoint('A');
builder.appendCodePoint(0x1F600); // 😀
builder.appendCodePoint(0x1F680); // 🚀

System.out.println(builder);
```

There is no need to calculate surrogate pairs manually in normal application code. appendCodePoint expresses intent clearly and avoids reversing high/low surrogates.

## 4. appendCodePoint differs from append(char) and append(int)

This is the most important difference when working with code points:

```java
int codePoint = 0x1F600;

StringBuilder correct = new StringBuilder();
correct.appendCodePoint(codePoint);

StringBuilder asNumber = new StringBuilder();
asNumber.append(codePoint);

System.out.println(correct);  // 😀
System.out.println(asNumber); // 128512
```

The append(int) overload is chosen because the argument type is int; it appends the digits 1, 2, 8, 5, 1, 2. To append the corresponding Unicode character, explicitly call appendCodePoint.

If constructing surrogates manually:

```java
int codePoint = 0x1F600;
char high = Character.highSurrogate(codePoint);
char low = Character.lowSurrogate(codePoint);

StringBuilder builder = new StringBuilder();
builder.append(high).append(low);
```

This manual approach is valid if ordered correctly, though usually unnecessary. Prefer appendCodePoint so the code directly shows the data is a code point.

## 5. Iterating a string by code point

A loop incrementing the index by each char unit can split a surrogate pair in half:

```java
String text = "A😀B";

for (int i = 0; i < text.length(); i++) {
    char unit = text.charAt(i);
    System.out.printf("U+%04X%n", (int) unit);
}
```

With the string above, the loop sees two separate surrogates for the emoji. If the algorithm needs to process each code point, use codePointAt and advance the index by Character.charCount:

```java
String text = "A😀B";

for (int i = 0; i < text.length();) {
    int codePoint = text.codePointAt(i);
    processCodePoint(codePoint);
    i += Character.charCount(codePoint);
}
```

Character.charCount(codePoint) returns 1 for code points inside the BMP and 2 for code points outside the BMP. If the string has an unpaired lone surrogate, codePointAt returns that surrogate value at that position and charCount is 1; iteration does not automatically fix malformed data.

### 5.1. Copying a string by code point

The loop above can be used to build a new builder:

```java
static String copyByCodePoint(String source) {
    StringBuilder result = new StringBuilder(source.length());

    for (int i = 0; i < source.length();) {
        int codePoint = source.codePointAt(i);
        result.appendCodePoint(codePoint);
        i += Character.charCount(codePoint);
    }

    return result.toString();
}
```

Initial capacity uses source.length() because that is the maximum number of code units needed to hold the same string again. If only appending code points read from the source, the builder will not need more than the original number of code units.

## 6. Building a string from an array of code points

When data is stored as integers, appendCodePoint is the direct way:

```java
int[] codePoints = {
        0x004A, // J
        0x0061, // a
        0x0076, // v
        0x0061, // a
        0x1F680 // 🚀
};

StringBuilder builder = new StringBuilder(codePoints.length);
for (int codePoint : codePoints) {
    builder.appendCodePoint(codePoint);
}

String result = builder.toString();
System.out.println(result); // Java🚀
```

The example using capacity equal to the number of code point elements is only an estimate. Each code point outside the BMP needs two code units, so a more accurate expected capacity can sum Character.charCount(codePoint) after validating data.

```java
static int requiredUtf16Units(int[] codePoints) {
    int units = 0;
    for (int codePoint : codePoints) {
        if (!isUnicodeScalarValue(codePoint)) {
            throw new IllegalArgumentException(
                    "Invalid Unicode scalar value: " + codePoint);
        }
        units = Math.addExact(units, Character.charCount(codePoint));
    }
    return units;
}
```

Math.addExact detects integer overflow rather than letting capacity be miscomputed as negative or smaller than expected. If pre-calculation is not needed, letting the builder expand automatically is usually simpler.

## 7. Valid code points and Unicode scalar values

Not every integer is a valid code point. The Unicode code space is bounded from U+0000 to U+10FFFF. In addition, the range U+D800 to U+DFFF is reserved for surrogates in UTF-16.

Distinguish:

- Character.isValidCodePoint(value) checks whether the value lies within the Unicode code point range.
- A Unicode scalar value is a code point not in the surrogate range U+D800..U+DFFF.

Surrogate code points are not scalar values. In a standard Unicode text stream, character data should be represented by scalar values; a lone surrogate is usually a sign of corrupted or incomplete UTF-16 data.

Note: Character.isValidCodePoint(0xD800) still returns true because this value lies in the code point range. appendCodePoint(0xD800) can append a lone surrogate to the builder; if the data contract requires Unicode scalar values, the application must exclude the surrogate range before calling.

Function checking for a scalar value:

```java
static boolean isUnicodeScalarValue(int value) {
    return Character.isValidCodePoint(value)
            && (value < Character.MIN_SURROGATE
                || value > Character.MAX_SURROGATE);
}
```

If data comes from an untrusted source or a protocol requires well-formed Unicode, validate scalar values before appending. appendCodePoint checks the code point range but does not replace the application's Unicode scalar validation policy.

Example:

```java
static void appendValidated(StringBuilder target, int value) {
    if (!isUnicodeScalarValue(value)) {
        throw new IllegalArgumentException(
                "Not a Unicode scalar value: U+"
                        + Integer.toHexString(value));
    }
    target.appendCodePoint(value);
}
```

## 8. Surrogate pairs and incomplete UTF-16 data

A code point outside the BMP is encoded using two code units:

- High surrogate lies in U+D800..U+DBFF.
- Low surrogate lies in U+DC00..U+DFFF.

The order is always high surrogate first, low surrogate second. Java provides APIs for checking and converting:

| API | Purpose |
| --- | --- |
| Character.isHighSurrogate(char) | Checks whether a code unit is a high surrogate |
| Character.isLowSurrogate(char) | Checks whether a code unit is a low surrogate |
| Character.isSurrogatePair(char, char) | Checks whether two code units form a properly ordered pair |
| Character.toCodePoint(char, char) | Combines a surrogate pair into a code point |
| Character.highSurrogate(int) / lowSurrogate(int) | Produces two code units from a non-BMP code point |
| Character.toChars(int) | Converts a code point into one or two chars |

Example verifying a pair:

```java
int codePoint = 0x1F600;
char[] pair = Character.toChars(codePoint);

if (pair.length == 2
        && Character.isSurrogatePair(pair[0], pair[1])) {
    int restored = Character.toCodePoint(pair[0], pair[1]);
    System.out.printf("U+%X%n", restored);
}
```

Do not split a surrogate pair by slicing a string at arbitrary char indices. If slicing by code point is needed, use offsetByCodePoints to find the UTF-16 index boundary:

```java
String text = "A😀BC";
int endOfFirstTwoCodePoints = text.offsetByCodePoints(0, 2);
String firstTwo = text.substring(0, endOfFirstTwoCodePoints);

System.out.println(firstTwo); // A😀
```

offsetByCodePoints guarantees not cutting inside a valid surrogate pair. It does not segment grapheme clusters; an emoji with a modifier or a sequence joined by zero-width joiner may still consist of multiple code points.

## 9. Handling strings with lone surrogates

Java String and StringBuilder can contain non-well-formed UTF-16 strings, such as a high surrogate without a following low surrogate. This can happen when data is cut mid-pair, concatenated at wrong boundaries, or received from invalid input.

Example creating incomplete data:

```java
String malformed = new String(new char[] { '\uD83D' });
System.out.println(malformed.length()); // 1
System.out.println(malformed.codePointCount(0, malformed.length())); // 1
```

codePointCount counts a lone surrogate as one code point in a Java string, but that does not turn it into a valid Unicode scalar value. Therefore:

- Do not use codePointCount as a UTF-16 validator.
- Do not assume every String contains complete surrogate pairs.
- If well-formed data is needed, check high/low surrogate pairs or use an encoder in error-reporting mode.
- When slicing/joining strings, maintain code point boundaries and validate inputs according to protocol requirements.

A well-formed UTF-16 checker can iterate over each code unit:

```java
static boolean isWellFormedUtf16(CharSequence text) {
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
```

This function only checks surrogate pair structure. It does not check business rules, control characters, characters disallowed in a protocol, or Unicode normalization.

## 10. A code point is not synonymous with a grapheme cluster

appendCodePoint appends exactly one code point. However, a user may view multiple code points as one displayed character:

- A letter plus a combining mark, such as e + U+0301.
- An emoji plus a skin-tone modifier.
- A flag formed from two regional indicators.
- A family emoji sequence joined by zero-width joiners.

Therefore, do not use appendCodePoint to infer adding one user-visible character. It appends one specific code point. If input length needs to be limited by grapheme clusters, a Unicode text segmenter is required, such as BreakIterator or a grapheme-handling library matching the Unicode version supported by the application.

BreakIterator.getCharacterInstance(Locale) can be used to segment character units according to JDK rules:

```java
import java.text.BreakIterator;
import java.util.Locale;

String text = "e\u0301";
BreakIterator iterator =
        BreakIterator.getCharacterInstance(Locale.ROOT);
iterator.setText(text);

int count = 0;
for (int start = iterator.first(),
         end = iterator.next();
     end != BreakIterator.DONE;
     start = end, end = iterator.next()) {
    count++;
}
```

Segmentation rules depend on the JDK's Unicode data and product goals. If compliance with a specific Unicode version or complex emoji handling is required, verify the capabilities of the chosen segmentation library.

## 11. Converting to UTF-8 when writing externally

appendCodePoint produces UTF-16 content in the builder; it does not encode UTF-8. When converting a string to bytes, choose the charset at the write step:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

StringBuilder builder = new StringBuilder();
builder.append("Hello ");
builder.appendCodePoint(0x1F600);

byte[] utf8 = builder.toString().getBytes(StandardCharsets.UTF_8);
Files.write(Path.of("message.txt"), utf8);
```

In real code, Files.writeString(path, text, StandardCharsets.UTF_8) can be used on modern Java. The key point is to choose a charset explicitly; do not depend on the machine's default charset.

If data may contain lone surrogates and the application needs to reject rather than replace them with replacement characters, use CharsetEncoder with CodingErrorAction.REPORT:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static ByteBuffer encodeStrictUtf8(String text)
        throws CharacterCodingException {
    CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    return encoder.encode(CharBuffer.wrap(text));
}
```

An encoder in REPORT mode throws CharacterCodingException when encountering malformed or unmappable input. This is an appropriate choice when data must strictly adhere to encoding; if policy permits replacement, use default replacement behavior or configure explicitly.

## 12. Using codePoints() when processing strings with streams

Since Java 8, String.codePoints() provides an IntStream consisting of the string's code points:

```java
String text = "A😀B";

text.codePoints()
        .forEach(codePoint -> System.out.printf("U+%04X%n", codePoint));

StringBuilder copy = new StringBuilder(text.length());
text.codePoints().forEach(copy::appendCodePoint);
```

This stream is convenient for code-point processing pipelines. It does not segment grapheme clusters and still emits lone surrogates according to Java's code point iteration rules.

For logic needing UTF-16 indices, a codePointAt loop combined with Character.charCount is usually easier to control than a stream.

## 13. Common mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Calling append(codePoint) | The append(int) overload writes decimal digits | Use appendCodePoint(codePoint) |
| Calling append((char) codePoint) for non-BMP code points | Casting loses information needed for a surrogate pair | Use appendCodePoint or Character.toChars |
| Treating length() as code point count | length() counts UTF-16 code units | Use codePointCount when counting code points |
| Incrementing index char by char when handling code points | Can treat high/low surrogates as two independent values | Use codePointAt and Character.charCount |
| Treating one code point as one displayed character | A grapheme cluster can consist of multiple code points | Use grapheme segmentation when the requirement is display length |
| Calling only isValidCodePoint to validate scalar | The surrogate range is in the code point domain but not scalar values | Exclude U+D800..U+DFFF when scalars are required |
| Assuming every String is well-formed UTF-16 | Java allows strings containing lone surrogates | Validate when receiving untrusted data or before strict encoding |
| Slicing a string mid-surrogate pair | Creates incomplete UTF-16 | Find offset using offsetByCodePoints |
| Thinking appendCodePoint encodes UTF-8 | The builder represents characters in UTF-16 | Choose charset at the encode/write step |
| Not specifying charset when writing files | Results depend on default configuration | Specify StandardCharsets.UTF_8 |

## 14. Self-check exercises

### Exercise 1: append(int) or appendCodePoint?

Variable int cp = 0x1F600. What does calling builder.append(cp) produce?

**Answer:** Writes the decimal digit string 128512. To add the emoji 😀, call builder.appendCodePoint(cp).

### Exercise 2: Length of an emoji

After new StringBuilder().appendCodePoint(0x1F600), what is length()?

**Answer:** Equal to 2 because a non-BMP code point is represented by a UTF-16 surrogate pair.

### Exercise 3: Counting code points

How many code units and how many code points are in the string A😀B?

**Answer:** 4 UTF-16 code units and 3 code points.

### Exercise 4: Iterating code points

Why is an i++ loop with charAt(i) unsuitable if an algorithm needs to process code points?

**Answer:** It can treat the two surrogates of the same non-BMP code point as two separate units. Use codePointAt(i) and increment i by Character.charCount(codePoint).

### Exercise 5: Scalar value

Does Character.isValidCodePoint(0xD800) mean U+D800 is a Unicode scalar value?

**Answer:** No. U+D800 belongs to the surrogate range; scalar values must exclude U+D800..U+DFFF.

### Exercise 6: Grapheme cluster

Why is codePointCount() insufficient to count the user-visible characters in the string e + combining acute accent?

**Answer:** The string has two code points but usually displays as one grapheme cluster. Grapheme segmentation is needed.

### Exercise 7: UTF-8 encoding

Does appendCodePoint(0x1F600) automatically convert the builder to UTF-8?

**Answer:** No. The builder represents content in UTF-16. Choose StandardCharsets.UTF_8 when converting to bytes or writing to a file.

### Exercise 8: Lone surrogate

codePointCount() returns 1 for an isolated high surrogate. Does that prove the string is well-formed?

**Answer:** No. Java counts a lone surrogate as one value at that position; surrogate-pair validation is needed if well-formed UTF-16 is required.

## 15. References

- [Java SE 25 API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): appendCodePoint, codePointAt, and builder operations.
- [Java SE 25 API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): code points, surrogates, scalar value checks, and UTF-16 conversion.
- [Java SE 25 API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): codePointCount, codePoints, offsetByCodePoints, and the UTF-16 model.
- [Java SE 25 API — CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): encoding characters to bytes and malformed input error policies.
- [Java SE 25 API — BreakIterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html): segmenting text by character, word, and sentence boundaries.

**Remember:** appendCodePoint(int) appends the UTF-16 representation of a code point; append(int) only appends the digits of an integer. Non-BMP code points occupy two code units, while a grapheme cluster may consist of multiple code points. When handling Unicode, iterate with codePointAt/charCount, validate scalar values if well-formed data is needed, and choose UTF-8 explicitly at the byte-writing step.
