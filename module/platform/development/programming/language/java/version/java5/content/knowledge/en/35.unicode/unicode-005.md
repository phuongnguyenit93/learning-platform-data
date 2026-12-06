# Character.isValidCodePoint, isSupplementaryCodePoint, and charCount

## 1. Three checks and calculations at the Unicode code point level

Java processes text using UTF-16. A `char` value is a 16-bit code unit; it does not always correspond to a complete Unicode character. Code points outside the Basic Multilingual Plane (BMP) require two `char`s forming a surrogate pair.

The `Character` class provides three foundational methods:

- `Character.isValidCodePoint(int)`: checks whether a numeric value lies within the Unicode code point range.
- `Character.isSupplementaryCodePoint(int)`: checks whether a code point belongs to the supplementary region.
- `Character.charCount(int)`: returns the number of UTF-16 code units needed to represent the code point according to Java rules.

These APIs exist since Java 5 and still apply in modern Java. They help write proper Unicode iteration loops, compute offsets, and build strings without assuming one code point always occupies one `char`.

## 2. Code unit, code point, and Unicode scalar value

Three concepts must be distinguished:

| Concept | Meaning |
| --- | --- |
| UTF-16 code unit | A 16-bit `char` value in a String |
| Unicode code point | A code value in the range U+0000 to U+10FFFF |
| Unicode scalar value | A code point not in the surrogate range U+D800 to U+DFFF |

A code point in the BMP typically uses one code unit. A supplementary code point uses two code units in the order high surrogate then low surrogate.

Surrogate code points lie within the numeric code point range, yet are not Unicode scalar values. This distinction is important because `isValidCodePoint` checks the numeric range, not whether a value is a scalar value suitable for interchanging well-formed Unicode text.

## 3. Code point value range

Unicode reserves the code point range from U+0000 to U+10FFFF, inclusive at both ends:

- Minimum value: `0x000000`.
- Maximum value: `0x10FFFF`.
- BMP: U+0000 to U+FFFF.
- Supplementary planes: U+10000 to U+10FFFF.
- Surrogate range: U+D800 to U+DFFF, located inside the BMP.

Example:

~~~java
int first = 0x0000;
int last = 0x10FFFF;
int negative = -1;
int tooLarge = 0x110000;

System.out.println(Character.isValidCodePoint(first));    // true
System.out.println(Character.isValidCodePoint(last));     // true
System.out.println(Character.isValidCodePoint(negative)); // false
System.out.println(Character.isValidCodePoint(tooLarge)); // false
~~~

This is a numeric range check. It does not assert that the code point is assigned to a character in a particular Unicode version, is printable, is permitted in a protocol, or satisfies business rules.

## 4. Character.isValidCodePoint(int)

The method:

~~~java
boolean valid = Character.isValidCodePoint(codePoint);
~~~

returns true when the value lies in the range from `Character.MIN_CODE_POINT` to `Character.MAX_CODE_POINT`, i.e., U+0000 to U+10FFFF.

It is useful when receiving an integer from an API, file, protocol, or calculation and needing to confirm the value lies in the code point range before converting to UTF-16.

Example:

~~~java
int codePoint = 0x1F600;

if (Character.isValidCodePoint(codePoint)) {
    String text = new String(Character.toChars(codePoint));
}
~~~

Do not use this check as a validator for an entire piece of text. It only checks a single integer; it does not check surrogate order in an existing String, normalization, control characters, or the application's allowed character policy.

## 5. Important note: surrogate code points still pass isValidCodePoint

Because the method checks the range U+0000..U+10FFFF, values in the surrogate range also return true:

~~~java
int highSurrogateValue = 0xD800;
int lowSurrogateValue = 0xDFFF;

System.out.println(Character.isValidCodePoint(highSurrogateValue)); // true
System.out.println(Character.isValidCodePoint(lowSurrogateValue));  // true
~~~

This does not mean U+D800 or U+DFFF are Unicode scalar values. They are code points reserved for the UTF-16 encoding mechanism and must not be encoded as independent characters in well-formed Unicode text.

If the application needs scalar values, additional checking must be done to exclude the U+D800..U+DFFF range. Do not interpret the name `isValidCodePoint` as "this value is definitely a valid text character for display".

## 6. Checking Unicode scalar values manually

Java does not provide a corresponding `Character.isValidScalarValue` method. A check can be built based on the code point range and surrogate range:

~~~java
static boolean isUnicodeScalarValue(int codePoint) {
    return Character.isValidCodePoint(codePoint)
            && (codePoint < Character.MIN_SURROGATE
                || codePoint > Character.MAX_SURROGATE);
}
~~~

Example:

~~~java
System.out.println(isUnicodeScalarValue(0x0041));   // true: A
System.out.println(isUnicodeScalarValue(0x1F600));  // true: supplementary
System.out.println(isUnicodeScalarValue(0xD800));   // false: surrogate
System.out.println(isUnicodeScalarValue(0x110000)); // false: ngoài miền
~~~

Use this check when your application's API receives an integer expected to be a Unicode scalar value, such as a code point field in input data or a custom encoder.

## 7. Character.isSupplementaryCodePoint(int)

A supplementary code point is a code point from U+10000 to U+10FFFF. The method:

~~~java
boolean supplementary =
        Character.isSupplementaryCodePoint(codePoint);
~~~

returns true if the value belongs to that range.

Example:

~~~java
System.out.println(Character.isSupplementaryCodePoint(0x0041));   // false
System.out.println(Character.isSupplementaryCodePoint(0xFFFF));   // false
System.out.println(Character.isSupplementaryCodePoint(0x10000));  // true
System.out.println(Character.isSupplementaryCodePoint(0x1F600));  // true
System.out.println(Character.isSupplementaryCodePoint(0x10FFFF)); // true
System.out.println(Character.isSupplementaryCodePoint(0x110000)); // false
~~~

This method classifies by numeric range. It does not check whether the code point is assigned, permitted in the application, or forms a separate grapheme cluster.

## 8. BMP and supplementary planes

The BMP is the basic plane, containing code points U+0000 to U+FFFF. The remaining planes lie in the supplementary region.

| Example | Code point | Number of UTF-16 code units |
| --- | --- | ---: |
| Letter A | U+0041 | 1 |
| Character U+20AC | U+20AC | 1 |
| Code point U+10000 | U+10000 | 2 |
| Emoji U+1F600 | U+1F600 | 2 |
| Upper limit U+10FFFF | U+10FFFF | 2 |

A BMP code point is represented by one `char`, including surrogate values if considering purely the code unit range. However, a lone surrogate is not a scalar value and is not a valid representation of a Unicode character.

## 9. Character.charCount(int)

`Character.charCount(codePoint)` returns the number of `char` values needed to represent the code point in UTF-16:

- Returns 1 if the value is outside the supplementary range.
- Returns 2 if the value is inside the supplementary range.

~~~java
int bmp = 0x0041;
int supplementary = 0x1F600;

System.out.println(Character.charCount(bmp));           // 1
System.out.println(Character.charCount(supplementary)); // 2
~~~

This method is very useful when advancing an offset across a String. After reading a code point with `codePointAt(offset)`, add `charCount(codePoint)` to move to the next code point.

## 10. charCount does not validate input

`charCount` is a UTF-16 length calculation, not a validator. Only use its result after validating the code point. For valid values, BMP needs 1 code unit and supplementary needs 2 code units. The API does not validate the input range, so do not rely on its result to conclude that an out-of-range integer can be represented as a character.

~~~java
System.out.println(Character.charCount(0x0041)); // 1
System.out.println(Character.charCount(0x1F600)); // 2
System.out.println(Character.charCount(0xD800)); // 1: BMP code point, nhưng không phải scalar
~~~

Do not use a result of 1 to infer that the input value is valid. Check `isValidCodePoint` first; if the contract requires scalar values, exclude the surrogate range as well.

~~~java
if (!isUnicodeScalarValue(codePoint)) {
    throw new IllegalArgumentException("Not a Unicode scalar value");
}

int utf16Units = Character.charCount(codePoint);
~~~

This is an important rule to avoid using a length calculation as if it were a data validation step.

## 11. Relationship among the three methods

The three methods have distinct roles:

| Method | Question answered | Does not answer |
| --- | --- | --- |
| `isValidCodePoint(cp)` | Is cp in U+0000..U+10FFFF? | Is it a scalar, assigned character, or permitted? |
| `isSupplementaryCodePoint(cp)` | Is cp in U+10000..U+10FFFF? | Is it a valid code point without additional checks? |
| `charCount(cp)` | How many chars are needed per BMP/supplementary rules? | Is cp valid or is it a scalar? |

Typically, the processing order for external data is:

1. Check the range with `isValidCodePoint`.
2. If scalar values are required, exclude the surrogate range.
3. Classify BMP/supplementary with `isSupplementaryCodePoint` if needed.
4. Use `charCount` to compute the offset step.
5. Use `Character.toChars` or `StringBuilder.appendCodePoint` to create UTF-16.

Not every piece of code needs to call all three. Choose the method according to the actual question of the algorithm.

## 12. Converting a code point to UTF-16 with Character.toChars

`Character.toChars(int)` converts a code point into a char array:

~~~java
int codePoint = 0x1F600;
char[] chars = Character.toChars(codePoint);

System.out.println(chars.length); // 2
String text = new String(chars);
System.out.println(text.codePointAt(0)); // 0x1F600
~~~

For a BMP code point, the array has one char; for a supplementary code point, the array has two chars forming a surrogate pair.

`toChars` checks the code point range and throws `IllegalArgumentException` if the value is out of range. If the application requires Unicode scalar values, surrogate code points must still be excluded before calling; the API's numeric range check does not replace the application's scalar policy.

## 13. Appending a code point to StringBuilder

`StringBuilder.appendCodePoint(int)` appends a code point using its corresponding UTF-16 representation:

~~~java
StringBuilder builder = new StringBuilder();

builder.appendCodePoint(0x0041);
builder.appendCodePoint(0x1F600);

String text = builder.toString();
System.out.println(text.codePointCount(0, text.length())); // 2
~~~

This method is more convenient than manually constructing a surrogate pair with bit shifts. It checks the code point range per Java's contract; if surrogate code points must be excluded for well-formed Unicode requirements, perform the scalar check before appending.

Use `appendCodePoint` when the algorithm is processing int values representing code points. Use `append(char)` when the data is actually a UTF-16 code unit, such as assembling a surrogate pair from an already validated protocol.

## 14. Iterating a String by code point

Do not increment offset by one unit using `offset++` if the goal is to iterate code points. Use `codePointAt` and `charCount`:

~~~java
String text = "A\uD83D\uDE00B";

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);

    System.out.printf("U+%04X, chars=%d%n",
            codePoint,
            Character.charCount(codePoint));

    offset += Character.charCount(codePoint);
}
~~~

With the well-formed string in the example, the loop reads A, U+1F600, and B. Offset advances 1, 2, or 1 code unit depending on the code point.

String APIs such as `codePointAt`, `codePointCount`, and `offsetByCodePoints` were added alongside Unicode code point support in Java 5. They help avoid splitting surrogate pairs in half when processing well-formed strings.

## 15. Calculating offset by number of code points

When needing to move a number of code points from the current position, use `String.offsetByCodePoints` instead of manually adding a char:

~~~java
String text = "A\uD83D\uDE00B";

int start = 0;
int afterTwoCodePoints = text.offsetByCodePoints(start, 2);

System.out.println(text.substring(start, afterTwoCodePoints)); // A😀
~~~

The method returns an offset measured in UTF-16 code units. The step count parameter is the number of code points, while the result is still a char index in the String.

If the offset lies in the middle of a surrogate pair, the behavior of iterating by code point must be considered per the API contract; keep offsets on code point boundaries when the algorithm processes well-formed text.

## 16. Code points are not grapheme clusters

The three methods in this lesson work at the code point and code unit count level. They do not determine the "displayed character" perceived by the user.

For example, the letter e and a combining acute accent can be two code points yet one grapheme cluster. A family emoji can consist of multiple code points joined by ZWJ. `charCount` is unaware of these relationships.

If the requirement is to count or slice displayed characters, grapheme segmentation is needed using an appropriate tool such as `BreakIterator` or ICU4J, while testing against the target Unicode version.

Do not use `codePointCount` as the number of displayed characters if text has combining sequences or emoji clusters.

## 17. Handling lone surrogates in a String

A Java String can contain an unpaired high surrogate or low surrogate. When `codePointAt` encounters an unpaired surrogate, that code unit value is returned as an int; iteration does not automatically fix malformed strings.

~~~java
String malformed = "\uD800";

int value = malformed.codePointAt(0);

System.out.printf("U+%04X%n", value); // U+D800
System.out.println(Character.isValidCodePoint(value)); // true
System.out.println(isUnicodeScalarValue(value));       // false
~~~

This example shows that three concepts cannot substitute for one another: a surrogate code unit, a code point range check, and a scalar value check.

If the input must be well-formed Unicode, validate surrogate pairs at the data ingestion boundary. Do not assume `isValidCodePoint` can validate an entire String.

## 18. Building a validation and append helper

A helper can encapsulate the scalar value policy and the append operation:

~~~java
static void appendScalar(StringBuilder target, int codePoint) {
    if (!isUnicodeScalarValue(codePoint)) {
        throw new IllegalArgumentException(
                "Invalid Unicode scalar value: " + codePoint);
    }

    target.appendCodePoint(codePoint);
}
~~~

This approach separates two responsibilities:

- `isUnicodeScalarValue` validates the range and excludes surrogates.
- `appendCodePoint` performs the conversion of the code point into UTF-16.

Do not repeat different checks scattered across the application. If multiple modules receive code points from outside, use a shared helper whose name clearly expresses the contract, and test boundary cases.

## 19. Edge cases to test

| Input | isValidCodePoint | isSupplementaryCodePoint | charCount | Notes |
| --- | --- | --- | ---: | --- |
| `-1` | false | false | Do not use | Out of range |
| `0x0000` | true | false | 1 | Start of range |
| `0xD800` | true | false | 1 | Surrogate, not a scalar |
| `0xDFFF` | true | false | 1 | Surrogate, not a scalar |
| `0xFFFF` | true | false | 1 | BMP |
| `0x10000` | true | true | 2 | Start of supplementary |
| `0x1F600` | true | true | 2 | Emoji example |
| `0x10FFFF` | true | true | 2 | End of range |
| `0x110000` | false | false | Do not use | Exceeds range |

The table also shows the need to separate validation from length calculation: do not call `charCount` to handle out-of-range values. Validate first and only then compute the number of code units.

## 20. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking isValidCodePoint excludes surrogates | Accepts values U+D800..U+DFFF as scalars | Check surrogate range additionally |
| Thinking isValidCodePoint checks assigned characters | Accepts unassigned or policy-disallowed code points | Check per specific data requirements |
| Using charCount as a validator | Out-of-range values can still return 1 | Call isValidCodePoint first |
| Thinking every code point occupies one char | Splits supplementary pairs in half | Use charCount to increment offset |
| Using isSupplementaryCodePoint instead of isValidCodePoint | Does not confirm full validity range | Check valid before processing |
| Unnecessarily combining surrogates with bit operations | Prone to high/low errors or overflow | Use Character.toChars/appendCodePoint |
| Using codePointCount to count displayed characters | Ignores grapheme clusters | Use grapheme segmentation |
| Assuming String is always well-formed UTF-16 | Overlooks lone surrogates | Validate at input boundaries when contract requires |
| Confusing code point offset with char index | substring slices wrong position | Use offsetByCodePoints and keep UTF-16 offsets clear |

## 21. Practice exercises

**Exercise 1 — Code point range.** Check -1, 0, 0xD800, 0xFFFF, 0x10000, 0x10FFFF, and 0x110000 with isValidCodePoint. Explain why surrogates still return true.

**Exercise 2 — Scalar value.** Write isUnicodeScalarValue using isValidCodePoint and MIN_SURROGATE/MAX_SURROGATE. Test values on both sides of the surrogate boundary.

**Exercise 3 — Supplementary.** Use isSupplementaryCodePoint for 0xFFFF, 0x10000, 0x1F600, and 0x10FFFF. Explain the transition threshold from one to two UTF-16 code units.

**Exercise 4 — charCount does not validate.** Call charCount with valid code points, surrogates, and out-of-range values. Demonstrate why one must validate before using the result.

**Exercise 5 — Iterating String.** Iterate a string with BMP and supplementary characters using codePointAt combined with charCount. Compare with a charAt loop incrementing by one unit.

**Exercise 6 — Building strings.** Use Character.toChars and StringBuilder.appendCodePoint to build a string from a list of int code points. Validate scalar values before appending.

**Exercise 7 — Offset.** Use offsetByCodePoints to take a substring containing the first two code points. Record the resulting UTF-16 offset and explain why it does not always equal 2.

**Exercise 8 — Malformed UTF-16.** Create a String with a lone high surrogate. Compare codePointAt, isValidCodePoint, and isUnicodeScalarValue; define a policy to reject or preserve the data.

## 22. Key takeaways

- `Character.isValidCodePoint` checks the numeric range U+0000..U+10FFFF; it does not check assigned characters, displayability, or permission policies.
- Surrogate code points U+D800..U+DFFF lie in the range accepted by isValidCodePoint, yet are not Unicode scalar values.
- If scalar values are needed, check isValidCodePoint and exclude `Character.MIN_SURROGATE` to `Character.MAX_SURROGATE`.
- `Character.isSupplementaryCodePoint` recognizes the range U+10000..U+10FFFF.
- `Character.charCount` is used to compute the number of UTF-16 code units for a valid code point: 1 for BMP and 2 for supplementary; it is not a validator.
- Use codePointAt combined with charCount to iterate a String by code point; use offsetByCodePoints when needing to shift by a number of code points.
- Use Character.toChars or StringBuilder.appendCodePoint to convert a code point into UTF-16.
- A code point is not a grapheme cluster; combining marks and emoji sequences can contain multiple code points.
- A String can contain lone surrogates; only validate well-formed UTF-16 when the data contract requires it.
- Separate validation, UTF-16 length calculation, and grapheme handling into distinct steps to avoid conflating semantics.
