# Previewing the Execution Plan with --dry-run and Excluding Tasks with -x

When running `./gradlew build`, Gradle does not simply execute a single command: it selects **a set of tasks**, resolves dependencies among them, and then executes the required tasks. Before running for real, you often want to know "Which tasks does Gradle plan to run?". In another situation, you want to "omit a task from this build run".

Two command-line options serve those two purposes:

- **`--dry-run` (short `-m`)**: previews the tasks Gradle would select, without **running task actions**.
- **`-x <task>` (long form `--exclude-task <task>`)**: **excludes the specified task** from the execution schedule; the remaining tasks can still execute normally.

This lesson covers **Gradle Command Line**. Examples use the Gradle Wrapper (`./gradlew` on Linux/macOS or `gradlew.bat` on Windows); if using a globally installed `gradle`, the option syntax is the same. The goal is to read task plans accurately, understand the effects of exclusion, know their limits, and apply them safely to Java/Gradle projects.

## 1. First, Understand What an "Execution Plan" Is

A task is a unit of work in Gradle, such as `compileJava`, `test`, `jar`, `build`, or a custom registered task. A task can **depend** on other tasks via `dependsOn`. Requesting execution of one task pulls its required dependencies into the **task graph**, rather than running only the task name typed on the command line.

Example relationship:

```mermaid
flowchart TD
    Prepare["prepare"] --> Compile["compileDocs"]
    Prepare --> Verify["verify"]
    Compile --> Bundle["bundle"]
    Verify --> Bundle
```

If you request `bundle`, Gradle needs `prepare`, `compileDocs`, `verify`, and `bundle`. `prepare` must happen before its two dependent tasks; `bundle` must happen after `compileDocs` and `verify`. However, there is no ordering relationship between `compileDocs` and `verify` in this example, so do not assume they always run in the order written.

Distinguish three concepts:

| Concept | Meaning |
| --- | --- |
| **Selected task** | Belongs to the set of tasks Gradle plans to process for the current request. |
| **Executed task** | Gradle actually processes the task; its action may or may not run, depending on state. |
| **Task action** | The logic doing the work, such as `doLast { ... }`, compiling Java, or running tests. |

A task can be evaluated in a real build yet end up with status `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED`. Do not confuse those statuses with completely excluding a task from the schedule using `-x`.

## 2. Using `--dry-run`: Preview Without Running Actions

Syntax:

```bash
./gradlew <task> --dry-run
./gradlew <task> -m
```

Two commands equivalent in dry-run mode:

```bash
./gradlew build --dry-run
./gradlew build -m
```

Gradle still performs the steps needed to determine the build and tasks: processing settings, performing appropriate configuration, applying plugins, and planning tasks. Then **task actions are disabled**. You will see the list of tasks Gradle intends to process; in dry-run output, tasks are typically labeled `SKIPPED`.

An excerpt of the output might look like this (actual paths and order depend on the project):

```text
> Task :compileJava SKIPPED
> Task :processResources SKIPPED
> Task :classes SKIPPED
> Task :jar SKIPPED
> Task :assemble SKIPPED
> Task :compileTestJava SKIPPED
> Task :test SKIPPED
> Task :check SKIPPED
> Task :build SKIPPED
```

This is an **illustration** for a Java build with sources and tests; it is not a guarantee that every project will have these exact tasks or order. If `build.gradle(.kts)` does not apply the Java plugin, for example, the Java tasks may not exist.

`SKIPPED` in a dry-run means **the action did not run because of dry-run**. Do not read it as "tests ran and were skipped because there are no tests", or "all build outputs are up to date". A dry-run does not produce newly compiled classes, test results, or JARs through those task actions.

### When Should You Use dry-run?

- Before a long command like `./gradlew clean build` to see which tasks will be affected.
- After adding a `dependsOn` relationship to verify whether the related task is selected.
- When investigating why `./gradlew :app:build` pulls in tasks from another project.
- When checking whether an `-x` exclusion actually removes a task from the plan.
- Before running potentially slow tasks such as building, testing, or packaging.

A dry-run **does not prove** that the real build will succeed. A project can still fail on Java compilation, tests, artifact uploads, or missing files when actions actually run.

### Why dry-run Does Not Mean "Zero Side Effects"

Even though task actions are disabled, **settings/build scripts and plugins can still execute logic during the configuration phase**. For example, a `println` placed directly at the top level of a script may still print; plugins may need to access configuration or resolve external information. Configuration scripts that improperly write files, spawn processes, or make network calls can still have side effects outside task actions.

Therefore:

1. Use dry-run to **inspect the task plan**.
2. Do not use it as a security isolation mechanism, sandbox, or guarantee that everything is read-only.
3. To be sure nothing publishes, deletes, or alters the environment, you must also understand configuration-phase logic in your build and plugins.

Another key distinction: `--dry-run` **differs** from `--offline`. `--offline` restricts network usage during dependency resolution; dry-run skips task actions. The two options solve different problems.

## 3. Using `-x`: Excluding a Task from a Real Run

Syntax:

```bash
./gradlew <target-task> -x <task-to-exclude>
./gradlew <target-task> --exclude-task <task-to-exclude>
```

Familiar example in Java:

```bash
./gradlew build -x test
./gradlew build --exclude-task test
```

In a project applying the Java plugin, the `build` lifecycle task normally includes `assemble` and `check`, and `check` normally depends on `test`. Typically, `./gradlew build -x test` **drops the `test` task** from the execution schedule while continuing the other steps required for `build`, such as compiling main sources and packaging.

Unlike dry-run, when using `-x` alone, **other actions still run**. Gradle can still compile files, delete outputs if `clean` is present, build JARs, run other test tasks, or perform side actions configured by the build.

### Effect on Dependencies of an Excluded Task

Suppose:

```text
prepare → compileDocs ─┐
       ↘ verify ───────┴→ bundle
```

When running `bundle -x verify`:

- `verify` is excluded from the plan.
- `bundle` is still requested, along with `compileDocs`.
- `prepare` **still needs to run**, because `compileDocs` also depends on `prepare`.

Conversely, if a helper task such as `prepareVerifyFixtures` is used solely by `verify`, that helper task may no longer be needed and drop out of the schedule as well. General rule: dependencies serving **only** the excluded branch may not be selected; dependencies **shared** with another branch remain selected.

Gradle does not guarantee the result remains semantically valid when you exclude an important task. If `bundle` genuinely relies on output that `verify` or its subtasks produce, `-x` can cause `bundle` to fail or produce an incomplete artifact. That is why `-x` should be used deliberately for diagnostics or explicit exceptions.

## 4. Runnable Example: Observing Task Branches Directly

Create an independent directory with an appropriate Gradle Wrapper (such as Gradle 8.5+), containing these two files.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "task-options-demo"
```

**`build.gradle.kts`:**

```kotlin
tasks.register("prepare") {
    doLast {
        println("ACTION prepare")
    }
}

tasks.register("compileDocs") {
    dependsOn("prepare")
    doLast {
        println("ACTION compileDocs")
    }
}

tasks.register("verify") {
    dependsOn("prepare")
    doLast {
        println("ACTION verify")
    }
}

tasks.register("bundle") {
    dependsOn("compileDocs", "verify")
    doLast {
        println("ACTION bundle")
    }
}
```

This is a **pure-task example**: `compileDocs` merely prints text for illustration rather than actually compiling docs. This lets you focus on the task graph without downloading extra plugins or libraries. The tasks use `doLast`, so `ACTION ...` lines appear **only when the action executes**.

If there is no Wrapper yet, on a machine with a compatible Gradle installed, you can generate it once at the project root with `gradle wrapper --gradle-version 8.5`. Then run the `gradlew` script from root.

### 4.1. Preview the Full Plan

```bash
./gradlew bundle --dry-run
```

Example task lines you will see:

```text
> Task :prepare SKIPPED
> Task :compileDocs SKIPPED
> Task :verify SKIPPED
> Task :bundle SKIPPED
```

Note: `compileDocs` and `verify` may appear in either order since both depend only on `prepare`. No `ACTION ...` lines appear from `doLast`, because Gradle did not execute actions.

When run for real:

```bash
./gradlew -q bundle
```

One valid output:

```text
ACTION prepare
ACTION compileDocs
ACTION verify
ACTION bundle
```

The order of the middle two lines can vary, while `prepare` precedes the two tasks that need it and `bundle` comes last. `-q` merely reduces Gradle logs so action output is easier to read; it **does not** alter the task graph.

### 4.2. Exclude `verify` and Run for Real

```bash
./gradlew -q bundle -x verify
```

With this example, stdout from actions is:

```text
ACTION prepare
ACTION compileDocs
ACTION bundle
```

`ACTION verify` is gone. Notably, `ACTION prepare` still appears because `compileDocs` still needs `prepare`.

### 4.3. Combine `--dry-run` and `-x`

```bash
./gradlew bundle -x verify --dry-run
```

Remaining tasks in the plan:

```text
> Task :prepare SKIPPED
> Task :compileDocs SKIPPED
> Task :bundle SKIPPED
```

The `:verify` line **is absent**, because `-x` removed it from the planned execution set. The remaining tasks show `SKIPPED` because they are in dry-run mode. No `ACTION ...` is printed.

Key difference: **tasks excluded by `-x` normally do not appear in the execution task list**, whereas tasks selected in dry-run still appear marked `SKIPPED`.

### 4.4. Excluding a Shared Dependency Task

```bash
./gradlew bundle -x prepare --dry-run
```

Assuming Gradle allows excluding `prepare` in this illustrative setup, `compileDocs`, `verify`, and `bundle` can still remain in the schedule while `prepare` is absent. If the remaining tasks genuinely relied on files generated by `prepare`, a real run risks missing files or using stale data. Thus **seeing a task schedule without errors** is not enough to confirm **the schedule is still functionally valid**.

## 5. Applying to Java 17: `build`, `test`, `assemble`

A typical Java project has this structure:

```text
java-dry-run-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/main/java/demo/Message.java
└── src/test/java/demo/MessageTest.java
```

Assume the project has a Gradle Wrapper at root and JDK 17 available. If no Wrapper exists yet, generate it once with an installed Gradle via `gradle wrapper --gradle-version 8.5`; commit all Wrapper files to source control for team/CI use.

**`settings.gradle.kts`:**

```kotlin
rootProject.name = "java-dry-run-demo"
```

**`build.gradle.kts`:**

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

tasks.test {
    useJUnitPlatform()
}
```

JUnit 5 is used to test the effect of `-x test`. The machine needs access to fetch libraries from the repository or have the matching artifacts cached. Kotlin DSL here configures a **Java project**, without changing the syntax of Java sources.

**`src/main/java/demo/Message.java`:**

```java
package demo;

public final class Message {
    private Message() {
    }

    public static String greeting(String name) {
        return "Hello, " + name + "!";
    }

    public static void main(String[] args) {
        System.out.println(greeting("Gradle"));
    }
}
```

**`src/test/java/demo/MessageTest.java`:**

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MessageTest {
    @Test
    void greetingContainsName() {
        assertEquals("Hello, Gradle!", Message.greeting("Gradle"));
    }
}
```

The Java code is Java 17 compatible. You can also test the compiler separately outside Gradle if JDK 17 is installed:

```bash
mkdir -p manual-classes
javac -d manual-classes src/main/java/demo/Message.java
java -cp manual-classes demo.Message
```

Exact output of the program:

```text
Hello, Gradle!
```

`mkdir -p` is Unix shell syntax; on Windows CMD/PowerShell, use `mkdir manual-classes` if the directory does not exist yet. File names and packages must match the example paths.

### 5.1. Preview the `build` Plan

```bash
./gradlew build --dry-run
```

You will see related tasks such as `compileJava`, `classes`, `jar`, `assemble`, `compileTestJava`, `test`, `check`, and `build` if scheduled by the Java plugin. **They did not actually compile or run tests** just by appearing in the output. Even if the terminal prints `BUILD SUCCESSFUL` for a dry-run, that only reflects that the simulated request was processed successfully; it does not prove Java sources or tests actually passed.

If immediately after dry-run you try:

```bash
java -cp build/classes/java/main demo.Message
```

the command can fail if nothing was compiled beforehand, because dry-run creates no new `.class` files. If it happens to run using files from a previous build, that is **stale output**, not evidence that dry-run compiled anything.

### 5.2. Run Real Tests

```bash
./gradlew test
```

Gradle runs the needed tasks, such as compiling main sources, compiling tests, and executing JUnit. With the exact example above, the `greetingContainsName` test passes if the environment and dependencies are satisfied. The number of tasks that actually execute can vary due to caching and up-to-date checks.

To run the common full lifecycle:

```bash
./gradlew build
```

In this Java plugin project, `build` includes assembling artifacts and verification, which normally includes tests. Gradle's console output is not fixed verbatim; you can view the test report at the standard path `build/reports/tests/test/index.html` after real tests finish.

### 5.3. Build While Excluding `test`

```bash
./gradlew build -x test
```

Gradle can still run `compileJava`, `classes`, `jar`, `assemble`, and any other required tasks. The `test` task and dependencies serving only `test` may drop from the schedule. **JUnit tests are not verified** in this run.

To actively compare both plans:

```bash
./gradlew build --dry-run
./gradlew build -x test --dry-run
```

Compare the lines for `:test` and `:compileTestJava`; only tasks strictly feeding the excluded branch can disappear, while tasks serving other branches are retained.

If you only want to produce standard Java artifacts without the verification lifecycle, invoke the goal-appropriate task directly from the start:

```bash
./gradlew assemble
```

In an example applying only the Java plugin, `assemble` creates configured artifacts (such as the JAR) and does not pull in `test` by default. This expresses intent more cleanly than `build -x test`. If other plugins attach tasks, check the actual plan with `--dry-run`.

Once a real build has generated `.class` files, run:

```bash
java -cp build/classes/java/main demo.Message
```

Line printed by Java:

```text
Hello, Gradle!
```

Being able to run the program **does not replace** running tests; it checks only one specific execution path.

## 6. Comparing Results When Using Either or Both Options

| Command | Selected Tasks | Do Actions Actually Run? | Primary Purpose |
| --- | --- | --- | --- |
| `./gradlew build` | `build` and required dependencies | Yes, unless optimized/skipped by state | Real build/verification |
| `./gradlew build --dry-run` | Plan for `build` | **No** task actions run | Preview plan |
| `./gradlew build -x test` | Plan for `build` **minus excluded task** and unneeded dependencies | **Yes** for remaining tasks, depending on state | Real build with an exception |
| `./gradlew build -x test --dry-run` | Plan with exclusion applied | **No** task actions run | Verify exclusion before running |
| `./gradlew test --dry-run` | Plan specifically for `test` | **No** JUnit runs | Inspect tasks needed to run tests |
| `./gradlew assemble --dry-run` | Artifact-building plan | **No** task actions run | Inspect packaging path |

`--dry-run` is a whole-build mode, whereas `-x` affects the set of selected tasks. When combined, **Gradle excludes tasks according to `-x` and then displays the remaining task plan in dry-run mode**.

Other options commonly confused with these:

- **`--rerun-tasks`**: forces tasks to re-run instead of reusing up-to-date results; not a "preview".
- **`--continue`**: after a task fails, continues independent runnable tasks; does not exclude a task by name.
- **`--offline`**: changes how Gradle uses repositories/caches; does not block task actions.
- **`--test-dry-run`**: an option specific to the `Test` task in supporting Gradle versions that simulates **running individual tests** and can produce reports; distinct from build-wide `--dry-run`, which skips the `test` action altogether.
- **`tasks` / `tasks --all`**: lists available tasks; does not replace `--dry-run` when you need to know which tasks a specific command selects.
- **`dependencies` / `dependencyInsight`**: inspects **library dependencies** (JARs/modules), not the list of tasks that will run.

## 7. Multi-Project: Specifying Exact Tasks and Paths

In multi-project Gradle builds, a task has a **full path**: `:app:test`, `:core:test`, `:service:compileJava`, etc. `./gradlew test` from root can select `test` tasks across multiple subprojects, whereas `./gradlew :app:test` requests only project `:app`'s task (and its required dependencies).

Inspection commands:

```bash
./gradlew projects
./gradlew :app:tasks --all
./gradlew :app:build --dry-run
```

When excluding a specific project's task, use the **full path** instead of guessing a short name:

```bash
./gradlew :app:build -x :app:test --dry-run
./gradlew :app:build -x :app:test
```

The first command verifies the plan; the second actually executes the remaining tasks. Use this example only when project `:app` and task `:app:test` actually exist. In multi-module builds, confirm which tasks remain selected after exclusion, especially when cross-project dependencies or custom test tasks like `integrationTest` exist.

You can also exclude multiple tasks (when genuinely needed) by repeating `-x`:

```bash
./gradlew build -x test -x integrationTest --dry-run
```

This command only makes sense if an `integrationTest` task exists/is selected in that specific build. Do not assume `-x test` automatically excludes all types of tests: the Java plugin provides the common `test` task, whereas integration, functional, smoke tests, and other plugin checks may have distinct names.

## 8. Why Excluding Tasks Can Produce Wrong Results Despite a Successful Build

A dangerous CI example:

```bash
./gradlew clean build -x test
```

This command can finish with `BUILD SUCCESSFUL` if the remaining tasks succeed, yet **no results exist for the excluded test task in that run**. If merge/release policy requires unit tests, this is not sufficient evidence. A successful build only states that **the tasks actually selected** completed per Gradle's criteria.

Beyond tests, be careful when excluding:

- Source-generating or resource-generating tasks that downstream tasks consume.
- Tasks producing metadata, checksums, or packaging docs expected by release steps.
- Quality, compatibility, or security checks that serve as artifact acceptance gates.
- Tasks with complex dependency relationships in multi-project builds or custom plugins.

A common trap is "it succeeded because files remained from a previous build". When you exclude an output-producing task, downstream tasks may read stale files left in `build/` from an earlier run. Do not treat that as proof that the exclusion is safe: in a clean environment, those files may not exist.

**Better alternatives when intent is clear:** if you only need packaging, use `assemble`; if you only need tests, use `test`; if you only need compilation, use `classes` or `compileJava` as appropriate. If the team regularly needs a specific subset of work, define a **dedicated lifecycle task** in the build script rather than maintaining an ever-growing `-x` command.

## 9. Reading Output and Catching Misunderstandings

| Observation | Accurate Interpretation | What to Check Next? |
| --- | --- | --- |
| Dry-run prints `:test SKIPPED` | The `test` task is in the plan, but its action did not run due to dry-run. | Run tests for real if you need quality verification. |
| With `-x test`, `:test` does not appear | The task was excluded; this test task did not run. | Check whether `integrationTest` or other checks still remain. |
| `:compileJava UP-TO-DATE` in a real run | Gradle determined inputs/outputs did not change per task tracking. | Do not confuse with dry-run; consider `--rerun-tasks` if you need to re-run. |
| `:jar FROM-CACHE` | The artifact was restored from the build cache per policy. | It does not mean the `jar` action just executed. |
| `:processResources NO-SOURCE` | There are no matching source/resource files to process. | Verify source sets/directories if files seem unexpectedly missing. |
| `BUILD SUCCESSFUL` after `build -x test` | The **non-excluded** tasks completed. | Never record the excluded test task as having passed. |
| `--dry-run` fails during configuration | Settings, build scripts, and plugins still evaluate enough to plan tasks. | Read configuration logs rather than concluding the dry-run flag is broken. |
| `-x` excluded the wrong task | Abbreviated/inexact path or plan was not checked first. | Use the full task path and combine with `--dry-run`. |

Do not rely solely on the single word `SKIPPED`: in a real run, a task can be skipped because `onlyIf` evaluated to false or the task was disabled; whereas with `-x`, the task normally **does not appear** in the post-exclusion task list.

## 10. Practical Usage Workflow

Suppose you want to build a Java artifact first while temporarily isolating tests to investigate an independent failure. You can proceed in order:

1. Confirm targets and available tasks: `./gradlew tasks --all`, or `./gradlew :app:tasks --all` in a multi-project build.
2. Run `./gradlew build --dry-run` to understand the original plan.
3. Run `./gradlew build -x test --dry-run` to inspect the plan after exclusion.
4. Compare the removed tasks against the work you actually need. If you only want artifacts, consider `./gradlew assemble`.
5. Only after accepting the omission of `test` for **this run**, execute `./gradlew build -x test`.
6. Before confirming changes, merging, or releasing, re-run `./gradlew test` or the full `./gradlew build` according to project quality rules.

For tasks that can modify external data, always verify **which tasks will actually run** before invoking. Use `--dry-run` to inspect task actions, while still reviewing configuration logic if it has side effects of its own.

## 11. Self-Check Questions

**Question 1.** `./gradlew build --dry-run` displays `:test SKIPPED`. Can you state that JUnit ran?

**Answer:** No. Dry-run mode disables task actions; the listing shows only the plan.

**Question 2.** Is `./gradlew build -x test` completely identical to `./gradlew build --dry-run`?

**Answer:** No. `-x test` removes one task and its no-longer-needed dependencies; remaining tasks can still run for real. `--dry-run` prevents action execution for **all selected tasks**.

**Question 3.** If `prepare` is a dependency of both `compileDocs` and `verify`, does excluding `verify` necessarily remove `prepare`?

**Answer:** No. In the example, `compileDocs` still needs `prepare`, so `prepare` remains selected.

**Question 4.** How can you preview the build plan after excluding `:app:test` without compiling anything yet?

**Answer:** When the project and task exist, run `./gradlew :app:build -x :app:test --dry-run`.

**Question 5.** Does a succeeding `build -x test` mean the project passed all tests?

**Answer:** No. At minimum the `test` task was excluded; whether any other test tasks ran depends on the task graph.

**Question 6.** To find out how JUnit, Jackson, and transitive dependencies were resolved, is `--dry-run` the right primary tool?

**Answer:** No. `--dry-run` is a **task** plan. Use `dependencies` and `dependencyInsight` to inspect the **library dependency** graph.

## 12. Reference Documentation

- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): options `-m`, `--dry-run`, `-x`, `--exclude-task`, task paths, and build commands.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): why tasks can be excluded and cautions regarding dependent tasks.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): behavior of `build -x test`, options for skipping tests, and the Test task.
- [Gradle — Understanding Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`, and task properties.

Consult the documentation matching your project's Gradle Wrapper version if option details vary across releases.

**Key takeaway:** `--dry-run` lets you **observe** the task graph without running actions; `-x` **modifies** the task graph for one run. Combine `--dry-run` with `-x` to verify which tasks remain, and run for real only when you understand how tests, artifacts, and dependent work are affected.