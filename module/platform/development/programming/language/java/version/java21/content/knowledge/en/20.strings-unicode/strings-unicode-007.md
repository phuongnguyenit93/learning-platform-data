# Unicode 15.0 in Java 21 and the Limitations of char-Based Processing

Java 21 uses Unicode 15.0 character data in the `Character` API. However, `char` in Java is a 16-bit UTF-16 code unit, which is not always a complete Unicode character. Characters outside the Basic Multilingual Plane (BMP), such as many emojis and supplementary scripts, are represented by **two `char`s** called a surrogate pair.

Therefore, operations such as `length()`, `charAt()`, and loops incrementing indices by one unit at a time may not match the number of Unicode characters a user sees. When you need to process by code point, use APIs accepting `int` such as `codePointAt`, `codePoints`, `codePointCount`, and `offsetByCodePoints`. If you need to handle displayed characters, you must also account for grapheme clusters, normalization, and locale rules.

## 1. Unicode 15.0 in Java 21

Unicode is a standard that assigns codes and properties to characters across writing systems, combining marks, symbols, emojis, and control characters. Each code value is called a **code point**, commonly written as `U+XXXX`.

Java 21 is based on Unicode 15.0 for the character properties provided by `Character`, such as classifying letters, digits, combining marks, and character-level case conversion. This means a new code point added in Unicode 15.0 can be recognized according to its corresponding properties in JDK 21.

Do not misunderstand Unicode 15.0 as meaning "Java can only store characters up to version 15." `String` stores UTF-16 code units; the Unicode character data and properties used by APIs are a separate matter. Also distinguish the Unicode version from a charset such as UTF-8: Unicode defines the character set and properties, whereas UTF-8/UTF-16 defines how code points are encoded into bytes or code units.

Example checking several properties:

```java
public class UnicodeVersionDemo {
    public static void main(String[] args) {
        int latinA = 'A';
        int rocket = 0x1F680;

        System.out.println(Character.isLetter(latinA));
        System.out.println(Character.isLetter(rocket));
        System.out.println(Character.isValidCodePoint(rocket));
        System.out.println(Character.toString(rocket));
    }
}
```

`Character` has overloads taking `int` to handle code points. For supplementary characters, prefer the `int` overloads; overloads taking only `char` cannot represent a code point outside the BMP.

## 2. Distinguishing char, code unit, code point, and grapheme cluster

These concepts address different layers of text:

- **`char` / UTF-16 code unit:** a 16-bit primitive type in Java. One `char` can represent a BMP code point outside the surrogate range, or one half of a surrogate pair.
- **Code point:** a Unicode value from `U+0000` to `U+10FFFF`, excluding the surrogate range which is not a valid scalar value for encoding Unicode text.
- **Surrogate pair:** two UTF-16 code units, one high surrogate and one low surrogate, together encoding a supplementary code point.
- **Grapheme cluster:** a sequence of code points treated as a single displayed character unit according to text segmentation rules. A cluster can consist of multiple code points, such as a base letter and combining mark or an emoji joined by ZWJ.

Examples of differing counts:

| Content | Number of code points | Number of UTF-16 code units (`String.length()`) | Notes |
|---|---:|---:|---|
| `A` | 1 | 1 | BMP character |
| `🚀` | 1 | 2 | Supplementary code point |
| `e` + combining acute accent (`e\u0301`) | 2 | 2 | Typically rendered as one grapheme cluster |
| Family emoji with ZWJ | Multiple | Multiple | Can render as one grapheme cluster |

No single count suits every purpose. A database column length limit may be measured in bytes or code units; a UI limit may be measured in grapheme clusters; Unicode classification algorithms typically operate on code points. Determine the unit to measure before choosing an API.

## 3. Why processing char by char can fail

`String.length()` returns the number of UTF-16 code units, while `charAt(index)` returns a single code unit. In a string containing an emoji, two consecutive indices can be the two halves of the same code point.

```java
String text = "A🚀B";

System.out.println(text.length()); // 4 code units
System.out.println(text.charAt(1)); // high surrogate, not the complete rocket
System.out.println(text.charAt(2)); // low surrogate
```

A loop like the following does not handle every code point properly:

```java
for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    System.out.println(Character.isLetter(ch));
}
```

For `🚀`, the loop sees two separate surrogates. Methods taking `char` cannot recognize that they form a supplementary code point. If Unicode classification is needed, iterate by code point:

```java
text.codePoints().forEach(codePoint -> {
    System.out.printf("U+%04X%n", codePoint);
    System.out.println(Character.isLetter(codePoint));
});
```

The code points of the string `A🚀B` are `U+0041`, `U+1F680`, and `U+0042`, respectively.

## 4. Iterating over a String by code point

### Using codePoints()

`String.codePoints()` returns an `IntStream` containing code points decoded from UTF-16. This is a concise option when you need to filter, count, or transform by code point:

```java
String text = "A🚀B";

long count = text.codePoints().count();
System.out.println(count); // 3

text.codePoints()
        .filter(Character::isLetter)
        .map(Character::toUpperCase)
        .forEach(cp -> System.out.print(Character.toString(cp)));
```

`codePoints()` streams in string order. A valid surrogate pair is emitted as a single code point; an unpaired surrogate that does not form a pair is still emitted as its corresponding code unit value. If the input can contain invalid UTF-16, decide explicitly how to validate or reject it.

### Using codePointAt() and offsetByCodePoints()

When you need to iterate using a loop or operate at a specific index, use `codePointAt` and `Character.charCount` to advance the index by the proper number of code units:

```java
String text = "A🚀B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);
    System.out.printf("U+%04X%n", codePoint);
    index += Character.charCount(codePoint);
}
```

`Character.charCount(codePoint)` returns `1` for BMP code points and `2` for supplementary code points. This approach avoids splitting a valid surrogate pair.

If you need to compute the code unit position corresponding to a given number of code points from the start:

```java
String text = "A🚀B";

int indexAfterTwoCodePoints = text.offsetByCodePoints(0, 2);
System.out.println(indexAfterTwoCodePoints); // 3 UTF-16 code units
System.out.println(text.charAt(indexAfterTwoCodePoints)); // B
```

`offsetByCodePoints` returns a UTF-16 index, not a code point index. This is useful when another API requires a `String` index, while remembering that the two indexing systems differ.

## 5. Counting code points and creating strings from code points

`codePointCount(beginIndex, endIndex)` counts the number of code points in the specified UTF-16 range:

```java
String text = "A🚀B";

int codePoints = text.codePointCount(0, text.length());
System.out.println(codePoints); // 3
```

To build a string from a code point, use `Character.toChars` or `StringBuilder.appendCodePoint`:

```java
int rocket = 0x1F680;

String rocketText = new String(Character.toChars(rocket));
System.out.println(rocketText); // 🚀

StringBuilder builder = new StringBuilder();
builder.appendCodePoint('A');
builder.appendCodePoint(rocket);
builder.appendCodePoint('B');

System.out.println(builder); // A🚀B
```

Before accepting an untrusted `int` value as a code point, you can check it with `Character.isValidCodePoint`. Note that the surrogate range `U+D800`–`U+DFFF` falls within the numeric range accepted by `isValidCodePoint`, but it is not a valid Unicode scalar value. If scalar values must be guaranteed, reject surrogate values:

```java
static boolean isUnicodeScalarValue(int codePoint) {
    return Character.isValidCodePoint(codePoint)
            && (codePoint < Character.MIN_SURROGATE
                || codePoint > Character.MAX_SURROGATE);
}
```

## 6. Surrogate pairs and UTF-16

UTF-16 uses one code unit for BMP code points outside the surrogate range, and two code units for supplementary code points. The two surrogate ranges are divided as follows:

- High surrogate: `U+D800` to `U+DBFF`.
- Low surrogate: `U+DC00` to `U+DFFF`.

A valid pair consists of a high surrogate followed by a low surrogate. Java provides APIs to check and combine them:

```java
char high = '\uD83D';
char low = '\uDE80';

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true

int codePoint = Character.toCodePoint(high, low);
System.out.printf("U+%04X%n", codePoint); // U+1F680
```

Do not combine two `char`s via addition or calculate surrogates manually without a specific reason. `Character.toCodePoint`, `Character.toChars`, `codePointAt`, and `appendCodePoint` already provide the standard conversions.

A Java `String` can contain unpaired surrogates because UTF-16 code units can be constructed directly from `char` values or come from invalid data sources. Code point APIs do not automatically turn arbitrary strings into valid Unicode data; if inputs are required to be Unicode scalar values, validate surrogate pairs before storing or transmitting them.

## 7. Using Character APIs that take int instead of char

Many `Character` methods have an overload taking `char` and an overload taking `int`. When handling full Unicode, choose the `int` overload:

```java
String text = "A中🚀";

text.codePoints().forEach(cp -> {
    boolean letter = Character.isLetter(cp);
    boolean digit = Character.isDigit(cp);
    int type = Character.getType(cp);

    System.out.printf("U+%04X letter=%s digit=%s type=%d%n",
            cp, letter, digit, type);
});
```

Some useful methods:

| API | Purpose |
|---|---|
| `Character.isLetter(int)` | Checks whether the code point belongs to the letter category |
| `Character.isDigit(int)` | Checks for a digit according to Unicode properties |
| `Character.isWhitespace(int)` | Checks whether the character is classified as whitespace by Java's definition |
| `Character.getType(int)` | Gets the general category of the code point |
| `Character.toUpperCase(int)` / `toLowerCase(int)` | Single-code-point case conversion |
| `Character.isValidCodePoint(int)` | Checks whether the value is within the Unicode code point range |
| `Character.charCount(int)` | Number of UTF-16 code units needed to represent the code point |

Do not use `Character.isWhitespace` as a check for every whitespace-looking character across all languages. Unicode has many separators and format characters with distinct semantics; choose the property matching the input requirements.

## 8. Code points and display characters (grapheme clusters)

Even when iterating code points accurately, a program is not necessarily operating on the characters a user sees. An accented letter can consist of a base letter and a combining mark. An emoji can consist of multiple code points joined by ZWJ or accompanied by variation selectors and modifiers.

Example:

```java
String composed = "é";       // U+00E9
String decomposed = "e\u0301"; // U+0065 + U+0301

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.length());           // 1
System.out.println(decomposed.length());         // 2
System.out.println(composed.codePointCount(0, composed.length()));   // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
```

Two strings can look identical yet have different encodings. Both cases are typically perceived by users as a single grapheme cluster.

Java provides `BreakIterator.getCharacterInstance(...)` to find character boundaries according to a locale:

```java
import java.text.BreakIterator;
import java.util.Locale;

String text = "e\u0301🚀";
BreakIterator iterator = BreakIterator.getCharacterInstance(Locale.ROOT);
iterator.setText(text);

int start = iterator.first();
for (int end = iterator.next(); end != BreakIterator.DONE;
     start = end, end = iterator.next()) {
    System.out.println(text.substring(start, end));
}
```

`BreakIterator` returns boundaries according to the JDK's segmentation data and rules. If an application requires strict compliance with the latest Unicode Extended Grapheme Cluster rules (UAX #29), especially for complex emoji sequences, verify the behavior on the target JDK or use a dedicated Unicode library such as ICU4J. Do not assume one code point equals one grapheme cluster.

## 9. Unicode normalization before comparison

Two strings can look identical yet have different code point sequences. Unicode normalization provides standard forms to represent strings that are equivalent under normalization rules:

- **NFC:** canonical decomposition followed by canonical composition where possible; typically produces composed forms.
- **NFD:** canonical decomposition; decomposes composed characters into base characters and combining marks where applicable.
- **NFKC/NFKD:** in addition to canonical equivalence, applies compatibility mappings; may discard formatting or semantic distinctions that should be preserved.

Example using `Normalizer`:

```java
import java.text.Normalizer;

String composed = "é";
String decomposed = "e\u0301";

String normalizedA = Normalizer.normalize(composed, Normalizer.Form.NFC);
String normalizedB = Normalizer.normalize(decomposed, Normalizer.Form.NFC);

System.out.println(normalizedA.equals(normalizedB)); // true
```

If business logic requires comparing strings under canonical equivalence, normalize both to the same form before comparing. Do not apply NFKC/NFKD indiscriminately to display content, passwords, or identifiers without a clearly defined policy, as compatibility normalization can merge characters that were meant to remain distinct.

Normalization is not a byte encoding conversion. It transforms code point sequences according to Unicode rules; encoding to UTF-8 is a separate step.

## 10. Case conversion and locale

Case conversion can be language-dependent. For example, the letter `I` has different rules in Turkish and certain other locales. Do not use the server's default locale to normalize protocol keys or identifiers that must be language-independent.

For strings used in protocols or locale-neutral conversions, specify `Locale.ROOT`:

```java
import java.util.Locale;

String headerName = "content-type";
String normalized = headerName.toUpperCase(Locale.ROOT);
System.out.println(normalized); // CONTENT-TYPE
```

For user-facing text, pass the locale matching the UI language:

```java
String text = "istanbul";
String turkishUpper = text.toUpperCase(Locale.forLanguageTag("tr"));
System.out.println(turkishUpper);
```

`Character.toUpperCase(int)` converts only a single code point and cannot represent one-to-many code point mappings. `String.toUpperCase(Locale)` and `toLowerCase(Locale)` operate at the string level and can change string length. For language-sensitive case-insensitive comparisons, define the locale and Unicode rules explicitly; `equalsIgnoreCase` is not a complete implementation of all linguistic collation rules or Unicode full case folding.

## 11. Comparing and sorting strings by language

`String.compareTo()` compares by the lexicographical order of UTF-16 code units, not the natural sorting rules of every language. When sorting people's names or display text, use `Collator` with the appropriate locale:

```java
import java.text.Collator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

List<String> names = new ArrayList<>(List.of("An", "Ánh", "Bình", "Chi"));
Collator collator = Collator.getInstance(Locale.forLanguageTag("vi"));
names.sort(collator);

System.out.println(names);
```

Sorting results depend on locale data and the JDK/library version. Do not use `compareTo()` ordering in place of language-specific collation when the product requires user-appropriate alphabetical ordering.

## 12. Charsets and input data

`String` stores content as UTF-16, whereas data from files, networks, or databases usually travels through byte streams. When converting bytes to text, specify the charset explicitly:

```java
import java.nio.charset.StandardCharsets;

byte[] bytes = "Xin chào 🚀".getBytes(StandardCharsets.UTF_8);
String text = new String(bytes, StandardCharsets.UTF_8);

System.out.println(text);
```

JDK 18 and later use UTF-8 as the default charset in most standard environments under JEP 400, yet specifying the charset at file/network boundaries keeps data contracts explicit and independent of environment configuration.

If malformed UTF-8 data must be rejected instead of replaced with a replacement character, use a decoder with `CodingErrorAction.REPORT`:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes) throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

For untrusted data, choose an explicit policy: replace invalid data, reject it, or log it for handling. Never assume every `String` was constructed from a valid UTF-8 byte sequence; Java code can construct strings containing lone surrogates.

## 13. Common mistakes and how to fix them

| Mistake | Cause | Solution |
|---|---|---|
| `length()` is larger than the number of displayed characters | `length()` counts UTF-16 code units | Use `codePointCount` when counting code points; use grapheme segmentation when counting displayed characters |
| `charAt()` returns strange characters when reading an emoji | Only retrieves half of a surrogate pair | Use `codePointAt` or `codePoints()` |
| `Character.isLetter(char)` fails to recognize supplementary characters | The `char` overload cannot hold that code point | Use `Character.isLetter(int)` on the code point |
| Two identical-looking strings return `false` for `equals()` | The two strings may use different canonical representations | Normalize to NFC/NFD according to the data policy before comparing |
| Case conversion differs across servers | Relying on an unfixed default locale | Specify `Locale.ROOT` or the business locale |
| Name sorting does not match language order | `String.compareTo()` is not linguistic collation | Use `Collator` with the appropriate locale |
| Splitting emojis or accented letters incorrectly | Splitting by `char` or code point when grapheme clusters are needed | Use a character boundary iterator or a dedicated Unicode library |
| Bytes read in become replacement characters | Wrong charset or malformed data | Specify UTF-8/the correct charset and choose an explicit decoder policy |

## 14. Checklist for handling Unicode in Java 21

- Remember that `Character` property data in Java 21 is based on Unicode 15.0.
- Do not equate `char`, UTF-16 code unit, code point, and grapheme cluster.
- Use `codePoints()` or `codePointAt()` when processing full Unicode.
- Use `Character` overloads taking `int` for code-point-level operations.
- Use `offsetByCodePoints()` when converting a number of code points into a UTF-16 index.
- Validate surrogate pairs if inputs must be valid Unicode scalar values.
- Use `BreakIterator` or an appropriate Unicode library when segmenting displayed characters.
- Normalize with NFC/NFD when business rules require canonical equivalence; be cautious with NFKC/NFKD.
- Specify locales for case conversions and collation.
- Specify charsets explicitly when reading/writing bytes; use a strict decoder when rejecting malformed data.
- Measure lengths in the exact unit required by business rules: bytes, UTF-16 code units, code points, or grapheme clusters.

Java 21 supports Unicode 15.0 in character properties, yet `char` remains a single UTF-16 code unit. To process international text accurately, choose the right representation layer: code units for UTF-16 operations, code points for Unicode properties, grapheme clusters for display units, and normalization/locale for language-aware comparison or presentation.
