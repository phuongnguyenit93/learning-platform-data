# Testing Strings by Character, Line Break, and Whitespace for Java Compatibility

## 1. Why can two “identical-looking” strings still fail a test?

When upgrading a JDK, switching operating systems, editing a text block, reading a configuration file, or testing the output of a code generator, the hardest thing to spot is usually not the **visible text**, but the invisible characters inside the string:

- A line ending in **LF** (`\n`, U+000A) instead of **CRLF** (`\r\n`, U+000D U+000A).
- Presence or absence of a **trailing** newline character.
- A **tab** character (`\t`, U+0009) instead of four spaces (`U+0020`).
- **Trailing** spaces stripped by a formatter or `stripIndent()`.
- Two visually identical Unicode spellings with different code point sequences.
- An emoji being **two UTF-16 code units** even though usually perceived as one character.
- A file containing the right text yet having a different **byte encoding**.

For example, the two strings below may look like the same line in a UI, yet are **not equal**:

```java
String a = "ready\n";
String b = "ready\r\n";

System.out.println(a.equals(b)); // false
```

This snippet is inside a method. `a` holds an LF; `b` holds CR then LF. Both represent a “line break” in many systems, but the character sequences are not identical. If a protocol requires **exact CRLF**, silently changing to LF is a bug. If the application only cares about line contents and the contract permits normalization, comparing after normalization can be reasonable.

**Goal of this lesson:** design tests strict enough to verify **actual strings unit by character, line break, and whitespace**, while avoiding false failures when the contract permits platform differences.

**Java 14 version context:** Text blocks were previewed in Java 13–14, but became an **official feature in Java 15** (JEP 378). Maintainable tests today should use **stable Java 17+ syntax**, rather than continuing to rely on Java 14's preview mode. Related APIs such as `String.lines()` (Java 11), `String.stripIndent()` (Java 15), `StandardCharsets.UTF_8`, and `Normalizer` remain applicable on modern JDKs.

## 2. Before testing, choose the right “equality contract”

Not every case calls for a single comparison mode. Document the acceptance criteria before writing assertions.

| Contract | At what level must they match? | Appropriate test method | Example |
| --- | --- | --- | --- |
| **Exact string** | All UTF-16 code units, including CR/LF, spaces, tabs | `expected.equals(actual)` or `assertEquals` with exact expected | Codegen snapshots, tokens, character-exact data |
| **Normalizable line content** | LF/CRLF/CR treated as equivalent per requirements | Intentionally normalize terminators, then compare | Cross-platform log viewer if contract allows |
| **Unicode canonical equivalence** | Unicode strings equivalent after NFC/NFD treated as equal | `Normalizer.normalize` per explicit policy | Comparing person names/labels with specified normalization |
| **Exact byte payload** | Every byte of file/network payload matches | `Arrays.equals(byte[],byte[])`, `assertArrayEquals` | Protocol, checksum, binary file, UTF-8 golden bytes |
| **User-facing message** | Rendered content is semantically equivalent | Behavioral/rendering tests and domain rules | UI, localization, accessibility |

**Decision rule:** if you do not yet know whether whitespace or newlines are significant, **do not automatically call `trim()`, `strip()`, `stripIndent()`, or replace CRLF with LF before every assertion**. That can make tests “false PASS” by erasing evidence of real bugs.

Example:

```java
String expected = "amount=10\n";
String actual   = "amount=10 \n";

System.out.println(expected.equals(actual));          // false
System.out.println(expected.strip().equals(actual.strip())); // true
```

On these two strings, `strip()` removes trailing whitespace and makes them equal, **hiding a difference that needed to be caught**. Only normalize when the product specification permits doing so.

## 3. What does a Java `String` actually count?

In Java, a `String` is logically represented as a sequence of **UTF-16 code units**. Therefore:

- `length()` returns the **number of UTF-16 code units**, not UTF-8 bytes and not visible characters.
- `charAt(i)` returns a **`char` (UTF-16 code unit)** at index `i`.
- `codePointCount(begin,end)` counts **Unicode code points**, combining valid surrogate pairs.
- `codePoints()` iterates code points, useful when comparing at the Unicode scalar/code point level.
- `getBytes(StandardCharsets.UTF_8)` produces a **UTF-8 `byte[]`**; its length can differ from `String.length()`.
- `equals` checks content equality of the `String`, **without automatically normalizing Unicode or newlines**.

Example:

```java
String value = "A" + new String(Character.toChars(0x1F4A1));

System.out.println(value.length()); // 3 UTF-16 code units
System.out.println(value.codePointCount(0, value.length())); // 2 code points
```

Assume this code sits inside a method. `0x1F4A1` is the code point for the light bulb emoji; it is represented by **two UTF-16 `char`s**. Plus the letter `A`, we get `length()==3` while `codePointCount()==2`.

**One more level:** a code point is **still not always** equivalent to a “user-perceived character” (*grapheme cluster*). For example, `e` plus a combining acute accent can render as a single glyph while containing two code points. When measuring cursor positions or grapheme breaks per Unicode rules, dedicated grapheme segmentation logic is needed; `charAt` does not solve that.

### Table of hard-to-see characters

| Character | Java literal | Unicode | Notes |
| --- | --- | --- | --- |
| Regular space | `" "` | U+0020 | Invisible at end of line |
| Horizontal tab | `"\t"` | U+0009 | Not fixed as four spaces |
| Line Feed (LF) | `"\n"` | U+000A | One UTF-16 code unit |
| Carriage Return (CR) | `"\r"` | U+000D | One UTF-16 code unit |
| CRLF | `"\r\n"` | U+000D U+000A | **Two** UTF-16 code units |
| Non-breaking space | `"\u00A0"` | U+00A0 | Looks like a regular space, yet differs |
| Combining acute accent | `"\u0301"` | U+0301 | Can combine with preceding letter |
| Zero-width space | `"\u200B"` | U+200B | Do not assume “harmlessly empty” |
| Bullet | `"•"` | U+2022 | Standalone code point |

**Note on `\u...` in Java source:** Unicode escapes are processed early during source reading per the Java Language Specification. To write LF in a string literal, use `"\n"` instead of trying to embed `\u000A` inside the literal; early Unicode escape processing can turn it into an actual line break and cause a syntax error. In text blocks, `\s` has a special role in preserving trailing spaces, explained later.

## 4. Inspecting the character at the first differing index

`String.equals` gives a **true/false** answer, yet when two long strings differ only in whitespace, default `expected/actual` messages can be hard to read.

A good test suite should report:

1. The first differing position by **UTF-16 code unit index**.
2. The value at that index as **U+XXXX**, or `<END>` if one string ended.
3. Expected/actual lengths; distinguishing one side missing a trailing character.
4. For multiline output, optionally **line number and column**, counting CR/LF per contract.
5. When bit-exactness is needed, display **byte hex** separately from char/code point hex.

Basic helper:

```java
static int firstMismatch(String expected, String actual) {
    int limit = Math.min(expected.length(), actual.length());
    for (int i = 0; i < limit; i++) {
        if (expected.charAt(i) != actual.charAt(i)) {
            return i;
        }
    }
    return expected.length() == actual.length() ? -1 : limit;
}
```

Contract: returns **`-1`** if identical, or the **index of the first differing UTF-16 code unit**. If one string is a prefix of the other, returns the shorter string's length (where the shorter side ended).

This is a complete method to place inside a class, **not a standalone file**. It deliberately operates on UTF-16 because `String.equals` also compares `String` content at this level.

Helper to format a `char` legibly:

```java
static String at(String text, int index) {
    return index >= text.length()
            ? "<END>"
            : String.format("U+%04X", (int) text.charAt(index));
}
```

Given two strings:

```java
String expected = "item \n";
String actual = "item\n";
```

the first differing position is **index 4** (0-based). Expected has **space U+0020**, actual has **LF U+000A**. No visual guessing about whether a line has one or more spaces.

**Limitation:** for characters outside the BMP, one Unicode code point can span two `char`s. If you want to report errors by **code point index**, use a separate algorithm based on `codePoints()`/`offsetByCodePoints`; do not print a `charAt` index and label it a code point position.

## 5. Standalone, immediately runnable Java 17+ example

The following program tests **all three axes**: characters, line breaks, and whitespace. It intentionally includes Unicode and UTF-8 file tests to illustrate compatibility boundaries across OSes/JDKs.

Any failing “exact” assertion throws `AssertionError` with the **UTF-16 index** and expected/actual code units. The program prints `PASS` markers only when data truly matches.

### File `Main.java`

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;
import java.util.Arrays;

public class Main {
    static int firstMismatch(String expected, String actual) {
        int limit = Math.min(expected.length(), actual.length());
        for (int i = 0; i < limit; i++) {
            if (expected.charAt(i) != actual.charAt(i)) {
                return i;
            }
        }
        return expected.length() == actual.length() ? -1 : limit;
    }

    static String at(String text, int index) {
        return index >= text.length()
                ? "<END>"
                : String.format("U+%04X", (int) text.charAt(index));
    }

    static void assertExact(String label, String expected, String actual) {
        int difference = firstMismatch(expected, actual);
        if (difference >= 0) {
            throw new AssertionError(label + " at UTF16 index " + difference
                    + ": expected " + at(expected, difference)
                    + " but was " + at(actual, difference));
        }
        System.out.println(label + "=PASS");
    }

    static String normalizeEol(String input) {
        return input.replace("\r\n", "\n").replace('\r', '\n');
    }

    public static void main(String[] args) throws Exception {
        String block = """
                alpha\s
                beta
                """;
        assertExact("TEXT_BLOCK", "alpha \nbeta\n", block);

        String joined = """
                A\
                B
                """;
        assertExact("LINE_CONTINUATION", "AB\n", joined);

        String lf = "x\ny\n";
        String crlf = "x\r\ny\r\n";
        System.out.println("CRLF_DIFFERS=" + !lf.equals(crlf));
        System.out.println("FIRST_EOL_MISMATCH=" + firstMismatch(lf, crlf));
        assertExact("EOL_NORMALIZED", lf, normalizeEol(crlf));
        assertExact("MIXED_EOL_NORMALIZED", "x\ny\nz\n",
                normalizeEol("x\ry\r\nz\n"));

        System.out.println("TRAILING_SPACE_DIFFERS=" +
                !"item \n".equals("item\n"));
        assertExact("TRAILING_SPACE", "item \n", "item" + " " + "\n");

        System.out.println("TAB_DIFFERS_FROM_SPACES=" +
                !"a\tb".equals("a    b"));
        assertExact("TAB", "a\u0009b", "a\tb");

        String astral = "A" + new String(Character.toChars(0x1F4A1));
        System.out.println("UTF16_UNITS=" + astral.length());
        System.out.println("CODE_POINTS=" +
                astral.codePointCount(0, astral.length()));

        String combining = "e\u0301";
        String precomposed = "\u00E9";
        System.out.println("RAW_UNICODE_DIFFERS=" +
                !combining.equals(precomposed));
        System.out.println("NFC_EQUAL=" + Normalizer.normalize(
                combining, Normalizer.Form.NFC).equals(precomposed));
        System.out.println("UTF8_BYTES_GT_UTF16_UNITS=" +
                (precomposed.getBytes(StandardCharsets.UTF_8).length
                        > precomposed.length()));

        System.out.println("LINES_DROP_TERMINATOR=" +
                ("x\n".lines().count() == 1L
                        && "x\n".lines().findFirst()
                                .orElseThrow().equals("x")));

        Path file = Files.createTempFile("exact-text-", ".txt");
        try {
            Files.writeString(file, block, StandardCharsets.UTF_8);
            assertExact("UTF8_FILE", block,
                    Files.readString(file, StandardCharsets.UTF_8));
            System.out.println("UTF8_FILE_BYTES=" + Arrays.equals(
                    block.getBytes(StandardCharsets.UTF_8),
                    Files.readAllBytes(file)));
        } finally {
            Files.deleteIfExists(file);
        }

        int index = firstMismatch("item \n", "item\n");
        System.out.println("WHITESPACE_DIFF_INDEX=" + index);
        System.out.println("WHITESPACE_EXPECTED=" + at("item \n", index));
        System.out.println("WHITESPACE_ACTUAL=" + at("item\n", index));
    }
}
```

### Compile and run commands

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Exact verified output** when run on a modern JDK:

```text
TEXT_BLOCK=PASS
LINE_CONTINUATION=PASS
CRLF_DIFFERS=true
FIRST_EOL_MISMATCH=1
EOL_NORMALIZED=PASS
MIXED_EOL_NORMALIZED=PASS
TRAILING_SPACE_DIFFERS=true
TRAILING_SPACE=PASS
TAB_DIFFERS_FROM_SPACES=true
TAB=PASS
UTF16_UNITS=3
CODE_POINTS=2
RAW_UNICODE_DIFFERS=true
NFC_EQUAL=true
UTF8_BYTES_GT_UTF16_UNITS=true
LINES_DROP_TERMINATOR=true
UTF8_FILE=PASS
UTF8_FILE_BYTES=true
WHITESPACE_DIFF_INDEX=4
WHITESPACE_EXPECTED=U+0020
WHITESPACE_ACTUAL=U+000A
```

The program was **compiled with `javac --release 17` and ran successfully**; all 21 lines above matched. Printing LF/CRLF checks as Boolean flags and Unicode code values makes output transparent and independent of how a terminal renders whitespace.

## 6. Understanding each group of outputs

### Group 1 — Text block and trailing space

`TEXT_BLOCK=PASS` confirms that the text block from source:

```java
String block = """
        alpha\s
        beta
        """;
```

has content strictly equal to:

```java
String expected = "alpha \nbeta\n";
```

A single **space** right after `alpha` **is preserved thanks to `\s`**. After `alpha ` comes LF, and after `beta` there is also LF. The end-of-string boundary matters: dropping the trailing LF from expected fails the exact comparison.

`LINE_CONTINUATION=PASS` shows:

```java
String joined = """
        A\
        B
        """;
```

yields `"AB\n"`, because `\` at end of line **suppresses inserting a line terminator** there. This is an exact check of **compiled String characters**, not merely two lines in an editor.

### Group 2 — LF, CRLF, and intentional normalization

- `CRLF_DIFFERS=true`: `"x\ny\n"` and `"x\r\ny\r\n"` are not equal under `String.equals`.
- `FIRST_EOL_MISMATCH=1`: after `x`, expected has LF while actual has CR.
- `EOL_NORMALIZED=PASS`: when the specification allows, replacing CRLF with LF makes the two line-oriented texts equivalent.
- `MIXED_EOL_NORMALIZED=PASS`: the function also handles standalone CR and mixed CRLF.

**Note:** normalization is only valid when the contract allows it. An HTTP header or file requiring exact CRLF must never be “fixed” by converting all `\r\n` to `\n` and reporting PASS.

### Group 3 — Spaces, tabs, and mismatch diagnostics

- `TRAILING_SPACE_DIFFERS=true`: `"item \n"` differs from `"item\n"`.
- `TRAILING_SPACE=PASS`: expected and actual share the same space U+0020 before LF.
- `TAB_DIFFERS_FROM_SPACES=true`: tab U+0009 differs from four spaces U+0020, even if an editor renders them similarly.
- `TAB=PASS`: `"a\u0009b"` and `"a\tb"` have identical UTF-16 code unit sequences.
- The last three lines pinpoint the missing space at **UTF-16 index 4**, expected `U+0020` but actual `U+000A`.

Do not fix failing tests by calling `replace("\t", "    ")` if the file format/protocol requires real tabs. If the app has indentation rules permitting multiple representations, specify the equivalence rule and write a test **matching the specification**.

### Group 4 — Unicode and counting “characters”

- `UTF16_UNITS=3` and `CODE_POINTS=2` is exact for `"A"` plus one supplementary character.
- `RAW_UNICODE_DIFFERS=true`: `"e\u0301"` and `"\u00E9"` have different code unit sequences.
- `NFC_EQUAL=true`: those two representations are equivalent after NFC Unicode normalization.
- `UTF8_BYTES_GT_UTF16_UNITS=true`: `é` occupies one UTF-16 code unit but two UTF-8 bytes.

**Unicode normalization is a business decision.** For digital signatures, hashes, exact keys, IDs, or bit-exact files, never normalize automatically and treat differing bytes as equal. When the product **defines** canonical equivalence, normalize **before storing and before comparing** using a consistent rule.

### Group 5 — Reading line by line drops newlines

`LINES_DROP_TERMINATOR=true` verifies:

```java
"x\n".lines().count() == 1L
```

and the sole line element is `"x"`, **excluding `\n`**. Thus `String.lines()` is great for processing **per-line content**, but **insufficient to reconstruct verbatim** CR, LF, CRLF, and final-newline state.

### Group 6 — UTF-8 files

`UTF8_FILE=PASS` and `UTF8_FILE_BYTES=true` show:

1. Writing `block` to a temporary file via `Files.writeString(file, block, UTF_8)`.
2. Reading back via `Files.readString(file, UTF_8)` and comparing the full string.
3. Verifying file bytes match `block.getBytes(UTF_8)`.
4. Deleting the temporary file in `finally` so no test artifact remains.

These are **two distinct checks**: String equality and byte equality. An application might read text fine yet produce different file bytes (e.g., BOM, charset, line endings), so artifact compatibility requires checking the byte layer too.

## 7. Text blocks: rules that must be tested

Text blocks were standardized in JDK 15 (JEP 378). Java 14 had a preview version, but current codebases should use stable syntax and test with Java 17+ or the JDKs actually supported by the product.

### 7.1. A newline after the opening delimiter

A text block starts with `"""` followed by a **mandatory line terminator**. Content comes from subsequent lines. Example:

```java
String value = """
        hello
        """;
```

creates `"hello\n"`. Do not confuse “mandatory line break after opening delimiter” with the String **starting** with a newline: that newline is a syntax delimiter and does not insert a leading LF into the content.

### 7.2. With or without a trailing newline

```java
String withFinalLf = """
        hello
        """;

String withoutFinalLf = """
        hello""";
```

`withFinalLf` holds `"hello\n"`, whereas `withoutFinalLf` holds `"hello"`. Closing delimiter placement changes **an invisible yet critical character**. Use `assertEquals("hello\n", withFinalLf)` and `assertEquals("hello", withoutFinalLf)` to enforce the exact contract.

### 7.3. Incidental indentation is stripped

Text blocks strip *incidental white space* according to language rules so Java source can stay indented while the resulting string value excludes those extra leading spaces.

```java
String sql = """
        SELECT id, name
          FROM customers
         WHERE active = true
        """;
```

The resulting value preserves **meaningful relative indentation** between lines. When writing golden tests, do not copy the spaces **preceding content in the `.java` file** into expected values without applying the incidental-indentation stripping rule.

In particular, the position of the closing `"""` also participates in determining the indentation level; moving it can alter the String value. Whenever changing formatters or refactoring text blocks, re-run tests comparing **actual String content**, not just reviewing source diffs.

### 7.4. Trailing spaces and `\s`

Normally, trailing spaces on a line in a text block are considered incidental and stripped. When a specific space must be preserved:

```java
String text = """
        alpha\s
        beta
        """;
```

The value is `"alpha \nbeta\n"`. `\s` in a **Java string/text block** is an **escape representing U+0020**, not “any whitespace”.

**Watch out:** `\s` in **regex** is a different concept. To pass a regex whitespace class to `Pattern`, you usually write `"\\s"` in Java source. Do not confuse the two escaping layers.

An alternative is `\040` (octal escape for space), though `\s` expresses intent more clearly when preserving a trailing space in modern Java. Avoid `\u0020` in place of `\s` in text block source: Unicode escapes are processed early, so the resulting space can be treated as trailing incidental whitespace and stripped.

### 7.5. Backslash + newline is line continuation

```java
String text = """
        Java\
        17
        """;
```

yields `"Java17\n"`. A backslash at end of line prevents that newline **from appearing in the String**. This is a key case for compatibility tests: two source lines do not guarantee two lines in the resulting String.

### 7.6. Line terminators in text blocks are normalized to LF

The compiler normalizes line terminators of **text block source** to LF `\n`. Thus the same text block in source saved with CRLF on Windows or LF on Linux still produces a String with LF.

**Do not apply this rule to Strings read from files or networks.** When reading a file via `Files.readString`, CR/LF inside the file content are not automatically converted to LF under text-block rules. Only **Java source text-block syntax** undergoes that step.

**Do not use Java 14 preview mode in this example:** the syntax has been standard since JDK 15; testing Java 14 (if separate legacy maintenance is required) would involve that era's preview rules, not stable practices recommended today.

## 8. Line breaks: LF, CRLF, CR, and `System.lineSeparator()`

At the String level, Java clearly distinguishes:

```java
String lf = "a\nb\n";
String crlf = "a\r\nb\r\n";
String cr = "a\rb\r";
```

Their UTF-16 sequences differ. The fact that a terminal/editor displays two lines is a **rendering** detail, not identical String data.

### 8.1. Choose the rule by purpose

**Internal text specified as LF:** assert exact `"\n"`, even when running on Windows.

**Text emitted for the host platform:** if the spec genuinely requires host-native newlines, use `System.lineSeparator()`, and in tests compute expected from the same convention rather than hardcoding CRLF on all OSes.

**Protocols requiring CRLF:** use explicit `"\r\n"`; do not use `System.lineSeparator()`, because it will be LF on Linux/macOS.

**Comparing line contents when EOL does not matter:** intentionally normalize using:

```java
static String normalizeEol(String input) {
    return input.replace("\r\n", "\n").replace('\r', '\n');
}
```

Order matters: replace **CRLF first**, then standalone CR. Replacing CR with LF first turns CRLF into **two LFs**, changing the line count.

### 8.2. Keep format checks separate from content checks

A clean design uses **two assertions**:

- `assertEquals(expectedNormalized, normalizeEol(actual))` to verify content when EOL may vary.
- `assertEquals(expectedWireBytes, Files.readAllBytes(file))` if the product also requires exact byte formatting.

Do not normalize every golden snapshot inside one helper and forget that an exported partner file had to contain CRLF.

### 8.3. `String.lines()` does not preserve delimiters

`String.lines()` accepts LF, CR, and CRLF as line terminators and returns a stream of lines **with terminators stripped**. It does not emit a **new** empty line after a final terminator:

```java
System.out.println("x\n".lines().count()); // 1
System.out.println("".lines().count());    // 0
```

Hence `String.lines()` is great when you care “what is on each line”, but unsuitable when you care “how many CR/LF characters exist or whether a trailing LF is present”. Use `String.equals` or byte comparison for exactness.

### 8.4. `String.indent(0)` and `stripIndent()` also have side effects

`String.indent(0)` **does not necessarily preserve every line ending**; the API normalizes line terminators when producing output. `String.stripIndent()` removes incidental indentation/trailing whitespace per API rules while also normalizing line terminators.

Do not treat these two methods as “harmless steps” in checks requiring verbatim String data. Only use them when you **intentionally want normalized formatting**.

## 9. Whitespace: space, tab, NBSP, and trailing spaces

### 9.1. Space differs from tab, even when aligned in the same column

```java
String withTab = "col1\tcol2";
String withSpaces = "col1    col2";

System.out.println(withTab.equals(withSpaces)); // false
```

Tab is **U+0009**; spaces are multiple **U+0020**. Editors can set tab width to 2, 4, or 8 columns, so two strings can look identical in one UI and different in another. A TSV file requires real tabs; substituting spaces breaks column formatting.

### 9.2. Trailing whitespace can be valid data

```java
String expected = "name \n";
String actual = "name\n";
```

If an app generates a **fixed-width** format, or if a lesson tests `\s` in a text block, trailing spaces may need preservation. Use exact `equals` to detect discrepancies.

If a system only displays messages and agrees that trimming leading/trailing spaces is right, normalize **after explicitly stating the requirement**. Do not mix “strip extra whitespace” rules into tests that must preserve source formatting.

### 9.3. `trim()` and `strip()` do not share the same semantics

- `trim()` is a legacy API that strips leading/trailing characters in a code range up to U+0020; it is **not** a general Unicode whitespace normalizer.
- `strip()` uses `Character.isWhitespace` and handles Unicode per API rules; not every whitespace-looking character (such as certain non-breaking spaces) is necessarily removed.
- `stripIndent()` operates **line-by-line**, removing incidental indentation/trailing spaces; it is not just equivalent to whole-string `strip()`.
- `isBlank()` checks whether a String is empty or consists solely of `Character.isWhitespace` characters; that differs from “a string of 0 bytes”.

**Never test whitespace by replacing `" "` with `""`**, as that removes meaningful spaces and can even merge two tokens into one.

### 9.4. Invisible Unicode characters

Non-breaking space `U+00A0`, zero-width space `U+200B`, combining marks, and directional control characters can make one string **look identical** to another. When debugging:

1. Print code units/code points in hex.
2. Log UTF-16 length and, if needed, code point count.
3. Compare raw values before normalizing.
4. Check whether the specification permits any Unicode normalization.
5. Never assume “invisible characters” are harmless: they can affect IDs, signatures, search, or security.

## 10. Unicode: matching visual appearance does not prove equal bytes

Two strings:

```java
String combining = "e\u0301"; // letter e + combining acute
String precomposed = "\u00E9"; // é as a single code point

System.out.println(combining.equals(precomposed)); // false
```

look nearly like the same **é**, yet one holds two Unicode code points and the other holds one code point.

If **product requirements define canonical equivalence**, use:

```java
import java.text.Normalizer;

boolean equivalent = Normalizer.normalize(
        combining, Normalizer.Form.NFC).equals(
        Normalizer.normalize(precomposed, Normalizer.Form.NFC));
System.out.println(equivalent); // true
```

This snippet is **inside a method** with both variables declared. `Normalizer.Form.NFC` selects canonical composition. Never use Unicode normalization to silently alter payloads with signatures, checksums, or keys whose contract requires raw bytes.

### Code points are not quite graphemes

Strings with emojis can consist of multiple code points, such as skin tone modifiers, zero-width joiners, or regional indicators. One code point does not equal one glyph or “user-visible character”. For real UX testing, consider grapheme segmentation rules and font/rendering on target platforms.

**For Java String compatibility tests**, explicitly state whether tests compare **UTF-16 units, Unicode code points, canonical Unicode strings, or byte encodings**, rather than calling everything “character comparison”.

## 11. Files, charsets, and the difference between text and bytes

If strings match in memory yet file output differs across machines, inspect the **encoding layer**.

### 11.1. Writing and reading with an explicit charset

```java
Path file = Path.of("out.txt");
String value = "Xin chào\n";
Files.writeString(file, value, StandardCharsets.UTF_8);

String actual = Files.readString(file, StandardCharsets.UTF_8);
byte[] bytes = Files.readAllBytes(file);
```

This is a snippet inside a method declaring `throws IOException` or handling checked exceptions, importing `Path`, `Files`, and `StandardCharsets`. `Files.writeString`/`readString` were introduced in Java 11 and remain the standard choice. **They do not automatically convert CRLF to LF** under text-block rules; emitted bytes reflect the string and chosen charset.

To verify the file exactly:

```java
if (!java.util.Arrays.equals(
        value.getBytes(StandardCharsets.UTF_8), bytes)) {
    throw new AssertionError("file bytes differ");
}
```

### 11.2. Why avoid the default charset?

Java 18 (JEP 400) standardized UTF-8 as the default charset for many APIs and environments, yet a project may run on JDK 17 or special runtime configurations. Relying on the **default charset** can still cause unexpected mismatches across JDKs/OSes.

For files and protocols you design, always specify **`StandardCharsets.UTF_8` explicitly**. For data using a different format per real requirements, specify that charset; do not force UTF-8 onto files defined with another encoding.

### 11.3. BOM, newlines, and golden files

A UTF-8 file with a leading **BOM** `EF BB BF` and a UTF-8 file without BOM may display the same basic text, yet **their bytes differ**. Use byte-level assertions when the contract specifies BOMs. When reading with a parser, define an explicit BOM-handling policy instead of assuming Java always strips it.

Similarly, Git and editors can convert CRLF ↔ LF in test files, causing a **golden file** to change while Java logic stays constant. Configure repository newline rules for test fixtures, document encoding, and add byte-exact tests for artifacts where newlines are part of the protocol.

## 12. Writing JUnit tests for three compatibility modes

The JUnit Jupiter sample below **requires the JUnit Jupiter dependency** from the build tool; it is **not a standalone Java SE program** and is not executed code like `Main.java`.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.junit.jupiter.api.Test;

class StringCompatibilityTest {
    @Test
    void exactTextBlock() {
        String actual = """
                first\s
                second
                """;
        assertEquals("first \nsecond\n", actual);
    }

    @Test
    void exactWireBytes() {
        byte[] actual = "A\r\n".getBytes(StandardCharsets.UTF_8);
        assertArrayEquals(new byte[] {65, 13, 10}, actual);
    }

    @Test
    void allowedEolNormalization() {
        String windows = "x\r\ny\r\n";
        String unix = "x\ny\n";
        assertEquals(unix, normalizeEol(windows));
    }

    static String normalizeEol(String input) {
        return input.replace("\r\n", "\n").replace('\r', '\n');
    }
}
```

These three tests enforce **three distinct contracts**:

- `exactTextBlock` catches both the trailing space and the text block's final LF.
- `exactWireBytes` enforces exact CRLF bytes without normalization.
- `allowedEolNormalization` applies normalization only where explicitly allowed.

For tests that can fail due to whitespace, pair JUnit `assertEquals` with a helper reporting the **mismatch index and hex code unit**. Visual diff assertion libraries help, yet do not replace deciding “whether whitespace is significant”.

### Do not replace assertions with “contains” checks

```java
String actual = "done \n";

// Weak test if exactness is required:
assertTrue(actual.contains("done"));

// Proper test if contract forbids trailing space:
assertEquals("done\n", actual);
```

A `contains` test will PASS despite extra spaces, control characters, or unexpected content. Choose strictness matching output requirements.

## 13. Compatibility matrix: where to run, what to compare?

For a Java project running across multiple environments, a minimum matrix depending on the product can include:

| Environment | What to verify |
| --- | --- |
| JDK 17 on Windows | Text blocks, UTF-8, file outputs, paths, and app-generated CRLF |
| JDK 17 or 21 on Linux | Identical logic results, LF, and contract-compliant golden files |
| Current CI-supported JDK | No unintended changes when upgrading JDK |
| macOS (if product supported) | Same Unicode/string behavior, plus file/console rendering and locale checked |
| Artifacts read from network/partners | Exact charset, byte length, BOM, CRLF, and protocol escaping |
| Multilingual Unicode inputs | Combining characters, supplementary code points, special whitespace |
| Files touched by editors/formatters | Trailing spaces, tabs, indentation, line endings, final newline |

**Do not assert that every JDK yields identical stdout under all conditions**, especially if code depends on locale, default charset, timezone, or line separator. Instead, pin contractual choices—charset, locale, newline protocol—and check the actual Java version.

For text blocks, use **Java 17+ or the current JDK supported by the project**. If a project must run natively on Java 14, text block syntax in Java 14 was preview and **must not be treated as a standard Java 14 feature**. Keep expected strings as standard Java string literals with `\n` and run the corresponding comparisons; do not build new apps tied to legacy preview mode.

## 14. How to report failures clearly without cluttering test logs

With large String outputs, printing both entire text blocks often obscures whitespace errors. Build focused failure reports:

```text
Case: trailing-space check
Expected UTF-16 length: 6
Actual UTF-16 length:   5
First difference:       index 4
Expected unit:          U+0020
Actual unit:            U+000A
```

This is a self-explanatory report example for `"item \n"` vs `"item\n"`. Test contracts can add **line/column numbers** and a hex window around the mismatch for long strings. When analyzing emojis, clearly label the index unit as UTF-16 and optionally include code point index.

### Do not leak sensitive data in assertion messages

If inputs contain passwords, tokens, account numbers, health data, or user PII, **do not log full expected/actual strings**. Log test label, index, difference category, character counts, and appropriately masked/redacted details. Although hex dumps of full payloads help debugging, they still expose sensitive data.

### When should golden files be saved?

Golden files make sense when outputs are **stable formatted artifacts** such as SQL templates, formatted JSON text, code generators, text-based protocols, or document snapshots. Control:

- Charset and BOM.
- LF/CRLF/CR matching the contract.
- Presence/absence of a final newline.
- Trailing spaces/tabs.
- Unicode normalization policy.
- Format/schema version.
- How toolchains or editors alter files.
- Acceptance rationale whenever updating a golden file.

**Never auto-overwrite snapshots on test failure.** Before accepting a diff, check whether it is an intentional requirement change or a masked regression.

## 15. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Visually comparing in console | Consoles can render LF/CRLF, tabs, and NBSP alike | Print code unit/code point/byte hex |
| Using `trim()`/`strip()` on every assertion | Can erase significant whitespace | Compare exact first, normalize only per contract |
| Treating one `char` as one complete Unicode character | Supplementary code points take two UTF-16 units | Use `codePoints()` when needed |
| Using `String.length()` as UTF-8 byte length | UTF-8 uses 1–4 bytes/code point; UTF-16 differs | Encode and read `byte[].length` |
| Assuming visually identical Unicode passes `String.equals` | Combining vs precomposed use different code units | Specify NFC/NFD if comparison allows |
| Treating a tab as four spaces | Tab is U+0009, spaces are U+0020 | Test character by character |
| Forgetting trailing LF in text blocks | Closing delimiter on new line typically leaves LF | Assert expected includes `\n` |
| Forgetting `\s` on text block trailing space | Incidental trailing spaces are stripped by compiler | Use `\s` to preserve meaningful spaces |
| Moving text block closing delimiter arbitrarily | Incidental indentation level can change | Run exact string regression tests |
| Using `String.lines()` to check raw newlines | `lines()` strips delimiters and omits empty tail line | Compare raw Strings/bytes |
| Using `indent(0)` as a neutral transform | Can normalize line terminators | Use only when normalization is desired |
| Calling `replace("\r", "\n")` before `replace("\r\n", "\n")` | Turns CRLF into two LFs | Normalize CRLF before lone CR |
| Using `System.lineSeparator()` for protocols requiring CRLF | Line separator depends on platform | Use `"\r\n"` when protocol requires CRLF |
| Thinking Java 14 text blocks were final | Java 14 only had preview; final in Java 15 | Use stable JDK 17+ syntax |
| Relying on default charset in file tests | Can differ across JDK/OS/config | Specify `UTF_8` or contractual encoding |
| Testing only the string after decoding a file | Different bytes can still decode to accepted text | Add byte-level assertions when needed |
| Using `contains` instead of exact comparison | Misses extra characters/trailing newlines | Use `assertEquals` or exact helper |
| Deleting all whitespace to “fix” a test | Can corrupt messages/formatting | Clarify contract and fix source |

## 16. Practice exercises

**Exercise 1.** A text block is written:

```java
String value = """
        x
        """;
```

Is `value.equals("x")` or `value.equals("x\n")` true?

**Answer:** `value.equals("x\n")`, because the closing delimiter sits on the line after the content, leaving a trailing LF. To omit the trailing LF, place the closing delimiter appropriately or adjust source intentionally per contract and test exact equality.

**Exercise 2.** A test file is saved with CRLF on Windows and LF on Linux. When is normalizing allowed?

**Answer:** When requirements permit identical logical line content regardless of terminator. If the file is a wire protocol or byte format requiring CRLF, **do not normalize** when verifying bytes.

**Exercise 3.** Can `"a\tb"` and `"a    b"` be considered equal because an editor displays equal spacing?

**Answer:** Not under String equality. Treating them as equivalent requires an explicit tab-expansion rule; for TSV and structured data, the two strings have **different formats**.

**Exercise 4.** Why does `"x\n".lines().count()` return `1`, not `2`?

**Answer:** `lines()` emits lines with terminators stripped; the API does not create a new empty line after the final terminator.

**Exercise 5.** Do `"e\u0301"` and `"\u00E9"` return true for `equals`? When can they be treated as equivalent?

**Answer:** `equals` returns false because their code unit sequences differ. They can be treated as equivalent if the specification defines normalization (e.g., NFC) and the application applies that policy consistently before comparing.

**Exercise 6.** When writing a UTF-8 file, is `Files.readString(file, UTF_8).equals(expected)` enough to prove byte-level compatibility?

**Answer:** Not necessarily. If there is a contract on BOM, byte order, newline bytes, or binary layout, compare `Files.readAllBytes(file)` against expected bytes.

**Exercise 7.** What is the first mismatch between `"item \n"` and `"item\n"`?

**Answer:** At UTF-16 index `4`, expected `U+0020` (space) and actual `U+000A` (LF). Their lengths are `6` and `5`, respectively.

**Exercise 8.** If you want to maintain Java 17+ runnable code while keeping the module title “Java 14”, should you write samples enabling Java 14 preview flags?

**Answer:** No. Lessons preserve concepts introduced in the Java 14 timeframe along with **standardized/currently supported usage**. For text blocks, use the final Java 15 syntax on JDK 17+; do not teach old preview flags as modern development practice.

## 17. String compatibility testing checklist

1. **At what layer must outputs match:** UTF-16 units, Unicode code points, normalized text, or byte payload?
2. **Are line breaks significant:** LF, CRLF, CR, presence/absence of trailing newline?
3. **Is whitespace significant:** spaces, tabs, trailing spaces, indentation, blank lines, NBSP?
4. **Does the text block's value change when adjusting indentation/closing delimiter?**
5. **Are `\s` or line continuation `\` used intentionally and accurately?**
6. **Does code call `strip/trim/stripIndent/indent/lines` before tests and discard data needed for comparison?**
7. **Which Unicode normalization is required, if any?**
8. **Have code unit, code point, grapheme, and UTF-8 bytes been distinguished?**
9. **Do files/test fixtures have pinned charset, BOM, and line endings?**
10. **Do tests report hex code points/code units at the first mismatch index?**
11. **Are tests run on the JDKs/OSes actually supported by the product?**
12. **Is sensitive data protected in test logs?**
13. **Are “ignore difference” rules written explicitly from the specification rather than just to make tests PASS?**

**Conclusion:** String compatibility testing is not simply checking “whether two paragraphs look alike on screen”. In Java, `String.equals` checks actual UTF-16 content; CR/LF, tabs, spaces, trailing whitespace, and Unicode normalization can all alter results. **Text blocks became standard in Java 15**, with their own LF and incidental-whitespace rules. Start with **exact comparison**, normalize **only when the contract permits**, and test **bytes** when the product requires exact file/protocol formats.

### Official references still applicable

- [JEP 378 — Text Blocks (standard from Java 15)](https://openjdk.org/jeps/378).
- [Oracle — Programmer's Guide to Text Blocks](https://docs.oracle.com/en/java/javase/15/text-blocks/index.html).
- [Java SE 21 — String: length, lines, stripIndent, indent, codePoints](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html).
- [Java SE 21 — Character and Unicode code points](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Character.html).
- [Java SE 21 — Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html).
- [Java SE 21 — Files.writeString/readString/readAllBytes](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html).
- [JEP 400 — UTF-8 by Default from Java 18](https://openjdk.org/jeps/400).
- [Java Language Specification — Lexical Structure, Unicode Escapes and String/Text Block Literals](https://docs.oracle.com/javase/specs/jls/se21/html/jls-3.html).
