# Round-Trip Testing with Both Strings and Bytes to Detect Data Loss

## 1. Objective: Proving Data Crosses a Boundary Without Loss

In the **JAVA_VERSION_JAVA18** module, Java 18 standardizes UTF-8 as the default charset for APIs affected by [JEP 400](https://openjdk.org/jeps/400). This change remains useful on modern JDKs, yet **UTF-8 by default does not guarantee that bytes from a file, classpath resource, child process, or HTTP were produced as UTF-8**. Therefore, when testing a text-processing pipeline, you must verify both the **encoding contract** and any actual transformations.

This lesson belongs to the **Encoding Verification** chapter and focuses on **round-trip** testing:

- **String check:** does the text after encoding, transmitting/storing, and decoding equal the exact input text?
- **Byte check:** does the stored/transmitted byte sequence equal the expected byte sequence, and does decoding followed by re-encoding preserve every byte?
- **Validity check:** do the input bytes decode cleanly under the agreed charset? Does the input string encode without replacing invalid characters?
- **Independent check:** compare against canonical strings or known reference byte vectors to avoid two bugs canceling each other out.

Here, "preservation" is defined strictly as required: **text preservation** requires the exact same sequence of Unicode code units in a Java `String`; **byte preservation** requires every byte to match identically, including BOM and line endings. Some systems require only semantic equivalence, but when the goal is detecting data loss, start with strict equality before allowing contract-approved transformations.

## 2. Two Kinds of Round-Trips and Four Observable Outcomes

### 2.1. String-Initiated Round-Trip

```text
Original String S
   │
   ├── encode with charset C ──> byte[] B
   │                               │
   │                               ├── write to file / HTTP / pipe / resource
   │                               │
   │                               └── byte[] B' read from destination
   │                                       │
   │                               decode with charset C
   │                                       │
   └────────────────────────────> String S'
```

Conditions to check:

- `S.equals(S')`: the **string** remains intact, including Vietnamese diacritics, emoji, combining marks, and whitespace.
- `Arrays.equals(B, B')`: bytes at the destination match the bytes produced from the original string.
- `Arrays.equals(B', encode(S', C))`: decoding and re-encoding does not alter the received bytes.

Check all three conditions, because an intermediate step might alter the byte format while still parsing back into a string that looks "right."

### 2.2. Byte-Initiated Round-Trip

```text
Original byte[] B ── strict decode (C) ──> String S
    ^                                         │
    └──────────────── strict encode (C) ──────┘
                        byte[] B'
```

The condition `Arrays.equals(B, B')` proves that bytes **valid under charset C** are preserved across decoding and re-encoding. However, this test **does not confirm that charset C matches the intended meaning of the data** if you chose C mistakenly. You also need reference text or the sender's contract.

For example, the UTF-8 bytes `c3 a9` represent the character `é`. If mistakenly decoded as ISO-8859-1, you get the string `Ã©`; encoding that wrong string back to ISO-8859-1 still yields the exact two bytes `c3 a9`. **A byte round-trip can pass while the text is wrong.**

### 2.3. Diagnostic Matrix

| String vs. canonical `S` | Bytes vs. canonical `B` | Interpretation |
| --- | --- | --- |
| Equal | Equal | Passes both contracts under test. |
| Equal | Different | Text is still interpreted properly, but byte representation changed—e.g., UTF-8 converted to another charset, newline changed, or BOM added/stripped in a preprocessing layer before string comparison. |
| Different | Equal | Same bytes, different decoding/interpretation; inspect charset, decoder, and parsing layer. |
| Different | Different | Both text and bytes were altered; isolate boundary by boundary. |

The matrix is meaningful only when canonical `S`, canonical `B`, and the decoding path are well defined. If you derive "expected values" from already corrupted data, both checks can falsely report a pass.

## 3. Canonical Data That Catches Subtle Bugs

Use a fixture covering diverse character types and line structures:

```java
import java.util.List;

String original = String.join("\n", List.of(
        "ASCII|Hello 123",
        "VI|Tôi đang học Java 18",
        "NFC|é",
        "NFD|e\u0301",
        "EMOJI|🚀",
        "",             // Genuinely empty line
        " ",            // Line containing a single space
        "END|OK"
)) + "\n";             // Trailing LF regardless of OS
```

Fixture rules:

1. Charset is **`StandardCharsets.UTF_8`**; no BOM.
2. Eight lines in the exact order shown in code; the sixth line (`index 5`) is empty, and the next (`index 6`) contains one space.
3. All line terminators are LF `\n` (byte `0a`); there is one LF after `END|OK`.
4. `"NFC|é"` uses U+00E9 and `"NFD|e\u0301"` uses U+0065 combined with U+0301. These two Unicode representations **do not share the same bytes**, even though the glyphs after the prefix may look identical.
5. Any normalization or line-ending conversion must be tracked explicitly; do not automatically call `strip()`, `trim()`, or `Normalizer.normalize()` before comparison.

A few **independent byte vectors** to catch misapplied charset contracts:

| Input | UTF-8 hex | Meaning |
| --- | --- | --- |
| `A` | `41` | Plain ASCII. |
| `é` (U+00E9) | `c3 a9` | Precomposed character. |
| `e\u0301` (U+0065, U+0301) | `65 cc 81` | Base letter plus combining mark. |
| `🚀` (U+1F680) | `f0 9f 9a 80` | Non-BMP code point, two UTF-16 code units. |
| `\n` | `0a` | Line ending with LF. |
| `\r\n` | `0d 0a` | Two-byte CRLF, distinct from LF. |

For `"🚀"`, `String.length()` returns **2**, `codePointCount(0, length())` returns **1**, and the UTF-8 byte count is **4**. Never use `String` length in place of protocol or file byte counts.

## 4. Complete Verification Suite on Java 18+

The following is a standalone class using APIs that remain relevant on modern JDKs. It creates a UTF-8/LF file, runs both string → byte → string and byte → string → byte checks, and verifies errors that must not be ignored. Save the code as `RoundTripAudit.java` in UTF-8.

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Normalizer;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.List;

public final class RoundTripAudit {
    private static final Path FILE = Path.of("roundtrip-utf8-lf.txt");

    public static void main(String[] args) throws Exception {
        String original = String.join("\n", List.of(
                "ASCII|Hello 123",
                "VI|Tôi đang học Java 18",
                "NFC|é",
                "NFD|e\u0301",
                "EMOJI|🚀",
                "",
                " ",
                "END|OK"
        )) + "\n";

        // Golden bytes: output contract is UTF-8, no BOM, LF line endings.
        byte[] expected = encodeUtf8Strict(original);
        Files.write(FILE, expected);

        // File boundary: compare BYTES read from destination with expected BYTES.
        byte[] actual = Files.readAllBytes(FILE);
        requireSameBytes("File", expected, actual);

        // Direction 1: String -> UTF-8 -> String; compare full String.
        String restored = decodeUtf8Strict(actual);
        require(original.equals(restored),
                "Characters lost or altered across file boundary");

        // Direction 2: UTF-8 bytes -> String -> UTF-8 bytes.
        byte[] encodedAgain = encodeUtf8Strict(restored);
        requireSameBytes("Decode/encode", actual, encodedAgain);

        // Known byte vectors independent of the newly written file.
        requireHex("A", "41");
        requireHex("é", "c3a9");
        requireHex("e\u0301", "65cc81");
        requireHex("🚀", "f09f9a80");

        // Line structure and whitespace are also data.
        List<String> lines = Files.readAllLines(FILE, StandardCharsets.UTF_8);
        require(lines.size() == 8, "Must have exactly 8 lines");
        require(lines.get(5).isEmpty(), "Empty line lost");
        require(lines.get(6).equals(" "), "Single-space line lost");
        int lfCount = 0;
        for (byte b : actual) {
            if (b == 0x0A) lfCount++;
            require(b != 0x0D, "CR detected instead of LF");
        }
        require(lfCount == 8 && actual[actual.length - 1] == 0x0A,
                "Wrong LF count or missing trailing LF");
        require(!startsWithUtf8Bom(actual), "File contains unexpected BOM");

        // Unicode normalization and CRLF are measurable byte changes.
        String normalized = Normalizer.normalize(
                original, Normalizer.Form.NFC);
        require(!Arrays.equals(expected, encodeUtf8Strict(normalized)),
                "Unexpectedly failed to detect NFC change");
        require(!Arrays.equals(expected,
                        encodeUtf8Strict(original.replace("\n", "\r\n"))),
                "Unexpectedly failed to detect LF/CRLF change");

        // Both invalid input cases must be rejected rather than silently replaced.
        expectInvalidUtf8();
        expectInvalidUtf16();

        // Byte round-trip passes with wrong charset: canonical string is required.
        byte[] utf8EAcute = HexFormat.of().parseHex("c3a9");
        String wrong = new String(utf8EAcute, StandardCharsets.ISO_8859_1);
        require(Arrays.equals(utf8EAcute,
                wrong.getBytes(StandardCharsets.ISO_8859_1)),
                "Example should preserve bytes under the wrong charset");
        require(!wrong.equals("é"),
                "Example should show text is wrong despite identical bytes");

        System.out.println("PASS: preserved string and "
                + actual.length + " UTF-8 bytes via " + FILE);
    }

    private static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes)).toString();
    }

    private static byte[] encodeUtf8Strict(String value)
            throws CharacterCodingException {
        ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .encode(CharBuffer.wrap(value));

        byte[] bytes = new byte[encoded.remaining()];
        encoded.get(bytes);
        return bytes;
    }

    private static void requireHex(String text, String expectedHex)
            throws CharacterCodingException {
        String actualHex = HexFormat.of().formatHex(encodeUtf8Strict(text));
        require(actualHex.equals(expectedHex),
                "Wrong UTF-8 for " + text + ": " + actualHex);
    }

    private static boolean startsWithUtf8Bom(byte[] bytes) {
        return bytes.length >= 3
                && (bytes[0] & 0xFF) == 0xEF
                && (bytes[1] & 0xFF) == 0xBB
                && (bytes[2] & 0xFF) == 0xBF;
    }

    private static void requireSameBytes(
            String where, byte[] expected, byte[] actual) {
        int i = Arrays.mismatch(expected, actual);
        if (i >= 0) {
            throw new AssertionError(where + " differs at byte offset " + i
                    + " (expected=" + byteAt(expected, i)
                    + ", actual=" + byteAt(actual, i) + ")"
                    + "; lengths=" + expected.length + "/" + actual.length);
        }
    }

    private static String byteAt(byte[] array, int index) {
        return index >= array.length ? "<EOF>"
                : "0x" + HexFormat.of().toHexDigits(array[index]);
    }

    private static void expectInvalidUtf8() throws Exception {
        byte[] broken = {(byte) 0xC3, 0x28};
        try {
            decodeUtf8Strict(broken);
            throw new AssertionError("Accepted malformed UTF-8");
        } catch (CharacterCodingException expected) {
            // PASS: c3 28 is an invalid UTF-8 byte sequence.
        }
    }

    private static void expectInvalidUtf16() throws Exception {
        // Lone U+D800: high surrogate without a low surrogate.
        String broken = String.valueOf((char) 0xD800);
        try {
            encodeUtf8Strict(broken);
            throw new AssertionError("Encoded lone surrogate");
        } catch (CharacterCodingException expected) {
            // PASS: avoid silently substituting '?' or replacement bytes.
        }
    }

    private static void require(boolean valid, String reason) {
        if (!valid) throw new AssertionError(reason);
    }
}
```

Compile and run in the directory containing the source file:

```bash
javac -encoding UTF-8 RoundTripAudit.java
java RoundTripAudit
```

When passing, the program prints `PASS`, the actual byte count, and the relative path of the written fixture. If anything fails, an `AssertionError` or `CharacterCodingException` is thrown immediately at the check. With `requireSameBytes`, the error message reports the **first differing byte offset** and the values on both sides, helping pinpoint where in the pipeline the divergence occurred. This is a learning example; when integrating into a project, use your project's test framework and temporary file management.

### 4.1. Why Use Strict `CharsetDecoder` and `CharsetEncoder`?

The convenient calls:

```java
String text = new String(bytes, StandardCharsets.UTF_8);
byte[] output = text.getBytes(StandardCharsets.UTF_8);
```

can **replace unrepresentable data** instead of throwing an error:

- In the byte → string direction, `new String(bytes, UTF_8)` replaces malformed UTF-8 sequences with U+FFFD (`�`). For example, `c3 28` can become `�(`; re-encoding cannot recover the original two bytes.
- In the string → byte direction, a `String` containing a **lone surrogate** (such as U+D800 without a following low surrogate) does not represent a valid Unicode code point. `getBytes(UTF_8)` typically replaces the invalid data when encoding.

Therefore, in **data-loss** verification tests, set `CodingErrorAction.REPORT` on both the decoder and encoder. If a pipeline is allowed to replace invalid characters under a defined policy, test that replacement policy as an **intentional** outcome while retaining the original bytes for investigation.

### 4.2. Why Are External Reference Bytes Needed Alongside Round-Trips?

`expected = encodeUtf8Strict(original)` and `encodedAgain = encodeUtf8Strict(restored)` both rely on the running encoder. As long as both sides consistently use the same wrong charset, byte → string → byte can still pass.

The vectors `é → c3 a9`, `e\u0301 → 65 cc 81`, and `🚀 → f0 9f 9a 80` are **pre-known** UTF-8 values. They provide an independent checkpoint; when integrating real systems, you need a **golden file/sample bytes** specified by the format contract. If a peer API delivers only input bytes without reference text, you can verify only that the bytes are valid UTF-8 and that round-tripping does not drop bytes; **you cannot prove by yourself that the sender understood the content properly**.

## 5. Counterexamples: Passing Round-Trips Can Still Lose Data

### 5.1. Bytes Preserved, String Corrupted

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HexFormat;

byte[] utf8Bytes = HexFormat.of().parseHex("c3a9"); // "é" in UTF-8
String wrongText = new String(
        utf8Bytes, StandardCharsets.ISO_8859_1);    // "Ã©"
byte[] roundTrip = wrongText.getBytes(StandardCharsets.ISO_8859_1);

System.out.println(Arrays.equals(utf8Bytes, roundTrip)); // true
System.out.println(wrongText.equals("é"));                // false
```

Hence you must compare the string against a **trusted source** and know the sender's charset. Do not use `Arrays.equals` alone to conclude that text was decoded properly.

### 5.2. Strings Look Visually Identical Yet Have Different Bytes

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Arrays;

String composed = "é";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false
System.out.println(Arrays.equals(
        composed.getBytes(StandardCharsets.UTF_8),
        decomposed.getBytes(StandardCharsets.UTF_8))); // false
System.out.println(Normalizer.normalize(
        decomposed, Normalizer.Form.NFC).equals(composed)); // true
```

NFC/NFD normalization is useful in text processing, yet **it is a transformation**. If a format requires byte preservation, mutations must be flagged; if the contract requires NFC normalization, **normalize at the designated step** and compare against expected post-normalization data.

### 5.3. Empty Data or Whitespace Stripped

```java
"".isEmpty();  // true
" ".isEmpty(); // false
" ".isBlank(); // true
```

Operations like `trim()`, `strip()`, and `filter(String::isBlank)` can prevent data from being preserved. The difference between `""` and `" "` is easily hidden in logs. For line-oriented content, verify **line count, empty line positions, and newline bytes**; `Files.readAllLines` does not reveal whether original newlines were LF or CRLF because line terminators are removed.

### 5.4. Re-read Text Matches, Line-Ending Bytes Differ

Two files containing:

```text
41 0a 42 0a       # "A\nB\n" using LF
41 0d 0a 42 0d 0a # "A\r\nB\r\n" using CRLF
```

can both yield the line list `["A", "B"]` via `Files.readAllLines`, yet their bytes differ. If the contract requires LF, compare raw bytes. A similar case is a leading UTF-8 BOM `ef bb bf`: a reader layer may strip the BOM before handing text to the application, erasing information about the source file.

### 5.5. Text Round-Trip Passes, Wire Format Is Wrong

Suppose both sender and receiver use UTF-16 for a Vietnamese string: `S.equals(S')` may hold, yet the protocol requires UTF-8. In that case, the transmitted bytes violate the contract. Check `B` right at the **transport boundary**, not only the decoded string.

## 6. Applying the Same Principle Across All Four Boundaries

| Boundary | Where to capture raw bytes? | Where to get the string for comparison? | Discrepancies to watch for |
| --- | --- | --- | --- |
| **File** | `Files.readAllBytes(path)` | `decodeUtf8Strict(bytes)` or a charset-bound reader | BOM, CRLF, non-UTF-8 legacy files, truncated data. |
| **Classpath/JAR** | `getResourceAsStream(...).readAllBytes()` | Decode using the resource's specified charset | Build tool altering encoding, wrong resource path, `.properties` rules differing from plain text. |
| **Child process** | `Process.getInputStream()` and `getErrorStream()` | Decode each pipe per the child program's contract | Custom locale/charset, neglected `stderr` causing deadlock, mixed binary output. |
| **HTTP** | `HttpResponse.BodyHandlers.ofByteArray()` | Decode after transport layers per `Content-Type`/format | Wrong `charset`, altered body bytes, `Content-Encoding` compression, byte length differing from char count. |

When testing compressed HTTP, clarify whether you are comparing **decompressed body bytes** or **compressed wire bytes**, because the two layers have different contracts. For JSON, a parser may turn escapes (`"\u00e9"`) into `é`; two JSON payloads may be semantically equivalent while differing in bytes. Your test must specify whether it checks **JSON semantics** or **payload bytes**.

Similarly, `Charset.defaultCharset()` from Java 18 onward is typically UTF-8, but it does not dictate the charset of existing files, external programs, or protocols. Write `StandardCharsets.UTF_8` at boundary points when the format truly is UTF-8. For other formats, use the exact charset specified by the contract.

## 7. Procedure for Pinpointing Where Data Loss Occurs

When a check fails, do not merely print a long string to the console, because the terminal might misrender it. Diagnose in order:

1. **Lock down the canonical source:** record the reference string, charset, BOM policy, LF/CRLF rules, Unicode normalization, and trusted sample bytes.
2. **Capture bytes before and after each boundary:** using `Files.readAllBytes`, process input streams, HTTP byte bodies, or resource streams. Use `HexFormat` or a digest to compare; digests detect differences but do not pinpoint the differing byte offset.
3. **Read with a strict decoder:** if a `CharacterCodingException` occurs, report the failure right at the boundary containing the invalid bytes; do not continue relying on a string patched with `�`.
4. **Compare strings verbatim:** use `String.equals` and, when needed, list code points via `String.codePoints()` to distinguish combining marks, non-BMP characters, or invisible characters.
5. **Compare bytes and find the first differing offset:** `Arrays.mismatch` identifies the differing position; check for a leading BOM, `0d 0a` instead of `0a`, truncated bytes, or another charset.
6. **Verify allowed transformations:** if normalization or canonicalization is required, compare both versions **at each specific stage**, without hiding byte mutations by checking only the final text.

Compact logging example for bytes and code points that does not depend on terminal fonts:

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

String value = "e\u0301🚀";
String bytesHex = HexFormat.of().formatHex(
        value.getBytes(StandardCharsets.UTF_8));
String codePoints = value.codePoints()
        .mapToObj(cp -> String.format("U+%04X", cp))
        .reduce((a, b) -> a + " " + b)
        .orElse("(empty)");
System.out.println("bytes=" + bytesHex);
System.out.println("codePoints=" + codePoints);
// bytes=65cc81f09f9a80
// codePoints=U+0065 U+0301 U+1F680
```

## 8. Exercises and Evaluation Criteria

1. **Data loss on decode:** take bytes `c3 28`, try `new String(bytes, UTF_8)` and `decodeUtf8Strict(bytes)`. Compare the resulting string, re-encoded bytes, and exception. Expected result: the strict decoder rejects the malformed bytes.
2. **Data loss on encode:** create `String.valueOf((char) 0xD800)`, try `getBytes(UTF_8)` and `encodeUtf8Strict`. Expected result: the strict encoder rejects the lone surrogate.
3. **Unintended normalization:** replace `e\u0301` with `é` in the fixture. Exact byte comparison must report a mismatch; an NFC normalization check may match after normalization if the contract permits it.
4. **Newline alteration:** change LF to CRLF. `Files.readAllLines` may still return the same list of lines, yet byte comparison and LF/CR validation must fail.
5. **Wrong charset passing byte round-trip:** pass bytes `c3 a9` through an ISO-8859-1 decoder and encoder. Confirm that the bytes remain unchanged while the string differs from `é`, then fix the decoder to UTF-8.
6. **Switching transport channels:** use the canonical file as a classpath resource, a child process's `stdout`, or an HTTP body. Check both bytes and strings at every point; state clearly which party determines the charset.

**Completion criteria:** you detect at least three distinct kinds of discrepancies (malformed bytes, normalized Unicode, and altered newlines), explain a case where **byte round-trip passes yet the string is wrong**, and produce both byte and string evidence at every boundary. This is how to verify **real-world data preservation** when applying Java 18's default UTF-8 change on modern JDKs.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope and impact of default UTF-8 since Java 18.
- [Java SE `CharsetDecoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [`CharsetEncoder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): decoding/encoding with error-reporting actions.
- [Java SE `Arrays.mismatch`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html): finding the first differing offset.
- [Unicode Standard Annex #15 — Normalization Forms](https://www.unicode.org/reports/tr15/): semantics of NFC, NFD, and normalization forms.
