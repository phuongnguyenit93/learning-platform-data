# Distinguishing Incidental Indentation from Essential Indentation in Java Text Blocks

## Objectives

A Java text block is a way to write multiline strings directly in source code. However, the number of spaces you **see** in a `.java` file is not necessarily equal to the number of spaces present in the `String` at runtime. Learners need to distinguish:

- **Incidental indentation** (*presentation indentation*): leading white space used solely to align the text block with code style; Java automatically strips the common margin.
- **Essential indentation** (*meaningful indentation*): indentation deeper than the common margin, which is preserved in the string value. It may represent YAML structure, Python code blocks, or column-aligned text.

This lesson clarifies how the common margin is determined, the role of the closing `"""` delimiter, trailing newlines, trailing white space, tabs versus spaces, and escape sequences. You will also run a program to verify every character accurately rather than relying on visual appearance.

**Currency:** Text blocks became a standard feature in **Java 15** and continue to be supported in modern Java. Standalone code uses **JDK 17 or later**, requires no `--enable-preview`, and does not use the legacy Java 14 preview workflow for text blocks.

## 1. A Text Block Produces an Ordinary String

Java example **inside a method**:

```java
String message = """
    Hello
        Java
    """;
```

In terms of value, it is equivalent to:

```java
String message = "Hello\n    Java\n";
```

These are two **mutually exclusive** declarations—do not place both in the same scope. In the runtime string:

- The first line contains `Hello`, with **no** four leading spaces.
- The second line contains **four spaces**, then `Java`.
- The second line ends with `\n`, because the closing `"""` delimiter is on **its own line** after the last content line.

The opening three double quotes must be followed by a line terminator before text block content begins; you cannot write `"""hello"""` as a valid text block. The line break immediately after the opening delimiter does not automatically become a leading blank line in the `String`.

A text block is still a `java.lang.String`, not an object that understands HTML/YAML/Python semantics. Java does not execute embedded code, does not interpolate variables, and does not infer meaningful indentation from the target format.

## 2. What Is Incidental Indentation?

Consider the following Java snippet:

```java
String html = """
        <div>
            <span>Hello</span>
        </div>
        """;
```

In this exact code fence, the `<div>` line has eight preceding spaces, the `<span>` line has twelve spaces, and both `</div>` and the closing `"""` have eight spaces. The compiler strips the eight spaces of **common incidental margin**, producing the string:

```text
<div>
    <span>Hello</span>
</div>
```

The `·` symbol below is **used solely to visualize a single space** in the diagram; it is not a character to type into Java source:

```text
SOURCE CODE:
········<div>
············<span>Hello</span>
········</div>
········"""   (closing delimiter)

PROCESSED STRING:
<div>
····<span>Hello</span>
</div>
```

The eight spaces used to align the text with the Java statement's indentation are merely incidental. The four **relative** spaces before `<span>` are essential: they are kept because the child line is indented deeper than the parent line.

If both the content lines and the delimiter are shifted right by the same number of spaces, the string value generally stays the same. If only the content or only the delimiter is moved, the value can change even though the text characters themselves do not change.

## 3. The Closing Delimiter Determines What Counts as the Common Margin

### Case A — Closing delimiter aligned with the outermost line

```java
String a = """
        root
            child
        """;
```

The value of `a` is `"root\n    child\n"`.

### Case B — Content lines shifted right while the closing delimiter stays put

```java
String b = """
            root
                child
        """;
```

The value of `b` is `"    root\n        child\n"`.

In Case B, the closing delimiter is **less indented** than the content lines, so the common margin is smaller. The four spaces before `root` are no longer removed; they become essential white space. Likewise, `child` retains eight leading spaces.

### Case C — Closing delimiter immediately after the last content

```java
String c = """
        root
            child""";
```

The value of `c` is `"root\n    child"`, **with no trailing `\n`**. Because the closing delimiter does not occupy its own line, there is no closing-delimiter line margin to participate in the common indentation; the content lines decide.

**Practical takeaway:** Do not treat the closing `"""` as mere decoration. Auto-formatting or copying code can alter the `String` value if it changes the margin relationship, even when the words on the lines remain unchanged.

## 4. In What Order Does the Compiler Process a Text Block?

According to the Java specification, the steps to understand are:

1. **Normalize line terminators** of the content: line breaks in Java source are normalized to `\n` in the text block.
2. **Strip incidental white space**: determine the common margin from non-blank lines; if the closing delimiter is on its own line, the closing delimiter's margin also participates. The common margin is removed from eligible lines and trailing white space at line ends is stripped.
3. **Interpret escape sequences last**: escapes such as `\s`, `\040`, `\t`, `\n`, or backslash + line terminator are processed after the white-space stripping step.

Consequences:

- A content line indented deeper than the common margin keeps its **excess depth**.
- A blank or white-space-only line follows specific rules and should not be used to guess the common margin from visual column counts.
- Trailing white space at line ends is usually removed; if it is mandatory data that must be kept, an explicit representation such as `\s` is needed.
- Unicode escapes such as `\u0020` are processed earlier than the text block processing stage, so they are **not** a reliable option for preserving trailing spaces.

Java does not ask whether an indentation level matters to YAML. It simply runs the string algorithm. What matters is that you **calculate the result according to the rules and then test the runtime value**.

## 5. Java 17+ Program Verifying the Entire String

Create **`TextBlockIndentDemo.java`**. In the code below, `visible` converts spaces into `·` and newlines into the two characters `\` + `n` so you can see where the string contains white space. The `expect` method uses `String.equals` to check **every character**.

```java
public final class TextBlockIndentDemo {
    private TextBlockIndentDemo() {
    }

    private static String visible(String value) {
        return value.replace(" ", "·").replace("\n", "\\n");
    }

    private static void expect(String label, String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    label + " expected=[" + visible(expected)
                    + "] actual=[" + visible(actual) + "]");
        }
    }

    public static void main(String[] args) {
        String presentation = """
                root
                    child
                """;

        String essential = """
                    root
                        child
                """;

        String noFinalNewline = """
                root
                    child""";

        String trailing = """
                A\s
                B\s
                """;

        String joined = """
                Good \
                morning
                """;

        expect("presentation", "root\n    child\n", presentation);
        expect("essential", "    root\n        child\n", essential);
        expect("noFinalNewline", "root\n    child", noFinalNewline);
        expect("trailing", "A \nB \n", trailing);
        expect("joined", "Good morning\n", joined);

        System.out.println("presentation=[" + visible(presentation) + "]");
        System.out.println("essential=[" + visible(essential) + "]");
        System.out.println("no-final-newline=["
                + visible(noFinalNewline) + "]");
        System.out.println("trailing=[" + visible(trailing) + "]");
        System.out.println("joined=[" + visible(joined) + "]");
    }
}
```

Compile and run with JDK 17+ in the directory containing the file:

```bash
javac --release 17 TextBlockIndentDemo.java
java TextBlockIndentDemo
```

**Exact expected stdout**, where `·` represents one space:

```text
presentation=[root\n····child\n]
essential=[····root\n········child\n]
no-final-newline=[root\n····child]
trailing=[A·\nB·\n]
joined=[Good·morning\n]
```

Explanation:

- `presentation` strips the common margin, keeps four spaces before `child`, and keeps the trailing `\n`.
- `essential` has content shifted four spaces to the right relative to the delimiter: the result leaves four spaces before `root` and eight before `child`.
- `noFinalNewline` closes `"""` on the `child` line itself, so there is no trailing `\n`.
- `trailing` uses `\s`: each line has one space **after** `A` or `B`, right before `\n`.
- `joined` has a backslash at the end of the first source line. The first and second lines are joined into `"Good morning"`; the space between the two words is preserved and the trailing `\n` still exists.

When the closing delimiter position changes or a single space is added/removed, `expect` detects the change even when the human eye might miss it. This is a **complete standalone** example with `main`; other short snippets in the lesson are illustrative only.

## 6. When Relative Indentation Actually Matters

### YAML

Java example inside a method:

```java
String yaml = """
        server:
          host: localhost
          ports:
            - 8080
            - 8081
        """;
```

Compile-time string value:

```yaml
server:
  host: localhost
  ports:
    - 8080
    - 8081
```

The `host` and `ports` fields sit under `server` with **two spaces**, and the list items sit under `ports` with **four spaces**. If the content is accidentally flattened, the YAML structure can change even though the Java code still compiles.

### Python

```java
String python = """
        if ready:
            print("run")
        print("done")
        """;
```

The string is equivalent to `"if ready:\n    print(\"run\")\nprint(\"done\")\n"`. The spacing before `print("run")` denotes a Python block. The Java compiler does not validate Python; it only constructs the string.

For HTML, SQL, XML, or preformatted data, white space may or may not have an effect depending on position and parser. Do not assume every embedded format ignores white space. Combine **String value testing** and **parser/behavior testing** of the target format when needed.

## 7. Distinguishing Leading White Space from Trailing White Space

### Leading indentation

Leading indentation is the white space before content characters. The compiler strips the common level and preserves the difference. This is the core distinction between `incidental` and `essential` indentation.

### Trailing white space

Trailing white space is spaces/tabs appearing **after the last visible character**, before the newline. Standard text blocks strip them. Relying on spaces typed directly at the end of a line is error-prone when editors or code formatters clean up files automatically.

**How to keep a trailing space:**

```java
String text = """
        A\s
        B\s
        """;
```

The exact value is `"A \nB \n"`. The `\s` escape represents a single space character, translated **after** incidental white space processing. If multiple spaces are needed, use the intentional number of escapes or another explicit way of building the string.

`\040` (octal escape for space) can also be used to produce a space after margin stripping. Conversely, `\u0020` is unsafe for this purpose because Unicode escapes are substituted early when Java reads source code.

If you want to include **a literal backslash + letter s** in the string data instead of a space, escape the backslash in Java source (e.g., `\\s`); do not confuse Java language escapes with characters you want to pass to the target format.

## 8. The Final Line and Backslash Line Continuation

### Closing delimiter on its own line

```java
String withFinalNewline = """
        first
        second
        """;
```

This equals `"first\nsecond\n"`.

### Closing delimiter at the end of the content line

```java
String withoutFinalNewline = """
        first
        second""";
```

This equals `"first\nsecond"`.

### Joining two lines with a backslash at the end of a source line

```java
String joined = """
        Hello, \
        world!
        """;
```

This equals `"Hello, world!\n"`: there is no `\n` at the join point, but there is a trailing `\n` because the closing delimiter is on its own line. The space between `Hello,` and the backslash is preserved.

You can also omit the trailing newline while keeping the closing delimiter on its own line:

```java
String noEnd = """
        first
        second\
        """;
```

This equals `"first\nsecond"`. These escapes are **standard features**, requiring no preview flags.

Changes that look purely presentational, such as moving `"""` to a new line, can alter the runtime `String`. That matters for snapshot tests, file contents, protocols, and data requiring exact comparison.

## 9. Tabs and Spaces: Character Counts Differ from Visual Columns

Java counts **the number of white space characters** in its margin algorithm rather than treating a tab as four or eight columns based on editor settings. A line with one tab and a line with four spaces may **look** aligned while not having the same number of white space characters for compiler processing.

Therefore, do not mix tabs and spaces when writing indentation-sensitive text blocks such as YAML or Python. Pick one consistent convention—commonly spaces—and verify the compiled string.

You can enable `javac` warnings:

```bash
javac --release 17 -Xlint:text-blocks TextBlockIndentDemo.java
```

Depending on the source content, the compiler may warn about *inconsistent white space indentation* or *trailing white space will be removed*. Warnings help catch potential bugs, but they do not replace String tests and parser tests.

## 10. stripIndent(), indent(), and strip() Are Not the Same

| API | What is it for? | Notes |
| --- | --- | --- |
| `String.stripIndent()` | Strips common indentation from **a String at runtime** | Text blocks already have indentation processed at compile time; do not call it unconditionally again |
| `String.indent(int n)` | Explicitly increases/decreases indentation per line | Has line-terminator rules; not guaranteed to preserve every character in special cases |
| `String.strip()` | Removes white space at **both ends of the entire String** | Does not strip common line margins across lines and can remove trailing `\n` |

Example placed in a method:

```java
String input = "    A\n      B\n";
String normalized = input.stripIndent();
String indented = normalized.indent(2);
```

In this case, `normalized` is `"A\n  B\n"` and `indented` is `"  A\n    B\n"`. Verify cases with blank lines, `\r\n`, or trailing white space before applying them to real data processing.

Also distinguish `String.translateEscapes()`: this method interprets certain Java escapes **at runtime**, is not responsible for determining incidental indentation, and is not a parser for arbitrary escape systems like JSON.

## 11. Common Mistakes

**1. Thinking all spaces before content are kept.** With closing `"""` aligned with the outermost line, the common alignment margin is removed. To keep a fixed leading indent, place the content to the right of the closing delimiter or construct the margin explicitly.

**2. Shifting the closing delimiter during formatting.** In the following two strings, only the source margin position changes, yet the results differ:

```java
String a = """
        x
          y
        """;
String b = """
            x
              y
        """;
```

`a` is `"x\n  y\n"`; `b` is `"    x\n      y\n"`.

**3. Forgetting the trailing newline.** The following two text blocks are not equal:

```java
String a = """
        x
        """;
String b = """
        x""";
```

`a` equals `"x\n"`; `b` equals `"x"`.

**4. Typing trailing spaces directly and expecting the compiler to keep them.** Use `\s` or an explicit alternative to keep meaningful trailing spaces.

**5. Mixing tabs and spaces.** Visual display width in an editor is not the count the compiler applies. Use a consistent convention.

**6. Using `strip()` instead of `stripIndent()`.** The two methods operate on different scopes: the whole string versus per-line margins. Misusing them can drop a trailing newline or miss margins on inner lines.

**7. Thinking text blocks automatically interpolate variables.** Text block content is plain text; it does not automatically replace placeholders with Java variables. Use `String.formatted(...)`, `String.format(...)`, or dedicated data builders if you want to insert values.

**8. Writing a single-line text block immediately after the opening delimiter.** This code is **intentionally invalid**:

```java
String bad = """hello"""; // ERROR: a line terminator is required after """
```

If it is just a short single-line string, use `"hello"` instead of a text block.

## 12. Checklist for Accurate White-Space Verification

1. Determine the expected `String` result: how many leading spaces/tabs each line has, whether there are trailing spaces, and whether there is a trailing `\n`.
2. Check the indentation of **non-blank content lines** and of the closing `"""` if it is on its own line.
3. Identify the common margin that will be removed and the relative excess to preserve.
4. Use `\s` for trailing spaces that must be preserved; avoid invisible white space characters that are not guaranteed to survive formatting.
5. When in doubt, enable `-Xlint:text-blocks`; do not rely on lint to replace tests.
6. Compare `expected.equals(actual)` against the exact value, **without calling `trim()` or `strip()` before comparing**, as doing so can hide bugs.
7. When results differ, visualize spaces with `·`, tabs with a clear symbol, and newlines with `\\n`.
8. For embedded text with semantics such as YAML/Python, add parser tests or target-format behavior tests.

## 13. Practice Exercise

Write a method `static String yamlConfig()` that produces the string:

```yaml
app:
  name: demo
  features:
    - search
    - export
```

Requirements:

- Preserve exactly two spaces before `name` and `features`, and four spaces before the two `-` items.
- Preserve exactly one trailing `\n` character at the end of the string.
- Align the text block with the method in Java source, **without changing** the relative YAML indentation.
- Write the check:

```java
yamlConfig().equals(
        "app:\n  name: demo\n  features:\n    - search\n    - export\n");
```

Then try shifting the closing delimiter four spaces to the left without changing the content; predict which extra spaces will be kept. Add a version with `\s` at the end of a line and compare it with the version without the escape; test both a closing delimiter on its own line and one on the same line as the content.

**Success criteria:** Be able to explain what is **incidental presentation margin in Java code**, what is **meaningful data** in the string, and verify differences that the human eye cannot easily see.

## Official Documentation

- [Oracle Java SE 26 — Text Blocks](https://docs.oracle.com/en/java/javase/26/language/text-blocks.html): current guide on incidental/essential white space, closing delimiters, and escapes.
- [Oracle Java SE 17 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): examples of margins, trailing newlines, tabs, and String methods.
- [Java Language Specification, §3.10.6 — Text Blocks](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-3.html#jls-3.10.6): language specification.
- [OpenJDK JEP 378 — Text Blocks](https://openjdk.org/jeps/378): standard feature since Java 15.

**Key takeaway:** The compiler removes **the common incidental indentation**, not every leading white space character. **Meaningful relative indentation** is preserved in the String; the closing delimiter, trailing spaces, and escapes can alter the data. Verify runtime strings with exact tests.