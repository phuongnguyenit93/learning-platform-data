# Testing Trailing Newlines, Trailing Spaces, and Quotes in Java Text Blocks

## 1. Goal of This Lesson

When using a **text block** (a multiline string delimited by triple double quotes `"""`) to store JSON, HTML, SQL, messages, or test fixtures, two nearly identical-looking snippets can still produce two different `String` values. Differences usually lie in **trailing newline characters**, **trailing spaces**, and **double quotes**.

After this lesson, you will be able to:

- Determine exactly how many `\n` characters appear at the end of a text block, including cases with no trailing newline.
- Preserve trailing spaces using the `\s` escape; understand why literal trailing spaces in source are normally stripped.
- Write strings containing one, two, or three consecutive double quotes without accidentally closing the text block.
- Distinguish data characters from `"""` delimiter quotes, and verify cases where the data itself ends with `"`.
- Write tests performing **exact `String` value comparisons** with readable failure messages that run at the Java 15 language level.

Text blocks became standard in **Java 15** and remain everyday Java syntax today. The examples follow current Java rules and do not rely on removed APIs or preview features.

## 2. Three Transformation Steps That Directly Affect the Result

Per *Java Language Specification, §3.10.6*, Java processes the **source content** of a text block in exact order:

1. Normalize source `CRLF` or `CR` line terminators to **LF** (`\n`).
2. Strip **incidental whitespace**: common indentation, trailing whitespace on source lines, and whitespace on blank lines, matching `String.stripIndent()` rules.
3. Translate escapes last: `\s` becomes a space, `\"` becomes `"`, `\t` becomes a tab, `\n` becomes LF; a backslash placed **immediately before a line terminator** removes that line terminator.

Because escapes are translated only **after** source whitespace is stripped, `\s` is an explicit way to represent meaningful spaces at the end of a line. Likewise, `\"` lets you include double quotes in a string without having three consecutive `"""` in source parsed as the closing delimiter.

Key point: **test the resulting value**, rather than counting spaces and newlines by eye in an editor. Every `String` produced by a text block can be compared directly against an ordinary string literal using `equals`.

## 3. Testing Trailing Newline Characters

### 3.1. Closing Delimiter on Its Own Line: Has a Trailing Newline

```java
String withFinalLf = """
        apple
        """;
```

Equivalent value: `"apple\n"`. The opening `"""` must be followed by a line terminator; the line terminator **right after the opening delimiter** is part of the opening delimiter and does not create a blank line at the start of the string. By contrast, the newline after `apple` is part of the content because the closing delimiter is on the next line.

### 3.2. Closing Delimiter Right After Content: No Trailing Newline

```java
String withoutFinalLf = """
        apple""";
```

Equivalent value: `"apple"`. Here, the closing delimiter's placement decides **whether or not** there is a trailing newline. Never assume that using `"""` means a text block always ends with `\n`.

### 3.3. Blank Line Before the Closing Delimiter: Adds Another Trailing Newline

```java
String withTwoLfs = """
        apple

        """;
```

Equivalent value: `"apple\n\n"`. Blank lines still count toward the number of newlines, even though spaces/tabs on the blank line itself may be stripped.

### 3.4. Line-Continuation Escape: Removes One Specific Line Terminator

```java
String joined = """
        ap\
        ple
        """;
```

Equivalent value: `"apple\n"`. The `\` immediately before the line terminator *joins* `ap` and `ple`. Because the closing delimiter is still on its own line after `ple`, the string **still** ends with a newline. Do not confuse removing a newline **at a join point** with stripping all newlines from a text block.

If you want to keep content across multiple lines of Java code with no trailing newline in the final value, verify the escape and closing delimiter placement for that exact case rather than assuming the compiler will "auto-trim."

### 3.5. Comparing Expectations

| Source pattern | Expected `String` | Number of trailing LFs |
| --- | --- | ---: |
| `apple` and closing delimiter on next line | `"apple\n"` | 1 |
| `apple"""` on the same final line | `"apple"` | 0 |
| `apple`, one blank line, then closing delimiter | `"apple\n\n"` | 2 |
| `ap\` then `ple` then closing delimiter on next line | `"apple\n"` | 1 |

If the value is used to generate files or snapshots, a single trailing newline can change the entire comparison; when writing to a file, also account for the **character encoding** chosen by the write call. `System.out.println(value)` adds its own line terminator for display, so inspecting console output cannot tell you whether that newline belongs to `value`.

## 4. Testing Trailing Spaces

In a text block, literal spaces/tabs typed at the end of a source line are normally removed during incidental-whitespace stripping. This prevents editors trimming trailing spaces from silently changing ordinary strings. However, test fixtures, fixed-width lines, message signatures, or verbatim content may **need to preserve** trailing spaces.

Use `\s` (each `\s` corresponds to **one space U+0020**):

```java
String padded = """
        X\s\s
        """;
```

The exact value is `"X  \n"`: `X` followed by **two spaces**, then LF. Because escapes are translated in the final step, those two spaces are not removed by source whitespace stripping.

**Distinguish three cases:**

| In the text block | Result | Meaning |
| --- | --- | --- |
| Literal space typed at the end of a source line | Normally stripped | Incidental trailing whitespace |
| `\s` at the end of a line | Space preserved | Intentionally puts U+0020 into data |
| `\t` at the end of a line | Tab preserved | Intentionally puts U+0009 into data |

When you must keep an exact space after a quote, comma, or field end, using an escape makes the data requirement clear to reviewers. Do not call `String.strip()` or `stripTrailing()` on the resulting string if those trailing characters are real data: those methods strip whitespace from the **actual value**.

To verify the value, write a condition with spaces in the expected literal:

```java
if (!padded.equals("X  \n")) {
    throw new AssertionError("Two trailing spaces changed");
}
```

The check above is a snippet added after creating `padded`, not a complete standalone Java program. In your editor, enable visible whitespace or use the hidden-character display helper in the complete runnable program below.

### Note on `\u0020`

Do not use the Unicode escape `\u0020` in source code as a substitute for `\s` to preserve trailing spaces: Java processes Unicode escapes very early before compiling text block content. For this purpose, `\s` is appropriate and clearer. The octal escape `\040` also represents a space under the JLS, though `\s` communicates intent more directly in modern Java.

## 5. Testing Double Quotes

### 5.1. One or Two `"` Characters Inside Content

You do not need to escape single double quotes or pairs when they do not form three in a row:

```java
String message = """
        She said "ok".
        """;

String twoAtOnce = """
        ""quote""
        """;
```

The values are, respectively:

- `"She said \"ok\".\n"`.
- `"\"\"quote\"\"\n"`.

In the two **expected** expressions written above, `\"` is *ordinary Java string literal* syntax representing a double-quote character. Inside **text block** content, isolated `"` characters do not need escaping.

### 5.2. Three Consecutive `"""` Are a Special Case

In text block source code, three consecutive double quotes can be recognized as the **closing delimiter**. To store three literal double quotes in the string, escape at least one quote in that sequence:

```java
String threeQuotes = """
        \"""
        """;
```

Exact value: `"\"\"\"\n"` (three double quotes followed by an LF).

Explanation of the character sequence on the content line: `\"` represents the first `"`, and the next two `""` are ordinary content. Thus the parser never sees a closing `"""` delimiter at that position.

When embedding **Java code that contains another text block**, apply the same rule: escape at least one quote in every run of three consecutive quotes meant to appear as **data**. There is no need to escape every double quote in a multiline document.

### 5.3. Quote as the Final Data Character with No Newline

An easily confused scenario: you want the result `answer"` while placing the closing delimiter **right after the final `"` character**. Escape the data quote:

```java
String quoteAtEnd = """
        answer\"""";
```

The value is `"answer\""`, length **7** characters: the 6 letters in `answer` plus one double quote; **no** trailing `\n`.

If you place consecutive quotes without proper escaping, the parser may treat the first three quotes as the closing delimiter and hit an extra stray quote, causing a compile error. That is a **source syntax error**; it differs from an `equals` test catching a wrong value **after compilation succeeds**.

## 6. Runnable Test Program on Java 15

Save the following code **verbatim** into `TextBlockBoundaryTest.java`. The program uses only standard APIs and needs no external test libraries. All expected strings explicitly specify newlines, spaces, and quotes. If any test fails to match, it throws `AssertionError` printing both values with hidden characters rendered as visible symbols.

```java
public final class TextBlockBoundaryTest {
    private static int checks;

    public static void main(String[] args) {
        String finalLf = """
                hello
                """;
        String noFinalLf = """
                hello""";
        String doubleFinalLf = """
                hello

                """;
        String continued = """
                he\
                llo
                """;
        String twoSpaces = """
                X\s\s
                """;
        String ordinaryQuotes = """
                She said "ok".
                """;
        String doubleQuotes = """
                ""quote""
                """;
        String tripleQuotes = """
                \"""
                """;
        String quoteAtEnd = """
                answer\"""";

        check("final-lf", finalLf, "hello\n");
        check("no-final-lf", noFinalLf, "hello");
        check("two-final-lf", doubleFinalLf, "hello\n\n");
        check("continued", continued, "hello\n");
        check("trailing-spaces", twoSpaces, "X  \n");
        check("ordinary-quotes", ordinaryQuotes, "She said \"ok\".\n");
        check("double-quotes", doubleQuotes, "\"\"quote\"\"\n");
        check("triple-quotes", tripleQuotes, "\"\"\"\n");
        check("quote-at-end", quoteAtEnd, "answer\"");
        System.out.println("ALL " + checks + " CHECKS PASSED");
    }

    private static void check(String name, String actual, String expected) {
        if (!expected.equals(actual)) {
            throw new AssertionError(name + " expected " + show(expected)
                    + " but got " + show(actual));
        }
        checks++;
        System.out.println("PASS " + name);
    }

    private static String show(String value) {
        return "[" + value.replace("\\", "\\\\")
                          .replace(" ", "<SP>")
                          .replace("\r", "\\r")
                          .replace("\n", "\\n")
                          .replace("\t", "\\t") + "]";
    }
}
```

Compile with a JDK supporting target Java 15 and run the program:

```bash
javac --release 15 TextBlockBoundaryTest.java
java TextBlockBoundaryTest
```

**Exact stdout:**

```text
PASS final-lf
PASS no-final-lf
PASS two-final-lf
PASS continued
PASS trailing-spaces
PASS ordinary-quotes
PASS double-quotes
PASS triple-quotes
PASS quote-at-end
ALL 9 CHECKS PASSED
```

The program was compiled with `javac --release 15` and run to verify all nine test cases. If using a different JDK, first check `javac --help` to see which `--release` targets that compiler supports. Java 15 is the milestone where text blocks became standard; this feature can be used in modern Java without enabling preview flags.

### Why Is the `check` Method Useful?

- `expected.equals(actual)` verifies the **entire** payload, including invisible whitespace, instead of checking `contains` or relying on `println`.
- `show` renders spaces as `<SP>`, newlines as `\n`, tabs as `\t`, CR as `\r`, and backslashes as `\\`. These markers are only for failure messages and do not alter the value under test.
- Throwing `AssertionError` directly ensures the program fails when a check is wrong, even when run without the `-ea` flag. If you substitute Java's `assert` keyword, note that `assert` statements are typically disabled unless assertions are explicitly enabled at runtime.
- The file must be named `TextBlockBoundaryTest.java` because it declares `public final class TextBlockBoundaryTest`.

## 7. Testing Accurately When Integrating into a Project

If your project already uses a test framework, reuse the idea of **full-string comparison** rather than tying it to a specific framework name or dependency version:

```java
// Example inside an already configured test method:
String actual = """
        name: "Lan"\s
        """;
String expected = "name: \"Lan\" \n";
if (!actual.equals(expected)) {
    throw new AssertionError("Text block changed whitespace or quotes");
}
```

This snippet illustrates the body of a test method; it is not a standalone Java program because it must live inside an appropriate class and method. With JUnit 5, you can replace the conditional with `assertEquals(expected, actual)` if the project already includes the test library; the syntax and expected data stay the same.

**Practical verification order:**

1. Define the contract to preserve: **whether** there is a trailing newline, **how many** trailing spaces, and **how many** `"` quotes.
2. Write `expected` as an ordinary string literal with explicit escapes (e.g., `"x  \n"`, `"\"\"\"\n"`).
3. Write a readable text block with closing delimiter and `\s`/`\"` matching the data contract.
4. Compare with `equals` or a **full-string** assertion. When a check fails, print the string replacing invisible characters with markers to pinpoint the mismatch.
5. For format-sensitive data, run tests on the actual target JDK and check output after serialization or file writing if a subsequent step transforms it.

A test checking only `actual.trim().equals(expected.trim())` can give a **false positive**: `trim()` itself erases the newline or space differences the test was supposed to catch. Likewise, `strip()` and `stripTrailing()` can mask boundary bugs.

## 8. Common Misconceptions

| Misconception | Fact and how to test |
| --- | --- |
| "Text blocks always automatically have a trailing newline." | No. Compare `"x\n"` and `"x"` when changing the closing delimiter position. |
| "Looking at `println` tells you if a string has a trailing newline." | No. `println` adds a line terminator; use `equals` or inspect `length()` and `charAt()`. |
| "Literal spaces typed at the end of a text block line are always kept." | No. Use `\s` and confirm with `equals("x  \n")`. |
| "Every `"` in a text block must be written `\"`." | No. Standalone double quotes are normally written directly. |
| "Three `"""` in content can also be written directly." | Easily becomes the closing delimiter; escape at least one quote when storing them as data. |
| "Text blocks preserve the source file's CRLF line endings." | No. Source line terminators are normalized to LF before escape translation. |
| "The `\r` escape will also turn into LF." | No. Escapes are decoded last, so CR characters can be produced in the value. |
| "A leftover leading space must be a compiler bug." | No. Indentation deeper than the common incidental indentation can be intentional data. |
| "Checking equality after `trim()` is good enough." | Not enough for testing verbatim values; it strips boundary spaces and newlines. |

### Cases Requiring Further Investigation

- **Snapshot files differ even though content looks identical:** check trailing LF count and whether the environment converted LF to CRLF when writing the file.
- **Fixed-width records are missing columns:** check `\s` at the end of lines that require exact length, and avoid `stripTrailing()` before writing.
- **JSON with quotes inside values:** separate Java text block rules from **JSON** escape rules. A text block produces a character string; if JSON needs escape sequences, write them so JSON receives valid data after Java processes escapes.
- **Embedding Java code with `"""` delimiters:** escape one quote in the triple so the outer Java source does not close early; test that the resulting string has the exact three quotes.
- **Editor auto-formatting:** check whether the editor shifted the closing delimiter, relative indentation, or stripped source spaces. Use `equals` checks to catch changes that affect the string value.

## 9. Self-Check Exercises

**Exercise 1.** Compare two snippets:

```java
String a = """
        id
        """;
String b = """
        id""";
```

What does `a.equals(b)` return? **`false`**, because `a` is `"id\n"` and `b` is `"id"`. This is a real data difference, not just formatting.

**Exercise 2.** You need the data `"A \n"` (the letter `A`, one space, one LF). How do you write it so the trailing space is preserved? **Answer:**

```java
String a = """
        A\s
        """;
```

**Exercise 3.** You need a string containing exactly `"""` **with no trailing newline**. Can you escape one quote and place the closing delimiter on the same line? **Yes**, though you must test the exact value and count quotes in the source very carefully. An easier-to-review alternative when same-line closing isn't required is placing the delimiter on its own line and suppressing the newline intentionally with an appropriate source layout.

**Exercise 4.** Once `String value` is created, is `value.stripTrailing().equals(expected.stripTrailing())` suitable for catching trailing-space bugs? **No**, because it strips away the exact data being tested.

**Exercise 5.** In the result `"She said \"ok\".\n"`, how many double quotes are **data characters**? **Two**: one before `ok` and one after `ok`. They are not opening/closing delimiters.

**Pass criteria:** for each text block, be able to write the equivalent ordinary string literal, verify `equals` against the real data, and clearly identify trailing LFs, trailing spaces, and whether double quotes are data or delimiters.

## 10. Official Documentation for Reference When Needed

- [Java Language Specification, Java SE 15, §3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se15/html/jls-3.html#jls-3.10.6): rules for opening/closing delimiters, produced strings, and the three transformation steps; includes double-quote escaping examples.
- [Java Language Specification, Java SE 15, §3.10.7 — Escape Sequences](https://docs.oracle.com/javase/specs/jls/se15/html/jls-3.html#jls-3.10.7): exact meaning of `\s`, `\"`, `\\`, `\n`, and line-continuation escapes.
- [Oracle Java Text Blocks Guide](https://docs.oracle.com/en/java/javase/25/language/text-blocks.html): visual examples of final newlines, incidental whitespace, trailing spaces, and triple double quotes.
- [Java SE 15 `String` Javadoc](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html): reference for `equals`, `stripIndent`, `strip`, and related APIs when targeting Java 15 compatibility.
