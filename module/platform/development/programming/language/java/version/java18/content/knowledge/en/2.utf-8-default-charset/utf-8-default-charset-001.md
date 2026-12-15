# JEP 400 and the Meaning of UTF-8 by Default for Java Application Portability

## 1. Why Was the Default Encoding Previously a Source of Bugs?

A `String` in Java holds Unicode characters. When saving to a file, sending over a network, or reading data from bytes, a program must **encode** (`String` → bytes) or **decode** (bytes → `String`) using a *charset*. UTF-8 is a widely used charset that represents characters in 1–4 bytes and is compatible with ASCII within the ASCII character range.

Prior to JDK 18, `Charset.defaultCharset()` often depended on the operating system, locale, or environment configuration when the Java process started. For example, one machine might use UTF-8, while another Windows environment might use `windows-1252` or `windows-31j`. Because of this, code that did not specify a charset could write and read bytes using two different rules:

```java
// Depends on the JVM's default charset.
byte[] bytes = "cà phê".getBytes();
String value = new String(bytes);
```

In UTF-8, the string `"cà"` has the bytes `63 C3 A0` (in hex). If a program decodes that same byte sequence using `windows-1252`, the result can become `"cÃ "`. This is a *mojibake* bug: the byte data still exists, but the characters display incorrectly because the wrong charset was chosen.

Common scenarios include CSV files exchanged between developer machines and servers, logs read by external tools, input data from legacy applications, or text files created by tools that do not use UTF-8.

## 2. What Does JEP 400 Change Starting in Java 18?

**JEP 400 (UTF-8 by Default)** was introduced in JDK 18 and continues to apply on modern JDKs. In standard default configurations, `Charset.defaultCharset()` returns `UTF-8` regardless of the operating system and locale. Java SE APIs that use the *default charset* because the programmer did not specify a charset will use UTF-8 by default.

This change makes the behavior of text-to-byte conversion operations more consistent across development, CI, and deployment environments:

- **Before JDK 18:** how APIs that rely on the default charset interpreted bytes could differ between machines.
- **From JDK 18 onward:** the typical default charset is UTF-8. The startup option `-Dfile.encoding=COMPAT` remains available for testing compatibility with legacy environments.
- **Regarding application design:** if a data format or protocol already specifies a charset, you should still declare the charset **explicitly** so that the data contract is clear and unaffected by startup options.

JEP 400 **does not automatically transcode** files that already exist on disk; nor does it guarantee that all tools outside the JVM, terminals, or other systems use UTF-8. Portability improves because the default rule is uniform, not because Java automatically guesses the encoding of all data accurately.

### Which APIs Are Affected?

| API or operation | When no charset is passed | Practical implication |
| --- | --- | --- |
| `String#getBytes()` and `new String(byte[])` | Uses `Charset.defaultCharset()` | Encodes/decodes bytes with UTF-8 in the default JDK 18+ configuration. |
| `new FileReader(file)`, `new FileWriter(file)` | Uses the default charset | Reads/writes UTF-8 text in the default configuration. |
| `new InputStreamReader(stream)`, `new OutputStreamWriter(stream)` | Uses the default charset | The default byte–character bridge switches to UTF-8. |
| Certain constructors of `Scanner`, `Formatter`, `PrintStream` without a charset | Per the constructor's own contract, may use the default charset | Check the specific overload being called; standard streams have separate rules explained below. |
| `Files.readString(path)`, `Files.writeString(path, text)`, and `Files.newBufferedReader(path)` | **Already defaulted to UTF-8 before JDK 18** | Not new behavior from JEP 400; you can pass a charset explicitly to express the data format's requirement. |
| `javac` when reading `.java` source code without `-encoding` | Uses the compilation environment's default charset | Non-UTF-8 source files may cause errors or corrupted characters when switching JDKs; specify source encoding explicitly. |

**Distinguish two concepts:** the *JVM default charset* (`Charset.defaultCharset()`) is not synonymous with the charset used by every Java API. Many APIs have a previously fixed charset or accept their own charset via arguments.

## 3. Practical Testing on JDK 18 and Later

The following example writes a file in UTF-8, reads it back using `FileReader` without specifying a charset to illustrate the default rule, and then compares it with reading using an explicit charset. The example is compatible with Java 18 and modern JDKs.

```java
import java.io.FileReader;
import java.io.StringWriter;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class Utf8DefaultDemo {
    public static void main(String[] args) throws Exception {
        String original = "Tiếng Việt: cà phê";
        Path file = Path.of("demo-utf8.txt");

        // Encode explicitly so the data on disk is always UTF-8.
        Files.write(file, original.getBytes(StandardCharsets.UTF_8));

        System.out.println("Default charset: " + Charset.defaultCharset());

        // Demonstrates an API affected by JEP 400.
        try (FileReader reader = new FileReader(file.toFile())) {
            StringWriter buffer = new StringWriter();
            reader.transferTo(buffer);
            System.out.println("Default decode matches: "
                    + original.equals(buffer.toString()));
        }

        // Recommended approach when the file is explicitly defined as UTF-8.
        String explicit = Files.readString(file, StandardCharsets.UTF_8);
        System.out.println("Explicit UTF-8 matches: "
                + original.equals(explicit));
    }
}
```

Save the source with UTF-8 encoding, then run:

```bash
javac -encoding UTF-8 Utf8DefaultDemo.java
java Utf8DefaultDemo
```

In the default configuration on JDK 18+, the three expected lines of output are:

```text
Default charset: UTF-8
Default decode matches: true
Explicit UTF-8 matches: true
```

A notable point: `Files.readString(file, StandardCharsets.UTF_8)` always decodes using UTF-8 as requested by the program, even when the JVM is configured to use a different default charset. The `true` comparison verifies the character content after reading; whether accented characters display properly on the terminal also depends on the terminal's encoding.

### Inspecting the Byte Format

```java
byte[] utf8 = "cà".getBytes(StandardCharsets.UTF_8);
for (byte b : utf8) {
    System.out.printf("%02X ", Byte.toUnsignedInt(b));
}
// Byte sequence: 63 C3 A0
```

Because UTF-8 uses multiple bytes for some characters, **the number of characters does not necessarily equal the number of bytes**. For instance, `"cà"` has two characters but three UTF-8 bytes. This is an important distinction when limiting payload size, calculating record lengths, or interfacing with systems that use another encoding.

## 4. Limitations That Must Be Understood Accurately

### 4.1. The Console and Standard Streams Have Their Own Encodings

`System.in`, `System.out`, and `System.err` are tied to the terminal environment and may use charsets determined separately via `stdin.encoding`, `stdout.encoding`, and `stderr.encoding`. These values **may differ** from `Charset.defaultCharset()` and `file.encoding`.

Therefore, even when `Charset.defaultCharset()` is UTF-8, you should not conclude that every `System.out.println("Tiếng Việt")` line will display correctly on every terminal. Depending on the platform, check the terminal, log capture tools, and standard stream charsets. When handling interactive input, avoid assuming `new InputStreamReader(System.in)` always uses the terminal's actual encoding; use `System.console()` when appropriate or choose a charset compatible with the known input source.

### 4.2. Legacy Data Does Not Automatically Turn into UTF-8

For example, if an old file was written in ISO-8859-1, reading it as UTF-8 will not restore the data correctly. Once you **know for certain** the source data's charset, you must decode it with that charset first, and only then encode it to UTF-8 if conversion is needed:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path legacyFile = Path.of("old-latin1.txt");
Path utf8File = Path.of("converted-utf8.txt");

// Only use ISO-8859-1 when that is genuinely the source file's encoding.
String content = Files.readString(legacyFile, StandardCharsets.ISO_8859_1);
Files.writeString(utf8File, content, StandardCharsets.UTF_8);
```

A string that was decoded incorrectly and then written back can still contain corrupted characters. Determine the original encoding from the specification, metadata, or the system that produced the file; **you cannot rely on JEP 400 to automatically detect all encodings**.

### 4.3. Charset Does Not Resolve All Platform Differences

UTF-8 by default does not unify line endings (`\n` vs `\r\n`), Unicode normalization forms, mandatory encodings in external protocols, or font/terminal rendering rules. To exchange data reliably, an application must also specify those rules according to the format requirements.

## 5. `file.encoding` Configuration and Checks During JDK Upgrades

On JDK 18 and later, the supported values for `file.encoding` at **JVM startup** are:

| Option | Effect | When to use |
| --- | --- | --- |
| `-Dfile.encoding=UTF-8` | Selects UTF-8 as the default charset. | Clarifying runtime configuration or verifying encoding behavior. |
| `-Dfile.encoding=COMPAT` | Selects the encoding in an environment-dependent way like JDK 17 and earlier, via `native.encoding`. | Investigating an application prior to migration to identify parts that depend on legacy encoding. |
| Other values, e.g., `-Dfile.encoding=windows-1252` | **Not specified as supported values**. | Do not use as a portable configuration approach. |

You can run the demo under both configurations to detect encoding dependencies:

```bash
java -Dfile.encoding=UTF-8 Utf8DefaultDemo
java -Dfile.encoding=COMPAT Utf8DefaultDemo
```

If the machine's `native.encoding` is not UTF-8, the `Default decode matches` result may differ between the two runs. If both produce the same result, that alone is **not enough** to claim the application has no encoding risks; the environment might already use UTF-8 or the test data might contain only ASCII.

Check directly on the machine running the program:

```java
import java.nio.charset.Charset;

System.out.println("defaultCharset = " + Charset.defaultCharset());
System.out.println("file.encoding = "
        + System.getProperty("file.encoding"));
System.out.println("native.encoding = "
        + System.getProperty("native.encoding"));
System.out.println("stdout.encoding = "
        + System.getProperty("stdout.encoding"));
```

`native.encoding` indicates the encoding provided by the host environment and may differ from UTF-8. It is not a flag for applications to arbitrarily override. Do not rely on calling `System.setProperty("file.encoding", "...")` while the JVM is already running to change how APIs decode; configuration is established at JVM startup.

`COMPAT` is useful for **diagnosing migrations**, but it should not become a permanent contract for applications exchanging files with each other. Data formats should explicitly specify the charset at the point of reading and writing.

## 6. Writing Portable and Maintainable Applications

In application code, bind the charset to the **data contract** rather than letting it depend on machine settings:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path report = Path.of("report.txt");
String text = "Báo cáo: hoàn thành";

// The file is defined as UTF-8, consistent across all machines.
Files.writeString(report, text, StandardCharsets.UTF_8);
String loaded = Files.readString(report, StandardCharsets.UTF_8);

if (!text.equals(loaded)) {
    throw new IllegalStateException("Content mismatch");
}

// Convert bytes for protocols requiring UTF-8.
byte[] payload = loaded.getBytes(StandardCharsets.UTF_8);
String reconstructed = new String(payload, StandardCharsets.UTF_8);
```

Key practical choices:

1. **Declare the charset at I/O boundaries.** For files, HTTP payloads, message queues, CSVs, or internal protocols, explicitly declare UTF-8 if that is the convention. If a standard requires a different encoding, use that standard's exact encoding.
2. **Keep source code encoding consistent.** Save `.java` files in UTF-8; you can use `javac -encoding UTF-8` or the equivalent encoding setting in your build tool.
3. **Audit places where no charset is passed.** Search for `new String(bytes)`, `getBytes()`, `FileReader`, `FileWriter`, `InputStreamReader`, and similar constructors. Decide based on the data format rather than mechanically replacing every call.
4. **Test with real data containing accents and non-ASCII characters.** Use Vietnamese text, personal names, currency symbols, and emojis if the application may encounter them. Verify both the bytes after writing and the characters after reading.
5. **Migrate legacy systems intentionally.** Know the source charset before reading, convert data with tests, and align charsets across dependent systems.

### Self-Check Exercise

A Java service writes CSV using `new FileWriter("orders.csv")` on JDK 17 running on a machine whose default charset is `windows-1252`. After upgrading to JDK 18+, the service uses the same source code to write the CSV, while an external program still decodes the CSV as `windows-1252`.

- **What can change?** `FileWriter` switches to UTF-8 under the JDK 18+ default, while the external reader outside the JVM still uses the legacy encoding; non-ASCII characters may display incorrectly.
- **Where should this be fixed?** Align the encoding with the receiver: prefer a UTF-8 file contract and update the reader to UTF-8, or specify the other charset at the write site if the existing protocol requires it.
- **Should `COMPAT` be enabled permanently?** You should not treat a machine-dependent encoding as a data contract. `COMPAT` is appropriate for reproducing legacy behavior during diagnosis and migration.

## 7. Key Takeaways

JEP 400 makes UTF-8 the **consistent default charset** for Java SE APIs that depend on the default charset starting in JDK 18. This is an important foundation that makes applications more portable across operating systems, especially when working with multilingual text. However, legacy data, custom protocols, and terminals may still use other encodings; resilient applications always specify the charset according to their data format.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 27 — Migration Guide, Be Aware of the Default Charset](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).
- [Oracle Java SE 25 — Supported Encodings: Default Charset, standard streams, file.encoding](https://docs.oracle.com/en/java/javase/25/intl/supported-encodings.html).
- [Oracle Java SE 25 — Charset.defaultCharset() API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html).
