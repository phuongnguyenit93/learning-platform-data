# Distinguishing the Build JDK from the Compile and Runtime JDKs in Java 27

A Java project may **build successfully** on a developer's machine yet fail when running in a production container. Often the cause is not Maven or Gradle "building wrong," but that the project uses **multiple different Java runtimes/JDKs** across different stages without explicitly recording the compatibility contract.

For example: running Gradle on **JDK 21**, using **JDK 27** to compile the program, and deploying the program on **Java 21**. That setup **can be valid**, provided the compiler is instructed to emit Java 21-compatible code via `--release 21`, libraries are also compatible, and the target runtime provides the required features. Conversely, if the compiler produces Java 27 bytecode, a Java 21 JVM cannot load those classes, even though Gradle itself ran completely fine on 21.

In Java 27, clearly distinguish:

1. **JDK/JVM running the build tool**: Java used to run the **Gradle daemon** or **Maven** along with plugins/build logic.
2. **JDK used for compilation**: the JDK providing `javac`, `javadoc`, and tools for build tasks, usually selected via **Java toolchains**.
3. **JVM running tests**: the runtime Gradle `Test` or Maven Surefire/Failsafe actually launches to execute tests.
4. **JVM running the application**: the runtime in local commands, IDE, servers, or production containers.
5. **Target Java release**: the syntax, bytecode, and Java/JDK API level the compiled product **is allowed to use**, controlled by `javac --release`. This is **a compatibility contract**, not a path to a JDK.

This lesson belongs to the **Builds and Dependency Management** chapter for module **JAVA_VERSION_JAVA27**. Only knowledge and APIs still applicable in Java 27 are used; examples do not require `--enable-preview`. Gradle/Maven configurations were verified against official documentation in November 2026.

## 1. A Single Program Can Involve Multiple JDKs Simultaneously

Imagine the following pipeline:

```text
Developer machine or CI
┌────────────────────────────────────────────────────────────────┐
│ JAVA_HOME / PATH / IDE                                         │
│       │                                                        │
│       ▼                                                        │
│ Build tool JVM: JDK 21 (Gradle daemon / Maven process)         │
│       │                                                        │
│       ├── runs build script, plugins, dependency resolution    │
│       │                                                        │
│       └── requests Java toolchain JDK 27                       │
│                    │                                           │
│                    ├── javac 27 + --release 21                 │
│                    │           │                               │
│                    │           └─ .class targeting Java 21     │
│                    │                                           │
│                    └── test JVM: JDK 21 or 27 (per config)     │
└────────────────────────────────────────────────────────────────┘
                             │ artifact
                             ▼
Production: Java 21 runtime ──> executes Java 21 class files
```

This is a valid example **if** the build tool version supports it, compiler JDK 27 is present, the application uses only Java 21-compatible APIs/features, dependencies also run on Java 21, and actual execution is tested.

**Core message:** the three questions "what does `java -version` print?", "which `javac` compiled it?", and "which JVM does the server use?" can yield **three different answers**. Each role must be verified before concluding the environment is Java 27.

### 1.1. Terminology Table

| Component | Who Uses It? | Determined By? | Primary Impact |
| --- | --- | --- | --- |
| **Build JVM** | Gradle daemon or Maven process | JAVA_HOME/PATH, Gradle daemon criteria, `org.gradle.java.home`, IDE/CI config | Runs build scripts, Maven/Gradle plugins, build engine |
| **Compiler JDK** | `JavaCompile` task, Maven Compiler Plugin | Selected Java toolchain/JDK, `javac` path | Supported syntax, compilation ability, annotation processors |
| **Target release** | `javac` | `--release N`, `options.release`, `maven.compiler.release` | Restricts syntax, Java/JDK APIs, and class-file version |
| **Test JVM** | Gradle `Test`, Maven Surefire/Failsafe | `javaLauncher`/toolchain or test/JVM plugin config | Runtime results during testing |
| **Application JVM** | `java` command, IDE run config, service/container | Runtime image or Java installation of execution environment | Class loading, libraries, GC/JIT, OS/native integration |
| **Dependency JAR** | Compiler and runtime class loader | Dependency graph and library bytecode/APIs | Can break compatibility even if main source uses `--release` |

A **JDK** is the development kit containing compiler and runtime; a **JVM** is the virtual machine executing bytecode. In production, an application can use a tailored **packaged runtime image** without shipping the entire development toolkit.

## 2. Version Selection Example: Build JDK 21, Compiler 27, Runtime 21

Suppose a team needs to **write Java 21 code**, wants CI to use **JDK 27** for the newer compiler, and keeps **Java 21** as the deployment baseline.

Target:

```text
Build tool Java:    21
Compiler JDK:       27
javac --release:    21
Tests on JVM:       21
Production JVM:     21
```

Such a setup prevents accidentally using `java.lang`/`java.util` APIs introduced only in Java 25/26/27 in main sources. However, it **does not** automatically validate all third-party libraries or runtime-dependent features. Real tests and smoke tests must run on **JVM 21**.

Conversely, if the application truly needs APIs officially released in Java 27:

```text
Build tool Java:    21 or 27 (if supported by build tool)
Compiler JDK:       27
javac --release:    27
Tests on JVM:       27
Production JVM:     27 or a compatible newer runtime
```

A product compiled for **27** cannot be expected to run on JVM 21. Do not confuse "the build machine has JDK 27" with "the artifact runs on 27" or "the artifact requires 27"—those must be checked separately.

## 3. javac --release: Syntax, Java API, and Bytecode Contract

Since JDK 9, `javac --release N` allows compiling for a supported Java SE version:

```text
javac --release 21 -d out src/com/example/app/Main.java
```

When using **JDK 27's `javac`** with `--release 21`, the compiler:

1. Permits language syntax corresponding to Java **21**.
2. Blocks references to **Java/JDK APIs** absent from release 21 according to API data supplied by the compiler.
3. Generates class files compatible with a Java 21 JVM.
4. **Does not** automatically change the build tool's JVM, test JVM, or production JVM.

### 3.1. Example Class That Can Run on Java 21

Save as `src/com/example/app/Main.java`:

```java
package com.example.app;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Runtime = "
            + Runtime.version().feature());
    }
}
```

Compile with JDK 27:

```text
javac --release 21 -d out src/com/example/app/Main.java
```

Run with a Java 21 runtime:

```text
/path/to/jdk-21/bin/java -cp out com.example.app.Main
```

Output when using a Java 21 JVM:

```text
Runtime = 21
```

Running on JVM 27 prints `Runtime = 27`, **even though the class file still targets Java 21**. That is because `Runtime.version().feature()` reads the **currently executing runtime**, not the source/target release used at compile time.

The path `/path/to/jdk-21` is an example; replace it with the actual installation path on your machine, and on Windows use `java.exe` with the appropriate path.

### 3.2. How Does It Differ from --source and --target?

Easily misunderstood options:

| Option | Controls | Does Not Guarantee |
| --- | --- | --- |
| `--source 21` | Java 21 language syntax | Does not automatically restrict Java APIs or the runtime JVM |
| `--target 21` | Class-file format targeting Java 21 | Does not automatically prevent using newer APIs from the compiling JDK |
| `--release 21` | Syntax, target class format, and Java/JDK APIs matching Java 21 | Does not pin versions of third-party libraries or external runtimes |
| Selecting compiler JDK 27 | Version of `javac` running the task | Does not indicate whether the artifact targets 21 or 27 |

**Recommendation:** use `--release` to cross-compile for older Java rather than relying solely on `--source` and `--target`. In a single `javac` invocation, **do not combine `--release` with `--source`/`--target`**; they are not allowed together.

A new JDK does not support **every** release ever published. The set of releases supported by `javac --release` is a **limited set of prior releases**; check the help output of the specific JDK in use.

### 3.3. Java 27 Has Class-File Major Version 71

Per JVMS Java SE 27:

| Java Release | Class-File Major |
| --- | ---: |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |
| Java 26 | 70 |
| **Java 27** | **71** |

A class file with **major 71** cannot run on a Java 21 JVM (which only understands class files up to major 65). You may see an error like:

```text
java.lang.UnsupportedClassVersionError:
... has been compiled by a more recent version of the Java Runtime
(class file version 71.0), this runtime only recognizes
class file versions up to 65.0
```

This is an **illustrative message**; class names and formatting may vary.

You can inspect the class header with:

```text
javap -verbose -classpath out com.example.app.Main
```

Look for `major version: 65` if the program was compiled with `--release 21`. With `--release 27`, the corresponding major version is **71**.

### 3.4. --release Does Not Control the Entire Ecosystem

Even when main source uses `--release 21`:

- A dependency may contain class files of **major 71**; a 21 runtime can fail when loading that class.
- A library may use APIs missing on runtime 21 via reflection, JNI, or service providers.
- Annotation processors, compiler plugins, and code generation tools must be compatible with the **compiler JDK** they execute on.
- Runtime features such as GC options, crypto providers, charsets, TLS, and native libraries can differ.
- An application that compiles cleanly can still depend on libraries/protocols supplied by CI or developer machines that are absent in production.

**Do not treat `--release` as a certification of end-to-end compatibility.** It is a strong guardrail for source code compiled with the Java compiler, while real runtime testing remains mandatory.

## 4. Gradle: The JVM Running Gradle Differs from the Project's Java Toolchain

In current Gradle versions, there are at least two JVM layers:

```text
gradlew / gradle client JVM
          │
          ▼
Gradle daemon JVM (runs Gradle engine + build logic)
          │
          ├── compileJava -> JavaCompiler from toolchain
          ├── test        -> JavaLauncher of Test task
          ├── run         -> JavaLauncher of JavaExec task
          └── javadoc     -> JavadocTool from toolchain
```

The **Gradle client** is the process started from the wrapper/shell/IDE. The **Gradle daemon** is the process executing the build, which can use a different JVM from the client. When referring to "the JDK running Gradle," specify the **Gradle daemon JVM** because most build logic/plugins execute in the daemon.

### 4.1. Gradle Version Compatible with Java 27

According to the Gradle Compatibility Matrix (as of November 2026):

- **Gradle 9.8.0 and later** are confirmed to support **Java 27** for running the Gradle daemon and using Java 27 toolchains.
- Gradle **9.x** requires a **Java 17 or later JVM** to run the daemon; this does not force the compiler or application runtime to also be 17.
- If a project uses an older Gradle wrapper, **do not** assume it runs on JDK 27. Check the Compatibility Matrix of the **actual Gradle version in use**, not just the JDK version.
- Some Gradle plugins or static/bytecode analyzers may not yet support Java 27 class files even though Gradle core does.

**Do not let every developer run a different global Gradle.** Commit the Gradle Wrapper (`gradlew`, `gradlew.bat`, and wrapper configuration) so CI/IDE use the same build tool version.

### 4.2. Gradle Kotlin DSL Pattern: Compiler JDK 27, Target Java 21

Example `build.gradle.kts` for a simple Java application:

```kotlin
plugins {
    application
}

group = "com.example"
version = "1.0.0"

java {
    toolchain {
        // Select JDK 27 for Java toolchain-aware tasks.
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    // Output code must be compatible with Java 21 syntax and Java APIs.
    options.release = 21
}

application {
    mainClass = "com.example.app.Main"
}
```

Explanation:

- `java.toolchain.languageVersion = 27` requests JDK 27 for compilation and by default for toolchain-aware Java plugin tasks such as `Test` and `Javadoc`.
- `options.release = 21` passes the release level to the compiler; sources must adhere to Java 21 APIs/syntax.
- Nothing here forces the Gradle daemon to run on JDK 27.
- The `application` plugin defines the `run` task; `mainClass` points to the entry point with `public static void main(String[] args)`.
- With the configuration above, `run`/`test` provided by Gradle **may use Java 27** via the default toolchain, so it is not yet proof that the app runs on Java 21.

To choose **Java 27 for both artifact and runtime**, simply change to `options.release = 27` if the entire stack and deployment target support 27. In that case, test/prod must also use a 27-compatible JVM.

### 4.3. Forcing the test Task to Run on JVM 21

If the product is required to run on Java 21, test on Java 21 to catch runtime or dependency errors:

```kotlin
tasks.named<Test>("test") {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

With the snippet above, three layers are independent:

```text
Gradle daemon: 21 or 27  (determined by environment/daemon criteria)
compileJava:   javac 27    (toolchain = 27)
--release:     21          (Java 21 class files)
test JVM:      java 21     (dedicated javaLauncher for test task)
```

If a project has **test sources** using Java 27-specific APIs, yet must run tests on Java 21, test sources or test dependencies may also be incompatible. In that case, separate tests by target, adjust `options.release`/test toolchain accordingly, or use a **test matrix** rather than blindly assigning one configuration to every task.

### 4.4. Forcing the run Task to Use JVM 21

If you want `application`'s `run` task to run on Java 21:

```kotlin
tasks.named<JavaExec>("run") {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Use with `--release 21` to run a smoke test on the lowest runtime the project supports. This is the **runtime of the Gradle `run` task**; it **does not** replace Java inside a Docker image or on a production server.

**Similarly**, you can create other `Test` and `JavaExec` tasks using Java 27 if you want to test both runtimes in a matrix.

### 4.5. When Is Toolchain 27 Alone Enough?

If the product genuinely targets Java 27 and both CI and production are confirmed on Java 27:

```kotlin
plugins { java }

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 27
}
```

This is a consistent configuration for Java 27 and uses only officially released APIs. However, **toolchain 27 does not automatically make an older Gradle wrapper support JVM 27**; a sufficiently new Gradle version and compatible plugins are needed.

## 5. Gradle Daemon JVM: JAVA_HOME, org.gradle.java.home, Daemon JVM Criteria

In the Gradle ecosystem, JVM selection sources have different scopes:

| Mechanism | Controls | Does Not Automatically Control |
| --- | --- | --- |
| `JAVA_HOME`/`PATH` | JVM that scripts/IDEs may use to launch the Gradle client; often affects the daemon when no higher-precedence config exists | Does not enforce the project's Java compiler toolchain |
| `org.gradle.java.home` | JVM Gradle uses for the daemon when appropriately configured | Does not replace `java.toolchain` |
| **Daemon JVM criteria** | Version/vendor criteria dedicated to the Gradle daemon JVM | Does not determine the code's target release |
| `java.toolchain` | JDK used by Gradle's Java tasks per toolchain capabilities | Does not change the production JVM |
| `tasks.test.javaLauncher` | JVM running a specific test task | Does not control the Maven/Gradle daemon |
| `tasks.run.javaLauncher` | JVM running a `JavaExec` task | Does not change Docker base images |

Gradle supports **Daemon JVM criteria**, managed via the `updateDaemonJvm` task and stored in project configuration, to prevent the daemon from depending accidentally on each machine.

Illustrative command to set **daemon JVM 21** (run in a Gradle environment supporting the feature):

```text
./gradlew updateDaemonJvm --jvm-version=21
```

When Daemon JVM criteria configuration is present, it can **take precedence over** `JAVA_HOME` and `org.gradle.java.home` when selecting the daemon JVM. Check how your Gradle wrapper and IDE actually handle this criteria.

**Do not confuse** the task above with `java { toolchain { languageVersion = 21 } }`: daemon criteria only selects the environment running **Gradle**, while the toolchain selects the JDK serving **Java tasks**.

### 5.1. Gradle Toolchain Detection and Auto-Provisioning

Gradle can locate JDKs via local installations, environment settings, and known paths. When **toolchain download repositories/resolvers** are configured, Gradle can automatically download a JDK matching the toolchain requirement:

```text
./gradlew -q javaToolchains
```

The command displays toolchains Gradle has detected. **Do not** assume "declaring toolchain 27 will auto-download JDK 27": auto-provisioning depends on resolver/repository configuration, network access, policies, and the CI environment.

If a toolchain is missing, the build typically fails reporting no matching Java installation was found. This is better than accidentally using a different JDK and producing the wrong artifact.

### 5.2. IDEs Can Use a Different JVM Than the Terminal

IDEs typically have at least two (or three) settings:

- **Project SDK/Java language level** for code and editor.
- **Gradle JVM** used by the IDE for the Gradle client/daemon.
- **Run/test configuration JRE** for applications/tests launched directly by the IDE.

If `./gradlew test` succeeds in the terminal yet "Run tests" fails in the IDE, verify whether the IDE runs tests **through Gradle** or via the IDE's own runner. If the IDE bypasses Gradle's test task launcher and uses a different default runtime, results will differ despite identical sources.

## 6. Maven: The JDK Running Maven Does Not Have to Be the Compiler JDK

With Maven, start from:

```text
mvn -version
```

The `Java version`/`Java home` lines in the output report the JDK running the **Maven process**. However, when a project configures **Maven Toolchains**, the Maven Compiler Plugin can use a **different JDK** to compile.

```text
Maven process JVM: JDK 21
   │
   ├── Maven core/plugin logic runs in the Maven process
   ├── Maven Toolchains selects JDK 27
   │       ├── Compiler Plugin -> javac 27 --release 21
   │       ├── Javadoc Plugin -> JDK toolchain (if supported)
   │       └── Surefire -> test JVM per toolchain or override
   └── packages Java 21 artifact
            │
            └── production java 21
```

Unlike Gradle, Maven **does not have a Gradle daemon equivalent** in the standard Maven CLI model. When saying "the JDK running Maven," it refers to the JVM of the **Maven command** started by the user/CI, not the toolchain JDK.

### 6.1. Maven 3: Compiler JDK 27, --release 21

Example small `pom.xml` usable as a starting point:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>jdk-toolchain-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <!-- Java API/language/bytecode target -->
        <maven.compiler.release>21</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <!-- Maven process can still run on JDK 21. -->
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
                <configuration>
                    <!-- Select exact major 27 from discovered JDKs. -->
                    <version>[27,28)</version>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The template above illustrates **Maven 3**, using Maven Toolchains Plugin **3.3.0** with the `select-jdk-toolchain` goal to locate a JDK 27, Compiler Plugin **3.16.0**, and Surefire **3.6.1** — plugin versions released at the time of reference. A real project also needs dependency, test framework, and project-specific build policies configured.

Notes:

- `<maven.compiler.release>21</maven.compiler.release>` determines the **Java target**; it does not require `mvn` to run on JDK 21.
- `<version>[27,28)</version>` selects JDK **27.x** in the version range per Maven toolchain selection.
- `select-jdk-toolchain` uses JDK discovery; in manually managed environments you can use `~/.m2/toolchains.xml` and the `toolchain` goal per Maven guidance.
- Only plugins **that support toolchains** can use the selected JDK. Other Maven plugins may still run inside the Maven process and are subject to that plugin's own Java runtime requirements.
- Surefire by default can use the toolchain selected by Maven to launch the forked test JVM; if tests need to run on **JDK 21**, you must explicitly specify the runtime for Surefire.
- If CI lacks a compatible JDK 27, Maven should report an unmet requirement rather than silently using an arbitrary compiler.

### 6.2. Running Maven Tests on JVM 21

Add configuration to `maven-surefire-plugin`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.6.1</version>
    <configuration>
        <jdkToolchain>
            <version>[21,22)</version>
        </jdkToolchain>
    </configuration>
</plugin>
```

This is a **replacement snippet** for the Surefire plugin in the example above, not a second plugin with the same artifact ID. Build/CI must have JDK 21 discoverable by Surefire via Maven Toolchains.

If the target is a Java 27 product, leave tests on JDK 27 via the shared toolchain or specify JDK 27. You cannot make JVM 21 run test classes compiled to bytecode 27.

**Note:** Surefire selects the JVM used to execute tests; test source code still needs to be **compiled** beforehand by `maven-compiler-plugin`, and JUnit/JVM libraries must be compatible with the test JVM.

### 6.3. Maven Compiler Plugin Can Select Its Own JDK

When a shared toolchain across the whole lifecycle is not needed, the Compiler Plugin can select a JDK for itself:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.16.0</version>
    <configuration>
        <release>21</release>
        <jdkToolchain>
            <version>27</version>
        </jdkToolchain>
    </configuration>
</plugin>
```

This snippet assumes Maven has **appropriate toolchain metadata** (such as `toolchains.xml` declaring the matching `version`) and is configured per plugin documentation. If a global toolchain is present, configuring `jdkToolchain` on the compiler plugin can **override the shared toolchain just for the compiler**. That is useful for multi-module/test projects, though error-prone if goals per phase are not documented clearly.

Do not use hardcoded `<executable>/absolute/path/to/javac</executable>` as the default choice for team projects; it makes builds non-portable across Windows/Linux/CI.

### 6.4. Maven Wrapper Differs from Maven Toolchains

`mvnw`/`mvnw.cmd` typically ensures the project uses **a pinned Maven version**; it **does not** guarantee the right JDKs are installed.

Distinguish:

- **Maven Wrapper**: pins the build-tool distribution/version.
- **Maven Toolchains**: selects the JDK providing tools for plugins.
- **`maven.compiler.release`**: pins the compatibility level of Java classes/APIs.
- **Surefire/Failsafe runtime**: pins the JVM running tests.
- **Production image**: determines the JVM running the artifact on deployment.

## 7. Distinguishing Compile, Test, and Production with a Small Example

Example `Main.java`:

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println("Running on Java "
                + Runtime.version().feature());
    }
}
```

This source can be used for either Gradle or Maven:

```text
Gradle layout: src/main/java/com/example/app/Main.java
Maven layout:  src/main/java/com/example/app/Main.java
```

To test which JVM runs the program, invoke the `java` command of the target runtime, e.g.:

```text
/path/to/jdk-21/bin/java -cp build/classes/java/main com.example.app.Main
```

The command above illustrates the **Gradle Java plugin layout** after compilation; with Maven layout it is typically:

```text
/path/to/jdk-21/bin/java -cp target/classes com.example.app.Main
```

If targeting Java 21 and running on 21, the program prints `Running on Java 21`. If Java 27 is selected, it prints `Running on Java 27`. Running the program in an IDE can use a different JVM if the run configuration points to a different installation.

### 7.1. Expected Results Table

| Build JVM | Compiler JDK | `--release` | Test/Prod JVM | Expectation |
| --- | --- | --- | --- | --- |
| 21 | 27 | 21 | 21 | **Valid** if all dependencies and runtime behaviors are compatible |
| 21 | 27 | 27 | 27 | **Valid** if build tool, plugins, and runtime support it |
| 27 | 27 | 21 | 21 | **Valid**; build JVM does not determine class version |
| 27 | 27 | 27 | 21 | **No**: Java 21 does not understand class-file major 71 |
| 21 | 21 | 27 | 27 | **No**: javac 21 does not know Java release 27 |
| 17 | 27 | 21 | 21 | **Potentially valid** with supporting build tool/plugins and toolchain |
| 27 | 27 | 27 | 27 | **Valid** if plugins/CI support Java 27; not implicitly supported by all Gradle versions |

"**Valid**" in this table considers only primary compatibility of **Java versions**. It does not replace testing third-party APIs, the module system, native libraries, OS permissions, dependency versions, or application configuration.

### 7.2. Why Not Use a Runtime Smaller Than the Class Target?

The JVM validates the **class-file format** when loading classes. A class compiled for a newer release can contain instructions/metadata an older JVM was not designed to understand; the older JVM rejects it with `UnsupportedClassVersionError`.

Changing `JAVA_HOME` on the build machine after the artifact is built **does not rewrite bytecode**. To run on a lower Java version, you must recompile with a compatible release and check dependencies. Some newer APIs have no drop-in equivalent on older Java versions.

## 8. Build Tools and Plugins Also Have Their Own Java Requirements

A Java 27 project may contain:

```text
Gradle/Maven core
   ├── Java compiler plugin/tool
   ├── test runner (JUnit/Surefire)
   ├── code coverage agent
   ├── static analyzer/linter
   ├── annotation processor
   ├── dependency resolution plugin
   ├── packaging/image plugin
   └── publish/deploy plugin
```

These components have **their own runtime and compatibility matrices**:

- Gradle plugins are loaded/run inside the Gradle daemon environment or worker processes spawned by the plugin; a plugin might demand a higher minimum Java version than the daemon JVM.
- Maven plugins typically run inside the Maven process, unless the plugin actively forks a tool/process.
- Annotation processors are typically executed by the compiler during the compile phase; the processor and compiler JDK must be compatible.
- Code coverage/bytecode weaving may fail to read class-file major 71 if the tool version is too old.
- Kotlin/Scala/Groovy or multi-language plugins have their own logic; a **Java toolchain** does not guarantee every non-Java compiler is automatically configured properly.
- A plugin can fail right during the **build script configuration phase** before Gradle even reaches `compileJava`.

**Accurate diagnosis:** find the failing phase and the process executing that phase. Do not change `options.release` when the error is a plugin failing to run on the daemon JVM, and do not upgrade the Gradle daemon JVM just to solve a class-file mismatch in production.

## 9. Library Dependencies: Java Release Does Not Lock the Entire Dependency Graph

Common scenario:

- The application sets `--release 21` to support Java 21 servers.
- A dependency was built for Java 27.
- The app builds/tests on Java 27, so the issue goes undetected.
- Upon deploying to Java 21, the class loader encounters a dependency class with major 71 and throws `UnsupportedClassVersionError`.

Therefore, beyond `--release` for main source:

1. Check the **minimum supported Java** of every runtime library.
2. Run tests (and smoke tests) on the **lowest JVM** the product claims to support.
3. Use dependency constraints/lockfiles/version catalogs/`dependencyManagement` to pin necessary versions.
4. For libraries published as **multi-release JARs**, verify bytecode and behavior on the actual runtime, not just a single class.
5. Check annotation processors, test frameworks, agents, and build plugins against the JVM **they** run on.
6. Check OS/architecture/JNI when moving from developer machines to containers/production.

### 9.1. Reproducible Builds Are Not Just JDK Major Version

For two environments to produce equivalent artifacts and behavior, you typically need to record:

```text
Build tool distribution/version
Build tool runner JDK (major + vendor + patch if needed)
Compiler JDK/toolchain (major + vendor + patch policy)
Target release (--release)
Runtime/test JVM (major + vendor + patch)
Plugin versions
Dependency versions / lockfiles / verified artifacts
OS/architecture (if native exists)
Relevant build environment variables/configuration
```

`Gradle Wrapper` and `Maven Wrapper` pin the **build tool**, while toolchains pin **JDK requirements**. Combining dependency locking/verification with CI testing improves reproducibility. Do not arbitrarily use dynamic dependency versions in builds that require precise incident investigation.

## 10. Which Commands Inspect the Real Environment?

### 10.1. Reading the Terminal's JVM

```text
java -version
javac -version
```

- `java -version` reports the `java` command currently chosen by the shell via `JAVA_HOME`/`PATH`.
- `javac -version` reports the **default compiler in the shell**.
- Neither **proves** that the Gradle/Maven toolchain or production app JVM uses that version.

On Linux/macOS, you can check:

```text
which java
which javac
echo "$JAVA_HOME"
```

On Windows PowerShell:

```powershell
Get-Command java
Get-Command javac
$env:JAVA_HOME
```

Verify the executable path and JDK installation rather than relying on a version string without a path.

### 10.2. Gradle: Wrapper, Daemon, and Toolchains

```text
./gradlew --version
./gradlew -q javaToolchains
./gradlew compileJava --info
./gradlew test --info
```

On Windows, use `gradlew.bat`/`.\gradlew.bat` depending on the shell. These commands are **guidance for learners**, not operations already executed on this module's project.

- `--version` displays the Gradle version and Launcher/Daemon JVM information when supported by Gradle.
- `javaToolchains` lists JDKs detected by Gradle.
- `--info` lets you observe compiler and Java launcher selection for tasks; log contents depend on Gradle/plugins.
- When using Daemon JVM criteria, review the requested version/vendor and matching daemon.

### 10.3. Maven: Process and Toolchain

```text
./mvnw -version
./mvnw -X compile
./mvnw -X test
```

With a globally installed Maven, replace `./mvnw` with `mvn`. To inspect JDKs discovered via the Toolchains Plugin, run the documented supported goal:

```text
./mvnw toolchains:display-discovered-jdk-toolchains
```

Maven debug logs can expose local paths/environment and configuration details; **do not** share them verbatim if secrets appear in the log.

### 10.4. Proving the Runtime Inside the Application Itself

```java
public final class RuntimeInfo {
    public static void main(String[] args) {
        System.out.println("Java feature = "
                + Runtime.version().feature());
        System.out.println("Java home = "
                + System.getProperty("java.home"));
        System.out.println("Java vendor = "
                + System.getProperty("java.vendor"));
    }
}
```

These values describe the **JVM of the process executing the class**, distinguishing test/production runtimes. Do not call `System.getProperty("java.home")` from Gradle build logic and mistake it for the Java home of a forked test task.

## 11. CI/CD: Pinning Runner, Compiler, Test, and Production Separately

A CI pipeline can have two JDKs installed:

```text
CI worker
 ├─ JDK 21: Gradle daemon / Maven process
 ├─ JDK 27: Java compiler toolchain
 ├─ JDK 21: integration/smoke tests
 └─ Artifact built with --release 21

Deployment
 └─ Java 21 runtime image: runs artifact
```

### 11.1. Runtime Test Matrix

If a library advertises support for Java 21 and 27:

| Job | Compiler | Target Release | Test JVM | Goal |
| --- | --- | --- | --- | --- |
| Main compatibility | JDK 27 | 21 | 21 | Ensure baseline |
| Forward compatibility | JDK 27 | 21 | 27 | Catch newer runtime discrepancies |
| Java 27-only feature branch | JDK 27 | 27 | 27 | Verify official Java 27 APIs/features |

Not every project must run every combination; it depends on actual targets. However, if a product **promises** to run on Java 21, having at least one test/smoke job on **Java 21** will catch errors that Java 27-only tests miss.

### 11.2. Runtime Container Differs from Build Container

A Docker multi-stage build typically has **two different base images**:

```text
Build stage (contains compiler JDK + Gradle/Maven)
   └── creates JAR/classes matching target

Runtime stage (contains only runtime matching target release)
   └── runs artifact
```

If compiled with JDK 27 and `--release 21`, the runtime stage can use **Java 21** provided dependencies and the application are genuinely compatible. If compiled with `--release 27`, the runtime stage must use **Java 27 or a compatible newer runtime**.

Do not look solely at the Dockerfile's **builder** stage to guess which JVM the service actually runs. Check the final stage, image digest, `java` command, and Java runtime inside the deployed container.

### 11.3. Production Startup Is the Final Standard

A passing `mvn package`/`gradlew build` only confirms the build/tests completed under that configuration; it **does not** prove the artifact will start inside a different container.

A production-like smoke test should check:

- `java -version` inside the image/runtime.
- Startup class loading and dependency resolution.
- Health check and a representative business request.
- JNI/crypto/TLS, filesystem, timezone/locale if applicable.
- Whether VM options, memory limits, and runtime flags are supported by that JVM version.

## 12. Common Errors and Diagnosis

### 12.1. UnsupportedClassVersionError

```text
Class file 71.0 is not supported by runtime with max class file 65.0
```

**Root cause:** a class/dependency was compiled for Java 27 but run on Java 21.

**Resolution:**

1. Determine whether the offending class is main source or a dependency.
2. Check `javap -verbose` and the class-file major version.
3. If the app must run on Java 21, recompile with `--release 21` **and pick compatible libraries**.
4. If the app truly requires Java 27, upgrade the runtime in the deployment environment **per operational policy**.
5. Do not just upgrade the build JVM—that does not change the deployment JVM.

### 12.2. error: release version 27 not supported

If the compiler in use is JDK 21 while `--release 27` is passed, `javac` reports release 27 is not supported. Configure **compiler JDK 27** via toolchain (and use a sufficiently new build tool), rather than only changing `sourceCompatibility`.

### 12.3. No matching toolchains found

Gradle or Maven cannot find a JDK matching the declared version/vendor/implementation:

- Check the list of installed or discovered JDKs.
- Verify version range/vendor constraints.
- If auto-downloading toolchains is desired, configure an appropriate resolver/repository, network access, and pinning policy.
- On CI, prepare the right JDK release before the build phase.

**Do not** silently remove toolchain configuration so the build "passes" using an arbitrary available JDK.

### 12.4. Old Gradle Version Cannot Run on Java 27

If the Gradle daemon is too old and its JVM is switched to 27, you may encounter Gradle runtime, Groovy/Kotlin, plugin, or class-file parsing errors. Check the **Gradle Compatibility Matrix**, upgrade the Gradle Wrapper and matching plugins, or keep the daemon on a compatible JDK and use JDK 27 via toolchain when supported by the build tool version.

For Java 27, Gradle 9.8.0 and later are confirmed to support both the daemon and toolchains. Do not treat details from other Gradle 8/9 versions as if every version is supported.

### 12.5. Succeeds in IDE, Fails on CI

The IDE may select a different compiler and runtime than the Gradle/Maven command line:

- IDE Project SDK = 27.
- Gradle daemon JVM = 21.
- Gradle compiler toolchain = 27, `--release 21`.
- CI only has JDK 21 and cannot auto-provision JDK 27.

Solution: pin build tool wrapper and toolchain requirements in the project, update CI, and verify the IDE's run/test JVM.

### 12.6. Build Passes but Test Runner Fails on New Classes

If tests are **compiled for Java 27** while Surefire/Gradle `Test` is configured to run Java 21, test classes cannot load. Keep test code and test dependency targets aligned with the test JVM, or change the test JVM to match the test goal. If Java 21 compatibility must be verified, test code must also run on Java 21.

### 12.7. Plugin Fails When Build Runner JVM Is Upgraded

A plugin can be incompatible with the **build runtime** or Gradle API version, even while Java source still compiles using an older toolchain. Check the plugin version and failing phase; do not treat `--release` as a fix for Gradle/Maven plugin classloading errors.

## 13. Configuration Decision Table in Real Projects

| Question | If the Answer Is… | Action to Take |
| --- | --- | --- |
| Must production support Java 21? | Yes | `--release 21`, test/smoke on JVM 21 |
| Does source use Java 27 APIs? | Yes | `--release 27` and minimum runtime Java 27 |
| Is the Gradle daemon running JDK 21? | Yes | Can keep if Gradle/plugins are compatible; toolchain 27 for compiler |
| Does CI have multiple JDKs? | No | Install/provision compiler JDK and test JDK per policy |
| Run Maven on 21 while compiling with 27? | Yes | Maven Toolchains or compiler plugin `jdkToolchain` |
| Want to be sure dependencies run on 21? | Yes | Test with JVM 21, check class versions and dependency metadata |
| Does IDE use a different SDK than shell? | Yes | Pin IDE Gradle/Maven runtime and run builds via wrapper |
| Artifact has class major 71 while deploying to Java 21? | Yes | Incompatible; change target or upgrade runtime |
| Multi-module build? | Yes | Define release/toolchain per module and test matrix |
| Relying on annotation processors? | Yes | Verify processor against compiler JDK, plugin, and runtime |
| Using an older Gradle? | Yes | Verify Java 27 support before using JDK 27 as daemon/compiler |

## 14. Hands-On Exercises and Check Questions

### 14.1. Exercise A — Finding the Right JVM for Each Role

In a Gradle Java project:

1. Run `java -version` in the shell to know the terminal's default runtime.
2. Run `./gradlew --version` to view Gradle version and JVM information.
3. Run `./gradlew -q javaToolchains` to view discovered JDKs.
4. Set `java.toolchain.languageVersion = 27` and `options.release = 21`.
5. Run `compileJava --info`, noting the selected compiler JDK.
6. Use `tasks.named<Test>("test")` with Java 21 to verify the lowest runtime (when the project has a test framework).
7. Compile/run `Main.java`, noting `Runtime.version().feature()` inside the app.

**Question:** why can step 1 print 21 while step 5 uses javac 27? Because the shell JVM and the **compiler toolchain** are two separate JDK selection mechanisms.

### 14.2. Exercise B — Recognizing Class-File Major Versions

With the same `Main.java` source:

```text
javac --release 21 -d out21 src/com/example/app/Main.java
javac --release 27 -d out27 src/com/example/app/Main.java

javap -verbose -classpath out21 com.example.app.Main
javap -verbose -classpath out27 com.example.app.Main
```

These commands require **javac 27** properly selected on the shell and output directories created per environment. Expected results:

- `out21` has major **65**.
- `out27` has major **71**.
- Java 21 can run `out21`, but will reject `out27`.
- Java 27 can run both in this simple example scenario.

### 14.3. Exercise C — Fixing a Release Mismatch

A CI setup runs Maven with:

```text
Maven JVM = 21
maven.compiler.release = 27
Compiler Plugin without toolchain
```

The result is typically that the compiler in use is **JDK 21**, which does not support `--release 27`. The right approach: select **compiler JDK 27** via Maven Toolchains, configure sufficient Maven/plugin compatibility, and confirm the test/production runtime is 27 if the artifact needs 27.

### 14.4. Exercise D — Difference Between Build and Runtime

Two builds both produce a Java 21 artifact:

- Build A runs the Gradle daemon on Java 21, compiler Java 27 with `--release 21`.
- Build B runs the Gradle daemon on Java 27, compiler Java 27 with `--release 21`.

They can produce **Java 21-compatible class files**, though they do not automatically yield byte-for-byte identical artifacts: plugins, compiler patch level, resources, archive timestamps, and the dependency graph also play a role. If strong reproducibility is needed, those factors must also be controlled.

## 15. Role-Accurate Java 27 Implementation Checklist

- **Pin the build tool** via Gradle/Maven Wrapper.
- **Record the build JVM requirement** for Gradle daemon/Maven and plugin runtime; verify compatibility.
- **Specify the compiler toolchain** separately, without relying randomly on each machine's `JAVA_HOME`.
- **Specify the target release** via `--release`/Gradle `options.release`/Maven `maven.compiler.release`.
- **Run tests on the lowest supported deployment JVM**, not only on the newest JVM.
- **Run application smoke tests inside the real image/runtime**.
- **Verify dependency class versions** and minimum JDK requirements of libraries.
- **Verify annotation processors/bytecode agents** match the compiler JDK/class-file version.
- **Keep Gradle and Maven plugins on supported versions**, rather than assuming old plugins understand Java 27.
- **Distinguish client JVM and daemon JVM in Gradle**; daemon criteria can override environment settings.
- **Distinguish Maven process JVM from toolchain JDK** for Compiler/Surefire.
- **Do not mix `--release` with `--source`/`--target`** for the same compilation.
- **Do not use preview APIs/flags** if content/project policy allows only stable Java.
- **Do not treat a successful Java 27 build as deployable on Java 21**.
- **Record JDK vendor/patch version** and security update model across CI/production.
- **Retest after upgrading Gradle/Maven/JDK** because plugin/runtime behaviors can change.
- **Do not treat terminal version commands as proof for every task**; verify each process.
- **Save configurations and test results** to troubleshoot irreproducible failures between local, IDE, and CI.

## Official References

- [`javac` — Java SE 27 Command Reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release`, language API restrictions, and class output.
- [JVMS Java SE 27 — Chapter 1](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html) — class-file major versions table (Java 27 = 71).
- [Gradle Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — Gradle Java runtime and toolchains/daemon support matrix, including Java 27.
- [Gradle 9.8 Release Notes](https://docs.gradle.org/9.8.0/release-notes.html) — initial official JDK 27 support for Gradle daemon and toolchains.
- [Gradle Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — `java.toolchain`, `options.release`, Java compiler, Java launcher, auto provisioning.
- [Gradle Daemon and Daemon JVM Criteria](https://docs.gradle.org/current/userguide/gradle_daemon.html) — client vs daemon JVM, `JAVA_HOME`, `org.gradle.java.home`, daemon criteria.
- [Gradle Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html) — Java compilation, release targeting, and tests.
- [Maven Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html) — Maven process JDK separate from compiler/test JDK.
- [Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/) — discovery, `select-jdk-toolchain`, `toolchains.xml`.
- [Maven Toolchains: select-jdk-toolchain](https://maven.apache.org/plugins/maven-toolchains-plugin/select-jdk-toolchain-mojo.html) — version/vendor constraints and JDK discovery.
- [Maven Compiler Plugin — `--release`](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — `maven.compiler.release` property.
- [Maven Compiler Plugin — Compiling Sources Using a Different JDK](https://maven.apache.org/plugins/maven-compiler-plugin/examples/compile-using-different-jdk.html) — compiler toolchain.
- [Maven Surefire Plugin — Using Toolchains](https://maven.apache.org/surefire/maven-surefire-plugin/examples/toolchains.html) — selecting the JVM for tests.
