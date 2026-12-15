# Testing Supplementary Code Points, Empty Strings, and Unicode Data

## Objective

When testing strings in Java 21, checking only `String.length()` or performing direct string equality checks is often insufficient. Java stores `String` content as UTF-16, so a Unicode character outside the Basic Multilingual Plane can occupy two `char`s while being only a single code point. Input data from various sources may also differ in Unicode representation, contain combining marks, Unicode whitespace, or invalid UTF-16 sequences.

This lesson builds a test suite for key cases: supplementary code points, empty and whitespace-only strings, code-point-based indexing, Unicode normalization, unpaired surrogates, and UTF-8 encoding/decoding. Examples use JUnit Jupiter and standard Java 21 APIs.

## 1. Distinguishing `char`, UTF-16 code unit, and Unicode code point

The `char` type in Java represents a 16-bit UTF-16 code unit. A code point within the BMP is typically stored as one `char`; a supplementary code point is represented by a surrogate pair consisting of a high surrogate and a low surrogate.

Example emoji `U+1F600` (GRINNING FACE):

```java
class SupplementaryCodePointExample {
    public static void main(String[] args) {
        int codePoint = 0x1F600;
        String emoji = new String(Character.toChars(codePoint));

        System.out.println(emoji);                              // 😀
        System.out.println(emoji.length());                     // 2 UTF-16 code units
        System.out.println(emoji.codePointCount(0, emoji.length())); // 1 code point
        System.out.printf("U+%X%n", emoji.codePointAt(0));      // U+1F600
    }
}
```

APIs to use depending on purpose:

| API | Unit or result | When to use |
|---|---|---|
| `length()` | Number of UTF-16 code units | When you need the length in `String`'s indexing unit |
| `charAt(index)` | A single UTF-16 code unit | When reading a code unit; not guaranteed to be a complete code point |
| `codePointAt(index)` | A code point at a UTF-16 index | When reading a Unicode character at a valid position |
| `codePointCount(begin, end)` | Number of code points in a UTF-16 range | When counting code points instead of `char`s |
| `codePoints()` | `IntStream` of code points | When iterating, filtering, or inspecting individual code points |
| `offsetByCodePoints(index, offset)` | UTF-16 index after advancing by a number of code points | When moving through a string without splitting inside a surrogate pair |

`String` index parameters remain UTF-16 indices, even when using `codePointAt()` or `offsetByCodePoints()`. The return value of `offsetByCodePoints()` is also a UTF-16 index to pass onward to APIs like `substring()`.

## 2. Testing supplementary code points

A test should verify the code unit count, the code point count, and the actual code point value simultaneously. Do not merely check that the string renders properly on the console, because fonts and terminal environments can affect display.

```java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class SupplementaryCodePointTest {
    @Test
    void emojiIsTwoCodeUnitsButOneCodePoint() {
        int expectedCodePoint = 0x1F600;
        String emoji = new String(Character.toChars(expectedCodePoint));

        assertEquals(2, emoji.length());
        assertEquals(1, emoji.codePointCount(0, emoji.length()));
        assertEquals(expectedCodePoint, emoji.codePointAt(0));
        assertArrayEquals(new int[] { expectedCodePoint },
                emoji.codePoints().toArray());
    }
}
```

`Character.toChars(codePoint)` converts a valid code point into one or two corresponding `char`s. Constructing the string this way makes it explicit that the test checks a specific code point, independent of whether the editor or source file encoding handles literal emojis directly.

### Testing iteration and indexing by code point

Suppose a string has BMP characters before and after an emoji. Code unit indices and code point positions will differ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CodePointOffsetTest {
    @Test
    void offsetByCodePointsDoesNotStopInsideSurrogatePair() {
        String emoji = new String(Character.toChars(0x1F680));
        String value = "A" + emoji + "B";

        assertEquals(4, value.length());
        assertEquals(3, value.codePointCount(0, value.length()));

        int indexOfB = value.offsetByCodePoints(0, 2);
        assertEquals(3, indexOfB);
        assertEquals("B", value.substring(indexOfB));
    }
}
```

In the string `A + emoji + B`, there are four UTF-16 code units but only three code points. After advancing past the first two code points, the corresponding index is `3`, because the emoji occupies two code units.

When you need to iterate over all code points, you can use `codePoints()`:

```java
class CodePointIterationExample {
    public static void main(String[] args) {
        String value = "A" + new String(Character.toChars(0x1F680)) + "B";

        value.codePoints().forEach(codePoint ->
                System.out.printf("U+%04X%n", codePoint));
    }
}
```

Do not use `for (int i = 0; i < value.length(); i++)` and treat `value.charAt(i)` as a complete character if the data can contain supplementary code points. That iteration visits individual code units and can split a surrogate pair.

## 3. Testing empty strings, blank strings, and `null`

An empty string (`""`) is a `String` object with length 0. A string containing only whitespace is not empty, yet it can be considered blank according to `String.isBlank()`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class EmptyAndBlankStringTest {
    @Test
    void emptyStringHasNoCodeUnitsOrCodePoints() {
        String value = "";

        assertTrue(value.isEmpty());
        assertTrue(value.isBlank());
        assertEquals(0, value.length());
        assertEquals(0, value.codePointCount(0, value.length()));
        assertEquals(0, value.codePoints().count());
        assertThrows(StringIndexOutOfBoundsException.class,
                () -> value.charAt(0));
    }

    @Test
    void whitespaceOnlyStringIsBlankButNotEmpty() {
        String value = "\u2003\t\n";

        assertFalse(value.isEmpty());
        assertTrue(value.isBlank());
        assertEquals("", value.strip());
    }
}
```

`isEmpty()` only checks whether the length is 0. `isBlank()` returns `true` if the string is empty or contains only code points recognized as whitespace by `Character.isWhitespace()`. `strip()` removes leading and trailing whitespace according to that same Unicode rule.

`null` differs from an empty string: `null` is not a `String` object, so calling `value.isEmpty()` when `value == null` throws `NullPointerException`. If an API permits `null`, test nullability rules separately rather than conflating `null` with empty or blank.

### Note on non-breaking space

Not every character that looks like a space is considered whitespace by `Character.isWhitespace()`. For example, `U+00A0` NO-BREAK SPACE is a space separator character, yet it is not recognized as standard whitespace by `isWhitespace()`. You can test it separately with `Character.isSpaceChar()`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class NonBreakingSpaceTest {
    @Test
    void nonBreakingSpaceHasItsOwnWhitespaceSemantics() {
        String value = "\u00A0";

        assertFalse(value.isBlank());
        assertEquals(value, value.strip());
        assertTrue(Character.isSpaceChar(value.codePointAt(0)));
    }
}
```

Whitespace validation rules should reflect the data contract. If the application wants to treat non-breaking space as whitespace to strip, define and test a dedicated normalization rule; do not assume `isBlank()` covers every space-like character.

## 4. Testing Unicode normalization

An identical-looking character can have multiple code point representations. For instance, the letter `é` can be represented by:

- `U+00E9`: a single code point LATIN SMALL LETTER E WITH ACUTE.
- `U+0065 U+0301`: the letter `e` followed by COMBINING ACUTE ACCENT.

Two strings can look identical yet `String.equals()` returns `false` if their code point sequences differ. `java.text.Normalizer` provides Unicode normalization forms to convert data into a consistent form when required by the application contract.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

import java.text.Normalizer;
import org.junit.jupiter.api.Test;

class UnicodeNormalizationTest {
    @Test
    void canonicalEquivalentStringsMatchAfterNfcNormalization() {
        String composed = "\u00E9";
        String decomposed = "e\u0301";

        assertNotEquals(composed, decomposed);

        String normalizedComposed =
                Normalizer.normalize(composed, Normalizer.Form.NFC);
        String normalizedDecomposed =
                Normalizer.normalize(decomposed, Normalizer.Form.NFC);

        assertEquals(normalizedComposed, normalizedDecomposed);
    }
}
```

The provided normalization forms include:

| Form | General meaning |
|---|---|
| `NFC` | Canonical decomposition followed by canonical composition where possible |
| `NFD` | Canonical decomposition |
| `NFKC` | Compatibility decomposition followed by canonical composition |
| `NFKD` | Compatibility decomposition |

`NFC` is typically chosen when comparing canonically equivalent strings. `NFKC` and `NFKD` can lose compatibility distinctions, so only use them when the data contract allows. Do not normalize arbitrary strings indiscriminately—especially opaque identifiers, signatures, tokens, or passwords where comparison rules are already defined separately.

## 5. Distinguishing code points from grapheme clusters

A code point does not always correspond to a character perceived by the user on screen. An accented letter can consist of multiple code points yet display as one character cluster. An emoji joined with a zero-width joiner can also consist of multiple code points yet render as a single icon.

Example of decomposed `é`:

```java
class CombiningMarkExample {
    public static void main(String[] args) {
        String decomposed = "e\u0301";
        System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
    }
}
```

Example of a family emoji sequence joined with zero-width joiners:

```java
class JoinedEmojiExample {
    public static void main(String[] args) {
        String family = "\uD83D\uDC68\u200D\uD83D\uDC69\u200D\uD83D\uDC67\u200D\uD83D\uDC66";
        System.out.println(family.codePointCount(0, family.length())); // 7
    }
}
```

These two examples show that `codePointCount()` counts code points, not grapheme clusters (user-perceived character clusters). If product requirements involve displayed character limits, cursor positions, or deleting a complete emoji, handle grapheme boundaries according to Unicode Text Segmentation (UAX #29). Do not use `length()` or `codePointCount()` as the count of displayed characters. A dedicated Unicode library such as ICU4J can be used when full support for modern grapheme rules is needed.

## 6. Testing surrogate pairs and invalid UTF-16 strings

A valid supplementary code point in UTF-16 is represented by a high surrogate followed by a low surrogate. A Java `String` can still contain lone unpaired surrogates, such as when data is constructed manually or originates from an invalid source.

`codePoints()` does not automatically validate UTF-16 strings. When encountering an unpaired surrogate, the stream emits that code unit's numeric value. Therefore, if the application requires well-formed Unicode data, validate it or use a strict encoder before sending data outward.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class UnpairedSurrogateTest {
    @Test
    void unpairedHighSurrogateIsNotSilentlyTreatedAsSupplementaryCharacter() {
        String malformed = "\uD800";

        assertEquals(1, malformed.length());
        assertEquals(1, malformed.codePointCount(0, malformed.length()));
        assertEquals(0xD800, malformed.codePointAt(0));
        assertTrue(Character.isSurrogate(malformed.charAt(0)));
    }
}
```

`Character.isValidCodePoint()` only checks whether a value lies in the numeric code point range from `U+0000` to `U+10FFFF`. It does not verify that a UTF-16 string has valid surrogate pairs, nor does it check that a string conforms to application data rules. For a string, check the surrogate structure or attempt encoding with an error-reporting encoder.

## 7. Testing UTF-8 round-trip

When exchanging data between systems, UTF-8 is a common charset. A round-trip test should verify that Unicode data after encoding and decoding equals the original string:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class Utf8RoundTripTest {
    @Test
    void supplementaryAndVietnameseTextSurviveUtf8RoundTrip() {
        String emoji = new String(Character.toChars(0x1F600));
        String original = "Tiếng Việt và emoji " + emoji;

        byte[] encoded = original.getBytes(StandardCharsets.UTF_8);
        String decoded = StandardCharsets.UTF_8
                .decode(ByteBuffer.wrap(encoded))
                .toString();

        assertEquals(original, decoded);
    }
}
```

Always specify the charset explicitly such as `StandardCharsets.UTF_8`; do not rely on the default charset of the machine running tests. Round-trip tests with valid data confirm that both accented Vietnamese text and supplementary code points are preserved.

### Reporting errors on invalid UTF-8 data

Convenience string/byte conversion APIs often replace malformed data with a replacement character instead of failing. If the protocol requires rejecting invalid data, configure `CharsetDecoder` or `CharsetEncoder` with `CodingErrorAction.REPORT`.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class StrictUtf8Test {
    @Test
    void decoderReportsMalformedUtf8Bytes() {
        byte[] malformedUtf8 = { (byte) 0xC3, 0x28 };

        var decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        assertThrows(CharacterCodingException.class,
                () -> decoder.decode(ByteBuffer.wrap(malformedUtf8)));
    }

    @Test
    void encoderReportsUnpairedSurrogate() {
        String malformedUtf16 = "\uD800";

        var encoder = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        assertThrows(CharacterCodingException.class,
                () -> encoder.encode(CharBuffer.wrap(malformedUtf16)));
    }
}
```

The first test uses an invalid UTF-8 byte sequence. The second test uses a high surrogate without a corresponding low surrogate. With `REPORT` mode, the decoder/encoder throws `CharacterCodingException` instead of silently substituting data. In production, decide explicitly whether to reject, log, sanitize, or replace data according to the communication contract; do not let default behavior dictate unintended data policies.

## 8. Comprehensive test suite for key Unicode cases

A string test suite should cover at least the following data categories:

| Input data | What to check | API or technique |
|---|---|---|
| `""` | Empty, zero code units/code points | `isEmpty()`, `length()`, `codePointCount()` |
| Only tab, newline, or em space | Blank under Java whitespace rules | `isBlank()`, `strip()` |
| Non-breaking space | Difference between whitespace and space separator | `isWhitespace()`, `isSpaceChar()` |
| Supplementary code point | Two UTF-16 code units but one code point | `toChars()`, `codePointAt()`, `codePointCount()` |
| String with combining marks | Representation differences yet canonical equivalence | `Normalizer.normalize()` |
| Emoji with ZWJ | One grapheme may consist of multiple code points | Grapheme segmentation per UAX #29 |
| Unpaired surrogate | Detecting malformed UTF-16 | `Character.isSurrogate()`, strict encoder |
| Invalid UTF-8 byte sequence | Rejecting malformed data | `CharsetDecoder` with `REPORT` |
| Vietnamese text and supplementary code points | Data preserved across encode/decode | `StandardCharsets.UTF_8` |

When writing tests, construct data using Unicode escapes or `Character.toChars()` when you want exact control over code points. You can use literal display characters in UTF-8 fixtures, provided source file encoding and build pipelines are consistent.

## 9. Organizing tests with JUnit Jupiter

The examples above use `org.junit.jupiter.api.Test` and JUnit Jupiter assertions. In a project, place tests in the test source set, typically `src/test/java`, and use the JUnit Jupiter configuration managed by the project's build.

Several principles help make Unicode tests reliable:

1. **Check numeric values:** for supplementary code points, assert `int` values such as `0x1F600`, not merely displayed strings.
2. **Check both units:** assert both `length()` and `codePointCount()` when testing surrogate pairs.
3. **Separate empty, blank, and null:** these are three distinct states in a data contract.
4. **Use intentional fixtures:** create composed/decomposed strings, non-breaking spaces, and malformed surrogates with explicit escapes.
5. **Specify charsets:** use `StandardCharsets.UTF_8` in every byte/string test.
6. **Test malformed error handling:** configure encoders/decoders with `REPORT` if the application must reject malformed data.
7. **Do not equate code points with displayed characters:** if the product limits user-perceived characters, add grapheme cluster tests.

## 10. Common testing mistakes

| Mistake | Why it is insufficient | Proper way to test |
|---|---|---|
| Using `length()` to count Unicode characters | Supplementary code points take two UTF-16 code units | Use `codePointCount()` if counting code points |
| Iterating a string with `charAt()` and treating each `char` as a character | Can split a surrogate pair | Use `codePoints()` or `offsetByCodePoints()` |
| Treating `isEmpty()` and `isBlank()` as equivalent | Whitespace-only strings are not empty yet can be blank | Test both conditions separately |
| Assuming all spaces are removed by `strip()` | `strip()` relies on `Character.isWhitespace()` | Test characters like non-breaking space separately as required |
| Comparing Unicode strings directly without considering normalization | Canonically equivalent strings can have different code point sequences | Normalize consistently when required by the data contract |
| Assuming `codePoints()` validates UTF-16 | Unpaired surrogates are still returned as code unit values | Check surrogates or use a strict encoder |
| Relying on the default charset in tests | Results can vary across environments | Specify `StandardCharsets.UTF_8` |
| Testing UTF-8 round-trip only with ASCII | Fails to cover Vietnamese text, combining marks, or supplementary code points | Add diverse Unicode fixtures |

## Conclusion

Unicode testing in Java 21 requires distinguishing UTF-16 code units, code points, and grapheme clusters. For supplementary code points, verify `length()`, `codePointCount()`, and values from `codePointAt()` or `codePoints()`. Separately test empty strings, blank strings, `null`, Unicode whitespace, normalization, and invalid surrogates. When exchanging data, specify UTF-8 explicitly and use encoders/decoders with `CodingErrorAction.REPORT` if malformed data must be rejected. These checks help ensure Unicode strings are handled consistently from input through business logic to storage or network transmission.
