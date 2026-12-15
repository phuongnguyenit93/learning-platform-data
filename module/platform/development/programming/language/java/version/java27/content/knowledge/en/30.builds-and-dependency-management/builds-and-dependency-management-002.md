# Declaring Java Toolchain and Compiler Release for Java 27

A project might be built on a developer's machine using JDK 27 while CI runs Maven on JDK 21; someone else runs the Gradle daemon on JDK 25, while the application is deployed to a server that only has Java 21. Simply writing "this project uses Java 27" in a README without pinning the **compiler JDK**, **allowed language/API level**, and **runtime JVM** can cause build results to vary across environments or fail at deployment.

This lesson belongs to the **Builds and Dependency Management** chapter for **Java 27**. The goal is repeatable configuration using **Java toolchains** and the compiler **`--release`** option, focusing on current Gradle and Maven. The content distinguishes standard `javac` mechanisms from configuration provided by build tools; it uses supported APIs and does not use deprecated guidance as the primary implementation.

For the release under consideration, **Java 27 is a released Java SE version**. Gradle officially supports Java 27 as a toolchain and for running the daemon starting from **Gradle 9.8.0**; current Maven Compiler Plugin 3.x supports declaring the `maven.compiler.release` property. Even as build tools are upgraded, the principle of **locking the compilation contract into configuration files** remains the same.

## 1. Three Distinct Questions About Java Versions

Before editing a build file, answer three questions:

1. **Which JDK runs the build tool?** For example, the JVM running the Gradle daemon or the Maven process.
2. **Which JDK provides `javac` for compilation?** This is the Java **toolchain** of the compilation task.
3. **Which Java version may source code and platform libraries depend on?** This is the **compiler release** or compatibility target.

They can be the same, though **not necessarily**:

~~~~text
Developer machine / CI
┌─────────────────────────────────────────────────────────────┐
│ JVM running the build tool, e.g., JDK 21                    │
│                 │                                           │
│                 v                                           │
│       Gradle / Maven resolves toolchain                     │
│                 │                                           │
│                 v                                           │
│          Compiler from JDK 27                               │
│                 │                                           │
│          javac --release 27                                 │
│                 │                                           │
│                 v                                           │
│        Java 27 bytecode and APIs                            │
└─────────────────────────────────────────────────────────────┘
                        │
                        v
                Deployment JVM Java 27+
            (and compatible dependencies)
~~~~

The diagram only illustrates one possible setup. Gradle or Maven must actually **support and locate** JDK 27; not every tool version can operate like the diagram. To avoid misunderstandings, distinguish:

| Concept | Role | Example |
| --- | --- | --- |
| **Build JVM / daemon JVM** | Runs Gradle/Maven and build plugins | JVM 21, 25, or 27 if supported by the tool |
| **Compiler JDK (toolchain)** | Provides `javac` and JDK tools for tasks | JDK 27 |
| **Compiler release** | Restricts language syntax, bytecode, and platform APIs | `--release 27` |
| **Test runtime** | JVM executing unit/integration tests | Usually the JDK configured by toolchain/task |
| **Production runtime** | JVM actually running the released artifact | Java 27 or a compatible newer version |
| **External dependencies** | JARs/plugins used by the project | Have independent bytecode/API and version requirements |

**Defining the target:** if the product is truly released for **Java 27**, the easiest option to verify is **JDK toolchain 27 + `--release 27` + testing on runtime 27**. If the product must run on Java 21 even though the team has JDK 27, the target must be **`--release 21`**, not 27.

### 1.1. `JAVA_HOME` Is Not Enough for Repeatable Builds

`JAVA_HOME` typically affects the default JDK used by a command-line tool. However:

- A **Gradle daemon** can run on a separately configured JVM, decoupled from the compiler JDK.
- Maven can select a **toolchain JDK** different from `mvn`'s JDK.
- IDEs have independent Project SDK, Gradle JVM, Maven runner, and compiler settings.
- CI may have multiple JDKs installed; the default on `PATH` is not always the compiler being used.

Instead of asking "everyone to set `JAVA_HOME` properly," describe the toolchain in the build and include an environment verification step.

## 2. What Does `javac --release` Protect?

`javac --release N` is an official capability of the Java compiler since JDK 9. For a supported value, it combines three kinds of constraints:

| Constraint | Meaning of `--release 27` |
| --- | --- |
| **Language** | Only accepts Java language features allowed in release 27 |
| **Class file** | Emits bytecode matching the class-file version of release 27 |
| **Platform API** | Compiles against JDK/Java SE APIs documented and exported for release 27 |

These rules matter when compiling with a **newer** JDK while targeting an **older** release: `--release` prevents code from accidentally calling platform APIs that did not exist in the target version.

### 2.1. Direct Example with `javac`

Suppose you have the following Java file, saved as `ReleaseDemo.java`:

~~~~java
import java.util.List;
import java.util.stream.Gatherers;

public class ReleaseDemo {
    public static void main(String[] args) {
        List<List<Integer>> windows = List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        System.out.println(windows);
        // [[1, 2], [3, 4], [5]]
    }
}
~~~~

`Stream.gather` and `Gatherers` are APIs finalized in JDK 24, so they exist in Java 27. With **JDK 27** installed and the right `javac` version:

~~~~text
javac --version
javac --release 27 ReleaseDemo.java
java ReleaseDemo
~~~~

If you still use the compiler from JDK 27 but change to:

~~~~text
javac --release 21 ReleaseDemo.java
~~~~

The code **fails to compile**, because `java.util.stream.Gatherers`/`Stream.gather` is not part of Java 21. This is the **essential benefit of `--release`**: preventing code that uses newer APIs from accidentally being published as compatible with an older runtime.

### 2.2. Not a "Magic" Option to Compile with Any JDK

`--release 27` requires a compiler **that supports release 27**; compiling with `javac` from JDK 21 or 25 cannot turn it into a Java 27 compiler merely by adding that flag. When using a newer JDK, only releases within the set **supported by the compiler** can be chosen. Check using `javac --help` or the documentation of the running JDK.

`--release` **cannot** be used to:

- Download or install JDK 27.
- Update the JVM used by Gradle/Maven as the build runtime.
- Guarantee every external dependency runs on the target Java.
- Fully check all runtime errors across OS, JVM vendor, or container.
- Automatically enable preview features, upgrade build plugins, or resolve dependency conflicts.

### 2.3. Comparing `--release` with `--source` and `--target`

| Declaration | Restricts Syntax? | Restricts Class File? | Prevents Using Newer Java APIs Than Target? |
| --- | --- | --- | --- |
| `--source 21` | Yes | Not enough on its own | **No** |
| `--target 21` | Not enough on its own | Yes | **No** |
| `--source 21 --target 21` | Yes | Yes | **No**, if compiling on a newer JDK without restricting platform APIs |
| **`--release 21`** | Yes | Yes | **Yes**, for platform APIs supported by the compiler for release 21 |
| **`--release 27`** | Yes | Yes | Restricted to Java 27 |

Therefore, unless there is an unusual constraint from a specific toolchain, **prefer `--release`** over plain `sourceCompatibility`/`targetCompatibility` pairs in new projects.

The `javac` documentation also explicitly states **not to combine `--release` with `--source` or `--target` in the same invocation**. If a build plugin accidentally produces conflicting parameter sets, fix the configuration rather than letting the compiler guess.

### 2.4. `--release 27` and Class File Version

For regular Java 27 classes, the **major class-file version is 71**. This can be inspected using the JDK tool:

~~~~text
javac --release 27 ReleaseDemo.java
javap -verbose ReleaseDemo
~~~~

In the `javap` output, look for:

~~~~text
major version: 71
~~~~

Checking the major version is useful for verifying artifacts, but **is not sufficient** to prove API or runtime compatibility: a JAR can contain multiple classes, dependencies with different bytecode, native libraries, or specific runtime mechanisms.

### 2.5. Do Not Enable Preview in Stable Builds

`--enable-preview` is only for preview features **of the release being compiled** and requires the corresponding runtime to enable preview. Within the scope of this Java 27 lesson, **do not use preview or incubating APIs as the basis for stable production builds**.

~~~~text
# Default build for this guide:
javac --release 27 ReleaseDemo.java
~~~~

If another project actually experiments with preview features, manage compiler/runtime flags and compatibility separately; do not mechanically add `--enable-preview` to "fix" code that fails to compile.

## 3. What Is a Java Toolchain?

A **Java toolchain** is a set of tools coming from a JDK or Java installation, which may include `javac`, `java`, and `javadoc`. The build tool selects an installation matching the **declared requirements** of a project or task.

Toolchains help:

1. Clarify which Java version the project requires.
2. Avoid accidental dependence on the JDK running the build daemon.
3. Allow developers and CI to use the same **major Java version** for build work.
4. Decouple the JVM running the build tool from the JVM/compiler used for tasks.
5. Make verification easier when multiple JDKs are installed on the same machine.

**Limitation:** specifying only toolchain major version **27** does not necessarily select the **same vendor, patch release, architecture, or JVM implementation** across all machines. For strict build reproducibility, you also need to govern those attributes, plugin versions, dependency graphs, toolchain provisioning, and the OS environment.

### 3.1. Easy-to-Remember Rules

~~~~text
Toolchain: Chooses "which javac?".
--release: Chooses "which language, bytecode, and API version are allowed?".
Runtime tests: Verifies "which JVM does the real artifact run on?".
Dependency resolution: Verifies "are the other JARs compatible?".
~~~~

Do not use any one of these four mechanisms alone and assume it guarantees all the others.

## 4. Gradle: Declaring Java 27 in `build.gradle.kts`

For modern Gradle, the commonly recommended approach is to declare a **Java toolchain** in the Java plugin and set **compiler `options.release`** to explicitly lock the release version.

### 4.1. Gradle Kotlin DSL: Recommended Configuration

Illustrative content for `build.gradle.kts`:

~~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.encoding = "UTF-8"
}
~~~~

**These two lines are not redundant:**

- `languageVersion = JavaLanguageVersion.of(27)` asks Gradle to locate a **Java 27 toolchain**.
- `options.release.set(27)` passes the target equivalent to **`javac --release 27`** to `JavaCompile` tasks.

`options.encoding = "UTF-8"` configures the encoding of **Java source code**. It does not replace charset settings for resources, JSON files, or applications running after the build.

External plugins/libraries may add their own compilation tasks or use separate compilers. If a project uses **Kotlin, Scala, Groovy, Android, or custom tasks**, check those plugins' documentation and tasks rather than assuming everything obeys `JavaCompile`.

### 4.2. Gradle Groovy DSL: Equivalent Configuration

If the project uses `build.gradle` instead of Kotlin DSL:

~~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 27
    options.encoding = 'UTF-8'
}
~~~~

These are **two DSL options**, not two files to create simultaneously. Use the one that matches the existing build system.

### 4.3. Which Tasks Does the Project Toolchain Apply To?

With the standard Java plugin, Gradle uses the project toolchain by default for many Java-related tasks:

- Java compilation: `JavaCompile`.
- Running unit tests with `Test`.
- Generating Javadoc.
- Java tasks connected to the toolchain by standard plugins when supported.

This does not mean **every Java process** launched by arbitrary scripts or plugins automatically uses JDK 27. An OS script invoking `java`, a custom `Exec` task, or a plugin with its own settings can still run on a different JVM.

### 4.4. Gradle + Java 27 Support Requirements

According to Gradle's official compatibility matrix:

| Gradle Version | Java 27 as Toolchain | Running Gradle Daemon on Java 27 |
| --- | --- | --- |
| Before **9.8.0** | **Not officially committed** in the matrix for Java 27 | Not officially committed |
| **9.8.0 and later** in a compatible 9.x line | Yes | Yes |

Gradle **9.8.0** was released on **2026-09-24** and marked Java 27 support for both **toolchains and the Gradle daemon**. For new projects, prefer a stable Gradle version with recent security patches compatible with your plugin ecosystem, **do not pin 9.8.0 solely because it was the first supporting release**. At the time of writing in November 2026, the online Gradle matrix reflects the **9.9.x** line, though you should still check the matrix at upgrade time.

Source: [Gradle Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html), [Gradle 9.8.0 Release Notes](https://docs.gradle.org/9.8.0/release-notes.html).

**Do not guess that an older Gradle still works fine just because JDK 27 is on the machine.** Gradle, Groovy, Kotlin DSL, bytecode parsing, test plugins, and static analyzers have **their own compatibility constraints**; verify all of them when upgrading a major Java version.

## 5. Gradle Wrapper, Toolchain Discovery, and JDK Provisioning

### 5.1. Prefer the Gradle Wrapper

A project with the Gradle Wrapper typically uses commands like:

~~~~text
# Linux/macOS
./gradlew --version
./gradlew clean test
./gradlew build

# Windows PowerShell
.\gradlew.bat --version
.\gradlew.bat clean test
~~~~

The Wrapper ensures the team and CI choose the same **Gradle version**, rather than relying on a locally installed `gradle`. The distribution version is declared in the wrapper configuration, controlled and upgraded by the team. For Java 27, confirm the wrapper uses a supported Gradle version **at least 9.8.0**.

**The Wrapper does not lock JDK 27** and does not guarantee that the JDK exists in CI. That is the responsibility of toolchains and provisioning.

To improve build-chain security, manage wrapper scripts/binaries according to policy, verify the Gradle distribution checksum where appropriate, and reject unreviewed wrapper changes. You do not need to commit JDK binaries for every platform into the project.

### 5.2. Where Does Gradle Auto-Detect JDKs?

Gradle performs **auto-detection** for JDKs installed in common locations and via mechanisms like `JAVA_HOME`, JDK managers, IDEs, or other toolchain configurations.

Check which installations Gradle sees:

~~~~text
./gradlew -q javaToolchains
~~~~

The output lists details such as **language version**, vendor, architecture, installation path, and discovery source. To see which compiler is actually chosen for a task, run the build with info logging:

~~~~text
./gradlew compileJava --info
~~~~

**Note:** `./gradlew --version` shows the JVM **running Gradle**, not confirming that `JavaCompile` uses the compiler from JDK 27. Check **both**.

### 5.3. Auto-Downloading JDKs Only When a Resolver Is Configured

Declaring:

~~~~kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}
~~~~

**does not mean** Gradle will definitely download JDK 27 from the Internet. If no matching JDK is found, auto-provisioning only works when the project **has configured a toolchain download repository/resolver**, the environment permits network access, and the resolver provides the requested JDK.

For example, you can configure an **approved resolver plugin** in `settings.gradle.kts`, then use a repository per organization policy. Gradle documentation shows the Foojay Toolchains Resolver Convention as an example; the plugin version must be chosen according to the current compatibility matrix and security policy, not copied from an old number.

For air-gapped CI environments without Internet access, a well-controlled option is to **pre-install JDK 27 in the build image** and let Gradle auto-detect it. For environments using internal artifact mirrors, configure a resolver/repository pointing to an organization-trusted JDK source.

### 5.4. Configuring Where Gradle Looks for JDKs

If a toolchain is not auto-detected, Gradle can accept paths via one of these Gradle properties:

~~~~properties
# Example gradle.properties for an agent with a JDK at a specific path.
org.gradle.java.installations.paths=/opt/jdks/jdk-27
~~~~

Or configure **environment variable** names:

~~~~properties
org.gradle.java.installations.fromEnv=JDK27_HOME
~~~~

These are **two alternative approaches**; use the one suited to the environment. Illustrative paths are not guaranteed to exist on every machine. For shared developer and CI configurations, prefer approaches that do not hardcode OS-specific paths in the repository.

Gradle can also cache toolchain information in the daemon. If you just changed JDK settings and Gradle still selects an old installation, inspect the `javaToolchains` report and consider:

~~~~text
./gradlew --stop
./gradlew -q javaToolchains
~~~~

Only stop the Gradle daemon when appropriate for the environment you are working in, such as before retrying a build on CI or locally.

### 5.5. Distinguishing Project Toolchain from the Gradle Daemon JVM

| Mechanism | Primary Effect |
| --- | --- |
| `java.toolchain.languageVersion` | Selects the Java installation for toolchain-aware tasks |
| `options.release` | Sets the `javac` target release |
| `JAVA_HOME` | Affects the default JDK for tools reading this variable |
| Gradle daemon JVM criteria / `org.gradle.java.home` | Governs the JVM running the Gradle daemon |
| IDE Gradle JVM | JVM the IDE uses to launch Gradle/daemon |

For example, **the daemon running Java 21** while the compiler toolchain is **Java 27** can be a valid scenario if the Gradle version and plugins support both. If the daemon already runs on JDK 27 while the project toolchain is configured for JDK 21, compilation may use the JDK 21 compiler instead of 27. Do not infer the compiler version solely from `./gradlew --version` output.

## 6. Gradle: Compiler Release and Backward Compatibility

### 6.1. A Project Wanting to Run on Java 21 While Building with JDK 27

Sometimes a team moves to JDK 27 to benefit from new fixes and tooling while the product still needs to run on Java 21. In that case:

~~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(21)
}
~~~~

This means: **use `javac` from JDK 27, but only accept Java 21 language/class-file/platform APIs**.

It **does not** mean the application has been tested on a Java 21 runtime. If Java 21 support is a product commitment, you also need to:

1. Run unit/integration tests on Java 21.
2. Ensure dependencies support Java 21.
3. Verify frameworks, reflection, native libraries, and runtime behaviors.
4. Clearly document Java 21 as the minimum version in release metadata.

`--release 21` does not "downgrade" a third-party JAR built for Java 27. If a dependency has class-file version 71, a Java 21 runtime cannot load it just because application code uses release 21.

### 6.2. Gradle: Specifying the JVM for the Test Task

For a project intentionally compiled with **`--release 21`** that needs verification on **JVM 21**, you can set the Java launcher for the `test` task:

~~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("test") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    })
}
~~~~

This is an **additional configuration snippet** for a Gradle Kotlin DSL project with the Java plugin. It does not replace the `JavaCompile` configuration above. To test on Java 21, CI must have JDK 21 or a resolver permitted to provide it.

For this **Java 27** lesson, if the product only targets Java 27, there is no need to force the test task down to Java 21. The simplest setup typically lets the Java plugin use the Java 27 toolchain for compile/test/Javadoc.

### 6.3. Multiple Modules and Multiple Java Targets

A workspace with modules:

~~~~text
core-api/        -> requires Java 21 compatibility
server-app/      -> Java 27
build-logic/     -> Gradle plugins running on Gradle's JVM
~~~~

Configure toolchains and `--release` **per project/task**; do not mistakenly apply a release 27 setting to a library that must support 21. For instance, `server-app` can depend on `core-api` built with release 21, whereas the reverse must be avoided: `core-api` must not depend on code that only runs on Java 27 if 21 compatibility is required.

In a plugin build system, **build logic** also has its own JVM and Gradle/Groovy/Kotlin DSL version requirements. It does not automatically share the same target as business code.

## 7. Maven 3: Specifying the Java 27 Compiler Release

In Maven, build steps typically run through **plugins**, where `maven-compiler-plugin` provides the compilation task. In current Maven 3, the clear way to declare Java 27 is:

~~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~~

If you need to pin the plugin version and avoid accidentally using different default versions across machines, declare the plugin:

~~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>27</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~~

Both snippets can coexist in `pom.xml`: the property provides shared configuration, while the plugin specifies the compiler plugin/version and release. **`maven.compiler.release` is concise**, while `<configuration><release>27</release></configuration>` is helpful if explicit configuration inside the plugin is needed.

`maven-compiler-plugin` **3.16.0** is a release in the Maven Compiler Plugin 3.x branch published in August 2026; it does not mean the build automatically runs on JDK 27. If the actual `javac` is too old, the build will still fail with a message such as `release version 27 not supported`.

Source: [Maven — Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html), [Maven Compiler Plugin — Setting --release](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/set-compiler-release.html).

### 7.1. Why Does the release Property Differ from Choosing Maven's JDK?

~~~~text
mvn --version
    |
    v
JDK running Maven process (could be JDK 21)
    |
    v
maven-toolchains-plugin selects JDK 27
    |
    v
maven-compiler-plugin uses selected compiler
    |
    v
javac --release 27
~~~~

If Maven **has no toolchain** and runs on JDK 21, simply adding `maven.compiler.release=27` will not make JDK 27 appear. The release property is a **compiler option**, not a JDK installer.

### 7.2. Maven 4 Does Not Use the Exact Same Configuration Advice in All Cases

Maven Compiler Plugin **4.x** requires **Maven 4**; the official documentation for that branch favors the `<sources><source><targetVersion>...</targetVersion></source></sources>` model to describe release per source. At the time of writing, the Maven Compiler Plugin 4.x line was still published as **beta**, so production examples in this lesson choose the stably released **Maven 3 + Compiler Plugin 3.x**.

Do not copy Maven 4 `<sources>` configuration into a Maven 3 project expecting it to work. If an organization moves to stable Maven 4, consult documentation for the exact Maven/Compiler Plugin versions and migration process.

## 8. Maven Toolchains Plugin: Selecting JDK 27 Instead of Only Setting Release

The Maven Toolchains Plugin allows compatible plugins to use a **JDK different from the JDK running Maven**. Since version 3.2.0, Maven Toolchains Plugin includes JDK auto-discovery; the example below uses **3.3.0**, a current version per official documentation.

### 8.1. Configuring Java 27 Toolchain Selection

In Maven 3 `pom.xml`:

~~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <toolchain.jdk.version>[27,28)</toolchain.jdk.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-toolchains-plugin</artifactId>
            <version>3.3.0</version>
            <executions>
                <execution>
                    <goals>
                        <goal>select-jdk-toolchain</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <release>27</release>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~~

These are **elements placed inside a valid `<project>` element of a POM**, not a complete standalone XML file.

- `toolchain.jdk.version=[27,28)` selects a version in the **Java 27.x** range, excluding Java 28.
- The `select-jdk-toolchain` goal binds automatically to the **`validate`** phase per its plugin descriptor, so it runs before the `compile` phase in a regular lifecycle build.
- The Toolchains Plugin searches for installed JDKs in supported locations/environment variables, or entries explicitly described in `~/.m2/toolchains.xml`.
- Compiler Plugin 3.x uses the toolchain selected by Maven when supported, then applies `release=27`.

If a Java 27 toolchain is selected but **another Maven plugin** (e.g., test or Javadoc) is configured to run a different JDK, verify further. Selecting a compiler toolchain **does not mean** every third-party plugin automatically obeys it.

### 8.2. Maven Does Not Auto-Download JDK 27 via `select-jdk-toolchain` Alone

The Toolchains Plugin **discovers/selects existing JDKs** matching criteria; it is not a JDK downloader like Gradle's toolchain resolver. Therefore, CI needs to:

1. Install/provide JDK 27 via a controlled machine image, package manager, or build environment.
2. Ensure Maven can discover the installation.
3. Select a toolchain matching Java 27.
4. Verify the actual compiler and test runtime.

If multiple JDKs share major version 27, selection can rely on additional criteria for vendor, version, environment, and comparator. For exact patch/vendor control to reproduce builds, add explicit JDK provisioning policies at the CI/infra layer.

### 8.3. Checking Which JDKs Maven Sees

~~~~text
mvn --version

mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains

mvn -X compile
~~~~

**Explanation:**

- `mvn --version`: the JVM **currently running Maven**.
- `display-discovered-jdk-toolchains`: JDKs the Maven Toolchains Plugin **can discover**.
- `mvn -X compile`: verbose debug log to see the selected Maven plugin/toolchain, compiler, and flags.

Execute these commands in a directory with a valid `pom.xml` (except `mvn --version`, which can run anywhere). Do not keep debug logging permanently enabled in CI if logs may expose paths or sensitive configuration; enable it only for diagnostics.

### 8.4. Maven Surefire and the Test JVM

According to the **Maven Surefire Plugin** documentation, when a POM has selected a main toolchain using the Toolchains Plugin, Surefire can use the selected toolchain as the test execution JVM. It also supports its own `<jdkToolchain>` when tests need to run on a different JDK.

Therefore, if building with `--release 27` while Maven runs on JDK 21, **you must not run Java 27 test classes on JDK 21**. Verify that the forked test JVM is JDK 27 and that your Surefire/Failsafe version supports the actual environment. Run `mvn test` or `mvn verify` and inspect logs during migration.

Source: [Maven Surefire — Using Maven Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains), [Maven Toolchains Plugin — JDK Discovery](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html).

## 9. A Starting `pom.xml` Example

This is a **complete illustrative POM** for a simple Java 27 application using **Maven 3**. When adapting to a real project, change groupId/artifactId/version and add dependencies/plugins as needed:

~~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>java27-app</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>27</maven.compiler.release>
        <toolchain.jdk.version>[27,28)</toolchain.jdk.version>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-toolchains-plugin</artifactId>
                <version>3.3.0</version>
                <executions>
                    <execution>
                        <goals>
                            <goal>select-jdk-toolchain</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
                <configuration>
                    <release>27</release>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~~

This example can be used with the standard Maven project layout:

~~~~text
java27-app/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── App.java
~~~~

Contents of `src/main/java/com/example/App.java` to try:

~~~~java
package com.example;

import java.util.List;
import java.util.stream.Gatherers;

public class App {
    public static void main(String[] args) {
        System.out.println(List.of(1, 2, 3, 4, 5)
                .stream()
                .gather(Gatherers.windowFixed(2))
                .toList());
    }
}
~~~~

With **Maven installed** and **JDK 27 discovered by the tool**:

~~~~text
mvn clean package
~~~~

**Expectation:** The Toolchains plugin selects JDK 27 before the Compiler Plugin compiles; `App.class` is produced with release 27. `mvn package` builds a JAR per default packaging configuration, but **does not automatically generate an executable/fat JAR containing Main-Class and all dependencies**. To run with `java -jar`, you must configure the manifest/packaging plugin accordingly.

If you just want to test the compiled class in the example, run:

~~~~text
java -cp target/classes com.example.App
~~~~

This `java` command must point to a **Java 27 or compatible newer runtime**; it is not automatically controlled by the Maven toolchain just because `mvn package` ran earlier. Running a command in the terminal and Maven selecting `javac` are two separate things.

## 10. Source Compatibility Is Not Enough: Dependencies, Plugins, and Runtime

### 10.1. Dependencies Can Require a Higher Java Version

Suppose your code is compiled with `javac --release 21` on JDK 27, yet uses a third-party library built with `--release 27`. **The application code's compiler release does not downgrade that library's bytecode**.

~~~~text
app.jar: Java 21 class files
    |
    +--> library.jar: Java 27 class files
             |
             v
    Server only has Java 21
             |
             v
    Risk of UnsupportedClassVersionError when loading library class
~~~~

Therefore, distinguish:

| Component | Separate Constraint to Verify |
| --- | --- |
| Project's Java code | `--release` for `JavaCompile`/Compiler Plugin |
| Dependency JARs | Minimum Java release and class-file versions of libraries |
| Runtime JVM | Actual version running the application |
| Build plugins | Gradle/Maven version and JVM of the build process |
| Annotation processors | Ability to run on the compiler/JDK and generate valid code |
| Test tools | Engine, compiler support, bytecode agents/instrumentation |
| Native libraries | OS, architecture, ABI, JNI/FFM, and compatible runtime |

Do not label the entire artifact "Java 21 compatible" just because **one module** was built with release 21. You must check the **entire runtime dependency graph** and packaging process.

### 10.2. `--release` Protects Platform APIs, Not Every Library on the Classpath

`--release` prevents code from using JDK/Java SE APIs from a **release newer than the target**. However, it does not automatically check whether a dependency contains:

- Class files compiled for a newer Java version.
- `Class.forName` or reflection calls to APIs only present on newer Java.
- Native libraries supporting only different architectures.
- Resources/configs using incompatible runtime features.
- Behavior sequences relying on a specific JVM/vendor quirk.

The way to verify is to **test on the target runtime** with the actual dependency set. If supporting multiple Java releases, maintain a CI matrix across those versions.

### 10.3. Internal JDK APIs Are Not a Substitute for Toolchains

Internal classes like `jdk.internal.*` and non-exported packages **are not stable compatibility APIs** for application use. With `--release`, `javac` exposes only the appropriate platform APIs for that release and restricts ways of breaking encapsulation to access internal classes.

Do not "fix" a Java 27 build by adding blanket `--add-exports`/`--add-opens` if a library relies on internal APIs; evaluate whether the library has a Java 27-compatible release using published APIs.

### 10.4. Annotation Processors and Bytecode Instrumentation

Java 27 builds often involve tools such as:

- Annotation processors generating Java sources/classes.
- Coverage tools or bytecode manipulators.
- Test mocking/instrumentation frameworks.
- Static analyzers, style checkers.
- IDE compilers and integrated annotation processing.

These tools may need updates to read/write class-file version 71 or recognize new syntax/constructs. **Compiler support for Java 27 does not automatically mean every plugin supports Java 27**. Gradle release notes also note that some third-party tools do not yet support Java 27 at the exact moment Gradle begins supporting it.

When upgrading the JDK:

1. Upgrade Gradle/Maven/Compiler Plugin to compatible versions.
2. Verify toolchain resolution on developer machines and CI.
3. Upgrade processor/instrumentation plugins according to official release notes.
4. Compile both main and test sources.
5. Run the test suite on JVM 27 and smoke-test the packaged artifact.

## 11. IDE, Local, and CI: The Same Build Contract

### 11.1. IDEs Have Multiple Different "Java Versions"

In modern IDEs, you can configure:

| IDE Setting | Affected Target |
| --- | --- |
| **Project SDK** | Language model support, code completion, and some IDE features |
| **Gradle JVM** | JVM running Gradle import/build/daemon inside the IDE |
| **Maven runner JDK** | JVM running Maven from the IDE |
| **Java compiler bytecode target** | Output when the IDE compiles with its own mechanism |
| **Test Run Configuration JRE** | Runtime for tests or applications launched from the IDE |

If the IDE uses its own compiler rather than delegating to Gradle/Maven, IDE settings may diverge from the official build. For projects with a wrapper, **delegate build/test execution to the build tool** per team convention to reduce drift.

Common pitfall: the IDE recognizes Java 27 and allows writing code using new APIs, while CI executes Gradle/Maven on a different compiler and rejects the code. This is why **versions belong in project configuration**, not only in IDE settings.

### 11.2. Pre-Compile CI Checklist

A pipeline supporting Java 27 can perform these steps:

1. Check out the right source revision and verify wrappers/scripts.
2. Provide JDK 27 via an approved image/toolchain resolver.
3. Verify the JVM running the build tool and the JDK used for compilation.
4. Resolve dependencies/plugins from controlled repositories.
5. Compile/test/package using the pinned wrapper or Maven version.
6. Inspect output class-file versions when needed.
7. Run smoke tests using the **JVM used in production**.
8. Publish the artifact along with metadata about target runtime and dependency versions.

Do not use `java --version` **alone** as proof that `javac --release 27` was applied.

### 11.3. Example Verification Steps for Gradle on CI

~~~~text
# CI has been provisioned with JDK 27 or an appropriate resolver config.
java --version
javac --version

./gradlew --version
./gradlew -q javaToolchains

# Build/test from source using wrapper:
./gradlew clean test
./gradlew build

# If build.gradle.kts in the example declares release 27:
./gradlew compileJava --info
~~~~

These commands are **guidelines**, not commands required to be run on this lesson's repository. On Windows, replace `./gradlew` with `.\gradlew.bat`. If `java --version` outputs JDK 21 while the compile toolchain is configured and selects JDK 27, that is not necessarily an error; check whether the CI environment intentionally separates daemon/runtime from the toolchain.

To inspect the bytecode of a built class (e.g., a project using the Java plugin):

~~~~text
javap -verbose -classpath build/classes/java/main com.example.App
~~~~

Check for `major version: 71` if the class was truly compiled for release 27. The output path may vary if build plugins or source set structures are customized.

### 11.4. Example Maven Verification Steps on CI

~~~~text
mvn --version
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains

# POM declaring Toolchains/Compiler Plugins:
mvn -B -V clean verify

# Inspect a built class:
javap -verbose -classpath target/classes com.example.App
~~~~

`-B` enables batch mode and `-V` displays the Maven version. With Maven Wrapper, use `./mvnw` or `.\mvnw.cmd` instead of `mvn` depending on OS. Importantly, the runtime running `javap` must be new enough to read class-file version 71.

**Do not** assume that successfully selecting a toolchain in the `validate` phase proves every plugin runs on JDK 27. Check test runner, Javadoc, code generator, or custom task logs if they require a specific Java version.

### 11.5. Pinning Wrapper, Plugins, and Repositories

Toolchain version is only one factor of **build reproducibility**. To reduce differences between developers and CI:

- **Gradle:** manage Wrapper distribution, verify distribution checksums when used, pin plugin and dependency versions appropriately.
- **Maven:** manage Maven Wrapper/Maven version, declare versions of compiler/toolchains/test plugins, control dependency versions.
- Only use approved artifact repositories/toolchain download domains; do not allow arbitrary JDK/JAR download sources for every build request.
- Consider dependency lock/verification, SBOM, build attestation, and provenance mechanisms per organization policy.
- Record JDK vendor, update version, OS, and architecture of build agents when debugging bug reproduction.

Do not treat **major=27** as a byte-for-byte reproducibility guarantee. Differences in JDK patch level, locale, timezone, plugins, or dependencies can still produce different behaviors.

## 12. Checking Target Runtime from the Java Program Itself

One way to help smoke tests verify the execution environment is reading `Runtime.version()`:

~~~~java
public class RuntimeVersionCheck {
    public static void main(String[] args) {
        int feature = Runtime.version().feature();
        System.out.println("Java feature version: " + feature);

        if (feature != 27) {
            throw new IllegalStateException(
                    "This test environment requires exactly Java 27");
        }
    }
}
~~~~

The `feature != 27` condition is a **test policy** when you want to test specifically Java 27, not a universal requirement for every application. If a product announces support for runtime **27 or later**, you can use:

~~~~java
if (Runtime.version().feature() < 27) {
    throw new IllegalStateException("Requires Java 27 or later");
}
~~~~

Software built with `--release 27` can run on newer Java versions **if** it remains compatible and dependencies fit, though you must test against all advertised supported runtimes. Do not assume every future Java version will run every Java 27 binary in every environment.

### 12.1. Testing Minimum Version Is Not Testing Full Compatibility

The code above helps detect "running the wrong JVM." It **does not** detect:

- All dependencies using incompatible APIs.
- Behavioral differences in DB drivers or TLS providers.
- Native libraries for the wrong architecture.
- Module access/reflection issues.
- Concurrency issues or JIT/runtime differences.

For production, real end-to-end/smoke tests matching the deployment model are needed, rather than stopping at a version number check.

## 13. Configuration Selection Matrix

| Goal | JDK Toolchain | Compiler Release | Test Runtime | Notes |
| --- | --- | --- | --- | --- |
| Application needs Java 27 only | **27** | **27** | 27 | Default configuration for this lesson |
| Library wants to support Java 21 even though team uses JDK 27 | **27** | **21** | 21 + 27 as appropriate | Verify dependencies support 21 |
| One module requires Java 27, core module supports 21 | Per module | 27 / 21 | Per artifact | Do not force core module up to 27 |
| CI runs Maven on JDK 21, compiles Java 27 code | **27** via toolchains | **27** | 27 | Maven JVM and compiler JVM differ |
| Gradle daemon runs JDK 21, compiles Java 27 | **27** via Gradle toolchain | **27** | 27 | Requires compatible Gradle support |
| Only sets `JAVA_HOME=27`, no toolchain/release | Unconstrained | Unconstrained | Unclear | Hard to repeat across machines |
| Wants Java 27 while compiler is only JDK 21 | Unsuitable | `27` unsupported | — | Must provide a Java 27 compiler |

To choose correctly, start from the **product's runtime contract**, then determine the toolchain and release. Do not choose a release based on whichever JDK happens to be "installed closest."

## 14. Troubleshooting Common Errors

### 14.1. `invalid target release: 27` or `release version 27 not supported`

**Symptom:** the compiler rejects the Java 27 target even though the POM/Gradle script declared 27.

**Common causes:**

- The actual compiler is a JDK **older than 27**.
- Gradle/Maven failed to select a JDK 27 toolchain and fell back to the build JVM's compiler.
- The IDE uses a different Java compiler than the CLI.
- A plugin does not support the Java 27 release or passes incorrect flags.

**How to investigate:**

~~~~text
javac --version
java --version

# Gradle
./gradlew --version
./gradlew -q javaToolchains
./gradlew compileJava --info

# Maven
mvn --version
mvn org.apache.maven.plugins:maven-toolchains-plugin:3.3.0:display-discovered-jdk-toolchains
mvn -X compile
~~~~

**How to fix:** provide an actual JDK 27 and select it via a supported toolchain, or upgrade to a compatible build tool. Do not change `--release 27` down to 21 just to make a build temporarily pass if the product must use Java 27.

### 14.2. Gradle Reports No Matching Toolchain Found

Example error messages typically mean "No matching toolchains found" or "No locally installed toolchains match requested specification".

Check in order:

1. Is JDK 27 installed on the machine/CI?
2. Does `./gradlew -q javaToolchains` detect the JDK 27 installation?
3. Does the JDK path point to a **full JDK** or only a JRE?
4. If auto-download is desired, is a **toolchain resolver repository** configured in Gradle settings?
5. Do network and artifact download permissions allow it?
6. Does the Gradle version support Java 27?
7. Has the Gradle daemon cached an old JDK configuration?

Do not fix this by randomly deleting Gradle caches or adding an untrusted download URL. Inspect the discovery/provisioning error clearly and fix the true cause.

### 14.3. Maven `mvn --version` Reports JDK 21 Even Though POM Selects 27

This is **not necessarily wrong**: the Maven Toolchains Plugin can select compiler JDK 27 separately from the JVM running Maven. Confirm `select-jdk-toolchain` executes in the `validate` phase and that the Maven Compiler Plugin uses the selected toolchain.

However, if a particular build/test plugin **does not support toolchains**, it may still run on JDK 21 and fail on Java 27 code. That is a plugin/task-specific issue; do not assume the entire Maven build ran on JDK 27.

### 14.4. `UnsupportedClassVersionError` at Runtime

An older runtime may report encountering class-file major version **71** while only supporting up to a lower major version.

Example:

~~~~text
Application compiled with release 27
          |
          v
    java -version -> 21
          |
          v
UnsupportedClassVersionError
~~~~

**Resolution:** run the application on a **Java 27**-compatible JVM, or change the release target and dependencies if the product contract truly only requires a lower Java version. You cannot fix this with `-Xmx`, changing the classpath arbitrarily, or renaming the JAR.

Note that sometimes **a dependency itself**, rather than classes compiled by the project, carries the higher class-file version. Read the class name in the error message and inspect the entire dependency graph.

### 14.5. Build Succeeds but Tests Fail Due to Java Version

Check:

- The JVM actually used by the test runner (not just the JVM running Maven/Gradle).
- Whether plugins that fork a JVM respect the toolchain.
- Whether unit tests and integration tests have different launch configurations.
- Whether any annotation agent/instrumentation uses a bytecode parser that does not yet support Java 27.
- Whether there are incompatible native dependencies or JDK internal API usages.

**Do not skip all tests with `-DskipTests` or `-x test` and consider the build passing.** That can be used for limited diagnosis, but releasing requires a pipeline tested on the right runtime.

### 14.6. `--release 21` While Code Calls Java 24+ APIs

If the compiler reports it cannot find `Gatherers` when building with `--release 21`, that is usually **correct behavior**: this API was added in a release newer than 21. Decide:

- **Keep Java 21 support:** replace the code with APIs available in Java 21 or a compatible implementation.
- **Move product to Java 27:** change the target contract to 27, upgrade dependencies and CI/runtime, and test.

Do not switch to `--source 21 --target 21` to bypass API checks. That can produce an artifact that appears Java 21-compatible but blows up with `NoSuchMethodError` or `NoClassDefFoundError` when run on Java 21.

### 14.7. Conflicting Compiler Flags

Do not combine `--release` with `--source` or `--target` as independent compiler options in the same invocation. When a Gradle/Maven plugin configures a release while another plugin adds old flags, **consolidate onto a single policy**.

In Gradle, prefer:

~~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
}
~~~~

In Maven 3:

~~~~xml
<properties>
    <maven.compiler.release>27</maven.compiler.release>
</properties>
~~~~

Do not add redundant `-source`/`-target` flags from a copied legacy configuration unless there is a special compatibility requirement.

## 15. Traps to Avoid When Maintaining Java 27 Configurations

| Trap | Consequence | Correct Practice |
| --- | --- | --- |
| Updating only developer `JAVA_HOME` | CI and IDE may use different JDKs | Declare toolchain and release in the project |
| Setting only `sourceCompatibility=27` | Does not strictly constrain API/target/compiler like `--release` | Use toolchain + `options.release` |
| Setting only `targetCompatibility=27` | Compiler/JDK/APIs may be out of sync | Use `--release` |
| Adding only `maven.compiler.release=27` when Maven uses JDK 21 | JDK 21 compiler does not support release 27 | Select JDK 27 via Maven toolchain |
| Using old Gradle with JDK 27 | Daemon failures or unsupported toolchain | Check compatibility matrix, use compatible Gradle 9.8+ |
| Using Gradle Wrapper without declaring Java toolchain | Gradle version is pinned, but compiler can still vary | Use both Wrapper and toolchain |
| Assuming Gradle always auto-downloads JDKs | Without resolver/repository, provisioning will not run | Configure resolver or pre-install JDK |
| Running only `./gradlew --version` | Only shows JVM running Gradle | Check `javaToolchains` and compile logs |
| Running only `mvn --version` | Only shows JVM running Maven | Check selected toolchain/compiler |
| Setting an overly broad toolchain version range | CI may pick a different major JDK than intended | Use `[27,28)` or equivalent criteria |
| Using `--release 21` while a dependency requires JDK 27 | Java 21 runtime cannot load dependency | Check bytecode and dependency minimum Java |
| Treating compile success as tested on Java 27 | Test runner might use a different JVM | Verify test JVM/smoke deployment |
| Enabling `--enable-preview` to compile errors | Unintentionally ships preview APIs to production | Keep config stable, fix code/version properly |
| Hardcoding JDK installation paths in shared scripts | Fails across OS/CI environments | Use discovery/standardized environment variables |
| Running JDK 27 compiler with old bytecode plugins | Plugins may not understand class file 71 | Check support and upgrade plugins |
| Using JDKs from unverified download sources | Supply-chain risk | Control distribution, checksum, and provenance |
| Not managing Maven/Gradle plugin versions | Build results differ across environments | Pin plugin/wrapper/dependency versions |
| Changing compiler target in a core module to fix another module's error | Breaks core compatibility | Separate release per module and constrain dependencies properly |

## 16. Verifiable Hands-On Exercises

### Exercise A — Distinguishing Compiler JDK from Release

1. Install **JDK 27** in a test environment.
2. Create `ReleaseDemo.java` from section 2.
3. Run `javac --release 27 ReleaseDemo.java`; confirm successful compilation.
4. Run `javap -verbose ReleaseDemo`; verify `major version: 71`.
5. Switch to `--release 21` when compiling source with `Gatherers`; observe the compiler rejecting an API absent from Java 21.

**Expected conclusion:** `--release` not only affects bytecode, it also blocks using platform APIs outside the release contract.

### Exercise B — Gradle Separating Daemon JVM and Toolchain

1. Use a Gradle Wrapper version supporting Java 27.
2. Declare `JavaLanguageVersion.of(27)` in `build.gradle.kts`.
3. Declare `options.release.set(27)`.
4. Run `./gradlew --version` and `./gradlew -q javaToolchains`.
5. Run `./gradlew compileJava --info`.
6. Record the **daemon JVM** and **compiler toolchain** actually used.

**Expected conclusion:** the version running Gradle and the version used by compiler tasks are two properties that must be checked separately.

### Exercise C — Maven Toolchains Plugin

1. Have **JDK 27** available on the machine/CI.
2. Use the POM in section 9 with Maven 3 and the declared plugins.
3. Run `display-discovered-jdk-toolchains`.
4. Run `mvn -B -V clean verify`.
5. Check the `select-jdk-toolchain` log and compiler release.

**Expected conclusion:** Maven can run on a different JVM while the selected compiler remains JDK 27.

### Exercise D — Ensuring Java 21 Compatibility

1. Keep the JDK 27 compiler toolchain.
2. Change the target of a library module from `--release 27` to `--release 21`.
3. Attempt to compile code using `Gatherers`; observe the error because Java 21 lacks this API.
4. Replace with code using only Java 21 APIs.
5. Run the library's tests on JVM 21 and verify all dependencies are compatible.

**Expected conclusion:** blocking newer APIs is a compatibility protection feature, not a "Gradle/Maven problem" to work around.

## 17. Pre-Release Checklist for Java 27

- [ ] Identified the product's actual **minimum supported Java runtime**.
- [ ] Managed Java 27 JDK/compiler available, not just a JRE or ambiguous environment variable.
- [ ] Gradle Wrapper/Maven version supports Java 27.
- [ ] Gradle toolchain or Maven Toolchains Plugin selects JDK 27 properly.
- [ ] Compiler release is explicitly declared via `--release 27` or equivalent plugin configuration.
- [ ] Do not mix `--release` with conflicting source/target flag pairs.
- [ ] IDE, CLI, and CI share a consistent toolchain/compilation policy.
- [ ] Inspected compiler/toolchain logs; not only the JVM running the build tool.
- [ ] Main classes, test classes, and generated classes are compiled with the right target.
- [ ] Test runner and integration/smoke environments use the Java 27 runtime.
- [ ] All runtime dependencies support Java 27 or the advertised minimum release.
- [ ] Annotation processors, bytecode tools, coverage, and test plugins understand Java 27.
- [ ] Class-file version checks performed when compatibility proof is needed.
- [ ] Toolchain provisioning comes from approved repositories/JDK distributions.
- [ ] Gradle/Maven Wrapper and plugin/dependency versions are managed.
- [ ] Preview features are not enabled merely to bypass compiler errors.
- [ ] In multi-module/multi-release builds, each module's target aligns with its published API.
- [ ] CI records enough details to investigate OS, vendor, architecture, and JDK patch discrepancies.
- [ ] Actually tested on the JVM where the artifact will be deployed.

## 18. Official Documentation

- [Oracle Java SE 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `--source`, `--target`, platform API restrictions, and conflicting options.
- [Oracle Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): why preview needs separate opt-in; this lesson does not use preview.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): changes and status of the Java 27 release.
- [Gradle — Java Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Java 27 support for Gradle runtime/toolchains starting at 9.8.0.
- [Gradle 9.8.0 Release Notes](https://docs.gradle.org/9.8.0/release-notes.html): release date and Java 27 support.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): `java.toolchain`, `JavaCompile.options.release`, auto-detection, auto-provisioning, and debugging.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): comparing toolchains, compiler release, and source/target compatibility.
- [Apache Maven — Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html): `maven.compiler.release` and API compatibility.
- [Apache Maven — Compiler Plugin 3.x](https://maven.apache.org/plugins/maven-compiler-plugin/): Compiler Plugin versions and configuration guide.
- [Apache Maven — Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/): selecting a JDK independent of the Maven runtime.
- [Apache Maven — JDK Discovery Mechanism](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk-discovery.html): discovering installations, `toolchain.jdk.version`, and `select-jdk-toolchain`.
- [Apache Maven — Surefire with Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains): JVM used to run unit tests.

**Conclusion:** A reliable **Java 27** project needs more than `java --version` returning 27 on a developer's machine. Declare the **JDK toolchain** to specify which compiler is selected, set **`--release 27`** to constrain language/bytecode/APIs, manage **Gradle/Maven and plugin** versions, and **test on the target runtime** with real dependencies. With Gradle, use `JavaLanguageVersion.of(27)` and `options.release.set(27)` on a supported Gradle version; with Maven 3, use `maven.compiler.release` together with the Maven Toolchains Plugin when selecting JDK 27 independently of the JVM running Maven. Clearly separating **build JVM – compiler JDK – release – test/runtime** is the foundation for avoiding inconsistent builds across IDE, CI, and production.
