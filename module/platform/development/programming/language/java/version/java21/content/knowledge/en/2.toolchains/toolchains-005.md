# Setting `javac --release 21` to Control Language, Bytecode, and APIs

When a project needs to run on Java 21, compiler configuration must keep three constraints aligned: Java 21 syntax and language rules, the bytecode format understood by the Java 21 JVM, and the set of platform APIs available in Java 21. The `javac --release 21` option combines all three constraints into one explicit setting.

This is the recommended approach when compiling Java code targeting Java 21, even when the build machine has a newer JDK installed. For example, a newer JDK may provide additional APIs and language features; `--release 21` still keeps the project within the scope of Java SE 21.

## 1. Three Constraints a Build Must Control

A Java project can compile successfully yet still fail to run on the intended Java version if only part of the configuration is controlled.

| Constraint | What Must Be Guaranteed for Java 21 | How to Control It |
|---|---|---|
| Source language | Only use syntax and language rules belonging to Java 21 | Source level 21 |
| Bytecode | Emit class files in the Java 21 format | Target level 21; Java 21 class files have major version 65 |
| Platform APIs | Only reference Java SE APIs already present in Java 21 | Compile against the APIs of release 21 |

These three constraints are related, not interchangeable. For example, setting source and target levels to 21 while using a newer JDK can still allow code to reference APIs added after Java 21. That code can compile cleanly yet fail at runtime on Java 21 because the API does not exist in that runtime.

## 2. What Does `--release 21` Solve?

In JDK 9 and later, `javac --release N` instructs the compiler to:

1. Apply the language rules of the selected Java SE version.
2. Generate class files compatible with that version's format.
3. Compile against the public, supported, and documented Java SE APIs of that version.

Thus, `javac --release 21` aligns with setting both source and target to 21 while also restricting platform APIs to Java 21. That is the key reason `--release` is preferable to setting `-source` and `-target` separately.

Do not pass `-source` or `-target` alongside `--release`; if needed, you can combine independent options such as `-encoding` or `-Xlint`.

For example, the following code uses virtual threads, a stable API introduced in Java 21:

~~~java
public class VirtualThreadExample {
    public static void main(String[] args) throws InterruptedException {
        Thread thread = Thread.ofVirtual().start(
            () -> System.out.println("Hello from a virtual thread")
        );
        thread.join();
    }
}
~~~

This code falls within Java 21's API surface, so it compiles with `--release 21`. Conversely, when a project sets `--release 21`, the compiler rejects references to Java SE APIs introduced after Java 21, even if the JDK running `javac` includes those newer APIs.

### JDK Requirements

To compile for release 21, you must use a JDK whose compiler supports release 21—typically JDK 21 or a newer JDK that still supports this target. JDK 20 and earlier cannot compile Java 21 code because their compilers do not recognize release 21.

The JDK used to run `javac` is the compilation environment. It can differ from the Java version the project targets. For example, a newer JDK can compile a Java 21 project using `--release 21`; the output still has the Java 21 class file format and remains restricted to Java 21 APIs.

## 3. Compiling Directly with `javac`

First, identify the compiler and runtime found via `PATH`:

~~~shell
javac --version
java --version
~~~

These two commands identify the tool versions, but in an environment with multiple JDKs, also check the actual executable paths to be sure `javac` and `java` come from the intended JDK. On Windows you can use `where.exe javac`; on Linux or macOS you can use `which javac`.

Suppose the source code is at `src/main/java/com/example/Main.java`, the output directory `out` already exists, and the main class declares package `com.example`. You can compile as follows:

~~~shell
javac --release 21 -encoding UTF-8 -d out src/main/java/com/example/Main.java
java -cp out com.example.Main
~~~

Meaning of the options:

- `--release 21`: pins the language, bytecode, and platform APIs to Java 21.
- `-encoding UTF-8`: specifies the character encoding for reading source files. This option is independent of `--release`.
- `-d out`: specifies where to write class files; the compiler creates the package directory structure beneath the output directory.
- `-cp out`: places the directory containing class files on the classpath when running the program.

If the project has multiple source files, pass all files to compile or use a `javac` argument file. For real-world projects, let Maven or Gradle manage source lists, dependencies, and build step ordering.

### Verifying the Output Bytecode

You can use `javap` included with the JDK to inspect the class file version:

~~~shell
javap -verbose -classpath out com.example.Main
~~~

In the output, look for the line `major version: 65`. Major version 65 is the class file format for Java 21. This is a useful output check when you need to confirm that the compiler setting was actually applied.

Seeing major version 65 confirms the bytecode level, but it does not by itself prove that all dependencies can run on Java 21. External libraries must also have compatible class files and runtime requirements.

## 4. Configuration in Maven

With Maven, set the `maven.compiler.release` property so that both main source and test source compilations use the same release:

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Ensure the project declares a maintained version of the Maven Compiler Plugin that supports the `release` parameter (supported since version 3.6.0). Example plugin configuration:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
    </plugins>
</build>
~~~

The plugin version in the example is a concrete version that supports `release`; new projects should choose and pin a maintained plugin version compatible with the Maven and JDK versions in use. Do not assume Maven automatically selects the latest compiler plugin.

The `maven.compiler.release` property specifies the target release, but it does not automatically pick a JDK installed on the machine. If you need exact control over which JDK Maven uses when multiple JDKs are present, configure Maven Toolchains and verify with `mvn -version`. That output indicates which Java Maven is running on; toolchain configuration determines which JDK is used for the compiler when the project declares a matching toolchain.

## 5. Configuration in Gradle

With Gradle Groovy DSL, use a Java toolchain to select the JDK and set `options.release` to lock the compilation scope:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
    options.encoding = 'UTF-8'
}
~~~

The Java toolchain selects JDK 21 for Java tasks configured to use the toolchain. `options.release = 21` explicitly states the language, bytecode, and API level the compiler must follow. `options.encoding` sets the source file encoding.

In multi-module projects, place the shared configuration at an appropriate level so every Java module receives the same toolchain and release. Check module-specific compile tasks, test sources, and code generation tasks if they have independent compiler configurations.

Toolchains and release solve two different parts: the toolchain chooses the JDK executing the compiler; release chooses the Java platform the source code is allowed to target. Configuring both makes builds more consistent between developer machines and CI.

## 6. Distinguishing Target Release from the Compiler Runtime JDK

Two concepts are frequently confused:

| Concept | Role |
|---|---|
| Compiler runtime JDK | Provides `javac`, the compiler version, tooling, and the runtime environment for annotation-processing plugins |
| `--release 21` | Restricts the source code, class files, and Java SE APIs the compiler exposes for the artifact |
| Application runtime JDK | JVM that executes class files and provides APIs at runtime |

For example, if you use JDK 25 to run the compiler with `--release 21`, the source code is still compiled for Java 21. However, the compiler is still JDK 25's compiler; warnings, compiler bug fixes, and some tool behaviors may differ from JDK 21. When strict build reproducibility is required, pin the JDK version, Maven or Gradle version, plugins, and dependencies across the build process.

To run an application using Java 21 class files, the runtime must be Java 21 or newer. `--release 21` does not make Java 21 bytecode runnable on an older JVM.

## 7. Limitations That `--release 21` Does Not Address

`--release` controls compilation against the Java SE platform. It does not replace full compatibility management for the project:

- **External dependencies:** the compiler still needs to read library class files. A library requiring a newer Java version may fail to compile against or run on Java 21.
- **Runtime and deployment environment:** release configuration does not install a JVM, choose a container image, or force the application launch command to use Java 21. You must control the runtime in test, CI, and production environments.
- **Internal or unsupported APIs:** do not rely on internal JDK APIs. `--release` targets public, supported, and documented Java SE APIs.
- **Build tools and annotation processors:** plugins, compiler plugins, annotation processors, and code generators have their own JDK requirements. They may run inside the build's JDK environment, so compatibility must be checked independently.
- **Other reproducibility factors:** encoding, dependency versions, plugins, environment variables, and CI configuration still need to be locked or explicitly managed.

If the application compiles successfully but fails at runtime, inspect both the actual runtime and the dependencies rather than looking only at the release value.

## 8. Common Errors and Resolutions

| Symptom | Common Cause | How to Fix |
|---|---|---|
| `release version 21 not supported` | `javac` is running from an older JDK that does not support release 21 | Select JDK 21 or a newer JDK that supports release 21; re-check the compiler path and toolchain |
| `UnsupportedClassVersionError` | The JVM running the application is older than the class file bytecode level | Run on Java 21 or newer, or rebuild for a lower release if source code and dependencies permit |
| An API is not found during compilation | The API does not belong to Java SE 21, or the dependency is missing from the compile classpath | Verify which Java version introduced the API; check dependencies and release configuration |
| Compiles cleanly, but fails with `NoSuchMethodError` or `NoClassDefFoundError` at runtime | The runtime loads a different library version than compile time, or a library requires an API missing at runtime | Align dependencies between compile and runtime; inspect classpath/module path and actual Java version |
| Local machine builds cleanly, but CI fails | JDK, toolchain, plugins, or dependencies differ between the two environments | Print JDK and build tool versions in CI; pin toolchains, plugins, and dependencies |

When diagnosing, check in order: the JDK executing the compiler, the release passed to the compile task, the output class files, the runtime executing the application, and the dependencies loaded at runtime. This helps isolate the exact layer causing the failure.

## 9. Configuration Checklist for a Java 21 Project

- [ ] Build machines or CI have a JDK whose `javac` supports release 21.
- [ ] Compilation tasks use `--release 21` or the equivalent Maven/Gradle configuration.
- [ ] Source encoding is set explicitly, typically UTF-8.
- [ ] Toolchains select the expected JDK; Maven/Gradle and compiler plugin versions are pinned.
- [ ] Test code and all Java modules use the same target release.
- [ ] The runtime in tests, CI, and production is Java 21 or newer.
- [ ] Dependencies and annotation processors are verified to be compatible with the build JDK and Java 21 runtime.
- [ ] When output verification is needed, use `javap -verbose` to confirm major version 65.

For a Java 21 project, the core configuration is choosing an appropriate JDK, setting `--release 21` for all compilation tasks, and running the application on Java 21 or later. That configuration enforces language, bytecode, and platform API constraints consistently; controlling dependencies, plugins, and runtimes completes the remaining compatibility picture.
