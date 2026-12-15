# Compiling Vietnamese Source Code with javac -encoding UTF-8 and Distinguishing Source Encoding from Data Encoding

> **Chapter:** Text APIs  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Configure the compiler to read Vietnamese Java source code in UTF-8; understand the scope of `javac -encoding`; distinguish source file encoding from data file, stdin, stdout, and protocol encoding; apply explicit configuration on modern JDKs.

## 1. Why Distinguish Source Encoding from Data Encoding?

A Java project can contain Vietnamese text in many places:

- Comments and Javadoc in `.java` files.
- String literals in source code, such as `"Xin chào"`.
- Configuration files, CSV, JSON, XML, or text read at runtime.
- Data received from HTTP, databases, message brokers, or stdin.
- Content written to files, sockets, stdout, or stderr.

These pieces of data do not pass through the same processing step. The compiler must decode source file bytes into characters to parse syntax. When the program runs, I/O APIs decode or encode data bytes according to their own charsets.

| Location | Conversion Step | How to Specify |
|---|---|---|
| `.java` source file | Bytes on disk → characters read by compiler | `javac -encoding UTF-8` |
| String literal in source | Source characters → String value in class | Compiler processes per language rules |
| Text file at runtime | File bytes ↔ String | `Files.readString(path, UTF_8)`, `Files.writeString(path, text, UTF_8)` |
| Input stream | Bytes → characters | `InputStreamReader(stream, UTF_8)` |
| Output stream | Characters → bytes | `OutputStreamWriter(stream, UTF_8)` |
| HTTP or other protocols | Bytes ↔ text per protocol metadata | Adhere to the charset specified by the protocol |

`javac -encoding UTF-8` only addresses how the compiler reads source files. It does not configure how the application reads CSV, writes logs, processes HTTP bodies, or displays Vietnamese in a terminal.

Since JDK 18, JEP 400 sets UTF-8 as Java's default charset in default configurations. This change reduces differences across operating systems, but it does not automatically give every data boundary the same encoding. For source files and data with defined formats, explicit configuration remains the easiest approach to control and reproduce.

## 2. How Does the Compiler Read a Java File?

A Java file on disk is a sequence of bytes. Before parsing syntax, the compiler must convert those bytes into characters.

For example, `src/VietnameseGreeting.java` saved in UTF-8:

~~~java
public class VietnameseGreeting {
    public static void main(String[] args) {
        // Lời chào bằng tiếng Việt
        String message = "Xin chào, Java!";
        System.out.println(message);
    }
}
~~~

ASCII characters such as English letters have the same bytes across many ASCII-compatible charsets. Accented Vietnamese characters often require multiple bytes in UTF-8. If the compiler uses a different charset than the file's actual charset, Vietnamese parts may be misread or cause compilation errors.

Depending on the chosen charset, errors can manifest in two ways:

- Bytes invalid for the charset: the compiler reports read/decode errors or unmappable characters.
- Bytes valid but interpreted under another charset: the compiler may still compile, but String literals/comments turn into mojibake.

Therefore, compiling successfully does not prove the source was read with the right encoding.

## 3. Using javac -encoding UTF-8

### 3.1. Syntax

The `-encoding` option specifies the charset used to read source files:

~~~shell
javac -encoding UTF-8 -d out src/VietnameseGreeting.java
~~~

Where:

- `-encoding UTF-8` instructs the compiler to decode source files as UTF-8.
- `-d out` specifies the directory for generated class files.
- The trailing path is the source file to compile.

Run the program:

~~~shell
java -cp out VietnameseGreeting
~~~

Output:

~~~text
Xin chào, Java!
~~~

This example assumes the file is actually saved as UTF-8 and the terminal can display Vietnamese. If the source was saved in another charset, convert the file to UTF-8 or select the matching encoding; do not merely tweak compiler flags to hide inconsistencies in the repository.

### 3.2. Compiling Multiple Source Files

Multiple source files can be passed in a single command:

~~~shell
javac -encoding UTF-8 -d out src/Customer.java src/CustomerService.java src/Main.java
~~~

One encoding option applies to all source files the compiler reads in that compilation invocation. Therefore, a project should standardize source files on a single encoding. If a repository contains source files mixing UTF-8 and another encoding, normalize the files before building rather than expecting a single `javac` invocation to auto-detect each file.

### 3.3. Combining with --release

`-encoding` and `--release` solve two independent concerns:

~~~shell
javac -encoding UTF-8 --release 25 -d out src/VietnameseGreeting.java
~~~

- `-encoding UTF-8` determines how source file bytes are read.
- `--release 25` determines the source language version, class file target, and platform APIs permitted by the compiler under Java 25.

`--release` does not replace `-encoding`. Conversely, `-encoding` does not decide the Java version or APIs the source is allowed to call.

The example using release 25 is only appropriate when the JDK compiler supports that release. Choose the release baseline per your project's support policy and installed JDK toolchain; do not keep an older target merely because the lesson was originally written for Java 18.

### 3.4. What If -encoding Is Omitted?

If `-encoding` is not passed, `javac` uses the default charset of the environment/toolchain per compiler documentation. JEP 400 made UTF-8 the default charset on JDK 18+ under default configurations, so modern JDKs usually behave more consistently.

However, projects should still specify `-encoding UTF-8` explicitly because:

- Readers know which encoding source files are expected to be saved in.
- Builds do not depend on implicit assumptions about the environment.
- IDEs, local builds, and CI synchronize configuration more easily.
- Even when compiler options or compatibility settings vary, source encoding remains pinned in the build command.

Do not use `-Dfile.encoding=UTF-8` as a substitute for `javac -encoding UTF-8`. A runtime property does not clearly express the source file encoding contract; the compiler option is where source reading is directly specified.

## 4. Example When Source Is UTF-8 but Compiler Reads with Wrong Charset

Suppose a source file contains the literal `"café"` and is saved in UTF-8. If the compiler reads bytes using another charset, the bytes of accented characters can turn into wrong characters.

With a single-byte charset like Windows-1252, the UTF-8 bytes of `é`, `C3 A9`, can be interpreted as two characters `Ã©`. The compiler may still accept those characters inside a String literal. At runtime, the program prints the wrong string even though the source code has no syntax errors.

Another situation is using US-ASCII to read UTF-8 source containing non-ASCII characters. The compiler may report errors because source bytes cannot be decoded under the specified charset.

The right fix:

1. Identify the actual encoding of the source file.
2. Convert the source file to UTF-8 if that is the repository standard.
3. Compile with `javac -encoding UTF-8`.
4. Inspect the String literal output after running.
5. Check the terminal separately if output still displays incorrectly.

Do not replace Vietnamese text with escape sequences just to get a build past encoding errors. Fix the source file's actual encoding properly.

## 5. Source Encoding Is Not Stored as Metadata for the JVM to Re-Read

The compiler reads source bytes into characters, then parses and generates class files. The runtime loads class files; it does not reopen `.java` files to decode String literals.

String literals are stored in the class file as constant pool entries per the class file format, where `CONSTANT_Utf8` entries use Modified UTF-8. This is an internal class file format, not a directive for the runtime to guess the source file's encoding.

This means:

- Source files can be saved in UTF-8.
- The compiler reads them properly and emits class files.
- The JVM runs class files without needing to know whether the original source was saved in UTF-8 or another encoding.
- If the compiler misread the source, the class file already holds the corrupted String value; changing the charset at runtime cannot fix already-compiled literals.

`-encoding` is a compile-time option. It is not embedded into the class file as a setting for runtime I/O APIs to automatically use the same charset.

## 6. Unicode in Java Source and Unicode Escapes

Java source is processed under a Unicode character model. Writing Vietnamese characters directly in a UTF-8 file is usually readable and easy to maintain:

~~~java
String greeting = "Xin chào";
~~~

Java also has Unicode escapes:

~~~java
String greeting = "Xin ch\u00E0o";
~~~

In the example above, `\u00E0` represents code point U+00E0 (the letter `à`). Unicode escapes are processed early during source translation, before the compiler parses normal tokens.

Unicode escapes are useful when representing specific characters in source, but should not be used to work around misconfigured encoding:

- They make source harder to read if overused.
- They do not solve runtime data file encoding.
- They do not make a source file containing literal Vietnamese safe if other parts are still misread.
- Certain escapes can produce characters that affect source structure because translation happens early.

For repositories written with Vietnamese, the clear choice is saving source in UTF-8 and compiling with `-encoding UTF-8`.

## 7. Distinguishing Source Encoding from Runtime Data File Encoding

### 7.1. Source Code Using UTF-8 Does Not Mean All File I/O Uses Explicit UTF-8

For instance, a source file is read by the compiler in UTF-8:

~~~shell
javac -encoding UTF-8 -d out src/ReadMessage.java
~~~

Yet the following code uses an API without an explicit parameter when reading bytes into a String:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

String text = Files.readString(Path.of("message.txt"));
~~~

`Files.readString(Path)` uses UTF-8 per API contract. However, not all I/O APIs share the same rule; some APIs use the default charset or require the caller to pass a charset.

Write the encoding explicitly when a file format specifies a charset:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String text = Files.readString(
        Path.of("message.txt"),
        StandardCharsets.UTF_8);
~~~

This style expresses the data contract right at the file-reading site.

### 7.2. Reading and Writing Text with Explicit Charset

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class Utf8FileIO {
    public static void main(String[] args) throws Exception {
        Path path = Path.of("message.txt");

        Files.writeString(path, "Xin chào", StandardCharsets.UTF_8);
        String text = Files.readString(path, StandardCharsets.UTF_8);

        System.out.println(text);
    }
}
~~~

File bytes are written in UTF-8 and read back in UTF-8. This is a round-trip with a defined encoding, independent of the source file's encoding.

### 7.3. InputStreamReader and OutputStreamWriter

With stream APIs, specify the charset when converting a byte stream to a character stream or vice versa:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;

BufferedReader reader = new BufferedReader(
        new InputStreamReader(inputStream, StandardCharsets.UTF_8));

BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(outputStream, StandardCharsets.UTF_8));
~~~

`InputStreamReader` bridges bytes to characters; `OutputStreamWriter` bridges characters to bytes. The charset in both directions must follow the protocol or data format, independent of the charset used to compile source.

## 8. JEP 400 Changed the Default Charset, Not the Need to Specify Encoding

JEP 400 sets UTF-8 as the default charset on JDK 18+ under default configurations. This makes APIs relying on the default charset behave more predictably across operating systems.

However, distinguish three things:

1. **JVM default charset:** queried with `Charset.defaultCharset()`.
2. **Source encoding:** the charset the compiler uses to read `.java` files, specifiable with `javac -encoding`.
3. **Data encoding:** the charset required by a file format, protocol, or API on each read/write.

Example checking the default charset at runtime:

~~~java
import java.nio.charset.Charset;

public class DefaultCharsetCheck {
    public static void main(String[] args) {
        System.out.println(Charset.defaultCharset().name());
    }
}
~~~

On JDK 18+ with default configuration, the output is:

~~~text
UTF-8
~~~

This result does not prove the source file was saved in UTF-8. Nor does it prove the terminal or every receiving system uses UTF-8. To know which source encoding the compiler used, inspect the build command/configuration and ensure it includes `-encoding UTF-8`.

## 9. Synchronizing Encoding Across IDE, Build Tool, and CI

A project may compile fine in an IDE yet fail in CI if the two environments use different source encodings. Configure the same standard everywhere:

- Source files are genuinely saved in UTF-8.
- The IDE opens and saves source in UTF-8.
- Maven/Gradle passes UTF-8 encoding to the compiler.
- Local build scripts and CI use the same configuration.
- Code generators emit source in a consistent encoding.

### 9.1. Maven

You can declare the encoding in project properties:

~~~xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Or configure the compiler plugin directly:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <encoding>UTF-8</encoding>
    </configuration>
</plugin>
~~~

Use the plugin version managed by your project and check the effective POM in case parent/plugin configuration overrides values.

### 9.2. Gradle

With Gradle Groovy DSL:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

With Kotlin DSL:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

Configuring this in the build script ensures compiler tasks use the same encoding rather than relying on the machine running Gradle.

### 9.3. IDEs and Editors

In your IDE, verify:

- Project encoding.
- Per-file encoding for individual source files.
- Default encoding when creating new files.
- Encoding of generated files.
- Whether warnings appear when opening files with a different charset.

If an editor has already saved a file as mojibake, switching the project encoding to UTF-8 will not automatically recover the content. Retrieve the original or trace the exact wrong conversion chain and fix the file before building.

## 10. Inspecting Source Files and Build Commands

### 10.1. Viewing Source File Bytes

On PowerShell:

~~~powershell
Format-Hex -Path .\src\VietnameseGreeting.java
~~~

On Linux:

~~~shell
xxd -g 1 -l 96 src/VietnameseGreeting.java
~~~

For source containing `Xin chào`, the UTF-8 bytes of `chào` include:

~~~text
63 68 C3 A0 6F
~~~

If the bytes do not match the encoding declared by the build, check how the editor saves the file. Do not rely on terminal display alone as proof of actual bytes.

### 10.2. Clean Build and Re-Run

Example on Linux/macOS:

~~~shell
rm -rf out
mkdir -p out
javac -encoding UTF-8 -d out src/VietnameseGreeting.java
java -cp out VietnameseGreeting
~~~

On PowerShell:

~~~powershell
Remove-Item -Recurse -Force .\out -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path .\out | Out-Null
javac -encoding UTF-8 -d out .\src\VietnameseGreeting.java
java -cp out VietnameseGreeting
~~~

A clean build avoids accidentally running class files generated from old source. If output is still wrong, inspect source bytes, class output, and terminal separately.

### 10.3. Recognizing Compiler Encoding Errors

Signs you may encounter:

- Compiler reports unmappable character or character errors in source.
- Comments/Javadoc have garbled diacritics while code still compiles.
- String literals print as mojibake.
- Local build succeeds while CI fails due to differing compiler configuration.

Do not fix by removing Vietnamese diacritics from comments or replacing all literals with escapes. Verify source bytes, actual encoding, and compiler flags.

## 11. Comprehensive Example: UTF-8 Source and UTF-8 Data Are Two Separate Configurations

Project structure:

~~~text
encoding-example/
├── src/
│   └── VietnameseFileExample.java
├── data/
│   └── greeting.txt
└── out/
~~~

`src/VietnameseFileExample.java` saved in UTF-8:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class VietnameseFileExample {
    public static void main(String[] args) throws Exception {
        Path file = Path.of("data", "greeting.txt");

        Files.writeString(
                file,
                "Xin chào từ file dữ liệu!",
                StandardCharsets.UTF_8);

        String message = Files.readString(
                file,
                StandardCharsets.UTF_8);

        System.out.println("Read from file: " + message);
    }
}
~~~

Compile source as UTF-8:

~~~shell
javac -encoding UTF-8 -d out src/VietnameseFileExample.java
~~~

Run from the `encoding-example/` directory:

~~~shell
java -cp out VietnameseFileExample
~~~

Output:

~~~text
Read from file: Xin chào từ file dữ liệu!
~~~

In this example there are two independent decisions:

- The compiler reads `VietnameseFileExample.java` in UTF-8 thanks to `-encoding UTF-8`.
- The application writes and reads `greeting.txt` in UTF-8 thanks to `StandardCharsets.UTF_8`.

If either configuration is omitted, the other does not automatically compensate for it.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `javac -encoding UTF-8` makes all runtime file I/O use UTF-8 | The flag only controls how the compiler reads source files |
| JEP 400 eliminates the need to configure source encoding | JEP 400 changed the default charset; `-encoding` still explicitly describes source bytes |
| `--release 25` determines source encoding | `--release` sets source/API/class targets; `-encoding` sets the source charset |
| Compiling cleanly means source was read correctly as UTF-8 | A wrong charset can still produce valid characters with wrong content |
| String literals must be decoded again at runtime using source encoding | Literals are already data inside the class file; the JVM does not re-read source |
| UTF-8 in source guarantees UTF-8 data files | Data files require an explicit charset per format/protocol |
| Garbled terminal display proves the compiler was wrong | Terminal/font/console encoding is a separate layer |
| Changing encoding in the IDE recovers mojibake | It only changes how bytes are interpreted; wrongly saved content must be restored from the original |
| Unicode escapes replace encoding configuration | Escapes only represent code points in source; they do not solve runtime I/O boundaries |

## 13. Practice Exercises

### Exercise 1 — Compile Vietnamese Source

Create `VietnameseGreeting.java` containing Vietnamese comments and String literals. Save the file in UTF-8, compile with `javac -encoding UTF-8`, and run it.

**Pass criteria:** Comments/source display properly in the editor and String literals preserve exact content after execution.

### Exercise 2 — Observe When the Compiler Uses the Wrong Encoding

Create a copy of the UTF-8 source. Try compiling the copy with a mismatched charset if your environment supports one.

**Pass criteria:** Distinguish the case where the compiler reports an error from the case where compilation succeeds with mojibake literals. Do not overwrite the original source.

### Exercise 3 — Separate Source Encoding and Data Encoding

Use UTF-8 source to write/read a file with `StandardCharsets.UTF_8`. Then change the file API's charset in an experimental copy.

**Pass criteria:** Explain why the `javac -encoding` flag does not change the encoding of files read at runtime.

### Exercise 4 — Synchronize Maven or Gradle

Configure UTF-8 compiler encoding in your build tool. Run local and CI builds with the same configuration.

**Pass criteria:** No reliance on the build machine's default charset.

### Exercise 5 — Inspect Source and Data Bytes

Use `Format-Hex` or `xxd` to inspect source bytes and data file bytes. Cross-check against the declared charsets.

**Pass criteria:** Identify whether bytes belong to the source file or the data file, without inferring from terminal display.

## 14. Checklist Before Committing Vietnamese Source

- [ ] Source files are genuinely saved in UTF-8.
- [ ] Build commands include `javac -encoding UTF-8` or build-tool equivalent.
- [ ] IDEs/editors use the same encoding as the repository.
- [ ] Maven/Gradle and CI share consistent configuration.
- [ ] `--release` is chosen independently according to the project's API baseline.
- [ ] Data files are read/written using the format's charset.
- [ ] No reliance on the default charset for protocols requiring a fixed encoding.
- [ ] Source bytes were inspected if diacritic errors appeared.
- [ ] Output Strings were verified separately from terminal encoding.
- [ ] Unicode escapes are not used to hide source files saved in the wrong encoding.
- [ ] Mojibake source files are not committed.

## 15. Official Documentation

1. [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): the `-encoding` option and how the compiler reads source files.
2. [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change from JDK 18 and compatibility scope.
3. [Java Language Specification — Java SE 27](https://docs.oracle.com/en/java/javase/specs/jls/se27/html/index.html): source text rules, Unicode escapes, and lexical translation.
4. [The Java Virtual Machine Specification — Java SE 27](https://docs.oracle.com/en/java/javase/specs/jvms/se27/html/index.html): class file structure and constant pool.
5. [Charset — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): charsets and default charset.
6. [StandardCharsets — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets guaranteed by Java.
7. [Files — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): reading/writing strings with explicit charsets.
8. [InputStreamReader — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/InputStreamReader.html): converting byte streams to character streams with a chosen charset.
9. [OutputStreamWriter — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/OutputStreamWriter.html): converting character streams to byte streams.

**Target outcome:** You can save Vietnamese source in UTF-8, configure the compiler to read source properly with `javac -encoding UTF-8`, synchronize IDE/build/CI, and specify separate encodings for runtime data. You understand that JEP 400 makes the default charset more consistent on modern JDKs without replacing explicit encoding declarations at each data boundary.
