# Compiling and Running Preview Features with the Same JDK Version

This lesson belongs to the **JAVA_VERSION_JAVA26** module and focuses on preparing the environment to practice Java 26 improvements across HTTP, pattern matching, structured concurrency, the Vector API, security, and JVM optimizations. The examples below use JDK 26. Before trying a feature, you need to determine whether it is already a final feature, still in preview status, or part of an incubator module; each status has different activation mechanisms and compatibility constraints.

The goal is to ensure that the compiler, runtime, and test tools use the same JDK feature release. This is an important requirement when trying preview features, because bytecode depending on a release's preview features runs only on that exact release.

## 1. Distinguishing Feature Status Before Compiling

| Status | Meaning | How to Enable at Compile Time | How to Enable at Runtime |
|---|---|---|---|
| Final | Specification and API are stable in Java SE or the JDK | Typically use **--release 26** | No preview flag needed |
| Preview | Feature implemented for feedback but may still change or be withdrawn in a later release | **--enable-preview --release 26** using JDK 26 `javac` | **--enable-preview** using JDK 26 `java` |
| Incubator | API resides in a separate experimental module; API contract is not yet guaranteed stable | Add module with **--add-modules** | Add the same module with **--add-modules** |

Java 26 includes the language preview **Primitive Types in Patterns, instanceof, and switch (JEP 530)**. The **StructuredTaskScope** API is also marked preview in the JDK 26 API documentation. Therefore, code using these features must enable preview at both compilation and execution time.

The Vector API resides in the **jdk.incubator.vector** module and remains marked as incubator in the JDK 26 documentation. It must be added to the module graph via **--add-modules jdk.incubator.vector**. This flag does not replace **--enable-preview**, and enabling preview does not automatically enable incubator modules.

Do not infer feature status solely from a topic name or an old article. Check the JEP and API documentation for the exact JDK version you are using. A feature that was preview in an earlier release may have become final, continued in preview with changes, or been removed.

## 2. Confirming Compiler and Runtime Both Use JDK 26

On Windows PowerShell, run:

    java --version
    javac --version
    Get-Command java, javac -All | Select-Object Name, Source
    $env:JAVA_HOME

The expected output is that both **java** and **javac** report version 26.x. Both commands must also point to the same JDK installation directory. Checking the version number alone is not enough if the machine has multiple JDK 26 distributions from different vendors or installations.

**JAVA_HOME** should point to the JDK root directory, and that JDK's **bin** directory must precede other Java paths in **PATH**. You can set this temporarily in the current PowerShell window as follows, replacing the placeholder with the real installation path:

    $env:JAVA_HOME = '<path-to-jdk-26>'
    $env:Path = "$env:JAVA_HOME/bin;$env:Path"
    & (Join-Path $env:JAVA_HOME 'bin/java.exe') --version
    & (Join-Path $env:JAVA_HOME 'bin/javac.exe') --version

On Linux or macOS, use **which -a java javac** to see all discovered executables and check **$JAVA_HOME**. After switching JDKs, open a new terminal or reload your shell configuration to avoid using stale `PATH` values.

Check processes launched by an IDE or build tool separately. The JDK running the IDE, the JDK running Gradle/Maven, the compiler toolchain, the test JVM, and the application JVM can all be different configurations. Seeing the terminal report JDK 26 does not prove all of those processes are using JDK 26.

## 3. Compiling and Running Code Using Only Final Features

For Java 26 code that does not use preview or incubator features, use **--release 26**:

    javac --release 26 -encoding UTF-8 -d out src/Main.java
    java -cp out Main

**--release 26** sets the language rules, target bytecode version, and allowed API set for Java 26 simultaneously. This is the appropriate option when compiling against a specific release. Do not combine **--release** with **--source** or **--target** in the same command.

If the class declares a package, run it using its fully qualified class name. For example, if class **demo.Main** is placed in **src/demo/Main.java**, after compiling into **out**, run it with:

    java -cp out demo.Main

Do not enable preview for the entire project just because one exercise uses a preview feature. Keeping the default configuration for final code helps catch accidental dependencies on unstable APIs early.

## 4. Compiling and Running JDK 26 Preview Features

For code using preview features, add **--enable-preview** both when compiling and when running:

    javac --enable-preview --release 26 -encoding UTF-8 -d out src/PreviewDemo.java
    java --enable-preview -cp out PreviewDemo

Both commands must be executed using JDK 26. The flag at the compilation step allows the compiler to accept preview syntax or APIs of release 26. The flag at the runtime step allows the JVM to load classes that depend on preview features of that release. Omitting either step causes a corresponding compile-time or runtime error.

The following example uses primitive patterns in **instanceof**, part of JEP 530 and in preview status in Java 26:

    public class PreviewDemo {
        public static void main(String[] args) {
            Object value = Integer.valueOf(42);

            if (value instanceof int number) {
                System.out.println("value = " + number);
            }
        }
    }

Save the code to **src/PreviewDemo.java**, then run the two commands above. When the compiler reports that code uses preview language features, treat it as a signal to verify whether the feature is indeed preview and intentionally enabled; do not ignore the warning without reading its message.

Preview APIs follow the same rule of enabling preview on both sides. For instance, **StructuredTaskScope** in JDK 26 is marked preview in the Java API Specification. If an exercise uses this API, compile with `javac` 26 with **--enable-preview** and run with `java` 26 with the same flag.

A class file that depends on Java SE 26 preview features is bound to release 26. You cannot take that class file to another release and expect it to run simply by adding **--enable-preview**. When upgrading to another JDK, recompile with the new release and adapt the code to the corresponding preview version. Do not use old class files in an output directory to conclude that source code is compatible with a new JDK.

## 5. Enabling the Vector API Incubator

The Vector API in JDK 26 is provided through the **jdk.incubator.vector** module. For a program using this module without other preview features, add the module at both compile time and runtime:

    javac --release 26 --add-modules jdk.incubator.vector -d out src/VectorDemo.java
    java --add-modules jdk.incubator.vector -cp out VectorDemo

If a program uses both the Vector API and preview syntax or APIs, combine both sets of flags:

    javac --enable-preview --release 26 --add-modules jdk.incubator.vector -d out src/VectorDemo.java
    java --enable-preview --add-modules jdk.incubator.vector -cp out VectorDemo

In source code, the program can import classes from **jdk.incubator.vector**. If using a modular project with **module-info.java**, declare the module dependency according to the project structure; the commands above illustrate running on the class path.

You can confirm the module exists in the JDK being invoked with:

    java --list-modules | Select-String 'jdk.incubator.vector'

Incubator is not synonymous with preview. The Vector API is marked incubating, and the documentation warns that the module may be removed in a future release. Therefore, limit usage of this API to experiments or components where the project accepts the risk of change. Do not make an incubator API a dependency of a stable product without an explicit technical decision and a fallback plan.

## 6. Synchronizing the IDE and Build Tool

In your IDE, check each of the following settings separately:

- **Project SDK/JDK** points to JDK 26.
- Language level and compiler use release 26.
- Compiler settings pass **--enable-preview** for source sets that use preview.
- Application run configurations and test run configurations pass **--enable-preview** to the JVM.
- If using the Vector API, both compiler and runtime resolve **jdk.incubator.vector** via **--add-modules** or the corresponding module configuration.

With Gradle, toolchains specify the JDK used to compile. Groovy DSL example:

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(26)
        }
    }

    tasks.withType(JavaCompile).configureEach {
        options.release = 26
        options.compilerArgs.add("--enable-preview")
    }

    tasks.withType(Test).configureEach {
        jvmArgs("--enable-preview")
    }

    tasks.withType(JavaExec).configureEach {
        jvmArgs("--enable-preview")
    }

This configuration is for a project that intentionally uses preview features. If the project only uses final features, remove **--enable-preview** from the compiler and JVM. The Gradle wrapper version must also support JDK 26; a toolchain does not automatically upgrade Gradle or guarantee that an old wrapper is compatible.

With Maven or other IDEs, apply the same principle: configure compiler release 26, enable preview in the compiler, and pass the preview flag to the test runner and application runner. Inspect build logs to confirm the compiler and JVM are actually launched from the desired JDK. Setting **JAVA_HOME** in a terminal alone does not replace toolchain or build daemon JDK settings.

## 7. Troubleshooting Common Errors

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| **invalid source release: 26** | `javac` is running from a JDK older than 26 | Check **javac --version** and paths via **Get-Command javac -All**; fix `PATH` or toolchain |
| Compiler reports preview features are disabled | Missing preview flag at compile time | Use `javac` 26 with **--enable-preview --release 26** |
| JVM reports preview features are not enabled | Compiler enabled preview, but the run command lacks the flag | Add **--enable-preview** to the `java` command, test runner, or run configuration |
| **UnsupportedClassVersionError** related to preview | Preview class files were built by a different release than the running JVM | Delete old output, select the same JDK feature release, and recompile |
| Cannot find **jdk.incubator.vector** | Module is not resolved, or compiler/runtime use different JDKs | Check **java --list-modules**, JDK paths, and add **--add-modules jdk.incubator.vector** on both sides |
| Terminal succeeds but IDE/tests fail | IDE, build daemon, or test worker uses a different JDK/JVM flags | Check Project SDK, Gradle/Maven toolchain, and test/run task JVM arguments |

When switching JDK versions or preview status, delete the old output directory before recompiling to avoid accidentally running class files built under a previous configuration. On PowerShell you can run:

    Remove-Item -Recurse -Force out -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force out | Out-Null

On Linux or macOS, the equivalent is **rm -rf out** followed by recreating the output directory. Delete only the build directory of the practice project; do not delete JDK installation directories or shared caches to fix version errors.

## 8. Recommended Practice Workflow

1. Read the JEP or API Specification for the exact JDK release and identify whether the feature is final, preview, or incubator.
2. Check **java --version**, **javac --version**, **JAVA_HOME**, and executable paths.
3. Choose the right flags: final code uses **--release 26**; preview adds **--enable-preview** at compile and run; the Vector API adds **--add-modules jdk.incubator.vector** at compile and run.
4. Clean output, recompile with JDK 26, and run with JDK 26.
5. Re-run tests via the exact build tool/IDE that the project will use, since the test runner's environment may differ from the terminal.
6. Document the JDK version and required flags in the project run instructions so others can reproduce the environment.

Before concluding that a feature works, confirm all three points: the right JDK release, the right flags at every stage, and the exact feature status in official documentation. This workflow applies across the HTTP, pattern matching, structured concurrency, Vector API, security, and JVM exercises in the Java 26 module; it prevents mistaking a preview/incubator experiment for a stabilized API.

## Official Documentation

- [Java SE 26 — Java Language Updates](https://docs.oracle.com/en/java/javase/26/language/java-se-language-updates.pdf): language feature status and how to compile/run preview features.
- [JDK 26 — The javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): **--release**, **--enable-preview**, and **--add-modules** options.
- [JDK 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): runtime options and source-file mode.
- [JDK 26 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/26/language/primitive-types-patterns-instanceof-switch.html): preview status of JEP 530.
- [JDK 26 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): confirmation that this is a preview API.
- [JDK 26 — Vector API package](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): incubator status of the Vector API.

The commands and statuses in this lesson were checked against current JDK 26 documentation as of 27-11-2026. When practicing on another release, update the release number and re-check the corresponding JEPs/APIs before using preview flags or source code.
