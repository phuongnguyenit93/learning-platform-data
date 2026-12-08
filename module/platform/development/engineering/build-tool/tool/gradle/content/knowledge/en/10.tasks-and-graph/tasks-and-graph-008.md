# Gradle Task Outcomes: `SUCCESS`, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, and `SKIPPED`

## 1. Appearing in the Graph Does Not Mean Actions Always Execute

When running `./gradlew build`, Gradle determines which tasks need processing, orders them by dependencies, and then decides **whether each task's actions actually need to run**. This decision step prevents Gradle from recompiling what is already current, running work with no sources, or redoing work whose output can be reused from the build cache.

Common outcome names are:

- **`SUCCESS`:** the task completed its work successfully during that run.
- **`UP-TO-DATE`:** tracked inputs and outputs indicate the task does not need to re-execute its actions.
- **`FROM-CACHE`:** Gradle restored eligible outputs from the build cache instead of executing the output-producing actions itself.
- **`NO-SOURCE`:** the task is designed to process sources, yet currently has no matching sources.
- **`SKIPPED`:** the task did not run its actions because it was disabled, failed a condition, or was skipped by another mechanism.

These values can be observed in **task outcomes** (`TaskOutcome`) in Gradle TestKit or as labels in command-line logs. Two levels must be distinguished:

1. **Per-task outcome:** shows the individual processing result of `:compileJava`, `:test`, `:jar`, etc.
2. **Overall build result:** reports `BUILD SUCCESSFUL` or `BUILD FAILED` and the process exit code.

A build can be **`BUILD SUCCESSFUL` even while many tasks are `UP-TO-DATE`, `NO-SOURCE`, or `SKIPPED`**. Conversely, one `SUCCESS` task does not prove all other tasks succeeded.

## 2. Comparison Table of the Five Outcomes

| Task Outcome | Did Task Actions Run This Time? | Typical Cause / Condition | Evidence to Inspect |
| --- | --- | --- | --- |
| `SUCCESS` | May have run; task was processed successfully and does not fall under the skip/cache outcomes here | Task executed required actions without failing; a lifecycle task with no actions can still finish successfully | Task line with no skip label, action logs if any, outputs/results |
| `UP-TO-DATE` | Actions did not need to re-run | Declared inputs/outputs and current state match what Gradle previously tracked | Unchanged inputs, valid outputs, `UP-TO-DATE` log |
| `FROM-CACHE` | Output-producing actions did not run; Gradle restored outputs | Task is cacheable, cache is enabled, and a matching entry exists | `FROM-CACHE`; outputs appear after restoration |
| `NO-SOURCE` | No matching source-processing actions ran | Input set marked as "source" is empty, e.g., a Java compile task with no Java files | `NO-SOURCE`; check source sets and source paths |
| `SKIPPED` | Typically skipped actions did not run | `enabled = false`, `onlyIf { false }`, or `--dry-run`; other skip mechanisms | `SKIPPED`; use `--info` and check actual conditions |

Do not read this table as a rule that a task must print a message or produce a file to achieve `SUCCESS`. **`SUCCESS` is a processing outcome**, while concrete behavior depends on the task definition. For instance, the `build` lifecycle task can simply connect dependent tasks without writing any files itself.

Other outcomes such as `FAILED` also exist, though this lesson focuses on the five outcomes above. When a task fails, Gradle can report `FAILED` and terminate the build with an error; do not categorize that failure under `SKIPPED`.

## 3. The Name `SUCCESS` vs. the Line `BUILD SUCCESSFUL` Are Easily Confused

In standard Gradle command-line output, a task that runs successfully typically displays as:

```text
> Task :writeNote
[ACTION] writeNote
```

**Gradle does not necessarily print the word `SUCCESS` next to that task.** In Gradle TestKit, its outcome can be represented by `TaskOutcome.SUCCESS`. Meanwhile, at the end of the command:

```text
BUILD SUCCESSFUL in ...
```

is the result **of the entire build**, not a label attached to one specific task. Timing and task counts in the summary depend on the environment, so `...` simply indicates variable log details rather than text to match character-for-character.

For example, a build might have a simplified log such as:

```text
> Task :compileJava UP-TO-DATE
> Task :processResources NO-SOURCE
> Task :classes
> Task :jar UP-TO-DATE
> Task :compileTestJava NO-SOURCE
> Task :test NO-SOURCE
> Task :check
> Task :build

BUILD SUCCESSFUL in ...
```

This illustrates a **possible outcome** in a Java project with no resources or tests that was already compiled earlier; exact order or labels may vary by project/plugins. "Build successful" only states that Gradle completed the targets under the current configuration. If you **expect tests to exist yet `test` reports `NO-SOURCE`**, inspect the project structure rather than treating it as proof tests passed.

## 4. Task Graph and Task Outcome Are Two Separate Decisions

First, Gradle must decide **which tasks need processing**. `dependsOn` pulls dependent tasks into the plan; `mustRunAfter` typically only sets order when both tasks are already in the plan.

Then Gradle processes each task and checks whether it should execute its actions or can skip/restore outputs. Mental model:

```text
User requests :build
           |
           v
Task selection + dependency analysis
           |
           v
Task graph for the current run
           |
           +--> :compileJava  ----> sources exist? inputs/outputs changed?
           |                              |
           |                              +--> SUCCESS / UP-TO-DATE /
           |                                   FROM-CACHE / NO-SOURCE ...
           |
           +--> :test         ----> tests exist? execution conditions?
                                          |
                                          +--> SUCCESS / NO-SOURCE /
                                               SKIPPED / ...
```

An `UP-TO-DATE` task **is still selected and processed in the task graph**; only its actions do not need to run again. A `SKIPPED` task can still be a directly requested task. Hence, seeing a task name in `--dry-run` does not tell you whether its actions actually executed.

Also note: Gradle can determine task outcomes by evaluating inputs/outputs, skip conditions, cache metadata, and task policies. The internal evaluation order of these checks varies by task type and Gradle version; do not memorize a rigid sequence like "always check cache before `onlyIf`" for every task.

## 5. `UP-TO-DATE`: Valid Outputs Already Exist for Current Inputs

Gradle can skip execution when it knows the existing result still matches what the task used. For this to work reliably, the task should sufficiently describe:

- **Inputs:** values or files affecting the result, such as source code, compiler options, message text, or configuration files.
- **Outputs:** files or directories created by the task.
- **How Gradle tracks them:** input/output characteristics and task implementation; Gradle also factors in task behavior/implementation metadata when determining outcomes.

Example file-generating task:

```groovy
@org.gradle.api.tasks.CacheableTask
abstract class WriteNote extends org.gradle.api.DefaultTask {
    @org.gradle.api.tasks.Input
    abstract org.gradle.api.provider.Property<String> getLineText()

    @org.gradle.api.tasks.OutputFile
    abstract org.gradle.api.file.RegularFileProperty getDestinationFile()

    @org.gradle.api.tasks.TaskAction
    void generate() {
        File target = destinationFile.get().asFile
        target.parentFile.mkdirs()
        target.setText(lineText.get() + '\n', 'UTF-8')
        println '[ACTION] writeNote'
    }
}
```

This is a **task type definition in Groovy DSL**, not yet a complete project. Once registered with `lineText` and `destinationFile`, Gradle has the basic information needed to detect input/output changes. Section 9 provides the full runnable project.

Suppose on the first run the task creates `build/generated/note.txt`. Next time, if `lineText` is unchanged, the output still exists/is valid, and nothing else forces a rerun, Gradle typically displays:

```text
> Task :writeNote UP-TO-DATE
```

This time **there is no `[ACTION] writeNote` line** because the file-writing action was skipped. `UP-TO-DATE` **does not mean Gradle failed to start or the task was absent from the graph**. Gradle still resolved the requested task and evaluated output validity.

If you change `lineText`, edit/delete the output, or modify a tracked input source, the task can execute again.

### 5.1. Why Do Tasks Without Outputs Usually Always Run?

A task that only prints to the console:

```groovy
tasks.register('alwaysAction') {
    doLast {
        println '[ACTION] alwaysAction'
    }
}
```

declares no output file. Therefore Gradle generally has no on-disk product to use for normal up-to-date checks, and the action runs whenever the task is requested unless another skip mechanism applies. **Do not invent dummy outputs just to force a logging task to become `UP-TO-DATE`.**

### 5.2. `UP-TO-DATE` Is Not Business Verification

Gradle checks based on what **the task declared and what the tool can track**. If a task reads an extra external file without declaring it as an input, Gradle can miss changes and report `UP-TO-DATE` even though actual data changed.

Therefore, when encountering stale results, check input/output declarations and hidden state before reaching for `clean` just to treat the symptom.

## 6. `FROM-CACHE`: Matching Result Found in the Build Cache

Unlike `UP-TO-DATE` (which relies on existing local outputs and tracked state), `FROM-CACHE` means Gradle **restored outputs from the cache store** for an eligible task based on a matching fingerprint of inputs and implementation.

Example sequence:

```text
Run 1:
input A -> action generates output X -> stores result X in build cache (if eligible)

clean:
deletes output X from build directory

Run 2:
same input A + cache hit -> fetches X from cache -> skips action
                                      |
                                      v
                                  FROM-CACHE
```

For this to happen, these conditions are typically required:

1. **Build cache is enabled**, e.g., via `--build-cache` or corresponding configuration.
2. **The task permits output caching**. Custom tasks typically require `@CacheableTask` with valid inputs/outputs; built-in/plugin tasks may have their own caching rules.
3. **A matching cache entry exists** for the inputs, task implementation, and other elements Gradle uses to compute the cache key.
4. **The cache is accessible and policy allows using it**, so outputs can be restored safely.

Example log line:

```text
> Task :writeNote FROM-CACHE
```

`[ACTION] writeNote` does not appear on a cache hit because the file-generating action did not run. However, **`FROM-CACHE` is not guaranteed simply because `--build-cache` was passed**. A cache miss, changed input, ineligible task, or store/restore policy will make Gradle handle the task differently.

### 6.1. Task Output Cache vs. Dependency Cache vs. Configuration Cache

| Mechanism | What Work Does It Store / Avoid? | Indicator |
| --- | --- | --- |
| **Up-to-date check** | Avoids re-running task when current local outputs remain valid | `UP-TO-DATE` |
| **Build cache** | Reuses stored task outputs | `FROM-CACHE` on cache hit |
| **Dependency cache** | Stores downloaded dependency artifacts/metadata | Does not mean task `FROM-CACHE` |
| **Configuration cache** | Reuses compatible configuration/graph state across builds | Has its own logs; does not automatically make tasks `FROM-CACHE` |

`--offline` mainly affects resolving dependencies from external sources—**not "enabling `FROM-CACHE`"**. `clean` deletes build outputs managed by the `clean` task—it does not wipe the entire build cache. `--no-build-cache` disables using the build cache for that run, though up-to-date checks can still work.

## 7. `NO-SOURCE`: Task Selected Yet Has No Sources to Process

Many Gradle tasks like `JavaCompile` operate on a set of source files. When that set is empty or has no files matching the task's rules, Gradle can report `NO-SOURCE`:

```text
> Task :compileTestJava NO-SOURCE
```

For example, a project applies the Java plugin yet **has no `.java` files under `src/test/java`**. Running `./gradlew compileTestJava` can yield `NO-SOURCE`. The task exists and is in the plan, yet there is no test Java code to compile.

Common sources of confusion:

- Putting Java tests in the wrong directory, such as `tests/java` instead of `src/test/java`, and assuming Gradle tested them.
- Files having extensions not handled by the task.
- Custom `sourceSets` pointing the task at a different source root.
- Forgetting to apply the plugin that creates the relevant task.
- A source set genuinely has no source files yet, which can be a completely valid state.

In particular, **`NO-SOURCE` is not an automatic failure**. Yet it also **does not prove tests ran and passed**. If the project requirement is "must have 20 unit tests", `test NO-SOURCE` is a signal to recheck test data and configuration.

### 7.1. `NO-SOURCE` and `UP-TO-DATE` Differ

- `NO-SOURCE`: no matching sources for the task to process; many tasks configured with empty source inputs skip their work.
- `UP-TO-DATE`: sources and outputs may exist, and Gradle determines work does not need re-running because state already matches.

Both outcomes may skip running actions, yet **for different reasons**. Do not conclude "the `NO-SOURCE` task compiled from cache"; it skipped compiling because there were no sources.

## 8. `SKIPPED`: Skipped by Condition, Disabled State, or Simulation

`SKIPPED` is a broader status than a single cause. It typically appears when a task is not allowed/required to run its actions due to a declared condition.

Example task with an `onlyIf` condition:

```groovy
tasks.register('conditionalSkip') {
    onlyIf { false }

    doLast {
        println '[ACTION] conditionalSkip'
    }
}
```

When requested, Gradle skips the action because the condition returns `false`. Another example:

```groovy
tasks.register('disabledExample') {
    enabled = false

    doLast {
        println '[ACTION] disabledExample'
    }
}
```

The task is disabled, so its action also does not run. Both tasks can be listed in the graph, yet typically bear the `SKIPPED` label in logs.

### 8.1. `onlyIf` vs. `dependsOn`

- `dependsOn` determines which prerequisite tasks must be processed first.
- `onlyIf` determines whether **the current task's actions** are allowed to run.
- If a task depends on another task that becomes `SKIPPED`, how the dependent task is processed still depends on data and configuration. **Never blindly assume the output of a skipped task still exists or is valid.**

To diagnose a `SKIPPED` reason, use `--info` to inspect skip-condition details; check `enabled` and `onlyIf` in scripts/plugins configuring the task.

### 8.2. `SKIPPED` Under `--dry-run` Must Be Understood Separately

Run:

```bash
./gradlew build --dry-run
```

Gradle selects tasks according to the plan yet **does not execute their actions**. Dry-run logs typically mark tasks as `SKIPPED`. This is an **intentional simulation skip**, not an indication that `onlyIf` was false, sources were missing, or outputs were already current.

Example:

```text
> Task :compileJava SKIPPED
> Task :jar SKIPPED
> Task :build SKIPPED
```

These lines merely illustrate dry-run mode. Do not use them as proof that the JAR was created or Java code compiled. Run for real and inspect outputs and statuses accordingly.

### 8.3. Both `SKIPPED` and `NO-SOURCE` Print No Actions, Yet for Different Reasons

`SKIPPED` can result from active rules such as `enabled=false` or `onlyIf=false`. `NO-SOURCE` is the outcome for an empty source input on a task designed to skip work when no sources exist. Inspect the **task type**, **inputs**, and **conditions** rather than inferring one outcome from the other.

## 9. Runnable Gradle Project to Observe All Five Outcomes

We will create a simple Java 17 project with **Gradle Groovy DSL** and a cacheable file-generating task. The example uses the built-in `java` plugin and requires no external libraries. It lets you observe:

- Task `writeNote` with declared inputs/outputs and `@CacheableTask`.
- Task `alwaysAction` with a console-printing action and no outputs.
- Task `conditionalSkip` with `onlyIf { false }`.
- Task `disabledExample` with `enabled = false`.
- Task `compileTestJava` with no test sources, typically `NO-SOURCE`.
- Task `compileJava` with one runnable Java 17 file.

### 9.1. Input Directory Tree

```text
task-outcome-lab/
├── settings.gradle
├── build.gradle
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
```

**File `settings.gradle`:**

```groovy
rootProject.name = 'task-outcome-lab'
```

**File `build.gradle` (complete):**

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

@CacheableTask
abstract class WriteNote extends DefaultTask {
    @Input
    abstract Property<String> getLineText()

    @OutputFile
    abstract RegularFileProperty getDestinationFile()

    @TaskAction
    void generate() {
        File target = destinationFile.get().asFile
        target.parentFile.mkdirs()
        target.setText(lineText.get() + '\n', 'UTF-8')
        println '[ACTION] writeNote'
    }
}

tasks.register('writeNote', WriteNote) {
    group = 'learning'
    description = 'Create file with declared inputs/outputs'
    lineText.set(
        providers.gradleProperty('note')
            .orElse('Gradle task outcomes')
    )
    destinationFile.set(
        layout.buildDirectory.file('generated/note.txt')
    )
}

tasks.register('alwaysAction') {
    group = 'learning'
    doLast {
        println '[ACTION] alwaysAction'
    }
}

tasks.register('conditionalSkip') {
    group = 'learning'
    onlyIf { false }
    doLast {
        println '[ACTION] conditionalSkip'
    }
}

tasks.register('disabledExample') {
    group = 'learning'
    enabled = false
    doLast {
        println '[ACTION] disabledExample'
    }
}
```

**File `src/main/java/demo/Main.java`:**

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Java 17 OK");
    }
}
```

Environment requirements: a **Gradle version supporting JDK 17**, and a compatible JDK 17 installed or Java toolchain provisioning configured. For projects with a Gradle Wrapper, use the project's Wrapper. If this is a fresh directory without a Wrapper yet, first use an installed compatible Gradle to run:

```bash
gradle wrapper
```

After generating the Wrapper, run commands with `./gradlew` on Linux/macOS; on Windows PowerShell, change the prefix to `.\gradlew.bat`. The commands below use Linux/macOS style for readability; flags and task names stay the same on Windows.

### 9.2. `SUCCESS`: Task Runs Actions Successfully

Start with a task that declares no outputs:

```bash
./gradlew --console=plain --no-build-cache alwaysAction
```

The logs will contain lines from the task:

```text
> Task :alwaysAction
[ACTION] alwaysAction
```

With no other errors, Gradle concludes `BUILD SUCCESSFUL`. In TestKit's `TaskOutcome` classification, a task processed successfully like this normally has outcome `SUCCESS`. The word `SUCCESS` might not appear directly after the task name on the command line.

Running this command again will still typically print `[ACTION] alwaysAction`, since the task has no outputs for standard up-to-date checks.

### 9.3. `UP-TO-DATE`: Running a File-Generating Task Twice

First run, ensuring the build cache is off for a clear distinction:

```bash
./gradlew --console=plain --no-build-cache writeNote
```

In a fresh project with no outputs yet, the notable log lines are:

```text
> Task :writeNote
[ACTION] writeNote
```

The task creates `build/generated/note.txt` containing:

```text
Gradle task outcomes
```

The actual file has a trailing newline character because the action uses `'\n'`.

Run **a second time** with the same command and without editing inputs/outputs:

```bash
./gradlew --console=plain --no-build-cache writeNote
```

Expected status:

```text
> Task :writeNote UP-TO-DATE
```

`[ACTION] writeNote` is absent because the file does not need to be written again. Change the input:

```bash
./gradlew --console=plain --no-build-cache writeNote -Pnote=Changed
```

This time the action normally runs again, updating the file to `Changed` followed by a newline. This proves `@Input` included `lineText`'s value in task outcome evaluation.

### 9.4. `NO-SOURCE`: No Java Tests

The example only created `src/main/java/demo/Main.java`; **`src/test/java` was not created**. Run:

```bash
./gradlew --console=plain --no-build-cache compileTestJava
```

With the Java plugin and default source sets, the notable line is typically:

```text
> Task :compileTestJava NO-SOURCE
```

Gradle may still process upstream dependent tasks first, so do not treat this as the entire output. `compileTestJava` has no test Java files to compile. If you later create a valid `src/test/java/demo/MainTest.java`, the task has sources and its outcome can change; libraries/frameworks are needed if tests use APIs like JUnit.

To verify main code:

```bash
./gradlew --console=plain --no-build-cache compileJava
java -cp build/classes/java/main demo.Main
```

Exact line printed by the Java program:

```text
Java 17 OK
```

`compileJava` produces `Main.class` yet **does not automatically run `main`**; the output above comes from `java -cp ...`.

### 9.5. `SKIPPED`: False Condition and Disabled Task

Run:

```bash
./gradlew --console=plain --no-build-cache conditionalSkip disabledExample
```

The two tasks can display as:

```text
> Task :conditionalSkip SKIPPED
> Task :disabledExample SKIPPED
```

Neither `[ACTION] conditionalSkip` nor `[ACTION] disabledExample` appears. In the script, `conditionalSkip` has a `false` condition and `disabledExample` has `enabled = false`.

These are real skip reasons for this run. Under `--dry-run`, the `SKIPPED` label means simulation; always distinguish by flags and context.

### 9.6. `FROM-CACHE`: Testing Output Restoration via Build Cache

`WriteNote` has `@CacheableTask`, declared inputs/outputs, and an action producing deterministic content. Try the same `note` value twice, deleting outputs in between:

```bash
./gradlew --console=plain --build-cache clean writeNote -Pnote=CacheDemo
./gradlew --console=plain --build-cache clean writeNote -Pnote=CacheDemo
```

After the first run, if the task executed and caching is permitted, Gradle can store an output entry. `clean` in the second invocation deletes existing local outputs. When the cache holds a matching entry and cache policy permits, the second run can display:

```text
> Task :writeNote FROM-CACHE
```

On a cache hit, `build/generated/note.txt` is restored without running `generate`, so `[ACTION] writeNote` does not appear.

**There is no absolute guarantee** you will see `FROM-CACHE` on every machine: the cache might have been cleaned, disabled by other configuration, invalidated by cache-key changes, ineligible due to environment, or prevented from restoring outputs for another reason. If you do not see this outcome, check `--info` to find the cause instead of assuming the build is broken.

For comparison, `--no-build-cache` disables using the build cache for that invocation. When you delete outputs with `clean` and run `writeNote --no-build-cache`, the task normally regenerates the file unless another skip mechanism applies. When outputs are not deleted and inputs have not changed, the task can still be `UP-TO-DATE` even with the build cache disabled.

### 9.7. `--dry-run` Produces Simulated `SKIPPED` Outcomes

Run:

```bash
./gradlew --console=plain --dry-run writeNote alwaysAction conditionalSkip
```

Gradle lists the tasks planned for processing without executing their actions. Lines labeled `SKIPPED` in this case **are not proof** that `writeNote` had a false condition or created the file.

When you need to be sure file contents exist and are accurate, omit `--dry-run`, run the task for real, and open `build/generated/note.txt`.

## 10. Reading Logs: Identifying Outcomes and Reasons

Use these commands in the practice project:

```bash
./gradlew --console=plain tasks --all
./gradlew --console=plain --dry-run build
./gradlew --console=plain --info writeNote
./gradlew --console=plain --info conditionalSkip
./gradlew --console=plain --build-cache --info clean writeNote
```

Primary purposes:

- **`tasks --all`:** discover tasks registered by plugins or build scripts.
- **`--dry-run`:** preview the task plan without verifying outputs or real execution outcomes.
- **`--info`:** inspect additional diagnostics about inputs, task outcomes, caching, and skip reasons. Do not rely on an exact fixed log sentence across all Gradle versions.
- **`--build-cache`:** enable output cache reuse for eligible tasks; does not force every task to `FROM-CACHE`.
- **`--console=plain`:** prints steadier plain-text logs when collecting or comparing output.

On execution errors, run `./gradlew --stacktrace ...` when you need the stacktrace. When a build fails, distinguish `FAILED` on one task from `SKIPPED` on others: not all remaining tasks execute after an error occurs.

### 10.1. What Can Change Between Two Builds?

- The user requests different tasks or adds plugins, altering the **task graph**.
- Inputs are modified or outputs deleted, altering **up-to-date checks**.
- The build cache has or lacks matching entries, resulting in `FROM-CACHE` or action execution.
- `onlyIf`, `enabled`, or `--dry-run` flags change.
- Source sets change, leading to Java/resource sources being present or absent.
- Build configuration options, JDK environment, dependencies, and plugins affect execution.

Therefore do not match entire logs as fixed text. Check **which tasks were selected, whether actions ran, output files, and the reasons behind outcomes**.

## 11. Observing Outcomes via Gradle TestKit

Gradle TestKit provides `org.gradle.testkit.runner.TaskOutcome` with constants such as:

```text
SUCCESS
FAILED
UP_TO_DATE
SKIPPED
FROM_CACHE
NO_SOURCE
```

Note constant spelling in Java/Kotlin code: `UP_TO_DATE`, `FROM_CACHE`, and `NO_SOURCE` use **underscores**. Command-line logs typically print `UP-TO-DATE`, `FROM-CACHE`, and `NO-SOURCE` with **hyphens**.

When writing Gradle plugin tests with TestKit, you can inspect `BuildResult.task(":writeNote")` to get the task result and compare against `TaskOutcome.SUCCESS`, `TaskOutcome.UP_TO_DATE`, or `TaskOutcome.FROM_CACHE`. This tests **build logic behavior**; it differs from JUnit unit tests of Java classes under `src/test/java`.

Contextual assertion example (Groovy snippet illustrating **inside a test that already configured `GradleRunner` and obtained `BuildResult result`**, not a standalone program):

```groovy
import org.gradle.testkit.runner.TaskOutcome

assert result.task(':writeNote').outcome == TaskOutcome.UP_TO_DATE
```

This only holds when the test previously ran the task with unchanged inputs/outputs to produce `UP_TO_DATE`. Do not copy this assertion into a build script or assume the first run will produce `UP_TO_DATE`.

## 12. Outcomes Alone Do Not Guarantee Business Requirements Are Met

In day-to-day work, task outcomes help evaluate performance, yet output quality must also be checked:

| What You See | What Can Be Concluded | What Cannot Be Concluded Yet |
| --- | --- | --- |
| `BUILD SUCCESSFUL` | Gradle completed the targets configured for the command | All expected tests exist and ran |
| `:test NO-SOURCE` | The test task found no matching test sources as configured | The application passed testing |
| `:test SKIPPED` | Test actions were skipped on that run | All assertions passed |
| `:compileJava UP-TO-DATE` | Gradle did not need to re-run compilation per tracked state | There are no logic bugs in the program |
| `:jar FROM-CACHE` | Matching JAR output was restored from cache | The JAR was recompiled during the current run |
| `:writeNote SUCCESS` | The task completed successfully this time | Every other task in the build executed |

Essential point: if a project requirement is "all tests must run before release", the responsible engineer must check **whether the test task was selected, whether tests exist, test reports, and build policies**, rather than just looking at `BUILD SUCCESSFUL`.

For custom tasks, the author is responsible for declaring complete inputs/outputs and avoiding hidden state dependencies. Gradle derives outcomes from the provided model; if the model is flawed, an apparently valid outcome can still mask a design bug.

## 13. Common Errors and Misconceptions

| Misconception / Symptom | Accurate Explanation | Resolution |
| --- | --- | --- |
| "`UP-TO-DATE` means Gradle didn't touch the task" | The task was still selected and checked; only its action did not need to rerun | Inspect graph, inputs/outputs, and outcome |
| "`FROM-CACHE` means fetching dependencies from Maven cache" | `FROM-CACHE` refers to **task outputs** from the build cache | Distinguish build cache from dependency cache |
| "With `--build-cache`, every task will be `FROM-CACHE`" | Requires cache-eligible tasks and a cache hit | Check `--info`, inputs/outputs, cache configuration |
| "`NO-SOURCE` means compilation failed" | No matching sources to process | Check `src/main/java`, `src/test/java`, `sourceSets` |
| "`test NO-SOURCE` proves tests passed" | There were no tests for the task to execute under current config | Check test sources, test engine, test reports |
| "`SKIPPED` is always caused by `onlyIf=false`" | Could be `enabled=false`, `--dry-run`, or another mechanism | Check conditions/options and `--info` logs |
| "`BUILD SUCCESSFUL` means every task had `SUCCESS`" | Many tasks can be `UP-TO-DATE`, `NO-SOURCE`, `SKIPPED`, or `FROM-CACHE` | Inspect individual task outcomes |
| "Edited an external file yet task stayed up-to-date is a Gradle bug" | The task may have omitted declaring that influencing file as an input | Fix input/output definitions; avoid hidden state |
| "`clean` also deletes the build cache" | `clean` normally deletes only the project's build outputs | Distinguish the build output directory from Gradle's cache |
| "A task that creates no files should still be up-to-date" | Without outputs, Gradle usually has nothing to verify as current | Only declare outputs if the task actually produces them |
| "`--rerun-tasks` forces `SKIPPED` tasks to run" | It forces eligible work to re-run; it does not remove all skip conditions or supply missing sources | Check `onlyIf`, `enabled`, source sets |
| "`--dry-run` verified the build succeeded" | Dry-run does not run actions, so it does not verify outputs | Run for real and inspect artifacts/reports |

## 14. Reinforcement Practice

**Exercise 1 — Predicting two runs.** Using section 9's project, run `writeNote` twice with `--no-build-cache` and no file edits. Predict `[ACTION] writeNote` on the first run and `UP-TO-DATE` on the second. Explain the roles of `@Input` and `@OutputFile`.

**Exercise 2 — Changing input.** Run `writeNote -Pnote=One` then `writeNote -Pnote=Two`. Open `build/generated/note.txt` after each run. Why shouldn't you declare only `destinationFile` and omit `lineText` from inputs?

**Exercise 3 — Deleting outputs while keeping cache.** Use `--build-cache` twice with `clean writeNote -Pnote=Same`, comparing action execution vs. output restoration. If `FROM-CACHE` does not appear, look for the reason in `--info`. Explain why identical inputs alone **are not enough** to guarantee a cache hit.

**Exercise 4 — Trying `NO-SOURCE`.** Run `compileTestJava` with no test files. Then create a valid Java test file under `src/test/java/demo` (JUnit is not strictly needed) and run again. Observe the outcome change once the source set has sources.

**Exercise 5 — Trying `SKIPPED`.** Compare `conditionalSkip` and `disabledExample` in section 9; neither prints an action, yet how do their skip conditions differ? Try `--dry-run` and explain why `SKIPPED` then carries a different meaning.

**Exercise 6 — Task graph and outcomes.** Run `build --dry-run` then `build`. Read which tasks were selected, which executed, and which were skipped or had no sources. Do not infer test effectiveness solely from `BUILD SUCCESSFUL`.

**Exercise 7 — Fixing a broken input model.** On a copy of the practice project, try removing `@Input` from `lineText`. Explain why Gradle may report an unannotated task property validation error, or fail to track changes properly if the input model lacks declarations. Restore the annotation before real task usage.

### Self-Check Questions

1. At what level do `TaskOutcome.SUCCESS` and `BUILD SUCCESSFUL` differ?
2. Why can a task present in the task graph still be `UP-TO-DATE`?
3. What conditions are required for a task to report `FROM-CACHE`?
4. Does `--no-build-cache` automatically disable up-to-date checks?
5. When there are no test Java files, what does `compileTestJava` typically report? Is it an error?
6. What do `onlyIf { false }`, `enabled = false`, and `--dry-run` have in common, and how do they differ?
7. Why should `:test NO-SOURCE` never be taken as proof that all tests passed?
8. If a task's input changed yet the task stayed `UP-TO-DATE`, which declarations should you inspect?
9. Why does running `clean` not necessarily eliminate the chance of `FROM-CACHE`?
10. How does `UP_TO_DATE` in Gradle TestKit differ from `UP-TO-DATE` in the CLI?
11. For a task that only prints to the console and produces no outputs, why is trying to make it cacheable usually unnecessary?
12. To assess whether a successful build is truly release-ready, what else must be checked beyond task outcomes?

**Key takeaway:** `SUCCESS` says the task completed normally; `UP-TO-DATE` says current local results remain valid; `FROM-CACHE` says outputs were restored from cache; `NO-SOURCE` says the task had no matching sources; `SKIPPED` says actions were skipped by a condition or mechanism. Read outcomes **in the context of the task graph, inputs/outputs, caching, and actual testing requirements** to distinguish valid optimizations from missing configuration.
