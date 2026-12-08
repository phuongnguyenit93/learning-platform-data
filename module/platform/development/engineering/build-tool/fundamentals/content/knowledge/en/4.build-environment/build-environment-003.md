# Distinguishing Build Tool JDK, Compiler JDK, and Application Runtime JDK

In a Java project, the phrase "using Java version 17" can refer to several different things: using Java 17 to run Maven or Gradle, using the JDK 17 compiler to generate bytecode, or running the application on JVM 17 after deployment. These three things are related, but they do not have to use the same JDK.

When configuring a build environment, three roles should be clearly separated:

1. **Build tool JDK:** the JVM running Maven, Gradle, and their plugins.
2. **Compiler JDK:** the JDK providing `javac` (or the configured compiler) to compile Java source code.
3. **Application runtime JDK:** the Java runtime in the application execution environment, such as a server, user machine, or container.

A project can use JDK 21 to run Gradle, use JDK 17 as the compiler toolchain and produce Java 17-compatible bytecode, and then run the application on Java 17. This is a valid configuration as long as the Gradle and plugin versions support JDK 21, a JDK 17 compiler is installed or provisioned for the build, and the application's dependencies are also compatible with Java 17.

## 1. Three Java Roles in a Build Process

### 1.1. Build Tool JDK

Maven and Gradle are written to run on the JVM. When you invoke `mvn`, `mvnw`, `gradle`, or `gradlew`, a Java process is launched to run the build tool. The JDK providing the JVM for that process is referred to here as the **build JDK** or **build tool JDK**.

This JDK determines the Java environment seen by Maven/Gradle itself and the plugins running inside it. A build tool version has its own requirements regarding which Java versions are supported to run it. For example, an older Gradle version may not run on a newer JDK, even if the project's source code can be compiled with that Java version. Similarly, a Maven or Gradle plugin may have its own compatibility limits.

Normally, the build JDK is determined via `JAVA_HOME` and `PATH`. With Gradle, the daemon JVM can also be controlled via settings like `org.gradle.java.home` or daemon JVM selection mechanisms in supported Gradle versions. Because Gradle can keep a daemon running in the background, the invoking process's JVM and the daemon's JVM must be distinguished during diagnosis.

The build JDK does not automatically determine the application's bytecode version. If Gradle runs on JDK 21, that does not mean the application must run on Java 21. To choose the compiler JDK and the application's compatibility level, separate configuration is needed.

### 1.2. Compiler JDK

The compiler JDK is the JDK that provides the compiler used to translate `.java` source code into `.class` bytecode. For the standard Java compiler, that program is `javac`.

If no separate toolchain is configured, build tools typically use the compiler from the JDK currently running the build process. In that case, the build JDK and compiler JDK may be the same installation. However, both Maven and Gradle provide mechanisms for a project to select a separate compiler JDK, decoupled from the JDK running the build tool.

Two choices should be distinguished:

- **Compiler JDK:** the JDK version that actually provides `javac`.
- **Target Java release:** the Java language, bytecode, and API version that the source code is allowed to use.

These two choices are not synonymous. For example, a JDK 21 compiler can compile source code for Java 17 using the `--release 17` option. In that case, the compiler is still `javac` from JDK 21, while the output is constrained to the Java 17 platform. Conversely, merely installing JDK 17 does not guarantee every module is compiled for Java 17 if the project configuration requests another version or a plugin does not apply the corresponding option.

The `--release N` option of `javac` combines the source language level, target bytecode format, and the public Java APIs corresponding to release N. This is a reliable way to compile with a newer JDK while preserving compatibility with an older Java version supported by the compiler.

### 1.3. Application Runtime JDK

After compilation and packaging, the application needs a Java environment to run. The JVM in that environment reads bytecode, loads classes, executes code, and provides runtime APIs. Here we call this Java version the **Java runtime** or **application runtime Java**.

In a development environment, the runtime usually comes from a JDK installed on the machine. When deployed, the application can run on a full JDK or an appropriate runtime image; many environments previously used a standalone JRE. What matters is that the deployment environment provides the JVM and APIs required by the application and its dependencies.

The application's runtime can differ from the build JDK. For example, the build runs on JDK 21 while the application is compiled for Java 17 and deployed on Java 17. If the application is compiled for Java 21, a Java 17 environment cannot run that bytecode and will typically fail with an unsupported class file version error.

In addition to bytecode version, the runtime must also provide the APIs used by the application and libraries. A dependency compiled for Java 21 can prevent the application from running on Java 17, even if the application's own source code was compiled with `--release 17`. Therefore, inspect the dependency graph and minimum Java requirements of each library as well.

## 2. Visualizing the Three JDKs in One Flow

```mermaid
flowchart TD
    A[Build machine or CI] --> B[Build tool JDK]
    B --> C[Maven or Gradle and plugins]
    C --> D[Select compiler JDK / javac]
    D --> E[Compile for target Java release]
    E --> F[JAR / WAR / artifact]
    F --> G[Deployment environment]
    G --> H[Application runtime JDK or Java runtime]
```

The diagram shows three points to configure and verify. The build tool runs in the first JVM; the compiler is selected for the compilation step; the artifact runs in the target environment's runtime. A small project can use the same JDK for all three points. A project supporting multiple Java versions or running on CI may separate them.

| Role | Question to Answer | Common Ways to Check |
|---|---|---|
| Build JDK | Which Java is Maven/Gradle running on? | `mvn -version`, `./gradlew --version`, daemon JVM info |
| Compiler JDK | Which `javac` is compiling source code? | Toolchain configuration, compiler logs, `javac -version` in the exact environment |
| Target Java release | Which bytecode and APIs are allowed? | `--release`, `maven.compiler.release`, `options.release`, or equivalent config |
| Application runtime | Which Java will the application actually run on? | `java -version` on the deployment machine/container and runtime image config |

## 3. Why Should the Three Roles Not Be Lumped Together?

### 3.1. Build Tool Requirements Differ from Application Requirements

Build tools and plugins are separate Java programs. They may need a newer JDK to run, while the product they build must still run on an older Java to match customer environments.

For example, a team may need a newer Gradle version to use current plugins or build features. That Gradle version requires JDK 17 or newer to run. However, the product still needs to support Java 11 servers. In that case, choose a build JDK supported by Gradle, then configure the compiler to produce Java 11-compatible output if the compiler and dependencies allow it.

Do not downgrade the build JDK just because the application runtime is older. First check the execution requirements of the build tool, then separate the compilation and product runtime configurations.

### 3.2. Using a Newer Compiler to Build Applications for an Older Runtime

A newer compiler can support multiple older releases. For instance, JDK 21 can compile source code for Java 17 using `--release 17`. This lets a team use a modern compiler and tools while still releasing applications for a Java 17 environment.

However, `--release` does not automatically make all dependencies compatible. If a JAR on the classpath only supports Java 21, the application can still fail when running on Java 17. Check the bytecode and runtime requirements of all dependencies.

### 3.3. Tests May Run on a Different Runtime

Build JDK, compiler JDK, and production runtime are the three primary roles, but a project can also have a **test runtime**. The test runtime is the JVM running tests. Tools can run tests using a JDK selected via toolchain or a separately configured JVM.

If production uses Java 17, running tests only on Java 21 is not enough to prove Java 17 compatibility. Run at least one test pass on the exact target runtime version, especially when the project supports multiple Java versions.

## 4. Environment Variables and Local Inspection Commands

### 4.1. `JAVA_HOME` and `PATH`

`JAVA_HOME` usually points to the JDK installation directory used by command-line tools or build scripts. `PATH` determines where the shell finds `java`, `javac`, `mvn`, or other scripts.

These two variables are related but not the same. You can set `JAVA_HOME` to JDK 17 while `PATH` still finds JDK 21's `java.exe` first. In that case, some tools use `JAVA_HOME`, whereas running `java` directly uses the path found first in `PATH`.

On Windows PowerShell, check with:

```powershell
$env:JAVA_HOME
Get-Command java
Get-Command javac
java -version
javac -version
```

To see all locations where `java` can be found in `PATH`:

```powershell
where.exe java
where.exe javac
```

On macOS or Linux:

```bash
echo "$JAVA_HOME"
command -v java
command -v javac
java -version
javac -version
which -a java
which -a javac
```

If `java -version` and `javac -version` return two different versions, check the `PATH` order, `JAVA_HOME`, and IDE or build tool configurations. Do not look at just one command and assume the entire environment uses the same JDK.

### 4.2. Checking the JDK Running Maven

Use the Maven Wrapper if the project provides one:

```bash
./mvnw -version
```

Or on Windows:

```powershell
.\mvnw.cmd -version
```

The output shows the Maven version and details about the Java that Maven is running with, including Java version and Java home. This describes the JVM running Maven. It does not prove the compiler plugin is using the JDK you expect, because the compiler may be selected via Maven Toolchains.

### 4.3. Checking the JDK Running Gradle

Use the Gradle Wrapper:

```bash
./gradlew --version
```

Or on Windows:

```powershell
.\gradlew.bat --version
```

The output reports the Gradle version and related JVM details. Depending on the Gradle version, the output may distinguish between Launcher JVM and Daemon JVM. The Launcher JVM launches the wrapper/Gradle client; the Daemon JVM executes long-lived builds. If the two values differ, inspect `JAVA_HOME`, `org.gradle.java.home`, and daemon JVM configuration.

### 4.4. IDEs May Use Separate JDKs

IDEs usually have at least two settings that are easily confused:

- The project/module JDK, used to understand source code, suggest APIs, or configure the language level.
- The JDK used to run Maven/Gradle inside the IDE, i.e., the JVM launching the build tool.

Some IDEs also have per-module or per-run-configuration JDK settings. Therefore, a build succeeding from the terminal does not guarantee a build invoked from the IDE uses the same JDK, and vice versa. When results differ, compare the JVM info in the logs of both runs.

## 5. Configuring Maven to Separate Build JDK and Compiler JDK

Maven typically runs with the JDK selected via the shell environment or Maven execution settings. If no toolchain is selected, Maven Compiler Plugin usually uses the compiler from the JDK running Maven. To use a different compiler JDK, Maven Toolchains can be configured.

### 5.1. Selecting the JDK Running Maven

For example, on a machine with JDK 21, set `JAVA_HOME` to JDK 21 before running the wrapper. Path syntax depends on the OS and installation method.

In PowerShell, for example:

```powershell
$env:JAVA_HOME = 'C:\Java\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
.\mvnw.cmd -version
```

This configures the current PowerShell session. Maven Wrapper will then run using the Java selected by that environment, provided the Maven version supports JDK 21.

### 5.2. Declaring Compiler JDK with Maven Toolchains

Maven Toolchains lets a project request a toolchain type, while each developer machine or CI machine maps that request to an installed JDK path.

On the machine, configure a `toolchains.xml` file, typically located at:

```text
${user.home}/.m2/toolchains.xml
```

Example content for JDK 17:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
        </provides>
        <configuration>
            <jdkHome>/path/to/jdk-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
```

Replace `/path/to/jdk-17` with the actual JDK 17 installation path on the machine. On Windows, the path could be `C:\Java\jdk-17`. This file usually contains local paths, so do not commit a path valid only on one developer's machine to a shared repository.

In the POM, configure the Maven Toolchains Plugin to select JDK 17 from the declared toolchains:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-toolchains-plugin</artifactId>
            <version>3.2.0</version>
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
                    </jdk>
                </toolchains>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Once a toolchain is selected, toolchain-aware Maven plugins can use that JDK. Maven Compiler Plugin supports toolchains to run the compiler from the chosen JDK. Check the plugin version managed by your project and the build logs to confirm the actual compiler.

### 5.3. Setting the Target Java Release

In the POM, you can declare the target release level:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

In real projects, manage the Maven Compiler Plugin version explicitly and ensure that the plugin version supports the `maven.compiler.release` property. The toolchain selects the JDK providing the compiler; the release property constrains the language, bytecode, and Java APIs used. These two configurations solve two different problems.

### 5.4. Reading Maven Configuration Correctly

When reading a POM, distinguish between:

- `JAVA_HOME` and Java home in `mvn -version`: the JDK running Maven.
- Maven Toolchains and `toolchains.xml`: the JDK selected for toolchain-aware plugins.
- `maven.compiler.release`: the Java version the compiler is asked to target.
- Maven Surefire/Failsafe or test plugins: the actual JVM used to run tests, which may need corresponding configuration or a toolchain.

Do not deduce the compiler JDK solely from `mvn -version`. If the build uses toolchains, Maven's Java home and the compiler's Java home can differ.

## 6. Configuring Gradle to Separate Daemon JVM and Compiler JDK

Gradle has the concept of Java Toolchains. This is a key mechanism for selecting a JDK for Java tasks without forcing the Gradle daemon to run on the same JDK.

### 6.1. Selecting the JDK Running the Gradle Daemon

The Gradle Wrapper selects the project's Gradle version; it does not automatically choose the application's JDK version. The JVM running Gradle is usually determined from the launch environment, including `JAVA_HOME`. You can configure `org.gradle.java.home` in `gradle.properties` to select the Java home for the Gradle build process/daemon.

Local configuration example:

```properties
org.gradle.java.home=/path/to/jdk-21
```

This path depends on the machine and operating system. If placed in the repository's `gradle.properties`, an absolute path can break teammates' or CI builds. Usually, per-machine settings should be placed in the user properties file or set up in the CI environment accordingly. Newer Gradle versions also support daemon JVM criteria so teams can describe daemon JVM requirements in a more portable way; check feature compatibility with the wrapper version in use.

After changing the daemon's JVM, check again:

```bash
./gradlew --version
```

If an old daemon is still running, Gradle may start a different compatible daemon. When diagnosing, read the JVM info in the output and do not assume all Java processes on the machine use the same JDK.

### 6.2. Selecting the Compiler JDK with Java Toolchains

In `build.gradle.kts`, the Java plugin can declare a toolchain as follows:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This configuration tells Gradle to use JDK 17 for toolchain-integrated Java tasks, such as Java compilation and test or Javadoc launchers. The Gradle daemon can still run on JDK 21 if the Gradle version supports JDK 21.

Gradle needs to find JDK 17 on the machine or have configuration allowing toolchain download/provisioning. You can inspect detected JDKs with the task:

```bash
./gradlew javaToolchains
```

If the desired JDK is not found, check installation paths, toolchain detection settings, and network access if the project relies on auto-provisioning JDKs.

### 6.3. Setting the Target Java Release in Gradle

You can configure the compiler to use APIs and generate bytecode only for Java 17:

```kotlin
tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
```

Here, `java.toolchain` selects the JDK providing the compiler; `options.release` sets the target release. In this example, both are 17 for simplicity. Another valid case is using a JDK 21 compiler while setting `options.release = 17`, provided the toolchain and Gradle version support that combination.

Do not rely solely on `sourceCompatibility` and `targetCompatibility` to select a compiler. These two properties describe the source and bytecode compatibility levels of the compile task, but do not themselves select the JDK running Gradle or the JDK providing the compiler. To restrict Java APIs by release, prefer `options.release` when the compiler supports it.

### 6.4. Running the Application with Gradle vs. Running in Production

When using the `application` plugin, the `run` task can use the Java launcher from the configured toolchain. That is useful when testing the application on a development machine. However, the production environment is still determined by deployment configuration: the server, service, container image, or cloud platform may use a different Java runtime.

Therefore, check both the Gradle configuration and the target environment. Toolchain configuration standardizes compile/test in the build; it does not install or change Java on production servers.

## 7. How Do `sourceCompatibility`, `targetCompatibility`, and `--release` Differ?

This is a common source of confusion when configuring Java.

| Setting | Role | Selects Build JDK? | Restricts Java APIs by Release? |
|---|---|---:|---:|
| `JAVA_HOME` / `org.gradle.java.home` | Selects the Java environment running the build tool or daemon per the corresponding mechanism | Yes | No |
| Maven/Gradle toolchain | Selects the JDK/compiler or launcher for toolchain-aware tasks | Does not select the build tool JVM | Does not replace release target |
| `sourceCompatibility` | Specifies the source syntax/language level accepted by the compiler | No | Incomplete |
| `targetCompatibility` | Specifies the target bytecode level | No | Incomplete |
| `--release N` / `options.release` / `maven.compiler.release` | Specifies the Java release including corresponding language, bytecode, and standard APIs | No | Yes |
| Production Java runtime | JVM executing the packaged application | No | Environment that must be compatible with artifact and dependencies |

For example, if a JDK 21 compiler is invoked with `-source 17 -target 17`, source and bytecode are set to level 17, but the compiler may still allow referencing an API introduced only in Java 21 because that API is present in the compiling JDK. When running on Java 17, the application may throw `NoSuchMethodError` or `NoClassDefFoundError`. `--release 17` solves this standard-API restriction by compiling against Java 17's APIs.

`--release` does not verify all third-party libraries for you. Dependencies must still be chosen in versions that support the target runtime.

## 8. Practical Example: Build on JDK 21, Release for Java 17

Suppose a team has the following requirements:

- Use a current Gradle version that requires JDK 21 to run.
- Use a JDK 17 compiler to align with the team's development environment.
- Release the application to run on Java 17 servers.
- Run tests on Java 17 before release.

Configuration matrix:

| Component | Version in Example | Reason |
|---|---:|---|
| Gradle daemon JVM | JDK 21 | Meets execution requirements of Gradle and plugins |
| Compiler toolchain | JDK 17 | Uses JDK 17 compiler to compile |
| Java release | 17 | Restricts bytecode and standard APIs to Java 17 |
| Test runtime | Java 17 | Verifies behavior on the target runtime |
| Production runtime | Java 17 | Environment running the application |

In this case, `JAVA_HOME` or daemon JVM criteria can be set so Gradle runs with JDK 21, while declaring Java toolchain 17 and release 17 in the build script. The CI pipeline needs both JDK 21 and JDK 17, or a project-approved mechanism to provision toolchain JDK 17.

If the team decides to use the JDK 21 compiler while still releasing for Java 17, they can change the compiler toolchain to 21 and keep `options.release = 17`. That configuration is also valid, provided the corresponding Gradle, compiler, and dependency versions are verified.

Another example is a project supporting Java 11 while a newer build tool requires Java 17. In that case, the build JDK can be 17, the compiler JDK can be 17, the target release 11, and the production runtime Java 11. The conditions are that the compiler supports release 11, all dependencies support Java 11, and the build plugins work properly on JDK 17.

## 9. Checking Whether an Artifact Is Compatible with the Target Runtime

After building, verify that the artifact was actually produced according to the intended release.

### 9.1. Checking Bytecode Version

The `javap -verbose` command can display class file information:

```bash
javap -verbose -classpath target/classes com.example.App
```

With Gradle, the default compiled classes output path is usually:

```bash
javap -verbose -classpath build/classes/java/main com.example.App
```

In the output, look for `major version`. Common values:

| Java Release | Class File Major Version |
|---:|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |

For example, major version 61 corresponds to Java 17 bytecode. Checking one class confirms that class, but an application can contain many classes coming from different dependencies. To assess the entire artifact, inspect dependencies and check packaged classes.

### 9.2. Running on the Exact Target Runtime

If you have a Java 17 JDK/runtime, run the artifact in an environment using Java 17:

```bash
java -version
java -jar app.jar
```

`java -version` must be run in the exact shell, container, or server that will execute the application. If running via Docker, check the base image and startup command in the Dockerfile. If running via a service manager, check the Java path the service actually invokes; it may differ from the Java in a user's terminal.

### 9.3. Checking Dependencies

An application may contain dependency class files newer than the application's own class files. When needing to support Java 17, check:

- the minimum Java version officially supported by each library;
- the class files of critical dependencies;
- Java APIs used by those libraries;
- transitive dependencies actually resolved;
- whether plugins or agents running alongside the application have separate JDK requirements.

If the application fails to start with a class file version error, locate the offending class in the stack trace and identify the JAR containing that class. Do not simply lower your application source code's release and assume the problem is solved.

## 10. Common Errors and How to Identify the Root Cause

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Maven/Gradle fails to start on the machine | Build tool does not support the JDK being used, or `JAVA_HOME`/`PATH` points wrongly | Check `mvn -version` or `gradlew --version`; compare against the build tool version's Java requirements |
| Build works in terminal but fails in IDE | IDE uses a different JDK to run Maven/Gradle than the terminal | Check Gradle JVM/Maven runner JDK in the IDE and compare logs |
| `javac` is newer than production Java runtime | Compiler produces bytecode or uses APIs incompatible with runtime | Choose appropriate toolchain and `--release`; check dependencies; run tests on target runtime |
| `sourceCompatibility` set, yet missing API error occurs | Source/target does not fully restrict APIs of a newer compiler JDK | Use `--release` or corresponding release configuration |
| Maven reports toolchain not found | `toolchains.xml` missing, wrong path, or does not match version/vendor requirement | Check toolchains file in the right user home, JDK path, and toolchain selection logs |
| Gradle cannot find JDK toolchain | JDK not installed, not detected, or no allowed provisioning config | Run `javaToolchains`, configure installation paths or allowed provisioning |
| Application throws `UnsupportedClassVersionError` | JVM running the application is older than the bytecode of a loaded class | Identify offending class/JAR, check major version, and upgrade runtime or rebuild/replace compatible dependency |
| Application throws `NoSuchMethodError` or `NoClassDefFoundError` | Runtime lacks API or dependency version mismatch | Check Java APIs and actual dependencies, not just application class files |
| Tests pass on dev machine but fail in production | Test JVM differs from production runtime, or production lacks config/libraries | Run tests on target Java and inspect deployment environment |

### 10.1. What Does `UnsupportedClassVersionError` Mean?

This error usually appears when the JVM attempts to load a class compiled for a newer Java version than the running JVM supports. For example, a class compiled for Java 21 cannot normally be loaded by a Java 17 JVM.

Troubleshooting steps:

1. Identify the class appearing in the error message or stack trace.
2. Find the JAR or module containing that class.
3. Check the class's major version using `javap -verbose` or a bytecode analysis tool.
4. Identify which dependency brings that class into the application.
5. Choose one of two paths: upgrade the runtime if the product allows, or use a dependency/build version compatible with the target runtime.

### 10.2. Why Might Changing `JAVA_HOME` Not Fix a Compiler Error?

Changing `JAVA_HOME` mainly changes the JDK running the build process. If Maven Toolchains or Gradle Java Toolchains is selecting a separate compiler JDK, the compiler may still use the old JDK or fail to find the requested JDK. After changing `JAVA_HOME`, check both the build JVM and the compiler toolchain.

### 10.3. Why Doesn't Changing the Compiler JDK Make Gradle Run?

The compiler toolchain is only used after Gradle has launched and configured the build. If the JVM running Gradle is incompatible with the Gradle version, the build will stop before compilation tasks execute. You must select a build JDK supported by that Gradle version first, and then choose the compiler toolchain.

## 11. Configuring the Build Environment in CI

CI needs to reproduce the Java roles the project requires. A pipeline can set up the build JDK first, then provide the compiler toolchain and run tests on the target runtime.

A conceptual sequence:

```mermaid
flowchart TD
    A[Checkout source] --> B[Install or select build JDK]
    B --> C[Start Maven or Gradle Wrapper]
    C --> D[Provision compiler toolchain]
    D --> E[Compile with configured Java release]
    E --> F[Run tests on target runtime]
    F --> G[Package artifact]
    G --> H[Verify artifact and dependency compatibility]
    H --> I[Publish or deploy]
```

When designing a pipeline, ensure:

- the build tool version is locked via Maven Wrapper or Gradle Wrapper;
- the build JDK meets the requirements of the build tool and plugins;
- the compiler toolchain is installed or provisioned reliably;
- the target release is explicitly declared in the build configuration;
- tests are run on at least the primary product runtime;
- deployment images or machines use the exact Java runtime version;
- logs record JDK and build tool info for traceability on failure.

Do not put a developer machine's local JDK paths into shared configuration. Instead, use CI environment variables, runner toolchain setup configs, or an organization-managed JDK provisioning mechanism. If caching is used, include JDK and toolchain versions in the cache key when they affect outputs.

## 12. Checklist to Identify the Right JDK at Each Stage

When a project has Java version issues, answer these questions in order:

1. Which JDK is Maven or Gradle running on? Check with `mvn -version` or `gradlew --version`.
2. Do the Maven/Gradle version and plugins support that build JDK?
3. Is the compiler JDK taken from the build JVM or from a Maven/Gradle toolchain?
4. What is the actual compiler version? Inspect configuration and compile task logs.
5. What is the target Java release? Check `maven.compiler.release`, `options.release`, or equivalent config.
6. Which JVM runs tests? Are tests executed on the target runtime?
7. Do direct and transitive dependencies support the target runtime?
8. Which Java version does the production server or container actually run?
9. Do the produced artifacts have class files and APIs compatible with that runtime?

These questions help pinpoint the exact configuration layer that needs to change. If the error is that Gradle cannot start, address the build JVM. If the error involves bytecode or APIs, inspect the compiler toolchain and release. If the application fails to start on the server, inspect the production runtime along with dependencies.

## 13. Practice Exercises

### Exercise 1 — Observe the Current Environment

On your development machine, record the output of:

```bash
java -version
javac -version
./mvnw -version
./gradlew --version
```

If the project uses only one of the two build tools, run the corresponding command. Note which JDK appears in each result and determine where `JAVA_HOME` points.

### Exercise 2 — Separate Gradle Daemon JVM and Compiler Toolchain

With a Gradle project that can run on JDK 21, configure the daemon to run with JDK 21 and the Java toolchain to use JDK 17. Set the target release to 17. Run compile and the `javaToolchains` task, then record the detected JDKs and the selected compiler.

The goal is to observe that Gradle can run on one JVM and invoke the compiler from a different JDK. If the machine lacks JDK 17, configure toolchain provisioning per project policy or install a matching JDK before running the exercise.

### Exercise 3 — Separate Maven JVM and Compiler Toolchain

Run Maven using JDK 21. Configure Maven Toolchains to select JDK 17 for the compiler, while setting `maven.compiler.release` to 17. Confirm that Maven shows Java 21 in its runtime info and compiler logs show the JDK 17 toolchain being selected.

### Exercise 4 — Verify the Target Runtime

Build an artifact with release 17, then run it using Java 17. If possible, try running it on Java 11 to observe the difference. Check the class file major version and read the error if the runtime is incompatible. Do not use a successful run on a newer JDK as sole proof of compatibility with an older JDK.

### Exercise 5 — Document Your Project's Java Matrix

Write a table for a real project listing build JDK, compiler JDK, target release, test runtime, and production runtime. For each value, note the configuration file or CI step responsible for selecting that version. If two roles share the same JDK, note whether that is an intentional choice or merely the current default.

## 14. Self-Check Questions

1. Must the JDK running Maven/Gradle be the same as the compiler JDK? Why?
2. Which role does `JAVA_HOME` typically affect?
3. What problem do Maven Toolchains and Gradle Java Toolchains solve?
4. Does a toolchain automatically determine the target Java release?
5. How do `sourceCompatibility` and `targetCompatibility` differ from `--release`?
6. Why can a JDK 21 compiler generate Java 17-compatible bytecode?
7. Why does `--release 17` not guarantee all dependencies run on Java 17?
8. How do you check the JVM running the Gradle daemon?
9. Why is it necessary to test the application on the target runtime?
10. When encountering `UnsupportedClassVersionError`, what should you identify before changing `JAVA_HOME`?

When you can answer the questions above, you can read build environment configurations and identify which role each Java version serves. This is an essential skill for working with multiple JDKs on a development machine, keeping CI builds stable, and releasing applications compatible with the actual runtime environment.
