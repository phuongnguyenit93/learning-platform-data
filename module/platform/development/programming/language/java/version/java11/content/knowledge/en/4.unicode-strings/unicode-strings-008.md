# Character.toString(int) and Unicode Code Points (Java 11)

In Java 11, `Character.toString(int codePoint)` creates a `String` representing **a single Unicode code point**. This method was added in **Java 11** and remains useful in modern Java, especially for characters outside the Basic Multilingual Plane (BMP), such as the emoji 🚀 (U+1F680). The key point is that **one code point does not necessarily correspond to one Java `char` value**.

This lesson belongs to the **Unicode Strings** topic. The examples use Java 11 APIs that remain supported and can compile on vendor-maintained JDKs (such as JDK 25 LTS or JDK 21 LTS if the toolchain is verified). You do not need to install an out-of-support Java 11 runtime just to learn this API.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **Unicode code point**, **Unicode scalar value**, **UTF-16 code unit**, and `char`.
2. Explain why `Character.toString(0x1F680).length() == 2` even though it represents **one code point**.
3. Use `Character.toString(int)` properly and distinguish it from `Character.toString(char)`.
4. Access and traverse strings with `String.codePointAt`, `String.codePoints()`, `Character.charCount`, and `String.codePointCount` without splitting surrogate pairs in half.
5. Validate values, handle out-of-range values, and identify **surrogate code points** unsuitable as Unicode scalar values.
6. Recognize that **code point count** and **user-perceived character count** can differ.

## 2. Four concepts to keep separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Unicode code point** | A numeric value in the range `U+0000` to `U+10FFFF`. | `U+0041` is letter A, `U+1F680` is 🚀. |
| **Unicode scalar value** | A code point **excluding the surrogate range** `U+D800..U+DFFF`. | `U+1F680` is a scalar value; `U+D800` is not. |
| **UTF-16 code unit** | A **16-bit** unit used to encode UTF-16 strings. | 🚀 requires **two** code units: `D83D DE80`. |
| **Java `char`** | A 16-bit primitive type holding **one UTF-16 code unit**. | `'A'` fits in one `char`; 🚀 cannot fit in a single `char`. |

Java `String` represents text in **UTF-16 code units** when accessed through APIs such as `length()` or `charAt(index)`. Therefore:

- `String.length()` counts **UTF-16 code units**, not necessarily Unicode code points.
- `String.charAt(i)` retrieves **one** UTF-16 unit, which may be **half of a surrogate pair**.
- `String.codePointAt(i)` retrieves a code point starting at UTF-16 index `i`; if a valid surrogate pair sits there, the method combines them into one `int` value.
- `String.codePointCount(begin, end)` counts code points in the specified range; `begin` and `end` are still **UTF-16 indices**.
- `Character.charCount(cp)` returns **1** for a BMP code point or **2** for a supplementary code point, helping advance the UTF-16 index by the right step.

### Why are surrogate pairs necessary?

The BMP covers positions `U+0000..U+FFFF` (excluding the surrogate range, which are not scalar values). Characters with code points from `U+10000` to `U+10FFFF` are encoded in UTF-16 using **two `char`s**: a **high surrogate** in `D800..DBFF` and a **low surrogate** in `DC00..DFFF`.

For example, 🚀 has code point `U+1F680`; its UTF-16 representation is:

```text
Unicode code point : U+1F680
UTF-16 high surrogate: U+D83D
UTF-16 low surrogate : U+DE80
String.length()     : 2
Code point count    : 1
```

That is the foundation for understanding `Character.toString(int)`.

## 3. Core API: `Character.toString(int codePoint)`

Signature in Java 11:

```java
public static String toString(int codePoint)
```

The method takes **an `int` representing a code point** and returns a `String`:

- For a BMP code point, the string has `length() == 1` (one UTF-16 code unit).
- For a supplementary code point, the string has `length() == 2` (a high/low surrogate pair).
- If the value is less than `0` or greater than `0x10FFFF`, the method throws `IllegalArgumentException`.
- The method **does not convert the number into decimal digits**. `Character.toString(65)` produces `"A"`, whereas `Integer.toString(65)` produces `"65"`.
- Inputs in the surrogate range `U+D800..U+DFFF` still lie within the **code point range accepted by this API**, but produce a string containing an **unpaired surrogate**, which is not a valid Unicode scalar value for normal text interchange; see the validation section.

Example:

```java
String letter = Character.toString(0x0041);   // "A", length = 1
String rocket = Character.toString(0x1F680); // "🚀", length = 2
String digits = Integer.toString(65);        // "65", length = 2
```

The comments in the example are explanatory; see the following standalone program to run and verify the output yourself.

### Distinguishing the two overloads

| Call | Overload | Result |
| --- | --- | --- |
| `Character.toString('A')` | `toString(char)` | String `"A"`, length one code unit |
| `Character.toString(0x0041)` | `toString(int)` | String `"A"`, length one code unit |
| `Character.toString(0x1F680)` | `toString(int)` | String representing 🚀, length two code units |
| `Character.toString(rocket.charAt(0))` | `toString(char)` | Only the high surrogate of 🚀, **not** the complete 🚀 character |

**Rule:** when handling any Unicode character, including outside the BMP, use an **`int` code point**. Casting a code point beyond the BMP to `char` loses information; casting does not produce a complete surrogate pair.

## 4. Runnable example: one code point yet two `char`s

Create the file **`CodePointDemo.java`**:

```java
public class CodePointDemo {
    public static void main(String[] args) {
        int letterCodePoint = 0x0041;
        int rocketCodePoint = 0x1F680;

        String letter = Character.toString(letterCodePoint);
        String rocket = Character.toString(rocketCodePoint);

        System.out.println("Letter: " + letter);
        System.out.println("Letter UTF-16 units: " + letter.length());
        System.out.printf("Rocket code point: U+%06X%n",
                rocket.codePointAt(0));
        System.out.println("Rocket UTF-16 units: " + rocket.length());
        System.out.printf("UTF-16 pair: %04X %04X%n",
                (int) rocket.charAt(0), (int) rocket.charAt(1));
        System.out.println("Rocket code point count: " +
                rocket.codePointCount(0, rocket.length()));
        System.out.println("Supplementary: " +
                Character.isSupplementaryCodePoint(rocketCodePoint));
        System.out.println("Equivalent to toChars: " +
                rocket.equals(new String(
                        Character.toChars(rocketCodePoint))));
    }
}
```

Use a **supported JDK whose `javac` supports `--release 11`**:

```sh
javac --release 11 CodePointDemo.java
java CodePointDemo
```

**Exact stdout:**

```text
Letter: A
Letter UTF-16 units: 1
Rocket code point: U+01F680
Rocket UTF-16 units: 2
UTF-16 pair: D83D DE80
Rocket code point count: 1
Supplementary: true
Equivalent to toChars: true
```

The example intentionally prints hex codes rather than relying on the terminal's ability to render emoji. If you try `System.out.println(rocket)`, the 🚀 symbol will appear when the console, font, and text pipeline support it.

**Explanation:**

1. `0x0041` is letter A, inside the BMP, so `letter.length() == 1`.
2. `0x1F680` is a supplementary code point; `Character.toString(int)` automatically generates the **correct surrogate pair**, without requiring the programmer to compute it manually.
3. `rocket.length() == 2` because `length()` counts code units; `rocket.codePointCount(0, rocket.length()) == 1` because the two code units combine into one code point.
4. `rocket.charAt(0)` returns high surrogate `D83D` and `rocket.charAt(1)` returns low surrogate `DE80`. Printing half of a surrogate alone does not represent a complete Unicode character.
5. `Character.toChars(int)` is still a valid API: it returns a UTF-16 `char[]`, whereas `Character.toString(int)` directly returns a `String`. Choose whichever fits the output type you need.

**Checkpoint:** the same character can have `length() == 2` while `codePointCount(...) == 1`. Do not use `String.length()` to infer code point count if the string contains characters outside the BMP.

## 5. Traversing strings properly by code point

Consider the string `A🚀B`:

- `A` takes 1 code unit.
- 🚀 takes 2 code units.
- `B` takes 1 code unit.

In total there are **4 code units** but only **3 code points**. Iterating per `char` encounters 4 elements because 🚀's surrogate pair is split in two.

Create the file **`CodePointWalk.java`**:

```java
import java.util.stream.Collectors;

public class CodePointWalk {
    public static void main(String[] args) {
        String sample = "A" + Character.toString(0x1F680) + "B";

        System.out.println("UTF-16 length: " + sample.length());
        System.out.println("Code points: " +
                sample.codePointCount(0, sample.length()));

        int index = 0;
        while (index < sample.length()) {
            int codePoint = sample.codePointAt(index);
            int units = Character.charCount(codePoint);

            System.out.printf("index=%d codePoint=U+%04X units=%d%n",
                    index, codePoint, units);
            index += units;
        }

        String rebuilt = sample.codePoints()
                .mapToObj(Character::toString)
                .collect(Collectors.joining());

        System.out.println("Rebuilt equals original: " +
                sample.equals(rebuilt));
    }
}
```

Run:

```sh
javac --release 11 CodePointWalk.java
java CodePointWalk
```

**Exact stdout:**

```text
UTF-16 length: 4
Code points: 3
index=0 codePoint=U+0041 units=1
index=1 codePoint=U+1F680 units=2
index=3 codePoint=U+0042 units=1
Rebuilt equals original: true
```

### Why does the index jump from 1 to 3?

`String.codePointAt(index)` takes **the index of the first UTF-16 code unit**, not the code point ordinal. At `index=1`, the value is 🚀 which requires **two** code units, so you must add `Character.charCount(codePoint) == 2` to reach `index=3`.

### When to use `String.codePoints()`?

`sample.codePoints()` returns an `IntStream` of code points, very convenient when you want to **filter, map, summarize, or rebuild text**. The `mapToObj(Character::toString)` step shows how to convert each `int` code point into a `String` using the Java 11 API.

With large amounts of data, if the goal is only to **concatenate code points into a string**, using `StringBuilder.appendCodePoint(int)` directly is also appropriate and avoids allocating a separate `String` per element:

```java
StringBuilder builder = new StringBuilder();
sample.codePoints().forEach(cp -> builder.appendCodePoint(cp));
String copied = builder.toString();
System.out.println(copied.equals(sample)); // true
```

This is a **code snippet placed inside a method** where `sample` already exists, not a standalone Java program. `StringBuilder.appendCodePoint` remains valid in modern Java and properly handles surrogate pairs when appending supplementary code points.

## 6. Valid code point values and Unicode scalar values

`Character.toString(int)` only throws `IllegalArgumentException` when the value falls **outside** the code point range Java accepts: `0..0x10FFFF`.

However, that range includes `U+D800..U+DFFF`, reserved for **UTF-16 surrogates**. This is a very easy detail to trip over:

- `Character.isValidCodePoint(0xD800)` returns `true` because `0xD800` lies within the integer code point range.
- `0xD800` **is not a Unicode scalar value**, so it does not represent a normal standalone Unicode character.
- `Character.toString(0xD800)` does not necessarily throw an error; it produces a string containing an **unpaired surrogate**. Such a string can cause issues during encoding, data interchange, or display.
- If data is used as **externally exchanged Unicode text**, require a **scalar value**: a valid code point **not in the surrogate range**.

### Example checking the right condition

Create the file **`CodePointValidation.java`**:

```java
public class CodePointValidation {
    private static boolean isUnicodeScalarValue(int codePoint) {
        return Character.isValidCodePoint(codePoint)
                && !(codePoint >= Character.MIN_SURROGATE
                && codePoint <= Character.MAX_SURROGATE);
    }

    public static void main(String[] args) {
        System.out.println("U+1F680 valid: " +
                Character.isValidCodePoint(0x1F680));
        System.out.println("U+D800 valid: " +
                Character.isValidCodePoint(0xD800));
        System.out.println("U+D800 scalar: " +
                isUnicodeScalarValue(0xD800));
        System.out.println("U+110000 valid: " +
                Character.isValidCodePoint(0x110000));

        try {
            Character.toString(0x110000);
        } catch (IllegalArgumentException e) {
            System.out.println("Invalid code point rejected");
        }
    }
}
```

Run:

```sh
javac --release 11 CodePointValidation.java
java CodePointValidation
```

**Exact stdout:**

```text
U+1F680 valid: true
U+D800 valid: true
U+D800 scalar: false
U+110000 valid: false
Invalid code point rejected
```

**Do not confuse three levels of checking:**

1. **Within the numeric code point range:** `Character.isValidCodePoint(cp)`.
2. **Is a Unicode scalar value:** condition (1) **and outside the surrogate range**.
3. **Is a character defined in a specific Unicode version:** an additional check such as `Character.isDefined(cp)`, affected by the JDK's Unicode data. Not every scalar value is an assigned character; not every application needs `isDefined`.

If an input string contains a lone surrogate, `String.codePoints()` and `String.codePointCount(...)` can still record that value as **one element**; they **do not automatically repair malformed UTF-16 data**. Applications receiving external text need explicit rules for handling malformed input or normalizing according to protocol.

## 7. Code points are not synonymous with user-perceived characters

Unicode supports **combining marks**, **variation selectors**, **zero-width joiners (ZWJ)**, and various character-joining mechanisms. A **grapheme cluster** (a unit perceived by users as a single character) can consist of **multiple code points**.

For example, the letter “é” can be represented in two ways:

- Precomposed form `U+00E9`: one code point.
- Decomposed form `U+0065 U+0301`: letter `e` plus combining acute accent, two code points.

Two strings can look very similar yet differ in Unicode code units and `equals` results if unnormalized. Create **`NormalizationDemo.java`**:

```java
import java.text.Normalizer;

public class NormalizationDemo {
    public static void main(String[] args) {
        String composed = "\u00E9";
        String decomposed = "e\u0301";

        System.out.println("Composed code points: " +
                composed.codePointCount(0, composed.length()));
        System.out.println("Decomposed code points: " +
                decomposed.codePointCount(0, decomposed.length()));
        System.out.println("Raw equals: " +
                composed.equals(decomposed));
        System.out.println("After NFC equals: " +
                composed.equals(
                        Normalizer.normalize(decomposed,
                                Normalizer.Form.NFC)));
    }
}
```

Run:

```sh
javac --release 11 NormalizationDemo.java
java NormalizationDemo
```

**Exact stdout:**

```text
Composed code points: 1
Decomposed code points: 2
Raw equals: false
After NFC equals: true
```

`Normalizer` (an API present in Java 11 and still used) addresses **Unicode representation normalization**, not every linguistic comparison, font rendering, or grapheme cluster boundary issue. This example proves that **code point count is not visible character count either**. If a product needs cursor placement, slicing by user-perceived characters, counting joined emoji, or deep linguistic processing, it needs a solution performing **grapheme segmentation per the current Unicode standard** verified for that requirement; do not rely solely on `codePointCount`.

## 8. Choosing the right API for the task

| Purpose | Suitable API | Notes |
| --- | --- | --- |
| Create a `String` from one code point | `Character.toString(int)` | Added in Java 11, returns 1 or 2 UTF-16 code units. |
| Create a `String` from one `char` | `Character.toString(char)` | Converts only one code unit; does not assemble surrogate pairs. |
| Create a UTF-16 array from a code point | `Character.toChars(int)` | Returns a `char[]` with 1 or 2 elements. |
| Append a code point to a string under construction | `StringBuilder.appendCodePoint(int)` | Useful when processing many consecutive code points. |
| Read a code point at a UTF-16 index | `String.codePointAt(index)` | Watch surrogate-pair boundaries and indices. |
| Traverse code points | `String.codePoints()` | Returns `IntStream`, does not guarantee input validity. |
| Count code points in a range | `String.codePointCount(begin, end)` | `begin`/`end` arguments are still UTF-16 indices. |
| Advance past one code point | `Character.charCount(cp)` or `String.offsetByCodePoints(...)` | Avoid `index++` when iterating strings with supplementary characters. |
| Check Java code point range | `Character.isValidCodePoint(cp)` | Does not exclude the surrogate range. |
| Check Unicode scalar value | `isValidCodePoint(cp)` **and** outside `D800..DFFF` | Needed when only Unicode scalar text is accepted. |
| Normalize Unicode representation form | `Normalizer.normalize(text, Normalizer.Form.NFC)` | Use per data contract; not equivalent to grapheme handling. |

### Understanding performance and safety accurately

- If you already have an `int codePoint` and need a small `String` representing that single character, `Character.toString(int)` is a direct, readable call.
- If looping over thousands of code points to build text, `StringBuilder.appendCodePoint` avoids allocating many intermediate `String`s.
- Avoid `char` or `String.substring(i, i + 1)` to extract characters if `i` might point into a surrogate pair; you risk creating a string with an unpaired surrogate.
- For untrusted input, validate range, surrogates, length, and protocol rules separately; `Character.toString(int)` by itself does not validate overall text validity or semantics.

## 9. Common mistakes

**Mistake 1: “A Java character always has `length() == 1`.”** Incorrect for supplementary characters in UTF-16. For example, 🚀 has `length() == 2` yet is one code point.

**Mistake 2: “`char` can store every Unicode code point.”** `char` holds only a 16-bit code unit. To represent any code point, use `int`; inside a `String`, two code units may be required.

**Mistake 3: “`Character.toString(int)` is like `Integer.toString(int)`.”** No. `Character.toString(65)` is `"A"`, whereas `Integer.toString(65)` is `"65"`.

**Mistake 4: “`isValidCodePoint` guarantees valid Unicode scalar text.”** No. The surrogate range is valid as a numeric range, but not as scalar values.

**Mistake 5: “`codePointCount` is the grapheme count.”** No. Combining marks and joined emoji can make a single grapheme consist of multiple code points.

**Mistake 6: “Iterating a `String` with `charAt(i)` always yields a complete character.”** No. `charAt` can return half of a surrogate pair. Use `codePointAt` with `charCount`, or `codePoints()` when code points are needed.

**Mistake 7: “If `toString(int)` does not throw, the character is definitely printable.”** No. The code point could be a control character, unassigned, unsupported by the font, or in the surrogate range. Displayability also depends on fonts, console, encoding, and Unicode version.

## 10. Practice exercises

### Exercise 1 — Distinguish code points and code units

Predict:

```java
String a = Character.toString(0x0041);
String b = Character.toString(0x1F680);

System.out.println(a.length());
System.out.println(b.length());
System.out.println(b.codePointCount(0, b.length()));
```

This is a **code snippet placed inside `main`**, not a standalone class. The output in order is:

```text
1
2
1
```

Explain using the terms **BMP**, **supplementary code point**, and **UTF-16 surrogate pair**.

### Exercise 2 — Traverse without corrupting Unicode

For the string `"X" + Character.toString(0x1F680) + "Y"`, print each code point in `U+XXXX` format, one value per line. Expected output: `U+0058`, `U+1F680`, `U+0059`. Compare two approaches: a `codePointAt/charCount` loop and `String.codePoints()`.

### Exercise 3 — Validate Unicode scalars

Write a function `isUnicodeScalarValue(int cp)` and test these values:

| Input | `isValidCodePoint` | Unicode scalar? |
| --- | --- | --- |
| `0x0041` | `true` | `true` |
| `0x1F680` | `true` | `true` |
| `0xD800` | `true` | `false` |
| `0x10FFFF` | `true` | `true` |
| `0x110000` | `false` | `false` |
| `-1` | `false` | `false` |

Explain why checking `Character.isValidCodePoint` alone is insufficient when you want **Unicode scalar values**.

### Exercise 4 — Code point count differs from grapheme count

Run `NormalizationDemo.java`, explain the difference between the two Unicode strings for “é”, and try adding another string with a letter and combining mark. State why `Normalizer` and grapheme segmentation solve **two different problems**.

### Completion checklist

- [ ] Ran the standalone programs on a patched JDK, compiling with `--release 11`.
- [ ] Understand that `Character.toString(int)` was added in Java 11 and returns a `String` of 1 or 2 UTF-16 code units.
- [ ] Correctly interpret `U+1F680`, the `D83D DE80` pair, `length() == 2`, and `codePointCount(...) == 1`.
- [ ] Do not slice a string in the middle of a surrogate pair; use `codePoints()`/`codePointAt` appropriately.
- [ ] Distinguish numerically valid code points, Unicode scalar values, and grapheme clusters.
- [ ] Know when to use `Character.toString(int)`, `Character.toChars(int)`, or `StringBuilder.appendCodePoint(int)`.

## 11. References

1. [Java SE 11 — `Character` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Character.html): `toString(int)` (Since 11), `toString(char)`, `isValidCodePoint`, `charCount`, `toChars`, and surrogate pairs.
2. [Java SE 11 — `String` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html): `length`, `charAt`, `codePointAt`, `codePointCount`, `codePoints`, and `offsetByCodePoints`.
3. [Java SE 11 — `StringBuilder` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/StringBuilder.html): `appendCodePoint(int)`.
4. [Java SE 11 — `Normalizer` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/text/Normalizer.html): NFC/NFD normalization forms.
5. [Unicode Consortium — Glossary](https://www.unicode.org/glossary/): distinguishing code point, scalar value, code unit, and grapheme cluster.

**Practical conclusion:** `Character.toString(int)` converts **a single code point** into a UTF-16 `String`, including code points requiring **two `char`s**. When manipulating Unicode strings, pick **code-point-based** APIs when you need complete Unicode values, additionally validate **scalar values** when accepting external data, and remember that a **grapheme cluster** can span multiple code points.