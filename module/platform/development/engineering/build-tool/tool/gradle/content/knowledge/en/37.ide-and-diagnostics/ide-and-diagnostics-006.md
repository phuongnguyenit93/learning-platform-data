# Diagnosing Differences Between IDE, Terminal, and CI in Gradle Projects

## 1. The Practical Problem and Right Mindset

A Java/Gradle repository can **run successfully from the IDE's Run button**, fail when invoking `./gradlew test` in a terminal, and then fail with a different error when GitHub Actions or GitLab CI runs `clean check`. This **does not mean Gradle or the IDE is buggy**: the three environments can differ in **Gradle version, Gradle JVM, Java toolchain, project SDK, task graph, environment variables, plugin/dependency repositories, local caches, filesystem, and test runner**.

For example:
- IntelliJ IDEA uses the **IDE compiler**, whereas CI runs the actual `JavaCompile` task.
- Java on the shell `PATH` is 21, the Gradle daemon runs JDK 17, while the Gradle toolchain for the app is 17.
- Clicking Run in the IDE launches `demo.Main` directly, bypassing Gradle `application.run` and the Java system properties configured in the build script.
- CI starts with a clean checkout without the cached JARs and plugins already downloaded on a laptop.
- A developer has `~/.gradle/gradle.properties`, custom init scripts, or Maven credentials, whereas the CI runner does not.
- Windows filesystems are typically case-insensitive while Linux CI is case-sensitive; `gradlew` may have CRLF line endings or lack the executable bit.
- The developer runs only one JUnit test method; CI runs `check` covering all tests, codegen, static analysis, or integration suites.

**Diagnostic rule:** before changing source code, align **the same Git commit, the same Gradle Wrapper, the same task/arguments, the same Java toolchain, and the same input contract**. Then change **one variable at a time** to isolate where the divergence lies.

### 1.1. Lesson Objectives

You will:
1. Distinguish IDE Sync/Build/Run/Test from Gradle tasks.
2. Identify exactly which JDK runs Gradle and which JDK runs the Java app/tests.
3. Build a Java 17 lab with deterministic output to test IDE/terminal/CI parity.
4. Set up the Gradle Wrapper, Kotlin DSL / Groovy DSL, and GitHub/GitLab CI.
5. Compare environment variables, Gradle User Home, repositories, caches, OS, and task graphs.
6. Use `--version`, `javaToolchains`, `--info`, `--stacktrace`, `--dry-run`, and `--profile` for their proper purposes.
7. Apply a symptom table and a handoff-ready reproduction workflow for teammates.

## 2. Diagram of Three Environments Running the Same Project

```text
             Same Git revision and committed Gradle project
                                |
        +-----------------------+-----------------------+
        |                       |                       |
  IntelliJ / Eclipse        Terminal                 CI runner
        |                       |                       |
  IDE Gradle JVM            JAVA_HOME               Runner JDK
  IDE Project SDK           PATH                    Container OS
  IDE internal builder      ./gradlew or gradle     Wrapper invocation
  Gradle Tool Window        Shell profile           CI variables
  IDE test runner           User init scripts       Fresh caches
        |                       |                       |
        +-----------------------+-----------------------+
                                |
                    Gradle distribution (Wrapper)
                    Settings, plugins, project scripts
                    Java toolchain, repositories
                    Tasks, inputs, outputs, tests
                                |
                       Build result / artifacts
```

**Identical source code is not enough to guarantee an identical build.** Gradle build logic is executable code in Settings, scripts, and plugins; if one environment loads different init scripts or plugin versions, both configuration and task behavior can diverge before any Java source compiles.

### 2.1. What to Record

| Attribute | IDE | Terminal | CI |
| --- | --- | --- | --- |
| Git SHA | IDE VCS/`git rev-parse HEAD` | `git rev-parse HEAD` | Job checkout/ref |
| Gradle distribution | IDE Gradle Distribution | `./gradlew --version` | Wrapper in CI |
| Gradle JVM/daemon | IDE Gradle JVM/daemon criteria | `./gradlew --version` | Same command on runner |
| Java compiler/test JVM | Gradle toolchain or IDE SDK | `javaToolchains`/task configuration | `javaToolchains` |
| Task executed | IDE Sync, Build, Run, Gradle Tool Window | CLI task path | CI YAML task path |
| Environment | IDE process/Run config | Shell vars | Job/step vars |
| User Home | Local user caches/init scripts | `GRADLE_USER_HOME` | CI user home/cache |
| Dependency source | Cache/proxy/repo | Cache/proxy/repo | Mirrors/secrets/network |
| OS/fs | Developer host | Developer shell | Linux/macOS/Windows runner |
| Incremental state | Warm IDE builds | Warm/cold | Often fresh checkout |

Do not conclude "CI differs from IDE" without **exact commands**. IDE **Sync** imports the project model without necessarily running `test`. IDE **Build Project** may invoke an internal compiler rather than Gradle `classes`. CI commonly runs `./gradlew clean check`, a larger task graph.

## 3. Baseline Step: Use the Gradle Wrapper Everywhere

### 3.1. System Gradle Is Not the Gradle Wrapper

```bash
# Run the Gradle distribution pinned in the repository:
./gradlew --version
./gradlew clean check

# Run Gradle installed on PATH; this may be a different version:
gradle --version
gradle clean check
```

Use `./gradlew` on Linux/macOS, `.\gradlew.bat` on Windows PowerShell, or `gradlew.bat` in Command Prompt. IntelliJ should choose the distribution from `gradle-wrapper.properties`; CI runs the exact Wrapper files committed to the repo.

### 3.2. Required Files

```text
root/
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

`gradle-wrapper.properties` contains `distributionUrl` and optionally `distributionSha256Sum` to verify the ZIP. Do not invent a checksum for a distribution: obtain it from the official release source when configuring. On a root build with a Wrapper, you can upgrade via the root `wrapper` task using a tested Gradle version, then commit the changes.

**Important:** running `./gradlew --version` from both terminal and CI confirms the actual Gradle distribution; seeing "Gradle" in the IDE tool window does not prove it uses the same distribution if "Specified location" is selected.

### 3.3. Checking Gradle Version Drift

When the IDE runs a different Gradle version than the Wrapper, you may encounter:
- `Could not find method ...` due to Gradle API changes.
- Incompatible Kotlin DSL generated accessors or plugin DSL.
- Warnings/deprecations in one version becoming errors in another.
- A plugin version requiring a newer Gradle release.
- Different cache formats making initial builds slower.

Fix by **aligning the distribution** before randomly upgrading or downgrading plugin versions. Do not change the Gradle Wrapper just to accommodate a misconfigured IDE.

## 4. Gradle JVM, Java Toolchain, Project SDK, and Java on PATH

At least four distinct concepts must be kept separate:

| JDK/JVM | What It Runs | How to Inspect |
| --- | --- | --- |
| Shell Java | `java` and `javac` from `PATH`/`JAVA_HOME`. | `java -version`, `javac -version` |
| Gradle JVM/daemon | Runs Gradle, Settings, build scripts, and plugins. | `./gradlew --version`, IDE Gradle JVM, daemon criteria. |
| Java toolchain | `JavaCompiler`/test launcher/application launcher used by Gradle tasks. | `./gradlew -q javaToolchains` and `java.toolchain`. |
| IDE Project SDK | IDE internal compiler/Run Main when not delegated. | Project Structure and Run Configuration. |

**The Gradle JVM does not have to match the Java toolchain.** A Gradle daemon running on JDK 21 can still use a **Java 17 compiler/launcher** via a toolchain; conversely, an IDEA Project SDK of 17 does not guarantee the Gradle daemon runs on 17 if the IDE Gradle JVM is set differently.

### 4.1. Three Essential Commands

```bash
java -version
./gradlew --version
./gradlew -q javaToolchains
```

- `java -version` shows the JVM picked by the shell.
- `./gradlew --version` shows the Gradle version and JVM/runtime metadata (how launcher/daemon are displayed varies by Gradle version).
- `javaToolchains` lists JDKs detected/provisioned by Gradle and their details; **it does not imply every task selects the same JDK**.

The IDE may use its own Gradle JVM setting, `org.gradle.java.home`, or **Daemon JVM criteria** if configured by the build. Do not assume changing `JAVA_HOME` alone suffices to switch the actual daemon JVM.

### 4.2. Java 17 Toolchain

Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

Groovy DSL:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This toolchain is used by Gradle Java-related tasks to compile/test/run with Java 17. It does not turn `java` on `PATH` into version 17; it does not alter the IDE Project SDK; nor does it force arbitrary custom `Exec` tasks to use the toolchain.

## 5. IntelliJ IDEA: Three Settings to Reconcile

Go to **Settings/Preferences → Build, Execution, Deployment → Build Tools → Gradle** (names/menus may vary by IDE version):

1. **Distribution**: choose `gradle-wrapper.properties` rather than an installed Gradle in an arbitrary directory.
2. **Gradle JVM**: choose a compatible JDK and compare with the daemon JVM on terminal/CI.
3. **Build and run using / Run tests using**: choose **Gradle** when you need parity with `./gradlew build` and `./gradlew test`.

Per IntelliJ docs, "Build and run using IntelliJ IDEA" uses the IDE's internal incremental compiler, which can be faster for some Java/Kotlin projects yet omits Gradle-specific build processing. "Run tests using IntelliJ IDEA" can differ from Gradle `Test` task configuration.

### 5.1. IDE Sync Differs from Build

**Gradle Sync/Reload All Gradle Projects**: imports the Gradle project model, source sets, plugins, dependencies, and run configurations. A passing sync **does not prove** `./gradlew clean check` or `:app:compileJava` passes.

**IDE Build Project**: may route through the IntelliJ compiler if configured; generated source tasks, annotation processors, and Gradle plugin tasks may not execute as Gradle would.

**Gradle Tool Window → `:test`/`:check`/`:run`**: executes Gradle tasks, closer to the CLI, though Gradle JVM and environment still need verification.

### 5.2. IDE Run Main Differs from Gradle `application:run`

An IntelliJ Run Configuration specifies:
- Main class.
- Module/classpath.
- Project SDK/JRE.
- VM options and program arguments.
- Working directory and environment variables.

Gradle `run` is a `JavaExec` task that can define `mainClass`, classpath, `jvmArgs`, `systemProperty`, toolchain, and dependencies on other Gradle tasks. The two execution paths can print different outputs simply because **a Java system property is passed in only one path**, with nothing broken in the source code.

### 5.3. IDE Test Runner Differs from Gradle `Test` Task

Settings inside `tasks.test { ... }` such as `useJUnitPlatform()`, `systemProperty`, `jvmArgs`, `testLogging`, test filters, environment, and task dependencies are not necessarily applied by IntelliJ's internal runner. If tests run in the IDE yet CI finds no JUnit 5 tests, first check **Run tests using Gradle** and verify JUnit/launcher dependencies.

## 6. Complete Java 17 Demo to Verify All Three Environments

This example is a Java application project with JUnit 5. The program prints a greeting, the Java runtime major version, and an `app.mode` property. **It does not print paths or secrets**, giving deterministic expected stdout. Create a separate directory; do not modify a production Gradle project just to run the lab.

### 6.1. Directory Tree

```text
gradle-environment-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/
    ├── main/java/demo/
    │   ├── Message.java
    │   └── Main.java
    └── test/java/demo/
        └── MessageTest.java
```

Requires a JDK 17-compatible Gradle Wrapper and an available or provisionable Java 17 toolchain. The demo does not rely on Java 21 APIs or environment-specific paths. If no Wrapper exists yet, generate it using the root `wrapper` task with a trusted Gradle installation and commit the files.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "gradle-environment-lab"
```

### 6.2. `build.gradle.kts`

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
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}

tasks.test {
    useJUnitPlatform()
}

tasks.named<JavaExec>("run") {
    systemProperty(
        "app.mode",
        providers.gradleProperty("appMode").orElse("dev").get()
    )
}
```

- `application` registers `run`, applies the Java plugin, and wires the Java source classpath.
- Toolchain 17 tells Java-related Gradle tasks to select JDK 17.
- `tasks.test.useJUnitPlatform()` runs JUnit Jupiter tests under Gradle.
- `providers.gradleProperty("appMode")` reads Gradle's `-PappMode`, defaulting to `dev`.
- `JavaExec.systemProperty("app.mode", ...)` forwards the Gradle project property into the Java application's JVM. **Gradle `-PappMode` is not by itself equivalent to JVM `-Dapp.mode`.**

### 6.3. `src/main/java/demo/Message.java`

```java
package demo;

import java.util.Objects;

public final class Message {
    private Message() {
    }

    public static String greeting(String name) {
        return "Hello, " + Objects.requireNonNull(name).strip() + "!";
    }
}
```

### 6.4. `src/main/java/demo/Main.java`

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
            "GREETING=" + Message.greeting(" Gradle ")
        );
        System.out.println(
            "JAVA_MAJOR=" + Runtime.version().feature()
        );
        System.out.println(
            "APP_MODE=" + System.getProperty("app.mode", "dev")
        );
    }
}
```

### 6.5. `src/test/java/demo/MessageTest.java`

```java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

public class MessageTest {
    @Test
    void stripsWhitespace() {
        assertEquals(
            "Hello, Gradle!",
            Message.greeting(" Gradle ")
        );
    }
}
```

### 6.6. Compiling/Running Using JDK 17 Alone

```bash
mkdir -p manual-out
javac --release 17 -d manual-out \
  src/main/java/demo/Message.java \
  src/main/java/demo/Main.java
java -cp manual-out demo.Main
```

When `java` is Java 17 and no extra JVM property is passed, **exact program stdout**:

```text
GREETING=Hello, Gradle!
JAVA_MAJOR=17
APP_MODE=dev
```

`javac --release 17` targets Java 17 bytecode/API; it **does not force** the `java` launcher on `PATH` to be version 17. If Java 21 executes the classes, `JAVA_MAJOR` prints `21`. This is a very helpful check to distinguish compiler target from runtime launcher.

Running Java standalone with the JVM property:

```bash
java -Dapp.mode=ci -cp manual-out demo.Main
```

With a Java 17 launcher, output:

```text
GREETING=Hello, Gradle!
JAVA_MAJOR=17
APP_MODE=ci
```

### 6.7. Running via the Gradle Wrapper

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew clean check
./gradlew -q run
```

Output of `demo.Main` when Gradle `run` uses the Java 17 toolchain:

```text
GREETING=Hello, Gradle!
JAVA_MAJOR=17
APP_MODE=dev
```

Running with the project property:

```bash
./gradlew -q run -PappMode=ci
```

Program output:

```text
GREETING=Hello, Gradle!
JAVA_MAJOR=17
APP_MODE=ci
```

Do not hardcode full Gradle task logs: `UP-TO-DATE`, `FROM-CACHE`, or JUnit dependency download output can vary. The lines in the text blocks above are the exact stdout printed by the Java program when Java 17 requirements are satisfied.

### 6.8. Reproducing the Divergence in IntelliJ

1. Import the project as a Gradle project and choose the Wrapper.
2. Select a compatible Gradle JVM.
3. Open the Gradle Tool Window, run `run`, and add Gradle argument `-PappMode=ci`: `APP_MODE=ci`.
4. Create an **IntelliJ Application Run Configuration** running `demo.Main` directly with no VM options: `APP_MODE=dev`, even though Gradle CLI just printed `ci` with `-PappMode=ci`.
5. Add VM option `-Dapp.mode=ci` in the internal Run Configuration: `APP_MODE=ci`.
6. If the internal Run uses JDK 21 instead of toolchain 17, `JAVA_MAJOR=21`; switch the Run Configuration JRE or delegate to Gradle to verify.

**Takeaway from the lab:** the same source and class name, yet different **executors/JDKs/JVM properties** are enough to produce different outputs. Do not edit `Main.java` when the difference actually lies in the Java Run Configuration.

## 7. Groovy DSL Equivalent for the Same Java 17 Demo

Keep the three Java files unchanged; replace `settings.gradle.kts` with **`settings.gradle`**:

```groovy
rootProject.name = 'gradle-environment-lab'
```

Replace `build.gradle.kts` with **`build.gradle`**:

```groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.Main'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.named('run', JavaExec) {
    systemProperty(
        'app.mode',
        providers.gradleProperty('appMode').orElse('dev').get()
    )
}
```

The command `./gradlew -q run -PappMode=ci` still produces the three output lines `GREETING=Hello, Gradle!`, `JAVA_MAJOR=17`, `APP_MODE=ci` when the toolchain is available. Kotlin and Groovy are two **build script syntax options**, not contents to paste into the same file.

## 8. CI Parity: GitHub Actions

To match the terminal, CI must use the same Gradle Wrapper and Java toolchain. Example **`.github/workflows/verify.yml`**:

```yaml
name: Gradle IDE terminal CI parity

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source revision
        uses: actions/checkout@v4

      - name: Install JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Configure Gradle
        uses: gradle/actions/setup-gradle@v4

      - name: Identify Java and Gradle environment
        run: |
          java -version
          ./gradlew --version
          ./gradlew -q javaToolchains

      - name: Compile and run tests
        run: ./gradlew --no-daemon --console=plain clean check

      - name: Run app with controlled property
        run: ./gradlew -q run -PappMode=ci
```

- `setup-java` installs JDK 17 on the runner; the Gradle toolchain is still selected by Gradle per configuration.
- `setup-gradle` handles Gradle setup and caching per action behavior.
- `contents: read` suffices for checkout/verify; **no publishing secrets needed**.
- `--no-daemon` in automation does not necessarily prevent a **single-use daemon** that Gradle may spawn due to JVM requirements.
- `@v4` action refs illustrate major tags. For supply-chain security in production, pin **reviewed full action commit SHAs** and update per policy.

When CI has JDK 17 installed, the Gradle Wrapper fetches the distribution, and JUnit dependencies resolve/cache, running `-PappMode=ci` must print the exact three lines from Section 6.7. If network access is blocked or Wrapper checksum verification fails, the build fails **before running Java code**.

### 8.1. Equivalent GitLab CI

```yaml
stages:
  - verify

verify_java_gradle:
  stage: verify
  image: eclipse-temurin:17-jdk
  script:
    - java -version
    - ./gradlew --version
    - ./gradlew -q javaToolchains
    - ./gradlew --no-daemon --console=plain clean check
    - ./gradlew -q run -PappMode=ci
```

The image describes only the base JDK runtime; network/truststore/repos and an executable Wrapper on the Linux runner are still required. Production can pin container image digests. If the runner operates in a restricted network, pre-provision Gradle distributions and dependencies from an approved mirror instead of disabling TLS.

## 9. Comparing Tasks and Arguments Accurately Between IDE and CLI

| IDE Operation | Closest CLI Equivalent | Difference to Keep in Mind |
| --- | --- | --- |
| Gradle Tool Window `run` | `./gradlew run` | IDE Gradle JVM/env may still differ. |
| Gradle Tool Window `test` | `./gradlew test` | Test filters and args must match. |
| Gradle Tool Window `check` | `./gradlew check` | Check exact project/module. |
| IDE Reload/Sync | No exact CLI equivalent | Imports model only; not a full test. |
| IDE internal Build Project | Not identical to `./gradlew classes` | Different compiler/codegen handling. |
| IntelliJ internal Run Main | Closer to `java -cp ... demo.Main` | Own VM args/JDK/classpath/working dir. |
| IDE running one JUnit method | `./gradlew test --tests ...` | CI `check` usually runs more tests. |
| Gradle Tool Window `:app:test` | `./gradlew :app:test` | Root vs. subproject task paths must match. |

In a multi-project build, `:app:run` is not `:run` at the root. To inspect the task graph:

```bash
./gradlew projects
./gradlew tasks --all
./gradlew test --dry-run
```

`--dry-run` shows scheduled tasks **without executing tests**. Do not treat it as proof that CI builds pass. In a single-module lab project, do not use `:app:*` unless you created an `app` subproject.

### 9.1. Why Does `clean check` Differ from an IDE Run?

`clean` deletes outputs under `build/`; it does not wipe all of Gradle User Home. `check` executes verification tasks registered by plugins, whereas IDE Run may just launch a class. If `clean check` fails while IDE Run passes, run the same `clean check` from the IDE Gradle Tool Window before editing Java sources.

## 10. Gradle User Home and User-Specific Configuration

The default Gradle User Home is `~/.gradle` (Windows has an equivalent location in the user profile), overridable via `GRADLE_USER_HOME`. It stores:
- User-level `gradle.properties`.
- Init scripts under `init.d`.
- Dependency/plugin caches and the Build Cache.
- Wrapper distributions, daemon logs, and some provisioned JDK toolchains.

A laptop might have `~/.gradle/init.d/enterprise-repos.gradle` injecting an internal Maven mirror, which CI lacks; the IDE might load different init scripts than the terminal if User Home differs. If that configuration is required by the build, move non-secret parts into Settings or managed enterprise policy—**never copy the entire User Home** (which may contain credentials).

### 10.1. Property Precedence

`gradle.properties` files are normally read by Gradle in precedence order:
1. Gradle User Home.
2. Root project.
3. Gradle installation home.

Command-line Gradle options and system properties follow their own precedence. For **project properties**, sources include `-Pname=value`, `-Dorg.gradle.project.name=value`, `ORG_GRADLE_PROJECT_name`, and `gradle.properties` per documented priority rules.

Example:
```properties
# gradle.properties at root:
appMode=dev
```

```bash
./gradlew -q run -PappMode=ci
```

In the lab, command-line `-PappMode=ci` overrides the default value in the file. **Do not equate** Gradle `-PappMode=ci` with Java launcher `-Dapp.mode=ci`. The build script is responsible for forwarding it into the `JavaExec` system property.

### 10.2. Init Scripts Can Even Alter Plugin Resolution

`~/.gradle/init.d` can inject repositories, apply plugins, configure build scan policies, or supply internal credentials. Both IDE and terminal under the same account may pick them up while a fresh CI runner lacks them. Consequently, a developer may assume the project declares all repositories when Git actually lacks `pluginManagement.repositories` or dependency repositories. CI failure is a signal about reproducibility.

## 11. Environment Variables and Secret Access

Variables worth checking:
- `JAVA_HOME`, `PATH`, `GRADLE_USER_HOME`.
- `JAVA_OPTS`, `GRADLE_OPTS`, `JAVA_TOOL_OPTIONS`.
- `ORG_GRADLE_PROJECT_*` and application-specific variables.
- Proxy/CA settings, `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` depending on tools.
- CI variables/secret manager, `HOME`, and workspace directory.

**Do not dump full `env`/`printenv` into CI logs.** Record only whether a variable is present, or non-secret values after review. Gradle scripts and plugins can read environment variables; PRs from untrusted sources must never receive publishing tokens merely to run `check`.

### 11.1. The IDE Process Environment Does Not Necessarily Match the Terminal

An IDE launched from a desktop shortcut may inherit a different environment than a login shell; the terminal panel inside the IDE may also load its own shell profile. Run safe inspection commands in:
- External terminal.
- Terminal inside the IDE.
- CI job logs.

```bash
java -version
./gradlew --version
./gradlew -q javaToolchains
pwd
git rev-parse HEAD
```

On Windows PowerShell:
```powershell
java -version
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
Get-Location
git rev-parse HEAD
```

If two terminals differ in `JAVA_HOME`, `PATH`, or Gradle version, investigate shell and IDE startup configurations first. When comparing secrets, verify presence only and use dummy values in reproductions.

## 12. Dependencies, Proxies, TLS, and Offline Caches

A classic scenario: a developer's laptop already has the JUnit JAR in its Gradle cache so IDE Sync passes, while a fresh CI runner fails with `Could not resolve ...` or `PKIX path building failed`. Suspects:
- Maven Central or internal mirror unreachable from CI.
- Different proxy/DNS or certificate truststore.
- Read-only dependency token needed yet not provided to CI.
- Repositories or plugin repositories configured outside Git via an init script.
- CI running `--offline` on an empty cache.
- Changing/dynamic dependency version yielding different metadata.

### 12.1. Distinguishing Repository Roles

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

This block goes in **`settings.gradle.kts`** for projects requiring those plugin repositories. In `build.gradle.kts`, the lab's `repositories { mavenCentral() }` configures **dependency repositories** to fetch JUnit. For builds using `dependencyResolutionManagement.repositories`, organizations may enforce centralized repos; do not add unapproved private URLs on your own.

### 12.2. Inspection Commands

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew help --info
./gradlew --offline check
./gradlew --refresh-dependencies check
```

- `dependencies`: inspects the dependency graph for an existing configuration in the Java project.
- `--offline`: uses only matching cached artifacts/metadata; if missing, fails rather than synthesizing dependencies.
- `--refresh-dependencies`: forces resolution revalidation; does not fix 401/403, proxy/TLS CA issues, or nonexistent artifacts.
- `--info`: provides detailed logs for root-cause hunting; avoid sharing unapproved private repo tokens or URLs.

Never disable certificate verification to bypass TLS errors. Fix corporate CAs/truststores, repository URLs, or server-side auth properly.

## 13. Caches Make Task Outcomes Differ While Outputs Remain Valid

A `compileJava` run may report:
- `SUCCESS`: task action executed.
- `UP-TO-DATE`: local outputs already match inputs.
- `FROM-CACHE`: outputs restored from the Build Cache.
- `NO-SOURCE`: empty source set.
- `SKIPPED`: task skipped by a condition.

Seeing `compileJava SUCCESS` on a fresh CI checkout while the IDE shows `UP-TO-DATE` on a second run is completely normal. What matters is whether the **Java bytecode and results** are right.

| Mechanism | What It Caches | Divergence Scenario |
| --- | --- | --- |
| Dependency cache | JAR/POM/module metadata | CI must download; laptop already has it. |
| Script compilation cache | Compiled Kotlin/Groovy scripts | Cold CI compiles slowly. |
| Task Build Cache | Task outputs | CI hits remote cache; local is up-to-date. |
| Configuration Cache | Configuration/task graph | Warm IDE reuses; ephemeral CI misses. |
| Incremental Java compilation | Affected sources only | Clean CI recompiles more files. |
| Daemon | JVM process reuse | Warm IDE daemon; fresh CI startup. |

### 13.1. Experimenting by Isolating Cache Layers

```bash
./gradlew --no-build-cache --no-configuration-cache clean check
```

These flags disable Build Cache and Configuration Cache for that invocation; **they do not disable the dependency cache or all script caches**. To force task execution:
```bash
./gradlew --rerun-tasks check
```

This is a diagnostic probe, not a mandatory CI setting. To measure the Build Cache, use `--build-cache` with cacheable tasks under controlled conditions rather than using `--rerun-tasks` and expecting cache hits.

### 13.2. Do Not Delete All of `~/.gradle`

Deleting Gradle User Home wipes caches, Wrapper distributions, related init scripts/config, and sometimes user credentials. To test a clean environment, use a **dedicated temporary directory** instead of altering the global home:
```bash
mkdir -p .tmp-gradle-home
GRADLE_USER_HOME="$PWD/.tmp-gradle-home" ./gradlew help --info
```

Bash example on Linux/macOS; PowerShell uses `$env:GRADLE_USER_HOME` accordingly. A fresh home has no downloads, so network access may be needed. This is not a long-term build "fix"; it simply tests whether user-level state plays a role.

## 14. OS, Paths, Line Endings, Locale, Timezone, and Charset

| Difference | Potential Failure | Remedy |
| --- | --- | --- |
| `gradlew` lacks Linux execute bit | `Permission denied` | Commit proper executable file mode. |
| CRLF in shell script | `/bin/sh^M: bad interpreter` | `.gitattributes` with LF. |
| Hardcoded Windows path | File not found on Linux | Gradle `layout.projectDirectory`, Java `Path`. |
| File/path case | `Main.java` vs. `main.java` differ on Linux | Match exact casing in Git and imports. |
| Path separator | Windows `;`, Unix `:` | Gradle file collections or `File.pathSeparator`. |
| Default charset | Garbled Unicode or differing file output | `StandardCharsets.UTF_8` / compiler encoding. |
| Locale | Number/date formatting tests differ | `Locale.ROOT` for machine-readable values. |
| Timezone | Midnight/UTC tests differ | Explicit `Clock`/`ZoneId` or test JVM property. |
| File permissions/symlinks | Copy/package tasks fail | Test target OS, document permission contract. |

Example `.gitattributes` for a project with the Wrapper:

```gitattributes
/gradlew text eol=lf
*.sh text eol=lf
*.bat text eol=crlf
```

Do not blindly convert binary files to text. If Linux CI reports `Permission denied`, fix the executable bit in Git rather than just adding `chmod` on the runner; a CI `chmod` is a temporary workaround, not a source fix.

### 14.1. Encoding and Timezone of the Test JVM

Kotlin DSL, applied where a Java `test` task exists:
```kotlin
tasks.test {
    useJUnitPlatform()
    systemProperty("user.timezone", "UTC")
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

If IntelliJ runs JUnit with its **internal runner**, `systemProperty("user.timezone", "UTC")` in the Gradle `Test` task might not reach the IDE JVM. Either delegate tests to Gradle or add `-Duser.timezone=UTC` in the IDE test configuration for parity. Even better, production code should use explicit `Clock`/`ZoneId` rather than relying on JVM defaults.

## 15. `buildSrc`, Convention Plugins, and IDE Model Differences

`buildSrc` is a special Gradle build at the root whose compiled code/plugin logic populates the classpath for project scripts. If local IDE Sync passes via caches while cold CI fails in `buildSrc:compileKotlin` or plugin resolution:
- Verify `buildSrc` dependencies and repositories for **that separate build**.
- Check JDK/Gradle/Kotlin DSL compatibility.
- Verify files under `buildSrc/src/main` are committed (not gitignored).
- Check plugin-under-test and convention plugin classpaths.
- Avoid depending on user-specific init scripts or IDE plugin setups.

If the repo actually contains `buildSrc/`:
```bash
./gradlew -p buildSrc tasks --all
./gradlew -p buildSrc build --info
```

This diagnoses build logic specifically and **does not replace** a full `./gradlew check` of the main build. If there is no `buildSrc/`, do not run this command.

### 15.1. Included Build `build-logic`

```kotlin
pluginManagement {
    includeBuild("build-logic")
}
```

When an included build develops convention plugins, it maintains its own Settings, repos, and dependencies. If CI cannot resolve a plugin ID, inspect `pluginManagement.includeBuild`, plugin ID/source sets, and repository availability. After changing build logic, reload the Gradle project in the IDE to clear stale models, then verify via the Wrapper CLI.

### 15.2. Script Compilation vs. Application Compilation

- `compileKotlin` or precompiled plugin processing in `buildSrc`: **build logic**.
- Kotlin/Groovy `build.gradle.kts`/`build.gradle` script compilation: **configuration infrastructure**.
- `:app:compileJava`: **application production source**.
- `:app:test`: **test execution**.

Do not tweak `javac` compiler flags when the root error is Kotlin script compilation, and do not delete application outputs to fix plugin repository authentication.

## 16. Generated Sources and Annotation Processing

The IDE's internal compiler might use generated sources left over from a prior run, while a clean CI checkout lacks them. Common cases:
- A Gradle codegen task is not wired as a dependency before `compileJava`.
- An annotation processor is enabled in the IDE yet missing `annotationProcessor` dependency in Gradle.
- Stale IDE caches let the IDE see classes no longer present in the build source sets.
- Test source sets or resource processing differ.
- The codegen task uses absolute file paths or untracked files.

Fix in the Gradle build model:
1. Declare the processor/generator dependency properly.
2. Use task providers to wire generated outputs as inputs to Java compilation.
3. Place generated sources under `build/` so they are reproducible.
4. Run `./gradlew clean check` on a fresh checkout to guarantee reproducibility.
5. Reload the Gradle model in the IDE after fixing.

Do not copy `build/generated` from a developer machine into Git just to turn CI green temporarily unless a reviewed source-generation policy specifically requires it.

## 17. JUnit 5: Why Do Tests Differ Between IDE and CI?

### 17.1. Different Gradle Test Config

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.4")
}
tasks.test {
    useJUnitPlatform()
}
```

The IDE internal runner may detect JUnit automatically, whereas CI Gradle requires the dependencies and task configuration. If tests are not discovered in Gradle, verify `useJUnitPlatform`, source sets, the `Test` task, and the JUnit launcher instead of disabling tests.

### 17.2. One Method vs. the Whole Suite

```bash
./gradlew test --tests demo.MessageTest
./gradlew check
```

In the lab, `demo.MessageTest` is a real class. `--tests` filters test classes/methods per Gradle; passing a single class does not prove the entire `check` task passes. CI may also run additional verification tasks added by plugins.

### 17.3. Flaky Tests and Environment

If a test fails only on CI:
- Compare Java runtime/toolchain and `user.timezone`, locale, and encoding.
- Check temporary directory permissions, clock, random seed, and parallel execution.
- Wait properly for service readiness rather than assuming instant network/DB startup.
- Do not depend on test method execution order.
- For network integration tests, use isolated test fixtures and mock servers where suitable.

Never add `ignoreFailures=true` or skip tests in CI just to make the pipeline green; diagnose the cause and add a regression test.

## 18. Layered Debugging: From Detection to Tracing

### 18.1. Start with Versions and Source Identity

```bash
git status --short
git rev-parse HEAD
java -version
./gradlew --version
./gradlew -q javaToolchains
```

An IDE holding uncommitted edits while CI checks out an older commit can explain the entire discrepancy. Never share sensitive data alongside logs.

### 18.2. Run Comparable Tasks

```bash
./gradlew clean check --console=plain
./gradlew clean check --stacktrace --console=plain
./gradlew check --info --console=plain
```

- `--stacktrace`: locates the root failure inside Gradle.
- `--info`: task/configuration/dependency resolution details.
- `--console=plain`: readable logs for easy comparison.
- `--debug`: huge logs; use only after narrowing the issue and avoid exposing secrets.
- `--profile`: HTML profile when diagnosing slowness.
- `--scan`: deeper Build Scan when policy allows **uploading metadata externally**; never run automatically on private projects without approval.

### 18.3. Find the First Meaningful Error

Classify:
1. Wrapper download/checksum fails **before configuration**.
2. Settings/plugin resolution/`buildSrc` fails **during setup/configuration**.
3. `compileJava` fails **during compilation**.
4. `test` fails **due to tests/JVM/environment**.
5. `run` fails **due to launcher/mainClass/properties**.
6. CI pipeline stage fails **due to runner permissions/paths/repositories**.

Do not edit `build.gradle.kts` when the real error is `gradlew` lacking execute permissions. Do not swap JDKs when the error is Maven 401/403.

## 19. Sequential Investigation Procedure Across the Three Environments

### Step 1: Same Source, Wrapper, and Task

Verify Git SHA, Gradle Wrapper, and exact CI command. Run `./gradlew clean check --console=plain` from an **external terminal**.

### Step 2: Run the Wrapper in the IDE Terminal

If the IDE Terminal also fails while IDE **Run Main** passes, check the internal compiler/runner. If the IDE Terminal passes while the external Terminal fails, compare shell environment, working directory, `GRADLE_USER_HOME`, and JDK `PATH`.

### Step 3: Run from the Gradle Tool Window

Execute the exact `check` or `:app:check` task. If the Gradle Tool Window fails while the terminal CLI passes, compare the Gradle JVM setting, Wrapper distribution, and init scripts/User Home. Do not rely on Sync status to draw conclusions.

### Step 4: Compare CI JDK/OS/Network

CI runs the same Git revision under a different OS, runner, and caches. Compare `./gradlew --version`, `javaToolchains`, `java -version`, and task arguments. For `Could not resolve`, focus on network/proxy/cache/auth; for compiler/test failures, focus on codegen/JDK/test environment.

### Step 5: Isolate One Variable at a Time

Try sequentially:
- Switch IDE to "Build and run using Gradle".
- Align Gradle JVM with the CLI JVM or Daemon JVM criteria.
- Pass `-PappMode=ci` consistently everywhere.
- Use a fresh isolated Gradle User Home for the lab (which may download distributions/dependencies).
- Disable Build Cache / Configuration Cache in a controlled test.
- Check Windows/Linux case sensitivity or file modes.

**Do not upgrade the Gradle Wrapper, plugin versions, JDK, and dependencies all at once**; if it turns green, you won't know which change fixed the root cause.

### Step 6: Add a Regression Check and Rule Out Secondary Causes

Once the bug is pinpointed, write a test/assertion or CI matrix target. Record:
- Source commit SHA.
- Gradle/JDK/plugin versions.
- Exact task + flags + Gradle User Home policy.
- OS/runner.
- Root failure and expected behavior.
- If cache-related, task outcomes and cache hit/miss.

Never share secrets, full `GRADLE_USER_HOME`, or full environment dumps.

## 20. Common Symptoms and Resolution Guide

| Symptom | Primary Suspect | Verification Step |
| --- | --- | --- |
| IDE Run passes, Gradle `run` fails | Different internal runner/JVM props/`mainClass`. | Delegate to Gradle, compare Run configuration and `-P`. |
| IDE Build passes, CI `compileJava` fails | IDE compiler/codegen bypasses Gradle. | Gradle Tool Window `clean classes`. |
| IDE Sync passes, CI `check` fails | Sync does not run tests/full task graph. | Run the same `check` from the IDE. |
| Terminal `gradle` passes, Wrapper fails | Different Gradle distribution. | Compare `--version` on both. |
| Gradle Tool Window fails, terminal passes | Different IDE Gradle JVM/User Home/distribution. | Inspect IDE Gradle settings. |
| `UnsupportedClassVersionError` | Class bytecode target newer than daemon/app JVM. | Compare toolchain and daemon JVM. |
| `No matching toolchains found` | JDK version not installed/detected/provisioned. | `javaToolchains`, CI `setup-java`. |
| `JAVA_HOME is set to an invalid directory` | Wrong environment path. | Fix JDK installation path. |
| `Could not find plugin` only on CI | Different plugin repositories/credentials/init scripts. | Check `pluginManagement.repositories`. |
| `Could not resolve artifact` | Network, proxy, missing cache/credentials. | `--info`, repo access, scoped read token. |
| `PKIX path building failed` | Wrong Java truststore/certificate chain. | Fix CA/truststore; never bypass TLS. |
| JUnit runs in IDEA but Gradle finds none | IDE runner differs from `Test` task; missing launcher. | `useJUnitPlatform` + dependencies. |
| Single unit test passes, `check` fails | Fewer tests run or smaller task graph. | Run full suite and inspect task graph. |
| Test fails only on Linux CI | Case-sensitive paths/permissions/CRLF. | Git file modes, `.gitattributes`. |
| CI reports `Permission denied` on `gradlew` | Missing executable bit. | Commit executable mode in Git. |
| CI shows `/bin/sh^M` | CRLF in shell script. | Enforce `eol=lf`. |
| `APP_MODE` differs between IDE and CI | `-PappMode` not passed to internal Java process. | Gradle Run or `-Dapp.mode`. |
| Gradle daemon JDK differs from app JVM | Toolchain and daemon are two separate JDK contexts. | Check Gradle JVM and `javaToolchains`. |
| CI slower than IDE | Cold caches/daemon/network/CPU quotas. | Separate cold/warm runs and profile phases. |
| `buildSrc` fails on cold CI | Unstandardized build logic deps/compiler/plugins. | `-p buildSrc build --info`. |
| Configuration Cache always misses | Changing inputs / ephemeral runner. | Read cache invalidation report. |
| `--offline` passes locally, fails on CI | Laptop cache has artifacts; CI lacks them. | Proper mirror/repository/credentials. |
| `UP-TO-DATE` in IDE, `SUCCESS` on CI | Different output reuse state. | Compare actual output contents rather than task label. |

## 21. IDE, Terminal, and CI Alignment Checklist

### Source/Build Identity

- [ ] Same Git commit with no uncommitted required files?
- [ ] Using the Wrapper rather than an unintended system Gradle?
- [ ] Gradle Wrapper version and checksum pinned?
- [ ] Correct root project and full task path?
- [ ] Same flags/properties (`-P`, `-D`, `--offline`)?

### Java and IDE

- [ ] Know the Java version on `PATH`?
- [ ] Know the active Gradle JVM / daemon JVM?
- [ ] Checked `javaToolchains` across all three environments?
- [ ] Distinguished IDE Project SDK from Gradle JVM?
- [ ] Set IDE "Build and run using" / "Run tests using" to Gradle when parity is needed?
- [ ] Reloaded the Gradle model after plugin/build script edits?

### Dependencies, OS, and Environment

- [ ] Repositories, `pluginManagement`, mirrors, and credentials work in CI?
- [ ] User Home / init scripts creating hidden dependencies on laptops?
- [ ] No secret values printed in logs or full env dumps shared?
- [ ] CI OS filesystem paths, casing, and file permissions aligned?
- [ ] Timezone, locale, and encoding declared where tests depend on them?
- [ ] Gradle distributions, JDK toolchains, and dependencies downloadable or pre-provisioned?

### QA and Reproduction

- [ ] Exact CLI reproducer command recorded?
- [ ] First meaningful failure captured with `--stacktrace`?
- [ ] Compared Gradle Tool Window vs. IDE Terminal vs. external Terminal?
- [ ] Tested cache/state variables one at a time?
- [ ] Regression test or CI job verifies the fix?

## 22. Command Quick Reference

| Purpose | Command |
| --- | --- |
| Gradle distribution/JVM | `./gradlew --version` |
| Java on shell | `java -version` |
| Java toolchains | `./gradlew -q javaToolchains` |
| Git SHA | `git rev-parse HEAD` |
| Git working tree | `git status --short` |
| Gradle build/test | `./gradlew clean check` |
| Run app with `ci` mode | `./gradlew -q run -PappMode=ci` |
| Inspect tasks | `./gradlew tasks --all` |
| Preview task graph | `./gradlew test --dry-run` |
| View stacktrace | `./gradlew check --stacktrace --console=plain` |
| Resolution details | `./gradlew check --info` |
| Profile build | `./gradlew check --profile` |
| Test offline | `./gradlew --offline check` |
| Revalidate dependencies | `./gradlew --refresh-dependencies check` |
| Test without Build/Config Cache | `./gradlew --no-build-cache --no-configuration-cache clean check` |
| Force task actions | `./gradlew --rerun-tasks check` |
| Measure Build Cache conditionally | `./gradlew --build-cache check` |
| Isolated `buildSrc` if present | `./gradlew -p buildSrc build --info` |

## 23. Self-Check

1. **Does a passing IDE Sync prove `check` passes?** — No; Sync mainly imports the model, and tests may not have run.
2. **Are `gradle` and `./gradlew` guaranteed to be the same version?** — No; the Wrapper pins the distribution.
3. **Gradle JVM = Java toolchain = Project SDK?** — No; those are distinct contexts.
4. **Why does IDEA Run print `APP_MODE=dev` while Gradle prints `ci`?** — The Java property is passed into Gradle `run` via `-PappMode=ci`, which is not automatically present in IDE internal Run.
5. **Does `--release 17` force the `java` launcher to run JDK 17?** — No.
6. **Why does fresh CI fail to resolve dependencies?** — Missing cache, mirror, credentials, or CA/proxy issues.
7. **Should you delete all of `~/.gradle`?** — No; run an isolated experiment to discover which state differs.
8. **If local is `UP-TO-DATE` and CI is `SUCCESS`, are the Java outputs necessarily different?** — No; only cache state may differ.
9. **How does losing the executable bit affect IDE/CI?** — Linux CI may fail to execute `./gradlew`.
10. **Does a JUnit test executed by the IDE guarantee Gradle discovers it?** — No; Gradle `Test` / JUnit Platform must be configured.
11. **What is the right way to start an evidence-based investigation?** — Exact task, Git SHA, Wrapper/JDK versions, and first meaningful error.
12. **When should Build Scan be used?** — When deep analysis is needed and sharing build metadata is approved.

**Conclusion:** Differences between IDE, terminal, and CI mostly come from **how Gradle or Java is launched**, the Gradle build model, environment variables, and caches—not "three different copies of Java source code". Use the Gradle Wrapper, explicit Java toolchain versions, matching task invocations, Gradle delegation when parity is required, inspect Gradle User Home/repos/OS, and isolate one variable at a time. After fixing, keep a test or CI job proving the outcome rather than verifying on a single developer machine.

### Official Documentation

- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning the Gradle distribution across developer, IDE, and CI.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): environment, Gradle properties, precedence, `JAVA_HOME`/`GRADLE_USER_HOME`.
- [Gradle — Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html): daemon JVM, IDE Gradle JVM, and Java toolchains.
- [Gradle — Troubleshooting Builds](https://docs.gradle.org/current/userguide/troubleshooting.html): versions, build errors, and debugging steps.
- [Gradle — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): User Home, init scripts, caches.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): task caching, `UP-TO-DATE`/`FROM-CACHE`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration reuse and inputs.
- [Gradle — Inspecting Gradle Builds](https://docs.gradle.org/current/userguide/inspect.html): logging/profile/scan.
- [IntelliJ IDEA — Gradle settings](https://www.jetbrains.com/help/idea/gradle-settings.html): Distribution, Gradle JVM, Build and run using, Run tests using.
- [IntelliJ IDEA — Work with Gradle projects](https://www.jetbrains.com/help/idea/work-with-gradle-projects.html): Gradle vs. IntelliJ internal build.