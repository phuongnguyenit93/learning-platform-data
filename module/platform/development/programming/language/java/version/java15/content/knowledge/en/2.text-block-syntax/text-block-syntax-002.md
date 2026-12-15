# Opening and Closing Triple Double-Quote Delimiters in Java Text Blocks

A text block is a way of writing a `String` value using a pair of triple double-quote delimiters `"""`. This syntax is well suited when a string spans multiple lines, such as HTML, JSON, or multi-line messages. The rules below apply to Java 15 and later, including modern Java releases.

## 1. Recognizing the Opening and Closing Delimiters

Basic form:

```java
String message = """
        Dòng thứ nhất
        Dòng thứ hai
        """;
```

- **Opening delimiter**: three consecutive double quotes `"""`, optionally followed by horizontal whitespace (space, tab, form feed), and then a **mandatory line terminator**. Content starts only on the following line.
- **Closing delimiter**: three consecutive double quotes `"""`, terminating the content of the text block. The closing delimiter may be placed on its own line or immediately after the last content character.
- **Semicolon** `;` in the example terminates the Java assignment statement; it is not part of the closing delimiter.
- The resulting value has type `String`; this is neither variable interpolation syntax nor a new string type.

The text `Dòng thứ nhất` and `Dòng thứ hai` in the example above become two lines in the string. After removing the incidental indentation from source formatting, the value is equivalent to `"Dòng thứ nhất\nDòng thứ hai\n"`.

## 2. Mandatory Rule for the Opening Delimiter

**A line break must follow the opening delimiter.** You must not place content characters immediately after `"""` on the same line:

```java
// INVALID: no newline after the opening delimiter.
String a = """Xin chào""";

// INVALID: text immediately follows the opening delimiter, even though the rest wraps to a new line.
String b = """Xin chào
        mọi người
        """;
```

Correct form:

```java
String a = """
        Xin chào""";

String b = """
        Xin chào
        mọi người
        """;
```

For `a`, the string contains only `Xin chào`. For `b`, the two lines of text are separated by `\n`, and the string also has a `\n` at the end. The mandatory newline right after the opening delimiter **does not add a leading blank line to the string**: it only marks the boundary where content begins.

Horizontal whitespace after the opening delimiter and before the line terminator is valid, though not useful in most cases. Writing `"""` followed immediately by a newline is clearer.

## 3. Closing Delimiter Placement Determines the Trailing Newline

Both of the following forms are valid and produce different values:

```java
// Closing delimiter on its own line: preserves the newline after "Hello".
String withFinalNewline = """
        Hello
        """;

// Closing delimiter right after "Hello": no trailing newline.
String withoutFinalNewline = """
        Hello""";
```

Exact values:

| Variable | Value representation (showing `\n` for newline) | Length |
| --- | --- | ---: |
| `withFinalNewline` | `Hello\n` | 6 |
| `withoutFinalNewline` | `Hello` | 5 |

Rule of thumb: **a closing delimiter on its own line** typically preserves the newline at the end of the preceding content line; **a closing delimiter on the same line as the last character** does not add a trailing newline. This is crucial when comparing strings, writing files, or building payloads sent over a network.

A text block can be empty:

```java
String empty = """
        """;
System.out.println(empty.isEmpty()); // true
```

## 4. Runnable Java Program and Exact Output

Save the following code as `TextBlockDelimiters.java` (UTF-8 encoding):

```java
public class TextBlockDelimiters {
    private static String show(String value) {
        // Display actual newline characters as the two characters \ and n.
        return value.replace("\n", "\\n");
    }

    public static void main(String[] args) {
        String withNewline = """
                Xin chào
                """;
        String withoutNewline = """
                Xin chào""";
        String twoLines = """
                Dòng 1
                Dòng 2
                """;
        String empty = """
                """;

        System.out.println("withNewline=" + show(withNewline));
        System.out.println("withoutNewline=" + show(withoutNewline));
        System.out.println("twoLines=" + show(twoLines));
        System.out.println("emptyLength=" + empty.length());
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 TextBlockDelimiters.java
java TextBlockDelimiters
```

Output (the `\n` sequences are printed as the two characters `\` and `n` via the `show` method):

```text
withNewline=Xin chào\n
withoutNewline=Xin chào
twoLines=Dòng 1\nDòng 2\n
emptyLength=0
```

Thus, the newline of the opening delimiter does not appear at the start of the value; whether a trailing `\n` exists at the end of the value depends on where the closing delimiter is placed and the actual content.

## 5. How Does the Closing Delimiter Relate to Indentation?

In a text block, Java automatically removes **incidental indentation** from the source code. When the closing delimiter is on its own line, the indentation before the closing delimiter also participates in determining the incidental indentation to strip:

```java
String noLeadingSpaces = """
        <p>Xin chào</p>
        """;

String fourLeadingSpaces = """
            <p>Xin chào</p>
        """;
```

- `noLeadingSpaces` has the value `"<p>Xin chào</p>\n"`.
- `fourLeadingSpaces` has **four leading spaces**, followed by `<p>Xin chào</p>` and `\n`. The content line is indented four spaces deeper than the closing delimiter line, so those four spaces remain in the string.

When the closing delimiter is placed immediately after the content, there is no separate closing delimiter line to define a margin; Java still strips incidental indentation based on the content lines. Therefore, **do not assume every space visible in code is part of the `String`**. Inspect the actual value whenever whitespace layout matters.

Whether the source file uses LF or CRLF, line terminators inside a text block are normalized to `\n`. Trailing spaces on content lines are normally stripped during processing; to keep them, use an appropriate escape such as `\s`. This processing continues to apply in modern Java.

## 6. Can Double Quotes Be Used Inside the Content?

Yes. One or two consecutive double quotes inside text block content do not need to be escaped:

```java
String json = """
        {"name": "Lan", "active": true}
        """;
```

However, **three consecutive double quotes must not be written literally in the content**, because they may be interpreted as the closing delimiter. When you need to represent the triple double-quote sequence itself, escape one of the quotes, such as the first one:

```java
String explanation = """
        Dấu mở của text block là \"""
        """;
```

The value of `explanation` is the text `Dấu mở của text block là """` followed by a trailing newline. The `\` before the double quote is a Java escape; it does not appear in the resulting string. Because text blocks still process escapes like ordinary Java strings, they are **not raw strings**.

## 7. Common Errors and Fixes

| Error | Why It Fails or Surprises | How to Fix |
| --- | --- | --- |
| Writing `"""abc"""` on one line | Missing the mandatory line terminator after the opening delimiter | Add a newline immediately after the opening triple quotes |
| Writing text right after the opening delimiter before the newline | The opening delimiter only allows horizontal whitespace before the line terminator | Move the text to the next line |
| Using only one or two quotes to end the block | Text blocks require triple double quotes as the closing delimiter | Use `"""` |
| Placing the closing delimiter on its own line while not expecting a trailing `\n` | The content line before the closing delimiter has an actual newline | Move the closing delimiter immediately after the last character if no trailing newline is wanted |
| Assuming source indentation is always preserved | Java strips incidental indentation automatically | Check the indentation of both content and closing delimiter; verify the result |
| Including three consecutive double quotes in content without escaping | May be parsed as an early closing delimiter | Escape one of the three double quotes |

**Note on choosing syntax:** If a string has only a single short line, traditional syntax `"Xin chào"` is more readable. A text block can still contain a single line of content, but its opening delimiter still requires a line terminator.

## 8. Self-Check

Read the following valid code snippet:

```java
String first = """
        A
        B
        """;

String second = """
        A
        B""";
```

1. Write the exact value representation of `first` and `second`, showing newline characters as `\n`.
2. Which string has a trailing newline?
3. Can the first line be changed to `String first = """A`?

**Answers:** (1) `first` is `A\nB\n`; `second` is `A\nB`. (2) Only `first`. (3) No, because the opening delimiter must be followed by a line terminator before any content appears.

**Reference documentation:** [Oracle — Text Blocks](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html), [Java Language Specification §3.10.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6).
