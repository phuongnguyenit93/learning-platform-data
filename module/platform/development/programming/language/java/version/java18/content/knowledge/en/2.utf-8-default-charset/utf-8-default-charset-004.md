# `Charset.defaultCharset()` and the APIs That Actually Use the Default Charset

## 1. Why Do You Need to Know Which APIs Use the Default Charset?

Since Java 18, **UTF-8 is the default charset** of Java SE under **JEP 400**. When calling `Charset.defaultCharset()` in a normal configuration on JDK 18 and later, a program receives `UTF-8`. This change makes the behavior of many text I/O APIs more consistent across Windows, Linux, macOS, and deployment environments.

However, not every API that processes text uses the default charset. Some APIs use the default charset when you omit the parameter, some have always specified UTF-8 unconditionally, some require the caller to pass a charset, and some operate solely on characters and therefore do not decide how bytes are converted.

Without distinguishing these groups, it is easy to make two mistakes:

- Assuming every text reading/writing API switched to UTF-8 because of JEP 400.
- Assuming every API without a charset parameter calls `Charset.defaultCharset()`.

This lesson belongs to the **UTF-8 by Default** chapter of `JAVA_VERSION_JAVA18`. Its goal is to accurately identify API contracts on modern JDKs, understand the standard stream exceptions, and know how to inspect where source code depends on the default charset.

## 2. What Does `Charset.defaultCharset()` Return?

`java.nio.charset.Charset` represents a charset used for encoding and decoding text. The static method `Charset.defaultCharset()` returns the default charset of the current JVM.

```java
import java.nio.charset.Charset;

Charset charset = Charset.defaultCharset();
System.out.println(charset.name());
```

In a standard configuration on JDK 18 and later, the output is:

```text
UTF-8
```

Prior to JDK 18, the default charset was typically determined by the operating system, locale, and environment at JVM startup. For instance, a Windows machine might use `windows-1252` or `windows-31j`, while another machine used UTF-8. As a result, the same byte–text conversion call could produce different outputs on different machines.

JEP 400 standardizes the default to UTF-8 starting in JDK 18. Therefore, APIs that **actually depend on** `Charset.defaultCharset()` will use UTF-8 by default during normal runs on JDK 18+.

### 2.1. Inspecting the Default Charset and Startup Configuration

```java
import java.nio.charset.Charset;

System.out.println("defaultCharset = "
        + Charset.defaultCharset().name());
System.out.println("file.encoding = "
        + System.getProperty("file.encoding"));
System.out.println("native.encoding = "
        + System.getProperty("native.encoding"));
```

- `defaultCharset` is the direct result of the `Charset.defaultCharset()` API.
- `file.encoding` relates to the JDK's default charset configuration.
- `native.encoding` indicates the host environment's encoding. This value may differ from UTF-8 and is useful when investigating compatibility with legacy environments.

On JDK 18+, the startup option is specified to select one of two modes:

```bash
java -Dfile.encoding=UTF-8 MyApplication
java -Dfile.encoding=COMPAT MyApplication
```

| Startup value | Result |
| --- | --- |
| `UTF-8` | Uses UTF-8 as the default charset. This is also the standard default from JDK 18 onward. |
| `COMPAT` | Uses the default charset in a way compatible with JDK 17 and earlier, based on the host environment encoding. |

Other values of `file.encoding` are unsupported. When using `COMPAT`, the runtime value of `file.encoding` may be replaced by the value of `native.encoding`; do not assume reading the property back will always return the literal string `COMPAT`.

This setting must be passed at JVM startup. Calling `System.setProperty("file.encoding", "...")` after the program starts is not a supported way to change the default charset used by APIs.

**Role of `COMPAT`:** primarily serves for testing and migrating legacy applications. File formats, protocols, or exchanged data should still specify their charset explicitly at I/O points.

## 3. APIs That Actually Use the Default Charset

When an overload omits a charset parameter, certain Java SE APIs choose `Charset.defaultCharset()`. On a standard JDK 18+, they consequently use UTF-8. Key groups listed by Oracle include `java.io` and `java.util`.

### 3.1. `String` Byte Conversions Without Specifying a Charset

The following two calls depend on the default charset:

- `new String(byte[])`: decodes bytes into a `String` using the default charset.
- `String.getBytes()`: encodes a `String` into a `byte[]` using the default charset.

```java
import java.nio.charset.Charset;
import java.util.Arrays;

String text = "Tiếng Việt: cà phê";
byte[] implicitBytes = text.getBytes();
byte[] utf8Bytes = text.getBytes(Charset.forName("UTF-8"));

System.out.println(Charset.defaultCharset());
System.out.println(Arrays.equals(implicitBytes, utf8Bytes));
```

In the default JDK 18+ configuration, the comparison result is `true`. If run with `-Dfile.encoding=COMPAT` in an environment whose default charset is not UTF-8, the result may be `false`.

When the data contract requires UTF-8, use the explicit overloads:

```java
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
```

This makes the code express the data rule clearly without depending on JVM configuration.

### 3.2. `java.io`: Byte–Character Readers and Writers

Constructors without a charset argument in the following group use the default charset:

| API | Conversion direction | Example without charset |
| --- | --- | --- |
| `InputStreamReader` | Bytes → characters | `new InputStreamReader(inputStream)` |
| `FileReader` | File bytes → characters | `new FileReader(file)` |
| `OutputStreamWriter` | Characters → bytes | `new OutputStreamWriter(outputStream)` |
| `FileWriter` | Characters → file bytes | `new FileWriter(file)` |

One contract detail for `OutputStreamWriter`: if `outputStream` is actually a `PrintStream`, the charset-less constructor uses that `PrintStream`'s charset. For a regular `OutputStream`, it uses the default charset. Thus you must check the runtime type of the object passed in, not just the variable signature at the call site.

Example:

```java
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;

try (FileWriter writer = new FileWriter("note.txt")) {
    writer.write("Chào bạn");
}

try (FileReader reader = new FileReader("note.txt")) {
    char[] buffer = new char[128];
    int count = reader.read(buffer);
    System.out.println(new String(buffer, 0, count));
}
```

In a standard JDK 18+ configuration, the file is written and read in UTF-8. However, these two constructors still mean **use the default charset**. If the application is launched with `-Dfile.encoding=COMPAT`, they may use the legacy environment charset.

Modern overloads allow passing `Charset` directly:

```java
import java.io.FileReader;
import java.io.FileWriter;
import java.nio.charset.StandardCharsets;

try (FileWriter writer =
             new FileWriter("note.txt", StandardCharsets.UTF_8)) {
    writer.write("Chào bạn");
}

try (FileReader reader =
             new FileReader("note.txt", StandardCharsets.UTF_8)) {
    // Read using explicitly specified UTF-8.
}
```

`FileReader` and `FileWriter` provide constructors accepting `Charset` on modern JDKs. When the file format specifies UTF-8, choose those overloads or use the `Files` APIs covered later.

### 3.3. `PrintStream`, `Formatter`, and `Scanner`

These utility APIs also have overloads that depend on the default charset:

| API | Constructor depending on default charset | Notes |
| --- | --- | --- |
| `PrintStream` | `new PrintStream(outputStream)`, `new PrintStream(file)` | Encodes using the default charset; if `outputStream` is itself a `PrintStream`, that stream's charset is inherited. |
| `Formatter` | `new Formatter(outputStream)`, `new Formatter(file)`, `new Formatter(fileName)` | Uses the default charset when the destination is a byte stream or file and no charset is passed. |
| `Scanner` | `new Scanner(inputStream)`, `new Scanner(file)`, `new Scanner(path)` | Decodes bytes from the input source using the default charset. |

Example with `Scanner`:

```java
import java.nio.file.Path;
import java.util.Scanner;

try (Scanner scanner = new Scanner(Path.of("input.txt"))) {
    while (scanner.hasNextLine()) {
        System.out.println(scanner.nextLine());
    }
}
```

If the input file has a UTF-8 contract, pass the charset explicitly:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Scanner;

try (Scanner scanner =
             new Scanner(Path.of("input.txt"), StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        System.out.println(scanner.nextLine());
    }
}
```

`Scanner` and `Formatter` also have overloads accepting `Charset`. Once the source is already a `Reader` or the destination is already a `Writer`, the charset is determined by that reader/writer; these character-level APIs themselves do not decode or encode a second time.

With `Formatter(PrintStream)`, characters are written through the given `PrintStream` and therefore use that stream's charset. Do not infer that every `Formatter` constructor uses the same charset.

### 3.4. How to Pass an Explicit Charset to Each API

| API | Example specifying UTF-8 |
| --- | --- |
| `String` | `text.getBytes(StandardCharsets.UTF_8)` |
| `String` | `new String(bytes, StandardCharsets.UTF_8)` |
| `InputStreamReader` | `new InputStreamReader(in, StandardCharsets.UTF_8)` |
| `OutputStreamWriter` | `new OutputStreamWriter(out, StandardCharsets.UTF_8)` |
| `FileReader` | `new FileReader(file, StandardCharsets.UTF_8)` |
| `FileWriter` | `new FileWriter(file, StandardCharsets.UTF_8)` |
| `PrintStream` | `new PrintStream(out, true, StandardCharsets.UTF_8)` |
| `Scanner` | `new Scanner(path, StandardCharsets.UTF_8)` |
| `Formatter` | `new Formatter(file, StandardCharsets.UTF_8, Locale.ROOT)` |

Overloads accepting `Charset` let readers immediately see the data encoding and prevent startup options from altering behavior.

## 4. Text APIs That Do Not Use the Default Charset

Omitting a charset parameter does not always mean the API uses `Charset.defaultCharset()`. Several APIs have fixed UTF-8 in their contracts, even before JEP 400 appeared.

### 4.1. UTF-8-Default Text Methods of `Files`

The following methods use UTF-8 when no charset is passed:

- `Files.newBufferedReader(path)`
- `Files.newBufferedWriter(path, options...)`
- `Files.readAllLines(path)`
- `Files.readString(path)`
- `Files.writeString(path, text, options...)`

Example:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("vietnamese.txt");
Files.writeString(file, "Xin chào Việt Nam");

String text = Files.readString(file);
System.out.println(text);
```

`Files.writeString(path, text)` and `Files.readString(path)` still use UTF-8 when run with `-Dfile.encoding=COMPAT`. The contracts of these overloads mandate UTF-8 and do not consult the JVM's default charset.

You can pass `StandardCharsets.UTF_8` explicitly to clarify intent:

```java
Files.writeString(file, "Xin chào Việt Nam",
        StandardCharsets.UTF_8);

String text = Files.readString(file, StandardCharsets.UTF_8);
```

These methods were added in Java 11; their UTF-8 default predates JEP 400. JEP 400 extends consistency to other APIs that rely on the default charset.

### 4.2. `Properties.load(InputStream)` Has a Fixed Encoding

Another important exception: `Properties.load(InputStream)` reads bytes as **ISO-8859-1** by API contract. This method does not use the default charset and does not switch to UTF-8 under JEP 400.

If a properties file is saved in UTF-8, use a `Reader` to decode it intentionally:

```java
import java.io.InputStream;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Path path = Path.of("app.properties");
Properties properties = new Properties();

try (Reader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

`Properties.load(Reader)` receives already-decoded characters, so the charset is decided by the `Reader`. This differs from `Properties.load(InputStream)`, which has its own fixed encoding rule.

### 4.3. Character-Only APIs Do Not Choose a Charset

`Reader`, `Writer`, `StringBuilder`, `StringBuffer`, and many string-processing APIs operate on existing character data. They have no bytes to decode or encode on their own unless connected to a byte stream.

Examples:

- `StringBuilder.append(text)` appends text content.
- `BufferedReader(Reader)` reads from a source already converted to characters.
- `BufferedWriter(Writer)` writes to a target that already decides byte conversion.
- `Scanner(Readable)` reads from a `Readable` source already supplying characters.

To find out the charset, trace back to the reader/writer or stream at the byte boundary rather than looking for a default setting in every text-handling class.

## 5. Standard Streams Do Not Use the Default Charset

This is a very easy exception to overlook.

The standard streams:

- `System.in`: standard input, type `InputStream`.
- `System.out`: standard output, type `PrintStream`.
- `System.err`: standard error, type `PrintStream`.

Their charsets are determined separately via system properties:

| Stream | Property |
| --- | --- |
| `System.in` | `stdin.encoding` |
| `System.out` | `stdout.encoding` |
| `System.err` | `stderr.encoding` |

`System.in` itself is an `InputStream` containing bytes, not a reader with a charset. `stdin.encoding` indicates the charset to use when decoding bytes from standard input. Similarly, `stdout.encoding` and `stderr.encoding` are the charsets of the two standard print streams configured by the JVM.

These values depend on the platform and console environment; they may differ from `file.encoding`, `native.encoding`, and `Charset.defaultCharset()`.

### 5.1. Checking the Actual Charset of Console Output

Since Java 18, `PrintStream.charset()` returns the charset used by a `PrintStream` instance. You can inspect `System.out` and `System.err`:

```java
System.out.println("Default charset: "
        + java.nio.charset.Charset.defaultCharset().name());

System.out.println("System.out charset: "
        + System.out.charset().name());

System.err.println("System.err charset: "
        + System.err.charset().name());
```

`System.out` and `System.err` are print streams specially initialized by the JVM. Do not treat `Charset.defaultCharset()` returning UTF-8 as proof that the terminal definitely receives UTF-8.

### 5.2. Reading `System.in` Using the Input Source's Charset

`System.in` is a byte stream. If you use `new InputStreamReader(System.in)` or `new Scanner(System.in)` without passing a charset, the wrapper uses the default charset.

When reading terminal input, Java documentation recommends using the charset indicated by `stdin.encoding`:

```java
import java.nio.charset.Charset;
import java.util.Scanner;

String inputCharset = System.getProperty("stdin.encoding");
if (inputCharset == null) {
    throw new IllegalStateException(
            "Environment does not provide stdin.encoding");
}

Scanner scanner = new Scanner(
        System.in, Charset.forName(inputCharset));

// Read interactive input using stdin's encoding.
String line = scanner.nextLine();
```

In real applications, use this property only for standard input in environments that provide it. For files, sockets, or other protocols, the charset must come from the data source's contract.

If an application uses `System.console()` for interaction, `Console`'s read/write operations also use the respective console input and output encodings. Do not equate them with the JVM's default charset.

### 5.3. `Scanner(System.in)` and `Formatter(System.out)` Have Different Semantics

`Scanner(System.in)` accepts an `InputStream`, so the constructor without a charset uses the default charset to decode bytes. If terminal input uses a different charset, select `stdin.encoding` as shown above.

`Formatter(System.out)` accepts a `PrintStream`, so it writes characters through `System.out`'s charset. It does not create an independent converter using the default charset.

The difference lies in the **constructor parameter type**: one takes an input byte stream, while the other takes a print stream that already knows how to encode.

## 6. Compiler Tooling Also Has Its Own Input Charset

Beyond runtime APIs, the encoding of `.java` source files must also be determined during compilation. By default, `javac` reads source files using the JDK environment's default charset if no `-encoding` option is supplied.

For source code saved in UTF-8, declare it explicitly:

```bash
javac -encoding UTF-8 MyApplication.java
```

This is especially important when source code contains Vietnamese text in comments, string literals, or text blocks. The runtime default charset and the charset used by a compilation command are two separate steps in the build process; the build configuration should explicitly state the source file encoding.

## 7. Combined Example: Which APIs Are Affected by `COMPAT`?

The following program compares an API that depends on the default charset with an API that has fixed UTF-8:

```java
import java.io.FileReader;
import java.io.IOException;
import java.io.Reader;
import java.io.StringWriter;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class DefaultCharsetApiDemo {
    public static void main(String[] args) throws IOException {
        Path file = Path.of("sample.txt");
        String original = "Tiếng Việt: cà phê";

        // Files.writeString without a charset still writes UTF-8.
        Files.writeString(file, original);

        // Files.readString without a charset still reads UTF-8.
        String fromFiles = Files.readString(file);

        // FileReader without a charset uses the default charset.
        String fromFileReader;
        try (Reader reader = new FileReader(file.toFile())) {
            StringWriter buffer = new StringWriter();
            reader.transferTo(buffer);
            fromFileReader = buffer.toString();
        }

        System.out.println("Default: " + Charset.defaultCharset());
        System.out.println("Files matches: "
                + original.equals(fromFiles));
        System.out.println("FileReader matches: "
                + original.equals(fromFileReader));

        // Explicit encoding specification for FileReader.
        try (Reader reader =
                     new FileReader(file.toFile(), StandardCharsets.UTF_8)) {
            StringWriter buffer = new StringWriter();
            reader.transferTo(buffer);
            System.out.println("Explicit FileReader matches: "
                    + original.equals(buffer.toString()));
        }
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 DefaultCharsetApiDemo.java
java DefaultCharsetApiDemo
java -Dfile.encoding=COMPAT DefaultCharsetApiDemo
```

In the default JDK 18+ run, the expected output is:

```text
Default: UTF-8
Files matches: true
FileReader matches: true
Explicit FileReader matches: true
```

In the `COMPAT` run:

- `Files matches` remains `true` because `Files.writeString` and `Files.readString` use fixed UTF-8.
- `Explicit FileReader matches` remains `true` because the charset was specified.
- `FileReader matches` depends on the environment's default charset. If `COMPAT` selects a charset other than UTF-8, the result can be wrong.

If the machine's native encoding is already UTF-8, running `COMPAT` still produces UTF-8; therefore, matching output on one machine does not prove the code is free of default-charset dependencies. Test in an environment whose native encoding differs from UTF-8 or audit the API calls in source code.

## 8. How to Audit a Codebase During a JDK Upgrade

When migrating an application from JDK 17 or earlier to JDK 18+, search for text–byte conversion sites that do not specify a charset.

| Keyword to search | Why review it |
| --- | --- |
| `getBytes()` | Encodes with the default charset |
| `new String(byte[])` | Decodes with the default charset |
| `new FileReader(...)` | Charset-less constructors use the default charset |
| `new FileWriter(...)` | Charset-less constructors use the default charset |
| `new InputStreamReader(...)` | Overload taking only a byte stream uses the default charset |
| `new OutputStreamWriter(...)` | Overload taking only a byte stream uses the default charset |
| `new Scanner(InputStream/File/Path)` | These overloads use the default charset |
| `new Formatter(OutputStream/File)` | These overloads use the default charset |
| `new PrintStream(OutputStream/File)` | These overloads use the default charset, unless inheriting a print stream's charset |

When you find a call, answer three questions:

1. **What charset does the data source or destination specify?** For example, a legacy file might be Windows-1258, whereas an HTTP protocol or a new file specifies UTF-8.
2. **Which overload is the API calling?** Check the exact constructor/method signature. An overload without a charset can differ completely from another overload on the same class.
3. **If the default charset changes, will data be read or written incorrectly?** Test with both UTF-8 and `COMPAT` to spot differences.

Do not mechanically replace every call with UTF-8. If the source data is in another encoding, specify the source's exact encoding. If the protocol specifies UTF-8, pass `StandardCharsets.UTF_8` explicitly.

### Short Verification Checklist

1. Record `Charset.defaultCharset()`, `file.encoding`, and `native.encoding` in the current environment.
2. Locate APIs that use the default charset in source code and in-house libraries.
3. Inspect legacy data files and the contracts of sending/receiving systems.
4. Run tests with `-Dfile.encoding=UTF-8` and `-Dfile.encoding=COMPAT` on JDK 18+.
5. Verify actual file/payload bytes and decoded content using the right charset.
6. Migrate boundaries with clear contracts to overloads accepting `Charset`.

## 9. Quick Reference Table: API Classification

| Category | Examples | Actual charset when no charset is passed |
| --- | --- | --- |
| Default-charset dependent | `String.getBytes()`, `new String(bytes)` | `Charset.defaultCharset()` |
| Default-charset dependent | `FileReader`, `FileWriter`, `InputStreamReader`, `OutputStreamWriter` | `Charset.defaultCharset()` |
| Default-charset dependent | `Scanner(InputStream/File/Path)`, `Formatter(OutputStream/File)`, `PrintStream(OutputStream/File)` | `Charset.defaultCharset()` |
| Fixed UTF-8 | `Files.readString(path)`, `Files.writeString(path, text)`, `Files.newBufferedReader(path)`, `Files.newBufferedWriter(path)` | UTF-8 by API contract |
| Other fixed charset | `Properties.load(InputStream)` | ISO-8859-1 by API contract |
| Accepts decoded characters | `BufferedReader(Reader)`, `Formatter(Writer)`, `Scanner(Readable)` | Uses content from the Reader/Writer/Readable source |
| Console streams | `System.in`, `System.out`, `System.err` | `stdin.encoding`, `stdout.encoding`, `stderr.encoding` respectively |

## 10. Self-Check Exercises

**Exercise 1.** On a default JDK 18+, `Charset.defaultCharset()` returns UTF-8. If you run `java -Dfile.encoding=COMPAT MyApp` on a machine with native encoding `windows-1258`, which charset will `FileReader(file)` use?

*Answer:* `FileReader(file)` uses the default charset. In `COMPAT` mode, the default charset is determined per the legacy environment, which under this assumption is `windows-1258`.

**Exercise 2.** Do `Files.readString(path)` and `new FileReader(path.toFile())` always use the same charset?

*Answer:* No. `Files.readString(path)` uses UTF-8 by API contract. `FileReader` without a specified charset uses the JVM's default charset, which may differ from UTF-8 when running with `COMPAT`.

**Exercise 3.** Must `System.out.charset()` and `Charset.defaultCharset()` necessarily return the same charset?

*Answer:* No. `System.out` is a standard stream whose charset is configured separately via `stdout.encoding`. `Charset.defaultCharset()` returns the JVM's default charset.

**Exercise 4.** Does `Properties.load(InputStream)` switch to UTF-8 when running on JDK 18+?

*Answer:* No. The `InputStream` overload is contracted to read ISO-8859-1. To read a UTF-8 properties file, open a UTF-8 `Reader` and pass it to `Properties.load(Reader)`.

**Exercise 5.** A program uses `new String(bytes)` to read data received from a partner. Should this be kept merely because JDK 18+ defaults to UTF-8?

*Answer:* Only if the data source's contract specifies UTF-8 and the development team accepts depending on the default charset. A clearer approach is `new String(bytes, StandardCharsets.UTF_8)` to state the contract explicitly and avoid any impact from `COMPAT`.

## 11. Key Takeaways

`Charset.defaultCharset()` returns the JVM's default charset; starting in Java 18, UTF-8 is the standard default under JEP 400. APIs such as `String.getBytes()`, `new String(byte[])`, `FileReader`, `FileWriter`, `InputStreamReader`, `OutputStreamWriter`, `Scanner`, `Formatter`, and `PrintStream` have overloads that genuinely use the default charset.

`Files` APIs without a charset argument already specify fixed UTF-8; `Properties.load(InputStream)` follows an ISO-8859-1 rule; standard streams have their own encodings. Therefore, read the contract of **each specific overload** rather than inferring behavior from the class name or the mere fact that an API handles text.

For modern applications, specify the charset at data boundaries. Use explicit UTF-8 when the format requires UTF-8, use the legacy data's actual charset when importing it, and rely on the default charset only when environment-dependent behavior is truly intended.

### Official References

- [OpenJDK — JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
- [Oracle Java SE 27 — Supported Encodings, Default Charset, and standard streams](https://docs.oracle.com/en/java/javase/27/intl/supported-encodings.html).
- [Oracle Java SE 27 — Charset.defaultCharset()](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html).
- [Oracle Java SE 27 — String](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html).
- [Oracle Java SE 26 — FileReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/FileReader.html).
- [Oracle Java SE 26 — FileWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/FileWriter.html).
- [Oracle Java SE 26 — InputStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStreamReader.html).
- [Oracle Java SE 26 — OutputStreamWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/OutputStreamWriter.html).
- [Oracle Java SE 26 — PrintStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/PrintStream.html).
- [Oracle Java SE 26 — Scanner](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Scanner.html).
- [Oracle Java SE 26 — Formatter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Formatter.html).
- [Oracle Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html).
- [Oracle Java SE 26 — Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Properties.html).
- [Oracle Java SE 27 — Migration Guide: Be Aware of the Default Charset](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html).
