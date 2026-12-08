# Diagnosing Unsupported Class Versions and Incompatible Gradle/JDK Combinations

## 1. The Problem: Java Builds Fail Even Though Source Code Has Not Changed

A Gradle + Java project may run fine on one developer's laptop, yet fail immediately when CI or an IDE switches JDKs. A common error message:

~~~text
java.lang.UnsupportedClassVersionError:
... has been compiled by a more recent version of the Java Runtime
(class file version 65.0), this version of the Java Runtime
only recognizes class file versions up to 61.0
~~~

Or another error that looks similar but happens **before the Java application ever runs**:

~~~text
Unsupported class file major version 65
~~~

These two messages **do not necessarily share the same cause**. The first is typically **a JVM trying to load a class file compiled for a newer Java than the running JVM**. The second often comes from **Gradle/Groovy/ASM/Kotlin DSL or a plugin parsing class files** during build configuration, even before the Java application is executed.

This lesson belongs to Gradle's **JDK and toolchains** module. The goal is to diagnose **the right layer** and fix **the right version combination**, rather than blindly tweaking `JAVA_HOME`, `sourceCompatibility`, or wiping Gradle caches.

After this lesson, you will be able to:

- Read class-file major/minor versions and map them to the corresponding Java version.
- Distinguish **the JVM running Gradle**, **the compiler JDK toolchain**, **the test/JavaExec JVM**, **the JVM running artifacts outside Gradle**, and **IDE/CI JDKs**.
- Consult the compatibility matrix of **the exact Gradle Wrapper version**, especially with Java 17/21/25/26.
- Distinguish `UnsupportedClassVersionError`, `Unsupported class file major version`, `No matching variant`, `invalid source release`, `release version not supported`, and `No matching toolchains found`.
- Use `./gradlew --version`, `java -version`, `javac -version`, `javaToolchains`, `javap -verbose`, `--stacktrace`, and `--info` to isolate the cause.
- Configure Java toolchains, `options.release`, task Java launchers, Gradle daemon JVM, and IntelliJ/CI cleanly.
- Run a self-contained **Java 17** Gradle Kotlin DSL project that prints its own real class-file major version.
- Intentionally reproduce a compatibility failure with a JDK 21 compiler + Java 17 runtime, then fix it using `--release 17` or switching to the right runtime.
- Write a team checklist to prevent regressions when switching machines or upgrading Gradle, JDKs, or plugins.

**Guiding idea:** “The project uses Java 17” can mean **source syntax**, **bytecode target**, **compiler toolchain**, **application runtime**, or **the JVM running Gradle**. Always clarify which layer you are referring to.

## 2. Reading “class file version 65.0” Properly

### 2.1. Java Source Differs from Java Class Files

`.java` is Java source code. `javac` compiles it into `.class` files using the JVM binary format. Each class file carries:

1. Magic header `0xCAFEBABE`.
2. `minor_version`.
3. `major_version`.
4. Constant pool and structures describing classes, methods, fields, and attributes.

A JVM only loads class files up to the version it supports. Java 17 normally emits **major 61**; Java 21 normally emits **major 65**. If a **Java 17 runtime** tries to load a **major 65** class, the JVM does not recognize the newer format and throws `UnsupportedClassVersionError`.

### 2.2. Class-File Major Version Lookup Table

| Java release | Typical class-file major version |
| --- | ---: |
| Java 8 | 52 |
| Java 9 | 53 |
| Java 10 | 54 |
| Java 11 | 55 |
| Java 12 | 56 |
| Java 13 | 57 |
| Java 14 | 58 |
| Java 15 | 59 |
| Java 16 | 60 |
| **Java 17** | **61** |
| Java 18 | 62 |
| Java 19 | 63 |
| Java 20 | 64 |
| **Java 21** | **65** |
| Java 22 | 66 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

From Java 5 onward in this table, you can decode quickly using `major = Java release + 44`. This is a **decoding shortcut**, not a way to “downgrade” versions manually.

Format specification: [JVM Specification — Chapter 4, The class File Format](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html). For newer releases, consult the matching JVM specification rather than guessing.

### 2.3. Reading the Error Message

Example:

~~~text
class file version 65.0
runtime only recognizes class file versions up to 61.0
~~~

Interpretation:

- **65.0**: the class being loaded was compiled in standard Java 21 format.
- **61.0**: the current JVM supports class files only up to Java 17.
- Root cause: **the runtime is older than the bytecode target** of the class being loaded.
- Fix direction: **use a compatible Java 21+ runtime** if the environment allows, **or rebuild the class targeting Java 17** using only Java 17-available APIs. If the class comes from an external dependency, choose a dependency version supporting Java 17 instead of hacking main source.

Do not see “65” and blindly edit `gradle-wrapper.properties`: the failing JVM may be running **the application**, not Gradle.

### 2.4. Minor Version and Preview Features

Normal class files have `minor_version=0`. With preview features across Java releases, the compiler can emit minor `65535`. A Java 17 preview class can be loaded by Java 17 **when preview is enabled appropriately**, yet will not automatically be accepted by Java 21 merely because 21 is newer.

Therefore, preview-related errors must be categorized separately. `--enable-preview` is not a universal fix for running major 65 classes on Java 17: **Java 17 does not support Java 21's class format**.

## 3. Five JVMs/JDKs That Can Coexist in One Build

The table below prevents confusing the **execution layer** with the **bytecode-producing layer**.

| Layer | What does it do? | How to inspect / control |
| --- | --- | --- |
| **Gradle JVM** | Runs the Gradle daemon, Groovy/Kotlin DSL, plugin code, and build tasks | `./gradlew --version`, IDE Gradle JVM, daemon criteria/`org.gradle.java.home` |
| **Java compiler toolchain** | `javac` compiles Java sources into `.class` | `java.toolchain`, `javaToolchains`, `JavaCompile.javaCompiler` |
| **Bytecode target** | Sets class-file major version and permitted Java APIs | `JavaCompile.options.release` |
| **Task runtime JVM** | Runs `Test`, `JavaExec`, `application:run`, and tool processes | `javaLauncher`, task toolchain, test configuration |
| **Production/runtime JVM** | Runs the JAR/distribution/container after Gradle finishes | `java -version` inside the container/server, Docker image/JRE |

**A single machine can have multiple JDKs**. Example:

~~~text
Gradle 8.4 daemon: runs on Java 17
Java toolchain compiler: JDK 21
javac target: Java 17 (via --release 17)
Gradle Test launcher: Java 17
Production container: Java 17
~~~

This can be a **valid design** when the Gradle version/plugins support the combination and sources avoid post-17 APIs. Conversely, the build fails if you run Gradle 8.4 **on** Java 21 — Gradle 8.4 added **Java 21 toolchain** support, while official support for **running Gradle on Java 21** started in **Gradle 8.5**.

Key point: declaring:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

**does not switch the JVM running the Gradle daemon to Java 17**. It only describes the toolchain used by Java-toolchain-aware tasks.

## 4. Gradle & Java Compatibility Matrix: Read Two Separate Columns

Gradle publishes a [Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) with columns for **Support for toolchains** and **Support for running Gradle**. Those two columns can have **different minimum Gradle versions**.

Useful diagnostic milestones:

| Java | Class major | First Gradle supporting it as a toolchain | First Gradle supporting running Gradle on this JVM |
| --- | ---: | --- | --- |
| Java 17 | 61 | **7.3** | **7.3** |
| Java 18 | 62 | 7.5 | 7.5 |
| Java 19 | 63 | 7.6 | 7.6 |
| Java 20 | 64 | 8.1 | 8.3 |
| **Java 21** | **65** | **8.4** | **8.5** |
| Java 22 | 66 | 8.7 | 8.8 |
| Java 23 | 67 | 8.10 | 8.10 |
| Java 24 | 68 | 8.14 | 8.14 |
| Java 25 | 69 | 9.1.0 | 9.1.0 |
| Java 26 | 70 | 9.4.0 | 9.4.0 |
| Java 27 | 71 | 9.8.0 | 9.8.0 |

Summary from the [Gradle 9.9 Compatibility Matrix](https://docs.gradle.org/9.9.0/userguide/compatibility.html). These are **officially published support milestones**, not a guarantee that every third-party plugin is compatible or that future releases automatically support every future JDK.

### 4.1. Special Note: Gradle 9 Requires at Least JDK 17 to Run

Gradle 9.x requires **Java 17 or higher to run Gradle itself**, up to the maximum version supported by that release. You cannot use Java 8 or Java 11 to run Gradle 9 just because the project targets **Java 8** or Java 11 bytecode.

Right approach when a project still needs Java 8/11 bytecode:

- Run Gradle 9 on a **supported Gradle JVM**, such as Java 17.
- Use a matching Java toolchain for compilation, or a newer compiler combined with `options.release.set(8)`/`set(11)`.
- Test the application on the target Java runtime.
- Verify the specific Gradle, plugin, and compiler support for cross-compilation.

### 4.2. Distinguish “Minimum Gradle Support” from “Right Version Choice”

For example, choosing **Gradle 7.3 + Java 17** might pass a basic smoke check, yet modern plugins might require Gradle 8/9. Conversely, an older build with plugins compatible only with Gradle 7 can break if jumped straight to Gradle 9.

Therefore, verify simultaneously:

1. **Gradle Wrapper version**.
2. **JVM running Gradle**.
3. **Java toolchain/bytecode target**.
4. **Plugin versions** (Android Gradle Plugin, Kotlin, Groovy, Spring Boot, bytecode processors...).
5. **Final Java runtime** of the application.
6. **Metadata variants/JVM targets** of dependencies.

Fixing compatibility is not always “upgrade everything to latest”.

## 5. Quick Symptom Identification by Layer

| Message / symptom | Where does it typically happen? | What to check first |
| --- | --- | --- |
| `java.lang.UnsupportedClassVersionError`, class 65.0 vs. runtime 61.0 | JVM **loading** a class | Active runtime JDK; which class/JAR is the culprit |
| `Unsupported class file major version 65` in `org.codehaus.groovy`, `groovyjarjarasm.asm`, or Gradle script compilation | Gradle/Groovy/ASM analyzing classes | Gradle Wrapper + JVM running Gradle + plugins/build logic |
| `Could not open cp_settings generic class cache` alongside major version | Gradle configuration/script cache (often a secondary error) | Root `--stacktrace`, class major version, Gradle/JVM compatibility |
| `invalid source release: 21` | `javac` does not understand Java 21 source level | What JDK is the real compiler? |
| `error: release version 21 not supported` | `javac --release 21` executed by an older JDK | `javac -version` or selected toolchain |
| `No matching toolchains found for ... languageVersion=17` | Gradle cannot locate a matching JDK 17 | `javaToolchains`; detection/provisioning and vendor |
| `No matching variant of project :lib was found`, JVM target mismatch | Dependency **variant selection** | Producer JVM target vs. consumer requested JVM target |
| `NoSuchMethodError` or `NoClassDefFoundError` | Runtime linking/classpath | Dependency versions, classpath, runtime; not always a Java major mismatch |
| `Unsupported Java. Your build is currently configured to use Java ... and Gradle ...` | IDE/Gradle integration | IDE Gradle JVM and Wrapper version |
| `java.lang.IllegalAccessError`, `InaccessibleObjectException` | Java module access / encapsulation | Plugin/library accessing JDK internals; `--add-opens` only when justified |
| `Could not determine java version from ...` | Very old Gradle encountering newer Java | Whether that Gradle version supports that JVM |

**Diagnostic rule:** Capture the **full exception class** and **5–15 key stacktrace lines**; do not grep only for the word `unsupported`.

## 6. 10-Minute Checklist Before Editing Build Scripts

Start with commands *that do not modify build scripts*.

### 6.1. Gradle Wrapper and Gradle JVM

On macOS/Linux:

~~~bash
./gradlew --version
./gradlew --status
~~~

Windows:

~~~bat
gradlew.bat --version
gradlew.bat --status
~~~

If the project **has no Wrapper**, use an installed `gradle --version` to check; never assume `./gradlew` exists.

Inspect output:

- `Gradle <version>`: **the Gradle version running**.
- `Launcher JVM` and `Daemon JVM` in newer Gradle (or `JVM` in older versions): JDK used to run Gradle.
- `Java home`/vendor/version if shown: corresponding JDK path.
- Whether any Gradle daemon is alive and which daemon is reused.

`--version` is a baseline check; to see what the daemon actually picked, combine `--info` output, daemon criteria, IDE Gradle JVM settings, and task logs.

### 6.2. `java` and `javac` in the Shell

macOS/Linux:

~~~bash
java -version
javac -version
which java
which javac
echo "$JAVA_HOME"
~~~

PowerShell:

~~~powershell
java -version
javac -version
Get-Command java
Get-Command javac
$env:JAVA_HOME
where.exe java
where.exe javac
~~~

Windows Command Prompt:

~~~bat
java -version
javac -version
where java
where javac
echo %JAVA_HOME%
~~~

These show the `java`/`javac` found by **the shell**. They **do not prove** that is the Gradle daemon's JVM or the compiler toolchain chosen by a task.

### 6.3. Check JDK Toolchains Visible to Gradle

~~~bash
./gradlew -q javaToolchains
~~~

On Windows:

~~~bat
gradlew.bat -q javaToolchains
~~~

The task reports JDKs/JREs detected by Gradle, including version, vendor, location, and discovery source. Absence of a required JDK from this report points directly to a missing-toolchain failure.

If `javaToolchains` is missing in a very old Gradle version or the build cannot even configure, fix the Gradle runtime failure first or run `./gradlew tasks --all` to inspect available tasks.

### 6.4. Capture a Stacktrace with Full Context

~~~bash
./gradlew help --stacktrace --info
./gradlew compileJava --stacktrace --info
~~~

If `help` fails, the bug is likely in **Gradle startup/configuration, buildscript, or plugins**, before the Java compiler even runs. If `help` passes while `compileJava` fails, focus on the `JavaCompile` task, source/release/toolchain, and compile classpath.

In multi-project builds:

~~~bash
./gradlew :app:compileJava --stacktrace --info
./gradlew :app:run --stacktrace --info
~~~

Do not run heavy tasks randomly. Identify the **first task that genuinely failed**, the first exception in `Caused by`, and the exact class named in the message.

### 6.5. Check Against the Wrapper File

Inspect `gradle/wrapper/gradle-wrapper.properties` and the `distributionUrl` key to confirm the intended Gradle version. If the shell invokes `gradle` instead of `./gradlew`, it may be using a completely different Gradle version.

When debugging, never blindly set `distributionUrl` to “latest” without verifying plugin compatibility and checksums. Upgrade the Wrapper deliberately, test it, and commit the explicit version.

## 7. JVM Running Gradle Differs from Compiler Toolchain: Crucial Examples

### 7.1. Java Toolchain

Kotlin DSL (`build.gradle.kts`):

~~~kotlin
plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

Groovy DSL (`build.gradle`):

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This requests toolchain-aware Java tasks to use an appropriate **JDK 17**. It **does not restart Gradle on JDK 17** and does not force every custom plugin/tool onto Java 17.

### 7.2. Selecting Task Launchers Independently

A `JavaExec` task explicitly running on JDK 17:

~~~kotlin
tasks.register<JavaExec>("runOn17") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
    classpath = sourceSets["main"].runtimeClasspath
    mainClass.set("demo.App")
}
~~~

This is an **illustrative snippet**, requiring the Java plugin to create `sourceSets["main"]` and an actual project with `demo.App`. Use a toolchain launcher to explicitly set the task's JDK; do not confuse it with the daemon JVM.

A customized `Test` task:

~~~kotlin
tasks.withType<Test>().configureEach {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
}
~~~

If test code was compiled into Java 21 class files yet launched on JDK 17, the task will throw `UnsupportedClassVersionError`. Picking a Java 17 launcher **does not downgrade bytecode**.

### 7.3. The JDK Running Gradle Must Be Compatible with the Gradle Release

For Gradle 8.4 + JDK 21:

- **Do not** run Gradle 8.4 on Java 21, because official support for Java 21 as the Gradle runtime began in Gradle 8.5.
- You can run Gradle 8.4 on a supported JVM (such as Java 17) and use a Java 21 **toolchain** to compile/test the project, because Java 21 toolchain support started in 8.4.
- Or upgrade Gradle to 8.5+ (matching plugins) to run Gradle on Java 21.

For Gradle 9 + Java 11:

- Gradle 9 requires a **minimum Java 17** runtime JVM.
- You cannot “fix” that by setting `sourceCompatibility=11`, because `sourceCompatibility` only controls the compiler target.
- Use a supported Gradle JVM, then set `options.release.set(11)` if the application must run on Java 11.

### 7.4. Gradle Daemon JVM, `JAVA_HOME`, and IDEs

Multiple places control the JVM running Gradle:

- `JAVA_HOME`/`PATH` of the shell and Wrapper bootstrap.
- `org.gradle.java.home` in `gradle.properties` (when set).
- **Daemon JVM criteria** in newer Gradle versions, managed via `updateDaemonJvm` and `gradle/gradle-daemon-jvm.properties`; these criteria can take precedence over `JAVA_HOME`/`org.gradle.java.home`.
- Gradle JVM/Gradle JDK configured by IntelliJ IDEA, Android Studio, or Eclipse.
- IDE/tooling launchers may use a different environment from the terminal.
- CI `setup-java`/container images and env scopes per build step.

Therefore, `echo "$JAVA_HOME"` and `./gradlew --version` can point to different JDKs. When fixing, inspect **the actual JDK path used by the daemon**, not just the shell's environment variable.

### 7.5. When Changing JDKs Leaves the Daemon on an Old Java

You can stop daemons managed by that Wrapper and re-run:

~~~bash
./gradlew --stop
./gradlew --version
~~~

Windows:

~~~bat
gradlew.bat --stop
gradlew.bat --version
~~~

`--stop` does not change JDK settings; it stops daemons so the next invocation re-evaluates the current configuration. If Gradle cannot even start far enough to execute `--stop`, terminate the daemon via controlled process management or fix the JVM configuration first.

**Do not wipe all of `~/.gradle` or Gradle caches as a first step.** Caches cannot transform class 65 into class 61; deleting caches discards data and slows resolution without fixing the root cause.

## 8. `--release`, `sourceCompatibility`, and `targetCompatibility`

### 8.1. Why Changing Only `targetCompatibility` Can Be Insufficient

~~~kotlin
java {
    sourceCompatibility = JavaVersion.VERSION_17
    targetCompatibility = JavaVersion.VERSION_17
}
~~~

These options work for some legacy builds, yet **do not pin which compiler JDK** runs the build. More importantly, setting a lower target while compiling with a newer JDK **does not automatically block** accidentally calling an API exclusive to the newer JDK.

For example, compiling on JDK 21 with `-source 17 -target 17` allows code to reference standard library APIs added after 17. The class file gets major 61, yet a Java 17 runtime can throw `NoSuchMethodError` because the API does not exist.

### 8.2. `options.release` Is Stronger for Cross-Compilation

Kotlin DSL:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Groovy DSL:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
~~~

`--release 17` instructs `javac` to:

1. Accept Java language syntax up to release 17.
2. Emit major 61 class files.
3. Restrict **Java platform APIs** permitted by the compiler to Java 17 (within what `javac` supports).

It **does not** automatically verify that every third-party dependency supports Java 17, nor does it force the JVM **running Gradle** or **running production** to be Java 17.

### 8.3. Combining Toolchains and `--release`

~~~kotlin
plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

With a Gradle version supporting Java 21 toolchains, this is valid: **JDK 21 `javac`** emits **Java 17**-compatible bytecode and Java platform APIs. If the project must build on machines having only JDK 17, selecting toolchain 17 directly is simpler.

**You cannot** pass `--release 21` to `javac` 17: `javac` 17 does not support future targets. The error `release version 21 not supported` requires fixing the **compiler JDK**, not merely swapping the Java runtime.

### 8.4. When Java 8/11 Support Is Required

Run Gradle on a JDK satisfying the Gradle release's compatibility matrix, then configure the compiler target separately:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(11)
}
~~~

This is an **illustrative snippet** for a Java app whose sources/APIs are Java 11-compatible. Run tests on a **real Java 11 runtime** if the product must support Java 11. A Java 17 compiler with `--release 11` does not guarantee external dependencies are also Java 11-compatible.

## 9. Complete Runnable Java 17 Practice Project

This section includes **a runnable Java program** and Kotlin DSL build script. It needs no Maven Central or external modules, so you can practice with an installed Gradle and JDK 17.

The program reads its own `App.class` file, parses magic/minor/major, and prints the values. When compiled with Java 17 `javac` or `--release 17`, the deterministic result is `major=61`, `minor=0`.

### 9.1. Directory Structure

~~~text
class-version-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── App.java
~~~

If there is no Wrapper yet, `./gradlew` does not exist. In the commands below, `gradle` from an installed version is used; you can generate a Wrapper once a compatible version is chosen. Run Gradle on a JDK supported by that release.

### 9.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "class-version-lab"
~~~

### 9.3. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

application {
    mainClass.set("demo.App")
}
~~~

Explanation:

- The `application` plugin applies Java support and creates `compileJava` and `run`.
- `java.toolchain` requests JDK 17.
- `options.release.set(17)` enforces Java 17 bytecode (major 61) and constrains Java APIs.
- `mainClass.set("demo.App")` matches the Java source's package and class.
- There are no `repositories` or external dependencies; Maven Central resolution errors cannot come from this project's code.
- `run` is configured by the Application plugin with the matching Java toolchain runtime; if a custom task changes the Java launcher, inspect that override.

### 9.4. Complete `src/main/java/demo/App.java`

~~~java
package demo;

import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        try (InputStream stream =
                     App.class.getResourceAsStream("/demo/App.class")) {
            if (stream == null) {
                throw new IOException("App.class not found on classpath");
            }

            DataInputStream input = new DataInputStream(stream);
            int magic = input.readInt();
            if (magic != 0xCAFEBABE) {
                throw new IOException("Invalid class-file header");
            }

            int minor = input.readUnsignedShort();
            int major = input.readUnsignedShort();

            System.out.println(
                    "runtime.feature=" + Runtime.version().feature());
            System.out.println("class.major=" + major);
            System.out.println("class.minor=" + minor);
            System.out.println("message=Hello from Java 17");
        }
    }
}
~~~

The code uses `DataInputStream` to read the `CAFEBABE + minor + major` header of its own class file without external libraries. `Runtime.version().feature()` is available on Java 17.

### 9.5. Running the Gradle Application

~~~bash
gradle --quiet run
~~~

With toolchain 17 available, a supporting Gradle version, and the exact source and build script above, **the Java program's stdout** is:

~~~text
runtime.feature=17
class.major=61
class.minor=0
message=Hello from Java 17
~~~

Line-by-line explanation:

- `runtime.feature=17`: the JVM of **the `run` task** is Java 17.
- `class.major=61`: the compiler generated Java 17 bytecode.
- `class.minor=0`: the class was not compiled with a preview marker.
- `message=...`: the application ran successfully.

**Note:** If you run the code using an external Java 21 launcher outside Gradle, `runtime.feature` will print 21 even though `class.major` stays 61. This is expected behavior: **a newer runtime can execute older class files** within its compatibility guarantees.

### 9.6. Using the Gradle Wrapper (If Present)

macOS/Linux:

~~~bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew --quiet run
~~~

Windows PowerShell/cmd:

~~~bat
gradlew.bat --version
gradlew.bat -q javaToolchains
gradlew.bat --quiet run
~~~

If Gradle fails before `compileJava`, fix the JVM running Gradle/Wrapper/plugins first rather than editing `App.java`.

### 9.7. Reading Bytecode with `javap`

After running `gradle classes`:

~~~bash
javap -verbose -classpath build/classes/java/main demo.App
~~~

Look for the lines:

~~~text
minor version: 0
major version: 61
~~~

The full `javap -verbose` output is long and varies by JDK, so those two lines are **the excerpt to check**. On Windows Command Prompt, filter with:

~~~bat
javap -verbose -classpath build\classes\java\main demo.App | findstr /C:"major version" /C:"minor version"
~~~

PowerShell:

~~~powershell
javap -verbose -classpath build\classes\java\main demo.App |
    Select-String "major version", "minor version"
~~~

`javap` from a newer JDK can inspect older class formats, while older `javap` fails on newer class versions. If `javap` itself fails to parse the class version, run `javap` from a matching JDK or inspect the header with a safe binary tool.

### 9.8. Compiling and Running Standalone with `javac`/`java`

macOS/Linux:

~~~bash
mkdir -p out
javac --release 17 -d out src/main/java/demo/App.java
java -cp out demo.App
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out src\main\java\demo\App.java
java -cp out demo.App
~~~

**When both `javac` and `java` are genuinely JDK 17**, stdout matches section 9.5:

~~~text
runtime.feature=17
class.major=61
class.minor=0
message=Hello from Java 17
~~~

Here `javac` runs **outside Gradle**: it proves the Java source is valid and the target is right, without proving Gradle's toolchain/daemon chose correctly. If `java` on `PATH` is actually Java 21, it will print `runtime.feature=21`; check `java -version` and the actual executable path before comparing.

## 10. Intentionally Reproducing an Unsupported Class Version Error

This experiment requires **two installed JDKs**: JDK 21 to compile and a Java 17 runtime to execute. Do not run it on a production project; use the sample project from section 9.

### 10.1. Compiling with `javac` 21 for Java 21

Linux/macOS example replacing paths with **real paths on your machine**:

~~~bash
/path/to/jdk21/bin/javac --release 21 -d out21 src/main/java/demo/App.java
/path/to/jdk21/bin/javap -verbose -classpath out21 demo.App
~~~

In `javap`, find:

~~~text
minor version: 0
major version: 65
~~~

If you invoke JDK 21's compiler without `--release`, the class will also normally get major 65, though passing `--release 21` makes it explicit.

### 10.2. Running the Java 21 Class on a Java 17 Runtime

~~~bash
/path/to/jdk17/bin/java -cp out21 demo.App
~~~

The result is an **`UnsupportedClassVersionError`**. A typical message looks like:

~~~text
Error: LinkageError occurred while loading main class demo.App
    java.lang.UnsupportedClassVersionError: demo/App has been compiled
    by a more recent version of the Java Runtime (class file version 65.0),
    this version of the Java Runtime only recognizes class file versions
    up to 61.0
~~~

This is a **representative excerpt**, not a promise of identical stdout/stderr across all vendors/JDK updates. What stays constant is **bytecode 65.0 exceeding runtime limit 61.0**.

### 10.3. Fix A: Run on Java 21

~~~bash
/path/to/jdk21/bin/java -cp out21 demo.App
~~~

The Java program runs and outputs:

~~~text
runtime.feature=21
class.major=65
class.minor=0
message=Hello from Java 17
~~~

The message line is just a hardcoded string literal in source; the text “Hello from Java 17” does not reflect the actual runtime or class version. The experiment deliberately keeps that line to prove **developer-printed text cannot replace `Runtime.version()`/`javap`**.

### 10.4. Fix B: Keep Runtime Java 17, Recompile with `--release 17`

Use **JDK 21 `javac`** targeting Java 17:

~~~bash
/path/to/jdk21/bin/javac --release 17 -d out17 src/main/java/demo/App.java
/path/to/jdk17/bin/java -cp out17 demo.App
~~~

Stdout:

~~~text
runtime.feature=17
class.major=61
class.minor=0
message=Hello from Java 17
~~~

Note that `--release 17` ensures Java source uses only **Java 17 platform APIs**, but does not force third-party dependencies to match that bytecode target. If an external JAR still contains `class.major=65`, the Java 17 JVM will fail when loading that class.

### 10.5. Windows PowerShell Equivalent

Assuming real JDK 21/JDK 17 paths exist on disk, PowerShell invokes them with the call operator `&`:

~~~powershell
& "C:\Java\jdk-21\bin\javac.exe" --release 21 -d out21 src\main\java\demo\App.java
& "C:\Java\jdk-17\bin\java.exe" -cp out21 demo.App
~~~

`C:\Java\jdk-21` and `C:\Java\jdk-17` above are **example installation paths**; replace them with real paths. Running the second command fails as in section 10.2 because the compiler emitted major 65 while the runtime supports up to 61.

Fix by recompiling:

~~~powershell
& "C:\Java\jdk-21\bin\javac.exe" --release 17 -d out17 src\main\java\demo\App.java
& "C:\Java\jdk-17\bin\java.exe" -cp out17 demo.App
~~~

Stdout matches section 10.4. There is no need to modify the machine-wide `PATH` just to test; calling executables by absolute path keeps the experiment reproducible.

## 11. Gradle 8.4 + Java 21 Error: Distinguishing Toolchains from the Gradle Runtime

This is a classic trap that is easy to mis-fix.

### 11.1. Combination A: Incompatible with the JVM Running Gradle

~~~text
Gradle Wrapper: 8.4
Gradle daemon JVM: Java 21
Project Java toolchain: Java 21
~~~

Gradle 8.4 already supports **Java 21 as a toolchain**, but does not officially support **running Gradle on Java 21**. The build can fail during script/plugin parsing before `src/main/java` is ever compiled.

**Fix option 1:** Upgrade the Gradle Wrapper to **at least Gradle 8.5**, while verifying plugin versions and build logic.

**Fix option 2:** Keep Gradle 8.4, but run the daemon on a supported JDK (such as Java 17), while still using JDK 21 as the compiler toolchain if needed.

### 11.2. Combination B: Can Be Valid

~~~text
Gradle Wrapper: 8.4
Gradle daemon JVM: Java 17
Java toolchain compiler: JDK 21
Java bytecode target: 17 if options.release=17
Application runtime: Java 17
~~~

Requirements are compatible plugins/tasks and Java 17-compatible sources/dependencies. Gradle 8.4 can use a JDK 21 toolchain to compile, while **`JavaCompile --release 17`** protects Java platform APIs and the bytecode target.

If you configure `languageVersion=21` **without `options.release=17`**, the compiler typically emits major 65 bytecode → running on Java 17 triggers `UnsupportedClassVersionError`. Seeing a successful build **does not prove** the app runs on Java 17.

### 11.3. Upgrading the Wrapper Differs from Changing the Java Launcher

- Change the Wrapper so a Gradle version supports **the JVM running Gradle**.
- Change the toolchain to select **the compiler/test/JavaExec JDK**.
- Change `options.release` to select **the bytecode/API level**.
- Change the runtime Docker image/JRE to select **the JVM running the final artifact**.

Do not change all four when only one layer is broken. Make one small change at a time, re-run the failing task, and record before/after versions to avoid introducing new plugin errors.

## 12. When `Unsupported class file major version 65` Comes from Gradle/Groovy/ASM

A message **without `UnsupportedClassVersionError`** can be thrown by a **bytecode analysis library** such as ASM used by Gradle/Groovy/plugins, typically during the **configuration** phase.

### 12.1. Signs

The stacktrace may contain:

~~~text
org.codehaus.groovy.control.MultipleCompilationErrorsException
groovyjarjarasm.asm.ClassReader
Unsupported class file major version 65
~~~

Or:

~~~text
Could not open cp_settings generic class cache for settings file
Unsupported class file major version 65
~~~

**Do not rely rigidly on package names:** exact package names vary across Gradle/Groovy/ASM/plugin versions. What matters is **where** the failure happens and which class the library is trying to read.

### 12.2. Why Changing `targetCompatibility` Does Not Fix It

If Gradle/Groovy already failed **while parsing `settings.gradle`/`build.gradle`**, `JavaCompile` **has not even run**. `targetCompatibility = 17` only affects the Java application compiler; it does not change the class files of the JDK running Gradle, compiled plugin classes, or an older Gradle version's parser capabilities.

Check:

1. The active Gradle Wrapper version.
2. The JVM of the Gradle daemon and IDE.
3. Which Java version plugins/buildscript dependencies were compiled for.
4. If the stacktrace points to a plugin class, does that plugin require a newer JVM than Gradle's runtime?
5. Do the Groovy/ASM/Kotlin libraries bundled with that Gradle version support that class version?
6. Daemon JVM config, `JAVA_HOME`, and versions overridden by the IDE.

### 12.3. Concrete Fixes

- If **the Gradle version does not support the current JDK**, run Gradle on a supported JDK or upgrade the Wrapper after testing plugin compatibility.
- If **a plugin class was compiled for Java 21** while the daemon runs Java 17, use a Java 17-targeted plugin release, upgrade the Gradle JVM to Java 21 **on a Gradle version that supports it**, or rebuild the plugin targeting 17 if sources/APIs permit.
- If **ASM/Groovy is too old** to parse Java 21 class files, upgrade the corresponding component/plugin/Gradle; changing app `JavaCompile` settings is not enough.
- If the error originates from an **init script / `~/.gradle/init.d` plugin**, check the script path in the stacktrace. Do not blame the app's source code prematurely.
- If the IDE runs Gradle on a different JDK from the terminal, fix the **Gradle JVM setting** in the IDE and retry.

**Do not** download a newer ASM JAR and drop it into the Gradle distribution to “patch” it without understanding binary compatibility; Gradle manages tight internal dependencies, and ad-hoc swaps can cause severe conflicts.

## 13. Plugin Bytecode and Custom Gradle Tasks

### 13.1. Plugins Run on the Gradle JVM

A binary Gradle plugin ships its own class files. For example, a plugin compiled for Java 21 (**major 65**) while the Gradle daemon runs Java 17 (**supports up to 61**).

Even if the project declares:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

the plugin still cannot load if the Java 17 daemon JVM cannot read the plugin's bytecode. The **project Java tasks' toolchain** does not “recompile” plugin binaries at runtime.

Fix directions:

- Choose a plugin version targeting Java 17 or rebuild the plugin for a compatible target.
- Or upgrade the Gradle JVM and Wrapper to a **combination supported** by both Gradle and the plugin.
- Inspect convention plugins in `buildSrc`/included builds, init scripts, and annotation/bytecode enhancement plugins.
- Read the stacktrace to identify **which plugin class** was being loaded/scanned.

### 13.2. `buildSrc` and Included Builds

`buildSrc` and included builds contain build logic compiled and executed under Gradle's own build model. Their code can use a different JDK/compiler/toolchain than `src/main/java`. If build-logic classes are major 65 while Gradle's runtime is Java 17, failure occurs **before the application's `compileJava`**.

Do not check only `build/classes/java/main`; also inspect plugin/build-logic artifacts. Use `--stacktrace` to find the originating class and its producer version.

### 13.3. Android/Kotlin/Spring Boot Plugins Need Their Own Matrices

A combination supported by Gradle **does not automatically mean** the Android Gradle Plugin or Kotlin compiler plugin supports it. For Android:

- Verify **AGP version ↔ Gradle version ↔ Gradle JDK** against official Android docs.
- Separate Java/Kotlin bytecode targets from Android desugaring/`minSdk`.
- Do not blindly jump to Gradle 9 if your project's AGP is only validated on a specific Gradle 8.x release.
- Check the IDE's embedded JDK and Gradle JDK settings.

For Kotlin:

- `kotlinOptions.jvmTarget` or `compilerOptions.jvmTarget` controls **Kotlin bytecode**, distinct from `JavaCompile.options.release`.
- If Java targets 17 while Kotlin targets 21, Kotlin classes can be major 65 even though Java classes are 61; Gradle may validate target consistency, though behavior varies across builds/plugins.
- Align the Kotlin JVM toolchain and compiler target per your **Kotlin Gradle Plugin version**.

## 14. `No matching variant` Due to Incompatible JVM Targets

This is a **dependency resolution** failure before any JVM attempts to load classes, distinct from `UnsupportedClassVersionError` itself.

Suppose:

~~~text
Consumer :app compileClasspath:
    org.gradle.jvm.version = 17
    org.gradle.usage = java-api

Producer :library apiElements:
    org.gradle.jvm.version = 21
    org.gradle.usage = java-api
~~~

The consumer requests a **Java 17**-compatible library, while the producer only publishes a **Java 21** variant. Gradle rejects the match with `No matching variant of project :library` detailing the JVM target mismatch.

Commands to inspect the exact model:

~~~bash
./gradlew :library:outgoingVariants --variant apiElements
./gradlew :app:resolvableConfigurations --configuration compileClasspath
./gradlew :app:dependencyInsight --dependency library --configuration compileClasspath
~~~

Diagnose:

- Is `:library` compiling for Java 21 or another toolchain release?
- Does `:app` require Java 17 because of toolchain/`targetCompatibility`?
- Does the producer publish any Java 17-compatible variant?
- Why would `:app` depend on a Java 21 library if production's JDK is 17?

**Proper fix:** build the library targeting Java 17 if sources/APIs permit, or raise the runtime and consumer target to Java 21 if product requirements allow. Never spoof `org.gradle.jvm.version` on a variant to 17 while the JAR still contains major 65 classes: that only hides the diagnostic and guarantees a runtime crash.

## 15. Test and Application Runtimes Can Differ from the Gradle Daemon

### 15.1. Gradle Runs on Java 21, Tests Require Java 17

A project can run the Gradle daemon on Java 21 while testing on Java 17 via a toolchain.

~~~kotlin
tasks.withType<Test>().configureEach {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
}
~~~

If `compileTestJava` emits `class.major=65` (due to missing `options.release` or wrong compile toolchain), `test` on Java 17 fails even though `./gradlew --version` shows the Java 21 daemon running happily.

Fix: inspect **toolchains for `JavaCompile` and `Test` separately**, plus bytecode targets and test dependencies, rather than looking only at the daemon JVM.

### 15.2. `run` Succeeds Locally While Production Java 17 Fails

Suppose local `./gradlew run` uses Java 21 while the Docker image ships Java 17. An app with `class.major=65` runs locally yet crashes in production.

Check:

~~~bash
java -version
javap -verbose -classpath build/classes/java/main demo.App
~~~

Inside the **container**, run:

~~~bash
java -version
~~~

With a Java 17 executable in the container, `class.major=65` is the root cause. Target 17 via `options.release` and audit all dependencies, or upgrade the production runtime when appropriate.

**Do not treat laptop `java -version` as proof of the container's runtime JDK**. The Dockerfile base image, Kubernetes runtime image, or cloud deployment runtime is what counts.

### 15.3. Other Build Tasks Using Separate JVMs

Codegen, Checkstyle, PMD, annotation processors, or custom `JavaExec` tasks may use a different Java launcher than the compiler. A plugin can fork a JVM **without honoring Gradle's default Java toolchain**. When a stacktrace comes from a specific tool, check that tool's task inputs/configuration and supported versions.

## 16. Inspecting Class Versions Inside a Real JAR

### 16.1. Listing Artifacts

~~~bash
jar --list --file build/libs/app.jar
~~~

This **only lists entries**; it does not report major versions. In multi-project or customized builds, the JAR may not be named `app.jar`; use the actual output path of the `jar` task.

### 16.2. Using `javap` Against a JAR

~~~bash
javap -verbose -classpath libs/some-library.jar package.name.SomeClass
~~~

Substitute the real JAR path and fully qualified class name. Look for:

~~~text
minor version: 0
major version: 65
~~~

If an older `javap` cannot read the newer class version, run `javap` from a compatible JDK. When inspecting classes inside a multi-release JAR, pay attention to `META-INF/versions/` and runtime version selection rather than checking only root classes.

### 16.3. External Libraries Can Be Newer Than Your Own Source

Even if your app's `src/main/java` is compiled with `--release 17` → major 61, a dependency JAR containing `class.major=65` will still crash when the Java 17 JVM loads that class.

How to handle:

1. Run `dependencies --configuration runtimeClasspath` or `dependencyInsight` to locate the actual module/version.
2. Identify **which class** in the exception belongs to which JAR.
3. Read its class major version with `javap`.
4. Pick a dependency version with a **Java 17 baseline**, or upgrade the runtime target if the contract permits.
5. Re-check transitive dependencies and runtime variants.
6. Test on the actual Java 17 runtime, not merely compile sources.

Never “downgrade” a class file by hex-editing the 2 header bytes from 65 to 61. Format changes, opcodes, constant pool entries, and APIs may be incompatible with the older JVM; tampering turns a clear error into unpredictable failures.

## 17. Preview Features: Compatibility Errors Despite Matching Java Major

A preview-enabled class file (e.g., major 61, minor 65535) requires Java 17 **with preview enabled** to run. It does not automatically run on Java 21 just because the runtime is newer.

Illustrative example for the Java 17 compiler (when source actually uses preview syntax):

~~~bash
javac --enable-preview --release 17 -d out17 src/main/java/demo/PreviewExample.java
java --enable-preview -cp out17 demo.PreviewExample
~~~

`PreviewExample.java` is a **hypothetical filename in a command example**, not part of the runnable section 9 project. Do not copy this command unless you have source code using preview features. To diagnose, run `javap -verbose` and check minor; if `65535`, verify the exact Java release and `--enable-preview`.

Only pass preview flags when the project intentionally uses a preview API/language feature and compiler and runtime share the exact same release. Never use `--enable-preview` to try to run Java 21 bytecode on Java 17.

## 18. Decision-Tree Troubleshooting Workflow

~~~text
Gradle command fails
       |
       v
Run ./gradlew --version / check Gradle JVM and Wrapper
       |
       +--> Gradle fails to start/configure?
       |       |
       |       +--> Compare Gradle JVM with Compatibility Matrix
       |       +--> Check plugin/buildSrc/Groovy/ASM in stacktrace
       |       +--> Fix Gradle JVM or upgrade Wrapper/plugins
       |
       +--> compileJava fails?
       |       |
       |       +--> javac -version / javaToolchains
       |       +--> Check --release/source/target
       |       +--> Check compiled class versions of dependencies
       |
       +--> dependency resolution fails?
       |       |
       |       +--> No matching variant -> check JVM target attributes
       |       +--> Dependency has no compatible class -> pick another version
       |
       +--> test/run/deploy fails?
               |
               +--> Identify Java runtime of task/container
               +--> javap -verbose on failing class
               +--> Compare major against runtime maximum
               +--> Recompile to proper release or change runtime appropriately
~~~

### 18.1. Fix the Right Layer First

1. **Failure at Gradle startup:** fix the JVM running Gradle or the Wrapper/plugin version; leave Java source targets untouched.
2. **Failure at `JavaCompile`:** fix the compiler toolchain/release/API compatibility.
3. **Failure at project dependency matching:** fix producer/consumer JVM variants; never spoof attributes.
4. **Failure at `Test`/`JavaExec`:** fix the task's runtime Java launcher, test class bytecode, or test dependencies.
5. **Failure in production:** verify the real JRE and every class file in the artifact/runtime dependencies.
6. **Failure in an external plugin:** verify the plugin's baseline JDK and binary compatibility with the Gradle daemon.

## 19. Environment-Specific Checklists

### 19.1. Terminal on macOS/Linux

~~~bash
./gradlew --version
java -version
javac -version
which java
which javac
echo "$JAVA_HOME"
./gradlew -q javaToolchains
./gradlew help --stacktrace
~~~

If custom `org.gradle.java.home` or Daemon JVM criteria exist, inspect them rather than assuming `JAVA_HOME` decides everything.

### 19.2. Windows PowerShell

~~~powershell
.\gradlew.bat --version
java -version
javac -version
Get-Command java
Get-Command javac
where.exe java
where.exe javac
$env:JAVA_HOME
.\gradlew.bat -q javaToolchains
.\gradlew.bat help --stacktrace
~~~

`where.exe` is the Windows utility listing executables on `PATH`; `Get-Command` reflects PowerShell command resolution. Differences can arise from aliases, functions, or launchers.

### 19.3. IntelliJ IDEA / Android Studio

1. Check **Gradle JVM / Gradle JDK** in Settings.
2. Compare **Project SDK** and **language level** (they are not automatically the Gradle daemon JDK).
3. Check the project's Gradle Wrapper distribution.
4. Read the error in the Gradle Tool Window with `--stacktrace`.
5. For Android, separately verify the AGP–Gradle–JDK matrix and Java/Kotlin compile targets.
6. When the IDE differs from the terminal, compare `Gradle --version` output across both environments before editing source code.

### 19.4. CI/CD

1. Print `./gradlew --version` and `java -version` at the start of the job.
2. Pin the JDK setup and Gradle Wrapper.
3. Inspect Gradle daemon JVM criteria / `org.gradle.java.home`.
4. Verify the actual compiler/toolchain via `javaToolchains` or task info.
5. Run tests on the exact target runtimes (17, 21...), not solely on the newest JDK.
6. When deploying containers, check `java -version` **inside the container**.
7. When artifacts undergo native image/shading/bytecode transforms, inspect class files **after** transformation.
8. Do not upgrade plugins, Gradle, and JDKs simultaneously without a compatibility plan.

## 20. Common Mistakes and Fixes

### Mistake 1: “Gradle runs on Java 17 because I set toolchain 17”

**False.** Java toolchains only select tools for toolchain-aware tasks; the Gradle daemon has its own JVM. Check `./gradlew --version`.

### Mistake 2: “JDK 21 can run Gradle 8.4 because toolchain 21 is supported”

Incorrect. Gradle 8.4 supports **toolchain 21**, whereas running Gradle on Java 21 gained official support in **8.5**.

### Mistake 3: “Changing the app's `targetCompatibility` will fix the Groovy parser”

Not if Gradle fails while parsing the build script. Check the JVM running Gradle and Groovy/ASM/plugin versions.

### Mistake 4: “Major 65 means Java 17”

False; Java 17 is **61**, Java 21 is **65**. Consult the mapping table.

### Mistake 5: “A Java 21 runtime throws an error loading a Java 17 class because the majors differ”

Usually **false**: newer JVMs support class files from older releases. Compatibility is **asymmetric**: Java 17 cannot load Java 21 classes, while Java 21 normally loads valid Java 17 classes. API/module/security issues can still occur separately.

### Mistake 6: “Use `--enable-preview` to read any newer class”

False. The preview flag does not make a Java 17 JVM understand Java 21 bytecode. With preview, compiler and runtime releases must match.

### Mistake 7: “Pinning `sourceCompatibility` pins the compiler JDK”

False. You need `java.toolchain` or task `javaCompiler`. `sourceCompatibility` only sets the language syntax level.

### Mistake 8: “Pinning `targetCompatibility` prevents using newer APIs”

False. Compiling with a newer `javac` and older `-source`/`-target` without `--release` still exposes newer JDK APIs. Use `options.release`.

### Mistake 9: “`javac` 17 can compile with `--release 21`”

Impossible. An older compiler does not support future releases. Use a JDK 21 compiler.

### Mistake 10: “Compiling the app with `--release 17` makes all JARs run on Java 17”

False. Third-party dependencies can still ship major 65 classes. Inspect the offending JAR.

### Mistake 11: “Updating `JAVA_HOME` immediately updates the IDE/daemon”

Not guaranteed. IDE Gradle JDK, daemon criteria, or `org.gradle.java.home` can override it. Check the actual Gradle JVM, then stop the daemon if needed.

### Mistake 12: “Deleting `~/.gradle` fixes unsupported class errors”

Baseless. Clearing caches does not turn newer bytecode into older bytecode. Delete caches selectively only after proving cache corruption, and evaluate the impact first.

### Mistake 13: “`No matching variant` = `UnsupportedClassVersionError`”

False. `No matching variant` occurs during dependency selection **before loading any class**; it is driven by variant attributes/metadata.

### Mistake 14: “`./gradlew run` passing means production will definitely pass”

Not if `run` and the container use different JVMs. Verify the target/runtime JVM in production.

### Mistake 15: “A plugin was compiled for Java 21 while the Gradle daemon runs Java 17; `toolchain=17` fixes it”

False. Plugins run on the Gradle JVM; you need a plugin version with compatible bytecode or a compatible Gradle runtime JDK.

### Mistake 16: “Every `UnsupportedClassVersionError` comes from the app's main class”

False. The class can belong to a dependency, plugin, `buildSrc`, test class, or Java agent. Read **the class name in the exception** and the task/stacktrace.

### Mistake 17: “Java 17 and Java 21 tests give the same result because the source is identical”

Not guaranteed if target APIs/dependencies/runtimes differ. Run real tests on the lowest runtime the product commits to support.

### Mistake 18: “Seeing `Unsupported class file major version` in Kotlin/Groovy means you must upgrade the JDK”

Not necessarily. The parser/ASM itself might be **too old** to parse newer classes even if the current JVM understands them. Check Gradle/plugin compatibility, not just the JDK.

### Mistake 19: “Hex-editing the CAFEBABE header to `major=61` lets a Java 21 JAR run on Java 17”

Dangerous and invalid. Formats, opcodes, constant pool entries, and APIs can be incompatible; rebuild/cross-compile with a valid toolchain/release or swap the dependency.

### Mistake 20: “Gradle 9 can run on Java 11 because the project targets 11”

False. Gradle 9 requires at least Java 17 to run. The project can still target Java 11 via a suitable compiler and `--release 11`, then test on Java 11.

## 21. Practice Exercises with Answers

### Exercise 1. Decoding Class Major Version

A dependency class has `major version: 65`. Can Java 17 in production run it?

**Answer:** No; Java 17 supports at most major 61. You need a dependency version targeting 17 or a compatible Java 21+ runtime.

### Exercise 2. Two Versions in One Error

~~~text
class file version 61.0, runtime recognizes up to 55.0
~~~

**Answer:** The class was compiled for Java 17 (61), while the runtime is Java 11 (55). Lower the bytecode target and APIs to 11 (if sources/libs allow) or upgrade the runtime to a compatible Java 17.

### Exercise 3. Gradle 8.4 and Java 21

Can you run the **Gradle 8.4 daemon** on Java 21? Can you use **toolchain 21**?

**Answer:** Running Gradle 8.4 on Java 21 is **not officially supported**; Java 21 toolchains **are supported** from Gradle 8.4. Run the daemon on Java 17 and compile with a JDK 21 toolchain, or upgrade to Gradle >= 8.5 for a Java 21 daemon.

### Exercise 4. Gradle 9, Target Java 11

A project must deploy on Java 11 and uses Gradle 9. What Java version does the Gradle daemon need?

**Answer:** From Java 17 up to the maximum version supported by that Gradle release. The compiler can use `options.release.set(11)`; tests/deployment must use a Java 11 runtime.

### Exercise 5. Classifying a Stacktrace

An error contains `groovyjarjarasm.asm.ClassReader` before `compileJava` alongside `Unsupported class file major version 65`.

**Answer:** Suspect an outdated Gradle/Groovy/plugin parser/ASM or an unsupported Gradle JVM; inspect the Wrapper/Gradle JVM and plugins first. Do not edit `App.java` before identifying the root cause.

### Exercise 6. `java -version` Differs from Gradle JVM

Terminal prints Java 21, while `./gradlew --version` shows Daemon JVM Java 17.

**Answer:** Gradle has a separate JVM selection; check `org.gradle.java.home`, daemon criteria, and IDE settings. Do not assume the shell's `java` command runs the daemon.

### Exercise 7. Using Only `targetCompatibility=17` with `javac` 21

The app references an API introduced in JDK 21, yet the class major is 61. Why can the Java 17 runtime still fail?

**Answer:** `-target 17` emits bytecode 61 without blocking JDK 21 APIs. Use `--release 17` or API compatibility tests; never check only the major version.

### Exercise 8. `javac` 17 and `--release 21`

~~~bash
javac --release 21 -d out src/main/java/demo/App.java
~~~

If `javac -version` is 17, what happens?

**Answer:** The compiler fails with `release version 21 not supported` or a similar error; you need `javac` 21, not an arbitrary runtime bump on the app.

### Exercise 9. Gradle Toolchain 17, Run 17

In the lab project with no overrides, `App.java` is compiled with `options.release=17`. What is the stdout of `gradle --quiet run`?

**Answer:**

~~~text
runtime.feature=17
class.major=61
class.minor=0
message=Hello from Java 17
~~~

### Exercise 10. JDK 21 Compiler Targeting 17

Run `javac21 --release 17`, then run the class on a Java 17 runtime. What is the class major?

**Answer:** Major 61, minor 0 if non-preview; the code may use Java 17 platform APIs. External libraries must be checked separately.

### Exercise 11. Multi-Project Producer/Consumer

A library publishes `org.gradle.jvm.version=21` while the app requests 17. Gradle reports `No matching variant`. Should you spoof the producer attribute to 17 while keeping a major 65 JAR?

**Answer:** No. Truly compile the library targeting 17 or raise the runtime/consumer target per contract rather than misadvertising bytecode.

### Exercise 12. Java 17 Tests Inside a Java 21 Daemon

Gradle runs on Java 21, the Test launcher is Java 17, and test classes are major 65. Which layer fails?

**Answer:** The test execution JVM loading overly new classes. Fix the compiler target/test toolchain or upgrade the test launcher if goals allow. A Java 21 daemon cannot rescue a forked Java 17 JVM.

### Exercise 13. Plugin Failure

A build failure cites a plugin class with major 65 while the daemon runs Java 17. What effect does `java.toolchain=17` on the application project have?

**Answer:** It does not fix plugin binaries. Pick a plugin version targeting 17, rebuild the plugin for a compatible target, or run the Gradle daemon on Java 21 with a supporting Gradle version.

### Exercise 14. Container Differs from Local

Local `gradle run` succeeds on Java 21, while the Docker image has only Java 17. What must you inspect?

**Answer:** Bytecode targets of the app and **all runtime dependencies**; if major 65 appears, compile/resolve Java 17-compatible versions or upgrade the image to Java 21 per requirements.

### Exercise 15. Preview

A class with major 61/minor 65535 was compiled with Java 17 preview. Should you run it directly on Java 21 with `--enable-preview`?

**Answer:** Do not rely on that assumption. A preview class of one release is bound to that exact release; use Java 17 with preview enabled if appropriate, or recompile without preview features.

### Exercise 16. Focused Diagnosis

A build cannot even run `./gradlew help`. What is your first step?

**Answer:** Check the Wrapper/JDK via `./gradlew --version`, the actual Java runtime, the stacktrace, and plugins/build scripts. Since `help` did not run, there is no evidence of a `JavaCompile` issue yet.

## 22. Pre-Merge Checklist for Gradle/JDK Changes

| Check | Passing criteria |
| --- | --- |
| Gradle Wrapper | Version pinned in `distributionUrl`; Gradle/JDK compatibility verified for that release |
| Gradle daemon | JVM falls within the supported version range for that Gradle release |
| Build plugins | Plugin versions are compatible with both Gradle and the Gradle JVM |
| Java compiler | Compiler toolchain/JDK is explicitly specified |
| Bytecode | Valid `options.release` or target policy, verified major version |
| Java APIs | Compiler does not use APIs newer than the minimum supported runtime |
| External modules | Dependency class major versions do not exceed the target runtime |
| JVM tests | Tests run on at least the oldest JVM the app commits to support |
| App runtime | `run`, launch scripts, and containers use the expected JDK |
| IDE | Gradle JVM setting does not conflict with the Wrapper/toolchains |
| CI | Logs Gradle JVM, `java -version`, and `javaToolchains` when debugging |
| Android/Kotlin | AGP/Kotlin plugin/Gradle/JDK matrix verified independently |
| Variants | Producer `org.gradle.jvm.version` matches consumer target |
| Preview | Preview flags and release versions match consistently if used |
| Caches/daemon | Daemon/caches reset selectively only after identifying root cause |
| Regressions | Compile, test, run, and artifact deployment pass on target |

**Conclusion:** `UnsupportedClassVersionError` signals that **a JVM cannot load a class whose bytecode version exceeds its capabilities**. Meanwhile, `Unsupported class file major version` inside Gradle/Groovy/ASM often points to a **Gradle JVM/plugin parser** issue. To fix it cleanly, inspect **all** of the Gradle Wrapper, the JVM running Gradle, the compiler toolchain, the bytecode target (`--release`), test/application runtimes, and the deployment JVM. **Never use a single Java setting to assume all five layers are right.**

## 23. Official References

- [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — check the toolchain column and running-Gradle column separately, plus each release's minimum JVM.
- [Gradle 9.9 Compatibility Matrix](https://docs.gradle.org/9.9.0/userguide/compatibility.html) — reference used for the milestones in this lesson's table.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — `java.toolchain`, `options.release`, JVM launchers, discovery/provisioning.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html) — the JVM running the daemon and daemon lifecycle.
- [Gradle — Configuring the Gradle Daemon JVM](https://docs.gradle.org/current/userguide/gradle_daemon.html#sec:configuring_daemon_jvm) — Daemon JVM criteria and `gradle-daemon-jvm.properties`.
- [Gradle — The Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — `JavaCompile`, `Test`, Java toolchains, and configurations.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — choosing the project's Gradle version.
- [Gradle — Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) — inspecting the Java runtime dependency graph.
- [Gradle — Variant Selection](https://docs.gradle.org/current/userguide/variant_aware_resolution.html) — JVM attributes and `No matching variant`.
- [Oracle JVM Specification, Chapter 4](https://docs.oracle.com/javase/specs/jvms/se26/html/jvms-4.html) — classfile header, major/minor versions, preview constraints.
- [Oracle javac Documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html) — `--release`, source/target, and version support.
- [Oracle javap Documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javap.html) — `-verbose` and reading classfile major/minor versions.
