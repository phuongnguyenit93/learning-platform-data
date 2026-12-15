# CharSequence.chars() with UTF-16 Units in Java

**Parent topic:** Strings and Base64. **Lesson focus:** Accurately understand the result of `CharSequence.chars()`: an ordered `IntStream` where each element is an **unsigned int zero-extended from a UTF-16 `char`**, **not** a complete Unicode code point, a UTF-8 byte, or a user-perceived character. From there, choose properly among `chars()`, `codePoints()`, `codePointAt()`, and `offsetByCodePoints()`, handle surrogate pairs, slice strings safely, and distinguish code units, code points, bytes, and graphemes.

**Version:** `CharSequence.chars()` and `CharSequence.codePoints()` have existed since **Java 8** and remain supported in current Java SE. The complete examples below use **Java 17+** and rely solely on the standard library. Newer features like `Stream.toList()` (Java 16+) are noted where they appear. The lesson avoids deprecated APIs and focuses on Java contracts that still apply.

> **Key takeaway:** `"A😀ế".chars()` produces **4 int values**: `0x0041`, `0xD83D`, `0xDE00`, `0x1EBF`. `codePoints()` produces **3 int values**: `0x41`, `0x1F600`, `0x1EBF`. Neither accurately counts "user-perceived characters" across all languages and emojis. When preparing data for Base64, encode the `String` into **bytes using an explicit charset**, typically `UTF-8`, rather than treating `chars()` elements as bytes.

## 1. Distinguishing Four Layers of Text Representation

When processing text, "string length" can have **at least four meanings**:

| Unit | Description | Commonly Used Java API |
| --- | --- | --- |
| **UTF-16 code unit** | A 16-bit value corresponding to one `char` | `CharSequence.length()`, `charAt(i)`, `chars()` |
| **Unicode code point** | Numeric value generally representing one Unicode code point; a supplementary code point uses two UTF-16 code units | `codePoints()`, `codePointCount(...)`, `codePointAt(...)` |
| **Charset-encoded byte** | Byte sequence after **encoding**, e.g., UTF-8 | `getBytes(StandardCharsets.UTF_8)`, `CharsetEncoder` |
| **Grapheme cluster** | Group of code points typically perceived by a user as one character, e.g., combining accents or ZWJ emojis | Unicode text segmentation / `BreakIterator` verified against Unicode/JDK, or a dedicated Unicode library |

**There is no universal 1-to-1 identity:** one code point may need **two** UTF-16 units; one visible character may consist of **multiple** code points; and each code point may need **one to four UTF-8 bytes** when data is valid.

Examples:

- `"A"`: one UTF-16 unit, one code point, one UTF-8 byte.
- `"ế"`: one UTF-16 unit, one code point, and three UTF-8 bytes in this precomposed Unicode form.
- `"😀"`: **two** UTF-16 units, one Unicode code point, and four UTF-8 bytes.
- `"e\u0301"` (`e` + combining acute accent): **two** UTF-16 units, **two** code points, and one visible character cluster in typical rendering; not equal to `"é"` in raw data.
- `"👩🏽‍💻"`: **seven** UTF-16 units, **four** code points, and typically **one** displayed emoji sequence, depending on font/rendering.

Therefore, business requirements must specify whether they are counting **UTF-16 units**, **code points**, **bytes**, or **grapheme clusters**. Saying only "count characters" easily leads to bugs.

## 2. CharSequence Is a Sequence of 16-bit `char` Values

`java.lang.CharSequence` is an interface representing a readable sequence of `char` values. Familiar implementations include `String`, `StringBuilder`, `StringBuffer`, and `CharBuffer`. Core methods:

```java
int length();
char charAt(int index);
CharSequence subSequence(int start, int end);
String toString();
```

These are **illustrative interface signatures**, not a standalone Java program. Since Java 8, the interface has added two important default methods:

```java
IntStream chars();
IntStream codePoints();
```

`chars()` is a stream of **`char` values widened to `int`**; `codePoints()` is a stream of **code points** after combining valid surrogate pairs.

### 2.1. Why Java's `char` Is Not Equivalent to One Unicode Character

`char` holds exactly **16 bits**, whereas modern Unicode includes code points outside the Basic Multilingual Plane (BMP), i.e., greater than `U+FFFF`. To represent code points from `U+10000` to `U+10FFFF` in UTF-16, Java needs **two `char` values**, forming a **surrogate pair**.

- **High surrogate:** `U+D800–U+DBFF`.
- **Low surrogate:** `U+DC00–U+DFFF`.
- A valid high immediately followed by a low represents one supplementary code point.
- An isolated high or low is an **unpaired surrogate**, producing UTF-16 that is ill-formed in terms of Unicode scalar values, though Java `String` objects can still contain such code units.

**Do not classify every int emitted by `chars()` as a Unicode scalar value.** For an emoji, the stream emits two separate code units `D83D` and `DE00`—each lies in the surrogate range and does not represent two separate characters.

### 2.2. What Does `String.length()` Count?

`String.length()` returns **the number of UTF-16 code units**. Because `String` implements `CharSequence`, this matches the element count of `String.chars()`:

```java
String text = "A\uD83D\uDE00\u1EBF";

int units = text.length();            // 4
long unitsFromStream = text.chars().count(); // 4
```

This is a **snippet inside a method**. The Java string contains `\uD83D\uDE00` (emoji 😀) and `\u1EBF` (letter ế). Java Unicode escapes are used in code so the example does not depend on source file or terminal encoding.

**Note:** `length()` is the direct and cheaper way to get a `String`'s code unit count. Do not create a stream just to compute `chars().count()` when `length()` is all you need.

## 3. Exact Contract of `CharSequence.chars()`

The current Javadoc describes `chars()` as follows:

- Returns an ordered sequential `IntStream` over the `char` values in the sequence.
- Each `char` is **zero-extended** to `int`, so values fall in the range `0x0000–0xFFFF`.
- Any code unit in the surrogate range is passed through **untouched**; the method **does not combine** high/low surrogates into code points.
- The stream binds to the sequence when the **terminal operation** begins (late-binding for mutable sequences).
- **Mutating the sequence while a terminal operation is traversing it** yields **undefined** results per contract and must be avoided.

### 3.1. How Does Zero-Extension Differ from Sign-Extension?

Java's `char` is an **unsigned 16-bit** type. Widening `char` to `int` yields a non-negative value in 0..65535; code unit `0xD83D` becomes integer `55357`, never negative like sign-extending a signed `short`.

```java
char high = '\uD83D';

int fromChar = high;             // 55357, or 0xD83D
int fromStream = "\uD83D".chars().findFirst().orElseThrow();
// fromStream == 55357
```

This is a method-body snippet (using `OptionalInt.orElseThrow()`, available in Java 17+). A surrogate `char` here is **not** a complete emoji; it is only the first half of a pair.

### 3.2. Ordered Stream, Not `Stream<Character>`

`CharSequence.chars()` returns `IntStream`, a **primitive stream of `int`**, avoiding boxing for most operations.

```java
String ascii = "ABC";

int first = ascii.chars().findFirst().orElseThrow(); // 65
long count = ascii.chars().count();                 // 3
int sum = ascii.chars().sum();                      // 198
```

This is a method-body snippet. The sum 198 is 65+66+67, **not** a code point sum with any special domain meaning.

If you need a `List<Integer>`, call `boxed()` then `toList()` (Java 16+):

```java
List<Integer> units = ascii.chars().boxed().toList();
```

This is a method-body snippet importing `java.util.List`. Do not box the entire stream if you only need `count`, `filter`, or `sum`; boxing adds overhead.

### 3.3. `chars()` and `charAt` Align by Code Unit Index

For an immutable/stable string:

```java
String input = "Hi";

int c0 = input.charAt(0);
int viaStream = input.chars().findFirst().orElseThrow();
// c0 == viaStream == 72
```

This is a method-body snippet. This alignment holds for every UTF-16 index. However, **an emoji outside the BMP occupies two indices**; `charAt(0)` of an emoji is not a full Unicode code point.

## 4. Runnable Java 17+: `chars()` vs. `codePoints()`

Create the file **`Utf16CharStreamDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.util.stream.Collectors;

public class Utf16CharStreamDemo {
    public static void main(String[] args) {
        // A, emoji U+1F600, letter ế U+1EBF.
        String text = "A\uD83D\uDE00\u1EBF";

        System.out.println("UTF-16 units: " + text.length());
        System.out.println("chars count: " + text.chars().count());
        System.out.println("codePoints count: "
                + text.codePoints().count());
        System.out.println("UTF-8 bytes: "
                + text.getBytes(StandardCharsets.UTF_8).length);

        String units = text.chars()
                .mapToObj(unit ->
                        String.format("%04X", unit))
                .collect(Collectors.joining(" "));

        String points = text.codePoints()
                .mapToObj(point ->
                        String.format("%X", point))
                .collect(Collectors.joining(" "));

        System.out.println("chars hex: " + units);
        System.out.println("codePoints hex: " + points);
    }
}
```

Compile and run:

```bash
javac --release 17 Utf16CharStreamDemo.java
java Utf16CharStreamDemo
```

**Deterministic stdout:**

```text
UTF-16 units: 4
chars count: 4
codePoints count: 3
UTF-8 bytes: 8
chars hex: 0041 D83D DE00 1EBF
codePoints hex: 41 1F600 1EBF
```

**Value-by-value explanation:**

1. `0x0041` is the code unit of Latin letter `A`.
2. `0xD83D` and `0xDE00` are the high/low surrogates of `U+1F600`, emitted **separately** by `chars()`.
3. `0x1EBF` is precomposed letter `ế`, in the BMP, needing one code unit.
4. `codePoints()` combines `D83D DE00` into `1F600`, resulting in three elements.
5. The corresponding UTF-8 data takes 1+4+3 = 8 bytes.
6. `String.format("%X",...)` prints hex digits; values are in `int` so there is no sign issue.
7. Output prints hex codes rather than displaying emoji directly, keeping results consistent across terminals and fonts.

**Do not use `chars().count()` to determine how many emojis or user-perceived characters are in input.** It only knows the code unit count.

## 5. What Does `codePoints()` Do Differently?

`CharSequence.codePoints()` also returns an ordered `IntStream`, handling UTF-16 as follows:

- Two consecutive **high surrogate + low surrogate** code units are combined into **one** supplementary code point using logic equivalent to `Character.toCodePoint(high, low)`.
- Normal BMP code units are zero-extended to `int`.
- **Unpaired surrogates** are emitted as **single `int` values in the surrogate range**. The method **does not automatically reject** or replace invalid data.
- Like `chars()`, the stream is late-binding for mutable sequences, and the sequence must not be modified while a terminal operation runs.

### 5.1. Do Not Treat codePoints as "Always Valid Unicode"

This data:

```java
String invalid = "X\uD83DY\uDE00Z";
```

has a high surrogate before `Y` and a low surrogate before `Z`, **not forming a pair**. `invalid.codePoints()` still emits both `0xD83D` and `0xDE00` as two separate `int` values.

Therefore:

- `codePoints()` fits logic that needs to **iterate code point by code point** over a sequence.
- However, if an application requires **well-formed Unicode strings**, it must **check for unpaired surrogates**.
- `Character.isValidCodePoint(int)` only checks whether a value lies in the code point range `0` to `U+10FFFF`; **it does not exclude surrogate-range values**. This is an easy trap to miss during data validation.
- A Unicode **scalar value** excludes the surrogate range `U+D800..U+DFFF`.

### 5.2. When to Use `chars()`?

`chars()` is the right choice when the problem genuinely deals with **UTF-16 units**:

- Counting the units represented by `String.length()`.
- Inspecting individual `char` values under a Java parser/format contract using code units.
- Searching or scanning code units, including detecting high/low surrogates.
- Measuring size against a **UTF-16 code unit** limit of a cell, buffer, or explicitly specified protocol.
- Analyzing exact UTF-16 structure to identify surrogate pairs and unpaired surrogate errors.

Conversely, if you need to inspect **Unicode letters outside the BMP**, classify via `Character.isLetter(int)`, or process whole code points, `codePoints()` is usually a better fit.

### 5.3. When Should Neither Be Chosen?

If the requirement is **counting, slicing, or reversing user-perceived characters**, both `chars()` and `codePoints()` may be insufficient due to combining marks, ZWJ emojis, modifiers, regional indicators, and complex grapheme rules. Use Unicode grapheme segmentation suited to your application and test against the target Unicode/locale version.

If the requirement is a **UTF-8 byte limit**, perform charset encoding and count actual bytes; neither primitive stream measures bytes directly.

## 6. Surrogate Pairs and Related Character APIs

A supplementary code point `cp >= 0x10000` (and `cp <= 0x10FFFF`) needs two UTF-16 units.

Available APIs:

| Method | Purpose |
| --- | --- |
| `Character.isHighSurrogate(char)` | Checks if code unit is in the high surrogate range |
| `Character.isLowSurrogate(char)` | Checks if code unit is in the low surrogate range |
| `Character.isSurrogate(char)` | Checks if code unit falls in either surrogate range |
| `Character.isSurrogatePair(high, low)` | Checks if two units form a valid pair |
| `Character.toCodePoint(high, low)` | Combines a pair into a code point; **does not validate the pair itself** |
| `Character.toChars(int)` | Converts a valid code point into one or two `char`s |
| `Character.charCount(int)` | Returns number of units needed for a code point (1 or 2); **does not validate input** |
| `Character.isSupplementaryCodePoint(int)` | Checks supplementary range |
| `Character.codePointAt(CharSequence,index)` | Gets code point starting at a **UTF-16 index** |
| `Character.codePointBefore(CharSequence,index)` | Gets code point preceding a **UTF-16 index** |

### 6.1. Code Points Are `int`, Code Units Are `char`

`int` can hold `U+1F600` (`128512`); `char` is only 16 bits and **cannot** hold the full value 128512. Do not write:

```java
char emoji = (char) 0x1F600; // Semantically wrong: truncates high bits.
```

This is a **counter-example**; do not use it to store emojis. Use:

```java
int emoji = 0x1F600;
String text = new String(Character.toChars(emoji));
```

Those two lines are a method-body snippet; `text` is a string of two UTF-16 code units representing one Unicode code point.

### 6.2. Do Not Call `Character.toCodePoint` Without Checking

If the input is not a valid high/low pair in order, `Character.toCodePoint(high, low)` does not guarantee a meaningful result; use `Character.isSurrogatePair` or `codePointAt` methods, which already implement pairing logic.

### 6.3. Code-Point APIs Still Use UTF-16 Indices

`String.codePointAt(index)` takes an **index measured in UTF-16 code units**, not a code-point ordinal. For `"A😀B"`:

- `charAt(0)`: `A`.
- `charAt(1)`: high surrogate of the emoji.
- `charAt(2)`: low surrogate.
- `charAt(3)`: `B`.
- `codePointAt(1)`: `U+1F600`.
- `codePointAt(2)`: isolated low surrogate `0xDE00` from the perspective of starting index 2; because there is no high surrogate at 2, it **does not** return `U+1F600`.
- `offsetByCodePoints(0,2)`: returns **3**, the UTF-16 position right after the first two code points A and emoji.

**Rule:** If code counts in code points yet accesses `substring`/`charAt` by index, convert positions using `offsetByCodePoints`.

## 7. Java 17+: Counting Code Points and Avoiding Splitting a Surrogate

Create the file **`CodePointIndexDemo.java`**:

```java
import java.util.stream.Collectors;

public class CodePointIndexDemo {
    public static void main(String[] args) {
        String s = "A\uD83D\uDE00B";

        System.out.println("Length: " + s.length());
        System.out.println("PointCount: "
                + s.codePointCount(0, s.length()));
        System.out.println("CharAt1 high: "
                + Character.isHighSurrogate(s.charAt(1)));
        System.out.println("CharAt2 low: "
                + Character.isLowSurrogate(s.charAt(2)));
        System.out.println("Pair: "
                + Character.isSurrogatePair(
                        s.charAt(1), s.charAt(2)));
        System.out.println("At1: "
                + String.format("%X", s.codePointAt(1)));

        int end = s.offsetByCodePoints(0, 2);
        System.out.println("Offset +2: " + end);

        String safe = s.substring(0, end);
        System.out.println("Substring by points: "
                + safe.codePoints()
                        .mapToObj(cp -> String.format("%X", cp))
                        .collect(Collectors.joining(" ")));

        String broken = s.substring(0, 2);
        System.out.println("Index 2 half-pair: "
                + Character.isSurrogate(
                        broken.charAt(broken.length() - 1)));
    }
}
```

Run:

```bash
javac --release 17 CodePointIndexDemo.java
java CodePointIndexDemo
```

**Stdout:**

```text
Length: 4
PointCount: 3
CharAt1 high: true
CharAt2 low: true
Pair: true
At1: 1F600
Offset +2: 3
Substring by points: 41 1F600
Index 2 half-pair: true
```

Analysis:

1. `String.substring(0,2)` **does not** mean take two code points; it takes **two UTF-16 units**. On this string, the result is `A` and **an isolated high surrogate**.
2. `offsetByCodePoints(0,2)` returns 3, allowing `substring(0,3)` to contain A and the emoji **intact**.
3. `codePointCount(0,length)` on well-formed data counts three code points; no need to create a stream when you only want the count on a `String`.
4. In real applications, index positions may come from cursors, editor APIs, or protocol columns: know whether that index measures **code units** or **grapheme clusters**. Do not blindly add 1 to step past a supplementary code point.

## 8. Unpaired Surrogates: `codePoints()` Does Not Heal Corrupted Data

A Java `String` can hold ill-formed UTF-16, such as when data comes through a buggy truncation step or an API returns an isolated high surrogate. `chars()` and `codePoints()` simply report content per contract without fixing it.

### 8.1. Runnable Java 17+: Detecting Unpaired Surrogates

Create the file **`UnpairedSurrogateDemo.java`**:

```java
import java.util.stream.Collectors;

public class UnpairedSurrogateDemo {
    static boolean hasUnpairedSurrogate(String value) {
        return value.codePoints()
                .anyMatch(cp -> cp >= 0xD800 && cp <= 0xDFFF);
    }

    public static void main(String[] args) {
        // X + high surrogate + Y + low surrogate + Z.
        String malformed = "X\uD83DY\uDE00Z";

        System.out.println("Malformed units: "
                + malformed.length());
        System.out.println("Malformed points: "
                + malformed.codePoints().count());
        System.out.println("Malformed char hex: "
                + malformed.chars()
                        .mapToObj(unit -> String.format(
                                "%04X", unit))
                        .collect(Collectors.joining(" ")));
        System.out.println("Malformed point hex: "
                + malformed.codePoints()
                        .mapToObj(point -> String.format(
                                "%X", point))
                        .collect(Collectors.joining(" ")));
        System.out.println("Has unpaired: "
                + hasUnpairedSurrogate(malformed));

        String deseret = "\uD801\uDC00"; // U+10400.
        System.out.println("Deseret code point letter: "
                + Character.isLetter(deseret.codePointAt(0)));
        System.out.println("Deseret char letter: "
                + Character.isLetter(deseret.charAt(0)));
    }
}
```

Run:

```bash
javac --release 17 UnpairedSurrogateDemo.java
java UnpairedSurrogateDemo
```

**Stdout:**

```text
Malformed units: 5
Malformed points: 5
Malformed char hex: 0058 D83D 0059 DE00 005A
Malformed point hex: 58 D83D 59 DE00 5A
Has unpaired: true
Deseret code point letter: true
Deseret char letter: false
```

**Why this code matters:**

- `malformed` has **two unpaired surrogates**, with no consecutive high-low pair. Hence `codePoints()` still emits five values, not necessarily fewer elements than `chars()`.
- The check detects **code point values inside the surrogate range** after all valid pairs have been combined, so those remaining ones are unpaired surrogates.
- Character `U+10400` belongs to the **Deseret alphabet** and is recognized as a letter by `Character.isLetter(int)`. `charAt(0)` is only the high surrogate, so `Character.isLetter(char)` returns false. This proves Unicode classification per code unit can be wrong.
- Do not conclude "every code point turns into a letter or emoji." A code point may be a combining mark, control character, space, ZWJ, and many other categories.

### 8.2. `Character.isValidCodePoint` Is Not Enough to Validate Scalar Values

`Character.isValidCodePoint` checks whether a number falls in the Unicode code point range, yet the surrogate range lies within that range. Therefore check additionally:

```java
static boolean isUnicodeScalarValue(int cp) {
    return Character.isValidCodePoint(cp)
            && !(cp >= 0xD800 && cp <= 0xDFFF);
}
```

This is a **method inside a class**. Used over a `codePoints()` stream from a `String`, unpaired surrogates will be caught. Do not silently strip them in a protocol requiring exact round-trips; define a clear policy: reject input, replace with `U+FFFD`, or report an error with position.

## 9. Slicing Strings by Code Point Differs from Slicing by Code Unit

With the `substring(start,end)` API:

- `start`/`end` are **UTF-16 indices**.
- Placing a boundary between a high and low surrogate leaves an unpaired surrogate in the left/right piece.
- `String.offsetByCodePoints(index, n)` converts `n` code points into the number of units to advance.
- `String.codePointCount(start,end)` counts code points in a **UTF-16 code unit range**; unpaired surrogates are counted individually.
- `Character.charCount(cp)` tells how many units one point needs, but **does not group graphemes**.

### 9.1. Example: Slicing Two Code Points

```java
String s = "A\uD83D\uDE00B";

int end = s.offsetByCodePoints(0, 2);
String twoPoints = s.substring(0, end);
// twoPoints contains A and emoji, end = 3.
```

This is a method-body snippet.

**Warning:** `twoPoints` has two code points, yet might still not equal two user-perceived characters if combining marks or ZWJ emojis are present. `offsetByCodePoints` solves **splitting a surrogate**, not **grapheme clusters**.

### 9.2. Slicing by UTF-16 Unit Limit

Some systems specify storage limits in UTF-16 units. When splitting into chunks of at most `maxUnits` while preserving surrogate pairs, adjust the boundary **if it falls between a high and low surrogate**.

Example:

```java
int end = Math.min(start + maxUnits, text.length());

if (end < text.length()
        && Character.isHighSurrogate(text.charAt(end - 1))
        && Character.isLowSurrogate(text.charAt(end))) {
    end--; // Step back one unit to avoid splitting a pair.
}
```

This is a **method-body snippet** with valid `start`/`maxUnits` ensuring `end > start`. If `maxUnits == 1` and the current position is a high surrogate, a whole pair cannot fit in a 1-unit chunk; you must report that splitting under that constraint is impossible or adjust the design. With a cap of 2 or more, chunks can be split cleanly without breaking pairs.

### 9.3. Do Not Normalize Input When Byte-for-Byte Roundtrip Is Required

If the requirement is storing/reassembling the exact original UTF-16 string, **do not** automatically call `Normalizer.normalize`, `trim`, `strip`, or replace unsupported characters. Those operations can alter content/length and break exact comparison. When normalization is needed for search or comparison, use a **separate derived value**, keeping the original if exact storage is required.

## 10. Runnable Java 17+: Splitting UTF-16 Chunks Without Breaking Surrogate Pairs

Create the file **`Utf16SafeChunksDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

public class Utf16SafeChunksDemo {
    static List<String> splitWithoutBreakingPairs(
            String value, int maxUnits) {
        if (maxUnits < 2) {
            throw new IllegalArgumentException(
                    "maxUnits must be at least 2");
        }

        List<String> parts = new ArrayList<>();

        for (int start = 0; start < value.length();) {
            int end = Math.min(start + maxUnits, value.length());

            if (end < value.length()
                    && Character.isHighSurrogate(
                            value.charAt(end - 1))
                    && Character.isLowSurrogate(
                            value.charAt(end))) {
                end--;
            }

            if (end <= start) {
                throw new IllegalStateException(
                        "cannot make progress");
            }

            parts.add(value.substring(start, end));
            start = end;
        }
        return parts;
    }

    static String hexPoints(String value) {
        return value.codePoints()
                .mapToObj(cp -> String.format("%X", cp))
                .collect(Collectors.joining(" "));
    }

    public static void main(String[] args) {
        String original = "A\uD83D\uDE00B";
        List<String> parts =
                splitWithoutBreakingPairs(original, 2);

        System.out.println("Part count: " + parts.size());

        for (int i = 0; i < parts.size(); i++) {
            System.out.println("Part " + i + ": "
                    + hexPoints(parts.get(i)));
        }

        String restored = String.join("", parts);
        System.out.println("Exact roundtrip: "
                + original.equals(restored));
        System.out.println("Sizes fit: "
                + parts.stream().allMatch(
                        p -> p.length() <= 2));
    }
}
```

Run:

```bash
javac --release 17 Utf16SafeChunksDemo.java
java Utf16SafeChunksDemo
```

**Stdout:**

```text
Part count: 3
Part 0: 41
Part 1: 1F600
Part 2: 42
Exact roundtrip: true
Sizes fit: true
```

Explanation:

1. The original string has four units: A, high, low, B.
2. Splitting blindly every two units would end the first chunk on the **high surrogate**. The function detects that boundary and **steps back one unit**.
3. The three chunks contain A, emoji, and B; the emoji takes two units, fitting `maxUnits=2`.
4. Joining with `String.join("", parts)` reproduces the original string verbatim without inserting separators.
5. This code **does not protect grapheme clusters** such as combining marks or ZWJ emojis; it only protects surrogate pairs.
6. If the original string already contains unpaired surrogates, the function does not fix them. To enforce **well-formed UTF-16**, validate beforehand.
7. If input is empty, it returns an empty list and reassembly still succeeds. If input is null, the method throws `NullPointerException`; applications can validate explicitly before calling.

## 11. UTF-16 vs. UTF-8: Why Base64 Does Not Start with `chars()`

In the *Strings and Base64* topic, distinguish two layers:

1. **Text / String:** Character data inside Java is represented via UTF-16 code units.
2. **Bytes:** Data written to files, HTTP, networks, and input to Base64 must be **encoded with an explicit charset**, such as UTF-8.

**Base64 encodes bytes into ASCII characters**, not each Unicode character into a Base64 character. Therefore the standard pipeline is:

```text
String (UTF-16 model in Java)
    |
    | getBytes(StandardCharsets.UTF_8)
    v
byte[] UTF-8
    |
    | Base64.getEncoder().encodeToString(bytes)
    v
ASCII Base64 text
```

Decoding runs in reverse:

```text
Base64 text
    |
    | Base64.getDecoder().decode(base64)
    v
UTF-8 bytes
    |
    | new String(bytes, StandardCharsets.UTF_8)
    v
String
```

**Do not** write:

```java
byte[] wrong = text.chars()
        .mapToObj(v -> (byte) v)
        .collect(...);
```

This is a **pseudocode counter-example** without a properly typed collector, and the logic of truncating high bits is wrong. Casting each UTF-16 unit to `byte` does not produce UTF-8. For emoji `D83D DE00`, casting to byte loses data and breaks round-tripping.

### 11.1. Byte Count Differs from Code Unit Count

`"A😀ế"` in precomposed code points has:

- UTF-16 units: **4**.
- Unicode code points: **3**.
- UTF-8 bytes: **8**.
- Base64 output length: **12 ASCII characters** (8 bytes Base64-encoded with padding).

Do not infer database byte limits or HTTP payload sizes from `String.length()` when the protocol specifies **UTF-8 bytes**.

### 11.2. Unpaired Surrogates When Encoding

A Java `String` can contain unpaired surrogates, whereas standard UTF-8 cannot represent a surrogate code point as a valid Unicode scalar value. Encoders often apply a **replacement policy** to malformed input; they may replace corrupted data rather than round-tripping accurately.

If the application requires data integrity, use `CharsetEncoder` with `CodingErrorAction.REPORT` to **detect malformed/unmappable input** and handle it per policy, or check for unpaired surrogates before encoding. Do not trust `String.getBytes(UTF_8)` to always preserve malformed code units.

## 12. Runnable Java 17+: UTF-8 and Base64 with Emoji

Create the file **`Utf8Base64RoundTripDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class Utf8Base64RoundTripDemo {
    public static void main(String[] args) {
        String text = "A\uD83D\uDE00\u1EBF";
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);

        String hex = IntStream.range(0, utf8.length)
                .mapToObj(i -> String.format(
                        "%02X", utf8[i] & 0xFF))
                .collect(Collectors.joining(" "));

        String base64 =
                Base64.getEncoder().encodeToString(utf8);
        byte[] decoded =
                Base64.getDecoder().decode(base64);
        String restored =
                new String(decoded, StandardCharsets.UTF_8);

        System.out.println("UTF-8 hex: " + hex);
        System.out.println("Base64: " + base64);
        System.out.println("Round trip: "
                + text.equals(restored));
        System.out.println("UTF-16 units: " + text.length());
        System.out.println("UTF-8 byte count: " + utf8.length);
    }
}
```

Run:

```bash
javac --release 17 Utf8Base64RoundTripDemo.java
java Utf8Base64RoundTripDemo
```

**Stdout:**

```text
UTF-8 hex: 41 F0 9F 98 80 E1 BA BF
Base64: QfCfmIDhur8=
Round trip: true
UTF-16 units: 4
UTF-8 byte count: 8
```

**Key points to understand:**

- Byte `0x41` is A.
- Sequence `F0 9F 98 80` encodes emoji `U+1F600` in UTF-8.
- Sequence `E1 BA BF` encodes precomposed letter `ế` `U+1EBF`.
- Base64 of the **eight actual bytes** is verified by round-trip.
- `& 0xFF` converts Java's signed `byte` into 0..255 for hex printing, unlike `char`, which is already unsigned 16-bit.
- A Base64 string can be held in a Java `String`, yet it is an **ASCII representation of bytes**, not the native representation of Unicode text.
- If encode/decode charsets mismatch, non-ASCII characters may break even though the Base64 encoder/decoder itself works correctly.

## 13. Combining Marks: A Code Point Is Not Necessarily One Visible Character

Unicode allows visually similar text to be represented by different sequences.

Example:

```java
String composed = "\u00E9";   // precomposed é, 1 code point.
String decomposed = "e\u0301"; // e + combining acute, 2 code points.
```

Both strings usually render nearly identically, yet:

- `composed.equals(decomposed)` is **false**, because UTF-16 units differ.
- `composed.length() == 1`, `decomposed.length() == 2`.
- `composed.codePoints().count() == 1`, `decomposed.codePoints().count() == 2`.
- `Normalizer.normalize(..., Normalizer.Form.NFC)` can convert them to canonical form for comparison under a Unicode normalization policy.
- Normalization changes data, so do not use it when verbatim storage/recovery is required.

### 13.1. Grapheme Clusters Are More Complex Than Combining Marks

Emoji `👩🏽‍💻` consists of:

- `U+1F469` — woman.
- `U+1F3FD` — skin tone modifier.
- `U+200D` — zero-width joiner.
- `U+1F4BB` — laptop.

It has four code points and seven UTF-16 units, yet typically renders as a **single emoji sequence**. Splitting after any code point can change the displayed meaning.

If an application handles cursors, backspace, truncating display names by "characters," input methods, or text editors, study **extended grapheme clusters** per Unicode UAX #29. In Java, `java.text.BreakIterator` supports text segmentation, though support for specific ZWJ emoji sequences can depend on JDK/Unicode version; for modern compliance across all cases, test with real data or use an up-to-date Unicode library (such as ICU4J if the application accepts the dependency).

**Do not** treat `codePoints().count()` as the number of "user-perceived characters" when UI includes composite emojis.

### 13.2. Normalization Is Not Transliteration

`Normalizer.normalize(text, Form.NFC)` **does not** strip Vietnamese diacritics or convert all characters to ASCII. It handles canonical/compatibility normalization according to the selected form; "accent-insensitive" search requires a separate design sensitive to language and domain rules. For identifiers, passwords, digital signatures, or hashes, normalization can alter bytes and therefore needs an agreed-upon policy upfront.

## 14. Runnable Java 17+: Normalization and Emoji Sequences

Create the file **`UnicodeNormalizationDemo.java`**:

```java
import java.text.Normalizer;

public class UnicodeNormalizationDemo {
    public static void main(String[] args) {
        String precomposed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println("Raw equals: "
                + precomposed.equals(decomposed));
        System.out.println("Normalized equals: "
                + Normalizer.normalize(
                        precomposed, Normalizer.Form.NFC)
                        .equals(Normalizer.normalize(
                                decomposed, Normalizer.Form.NFC)));

        System.out.println("Precomposed units/points: "
                + precomposed.length() + "/"
                + precomposed.codePoints().count());
        System.out.println("Decomposed units/points: "
                + decomposed.length() + "/"
                + decomposed.codePoints().count());

        // Woman + skin tone + ZWJ + laptop.
        String emoji = "\uD83D\uDC69\uD83C\uDFFD"
                + "\u200D\uD83D\uDCBB";

        System.out.println("Emoji units/points: "
                + emoji.length() + "/"
                + emoji.codePoints().count());
    }
}
```

Run:

```bash
javac --release 17 UnicodeNormalizationDemo.java
java UnicodeNormalizationDemo
```

**Stdout:**

```text
Raw equals: false
Normalized equals: true
Precomposed units/points: 1/1
Decomposed units/points: 2/2
Emoji units/points: 7/4
```

**Why this matters:** A statistics pipeline using `chars().count()` or `codePoints().count()` to cap username length can treat two visually identical strings differently; an editor using code-point substring can split a ZWJ emoji into unwanted pieces. Define **measurement units and normalization policy** per business rules before selecting an API.

## 15. StringBuilder and Mutable CharSequences: Late Binding, Do Not Mutate During Traversal

`CharSequence.chars()` and `codePoints()` are not required to snapshot content at call time. Per the Javadoc, the stream **binds when the terminal operation starts**. With `StringBuilder` (mutable), this means data appended **before** the terminal operation starts can be seen.

Example:

```java
StringBuilder builder = new StringBuilder("AB");

IntStream pending = builder.chars(); // Not traversed yet.
builder.append("C");

long size = pending.count(); // May observe ABC.
```

This is a method-body snippet; `IntStream` is imported from `java.util.stream.IntStream`. Under late-binding semantics, appending **before the terminal operation** is different from modifying **while traversing**.

### 15.1. Mutating Inside a Terminal Operation: No Guaranteed Result

Do not do:

```java
StringBuilder builder = new StringBuilder("ABC");

builder.chars().forEach(c -> builder.append('!'));
```

This is a **dangerous counter-example**—do not run it: the callback mutates the very sequence being traversed. Javadoc specifies the result is undefined. It can grow element count, loop abnormally, or vary by implementation; you cannot rely on any expected output.

### 15.2. Taking a Snapshot for Mutable Data

When you want to process a stable value:

```java
String snapshot = builder.toString();

long count = snapshot.codePoints().count();
```

This is a method-body snippet. `String` is immutable, so later changes to `builder` do not affect `snapshot`.

**Concurrency note:** If another thread modifies `StringBuilder` **concurrently with calling `toString()`**, creating the snapshot still requires synchronization/ownership protection; `StringBuilder` is not thread-safe. `StringBuffer` has synchronized methods, yet you still must understand compound operations and how to obtain a consistent snapshot for the application.

### 15.3. Do Not Reuse a Stream

`IntStream` is a **single-use** pipeline once a terminal operation is invoked. Do not write:

```java
IntStream stream = text.chars();
long n = stream.count();
int sum = stream.sum(); // IllegalStateException: stream already operated upon.
```

This is a counter-example; `text` is declared in outer scope. When multiple metrics are needed, create a new stream or materialize an array/snapshot. `chars()` is cheap for many use cases, yet avoid scanning very large text repeatedly when one pass can compute the metrics.

## 16. Java 17+: Late Binding and Snapshot

Create the file **`MutableCharSequenceDemo.java`**:

```java
import java.util.stream.IntStream;
import java.util.stream.Collectors;

public class MutableCharSequenceDemo {
    public static void main(String[] args) {
        CharSequence mutable = new StringBuilder("AB");

        IntStream pending = mutable.chars();
        ((StringBuilder) mutable).append("C");

        String observed = pending
                .mapToObj(codeUnit ->
                        Character.toString((char) codeUnit))
                .collect(Collectors.joining());

        System.out.println("Pending sees: " + observed);

        String snapshot = mutable.toString();
        ((StringBuilder) mutable).append("D");

        System.out.println("Snapshot: " + snapshot);
        System.out.println("Current: " + mutable);
    }
}
```

Run:

```bash
javac --release 17 MutableCharSequenceDemo.java
java MutableCharSequenceDemo
```

**Stdout:**

```text
Pending sees: ABC
Snapshot: ABC
Current: ABCD
```

Interpretation:

1. `pending` was created while the builder held `AB`, yet the terminal operation ran **after** appending `C`.
2. `observed` gets `ABC` due to late-binding.
3. `snapshot` is an immutable `String` representing `ABC`; when the builder subsequently changes to `ABCD`, `snapshot` remains unchanged.
4. The demo performs all changes **sequentially before or after the terminal operation**, avoiding undefined concurrent modification.
5. If consistent text data is needed across threads, use synchronization/ownership or a copy taken at a valid point; do not rely on `chars()` to lock the sequence.

## 17. Unicode Classification: Should `Character` Take `int` or `char`?

`Character` methods have overloads taking `char` or `int`. For text with supplementary letters, the `int` overload operates on the **full code point**:

```java
String letter = "\uD801\uDC00"; // U+10400.

boolean byCodePoint =
        Character.isLetter(letter.codePointAt(0)); // true

boolean byCodeUnit =
        Character.isLetter(letter.charAt(0)); // false
```

This is a method-body snippet. `Character.isLetter(char)` sees only the high surrogate; it cannot see both code units to infer a non-BMP letter.

**Recommended for Unicode classification:**

```java
long letters = text.codePoints()
        .filter(Character::isLetter)
        .count();
```

This is a method-body snippet; `text` is a `String`. `Character.isLetter(int)` accepts a code point and classifies supplementary letters properly.

**Also understand the limitations:**

- Combining marks may not be classified as standalone letters by `Character.isLetter`.
- `isLetter` does not imply a valid grapheme, word, or personal name.
- Full-string case mapping rules (e.g., one character expanding into multiple characters depending on locale/case mapping) are not fully handled by calling `Character.toUpperCase(int)` code-point by code-point.
- For language-aware string transformations, consider `String.toUpperCase(Locale.ROOT)` or an appropriate locale along with normalization/collation policies; do not attempt full Unicode case folding using `chars().map(Character::toUpperCase)`.

### 17.1. Do Not Filter Individual Surrogates as Separate Characters

A snippet like:

```java
String s = "\uD83D\uDE00";
s.chars()
        .filter(c -> !Character.isSurrogate((char) c));
```

is a **counter-example** if the goal is preserving emojis. Both code units of an emoji lie in the surrogate range, so this filter **strips the entire emoji**, whereas `s.codePoints()` yields one element `0x1F600`.

When you want to **validate** rather than silently delete data, check for malformed surrogates and report an error; never filter code units unconditionally, as that destroys valid pairs.

### 17.2. `codePoints()` Does Not Replace Normalization, Graphemes, or Tokenizers

Splitting into code points is the right step for processing Unicode code points, yet if you need to:
- split **words** by language,
- distinguish diacritical marks,
- segment **emoji clusters**,
- measure terminal display width,
- compare canonically equivalent text,

you still need dedicated APIs/methods. `codePoints().count()` knows nothing about fonts, locales, grapheme segmentation, or collation.

## 18. Checking and Slicing by UTF-16 in Storage-Limited Systems

When an API or sheet cell limits the number of **UTF-16 units**, Java can use:

```java
static int utf16Units(String value) {
    return value.length();
}
```

This is a method inside a class. If the app must split a payload into chunks and wants **no chunk to contain half of a valid surrogate pair**, use the boundary-adjustment algorithm demonstrated earlier. Do not alter Vietnamese accents, emojis, spaces, or newlines when exact reconstruction is the goal.

### 18.1. Java `char` and JavaScript Often Both Use UTF-16 Units

Java `String.length()` and JavaScript string `length` both count UTF-16 code units for ordinary strings. Still, when a protocol connects Java to another system, verify explicitly how that system **counts capacity**: some APIs count Unicode code points, some count UTF-8 bytes, and some use UTF-16 units.

Do not apply Java's code unit rule to every database or Google Sheet without checking actual limit documentation. When limited by bytes, measure `getBytes(UTF_8).length`; when limited by graphemes, segment graphemes.

### 18.2. Newlines and Combining Marks Are Still Code Units

`'\n'` is one code unit; `"\r\n"` is two code units. A Unicode combining mark is its own code point and typically one code unit for combining marks in the BMP. Thus, visually identical text can differ in length due to newline conventions, Unicode normalization, or emoji style.

If concatenating chunks for verbatim comparison, **do not insert separators** between chunks. Check `String.join("", parts).equals(original)` to verify no characters/code units were lost.

## 19. Unicode Code Points and Comparison Order

`String.compareTo` and sequential comparison over `char` values generally compare **UTF-16 units**. With supplementary code points, code-unit order can differ from **numeric code-point order** relative to certain BMP characters.

For example, `U+10000` has high surrogate `D800`, and BMP `U+E000` has code unit value `E000`. Comparing UTF-16 units gives `D800 < E000`, whereas comparing numeric code points gives `U+10000 > U+E000`. If business logic requires Unicode code point order or language-specific collation, do not assume `String.compareTo` shares that order.

**When does this matter?** Locale-aware sorting of names, case-insensitive search, multilingual indexing, and explicitly defined lexical protocols. For collation, use `Collator` with a locale and test against the Unicode version, rather than writing a naive comparator using `chars().sum()`.

### 19.1. Normalization in Comparisons

Two visually identical strings can have different code units. If business logic requires canonical equivalence, normalize before comparing. However, **not every Unicode transformation is canonical equivalence**: case folding, compatibility decomposition, Vietnamese accents, and language distinctions have separate policies.

In security data, identifiers, and digital signatures, changing normalization **after signing or hashing** changes the bytes; the policy must be decided upfront and applied consistently.

## 20. Common Mistakes and Fixes Table

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| `chars().count()` to count "visible characters" | Counts UTF-16 units; emojis can take two units | Use grapheme segmentation for UI requirements |
| `chars().count()` to count Unicode points | Surrogate pairs are counted as two | Use `codePoints().count()` or `codePointCount` |
| `codePoints().count()` to count graphemes | ZWJ/combining marks have multiple code points | Use Unicode grapheme segmentation |
| `String.length()` to bound UTF-8 bytes | Bytes differ from units | Use `getBytes(UTF_8).length` / encoder |
| `(byte) value` from `chars()` then Base64 | Truncates high bits; not UTF-8 | Encode text to bytes first |
| `charAt(i)` to retrieve an emoji | Returns only one UTF-16 unit | Use `codePointAt(index)` and offsets |
| `substring(0,n)` to take `n` code points | `n` is a UTF-16 index | Use `offsetByCodePoints` |
| `codePointAt(i+1)` to step one code point | Step may land in the middle of a pair | Use `Character.charCount(cp)` / `offsetByCodePoints` |
| `Character.isLetter(char)` for supplementary chars | `char` holds only half of the pair | Use the `isLetter(int)` overload |
| Filtering out surrogates from `chars` | Deletes valid emojis too | Validate pairs; do not filter blindly |
| Assuming `codePoints()` always emits valid scalar values | Unpaired surrogates still appear | Check the `D800..DFFF` range |
| `isValidCodePoint(cp)` to reject unpaired surrogates | Range check is not a scalar check | Also exclude the surrogate range |
| Using `Normalizer` for exact roundtrip | Can change code units | Store the original; normalize a derived copy |
| Mutating `StringBuilder` during terminal stream traversal | Contract is undefined | Take a stable snapshot |
| Creating an `IntStream` and running two terminal ops | Stream is already consumed | Create a fresh stream or materialize |
| Assuming a UTF-16 code unit is always one glyph | Complex fonts/graphemes exist | Separate rendering logic from encoding |
| Assuming UTF-8 is always 1 byte/code point | Non-ASCII takes 2–4 bytes | Encode and measure bytes |
| Using `chars().parallel()` for a stateful parser | Sequence indices/state and side effects are hard to keep safe | Prefer ordered/sequential, avoid mutation |
| Counting ZWJ emojis with `codePoints().count()` | One emoji sequence spans multiple points | Use grapheme rules |
| Hashing/security checks on code units assuming canonical Unicode equivalence | Different representations exist | Define normalization/canonicalization |
| Confusing Java Unicode escapes with source bytes | Escapes are Java source syntax, not payload encoding | Encode text explicitly with a charset |

## 21. Testing Checklist for `CharSequence.chars()`

Tests should include at least the following cases:

- [ ] Empty string: `length == chars.count == codePoints.count == 0`.
- [ ] Pure ASCII: each code unit matches each code point, without generalizing that rule to Unicode overall.
- [ ] Precomposed BMP Vietnamese letters: `é` or `ế` is typically one code unit/code point.
- [ ] Supplementary emoji: `"😀"` has two UTF-16 units and one code point.
- [ ] Mixed ASCII + emoji + Vietnamese string: counts and byte sizes differ accurately.
- [ ] Isolated high surrogate: `codePoints()` preserves the surrogate value without turning it into an emoji.
- [ ] Isolated low surrogate: remains an `int` in the surrogate range.
- [ ] Adjacent high and low: `codePoints()` combines them into one supplementary code point.
- [ ] `Character.isLetter(int)` for supplementary letters vs. `isLetter(char)` on the high surrogate yield different results.
- [ ] `String.offsetByCodePoints` returns a **UTF-16 index**, not a code point count.
- [ ] Splitting a surrogate pair at a boundary via `substring` does not ensure well-formed text.
- [ ] Safe chunking by UTF-16 unit limit round-trips accurately without inserting separators.
- [ ] `maxUnits` too small to hold a pair: explicit rejection policy or alternative design exists.
- [ ] Combining marks: composed/decomposed forms can differ in code point count.
- [ ] ZWJ emojis: code point count is not grapheme count.
- [ ] UTF-8 then Base64 encode and roundtrip decode for well-formed strings.
- [ ] Invalid UTF-16 during encoding has a consistent REPORT/REPLACE policy.
- [ ] `StringBuilder` mutated before terminal operation can be observed; mutating during terminal operation violates contract.
- [ ] Streams are not reused across two terminal operations.
- [ ] `chars().sum()` is not used as a Unicode checksum/hash or collation order without a specification.
- [ ] Code unit counts and byte counts are stored separately if a system enforces both limits.
- [ ] Across Unicode versions/`BreakIterator` behaviors, test actual UI emojis/graphemes.

### 21.1. Why Not Test with Just One Emoji?

Testing only with `U+1F600` verifies surrogate pairs, yet **does not** test combining marks, ZWJ, variation selectors, skin-tone modifiers, or regional indicator flags. Testing only with BMP Vietnamese can accidentally make `length == codePoints.count` and mislead learners into thinking the two APIs are always identical.

Combine tests with **diverse inputs** and explicit expected unit/point/byte counts. Avoid tests depending on how a terminal renders emojis since fonts/OSes vary; comparing hex values or code points is far more stable.

## 22. Java 17+: Contract Test Suite

Create the file **`CharSequenceBoundaryChecks.java`**. This test program **does not depend on the `-ea` flag**, because every invariant uses `check` throwing `AssertionError` on failure:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public class CharSequenceBoundaryChecks {
    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static boolean hasUnpaired(String s) {
        return s.codePoints()
                .anyMatch(cp -> cp >= 0xD800 && cp <= 0xDFFF);
    }

    public static void main(String[] args) {
        String text = "A\uD83D\uDE00\u1EBF";

        check(text.length() == 4, "UTF-16 length");
        check(text.chars().count() == 4, "chars count");
        check(text.codePoints().count() == 3, "point count");
        check(text.getBytes(StandardCharsets.UTF_8).length == 8,
                "UTF-8 bytes");
        System.out.println("Units versus points: PASS");

        int[] units = text.chars().toArray();
        int[] points = text.codePoints().toArray();

        check(units[1] == 0xD83D, "high surrogate");
        check(units[2] == 0xDE00, "low surrogate");
        check(points[1] == 0x1F600, "supplementary point");
        System.out.println("Surrogate pairing: PASS");

        String indexed = "A\uD83D\uDE00B";
        int safeEnd = indexed.offsetByCodePoints(0, 2);

        check(safeEnd == 3, "offset");
        check(indexed.substring(0, safeEnd)
                .codePoints().count() == 2, "safe substring");
        check(Character.isHighSurrogate(
                indexed.substring(0, 2).charAt(1)),
                "broken half-pair not detected");
        System.out.println("Code-point offset: PASS");

        check(hasUnpaired("X\uD83DY"), "high alone");
        check(hasUnpaired("X\uDE00Y"), "low alone");
        check(!hasUnpaired("\uD83D\uDE00"), "valid pair");
        System.out.println("Malformed UTF-16: PASS");

        String composed = "\u00E9";
        String decomposed = "e\u0301";

        check(!composed.equals(decomposed), "raw distinct");
        check(Normalizer.normalize(
                    composed, Normalizer.Form.NFC)
                .equals(Normalizer.normalize(
                    decomposed, Normalizer.Form.NFC)),
                "normalized equivalent");
        System.out.println("Normalization: PASS");

        String letter = "\uD801\uDC00";
        check(Character.isLetter(letter.codePointAt(0)),
                "supplementary letter");
        check(!Character.isLetter(letter.charAt(0)),
                "char overload should see high surrogate");
        System.out.println("Character overload: PASS");

        System.out.println("All checks: PASS");
    }
}
```

Run:

```bash
javac --release 17 CharSequenceBoundaryChecks.java
java CharSequenceBoundaryChecks
```

**Stdout:**

```text
Units versus points: PASS
Surrogate pairing: PASS
Code-point offset: PASS
Malformed UTF-16: PASS
Normalization: PASS
Character overload: PASS
All checks: PASS
```

This test suite verifies **the core contract of `chars()`**, surrogate pairing, UTF-16 indexing, ill-formed data detection, and Unicode normalization/case classification. It does not verify **grapheme segmentation** across every Unicode version—that is a separate concern requiring real test datasets and corresponding rule sources.

## 23. Review Questions

1. Does `CharSequence.chars()` return `Stream<Character>`, `IntStream`, or `Stream<String>`?
2. Is each element of `chars()` a UTF-16 unit or a Unicode code point?
3. Why does `chars()` zero-extend from `char` to `int`?
4. How do `"😀".chars().count()` and `"😀".codePoints().count()` differ?
5. Is `String.length()` the number of user-perceived characters?
6. When `codePoints()` encounters an isolated high surrogate, does it reject input automatically or emit a separate value?
7. Can `Character.isValidCodePoint(0xD800)` alone reject unpaired surrogates?
8. Does `String.codePointAt(index)` take a code point index or a UTF-16 index?
9. If you take `substring(0,2)` from `"A😀B"`, what is the trailing part?
10. To safely take the first two code points of `"A😀B"`, which API should you use?
11. Why can `Character.isLetter(char)` miss supplementary letters?
12. Does `chars().count()` equal `getBytes(UTF_8).length`?
13. To produce Base64 from a Unicode String, which step comes first?
14. Can one grapheme cluster contain multiple code points?
15. Are `"é"` and `"e\u0301"` equal under `String.equals`? Can you normalize to compare them?
16. When obtaining a stream from `StringBuilder`, can mutations **before** the terminal operation appear in the stream?
17. Can you mutate a `StringBuilder` from inside a `chars().forEach` callback traversing it?
18. Is `LongAdder` related to `CharSequence.chars()`, or is it a separate concurrency topic?
19. If the limit is 30,000 UTF-16 units, should you use code point count or `length()`?
20. Why check high+low surrogates when splitting chunks by a code unit limit?
21. Does `StringBuilder.appendCodePoint` solve grapheme counting?
22. When validating display names or passwords, which units and policies must be specified clearly?

**Suggested answers:** (1) `IntStream`. (2) UTF-16 code unit. (3) `char` is unsigned 16-bit, so it widens to a non-negative `int`. (4) Two units vs. one code point. (5) No. (6) Emits a separate surrogate value without rejecting input. (7) No; you must also check the surrogate range. (8) UTF-16 units. (9) An isolated high surrogate after A. (10) `offsetByCodePoints(0,2)` then `substring`. (11) It sees only half of the pair. (12) No; bytes depend on charset encoding. (13) `getBytes(StandardCharsets.UTF_8)` then Base64 encode. (14) Yes, such as combining marks and ZWJ emojis. (15) Raw is false; NFC can yield the same canonical string. (16) Yes, due to late binding. (17) No, the contract is undefined. (18) Not directly related; `LongAdder` is for concurrent accumulation/statistics. (19) `String.length()` while avoiding splitting surrogates. (20) To preserve supplementary code points intact. (21) No; it only appends a code point to `StringBuilder`. (22) Units/points/bytes/graphemes, charset, normalization, Unicode version, locale, and input boundaries.

**Conclusion:** `CharSequence.chars()` is a tool for iterating **UTF-16 code units** widened to `int`, not a general tool to "iterate all Unicode characters." When intact supplementary Unicode code points are needed, use `codePoints()` or `codePointAt`/`offsetByCodePoints`; when user-perceived characters are needed, consider **grapheme segmentation**; when Base64 or transport limits are needed, convert `String` to **bytes with an explicit charset** first. Always handle surrogate pairs, malformed data, and mutable `CharSequence` instances under traversal carefully. Choosing the right unit prevents splitting emojis, miscounting lengths, misclassifying Unicode, or corrupting data during encoding.

## Current Official Java References

- `CharSequence`: contract of `chars()`, `codePoints()`, late binding, and unpaired surrogates — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/CharSequence.html
- `String`: `length`, `charAt`, `codePointAt`, `codePointCount`, `offsetByCodePoints`, `substring` — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html
- `Character`: UTF-16 representation, surrogate pairs, `toCodePoint`, `toChars`, `isLetter(int)` — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Character.html
- `StringBuilder`: mutable text, `appendCodePoint`, code-point access — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/StringBuilder.html
- `StandardCharsets` and `CharsetEncoder`: UTF-8, malformed input, and error policies — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html and https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetEncoder.html
- `Base64`: encoding/decoding byte arrays and Base64 ASCII representation — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Base64.html
- `Normalizer`: Unicode normalization — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/Normalizer.html
- `BreakIterator`: text boundary analysis depending on language/Unicode version — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/BreakIterator.html
- `IntStream`: primitive stream and terminal operations — https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/IntStream.html
