# Iterating Strings by Code Point Without Splitting Surrogate Pairs

At the API level, String uses a UTF-16 indexing model: length(), charAt(), and substring() operate on UTF-16 code units. How the runtime stores data internally may vary across JDKs, yet the API's indexing contract remains the same. A char is a 16-bit code unit, not always a complete code point. Characters outside the BMP require two chars forming a surrogate pair.

Since Java 5, String and Character provide codePointAt(), codePointBefore(), codePointCount(), offsetByCodePoints(), and charCount() to iterate by code point without splitting valid surrogate pairs in half.

## 1. Distinguishing char, code unit, code point, and grapheme cluster

There are three layers of concepts to separate:

| Concept | Meaning | Related Java APIs |
| --- | --- | --- |
| UTF-16 code unit | A 16-bit unit stored in char | charAt(), length() |
| Unicode code point | A value in the Unicode code space, from U+0000 to U+10FFFF | codePointAt(), codePointCount() |
| Grapheme cluster | A text unit that the user usually perceives as one character | Needs handling according to Unicode segmentation rules |

Code points from U+0000 to U+FFFF lie in the BMP and are usually represented by one UTF-16 code unit. Code points from U+10000 upward require two code units:

- High surrogate lies in the range U+D800 to U+DBFF.
- Low surrogate lies in the range U+DC00 to U+DFFF.
- A high surrogate immediately before a low surrogate forms a pair representing a supplementary code point.

Example of a string containing the letter A, emoji U+1F600, and the letter B:

```java
String text = "A\uD83D\uDE00B";

System.out.println(text.length()); // 4 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
```

The two escapes \uD83D and \uDE00 are a surrogate pair, so the string has four code units yet only three code points.

## 2. Why can iterating with charAt() be wrong?

The following iteration passes through each UTF-16 code unit:

```java
String text = "A\uD83D\uDE00B";

for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    System.out.printf("U+%04X%n", (int) ch);
}
```

With the emoji in the example, the loop sees the high surrogate and low surrogate on two separate turns. If logic treats each char as a complete character, it can:

- Slice the string right in the middle of a surrogate pair.
- Count one supplementary character as two elements.
- Compare or classify the two halves instead of the full code point.
- Produce output containing unpaired surrogates when copying only half.

charAt() is still suitable when the problem genuinely works at the UTF-16 code unit level, such as inspecting a unit in an internal structure. When needing to process Unicode code points, use code point APIs.

## 3. Iterating forward using codePointAt() and charCount()

String.codePointAt(index) returns the code point starting at the UTF-16 index. If that position is a high surrogate and immediately followed by a low surrogate, the method combines them into one code point. If there is no valid pair, it returns the value of the code unit at that position.

Character.charCount(codePoint) returns the number of UTF-16 code units needed to represent the code point: 1 for values in the BMP and 2 for supplementary values.

Combine the two APIs to increment index by the exact number of code units:

```java
String text = "A\uD83D\uDE00B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.printf("U+%04X%n", codePoint);

    index += Character.charCount(codePoint);
}
```

The loop processes each code point once. The index variable is still a UTF-16 index, because String and substring() use the code unit indexing system. charCount() indicates whether to advance one or two units to reach the next code point.

### 3.1. Writing a helper to iterate code points

The forward iteration rule can be encapsulated for reuse:

```java
static void printCodePoints(String text) {
    for (int index = 0; index < text.length();) {
        int codePoint = text.codePointAt(index);
        printCodePoint(codePoint);
        index += Character.charCount(codePoint);
    }
}
```

The condition index < text.length() ensures codePointAt() is not called at an out-of-bounds position. If text can be null, check null at the method boundary or specify clearly that callers must pass a non-null string.

## 4. Iterating backward using codePointBefore()

When iterating from end to start, use String.codePointBefore(index). The parameter is the position immediately after the code point to read:

```java
String text = "A\uD83D\uDE00B";

for (int end = text.length(); end > 0;) {
    int codePoint = text.codePointBefore(end);

    System.out.printf("U+%04X%n", codePoint);

    end -= Character.charCount(codePoint);
}
```

If end is right after the low surrogate of a valid pair, codePointBefore() reads the whole pair and returns one code point. Then subtract charCount() to step back one or two code units.

Do not replace codePointBefore(end) with charAt(end - 1) if supplementary code points need to be handled; that approach only retrieves the last code unit of the pair.

## 5. Counting code points with codePointCount()

String.codePointCount(beginIndex, endIndex) counts the number of code points in the UTF-16 segment with indexes from beginIndex up to before endIndex:

```java
String text = "A\uD83D\uDE00B";

int codeUnits = text.length();
int codePoints = text.codePointCount(0, text.length());

System.out.println(codeUnits); // 4
System.out.println(codePoints); // 3
```

The range uses UTF-16 indexes, not code point ordinal numbers. This is important when calculating a subsegment or checking limits.

### 5.1. Counting within a segment

```java
String text = "X\uD83D\uDE00YZ";

int count = text.codePointCount(1, 3);
System.out.println(count); // 1
```

The segment [1, 3) encompasses both code units of the surrogate pair, so there is one code point. If the caller provides a boundary lying in the middle of a surrogate pair, the method counts the unpaired code unit within that range as a separate value. Therefore, when needing a segment by code point, compute boundaries with offsetByCodePoints() instead of manually adding numbers to UTF-16 indexes.

## 6. Finding boundaries using offsetByCodePoints()

String.offsetByCodePoints(index, codePointOffset) shifts from a UTF-16 index by a number of code points and returns the new UTF-16 index:

```java
String text = "A\uD83D\uDE00BC";

int endOfFirstTwoCodePoints =
        text.offsetByCodePoints(0, 2);

String firstTwo = text.substring(0, endOfFirstTwoCodePoints);
System.out.println(firstTwo); // A + emoji
```

Here 2 is the number of code points, while the return value is a UTF-16 index. Do not pass 2 directly to substring() if wanting the first two code points, because those two code points may occupy three code units.

The method also supports negative offsets to move backward:

```java
String text = "A\uD83D\uDE00BC";
int end = text.length();
int startOfLastTwo = text.offsetByCodePoints(end, -2);

String lastTwo = text.substring(startOfLastTwo, end);
```

index must lie in [0, length()]; if the target position goes outside the string or the initial index is invalid, the method throws IndexOutOfBoundsException.

To step across code points in the full sense, start from a code point boundary. If index points to the low surrogate in the middle of a pair, the method treats the remainder from that position according to the content at index; it does not look backward to the preceding high surrogate. Similarly, codePointBefore() only combines a pair when end lies immediately after the low surrogate. The forward/backward loops above always keep index/end on valid boundaries.

### 6.1. Slicing a string by number of code points

Example helper taking the first N code points:

```java
static String firstCodePoints(String text, int count) {
    if (count < 0) {
        throw new IllegalArgumentException("count must be non-negative");
    }

    int available = text.codePointCount(0, text.length());
    int actual = Math.min(count, available);
    int end = text.offsetByCodePoints(0, actual);
    return text.substring(0, end);
}
```

This helper does not cut between a valid surrogate pair. It assumes text is non-null; if the API needs to accept null, specify the result or exception in the method's contract.

## 7. Character APIs for checking and converting surrogates

The Character class provides functions to work directly with surrogates:

| API | Meaning |
| --- | --- |
| Character.isHighSurrogate(char) | Checks for a high surrogate |
| Character.isLowSurrogate(char) | Checks for a low surrogate |
| Character.isSurrogatePair(high, low) | Checks whether two chars form a valid pair |
| Character.toCodePoint(high, low) | Combines a surrogate pair into a code point |
| Character.charCount(codePoint) | Number of UTF-16 code units needed for the code point |
| Character.toChars(codePoint) | Converts a code point into one or two chars |

These APIs exist since Java 5 and remain a useful foundation when working with UTF-16.

Example checking a pair:

```java
char high = '\uD83D';
char low = '\uDE00';

if (Character.isSurrogatePair(high, low)) {
    int codePoint = Character.toCodePoint(high, low);
    System.out.printf("U+%X%n", codePoint);
}
```

Once you have a valid code point, you can create the corresponding code units:

```java
int codePoint = 0x1F600;
char[] pair = Character.toChars(codePoint);

String text = new String(pair);
```

toChars() throws IllegalArgumentException if the input is not a valid code point. It returns one char for BMP or two chars for supplementary code points.

## 8. Code point APIs do not automatically validate UTF-16 strings

A Java String can contain unpaired surrogates. For example:

```java
String malformed = "A\uD83DB";
int value = malformed.codePointAt(1);

System.out.printf("U+%04X%n", value);
```

If a high surrogate is not followed by a low surrogate, codePointAt() returns that surrogate code unit value. Similarly, a lone low surrogate is also returned as a single value. codePointCount() still counts each unpaired surrogate as one unit in the range.

This allows the APIs to iterate over any UTF-16 content without arbitrarily deleting data, yet does not prove the string is a valid sequence of Unicode scalar values. If the application needs to reject unpaired surrogates, validate separately.

### 8.1. Validating surrogate pairs

You can iterate and reject bad surrogates using Character.isHighSurrogate() and Character.isLowSurrogate():

```java
static void validateSurrogates(String text) {
    for (int i = 0; i < text.length(); i++) {
        char current = text.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                throw new IllegalArgumentException(
                        "Unpaired high surrogate at index " + i);
            }
            i++; // Bỏ qua low surrogate của cặp hợp lệ.
        } else if (Character.isLowSurrogate(current)) {
            throw new IllegalArgumentException(
                    "Unpaired low surrogate at index " + i);
        }
    }
}
```

This is a UTF-16 structural check, not a check of every business rule or protocol requirement. If input comes from a byte decoder, also configure an appropriate charset decoder to handle invalid byte sequences right at the decoding boundary.

## 9. Code points are not grapheme clusters

A code point can be a base character, combining mark, emoji component, or part of an emoji sequence. A grapheme cluster can consist of multiple code points:

- Letter e plus combining acute accent U+0301 can display as one letter é.
- Country flags are usually formed from two regional indicator code points.
- A family emoji can consist of multiple emoji code points joined by ZERO WIDTH JOINER (ZWJ).

Therefore:

- String.length() counts UTF-16 code units.
- codePointCount() counts code points.
- None of the methods above directly counts grapheme clusters as perceived by the user.

If the UI needs to limit displayed character count, slice text, or place cursors by grapheme, use a grapheme segmentation algorithm per Unicode Standard Annex #29 or an appropriate library. Code point iteration only guarantees not splitting valid surrogate pairs; it does not guarantee not splitting a grapheme cluster.

## 10. The codePoints() stream from Java 8

Since Java 8, String.codePoints() returns an IntStream containing the code points of the string:

```java
String text = "A\uD83D\uDE00B";

text.codePoints().forEach(codePoint ->
        System.out.printf("U+%04X%n", codePoint));
```

This is a concise approach when the application already uses the Stream API. The stream combines valid surrogate pairs into one code point; unpaired surrogates are passed through as single values, similar to other code point APIs.

codePoints() exists since Java 8, not in the Java 5 baseline. For code needing Java 5 compatibility, use the codePointAt() loop combined with Character.charCount().

Distinction:

| API | Returned elements | Available since |
| --- | --- | --- |
| String.chars() | IntStream of each UTF-16 code unit | Java 8 |
| String.codePoints() | IntStream of each Unicode code point | Java 8 |
| String.codePointAt(index) | One code point at the UTF-16 index | Java 5 |

Do not use chars() if the goal is one element per supplementary code point; chars() still emits two separate surrogate values.

## 11. Comprehensive example: safe iteration, counting, and slicing

The example below uses APIs available since Java 5:

```java
public final class UnicodeTraversal {

    public static void print(String text) {
        for (int index = 0; index < text.length();) {
            int codePoint = text.codePointAt(index);
            System.out.printf("U+%04X%n", codePoint);
            index += Character.charCount(codePoint);
        }
    }

    public static String prefix(String text, int codePointLimit) {
        if (codePointLimit < 0) {
            throw new IllegalArgumentException("negative limit");
        }

        int count = text.codePointCount(0, text.length());
        int selected = Math.min(codePointLimit, count);
        int end = text.offsetByCodePoints(0, selected);
        return text.substring(0, end);
    }

    public static void main(String[] args) {
        String text = "A\uD83D\uDE00B";
        print(text);
        System.out.println(prefix(text, 2));
    }
}
```

prefix(text, 2) takes the letter A and the emoji without splitting the surrogate pair in half. The example assumes text is non-null; in production APIs, clearly specify the null contract and input size limits.

## 12. Testing Unicode boundaries

Do not test only ASCII strings. Add data containing BMP, supplementary code points, combining marks, and malformed surrogates:

| Data | What to verify |
| --- | --- |
| "Java" | length() and codePointCount() both equal 4 |
| "A\uD83D\uDE00B" | 4 code units, 3 code points |
| A supplementary code point at start of string | Forward iteration increments index by 2 after first code point |
| Same string iterated backward | codePointBefore() returns exact code points in reverse order |
| "e\u0301" | 2 code points yet usually displays as one grapheme |
| Lone high surrogate | Code point API returns surrogate value; validator must reject |
| Lone low surrogate | Code point API returns surrogate value; validator must reject |

Example checking counts and prefix:

```java
String text = "A\uD83D\uDE00B";

if (text.length() != 4) {
    throw new AssertionError("Unexpected UTF-16 length");
}
if (text.codePointCount(0, text.length()) != 3) {
    throw new AssertionError("Unexpected code point count");
}

int boundary = text.offsetByCodePoints(0, 2);
String prefix = text.substring(0, boundary);
if (!"A\uD83D\uDE00".equals(prefix)) {
    throw new AssertionError("Prefix split a surrogate pair");
}
```

## 13. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Treating char as a complete Unicode character | Supplementary code point is split into two surrogates | Use codePointAt() and charCount() |
| Incrementing index by 1 after each code point | Next turn may read lone low surrogate | Increment by Character.charCount(codePoint) |
| Using charAt(length - 1) to get last character | May only retrieve low surrogate | Use codePointBefore(length) |
| Assuming codePointCount() accepts code point indexes | Passes wrong boundaries because parameters are UTF-16 indexes | Use offsetByCodePoints() to find indexes |
| Using code point count as substring index | Cuts wrongly or splits surrogate pair | Convert code point count to UTF-16 index |
| Assuming code point APIs validate UTF-16 | Unpaired surrogates are still returned as single values | Validate using isHighSurrogate()/isLowSurrogate() |
| Confusing code points with user-visible characters | Can cut combining sequences or ZWJ emojis | Use grapheme segmentation when UI requires it |
| Using String.chars() to iterate code points | Supplementary characters still become two elements | Use codePoints() from Java 8 or Java 5 loop |
| Using codePoints() lambda in Java 5 code | Incompatible with baseline | Use index loop and Character API |
| Testing only ASCII | Fails to catch surrogate bugs | Add supplementary, combining marks, and malformed surrogates |

## 14. Practice exercises

### Exercise 1 — Counting code units and code points

For the string "A\uD83D\uDE00B", what do length() and codePointCount(0, length()) return?

**Answer:** length() returns 4 UTF-16 code units; codePointCount() returns 3 code points.

### Exercise 2 — Iterating forward

Why does a code point loop need to increment the index by Character.charCount(codePoint)?

**Answer:** A code point can occupy one or two UTF-16 code units. charCount() helps move to the exact next boundary.

### Exercise 3 — Iterating backward

When wanting to read the last code point of a string, should charAt(length - 1) or codePointBefore(length) be used?

**Answer:** Use codePointBefore(length) to receive the full surrogate pair if the last code point lies outside the BMP.

### Exercise 4 — Slicing the first two code points

Why can't substring(0, 2) always be used to get the first two code points?

**Answer:** substring() takes UTF-16 indexes; the first two code points may occupy three code units. Compute end using offsetByCodePoints(0, 2).

### Exercise 5 — Malformed surrogates

What will codePointAt() do when encountering a high surrogate without a following low surrogate?

**Answer:** Returns that surrogate code unit value as a single value; does not automatically validate or remove it. If rejection is needed, validate surrogate pairs separately.

### Exercise 6 — Code points and graphemes

How many code points and how many grapheme clusters can the string e plus combining acute accent have?

**Answer:** Two code points, yet usually displayed as one grapheme cluster.

### Exercise 7 — Java 5 and Java 8

Can a module that must run on Java 5 use String.codePoints().forEach(...)?

**Answer:** No. codePoints() and the Stream API exist since Java 8. Use codePointAt() combined with Character.charCount() in a loop for Java 5 compatibility.

## Key takeaways

- String.length() and charAt() operate on UTF-16 code units; a code point outside the BMP occupies two chars.
- Iterate forward using codePointAt(index), then increment index by Character.charCount(codePoint).
- Iterate backward using codePointBefore(end), then decrement end by Character.charCount(codePoint).
- codePointCount(begin, end) accepts two UTF-16 indexes; offsetByCodePoints() safely converts a number of code points to a UTF-16 index.
- The APIs codePointAt, codePointBefore, codePointCount, offsetByCodePoints, and Character.charCount exist since Java 5.
- codePointAt() does not validate strings: unpaired surrogates are returned as single values; a separate validator is needed if the contract requires valid Unicode scalar values.
- Code point is not synonymous with grapheme cluster; the UI needs grapheme segmentation per Unicode rules when limiting or moving by user-visible characters.
- String.codePoints() exists since Java 8; Java 5 code uses a manual loop with the Character API.
- Test supplementary code points, combining marks, and unpaired surrogates, not just ASCII strings.
