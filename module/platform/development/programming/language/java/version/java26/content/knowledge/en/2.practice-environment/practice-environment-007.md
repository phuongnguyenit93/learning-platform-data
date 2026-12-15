# Organizing Examples, Resources, Sample Data, and Run Commands

A Java hands-on lesson is truly useful only when learners can open the project, understand what the example needs, run it with the right JDK, and obtain verifiable results. If a program depends on private paths on the author's machine, missing data, or undocumented IDE settings, learners are far more likely to hit environment errors instead of learning the Java topic.

In the Java 26 module, examples may also use final features, preview features, or incubator APIs. Therefore, each example should state its JDK version, feature status, modules, and required runtime flags. Good project structure ensures examples can be re-run, tested, and upgraded when the JDK changes.

## Learning Objectives

After this lesson, you will be able to:

- Organize source code, application resources, sample data, and test data according to current Java conventions.
- Choose the appropriate way to read resources whether data resides on the classpath or is supplied by the user via a path.
- Prepare small, safe, deterministic sample data so others can reproduce runs.
- Document each example's JDK, preview/incubator status, dependencies, and run commands.
- Use Maven Wrapper or Gradle Wrapper so build and test commands remain consistent between local machines and CI.

## 1. Principles for Organizing a Set of Examples

Every example should answer five questions before the learner runs it:

1. **What does the example demonstrate?** State a concise goal, inputs, outputs, and the source files to read.
2. **What environment is needed?** List the minimum JDK version, compilation JDK, build tool version, and required dependencies.
3. **What is the Java feature status?** Distinguish final APIs from preview features and incubator APIs; list required flags or modules if any.
4. **Where does the data come from?** Specify whether it is a bundled application resource, a test fixture, or an external file supplied by the user.
5. **How do you run and verify the output?** Provide copyable commands, expected output, and how to run tests.

Keep examples small and focused on a single technical goal. If an example requires an external service, credentials, large datasets, or complex setup, separate environment preparation into its own guide and provide a local sample run path where possible. Never require learners to edit source code just to replace hardcoded paths from the author's machine.

## 2. Source Code and Resource Layout

Both Maven and Gradle support standard Java directory conventions. A simple practice project can use the following layout:

```text
java26-practice/
├── README.md
├── .gitignore
├── pom.xml                 # or build.gradle.kts and settings.gradle.kts
├── mvnw                    # Maven Wrapper, if using Maven
├── mvnw.cmd
├── .mvn/wrapper/
└── src/
    ├── main/
    │   ├── java/
    │   │   └── vn/example/java26/
    │   │       ├── http/
    │   │       ├── pattern/
    │   │       └── concurrency/
    │   └── resources/
    │       ├── data/orders.csv
    │       └── config/example.properties
    └── test/
        ├── java/
        │   └── vn/example/java26/
        └── resources/
            └── fixtures/orders-invalid.csv
```

Key conventions:

- `src/main/java` contains application source code. Package names must match the directory hierarchy beneath this folder.
- `src/main/resources` contains resources packaged with the application, such as default configuration files, JSON, or small illustrative data files.
- `src/test/java` contains automated tests.
- `src/test/resources` contains fixtures used only for testing; they are not packaged as regular application resources.
- Maven's `target/` and Gradle's `build/` are build output directories. Do not place source data or make manual edits inside these directories.

If using one build project for multiple examples, place each example in its own package with its own runnable class and an easily recognizable name. When examples require different dependencies, preview flags, or modules, consider splitting them into subprojects so one example's configuration does not affect another. An example using an incubator API should not force every basic example to add that module when compiling or running.

## 3. Categorizing Resources and Sample Data

Not every file belongs in the same location. Choose the location based on the data's lifecycle:

| Data Category | Appropriate Location | Usage |
|---|---|---|
| Default resources distributed with the application | `src/main/resources` | Read from the classpath; typically read-only data |
| Test fixtures | `src/test/resources` | Loaded directly by tests to verify valid and error cases |
| Input files chosen by the user | Path passed via command-line argument or configuration | Use `Path` and `Files`; validate paths and file read errors |
| Output files generated at runtime | Configured output directory or temporary directory | Never overwrite classpath resources or source files |
| Large or externally sourced datasets | Documented storage location or separate data-prep step | Record source, license, version, and integrity verification steps |

Resources in `src/main/resources` are typically packaged into the JAR. When the application runs from a JAR, a resource may no longer exist as an independent file on the filesystem. Therefore, do not construct a `File` or `Path` by concatenating paths to `src/main/resources`. Read resources via the classpath instead.

Example reading a small CSV file bundled with the application:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public class OrdersExample {
    public static void main(String[] args) throws IOException {
        try (InputStream input = OrdersExample.class
                .getResourceAsStream("/data/orders.csv")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing classpath resource: /data/orders.csv");
            }

            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(input, StandardCharsets.UTF_8))) {
                reader.lines().forEach(System.out::println);
            }
        }
    }
}
```

The leading `/` in the path denotes a location from the classpath root. If you omit `/`, `Class.getResourceAsStream` interprets the path relative to the class's package. Prefer absolute classpath paths in introductory examples to avoid confusion. Always check for missing resources (`null`) and close streams with try-with-resources.

If the file is supplied by the user, use `Path` and `Files` rather than assuming the file resides in the current working directory:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ExternalFileExample {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: ExternalFileExample <input-file>");
        }

        Path input = Path.of(args[0]).toAbsolutePath().normalize();
        if (!Files.isRegularFile(input) || !Files.isReadable(input)) {
            throw new IllegalArgumentException("Input file is not readable: " + input);
        }

        try (BufferedReader reader = Files.newBufferedReader(
                input, StandardCharsets.UTF_8)) {
            reader.lines().forEach(System.out::println);
        }
    }
}
```

This is an example of reading a user-specified file. For applications processing untrusted data, add size limits, format validation, and allowed-directory policies appropriate to the use case. Never put absolute paths from the author's machine into source code or documentation.

## 4. Designing Reproducible Sample Data

Good sample data lets learners focus on the API being studied. Use synthetic data or public data with a clear license; never commit customer data, personal information, tokens, passwords, or copies of internal datasets to the repository.

For CSV, JSON, or text files, the example documentation should describe:

- Encoding, preferring UTF-8 and explicitly noting if a BOM is present.
- Field names, data types, units of measurement, date/time formats, and empty-value rules.
- Delimiters, escaping rules, and whether the file has a header row.
- Sample row count and expected results for learners to cross-check.
- Data source, license, and version if not self-generated.

Keep fixtures small so learners can read them easily and tests run fast. Include data for normal cases, empty input, missing fields, malformed input, and boundary values. Do not rely on filesystem iteration order or element ordering not guaranteed by the API. If an example uses random numbers, fix the seed in the exercise so results are repeatable. If using dates, times, locales, or time zones, declare the exact values used rather than relying on host machine settings.

Distinguish bundled sample data from mutable input files. Classpath resources should be treated as read-only. If an example needs to write output, write to a user-specified directory or temporary directory; never modify files in `src/main/resources` or `src/test/resources`.

## 5. Organizing Tests and Outputs

Tests should run independently without making network calls or relying on files pre-existing on the developer's machine. Place fixtures in `src/test/resources` and load them via the classpath just like application resources. For tests that need to create files, use a temporary directory provided by the test framework, such as JUnit Jupiter's `@TempDir`:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class OutputFileTest {
    @TempDir
    Path tempDir;

    @Test
    void writesResultToTemporaryDirectory() throws IOException {
        Path output = tempDir.resolve("result.txt");
        Files.writeString(output, "completed", StandardCharsets.UTF_8);

        assertTrue(Files.readString(output, StandardCharsets.UTF_8)
                .contains("completed"));
    }
}
```

Never let tests write to a fixed file path inside the repository; doing so easily causes failures during parallel runs or when a prior run leaves behind leftover data. When comparing text output, store small, stable expected outputs in fixtures, or assert key properties rather than comparing volatile values such as timestamps or nondeterministic ordering.

If an example needs to call HTTP endpoints, databases, or external services, separate unit tests from integration tests. Unit tests should use mocked data and run offline. Integration tests should document the required service, configuration, credentials via environment variables, and startup instructions. Do not let default tests silently call live endpoints when learners simply run the basic test command.

## 6. Documenting Metadata and Run Commands for Each Example

At the repository root, `README.md` should provide a table of contents for the examples and common commands to verify the environment. Every example more complex than a single simple class should have its own README using the following template:

```text
Name: HTTP client - sending a GET request
Goal: demonstrate sending a request and handling the response
JDK: 26
Release: 26
API Status: Final API / preview / incubator (pick one)
Preview: none; if yes, note --enable-preview and required JDK
Module: none; if yes, note required module
Dependency: list libraries and versions
Data: src/main/resources/data/request.json
Run command: ./gradlew runHttpExample
Expected output: HTTP status and sample response body
Limitations: note clearly if network access or a test endpoint is required
```

For examples using Java 26 preview features, note clearly that both compilation and execution require preview configuration and JDK 26 itself. A release's preview feature carries no compatibility guarantee with the next release. For incubator APIs like the Vector API, specify the required module, e.g., `jdk.incubator.vector`, and warn about the API's incubator status. Isolate these examples from the default configuration if enabling flags or modules would affect other lessons.

Never write vague instructions such as "run with the latest Java." Learners need to know the exact supported JDK and build tool in use. Whenever updating the JDK, dependencies, or feature status, update the README and run commands at the same time.

## 7. Using Wrappers for Consistent Run Commands

Wrappers pin the project's build tool version and allow others to run builds without installing Maven or Gradle globally. Commit the wrapper files to the repository; do not add them to `.gitignore` or ask learners to pick an arbitrary build tool version.

With Maven Wrapper on Windows:

```powershell
java --version
javac --version
.\mvnw.cmd --version
.\mvnw.cmd clean test
.\mvnw.cmd package
```

On macOS or Linux:

```bash
java --version
javac --version
./mvnw --version
./mvnw clean test
./mvnw package
```

With Gradle Wrapper on Windows:

```powershell
java --version
javac --version
.\gradlew.bat --version
.\gradlew.bat clean test
```

On macOS or Linux:

```bash
java --version
javac --version
./gradlew --version
./gradlew clean test
```

The `test` commands verify source code and tests according to the project configuration. To run a specific example with Gradle, you can register a dedicated `JavaExec` task selecting the main class and runtime classpath:

```kotlin
tasks.register<JavaExec>("runHttpExample") {
    group = "application"
    description = "Runs the HTTP client practice example"
    classpath = sourceSets["main"].runtimeClasspath
    mainClass.set("vn.example.java26.http.HttpClientExample")
}
```

Then run `./gradlew runHttpExample` on macOS/Linux or `.\gradlew.bat runHttpExample` on Windows. The runtime classpath provided by Gradle includes compiled classes, resources, and runtime dependencies. If the example takes arguments, pass them via `--args="..."` and document the argument syntax in the README.

With Maven, you can configure a plugin to run the main class and pin the plugin version in `pom.xml`, then document the corresponding `mvnw` command in the README. Do not use `java -cp target/classes ...` as a general instruction for applications that have dependencies, because that classpath omits runtime libraries. That command is appropriate only for standalone examples with no external dependencies where placing resources on the classpath is clearly specified.

A Wrapper pins the Maven or Gradle version, but does not guarantee the right JDK. Declare a Java toolchain in the build script when you need to pin the compilation JDK, and verify against the official compatibility matrix that the build tool version supports JDK 26. Selecting the JDK that runs Gradle/Maven and selecting the compilation toolchain are two separate configurations that must be verified independently.

## 8. Managing Configuration, Secrets, and Generated Files

Place only non-sensitive default configurations inside `src/main/resources`. For environment-dependent values such as endpoints, tokens, or passwords, read from environment variables or the deployment environment's secret manager. You may provide a `.env.example` with variable names and dummy values, but never commit a `.env` file containing real secrets.

`.gitignore` should exclude regenerable outputs such as `target/`, `build/`, `out/`, `.class` files, logs, and temporary files. Retain source code, fixtures, wrappers, build configuration, and documentation needed to reproduce results. Never ignore the entire `src` directory or wrapper files.

If an example downloads data from the network, record the source URL, data version, download method, and checksum verification steps if available. Avoid making basic lessons depend on an unstable URL or a service that might go offline. When appropriate, store a small licensed fixture so learners can still run the data processing portion offline.

## 9. Checklist Before Sharing an Example

- [ ] README describes the goal, JDK, API status, dependencies, and run commands.
- [ ] Source code sits in clear packages; resources and fixtures are in the appropriate source sets.
- [ ] No absolute paths, credentials, or personal data exist in the repository.
- [ ] Encoding, schema, and expected results of sample data are documented.
- [ ] Classpath resources are read with classpath APIs; external files are read with `Path`/`Files`.
- [ ] Generated files go into an output or temporary directory, never overwriting the source tree.
- [ ] Tests are repeatable and do not require network access unless that is the goal of the exercise.
- [ ] Wrapper and plugin/build tool versions are pinned; JDK toolchain is clearly documented.
- [ ] Preview features or incubator modules are isolated and have matching compile/run commands.
- [ ] Commands in the README have been verified on the declared supported operating systems.

## 10. Hands-On Exercise

You need to prepare a Java 26 example that reads a list of orders from CSV, prints the total order count, and writes the result to a file. Another lesson in the same repository demonstrates the HTTP Client; another experimental example uses a preview feature.

**Requirements:**

1. Create a directory layout separating source code, application resources, tests, and test fixtures.
2. Place a small synthetic CSV in `src/main/resources/data/` and document its schema, encoding, and currency unit.
3. Read the CSV from the classpath using `getResourceAsStream`; do not reference `src/main/resources` directly.
4. Write the output to a user-supplied output path or to a temporary directory in tests.
5. Write tests for both valid and malformed files using dedicated fixtures in `src/test/resources`.
6. Write a README covering required JDK, API status, dependencies, test commands, and run commands on both Windows and macOS/Linux.
7. Propose how to isolate the preview example so the CSV and HTTP Client lessons do not need preview enabled.

**Expected Results:**

- The CSV resource is loaded from the classpath, so the program still reads it when packaged into a JAR.
- Tests use dedicated fixtures, run offline, and do not depend on leftover files from prior runs.
- Output files never overwrite source or resource directories.
- The README enables others to verify the JDK and reproduce the example via the wrapper.
- The preview example has separate metadata and configuration using the preview's exact JDK; final-API examples do not receive extra preview flags.

## References

- [Class — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): API for loading resources via the classpath.
- [Files — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): API for reading and writing files on the filesystem.
- [Standard Directory Layout — Maven](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html): directory conventions for source code, resources, and tests.
- [The Application Plugin — Gradle](https://docs.gradle.org/current/userguide/application_plugin.html) and [Java Plugin — Gradle](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, runtime classpath, and tasks for running Java applications.
- [Gradle Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): selecting the JDK used for compiling and testing.
- [Maven Wrapper](https://maven.apache.org/wrapper/) and [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning build tool versions and running commands via wrappers.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): organizing tests, resources, and temporary directories with JUnit Jupiter.
