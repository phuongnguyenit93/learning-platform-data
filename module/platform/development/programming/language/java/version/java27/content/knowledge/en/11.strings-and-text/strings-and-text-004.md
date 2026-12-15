# Unicode, Code Points, and the Limits of char

> **Context:** Java 27, chapter **Strings and Text Data**. This lesson explains the layers of text representation, how to work with Unicode code points, the limits of `char`, and currently supported APIs. Examples use official Java features without preview syntax or deprecated text-processing techniques.

## 1. Goals and Real-World Problems

A Java application may process Vietnamese, Chinese characters, mathematical symbols, emojis, usernames, and data arriving from files or HTTP. Assuming "one `char` is one character" or "`String.length()` is the number of visible letters" can cause a program to:

- Split an emoji in half into two unpaired surrogates.
- Enforce name limits in the wrong unit and reject valid input.
- Miscount the length of text containing combining marks or multi-part emojis.
- Compare two strings that look identical yet have different Unicode representations.
- Silently mis-encode or substitute data when converting between `String` and `byte[]`.
- Use an API accepting `char` to classify a code point outside the Basic Multilingual Plane.

After this lesson, you should be able to answer four questions: whether a value is a **byte**, **UTF-16 code unit**, **Unicode code point**, or **grapheme cluster**; which unit an API counts or indexes by; when `int` is needed instead of `char`; and where normalization, segmentation, or validation belongs.

## 2. Four Layers to Distinguish

Unicode assigns **code points** to characters, symbols, and control values. Encodings such as UTF-8 or UTF-16 turn that data into storage units. Representing what a user sees on screen involves additional clustering rules.

| Concept | Unit | Example with 😀 (U+1F600) | Java API / operation |
| --- | --- | --- | --- |
| Byte | 8 bits | UTF-8 uses four bytes `F0 9F 98 80` | `getBytes(StandardCharsets.UTF_8)` |
| UTF-16 code unit | 16 bits | Two code units `D83D DE00` | `char`, `charAt`, `length` |
| Unicode code point | Integer in the Unicode range | One value `U+1F600` | `codePointAt`, `codePoints`, `Character` APIs taking `int` |
| Grapheme cluster | Text cluster by visible character boundary | 😀 is one cluster | `BreakIterator.getCharacterInstance`, regex `\\X` |

Never equate the three counts: **UTF-16 code units**, **code points**, and **grapheme clusters**. One code point is not necessarily one glyph on screen; one glyph may be represented by multiple code points, and rendering also depends on the font, shaping engine, and context.

The Java Language Specification defines text strings in terms of UTF-16 code units. That establishes the contract of `String`/`char` and **does not** require the JVM to use a specific `char[]` array as its internal storage structure.

## 3. Unicode Code Points, BMP, and Supplementary Planes

Unicode code points fall in the range `U+0000` to `U+10FFFF`. The notation `U+XXXX` denotes the hexadecimal value of a code point.

- **Basic Multilingual Plane (BMP)**: `U+0000` through `U+FFFF`, also called plane 0.
- **Supplementary planes**: `U+10000` through `U+10FFFF`, used for many emojis, historical scripts, symbols, and other writing systems.
- **Surrogate range**: `U+D800` through `U+DFFF`, reserved for pairing in UTF-16; these are **not standalone Unicode scalar values**.

Examples:

| Content | Code point | BMP? | UTF-16 code units |
| --- | --- | --- | --- |
| `A` | U+0041 | Yes | 1 |
| `á` (precomposed form) | U+00E1 | Yes | 1 |
| `漢` | U+6F22 | Yes | 1 |
| `😀` | U+1F600 | No | 2 |
| `𝄞` (G clef) | U+1D11E | No | 2 |

A code point can be **valid in numeric range** yet **unassigned in Unicode**. `Character.isValidCodePoint` only checks the range `0..0x10FFFF`; it does not prove that the code point is defined or is a scalar value. `Character.isDefined` checks the assigned property against the JDK's Unicode data.

In Java SE 27's `java.lang.Character` documentation, character data is based on **Unicode 17.0**. Properties such as letter, digit, and character category can change when the JDK updates its Unicode version; avoid hard-coding Unicode code lists based on an outdated reference.

## 4. What Is the Primitive `char` Type?

`char` in Java is a **16-bit unsigned** integer type with a value range from `0` to `65_535` (hex: `0x0000` to `0xFFFF`). It represents **one UTF-16 code unit**, not necessarily a complete code point, and certainly not a grapheme cluster.

~~~java
char latin = 'A';
char vietnamese = 'á';
char ideograph = '漢';

System.out.println((int) latin);       // 65
System.out.println((int) vietnamese);  // 225
System.out.println((int) ideograph);   // 28450
~~~

The examples above belong to the BMP, so each value fits in one code unit. By contrast:

~~~java
String smile = "😀";
// char invalid = '😀'; // Invalid: a char literal cannot hold a supplementary code point
int smileCodePoint = 0x1F600;
~~~

The code point of 😀 exceeds `0xFFFF` and therefore **cannot fit in a `char`**. Use `int` when representing an arbitrary code point:

~~~java
int cp = 0x1F600;
System.out.println(Character.isValidCodePoint(cp)); // true
System.out.println(Character.isSupplementaryCodePoint(cp)); // true
System.out.println(new String(Character.toChars(cp))); // 😀
~~~

### 4.1. Why Not Use `char` for Every Classification Operation?

`Character` provides overloaded methods taking `char` and `int`. When supplementary characters must be supported, use the overload **taking `int`**:

~~~java
int cp = 0x10400; // DESERET CAPITAL LETTER LONG I

System.out.println(Character.isLetter(cp)); // true
System.out.println(Character.charCount(cp)); // 2
~~~

Passing just one half of a surrogate pair into the `Character.isLetter(char)` overload yields a result that does not reflect the properties of the original code point.

### 4.2. `char` Is Neither a Byte Nor a Count of Displayed Letters

In Java, `char` can participate in arithmetic operations and is widened to `int`:

~~~java
char c = 'A';
int next = c + 1;
System.out.println(next); // 66
~~~

This arithmetic **does not** mean "the next letter of the alphabet" in every language. For instance, code point order does not represent dictionary order, and adding 1 can produce an unassigned value.

## 5. UTF-16 and Surrogate Pairs

UTF-16 encodes BMP code points (excluding surrogates) using one 16-bit code unit; supplementary code points require two code units:

1. **High surrogate** from `U+D800` to `U+DBFF`.
2. **Low surrogate** from `U+DC00` to `U+DFFF`.

For example, 😀 (`U+1F600`) is encoded using high surrogate `U+D83D` and low surrogate `U+DE00`.

You can inspect this directly:

~~~java
String emoji = "😀";

System.out.println(emoji.length()); // 2: UTF-16 code units
System.out.printf("%04X%n", (int) emoji.charAt(0)); // D83D
System.out.printf("%04X%n", (int) emoji.charAt(1)); // DE00

System.out.println(Character.isHighSurrogate(emoji.charAt(0))); // true
System.out.println(Character.isLowSurrogate(emoji.charAt(1)));  // true
System.out.println(Character.isSurrogatePair(
        emoji.charAt(0), emoji.charAt(1))); // true

System.out.printf("U+%X%n",
        Character.toCodePoint(emoji.charAt(0), emoji.charAt(1))); // U+1F600
~~~

`Character.toCodePoint(high, low)` **does not automatically validate** that the two arguments form a valid surrogate pair; if receiving untrusted data, check with `Character.isSurrogatePair` first.

### 5.1. Converting Between Code Points and UTF-16

Useful APIs:

| API | Effect | Notes |
| --- | --- | --- |
| `Character.toChars(int)` | Creates a `char[]` array representing the code point | Array of length 1 or 2; validates range |
| `Character.toCodePoint(char, char)` | Combines high + low surrogate into a code point | Does not validate the pair |
| `Character.charCount(int)` | Returns 1 or 2 code units | Does not validate input |
| `Character.isHighSurrogate(char)` | Checks for a high surrogate | Useful when validating strings |
| `Character.isLowSurrogate(char)` | Checks for a low surrogate | Useful when validating strings |
| `Character.isSupplementaryCodePoint(int)` | Outside BMP and within supported range? | Returns `true` for `U+10000..U+10FFFF` |
| `StringBuilder.appendCodePoint(int)` | Appends one code point to the builder | Not the same as appending a primitive `char` |

~~~java
int codePoint = 0x1F600;
String text = new String(Character.toChars(codePoint));

StringBuilder builder = new StringBuilder();
builder.append("Java ");
builder.appendCodePoint(codePoint);

System.out.println(text);               // 😀
System.out.println(builder.toString()); // Java 😀
~~~

**Range note:** `Character.isValidCodePoint(0xD800)` returns `true` because the value lies within the numeric code point range, yet `U+D800` is a surrogate, **not a Unicode scalar value**. If a system requires a valid scalar value:

~~~java
static boolean isUnicodeScalar(int cp) {
    return Character.isValidCodePoint(cp)
            && (cp < 0xD800 || cp > 0xDFFF);
}
~~~

## 6. String.length(), charAt(), and codePointCount()

On `String`, indexes in traditional APIs are **UTF-16 code unit indexes**. Consider a string containing an ordinary letter, an emoji, and a combining mark:

~~~java
String text = "A😀e\u0301"; // A, grinning face, e + COMBINING ACUTE ACCENT

System.out.println(text.length()); // 5 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 4 code points
~~~

Explanation:

- `A` is one code unit and one code point.
- `😀` is **two** code units but **one** code point.
- `e` and the combining acute accent `U+0301` are **two** code units and **two** code points.
- A reader typically perceives **three clusters**: `A`, `😀`, and `é`.

| Call | Result | Unit |
| --- | --- | --- |
| `text.length()` | 5 | UTF-16 code unit |
| `text.codePointCount(0, text.length())` | 4 | Code point |
| Grapheme segmentation via `BreakIterator` | 3 | Grapheme cluster |
| `text.getBytes(UTF_8).length` | 8 | UTF-8 byte |

The UTF-8 size is 8 bytes because `A` = 1 byte, `😀` = 4 bytes, `e` = 1 byte, and `U+0301` = 2 bytes.

`String.length()` **does not** return the number of code points, bytes, or grapheme clusters. You cannot predict UTF-8 byte count using `length() * 2` or any fixed multiplier.

### 6.1. charAt Can Return Half an Emoji

~~~java
String text = "A😀Z";

System.out.printf("%04X%n", (int) text.charAt(1)); // D83D
System.out.println(text.codePointAt(1) == 0x1F600); // true
~~~

`charAt(1)` returns the high surrogate. `codePointAt(1)` recognizes the two consecutive code units and returns one code point.

**Important:** the `index` parameter of `codePointAt(index)` is still a **UTF-16 index**, not a "code point ordinal." Calling `codePointAt(2)` in the example above starts at the low surrogate and returns the isolated low surrogate value without stepping back to the preceding high surrogate.

### 6.2. codePointCount Does Not Validate Complete Unicode Scalars

`codePointCount(beginIndex, endIndex)` counts a valid surrogate pair as one code point, yet an **unpaired surrogate** is also counted as a separate code point per the API contract. Thus, the returned count is not proof that the input is completely valid Unicode text.

## 7. Safely Iterating Strings by Code Point

When you need to classify letters, digits, or symbols according to Unicode, there are two common approaches.

### 7.1. Loop with codePointAt and charCount

~~~java
String text = "A😀漢";

for (int offset = 0; offset < text.length();) {
    int cp = text.codePointAt(offset);
    System.out.printf("UTF-16 index=%d, code point=U+%X%n", offset, cp);
    offset += Character.charCount(cp);
}
~~~

Corresponding output:

~~~text
UTF-16 index=0, code point=U+41
UTF-16 index=1, code point=U+1F600
UTF-16 index=3, code point=U+6F22
~~~

`Character.charCount(cp)` returns 2 for a supplementary code point so the index advances past the entire surrogate pair. The code iterates by code point rather than by individual `char`. If an unpaired surrogate is present, the loop still yields that surrogate value as a unit; **input validation** is a separate responsibility.

### 7.2. The codePoints() Stream

~~~java
String text = "A😀漢";

text.codePoints()
        .forEach(cp -> System.out.printf("U+%X%n", cp));

long letters = text.codePoints()
        .filter(Character::isLetter)
        .count();
System.out.println(letters); // 2 (A, 漢)
~~~

`String.codePoints()` creates an `IntStream`. It combines surrogate pairs into one code point, while unpaired surrogates still pass through the stream as integers carrying the value of that code unit. Do not assume every element in the stream is an assigned Unicode scalar value.

When only the character at the current position is needed, `String.codePointBefore(index)` is also useful for backward traversal; its parameter is the index **after** the code point to retrieve, measured in code units.

## 8. Taking a Substring Without Splitting a Surrogate Pair

`substring(begin, end)` accepts code unit offsets. This can corrupt a string if it slices between the two code units of a supplementary character:

~~~java
String text = "😀Z";

String broken = text.substring(0, 1); // High surrogate only
String correct = text.substring(0, text.offsetByCodePoints(0, 1));

System.out.println(Character.isHighSurrogate(broken.charAt(0))); // true
System.out.println(correct); // 😀
~~~

Use `offsetByCodePoints` when the requirement is "take the first N code points":

~~~java
static String firstCodePoints(String text, int limit) {
    java.util.Objects.requireNonNull(text, "text");

    if (limit < 0) {
        throw new IllegalArgumentException("limit must be non-negative");
    }
    int count = text.codePointCount(0, text.length());
    int end = text.offsetByCodePoints(0, Math.min(limit, count));

    return text.substring(0, end);
}
~~~

This method avoids splitting a **valid** surrogate pair, yet it **can still** split a multi-code-point grapheme cluster, such as `e` with a combining mark or an emoji joined with a zero-width joiner. If the requirement is "N visible characters," you must use a grapheme segmentation algorithm, not just `codePointCount`.

### 8.1. Mapping Between Code Point Index and UTF-16 Index

Suppose we have `"A😀Z"`:

| Code point index | Unicode character | UTF-16 start index | Code unit length |
| ---: | --- | ---: | ---: |
| 0 | A | 0 | 1 |
| 1 | 😀 | 1 | 2 |
| 2 | Z | 3 | 1 |

To find the starting position of the `n`-th code point (0-based), use `text.offsetByCodePoints(0, n)` after verifying that `n` is within valid bounds. Do not pass `n` directly to `charAt` or `substring`.

## 9. Grapheme Clusters: User-Perceived Characters

An **extended grapheme cluster** is a group of code points segmented according to Unicode Standard Annex #29, closely matching what a user considers a single character when moving a cursor or deleting one character. It is not a single code point.

Examples:

- `e` + `U+0301` (combining acute accent) is two code points, yet typically one grapheme cluster.
- An emoji with a skin tone may consist of a base emoji and a modifier.
- Country flags such as 🇻🇳 typically use two regional indicator code points yet form one grapheme cluster.
- Family emoji sequences can contain multiple code points linked by `U+200D` (zero-width joiner).

Even a grapheme cluster does not guarantee **exactly one glyph** across all fonts and platforms. It is a text segmentation rule, not a pixel-width measurement.

### 9.1. Using BreakIterator for Character Boundaries

Java 27 includes `java.text.BreakIterator`. Its API documentation specifies that default character boundary segmentation follows **Unicode Extended Grapheme Clusters**:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

public class GraphemeDemo {
    public static void main(String[] args) {
        String text = "A😀e\u0301";
        BreakIterator boundary =
                BreakIterator.getCharacterInstance(Locale.ROOT);
        boundary.setText(text);

        int clusters = 0;
        for (int start = boundary.first(),
                 end = boundary.next();
             end != BreakIterator.DONE;
             start = end, end = boundary.next()) {

            System.out.println(text.substring(start, end));
            clusters++;
        }

        System.out.println("Clusters: " + clusters); // 3
    }
}
~~~

The boundaries returned by `BreakIterator` are still **UTF-16 offsets**, so they can be passed directly to `String.substring`. When building text-editing applications, also test complex emojis, combining symbols, and target languages; segmentation behavior can be affected by the Unicode data version.

### 9.2. Regex \X and Grapheme Boundaries

Java regex supports `\\X` to match one extended grapheme cluster. Inside a Java string literal, escape the backslash:

~~~java
import java.util.regex.Pattern;

String text = "A😀e\u0301";
long count = Pattern.compile("\\X")
        .matcher(text)
        .results()
        .count();

System.out.println(count); // 3
~~~

This is an option when already using regular expressions; for navigating text along cluster boundaries, `BreakIterator` usually expresses intent more clearly.

### 9.3. Truncating by Grapheme Cluster

~~~java
static String firstGraphemes(String text, int limit) {
    java.util.Objects.requireNonNull(text, "text");
    if (limit < 0) {
        throw new IllegalArgumentException("limit must be non-negative");
    }

    var boundary = java.text.BreakIterator
            .getCharacterInstance(java.util.Locale.ROOT);
    boundary.setText(text);
    int end = boundary.first();

    for (int i = 0; i < limit; i++) {
        int next = boundary.next();
        if (next == java.text.BreakIterator.DONE) {
            break;
        }
        end = next;
    }
    return text.substring(0, end);
}
~~~

With `limit = 0`, the result is the empty string; if the requested limit exceeds the actual cluster count, the result is the entire string. Choose the limit unit upfront in the API contract: code units, code points, grapheme clusters, or encoded byte count.

## 10. Unpaired Surrogates and Malformed Input

A Java `String` can contain a lone high or low surrogate. This is a valid sequence of code units as a `String` type, but not a sequence of complete **Unicode scalar values**.

~~~java
String malformed = "\uD83D"; // High surrogate only, missing low surrogate

System.out.println(malformed.length()); // 1
System.out.println(malformed.codePointCount(0, 1)); // 1
System.out.println(Character.isHighSurrogate(malformed.charAt(0))); // true
~~~

Code-point APIs such as `codePointAt` do not necessarily report an error when encountering an isolated surrogate. If data must be written as valid UTF-8, exchanged via JSON, persisted, or checked for security, establish clear rules for malformed input: **reject**, perform controlled **replacement**, or **log an error**; avoid silently fixing it without notice when integrity matters.

### 10.1. Validating All Surrogate Pairs

~~~java
static boolean hasUnpairedSurrogate(String text) {
    java.util.Objects.requireNonNull(text, "text");

    for (int i = 0; i < text.length(); i++) {
        char unit = text.charAt(i);

        if (Character.isHighSurrogate(unit)) {
            if (i + 1 == text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return true;
            }
            i++; // Skip the low surrogate of the valid pair
        } else if (Character.isLowSurrogate(unit)) {
            return true;
        }
    }
    return false;
}
~~~

Returns `true` if an unpaired surrogate is found. This check only verifies that the UTF-16 string is **structurally valid with respect to surrogates**; it does not check whether the text contains business-prohibited characters, unassigned code points, or visually confusable data.

## 11. Unicode Normalization: Two Visually Identical Strings Can Differ

Unicode can represent the same text using different sequences of code points. For example, the letter `é` can be represented in precomposed form `U+00E9` or as `e` + `U+0301`.

~~~java
String composed = "\u00E9";   // U+00E9
String decomposed = "e\u0301"; // U+0065 U+0301

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.length()); // 1
System.out.println(decomposed.length()); // 2
~~~

`String.equals` compares code unit sequence content; it **does not** automatically normalize Unicode.

Java provides `java.text.Normalizer`:

~~~java
import java.text.Normalizer;

String left = "\u00E9";
String right = "e\u0301";

String leftNfc = Normalizer.normalize(left, Normalizer.Form.NFC);
String rightNfc = Normalizer.normalize(right, Normalizer.Form.NFC);

System.out.println(leftNfc.equals(rightNfc)); // true
~~~

The four normalization forms serve different purposes:

| Form | Meaning | When to consider |
| --- | --- | --- |
| `NFC` | Canonical decomposition followed by composition | Storing and exchanging text with consistent representation |
| `NFD` | Canonical decomposition | Analyzing base letters and combining marks |
| `NFKC` | Compatibility decomposition followed by composition | Only when business specifications allow merging compatibility equivalents |
| `NFKD` | Compatibility decomposition | Processing needing compatibility breakdown; beware of losing representational distinctions |

Do not apply `NFKC`/`NFKD` indiscriminately to identifiers, passwords, serial numbers, legal text, or data that must remain intact because they can fold characters that carry meaningful distinctions. Normalization does not automatically solve all cases of case differences, character classification, collation, or Unicode confusables.

### 11.1. Unicode Normalization Is Not Linguistic Comparison

`equalsIgnoreCase` is not a complete solution for all Unicode case-folding rules. Some letter transformations involve multiple code points and depend on language. When sorting or matching user names in natural language, consider a locale-specific `Collator`:

~~~java
import java.text.Collator;
import java.util.Locale;

Collator collator = Collator.getInstance(
        Locale.forLanguageTag("vi-VN"));
int order = collator.compare("Anh", "Ánh");
~~~

Sensitivity to diacritics and letter case must be decided by the application. Do not use natural-language comparison as an identifier or security verification mechanism when a protocol requires exact byte/string matching.

## 12. UTF-8, UTF-16, and Byte Conversion

**Unicode** is a character code point standard; **UTF-8** and **UTF-16** are encodings for that data. In Java:

- `char` and `String` indexes view strings in terms of UTF-16 code units.
- `byte[]` is byte data; it carries no charset label of its own.
- `StandardCharsets.UTF_8` represents the charset widely used for saving files, HTTP communication, and data exchange.

UTF-8 uses 1 to 4 bytes for one Unicode scalar value. UTF-16 uses 1 or 2 code units, each 16 bits in that encoding form. They represent the same Unicode content using different physical byte sequences.

~~~java
import java.nio.charset.StandardCharsets;

String text = "A😀";
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);

System.out.println(text.length()); // 3 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 2
System.out.println(utf8.length); // 5 UTF-8 bytes

String decoded = new String(utf8, StandardCharsets.UTF_8);
System.out.println(decoded.equals(text)); // true
~~~

Byte length can also vary by charset, byte order mark, or framing format. When an API specifies a limit of 255 **bytes**, never check it with `String.length()` or `codePointCount`.

### 12.1. Writing and Reading Files with an Explicit Charset

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("notes.txt");

Files.writeString(path, "Hello 😀", StandardCharsets.UTF_8);
String restored = Files.readString(path, StandardCharsets.UTF_8);
~~~

UTF-8 has been the standard default charset for common APIs since JDK 18 under JEP 400, yet **specifying the charset explicitly** remains good practice when handling protocols, exchange files, and data with explicit encoding contracts. It avoids implicit assumptions at system boundaries and clarifies intent in code.

### 12.2. Detecting Malformed UTF-8 Bytes Instead of Silently Replacing

When reading bytes from untrusted sources, choose an explicit error policy. If you need to **reject** malformed UTF-8 data:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

byte[] input = {(byte) 0xC3, (byte) 0x28};

try {
    String decoded = StandardCharsets.UTF_8
            .newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(input))
            .toString();

    System.out.println(decoded);
} catch (CharacterCodingException ex) {
    System.out.println("Invalid UTF-8 input");
}
~~~

The three common policies in `CodingErrorAction` are `REPORT`, `REPLACE`, and `IGNORE`. For data requiring fidelity, `REPORT` is safer because it does not hide the original error. If malformed characters are to be replaced, document that behavior explicitly in the API contract. Distinguish **byte-encoding errors** from **unpaired surrogates already existing inside a String**.

## 13. Unicode Escapes in Java Source Code

Java supports Unicode escapes at the **source parsing** level, for example `\\u0041` corresponds to `A`. This is not a runtime API for encoding Unicode.

~~~java
char latinA = '\u0041';
String smile = "\uD83D\uDE00"; // Two UTF-16 code units -> 😀
~~~

Each `\\uXXXX` escape represents a single **16-bit code unit**. Supplementary characters require two code units or can be written directly inside string literals when the source file and compiler use a suitable encoding.

**Important pitfall:** Unicode escapes are processed by Java very early, **even before recognizing comments and string literals**. If source code contains the character sequence backslash-u-0-0-0-a as an eligible Unicode escape, the compiler turns it into an actual newline, which can break syntax even when it appears to sit inside a comment or string. To create a newline inside a Java string literal, use the regular escape `\\n`:

~~~java
String newline = "\n";
System.out.println("Line 1" + newline + "Line 2");
~~~

Do not assume that seeing letters rendered properly in your IDE is enough: when using direct Unicode literals in `.java` files, ensure the source encoding is configured consistently (e.g., build configuration or `javac -encoding UTF-8`).

## 14. Useful Unicode APIs in Java 27

| Need | API | Remember |
| --- | --- | --- |
| Read code unit at index | `String.charAt(int)` | May be only half a surrogate pair |
| Read code point at UTF-16 offset | `String.codePointAt(int)` | Input index is still a UTF-16 offset |
| Read code point before offset | `String.codePointBefore(int)` | Offset is the position after the character |
| Count code points in range | `String.codePointCount(int, int)` | Does not count graphemes |
| Convert N code points to UTF-16 offset | `String.offsetByCodePoints(int, int)` | Validate index bounds |
| Iterate code points | `String.codePoints()` | Returns an `IntStream` |
| Read code point properties | `Character.isLetter(int)`, `isDigit(int)`, `getType(int)` | Prefer `int` overloads for full Unicode |
| Convert code point to UTF-16 | `Character.toChars(int)` | Does not imply grapheme count |
| Detect grapheme boundaries | `BreakIterator.getCharacterInstance`, regex `\\X` | Returns/matches display clusters |
| Normalize Unicode | `Normalizer.normalize` | Choose NFC/NFD/NFKC/NFKD properly |
| Write/read UTF-8 | `StandardCharsets.UTF_8`, `Files.readString`/`writeString` | Byte length differs from char length |
| Handle byte decoding errors | `CharsetDecoder`, `CodingErrorAction` | Choose error policy intentionally |

### 14.1. isDefined and isLetter Are Not the Same

~~~java
int cp = 'A';

System.out.println(Character.isValidCodePoint(cp)); // true
System.out.println(Character.isDefined(cp));        // true
System.out.println(Character.isLetter(cp));         // true
System.out.println(Character.isDigit(cp));          // false
~~~

`isValidCodePoint` verifies that the code point lies within the numeric range; `isDefined` checks the JDK's Unicode data; `isLetter`/`isDigit` checks the character category. None of these APIs alone determines "is this a valid character for a person's name" across all languages. Build validation rules based on business requirements.

## 15. Application Example: Limiting Usernames in the Right Unit

Suppose a system requires a name of at most **20 grapheme clusters**, free of malformed surrogates, and stored in NFC. A sound workflow is:

1. Check `null` and surrogate structure.
2. Normalize to NFC if the storage contract permits.
3. Segment graphemes and check cluster count.
4. Apply specific rules for allowed characters, storage byte length, and other validation.

~~~java
import java.text.BreakIterator;
import java.text.Normalizer;
import java.util.Locale;
import java.util.Objects;

public final class DisplayNames {
    private DisplayNames() {}

    public static String prepare(String raw) {
        Objects.requireNonNull(raw, "raw");
        if (hasUnpairedSurrogate(raw)) {
            throw new IllegalArgumentException("Malformed UTF-16");
        }

        String normalized =
                Normalizer.normalize(raw, Normalizer.Form.NFC);

        BreakIterator boundary =
                BreakIterator.getCharacterInstance(Locale.ROOT);
        boundary.setText(normalized);

        int clusters = 0;
        for (int end = boundary.first();
             (end = boundary.next()) != BreakIterator.DONE;) {
            clusters++;
            if (clusters > 20) {
                throw new IllegalArgumentException(
                        "Display name exceeds 20 graphemes");
            }
        }

        if (normalized.isBlank()) {
            throw new IllegalArgumentException("Blank display name");
        }
        return normalized;
    }

    private static boolean hasUnpairedSurrogate(String text) {
        for (int i = 0; i < text.length(); i++) {
            char unit = text.charAt(i);
            if (Character.isHighSurrogate(unit)) {
                if (i + 1 >= text.length()
                        || !Character.isLowSurrogate(text.charAt(i + 1))) {
                    return true;
                }
                i++;
            } else if (Character.isLowSurrogate(unit)) {
                return true;
            }
        }
        return false;
    }
}
~~~

This example illustrates **one** specific contract. If a system has rules banning control characters, stripping invisible characters, capping UTF-8 bytes, or disallowing emojis, dedicated checks must be added. Grapheme counting is not equivalent to security validation. Conversely, capping solely at 20 UTF-16 code units can unfairly penalize users with emojis or scripts requiring multiple code units.

## 16. Common Mistakes and Fixes

| Mistake | Impact | Appropriate approach |
| --- | --- | --- |
| Using `String.length()` to count user "characters" | Wrong for emojis and combining marks | Choose `codePointCount` or grapheme segmentation as needed |
| Using `charAt` to read an emoji | May retrieve a lone surrogate | `codePointAt` and handle UTF-16 offsets |
| Incrementing index `i++` while iterating code points | Lands on the low surrogate | `i += Character.charCount(cp)` |
| Calling `codePointAt(n)` where n is a code point index | Reads the wrong position | Convert via `offsetByCodePoints` |
| Slicing with `substring(0, n)` where n is a code point count | Splits a surrogate pair in half | Use `offsetByCodePoints` |
| Limiting code points and assuming displayed characters stay intact | Cuts combining marks and joined emojis | Use `BreakIterator` or regex `\\X` |
| Treating `char` as any Unicode code point | Cannot hold code points > U+FFFF | Use `int` and `Character` APIs taking `int` |
| Treating `isValidCodePoint` as a scalar check | Surrogates are in range yet not scalars | Exclude `U+D800..U+DFFF` |
| Assuming `codePoints()` filters out unpaired surrogates | Can silently process malformed UTF-16 data | Validate surrogate pairs first |
| Comparing with `equals` without considering normalization | Two identical-looking strings still differ | Normalize to NFC per contract |
| Using `NFKC` for all data | Can lose important distinctions | Use only when business rules accept compatibility mapping |
| Measuring UTF-8 size with `length()` | Byte limits are miscalculated | `getBytes(UTF_8).length` or appropriate encoder |
| Decoding bytes without specifying charset/error policy | Mojibake or undetected data replacement | `StandardCharsets.UTF_8` and `CharsetDecoder` when strictness is needed |
| Believing Unicode escapes are processed after comments/string literals | Source code can break before tokenization | Understand JLS §3.3; use `\\n` for runtime newlines |

## 17. Checklist When Designing Text APIs

- [ ] Field names and documentation clearly state lengths in **bytes**, **UTF-16 code units**, **code points**, or **grapheme clusters**.
- [ ] Do not use `char` to represent every Unicode character.
- [ ] Use `Character` APIs accepting `int` when supplementary code points must be supported.
- [ ] Verify how surrogate pairs and unpaired surrogates are handled.
- [ ] Do not slice strings between the two code units of a surrogate pair.
- [ ] If rendering or moving a cursor, account for grapheme boundaries.
- [ ] If comparing text, decide whether NFC/NFD normalization and locale rules are required.
- [ ] Do not assume one displayed glyph corresponds to one code point.
- [ ] When encoding/decoding, specify the charset and appropriate error policy.
- [ ] Storage byte limits are checked against the actual encoding.
- [ ] Validation does not rely solely on `isLetter`, `isDefined`, or grapheme count.
- [ ] Tests cover ASCII, precomposed/decomposed Vietnamese diacritics, CJK, supplementary emojis, joined emojis, and malformed surrogates.
- [ ] When upgrading the JDK, check the Unicode version in `Character` and text boundary algorithms.
- [ ] Do not turn assumptions about `String`'s internal storage layout into an API contract.

## 18. Official References

- [JLS Java SE 27 §3.1 — Unicode](https://docs.oracle.com/javase/specs/jls/se27/html/jls-3.html#jls-3.1) — code points, UTF-16 code units, and supplementary characters.
- [JLS Java SE 27 §3.3 — Unicode Escapes](https://docs.oracle.com/javase/specs/jls/se27/html/jls-3.html#jls-3.3) — Unicode escapes are processed before tokenization.
- [JLS Java SE 27 §3.10.4 — Character Literals](https://docs.oracle.com/javase/specs/jls/se27/html/jls-3.html#jls-3.10.4) — limits of `char` literals.
- [Java SE 27 API — Character](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html) — code points, surrogates, Unicode properties, and supported Unicode version.
- [Java SE 27 API — String](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html) — `length`, `charAt`, `codePointAt`, `codePoints`, `offsetByCodePoints`.
- [Java SE 27 API — BreakIterator](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/BreakIterator.html) — text boundaries and extended grapheme clusters.
- [Java SE 27 API — Pattern](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/regex/Pattern.html) — regex `\\X`, Unicode grapheme matcher.
- [Java SE 27 API — Normalizer](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Normalizer.html) — NFC, NFD, NFKC, and NFKD.
- [Java SE 27 API — StandardCharsets](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html) — UTF-8/UTF-16 and standard charsets.
- [Java SE 27 API — CharsetDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html) — handling malformed input during decoding.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400) — standardized default charset since JDK 18; does not replace explicit encoding contracts.

**Conclusion:** `char` is a UTF-16 code unit, `int` is required to carry any code point, and a user-perceived character can consist of multiple code points. When designing text operations on Java 27, always pick the right unit, the right API, and the right validation/normalization policy instead of relying on `String.length()` for every situation.
