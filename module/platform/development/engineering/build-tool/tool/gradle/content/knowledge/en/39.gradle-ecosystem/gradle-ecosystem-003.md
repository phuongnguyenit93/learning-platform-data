# Spring Boot Plugin: `bootRun`, `bootJar`, and Boundaries with the Java Plugin in Gradle

## 1. Objectives and Overview

In a Java project using Gradle, `org.springframework.boot` **does not replace** the `java` plugin. The Gradle Java plugin provides the model for compiling Java, running unit tests, creating a `jar`, and organizing source sets. The Spring Boot plugin detects when the Java plugin is applied and configures additional tasks required for a Spring Boot application: **`bootRun`** to run the application on the runtime classpath, **`bootJar`** to create an executable JAR, and conventions for development and deployment.

This lesson focuses on the following questions:
- Which tasks are created by the Java plugin, and which by the Spring Boot plugin?
- Why does `./gradlew bootRun` **not need** `bootJar` and not create an executable archive?
- Why does `./gradlew bootJar` produce a file runnable with `java -jar` without starting a process?
- Why does the same project have both `jar` (plain) and `bootJar` (executable), and when is each used?
- How do `application`, `java-library`, `war`, and `io.spring.dependency-management` integrate with the Boot plugin?
- Why should the Spring Boot plugin not be applied to every library module?
- How to verify everything with Java 17, Kotlin/Groovy DSL, JUnit, HTTP requests, task graphs, and CI.

Examples are pinned to **Spring Boot 4.1.0** and Java 17 so learners have a consistent reference. According to Spring Boot 4.x documentation, the plugin supports Gradle **8.x from 8.14 onward** or **9.x**; Java 17 is the minimum baseline. When practicing, choose a Gradle Wrapper and dependencies compatible with the exact Spring Boot version approved by your project. Do not treat a plugin version in a lesson as a claim that it is the latest version at all times.

## 2. Comparing Key Tasks

| Task | Creating or Configuring Plugin | Function | Result |
| --- | --- | --- | --- |
| `compileJava` | Gradle `java` | Compiles Java sources of the `main` source set. | Class files under `build/classes/java/main`. |
| `processResources` | Gradle `java` | Copies resources from `src/main/resources`. | `build/resources/main`. |
| `classes` | Gradle `java` | Lifecycle task aggregating compile/resources. | Outputs from dependent tasks. |
| `compileTestJava` | Gradle `java` | Compiles tests. | Test classes. |
| `test` | Gradle `java` | Runs configured JUnit/TestNG tests. | Test results and reports. |
| `jar` | Gradle `java` | Creates a plain JAR from main classes/resources. | Usually `...-plain.jar` when Boot plugin adjusts the classifier. |
| `bootRun` | Spring Boot + Java plugin | Runs the app's main class using `BootRun`/`JavaExec`. | Running Java process; no archive needed. |
| `bootJar` | Spring Boot + Java plugin | Creates an executable JAR with Boot loader/nested dependencies. | Usually `...jar` with no classifier. |
| `bootTestRun` | Spring Boot + Java plugin | Runs a main class belonging to the test source set. | Test-classpath application launch; does not replace `test`. |
| `assemble` | Gradle Java lifecycle; Boot wires dependency | Aggregates artifacts. | Includes Boot archive when `bootJar` is configured. |
| `build` | Gradle Java lifecycle | `assemble` + `check`/tests. | Artifacts and verification results. |
| `bootWar` | Spring Boot + Gradle `war` | Creates an executable WAR. | `.war` in Boot archive format. |
| `bootBuildImage` | Spring Boot + Java plugin | Builds an OCI image via Buildpacks. | Image; requires container/buildpack prerequisites. |
| `run` | Gradle `application` | Runs the main class under `JavaExec`. | Distinct from Boot-specific `bootRun`. |

Output names can be customized with `archiveBaseName`, `archiveVersion`, and `archiveClassifier`. If you apply only the Boot plugin **without the Java plugin**, do not assume tasks depending on the `main` source set such as `bootJar` exist.

### 2.1. Relationship Diagram

```text
Gradle Java plugin
   |
   +--> sourceSets.main/test
   +--> compileJava --> classes ------> jar (plain)
   |                          |
   |                          +--------> bootJar (Boot executable)
   |                                      |
   +--> assemble -------------------------+
   +--> test --> check
   +--> build (depends on assemble and check)

Spring Boot plugin reacts when Java plugin is present:
   +--> bootRun (main runtimeClasspath + JavaExec)
   +--> bootTestRun (test runtimeClasspath)
   +--> bootJar (BOOT-INF/classes + BOOT-INF/lib)
   +--> bootBuildImage (Buildpacks)
   +--> Boot-specific configurations/conventions
```

This is a conceptual diagram, not the full output of Gradle `--dry-run`. Gradle may include `processResources`, `resolveMainClassName`, tasks from annotation processors/other plugins, and task avoidance outcomes.

## 3. How the Spring Boot Plugin Reacts to Other Plugins

### 3.1. Boot Plugin Alone

```kotlin
plugins {
    id("org.springframework.boot") version "4.1.0"
}
```

The Spring Boot plugin has little effect without a compatible Java/JVM plugin. It **does not create a full Java compilation model on its own**. According to Spring Boot documentation, `bootJar` is automatically registered when the Gradle `java` plugin is present because the task needs the `main` source set, compiled outputs, and runtime classpath.

### 3.2. Boot Combined with the Java Plugin

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.1.0"
}
```

When the Gradle Java plugin is present, Boot:
1. Creates the `BootJar` task `bootJar` to package an executable archive.
2. Wires `bootJar` into the `assemble` lifecycle.
3. Configures the ordinary `jar` with the conventional `plain` classifier.
4. Registers the `BootRun` task `bootRun` using the `main` source set.
5. Registers `bootTestRun` using the `test` source set.
6. Adds `bootBuildImage` and related configurations `bootArchives`, `developmentOnly`, `testAndDevelopmentOnly`, and production runtime.
7. Provides conventions for `JavaCompile`, such as UTF-8 when no encoding is set and compiler `-parameters`.
8. Integrates with other plugins when they are applied.

**The Java plugin remains responsible** for `compileJava`, `test`, and ordinary `jar`. Spring Boot does not have a "Spring Java compiler" replacing `javac`.

### 3.3. Boot Combined with the `war` Plugin

When `war` is present, Boot creates `bootWar` and adjusts the ordinary `war` classifier to `plain`. A WAR can run under the Boot launcher or be deployed to an external container if configured properly, though Servlet API/container compatibility and `providedRuntime` must be checked.

### 3.4. Boot Combined with the `application` Plugin

Gradle `application` creates `run`, distributions, and `application.mainClass`. The Boot plugin can use that main class configuration and create Boot-specific distributions/start scripts. **`run` and `bootRun` are two distinct tasks**: both can launch Java, but `BootRun` applies Spring Boot runtime/startup conventions.

### 3.5. Boot and Dependency Management

Applying only `org.springframework.boot` **does not guarantee that every versionless dependency can resolve**. There are two paths:
- Native Gradle `platform("org.springframework.boot:spring-boot-dependencies:<version>")`.
- Apply `io.spring.dependency-management`, in which case the Boot plugin automatically imports the `spring-boot-dependencies` BOM matching the Spring Boot version.

Choose one mechanism explicitly and use it consistently. Do not silently mix different version constraints from multiple BOMs/plugins.

## 4. Lab: Spring Boot 4.1.0, Java 17, and Kotlin DSL

The lab builds a small HTTP application:
- `GET /hello` returns `Hello, Gradle!`.
- `GET /hello?name=Java%2017` returns `Hello, Java 17!`.
- A Java formatter with `main` uses the standard library to run standalone via `javac`/`java` and confirm exact stdout.
- A JUnit Jupiter test checks pure Java logic.
- Run the app via `bootRun` or executable `bootJar` + `java -jar` to compare results.

### 4.1. Prerequisites and Project Structure

Use JDK 17 and a Gradle Wrapper 8.14+ or 9.x compatible with the Boot plugin. Maven Central or approved mirrors are needed to download Spring Boot dependencies and the plugin. Port 18080 must be free.

```text
boot-gradle-lab/
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    ├── main/java/demo/boot/
    │   ├── DemoApplication.java
    │   ├── HelloController.java
    │   └── HelloFormatter.java
    └── test/java/demo/boot/
        └── HelloFormatterTest.java
```

Wrapper files must be generated and committed from a trusted Gradle installation, not fetched from arbitrary URLs. If upgrading the Wrapper, verify Gradle/Boot/Java version compatibility and consider `distributionSha256Sum` after verifying the official checksum.

### 4.2. `settings.gradle.kts`

```kotlin
rootProject.name = "boot-gradle-lab"
```

Plugin repositories typically include the Gradle Plugin Portal by default. If an organization uses a mirror, configure `pluginManagement.repositories` in Settings; `repositories { mavenCentral() }` in the build script is where Java dependencies are fetched, **not** the Gradle plugin repository.

### 4.3. Complete `build.gradle.kts`

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.1.0"
}

group = "demo.boot"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    // Native Gradle BOM: manages versions of runtime dependencies.
    implementation(
        platform("org.springframework.boot:spring-boot-dependencies:4.1.0")
    )

    // JUnit also needs managed versions on test configurations.
    testImplementation(
        platform("org.springframework.boot:spring-boot-dependencies:4.1.0")
    )

    implementation("org.springframework.boot:spring-boot-starter-webmvc")

    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

springBoot {
    mainClass.set("demo.boot.DemoApplication")
}

tasks.test {
    useJUnitPlatform()
}
```

**DSL breakdown:**
- `plugins { java }` creates source sets/classes/test/JAR model.
- `id("org.springframework.boot")` creates `BootRun`/`BootJar` conventions when the Java plugin is present.
- `group`/`version` determine archive names and Maven coordinates when publishing.
- Java toolchain 17 selects the compiler/launcher for Gradle Java tasks; the Gradle Daemon JVM can be another supported JDK.
- Native BOM supplies versions for `spring-boot-starter-webmvc`, JUnit, and related dependencies. `platform` is Gradle's dependency constraint mechanism; it does not require applying `io.spring.dependency-management`.
- `springBoot.mainClass` explicitly specifies the Java main class to avoid discovery ambiguity.
- `useJUnitPlatform()` is needed for the Gradle `Test` task to run JUnit Jupiter tests.
- `spring-boot-starter-webmvc` is the Spring MVC/embedded web server starter appropriate for Boot 4.x. In older Boot releases, `spring-boot-starter-web` was more common; do not copy starter names from guides for other versions while skipping migration notes.

### 4.4. `src/main/java/demo/boot/DemoApplication.java`

```java
package demo.boot;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class DemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(DemoApplication.class, args);
    }
}
```

`@SpringBootApplication` brings in Spring configuration, component scanning, and auto-configuration. Place `HelloController` in the same `demo.boot` package so component scan sees the controller.

### 4.5. `src/main/java/demo/boot/HelloFormatter.java`

```java
package demo.boot;

import java.util.Objects;

public final class HelloFormatter {
    private HelloFormatter() {
    }

    public static String format(String name) {
        return "Hello, " + Objects.requireNonNull(name).strip() + "!";
    }

    public static void main(String[] args) {
        System.out.println(format(" Gradle "));
    }
}
```

This is **standalone Java standard-library code**. On JDK 17:

```bash
mkdir -p manual-out
javac --release 17 -d manual-out \
  src/main/java/demo/boot/HelloFormatter.java
java -cp manual-out demo.boot.HelloFormatter
```

**Exact** stdout:

```text
Hello, Gradle!
```

This command only compiles the Java helper; **it does not compile the Spring Boot app** because `DemoApplication.java` needs Spring dependencies. Clearly distinguish standalone `javac` validation from Gradle `JavaCompile` (configured with the full classpath).

### 4.6. `src/main/java/demo/boot/HelloController.java`

```java
package demo.boot;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class HelloController {
    @GetMapping("/hello")
    public String hello(
        @RequestParam(name = "name", defaultValue = "Gradle")
        String name
    ) {
        return HelloFormatter.format(name);
    }
}
```

`@RestController` returns the response body. `@GetMapping` defines the HTTP GET path. `@RequestParam` reads query param `name` with default `Gradle`. The string returned from the controller comes directly from the formatter; Spring Boot may add HTTP headers and startup logs, but the HTTP body stays unchanged for fixed inputs.

### 4.7. `src/test/java/demo/boot/HelloFormatterTest.java`

```java
package demo.boot;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

public class HelloFormatterTest {
    @Test
    void trimsSpaces() {
        assertEquals(
            "Hello, Gradle!",
            HelloFormatter.format(" Gradle ")
        );
    }

    @Test
    void acceptsJavaName() {
        assertEquals(
            "Hello, Java 17!",
            HelloFormatter.format("Java 17")
        );
    }
}
```

This test does not initialize a Spring `ApplicationContext`, so it is fast. For production REST APIs, add integration tests if servlet routing/security/serialization need verification. `bootRun` starting the server successfully **does not replace** `./gradlew test`.

## 5. Running `bootRun` and Testing HTTP

First terminal:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew clean test
./gradlew bootRun --args='--server.port=18080'
```

The `bootRun` task uses the compiled runtime classpath; it does not need `bootJar` to run beforehand. Because the application is a web server, `bootRun` **holds the terminal** until you stop the process (Ctrl+C). That is expected behavior.

Second terminal:

```bash
curl -fsS "http://localhost:18080/hello"
curl -fsS "http://localhost:18080/hello?name=Java%2017"
```

**HTTP response body of each request**:

```text
Hello, Gradle!
Hello, Java 17!
```

This is not the entire stdout of `bootRun`: Spring Boot may print a banner, startup logs, port, profile, and framework messages. `curl` does not append a newline if the response body has none, so running two commands back-to-back can print both bodies on the same terminal line; in Bash you can append `; printf '\n'` after each command for readability.

PowerShell:

```powershell
.\gradlew.bat bootRun --args="--server.port=18080"
```

Second terminal:

```powershell
(Invoke-WebRequest -Uri "http://localhost:18080/hello").Content
```

Expected body: `Hello, Gradle!`. If port 18080 is already occupied by another process, Spring Boot startup can fail; use another `--server.port` or stop the previous process.

## 6. `BootRun` Is `JavaExec`: Main Class, Args, JVM Options

### 6.1. Mechanism

`BootRun` is a subclass of Gradle `JavaExec`. It runs the main class from the **main source set runtime classpath** (`build/classes`, `build/resources`, and runtime dependencies), allowing you to pass:
- Task `--args`/`args(...)` for **application program arguments**.
- `jvmArgs(...)` for JVM options such as heap.
- `systemProperty(...)` for application Java system properties.
- `environment(...)` for child Java process environment variables.
- `mainClass` and Java launcher to override the default main.
- `workingDir`, `standardInput` when appropriate.

Do not equate `-Pprofile=dev` with `--spring.profiles.active=dev`. `-P` is a **Gradle project property**; the Spring application does not automatically receive it.

### 6.2. Passing Spring Boot CLI Args

```bash
./gradlew bootRun \
  --args='--server.port=18080 --spring.profiles.active=dev'
```

`--server.port` and `--spring.profiles.active` are Spring application properties. They reach the application via `main(String[] args)`. When packaging `bootJar`, the version/profile is not "remembered" from the previous `bootRun` invocation.

### 6.3. Passing a System Property via a Gradle Property

**Supplemental** Kotlin DSL snippet (assumes `org.springframework.boot`/`java` already applied):

```kotlin
import org.springframework.boot.gradle.tasks.run.BootRun

tasks.named<BootRun>("bootRun") {
    systemProperty(
        "demo.mode",
        providers.gradleProperty("demoMode").orElse("dev").get()
    )
}
```

Run:

```bash
./gradlew bootRun -PdemoMode=ci
```

Then the Java application JVM has `System.getProperty("demo.mode") == "ci"`. The lab's HTTP controller does not read this property, so **do not claim the HTTP output will change**. To use the property in the Spring context, matching application configuration is required.

### 6.4. JVM Options Differ from Daemon Options

```kotlin
tasks.named<BootRun>("bootRun") {
    jvmArgs("-Xms128m", "-Xmx512m")
}
```

This configuration applies to the **`bootRun` Java process**, not automatically to the Gradle daemon. In production containers, memory policies must be designed around workload and cgroups; the numbers in the snippet are purely illustrative.

### 6.5. `BootRun` Has `optimizedLaunch`

`BootRun` has an `optimizedLaunch` property to optimize startup during development. It can be disabled when debugging behavior:

```kotlin
import org.springframework.boot.gradle.tasks.run.BootRun

tasks.named<BootRun>("bootRun") {
    optimizedLaunch.set(false)
}
```

Do not assume turning it off is always faster or more accurate; only change it for diagnostic reasons. With DevTools, Gradle `developmentOnly` typically holds `spring-boot-devtools` for restart/reload; compiled classes still need to change for DevTools to detect updates.

## 7. `bootJar`: Executable JAR Independent of the Run Task

### 7.1. Building the Archive

Stop `bootRun`, then:

```bash
./gradlew clean bootJar
```

With root name `boot-gradle-lab` and project version `1.0.0`, the default output is:

```text
build/libs/boot-gradle-lab-1.0.0.jar
```

`bootJar` automatically depends on the necessary outputs from the Java plugin, but **does not start the server**. It only creates the archive file.

### 7.2. Running the Executable JAR Correctly

```bash
java -jar build/libs/boot-gradle-lab-1.0.0.jar \
  --server.port=18080
```

Second terminal:

```bash
curl -fsS "http://localhost:18080/hello"
```

HTTP body:

```text
Hello, Gradle!
```

This is a **smoke test of the packaged artifact**, important because it tests classpath layout and nested dependency loading closer to deployment than `bootRun`. The Java runtime used for `java -jar` must be compatible with the bytecode and Spring Boot runtime; `java.toolchain` in Gradle does not change the `java` binary in your shell `PATH`.

### 7.3. Contents of an Executable Boot JAR

```text
boot-gradle-lab-1.0.0.jar
├── META-INF/MANIFEST.MF
├── org/springframework/boot/loader/...
└── BOOT-INF/
    ├── classes/
    │   ├── demo/boot/DemoApplication.class
    │   ├── demo/boot/HelloController.class
    │   └── demo/boot/HelloFormatter.class
    ├── lib/
    │   ├── spring-boot-*.jar
    │   ├── spring-webmvc-*.jar
    │   └── ...
    └── ...
```

This is a conceptual layout, not a complete list of runtime dependencies. `BOOT-INF/classes` holds compiled main source outputs; `BOOT-INF/lib` holds nested JAR dependencies. The Boot loader handles nested archive classpaths when `java -jar` is invoked.

Inspect contents:

```bash
jar tf build/libs/boot-gradle-lab-1.0.0.jar
unzip -p build/libs/boot-gradle-lab-1.0.0.jar META-INF/MANIFEST.MF
```

`jar` comes with the JDK; `unzip` may need separate installation on some OSes. A Boot executable manifest typically defines a launcher `Main-Class` and application `Start-Class` (`demo.boot.DemoApplication`). Do not hardcode Boot loader class names across Spring Boot major versions without a specific reason.

### 7.4. Why `java -cp BootJar` Is Not the Same as `java -jar`

When running:

```bash
java -cp build/libs/boot-gradle-lab-1.0.0.jar \
  demo.boot.DemoApplication
```

The standard JVM classpath **does not treat `BOOT-INF/classes` as a JAR root** and does not resolve nested libraries via the Boot loader. Therefore this invocation can fail, even though `java -jar` on the same file works fine. This is a Spring Boot executable format, not a "plain library JAR".

## 8. Plain JAR from the Java Plugin: Why Does `-plain.jar` Still Appear?

### 8.1. Two Output Tasks with Different Purposes

```bash
./gradlew jar bootJar
```

Expected with the lab defaults:

```text
build/libs/boot-gradle-lab-1.0.0-plain.jar
build/libs/boot-gradle-lab-1.0.0.jar
```

`jar` packages classes/resources per the Gradle Java plugin. `bootJar` packages an executable Boot JAR with loader + runtime dependencies. The Spring Boot 4.x plugin assigns the `plain` classifier to `jar` by default so the two archives do not overwrite each other's paths.

**`jar` is not removed.** Some older Spring Boot documentation describes `jar` as disabled, but do not apply that conclusion to version 4.1 studied here.

### 8.2. Why Plain JARs Usually Do Not Run with `java -jar`

```bash
java -jar build/libs/boot-gradle-lab-1.0.0-plain.jar
```

This typically fails due to missing executable manifest or runtime dependencies (depending on the project), not a bug in the Gradle Java plugin. A plain JAR is suitable as a classpath artifact/library, whereas an executable JAR is for deployment. Even if the Java plugin configures a `Main-Class` on the plain JAR without dependencies, it is still not equivalent to the nested Boot archive.

### 8.3. Changing Classifiers When Needed

Kotlin DSL snippet:

```kotlin
import org.springframework.boot.gradle.tasks.bundling.BootJar

tasks.named<BootJar>("bootJar") {
    archiveClassifier.set("boot")
}
tasks.named<Jar>("jar") {
    archiveClassifier.set("")
}
```

Then the Boot JAR is typically `...-boot.jar` and the ordinary Java JAR is `....jar`. Only change this when CI/artifact registry/distribution contracts require it, and update paths/scripts/Dockerfiles at the same time.

Groovy snippet:

```groovy
tasks.named('bootJar') {
    archiveClassifier = 'boot'
}
tasks.named('jar') {
    archiveClassifier = ''
}
```

### 8.4. Be Careful When Disabling `jar`

```kotlin
tasks.named<Jar>("jar") {
    enabled = false
}
```

This can be appropriate for an application project needing only the Boot executable, but `jar` may be used by Java component publications, other plugins, native-image integration, or multi-project dependency variants. Spring Boot docs note not to disable `jar` in certain native-image scenarios. **Do not disable every ordinary JAR just because you see two artifacts.**

## 9. Boundaries of `java`, `java-library`, `application`, and Boot Plugins

### 9.1. What Does the Java Plugin Do?

`java`:
- Defines `main` and `test` source sets.
- Configures `compileJava`, `compileTestJava`, `processResources`.
- Creates `jar`, `javadoc`, `test`, and lifecycles `assemble`, `check`, `build`.
- Provides `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`.

Without the Java plugin/source model, the Spring Boot plugin cannot automatically discover compiled Java application classes and dependencies in this way.

### 9.2. How Does the Java Library Plugin Differ?

`java-library` applies the Java plugin and adds `api`/`implementation` variant separation for a **library**. A domain library can be called by Spring Boot, yet it **is not a Spring Boot application**. Do not apply the Boot plugin just to compile Java code in a library.

### 9.3. What Does the `application` Plugin Do?

`application` adds `run`, startup scripts, and distributions; `application.mainClass` is the main-class contract. When integrating with Boot, Spring Boot can use that main class as a convention for `BootRun`/`BootJar` and add Boot-aware distributions. However:
- `application:run` is Gradle `JavaExec`.
- `bootRun` is Spring Boot `BootRun`.
- `BootRun` has Boot-specific `optimizedLaunch` and classpath/dev conventions.
- You do not need to apply `application` just to get `BootRun`.

### 9.4. `bootWar` and `bootBuildImage` Differ from `bootJar`

`bootWar` requires the `war` plugin and a servlet packaging contract. `bootBuildImage` uses Cloud Native Buildpacks/container runtime to build an OCI image. `bootJar` builds an executable archive and **does not automatically create a Docker image**. A `java -jar` deployment and an OCI image deployment may use different artifacts, and the build pipeline must verify them explicitly.

## 10. Dependency Management and Spring Boot BOM

### 10.1. Why a Plugin ID Differs from Dependency Version Constraints

`org.springframework.boot` is a **Gradle plugin**, resolved via `plugins {}`/plugin repositories. `spring-boot-dependencies` is a **Maven BOM**, used during Java dependency resolution. Applying the plugin does not automatically add the BOM to all configurations unless you choose a dependency management mechanism.

### 10.2. Native Gradle BOM Approach

In the lab:

```kotlin
dependencies {
    implementation(platform(
        "org.springframework.boot:spring-boot-dependencies:4.1.0"
    ))
    testImplementation(platform(
        "org.springframework.boot:spring-boot-dependencies:4.1.0"
    ))
}
```

`platform` introduces dependency version constraints to the configuration and inheriting configurations. You can then declare `implementation("org.springframework.boot:spring-boot-starter-webmvc")` without specifying a separate version. `enforcedPlatform` is a different mechanism that enforces versions more strictly and can propagate effects; do not use it broadly to force every dependency to match the BOM.

### 10.3. Dependency Management Plugin Approach

Replace the native BOM with:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.1.0"
}

apply(plugin = "io.spring.dependency-management")

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webmvc")
}
```

When `io.spring.dependency-management` is applied, the Boot plugin automatically imports the BOM matching the exact Boot plugin version. This mechanism supports property-based managed version customization; the native Gradle BOM is generally lighter. If using both, you must understand version precedence and avoid stacking constraints just because you saw two examples.

### 10.4. Inspecting the Actual Dependency Graph

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency spring-boot \
  --configuration runtimeClasspath
```

Do not guess a selected dependency version from the starter name. In Spring Boot 4, naming/module packaging differs from some Boot 3 guides (for example starter `webmvc`); prioritize the exact reference for your target release.

## 11. Groovy DSL: Same Java Project, Different Syntax

To convert the lab, keep the Java sources and Wrapper unchanged. Choose `settings.gradle`:

```groovy
rootProject.name = 'boot-gradle-lab'
```

Replace `build.gradle.kts` with `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '4.1.0'
}

group = 'demo.boot'
version = '1.0.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation platform(
        'org.springframework.boot:spring-boot-dependencies:4.1.0'
    )
    testImplementation platform(
        'org.springframework.boot:spring-boot-dependencies:4.1.0'
    )

    implementation 'org.springframework.boot:spring-boot-starter-webmvc'
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

springBoot {
    mainClass = 'demo.boot.DemoApplication'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

The logical result matches the Kotlin DSL: Java 17 compilation, JUnit testing, `bootRun` running the web app, and `bootJar` creating the executable archive. Do not mix Groovy `id 'java'` into `.gradle.kts` or Kotlin syntax `id("java")` into Groovy without understanding the syntax.

## 12. Main Class Configuration and Main Discovery Errors

Spring Boot can automatically find a class with `public static void main(String[])` in the main source set output. When a project has **multiple** main methods or complex package/class structures, configure it explicitly.

Kotlin:

```kotlin
springBoot {
    mainClass.set("demo.boot.DemoApplication")
}
```

Groovy:

```groovy
springBoot {
    mainClass = 'demo.boot.DemoApplication'
}
```

It can also be configured per task:

```kotlin
import org.springframework.boot.gradle.tasks.bundling.BootJar
import org.springframework.boot.gradle.tasks.run.BootRun

tasks.named<BootJar>("bootJar") {
    mainClass.set("demo.boot.DemoApplication")
}
tasks.named<BootRun>("bootRun") {
    mainClass.set("demo.boot.DemoApplication")
}
```

This is an **alternative approach**; do not arbitrarily configure three different places so that `bootRun` and `bootJar` end up running different main classes. With a top-level Kotlin `main`, the JVM class name may carry a `Kt` suffix (unless `@JvmName` is used); in the Java lab it is `demo.boot.DemoApplication`.

## 13. Profiles, Ports, and External Configuration

### 13.1. Runtime Args Are Not Packaging Config

```bash
./gradlew bootRun \
  --args='--server.port=18080 --spring.profiles.active=dev'
```

When packaging:

```bash
./gradlew bootJar
java -jar build/libs/boot-gradle-lab-1.0.0.jar \
  --server.port=18080 \
  --spring.profiles.active=dev
```

The same Boot JAR can run with multiple different profiles. The `dev` profile is not baked into the archive just because you ran `bootRun` with that profile.

### 13.2. `application.properties` and Gradle Properties Differ

`src/main/resources/application.properties` (runtime):

```properties
spring.application.name=boot-gradle-lab
server.port=8080
```

`gradle.properties` (build):
```properties
org.gradle.caching=true
```

`--server.port=18080` passed to the app overrides the default port 8080 per Spring Environment property sources. `org.gradle.caching` affects the Gradle task Build Cache, not Spring app properties.

### 13.3. Development-Only Dependencies

The Spring Boot plugin provides `developmentOnly` for development-time dependencies such as DevTools. Snippet when a BOM is configured:

```kotlin
dependencies {
    developmentOnly("org.springframework.boot:spring-boot-devtools")
}
```

`developmentOnly` is not packaged into the default executable JAR, keeping the production runtime clean. Do not confuse `bootRun` having DevTools with the production `java -jar` artifact also having it.

## 14. Multi-Project: Applications and Libraries Should Have Different Plugin Scopes

Structure:

```text
repo/
├── settings.gradle.kts
├── app/
│   ├── build.gradle.kts      # Boot application
│   └── src/main/java/...     # @SpringBootApplication
└── core/
    ├── build.gradle.kts      # Plain Java library
    └── src/main/java/...     # Shared domain/DTO/utilities
```

Root Settings:

```kotlin
rootProject.name = "boot-multi"
include(":core", ":app")
```

Core build script:

```kotlin
plugins {
    `java-library`
}
java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
```

App build script **illustrative fragment**:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "4.1.0"
}

dependencies {
    implementation(project(":core"))
    implementation(platform(
        "org.springframework.boot:spring-boot-dependencies:4.1.0"
    ))
    implementation("org.springframework.boot:spring-boot-starter-webmvc")
}
```

This fragment omits repositories/main class/test configs, so use the full lab in Section 4 for a standalone project. Key point: **`:core` has an ordinary `jar` and needs no Boot executable**, while `:app` has `bootJar`.

If Boot is applied to `:core`, `:core:bootJar` may report no main method found; `:core`'s `jar`/variants are also needlessly altered. Separating runnable apps from reusable libraries is a cleaner architecture.

### 14.1. Root Declares Plugin Version Without Applying It

```kotlin
plugins {
    id("org.springframework.boot") version "4.1.0" apply false
}
```

In `:app`, the plugin can be applied without repeating the version per the resolved plugin setup:

```kotlin
plugins {
    java
    id("org.springframework.boot")
}
```

Do not apply the Boot plugin to every subproject using `subprojects { apply(plugin="org.springframework.boot") }` just for "convenience"; that easily creates redundant tasks and incorrect archive semantics.

## 15. Publishing: A Plain Java Component Does Not Automatically Become a Boot JAR

`maven-publish` has two ways of declaring artifacts with different meanings.

**Java component publication**:
```kotlin
publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
}
```

This uses the Java component/variants model, normally targeting an **ordinary JAR** and module metadata, and does not guarantee the publication is an executable Boot archive.

**Boot executable publication**:
```kotlin
import org.gradle.api.publish.maven.MavenPublication

plugins {
    `maven-publish`
}

publishing {
    publications {
        create<MavenPublication>("bootJava") {
            artifact(tasks.named("bootJar"))
        }
    }
}
```

The Boot publication snippet must be attached to a **project that already has `bootJar`** from the Java + Spring Boot plugins. It only declares a publication and has no remote repository yet, so it does not upload anything. In release CI, use scoped credentials and immutable GAV/version policies; never put Maven write secrets into PR `test` jobs.

**Important:** An executable Boot JAR stores classes under `BOOT-INF/classes`, making it unsuitable as an API/library JAR for downstream Gradle Java consumers. To share domain code, publish `:core` using `java-library`.

## 16. `bootWar`, Containers, and Native Integration

### 16.1. `bootWar`

When applying the `war` plugin, Spring Boot creates `bootWar`, containing `WEB-INF/classes`/`WEB-INF/lib` and `WEB-INF/lib-provided` when `providedRuntime` is configured. A WAR can be used with external servlet containers under compatible conditions. Spring Boot 4 uses the Servlet 6.x ecosystem; do not assume Tomcat 9/Servlet 4 from older applications is compatible.

### 16.2. `bootBuildImage`

`bootBuildImage` uses Cloud Native Buildpacks to create an OCI image. It requires a Docker/OCI build environment, builder image, and appropriate network/registry permissions.

```bash
./gradlew bootBuildImage
```

Run it only when container infrastructure and security policies are prepared. `bootJar` only creates a JAR and does not "silently" build a Docker image. GraalVM native executables are also a separate workflow.

## 17. Practical Verification with Gradle Commands

### 17.1. Viewing Task List and Descriptions

```bash
./gradlew tasks --all
./gradlew help --task bootRun
./gradlew help --task bootJar
./gradlew help --task jar
```

If `bootRun`/`bootJar` do not exist, verify the right project module, plugin ID/version, Java plugin, and configuration errors. `:app:bootJar` belongs to the app project, not `:core:bootJar`.

### 17.2. Inspecting the Task Graph Without Running the App

```bash
./gradlew bootRun --dry-run
./gradlew bootJar --dry-run
./gradlew build --dry-run
```

`--dry-run` lists the planned task graph without executing task actions, starting the server, or creating an actual Boot JAR. It proves `bootRun` does not require `bootJar` beforehand and shows which lifecycle tasks `build` involves.

### 17.3. Inspecting Runtime Dependencies

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency spring-boot \
  --configuration runtimeClasspath
```

Use these to inspect selected versions, Boot starters, and transitive libraries. If a versionless starter fails, check the native BOM or dependency management plugin. Do not arbitrarily pin a separate Spring Framework release alongside the Boot BOM without checking compatibility.

### 17.4. Comparing `bootJar` and Plain `jar` Layout

```bash
./gradlew jar bootJar
jar tf build/libs/boot-gradle-lab-1.0.0.jar
jar tf build/libs/boot-gradle-lab-1.0.0-plain.jar
```

The Boot archive contains `BOOT-INF` and nested libs, while the plain archive normally only has compiled class paths at the JAR root. That difference is **by design**, not a duplicate bug.

## 18. Troubleshooting: Common Errors and Solutions

| Symptom | Possible Cause | Verification / Fix |
| --- | --- | --- |
| `Task 'bootJar' not found` | Boot/Java not applied in the right project. | `tasks --all`, check `plugins {}` and `:app:bootJar`. |
| `Task 'bootRun' not found` | Plugin reaction missing Java source model. | Apply `java`, check module path. |
| `compileJava` fails | Java plugin/toolchain/dependencies. | `javaToolchains`, `--stacktrace`, Java compiler errors. |
| `bootRun` cannot find main class | Main discovery ambiguous / no main output. | `springBoot.mainClass` and `DemoApplication.main()`. |
| `bootJar` cannot find main class | Library had Boot applied or main is in test source set. | Choose proper app module and explicit `mainClass`. |
| `java -jar ...-plain.jar` fails | Plain JAR is not executable. | Use the `bootJar` output without classifier. |
| `java -cp <BootJar> DemoApplication` fails | `BOOT-INF/classes` is not at the ordinary JAR root. | Use `java -jar`. |
| `bootRun` holds the terminal | Server keeps listening on HTTP port. | Expected; Ctrl+C when done. |
| `Port 8080 already in use` | Port collision. | `--args='--server.port=18080'`. |
| `curl` 404 | Wrong mapping/component scan. | `@GetMapping("/hello")`, package root. |
| Java 17 class runs on wrong JVM | Java toolchain vs shell Java runtime differ. | `java -version` and `javaToolchains`. |
| `Could not resolve spring-boot-starter-webmvc` | Maven repo/BOM/cache/network. | Check `repositories` and `runtimeClasspath`. |
| Versionless dependency fails to resolve | Missing BOM/dependency-management. | Choose native `platform` or DM plugin. |
| Version conflict | BOM overridden incorrectly. | `dependencyInsight` and dependency constraints. |
| JUnit tests do not run | Missing JUnit engine/launcher or `useJUnitPlatform`. | Check test deps / `Test` task. |
| Two JARs in `build/libs` | Plain `jar` and executable `bootJar`. | Normal; choose the right artifact. |
| CI deploys `-plain.jar` by mistake | Overly broad archive glob/path. | Use explicit `bootJar` file/version and checksum. |
| Disabling `jar` breaks publishing | Java variant/module artifact needs `jar`. | Do not disable unconditionally. |
| `bootBuildImage` fails | Missing Docker/registry/builder network. | Check container environment. |
| `bootWar` fails to deploy | Servlet/container API mismatch. | Check Spring Boot 4 container requirements. |
| DevTools present in production | Confused `developmentOnly` with runtime. | Use `developmentOnly`, inspect `BOOT-INF/lib`. |
| `bootRun` and `java -jar` use different profiles | Different runtime args/env. | Compare `--args`, Spring config, JVM flags. |
| IDE Run passes, `bootRun` fails | IDE uses different classpath/JVM args. | Delegate run to Gradle, compare tools. |
| Boot plugin Gradle version error | Wrapper too old for Boot. | Use compatible Gradle 8.14+/9.x. |

## 19. CI Verification Instead of Running `bootRun` Indefinitely

CI should not invoke `bootRun` directly as a blocking build step without process management. Typically:
1. Run `./gradlew clean test`.
2. Run `./gradlew bootJar` or `./gradlew build`.
3. Verify archive path/layout and checksum.
4. Spawn a smoke-test process with a managed timeout/port when needed to run `java -jar` and assert HTTP responses.
5. Stop the process in teardown even if tests fail.

GitHub Actions example:

```yaml
name: Spring Boot Gradle verification

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - uses: gradle/actions/setup-gradle@v4

      - name: Verify versions and Java toolchains
        run: |
          java -version
          ./gradlew --version
          ./gradlew -q javaToolchains

      - name: Test and package
        run: ./gradlew --no-daemon --console=plain clean build

      - name: Check Boot archive layout
        run: |
          jar tf build/libs/boot-gradle-lab-1.0.0.jar \
            | grep -F 'BOOT-INF/classes/demo/boot/DemoApplication.class'
```

This example only illustrates a verify job without secrets; `jar tf` is not a full smoke test. Action `@v4` tags are illustrative major refs; for real pipelines pin reviewed full action commit SHAs, dependency versions, Gradle Wrapper checksums, and publication permissions. Do not use `bootJar` success as proof that the HTTP server runs in production without a runtime smoke test.

## 20. Principles for Choosing Plugins and Tasks

1. The Gradle Java plugin handles source model/compilation/tests/ordinary JAR.
2. The Spring Boot plugin extends the Java model for application running/packaging; it does not replace Gradle.
3. `bootRun` is for development runtime; `bootJar` is for the executable deployment artifact.
4. `bootRun` does not need `bootJar`; `bootJar` does not start the app.
5. Plain `jar` is not equivalent to `bootJar`; distinguish classifiers and nested layouts.
6. Choose `java-library` for core reusable code; apply Boot only to runnable app modules.
7. Do not apply `application` just to get `bootRun`; use it when separate `run`/distributions are needed.
8. Use native BOM `platform` or the dependency-management plugin consistently.
9. Lock the Java toolchain and Gradle Wrapper to match the Spring Boot version.
10. Test via Gradle `test`/`check` and verify HTTP endpoints when needed, rather than relying on startup logs.
11. Do not disable ordinary `jar` without checking multi-project/publication/native-image consumers.
12. Publish the executable Boot archive via `artifact(tasks.named("bootJar"))` when intentional; do not confuse it with the Java component.
13. Use `--dry-run`, `tasks --all`, `dependencyInsight`, and inspect the JAR manifest before concluding a plugin is broken.
14. Separate runtime profiles/secrets from packaging; use environment config and least-privilege CI credentials.
15. When migrating Boot 3 → 4, check starter naming, Gradle/JDK compatibility, Servlet API, launcher, BOM, and plugins.

## 21. Self-Check Questions

1. **Who creates `compileJava`?** — The Gradle Java plugin.
2. **Who creates `bootJar`?** — The Spring Boot plugin when the Java plugin is present.
3. **Which task type does `bootRun` extend?** — `BootRun` is a subclass of `JavaExec`.
4. **Does `bootRun` require creating a Boot JAR?** — No.
5. **Does `bootJar` start the server?** — No, it creates an executable file.
6. **Which file should `java -jar` use?** — The Boot executable JAR, not the plain JAR.
7. **Where does `bootJar` store application classes?** — `BOOT-INF/classes`.
8. **Where do runtime dependencies reside?** — `BOOT-INF/lib`.
9. **Why does ordinary `jar` have the `plain` classifier?** — To avoid colliding with the Boot JAR output path.
10. **Can `build` produce `bootJar`?** — Yes, because Boot wires the task into `assemble` when the Java plugin is present.
11. **Does applying only the Boot plugin provide BOM management?** — You need native `platform` or the dependency-management plugin.
12. **Is the Boot plugin needed in a core library module?** — Usually not.
13. **Are `application:run` and `bootRun` always identical?** — No.
14. **Is `bootBuildImage` the same as `bootJar`?** — No; it builds an OCI image via Buildpacks.
15. **Does Java toolchain 17 force the CLI `java` command to be 17?** — No.
16. **Does `from(components["java"])` reliably publish `bootJar`?** — No; use `artifact(tasks.named("bootJar"))` when intentional.
17. **Should you use `--args` or `-P` to pass `server.port`?** — `--args='--server.port=...'` passes Spring application args.
18. **Does a service starting successfully with `bootRun` prove CI tests pass?** — No; you need `test`/`check`.

**Conclusion:** The Spring Boot plugin **builds on top of** the Gradle Java plugin. The Java plugin provides compilation, tests, source sets, and ordinary JARs; the Boot plugin detects the Java model and adds `bootRun` to run the application on the runtime classpath and `bootJar` to create an executable archive with the loader and nested dependencies. Separating these two responsibilities makes it easy to pick the right task for local dev/CI/deployment, avoid confusing plain vs executable JARs, configure dependency management properly, and keep library modules clean of application-specific build logic.

### Official Documentation

- [Spring Boot Gradle Plugin — Getting Started](https://docs.spring.io/spring-boot/gradle-plugin/getting-started.html): `org.springframework.boot` plugin and Java plugin integration.
- [Spring Boot Gradle Plugin — Reacting to Other Plugins](https://docs.spring.io/spring-boot/gradle-plugin/reacting.html): task/convention creation when applying Java, War, Application, Kotlin, and dependency management.
- [Spring Boot Gradle Plugin — Running with Gradle](https://docs.spring.io/spring-boot/gradle-plugin/running.html): `BootRun`, `--args`, `JavaExec` options, DevTools.
- [Spring Boot Gradle Plugin — Packaging](https://docs.spring.io/spring-boot/gradle-plugin/packaging.html): executable/plain JARs, nested archive layout, main class, layers.
- [Spring Boot Gradle Plugin — Managing Dependencies](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html): native BOM/`platform`, dependency-management plugin.
- [Spring Boot Gradle Plugin — Publishing](https://docs.spring.io/spring-boot/gradle-plugin/publishing.html): publishing the Boot executable artifact with Maven Publish.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Java/Gradle/Servlet compatibility.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, `compileJava`, `jar`, `test`, `assemble`.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` separation and library variants.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run` and distributions.
- [Gradle — Platforms](https://docs.gradle.org/current/userguide/platforms.html): native BOM/constraints.
- [Gradle — Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): uniform Gradle distribution across IDE/CI.