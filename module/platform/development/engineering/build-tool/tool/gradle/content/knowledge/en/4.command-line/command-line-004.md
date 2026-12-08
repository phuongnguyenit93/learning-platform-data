# Gradle CLI: Distinguishing `clean`, `check`, `assemble`, and `build` by Plugin

## 1. Objective and Key Takeaway

The four names `clean`, `check`, `assemble`, and `build` commonly appear in Gradle projects, yet **they are task names provided/configured by plugins**, not four fixed operations applied identically to every codebase. Plugins decide which tasks exist, which task is wired to which, and what the final artifacts are.

After this lesson, you will be able to:
- Choose the right command when you only want to delete outputs, only want quality checks, only want packaging, or want to run a full build.
- Distinguish a **lifecycle task** (an orchestrating task) from an **action/worker task** (compiling, running tests, building a JAR/ZIP, etc.).
- Explain why running the same `gradlew build` yields different outcomes across a Java library, an application, and a project applying only the Base plugin.
- Read the task graph and recognize whether tests, static analysis, coverage, and application distributions are wired into the build.
- Use proper task paths in multi-project builds and avoid drawing wrong conclusions from a `BUILD SUCCESSFUL` line.

**Command convention:** Run from the root directory containing the Gradle Wrapper. Linux/macOS: `./gradlew`; Windows PowerShell: `.\gradlew.bat`. If there is no Wrapper yet, you can use an installed Gradle to generate it with `gradle :wrapper`, then use the Wrapper for subsequent runs.

## 2. Tasks and Plugins: Why Identical Names Do Different Work

The `base` plugin creates the standard lifecycle tasks. The `java` plugin automatically applies the Base plugin and hooks Java tasks into them; `java-library` inherits Java behavior; `application` also applies the Java and Distribution plugins. Quality-check plugins such as Checkstyle can attach additional check tasks to `check`.

A **lifecycle task** usually derives its meaning from *the tasks it depends on* (`dependsOn`). It does not necessarily contain compilation/testing/packaging actions inside itself. When you run `build`, Gradle constructs the dependency graph and executes the tasks needed to satisfy `build`.

**Conceptual** graph with the Java plugin:

~~~text
                  build
                 /     \
            assemble   check
               |         |
              jar       test
               |         |
             classes  testClasses
                 \      /
               compileJava ...
             
clean  (separate task, NOT a default dependency of build)
~~~

This is a simplified diagram to show relationships; in practice, `test` also needs the classpath and the corresponding compilation/resource-copying tasks. **Do not assume `assemble` always runs before `check` or vice versa**: the two branches have no direct ordering constraint between them; Gradle schedules according to the dependency graph and input/output information.

## 3. Quick Comparison of the Four Tasks

| Task | Standard Meaning from Base Plugin | In a Typical Java Project | What You Should **Not** Infer |
| --- | --- | --- | --- |
| `clean` | Deletes the project's `layout.buildDirectory` output directory (default `build/`) | Deletes compiled outputs, JARs, reports, etc. inside the build directory | Does not delete sources, Gradle dependency caches, or automatically run `build` |
| `check` | Aggregation point for quality **verification** tasks | Java plugin wires `test`; other plugins may add lint/static analysis | Does not create a JAR by itself since `check` is for verification; nor does it mean every kind of test is configured |
| `assemble` | Aggregation point for **producing artifacts** for consumption/distribution | Java plugin wires `jar`; Application/Distribution plugins may add ZIP/TAR | Does not run tests by default or guarantee artifact quality |
| `build` | Lifecycle task depending on **`check` and `assemble`** | Combines verification/tests and artifacts from applied plugins | Does not automatically deploy, publish, run the app, or clean outputs first |

**Relationship summary:** `build = check + assemble` at the task-dependency level; this is **not the sum of two separate shell commands**. `clean` is independent. In practice, both branches can share the `classes` task, so Gradle does not need to compile the same inputs twice just because `build` has two dependencies.

### 3.1. `clean` — Cleans Outputs, Not the Whole System

With the Base plugin, `clean` is a `Delete`-type task that deletes the **project's build directory**; its path can be changed via `layout.buildDirectory`. In a multi-project build, each project has its own build directory. The `clean` task selector from root can select matching `clean` tasks across the project tree; `:app:clean` targets only `:app`.

~~~bash
./gradlew clean
./gradlew clean build
~~~

These two commands are not equivalent: the first only cleans; the second requests cleaning and then building. `build` does not invoke `clean` automatically. Gradle respects the safe ordering requested in `clean build`, so `clean` cannot delete artifacts just produced by `build`.

After `clean`, the next build usually has to recompile because outputs were deleted. However, downloaded dependencies in Gradle User Home (typically `~/.gradle/caches`), source files, VCS data, and outputs outside the build directory **do not disappear**. Therefore:
- `clean` is not a "clear all caches" command, nor does it replace `--refresh-dependencies`.
- You do not need to run `clean` before every `build`; Gradle has up-to-date checks and a build cache.
- Do not treat `clean` as a universal fix for dependency or configuration errors.

### 3.2. `check` — Verifies Whatever Is Wired Into It

The Base plugin gives `check` as a gathering point for verification tasks. **The Base plugin itself does not create Java tests**. When `java` is applied, `check` depends on `test`. When Checkstyle is applied in a Java project, `check` can also invoke `checkstyleMain` and `checkstyleTest`. Additional test suites, coverage checks, or custom tasks **participate in `check` only if a plugin or build script actually connects them**.

~~~bash
./gradlew check
./gradlew check --dry-run
~~~

`--dry-run` shows the tasks planned to be requested/run without **executing task actions**. Use it to verify whether `check` connects to `test`, `checkstyleMain`, etc.; do not treat `--dry-run` as passing tests.

Important: `check` can indirectly trigger `compileJava` and `compileTestJava` so tests can run. "`check` does not package" **does not mean** "`check` does not compile".

### 3.3. `assemble` — Builds Artifacts, Does Not Replace Testing

The Base plugin creates the `assemble` lifecycle task and lets other plugins attach artifact-building duties. With the Java plugin, `assemble` depends on `jar`; `jar` in turn needs `classes`, so Gradle compiles code and builds the JAR as needed.

~~~bash
./gradlew assemble
./gradlew assemble --dry-run
~~~

With the Java plugin, outputs typically land in `build/libs/`. `assemble` **does not depend on `test` by default**: producing a JAR does not prove tests ran or passed. If `application` is used, ZIP/TAR distribution archives from the Distribution plugin are also wired into `assemble`.

### 3.4. `build` — Combines Artifacts and Verification

The Base plugin defines `build` as depending on `check` and `assemble`. With Java, this usually includes both `test` and `jar`. If other plugins attach tasks to those two branches, `build` naturally includes them.

~~~bash
./gradlew build
./gradlew build --dry-run
~~~

Gradle **does not automatically know** that integration tests, security scans, Docker images, code coverage, artifact uploads, or production deployment belong in `build`. They appear only when a plugin or build script wires them into the graph. If tests fail, `build` fails; do not assume artifacts have or have not been built at the moment of failure because the order between the two branches is not fixed.

## 4. How Meanings Change by Plugin

| Plugin on Project | `clean` | `check` | `assemble` | `build` |
| --- | --- | --- | --- | --- |
| `base` | Deletes build directory | Provides verification hook; no Java tests by default | Provides artifact hook; no JAR by default | Depends on lifecycle tasks `check` and `assemble`; may do virtually nothing if no tasks are attached |
| `java` | Same as Base | Runs `test`, plus any attached checks | Runs `jar` (and extra artifacts if configured) | Includes `check` and `assemble`, i.e., tests and JAR in a typical Java setup |
| `java-library` | Same as Java | Inherits Java verification | Inherits JAR and provides `api`/`implementation` model for libraries | Same as Java plus tasks wired by other plugins |
| `application` | Same as Java | Java verification as above | JAR plus ZIP/TAR distributions from Distribution plugin | Includes verification and app packaging; **does not automatically execute the `run` task** |
| `checkstyle` with `java` | No change to basic meaning | Attaches Checkstyle analysis tasks for source sets | Does not turn `assemble` into a verification task | `build` will include Checkstyle because it invokes `check` |
| `jacoco` with `java` | No change to basic meaning | Does **not automatically** wire `jacocoTestCoverageVerification` into `check` | Does not generate coverage reports via `assemble` | To fail the build on coverage, you must configure rules and wire them appropriately |

Note on the `base` row: a build applying only the Base plugin can report `BUILD SUCCESSFUL` while running **zero tests and producing zero artifacts**. The four task names are **extensible plugin conventions**, not proof that the build meets quality requirements.

### 4.1. Java Library and Application: Choosing the Right Output

- `java-library`: for Java libraries. `assemble` produces a JAR; `check` runs configured verifications. This plugin lets you expose dependencies via `api` when the library's public API requires it.
- `application`: for JVM applications with a main class. This plugin applies the Java and Distribution plugins, adding `run`, `startScripts`, `distZip`, `distTar`, and `installDist`. Distribution packages wire into `assemble`, so `build` produces them too.
- `run` is a **separate task for running the application**; `build` does not invoke `run` by default. `installDist` is likewise a separate task when you want to install the application into a local directory for inspection.

### 4.2. Checkstyle and JaCoCo: Avoiding "Plugin Enabled Means Everything Is Checked"

The Checkstyle plugin attaches `checkstyleMain` and `checkstyleTest` to `check` when used with Java. However, you must provide an appropriate Checkstyle configuration (by default at `config/checkstyle/checkstyle.xml`) and treat rule violations as real verification failures.

JaCoCo has a notable difference: `jacocoTestReport` does not depend on `test` by default; `jacocoTestCoverageVerification` is also **not** a default dependency of `check`. Thus, merely adding `id 'jacoco'` does not mean `./gradlew build` will fail the build when coverage is below threshold. You must configure violation rules and explicitly wire the verification task into `check`.

## 5. Practice Lab: Observing the 4 Commands on the Same Java 17 Project

### 5.1. Create a Small Project

This example uses **Gradle Groovy DSL**. Keep the Gradle Wrapper at the project root; if there is no Wrapper, use an installed Gradle to run `gradle :wrapper` once. Required files:

~~~text
task-lifecycle-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/example/Calculator.java
    ├── main/java/example/App.java
    └── test/java/example/CalculatorTest.java
~~~

**`settings.gradle`:**

~~~groovy
rootProject.name = 'task-lifecycle-lab'
~~~

**`build.gradle`:**

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

The JUnit versions are for this lab only, not a claim of the latest release. You need a JDK 17 recognized by Gradle toolchains (or a configured toolchain download mechanism) and network access the first time dependencies are downloaded.

**`src/main/java/example/Calculator.java`:**

~~~java
package example;

public final class Calculator {
    private Calculator() {
    }

    public static int sum(int a, int b) {
        return a + b;
    }
}
~~~

**`src/main/java/example/App.java`:**

~~~java
package example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Result: " + Calculator.sum(2, 3));
    }
}
~~~

**`src/test/java/example/CalculatorTest.java`:**

~~~java
package example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, Calculator.sum(2, 3));
    }
}
~~~

The three Java files have packages matching their directories and use valid Java 17 syntax. The `java` plugin compiles the two main source files, and the test task uses JUnit Jupiter to run `CalculatorTest`. `main` is executed independently after building; `java` does not provide a `run` task automatically.

### 5.2. Read the Task Graph Before Running for Real

~~~bash
./gradlew tasks --all
./gradlew assemble --dry-run
./gradlew check --dry-run
./gradlew build --dry-run
~~~

What to observe (not a verbatim copy of Gradle logs):
- `assemble` pulls in `classes` and `jar`.
- `check` pulls in `test`; `test` needs `testClasses`, so it also compiles main and test code as needed.
- `build` includes both the `assemble` and `check` branches.
- `clean` does not appear automatically in `build --dry-run` because `build` does not depend on `clean`.

The exact number, order, and status of tasks on the console depend on Gradle, plugins, source sets, and other customizations. Do not memorize a fixed list of task log lines instead of reading dependency relationships.

### 5.3. Run Each Command and Observe the Output

~~~bash
./gradlew clean
./gradlew assemble
./gradlew check
./gradlew build
~~~

1. After `clean`, outputs in the project's `build/` are deleted. Even if no outputs existed yet, the task can still succeed.
2. After `assemble`, check `build/libs/` for the JAR. In this `java` example, this step does not actively request tests.
3. After `check`, check whether the `test` task executed or was determined `UP-TO-DATE`; test results are normally at `build/reports/tests/test/index.html` if tests ran.
4. After `build`, inspect the overall result; tasks already run in steps 2–3 may report `UP-TO-DATE` because inputs/outputs did not change.

Run the Java class with `java` to verify application output (after running `assemble`, `build`, or `classes`):

~~~bash
java -cp build/classes/java/main example.App
~~~

**Exact stdout of the Java program:**

~~~text
Result: 5
~~~

Gradle commands include additional task logs, timing, and runtime messages; do not confuse `BUILD SUCCESSFUL` logs with the stdout of `App`. To run via Gradle, apply the `application` plugin and set `application.mainClass` appropriately.

### 5.4. Controlled Experiment: Can Building Artifacts Substitute for Tests?

In a **copy of the practice project**, temporarily change the assertion in `CalculatorTest` to `assertEquals(6, Calculator.sum(2, 3));`, while the production code still returns 5.

~~~bash
./gradlew assemble
./gradlew check
./gradlew build
~~~

Expected results:
- `assemble` can still succeed because the JAR-building branch **does not run `test` by default**.
- `check` fails when `test` runs the failing assertion.
- `build` fails because it depends on `check`, regardless of whether artifact-building tasks have finished or not depending on task scheduling.

Restore `assertEquals(5, ...)` and re-run `./gradlew check`. **This is practical proof** of the difference in meaning between `assemble` and `check`.

## 6. Observing Changes When Swapping or Adding Plugins

### 6.1. Applying Only the Base Plugin

In a **separate practice project**, `build.gradle` can simply be:

~~~groovy
plugins {
    id 'base'
}
~~~

Run `./gradlew tasks`, `./gradlew check`, `./gradlew assemble`, and `./gradlew build`. Standard lifecycle tasks exist, but there is no `compileJava`, `test`, or `jar` created by the Base plugin. Without custom tasks, a successful build message does not prove Java code was tested or packaged.

### 6.2. Changing the Java Project to an Application

In the Section 5 project, **replace** the plugins block and add application configuration (keeping toolchain, dependencies, and test config):

~~~groovy
plugins {
    id 'application'
}

application {
    mainClass = 'example.App'
}
~~~

This replaces the previous `plugins { id 'java' }` block, not a standalone complete build file. `application` automatically pulls in the Java plugin and the Distribution plugin.

~~~bash
./gradlew run
./gradlew assemble
./gradlew build
./gradlew distZip
./gradlew installDist
~~~

`run` prints `Result: 5` from the application; `assemble` packages both the JAR and ZIP/TAR distributions (outputs typically in `build/distributions/`); `installDist` creates an installation directory for the app (typically in `build/install/`). `build` still depends on `check` and `assemble` but **does not automatically invoke `run` or `installDist`**. The difference comes from the plugins, not from the meaning of the `build` command name changing.

### 6.3. Wiring a Custom Verification Task Into `check`

In the Section 5 Java project, append the following **at the end of `build.gradle`** while keeping the Java plugin:

~~~groovy
tasks.register('verifyMainSource') {
    doLast {
        if (!project.file('src/main/java/example/App.java').isFile()) {
            throw new GradleException('Missing App.java')
        }
    }
}

tasks.named('check') {
    dependsOn tasks.named('verifyMainSource')
}
~~~

Now both `./gradlew check` **and** `./gradlew build` require `verifyMainSource`, whereas `./gradlew assemble` does not require it. This is how Gradle conventions are extended: **attach verifications to `check`**. This check task merely illustrates verifying file existence and does not replace behavioral tests.

For artifacts produced by custom tasks, follow the analogous principle: wire artifact-producing tasks into `assemble` instead of arbitrarily wiring them directly into `build`, so that `assemble` and `build` both reflect the releasable outputs.

## 7. Using Commands in Multi-Project Builds

Suppose `settings.gradle` has:

~~~groovy
rootProject.name = 'multi-task-lab'
include 'core', 'app'
~~~

`core/build.gradle` uses `java-library`, and `app/build.gradle` uses `application`. From root:

~~~bash
./gradlew projects
./gradlew build
./gradlew :core:check
./gradlew :core:assemble
./gradlew :app:build
./gradlew :app:clean
./gradlew clean build
~~~

- `./gradlew build` is a **task selector**: it selects matching `build` tasks at root and subprojects beneath it, building multiple projects across the tree.
- `:core:check` requests only `:core`'s verification tasks and their required dependencies.
- `:core:assemble` produces `:core`'s artifacts and does not test `:app` by default.
- `:app:build` requests the application's build and the task dependencies needed to build it. **Do not assume `:core:check` will run** merely because `:app` has a code dependency on `:core`.
- `:app:clean` cleans only `:app`'s build directory; to clean multiple projects from root, use the `clean` task selector appropriately.

**Note:** Project dependencies (`implementation project(':core')`) let Gradle obtain the needed outputs and compilation order, but they do not automatically establish a policy of "verify all depended-upon projects" when invoking `:app:build`. When CI must verify every project, run the appropriate task across the whole build or explicitly list the required tasks.

## 8. Reading Logs and Confirming Which Tasks Actually Executed

Useful commands to avoid guessing:

~~~bash
./gradlew help --task build
./gradlew tasks --all
./gradlew check --dry-run
./gradlew assemble --dry-run
./gradlew build --info
./gradlew build --rerun-tasks
~~~

- `help --task build`: asks Gradle which projects own that task and what it does.
- `tasks --all`: inspects available tasks; a task's presence **does not guarantee** it has the dependencies you expect.
- `--dry-run`: previews the execution plan without running task actions. Listed tasks typically show `SKIPPED` due to dry-run; this is not a sign of failing tests.
- `--info`: shows more detail on task selection, caching, up-to-date checks, and dependencies.
- `--rerun-tasks`: forces tasks in the graph to re-run without deleting the build directory like `clean`.

Common task statuses:

| Status | Accurate Interpretation |
| --- | --- |
| `UP-TO-DATE` | Declared inputs/outputs allow Gradle to skip the action because outputs remain valid; normal optimization |
| `FROM-CACHE` | Gradle restored task outputs from the build cache instead of re-executing the action |
| `NO-SOURCE` | Source task had no matching input files; if this is `test`, check whether tests are actually being discovered |
| `SKIPPED` | Task was skipped due to conditions, configuration, or execution mode; check logs/task config for why |
| `FAILED` | A task failed; read the exact task path and root cause rather than blaming the `build` lifecycle by default |

In particular, `BUILD SUCCESSFUL` only states that **the requested and validly scheduled tasks** completed. If a project declares no tests, tests are not discovered, or someone passed `-x test`, a successful result **does not prove product quality**.

### Misconceptions to Avoid

1. **"`build` always cleans the build directory first."** False; to clean, invoke `clean`. Use `clean build` when you genuinely need a clean rebuild.
2. **"`assemble` runs all tests."** False in standard Java setups. `assemble` focuses on artifacts; `check` focuses on verification.
3. **"`check` always runs security scans, integration tests, and coverage."** False; it only runs tasks wired into `check`, directly or via plugins.
4. **"`build` means running the application."** False; to run with the Application plugin, use `run`.
5. **"Adding JaCoCo makes `build` fail on low coverage automatically."** False; the coverage verification task must be configured and wired into `check`.
6. **"`clean` clears the dependency cache and fixes all errors."** False; `clean` only handles the project's configured build output directory.
7. **"`:app:build` always runs `:core:check`."** False; distinguish compilation project dependencies from per-project verification policies.
8. **"`build -x test` still verifies all tests."** False; `-x test` excludes the specified `test` task. Never use it as proof that tests passed.

## 9. Checklist and Practice Exercises

### Choosing Commands by Need

| What do you need? | Starting Command | What to Verify |
| --- | --- | --- |
| Clean outputs before analyzing stale build artifacts | `./gradlew clean` | The build directory path being cleaned |
| Run tests/lint without requiring full packaging | `./gradlew check` | Which tasks are attached to `check` |
| Build JAR/distribution packages for quick testing | `./gradlew assemble` | Plugins, artifacts, and output paths |
| Run standard verification + produce standard artifacts | `./gradlew build` | Both `check`/`assemble` branches and all required checks |
| Verify and package from fresh outputs | `./gradlew clean build` | Proper ordering, accepting the rebuild cost |
| Build only one project in a monorepo | `./gradlew :app:build` | Not missing tests of other projects if CI requires them |

### Self-Check Exercises

**Exercise 1.** A project applies only `base`, with no custom tasks. `./gradlew build` succeeds. Can you conclude JUnit tests ran? **Answer:** No. The Base plugin provides only lifecycle tasks; there are no Java tests.

**Exercise 2.** A `java` project has a failing test. Why can `assemble` succeed while `build` fails? **Answer:** `assemble` depends on `jar`, whereas `build` additionally depends on `check`, and `check` depends on `test`.

**Exercise 3.** When replacing `java` with `application`, what additional artifacts can `assemble` produce? **Answer:** Application distribution ZIP/TAR archives along with launch scripts, in addition to the JAR.

**Exercise 4.** After applying JaCoCo, does `check` automatically fail when coverage is below threshold? **Answer:** Not yet. You must configure `jacocoTestCoverageVerification` and wire it into `check`.

**Exercise 5.** In a build with `:core` and `:app`, to run verification across the entire project from root, which command should you start with? **Answer:** `./gradlew check` (task selector), then inspect each project's task graph; do not assume `:app:check` runs `:core:check`.

**Completion criteria:** You can sketch `build -> {check, assemble}`, verify `jar`/`test`/`distZip` in the graph by plugin, explain why `clean` is independent, and accurately state the scope of `:project:task`.

## Official Documentation for Reference

- [Gradle — Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): source defining `clean`, `check`, `assemble`, and `build`.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): `jar`, `test` tasks and lifecycle wiring.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `distZip`, `distTar`, and application distributions.
- [Gradle — Checkstyle Plugin](https://docs.gradle.org/current/userguide/checkstyle_plugin.html): connecting quality checks to `check`.
- [Gradle — JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html): coverage reports and verification not automatically attached to `check`.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/gradle_command_line.html): task selectors, `--dry-run`, `--rerun-tasks`, and safe ordering.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/intro_multi_project_builds.html): task names vs. fully qualified task paths.
