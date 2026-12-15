# Verifying Reads and Writes When `file.encoding` Differs from the API's Declared Charset

## 1. Objective: Decoupling JVM Configuration from the Data Contract

In the **JAVA_VERSION_JAVA18** module, [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400) makes UTF-8 the default charset for many Java APIs starting in JDK 18. This gives new programs more consistent behavior across operating systems. However, a file or protocol still has its own charset dictated by its format or producer.

This lesson belongs to the **Encoding Verification** chapter. The goal is to confirm what happens when the JVM property `file.encoding` differs from the charset an API is instructed to use:

- APIs **without a charset parameter** typically use `Charset.defaultCharset()`. On JDK 18+, the default is UTF-8 unless the JVM is launched in compatibility mode `-Dfile.encoding=COMPAT`.
- APIs **taking an explicit charset** must use the exact charset passed in, regardless of what `file.encoding` is set to.
- Some APIs have a **fixed charset rule in their contract**. For instance, `Files.readString(path)` and `Files.writeString(path, text)` use UTF-8 rather than reading `file.encoding`.
- A legacy format such as Windows-1252 must still be read as Windows-1252 if that is the file's contract. UTF-8 by default does not automatically convert legacy bytes.

After this lesson, you will be able to inspect the default charset at JVM startup, distinguish default-reliant APIs from explicit-charset APIs, and prove that changing `file.encoding` does not alter the behavior of an API given an explicit charset.

## 2. What Does `file.encoding` Mean on JDK 18+?

`file.encoding` is the system property associated with the default charset used by Java APIs when no charset is specified. Under JEP 400:

- The default value on JDK 18+ is `UTF-8`.
- You can launch the JVM with `-Dfile.encoding=COMPAT` to request default charset behavior compatible with the platform's native environment. In that mode, `Charset.defaultCharset()` reflects the native charset selected by the JVM.
- `native.encoding` provides information about the runtime environment's native charset; this is environment information, not a per-file charset declaration.
- Only `UTF-8` and `COMPAT` are supported values for this purpose on JDK 18+. Passing an arbitrary charset name such as `-Dfile.encoding=windows-1252` is unsupported and has unspecified behavior.

Example check in code:

```java
import java.nio.charset.Charset;

System.out.println("file.encoding="
        + System.getProperty("file.encoding"));
System.out.println("native.encoding="
        + System.getProperty("native.encoding"));
System.out.println("defaultCharset="
        + Charset.defaultCharset().name());
```

Do not call `System.setProperty("file.encoding", ...)` at runtime to switch the default charset. The default charset is initialized and cached by the runtime; modifying a system property string afterward is not a supported mechanism to reconfigure existing APIs or cached charsets. Select the required mode **at JVM launch**.

### 2.1. `COMPAT` Does Not Mean One Fixed Charset

`-Dfile.encoding=COMPAT` tells the JDK to use behavior compatible with the environment's native charset. The concrete result depends on the operating system, locale, and runtime configuration. On a modern Linux system with a UTF-8 locale, the native charset may still be UTF-8; in that case, `COMPAT` and default UTF-8 produce the exact same result.

Therefore, `COMPAT` cannot be used to guarantee that a program runs in Windows-1252 or ISO-8859-1 across every machine. If a file is specified as Windows-1252, pass `Charset.forName("windows-1252")` directly to the file read/write API.

### 2.2. `file.encoding` Is Not File Metadata

A plain text file contains only bytes. The filesystem does not store a mandatory charset for file contents. If a file was created by another system, its charset must come from a contract, configuration, documentation, BOM, or format metadata.

For example, byte `E9` can represent `é` in Windows-1252, yet it is not a valid standalone UTF-8 sequence. Reading that file with the default UTF-8 charset cannot turn it into valid text. You must use the file's charset:

```java
var legacy = java.nio.charset.Charset.forName("windows-1252");
String text = Files.readString(Path.of("legacy.txt"), legacy);
```

## 3. Default-Charset APIs vs. Explicit-Charset APIs

| API | How charset is chosen | Depends on `file.encoding`? |
| --- | --- | --- |
| `new String(bytes)` | `Charset.defaultCharset()` | Yes |
| `text.getBytes()` | `Charset.defaultCharset()` | Yes |
| `new InputStreamReader(input)` | Default charset | Yes |
| `new OutputStreamWriter(output)` | Default charset | Yes |
| `new FileReader(file)` / `new FileWriter(file)` | Default charset on modern JDKs | Yes |
| `new String(bytes, charset)` | Passed-in charset | No |
| `text.getBytes(charset)` | Passed-in charset | No |
| `new InputStreamReader(input, charset)` | Passed-in charset | No |
| `new OutputStreamWriter(output, charset)` | Passed-in charset | No |
| `new FileReader(file, charset)` / `new FileWriter(file, charset)` | Passed-in charset | No |
| `Files.readString(path, charset)` / `Files.writeString(path, text, charset)` | Passed-in charset | No |
| `Files.readString(path)` / `Files.writeString(path, text)` | UTF-8 by API contract | No |

For text files, overloads taking `Charset` make the data format explicit at the conversion point. This matters when an application must process both modern UTF-8 files and legacy files with known charsets.

### 3.1. APIs Without a Charset Parameter

```java
byte[] bytes = Files.readAllBytes(Path.of("input.txt"));

// Depends on Charset.defaultCharset().
String implicitText = new String(bytes);

// Also depends on Charset.defaultCharset().
byte[] implicitBytes = implicitText.getBytes();
```

On JDK 18+, the typical default is UTF-8, yet if an application runs with `-Dfile.encoding=COMPAT` on a machine whose native charset is not UTF-8, results can differ. This is why these overloads should not be used to define portable file formats or cross-machine protocols.

### 3.2. APIs Taking an Explicit Charset

```java
import java.nio.charset.StandardCharsets;

String explicitText = new String(bytes, StandardCharsets.UTF_8);
byte[] explicitBytes = explicitText.getBytes(StandardCharsets.UTF_8);
```

The passed-in charset determines the conversion. `file.encoding` neither overrides `StandardCharsets.UTF_8` nor turns Windows-1252 bytes into UTF-8.

### 3.3. APIs with Fixed UTF-8

```java
String text = Files.readString(Path.of("message.txt"));
Files.writeString(Path.of("message-out.txt"), text);
```

The charset-less overloads of `Files.readString` and `Files.writeString` use UTF-8 by API contract. They do not read `Charset.defaultCharset()`. If the source file is not UTF-8, use the overload taking a charset:

```java
var cp1252 = java.nio.charset.Charset.forName("windows-1252");
String legacyText = Files.readString(Path.of("legacy.txt"), cp1252);
Files.writeString(Path.of("legacy-copy.txt"), legacyText, cp1252);
```

Do not assume every API in `java.nio.file.Files` follows the same rule: check the specific overload and API documentation.

## 4. Verification Example: UTF-8 File and Windows-1252 File

The following example uses two known formats:

- `utf8-data.txt` has a UTF-8 contract.
- `legacy-windows-1252.txt` has a Windows-1252 contract and contains `café €`. In Windows-1252, the bytes for this string are `63 61 66 E9 20 80`.

The program writes and reads using explicit charsets while comparing against default-charset APIs. Diagnostics are printed using ASCII labels and hex bytes so they do not depend on how the terminal renders Vietnamese.

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HexFormat;

public final class FileEncodingPropertyCheck {
    public static void main(String[] args) throws Exception {
        Charset defaultCharset = Charset.defaultCharset();
        Charset windows1252 = Charset.forName("windows-1252");

        String utf8Text = "Tiếng Việt 🚀";
        Path utf8File = Path.of("utf8-data.txt");

        // Write strictly according to the UTF-8 contract.
        Files.writeString(utf8File, utf8Text, StandardCharsets.UTF_8);
        byte[] utf8Bytes = Files.readAllBytes(utf8File);

        String utf8ExplicitRead =
                new String(utf8Bytes, StandardCharsets.UTF_8);
        String utf8DefaultRead = new String(utf8Bytes);

        byte[] explicitUtf8Output =
                utf8Text.getBytes(StandardCharsets.UTF_8);
        byte[] defaultOutput = utf8Text.getBytes();

        String legacyText = "café €";
        Path legacyFile = Path.of("legacy-windows-1252.txt");

        // Legacy file must use the charset prescribed by its format.
        byte[] legacyBytes = legacyText.getBytes(windows1252);
        Files.write(legacyFile, legacyBytes);

        String legacyExplicitRead =
                Files.readString(legacyFile, windows1252);
        String legacyDefaultRead = new String(legacyBytes);

        System.out.println("file.encoding="
                + System.getProperty("file.encoding"));
        System.out.println("native.encoding="
                + System.getProperty("native.encoding"));
        System.out.println("defaultCharset=" + defaultCharset.name());

        System.out.println("utf8FileHex=" + hex(utf8Bytes));
        System.out.println("utf8ExplicitReadMatches="
                + utf8Text.equals(utf8ExplicitRead));
        System.out.println("utf8DefaultReadMatches="
                + utf8Text.equals(utf8DefaultRead));
        System.out.println("explicitUtf8OutputHex=" + hex(explicitUtf8Output));
        System.out.println("defaultOutputHex=" + hex(defaultOutput));
        System.out.println("defaultIsUtf8="
                + defaultCharset.equals(StandardCharsets.UTF_8));

        System.out.println("legacyFileHex=" + hex(legacyBytes));
        System.out.println("legacyExplicitReadMatches="
                + legacyText.equals(legacyExplicitRead));
        System.out.println("legacyDefaultReadMatches="
                + legacyText.equals(legacyDefaultRead));

        // Files.readString(path) has a fixed UTF-8 contract.
        try {
            String fixedUtf8Read = Files.readString(legacyFile);
            System.out.println("legacyReadWithFilesDefault="
                    + legacyText.equals(fixedUtf8Read));
        } catch (java.io.IOException malformedUtf8) {
            System.out.println("legacyReadWithFilesDefault=REJECTED_AS_UTF8");
        }

        // Windows-1252 byte vector must be preserved exactly.
        byte[] expectedLegacy = {
                0x63, 0x61, 0x66, (byte) 0xE9, 0x20, (byte) 0x80
        };
        if (!Arrays.equals(expectedLegacy, legacyBytes)) {
            throw new AssertionError("Windows-1252 vector mismatch");
        }
    }

    private static String hex(byte[] bytes) {
        return HexFormat.ofDelimiter(" ").withUpperCase().formatHex(bytes);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 FileEncodingPropertyCheck.java
java FileEncodingPropertyCheck
```

The program verifies three points:

1. Reading the UTF-8 file with `new String(bytes, UTF_8)` must always match the original string; reading with `new String(bytes)` matches only when the default charset is also UTF-8.
2. Reading the Windows-1252 file with `Files.readString(path, windows1252)` must match the original string; reading with `new String(bytes)` depends on the default charset and may substitute characters if default is UTF-8.
3. `Files.readString(path)` uses fixed UTF-8. When a Windows-1252 file contains bytes invalid under UTF-8, the API rejects it with an IOException instead of guessing a legacy charset.

If the native environment also uses UTF-8, default-based results may match explicit UTF-8. That is normal and does not invalidate the check: the program still prints the active charsets and tests the Windows-1252 format separately.

## 5. Running the Same Program with Both `file.encoding` Modes

On JDK 18+, compare default UTF-8 against compatibility mode:

```bash
java FileEncodingPropertyCheck
java -Dfile.encoding=COMPAT FileEncodingPropertyCheck
```

On PowerShell, these commands can also run directly:

```powershell
java FileEncodingPropertyCheck
java -Dfile.encoding=COMPAT FileEncodingPropertyCheck
```

Compare the `file.encoding`, `native.encoding`, and `defaultCharset` lines. In the default run, `defaultCharset` is UTF-8. With `COMPAT`, the default charset follows the native environment; if the native environment is UTF-8, both runs may produce identical results.

Do not pass `-Dfile.encoding=windows-1252` to force the JVM to switch its default charset. On JDK 18+, arbitrary charset values are unsupported. To handle a Windows-1252 file, declare that charset in the API:

```java
Charset windows1252 = Charset.forName("windows-1252");
String text = Files.readString(path, windows1252);
```

If a legacy application needs testing in compatibility mode, launch each configuration in **a fresh JVM**. Do not call `System.setProperty("file.encoding", "COMPAT")` after the JVM has started and expect all APIs to switch charsets.

## 6. Interpreting Results: What Must Change and What Must Stay Constant?

| Observation | Proper interpretation |
| --- | --- |
| `Charset.defaultCharset()` changes between runs | The JVM is running with different default-charset modes; only default-reliant APIs are affected. |
| `new String(bytes)` changes output | This API depends on the default charset; verify the source byte contract. |
| `text.getBytes()` changes bytes | This API depends on the default charset; unsuitable for fixed file/protocol formats. |
| `new String(bytes, UTF_8)` keeps identical output | The explicit charset controls decoding and is not overridden by `file.encoding`. |
| `text.getBytes(UTF_8)` keeps identical bytes | The explicit charset controls encoding and is not overridden by `file.encoding`. |
| `Files.readString(path)` reads UTF-8 regardless of default | This is the API's fixed contract, independent of the default charset. |
| `Files.readString(path, windows1252)` reads legacy file cleanly | The file's charset was passed explicitly. |

A good test must verify both **String values** and **output bytes**. Merely printing characters to a console can mislead if the console has a different charset or font. Use `HexFormat`, `Arrays.equals`, and `String.equals` to assert.

## 7. Exceptions and Common Misconceptions

### 7.1. `file.encoding` Does Not Convert Files Automatically

Changing the default charset does not rewrite existing files, attach charset metadata to files, or alter bytes on disk. It affects only APIs that query the default charset at runtime. File bytes change only when an application explicitly writes new content.

### 7.2. Explicit-Charset APIs Follow the Passed-In Charset

If you call `Files.readString(path, StandardCharsets.UTF_8)`, data is decoded as UTF-8 even if `file.encoding` is `COMPAT`. Likewise, `OutputStreamWriter(out, UTF_8)` always encodes as UTF-8. The contract at the API call site governs behavior.

### 7.3. `Files.readString(path)` Is Not Like `new String(bytes)`

The two calls look similar yet follow different rules:

- `new String(bytes)` uses the JVM's default charset.
- `Files.readString(path)` uses UTF-8 per the API specification.

This is a critical distinction when migrating code from legacy APIs to NIO.2 or testing across multiple operating systems.

### 7.4. `Properties.load(InputStream)` Has Its Own Rule

`Properties.load(InputStream)` interprets bytes as ISO-8859-1 and supports `\uXXXX` Unicode escapes; it does not take its charset from `file.encoding`. If a properties file is saved as UTF-8, use `Properties.load(Reader)` with `InputStreamReader(input, UTF_8)` to specify the charset explicitly.

### 7.5. Console and Standard Streams Can Have Their Own Charsets

Do not infer the terminal's charset solely from `file.encoding`. When inspecting output, use `System.out.charset()` and `System.err.charset()` on JDK 18+, and `System.console().charset()` when a console exists. A console may not exist inside an IDE or pipe. The display charset is a separate boundary from file charsets.

## 8. Procedure for Selecting and Verifying Charsets

1. **Identify source/target format:** file, HTTP, classpath, database, or process stream? Which charset does the specification or producer dictate?
2. **Inspect runtime defaults:** print `file.encoding`, `native.encoding`, and `Charset.defaultCharset()` at program startup when diagnosing.
3. **Pass charset at the API:** pass `StandardCharsets.UTF_8` or the format's specific charset to the appropriate constructor/overload.
4. **Compare actual bytes:** use `Files.readAllBytes`, `HexFormat`, and sample byte vectors to verify.
5. **Compare decoded strings:** use `String.equals` and, when needed, `codePoints()` to detect character substitution.
6. **Run both JVM configurations:** compare default UTF-8 against `-Dfile.encoding=COMPAT`; results of explicit-charset APIs must remain unchanged.
7. **Check console separately:** do not treat terminal display bugs as proof that a file is corrupted; inspect stream charsets and captured bytes.

Flowchart:

```text
Does data have a charset in its contract?
   |-- Yes --> Pass that charset to the API.
   |
   +-- Unclear --> Verify metadata/producer; do not guess from file.encoding.
                      |
                      v
             Does the API accept Charset?
               |-- Yes --> Use explicit charset.
               |
               +-- No --> Confirm whether the API actually uses default
                             or specifies a fixed charset.
                      |
                      v
              Compare bytes + String across both JVM configs.
```

## 9. Exercises and Completion Criteria

1. Run `FileEncodingPropertyCheck` under the default JVM configuration and `-Dfile.encoding=COMPAT`. Record the actual default charset of each run.
2. Confirm that UTF-8 files always read cleanly with `new String(bytes, UTF_8)` and `Files.readString(path, UTF_8)`.
3. Create a Windows-1252 file containing bytes `63 61 66 E9 20 80`. Confirm that the Windows-1252 overload reads cleanly while the fixed UTF-8 overload rejects it.
4. Compare `new String(bytes)` and `text.getBytes()` between both runs. Explain why results change only when the default charset differs.
5. Verify that `Files.readString(path)` and `Files.writeString(path, text)` do not change their UTF-8 rule when `file.encoding` changes.
6. Try passing `-Dfile.encoding=windows-1252` on JDK 18+ and explain why arbitrary values must not be relied upon as a portable configuration.
7. Try calling `System.setProperty("file.encoding", ...)` inside a running program; confirm that this is not a way to reconfigure the default charset.

**Completion criteria:** you can distinguish default-charset APIs, explicit-charset APIs, and fixed-UTF-8 APIs; accurately explain the roles of `file.encoding`, `native.encoding`, and `COMPAT`; prove that explicit APIs are not overridden by the default charset; and read/write legacy files using their declared charset rather than guessing from JVM settings.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default UTF-8, `COMPAT` mode, and the `native.encoding` property.
- [Java SE Charset](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html): `Charset.defaultCharset()` and runtime charsets.
- [Java SE Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): UTF-8 rules of `readString`/`writeString` and charset overloads.
- [Java SE String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): charset constructors and `getBytes(Charset)`.
- [Java SE FileReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/FileReader.html) and [FileWriter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/FileWriter.html): default-charset and explicit-charset overloads.
