# Text Blocks: Mandatory Newline After Opening `"""` in Java

> **Context:** Java 14 → **Text blocks** → **Mandatory newline after opening delimiter**. Text blocks were previewed in Java 13 (JEP 355), previewed a second time in Java 14 (JEP 368), and became **official in Java 15** (JEP 378). This article uses only the official syntax that still applies in modern Java. Examples use a currently supported JDK (such as JDK 21/25), compiled with `--release 17`; do not install old JDK 14 and do not enable `--enable-preview`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. State the exact rule: **after the opening triple double quotes `"""` there must be a line terminator**, optionally with permitted whitespace characters in between.
2. Explain why `String s = """Hello""";` is a **compilation error**, even when the desired string has only one line.
3. Properly write multiline text blocks and text blocks storing a string with no newlines.
4. Distinguish between the **mandatory newline in source code after the opening delimiter** and an **actual newline in the `String` value**.
5. Understand how the position of the closing `"""` affects the **trailing newline of the string**.
6. Know how to handle intentional blank lines, indentation (*incidental indentation*), line-ending normalization, and the `\` escape at the end of a line.
7. Use a standalone Java program to verify the actual value instead of guessing from how an IDE displays it.

## 2. Official Syntax Rules

A text block is a way to write a **`String` value** using triple double-quote delimiters:

~~~java
String message = """
    Hello
    Java
    """;
~~~

The opening part is not merely `"""` on its own in the full grammatical sense. According to the Java Language Specification, the **opening delimiter** consists of:

1. **Three consecutive double-quote characters:** `"""`.
2. **Zero or more permitted whitespace characters:** space (ASCII space), tab, form feed.
3. **One mandatory line terminator:** LF (`\n`), CR (`\r`), or CRLF (`\r\n`) in the source text.

Abbreviated grammar representation, for reading only:

~~~text
""" [space/tab/form-feed]* <line-terminator>
    <text block content>
"""
~~~

In the diagram, square brackets and `*` denote optional/repeated grammar items, **not Java code**. The content starts **after the opening delimiter's line terminator**, and must not be written right after `"""` on the same line.

Distinguish clearly between these two statements:

- **True:** immediately after `"""` there may be *some permitted whitespace* before the line terminator.
- **False:** an immediate `\n` with no whitespace at all is required; the specification does not mandate that.

As a formatting practice, **place the line break immediately after `"""`**, without adding trailing spaces since they offer no readability benefit and are easily stripped by formatters.

### Valid Code

~~~java
String name = """
    Java
    """;
~~~

### Invalid Code

~~~java
String name = """Java"""; // ERROR: content starts immediately after the opening delimiter
~~~

This is an **intentionally non-compilable illustrative snippet**. The compiler reports an error due to a missing line terminator in the opening delimiter. A Java text block **cannot have its opening delimiter, content, and closing delimiter all on the same source line**.

## 3. Why Is a Newline Required After the Opening Delimiter?

The rule of opening on one line and starting content on the next allows Java to handle **indentation** of multiline strings consistently. It also clearly separates text blocks from traditional `"..."` strings.

Consider:

~~~java
String greeting = """
    Xin chào
    Java
    """;
~~~

The newline located **immediately after the opening delimiter** belongs to the opening delimiter's syntax. That newline **does not by itself produce a `\n` character at the start of `greeting`**.

After line normalization and indentation stripping, the value of `greeting` in the example is equivalent to:

~~~java
String greeting = "Xin chào\nJava\n";
~~~

Therefore:

- The value starts with `X`, **not** `\n`.
- There is a `\n` between `Xin chào` and `Java`.
- There is a `\n` at the end because **the line containing `Java` ends with a newline before the closing delimiter on its own line**.
- The leading spaces used to indent Java code here are treated as *incidental indentation* and stripped from the value.

**Common confusion:** "A mandatory newline after the opening delimiter" is a **source-code tokenization rule**; "does the `String` value have a leading or trailing newline?" is a **question of content and closing delimiter placement**. The two questions cannot be treated as the same.

## 4. Standalone Example: Observing the Mandatory Newline Without a Leading `\n`

Create a file named **`TextBlockOpeningDemo.java`**:

~~~java
public class TextBlockOpeningDemo {
    public static void main(String[] args) {
        String greeting = """
                Xin chào
                Java
                """;

        System.out.println(
                greeting.equals("Xin chào\nJava\n"));
        System.out.println(greeting.startsWith("\n"));
        System.out.println(greeting.replace("\n", "|"));
    }
}
~~~

Compile and run with a current JDK supporting target 17:

~~~bash
javac --release 17 TextBlockOpeningDemo.java
java TextBlockOpeningDemo
~~~

**Exact stdout:**

~~~text
true
false
Xin chào|Java|
~~~

Explanation:

1. `equals("Xin chào\nJava\n")` is `true` because both forms produce the exact same characters.
2. `startsWith("\n")` is `false`: the newline after the opening delimiter **does not become a leading newline in the string**.
3. `replace("\n", "|")` turns the newlines **actually present in the value** into a clearly visible `|` symbol.

The example does not depend on how the terminal renders blank lines; the `equals` and `startsWith` checks clarify the exact `String` content.

## 5. Not Every Text Block Stores a Multiline String

A text block **must have a line terminator after the opening delimiter in source code**, yet **its value** does not necessarily contain a `\n` character. The closing delimiter can be placed right after the last content character, on the **last content line**:

~~~java
String oneLine = """
    Java""";
~~~

Equivalent value:

~~~java
String oneLine = "Java";
~~~

Placing the closing `"""` immediately after `Java` means **there is no trailing newline**. Even though the string has only one line, the opening delimiter must still have a line terminator before content begins.

If the goal is to store a simple word like `"Java"`, prefer a **regular string literal** for cleaner code:

~~~java
String language = "Java";
~~~

Text blocks provide much greater value when storing multiline SQL, HTML, sample JSON, code snippets, or content with many double quotes. **Do not use text blocks just to replace every `"..."` regardless of need.**

## 6. Closing Delimiter Position Determines the Trailing `\n`

Both forms below have the **mandatory line terminator after the opening delimiter**. The difference lies in where the **closing** `"""` is placed.

### Closing Delimiter on Its Own Line: Has Trailing `\n`

~~~java
String withFinalNewline = """
    A
    B
    """;
~~~

Value: `"A\nB\n"`.

### Closing Delimiter Immediately After the Last Line: No Trailing `\n`

~~~java
String withoutFinalNewline = """
    A
    B""";
~~~

Value: `"A\nB"`.

Both forms are valid. Which one to choose depends on the data being produced. For example, a standard text file usually has a trailing newline, whereas a value used for comparison or a single-line JSON fragment concatenated with other content may not need one.

### Standalone Example: Comparing Actual Values

Create a file named **`TextBlockClosingDemo.java`**:

~~~java
public class TextBlockClosingDemo {
    public static void main(String[] args) {
        String withEnd = """
                A
                B
                """;

        String withoutEnd = """
                A
                B""";

        String singleLine = """
                Java""";

        System.out.println(withEnd.equals("A\nB\n"));
        System.out.println(withoutEnd.equals("A\nB"));
        System.out.println(singleLine.equals("Java"));
        System.out.println(withEnd.replace("\n", "|"));
        System.out.println(withoutEnd.replace("\n", "|"));
    }
}
~~~

Run:

~~~bash
javac --release 17 TextBlockClosingDemo.java
java TextBlockClosingDemo
~~~

**Exact stdout:**

~~~text
true
true
true
A|B|
A|B
~~~

A frequent mistake is putting the closing delimiter on its own line and then being surprised that the string has a trailing `\n`. To check, use `equals`, `endsWith("\n")`, or display it by replacing `\n` with a marker as in the example.

## 7. How Do You Actually Get a Blank Line at the Start of a String?

To make a string begin with a newline, add **a blank line after the opening line**. The mandatory newline of the opening delimiter is **not enough** to create a leading newline in the string.

Example:

~~~java
String withLeadingBlank = """

    Dữ liệu
    """;
~~~

In this source code:

- Line 1: `String ... = """`, ending with the mandatory newline.
- Line 2: a blank line **belonging to the content**.
- Line 3: `Dữ liệu`.
- Line 4: closing delimiter.

The value is equivalent to `"\nDữ liệu\n"`. Thus an **actual blank line** produces the leading `\n` in the string, whereas the line terminator right after the opening delimiter only serves to terminate the opening delimiter.

### Standalone Example: A Blank Line as Content

Create a file named **`LeadingBlankLineDemo.java`**:

~~~java
public class LeadingBlankLineDemo {
    public static void main(String[] args) {
        String noLeadingBlank = """
                Alpha
                """;

        String withLeadingBlank = """

                Alpha
                """;

        System.out.println(noLeadingBlank.startsWith("\n"));
        System.out.println(withLeadingBlank.startsWith("\n"));
        System.out.println(withLeadingBlank.equals("\nAlpha\n"));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 LeadingBlankLineDemo.java
java LeadingBlankLineDemo
~~~

**Exact stdout:**

~~~text
false
true
true
~~~

During code review, distinguish between **an intentional blank line in content** and **a blank line accidentally added by a formatter or edit**. For strings with exact formatting requirements, test the actual content to prevent unintended changes.

## 8. Indentation and Line Breaks: Related Rules That Differ

Text blocks are usually placed inside a class or method and must be indented to keep Java code readable. The compiler strips excess indentation whitespace as **incidental indentation**, so the string value does not carry all the spaces used to align source code.

Example:

~~~java
String html = """
        <main>
          <h1>Java</h1>
        </main>
        """;
~~~

Generated value:

~~~text
<main>
  <h1>Java</h1>
</main>
~~~

with a final `\n` at the end (hard to spot in a plain output block, but checkable via `endsWith("\n")`). The common leading spaces before the lines are not kept as content; the extra indentation before `<h1>` is preserved because it is meaningful in the content.

Rules to distinguish:

| Aspect | Behavior |
| --- | --- |
| Line terminator after opening `"""` | **Mandatory for valid syntax**, does not become a leading `\n`. |
| Line breaks between content lines | Become `\n` in the value after normalization. |
| Leading spaces used for code indentation | May be stripped by the incidental indentation algorithm. |
| Trailing spaces at the end of each content line | Normally treated as incidental and stripped; can be kept intentionally using the `\s` escape. |
| Position of closing `"""` | Determines whether there is a trailing newline and can affect the incidental indentation level. |

**The indentation level is not determined by which column the opening delimiter sits in.** The content lines and the closing delimiter position govern how Java strips non-essential whitespace. If you need exact whitespace preservation, write tests on the `String` value rather than relying on visual alignment in the IDE.

### Standalone Example: Readable JSON Source

Create a file named **`TextBlockIndentationDemo.java`**:

~~~java
public class TextBlockIndentationDemo {
    public static void main(String[] args) {
        String json = """
                {
                  "topic": "Java",
                  "lessons": 3
                }
                """;

        String expected = "{\n"
                + "  \"topic\": \"Java\",\n"
                + "  \"lessons\": 3\n"
                + "}\n";

        System.out.println(json.equals(expected));
        System.out.println(json.endsWith("\n"));
        System.out.println(json.lines().count());
    }
}
~~~

Run:

~~~bash
javac --release 17 TextBlockIndentationDemo.java
java TextBlockIndentationDemo
~~~

**Exact stdout:**

~~~text
true
true
4
~~~

`String.lines()` counts four lines of text in the example; the trailing newline does not produce a fifth empty line under this method's contract. A text block is a **regular `String`**, and does not automatically parse or validate JSON. When inserting untrusted data into real JSON, use a proper JSON library for encoding and validation instead of concatenating raw input into a text template.

## 9. Source-Code Line Terminators and String Value

In Java source code, a line can end with:

- LF (common on Linux/macOS and in repositories);
- CRLF (often seen in some files on Windows);
- CR (less common, though still specified).

**All of these can satisfy the mandatory line terminator after the opening delimiter.** When producing a text block value, Java normalizes line terminators in content to **LF `\n`**, even if the source file uses CRLF lines.

For instance, if the source file uses CRLF, the text block:

~~~java
String s = """
    A
    B
    """;
~~~

still has the value `"A\nB\n"`. It **does not produce `"A\r\nB\r\n"`** just because the source file is on Windows.

This is why text block results should be compared against `\n` unless another requirement applies. When you need to output a file with a specific protocol or OS line ending, handle it explicitly when writing/exporting the file rather than relying on Java source line endings.

### Standalone Example: Checking LF in the Value

Create a file named **`TextBlockLineEndingDemo.java`**:

~~~java
public class TextBlockLineEndingDemo {
    public static void main(String[] args) {
        String text = """
                A
                B
                """;

        System.out.println(text.equals("A\nB\n"));
        System.out.println(text.indexOf('\r') == -1);
        System.out.println(text.indexOf('\n') >= 0);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 TextBlockLineEndingDemo.java
java TextBlockLineEndingDemo
~~~

**Exact stdout:**

~~~text
true
true
true
~~~

If you take this source file and convert all line endings between LF and CRLF, the meaning of the generated `String` remains unchanged under text block rules.

## 10. Trailing `\` Escape: Joining Content Without Producing `\n`

Java text blocks support the special **backslash + line terminator** escape. Placing `\` right at the end of a content line **prevents that line from contributing a newline to the value**. This is a content-control mechanism and **does not remove the mandatory newline rule after the opening delimiter**.

Example:

~~~java
String joined = """
    Hello\
    World\
    """;
~~~

The value is equivalent to `"HelloWorld"`: both the newline after `Hello` and the one after `World` are removed during escape processing.

Notes:

- `\` must immediately precede the line terminator to act as this line-continuation escape; adding a space after `\` changes the syntax/meaning.
- Do not place `\` after the **opening `"""`** to "skip" the newline requirement; the opening delimiter **must still have** a valid line terminator.
- Use line continuation only when the data genuinely needs a single line. For SQL, JSON, or whitespace-sensitive content, line continuation can accidentally glue words or tokens together.

### The `\s` Escape to Preserve Trailing Spaces

Text blocks have a rule that strips trailing spaces at the end of lines. If you need to preserve a trailing space per the data contract, you can use `\s` (equivalent to an ASCII space). Unlike the newline after the opening delimiter, `\s` is an **in-content escape**.

### Standalone Example: Two Escapes Still Used Today

Create a file named **`TextBlockEscapeDemo.java`**:

~~~java
public class TextBlockEscapeDemo {
    public static void main(String[] args) {
        String joined = """
                Hello\
                World\
                """;

        String trailingSpace = """
                X\s
                """;

        System.out.println(joined.equals("HelloWorld"));
        System.out.println(trailingSpace.equals("X \n"));
        System.out.println(trailingSpace.endsWith(" \n"));
    }
}
~~~

Run:

~~~bash
javac --release 17 TextBlockEscapeDemo.java
java TextBlockEscapeDemo
~~~

**Exact stdout:**

~~~text
true
true
true
~~~

In `trailingSpace`, `\s` is processed after incidental whitespace stripping, so it preserves a space before `\n`. Do not rely on the editor preserving invisible spaces at the end of source lines.

## 11. How Do Text Blocks Differ from Regular Strings?

| Property | Regular String `"..."` | Text Block `"""` |
| --- | --- | --- |
| Start content right after opening quote | Yes | **No**: must have a line terminator after the opening delimiter. |
| Unescaped multiline source | Literal line terminators cannot appear directly in regular literals | Allows actual content lines. |
| Runtime type | `String` | **`String`**, not a new data type. |
| Double quote `"` in content | Usually escaped as `\"` | Individual double quotes are usually written directly; three consecutive quotes must be escaped to avoid closing the text block. |
| Newlines in value | Usually written as `\n` | Can come from content lines, normalized to `\n`. |
| Indentation | Every space written in the literal is content | Java has an incidental indentation stripping mechanism. |
| Trailing newline | Depends on `\n` added by the author | Depends on closing delimiter placement or line-continuation escape. |
| Suitable cases | Short/single-line strings, few quotes | Static HTML/JSON/SQL or multiline text paragraphs. |

**Important:** text blocks do not automatically protect against SQL injection, HTML injection, or JSON escaping issues. Even though the source representation is cleaner, user-supplied data still needs to be handled using prepared statements, encoders, or appropriate serializers. In this article, examples use static data solely to clarify **syntax and string content**.

## 12. Common Compilation and Content Errors

| Code or Behavior | Result | Fix |
| --- | --- | --- |
| `String s = """hello""";` | **Compilation error**: missing line terminator after opening delimiter. | Put a newline right after `"""` before writing `hello`, or use `"hello"`. |
| `String s = """hello` followed by a newline | **Error**: character `h` appears before the opening delimiter's line terminator. | Move `hello` onto the next line. |
| Placing the closing delimiter on its own line while expecting no trailing `\n` | Value includes a trailing newline | Place the closing delimiter on the same line as the final content character, or use line continuation when appropriate. |
| Seeing the newline after `"""` and assuming the string starts with `\n` | **Wrong content** | Remember that line belongs to the opening delimiter; add a **blank content line** if a leading `\n` is needed. |
| Thinking a text block must contain multiple `\n` characters in its value | **Wrong** | You can store `"Java"` with an opening text block, a newline, and closing right after `Java`. |
| Changing a file between CRLF/LF and expecting `String` to change accordingly | **Wrong** | Text blocks normalize line terminators in content to LF. |
| Aligning in the IDE and guessing the exact spaces in the value | Can be wrong due to incidental indentation | Verify with `equals`, `length`, `replace`, and tests. |
| Mixing tabs and spaces when indenting a text block | Hard to spot differences; value easily becomes wrong | Choose one consistent indentation style and test content. |
| Trying to keep a trailing space by typing only a space | May be stripped as an incidental trailing space | Use `\s` when genuinely needed. |
| Using `\` line continuation when content needs a newline | Segments may stick together | Use continuation only when the contract requires it; verify the compiled value. |
| Keeping `"""` inside content without proper escaping | Can close the text block prematurely | Escape one quote in the triple-quote sequence as recommended for text blocks. |
| Enabling `--enable-preview` to use text blocks on modern JDKs | Unnecessary and can misconfigure the build | Text blocks have been official since Java 15; target a current level such as `--release 17`. |

### Two Invalid Examples to Recognize Immediately

**Error 1 — entire literal on one line:**

~~~java
String x = """abc""";
~~~

**Error 2 — content starts on the opening delimiter line:**

~~~java
String x = """abc
    def
    """;
~~~

Both code blocks are **intentionally non-compilable** and must not be mixed into runnable files. Both share the same root error: **no line terminator immediately after the opening delimiter (following optional whitespace)**.

**Valid, even when the string is just one word:**

~~~java
String x = """
    abc""";
~~~

The value is `"abc"`; opened on the previous line and closed on the content line.

## 13. Checklist When the IDE Reports an Error on the Opening `"""`

1. **Check the target version:** text blocks have been official since Java 15; Java 17/21/25 targets all support them. Run `javac --version` and `javac --help` to check the compiler, and check `--release` / language level settings in your IDE.
2. **Inspect the opening triple quotes:** are there exactly three consecutive `"` characters, not typographic quotes or a missing quote?
3. **Inspect what immediately follows the opening delimiter:** only space/tab/form feed and then a **line terminator** are allowed. Any text, comment, or invalid character on the same line after `"""` makes the opening delimiter invalid.
4. **Inspect the content on the next line:** actual content must begin after the line terminator; do not put the first character immediately after the opening delimiter.
5. **Inspect the closing delimiter:** must be exact `"""`, and decide whether to place it on its own line or at the end of the content line depending on whether a trailing newline is desired.
6. **Compare the resulting value:** check `equals` against an explicit literal with `\n`, or print the string after `replace("\n", "|")` to observe newline positions.
7. **Inspect indentation and escapes:** if the syntax is valid yet the result is wrong, check incidental spaces, tabs/spaces, `\s`, and line-continuation `\`.
8. **Avoid unrelated fixes:** do not install Java 14, do not enable preview flags, and do not tweak source blindly until you understand the opening-delimiter error.

A good content test should verify **the data your application actually needs**, not merely that the code compiles.

## 14. Practice Exercises

### Exercise 1 — Fix an Invalid Opening Line

Erroneous input:

~~~java
String title = """Learning Java""";
~~~

Rewrite it as a valid text block whose exact value is `"Learning Java"` **without `\n`**. Hint: opening delimiter on the previous line, then `Learning Java"""`.

**Reference answer:**

~~~java
String title = """
    Learning Java""";
~~~

### Exercise 2 — How Many `\n` Characters?

Given:

~~~java
String s = """
    red
    green
    blue
    """;
~~~

The value is equivalent to `"red\ngreen\nblue\n"`, containing **3** `\n` characters. Why not 4? **Because the line terminator right after the opening delimiter is not part of the content**.

### Exercise 3 — Remove the Trailing Newline

Modify the block in Exercise 2 to produce exactly `"red\ngreen\nblue"`. Place the closing delimiter on the same line `blue"""`, or use appropriate line continuation. Verify `endsWith("\n")` returns `false`.

### Exercise 4 — Intentional Leading Blank Line

Write a text block whose exact value is `"\nHeader\n"`. Add an **actual blank line** between the opening delimiter line and the `Header` line. Verify `startsWith("\n")` is `true`.

### Exercise 5 — String on Windows

A `.java` file is saved with CRLF line endings. Create a text block containing two lines `A`, `B` with the closing delimiter on its own line. Predict the value: **`"A\nB\n"`**, not `"A\r\nB\r\n"`. Explain the line-terminator normalization step.

### Exercise 6 — Trailing Space

Create a text block whose value ends with `"X \n"` (with **one space** after `X` before the newline). Use `X\s` in the content and verify `equals("X \n")`.

### Exercise 7 — Compile and Compare Outputs

Run each standalone program:

~~~bash
javac --release 17 TextBlockOpeningDemo.java
java TextBlockOpeningDemo

javac --release 17 TextBlockClosingDemo.java
java TextBlockClosingDemo

javac --release 17 LeadingBlankLineDemo.java
java LeadingBlankLineDemo

javac --release 17 TextBlockIndentationDemo.java
java TextBlockIndentationDemo

javac --release 17 TextBlockLineEndingDemo.java
java TextBlockLineEndingDemo

javac --release 17 TextBlockEscapeDemo.java
java TextBlockEscapeDemo
~~~

Each filename must match its corresponding `public class` name. Put only **valid examples** into compilable files; examples marked "Error" are for recognizing mistakes.

**Completion criteria:** you can look at a text block and accurately answer (a) whether the opening delimiter has a line terminator; (b) whether the value has a leading newline; (c) whether it has a trailing newline; (d) whether indentation/escapes alter the content; (e) why source text using CRLF still produces `\n`.

## 15. Official and Current References

1. [Java Language Specification 26 — `3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se26/html/jls-3.html#jls-3.10.6): formal grammar of the opening delimiter, line terminators, content, and whitespace processing.
2. [Oracle — Text Blocks (Java SE 26)](https://docs.oracle.com/en/java/javase/26/language/text-blocks.html): error example when no newline follows the opening delimiter, closing delimiter guidance, indentation, trailing newlines.
3. [Oracle — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): practical explanation of leading/trailing newlines, indentation, line terminator normalization, and `\`/`\s` escapes.
4. [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): text blocks finalized in Java 15.
5. [Oracle — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): comparison of Java 13 preview, Java 14 second preview, and Java 15 final.

**Key takeaway:** Text block syntax **always requires a line terminator after the opening triple double quotes**; content characters begin after that terminator. **This mandatory newline is not a leading `\n` in the string.** Newlines in the value are determined by content lines, intentional blank lines, closing delimiter placement, and escapes. This has been an official Java rule since Java 15 and remains applicable on modern JDKs.
