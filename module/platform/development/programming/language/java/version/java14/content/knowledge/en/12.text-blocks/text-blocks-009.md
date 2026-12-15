# Inspecting Actual Text Block Content by Length and Character

## 1. Why Inspect Character by Character?

A **text block** is a way to write multiline strings in Java using triple double quotes `"""`. It allows placing JSON, SQL, HTML, or multiline text in source code without concatenating multiple strings with `+`. However, **how text looks in an editor does not necessarily match the contents of the `String` after compilation**.

Example:

~~~java
String message = """
        A
          B
        """;
~~~

This string **does not** contain eight spaces before `A`, does not contain ten spaces before `B`, and does not begin with a newline character. After the compiler strips incidental indentation from the text block, the actual value is:

~~~text
A
  B
~~~

To know the **exact** value instead of guessing from visual display, check:

- `String.length()`: how many **UTF-16 code units** are in the string?
- `String.charAt(i)`: what code unit is at index `i`, e.g., `' '`, `'\t'`, `'\n'`, `'\r'`?
- `String.equals(expected)`: does the value match the expected string **completely**, including spaces and control characters?
- `String.codePointCount(...)` or `String.codePoints()`: when Unicode outside the Basic Multilingual Plane is present, how many **Unicode code points** exist?

These checks uncover bugs that are very hard to spot visually: extra/missing trailing newlines, differing numbers of leading spaces, tabs mistaken for spaces, control characters, or an emoji counted as two UTF-16 units.

**Java version:** text blocks became an official feature in **Java 15** (OpenJDK JEP 378); Java 13/14 had preview versions, but legacy preview syntax/behavior should not be used as the current standard. The programs here target **Java 17+**, compiled with `javac --release 17` without `--enable-preview`. The Java 14 module name does not change the requirement to use today's stabilized semantics.

## 2. Three Steps Java Uses to Process Text Block Content

Before you call `length()`, the compiler has already constructed the `String` value from the text block source. Per the Java Language Specification, content processing essentially runs in this order:

1. **Normalize line terminators:** CRLF (`\r\n`) and CR (`\r`) line endings in the **text block source content** are normalized to a single LF (`\n`).
2. **Strip incidental white space:** the compiler determines common indentation that can be removed for readable source formatting, and removes accidental trailing spaces on lines in the text block according to indentation rules.
3. **Interpret escape sequences:** escapes like `\n`, `\t`, `\s`, and line-ending backslashes are translated into actual content.

This is why you **cannot** count characters per line in source code and sum them to predict `String.length()`. After compilation, `length()` measures the **final result**, not the delimiter characters or stripped incidental indentation.

### Opening `"""` Does Not Create a Leading Newline

A standard text block has an opening `"""` that must be followed by a line terminator. Content begins **after** that mandatory line terminator. Thus:

~~~java
String s = """
        Hello
        """;
~~~

has the value `"Hello\n"`, **not** `"\nHello\n"`. If you genuinely want a leading newline, there must be an **intentional blank content line** after the opening delimiter line.

### Closing Delimiter Determines the Trailing Newline in Common Cases

If the closing `"""` sits on its own line after the final content line, a text block normally keeps the trailing LF:

~~~java
String withEnd = """
        Hello
        """;
// Exact value: "Hello\n"
~~~

If the closing delimiter is placed immediately after the content on the final line, the text block does not add a trailing LF:

~~~java
String withoutEnd = """
        Hello""";
// Exact value: "Hello"
~~~

Both are **illustrative snippets placed inside a method**, not standalone `main` programs. Use `length()` and `charAt(length - 1)` to confirm rather than relying on `System.out.println(s)`: `println` itself writes a newline after the string, easily masking differences.

## 3. `String.length()` Counts UTF-16 Code Units, Not Lines or Perceived Characters

For simple ASCII characters, each letter, space, tab, or LF normally occupies **one** UTF-16 code unit. For example, `"A\n  B\n"` consists of:

| Index `i` | `charAt(i)` Value | UTF-16 Code | Explanation |
| ---: | --- | --- | --- |
| 0 | `'A'` | `U+0041` | Letter A |
| 1 | `'\n'` | `U+000A` | LF newline |
| 2 | `' '` | `U+0020` | First space |
| 3 | `' '` | `U+0020` | Second space |
| 4 | `'B'` | `U+0042` | Letter B |
| 5 | `'\n'` | `U+000A` | Trailing LF newline |

So `length() == 6`. Even though visually there are only two letters `A`, `B` across two lines, the string has six code units. For `"A\n  B"` without a trailing LF, `length() == 5`.

**Important Java syntax:**

~~~java
int size = s.length();
char first = s.charAt(0);
char last = s.charAt(s.length() - 1);
~~~

`length()` is a **`String` method** with parentheses `()`. `charAt(i)` takes an index from `0` to `length() - 1` and returns a `char`—that is, **one UTF-16 code unit**. If the string is empty or the index is out of range, `charAt` throws `StringIndexOutOfBoundsException`; check `!s.isEmpty()` before reading the last character.

Do not interpret `length()` as "the number of user-perceived Unicode characters". Characters outside the BMP (such as emojis) are represented by **two UTF-16 code units**, and sequences with combining marks can also have multiple code points in a single visible character.

## 4. Reading Character by Character and Making Invisible Whitespace Visible

A reliable debugging technique is iterating through every position and printing:

- Index `i`.
- The code unit value in hex, e.g., `U+000A` for LF and `U+0009` for tab.
- A readable label, e.g., `\n`, `\t`, `<space>`.

**Do not simply print each `char` directly and draw conclusions:** `System.out.println(' ')` produces an apparently blank line; `System.out.println('\n')` emits a line break; and tabs can be displayed by terminals as multiple spaces depending on tab stops. Hence labels and hex codes matter far more than how characters look on the console.

Example helper function for displaying a code unit:

~~~java
static String visible(char c) {
    return switch (c) {
        case '\n' -> "\\n";
        case '\r' -> "\\r";
        case '\t' -> "\\t";
        case ' ' -> "<space>";
        default -> Character.toString(c);
    };
}
~~~

This function is an **illustrative snippet inside a class**, without its own `main`. The character `'\n'` is an actual LF, whereas `"\\n"` holds two visible characters: backslash and `n`. Separating the two keeps the dump from breaking lines whenever an LF appears in the data.

When iterating:

~~~java
for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    System.out.printf("%d: U+%04X %s%n",
            i, (int) ch, visible(ch));
}
~~~

`%04X` prints the code unit in hex with at least four digits; `%n` is the OS-specific newline of the **print statement**, not part of `text` being inspected.

## 5. Java 17+ Program #1: Inspecting LF, Indentation, Tabs, and Trailing Spaces

Create a file **`TextBlockCharacterInspector.java`**:

~~~java
public class TextBlockCharacterInspector {
    static String visible(char c) {
        return switch (c) {
            case '\n' -> "\\n";
            case '\r' -> "\\r";
            case '\t' -> "\\t";
            case ' ' -> "<space>";
            default -> Character.toString(c);
        };
    }

    static void inspect(String label, String value) {
        System.out.println(label + ": length=" + value.length()
                + ", codePoints=" + value.codePointCount(0, value.length()));
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            System.out.printf("  %d: U+%04X %s%n", i, (int) ch, visible(ch));
        }
    }

    public static void main(String[] args) {
        String basic = """
                A
                  B
                """;

        String noFinalNewline = """
                A
                  B""";

        String escaped = """
                X\s
                Y\tZ
                Q\
                R
                """;

        inspect("basic", basic);
        inspect("noFinalNewline", noFinalNewline);
        inspect("escaped", escaped);

        System.out.println("basicExpected=" + basic.equals("A\n  B\n"));
        System.out.println("noFinalExpected="
                + noFinalNewline.equals("A\n  B"));
        System.out.println("escapedExpected="
                + escaped.equals("X \nY\tZ\nQR\n"));
    }
}
~~~

Compile and run commands (JDK 17 or newer):

~~~bash
javac --release 17 -encoding UTF-8 TextBlockCharacterInspector.java
java TextBlockCharacterInspector
~~~

**Verified exact stdout:**

~~~text
basic: length=6, codePoints=6
  0: U+0041 A
  1: U+000A \n
  2: U+0020 <space>
  3: U+0020 <space>
  4: U+0042 B
  5: U+000A \n
noFinalNewline: length=5, codePoints=5
  0: U+0041 A
  1: U+000A \n
  2: U+0020 <space>
  3: U+0020 <space>
  4: U+0042 B
escaped: length=10, codePoints=10
  0: U+0058 X
  1: U+0020 <space>
  2: U+000A \n
  3: U+0059 Y
  4: U+0009 \t
  5: U+005A Z
  6: U+000A \n
  7: U+0051 Q
  8: U+0052 R
  9: U+000A \n
basicExpected=true
noFinalExpected=true
escapedExpected=true
~~~

### Explanation of Results per String

**`basic`** holds exact `"A\n  B\n"`: two spaces before B and a trailing LF, totaling six code units. Java strips common source-code indentation while **preserving the two relatively meaningful spaces** of line B.

**`noFinalNewline`** also has A and B in that order, yet the closing delimiter sits immediately after B, so there is no trailing LF and `length() == 5`. The dump has no index `5` with `U+000A`.

**`escaped`** holds exact `"X \nY\tZ\nQR\n"`:

- `X\s`: the `\s` escape produces **one space** after X, immediately before LF. Since escapes are translated after incidental whitespace is stripped, this preserves intentional trailing spaces.
- `Y\tZ`: the `\t` escape produces a tab character `U+0009` between Y and Z. A tab is **not** four or eight spaces; how wide it looks on screen depends on display settings.
- Line `Q\` with a trailing `\` uses **line continuation** in text blocks: it removes the line terminator right after Q, joining Q and R into `QR`. There is no `U+000A` between indices 7 and 8.
- The final line R still has a trailing LF because the closing delimiter stands on the next line.

All three `equals(...)` checks return `true`. This verifies not only total length but **every code unit in exact order**. Two strings with the same `length()` can still differ: for instance, `"A B"` and `"A\tB"` are both 3 code units long yet not equal.

## 6. Unicode: Each `charAt` Position Is Not Always One Code Point

Java `String` uses UTF-16 representation. For characters with Unicode values above `U+FFFF`, Java requires **a surrogate pair** consisting of two `char` values. For example, emoji `🙂` (code point `U+1F642`) takes two UTF-16 code units: `U+D83D` and `U+DE42`.

With the text block:

~~~java
String emojiLine = """
        A🙂B
        """;
~~~

the result contains A, emoji, B, LF. Counts:

- **`emojiLine.length() == 5`** because A = 1, emoji = 2, B = 1, LF = 1 UTF-16 code units.
- **`emojiLine.codePointCount(0, emojiLine.length()) == 4`** because A, 🙂, B, LF are four code points.
- `charAt(1)` returns the **high surrogate**, not the entire emoji; `charAt(2)` returns the **low surrogate**.
- `emojiLine.codePoints()` decodes the valid surrogate pair into code point `U+1F642`.

Therefore, to **"inspect each slot of a UTF-16 String"**, `charAt` fits; to **"iterate over each Unicode code point"**, use `codePoints()` or `codePointAt(...)` with proper index stepping. Neither counts "user-perceived characters" (grapheme clusters) by default, since one visible character can consist of multiple code points such as a base letter and combining accent.

### Java 17+ Program #2: Code Units, Code Points, and LF

Create a file **`TextBlockUnicodeAndLineEndingsDemo.java`**:

~~~java
public class TextBlockUnicodeAndLineEndingsDemo {
    public static void main(String[] args) {
        String text = """
                A🙂B
                """;

        System.out.println("utf16Length=" + text.length());
        System.out.println("codePointCount="
                + text.codePointCount(0, text.length()));

        for (int i = 0; i < text.length(); i++) {
            System.out.printf("unit[%d]=U+%04X%n",
                    i, (int) text.charAt(i));
        }

        text.codePoints().forEach(cp ->
                System.out.printf("point=U+%X%n", cp));

        String lines = """
                left
                right
                """;
        System.out.println("normalizedLF="
                + lines.equals("left\nright\n"));
        System.out.println("containsCR=" + lines.contains("\r"));
    }
}
~~~

Commands:

~~~bash
javac --release 17 -encoding UTF-8 TextBlockUnicodeAndLineEndingsDemo.java
java TextBlockUnicodeAndLineEndingsDemo
~~~

**Program stdout:**

~~~text
utf16Length=5
codePointCount=4
unit[0]=U+0041
unit[1]=U+D83D
unit[2]=U+DE42
unit[3]=U+0042
unit[4]=U+000A
point=U+41
point=U+1F642
point=U+42
point=U+A
normalizedLF=true
containsCR=false
~~~

The program above was also tested when the source file was saved with **CRLF** line endings on Windows. The value of the `lines` text block remained `"left\nright\n"` with no CR, matching the text block line-terminator normalization rule. This explains why `length()` does not increase by an extra code unit per line simply because a source file is saved with CRLF.

**Important distinction:** this normalization rule applies to processing **text block source content**; if the program later concatenates or receives a string containing `"\r\n"` at runtime, the resulting `String` can still contain CR and LF normally. Inspect the **final value at the point being debugged** rather than inferring from where one fragment originated.

## 7. Distinguishing Common Whitespace Values

Characters easily confused by visual inspection:

| Actual Value | Hex Code | Typically Produced By | How to Detect |
| --- | --- | --- | --- |
| ASCII space `' '` | `U+0020` | Meaningful whitespace, `\s` | `charAt(i) == ' '` |
| Tab `'\t'` | `U+0009` | `\t` escape or literal tab | `charAt(i) == '\t'` |
| LF `'\n'` | `U+000A` | Text block line break | `charAt(i) == '\n'` |
| CR `'\r'` | `U+000D` | Runtime concatenation, `\r` escape | `charAt(i) == '\r'` |
| CRLF `"\r\n"` | **Two** code units | Text with Windows line endings at runtime | Two adjacent positions `U+000D`, `U+000A` |

In a text block containing a tab mid-line, the tab is **one code unit** even if the console advances the cursor to the next tab stop. Also avoid assuming every space-like character is `U+0020`: Unicode has other whitespace characters, such as non-breaking space `U+00A0`. Hex dumps clarify the difference.

### Why Is `System.out.println(text)` Often Insufficient?

- `println` appends its own newline **after** the string. If the text block already has a trailing newline, an empty line may appear; if it lacks a trailing newline, the console still moves to a new line.
- Trailing spaces at the end of a line are very hard to see or shown ambiguously.
- Tabs are typically expanded by viewers into blank space according to tab-stop widths.
- A surrogate pair cannot be inspected accurately by printing individual `char` values.

A more reliable approach is printing **length, each position's UTF-16 code, and comparing with `equals`**. If checking the last character, guard against an empty string:

~~~java
if (!text.isEmpty()) {
    char last = text.charAt(text.length() - 1);
    System.out.printf("last=U+%04X%n", (int) last);
}
~~~

This is an illustrative block inside a method. For `"A\n"`, `last` is `U+000A`; for `"A"`, `last` is `U+0041`.

## 8. Real-World Bugs and How to Spot Them

### Bug A — Overlooking the Trailing LF

Expecting `"SELECT 1"`, yet a text block with its closing delimiter on its own line yields `"SELECT 1\n"`. Check `length()` and `charAt(length - 1)`; if the receiving API demands no trailing newline, place the closing delimiter right at the end of the content line per text block rules, or apply an intentional transformation. Do not call `trim()` indiscriminately if other whitespace must be preserved.

### Bug B — Extra or Missing Significant Indentation

The compiler removes **incidental** indentation based on content lines and the closing delimiter, while keeping **relative** indentation. Shifting the closing/opening lines can change the result. Check line starts with `charAt(i)`; use `String.equals(expected)` with explicit escapes in tests.

### Bug C — Assuming Typing Trailing Spaces Preserves Them

Text blocks normally strip trailing whitespace during incidental whitespace removal. If **trailing spaces on a line are intentional**, put the `\s` escape at the end of the content line; after escape processing it becomes an actual space. When inspecting, look for code unit `U+0020` immediately before `U+000A`, as in the `escaped` example.

### Bug D — Confusing a Tab with Multiple Spaces

`"A\tB"` is **3 code units** long, regardless of how many columns wide a tab renders. `"A    B"` is **6 code units** long and does not equal the string with a tab. Do not verify by eye; use a code-unit dump.

### Bug E — Confusing Line Continuation `\` with an Actual Newline

In a text block, a `\` at the end of a content line **removes the following line terminator**. Thus `Q\` followed by a newline and `R` becomes `QR`, not `Q\nR`. This is a special escape processed after indentation is determined.

### Bug F — Summing Source Characters to Predict `length()`

This miscounts because `"""` delimiters are not part of the string, indentation may be stripped, `\s` yields one space rather than two source characters, `\t` becomes one tab, and supplementary Unicode characters occupy two code units. Call `length()` at runtime on the **actual value**.

### Bug G — Assuming an Emoji Is One `char`

`charAt(i)` returns a **code unit**, which may be half of a surrogate pair. Iterate code points using `codePoints()` when handling Unicode by character code. Do not cast each surrogate to `int` and treat it as the emoji's full Unicode code point.

### Bug H — Accidentally Mutating Data Before Inspection

Methods like `trim()`, `strip()`, `stripIndent()`, `replaceAll(...)`, or `lines()` can transform or split the representation before you inspect it. `String.lines()` returns line contents **without** line terminators; `split(...)` has its own rules regarding trailing empty elements. If the goal is **verbatim inspection**, examine the original string first before considering business normalization.

## 9. Debugging Workflow for Text Blocks in an Application

1. **Preserve the value to inspect** in a `String actual` variable. If the string passed through concatenation, input handling, JSON, or filesystem I/O, capture the value right where the discrepancy occurs.
2. **Print `length()`.** If the count is unexpected, do not jump to blaming an extra newline; it could be a tab, space, or surrogate pair.
3. **Dump `charAt(i)` + hex codes.** Check the start, end, every `U+000A`, any `U+0020` adjacent to LF, and `U+0009`.
4. **Verify code points when non-BMP Unicode exists.** Compare `length()` against `codePointCount(...)` so UTF-16 units are not confused with Unicode code points.
5. **Compare `equals(expected)`** against an expected string written explicitly with escapes like `"A\n  B\n"`. `equals` compares exact content without ignoring whitespace.
6. **If they differ, find the first differing index.** Compare `actual.charAt(i)` and `expected.charAt(i)` sequentially for `i < Math.min(actual.length(), expected.length())`, then inspect lengths and the remaining suffix after the last common index.
7. **Review the three text block processing steps:** CRLF/CR → LF, strip incidental whitespace, interpret escapes. Check the closing `"""`, placement of `\s`, `\t`, and line-ending `\`.
8. **Once the cause is confirmed, pick a fix matching the requirement.** Repositioning the delimiter or adding intentional escapes is usually better than calling `trim()` everywhere, since `trim()` can strip valid data.
9. **Write a value-locking test.** Besides checking length, use `equals(expected)` to catch cases where two strings have identical lengths yet different contents.

You can use `assert actual.equals(expected);` in exploratory programs; note that Java `assert` only runs when assertions are enabled, such as `java -ea MyClass`. In regular automated test suites, use your test framework's assertions (JUnit, etc.) for clear failure messages rather than relying solely on console logs.

## 10. Practice Questions

**Question 1.** A text block has the value `"Hi\n"`. What is `length()` and what is `charAt(2)`?  
**Answer:** `3` and `'\n'` (`U+000A`).

**Question 2.** A text block has the value `"A\tB"`. The tab renders four columns wide on the console. Is `length()` `3` or `6`?  
**Answer:** `3`; a tab is **one UTF-16 code unit**.

**Question 3.** Why might two nearly identical-looking text blocks differ in `length()` by 1?  
**Answer:** One may have a **trailing LF** because its closing delimiter is on its own line, while the other lacks it because its closing delimiter is on the same line as the content. Inspect the last code unit to confirm.

**Question 4.** What character does the line `X\s` in a text block help preserve?  
**Answer:** A trailing space `U+0020` at the end of the line, because `\s` is interpreted after the incidental whitespace stripping step.

**Question 5.** Are `String.length()` of `"🙂"` and `codePointCount(0, length())` the same?  
**Answer:** No. `length() == 2` and `codePointCount(...) == 1` because that emoji uses one UTF-16 surrogate pair.

**Question 6.** A Java file is saved with CRLF. Are both CR and LF characters included by default for each newline in a text block?  
**Answer:** No. Line terminators in text block content are normalized to LF. If the program later appends CRLF, the final result can still contain both characters.

**Question 7.** Can you compare two strings by length alone to prove they are identical?  
**Answer:** No. `"A B"` and `"A\tB"` both have length 3 yet differ at index 1; you need `equals` or character-by-character comparison.

## Official References

- **JEP 378 — Text Blocks:** text blocks became an official feature in Java 15, including newline, indentation, `\s`, and line-continuation rules: https://openjdk.org/jeps/378
- **Java Language Specification 17, §3.10.6 — Text Blocks:** definition of text block content and compile-time processing order: https://docs.oracle.com/javase/specs/jls/se17/html/jls-3.html#jls-3.10.6
- **Java SE 17 `String.length()`:** length measured in UTF-16 code units: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#length()
- **Java SE 17 `String.charAt(int)`:** reading a UTF-16 code unit by index: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#charAt(int)
- **Java SE 17 `String.codePointCount(int,int)` and `String.codePoints()`:** distinguishing UTF-16 code units from Unicode code points: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html#codePointCount(int,int)
- **Oracle Java SE 17 — Programmer's Guide to Text Blocks:** examples of indentation stripping, trailing spaces, and escape sequences: https://docs.oracle.com/en/java/javase/17/text-blocks/index.html
