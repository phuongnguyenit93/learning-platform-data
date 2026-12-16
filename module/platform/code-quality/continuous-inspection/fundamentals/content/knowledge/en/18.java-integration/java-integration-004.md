# Configuring Appropriate JDK Versions, Language Levels, and Encoding

Java code quality analysis is trustworthy only when the build environment and the scanner interpret code under the same technical contract. If a developer compiles with a newer JDK while CI uses an older JDK, syntax may work locally yet fail in the pipeline. If the compiler emits bytecode for a Java version different from the deployment runtime version, the application may fail to start. If source code or reports are read with inconsistent encodings, Vietnamese characters and special strings can become corrupted even though program logic has not changed.

When integrating Java into continuous inspection, it is necessary to separately specify the JDK version used to run tools, the compiler version used for compilation, the Java language level permitted by the project, and the encoding of sources, resources, and reports. These values should be explicitly declared in the build, IDE, and CI so every analysis run is reproducible.

## Distinguishing JDK, Runtime, and Language Level

Concepts are often collapsed into a single "Java version" field, yet they answer different questions:

| Concept | Meaning | Example Question |
|---|---|---|
| **JDK used to run the build tool** | The JDK/JVM that launches Maven, Gradle, or a plugin. | Which JDK does Maven/Gradle need to run on? |
| **JDK toolchain/compiler** | The JDK providing `javac` and tools used to compile the project. | Which compiler version compiles the source? |
| **Language level** | The set of Java syntax constructs permitted. | Can records, pattern matching, or newer syntax be used? |
| **Platform API level** | The Java platform APIs that code is permitted to reference. | Can the application call APIs introduced only in a newer JDK? |
| **Target bytecode** | The class file version emitted by the compiler. | What is the minimum JVM that can load this bytecode? |
| **JDK/runtime running the app and tests** | The JVM executing the application, tests, or integration tests. | Which runtime do deployment and testing environments use? |
| **JDK/runtime running the scanner** | The JVM required to launch the scanner or analyzer. | Does the scanner version have a separate runtime requirement? |

A project can use a newer JDK to run the build tool while still compiling the application for an older Java version. For example, the build might run on JDK 21 while emitting bytecode and using only Java 17 APIs. This is a valid choice if the build tool, plugins, and testing process support that configuration.

Do not simply inspect `java -version` and conclude that the compiler, test runtime, and scanner all use the same version. Each component can be selected separately.

## Choosing a JDK Version According to Product Lifecycle

The JDK version should be chosen based on the runtime versions supported by the system, security update policies, libraries, frameworks, and build tools. Questions to align on include:

- What is the minimum Java version the application must support?
- Which JDK does production currently run, and what is the upgrade plan?
- Do frameworks, libraries, Maven/Gradle plugins, and scanners support the planned JDK?
- Which new language features does the team need, and do the benefits justify upgrade costs?
- Which vendor distributes the JDK, and through what process are security updates received?
- Can CI install or access the exact JDK reliably?

Choose a long-term supported target version and document it clearly in project documentation. Do not treat "whatever latest JDK happens to be installed on the machine" as an implicit standard, because build results will vary across developer machines and CI images.

### Distinguishing the Build JDK from the Application Runtime JDK

The JDK provides the compiler and development tools. The Java runtime used to run the application can be a JDK or a runtime image suited to the packaging approach. What matters is that the deployment runtime supports the bytecode and APIs used by the application.

For example, if the application is compiled targeting Java 17, the runtime environment must be compatible with Java 17 class files and APIs. Running that application on an older runtime can cause errors such as `UnsupportedClassVersionError` or missing API errors.

Build tools also have their own requirements. A Gradle or plugin version may require a newer JDK to run even while the project targets an older Java version. When upgrading the JDK for the build tool, check compatibility across the wrapper, plugins, compiler, and deployment runtime rather than changing all versions simultaneously.

## Configuring Language Level, API Level, and Bytecode

When compiling Java, three aspects must be clearly understood:

- **Source/language level:** restricts the Java syntax accepted by the compiler.
- **Target bytecode:** determines the output class file version.
- **Platform API level:** determines which Java platform APIs may be used.

On JDK 9 and above, the `javac --release` option is usually the right choice to declare the target Java version because it combines restrictions on language syntax, bytecode, and APIs for the chosen version. Setting only `-source` and `-target` allows the compiler to still see APIs of the running JDK; code can compile successfully yet call APIs that do not exist on older runtimes.

For example, compiling with `--release 17` means code uses syntax and APIs compatible with Java 17 and emits matching bytecode. This differs from setting only `-target 17` on a newer JDK without controlling referenced APIs.

For legacy projects on JDKs prior to Java 9, `--release` is unavailable. In that case, the team must configure corresponding source/target flags and ensure the compiler runs against the right APIs, or use a compatible toolchain/compiler to avoid accidentally referencing newer APIs.

### Avoiding Syntax Newer Than Declared by the Project

If a project declares Java 17 support yet a file uses syntax available only in Java 21, CI must catch it immediately at compilation. Do not rely solely on the JDK on a developer's machine or the IDE's language level setting.

IDEs can select their own JDK or language level. Synchronize project configuration with the build tool and let CI enforce the same contract. The IDE helps catch errors early, while the CI build confirms the configuration is enforced in the shared workflow.

## Configuring Java Toolchains for Stable Compiler Selection

Java toolchains let the build tool select a specific JDK for compilation or testing tasks instead of relying completely on the build host's `JAVA_HOME`. This is a useful way to keep the compiler consistent between developer machines and CI.

Toolchains do not solve every difference on their own. You must verify that the appropriate JDK is available or provisioned properly, and that plugins/build tasks actually use that toolchain. Some custom tasks may still invoke `java` from PATH if not explicitly configured.

### Maven Configuration Example

With Maven, target version and encoding can be declared in `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is an illustrative configuration using Maven Compiler Plugin 3.13.0; projects must verify compatibility with Maven/JDK and may upgrade or pin a different version according to their support matrix. If an older plugin version is used, properties might not be applied as expected. Inspect the effective POM or compiler logs to confirm actual configuration.

If Maven needs to pick a specific JDK when a machine has multiple JDKs, the Maven Toolchains Plugin can be used with per-environment toolchain configuration. Developer and CI toolchain files should point to the exact JDK version; do not commit machine-specific absolute paths into the repository.

### Gradle Configuration Example

With Gradle, declaring a toolchain and release in the build script selects a compiler of a deterministic version:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}
```

This is a Kotlin DSL example. With Groovy DSL, the corresponding syntax differs slightly. Use the Gradle wrapper and a Gradle version that supports the chosen toolchain/configuration APIs. If the build has multiple source sets or custom compilation tasks, verify whether they receive the same compiler options.

### Verifying Configuration Actually Takes Effect

Declaring values in the build file is not enough. Check the following:

- Does the build tool pick up the expected toolchain?
- Is the invoked compiler the expected version?
- Do compiler arguments include `--release` or the expected source/target configuration?
- Do test compilation tasks use the same language/API level?
- Do plugins or custom tasks bypass shared configuration?
- Does CI have the right JDK installed or is it allowed to download the toolchain?

With Maven, inspect `mvn -version`, the effective POM, and compiler logs. With Gradle, inspect `./gradlew -version`, toolchain info, and compile task logs. Do not infer solely from configuration file contents; verify actual build output.

## Source Code Encoding

Encoding determines how bytes in a file are interpreted as characters. If a source file is saved as UTF-8 while the compiler reads it with another encoding, non-ASCII characters can fail or turn into wrong characters.

Java sources should generally be standardized to UTF-8 for new repositories and projects that can migrate safely. Declare it explicitly instead of depending on the default encoding of the OS or JDK. This is especially important for comments, string literals, display names, and Vietnamese text data.

Encoding can be specified when invoking the compiler directly:

```bash
javac -encoding UTF-8 --release 17 -d build/classes src/main/java/example/App.java
```

With Maven, use `project.build.sourceEncoding` and the compiler plugin as shown earlier. With Gradle, set `options.encoding` on `JavaCompile` tasks. Values must match the actual file encoding.

### Do Not Rely on the Machine's Default Encoding

Prior to JDK 18, the JVM's default charset typically depended on the environment and operating system. Since JDK 18, UTF-8 has been standardized as the default charset under JEP 400, except in special configurations or environments. Even so, do not rely on the default charset for critical data.

Specify encoding explicitly when reading/writing files and compiling. Example:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(outputPath, content, StandardCharsets.UTF_8);
```

API overloads taking an explicit charset keep behavior consistent across developer machines, CI, and production. Avoid `Charset.defaultCharset()` for files with a known encoding contract.

## Encoding of Resources and Configuration Files

Source code is not the only file type requiring encoding. Java projects may read properties, XML, JSON, YAML, CSV, templates, SQL files, scripts, and resources packaged inside JARs. Each tool or API may have its own rules.

One point to note: `Properties.load(InputStream)` interprets data as ISO-8859-1 under its traditional API contract, whereas `Properties.load(Reader)` uses characters already decoded by the Reader. If a properties file is saved as UTF-8 and contains Vietnamese text, you can use `Files.newBufferedReader(path, StandardCharsets.UTF_8)` and pass the Reader to `load`, or choose a mechanism suited to the project's runtime and format.

Example:

```java
Properties properties = new Properties();
try (Reader reader = Files.newBufferedReader(
        Path.of("config/messages.properties"), StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

Do not assume all resources honor `project.build.sourceEncoding`. The encoding of compiled files, copied files, filtered files, and runtime-read files may be configured in different steps.

With resource filtering, check the encoding of the placeholder-substitution step. If filtering runs with a different charset, Vietnamese content can be corrupted even though source compilation succeeds. For JSON/XML, follow the encoding and declarations required by the format or protocol in use.

## Synchronizing Encoding Across IDE, Git, and CI

A reliable setup requires consistency from file editing to scanner report consumption:

- **IDE/editor:** set UTF-8 encoding for sources and resources per repository convention; avoid automatic file conversion on open.
- **Repository:** `.editorconfig` can be used to declare charsets and line-ending rules.
- **Build tool:** configure compiler and resource processing explicitly.
- **Tests:** use explicit charsets when reading fixtures or creating temporary files.
- **CI runner:** use deterministic images and JDKs; do not rely on arbitrary runner locales.
- **Scanner/reports:** ensure logs, reports, and source files are read with the right encoding; configure report encoding if supported by the tool.
- **Artifact/runtime:** inspect resource contents after packaging and verify how the application reads them.

Example `.editorconfig`:

```ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true

[*.java]
indent_style = space
indent_size = 4
```

`.editorconfig` helps editors apply conventions when opening/saving files, but does not replace compiler or resource loader configuration. CI still needs to verify the actual encoding of repository files.

## Separating Scanner Runtime from Application Java Version

A Java scanner or analyzer may have a different JDK launch requirement than the Java version targeted by the project. For instance, an analyzer might require a newer runtime to execute while still analyzing a project that emits bytecode for an older Java version.

When integrating a scanner, check separately:

1. The minimum Java version required by the scanner/server/plugin to run.
2. The JDK toolchain used by the project to compile.
3. The bytecode and API version targeted by the project.
4. How the analyzer receives sources, class files, and dependencies for accurate analysis.
5. Compatibility across scanner, analyzer, build plugin, and JDK versions.

Some Java analyzers need compiled bytecode and a classpath for more accurate analysis. If CI runs only the scanner without building the project or providing required bytecode/classpath, the analyzer may warn about missing bytecode or lose accuracy. Follow the scanner's integration guide to build before analysis and supply the proper output directories.

Do not raise the application's target bytecode merely to satisfy the scanner's runtime. Treat the scanner runtime and project configuration as two separate decisions, then verify they are compatible.

## Pinning the Java Environment in CI

CI must use a deterministic environment so the same commit produces consistent build and analysis results. This can be managed via container images by digest, pinned JDK distribution and version, Maven/Gradle wrappers, and plugin versions declared in the build.

Information to record in pipeline logs:

- JDK version and vendor.
- `java -version` and `javac -version`.
- Maven/Gradle and wrapper versions.
- JDK toolchain selected for compile/test.
- Compiler release/language level and encoding.
- Scanner, analyzer, and plugin versions.
- Locale/timezone if they affect tools or tests.
- Commit SHA, source scope, and artifacts/reports used.

Example environment verification commands:

```bash
java -version
javac -version
mvn -version
./mvnw -version
./gradlew -version
```

Run only the commands relevant to the project's build tool. `mvn -version` and `./gradlew -version` show the JVM running the build tool; the compiler toolchain may differ and should be verified separately via task logs or toolchain configuration.

### Avoiding Implicit JDK Changes Across Runners

If CI uses floating image tags such as `latest`, a later run may receive a different JDK without any configuration commit changing. This introduces compiler, plugin, or default charset differences. Pin image/versions according to update policy and upgrade proactively via reviewed PRs.

When multiple runtimes must be tested, use an explicit build matrix. For example, compile once for the target release and run tests on supported runtimes, or compile/test separately per JDK if the project truly supports multiple configurations. Do not let a matrix unintentionally alter the release target.

## Common Symptoms and Diagnostics

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `invalid source release` or compiler does not support release | Active JDK/compiler is too old for the configured release. | Check `javac -version`, toolchain, and compiler plugin. |
| `UnsupportedClassVersionError` | Bytecode is newer than the runtime running the app or tests. | Check class file target and `java -version` of the actual runtime. |
| Compiles locally yet CI reports unsupported syntax | IDE and CI use different language levels/JDKs. | Compare toolchains, compiler args, and build wrapper. |
| Vietnamese characters become `?` or mojibake | File read with a different encoding than saved, or resources filtered wrongly. | Check byte/file encoding, compiler `-encoding`, resource processing, and file-reading APIs. |
| `unmappable character` or `malformed input` | Selected charset cannot decode file contents. | Verify actual encoding and compiler/reader configuration. |
| Scanner misses class files or reports missing bytecode | Build did not run, wrong output path, or missing classpath. | Check build-analysis order and output paths. |
| Scanner fails to start on current JDK | Scanner runtime incompatible with runner JDK. | Check scanner runtime requirements and separate scanner JDK from project toolchain. |
| Tests pass locally yet fail in CI with resources | Locale, charset, timezone, or file path differences. | Log environment and use explicit charsets/paths in tests. |

When investigating, change one factor at a time and rerun on the same commit. Upgrading the JDK, compiler plugin, scanner, and encoding simultaneously makes it very hard to identify which change caused an error.

## Setup and Verification Procedure

Teams can follow this procedure when onboarding a Java project into a continuous inspection pipeline:

1. **Identify target runtime:** document the minimum production Java version and supported runtimes.
2. **Choose build JDK:** select a distribution/version compatible with the build tool, plugins, and update policy.
3. **Choose compiler toolchain:** configure a specific compiler JDK so builds are reproducible.
4. **Lock language/API/bytecode level:** prefer `--release` when supported by the JDK; verify the lowest runtime can run the output.
5. **Lock encoding:** standardize on UTF-8 for suitable sources/resources while identifying formats with special rules.
6. **Synchronize IDE and CI:** update project settings, build wrapper, toolchain, and runner image.
7. **Verify scanner:** confirm scanner runtime, analyzer, class files, and required classpath.
8. **Run clean build and tests:** execute from a clean workspace, inspecting compile/test and packaged resource contents.
9. **Verify analysis:** confirm the scanner reads the right sources, bytecode, SCM, and coverage reports.
10. **Document configuration:** store JDK version, compiler release, encoding, plugins, and update procedures in the repository.

If a project has modules using different Java versions, declare them per module or source set and ensure inter-module dependencies are compatible. Do not enforce a single language level by forcing legacy modules to upgrade before verifying runtimes and libraries.

## Example: JDK and Encoding Mismatch Bug in CI

A team developed a Java service locally on JDK 21 while production ran JDK 17. The build file declared only `target=17`, without restricting APIs. A developer accidentally called an API introduced only in JDK 21. The local build succeeded, yet the application failed when running in production.

At the same time, a resource file containing Vietnamese messages was saved as UTF-8, while the properties-loading step used `Properties.load(InputStream)`. The contents were decoded as ISO-8859-1, so messages displayed incorrectly.

The team fixed the configuration for the two independent issues:

- Used the selected compiler toolchain and `--release 17` to restrict syntax, bytecode, and permitted APIs.
- Set source/resource encoding explicitly; read UTF-8 properties using a Reader created with `StandardCharsets.UTF_8` where required by the application's format and runtime.
- Logged the JDK of the build tool, compiler, and test runtime in CI.
- Added tests verifying Vietnamese resource contents after packaging.
- Ran the scanner after the build and confirmed the analyzer received the right class files.

As a result, the same commit compiled under the Java 17 contract, resources were decoded with the chosen encoding, and quality analysis relied on bytecode from the exact snapshot. The fix not only turned the pipeline green, but eliminated the root causes of divergence between development and deployment environments.

## Pre-Enablement Checklist for Java Quality Gates

- [ ] JDK version and vendor used for the build are defined.
- [ ] JDK toolchain/compiler is explicitly configured, not implicitly dependent on PATH.
- [ ] Minimum production runtime and supported runtimes are documented.
- [ ] Language level, API level, and bytecode target are compatible with one another.
- [ ] `--release` is used where appropriate, or equivalent measures for legacy projects.
- [ ] Maven/Gradle wrapper and compiler plugin are pinned to verified versions.
- [ ] Source code encoding is explicitly declared, usually UTF-8.
- [ ] Encoding of resources, properties, reports, and test fixtures is checked against actual APIs.
- [ ] IDE, build tool, and CI share the same project conventions.
- [ ] Scanner runtime is separated from the application compiler JDK.
- [ ] Build supplies class files and classpath if required by the analyzer.
- [ ] CI records version, release, encoding, commit, and toolchain info.
- [ ] Clean build/test and resource contents are verified on the runner.
- [ ] Changes to JDK or encoding are reviewed and tested on the same commit before broad rollout.

Configuring appropriate JDK versions, language levels, and encodings ensures every environment interprets the same source code and produces consistent analysis results. Separate the runtimes of the build tool, compiler, application, and scanner; declare language/API/bytecode targets explicitly; standardize source and resource encodings; and pin the CI environment. When these values are verified on the exact commit and recorded in the build, the pipeline catches compatibility issues early, avoids data discrepancies, and provides trustworthy evidence for the Quality Gate.
