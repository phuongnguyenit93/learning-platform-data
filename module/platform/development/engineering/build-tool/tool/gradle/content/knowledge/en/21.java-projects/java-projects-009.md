# Comparing IDE builds against Gradle Wrapper builds

A Java project can **compile and run cleanly inside IntelliJ IDEA, Eclipse, or Visual Studio Code**, yet fail when running `./gradlew build` in a terminal or CI. The reverse is equally common: the Gradle Wrapper build succeeds while the IDE shows red unresolved imports, misses dependencies, or flags JDK errors.

This **does not mean Gradle or the IDE is broken**. The two sides may be performing **different operations**: the IDE may compile with its built-in compiler, run one test with its own test runner, or invoke only Gradle's `classes` task; whereas the Wrapper executes the full `build` task, including compilation, tests, packaging, and verification tasks wired into the graph.

This lesson belongs to **Java Projects** in **Gradle Build Tool**, addressing **"Comparing IDE builds against Gradle Wrapper builds"**. The goal is a measurable, repeatable verification workflow suitable for both developers and CI.

After this lesson, you will know:

1. How the Gradle Wrapper, a pre-installed Gradle distribution, the Gradle Tooling API, and an IDE's internal compiler differ.
2. How to distinguish **import/sync**, **compile**, **test**, **build**, **run**, and **package** when comparing outcomes.
3. How to align **Gradle version**, **Gradle JVM/Daemon JVM**, **Java toolchain**, **Project SDK**, and **IDE test runner**.
4. How to configure IntelliJ IDEA, Eclipse Buildship, and VS Code Gradle for Java to invoke the **exact same Gradle tasks** as the CLI.
5. How to run a Gradle Wrapper + **Java 17** + **JUnit 5** lab with verifiable stdout and output files.
6. How to diagnose discrepancies in dependencies, repositories, annotation processing, resources, generated code, environment, caches, multi-module setups, and test reports.
7. How to design a parity checklist ready for pull requests and CI.

**First principle:** to conclude two builds are equivalent, compare **the same source revision + same build definition + same Gradle distribution + same tasks/arguments + same JDK/toolchain requirements + equivalent dependency/environment conditions**. Clicking "Build Project" in an IDE and seeing green is not enough.

## 1. "Building in the IDE" has at least three meanings

Inside an IDE, **Build**, **Run**, and **Test** buttons can do one of three things:

- **IDE-native compile/build**: the IDE uses its own Java compiler and incremental build system over the imported project model. This can skip custom Gradle tasks.
- **Delegated Gradle build**: the IDE delegates the request to Gradle via IDE integration/Tooling API so Gradle runs corresponding tasks. Those *corresponding tasks* are not necessarily `build`.
- **Explicit Gradle task invocation**: you explicitly trigger `build`, `test`, `run`, `jar`, `distZip`... from the Gradle tool window/task view or a Gradle run configuration. This is the easiest to compare against `./gradlew <task>`.

By contrast, the **Gradle Wrapper** runs via the repository's `gradlew` or `gradlew.bat` script, which downloads and executes the exact Gradle version configured in `gradle/wrapper/gradle-wrapper.properties`.

| Action you see | Guaranteed to run Gradle? | Guaranteed equal to `./gradlew build`? |
| --- | --- | --- |
| IDE shows or clears errors in editor | No; usually language server / project model | No. |
| IDE **Build Project** using internal compiler | No | No. |
| IDE **Build Project** delegated to Gradle | Yes | **Not guaranteed**: may invoke `classes`, skipping `test` or packaging. |
| IDE **Run Main** via Java run configuration | Possibly not | No; normally runs only a `main` class. |
| IDE **Run tests** via IDE runner | Not necessarily | No; may run a single test or class. |
| IDE runs Gradle task `test` | Yes | Equivalent to CLI `./gradlew test` when env and args match, **not full `build`**. |
| IDE runs Gradle task `build` | Yes | Closest parity comparison to `./gradlew build`. |
| Terminal inside IDE runs `./gradlew build` | Yes | Literally the Wrapper CLI, provided working dir and env match. |

**Important:** button names, task mappings, and options vary by IDE and plugin version. Always inspect the **actual console output** to see which command or task ran.

## 2. Big picture: one build definition, multiple execution paths

```mermaid
flowchart TD
    S["Git revision + settings.gradle + build.gradle + src"] --> CLI["Terminal: ./gradlew build"]
    S --> IDE["IDE: import/sync Gradle model"]
    CLI --> WR["Gradle Wrapper distribution"]
    IDE --> M{"Choose build mode"}
    M --> I["IDE compiler / IDE test runner"]
    M --> G["Gradle via IDE integration"]
    G --> WR
    WR --> TASKS["Gradle task graph"]
    TASKS --> OUT["build/classes, build/test-results, build/libs"]
    I --> IOUT["IDE output / IDE-run results"]
```

Key takeaways:

- **IDE model import/sync** does not execute every build task. It populates source sets, dependencies, compiler options, and task lists inside the IDE.
- **An IDE's internal compiler** can produce different results because it may bypass code generation or task setup.
- **IDE delegation to Gradle** lets both share build logic, provided you **run the exact same tasks** and match environments.
- **The Wrapper** standardizes the **Gradle distribution**; it does not automatically standardize Java versions, credentials, environment variables, OS, timezones, or external data sources.

## 3. The Wrapper is the source of truth for Gradle version

A Gradle project should commit all four parts of the Wrapper:

```text
project-root/
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

Roles:

- `gradlew`: script for Linux/macOS/compatible shells.
- `gradlew.bat`: script for Windows.
- `gradle-wrapper.jar`: Wrapper bootstrap program.
- `gradle-wrapper.properties`: holds `distributionUrl` and Wrapper settings.

A `gradle-wrapper.properties` file might contain:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
```

That is an **illustrative sample**. Real files generated/updated by the `wrapper` task may contain additional keys and escaped URLs. Running `./gradlew build` fetches the declared distribution if not yet cached and runs that exact Gradle version; machines **do not need a system-wide Gradle installation** for subsequent invocations.

### `gradle` vs. `./gradlew`

```bash
gradle --version
./gradlew --version
```

The two commands **can report different Gradle versions**:

- `gradle`: the Gradle installation on the machine's `PATH`.
- `./gradlew`: Gradle matching the project's `distributionUrl`.

An IDE set to a **Specified location** for Gradle distribution may run a manually installed version, easily drifting from the CLI Wrapper. In IntelliJ IDEA, choosing **Distribution → gradle-wrapper.properties file** ensures the committed Wrapper is used.

**Never edit `distributionUrl` on a whim** to make an error vanish. Upgrading Gradle requires checking plugin compatibility and updating the Wrapper via the `wrapper` task, then committing all related files.

### Generating the Wrapper if a new project lacks one

When a compatible Gradle is installed on the machine:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

This is a **Wrapper initialization** command, not something to re-run on every build. In an existing repository, use the version-controlled Wrapper. In a multi-module project, the Wrapper sits at the **root**; terminals inside a submodule must invoke the relative path up to the root script.

### Limitations of the Wrapper

The Wrapper does not guarantee:

1. The same **JDK running the Gradle Daemon**.
2. Java tasks using the same **compiler** when no toolchain is configured.
3. Identical repository metadata/caches at the same point in time.
4. Identical environment variables and secrets.
5. Identical saved/committed source code.
6. Identical task selection — `classes` does not equal `build`.
7. Identical OS, filesystem encoding/line endings, locale, or timezone.
8. Identical external plugin versions if the build uses dynamic selectors or mutable artifacts.

Therefore, the Wrapper is an **essential starting point**, yet not by itself proof of byte-for-byte reproducible builds.

## 4. Separating phases: sync, compile, test, package, run

| Need | Typical Gradle task | Primary result | Possible matching IDE action |
| --- | --- | --- | --- |
| Re-read project model | Gradle Tooling API import/sync | IDE updates project model | Reload/Sync Gradle Project |
| Compile main Java | `compileJava` | `build/classes/java/main` | Compile Module; Build Project may call this |
| Compile and copy resources | `classes` | class files + processed resources | Build Project when delegated |
| Compile tests | `testClasses` | `build/classes/java/test` and test resources | Prepare/Compile tests |
| Run Gradle test suite | `test` | XML/HTML test reports, status | Run tests using Gradle |
| Package standard JAR | `jar` | `build/libs/<name>-<version>.jar` | Explicit Gradle task |
| Verification lifecycle | `check` | Verification tasks wired into `check` | Not invoked by every IDE button |
| Build lifecycle | `build` | Normally includes `assemble` + `check`/`test` | Explicit Gradle task `build` |
| Run Java application | `run` (Application plugin) | JVM executes `mainClass` | Gradle run configuration |
| Build distribution | `distZip`, `installDist` | ZIP and distribution directory | Explicit Gradle task |

The **Java plugin** defines lifecycle tasks and output conventions; other plugins adding tasks can modify the graph. The table describes a typical Java project, **without promising every project has every task**: `run` needs the Application plugin; `distZip` also comes from the Application/Distribution plugin.

**Specifically:** Gradle's `build` task normally combines **`assemble` + `check`**, and the Java plugin's `check` runs tests. However, `build` **does not implicitly invoke every task** from every plugin—for instance, `distZip` may still need to be invoked explicitly. Do not assume an IDE "Build" button equals `build distZip`.

## 5. Compare at least four kinds of JVM/JDK

In an IDE using Gradle, these four concepts can **differ**:

| JVM/JDK | What is it used for? | Example configuration places |
| --- | --- | --- |
| **IDE runtime** | Runs IntelliJ/Eclipse/VS Code itself or the Java language server | IDE bundled/runtime JDK, extension settings |
| **Gradle JVM / Daemon JVM** | Runs the Gradle daemon and build/plugin logic | IntelliJ **Gradle JVM**, Eclipse **Gradle JDK**, `JAVA_HOME`, daemon JVM criteria |
| **Java toolchain** | Runs `javac`, `java`, `javadoc` for Java tasks per build definition | `java { toolchain { languageVersion = JavaLanguageVersion.of(17) } }` |
| **Project SDK / IDE language level** | Lets IDE parse Java source, autocomplete, and run native compiler | IntelliJ Project SDK, Eclipse JRE/Compiler compliance, VS Code Java runtime settings |

Suppose you have:

```text
IDE runs on JDK 21
Gradle Daemon runs on JDK 17
Java toolchain compiles with JDK 17
Editor has Project SDK 21 attached
```

The project can still build **properly as Java 17 via the Wrapper**, while the IDE's internal compiler might accept Java 21 APIs due to a mismatched Project SDK/language level. Code that compiles in the IDE yet fails in `./gradlew compileJava` often traces back to this mismatch.

### `java.toolchain` and `options.release`

Java 17 configuration snippet:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

- **Toolchain** picks the JDK 17 toolset for Gradle-managed Java tasks.
- **`--release 17`** restricts the language level, bytecode target, and JDK APIs `javac` allows during compilation.
- Both settings complement each other; `--release` does not replace selecting the compiler itself.
- JDK 21 can run Gradle while using JDK 17 to compile when the toolchain is configured properly and JDK 17 is available (or provisioned via a configured resolver).
- Java toolchains **do not guarantee automatic JDK downloads**. Provisioning depends on Gradle version and configured toolchain download repositories/resolvers; offline machines need the toolchain pre-installed.

### Three commands to remember

```bash
java -version
./gradlew --version
./gradlew javaToolchains
```

Explanation:

- `java -version` prints the `java` executable on the shell `PATH`.
- `./gradlew --version` reports the Gradle version and JVM used by the Gradle invocation/daemon setup.
- `./gradlew javaToolchains` lists Java installations/toolchains detected by Gradle when supported by the Gradle version in use.

In IntelliJ, **Gradle JVM** may differ from `java` in your terminal; when the IDE supplies a different JDK, align the setting or daemon criteria. Do not force the IDE runtime, Gradle JVM, and toolchain to be **the exact same version** if the build deliberately separates them; what must stay consistent is the **build contract**.

## 6. Runnable example: Java 17 project with JUnit 5 tests

This is the main lab. We build **a standalone Gradle project** featuring:

- Java 17, using a **`record`** to verify the compiler truly supports Java 17 syntax.
- The Application plugin to provide `run`.
- JUnit Jupiter 5.10.2 and JUnit Platform Launcher 1.10.2 for the `test` task.
- The `build` task generating outputs under `build/`.
- Java stdout that can be compared directly between the Wrapper CLI and an IDE Gradle task.
- Standalone `javac`/`java` commands to separate the Java layer from the Gradle layer.

### 6.1. Directory tree

```text
ide-wrapper-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    ├── main/
    │   └── java/demo/Main.java
    └── test/
        └── java/demo/MainTest.java
```

**Prerequisites:**

- JDK 17 pre-installed or a validly provisioned Java 17 toolchain.
- Gradle Wrapper 8.10.2 (or a version compatible with Java 17 and the listed dependency versions).
- Access to Maven Central for initial JUnit resolution, unless dependencies are already cached.
- Can be opened in IntelliJ, Eclipse Buildship, or VS Code with Gradle for Java.

If no Wrapper exists yet, generate it once with an installed Gradle per section 3 and commit all four Wrapper files. Do not create a fake `gradle-wrapper.jar` just to "fill the directory structure."

### 6.2. `settings.gradle`

```groovy
rootProject.name = 'ide-wrapper-lab'
```

### 6.3. `build.gradle` — complete Groovy DSL version

```groovy
plugins {
    id 'application'
}

group = 'example'
version = '1.0.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

application {
    mainClass = 'demo.Main'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

Key points:

1. `application` applies the required Java support; do not add `id 'java'` again just to get `compileJava`.
2. `mavenCentral()` serves JUnit downloads; if tests are skipped and main sources use no external libraries, `run` can work without JUnit at runtime.
3. `java.toolchain=17` and `options.release=17` govern the compiler/language API; this is **build configuration**, not merely an IDE setting.
4. `application.mainClass` sets entry point `demo.Main` for `run`.
5. JUnit 5 needs `useJUnitPlatform()` on `test`; `testRuntimeOnly` supplies the matching launcher.
6. Test dependencies stay on the **test classpath**, never pulled into the production app's runtime classpath.

### 6.4. `src/main/java/demo/Main.java`

```java
package demo;

import java.util.List;

public final class Main {
    private Main() {
    }

    private record Greeting(String name) {
        String render() {
            return "Hello, " + name + "!";
        }
    }

    public static String greeting(String name) {
        return new Greeting(name).render();
    }

    public static void main(String[] args) {
        System.out.println(greeting("Gradle & IDE"));
        System.out.println("Items=" + List.of("compile", "test").size());
    }
}
```

`Greeting` is a **Java record**, officially supported in Java 17. `Main.greeting(...)` is independently testable; `Main.main` simply prints the output.

### 6.5. `src/test/java/demo/MainTest.java`

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {

    @Test
    void formatsGreeting() {
        assertEquals("Hello, Gradle & IDE!", Main.greeting("Gradle & IDE"));
    }

    @Test
    void formatsAnotherName() {
        assertEquals("Hello, Team!", Main.greeting("Team"));
    }
}
```

The test class uses JUnit Jupiter. It contains **two test methods**, both expected to pass. If the IDE fails to import JUnit dependencies, the editor may flag `org.junit.jupiter.api.Test` as missing even while the Wrapper CLI resolves and runs tests cleanly.

### 6.6. Running the baseline with the Wrapper

On Linux/macOS, from root:

```bash
./gradlew --version
./gradlew clean build --console=plain
./gradlew -q run
```

On Windows PowerShell/CMD, substitute the batch script:

```powershell
.\gradlew.bat --version
.\gradlew.bat clean build --console=plain
.\gradlew.bat -q run
```

**Exact stdout of `Main.main`** when invoking `run`:

```text
Hello, Gradle & IDE!
Items=2
```

That is the **application's stdout**, not the entire Gradle console output. `BUILD SUCCESSFUL`, `UP-TO-DATE`, timings, and task counts in Gradle logs depend on machine, cache, daemon, and Gradle version; do not hardcode them as fixed expectations.

With `clean build`, Gradle normally:

1. Clears `build/` outputs via `clean`.
2. Compiles Java sources with JDK 17.
3. Compiles test sources with the JUnit classpath.
4. Runs `test` on JUnit Platform.
5. Packages the standard Java plugin JAR.
6. Completes the verification/lifecycle graph to finish `build`.

**`./gradlew -q run` does not run the JUnit test suite** simply because it compiles `Main`. If the goal is test parity, compare **`test` against `test`**.

### 6.7. Inspecting artifacts and test reports

After a successful baseline, typical locations include:

```text
build/
├── classes/
│   └── java/
│       ├── main/demo/Main.class
│       ├── main/demo/Main$Greeting.class
│       └── test/demo/MainTest.class
├── libs/
│   └── ide-wrapper-lab-1.0.0.jar
├── reports/
│   └── tests/test/index.html
└── test-results/
    └── test/
        └── TEST-demo.MainTest.xml
```

`Main$Greeting.class` is the class file for the nested record inside the same source file, following standard Java binary naming. Additional metadata files, reports, or folders may appear; the tree above highlights outputs worth comparing.

- **JUnit XML report** records `test` outcomes per Gradle configuration.
- **HTML report** lets you browse test details in a browser.
- **JAR** confirms the packaging task ran.
- **`build/classes`** confirms Gradle's `compileJava` emitted classes to standard output paths.

**`java -jar build/libs/ide-wrapper-lab-1.0.0.jar` is not guaranteed to work by default**: a standard Java plugin JAR does not automatically carry a `Main-Class` manifest attribute. Use `./gradlew run` or configure the manifest/start scripts as needed.

### 6.8. Running individual tasks to see what IDE buttons map to

```bash
./gradlew clean classes
./gradlew testClasses
./gradlew test
./gradlew jar
./gradlew build
./gradlew distZip
```

Interpretation:

- `classes`: main sources + resources, **does not run JUnit tests**.
- `testClasses`: compiles test sources/resources, **does not execute tests**.
- `test`: executes the JUnit suite; generates test reports when run.
- `jar`: packages main classes/resources.
- `build`: aggregate lifecycle; runs tests in the lab.
- `distZip`: provided by Application/Distribution plugin, builds a distribution ZIP with scripts and runtime libraries.

If the IDE's "Build Project" maps only to `classes`, it can stay green even while `./gradlew build` fails in tests. For a true parity check, invoke **Gradle's `build` task** in the IDE rather than just "Build Project."

### 6.9. Running Java 17 manually with `javac` and `java`

Because `Main` has no external runtime dependencies, we can compile and run it manually without Gradle:

```bash
mkdir -p manual-classes
javac --release 17 -d manual-classes src/main/java/demo/Main.java
java -cp manual-classes demo.Main
```

Stdout:

```text
Hello, Gradle & IDE!
Items=2
```

When running directly with `javac`:

- Maven Central/JUnit are not needed to **compile `Main`**.
- `MainTest.java` is not compiled/run because tests require JUnit JARs.
- Tasks `compileJava`, `jar`, `test`, and custom Gradle tasks are bypassed.
- `java.toolchain` does not govern which `javac` is picked from `PATH`. You must confirm it is a compatible compiler/JDK yourself.

Hence **`javac` succeeding only proves the Java code compiles under the conditions you supplied**, not that the project's full Gradle build/test/dependency graph succeeds.

### 6.10. Which bytecode version was compiled?

After `./gradlew compileJava`, you can run:

```bash
javap -verbose build/classes/java/main/demo/Main.class
```

Look for `major version: 61`. Java 17's class file version is **61**. Invoke `javap` from a JDK matching that class file version.

This check is useful when an IDE uses language level 21 while the build definition expects Java 17. If Gradle and IDE-native outputs have different bytecode versions, check compiler settings and delegation.

## 7. Kotlin DSL version of the lab (equivalent, do not use simultaneously)

If the project uses Kotlin DSL, replace `settings.gradle` with `settings.gradle.kts`, and `build.gradle` with `build.gradle.kts`. Java sources and JUnit tests remain unchanged.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "ide-wrapper-lab"
```

**`build.gradle.kts`:**

```kotlin
plugins {
    application
}

group = "example"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

application {
    mainClass.set("demo.Main")
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

`options.release.set(17)` achieves the same target as `options.release = 17` in Groovy DSL. `application.mainClass.set(...)` is the type-safe syntax for `Property<String>`.

**Do not keep both script sets side-by-side expecting Gradle to merge them.** Choose one DSL per file and reload the Gradle project import after switching.

## 8. IntelliJ IDEA: setting up an accurate comparison

IntelliJ IDEA integrates with Gradle and can use **Gradle as the build/test runner** or **the IDE-native compiler/test runner**. Exact UI labels can vary by version, typically under:

**Settings/Preferences → Build, Execution, Deployment → Build Tools → Gradle**

For a linked Gradle project, inspect and verify:

1. **Distribution:** choose **gradle-wrapper.properties file** so the IDE uses the repository's Gradle version; avoid arbitrarily pointing to a local Gradle installation.
2. **Gradle JVM:** select a JDK supported by the project's Gradle distribution/plugins. If your team uses Gradle Daemon JVM criteria, understand and follow that policy.
3. **Build and run using:** choose **Gradle** to delegate builds/runs to Gradle. Selecting **IntelliJ IDEA** may invoke the internal compiler instead.
4. **Run tests using:** choose **Gradle** when test behavior must match Gradle CI; selecting **IntelliJ IDEA** uses a different test runner.
5. **Gradle user home / offline mode:** verify whether caches/repositories match the CLI environment you are comparing against.
6. **Reload/Sync:** after editing build scripts, settings, or dependencies, reload the Gradle project to refresh the model.

**Especially important:** IntelliJ documentation notes that even with **Build and run using Gradle** selected, **Build → Build Project** may execute Gradle's `classes` task (or matching compile tasks), **not the full `build` lifecycle including tests**. To compare `./gradlew build` against the IDE, run **the Gradle `build` task from the Gradle tool window or a Gradle run configuration**, and confirm the exact task in the console.

### 8.1. Hands-on steps in IntelliJ

1. Open the **root `ide-wrapper-lab` folder**, rather than opening `src/main/java` as a standalone Java project.
2. Import/open as a **Gradle project**. The IDE reads `settings.gradle`, `build.gradle`, Wrapper, and source sets.
3. Set Gradle distribution to Wrapper and choose a compatible Gradle JVM.
4. Reload the Gradle project; verify JUnit dependencies and Java 17 language support in the model.
5. In the Gradle tool window, locate **Tasks → build → build** and execute it.
6. Read the Gradle console/task execution output. Compare with `./gradlew clean build --console=plain` in the terminal.
7. Run the Gradle **`run`** task to compare the two lines of Java stdout.
8. Inspect `build/test-results/test` and `build/reports/tests/test`.

To verify cleanly from scratch, run `clean build` in a Gradle run configuration, or run `clean` first. **Do not treat the internal compiler's "Rebuild Project" button as proof that it executed `./gradlew clean build`.**

### 8.2. IDE Run Configuration vs. Gradle Run Configuration

IntelliJ can create an **Application run configuration** launching `demo.Main` directly with an IDE-constructed classpath, and a **Gradle run configuration** invoking the `run` task. Both may print:

```text
Hello, Gradle & IDE!
Items=2
```

Yet:

- An Application configuration may **skip** prerequisite custom Gradle tasks.
- Gradle `run` consumes properties and dependencies configured for the Gradle task.
- Classpaths and working directories can differ.
- JVM arguments, environment variables, and debugger flags can be configured independently in two places.

**Do not conclude full build parity simply because `Main` printed identical stdout.** Continue comparing tests, artifacts, and task graphs.

### 8.3. "Unresolved import" even when the Wrapper build succeeds

After adding a JUnit dependency, IntelliJ might not have reloaded the Gradle model yet, so the editor still marks `org.junit.jupiter` red. Meanwhile the Wrapper CLI resolves dependencies cleanly because the build script is valid.

Troubleshooting order before editing the build script:

1. Save `build.gradle`/`settings.gradle` and Java source files.
2. Reload the Gradle project.
3. Verify offline mode is not enabled in the IDE when dependencies are uncached.
4. Verify Gradle JVM/toolchain and repository locations.
5. Inspect the **Gradle sync log** instead of relying on editor squiggles.
6. If the CLI truly builds cleanly while the IDE model fails to update, check IDE integration/cache issues; **never add duplicate dependencies** just to make red underlines disappear.

## 9. Eclipse: Buildship import/refresh vs. Eclipse incremental build

Eclipse integrates with Gradle through **Buildship**. For a Gradle project:

1. Use **Import → Gradle → Existing Gradle Project** (exact menu wording varies by Eclipse/Buildship version).
2. Select the **root directory containing `settings.gradle` and the Wrapper**.
3. Choose the Wrapper as the Gradle distribution when prompted during import.
4. Select a **Gradle JDK** compatible with the Gradle distribution; do not confuse Eclipse's own JRE with the Java 17 task toolchain.
5. Import the project; Buildship populates source sets and dependencies from the Gradle model.
6. Whenever build scripts or dependency declarations change, run **Gradle → Refresh Gradle Project** per UI version.
7. Open the **Gradle Tasks** view and execute `build`, `test`, or `run` to compare against the Wrapper CLI.

Eclipse also has **Java Development Tools (JDT)** and its own incremental compiler/builder. **Project → Build Project / Build Automatically** compiles against JDT's workspace model; it **does not necessarily execute `./gradlew build`** and may skip tests or custom Gradle tasks.

Therefore, an accurate comparison splits into two paths:

- **Eclipse workspace build:** useful for rapid feedback on Java syntax and IDE compilation.
- **Buildship Gradle task `build`:** runs the official Gradle task graph, matching CI Wrapper behavior.

If Gradle CLI reports `No matching toolchains found` while the Eclipse editor compiles cleanly, **Eclipse's JDK/JRE** and Gradle's Java toolchain are likely misaligned. If CLI succeeds yet Eclipse misses JUnit imports, refresh the Gradle model and check **Java Build Path / classpath containers** before manually adding JARs.

**Do not treat Eclipse-generated `.classpath` or `.project` files as the source of truth over `build.gradle`.** In a Gradle project, dependencies and source sets belong in the build definition.

## 10. Visual Studio Code: Gradle for Java and Java language server

VS Code uses the **Gradle for Java extension** alongside the Java extension pack. Per VS Code documentation, Gradle for Java imports models, displays tasks/dependencies, and executes Gradle tasks, while Java language tooling maintains its own build/test workflows.

Workflow:

1. Open the **workspace at the `ide-wrapper-lab` root**.
2. Install **Gradle for Java** and required Java extensions compatible with your VS Code/JDK versions.
3. Allow the extension to detect `gradlew`/`settings.gradle`/`build.gradle` and import the project.
4. In the **Gradle Projects/Tasks view**, explicitly run `build`, `test`, and `run`; these are the commands to compare against the Wrapper.
5. Inspect the **Build Server for Gradle** output/log if using Gradle Build Server (channel names vary by version).
6. When using Testing Explorer, confirm whether the test profile runs **Gradle test** or the standalone Java Test Runner.
7. Configure JDKs for both Java tooling and Gradle execution deliberately; terminal `java -version` may differ from the JDK used by extensions.

In supported VS Code Gradle for Java versions, `java.gradle.buildServer.enabled` toggles the Gradle Build Server. **Do not flip this setting blindly after a single sync failure**; check logs and integration requirements first.

**Important distinction:** clicking the inline `Run` lens above `main()` normally invokes VS Code's Java debugger/launcher, distinct from running `run` in the Gradle Tasks view. An exact comparison requires running **the same `run` task**; if debugging via the IDE-native launcher, inspect its classpath and working directory separately.

## 11. Controlled comparison: IDE Build Project vs. `./gradlew build`

Open section 6's lab in your IDE and run three passes:

### Pass A — Standard CLI

```bash
./gradlew clean build --console=plain
./gradlew -q run
```

Record: Gradle version/JVM, executed tasks, test outcomes, JAR, and Java stdout.

### Pass B — IDE-native build (if supported by your IDE)

- Select the IDE's internal compiler/build runner.
- Trigger **Build Project** or incremental build.
- Inspect the console: **were Gradle's `test` and `jar` tasks invoked?**
- Inspect outputs: are there fresh `build/test-results/test` or `build/libs` files?
- Verify whether compiled bytecode/language level stays at Java 17.

If no Gradle tasks ran, do not label this "Wrapper build failed while IDE build succeeded" as if both ran the same check. They are **two different checks**.

### Pass C — IDE delegating the exact Gradle task

- Select the Wrapper distribution in the IDE.
- Select a compatible Gradle JVM.
- Execute **Gradle task `clean build`**, not merely the Build Project button.
- Execute **Gradle task `run`**.
- Verify outputs in `build/libs` and `build/test-results`.
- Compare against Pass A CLI results.

If Pass C and Pass A differ despite identical sources, tasks, and versions, investigate **Gradle JVM, User Home, env vars, system properties, project properties, working directory, caches, and init scripts**.

### Comparison table

| Comparison | What you can expect | What not to expect |
| --- | --- | --- |
| CLI `compileJava` ↔ IDE native Java compiler | Same Java semantics when compiler/options match | Running all custom code-generation tasks automatically. |
| CLI `classes` ↔ IDE delegated Build Project | Same compilation/resource processing per IDE-invoked graph | Automatically producing fresh JUnit test results. |
| CLI `test` ↔ IDE Gradle task `test` | Same JUnit task configuration when env matches | Identical details to IDE-native test runners. |
| CLI `build` ↔ IDE Gradle task `build` | Same task graph and build logic | Always identical runtime duration or `UP-TO-DATE` status. |
| CLI `run` ↔ IDE Gradle task `run` | Same `mainClass`, classpath, and task JVM args | IDE-native Application launcher automatically matching Gradle. |
| CLI `distZip` ↔ IDE Gradle `distZip` | Same distribution assembly logic | Byte-identical ZIPs unless timestamps/OS/inputs are normalized. |

## 12. Do not confuse `BUILD SUCCESSFUL` with "all checks ran"

A command like:

```bash
./gradlew classes
```

prints `BUILD SUCCESSFUL` even though tests **have not run**. Likewise, `./gradlew test` can succeed while quality gates attached to `check` (SpotBugs, Checkstyle, coverage thresholds...) were skipped if wired elsewhere.

To see what actually runs, inspect the **task graph**. For example:

```bash
./gradlew build --dry-run
```

`--dry-run` reveals scheduled tasks without executing normal task actions; it is **not** proof that tests pass.

To execute full verification:

```bash
./gradlew clean build --console=plain
```

And if CI actually runs `./gradlew check integrationTest`, the IDE must execute **that exact set of tasks** to assess parity. Never infer from the task name **`build`** that it automatically runs a custom `integrationTest` if that task was not wired into `check`.

## 13. Comparing outputs: class files, test reports, JAR, and distribution

A thorough parity workflow checks more than green console text:

| Artifact | Which CLI command builds it? | Default path | Verification question |
| --- | --- | --- | --- |
| Main classes | `compileJava` / `classes` | `build/classes/java/main` | Does class bytecode match JDK 17? |
| Test classes | `compileTestJava` / `testClasses` | `build/classes/java/test` | Did the IDE import/compile tests? |
| Test XML | `test` | `build/test-results/test` | Do test/failure/skipped counts match? |
| Test HTML | `test` | `build/reports/tests/test` | Were failures hidden by compile-only runs? |
| Main JAR | `jar` | `build/libs` | Does JAR contain required classes/resources? |
| Distribution ZIP | `distZip` | `build/distributions` | Are scripts and runtime libs accurate? |
| IDE-native output | IDE compiler | May be `out/`, `bin/`, `build/` per IDE/delegation | Was it actually produced by Gradle? |

**Do not treat folder names as absolute** if the project customized `layout.buildDirectory`, archive names, or test output directories.

### 13.1. Checking classes inside the JAR

```bash
./gradlew jar
jar tf build/libs/ide-wrapper-lab-1.0.0.jar
```

Look for at least:

```text
demo/Main.class
demo/Main$Greeting.class
```

These are **expected entries**, not the complete stdout of `jar tf`. If IDEA compiled only into `out/production` without running Gradle's `jar` task, no fresh JAR appears in `build/libs`.

### 13.2. Limits of checksum comparison

On Unix you can run:

```bash
sha256sum build/libs/ide-wrapper-lab-1.0.0.jar
```

On Windows PowerShell:

```powershell
Get-FileHash build/libs/ide-wrapper-lab-1.0.0.jar -Algorithm SHA256
```

Checksums detect byte differences, yet a differing checksum **does not diagnose the cause**: JARs can vary in timestamps, entry ordering, metadata, or inputs unless reproducible archive settings are configured. For strict comparison, enable archive normalization and reproducible builds, then inspect actual archive contents when hashes differ.

Do not delete artifacts manually to declare a build "clean" if a task writes outputs outside `build/`.

## 14. Why can dependency resolution differ between IDE and CLI?

A project declares:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}
```

CLI and IDE read the same script, yet may diverge due to:

- **Gradle distribution version** if the IDE ignores the Wrapper.
- **Different Gradle User Home**, leading to separate caches, init scripts, and credentials.
- **Offline mode**: the IDE may be offline while the CLI has network access.
- **Proxy/DNS/TLS certificates** or VPN: IDE JVM settings differ from shell/CI.
- **Environment variables/Gradle properties** supplying secrets or different mirror URLs.
- **Dynamic version selectors** like `+` or `latest.release`: two caches may resolve metadata at different timestamps.
- **Changing/SNAPSHOT modules**: the same logical version may have been republished.
- **Repository policies**: `dependencyResolutionManagement`, `pluginManagement`, `repositoriesMode`.
- **Stale project import**: the IDE still holds an older model after build script edits.

### 14.1. Checking Gradle User Home

By default, Gradle User Home lives at `~/.gradle`, though it can be overridden via:

```bash
echo "$GRADLE_USER_HOME"
```

In PowerShell:

```powershell
$env:GRADLE_USER_HOME
```

An empty value means the environment variable is unset, **not that Gradle has no User Home**. The IDE can configure a custom path in its Gradle settings.

Inside User Home you may find:

- Cached Gradle distributions and dependency artifacts.
- `gradle.properties` containing user-level settings.
- `init.gradle` or `init.d/*.gradle` altering repository/plugin policies.
- Daemon logs and internal caches.

**Never publicly post `gradle.properties` or `--info` logs containing secrets.** Before sharing diagnostic logs, strip tokens, passwords, sensitive personal paths, and URLs with embedded credentials.

### 14.2. Commands to inspect the dependency graph

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
```

For section 6's lab, Gradle resolves JUnit and related dependencies from Maven Central for tests. Use `dependencyInsight` to inspect requested vs. selected versions rather than relying only on `build.gradle` or the IDE's External Libraries tree.

If CLI resolves dependencies cleanly while IDE sync fails, check the **IDE Gradle sync log** and repository policies. If CLI fails while the IDE editor shows no red errors, the IDE may simply be showing a **stale cached model**, not proving remote repositories are reachable.

## 15. Annotation processing and generated sources: classic IDE/Wrapper drift

Suppose a project uses an annotation processor (Lombok, MapStruct, Dagger...), a code generation task, or a `protoc`/OpenAPI generator. The Gradle build may declare:

```groovy
dependencies {
    annotationProcessor 'group:processor:version'
    compileOnly 'group:annotations:version'
}
```

This is an **illustrative snippet**; `group:processor:version` is not a real artifact and cannot run verbatim.

In Gradle, `annotationProcessor` populates the processor path of `JavaCompile`. However, an IDE-native compiler needs **compatible annotation processing settings** or must delegate compilation to Gradle to generate code properly. If the IDE merely imports the model without running the generator, generated classes may be missing.

Verification workflow:

1. Identify which task generates sources, e.g., `generateApi` or an annotation processor on `compileJava`.
2. Confirm the task is **wired into `compileJava` via a proper Provider/source directory/task dependency**, not sitting orphaned at root.
3. Run `./gradlew clean compileJava` to prove Gradle regenerates sources cleanly from scratch.
4. In the IDE, delegate builds to Gradle or configure annotation processing per plugin/IDE documentation.
5. Refresh the Gradle model so the IDE picks up plugin-registered generated source directories.
6. Ensure the IDE is not relying on **stale generated files from an earlier build** that are not tracked.
7. Run `./gradlew clean build` in CI to confirm releases require no IDE steps.

**Never commit `build/generated` to hide broken task wiring** unless the project has an explicit, approved policy for version-controlling generated sources.

## 16. Resources and encoding: compile passes, runtime differs

A Java application typically has:

```text
src/main/java/
src/main/resources/
src/test/java/
src/test/resources/
```

The Gradle Java plugin manages `processResources`, `processTestResources`, `classes`, and `testClasses`. IDEs also maintain their own resource root and output directory models.

If `config.properties` sits in `src/main/resources`, Gradle copies it onto the output classpath via `processResources`. However, if the IDE marks a different folder or launches a class with a custom classpath, `ClassLoader.getResourceAsStream("config.properties")` may return `null`.

To diagnose:

```bash
./gradlew clean classes
```

Then check whether the file reached the output classpath. Avoid hardcoding OS paths to `src/main/resources` in Java code, because once packaged into a JAR, resources must be loaded via the classpath.

### Encoding

Even when Gradle's `JavaCompile` sets `options.encoding='UTF-8'`, an IDE-native compiler may use another encoding if workspace settings diverge. In the lab we set UTF-8 explicitly; any IDE building outside Gradle needs compatible settings.

**Do not look only at garbled Vietnamese text in stdout** and conclude compiler bytecode differs: console encoding, fonts, and terminal code pages also affect stdout display.

## 17. Test runners: how JUnit 5 in Gradle differs from an IDE test runner

In the lab:

```groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.10.2'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

When running `./gradlew test`:

- Gradle resolves **`testRuntimeClasspath`**.
- The Gradle `Test` task invokes JUnit Platform.
- Both `@Test` methods in `MainTest` are discovered and run.
- Gradle emits XML/HTML test reports as configured.
- Task behavior applies system properties, JVM args, test filters, `maxParallelForks`, test logging, working directory, and other configured inputs.

An IDE-native runner can execute JUnit Jupiter using imported dependencies, yet:

- It may run only a single test method selected from the editor gutter.
- It may ignore custom filters or settings on the Gradle `Test` task.
- It may use a different classpath, working directory, or JVM args.
- It may show green UI results without producing **Gradle XML/HTML reports**.
- It may use a different JDK than `java.toolchain`.

To match CI behavior, use the **IDE's Gradle test runner** or **run the Gradle `test` task explicitly**.

### 17.1. "No tests found" while the IDE runs tests fine

Check:

1. Is `MainTest.java` inside `src/test/java` or a Gradle-configured test source set?
2. Is the JUnit Jupiter dependency in **`testImplementation`**?
3. Is `test { useJUnitPlatform() }` applied to the right Gradle task?
4. Does `testRuntimeOnly` include the launcher required by your Gradle/JUnit version?
5. Are `filter`, `include`, `exclude`, `--tests`, or custom test task rules excluding the tests?
6. Are classes/methods annotated with `org.junit.jupiter.api.Test`, without accidentally mixing JUnit 4?
7. In a multi-project build, are you running `:app:test` when tests live in `:lib`?
8. Is an IDE-only run configuration executing tests outside Gradle's source set?

Try:

```bash
./gradlew clean test --info
```

Do not add a new test runner or move tests into `src/main/java` just to make them discoverable.

### 17.2. Tests pass in the IDE yet fail in CI

Beyond the test runner itself, inspect:

- Timezone, locale, file separators, case-sensitive filesystems.
- Relative file/resource lookups from the working directory.
- Environment variables and test system properties.
- Execution order and shared mutable state between tests.
- Parallel execution, network-dependent or clock-dependent tests.
- Temp files or databases left behind by earlier runs.
- JDK version/vendor differing from toolchain requirements.

Use deterministic test data, JUnit temp directories, close resources cleanly, and avoid relying on test execution order unless explicitly contracted. Never "patch" CI by dropping `test` from `build`.

## 18. Misunderstandings around build cache, incremental builds, and `UP-TO-DATE`

Gradle uses several optimization mechanisms:

- **Incremental compilation:** compiles only affected sources where possible.
- **Task up-to-date checks:** skips actions when input/output snapshots match.
- **Build cache:** reuses valid outputs of cacheable tasks.
- **Configuration cache:** reuses build configuration state where compatible.
- **IDE internal incremental builder:** an IDE-specific optimization, distinct from Gradle's build cache.

Thus a Gradle run may print:

```text
> Task :compileJava UP-TO-DATE
> Task :test UP-TO-DATE
```

This is an **example of possible outcomes**, not fixed lab stdout. The task skipped executing its action because Gradle verified outputs matched inputs. That **does not mean Gradle bypassed policy**, nor does it prove a clean environment will build successfully from scratch.

### Intentional diagnostic modes

```bash
# Clean baseline of project outputs:
./gradlew clean build --console=plain

# Bypass build cache for this invocation:
./gradlew clean build --no-build-cache --console=plain

# Force re-running task actions for investigation:
./gradlew build --rerun-tasks --console=plain

# Extra logging to inspect build decisions:
./gradlew build --info --console=plain
```

**Do not run `clean` or `--rerun-tasks` on every daily build.** They discard incremental/caching speedups, waste time, and rarely fix broken sources or models. Use them deliberately during diagnostics, then return to normal incremental builds.

`--no-build-cache` does not mean "disable all caches": dependency caches, daemons, configuration caches, and up-to-date checks retain their own behavior. When debugging dependency versions/mirrors, also see `--refresh-dependencies`, without assuming it unconditionally re-downloads every byte.

## 19. Gradle properties, environment, and working directory

The same Wrapper can still behave differently across environments. Consider a build design snippet:

```groovy
// Snippet — illustrates mapping a project property.
def buildMode = providers.gradleProperty('buildMode').orElse('local')

tasks.register('printBuildMode') {
    def mode = buildMode
    doLast {
        println 'buildMode=' + mode.get()
    }
}
```

This is a **task snippet** to add to the lab's `build.gradle`, not a standalone program. With this task:

```bash
./gradlew -q printBuildMode -PbuildMode=cli
```

Stdout:

```text
buildMode=cli
```

In an IDE Gradle run configuration, if you **omit `-PbuildMode=cli`**, the task prints:

```text
buildMode=local
```

The difference is not a Gradle bug: **one invocation passed the parameter and the other did not**.

### `-P` and `-D` are not interchangeable

- `-PbuildMode=ci`: Gradle project property; read with `providers.gradleProperty('buildMode')`.
- `-Ddemo.mode=ci`: Gradle JVM system property (or CLI system property handling); it does not automatically propagate into the JVMs of Application `run` or JUnit `test`.
- Application `run` has its own JVM; configure `applicationDefaultJvmArgs` or `tasks.named('run', JavaExec) { systemProperty ... }` to pass values into the app.
- JUnit `test` also spawns a forked JVM; configure `Test.systemProperty` if tests read system properties.

Never assume an environment variable present in the IDE is set in a new terminal or vice versa. Inspect run configurations and task/Gradle JVM environments directly; never print passwords or tokens.

### Working directory

A Java program calling:

```java
Path.of("data/input.txt")
```

resolves relative paths against the **running JVM's working directory**. An IDE-native run configuration may set a different working directory than Gradle `run` or `test`. For classpath resources, use the classpath resource API; for project files, pass paths explicitly via task inputs/properties instead of relying on an implicit CWD.

When comparing runs, record the **Gradle invocation root**, **project path**, and **Java process working directory**. Align all of them whenever a program genuinely depends on CWD.

## 20. Multi-project builds: running the wrong module also creates "different builds"

In a multi-module project:

```text
root/
├── settings.gradle
├── lib/build.gradle
└── app/build.gradle
```

You can run:

```bash
./gradlew build
./gradlew :app:build
./gradlew :lib:test
```

These **are not always the same set of tasks**:

- `./gradlew build` from root applies task name matching across subprojects defining `build`, per Gradle task resolution rules.
- `./gradlew :app:build` targets only `:app`'s `build` task along with its dependencies in the task graph.
- `./gradlew :lib:test` requests tests solely for `:lib`.

An IDE may open `:app` standalone or run only `:app`'s Run Configuration, so an IDE "Build Project" may not equal a full repo `build`. When reporting errors, always state the **full task path** `:module:task`.

### Composite / included builds

If a build uses `includeBuild('build-logic')`, Gradle manages multiple build scopes. IDE imports may recognize each included build, yet task views, working directories, and settings of included builds require separate inspection. Do not confuse the root Gradle Wrapper with a Wrapper inside an independent included build.

## 21. Differences in annotation/code generation and plugin tasks

When a Gradle plugin registers custom tasks such as:

```text
generateOpenApiSources
compileJava
processResources
test
checkstyleMain
jacocoTestReport
shadowJar
```

an IDE-native compiler may omit many of those tasks. IDE imports normally understand Gradle source sets, yet **there is no guarantee that IDE "Build Project" reproduces a custom plugin's full build lifecycle**.

For parity, ensure:

1. Generator tasks are wired into downstream tasks using proper Providers/inputs/outputs.
2. `./gradlew clean build` proves sources are regenerated cleanly from scratch.
3. The IDE delegates appropriately, or developers invoke specific Gradle tasks.
4. No one relies on stale generated files left behind in the workspace.
5. Libraries are never added manually to IDE-only classpaths instead of Gradle `dependencies`.

A classic failure pattern: `compileJava` succeeds in Gradle because a generator emits `GeneratedApi`; IntelliJ's native builder reports a missing class even though Gradle `build` passes. That signals you need to check source roots, generator integration, or delegation—not that `GeneratedApi.java` itself is broken.

## 22. Step-by-step divergence analysis workflow

When someone reports "IDE is green, CLI is red" or "CLI is green, IDE is red," follow these steps before wiping caches.

### Step 1: confirm identical sources

- Verify the exact same Git commit/branch and saved worktree.
- Check build scripts, `settings.gradle(.kts)`, TOML version catalogs, `gradle.properties`, and Wrapper files.
- Verify no Java files in the editor have **unsaved changes**.
- If CI builds from a clean checkout, check for untracked local files that the build is reading.

### Step 2: record what actually executed

- CLI: `./gradlew :app:build --console=plain`.
- IDE: inspect the Gradle run configuration/task view and console; did `:app:build` actually run?
- Do not compare `Build Project` to `build` if it only ran `classes`.
- Do not compare running one IDE test to all JUnit tests in Gradle `test`.

### Step 3: verify the Gradle distribution

- Run `./gradlew --version` in a terminal.
- Ensure IDE Distribution is set to the Wrapper, not a local install.
- Inspect the committed `gradle/wrapper/gradle-wrapper.properties`.

### Step 4: compare JDKs and toolchains

- Run `java -version`, `./gradlew --version`, `./gradlew javaToolchains`.
- Check the IDE's Gradle JVM / Gradle JDK.
- Check the IDE's Project SDK / Java language level.
- Check `java.toolchain` and `options.release` in the build scripts.
- If using daemon criteria, verify criteria files/scopes match.

### Step 5: compare dependencies and repositories

- Run `./gradlew dependencies --configuration testRuntimeClasspath`.
- Is the IDE in offline mode or missing proxy credentials?
- Do both share the same Gradle User Home, init scripts, and `gradle.properties`?
- Are dynamic versions, changing modules, or dependency lockfiles involved?

### Step 6: compare tests and artifacts

- Compare Java stdout when running the **Gradle `run` task**.
- Compare test/failure/skipped counts in Gradle XML reports.
- Check class bytecode target with `javap`.
- Verify whether JAR/distribution tasks actually executed.
- Check for missing generated sources/resources.

### Step 7: clean selectively only with a reason

- Run `clean` when suspecting stale outputs cause divergence.
- Reload the Gradle model right after editing build scripts.
- Run `--refresh-dependencies` when suspecting stale metadata/dependency caches.
- Run `--rerun-tasks` when forcing Gradle to re-execute actions during diagnostics.
- Avoid wiping all of `~/.gradle` or `.idea` reflexively; they hold configs, caches, and state you should not discard lightly.

### Step 8: create a minimal reproduction case

Record the **exact command**, Gradle/JDK versions, OS, task path, source commit, and secret-scrubbed logs. Whenever one machine passes and another fails, compare those facts before changing Java code.

## 23. Symptom → Cause → Fix table

| Symptom | Common cause | Inspection/fix |
| --- | --- | --- |
| IDE Build Project passes, Wrapper `build` fails tests | IDE only compiled without running the JUnit suite | Run Gradle `test` or `build` inside the IDE. |
| IntelliJ `Build Project` passes yet no fresh JAR appears | Delegated action only ran `classes` or used IDE compiler | Explicitly run Gradle `jar` or `build`. |
| IDE `Main` run passes, CI fails on generated sources | IDE used stale generated files or a different task graph | Wire generator into `compileJava`; verify with `clean build`. |
| CLI `./gradlew build` passes, IDE flags missing JUnit | IDE model unrefreshed or import missed dependencies | Reload Gradle Project, check sync logs, do not add IDE-only JARs. |
| IDE reports `Unsupported class file major version` | Gradle/plugin/IDE JVM cannot run loaded bytecode | Check Gradle distribution, JVM, and plugin compatibility. |
| Gradle reports missing Java 17 toolchain | JDK 17 missing or resolver unconfigured | Install/provision JDK 17 properly; check `javaToolchains`. |
| IDE compiles Java 21 APIs while Gradle errors | IDE Project SDK differs from toolchain/`--release` | Align IDE language level or delegate builds to Gradle. |
| CLI tests pass while IDE-native tests fail | Runner classpath, JVM args, working dir, or filters differ | Switch to Gradle test runner or align IDE runner settings. |
| CLI resolves JUnit while IDE sync fails | Offline mode, proxy/certs, User Home, Gradle JVM mismatch | Check IDE Gradle sync logs, repository settings, credentials. |
| IDE works yet CI lacks an environment variable | Local run configuration set machine-specific env vars | Declare controlled CI secrets/env and validate early. |
| Gradle reports `UP-TO-DATE` while IDE recompiled | Different caching/incremental engines | Inspect inputs/outputs/task graph; do not treat as an error. |
| Resource file found only when running from IDE | Different working directory or resource outside sourceSet | Load as classpath resource or declare explicit task inputs/paths. |
| Java tests green in IDE, Gradle reports `No tests found` | Different runner, source sets, filters, or missing `useJUnitPlatform` | Check `Test` task, JUnit deps, packages, and file placement. |
| Gradle Wrapper version differs from IDE Gradle task | IDE points to a local distribution | Select Wrapper in IDE settings; inspect settings/logs. |
| `gradle build` passes while `./gradlew build` fails | Global Gradle differs from Wrapper | Use Wrapper as baseline; check deprecations/plugin compatibility. |
| Fails on Windows, passes on macOS | Path separators, line endings, case sensitivity | Never hardcode `:` in Windows classpaths; use Gradle file APIs. |
| IDE opened submodule and misses project dependencies | Opened subproject instead of root `settings.gradle` | Open root build, reload model, use proper task paths. |
| `java -jar app.jar` fails after Gradle build passes | JAR lacks `Main-Class` manifest or runtime deps | Use `run`, `installDist`, or configure proper packaging. |

**Rule for fixing:** fix the **proven root cause**; never add duplicate IDE-only dependencies or strip tests from CI just to make both lights turn green.

## 24. Establishing the Wrapper as the team's build contract

Strong conventions for a Java project:

1. **Commit all Wrapper files**, including `gradle-wrapper.jar`; review version upgrades and verify sources.
2. **Declare the Java toolchain** in the build definition rather than relying on arbitrary IDE JDKs.
3. **Pin dependency/plugin versions** or use version catalogs/BOMs/controlled locking.
4. **Centralize repository policy** in `settings` for multi-module builds; never depend on an individual's `mavenLocal()`.
5. **Document one canonical build command** in README, e.g., `./gradlew clean build` for clean verification.
6. **CI runs the canonical command** (or documented task set), never "build via IDE" inside pipelines.
7. **IDEs import from Gradle**, use the Wrapper and compatible JDKs, and delegate key tasks for parity.
8. **Tasks declare accurate inputs/outputs and dependencies**, keeping code generation and resource processing reproducible.
9. **Test runners, locale/timezone, env, and working directories** are configured explicitly for environment-sensitive tests.
10. **Review artifacts and test reports**, not merely `BUILD SUCCESSFUL`.

Wrapper security also matters: `gradle-wrapper.jar` is executable code run during builds. Verify Wrapper JAR integrity/checksums and use `distributionSha256Sum` in Wrapper properties when project policy requires distribution verification. Never bypass TLS or checksum checks for speed.

### Sample CI command

On a runner provisioned with compliant JDKs:

```bash
./gradlew --version
./gradlew clean build --console=plain
```

In practice, archive test reports, JUnit XML, and JAR artifacts as CI outputs. If the team wants checkstyle/integrationTest/coverage beyond `build`, wire them into `check` or list them explicitly in the CI command:

```bash
./gradlew clean build integrationTest --console=plain
```

**`integrationTest` only works if the project defines that task.** It is an example of an extended CI policy, not a default Gradle Java task.

## 25. Parity reporting template for a pull request

A PR reporting "IDE green, Gradle red" should include:

```text
Source revision:       exact commit / branch
Root build:            root path containing settings.gradle
Wrapper Gradle:        ./gradlew --version
Gradle JVM:            JDK used by the daemon
Java toolchain:        17, via ./gradlew javaToolchains
CLI task:              ./gradlew clean build --console=plain
IDE:                   IntelliJ / Eclipse / VS Code + version
IDE distribution:      Wrapper / local installation
IDE build runner:      Gradle / IDE-native
IDE test runner:       Gradle / IDE-native
IDE task executed:     build / classes / test / run ...
Discrepancy:           specific test/JAR/bytecode/dependency/error
Evidence:              secret-scrubbed logs + test reports
```

This template makes bugs reproducible instead of attaching a screenshot of "Build succeeded" in the IDE. **Never expose tokens, passwords, private addresses, or full personal paths** unrelated to diagnostics.

### Pre-merge verification workflow

```mermaid
flowchart TD
    A["IDE reports build succeeded"] --> B["Identify which task actually ran"]
    B --> C["Run the same task via Wrapper"]
    C --> D{"Results match?"}
    D -->|"Yes"| E["Run release check: clean build + QA tasks"]
    D -->|"No"| F["Compare Wrapper/JDK/toolchain/env/cache"]
    F --> G["Compare test reports/artifacts/Gradle logs"]
    G --> H["Fix root cause, re-run both sides"]
    H --> D
    E --> I["CI verifies, review, and merge"]
```

## 26. Self-check exercises with answers

**Question 1.** Why doesn't a green IntelliJ IDEA **Build Project** guarantee `./gradlew build` is green?

**Answer:** Build Project may use the internal compiler or invoke Gradle `classes`; `build` also executes verification/tests and other tasks wired into the graph.

**Question 2.** Do `gradle build` and `./gradlew build` guarantee the same Gradle version?

**Answer:** No. `gradle` uses the distribution on `PATH`; the Wrapper uses the version pinned by the project.

**Question 3.** Does the Wrapper automatically guarantee the Java compiler is JDK 17?

**Answer:** No. The Wrapper pins the Gradle distribution; use `java.toolchain` or proper `JavaCompile` settings to pick the JDK/language target.

**Question 4.** Is having IDE Gradle JVM 21 while `java.toolchain=17` necessarily a conflict?

**Answer:** No. The daemon can run on JDK 21 while `JavaCompile` uses JDK 17 when supported and available via Gradle/Java toolchains.

**Question 5.** In the lab, which command actually executes the two JUnit test methods?

**Answer:** `./gradlew test`, or `./gradlew build` since the Java plugin wires `test` into `check`, given configured JUnit Platform and dependencies.

**Question 6.** `./gradlew classes` reports `BUILD SUCCESSFUL`. Have the two test methods passed?

**Answer:** Cannot conclude that; `classes` is not the `test` task.

**Question 7.** In the lab, what is Java stdout from `./gradlew -q run`?

**Answer:**

```text
Hello, Gradle & IDE!
Items=2
```

**Question 8.** Does `javac --release 17` automatically resolve JUnit dependencies declared in `build.gradle`?

**Answer:** No. Standalone `javac` does not read Gradle build definitions; compiling Java tests requires passing the right classpath manually.

**Question 9.** After `./gradlew build`, the JAR fails to run via `java -jar`. Is the Gradle build definitely broken?

**Answer:** No. A standard JAR may lack a `Main-Class` manifest or bundled runtime dependencies; `run`/distributions launch it differently.

**Question 10.** Is IntelliJ/VS Code's editor "Run Main" equivalent to the Gradle `run` task?

**Answer:** Not by default. It may use an IDE-native classpath, JDK, and working directory; inspect the run configuration.

**Question 11.** Eclipse Project Build passes while Buildship's Gradle `build` task fails. Which outcome should CI trust?

**Answer:** CI uses the official Gradle Wrapper/tasks; fix the failure on the Gradle task and align the IDE compiler setup.

**Question 12.** Why might the IDE highlight JUnit imports in red even though CLI `./gradlew test` passes?

**Answer:** The IDE model may need a refresh, offline mode may be enabled, or Gradle JVM/repositories/certificates/caches may differ; inspect the sync log.

**Question 13.** When comparing test outcomes, is checking the IDE's green checkmark enough?

**Answer:** No. Check executed test counts, test runner, filters, JVM args, and Gradle XML/HTML reports.

**Question 14.** Do `--rerun-tasks` and `--refresh-dependencies` serve the same purpose?

**Answer:** No. `--rerun-tasks` forces task actions to re-run; `--refresh-dependencies` re-validates dependency metadata/artifacts against repositories.

**Question 15.** Does `--no-build-cache` disable every cache in Gradle?

**Answer:** No. It applies specifically to the build cache; up-to-date checks, dependency cache, and configuration cache operate separately.

**Question 16.** After adding a `generateSources` task, the IDE native build misses a generated class. Should you immediately commit `build/generated`?

**Answer:** No. Check producer–consumer task wiring, source sets, IDE sync, and Gradle delegation first.

**Question 17.** What error can a mismatch between `options.release=17` and Project SDK 21 cause?

**Answer:** The IDE-native compiler may permit newer Java APIs that Gradle's `javac --release 17` rejects. Align the language level or delegate builds to Gradle.

**Question 18.** Why might a CI runner fail while an IDE terminal succeeds using the exact same Wrapper?

**Answer:** Source commit, environment, proxy, credentials, JDK/toolchain, User Home, OS, caches, or working directory can differ; compare actual conditions.

**Question 19.** Which command helps inspect which Java toolchains Gradle discovers?

**Answer:** `./gradlew javaToolchains` lists detected toolchain installations; combine with `compileJava --info` and build configuration to determine which compiler ran.

**Question 20.** What should you run in an IDE for an exact parity comparison with `./gradlew :app:build` in a multi-project build?

**Answer:** Run **Gradle task `:app:build`** in the IDE via the Wrapper, with matching arguments and environment, rather than a generic "Build Workspace" button with unclear task scope.

## 27. Official References

- [Gradle — The Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): Wrapper files, pinning Gradle version, running on Linux/Windows, integrity verification.
- [Gradle — Gradle in IDEs](https://docs.gradle.org/current/userguide/gradle_ides.html): integration with IntelliJ IDEA, Eclipse Buildship, VS Code, and other IDEs.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): Gradle daemon JDK, Java compiler/toolchain, `--release`, IDE setup.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `compileJava`, `classes`, `test`, `jar`, `build`, output conventions.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, distributions, main class.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): `Test` task, JUnit Platform, test reports, and filters.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task output caching vs. up-to-date checking.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): input/output tracking and up-to-date status.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): reusing configuration state, compatibility requirements.
- [IntelliJ IDEA — Gradle settings](https://www.jetbrains.com/help/idea/gradle-settings.html): Distribution=Wrapper, Gradle JVM, Build and run using, Run tests using.
- [IntelliJ IDEA — Testing in Gradle](https://www.jetbrains.com/help/idea/work-with-tests-in-gradle.html): Gradle vs. IntelliJ test runners.
- [Visual Studio Code — Java build tools](https://code.visualstudio.com/docs/java/java-build): Gradle for Java, Gradle Build Server, Gradle Tasks, and test delegation.
- [Eclipse Buildship](https://projects.eclipse.org/projects/tools.buildship): importing/refreshing Gradle projects, connecting Eclipse to Gradle.

**Conclusion:** A **"green IDE build"** is meaningful only when you know **which compiler, test runner, Gradle distribution/JDK, and tasks** actually ran. The **Gradle Wrapper** is the right baseline for CI and teams because it pins the Gradle distribution inside the repository, yet it must be paired with a **Java 17 toolchain**, **identical task graphs**, **consistent dependency/environment policies**, and **real artifact/test report comparison**. The most reliable parity check is running **the exact same Gradle task via the Wrapper** in both terminal and IDE, then diagnosing any remaining gap from concrete build data rather than trusting a green checkmark alone.
