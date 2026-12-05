# Character Methods Accepting int Code Points

## 1. Why does Character have methods accepting int?

In Java, the char type stores a 16-bit UTF-16 code unit. A Unicode code point belonging to the BMP usually occupies one code unit, yet a supplementary code point requires a surrogate pair consisting of two code units. Therefore, if an API only accepts char, it cannot receive a complete supplementary code point in a single call.

Since Java 5, the Character class provides many overloads accepting int codePoint. These methods allow classifying, checking, or converting a code point without manually splitting surrogate pairs. These are standard APIs still used in modern Java.

For example, for a string containing the letter A, an emoji, and the letter B:

```java
String text = "A\uD83D\uDE00B";

char firstUnit = text.charAt(1);
int emojiCodePoint = text.codePointAt(1);

System.out.println(firstUnit); // Chỉ là high surrogate
System.out.printf("U+%X%n", emojiCodePoint); // U+1F600
System.out.println(Character.isLetter(emojiCodePoint));
```

charAt(1) returns half of a surrogate pair. codePointAt(1) returns the complete code point value as an int; that value can be passed directly into Character.isLetter(int) or similar overloads.

After this lesson, you will be able to:

- Identify the group of Character methods accepting int code points.
- Classify letters, digits, whitespace, and Unicode properties.
- Convert lowercase, uppercase, and title case at the single code point level.
- Distinguish numeric value from digit in a radix.
- Iterate strings by code point and call the proper overloads.
- Know the limitations of simple case mapping and the difference between code points and displayed characters.

## 2. int codePoint differs from char code unit

Do not confuse the int parameter type of Character methods with an arbitrary business integer. In overloads such as isLetter(int), isDigit(int), toUpperCase(int), or getType(int), the int argument is interpreted as a Unicode code point value.

| Type/value | Meaning |
| --- | --- |
| char | A 16-bit UTF-16 code unit |
| int codePoint | Code point value in the Unicode code space |
| byte[] | Sequence of bytes after encoding with a charset such as UTF-8 |

Code point values lie in the range U+0000 to U+10FFFF. However, the range U+D800 to U+DFFF is reserved for surrogates and is not a Unicode scalar value. Character.isValidCodePoint(int) checks the numerical code point range per Java conventions; if the application requires scalar values, the surrogate range must still be excluded.

The overloads accepting int allow processing supplementary code points. The overloads accepting char remain useful when processing an individual code unit, yet cannot represent a complete supplementary code point.

## 3. Groups of Character methods accepting code points

Commonly used methods can be grouped by purpose:

| Group | Methods accepting int codePoint | Purpose |
| --- | --- | --- |
| Range and definition checks | isValidCodePoint, isDefined | Checks whether a value belongs to the code point range and is defined in the JDK's Unicode data |
| Letter classification | isLetter, isLetterOrDigit, isLowerCase, isUpperCase, isTitleCase | Recognizes letter properties |
| Number classification | isDigit, getNumericValue, digit | Recognizes digits and retrieves numeric values |
| Whitespace/control | isWhitespace, isSpaceChar, isISOControl | Recognizes types of whitespace and control characters |
| Identifiers | isJavaIdentifierStart, isJavaIdentifierPart, isUnicodeIdentifierStart, isUnicodeIdentifierPart, isIdentifierIgnorable | Checks eligibility for use in identifiers |
| Case conversion | toLowerCase, toUpperCase, toTitleCase | Maps one code point to another code point |
| Unicode properties | getType, getDirectionality, isMirrored | Gets category, text direction, and mirrored property |

Method names in the table are static forms accepting int. Some methods also have overloads accepting char; when working with general Unicode strings, extract the code point first and then call the int overload.

## 4. Classifying letters and digits

### 4.1. isLetter(int) and isLetterOrDigit(int)

Character.isLetter(int) returns true when the code point belongs to one of the Unicode letter categories. isLetterOrDigit(int) extends the check to include letters or digits.

```java
int latinA = 0x0041;
int vietnameseLetter = 0x1EA1; // ạ
int supplementaryLetter = 0x10400; // Deseret capital letter
int digit = 0x0037;
int punctuation = 0x0021;

System.out.println(Character.isLetter(latinA)); // true
System.out.println(Character.isLetter(vietnameseLetter)); // true
System.out.println(Character.isLetter(supplementaryLetter)); // true
System.out.println(Character.isLetterOrDigit(digit)); // true
System.out.println(Character.isLetterOrDigit(punctuation)); // false
```

supplementaryLetter lies outside the BMP. Character.isLetter(char) cannot accept both halves of a surrogate pair in one argument; Character.isLetter(int) can classify that code point directly.

### 4.2. isDigit(int) is not just for '0' to '9'

Character.isDigit(int) checks whether the code point belongs to the Unicode decimal digit group (general category Nd). Thus, in addition to ASCII digits, many scripts with their own decimal digits can also be recognized.

```java
int asciiSeven = 0x0037;
int arabicIndicSeven = 0x0667;
int devanagariSeven = 0x096D;

System.out.println(Character.isDigit(asciiSeven)); // true
System.out.println(Character.isDigit(arabicIndicSeven)); // true
System.out.println(Character.isDigit(devanagariSeven)); // true
```

Do not replace Character.isDigit(int) with the condition codePoint >= '0' && codePoint <= '9' if the application needs to accept Unicode digits. Conversely, if a protocol only allows ASCII digits, explicitly check the ASCII range per the protocol specification.

### 4.3. isLowerCase(int), isUpperCase(int), and isTitleCase(int)

These methods check the case properties of a code point according to the Unicode data used by the JDK:

```java
int lowerA = 0x0061;
int upperA = 0x0041;

System.out.println(Character.isLowerCase(lowerA)); // true
System.out.println(Character.isUpperCase(upperA)); // true
System.out.println(Character.isTitleCase(0x01C5)); // true
```

Do not infer uppercase/lowercase simply by comparing against ASCII ranges. Unicode has many scripts and some characters have a separate title case classification.

## 5. Case conversion at the code point level

### 5.1. toLowerCase(int), toUpperCase(int), toTitleCase(int)

These methods accept a code point and return an int code point after a single mapping:

```java
int lower = Character.toLowerCase(0x0041); // A -> a
int upper = Character.toUpperCase(0x0062); // b -> B
int title = Character.toTitleCase(0x01C6);

System.out.printf("lower=U+%04X%n", lower);
System.out.printf("upper=U+%04X%n", upper);
System.out.printf("title=U+%04X%n", title);
```

These Character mappings do not accept a Locale. They perform simple case mapping for a single code point, so one input code point returns only one output code point.

### 5.2. When locale-based or multi-character mapping is needed

Some case conversions depend on language or can produce multiple code points. When needing to convert an entire string according to locale rules, use String.toUpperCase(Locale) or String.toLowerCase(Locale):

```java
import java.util.Locale;

String text = "istanbul";
String turkishUpper = text.toUpperCase(new Locale("tr"));
String defaultUpper = text.toUpperCase(Locale.US);

System.out.println(turkishUpper);
System.out.println(defaultUpper);
```

In the example, the letter i has different capitalization rules in Turkish. Character.toUpperCase(int) has no locale parameter and therefore cannot express this rule.

For one-to-many mappings, such as a character that can be written as multiple code points when converted to uppercase, use string-level APIs instead of expecting Character.toUpperCase(int) to return a string. Casing rules can also depend on context within a string, so processing at the String level is more appropriate.

## 6. Digits and numeric values

Three methods commonly confused are isDigit(int), digit(int, radix), and getNumericValue(int).

| Method | Question answered |
| --- | --- |
| isDigit(codePoint) | Does the code point belong to the Unicode decimal digit group? |
| digit(codePoint, radix) | Which digit does the code point represent in the given base? |
| getNumericValue(codePoint) | Which Unicode numeric value does the code point have? |

### 6.1. digit(int, int)

Character.digit(int codePoint, int radix) converts a code point into a digit value in the requested base. If the code point is not a valid digit in that radix, the method returns -1.

```java
int asciiA = 0x0041;
int arabicIndicFive = 0x0665;

System.out.println(Character.digit(asciiA, 16)); // 10
System.out.println(Character.digit(arabicIndicFive, 10)); // 5
System.out.println(Character.digit(0x0039, 8)); // -1
```

Radix must lie in the range permitted by Character.MIN_RADIX and Character.MAX_RADIX (2 to 36). The method can accept Latin letters as digits for radixes greater than 10, for example A/a corresponding to 10.

### 6.2. getNumericValue(int)

Character.getNumericValue(int) retrieves the numeric value assigned to the code point in Unicode data. It can recognize more numeric symbols than the decimal digit group, such as certain letter numerals or special numeric symbols.

The return value follows a convention:

- -1 if the code point has no numeric value.
- -2 if the code point has a numeric value that cannot be represented as a non-negative integer.
- Non-negative value if it can be returned as an integer.

```java
System.out.println(Character.getNumericValue('7')); // 7
System.out.println(Character.getNumericValue('A')); // 10
System.out.println(Character.getNumericValue(0x216B)); // 12 (Roman numeral XII)
System.out.println(Character.getNumericValue('!')); // -1
```

Do not use getNumericValue() in place of checking the numeric syntax of a protocol. A symbol having a Unicode numeric value is not necessarily permitted to appear in a numeric field of a protocol or business format.

### 6.3. forDigit(int, int) does not accept a code point

Character.forDigit(int digit, int radix) has two int parameters, yet the first parameter is the digit value, not an input code point. The method returns a char representing the digit in the radix:

```java
System.out.println(Character.forDigit(10, 16)); // a
System.out.println(Character.forDigit(15, 16)); // f
System.out.println(Character.forDigit(2, 2));   // ký tự null
```

For radixes outside 2..36 or digits outside the valid range of the radix, the result is '\u0000'. Distinguish this method from digit(int codePoint, int radix): one method turns a code point into a numeric value, while the other turns a numeric value into a representing character.

## 7. Whitespace and control characters

### 7.1. isWhitespace(int) and isSpaceChar(int)

The two methods have different meanings:

- Character.isWhitespace(int) checks whether the code point is considered whitespace according to Java rules.
- Character.isSpaceChar(int) checks whether the code point belongs to a Unicode separator group such as space separator, line separator, or paragraph separator.

Not every character appearing as whitespace is recognized identically by both methods. For example, non-breaking space U+00A0 belongs to the space separator group yet is not considered whitespace by isWhitespace(int):

```java
int ordinarySpace = 0x0020;
int noBreakSpace = 0x00A0;

System.out.println(Character.isWhitespace(ordinarySpace)); // true
System.out.println(Character.isSpaceChar(ordinarySpace));  // true

System.out.println(Character.isWhitespace(noBreakSpace)); // false
System.out.println(Character.isSpaceChar(noBreakSpace));  // true
```

When processing text, choose the right predicate for the goal. If wanting to recognize Unicode separators, isSpaceChar() may be more suitable; if wanting to use Java's whitespace rules, use isWhitespace().

### 7.2. isISOControl(int)

Character.isISOControl(int) recognizes ISO/ASCII control characters in the two ranges U+0000..U+001F and U+007F..U+009F:

```java
System.out.println(Character.isISOControl(0x000A)); // line feed
System.out.println(Character.isISOControl(0x0009)); // tab
System.out.println(Character.isISOControl(0x0041)); // false
```

This method is useful when filtering or checking text containing control characters. However, do not delete all control characters without considering the format: newline and tab can be valid components of text.

## 8. Checking Java identifiers and Unicode identifiers

Identifier methods accepting code points allow checking whether a code point can appear at the start or inside an identifier:

- isJavaIdentifierStart(int).
- isJavaIdentifierPart(int).
- isUnicodeIdentifierStart(int).
- isUnicodeIdentifierPart(int).
- isIdentifierIgnorable(int).

Java identifiers have rules specific to the Java language. Unicode identifiers are based on Unicode identifier properties. The two groups are related yet not identical.

Example checking code points:

```java
int latinLetter = 0x0041;
int combiningMark = 0x0301;
int dollar = 0x0024;

System.out.println(Character.isJavaIdentifierStart(latinLetter)); // true
System.out.println(Character.isJavaIdentifierPart(combiningMark));
System.out.println(Character.isJavaIdentifierStart(dollar)); // true
```

Do not write your own ASCII identifier checker like [A-Za-z_] if building tools that process source code or Unicode identifier names. At the same time, if wanting to validate identifiers strictly per a specific Java version, use the rules of the corresponding Java Language Specification; Unicode data in the JDK can change between versions.

## 9. Retrieving Unicode categories and properties

### 9.1. getType(int)

Character.getType(int) returns the general category of a code point as an int constant, such as UPPERCASE_LETTER, LOWERCASE_LETTER, DECIMAL_DIGIT_NUMBER, SPACE_SEPARATOR, or OTHER_PUNCTUATION.

```java
int codePoint = 0x1EA1; // ạ
int type = Character.getType(codePoint);

if (type == Character.LOWERCASE_LETTER) {
    System.out.println("Lowercase letter");
}
```

General categories are useful when needing finer-grained text classification than predicates like isLetter() or isDigit(). Category constants are classification values, not code points.

### 9.2. getDirectionality(int) and isMirrored(int)

Character.getDirectionality(int) returns the bidirectional directionality property of a code point, such as left-to-right, right-to-left, or Arabic number. Character.isMirrored(int) indicates whether the character belongs to the mirrored group in bidirectional text.

```java
int latinA = 0x0041;
int leftParenthesis = 0x0028;

System.out.println(Character.getDirectionality(latinA));
System.out.println(Character.isMirrored(leftParenthesis));
```

These APIs provide Unicode properties so text processing or display tools can make appropriate decisions. They do not themselves implement the Bidirectional Algorithm, shaping, or rendering. User interfaces should use a text engine with Unicode bidi support.

## 10. Calling int overloads properly when iterating a String

To classify an entire string, first retrieve the code point with String.codePointAt(index), then call the Character method accepting int. Finally increment the index by Character.charCount(codePoint):

```java
String text = "A\uD83D\uDE00\u0665";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    if (Character.isLetter(codePoint)) {
        System.out.println("letter");
    } else if (Character.isDigit(codePoint)) {
        System.out.println("digit");
    } else {
        System.out.printf("other U+%X%n", codePoint);
    }

    index += Character.charCount(codePoint);
}
```

This loop processes the supplementary emoji in a single pass instead of calling predicates twice on the two surrogates. If the string contains unpaired surrogates, codePointAt() returns the lone surrogate value and charCount() returns 1; the application must validate the string separately if valid Unicode scalar values are required.

Since Java 8, String.codePoints() and IntStream can be used to process by code point. The core codePointAt() together with Character.charCount() exists since Java 5 and is suitable for Java 5 compatible source code.

## 11. Unicode scope depends on the JDK version

Character predicates and properties are based on the Unicode data built into the running JDK version. When Unicode adds characters or changes character properties, a newer JDK may classify some code points differently from an older JDK.

This matters for:

- Checking Unicode identifiers.
- Validating letters and digits in international data.
- Text normalization and classification.
- Testing results across environments running different JDK versions.

If business requirements depend on a specific Unicode version, explicitly specify the Unicode data version and test on the target runtime. Do not assume all JDKs share the exact same set of Unicode properties.

## 12. Limitations of the Character API

- Character classifies a single code point; it does not recognize an entire grapheme cluster.
- toUpperCase(int) and toLowerCase(int) are simple mappings for a single code point, not substitutes for whole-string casing.
- Predicates such as isLetter(int) do not validate that an entire string is a valid name per business rules.
- isWhitespace(int) and isSpaceChar(int) have different definitions.
- getNumericValue(int) recognizes Unicode numeric values more broadly than decimal digits; it is not a number parser.
- getDirectionality(int) and isMirrored(int) do not replace a bidirectional text rendering engine.
- String indexes are still measured in UTF-16 code units; retrieving code points requires code point APIs.

## 13. Common mistakes

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Calling isLetter(charAt(i)) on every string | A supplementary code point is split into two surrogates | Use codePointAt() then call isLetter(int) |
| Thinking every int overload accepts a code point | forDigit(int, int) accepts digit value and radix | Read the meaning of each parameter and return type |
| Accepting only ASCII digits using isDigit(int) | isDigit supports Unicode decimal digits | Use explicit ASCII checks if the protocol requires ASCII |
| Using getNumericValue() to validate numeric syntax | Unicode numeric values are broader than business numeric grammar | Write a parser per the specified format |
| Using toUpperCase(int) for language-specific casing | Character does not accept Locale and only maps one code point | Use String.toUpperCase(Locale) |
| Treating isWhitespace() and isSpaceChar() as identical | The two predicates have different character sets | Choose the predicate matching the intended meaning |
| Checking identifiers manually with ASCII | Java/Unicode identifiers have a broader scope | Use the appropriate identifier predicates |
| Assuming Unicode categories never change between JDKs | Unicode dataset depends on the runtime | Pin the JDK or specify Unicode version when needed |
| Thinking getDirectionality() lays out text automatically | The method only returns the bidi property | Use a display engine supporting Unicode bidi |

## 14. Self-check exercises

1. Why can Character.isLetter(int) classify supplementary code points whereas isLetter(char) cannot receive both halves of a surrogate pair?
2. Iterate the string A + surrogate pair U+1F600 + B and print each code point as U+XXXX.
3. Compare isDigit(int) with checking the ASCII character range '0' to '9'.
4. Use Character.digit() to convert letter A in radix 16 and an Arabic-Indic digit in radix 10.
5. Explain the meanings of the -1 and -2 results from getNumericValue(int).
6. Why does forDigit(10, 16) return char a instead of accepting an input code point?
7. Compare isWhitespace(0x00A0) with isSpaceChar(0x00A0).
8. Use isJavaIdentifierStart() and isJavaIdentifierPart() to check the code points of a sample variable name.
9. Use getType(int) to distinguish lowercase letters from decimal digits.
10. When should String.toUpperCase(Locale) be used instead of Character.toUpperCase(int)?
11. Why can Unicode classification results differ between two JDK versions?
12. State the limitations of Character when handling grapheme clusters and displaying bidi text.

## 15. Principles for application in modern Java

- For general strings, extract code points using String.codePointAt() then call Character overloads accepting int.
- Increment offsets using Character.charCount() so surrogate pairs are not split.
- Use predicates for their exact purpose: isLetter, isDigit, isWhitespace, isSpaceChar, or identifier predicates.
- Distinguish digit(codePoint, radix) from getNumericValue(codePoint) and forDigit(digit, radix).
- Use Character.toUpperCase(int)/toLowerCase(int) for simple mapping of one code point; use String with Locale for whole-string casing.
- Use getType() and bidi properties when fine-grained classification is needed, without replacing parsers or rendering engines.
- Treat the JDK's Unicode data as part of the runtime environment; test if classification results must remain stable across versions.
- Validate lone surrogates and Unicode scalar values if data must meet strict interchange requirements.
- Use current Character APIs; do not rely on ASCII assumptions when Unicode processing is required.

## References

- [Java SE 25 API – Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html) — overloads accepting int code points, Unicode predicates, numeric values, case mapping, and general categories.
- [Java SE 25 API – String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html) — codePointAt(), codePointCount(), offsetByCodePoints(), and codePoints().
- [Java SE 25 API – Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html) — selecting locale for whole-string case conversion.
- [Unicode Standard – Unicode Character Database](https://www.unicode.org/reports/tr44/) — properties and general categories used to classify code points.
