# Choosing the Right --release and Understanding Limits When Calling APIs Only Available in Newer JDKs

## 1. The Practical Problem

A team uses JDK 25 to build, yet must still deliver artifacts that run in a Java 22 environment. On a developer's machine, the IDE suggests a new method and the program runs normally. When deployed, the program fails because the runtime lacks that method.

To avoid this situation, you must distinguish **the JDK running the compiler**, **the target Java level of compiled code**, and **the runtime executing the artifact**. A version number in a lesson folder name cannot replace the application's compatibility contract.

In the Practice and Migration chapter of the Java 22 module, this lesson focuses on enforcing that contract with `--release`. The examples use JDK 25 as the compiler and Java 22 as the illustrative compatibility baseline; target code uses only permanent features.

After this lesson, learners can:

- Choose `--release` from the minimum supported runtime.
- Identify whether a change belongs to syntax, API, or class file format.
- Explain why `-source` and `-target` alone do not adequately guard API calls.
- Handle cases where a desired API appears after the target level.
- Check dependencies, generated code, test JVMs, and deployment artifacts as well.

Prerequisites: compiling/running Java, classpath, JARs, and the concept of dependencies.

## 2. Three Version Levels to State Explicitly

Suppose a service's contract is “the artifact must run on Java 22 and also be verified on Java 25”.

| Version Level | Example | Question to Answer |
|---|---|---|
| JDK running `javac` | JDK 25 | Which compiler is actually invoked? |
| Target release | `--release 22` | At what level are source, platform APIs, and class files constrained? |
| Application runtime | Java 22 or Java 25 | Which JVM loads the built artifact? |

A sensible configuration can look like:

```text
JDK 25 runs javac
       |
       | --release 22
       v
Artifact uses Java 22-level syntax and platform APIs
       |
       +--> tested on Java 22 runtime
       +--> tested on Java 25 runtime
```

Running the compiler with JDK 25 does not force the artifact to target Java 25. Conversely, a “Java 22” setting in an IDE does not prove the actual build command sets the release properly.

With Maven or Gradle, the JVM running the build tool can also differ from the compiler JDK selected by a toolchain. Therefore, build logs should show both the compiler toolchain and the test JVM rather than printing only the terminal's `java -version`.

## 3. What Does --release Constrain?

For a level `R` supported by the compiler, `javac --release R` enforces simultaneously:

| Component | Effect on Compiled Code |
|---|---|
| Language rules | Accepts only syntax belonging to the target level |
| Platform APIs | Resolves against the supported Java SE/JDK APIs of the target level |
| Output class files | Emits class files targeting the corresponding format version |

`--release` cannot be combined with `-source` or `-target` in the same invocation. A compiler supports only its current release and a finite set of prior releases; check `javac --help` for the compiler in use. [javac options specification](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html#standard-options).

Typical compilation example:

```shell
javac --release 22 -encoding UTF-8 -d out Main.java
```

How to read this command accurately:

- `javac` is still whichever compiler was resolved by path or toolchain.
- `22` is the compilation contract for the input source.
- `out` is the destination for class files.
- This option does not install a Java 22 runtime and does not execute the program on that runtime.

In particular, `--release` does not copy implementations of new JDK APIs into the artifact. If a method appeared only in Java 24, setting `--release 22` will not synthesize an equivalent method for a Java 22 runtime.

A JDK 22 compiler also cannot be turned into a Java 25 compiler via `--release 25`. When a newer target level is needed, you must select a compiler that supports that level.

## 4. Choosing Release from the Deployment Contract

### 4.1. Selection Procedure

Follow these steps in order:

1. List all runtimes the product commits to supporting.
2. Identify the lowest runtime in that set.
3. Check whether required language features and APIs fit that level.
4. Select a compiler that supports the target release.
5. Compile and verify the artifact on the minimum runtime.

Decision examples:

| Product Contract | Typical Release Chosen | Consequence |
|---|---|---|
| Shared library must run on Java 21 and later | `21` | Baseline code avoids features finalized only in Java 22+ |
| Service must preserve ability to run on Java 22 | `22` | APIs added after Java 22 are not called directly in this codebase |
| Service migrates entire runtime to Java 25 | `25` | Can use permanent Java 25 APIs after verifying dependencies |
| Library has a Java 22 baseline plus modern optimizations | Separate release per part | Requires clear packaging/implementation selection design |

These are decisions for hypothetical contracts, not a rule that “because this is the Java 22 module, every project must use release 22”.

During rolling deployments, if the same artifact must still run on both older and newer runtimes, the lower runtime remains the constraint. Raise the release only after the change in supported scope has been decided and verified.

### 4.2. Language Features Also Have Minimum Levels

Unnamed variables are a permanent feature since Java 22. [Language changes by release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html).

Example `PortParser.java`:

```java
public class PortParser {
    static int parse(String text) {
        try {
            return Integer.parseInt(text);
        } catch (NumberFormatException _) {
            return -1;
        }
    }

    public static void main(String[] args) {
        System.out.println(parse("8080"));
        System.out.println(parse("invalid"));
    }
}
```

With JDK 25, the following compiles against permanent Java 22 syntax:

```shell
javac --release 22 -d out22 PortParser.java
java -cp out22 PortParser
```

Expected output:

```text
8080
-1
```

If you change the command to `--release 21`, the example above no longer belongs to the permanent syntax of the target level. When a product must maintain a Java 21 baseline, change the exception variable to a normal name like `ignored`. Do not use a newer compiler to re-enable Java 21 preview to circumvent the compilation contract.

A key distinction: code that calls no new APIs can still be invalid for a lower release if syntax changed.

## 5. Example: Class Already Exists, New Method Does Not

### 5.1. Checking Since on the Exact Method

`java.io.Reader` has existed for a long time, yet `Reader.of(CharSequence)` exists only from Java 24, and `Reader.readAllAsString()` exists from Java 25. Thus, finding a class name in Java 22 documentation is not enough to conclude all of its methods are available at that level. [Reader.of](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html#of(java.lang.CharSequence)), [Reader.readAllAsString](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html#readAllAsString()).

When checking an API, verify all of the following:

- Class name and package.
- Method name.
- Parameter types and return type, especially with overloads.
- `Since` version and permanent/preview status of that declaration.

### 5.2. Code Using Reader.of

Save the example as `ReaderDemo.java`:

```java
import java.io.IOException;
import java.io.Reader;

public class ReaderDemo {
    static Reader open(String text) {
        return Reader.of(text);
    }

    public static void main(String[] args) throws IOException {
        try (Reader reader = open("Java")) {
            System.out.println((char) reader.read());
        }
    }
}
```

Use a JDK 25 compiler and target Java 25:

```shell
javac --release 25 -d out25 ReaderDemo.java
java -cp out25 ReaderDemo
```

When `java` is a Java 25 runtime, the expected output is:

```text
J
```

Keep the source unchanged and switch the target level:

```shell
javac --release 22 -d out22 ReaderDemo.java
```

This command must be rejected at the `Reader.of` call because the Java 22 API has no such method. The error usually falls under `cannot find symbol`; exact wording depends on the compiler.

In this situation, the compiler catches a contract violation early. The fact that the example runs on a JDK 25 machine only proves that code path works on a 25 runtime.

## 6. Why Lowering Bytecode Alone Is Insufficient

### 6.1. A Configuration That Lets New APIs Slip Through

Solely to reproduce the configuration bug, use JDK 25 to compile `ReaderDemo.java` like this:

```shell
javac -source 22 -target 22 -d out-unsafe ReaderDemo.java
```

Without specifying matching platform classes, the compiler can still resolve `Reader.of` from the running JDK. The output class file may carry a Java 22 version while still referencing a method absent on a Java 22 runtime.

This is why `--release` should be used for standard cross-compilation contracts. [Maven guide on targeting Java](https://maven.apache.org/guides/mini/guide-java-target.html), [javac cross-compilation rules](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html#compiling-for-earlier-releases-of-the-platform).

If this class runs on Java 22 and executes the `Reader.of` call, the resulting failure to recognize is `NoSuchMethodError`: the class is found, but the method required by bytecode does not exist in the runtime class definition. [NoSuchMethodError specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/NoSuchMethodError.html).

### 6.2. Distinguishing from Too-New Class Files

If compiled with `--release 25` and executed on Java 22, the JVM can reject the class immediately upon loading because the class file version is too new. This belongs to `UnsupportedClassVersionError`. [UnsupportedClassVersionError specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/UnsupportedClassVersionError.html).

| Situation | Problem |
|---|---|
| Java 25 class file loaded on Java 22 | Runtime does not support that format version |
| Java 22 class file still calling `Reader.of` on Java 22 | Runtime lacks the referenced method |
| Source calling `Reader.of` compiled with `--release 22` | Compiler blocks using an API outside the target level |

Resolving one error class does not prove the other error class has been handled.

### 6.3. Runtime Version Checks Do Not Alter the Compile-Time API Set

The following still fails to compile with `--release 22`:

```java
import java.io.Reader;
import java.io.StringReader;

class ReaderFactory {
    static Reader open(String text) {
        if (Runtime.version().feature() >= 24) {
            return Reader.of(text);
        }
        return new StringReader(text);
    }
}
```

`if` is runtime selection logic. The compiler still has to resolve the `Reader.of` call in the source against the target APIs.

Do not treat a conditional branch as an exemption from API checking. If you need two version-specific implementations, organize them with a design that has proper compilation and class-loading boundaries.

## 7. Handling Cases Where the Desired API Is Newer Than the Target Release

### 7.1. Raising the Runtime Baseline When Permitted by the Product

If the application has moved to Java 25 and no longer commits to running at a lower level, you can raise the target release in line with that decision.

Changes that must move together include toolchain, release, test runtime, deployment runtime, and dependency requirements. Changing an IDE setting alone does not complete a baseline upgrade.

For the `ReaderDemo` example, choosing release 25 makes sense once the runtime contract has moved to Java 25. Do not raise the release merely to silence compiler errors and then let the artifact run on an older runtime.

### 7.2. Keeping the Baseline and Choosing a Suitable Implementation

If the example's input is a `String`, you can revise `open`:

```java
import java.io.Reader;
import java.io.StringReader;

class ReaderFactory {
    static Reader open(String text) {
        return new StringReader(text);
    }
}
```

`StringReader` remains applicable in modern Java and provides a reader over a string. [StringReader specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/StringReader.html).

This is an implementation change for the specific requirement “read the contents of a String”. If the real requirement is to read a mutable `CharSequence`, re-examine the data contract; do not assume calling `toString()` to snapshot contents behaves identically to every way of reading the original source.

When substituting an API, compare behavior at the requirement level: data read, error handling, required performance, and resource ownership. An API's age alone does not determine whether it remains suitable.

### 7.3. Separating Implementations When Multi-Baseline Support Is Truly Needed

An application structure might look like:

```text
text-core
  interface using data types from the common baseline
  implementation satisfying the minimum runtime

text-modern
  implementation calling newer JDK APIs
  artifact targeting the newer runtime

application
  selects artifact/implementation per deployment configuration
```

The baseline module must avoid exposing types exclusive to newer JDKs in signatures that the lower runtime must load. Splitting module or package names is not enough if the newer artifact still gets loaded in an unsuitable environment.

For libraries, a multi-release JAR is a specialized mechanism: baseline classes sit at the JAR root, variants reside under `META-INF/versions/N`, and the manifest includes `Multi-Release: true`. The runtime picks variants according to JAR format rules. [Multi-release JAR specification](https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html#multi-release-jar-files).

This mechanism requires build and verification workflows for every variant. It does not let arbitrary baseline source call new APIs under a low `--release` setting.

Reflection or method handles likewise do not conjure an API on a runtime that lacks it. If a design uses capability probing, it still needs a proper fallback, clear class-loading boundaries, and handling for lookup/invocation failures. Consider this only after establishing its benefit over a common-baseline implementation.

## 8. Crucial Limit: Pre-Compiled Dependencies

### 8.1. --release Does Not Recompile JARs on the Classpath

Consider an artifact structured like this:

```text
Application.class       targets Java 22
        |
        +--> library.jar
                Library.class targets Java 25
```

Even though the application source uses `--release 22`, dependency JARs are not automatically downgraded to Java 22. A newer JDK compiler can read the library's class files and compile source calling a method from that library; that does not prove a Java 22 runtime can load the dependency.

Another case:

```text
Application.class       targets Java 22
        |
        +--> library.jar
                Class file version is low enough
                yet implementation calls newer platform APIs
```

Checking the major version of dependencies alone will not catch all instances of the second case. Therefore, evaluating dependencies requires both checking published runtime requirements and verifying actual execution paths.

`--release` constrains the source being compiled against the target platform APIs; it is not a certification tool for the entire dependency graph.

### 8.2. Components Easily Overlooked

| Component | What Must Be Confirmed |
|---|---|
| Direct dependencies | Minimum runtime supported by the publisher |
| Transitive dependencies | Actual resolved versions during the build |
| Plugins or dynamically loaded providers | Whether the lower runtime can load and execute them |
| Generated source | Whether it is compiled with the same release as the product code |
| Bytecode generated by other tools | Whether it respects the target level and platform APIs |
| Native libraries or custom runtime images | Whether they satisfy the required deployment environment |

Annotation processors run in the compiler's runtime environment, whereas the source they generate is analyzed in the compilation environment. These two environments can have different Java levels. [Distinguishing javac compilation and runtime environments](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html#compilation-environment-and-runtime-environment).

For instance, a processor running on JDK 25 does not automatically make the output artifact require Java 25. However, generated source calling Java 25-only APIs must still be evaluated against the product's release.

## 9. Configuring the Build

### 9.1. Maven

With a Maven Compiler Plugin supporting the `release` property, a snippet in `pom.xml` can be:

```xml
<properties>
    <maven.compiler.release>22</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

This selects the target level for compilation, not the JDK running Maven or tests. Toolchains and test runtime settings must be specified separately.

Maven documentation covers both the `maven.compiler.release` property and the Compiler Plugin's `release` parameter. [Maven guide to targeting Java](https://maven.apache.org/guides/mini/guide-java-target.html).

In multi-module projects, verify the effective configuration of each module and any custom compiler invocations. Avoid letting a profile accidentally alter the target level when building release artifacts.

### 9.2. Gradle Kotlin DSL

The `build.gradle.kts` example below selects JDK 25 to compile, release 22 for `JavaCompile` tasks, and Java 22 to run `Test` tasks:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(25))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(22)
}

tasks.withType<Test>().configureEach {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(22))
    })
}
```

Toolchain selects the toolset, `options.release` sets the compilation contract, and `javaLauncher` selects the test JVM. The Gradle version and installed/provisioned JDKs must support the selected configuration. [Gradle documentation on toolchains, release, and launchers](https://docs.gradle.org/current/userguide/toolchains.html).

This example sets all `Test` tasks to the minimum runtime. If you also need to verify on a Java 25 runtime, create a dedicated task or CI job using the exact same product artifact. `JavaExec` or other plugin tasks should also be checked for how they pick a JVM.

### 9.3. IDE and CI Must Read the Same Contract

A sound workflow aligns on:

- The IDE imports the project-managed build configuration.
- Release builds record the actual compiler and effective release.
- Tests on the minimum runtime execute the artifact built with that configuration.
- Deployment images or hosts select the runtime per the published contract.

Do not treat a green IDE Run button as sole proof of artifact compatibility.

## 10. Preview Is Not a Bypass Around the Target Level

This lesson uses permanent features to keep its scope long-lived. Nevertheless, when upgrading Java 22 code, you need to recognize preview constraints remaining in a build.

With `javac`, enabling preview is tied to the compiler's current release; do not use JDK 25 with `--release 22 --enable-preview` to recompile Java 22 preview code. Code that used preview must be migrated to the corresponding permanent feature/API or handled under a separate upgrade plan.

At runtime, class files marked as preview-dependent for one release cannot be treated like normal class files that freely run on every higher release. Those class files remain tied to the exact release they depend on. [Preview constraints in the JVM Specification](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-1.html#jvms-1.5.1).

Examples applied to the module:

| Situation | How to Evaluate |
|---|---|
| Using permanent Java 22 unnamed variables | Compile at level 22 or higher without needing preview for this feature |
| Using permanent Java 25 `ScopedValue` API | That code must have a baseline suitable for permanent Java 25 APIs |
| Having preview source written for Java 22 | Plan a code migration; do not merely add flags to a newer compiler |
| Project has no remaining preview features | Audit compile, test, and launch configs to remove unnecessary flags |

`ScopedValue` in the Java 25 API is documented with `@since 25` and carries no preview status. That does not put this permanent API into the standard API set of release 22. [Java 25 ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html).

## 11. Verification and Diagnostics

### 11.1. Confirming Actual Compiler and Runtime

In a practice environment, start with:

```shell
javac -version
java -version
javac --help
```

These commands show only the executables invoked at that moment. When a project uses toolchains, also check the build log and test JVM.

To run explicitly with another runtime in PowerShell, use the full path. The path below is an example to replace with your actual installation:

```powershell
& 'C:\Java\jdk-22\bin\java.exe' -cp out22 PortParser
```

`java --release 22 ...` is not a way to force the launcher to switch to a Java 22 runtime. To execute with that runtime, select the corresponding executable or launcher/toolchain.

### 11.2. Inspecting Class Files with javap

For the compiled `PortParser` example:

```shell
javap -verbose -classpath out22 PortParser
```

`javap` displays additional class and bytecode information. [javap documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html).

Useful major version milestones within this lesson's scope:

| Target Java | Major Version |
|---|---|
| 21 | `65` |
| 22 | `66` |
| 24 | `68` |
| 25 | `69` |

These numbers describe class file versions; normal permanent class files at these levels have minor version `0`. Preview-dependent class files follow separate rules. [JVM Specification on versions](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-1.html#jvms-1.2), [class file structure](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html#jvms-4.1).

Even after seeing the right major version, you still need to check the runtime and dependencies. One matching number does not prove every API call exists.

### 11.3. Using jdeps Within Its Proper Scope

Example for an ordinary application JAR, not a multi-release JAR:

```shell
jdeps --recursive --summary app.jar
```

The tool inspects package/class-level dependencies and associated modules. [jdeps documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html).

Do not interpret that output as certification that every invoked method already existed in Java 22. In particular, `jdeps`'s `--multi-release 22` option selects how variants inside a multi-release JAR are handled; it is not equivalent to `javac --release 22`.

### 11.4. Reading Errors by Stage

| Indicator | What to Check First |
|---|---|
| `release version ... not supported` | Actual compiler and the list of releases it supports |
| Syntax error at compile time | Whether the language feature is permanent at the target release |
| `cannot find symbol` on a JDK method | Declaration, overload, and `Since` version of the API |
| `UnsupportedClassVersionError` | Failing class, its major/minor version, and the runtime loading it |
| `NoSuchMethodError` | Whether the class definition loaded at runtime contains that exact method |
| `ClassNotFoundException` or `NoClassDefFoundError` | Classpath/module path, dependencies, and the root cause in the exception chain |
| Builds on a newer JDK but fails on deployment | Actual artifact, packaged dependencies, and target environment runtime |

`NoClassDefFoundError` can also stem from class initialization failures; always read the `Caused by` chain instead of immediately concluding “a JAR file is missing”.

For runtime errors, identify the exact class causing the failure. It may live inside a lazily loaded dependency rather than the class containing `main`.

## 12. A Suitable Acceptance Workflow

Suppose the team adopts the contract “compile with JDK 25, Java 22 baseline, verified on Java 22 and Java 25”. The workflow should produce this evidence:

| Step | Required Evidence |
|---|---|
| State support level | Project docs specify minimum runtime and verified runtimes |
| Select compiler | Log showing JDK 25 toolchain |
| Set release | Effective command/configuration containing `--release 22` |
| Inspect source | Source and generated source use no syntax/APIs above the target level |
| Inspect dependencies | Resolved and packaged artifacts match the declared baseline |
| Verify minimum runtime | Tests and critical integration paths run on Java 22 |
| Verify higher runtime | The exact same artifact runs on Java 25 |
| Inspect packaged output | Released JAR/image contains the verified classes and dependencies |

For changes introducing a new API, the change description should note which version added that API and whether the compatibility choice is raising the baseline, using a common-baseline implementation, or splitting implementations.

The goal of choosing `--release` is to turn the runtime contract into a build-time verifiable constraint. The rest of the contract is proven by compatible dependencies and by executing the artifact in the committed environments.
