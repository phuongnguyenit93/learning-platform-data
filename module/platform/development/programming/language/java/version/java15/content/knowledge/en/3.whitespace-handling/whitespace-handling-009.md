# Order of Line Normalization, Indentation Stripping, and Escape Processing in Java Text Blocks

## 1. Core Rule: Three Steps in Strict Order

Since **Java 15**, text blocks (`""" ... """`) are an official syntax for creating a `String` value. The content between the two delimiters is **not placed verbatim** into the `String`: the compiler processes it in a fixed order:

1. **Line terminator normalization:** `CRLF` (`\r\n`) and `CR` (`\r`) present in the *source code* become `LF` (`\n`); `LF` stays unchanged.
2. **Incidental white space stripping:** strips indentation used to align the text block inside Java code, preserves meaningful relative indentation, and removes trailing whitespace at the end of each line.
3. **Escape translation:** only after the two steps above are escape sequences such as `\t`, `\n`, `\r`, `\s`, or `\` right before a line break converted into their corresponding characters/effects.

Diagram:

~~~text
Content in Java source code
    ↓ (1) CRLF/CR → LF
Content with unified line endings
    ↓ (2) strip incidental indentation and trailing line whitespace
Whitespace-adjusted content
    ↓ (3) translate escapes
Final String value
~~~

This is **compile-time text block semantics**; you do not need to manually call `stripIndent()` or `translateEscapes()` on the resulting `String`. The specification describes steps 2 and 3 as having the effect *as if* `String.stripIndent()` and `String.translateEscapes()` were applied. This order remains active in modern Java; it is neither experimental nor obsolete.

## 2. Step 1 — Normalizing Line Terminators in Source Code

A `.java` file may use LF (common on Linux/macOS), CRLF (common on Windows), or CR. Inside a text block, the compiler converts:

| Actual line terminator in source code | Value after step 1 |
| --- | --- |
| LF (`\n`) | One LF (`\n`) |
| CRLF (`\r\n`) | One LF (`\n`) |
| CR (`\r`) | One LF (`\n`) |

Example:

~~~java
String lines = """
        A
        B
        """;
~~~

Whether the source file is saved with LF or CRLF, the result is still equivalent to `"A\nB\n"`. The line break immediately after the opening `"""` is a mandatory part of the syntax and **does not create a leading `\n` at the start of the string**. The line break after `B`, before the line containing the closing delimiter, creates the trailing `\n` at the end of the string.

**Limit of step 1:** this step normalizes *line breaks already present in the source code*, not every newline character that may appear later. For example, `\r` written as the two characters `\` and `r` has not been translated yet; in step 3 it becomes an actual CR character. Therefore, `\r` written via an escape **can still remain** in the final result.

## 3. Step 2 — Stripping Incidental Indentation and Trailing Whitespace

### 3.1. Distinguishing source indentation from data indentation

~~~java
String layout = """
        <root>
          <item>OK</item>
        </root>
        """;
~~~

Suppose the `<root>`, `</root>`, and closing delimiter lines are all indented by eight spaces; `<item>` is indented by two more spaces. Java removes the common eight spaces while preserving the two meaningful spaces before `<item>`. The equivalent value is:

~~~java
String expected = "<root>\n  <item>OK</item>\n</root>\n";
~~~

Non-blank lines and the position of the closing delimiter (when on its own line) determine the incidental indentation. After stripping the common level, **relative spacing between lines is preserved**.

If you intentionally place the closing delimiter to the left of the content lines, part of the leading whitespace can be preserved in the result. Conversely, when the closing delimiter sits immediately at the end of the final content line, there is no separate closing line to contribute to the margin calculation. Thus, **moving the closing delimiter can affect both the trailing `\n` and the number of leading spaces**.

### 3.2. Trailing whitespace is stripped before escapes are processed

Whitespace at the end of source lines is often hard to spot and easily trimmed automatically by editors. Therefore, text blocks strip such whitespace in step 2. If you want trailing spaces **in the string value**, use `\s` (one space) or `\040` (one space in octal) to generate spaces after the stripping step.

~~~java
String trailing = """
        red  \s
        blue\s
        """;
~~~

After step 2, the two spaces before `\s` on the `red` line remain because they sit **before the escape sequence**, not at the very end of the line; `\s` has not yet been converted to a space. In step 3, each `\s` produces an additional space. Result:

- The `red` line has **three** trailing spaces: two literal spaces and one space from `\s`.
- The `blue` line has **one** trailing space from `\s`.
- Each line still ends with `\n`.

When mixing tabs and spaces for indentation, a tab character counts as one indentation character even though its visual width varies across editors. Use one indentation style consistently to avoid unpredictable results. You can enable text block warnings via `javac -Xlint:text-blocks`.

## 4. Step 3 — Translating Escapes Last

Only **after** line normalization and indentation processing does Java translate escapes. Relevant valid escapes include `\b`, `\f`, `\n`, `\t`, `\r`, `\s`, `\"`, `\'`, `\\`, octal escapes such as `\040`, and **a `\` immediately before a line terminator**.

| Escape written inside text block content | Effect after step 3 |
| --- | --- |
| `\n` | Inserts an LF character; can introduce a line break within a single source line |
| `\r` | Inserts a CR character; not turned into LF by step 1 because it is created after step 1 |
| `\t` | Inserts a tab character; does not participate in indentation calculation in step 2 |
| `\s` | Inserts one space; helps preserve trailing spaces on a line |
| `\040` | Inserts one space (octal 040) |
| `\\` | Inserts one backslash `\` |
| `\` right before a line terminator | **Suppresses** that line break, joining the two lines' content |

Line-continuation example:

~~~java
String joined = """
        Java\
        15
        """;
~~~

The result is `"Java15\n"`: the `\` bound to the line break right after `Java` prevents an LF at that position from appearing in the `String`; the line break after `15` remains. This is a **line-continuation escape**, not runtime string concatenation.

Example creating CR via escape after normalization:

~~~java
String explicitCR = """
        A\rB
        """;
~~~

The result is `"A\rB\n"`. The `\r` character between `A` and `B` survives because it was created in step 3; only raw line breaks from the source file were normalized in step 1.

Example creating a leading tab in content via escape:

~~~java
String escapedTab = """
        \tlabel
        """;
~~~

The value is `"\tlabel\n"`: the Java code's leading indentation whitespace is stripped in step 2, and then `\t` becomes a literal tab character. That tab must not be counted toward the indentation to strip.

Note: a `\u0020` escape is **not an equivalent substitute for `\s` at step 3**. Java processes *Unicode escapes* very early, before recognizing text block tokens; the generated character can still be stripped by the indentation step. When you need a space produced at the end, use `\s` or `\040`.

## 5. Tracing an Example Through All Three Steps

Consider:

~~~java
String sample = """
        first
          second\s
        """;
~~~

Here the two content lines have different indentations; the `second` line is indented two spaces deeper than `first`, and at the end of the line there is a `\s` escape sequence.

1. **Line normalization:** line breaks become LF; in a file already using LF, no visible change occurs.
2. **Indentation stripping:** strips the common indentation; at this point the content looks like `first\n  second\s\n` (the two spaces before `second` remain, and `\s` is not yet translated).
3. **Escape processing:** `\s` becomes a space. The final value is `"first\n  second \n"`, having **one space after `second` and before LF**.

From this example we can deduce an important point: if the order were reversed so `\s` was translated *before* stripping trailing whitespace, the newly produced space could be deleted. Java specifies that **escapes are always processed last**, so that space is preserved.

## 6. Complete Program to Verify with Java

Save as **`TextBlockProcessingOrderDemo.java`**, and compile with Java 17 or newer (the mechanism has been official since Java 15). The `visible` helper replaces hard-to-see characters with clear markers: `·` for space, and `<LF>`, `<CR>`, `<TAB>` for control characters.

~~~java
public class TextBlockProcessingOrderDemo {
    public static void main(String[] args) {
        String layout = """
                <root>
                  <item>OK</item>
                </root>
                """;

        String trailing = """
                red  \s
                blue\s
                """;

        String joined = """
                Java\
                15
                """;

        String escapedTab = """
                \tlabel
                """;

        String explicitCR = """
                A\rB
                """;

        String withFinalLF = """
                end
                """;

        String withoutFinalLF = """
                end""";

        System.out.println("layout=" + visible(layout));
        System.out.println("trailing=" + visible(trailing));
        System.out.println("joined=" + visible(joined));
        System.out.println("escapedTab=" + visible(escapedTab));
        System.out.println("explicitCR=" + visible(explicitCR));
        System.out.println("withFinalLF=" + visible(withFinalLF));
        System.out.println("withoutFinalLF=" + visible(withoutFinalLF));
    }

    private static String visible(String s) {
        return s.replace(" ", "·")
                .replace("\t", "<TAB>")
                .replace("\r", "<CR>")
                .replace("\n", "<LF>");
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 TextBlockProcessingOrderDemo.java
java TextBlockProcessingOrderDemo
~~~

Exact output:

~~~text
layout=<root><LF>··<item>OK</item><LF></root><LF>
trailing=red···<LF>blue·<LF>
joined=Java15<LF>
escapedTab=<TAB>label<LF>
explicitCR=A<CR>B<LF>
withFinalLF=end<LF>
withoutFinalLF=end
~~~

The results above are confirmed with JDK 24. If you compile source with CRLF instead of LF, the text block values still use LF in `String` (except CRs intentionally created with the `\r` escape).

## 7. Mistakes to Avoid When Working with Whitespace

- **Assuming source line endings are always preserved per the OS:** text blocks normalize to LF. Convert to `System.lineSeparator()` only if the data-writing workflow genuinely requires the operating system's line terminator.
- **Thinking literal trailing spaces typed directly will be kept:** whitespace stripping runs before escapes. If the count of trailing spaces is critical data, use `\s`/`\040` and test explicitly.
- **Habitually calling `stripIndent()` or `translateEscapes()` a second time:** text blocks have already been processed by the compiler. Calling them again will transform the result a second time when data matches, contrary to your original intent.
- **Misinterpreting line-continuation `\` as a `\n` character:** on the contrary, it *removes* a line break; whereas `\n` produces an LF during the escape step.
- **Forgetting the closing delimiter position:** a closing delimiter on its own line usually retains a trailing `\n`, whereas placing it right after the final content omits that `\n`; the closing delimiter can also affect indentation depth.
- **Mixing tabs and spaces at the start of lines:** visual alignment may differ from the character count used by the algorithm to strip incidental whitespace.
- **Confusing Unicode escape processing with text block escapes:** `\u0020` is processed before the text block goes through the three steps; if your goal is a trailing space, use `\s`.

**Self-check:** Given the following text block:

~~~java
String check = """
        left\s
        right\
        now
        """;
~~~

The value is `"left \nrightnow\n"`: `\s` keeps one space after `left`, while the trailing `\` on the `right` line removes the LF so `right` joins directly onto `now`.

## Official Documentation

- Oracle, *Text Blocks*, Java SE 25: https://docs.oracle.com/en/java/javase/25/language/text-blocks.html
- Java Language Specification, §3.10.6 *Text Blocks*: https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6
- OpenJDK, *JEP 378: Text Blocks*: https://openjdk.org/jeps/378