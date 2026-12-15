# Organizing Java 7 Examples on a Supported JDK

## 1. Goal and Scope

In the Java 7 module, the version name indicates **when a feature appeared**, not that you must install or run Java 7 to learn that feature. The valuable way to learn today is to use a **JDK still receiving security updates from its vendor**, and practice mechanisms that still exist and remain used in modern Java.

After this lesson, you will be able to:

- Select and verify the JDK used to compile, run, and test examples.
- Organize examples with consistent directory structure, class names, input requirements, and output results.
- Write a standalone program using `try-with-resources` and `java.nio.file`, two capabilities introduced in Java 7 that remain useful.
- Understand the difference between the **compile JDK**, **target Java level**, and **runtime JDK**, avoiding examples that work on the author's machine but fail in other environments.
- Use `javac`/`java` commands or Gradle's Java toolchain to reproduce runs verifiably.

**Choice for this practice lesson:** JDK **21 LTS** with compilation level `--release 21`. As of November 2026, JDK 25 is a newer LTS release; JDK 21 remains an LTS branch. Whether an installation remains supported depends on the **distributor, operating system, and update schedule**: check the vendor's policy, apply current patches, and upgrade according to project policy. There is no need to set up an old Java 7 environment for this lesson.

## 2. Verify the Environment Before Running

Install a **JDK**, not just a runtime, from a trusted distributor still providing patches. Open a new terminal and check:

~~~sh
java --version
javac --version
~~~

Both commands must succeed; the selected version must match the example's compilation level. To identify which executables are on `PATH`:

~~~powershell
# Windows PowerShell
where.exe java
where.exe javac
~~~

~~~sh
# Linux/macOS
command -v java
command -v javac
~~~

If multiple JDKs are installed, check both the IDE's JDK configuration and the Gradle toolchain; do not assume the IDE, terminal, and Gradle definitely use the same JDK simply because one `java --version` command succeeded. `JAVA_HOME` and `PATH` must also point to the intended installation if tools rely on them. Whenever changing JDKs or patch levels, re-run examples and tests.

Distinguish three concepts:

| Component | Role | Example in this lesson |
| --- | --- | --- |
| Compile JDK | Provides `javac` and development tools | Currently patched JDK 21 |
| Target Java level (`--release`) | Constrains syntax, standard APIs, and compiled bytecode version | 21 |
| Runtime JDK | Executes the compiled program | Compatible JDK 21 |

You can use a newer JDK to compile with `--release 21` if the compiler supports that level. Conversely, a program compiled for Java 21 cannot automatically run on a Java 17 runtime. Nor does `--release` replace testing on the actual runtime, especially when external libraries, native code, or OS differences are involved.

## 3. Organizing an Example as a Standalone Learning Unit

Minimal layout for this lesson:

~~~text
jdk-examples/
├── README.md
└── src/
    └── main/
        └── java/
            └── demo/
                └── JdkSupportExample.java
~~~

When a project needs automated tests, you can add `src/test/java/demo/`; when using Gradle, add `build.gradle` and the project-managed Gradle Wrapper. The `out/` directory from manual compilation commands is a build artifact, not source code to commit to Git.

Long-term organization rules:

1. **Each example has one clear objective.** Class name, package, and filename match; do not cram multiple unrelated scenarios into one large `main`.
2. **Include reproducible commands and expected stdout.** Explicitly state the JDK version/`--release` level and the working directory from which to run.
3. **Controlled and safe inputs.** Prefer fixed strings, sample data, or temporary files; do not require accounts, secrets, network services, or absolute paths from the author's machine.
4. **Separate core concepts from modern conveniences.** If illustrating a capability from Java 7, state clearly which part is the core feature and which part is a newer API used to keep the example concise.
5. **Clean up resources and keep runs repeatable.** Close streams, release temporary files, and avoid depending on execution order across other examples.

## 4. Complete Java Example: File Operations and Auto-Closing Resources

Create `src/main/java/demo/JdkSupportExample.java` with the following contents:

~~~java
package demo;

import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class JdkSupportExample {
    private JdkSupportExample() {
    }

    public static void main(String[] args) throws IOException {
        Path tempFile = Files.createTempFile("java7-lesson-", ".txt");

        try {
            Files.writeString(tempFile, "first\nsecond\n", StandardCharsets.UTF_8);

            try (BufferedReader reader =
                         Files.newBufferedReader(tempFile, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    System.out.println(line);
                }
            }
        } finally {
            Files.deleteIfExists(tempFile);
        }
    }
}
~~~

From the `jdk-examples/` directory, compile and run using a JDK supporting `--release 21`:

~~~sh
javac --release 21 -encoding UTF-8 -d out src/main/java/demo/JdkSupportExample.java
java -cp out demo.JdkSupportExample
~~~

The `javac` and `java` commands above also work in PowerShell if the JDK is already on `PATH`. The expected stdout, in exact order and without printing the temp file path, is:

~~~text
first
second
~~~

**Execution flow explanation:**

1. `Files.createTempFile` creates a file in the OS-managed temporary area and returns a `Path`; the program does not need to know the exact temp directory.
2. `Files.writeString` writes data using `UTF-8`. This is a modern API (introduced in Java 11), used intentionally because the lesson runs on a supported JDK; **do not misattribute this API to Java 7**.
3. `Files.newBufferedReader` opens a reader with an explicit charset. `try-with-resources` guarantees `reader.close()` is called upon exiting the `try` block, even if reading throws an error. Both NIO.2 and `try-with-resources` are capabilities introduced in Java 7 and still used today.
4. The loop prints each line until `null` (end of file). `finally` deletes the temp file after the reader is closed; `deleteIfExists` avoids failing merely because the file is gone. If an I/O operation fails, `IOException` is propagated to the caller instead of being swallowed.
5. The program has no dependency on the network, time zones, third-party libraries, or personal paths. The temp filename may vary across runs, but stdout stays identical.

**Key point to understand:** `try-with-resources` manages the lifecycle of `AutoCloseable` objects, whereas `finally` in the example manages the lifecycle of the **temporary file on the system**. Closing a stream does not automatically delete the file. When multiple resources appear in the same `try-with-resources`, Java closes them in reverse order of declaration.

## 5. Moving from a Single File to a Gradle Project

With multiple examples, tests, or dependencies, manage the JDK via a **Java toolchain** so team members build with the same Java version. Example standalone `build.gradle` configuration (Groovy DSL):

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'demo.JdkSupportExample'
}
~~~

Place Java source files in the same `src/main/java/demo/` structure as above. With the Gradle Wrapper configured by the project at a JDK 21–compatible version:

~~~sh
# Linux/macOS
./gradlew run
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat run
~~~

The toolchain selects the compiler/JDK required by the project; `options.release` constrains the Java version of the compiled code. They solve **two different tasks**. Some environments require configuring a JDK provisioning source for Gradle toolchains if the requested JDK is not locally available. Using the project's wrapper unifies the Gradle version, though you still must verify that the Gradle version supports the JDK in use.

In a multi-lesson project, each program can be a separate `main` class. Point `application.mainClass` to the lesson you want to run, or create dedicated run tasks per example; do not force multiple `main` classes to run together and do not let program logic depend on lesson order.

## 6. Checking Compatibility and Avoiding Common Mistakes

| Situation | Appropriate modern approach |
| --- | --- |
| Wanting to illustrate a feature introduced in Java 7 | Name that feature clearly, run on a patched JDK; use other modern APIs when they only serve a supporting role |
| Terminal works but IDE/Gradle fails | Compare the JDKs of terminal, IDE, and toolchain; check `--release` as well |
| Compiles successfully, runtime throws `UnsupportedClassVersionError` | Check bytecode/runtime JDK versions; use a compatible runtime or pick the required compilation level |
| Using a newer API while lowering `--release` | The compiler must report an error; replace the API with one supported at the target level or intentionally raise the target level |
| File shows garbled characters | Use an explicit charset, UTF-8 source encoding, and check terminal encoding |
| Temp file remains or is locked | Close resources with `try-with-resources`; only delete files created by the program and clean up after closing |
| Example runs only on the author's machine | Remove absolute paths, secrets, and current-directory assumptions; document exact run commands |

Java 7 components that **remain useful** to learn on modern JDKs include `try-with-resources`, NIO.2 (`Path`, `Files`), `multi-catch`, and generic diamond syntax (`<>`). Select them only when they serve the lesson's goal; do not resurrect legacy JVM settings, internal APIs, or obsolete techniques merely to make an example resemble an old release environment.

## 7. Checklist for Each Example Before Adding to the Lesson Set

- [ ] The lesson objective and target Java version are clearly stated.
- [ ] The JDK receives vendor updates; `java` and `javac`/Gradle toolchain are verified.
- [ ] Package, filename, and `public` class match; build and run commands start from the documented directory.
- [ ] Code uses APIs supported at the chosen `--release` level; no reliance on internal APIs.
- [ ] Re-running produces the exact stdout or test results described in the README; I/O resources are closed.
- [ ] No credentials, network hosts, personal files, or effects on real data are required.
- [ ] If the example uses APIs newer than Java 7, they are clearly annotated to avoid origin confusion.
- [ ] The supported JDK version can be updated per project policy while preserving learning goals and repeatable tests.

**Official documentation to verify when updating lessons:**

- Oracle Java SE Support Roadmap: https://www.oracle.com/java/technologies/java-se-support-roadmap.html
- `javac --release` option (JDK 21): https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html
- Gradle Java toolchains: https://docs.gradle.org/current/userguide/toolchains.html

Check the support schedule of your **specific JDK vendor** before choosing or upgrading a version; training materials should not hardcode a version number as a perpetual support guarantee.