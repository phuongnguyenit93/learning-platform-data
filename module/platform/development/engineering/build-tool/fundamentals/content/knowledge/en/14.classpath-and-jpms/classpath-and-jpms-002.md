# Distinguishing Compile, Test, and Runtime Classpaths

A Java program needs more than source code to compile. At each stage, tools must locate the appropriate classes and libraries: the compiler needs the APIs referenced by source code; the test compiler also needs testing frameworks; the JVM running the application needs the classes used at execution time; and the test runner needs application code, test code, and the test execution engine.

The set of paths that the Java compiler or JVM uses to locate classes and resources is called the **classpath**. In a project using a build tool, there is no single classpath for every task. We usually need to distinguish:

- **Compile classpath:** libraries and classes needed to compile the main application code.
- **Test compile classpath:** classes and libraries needed to compile test code.
- **Runtime classpath:** classes and libraries needed when running the application.
- **Test runtime classpath:** classes and libraries needed when the test runner executes tests.

These classpaths overlap, but they are not identical. Placing a dependency on the wrong classpath can prevent the compiler from finding a class, prevent tests from launching, leave the application missing libraries at runtime, or package unnecessary components into an artifact.

## 1. What is the classpath?

The classpath is a list of directories containing `.class` files, JAR files, or ZIP files that the Java compiler and JVM search when loading a class or resource. Elements are separated by an OS-specific character:

| Operating system | Classpath separator |
|---|---|
| Windows | Semicolon `;` |
| Linux/macOS | Colon `:` |

Windows example:

```powershell
javac -cp "lib\jackson.jar;lib\logging.jar" -d out src\Main.java
```

Linux/macOS example:

```bash
javac -cp "lib/jackson.jar:lib/logging.jar" -d out src/Main.java
```

`-cp` is shorthand for `-classpath`; `--class-path` can also be used in modern Java commands. A classpath can contain multiple directories or JARs. When the compiler or JVM looks up a class, it searches across the provided locations.

The classpath can be set via command-line arguments or the `CLASSPATH` environment variable. For automated builds, pass the classpath explicitly via the build tool or command line so you know exactly which libraries a command uses. A global `CLASSPATH` variable easily introduces implicit interference between projects and causes results to differ from one machine to another.

### 1.1. Output directories are also part of the classpath

After compilation, `.class` files are typically placed in output directories. For example:

```text
project/
├── src/
│   ├── main/java/
│   └── test/java/
├── build/
│   ├── classes/java/main/
│   └── classes/java/test/
└── lib/
```

When running the application, the JVM needs to locate the directory containing main classes, such as `build/classes/java/main`, along with runtime dependencies. When running tests, the test runner additionally needs `build/classes/java/test` and the test libraries.

In Maven, the default output directories are typically `target/classes` for main code and `target/test-classes` for test code. In the Gradle Java Plugin, the default outputs are typically `build/classes/java/main` and `build/classes/java/test`. Projects can customize these paths.

### 1.2. The classpath is not the list of declared dependencies

Dependency declarations describe the libraries a project requires. The classpath is the actual set of entries a specific task uses after the build tool resolves dependencies, applies scopes/configurations, adds source set outputs, and processes transitive dependencies.

For example, a POM may declare JUnit in the `test` scope. JUnit is still a dependency of the project, but it is not on the compile classpath of the main application code and does not need to be on the production runtime classpath. It appears on the classpaths used to compile and run tests.

Therefore, when diagnosing an error, ask "which task's classpath is missing this class?" rather than only asking "has the project declared the library?".

## 2. Four classpaths to distinguish

### 2.1. Application compile classpath

The compile classpath contains the classes and libraries the compiler needs when compiling `src/main/java` or the corresponding main source set.

For example, source code using Jackson:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

public class JsonFormatter {
    private final ObjectMapper mapper = new ObjectMapper();

    public String format(Object value) throws Exception {
        return mapper.writeValueAsString(value);
    }
}
```

The compiler needs to find `ObjectMapper` and the types referenced by that API on the compile classpath. If the Jackson dependency is only declared for runtime, the compiler may report:

```text
package com.fasterxml.jackson.databind does not exist
cannot find symbol: class ObjectMapper
```

The compile classpath typically includes:

- outputs or required source dependencies of other projects/modules;
- dependencies used in the main application code;
- dependencies provided by the environment that are still needed at compile time, such as certain servlet APIs;
- transitive compile libraries resolved according to the build tool's rules.

The compile classpath does not necessarily include every library needed at runtime. A JDBC driver may only be needed at runtime if the source code only calls the `java.sql` APIs built into the JDK.

### 2.2. Test compile classpath

The test compile classpath is used to compile test code, typically located in `src/test/java`. It needs the compiled application classes and the libraries that test sources directly reference.

Example:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    @Test
    void appliesDiscount() {
        PriceCalculator calculator = new PriceCalculator();
        assertEquals(90, calculator.finalPrice(100, 10));
    }
}
```

To compile this class, the compiler needs:

- the output of the main application code, to locate `PriceCalculator`;
- the JUnit API, to locate `@Test` and `Assertions`;
- other dependencies used by test sources, such as Mockito or AssertJ.

The test compile classpath usually inherits or includes the necessary parts of the main compile classpath. Consequently, tests can use application APIs and the dependencies the application uses while adding test-only libraries.

### 2.3. Application runtime classpath

The runtime classpath contains the compiled application output and the libraries the JVM needs at execution time. It can include dependencies not present on the main compile classpath.

For example, an application using the standard JDBC API:

```java
import java.sql.Connection;
import java.sql.DriverManager;

public class DatabaseClient {
    public Connection connect(String url, String user, String password)
            throws Exception {
        return DriverManager.getConnection(url, user, password);
    }
}
```

The source code does not reference PostgreSQL driver-specific classes. The compiler can compile it using only the JDK. However, at runtime, the application needs the PostgreSQL driver on the runtime classpath to establish a connection.

The runtime classpath typically includes:

- output of the main application code;
- runtime dependencies;
- compile dependencies retained at runtime;
- libraries that the deployment environment requires the application itself to supply.

Libraries provided by an application server do not necessarily need to be bundled into the application artifact. You need to know which classes the runtime environment is responsible for providing.

### 2.4. Test runtime classpath

The test runtime classpath is the set of classes and libraries that the test runner and JVM need to execute tests. It typically includes:

- output of the main application code;
- output of the test code;
- runtime dependencies of the application;
- test API libraries, test engine, launcher, and test runtime utilities;
- test fixtures or resources needed for testing.

A test can compile successfully yet fail to run if the JUnit engine or launcher is missing. Conversely, the engine may be present at test runtime while test sources still fail to compile if the JUnit API is missing from the test compile classpath.

### 2.5. Summary comparison table

| Component | Main compile | Test compile | Application runtime | Test runtime |
|---|---:|---:|---:|---:|
| Compiled application classes | Not an initial input dependency; produced as output | Yes | Yes | Yes |
| Dependencies used in main code | Yes if needed to compile | Usually yes | Yes if needed at runtime | Usually yes |
| Container-provided APIs | Yes if referenced by source | Usually yes | Provided by container | May be needed depending on how tests run |
| Runtime-only JDBC driver | No | Not necessarily | Yes | Yes if tests connect to DB |
| JUnit API | No | Yes | No | Yes |
| JUnit engine/launcher | No | Not necessarily | No | Yes |
| Mockito/AssertJ used in tests | No | Yes | No | Yes |

The "Usually yes" and "May be needed" cells depend on how the project declares dependencies, test plugins, source sets, and the execution environment. This table describes roles and does not replace inspecting the actual classpath report.

## 3. Visualizing the compile and test flow

```mermaid
flowchart TD
    A[Main source] --> B[Compile main]
    C[Compile classpath] --> B
    B --> D[Main classes]
    D --> E[Compile test]
    F[Test source] --> E
    G[Test compile classpath] --> E
    E --> H[Test classes]
    D --> I[Run tests]
    H --> I
    J[Test runtime classpath] --> I
    D --> K[Run application]
    L[Application runtime classpath] --> K
```

Test compilation needs the main code output because tests call application classes. Running tests needs both the main code output and the test output, along with test runtime dependencies. Running the application only needs the application output and application runtime dependencies; JUnit does not need to appear in the production runtime.

## 4. Constructing classpaths manually with the JDK to understand the mechanism

Build tools usually construct classpaths automatically, but understanding how `javac` and `java` use the classpath makes reading logs and diagnosing issues much more accurate.

Suppose a project has:

```text
demo/
├── lib/
│   └── json-library.jar
├── src/
│   ├── main/java/com/example/App.java
│   └── test/java/com/example/AppTest.java
└── out/
```

### 4.1. Compiling main code

On Linux/macOS:

```bash
mkdir -p out/main
javac --class-path "lib/json-library.jar" \
      -d out/main \
      src/main/java/com/example/App.java
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force out/main | Out-Null
javac --class-path "lib\json-library.jar" `
      -d out/main `
      src/main/java/com/example/App.java
```

`--class-path` supplies the JAR needed by the compiler. `-d` specifies the directory to store `.class` files after compilation.

### 4.2. Running the application

On Linux/macOS:

```bash
java --class-path "out/main:lib/json-library.jar" com.example.App
```

On Windows:

```powershell
java --class-path "out/main;lib\json-library.jar" com.example.App
```

The runtime classpath needs both the `out/main` output and the dependencies the application uses. The fact that a JAR was on the compile classpath does not automatically ensure it is present in the `java` command if you manage the launch command manually.

### 4.3. Compiling tests

Suppose the JUnit API and required dependencies are stored in `lib`:

```bash
mkdir -p out/test
javac --class-path "out/main:lib/json-library.jar:lib/junit-api.jar" \
      -d out/test \
      src/test/java/com/example/AppTest.java
```

On Windows, use `;` to separate classpath elements. Test compilation requires the main code output, main dependencies, and the JUnit API.

### 4.4. Running tests

To run tests, the classpath also needs the test output and test runtime libraries, such as the JUnit engine and launcher:

```bash
java --class-path "out/main:out/test:lib/json-library.jar:lib/junit-api.jar:lib/junit-engine.jar:lib/junit-platform-launcher.jar" \
     org.junit.platform.console.ConsoleLauncher execute \
     --scan-class-path
```

This is an illustrative example of the mechanism; the actual invocation depends on the JUnit Platform version and how the project provides `ConsoleLauncher`. In real projects, Maven Surefire or Gradle Test normally constructs the test runtime classpath and invokes the test engine for you.

### 4.5. Why you should not maintain JAR lists manually

When a dependency has transitive dependencies, you must include all required JARs on the classpath. If you update a library, the JAR list may change. Build tools handle downloading, version selection, transitive dependency resolution, and classpath construction for each task.

The JDK commands above are meant to clarify the role of the classpath. For real projects, let Maven/Gradle manage the classpath and use tool reports and logs to inspect it.

## 5. Maven constructs classpaths by dependency scope

Maven does not require users to write a classpath list for each command. It resolves dependencies in the POM and then builds the appropriate classpath for each phase and plugin.

### 5.1. Which classpaths does a scope affect?

For direct dependencies, you can keep this general table in mind:

| Maven scope | Main compile | Application runtime | Test classpath |
|---|---:|---:|---:|
| `compile` | Yes | Yes | Yes |
| `provided` | Yes | No | Yes |
| `runtime` | No | Yes | Yes |
| `test` | No | No | Yes |
| `system` | Yes | Not in typical runtime | Yes |

Maven also has `import` inside `dependencyManagement` to import a BOM; it is not a normal scope that places a library onto a classpath. Transitive dependencies follow specific scope propagation and mediation rules, so this table is a starting point for understanding classpaths rather than an exhaustive description of every nested case.

### 5.2. POM example

```xml
<dependencies>
    <!-- Application code uses Jackson at compile and runtime. -->
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>

    <!-- Container provides the Servlet API when deployed. -->
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>

    <!-- Driver is loaded when the application connects to PostgreSQL. -->
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.3</version>
        <scope>runtime</scope>
    </dependency>

    <!-- JUnit is used only for test sources and test execution. -->
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.10.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

With this configuration:

- main compilation sees Jackson and the Servlet API;
- application runtime receives Jackson and the PostgreSQL driver, while the Servlet API is provided by the container;
- the test classpath receives test dependencies along with the required project dependencies;
- JUnit is not placed on the production runtime classpath just because tests need it.

### 5.3. `mvn compile`

```bash
./mvnw compile
```

Maven runs phases up to `compile` in the default lifecycle. The Maven Compiler Plugin uses the project's compile classpath to compile main code. Test sources are not compiled in this phase and the test runner does not execute.

If a library used in main code is missing, the error appears at compile time. If a runtime-only dependency is missing, compilation may still succeed; the error only appears when the application is launched.

### 5.4. `mvn test`

```bash
./mvnw test
```

Maven executes the phases needed to compile main code, process test resources, compile test sources, and run unit tests according to the configured test plugin. The test compiler requires the test compile classpath; Maven Surefire requires the test runtime classpath along with the test framework/engine.

If test sources fail to compile because `org.junit.jupiter.api.Test` is missing, check `test` dependencies and compiler/test plugin configuration. If tests compile but the runner reports no engine found or discovers no tests, inspect the test runtime classpath and Surefire/JUnit Platform versions.

### 5.5. `mvn package` and the runtime classpath

```bash
./mvnw package
```

Maven runs phases preceding `package`, normally including compile and test. The artifact is created according to the project's packaging and plugins. For a plain JAR, dependencies are not necessarily embedded inside the JAR; running the application requires a separately configured runtime classpath or a packaging format such as an executable/fat JAR.

For a WAR, the Maven WAR Plugin and packaging rules determine which dependencies go into `WEB-INF/lib` and which `provided` dependencies are excluded because the container supplies them. Inspect the contents of the WAR rather than assuming every dependency in the POM is bundled into the archive.

### 5.6. `maven-surefire-plugin` and `maven-failsafe-plugin`

Surefire normally runs unit tests in the `test` phase. Failsafe normally runs integration tests across the `integration-test` and `verify` phases. Both need appropriate test classpaths, though they may have different include/exclude configurations, system properties, and runtime environments.

Do not infer that integration tests ran merely because `mvn test` succeeded. Inspect declared plugins, phase bindings, and the actual CI command. If Failsafe is configured, `mvn verify` is normally the appropriate goal to run through integration test verification.

### 5.7. Inspecting Maven dependencies and classpaths

View the dependency tree:

```bash
./mvnw dependency:tree
```

Filter by scope:

```bash
./mvnw dependency:tree -Dscope=compile
./mvnw dependency:tree -Dscope=runtime
./mvnw dependency:tree -Dscope=test
```

You can use the Maven Dependency Plugin to generate the classpath string for a specific scope. For example:

```bash
./mvnw dependency:build-classpath -Dmdep.includeScope=runtime
```

Or request the test scope:

```bash
./mvnw dependency:build-classpath -Dmdep.includeScope=test
```

`dependency:build-classpath` displays the dependency classpath generated by the plugin according to its parameters, which is not always the entire actual command line used by Surefire or the compiler. Plugins, output directories, and the test runner's own classpath may add extra entries. When you need to know what a task actually uses, combine the dependency report with logs from the compiler or test plugin.

## 6. Gradle constructs classpaths by source set and configuration

With the Gradle Java Plugin, the primary source sets are typically `main` and `test`. Each source set has its own compile classpath, runtime classpath, and output directories.

### 6.1. Key configurations

| Configuration | Role |
|---|---|
| `compileClasspath` | Dependencies to compile main source code |
| `runtimeClasspath` | Dependencies and outputs to run the main application |
| `testCompileClasspath` | Main code output and dependencies to compile test sources |
| `testRuntimeClasspath` | Main code output, test output, and dependencies to run tests |
| `annotationProcessor` | Processors run when compiling main code |
| `testAnnotationProcessor` | Processors run when compiling test sources |

These configurations are created and wired by the Java Plugin. Additional plugins or custom source sets may create other configurations.

### 6.2. `build.gradle.kts` example

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    // Main code needs this at compile time and the application needs it at runtime.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")

    // Compile API provided by the deployment environment.
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")

    // Needed only when the application runs and connects to PostgreSQL.
    runtimeOnly("org.postgresql:postgresql:42.7.3")

    // For test compile/runtime only.
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

`implementation` appears in both the main compile and runtime classpaths. `compileOnly` is not added to the main runtime classpath. `runtimeOnly` does not participate in the compile classpath but is present at runtime. `testImplementation` serves both test compilation and test runtime.

### 6.3. `compileJava`

```bash
./gradlew compileJava
```

The `compileJava` task uses the main source set's `compileClasspath`. It does not run tests. If main code imports a class from a dependency declared only as `runtimeOnly`, compilation fails.

### 6.4. `compileTestJava`

```bash
./gradlew compileTestJava
```

This task compiles test sources using `testCompileClasspath`. The classpath includes the main output and dependencies required for test compilation. It does not execute tests yet, so the test engine does not necessarily need to be present at this stage.

### 6.5. `test`

```bash
./gradlew test
```

The `test` task uses `testRuntimeClasspath` to run tests. Gradle executes prerequisite tasks such as compiling main code, compiling tests, and processing resources according to the task graph. The test framework needs its API for compilation and the appropriate engine/launcher at execution time.

If the project uses custom test suites or has an `integrationTest` task, invoking `test` does not mean every test suite runs. Check the task graph and each `Test` task's configuration.

### 6.6. Inspecting Gradle dependency classpaths

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testCompileClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

These commands show the dependencies resolved for each configuration. To understand why a specific version was selected:

```bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

To print classpath files directly for diagnostic purposes, you can temporarily register a task in `build.gradle.kts`:

```kotlin
tasks.register("printMainRuntimeClasspath") {
    doLast {
        sourceSets.main.get().runtimeClasspath.files
            .forEach { println(it.absolutePath) }
    }
}
```

For test runtime:

```kotlin
tasks.register("printTestRuntimeClasspath") {
    doLast {
        sourceSets.test.get().runtimeClasspath.files
            .forEach { println(it.absolutePath) }
    }
}
```

These tasks are strictly for inspection. In long-lived build logic, prefer the provider/configuration APIs and avoid reading `Project` or resolving dependencies eagerly during the configuration phase. There is no need to keep debug tasks in the project if the team already has appropriate inspection tools.

## 7. Maven and Gradle: same goals, different representations

| Goal | Maven | Gradle Java Plugin |
|---|---|---|
| Compile and runtime dependency of main code | `compile` (default) | `implementation` |
| Compile-only, runtime provided by environment | `provided` | `compileOnly` |
| Runtime-only | `runtime` | `runtimeOnly` |
| Test-only dependency | `test` | `testImplementation` |
| Test compile | Maven builds test classpath from relevant scopes | `testCompileClasspath` |
| Test runtime | Maven test classpath by scope and Surefire/Failsafe | `testRuntimeClasspath` |
| Annotation processor | Compiler Plugin processor path | `annotationProcessor` / `testAnnotationProcessor` |

Do not treat the pairs in this table as exact equivalents. For example, both `provided` and `compileOnly` exclude a dependency from the ordinary runtime classpath, but transitive exposure to consuming projects, packaging plugin behavior, and test classpaths may differ.

With Gradle's `java-library` plugin, there is also `api` to expose a dependency in the consumer's compile API. Maven has its own scope-based transitive dependency rules and POM metadata. When migrating from one tool to another, identify public APIs, runtime ownership, and the actual classpaths.

## 8. Test classpaths: API, engine, and launcher

A test framework can consist of multiple components:

- **API:** annotations and assertions that test sources call at compile time;
- **Engine:** the component that discovers and executes tests for that framework;
- **Launcher or runner:** the component that orchestrates test execution and communicates with the build tool.

With JUnit 5, `junit-jupiter-api` provides annotations and assertions; `junit-jupiter-engine` executes Jupiter tests; JUnit Platform provides the launcher mechanism. The aggregate dependency `junit-jupiter` typically pulls in the necessary components via metadata.

A Gradle example with split declarations:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter-api:5.10.2")
    testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine:5.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

If test sources compile but the corresponding engine is missing at test runtime, the test runner may fail to discover or execute tests. If the API is missing, the error appears earlier during `compileTestJava`.

In Maven, the `junit-jupiter` dependency is typically declared with `test` scope, and Surefire requires a version that supports JUnit Platform. If Failsafe is used, verify its separate configuration for integration tests.

### 8.1. Test fixtures and resources

The test runtime classpath does not consist solely of JARs. It also needs:

- `target/test-classes` or `build/classes/java/test`;
- `target/classes` or `build/classes/java/main`;
- processed test resources;
- fixtures, sample files, and test data;
- runtime dependencies of the application if tests start those components.

If a test reports that `application-test.yml` or a sample JSON file cannot be found, the issue may lie in test resources rather than dependency JARs. Check resource directories and the output of `processTestResources` or the Maven Resources Plugin.

## 9. Runtime classpath and application packaging

A common mistake is thinking that because the compile classpath has all required libraries, the final JAR automatically contains all of them. This is not true for every artifact type.

### 9.1. Plain JAR

JARs built by Java/Maven/Gradle typically contain the project's classes and resources. They do not necessarily embed all external dependencies. When running:

```bash
java -jar app.jar
```

The JVM reads the JAR manifest to locate the main class. If external dependencies are not embedded or declared in the manifest `Class-Path`, the application may fail with `ClassNotFoundException` or `NoClassDefFoundError`.

A common way to run a plain JAR is passing an explicit classpath:

```bash
java -cp "app.jar:lib/*" com.example.Main
```

On Windows, use `;` as the separator:

```powershell
java -cp "app.jar;lib\*" com.example.Main
```

### 9.2. Executable/fat JAR

Some plugins package dependencies into a self-contained runnable archive (fat JAR or uber JAR), or organize dependencies in separate directories and generate a launcher. In that case, the runtime classpath is managed by the plugin according to its packaging structure.

For example, the Spring Boot plugin builds an executable archive with a dedicated structure for application classes and dependency JARs. Do not assume a plain JAR uses the same packaging layout.

### 9.3. WAR and container-provided libraries

For a WAR, runtime dependencies are usually packaged into `WEB-INF/lib`. `provided` dependencies such as the Servlet API are normally excluded because the servlet container provides them. Accidentally packaging container APIs can cause classloader conflicts or incompatible behavior.

### 9.4. Inspecting artifact contents

You can list the contents of a JAR:

```bash
jar --list --file build/libs/app.jar
```

With Maven, JARs are typically in `target/`; with Gradle, they are typically in `build/libs/`. To inspect the manifest:

```bash
jar --extract --file app.jar META-INF/MANIFEST.MF
```

Or open the archive with an appropriate tool. Inspecting the artifact helps verify whether dependencies are embedded, resources are included, and the main class/manifest are correct.

## 10. Classpath and Java Module Path (JPMS)

The classpath is related to the Java Platform Module System (JPMS), but the two concepts are not synonymous.

### 10.1. Classpath

When JARs or directories are placed on the classpath, their classes normally belong to the **unnamed module** of the corresponding classloader. The module mechanism does not require every library on the classpath to have a `module-info.java`. This is the traditional model used by many Java applications.

Example:

```bash
java --class-path "app.jar:lib/*" com.example.Main
```

### 10.2. Module path

The module path contains named modules, usually described by `module-info.java` or recognized via automatic module rules for certain JARs without a descriptor.

Example of compiling a module:

```bash
javac --module-path lib \
      -d out \
      src/module-info.java \
      src/com.example.app/com/example/Main.java
```

Running a module:

```bash
java --module-path "out:lib" \
     --module com.example.app/com.example.Main
```

The module path participates in resolving the module graph, `requires`, `exports`, `opens`, and encapsulation. The traditional classpath does not enforce all of these module rules.

### 10.3. Do not confuse `--class-path` with `--module-path`

| Option | Purpose | Organization |
|---|---|---|
| `--class-path` or `-cp` | Locate classes via traditional classpath | Directories/JARs; classes typically belong to the unnamed module |
| `--module-path` or `-p` | Locate named and automatic modules | Modules are resolved into a module graph |
| `--module` or `-m` | Select module and main class to run | Format `module[/mainclass]` |
| `--add-modules` | Add modules to the module graph when needed | Adjusts the set of resolved modules |
| `--add-reads`, `--add-exports`, `--add-opens` | Adjust module access relationships in special situations | Used intentionally, not as a substitute for module design |

A library without `module-info.class` can be treated as an automatic module when placed on the module path, though the automatic module name may be derived from the JAR name or metadata. Do not rely on inferred names without checking them. Some legacy dependencies remain on the classpath in modular applications via the unnamed module.

### 10.4. Build tools and JPMS

The Maven Compiler Plugin and Gradle Java Plugin can support compiling modules on the module path when the project has an appropriate module structure. The exact configuration depends on JDK version, plugins, source sets, and how the multi-project build is organized.

When an error states that a package is not exported, a module does not read another module, or a module cannot be resolved, the cause may lie in the module path and `module-info.java`, not just a missing JAR on the classpath.

## 11. Diagnosing errors by stage

Identifying whether an error occurs during main compile, test compile, application runtime, or test runtime narrows down which classpath to inspect.

| Symptom | Typical stage | Possible cause | Where to check |
|---|---|---|---|
| `package ... does not exist` | Compile/test compile | JAR missing from the corresponding compile classpath | Dependency scope/configuration and compile logs |
| `cannot find symbol` | Compile/test compile | Missing class, wrong version, or source set not added | Compile classpath, module path, and source sets |
| `ClassNotFoundException` | Runtime | Class not found via classloader/runtime classpath | Launch command, manifest, container, and runtime dependencies |
| `NoClassDefFoundError` | Runtime | Missing class when loading or prior class initialization failure | Stack trace, runtime JARs, and class initialization |
| `NoSuchMethodError` | Runtime | Compile and runtime use incompatible library versions | Dependency mediation, runtime classpath, and version conflicts |
| Test compiles successfully but no tests discovered | Test runtime | Missing engine, launcher, or test runner configuration | Test runtime classpath and test plugin |
| Tests pass in IDE but fail in build | Test runtime/build | IDE uses a different classpath or test runner | Gradle/Maven tasks, test reports, and IDE runner config |
| `module ... does not read` or package not exported | Module resolution/access | Incompatible JPMS relationships | `module-info.java`, module path, and module options |

### 11.1. `ClassNotFoundException` and `NoClassDefFoundError`

`ClassNotFoundException` typically occurs when the program invokes class loading by name, such as `Class.forName`, and the classloader cannot find the class. The issue usually involves the runtime classpath, the class name, or the classloader used.

`NoClassDefFoundError` is a linkage error when the JVM requires a class definition it cannot provide. A common cause is a JAR missing at runtime, though it can also occur if the class previously failed during initialization. Read the entire stack trace and `Caused by`, not just the first line.

### 11.2. `NoSuchMethodError`

This error usually indicates that code was compiled against a library version containing the method, while runtime loaded a different version without that method. This is a classic sign of a dependency version conflict or differing classpaths between compile and runtime.

Identify the actual JAR containing the class, inspect the versions resolved at compile and runtime, and adjust dependency constraints/BOMs or eliminate the conflicting version.

### 11.3. Duplicate classes

If two JARs contain a class with the same fully qualified name, the classloader may load the first one according to search order. This can cause different behavior depending on the classpath. Use the dependency tree and inspect JAR contents to determine the origin of the class.

Do not simply add another JAR to the classpath to "try making it run." Eliminate the duplicate dependency or manage versions so runtime loads only the intended version.

## 12. Finding the actual classpath in Maven and Gradle

### 12.1. Maven

Useful commands:

```bash
# Dependency tree
./mvnw dependency:tree

# Dependencies in runtime scope
./mvnw dependency:tree -Dscope=runtime

# Dependencies in test scope
./mvnw dependency:tree -Dscope=test

# POM after applying parent, properties, and dependency management
./mvnw help:effective-pom

# Build dependency classpath for runtime scope
./mvnw dependency:build-classpath -Dmdep.includeScope=runtime

# Build dependency classpath for test scope
./mvnw dependency:build-classpath -Dmdep.includeScope=test
```

If the compiler plugin or Surefire has custom configuration, check plugin logs and the effective POM. The dependency report does not necessarily show every output directory, system property, or extra classloader used by the test runner.

### 12.2. Gradle

```bash
# Main code compile classpath
./gradlew dependencies --configuration compileClasspath

# Main code runtime classpath
./gradlew dependencies --configuration runtimeClasspath

# Test compile classpath
./gradlew dependencies --configuration testCompileClasspath

# Test runtime classpath
./gradlew dependencies --configuration testRuntimeClasspath
```

Check why a dependency version was selected:

```bash
./gradlew dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

View the test task graph:

```bash
./gradlew test --dry-run
```

The task graph shows what work is planned to run, while the dependency report shows dependencies in a configuration. Both pieces of information complement each other.

## 13. Classpath in the IDE and on CI

IDEs usually sync Maven/Gradle projects and build module classpaths to support autocomplete, compilation, and running tests. However, IDE configuration can diverge from the build command if:

- the IDE has not refreshed dependencies after POM/build script changes;
- a run configuration manually adds JARs or directories outside the build;
- the IDE uses its own test runner;
- the module SDK or language level differs from the build toolchain;
- a file is manually marked as a source/resource root in the IDE without being declared in the build.

If tests run in the IDE but fail on CI, try running the exact wrapper and task that CI invokes from the terminal. Compare classpaths and configurations rather than assuming the IDE and build tool share one configuration.

CI typically runs in a clean workspace, so there are no JARs manually added to the IDE or stale files from a developer's machine. A reliable build must describe dependencies and source/resource roots in the project's managed configuration.

## 14. Common classpath configuration mistakes

### 14.1. Putting JUnit on the main compile classpath

Declaring JUnit in Maven `compile` scope or Gradle `implementation` causes the testing library to appear in the application's dependency graph. This passes unnecessary dependencies into the runtime artifact or to consumers.

**Fix:** use Maven `test` or Gradle `testImplementation` for test libraries.

### 14.2. Placing a runtime driver in compile-only

If the application needs a JDBC driver at runtime but the dependency is declared as `compileOnly` or Maven `provided`, the JAR may be absent from the runtime classpath.

**Fix:** use Maven `runtime` or Gradle `runtimeOnly` if source code does not reference driver classes; use compile+runtime if source code directly references the driver's API.

### 14.3. Adding a JAR only to the compile classpath

The compiler succeeds, but when running the application, the JVM cannot find the library class.

**Fix:** inspect the runtime classpath or packaging. Ensure runtime-needed dependencies are included in the proper environment or artifact.

### 14.4. Missing main output when compiling tests

Test sources call application classes, but the test compile classpath lacks the main code output. This commonly happens when writing `javac` commands manually or misconfiguring source sets.

**Fix:** add `target/classes` or `build/classes/java/main` to the test classpath, or let the build tool's Java Plugin manage default source sets.

### 14.5. Missing test engine

Test sources compile, but the runner fails to execute tests or reports no engine found.

**Fix:** inspect the test runtime classpath, engine/launcher dependencies, and Maven Surefire/Failsafe versions or Gradle test configuration.

### 14.6. Treating the IDE classpath as the primary configuration

The application runs in the IDE, but CI or production lacks libraries because the IDE added JARs manually.

**Fix:** declare dependencies in the POM/build script and run via the wrapper in a clean environment.

### 14.7. Confusing classpath with module path

Putting modules on the classpath can prevent JPMS `requires`, `exports`, and encapsulation rules from being applied as expected.

**Fix:** determine whether the project runs on the traditional classpath or module path, and inspect `module-info.java` and `--module-path`/`--class-path` flags.

## 15. Systematic diagnostic workflow

When encountering a missing class or method error, follow this order:

1. **Identify the stage:** did the error occur during main compile, test compile, test execution, or application execution?
2. **Identify the target class:** extract the full class/package name from the error message.
3. **Identify the owning JAR:** find which artifact contains that class and which version has the expected class/API.
4. **Inspect the stage's classpath:** `compileClasspath`, `testCompileClasspath`, `runtimeClasspath`, or `testRuntimeClasspath`.
5. **Check scope/configuration:** is the dependency placed on the right classpath?
6. **Check transitive dependencies:** which version is selected, and are there conflicts or exclusions?
7. **Check packaging/environment:** is the JAR packaged, or does a runtime container provide the library?
8. **Check JPMS if applicable:** is the module resolved, read, and exporting the required package?
9. **Re-run the appropriate target:** compile, test, or run in the exact environment where the error occurs.

Do not change multiple scopes at once. Use dependency reports to determine the current classpath, then make minimal configuration adjustments and observe the result.

## 16. Practice exercises

### Exercise 1 — Observe the four Gradle classpaths

Create a Gradle Java project and declare:

- one `implementation` dependency;
- one `runtimeOnly` dependency;
- one `testImplementation` dependency;
- one `testRuntimeOnly` dependency if the test framework splits out its engine.

Run:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testCompileClasspath
./gradlew dependencies --configuration testRuntimeClasspath
```

Record which dependencies appear in each configuration and explain why.

### Exercise 2 — Trigger a compile classpath error

Declare a library under `runtimeOnly`, then write main code that directly imports a class from that library. Run `compileJava` and observe the error. Move the dependency to `implementation`, re-run, and explain the difference.

### Exercise 3 — Trigger a runtime classpath error

Keep source code using only standard JDK APIs, and declare a JDBC driver at runtime. Build successfully, then try running without the driver on the runtime classpath. Observe the connection error and add the driver to the proper runtime classpath.

### Exercise 4 — Distinguish test compile and test runtime

Declare the JUnit API for test compile, but intentionally omit the engine/launcher from test runtime. Observe that test sources compile while the test runner cannot execute them. Then add the appropriate engine and re-run.

### Exercise 5 — Compare Maven scopes

Create a Maven project with `compile`, `provided`, `runtime`, and `test` dependencies. Run `dependency:tree` with different scopes and record the differences. Inspect the effective POM to confirm the actual configuration.

### Exercise 6 — Inspect an artifact

Create a plain JAR and inspect its contents with `jar --list`. Run the JAR using `java -jar` and then using an explicit classpath. Identify which dependencies are embedded and which must be provided separately.

### Exercise 7 — Distinguish classpath and module path

Create a small module with `module-info.java`. Try compiling and running with `--module-path`, then place the JAR on the classpath. Observe the differences in module resolution and package accessibility.

## 17. Self-check questions

1. What is the classpath, and what types of paths can it contain?
2. How does the compile classpath differ from the runtime classpath?
3. Why does the test compile classpath need the output of main application code?
4. What components does the test runtime classpath need besides compiled test classes?
5. Why might a JDBC driver only be needed at runtime?
6. Why is the JUnit API needed at test compile time but not in production runtime?
7. How does Maven's `provided` scope affect the compile and runtime classpaths?
8. How do Gradle's `compileClasspath` and `runtimeClasspath` differ?
9. How do you view the dependencies of `testRuntimeClasspath` in Gradle?
10. Why can compilation succeed while the application still throws `ClassNotFoundException`?
11. What does `NoSuchMethodError` usually suggest between compile time and runtime?
12. Does a plain JAR automatically contain all of its dependencies?
13. Why are dependencies provided by a servlet container typically excluded from a WAR?
14. How does the classpath differ from the JPMS module path?
15. When tests pass in the IDE but fail on CI, what factors should you compare?

Once you can distinguish the compile classpath, test compile classpath, runtime classpath, and test runtime classpath, you can pinpoint exactly which stage requires a library. This is the foundation for declaring dependencies with the right scope, understanding class-loading errors, packaging artifacts appropriately, and keeping behavior consistent across the IDE, command line, CI, and deployment environments.
