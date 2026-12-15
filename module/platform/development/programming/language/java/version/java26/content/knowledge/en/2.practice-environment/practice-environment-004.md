# Separating Java 26 Configuration from Java 27 Preview Examples

This hands-on guide sets up two independent Java environments: one for running stable Java 26 examples and one dedicated to code using Java 27 preview features. The goal is to ensure that the JDK used for compiling, running trials, testing, and IDE configuration always matches the requirements of each example.

In the Java 26 module, topics may include HTTP/3 in the HTTP Client API, pattern matching, structured concurrency, the Vector API, security APIs, and JVM optimizations. These topics do not share the same release status. For example, HTTP/3 is a final feature in JDK 26; Primitive Types in Patterns, instanceof, and switch and Structured Concurrency remain preview in JDK 26; and the Vector API is incubator. Therefore, you must check the status of each JEP before choosing compiler flags.

## 1. Distinguishing JDK Versions and Feature Status

As of 27/11/2026:

| Version | Release Status | Role in This Guide |
|---|---|---|
| JDK 25 | LTS, released 09/2025 | Current LTS option when an application needs a long-term platform and does not depend on features introduced in Java 26 or later |
| JDK 26 | Feature release, GA on 17/03/2026; non-LTS | Used to reproduce and test functionality introduced in Java 26 |
| JDK 27 | Feature release, GA on 15/09/2026; non-LTS | Used for examples requiring preview APIs or language features of JDK 27 |

JDK 27 is already a GA release. The phrase "Java 27 preview" in this document refers to features marked preview inside JDK 27; it does not mean JDK 27 as a whole is a preview or Early Access build.

Examples of feature status in JDK 26:

| Feature | Status in JDK 26 | Environment Preparation |
|---|---|---|
| HTTP/3 for the HTTP Client API (JEP 517) | Final | Use JDK 26; `--enable-preview` is not needed solely for using HTTP/3 |
| Primitive Types in Patterns, instanceof, and switch (JEP 530) | Fourth Preview | Use JDK 26 to compile and run, with preview enabled in both steps |
| Structured Concurrency (JEP 525) | Sixth Preview | Use JDK 26 and enable preview at both compile time and runtime |
| Vector API (JEP 529) | Eleventh Incubator | Use JDK 26 and configure the corresponding incubator module; `--enable-preview` does not replace `--add-modules` |
| PEM Encodings of Cryptographic Objects (JEP 524) | Second Preview | Use exact JDK 26 and enable preview at both compile time and runtime |

A feature's status can change between JDK releases. Do not assume that a feature that was preview in JDK 26 keeps the same status, syntax, or API in JDK 27. Check the JEPs and release notes for the exact version you are using.

JDK 26 is a non-LTS release. According to the published JDK lifecycle timeline, the end-of-life milestone for the JDK 26 line is 09/2026; actual update and support policies depend on the JDK vendor. Therefore, you can keep JDK 26 in a learning environment to reproduce examples, but check your vendor's support policy before using it for production systems. If an application needs an LTS baseline, Java 25 is the current LTS line at the time of writing; choose it only when source code does not depend on APIs or syntax introduced in Java 26 or later.

## 2. Installing and Keeping JDKs Separate

Install JDK distributions from trusted vendors, choosing the correct operating system and CPU architecture. You may use Oracle JDK or an OpenJDK distribution approved by your organization. Use a supported update within each JDK line, verify signatures or checksums according to the download instructions, and record the selected vendor and exact version number.

Example directory layout on Windows:

~~~text
C:\Dev\jdks\
  jdk-26\
  jdk-27\
C:\Dev\java-labs\
  java26-stable\
  java27-preview\
~~~

Directory names are examples only. Replace them with your actual installation paths. Do not overwrite JDK 26 with JDK 27, and do not extract two JDKs into the same directory. Each JDK directory must preserve the vendor's installation structure, including `bin`, `lib`, and bundled runtime components.

There is no need to install a separate JRE for modern exercises: the JDK already includes the runtime needed to execute Java programs. What matters is identifying the exact `java` and `javac` used by your terminal, IDE, and build tool.

### Switching JDKs in PowerShell

Open a new terminal for each exercise. To use JDK 26 in the current terminal:

~~~powershell
$env:JAVA_HOME = 'C:\Dev\jdks\jdk-26'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java --version
javac --version
(Get-Command java).Source
(Get-Command javac).Source
~~~

The expected output is that both `java` and `javac` belong to JDK 26. The paths of both commands must lie under the same chosen JDK directory.

When switching to a JDK 27 preview example, use a separate terminal or update the environment variables in the current terminal:

~~~powershell
$env:JAVA_HOME = 'C:\Dev\jdks\jdk-27'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java --version
javac --version
(Get-Command java).Source
(Get-Command javac).Source
~~~

Changes to `$env:` apply only within the current PowerShell process and child processes launched from it. This is a convenient way to switch environments while studying without altering the system-wide default Java configuration. If you open a new terminal, set the environment variables again for that terminal.

On Linux or macOS, you can do the same in the current shell:

~~~bash
export JAVA_HOME=/opt/jdks/jdk-26
export PATH="$JAVA_HOME/bin:$PATH"

java --version
javac --version
command -v java
command -v javac
~~~

Change `jdk-26` to `jdk-27` when running Java 27 preview examples.

### Checking Which JDK Is Actually Being Used

Do not rely solely on the `JAVA_HOME` variable name. A machine may have multiple `java` executables on `PATH`; IDEs and build tools can also use separate JDKs. Check all of the following simultaneously:

- `java --version`: runtime version invoked from the terminal.
- `javac --version`: compiler version invoked from the terminal.
- Paths of `java` and `javac`: confirm they belong to the same JDK.
- `java.home`: actual runtime directory.
- Gradle or Maven JVM: may differ from the JDK toolchain used to compile the project.
- IDE Project SDK and run configuration: must match the exercise requirements.

You can view `java.home` and `java.version` on Windows PowerShell using:

~~~powershell
java -XshowSettings:properties -version 2>&1 |
  Select-String 'java.home|java.version'
~~~

If `java` is JDK 27 while `javac` is JDK 26, or vice versa, fix `PATH` before compiling. Do not continue experimenting until the exact compiler and runtime versions are verified.

## 3. Compiling Stable Java 26 Examples

For Java 26 code that does not use preview or incubator features, choose JDK 26 as the toolchain and use `--release 26` to constrain accessible language features, bytecode, and APIs to Java 26.

Example layout:

~~~text
java26-stable/
  src/
    Main.java
  out/
~~~

In PowerShell, after selecting JDK 26:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 26 -d out src\Main.java
java -cp out Main
~~~

For programs with packages, ensure the source directory path reflects the package and run with the fully qualified class name, such as `java -cp out com.example.Main`.

`--release 26` means something different from merely setting `JAVA_HOME` to JDK 26:

- The toolchain determines the actual JDK/compiler binaries used.
- `--release 26` tells the compiler to target the Java 26 release level, including its corresponding public API set and appropriate bytecode format.
- `--release 26` does not select JDK 26 by itself and does not enable preview features.

If you use JDK 27 to compile stable code with `--release 26`, the compiler can restrict code to Java 26. However, that approach does not allow compiling preview features specific to JDK 26. When a lesson needs to reproduce a specific Java 26 preview or incubator feature, use JDK 26 itself.

## 4. Compiling and Running Java 27 Preview Examples

Preview features must be enabled explicitly. With `javac`, use the JDK 27 compiler, set release to `27`, and add `--enable-preview`:

~~~powershell
javac --enable-preview --release 27 -d out src\PreviewExample.java
~~~

When running, use the JDK 27 runtime and enable the same flag:

~~~powershell
java --enable-preview -cp out PreviewExample
~~~

Both steps require the preview flag. Enabling it in the compiler while omitting it at runtime can still prevent the program from running. Nor can you use JDK 26 to run classes compiled with JDK 27 preview features.

Rules to remember:

1. A release's preview feature must be compiled with the JDK of that release.
2. When compiling, combine `--enable-preview` with `--release` of the same version number, e.g., `--release 27`.
3. When running, use the runtime of the same release and add `--enable-preview`.
4. Preview features may change, remain in preview, or be removed in a subsequent release. Preview code is not a long-term compatibility commitment.
5. Do not ship code depending on preview features into production release artifacts without explicitly accepting the risk of change and having appropriate controls in place.

Do not run JDK 27 `javac` with `--enable-preview --release 26` expecting to enable Java 26 preview features. The preview flag applies only to the release of the JDK running the compiler. If you need to revisit a Java 26 preview feature, switch both compiler and runtime back to JDK 26.

## 5. Separate Configurations in Gradle

For Gradle projects, declare a Java toolchain at the project level. Toolchains help compilation, testing, and execution tasks select the right Java toolkit. `options.release` sets the API and bytecode level the compiler is permitted to use. These two settings solve different problems and can be combined.

You can organize two independent projects inside the same workspace:

~~~text
java-labs/
  settings.gradle.kts
  java26-stable/
    build.gradle.kts
    src/main/java/
  java27-preview/
    build.gradle.kts
    src/main/java/
~~~

Root `settings.gradle.kts` file:

~~~kotlin
rootProject.name = "java-labs"

include("java26-stable", "java27-preview")
~~~

`java26-stable/build.gradle.kts` file:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(26))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(26)
}
~~~

`java27-preview/build.gradle.kts` file:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.compilerArgs.add("--enable-preview")
}

tasks.withType<Test>().configureEach {
    jvmArgs("--enable-preview")
}

tasks.withType<JavaExec>().configureEach {
    jvmArgs("--enable-preview")
}
~~~

In the second configuration, `JavaCompile` applies to both main source code and test source code. `Test` enables preview for the test JVM; `JavaExec` enables preview for application execution tasks. If the project uses custom Java execution tasks or separate plugins, ensure those tasks also pass `--enable-preview` to the runtime.

Do not copy the preview configuration into the stable Java 26 project. If a Java 26 project genuinely uses a JDK 26 preview feature, create a separate configuration with toolchain `26`, `options.release` set to `26`, and `--enable-preview` for both compiler and runtime. If using the Vector API incubator, configure the incubator module for the exact JDK instead of treating it as preview.

The Gradle daemon JVM and the Java toolchain are two separate choices. `JAVA_HOME` or the IDE's Gradle JVM setting determines the JVM running Gradle; `java.toolchain` determines the JDK used by the project's Java tasks. Check the Gradle wrapper version and Gradle's compatibility matrix before running Gradle on a new JDK. You can inspect Gradle's JVM with:

~~~powershell
.\gradlew.bat --version
~~~

If the Gradle daemon runs on JDK 25 while the project toolchain uses JDK 27, that can be valid when the Gradle version supports that setup. Do not conclude the project compiles with JDK 25 just from Gradle's JVM line; inspect the toolchain actually selected by the compile task.

## 6. IDE and CI Configuration

In your IDE, check each of the following items separately:

- **Project SDK/JDK:** JDK recognized by the IDE for the workspace.
- **Module SDK or module toolchain:** JDK applied to each project or module.
- **Language level:** Java syntax level used by the editor and compiler to analyze code.
- **Build tool JVM:** JDK running Gradle or Maven.
- **Run/Debug configuration:** actual runtime and VM options when launching.
- **Test runner:** runtime and VM options used for tests.

For the stable Java 26 module, choose JDK 26 and do not add `--enable-preview` if the example does not use preview features. For the Java 27 preview module, choose JDK 27, set the language/release level to `27`, and add `--enable-preview` to both compilation and run settings. Some IDEs store per-module run configurations; inspect those settings rather than looking only at the Project SDK.

In CI, declare the required JDK explicitly. Record the vendor, JDK version, architecture, build tool version, and compiler/runtime flags. Use the same toolchain configuration on developer machines and in the pipeline to reduce "works on my machine" failures. If a pipeline runs both kinds of exercises, split the jobs or modules so logs clearly show which task uses JDK 26 and which uses JDK 27.

Do not rely on a single shared `JAVA_HOME` variable to implicitly control all modules. Nor allow a preview test task to accidentally use the default runtime of the developer machine or CI runner.

## 7. Distinguishing Preview from Incubator

These two statuses are not synonymous:

- **Preview** is a language or API feature released for evaluation and feedback; it must be enabled via `--enable-preview` when compiling and running.
- **Incubator** is an API/module under development to gather feedback; it is typically delivered via a module named `jdk.incubator.*` and must be added to the module graph, for example with `--add-modules`.

The Vector API in JDK 26 is an incubator feature, so `--enable-preview` does not make the Vector API module available. When practicing, use the exact JDK containing that module and configure `--add-modules jdk.incubator.vector` in the necessary steps. Packaging and module-path configuration can differ between direct command-line execution and build tools; consult JEP 529 documentation for the exact release.

A preview feature may become final in a later release, remain in preview with changes, or be removed. An incubator API can likewise change its design or module name. Therefore, do not use the labels "preview" and "incubator" interchangeably, and do not infer current status from an old article.

## 8. Troubleshooting Common Errors

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| `invalid source release: 27` | Invoked compiler does not support release 27 | Check `javac --version` and compiler path; switch to JDK 27 |
| Error reporting preview features disabled at compile time | Missing `--enable-preview` or flag not passed to compile task | Check the actual compiler command; add the flag and match `--release` to the JDK version |
| Error reporting preview features disabled at runtime | Runtime did not receive `--enable-preview` | Add the flag to VM options of the app, test runner, or `JavaExec` task |
| Error reporting preview is supported only for the current release | `--release` does not match the JDK version running the compiler | Use the JDK of the right release and pass the same version number to `--release` |
| `UnsupportedClassVersionError` | Runtime is older than the compiled class bytecode level | Run with a sufficiently new JDK or recompile with the appropriate release |
| Cannot find `jdk.incubator.vector` | Not using a JDK with that module or module not added | Check the JDK and add `--add-modules jdk.incubator.vector` |
| Terminal uses right JDK but IDE runs wrong one | IDE, Gradle daemon, or test runner has its own JDK setting | Check Project SDK, module SDK, Gradle JVM, and Run/Debug configuration |
| Works locally but fails in CI | Pipeline lacks the JDK/toolchain or runtime flags | Log JDK and build tool clearly; align compiler and runtime configurations |

When troubleshooting, record both the exact compile command and the exact run command. Merely stating "JDK 27 is installed" is insufficient to identify which distribution the compiler, runtime, or build tool is actually using.

## 9. Verification Exercise

Perform the following steps in order and record the results in your lesson notes:

1. Install JDK 26 and JDK 27 into two separate directories.
2. Open a new terminal, select JDK 26, and check `java --version`, `javac --version`, and the paths of both commands.
3. Compile a stable Java 26 program with `javac --release 26`, then run it with JDK 26.
4. Select JDK 27 in a different terminal. Confirm both compiler and runtime are JDK 27.
5. Compile a Java 27 preview example with `--enable-preview --release 27`; run it with `java --enable-preview`.
6. Omit the preview flag at runtime to observe the error, then add it back to confirm the fix.
7. Try using the JDK 26 compiler on the Java 27 preview example and explain why the compiler cannot enable another release's preview.
8. If the project uses Gradle, check the Gradle wrapper JVM and each module's toolchain; verify that the test task also passes the preview flag.
9. Note whether the feature under test is final, preview, or incubator and cite the corresponding JEP/release notes.

**Completion Criteria:** able to switch between two JDKs without altering system-wide configuration; able to identify the actual compiler and runtime; able to compile/run a stable Java 26 example; able to compile/run a Java 27 preview example with proper flags; able to explain the differences among toolchain, `--release`, preview, and incubator.

## 10. Official References

- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html) — status of features, changes, and JEPs in JDK 26.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — release information and feature status for JDK 27.
- [Preview Features — Java 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — how to enable preview in the compiler and runtime, and compatibility limits across releases.
- [JDK Releases](https://ops.java/releases/?lang=en) — release schedules, updates, and lifecycle milestones for JDK lines.
- [Gradle Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — configuring toolchains, `--release`, IDEs, and the JVM running Gradle.

When revisiting this lesson at a later date, check the latest release notes and lifecycle schedule. Version numbers, preview/incubator status, and support policies can change after each release.
