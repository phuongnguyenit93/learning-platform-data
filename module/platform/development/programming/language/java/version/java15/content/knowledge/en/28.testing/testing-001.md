# Testing Text Blocks in Java: Indentation, Tabs, Quotes, and the Final Line

**Scope:** Java 15 and later, where text blocks (`"""`) became a standard feature under JEP 378. Text blocks continue to be supported in modern Java releases. This lesson focuses on determining the **actual `String` value** and writing tests that accurately catch bugs related to misaligned indentation, tabs, quotes, trailing spaces, and final newline characters.

A text block is not a new string type: the result is a `java.lang.String`. Therefore, the most reliable comparison for fixed content is typically `assertEquals(expected, actual)` (JUnit) or `expected.equals(actual)` (plain Java), with **expected written explicitly**.

## 1. How Java Turns a Text Block into a String

A text block begins with three double-quote characters `"""`, optionally followed by whitespace and a **mandatory line terminator** before the first character of content. Valid example:

```java
String value = """
    first
    second
    """;
```

The actual value here is `"first\nsecond\n"`. The line terminator immediately following the **opening** `"""` does not create a leading empty line in the string. However, when the **closing** `"""` stands on its own line after `second`, the `second` line has a trailing `\n` character at the end of the string.

Java processes text blocks in the following order:

1. **Line terminator normalization:** source file line endings CRLF and CR inside the text block are normalized to LF (`\n`) in the resulting string.
2. **Incidental whitespace removal:** common leading indentation (incidental indentation) and trailing whitespace on each line are stripped according to text block rules.
3. **Escape sequence interpretation:** for example, `\t` becomes an actual tab, `\s` becomes a single space, and `\` immediately before a line terminator joins lines without an LF character.

This order determines why `\s` can preserve a trailing space and `\t` produces an intentional tab, whereas invisible spaces typed directly at the end of a line may disappear.

### Invalid Right from the Opening Syntax

```java
// INVALID: missing line terminator immediately after the opening delimiter.
// String bad = """hello""";

// Valid:
String good = """
    hello"""; // value is "hello", no trailing LF
```

This is a standard Java feature since version 15; `--enable-preview` is not required on JDKs supporting Java 15 and later.

## 2. Testing Indentation: Which Spaces Are Kept?

With common formatting, the compiler removes the common leading whitespace determined by the line with the smallest indentation and the position of the closing `"""` delimiter; whitespace **beyond that common prefix** becomes part of the string.

```java
String result = """
        alpha
          beta
        """;
```

Expected value:

```text
alpha
  beta
```

The exact Java representation is `"alpha\n  beta\n"`. The two spaces before `beta` are **intentional** data; the eight leading spaces on each line and on the closing delimiter are source-code formatting.

### Moving the Closing Delimiter Can Change the Data

```java
String retained = """
            left
              right
        """;
```

Exact result: `"    left\n      right\n"`. Because the closing delimiter sits 4 spaces to the left of the content lines, four leading spaces of the content **are retained**.

Do not assume that text blocks automatically "strip all leading spaces." If you are testing SQL, JSON, HTML, or structured text, shifting the position of the closing `"""` can change the actual string. Test using exact strings whenever exact whitespace is part of the data contract.

### Indentation Tabs Are Not Equivalent to Multiple Spaces

The compiler treats a tab in indentation as **one whitespace character**, not according to the 4- or 8-space display width of an IDE. Mixing literal tabs and literal spaces in source indentation easily produces strings that look aligned in an editor but differ at runtime.

Recommended conventions:

- Keep text block indentation consistent: spaces only or tabs only, avoiding mixing.
- When the **string value needs an actual tab**, use the `\t` escape at the data position instead of relying on invisible literal tab characters in source code.
- For payloads requiring a specific number of spaces, express `expected` using a traditional string literal with explicit spaces or check character codes.

## 3. Testing Tabs: An Actual Tab Differs from Four Spaces

```java
String row = """
    id\tvalue
    """;
```

Actual value: `"id\tvalue\n"`, where `\t` is **a single U+0009 character**. It does not turn into four spaces, even though an IDE or terminal may render it as a wide gap. Also distinguish:

| Content to verify | Expected representation in Java | Meaning |
| --- | --- | --- |
| One tab | `"a\tb"` | U+0009 between `a` and `b` |
| Four spaces | `"a    b"` | Four U+0020 characters |
| Two characters: backslash then `t` | `"a\\tb"` | Data is `\` and `t`, no tab |
| Tab with trailing LF | `"a\tb\n"` | Tab in the middle, LF at the end of the string |

Neither `System.out.print` nor terminal screenshots are **sufficient** to prove two strings are equal. Use `equals`/`assertEquals` or compare character codes: `row.charAt(2) == '\t'` in the `"id\tvalue\n"` example (index 2 is the tab).

If a text block contains a literal tab typed directly into the source file, the tab may be valid data, but in tests you should deliberately use `\t` so reviewers can see the intent and editors will not reformat the whitespace.

## 4. Testing Quotes: One, Two, and Three Double Quotes

Inside a text block's content, single or paired double quotes are usually written directly:

```java
String quote = """
    She said "yes".
    """;
```

Expected value: `"She said \"yes\".\n"`. A `"` inside a text block does not require escaping, whereas `\"` in the **regular string literal** of `expected` is Java syntax representing the exact same quote character.

When the content requires **three consecutive double quotes**, they could be misinterpreted as the closing delimiter of the text block. Escape the first double quote in the trio:

```java
String tripleQuotes = """
    Here: \"""
    """;
```

Value of the example above: `"Here: \"\"\"\n"`. The backslash in `\"""` is only part of the **source syntax** and is not present in the resulting string.

Important notes:

- If you want to verify an actual double quote, compare against the `"` character; do not add a backslash to `expected` at **runtime** just because it appears in the source code.
- Single quotes `'` do not require escaping inside text blocks.
- If the string contains Java, JSON, or shell code, distinguish the escape rules of **Java text blocks** from the escape rules of the embedded format; a literal backslash that needs to survive into the result typically must be written `\\` in Java source.
- Do not normalize or strip quotes before asserting; doing so will cause the test to miss payload bugs.

## 5. The Final Line: Is There a `\n` or Not?

This is the most common mistake when comparing a text block against an expected string or snapshot.

### 5.1. Closing Delimiter on Its Own Line: Usually Has a Final Newline

```java
String withFinalNewline = """
    one
    two
    """;
```

Exact expected value: `"one\ntwo\n"`.

### 5.2. Closing Delimiter Immediately After the Last Character: No Final Newline

```java
String withoutFinalNewline = """
    one
    two""";
```

Exact expected value: `"one\ntwo"`.

Both values look nearly identical when printed to the console, yet `withFinalNewline.equals(withoutFinalNewline)` returns `false`. `withFinalNewline.endsWith("\n")` is `true`, while `withoutFinalNewline.endsWith("\n")` is `false`.

### 5.3. Line Continuation with a Backslash at the End of a Source Line

```java
String joined = """
    join\
    ed\
    """;
```

Exact expected value: `"joined"`. A **backslash escape immediately before a line terminator** removes that line terminator from the string; it differs from `\\` (which produces a literal backslash) and from `\n` (which produces an actual LF). Avoid placing spaces or other characters after a `\` used for line continuation.

### 5.4. An Empty Text Block Has Length 0

```java
String empty = """
    """;
```

Expected: `""`; not `"\n"`. This illustrates that the mandatory newline after the opening delimiter does not create an empty line by itself if there is no content.

### 5.5. Normalized Line Endings Are LF

If the source file is saved with Windows CRLF line endings, a normal text block value still has LF (`\n`), **not** CRLF (`\r\n`). Do not build `expected` using `System.lineSeparator()` if the data contract is a raw text block. Only convert LF to the OS line ending when the output genuinely requires it.

`System.out.println(value)` also appends its own line terminator to the output stream, so counting lines on screen is not a good way to inspect the final character of `value`. Check `endsWith("\n")`, `length()`, or compare the full string.

## 6. Trailing Whitespace on Lines and `\s`

Spaces typed directly at the **end of a line** in a text block are normally stripped by Java during incidental whitespace processing. If the application needs an actual trailing space on a line, use the `\s` escape (available since Java 15) because escapes are decoded after whitespace stripping.

```java
String withSpace = """
    end\s
    """;
```

Expected value: `"end \n"`, consisting of the three letters `end`, **one space**, and **one LF**. The length is 5 characters. If `expected` is `"end\n"` (length 4), the test must FAIL.

You can also use `\040` (the octal escape representing a space), though `\s` is easier to read in modern Java. Do not use `\u0020` to preserve a trailing space: Unicode escapes are processed very early in the source-reading pipeline, before text blocks strip trailing whitespace.

For important snapshot text, deliberately test separately: no trailing space, one trailing space, trailing tab, and with or without a final LF. Do not apply `trim()` or `strip()` to both `actual` and `expected` just to "make errors go away"; they erase the very differences you need to verify.

## 7. Standalone Test Program Runnable with Java 17+

Create the file **`TextBlockChecks.java`** with all the code below. No external libraries are needed; the `check` method throws `AssertionError` on failure so it always checks even without the `-ea` flag enabled. Preserve the exact positions of the `"""` delimiters because they affect the string values.

```java
public class TextBlockChecks {
    private static int total = 0;

    private static void check(String name, String actual, String expected) {
        if (!expected.equals(actual)) {
            throw new AssertionError(name + " mismatch");
        }
        total++;
        System.out.println("PASS " + name);
    }

    public static void main(String[] args) {
        String indentation = """
                red
                  blue
                """;
        check("indentation", indentation, "red\n  blue\n");

        String retained = """
                    left
                      right
                """;
        check("retained-indent", retained, "    left\n      right\n");

        String tab = """
                id\tvalue
                """;
        check("tab", tab, "id\tvalue\n");

        String quotes = """
                She said "yes".
                """;
        check("quotes", quotes, "She said \"yes\".\n");

        String tripleQuotes = """
                Here: \"""
                """;
        check("triple-quotes", tripleQuotes, "Here: \"\"\"\n");

        String withFinal = """
                one
                two
                """;
        check("final-newline", withFinal, "one\ntwo\n");

        String withoutFinal = """
                one
                two""";
        check("no-final-newline", withoutFinal, "one\ntwo");

        String withSpace = """
                end\s
                """;
        check("trailing-space", withSpace, "end \n");

        String joined = """
                join\
                ed\
                """;
        check("line-continuation", joined, "joined");

        String empty = """
                """;
        check("empty", empty, "");

        System.out.println("All " + total + " checks passed.");
    }
}
```

Run from the directory containing the file using JDK 17+:

```bash
javac -encoding UTF-8 TextBlockChecks.java
java TextBlockChecks
```

Exact output when all checks pass:

```text
PASS indentation
PASS retained-indent
PASS tab
PASS quotes
PASS triple-quotes
PASS final-newline
PASS no-final-newline
PASS trailing-space
PASS line-continuation
PASS empty
All 10 checks passed.
```

If an error occurs in any `check`, the program throws `AssertionError` and does not print the summary line. In practice, to debug whitespace failures, build a helper that renders special characters as `\n`, `\r`, `\t`, and U+0020 or prints the code point at the mismatch index; simply printing raw strings can hide differences. The simple check above uses `expected.equals(actual)` to assert **the entire content and length**, not just a substring.

## 8. Writing JUnit Jupiter Tests in a Project with JUnit Available

When a project already uses JUnit Jupiter (package `org.junit.jupiter.api`), tests can be written more concisely. The following snippet is **a test class requiring the project's JUnit Jupiter dependency**, not a standalone program to compile with bare `javac` without libraries.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class TextBlockJUnitTest {
    @Test
    void retainsOnlyIntentionalIndentation() {
        String actual = """
                a
                  b
                """;
        assertEquals("a\n  b\n", actual);
    }

    @Test
    void recognizesTabAndQuotes() {
        String actual = """
                "id"\t"score"
                """;
        assertEquals("\"id\"\t\"score\"\n", actual);
    }

    @Test
    void distinguishesFinalNewline() {
        String withFinal = """
                x
                """;
        String withoutFinal = """
                x""";
        assertEquals("x\n", withFinal);
        assertEquals("x", withoutFinal);
        assertTrue(withFinal.endsWith("\n"));
        assertFalse(withoutFinal.endsWith("\n"));
    }
}
```

The key point in `assertEquals(expected, actual)`: **`expected` must be independent** of how `actual` is constructed. If you take `actual.strip()` as `expected`, or call `stripIndent()` on both sides just to "pass easily," the test can no longer catch indentation or final-line bugs. Normalize only when business requirements **permit** ignoring those differences.

## 9. Quick Review Reference Table

| Java source | Actual value (escaped representation) | What to assert |
| --- | --- | --- |
| Text block with two content lines, closing delimiter on its own line | `"a\nb\n"` | Has final LF |
| Text block with two lines, closing delimiter on same line as `b` | `"a\nb"` | No final LF |
| `a\tb` inside a text block | `"a\tb"` | One actual tab character |
| `a\s` immediately before LF | `"a \n"` | Trailing space on the line is preserved |
| Single `"` in content | `"\""` | No backslash in data |
| Trio of quotes written `\"""` inside a text block | `"\"\"\""` | Three literal double quotes |
| Backslash immediately followed by source LF | Two lines joined seamlessly | No LF at the join point |

Note: this table uses **syntax fragments** rather than standalone runnable programs; full examples and test output are in Section 7.

## 10. Common Testing Mistakes and Fixes

1. **Wrong expectation for the final newline:** the test expects `"hello"` while `actual` is `"hello\n"`. Fix `expected` per contract, or place the closing delimiter immediately after `hello` / use line continuation if the output must not end with LF.
2. **Moving the closing delimiter changes indentation:** snapshots break even though no text changed. Check the closing delimiter column and minimum indentation; lock down indentation formatting per project convention.
3. **Mixing TABs and spaces in source:** the editor shows aligned lines, yet `actual` still differs. Use a single indentation style for code and `\t` when a tab is intended as data.
4. **Equating TAB with multiple spaces:** the strings look alike, but `equals` FAILS. Compare with an actual `\t` or U+0009 code point.
5. **Seeing quotes in the test and adding extra escapes:** `\"` in an expected string literal merely denotes the quote character, not an added `\` character in the payload. Distinguish Java syntax from actual data.
6. **Writing three double quotes directly inside a text block:** can terminate the block prematurely. Use `\"""` to preserve the intended content.
7. **Trying to preserve trailing spaces with the spacebar:** the compiler may strip them. Use `\s` and assert `" \n"` accurately.
8. **Calling `trim()`/`strip()` before asserting:** erases the very bugs you want to detect. Compare exact strings first; only normalize intentionally if the contract allows ignoring whitespace.
9. **Checking via `println`:** the console does not clearly reveal tabs, trailing spaces, and final LFs; `println` also appends its own newline. Use `equals`, `length`, `endsWith`, and diagnostics that make hidden characters visible.
10. **Using `String.lines()` to count trailing LFs:** `lines()` returns line contents without preserving line terminators, so it is unsuitable for proving whether a string ends with LF. Check `endsWith("\n")` directly.

## 11. Checklist for Text Block Tests

- Know `expected` in terms of **actual characters**, especially `\n`, `\t`, `\r`, and spaces.
- For indentation, test both the stripped common indentation and the retained intentional indentation.
- For quotes, test content containing `"` and consecutive triple quotes if needed.
- For the final line, test both with `\n` and without `\n`; do not rely on console output.
- For trailing whitespace, verify that spaces are preserved via `\s` if required.
- Use whole-string comparisons and avoid silent normalization.
- Re-run tests after IDE auto-formatting or moving closing delimiters, because source formatting can alter text block values.

## 12. Self-Check Questions

**Question 1.** Why does `String x = """` (newline) `hi` (newline) `""";` normally produce a string ending with `\n`?  
**Answer:** The content line `hi` actually ends with an LF before the closing delimiter on its own line; that LF is kept in the string.

**Question 2.** Why do `"a\tb"` and `"a    b"` differ in an assertion even though they look similar when displayed?  
**Answer:** The first contains one tab character (U+0009), while the second contains four space characters (U+0020).

**Question 3.** How does the position of the closing delimiter affect indentation?  
**Answer:** It participates in determining incidental indentation. A closing delimiter shifted to the left can cause part of the content's leading spaces to be retained.

**Question 4.** How do you preserve exactly one trailing space on a line when asserting a text block?  
**Answer:** Use `\s` before the line terminator and assert that `expected` contains `" \n"` at the corresponding position.

**Question 5.** When a string needs three consecutive double quotes, how should it be written inside a text block?  
**Answer:** Escape the first double quote of the trio, such as `\"""`, to avoid ending the text block early.

## Official Documentation

- [Oracle — Programmer's Guide to Text Blocks, Java 25](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): syntax, indentation, trailing spaces, tabs, quotes, final newlines, escapes, and style guidelines.
- [Java SE 26 — Text Blocks](https://docs.oracle.com/en/java/javase/26/language/text-blocks.html): updated exposition of the rules still applied in modern Java.
- [Java Language Specification, `3.10.6 Text Blocks (SE 25)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): order of newline normalization, indentation stripping, and escape processing.
- [Oracle — Java 15 Text Blocks](https://docs.oracle.com/en/java/javase/15/text-blocks/index.html): confirms text blocks as a standard feature since Java 15.
