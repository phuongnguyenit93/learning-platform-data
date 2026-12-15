# Normalizing Newline Characters in Text Blocks (Java)

> **Scope:** This lesson belongs to **Java 14 → Text Whitespace**, but presents only rules that still apply to current Java. Text blocks were previewed in Java 13/14 and became a **standard feature in Java 15** (JEP 378). Examples use **Java 17+** and **do not require `--enable-preview`**. The focus is **normalizing CR/CRLF to LF in text block content**, the compiler's processing order, interaction with escape sequences, and how to inspect actual bytes/characters.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish the line terminators **LF**, **CR**, and the **CRLF** pair according to the Java Language Specification (JLS).
2. Explain why text block content has LF line endings at runtime even when the `.java` file is saved with Windows CRLF or CR-only line endings.
3. State the exact **three transformations in order** that the compiler applies to a text block: **normalize line terminators → strip incidental white space → interpret escape sequences**.
4. Understand why a `\r` escape inside a text block can still produce a CR character at runtime even though physical line breaks have been normalized to LF.
5. Determine when a text block **does or does not have a trailing LF** from the position of the closing `"""`; use the `\` line-continuation escape when you want to remove a newline.
6. Write a program to inspect characters accurately, avoiding reliance on how a terminal displays them or the operating system's default line ending.
7. Properly handle data that requires CRLF (for example, a protocol format) and data that requires LF, without confusing **compile-time** normalization with normalization **when writing files or sending over a network**.

## 2. Three Line-Ending Forms to Distinguish

In Java source code, JLS §3.4 defines a line terminator as one of the following three forms:

| Name | Character | Unicode/ASCII Value | Escape Form in Java String | Common Usage |
| --- | --- | --- | --- | --- |
| **LF** (line feed) | One newline character | `U+000A`, hex `0A` | `"\n"` | Many files on modern Unix/Linux/macOS |
| **CR** (carriage return) | One return-to-start-of-line character | `U+000D`, hex `0D` | `"\r"` | Some legacy files/formats |
| **CRLF** | Two consecutive characters: CR then LF | `U+000D U+000A`, hex `0D 0A` | `"\r\n"` | Files and protocols using the CRLF convention |

Note that **CRLF consists of two characters** at the `String`/byte level, but is recognized by the JLS as **a single line terminator** when parsing source code. In an ordinary `String`:

- `"A\nB"` contains one LF between A and B.
- `"A\rB"` contains one CR between A and B.
- `"A\r\nB"` contains two consecutive control characters, CR then LF.

**There is no rule that every `String` in Java automatically converts CRLF to LF.** The normalization studied here is a transformation specific to **the content of a text block** at compile time. Ordinary strings, data read from files, data received over a network, or strings concatenated at runtime can contain CR, LF, or CRLF depending on the source.

The JLS uses only **ASCII CR and LF** in this normalization rule. Other Unicode characters, such as **LINE SEPARATOR U+2028** or **PARAGRAPH SEPARATOR U+2029**, are not automatically replaced with LF by the text block CR/CRLF normalization rule.

## 3. A Text Block Is a `String` with Special Processing Steps

A text block is opened and closed with three double-quote characters:

```java
String message = """
        First
        Second
        """;
```

This is an **expression of type `String`**, not a collection of lines or a new string type. According to JLS §3.10.6, the opening delimiter is:

- Three `"""` characters;
- Optionally followed by a valid amount of white space;
- **Required to end with a line terminator** before the content begins.

Therefore:

```java
// CORRECT: the opening delimiter is followed by a newline.
String correct = """
        Hello
        """;
```

By contrast:

```java
// INTENTIONALLY INVALID: the opening delimiter is not followed by a line terminator.
String incorrect = """Hello""";
```

The statement is invalid not because `"Hello"` cannot be a String, but because the **text block opening delimiter** syntax requires a line terminator.

**The newline immediately after the opening delimiter is only part of the delimiter and is not included at the start of the String value.** The value of `correct` is `"Hello\n"`, not `"\nHello\n"`, when the closing delimiter is written on its own line as in the example.

## 4. The Most Important Rule: Three Transformations in Exact Order

JLS §3.10.6 specifies that text block content is not taken verbatim from the characters between the two delimiters. The compiler applies **three transformations** to the content, in this exact order:

### Step 1 — Normalize line terminators to LF

This is the core of the lesson:

| Line terminator in **source text block** | Replaced in text block value with |
| --- | --- |
| LF (`U+000A`) | LF (`U+000A`) |
| CRLF (`U+000D U+000A`) | **One LF** (`U+000A`) |
| CR (`U+000D`) | **One LF** (`U+000A`) |

Consider two versions of a Java file with identical visible content:

```text
Version A (source saved with LF):
"""<LF>
alpha<LF>
beta<LF>
""" 

Version B (source saved with CRLF):
"""<CR><LF>
alpha<CR><LF>
beta<CR><LF>
"""
```

The `<LF>` and `<CR>` symbols in the diagram are **character labels**, not Java code. If other parts such as indentation are equal, both text blocks represent the exact same String value after normalization:

```java
"alpha\nbeta\n"
```

Similarly, a file using **CR-only** line breaks also produces LF at that position in the text block value. The goal is **not to make text block content depend on the source file's line-ending style**.

**Limitation to remember:** This step only converts **physical line terminators belonging to the text block content**; it does not rescan the resulting String after escape sequences have been decoded. Therefore, a `\r` escape can produce CR in the final step without being converted back to LF.

### Step 2 — Strip incidental white space

After normalizing line endings, the compiler removes incidental indentation white space with semantics equivalent to `String.stripIndent()`. This step:

- Computes the common indentation to remove appropriately;
- Preserves **relative** indentation among content lines;
- Removes trailing white space at the end of lines according to `stripIndent` rules;
- Does not drop LFs simply because indentation is being removed.

Example:

```java
String document = """
        <root>
            <item>one</item>
        </root>
        """;
```

Equivalent value:

```java
"<root>\n    <item>one</item>\n</root>\n"
```

Not:

```java
"        <root>\n            <item>one</item>\n        </root>\n"
```

When copying examples from a lesson or changing the position of the closing delimiter, the actual indentation can affect the result, but **the CRLF/CR → LF rule still runs first**.

### Step 3 — Interpret escape sequences

Finally, the compiler interprets escape sequences equivalently to `String.translateEscapes()`. Because this step runs **after** normalization, escapes such as `\r` or `\n` can introduce new control characters:

- `\n` → LF;
- `\r` → CR;
- `\t` → tab;
- `\s` → a single space `U+0020`;
- A `\` immediately before a **line terminator** → **line continuation**, removing that line terminator from the String value.

This order explains a seemingly contradictory phenomenon: **"Java normalizes newlines in text blocks to LF, yet a text block can still contain CR at runtime"**. There is no contradiction, because that CR is produced by **the `\r` escape after normalization has finished**.

Summary:

```text
Source text block content (CR, LF, or CRLF)
          |
          v
(1) Normalize line terminators -> LF
          |
          v
(2) Remove incidental indentation/trailing space
          |
          v
(3) Interpret \n, \r, \s, \<line-terminator>, ...
          |
          v
Final String at runtime
```

## 5. Complete Java Example: Inspecting Exact LF, CRLF, Final Newline, and Continuation

Save as **`TextBlockNewlinesDemo.java`**:

```java
public class TextBlockNewlinesDemo {
    static String visible(String text) {
        return text.replace("\r", "<CR>")
                   .replace("\n", "<LF>");
    }

    public static void main(String[] args) {
        String normal = """
                alpha
                beta
                """;

        String noFinalLf = """
                alpha
                beta""";

        // The \r escape is processed AFTER normalization.
        String explicitCrLf = """
                alpha\r
                beta\r
                """;

        // Backslash joins two physical lines without creating an LF between them.
        String joined = """
                alpha\
                beta
                """;

        // \n inside a text block is interpreted as an LF.
        String escapedLf = """
                alpha\nbeta
                """;

        // \s intentionally preserves a trailing space at the end of the line.
        String withSpace = """
                alpha\s
                beta
                """;

        System.out.println("normal=" + visible(normal));
        System.out.println("normal-equals=" + normal.equals("alpha\nbeta\n"));
        System.out.println("normal-cr=" +
                normal.chars().filter(ch -> ch == '\r').count());
        System.out.println("normal-lf=" +
                normal.chars().filter(ch -> ch == '\n').count());

        System.out.println("no-final-lf=" + visible(noFinalLf));
        System.out.println("ends-with-lf=" + noFinalLf.endsWith("\n"));

        System.out.println("explicit-crlf=" + visible(explicitCrLf));
        System.out.println("crlf-equals=" +
                explicitCrLf.equals("alpha\r\nbeta\r\n"));

        System.out.println("joined=" + visible(joined));
        System.out.println("escaped-lf-equals=" + escapedLf.equals(normal));
        System.out.println("trailing-space=" +
                visible(withSpace).replace(" ", "<SP>"));
    }
}
```

Compile/run with a JDK 17+ supporting the Java 17 target:

```bash
javac --release 17 TextBlockNewlinesDemo.java
java TextBlockNewlinesDemo
```

**Exact expected stdout:**

```text
normal=alpha<LF>beta<LF>
normal-equals=true
normal-cr=0
normal-lf=2
no-final-lf=alpha<LF>beta
ends-with-lf=false
explicit-crlf=alpha<CR><LF>beta<CR><LF>
crlf-equals=true
joined=alphabeta<LF>
escaped-lf-equals=true
trailing-space=alpha<SP><LF>beta<LF>
```

**How to read each result:**

1. **`normal`** has two LFs: one between `alpha`/`beta` and one after `beta` because the closing `"""` is on its own line. There is no CR in the value.
2. **`noFinalLf`** has the closing delimiter immediately after `beta`, so the content does not include a newline after the word `beta`.
3. **`explicitCrLf`** contains the `\r` escape at the end of each content line before the physical LF. The compiler normalizes the physical LF first, and only then replaces each `\r` with CR: the result has **CRLF**, displayed as `<CR><LF>`.
4. **`joined`** uses `\` at the end of the `alpha` line to suppress the line-joining line terminator. The result is `alphabeta\n`, still having a final LF because the closing delimiter is on its own line.
5. **`escapedLf`** inserts an LF using the `\n` escape within a single source line, followed by one final LF from the physical line terminator. Its value equals `normal`.
6. **`withSpace`** uses `\s` to keep a space at the end of the `alpha` line; if you merely type an ordinary space at the end of a text block line, the `stripIndent` step can remove it.

`System.out.println` itself also writes a system line terminator, but the `<LF>`/`<CR>` markers printed by `visible` are **descriptive text**, not real newline characters. Therefore the example lets you inspect the result regardless of how the console handles CR/LF.

**Note when copying:** For `joined`, the `\` must appear **immediately before the physical newline**. If you add a space after `\`, you no longer have the intended line-continuation escape. For text block snippets, keep relative indentation and the closing delimiter position intact.

## 6. How to Determine the Final Newline of a Text Block

Beginners often mistakenly think that closing `"""` always appends an LF. In fact, **the position of the line terminator in the source content** decides.

### 6.1. Closing delimiter on its own line → usually has a trailing LF

```java
String withFinalNewline = """
        A
        B
        """;
```

Value:

```java
"A\nB\n"
```

The physical line containing `B` ends with a newline before the closing delimiter, so that newline becomes **LF**.

### 6.2. Closing delimiter immediately after content → no trailing LF

```java
String withoutFinalNewline = """
        A
        B""";
```

Value:

```java
"A\nB"
```

The character immediately before the closing delimiter is `B`, not a line terminator, so the text block does not automatically generate a trailing newline.

### 6.3. Adjusting explicitly with escapes or APIs

If the goal is to guarantee a trailing LF, you can place the closing delimiter on its own line, or use another String expression to append LF according to the data contract:

```java
String result = """
        A
        B""";
result = result + "\n";
```

If you want to remove a trailing LF from a specific value, check for the exact ending you want to handle rather than stripping whitespace indiscriminately:

```java
// Snippet placed inside a method; removes ONLY one trailing LF if present.
static String removeOneFinalLf(String input) {
    return input.endsWith("\n")
            ? input.substring(0, input.length() - 1)
            : input;
}
```

Unlike `trim()` or `strip()`, this snippet does not remove leading/trailing spaces or multiple newline characters at once. If a protocol requires preserving every byte, it is best to express the expected newlines when creating the String rather than applying heuristics afterward.

## 7. Difference Between Physical Newlines and `\n` / `\r` Escapes

Consider three **independent** illustrative examples, each returning a `String`:

```java
String a = """
        one
        two
        """;

String b = """
        one\ntwo
        """;

String c = """
        one\r
        two\r
        """;
```

Results:

| Variable | Character between the two words | Character after `two` | Equivalent String representation |
| --- | --- | --- | --- |
| `a` | Normalized physical LF | LF | `"one\ntwo\n"` |
| `b` | LF created by `\n` escape in step 3 | Physical LF | `"one\ntwo\n"` |
| `c` | CR from `\r` escape + LF from source | CR then LF | `"one\r\ntwo\r\n"` |

Because both `a` and `b` have LF in the right positions, `a.equals(b)` is `true`. However, `a.equals(c)` is `false` because `c` also contains CR.

A common analysis mistake: "The normalization step already replaced all CR with LF, so how can there be CRLF at the end?" — Because **normalization runs before escape processing**. `\r` is initially two source characters `\` and `r`, not a CR character; it only becomes CR in step 3.

### 7.1. Do not confuse `\\n` with `\n`

If you want **two characters—backslash plus the letter n—to appear** in the data (for instance, writing a code example), you must escape the backslash:

```java
String literalSlashN = """
        one\\ntwo
        """;
```

The resulting characters are `o n e \ n t w o`, **not** an LF between `one` and `two`. Equivalent value:

```java
"one\\ntwo\n"
```

Compare with:

```java
String realLineBreak = """
        one\ntwo
        """;
```

The result of `realLineBreak` is `"one\ntwo\n"`. This is the difference between an escape decoded into an LF and a character sequence representing the escape textually.

### 7.2. Unicode escapes are not ordinary escapes

Java syntax `\u000A` and `\u000D` are **Unicode escapes during source reading**, which occur very early according to JLS §3.3, before the compiler tokenizes source code; they are **not** processed in the `String.translateEscapes` step. Therefore, do not use `\u000A`/`\u000D` as an unconditional substitute for `\n`/`\r` in Java string literals. They can directly affect line/token splitting in the source.

When you want to specify line endings in a **runtime String value**, use ordinary escapes `\n` and `\r` or character-processing APIs. When you want to test the compiler normalizing **physical source line endings**, change the line-ending format of the **source file** rather than inserting Unicode escapes arbitrarily.

## 8. Normalization Does Not Depend on the OS or `System.lineSeparator()`

`System.lineSeparator()` returns the default line-separator string of the system running the program. It does **not** control the compiler's text block normalization.

Whether you:

- Write source code in a Windows editor with CRLF;
- Compile on a Unix/Linux machine with LF source;
- Run the program on a different operating system;
- Write the String value to a `byte[]` or send it via an API;

**the text block content under JLS rules still uses LF for the original physical line terminators**, unless the source itself has escapes producing CR or the program modifies the String afterward.

**Do not convert a String to CRLF just because `System.lineSeparator()` is detected as CRLF.** Convert only when the data consumer actually specifies CRLF. Many modern formats, including JSON payloads, have their own semantics for newlines and escapes; rely on the format/protocol specification rather than OS assumptions.

### 8.1. If a format requires exact CRLF

A text block written with physical newlines will have LF. If you want a CRLF string, there are deliberate ways:

**Approach 1 — Escape `\r` immediately before the physical LF**:

```java
String crlf = """
        line1\r
        line2\r
        """;
```

The value is `"line1\r\nline2\r\n"`.

**Approach 2 — Convert LF to CRLF after creating the String**, only when the input is known not to contain standalone CRs that must be preserved:

```java
String lf = """
        line1
        line2
        """;
String crlf = lf.replace("\n", "\r\n");
```

The value is also `"line1\r\nline2\r\n"`.

**Approach 3 — Use an ordinary string literal** when specific line endings are part of a protocol:

```java
String crlf = "line1\r\nline2\r\n";
```

**Do not apply `replace("\n", "\r\n")` blindly to data of unknown origin.** If the data already has CRLF, the replacement produces CRCRLF (three characters) because it replaces LF while leaving the existing CR intact. You must have clear input boundaries or explicitly normalize the input first.

## 9. Verifying by Bytes: Text Blocks Do Not Auto-Convert Newlines When Writing Files

Using `System.out.println` to visually inspect a string is not enough: terminals can render CR, LF, and CRLF similarly. When a protocol or file requires exact bytes, inspect the characters or bytes written.

Save **`TextBlockFileDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class TextBlockFileDemo {
    public static void main(String[] args) throws Exception {
        String payload = """
                A
                B
                """;

        Path temp = Files.createTempFile("java-text-block-", ".txt");
        try {
            Files.writeString(temp, payload, StandardCharsets.UTF_8);
            byte[] bytes = Files.readAllBytes(temp);

            long cr = 0;
            long lf = 0;
            for (byte b : bytes) {
                if (b == 13) {
                    cr++;
                } else if (b == 10) {
                    lf++;
                }
            }

            System.out.println("bytes=" + bytes.length);
            System.out.println("cr=" + cr);
            System.out.println("lf=" + lf);
            System.out.println("content-equals=" +
                    Arrays.equals(bytes,
                            "A\nB\n".getBytes(StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

```bash
javac --release 17 TextBlockFileDemo.java
java TextBlockFileDemo
```

**Exact stdout:**

```text
bytes=4
cr=0
lf=2
content-equals=true
```

**Explanation:**

- `A` and `B` are ASCII, one UTF-8 byte each; each LF is also one byte `0A` → **4 bytes** total: `41 0A 42 0A`.
- There is no `0D` byte because this text block does not use the `\r` escape.
- `Files.writeString(..., UTF_8)` writes **the String content you pass**, without converting those LFs to CRLF based on the OS.
- Using a temporary file and deleting it in `finally` demonstrates this without requiring a specific hardcoded machine path.
- `Arrays.equals` confirms the actual bytes match the expected UTF-8 representation.

You can verify `explicitCrLf` from the previous program the same way, which will have an extra `0D` byte before each `0A` byte. When working with non-ASCII Unicode, still choose an explicit charset and inspect **bytes**, rather than inferring solely from `String.length()`.

## 10. How to Verify Yourself That LF and CRLF Source Files Produce the Same Result

If you want to verify **directly** that the `.java` line-ending format does not affect the text block value:

1. Create `TextBlockNewlinesDemo.java` from the program in Section 5 using an editor that lets you choose line endings.
2. Save one source version with **LF**. Compile with `javac --release 17` and run; record the output displayed by `visible()`.
3. Change the line-ending style of the **source file** to **CRLF** in the editor without modifying text characters, escapes, indentation, or delimiters.
4. Recompile with the same JDK and run again.
5. Both results must match in **String values** and runtime CR/LF counts. If they differ, check whether the editor automatically modified white space, indentation, or escapes.

Note: The fact that an editor displays multiple lines does not prove whether the file uses LF or CRLF at the byte level. You must use the editor's line-ending indicator, a hex viewer, or an equivalent reliable tool when verifying the source line-ending type.

You can also compare the output of the two versions with an assertion:

```java
if (!normal.equals("alpha\nbeta\n")) {
    throw new AssertionError("Unexpected text block content");
}
```

This is a **statement added to `main` of the program in Section 5**, not a standalone program. Write similar unit tests for critical payloads before changing editor, formatter, or CI settings.

## 11. How Do Trailing White Space and `\s` Relate to Newlines?

Text blocks do more than normalize newlines. Step 2 (`stripIndent`) also removes incidental white space, including certain **trailing spaces**. Therefore, a text block can produce a different result if you rely on hard-to-see physical spaces:

```java
String noTrailingSpace = """
        A
        B
        """;
```

If you quietly add several physical spaces after `A` before the line break, the compiler generally removes them in the `stripIndent` step. To **intentionally keep** a trailing space, use `\s`:

```java
String keepTrailingSpace = """
        A\s
        B
        """;
```

The equivalent value is `"A \nB\n"`. Because the `\s` escape is processed after trailing white space removal, the generated space is **not stripped in step 2**.

This matters when authoring data where trailing spaces carry information (such as display templates or certain text formats). Check using a `<SP>` marker or `String` comparison, and avoid inspecting by eye.

**Do not confuse `\s` with a newline:** It only produces an ASCII space `U+0020`, not CR/LF. The presence of `\s` in a line does not alter the line terminator normalization rules.

## 12. Line Continuation: What Does `\` Before a Newline Do?

Java supports the **backslash immediately before a line terminator** escape, often used in text blocks so a source string spans multiple lines while **having no newline at that position** in the result:

```java
String joined = """
        Hello,\
        world
        """;
```

If there is no space after the comma and no space before the backslash, the equivalent value is:

```java
"Hello,world\n"
```

Therefore, explicitly add a space in the source if you want to prevent two words from running together:

```java
String joinedWithSpace = """
        Hello, \
        world
        """;
```

The equivalent value is:

```java
"Hello, world\n"
```

Line continuation is **different** from `\n`:

- `\n`: produces **one LF** in the value after the translate-escapes step.
- `\` + physical newline: removes the line terminator at that position from the value.
- A physical line break **without** backslash continuation: leaves **LF** after the normalization step.

**Caution with formatters:** Snippets with trailing backslashes break easily if a tool inserts trailing white space or moves line breaks. For text requiring exact bytes, write tests checking characters rather than relying solely on source formatting.

## 13. What Normalization Does *Not* Do

1. **Does not convert every String at runtime:** It only processes text block content when the compiler creates the `String` constant. For example, `Files.readString` can return CRLF if the input file has CRLF.
2. **Does not turn `System.lineSeparator()` into LF:** That is a separate API for the system's default line separator.
3. **Does not remove all newlines:** Physical LFs become LF, unless there is a continuation escape or a delimiter placement that excludes that newline from the content.
4. **Does not remove CR created by the `\r` escape after normalization:** That CR is the result of escape processing, not a source CR that was normalized.
5. **Does not guarantee all Unicode white space marks are normalized:** The line terminator rule in JLS §3.4 uses ASCII CR and LF.
6. **Does not process data for an application protocol:** If a protocol demands `\r\n`, you still must construct the string with the exact characters required by the specification.
7. **Does not omit the trailing newline by default:** A closing `"""` on its own line causes the physical newline immediately before it to be included in the content; a same-line closing delimiter may omit that newline.
8. **Does not change the meaning of `\u000A` to `\n`:** Unicode escapes and String escapes belong to different lexical phases.
9. **Does not guarantee CR/LF display differently on a console:** Control characters can appear identical. Use markers, code unit counts, or hex/byte inspection.

## 14. Common Mistakes and How to Fix Them

| Misconception / Error | Consequence | Fix |
| --- | --- | --- |
| "If the source file is CRLF, the text block also has CRLF." | Payload differs from expectations when sending over a protocol requiring CRLF. | Text blocks normalize CRLF/CR to LF; insert `\r` or convert explicitly if CRLF is required. |
| "Java removes all CRs from every String." | Wrong predictions for strings containing `\r` escapes or read from files. | Distinguish physical CR in text block source from CR present at runtime. |
| "Changing OS will change text block line endings." | Misjudging consistency across multi-platform builds. | By JLS, text blocks normalize to LF regardless of `lineSeparator`. |
| "Wherever the closing delimiter is placed, there is a trailing LF." | Missing or extra trailing newline in payload. | Check the position of the closing delimiter relative to the last content line. |
| "The newline right after opening `"""` appears at the start of the String." | Expecting an imaginary leading newline before the first line. | That newline belongs to the opening delimiter, not the content. |
| "Adding spaces at the end of a line is enough to preserve trailing white space." | Spaces are removed by `stripIndent`. | Use the `\s` escape or design the literal explicitly. |
| "`\` at the end of a line means a backslash character in the String." | Confusion over why the newline disappeared. | It is a line continuation when immediately before a line terminator. |
| "`\n` and `\\n` both produce LF." | Incorrect data or character count. | `\n` produces LF; `\\n` produces backslash + letter n. |
| "Use `String.lines().count()` to get the exact number of LFs." | Can be misleading with a trailing LF; `lines` does not necessarily turn a trailing empty line into an element. | Count `chars().filter(ch -> ch == '\n').count()` when the true LF character count is needed. |
| "`println` output is enough to confirm line-ending type." | The console can hide actual CR/LF. | Display `<CR>/<LF>` or inspect bytes in a file. |
| "`replace("\\n", "\\r\\n")` always works for any input." | If input already has CRLF, it can produce CRCRLF. | Only convert data **known to be normalized to LF** or normalize the input explicitly first. |
| "All Unicode line separators are normalized." | Separators other than LF/CR may remain. | The JLS specifies ASCII CR/CRLF/LF; handle Unicode separators as needed. |

## 15. How to Handle Real-World Scenarios

When building multiline strings for templates, HTTP payloads, configuration files, or golden tests:

1. **Identify the target format:** LF or CRLF? Is a trailing LF allowed? Are trailing spaces forbidden?
2. **Choose a text block or an ordinary String:** Text blocks suit readable multiline text; ordinary literals suit a few line-ending sequences that must be strictly exact.
3. **Write the closing delimiter position clearly:** Own line usually produces a trailing LF; place immediately after content when no trailing newline is wanted.
4. **Determine escape needs:** Use `\r` for CR; `\n` to explicitly add LF; `\` continuation to omit a newline; `\s` to keep a space.
5. **Separate processing times:** Source line endings normalize at compile time; runtime String/bytes only change when code or other APIs act on them.
6. **Test with assertions/bytes:** Compare against `"a\nb\n"` or `"a\r\nb\r\n"`; use a specific charset when writing files.
7. **Ensure CI/editors do not corrupt source structure:** Formatters can move delimiters, change indentation, or alter trailing spaces—all of which can change String content outside normalization rules.
8. **Convert newlines only when required:** Do not automatically apply `System.lineSeparator()` to a protocol that specifies fixed LF or CRLF.

## 16. Self-Check Exercises

### Exercise 1 — Predict the String

```java
String s = """
        one
        two
        """;
System.out.println(s.equals("one\ntwo\n"));
```

**Answer:** `true`. There is an LF between the two lines and a trailing LF because the closing delimiter is on its own line.

### Exercise 2 — Same-line closing delimiter

```java
String s = """
        one
        two""";
System.out.println(s.endsWith("\n"));
```

**Answer:** `false`. Content ends immediately before `"""`; there is no LF after `two`.

### Exercise 3 — Escape creating CRLF

```java
String s = """
        one\r
        two\r
        """;
System.out.println(s.equals("one\r\ntwo\r\n"));
```

**Answer:** `true`. Each `\r` escape produces CR after physical newlines have been normalized to LF.

### Exercise 4 — Opening delimiter syntax

```java
// INTENTIONALLY INVALID:
String x = """one""";
```

**Answer:** Does not compile; the text block opening delimiter must be followed by a line terminator. For a single-line String such as `"one"`, an ordinary string literal can be used.

### Exercise 5 — What does `\s` do?

```java
String s = """
        one\s
        two
        """;
System.out.println(s.equals("one \ntwo\n"));
```

**Answer:** `true`. The `\s` escape produces a space after the stripIndent step, preserving the trailing space before LF.

### Exercise 6 — Difference between `\` continuation and `\n` escape

```java
String a = """
        one\
        two
        """;
String b = """
        one\ntwo
        """;
System.out.println(a.equals(b));
```

**Answer:** `false`. `a` is `"onetwo\n"`, whereas `b` is `"one\ntwo\n"`.

### Exercise 7 — What if the source file changes from LF to CRLF?

**Question:** Does the text block `"alpha\nbeta\n"` change to `"alpha\r\nbeta\r\n"` when an editor saves the source as CRLF?

**Answer:** **No.** The JLS normalizes source CRLF to LF before producing the String; two source versions (differing only in line terminators) yield the same text block value.

### Exercise 8 — Why are byte tests better than checking the terminal?

**Answer:** Consoles/terminals can render CR and LF similarly, and `println` appends its own line terminator. Testing with `String.equals`, counting `'\r'`/`'\n'`, or comparing `byte[]` determines the exact content.

## 17. Still-Valid Official Documentation

1. [JLS Java SE 25 — §3.10.6 Text Blocks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.6): describes the three processing steps and the order **normalize CRLF/CR → LF → stripIndent → translateEscapes**.
2. [JLS §3.4 Line Terminators](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.4): CR, LF, and CRLF as the three forms of line terminator in Java source code.
3. [JLS §3.10.7 Escape Sequences](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.10.7): meaning of `\n`, `\r`, `\s`, and line continuation.
4. [JLS §3.3 Unicode Escapes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-3.html#jls-3.3): Unicode escapes are processed in the lexical pipeline before text block escape processing.
5. [Javadoc Java SE 17 — `String.stripIndent()` and `String.translateEscapes()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/String.html): explains removal of incidental white space and interpretation of escape sequences.
6. [JEP 378 — Text Blocks](https://openjdk.org/jeps/378): text blocks became a standard feature in Java 15; use it to understand design goals, not preview implementations for new programs.

**Key takeaway:** **Physical line breaks** inside text block content—whether CR, LF, or CRLF—are **normalized by the compiler to LF** before stripping indentation and processing escapes. If the output requires CRLF, you must **produce CR explicitly** with `\r` or convert the String according to the target contract. **Closing delimiter placement**, **backslash continuation**, and escape sequences determine the exact final value; verify with character/byte tests rather than looking at line breaks on screen.