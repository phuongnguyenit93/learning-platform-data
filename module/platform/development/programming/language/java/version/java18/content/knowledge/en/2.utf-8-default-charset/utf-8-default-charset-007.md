# The UTF-8 and COMPAT Values of `file.encoding`: Supported Startup Configurations and Usage Limits

## 1. Why Does the JDK Have These Two Options?

Since **JDK 18**, **UTF-8 is the default charset** for Java SE APIs that depend on the default charset across all operating systems under **JEP 400**. As a result, applications usually behave the same way on Windows, Linux, macOS, or in containers.

However, some legacy applications were written when the default charset depended on the operating system and locale. For example, an application running on Windows may have read files in Windows-1258 via `new FileReader(file)` without specifying a charset. Upon upgrading to JDK 18+, that constructor defaults to UTF-8; legacy file data may be misread.

To support testing and migration, JDK 18+ allows setting the `file.encoding` startup property to **two supported values**:

- `UTF-8`: selects UTF-8 as the default charset.
- `COMPAT`: selects the default charset the way JDK 17 and earlier determined it from the environment.

These are two **JVM startup configuration** modes. `COMPAT` is primarily useful for investigating encoding dependencies during an upgrade. For new applications or data with clear contracts, specify the charset right at the read/write site.

## 2. What Does `file.encoding=UTF-8` Mean?

`file.encoding` is the system property associated with the JDK's default charset. On JDK 18 and later, when compatibility mode is not set, UTF-8 is the standard default.

You can request UTF-8 explicitly at startup:

```bash
java -Dfile.encoding=UTF-8 -jar app.jar
```

Or for an application launched from the classpath:

```bash
java -Dfile.encoding=UTF-8 -cp "classes;lib/*" com.example.Main
```

On Linux/macOS, the classpath separator is typically `:` instead of `;`.

When the JVM starts with this value:

- `Charset.defaultCharset()` returns UTF-8.
- `file.encoding` has the runtime value `UTF-8`.
- `native.encoding` still reflects the host environment's encoding; it may differ from UTF-8.
- APIs that actually use the default charset will use UTF-8, except APIs with their own encoding rules or standard streams with their own charsets.

Example check inside a program:

```java
import java.nio.charset.Charset;

public class EncodingMode {
    public static void main(String[] args) {
        System.out.println("default = "
                + Charset.defaultCharset().name());
        System.out.println("file.encoding = "
                + System.getProperty("file.encoding"));
        System.out.println("native.encoding = "
                + System.getProperty("native.encoding"));
    }
}
```

Illustrative output on a machine whose native encoding is Windows-1258:

```text
default = UTF-8
file.encoding = UTF-8
native.encoding = windows-1258
```

Having `file.encoding` and `native.encoding` differ is completely valid: the JVM chose UTF-8, while the host environment has a different native encoding.

## 3. What Does `file.encoding=COMPAT` Mean?

`COMPAT` is JEP 400's option to restore how the default charset was determined in JDK 17 and earlier releases. The default charset is then determined from the host environment, such as locale or OS encoding.

Run the program with:

```bash
java -Dfile.encoding=COMPAT -jar app.jar
```

In this mode:

- The default charset is determined the way JDK 17 and earlier used.
- `Charset.defaultCharset()` reflects that compatible charset.
- The runtime value of `file.encoding` is replaced with the runtime value of `native.encoding`.
- `native.encoding` remains informational about the environment encoding detected by the JDK.

Illustrative example if the host environment's native encoding is Windows-1258:

```text
default = windows-1258
file.encoding = windows-1258
native.encoding = windows-1258
```

If the host environment already uses UTF-8, `COMPAT` mode may still output UTF-8. Therefore, seeing `COMPAT` does not guarantee that the default charset differs from UTF-8.

### 3.1. Comparison Table

Assume the environment's `native.encoding` is `windows-1258`:

| Startup method | `Charset.defaultCharset()` | Runtime `file.encoding` | `native.encoding` |
| --- | --- | --- | --- |
| Property unset on JDK 18+ | UTF-8 | UTF-8 | windows-1258 |
| `-Dfile.encoding=UTF-8` | UTF-8 | UTF-8 | windows-1258 |
| `-Dfile.encoding=COMPAT` | windows-1258 | windows-1258 | windows-1258 |

This table illustrates the JDK 18+ rule when native encoding differs from UTF-8. The actual result of `COMPAT` depends on the running environment.

## 4. Why Are Only UTF-8 and COMPAT Supported?

On JDK 18+, the Java SE documentation specifies that `file.encoding` can be set at startup to one of two values: `UTF-8` or `COMPAT`. **Other values are not supported** and have unspecified behavior.

The following example is not a valid configuration guaranteed by Java SE:

```bash
java -Dfile.encoding=windows-1258 -jar app.jar
```

Do not rely on observed behavior on a specific JDK to treat this as a way to force the default charset to Windows-1258. One JDK release or vendor may handle it differently from another or change in the future.

If a file actually uses Windows-1258, specify the charset in the file-reading API:

```java
import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("legacy.txt");
Charset sourceCharset = Charset.forName("windows-1258");

String content = Files.readString(file, sourceCharset);
```

If you need to write to a specific legacy format, pass the target charset to the writing API as well. This keeps the rest of the application using UTF-8 by default without forcing the entire JVM onto an old code page.

## 5. When Must `file.encoding` Be Set?

`file.encoding` is a configuration read by the JDK during startup. Pass the property before the main class name or before the `-jar` option:

```bash
java -Dfile.encoding=UTF-8 -jar app.jar
```

Do not place the property after the main class name:

```bash
# Wrong position: this argument is passed to main(), not as a JVM option.
java -jar app.jar -Dfile.encoding=COMPAT
```

When running from the classpath, the same rule applies:

```bash
java -Dfile.encoding=COMPAT -cp app.jar com.example.Main
```

`-Dname=value` is a JVM option. It must appear in the JVM arguments section, before the main class or `-jar`.

### 5.1. Do Not Change the Default Charset at Runtime

Do not use the following code expecting to change the default charset:

```java
System.setProperty("file.encoding", "COMPAT");
```

Changing the property value after the JVM has initialized is not a supported mechanism to reconfigure the default charset. The charset may already have been determined and cached during startup or first use.

Likewise, do not use `System.setProperty("file.encoding", "windows-1258")` to force running APIs onto that charset. If an operation needs another encoding, pass `Charset` directly:

```java
Files.readString(path, Charset.forName("windows-1258"));
```

This controls the exact I/O site without changing the behavior of other components.

## 6. Relationship with `native.encoding`

`native.encoding` was introduced in JDK 17 to provide the encoding name of the host environment. It helps identify the charset that JDK 17 and earlier releases might have used as the default charset.

JEP 400 describes the relationship as follows:

- When `file.encoding` is set to `COMPAT` at startup, the runtime value of `file.encoding` becomes equal to the runtime value of `native.encoding`.
- When `file.encoding` is set to `UTF-8`, the runtime value of `file.encoding` can differ from `native.encoding`.

Do not treat `native.encoding` as a configuration option. It is information detected by the JDK from the environment. Setting `-Dnative.encoding=UTF-8` or calling `System.setProperty("native.encoding", "UTF-8")` does not change the operating system's native encoding.

You can inspect it with:

```bash
java -XshowSettings:properties -version
```

On Linux/macOS you can filter:

```bash
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'file.encoding|native.encoding'
```

On Windows PowerShell:

```powershell
java -XshowSettings:properties -version 2>&1 |
    Select-String 'file.encoding|native.encoding'
```

These commands display the runtime configuration of the specific Java process launched. When checking an application running inside a container or service, run the command with the same JDK and deployment environment.

## 7. Experimenting to Understand the Difference Between Both Modes

The following example creates a UTF-8 file using an explicit charset API, then reads the file with an API that depends on the default charset and an API that always uses UTF-8:

```java
import java.io.FileReader;
import java.io.StringWriter;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileEncodingModeDemo {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("message.txt");
        String original = "Tiếng Việt: cà phê";

        // Write the file explicitly as UTF-8.
        Files.writeString(file, original, StandardCharsets.UTF_8);

        // Files.readString without a charset still uses fixed UTF-8.
        String byFiles = Files.readString(file);

        // FileReader without a charset uses the default charset.
        String byDefault;
        try (var reader = new FileReader(file.toFile())) {
            var buffer = new StringWriter();
            reader.transferTo(buffer);
            byDefault = buffer.toString();
        }

        System.out.println("default = " + Charset.defaultCharset().name());
        System.out.println("Files matches = " + original.equals(byFiles));
        System.out.println("FileReader matches = "
                + original.equals(byDefault));
    }
}
```

Compile with UTF-8 source encoding:

```bash
javac -encoding UTF-8 FileEncodingModeDemo.java
```

Run with UTF-8:

```bash
java -Dfile.encoding=UTF-8 FileEncodingModeDemo
```

Run with compatibility mode:

```bash
java -Dfile.encoding=COMPAT FileEncodingModeDemo
```

If the machine's `native.encoding` is not UTF-8, the results may look like:

```text
# UTF-8 mode
default = UTF-8
Files matches = true
FileReader matches = true

# COMPAT mode on a machine with native encoding Windows-1258
default = windows-1258
Files matches = true
FileReader matches = false
```

The results show:

- `Files.readString(file)` without a charset still uses UTF-8 per its API contract.
- `FileReader(file)` without a charset uses the default charset, so its result changes with startup mode.
- When `COMPAT` picks a charset other than UTF-8, `FileReader` can misread a UTF-8 file.

If the machine's native encoding is UTF-8, both runs can produce identical output. Test in an environment with a non-UTF-8 native encoding or write tests controlling data and charsets to verify behavior.

## 8. When Should `COMPAT` Be Used?

`COMPAT` is a useful transition tool when an application has historically depended on the OS default charset. It helps development teams compare behavior before and after a JDK upgrade.

Appropriate uses during investigation:

- Reproducing default-charset behavior from JDK 17 and earlier.
- Identifying APIs without explicit charsets that are reading or writing data per the legacy environment.
- Comparing results between `UTF-8` and `COMPAT` in CI or staging environments.
- Finding files, logs, or external integrations that may be relying on an old code page.

Do not keep `COMPAT` by default as a permanent configuration across environments. If the application needs a Windows-1258 file, declare Windows-1258 for that specific file. If a protocol requires UTF-8, use explicit UTF-8.

This approach gives the application clear contracts independent of host machine encodings.

## 9. Other Limitations to Remember

### 9.1. Not Every API Uses `file.encoding`

JEP 400 standardizes the default charset for APIs that depend on the default charset. Some APIs already have fixed UTF-8 rules, such as `Files.readString(path)` and `Files.writeString(path, text)`; some APIs have their own charset, such as `Properties.load(InputStream)` which uses ISO-8859-1 per its contract.

The standard streams `System.in`, `System.out`, and `System.err` can also use their own charsets via `stdin.encoding`, `stdout.encoding`, `stderr.encoding`, and console configuration. Hence, changing `file.encoding` does not mean all text data in the application automatically becomes UTF-8.

### 9.2. `file.encoding` Does Not Convert Stored Data

Setting `-Dfile.encoding=UTF-8` does not convert an old Windows-1258 file into UTF-8. It only affects the default charset used by relevant APIs while running the JVM.

To convert a legacy file, you must:

1. Identify the true source charset.
2. Decode the bytes using the source charset.
3. Encode the content into UTF-8.
4. Verify the bytes and text after writing.

### 9.3. Do Not Use the Default Charset as a Network Contract

A network protocol must specify the payload's charset. Two applications might run on the same JDK with different startup flags. If one relies on the default charset and the other relies on explicit UTF-8, data can become inconsistent.

Use `StandardCharsets.UTF_8` at HTTP, message queue, or exchange-file boundaries when the contract requires UTF-8.

### 9.4. Source Encoding Is a Separate Setting

By default, `javac` reads `.java` files using the default charset if `-encoding` is not specified. To compile Vietnamese source code consistently, configure:

```bash
javac -encoding UTF-8 MyApplication.java
```

This is a compilation-time setting, distinct from the runtime `file.encoding` of the JVM.

## 10. Verification Workflow When Upgrading to JDK 18+

1. Record `native.encoding` in the legacy environment or target runtime environment.
2. Run the application on JDK 18+ with `-Dfile.encoding=UTF-8`.
3. Re-run with `-Dfile.encoding=COMPAT` to compare legacy behavior.
4. Search for default-charset-dependent calls like `new String(bytes)`, `getBytes()`, `FileReader(file)`, and `InputStreamReader(stream)`.
5. Confirm the actual charset of files, HTTP payloads, and integrated systems.
6. Replace I/O sites with overloads accepting `Charset` per the data contract.
7. Run tests with Vietnamese text, emojis, invalid bytes, and legacy files.
8. Include source code and exchange-data encoding settings in build/deploy pipelines.

### Common Misconceptions

| Misconception | Reality |
| --- | --- |
| You can set `-Dfile.encoding=windows-1258` to force the default charset | This value is not supported per the JDK 18+ specification. |
| `COMPAT` always means Windows-1252 or Windows-1258 | It depends on the actual environment encoding. |
| `COMPAT` changes the charset of the entire OS | It only selects the JVM's default charset using the compatibility mechanism. |
| Calling `System.setProperty` after startup changes the charset | Not a supported mechanism for configuring the default charset. |
| `file.encoding=UTF-8` converts old files to UTF-8 | No data conversion occurs on disk. |
| `native.encoding` can be set to control `COMPAT` | It is environment information detected by the JDK. |
| All console streams follow `file.encoding` | Standard streams have their own charsets. |

## 11. Self-Check Exercises

**Exercise 1.** Which values of `file.encoding` are supported by JDK 18+ when set on the command line?

*Answer:* `UTF-8` and `COMPAT`. Other values are not supported per the specification.

**Exercise 2.** On a machine with `native.encoding=windows-1258`, if you run `-Dfile.encoding=UTF-8`, must the two runtime properties match?

*Answer:* No. `file.encoding` is UTF-8, while `native.encoding` can remain Windows-1258.

**Exercise 3.** If you run `-Dfile.encoding=COMPAT`, what is the runtime value of `file.encoding`?

*Answer:* It is replaced with the runtime value of `native.encoding`; the default charset is determined the way JDK 17 and earlier used.

**Exercise 4.** Can you call `System.setProperty("file.encoding", "COMPAT")` inside `main()` to switch the application to compatibility mode?

*Answer:* No. The JVM option must be placed before the main class or `-jar`; changing the property after startup does not reconfigure the default charset.

**Exercise 5.** A UTF-8 file is read with `FileReader(file)` on JDK 18+ running with `COMPAT` and native encoding Windows-1258. Why can it fail?

*Answer:* The `FileReader(file)` constructor uses the default charset. In `COMPAT` mode, the default charset is determined by the legacy environment, which may be Windows-1258, while the file is actually UTF-8.

## 12. Key Takeaways

`-Dfile.encoding=UTF-8` selects UTF-8 as the JVM's default charset at startup. `-Dfile.encoding=COMPAT` selects the default charset the way JDK 17 and earlier did. These are the two supported values since JDK 18; other values are unspecified.

`COMPAT` is useful for investigating and assisting migration of legacy applications. It is not a substitute for an explicit data contract. When you know which charset a file or protocol requires, pass that charset directly to the API. This keeps Vietnamese data accurate and applications stable on modern JDKs.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 27 — Migration Guide: Be Aware of the Default Charset](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).
- [Oracle Java SE 27 — System: Standard System Properties](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html).
- [Oracle Java SE 27 — Supported Encodings and Default Charset](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html).
- [Oracle Java SE 27 — Charset.defaultCharset()](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html).
