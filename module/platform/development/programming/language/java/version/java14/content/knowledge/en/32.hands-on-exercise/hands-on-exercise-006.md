# Writing Multi-Line Text Templates with Whitespace Tests in Java

> **Parent topic:** Java 14 → Hands-On Practice. **Focus:** building a multi-line text template using **Java text blocks**, then writing exact tests for **leading indentation, trailing whitespace, blank lines, tabs, and final newline characters**. Text blocks were previewed during Java 13/14 and **became a standard feature in Java 15 (JEP 378)**; this exercise uses **Java 17+** and current standard syntax, without requiring or teaching legacy preview modes.

## 1. Expected Outcomes

After this lesson, you will be able to:

1. Write a **realistic multi-line template** using `"""`, pass arguments with `String.formatted(...)`, and compare against an independent expected string.
2. Distinguish **incidental indentation** in source code from **essential indentation** belonging to the text data.
3. Understand why a text block can **include a trailing LF**, and how to omit the trailing LF when output formatting requires it.
4. Know which characters are stripped from line ends and how to preserve spaces using `\s`, `\040`, or character substitution.
5. Use `\` immediately before a line terminator to **join lines** instead of emitting `\n`.
6. Understand the rules normalizing **CR and CRLF to LF** in text blocks.
7. Write a self-contained test suite without external libraries, comparing with `String.equals` and reporting failures with visible whitespace markers.
8. Test edge cases: blank lines, tabs, quotation marks, template formatting, `stripIndent`, `translateEscapes`, `indent`, `lines`, and `split`.
9. Run `javac --release 17 -Xlint:text-blocks` to catch inconsistent indentation and trailing whitespace stripped by the compiler.
10. Recognize situations where text blocks should not be used: simple single-line strings, dynamic SQL without prepared statements, and JSON built via string concatenation without proper escaping.

**Core conclusion:** A text block evaluates to **`java.lang.String`**, yet what a reader *sees* in source code does not necessarily match the runtime string character-for-character. Therefore, this lesson tests **exact content** rather than merely printing to a terminal for visual inspection.

## 2. Context: Text Blocks Are a Way to Write Multi-Line Strings

Without text blocks, a notice template might be written using multiple string literals and `+`:

```java
String notice = "THÔNG BÁO\n"
        + "Mã: A-17\n"
        + "\n"
        + "  Nội dung: Xong\n"
        + "Kết thúc.\n";
```

This snippet is **valid**, but as templates grow, `\n` escapes, `+` operators, and escaped quotes obscure the document's structure.

Text blocks let you write close to the desired output:

```java
String notice = """
        THÔNG BÁO
        Mã: A-17

          Nội dung: Xong
        Kết thúc.
        """;
```

Both snippets produce **the exact same `String`** if source indentation matches the illustration. A text block **does not create a new data type**, does not save templates to files, and does not perform HTML/SQL/JSON escaping.

### 2.1. Mandatory syntax

- Opens with exactly three double quotes `"""` immediately followed by a **line terminator** (spaces may appear on the opening line before the newline according to the grammar).
- Content begins on the **next line**, never immediately after the opening `"""`.
- Closes with three double quotes `"""`.
- Single `"` characters inside usually do not need escaping; only when a sequence of quotes could form a closing delimiter must it be escaped appropriately.
- Content is transformed by the compiler before becoming a `String`.

Invalid examples:

```java
// DOES NOT COMPILE: content appears immediately after opening delimiter.
String a = """hello""";

// DOES NOT COMPILE: opening delimiter has no line terminator.
String b = """hello
        world""";
```

Valid example:

```java
String a = """
        hello
        """;
```

`a` equals `"hello\n"`, not `"hello"`. The trailing newline is part of the data.

### 2.2. Java version context

| Version | Relevant status |
| --- | --- |
| Java 13/14 | Text blocks were a **preview** feature. This is only historical context for the Java 14 module. |
| **Java 15** | Text blocks were **finalized** (JEP 378). |
| **Java 17+** | Uses standard text blocks; `javac --release 17` compiles them with **no preview flags needed**. |
| Java SE 25 | The Java Language Specification and Programmer's Guide continue to document this behavior completely. |

Consequently, this lesson does not teach legacy preview flags; write code suitable for long-term use on stable Java releases.

## 3. Compiler Pipeline from Source Text Block to `String`

The Java Language Specification defines three steps in exact order:

1. **Normalize line terminators:** Convert `CRLF` and `CR` in content into `LF`, i.e., `\n` (`U+000A`).
2. **Remove incidental white space:** Strip common leading indentation that is not part of the content, and remove trailing whitespace on lines as incidental whitespace.
3. **Translate escape sequences:** Process `\n`, `\t`, `\s`, `\\`, `\` line continuations, and valid escapes.

```text
Java source text block
        |
        v
[1] Normalize line endings -> LF
        |
        v
[2] Strip incidental indentation/trailing whitespace
        |
        v
[3] Translate escapes (including \s, \t, \040, continuation)
        |
        v
Runtime java.lang.String
```

**Order matters.** Because `\s` is translated **after** trailing whitespace removal, it preserves a trailing space at the end of a line where a literal space character in source would be stripped.

### 3.1. Not all leading spaces are removed

Consider this snippet inside a method:

```java
String text = """
        alpha
          beta
        """;
```

Here the three lines have relative indentation:

- `alpha`: 8 leading spaces.
- `beta`: 10 leading spaces.
- Line containing the closing delimiter: 8 spaces before `"""`.

The **common** indentation is 8 spaces, which is removed. The 2 extra spaces before `beta` are essential indentation and **are preserved**.

Exact result:

```java
"alpha\n  beta\n"
```

This is an ordinary string literal representing the resulting string, not a text block. Comparing both values with `String.equals` yields `true`.

### 3.2. Closing delimiter placement is significant

Two placements of `"""` yield different results:

```java
String withFinalLf = """
        alpha
          beta
        """;

String withoutFinalLf = """
        alpha
          beta""";
```

- `withFinalLf` equals `"alpha\n  beta\n"` — has a trailing LF.
- `withoutFinalLf` equals `"alpha\n  beta"` — has no trailing LF.

The second form moves the closing delimiter **directly to the end of the `beta` line**, excluding any LF after `beta`. It avoids calling `trim()` or `stripTrailing()`, which might accidentally remove intentional trailing spaces elsewhere.

**Do not assume a text block always ends with LF.** The result depends on closing delimiter placement and continuation escapes.

### 3.3. Choosing intentional indentation

```java
String leading = """
            first
              second
        """;
```

The closing delimiter line sits at 8 spaces; the first content line sits at 12 spaces. Four extra spaces before `first` will be **preserved** in the `String`, and six spaces before `second` are likewise preserved.

Result:

```java
"    first\n      second\n"
```

**Note:** Inside a text block, spaces added before the closing delimiter can change **how much indentation is stripped**. Never move the closing delimiter just to make source look "pretty" without re-running exact string tests.

## 4. Main Practice: Creating a Multi-Line Notice Template with Controlled Whitespace

**Output requirements:**

- Line 1: `THÔNG BÁO`.
- Line 2: `Mã: A-17`.
- Line 3: **empty**.
- Line 4: **two leading spaces** followed by `Nội dung: Xong`.
- Line 5: `Kết thúc.`.
- After the final line: **one LF**.
- No extra tabs or spaces beyond what is specified.
- Code and content passed into the template via `.formatted(...)`.

### 4.1. Standalone runnable Java program

Save file **`NoticeTemplateDemo.java`**:

```java
public final class NoticeTemplateDemo {
    public static void main(String[] args) {
        String pattern = """
                THÔNG BÁO
                Mã: %s

                  Nội dung: %s
                Kết thúc.
                """;

        String actual = pattern.formatted("A-17", "Xong");

        String expected = "THÔNG BÁO\n"
                + "Mã: A-17\n"
                + "\n"
                + "  Nội dung: Xong\n"
                + "Kết thúc.\n";

        if (!actual.equals(expected)) {
            throw new AssertionError("Incorrect whitespace");
        }

        System.out.println("text-equal=true");
        System.out.println("has-final-lf=" + actual.endsWith("\n"));
        System.out.println("has-blank-line=" + actual.contains("\n\n"));
        System.out.println("line-count=" + actual.lines().count());
    }
}
```

Run with **JDK 17+** (UTF-8 source):

```bash
javac --release 17 -encoding UTF-8 -Xlint:text-blocks NoticeTemplateDemo.java
java NoticeTemplateDemo
```

**Exact stdout:**

```text
text-equal=true
has-final-lf=true
has-blank-line=true
line-count=5
```

This example was compiled and run on a current JDK with `--release 17`.

### 4.2. Why is this a genuine whitespace test?

`expected` is written **independently of the text block** using explicit `\n` literals and two explicit spaces. If someone accidentally:

- Adds a space before `THÔNG BÁO`;
- Drops one of the two spaces before `Nội dung`;
- Removes the blank line between `Mã` and `Nội dung`;
- Moves the closing delimiter and drops the final LF;

then `actual.equals(expected)` becomes `false` and the program throws `AssertionError`. This is much stricter than `System.out.println(actual)`, because terminals easily hide trailing spaces and tabs.

### 4.3. Why is `line-count=5` even though the string ends with LF?

`String.lines()` returns a stream of content lines and **does not add an extra empty line merely because the string ends with a line terminator**. In this template there are five lines: the first two lines, one blank line in the middle, and the last two lines.

Example:

```java
long lines = "A\nB\n".lines().count();        // 2
int parts = "A\nB\n".split("\n", -1).length; // 3
```

`split` with limit `-1` preserves the **trailing empty element**, yielding three elements. Do not use `lines().count()` to infer whether a string has a final LF; check `endsWith("\n")` directly.

### 4.4. When passing dynamic values to `formatted`

`String.formatted(Object...)` substitutes placeholders `%s`, `%d`, etc. like `String.format`. It does not alter template indentation or line endings unless the inserted values themselves contain control characters.

For instance, inserting `"Xong\nMới"` for `%s` will introduce **an extra line** in the output. If input data can contain newlines, decide whether multiple lines are allowed or validate/escape before formatting.

**Security and correctness:** `formatted` does not escape SQL, HTML, or JSON. For SQL, use `PreparedStatement`; for JSON, use a serializer; for HTML, use context-appropriate escaping. Text blocks only make Java source strings readable; they do not replace context-aware security measures.

## 5. How to Inspect Every Whitespace Character

Comparing `actual.equals(expected)` is the decisive check, but when a test fails, you need to see where it differs. A helper can render spaces, tabs, carriage returns, and line feeds using visible symbols:

```java
static String visible(String text) {
    return text.replace(" ", "·")
               .replace("\t", "⇥")
               .replace("\r", "␍")
               .replace("\n", "␊\n");
}
```

This is **a single method** to place inside a class, not a complete file. Symbols:

| Symbol | Meaning in diagnostic output |
| --- | --- |
| `·` | One literal space (`U+0020`) |
| `⇥` | One tab (`U+0009`) |
| `␍` | One CR (`U+000D`) |
| `␊` | One LF (`U+000A`); the helper appends a line break purely for display |

For example, `"A  \n\tB\n"` displays two dots `··` before LF, a tab before `B`, and a final LF. In practice, use the helper only for **printing failure messages**, without modifying the strings being compared.

### 5.1. `String.equals`, `length`, and index-by-index comparison

To pinpoint the exact mismatch index:

```java
static void assertExact(String label, String actual, String expected) {
    if (actual.equals(expected)) return;

    int limit = Math.min(actual.length(), expected.length());
    int first = 0;
    while (first < limit &&
           actual.charAt(first) == expected.charAt(first)) {
        first++;
    }
    throw new AssertionError(
        label + ": firstDifferenceUTF16Index=" + first
        + ", expectedLength=" + expected.length()
        + ", actualLength=" + actual.length());
}
```

This snippet goes inside a class. `String.length()` and `charAt` measure in **UTF-16 code units**; for non-BMP characters such as emojis, one code point takes two units. For standard space/LF/tab exercises, this remains useful. For advanced Unicode character diagnostics, use `codePoints()`.

**Never compare Strings with `==`** to test value equality. `==` tests object identity; even though two literals may be interned, that is no substitute for `equals` when verifying generated template contents.

## 6. Comprehensive 17-Case Test Suite — Zero External Libraries

To test every rule independently, we use **a single complete Java file**. Each `check` performs exact String equality; `count` verifies line-counting APIs. If any case fails, the program throws `AssertionError` displaying clear whitespace markers.

Save **`TextBlockWhitespaceLab.java`**:

```java
public final class TextBlockWhitespaceLab {
    static int checks = 0;

    static String visible(String text) {
        return text.replace(" ", "·").replace("\t", "⇥")
                   .replace("\r", "␍").replace("\n", "␊\n");
    }

    static void check(String label, String actual, String expected) {
        if (!actual.equals(expected)) {
            throw new AssertionError(label + "\nexpected: "
                    + visible(expected) + "\nactual: " + visible(actual));
        }
        checks++;
        System.out.println("PASS " + label + " length=" + actual.length());
    }

    static void count(String label, long actual, long expected) {
        if (actual != expected) {
            throw new AssertionError(label + ": " + actual + " != " + expected);
        }
        checks++;
        System.out.println("PASS " + label + " count=" + actual);
    }

    public static void main(String[] args) {
        String regular = """
                alpha
                  beta
                """;
        check("regular", regular, "alpha\n  beta\n");

        String noFinalLf = """
                alpha
                  beta""";
        check("no-final-lf", noFinalLf, "alpha\n  beta");

        String keepTrailing = """
                key:\s\s
                value\t\s
                """;
        check("escape-trailing", keepTrailing, "key:  \nvalue\t \n");

        String joined = """
                left\
                right
                """;
        check("continuation", joined, "leftright\n");

        String leading = """
                    first
                      second
                """;
        check("essential-indent", leading, "    first\n      second\n");

        String blank = """
                one

                three
                """;
        check("blank-line", blank, "one\n\nthree\n");

        String replace = """
                x$$
                """.replace('$', ' ');
        check("substitute-trailing", replace, "x  \n");

        String fence = """
                left···|
                right|
                """.replace("|\n", "\n").replace('·', ' ');
        check("fence-trailing", fence, "left   \nright\n");

        String tab = """
                A\tB
                """;
        check("tab", tab, "A\tB\n");

        String embedded = """
                say "hi"
                """;
        check("quote", embedded, "say \"hi\"\n");

        String formatted = """
                User: %s
                Score: %d
                """.formatted("Ada", 3);
        check("formatted", formatted, "User: Ada\nScore: 3\n");

        String translated = "a\\sb\\n".translateEscapes();
        check("translate-escapes", translated, "a b\n");

        String noFinal = "    red\n      blue".stripIndent();
        check("strip-indent-no-lf", noFinal, "red\n  blue");

        String withFinal = "    red\n      blue\n".stripIndent();
        check("strip-indent-with-lf", withFinal,
                "    red\n      blue\n");

        String addIndent = "A\nB".indent(2);
        check("indent-adds-lf", addIndent, "  A\n  B\n");

        count("lines-count", "A\nB\n".lines().count(), 2);
        count("split-preserve-trailing",
              "A\nB\n".split("\n", -1).length, 3);

        System.out.println("ALL_PASS=" + checks);
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 -Xlint:text-blocks TextBlockWhitespaceLab.java
java TextBlockWhitespaceLab
```

**Exact stdout when all cases PASS:**

```text
PASS regular length=13
PASS no-final-lf length=12
PASS escape-trailing length=15
PASS continuation length=10
PASS essential-indent length=23
PASS blank-line length=11
PASS substitute-trailing length=4
PASS fence-trailing length=14
PASS tab length=4
PASS quote length=9
PASS formatted length=19
PASS translate-escapes length=4
PASS strip-indent-no-lf length=10
PASS strip-indent-with-lf length=19
PASS indent-adds-lf length=8
PASS lines-count count=2
PASS split-preserve-trailing count=3
ALL_PASS=17
```

The code was compiled and executed on a current JDK with `--release 17`. All **17 checks** passed; compilation requires no dependency outside the JDK.

### 6.1. What happens when a check fails?

Suppose a learner accidentally drops one space in `"    first\n      second\n"` or shifts the closing delimiter. `check` calls `equals` and throws `AssertionError`, where the `visible` helper highlights the exact number of spaces using middle dots `·`.

This is the core goal of the exercise: **replacing unreliable visual checks with byte/character-level checks**. For inputs with supplementary Unicode characters, this can be extended to code points; for file outputs, inspect actual bytes and encoding.

### 6.2. Why is asserting `length` also worthwhile?

`length` catches subtle discrepancies even when terminal output looks nearly identical:

- `"alpha\n  beta\n"` has length **13** UTF-16 units.
- `"alpha\n  beta"` has length **12**.
- Both trailing spaces on the `key:` line are counted in `length=15` of `keepTrailing`.
- `\t` is **one tab character**, not 4 or 8 spaces, so the length of `"A\tB\n"` is **4**.

**Limitation:** Two different Strings can still share the same length; therefore `length` is only a secondary diagnostic. The primary check remains `equals`.

## 7. Leading Whitespace: Incidental vs. Essential

At the compiler level, `"""` does not simply "copy verbatim" every space in source. It computes a **common indent** from content lines and the closing delimiter line, then strips incidental indentation.

Visualization using `·` for spaces in the illustration:

```text
Source (· is only for illustration, do not put into real code):
········alpha
··········beta
········"""

After stripping 8 common spaces:
alpha
··beta
```

**Practical rules:**

1. Place the closing delimiter at the same indentation as the "least indented" content lines if you want content to start at column 0.
2. Indent **content lines deeper than the closing delimiter** if you want real leading spaces preserved in the result.
3. Indent consistently with all spaces or all tabs; **never mix** arbitrarily.
4. After running a code formatter, re-run tests because autoformatters can shift delimiters or content.

### 7.1. Blank lines and indentation

```java
String blank = """
        one

        three
        """;
```

The result is `"one\n\nthree\n"`. The blank line in the middle **still exists**; it contributes one LF. If a blank line in source contains only incidental spaces, those spaces are removed according to text block rules.

A blank-looking line containing a non-whitespace marker, such as `|`, is treated as a content line and can affect the indent threshold. That is why the **character fence** trick should be tested directly rather than guessed.

## 8. Trailing Whitespace: Why You Should Not Type Literal Spaces

Text blocks treat trailing whitespace on each line as incidental, and the compiler strips it. This prevents IDE auto-trimming of trailing spaces from silently altering code, though it creates friction when protocols require trailing spaces.

### 8.1. Preserving spaces with `\s` — preferred when clarity matters

```java
String keep = """
        key:\s\s
        value\t\s
        """;
```

Result:

```java
"key:  \nvalue\t \n"
```

Explanation:

- `\s` produces **one space** `U+0020` during escape translation.
- `\s\s` produces **two spaces** at the end of the `key:` line.
- `\t` produces one tab, and the following `\s` produces one space at the end of the `value` line.
- These escapes are processed **after** incidental stripping, so the spaces are preserved.

**Note:** `\s` in a Java text block is an escape representing a **single space**, distinct from `\\s`, which yields the two runtime characters `\` and `s` (often used for regex whitespace tokens).

### 8.2. Octal space `\040`

Java still supports octal escape `\040` representing space `U+0020`. This is not mandatory; when reading templates, `\s` is usually clearer.

```java
String keep = """
        value\040\040
        """;
```

Value equals `"value  \n"`. Both space characters are created during escape translation, after the compiler strips literal trailing spaces.

**Do not use `\u0020` as a substitute for `\s`.** Java Unicode escapes are processed very early while reading source, prior to text block parsing and incidental whitespace stripping; the resulting space may end up stripped as trailing whitespace.

### 8.3. Intentional character substitution

```java
String keep = """
        x$$
        """.replace('$', ' ');
```

Result is `"x  \n"`. This is useful when a template uses a temporary placeholder symbol to indicate space positions.

**Risk:** If `$` also occurs legitimately in data, `replace('$',' ')` replaces non-placeholder characters as well. Choose a marker guaranteed not to appear in real content, or scope the replacement tightly.

### 8.4. "Character fence" at line ends

```java
String keep = """
        left···|
        right|
        """.replace("|\n", "\n").replace('·', ' ');
```

In this example, `·` is a **real character in the demo source**, not invisible spaces. The exact result is `"left   \nright\n"`.

- `|` keeps the marker inside the content line when the compiler processes trailing whitespace.
- `replace("|\n","\n")` removes the fence immediately before LF.
- `replace('·',' ')` creates the three expected trailing spaces.

As with any marker substitution, ensure the marker never appears in natural data. When only a few spaces are needed, `\s` is easier to read.

## 9. Joining Lines with the `\` Escape

Text blocks support a **backslash immediately before a line terminator** to suppress the newline at that position:

```java
String joined = """
        left\
        right
        """;
```

The result is `"leftright\n"` — **no** space or LF between `left` and `right`. If you want a space between the two words, specify it with a valid content character, e.g., adding `\s` before the continuation after verifying the result.

### 9.1. Distinguishing `\n` from line continuation

| Source | Meaning |
| --- | --- |
| Typing a normal newline inside a text block | Produces one LF in the String after line terminator normalization. |
| `\n` | Java escape producing LF, even on a single source line. |
| `\` immediately before newline | **Deletes** that line terminator, joining content with the next line. |
| `\s` | Produces one space after incidental whitespace removal. |
| `\t` | Produces one tab. |

**Be careful with continuations:** Never leave spaces or characters after the backslash before the newline if you intend a line continuation escape. Whenever a formatter or linter alters lines, re-run tests.

### 9.2. Omitting the final LF via continuation

Besides placing the closing delimiter on the last content line, you can use:

```java
String withoutFinal = """
        red
        green
        blue\
        """;
```

Result is `"red\ngreen\nblue"`. Continuation lets the closing delimiter sit on its own line without emitting a final LF. This is clean when template style requires keeping the delimiter separate while wire formats require no trailing newline.

## 10. Line Endings: CRLF, CR, and LF

A `.java` file on Windows might use CRLF, while on Linux it typically uses LF. Java text blocks **normalize** line terminators inside content to **LF** `\n`, so identical text blocks produce identical Strings across both operating systems.

Example:

```java
String text = """
        red
        green
        """;
```

The expected value is `"red\ngreen\n"` regardless of whether the source file uses CRLF or LF.

**Do not confuse this** with writing files: `Files.writeString(path, text)` writes the exact characters in the String (in the chosen charset); it does not automatically convert LF to CRLF just because it runs on Windows.

When an external system truly requires CRLF, convert **explicitly**:

```java
String crlf = text.replace("\n", "\r\n");
```

This is a snippet inside a method. Use it only when a protocol requires CRLF; do not replace every LF with `System.lineSeparator()` when data requires a stable format, such as tests or byte-level LF protocols.

### 10.1. Using tests to prevent cross-platform bugs

Comparing expected literals with `\n` is more reliable than depending on `System.lineSeparator()` when verifying **text block values**. If a user-facing console or OS-specific file requires a different separator, test the file-output layer separately.

### 10.2. Checking bytes when exactness is mandatory

`String.equals` verifies Java characters. If a file must have exact UTF-8 bytes, check further:

```java
byte[] actualBytes = actual.getBytes(java.nio.charset.StandardCharsets.UTF_8);
byte[] expectedBytes = expected.getBytes(java.nio.charset.StandardCharsets.UTF_8);

if (!java.util.Arrays.equals(actualBytes, expectedBytes)) {
    throw new AssertionError("UTF-8 bytes mismatch");
}
```

This snippet goes inside a method with `String actual, expected`; it is not a standalone file. Note that Unicode can have distinct combining/normalization forms; byte comparison is stricter than visual inspection.

## 11. Tabs and Mixed Indentation

A tab character is **one character in a String**, not 2, 4, or 8 spaces. The text block incidental-indent algorithm counts each whitespace character individually, not by editor display width.

If source has one line starting with four spaces and another starting with one tab (displayed four spaces wide), the algorithm does not treat them as equal indent depth. This causes runtime String indentation shifts even though the lines appear aligned in an IDE.

Example using an escape for an explicit tab:

```java
String tab = """
        A\tB
        """;
```

Result `"A\tB\n"`, `String.length() == 4`. Tests verify an actual tab rather than visual space count.

**Recommendation:** For text block sources, use **one consistent indent character** (typically spaces) and align IDE/formatter settings across the team.

## 12. The `javac -Xlint:text-blocks` Tool

The Java compiler includes a lint category for text blocks:

```bash
javac --release 17 -encoding UTF-8 -Xlint:text-blocks TextBlockWhitespaceLab.java
```

Situations that can trigger warnings:

- **Trailing whitespace will be removed:** A text block line contains trailing spaces/tabs that the compiler will strip.
- **Inconsistent white space indentation:** Indentation mixes spaces/tabs producing inconsistent results.

You can pass `-Werror` in builds to fail compilation on warnings:

```bash
javac --release 17 -encoding UTF-8 \
      -Xlint:text-blocks -Werror TextBlockWhitespaceLab.java
```

**Distinction:** `-Xlint:text-blocks` helps catch certain mistakes. It **does not prove** a template has the exact required spaces, blank lines, and final LF. **An `equals` test suite remains mandatory** for formats with strict contracts.

### 12.1. Intentionally flawed example (to understand warnings)

Suppose the `"hello"` line has three **literal** spaces after the `o` before the line terminator:

```text
String example = """
    hello···
    """;
```

In this display block, `·` is only an illustration symbol showing three spaces, **not real Java source**. If you type three real spaces at the end of a text block line, the compiler strips them and `-Xlint:text-blocks` may warn. The fix is to write `hello\s\s\s` if you need to keep them, rather than disabling IDE trailing-space trimming.

### 12.2. Do not use compiler warnings as an output correctness check

A program can compile with zero warnings yet violate business requirements, for example:
- Missing a blank line;
- Adding a leading space before `Mã:`;
- Dropping the final LF;
- Accidentally joining two lines with a continuation;
- Misplacing `%s`;
- Mixing external CRLF Strings with text block LF Strings.

These defects only surface when comparing actual against expected, so both static diagnostics and runtime assertions are needed.

## 13. `stripIndent()`, `indent()`, `translateEscapes()`: Using Exact Semantics

Text blocks already have indentation and escapes processed by the compiler at compile time. These String methods remain useful for **externally sourced data**, but do not call them redundantly assuming a text block wasn't processed yet.

### 13.1. `String.stripIndent()`

`stripIndent()` removes incidental indentation from a String at runtime, but pay attention to **the final line state**.

Executed checks:

```java
String noFinal = "    red\n      blue".stripIndent();
boolean a = noFinal.equals("red\n  blue");             // true

String withFinal = "    red\n      blue\n".stripIndent();
boolean b = withFinal.equals("    red\n      blue\n"); // true
```

**Important detail:** When the input String **ends with a line terminator**, the trailing empty line can drop the incidental indent threshold to **0**. On current JDKs, `"    red\n      blue\n"` in the example loses no common indentation when calling `stripIndent()`. When there is **no** trailing LF, the common indent of 4 is removed.

Why doesn't this contradict text blocks? The compiler evaluates **text block contents and closing delimiter position** per language rules before creating the String. Never conclude "calling `stripIndent()` on any String with a trailing LF will match what the compiler generates from a source text block with an indented closing delimiter".

**Recommendation:** If data is already a text block literal, do not append `stripIndent()` "just in case". When reading from files, explicitly specify and test both presence and absence of a trailing LF.

### 13.2. `String.indent(int)`

`indent(2)` prepends two spaces to the start of **each line** of a String. It also **adds a trailing LF** even if the input had no final LF:

```java
String added = "A\nB".indent(2);
boolean ok = added.equals("  A\n  B\n"); // true
```

That is why `indent` is not equivalent to merely adding spaces before the two visible lines, especially for protocols forbidding a trailing newline.

`indent(-2)` removes up to two indentation characters at the start of each line; it does not guarantee stripping a specific prefix string. Test the result when tabs are involved.

### 13.3. `String.translateEscapes()`

This method translates escape sequences in **a String containing literal backslashes**:

```java
String encoded = "a\\sb\\n";
String translated = encoded.translateEscapes();

boolean ok = translated.equals("a b\n"); // true
```

In `encoded`, `\\` represents a backslash inside a Java string literal. Hence at runtime it holds characters `a`, `\`, `s`, `b`, `\`, `n`. `translateEscapes()` turns `\s` into a space and `\n` into LF.

**Do not call `translateEscapes()` again on a text block whose escapes were already translated by the compiler**, unless external data carries backslash sequences intentionally meant to be translated. Calling it on JSON/regex/path strings with backslashes can corrupt content if unintended.

### 13.4. `String.formatted(...)`

`String.formatted(Object...)` returns a String with placeholders substituted similarly to `String.format`. It is especially convenient with text blocks:

```java
String result = """
        User: %s
        Score: %d
        """.formatted("Ada", 3);
```

The result is `"User: Ada\nScore: 3\n"` (length 19), verified in the test suite.

If a template needs a **literal percent sign**, `String.format` syntax requires `%%`, e.g., `"90%%"` to produce `"90%"`. If source contains `%s` and provided arguments mismatch the format, a formatting exception can be thrown; test all placeholders you actually use.

## 14. What Makes a Whitespace Test Reliable?

A high-quality test suite checks the following properties:

| Error type | Appropriate assertion |
| --- | --- |
| Extra/missing leading spaces | `assertExact(actual, expected)` or `String.equals` |
| Lost trailing spaces | Expected includes `"x  \n"`, exact match test |
| Confusing tabs with spaces | Expected includes `\t` or check `charAt` |
| Missing final LF | `actual.endsWith("\n")` + `equals` |
| Dropped blank line | `actual.contains("\n\n")` + `equals` |
| Unintended CRLF | Exact String comparison or check `\r` |
| Wrong source line ending normalization | Test on Linux/Windows or CRLF source fixtures |
| Template substituting newline input | Test inputs containing `\n`, apply contract validation/escaping |
| Over-aggressive trimming | Test strings with intentional spaces against expected |
| Unexpected line count | `lines().count()`, checking final newline separately |
| Hidden Unicode mismatch | Compare code points or UTF-8 bytes when needed |
| Source with mixed tabs/spaces | `-Xlint:text-blocks` and code review |

### 14.1. Golden samples and file output checks

If a template generates emails, reports, or files, a strong testing approach is a reviewed **golden string/file**. Avoid constructing `expected` by transforming `actual` itself, which renders the test useless.

**Poor** example:

```java
String expected = actual.stripIndent();
if (actual.stripIndent().equals(expected)) {
    // This test always passes by construction, checking nothing meaningful.
}
```

**Better** example: Write an independent `expected` as in `NoticeTemplateDemo`; verify content, LF, and spaces. If file bytes must be verified, compare UTF-8 bytes against a fixture with controlled line endings.

### 14.2. Do not rely on `println` to inspect final LF

`System.out.println(actual)` **appends a line separator after the string**, so even if `actual` lacks a final LF, the console moves to a new line. If `actual` already has a final LF, `println` can print an extra blank line.

**To verify accurately**, use `actual.endsWith("\n")`, `actual.length()`, and `String.equals`; never rely on terminal observation alone.

## 15. Practical Scenarios and Safety Notes

### 15.1. Sample JSON

Text blocks are well suited for **static** JSON in unit tests:

```java
String json = """
        {
          "name": "Ada",
          "active": true
        }
        """;
```

`"` characters inside JSON need not be escaped as in ordinary literals. However, text blocks **do not validate JSON** and do not escape runtime data strings. When building JSON from external input, use a standard JSON serializer/library rather than interpolating directly with `.formatted`.

### 15.2. Multi-line SQL

```java
String sql = """
        SELECT id, name
        FROM customer
        WHERE status = ?
        ORDER BY id
        """;
```

This string is easy to read, yet still requires `PreparedStatement` to bind values. **Never interpolate user input directly with `formatted` into SQL**, because text blocks provide zero protection against SQL injection.

### 15.3. HTML/email templates

Multi-line HTML or email templates may require **trailing spaces, blank lines, and protocol-specific line endings**. For HTML, escape input data according to context; for protocols requiring CRLF, convert line endings explicitly on output. Text blocks improve source readability, not validation, sanitization, or encoding.

### 15.4. Markdown example

Markdown has specific rules for trailing spaces: two trailing spaces on a line are sometimes used for a hard line break. In a text block, two literal trailing spaces can be stripped by the compiler. If keeping them is mandatory, use `\s\s` and add an assertion:

```java
String markdown = """
        line one\s\s
        line two
        """;

boolean ok = markdown.equals("line one  \nline two\n");
```

This is a snippet inside a method; `ok = true`. **Do not** replace `\s\s` by typing two invisible spaces at the end of a Java source line.

### 15.5. Templates using backslashes

Some text like Windows paths or regular expressions requires literal backslashes. Text blocks still apply **Java escape sequences**, so a regex containing `\d` cannot be placed as an invalid Java escape; use `\\d` to get a backslash at runtime, or design escaping appropriate for the target format.

**Do not confuse text blocks with raw string literals.** Text blocks reduce escaping for quotes and newlines, **without disabling Java escape rules**.

## 16. Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Putting content right after opening `"""` | Grammar requires a line terminator after the opening delimiter | Move content to the next line |
| Assuming text blocks "copy every space verbatim" | Compiler strips incidental indentation/trailing spaces | Write an independent expected string and check `equals` |
| Counting spaces in the editor instead of runtime | Tabs have variable display widths | Use `visible()`, `charAt`, `-Xlint:text-blocks` |
| Moving the closing delimiter without testing | Can change common indent or final LF | Re-run whitespace tests |
| Treating the final LF as insignificant | Exact files/protocols distinguish it | Test `endsWith("\n")` and expected string |
| Typing two literal spaces at line end | Compiler may strip them | Use `\s\s` or `\040\040` |
| Using `\u0020` to keep trailing spaces | Unicode escapes are processed before stripping | Use `\s` |
| Using `\` continuation and expecting an LF | Continuation removes the newline | Test exact expected string |
| Calling `stripIndent` on every String | Can alter intentional data, behaves differently on final LF | Call only when contract requires it |
| Calling `stripTrailing` to drop final LF | Can also strip intentional trailing content spaces | Use closing delimiter placement or continuation |
| Using `String.lines().count()` to check final LF | Does not emit an extra empty line from terminal LF | Use `endsWith` |
| Comparing Strings with `==` | Checks identity, not content | Use `equals` |
| Visually inspecting `println` for spaces | Terminal hides spaces/tabs; `println` adds newline | Use assertions and visible diagnostics |
| Using `String.formatted` directly for SQL input | Does not escape or bind parameters | Use `PreparedStatement` |
| Using text blocks for unescaped dynamic JSON | Does not serialize JSON safely | Use a JSON library |
| Forgetting source encoding | Non-ASCII characters can corrupt during compile/build | Use UTF-8 and `-encoding UTF-8` |
| Trusting `-Xlint:text-blocks` to catch every bug | Linter only catches certain lexical issues | Add exact-match unit tests |

## 17. Exercises with Solutions

### Exercise 1 — Final LF

```java
String a = """
        one
        two
        """;

String b = """
        one
        two""";
```

Are the two Strings equal?

**Answer:** No. `a` equals `"one\ntwo\n"`, `b` equals `"one\ntwo"`. They differ by one trailing LF.

### Exercise 2 — Common indent

```java
String s = """
        A
          B
        """;
```

What is the resulting String?

**Answer:** `"A\n  B\n"`. Common indent shared by content and closing delimiter is stripped; the two extra spaces before `B` are kept.

### Exercise 3 — Keeping three trailing spaces

You need `"X   \n"` as output, but your editor strips trailing spaces. How do you write the text block?

**Answer:**

```java
String s = """
        X\s\s\s
        """;
```

`\s` translates to a space after stripping, preserving all three spaces.

### Exercise 4 — Blank lines

```java
String s = """
        one

        two
        """;
```

How many LFs are in the result?

**Answer:** **Three**: after `one`, after the blank line, and after `two`. The String is `"one\n\ntwo\n"`.

### Exercise 5 — Avoiding a newline between two words

```java
String s = """
        left\
        right
        """;
```

**Answer:** `"leftright\n"`. Continuation suppresses the LF between the two source lines.

### Exercise 6 — LF or CRLF?

A source file uses CRLF on Windows. Does the resulting text block use LF or CRLF?

**Answer:** The compiler normalizes text block line terminators to **LF**, rather than preserving CRLF from source. If a protocol requires CRLF, convert explicitly when writing output.

### Exercise 7 — Tabs

```java
String s = """
        X\tY
        """;
```

What is `s.length()`?

**Answer:** **4**: `X`, tab, `Y`, LF. A tab is a single character, not multiple spaces.

### Exercise 8 — `stripIndent` with a final LF

Do `"    red\n      blue".stripIndent()` and `"    red\n      blue\n".stripIndent()` produce the same output?

**Answer:** No. The first becomes `"red\n  blue"`, while the second in this example retains `"    red\n      blue\n"` because the trailing LF leaves a final empty line affecting incidental indent. Never call `stripIndent` blindly without knowing the input.

### Exercise 9 — `String.lines()`

Is `"A\nB\n".lines().count()` 2 or 3?

**Answer:** **2**. There is no extra empty line just for a terminal LF. `split("\n", -1)` does keep the trailing empty element and yields three elements.

### Exercise 10 — Substituting values into a template

A `%s` placeholder receives `"line 1\nline 2"`. Does the output keep the same line count?

**Answer:** No. A value containing LF adds lines; if line layout must remain fixed, validate or escape inputs before calling `formatted`.

### Exercise 11 — Testing

Why is `actual.equals(actual.stripIndent())` a poor test of an expected template?

**Answer:** It merely compares a variant of `actual` against `actual` itself, without verifying which exact lines should appear. Use an independent `expected` or normalized fixture.

### Exercise 12 — Trailing spaces and Markdown

You want a Markdown line ending with two spaces for a hard break. If you type two literal spaces before the newline in a text block, are they guaranteed to be kept?

**Answer:** No. Use `\s\s` and assert `"line  \n"`.

### Exercise 13 — Literal `%` sign

If a text block passed to `formatted(...)` contains `90%`, what must change?

**Answer:** Use `90%%` in the format string to output literal `90%`, because `%` is a format specifier character. If no placeholders are needed, there is no need to call `formatted`.

### Exercise 14 — Output file bytes

Two strings render identically, yet one uses CRLF and one uses LF. Does `println` help verify at the byte level?

**Answer:** No. Use `String.equals` to distinguish characters and compare `getBytes(StandardCharsets.UTF_8)` when the contract is byte-level; verify encoding and line endings.

### Exercise 15 — Investigating failures after autoformatting

After the IDE autoformats the closing delimiter, `actual.equals(expected)` fails. Should you delete the test because it was "just formatting"?

**Answer:** No. For text blocks, changing delimiter indentation or placement **can change the actual runtime String**. Read the visible diagnostic, determine the common indent, and fix the source—or update `expected` **only if the output requirement intentionally changed**.

## 18. Workflow for Completing the Exercise

1. Choose a text template with a **clear contract**: content lines, leading/trailing space counts, blank lines, and final newline.
2. Write `expected` using explicit `\n` literals and spaces or an independent byte fixture.
3. Write the text block, positioning the closing delimiter per the planned incidental indent.
4. Use `\s` when trailing spaces must be kept; use line continuations when lines must be joined.
5. Use `formatted` only for variable substitution; explicitly decide whether inputs may contain newlines.
6. Write `actual.equals(expected)` and a helper rendering spaces/tabs/LF on failure.
7. Test with and without final LF, blank lines, and tabs; check `String.length()` as a secondary diagnostic.
8. Compile with `javac --release 17 -encoding UTF-8 -Xlint:text-blocks`.
9. Run `NoticeTemplateDemo` and `TextBlockWhitespaceLab`; verify exact stdout and exit status.
10. For real files, verify UTF-8 bytes/CRLF if required by protocol.
11. For JSON/SQL/HTML, apply format-appropriate serializers, parameter binding, and escaping.
12. Add assertions to CI so source formatting changes cannot silently alter output.

## 19. Current Official References

1. [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): text blocks finalized in Java 15, whitespace/escape sequence processing pipeline, and language design.
2. [Oracle Java SE 25 — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/25/text-blocks/index.html): syntax, delimiters, final LF, incidental/trailing whitespace, `\s`, line continuation, tabs, `-Xlint:text-blocks`, and style guidance.
3. [Java SE 25 — JLS §3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): formal pipeline **normalize line terminators → strip incidental whitespace → translate escapes**.
4. [Java SE 25 — JLS §3.10.7 Escape Sequences](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.7): `\s`, `\t`, `\n`, octal escapes, and continuation.
5. [Java SE 25 — String API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `equals`, `formatted`, `stripIndent`, `translateEscapes`, `indent`, `lines`, and `split`.
6. [Java SE 25 — javac tool](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release 17`, `-encoding UTF-8`, `-Xlint:text-blocks`, and `-Werror`.
7. [Oracle Java SE 25 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-summary.html): confirms text blocks finalized in Java 15 and previewed in Java 14 historically.
8. [Java SE 25 — StandardCharsets.UTF_8](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html#UTF_8): encoding Strings to bytes when golden files have byte-level contracts.

**Final takeaway:** A text block is a **multi-line String with well-defined whitespace rules**, not an unconditional raw string. The compiler can strip **common indent and trailing spaces**, preserve **essential indentation**, normalize source CRLF to LF, and translate `\s`/`\` at the final step. Whenever a text template has strict whitespace requirements, write an **independent expected string**, test **`equals`**, verify **final LF**, **blank lines**, and **trailing spaces**, enable `-Xlint:text-blocks`, and run tests on Java 17+ in CI.