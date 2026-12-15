# Inspecting Character Properties with Character

Java provides the `java.lang.Character` class to look up Unicode properties of a character: letter type, uppercase/lowercase, digit, whitespace, Unicode name, script, block, display directionality, and usability in identifiers. These methods help process multilingual text according to the JDK's Unicode data, rather than manually checking ASCII character ranges.

The most important point when using `Character` is distinguishing a **UTF-16 code unit (`char`)** from a **Unicode code point (`int`)**. A character outside the Basic Multilingual Plane (BMP) takes two `char`s, yet is still a single code point. Only methods accepting `int codePoint` fully handle supplementary characters. In JDK 26 and 27, `Character` property data is based on **Unicode 17.0**; the API is stable Java SE and requires no preview flag.

## 1. char, Code Points, and User-Perceived Characters

Java stores a `String` as a sequence of UTF-16 code units. A `char` is a 16-bit UTF-16 unit, which is not always a complete Unicode character.

- Code points in the BMP, from U+0000 to U+FFFF, are usually represented by one `char`.
- Supplementary code points, from U+10000 to U+10FFFF, are represented by a surrogate pair consisting of a high surrogate and a low surrogate.
- A grapheme cluster can consist of multiple code points, such as a letter plus combining marks or an emoji joined by ZWJ.

For example:

```java
String text = "A😀";

System.out.println(text.length());                  // 3 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 2 code points

int emoji = text.codePointAt(1);
System.out.printf("U+%X%n", emoji);                 // U+1F600
System.out.println(Character.isEmoji(emoji));       // true
```

`String.length()` counts `char`s, not code points. If you iterate using `charAt(i)` or `chars()`, a supplementary character appears as two surrogate values. When analyzing Unicode properties, iterate with `String.codePoints()` or `codePointAt()`.

```java
String text = "A𝄞😀";

text.codePoints().forEach(codePoint -> {
    System.out.printf("U+%X%n", codePoint);
});
```

Do not use overloads that only accept `char` if data may contain supplementary characters. For example, `Character.isLetter(char)` cannot recognize a supplementary letter from individual surrogates; `Character.isLetter(int)` handles the complete code point.

## 2. Getting Character Category with getType

`Character.getType(int codePoint)` returns the Unicode general category of a code point. The result is an `int` constant on `Character`, such as `UPPERCASE_LETTER`, `DECIMAL_DIGIT_NUMBER`, or `OTHER_SYMBOL`.

Main category groups:

| Group | Common categories | Meaning |
| --- | --- | --- |
| `L` — Letter | `Lu`, `Ll`, `Lt`, `Lm`, `Lo` | Uppercase, lowercase, titlecase, modifier letter, and other letter |
| `M` — Mark | `Mn`, `Mc`, `Me` | Non-spacing combining mark, spacing combining mark, and enclosing mark |
| `N` — Number | `Nd`, `Nl`, `No` | Decimal digit, letter-like number, and other number |
| `P` — Punctuation | `Pc`, `Pd`, `Ps`, `Pe`, `Pi`, `Pf`, `Po` | Connector, dash, brackets, quotes, and other punctuation |
| `S` — Symbol | `Sm`, `Sc`, `Sk`, `So` | Math symbol, currency symbol, modifier, and other symbol |
| `Z` — Separator | `Zs`, `Zl`, `Zp` | Space, line, and paragraph separators |
| `C` — Other | `Cc`, `Cf`, `Cs`, `Co`, `Cn` | Control, format, surrogate, private use, and unassigned |

For example:

```java
int type = Character.getType('A');
System.out.println(type == Character.UPPERCASE_LETTER); // true

int combiningAcute = Character.getType(0x0301);
System.out.println(combiningAcute == Character.NON_SPACING_MARK); // true

int supplementaryLetter = Character.getType(0x2F81A);
System.out.println(supplementaryLetter == Character.OTHER_LETTER); // true
```

`getType()` is useful when you need finer-grained classification than predicates like `isLetter()` or `isDigit()`. Do not assign business meaning based solely on a single category if the rule must follow another standard, such as personal name rules, product codes, or number formats.

## 3. Distinguishing Letter, Alphabetic, and Digit

The methods `isLetter`, `isAlphabetic`, `isLetterOrDigit`, and `isDigit` have different scopes.

| Method | Primary condition | Examples |
| --- | --- | --- |
| `isLetter(int)` | Category in letter group `L` | `A`, `đ`, CJK characters |
| `isAlphabetic(int)` | Letter, `LETTER_NUMBER`, or has Unicode property `Other_Alphabetic` | Includes some alphabetic characters outside category `L` |
| `isDigit(int)` | Category `DECIMAL_DIGIT_NUMBER` (`Nd`) | `0`, Arabic-Indic digit `١`, Devanagari digits |
| `isLetterOrDigit(int)` | Letter or decimal digit | Letters and decimal digits |

Example with Roman numeral twelve `Ⅻ` (U+216B):

```java
int romanTwelve = 0x216B;

System.out.println(Character.getType(romanTwelve)
        == Character.LETTER_NUMBER);       // true
System.out.println(Character.isLetter(romanTwelve));      // false
System.out.println(Character.isAlphabetic(romanTwelve));  // true
System.out.println(Character.isDigit(romanTwelve));       // false
System.out.println(Character.getNumericValue(romanTwelve)); // 12
```

`isAlphabetic` is broader than `isLetter`; `isDigit` checks only decimal digits, not every character with a numeric value. When validating names or text content, choose the predicate according to actual requirements rather than treating everything with a numeric value as a digit.

## 4. Looking Up Numeric Values with digit and getNumericValue

Two methods are often confused:

- `Character.digit(codePoint, radix)` checks whether the code point can represent a digit in the specified radix. If valid, it returns the digit value; otherwise, it returns `-1`.
- `Character.getNumericValue(codePoint)` returns the numeric value associated with the Unicode character. It can recognize Roman numerals or letters A–Z used in higher radices.

For example:

```java
int arabicIndicOne = 0x0661; // ARABIC-INDIC DIGIT ONE: ١
int romanFifty = 0x216C;     // ROMAN NUMERAL FIFTY: Ⅼ

System.out.println(Character.isDigit(arabicIndicOne));          // true
System.out.println(Character.digit(arabicIndicOne, 10));        // 1
System.out.println(Character.getNumericValue(arabicIndicOne));  // 1

System.out.println(Character.isDigit(romanFifty));              // false
System.out.println(Character.digit(romanFifty, 10));            // -1
System.out.println(Character.getNumericValue(romanFifty));      // 50
```

`getNumericValue` has two special return values:

- `-1`: the character has no numeric value.
- `-2`: the character has a numeric value that cannot be represented as a non-negative integer, such as a Unicode fraction.

For number parsers, `digit(codePoint, radix)` is usually more suitable because it checks digits in the desired radix. Do not use `getNumericValue()` to parse a number string without handling signs, decimal separators, digit grouping, and locale rules yourself.

## 5. Checking Whitespace: isWhitespace and isSpaceChar

`Character.isWhitespace(int)` checks whitespace according to Java's definition. `Character.isSpaceChar(int)` checks three Unicode general categories: `SPACE_SEPARATOR`, `LINE_SEPARATOR`, and `PARAGRAPH_SEPARATOR`.

The two methods are not equivalent. In particular, non-breaking spaces such as U+00A0, U+2007, and U+202F are considered space characters, but are not considered Java whitespace by `isWhitespace()`.

```java
int normalSpace = 0x0020;
int noBreakSpace = 0x00A0;
int lineSeparator = 0x2028;

System.out.println(Character.isWhitespace(normalSpace)); // true
System.out.println(Character.isSpaceChar(normalSpace));  // true

System.out.println(Character.isWhitespace(noBreakSpace)); // false
System.out.println(Character.isSpaceChar(noBreakSpace));  // true

System.out.println(Character.isWhitespace(lineSeparator)); // true
System.out.println(Character.isSpaceChar(lineSeparator));  // true
```

Choose the method based on your goal:

- When you need to recognize whitespace per Java rules, use `isWhitespace`.
- When you need to recognize characters in the Unicode separator categories, use `isSpaceChar`.
- When normalizing user input, do not assume `trim()` or a single whitespace predicate treats all kinds of spaces the same way. Decide explicitly whether non-breaking spaces should be preserved.

Do not use `Character.isSpace(char)` in new code: this method has long been deprecated and replaced by `isWhitespace(char)`. For supplementary code points, use the `int` overload.

## 6. Looking Up Name, Assigned Status, and Basic Properties

The following methods are useful when printing diagnostic information:

| Method | Meaning |
| --- | --- |
| `getName(int)` | Unicode name of the code point; returns `null` if the code point is unassigned |
| `isDefined(int)` | Checks whether the code point is assigned in the Unicode data used by the JDK |
| `isValidCodePoint(int)` | Checks whether the value lies in the code point range U+0000 to U+10FFFF |
| `isUpperCase(int)` / `isLowerCase(int)` | Checks uppercase/lowercase properties |
| `isTitleCase(int)` | Checks titlecase |
| `isMirrored(int)` | Checks the Unicode mirrored property |

For example:

```java
int codePoint = 0x1F600;

System.out.println(Character.isValidCodePoint(codePoint)); // true
System.out.println(Character.isDefined(codePoint));        // true
System.out.println(Character.getName(codePoint));          // GRINNING FACE
System.out.println(Character.isEmoji(codePoint));           // true
```

`isValidCodePoint` only checks the numeric range of the code point; it does not mean the code point is assigned or has a glyph in the current font. Use `isDefined` when you need to know whether the JDK has assigned data for that code point. `getName` can return `null`, so handle that case in display/logging code.

Another detail: the numeric range checked by `isValidCodePoint` also includes surrogate values U+D800 to U+DFFF. If you are validating Unicode scalar values from external input, exclude the surrogate range separately; a scalar value cannot be a surrogate.

## 7. Distinguishing UnicodeScript and UnicodeBlock

`Character.UnicodeScript.of(int)` returns the script of a code point, such as `LATIN`, `GREEK`, `CYRILLIC`, `HAN`, `ARABIC`. Three special values are commonly seen:

- `COMMON`: characters shared across multiple scripts, such as punctuation or digits.
- `INHERITED`: characters that inherit their script from adjacent characters, commonly seen with combining marks.
- `UNKNOWN`: script not yet defined in the current Unicode data.

`Character.UnicodeBlock.of(int)` returns the block containing the code point, such as `BASIC_LATIN`, `LATIN_1_SUPPLEMENT`, or `CJK_UNIFIED_IDEOGRAPHS`. The method can return `null` if the code point does not belong to a defined block.

```java
int latinA = 'A';
int han = 0x4E2D; // 中

System.out.println(Character.UnicodeScript.of(latinA)); // LATIN
System.out.println(Character.UnicodeBlock.of(latinA));  // BASIC_LATIN

System.out.println(Character.UnicodeScript.of(han)); // HAN
System.out.println(Character.UnicodeBlock.of(han));  // CJK_UNIFIED_IDEOGRAPHS
```

Script and block are not the same concept:

| UnicodeScript | UnicodeBlock |
| --- | --- |
| Describes a writing system / script group | Describes a contiguous range of code points in the code chart |
| One script can span multiple blocks | One block can contain shared characters or characters from multiple scripts |
| Has `COMMON`, `INHERITED`, `UNKNOWN` | May have no block and return `null` |

Do not use `UnicodeBlock` to infer a user's language. For example, one block can contain characters used across many languages; script is not synonymous with language either.

## 8. Checking Display Directionality and Mirrored Characters

For text combining Latin, Arabic, Hebrew, and digits, the Unicode Bidirectional Algorithm (Bidi) determines display order. `Character.getDirectionality(int)` returns the bidi class property of a code point, such as:

- `DIRECTIONALITY_LEFT_TO_RIGHT` for left-to-right characters.
- `DIRECTIONALITY_RIGHT_TO_LEFT` for right-to-left characters.
- `DIRECTIONALITY_RIGHT_TO_LEFT_ARABIC` for strong Arabic RTL characters.
- `DIRECTIONALITY_EUROPEAN_NUMBER` or `DIRECTIONALITY_ARABIC_NUMBER` for digit groups.
- `DIRECTIONALITY_WHITESPACE` and neutral values for separators or characters without strong directionality.

`Character.isMirrored(int)` checks whether a character has the mirrored property, such as parentheses that can be rendered flipped appropriately in RTL text.

```java
int latin = 'A';
int arabicLetter = 0x0627; // ARABIC LETTER ALEF
int leftParenthesis = '(';

System.out.println(Character.getDirectionality(latin)
        == Character.DIRECTIONALITY_LEFT_TO_RIGHT); // true
System.out.println(Character.getDirectionality(arabicLetter)
        == Character.DIRECTIONALITY_RIGHT_TO_LEFT_ARABIC); // true
System.out.println(Character.isMirrored(leftParenthesis)); // true
```

`getDirectionality` only returns the property of a single code point; it does not reorder an entire string. When displaying mixed LTR/RTL text, let the UI library or bidi engine perform the Unicode Bidirectional Algorithm. Do not manually reverse strings based on `getDirectionality`.

## 9. Checking Emoji Properties

Since Java 21, `Character` has methods such as `isEmoji`, `isEmojiPresentation`, `isEmojiModifier`, `isEmojiModifierBase`, `isEmojiComponent`, and `isExtendedPictographic`. These methods take an `int` code point and check the corresponding Unicode Emoji property.

```java
int grinningFace = 0x1F600;
int heart = 0x2764;

System.out.println(Character.isEmoji(grinningFace));             // true
System.out.println(Character.isEmojiPresentation(grinningFace)); // true
System.out.println(Character.isEmoji(heart));                    // true
System.out.println(Character.isEmojiPresentation(heart));        // false
```

A code point having the `Emoji` property does not mean it is always rendered with an emoji glyph by default; `Emoji_Presentation` is a separate property. A user-perceived emoji can also be a multi-code-point sequence, such as an emoji with skin tone, a country flag, or a profession sequence joined with zero-width joiner (ZWJ). `Character.isEmoji(int)` does not analyze an entire emoji sequence or grapheme cluster.

## 10. Checking Whether Characters Can Be Used in Java Identifiers

`Character.isJavaIdentifierStart(int)` checks whether a code point can start a Java identifier. `isJavaIdentifierPart(int)` checks whether a code point can appear in a subsequent position.

```java
int letter = 'A';
int underscore = '_';
int digit = '7';

System.out.println(Character.isJavaIdentifierStart(letter));     // true
System.out.println(Character.isJavaIdentifierStart(underscore)); // true
System.out.println(Character.isJavaIdentifierStart(digit));      // false
System.out.println(Character.isJavaIdentifierPart(digit));       // true
```

These methods only check a single code point. If you want to check an entire string for identifier shape, you must verify the first code point with `isJavaIdentifierStart` and the remaining code points with `isJavaIdentifierPart`.

In the `java.compiler` module, `javax.lang.model.SourceVersion` provides string-level checks:

```java
import javax.lang.model.SourceVersion;

String name = "đơnHàng2026";

boolean identifierOrKeyword = SourceVersion.isIdentifier(name);
boolean keyword = SourceVersion.isKeyword(name);
boolean usableAsIdentifier = identifierOrKeyword && !keyword;

System.out.println(usableAsIdentifier);
```

Note: `SourceVersion.isIdentifier()` returns `true` for valid identifiers as well as keywords, boolean literals, and the `null` literal; therefore, if you need a name usable as an identifier, exclude keywords with `isKeyword()` or use a parser/compiler for full language context. Contextual keywords also depend on syntactic position.

Do not use the legacy methods `isJavaLetter()` and `isJavaLetterOrDigit()` in new code: they are deprecated and replaced by `isJavaIdentifierStart()`/`isJavaIdentifierPart()`.

## 11. Combined Example: Printing Properties of Each Code Point

The following example iterates over a string and prints the name, category, script, block, letter/digit/whitespace properties, numeric value, and emoji property. All operations use `int codePoint`, so supplementary characters are supported.

```java
public class CharacterInspector {
    private CharacterInspector() {}

    static String categoryName(int type) {
        return switch (type) {
            case Character.UPPERCASE_LETTER -> "UPPERCASE_LETTER";
            case Character.LOWERCASE_LETTER -> "LOWERCASE_LETTER";
            case Character.TITLECASE_LETTER -> "TITLECASE_LETTER";
            case Character.MODIFIER_LETTER -> "MODIFIER_LETTER";
            case Character.OTHER_LETTER -> "OTHER_LETTER";
            case Character.NON_SPACING_MARK -> "NON_SPACING_MARK";
            case Character.COMBINING_SPACING_MARK -> "COMBINING_SPACING_MARK";
            case Character.DECIMAL_DIGIT_NUMBER -> "DECIMAL_DIGIT_NUMBER";
            case Character.LETTER_NUMBER -> "LETTER_NUMBER";
            case Character.OTHER_NUMBER -> "OTHER_NUMBER";
            case Character.SPACE_SEPARATOR -> "SPACE_SEPARATOR";
            case Character.LINE_SEPARATOR -> "LINE_SEPARATOR";
            case Character.PARAGRAPH_SEPARATOR -> "PARAGRAPH_SEPARATOR";
            case Character.MATH_SYMBOL -> "MATH_SYMBOL";
            case Character.CURRENCY_SYMBOL -> "CURRENCY_SYMBOL";
            case Character.OTHER_SYMBOL -> "OTHER_SYMBOL";
            case Character.FORMAT -> "FORMAT";
            case Character.CONTROL -> "CONTROL";
            case Character.UNASSIGNED -> "UNASSIGNED";
            default -> "CATEGORY_" + type;
        };
    }

    static void inspect(String text) {
        text.codePoints().forEach(cp -> {
            String name = Character.getName(cp);
            Character.UnicodeBlock block = Character.UnicodeBlock.of(cp);
            Character.UnicodeScript script = Character.UnicodeScript.of(cp);

            System.out.printf(
                    "U+%04X %-32s type=%-24s script=%-12s block=%-28s "
                            + "letter=%-5s alphabetic=%-5s digit=%-5s "
                            + "white=%-5s space=%-5s numeric=%-3d emoji=%s%n",
                    cp,
                    name == null ? "(unassigned)" : name,
                    categoryName(Character.getType(cp)),
                    script,
                    block == null ? "(none)" : block,
                    Character.isLetter(cp),
                    Character.isAlphabetic(cp),
                    Character.isDigit(cp),
                    Character.isWhitespace(cp),
                    Character.isSpaceChar(cp),
                    Character.getNumericValue(cp),
                    Character.isEmoji(cp)
            );
        });
    }

    public static void main(String[] args) {
        inspect("A đ 中 ١ Ⅻ 😀");
    }
}
```

The output will have one line per code point, not per UTF-16 `char`. For characters with no numeric value, the `numeric` column is `-1`; for characters with a numeric value that cannot be represented as a non-negative integer, the result is `-2`.

## 12. How the Unicode Version Affects Lookup Results

Properties in `Character` are based on the Unicode Character Database bundled with the JDK. When Unicode adds new characters or changes properties, results of `isDefined`, `getType`, `getName`, `isEmoji`, `UnicodeScript`, and related methods can differ between JDK releases.

| Java release | Unicode version used by `Character` |
| --- | --- |
| JDK 25 | Unicode 16.0 |
| JDK 26 | Unicode 17.0 |
| JDK 27 | Unicode 17.0 |

If an application needs to handle a new code point added in Unicode 17, running on JDK 25 may return `UNASSIGNED`, whereas JDK 26/27 recognizes it using Unicode 17.0 data. Therefore, when testing or upgrading the JDK, re-check text classification rules if business logic depends on Unicode properties.

`Character` belongs to the `java.base` module, package `java.lang`, which is imported automatically. No `--enable-preview` or `--add-modules` is needed to use this API. `SourceVersion` belongs to the `java.compiler` module; if an application runs a custom runtime image built with `jlink` and uses `SourceVersion`, ensure the image includes the `java.compiler` module.

## 13. Common Mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Iterating a `String` with `charAt()` and calling `isLetter(char)` | Supplementary characters are split into two surrogates | Use `codePoints()` and `int` overloads |
| Using `length()` to count Unicode characters | `length()` counts UTF-16 code units | Use `codePointCount()` if you need code point count |
| Treating `isAlphabetic` and `isLetter` as identical | `isAlphabetic` includes `LETTER_NUMBER` and `Other_Alphabetic` | Choose the right predicate or check `getType()` |
| Treating `isDigit` as every character with a numeric value | Roman numerals and Unicode fractions are not decimal digits | Use `getNumericValue` or `digit` depending on the goal |
| Using `isWhitespace` to find every kind of space | Non-breaking spaces are not considered whitespace by this method | Consider `isSpaceChar` and input rules |
| Using UnicodeBlock to identify language | A block is a code point range, not a script/language | Use `UnicodeScript` when script properties are needed |
| Using `getDirectionality` to reverse RTL strings | The method only returns the bidi class per code point | Let a bidi engine execute the Unicode Bidirectional Algorithm |
| Using `isEmoji` to recognize a complete displayed emoji | Emoji can be multi-code-point sequences | Handle grapheme/emoji sequences per the Unicode Emoji spec |
| Using `isJavaIdentifierStart` for the entire string | The method only checks one leading code point | Iterate the entire string or use `SourceVersion`/compiler API |
| Assuming every JDK uses the same Unicode database | The Unicode version changes with Java releases | Document the JDK/Unicode version in tests and deployments |

## Key Takeaways

- `Character` provides Unicode properties such as category, alphabetic, digit, whitespace, script, block, numeric value, directionality, and emoji.
- `char` is a UTF-16 code unit; `int codePoint` represents a full Unicode code point. Use `int` overloads to support supplementary characters.
- Iterate strings with `String.codePoints()` instead of assuming each `char` is a complete character.
- `getType()` returns the general category; `isLetter`, `isAlphabetic`, and `isDigit` follow different rules.
- `getNumericValue()` and `digit(codePoint, radix)` serve two different purposes.
- `isWhitespace()` excludes certain non-breaking spaces that `isSpaceChar()` recognizes.
- `UnicodeScript` describes the script; `UnicodeBlock` describes the code point block.
- `getDirectionality()` does not replace the Unicode Bidirectional Algorithm; `isEmoji()` does not recognize an entire grapheme sequence.
- JDK 26/27 use Unicode 17.0; property lookup results depend on the JDK's Unicode data.
- `Character` is a stable API in `java.base` and requires no preview flag.

## References

- [Character, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html) — Unicode 17.0, code points, general categories, and property lookup methods.
- [Character, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Character.html) — confirms Unicode 17.0 and continued API availability in JDK 27.
- [Character.UnicodeScript, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.UnicodeScript.html) — script values and the `of(int)` method.
- [Character.UnicodeBlock, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.UnicodeBlock.html) — block lookup and cases returning `null`.
- [SourceVersion, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.compiler/javax/lang/model/SourceVersion.html) — checking identifiers, keywords, and qualified names.
- [Unicode Character Database](https://www.unicode.org/reports/tr44/) — Unicode data definitions and general categories.
- [Unicode Standard Annex #24 — Unicode Script Property](https://www.unicode.org/reports/tr24/) — definition of the Unicode Script property.
- [Unicode Standard Annex #9 — Unicode Bidirectional Algorithm](https://www.unicode.org/reports/tr9/) — algorithm for displaying mixed LTR/RTL text.
- [Unicode Technical Standard #51 — Unicode Emoji](https://www.unicode.org/reports/tr51/) — Emoji properties and emoji sequences.
