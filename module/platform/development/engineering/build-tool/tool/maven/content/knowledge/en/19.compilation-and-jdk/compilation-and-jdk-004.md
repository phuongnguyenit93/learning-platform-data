# The JDK Running Maven vs. the JDK Used for Compilation

## 1. Three Java versions to distinguish

When using Maven to build a Java project, saying "the project uses Java 17" is **not enough** to know which environment Maven is running and compiling with. There are at least three independent concepts:

1. **The JDK running Maven itself (*Maven runtime JDK*)**: the JDK containing the JVM that starts the Maven process, loads Maven Core, and executes plugins running inside that same JVM.
2. **The JDK used for compilation (*compiler JDK*)**: the JDK providing the `javac` compiler to the Maven Compiler Plugin. By default, this is usually the JDK running Maven, but it can be overridden via **Maven Toolchains** or by configuring the compiler to invoke an external executable.
3. **The Java version targeted by bytecode/APIs (*target release*)**: for example `--release 17`, corresponding to the Java 17 language level, public JDK APIs, and class file major version 61.

These three values **may match or differ**. For example:

```text
JDK 21 ── java ──> Maven 3.x (Maven runtime JDK)
                    │
                    ├── Maven Toolchains selects JDK 17
                    │           │
                    │           └── javac 17
                    │                  │
                    │                  └── --release 17
                    │                         │
                    │                         └── App.class major 61
                    │
                    └── other Maven plugins
                         may run in JVM 21
                         or use a toolchain if supported
```

**Key point:** changing `<maven.compiler.release>17</maven.compiler.release>` **does not switch the JVM running Maven to JDK 17**; likewise, `mvn -version` printing "Java version: 21..." **does not prove** the Compiler Plugin used `javac 21`.

### Learning Objectives

After this lesson, you will be able to:

- Check the JDK actually starting Maven using `mvn -version` and distinguish it from `java -version` and `javac -version` in the terminal.
- Explain why Maven Compiler Plugin uses the Maven process's JDK by default, and when that behavior changes.
- Use `maven.compiler.release`/`--release` to target Java 17 without mistaking it for a JDK selection mechanism.
- Use `~/.m2/toolchains.xml` together with the Maven Toolchains Plugin to **compile with JDK 17 while Maven runs on JDK 21**.
- Verify results using Toolchains logs, `javap -verbose`, and a runnable Java 17 program.
- Distinguish the compilation JDK, unit/integration test JVM, and production JDK to avoid compiler, runtime, and CI errors.

## 2. Which JDK starts the Maven process?

### 2.1. Inspecting properly with `mvn -version`

The first command to run when encountering environment issues is:

```bash
mvn -version
```

An **illustrative** output when running Maven 3.9.x on JDK 21 might contain:

```text
Apache Maven 3.9.x (...)
Java version: 21.0.x, vendor: ...
Java home: /opt/jdks/jdk-21
Default locale: ...
OS name: ...
```

This is **not fixed stdout**: Maven version, vendor, Java home, and OS depend on the machine.

The "Java version" line tells you **the JVM running the Maven process**. The "Java home" line shows the Java installation for that process. Neither line is absolute proof of the compiler toolchain or the JDK Surefire will use to fork a test JVM.

### 2.2. `JAVA_HOME`, `PATH`, `java`, and `javac` may not align

In a Linux/macOS (Bash) terminal:

```bash
echo "$JAVA_HOME"
command -v java
command -v javac
java -version
javac -version
mvn -version
```

The results can differ:

- `JAVA_HOME` is an environment variable typically used by the Maven launcher script to locate the Java installation.
- `java -version` shows the `java` binary found by the shell on `PATH`, not necessarily the JVM used by the Maven launcher.
- `javac -version` shows the `javac` on `PATH`, **not proving** that it is the compiler selected by the Maven Compiler Plugin.
- `mvn -version` directly reports the JDK running Maven; this is the reliable starting point for checking the Maven runtime.

Hypothetical example: `JAVA_HOME=/opt/jdks/jdk-21` while `PATH` still points to Java 17. `java -version` may print 17 while `mvn -version` reports 21 depending on the launcher script; therefore, compare all outputs rather than assuming from a single variable.

**Windows PowerShell:**

```powershell
$env:JAVA_HOME
Get-Command java
Get-Command javac
java -version
javac -version
mvn -version
```

Some Windows Maven launchers check `JAVA_HOME` before starting; IDEs, service wrappers, or CI agents may manage Java runtimes in their own way. When running Maven from **IntelliJ IDEA/Eclipse**, check the **Maven runner JDK** in IDE settings; the Project SDK and the Maven runner JDK are not automatically the same.

### 2.3. Changing the JDK running Maven

Example on **Linux/macOS** when JDK 21 is installed at the illustrative path:

```bash
export JAVA_HOME=/opt/jdks/jdk-21
export PATH="$JAVA_HOME/bin:$PATH"
mvn -version
```

Example on **Windows PowerShell** with an illustrative path:

```powershell
$env:JAVA_HOME = 'C:\JDKs\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
mvn -version
```

**Only run these commands after replacing the paths for your machine.** They modify the environment of the **current terminal**; they do not install a JDK and do not ensure other IDEs or CI jobs receive the same configuration.

**Maven Wrapper** (`./mvnw`, `mvnw.cmd`) helps pin the **Maven distribution version**, **not a JDK** in the same way. The Wrapper still needs a Java runtime compatible with the Maven distribution in use. A project can require Maven 3.9.x, Maven runtime JDK 21, and compiler toolchain JDK 17.

### 2.4. Maven has its own minimum JDK requirement

Maven and individual plugins have minimum Java/Maven requirements. For example, **Maven 4 requires JDK 17 to run Maven**, yet that **does not** imply every project built with Maven 4 must produce Java 17 bytecode. With a suitable compiler, you can target an older Java version; when a different compiler is needed, use Toolchains.

Do not choose a JDK to run Maven that is lower than what the Maven distribution or plugin requires simply because the project targets older bytecode. The standard design is **running Maven on a supported JDK** and having the compiler target the appropriate release.

## 3. Default: which compiler does Maven Compiler Plugin use?

In a typical `jar` Maven project, `maven-compiler-plugin` has goals bound to the lifecycle:

- `compiler:compile` at phase `compile`, compiling `src/main/java`.
- `compiler:testCompile` at phase `test-compile`, compiling `src/test/java`.

When **no toolchain or special external compiler is configured**, the Compiler Plugin defaults to the `javac` compiler associated with **the JDK executing Maven**. Thus, the Maven runtime JDK and compiler JDK usually match in simple projects.

Example:

```text
JAVA_HOME = /opt/jdk-21
mvn -version  → Java version 21
POM selects no compiler toolchain
mvn compile   → Compiler Plugin defaults to JDK 21's compiler
```

However, when Maven Toolchains or `fork=true` with `executable` is configured, the plugin can invoke a different compiler. **Do not rely on `mvn -version` to verify the compiler JDK once those configurations are present.**

### Do other plugins necessarily use the compiler JDK?

No. Maven Core and many plugin goals execute inside Maven's JVM. Some plugins support JDK Toolchains to run external tools (compiler, Javadoc, Surefire/Failsafe, Jarsigner, etc.), and some plugins have their own JDK/JVM parameters. Plugins that do not support Toolchains continue using the JDK running Maven or their own logic.

In particular, **Surefire/Failsafe and the test runtime** must be verified separately: they may use a JDK toolchain, `jdkToolchain`, `jvm`, or fork settings depending on plugin configuration and version. Compiling with JDK 17 **does not prove** unit tests ran on Java 17.

## 4. What does `--release 17` control and what does it not control?

In a Maven 3 / model 4.0.0 POM, the standard way to target Java 17 is:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

Or configured directly:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
```

Both are **configuration snippets** that belong inside a valid `<project>`/`<build><plugins>`. Pick one approach suited to your POM management style; do not set two conflicting values.

When the compiler is JDK 17+, `javac --release 17` targets:

1. **Java language level 17** — enforces Java 17 or lower syntax.
2. **Java SE public APIs of release 17** — prevents code from accidentally calling JDK APIs introduced in higher versions.
3. **Class file version matching Java 17** — major version **61**.

`--release` **does not**:

- Install JDK 17.
- Switch `JAVA_HOME` or the JVM running Maven to JDK 17.
- Specify the path to a compiler executable without Toolchains or external compiler config.
- Guarantee every **third-party library** is Java 17-compatible; dependencies may contain class files compiled for a higher JDK.
- Guarantee code succeeds on JDK 17 if logic, module flags, native libs, reflection, startup arguments, or runtime environment are incompatible.
- Automatically determine the JDK running tests, Maven plugins, or the production application.

### 4.1. A JDK 21 compiler can produce Java 17 bytecode

Suppose:

```text
Maven runtime JDK      = 21
Compiler JDK           = 21
maven.compiler.release = 17
```

The `javac 21` compiler can emit class files targeting Java 17 and reject standard APIs introduced after Java 17. **You do not strictly need JDK 17 installed just to generate Java 17 bytecode**, as long as you use a newer compiler with `--release 17`.

However, to **actually run tests on Java 17**, you should still have a Java 17 runtime in your test matrix. Furthermore, annotation processors, plugins, dependencies, and build logic may impose their own minimum JDK requirements.

### 4.2. A JDK 17 compiler cannot produce `--release 21`

```text
Maven runtime JDK      = 21
Compiler JDK           = 17 (toolchain)
maven.compiler.release = 21
```

This configuration is **invalid** for `javac 17` because it knows nothing about release 21. A typical error looks like:

```text
error: release version 21 not supported
```

To generate Java 21 bytecode/APIs, you must choose a compiler that genuinely supports release 21 (such as JDK 21), regardless of which JDK Maven runs on. You cannot fix this merely by upgrading the Maven Plugin version if the compiler does not support that target.

### 4.3. Comparing `--release` with `source` and `target`

Older style:

```xml
<properties>
    <maven.compiler.source>8</maven.compiler.source>
    <maven.compiler.target>8</maven.compiler.target>
</properties>
```

When compiling on a newer JDK, setting only `source=8`, `target=8` **does not guarantee** code only uses Java SE 8 APIs. Code can compile to major 52 bytecode while still referencing a JDK API added after Java 8, causing runtime failures on Java 8.

If the compiler supports `--release 8`, prefer:

```xml
<properties>
    <maven.compiler.release>8</maven.compiler.release>
</properties>
```

so the compiler restricts language level, bytecode target, and Java platform APIs simultaneously. This is a conceptual Java 8 example, **not a direct edit** to the Java 17 `record` lab below.

**Example of catching an incompatible API:** `"hi".repeat(2)` is an API introduced in Java 11. If code calls this API while a newer compiler receives `--release 8`, the compiler rejects it because Java 8 lacks that method. With only `source`/`target` 8 on a newer compiler and default platform classpath, the mistake may go undetected at compile time.

## 5. Table of common combinations

| Maven runtime JDK | Compiler JDK | `--release` | Expected result when all plugins are compatible |
| --- | --- | --- | --- |
| 17 | 17 default | 17 | Compiles Java 17; bytecode major 61 |
| 21 | 21 default | 17 | Still compiles for Java 17, major 61 |
| 21 | **17 via Toolchains** | 17 | Maven runs on 21, compiler is 17, major 61 |
| 17 | **21 via Toolchains** | 21 | Can compile Java 21 if plugin/Maven runtime supports it; major 65 |
| 21 | **17 via Toolchains** | 21 | **Error**: `javac 17` does not support release 21 |
| 17 | 17 default | 11 | Compiles for Java 11 if source/APIs match; major 55 |
| 11 | **17 via Toolchains** | 17 | Possible if Maven/plugins support JDK 11; do not assume every plugin works |

The rows above describe principles and **do not guarantee every Maven/plugin/vendor combination works on every JDK**. A toolchain only switches the tool used by toolchain-aware plugins; it does not switch the Maven process's JDK.

Common class file major versions:

| Java release | Major version |
| --- | --- |
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

**`javap -verbose` verifies bytecode**, whereas `mvn -version` verifies the Maven runtime. To know which compiler was actually selected, check Toolchains or Compiler Plugin configuration and logs.

## 6. Maven Toolchains: choosing the compiler JDK independently of Maven's JVM

**Maven Toolchains** is the official mechanism for a project to request specific **build tools** without hardcoding JDK paths in the POM. Setup typically involves:

- **`pom.xml`**: declares toolchain requirements via Maven Toolchains Plugin and binds it to the lifecycle.
- **`~/.m2/toolchains.xml`**: maps a matching toolchain to the **JDK path installed on the build machine**.
- **Toolchain-aware plugins**: such as Compiler Plugin, which can use the selected JDK instead of the JDK running Maven.

Flow:

```text
pom.xml
  maven-toolchains-plugin
     requires jdk version=17, vendor=temurin
                   │
                   v
         ~/.m2/toolchains.xml
         entry <provides> matching requirement
         <configuration><jdkHome>...
                   │
                   v
           Selected JDK 17 toolchain
                   │
                   v
         maven-compiler-plugin
           uses compiler from JDK 17
                   │
                   v
         compile with --release 17
```

`toolchains.xml` holds machine-specific local paths. Do not commit personal laptop paths into a shared POM. If CI installs JDKs differently, CI can generate an appropriate `toolchains.xml` before invoking Maven.

### 6.1. The `~/.m2/toolchains.xml` file

Example for a Linux machine with **Temurin JDK 17** installed:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

**You must replace `/opt/jdks/temurin-17` with the real JDK 17 path.** `jdkHome` is the **root of the JDK**, not the `bin` directory and not the path to `javac`.

On Windows, the path might be `C:\JDKs\jdk-17` (using the machine's actual path), with the file placed at `%USERPROFILE%\.m2\toolchains.xml`.

`<provides>` holds metadata for the toolchains plugin to match requirements; `<configuration><jdkHome>` points to the actual JDK. **Do not intentionally declare "version 17" for a JDK 21 installation** to trick the selector. The plugin relies on metadata and installation state; verify the actual compiler when debugging.

### 6.2. Toolchains Plugin in the POM

Configuration snippet:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <goals>
                <goal>toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>17</version>
                <vendor>temurin</vendor>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

This snippet belongs under `<build><plugins>` in a complete POM. The `toolchains:toolchain` goal defaults to the `validate` phase, so the execution does not need `<phase>validate</phase>` to run properly in this example. During `validate`, the plugin finds a matching JDK entry in `toolchains.xml` and places the selection into the build context for supporting plugins.

**Matching conditions:** both `version=17` and `vendor=temurin` must match `<provides>`. For other vendors, adjust the criteria rather than copying the example verbatim.

**Important:** Maven Toolchains Plugin **does not install JDKs**. If JDK 17 is missing at that path or no entry matches, the build can fail during `validate` before Compiler Plugin ever runs.

### 6.3. Plugin-specific toolchain for Compiler Plugin

If you do not want a shared toolchain across all compatible plugins, Compiler Plugin also supports its own `jdkToolchain` configuration in supported versions:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
        <jdkToolchain>
            <version>17</version>
        </jdkToolchain>
    </configuration>
</plugin>
```

This is an **alternative illustrative snippet** and does not need to be added to the POM example below. Compiler Plugin's own `jdkToolchain` can **take precedence over** the build-wide toolchain selected earlier, per plugin documentation. A matching/configured JDK must still exist in toolchains; this is not a JDK download command.

Only combine multiple JDK selection mechanisms intentionally. If Compiler uses one JDK while Surefire/Javadoc uses another, verify compatibility across the entire pipeline.

## 7. Java 17 hands-on lab: Maven runs on JDK 21 while compiling with JDK 17

This project **can run standalone** as a single module with JDK 17 installed, Maven 3.x compatible with the plugin versions, and a local `toolchains.xml`. If you also have JDK 21, you can run Maven on JDK 21 to clearly observe the two different versions. If you only have JDK 17, you can still build and verify Java 17 bytecode, though you will not observe two different JDKs on the same machine.

### 7.1. Directory structure

```text
jdk-toolchain-lab/
├── pom.xml
└── src/main/java/demo/
    ├── Message.java
    └── App.java

# Outside the project, on the user's machine:
~/.m2/toolchains.xml
```

There is no parent POM or external application dependency; Maven only downloads build plugins if needed. `toolchains.xml` is **machine environment configuration**, not a source file to commit into a Git repository.

### 7.2. Complete POM — `jdk-toolchain-lab/pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training</groupId>
    <artifactId>jdk-toolchain-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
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
                            <goal>toolchain</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <toolchains>
                        <jdk>
                            <version>17</version>
                            <vendor>temurin</vendor>
                        </jdk>
                    </toolchains>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Explanation of key points:

1. `<maven.compiler.release>17</maven.compiler.release>` sets the **target Java release**, not the JDK selection.
2. `maven-toolchains-plugin` looks up a **version 17, vendor temurin** JDK and makes that toolchain available to supporting plugins.
3. `maven-compiler-plugin` version `3.13.0` uses the corresponding compiler once the toolchain is selected.
4. `maven-jar-plugin` packages classes/resources into a JAR; it does not create a fat JAR with dependencies.
5. `maven-surefire-plugin` is the test runner plugin; this project has no test sources, so there is no application test output to verify.
6. `<packaging>jar</packaging>` binds the appropriate compile/test/JAR goals in the default lifecycle.
7. If Maven runs on JDK 21, plugins are still loaded/run by Maven's JVM; Toolchains only chooses the JDK tool for supporting goals.

### 7.3. Java source using a Java 17 feature

File `src/main/java/demo/Message.java`:

```java
package demo;

public record Message(String text) {
}
```

`record` became officially supported in Java 16, so this code is compiled by JDK 17 with `--release 17`.

File `src/main/java/demo/App.java`:

```java
package demo;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        Message message = new Message("Build targets Java 17");
        System.out.println(message.text());
    }
}
```

Package, class, and file names match: `demo.Message` in `Message.java` and `demo.App` in `App.java`. No external dependencies are needed to compile or run.

### 7.4. Preparing the JDK 17 toolchain and Maven runtime

First make sure `~/.m2/toolchains.xml` contains the JDK 17 entry shown in Section 6.1; `jdkHome` must exist and contain `bin/javac`.

Check JDK 17 directly on **Linux/macOS** using your configured path:

```bash
/opt/jdks/temurin-17/bin/java -version
/opt/jdks/temurin-17/bin/javac -version
```

These are **illustrative paths**; substitute your machine's paths. `java -version` and `javac -version` print version info to stderr/stdout depending on the binary.

To run **Maven on JDK 21** in a Bash terminal with JDK 21 installed:

```bash
export JAVA_HOME=/opt/jdks/temurin-21
export PATH="$JAVA_HOME/bin:$PATH"
mvn -version
```

`mvn -version` should report Maven runtime Java 21. Meanwhile, `toolchains.xml` still **points to JDK 17** in `jdkHome`; thus, Maven's JVM and the compiler JDK can differ.

If you do not have JDK 21, **you do not need to install it just to complete this lesson**: running Maven on JDK 17 is also valid, provided `toolchains.xml` selects a valid JDK and `release` is 17.

### 7.5. Build

Inside `jdk-toolchain-lab/` containing the POM:

```bash
mvn -B -ntp clean verify
```

Explanation:

- `-B` enables batch mode, and `-ntp` suppresses transfer progress logs.
- `clean` clears `target/` output before building.
- `verify` runs the lifecycle through `verify`, including compile, test, and package.
- Goal `toolchains:toolchain` runs in `validate`, before `compiler:compile`.
- Compiler Plugin selects its compiler via the configured JDK 17 toolchain.
- `maven.compiler.release=17` tells the compiler to compile for Java 17.

You may see log lines similar to:

```text
Required toolchain: jdk [ version='17' vendor='temurin' ]
Found matching toolchain for type jdk: JDK[/opt/jdks/temurin-17]
```

This illustrates **what information to look for**, not fixed full stdout or a guarantee of identical log formatting across Maven versions.

If Maven reports no matching toolchain found, **do not change `release` to 21 to bypass the error**; inspect `~/.m2/toolchains.xml`, the declared vendor/version, and the exact `jdkHome`.

### 7.6. Run the Java program

After building, from `jdk-toolchain-lab/`:

```bash
java -cp target/classes demo.App
```

**Exact stdout of `App.main`:**

```text
Build targets Java 17
```

If the current terminal's `java` is JDK 21, JVM 21 can still execute class files targeting Java 17 (provided the app has no other incompatible runtime dependencies). To test on an **actual JDK 17 runtime**, specify the Java 17 path:

```bash
/opt/jdks/temurin-17/bin/java -cp target/classes demo.App
```

Stdout is **also**:

```text
Build targets Java 17
```

Adjust the Java 17 path for your machine. The program only uses the JDK standard library and requires no extra JAR dependencies on the classpath.

**Windows PowerShell** with JDK 17 at `C:\JDKs\jdk-17`:

```powershell
& 'C:\JDKs\jdk-17\bin\java.exe' -cp target\classes demo.App
```

This is an example Windows path and must be edited if JDK is installed elsewhere on your machine.

### 7.7. Inspect the class file major version

The following command inspects the class file produced by the compiler rather than relying on whichever version Maven printed:

```bash
javap -verbose target/classes/demo/App.class
```

In the long output, find the line:

```text
major version: 61
```

**61** is the Java 17 class file major version. In Bash you can filter:

```bash
javap -verbose target/classes/demo/App.class | grep "major version"
```

Windows PowerShell:

```powershell
javap -verbose target\classes\demo\App.class | Select-String 'major version'
```

The result proves the bytecode targets Java 17. However, **it does not by itself prove the compiler JDK was 17**: JDK 21 can also produce major 61 via `--release 17`. To verify **which compiler was chosen**, inspect Toolchains/Compiler Plugin logs and the configured `jdkHome` path.

### 7.8. Verify Maven runtime and release are two different values

Still inside the project:

```bash
mvn -version
mvn -q help:evaluate -Dexpression=java.version -DforceStdout
mvn -q help:evaluate -Dexpression=maven.compiler.release -DforceStdout
```

- `mvn -version`: the JDK running Maven.
- `java.version` when evaluated inside Maven is the Java system property of Maven's JVM; if Maven runs on JDK 21, the value may be `21.0.x` (depending on vendor/build).
- `maven.compiler.release`: expected to be **17** as declared in the POM.

Seeing `java.version` equal to 21 alongside `maven.compiler.release` equal to 17 **is not a misconfiguration**. They answer **two different questions**.

If you do not want to download Maven Help Plugin just to inspect properties, you can inspect `mvn -version` and `pom.xml`; in real builds, the effective POM also helps determine the final `release` configuration.

## 8. Without Toolchains: selecting only the Java release

A common scenario: a machine/CI only needs JDK 21, while the application must run on Java 17. A simpler POM can be used:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training</groupId>
    <artifactId>release-only-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

If this is the POM of a project whose `src/main/java` contains **Java 17-compatible code**, Maven Compiler Plugin will target release 17 using the default compiler of Maven's JDK (for example, JDK 21). There is **no toolchain selection** in this POM.

**When is this sufficient?** When you want bytecode and APIs at the right version and do not need a specific compiler vendor or version.

**When are Toolchains needed?** When the build must use **an exact selected JDK** different from the JDK running Maven (e.g., JDK 17 compiler, JDK 21 Maven JVM), or when multiple toolchain-aware plugins must consistently use the same JDK tool.

## 9. Alternative: `fork=true` and specifying an external `javac`

Maven Compiler Plugin also supports an external compiler using `fork` and `executable`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <fork>true</fork>
        <executable>${env.JDK17_HOME}/bin/javac</executable>
        <release>17</release>
    </configuration>
</plugin>
```

This is an **illustrative snippet to place under `build/plugins`**, intended for Unix-like environments. You must set `JDK17_HOME` to a valid JDK path before running Maven:

```bash
export JDK17_HOME=/opt/jdks/temurin-17
mvn clean compile
```

When `fork=true`, Compiler Plugin can invoke `javac` from `<executable>` instead of the default in-process compiler. This works when only the compiler needs customization, though it **does not** configure Javadoc, Surefire, or Jarsigner to use that same JDK.

Across multiple plugins, **Toolchains is usually easier to manage and avoids hardcoding paths**. On Windows, the executable path needs `javac.exe` and appropriate Windows separators; do not copy `/bin/javac` directly onto Windows.

Do not declare both Toolchains and `executable` expecting two independent JDKs to run for the same compile goal. When multiple mechanisms exist, consult the documentation and plugin effective configuration to identify the actual compiler path.

## 10. Maven runtime, compiler, and the JDK running tests

A project can have:

```text
JDK running Maven            = 21
JDK compiling main sources   = 17
JDK compiling test sources   = 17
JDK executing unit tests     = 21 or 17 (depends on Surefire/toolchain/fork)
JDK production runtime       = 17
```

These are **axes that must be verified independently**.

### 10.1. Surefire/Failsafe are toolchain-aware

Maven Surefire/Failsafe support JDK Toolchains in compatible versions. If a default JDK toolchain is selected during `validate`, toolchain-aware plugins can pick it up, though the exact result depends on plugin version and fork configuration. In some scenarios you may select a dedicated JDK via `jdkToolchain` or the test plugin's `jvm` parameter.

Example **Surefire configuration snippet** requiring JDK 17 (only use when the plugin version supports the parameter):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.2.5</version>
    <configuration>
        <jdkToolchain>
            <version>17</version>
        </jdkToolchain>
    </configuration>
</plugin>
```

This snippet is **not a standalone POM**. It illustrates how to request a specific test-runner toolchain and is unnecessary in the single-module demo above since that demo has no unit tests.

If you truly need to prove tests execute on Java 17, write a test asserting `Runtime.version().feature()` or `System.getProperty("java.version")` and run it in a **properly configured test runner**. Checking `mvn -version` alone is not enough.

### 10.2. Testing on the target JDK is an independent step

Even when the compiler produces major 61 bytecode and enforces `--release 17`, run integration/smoke tests on a **JDK 17 runtime**:

- Classpath dependencies may contain bytecode targeting Java 21 that Java 17 cannot load.
- Reflection, agents, native code, or startup flags can change between releases.
- Java 17 and Java 21 can exhibit ecosystem/runtime behavior differences when the app actually executes.
- Unit tests running in a Java 21 Maven JVM can miss bugs that only surface on JDK 17.

Distinguish **compile compatibility** from **runtime compatibility**. The compiler is an essential check, but it does not replace testing on the target runtime.

### 10.3. What Java version does Maven Enforcer Plugin check?

The `requireJavaVersion` rule of Maven Enforcer Plugin typically checks the **Java version of the environment running Maven**, not automatically the selected compiler toolchain. If you set a rule requiring `[17,18)` while Maven runs on JDK 21 with a JDK 17 compiler toolchain, the rule can fail even though the compile target is accurate.

Use Enforcer to enforce the **minimum JDK required for Maven/plugins** when intentional, and use Toolchains/Compiler Plugin to manage **the compiler and release**. Do not rely on an Enforcer rule to infer the `javac` toolchain version.

## 11. CI and IDE: common sources of divergence

### 11.1. In CI

In CI, Java can be chosen in multiple places:

- The CI image or base container has a default JDK.
- A JDK setup step configures `JAVA_HOME`/`PATH` for Maven.
- Maven Wrapper selects the Maven distribution version.
- `toolchains.xml` is generated or copied into the runner's user home.
- Maven Toolchains Plugin selects the compiler JDK.
- Surefire/Failsafe may select a separate test JVM.
- The production image/host has a different runtime JDK/JRE.

If a workflow **only installs JDK 21** while the POM requires a **JDK 17** toolchain, the toolchains step will fail because JDK 17 cannot be found. Install both JDKs, generate `toolchains.xml` with the real paths, and then run Maven. Do not confuse "Java 17 is installed" with "Java 17 is registered as a toolchain for the project."

**A practical pipeline should inspect:**

```bash
mvn -version
mvn -B -ntp clean verify
javap -verbose target/classes/demo/App.class
```

Then run the application/tests on the target JDK. In multi-module projects, select the right module/class for `javap` inspection.

### 11.2. In IntelliJ IDEA / Eclipse

IDE concepts can diverge across:

- The editor's Project SDK / language level.
- The JDK running Maven import/runner.
- The JDK used by the IDE's internal compiler when building via the IDE.
- The JDK executing unit tests via the IDE.
- Maven Toolchains configuration when building with Maven.

A project may highlight Java 17 syntax while the Maven runner uses JDK 11; the Maven build then reports `"release version 17 not supported"`. Or the IDE builds fine on JDK 21 while CI Maven uses JDK 17 and fails because the source used a Java 21 API.

To investigate, run the **exact Maven command** in a terminal or the IDE Maven tool window, and check `mvn -version` in that environment, the effective POM, and toolchain selection. Do not mix IDE-built classes with Maven-built classes when comparing.

### 11.3. Maven Daemon (`mvnd`) or long-lived build services

Some build tools keep a persistent JVM/process alive for reuse, so changing `JAVA_HOME` in a terminal **does not necessarily change the JVM of an already-running daemon**. When suspecting a stale cached environment, check the daemon's status and launch a fresh Maven process with the desired JDK per the tool's documentation. Do not automatically blame every compiler error on Maven Core.

## 12. Characteristic errors and how to read them correctly

| Error / symptom | Common explanation | How to resolve |
| --- | --- | --- |
| `release version 17 not supported` | Selected compiler is older than JDK 17, or another compiler lacks release support | Verify compiler path/version; pick JDK 17+ or adjust release |
| `release version 21 not supported` | Using `javac 17` while requesting release 21 | Use a JDK 21 compiler or lower target if source permits |
| `No toolchain matched... jdk [ version='17' ]` | Missing entry/toolchain, vendor mismatch, or bad `jdkHome` | Check `~/.m2/toolchains.xml`, real path, and version/vendor |
| `invalid target release: 17` | Compiler does not support target 17 | Check compiler JDK / executable path |
| `UnsupportedClassVersionError` | Runtime JVM is older than the bytecode of a loaded class | Use a sufficiently new JVM or recompile/rebuild with the right release |
| `NoSuchMethodError` when running on older JDK | May reference an incompatible API/library, or dependency conflict | Check `--release`, dependency versions, and runtime classpath |
| `cannot find symbol` when lowering release | Code uses an API/syntax absent in the older release | Rewrite code or raise the target release |
| `The JAVA_HOME environment variable is not defined correctly` | Launcher cannot locate a valid Java home | Point `JAVA_HOME` to the JDK root, not `bin` or `java.exe` |
| `mvn -version` prints 21 while `javap` shows major 61 | Maven runs on Java 21, bytecode targets Java 17 | Normal when `--release 17`; check toolchains to identify the compiler |
| `javac -version` prints 21 while Toolchains selects 17 | Shell `PATH` compiler differs from Maven's selected compiler | Not necessarily an error; inspect Toolchains/Compiler logs |
| Tests pass on JDK 21, fail on JDK 17 | Test runtime used a different JDK or incompatible dependency/API | Run tests/smoke checks on real JDK 17; inspect dependencies |
| Maven/plugin fails to start on older JDK | Maven distribution or plugin requires a higher minimum JDK | Switch the JDK running Maven while keeping compiler target independent |
| IDE build OK, CLI build FAIL | IDE JDK and Maven runner/toolchain differ | Compare Java runtime/compile settings in both |

**How to read errors:** inspect the **exact root error line + the actual selected compiler version**, not just the Java number in `pom.xml`. If toolchains are enabled, the first question is which toolchain was selected and whether `jdkHome` points to a real JDK.

## 13. Ordered diagnostic workflow

### Step 1 — identify the exact Maven CLI running

```bash
mvn -version
```

Record Maven version, Java version, Java home, and OS. If the project uses the Wrapper, run `./mvnw -version` (or `mvnw.cmd -version` on Windows) to inspect the Maven distribution and JVM as the project actually runs it.

### Step 2 — compare shell Java with Maven

```bash
echo "$JAVA_HOME"
java -version
javac -version
```

Do not treat `javac -version` as the final word if the POM uses Toolchains or `fork`/`executable`. It is only one data point for comparison.

### Step 3 — inspect the effective POM

```bash
mvn help:effective-pom
```

Check `maven.compiler.release`, Compiler Plugin, Toolchains Plugin, `jdkToolchain`, `fork`, `executable`, active profiles, and plugin management. In a multi-module project, pass `-f path/to/pom.xml` or select the target module so you do not inspect the wrong aggregator POM.

### Step 4 — check toolchain selection in logs

```bash
mvn -B -ntp clean compile
```

If Toolchains Plugin runs, look for `"Required toolchain"` and `"Found matching toolchain"`. If more detail is needed:

```bash
mvn -B -ntp -e clean compile
```

When deep debugging is truly required, `-X` reveals more configuration details; logs may expose local paths, repository URLs, and other sensitive data, so redact before sharing. Do not leave debug logging enabled in CI jobs with credentials without a clear reason.

### Step 5 — verify bytecode rather than guessing from the POM

```bash
javap -verbose target/classes/demo/App.class
```

Expect major 61 for Java 17 release. Note that `javap` can read a class created by an **old** build if you skip `clean`; verify timestamps and clean `target/` properly when proving fresh output.

### Step 6 — run on the target runtime

```bash
/opt/jdks/temurin-17/bin/java -cp target/classes demo.App
```

Adjust the path for your machine. In projects with external dependencies, `target/classes` alone may be insufficient; provide the full runtime classpath or an appropriate launcher/package.

### Step 7 — verify test runtime and production

Inspect Surefire/Failsafe/toolchains configuration and execute the test matrix on the Java version required by production. For Docker, inspect the runtime image JDK/JRE/tag; never assume the builder image and runtime image are identical.

## 14. Reasoning exercises

**Exercise 1:** `mvn -version` prints Java 21. The POM sets `maven.compiler.release=17` and **has no Toolchains**. Which JDK does Compiler Plugin use by default?

**Answer:** Typically the compiler of the JDK running Maven (**21**), while receiving target `--release 17` and emitting major 61 bytecode (if sources and dependencies are compatible). `--release` does not switch to `javac 17`.

**Exercise 2:** Maven runs on JDK 21; the POM configures Toolchains requiring JDK 17 and `toolchains.xml` points to a real JDK 17. What will `mvn -version` print?

**Answer:** It still prints **Java 21** for Maven's JVM. Toolchains selects **JDK 17** for the compiler and toolchain-aware goals; `mvn -version` does not change.

**Exercise 3:** You have a JDK 17 compiler, yet the POM sets `<release>21</release>`. Can you build Java 21 simply by upgrading the Maven version?

**Answer:** No. The actual compiler must support release 21. Upgrading Maven cannot turn `javac 17` into `javac 21`.

**Exercise 4:** The compiler produces major version 61. Can you conclude the compiler ran on JDK 17?

**Answer:** No. JDK 21 with `--release 17` also produces major 61. Check compiler selection, logs, and toolchains.

**Exercise 5:** A third-party library contains major 65 classes while your app is compiled with `--release 17`. Is running on Java 17 guaranteed to succeed?

**Answer:** No. A dependency built for Java 21 may fail to load on Java 17, regardless of your app classes targeting 17.

**Exercise 6:** Surefire tests run on Java 21 while production runs Java 17. Is compiling with `--release 17` safe enough?

**Answer:** Not yet. You need runtime tests on Java 17 in CI/smoke/integration checks, verifying dependencies, native integration, reflection, and runtime flags.

**Exercise 7:** Can a `"No toolchain matched"` error be fixed merely by changing `<maven.compiler.release>21</maven.compiler.release>`?

**Answer:** No. Toolchain selection is missing or mismatched a JDK; changing the target neither installs a JDK nor fixes `toolchains.xml`.

## 15. Checklist before concluding a project uses the right Java version

- [ ] I ran `mvn -version` in the **exact terminal, CI, or IDE runner** executing the build.
- [ ] I distinguished Maven's Java runtime from Java on the shell `PATH` and `JAVA_HOME`.
- [ ] I know whether Compiler Plugin uses the default compiler, Toolchains, or `fork`/`executable`.
- [ ] If using Toolchains, `~/.m2/toolchains.xml` points to an actual installed JDK with matching version/vendor.
- [ ] I set the target release via `maven.compiler.release` or plugin configuration.
- [ ] I understand `--release` neither installs/selects a JDK nor extends an older compiler's capabilities.
- [ ] I ran `javap -verbose` and observed the class file major version matching the expected release.
- [ ] I do not assume matching bytecode major version proves the compiler JDK version.
- [ ] I verified the test runner JDK (Surefire/Failsafe) separately from Maven's JVM if needed.
- [ ] I tested running on the **runtime JDK** the application will actually use.
- [ ] I checked third-party dependency bytecode whenever encountering `UnsupportedClassVersionError`.
- [ ] I pinned Maven/plugin versions sensibly and documented minimum JDK requirements.
- [ ] I avoided hardcoding one machine's local path in the team's shared POM.
- [ ] In CI, required JDKs are installed and provisioned inside the same job with proper permissions/configuration.
- [ ] After changing Java versions, I ran `mvn clean verify` and relevant smoke/integration tests.

**Summary:** `JAVA_HOME` and the Maven launcher determine **the JVM that starts Maven**; Maven Compiler Plugin defaults to that JVM's compiler, while **Toolchains** or an external `javac` allow choosing **an independent compilation JDK**. `maven.compiler.release` governs **language syntax, standard APIs, and target bytecode**, not JDK selection. To verify accurately, combine **`mvn -version` + Compiler/Toolchains logs + `javap` + executing on the target runtime**.

## Official Apache Maven and Java Documentation

- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven Toolchains Plugin — Usage](https://maven.apache.org/plugins/maven-toolchains-plugin/usage.html)
- [Apache Maven Toolchains Plugin — JDK Toolchain](https://maven.apache.org/plugins/maven-toolchains-plugin/toolchains/jdk.html)
- [Apache Maven Compiler Plugin — Compiling Sources Using a Different JDK](https://maven.apache.org/plugins/maven-compiler-plugin/examples/compile-using-different-jdk.html)
- [Apache Maven Compiler Plugin — Setting the --release Option](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven — Guide to Targeting a Java Version](https://maven.apache.org/guides/mini/guide-java-target.html)
- [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html)
- [OpenJDK/Oracle Java SE 17 — javac Documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html)
- [OpenJDK/Oracle Java SE 17 — javap Documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javap.html)
