# Inspecting Length, Code Points, and Invisible Characters in `String` (Java 15+)

> **Context:** **Whitespace** topic of the **Java 15** module. When Java processes text blocks, copy/pasted text, forms, or JSON, invisible characters and Unicode encodings can cause equality checks, length checks, and whitespace trimming to yield surprising results. The rules below remain applicable in modern Java.

## Objectives

- Distinguish **UTF-16 code units**, **Unicode code points**, and **grapheme clusters**.
- Use `length()`, `codePointCount()`, `codePoints()`, `codePointAt()`, and `offsetByCodePoints()` properly.
- Detect tabs, newlines, non-breaking spaces, zero-width characters, and combining marks.
- Accurately understand `isBlank()`, `strip()`, `Character.isWhitespace()`, and `Character.isSpaceChar()`.
- Verify Java 15 text block whitespace using actual `String` values.
- Choose intentional normalization or data-sanitization strategies.

## 1. What Does `String.length()` Count?

`String.length()` returns the **number of UTF-16 code units**; each Java `char` is a 16-bit code unit. It is not the number of Unicode code points, UTF-8 bytes, or user-perceived characters.

- Code points in the **Basic Multilingual Plane (BMP)** normally occupy **1 UTF-16 code unit**.
- Supplementary code points (greater than `U+FFFF`) occupy **2 UTF-16 code units** (a *surrogate pair*).
- One character perceived by the human eye may consist of multiple code points, such as a base letter with a combining accent or an emoji joined by a zero-width joiner.

| Concept | Calculation or standard | Example `A🙂é` |
| --- | --- | --- |
| UTF-16 code units | `s.length()` | **5** |
| Unicode code points | `s.codePointCount(0, s.length())` | **4** |
| Grapheme clusters | Unicode text segmentation algorithm | Typically **3** clusters |

In the example above, the string contains `A` (`U+0041`), emoji `🙂` (`U+1F642`), `e` (`U+0065`), and a combining acute accent (`U+0301`). The emoji occupies two code units; `e` and the acute accent are two code points yet normally display as one cluster.

### 1.1. APIs to distinguish

- `s.charAt(index)` retrieves **one UTF-16 code unit**. It can be one half of a surrogate pair.
- `s.codePointAt(index)` retrieves the code point starting at **UTF-16 index** `index`, combining a surrogate pair when valid.
- `s.codePointCount(beginIndex, endIndex)` counts code points within a **UTF-16** index range, with `endIndex` exclusive.
- `s.codePoints()` produces an `IntStream` iterating sequentially over code points; unlike `s.chars()`, which iterates over UTF-16 code units.
- `s.offsetByCodePoints(index, n)` advances from UTF-16 position `index` by `n` code points and returns the new UTF-16 index.

**Note on malformed data:** `codePointCount()` treats an unpaired lone surrogate as a single value. Therefore, counting code points is **not** a validator for the well-formedness of an entire Unicode string.

### Example 1 — Counting and accessing code points

**File `UnicodeLengthDemo.java`, run with Java 17+:**

~~~java
public class UnicodeLengthDemo {
    public static void main(String[] args) {
        // A + U+1F642 (emoji) + e + U+0301 (combining acute).
        String text = "A" + Character.toString(0x1F642) + "e\u0301";

        System.out.println("length=" + text.length());
        System.out.println("codePoints="
                + text.codePointCount(0, text.length()));
        System.out.printf("charAt(1)=U+%04X%n", (int) text.charAt(1));
        System.out.printf("codePointAt(1)=U+%04X%n", text.codePointAt(1));
        System.out.println("nextIndex="
                + text.offsetByCodePoints(1, 1));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 UnicodeLengthDemo.java
java UnicodeLengthDemo
~~~

**Exact output:**

~~~text
length=5
codePoints=4
charAt(1)=U+D83D
codePointAt(1)=U+1F642
nextIndex=3
~~~

`charAt(1)` returns the high surrogate `U+D83D` rather than the entire emoji. `codePointAt(1)` returns `U+1F642`. Advancing one code point from UTF-16 position `1` leads to position `3` because the emoji occupies two code units.

**Caution:** The parameter `n` in `codePointAt(n)` is a UTF-16 index, **not** the index of the `n`-th code point. To access the `n`-th code point, call `offsetByCodePoints(0, n)` first (and check bounds).

## 2. "Whitespace" Differs from "Invisible Characters"

A character can be invisible, look like an ordinary space, affect layout, or affect how characters join. Not all of them belong to the same Unicode category.

| Unicode | Name | Meaning | `isWhitespace` | `isSpaceChar` |
| --- | --- | --- | --- | --- |
| `U+0020` | SPACE | Ordinary space | `true` | `true` |
| `U+0009` | TAB | Horizontal tab | `true` | `false` |
| `U+000A` | LF | Line feed | `true` | `false` |
| `U+000D` | CR | Carriage return | `true` | `false` |
| `U+00A0` | NO-BREAK SPACE | Non-breaking space | `false` | `true` |
| `U+202F` | NARROW NO-BREAK SPACE | Narrow non-breaking space | `false` | `true` |
| `U+2003` | EM SPACE | Unicode em space | `true` | `true` |
| `U+200B` | ZERO WIDTH SPACE | Zero-width word-break opportunity | `false` | `false` |
| `U+200D` | ZERO WIDTH JOINER | Supports joining characters/emojis | `false` | `false` |
| `U+0301` | COMBINING ACUTE ACCENT | Combining mark on preceding character | `false` | `false` |

The APIs have different contracts:

- `Character.isWhitespace(int)` uses Java's definition of **Java whitespace**, which includes tab, CR, LF, and many Unicode spaces, yet **excludes** certain non-breaking spaces such as `U+00A0`, `U+2007`, and `U+202F`.
- `Character.isSpaceChar(int)` checks the Unicode categories `SPACE_SEPARATOR`, `LINE_SEPARATOR`, and `PARAGRAPH_SEPARATOR`. It recognizes NBSP without recognizing tabs.
- `Character.isISOControl(int)` identifies many control characters, yet does not cover Unicode format characters such as `U+200B`.
- `Character.getType(cp) == Character.FORMAT` identifies certain format characters such as `U+200B` and `U+200D`, yet **does not mean those characters must be deleted**.

### Example 2 — Observing the two whitespace categories accurately

**File `WhitespaceCategoryDemo.java`:**

~~~java
public class WhitespaceCategoryDemo {
    public static void main(String[] args) {
        int[] samples = {0x0020, 0x0009, 0x00A0,
                         0x2003, 0x200B, 0x200D};

        for (int cp : samples) {
            System.out.printf("U+%04X whitespace=%s spaceChar=%s%n",
                cp,
                Character.isWhitespace(cp),
                Character.isSpaceChar(cp));
        }
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 WhitespaceCategoryDemo.java
java WhitespaceCategoryDemo
~~~

**Exact output:**

~~~text
U+0020 whitespace=true spaceChar=true
U+0009 whitespace=true spaceChar=false
U+00A0 whitespace=false spaceChar=true
U+2003 whitespace=true spaceChar=true
U+200B whitespace=false spaceChar=false
U+200D whitespace=false spaceChar=false
~~~

When validating or cleaning text, select the allowed character category **according to requirements**, and do not use those two APIs interchangeably.

## 3. Detecting Invisible Characters by Unicode Code Point

`System.out.println(s)` is not guaranteed to reveal NBSP, tabs, trailing spaces, ZWSP, or a trailing newline. Whenever two strings look identical yet `equals()` returns `false`, print the **`U+XXXX` code of every code point**.

### Example 3 — Auditing a string containing NBSP, ZWSP, TAB, and LF

**File `InvisibleCharacterAudit.java`:**

~~~java
import java.util.Locale;
import java.util.stream.Collectors;

public class InvisibleCharacterAudit {
    public static void main(String[] args) {
        // A, NBSP, B, ZWSP, C, TAB, D, LF.
        String input = "A\u00A0B\u200BC\tD\n";

        String unicode = input.codePoints()
                .mapToObj(cp -> String.format(Locale.ROOT, "U+%04X", cp))
                .collect(Collectors.joining(" "));

        System.out.println("length=" + input.length());
        System.out.println("codePoints="
                + input.codePointCount(0, input.length()));
        System.out.println(unicode);
        System.out.println("hasNBSP=" + input.contains("\u00A0"));
        System.out.println("hasZWSP=" + input.contains("\u200B"));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 InvisibleCharacterAudit.java
java InvisibleCharacterAudit
~~~

**Exact output:**

~~~text
length=8
codePoints=8
U+0041 U+00A0 U+0042 U+200B U+0043 U+0009 U+0044 U+000A
hasNBSP=true
hasZWSP=true
~~~

Here every code point is in the BMP, so both counts equal **8**, even though the string contains several hard-to-see characters. If supplementary code points such as emojis are present, the UTF-16 code unit count can exceed the code point count.

**Data debugging workflow:**

1. Preserve the original input value before trimming or normalizing.
2. Print `length()`, `codePointCount()`, and the `U+XXXX` list.
3. Identify the code point causing the mismatch and what role it plays in the data format being processed.
4. Convert/delete only when the data specification permits.
5. Retest both ordinary inputs and inputs containing special whitespace/Unicode.

For sensitive data, you can log the categories and counts of unusual code points instead of logging full user content.

## 4. How Do `isEmpty()`, `isBlank()`, and `strip()` Differ?

| Expression | Result | Explanation |
| --- | --- | --- |
| `"".isEmpty()` | `true` | Length is 0 |
| `" ".isEmpty()` | `false` | Contains one `U+0020` |
| `" ".isBlank()` | `true` | Contains only Java whitespace |
| `"\t\n".isBlank()` | `true` | TAB and LF are Java whitespace |
| `"\u00A0".isBlank()` | `false` | NBSP is not Java whitespace |
| `"\u200B".isBlank()` | `false` | ZWSP is not Java whitespace |

- `isEmpty()` checks only `length() == 0`.
- `isBlank()` returns `true` if empty or all code points satisfy `Character.isWhitespace`.
- `strip()` removes Java whitespace from **leading and trailing edges**, not from the middle of the string.
- `stripLeading()` and `stripTrailing()` trim only one side.
- `strip()` does **not** remove NBSP `U+00A0` or ZWSP `U+200B` by default.

### Example 4 — A case `strip()` does not handle

**File `WhitespaceCleaningDemo.java`:**

~~~java
public class WhitespaceCleaningDemo {
    public static void main(String[] args) {
        String normal = " \tJava\n";
        String emSpace = "\u2003Java\u2003";
        String noBreak = "\u00A0Java\u00A0";

        System.out.println(normal.strip().equals("Java"));
        System.out.println(emSpace.strip().equals("Java"));
        System.out.println(noBreak.strip().equals("Java"));

        // Convert NBSP only if the data contract allows it.
        String converted = noBreak.replace('\u00A0', ' ').strip();
        System.out.println(converted.equals("Java"));

        System.out.println("\t\n".isBlank());
        System.out.println("\u00A0".isBlank());
        System.out.println("\u200B".isBlank());
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 WhitespaceCleaningDemo.java
java WhitespaceCleaningDemo
~~~

**Exact output:**

~~~text
true
true
false
true
true
false
false
~~~

Converting `U+00A0` to `U+0020` via `replace()` loses the **non-breaking** property. Perform this only when explicitly desired, such as for a simple identifier field. Do not delete all zero-width characters in natural-language text because `U+200D` can participate in emoji/script joining.

### 4.1. Distinguish Java's `\s` from regex `\\s`

- Inside a Java literal or text block, the `\s` escape means **one `U+0020` space**.
- The literal `"\\s"` produces the regex `\s` when used with `java.util.regex.Pattern`.
- Regex `\s` in default mode does not cover all Unicode whitespace. `Pattern.UNICODE_CHARACTER_CLASS` expands the character class per Unicode, yet still does not align identically with `Character.isWhitespace`.

Therefore, do not assume a regex call like `replaceAll("\\s", "")` removes all NBSP, ZWSP, and format characters. Inspect actual code point categories and pick a handling policy accordingly.

## 5. Java 15 Text Blocks: Indentation, Trailing Spaces, and LF

A text block produces an ordinary `String`. Its value is processed by normalizing source line terminators to LF (`U+000A`), stripping incidental indentation/trailing whitespace, and then translating escape sequences.

- The newline immediately after the opening `"""` is syntactic and does not add a leading LF to the value.
- When the closing `"""` is **on its own line**, the value normally has a **trailing LF**.
- When the closing delimiter is right at the end of the content line, the value can **lack a trailing LF**.
- Trailing spaces on a line are normally stripped as incidental whitespace; the `\s` escape preserves one literal space.

### Example 5 — Verifying text block value and length

**File `TextBlockWhitespaceDemo.java`:**

~~~java
public class TextBlockWhitespaceDemo {
    public static void main(String[] args) {
        String block = """
            A\s
            B
            """;

        System.out.println(block.equals("A \nB\n"));
        System.out.println("length=" + block.length());
        System.out.println(block.endsWith("\n"));
        System.out.println(block.equals("A\nB\n"));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 TextBlockWhitespaceDemo.java
java TextBlockWhitespaceDemo
~~~

**Exact output:**

~~~text
true
length=5
true
false
~~~

The actual value is `"A \nB\n"`: character `A`, space, LF, `B`, LF — totaling **5 UTF-16 code units**. Without `\s`, the trailing space on the line is not preserved as above.

To omit the trailing LF, place the closing delimiter directly after the last content. The following snippet is merely **illustrative code placed inside a Java method**:

~~~java
String noTrailingLf = """
    A
    B""";
System.out.println(noTrailingLf.equals("A\nB")); // true
~~~

When text blocks are used for SQL, JSON, or multi-line messages, compare strictly against the expected string with `equals()` and print `U+XXXX` codes when needed. Inspecting indentation in an editor is insufficient to confirm the value.

## 6. Combining Marks and Unicode Normalization

Some strings look visually identical yet have different contents:

- `"\u00E9"`: precomposed `é` character, one code point `U+00E9`.
- `"e\u0301"`: `e` (`U+0065`) + combining acute accent (`U+0301`), two code points.

`String.equals()` **does not automatically normalize Unicode**. If business logic requires treating these two forms as equivalent, you can use `java.text.Normalizer` with form NFC (when the data allows).

### Example 6 — Comparing after NFC normalization

**File `UnicodeNormalizationDemo.java`:**

~~~java
import java.text.Normalizer;

public class UnicodeNormalizationDemo {
    public static void main(String[] args) {
        String decomposed = "e\u0301";
        String composed = "\u00E9";

        System.out.println(decomposed.length());
        System.out.println(composed.length());
        System.out.println(decomposed.equals(composed));

        String normalized = Normalizer.normalize(
                decomposed, Normalizer.Form.NFC);
        System.out.println(normalized.equals(composed));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 UnicodeNormalizationDemo.java
java UnicodeNormalizationDemo
~~~

**Exact output:**

~~~text
2
1
false
true
~~~

**Do not normalize unconditionally:** Technical identifiers, data requiring byte preservation, digital signatures, or specialized text may require storing strings verbatim. NFC also does not solve grapheme cluster counting; limiting "user-visible characters" requires proper Unicode grapheme segmentation rules.

## 7. Which Tool Fits Which Need?

| Need | Suitable tool | Limitation |
| --- | --- | --- |
| Truly empty string | `isEmpty()` | NBSP/ZWSP still make the string non-empty |
| String containing only Java whitespace | `isBlank()` | Does not treat NBSP/ZWSP as blank |
| Trim Java whitespace at both ends | `strip()` | Does not automatically strip NBSP/ZWSP |
| UTF-16 code unit count | `length()` | Supplementary emojis usually take 2 |
| Code point count | `codePointCount(0, length())` | Does not measure grapheme clusters |
| Iterate code points | `codePoints()` | Not equivalent to iterating visible characters |
| Get code point at a UTF-16 index | `codePointAt(index)` | Watch for surrogate pairs |
| Classify Java whitespace | `Character.isWhitespace(cp)` | Does not include all invisible characters |
| Classify Unicode space characters | `Character.isSpaceChar(cp)` | TAB/LF are not in this category |
| Find format characters | `Character.getType(cp)` | Must not blindly strip all FORMAT characters |
| Compare after Unicode normalization | `Normalizer.normalize(..., Form.NFC)` | Only per business specification |
| Measure UTF-8 byte length | `s.getBytes(StandardCharsets.UTF_8).length` | Differs from `length()` and code point count |
| Count visible character clusters | Unicode grapheme segmentation | Requires appropriate specification and version |

## 8. Common Mistakes and Exercises

**Mistakes to avoid:** Using `charAt(i)` to process arbitrary Unicode characters; confusing `length()` with emoji or visible character count; assuming `strip()` deletes every kind of space; using `isBlank()` to detect all invisible characters; arbitrarily deleting `U+200B` and `U+200D`; comparing precomposed and decomposed Unicode with `equals()` without defining a normalization policy; forgetting trailing LF or trailing spaces in text blocks.

**Question 1.** What are `length()` and `codePointCount(0, length())` for `String emoji = Character.toString(0x1F642);`?

Answer: **2** and **1**, due to the surrogate pair.

**Question 2.** What do `"\u00A0".isBlank()` and `"\t".isBlank()` return?

Answer: `false` and `true`; NBSP is not Java whitespace, whereas TAB is.

**Question 3.** Is `"\u200B".length() == 0` true?

Answer: False; ZWSP has zero display width yet still occupies **1 code point and 1 UTF-16 code unit**.

**Question 4.** If a text block differs from an ordinary string solely because of a trailing LF, how can you verify it?

Answer: Compare with `equals()` against the expected value, check `endsWith("\n")`, and print code point values.

**Question 5.** Should you strip all `U+200D` characters from user input?

Answer: No; it can participate in joining characters/emojis and carry visual meaning.

## Key Takeaway

`length()` counts **UTF-16 code units**; `codePointCount()` counts **Unicode code points**; neither guarantees the number of **grapheme clusters**. `isBlank()`, `strip()`, `isWhitespace()`, and `isSpaceChar()` have distinct definitions. When debugging whitespace or invisible-character issues, **print every `U+XXXX` code first**, and only then decide whether to normalize or strip.

## Official Documentation

- [Java SE – String API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html)
- [Java SE – Character API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html)
- [Oracle – Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html)
- [Java SE – Normalizer API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
- [Unicode Standard Annex #29 – Text Segmentation](https://www.unicode.org/reports/tr29/)