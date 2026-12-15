# Auditing Unicode Text, Locales, and ZIP Archives with Java 17+

## 1. Practice Objectives

A Java application can read a file successfully yet still process **wrong contents**: UTF-8 strings with silently substituted characters, two strings that look identical yet fail equality checks, numbers and dates formatted under another locale, or ZIP filenames that are misinterpreted, collide after normalization, or contain dangerous paths. This practice combines three areas—**Unicode, locales, and ZIP**—to audit data deliberately.

You will build the tool `UnicodeLocaleZipAudit.java`, running on **JDK 17+**, with these commands:

```text
java UnicodeLocaleZipAudit demo
java UnicodeLocaleZipAudit text <utf8-file-path>
java UnicodeLocaleZipAudit locale
java UnicodeLocaleZipAudit zip <zip-file-path>
```

- **`demo`:** creates sample UTF-8 and ZIP files in a temporary directory, tests normalization, decoding, locale formatting, CRC/size, and cleans up temp files.
- **`text`:** strictly validates UTF-8 (without silently replacing invalid data), reports byte count, UTF-16 `char` count, and code points, and detects BOM and NFC status.
- **`locale`:** demonstrates that a single number renders differently depending on `Locale`, verifies parse/format round-trips, sorts text with `Collator` per locale, and highlights differences in case-conversion rules.
- **`zip`:** iterates ZIP entries, validates entry names, enforces resource limits, computes CRC-32 and uncompressed bytes directly, strictly checks UTF-8 on text entries, and detects collisions after NFC normalization.

**Scope and principles:** this is an **audit/read-only** tool; it does not extract entries to disk. It demonstrates a specific validation profile and does not replace antivirus scanning, signature verification, full-format ZIP auditing, or production-safe extraction systems.

APIs used include `java.nio.charset`, `java.text.Normalizer`, `java.text.Collator`, `java.util.Locale`, `java.util.zip`, and `java.nio.file`. These remain current Java SE APIs; the topic sits under Java 7 for foundational knowledge, while the code targets Java 17+.

## 2. Distinctions to Make Before Auditing

| Concept | Example | Key fact |
| --- | --- | --- |
| **Byte** | UTF-8 of `é` is typically 2 bytes | Unit of files, streams, and checksums |
| **UTF-16 code unit** (`char`) | Non-BMP characters use a surrogate pair (2 `char`s) | `String.length()` counts UTF-16 units |
| **Unicode code point** | `U+1F31F` (🌟) is one code point | `String.codePointCount(...)` does not count visible characters |
| **Grapheme cluster** | A base letter + combining marks may form one visible cluster | Does not always match one code point |
| **Encoding / charset** | `UTF-8`, `UTF-16` | Maps strings to bytes and back |
| **Normalization** | `"café"` and `"cafe\u0301"` | Two strings can differ in bytes yet be canonically equivalent in Unicode |
| **Locale** | `vi-VN`, `en-US`, `tr-TR` | Rules for formatting, sorting, casing, and regional representation |
| **ZIP entry name** | `docs/café.txt` | Entry name carries charset/UTF-8 flag; cannot be assumed a safe path |
| **ZIP CRC-32** | CRC of uncompressed bytes | Detects certain accidental corruption, does not prove origin |

**Three different layers of "equality":**

1. **Byte equality:** stored bytes match identically; useful for checksums, signatures, and file comparison.
2. **Canonical Unicode equivalence:** NFC/NFD representations can differ in bytes yet yield identical normalized strings.
3. **Linguistic comparison (collation):** `Collator` may treat certain accents or case differences as equivalent at a chosen strength. This is **user-facing comparison**, not a substitute for byte comparison or secure identifier checks.

Therefore, asking whether "two text documents are the same" requires a **verification definition**: by bytes, by Unicode after NFC, after newline conversion, or under a specific locale/collation?

## 3. UTF-8: Readable Does Not Mean Valid

### 3.1. Always specify the charset explicitly

`Files.readString(path, StandardCharsets.UTF_8)` or `InputStreamReader(stream, StandardCharsets.UTF_8)` are common choices. Since JDK 18 (JEP 400), UTF-8 is the default charset across many standard Java SE setups, yet code targeting Java 17, custom JDKs, or specialized environments should still **specify `StandardCharsets.UTF_8` explicitly**.

For data requiring validation, define the policy for **invalid UTF-8** bytes. `CharsetDecoder` and `CodingErrorAction` provide:

- `REPORT`: fails with `CharacterCodingException` on malformed/unmappable input;
- `REPLACE`: substitutes replacement characters, easily hiding error origins;
- `IGNORE`: drops invalid bytes/sequences, silently altering contents.

For auditing, use **`REPORT` for both malformed and unmappable inputs**. For instance, bytes `C3 28` do not form a valid UTF-8 sequence, so the program must reject them rather than turning them into seemingly valid text.

### 3.2. Why not use `new String(bytes, UTF_8)` to validate?

`new String(byte[], Charset)` may replace invalid bytes with a default replacement character instead of throwing an error to the caller. Thus, while convenient for general conversion, it is **not a strict validation check** proving input is valid UTF-8. Use a `CharsetDecoder` configured with `REPORT` or an API with equivalent error semantics.

**Example memory limit:** the `text` command caps input at **1 MiB** before reading and decoding in RAM. For large logs, implement streaming decoding with buffers that handle multi-byte UTF-8 sequences split across chunks; never raise the limit arbitrarily and call `readAllBytes()` on untrusted input.

## 4. Normalization: NFC and NFD Are Not Cosmetic Edits

Unicode allows certain characters to be represented in multiple ways:

```java
String precomposed = "caf\u00E9";
String decomposed  = "cafe\u0301";
System.out.println(precomposed.equals(decomposed)); // false
System.out.println(
        java.text.Normalizer.normalize(
                decomposed, java.text.Normalizer.Form.NFC)
                .equals(precomposed));             // true
```

This is an **illustrative snippet inside a method**, not a standalone program. Both strings can render identically as "café" on screen yet differ in code point count, UTF-16 code unit count, and UTF-8 bytes.

Common normalization forms:

| Form | Purpose | Notes |
| --- | --- | --- |
| **NFC** | Canonical composition; generally suited for storage and ordinary text comparison | Does not strip accents or lowercase text |
| **NFD** | Canonical decomposition | Can produce multiple code points for one grapheme |
| **NFKC** | Compatibility composition | Can collapse distinct representational variants; **do not apply blindly** to legal text, passwords, or proper names |
| **NFKD** | Compatibility decomposition | Likewise can lose representational distinctions |

For ZIP filenames, a sensible policy is **flagging non-NFC names** and rejecting **two entries whose names collide after NFC**, because they can collapse to the same filename once a target system normalizes them. Still, **NFC does not solve all filename conflicts**: case sensitivity, Unicode case folding, OS-forbidden characters, Windows device names, trailing dots, and symlinks each need explicit rules if actually extracting.

**Never auto-normalize uploaded contents before computing checksums.** CRC/SHA over raw bytes and checksums over normalized contents are different things. If business rules require canonical text comparisons, keep both raw bytes and normalization rules explicit.

## 5. Locale: Formatting and Comparison Differ from Byte Checks

### 5.1. Working with `Locale`

`Locale.forLanguageTag("vi-VN")` creates a locale using BCP 47 without relying on the process default locale. Key APIs:

- `NumberFormat.getNumberInstance(locale)`: formats/parses numbers using regional conventions.
- `DateTimeFormatter.ofLocalizedDate(style).withLocale(locale)`: formats dates using locale data; time zones must be handled **separately** via `ZoneId` when needed.
- `Collator.getInstance(locale)`: linguistically compares/sorts strings. `Collator.PRIMARY`, `SECONDARY`, and `TERTIARY` control which level of difference is considered.
- `String.toUpperCase(locale)` / `toLowerCase(locale)`: converts case per language rules. Turkish "i" differs from English casing rules.
- `Locale.ROOT`: language-neutral locale, useful for programmatic protocol/structural tokens, yet **does not replace** Unicode case folding or identifier security rules.

### 5.2. Do not hard-code a single formatted string

The number `12345.5` may render with different grouping and decimal separators depending on locale, locale data providers, CLDR/JDK versions, and runtime images. Notably, a trimmed runtime created with `jlink` can omit locale data. Therefore, **verify round-trips using the same locale's formatter and parser** rather than asserting a fixed Vietnamese string across all JDKs.

`NumberFormat.parse(...)` can accept a valid **prefix** while ignoring trailing invalid text. To validate the full input, pass a `ParsePosition` and assert `position.getIndex() == input.length()`. For currency amounts and business numbers, add precision, rounding, currency, and accepted-format checks; never use locale formatters as the sole parser for machine-to-machine protocols.

### 5.3. Collation is not data identity

`Collator` fits sorting user names or titles by locale, yet should never serve at `PRIMARY` strength as a unique key for usernames or data signature checks. At lower strengths, distinct strings can compare equal. Collation data can also change across JDK/provider versions; for strictly reproducible cross-system ordering, record algorithm versions/rules or use a standardized independent comparison rule.

## 6. ZIP: Three Areas to Verify

A ZIP archive holds multiple entries with names, metadata, and content bytes. "Opening the ZIP succeeded" only proves certain headers could be parsed, not that the archive is trustworthy.

### 6.1. Entry names and paths

ZIP names typically use `/` as separator and are **not paths already verified safe by the JVM**. Examples this audit profile rejects:

```text
../../secrets.txt
/absolute/secret.txt
C:/private/data.txt
docs\..\outside.txt
docs//data.txt
docs/./data.txt
docs/../data.txt
```

This code does not extract files, yet still checks these names before reporting "PASS". Checking `normalize`/`startsWith` is an additional step when **actually extracting**, and alone is insufficient against symlink races inside a destination directory mutated concurrently by another actor.

### 6.2. Reading bytes to compute CRC-32 and size directly

`ZipFile` can list entries and open an `InputStream` for each entry. Never assume every code path reading via `ZipFile.getInputStream` **already checks CRC for you**. This profile reads **every uncompressed byte**, updates a `CRC32`, and compares against `ZipEntry.getCrc()`; actual bytes read are likewise compared against `ZipEntry.getSize()`.

**CRC-32 detects accidental corruption, not malicious tampering.** An attacker can modify data and recompute CRC. When proof of origin or tamper-evident integrity is required, verify a signed SHA-256 manifest or signatures from a trusted channel.

### 6.3. Resource limits and ZIP bombs

To prevent a tiny archive from expanding into massive data, the demo program sets bounds:

| Limit | Demo value | Meaning |
| --- | ---: | --- |
| Entry count | 10,000 | Prevents scanning unbounded entry counts |
| Uncompressed bytes per entry | 32 MiB | Prevents a single entry from exhausting quota |
| Total uncompressed bytes across entries | 64 MiB | Caps total uncompressed size |
| Input ZIP file size | 64 MiB | Avoids opening overly large archives in practice |
| Text entries `.txt`/`.csv`/`.json` | 1 MiB per entry | Bounds text decoded in RAM |

These values **are not Java defaults** and do not replace limits tailored to real business needs. The code enforces **actual bytes in the read loop** in addition to declared metadata. If a system processes nested ZIPs, enforce a **cumulative budget across all nesting levels** plus CPU/time limits; the program below does not open nested ZIPs.

**ZIP64** represents sizes/entry counts beyond classic ZIP limits when supported by the runtime; it **does not** eliminate ZIP bomb risks or memory/disk budgets. Current `java.util.zip` docs treat ZIP64 support as implementation-optional. On specific runtimes, verify compatibility with partner archives.

## 7. Complete Java 17+ Code: `UnicodeLocaleZipAudit.java`

Save all code below as **`UnicodeLocaleZipAudit.java`**, compiled with `javac -encoding UTF-8`. The tool has a standalone `main` needing no libraries beyond Java SE. Demo limit constants sit at the top of the class so they are easy to find and adjust for business requirements.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.Collator;
import java.text.Normalizer;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

public final class UnicodeLocaleZipAudit {
    private static final int MAX_TEXT_BYTES = 1 * 1024 * 1024;
    private static final long MAX_ZIP_BYTES = 64L * 1024 * 1024;
    private static final long MAX_ENTRY_BYTES = 32L * 1024 * 1024;
    private static final long MAX_TOTAL_BYTES = 64L * 1024 * 1024;
    private static final int MAX_ENTRIES = 10_000;

    private UnicodeLocaleZipAudit() { }

    private record TextReport(
            int bytes, int utf16Units, int codePoints,
            boolean normalizedNfc, boolean hasBom) { }

    private record ZipReport(
            int entries, int textEntries, long uncompressedBytes,
            int nonNfcNames, int nonNfcTextEntries) { }

    public static void main(String[] args) {
        try {
            if (args.length == 0) {
                demo();
                return;
            }
            switch (args[0]) {
                case "demo" -> {
                    requireCount(args, 1);
                    demo();
                }
                case "text" -> {
                    requireCount(args, 2);
                    TextReport r = inspectText(Path.of(args[1]));
                    printTextReport(r);
                }
                case "locale" -> {
                    requireCount(args, 1);
                    localeReport();
                }
                case "zip" -> {
                    requireCount(args, 2);
                    printZipReport(inspectZip(Path.of(args[1])));
                }
                default -> throw new IllegalArgumentException(
                        "Unknown command: " + args[0]);
            }
        } catch (IOException | IllegalArgumentException ex) {
            System.err.println("Error: " + ex.getMessage());
            System.exit(1);
        }
    }

    private static void requireCount(String[] args, int expected) {
        if (args.length != expected) {
            throw new IllegalArgumentException(
                    "Expected " + (expected - 1)
                    + " argument(s) after " + args[0]);
        }
    }

    private static String decodeStrictUtf8(byte[] input)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(input))
                .toString();
    }

    private static TextReport analyzeText(byte[] bytes)
            throws CharacterCodingException {
        String text = decodeStrictUtf8(bytes);
        return new TextReport(
                bytes.length,
                text.length(),
                text.codePointCount(0, text.length()),
                Normalizer.isNormalized(text, Normalizer.Form.NFC),
                text.startsWith("\uFEFF"));
    }

    private static byte[] readBoundedText(Path path)
            throws IOException {
        try (InputStream input = Files.newInputStream(path)) {
            // Read at most 1 MiB + 1 byte to detect quota exceedance.
            byte[] data = input.readNBytes(MAX_TEXT_BYTES + 1);
            if (data.length > MAX_TEXT_BYTES) {
                throw new IOException(
                        "Text exceeds 1 MiB audit limit: " + path);
            }
            return data;
        }
    }

    private static TextReport inspectText(Path path)
            throws IOException {
        return analyzeText(readBoundedText(path));
    }

    private static void printTextReport(TextReport r) {
        System.out.println("UTF-8 valid: true");
        System.out.println("Bytes: " + r.bytes());
        System.out.println("UTF-16 units: " + r.utf16Units());
        System.out.println("Code points: " + r.codePoints());
        System.out.println("NFC: " + r.normalizedNfc());
        System.out.println("UTF-8 BOM: " + r.hasBom());
    }

    private static Locale vietnamese() {
        return Locale.forLanguageTag("vi-VN");
    }

    private static boolean localeNumberRoundtrip() {
        NumberFormat format =
                NumberFormat.getNumberInstance(vietnamese());
        String rendered = format.format(12345.5);
        ParsePosition pos = new ParsePosition(0);
        Number parsed = format.parse(rendered, pos);
        return parsed != null
                && pos.getIndex() == rendered.length()
                && parsed.doubleValue() == 12345.5;
    }

    private static void localeReport() {
        Locale vi = vietnamese();
        NumberFormat format = NumberFormat.getNumberInstance(vi);
        String shown = format.format(12345.5);

        Collator collator = Collator.getInstance(vi);
        List<String> names = new ArrayList<>(
                List.of("Hoa", "Hòa", "Hà", "Anh"));
        names.sort(collator);

        Locale turkish = Locale.forLanguageTag("tr-TR");
        System.out.println("Locale: " + vi.toLanguageTag());
        System.out.println("Number formatted: " + shown);
        System.out.println(
                "Number full roundtrip: " + localeNumberRoundtrip());
        System.out.println(
                "Collator order: " + String.join(" | ", names));
        System.out.println(
                "Turkish dotted I: "
                + "\u0130".equals("i".toUpperCase(turkish)));
    }

    private static boolean isTextEntry(String name) {
        String lower = name.toLowerCase(Locale.ROOT);
        return lower.endsWith(".txt")
                || lower.endsWith(".csv")
                || lower.endsWith(".json");
    }

    private static void checkZipName(String name)
            throws IOException {
        if (name.isEmpty() || name.startsWith("/")
                || name.indexOf('\\') >= 0
                || name.indexOf('\0') >= 0
                || name.matches("^[A-Za-z]:.*")
                || name.codePoints().anyMatch(Character::isISOControl)) {
            throw new IOException(
                    "Unsafe ZIP entry name: " + name);
        }

        String core = name.endsWith("/")
                ? name.substring(0, name.length() - 1)
                : name;
        if (core.isEmpty()) {
            throw new IOException("ZIP entry has empty path");
        }

        // split(..., -1) preserves empty segments in the middle.
        for (String segment : core.split("/", -1)) {
            if (segment.isEmpty()
                    || segment.equals(".")
                    || segment.equals("..")) {
                throw new IOException(
                        "Unsafe ZIP path segment in: " + name);
            }
        }
    }

    private static ZipReport inspectZip(Path path)
            throws IOException {
        if (Files.size(path) > MAX_ZIP_BYTES) {
            throw new IOException("ZIP exceeds 64 MiB limit");
        }

        int entries = 0;
        int textEntries = 0;
        int nonNfcNames = 0;
        int nonNfcTexts = 0;
        long totalBytes = 0;
        Set<String> canonicalNames = new HashSet<>();
        byte[] buffer = new byte[8192];

        try (ZipFile zip =
                     new ZipFile(path.toFile(), StandardCharsets.UTF_8)) {
            Enumeration<? extends ZipEntry> iterator = zip.entries();

            while (iterator.hasMoreElements()) {
                ZipEntry entry = iterator.nextElement();
                if (++entries > MAX_ENTRIES) {
                    throw new IOException("Too many ZIP entries");
                }

                String name = entry.getName();
                checkZipName(name);

                String nfcName = Normalizer.normalize(
                        name, Normalizer.Form.NFC);
                if (!canonicalNames.add(nfcName)) {
                    throw new IOException(
                            "Duplicate NFC ZIP path: " + name);
                }
                if (!name.equals(nfcName)) {
                    nonNfcNames++;
                }

                if (entry.isDirectory()) {
                    if (entry.getSize() > 0) {
                        throw new IOException(
                                "Directory entry contains data: " + name);
                    }
                    continue;
                }

                if (entry.getSize() < 0
                        || entry.getCrc() < 0) {
                    throw new IOException(
                            "Missing ZIP size or CRC: " + name);
                }
                if (entry.getSize() > MAX_ENTRY_BYTES) {
                    throw new IOException(
                            "Declared entry too large: " + name);
                }

                boolean textFile = isTextEntry(name);
                if (textFile && entry.getSize() > MAX_TEXT_BYTES) {
                    throw new IOException(
                            "ZIP text entry exceeds 1 MiB: " + name);
                }

                ByteArrayOutputStream textBuffer =
                        textFile ? new ByteArrayOutputStream() : null;
                CRC32 crc = new CRC32();
                long entryBytes = 0;

                InputStream raw = zip.getInputStream(entry);
                if (raw == null) {
                    throw new IOException(
                            "Cannot read ZIP entry: " + name);
                }

                try (raw) {
                    int n;
                    while ((n = raw.read(buffer)) != -1) {
                        if (n == 0) {
                            continue;
                        }
                        if (n > MAX_ENTRY_BYTES - entryBytes
                                || n > MAX_TOTAL_BYTES - totalBytes) {
                            throw new IOException(
                                    "Decompressed size limit: " + name);
                        }

                        entryBytes += n;
                        totalBytes += n;
                        crc.update(buffer, 0, n);

                        if (textBuffer != null) {
                            if (n > MAX_TEXT_BYTES - textBuffer.size()) {
                                throw new IOException(
                                        "Text size limit: " + name);
                            }
                            textBuffer.write(buffer, 0, n);
                        }
                    }
                }

                if (entryBytes != entry.getSize()) {
                    throw new IOException(
                            "Uncompressed size mismatch: " + name);
                }
                if (crc.getValue() != entry.getCrc()) {
                    throw new IOException(
                            "CRC-32 mismatch: " + name);
                }

                if (textBuffer != null) {
                    textEntries++;
                    TextReport text =
                            analyzeText(textBuffer.toByteArray());
                    if (!text.normalizedNfc()) {
                        nonNfcTexts++;
                    }
                }
            }
        }

        return new ZipReport(
                entries, textEntries, totalBytes,
                nonNfcNames, nonNfcTexts);
    }

    private static void printZipReport(ZipReport r) {
        System.out.println("ZIP entries: " + r.entries());
        System.out.println(
                "UTF-8 text entries verified: " + r.textEntries());
        System.out.println(
                "Uncompressed bytes verified: " + r.uncompressedBytes());
        System.out.println(
                "Non-NFC names: " + r.nonNfcNames());
        System.out.println(
                "Non-NFC text entries: " + r.nonNfcTextEntries());
        System.out.println("ZIP CRC/size: PASS");
    }

    private static void demo() throws IOException {
        String sample = "Xin chào, café 🌟\n";
        Path text = Files.createTempFile(
                "unicode-locale-zip-", ".txt");
        Path archive = Files.createTempFile(
                "unicode-locale-zip-", ".zip");

        try {
            Files.writeString(
                    text, sample, StandardCharsets.UTF_8);

            try (ZipOutputStream output = new ZipOutputStream(
                    Files.newOutputStream(archive),
                    StandardCharsets.UTF_8)) {
                ZipEntry entry =
                        new ZipEntry("docs/café.txt");
                output.putNextEntry(entry);
                output.write(
                        sample.getBytes(StandardCharsets.UTF_8));
                output.closeEntry();
            }

            TextReport report = inspectText(text);
            ZipReport zipReport = inspectZip(archive);

            System.out.println("Strict UTF-8: PASS");
            System.out.println(
                    "Sample NFC: " + report.normalizedNfc());
            System.out.println(
                    "Canonical equivalent after NFC: "
                    + Normalizer.normalize(
                            "cafe\u0301", Normalizer.Form.NFC)
                            .equals("café"));

            boolean malformedRejected;
            try {
                decodeStrictUtf8(
                        new byte[] {(byte) 0xC3, (byte) 0x28});
                malformedRejected = false;
            } catch (CharacterCodingException expected) {
                malformedRejected = true;
            }
            System.out.println(
                    "Malformed UTF-8 rejected: "
                    + malformedRejected);
            System.out.println(
                    "Locale number roundtrip: "
                    + localeNumberRoundtrip());
            System.out.println(
                    "ZIP entries: " + zipReport.entries());
            System.out.println(
                    "ZIP UTF-8 text entries: "
                    + zipReport.textEntries());
            System.out.println("ZIP CRC/size: PASS");
        } finally {
            Files.deleteIfExists(archive);
            Files.deleteIfExists(text);
        }
    }
}
```

### Compile

In the directory containing the code:

```bash
javac -encoding UTF-8 UnicodeLocaleZipAudit.java
```

Run the built-in self-test with no sample files needed:

```bash
java UnicodeLocaleZipAudit demo
```

**Exact expected stdout on full Java SE JDK 17+:**

```text
Strict UTF-8: PASS
Sample NFC: true
Canonical equivalent after NFC: true
Malformed UTF-8 rejected: true
Locale number roundtrip: true
ZIP entries: 1
ZIP UTF-8 text entries: 1
ZIP CRC/size: PASS
```

The program creates one UTF-8 file and one ZIP in the OS temp folder; `finally` attempts to delete them afterward. If the environment disallows temp files, lacks read/write permissions, or hits I/O errors, the program errors instead of printing the full success output above. Failures cleaning up temp files can also cause the program to error.

### Auditing Real Text Files

```bash
java UnicodeLocaleZipAudit text "data/record.txt"
```

**Output format** (values below depend on file contents):

```text
UTF-8 valid: true
Bytes: <byte-count>
UTF-16 units: <unit-count>
Code points: <code-point-count>
NFC: <true-or-false>
UTF-8 BOM: <true-or-false>
```

This is an **output format template**, not fixed stdout. When UTF-8 is invalid, the code throws `CharacterCodingException` (caught in `main` as `IOException`), prints `Error: ...` to stderr, and exits with code 1. `NFC: false` is an **informational finding**, not automatic rejection of a valid UTF-8 file; whether to normalize or preserve verbatim is a business decision.

### Inspecting Locale Effects

```bash
java UnicodeLocaleZipAudit locale
```

Output includes `Locale: vi-VN`, `Number formatted: ...`, `Number full roundtrip: ...`, `Collator order: ...`, and `Turkish dotted I: true`. **Do not hard-code** formatted number strings or sorted name orders here, as they depend on runtime locale rules and data. The program uses the same locale's formatter/parser and checks that the parser consumed **the entire** number string.

`Collator` is instantiated per `locale` command and not shared across threads. If sorting across multiple threads, create a `Collator` per task or synchronize appropriately; never assume `Collator` instances are thread-safe.

### Inspecting Existing ZIPs

```bash
java UnicodeLocaleZipAudit zip "archives/docs.zip"
```

For valid ZIPs within limits, the program prints entry count, decoded UTF-8 text entry count, total verified uncompressed bytes, non-NFC name count, non-NFC text entry count, and `ZIP CRC/size: PASS`. Encrypted files, entries using compression methods unsupported by `java.util.zip`, or names using incompatible charsets may be rejected; those are audit limits/conditions, not proof an archive is malicious.

## 8. Detailed Explanation of Checks in the Code

### 8.1. Memory limit when reading UTF-8

`readBoundedText` calls `readNBytes(MAX_TEXT_BYTES + 1)` so quota breaches are detected **without reading the entire file into the heap**. Once bounded, the text is small enough to decode in one pass. `decodeStrictUtf8` takes `byte[]` and returns `String` using `REPORT`. Invalid bytes throw an exception instead of returning character-substituted text.

`TextReport.bytes` is the **actual UTF-8 byte count read**. `utf16Units` is `String.length()`, and `codePoints` is `codePointCount(0, text.length())`. With non-BMP emoji, `utf16Units > codePoints` is normal. When combining marks are present, **code point count still does not equal user-perceived character count**.

The code only **detects a BOM** `U+FEFF` at the start of the string. It does not strip the BOM automatically; removing a leading character alters original checksums and bytes. If a system must accept or reject BOMs, define explicit policy and check before business processing.

### 8.2. Validating locale parsers over the entire input

`localeNumberRoundtrip` uses `NumberFormat.format(12345.5)` followed by `parse` with `ParsePosition`, verifying the parser reached the end of the string. That is safer than calling `parse` alone and trusting the result while trailing characters remain.

For example, an API receiving a "total amount" must also validate decimal precision, currency unit, and fractional digits. `NumberFormat` is great for **localized display and entry**, whereas monetary amounts should use `BigDecimal` with explicit scale/rounding rules. For machine-readable JSON, CSV, or digital signatures, prefer **locale-invariant** formats.

### 8.3. Why are ZIP names checked separately?

`checkZipName` rejects empty names, absolute names like `/root/...` or `C:/...`, backslashes, empty path segments, `.`, `..`, and control characters. This is **a strict profile for externally supplied archives**, not a claim that the ZIP specification forbids all of these or that every OS shares identical valid filenames.

`Normalizer.normalize(name, NFC)` is applied to the **collision-detection key**, without altering actual archive names. A ZIP containing both `docs/café.txt` and `docs/cafe\u0301.txt` is rejected because both collapse to the same name once normalized by a target system. However, a ZIP with a single non-NFC name is accepted and **counted as a warning**.

**Additions needed if extracting:** case-insensitive collisions, file-vs-directory collisions, Windows reserved names, symlinks inside the destination directory, and containment checks after resolution. Never treat one simple name check as the sole security barrier.

### 8.4. Why read every entry completely to verify CRC?

The code opens the archive with `ZipFile` and iterates its central directory. For each file entry, it:

1. Checks declared size/CRC and rejects entries exceeding limits;
2. Reads `InputStream` in 8 KiB blocks;
3. Enforces **actual** per-entry and total archive byte counts;
4. Updates `CRC32` over uncompressed bytes;
5. Compares actual byte count and CRC against `ZipEntry` metadata;
6. For `.txt`, `.csv`, or `.json` names, strictly decodes UTF-8 under the 1 MiB cap and checks NFC status.

Hence "PASS" means **read entries passed the implemented checks**. It does not authenticate the sender, catch every malformed ZIP structure crafted deliberately, or prove internal file payloads match business schemas (a JSON file may be valid UTF-8 yet malformed JSON).

### 8.5. Why not extract to disk?

Reading entries in bounded memory lets us verify bytes and CRCs **without creating paths on disk**. Extraction turns entry names into filesystem paths, introducing risks such as ZIP Slip and symlink traversal. This audit tool only flags potentially unsafe names; actual extraction needs dedicated security design.

### 8.6. Directory records and special entries

The code counts `entries` across both files and directories. For directory entries, it verifies size is not greater than 0 and adds no content bytes. It does not assume every folder has its own directory entry: many valid ZIPs contain only `docs/file.txt` without a separate `docs/` record. Therefore **ZIP entry count differs from physical file + folder count after extraction**.

Never infer filesystem permissions, ACLs, symbolic links, or executable bits solely from `ZipEntry.isDirectory()`. Attributes beyond basic `java.util.zip` require specialized libraries or format extensions; if permissions must be preserved, choose suitable tools/formats and test on the target OS.

## 9. Extending Unicode Content Checks

### 9.1. Deliberate newline checking

A document may use `LF` (`\n`), `CRLF` (`\r\n`), or `CR` (`\r`). Unicode NFC **does not normalize newlines**. Two files with identical words and different line endings have different SHA-256 and CRC values.

To compare content for "line-equivalent" equality:

1. strictly decode UTF-8;
2. decide whether LF, CRLF, or both are accepted;
3. normalize newlines **for comparison**, without overwriting originals unless requested;
4. account for trailing newlines and final blank lines;
5. hash **raw bytes** separately when integrity verification is needed.

Never call `trim()` or `strip()` across an entire document to "normalize" without a contract: doing so can strip meaningful whitespace in CSV, YAML, Markdown, signatures, or code.

### 9.2. Recognizing lookalike characters (confusables)

Latin letters and letters from other scripts can look nearly identical (e.g., Latin `a` vs. a similar Cyrillic letter). NFC **does not prevent homograph attacks**, and `Collator` is not a security identifier checker.

For usernames, domain names, or untrusted identifiers, enforce allowlists/script restrictions, Unicode security profiles, and appropriate anti-spoofing checks. Never run a lone `toLowerCase(Locale.ROOT)` and treat an identifier as safe.

### 9.3. Code points still do not equal "visible characters"

`String.length()` counts UTF-16 code units. `String.codePointCount` counts Unicode code points. An emoji with skin-tone modifiers, a Zero Width Joiner emoji sequence, or a base letter with multiple combining marks spans several code points yet renders as one grapheme cluster.

Java provides `BreakIterator.getCharacterInstance(locale)` to iterate character boundaries using runtime rules/data. Even so, **support for complex emoji clustering** varies by JDK and Unicode version; if business rules genuinely require exact extended grapheme clusters for a specific Unicode standard, verify library capabilities and Unicode data versions. Never use `String.length` as visible character count for UI limits.

## 10. Verifying ZIP Data: CRC, SHA, and Signatures

| Mechanism | Detects transmission/storage corruption | Resists intentional tampering | When to use |
| --- | --- | --- | --- |
| **ZIP CRC-32** | Useful against accidental corruption | **No** | Checking entry consistency against ZIP metadata |
| **SHA-256 bundled by same sender inside ZIP** | Possibly | **No** if an attacker modifies both ZIP and manifest | Cross-checking contents, file distribution with separate trust channels |
| **SHA-256 from an independent trusted channel** | Yes | Can detect tampering relative to trusted digest | Content verification when hash is delivered securely |
| **Digital signature verified with trusted key** | Yes | Yes, under the trust/signature model | Update packages, releases, sensitive payloads |

To compute SHA-256 per entry while reading, update a `MessageDigest` inside the same loop as `CRC32`. However, **never merely print a digest** and call it "validated": you must compare against an **expected digest from a trusted source**. Messages should clearly distinguish "checksum computed", "checksum matched", and "signature verified".

## 11. Mandatory Test Cases Before Real-World Use

| Fixture / input | Expected outcome | Significance |
| --- | --- | --- |
| UTF-8 with Vietnamese and emoji | `UTF-8 valid: true`; code unit vs. code point counts may differ | Decodes and counts at the right representation level |
| `"café"` vs. `"cafe\u0301"` | `equals` false before normalize; equal after NFC | Verifies canonical equivalence |
| Byte sequence `C3 28` | Strict decode **fails** | Never silently substitutes invalid bytes |
| File with UTF-8 BOM | `UTF-8 BOM: true` | Detects BOM without mutating data |
| File larger than 1 MiB | `text` command fails with limit error | Bounded audit memory |
| Switching locale from `vi-VN` to `en-US` | Number rendering may change; round-trip must still pass | Separates machine data from locale presentation |
| Sorting accented names with `Collator` | Order defined by locale/JDK | Never treats one JVM's order as universal law |
| Small ZIP with one UTF-8 file | CRC/size and text audit PASS | Integrated verification chain |
| ZIP with entry `../bad.txt` | Fails with unsafe name error | Blocks traversal-like inputs |
| ZIP with colliding names after NFC | Fails with duplicate NFC path error | Prevents normalization collisions |
| ZIP with invalid UTF-8 text entry | Throws decode error | Rejects invalid UTF-8 claimed as text |
| ZIP declaring small size while reading exceeds quota | Fails on actual byte quota | Never trusts declared metadata alone |
| Truncated ZIP | Fails opening ZIP or reading entry | Detects partial/invalid archives |
| ZIP with mismatched CRC | Fails with CRC error | Verifies content of read entries |
| ZIP with excessive entries or unsupported compression | Fails with limit/format error | Never assumes support for all ZIP extensions |

For repeatable testing, store small fixtures in your test suite and record JDK/version, filesystem, locale data, charset, and expected outputs. Create malformed ZIPs for testing strictly in test environments; never corrupt real business data files.

## 12. Common Mistakes and How to Avoid Them

1. **Confusing `String.length()` with user-visible character count.** It counts UTF-16 code units; use code points or grapheme segmentation as needed.
2. **Using the default charset and assuming every file is UTF-8.** Specify the charset explicitly; auto-guessing by filename does not prove encoding.
3. **Accepting `REPLACE`/`IGNORE` and calling text valid.** Use `CharsetDecoder` with `REPORT` for validation.
4. **Normalizing to NFC and overwriting the original file untracked.** Canonical comparison and byte identity are separate goals.
5. **Using NFKC indiscriminately to "clean" text.** Compatibility normalization can merge distinct meaningful information.
6. **Calling `toLowerCase()` without a locale on identifiers.** Default locale can vary; define explicit identifier canonicalization rules.
7. **Treating `Collator.PRIMARY` as absolute string equality.** It ignores certain differences depending on locale.
8. **Using locale-dependent formatters for machine-to-machine data.** Pick ISO 8601, JSON numbers, or clearly specified locale-independent formats.
9. **Trusting ZIP entry names as safe paths.** Validate names and design extraction specifically against traversal/symlinks.
10. **Opening a ZIP successfully and claiming CRC was verified.** Audit tools must read entry streams, compute actual CRCs, and compare.
11. **Looking only at `ZipEntry.getSize()`.** Metadata may be missing or forged; cap actual decompressed bytes.
12. **Confusing CRC with cryptographic verification.** CRC has no secret key and is trivial to recompute.
13. **Decoding every ZIP entry as text.** ZIPs can hold binary payloads; decode only per schema or file type rules.
14. **Assuming UTF-8 is always the encoding of legacy ZIPs.** Older archives may lack the UTF-8 flag and need their original charset.
15. **Checking duplicate names only at exact byte level.** Names can collide after NFC or target filesystem rules.
16. **Ignoring time limits or nested ZIPs.** Top-level quotas alone do not protect systems that recursively unpack archives.
17. **Assuming Java SE reads every encrypted ZIP.** Support depends on compression/extensions; do not assume password/AES ZIP support in standard `java.util.zip`.
18. **Using one small sample as a guarantee for huge archives.** Production requires testing entry counts, ZIP64, latency, memory, and target runtime compatibility.

## 13. Extending to a Production Verification Pipeline

A ZIP content ingestion pipeline might flow as:

```text
Receive file and enforce byte cap
      |
      v
Validate ZIP structure + entry count + safe names
      |
      v
Stream each entry + global quota + CRC/size
      |
      +--> binary: check only per expected schema/hash
      |
      +--> text: strict UTF-8 decode -> NFC diagnostic
                  -> parse/validate data format
                  -> use locale for display, never guess on parse
      |
      v
Verify manifest/signature from trusted source
      |
      v
Publish audit result / quarantine / handle failure
```

**When handling large ZIPs**, never hold all contents in RAM to check in one shot. Stream and decode in chunks, enforcing byte/time quotas, entry counts, depth limits, and CPU bounds. If ZIPs sit in object storage, download only within budget, verify transfer digests, then inspect from a temporary file; `ZipFile` requires random-access files. For non-seekable network streams, `ZipInputStream` enables sequential reading, though metadata may remain incomplete until an entry is exhausted and it does not validate the central directory completely.

**When supporting multiple charsets**, choose charsets from data-transfer contracts or trusted metadata. Heuristic charset detection carries uncertainty, especially on short snippets; never conclude "valid Unicode" just because bytes decoded into some `String`.

**For internationalized domains**, decouple canonical data parsers (ISO 8601, JSON, `BigDecimal`/decimal contracts) from presentation layers using `Locale`, `NumberFormat`, and `DateTimeFormatter`. Test locale data on the actual target JDK runtime image and update expectations when platform locale data evolves.

## 14. Advanced Exercises

### Exercise A — Comparing text on two criteria

Add a `compare-text <a> <b>` command accepting two bounded UTF-8 files. Print **byte-identical** and **NFC-equivalent** in separate columns. Pass when `café` and `cafe\u0301` yield `byte-identical=false` yet `NFC-equivalent=true`. Add CRLF/LF test cases without silently stripping whitespace.

### Exercise B — Formatting across multiple locales

Accept a locale tag argument, parse via `Locale.forLanguageTag`, and format a fixed number and date. Pass when output includes the locale tag, timezone when formatting time, and a parser validating full input. Never hard-code locale punctuation from a single JDK release.

### Exercise C — SHA-256 manifest from a trusted source

Add a list of entry names and expected SHA-256 digests, updating `MessageDigest.getInstance("SHA-256")` while streaming. Pass when a ZIP with altered bytes triggers a mismatch even if CRC metadata was updated to match, and expected digests are protected by a trusted channel/signature.

### Exercise D — Multi-level ZIP bomb quotas

Allow nested ZIPs up to two levels deep, passing **the same shared total byte and entry-count budget** across every level. Pass when a nested archive breaching the global quota is rejected even if no individual layer breaches it. Add watchdog timeouts and high-compression ratio test inputs.

### Exercise E — Normalization policy decisions

Create two ZIP entries with canonically equivalent names and a separate ZIP with a single non-NFC non-colliding name. Pass when the program **rejects the first case as a collision** and **only warns on non-NFC in the second**. Extend for case-insensitive collisions on target filesystems if extraction is added.

## 15. Summary Checklist

- [ ] Clearly state whether checking **bytes**, **code points**, **canonically equivalent text**, or **collation**.
- [ ] Specify UTF-8 explicitly; use `REPORT` decoding whenever input must be valid.
- [ ] Distinguish code units, code points, and grapheme clusters; never measure UI length with `String.length()`.
- [ ] Preserve raw bytes when integrity matters; normalize only per business specification.
- [ ] Use explicit `Locale`, require full-input parsing, and never use locale rendering for wire protocols.
- [ ] For ZIPs: validate entry names, post-normalization collisions, entry counts, byte quotas, and actual CRC/size.
- [ ] Never decode all ZIP entries as text; define allowed file types and input charsets.
- [ ] Never treat CRC-32 as a signature; use digests/signatures from trusted sources when required.
- [ ] Validate names even without extracting; when extracting, design dedicated traversal and symlink-race defenses.
- [ ] Test invalid UTF-8, BOM, NFD, varied locales, corrupted ZIPs, ZIP64, and large archives if supported.
- [ ] Record JDK/vendor, OS, locale provider/CLDR version, and limits in audit reports.

## Current References

- [Oracle Java SE 27 — `CharsetDecoder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [`CodingErrorAction`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CodingErrorAction.html): strict decoding.
- [Oracle Java SE 27 — `Normalizer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Normalizer.html): NFC/NFD/NFKC/NFKD.
- [Unicode Consortium — Unicode Normalization FAQ](https://www.unicode.org/faq/normalization.html): canonical and compatibility normalization.
- [Oracle Java SE 27 — `Locale`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html), [`NumberFormat`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/NumberFormat.html), [`Collator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/Collator.html): locale-aware formatting and collation.
- [Oracle JDK 27 — Supported Locales](https://www.oracle.com/java/technologies/javase/jdk27-suported-locales.html): runtime locale data and providers.
- [Oracle Java SE 27 — `ZipFile`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/ZipFile.html), [`ZipEntry`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/ZipEntry.html), [`ZipOutputStream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/ZipOutputStream.html), [`CRC32`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/CRC32.html): reading/writing archives and verifying CRC.
- [Oracle Java SE 27 — `java.util.zip` package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/zip/package-summary.html): ZIP/ZIP64 mechanisms and UTF-8 flag.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change since Java 18, and why specifying encoding explicitly still matters.
