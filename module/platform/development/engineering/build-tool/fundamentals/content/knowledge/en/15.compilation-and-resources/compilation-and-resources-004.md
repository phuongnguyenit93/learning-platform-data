# Encoding and Compilation Options That Affect Build Output

A Java project may compile successfully on one machine yet produce different results on another. The cause does not lie solely in the source code: the compiler may read files using different encodings, select different Java levels, use different annotation processor versions, or write different metadata into bytecode. Accompanying resources such as YAML, properties, XML, templates, and text files may also be read or processed with inconsistent charsets.

For stable builds, two groups of factors must be controlled. **Encoding** determines how bytes in a file are interpreted as characters and how characters are written back as bytes. **Compiler options** determine the Java language, platform APIs, bytecode, metadata, and checks applied during compilation. These choices should be declared in the build so that terminal, IDE, and CI share the same rules.

## 1. What Is Encoding?

Computers store files as bytes. A text file needs a convention to map those bytes to characters. This convention is called a **character encoding** or **charset**.

For example, the same accented character can be represented by different byte sequences depending on the encoding. If a file is saved as UTF-8 but the compiler reads it as Windows-1252 or another charset, the byte sequence may be misinterpreted. The result is often characters turning into question marks, garbled characters, or compilation errors because part of the source code is no longer valid.

### 1.1. Distinguishing Character Set and Encoding

- **Character set** describes a set of characters and their corresponding numeric codes.
- **Encoding** describes how those characters are encoded into bytes and how bytes are decoded into characters.

In practice, names such as UTF-8, UTF-16, and Windows-1252 are commonly referred to collectively as encoding/charset. When configuring Java, we usually pass a charset name supported by the JVM or compiler.

### 1.2. UTF-8

UTF-8 is a variable-length Unicode encoding: a character is encoded using one to four bytes. UTF-8 is compatible with ASCII in the ASCII range and is widely used across modern source code, documentation, APIs, and repositories.

For new Java projects, UTF-8 is usually a sensible default for sources and text resources. Even so, do not rely on machine or JDK defaults. Explicitly declare the encoding in the build and use Java APIs that accept an explicit charset when reading/writing files.

### 1.3. Why Inconsistent Encoding Causes Errors

Suppose `Greeting.java` is saved as UTF-8 and contains:

```java
public class Greeting {
    public static void main(String[] args) {
        System.out.println("Xin chào, thế giới!");
    }
}
```

If the compiler reads the file using UTF-8, Vietnamese characters are decoded properly. If the compiler reads the same bytes using a different encoding, the literal may be corrupted. Pure ASCII source code may still compile normally, so the error sometimes appears only after adding comments, string literals, or identifiers with non-ASCII characters.

Incorrect encoding might also fail to cause a compile error. The compiler may decode the wrong characters yet still find them syntactically valid, causing corrupted strings to be written into the class file from the start. Therefore, a "green build" is not sufficient proof that text content was processed accurately.

## 2. Encoding of Source Code, Resources, and Runtime Data Are Three Separate Concerns

A Java project has multiple text read/write points. Encoding must be specified at each point rather than assuming a single setting automatically applies everywhere.

| Component | Example | Encoding to care about |
|---|---|---|
| Java source | `src/main/java/*.java` | Charset the compiler uses to read source files |
| Generated source | Java files created by generators/annotation processors | Encoding when the generator writes files and the compiler reads them |
| Resources | YAML, XML, JSON, templates, SQL, `.properties` | Encoding of the copy/filter step and how the application reads resources |
| External config files | `config/application.yml` | Charset used by the API or framework when reading the file |
| Standard input/output | Terminal logs, console | Encoding of the process, terminal, and operating system |
| HTTP/message payload | JSON, XML, CSV | Charset in protocol/headers and how client/server decode it |
| Database | Text column | Encoding of the database, connection, and driver |

For example, configuring `javac -encoding UTF-8` only tells the compiler how to read Java source files. It does not convert an `application.yml` file to UTF-8, does not change database encoding, and does not dictate how another application reads a config file at runtime.

## 3. Encoding When Compiling Java Source

The Java compiler `javac` provides the `-encoding` option to specify the charset used when reading source files.

```bash
javac -encoding UTF-8 Greeting.java
```

If `-encoding` is not specified, the compiler uses the environment's default charset according to JDK behavior. Starting from JDK 18, JEP 400 standardizes Java's default charset to UTF-8 on most environments, unless special compatibility configurations are applied. Projects should still declare encoding explicitly to state intent and avoid depending on JDKs or legacy settings.

### 3.1. Encoding in Gradle

With the Gradle Java plugin, configure `options.encoding` for `JavaCompile` tasks:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

If using Kotlin DSL:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

This setting applies to Java compilation tasks matching the configuration. In multi-module builds, this can be placed in a convention plugin or shared build logic so each module does not declare it differently.

### 3.2. Encoding in Maven

Maven commonly uses the `project.build.sourceEncoding` property as the project's standard encoding. The Maven Compiler Plugin has an `encoding` parameter; when not configured separately, common plugin versions use this property as the default value.

For example:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

It can be explicitly configured in the Maven Compiler Plugin:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <encoding>${project.build.sourceEncoding}</encoding>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The plugin version in the example is illustrative; projects should use a tested and centrally managed version. Pinning plugin versions is also important because behavior and options can vary across versions.

### 3.3. Checking Actual Encoding

When suspecting the compiler is reading sources incorrectly, check:

- The encoding used by the editor to open and save the file.
- The encoding declared in the Gradle/Maven build.
- The JDK version and process default charset.
- Whether the file has a BOM or invalid bytes.
- Whether generated sources are written in the same encoding used by the compiler.

In Java, you can print the default charset for diagnostics:

```java
import java.nio.charset.Charset;

public class CharsetInfo {
    public static void main(String[] args) {
        System.out.println(Charset.defaultCharset());
    }
}
```

This is runtime environment information. It does not replace checking `options.encoding` or the compiler arguments passed during the build.

## 4. Resource Encoding and the Filtering Process

The Java plugin typically copies resources from `src/main/resources` to the source set output and then includes them in the JAR. Copying binary files such as images, fonts, or PDFs differs from reading and replacing placeholders in text files.

### 4.1. Gradle `processResources`

When copying resources without transforming their content, Gradle can preserve file bytes as-is. If using filtering or token expansion, the task needs to know the charset to decode text before substitution and encode it back.

For example:

```groovy
tasks.withType(ProcessResources).configureEach {
    filteringCharset = 'UTF-8'
}
```

`filteringCharset` applies when resources are processed via filtering/expansion. It is not a command to convert every file in the resource directory. If the project uses `expand(...)`, `filter(...)`, or a custom filter, configure the appropriate encoding and inspect the actual output.

Example of a filtered resource:

```groovy
tasks.named('processResources') {
    filesMatching('application.properties') {
        expand(version: project.version)
    }
}
```

If the file contains non-ASCII characters, make sure `filteringCharset` is set properly. Do not apply text filtering to binary files such as `.png`, `.jpg`, `.woff`, or `.pdf`; decoding/encoding can corrupt their contents.

### 4.2. Maven Resources Plugin

The Maven Resources Plugin handles copying resources and can filter placeholders. The `project.build.sourceEncoding` property is typically used as the resource encoding; it can also be configured explicitly in the plugin:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-resources-plugin</artifactId>
            <version>3.3.1</version>
            <configuration>
                <encoding>${project.build.sourceEncoding}</encoding>
                <nonFilteredFileExtensions>
                    <nonFilteredFileExtension>png</nonFilteredFileExtension>
                    <nonFilteredFileExtension>jpg</nonFilteredFileExtension>
                    <nonFilteredFileExtension>pdf</nonFilteredFileExtension>
                </nonFilteredFileExtensions>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The extension list should be adjusted according to actual resources. Binary files should be excluded from filtering. If placeholder substitution in resources is not needed, disable filtering to preserve bytes unchanged.

### 4.3. `.properties` and Unicode Rules

Java properties files have a special encoding history. The `Properties.load(InputStream)` API interprets bytes as ISO-8859-1 and uses Unicode escapes for characters outside that range. In contrast, `Properties.load(Reader)` uses characters decoded by the Reader, so an application can actively read UTF-8:

```java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public class ReadProperties {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        try (Reader reader = Files.newBufferedReader(
                Path.of("messages.properties"), StandardCharsets.UTF_8)) {
            properties.load(reader);
        }
        System.out.println(properties.getProperty("greeting"));
    }
}
```

Do not assume all libraries or frameworks read properties the same way. Check the specific API and framework version. For traditional properties files that must remain compatible with `load(InputStream)`, Unicode escapes can be used according to Java properties rules.

## 5. Encoding When Reading and Writing Files at Runtime

Even when sources and resources are compiled properly, an application can still misread external files if it uses APIs relying on the default charset.

Specify the charset explicitly with Java NIO:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path input = Path.of("data", "customers.txt");
String content = Files.readString(input, StandardCharsets.UTF_8);

Path output = Path.of("build", "customers-copy.txt");
Files.writeString(output, content, StandardCharsets.UTF_8);
```

When using `InputStreamReader` or `OutputStreamWriter`, pass the charset explicitly:

```java
try (var reader = new java.io.InputStreamReader(
        Files.newInputStream(input), StandardCharsets.UTF_8)) {
    // Read decoded text.
}
```

This keeps results consistent across operating systems and locale configurations. If data comes from HTTP, CSV, or an external system, follow the charset defined by the format/protocol rather than forcing all data to UTF-8 by default.

### 5.1. Default Charset and the JDK

Since JDK 18, Java's default charset has been standardized to UTF-8 under JEP 400 in most cases. This reduces differences across operating systems compared to older JDKs, but it does not make every API automatically know the encoding of external files.

Some APIs have overloads accepting a charset, while some older APIs use the default charset or follow their own rules. Prefer overloads taking `Charset`/`CharsetDecoder`/`CharsetEncoder` when working with text files or streams. For APIs without charset support, understand their exact contract.

### 5.2. Unicode Normalization

Unicode allows certain visually identical characters to be represented by different code point sequences. For example, an accented character can be encoded as a precomposed code point or a base letter plus a combining mark. Two strings may look identical yet compare unequal directly.

If data requires consistent comparison/matching, you can normalize with `java.text.Normalizer` according to business rules:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(input, Normalizer.Form.NFC);
```

Do not blindly normalize all data without understanding the requirements. Doing so can affect identifiers, digital signatures, checksums, or data whose exact bytes must be preserved. Encoding converts bytes to characters; normalization changes Unicode representation at the character level. These are two distinct operations.

## 6. Basic Compiler Options: `source`, `target`, and `release`

Compiler options can alter the accepted language, generated bytecode, and Java APIs that source code can use.

### 6.1. `-source`

`-source` specifies the Java syntax/language version accepted by the compiler. For example, setting a lower source level causes the compiler to reject new syntax added in later Java versions.

### 6.2. `-target`

`-target` specifies the class file/bytecode version level generated by the compiler. However, setting only `-source` and `-target` does not fully restrict the Java APIs that source code can call. Source code might call an API existing only in a newer JDK while still compiling with a lower target, leading to `NoSuchMethodError` or `ClassNotFoundException` on an older runtime.

### 6.3. `--release`

Since JDK 9, `javac --release N` is the recommended way to compile targeting a specific Java release. It combines:

- The accepted Java language level.
- The generated bytecode/class file level.
- The allowed Java SE API set for the target release.

For example:

```bash
javac --release 17 -encoding UTF-8 Greeting.java
```

If a build uses JDK 21 but sets `--release 17`, the compiler checks sources against Java 17 and Java 17 APIs while generating class files compatible with that release. This is the right approach when using a newer JDK to build while needing the product to run on Java 17.

`--release` cannot be used to compile targeting a release higher than the running JDK compiler. For example, JDK 17 cannot use `--release 21`.

### 6.4. When Are `source` and `target` Still Used?

Legacy projects or older toolchains may still use Gradle's `sourceCompatibility`/`targetCompatibility` or Maven's `maven.compiler.source`/`maven.compiler.target`. If the JDK/compiler supports it, prefer configuring release to control platform APIs. When older JDKs without `--release` must be supported, establish a separate way to verify API compatibility and document the limitation.

## 7. Configuring Release in Gradle

The Gradle Java plugin allows configuring the Java toolchain and release level. Groovy DSL example:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}
```

In the example, Gradle uses a Java 21 compiler toolchain while producing output targeting Java 17. JDK 21 must be available or provisioned according to the project's toolchain policy.

If the project targets Java 21 at runtime, set the toolchain and release accordingly. Do not copy versions from examples without considering the actual runtime baseline.

Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}
```

### 7.1. Source/Target Compatibility in Gradle

Gradle also provides these properties:

```groovy
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
```

These properties express source/target compatibility for Java compilation. With modern JDKs, `options.release` is generally a clearer way to restrict platform APIs as well. Avoid setting release and source/target to conflicting values.

### 7.2. Using the Same Toolchain for Compile and Test

Java Toolchains help Gradle pick the right JDK for supported Java tasks, including compile and test launchers as configured. Distinguish the JVM running the Gradle daemon from the toolchain selected for individual tasks. If a build script or plugin uses a custom compiler/launcher, confirm that configuration also conforms to the project baseline.

## 8. Configuring Release in Maven

With modern Maven Compiler Plugin versions, you can declare `maven.compiler.release`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Or configure it explicitly in the plugin:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>${maven.compiler.release}</release>
                <encoding>${project.build.sourceEncoding}</encoding>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The Maven Compiler Plugin must run on a JDK that supports the target release. If the project needs a JDK different from the one running Maven, Maven Toolchains can be configured to choose an appropriate compiler toolchain.

### 8.1. Why Pin Plugin Versions?

Without pinning plugin versions, Maven may choose plugin versions via defaults or super POM/metadata, causing results to differ across environments or change when plugin resolution changes. Declaring explicit plugin versions helps teams control compiler behavior, supported parameters, and JDK integration.

### 8.2. Do Not Arbitrarily Mix release with source/target

If `<release>17</release>` is already used, there is no need to set source/target to different levels. Conflicting settings can cause plugin errors or unintended output. Choose one baseline and apply it consistently across all modules.

## 9. Compiler Options Affecting Bytecode or Build Behavior

Beyond encoding and release, several options can change class file contents, reflection capabilities, debugging, or whether a build succeeds.

### 9.1. `-parameters`

By default, method parameter names are not necessarily stored in class files in a form readable by reflection. The `-parameters` option instructs the compiler to store parameter name metadata.

For example:

```java
public class UserService {
    public void createUser(String email, int age) {
    }
}
```

When compiled with `-parameters`, reflection can read the names `email` and `age` via `Parameter.getName()` (and `isNamePresent()` returns true). Some frameworks use this metadata for controller parameter mapping, dependency injection, or binding.

Gradle:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add('-parameters')
}
```

Maven:

```xml
<configuration>
    <parameters>true</parameters>
</configuration>
```

Adding this option changes metadata inside class files. If frameworks rely on parameter names, configure it consistently across modules producing classes read by those frameworks.

### 9.2. Debug Information: `-g`

Debug information helps debuggers associate bytecode with source code, line numbers, and local variables. `javac -g` requests full debug information generation; `-g:none` strips debug information. Compiler defaults typically generate some debug metadata, though builds can alter this option.

Gradle:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.debug = true
}
```

Maven Compiler Plugin provides `<debug>true</debug>`. Enabling or disabling debug information alters class file size and contents and affects production debuggability. It does not alter normal Java logic, but it is part of the generated artifact.

### 9.3. `-Xlint` and `-Werror`

`-Xlint` enables more detailed compiler warning categories, such as deprecation, unchecked operations, or raw types. `-Werror` instructs the compiler to treat warnings as errors and fail the build when warnings within enabled scopes occur.

Gradle:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.addAll(['-Xlint:deprecation', '-Xlint:unchecked'])
}
```

To treat warnings as errors:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add('-Werror')
}
```

Maven:

```xml
<configuration>
    <showWarnings>true</showWarnings>
    <compilerArgs>
        <arg>-Xlint:deprecation</arg>
        <arg>-Xlint:unchecked</arg>
    </compilerArgs>
</configuration>
```

`-Xlint` mainly affects diagnostics. `-Werror` affects the build's success criteria. When enabling it on a large codebase, address warnings in phases or limit warning categories to avoid turning every build into an uncontrolled wave of fixes.

### 9.4. Annotation Processing

Annotation processors can generate source code or resources during compilation. For example, a processor can read annotations and generate mappers, metamodels, or helper classes.

Compiler options and the processor path affect code generation output. If local and CI environments use different processor versions, generated sources may differ even with identical initial source code.

With Gradle, processors should be declared in the `annotationProcessor` configuration:

```groovy
dependencies {
    annotationProcessor 'com.example:code-generator:1.2.0'
    compileOnly 'com.example:code-generator-annotations:1.2.0'
}
```

With Maven, configure processors in the Maven Compiler Plugin, typically via `annotationProcessorPaths` when explicit processor path control is needed. Do not let processors be discovered accidentally from the runtime classpath or an undeclared local library.

The `-proc:none` option disables annotation processing. If the project relies on processors to generate sources, enabling this option can cause generated classes to be missing or compilation to fail. Use it only when certain a module/task does not need annotation processing.

### 9.5. Preview Features

Some Java versions offer preview language/runtime features. To use them, the compiler and JVM typically need to be run with corresponding preview flags, such as `--enable-preview`, tied to a specific release/JDK.

Gradle requires configuring compiler args for `JavaCompile` and JVM args for the corresponding test/application tasks. Maven requires passing compiler args and configuring the JVM running tests. Preview features are not a stable Java target capable of running on arbitrary newer JDKs; the artifact depends on a runtime supporting the preview of that exact release.

### 9.6. Annotations, Parameter Metadata, and Debug Info Can Change Artifacts

Two compilations of the same source can produce different class files if one enables `-parameters` and the other disables it; if debug info differs; or if processors generate different metadata/sources. Therefore, when reproducible builds or artifact checksum comparisons are needed, control all compiler options and processor/plugin versions.

## 10. Compiler Toolchain, JDK, and Compiler Implementation

Compilation output depends on the actual compiler invoked. A project may use `javac` bundled with the JDK, or another compiler implementation such as Eclipse Compiler for Java (ECJ) via appropriate plugins/configuration.

Factors to control:

- JDK version running Gradle/Maven.
- JDK toolchain used for `JavaCompile`.
- Compiler implementation and version.
- Build plugins and plugin versions.
- Annotation processors and versions.
- Compiler options passed directly or added by plugins.

Gradle Java Toolchains help select JDKs by version/vendor/implementation when needed. Maven Toolchains allow Maven plugins to use a declared toolchain instead of defaulting to the JDK running Maven. Checking `java -version` in the terminal only tells part of the environment story; inspect toolchain and plugin configurations to identify the actual compiler.

### 10.1. `JAVA_HOME` and the JDK Running the Build

`JAVA_HOME` is typically used to locate the JDK launching Gradle/Maven. IDEs may use a separate JDK for the Gradle JVM or Maven runner. CI runners may also choose a JDK via an action/setup step or container image.

Distinguish the JDK running the build from the JDK toolchain used to compile. A build can run Gradle on JDK 21 while using a JDK 17 toolchain to compile. This is valid if the Gradle/plugin version supports the build-running JDK and the target toolchain is available.

### 10.2. Toolchains Eliminate Reliance on Local Installations

Declaring a toolchain in the build script documents JDK requirements for the whole team. Each machine does not need the JDK installed at the exact same path; Gradle/Maven can locate an installed toolchain or provision one according to configuration/policy. However, automatic JDK downloading depends on resolver configuration, network access, and permissions; do not assume every machine can download automatically.

## 11. Compiler Options in IDE, Terminal, and CI

IDEs may offer separate compiler settings such as language level, annotation processing, encoding, debug info, or compiler implementation. If the IDE uses its internal compiler to build, those options may not match Gradle/Maven tasks.

To maintain consistency:

- Set encoding and release in the build script/POM.
- Use the Gradle/Maven Wrapper in terminals and CI.
- Configure the IDE to import the build tool model and delegate builds/tests to Gradle/Maven when confirming authoritative results.
- If the IDE has separate language level or compiler settings, ensure they do not conflict with the build configuration.
- Verify annotation processing and generated sources in both IDE and build tool.
- Avoid storing critical compiler options only in a personal Run Configuration.

An IDE may still use its internal compiler for fast feedback while typing code. However, released artifacts should be produced by the build process declared in the repository and verified by CI.

## 12. Complete Gradle Configuration Example

The following example illustrates a project using JDK 21 to run the build, compiling for Java 17, reading UTF-8 sources, preserving parameter names, and enabling selected warnings:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
    options.compilerArgs.addAll([
        '-parameters',
        '-Xlint:deprecation',
        '-Xlint:unchecked'
    ])
}

tasks.withType(ProcessResources).configureEach {
    filteringCharset = 'UTF-8'
}
```

In this example:

1. Java toolchain selects the JDK 21 compiler.
2. `options.release = 17` restricts language/API/bytecode to Java 17.
3. `options.encoding` specifies how the compiler decodes source files.
4. `-parameters` stores parameter names in class files.
5. `-Xlint` enables selected warnings.
6. `filteringCharset` specifies the charset for resource filtering when the task actually filters content.

If the project does not filter resources, the `filteringCharset` line may not be necessary. If generated sources are used, ensure the generator writes UTF-8 and is wired properly into `compileJava`.

## 13. Complete Maven Configuration Example

The following example illustrates configuring Maven Compiler Plugin and Resources Plugin:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>${maven.compiler.release}</release>
                <encoding>${project.build.sourceEncoding}</encoding>
                <parameters>true</parameters>
                <debug>true</debug>
                <showWarnings>true</showWarnings>
                <compilerArgs>
                    <arg>-Xlint:deprecation</arg>
                    <arg>-Xlint:unchecked</arg>
                </compilerArgs>
            </configuration>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-resources-plugin</artifactId>
            <version>3.3.1</version>
            <configuration>
                <encoding>${project.build.sourceEncoding}</encoding>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Here `release` controls the target Java level; `encoding` applies to compiler sources; `parameters` requests storing parameter names; `debug` enables debug information; `showWarnings` displays warnings; and `compilerArgs` passes extra `javac` options. The Resources Plugin uses the same encoding property when processing text resources.

When using resource filtering, explicitly declare which resources are filtered and which binary file types must not be filtered. Do not enable filtering for an entire directory if it contains images, fonts, archives, or binary files.

## 14. Other Options That Can Affect Build Output

### 14.1. Annotation Processors and Generated Sources

Changing a processor version can generate different code. Pin versions, declare a separate processor path, and control options passed to processors. If a processor reads schema/config files, declare them as inputs so incremental builds can detect changes.

### 14.2. Environment-Specific Compiler Arguments

Avoid enabling a compiler argument locally that CI does not enable if that argument affects source compatibility, preview features, warning policy, or output. If an option is only for debugging, place it in an intentional task/profile configuration and document its scope.

### 14.3. Incremental Compilation

Gradle can compile incrementally by recompiling only affected sources. This mechanism relies on input/output relationships and change analysis. If a custom task modifies sources out-of-band or a generator fails to declare inputs/outputs accurately, incremental compilation may not reflect all changes.

When suspecting stale output, run `clean` to check whether a clean build produces a different result. However, `clean` is not a long-term fix for a task with incorrect input/output declarations.

### 14.4. File Line Endings and Byte Order Marks

Line endings (`LF` or `CRLF`) are not encodings, yet they can affect scripts, parsers, or text-processing tools. A BOM (Byte Order Mark) is a leading byte sequence that can indicate encoding or byte order; not all compilers/plugins handle BOMs identically.

Standardize line endings with `.gitattributes` if the repository needs it, and check for BOMs when a text file is not parsed as expected. Do not manually alter leading file bytes without first determining the format and the tool reading the file.

### 14.5. Compiler Version and Reproducible Output

The same source and same release level do not necessarily produce byte-for-byte identical class files if compiler versions, processors, debug options, or metadata differ. If a project needs checksum comparisons or reproducible artifacts, pin the compiler/toolchain, plugins, processors, and all output-affecting options. Build timestamps or archive metadata can also cause final packages to differ in checksum even with equivalent bytecode.

## 15. Diagnosing Encoding and Compiler Option Issues

| Symptom | Possible cause | Where to check |
|---|---|---|
| Vietnamese characters turn into `?` or garbled characters | Source/resource decoded with wrong charset | Editor encoding, `options.encoding`, Maven source encoding, resource filtering |
| Compiler reports unmappable character | Compiler cannot decode bytes under selected charset | `javac -encoding`, actual file encoding, generated sources |
| Compiles locally but CI has character errors | Different encoding or toolchain | Wrapper, JDK, build config, file encoding in Git |
| Runs on new JDK but older JDK fails on API | Only source/target set without restricting platform APIs | `--release`, toolchain, and runtime baseline |
| Framework cannot read parameter names | Class file lacks parameter metadata | `-parameters`, Maven `<parameters>` |
| Debugger does not show local variables/lines | Debug information disabled or missing | `-g`, Gradle debug options, Maven `<debug>` |
| Build fails when warning policy is enabled | `-Werror` or new warnings from compiler/plugins | `-Xlint`, `-Werror`, compiler version |
| Generated classes differ across machines | Different annotation processor or option versions | Processor path/version, compiler args, generated sources |
| Resources inside JAR have corrupted characters | Resource filtering/copy uses different encoding | Resources Plugin, `filteringCharset`, runtime loader |
| Tests fail only on one machine | Different default charset, locale, timezone, or file system | JDK, file-reading APIs, environment, and test data |

### 15.1. Checking File Bytes and Charset

When an editor displays text incorrectly, confirm the actual file encoding using the editor's status/encoding indicator or a byte-inspection tool. Do not batch-convert file encodings solely because characters appear garbled; the editor might simply be misdecoding an already valid file.

In Java, read a file with a known charset and print code points when needed:

```java
String text = Files.readString(path, StandardCharsets.UTF_8);
text.codePoints().forEach(codePoint ->
        System.out.printf("U+%04X%n", codePoint));
```

This helps distinguish the actual Unicode characters in a string from how the terminal displays them.

### 15.2. Verifying the Compiler Command Line

When Gradle/Maven invokes the compiler, enable sufficient logging or inspect the task's compiler options to confirm `-encoding`, `--release`, processor path, and the arguments actually passed. Do not look only at the build file: plugins or convention plugins may add or override options.

In Gradle, you can print task configuration in a diagnostic task or view compile logs at an appropriate verbosity level. With Maven, use `mvn -X` when needing to inspect plugin configuration and command lines; note that debug logs may contain paths or sensitive environment details.

### 15.3. Comparing Artifacts After a Clean Build

If suspecting incremental outputs or caching, run a clean build using the same toolchain and compare classes/resources in the JAR. You can use `jar tf` to list archive contents and extract resource files to inspect bytes. If comparing checksums, ensure identical compiler, plugin, processor, debug settings, and output metadata.

## 16. Project Configuration Principles

- Choose UTF-8 for sources and text resources unless formats/systems require another charset.
- Declare encoding explicitly in Gradle/Maven; do not rely on the machine's default charset.
- Use file read/write APIs with an explicit charset.
- Separate source encoding, resource encoding, and runtime data encoding.
- Use `--release` or equivalent configuration to control target language, bytecode, and APIs.
- Pin JDK toolchain, build plugin, and annotation processor versions.
- Enable compiler options only when you understand their impact on bytecode, metadata, or build outcomes.
- Configure IDEs to sync encoding/language levels and use the project's build tool to verify builds.
- Run the same Wrapper and build commands across terminal, IDE, and CI.
- Inspect actual outputs whenever changing encoding, release, or compiler options.

Encoding and compiler options are part of the build inputs. Encoding governs how sources/resources are decoded and processed; release level governs which Java language, bytecode, and APIs are permitted; options such as `-parameters`, debug info, lint, and annotation processing can alter metadata, outputs, or success conditions. When these settings are declared explicitly and applied consistently across all environments, a project reduces character corruption, avoids accidentally using APIs beyond its runtime baseline, and produces more reproducible artifacts.
