# Reading `file.encoding` and `native.encoding` to Distinguish the JVM's Choice from the Host Environment Encoding

## 1. Two Properties That Describe Two Different Things

Since Java 18, **UTF-8 is the default charset** for Java SE APIs that depend on the default charset under **JEP 400**. When running the JVM in a standard configuration, `Charset.defaultCharset()` returns UTF-8 across operating systems.

When inspecting an application, you often encounter two system properties:

- `file.encoding`: indicates the default charset choice that the JDK uses for APIs relying on the default charset.
- `native.encoding`: indicates the encoding name of the underlying host environment, useful when you need to know the charset that pre-JDK 18 environments might have used.

These two values **can be the same or different**. For example, a Windows machine might have a native encoding of `windows-1258`, yet a JDK 18+ JVM still chooses UTF-8 as its default charset. In that case, `file.encoding` reflects UTF-8 while `native.encoding` reflects the host environment's encoding.

This lesson belongs to the **UTF-8 by Default** chapter of `JAVA_VERSION_JAVA18`. Its goal is to read both properties accurately, understand their relationship with `Charset.defaultCharset()`, recognize compatibility mode, and check the impact when upgrading applications to modern JDKs.

## 2. Role of Each Property

### 2.1. `file.encoding` — The JDK's Default Charset Choice

`file.encoding` is the system property associated with the JDK's **default charset**. In standard configurations from JDK 18 onward, its runtime value is `UTF-8`.

APIs that use the default charset—such as `String.getBytes()`, `new String(byte[])`, or certain constructors of `FileReader` and `InputStreamReader`—rely on this choice. You can inspect the default charset via the standard API:

```java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset().name());
System.out.println(System.getProperty("file.encoding"));
```

`Charset.defaultCharset()` is the API for obtaining the default charset that Java applications should rely on when they genuinely intend to use the default charset. `file.encoding` is useful for diagnosing startup configuration and understanding JDK behavior.

### 2.2. `native.encoding` — The Host Environment's Encoding

`native.encoding` was introduced in JDK 17 to provide information about the host environment's encoding. It is particularly useful when an application needs to investigate pre-Java 18 default-charset behavior or runs in compatibility mode.

For example, in one environment:

```text
file.encoding   = UTF-8
native.encoding = windows-1258
```

This means the JVM chose UTF-8 as the default charset, while the native encoding detected by the JDK from the environment is `windows-1258`. APIs depending on the default charset will follow the UTF-8 choice; do not assume every file, terminal, or external program is also using UTF-8.

`native.encoding` is read-only informational data, **not a setting for applications to reset the operating system's encoding**. Passing `-Dnative.encoding=...` at launch or calling `System.setProperty("native.encoding", "...")` has no effect on changing the native encoding detected by the JDK.

### 2.3. Comparison Table

| Property / API | Meaning | What it is used for |
| --- | --- | --- |
| `Charset.defaultCharset()` | The actual default charset of the JVM | Standard API to inspect the default charset |
| `file.encoding` | The JDK's default charset choice at startup | Diagnosing UTF-8 or compatibility mode |
| `native.encoding` | The host environment encoding detected by the JDK | Investigating legacy environments and COMPAT mode |
| `stdin.encoding` | Charset used for standard input | Decoding bytes received from terminal/standard input |
| `stdout.encoding` | Charset used for standard output | Encoding text sent to standard output |
| `stderr.encoding` | Charset used for standard error | Encoding text sent to standard error |

**Do not equate `native.encoding` with the charset of every data source.** A file may be created by an application using a different encoding; sockets and HTTP have their own protocols; the console may use its own charset.

## 3. Relationship Between `file.encoding` and `native.encoding` Since JDK 18

JEP 400 specifies UTF-8 as the default charset starting in JDK 18, while providing `COMPAT` mode to test or retain compatibility with earlier JDK releases.

The two supported values for `file.encoding` at startup on JDK 18+ are:

- `UTF-8`: selects UTF-8 as the default charset.
- `COMPAT`: selects the default charset the way JDK 17 and earlier releases determined it from the environment.

Other values are **not supported by the specification**; do not use an arbitrary charset name to configure the JVM's default charset.

### 3.1. Value Matrix

| Startup configuration | `Charset.defaultCharset()` | `file.encoding` after startup | `native.encoding` |
| --- | --- | --- | --- |
| `file.encoding` unset on JDK 18+ | UTF-8 | Typically `UTF-8` | Host environment encoding |
| `-Dfile.encoding=UTF-8` | UTF-8 | `UTF-8` | Still the host environment encoding |
| `-Dfile.encoding=COMPAT` | Charset determined from environment as in JDK 17 and earlier | Equals the runtime value of `native.encoding` | Host environment encoding |
| `-Dfile.encoding=windows-1258` on JDK 18+ | Unspecified | Unsupported behavior | Unchanged |

In the `UTF-8` row, `file.encoding` and `native.encoding` can differ. In the `COMPAT` row, the runtime value of `file.encoding` becomes equal to the runtime value of `native.encoding`.

This table describes JDK 18 and later. Do not apply `-Dfile.encoding=COMPAT` to JDK 17 and earlier as a supported compatibility mode: the `COMPAT` value is a JEP 400 mechanism introduced in JDK 18.

### 3.2. Example When Native Encoding Is Not UTF-8

Suppose a machine has native encoding `windows-1258`:

- Normal JDK 18+ run: `Charset.defaultCharset()` is UTF-8.
- Run with `-Dfile.encoding=UTF-8`: default charset remains UTF-8; `native.encoding` still reports `windows-1258`.
- Run with `-Dfile.encoding=COMPAT`: default charset falls back to the legacy environment-based selection; the runtime value of `file.encoding` matches `native.encoding`.

Thus, the two properties distinguish **the JVM's choice** from **the encoding characteristics detected by the JDK from the host machine**.

## 4. Reading the Values in a Java Program

The following example reads both system properties and displays the result of the standard API:

```java
import java.nio.charset.Charset;

public class CharsetEnvironmentInfo {
    public static void main(String[] args) {
        String fileEncoding = System.getProperty("file.encoding");
        String nativeEncoding = System.getProperty("native.encoding");

        System.out.println("Charset.defaultCharset() = "
                + Charset.defaultCharset().name());
        System.out.println("file.encoding = " + fileEncoding);
        System.out.println("native.encoding = " + nativeEncoding);
    }
}
```

Illustrative output on a machine whose native encoding is not UTF-8:

```text
Charset.defaultCharset() = UTF-8
file.encoding = UTF-8
native.encoding = windows-1258
```

Actual output depends on the environment. Do not hard-code `windows-1258` in application logic; the example merely illustrates the case where the two properties differ.

### 4.1. `native.encoding` May Not Exist on Older Runtimes

`native.encoding` was introduced in JDK 17. When a program must run across multiple JDK generations or vendors, check for `null` before using it:

```java
import java.nio.charset.Charset;

String nativeEncoding = System.getProperty("native.encoding");

Charset hostEncoding = nativeEncoding != null
        ? Charset.forName(nativeEncoding)
        : Charset.defaultCharset();

System.out.println("Host encoding candidate = "
        + hostEncoding.name());
```

This fallback is suitable for display or diagnostics. It **does not turn `hostEncoding` into a standard charset for all files or protocols**. When reading a file, use the charset defined by that file's contract.

### 4.2. Do Not Use `Charset.forName("default")`

There is no standard charset named `default` to retrieve the default charset. On modern JDKs, calling:

```java
Charset.forName("default");
```

throws `UnsupportedCharsetException`. Use `Charset.defaultCharset()` to retrieve the default charset, or `Charset.forName(nativeEncoding)` when converting a valid encoding name from `native.encoding` into a `Charset` object.

## 5. Checking JVM Configuration from the Command Line

### 5.1. Displaying System Properties

The JDK provides `-XshowSettings:properties` to print system properties at startup:

```bash
java -XshowSettings:properties -version
```

On Linux/macOS, you can filter for the two properties of interest:

```bash
java -XshowSettings:properties -version 2>&1 | grep -E 'file.encoding|native.encoding'
```

On Windows PowerShell:

```powershell
java -XshowSettings:properties -version 2>&1 |
    Select-String 'file.encoding|native.encoding'
```

Depending on the JDK vendor and version, the order and alignment of the output may vary. The goal is to read the runtime values without relying on display formatting.

### 5.2. Running the Program in Both Modes for Comparison

Compile the example with UTF-8:

```bash
javac -encoding UTF-8 CharsetEnvironmentInfo.java
```

Run with the UTF-8 configuration:

```bash
java -Dfile.encoding=UTF-8 CharsetEnvironmentInfo
```

Run in compatibility mode on JDK 18+:

```bash
java -Dfile.encoding=COMPAT CharsetEnvironmentInfo
```

Compare three values:

1. Does `Charset.defaultCharset()` change?
2. Does runtime `file.encoding` equal `native.encoding` when running in COMPAT?
3. Does `native.encoding` remain unchanged between the two runs?

If the native encoding is not UTF-8, the COMPAT run typically shows the default charset reverting to the legacy environment encoding. If the native encoding is already UTF-8, both runs may produce identical output; that does not prove the application has no encoding dependencies.

**Note:** `-Dfile.encoding=COMPAT` must appear before the main class name or `-jar` in the `java` command because it is a JVM startup option.

## 6. Why Should You Not Modify the System Property After JVM Startup?

Do not attempt to change the default charset with code like:

```java
System.setProperty("file.encoding", "windows-1258");
```

Changing a property value in `System.getProperty()` is not a supported mechanism for reconfiguring the default charset. The JDK determines the default charset during startup; APIs relying on the default charset are not designed for applications to switch charsets arbitrarily mid-lifecycle.

Likewise, `native.encoding` reflects the host environment encoding detected by the JDK. Setting a value on this property does not change the locale, code page, terminal, or operating system configuration.

If an application needs to read data using a specific charset, pass the charset directly to the API:

```java
import java.io.FileReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

try (var reader = new FileReader(
        Path.of("legacy.txt").toFile(),
        StandardCharsets.UTF_8)) {
    // This file is read explicitly using UTF-8.
}
```

If the legacy file is actually Windows-1258, replace UTF-8 with the confirmed source charset. This controls each I/O boundary without altering JVM-wide settings.

## 7. `native.encoding` Is Not the Console Charset

An important point when investigating garbled Vietnamese text is not to use `native.encoding` to draw conclusions about the encodings of `System.in`, `System.out`, and `System.err`.

Standard streams can use their own charsets:

| Stream | Property |
| --- | --- |
| `System.in` | `stdin.encoding` |
| `System.out` | `stdout.encoding` |
| `System.err` | `stderr.encoding` |

Since Java 18, `PrintStream.charset()` allows inspecting the charset a `PrintStream` uses:

```java
import java.nio.charset.Charset;

System.out.println("default = "
        + Charset.defaultCharset().name());
System.out.println("stdout = "
        + System.out.charset().name());
System.err.println("stderr = "
        + System.err.charset().name());
```

`System.out` can use a charset different from `Charset.defaultCharset()`. Therefore, if Vietnamese characters display incorrectly in the terminal, inspect the standard stream charsets and the terminal—not just `file.encoding` or `native.encoding`.

Similarly, `System.in` is a byte stream. When creating an `InputStreamReader` or `Scanner` to read terminal data, use the input source's charset. File, socket, or HTTP charsets must still follow their own contracts.

## 8. `javac` and Source Code Encoding

`file.encoding` and `native.encoding` are also useful when investigating compilation errors in source code containing non-ASCII characters. Per Oracle documentation, `javac` reads `.java` files using the default charset if the `-encoding` option is not passed.

If source code is saved in UTF-8, declare it explicitly:

```bash
javac -encoding UTF-8 MyApplication.java
```

If legacy source code is saved in another encoding, specify the source file's exact encoding in the build configuration. Do not use the host machine's encoding as an implicit convention for the entire repository.

Distinguish three stages:

- **Source encoding:** how `javac` decodes `.java` files into characters during compilation.
- **Runtime default charset:** how APIs relying on the default charset convert bytes and text at runtime.
- **External protocol/file encoding:** how external systems specify sent or stored data bytes.

All three stages may use UTF-8, but each must be configured or specified according to its respective contract.

## 9. Real-World Scenario When Upgrading to JDK 18+

Suppose a Java 17 application runs on a machine whose native encoding is `windows-1258`. The code contains:

```java
String text = new String(Files.readAllBytes(Path.of("legacy.txt")));
```

The file `legacy.txt` was written in Windows-1258. On JDK 17, the JVM's default charset happened to match the environment encoding so the application read it properly. Upon upgrading to JDK 18, the default charset switches to UTF-8; the Windows-1258 bytes can be misdecoded.

In this situation:

1. `native.encoding` helps identify the prior environment encoding detected by the JDK.
2. `file.encoding` and `Charset.defaultCharset()` show the JVM's current default charset.
3. Running `-Dfile.encoding=COMPAT` reproduces compatibility behavior to confirm the hypothesis.
4. After confirming the file is genuinely Windows-1258, replace the call with an API specifying the source charset.

Example fix following the file contract:

```java
import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;

Path legacyFile = Path.of("legacy.txt");
Charset sourceCharset = Charset.forName("windows-1258");

String text = Files.readString(legacyFile, sourceCharset);
```

Do not switch every file in the application to `native.encoding`. Only files whose contract truly specifies that encoding should use it. If another file is UTF-8, it must continue to be read as UTF-8 even when the host machine's native encoding is Windows-1258.

### 9.1. Example Testing the Difference Between Two APIs

The following code writes a file in UTF-8 and reads it back using `FileReader` without a charset and `Files.readString`:

```java
import java.io.FileReader;
import java.io.StringWriter;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("sample.txt");
String original = "Tiếng Việt: cà phê";

Files.writeString(file, original, StandardCharsets.UTF_8);

String byFiles = Files.readString(file, StandardCharsets.UTF_8);

String byDefault;
try (var reader = new FileReader(file.toFile())) {
    var buffer = new StringWriter();
    reader.transferTo(buffer);
    byDefault = buffer.toString();
}

System.out.println("default = " + Charset.defaultCharset().name());
System.out.println("Files matches = " + original.equals(byFiles));
System.out.println("FileReader matches = " + original.equals(byDefault));
```

When the default charset is UTF-8, both reads can succeed. When run with `-Dfile.encoding=COMPAT` in an environment whose native encoding is not UTF-8, `Files.readString` still reads UTF-8 per its API contract, whereas `FileReader` can misread because it uses the default charset.

This example shows that `native.encoding` is an investigative clue, while an explicitly passed charset is how you define the file's contract.

## 10. Checklist for Diagnosing Encoding Bugs

When an application displays corrupted Vietnamese text after a JDK upgrade, check in order:

1. Call `Charset.defaultCharset()` to find the JVM's actual default charset.
2. Read `file.encoding` to inspect the startup default charset configuration.
3. Read `native.encoding` to see the host environment encoding detected by the JDK.
4. If needed, re-run on JDK 18+ with `-Dfile.encoding=COMPAT` to compare previous behavior.
5. Verify the actual charset of the file, socket, HTTP body, or data source.
6. Search for APIs that omit the charset parameter, such as `new String(bytes)`, `getBytes()`, `FileReader(file)`, and `InputStreamReader(stream)`.
7. Check `stdin.encoding`, `stdout.encoding`, and `stderr.encoding` separately if the bug occurs only in the console.
8. Fix at the I/O boundary using the specified charset; do not change system properties after JVM startup.
9. Add tests with Vietnamese text, non-BMP characters, and sample bytes to verify content.

### False Assumptions to Avoid

| Assumption | Why it is wrong |
| --- | --- |
| If `native.encoding` is not UTF-8, the application is using native encoding | JDK 18+ defaults to UTF-8; native only describes the host environment |
| If `file.encoding` equals UTF-8, every file is UTF-8 | Files may have been created in other encodings |
| Calling `System.setProperty("file.encoding", ...)` changes the default charset | This is not a supported configuration mechanism after startup |
| `native.encoding` can be set with `-Dnative.encoding` | This value is detected by the JDK; setting the property does not change the environment encoding |
| `native.encoding` is the terminal's charset | Standard streams have their own encodings |
| Getting correct results in COMPAT means the application is portable | It only reflects compatibility behavior in that test environment |

## 11. Self-Check Exercises

**Exercise 1.** On JDK 18+, a program prints `file.encoding=UTF-8` and `native.encoding=windows-1258`. Is that contradictory?

*Answer:* No. The JVM selects UTF-8 as the default charset under JEP 400; native encoding reflects the host environment's encoding.

**Exercise 2.** If you run `-Dfile.encoding=COMPAT` on JDK 18+, what will the runtime value of `file.encoding` be?

*Answer:* The runtime value of `file.encoding` equals the runtime value of `native.encoding`; the default charset is determined the way JDK 17 and earlier used.

**Exercise 3.** Can you call `System.setProperty("native.encoding", "UTF-8")` to force the JVM to treat the environment as UTF-8?

*Answer:* No. `native.encoding` is an informational property detected by the JDK. Setting it on the command line or via `System.setProperty` does not alter the native encoding.

**Exercise 4.** Must `Charset.defaultCharset()` and `System.out.charset()` necessarily be the same?

*Answer:* No. Standard streams can use separate charsets determined by the console environment and the `stdout.encoding` and `stderr.encoding` properties.

**Exercise 5.** A Windows-1258 file was read properly by a Java 17 application, but broke after upgrading to Java 18. How does `native.encoding` help?

*Answer:* It provides a clue about the environment encoding that the previous JDK may have used as its default. Confirm the file contract; then read using the explicit Windows-1258 charset rather than relying on the default charset.

## 12. Key Takeaways

`file.encoding` reflects the JDK's default charset choice; `native.encoding` reflects the host environment encoding detected by the JDK. Since JDK 18, UTF-8 is the typical default. The two values can differ when the JVM selects UTF-8 while the host machine has a different native encoding.

`-Dfile.encoding=UTF-8` and `-Dfile.encoding=COMPAT` are the two supported startup options on JDK 18+. `COMPAT` is useful for compatibility investigations; `native.encoding` is informational only and cannot be used to reconfigure the environment.

When building modern Java applications, use `Charset.defaultCharset()` to inspect the default charset, use both properties to diagnose the environment, and specify the charset explicitly per the contract at each I/O boundary. This keeps Vietnamese data accurate and ensures applications behave consistently across JDK upgrades.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 27 — Supported Encodings: Default Charset, file.encoding, and native.encoding](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html).
- [Oracle Java SE 27 — Migration Guide: Be Aware of the Default Charset](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).
- [Oracle Java SE 26 — System: Standard System Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/System.html).
- [Oracle Java SE 27 — Charset.defaultCharset()](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html).
