# Line-Continuation Escapes to Join Source Lines in Text Blocks (Java 15+)

## Goal and Scope

This lesson focuses on the **line-continuation escape** in Java *text blocks*: placing a backslash `\` immediately before a line terminator in source code to **omit that line break from the `String` value**. After completing this lesson, you will be able to predict the resulting string, distinguish it from `\n` and `\\`, deliberately control spaces and indentation, and avoid unintentionally altering payloads or test data.

Text blocks along with the two additional escapes `\s` and `\` followed by a line terminator became a **standard feature in Java 15 (JEP 378)** and continue to apply in modern Java. The complete example below runs on **JDK 17 or later**, without enabling preview features.

## 1. Meaning of the Line-Continuation Escape

With normal lines in a text block, line breaks in the content usually become `\n` characters in the `String`. When you want to spread a long line of text across **multiple lines of Java code** without **keeping a newline** at the source break, place `\` at the very end of the content line:

```java
String phrase = """
        Hello, \
        Java!\
        """;

System.out.println(phrase.equals("Hello, Java!")); // true
```

The result is the string `Hello, Java!`; there is no `\` or `\n` at the join point. The space between the two words is preserved **because there is a space before the backslash** on the first line: `Hello, \`. The `\` after `Java!` also removes the newline right before the line containing the closing `"""`.

In Java documentation, this syntax is often written as **`\` + `LineTerminator`**. `LineTerminator` is an actual source-file line terminator (LF, CR, or CRLF), not the two printable characters `\` and `n`.

### Comparing the Same Content

```java
String normal = """
        Hello,
        Java!
        """;
// Value: "Hello,\nJava!\n"

String joined = """
        Hello,\
        Java!\
        """;
// Value: "Hello,Java!"

String withSpace = """
        Hello, \
        Java!\
        """;
// Value: "Hello, Java!"
```

**Key point:** a trailing `\` **only removes that backslash and the line terminator**. It **does not automatically insert a space**, comma, or any separator. The remaining characters on both sides are concatenated directly according to their values after Java processes indentation.

## 2. Valid Syntax and Usage Conditions

A text block starts with three double quotes `"""` followed by a line terminator; the closing delimiter is also `"""`. Inside the content, place a backslash immediately before an *actual line break*:

```java
String oneLine = """
        Phần thứ nhất \
        tiếp nối ở dòng sau.\
        """;
```

To keep things predictable, make `\` the very last character on the line, **with no spaces or comments after it**. If another character sits between the backslash and the line break, you cannot rely on line continuation as above; certain invalid escape sequences also cause compile errors. Tools that automatically add or strip trailing whitespace can affect how source code reads, so line-continuation examples should show the position of `\` clearly.

**This syntax does not apply to traditional single-line string literals:**

```java
// INVALID: a "..." literal cannot contain an actual line terminator.
String invalid = "Hello, \
Java!";
```

With ordinary literals, use `+` to concatenate Java strings or use `\n` if you actually want a newline character:

```java
String concatenated = "Hello, " +
                      "Java!";
String twoLines = "Hello,\nJava!";
```

The `invalid` snippet above **only illustrates invalid syntax**; do not include it in a Java file you intend to compile. All other snippets in this lesson can be used in an appropriate Java method.

## 3. Distinguishing Three Commonly Confused Backslash Forms

| Written in Java code | Meaning when constructing `String` | Is there a newline character in the value? |
| --- | --- | --- |
| Normal text block content line ending | Actual line terminator is kept as `\n` (LF) | Yes |
| `\` right before source line terminator in a text block | Line-continuation escape: removes both backslash and line terminator | No, at that position |
| `\n` (two source characters `\` and `n`) | Escape producing **one** LF character in the string | Yes |
| `\\` | Escape producing **one** literal backslash character | No |
| `\s` | Escape producing **one** literal space character | No |

Example separating `\n` from the line-continuation escape:

```java
String actualNewline = """
        A\nB\
        """;
System.out.println(actualNewline.equals("A\nB")); // true

String noNewline = """
        A\
        B\
        """;
System.out.println(noNewline.equals("AB")); // true
```

In the first example, `\n` produces an LF in the string, while `\` at the end of line `B` only removes the trailing newline. In the second example, both source line breaks are removed, so `A` and `B` are adjacent.

**Do not confuse with `\\n`:** a Java string containing `\\n` holds a backslash character followed by the letter `n`, not an LF. When crafting JSON examples or escape tests, distinguish between visible text and the actual stored characters.

## 4. How Does Line Continuation Interact with Whitespace?

Java does not insert a space at the join point. Therefore, you must **explicitly decide** whether you want whitespace between the joined pieces.

### 4.1. Joining Two Pieces Directly

```java
String token = """
        java\
        text\
        block\
        """;

System.out.println(token.equals("javatextblock")); // true
```

Useful when splitting a very long token or fixed string solely to keep source code readable.

### 4.2. Keeping a Space Between Words

```java
String sentence = """
        Lorem ipsum dolor sit amet, \
        consectetur adipiscing elit.\
        """;

System.out.println(sentence.equals(
        "Lorem ipsum dolor sit amet, consectetur adipiscing elit.")); // true
```

The space before `\` sits **between non-trailing-whitespace characters** (since `\` ends the line), so it is preserved in the value after removing the line terminator. If you omit that space, the word at the end of one line and the word at the start of the next run together directly.

You can also use the `\s` escape for an intentional space:

```java
String message = """
        Please\s\
        continue\
        """;

System.out.println(message.equals("Please continue")); // true
```

Here `\s` produces a space, while `\` continues to the next line. This style is helpful when you want the preserved space to be unmistakable, especially in examples requiring exact character matching.

### 4.3. Relative Indentation on the Following Line Still Matters

```java
String indentedJoin = """
        A\
          B\
        """;

System.out.println(indentedJoin.equals("A  B")); // true
```

Java strips the common indentation of the text block before translating escapes. The line containing `B` is indented **two extra spaces** relative to the common indentation, so those two spaces become string content. Once the newline is removed by `\`, the result is `"A  B"`, not `"AB"`.

**Practical rule:** before predicting a text block containing `\`, first determine the content after line normalization and common indentation stripping, and only then remove the `\` + line terminator pairs.

## 5. Relationship to the Trailing Newline of a Text Block

When the closing `"""` sits on its own line, the last content line normally gets a trailing `\n`:

```java
String withFinalNewline = """
        line one
        line two
        """;

System.out.println(withFinalNewline.equals("line one\nline two\n")); // true
```

If you do not want that final `\n` character, you can place `\` at the very end of the last content line:

```java
String withoutFinalNewline = """
        line one
        line two\
        """;

System.out.println(withoutFinalNewline.equals("line one\nline two")); // true
```

Or place the closing delimiter immediately after the final content:

```java
String closingOnSameLine = """
        line one
        line two""";

System.out.println(closingOnSameLine.equals("line one\nline two")); // true
```

Both approaches omit the trailing newline in this case, yet **closing delimiter placement also affects indentation-stripping rules**, so do not assume the two forms always produce identical strings in every layout. Use a trailing `\` when you want the closing delimiter on its own line without a trailing newline in the resulting string.

If output is compared byte-for-byte (payloads, snapshots, digital signatures), an unexpected `\n` is a real difference; do not rely on `println()` to spot it because printing itself adds a line terminator.

## 6. Why Does Java Process Steps in This Order?

According to the Java Language Specification, text block content is processed in order:

1. **Line normalization:** CRLF or CR in source is normalized to LF (`\n`).
2. **Whitespace stripping:** common indentation and trailing whitespace are handled similarly to `String.stripIndent()`.
3. **Escape translation:** handled like `String.translateEscapes()`, where `\` + line terminator is replaced with the **empty string**.

Because escapes are translated **after indentation stripping**, relative extra indentation on a subsequent line can remain when two lines are joined. And because `\s` becomes a space only in the final step, it can preserve a space that trailing-whitespace stripping would otherwise remove.

Newline normalization also keeps this behavior consistent across source files using LF and CRLF: line-continuation always removes the corresponding terminator, and any remaining normal newlines in the content produce LF in the text block result. Using `\` for line continuation is **not the same** as stripping all newlines via `String.replace("\n", "")`: it applies only at the chosen positions in source code.

## 7. Practical Example: Keeping Long Single-Line Content Readable

Suppose you need to declare a long fixed notice that outputs as a single line while splitting the source for easier code review:

```java
String notice = """
        Your session will expire soon; \
        save your work before continuing.\
        """;
```

The exact value is:

```text
Your session will expire soon; save your work before continuing.
```

There is no trailing newline. When the content is JSON, HTML, or SQL with dynamic parameters, line continuation only helps format the source code; it does **not** replace a serializer, HTML escaping, or SQL parameter binding. If you actually want real newlines (such as multi-paragraph messages or readable SQL queries), do not join them unnecessarily.

An SQL illustration where long lines are split in source while the stored statement stays properly joined:

```java
String sql = """
        SELECT id, title FROM books \
        WHERE category_id = ? \
        ORDER BY title\
        """;
```

The value is the single line `SELECT id, title FROM books WHERE category_id = ? ORDER BY title`. When running with user values, use `PreparedStatement` to bind parameters; never concatenate untrusted data directly into a `String`.

## 8. Complete Program and Exact Stdout

Create the file **`LineContinuationDemo.java`** in UTF-8:

```java
public class LineContinuationDemo {
    public static void main(String[] args) {
        String joined = """
                Lorem ipsum dolor sit amet, \
                consectetur adipiscing elit.\
                """;

        String touching = """
                java\
                text\
                block\
                """;

        String withFinalNewline = """
                line one
                line two
                """;

        String withoutFinalNewline = """
                line one
                line two\
                """;

        String withSpace = """
                Please\s\
                continue\
                """;

        String withRelativeIndent = """
                A\
                  B\
                """;

        System.out.println("joined=" + joined.equals(
                "Lorem ipsum dolor sit amet, consectetur adipiscing elit."));
        System.out.println("touching=" + touching.equals("javatextblock"));
        System.out.println("finalNewline="
                + withFinalNewline.endsWith("\n"));
        System.out.println("noFinalNewline=" + withoutFinalNewline.equals(
                "line one\nline two"));
        System.out.println("space=" + withSpace.equals("Please continue"));
        System.out.println("relativeIndent="
                + withRelativeIndent.equals("A  B"));
    }
}
```

Compile and run with JDK 17+ (text blocks have been standard since Java 15):

```bash
javac -encoding UTF-8 LineContinuationDemo.java
java LineContinuationDemo
```

**Exact stdout:**

```text
joined=true
touching=true
finalNewline=true
noFinalNewline=true
space=true
relativeIndent=true
```

The output demonstrates: (1) joining two segments with an intentional space, (2) joining directly with no separator, (3) a trailing newline exists without the escape, (4) a final escape removes the trailing newline, (5) `\s` preserves a space, and (6) relative indentation on the next line can become content after joining. Comparing with `equals()` surfaces characters that are hard to see visually.

## 9. Common Mistakes

| Symptom | Explanation | How to fix |
| --- | --- | --- |
| Wanted `"Hello, Java!"` but got `"Hello,Java!"` | Line continuation removes the newline without inserting a space | Add a space before `\` or use `\s\` |
| Wanted one line but string still contains `\n` | A content line lacks `\` at the source break | Add `\` on every line that needs to be joined |
| Output has unexpected extra spaces | The next line had *relative* indentation retained after `stripIndent` | Inspect line indentation and closing delimiter placement |
| Difference at the end of the string | Missing or extra newline before the closing delimiter | Check `endsWith("\n")` and whether the last line has `\` |
| Thought `\n` joins lines | `\n` inserts an LF newline into the string | Use backslash followed by an actual source line break to omit a newline |
| `\` appears in the output | Wrote `\\`, which escapes a literal backslash | Distinguish `\\` from `\` + line terminator |
| Text block fails to compile | Put content right after opening `"""` or wrote an invalid escape | Put a newline right after the opening delimiter and check escape sequences |
| String literal `"..."` errors on a source line break | Traditional string literals cannot span actual line terminators | Concatenate literals with `+` or switch to a text block |
| Single-line content merges tokens when split in source | `\` placed right next to a word/symbol without a separator | Predict the full string and add an `equals` check |

Also, do not treat `\` line continuation as a universal tool to "fix all whitespace." This escape exists for **wrapping lines to improve source readability**; if you genuinely need dynamic string assembly, use APIs like `String.join(...)` or `StringBuilder`.

### How to Self-Check in a Project

- Put the expected text inside an assertion, such as `expected.equals(actual)`, especially if the data is sensitive to spaces/newlines.
- Compare `length()` or render the content in a visible representation when suspecting hidden characters.
- Keep code-formatting settings consistent so automatic re-indentation does not accidentally alter the actual content of text blocks.
- If the output format mandates CRLF, handle it explicitly when writing files/data; text blocks normalize ordinary source newlines to LF.

## 10. Self-Check Exercises

**Exercise 1.** Predict the result:

```java
String value = """
        A\
        B\
        C\
        """;
```

Answer: `"ABC"`; no trailing newline.

**Exercise 2.** Predict the string length:

```java
String value = """
        Hi \
        Java\
        """;
```

Answer: `7` characters, corresponding to `"Hi Java"` (two characters in `Hi`, one space, four characters in `Java`).

**Exercise 3.** Fix the following text block to get `"one two"` while keeping the closing delimiter on its own line:

```java
String value = """
        one\
        two
        """;
```

One solution is to insert a space before `\` on the `one` line and add `\` on the `two` line to strip the trailing newline:

```java
String value = """
        one \
        two\
        """;
```

**Exercise 4.** Explain why you should not use `\` to join every line in multiline JSON. Answer: it removes newlines right at the join points, altering the string layout; moreover, JSON still requires valid syntax, commas, spaces, and dynamic content needs a serializer. Only use line continuation where you understand its effect on the value.

## Key Takeaways

A `\` escape **placed immediately before a source line break** in a text block removes both the backslash and that line break, letting you split Java source across multiple lines while producing a continuous string. Java does not add spaces automatically, relative indentation can still be preserved, and `\n` is an escape that **inserts a newline**, the opposite of line continuation. When reasoning about text blocks, always trace the three phases: **newline normalization → incidental whitespace stripping → escape translation**.

### Official Documentation

- [OpenJDK JEP 378 – Text Blocks](https://openjdk.org/jeps/378)
- [Oracle Programmer's Guide to Text Blocks – New Escape Sequences](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html)
- [Java Language Specification, Section 3.10.6 (Text Blocks)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6)
- [Java Language Specification, Section 3.10.7 (Escape Sequences)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.7)
