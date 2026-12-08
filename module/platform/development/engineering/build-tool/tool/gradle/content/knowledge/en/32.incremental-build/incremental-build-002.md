# Distinguishing Tasks That Don't Need to Run from Build Cache Results in Gradle

## 1. Context and Learning Objectives

In a Java project with hundreds of Gradle tasks, the question “why didn't the task run?” has multiple answers. Two outcomes are especially easy to confuse:

- **UP-TO-DATE** — Gradle has evidence that the task's inputs and outputs **remain valid in this workspace** compared to the stored execution history; there is no need to run the action.
- **FROM-CACHE** — Gradle determines that a task needs a result, **finds an equivalent output in the build cache**, and restores the output instead of running the action.

Both save time, yet **UP-TO-DATE is not a cache hit**. The build cache can also supply results from another workspace, branch, or CI agent; up-to-date checks typically rely on the state currently in the local workspace. Confusing the two leads to flawed performance analysis, unnecessary remote cache configuration, or inaccurate assessment of CI test coverage.

This lesson belongs to the **Incremental Build** topic of **Build Tool Gradle** and directly addresses **“Distinguishing tasks that don't need to run from results retrieved from the build cache”**.

After this lesson, you will be able to:

1. Explain task selection, inputs/outputs, execution history, fingerprints, and build cache keys.
2. Distinguish **UP-TO-DATE**, **FROM-CACHE**, **NO-SOURCE**, **SKIPPED**, **FAILED**, actual task execution, and tasks absent from the graph.
3. Understand why disabling the build cache still yields `UP-TO-DATE`.
4. Understand why running `clean` and then building again can still yield `FROM-CACHE`.
5. Use **--build-cache**, **--no-build-cache**, **--rerun-tasks**, **--info**, and **--console=plain** accurately.
6. Create a **Java 17 custom `@CacheableTask`** with `@Input`, `@InputFile`, `@OutputFile`, and `PathSensitivity`.
7. Practice the sequence EXECUTED → UP-TO-DATE → FROM-CACHE, change an input to trigger a cache miss, and then revert to an older cache entry.
8. Distinguish Gradle's task output cache, dependency cache, configuration cache, and incremental compilation inside a task.
9. Identify undeclared inputs, nondeterminism, absolute paths, non-cacheable tasks, security threats, and remote-cache misses.
10. Design CI workflows that leverage caching without compromising correctness or masking test failures.

## 2. Conceptual Decision Flowchart

~~~text
Request: ./gradlew generateGreeting --build-cache
                      |
                      v
             Is the task selected?
                  /       \
                No        Yes
                 |         |
         No outcome        v
                 Are there skip/no-source conditions?
                         /          \
                       Yes           No
                        |             |
                  SKIPPED or          v
                   NO-SOURCE   Are workspace inputs/outputs
                               still valid?
                                   /       \
                                 Yes        No
                                  |          |
                             UP-TO-DATE      v
                                       Is cache enabled?
                                       Is task cacheable?
                                            |
                                       Cache hit?
                                         /      \
                                       Yes       No
                                        |         |
                                    FROM-CACHE   Task runs
                                    restore      actions,
                                    outputs      may store
~~~

This diagram is an educational model, not a guarantee of every plugin's internal ordering. Tasks also have `onlyIf` conditions, `enabled` flags, source filtering, custom up-to-date predicates, validation rules, and task-type-specific behavior.

### 2.1. An Unselected Task Has No Outcome

If the user requests **:compileJava**, the **:test** task may not be in the graph. You cannot say “test was UP-TO-DATE” merely because **:test** did not appear in that build. **Task avoidance/selection** happens before the question of whether outputs are reused.

### 2.2. UP-TO-DATE Does Not Fetch a New Output from Cache

If the current result is already sufficient, Gradle skips the action. A task receiving `UP-TO-DATE` **does not prove** that the cache is enabled, that a cache entry exists, or that files were downloaded from a server.

### 2.3. FROM-CACHE Must Have Outputs Restored

When a task is eligible for caching, the build cache is enabled, and the key matches, Gradle can restore the outputs. In that case the action does not run, so side effects outside declared outputs are **also not executed**.

## 3. Comparison Table of Common States

| Outcome/Display | Does Task Action Run? | Meaning | Proves Build-Cache Hit? |
| --- | --- | --- | --- |
| **UP-TO-DATE** | No | Existing outputs are valid against execution history and inputs | **No** |
| **FROM-CACHE** | No | Outputs restored from local/remote build cache | **Yes** |
| **NO-SOURCE** | No | No matching source files to process | No |
| **SKIPPED** | No | Skipped due to `onlyIf`, `enabled`, or similar condition | No |
| **> Task :compileJava** with no suffix | Usually yes | Task actions executed | No |
| **FAILED** | Error occurred in task/build | Task did not complete successfully | No |
| Task does not appear | Not selected in invocation | No outcome to evaluate | No |
| **UP-TO-DATE** on an actionless lifecycle task | No useful action | Does not itself prove binaries/tests were freshly produced | No |

**No suffix** can still mean a task executed *incrementally internally*, rather than necessarily reprocessing every input file.

### 3.1. Wrong Conclusions

Wrong: “`compileJava UP-TO-DATE` means Gradle fetched the classes from the cache.”

Right: The compiled class outputs in the workspace are still valid; no restore is needed.

Wrong: “`test FROM-CACHE` means the tests just ran successfully on this runner.”

Right: Outputs from a matching prior test run were restored. Depending on release policy, the team may require a job that runs real tests.

Wrong: “Build success means all tests executed.”

Right: Some tasks might be `NO-SOURCE`, `SKIPPED`, `UP-TO-DATE`, or `FROM-CACHE`. You must inspect exact task outcomes and JUnit XML counts.

## 4. Task Inputs, Outputs, and Snapshots

Gradle optimizes task execution through the **inputs/outputs model**.

`JavaCompile` example:

~~~text
Inputs:
  src/main/java/**/*.java
  Java toolchain / compiler options
  compileClasspath
  annotation processor setup
  task implementation

Task action:
  invokes compiler / incremental compiler

Outputs:
  build/classes/java/main/**/*.class
~~~

Once a task runs successfully, Gradle can record fingerprints of its inputs and outputs. On a subsequent invocation, Gradle compares current fingerprints/state against the stored history. If there are no relevant changes, Gradle marks it `UP-TO-DATE` and skips running actions.

### 4.1. What Does an Input Fingerprint Include?

Depending on the task, a fingerprint can involve:

- File contents/hashes.
- Normalized file paths.
- Classpath order if order is significant.
- Scalar parameters and property values.
- Compiler flags, Java version, toolchain, locale/encoding when they affect output.
- Task implementation/action implementation.
- Input values declared via annotations or the `TaskInputs` DSL.

Never omit an environment variable, config file, or parameter that **actually affects the output** and expect Gradle to know automatically.

### 4.2. What Does an Output Fingerprint Include?

Gradle knows the files/directories declared as outputs, so it can detect missing or modified outputs. For instance, `compileJava` needs to rebuild outputs if class files are deleted; if the cache has a matching entry, it can restore instead of compiling.

A task writing into **src/** or a shared directory without declaring outputs can break tracking. Use a dedicated output directory under **build/** and wire producer/consumer tasks via Provider APIs.

### 4.3. Tasks Without Outputs

A custom `doLast` task that only prints logs or calls an API without declaring outputs cannot use file up-to-date checking like a compiler task. Some actionless lifecycle tasks may show `UP-TO-DATE` because there is no work to do; do not conclude that every task without declared outputs shares the same outcome.

### 4.4. Incremental Is Not Synonymous with Cache

**Incremental build** avoids redoing tasks with unchanged inputs/outputs and can also help an executing task process only a subset of changes. **Task output caching** reuses the complete result of a task execution from a matching cache key. The two mechanisms complement each other; they are not the same thing.

## 5. What Is a Build Cache Key?

Gradle computes a cache key to identify a task result set based on input conditions.

Key components include:

1. Task type/implementation.
2. Task action implementation.
3. Implementation classpath and code/plugin versions when affecting execution.
4. Output property names.
5. Input property names and values.
6. Fingerprints of input file collections, classpaths, and normalized file paths.

When a task has the same key as a cached result, Gradle can retrieve the outputs without executing the task action.

**A cache key is not just the checksum of a single Java file.** Even if Java source is unchanged, if compiler options, toolchain, dependencies, annotation processors, or implementation change, the key can differ.

### 5.1. A Cache Key Is Not Necessarily Tied to a Single Task Name

Two tasks in different projects can reuse results if the task implementation and all inputs/cache-key components are genuinely equivalent. That is why the Gradle build cache is useful across different workspaces, branches, and CI agents.

### 5.2. Do Not Cache Every Task Arbitrarily

Caching is useful for compilation, deterministic code generation, and static-analysis tasks with complete inputs. However, **Copy/Sync** often has a lower execution cost than cache transfer; **publish/deploy**, database mutations, sending notifications, and side-effecting operations are generally unsuitable.

## 6. `UP-TO-DATE` and `FROM-CACHE` Over Time

Suppose a task takes input **S**, output **O**, and cache key **K**:

~~~text
Run 1:
  Output O does not exist yet.
  Task EXECUTED -> creates O.
  Cache enabled -> stores output under K.

Run 2:
  S unchanged, O still in workspace.
  Gradle checks history -> UP-TO-DATE.

Run 3:
  clean -> build/ is deleted.
  Cache K still exists in local build cache.

Run 4:
  S unchanged, O gone.
  Cache lookup K -> FROM-CACHE, restores O.

Run 5:
  Nothing modified after restore.
  O valid -> usually UP-TO-DATE.
~~~

**`clean` does not delete the local build cache by default.** `clean` typically deletes **build/**, whereas the local build cache normally resides in Gradle User Home or a configured directory.

### 6.1. `FROM-CACHE` Is Not Guaranteed After `clean`

If the task is not cacheable, the cache was not enabled during the first execution, the entry does not exist, the key changed, the cache was purged, or the remote cache is unreachable, the task must execute.

### 6.2. `FROM-CACHE` Can Happen Without `clean`

Suppose:

~~~text
recipient=Gradle -> output K1 -> cached
recipient=Java   -> output K2 -> cached
recipient=Gradle -> inputs revert to K1
                   current output is still K2's result
                   -> FROM-CACHE if entry K1 remains
~~~

The cache retains results for **different input states**, not just for recovery after `clean`.

## 7. Gradle Options to Remember

| Option | Effect | Does NOT Mean |
| --- | --- | --- |
| **--build-cache** | Enables task output caching for the invocation | Every task will be `FROM-CACHE` |
| **--no-build-cache** | Disables task output build cache for the invocation | Disables `UP-TO-DATE` checks |
| **org.gradle.caching=true** | Enables build cache by default in `gradle.properties` | Custom tasks are automatically cacheable |
| **--rerun-tasks** | Forces selected tasks and dependencies to execute, bypassing up-to-date skipping | Deletes the cache directory |
| **--no-build-cache --rerun-tasks** | Experiment forcing actions to run without cache restore | Deletes all outputs |
| **clean** | Deletes build outputs managed by the `clean` task | Deletes Gradle user home/cache entries |
| **--info** | Prints additional reasons for up-to-date/cache decisions | Enables cache |
| **--console=plain** | Displays more stable logs for CI | Changes task semantics |
| **--offline** | Offline mode for dependency resolution | Disables local build cache |
| **--refresh-dependencies** | Checks/updates dependency resolution | Clears the entire task output cache |
| **--configuration-cache** | Reuses configuration phase when valid | Tasks are `FROM-CACHE` |
| **-x test** | Excludes task from graph | Test is `UP-TO-DATE` or `FROM-CACHE` |

According to Gradle documentation, the build cache is **not enabled by default**. Use **--build-cache** or add **org.gradle.caching=true** in Gradle properties; choose a controlled policy.

### 7.1. `--no-build-cache` Still Yields `UP-TO-DATE`

~~~bash
./gradlew compileJava --no-build-cache
./gradlew compileJava --no-build-cache
~~~

If input/output state is unchanged, the second run can still be `UP-TO-DATE`. This is direct proof that the two mechanisms are independent.

### 7.2. `--rerun-tasks` Is Not `clean`

~~~bash
./gradlew compileJava --rerun-tasks --no-build-cache
~~~

The task is told to re-execute even though outputs exist, yet it does not delete everything in **build/**. Use only when debugging or when policy requires fresh execution.

## 8. Java 17 Lab: Complete Custom Cacheable Task

We build a small project **cache-outcomes-lab** containing:

- Java 17 application **demo.cache.App** with deterministic stdout.
- JUnit Jupiter tests to verify the application.
- Custom Gradle task **generateGreeting** written in Java inside **buildSrc**.
- Input template file: **config/greeting-template.txt**.
- Scalar input property **recipient**.
- Output: **build/generated/greeting.txt**.
- Dedicated local build cache: **.gradle/lab-task-cache**.
- Log **ACTION_EXECUTED: generateGreeting** appearing only when the task action runs.

The lab's goal is to observe the difference between skipping via **UP-TO-DATE** and restoring via **FROM-CACHE**, without relying on a remote-cache server.

### 8.1. Directory Tree

~~~text
cache-outcomes-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── .gitignore
├── config/greeting-template.txt
├── buildSrc/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/java/org/example/build/GenerateGreeting.java
└── src/
    ├── main/java/demo/cache/App.java
    └── test/java/demo/cache/AppTest.java
~~~

JDK 17 and a compatible Gradle Wrapper are required. If you don't have a Wrapper yet, run **gradle wrapper** with an installed compatible Gradle CLI, then commit the Wrapper script/JAR/properties. **buildSrc** is automatically discovered and compiled by Gradle before configuring the main build, so **GenerateGreeting** is available on the build script classpath.

In larger systems, consider moving task types into **build-logic**/convention plugins instead of accumulating too many `buildSrc` scripts. The lab prioritizes clarity.

### 8.2. `settings.gradle`

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'cache-outcomes-lab'

buildCache {
    local {
        enabled = true
        push = true
        directory = file('.gradle/lab-task-cache')
    }
}
~~~

- **mavenCentral()** is where the app's JUnit 5 dependencies are resolved.
- **local.enabled/push** specifies that the local cache is read/written if build cache is enabled at the Gradle invocation level.
- **directory** places the cache inside the lab's **.gradle** area, separated from **build/** outputs.
- Lab commands still pass **--build-cache** to explicitly enable caching; configuring the cache location does not replace that flag.
- In real projects, you can use the default local cache in Gradle User Home instead of placing the cache inside the repository folder.

### 8.3. `build.gradle`

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.cache.App'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)
}

tasks.named('test', Test) {
    useJUnitPlatform()
}

tasks.register(
        'generateGreeting',
        org.example.build.GenerateGreeting) {
    recipient.set(
        providers.gradleProperty('recipient').getOrElse('Gradle'))
    templateFile.set(
        layout.projectDirectory.file('config/greeting-template.txt'))
    outputFile.set(
        layout.buildDirectory.file('generated/greeting.txt'))
}
~~~

The custom task is registered lazily via **tasks.register**. Values are bound to typed properties, and Gradle knows **recipient** and **templateFile** are inputs while **outputFile** is an output by inspecting the task type's annotations.

The **application plugin** provides the **run** task to run Java `main`, whereas **generateGreeting** is an independent text-generating task. Do not confuse `GenerateGreeting`'s task output cache with Java dependency caches.

### 8.4. `buildSrc/settings.gradle`

~~~groovy
rootProject.name = 'buildSrc'
~~~

### 8.5. `buildSrc/build.gradle`

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation gradleApi()
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release.set(17)
}
~~~

The **gradleApi()** dependency lets code in `buildSrc` import **DefaultTask**, **Property**, **RegularFileProperty**, and Gradle API annotations. Because it targets Java 17, `buildSrc` source also uses standard Java 17 syntax.

### 8.6. `buildSrc/src/main/java/org/example/build/GenerateGreeting.java`

~~~java
package org.example.build;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

import org.gradle.api.DefaultTask;
import org.gradle.api.file.RegularFileProperty;
import org.gradle.api.provider.Property;
import org.gradle.api.tasks.CacheableTask;
import org.gradle.api.tasks.Input;
import org.gradle.api.tasks.InputFile;
import org.gradle.api.tasks.OutputFile;
import org.gradle.api.tasks.PathSensitive;
import org.gradle.api.tasks.PathSensitivity;
import org.gradle.api.tasks.TaskAction;

@CacheableTask
public abstract class GenerateGreeting extends DefaultTask {

    @Input
    public abstract Property<String> getRecipient();

    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    public abstract RegularFileProperty getTemplateFile();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();

    @TaskAction
    public void generate() throws IOException {
        Path template = getTemplateFile()
                .get().getAsFile().toPath();

        String pattern = Files.readString(
                template, StandardCharsets.UTF_8).strip();

        String result = String.format(
                Locale.ROOT, pattern, getRecipient().get());

        Path destination = getOutputFile()
                .get().getAsFile().toPath();

        Files.createDirectories(destination.getParent());

        Files.writeString(
                destination,
                result + "\n",
                StandardCharsets.UTF_8);

        getLogger().lifecycle(
                "ACTION_EXECUTED: generateGreeting");
    }
}
~~~

This is a **complete Java task class**, not pseudocode.

**Each annotation has a specific responsibility:**

- **@CacheableTask**: task type opts in so outputs can be stored/restored via the build cache.
- **@Input**: `recipient` is a value affecting output content.
- **@InputFile**: template file content affects output.
- **@PathSensitive(PathSensitivity.RELATIVE)**: input path is normalized by relative path; helps reduce unnecessary dependence on absolute workspace paths.
- **@OutputFile**: tells Gradle which output needs fingerprinting and restoration.
- **@TaskAction**: executes only when the task is neither skipped nor restored.
- **UTF-8** and fixed **"\n"** newline avoid discrepancies from default charsets/OS line endings.
- **Locale.ROOT** keeps `String.format` independent of system locale.

**Clear limitation:** The lesson's input template is a trusted file containing one **%s** placeholder. For arbitrary templates with multiple format specifiers, validation or an appropriate templating library is required. Do not use this task to render sensitive data and push it to a shared remote cache.

### 8.7. `config/greeting-template.txt`

~~~text
Xin chào, %s!
~~~

### 8.8. `src/main/java/demo/cache/App.java`

~~~java
package demo.cache;

public final class App {
    private App() {
    }

    public static String title(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(
                    "text must not be blank");
        }
        return "APP=" + text.strip();
    }

    public static void main(String[] args) {
        System.out.println(title(" Gradle 17 "));
    }
}
~~~

Exact stdout:

~~~text
APP=Gradle 17
~~~

### 8.9. `src/test/java/demo/cache/AppTest.java`

~~~java
package demo.cache;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AppTest {
    @Test
    void formatsTitle() {
        assertEquals(
                "APP=Gradle 17",
                App.title(" Gradle 17 "));
    }

    @Test
    void rejectsBlankText() {
        assertThrows(
                IllegalArgumentException.class,
                () -> App.title("   "));
    }
}
~~~

The two JUnit tests are designed to pass when run through Gradle **test**. In this project, JUnit dependencies sit only on **testImplementation/testRuntimeOnly**, not on the production app's runtime classpath.

### 8.10. `.gitignore`

~~~gitignore
.gradle/
build/
buildSrc/build/
out/
~~~

**Do not commit** cache blobs, generated files, or compiler outputs. Caches do not replace source code, artifact repositories, checksums, or release provenance.

## 9. Experiment 1 — Running the Real Task Action

From the root of **cache-outcomes-lab/** on Linux/macOS:

~~~bash
./gradlew clean generateGreeting \
  --build-cache \
  --console=plain \
  --info
~~~

In a clean checkout where the cache does not yet have a matching entry, you will see output similar to:

~~~text
> Task :generateGreeting
ACTION_EXECUTED: generateGreeting
BUILD SUCCESSFUL
~~~

Generated file:

~~~text
build/generated/greeting.txt
~~~

Exact content:

~~~text
Xin chào, Gradle!
~~~

**This is the expected result of the Java source**, not a log measured on one specific machine. The console may include additional task lines and `buildSrc` info. If the cache was previously warmed, even the first run of a new session can receive `FROM-CACHE` after `clean`.

### 9.1. Reading the Output

Linux/macOS:

~~~bash
cat build/generated/greeting.txt
~~~

Windows PowerShell:

~~~powershell
Get-Content -Encoding UTF8 build\generated\greeting.txt
~~~

Reading the file alone cannot distinguish task execution from cache restore. Observe the task label and the **ACTION_EXECUTED** logger.

## 10. Experiment 2 — `UP-TO-DATE`

Without modifying any sources or inputs:

~~~bash
./gradlew generateGreeting \
  --build-cache \
  --console=plain \
  --info
~~~

Expected:

~~~text
> Task :generateGreeting UP-TO-DATE
~~~

This time there is no:

~~~text
ACTION_EXECUTED: generateGreeting
~~~

**Reason:** `recipient` is still `Gradle`, the template hasn't changed, the task implementation is stable, and the output file remains valid in the workspace.

### 10.1. Disabling Cache Still Yields `UP-TO-DATE`

~~~bash
./gradlew generateGreeting \
  --no-build-cache \
  --console=plain
~~~

With unchanged inputs/outputs, the outcome can still be:

~~~text
> Task :generateGreeting UP-TO-DATE
~~~

This is the best experiment to prevent confusion: **UP-TO-DATE does not require the build cache to be enabled**.

## 11. Experiment 3 — `clean` Then `FROM-CACHE`

~~~bash
./gradlew clean --console=plain

./gradlew generateGreeting \
  --build-cache \
  --console=plain \
  --info
~~~

**clean** deletes **build/generated/greeting.txt**, but **.gradle/lab-task-cache** is configured outside the build directory so the old entry can remain.

If the local cache has an entry matching the key, the expected outcome is:

~~~text
> Task :generateGreeting FROM-CACHE
~~~

The task action does not run, yet **build/generated/greeting.txt** is restored with content:

~~~text
Xin chào, Gradle!
~~~

This is the case where the output returns to the workspace solely thanks to the **build cache**.

### 11.1. After `FROM-CACHE`, `UP-TO-DATE` Can Follow

Run again:

~~~bash
./gradlew generateGreeting --build-cache --console=plain
~~~

If the output was properly restored and inputs have not changed, Gradle usually returns **UP-TO-DATE**. There is no reason to restore a file that already exists validly.

### 11.2. What If `EXECUTED` Appears Again?

Check **--info** and these conditions:

- Was `--build-cache` enabled on the previous task execution to store the entry?
- Does the task have proper `@Input`/`@Output` and `@CacheableTask`?
- Was the cache entry evicted/deleted?
- Was the `buildSrc` implementation modified?
- Did the input template or `recipient` differ?
- Did the Gradle/Java/Gradle API classpath change?
- Was caching disabled due to validation or configuration?
- Is the cache directory configuration correct?

Do not try to manually alter cache keys or copy arbitrary cache blobs to force `FROM-CACHE`.

## 12. Experiment 4 — Changing `recipient`

~~~bash
./gradlew generateGreeting \
  -Precipient=Java \
  --build-cache \
  --console=plain \
  --info
~~~

If no cache entry exists yet for the new recipient, the task action runs:

~~~text
> Task :generateGreeting
ACTION_EXECUTED: generateGreeting
~~~

New output:

~~~text
Xin chào, Java!
~~~

**@Input** lets Gradle detect that `recipient` changed from **Gradle** to **Java**. The old output is no longer valid for the new input.

Now revert to the original input:

~~~bash
./gradlew generateGreeting \
  -Precipient=Gradle \
  --build-cache \
  --console=plain \
  --info
~~~

If the entry for `recipient=Gradle` still exists, Gradle can report **FROM-CACHE** **without needing `clean`**: it restores an older result matching the key, replacing the current Java output.

~~~text
K1: recipient=Gradle -> "Xin chào, Gradle!"
K2: recipient=Java   -> "Xin chào, Java!"
Back to K1           -> cached K1 is reused
~~~

**The condition “the cache entry still exists” must remain clear.** Never claim `FROM-CACHE` always occurs if the cache was cleared or the task implementation changed.

## 13. Experiment 5 — Changing Input File Content

Temporarily edit the template:

~~~text
Chào mừng, %s!
~~~

Run:

~~~bash
./gradlew generateGreeting \
  --build-cache \
  --console=plain \
  --info
~~~

New output if `recipient` is still `Gradle`:

~~~text
Chào mừng, Gradle!
~~~

**Why?** The template has `@InputFile`; changing file content changes the input fingerprint, so the task is not `UP-TO-DATE` relative to the old state. If there is no cache entry for the new template, the action runs.

Restore the original template and run again; if the old entry remains, it can be `FROM-CACHE`. If state/history was changed by another operation, analyze the real task outcome instead of forcing a result.

### 13.1. Path Sensitivity

Some normalization types:

| Type | Typical Semantics | Caution |
| --- | --- | --- |
| **ABSOLUTE** | Absolute path is part of input meaning | Poor caching across moved workspaces |
| **RELATIVE** | Relative path and content are meaningful | Changing relative path changes fingerprint |
| **NAME_ONLY** | Basename and content suffice | Files with same name in different folders collide easily |
| **NONE** | Only content matters, path irrelevant | Wrong if output contains or uses input path |

Choose **@PathSensitive** based on actual behavior, not solely to increase cache hits. If the output embeds developer-machine absolute paths, wrongly declaring `NONE` or `RELATIVE` can restore invalid outputs on another machine.

## 14. Experiment 6 — Forcing Task Execution Without Cache

### 14.1. No Output and Cache Disabled

~~~bash
./gradlew clean --console=plain
./gradlew generateGreeting --no-build-cache --console=plain
~~~

Because the output was cleaned and cannot be restored from cache, the task must run its action; the **ACTION_EXECUTED** log appears.

### 14.2. Forcing Execution Without Deleting Outputs

~~~bash
./gradlew generateGreeting \
  --rerun-tasks \
  --no-build-cache \
  --console=plain
~~~

This command forces the task to re-run instead of using up-to-date/cache reuse, yet **does not delete the entire build directory**.

### 14.3. Do Not Make Debug Flags Production Defaults

If every CI run uses `clean` + `--rerun-tasks --no-build-cache` unnecessarily, you forfeit the speedups Gradle offers. Force fresh execution only for quality gates or investigations with clear justification.

## 15. Running the Java 17 Application

Gradle:

~~~bash
./gradlew test
./gradlew -q run
~~~

Stdout of Java `Main`:

~~~text
APP=Gradle 17
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat test
.\gradlew.bat -q run
~~~

### 15.1. Standalone `javac`/`java`

From root, Linux/macOS:

~~~bash
mkdir -p out
javac --release 17 -encoding UTF-8 \
  -d out src/main/java/demo/cache/App.java
java -cp out demo.cache.App
~~~

Windows:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -encoding UTF-8 -d out src\main\java\demo\cache\App.java
java -cp out demo.cache.App
~~~

Stdout:

~~~text
APP=Gradle 17
~~~

**What is verified:** Java 17 source compiles and runs properly.

**What is not yet verified:** Gradle task annotation processing, cache key, local cache restore, JUnit tests, `buildSrc` wiring, or CI cache policy. To prove those work, run the Gradle Wrapper and inspect real outcomes/results.

## 16. Gradle `JavaCompile` Is Also a Practical Example

Gradle `JavaCompile` is a built-in cacheable task type. You can try:

~~~bash
./gradlew compileJava --build-cache --console=plain
./gradlew compileJava --build-cache --console=plain
./gradlew clean --console=plain
./gradlew compileJava --build-cache --console=plain
~~~

A possible outcome sequence is:

~~~text
> Task :compileJava
> Task :compileJava UP-TO-DATE
> Task :compileJava FROM-CACHE
~~~

These are **illustrative lines** (each coming from a separate invocation). If the cache is already warm, inputs differ, compiler options changed, or outputs were altered by a plugin, actual observations may differ.

**Do not assume every Java task is cacheable.** `Jar`, `Copy`, lifecycle tasks, and `Test` have different cost profiles, caching opt-in defaults, and output models.

### 16.1. `Test` Cacheability and Correctness

The built-in `Test` task supports caching, yet tests depending on external databases, clocks, environments, browsers, locales, services, or random ports may be unsafe if those conditions are not modeled. You need to:

- Isolate the test environment.
- Declare influential test JVM args/system properties.
- Use deterministic fixtures.
- Avoid tests relying on undeclared network state.
- Disable caching for non-deterministic tests if policy requires.
- Have a job running real release tests in a trusted environment when needed.

## 17. Custom `@CacheableTask` Must Be Truly Deterministic

Adding the annotation does not magically make a task correct.

### 17.1. Undeclared Environment Input

If a task reads:

~~~java
String region = System.getenv("BUILD_REGION");
~~~

inside the action and writes `region` to the output without declaring **@Input**, Gradle may falsely report `UP-TO-DATE` or fetch `FROM-CACHE` for another region. This is a **serious correctness bug**.

The proper approach is to model `region` as a **Property<String> @Input** fed via an environment variable Provider; the task action only reads the property. However, do not put secrets directly into cache keys/outputs if doing so leaks sensitive data.

### 17.2. Missing Output Declaration

If an action writes:

~~~text
build/generated/report.txt
~~~

but the task type does not declare `@OutputFile`/`@OutputDirectory`, Gradle does not know which file to track or restore. The task may fail to optimize properly and easily suffer overlaps.

### 17.3. Do Not Write Outside Declared Outputs

If a custom task both creates **build/generated/result.txt** and modifies **src/main/java/App.java**, cache restoration will not replay the side effect of editing the source, and subsequent builds may be wrong. Place generated sources under `build/` and connect them to `sourceSets` via Provider/`TaskProvider`.

### 17.4. Clock, Randomness, and Network

A task using **currentTimeMillis()** or randomness in its output without declaring them as inputs is not deterministic. Deploying, sending emails, running database migrations, or calling remote APIs with external side effects should not be treated as tasks fully restorable from a cache blob.

### 17.5. Outputs Depending on Filesystem/OS/JDK

Common mistakes:

- File output using a default charset other than UTF-8.
- Using **System.lineSeparator()**, causing CRLF/LF output differences.
- Writing the workspace's absolute path into an artifact.
- Different compiler/JDK versions.
- Task using default locale/timezone.
- Unstable classpath or resource order.
- Output containing timestamps/random values.

For reliable cross-machine cache reuse, stabilize or declare all influential factors. You can use **@NormalizeLineEndings** and classpath normalization when semantically valid, but not to hide meaningful differences.

### 17.6. Wrong `PathSensitivity`

If the output is JSON containing source paths, yet the input file is marked **PathSensitivity.NONE**, two different paths may be treated as the same input when the output actually differs. Do not optimize caching at the expense of correctness.

### 17.7. Task Implementation Must Be Trackable

Gradle tracks implementation/action code. If a plugin uses an untracked/unknown classloader or a lambda implementation that cannot be fingerprinted stably, caching and even up-to-date checks may be disabled. Read warnings in **--info** and the task validation report.

## 18. Incremental Task Execution Is the Third Layer

Sometimes a task still runs, yet processes only the changed files.

~~~text
A.java unchanged
B.java implementation changed
compileJava executes

> Task :compileJava

Compiler may compile only the necessary parts.
~~~

The task outcome here is not `UP-TO-DATE` because the action ran. However, the internal work can be incremental.

Gradle provides **InputChanges** for custom incremental tasks, detecting `ADDED`/`MODIFIED`/`REMOVED` files. An illustrative API example:

~~~java
@TaskAction
public void execute(InputChanges changes) {
    // Iterate over changes of input file properties,
    // processing per file instead of the entire set.
}
~~~

**The snippet above is not standalone:** It requires a task class, annotations, importing **org.gradle.work.InputChanges**, and appropriate input file properties. Do not add it to the lab's `GenerateGreeting`, because that task creates a single small output from one template.

**FROM-CACHE:** The action does not run, so there is no incremental processing inside the action on that invocation either.

## 19. Cacheability of Different Tasks

| Task Type | Cacheable? | Notes |
| --- | --- | --- |
| **JavaCompile** | Yes, built-in cacheable | Compiler, flags, classpath, JDK affect key |
| **Javadoc** | Yes, built-in cacheable | Tool/options/source inputs must be stable |
| **Test** | Yes, built-in cacheable | Requires deterministic tests and environment modeling |
| **Checkstyle/PMD/CodeNarc** | Many built-in tasks supported | Rules and tool versions affect output |
| **JacocoReport** | Supported | Test execution data/classes/sources affect key |
| **Copy / Sync** | Usually not cached by default | Local I/O may be cheaper than restore |
| **Jar** | Not assumed cacheable | Up-to-date/reproducible archives are still useful |
| **Custom `@CacheableTask`** | Conditionally | Declared inputs/outputs, correct implementation |
| **Publish/deploy** | Should not cache side effects | Remote state/credentials cannot be restored via files |
| **Lifecycle `build`/`check`/`classes`** | Not an individual artifact action | Can be `UP-TO-DATE` without a cache hit |

**Caching benefits are not unconditional.** A `Copy` task moving a few bytes in a few milliseconds can be slower if it has to tar/upload/download/unpack outputs.

## 20. Local Build Cache vs Output Directory

In the lab:

~~~text
build/generated/greeting.txt     <-- output in workspace
.gradle/lab-task-cache/          <-- cached entries
~~~

Normally, Gradle's local build cache is managed in **Gradle User Home**. Gradle has a cleanup/retention policy; entries can be evicted, causing cache misses even with unchanged inputs.

### 20.1. Why Isn't `build/` the Local Cache?

**build/** contains results directly consumable by tasks/applications. On `clean`, these outputs disappear.

The **local build cache** stores entries by keys, not as a “live copy” with `build/`-like paths for developers to manipulate. Do not write code that reads internal cache files directly as a public API.

### 20.2. Do Not Commit Cache Blobs

Caches can contain generated outputs, test artifacts, and—in poorly designed tasks—even sensitive data. Never commit **.gradle/** or **~/.gradle/** to Git or public CI artifacts.

### 20.3. When Does Caching Actually Speed Things Up?

Comparison:

~~~text
UP-TO-DATE        = fingerprint checked, no restore needed
FROM-CACHE local  = lookup + read/unpack/copy
FROM-CACHE remote = lookup + network transfer + unpack
EXECUTED          = runs real logic + may store to cache
~~~

Therefore `UP-TO-DATE` usually costs less work than `FROM-CACHE`. For cheap tasks, remote restore can be slower than execution.

## 21. Remote Build Cache and CI

A remote build cache allows multiple agents/workspaces to share task outputs when keys match:

~~~text
Trusted CI
   |
   +-- cache miss -> execute -> push K
   |
   v
HTTPS remote cache
   |
   +--> Dev A reads K -> FROM-CACHE
   |
   +--> CI B reads K -> FROM-CACHE
~~~

### 21.1. Local vs Remote Cache

| Aspect | Local | Remote |
| --- | --- | --- |
| Location | Current machine | Cache server |
| Value | Branch switching and repeated builds | Sharing across team/CI agents |
| Cost | Disk I/O | Network/auth/unpack |
| Access | Filesystem permissions | TLS, credentials, server policy |
| Retention | Local cleanup | Server retention/quota |
| Security | Does not expose local data remotely | Risk of cache poisoning/secret leakage |
| Push | Local process per config | Only trusted identities should write |

Gradle can check local first, then remote on a local miss. Remote hits can be cached locally to make subsequent runs faster.

### 21.2. Only Trusted CI Should Push to Remote Cache

A sensible policy:

- Protected CI builds are allowed to **push**, with proper service identity and permissions.
- Developers and untrusted PR builds use **read-only** access or have no access to sensitive caches.
- Server enforces TLS, credentials, auditing, and quotas.
- Do not let fork/unreviewed code write arbitrary cache entries consumed by trusted jobs.
- Do not cache files containing secrets/PII or generated credentials.

**Cache poisoning** can occur if an untrusted party has permission to write fake outputs under a key. Caching belongs in your software supply chain threat model.

### 21.3. Configuring Remote Cache via the Settings API

When a real cache server is available, Gradle supports **buildCache { remote(HttpBuildCache) { ... } }**. Reference configuration example:

~~~groovy
def endpoint =
        providers.gradleProperty('remoteCacheUrl').orNull

if (endpoint != null) {
    buildCache {
        remote(HttpBuildCache) {
            url = uri(endpoint)
            push = false
        }
    }
}
~~~

This is an **extension snippet**, not part of the standalone lab since it requires a real service URL. In production, add authentication/secret management per API and permit push only for **trusted CI server credentials**. Do not use an arbitrary PR-supplied project property to self-grant write access.

Do not enable **allowUntrustedServer** or disable TLS verification to bypass certificate errors. Fix the CA trust store and cache endpoint properly.

## 22. Dependency Cache and Configuration Cache Differ from Task Output Cache

| Mechanism | What Does It Store? | Indicator |
| --- | --- | --- |
| **Up-to-date history** | Current inputs/outputs tracked in workspace | `UP-TO-DATE` |
| **Task output build cache** | Cached task outputs by key | `FROM-CACHE` |
| **Dependency cache** | Downloaded JARs, metadata, and resolution state | Not synonymous with `FROM-CACHE` |
| **Configuration cache** | Configuration/task graph results when valid | `Configuration cache entry reused` |
| **Incremental compiler state** | Data supporting partial compilation | Task can still be `EXECUTED` |
| **Gradle daemon/VFS** | Process and filesystem-state optimization | Not itself a task output cache |

### 22.1. Loading a JUnit Dependency from Cache Is Not `test FROM-CACHE`

Gradle can use a JUnit JAR already downloaded in the dependency cache, yet **test** still executes its action. That is reusing a dependency artifact, completely different from restoring test reports/task outputs.

### 22.2. Configuration Cache Reuse Does Not Prove Task Output Reuse

Example:

~~~text
Configuration cache entry reused.
> Task :compileJava
~~~

Gradle did not need to reconfigure the task graph, yet `compileJava` can still execute. Conversely, a task can be `FROM-CACHE` even with configuration cache disabled.

### 22.3. `--refresh-dependencies` Does Not Clear the Task Output Cache

This flag affects dependency resolution state. Do not use it as a command to “force `compileJava` to rerun,” and do not wipe the entire Gradle user home just to inspect a changed input.

## 23. Debugging When a Task Should Be `UP-TO-DATE` but Still Runs

Check in order:

1. Did the actual command pass **--rerun-tasks**?
2. Did any input file or scalar property change?
3. Was an output file deleted/modified by another task or shell script?
4. Did task implementation/`buildSrc`/plugin version change?
5. Did Java toolchain, compiler options, or dependency graph differ?
6. Does the task action have an undeclared input like clock/env/absolute path?
7. Are there task output validation warnings or overlapping directories?
8. Does the task use **outputs.upToDateWhen { false }** or **doNotTrackState**?
9. Did a fresh CI checkout lack workspace history?
10. Are there no-source/skip rules instead of up-to-date checks?

Use:

~~~bash
./gradlew generateGreeting \
  --no-build-cache \
  --info \
  --console=plain
~~~

Inspect the specific reason the task executed or was `UP-TO-DATE`, rather than guessing from short execution time.

### 23.1. Do Not Abuse `upToDateWhen`

~~~groovy
tasks.named('generateGreeting') {
    outputs.upToDateWhen { false }
}
~~~

This is an **illustrative anti-pattern** if the goal is merely to force a task to run without understanding its inputs. It disables up-to-date skipping. Fix the input/output model instead, or use **--rerun-tasks** strictly when debugging.

### 23.2. Tasks That Genuinely Cannot Track State

**doNotTrackState(...)** or **@UntrackedTask** suits tasks with external state that is hard to model or tools that manage state themselves. Those tasks generally lack standard up-to-date/build-cache reuse. Do not falsely add `@CacheableTask` to “cache” a deploy operation.

## 24. Debugging When Cache Is Enabled but `FROM-CACHE` Does Not Appear

Conditions to verify:

- Is the cache enabled via CLI/property?
- Does the task type have `@CacheableTask` or a valid caching rule?
- Does the task have declared outputs with no validation violations?
- Is the task actually not `UP-TO-DATE`? If `UP-TO-DATE`, cache lookup is unnecessary.
- Do input fingerprints and implementation match a previous entry?
- Was the cache entry evicted/cleaned up?
- Is the local/remote cache readable?
- Are remote cache network/TLS/authentication working?
- Was the task skipped by `onlyIf`/no-source?
- Did the prior task execution succeed and push to cache?
- Does the task output contain nondeterminism?
- Are file path sensitivity and classpath normalization appropriate?

### 24.1. A Diagnostic Command Set

~~~bash
./gradlew generateGreeting \
  --build-cache --info --console=plain

./gradlew generateGreeting \
  --no-build-cache --info --console=plain

./gradlew clean generateGreeting \
  --build-cache --info --console=plain

./gradlew generateGreeting \
  --rerun-tasks --no-build-cache \
  --info --console=plain
~~~

Run these in a **dedicated lab**, never running `clean` on a workspace holding important unbacked-up outputs.

### 24.2. “Caching disabled for task”

Gradle may disable caching because the task hasn't opted in, has no outputs, has validation problems, has untrackable source/action implementation, has a disabled caching rule, or belongs to a type that should not be cached. **--info** and task validation help identify the specific reason.

A cache miss can be completely **correct behavior** when an input changes. Do not inflate cache hit counts by omitting an important input.

## 25. Common Mistakes and Fixes

| Issue | Cause/Misconception | Remedy |
| --- | --- | --- |
| `UP-TO-DATE` called a cache hit | Outputs already valid in workspace | Distinguish labels and execution history |
| `FROM-CACHE` called task execution | Action actually did not run | Inspect logs and restored outputs |
| No compilation after `clean` | Matching cache entry already exists | This can be valid `FROM-CACHE` |
| `--no-build-cache` still `UP-TO-DATE` | Incremental up-to-date checks are independent | Do not confuse cache flags |
| No `FROM-CACHE` despite cache enabled | Output already `UP-TO-DATE` | No cache restore needed |
| Task always executes | Missing declared outputs or unstable model | Fix inputs/outputs |
| `@CacheableTask` gets no hits | Validation, caching disabled, differing keys | Read `--info` and cacheability reason |
| `NoClassDefFoundError` after cache hit | Wrong dependency/model or stale outputs | Check task inputs, artifact contents, dependency graph |
| `NO-SOURCE` counted as passing tests | No tests/sources executed | Check JUnit counts/source sets |
| `SKIPPED` mistaken for up-to-date | Task hit `onlyIf`/skip condition | Inspect task condition |
| Cache hit gives wrong output across envs | Undeclared env/path/JDK input | Model input or disable caching |
| Remote cache misses | Auth/TLS/retention/key mismatch | Inspect server and `--info` |
| Remote cache poisoned | Untrusted writers | Server permissions and trusted CI push |
| Cache contains secrets | Task cached sensitive output | Do not cache secret-dependent tasks |
| `--refresh-dependencies` doesn't rerun task | Dependency cache differs from build cache | Use proper flags/debugging |
| Configuration cache reused yet task runs | Config state differs from task output state | Distinguish both caches |
| Task output overwritten by another task | Overlapping output ownership | Separate output locations/producers |
| Cache from Windows fails on Linux | Charset/newline/native binaries | Normalize or declare platform input |
| `--rerun-tasks` slows build | Forces actions, bypasses optimizations | Use only when necessary |
| Cache miss after editing `buildSrc` | Implementation classpath changed | Usually valid invalidation |
| `FROM-CACHE` isn't fast | Large files/high network cost | Measure download/unpack vs execution |
| Task action skipped on deploy | Cached a task with side effects | Design publish/deploy as non-cacheable |
| Cache hit treated as secure code | Caching is not a security scan | Keep tests, reviews, SBOM, and provenance |

## 26. Illustrative CI for the Lesson

Create **.github/workflows/cache-lab.yml** if you want to observe this in a GitHub Actions run:

~~~yaml
name: Gradle caching lab

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Gradle setup
        uses: gradle/actions/setup-gradle@v6

      - name: Build and test
        run: |
          ./gradlew --no-daemon test generateGreeting \
            --build-cache --console=plain --info

      - name: Observe up-to-date task
        run: |
          ./gradlew --no-daemon generateGreeting \
            --build-cache --console=plain --info

      - name: Validate output bytes
        shell: bash
        run: |
          actual="$(cat build/generated/greeting.txt)"
          test "$actual" = 'Xin chào, Gradle!'

      - name: Preserve test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: java-cache-lab-reports
          path: |
            build/reports/tests/**
            build/test-results/test/TEST-*.xml
          if-no-files-found: warn
          retention-days: 14
~~~

**This workflow mainly demonstrates `UP-TO-DATE` within the same job.** It does not assume an ephemeral runner already has a remote-cache entry for `FROM-CACHE` across CI runs. If an organization wants remote cache reuse, it must configure endpoints/auth/retention properly and measure actual cache hits.

### 26.1. Keep Quality Gates Sound

- Test failures must still exit the Gradle process with a nonzero code.
- Never add **|| true** or **continue-on-error** just to make a pipeline green.
- Upload reports with **if: always()**, without fabricating test reports if the task never executed.
- Cache hits do not replace signing/release checks.
- Untrusted PR jobs must not write to shared trusted caches.
- Never upload Gradle user home or secret credentials.

### 26.2. Measure What Matters

Track counts of `EXECUTED`, `UP-TO-DATE`, and `FROM-CACHE` tasks; configuration time; lookup/upload/download times; cache entry sizes; the build's critical path; and miss rates due to input changes. Do not draw broad conclusions from a single cold-start benchmark.

## 27. Hands-on Exercises

### Exercise 1 — Reading Outcomes

Given:

~~~text
> Task :compileJava UP-TO-DATE
> Task :processResources NO-SOURCE
> Task :test FROM-CACHE
> Task :publish
~~~

Identify which task restored outputs, which had no sources, and which may have executed its action. Can we conclude the tests ran on this job?

### Exercise 2 — Cache Disabled Yet Still Up-to-date

Run `GenerateGreeting` twice with **--no-build-cache**. Explain why the second run can still be `UP-TO-DATE`.

### Exercise 3 — Clean and Restore

Enable the build cache, run the task to seed an entry, run `clean`, then invoke the task with `--build-cache`. Observe the label and output content.

### Exercise 4 — Input Property

Change `recipient` from `Gradle` to `Java`, observing output and outcome. Revert to `Gradle`; explain when `FROM-CACHE` can happen.

### Exercise 5 — Input File

Change the template content and re-run the task. Why is this a valid cache miss?

### Exercise 6 — `JavaCompile`

Modify `App.java`'s implementation and run **compileJava --info**. Distinguish task execution from internal incremental compilation.

### Exercise 7 — No-source

Create a Java project with no test sources; run **test**. Why doesn't `NO-SOURCE` prove tests passed?

### Exercise 8 — Undeclared Input

In an experimental branch, read an environment variable inside `@TaskAction` without declaring an input. Explain why output can be wrong due to up-to-date/cache reuse. Fix it with a Provider/property or disable caching if the task depends on secrets/external state.

### Exercise 9 — Rerun

Run **--rerun-tasks --no-build-cache**; confirm the `ACTION_EXECUTED` log appears when task actions run.

### Exercise 10 — Cross-workspace

Copy the lab to another path using the same build cache policy. Explain the role of **PathSensitivity.RELATIVE** and other factors that could still change the cache key.

### Exercise 11 — Remote Threat Model

Design a policy of “trusted CI push, developer/untrusted PR read-only.” What risks arise if a PR can push a cache entry that protected release jobs consume?

### Exercise 12 — Side-effect Task

Should a task that sends email, deploys a container, or runs a migration have `@CacheableTask`? Why don't file outputs fully represent remote state?

### Exercise 13 — Configuration Cache

Enable `--configuration-cache` on a supported build and compare the configuration-cache reuse message with `FROM-CACHE`. Which two phases do these results belong to?

### Exercise 14 — JDK/OS

Try running a Java task in two environments—one using fixed UTF-8/newlines, the other using platform defaults. How can those differences cause wrong cache reuse or misses?

### Exercise 15 — Measuring Performance

Compare a multi-second `JavaCompile` task with a few-millisecond `Copy` task. When is downloading a cache entry slower than executing the action?

## 28. Self-check Questions

1. What does `UP-TO-DATE` mean?
2. What does `FROM-CACHE` mean?
3. Do those two outcomes run `@TaskAction`?
4. Why doesn't `UP-TO-DATE` prove a cache hit?
5. Why doesn't `FROM-CACHE` necessarily download from the Internet?
6. Is the build cache enabled by default?
7. Which flag enables task output caching?
8. Which Gradle property enables caching by default?
9. Does `--no-build-cache` disable up-to-date checking?
10. Does `clean` delete cache entries by default?
11. Why can a task be `FROM-CACHE` after `clean`?
12. What information does the cache key depend on?
13. Why can a task with the same source but changed compiler flags miss the cache?
14. Does `@CacheableTask` automatically make a custom task safe?
15. What does `@Input` hold in the lab?
16. Which file does `@InputFile` point to in the lab?
17. What is `@OutputFile`'s role?
18. How does `PathSensitivity.RELATIVE` differ from `ABSOLUTE`?
19. How does changing `recipient` affect the key?
20. Can reverting to the old `recipient` yield `FROM-CACHE`?
21. What outcome does a task absent from the graph have?
22. How does `NO-SOURCE` differ from `UP-TO-DATE`?
23. How does `SKIPPED` differ from `FROM-CACHE`?
24. What does `--rerun-tasks` help investigate?
25. Is a task running incrementally internally `UP-TO-DATE`?
26. Does `test FROM-CACHE` execute tests in the current job?
27. How does the dependency cache differ from the task output cache?
28. How does the configuration cache differ from the task output cache?
29. Why not cache publish/deploy?
30. What is the risk of an undeclared environment input?
31. Why do UTF-8 and fixed newlines support caching?
32. Does a cache hit automatically prove code has no CVEs?
33. What is remote cache poisoning?
34. When can a cache hit be slower than execution?
35. Which commands verify Java 17 independently of Gradle?

**Suggested answers:** (1) workspace outputs are valid; (2) outputs from local/remote cache; (3) no; (4) no restore occurred; (5) local cache exists; (6) no; (7) `--build-cache`; (8) `org.gradle.caching=true`; (9) no; (10) no; (11) cache entry still exists; (12) implementation/inputs/output property names; (13) compiler flags are inputs; (14) no; (15) `recipient`; (16) `greeting-template.txt`; (17) output is tracked/restored; (18) normalized path semantics; (19) new key; (20) yes if matching entry exists; (21) no outcome; (22) missing sources vs valid outputs; (23) conditional skip vs restore; (24) forcing action execution; (25) no; (26) no; (27) downloaded dependencies vs task outputs; (28) configuration graph vs outputs; (29) external side effects; (30) stale/incorrect cached outputs; (31) deterministic bytes; (32) no; (33) fake output from an untrusted writer; (34) high cache transfer cost; (35) `javac --release 17` and `java -cp`.

## 29. Checklist Before Trusting a Cache Hit

- [ ] Task is properly selected in the graph.
- [ ] `UP-TO-DATE` is not equated with `FROM-CACHE`.
- [ ] `NO-SOURCE`/`SKIPPED` are not interpreted as successful test runs.
- [ ] Build cache is enabled via appropriate flag or property.
- [ ] Cacheable task has complete inputs/outputs and clean validation.
- [ ] Output does not depend on undeclared clock/random/network/environment.
- [ ] Output resides in a directory owned by the task.
- [ ] Path normalization matches semantics.
- [ ] Java toolchain/compiler flags/classpath are tracked.
- [ ] Custom task has `@CacheableTask` only when truly deterministic.
- [ ] Caching is not arbitrarily applied to publish/deploy.
- [ ] Cached outputs do not contain secrets or policy-violating PII.
- [ ] Test tasks depending on external state are isolated or have caching disabled.
- [ ] Tested two consecutive runs with identical inputs for `UP-TO-DATE`.
- [ ] Tested `clean` followed by cache restore.
- [ ] Tested changing an input and reverting to the old input.
- [ ] `--rerun-tasks --no-build-cache` used to verify the action when needed.
- [ ] `clean`/rerun not used routinely without reason.
- [ ] Configuration cache and dependency cache are distinguished.
- [ ] Local cache retention and disk usage are managed.
- [ ] Remote cache uses TLS, auth, and least-privilege writers.
- [ ] Untrusted PRs/forks cannot poison trusted caches.
- [ ] Build artifacts/test reports are verified by bytes and counts.
- [ ] CI does not mask test failures due to caching/skipping.
- [ ] Performance measurements account for restore/store costs.
- [ ] Gradle Wrapper/JDK/plugin versions are compatible across environments.
- [ ] Cache correctness is verified on fresh/relocated workspaces.

## 30. Official Documentation

- [Gradle — Incremental Builds and Build Caching](https://docs.gradle.org/current/userguide/gradle_optimizations.html)
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html)
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html)
- [Gradle — Important Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html)
- [Gradle — Debugging Build Cache Misses](https://docs.gradle.org/current/userguide/build_cache_debugging.html)
- [Gradle — Understanding Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html)
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html)
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html)
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html)

**Conclusion:** **UP-TO-DATE** means Gradle **does not need to re-run because current outputs are still valid**. **FROM-CACHE** means Gradle **skips running actions by restoring outputs from the build cache**. The two mechanisms are distinct yet complementary: incremental up-to-date checks leverage results already present, while the build cache brings results from prior builds/workspaces to where they are needed. To use them correctly, declare complete task inputs/outputs, cache only deterministic work, use the right flags, remember that `clean` does not erase the cache, and inspect task outcomes and actual files instead of guessing from build speed.
