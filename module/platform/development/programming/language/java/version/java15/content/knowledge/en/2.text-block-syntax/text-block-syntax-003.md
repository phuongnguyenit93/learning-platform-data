# Mandatory Newline After the Opening Delimiter of a Java Text Block

## 1. Rule to Remember

Since **Java 15**, `text block` is the official syntax for writing `String` values that can span multiple lines. It uses three double quotes (`"""`) at the beginning and end, and **the opening delimiter must end with a line terminator**. This rule continues to apply in modern Java, including Java 17, 21, and newer releases.

General form:

~~~text
"""[optional whitespace][line terminator]
content
"""
~~~

Specifically:

- The opening delimiter begins with exactly three double quotes `"""`.
- After the three double quotes, there may only be **0 or more** whitespace characters of kind **space, tab, or form feed**, followed **mandatorily** by a line terminator (LF, CR, or CRLF). No content characters, extra quotes, or `//` comments may appear there.
- **The string content begins only after the opening delimiter's line terminator.** This mandatory newline is part of the *opening delimiter syntax*; it does not automatically add a `\n` at the start of the `String`.
- The closing delimiter `"""` has no such requirement: it can appear immediately at the end of the last content line or on its own line. The closing delimiter's placement can determine whether the string contains a trailing `\n`.

This is a language rule checked at compile time; it does not depend on the IDE, operating system, or Markdown rendering format.

## 2. Invalid Syntax and Fixes

**Invalid — content appears immediately after the opening delimiter:**

~~~java
String message = """Xin chào!""";
~~~

This is not a valid way to write a single-line `String`. After the opening `"""`, Java requires a line terminator before `Xin chào!`. The compiler rejects it with an error about an illegal text block start; exact diagnostic wording may vary across `javac` versions.

**Invalid — there is a newline later, but not immediately after the opening delimiter:**

~~~java
String message = """Xin chào
Java""";
~~~

The newline *after* `Xin chào` cannot substitute for the mandatory newline *immediately after* the opening `"""`.

**Valid — the content line starts after the opening delimiter:**

~~~java
String message = """
        Xin chào!""";
~~~

The value of `message` is `"Xin chào!"` (no leading or trailing `\n`). A text block can certainly contain just **one line of content**; the mandatory requirement is the newline **after the opening delimiter**, not the number of content lines.

If you need a single-line string and do not benefit from text block layout, `String message = "Xin chào!";` is also a clear option.

## 3. Distinguishing the Opening Newline from Newlines in the Value

Observe the position of the closing delimiter in these three snippets:

~~~java
// No leading or trailing \n
String a = """
        Java""";

// Trailing \n because the closing delimiter is on the next line
String b = """
        Java
        """;

// Leading \n due to intentionally leaving a content line blank
String c = """

        Java""";
~~~

After Java strips incidental indentation, the corresponding values are:

| Variable | Actual value representation | Why? |
| --- | --- | --- |
| `a` | `"Java"` | The newline after opening `"""` belongs to the opening delimiter; the closing delimiter is right after `Java`. |
| `b` | `"Java\n"` | The line containing `Java` ends before the closing delimiter line, so that newline belongs to the content. |
| `c` | `"\nJava"` | There is **one real blank line** after the mandatory line terminator of the opening delimiter. |

If you write only the opening delimiter, a newline, and then the closing delimiter, a text block can represent an empty string:

~~~java
String empty = """
        """;
~~~

The value of `empty` is `""`. Not every text block contains newline characters.

## 4. Standalone Runnable Java 17+ Example

Save the following code in **`TextBlockOpeningDemo.java`**:

~~~java
public class TextBlockOpeningDemo {
    public static void main(String[] args) {
        String noFinalNewline = """
                Chào Java""";

        String finalNewline = """
                Chào Java
                """;

        String leadingBlankLine = """

                Chào Java""";

        String empty = """
                """;

        show("noFinalNewline", noFinalNewline);
        show("finalNewline", finalNewline);
        show("leadingBlankLine", leadingBlankLine);
        show("empty", empty);
    }

    private static void show(String label, String value) {
        String visible = value.replace("\n", "\\n");
        System.out.println(label + " = [" + visible + "] / length=" + value.length());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 TextBlockOpeningDemo.java
java TextBlockOpeningDemo
~~~

Standard output:

~~~text
noFinalNewline = [Chào Java] / length=9
finalNewline = [Chào Java\n] / length=10
leadingBlankLine = [\nChào Java] / length=10
empty = [] / length=0
~~~

The `show` method replaces actual newline characters with the two display characters `\` and `n`, allowing exact observation of the content. `String.length()` in this example counts UTF-16 code units; each character in `Chào Java` occupies one code unit.

Three takeaways: (1) the newline immediately after opening `"""` does **not** create a leading `\n`; (2) an *extra* blank line after the opening delimiter creates a leading `\n`; (3) moving the closing delimiter to its own line creates a trailing `\n` when the content line ends with a newline.

## 5. Whitespace on the Opening Line, Indentation, and Line Endings

**Whitespace after the opening delimiter.** Java allows spaces, tabs, or form feeds between the opening `"""` and the line terminator. For example, syntactically, `"""` followed by three spaces and a newline is still valid. However, you should not rely on trailing whitespace there because code formatters may automatically strip it. Any **non-whitespace character** (including `// comments`) before the line terminator makes the opening delimiter invalid.

**Indentation on subsequent lines.** Java automatically strips *incidental white space* from text block content. This step is separate from the rule requiring a newline after the opening delimiter. Do not deduce the number of preserved spaces in the string merely by counting visible indentation in source code; you must also account for the line containing the closing delimiter.

**Line terminators.** Source code may use LF, CR, or CRLF as the line terminator after the opening delimiter. When creating the `String` value, Java normalizes line terminators within the content to LF (`\n`), then processes indentation and escape sequences. Therefore, the syntactically required newline does not mean the string starts with the host operating system's line separator.

## 6. Common Errors and Self-Check

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| `"""hello"""` fails to compile | Text appears immediately after the opening delimiter | Move `hello` to the next line or use a regular string `"hello"`. |
| `""" // note` fails to compile | A comment appears before the mandatory line terminator | Place the comment on its own line **before** the text block. |
| String has an unexpected trailing `\n` | Closing delimiter is on its own line after the content | Place the closing delimiter immediately at the end of the content line if you want to omit the trailing `\n`. |
| String has an unexpected leading `\n` | There is an extra blank line after the opening delimiter's mandatory newline | Start the content immediately on the next line. |
| Whitespace in the string differs from expectations | Java strips incidental white space | Compare values by visualizing `\n` and checking the closing delimiter line. |

To self-check a text block: locate the **opening** `"""`; look to the end of that exact line—only whitespace is permitted before the line terminator; then identify the first content line and the position of the **closing** `"""`. Do not confuse the newline that forms part of the opening delimiter with actual newlines belonging to the content.

**Current reference:** [Java Language Specification, Section 3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se26/html/jls-3.html#jls-3.10.6).
