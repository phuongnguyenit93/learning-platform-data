# UTF-8 by Default Does Not Automatically Convert Data or Files Saved in Another Charset

## 1. UTF-8 by Default Changes How Java Interprets Bytes, Not Existing Bytes

Since **JDK 18**, under **JEP 400**, UTF-8 is the typical default charset of Java SE across operating systems. This change makes APIs that depend on the default charset choose UTF-8 when converting between bytes and characters.

However, a file already written in Windows-1258, Windows-1252, ISO-8859-1, or UTF-16 still retains its old bytes. Upgrading the JDK does not open files and re-encode their contents, does not modify bytes on disk, and does not automatically attach UTF-8 metadata to those files.

For example, a legacy file has bytes created in Windows-1258. Prior to the upgrade, the application might read it using:

```java
String text = new String(bytes);
```

On an older JDK, this call could use the environment's default charset, coincidentally matching the file's encoding. On JDK 18+, the typical default charset is UTF-8, so those same old bytes are decoded as UTF-8. The output can become corrupted even though the file on disk did not change at all.

**Core point:** JEP 400 changes the JVM's default charset choice for relevant APIs. It is not a conversion tool for already-stored data. To convert a file from an old charset to UTF-8, you must read the bytes with the true source charset, decode into text, then re-encode as UTF-8 and write to a destination.

This lesson belongs to the **UTF-8 by Default** chapter of the `JAVA_VERSION_JAVA18` module. The focus is on understanding the difference between changing runtime configuration and converting data contents, avoiding corruption of legacy files during application upgrades.

## 2. File Bytes Do Not Change Automatically When Upgrading the JDK

An ordinary text file stores bytes. A charset is the rule used to interpret that byte sequence as characters; it is not an attribute that the filesystem automatically attaches to every file.

For example, the character `à` has UTF-8 bytes:

```text
C3 A0
```

In ISO-8859-1, the character `à` has byte:

```text
E0
```

The same byte `E0` can carry a different meaning in another charset; the bytes `C3 A0` when read under a non-UTF-8 charset can also turn into different characters or an error sequence. Bytes do not tell a program on their own which charset was used.

### 2.1. The JDK Does Not Automatically Open and Transcode All Files

Suppose `customers.txt` was written in Windows-1258. After installing JDK 18 or a newer JDK:

- The bytes inside `customers.txt` remain unchanged.
- The JDK does not scan directories to convert files.
- Neither filenames nor file contents automatically gain UTF-8 metadata.
- A read API using the default charset may decode bytes as UTF-8 and yield a different result than before.
- An API with a fixed UTF-8 contract continues reading as UTF-8, regardless of the JVM's default charset.

Installing a new JDK is not a data migration operation. If files require conversion, the application or a migration tool must perform an explicit read-and-write workflow.

### 2.2. Example Distinguishing Bytes Before and After an Upgrade

Suppose an old file contains the character `à` in ISO-8859-1. The byte on disk is `E0`. Upgrading the JDK does not alter that byte:

```text
Before upgrade: E0
After upgrade:  E0
```

Yet decoding behavior can change:

| Decoding method | Input byte | Result |
| --- | --- | --- |
| ISO-8859-1 | `E0` | `à` |
| UTF-8 | `E0` | Invalid UTF-8 byte when standing alone; strict decoder reports an error |

Therefore, distinguish **byte contents** from **how the program interprets byte contents**. When an old file suddenly renders wrongly after a JDK upgrade, check the source charset before concluding the file was altered.

## 3. Which APIs Does JEP 400 Affect?

Not every text reading/writing API uses the default charset. Check the exact overload being invoked.

### 3.1. APIs Dependent on the Default Charset

The following examples use the default charset when no charset is passed:

| API | Conversion | Behavior |
| --- | --- | --- |
| `new String(byte[])` | Bytes → String | Decodes using the default charset |
| `String.getBytes()` | String → byte[] | Encodes using the default charset |
| `new InputStreamReader(inputStream)` | Bytes → characters | Uses the default charset |
| `new OutputStreamWriter(outputStream)` | Characters → bytes | Uses the default charset |
| `new FileReader(file)` | File bytes → characters | Charset-less constructor uses the default charset |
| `new FileWriter(file)` | Characters → file bytes | Charset-less constructor uses the default charset |

On standard JDK 18+, these overloads use UTF-8. Before JDK 18, the default charset could depend on the environment. This is a source of behavioral changes when upgrading applications.

Example:

```java
byte[] bytes = Files.readAllBytes(Path.of("legacy.txt"));

// Uses the current JVM's default charset.
String text = new String(bytes);
```

If the file is Windows-1258 while the current JVM uses UTF-8, the resulting string can be wrong. Relying on the default charset does not identify a file's charset; it merely picks a decoding rule from JVM configuration.

### 3.2. APIs with Fixed UTF-8 by Contract

Several Java APIs already specify fixed UTF-8, even prior to JEP 400:

- `Files.readString(path)`.
- `Files.writeString(path, text)`.
- `Files.newBufferedReader(path)`.
- `Files.newBufferedWriter(path, options...)`.
- `Files.readAllLines(path)`.

Example:

```java
Path file = Path.of("data.txt");

// This overload reads as UTF-8 by API contract.
String text = Files.readString(file);

// This overload writes as UTF-8 by API contract.
Files.writeString(file, text);
```

If the file is actually Windows-1258, `Files.readString(path)` does not detect that and convert from Windows-1258 to UTF-8. It reads the bytes as UTF-8; content may be corrupted or the operation may throw an error per the decoder's contract if the byte sequence is invalid.

To read a legacy file using its source charset, pass the charset explicitly:

```java
String legacyText = Files.readString(
        Path.of("legacy.txt"),
        Charset.forName("windows-1258"));
```

The example charset name must be supported by the runtime. For standard charsets guaranteed by Java, prefer constants in `StandardCharsets`.

### 3.3. Character-Processing APIs Do Not Convert Bytes Themselves

`String`, `StringBuilder`, `BufferedReader` wrapping a `Reader`, and `BufferedWriter` wrapping a `Writer` work with characters. The charset is decided at the byte–character boundary before or after them.

Examples:

- `StringBuilder.append(text)` appends characters; it does not choose a charset.
- `BufferedReader(reader)` reads from a reader that already decided how to decode.
- `BufferedWriter(writer)` writes to a writer that already decided how to encode.

When investigating encoding errors, trace where bytes enter and where bytes leave instead of assuming every string-processing class needs a charset setting.

## 4. Why Does Changing `file.encoding` Not Convert Files?

`file.encoding` relates to the JDK's default charset. Since JDK 18, the two supported startup configuration values are `UTF-8` and `COMPAT`:

- `UTF-8`: selects UTF-8 as the default charset.
- `COMPAT`: selects the default charset the way JDK 17 and earlier determined it from the environment.

Example:

```bash
java -Dfile.encoding=UTF-8 -jar app.jar
java -Dfile.encoding=COMPAT -jar app.jar
```

These two settings affect the JVM's default charset selection. They do not convert bytes in stored files. `COMPAT` can help reproduce legacy behavior during investigation, yet should not be used as a permanent substitute for explicit charset contracts on files and protocols.

Nor can you change the running default charset by calling:

```java
System.setProperty("file.encoding", "windows-1258");
```

Modifying the property map after JVM startup is not a supported mechanism to reconfigure the default charset. Even though `System.getProperty("file.encoding")` may return the newly assigned value, APIs can continue using the default charset selected at startup.

### 4.1. Table Distinguishing Three Operations

| Operation | What actually happens | Do old file bytes change? |
| --- | --- | --- |
| Upgrading to JDK 18+ | Typical default charset switches to UTF-8 | No |
| Launching with `-Dfile.encoding=COMPAT` | Selects legacy-compatible default charset | No |
| Reading file with source charset and rewriting as UTF-8 | Decodes and re-encodes file content | Yes, in the written target file |

Only the last operation converts data. Perform it carefully and verify the output.

## 5. Identify the Source Charset Before Converting

Before converting a file to UTF-8, you must determine which charset produced the current bytes. You cannot assume every legacy file on a machine uses the same charset.

Reliable sources of truth include:

- File format specifications or integration documentation.
- Configuration of the program that generated the file.
- Protocol metadata, such as HTTP `Content-Type` when the protocol permits charset declarations.
- The exporting system or database that wrote the file.
- Known sample bytes compared against actual data.
- A BOM, if the format and file-creation process specify using a BOM.

### 5.1. No Charset Detection Is Perfect for Every File

Many charsets share overlapping byte ranges. For instance, ASCII is represented identically in UTF-8 and many single-byte charsets. A file containing only English letters may lack enough information to distinguish encodings.

Some bytes can be valid in multiple charsets while yielding different text. Therefore, encoding-detection tools only produce guesses; they do not replace a data contract.

Do not run automated bulk conversions of files based solely on an encoding guesser. For critical data, confirm the file's producer or ask the data owner to verify the format.

### 5.2. BOM Is Only a Hint, Not a Universal Solution

A BOM can help identify some Unicode encodings:

| BOM bytes | Common form |
| --- | --- |
| `EF BB BF` | UTF-8 BOM |
| `FE FF` | UTF-16 big-endian |
| `FF FE` | UTF-16 little-endian |

UTF-8 does not require a BOM. Many valid UTF-8 files begin directly with content without the three bytes `EF BB BF`.

A BOM also cannot identify legacy charsets such as Windows-1258 or Windows-1252. If a file has no BOM, you cannot conclude whether it is UTF-8 or a single-byte charset merely from the absence of a BOM.

During conversion, decide the target file's BOM policy per contract. `StandardCharsets.UTF_8` does not automatically prepend a BOM when encoding an ordinary string.

## 6. Workflow for Converting a Legacy File to UTF-8

A sound conversion workflow includes these steps:

1. **Preserve the source file:** create a backup copy or ensure recovery is possible.
2. **Determine the source charset:** based on contract, metadata, or information from the creating system.
3. **Read bytes:** do not decode with the default charset unless confirmed to match the source charset.
4. **Decode using the source charset:** convert bytes into a `String`.
5. **Inspect content:** check Vietnamese text, special characters, record counts, delimiters, and business data.
6. **Encode as UTF-8:** convert the string into UTF-8 bytes.
7. **Write to a separate target file:** do not overwrite the source on the first attempt.
8. **Verify bytes and round-trip:** read back the target file as UTF-8 and compare contents.
9. **Switch over to the new file:** only after confirming results and having a rollback plan.

This workflow applies not only to files. When migrating message queue payloads, import/export data, or inter-service exchanges, align source and target charsets as well.

## 7. Java Example: Converting a File from a Source Charset to UTF-8

The example below reads a file in Windows-1258 and writes a new file in UTF-8. Use this charset only once you confirm the source file was truly created in Windows-1258 and the runtime supports it.

To avoid silently replacing malformed data, the example configures the decoder and encoder with `CodingErrorAction.REPORT`. It reads the entire file into memory, making it suitable for small or medium files; large files should use the streaming approach in the next section.

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ConvertLegacyFile {
    public static void main(String[] args) throws Exception {
        Path source = Path.of("legacy.txt");
        Path target = Path.of("legacy-utf8.txt");

        // Choose this charset only when the file contract confirms Windows-1258.
        Charset sourceCharset = Charset.forName("windows-1258");

        byte[] sourceBytes = Files.readAllBytes(source);

        var decoder = sourceCharset.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        String text = decoder.decode(
                ByteBuffer.wrap(sourceBytes)).toString();

        var encoder = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        ByteBuffer encoded = encoder.encode(CharBuffer.wrap(text));
        byte[] utf8Bytes = new byte[encoded.remaining()];
        encoded.get(utf8Bytes);

        // Write to a separate target file; the source file remains untouched.
        Files.write(target, utf8Bytes);

        String verified = Files.readString(
                target, StandardCharsets.UTF_8);

        if (!text.equals(verified)) {
            throw new IllegalStateException(
                    "Converted content mismatch");
        }

        System.out.println("Converted: " + target);
    }
}
```

In this example:

- `sourceCharset` is the source charset, which must come from the file contract.
- `CharsetDecoder` converts bytes to characters.
- `CodingErrorAction.REPORT` causes malformed or unmappable byte data to raise an error instead of being silently replaced.
- `CharsetEncoder` produces UTF-8 bytes.
- The target file has a different name, keeping the source file intact.
- The read-back step verifies content after conversion.

If the runtime does not support Windows-1258, `Charset.forName` throws `UnsupportedCharsetException`. In that case, choose a runtime supporting that charset or use an appropriate conversion library; do not switch to a similar-looking charset and proceed unverified.

### 7.1. Simple Example with Standard Charsets Guaranteed by Java

If the source is ISO-8859-1 per contract, standard constants can be used:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("latin1.txt");
Path target = Path.of("utf8.txt");

String text = Files.readString(
        source, StandardCharsets.ISO_8859_1);

Files.writeString(
        target, text, StandardCharsets.UTF_8);
```

This is a simple example for small files. `Files.readString(path, charset)` reads with the specified charset; `Files.writeString(path, text, charset)` writes with the target charset. If strict rejection of malformed bytes is required, use a decoder with `CodingErrorAction.REPORT` as shown previously.

## 8. Converting Large Files with Reader and Writer

For large files, avoid `Files.readAllBytes()` and holding the entire content in a `String`. You can use `InputStreamReader` with the source decoder and `OutputStreamWriter` with a UTF-8 encoder to process buffered chunks.

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.Charset;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path source = Path.of("large-legacy.txt");
Path target = Path.of("large-utf8.txt");

Charset sourceCharset = Charset.forName("windows-1258");

var decoder = sourceCharset.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

var encoder = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (var reader = new BufferedReader(
         new InputStreamReader(Files.newInputStream(source), decoder));
     var writer = new BufferedWriter(
         new OutputStreamWriter(
             Files.newOutputStream(target,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.TRUNCATE_EXISTING,
                 StandardOpenOption.WRITE),
             encoder))) {

    char[] buffer = new char[8192];
    int count;

    while ((count = reader.read(buffer)) != -1) {
        writer.write(buffer, 0, count);
    }
}
```

This example writes to a separate target file. In production workflows, write to a temporary file on the same filesystem, flush/close cleanly, verify contents, and then replace the target with an appropriate move operation. Do not overwrite the source file without a backup or rollback plan.

If the decoder encounters malformed bytes under the source charset, reading throws an error per `REPORT` mode. Stop migration and investigate the data; do not ignore errors and produce a partial UTF-8 file.

## 9. Things Charset Conversion Does Not Automatically Solve

### 9.1. Does Not Repair Prior Mojibake Content

Suppose UTF-8 bytes were mistakenly decoded as Windows-1252, and the garbled string was saved back as UTF-8. Running another charset conversion will not automatically restore the original text. Recovery requires either the original source bytes or determining the exact sequence of misinterpretation steps.

Do not repeatedly convert back and forth between UTF-8 and legacy charsets hoping to get lucky. Keep the original copy and verify bytes and content at each step.

### 9.2. Does Not Automatically Normalize Unicode

UTF-8 encodes code points; it does not automatically normalize strings to NFC or NFD. Two strings can look identical while having different Unicode representations.

If the system requires normalization, apply it separately via `java.text.Normalizer` per the application contract. Do not bundle normalization into charset migration without assessing its impact on keys, signatures, comparisons, and identifiers.

### 9.3. Does Not Automatically Change BOM or Newlines

Converting charsets does not imply changing:

- Presence or absence of a BOM.
- LF vs CRLF.
- CSV delimiters.
- Quote/escape rules.
- Record splitting.
- Whitespace and control characters.

A workflow that reads line by line and rewrites can change newlines if using `BufferedWriter.newLine()`. If exact content preservation is required, specify newlines explicitly and handle per format.

### 9.4. Does Not Convert Databases or Protocols via JEP 400 Alone

Databases have their own encodings, collations, and conversion rules. JDBC drivers exchange data per the database protocol; the JVM's `file.encoding` does not convert bytes stored inside a database.

HTTP, JSON, message queues, and exchange files also have their own contracts. If a protocol specifies UTF-8, use UTF-8 at the boundary; if a legacy system specifies another charset, adhere to that contract until both sides coordinate a migration.

## 10. Verifying Bytes After Conversion

Do not merely check that the file opens in an editor. Verify output bytes against a known reference sample.

For example, the string `Cà` encodes to UTF-8 as:

```text
43 C3 A0
```

Java can verify this using `HexFormat`:

```java
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

byte[] bytes = "Cà".getBytes(StandardCharsets.UTF_8);

String hex = HexFormat.of()
        .withUpperCase()
        .formatHex(bytes);

if (!"43C3A0".equals(hex)) {
    throw new AssertionError("Incorrect UTF-8 bytes: " + hex);
}

System.out.println(hex);
```

For a converted file, you can read the bytes and print hex:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;

byte[] bytes = Files.readAllBytes(Path.of("legacy-utf8.txt"));

System.out.println(HexFormat.of()
        .withUpperCase()
        .formatHex(bytes));
```

A practical verification suite should cover:

| Data | What to verify |
| --- | --- |
| ASCII | Basic bytes are preserved |
| Accented Vietnamese | Multi-byte UTF-8 characters are encoded properly |
| Emojis/non-BMP characters | Code points are preserved |
| Combining marks | No unintended normalization occurred |
| Malformed bytes per source charset | Migration halts or handles per defined policy |
| BOM | Matches file format specification |
| Newlines | Correct LF/CRLF per contract |
| Large files | No missing records or premature truncation |

Checking bytes and checking decoded content are two distinct steps. A round-trip on a string can still succeed if both passes use the same wrong charset; therefore, compare against independent expected bytes or content.

## 11. Application Audit Workflow After a JDK Upgrade

When migrating an application from JDK 17 or earlier to JDK 18+, search for places relying on the default charset:

- `new String(byte[])`.
- `String.getBytes()`.
- `new FileReader(file)`.
- `new FileWriter(file)`.
- `new InputStreamReader(stream)`.
- `new OutputStreamWriter(stream)`.
- `Scanner` or `Formatter` constructors accepting a byte source/destination without a charset.

For each location, determine:

1. Where do the bytes come from or where will they be sent?
2. Which charset does the data contract specify?
3. Does the current overload use the default charset or a fixed charset?
4. Which application version produced the existing data?
5. Is on-disk byte migration needed, or only updating how the application reads/writes?
6. How will originals be preserved and rollbacks handled?

Do not mechanically switch every call to UTF-8 if the source data actually uses another charset. If the contract specifies UTF-8, use explicit `StandardCharsets.UTF_8`. For legacy data, decode using the confirmed source charset before re-encoding.

### Mistakes to Avoid

| False assumption | Reality |
| --- | --- |
| Upgrading to JDK 18 automatically converts old files to UTF-8 | File bytes do not change automatically |
| `file.encoding=UTF-8` converts all data on disk | The property only affects the JVM's default charset selection |
| A file without a BOM is definitely UTF-8 | Many other charsets do not use a BOM |
| Encoding detectors always identify accurately | Many charsets share valid byte ranges; detection is only a guess |
| Reading as UTF-8 and rewriting is proper migration | You must know the actual source charset before decoding |
| `Files.readString(path)` automatically detects legacy charsets | That overload uses UTF-8 by API contract |
| A successful round-trip proves the source charset is right | You must verify bytes and expected data independently |
| Converting charsets also normalizes Unicode and newlines | Those are separate rules |

## 12. Self-Check Exercises

**Exercise 1.** A file was created in Windows-1258 before a JDK upgrade. After installing JDK 18, do the file's bytes automatically turn into UTF-8?

*Answer:* No. The JDK does not automatically modify stored bytes. Only how default-charset-dependent APIs decode or encode data can change.

**Exercise 2.** Why can `new String(bytes)` misread a legacy file after upgrading to JDK 18?

*Answer:* That constructor uses the default charset. Since JDK 18, the typical default charset is UTF-8, whereas old file bytes may have been written in Windows-1258 or another charset.

**Exercise 3.** Does `Files.readString(path)` automatically detect Windows-1258 if the file was created in Windows-1258?

*Answer:* No. The charset-less overload uses UTF-8 by API contract. To read a legacy file, pass the confirmed source charset to the overload accepting `Charset`.

**Exercise 4.** Can you determine the charset of every file simply by checking for a BOM?

*Answer:* No. UTF-8 does not require a BOM, and many legacy charsets have no BOM. A BOM is only an indicator for certain Unicode encodings per format convention.

**Exercise 5.** What are the steps in a proper workflow to convert a legacy file to UTF-8?

*Answer:* Preserve the original, determine the source charset, read bytes and decode with that charset, inspect content, encode as UTF-8, write to a separate target file, and verify both bytes and content upon read-back.

**Exercise 6.** Why should you not run bulk conversions based solely on an encoding guesser?

*Answer:* Many charsets share valid byte values that map to different characters. Guesses can be wrong; bulk conversion will corrupt data if the wrong source charset is used.

## 13. Key Takeaways

UTF-8 by default since JDK 18 is a change in the JVM's charset selection for default-charset-dependent APIs. It does not rewrite bytes in stored files, does not convert databases, and does not change the contracts of HTTP, message queues, or legacy formats.

To convert data to UTF-8, identify the source charset, decode bytes using that charset, verify the text, re-encode as UTF-8, and write to a verifiable target. Keep backups, use strict decoders/encoders when data integrity matters, and check actual bytes. This ensures safe upgrades without losing Vietnamese data or historical content.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 27 — Supported Encodings and Default Charset](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html).
- [Oracle Java SE 27 — Charset](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html).
- [Oracle Java SE 27 — CharsetDecoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
- [Oracle Java SE 27 — CharsetEncoder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/CharsetEncoder.html).
- [Oracle Java SE 27 — Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html).
