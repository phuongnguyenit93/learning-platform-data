# String.codePointCount and String.offsetByCodePoints

Java represents `String` using UTF-16. Therefore, the index used by `length()`, `charAt()`, `substring()`, and many string APIs is a **UTF-16 code unit index**, not a Unicode code point position or the number of characters the user sees. For characters outside the Basic Multilingual Plane (BMP), one code point is encoded using two `char`s called a surrogate pair.

The two APIs `String.codePointCount(beginIndex, endIndex)` and `String.offsetByCodePoints(index, codePointOffset)` help count or move by Unicode code point instead of counting each UTF-16 code unit. They are very useful when processing multilingual text, emojis, length limits by code point, or slicing a segment by code point position. However, a code point is still not synonymous with a displayed character: accented letters with combining marks and emoji sequences can consist of multiple code points.

This lesson belongs to the **Unicode** chapter of the `JAVA_VERSION_JAVA5` module. The module systematizes Java 5 foundations still used in modern Java; the content focuses on API contracts, UTF-16 indexes, surrogates, index conversion, and limitations to know when processing Unicode text.

`String.codePointCount()` and `String.offsetByCodePoints()` exist since Java 5. `String.codePoints()` is a stream API added in Java 8; this is a current utility for iterating over code points.

## 1. Three units commonly confused

When processing text, three concepts must be distinguished:

| Unit | Meaning | Example |
| --- | --- | --- |
| UTF-16 code unit | A 16-bit unit stored in `char` | A BMP character usually occupies 1; an emoji outside the BMP occupies 2 |
| Unicode code point | A value in the Unicode code space from U+0000 to U+10FFFF | Emoji U+1F600 is 1 code point |
| Grapheme cluster | A unit close to a character that the user perceives when reading | `e` + combining acute accent can display as `é` |

Java `String.length()` returns the number of UTF-16 code units. It does not count code points or grapheme clusters.

Example:

```java
String text = "A😀B";

System.out.println(text.length()); // 4 UTF-16 code unit
System.out.println(text.codePointCount(0, text.length())); // 3 code point
```

The string has four code units: `A`, two code units forming the surrogate pair for the emoji, and `B`. Yet it has three code points.

## 2. Why does UTF-16 have surrogate pairs?

Unicode has code points greater than U+FFFF. UTF-16 represents:

- Code points in the BMP (U+0000 to U+FFFF, excluding the surrogate range) with one code unit.
- Code points outside the BMP with two code units: high surrogate and low surrogate.

For example, emoji U+1F600 is represented by the pair `\uD83D\uDE00`:

```java
String emoji = "\uD83D\uDE00";

System.out.println(emoji.length()); // 2
System.out.printf("U+%X%n", emoji.codePointAt(0)); // U+1F600
```

The two `char`s here are not two separate code points when they form a valid surrogate pair. Java's code point APIs recognize that pair and return a single `int` value.

## 3. `length()` differs from `codePointCount()`

`codePointCount(beginIndex, endIndex)` returns the number of Unicode code points in the segment with UTF-16 boundaries from `beginIndex` (inclusive) to `endIndex` (exclusive).

```java
String text = "A😀B";
int codeUnits = text.length();
int codePoints = text.codePointCount(0, text.length());

System.out.println(codeUnits); // 4
System.out.println(codePoints); // 3
```

The arguments `beginIndex` and `endIndex` are still indexes in UTF-16 code units. Only the result is the number of code points. Do not pass code-point indexes directly into these two parameters without converting them to UTF-16 indexes first.

## 4. Syntax and contract of `codePointCount()`

Signature:

```java
int codePointCount(int beginIndex, int endIndex)
```

Rules:

- `beginIndex` and `endIndex` are UTF-16 indexes.
- The range must satisfy `0 <= beginIndex <= endIndex <= length()`.
- The counting interval is half-open `[beginIndex, endIndex)`.
- A valid surrogate pair lying completely inside the segment is counted as one code point.
- The result is not the number of grapheme clusters or displayed characters.

If an endpoint falls in the middle of a surrogate pair, the requested segment does not contain the complete pair. A lone surrogate code unit in the range is counted as a separate code point value; the method does not validate that the entire string is well-formed UTF-16.

Out-of-range indexes throw `IndexOutOfBoundsException`.

## 5. Counting code points in a segment

A portion of a string can be counted without creating a substring:

```java
String text = "A😀BC";

int begin = 1;
int end = 3;
int count = text.codePointCount(begin, end);

System.out.println(count); // 1: surrogate pair của emoji
```

`begin` and `end` in the example are UTF-16 indexes. The segment `[1, 3)` encompasses both code units of the emoji, so the result is one code point.

If wanting to count code points in the trailing portion:

```java
int countFrom = text.codePointCount(2, text.length());
```

Here index 2 lies in the middle of the surrogate pair in the example. The segment starts at the low surrogate, so the low surrogate is counted separately. If the business goal is to count complete code points, choose boundaries that do not split surrogate pairs.

## 6. `offsetByCodePoints()` moves by code point

`offsetByCodePoints(index, codePointOffset)` returns a UTF-16 index after moving from `index` by the specified number of code points.

```java
String text = "A😀B";

int afterEmoji = text.offsetByCodePoints(0, 2);
System.out.println(afterEmoji); // 3: UTF-16 index trước B
```

From index 0:

1. Move past `A`: one code point, one code unit.
2. Move past the emoji: one code point, two code units.

Therefore, after two code points, the UTF-16 index is 3. The returned value is an index usable with `substring()`, `charAt()`, or APIs accepting UTF-16 indexes.

## 7. Syntax and bounds of `offsetByCodePoints()`

Signature:

```java
int offsetByCodePoints(int index, int codePointOffset)
```

Where:

- `index` is the initial UTF-16 index, within `[0, length()]`.
- `codePointOffset` is the number of code points to move; positive moves toward the end, negative moves toward the start.
- The result is the UTF-16 index at the position after moving.
- If it is not possible to move the full number of code points while staying within the string, the method throws `IndexOutOfBoundsException`.

The initial index can be a position in the middle of a surrogate pair. When needing to operate by code point as a complete character, start on a code point boundary to avoid interpreting a lone surrogate as an independent value.

## 8. Moving forward and backward

A positive offset moves toward the end of the string:

```java
String text = "A😀B";
int index = text.offsetByCodePoints(0, 2);
System.out.println(index); // 3
```

A negative offset moves toward the start:

```java
String text = "A😀B";
int index = text.offsetByCodePoints(text.length(), -2);
System.out.println(index); // 1: bắt đầu surrogate pair của emoji
```

The second example starts at the end of the string, moves backward past `B` and then past the emoji. The result is UTF-16 index 1, the position of the emoji's high surrogate.

If the offset exceeds the start or end of the string, the method throws `IndexOutOfBoundsException`; it does not automatically clamp to 0 or length.
## 9. Converting a code-point index to a UTF-16 index

If an interface or algorithm stores positions by code point, that position must be converted before calling APIs that accept UTF-16 indexes:

```java
String text = "A😀B";
int codePointIndex = 2; // Vị trí của B nếu đếm từ 0 theo code point.

int charIndex = text.offsetByCodePoints(0, codePointIndex);
char value = text.charAt(charIndex);

System.out.println(charIndex); // 3
System.out.println(value);     // B
```

`offsetByCodePoints(0, codePointIndex)` steps from the start of the string through the required number of code points and returns the UTF-16 index. For strings with surrogate pairs, the two indexing systems do not advance by the same amount.

If the code-point index comes from input, check that it lies in the range `[0, text.codePointCount(0, text.length())]` before converting. If it is out of bounds, the operation will throw `IndexOutOfBoundsException`.

## 10. Converting a UTF-16 index to the number of code points from the start

When you already have a valid UTF-16 index and want to know how many code points precede it:

```java
String text = "A😀B";
int charIndex = 3;

int codePointIndex = text.codePointCount(0, charIndex);
System.out.println(codePointIndex); // 2
```

The index must be a proper boundary if the goal is a position between complete code points. If the index lies in the middle of a surrogate pair, the counted segment only contains half of the pair; that surrogate code unit is counted separately.

Both conversions can be used together:

```java
int charIndex = text.offsetByCodePoints(0, codePointIndex);
int verifiedCodePointIndex = text.codePointCount(0, charIndex);
```

For an index within bounds and on a code point boundary, the round-trip value stays unchanged.

## 11. Slicing a string by code point position

`substring(beginIndex, endIndex)` accepts UTF-16 indexes. To slice by code-point index, convert both boundaries:

```java
String text = "A😀BC";
int startCodePoint = 1;
int endCodePoint = 3;

int startChar = text.offsetByCodePoints(0, startCodePoint);
int endChar = text.offsetByCodePoints(0, endCodePoint);

String part = text.substring(startChar, endChar);
System.out.println(part); // 😀B
```

The code point range also uses the half-open convention `[startCodePoint, endCodePoint)`. Converting both boundaries helps avoid splitting a valid surrogate pair in half.

If only wanting to take a number of code points from a starting position:

```java
int startChar = text.offsetByCodePoints(0, startCodePoint);
int endChar = text.offsetByCodePoints(startChar, count);
String part = text.substring(startChar, endChar);
```

Validate start and count according to business rules before calling. If it cannot move the full number of code points, `offsetByCodePoints()` will report index out of bounds.

## 12. Combining with `codePointAt()` and `codePointBefore()`

`codePointAt(index)` reads the code point starting at the UTF-16 index. `codePointBefore(index)` reads the code point immediately preceding index:

```java
String text = "A😀B";

int emoji = text.codePointAt(1);
int emojiBeforeB = text.codePointBefore(3);

System.out.printf("U+%X%n", emoji);        // U+1F600
System.out.printf("U+%X%n", emojiBeforeB); // U+1F600
```

Both methods accept indexes in UTF-16. `codePointAt(1)` receives the emoji's high surrogate and recognizes the following low surrogate; `codePointBefore(3)` recognizes the pair lying immediately before index 3.

When iterating backward:

```java
String text = "A😀B";

for (int i = text.length(); i > 0;) {
    int codePoint = text.codePointBefore(i);
    System.out.println(Character.toChars(codePoint));
    i -= Character.charCount(codePoint);
}
```

`Character.charCount(codePoint)` returns 1 or 2, indicating how many UTF-16 code units to step back.

## 13. `String.codePoints()` differs from `String.chars()`

Java provides two easily confused streams:

| API | Elements of IntStream |
| --- | --- |
| `String.chars()` | UTF-16 code units zero-extended to int |
| `String.codePoints()` | Unicode code points; valid surrogate pairs are combined into one int |

Example:

```java
String text = "A😀B";

System.out.println(text.chars().count());      // 4
System.out.println(text.codePoints().count()); // 3
```

If processing by code point is needed, use `codePoints()`:

```java
String text = "A😀B";
text.codePoints().forEach(cp ->
    System.out.printf("U+%X%n", cp)
);
```

Do not use `chars()` and assume each element is a Unicode code point. For supplementary characters, the chars stream emits two separate surrogate values.

## 14. Lone surrogates and incomplete UTF-16 strings

A Java `String` can contain a UTF-16 code unit that is an unpaired surrogate, such as a high surrogate standing alone. Such a string is not well-formed UTF-16, yet Java can still store it.

Code point APIs do not automatically validate the entire string:

- Valid surrogate pairs are recognized as one code point.
- Lone surrogates are processed as separate values when counting or iterating.
- `codePointCount()` does not automatically fix, remove, or normalize bad surrogates.
- `offsetByCodePoints()` moves according to the corresponding counting behavior; it does not guarantee every returned boundary is a grapheme or displayed character.

If data comes from an untrusted source or a protocol requires valid Unicode scalar values, validate UTF-16 before storing, processing, or encoding. Do not equate a `String` being accepted by Java with that string being valid under all text interchange standards.

## 15. Code points are not grapheme clusters

A code point can represent a symbol, yet a displayed character can consist of multiple code points. For example, the letter `é` can be represented in two canonically equivalent ways:

```java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.codePointCount(0, composed.length()));    // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
```

Two strings can look identical yet have different numbers of code points. An emoji with skin tone, variation selector, or ZWJ sequence can also consist of multiple code points yet be displayed as one grapheme cluster.

Therefore:

- Use `codePointCount()` when the requirement is genuinely the number of Unicode code points.
- Do not use it to count the number of characters the user sees.
- If needing to limit/slice by grapheme cluster, use an appropriate grapheme segmentation algorithm, such as `BreakIterator.getCharacterInstance(locale)` or regex `\X` on JDKs supporting extended grapheme clusters.

Choose the segmentation approach according to the language requirements and Unicode version the product needs to support.

## 16. Unicode normalization is a separate issue

Two strings can be textually equivalent yet have different code point representations. For example, `é` can be one precomposed code point U+00E9 or two code points `e` + U+0301. `codePointCount()` counts the existing representation; it does not automatically normalize.

Java provides `Normalizer` to normalize according to Unicode forms such as NFC and NFD:

```java
import java.text.Normalizer;

String decomposed = "e\u0301";
String normalized = Normalizer.normalize(
    decomposed,
    Normalizer.Form.NFC
);

System.out.println(normalized.codePointCount(0, normalized.length())); // 1
```

Only normalize when the data contract requires comparing or storing text in canonical form. Do not arbitrarily normalize every string, especially when data is passwords, tokens, digitally signed data, or identifiers with specific rules.

## 17. Checking code points and Unicode scalar values

`Character.isValidCodePoint(int)` checks whether an integer lies in the Unicode code point range:

```java
int codePoint = 0x1F600;
if (Character.isValidCodePoint(codePoint)) {
    String value = new String(Character.toChars(codePoint));
}
```

If the protocol requires Unicode scalar values, add a condition excluding the surrogate range U+D800 to U+DFFF. The surrogate range is reserved for UTF-16 pair encoding, not independent scalar values:

```java
static boolean isUnicodeScalarValue(int codePoint) {
    return Character.isValidCodePoint(codePoint)
        && (codePoint < Character.MIN_SURROGATE
            || codePoint > Character.MAX_SURROGATE);
}
```

`codePointCount()` and `offsetByCodePoints()` are string counting/moving APIs; they do not replace protocol validation. When receiving integer code points from outside, validate according to the exact data definition required by the application.

## 18. Utility example: getting a code point by index

A helper can accept a code-point index and return the code point value:

```java
static int codePointAtIndex(String text, int codePointIndex) {
    int total = text.codePointCount(0, text.length());
    if (codePointIndex < 0 || codePointIndex >= total) {
        throw new IndexOutOfBoundsException("codePointIndex out of range");
    }

    int charIndex = text.offsetByCodePoints(0, codePointIndex);
    return text.codePointAt(charIndex);
}
```

The helper validates the index by code point count, converts to a UTF-16 index, and then calls `codePointAt()`. The result is `int` because a supplementary code point cannot be represented by a single `char`.

If needing a String consisting of just that code point:

```java
int codePoint = codePointAtIndex("A😀B", 1);
String oneCodePoint = new String(Character.toChars(codePoint));
```

A single code point may still not correspond to a complete grapheme cluster; for example, extracting a combining mark alone can create an undesirable display string.

## 19. Utility example: extracting a segment by code-point range

Index conversion can be encapsulated into a helper:

```java
static String substringByCodePoints(
        String text, int startCodePoint, int endCodePoint) {
    int total = text.codePointCount(0, text.length());
    if (startCodePoint < 0
            || endCodePoint < startCodePoint
            || endCodePoint > total) {
        throw new IndexOutOfBoundsException("code point range out of bounds");
    }

    int startChar = text.offsetByCodePoints(0, startCodePoint);
    int endChar = text.offsetByCodePoints(0, endCodePoint);
    return text.substring(startChar, endChar);
}
```

Example:

```java
String text = "A😀BC";
String part = substringByCodePoints(text, 1, 3);
System.out.println(part); // 😀B
```

The helper makes clear that the input contract is code-point indexes. The underlying `String.substring()` API still accepts UTF-16 indexes, so conversion is mandatory.

## 20. Performance and appropriate usage

`codePointCount(begin, end)` and `offsetByCodePoints(index, offset)` may have to scan code units in the segment to identify surrogate pairs. Do not assume these two operations are always O(1).

Recommendations:

- If looping many times on the same string, avoid recomputing the total code point count in every iteration if the valid result can be kept.
- If iterating sequentially, use `codePoints()` or iterate with `codePointAt()` and `Character.charCount()` instead of repeatedly converting indexes from the start of the string.
- If only needing to check UTF-16 length for a Java API accepting char indexes, use `length()`.
- If needing limits by code point, use `codePointCount()`; if needing limits by displayed character, use grapheme segmentation.
- Measure performance on real data and JDK before adding custom caches or indexing structures.

Example of sequential iteration without recomputing offsets from the beginning:

```java
for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);
    process(codePoint);
    index += Character.charCount(codePoint);
}
```

## 21. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using `length()` as the number of code points | Supplementary characters are counted as two | Use `codePointCount(0, length())` |
| Passing code-point indexes to `substring()` | Slices at wrong position because substring takes UTF-16 indexes | Convert boundaries with `offsetByCodePoints()` |
| Thinking `codePointCount()` takes code-point indexes | Counts wrong segment or splits surrogate pairs | Remember both parameters are UTF-16 indexes |
| Thinking `offsetByCodePoints()` returns a code-point index | Misuses result with charAt/substring | The result is a UTF-16 index |
| Assuming code point is a displayed character | Miscounts accented letters and emoji sequences | Distinguish grapheme clusters |
| Using `chars()` when code points are needed | Surrogate pairs are split into two elements | Use `codePoints()` |
| Assuming APIs automatically fix lone surrogates | Invalid UTF-16 data persists | Validate strings per protocol requirements |
| Normalizing every string without a contract | Can alter data with exact/byte-level significance | Only normalize when business logic requires it |
| Using an index in the middle of a surrogate pair | Half of the pair is processed as a lone surrogate | Maintain indexes on code point boundaries |
| Calling an out-of-range offset expecting automatic clamping | Throws `IndexOutOfBoundsException` | Check index and offset beforehand |

## 22. Practice exercises

### Exercise 1: Counting code units and code points

```java
String text = "A😀B";
```

**Question:** What do `length()` and `codePointCount(0, text.length())` return?

**Answer:** length is 4 UTF-16 code units; codePointCount is 3 code points.

### Exercise 2: Finding the UTF-16 index of the third code point

```java
String text = "A😀B";
int index = text.offsetByCodePoints(0, 2);
```

**Answer:** index equals 3, which is the UTF-16 position before `B`.

### Exercise 3: Moving backward past an emoji

```java
String text = "A😀B";
int index = text.offsetByCodePoints(text.length(), -2);
```

**Answer:** index equals 1, the position of the emoji's high surrogate.

### Exercise 4: Slicing the middle two code points

For the string `"A😀BC"`, extract the code points at positions 1 and 2 (0-based index).

**Hint:** Convert boundaries 1 and 3 using `offsetByCodePoints(0, index)` then call `substring(start, end)`. The result is `"😀B"`.

### Exercise 5: Why does code point count differ from the number of visible characters?

The string `"e\u0301"` has two code points yet usually displays as one character.

**Answer:** `e` and combining acute accent are two code points in one grapheme cluster. `codePointCount()` counts code points, not grapheme segmentation.

## 23. Rules for application in modern Java

1. Remember Java String uses UTF-16 and every String API index is a UTF-16 code unit index.
2. Use `codePointCount(begin, end)` to count code points in a UTF-16 index range.
3. Use `offsetByCodePoints(index, offset)` to move by code point and receive back a UTF-16 index.
4. Convert code-point indexes to UTF-16 indexes before calling `charAt()`, `substring()`, or APIs accepting char indexes.
5. Keep boundaries on code point boundaries if operating on complete Unicode characters.
6. Use `codePointAt()`, `codePointBefore()`, `Character.charCount()`, or `String.codePoints()` to iterate supplementary characters properly.
7. Distinguish code points from grapheme clusters; do not use codePointCount as a displayed character counter.
8. Validate lone surrogates or Unicode scalar values when the data protocol requires valid UTF-16/Unicode.
9. Only normalize Unicode when the business contract specifies a canonical form.
10. Check ranges before moving; the API throws `IndexOutOfBoundsException` instead of clamping offsets automatically.

`String.codePointCount()` and `String.offsetByCodePoints()` bridge the gap between the UTF-16 indexes Java uses and how applications need to count/move by Unicode code point. By always remembering that their inputs and outputs are still UTF-16 indexes, while distinguishing code points from grapheme clusters, we can handle multilingual strings more accurately without splitting surrogate pairs in half.

## API References

- [String — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html)
- [Character — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html)
- [Normalizer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
- [BreakIterator — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html)
