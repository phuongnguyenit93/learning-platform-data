# Checking Letter and Digit Categories by Code Point

## 1. Why classify by code point?

Java text is stored using UTF-16. A `char` value is only a 16-bit code unit; it does not always represent a complete Unicode character. Characters in the Basic Multilingual Plane (BMP) usually use one `char`, whereas characters outside the BMP are represented by a surrogate pair consisting of two `char`s.

If using overloads accepting `char` such as `Character.isLetter(char)` or `Character.isDigit(char)` to iterate through each UTF-16 unit, the program may fail to properly recognize letters or digits outside the BMP.

Java provides overloads accepting `int codePoint`:

- `Character.isLetter(int)` checks whether a code point belongs to the Unicode letter group.
- `Character.isDigit(int)` checks whether a code point belongs to the Unicode decimal digit group.
- `Character.isLetterOrDigit(int)` checks whether a code point is a letter or a decimal digit.

Code-point overloads were introduced in Java 5 and remain the appropriate way to process Unicode text in modern Java.

## 2. Distinguishing char, code unit, and code point

Three concepts are often confused:

| Concept | Meaning | Common Java type |
|---|---|---|
| UTF-16 code unit | A 16-bit unit in a String representation | `char` |
| Unicode code point | Code value in the range U+0000 to U+10FFFF | `int` |
| Grapheme cluster | A text unit that the user usually perceives as one character | Does not correspond fixedly to one `char` or code point |

A code point belonging to the BMP can occupy one UTF-16 code unit. A code point outside the BMP occupies two code units (surrogate pair).

For example, Deseret letter U+10400 lies outside the BMP:

```java
int codePoint = 0x10400;
String text = new String(Character.toChars(codePoint));

System.out.println(text.length());                    // 2 code unit
System.out.println(text.codePointCount(0, text.length())); // 1 code point
System.out.println(Character.isLetter(codePoint));    // true
```

Therefore, `String.length()` counts UTF-16 code units, not the number of code points and also not the number of user-visible characters.

## 3. Character.isLetter(int): recognizing Unicode letters

`Character.isLetter(int codePoint)` returns `true` when the code point belongs to one of the Unicode general categories:

- `UPPERCASE_LETTER` (Lu)
- `LOWERCASE_LETTER` (Ll)
- `TITLECASE_LETTER` (Lt)
- `MODIFIER_LETTER` (Lm)
- `OTHER_LETTER` (Lo)

This group includes letters of many scripts such as Latin, Greek, Cyrillic, Arabic, Devanagari, Han, and many others.

```java
int latin = 'A';
int vietnamese = 0x1EBF; // ế
int han = 0x4E2D;         // 中

System.out.println(Character.isLetter(latin));      // true
System.out.println(Character.isLetter(vietnamese)); // true
System.out.println(Character.isLetter(han));        // true
```

The method does not check whether a character belongs to the alphabet of a specific language. It classifies according to the Unicode properties of the code point.

## 4. Character.isDigit(int): Unicode decimal digits

`Character.isDigit(int codePoint)` checks whether a code point has general category `DECIMAL_DIGIT_NUMBER` (Nd).

It recognizes decimal digits in many scripts, not just the ASCII characters `0` to `9`.

```java
int asciiFive = '5';
int arabicIndicFive = 0x0665;
int devanagariFive = 0x096B;
int fullwidthFive = 0xFF15;

System.out.println(Character.isDigit(asciiFive));       // true
System.out.println(Character.isDigit(arabicIndicFive)); // true
System.out.println(Character.isDigit(devanagariFive));  // true
System.out.println(Character.isDigit(fullwidthFive));   // true
```

This is useful when an application handles user text containing digits in local scripts. If a protocol requires exact ASCII digits, check the range `'0'` to `'9'` instead of using `isDigit`.

## 5. Character.isLetterOrDigit(int): combining letters and digits

`Character.isLetterOrDigit(int codePoint)` is equivalent to checking whether a code point is a letter or a decimal digit:

```java
boolean accepted = Character.isLetter(codePoint)
        || Character.isDigit(codePoint);
```

It can be used to check each code point in a simple string:

```java
String value = "Java2026";

boolean allLettersOrDigits = value.codePoints()
        .allMatch(Character::isLetterOrDigit);

System.out.println(allLettersOrDigits); // true
```

Note: `allMatch` returns true for an empty stream. If an empty string is invalid, check `isEmpty()` as in the validator example later.

This method does not automatically accept underscores, hyphens, spaces, periods, or punctuation. If business rules permit those characters, add explicit conditions.

## 6. Why shouldn't you iterate a String by char when classifying?

The following iteration only checks each code unit:

```java
String text = new String(Character.toChars(0x10400));

for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    System.out.println(Character.isLetter(ch));
}
```

With characters outside the BMP, the loop sees the high surrogate and low surrogate separately. These two code units are not independent letters, so the overload accepting `char` cannot classify the original code point completely.

Use `codePointAt` and increment offset by `Character.charCount`:

```java
String text = new String(Character.toChars(0x10400));

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);

    System.out.println(Character.isLetter(codePoint));

    offset += Character.charCount(codePoint);
}
```

Each iteration processes one code point. `charCount` returns 1 for BMP code points and 2 for code points outside the BMP.

## 7. Iterating with String.codePoints()

Since Java 8, `String.codePoints()` provides an `IntStream` containing the code points of the string. This is a concise way to filter, count, or check classification.

```java
String text = "A中5";

long letters = text.codePoints()
        .filter(Character::isLetter)
        .count();

long digits = text.codePoints()
        .filter(Character::isDigit)
        .count();

System.out.println(letters); // 2
System.out.println(digits);  // 1
```

The method references point to the overloads accepting `int` because `IntStream` emits values of type int.

If compatibility with Java 5 through Java 7 is required, use the `codePointAt` and `charCount` loop in the previous section. Do not use `String.codePoints()` in source code that must compile with a JDK prior to Java 8.

## 8. Counting letters, digits, and remaining characters

A single code point pass can classify an entire string:

```java
String text = "Java 5 - Tiếng Việt 2026";

int letters = 0;
int digits = 0;
int others = 0;

for (int offset = 0; offset < text.length();) {
    int cp = text.codePointAt(offset);

    if (Character.isLetter(cp)) {
        letters++;
    } else if (Character.isDigit(cp)) {
        digits++;
    } else {
        others++;
    }

    offset += Character.charCount(cp);
}

System.out.println("letters=" + letters);
System.out.println("digits=" + digits);
System.out.println("others=" + others);
```

Spaces, hyphens, and punctuation are counted in `others`. Combining marks are also not counted as letters according to `isLetter`, even though they may display attached to the preceding letter.

If wanting to tally marks or whitespace separately, check `Character.getType(cp)` or the corresponding classification methods.

## 9. Character.getType(int): inspecting general categories

`Character.getType(int codePoint)` returns a constant representing the Unicode general category of the code point.

Some important categories:

| Constant | Unicode code | Meaning |
|---|---|---|
| `UPPERCASE_LETTER` | Lu | Uppercase letter |
| `LOWERCASE_LETTER` | Ll | Lowercase letter |
| `TITLECASE_LETTER` | Lt | Titlecase letter |
| `MODIFIER_LETTER` | Lm | Modifier letter |
| `OTHER_LETTER` | Lo | Other letter |
| `DECIMAL_DIGIT_NUMBER` | Nd | Decimal digit |
| `LETTER_NUMBER` | Nl | Letter-like number, e.g., numeral |
| `OTHER_NUMBER` | No | Other number, e.g., superscript |
| `NON_SPACING_MARK` | Mn | Non-spacing combining mark |
| `COMBINING_SPACING_MARK` | Mc | Spacing combining mark |
| `ENCLOSING_MARK` | Me | Enclosing combining mark |

Example:

```java
int cp = 0x0665;

int type = Character.getType(cp);

System.out.println(type == Character.DECIMAL_DIGIT_NUMBER); // true
System.out.println(Character.isDigit(cp));                  // true
```

Use `getType` when needing more detailed rules than `isLetter` or `isDigit`, such as additionally accepting combining marks in a text field.

## 10. isDigit does not mean every character carrying a numeric value

Unicode has many categories of characters related to numbers. `Character.isDigit` only recognizes the decimal digit group Nd.

For example:

- ASCII digit `7` belongs to Nd and is recognized by `isDigit`.
- Arabic-Indic digits belong to Nd and are recognized.
- Roman numerals like Ⅷ have category Letter Number (Nl), not Nd.
- Superscripts like ² have category Other Number (No), not Nd.

```java
int decimalSeven = '7';
int romanEight = 0x2167;
int superscriptTwo = 0x00B2;

System.out.println(Character.isDigit(decimalSeven));   // true
System.out.println(Character.isDigit(romanEight));     // false
System.out.println(Character.isDigit(superscriptTwo)); // false

System.out.println(Character.getType(romanEight)
        == Character.LETTER_NUMBER); // true
System.out.println(Character.getType(superscriptTwo)
        == Character.OTHER_NUMBER);  // true
```

If the business requirement is decimal digits for numeric entry, `isDigit` is more suitable than accepting every character with numerical meaning. If other numeral forms are needed, define separate rules.

## 11. Converting Unicode digits into numeric values

`Character.isDigit` only answers true/false. When needing the numeric value, use `Character.digit(int codePoint, int radix)`.

With radix 10, Unicode decimal digits are mapped to values from 0 to 9:

```java
int arabicIndicFive = 0x0665;

int value = Character.digit(arabicIndicFive, 10);

System.out.println(value); // 5
```

If the code point is not a valid digit in the radix, the method returns -1.

`Character.digit` also supports Latin letters for radixes greater than 10, such as A to Z for bases 16 to 36. Therefore, if the rule only accepts Unicode decimal digits, use radix 10 and check the result.

## 12. Accepting Unicode digits or only ASCII?

This is a business and protocol decision, not an absolute right/wrong choice.

| Context | Appropriate check |
|---|---|
| Multilingual user text | `Character.isDigit(int)` |
| Unicode decimal digit needing conversion to number | `Character.digit(cp, 10)` |
| Protocol, identifier, or format allowing only ASCII | `cp >= '0' && cp <= '9'` |
| Hexadecimal | `Character.digit(cp, 16)` if wanting to support valid digits and letters |
| Machine code/fixed format requiring canonical form | Check the exact specified code point set |

Example accepting only ASCII:

```java
static boolean isAsciiDigit(int cp) {
    return cp >= '0' && cp <= '9';
}
```

Do not replace an ASCII check with `Character.isDigit` if the protocol specification requires exact ASCII bytes/characters. Conversely, do not reject Unicode digits in multilingual user interfaces if business rules permit them.

## 13. isLetter differs from isAlphabetic

`Character.isLetter(int)` classifies by letter general categories (Lu, Ll, Lt, Lm, Lo).

`Character.isAlphabetic(int)` checks the Unicode `Alphabetic` property. This property is broader than the Letter general category group and can include some code points that are alphabetic yet do not have category L.

Therefore, the two methods are not completely equivalent:

```java
int codePoint = 'A';

boolean letterCategory = Character.isLetter(codePoint);
boolean alphabeticProperty = Character.isAlphabetic(codePoint);
```

Choose according to the meaning of the rule:

- Use `isLetter` when needing the exact Unicode Letter group.
- Use `isAlphabetic` when business logic wants the broader Alphabetic property.
- Do not substitute one method for the other without checking the impact on combining marks and special characters.

`isAlphabetic` exists since Java 7. If code must run on Java 5 or 6, use APIs available in the target version or raise the JDK baseline.

## 14. Iterating code points using codePointAt and charCount

This is a Java 5 compatible pattern, suitable when needing to classify code points without using Streams:

```java
static void inspect(String text) {
    for (int offset = 0; offset < text.length();) {
        int cp = text.codePointAt(offset);

        if (Character.isLetter(cp)) {
            System.out.println("LETTER: U+" + Integer.toHexString(cp));
        } else if (Character.isDigit(cp)) {
            System.out.println("DIGIT: U+" + Integer.toHexString(cp));
        } else {
            System.out.println("OTHER: U+" + Integer.toHexString(cp));
        }

        offset += Character.charCount(cp);
    }
}
```

`offset` is a UTF-16 code unit index, not a code point index. `codePointAt(offset)` reads one code point from that position; `charCount(cp)` indicates whether to advance 1 or 2 code units.

Do not increment offset by a fixed 1 when iterating by code point. Doing so will cause supplementary characters to be split into two separate surrogates.

## 15. codePointAt uses UTF-16 indexes

`String.codePointAt(int index)` accepts an index in char units (UTF-16 code units), not code point order.

Example:

```java
String text = "A" + new String(Character.toChars(0x10400)) + "B";

int first = text.codePointAt(0);
int supplementary = text.codePointAt(1);
int last = text.codePointAt(3);

System.out.println(first);          // U+0041
System.out.println(supplementary);  // U+10400
System.out.println(last);           // U+0042
```

Code point U+10400 occupies two code units, so the letter B lies at offset 3, not offset 2.

If needing to convert from a code point index to a UTF-16 offset, use `String.offsetByCodePoints`. Do not assume an index in a String always equals the number of preceding Unicode characters.

## 16. codePoints() and IntStream in modern Java

Since Java 8, `String.codePoints()` helps write concise classification logic:

```java
String input = "A中" + new String(Character.toChars(0x10400)) + "42";

input.codePoints()
        .filter(Character::isLetter)
        .forEach(cp -> System.out.printf("U+%04X%n", cp));
```

The result includes code points belonging to the Letter group, including supplementary letters if present.

Statistics can be computed:

```java
long letterCount = input.codePoints()
        .filter(Character::isLetter)
        .count();

long digitCount = input.codePoints()
        .filter(Character::isDigit)
        .count();
```

The stream does not automatically normalize Unicode and does not merge multiple code points into grapheme clusters. It only processes code points in sequence within the string.

## 17. Combining marks are not always letters

A displayed letter can consist of a base letter and one or more combining marks. For example, Vietnamese can be represented in:

- Precomposed form: a single code point for the accented letter.
- Decomposed form: a base letter plus combining marks.

```java
String precomposed = new String(
        Character.toChars(0x1EBF)); // ế

String decomposed = new String(
        new int[] { 0x0065, 0x0302, 0x0301 }, 0, 3); // e + dấu

System.out.println(precomposed.codePointCount(
        0, precomposed.length())); // 1

System.out.println(decomposed.codePointCount(
        0, decomposed.length()));  // 3
```

In decomposed form, the letter e code point is recognized by `isLetter`; combining marks typically have category Mark, so `isLetterOrDigit` returns false for them.

If a validator only accepts `isLetterOrDigit` for each code point, an accented name in decomposed form may be rejected even though it displays identically to the precomposed form.

## 18. Identifying combining marks with getType

When rules permit combining marks after a base letter, also check the three Mark categories:

- `NON_SPACING_MARK` (Mn)
- `COMBINING_SPACING_MARK` (Mc)
- `ENCLOSING_MARK` (Me)

Example helper:

```java
static boolean isMark(int cp) {
    int type = Character.getType(cp);

    return type == Character.NON_SPACING_MARK
            || type == Character.COMBINING_SPACING_MARK
            || type == Character.ENCLOSING_MARK;
}
```

This is only the classification step. Validator rules must also determine whether a mark is permitted in that position, whether a base letter is required before it, and whether consecutive marks are allowed.

Do not allow every mark in every position just because they appear in Unicode text. Define the grammar of the data field.

## 19. Normalizing Unicode before comparing or validating

`java.text.Normalizer` provides Unicode normalization forms. NFC is commonly used to convert canonically equivalent sequences into precomposed form when possible.

`Normalizer` is a standard API since Java 6 and remains used in modern Java.

```java
import java.text.Normalizer;

String precomposed = new String(Character.toChars(0x1EBF));
String decomposed = new String(
        new int[] { 0x0065, 0x0302, 0x0301 }, 0, 3);

String normalized = Normalizer.normalize(
        decomposed,
        Normalizer.Form.NFC);

System.out.println(normalized.equals(precomposed)); // true
```

Normalization helps handle canonically equivalent representations, yet does not replace code point iteration:

- After normalization, a string can still contain multiple code points.
- Not all visually identical strings are canonically equivalent.
- Normalization does not turn every symbol into a letter or digit.
- Storage, comparison, and display policies must be consistent across components.

If data must preserve its original representation, do not overwrite the input string solely for validation. A separate normalized copy can be created for comparison or validation purposes.

## 20. isLetterOrDigit is not the Java identifier rule

A Java identifier has broader rules than letters and digits:

- The first character uses the `Character.isJavaIdentifierStart` rule.
- Subsequent characters use `Character.isJavaIdentifierPart`.
- Some characters such as underscores or currency symbols may be accepted under identifier rules.
- Names matching keywords or certain restricted/contextual identifiers still have separate rules.

Example:

```java
public final class IdentifierShape {
    public static boolean isValid(String value) {
        if (value == null || value.isEmpty()) {
            return false;
        }

        int offset = 0;
        int cp = value.codePointAt(offset);
        if (!Character.isJavaIdentifierStart(cp)) {
            return false;
        }
        offset += Character.charCount(cp);

        while (offset < value.length()) {
            cp = value.codePointAt(offset);
            if (!Character.isJavaIdentifierPart(cp)) {
                return false;
            }
            offset += Character.charCount(cp);
        }

        return true;
    }

    public static void main(String[] args) {
        System.out.println(isValid("user_name")); // true
    }
}
```

The check above illustrates identifier shape by code point; it does not check keywords, restricted identifiers, or all Java language rules.

If the goal is to check Java variable names, use the corresponding identifier methods and additionally check keywords per the language version. Do not use `isLetterOrDigit` as a substitute.

## 21. Building a validator allowing only letters and digits

A basic validator can check every code point with `isLetterOrDigit`:

```java
static boolean isLettersAndDigitsOnly(String text) {
    if (text == null || text.isEmpty()) {
        return false;
    }

    for (int offset = 0; offset < text.length();) {
        int cp = text.codePointAt(offset);

        if (!Character.isLetterOrDigit(cp)) {
            return false;
        }

        offset += Character.charCount(cp);
    }

    return true;
}
```

This validator:

- Accepts Unicode letters.
- Accepts Unicode decimal digits.
- Rejects whitespace, punctuation, symbols, and standalone combining marks.
- Rejects empty strings per the policy chosen in the example.

If the data field must support accented names in decomposed form, normalize to NFC beforehand or extend the rule to allow valid marks after base letters. If hyphens or spaces are needed, add them as separate conditions.

## 22. Validator for base letters, digits, and combining marks

The following example illustrates a specific policy: the first code point must be a letter; thereafter letters, digits, and combining marks following a letter/mark sequence attached to that letter are permitted.

```java
static boolean isNameLike(String text) {
    if (text == null || text.isEmpty()) {
        return false;
    }

    int offset = 0;
    int first = text.codePointAt(offset);

    if (!Character.isLetter(first)) {
        return false;
    }

    boolean previousBaseIsLetter = true;
    offset += Character.charCount(first);

    while (offset < text.length()) {
        int cp = text.codePointAt(offset);

        if (Character.isLetter(cp)) {
            previousBaseIsLetter = true;
        } else if (Character.isDigit(cp)) {
            previousBaseIsLetter = false;
        } else if (isMark(cp) && previousBaseIsLetter) {
            // Mark gắn với chữ cái nền gần nhất.
        } else {
            return false;
        }

        offset += Character.charCount(cp);
    }

    return true;
}
```

This is an example illustrating a simple grammar, not a universal username ruleset. Depending on the product, spaces, apostrophes, hyphens, leading digits, or language-specific rules may need to be permitted.

Do not use this simple validator to determine identity, prevent name spoofing, or protect accounts. Those problems require specialized Unicode/security policies.

## 23. Code point classification is not synonymous with counting displayed characters

A grapheme cluster can consist of multiple code points. For example:

- A base letter plus combining marks.
- An emoji with a skin-tone modifier.
- A flag formed from two regional indicators.
- A family emoji formed from multiple emojis joined by a zero-width joiner.

`isLetter` and `isDigit` classify individual code points, not an entire grapheme cluster.

If the UI needs to limit the number of user-visible characters, do not use `String.length()` or the code point count as the display count. `BreakIterator.getCharacterInstance` can be used to iterate character boundaries per JDK rules, while testing with target emoji and language data.

Code point classification and grapheme segmentation are two different problems; choose the API according to the actual goal.

## 24. Character classification depends on the JDK's Unicode version

`Character` methods rely on Unicode property data built into the running Java version. When the JDK is upgraded and supports a newer Unicode version, some new code points may be classified differently compared to older JDKs.

Consequences:

- The same string may be recognized differently on runtimes with different Unicode databases.
- Do not assume all machines running the application yield the same results if using different JDK versions.
- For validation affecting stored data or protocols, define the runtime baseline and test when upgrading the JDK.
- If classification according to a fixed Unicode version is needed, a separate versioned Unicode library or dataset is required; the Character API uses the runtime's data.

The methods do not apply locale automatically. They classify code points according to Unicode data; uppercase/lowercase conversions can have separate locale-specific rules.

## 25. Cases to watch out for when iterating invalid data

A Java String can contain lone surrogates if created from invalid UTF-16 data. A valid surrogate pair is combined into a supplementary code point when using `codePointAt`; an unpaired surrogate is returned as a separate code unit value.

Surrogate values are not classified as letters or digits. If the application receives data from untrusted sources and requires valid Unicode scalar values, check separately for unpaired surrogates instead of relying solely on `isLetter` or `isDigit`.

It is also necessary to distinguish:

- `Character.isValidCodePoint` checks whether a value lies within the Unicode code point range.
- Checking a Unicode scalar value must also exclude the surrogate range U+D800 to U+DFFF.
- Checking a well-formed UTF-16 string requires verifying that a high surrogate always has a following low surrogate and a low surrogate does not appear alone.

Example checking whether a value is a Unicode scalar value:

```java
static boolean isUnicodeScalarValue(int cp) {
    return Character.isValidCodePoint(cp)
            && (cp < 0xD800 || cp > 0xDFFF);
}
```

`Character.isValidCodePoint` alone still returns true for values in the surrogate range; the second condition excludes them.

Example checking whether a String has balanced surrogate pairs:

```java
static boolean isWellFormedUtf16(String text) {
    for (int i = 0; i < text.length();) {
        char ch = text.charAt(i);

        if (Character.isHighSurrogate(ch)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i += 2;
        } else if (Character.isLowSurrogate(ch)) {
            return false;
        } else {
            i++;
        }
    }

    return true;
}
```

This function checks UTF-16 surrogate structure. It does not validate all application rules or letter/digit content.

Letter/digit classification does not replace checking the validity of input encoding.

## 26. Practice exercises

**Context:** Build a validator for a user code field and a letter/digit statistics report in multilingual data. Data may contain Latin letters, Vietnamese, Han characters, Unicode digits, and supplementary characters.

### Exercise A — Basic classification

1. Check uppercase, lowercase, and letters from other scripts using `Character.isLetter(int)`.
2. Check ASCII, Arabic-Indic, and fullwidth digits using `Character.isDigit(int)`.
3. Compare with `Character.isLetterOrDigit(int)`.
4. Use `Character.getType(int)` to inspect general categories.
5. Explain why Roman numerals are not decimal digits.

### Exercise B — Supplementary code points

1. Create a String from `Character.toChars(0x10400)`.
2. Compare `length()` and `codePointCount()`.
3. Call the char overload and the int overload.
4. Iterate using `codePointAt` and `charCount`.
5. Iterate again using `String.codePoints()` if using Java 8 or later.

### Exercise C — Digits and protocols

1. Write a function accepting all Unicode decimal digits.
2. Convert digits to values using `Character.digit(cp, 10)`.
3. Write a function accepting only ASCII 0–9.
4. Test Arabic-Indic and fullwidth digits.
5. State clearly which rule fits the UI and which rule fits an ASCII protocol.

### Exercise D — Combining marks and normalization

1. Create Vietnamese strings in precomposed and decomposed forms.
2. Compare code point counts.
3. Classify each code point using isLetter and getType.
4. Normalize to NFC using `Normalizer`.
5. Design a validator allowing combining marks after base letters.

### Exercise E — Grapheme boundaries and identifiers

1. Compare isLetterOrDigit with isJavaIdentifierStart/Part.
2. Check names containing underscores.
3. Test a multi-code-point emoji sequence.
4. Use BreakIterator to inspect displayed character boundaries.
5. Explain why code point count is not the number of user-visible characters.

**Completion criteria:** able to classify code points using the Character API, iterate supplementary characters properly, distinguish Unicode decimal digits from ASCII digits, understand combining marks/normalization, and avoid confusing code points with grapheme clusters.

## 27. Key takeaways

- Use overloads accepting int to classify by code point: `Character.isLetter(int)`, `isDigit(int)`, and `isLetterOrDigit(int)`.
- `isLetter` recognizes the Letter general categories: Lu, Ll, Lt, Lm, and Lo.
- `isDigit` only recognizes the decimal digit category Nd, not every character with numeric meaning.
- Unicode digits can lie outside ASCII; use `Character.digit(cp, 10)` when needing to convert to numeric values.
- If a protocol only accepts ASCII, directly check code points in the range `'0'` to `'9'`.
- `String.length()` counts UTF-16 code units; `codePointCount()` counts code points.
- Iterate code points with `codePointAt(offset)` and increment offset by `Character.charCount(cp)`.
- `String.codePoints()` provides an IntStream since Java 8; use a code point loop for the Java 5–7 baseline.
- Combining marks do not belong to the Letter/Digit group even though they can display attached to a letter.
- NFC normalization handles canonical representation; it does not replace code point classification.
- `isLetterOrDigit` is not the Java identifier rule; use isJavaIdentifierStart/Part when needing to check identifiers.
- A code point is not synonymous with a grapheme cluster or displayed character.
- Classification results depend on the JDK's Unicode database; retest when upgrading the runtime.

### Standard references

- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html)
- [Java SE API — String.codePointAt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#codePointAt(int))
- [Java SE API — String.codePoints](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#codePoints())
- [Java SE API — String.codePointCount](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#codePointCount(int,int))
- [Java SE API — Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
- [Java SE API — BreakIterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html)
