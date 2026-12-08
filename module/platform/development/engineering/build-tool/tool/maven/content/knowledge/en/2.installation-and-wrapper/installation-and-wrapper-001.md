# Preparing the JDK and Checking Compatibility with the Maven Version

> **Scope:** Build Tool Maven → Installation and Wrapper. This article focuses on preparing the Java Development Kit (JDK), identifying the JDK that Maven actually uses, and evaluating whether the Java version satisfies Maven, plugins, and the project. Full steps for installing Maven and Maven Wrapper belong to separate articles.

## 1. Learning Objectives

After this article, you can:

1. Distinguish between the **JDK running Maven**, the **JDK used to compile source code**, the **Java version targeted by the project**, and the **Java running the packaged application**.
2. Choose a JDK suitable for the Maven branch in use; understand why Maven being able to run still does not guarantee the project builds successfully.
3. Check `java`, `javac`, `JAVA_HOME`, `PATH`, and `mvn -version` on Windows, Linux, and macOS.
4. Configure the environment, resolve conflicts between multiple JDK installations, and recognize common compatibility errors.
5. Use `maven.compiler.release` or Maven Toolchains when you need to compile for a specific Java version.

## 2. Four Versions You Must Distinguish

A **JDK** contains the JVM, platform libraries, and development tools such as `javac`. The **JVM** executes Java bytecode; `java` launches the JVM, while `javac` compiles source code. Having only a legacy Java Runtime Environment (JRE) or a minimal runtime does not guarantee `javac` is present.

Maven is a build orchestration tool: Maven runs on **a JVM**, reads `pom.xml`, and then invokes plugins to compile, test, package, and perform other tasks. In the standard case, the Compiler Plugin uses the compiler from the JDK running Maven; Maven Toolchains or plugin-specific configuration can change the JDK used for compilation.

```text
Terminal / CI
  ├─ java + JAVA_HOME + PATH ──> JVM running Maven
  │                               ├─ reads pom.xml
  │                               └─ runs Maven plugins
  └─ Compilation JDK (defaults to the JDK running Maven; can use Toolchains)
                                  └─ javac --release N ──> .class files
                                                           └─ JVM running the application
```

Four questions need to be answered separately:

| Layer | Question | How to check or configure |
| --- | --- | --- |
| **Maven core** | What minimum Java version does this Maven version need to start? | Maven release documentation and `mvn -version` |
| **Maven plugin** | Do Compiler, Surefire, Spring Boot plugin… have their own Maven/JDK requirements? | Each plugin's documentation, plugin versions in `pom.xml`, errors when running goals |
| **Compilation** | Which JDK is used and which Java version is the generated code compatible with? | `javac -version`, `maven.compiler.release`, Toolchains |
| **Running the application** | Does the application runtime environment have a new enough JVM? | `java -version` on the actual target machine and framework/library requirements |

For example: **Maven 3.9 + JDK 21 + `release=17`** is a sound configuration: Maven runs on Java 21 and `javac` generates code targeting Java 17. Conversely, **Maven 3.9 + JDK 11 + `release=17`** cannot compile Java 17 with the default `javac` 11; a 17+ compilation JDK is required.

**Foundational rule:** The JDK running Maven must meet the minimum requirement of *Maven core* and the running plugins; the compilation JDK must support the target Java version; the JVM running the artifact must support the bytecode and libraries used. These three conditions are independent.

## 3. Looking Up Java Requirements by Maven Branch

According to Apache Maven's release history and official guidelines:

| Maven branch | Minimum Java to **run Maven** | Notes |
| --- | --- | --- |
| Maven **3.8.x** and common 3.6.x releases | Java **7** | End-of-life legacy branches; do not choose for new projects just because old Java is needed. |
| Maven **3.9.x** | Java **8** | Suitable for many current projects; plugins may require a higher JDK. |
| Maven **3.10.x** | Java **8** | Same regarding the minimum Java level of Maven core. |
| Maven **4.x** (release candidate branch at the time of writing) | Java **17** | Cannot run on JDK 8/11; evaluate plugin compatibility and project configuration when migrating from Maven 3. |

This is the **minimum to launch Maven**, not a recommendation to choose the lowest JDK for every project. For instance, Maven 3.9 can start on JDK 8, but a Spring Boot project or a specific plugin may require JDK 17/21. Maven and plugin versions continue to evolve; when upgrading, check [Maven Releases History](https://maven.apache.org/docs/history.html), [Maven Installation](https://maven.apache.org/install.html), and the documentation of the plugins actually used.

A maintainable selection approach:

1. Determine the Java version required by **source code, frameworks, and the runtime environment**; prefer a currently supported JDK, such as JDK 17 or 21 when suitable for the project.
2. Determine the Maven core supported by the project/CI; for Maven 3 projects, prefer a still-maintained branch.
3. Check the Maven/JDK requirements of plugins, especially when upgrading compiler, test, code generation, or framework plugins.
4. Choose a specific JDK version for personal machines and CI; standardize how it is specified to avoid "works on my machine".
5. Consider Maven 4 only after verifying the Java 17+ requirement and compatibility of all plugins.

## 4. Installing or Selecting a Complete JDK

You can use a JDK distribution aligned with project policy (for example Eclipse Temurin, Oracle JDK, Amazon Corretto, Azul Zulu). The choice of vendor does not change basic Java syntax, though it affects installation method, paths, update lifetime, and support policy.

**Post-installation checkpoints:**

- There is a JDK root directory containing `bin/java` and `bin/javac` (on Windows, `java.exe`, `javac.exe`).
- Both `java -version` and `javac -version` can run, and the version numbers match the intended JDK.
- `JAVA_HOME`, if set, points to the **JDK root directory**, for example `/opt/jdk-17` or `C:\Program Files\Java\jdk-17`; it must **not** point to `bin`, `java.exe`, or a JRE directory.
- `PATH` allows the terminal to find Java and Maven. The order of entries in `PATH` can determine which Java installation is invoked.
- Open a **new terminal** after modifying OS environment variables or IDE settings.

In a project with multiple JDKs, do not just look at the list of installed JDKs. Check which version the **terminal/IDE/CI actually running the build** is using.

## 5. Minimum Verification Command Set

### 5.1. Windows PowerShell

```powershell
java -version
javac -version
$env:JAVA_HOME
Get-Command java, javac, mvn | Select-Object Name, Source
where.exe java
where.exe javac
where.exe mvn
mvn -version
```

`java -version` typically writes its output to standard error (stderr); that **does not mean the command failed**. `Get-Command` shows the command resolved by PowerShell; `where.exe` shows the executables present in `PATH`. If `mvn` is not installed or not yet in `PATH`, `mvn -version` alone may report that the command was not found.

### 5.2. Linux/macOS (Bash, Zsh)

```bash
java -version
javac -version
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
command -v java
command -v javac
command -v mvn
mvn -version
```

`command -v` shows the command location chosen by the shell. On macOS, `/usr/libexec/java_home -V` often helps list JDKs recognized by the system. On Linux, `/usr/bin/java` may be a symlink managed via alternatives, so the actual target path may differ from the path seen initially.

### 5.3. Reading Maven Output

**Illustrative** example (patch numbers, vendor, and paths vary by machine):

```text
Apache Maven 3.9.x
Maven home: /opt/apache-maven
Java version: 17.0.x, vendor: Eclipse Adoptium
Java home: /opt/jdk-17
Default locale: en_US, platform encoding: UTF-8
OS name: "linux", ...
```

Read three key items accurately: **Maven version** (the Maven version running), **Java version** (the JVM running Maven), and **Java home** (the Java path Maven actually uses). If `java -version` shows 21 while `mvn -version` shows 17, that is a signal to check `JAVA_HOME`, the Maven launcher script, or IDE configuration; do not infer that Maven is running on JDK 21.

If using Maven Wrapper, go to the project root directory and run `./mvnw -version` on Linux/macOS, or `.\mvnw.cmd -version` in Windows PowerShell. The Wrapper selects **the project's Maven distribution**, but still needs Java satisfying that Maven version's requirements. Maven Wrapper does not automatically replace preparing a suitable JDK.

## 6. Configuring JAVA_HOME and PATH Properly

### 6.1. Linux: configuring for the current terminal session

Replace `/opt/jdk-17` with an **actual** JDK directory on your machine:

```bash
export JAVA_HOME=/opt/jdk-17
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
mvn -version
```

To persist across new sessions, you can place those two `export` commands in the appropriate shell configuration file such as `~/.bashrc` or `~/.zshrc`; for services or CI, set the variables in the configuration of the **actual process**, without relying on personal interactive shells. Make sure the path to the JDK matches your distro/OS; do not copy example paths verbatim.

### 6.2. macOS: selecting an installed JDK

```bash
/usr/libexec/java_home -V
export JAVA_HOME="$(/usr/libexec/java_home -v 17)"
export PATH="$JAVA_HOME/bin:$PATH"

java -version
javac -version
mvn -version
```

`java_home -v 17` returns a result only when the system recognizes a corresponding JDK 17. If you need to pin versions across multiple projects, use a JDK selection mechanism agreed upon by the team and re-verify Maven after switching.

### 6.3. Windows PowerShell: configuring for the current session

Replace the path below with your actual JDK installation directory:

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-17'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
mvn -version
```

For persistent configuration, set `JAVA_HOME` in Windows **Environment Variables** and then add `%JAVA_HOME%\bin` to User or System `Path` according to machine policy. Close and reopen terminals/IDEs. Avoid overwriting the entire `Path` just to add a JDK; careless use of `setx PATH` can wipe existing path entries.

If installing Maven manually, Maven's `bin` directory must also be in `PATH` to invoke `mvn`. When using the Wrapper, you can run `mvnw` in a project even without a global Maven installation, provided the Java environment is valid.

## 7. Practical Proof: JDK 17 + Maven 3.x + Runnable Code

To clearly separate the **JDK running Maven** from the **target Java for compilation**, create the following small project using JDK 17+ and Maven 3.9/3.10. Structure:

```text
check-jdk-maven/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── dev/
                └── example/
                    └── App.java
```

Contents of `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.example</groupId>
    <artifactId>check-jdk-maven</artifactId>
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
                <version>3.14.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Contents of `src/main/java/dev/example/App.java`:

```java
package dev.example;

public class App {
    public static void main(String[] args) {
        System.out.println("JDK 17 va Maven da san sang!");
    }
}
```

From the directory containing `pom.xml`, run:

```bash
java -version
javac -version
mvn -version
mvn -B -ntp compile
java -cp target/classes dev.example.App
```

If all steps succeed, the **stdout of the final Java command** is exact:

```text
JDK 17 va Maven da san sang!
```

`mvn compile` may download the compiler plugin and required dependencies/plugins from repositories on the first run; network connectivity or a populated Maven cache is required. `[INFO]` log lines and build duration depend on the environment, so they are not fixed in the example.

Here:

- `mvn -version` proves Maven has **started on a specific JVM**.
- `maven.compiler.release=17` tells the compiler to generate classes using the language level, Java SE APIs, and bytecode format appropriate for Java 17 when using a `javac` that supports the `--release` option.
- If running on JDK 21 with `release=17`, the program is still compiled targeting Java 17; test the application on an actual Java 17 JVM if operational compatibility is a strict requirement.
- `release=17` does not enable Maven to run on a JDK that fails to satisfy Maven core/plugins themselves, nor does it allow `javac` 11 to compile Java 17 features.

Why prefer `release` over just `source` and `target`? The `source`/`target` pair controls syntax/bytecode, whereas `--release` (since JDK 9) also checks the **API surface of the target Java version**, helping avoid accidentally calling newer APIs and hitting runtime errors on older JVMs. Not every JDK supports cross-compiling back to every historical Java version; verify `--release` support on your actual JDK.

## 8. Evaluating Compatibility Scenarios

| Scenario | Verdict | How to handle |
| --- | --- | --- |
| Maven 3.9, Maven JVM is JDK 17, `release=17` | **Meets** basic conditions | Continue checking plugins, dependencies, tests, and deployment environment. |
| Maven 3.10, Maven JVM is JDK 21, `release=17` | **Meets** basic conditions | Use `--release 17` and test in practice on Java 17. |
| Maven 4, Maven JVM is JDK 11 | **Does not meet** Maven 4 minimum | Run Maven 4 on JDK 17+ or choose a Maven version compatible with the project. |
| Maven 3.9, Maven JVM is JDK 8, project requires Java 17 | **Insufficient** compilation JDK under default configuration | Upgrade compilation JDK to 17+; if it must differ from the JDK running Maven, see Toolchains. |
| Maven 3.9, Maven JVM is JDK 17, `release=21` | **Cannot** compile Java 21 with default `javac` 17 | Use JDK 21+ for the compiler, optionally via Toolchains. |
| Maven core runs, but a plugin reports a higher Java/Maven requirement | **Does not meet** plugin requirement | Read the minimum version message; consider upgrading JDK/Maven or choosing a supported plugin version. |

The "meets" verdicts in the table evaluate only the **Maven–JDK–Java release axis**. A project can still fail due to dependencies, plugins, build system, network, or source code.

## 9. When Maven Runs on One JDK but Needs to Compile with Another

**Maven Toolchains** allows Toolchains-aware plugins to select a JDK different from the JVM running Maven. For example: a machine has JDK 17 and JDK 21; Maven 3.9 runs on JDK 17, while the project needs to compile with JDK 21.

Declare `~/.m2/toolchains.xml` (Windows: `%USERPROFILE%\.m2\toolchains.xml`) on the **build machine**, replacing `/path/to/jdk-21` with the real path:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>21</version>
        </provides>
        <configuration>
            <jdkHome>/path/to/jdk-21</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

To make the **Compiler Plugin** select the declared toolchain, you can configure the plugin in `pom.xml` as follows (placed inside `<build><plugins>`):

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.0</version>
    <configuration>
        <jdkToolchain>
            <version>21</version>
        </jdkToolchain>
        <release>21</release>
    </configuration>
</plugin>
```

Every machine/CI runner must have the corresponding JDK path; `toolchains.xml` is usually a **machine-local** configuration. If no matching toolchain is found, the build fails. Some other plugins require separate Toolchains configuration or using `maven-toolchains-plugin` to select a shared toolchain; **do not assume every plugin and test step automatically switches to JDK 21**. For instance, a class compiled for Java 21 cannot run on a Java 17 JVM just because Maven compiled it successfully.

Use Toolchains only when there is an actual requirement. For typical projects, configuring one consistent JDK for Maven, compiler, and CI is easier to operate.

## 10. IDE, Maven Wrapper, and CI: Checking the Same Source of Truth

- **Terminal:** `mvn -version` (or `./mvnw -version`) proves the JVM of the exact Maven process that just ran.
- **IDE:** Project SDK, Java Compiler, and Maven Runner/JDK can be **three separate settings**. Open the IDE's Maven Runner/JDK configuration and inspect Maven logs, rather than inferring from the SDK displayed for the project.
- **Maven Wrapper:** `mvnw`/`mvnw.cmd` pins or selects the Maven version declared in the Wrapper configuration; it **does not automatically guarantee the right JDK**. Check the Wrapper `-version` output in each environment.
- **CI:** Set up the JDK before the Maven step, invoke the Wrapper if the repo uses one, and print `java -version`, `javac -version`, and `./mvnw -version` at the start of the job log. Ensure the image/runner includes both the required compiler JDK and any toolchain if the project uses one.
- **Post-build application:** verify the JDK/JRE in the deployment image or host. Do not conclude an application runs on Java 17 merely because it built on Java 21.

A team should explicitly document in project docs: Maven/Wrapper version, JDK running Maven, `maven.compiler.release`, target Java runtime, and any plugin/framework JDK requirements. Whenever one of those values changes, update CI at the same time.

## 11. Troubleshooting by Symptom

### `mvn` is not recognized

**Symptom:** `mvn: command not found` (Unix) or "The term 'mvn' is not recognized" (PowerShell).

**Possible causes:** Maven is not installed globally, Maven's `bin` is not added to `PATH`, or the shell has not loaded the updated environment variables.

**Check:** `command -v mvn` (Unix) or `Get-Command mvn` (PowerShell). If the project has a Wrapper, run `./mvnw -version` / `.\mvnw.cmd -version` according to your OS.

### `JAVA_HOME is not defined correctly` or Maven uses the wrong JDK

**Possible causes:** `JAVA_HOME` points to `bin`/JRE/a moved directory, or Maven prioritizes `JAVA_HOME` over a different `java` in `PATH`.

**Check:** print `JAVA_HOME`, confirm `bin/java` and `bin/javac` exist inside that directory, compare `java -version` with `mvn -version`, then fix the variable and open a new terminal.

### `No compiler is provided in this environment`

**Meaning:** the plugin cannot access a suitable Java compiler; typically a runtime without `javac` is being used or the JDK configuration is wrong.

**Fix:** install/select a complete JDK, run `javac -version`, verify `mvn -version`, and configure Toolchains if the project compiles with a different JDK.

### `release version 21 not supported` or `invalid target release: 21`

**Meaning:** the selected compiler is too old for the desired `release`. For example, `javac` 17 cannot compile code targeting Java 21.

**Fix:** select a 21+ compiler JDK, or lower the target Java version **only when the project's functional requirements allow it**. Check the compiler actually invoked, not just which JDKs are installed.

### `UnsupportedClassVersionError`

**Meaning:** the application runtime JVM is too old for the compiled classes. For example, class file version **65** (Java 21) cannot run on a JVM supporting only up to version **61** (Java 17).

**Fix:** upgrade the JVM running the application or recompile for a supported target Java version, while ensuring libraries/frameworks are compatible. Do not attempt to fix this error merely by changing the Maven version.

### Maven starts, but a plugin reports a higher Java/Maven requirement

**Meaning:** Maven core and the plugin have different requirements. The plugin may be compiled for a newer JDK or require newer Maven APIs.

**Fix:** read the exact plugin name, version, and requirement in the log; check the plugin version's documentation; align `pom.xml` and CI. Arbitrarily downgrading plugins may drop needed bug fixes or features.

### Build works in the IDE but fails in terminal/CI

**Possible causes:** the IDE uses its own bundled Maven/JDK, `JAVA_HOME` differs, the shell loads a Java version via a manager/alternatives, or CI lacks Toolchains.

**Fix:** compare in the same order: `java -version` → `javac -version` → `mvn -version` (or Wrapper) → `release` in `pom.xml` → JDK used for tests/runtime.

## 12. Hands-On Exercises and Self-Check Questions

**Exercise 1 — verify the environment:** On your machine, record four pieces of information: (a) `java` version, (b) `javac` version, (c) the `Java version` line in `mvn -version` or Wrapper `-version`, (d) the project's target Java version. If (a) and (c) differ, trace the cause in `JAVA_HOME`, `PATH`, or the Maven Runner.

**Exercise 2 — Java 17 build:** Use the project in Section 7. Run `mvn -B -ntp compile`, then run the class with `java -cp target/classes dev.example.App`. Confirm the exact message is printed. Try changing `maven.compiler.release` to `21` while the actual compiler is still JDK 17; analyze why the compile step fails. Revert to `17` after the exercise.

**Exercise 3 — decision making:** A project uses Maven 3.9 and JDK 11 and must upgrade to Maven 4. What needs to change? Answer: Maven 4 requires **JDK 17+ to run**; also check plugin compatibility, source code Java requirements, and Wrapper/CI configuration. Do not infer that upgrading Maven alone raises the application's target Java version.

## 13. Checklist Before Learning Maven

- [ ] Identified the Java required for **Maven core**, **plugins/frameworks**, **source code**, and **runtime**.
- [ ] `java -version` and `javac -version` return the chosen JDK.
- [ ] `JAVA_HOME` (if used) points to the **JDK root directory**, and `PATH` does not resolve the wrong Java version.
- [ ] `mvn -version` or Maven Wrapper `-version` confirms the expected **Maven version**, **Java version**, and **Java home**.
- [ ] `pom.xml` declares an appropriate target Java level, preferring `maven.compiler.release` with a supporting compiler.
- [ ] IDE and CI use the JDK/Maven configuration published by the project.
- [ ] Ran at least one compilation and tested the program on the actual JVM the application will use.

## 14. Official Documentation

1. [Apache Maven — Installation](https://maven.apache.org/install.html): JDK requirements, `JAVA_HOME`, and installing Maven.
2. [Apache Maven — Releases History](https://maven.apache.org/docs/history.html): Maven versions and minimum Java levels.
3. [Apache Maven Compiler Plugin — Setting the --release of the Java Compiler](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): how to use `maven.compiler.release`.
4. [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html): selecting a compilation JDK different from the JVM running Maven.
5. [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html): Java 17+ requirement and checkpoints when upgrading to Maven 4.
