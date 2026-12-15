# Single-File Utility for Processing Unicode Text (Java 11)

## 1. Objectives and Scope

Build **a single Java source file** named `UnicodeTextTool.java`, runnable with Java 11, to process a UTF-8 text file according to the following workflow:

1. Accept input file path, output file path, and the `--strip-lines` option.
2. Read **explicitly as UTF-8**, independent of the operating system's default charset.
3. Normalize Unicode to **NFC** (Canonical Composition).
4. If `--strip-lines` is provided, strip whitespace at the **start/end of each line**, preserving the original line-break characters.
5. Write the result to a **new** UTF-8 file; do not automatically overwrite an existing file.
6. Report the number of Unicode code points, UTF-16 code units, and UTF-8 bytes of the **post-processed result**.

This is a small utility for text files that fit in memory. It does not transcode all document formats, does not perform Vietnamese word segmentation, does not remove emoji, and does not replace content safety validation workflows.

## 2. Three Easily Confused Concepts in Unicode

- **UTF-8 byte:** the file storage unit; a code point typically uses 1–4 bytes. Always specify `StandardCharsets.UTF_8` when reading/writing.
- **UTF-16 code unit:** the unit that `String.length()` counts in Java. Code points outside the BMP (for example `🙂`) require **two** code units (a surrogate pair).
- **Unicode code point:** a Unicode character value; use `codePointCount(0, text.length())` or `text.codePoints()` to count/iterate. A code point is **not necessarily** a single user-perceived character.

For example, `"🙂"` has 4 UTF-8 bytes, 2 UTF-16 code units, and 1 code point. The string `"e\u0301"` consists of the letter `e` and a combining acute accent (2 code points) but is usually displayed as a single character cluster. The flag emoji `🇻🇳` consists of two regional-indicator code points that users typically see as a single flag. Therefore, **code point count is not the number of grapheme clusters** (displayed character clusters); if you need to handle cursor positions, ZWJ emoji, or text segmentation compliant with the latest Unicode standard, you must use a verified grapheme breaker updated to the appropriate Unicode version.

In Java, avoid slicing strings at arbitrary `char` indices: doing so can split a surrogate pair in half. To iterate over each code point:

```java
String s = "A🙂";
s.codePoints().forEach(cp ->
        System.out.printf("U+%04X%n", cp));
```

Output:

```text
U+0041
U+1F642
```

`codePoints()` returns code point values in order; for `String` data containing unpaired/invalid surrogates, a separate validation policy is needed when ingesting untrusted input. Reading valid UTF-8 files with `Files.readString` avoids manually splitting bytes into `char`s.

## 3. Why Choose NFC?

Unicode allows multiple *canonically* equivalent representations. For instance, `"A\u0301"` (letter A and combining acute accent) is converted by NFC into `"Á"` (U+00C1). Normalization makes data more consistent when storing, displaying, and comparing text. Java supports this via `java.text.Normalizer`:

```java
String nfc = Normalizer.normalize(text, Normalizer.Form.NFC);
boolean alreadyNfc = Normalizer.isNormalized(text, Normalizer.Form.NFC);
```

- **NFC:** canonical composition, applied by default by this utility; it does not mean stripping diacritics or converting all characters to ASCII.
- **NFD:** canonical decomposition; useful when a problem genuinely needs to work with combining marks.
- **NFKC/NFKD:** also include *compatibility* transformations, which can alter the visual form and representational meaning (for example, `①` becomes `1` under NFKC). Do not use them arbitrarily on text that must preserve its original characteristics.

NFC does **not** remove visually confusable characters, does not verify identity, does not replace homograph/phishing defenses, and does not automatically resolve case differences. Case conversion in natural language also depends on `Locale`; therefore, the utility does not force all text to lowercase.

## 4. Complete Program: `UnicodeTextTool.java`

Put all of the following code into a single file named `UnicodeTextTool.java`. The code uses APIs still supported in modern Java and runs on **JDK 11 and later**; no external libraries are required.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.text.Normalizer;

public final class UnicodeTextTool {
    private UnicodeTextTool() {
    }

    public static void main(String[] args) {
        if (args.length < 2 || args.length > 3
                || (args.length == 3 && !"--strip-lines".equals(args[2]))) {
            System.err.println(
                    "Usage: java UnicodeTextTool.java <input.txt> <output.txt> [--strip-lines]");
            System.exit(2);
            return;
        }

        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);

        try {
            // Read strictly as UTF-8; malformed byte sequences cause an IOException.
            String text = Files.readString(input, StandardCharsets.UTF_8);

            // Canonical normalization so equivalent representations are more consistent.
            String result = Normalizer.normalize(text, Normalizer.Form.NFC);

            if (args.length == 3) {
                result = stripLines(result);
            }

            // CREATE_NEW prevents overwriting: output must not already exist.
            Files.writeString(
                    output,
                    result,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE);

            System.out.println("Saved: " + output);
            System.out.println(
                    "Code points: " + result.codePointCount(0, result.length()));
            System.out.println("UTF-16 code units: " + result.length());
            System.out.println(
                    "UTF-8 bytes: " + result.getBytes(StandardCharsets.UTF_8).length);
        } catch (IOException e) {
            System.err.println("I/O error: " + e.getMessage());
            System.exit(1);
        }
    }

    // Only trim whitespace at the boundaries of each line; preserve line breaks.
    private static String stripLines(String text) {
        StringBuilder out = new StringBuilder(text.length());
        int from = 0;
        int i = 0;

        while (i < text.length()) {
            char c = text.charAt(i);

            // All line-break characters are in the BMP and occupy a single char.
            boolean lineBreak = c == '\r' || c == '\n'
                    || c == '\u0085' || c == '\u2028' || c == '\u2029';

            if (!lineBreak) {
                i++;
                continue;
            }

            out.append(text.substring(from, i).strip());

            if (c == '\r' && i + 1 < text.length()
                    && text.charAt(i + 1) == '\n') {
                out.append("\r\n");
                i += 2;
            } else {
                out.append(c);
                i++;
            }
            from = i;
        }

        out.append(text.substring(from).strip());
        return out.toString();
    }
}
```

**Analysis of points that must be kept accurate:**

1. `Path.of`, `Files.readString`, and `Files.writeString` are all available in Java 11. Specifying the charset explicitly ensures consistent results on Windows, Linux, and macOS.
2. `Normalizer.Form.NFC` handles canonical relationships on the string *before* writing. Do not use `String.replace` to manually replace Vietnamese diacritics: it is very easy to miss Unicode combinations.
3. `String.strip()` (Java 11) uses `Character.isWhitespace` criteria. It handles many Unicode whitespace characters better than the legacy `trim()`, **but does not include every whitespace character**: for example, NBSP U+00A0 is normally preserved. Do not claim that `strip()` removes all Unicode whitespace.
4. `stripLines` handles CR (`\r`), LF (`\n`), CRLF pairs, NEL (U+0085), LINE SEPARATOR (U+2028), and PARAGRAPH SEPARATOR (U+2029). It only trims whitespace at both ends of each line's content, **preserving the original line-break sequence** and keeping blank lines. Only enable this option when losing leading/trailing whitespace on lines is acceptable.
5. `StandardOpenOption.CREATE_NEW` causes the command to fail if the destination file already exists, preventing accidental data overwrites. The parent directory of the output must exist. The source file is not modified.
6. Counts and byte sizes are measured on the **transformed string**. `getBytes(UTF_8).length` measures actual UTF-8 bytes; do not use `length()` to infer byte size.
7. Read/write errors (missing input file, malformed UTF-8, insufficient permissions, existing destination, etc.) are reported to `stderr` with exit code `1`; argument syntax errors exit with code `2`. Do not swallow errors and print a success message.

**Intentional limitations:** `Files.readString` holds the entire content in memory. For very large files, consider streaming with `BufferedReader`/`BufferedWriter` with an explicit charset and design carefully when Unicode combining sequences cross chunk boundaries. Do not apply NFC over arbitrary byte chunks because a combining mark may reside in the next chunk. Do not add implicit transcoding or silent BOM removal: if U+FEFF appears at the start, this program treats it as content and preserves it.

## 5. Running as a Single-File Program

From the directory containing `UnicodeTextTool.java` and `input.txt`:

```bash
# JDK 11+: run the source file directly without a separate javac command
java UnicodeTextTool.java input.txt output.txt

# Or compile and run in the traditional way
javac UnicodeTextTool.java
java UnicodeTextTool input.txt output2.txt

# Only when you want to strip whitespace from both ends of each line
java UnicodeTextTool.java input.txt output3.txt --strip-lines
```

`output.txt`, `output2.txt`, and `output3.txt` are **new paths that do not yet exist**. When re-running, change the output path or proactively delete the old output file beforehand; the utility does not overwrite.

To test combining Unicode accurately, create `input.txt` containing **exactly** three components, with no line breaks: the letter `A` (U+0041), combining acute accent (U+0301), and the emoji `🙂` (U+1F642). You can create it using JDK 11's JShell:

```java
java.nio.file.Files.writeString(
        java.nio.file.Path.of("input.txt"),
        "A\u0301\uD83D\uDE42",
        java.nio.charset.StandardCharsets.UTF_8);
```

The snippet above is an **expression for JShell**, not a standalone Java program. Open `jshell` and enter the expression; or create a UTF-8 file with that exact content using an appropriate editor.

Run:

```bash
java UnicodeTextTool.java input.txt output.txt
```

Assuming `output.txt` does not exist yet, exact stdout is:

```text
Saved: output.txt
Code points: 2
UTF-16 code units: 3
UTF-8 bytes: 6
```

Because NFC converts `A + U+0301` into `Á` (2 bytes in UTF-8), while `🙂` takes 4 UTF-8 bytes and occupies 2 UTF-16 code units. The resulting file content is `Á🙂`, with no newline.

## 6. Test Cases Worth Running

| Test case | Input/flag | What to verify |
| --- | --- | --- |
| Vietnamese combining diacritics | `A\u0301` | NFC produces `Á`; canonical representations are composed. |
| Non-BMP emoji | `🙂` | 1 code point, 2 UTF-16 code units, 4 UTF-8 bytes. |
| Windows lines | `"  A  \r\n  B  \r\n"` and `--strip-lines` | Produces `"A\r\nB\r\n"`, preserving CRLF and trailing newline. |
| Linux/macOS lines | `"  A \n  B  "` and `--strip-lines` | Produces `"A\nB"`. |
| NBSP | `"\u00A0A\u00A0"` and `--strip-lines` | NBSP remains; `strip()` does not remove every `Space_Separator`. |
| Compatibility character | `①` | NFC does not turn it into `1`; that is an NFKC transformation. |
| Existing destination file | Re-run with same `output.txt` | Reports I/O error; does not overwrite the file. |
| Invalid UTF-8 bytes | File containing invalid UTF-8 byte sequence | Reading fails; does not emit a "success" result with silent replacement characters. |
| Empty file | Empty input, nonexistent output | Creates empty output, all three counts equal 0. |
| Content with meaningful spaces | `"  code  "` | Do not pass `--strip-lines` when original whitespace must be preserved. |

Compare **bytes** when testing line endings or NFC; visual inspection does not prove two encoded strings are identical. You can use `Files.readAllBytes(Path.of("output.txt"))` and print hex, or an OS byte-comparison tool.

## 7. Common Pitfalls and How to Apply Correctly

- **Using `charAt(i)` to iterate "character by character".** `char` is a UTF-16 code unit; for non-BMP emoji, the two halves of a surrogate pair must not be treated as two independent code points. Use `codePoints()`, or `codePointAt` combined with `Character.charCount` when needed.
- **Assuming NFC normalization strips diacritics.** NFC preserves orthographic information and only unifies canonical representations. Diacritic-insensitive search requires a separate policy and test suite.
- **Assuming bytes = characters = `length()`.** These are three distinct concepts. A single emoji or combining diacritic is enough to skew statistics.
- **Forgetting to specify UTF-8 when reading/writing.** Relying on the default charset causes program behavior to vary across environments.
- **Joining lines with `String.lines()` + `Collectors.joining("\n")` while thinking formatting is preserved.** That approach can convert CRLF to LF and drop a trailing newline. This implementation intentionally preserves the original line-break characters.
- **Automatically applying case folding or NFKC to all inputs.** Case conversion is locale-dependent; compatibility normalization can alter original information. Add them only when data requirements explicitly allow it.
- **Using code point indices as caret/selection offsets in UIs.** A single grapheme can consist of multiple code points. Text editing tasks require an appropriate grapheme cluster algorithm.
- **Overwriting output or chunking arbitrarily for huge files.** Choose a clear destination-file policy; Unicode normalization and graphemes are not necessarily independent across chunk boundaries.

**You have completed this hands-on exercise when:** the program runs on JDK 11+, produces valid UTF-8 output, normalizes to NFC, preserves line breaks with `--strip-lines`, counts the `Á🙂` example accurately, reports errors clearly, and does not overwrite existing files.