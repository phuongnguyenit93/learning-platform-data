# Line Continuation Escape: Using `\` to Suppress Newlines in Java Text Blocks (Java 15+)

## 1. The Problem: Wanting Line Breaks in Source Code, Not in the `String`

A **text block** lets you write multiline strings in a readable way:

```java
String ordinary = """
        alpha
        beta
        """;
```

The value of `ordinary` is `"alpha\nbeta\n"`: there is a newline character between `alpha` and `beta`, as well as a trailing newline. This is right when you want to represent actual multiple lines. However, sometimes you only want to **wrap lines in *source code*** for readability while keeping **the `String` value continuous**, such as a long command string, a single-line message, or a long query segment.

Java supports the **line continuation escape**: place **a single backslash `\` immediately before the source line terminator**. The **backslash + line terminator** pair is processed into **zero characters** in the `String` value:

```java
String joined = """
        alpha\
        beta
        """;
```

The value of `joined` is `"alphabeta\n"`, with **no `\n` between the two words**. The `beta` line still keeps its trailing `\n` because the closing text block delimiter is on its own line.

If you want a space between the two words, explicitly place a space **before the backslash**:

```java
String withSpace = """
        alpha \
        beta
        """;
```

The value is `"alpha beta\n"`. This is an important distinction: **the line continuation escape does not insert a space automatically**. It only suppresses the line break at the exact boundary where the escape is placed. Whether whitespace exists depends on the content on either side and whitespace processing.

> **Applicable versions:** Text blocks were standardized in **Java 15**, following preview stages in Java 13 and 14 ([JEP 378](https://openjdk.org/jeps/378)). The line continuation escape `\` + source line terminator is official syntax in Java 15+; `--enable-preview` is not needed. Examples in this lesson use Java 17+ and remain valid in modern JDKs.

## 2. Exact Syntax of the Line Continuation Escape

In the Java specification, the escape is written as:

```text
\ LineTerminator
```

This is a **grammar notation**, not a string consisting of a backslash, a space, and the word `LineTerminator`. Practically, it means a single `\` **immediately adjacent** to a physical line terminator inside the body of a text block. The line terminator may be LF, CR, or CRLF in the source file; before processing escapes, the text block normalizes line terminators according to language rules.

**Three distinct examples:**

```java
String a = """
        A
        B""";              // "A\nB"

String b = """
        A\
        B""";              // "AB"

String c = """
        A \
        B""";              // "A B"
```

The comments above describe the **`String` value**, not quoted text printed to a console. The trailing `\` on the line in `b`/`c` is part of the escape syntax; it **does not remain in the data**.

### Conditions Required for the Escape to Work

1. The escape must be **inside the text block content**. A text block opens with `"""`, and the opening delimiter must be followed by a line terminator before the content.
2. The `\` of a line continuation escape must appear **immediately before the source line terminator**. If an editor inserts a space or tab **after** the backslash, it is no longer a valid line continuation escape and usually causes a compile-time error.
3. **One escape removes one line break.** Do not think of it as an operation that deletes every remaining `\n` in the text block.
4. If you want to join two segments **without whitespace**, place `\` right after the last character of the preceding line. If you want whitespace, intentionally place a space before the escape, or use `\s` when exact preservation is required.
5. Do not write `\\` expecting it to have the same effect. `\\` is **an escape for a literal backslash in the data**; it does not suppress a line break.
6. Text block indentation still goes through *incidental indentation* removal; do not assume that spaces used to align source code at the start of the next line always become spaces in the `String`.

## 3. Processing Mechanism: Why Does `\` Make the Newline Disappear?

Java processes a text block in the following high-level order:

1. **Normalize line terminators:** source line endings are represented as LF (`\n`).
2. **Strip incidental white space:** common indentation and unintentional trailing whitespace are removed per text block rules, similar to `String.stripIndent()`.
3. **Translate escapes:** escapes such as `\n`, `\t`, `\s`, `\\`, and the `\` escape right before a line terminator are processed, similar to `String.translateEscapes()`.

In **the third step**, the `\` + line terminator escape is replaced by the **empty string**. Therefore, neither `\n` nor a `\` character is added to the value.

Consider this string:

```java
String message = """
        Xin chào, \
        bạn đang học Java.
        """;
```

- The space after the comma at the end of the first line **is preserved** because the `\` escape follows it.
- The `\` combined with the newline character **produces no characters in the result**.
- The common indentation before `bạn` is stripped according to text block rules.
- The closing delimiter on its own line still preserves `\n` after the final period.

The final value is `"Xin chào, bạn đang học Java.\n"`, not `"Xin chào, \nbạn đang học Java.\n"` and not `"Xin chào,bạn đang học Java.\n"`.

**Note on source files:** An editor may save source lines using CRLF on Windows, or LF on Linux or macOS. Normalizing before translating escapes keeps line-continuation behavior consistent. Avoid relying on the development machine's line-ending format to guess the runtime string.

## 4. Complete Java 17+ Example and Verified Output

Create the file **`LineContinuationDemo.java`**:

```java
public class LineContinuationDemo {
    static void expect(String actual, String expected, String label) {
        if (!actual.equals(expected)) {
            throw new AssertionError(label + ": "
                    + actual.replace("\n", "\\n"));
        }
    }

    public static void main(String[] args) {
        // No escape: keeps actual newlines between lines.
        String normal = """
                alpha
                beta
                """;

        // Line continuation escape: omits newline between alpha and beta.
        String joined = """
                alpha\
                beta
                """;

        // Preserves one space before the escape.
        String joinedWithSpace = """
                alpha \
                beta
                """;

        // Multiline in source, single line in result.
        String request = """
                GET /rooms?\
                city=HCM&\
                available=true""";

        // Two ways to control the trailing newline.
        String withFinalNewline = """
                A\
                B
                """;
        String withoutFinalNewline = """
                A\
                B""";

        // \s preserves two spaces before the join point.
        String preservedSpaces = """
                X\s\s\
                Y""";

        // \n is an escape producing a newline, opposite of line continuation.
        String explicitNewline = """
                alpha\nbeta""";

        // \\ produces a literal backslash, not a line continuation.
        String literalBackslash = """
                C:\\temp\\notes.txt""";

        // Combined: join the first line for SQL readability.
        String sql = """
                SELECT id, \
                title
                FROM lessons
                WHERE active = ?
                """;

        expect(normal, "alpha\nbeta\n", "normal");
        expect(joined, "alphabeta\n", "joined");
        expect(joinedWithSpace, "alpha beta\n", "joinedWithSpace");
        expect(request, "GET /rooms?city=HCM&available=true", "request");
        expect(withFinalNewline, "AB\n", "withFinalNewline");
        expect(withoutFinalNewline, "AB", "withoutFinalNewline");
        expect(preservedSpaces, "X  Y", "preservedSpaces");
        expect(explicitNewline, "alpha\nbeta", "explicitNewline");
        expect(literalBackslash, "C:\\temp\\notes.txt", "literalBackslash");
        expect(sql,
               "SELECT id, title\nFROM lessons\nWHERE active = ?\n",
               "sql");

        System.out.println("normal=" + normal.replace("\n", "\\n"));
        System.out.println("joined=" + joined.replace("\n", "\\n"));
        System.out.println("withSpace=" + joinedWithSpace.replace("\n", "\\n"));
        System.out.println("request=" + request);
        System.out.println("finalNewline=" + withFinalNewline.endsWith("\n"));
        System.out.println("inlineCloseNewline="
                + withoutFinalNewline.endsWith("\n"));
        System.out.println("spacesLength=" + preservedSpaces.length());
        System.out.println("explicitNewline="
                + explicitNewline.replace("\n", "\\n"));
        System.out.println("path=" + literalBackslash);
        System.out.println("sql=" + sql.replace("\n", "\\n"));
    }
}
```

**Compile and run:**

```bash
javac --release 17 -encoding UTF-8 LineContinuationDemo.java
java LineContinuationDemo
```

JDK 17+ supports all the syntax used. No preview flags are needed. The `expect(...)` check throws `AssertionError` if the actual string does not equal the expected string, so the code verifies **actual values**, not just console output.

**Exact standard output:**

```text
normal=alpha\nbeta\n
joined=alphabeta\n
withSpace=alpha beta\n
request=GET /rooms?city=HCM&available=true
finalNewline=true
inlineCloseNewline=false
spacesLength=4
explicitNewline=alpha\nbeta
path=C:\temp\notes.txt
sql=SELECT id, title\nFROM lessons\nWHERE active = ?\n
```

**How to read the output:** In the lines labeled `normal`, `joined`, `withSpace`, `explicitNewline`, and `sql`, the program uses `replace("\n", "\\n")` to display **the two characters `\` and `n`** in place of every real newline. This lets the console distinguish line boundaries without guessing from visual line breaks.

### 4.1. `normal` and `joined`

- `normal` has the value `"alpha\nbeta\n"`. Two source lines become two data lines.
- `joined` has the value `"alphabeta\n"`. The line continuation escape removes only the `\n` between `alpha` and `beta`, while keeping the final `\n` due to how the text block is closed.
- `joinedWithSpace` has the value `"alpha beta\n"`; the space is written **before** the escape and therefore still appears in the data.

### 4.2. `request`: Multiple Source Lines into One Data Line

```java
String request = """
        GET /rooms?\
        city=HCM&\
        available=true""";
```

The result is `"GET /rooms?city=HCM&available=true"`. There are **two** line continuation escapes, so neither source line break produces a newline in the `String`. Closing immediately after `true` avoids a trailing newline.

This is only an example of **text string syntax**, not a safe URL builder. For queries containing user data, proper URL encoding and dedicated APIs are required; never concatenate untrusted input directly just because text blocks allow line continuation.

### 4.3. `withFinalNewline` and `withoutFinalNewline`

Both values start with `"AB"` but end differently:

```java
String withFinalNewline = """
        A\
        B
        """;

String withoutFinalNewline = """
        A\
        B""";
```

- The first is `"AB\n"`.
- The second is `"AB"`.

Both **the position of the closing delimiter** and any escapes placed before it matter. If you want to omit the trailing newline **while still keeping the closing delimiter on its own line**, you can place `\` right at the end of the last content line:

```java
String noEndNewline = """
        A\
        B\
        """;
```

The value is `"AB"`. The escape on the `B` line removes the newline leading to the closing delimiter line. This lets you keep the closing delimiter cleanly aligned without appending a trailing `\n`. This is a **valid pattern in Java 15+**, and avoids calling `strip()`/`stripTrailing()` which might alter other characters in the data.

### 4.4. Special Whitespace: `\s` and Spaces Before `\`

In `preservedSpaces`:

```java
String preservedSpaces = """
        X\s\s\
        Y""";
```

`\s` translates to one space. Two `\s` together create two spaces. The line continuation escape immediately after the two `\s` removes the newline, so the value is `"X  Y"`, with length **4**.

`\s` is useful when you need to represent trailing spaces accurately at the end of a segment, because Java translates escapes **after** stripping trailing incidental whitespace. Avoid leaving "invisible" spaces at the end of source lines expecting editors or code formatters to always preserve them.

### 4.5. `explicitNewline`, `literalBackslash`, and `sql`

- `explicitNewline` uses `\n`, so it **adds** a newline to the string; its meaning is the opposite of `\` + line terminator, which **removes** a newline at that boundary.
- `literalBackslash` uses `\\` to produce a single backslash character in the path `C:\temp\notes.txt`. There is no line continuation escape here.
- `sql` joins the source line `SELECT id,` with `title` using an escape, while preserving newlines between the other SQL clauses. `sql` still has a trailing `\n` because the closing delimiter is on its own line.

## 5. Distinguishing Four Easily Confused Mechanisms

| In Java code | Resulting `String` value | Purpose |
| --- | --- | --- |
| Direct line break inside a text block, **without `\`** | Contains `\n` | Write genuinely multiline text |
| Sequence `\n` | Contains **one** newline at the exact escape position | Explicitly create a newline character |
| A `\` **immediately before a source line terminator** | **Contains zero characters** for this escape pair | Split source across multiple lines without splitting data |
| Sequence `\\` | Contains one backslash `\` | Represent paths, regex, or text containing backslashes |
| Sequence `\s` | Contains one ASCII space | Preserve whitespace explicitly |

In particular, **`\n` is a backslash followed by the letter `n`**, not a backslash before a source line terminator. They are **two different escapes**:

```java
String keepBreak = """
        A\nB""";       // Value "A\nB".

String suppressBreak = """
        A\
        B""";         // Value "AB".
```

Merely seeing "there is a `\`" is not enough to predict the result. You must look at **the character immediately following the backslash**.

### Can Line Continuation Escapes Be Used in Ordinary `"..."` Literals?

**No.** Under the current Java Language Specification, `\` + line terminator is an escape allowed only inside **text blocks**; traditional `"..."` string literals and `'...'` character literals do not allow a physical line terminator inside them, even in that escaped form.

To split a traditional `String` literal across multiple source lines, concatenate separate literals:

```java
String oldStyle = "Một phần dài " +
        "và phần tiếp theo";
```

In Java 15+, if it improves readability, a text block with a line continuation escape can express the same result:

```java
String newStyle = """
        Một phần dài \
        và phần tiếp theo""";
```

Both produce `"Một phần dài và phần tiếp theo"`. A text block is **not** a mechanism that allows writing a traditional `"..."` literal across multiple source lines.

## 6. Indentation and Whitespace When Joining Lines

Text blocks do not copy every whitespace character verbatim from the source file. In Java, line terminators are normalized, **incidental indentation** is stripped, and only then are escapes decoded.

Example:

```java
static String buildLabel() {
    return """
            ID:\
            BK-42""";
}
```

The value is `"ID:BK-42"`, with no indentation spaces before `BK-42`. Leading spaces on lines used for source code layout have been removed.

If you want `"ID: BK-42"`:

```java
static String buildLabel() {
    return """
            ID: \
            BK-42""";
}
```

The difference is **the space after the colon and before `\`**, not the number of spaces used to align `BK-42` in source code.

### Formatting Changes That Can Alter the String

1. **Moving the closing `"""`:** can change the amount of indentation stripped and whether there is a trailing newline.
2. **Adding/removing whitespace right before the backslash:** can change the data because the escape does not add a space by itself.
3. **Adding whitespace after the backslash:** causes the backslash to **no longer sit immediately before the line terminator**, potentially causing an escape/compile error; avoid automatic formatters doing this.
4. **Converting from CRLF to LF in source:** does not change the meaning of a syntactically valid line continuation escape; line terminators are normalized before the decoding step.
5. **Putting a blank line between two parts:** the escape removes only one line terminator, so additional newlines may remain.
6. **Mixing tabs and spaces:** visual indentation in an editor may differ from actual character counts; keep style consistent and verify the string if layout needs to be exact.

Example with a remaining blank line:

```java
String withBlank = """
        one\

        two""";
```

The value is `"one\ntwo"`. The escape after `one` removes **one** newline, but the subsequent blank line still produces a newline. It does not collapse all consecutive lines into a single line.

## 7. When Should You Use the Line Continuation Escape?

**Use it** when you want multiline source layout while keeping the target data on a single line at specific points:

- A **long descriptive sentence** that needs source wrapping for code review without introducing `\n` into UI output or APIs.
- A long **query string** or command text whose string value must not contain newlines (handle encoding and security separately).
- A long **SQL** statement or DSL snippet, when a specific newline boundary must disappear from the `String` value. Use only when it does not alter target syntax.
- **Suppressing a trailing newline** in a text block whose closing delimiter is on its own line.
- A string containing both **real lines** and **source-formatting-only line breaks**, where you place escapes at the exact boundaries to join.

**No need to use it** when the content is naturally multiline: emails, CSV/TSV, text tables, HTML, or SQL usually benefit from keeping line breaks for easy inspection. A text block **without `\` continuations** already eliminates most manual `\n` concatenation.

**Avoid overuse**: placing `\` at the end of nearly every line can make the runtime value hard to predict. For a short string, a `"..."` literal may be clearer; when data has many dynamically constructed parts, consider `StringBuilder`, `String.join`, or a dedicated API.

### What This Escape Does Not Do

- **Not interpolation:** `"""` does not substitute variables or format placeholders automatically.
- **Does not make JSON/SQL/HTML valid:** Java only processes a text block as a `String`, without parsing embedded format syntax.
- **Does not prevent SQL injection:** dynamic values should be bound via `PreparedStatement`, never concatenated directly from untrusted input.
- **Does not create new lines:** if you want an actual newline, omit the line continuation escape at that boundary, or insert `\n` explicitly.
- **Does not remove content outside the boundary:** it is not equivalent to `replace("\n", "")`, which deletes every newline across the entire string.

## 8. Comparison with `replace`, `strip`, and Other String APIs

Suppose a text block contains two parts:

```java
String input = """
        first
        second
        """;
```

Different techniques have different effects:

| Technique | Effect |
| --- | --- |
| Placing `\` before a source line terminator | Removes **that exact newline boundary** when compiling the literal |
| `input.replace("\n", "")` | Removes **every LF character** in the runtime string, including newlines that should stay |
| `input.stripTrailing()` | Removes trailing whitespace characters at the end of the string per API rules, **not just** a single newline |
| `input.strip()` | Removes both leading and trailing whitespace, potentially altering meaningful data |
| `String.join(" ", parts)` | Joins parts with a specified delimiter; suitable when you have a list of components |

**Why distinguish them?** If the requirement is only "no newline between `first` and `second`", the line continuation escape expresses that intent directly at the literal site; `replace("\n", "")` might also strip a trailing newline or unrelated newlines elsewhere. If the goal is solely to omit a trailing newline, placing the closing delimiter appropriately or using `\` on the last line is usually more accurate than `stripTrailing()`, which also removes meaningful trailing spaces.

Also distinguish **timing**: text block escapes are processed when Java compiles the literal; `replace`/`strip` process a `String` value at runtime. For dynamically built text, literal escapes have no effect on lines added afterward.

## 9. Testing to Refactor Without Changing Data

When migrating `+`-concatenated strings to text blocks + line continuation escapes, verify the **final value**, not just the visual appearance of source code.

Example:

```java
// Illustrative snippet placed inside a method body.
String oldValue = "Hello, " +
        "Java developer!";

String newValue = """
        Hello, \
        Java developer!""";

if (!oldValue.equals(newValue)) {
    throw new AssertionError("New string differs from old string");
}
```

Both strings are `"Hello, Java developer!"`. The space is preserved before the escape. If someone accidentally changes it to `Hello,\` without a space, the result becomes `"Hello,Java developer!"` and the comparison catches the regression.

**Test checklist:**

1. **Joined result:** `String.equals` against the expected value, including spaces between parts.
2. **Actual newline count:** check with `contains("\n")`, `lines()`, or visibly render escapes using `replace("\n", "\\n")`.
3. **Trailing newline:** check with `endsWith("\n")`; do not treat a closing delimiter on its own line as insignificant.
4. **Whitespace:** check `length` and line contents when spaces matter.
5. **Paths/regex:** verify literal backslash characters so `\\` is not confused with line continuation.
6. **Compiler targets:** compile with `javac --release 17` (or appropriate version, at least Java 15) to verify standard text block syntax.
7. **Target format:** if used for SQL/JSON, verify parsing/execution with test data and escaping/binding requirements.
8. **Source formatter compatibility:** after a formatter runs, recompile and retest if it might modify line endings or whitespace.
9. **Readable test failures:** display newlines as `\\n` in assertion messages so you can see which newlines were removed and which remain.

## 10. Common Mistakes

| Mistake / confusion | Consequence | How to fix |
| --- | --- | --- |
| Thinking text blocks automatically drop newlines between lines | The actual string still has `\n` | Place `\` immediately before the line terminators to join |
| Using `\n` when the goal is to suppress a newline | `\n` **creates** a newline | Use `\` + line terminator |
| Putting two characters `\\` before a line break | `\\` produces a literal backslash, not a line continuation | Distinguish `\\` from a single trailing `\` |
| Typing a space after the backslash | The escape is no longer immediately before the line terminator, likely causing a compile error | Make the backslash the very last character on the source line |
| Removing the space before the backslash | `alpha beta` becomes `alphabeta` | Decide explicitly which whitespace to keep |
| Expecting next-line indentation to create a space | Incidental indent may be stripped | Put a space before the escape or use `\s` |
| Not checking the closing delimiter | Trailing newline may be extra or missing | Close on the last content line, or use a line-end escape on the last line |
| Assuming one escape removes all blank lines | Only one line terminator is removed | Check each boundary; keep meaningful newlines |
| Using `replace("\n", "")` when only one boundary should be joined | May delete needed newlines too | Use the escape at the exact boundary |
| Writing `\` + line terminator in a regular `"..."` literal | Invalid in ordinary string literals | Use a text block or concatenate multiple literals |
| Thinking text blocks are raw strings | Backslashes still trigger Java escapes | Use `\\` for a literal backslash |
| Not testing actual characters | Hard to spot missing spaces/newlines | Use `String.equals` and print `\\n` when debugging |

## 11. Short Exercises with Answers

### Exercise 1. Predict the value

```java
String s = """
        Java\
        17""";
```

**Answer:** `"Java17"`. Line continuation escapes do not add spaces automatically.

### Exercise 2. Preserve one space

```java
String s = """
        Java \
        17""";
```

**Answer:** `"Java 17"`. The space immediately before the backslash is preserved.

### Exercise 3. Distinguish the trailing newline

```java
String a = """
        A\
        B
        """;
String b = """
        A\
        B\
        """;
```

**Answer:** `a` is `"AB\n"`, while `b` is `"AB"`. The `\` after `B` removes the newline before the closing delimiter line.

### Exercise 4. How do `\n` and the line continuation escape differ?

**Answer:** `\n` is two characters in source code translated by Java into **one newline in the string**. A `\` immediately before a source line terminator is translated into **zero characters**, thus **suppressing** that source newline.

### Exercise 5. Can this escape be used inside an ordinary `"abc..."` literal?

**Answer:** No. Traditional string literals cannot contain physical line terminators; to span multiple source lines, concatenate literals or use a Java 15+ text block.

### Exercise 6. Is calling `stripTrailing()` completely equivalent to using `\` to drop the trailing newline?

**Answer:** No. `stripTrailing()` removes all trailing whitespace according to its rules, which may include multiple spaces, tabs, and newlines. A line continuation escape removes only the specific escape backslash + line terminator where it is placed.

## 12. Official Documentation

- [OpenJDK — JEP 378: Text Blocks](https://openjdk.org/jeps/378): text blocks as standard syntax in Java 15+, including line continuation escapes and `\s`.
- [Oracle — Programmer's Guide to Text Blocks (Java 17)](https://docs.oracle.com/en/java/javase/17/text-blocks/index.html): the *New Escape Sequences* section explains `\` + line terminator escapes, whitespace, and layout.
- [Java Language Specification, §3.10.6 — Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): rules for line ending normalization, indentation stripping, and escape translation.
- [Java Language Specification, §3.10.7 — Escape Sequences](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.7): line continuation escape produces **zero characters** in the result, and is valid only in text blocks.

**Remember:** `\` immediately before a line break in a **Java 15+ text block** is the intentional way to **break lines in source code without adding a newline to the `String`**. It does not create spaces automatically and does not remove all newlines; always check indentation, whitespace before the backslash, the final closing delimiter, and the actual string value.
