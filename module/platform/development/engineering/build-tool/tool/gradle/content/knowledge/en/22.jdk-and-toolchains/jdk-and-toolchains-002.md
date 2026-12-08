# Java Toolchains and Selecting `languageVersion` in Gradle

## 1. Why Are Java Toolchains Needed?

A Java project might be built on a developer's machine running JDK 21, while CI runs JDK 17 and the deployed application is only allowed to run on Java 17. Without explicitly controlling the JDK used by tasks, source code can accidentally use newer Java syntax/APIs or produce bytecode that cannot run on the target JVM.

**Java Toolchains** in Gradle are a mechanism for declaring **the requirements for the Java installation that JVM tasks should use**. Instead of hard-coding a path like `/opt/jdk-17/bin/javac`, you declare:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

Gradle locates a matching installation (JDK 17 when a compiler is needed) from JDKs detected on the machine or a configured JDK provisioning source. Tasks such as `JavaCompile`, `Test`, and `Javadoc` from supporting JVM plugins will use tools from the selected toolchain.

Important point: **`languageVersion` selects the Java toolchain for application build work; it is not the same as the Gradle Daemon's Java version, `java` on `PATH`, or the Java runtime on the production server.**

This lesson walks through: understanding the four Java/JDK contexts, Groovy and Kotlin DSL configuration, a runnable Java 17 example, task-level overrides, vendor constraints, `--release` vs. `sourceCompatibility`, auto-detection/provisioning, CI/multi-project setups, and a practical debugging workflow.

## 2. Four Java Layers You Must Distinguish

| Layer | Responsibility | Source of JVM/JDK selection |
| --- | --- | --- |
| **Gradle client/Launcher JVM** | Starts `gradlew` or `gradle` and communicates with the daemon. | `JAVA_HOME`, Java on PATH, or IDE/launcher. |
| **Gradle Daemon JVM** | Runs build scripts, plugins, and the Gradle build engine. | Daemon JVM criteria, `org.gradle.java.home`, client/Tooling API JVM depending on the environment. |
| **Project/task Java toolchain** | Runs the compiler, test JVM, `JavaExec`, `Javadoc`. | `java.toolchain.languageVersion` or `javaToolchains.*For { ... }`. |
| **Production JVM** | Runs the released application in a container/server. | Runtime image/JDK/JRE managed separately, not installed onto production servers by Gradle. |

A completely valid example:

```text
Gradle Wrapper:           Gradle compatible with Java 21
Gradle Daemon:            JDK 21
java.toolchain:           JDK 17
compileJava:              javac from JDK 17
run/test:                 Java 17 launcher
production Java runtime:  Java 17
```

At the same time, an error can occur if the Gradle Wrapper **cannot run** on the daemon's JVM, even when the compiler toolchain matches. Gradle must be able to run before it can select a toolchain for tasks.

### 2.1. JDK and JRE Are Not the Same

- **JDK** contains `javac`, `javadoc`, and the Java runtime. The `JavaCompile` task normally requires a JDK.
- **JRE/runtime** can execute Java but lacks a compiler. For `Test` or `JavaExec`, a Java launcher may be sufficient depending on Gradle/task requirements.
- **Java toolchain** is a selection description for tools from a matching installation; it is not a separate copy of the compiler embedded inside `build.gradle`.
- **JavaLanguageVersion** represents a major Java version such as 17 or 21, not a specific patch version such as `17.0.10`.

Do not confuse “Java 17 is installed on the machine” with “Gradle detected a valid JDK 17”. Inspect the toolchain list, vendor, location, and `Is JDK`.

## 3. Project-Level Java Toolchain Syntax in Kotlin DSL

**`build.gradle.kts`:**

```kotlin
plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

- `id("java")` applies the core Java plugin and creates the `java` extension.
- `toolchain { ... }` specifies the default requirement for Java tasks.
- `JavaLanguageVersion.of(17)` selects major version Java 17.
- `languageVersion.set(...)` uses the Gradle Property API. Some Kotlin DSL documentation versions allow `languageVersion = JavaLanguageVersion.of(17)`; using `set` makes the Property type explicit.

### 3.1. Equivalent Groovy DSL Form

**`build.gradle`:**

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Groovy and Kotlin differ in syntax but share the same meaning. When converting between DSLs, do not put lines like `id 'java'` into a `*.gradle.kts` file, and do not confuse `.set(...)` syntax with Java code.

### 3.2. Which Projects Can Apply This Configuration?

Java toolchains on the `java` extension are typically available when using `java`, `java-library`, `application`, or a compatible JVM plugin. If a build does not apply a plugin that creates the `java` extension, Gradle may fail because it cannot find the `java` block.

When using Kotlin, Groovy, Scala, or Android plugins, **do not assume all compiler/test tasks automatically follow the same Java toolchain property**. Those ecosystems also have Kotlin JVM targets, Android `compileOptions`, custom task implementations, and separate support matrices. Check the documentation for the plugins and Gradle Wrapper in use.

## 4. What Does `languageVersion` Actually Request?

With `JavaLanguageVersion.of(17)`, Gradle looks for a Java installation matching **major version 17**. It does not automatically:

- Set `JAVA_HOME=17` for the whole operating system.
- Switch the running Gradle Daemon's JVM to Java 17.
- Pick an exact patch JDK `17.0.x` across every machine.
- Force every process spawned by a custom task to use Java 17.
- Change a Docker runtime image to Java 17.
- Download a JDK from the Internet when no toolchain download resolver/repository is configured.

Instead, the project toolchain lets Gradle manage the tools for supporting Java tasks and feeds that information into caching/up-to-date checks when plugins integrate properly.

**Example:** Having the Daemon run on JDK 21 while `compileJava` uses the JDK 17 compiler is an intentional, supported setup. In this situation, `System.getProperty("java.version")` in a build script can differ from `Runtime.version().feature()` of the Java program executed by `JavaExec`.

## 5. Complete Runnable Example: Java 17 Application

The following exercise uses a Java 17 record, Gradle's built-in `application` plugin, and **requires no Internet dependencies**. The machine only needs a Gradle Wrapper supporting Java 17 along with a JDK 17 that is detected or provisionable per policy.

### 5.1. Directory Tree

```text
toolchain-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
```

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "toolchain-lab"
```

**`build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}
```

**`src/main/java/demo/Main.java`:**

```java
package demo;

public record Main(String message) {
    public static void main(String[] args) {
        Main example = new Main("Hello from Java 17 toolchain");
        System.out.println(example.message());
        System.out.println("runtime.major=" + Runtime.version().feature());
    }
}
```

This is valid Java code: `record` is a supported type in Java 17 and can contain `public static void main(String[] args)`. The filename `Main.java`, package `demo`, and `application.mainClass` match.

### 5.2. How to Run

From the root directory containing the Gradle Wrapper:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew compileJava
./gradlew -q run
```

When the project toolchain/launcher for `run` is Java 17, **the stdout printed by the program is**:

```text
Hello from Java 17 toolchain
runtime.major=17
```

`./gradlew -q javaToolchains` lists the JDKs Gradle detects, with no fixed stdout because it varies by machine. `./gradlew --version` prints Gradle/JVM info and is **not** guaranteed to match `compileJava`'s compiler.

On Windows, use `gradlew.bat` or `.\gradlew.bat`. If creating a project from scratch without a Gradle Wrapper, you can run `gradle wrapper` with a pre-installed Gradle and then use the wrapper thereafter. Keep the Wrapper files in version control for CI and all developers.

### 5.3. Groovy DSL Running the Same Java Source

Use **`settings.gradle`** instead of Kotlin Settings:

```groovy
rootProject.name = 'toolchain-lab'
```

Use **`build.gradle`** instead of the Kotlin build script:

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}
```

`src/main/java/demo/Main.java` stays unchanged. The two DSLs are **alternatives**; do not mix Groovy and Kotlin syntax in the same build script. With a Java 17 JDK/launcher, the stdout of `run` remains the two lines above.

### 5.4. Manual `javac`/`java` vs. Gradle

If your shell is using JDK 17, you can test independently:

```bash
mkdir -p out
javac --release 17 -d out src/main/java/demo/Main.java
java -cp out demo.Main
```

If the `java` command runs on JDK/JRE 17, the output is also:

```text
Hello from Java 17 toolchain
runtime.major=17
```

However, if `PATH` points to Java 21, the second line will be `runtime.major=21` even though you compiled with `--release 17`. `--release` controls compiler output, **not which runtime the `java` command picks**. With Gradle, task toolchains/launchers control this much better.

## 6. Custom `JavaExec` with a `JavaLauncher` from the Toolchain

When a custom `JavaExec` task must run specifically on Java 17, bind `javaLauncher` explicitly.

**Add to the demo's `build.gradle.kts`:**

```kotlin
tasks.register<JavaExec>("runWith17") {
    group = "verification"
    description = "Run demo on Java 17"

    mainClass.set("demo.Main")
    classpath = sourceSets["main"].runtimeClasspath

    javaLauncher.set(
        javaToolchains.launcherFor {
            languageVersion.set(JavaLanguageVersion.of(17))
        }
    )
}
```

**Groovy:**

```groovy
tasks.register('runWith17', JavaExec) {
    group = 'verification'
    description = 'Run demo on Java 17'

    mainClass = 'demo.Main'
    classpath = sourceSets.main.runtimeClasspath

    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

Run:

```bash
./gradlew -q runWith17
```

Stdout:

```text
Hello from Java 17 toolchain
runtime.major=17
```

`javaToolchains.launcherFor { ... }` returns `Provider<JavaLauncher>`. Gradle resolves the Provider and picks a matching installation when needed. `classpath = sourceSets["main"].runtimeClasspath` passes the Java compilation output and runtime dependencies of the source set to the new JVM; `JavaExec` does not automatically run inside the Gradle Daemon JVM.

**Do not call `launcher.get()` at script configuration level just to extract an absolute path** when the `javaLauncher` property accepts a Provider. Avoid hard-coding `C:\Program Files\Java\...` or `/usr/lib/jvm/...` in shared build scripts across machines.

## 7. `JavaToolchainService`: `JavaCompiler`, `JavaLauncher`, `JavadocTool`

| Gradle API | Result | Related tasks |
| --- | --- | --- |
| `javaToolchains.compilerFor { ... }` | `Provider<JavaCompiler>` | `JavaCompile.javaCompiler` |
| `javaToolchains.launcherFor { ... }` | `Provider<JavaLauncher>` | `Test.javaLauncher`, `JavaExec.javaLauncher` |
| `javaToolchains.javadocToolFor { ... }` | `Provider<JavadocTool>` | `Javadoc.javadocTool` |

### 7.1. Assigning a Specific Compiler to `JavaCompile`

**Kotlin DSL:**

```kotlin
tasks.withType<JavaCompile>().configureEach {
    javaCompiler.set(
        javaToolchains.compilerFor {
            languageVersion.set(JavaLanguageVersion.of(17))
        }
    )
}
```

**Groovy DSL:**

```groovy
tasks.withType(JavaCompile).configureEach {
    javaCompiler = javaToolchains.compilerFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This is a task-level override. For ordinary projects, configure `java.toolchain` once and let the Java plugin propagate defaults to compile/test/Javadoc; only override when there is a specific reason such as compatibility testing or multiple JDK versions.

### 7.2. Assigning a Launcher to `Test` Tasks

**Kotlin DSL:**

```kotlin
tasks.withType<Test>().configureEach {
    javaLauncher.set(
        javaToolchains.launcherFor {
            languageVersion.set(JavaLanguageVersion.of(17))
        }
    )
}
```

**Groovy DSL:**

```groovy
tasks.withType(Test).configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This snippet selects the test execution JVM; it **does not automatically add JUnit libraries or create test sources**. To run JUnit Jupiter, you also need the framework dependencies and `useJUnitPlatform()`, for example:

```kotlin
repositories {
    mavenCentral()
}
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

The JUnit snippet is a conditional extension: Maven Central must be reachable, test classes must be valid, and JUnit/Gradle versions must be compatible. Do not confuse selecting a test toolchain with configuring the test framework.

### 7.3. Using `JavadocTool`

**Kotlin:**

```kotlin
tasks.withType<Javadoc>().configureEach {
    javadocTool.set(
        javaToolchains.javadocToolFor {
            languageVersion.set(JavaLanguageVersion.of(17))
        }
    )
}
```

**Groovy:**

```groovy
tasks.withType(Javadoc).configureEach {
    javadocTool = javaToolchains.javadocToolFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This example demonstrates configuring custom Javadoc tasks to use JDK 17. Tasks created by the Java plugin already inherit the project toolchain; custom third-party tasks do not necessarily integrate automatically.

## 8. `languageVersion` Is a Major Version, Not a JDK Patch

`JavaLanguageVersion.of(17)` means “Java 17”, not “only JDK 17.0.12 from vendor X”. If multiple JDK 17 installations match, Gradle picks one according to the precedence rules of the current Gradle version.

### 8.1. Selecting a Vendor

**Kotlin:**

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
        vendor.set(JvmVendorSpec.ADOPTIUM)
    }
}
```

**Groovy:**

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
        vendor = JvmVendorSpec.ADOPTIUM
    }
}
```

`JvmVendorSpec.ADOPTIUM` expresses a requirement for a specific vendor. You can use `JvmVendorSpec.matching("...")` for vendor names without a predefined constant. Only apply a vendor filter when there is a compatibility/compliance requirement; if CI has JDK 17 from another vendor, the filter can cause Gradle to fail with no matching toolchain.

### 8.2. Selecting a JVM Implementation

Specific example for environments requiring OpenJ9:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
        vendor.set(JvmVendorSpec.IBM)
        implementation.set(JvmImplementation.J9)
    }
}
```

This is a **specialized constraint configuration**, not a default suitable for every JDK 17. It requires a JDK implementation/vendor meeting those conditions. If the environment only has HotSpot, the build can fail when no matching toolchain exists.

### 8.3. A `JavaToolchainSpec` Must Be Valid

Per Gradle 8.0+ API documentation, a toolchain spec is valid if it is **completely empty** or specifies **languageVersion**, with optional vendor/implementation.

An example with only vendor and no languageVersion is invalid:

```kotlin
// Invalid example; do not put into a real build:
java {
    toolchain {
        vendor.set(JvmVendorSpec.ADOPTIUM)
        // Missing languageVersion.
    }
}
```

Fix: specify `languageVersion.set(JavaLanguageVersion.of(17))` alongside the vendor. This avoids an ambiguous request when Gradle selects a JDK.

## 9. Auto-Detection: Where Does Gradle Look for JDKs?

By default, Gradle searches for Java installations across multiple OS-dependent sources, such as:

- Standard JDK installation directories on Linux/macOS/Windows.
- `JAVA_HOME` or configured environment variables.
- JDK managers such as SDKMAN!, asdf, and Jabba (depending on platform/Gradle version).
- Certain IDE-managed Java installations.
- JDKs previously downloaded by Gradle in Gradle User Home.
- Additional paths configured via Gradle properties.

Gradle **does not only check `java` on PATH** when you request a toolchain. If the JDK running the Daemon also satisfies the spec, Gradle may prefer that installation; otherwise, it chooses from the other installations.

### 9.1. Viewing the Actual Toolchain List

```bash
./gradlew -q javaToolchains
```

You should read: `Language Version`, `Vendor`, `Is JDK`, `Installation Path/Location`, `Detected by`, and the status of auto-detection and auto-download. Detailed output varies between developer machines and CI; do not treat example output in documentation as a fixed string for character-by-character matching.

### 9.2. Declaring Installation Paths

Example in `gradle.properties`:

```properties
org.gradle.java.installations.paths=/opt/jdks/jdk-17,/opt/jdks/jdk-21
```

These are **illustrative paths**. They must point to real Java installations; Gradle treats these directories as candidates and does not recursively search arbitrarily deep subdirectories. If auto-detection remains enabled, custom entries do not automatically outrank other JDKs just because they are listed first.

If CI provides environment variables pointing to JDK homes:

```properties
org.gradle.java.installations.fromEnv=JDK17_HOME,JDK21_HOME
```

Gradle reads the values of those environment variables (if present) as candidate installation sources. This line does not set the variables or download JDKs itself.

### 9.3. Purposefully Disabling Auto-Detection

```properties
org.gradle.java.installations.auto-detect=false
```

When disabled, you must supply valid installation paths or another JDK source; otherwise `languageVersion=17` may fail to locate a JDK even if one is installed in a directory Gradle no longer scans automatically.

## 10. Auto-Provisioning: A Missing JDK Does Not Mean Automatic Download

If no matching installation exists, Gradle can download a JDK, **but only when toolchain download repositories/resolvers are configured**. Not every machine with Internet access automatically downloads a JDK just from `languageVersion.of(17)`.

### 10.1. Settings Plugin for Provisioning Toolchains

Current Gradle documentation uses the Foojay resolver convention as an example. When an organization permits downloading JDKs from that source, it can be configured in **Settings**:

**`settings.gradle.kts`:**

```kotlin
plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

rootProject.name = "toolchain-lab"
```

**Groovy `settings.gradle`:**

```groovy
plugins {
    id 'org.gradle.toolchains.foojay-resolver-convention' version '1.0.0'
}

rootProject.name = 'toolchain-lab'
```

This is an **external Settings plugin**. The plugin itself must be resolvable from a plugin repository; Gradle/JDK/network requirements must be met. Version `1.0.0` is an example from Gradle documentation; verify compatibility with your current Wrapper when applying it to a real project.

Organizations can use a **custom resolver plugin** to restrict JDK sources, policies, and credentials. With a valid JDK 17 already installed on the machine, the exercise in section 5 does not strictly require Foojay.

### 10.2. `toolchainManagement` Differs from Project Repositories

`toolchainManagement { jvm { javaRepositories { ... } } }` in Settings manages resolver repositories for **JDK installations**. It is distinct from `pluginManagement.repositories` (which downloads Gradle plugins) and `dependencyResolutionManagement.repositories` (which downloads Java libraries).

A custom toolchain resolver can configure `resolverClass` and authentication for JDK downloads. You cannot add `mavenCentral()` to project `repositories` and treat it as a Java 17 JDK download source.

### 10.3. Disabling Auto-Provisioning

`gradle.properties`:

```properties
org.gradle.java.installations.auto-download=false
```

Once disabled, the build requires a local JDK satisfying the spec. This is appropriate for air-gapped CI, provided the team pre-provisions JDKs in the runner/image.

Even when configured, Gradle auto-provisioning **is not an auto-updater for patching installed JDKs**. It typically downloads a JDK when no local match exists and reuses the installation in Gradle User Home. Security patching/rotation requires a separate JDK management process.

## 11. `languageVersion` and `--release` Answer Two Different Questions

`languageVersion` decides **which compiler/JDK** is used. `options.release` decides the **language level, class-file target, and Java standard APIs** the compiler is allowed to use.

| Mechanism | Selects compiler JDK? | Selects bytecode/source target? | Restricts using JDK APIs newer than target? |
| --- | --- | --- | --- |
| `java.toolchain.languageVersion = 17` | Yes, Java 17 compiler if spec matches. | Defaults to matching the compiler/toolchain unless overridden. | Does not emulate Java 11 APIs. |
| `options.release = 11` | No. | Yes, compiles as `javac --release 11`. | Yes, restricts to compatible Java 11 platform APIs. |
| `sourceCompatibility` | No. | Source language level. | Not sufficient. |
| `targetCompatibility` | No. | Bytecode version. | Not sufficient. |
| `JAVA_HOME` | May influence Java running Gradle (not an explicit toolchain). | Does not reliably control all task targets. | No. |

### 11.1. Java 17 Compiler, Java 11 Bytecode

**Kotlin DSL — separate Java project, not using the Java 17 record source from section 5:**

```kotlin
plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(11)
}
```

**Groovy DSL:**

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 11
}
```

Gradle uses the JDK 17 compiler but compiles code with `--release 11`. Java 17 `record` code is **invalid** in a project targeting Java 11, and having the build fail in that case is proper compatibility enforcement.

A valid Java 11 source to test separately:

```java
package demo;

public final class Legacy {
    private Legacy() {
    }

    public static void main(String[] args) {
        System.out.println("  Gradle Java 11  ".strip());
    }
}
```

Save the file as `src/main/java/demo/Legacy.java` and verify directly with the JDK 17 compiler:

```bash
mkdir -p out
javac --release 11 -d out src/main/java/demo/Legacy.java
java -cp out demo.Legacy
```

Stdout on a Java 11 or newer runtime:

```text
Gradle Java 11
```

`String.strip()` was added in Java 11, so it fits `--release 11`. Replacing it with a Java 17-only API causes the compiler under `--release 11` to reject it even though `javac` itself is invoked from JDK 17.

### 11.2. Why Are `sourceCompatibility`/`targetCompatibility` Insufficient?

An older build might set:

```kotlin
java {
    sourceCompatibility = JavaVersion.VERSION_11
    targetCompatibility = JavaVersion.VERSION_11
}
```

This controls source/bytecode levels, but if a newer compiler is used, the code can reference a Java 17 API missing in Java 11 because the platform classpath is not fully constrained. The program can then hit `NoSuchMethodError` on a Java 11 runtime. `--release` avoids this risk by constraining Java platform APIs to the target release.

**Note:** `JavaVersion.VERSION_11` (Gradle's `JavaVersion`) and `JavaLanguageVersion.of(11)` (Java toolchain spec) are different types/mechanisms.

### 11.3. Do Not Request a Release Higher Than the Compiler Supports

If only a JDK 17 compiler toolchain is available but `options.release.set(21)` is set, `javac` 17 cannot compile for release 21. Gradle or the compiler will fail with an error such as `release version 21 not supported`. Use a JDK 21+ compiler or lower the target per requirements.

## 12. The JDK Running Gradle Is Not the JDK Compiling the Application

`JAVA_HOME` and Java on `PATH` typically affect the JVM starting the Gradle client. The Gradle Daemon can choose a Java installation via `org.gradle.java.home` or **Daemon JVM criteria**. However, a project with toolchain 17 can still use a Java 17 compiler/launcher even when the Daemon runs Java 21.

To inspect:

```bash
./gradlew --version
java -version
javac -version
./gradlew -q javaToolchains
```

- `./gradlew --version` reports the Gradle version and launcher/daemon JVM as formatted by that version.
- `java -version` and `javac -version` are the executables found by the shell; they are not guaranteed to match `JavaCompile`'s toolchain.
- `javaToolchains` lists the Java installations Gradle knows about, including installations outside `PATH`.
- `./gradlew compileJava --info` helps inspect compiler/task selection when debugging.

### 12.1. Daemon JVM Criteria (Modern Gradle)

Gradle supports a dedicated mechanism to lock down the JVM running the Daemon. On supported Gradle versions, you can run:

```bash
./gradlew updateDaemonJvm --jvm-version=17
```

This task creates/updates `gradle/gradle-daemon-jvm.properties`. Some cases require configured toolchain download repositories to generate URLs; do not treat this command as mandatory for simple Java 17 exercises.

When Daemon JVM criteria are configured, Gradle can prioritize them over `JAVA_HOME` and `org.gradle.java.home`. However, it **does not** alter Java task `options.release`/targets and is only available in supported Gradle versions. Consult the Daemon documentation for your exact Gradle Wrapper.

## 13. Selecting Different Toolchains in a Multi-Project Build

A Gradle multi-project build can have a `:lib` module needing Java 17 and `:app` using Java 21.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "multi-jdk-lab"
include(":lib", ":app")
```

**`lib/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

**`app/build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

application {
    mainClass.set("demo.App")
}

dependencies {
    implementation(project(":lib"))
}
```

This is a **conditional configuration sample**, not a complete app: `demo.App` source and JDK 21 are required to run it. A Java 21 app can consume a library compiled for Java 17 when variants/bytecode/APIs are compatible. The reverse is generally false: a Java 17 app cannot run Java 21-only bytecode, and Gradle variant matching can flag the mismatch early.

### 13.1. Equivalent Groovy DSL for Module Toolchains

**`lib/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

**`app/build.gradle`:**

```groovy
plugins {
    id 'application'
}
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
application {
    mainClass = 'demo.App'
}
dependencies {
    implementation project(':lib')
}
```

A build should only apply a shared convention toolchain where appropriate for the project type. Do not force the `java` extension onto subprojects without the Java plugin merely to standardize JDKs across a repository.

## 14. Compile Once, Test on Multiple Java Runtimes

A library compiled for Java 17 may need to be tested on both Java 17 and Java 21. The `Test` task's toolchain determines the JVM running tests, while the compiler target must stay compatible with the lowest JVM you intend to test on.

Example custom `Test` task on Java 21 (**requires test classes and framework already configured**):

**Kotlin DSL:**

```kotlin
tasks.register<Test>("testOn21") {
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    javaLauncher.set(
        javaToolchains.launcherFor {
            languageVersion.set(JavaLanguageVersion.of(21))
        }
    )
    useJUnitPlatform()
}
```

**Groovy DSL:**

```groovy
tasks.register('testOn21', Test) {
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
    useJUnitPlatform()
}
```

If the project has JUnit Jupiter dependencies and valid test sources, run:

```bash
./gradlew test
./gradlew testOn21
```

Task `testOn21` requests a Java 21 launcher; the default `test` task uses the project's Java toolchain if an integrating plugin is applied. **There is no fixed stdout** because test frameworks and test code vary by project.

Do not simply switch `javaLauncher` to Java 17 if test classes were compiled targeting Java 21. Runtime 17 would throw `UnsupportedClassVersionError`; control `options.release`/compile toolchain first.

## 15. Gradle Versions and the Java Compatibility Matrix

Each Gradle version has a compatibility matrix for **running Gradle** and for **using Java toolchains to compile/test**. Those are two separate columns. Current Gradle documentation includes examples such as:

| Java | Toolchain support since | Running Gradle on this JVM since |
| --- | --- | --- |
| 17 | Gradle 7.3 | Gradle 7.3 |
| 21 | Gradle 8.4 | Gradle 8.5 |
| 25 | Gradle 9.1.0 | Gradle 9.1.0 |

Check the [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) for your exact Wrapper rather than assuming the newest Java version works with any Gradle version.

For example, an older Gradle release can support Java 21 as a **compile/test toolchain** before supporting Java 21 to **run the Daemon**. `java.toolchain` cannot fix an incompatible Gradle daemon runtime. If you need to upgrade the JDK running Gradle, verify plugins and upgrade the Wrapper according to the matrix.

### 15.1. Actual Production Java Target

If the product runs on Java 17 in production:
- Use a Java 17 toolchain for compiling/testing, or a newer compiler + `options.release=17`.
- Test on a Java 17 runtime, not just JDK 21.
- Verify that transitive dependencies have Java 17-compatible bytecode.
- Do not use `--release 21` for an artifact that must run on Java 17.
- For multi-release JARs or JNI/native modules, also verify real runtime behavior.

## 16. CI, Docker, and IDEs

### 16.1. CI Without Network Access to Download JDKs

If a CI runner only has JDK 21 while the build needs a Java 17 toolchain, it may fail with no matching toolchain. Valid options:

1. Pre-install JDK 17 in the runner/CI image.
2. Provide installation paths or environment variables (`org.gradle.java.installations.paths`/`fromEnv`).
3. Enable an approved toolchain resolver/provisioning if network and organization policy permit.
4. Do not arbitrarily change `languageVersion=21` just to bypass the error if the product requires Java 17.

If the organization requires hermetic builds, disable auto-download after ensuring the local toolchain exists.

### 16.2. Docker Build and Runtime Are Two Different Images

The build stage may run Gradle/Java 21 and compile with toolchain 17; the runtime stage must still use a Java image matching the application's bytecode/APIs. `languageVersion.set(JavaLanguageVersion.of(17))` **does not change the Docker runtime base image to Java 17**.

### 16.3. IntelliJ IDEA, Eclipse, and CLI

IDEs can have their own **Project SDK**, **Gradle JVM**, and toolchain info imported from the Gradle build. They do not always match. When IDE builds differ from the CLI:

- Select the repository's Gradle Wrapper.
- Check Gradle JVM in the IDE and the JDK running the Gradle Daemon.
- Run Gradle tasks `javaToolchains`/`compileJava --info` from the IDE/terminal.
- Verify the Java toolchain and Java target settings for the specific module.
- Compare environment variables/paths/resolvers between the IDE and terminal.

## 17. Common Errors and Diagnostics

| Error/symptom | Possible cause | Fix direction |
| --- | --- | --- |
| `No matching toolchains found` | Requested Java version/vendor/implementation not detected. | Run `javaToolchains`; install the right JDK or configure a resolver. |
| `toolchain download repositories have not been configured` | Missing toolchain resolver when no local JDK matches. | Provision a local JDK or configure a Settings toolchain resolver. |
| Only Java 17 **JRE** detected | No `javac` for compile tasks. | Install a Java 17 JDK; check `Is JDK`. |
| `Invalid JavaToolchainSpec` | Vendor/implementation configured without `languageVersion`. | Add `JavaLanguageVersion.of(...)`. |
| `error: release version 21 not supported` | JDK 17 compiler requested to use `--release 21`. | Use a JDK 21 compiler or lower the release. |
| `record is not supported in -source 11` | Java 17 code with `options.release=11`. | Use code compatible with the release or adjust the target intentionally. |
| `UnsupportedClassVersionError` | Runtime JVM is older than class-file version. | Compile for a lower target or upgrade to a compatible runtime. |
| `NoSuchMethodError` only on Java 11 | Compiled with a newer API because source/target did not constrain APIs. | Use `options.release` and test on Java 11. |
| `runtime.major=21` instead of 17 | `JavaExec`/launcher task not using the Java 17 toolchain. | Set `javaLauncher` from `javaToolchains.launcherFor`; inspect plugins/tasks. |
| Gradle fails to run on a new JDK | Wrapper incompatible with the daemon's Java. | Check `--version`/compatibility matrix; update Wrapper/JVM accordingly. |
| JDK 17 is installed but Gradle does not see it | Auto-detection disabled, wrong path, or vendor filter. | Check `javaToolchains` and `fromEnv`/`paths`. |
| CI hits 401/403 or fails to download JDK | Resolver network/credentials/proxy/policy. | Use an approved mirror, credentials, or pre-installed JDK. |
| `JavaCompile` works but tests fail on JVM | Mismatched `Test.javaLauncher`/target versions. | Compare compiler release, Java launcher, and target runtime. |
| After changing JDKs, Gradle keeps using the old installation | Daemon cache/env stale. | Inspect output; consider `./gradlew --stop` and retry. |
| `JvmVendorSpec.ADOPTIUM` fails the build | Only a different vendor's JDK is present. | Install the requested vendor or remove the constraint if unnecessary. |
| Kotlin/Android plugin targets differ from Java | Plugins have their own JVM target/`compileOptions`. | Align settings per the corresponding plugin documentation. |

### 17.1. Quick Debug Checklist

1. Identify which layer is wrong: launcher/daemon, compiler, test/`JavaExec`, or production JVM?
2. Check `./gradlew --version` and the compatibility matrix.
3. Run `./gradlew -q javaToolchains` and inspect vendor/location/version and `Is JDK`.
4. Verify `languageVersion` in the right module and any `javaCompiler`/`javaLauncher` overrides.
5. Check `options.release` and `sourceCompatibility`/`targetCompatibility` if older runtimes must be supported.
6. Run `./gradlew compileJava --info` and the `JavaExec`/test task.
7. If a JDK is missing, inspect `toolchainManagement`/resolvers, Java installation paths, and the CI image.
8. Run the application on the minimum production JVM; verify bytecode/APIs and dependencies.
9. Document the chosen JDK/Wrapper/policy in team docs and CI.

## 18. Guidelines for Real Projects

- **Prefer project-level toolchains** when a Java project needs a specific major JDK.
- **Choose the major version based on runtime and API requirements**, not the newest JDK on a laptop.
- **Use `options.release` for strict compatibility** with Java runtimes older than the compiler.
- **Use `javaCompiler`/`javaLauncher`/`javadocTool` providers** when a task needs an override; never concatenate Java executable paths manually.
- **Do not pin vendor/implementation unless truly required**, and do not mistake a major toolchain for security patch pinning.
- **Distinguish Gradle Daemon JVM criteria from Java toolchains**; manage both when reproducible builds are needed.
- **Use the Wrapper in CI**, checking the compatibility matrix and plugins before upgrading versions.
- **In restricted networks**, pre-install JDKs instead of relying on implicit auto-download.
- **Avoid forcing eager toolchain resolution** at configuration time; pass Properties/Providers as task inputs.
- **Test the final runtime**, including the Docker image, Java versions, and transitive dependencies.
- **Respect other JVM plugins**: Kotlin, Android, and Scala may require their own target configurations.

## 19. Quick Reference Table

| Goal | Syntax/tool |
| --- | --- |
| Select JDK 17 for the Java plugin | `java { toolchain { languageVersion.set(JavaLanguageVersion.of(17)) } }` |
| Groovy equivalent | `java { toolchain { languageVersion = JavaLanguageVersion.of(17) } }` |
| Select compiler for a task | `javaToolchains.compilerFor { languageVersion.set(JavaLanguageVersion.of(17)) }` |
| Select runtime for `JavaExec`/`Test` | `javaToolchains.launcherFor { languageVersion.set(JavaLanguageVersion.of(17)) }` |
| Select Javadoc tool | `javaToolchains.javadocToolFor { languageVersion.set(JavaLanguageVersion.of(17)) }` |
| Use compiler 17, Java 11 API/bytecode | `java.toolchain = 17` + `options.release.set(11)` |
| Select vendor | `vendor.set(JvmVendorSpec.ADOPTIUM)` alongside `languageVersion` |
| List detected JDKs | `./gradlew -q javaToolchains` |
| Check JVM running Gradle | `./gradlew --version` |
| Declare JDK locations | `org.gradle.java.installations.paths=...` |
| Read environment JDK homes | `org.gradle.java.installations.fromEnv=JDK17_HOME,JDK21_HOME` |
| Disable auto-detection | `org.gradle.java.installations.auto-detect=false` |
| Disable auto JDK download | `org.gradle.java.installations.auto-download=false` |
| Enable auto JDK download | Apply a Settings resolver plugin such as Foojay (per policy) |
| Pin Gradle Daemon JDK | Daemon JVM criteria/`org.gradle.java.home`; distinct from `java.toolchain` |
| Diagnose compilation | `./gradlew compileJava --info` |
| Check JVM running Java code | `Runtime.version().feature()` inside the application |

**Conclusion:** `languageVersion` in `java.toolchain` tells Gradle to choose Java tools by major version for toolchain-aware Java tasks. It is not `JAVA_HOME`, does not control the Gradle Daemon JVM, does not pin patch versions, does not turn a Java 17 compiler into Java 11, and does not guarantee automatic JDK downloads without a resolver. Combining **Java Toolchains + `options.release` + testing on the production runtime + Gradle Wrapper** provides clear Java version management across laptops, IDEs, CI, and production.

### Official References

- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): project/task setup, compiler/launcher, vendor, detection/provisioning.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Java versions for toolchains and running Gradle.
- [Gradle — Building Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): the Java plugin and approaches to selecting a Java version.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): launcher JVM, daemon JVM, and Daemon JVM criteria.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): `org.gradle.java.home` and Java installation properties.
- [Gradle — JavaToolchainService API](https://docs.gradle.org/current/javadoc/org/gradle/jvm/toolchain/JavaToolchainService.html): `JavaCompiler`, `JavaLauncher`, `JavadocTool`, and Provider APIs.
