# Aligning UTF-8 Across Source Code, Resources, IDEs, and Project Build Configurations

## 1. Objective: One Consistent UTF-8 Contract Across the Project

In the **JAVA_VERSION_JAVA18** module, Java 18 makes UTF-8 the default charset for many Java APIs under [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400). This gives applications more consistent default behavior across operating systems. However, it does not automatically align the encoding of source code, resources, IDEs, compilers, and build plugins.

This lesson belongs to the **Encoding Verification** chapter. We will configure and verify UTF-8 across four layers:

1. **Source code and compiler:** editors save Java files as UTF-8, and the compiler reads source files as UTF-8.
2. **Resources and build:** resources are stored in their format's charset; filtering/placeholder-substitution steps must use the right encoding.
3. **Runtime:** the program reads resources via a Reader/decoder with an explicit charset; it does not unintentionally depend on the default charset.
4. **IDE and team workflow:** project settings and EditorConfig help developers save files consistently; the build remains the final source of truth.

The goal is to avoid cases where an IDE displays text properly yet the compiler misreads it, source compiles cleanly yet resources have bytes altered during the build, or resource files are intact yet runtime reads them with another charset.

## 2. Distinguishing Source, Resource, and Runtime Encodings

A Java project has multiple conversion boundaries. The same UTF-8 charset may need to be declared in several places because each tool is responsible for a separate step.

| Component | Conversion step | Setting to check |
| --- | --- | --- |
| `.java` file | Bytes on disk → source characters for compiler | Editor encoding and `javac -encoding UTF-8` |
| Maven compiler | Source → bytecode | `maven-compiler-plugin` with UTF-8 encoding |
| Gradle compiler | Source → bytecode | `JavaCompile.options.encoding = "UTF-8"` |
| Resource filtering | Resource bytes → characters → processed resource bytes | Charset of Maven Resources Plugin or Gradle filtering |
| Runtime resource | Resource bytes → String | `InputStreamReader`/`CharsetDecoder` with UTF-8 |
| Text file | File bytes → String or String → file bytes | `Files.readString/writeString` or overloads taking `Charset` |
| IDE | Editing and saving files | Project encoding, file encoding, and `.editorconfig` |

**There is no single switch** controlling all of the steps above. `Charset.defaultCharset()` is the JVM default under JEP 400; it does not replace compiler encoding options, resource filtering configuration, or the charset an application must use to read a specific file format.

A helpful rule is to declare the charset right at the conversion boundary. If a resource is specified as UTF-8, read it as UTF-8 right where the Reader is constructed. If the compiler must read UTF-8 source, configure the compiler instead of counting on an IDE or developer workstation.

## 3. Saving Java Source in UTF-8 and Configuring the Compiler

### 3.1. Why Configure Both the Editor and the Compiler?

The editor decides which bytes are written to disk. The compiler decides how to decode those bytes into source characters. If the two disagree, a string literal such as Vietnamese text can be misread before creating the class file.

Example source containing literals:

```java
public final class SourceEncodingExample {
    public static String message() {
        return "Tiếng Việt | café | € | 🚀";
    }
}
```

Save the file on disk as UTF-8 and configure the compiler to read UTF-8. With `javac`, specify the encoding explicitly:

```bash
javac -encoding UTF-8 -d out src/main/java/SourceEncodingExample.java
```

The `-encoding` option controls the charset of source files read by the compiler. It is independent of `-d` (output directory) and `--release` (target API/language version). Do not use `--release` as a substitute for encoding configuration.

JEP 400 changes the runtime default charset on JDK 18+, yet builds should declare encoding explicitly so they do not depend on the JDK, toolchain, or environment settings of individual machines. This also ensures identical compilation behavior across developer machines and CI.

### 3.2. Maven Configuration

Define shared encoding properties in `pom.xml`:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>
```

Configure the compiler plugin so source encoding is explicit:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <encoding>${project.build.sourceEncoding}</encoding>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`project.build.sourceEncoding` is a standard convention property used by many Maven plugins. `project.reporting.outputEncoding` applies to report output; it does not replace source or resource encoding. In real projects, pin plugin versions explicitly in `build/plugins` or `pluginManagement` so all workstations and CI use consistent build behavior.

If a project uses a shared compiler property, reference it in plugin configuration rather than repeating the literal `UTF-8`; what matters is that the final value is clearly resolved in the effective POM.

### 3.3. Gradle Configuration

With Gradle Groovy DSL:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

With Gradle Kotlin DSL:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

This configuration applies to `JavaCompile` tasks, including main and test source sets when they use that task type. If the project defines custom compile tasks or uses external plugins, verify whether they inherit the shared configuration or require their own declaration.

## 4. Aligning Encoding for Resources and Filtering

### 4.1. Copied Resources vs. Filtered Resources

Resources can be copied byte-for-byte from `src/main/resources` to the output, or processed as text when the build substitutes placeholders such as `$`{app.name}.

- When merely copying files without filtering, the build typically preserves source bytes verbatim; no decode/re-encode step is needed.
- When filtering content, the plugin must decode the resource into characters and write bytes back out. In that case, declare UTF-8 as the filtering charset.
- Never apply text filtering to images, fonts, archives, or binary resources. Filtering can corrupt the bytes of such files.

A common mistake is compiling source as UTF-8 while resource filtering uses a different default charset. In that case, the file in the source tree is intact, whereas the file in the build output directory has altered bytes.

### 4.2. Maven Resources Plugin Configuration

Example configuration:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-resources-plugin</artifactId>
            <configuration>
                <encoding>${project.build.sourceEncoding}</encoding>
                <propertiesEncoding>UTF-8</propertiesEncoding>
            </configuration>
        </plugin>
    </plugins>
</build>
```

`encoding` controls reading/writing text resources in the plugin. `propertiesEncoding` lets you specify a separate encoding for `.properties` resources; this parameter is available in Maven Resources Plugin starting in version 3.2.0. Use a plugin version that supports it and pin plugin versions per your project's build conventions.

Do not turn on filtering indiscriminately for all resources. Filter only text files that actually contain placeholders; declare filtered resource groups separately and exclude binary files.

### 4.3. Gradle Configuration When Filtering Resources

With Gradle Groovy DSL:

```groovy
tasks.withType(ProcessResources).configureEach {
    filteringCharset = 'UTF-8'
}
```

With Gradle Kotlin DSL:

```kotlin
tasks.withType<ProcessResources>().configureEach {
    filteringCharset = "UTF-8"
}
```

`filteringCharset` is used when the task filters resource contents. If the task merely copies bytes without filtering, resources remain byte-identical; this setting does not transcode all files automatically. If a project defines custom copy/filter tasks, verify the charset on those tasks specifically.

## 5. Reading UTF-8 Resources Explicitly at Runtime

Resources packaged inside a JAR are not necessarily files with filesystem paths. Use a class loader to obtain a stream and specify UTF-8 at the byte → character boundary.

Suppose `src/main/resources/messages.txt` contains:

```text
Tiếng Việt | café | € | 🚀
```

Reading the resource via `InputStreamReader`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public final class MessageResource {
    public static String readMessage() throws IOException {
        InputStream input = MessageResource.class
                .getResourceAsStream("/messages.txt");

        if (input == null) {
            throw new IOException("Missing /messages.txt");
        }

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(input, StandardCharsets.UTF_8))) {
            return reader.readLine();
        }
    }
}
```

Do not call `new InputStreamReader(input)` without a charset when the resource format specifies UTF-8. The charset-less overload relies on the default charset; an explicit charset documents the contract and is easier to review.

For text files on the filesystem, `Files.readString(path)` and `Files.writeString(path, text)` use UTF-8 by API contract since Java 11. When the format is not UTF-8, use the overload accepting `Charset`. For classpath/JAR resources, use a class loader to open a stream rather than assuming the resource can be accessed as a `Path`.

### 5.1. Strict Decoding Checks When Validation Is Needed

If invalid UTF-8 resource bytes must be rejected, use a `REPORT` decoder:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

This catches malformed bytes instead of silently substituting U+FFFD. Use it for fixtures, configuration files, or inputs where encoding integrity is part of the contract.

## 6. Special Considerations for `.properties` Files

Do not treat all `.properties` reading APIs as identical:

- `Properties.load(InputStream)` enforces ISO-8859-1 rules and supports `\uXXXX` Unicode escapes. It does not switch to UTF-8 merely because JDK 18+ defaults to UTF-8.
- `Properties.load(Reader)` reads already-decoded characters. If the properties file is UTF-8, construct the `InputStreamReader` with `StandardCharsets.UTF_8`.
- `Properties.store(OutputStream, ...)` writes according to the API's format rules, representing characters outside ISO-8859-1 with Unicode escapes; to write text in another charset, use the `Writer` overload and specify the charset on the Writer.

Example reading a UTF-8 file:

```java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.Properties;
import java.nio.charset.StandardCharsets;

static Properties loadUtf8Properties() throws java.io.IOException {
    Properties properties = new Properties();

    try (InputStream input = MessageResource.class
            .getResourceAsStream("/messages.properties")) {
        if (input == null) {
            throw new java.io.IOException("Missing messages.properties");
        }

        try (InputStreamReader reader =
                new InputStreamReader(input, StandardCharsets.UTF_8)) {
            properties.load(reader);
        }
    }
    return properties;
}
```

This example makes the charset explicit where bytes are read. Do not convert a properties file to UTF-8 and continue calling `load(InputStream)` assuming the API will use default UTF-8.

## 7. Aligning IDE Settings and EditorConfig

IDEs govern how files are displayed and saved. IDE configuration helps prevent team members from saving the same file in different charsets, yet does not replace compiler/build settings.

### 7.1. EditorConfig

Create `.editorconfig` at the project root:

```ini
root = true

[*]
charset = utf-8
```

Editors supporting EditorConfig use UTF-8 when opening/saving matching files. If an IDE or editor lacks support, this setting will not automatically change file-saving behavior; check editor support and the encoding shown in the status bar.

You can extend rules by file extension for documented project exceptions, yet do not declare a legacy charset merely because one developer workstation has an old locale. If a file genuinely uses another encoding, document why and scope the exception strictly to that file group.

### 7.2. IntelliJ IDEA

In IntelliJ IDEA, check **Settings | Editor | File Encodings**:

- Set **Global Encoding** according to team standards if needed.
- Set **Project Encoding** to UTF-8.
- Check **Default encoding for properties files** according to the properties format chosen by the project.
- For files with a distinct encoding, check the status bar indicator and convert only after verifying current bytes/contents.

### 7.3. Eclipse

In Eclipse, check:

- **Window | Preferences | General | Workspace | Text file encoding** for the workspace default.
- **Project | Properties | Resource | Text file encoding** to set it per project.
- If an individual file uses another encoding, inspect that file's resource properties.

### 7.4. Visual Studio Code and Other Editors

In VS Code, set the default in workspace settings:

```json
{
    "files.encoding": "utf8"
}
```

If the project uses EditorConfig, confirm that the editor loaded those rules. In any IDE, open a file containing Vietnamese and emoji, check the detected encoding, save it, and verify bytes with a hex tool if in doubt.

## 8. Testing Source and Resources with One Shared Fixture

A small fixture validates two independent paths:

- String literals in `.java` verify the compiler decoded the source cleanly.
- Resource `messages.txt` verifies the resource survived the build intact and runtime decoded it with the right charset.

Suppose the resource contains a single line:

```text
Tiếng Việt | café | € | 🚀
```

Verification program:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class EncodingContractCheck {
    private static final String SOURCE_LITERAL =
            "Tiếng Việt | café | € | 🚀";

    // Expected uses only ASCII Unicode escapes, independent of source encoding.
    private static final String EXPECTED =
            "Ti\u1EBFng Vi\u1EC7t | caf\u00E9 | \u20AC | \uD83D\uDE80";

    public static void main(String[] args) throws Exception {
        if (!SOURCE_LITERAL.equals(EXPECTED)) {
            throw new AssertionError("Compiler misread source literal");
        }

        byte[] expectedBytes = (EXPECTED + "\n")
                .getBytes(StandardCharsets.UTF_8);

        byte[] resourceBytes;
        try (InputStream input = EncodingContractCheck.class
                .getResourceAsStream("/messages.txt")) {
            if (input == null) {
                throw new IOException("Missing /messages.txt");
            }
            resourceBytes = input.readAllBytes();
        }

        if (!Arrays.equals(expectedBytes, resourceBytes)) {
            throw new AssertionError("Resource bytes differ from expected UTF-8");
        }

        String resourceText = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(resourceBytes))
                .toString();

        if (!resourceText.equals(EXPECTED + "\n")) {
            throw new AssertionError("Decoded resource mismatch");
        }

        System.out.println("SOURCE_LITERAL=PASS");
        System.out.println("RESOURCE_BYTES=PASS");
        System.out.println("RESOURCE_UTF8_DECODE=PASS");
    }
}
```

The program verifies:

1. The compiler produced a literal with the exact expected content. The reference value uses ASCII Unicode escapes so it does not depend on how the compiler reads non-ASCII characters in the source file.
2. Resource bytes after build match the fixture's UTF-8 bytes identically.
3. The resource decodes cleanly under strict UTF-8 and preserves contents, including the trailing newline.

Place `EncodingContractCheck.java` in a test source set or dedicated verification source set, and place `messages.txt` in the corresponding resource root. When running the test, the classpath must contain the built resource. If the build performs resource filtering, inspect the file in the output directory/JAR because post-filtering bytes are what runtime receives.

## 9. Checklist for Local Builds and CI

| Checkpoint | How to verify | Expected outcome |
| --- | --- | --- |
| Source files | IDE/EditorConfig and file bytes | `.java` files saved as UTF-8 |
| Compiler | `javac -encoding UTF-8`, Maven, or Gradle config | Source decoded as UTF-8 |
| Resource source | Hex viewer or strict decoder | Bytes match declared format |
| Resource filtering | Plugin/task config and post-build output | Filtering uses UTF-8; binaries are unfiltered |
| Runtime reader | Inspect overloads/constructors | Charset passed explicitly |
| Properties | Check `load(InputStream)` vs. `load(Reader)` | Charset matches API rules |
| Project IDE | Project encoding and file encoding | Team members save files with identical rules |
| CI | Run compile/tests in a clean environment | Results do not depend on individual workstation locale |

A CI pipeline should build from a fresh checkout without reusing stale class files or resource outputs. This catches source/resource files whose encoding was changed locally on a developer machine without being properly committed.

Git stores and diffs file contents as bytes; it does not automatically convert all text files to UTF-8. `.editorconfig` guides editors, whereas the compiler and build plugins dictate how source/resources are read during a build. If line endings need normalization, configure that separately via `.gitattributes`; line endings and charsets are two distinct concerns.

## 10. Exercises and Completion Criteria

1. Create a source file containing Vietnamese literals, `é`, `€`, and emoji; save it in UTF-8.
2. Compile with `javac -encoding UTF-8` and confirm the program prints accurate code points/literals.
3. Configure Maven Compiler Plugin or Gradle `JavaCompile` for UTF-8; run builds from both terminal and CI.
4. Create a `messages.txt` resource with the same content; place it in the resource root and inspect bytes in the output directory or JAR.
5. If using resource filtering, declare UTF-8 in Maven Resources Plugin or Gradle `ProcessResources`; confirm post-filtered resource bytes remain intact.
6. Read the resource using `InputStreamReader(..., UTF_8)` or a strict decoder; do not rely on the default charset.
7. If using `.properties`, compare `Properties.load(InputStream)` against `Properties.load(Reader)` constructed with UTF-8.
8. Add `.editorconfig`, configure IDE project encoding, and open/re-save the fixture across at least two development environments.
9. Run `EncodingContractCheck` in the build to verify source literals, resource bytes, and decoding results.

**Completion criteria:** you can configure UTF-8 for source/compiler, resource filtering, runtime readers, and IDEs; distinguish byte-copied resources from filtered resources; handle `.properties` properly; and maintain an automated fixture catching misread or miswritten source/resource encodings. This keeps the UTF-8 contract consistent on modern JDKs even though JEP 400 sets UTF-8 as the runtime default charset.

### References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope of default UTF-8 on JDK 18+.
- [Java javac documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): compiler `-encoding` option.
- [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): configuring source compilation encoding.
- [Maven Resources Plugin](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html): `encoding`, `propertiesEncoding`, and resource filtering.
- [Gradle JavaCompile](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.JavaCompile.html): `options.encoding`.
- [Gradle ProcessResources](https://docs.gradle.org/current/dsl/org.gradle.language.jvm.tasks.ProcessResources.html): processing resources during builds.
- [EditorConfig](https://editorconfig.org/): shared `charset = utf-8` editor rule.
- [Java Properties](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Properties.html): differences between `InputStream` and `Reader` APIs.
