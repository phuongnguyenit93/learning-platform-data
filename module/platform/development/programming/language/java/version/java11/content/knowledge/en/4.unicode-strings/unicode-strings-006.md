# LF, CR, CRLF, and Trailing-Line Rules in Java 11

**Parent topic:** Unicode Strings  
**Objective:** Understand the three common line-ending styles accurately, how Java 11 splits lines and represents the final line, distinguish line terminators from characters/encodings, and handle text data across operating systems without accidentally losing information.

LF, CR, and CRLF remain essential knowledge in modern Java. Bugs from mixing line-ending styles often surface in testing, file processing, service communication, Git, data imports, and string comparisons. This lesson uses standard APIs that work on Java 11 and remain applicable on newer JDKs, without relying on outdated text-handling approaches.

## 1. What are LF, CR, and CRLF?

| Symbol | Unicode code | Java string literal | Meaning in text | Character count |
|---|---|---|---|---:|
| LF (Line Feed) | U+000A | `"\n"` | LF newline character | 1 |
| CR (Carriage Return) | U+000D | `"\r"` | Carriage return character, also treated as a line terminator when processing text | 1 |
| CRLF | U+000D then U+000A | `"\r\n"` | A line-ending sequence consisting of consecutive CR and LF | 2 |
| EOF (End of File) | Not a Unicode character | No escape sequence | End-of-data state, **not** a line terminator | 0 |

**Core point:** `\r\n` consists of **two characters**, but when Java splits text into lines under the LF/CR/CRLF rule, the adjacent pair is counted as **one line terminator**. Do not split CRLF into two independent line breaks.

In Java source code, `"\n"` represents **one actual LF character** in the runtime string; `\` and `n` are merely escape syntax in source code. Likewise, `"\r"` is CR, and `"\r\n"` is CR followed by LF. In contrast, `"\\n"` contains two visible characters: a backslash and the letter `n`. Distinguishing these is crucial when reading logs or debugging strings.

As a conceptual illustration, the notation in the block below is only to make line breaks visible, **not** a file containing literal `\` and `n` characters:

```text
A\nB        : LF between A and B
A\rB        : CR between A and B
A\r\nB      : CRLF between A and B
A           : no terminator after A
A\n         : A with a trailing line terminator
```

**Do not equate Unicode with encoding:** LF/CR are defined by code points U+000A/U+000D. When written in UTF-8, they have bytes `0A` / `0D`, while CRLF has `0D 0A`. In another encoding such as UTF-16, the byte encoding differs. Whether LF/CRLF exists in a Java `String` is a **character** concern; bytes on disk or over the network depend on the charset.

## 2. How does a line terminator differ from the “last line”?

Three concepts are frequently mixed up:

- **Line content:** the text between two terminators, excluding `\r`/`\n` once split with `String.lines()`.
- **Line terminator:** one of LF, CR, or CRLF following a line's content, or following an empty line.
- **End of string / end of file (EOF):** reaching the end of data. EOF can occur **immediately after a terminator**, or after content characters **with no terminator**.

Therefore:

- `"A"`: has one line `A` **without** a terminator.
- `"A\n"`: has one line `A` **with** an LF terminator.
- `"A\r\n"`: has one line `A` **with** a CRLF terminator.
- `"A\n\n"`: has line `A`, followed by an **empty line terminated by LF**; it does not automatically generate a third line after the final LF.
- `""`: empty text, yielding zero lines when calling `String.lines()`.
- `"\n"`: has **one empty line** terminated by LF.

In some text editors, users may see the cursor on the "next blank line" after a trailing LF. That is a display/editing choice; it is **not** a reason to assume `String.lines()` returns an extra trailing empty element.

### Truth table for `String.lines()` in Java 11

| Source string (written as Java literal) | Elements of `lines()` | Line count | Has trailing terminator? |
|---|---|---:|---|
| `""` | No elements | 0 | No |
| `"A"` | `["A"]` | 1 | No |
| `"A\n"` | `["A"]` | 1 | Yes, LF |
| `"A\r"` | `["A"]` | 1 | Yes, CR |
| `"A\r\n"` | `["A"]` | 1 | Yes, CRLF |
| `"A\nB"` | `["A", "B"]` | 2 | No |
| `"A\n\nB"` | `["A", "", "B"]` | 3 | No |
| `"A\n\n"` | `["A", ""]` | 2 | Yes, LF |
| `"\n"` | `[""]` | 1 | Yes, LF |
| `"\r\n"` | `[""]` | 1 | Yes, CRLF |

**Consequence:** `lines().count()` is the number of elements the API identifies under its rules, **not** a raw count of `\n` characters, and even less sufficient to answer whether text ends with a newline. The two strings `"A"` and `"A\n"` both produce a single element `"A"`, yet differ in byte comparisons, diffs, or formats requiring a trailing terminator.

## 3. Exact rules of `String.lines()` (Java 11)

`String.lines()`, introduced in Java 11, returns `Stream<String>`. It recognizes the following three cases as line terminators:

1. A single LF: `\n`.
2. A single CR: `\r`.
3. A CR immediately followed by LF: `\r\n`.

When splitting lines, the terminator is **stripped from** each substring. A trailing LF/CR/CRLF does not create a spurious final empty element. However, a **genuine empty line between two terminators** remains an empty element. An empty input string produces an empty stream.

The API splits at the `String` level; it does not open files, convert charsets, or preserve information about "whether this line ended with LF or CRLF". It fits tasks that need **the content of each line**, such as parsing multiline text or skipping blank lines per business logic.

### Example 1 — verifying edge cases with a runnable program

Save the full program as **`LineBreakDemo.java`**:

```java
import java.util.stream.Collectors;

public class LineBreakDemo {
    private static void inspect(String label, String text) {
        var values = text.lines()
                .map(line -> "<" + line + ">")
                .collect(Collectors.toList());

        boolean terminated = text.endsWith("\n") || text.endsWith("\r");

        System.out.println(label + ": count=" + values.size()
                + ", values=" + values + ", terminated=" + terminated);
    }

    public static void main(String[] args) {
        inspect("empty", "");
        inspect("noTerm", "A");
        inspect("LF", "A\n");
        inspect("CR", "A\r");
        inspect("CRLF", "A\r\n");
        inspect("middle", "A\n\nB");
        inspect("doubleEnd", "A\n\n");
        inspect("onlyLF", "\n");
    }
}
```

Compile and run on JDK 11 or a newer JDK supporting target 11:

```bash
javac --release 11 -encoding UTF-8 LineBreakDemo.java
java LineBreakDemo
```

Verified output:

```text
empty: count=0, values=[], terminated=false
noTerm: count=1, values=[<A>], terminated=false
LF: count=1, values=[<A>], terminated=true
CR: count=1, values=[<A>], terminated=true
CRLF: count=1, values=[<A>], terminated=true
middle: count=3, values=[<A>, <>, <B>], terminated=false
doubleEnd: count=2, values=[<A>, <>], terminated=true
onlyLF: count=1, values=[<>], terminated=true
```

The `<...>` markers in the list are symbols **added by the program when printing**, to make empty elements `<>` easy to spot; they are not part of the line content. The `terminated` column checks separately whether the end of the string has a CR or LF character. It is still `true` for CRLF because the string ends with LF.

### When you need the exact trailing terminator type

You cannot deduce it from an already split `String.lines()`, because terminators are discarded. Inspect the **original string** before normalizing:

```java
static String finalTerminator(String raw) {
    if (raw.endsWith("\r\n")) return "CRLF";
    if (raw.endsWith("\n")) return "LF";
    if (raw.endsWith("\r")) return "CR";
    return "NONE";
}
```

This is a **method snippet** that must be placed inside a class; it is not a standalone runnable program. **Check CRLF before LF** because a string ending with CRLF also ends with LF. For `""` or `"A"`, the result is `NONE`. If the requirement is to preserve **every terminator at every position**, keep the original input string or write a scanner recording both each line's content and terminator; checking the final character only tells you the final terminator.

## 4. Why is a Unicode line separator not synonymous with LF/CR/CRLF?

Unicode has other code points related to line breaking, for example:

- U+0085 — NEXT LINE (NEL).
- U+2028 — LINE SEPARATOR (LS).
- U+2029 — PARAGRAPH SEPARATOR (PS).

**In Java 11, `String.lines()` recognizes only LF, CR, and CRLF per the API contract**; it does not split on U+0085, U+2028, or U+2029. Do not deduce that "Unicode string" means "every Unicode code point denoting a line break is handled by `lines()`".

If a problem genuinely requires splitting on a broader set of Unicode line-break characters, Java regex provides `\R`, meaning *Unicode linebreak sequence*, which includes CRLF and other breaks per the `java.util.regex.Pattern` documentation. The string literal syntax to use that regex is `"\\R"`: two backslashes in Java code produce one backslash passed to the regex engine.

### Example 2 — difference between `lines()` and `split("\\R", -1)`

Save the following program as **`UnicodeLineDemo.java`**:

```java
public class UnicodeLineDemo {
    public static void main(String[] args) {
        String unicodeLineSeparator = "A" + (char) 0x2028 + "B";

        System.out.println("String.lines: "
                + unicodeLineSeparator.lines().count());

        System.out.println("Regex split: "
                + unicodeLineSeparator.split("\\R", -1).length);

        System.out.println("Empty split: "
                + "".split("\\R", -1).length);

        System.out.println("Final split: "
                + "A\r\n".split("\\R", -1).length);
    }
}
```

```bash
javac --release 11 -encoding UTF-8 UnicodeLineDemo.java
java UnicodeLineDemo
```

```text
String.lines: 1
Regex split: 2
Empty split: 1
Final split: 2
```

Explanation of each output line:

- U+2028 sits between `A` and `B`. `String.lines()` returns **one** line because it does not treat U+2028 as a terminator; regex `\R` splits it into **two** parts.
- `split("\\R", -1)` on `""` returns an array containing **one empty string**, differing from the empty stream returned by `"".lines()`.
- The `-1` limit parameter preserves **trailing empty elements**: `"A\r\n"` splits into `["A", ""]`. This is the result of **splitting a string by delimiter**; do not automatically equate the trailing empty element with an additional content line under `String.lines()` rules.

**Choose the tool for the actual requirement:** `lines()` for LF/CR/CRLF line content; `split("\\R", -1)` for splitting on the broader Unicode linebreak set while preserving trailing segments; a custom scanner when every separator type and its position must be preserved accurately.

## 5. Reading text from files: charset and line endings are two independent concerns

In Java 11, commonly used APIs:

| API | Data obtained | Terminator info preserved? | When to use |
|---|---|---|---|
| `Files.readString(path, UTF_8)` | Entire `String`, preserving `\r`/`\n` in content | Yes, if you keep the original string | Files small enough to load into RAM |
| `Files.lines(path, UTF_8)` | `Stream<String>` line by line | No; separators are stripped | Large files, sequential processing pipelines |
| `BufferedReader.readLine()` | One line, or `null` at EOF | No | When reading sequentially with manual loop control |
| `String.lines()` | `Stream<String>` from an existing `String` | No; separators are stripped | Input is already a string |
| `Files.writeString(path, text, UTF_8)` | Writes string to file | Yes; writes according to existing CR/LF characters in the string | Controlled text writing |

`Files.readString` and `Files.writeString` in Java 11 default to UTF-8 when using the overload without a charset; writing `StandardCharsets.UTF_8` explicitly often helps others read and maintain code clearly. Reading/writing with the right charset **does not automatically convert** CRLF to LF or vice versa.

`Files.lines(...)` and `BufferedReader.readLine()` treat LF, CR, and CRLF as line terminators per their API contracts and strip them from returned lines. A stream from `Files.lines` holds an I/O resource and must be closed with `try-with-resources`. Do not keep the stream open after the method finishes.

The snippet below is an **excerpt inside a method** where `path` already exists and `Files` and `StandardCharsets` are imported:

```java
try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.count();
    System.out.println(count);
}
```

If you need to **know whether the original string had a trailing newline**, read verbatim or use a character-level reader that tracks terminator state. Do not rely solely on `BufferedReader.readLine()` or `Files.lines()` and guess the separator type afterward, because that information has already been lost.

**Common example:** a file `A\r\nB\n` has two content lines according to `lines()`, yet contains one CRLF and one LF. Reading via a line-based API and joining back with `"\n"` will not reconstruct the original bytes/characters, even though each line's content is identical.

## 6. Actively choosing line endings when producing output

Each environment has text display/writing conventions; an application should choose according to the **output contract**, not assume every platform uses one style.

- `System.lineSeparator()` returns the line separator of the JDK runtime environment (typically LF on Unix/Linux/macOS and CRLF on Windows). It fits text intended specifically for local tools/OS.
- `System.out.println(...)` and `BufferedWriter.newLine()` use the environment's newline rule. They cannot be used as proof of whether source data contained LF or CRLF.
- `writer.write("\n")` or `Files.writeString(path, "A\nB\n", UTF_8)` writes **explicit LF**, regardless of the machine.
- When a protocol or data format mandates LF or CRLF specifically, produce that exact sequence per the technical specification; do not substitute the machine-dependent `System.lineSeparator()`.
- Do not arbitrarily change separators in external files that must preserve original bytes/formatting (digital signatures, checksums, snapshots, diff payloads, or strictly formatted interchange data).

**Distinguish three different places:** the line endings of the `.java` source file, the `"\n"` inside a runtime string value, and the line ending `println` writes to the terminal **do not have to be the same**. The compiler interprets escapes in string literals; the OS/editor decides how source files are saved; the terminal may apply its own display rules.

If an API requires "a line ending with LF", write `"value\n"`. If it requires "a line with no terminator", write `"value"`. Do not add or drop a trailing character just because `lines().count()` returns the same value.

## 7. Normalizing CRLF/CR to LF while preserving trailing newlines

In some cases, you want to normalize **free-form text** to LF for easier comparison, processing, or writing snapshots. Under the LF/CR/CRLF rule, normalization can be performed as:

```java
String normalized = original.replace("\r\n", "\n")
        .replace('\r', '\n');
```

Order is crucial for understanding and proving correctness: first replace **every CRLF pair** with one LF, then replace **standalone CR** with LF. This transformation neither adds nor removes logical terminators: `"A\r\n"` becomes `"A\n"`; `"A\r"` becomes `"A\n"`; `"A"` stays `"A"`; `"A\r\n\r\n"` becomes `"A\n\n"`. Existing LF sequences remain unchanged; running normalization again yields the same result.

This approach normalizes only **CR, LF, CRLF**. It does not interpret U+0085/U+2028/U+2029 as LF; it does not apply Unicode normalization forms; it does not manipulate raw binary bytes. For large files, consider streaming/buffered processing instead of holding the whole file in RAM.

### Example 3 — reading, normalizing, and writing UTF-8

Save as **`NormalizeTextDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class NormalizeTextDemo {
    private static String visible(String value) {
        return value.replace("\\", "\\\\")
                .replace("\r", "\\r")
                .replace("\n", "\\n");
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("line-ending-", ".txt");

        try {
            Files.writeString(path, "A\r\nB\rC\n", StandardCharsets.UTF_8);

            String original = Files.readString(path, StandardCharsets.UTF_8);
            String normalized = original.replace("\r\n", "\n")
                    .replace('\r', '\n');

            Files.writeString(path, normalized, StandardCharsets.UTF_8);

            System.out.println("before: " + visible(original));
            System.out.println("after : " + visible(normalized));
            System.out.println("lines : " + normalized.lines().count());
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
```

```bash
javac --release 11 -encoding UTF-8 NormalizeTextDemo.java
java NormalizeTextDemo
```

Verified output; the `\r`/`\n` markers in the output are produced by the `visible` method so control characters are visible:

```text
before: A\r\nB\rC\n
after : A\nB\nC\n
lines : 3
```

In the example, a temporary file is created automatically and deleted in `finally`. The program preserves **the presence of a trailing newline** while normalizing all three separator types to LF. For real user files, overwrite only when that is a confirmed requirement; keep backups or use a safe write strategy if data loss carries consequences.

### Why not normalize using `lines().collect(joining("\n"))`?

Suppose `raw = "A\n\n"`:

- `raw.lines()` produces two elements `"A"` and `""`.
- `Collectors.joining("\n")` joins them into `"A\n"`.
- The new string **is missing one LF** compared to the original string, losing information about the empty line with a trailing terminator.

Similarly, `"A\n"` passed through `lines()` and then `joining("\n")` becomes `"A"`, losing the trailing newline. Therefore, a line-splitting pipeline is good for processing **line contents**, but is not the default tool for preserving EOL structure. If verbatim normalization is required, transform CRLF/CR characters directly as above or use a separator-preserving parser.

## 8. Common scenarios and sound decisions

### 8.1 Receiving multiline text from forms/APIs

Copy/pasted data can contain LF, CRLF, or CR. If the system stores a canonical form, define a policy—for example, normalizing CRLF/CR to LF at the input boundary **after validating that the data is ordinary text**. Content validation (line count, length, disallowing blank lines, etc.) then runs on the normalized form, keeping results consistent.

If a field allows only a single line (account name, identifier, header value, etc.), check and reject CR/LF characters when invalid. Do not inadvertently allow CR/LF injection into logs, headers, or formats with their own control syntax.

### 8.2 File comparison, snapshot creation, and testing

`assertEquals("A\n", actual)` distinguishes `"A\n"` from `"A\r\n"` and `"A"`. When a test fails, print special characters escaped or inspect code points/bytes instead of just glancing at the terminal. If system specifications **allow** equivalent line endings, normalize both sides before comparing. If you are testing an exact payload/protocol, **do not** normalize because doing so hides real bugs.

For text snapshots, standardizing charset and line endings across the repo/tests makes results less OS-dependent. When you genuinely require "always has a trailing LF", check separately with `endsWith("\n")`; if you need to distinguish LF from CRLF, use a classifier like `finalTerminator(...)`.

### 8.3 Team collaboration with Git

Git can convert line endings in text files during checkout/check-in based on configuration. Repository rules can be described via `.gitattributes` to prevent unintended EOL conversions, for example:

```gitattributes
* text=auto
*.sh text eol=lf
*.bat text eol=crlf
```

This is only a **policy example**: choose settings appropriate for your project. Unwanted LF/CRLF differences clutter diffs and affect scripts or snapshots. However, this does not change `String.lines()` rules once the program receives a string. Inspect both repository contents and the working tree when diagnosing cross-OS issues.

### 8.4 When to preserve original EOL?

Preserve verbatim when verifying checksums, signatures, byte-for-byte matches, externally imposed formats, or user files being edited without altering unrelated lines. `String.lines()`/`BufferedReader.readLine()` alone are insufficient here because they discard separators. If you need to edit a single line while preserving mixed EOLs per line, design a parser returning both `text` and `terminator` (LF/CR/CRLF/NONE), then serialize using the stored terminator.

## 9. Common errors and how to avoid them

| Mistake | Why it is wrong | Correct approach |
|---|---|---|
| Thinking CRLF creates two lines | CRLF is one terminator made of two characters | Recognize `\r\n` pairs before handling individual characters |
| Counting `\n` and equating it with `lines().count()` | Standalone CR also ends a line; EOF does not create a phantom line | Use `lines()` to count content lines per API, check EOL separately |
| Thinking `"A\n"` has two elements in `lines()` | Trailing terminator does not create a new empty element | Result is one element `"A"` |
| Stripping all empty lines and thinking data is intact | Changes line count and document structure | Filter empty lines only when business requirements allow |
| Using `split("\n")` on CRLF data | `\r` can remain attached to the end of elements | Use `lines()` for LF/CR/CRLF, or a contract-compliant parser |
| Using `split("\\R")` and expecting trailing empties to be kept | Default `split` limit `0` drops trailing empty elements | Use `split("\\R", -1)` when you want to keep trailing empty elements |
| Thinking `String.lines()` splits U+2028 | Java 11 recognizes only LF/CR/CRLF | If broader Unicode line breaks are needed, use regex `\R` or custom rules |
| Joining with `joining("\n")` and claiming the file is unchanged | Loses original EOL types and possibly the trailing newline | Preserve raw text or store separators separately |
| Using `System.lineSeparator()` in every format | Output depends on environment, potentially violating the contract | Use fixed LF/CRLF when required by the format |
| Reading large files with `Files.readString` then `lines()` | Can consume large amounts of RAM | Use streams/buffers and close resources |
| Drawing conclusions from terminal display | Terminals/editors may not distinguish CR, LF, CRLF | Print escapes or inspect exact bytes/chars |
| Modifying newlines in binary or signed files | Changing bytes corrupts data/contracts | Verify data type and requirements before normalizing |

## 10. Practice exercises

**Exercise 1 — predict the output.** For each string `""`, `"\r\n"`, `"A\rB\n"`, and `"A\n\n"`, predict the number of elements from `lines()`, whether an empty element exists, and which delimiter terminates the string. Then verify with `LineBreakDemo`.

**Answer:** 0; 1 empty line with trailing CRLF; 2 lines `A`/`B` with trailing LF; 2 lines `A`/empty with trailing LF, respectively. None generate an extra line after the final terminator.

**Exercise 2 — clarify the meaning of "last line".** Why do `"A"` and `"A\n"` yield the same `List<String>` when collected from `lines()`, yet can yield different checksums? **Answer:** `lines()` discards terminator characters; checksums operate on raw data, so the extra LF changes the data.

**Exercise 3 — controlled normalization.** Given `"A\r\nB\rC\n"`, recognize LF/CRLF/CR and convert to LF, **without losing the trailing newline**. State the result. **Answer:** `"A\nB\nC\n"`. After normalization there are three lines and still one trailing LF.

**Exercise 4 — Unicode difference.** Consider the string `"A" + (char) 0x2028 + "B"`. How do `lines().count()` and `split("\\R", -1).length` differ? **Answer:** 1 and 2 respectively on Java 11, because `String.lines()` does not split on U+2028, whereas regex `\R` recognizes it.

**Exercise 5 — project scenario.** A test passes on Linux but fails on Windows because an API writes files with `System.lineSeparator()` while the snapshot expects LF. The fix depends on the **data contract**: if the snapshot specifies LF, emit LF explicitly; if platform EOL is genuinely allowed, normalize data in assertions and test business behavior separately. Do not "patch" it by stripping all newlines and losing meaning.

## 11. Official API documentation

- [Java SE 11 — String](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html): contracts of `lines()`, `isBlank()`, and string operations.
- [Java SE 11 — Pattern](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/regex/Pattern.html): `\R` (Unicode linebreak matcher), regex syntax.
- [Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, `lines`.
- [Java SE 11 — BufferedReader](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/BufferedReader.html): `readLine()` and line terminators.
- [Java SE 11 — System](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/System.html): `lineSeparator()`.

**Takeaway when applying:** Determine whether you need **line contents** or **verbatim text including terminators**. `String.lines()` is the right tool for the first need; reading and keeping the raw string or using a terminator-preserving parser meets the second. LF/CRLF normalization should be performed only when data rules allow.