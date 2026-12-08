# Compile, Runtime, Test, and Annotation Processor Classpaths in Gradle

A Java application built with Gradle can **compile successfully yet fail at runtime**, or **run fine yet fail to compile tests**, or **declare Lombok yet fail to generate getters**. These cases are rarely Java syntax errors; instead, they occur because a dependency is placed on the **wrong classpath**.

In Gradle, a *classpath* is the set of directories and JARs that a task needs to see at a **specific point in time**. The Java compiler, Java runtime, test compiler, test runner, and annotation processor **do not necessarily use the same set of libraries**. Gradle models these sets with distinct *dependency configurations* to reduce unnecessary dependencies, keep APIs clear, and support reproducible builds.

Lesson goals:

- Clearly distinguish the **compile classpath**, **runtime classpath**, **test compile/runtime classpaths**, and **annotation processor path**.
- Choose correctly among `implementation`, `api`, `compileOnly`, `runtimeOnly`, `testImplementation`, `testRuntimeOnly`, `annotationProcessor`, and `testAnnotationProcessor`.
- Understand when a dependency propagates to consuming projects, when it stays internal, and when it must be placed on **two separate classpaths**.
- Run a Gradle Kotlin DSL example using Java 17+, SLF4J, Lombok, and JUnit 5; inspect dependencies with the Gradle CLI.
- Diagnose `cannot find symbol`, `NoClassDefFoundError`, `ClassNotFoundException`, and non-working annotation processors.

## 1. The Classpath Is Not "Every JAR Gradle Downloaded"

Java uses multiple classpaths serving distinct purposes:

| Group | Who uses it? | When | Typical Contents | Do not confuse with |
| --- | --- | --- | --- | --- |
| **Main compile classpath** | `javac` compiling `src/main/java` | `compileJava` task | API libraries referenced by main source, `implementation`, `compileOnly` | Runtime-only dependencies |
| **Main runtime classpath** | JVM running main or tasks consuming main outputs | `run` task, runtime, related tasks | Main classes/resources, `implementation`, `runtimeOnly`, and matching dependencies | Annotation processors and test libraries |
| **Test compile classpath** | `javac` compiling `src/test/java` | `compileTestJava` task | Main outputs, APIs needed for tests, `testImplementation`, `testCompileOnly` | Full main compile classpath |
| **Test runtime classpath** | JVM running JUnit/test engine | `test` task | Main/test outputs, app runtime dependencies, `testImplementation`, `testRuntimeOnly` | Compile-time-only annotations |
| **Annotation processor path (main)** | `javac` finding and running annotation processors when compiling main | `compileJava` task | `annotationProcessor` and processor runtime dependencies | Main compile/runtime classpaths |
| **Annotation processor path (test)** | `javac` when compiling tests | `compileTestJava` task | `testAnnotationProcessor` | Main `annotationProcessor` by default |

Key points to remember:

1. **A classpath is the result after dependency resolution**, not simply the lines you wrote in `dependencies { }`. Gradle can add *transitive* dependencies, choose variants, and resolve versions.
2. **Java toolchain/JDK is not the dependency classpath.** The JDK supplies the compiler, runtime, and Java standard library. Gradle's classpath holds the application's additional libraries/code; the module path may also be used for Java modules.
3. **Tests have their own classpath** because tests must see both the application **and** the test framework, whereas JUnit normally does not belong in the production artifact.
4. **Annotation processors run during compilation**, generating sources/classes or metadata. There is no default reason to place processors on the application's runtime classpath.

With the Java plugin, Gradle provides configurations named `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, and `testRuntimeClasspath` to reflect those dependency sets. Additionally, `annotationProcessor` and `testAnnotationProcessor` configurations are provided for processors.

## 2. Distinguishing **Declarable** Configurations from **Resolvable** Configurations

In a build script, you normally declare **intent** using:

```kotlin
plugins {
    java
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.17")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.17")
    compileOnly("org.projectlombok:lombok:1.18.36")
    annotationProcessor("org.projectlombok:lombok:1.18.36")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}
```

This is an **illustrative build script snippet**; for Gradle to download libraries, repositories such as `mavenCentral()` are also required. Meaning of each keyword:

- `implementation(...)`: library used in main source code, normally needed at both **compile time** and **runtime**.
- `runtimeOnly(...)`: not needed at main compile time, but required at runtime.
- `compileOnly(...)`: main source needs types/annotations at compile time; the dependency is **not automatically carried into runtime**.
- `annotationProcessor(...)`: dependency for the compiler to **execute processors**; **does not automatically place annotation types onto the main compile classpath**.
- `testImplementation(...)`: libraries for **compiling and running tests**, typically test frameworks and helpers.
- `testRuntimeOnly(...)`: components needed only when **running tests**, e.g., the JUnit Platform launcher.
- `testCompileOnly(...)`: libraries needed to compile tests without being placed onto the test runtime classpath.
- `testAnnotationProcessor(...)`: processors run when `compileTestJava` compiles tests.

Conversely, `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, and `testRuntimeClasspath` are **resolvable configurations**. You use them to inspect what is actually supplied to the compiler/runtime—**you do not declare dependencies directly into them**. Specific wiring can be extended by plugins, variants, or custom source sets.

### Conceptual Diagram for Java Main

```text
                          Java plugin
                              |
       Dependency declaration |   Resolved classpath
       ---------------------- |   -------------------------
       implementation ────────┼──> compileClasspath ──> compileJava
                  │           |
                  └───────────┼──> runtimeClasspath ──> run / main runtime
       compileOnly ───────────┼──> compileClasspath
       runtimeOnly ───────────┼──> runtimeClasspath
       annotationProcessor ───┼──> annotation processor path of compileJava
                              |
```

The lines in the diagram express **purpose and scope**, not a complete list of internal `extendsFrom`/variant inheritance links. Verify the actual graph with Gradle commands rather than assuming identical contents across configurations.

## 3. `implementation`: Libraries for Source Code and Runtime

Example:

```kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.17")
}
```

Java code can use:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class LogExample {
    private static final Logger LOG =
        LoggerFactory.getLogger(LogExample.class);

    public static void print() {
        LOG.info("Example");
    }
}
```

This Java snippet is a valid class, though not a program with `main`. It needs the SLF4J API dependency on the compile classpath. At runtime, the application also needs the SLF4J API itself; **typically it also needs an SLF4J provider** to perform actual logging.

`implementation` is used when a dependency is an internal implementation detail of the project and does not need to be exposed to the compiler of projects consuming your library. For ordinary application projects, this is the proper default for most libraries used directly in source code.

**Do not use `api` merely because a library is "important."** `api` has a specific meaning when a project is used as a **Java library** (section 7).

## 4. `compileOnly`: Needed at Compile Time, Not Supplied at Runtime

Typical use cases:

- Servlet API provided by a web server/container in the runtime environment.
- Annotations or compile-time APIs used solely for code generation.
- An interface library that the deployment environment **guarantees** it will provide at runtime.

Example:

```kotlin
dependencies {
    compileOnly("org.projectlombok:lombok:1.18.36")
}
```

The line above lets `javac` recognize the `lombok.Getter` annotation class, but it is **not enough** for Gradle to execute the Lombok processor. You must also add `annotationProcessor` (and for some processors, pay attention to transitive dependencies on the processor path).

**Safety rule:** never place a library actually invoked at runtime into `compileOnly` unless another runtime guarantees to provide it. Otherwise, the application can **compile cleanly** and then throw `ClassNotFoundException` or `NoClassDefFoundError`.

Distinguish *annotation retention*: many annotations are used only at compile time and are unnecessary at runtime. However, not all annotations have `SOURCE` retention: annotations read by frameworks via reflection at runtime (such as certain Jakarta/Spring annotations) may require their library at runtime. Being an annotation does not automatically imply `compileOnly`.

## 5. `runtimeOnly`: Dependencies Required Only When Running

A common example is a logging backend:

```kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.17")
    runtimeOnly("org.slf4j:slf4j-simple:2.0.17")
}
```

Java code compiles against the `Logger` type from **SLF4J API**, without importing types from `slf4j-simple`. At runtime, the SLF4J Simple provider handles actual logging.

Therefore:

- `slf4j-api` belongs to both the main compile **and** runtime classpaths.
- `slf4j-simple` belongs to the **runtime classpath**, and normally does not appear on the compile classpath.
- When deploying the application, ensure the packaging/distribution mechanism actually delivers runtime dependencies to the JVM; **the JAR built by the standard `jar` task does not bundle all dependency JARs inside it by default**.

`runtimeOnly` is also suitable for a JDBC driver when source code uses the `java.sql` API or a framework loads the driver at runtime. If source code directly imports concrete classes from the JDBC driver, `runtimeOnly` alone is insufficient for compilation.

Do not use `runtimeOnly` to "hide" a dependency that Java code directly imports; a compiler error `package ... does not exist` is the expected outcome.

## 6. Tests Have Separate **Compile** and **Runtime** Classpaths

Gradle's Java plugin creates `src/test/java` and `src/test/resources` by convention, along with tasks `compileTestJava`, `processTestResources`, `testClasses`, and `test`.

Example:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

- `junit-jupiter` provides the API needed to **compile tests** (`@Test`, `Assertions`) and the Jupiter engine via appropriate dependencies.
- The launcher is required by Gradle / JUnit Platform when **running tests**, and is generally not referenced in test source code.
- `useJUnitPlatform()` instructs the Gradle `Test` task to use JUnit Platform rather than relying solely on other test frameworks.
- Test runtime needs **main production classes**, test classes, and appropriate runtime dependencies; the test compile classpath needs main classes and test APIs.
- Test libraries **must not leak into production runtime** merely because the project has tests.

### Are `testCompileOnly` and `testAnnotationProcessor` Needed?

Only when **test sources themselves** need compile-time-only types or need a processor to run while compiling tests. For example, if a test class also uses Lombok `@Getter`, declare:

```kotlin
dependencies {
    testCompileOnly("org.projectlombok:lombok:1.18.36")
    testAnnotationProcessor("org.projectlombok:lombok:1.18.36")
}
```

This is a **conditional addition** to a build script with the Java plugin; it is unnecessary if tests only call getters already generated in **main sources**, because the getter bytecode already exists in main classes.

Do not assume main's `compileOnly` dependencies are always "inherited verbatim" onto `testCompileClasspath`, or that main's `annotationProcessor` automatically runs on test sources. Treat main and test as **two source sets with clear boundaries**, adding test declarations only when tests actually need them.

## 7. `api` vs. `implementation` in a Java Library

With the plugin:

```kotlin
plugins {
    `java-library`
}
```

The `api` configuration is added to express **dependencies appearing in the library's public API**. Suppose module `:model` exposes `com.fasterxml.jackson.databind.JsonNode` in a public method:

```java
package demo.model;

import com.fasterxml.jackson.databind.JsonNode;

public interface MessageParser {
    JsonNode parse(String raw);
}
```

If `:model` uses `java-library`, a sensible declaration is:

```kotlin
dependencies {
    api("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}
```

This gives projects consuming `:model` the required Jackson API dependency on the **consumer compile classpath** when compiling code that calls `MessageParser.parse`.

If Jackson is strictly an internal implementation detail and does not appear in the public API, use `implementation`. `implementation` dependencies can still be included in the library's runtime variant, while staying off the **consumer's compile classpath**.

| Scope in library `:model` | Visible to `:model`'s own compiler? | Visible to compiler of project **consuming `:model`**? | Can runtime consumer receive the dependency? |
| --- | --- | --- | --- |
| `api` | Yes | **Yes**, as a public API dependency | Yes, when part of the runtime variant |
| `implementation` | Yes | **Not exposed by default** as API | Typically **yes** via the runtime variant |
| `compileOnly` | Yes | Not by default | **No**, unless provided by another environment |
| `compileOnlyApi` | Yes | Yes on the compile-time API variant | Not automatically provided at runtime |
| `runtimeOnly` | Not used for compile | No | Yes via the appropriate runtime variant |

This is a **generalization** for `java-library` projects using standard Gradle Module Metadata and variant-aware resolution. Final resolution also depends on producer variants, consumer attributes, capabilities, and publishing configuration.

### API Design Rules

- A dependency appearing in public method parameters, return types, generic bounds, public superclasses/interfaces, or public annotations that consumer compilers must see → consider `api` (or `compileOnlyApi` if it is strictly a compile-time contract).
- A dependency used only in private methods or implementation details → `implementation`.
- Dependencies for unit tests only → `testImplementation` or appropriate test scopes.
- Compiler plugins/annotation processors used internally → `annotationProcessor`, not `api`.

`api` does not mean "automatically exporting Java code of all libraries like module path `requires transitive`": Java Modules (JPMS) operate at a different semantic layer and require proper module descriptors and configuration.

## 8. Annotation Processor Path: Why Keep It Separate?

JSR 269 annotation processing lets **the compiler execute processor code** during Java compilation. Processors can generate:

- new Java source files under `build/generated/sources/annotationProcessor/java/main` or another configured Gradle/compiler location;
- metadata such as `META-INF/services/...`;
- helper classes or resources in locations permitted to processors.

Common processors: Lombok, MapStruct Processor, Dagger compiler, AutoService. They are not "libraries called by the application at runtime", even though some annotation types or runtime companion APIs may still be used by the application.

### Two Classpaths to Distinguish

1. **Compile classpath**: the compiler must see types **imported** by source code, e.g., `lombok.Getter`.
2. **Processor path**: the compiler must find and run classes implementing `javax.annotation.processing.Processor` along with processor dependencies.

With Lombok:

```kotlin
dependencies {
    compileOnly("org.projectlombok:lombok:1.18.36")
    annotationProcessor("org.projectlombok:lombok:1.18.36")
}
```

Both lines look similar, yet their **roles differ**. Omitting `compileOnly` can prevent source importing `lombok.Getter` from compiling. Omitting `annotationProcessor` lets compilation recognize the annotation on the compile classpath, while **getter generation** does not happen; call sites to the getter fail with `cannot find symbol`.

Gradle uses a dedicated annotation processor path, avoiding accidental processor discovery on the regular compile classpath. This separation improves compile reproducibility, performance, security, and input fingerprinting.

### Processor Generates Code, Then the Compiler Continues Compiling

```text
src/main/java/demo/Greeter.java
       |
       | compileJava
       |-- main compileClasspath: lombok annotations, slf4j-api...
       |-- annotationProcessor path: lombok processor
       v
Processor inspects annotations → augments AST with getter (Lombok)
       |
       v
compileJava → build/classes/java/main/demo/Greeter.class
       |
       v
run/test reads compiled classes; Lombok processor not needed at runtime
```

Lombok is a special case: it modifies the compiler's AST directly, so it does not necessarily emit a separate generated Java getter file under `generated/sources`. Standard processors such as MapStruct typically **do** generate Java source files, though exact output depends on the processor used.

### Separate Annotation Processors for Tests

`annotationProcessor` applies to **main `JavaCompile`**. `testAnnotationProcessor` applies to **test `JavaCompile`**. If annotations only appear in `src/main/java`, there is no need to run the processor again for tests. If test code uses an annotation requiring a processor, declare the test processor separately.

**Do not equate Java annotation processors with Kotlin compiler plugins or KSP/kapt.** Projects with Kotlin sources have dedicated annotation processing models and plugins (`kapt`, KSP, compiler plugins) depending on the Kotlin Gradle Plugin/version. The `annotationProcessor`/`testAnnotationProcessor` configurations discussed here focus on **Java source sets and `JavaCompile`**.

## 9. Complete Example: Java 17, Gradle Kotlin DSL, Lombok, SLF4J, and JUnit 5

The following example demonstrates **four execution points** in the same project:

- During **main compilation**, sources use `@Getter` and `Logger`.
- The **Lombok** annotation processor runs to generate `getName()`.
- During **main execution**, SLF4J API and Simple provider are on the runtime classpath; the Lombok processor is unnecessary.
- During **test compilation/execution**, JUnit is placed on test classpaths without entering main runtime.

### 9.1. Environment Requirements and Structure

**JDK 17 or newer compatible with the Gradle Wrapper** is required; the Gradle runtime JVM and Java toolchain are two separate concepts. Network connectivity or a populated Gradle cache is needed to download dependencies from Maven Central; coordinate versions in the example are fixed for reproducibility in this lesson.

```text
classpath-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/
    ├── main/java/demo/
    │   ├── Greeter.java
    │   └── Main.java
    └── test/java/demo/
        └── GreeterTest.java
```

If no Wrapper exists yet, create one per official documentation from an existing Gradle installation, or use `gradle` instead of `./gradlew` in a suitable environment. The Wrapper should be committed completely in real repositories.

### 9.2. `settings.gradle.kts`

```kotlin
rootProject.name = "classpath-demo"
```

### 9.3. `build.gradle.kts` — Complete File

```kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    // API library imported directly by main source.
    implementation("org.slf4j:slf4j-api:2.0.17")

    // SLF4J provider needed only at runtime.
    runtimeOnly("org.slf4j:slf4j-simple:2.0.17")

    // Annotation types on main's compile classpath.
    compileOnly("org.projectlombok:lombok:1.18.36")

    // Processor code executed by javac during main compilation.
    annotationProcessor("org.projectlombok:lombok:1.18.36")

    // JUnit API/engine for test compilation and execution.
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")

    // Launcher required by JUnit Platform when running tests.
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}
```

`application` is a **Gradle core plugin**, which also applies the Java plugin and creates the `run` task. Hence `implementation`, `runtimeOnly`, `compileOnly`, `annotationProcessor`, `testImplementation`, and `testRuntimeOnly` exist in this example.

The JDK toolchain is set to Java 17 for the corresponding compile/run tasks via the toolchain mechanism; **it does not determine** which dependency classpaths are used. When running, Gradle still needs a compatible JVM for Gradle itself, and the resolver needs access to Maven Central.

### 9.4. `src/main/java/demo/Greeter.java`

```java
package demo;

import lombok.Getter;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class Greeter {
    private static final Logger LOG =
            LoggerFactory.getLogger(Greeter.class);

    @Getter
    private final String name;

    public Greeter(String name) {
        this.name = name;
        LOG.debug("Created Greeter for {}", name);
    }

    public String sayHello() {
        return "Hello, " + name;
    }
}
```

In this file:

- Importing `org.slf4j.Logger` and `LoggerFactory` requires **SLF4J API on the compile classpath**.
- `@Getter` requires the **Lombok annotation type on the compile classpath**.
- `getName()` **does not appear directly in source**, but is generated by Lombok when `compileJava` runs the Lombok processor.
- `LOG.debug` does not necessarily print with Simple provider's default log level; it illustrates a compile-time logging API paired with a runtime provider.

### 9.5. `src/main/java/demo/Main.java`

```java
package demo;

public final class Main {
    public static void main(String[] args) {
        Greeter greeter = new Greeter("Gradle");

        System.out.println(greeter.sayHello());
        System.out.println("Name: " + greeter.getName());
    }
}
```

Calling `greeter.getName()` is a key check: **if the annotation processor did not actually generate the getter**, `Main.java` fails to compile. It does not depend on Lombok at runtime because the getter bytecode has already been emitted into `Greeter.class`.

### 9.6. `src/test/java/demo/GreeterTest.java`

```java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class GreeterTest {
    @Test
    void greeterUsesGeneratedGetter() {
        Greeter greeter = new Greeter("Gradle");

        assertEquals("Hello, Gradle", greeter.sayHello());
        assertEquals("Gradle", greeter.getName());
    }
}
```

The JUnit API is visible to the test compiler via `testImplementation`. The test file itself **contains no Lombok annotations**, so declaring `testAnnotationProcessor` is unnecessary here; `getName()` already exists in main bytecode.

### 9.7. Run Commands

On Linux/macOS:

```bash
./gradlew clean test --console=plain
./gradlew run --quiet
```

On Windows PowerShell:

```powershell
.\gradlew.bat clean test --console=plain
.\gradlew.bat run --quiet
```

In an environment with default logging settings and compatible dependencies/JDK, the **stdout of the Java `Main` program** is:

```text
Hello, Gradle
Name: Gradle
```

The `LOG.debug` line in `Greeter` normally does not print because SLF4J Simple defaults to INFO level; depending on environment log configuration, additional log lines may appear. Aside from program stdout, the Gradle console may show build notices, deprecation messages, or progress lines. **Do not claim that the entire console is strictly those two lines** on every machine.

With `./gradlew clean test`, Gradle compiles main, processes resources, compiles tests, and runs JUnit per the task graph; passing tests **do not need to print stdout from test code**. To inspect test counts and outcomes, view the report under `build/reports/tests/test/` generated by the default `Test` task.

### 9.8. Experiment: Removing One Dependency at a Time to Understand Classpaths

Practice only in a sample project; do not modify production code arbitrarily.

| Temporarily remove from build script | Observable Effect |
| --- | --- |
| `implementation("org.slf4j:slf4j-api:...")` | `Greeter.java` fails to compile because `Logger`/`LoggerFactory` imports cannot be resolved |
| `runtimeOnly("org.slf4j:slf4j-simple:...")` | Source still compiles; SLF4J lacks a runtime provider and may warn about missing provider, logging does not work as expected |
| `compileOnly("org.projectlombok:lombok:...")` | `lombok.Getter` is absent from the compile classpath; import/annotation compilation error |
| `annotationProcessor("org.projectlombok:lombok:...")` | `@Getter` may be recognized, but `getName()` is not generated, so callers fail with `cannot find symbol` |
| `testImplementation("org.junit.jupiter:junit-jupiter:...")` | Test compiler cannot find `@Test`/`Assertions`, unless another dependency happens to supply them |
| `testRuntimeOnly(...junit-platform-launcher...)` | Depending on Gradle/JUnit version, running tests may warn or fail due to a missing launcher; declare the launcher explicitly per Gradle/JUnit guidance |

Experiments can be affected by transitive dependencies, other classpaths, or the Gradle cache; accurate conclusions require checking the **resolved classpath** rather than relying solely on removing one dependency.

## 10. Decision Table: Where Should a Dependency Be Placed?

| Purpose | Appropriate Scope | Example |
| --- | --- | --- |
| Main source imports it and runtime needs the library | `implementation` | `slf4j-api`, internally used Jackson |
| Java library exposes dependency types in its public API to other projects | `api` under `java-library` | A public API returning `JsonNode` |
| Compiler needs annotations/compile-time stubs, runtime supplied elsewhere or unneeded | `compileOnly` | Lombok annotations, compile-time Servlet API in a container model |
| Runtime needs provider/plugin/driver not imported directly by source | `runtimeOnly` | `slf4j-simple`, JDBC driver loaded by a framework |
| Test source needs JUnit/test helpers | `testImplementation` | JUnit Jupiter, AssertJ |
| Test runtime needs engine/launcher or integration fixture | `testRuntimeOnly` | JUnit Platform Launcher |
| Main Java compiler must run a processor | `annotationProcessor` | Lombok, MapStruct processor |
| Test compiler must run a separate processor | `testAnnotationProcessor` | Lombok in `src/test/java` if tests use annotations |
| Test compiler needs compile-only annotation types | `testCompileOnly` | Lombok annotations in test sources |
| Main public API has compile-time-only types, runtime should not pull them | `compileOnlyApi` under `java-library` | API annotation/compile-time contract when appropriate |

**Key takeaway:** the dependency's name alone is **not enough** to pick a scope. Ask: *which source code needs to see which types, when, and is that class part of a library's public API?*

## 11. A Dependency Can Change Versions Across Different Classpaths

Gradle resolves dependencies per **configuration, variant, and dependency graph**. Consequently, the same module can appear at different versions on `compileClasspath` and `runtimeClasspath` if their graphs or constraints differ.

Conceptual example:

```text
compileClasspath:
    lib-a:1.0 -> util:1.4

runtimeClasspath:
    lib-a:1.0 -> util:1.4
    lib-b:2.0 -> util:2.1

→ Gradle may select util:2.1 at runtime per rules/constraints
```

This is a **conceptual diagram**, not fixed output for every repository. Gradle uses variant-aware resolution, platform constraints, version conflict resolution, capabilities, and other rules; run `dependencyInsight` to learn **why a version was selected** in a specific configuration.

Therefore:

- `implementation("group:artifact:version")` declares a dependency; it **does not mean every classpath always contains that exact version**.
- Code that compiles cleanly yet runs against an incompatible runtime version can hit `NoSuchMethodError` or `NoClassDefFoundError`.
- When investigating, compare both `compileClasspath` **and** `runtimeClasspath`, and sometimes test runtime as well.

### Runtime Variant of a Project Dependency

Suppose module `:app` declares:

```kotlin
dependencies {
    implementation(project(":lib"))
}
```

If `:lib` uses `java-library`, Gradle can pick `:lib`'s **API variant** for `:app`'s compile classpath and its **runtime variant** for `:app`'s runtime classpath. This explains why `:lib`'s internal `implementation` dependencies are **not exposed** to the consumer's compiler yet remain available at runtime.

Using proper project dependencies/variants is far more reliable than pointing directly to `../lib/build/libs/lib.jar`, because Gradle understands dependencies, artifact-producing tasks, and metadata.

## 12. Annotation Processors Must Be Treated as Executable Build-Time Code

A processor is not just a file of annotations for the compiler to read; it is **Java code executed by the compiler during the build**. Therefore:

- Only use processors from trusted sources; verify versions and provenance.
- Pin versions or use version catalogs and dependency locking/verification if high reproducibility is needed.
- Do not pass secrets in compiler args or uncontrolled build logs.
- Do not include processors at runtime by placing them in `implementation` "just to be safe."
- When encountering errors due to a processor being incompatible with the JDK, check the **compiler/toolchain JDK version** and processor version. The JDK running Gradle itself does not necessarily match the compiler toolchain.

In modern `JavaCompile`, the annotation processor path is explicitly provided by Gradle; processors should not be discovered incidentally from `compileClasspath`. When a processor appears in both `compileOnly` and `annotationProcessor` like Lombok, it is because source code needs the annotation types **and** `javac` needs the processor code separately—not because the two scopes overlap.

### `-proc:none` and Compiler Arguments

If a project sets `options.compilerArgs.add("-proc:none")`, the Java compiler **disables annotation processing**, even when processor dependencies exist. If a build manually configures custom `-processorpath` or `-processor` flags, check for conflicts with Gradle's generated configuration.

To diagnose processing rounds and activated processors, you can temporarily add compiler flags:

```kotlin
import org.gradle.api.tasks.compile.JavaCompile

tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf("-XprintRounds", "-XprintProcessorInfo")
    )
}
```

This is a **diagnostic snippet** for JDK compilers supporting those flags, not something to leave permanently. Log output varies by `javac` version, and processors may generate code without emitting separate source files, as with Lombok.

## 13. Gradle CLI Tools to Inspect the Right Classpath

From the root of an example project with the Java plugin/Wrapper:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testCompileClasspath
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencies --configuration annotationProcessor
./gradlew dependencies --configuration testAnnotationProcessor
```

To inspect classpaths in subproject `:app`, include the project path:

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencies --configuration annotationProcessor
```

These commands show the **dependency graph per configuration**, typically listing modules/variants and selected versions. They **do not list all individual `.class` files** inside each JAR. If `testAnnotationProcessor` has no declarations, its output may be empty.

### Finding Why a Module Was Pulled In

```bash
./gradlew dependencyInsight \
    --configuration runtimeClasspath \
    --dependency slf4j-api
```

PowerShell:

```powershell
.\gradlew.bat dependencyInsight --configuration runtimeClasspath --dependency slf4j-api
```

`dependencyInsight` focuses on **one dependency** within **one configuration**, showing paths to the module and version selection reasons. Substitute `compileClasspath`, `testRuntimeClasspath`, or another configuration as needed.

When both compile and runtime face conflicts, **do not look only at direct requests**. Inspect the **selected** version after resolution, platform constraints, BOMs, transitive dependencies, exclusions, and variant selection.

### Other Useful Commands

```bash
./gradlew compileJava --info
./gradlew compileTestJava --info
./gradlew test --info
./gradlew run --info
```

`--info` helps inspect task execution, compiler options, caching, and test behavior. Logs do not always print the entire command-line classpath; for deeper inspection, use a Gradle build scan where security policies permit, or write diagnostic tooling that reads `configurations.named("...")` via the proper API.

**Do not try to call `configurations.implementation.get().resolve()` to print dependencies**: `implementation` is a declaration scope and in modern Gradle versions is not designed to be resolved directly. Use *resolvable configurations* such as `compileClasspath`/`runtimeClasspath`.

## 14. Common Errors and How to Identify the Right Scope

| Symptom | Classpath to Investigate | Likely Cause | Evidence-Based Fix |
| --- | --- | --- | --- |
| `package org.slf4j does not exist` in `compileJava` | `compileClasspath` | Missing `implementation` or missing variant | Declare the library needed by main source and verify resolution |
| `cannot find symbol: getName()` with `@Getter` | `annotationProcessor` and `compileClasspath` | Lombok processor did not run, missing path, or compiler mismatch | Check `compileOnly`, `annotationProcessor`, `-proc:none`, and JDK together |
| `package org.junit.jupiter.api does not exist` | `testCompileClasspath` | Missing `testImplementation` | Declare JUnit in the test scope |
| `ClassNotFoundException` at runtime | `runtimeClasspath` | Class only in `compileOnly` or omitted during packaging | Declare `implementation`/`runtimeOnly` per source usage; inspect distribution |
| `NoClassDefFoundError` at runtime | `runtimeClasspath` | Missing transitive dependency or binary-incompatible class | Compare compile/runtime graphs, check packaging and selected variants |
| `NoSuchMethodError` | Often compare compile and runtime | Runtime uses an incompatible library version | Run `dependencyInsight` on each configuration; fix constraints/versions |
| SLF4J warns no provider found | `runtimeClasspath` | `slf4j-api` present without a provider, or provider version mismatch | Add a matching runtime provider; avoid multiple providers |
| JUnit cannot find test engine/launcher | `testRuntimeClasspath` | Missing JUnit Platform launcher/engine or version mismatch | Add runtime dependency and `useJUnitPlatform()` |
| Main code compiles, test code using Lombok fails | `testCompileClasspath`, `testAnnotationProcessor` | Test sources need their own annotations/processor | Declare `testCompileOnly` + `testAnnotationProcessor` when needed |
| Consumer project cannot compile library's public API | Consumer `compileClasspath` | `:lib` dependency declared `implementation` despite public API usage | With `java-library`, use `api` / appropriate public API scope |
| Dependency is in `annotationProcessor` but app imports fail | Main `compileClasspath` | Processor path is not the compile classpath | Add required annotation API / compile-only dependency |
| Source imports JDBC driver class directly with only `runtimeOnly` | Main `compileClasspath` | Runtime-only scope does not expose types to the compiler | Use `implementation` if source genuinely uses the driver API |
| `dependencies` shows a different version than declared | Specific configuration | Conflict resolution, constraints, platforms, transitivity | Run `dependencyInsight`; inspect BOMs and variant attributes |
| Running JAR with `java -jar` fails with missing libraries | Distribution/classpath | Default Java plugin JAR does not embed dependencies | Use distribution / Application plugin / proper classpath or dedicated packaging |

**Note when debugging exceptions:** `ClassNotFoundException` and `NoClassDefFoundError` are not identical. The first typically occurs when a classloader attempts to load a class by name and cannot find it; the second can occur when a class definition is missing or initialization failed when the JVM tries to link/use it. Both call for checking the runtime classpath, though they can also involve the module system, shaded JARs, or other initialization errors.

## 15. Distinguishing Dependency Classpaths from Other "Paths"

| Concept | Purpose | Is it the application's classpath? |
| --- | --- | --- |
| **Gradle Wrapper distribution** | Specifies the Gradle version running the build | No |
| **Gradle Daemon JVM** | JVM executing the Gradle build engine/plugins | No |
| **Java toolchain** | Selects compiler/JDK/runtime tools for tasks | No |
| **Build script/plugin classpath** | Classpath for loading and running plugins/build logic | Not the main/test classpath |
| **Main compile/runtime classpath** | Dependencies for application code | Yes |
| **Test compile/runtime classpath** | Dependencies for test code and test engine | Yes, scoped to testing |
| **Annotation processor path** | Where the compiler looks for processor code | Not the runtime classpath |
| **JPMS module path** | Where the Java module system locates modules | Differs from traditional classpath; Gradle can configure it for modular builds |

This explains why adding a dependency to `buildscript { dependencies { classpath(...) } }` **does not** let code in `src/main/java` import that class. Build logic and the application live in **two separate classloading worlds**.

Similarly, a Gradle plugin running in the Daemon may need libraries on the plugin/buildscript classpath, whereas `compileJava` uses the Java toolchain/JDK and dependencies declared for the source set. Do not fix `cannot find symbol` errors in application source by adding artifacts to `buildscript` dependencies.

## 16. Practical Rules to Avoid Classpath Errors

1. **Declare according to where it is actually used:** main code → `implementation`/main scopes; tests → `testImplementation`; annotation processing → `annotationProcessor`.
2. **Use `api` selectively** with `java-library` when dependencies appear in public contracts, avoiding needlessly widening every consumer's compile classpath.
3. **Separate annotation APIs from processors** when required, like Lombok's `compileOnly` + `annotationProcessor` pair.
4. **Do not put `runtimeOnly` in `implementation` just for convenience** when source code does not need it; a smaller compile classpath prevents accidental dependencies.
5. **Do not put JUnit in the production main scope** if only tests use it. This reduces runtime size and avoids unwanted side effects.
6. **Pin versions and resolve conflicts intentionally** using constraints, platforms/BOMs, or version catalogs; verify the actual resolved graph.
7. **Protect reproducibility:** use the Gradle Wrapper, dependency locking/verification, and CI tests if required, rather than relying on "my machine already downloaded this JAR."
8. **Remember packaging:** `compileJava`, `run`, and `java -jar` deliver dependencies differently. Test the actual distribution, not only `./gradlew test`.
9. **Diagnose the right configuration:** compile error → `compileClasspath`; runtime error → `runtimeClasspath`; test compile/run error → test classpaths; code generation error → processor path.
10. **Do not rely on dependency order in the DSL** to dictate versions or classloader order. Gradle's resolver/variants and the Java runtime classloader follow their own rules.

## 17. Self-Check Questions

**Question 1.** Why doesn't `runtimeOnly("some-driver")` allow Java source to import `com.vendor.Driver` directly?

**Answer:** `runtimeOnly` does not place that library onto the **main compile classpath**. If source code references types from the driver directly, an appropriate compile-time dependency (usually `implementation`) is needed; if a framework only loads the driver dynamically at runtime, `runtimeOnly` may suffice.

**Question 2.** With Lombok, is declaring only `compileOnly("org.projectlombok:lombok:...")` enough?

**Answer:** Not yet. It lets the compiler see the annotation types, but the processor must also be on `annotationProcessor`. Compatible compiler/JDK and annotation processing settings are also required.

**Question 3.** Why should JUnit be declared in `testImplementation` instead of `implementation`?

**Answer:** JUnit is for compiling and running tests, not for the application's production API or runtime. Test classpaths are designed to include test dependencies.

**Question 4.** When `:lib` returns `JsonNode` in a public method, the consuming project fails with missing Jackson. In `:lib`, which scope should you check?

**Answer:** If `:lib` uses `java-library`, check whether Jackson was declared as `implementation` instead of `api` despite appearing in the public API.

**Question 5.** Do `compileClasspath` and `runtimeClasspath` of the same project always contain the exact same JARs and versions?

**Answer:** No. `compileOnly`, `runtimeOnly`, API/runtime variants, and transitive version resolution can produce different dependency sets or versions.

**Question 6.** Main sources use Lombok and tests only call the generated getters; is `testAnnotationProcessor` always required?

**Answer:** No. Getters are already in main bytecode after `compileJava`. A test processor is only needed when **test sources** themselves use annotations requiring processing during `compileTestJava`.

**Question 7.** Does `./gradlew dependencies --configuration runtimeClasspath` replace `./gradlew dependencies --configuration annotationProcessor` when diagnosing MapStruct processor issues?

**Answer:** No. The processor path is separate from the main runtime classpath. Check `annotationProcessor` and `compileClasspath` (for annotation APIs) to trace the path.

**Question 8.** The build runs on JDK 21, while the Java toolchain is 17. Does that mean the classpath only contains dependencies supporting Java 17?

**Answer:** Not automatically. The toolchain chooses the compiler/JDK, whereas dependencies resolve according to metadata and attributes. You still need to verify bytecode/API compatibility and variant selection; Gradle does not guarantee a selected library won't require newer Java purely because the toolchain is set to 17.

**Question 9.** `java -jar build/libs/my-app.jar` cannot find SLF4J, yet `./gradlew run` works. Does this prove `implementation` is wrong?

**Answer:** Not necessarily. The Application plugin's `run` task provides the runtime classpath, whereas the Java plugin's default JAR normally does not package dependencies. Check the manifest, distribution, or packaging before changing scopes.

**Question 10.** A library resolves to 2.x at runtime but 1.x at compile time. What command should you run?

**Answer:** `dependencyInsight --configuration runtimeClasspath --dependency <name>` and the same for `compileClasspath`, then inspect transitive paths/constraints and variant selection.

## 18. Official References

- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/declaring_configurations.html): declaration/resolution roles, configurations, and source sets.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): Java plugin dependency configurations, `compileJava`, `compileTestJava`, and test/runtime classpaths.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api` vs. `implementation`, public APIs, and consumer variants.
- [Gradle — Variant-Aware Resolution](https://docs.gradle.org/current/userguide/variant_aware_resolution.html): API/runtime variant selection and attributes.
- [Gradle — Dependency Insight](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): inspecting trees and version selection reasons.
- [Gradle — Annotation Processing](https://docs.gradle.org/current/userguide/java_plugin.html#sec:java_compile_avoidance): separating the processor path from the compile classpath.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, application main class, and distributions.
- [JUnit 5 — Running Tests: Gradle](https://junit.org/junit5/docs/current/user-guide/#running-tests-build-gradle): test engine, JUnit Platform, and launcher.
- [Project Lombok — Gradle Setup](https://projectlombok.org/setup/gradle): `compileOnly`/`annotationProcessor` and separate Lombok setup for tests when needed.
