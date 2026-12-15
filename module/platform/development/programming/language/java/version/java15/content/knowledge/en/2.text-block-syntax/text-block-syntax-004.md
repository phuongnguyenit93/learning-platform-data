# Closing Delimiter Position and Trailing Newline in Java Text Blocks

## 1. What You Need to Know

A text block is a multi-line string literal written with an opening triple double quote `"""` and a closing triple double quote `"""`. Official since Java 15, it continues to be supported in Java 17, 21, and modern Java versions. The most common source of confusion is that **the position of the closing delimiter determines whether the resulting string contains a trailing newline (`\n`)**.

The two ways of writing below differ in their data:

```java
String withFinalNewline = """
        hello
        """;

String withoutFinalNewline = """
        hello""";
```

- `withFinalNewline` has the value `"hello\n"`: the line containing `hello` ends with a newline, and the closing delimiter is on the following line.
- `withoutFinalNewline` has the value `"hello"`: the closing delimiter is immediately after `hello`, so there is no trailing newline.

This is the **actual String value**, affecting string comparisons, file writing, payload generation, and tests. Source-code indentation is also governed by text block *incidental indentation* rules; it should be considered separately from the trailing newline.

## 2. Opening Delimiter, Content, and Closing Delimiter

A text block has the following structure:

```java
String message = """
        Dòng thứ nhất
        Dòng thứ hai
        """;
```

An actual line terminator **must appear after the opening triple double quotes** (optional whitespace may precede that line terminator). Content begins on the line following the opening line terminator, and the newline immediately after the opening delimiter **is not added to the start of the string**. The closing delimiter can sit on its own line or immediately after the final content. The closing delimiter does not require a newline immediately before it.

Invalid form:

```java
// Does not compile: content begins immediately after the opening delimiter.
String invalid = """hello""";
```

If you only need a single line, using the regular literal `"hello"` is simplest; text blocks shine when holding multiple lines or content containing many double quotes.

## 3. Closing Delimiter on Its Own Line: Has a Trailing Newline

```java
String text = """
        first
        second
        """;
```

The actual value is `"first\nsecond\n"`. Reading line by line in the source, there is a newline after `first` and also a newline after `second`. Placing the closing delimiter on the line below does not delete the newline before it.

Line terminators in a text block are normalized to LF (`'\n'`, U+000A), even when the source file uses CRLF. Therefore, if a protocol requires CRLF (`"\r\n"`), you cannot assume a text block will preserve the source file's CRLF.

## 4. Closing Delimiter Right After Content: No Trailing Newline

```java
String text = """
        first
        second""";
```

The actual value is `"first\nsecond"`. There is no newline between `second` and the closing delimiter, so `text.endsWith("\n")` returns `false`.

This can be applied to SQL, JSON, text, or output where the terminating character must be controlled precisely. However, do not assume every tool consuming the data ignores trailing newlines: when precision matters, verify the resulting value.

## 5. Runnable Example on Java 17+

Create the file `TextBlockEndingDemo.java`:

```java
public class TextBlockEndingDemo {
    public static void main(String[] args) {
        String a = """
                alpha
                beta
                """;

        String b = """
                alpha
                beta""";

        System.out.println(a.equals("alpha\nbeta\n"));
        System.out.println(b.equals("alpha\nbeta"));
        System.out.println(a.endsWith("\n"));
        System.out.println(b.endsWith("\n"));
        System.out.println(a.length());
        System.out.println(b.length());
    }
}
```

Compile and run:

```bash
javac TextBlockEndingDemo.java
java TextBlockEndingDemo
```

Exact output:

```text
true
true
true
false
11
10
```

The length of `"alpha\nbeta\n"` is 11 UTF-16 code units: `alpha` (5) + `\n` (1) + `beta` (4) + `\n` (1). The string without a trailing newline has length 10. Both examples show the same visible text in many tools, so checking `equals`, `endsWith`, or character codes is more reliable than visual inspection.

## 6. Closing Delimiter Position Also Affects Indentation

Java strips common leading whitespace treated as *incidental indentation*, allowing text blocks to be formatted cleanly in source code without putting all alignment spaces into the value. A closing delimiter on its own line also participates in determining the common indentation.

Example:

```java
String normal = """
        left
          right
        """;
```

The value is `"left\n  right\n"`: after stripping common indentation, `right` keeps two leading spaces.

If you shift the closing delimiter left or right on its own line, the common indentation level may change. Thus, **moving the closing delimiter can affect both the trailing newline and the number of leading spaces on lines**. When you only want to remove the trailing newline, place the closing delimiter immediately after the last content character and verify the resulting string; when you need to preserve leading spaces precisely, consider `\s` or explicit string-building operations.

Do not confuse spaces with newlines: `"hello "`, `"hello\n"`, and `"hello"` are three distinct strings.

## 7. Deliberately Controlling the Ending Character

### 7.1. Want One Trailing Newline

Place the closing delimiter on the line after the last content line:

```java
String payload = """
        success
        """;
// Value: "success\n"
```

### 7.2. Want No Trailing Newline

Place the closing delimiter immediately after the content:

```java
String payload = """
        success""";
// Value: "success"
```

### 7.3. Want Multiple Trailing Newlines

You can insert blank lines before the closing delimiter. The form below has two newlines after `success`:

```java
String payload = """
        success

        """;
// Value: "success\n\n"
```

If counting blank lines in source code becomes hard to read, write the ending characters explicitly using string concatenation:

```java
String payload = """
        success"""+ "\n\n";
```

### 7.4. Want to Keep Source Lines Without Putting a Newline into the String

A backslash `\` immediately before a newline in a text block is a *line continuation*: it removes that newline from the value. This is supported syntax, though you should only use it when it improves readability; placing the closing delimiter is usually clearer if the sole goal is omitting the trailing newline.

```java
String compact = """
        abc\
        def
        """;
// Value: "abcdef\n"
```

The line containing `abc\` produces no newline in the string; the newline after `def` remains because the closing delimiter is on its own line.

## 8. Common Mistakes and How to Check

1. **Assuming a text block always adds a trailing newline.** False: there is a trailing newline only if the source content has a newline right before the closing delimiter (or an escape/concatenation produces one). Compare the same-line and separate-line closing delimiter examples.
2. **Assuming a closing delimiter on its own line creates a blank line.** False: the newline after the last line only adds one `\n`; to get a genuine trailing blank line, another newline is required.
3. **Relying solely on `System.out.println(text)`.** `println` appends its own newline, making it hard to distinguish whether a newline was inside `text` or added by the print method. Use `text.endsWith("\n")`, `length()`, and `equals(...)`.
4. **Assuming OS-native line endings are preserved.** False: source newlines in a text block are normalized to LF. If CRLF is needed, construct `"\r\n"` explicitly.
5. **Moving the closing delimiter without checking indentation.** When the closing delimiter is on its own line, its indentation can alter the common indentation stripped. Run an expected-value comparison after editing.

A short check independent of visual output:

```java
String query = """
        SELECT 1""";
if (!query.equals("SELECT 1")) {
    throw new AssertionError("Unexpected ending or indentation");
}
```

## 9. Key Takeaways

- The opening delimiter `"""` must be followed immediately by a newline; the opening newline does not become the first character of the string.
- **Closing delimiter on its own line after the final content:** the newline at the end of that content line is preserved in the string (typically `\n`).
- **Closing delimiter right after the final content:** no trailing newline is introduced by the closing delimiter placement.
- A closing delimiter on its own line can also participate in determining incidental indentation.
- Verify string values using equality checks and length when payloads must be exact down to every character.

These rules belong to current Java text block syntax and are suitable for use on Java 17+ and newer Java releases.
