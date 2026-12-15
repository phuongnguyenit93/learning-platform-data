# `String.stripIndent()` in Multiline Text Processing

## 1. Objective and Context

In Java, multiline data can come from files, forms, HTTP, configuration, logs, or strings assembled at runtime. Source code can also contain **text blocks** (`"""` syntax). Lines often carry whitespace for alignment. If you want to shift the entire block of text to the left while **preserving relative indentation between lines**, Java provides:

~~~java
String normalized = original.stripIndent();
~~~

`String.stripIndent()` is an **instance method on `java.lang.String`** that returns a string with incidental indentation removed. It **does not modify the original string**, because `String` is immutable. The method was added in **Java 15** and continues to be supported in Java 17 and modern releases. The programs in this lesson are verified with `javac --release 17`.

Example with a string **without a trailing newline**:

~~~java
String raw = "    alpha\n      beta\n    gamma";
String normalized = raw.stripIndent();
~~~

The value of `normalized` is:

~~~text
alpha
  beta
gamma
~~~

Java removes the **four common leading spaces** before the content lines; the two extra spaces before `beta` are kept. This is not an operation that strips all leading whitespace from **each individual line**: it aims to preserve the relative structure of the whole block.

**Version note:** text blocks existed as a preview feature in Java 13/14 and then became a standard feature in **Java 15**; this lesson covers only the standardized behavior still supported today. Preview flags are not required, and this does not claim `stripIndent()` existed in Java 14.

## 2. Processing Rules Under the Current Java API

The Javadoc for `String.stripIndent()` specifies the key steps:

1. **Split the string into lines.** Recognizes LF (`\n`), CR (`\r`), or CRLF (`\r\n`) pairs as line terminators. Each line is inspected without its line terminator.
2. **Compute the minimum indentation `min`.** Count leading whitespace characters on **each non-blank line** (per `String.isBlank()`). **The last line also participates in this calculation, even if it is blank/empty**. Take the smallest count.
3. **Process non-blank lines.** Remove `min` leading whitespace characters; also remove all trailing whitespace on each line.
4. **Process whitespace-only lines.** Replace the entire content of blank lines with the empty string. Interior blank lines are still preserved as *empty lines*.
5. **Join lines back** with LF (`\n`), normalizing all line terminators to LF and **preserving the number of line terminators**. If the original string ended with a line terminator, the result also ends with a line terminator.

These are rules at the level of a **runtime `String` value**, not an operation that directly edits spaces in a source code file.

### Indentation Counting Example

~~~text
Line 1: "    alpha"          -> 4 leading whitespace chars
Line 2: "      beta"         -> 6 leading whitespace chars
Line 3: "    gamma"          -> 4 leading whitespace chars
min = 4
~~~

Each content line has 4 leading characters removed, leaving `beta` with a relative indent of `6 - 4 = 2`. Blank lines inside the block are **not** counted as content lines with indentation 0, except for the **special rule for the last line** noted in step 2.

**Whitespace is counted in characters, not screen columns.** A tab `\t` at the start of a line counts as **one whitespace character**, and is not automatically expanded to 4 or 8 columns. If indentation mixes tabs and spaces inconsistently, the output may not align visually. For consistency, standardize the indentation style at the source.

## 3. Most Common Pitfall: A Trailing Newline Makes `min` Equal 0

Consider this string:

~~~java
String endLF = "    alpha \n      beta \n";
String result = endLF.stripIndent();
~~~

The string ends right after `\n`. Therefore, **the last line after LF is an empty line**, with 0 leading whitespace characters. Per the API contract, that last line participates in calculating `min`; hence **`min = 0`** even though the two content lines start with 4 and 6 spaces.

The result **does not strip** leading indentation from either line, though it **still strips** the single trailing space on each line:

~~~text
"    alpha\n      beta\n"
~~~

This conforms to the specification and is not a bug in `stripIndent()`. The example above is a common scenario when reading text files that end with a trailing newline.

Compare with this string:

~~~java
String closingIndent = "    alpha  \n      beta  \n    ";
String result = closingIndent.stripIndent();
~~~

This time the last line contains **4 spaces** and is included in `min` as a blank last line with indentation 4. The two content lines start with 4 and 6 spaces, so `min=4`. The last line becomes empty, yielding:

~~~text
"alpha\n  beta\n"
~~~

**Rule of thumb:** `stripIndent()` treats **the last line** as a factor when determining indentation depth, even if the last line is blank. Therefore, inferring `min` by looking only at lines with text can be wrong. Do not claim "`stripIndent` always strips the smallest indentation of all non-blank lines" without considering the last line.

### How to Strip Indentation While Keeping a Trailing LF?

If you **know for certain the input ends with exactly one LF** and want to keep that LF, you can write:

~~~java
String raw = "    alpha \n      beta \n";
String normalized = raw.substring(0, raw.length() - 1)
        .stripIndent() + "\n";
~~~

The result is `"alpha\n  beta\n"`. We temporarily drop the trailing LF so the `min` calculation is not forced to 0 by a trailing empty line, then append LF back. The snippet above is an in-method example, not a standalone program.

**Limitation:** this example assumes a string known to end with LF. For CRLF, CR, multiple trailing newlines, or contracts requiring preservation of special blank lines, define an explicit normalization policy and test it separately. Never apply `substring(length - 1)` unconditionally to empty strings or strings not ending with LF. Another option is adjusting indentation by a fixed character count with `indent(-n)`, though that API has different semantics; see section 7.

## 4. Java 17+ Program: Edge Cases of `stripIndent()`

Create the file **`StripIndentCases.java`**:

~~~java
public class StripIndentCases {
    static String visible(String input) {
        return input.replace("\\", "\\\\")
                .replace(" ", "<sp>")
                .replace("\t", "\\t")
                .replace("\r", "\\r")
                .replace("\n", "\\n");
    }

    static void show(String label, String value) {
        System.out.println(label + ": \"" + visible(value)
                + "\" length=" + value.length());
    }

    public static void main(String[] args) {
        String noFinal = "    alpha  \r\n      beta \r\n    gamma";
        show("raw", noFinal);
        show("stripped", noFinal.stripIndent());

        String endsNewline = "    alpha \n      beta \n";
        show("endLF_raw", endsNewline);
        show("endLF_strip", endsNewline.stripIndent());

        String closingIndent = "    alpha  \n      beta  \n    ";
        show("closing_indent_strip", closingIndent.stripIndent());

        String interiorBlank = "   \n    alpha  \n      beta\t \n    gamma ";
        show("blank_strip", interiorBlank.stripIndent());

        String tabIndent = "\talpha\n\t\tbeta";
        show("tab_strip", tabIndent.stripIndent());

        String allBlank = "  \n \t \n";
        show("all_blank_strip", allBlank.stripIndent());

        String fixed = endsNewline
                .substring(0, endsNewline.length() - 1)
                .stripIndent() + "\n";
        show("preserve_final_newline_with_dedent", fixed);

        System.out.println("rawStillOriginal="
                + noFinal.startsWith("    alpha"));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 StripIndentCases.java
java StripIndentCases
~~~

**Directly verified stdout**, where `<sp>` represents a space, `\n` is LF, `\r` is CR, and `\t` is a tab:

~~~text
raw: "<sp><sp><sp><sp>alpha<sp><sp>\r\n<sp><sp><sp><sp><sp><sp>beta<sp>\r\n<sp><sp><sp><sp>gamma" length=35
stripped: "alpha\n<sp><sp>beta\ngamma" length=18
endLF_raw: "<sp><sp><sp><sp>alpha<sp>\n<sp><sp><sp><sp><sp><sp>beta<sp>\n" length=23
endLF_strip: "<sp><sp><sp><sp>alpha\n<sp><sp><sp><sp><sp><sp>beta\n" length=21
closing_indent_strip: "alpha\n<sp><sp>beta\n" length=13
blank_strip: "\nalpha\n<sp><sp>beta\ngamma" length=19
tab_strip: "alpha\n\tbeta" length=11
all_blank_strip: "\n\n" length=2
preserve_final_newline_with_dedent: "alpha\n<sp><sp>beta\n" length=13
rawStillOriginal=true
~~~

Explanation of each case:

- **`raw → stripped`:** `stripIndent()` removes four common indentation characters, removes trailing spaces on the `alpha`/`beta` lines, and normalizes `\r\n` to `\n`. This is an actual content transformation, not just a display change.
- **`endLF_strip`:** as in section 3, the trailing LF creates an empty final line making `min=0`; leading indentation **remains** even though trailing spaces were stripped. It is easy to mistake this for the API not working.
- **`closing_indent_strip`:** the blank final line has 4 spaces, allowing `min=4`; the common indent is removed while keeping the trailing LF.
- **`blank_strip`:** the first line containing only spaces becomes an empty line, preserved as a leading blank line (shown as the leading `\n`). The `beta` line retains two relative spaces; the trailing tab and space on `beta` are stripped.
- **`tab_strip`:** there is one common leading tab, so each line drops one tab character; the second line retains one tab. A tab is never automatically turned into spaces.
- **`all_blank_strip`:** every whitespace-only line is reduced to empty, while the two line terminators are kept, resulting in `"\n\n"`, not an empty string.
- **`preserve_final_newline_with_dedent`:** demonstrates handling the case where a single trailing LF is known in advance and you want to dedent the block.
- **`rawStillOriginal=true`:** the original `String` is unchanged by `stripIndent()`.

The `visible` helper is written to reveal invisible data: printing processed strings directly via `System.out.println(value)` makes tabs, trailing spaces, and trailing LFs hard to spot.

## 5. Relationship Between Text Blocks and Runtime `String.stripIndent()`

There are two completely separate stages:

**A. Compiling a text block in source code**

~~~java
String markup = """
        <root>
          <item>ok</item>
        </root>
        """;
~~~

The compiler has already applied the text block processing rules (normalizing line terminators, stripping incidental indentation and trailing whitespace, then translating escapes) **when constructing the string from the `"""` syntax**. After compilation, `markup` is already:

~~~text
<root>
  <item>ok</item>
</root>
~~~

with a trailing LF if the closing delimiter is on its own line.

**B. Calling a method on an existing string at runtime**

~~~java
String normalizedAgain = markup.stripIndent();
~~~

This is a **new pass over the existing value**, applying the runtime rules of `String.stripIndent()`. Do not assume calling it on every text block is either necessary or harmless. If the compiler already formatted the text block properly, calling it again may be redundant; if the text block has trailing spaces **intentionally preserved** with `\s`, calling `stripIndent()` afterward can erase those spaces.

**An important difference:** when computing indentation for a text block, the position of the closing `"""` delimiter and its line's indentation are inputs to compile-time processing. Once a `String` has been created ending with LF, the closing delimiter line's info **is no longer in the `String`**; runtime `stripIndent()` recalculates based on the lines **actually present in the `String`**, including the empty final line. Therefore, calling `stripIndent()` after a text block is **not equivalent** to recompiling the text block.

### Java 17+ Program: Comparing with `strip()` and `indent(-n)`

Create the file **`StripIndentTextBlockDemo.java`**:

~~~java
public class StripIndentTextBlockDemo {
    static String visible(String text) {
        return text.replace(" ", "<sp>")
                .replace("\r", "\\r")
                .replace("\n", "\\n")
                .replace("\t", "\\t");
    }

    public static void main(String[] args) {
        String textBlock = """
                <root>
                  <item>ok</item>
                </root>
                """;
        System.out.println("block=" + visible(textBlock));
        System.out.println("blockStripIndent="
                + visible(textBlock.stripIndent()));
        System.out.println("same="
                + textBlock.equals(textBlock.stripIndent()));

        String withIntentionalIndent = """
                    A
                      B
                """;
        System.out.println("withIndent=" + visible(withIntentionalIndent));
        System.out.println("withIndentStripped="
                + visible(withIntentionalIndent.stripIndent()));

        String source = "    A\n      B\n";
        System.out.println("source=" + visible(source));
        System.out.println("sourceStrip=" + visible(source.strip()));
        System.out.println("sourceStripIndent="
                + visible(source.stripIndent()));
        System.out.println("sourceIndentMinus4="
                + visible(source.indent(-4)));
        System.out.println("empty=" + visible("".stripIndent()));
    }
}
~~~

Commands:

~~~bash
javac --release 17 -encoding UTF-8 StripIndentTextBlockDemo.java
java StripIndentTextBlockDemo
~~~

Verified stdout:

~~~text
block=<root>\n<sp><sp><item>ok</item>\n</root>\n
blockStripIndent=<root>\n<sp><sp><item>ok</item>\n</root>\n
same=true
withIndent=<sp><sp><sp><sp>A\n<sp><sp><sp><sp><sp><sp>B\n
withIndentStripped=<sp><sp><sp><sp>A\n<sp><sp><sp><sp><sp><sp>B\n
source=<sp><sp><sp><sp>A\n<sp><sp><sp><sp><sp><sp>B\n
sourceStrip=A\n<sp><sp><sp><sp><sp><sp>B
sourceStripIndent=<sp><sp><sp><sp>A\n<sp><sp><sp><sp><sp><sp>B\n
sourceIndentMinus4=A\n<sp><sp>B\n
empty=
~~~

Interpretation:

- The `textBlock` already has the intended structure; calling `stripIndent()` on it returns the same value.
- `withIntentionalIndent` intentionally preserves four spaces before A and six before B due to the closing delimiter position. Because the runtime value ends with LF, `stripIndent()` **does not automatically strip** those spaces.
- `source.strip()` removes whitespace at the **start and end of the entire string**, without reducing inner indentation on line B. It also drops the trailing LF.
- `source.stripIndent()` here strips trailing spaces if any and normalizes newlines, yet preserves indentation because of the empty final line.
- `source.indent(-4)` attempts to strip up to four leading whitespace characters **on every line**, yielding `"A\n  B\n"`. It differs from `stripIndent()` because `-4` is an explicit count rather than computing `min` across the block.
- `"".stripIndent()` stays an empty string; there are no lines to normalize.

## 6. When Can `stripIndent()` Erase Intentional Whitespace?

In a text block, the `\s` escape can be used to preserve **a trailing space at the end of a line** when the compiler processes the text block. Example:

~~~java
String block = """
        X\s
        """;
// Immediate value after creation: "X \n"
~~~

If you call `block.stripIndent()` at runtime, the method strips **trailing whitespace on each line** without knowing whether that space originally came from `\s` or was typed normally. As a result, the output becomes `"X\n"`, **losing the space before LF**.

Verified on Java 17:

~~~java
System.out.println(block.equals("X \n"));               // true
System.out.println(block.stripIndent().equals("X\n"));  // true
~~~

These two lines are **illustrative code placed inside a method** using the `block` variable from the example, not a standalone program. They demonstrate the difference between *preserving trailing spaces during text block creation* and *stripping trailing spaces when calling a method on an existing `String`*.

**Business consequence:** if trailing whitespace is meaningful data (e.g., fixed-width text, byte/character-matching tests, or whitespace-sensitive formats), do not arbitrarily call `stripIndent()`. Define the data contract clearly before normalizing.

## 7. How Does `stripIndent()` Differ from `strip()`, `trim()`, `indent()`, and `lines()`?

| API | Primary effect | Caveats |
| --- | --- | --- |
| `stripIndent()` | Computes common `min`, removes relative indentation, strips trailing whitespace per line, normalizes line terminators | **The last line** (even if blank) affects `min`; preserves number of line terminators |
| `strip()` | Removes whitespace from **both ends of the entire string** | Does not strip common indentation across lines in a block; may strip leading/trailing LF |
| `stripLeading()` | Removes whitespace from the start of the **entire string** | Not a multiline indentation normalizer |
| `stripTrailing()` | Removes whitespace from the end of the **entire string** | May remove a trailing LF |
| `trim()` | Removes a legacy set of space/control characters at both ends of the whole string | Should not be treated as equivalent to Unicode-aware `strip()`; does not handle multiline indentation |
| `indent(int n)` | Adds `n` spaces to the start of **each line** if positive, or removes up to `-n` leading whitespace chars if negative | Amount is fixed rather than auto-computed; normalizes line endings and emits LF for every line from `lines()` |
| `lines()` | Returns a stream of lines without line terminators | Does not strip indentation; you must decide how to rejoin if preserving original newlines |
| `replaceAll(...)` | Replaces via regex | Regexes are hard to make safe with tabs, blank lines, CRLF, and special whitespace; do not casually replace `stripIndent()` with regex |

For example, `"    A\n      B\n".strip()` becomes `"A\n      B"`: it only trims the outer edges of the entire string. Meanwhile, `indent(-4)` reduces up to four leading characters on both lines and manages line breaks via its own rules. All these APIs are valid, but serve **different purposes**.

When adjusting indentation on dynamic multiline content (such as a runtime-built SQL/HTML block), `stripIndent()` is often suitable **provided the contract permits** removing trailing whitespace and you handle the last-line rule properly.

## 8. Whitespace, Tabs, Blank Lines, and Line Terminators

### 8.1. Tabs and Spaces Are Counted by Character

`stripIndent()` counts **leading whitespace characters**. One tab `\t` is one character; there is no conversion of one tab into eight spaces. Example:

~~~java
String input = "\talpha\n\t\tbeta";
String output = input.stripIndent();
// output has value: "alpha\n\tbeta"
~~~

Here the common margin is **one tab**, so the first tab is stripped from both lines. If two lines mix tabs and spaces differently, removing code units may cause visual column alignment to break. For stable results, standardize tabs or spaces before formatting.

### 8.2. Blank Lines Are Preserved in Position

Given input:

~~~java
String input = "   \n    alpha\n      beta\n    gamma";
String output = input.stripIndent();
~~~

The first line contains only spaces and turns into an **empty line**, rather than disappearing; the result still starts with `\n`, followed by `alpha`, `  beta`, `gamma`. This differs from filtering out blank lines entirely. The number of line terminators is preserved.

### 8.3. CRLF/CR Become LF in the Result

If a runtime string contains:

~~~java
String input = "    alpha\r\n      beta\r\n    gamma";
String result = input.stripIndent();
~~~

the line terminators are normalized to LF, producing `"alpha\n  beta\ngamma"` (after removing indentation). For text data requiring exact CRLF (such as a protocol or output file with strict line rules), decide explicitly whether normalizing to LF is acceptable before applying `stripIndent()`.

This differs from **merely** printing line breaks to a console: the printer may use the OS line ending, whereas `stripIndent()` returns a `String` containing explicit LF code units.

### 8.4. Whitespace-Only Lines

If the original data is `"  \n \t \n"`, it has **two line terminators** and every line is blank/empty. `stripIndent()` returns exact `"\n\n"`, length 2 code units. This is not a bug: the method preserves the line terminator count and strips only whitespace characters within the lines.

## 9. Safe Usage in Real Programs

### Step 1: Clarify Intent

Distinguish **"removing common indentation"** from **"removing all extra whitespace"**. `stripIndent()` keeps relative indentation, while stripping trailing whitespace on each line; if trailing whitespace is meaningful data, do not use this method.

### Step 2: Check String Termination

Check whether input ends with LF, CRLF, CR, or no trailing newline. With a trailing LF, remember that an **empty last line** can make `min=0`. If you need both dedenting and a preserved trailing LF, design explicit rules like the single-LF example in section 3; do not blindly call `stripIndent()` repeatedly.

### Step 3: Inspect Invisible Characters

When debugging, do not rely solely on `println(result)` because trailing spaces and tabs are hard to see. The `visible(...)` helper in section 4 displays spaces as `<sp>` and line characters as `\n`, `\r`. For exact checks, use `equals(expected)` or iterate `charAt(i)` printing hex codes to distinguish tabs from spaces.

### Step 4: Do Not Re-Apply If a Text Block Is Already Right

A text block has its indentation processed by the compiler. If the compiled value is already right (especially when preserving trailing spaces via `\s`), avoid calling `stripIndent()` again. Calling it again may leave indentation unchanged while wiping out trailing spaces.

### Step 5: Write Tests Against the Final Value

Prefer comparing **the whole string** instead of partial checks. Example:

~~~java
String source = "    alpha  \r\n      beta \r\n    gamma";
String expected = "alpha\n  beta\ngamma";
if (!source.stripIndent().equals(expected)) {
    throw new AssertionError("Unexpected indentation");
}
~~~

This is an illustrative snippet inside a method. It checks exact space counts, text, and newlines. A proper test suite should also cover cases: with/without trailing LF, blank lines, tabs, CRLF, empty string, whitespace-only strings, and meaningful trailing spaces.

## 10. Common Misconceptions

1. **"`stripIndent()` always removes common indentation from any text."** Not necessarily: if the string ends immediately with a newline, the empty last line has indentation 0 and can prevent stripping leading indentation from other lines.
2. **"Every blank line always counts as indentation 0."** Incorrect per the algorithm: interior blank lines do not participate in finding `min`, whereas **the last line** does.
3. **"`stripIndent()` strips all leading whitespace on every line."** False: it strips the common prefix determined by `min`, **preserving relative indentation**.
4. **"Trailing spaces on a line are always kept."** False: trailing whitespace on every non-blank line is stripped, even if it originally came from `\s` in a text block.
5. **"Tabs count as 4 or 8 spaces."** False: the API counts one tab as one whitespace character, unaware of display tab stops.
6. **"Every text block should call `stripIndent()` at runtime."** False: text blocks are already processed by the compiler; calling it again can be redundant or erase meaningful whitespace data.
7. **"`stripIndent()` is equivalent to `strip()`."** False: `strip()` trims the two ends of **the entire string**, whereas `stripIndent()` processes indentation and trailing whitespace **line by line** and normalizes line endings.
8. **"`stripIndent()` preserves CRLF in the data."** False: output normalizes line terminators to LF.
9. **"Blank lines are completely deleted."** False: the whitespace content of blank lines is cleared, while **the number of line terminators** is preserved.
10. **"The original `String` is mutated."** False: `String` is immutable; `stripIndent()` returns a new result without changing `original`.

## 11. Self-Check Questions

**Question 1.** The string `"    a\n      b"` has no trailing LF. After `stripIndent()`, how many spaces remain before `b`?  
**Answer:** Two spaces. `min=4`, so the result is `"a\n  b"`.

**Question 2.** The string `"    a\n      b\n"` ends with LF. Is the result guaranteed to be `"a\n  b\n"`?  
**Answer:** No. The empty final line makes `min=0`, so the leading spaces remain. The result is `"    a\n      b\n"`, assuming no other trailing spaces.

**Question 3.** The string `"    a\n      b\n    "` has four spaces on the final line. What is the result after `stripIndent()`?  
**Answer:** `"a\n  b\n"`, because `min=4` and the blank final line becomes empty.

**Question 4.** Does `stripIndent()` keep `\r\n` as is?  
**Answer:** No. CRLF is normalized to LF.

**Question 5.** Does `"\ta\n\t\tb".stripIndent()` turn tabs into spaces?  
**Answer:** No. The result is `"a\n\tb"`; each tab is counted as one whitespace character.

**Question 6.** Why can `stripIndent()` delete a space produced by `\s` in a text block?  
**Answer:** Because at runtime the API sees only **an actual space** at the end of the line and strips trailing whitespace; it no longer knows how that character originated.

**Question 7.** When you want to keep relative indentation without keeping trailing whitespace on lines, is `stripIndent()` suitable?  
**Answer:** Yes, provided you check the last-line case and normalizing line terminators is acceptable.

## Official Java Documentation

- **Java SE 17 — `String.stripIndent()`**: `min` rule (last line including blank), stripping leading/trailing whitespace per line, preserving line terminator count, LF normalization. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#stripIndent()
- **Java SE 26 — `String.stripIndent()`**: specification in modern Java, confirming the behavior still applies. https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#stripIndent()
- **Java SE 17 — `String.indent(int)` / `String.lines()`**: differences when shifting by a fixed character count and splitting lines. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#indent(int)
- **Java Language Specification 17 §3.10.6 — Text Blocks**: rules for processing line terminators, incidental indentation, and escapes at compile time. https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.6
- **OpenJDK JEP 378 — Text Blocks**: standard feature since Java 15 and text block content processing mechanism. https://openjdk.org/jeps/378
