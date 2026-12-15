# Testing `stripIndent()` and `translateEscapes()` with Boundary and Invalid Data (Java 15+)

The two methods `String.stripIndent()` and `String.translateEscapes()` became standard APIs in Java 15 and remain supported in modern JDKs. They operate on **strings that already exist at runtime**: one normalizes indentation/leading margins, and the other interprets backslashes to form escape sequences. Both relate to how Java processes text blocks, yet when testing data from files, HTTP, databases, or configuration, you must determine the **actual `String` value**, rather than inferring it from what source code looks like.

This lesson focuses on testing output values, boundary inputs, invalid inputs, exception types, stability across supported JDKs, and real-world bugs that are easy to miss. The examples use Java 17+ so they compile and run with no external libraries.

## 1. Defining the Exact Contract of Each API

| Criterion | `stripIndent()` | `translateEscapes()` |
| --- | --- | --- |
| Purpose | Removes common indentation and trailing whitespace on each line of a multiline string | Converts textual escape sequences such as `\` followed by `n` into actual control/newline characters |
| Scope of effect | Lines, leading/trailing line whitespace, and line terminators | `\` characters and the characters immediately following them |
| On empty string `""` | Returns `""` | Returns `""` |
| On "messy" data that is still a valid `String` | Normally **does not throw**; returns a string that may have been normalized | Throws `IllegalArgumentException` if an invalid escape sequence is found |
| On a `null` receiver variable | Invoking directly throws `NullPointerException` | Invoking directly throws `NullPointerException` |
| What it does not do | Does not validate schemas, does not preserve CRLF verbatim, does not expand tabs to tab stops | Not a JSON/XML/URL decoder, does not interpret `\uXXXX`, does not validate business rules |
| Result | A new `String` value; does not mutate the original string | A new `String` value; does not mutate the original string |

**Distinguishing representations:** In Java code, `"a\\nb"` contains **a backslash and the letter n** in the middle; `"a\nb"` contains an actual **LF character**. In logs or test failures, render LF as `\n`, CR as `\r`, and tabs as `\t` so readers can see the difference.

### 1.1. The Contract of `stripIndent()`

Per the Javadoc, the line-processing algorithm works as follows:

1. Split on `\n`, `\r`, or `\r\n` terminators. A trailing line terminator still creates an **empty final line** for indentation calculation.
2. Count the leading whitespace characters of **every non-blank line**, and also count the indentation of the **final line even if it is blank**; take the minimum value as the common indentation `min`.
3. For each non-blank line, remove `min` leading whitespace characters and **remove all trailing whitespace**; for blank lines, replace their content with the empty string.
4. Rejoin using **LF (`\n`)**. The number of line terminators is preserved, though CR and CRLF are normalized to LF.

Whitespace here follows `Character.isWhitespace` (also used by `String.isBlank()`); not every character that looks like a space belongs to this category. A tab counts as **one** indentation character; it is not expanded to 4 or 8 display columns.

**Notable trap: a trailing empty line makes the common indentation 0.** Consider two strings:

```java
String withoutFinalLf = "    a\n      b";
String withFinalLf    = "    a\n      b\n";

System.out.println(withoutFinalLf.stripIndent().equals("a\n  b")); // true
System.out.println(withFinalLf.stripIndent().equals(withFinalLf)); // true
```

The string with a trailing LF has an empty final line, so `min = 0`; the first two lines **are not unindented**. A final line containing four spaces (with no further LF after it) yields `min = 4` and has its content cleared, so the result differs:

```java
String input = "    a\n      b\n    ";
String expected = "a\n  b\n";
System.out.println(expected.equals(input.stripIndent())); // true
```

Do not write only a single "multiline indented" test case and assume a trailing newline behaves identically.

### 1.2. The Contract of `translateEscapes()`

Supported escape sequences in the runtime input string:

| Escape in data | Result | Case to test |
| --- | --- | --- |
| `\b`, `\f` | Backspace U+0008, form feed U+000C | Control characters that logs may obscure |
| `\t` | Tab U+0009 | Distinguish a real tab from the two characters `\` and `t` |
| `\n`, `\r` | LF U+000A, CR U+000D | OS and line-ending differences |
| `\s` | Single ASCII space U+0020 | Preserving whitespace intended by the data |
| `\"`, `\'`, `\\` | Double quote, single quote, backslash | Easy to get wrong under **double** escaping |
| `\0` through `\377` | Character represented by a 1–3 digit octal code, per Java rules | Limits on how many digits are consumed |
| `\` immediately before an actual LF, CR, or CRLF | Both `\` and the line terminator are removed (continuation) | Do not confuse with `\` followed by literal letters `r`, `n` |

Octal escapes begin with `0` to `7`. If the first digit is `0`–`3`, up to **two** more octal digits can be consumed; if the first digit is `4`–`7`, only up to **one** more digit is consumed. Hence `\377` produces U+00FF, whereas `\400` produces **a space followed by digit 0**: `\40` is space, and the remaining `0` is an ordinary character. This is an important boundary test; do not assume `\400` is an invalid 3-digit escape.

Forms such as `\q`, `\8`, `\x41`, a trailing `\` at the end of the string, and `\u0041` (a Unicode escape written as runtime data) are **not part of this method's grammar**; they throw `IllegalArgumentException`. `\uXXXX` has special meaning when the Java compiler reads **source code**, whereas `translateEscapes()` is not a runtime Unicode escape parser. JSON has its own grammar, so use a JSON parser if the input is JSON.

## 2. Building a Test Matrix Before Writing Assertions

The cases below help cover the API contract rather than only testing the happy path. In the table, `\n`, `\r`, and `\t` are written symbolically for readability; in an actual `String` they represent real newline/tab characters unless noted as a raw escape sequence.

| Group | Input / characteristic | Expected outcome and reason |
| --- | --- | --- |
| Empty | `""` | Both methods return `""`, no error |
| Single line | `"   hello   "` + `stripIndent` | `"hello"`: strips leading margin and trailing whitespace |
| Two lines with different indents | `"    a\n      b"` | `"a\n  b"`: strips the 4-character common margin |
| Trailing newline | `"    a\n      b\n"` | Indentation kept because final line is empty; still ends with LF |
| Final line with spaces only | `"    a\n      b\n    "` | `"a\n  b\n"`: blank final line participates in finding `min` |
| Blank line in the middle | `"  a\n   \n  b"` | `"a\n\nb"`: blank line becomes empty without dropping the line |
| All whitespace | `"   \n   "` | `"\n"`: line separator remains |
| CRLF and CR | `" \ta\r\n \tb"` | `"a\nb"`: normalized to LF |
| Mixed tab + spaces | `"\ta\n  b"` | `"a\n b"`: one tab counts as one character |
| NBSP U+00A0 | NBSP + `"a\n"` + NBSP + `"b"` | NBSP is not `Character.isWhitespace`, so it remains intact |
| Valid escape | Raw data `a\nb` (containing `\` + `n`) | After `translateEscapes`, actual LF between `a` and `b` |
| Space escape | Raw data `a\sb` | Result `"a b"` |
| Octal | `\101` / `\377` / `\400` | `"A"` / U+00FF / `" 0"` |
| Continuation | `\` + actual LF or CRLF | Strips `\` and terminator, joins both parts |
| Double-escaped escape | Raw data `\\n` | Result contains **textual** `\n`, not yet an LF |
| Invalid escape | `\q`, `\8`, `\x41`, `\u0041`, trailing `\` | `IllegalArgumentException` |
| Null receiver | `String x = null; x.stripIndent();` | `NullPointerException` from invoking an instance method on `null` |

Do not lump `null` together with `IllegalArgumentException`: `String` itself takes no parameters for these two methods; `null` is a caller reference error, not an error in parsed escape data.

## 3. Standalone Test Program: 32 Runnable Cases

Create the file **`StringBoundaryChecks.java`** with the contents below. It requires no framework and does not depend on OS state. Every assertion checks the entire `String`, including whitespace and line terminators. On failure, the program throws `AssertionError` with the test name and values whose special characters are rendered explicitly.

```java
public class StringBoundaryChecks {
    private static int passed = 0;

    private static void eq(String name, String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(name + ": expected=[" + display(expected)
                    + "], actual=[" + display(actual) + "]");
        }
        passed++;
    }

    private static void rejects(String name, String raw) {
        try {
            raw.translateEscapes();
        } catch (IllegalArgumentException good) {
            passed++;
            return;
        }
        throw new AssertionError(name + ": accepted invalid escape");
    }

    private static String display(String s) {
        return s.replace("\\", "\\\\").replace("\r", "\\r")
                .replace("\n", "\\n").replace("\t", "\\t");
    }

    public static void main(String[] args) {
        // stripIndent(): line and whitespace boundaries
        eq("s01 empty", "", "".stripIndent());
        eq("s02 one line", "hello", "   hello   ".stripIndent());
        eq("s03 common indent", "a\n  b", "    a\n      b".stripIndent());
        eq("s04 LF at end", "    a\n      b\n", "    a\n      b\n".stripIndent());
        eq("s05 last blank", "a\n  b\n", "    a\n      b\n    ".stripIndent());
        eq("s06 blank middle", "a\n\nb", "  a\n   \n  b".stripIndent());
        eq("s07 all blank", "\n", "   \n   ".stripIndent());
        eq("s08 CRLF", "a\nb", " \ta\r\n \tb".stripIndent());
        eq("s09 mixed tab", "a\n b", "\ta\n  b".stripIndent());
        eq("s10 trailing whitespace", "a\nb", "  a \t\n  b\t ".stripIndent());
        eq("s11 initial blank", "\na\n b", "\n  a\n   b".stripIndent());

        // NBSP U+00A0 looks like a space, but is not whitespace here.
        String nbsp = Character.toString(0x00A0);
        eq("s12 NBSP", nbsp + "a\n" + nbsp + "b",
                (nbsp + "a\n" + nbsp + "b").stripIndent());

        // translateEscapes(): valid cases
        eq("t01 empty", "", "".translateEscapes());
        eq("t02 plain", "abc", "abc".translateEscapes());
        eq("t03 newline", "a\nb", "a\\nb".translateEscapes());
        eq("t04 tab", "a\tb", "a\\tb".translateEscapes());
        eq("t05 space", "a b", "a\\sb".translateEscapes());
        eq("t06 quotes", "\"'\\", "\\\"\\'\\\\".translateEscapes());
        eq("t07 octal A", "A", "\\101".translateEscapes());
        eq("t08 octal space", " ", "\\040".translateEscapes());
        eq("t09 octal high", Character.toString(0xFF), "\\377".translateEscapes());
        eq("t10 octal bounded", " 0", "\\400".translateEscapes());
        eq("t11 LF continuation", "ab", "a\\\nb".translateEscapes());
        eq("t12 CRLF continuation", "ab", "a\\\r\nb".translateEscapes());
        eq("t13 escaped slash", "\\n", "\\\\n".translateEscapes());

        // translateEscapes(): invalid data must be rejected
        rejects("bad01 unknown letter", "\\q");
        rejects("bad02 digit eight", "\\8");
        rejects("bad03 final slash", "\\");
        rejects("bad04 unicode notation", "\\" + "u0041");
        rejects("bad05 hex notation", "\\x41");

        // Order of the two operations is part of the business requirement.
        String raw = "    a\\s\n      b";
        eq("order: strip then translate", "a \n  b",
                raw.stripIndent().translateEscapes());
        eq("order: translate then strip", "a\n  b",
                raw.translateEscapes().stripIndent());

        System.out.println("PASS " + passed + " checks");
    }
}
```

Run from the directory containing the file:

```bash
javac --release 17 StringBoundaryChecks.java
java StringBoundaryChecks
```

**Stdout when all test cases pass:**

```text
PASS 32 checks
```

Verified on JDK 24 (these methods have been stable since Java 15). If any comparison fails, the program throws `AssertionError` and the process exits, so a CI pipeline receives a non-zero exit code. Running `java` without `-ea` enabled still executes all checks, because the program uses its own `eq` helper instead of the Java `assert` keyword.

**Reading a few notable test cases:**

- `s04` and `s05` intentionally have different expectations: in `s04`, the trailing empty line has no indent (`min` equals 0); in `s05`, the trailing line contains four spaces (`min` equals 4).
- `s08` does not vary by OS: this is a data-normalization API, so CRLF input must yield LF regardless of whether it runs on Windows or Linux.
- `s09` verifies that a tab counts as only one whitespace character. You cannot compute indentation from the visual column width of tabs on screen.
- `s12` distinguishes NBSP U+00A0 from an ASCII space. This test uses a code point so NBSP is not accidentally lost during copy/paste.
- `t10` pins down the rule of at most 2 octal digits when the leading digit is 4–7; `\400` is not a rejected case.
- `t13` distinguishes an escape sequence protected by an extra `\` from an actual newline character. Do not assume calling `translateEscapes()` twice is equivalent to calling it once.
- `bad04` constructs `\` + `u0041` at runtime via string concatenation so the Java compiler does not misinterpret a Unicode escape while reading source code.
- The two `order` tests prove **processing order changes the result**: decoding `\s` after `stripIndent` preserves the space produced by the escape, whereas translating escapes first causes `stripIndent` to remove the trailing space.

## 4. Using JUnit Jupiter in a Project with a Test Runner

The program above serves as standalone executable documentation. In a project using JUnit Jupiter, split test cases into clearly named methods, using `assertEquals` for boundary cases and `assertThrows` for invalid escapes. The example below **depends on JUnit Jupiter in the project**; it is not a standalone `java` file like the program in Section 3.

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class StringMethodsTest {
    @Test
    void trailingLfParticipatesInIndentCalculation() {
        String source = "    a\n      b\n";
        assertEquals(source, source.stripIndent());
    }

    @Test
    void finalBlankLineWithSpacesChangesCommonIndent() {
        String source = "    a\n      b\n    ";
        assertEquals("a\n  b\n", source.stripIndent());
    }

    @Test
    void crlfIsNormalizedByStripIndent() {
        assertEquals("a\nb", " \ta\r\n \tb".stripIndent());
    }

    @Test
    void validEscapesBecomeActualCharacters() {
        assertEquals("a\nb", "a\\nb".translateEscapes());
        assertEquals(" 0", "\\400".translateEscapes());
    }

    @Test
    void invalidEscapesFailWithDocumentedException() {
        assertThrows(IllegalArgumentException.class,
                () -> "\\q".translateEscapes());
        assertThrows(IllegalArgumentException.class,
                () -> ("\\" + "u0041").translateEscapes());
        assertThrows(IllegalArgumentException.class,
                () -> "\\".translateEscapes());
    }
}
```

If you want a larger test table, use `@ParameterizedTest` with `@MethodSource` so each `input/expected` pair becomes an independent case; valid cases and `assertThrows` cases should live in separate tables. Run using your existing build system's test task; configure the JUnit Jupiter and engine dependencies per your project's standards rather than copying an unrelated library version.

In CI, keep these tests running on the lowest JDK version committed for support (for example, 17 when the runtime requirement is 17+) plus a deployment target JDK. Avoid writing `expected` using the method under test itself, such as `assertEquals(s.stripIndent(), s.stripIndent())`: that test verifies no contract.

## 5. "Invalid" Data for `stripIndent()` Must Be Defined at the Business Layer

`stripIndent()` accepts no grammar and has no way to know whether content violates application rules. Inputs such as all-tabs, inconsistent line margins, blank lines, control characters, or NBSP remain valid `String` values. Output may satisfy the API contract yet be **invalid for the system's protocol**.

For example, an application that allows only two non-blank lines of text with no CR characters after normalization:

```java
import java.util.List;

final class InputRules {
    static List<String> normalizeTwoLines(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Input must not be null");
        }
        if (raw.length() > 1_000) {
            throw new IllegalArgumentException("Input too long");
        }

        String normalized = raw.stripIndent();
        List<String> lines = normalized.lines().toList();
        if (lines.size() != 2 || lines.stream().anyMatch(String::isBlank)) {
            throw new IllegalArgumentException("Expected exactly two nonblank lines");
        }
        return lines;
    }
}
```

This snippet illustrates an **optional business rule**, not default `stripIndent()` behavior; it has no `main` method of its own. `lines()` splits on LF, CR, and CRLF and does not return an empty line after a final terminator, so if business logic needs to preserve or check end-of-file terminators separately, check `normalized.endsWith("\n")` or retain metadata before calling `lines()`. The 1,000-character limit is only an example of an application-imposed limit, not an API limit.

For untrusted or malicious inputs, decide policies upfront: whether tabs, NBSP, control characters, multiple blank lines, or huge lengths are allowed; error reporting should describe the data constraint rather than merely logging "stripIndent failed" when no exception was thrown.

## 6. Relationship to Text Blocks and Transformation Order

Text blocks in Java 15+ apply three semantic steps in order: **line terminator normalization → incidental whitespace removal → escape sequence interpretation**. These are the compiler steps for text block content in source code. `stripIndent()` and `translateEscapes()` allow applying the corresponding transformations **at runtime** to a string coming from an external source.

Do not equate these two sources:

```java
String literal = "a\nb";     // Actual LF already present when compiler processed the literal.
String external = "a\\nb";   // Literal backslash + letter n.
String decoded = external.translateEscapes();

System.out.println(literal.equals(decoded));  // true
```

For a text block already processed by the compiler, calling `stripIndent()` or `translateEscapes()` **a second time** can cause unintended transformations. In particular, if runtime data contains `\\n` (two backslashes followed by n), the first call yields a raw `\n` escape, and a second call turns it into an LF; that is why decoding should be placed at one clear boundary and tested to ensure it runs only once.

When designing a pipeline for raw text, these two chains are not equivalent:

```java
String raw = "    a\\s\n      b";
String first = raw.stripIndent().translateEscapes();
String second = raw.translateEscapes().stripIndent();

System.out.println(first.equals("a \n  b"));   // true
System.out.println(second.equals("a\n  b"));   // true
```

If post-processing needs to preserve meaningful spaces in escaped data, indentation usually must be stripped **first**, before translating escapes. However, the final order is a data-protocol decision and must be documented with test cases.

## 7. Boundary Testing in Real Systems

### 7.1. Testing Contracts Instead of Visual Inspection

Use `assertEquals(expected, actual)` or compare code points when needed; do not rely on `System.out.println` to decide if a string is right, because consoles easily conceal NBSP, tabs, and trailing whitespace. For exceptions, verify the **exception class**; avoid exact string matching on exception messages since wording can change across JDK releases.

Example of counting LF characters after `stripIndent()` without relying on the OS line separator:

```java
String value = "  a\r\n  b\r  c".stripIndent();
long lfCount = value.chars().filter(ch -> ch == '\n').count();

System.out.println(value.equals("a\nb\nc")); // true
System.out.println(lfCount);                  // 2
```

### 7.2. Adding Generated Inputs and Invariants

Once you have a concrete test suite, you can add property-based or fuzz testing to catch edge cases missed by manual tables. Generate bounded combinations of: line count, spaces/tabs, CR/LF/CRLF, blank lines, Unicode whitespace, leading/trailing `\`, octal 0–7 digits, and unsupported escape characters. Set bounds on length and iteration count so CI tests are reproducible with a fixed seed.

Useful invariants for `stripIndent()`:

- Every CR and CRLF terminator in the input string is represented as LF in the output.
- Trailing whitespace on each non-blank line is removed; blank lines become empty.
- The number of line terminators in the output equals the number of line terminators in the input (counting CRLF as **one** terminator).
- When adding a consistent indentation prefix to all non-blank lines **without introducing an unindented empty final line**, relative indentation after processing must remain unchanged; if there is a blank final line, handle it per the contract in Section 1.

For `translateEscapes()`, do **not** assert the invariant `decode(decode(s)) == decode(s)`: it does not hold, as test case `t13` demonstrated. You can test a set of strings containing no `\`, where output must stay unchanged; known malformed escapes must throw `IllegalArgumentException`.

### 7.3. Safe Failure Reporting

An input string may contain control characters, newlines, or personal data. When reporting test failures, use a `display` formatter like the example; in production data, avoid logging entire untrusted payloads. Log error codes, exception types, lengths, and error offsets if your application parser tracks them. `translateEscapes()` can introduce LF/CR/control characters, so validate output protocol rules **after decoding**, not only before decoding.

## 8. Common Mistakes and How to Avoid Them

| Testing / implementation mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Testing only single-line strings or omitting trailing LF | A blank final line affects `min` | Add cases with trailing LF, final line of spaces, and no trailing LF |
| Comparing strings after `trim()` in tests | Erases the exact spaces/newlines under test | Compare full strings and render invisible characters on failure |
| Expecting CRLF to be preserved | `stripIndent()` normalizes terminators to LF | Write `expected` with LF; convert to CRLF only if output protocol requires it |
| Treating a tab as 4/8 columns wide | `stripIndent()` counts individual whitespace characters | Test tabs and spaces separately |
| Treating NBSP like a normal space | U+00A0 is not whitespace under `Character.isWhitespace` | Use explicit code-point fixtures |
| Calling `translateEscapes()` to decode JSON | JSON has `\uXXXX` and a different escape grammar | Use a JSON parser for JSON |
| Treating `\400` as an invalid octal escape | Grammar consumes `\40` and keeps character `0` | Expect `" 0"` |
| Testing only valid inputs | Misses the `IllegalArgumentException` path | Add invalid `\q`, `\8`, `\u0041`, trailing `\` |
| Calling the decoder multiple times | Data containing `\` can change meaning on subsequent calls | Define a single decoding boundary in the pipeline |
| Assuming `stripIndent()` validates invalid inputs | It normalizes a `String`, not application rules | Add an independent validator before/after transformation |
| Copying escaped strings into tests where the Java compiler processes them in source | The test examines a different `String` than real data | Build raw inputs deliberately, using `"\\n"` to obtain `\` + `n` |

## 9. Checklist When Finalizing the Test Suite

1. Verify the **actual** input `String` values, clearly distinguishing source-code escapes from data escapes.
2. Include tests for empty, single-line, multiline, all-whitespace, trailing LF, blank final line, CRLF/CR, tabs, and Unicode whitespace.
3. Include character-exact expectations, including LF counts and trailing spaces.
4. Include valid escapes, octal digit-limit boundaries, double-escaped `\`, and line continuations.
5. Include `IllegalArgumentException` tests for invalid escapes, kept separate from `null`/`NullPointerException`.
6. Include tests for the **call order** of `stripIndent()` and `translateEscapes()` if the pipeline uses both.
7. Include business-validation tests; do not rely on the two `String` methods to detect malformed domain data.
8. Run on the minimum supported JDK and deployment environment, with OS-independent stdout/exception assertions.

## Current Reference Documentation

- [Javadoc `String.stripIndent()` and `String.translateEscapes()` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): official contracts, whitespace, grammar, and exceptions.
- [Javadoc `String` — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html): details of the `stripIndent` algorithm and valid escape list.
- [Oracle — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): relationship between text blocks and runtime processing methods.
- [Java Language Specification, `3.10.7 Escape Sequences`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.7): language-level escape rules.
