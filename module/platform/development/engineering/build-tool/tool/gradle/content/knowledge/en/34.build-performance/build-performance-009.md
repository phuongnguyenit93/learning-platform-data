# Evaluating Isolated Projects Based on Supported Gradle Version Capabilities

## 1. The Problem to Solve

In a Gradle multi-project build, subprojects can depend on each other for Java libraries, plugins, and artifacts. However, **code dependencies** do not mean one project's build script should directly read or mutate another project's mutable configuration.

A root `build.gradle` like:

~~~groovy
subprojects {
    apply plugin: 'java-library'
    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
~~~

is an example of **cross-project configuration**: the root script mutates the state of other projects. That pattern works sequentially, yet makes it hard to guarantee independence when configuring multiple projects concurrently.

**Isolated Projects** is a Gradle feature enforcing strict boundaries on accessing mutable state across projects/builds so projects can be configured safely in parallel, improving the **configuration phase**, especially in large builds and IDE sync. It builds upon the **Configuration Cache**, though it is distinct from Build Cache, incremental compilation, and merely passing `--parallel`.

This lesson belongs to **Build Performance**, topic **“Evaluating Isolated Projects based on the version in use”**. The emphasis is on **conditional evaluation**: checking the Gradle Wrapper version, verifying feature lifecycle status, flags/version requirements, plugin/IDE compatibility, constraints, benchmarks, and real-world readiness. Enabling an incubating feature on every CI/release pipeline without compatibility evidence is not recommended.

### Key milestones and conclusions

- **Gradle 9.7.0** (released August 2026) promoted Isolated Projects from **experimental** to **incubating**.
- Per the **Gradle 9.9.0** documentation referenced for this lesson (November 2026), the feature remains **incubating** and **off** by default, and should not yet be treated as a universal production solution.
- **Gradle 9.7+** provides `--isolated-projects` and `org.gradle.isolated-projects=true`, plus diagnostics mode `org.gradle.isolated-projects.diagnostics=true`.
- Versions **prior to 9.7** had an experimental property `org.gradle.unsafe.isolated-projects=true`, and **must not be assumed** to support the newer flags/diagnostics. Always check the **versioned docs** matching your actual Gradle Wrapper.
- Enabling Isolated Projects **automatically enables Configuration Cache**. Explicitly disabling Configuration Cache at the same time is invalid.
- The primary gains are **parallel project configuration** and, with supporting tooling, **IDE sync/model building**. Isolated Projects does not directly speed up `JavaCompile` or JUnit test execution.
- While incubating, Gradle **does not recommend using it to produce production artifacts**. You can evaluate it on local/developer workflows; never use violation-ignoring modes for releases.
- Even projects on Gradle 9.7+ differ in compatibility due to Android/Kotlin/third-party plugins, custom build logic, and IDE versions.

After this lesson, you will know how to verify versions, classify allowed vs. forbidden APIs, test on a Java 17 demo, run diagnostics, migrate build logic, and write a data-backed decision report.

## 2. Check Your Project's Actual Version Before Discussing the Feature

The **Gradle Wrapper** inside the source repository determines which distribution CI and developers run via `./gradlew`; `gradle --version` on PATH may point to a different Gradle version.

Linux/macOS:

~~~bash
./gradlew --version
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
~~~

Inspect:

~~~text
gradle/wrapper/gradle-wrapper.properties
~~~

Example contents of a Wrapper pinned to Gradle 9.9.0:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
~~~

`distributionUrl` is an illustrative example of a chosen distribution, **not** an instruction forcing your project to upgrade immediately. Any upgrade requires checking Gradle compatibility, plugin support, JDKs, and CI first.

### 2.1. Data to record

| Information | Why it matters |
| --- | --- |
| Gradle Wrapper distribution (e.g., 9.9.0) | Determines CLI flags, feature status, and constraints |
| Gradle Daemon JVM | Gradle requires a compatible runtime |
| Java toolchain | `JavaCompile`/`Test` can use JDK 17 independently of Daemon JVM |
| Groovy DSL / Kotlin DSL | Affects migration syntax |
| Number of subprojects | Scale of configuration workload |
| Third-party plugins and versions | May not yet support Isolated Projects |
| Included `build-logic` / `buildSrc` | Can cause cache invalidation or coupling |
| Android Studio / IntelliJ IDEA version | IDE sync/model builder behavior |
| Current Configuration Cache status | Required prerequisite |
| Machine CPU / worker count / RAM | Affects parallel project configuration |
| Target workflow to optimize | `help`, unit tests, CI, IDE sync, or publishing |
| Production policy | Feature is still incubating; assess release risk |

### 2.2. Status matrix by version line

| Gradle version | How to interpret the feature | Recommended action |
| --- | --- | --- |
| Versions without Isolated Projects | Feature unavailable | Focus on Configuration Cache, caching, and planned upgrades |
| Selected Gradle 8.x previews | **Experimental/pre-alpha**; APIs/flags change heavily | Evaluate only in a sandbox; read exact version docs |
| Gradle 9.0–9.6 | Experimental stage | Do not mechanically apply 9.7+ flags/docs |
| **Gradle 9.7+** | **Incubating** with new flags, diagnostics, and stricter constraints | Suitable for controlled evaluation; not automatically production-ready |
| Future Gradle | Lifecycle/support may change | Review new release notes and re-evaluate |

Distinguish **Gradle supporting Isolated Projects APIs** from **your organization's plugins supporting Isolated Projects**. Having a valid CLI flag does not mean third-party plugins obey every boundary.

### 2.3. Choosing versioned documentation

Use:

~~~text
https://docs.gradle.org/9.7.1/userguide/isolated_projects.html
https://docs.gradle.org/9.9.0/userguide/isolated_projects.html
~~~

matching your actual version, rather than relying solely on:

~~~text
https://docs.gradle.org/current/userguide/isolated_projects.html
~~~

The `current` page may describe behavior an older Wrapper lacks. Conversely, experimental versions used `org.gradle.unsafe...` properties that newer releases deprecated. When documenting architecture decisions, record **the date docs were read, Gradle version, and plugin/IDE versions**.

---

## 3. Mechanism: Which Part of Gradle Does Isolated Projects Speed Up?

An invocation has these phases:

~~~text
Initialization
     |
     v
Settings / project structure
     |
     v
Configuration
  +-- apply plugins
  +-- setup project models
  +-- register/configure tasks
  +-- resolve some configuration inputs
  +-- build task graph
     |
     v
Execution
  +-- compile Java
  +-- run JUnit tests
  +-- package files
  +-- publish, if task selected
~~~

Isolated Projects primarily improves **per-project configuration** by allowing project configuration units to run in parallel, provided one project's build logic neither reads nor writes mutable state of another project.

### 3.1. Frequently confused mechanisms

| Mechanism | Primary job | Relation to Isolated Projects |
| --- | --- | --- |
| **Configuration Cache** | Reuses configured task graph to skip configuration on cache hit | **Prerequisite** |
| **Isolated Projects** | Enforces project/build boundaries for parallel configuration | Subject of this lesson |
| **Build Cache** | Restores task outputs by declared inputs/cache key | Different phase and goal |
| Up-to-date checks | Skips task actions when outputs/inputs unchanged | Not Isolated Projects |
| Incremental compilation | Reduces compilation work | Not Isolated Projects |
| Dependency cache | Reuses downloaded external dependencies | Not Isolated Projects |
| `--parallel` | Task parallelism in Gradle modes | Does not enable project isolation |
| Configuration on Demand | Attempts to skip configuring unneeded projects | Different; currently ignored when Isolated Projects is on |
| Gradle Daemon | Saves startup / supports JVM reuse | Can be used together |
| IDE tooling model cache | Reuses certain IDE sync models per mode | Related benefit, subject to support matrix |

If a build already gets **Configuration Cache hits** and skips most configuration, enabling Isolated Projects will not noticeably speed up configuration further. Performance tests must separate **cache miss/cold configuration** from **cache hit/warm configuration**.

### 3.2. Not everything runs in parallel

Per Gradle 9.9 docs, during task invocation:

- Project configurations can run in parallel.
- Parts of task/work graph discovery remain **sequential**.
- Storing the work graph can be more parallelized.
- The execution phase **is not directly accelerated** by Isolated Projects.
- Child projects wait for their parent project to finish configuration before starting.
- Currently, **all projects are still configured** when configuration runs; unneeded subprojects are not automatically skipped.
- Edits to included builds can invalidate cached results broadly.
- Parallel configuration can **consume more RAM** and increase contention.

### 3.3. Estimating potential speedup by phase share

A simple model is:

\[
S_{\text{total}} \approx \frac{1}{(1-p) + p/S_{\text{config}}}
\]

Where `p` is the fraction of invocation time in the improvable portion and `S_config` is the speedup of that portion.

If only 40% of invocation time can be improved and that part doubles in speed:

\[
S_{\text{total}} \approx \frac{1}{0.6+0.4/2}=1.25
\]

This is a **theoretical illustration**, not an empirical benchmark on a Gradle project. Task execution, downloads, test durations, or IDE model building may dominate total time.

---

## 4. Isolated Projects Boundaries: What Is Allowed vs. Forbidden?

Isolated Projects enforces constraints on **project-scoped vs. build-scoped mutable state** during configuration.

Key categories:

1. **Cross-project access:** Project `:cli` reads/writes mutable data on `:service` or root `:`.
2. **Project-to-build access:** A project script touches build-scoped mutable state on `gradle`/listeners/extensions.
3. **Cross-build access:** An included build touches mutable state in another build.
4. **Build-to-project access:** Settings/build callbacks capture shared mutable state and use it unsafely while project configurations run in parallel.

### 4.1. Example of invalid cross-project access

In `cli/build.gradle`:

~~~groovy
plugins {
    id 'application'
}

// VIOLATION: :cli reads mutable property "version" from the root project.
def versionFromRoot = rootProject.version

// VIOLATION: :cli accesses the tasks container of :core.
def coreTasks = project(':core').tasks
~~~

`rootProject.version` is mutable state belonging to another project, even when only read. `project(':core').tasks` is likewise a mutable model. Under Isolated Projects 9.7+, Gradle can fail with a problem such as (abbreviated):

~~~text
Project ':cli' cannot access 'Project.version'
functionality on another project ':'
~~~

Exact wording depends on version and path; inspect the **Configuration Cache HTML problems report**.

### 4.2. Immutable access and declarative dependencies remain valid

| API / data | Assessment |
| --- | --- |
| `project(':core').name`/`path` | Immutable identity; some getters are allowed, though minimize unnecessary lookups |
| `project(':core').projectDir` | Immutable path under current constraints |
| `project(':core').version`/`group` | Mutable; **do not read** |
| `project(':core').tasks` | Mutable; **do not read** |
| `project(':core').configurations`/`extensions`/`plugins` | Mutable; **do not read** |
| `rootProject.layout`/`providers` | Mutable project-scoped services; do not grab from another project |
| `project.isolated.rootProject.projectDirectory` | Safe immutable view documented by Gradle |
| `implementation project(':core')` | **Normal declarative project dependency**, not a violation |

**Crucial point:** `implementation project(':core')` is Gradle's standard API/artifact dependency declaration between subprojects. Isolated Projects does not forbid it and does not ask you to replace `project(...)` dependencies with external Maven coordinates.

### 4.3. Root cross-project configuration is an anti-pattern

Code like this in a root script triggers Isolated Projects violations:

~~~groovy
subprojects {
    apply plugin: 'java-library'
    group = 'org.example.academy'

    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
~~~

The root script creates/mutates plugins, `group`, and task models of child projects. It works sequentially but is unsafe for parallel project configuration.

**Fix:** each subproject applies a team-maintained convention plugin or configures itself locally. The goal is **sharing policy**, not sharing arbitrary rights to mutate another project's state.

### 4.4. Not every `Gradle` API is forbidden

Some APIs touching mutable build scope—such as `gradle.extensions`, `gradle.beforeProject`/`afterProject`, or listeners registered from project scripts—can violate constraints. Reading certain immutable data like `gradle.gradleVersion` can be allowed.

Never state a false blanket rule like “never call any `gradle` API”. Check the **specific API, scope, and version**. For lifecycle callbacks, Gradle offers `gradle.lifecycle.beforeProject`/`afterProject` intended to be **registered from settings**, rather than letting project scripts attach arbitrary build listeners.

---

## 5. Enabling by Version and Prerequisites

### 5.1. Gradle 9.7+ — using modern flags

Enable for one invocation:

~~~bash
./gradlew help --isolated-projects
~~~

Enable for a module task:

~~~bash
./gradlew :cli:test --isolated-projects
~~~

If needed for IDE sync, set the property:

~~~properties
org.gradle.isolated-projects=true
~~~

in `gradle.properties` according to your rollout policy. Because repository property files are typically committed, do not add it to a shared build until the team agrees and verifies correctness. Test in a local workspace or CI experiment lane first.

Isolated Projects automatically activates **Configuration Cache**, so you cannot simultaneously set:

~~~properties
org.gradle.isolated-projects=true
org.gradle.configuration-cache=false
~~~

These are not two independent features that can be combined in contradiction.

### 5.2. Pre-9.7 Gradle — avoid mixing new and experimental flags

Earlier versions used the legacy property:

~~~properties
org.gradle.unsafe.isolated-projects=true
~~~

Gradle 9.7+ still accepts the legacy alias as deprecated, preferring the new name. **On pre-9.7 versions, read the matching version docs.** CLI options like `--isolated-projects` or modern diagnostics modes may not exist yet.

If Gradle reports:

~~~text
Unknown command-line option '--isolated-projects'
~~~

check `./gradlew --version` first. Do not assume your Java sources or Gradle project structure are broken.

### 5.3. Gradle 9.7+ enforces strict violations

Per 9.7+ docs, violating an Isolated Projects constraint causes Gradle to **fail** by default. The older Configuration Cache flag `--configuration-cache-problems=warn` **does not downgrade Isolated Projects violations to warnings**. For investigation, use Diagnostics mode instead of turning errors into “success”.

### 5.4. Achieve Configuration Cache compatibility first

First:

~~~bash
./gradlew help --configuration-cache --info
./gradlew help --configuration-cache --info
~~~

Then test real workflows:

~~~bash
./gradlew :cli:test --configuration-cache --info
./gradlew :cli:test --configuration-cache --info
~~~

If task actions read `Project`, or unsupported listeners, captured mutable models, or invalid configuration-time side effects appear, fix those first. Passing Configuration Cache **does not guarantee** Isolated Projects will pass, because cross-project mutable configuration rules are stricter.

---

## 6. Architecturally Compatible Java 17 Multi-Project Demo

The demo uses **three subprojects**:

~~~text
isolated-lab/
├── settings.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── core/
│   ├── build.gradle
│   └── src/
│       ├── main/java/demo/core/NameNormalizer.java
│       └── test/java/demo/core/NameNormalizerTest.java
├── service/
│   ├── build.gradle
│   └── src/
│       ├── main/java/demo/service/GreetingService.java
│       └── test/java/demo/service/GreetingServiceTest.java
└── cli/
    ├── build.gradle
    └── src/
        ├── main/java/demo/cli/Main.java
        └── test/java/demo/cli/CliSmokeTest.java
~~~

Gradle Wrapper files must be generated genuinely via `gradle wrapper` or taken from a trusted Wrapper distribution—**never empty placeholder files**. Requires Gradle 9.7+ to use `--isolated-projects` with modern commands and a Java 17 toolchain to compile sources. First-run JUnit resolution may need network/Maven Central access.

### 6.1. `settings.gradle`

~~~groovy
rootProject.name = 'isolated-lab'
include 'core', 'service', 'cli'
~~~

This defines the multi-project structure. No root `subprojects { ... }` mutates child project models.

Dependency graph:

~~~text
:cli  -->  :service  -->  :core
~~~

Arrows indicate the project on the left **depends on** the module on the right. Actual dependency declarations live in each module's build script.

### 6.2. `core/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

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
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

`core` applies the Java Library plugin itself and declares its toolchain and JUnit. It reads no mutable state from root, `service`, or `cli`.

### 6.3. `core/src/main/java/demo/core/NameNormalizer.java`

~~~java
package demo.core;

public final class NameNormalizer {
    private NameNormalizer() {
    }

    public static String normalize(String input) {
        if (input == null) {
            return "bạn";
        }

        String name = input.strip();
        return name.isEmpty() ? "bạn" : name;
    }
}
~~~

Java 17 supports `String.strip()`. The method handles blank/null names with no external production dependencies.

### 6.4. `core/src/test/java/demo/core/NameNormalizerTest.java`

~~~java
package demo.core;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class NameNormalizerTest {
    @Test
    void trimsWhitespace() {
        assertEquals("Linh", NameNormalizer.normalize(" Linh "));
    }

    @Test
    void defaultsOnBlank() {
        assertEquals("bạn", NameNormalizer.normalize("   "));
    }

    @Test
    void defaultsOnNull() {
        assertEquals("bạn", NameNormalizer.normalize(null));
    }
}
~~~

Three JUnit Jupiter tests in module `core`.

### 6.5. `service/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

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
}

dependencies {
    implementation project(':core')

    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

`implementation project(':core')` is a **declarative project dependency**, letting Gradle manage classpath and artifact producers properly. It does not mean `service` reads `project(':core').tasks` or `project(':core').version`.

### 6.6. `service/src/main/java/demo/service/GreetingService.java`

~~~java
package demo.service;

import demo.core.NameNormalizer;

public final class GreetingService {
    public String greet(String rawName) {
        return "Xin chào, " + NameNormalizer.normalize(rawName) + "!";
    }
}
~~~

The public API of `service` uses only `String`, while `core` stays an internal implementation dependency.

### 6.7. `service/src/test/java/demo/service/GreetingServiceTest.java`

~~~java
package demo.service;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class GreetingServiceTest {
    private final GreetingService service = new GreetingService();

    @Test
    void greetsNamedUser() {
        assertEquals("Xin chào, Mai!", service.greet(" Mai "));
    }

    @Test
    void greetsGuest() {
        assertEquals("Xin chào, bạn!", service.greet(null));
    }
}
~~~

`service` has two JUnit test methods.

### 6.8. `cli/build.gradle`

~~~groovy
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

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

dependencies {
    implementation project(':service')

    testImplementation 'org.junit.jupiter:junit-jupiter:5.12.0'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.12.0'
}

application {
    mainClass = 'demo.cli.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

The CLI project declares a dependency on `service`. `service`'s runtime variant brings `core` along; no root script forces `cli` to read configurations or tasks from upstream projects.

### 6.9. `cli/src/main/java/demo/cli/Main.java`

~~~java
package demo.cli;

import demo.service.GreetingService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String user = args.length == 0 ? "Gradle" : args[0];
        System.out.println(new GreetingService().greet(user));
    }
}
~~~

### 6.10. `cli/src/test/java/demo/cli/CliSmokeTest.java`

~~~java
package demo.cli;

import static org.junit.jupiter.api.Assertions.assertEquals;

import demo.service.GreetingService;
import org.junit.jupiter.api.Test;

class CliSmokeTest {
    @Test
    void canCallService() {
        assertEquals(
            "Xin chào, Linh!",
            new GreetingService().greet(" Linh ")
        );
    }
}
~~~

`cli` has one test. Total test methods across the three modules is **6**.

### 6.11. Running the baseline without Isolated Projects

From root:

~~~bash
./gradlew :core:test
./gradlew :service:test
./gradlew :cli:test
./gradlew test
./gradlew :cli:run --args="Linh"
~~~

Once JDK/JUnit resolve and sources are valid, root `test` runs six methods. The Java main of the last command prints:

~~~text
Xin chào, Linh!
~~~

Without arguments:

~~~bash
./gradlew :cli:run
~~~

Java stdout:

~~~text
Xin chào, Gradle!
~~~

**These are expected demo outputs**, not logs captured from a learner's machine. Build tool outputs like task progress and `BUILD SUCCESSFUL` appear outside Java `main` stdout.

### 6.12. Running the same tasks with Isolated Projects (Gradle 9.7+)

~~~bash
./gradlew help --isolated-projects
./gradlew :core:test --isolated-projects
./gradlew :service:test --isolated-projects
./gradlew :cli:test --isolated-projects
./gradlew test --isolated-projects
./gradlew :cli:run --args="Linh" --isolated-projects
~~~

Expect Java/JUnit behavior to stay identical when build logic obeys constraints and plugin versions are compatible. If a command reports an Isolated Projects violation, inspect the problems report. If it reports an unknown flag, check the Wrapper version.

Do not extrapolate speedups for a 500-module codebase from a three-module demo: on small projects, parallelization overhead can exceed its benefit.

### 6.13. Testing Java 17 code directly with javac/java

On Linux/macOS from root:

~~~bash
mkdir -p manual/core manual/service manual/cli

javac -encoding UTF-8 \
    -d manual/core \
    core/src/main/java/demo/core/NameNormalizer.java

javac -encoding UTF-8 \
    -cp manual/core \
    -d manual/service \
    service/src/main/java/demo/service/GreetingService.java

javac -encoding UTF-8 \
    -cp "manual/core:manual/service" \
    -d manual/cli \
    cli/src/main/java/demo/cli/Main.java

java -cp "manual/core:manual/service:manual/cli" \
    demo.cli.Main Linh
~~~

Stdout:

~~~text
Xin chào, Linh!
~~~

This verifies that the Java sources and dependency classpath are runnable **without running Gradle**. It does not test Isolated Projects compatibility. On Windows use `;` instead of `:` as the classpath separator, with appropriate PowerShell line continuation.

---

## 7. Deliberately Triggering a Violation — Only on a Disposable Copy to Learn

After saving the working demo above, temporarily add to `cli/build.gradle` **on a separate branch/worktree**:

~~~groovy
// Anti-pattern; delete after the experiment.
def rootReleaseVersion = rootProject.version
println('Root version: ' + rootReleaseVersion)
~~~

Run:

~~~bash
./gradlew help --isolated-projects
~~~

Under Gradle 9.7+ Isolated Projects, the build can fail because `:cli` reads mutable `version` on root `:`. The violation is **cross-project access**, not a Java source error.

### 7.1. Proper fix: project-local input instead of root Project

Put shared values in `gradle.properties` per build policy (illustrative snippet):

~~~properties
libraryVersion=1.2.3
libraryGroup=org.example.academy
~~~

In **each module needing publishing coordinates**:

~~~groovy
group = providers.gradleProperty('libraryGroup').get()
version = providers.gradleProperty('libraryVersion').get()
~~~

Values come from the Gradle property model scoped to the project being configured, without touching `rootProject.version`. This is an **extension pattern**, unnecessary for a non-published demo; independently released modules can use distinct version sources.

### 7.2. Do not “fix” by switching to another Project

Replacing `rootProject.version` with:

~~~groovy
def otherVersion = project(':core').version
~~~

is still a cross-project mutable state read. Fix **how configuration is shared**, not which project is queried.

### 7.3. Use `IsolatedProject` when you truly only need immutable data

Gradle provides the `IsolatedProject` safe view for reading certain immutable project data:

~~~groovy
def rootDirectory = project.isolated.rootProject.projectDirectory
~~~

This snippet reflects current Gradle documentation. You cannot use the safe view to grab root tasks, group, or version arbitrarily: **restricting data exposure** is the whole design goal of `IsolatedProject`.

### 7.4. Project dependency declarations remain safe

This is a standard declaration:

~~~groovy
dependencies {
    implementation project(':service')
}
~~~

Unlike doing:

~~~groovy
// Anti-pattern:
def serviceClasspath =
    project(':service').configurations.runtimeClasspath
~~~

The second form reads another project's mutable configuration container. For dependencies, rely on the variant-aware project dependency model and let Gradle prepare producer outputs.

---

## 8. Migrating Cross-Project Root Conventions to Convention Plugins

A common source of violations is root `subprojects { }` or `allprojects { }` mutating module state. For long-term shared build logic, **convention plugins** are the proper alternative.

### 8.1. Before and after model

**Before**:

~~~groovy
// Root build.gradle: cross-project mutation.
subprojects {
    apply plugin: 'java-library'
    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
~~~

**After**: each project applies a convention plugin itself:

~~~groovy
// core/build.gradle — excerpt.
plugins {
    id 'java-library'
    id 'demo.java-conventions'
}
~~~

`demo.java-conventions` configures **only the `Project` to which it is applied**; the root never reaches into child task containers.

### 8.2. build-logic included build skeleton

Layout:

~~~text
isolated-lab/
├── settings.gradle
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/groovy/demo.java-conventions.gradle
├── core/build.gradle
├── service/build.gradle
└── cli/build.gradle
~~~

Extended root `settings.gradle`:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'isolated-lab'
include 'core', 'service', 'cli'
~~~

`build-logic/settings.gradle`:

~~~groovy
rootProject.name = 'build-logic'
~~~

`build-logic/build.gradle`:

~~~groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
~~~

`build-logic/src/main/groovy/demo.java-conventions.gradle`:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

A subproject applies:

~~~groovy
plugins {
    id 'java-library'
    id 'demo.java-conventions'
}
~~~

This is a **migration template**—do not paste it alongside the existing duplicate config in the demo without removing duplication. JUnit dependencies and repositories still follow organizational policy. When modules require different plugins, split `java-library-conventions` and `application-conventions` rather than forcing libraries to apply `application`.

### 8.3. A convention plugin does not guarantee compatibility on its own

Even inside a plugin, the following remains unsafe:

~~~groovy
// Anti-pattern inside a plugin or build script:
def other = project.project(':core').tasks
~~~

Isolation comes from **API behavior**, not file extensions or living inside `build-logic`. Run diagnostics against both custom convention plugins and third-party plugins.

---

## 9. Settings Lifecycle Callbacks and Resolution Limits

Gradle offers `gradle.lifecycle.beforeProject`/`afterProject` to implement callbacks with safer state boundaries when configuring multiple projects from settings.

Example **Gradle 9.7+ snippet** in `settings.gradle`:

~~~groovy
gradle.lifecycle.beforeProject {
    group = 'org.example.academy'
}
~~~

The callback configures only the target project Gradle passes to it, without capturing the root mutable `Project` to modify child state. Still, per-module convention plugins are usually clearer and have better ownership for Java and quality policies.

### 9.1. Trap: lifecycle callbacks do not automatically resolve lazy plugins

If `demo.java-conventions` comes from:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

then a `beforeProject` callback registered directly in settings **does not automatically resolve that plugin's classpath**:

~~~groovy
// May fail if the plugin classpath has not been resolved:
gradle.lifecycle.beforeProject {
    apply plugin: 'demo.java-conventions'
}
~~~

Per Gradle docs, remedies are:

- Apply the plugin explicitly via `plugins { id 'demo.java-conventions' }` in each subproject (**simplest**).
- Register the callback from a **settings convention plugin** that already has the plugin on its classpath.
- Or pre-resolve the plugin in settings via `plugins { id '...' apply false }` per versioned docs before applying in the callback.

Do not rush to move convention plugins into `buildSrc` just to sidestep this limitation if included `build-logic` is otherwise the right architecture.

### 9.2. `IsolatedProject` is a “safe view”, not cross-project admin access

If you need the root project directory:

~~~groovy
gradle.lifecycle.beforeProject {
    def rootDirView =
        project.isolated.rootProject.projectDirectory
    println('Root directory: ' + rootDirView)
}
~~~

This is a configuration reference snippet; it reads only an immutable path. Never change it to `rootProject.version` or `rootProject.tasks`, as those properties are mutable.

---

## 10. Diagnostics Mode: Finding Incompatibilities by Version

### 10.1. Command on Gradle 9.7+

~~~bash
./gradlew help \
    --isolated-projects \
    -Dorg.gradle.isolated-projects.diagnostics=true
~~~

Windows:

~~~powershell
.\gradlew.bat help --isolated-projects -Dorg.gradle.isolated-projects.diagnostics=true
~~~

Diagnostics mode configures projects **sequentially** to report multiple violations in a reproducible order. It is not a maximum-performance mode; sequential configuration and disabled optimizations exist to gather a complete report. **Never benchmark speedups with diagnostics mode enabled.**

### 10.2. Scanning multiple workflows

~~~bash
./gradlew help --isolated-projects \
    -Dorg.gradle.isolated-projects.diagnostics=true

./gradlew :core:test --isolated-projects \
    -Dorg.gradle.isolated-projects.diagnostics=true

./gradlew :cli:test --isolated-projects \
    -Dorg.gradle.isolated-projects.diagnostics=true

./gradlew test --isolated-projects \
    -Dorg.gradle.isolated-projects.diagnostics=true
~~~

Inspect the **Configuration Cache HTML problems report** linked in Gradle's output. Even if `help` reports zero violations, still test `JavaCompile`, JUnit, and IDE sync, because lazy configuration or plugin-specific logic may not have executed yet.

### 10.3. Workflow for fixing a violation

1. Record Wrapper version, plugin versions, JDK, and task path.
2. Read the report to find the project/build scope and script/plugin line.
3. Classify as cross-project, project-to-build, cross-build, or callback shared state.
4. If caused by custom root config, move to a convention plugin.
5. If caused by reading root/group/version, switch to explicit Gradle properties/providers or a safe immutable view.
6. If caused by a vendor plugin, check for a supporting release or file a bug with a minimal reproducer.
7. Re-run diagnostics on the failing workflow.
8. Once violations reach zero, run standard Isolated Projects mode **without diagnostics** to verify correctness and performance.
9. Compare outputs against the baseline without the feature.
10. Document conclusion, owner, and target version for follow-up.

**A clean report on one command does not prove every build-logic path was exercised.** Any lazily configured plugin may reveal errors only on other tasks or IDE models.

### 10.4. Do not use the old warning mode as a migration solution

On 9.7+, `--configuration-cache-problems=warn` does not downgrade Isolated Projects violations. The supported migration mode is **diagnostics**, not “ignore errors to keep CI green”.

### 10.5. Dangerous ignore mode is for estimation only—never for releases

An option on 9.7+:

~~~bash
./gradlew help --isolated-projects \
    -Dorg.gradle.isolated-projects.dangerously-ignore-problems=true
~~~

lets Gradle **temporarily bypass certain violations** to estimate performance before fixing all build logic. Gradle warns that outputs may be **unreliable** and concurrency bugs can still fail the build.

Never commit:

~~~properties
org.gradle.isolated-projects.dangerously-ignore-problems=true
~~~

as a long-term policy. Never build/publish production artifacts, deploy, sign, or release in this mode; when violations are ignored, `BUILD SUCCESSFUL` is not proof of correctness.

---

## 11. IDE Sync Differs from CLI Tasks

Isolated Projects is designed to benefit large builds and IDE tooling models. However, IDE import/sync does not follow the exact same code path as `./gradlew help`.

### 11.1. Milestones in Gradle 9.9 docs

Current docs note parallel tooling model building can activate automatically with:

- Android Studio **Electric Eel (2022.1.1)** or newer.
- IntelliJ IDEA **2026.1.1** or newer.

Some earlier IntelliJ versions may require enabling **Enable parallel Gradle model fetching**. These milestones come from one Gradle version's docs and **do not replace** testing with your actual IDE, plugins, and Gradle version.

### 11.2. IDE sync requires the property file

A single CLI invocation:

~~~bash
./gradlew help --isolated-projects
~~~

does not turn on Isolated Projects for IDE sync. Per docs, IDE sync requires:

~~~properties
org.gradle.isolated-projects=true
~~~

in `gradle.properties`. Test in an isolated workspace first, avoiding committing to a shared repo before approval/policy sign-off. To roll back, delete the line or set it to `false` where supported.

### 11.3. IDE metrics to measure

| Measurement | Why |
| --- | --- |
| First/fresh import | Cost of building models from scratch |
| Warm sync | Potential reuse of tooling models |
| Sync after editing a build script | Checks invalidation and configuration cost |
| Sync after editing included `build-logic` | Checks broad cache invalidation |
| IDE CPU/RAM | Parallel model building can raise RAM pressure |
| Violation count | Must not be ignored |
| Source sets / dependency results | Must remain accurate compared to baseline |
| Sync loops / re-sync warnings | Exposes compatibility bugs |
| Gradle/IDE/plugin versions | Required for reproducibility |

Never take benchmarks published by the Gradle team and assume your project will see identical speedups. Module count, configuration logic, disk/RAM, Gradle version, and IDE model requests all affect results.

---

## 12. Is Your Isolated Projects Benchmark Fair?

### 12.1. Compare against a Configuration Cache baseline, not a weaker mode

On Gradle 9.7+:

**Baseline A: Configuration Cache enabled, Isolated Projects off:**

~~~bash
./gradlew help --configuration-cache \
    --no-isolated-projects --profile
~~~

**Variant B: Isolated Projects enabled:**

~~~bash
./gradlew help --isolated-projects --profile
~~~

`--profile` generates a Gradle timing report; `--scan`/Develocity offers a deeper timeline if organizational policy permits. Keep version, machine, Daemon, plugins, source, task selection, cache states, and measurement method identical.

### 12.2. Cold/miss and warm/hit are two different scenarios

- **Configuration Cache miss:** Gradle must reconfigure projects. This is where Isolated Projects can accelerate configuration.
- **Configuration Cache hit:** Gradle restores state and skips configuration. Isolated Projects adds little extra difference here.
- **Task execution:** still governed by Build Cache, up-to-date checks, JUnit runtime, and I/O. Never attribute every total-time change to Isolated Projects.

Do not use `--rerun-tasks` claiming to force a configuration miss: it affects task execution without guaranteeing configuration inputs changed. When a benchmark requires a controlled miss, state exactly which fixture/input changed and apply it identically to both modes.

### 12.3. Measurement template to fill in after running

| Workflow | Mode | Config median | Total median | p95 | Peak RAM | Violations |
| --- | --- | --- | --- | --- | --- | --- |
| `help`, cache miss | Baseline CC | Measure empirically | Measure empirically | Measure | Measure | 0 |
| `help`, cache miss | Isolated Projects | Measure empirically | Measure empirically | Measure | Measure | 0 |
| `:cli:test`, cache miss | Baseline CC | Measure empirically | Measure empirically | Measure | Measure | 0 |
| `:cli:test`, cache miss | Isolated Projects | Measure empirically | Measure empirically | Measure | Measure | 0 |
| IDE sync after build edit | Baseline | Measure empirically | Measure empirically | Measure | Measure | 0 |
| IDE sync after build edit | Isolated Projects | Measure empirically | Measure empirically | Measure | Measure | 0 |

**There are no fabricated timings in this lesson.** Every “Measure empirically” cell must be filled from your own project. Run multiple iterations, compute median/p95, and record cache-hit rates to prevent skewed comparisons.

### 12.4. What limits speedup

Per current documentation:

1. All projects are still configured whenever configuration runs.
2. Child projects wait for parent projects to configure first.
3. Work-graph discovery can remain a sequential bottleneck, especially for root selectors like `check`/`test` spanning many modules.
4. Project configuration parallelism is bounded by `org.gradle.workers.max`.
5. Parallelism consumes extra memory, potentially increasing GC/CPU contention.
6. Edits to included builds can invalidate many cached entries.
7. IDE model caching is not a shared remote cache across machines.
8. Configuration Cache hits already bypass configuration, leaving less room for improvement.
9. New features add overhead and plugin compatibility constraints.
10. Simple configurations with few modules may show negligible measurable gain.

### 12.5. `--parallel`, workers, and Configuration on Demand

`--parallel` historically governed task execution. When Isolated Projects is enabled in current Gradle, `--parallel` **is ignored** and adds no extra parallel project configuration speedup. Instead, `org.gradle.workers.max` bounds how many work units run concurrently.

Example:

~~~properties
org.gradle.workers.max=4
~~~

sets a cap of four workers for Gradle—not a guarantee that four projects always configure simultaneously. Parent ordering, plugin locks, and RAM still apply.

Configuration on Demand is also **ignored** when Isolated Projects is active per current docs: it does not automatically skip configuring unneeded modules. Never confuse parallel configuration with project configuration avoidance.

---

## 13. Behavior Changes in Gradle 9.x: Parent Project Property Lookups

Previously, some Groovy DSL property lookups could implicitly resolve properties/methods on parent projects. With Isolated Projects, Gradle no longer performs implicit parent lookups that way. Docs note deprecation of the legacy behavior starting in Gradle 9.6.

Example:

~~~groovy
def endpoint = findProperty('apiEndpoint')
~~~

can behave differently depending on where the property is defined and the Gradle mode. That **does not mean** all Gradle properties vanish: `gradle.properties` and `providers.gradleProperty` remain supported configuration-sharing mechanisms. Be explicit about value scope and source instead of relying on mutable parent `Project` state.

### 13.1. Use Provider instead of implicit lookup

~~~groovy
def endpointProvider =
    providers.gradleProperty('apiEndpoint')
        .orElse('https://example.org/api')
~~~

`example.org` is for technical examples. When a value is only needed during task execution, wire the provider to a typed `@Input Property<String>` instead of calling `get()` during configuration unnecessarily. Never store mutable config in root `ext` maps and read them from subprojects.

### 13.2. Feature preview to align behavior where supported

Gradle 9.x documentation mentions:

~~~groovy
// settings.gradle — only when the Gradle Wrapper supports this preview.
enableFeaturePreview('NO_IMPLICIT_LOOKUP_IN_PARENT_PROJECTS')
~~~

Do not paste this into Gradle 8.x or versions lacking the feature preview. If Gradle reports an unknown feature preview, consult the docs for that exact version.

### 13.3. Constraints added across releases

Looking at versioned docs:

- Gradle 9.2 added constraints on certain cross-project `TaskContainer.findByPath/getByPath` lookups.
- Gradle 9.4 improved grouping/deduplicating violations.
- Gradle 9.6 updated deprecations/parent lookups and tightened isolation rules.
- **Gradle 9.7** introduced incubating status, modern property flags, and clearer diagnostics.

Thus “passes on Gradle 9.7” does not guarantee “passes on every minor update”. Upgrading Gradle requires re-running diagnostics and compatibility tests.

---

## 14. Safe Evaluation Process Before Production

### Phase A — Inventory and Configuration Cache

1. Check Wrapper, JDK, IDE, and plugin versions.
2. Run baseline `help`, `:cli:test`, root `test`, and IDE sync.
3. Enable Configuration Cache first and fix its violations.
4. Capture baseline performance along with RAM/CPU.
5. Leave production publish jobs untouched.

### Phase B — Diagnostics and migration

1. Enable `--isolated-projects` on Gradle 9.7+.
2. When it fails, enable `org.gradle.isolated-projects.diagnostics=true`.
3. Read the HTML report, prioritizing root cross-project state access fixes.
4. Migrate to convention plugins or state-isolating callbacks.
5. Upgrade plugins or file vendor bugs with minimal reproducers.
6. Scan `help`, module tests, root tests, and IDE sync.

### Phase C — Local opt-in / performance assessment

1. Once target workflows have zero violations, turn off diagnostics.
2. Run standard Isolated Projects mode in a local environment/worktree.
3. Compare outputs, tests, and classpaths against baseline.
4. Measure cold/warm configuration and IDE sync on identical hardware/versions.
5. Check RAM/CPU so developer laptops and CI agents are not overloaded.
6. Document metrics, remaining risks, and rollback steps.

### Phase D — Decision and monitoring

While the feature remains **incubating and not recommended by Gradle for production artifacts**, do not enable it by default in release pipelines. You may continue local experimentation and monitor vendor/Gradle updates if the organization accepts the risk.

Future releases can change lifecycle status, APIs, or constraints. Re-evaluate upon every Wrapper/IDE/plugin upgrade rather than relying indefinitely on old conclusions.

### 14.1. Rollback

If enabled via CLI only, remove `--isolated-projects`. If configured via property:

~~~properties
org.gradle.isolated-projects=false
~~~

or remove the added line. Check that no legacy `org.gradle.unsafe.isolated-projects` alias remains set in another environment file. On Gradle 9.7+, you can also disable explicitly:

~~~bash
./gradlew help --no-isolated-projects
~~~

Never leave `dangerously-ignore-problems` in a shared build once experimentation ends.

---

## 15. Defining Compatibility: More Than Just `BUILD SUCCESSFUL`

A single `./gradlew help --isolated-projects` printing `BUILD SUCCESSFUL` does not prove full build-logic compatibility. Lazy plugin/task configuration can surface violations only when specific tasks or IDE models run.

Behaviors to verify:

| Check | Target |
| --- | --- |
| `help` | Basic project configuration |
| `:core:compileJava` | Core Java plugin/toolchain |
| `:service:test` | Project dependency / `Test` task configuration |
| `:cli:run` | Application plugin/task/runtime model |
| Root `test`/`check` | All subprojects and full work graph |
| IDE sync | Tooling model builders |
| Editing `build-logic` | Cache invalidation / plugin loading |
| Upgrading vendor plugins | Support / version regressions |
| Output comparison | No wrong or missing artifacts |
| Benchmarks | Real measurable benefit, not just valid CLI flags |

### 15.1. Task dependency graph must still be accurate

If a `:cli` task consumes a generated file from `:core`, wire task output providers or declared project artifact dependencies—do not grab `project(':core').tasks.getByName(...)` and hardcode paths. Isolated Projects demands **eliminating mutable model coupling**, not replacing Gradle's task graph.

### 15.2. Track plugin compatibility across build logic

An Android-only plugin can break IDE sync even while Java module tests pass. Assign ownership clearly:

- Internal convention plugins: build team fixes/tests.
- External plugins: track release notes/upgrades and file issues.
- IDE plugins/model builders: coordinate with IDE/language plugin teams.
- Gradle Wrapper: build/release engineers decide upgrades.
- Product CI: maintain the verified production artifact baseline.

### 15.3. When should you hold off on enabling it?

- Wrapper does not support the feature/flags.
- Configuration Cache does not pass yet.
- Critical third-party plugins are incompatible.
- IDE sync errors out or omits module models.
- Increased memory/GC pressure slows builds down.
- Codebase is too small to have a configuration bottleneck.
- Release artifacts demand reliability while Gradle still warns against production use.
- Passing requires `dangerously-ignore-problems`.

“Keep disabled for now” is a valid evaluation outcome when documented with reasons and conditions to revisit.

---

## 16. Symptom-Based Troubleshooting

| Symptom | Likely cause | Remedy |
| --- | --- | --- |
| `Unknown command-line option '--isolated-projects'` | Wrapper too old | Check `./gradlew --version`; read matching version docs |
| New property fails to activate feature | Old version / alias conflict | Check `org.gradle.isolated-projects` and legacy property |
| Error combining Isolated Projects + Configuration Cache disabled | Feature requires Configuration Cache | Do not disable CC when enabling isolation |
| `Project ':cli' cannot access Project.version...` | Cross-project mutable read | Use project-local property/`Provider`/convention |
| `Project ':cli' cannot access TaskContainer...` | Looking up another module's tasks | Use task output `Provider` / project dependency |
| Many errors originating from `subprojects` | Root mutating child project models | Apply convention plugin inside each module |
| Errors from build-scope listeners | Callback registered in wrong scope | Use Settings lifecycle API |
| `Plugin with id ... not found` in `beforeProject` | Lazy plugin resolution has not occurred | Apply per module or via settings convention plugin |
| `help` passes, `test` fails | Different lazy task/plugin code paths | Run diagnostics per workflow |
| CLI passes, IDE sync fails | Differing tooling model/IDE/plugin support | Check plugin/IDE version matrix |
| Diagnostics mode is slow | Sequential configuration to collect errors | Never benchmark speed in diagnostics mode |
| Dangerous mode passes yet outputs are wrong | Constraints were bypassed | Do not trust artifacts; fix violations |
| `--parallel` adds no speedup | Flag is ignored in isolated mode | Measure actual configuration work |
| Configuration on Demand skips no modules | Current limitation | Do not promise project avoidance |
| Gradle Daemon uses more RAM | Parallel project configuration | Tune workers/RAM and re-measure |
| Editing included build invalidates config cache broadly | Current limitation | Monitor invalidation frequency; refactor if worthwhile |
| Root property lookup behaves differently | No implicit parent lookup | Use explicit Gradle providers |
| `project(':core')` mistaken for a violation | Confusing project dependency with mutable access | Declarative dependencies are valid |
| Java toolchain not found | Separate JDK/resolver issue | Configure JDK 17; don't blame Isolated Projects |
| TestKit passes on old version, fails on new | Tightened constraints / changed Gradle API | Check support matrix and compatibility tests |
| Clean second run is not faster | Bottleneck is in execution, not configuration | Separate config vs. exec instead of judging total time |
| Vendor plugin lacks support | Classpath/Project mutable access | Upgrade, file issue, defer adoption |

### 16.1. Debug decision tree

~~~text
1. Wrapper version confirmed?
           |
           v
2. Which flags/properties does this version support?
           |
           v
3. Is Configuration Cache already compatible?
           |
           v
4. Do plugins and IDE appear on the support matrix?
           |
           v
5. help --isolated-projects + diagnostics (9.7+)
           |
           v
6. Cross-project state, build-scope, or vendor issue?
           |
           v
7. Convention plugin / safe Provider / isolated view
           |
           v
8. Test module tasks + root test + IDE sync
           |
           v
9. Compare outputs/correctness + cold/miss benchmarks
           |
           v
10. Local opt-in, continue migration, or roll back
~~~

---

## 17. Self-Assessment Exercises

### Exercise 1 — Is Isolated Projects enabled by default in Gradle 9.7?

**No.** 9.7 promoted it to incubating; it remains opt-in. Incubating status does not mean every plugin supports it.

### Exercise 2 — Can `--isolated-projects` be used with every Gradle 8.x release?

**No.** Check exact versioned docs and the Wrapper. Earlier previews used `org.gradle.unsafe.isolated-projects` and may lack the modern CLI flag.

### Exercise 3 — Do Isolated Projects and Build Cache solve the same problem?

**No.** Isolated Projects optimizes project configuration; Build Cache reuses task outputs.

### Exercise 4 — Does a Configuration Cache hit make Isolated Projects useless?

Not completely, though when configuration is already skipped there is little configuration work left to parallelize. Measure cache-miss scenarios and IDE sync.

### Exercise 5 — Is reading `rootProject.version` safe because it's read-only?

**No.** `version` is mutable project state. Reading it from a child project still violates isolation boundaries.

### Exercise 6 — Is `implementation project(':core')` a violation?

**No.** It is a declarative Gradle dependency API, not a mutable project-model read.

### Exercise 7 — Why use a convention plugin?

Because each module applies the plugin itself and the plugin configures only its target project. No root `subprojects` block mutates child projects.

### Exercise 8 — Should diagnostics mode be used to benchmark speed against baseline?

**No.** It intentionally runs configuration sequentially to report all violations. Turn diagnostics off before benchmarking speed.

### Exercise 9 — Can `dangerously-ignore-problems` be used when publishing artifacts?

**No.** It bypasses safety guards and can yield corrupt outputs. Never use it for production, signing, or releases.

### Exercise 10 — Does running CLI `help --isolated-projects` once enable it for IDE sync?

No. IDE sync requires `org.gradle.isolated-projects=true` in the appropriate properties file and actual IDE/plugin support.

### Exercise 11 — Why doesn't `--parallel` speed up config in isolated mode?

Under current Gradle behavior, the Parallel Execution flag is ignored in Isolated Projects mode. Configuration concurrency is managed by the feature and worker settings.

### Exercise 12 — Does `:cli:run` passing prove the entire repository is compatible?

No. Other tasks and IDE models may execute distinct build logic. Test the full task/workflow matrix.

### Exercise 13 — Can you set `org.gradle.configuration-cache=false` with Isolated Projects?

No; Isolated Projects builds on top of Configuration Cache.

### Exercise 14 — Can you replace `rootProject.version` with `project(':core').version`?

No. That merely moves the mutable cross-project read; switch to an independent provider/property source.

### Exercise 15 — When should you upgrade Gradle before evaluating?

When the Wrapper is too old / experimental APIs lack diagnostics and your environment allows an upgrade backed by thorough tests. Do not upgrade solely to view a report if production plugins are incompatible.

### Exercise 16 — What if subprojects rely on root property lookups for versions?

Check Gradle 9.6+ implicit parent lookup deprecations and switch to explicit `providers.gradleProperty` or a project-local convention policy.

### Exercise 17 — Why might a 3-module build show no speedup?

Too little configuration work; parallel configuration overhead can outweigh gains. Measure on realistic workloads.

### Exercise 18 — Does Isolated Projects skip configuring unrelated modules?

Per current Gradle docs: **not yet**. All projects are configured when configuration runs; Configuration on Demand is ignored.

### Exercise 19 — What should you do when a vendor plugin triggers violations?

Capture version/stack trace, check for an updated release, file an issue with a minimal reproducer, and defer rollout if the plugin is critical.

### Exercise 20 — Is deciding “do not enable yet” a failure?

No. When a feature is incubating, threatens correctness, or conflicts with release policies, deferring adoption with documented evidence is the responsible engineering decision.

## 18. Pre-Decision Checklist for Isolated Projects

1. Checked `./gradlew --version` and `gradle-wrapper.properties`?
2. Consulted Gradle docs for the **exact version**?
3. Aware that Gradle 9.7 marks the experimental → incubating transition?
4. Verified flags/properties match the current Wrapper?
5. Avoided mixing conflicting legacy and new properties?
6. Verified Configuration Cache already passes for target workflows?
7. Inventoried plugins, IDE, JDK, and support status?
8. Eliminated common root cross-project mutations?
9. Removed `rootProject.version` / `project(':x').tasks` mutable cross-project reads?
10. Adopted convention plugins or properly scoped state-isolating callbacks?
11. Restricted `IsolatedProject` usage to safe immutable data?
12. Verified plugin resolution if using settings lifecycle callbacks?
13. Handled implicit parent property lookup deprecations per version?
14. Run diagnostics mode and reviewed HTML problems reports?
15. Tested Java compilation, JUnit, application run, and full task selectors?
16. Tested IDE sync with real IDE/plugin versions?
17. Compared expected stdout/outputs against baseline?
18. Separated cold/miss and warm/hit benchmarks?
19. Measured median/p95, CPU/RAM, and worker counts?
20. Kept `dangerously-ignore-problems` away from production artifacts?
21. Defined a rollback path and an owner tracking release notes?
22. Maintained a support matrix for Gradle minor upgrades?
23. Confirmed a genuine performance benefit on your project's workload?
24. Stated **clear applicability conditions** rather than promising unconditional speedups?

## 19. Official Reference Documentation

- [Gradle — Isolated Projects, version 9.9](https://docs.gradle.org/9.9.0/userguide/isolated_projects.html): constraints, diagnostics, limitations, IDE sync, and migration.
- [Gradle — Isolated Projects, current docs](https://docs.gradle.org/current/userguide/isolated_projects.html): latest updates; cross-check against your Wrapper.
- [Gradle Blog — Introducing Isolated Projects (6 Aug 2026)](https://blog.gradle.org/introducing-isolated-projects): experimental → incubating transition in Gradle 9.7, warning against production artifacts.
- [Gradle 9.7.1 Release Notes](https://docs.gradle.org/9.7.1/release-notes.html): incubating status, strict violations, and deprecated legacy property aliases.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): Isolated Projects property and `workers.max`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): cache keys, configuration reuse, task graph.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): unsupported model references/listeners.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): settings includes, project paths.
- [Gradle — Project Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies_between_subprojects.html): `implementation project(':module')`.
- [Gradle — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html): reusable build logic scoped to target projects.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): included `build-logic` build.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): version-specific CLI flags.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning distributions.
- [Gradle — Performance](https://docs.gradle.org/current/userguide/performance.html): profiling bottlenecks.

**Closing takeaway:** Evaluating Isolated Projects starts with your **Gradle Wrapper version**, followed by Configuration Cache compatibility, plugin/IDE support, diagnostics, output correctness, and measured benchmarks. A new flag is neither a guaranteed speedup nor production readiness; while the feature is incubating, local opt-in or deferring adoption may be wiser than enabling it by default.
