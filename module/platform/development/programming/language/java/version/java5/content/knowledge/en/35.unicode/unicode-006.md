# Character.toChars and Character.toCodePoint

## 1. Converting between Unicode code points and UTF-16

In Java, the `char` type represents a 16-bit UTF-16 code unit. A code point in the Basic Multilingual Plane (BMP) is usually represented by one `char`; code points outside the BMP require a surrogate pair consisting of two `char`s.

Two methods of `Character` help convert between the two representations:

- `Character.toChars(int codePoint)` converts a code point into a UTF-16 `char[]` array.
- `Character.toCodePoint(char high, char low)` combines a high surrogate and a low surrogate into a code point value.

Both have been provided since Java 5 and remain standard APIs in modern Java. They are especially useful when handling emojis, mathematical symbols, historical characters, and other supplementary characters.

The important point is that a code point and a `char` unit are not the same concept. One cannot assume every code point fits in a single `char`. At the same time, `toCodePoint` only performs the combination based on the two values passed in; the caller must validate that they are a valid surrogate pair when data is untrusted.

This lesson belongs to the **Unicode** chapter of the `JAVA_VERSION_JAVA5` module. The content focuses on how to convert code points into UTF-16, combine surrogates, validate data, iterate strings, and avoid corrupting Unicode when processing content. Examples maintain Java 5 compatible syntax and only use code point APIs available since that version.

## 2. Three concepts to distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| UTF-16 code unit | A 16-bit unit represented by Java as `char` | `'A'` or a surrogate |
| Unicode code point | A code value in the Unicode range | `U+0041`, `U+1F680` |
| Grapheme cluster | A text unit that the user usually perceives as one character | A letter plus combining marks or a composite emoji |

The Unicode code point range is from `U+0000` to `U+10FFFF`. Code points from `U+0000` to `U+FFFF` belong to the BMP. Code points from `U+10000` upward are supplementary and are encoded with two UTF-16 code units.

### 2.1. BMP and supplementary

Example letter A:

- Code point: `U+0041`.
- UTF-16: one `char` with value `0x0041`.
- `Character.toChars(0x0041)` returns an array with one element.

Example rocket symbol:

- Code point: `U+1F680`.
- UTF-16: high surrogate `0xD83D` and low surrogate `0xDE80`.
- `Character.toChars(0x1F680)` returns an array with two elements.

Surrogate ranges:

| Type | UTF-16 range |
| --- | --- |
| High surrogate | `0xD800` to `0xDBFF` |
| Low surrogate | `0xDC00` to `0xDFFF` |
| Supplementary code point | `0x10000` to `0x10FFFF` |

A supplementary code point requires two code units. Therefore, `String.length()` and `StringBuilder.length()` count UTF-16 code units, not code points.

### 2.2. Code point is not synonymous with displayed character

A code point can correspond to a simple displayed character, yet there are also cases where one grapheme consists of multiple code points:

- An accented letter can be represented by a precomposed code point or a base letter plus combining marks.
- An emoji can consist of a base code point and a variation selector.
- A family or profession emoji can consist of multiple emojis joined by a zero-width joiner.

`Character.toChars` and `Character.toCodePoint` only convert between code points and UTF-16 code units. They do not segment graphemes and do not determine user-visible character boundaries.

## 3. Character.toChars(int): converting a code point into char[]

The method:

```java
char[] chars = Character.toChars(codePoint);
```

returns a UTF-16 array containing the representation of the code point:

- If the code point belongs to the BMP, the array has one `char`.
- If the code point is supplementary, the array has two `char`s forming a surrogate pair.

Example:

```java
int letterA = 0x0041;
int rocket = 0x1F680;

char[] aChars = Character.toChars(letterA);
char[] rocketChars = Character.toChars(rocket);

System.out.println(aChars.length);      // 1
System.out.println(rocketChars.length); // 2
```

To create a String:

```java
String a = new String(Character.toChars(0x0041));
String rocket = new String(Character.toChars(0x1F680));

System.out.println(a);
System.out.println(rocket);
```

The `String(char[])` constructor creates a String from the array's content at the time of invocation. String is immutable; modifying the original array afterward does not change the created String.

### 3.1. Why not cast a code point to char?

The following approach only retains the low 16 bits of the value:

```java
int rocket = 0x1F680;

char wrong = (char) rocket;
System.out.println(Integer.toHexString(wrong));
```

This cast does not create a surrogate pair. It loses the information required to represent the supplementary code point.

When the data source is a code point, use `Character.toChars` or `StringBuilder.appendCodePoint` instead of casting directly to `char`.

### 3.2. Appending to StringBuilder

You can append the returned `char[]` array:

```java
StringBuilder message = new StringBuilder();

message.append("Status: ");
message.append(Character.toChars(0x1F680));

System.out.println(message);
```

Or use the convenience method `appendCodePoint(int)`:

```java
StringBuilder message = new StringBuilder("Status: ");
message.appendCodePoint(0x1F680);

System.out.println(message);
```

`appendCodePoint` has also existed since Java 5. It takes a code point and appends its corresponding UTF-16 representation to the builder. This is a concise option when the goal is to append a code point directly to a `StringBuilder`.

### 3.3. Checking code points before creating strings

`Character.isValidCodePoint(int)` checks whether a value lies in the numerical code point range from `0` to `0x10FFFF`. This method is not synonymous with checking a Unicode scalar value.

Unicode scalar values exclude the surrogate range `0xD800` to `0xDFFF`. If application data requires well-formed Unicode text, this range must be checked additionally.

Example function converting a scalar value to a String:

```java
static String stringFromScalarValue(int codePoint) {
    if (!Character.isValidCodePoint(codePoint)) {
        throw new IllegalArgumentException("code point out of range");
    }

    if (codePoint >= 0xD800 && codePoint <= 0xDFFF) {
        throw new IllegalArgumentException(
                "surrogate value is not a Unicode scalar value"
        );
    }

    return new String(Character.toChars(codePoint));
}
```

Not every API needs to enforce the scalar value policy at the same layer. For instance, a UTF-16 data inspection tool may need to preserve lone surrogate code units in order to report errors. Choose rules according to the application's data contract.

### 3.4. Exceptions of toChars

`Character.toChars(int)` throws `IllegalArgumentException` if the value is not a valid code point within the numerical range supported by the API.

The overload writing to a destination array:

```java
int written = Character.toChars(
        codePoint,
        destination,
        destinationIndex
);
```

returns the number of `char`s written: one or two. This overload can throw:

- `IllegalArgumentException` if the code point is invalid.
- `IndexOutOfBoundsException` if the index is negative or the destination array does not have enough space for one or two UTF-16 units.

Example writing into an existing buffer:

```java
char[] buffer = new char[8];

int count = Character.toChars(
        0x1F680,
        buffer,
        2
);

String value = new String(buffer, 2, count);
System.out.println(value);
```

Only use the slice `buffer[2..2+count)` that was written. Other positions in the buffer may not yet be initialized with desired business content.

## 4. Character.toCodePoint(high, low): combining a surrogate pair

The method:

```java
int codePoint = Character.toCodePoint(high, low);
```

takes a high surrogate and a low surrogate and then calculates the corresponding supplementary code point.

Conversion formula:

```text
codePoint =
    ((high - 0xD800) << 10)
    + (low - 0xDC00)
    + 0x10000
```

Where:

- `high` must belong to the range `0xD800` to `0xDBFF`.
- `low` must belong to the range `0xDC00` to `0xDFFF`.
- The result lies in the supplementary range `0x10000` to `0x10FFFF` if the input pair is valid.

Example:

```java
char high = '\uD83D';
char low = '\uDE80';

int codePoint = Character.toCodePoint(high, low);

System.out.println(Integer.toHexString(codePoint)); // 1f680
```

The result is code point `U+1F680`.

### 4.1. toCodePoint does not automatically validate the surrogate pair

This is a very important detail: `Character.toCodePoint(high, low)` performs the calculation based on the two received values; the method does not validate that the first parameter is actually a high surrogate and the second parameter is actually a low surrogate.

If input could be wrong, check beforehand:

```java
if (!Character.isHighSurrogate(high)
        || !Character.isLowSurrogate(low)) {
    throw new IllegalArgumentException("invalid surrogate pair");
}

int codePoint = Character.toCodePoint(high, low);
```

Do not call `toCodePoint` with two arbitrary `char`s and assume the result is a valid code point. The calculation result from an invalid pair can lie outside the supplementary range or represent a value that does not match the original data.

### 4.2. Distinguishing high and low surrogates

The two surrogate types have different ranges:

```java
char high = '\uD83D';
char low = '\uDE80';

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
```

Do not reverse the order of the two units. UTF-16 order is always high surrogate first, low surrogate second.

If a string has a low surrogate preceding a high surrogate or a surrogate standing alone, that string has non-well-formed UTF-16 at the corresponding position. Do not automatically swap or guess the missing part; reject, replace, or preserve the malformed data according to the defined policy.

## 5. Bidirectional conversion

The two methods can be combined to verify round-trip conversion:

```java
int original = 0x1F680;

char[] pair = Character.toChars(original);

int restored = Character.toCodePoint(pair[0], pair[1]);

System.out.println(
        original == restored
); // true
```

In the example, the original code point is supplementary so the array has two elements. For a non-surrogate BMP code point, `toChars` returns one `char`; do not pass a single BMP code unit into `toCodePoint` as if it were a surrogate pair.

### 5.1. Round-trip function checking code unit count

```java
static int roundTripSupplementary(int codePoint) {
    if (codePoint < Character.MIN_SUPPLEMENTARY_CODE_POINT
            || !Character.isValidCodePoint(codePoint)) {
        throw new IllegalArgumentException(
                "supplementary code point required"
        );
    }

    char[] pair = Character.toChars(codePoint);

    if (pair.length != 2
            || !Character.isHighSurrogate(pair[0])
            || !Character.isLowSurrogate(pair[1])) {
        throw new IllegalStateException(
                "unexpected UTF-16 representation"
        );
    }

    return Character.toCodePoint(pair[0], pair[1]);
}
```

This function restricts input to supplementary code points, checks the conversion output, and then recombines them. In production code, there is no need to re-validate output produced by `Character.toChars` without a special reason; the example is written to demonstrate the contract of the two methods.

### 5.2. BMP does not need toCodePoint

For ordinary BMP code points:

```java
int codePoint = 0x0041;
char[] chars = Character.toChars(codePoint);

if (chars.length == 1) {
    int restored = chars[0];
    System.out.println(restored == codePoint); // true
}
```

Do not call `toCodePoint(chars[0], chars[1])` in this case because the array only has one element. When processing an arbitrary code point, use the length returned by `toChars` to know whether it requires one or two code units.

## 6. Reading a code point from a CharSequence

In many situations, data resides in a `String`, `StringBuilder`, or another `CharSequence`. A code point at an index can be read using `Character.codePointAt` or the corresponding method on `String`/`StringBuilder`.

```java
String text = "A\uD83D\uDE80B";

int first = Character.codePointAt(text, 0);
int rocket = Character.codePointAt(text, 1);
int last = Character.codePointAt(text, 3);

System.out.println(Integer.toHexString(first));  // 41
System.out.println(Integer.toHexString(rocket)); // 1f680
System.out.println(Integer.toHexString(last));   // 42
```

Index positions are still UTF-16 indexes:

| Content | UTF-16 index | Code point |
| --- | ---: | --- |
| A | 0 | `U+0041` |
| Rocket high surrogate | 1 | Same code point at the pair starting at index 1 |
| Rocket low surrogate | 2 | Not an independent start of a code point |
| B | 3 | `U+0042` |

`Character.codePointAt` recognizes a high surrogate followed by a low surrogate and returns the combined code point. If encountering an unpaired surrogate, the method may return that surrogate code unit value itself; it does not automatically reject the entire malformed string.

### 6.1. Strict reading function for data needing well-formed UTF-16

If the data contract requires rejecting unpaired surrogates, a helper can be written:

```java
static int strictCodePointAt(CharSequence text, int index) {
    if (text == null) {
        throw new NullPointerException("text");
    }

    if (index < 0 || index >= text.length()) {
        throw new IndexOutOfBoundsException("index=" + index);
    }

    char first = text.charAt(index);

    if (Character.isHighSurrogate(first)) {
        if (index + 1 >= text.length()) {
            throw new IllegalArgumentException(
                    "unpaired high surrogate"
            );
        }

        char second = text.charAt(index + 1);

        if (!Character.isLowSurrogate(second)) {
            throw new IllegalArgumentException(
                    "high surrogate is not followed by low surrogate"
            );
        }

        return Character.toCodePoint(first, second);
    }

    if (Character.isLowSurrogate(first)) {
        throw new IllegalArgumentException(
                "unpaired low surrogate or index inside a pair"
        );
    }

    return first;
}
```

This helper requires the index to point to the start of a code point. If the index points to the low surrogate of a valid pair, the helper rejects it because that is not the starting point of a code point.

### 6.2. Iterating the entire string by code point

When the string is already well-formed, it can be iterated as follows:

```java
String text = "A\uD83D\uDE80B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.println(
            "U+" + Integer.toHexString(codePoint)
    );

    index += Character.charCount(codePoint);
}
```

`Character.charCount(codePoint)` returns one if the code point is in the BMP and two if it is supplementary. This method computes the number of UTF-16 code units to advance; it does not check whether the source string has valid surrogates.

If strict validation is needed, use a helper checking high/low surrogates before advancing the index. Do not rely on `codePointAt` alone to prove the entire input is well-formed.

## 7. Building text from a list of code points

An application may receive code points from numeric data, configuration, or a protocol and then build a string:

```java
int[] codePoints = new int[] {
        0x004A,
        0x0061,
        0x0076,
        0x0061,
        0x0020,
        0x1F680
};

StringBuilder result = new StringBuilder();

for (int i = 0; i < codePoints.length; i++) {
    int codePoint = codePoints[i];

    if (!Character.isValidCodePoint(codePoint)
            || (codePoint >= 0xD800 && codePoint <= 0xDFFF)) {
        throw new IllegalArgumentException(
                "invalid Unicode scalar at index " + i
        );
    }

    result.append(Character.toChars(codePoint));
}

System.out.println(result);
```

The example uses `toChars` to turn each number into one or two code units, then appends to the builder. Checking scalar values ensures the constructed string does not contain lone surrogate code points from the numeric input data.

If the code point source is large, the total number of code units can be precomputed to initialize an appropriate capacity. Each BMP scalar needs one unit, each supplementary scalar needs two units.

### 7.1. Computing capacity by code unit

```java
int[] values = new int[] { 0x0041, 0x1F680, 0x0042 };

int capacity = 0;

for (int i = 0; i < values.length; i++) {
    int cp = values[i];

    if (!Character.isValidCodePoint(cp)
            || (cp >= 0xD800 && cp <= 0xDFFF)) {
        throw new IllegalArgumentException("invalid scalar");
    }

    capacity += Character.charCount(cp);
}

StringBuilder text = new StringBuilder(capacity);

for (int i = 0; i < values.length; i++) {
    text.appendCodePoint(values[i]);
}
```

Capacity is the expected number of code units. If 100 code points are all supplementary, at least 200 code units are needed to hold the UTF-16 representation, excluding other content.

## 8. Common mistakes when converting Unicode

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Directly casting `int` code point to `char` | Loses information of supplementary code points | Use `Character.toChars` or `appendCodePoint` |
| Assuming every code point produces one `char` | Slices or iterates supplementary characters incorrectly | Use array length and `Character.charCount` |
| Calling `toCodePoint` with two arbitrary chars | Can produce numeric results not reflecting a valid pair | Check high/low surrogates first |
| Reversing high and low surrogate order | No longer a valid UTF-16 pair | High precedes low |
| Using `isValidCodePoint` as a scalar value check | Does not exclude the surrogate range | Also check `0xD800..0xDFFF` if scalars are required |
| Treating code point as grapheme | Can split combining marks or emoji sequences | Use appropriate grapheme handling |
| Using `length()` as the number of code points | Result is larger with supplementary characters | Use `codePointCount` |
| Incrementing index by one unit after every code point | Next iteration may point to a low surrogate | Increment using `Character.charCount` |
| Thinking `toChars` validates source data | Does not check whether original string has paired surrogates | Validate source before converting |
| Thinking `codePointAt` always rejects lone surrogates | Malformed strings may still return surrogate code units | Use strict validation if the contract requires it |
| Using invalid code points from external input | May receive exceptions or wrong data | Check range and scalar value policy |

## 9. Comprehensive example: converting and checking data

The example below reads a string, iterates each code point, validates surrogate pairs, and then rebuilds the string using `toChars`.

```java
public class UnicodeConversionDemo {

    public static void main(String[] args) {
        String source = "Java \uD83D\uDE80";

        StringBuilder rebuilt = new StringBuilder();

        for (int index = 0; index < source.length();) {
            char first = source.charAt(index);
            int codePoint;

            if (Character.isHighSurrogate(first)) {
                if (index + 1 >= source.length()) {
                    throw new IllegalArgumentException(
                            "unpaired high surrogate"
                    );
                }

                char second = source.charAt(index + 1);

                if (!Character.isLowSurrogate(second)) {
                    throw new IllegalArgumentException(
                            "invalid surrogate pair"
                    );
                }

                codePoint = Character.toCodePoint(first, second);
            } else if (Character.isLowSurrogate(first)) {
                throw new IllegalArgumentException(
                        "unpaired low surrogate"
                );
            } else {
                codePoint = first;
            }

            char[] encoded = Character.toChars(codePoint);
            rebuilt.append(encoded);

            index += Character.charCount(codePoint);
        }

        System.out.println(rebuilt.toString());
    }
}
```

Processing flow:

1. Read the code unit at index.
2. If it is a high surrogate, confirm there is a next unit and it is a low surrogate.
3. Combine the pair with `toCodePoint`.
4. If it is a lone low surrogate, reject the data.
5. If it is a non-surrogate BMP code unit, use that value as the code point.
6. Convert the code point into UTF-16 with `toChars`.
7. Increment index by the number of code units of the processed code point.

The example preserves valid content and stops immediately upon encountering malformed UTF-16. In real applications, the policy of throwing an exception can be replaced by character substitution, error logging, or record quarantine; this must be explicitly decided to avoid silently corrupting data.

## 10. Related APIs and scope of use

| API | Role |
| --- | --- |
| `Character.toChars(int)` | Converts a code point into `char[]` |
| `Character.toChars(int, char[], int)` | Writes UTF-16 representation into an existing buffer |
| `Character.toCodePoint(char, char)` | Combines high/low surrogates into a code point |
| `Character.isHighSurrogate(char)` | Checks for a high surrogate |
| `Character.isLowSurrogate(char)` | Checks for a low surrogate |
| `Character.isValidCodePoint(int)` | Checks the numerical code point range |
| `Character.charCount(int)` | Number of UTF-16 code units of a code point |
| `Character.codePointAt(...)` | Reads a code point from a string or array |
| `Character.codePointCount(...)` | Counts code points in a range |
| `Character.offsetByCodePoints(...)` | Shifts an index by a number of code points |
| `StringBuilder.appendCodePoint(int)` | Appends a code point to a builder |

The APIs above belong to the current Java platform; the code point and surrogate conversion APIs have existed since Java 5. One must distinguish the original language/API version from newer JDK utilities. For example, `String.codePoints()` and code point streams only appeared in Java 8 and are not used in examples requiring Java 5 compatibility.

### 10.1. When to use toChars?

Use `toChars` when:

- The target API accepts `char[]`.
- A `String` needs to be created from a code point.
- Writing into an existing UTF-16 buffer is needed.
- Checking explicitly whether a code point encodes into one or two code units is needed.
- Compatibility with Java 5 APIs is required.

If only appending to a `StringBuilder` is needed, `appendCodePoint` is usually more concise.

### 10.2. When to use toCodePoint?

Use `toCodePoint` when:

- You already have a separate high surrogate and low surrogate.
- Reading UTF-16 by index and having already confirmed the pair.
- Needing to convert a UTF-16 pair into a code point number.
- Needing to verify round-trip between a code point and a surrogate pair.

Do not use `toCodePoint` to validate input. Checking the pair is the caller's responsibility.

## 11. Self-check exercises

1. What data type does `Character.toChars(int)` return?
2. How many `char`s represent an ordinary BMP code point?
3. How many UTF-16 code units represent a supplementary code point?
4. What is the range of high surrogates?
5. What is the range of low surrogates?
6. What task does `Character.toCodePoint(high, low)` perform?
7. Why is it necessary to check `isHighSurrogate` and `isLowSurrogate` before `toCodePoint`?
8. Is `Character.isValidCodePoint` synonymous with checking a Unicode scalar value?
9. Why is casting an `int` code point to `char` incorrect for supplementary characters?
10. What does `Character.charCount(codePoint)` return?
11. Why are `String` indexes still measured in UTF-16 code units when using `codePointAt`?
12. Does `codePointAt` automatically reject every unpaired surrogate?
13. Why is a code point not synonymous with a grapheme cluster?
14. When should `StringBuilder.appendCodePoint` be used instead of `toChars`?
15. Which exceptions can the overload `toChars(codePoint, destination, index)` throw?
16. If data needs well-formed Unicode, how should surrogate code points in numeric sources be handled?

**Suggested answers:**

1. `char[]`.
2. One `char`.
3. Two `char`s, one high surrogate and one low surrogate.
4. `0xD800` to `0xDBFF`.
5. `0xDC00` to `0xDFFF`.
6. Combines a surrogate pair into a supplementary code point.
7. Because `toCodePoint` does not automatically validate surrogate order and range.
8. No. `isValidCodePoint` checks the numerical range; scalar values also exclude the surrogate range.
9. The cast only keeps one 16-bit unit and loses the remaining part.
10. One or two UTF-16 code units needed for the code point.
11. Because the indexes of Java String/CharSequence are UTF-16 positions.
12. No; a lone surrogate can be returned as a code unit value.
13. A grapheme can consist of multiple code points.
14. When the goal is to append a code point directly into a builder.
15. `IllegalArgumentException` or `IndexOutOfBoundsException`.
16. Reject values from `0xD800` to `0xDFFF` if scalar values are required.

## 12. References

- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): `toChars`, `toCodePoint`, surrogates, code points, and checking methods.
- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): UTF-16 index, `codePointAt`, `codePointCount`, and `offsetByCodePoints`.
- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): `appendCodePoint` and mutable string building.
- [Unicode Standard — UTF-16](https://www.unicode.org/versions/latest/core-spec/chapter-3/): how supplementary code points are encoded using surrogate pairs.
- [Unicode Standard — Code Points and Scalar Values](https://www.unicode.org/versions/latest/core-spec/chapter-3/): distinguishing code points and scalar values.

**Key takeaway:** `Character.toChars` converts a code point into one or two UTF-16 `char`s; `Character.toCodePoint` combines high/low surrogates into a code point. Validate surrogate pairs before combining, distinguish the code point range from Unicode scalar values, and remember that Java indexes are measured in UTF-16 code units. These two APIs do not segment graphemes; when processing displayed text, add Unicode rules matching UI requirements.
