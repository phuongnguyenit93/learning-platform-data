# Empty and Single-Line Text Blocks (Java 15+)

## 1. Nature and Syntax Rules

A **text block** is a way to write a `java.lang.String` value using triple double-quote delimiters `"""`. This feature has been official since **Java 15** and continues to be supported in modern Java releases. Text blocks are typically used to make multi-line strings easier to read, but they can also represent an **empty string** or a **string with just a single line of content**.

There are two syntax rules to remember:

- After the **opening triple double quotes** `"""`, a source-code line terminator is mandatory (optional whitespace may precede the line terminator). Do not place content on the same line as the opening delimiter.
- The **closing triple double quotes** `"""` can be placed right after the last character of content or on a separate line. This placement determines whether a trailing newline is kept in the string.

The following example is **syntactically invalid** (shown only to recognize the error; do not put it in a runnable program):

~~~java
String invalid = """Xin chào!"""; // Error: missing newline after opening delimiter
~~~

The line break *immediately after the opening delimiter* serves only as syntax and **does not automatically produce** a leading `\n` character in the string.

## 2. Empty Text Block: Exact Value Is `""`

~~~java
String empty = """
        """;
~~~

The closing delimiter sits at the start of the first content line; after Java processes indentation, there are no characters between the delimiters. Therefore:

- `empty.equals("")` returns `true`.
- `empty.length()` equals `0`.
- `empty.isEmpty()` returns `true`.

Do not confuse an **empty string** with a string containing a newline character. Simply adding **one blank line inside the text block** as shown below produces a different result:

~~~java
String onlyNewline = """

        """;
~~~

The value of `onlyNewline` is `"\n"`: `length() == 1`, `isEmpty() == false`, yet `isBlank() == true`. In the source code, there is one blank line between the opening and closing delimiters; the line terminator ending that blank line belongs to the content.

## 3. Single-Line Content with No Trailing `\n`

~~~java
String oneLine = """
        Xin chào!""";
~~~

This is a valid text block, even though the Java string value has only one line. It is completely equivalent to:

~~~java
String oneLine = "Xin chào!";
~~~

Because the closing delimiter is placed **immediately after the exclamation mark**, there is no trailing newline in the string. Indentation used to align the source code is stripped by Java according to *incidental indentation* rules. `oneLine.equals("Xin chào!")` evaluates to `true`.

**Distinguishing source line count from value line count:** even though a text block must span at least two lines in a `.java` file, the resulting `String` content can still have one line or zero lines.

## 4. Single-Line Content with a Trailing Newline

Compare with placing the closing delimiter on its own line:

~~~java
String withFinalNewline = """
        Xin chào!
        """;
~~~

The equivalent value is `"Xin chào!\n"`, which **differs** from `"Xin chào!"`. The line containing the closing delimiter does not add content by itself; it is the newline **after** `Xin chào!` and **before** the closing delimiter that becomes the trailing `\n`.

| Case | `String` value | Length / characters to note |
| --- | --- | --- |
| Closing delimiter right after opening delimiter on the next content line | `""` | 0 characters |
| Single line `Xin chào!`, closing delimiter right at end of content | `"Xin chào!"` | No trailing `\n` |
| Single line `Xin chào!`, closing delimiter on the next line | `"Xin chào!\n"` | Has one trailing `\n` |
| One blank line between opening and closing delimiters | `"\n"` | One newline character |

In text blocks, Java normalizes source line terminators to **LF (`\n`)**, even if the file is saved with CRLF on Windows. Therefore, when comparing strings or writing tests, pay attention to the actual `\n` characters present in the value.

## 5. Runnable Program: Verifying All Four Cases

Save as **`TextBlockOneLineDemo.java`** (Java 15 or later):

~~~java
public class TextBlockOneLineDemo {
    public static void main(String[] args) {
        String empty = """
                """;

        String oneLine = """
                Xin chào!""";

        String withFinalNewline = """
                Xin chào!
                """;

        String onlyNewline = """

                """;

        System.out.println("empty.length = " + empty.length());
        System.out.println("oneLine.equals = " + oneLine.equals("Xin chào!"));
        System.out.println("withFinalNewline.equals = "
                + withFinalNewline.equals("Xin chào!\n"));
        System.out.println("onlyNewline.equals = "
                + onlyNewline.equals("\n"));
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 TextBlockOneLineDemo.java
java TextBlockOneLineDemo
~~~

Standard output:

~~~text
empty.length = 0
oneLine.equals = true
withFinalNewline.equals = true
onlyNewline.equals = true
~~~

These `equals` comparisons reveal the exact string content, including newline characters that are hard to see when calling `println` alone. The example was compiled and run on JDK 24; the semantics here apply from Java 15 onward, without requiring any preview feature flag.

## 6. Practical Notes and Common Errors

1. **Writing content right after the opening delimiter:** `"""Hello"""` is invalid. Always add a line break right after the opening delimiter.
2. **Forgetting the trailing newline:** a closing `"""` on its own line normally retains the `\n` of the last content line; when a single-line value without `\n` is needed, place the closing delimiter right after the content as in Section 3.
3. **Confusing empty with whitespace/newline-only:** `isEmpty()` checks for length 0; `isBlank()` checks whether a string contains only whitespace characters, so `"\n"` is blank but not empty.
4. **Assuming indentation whitespace is always preserved:** Java automatically strips incidental indentation and normally strips trailing whitespace on lines. If data requires exact whitespace, verify using `equals` or character codes; when you intentionally need to preserve a trailing space, you can use the `\s` escape.
5. **Overusing text blocks for very short strings:** if you only need `""` or `"Xin chào!"` in application code, a standard string literal is usually shorter and clearer. Text blocks are most useful when strings are multi-line, require layout fidelity, or follow a consistent text block template style.

**Self-check:** if a text block currently evaluates to `"OK\n"` and you want to change it to `"OK"` without adding string-manipulation calls, move the closing `"""` onto the same line immediately after `OK`.

## Official Documentation

- Oracle, *Text Blocks* (Java 25): https://docs.oracle.com/en/java/javase/25/language/text-blocks.html
- OpenJDK, *JEP 378: Text Blocks* (standard feature since Java 15): https://openjdk.org/jeps/378
