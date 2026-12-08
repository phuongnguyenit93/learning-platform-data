# Avoiding Absolute Paths, Side Effects, and Overlapping Outputs in Gradle File and Resource Processing

## 1. Objectives and Real-World Problems

A custom Gradle task can pass on a developer's machine yet fail on CI, miss the build cache after changing the checkout directory, or cause two tasks to overwrite or delete each other's outputs. Three closely related causes appear repeatedly:

1. **Hardcoded absolute paths:** code assumes every machine has `C:\Users\alice\project` or `/home/alice/work/app`; sometimes it even writes machine paths into artifacts.
2. **Undeclared side effects:** a build script writes files during the configuration phase, a task modifies sources, makes network calls, reads env/time, or writes files outside the outputs Gradle tracks.
3. **Overlapping outputs:** multiple tasks own the same file/directory, or one task claims an entire parent directory as output while another task declares a file inside it. Parallel execution, up-to-date checks, caching, and stale output cleanup can all break.

**Design principle:** *Every task should declare all its inputs, own a dedicated output area, never mutate inputs, and perform only declared side effects when the task executes.* Paths should come from Gradle's `layout`/property/provider APIs rather than machine-specific absolute locations. <u>Having an absolute file path at runtime is normal; hardcoding that location into build logic or baking it into artifacts unnecessarily is the problem.</u>

After this lesson, you will be able to:
- Use `layout.projectDirectory`, `layout.buildDirectory`, `RegularFileProperty`, `DirectoryProperty`, and `Provider` for inputs and outputs.
- Distinguish **relative, configurable** paths from **hardcoded absolute** paths, and distinguish portability from sandboxing/security requirements.
- Place file writes inside `@TaskAction`/task actions rather than writing while Gradle configures the build.
- Scope `@InputFile`, `@Input`, `@OutputFile`, or `@OutputDirectory` accurately and avoid hidden inputs.
- Spot bugs where two tasks write to the same destination, especially with `Copy`/`Sync`.
- Structure pipelines as **separate generation → separate staging/merging** and observe `UP-TO-DATE`, `FROM-CACHE`, and the configuration cache.
- Apply the same principles to `processResources`, artifacts, and multi-project builds.

**Context:** Examples use **Gradle Groovy DSL** (`build.gradle`). A complete hands-on lab uses Java APIs supported on JDK 17+, with exact code and expected results shown. `./gradlew` is for Linux/macOS; on Windows PowerShell, use `.\gradlew.bat`.

## 2. The Gradle Model to Understand Before Writing Files

Gradle does not merely execute tasks in the order they appear in `build.gradle`. It builds a **task graph**, resolves inputs/outputs, evaluates execution conditions and up-to-date/cache state, and then executes the actions of tasks that need to run.

~~~text
Project directory (version-controlled sources)
       |
       | declare inputs: @InputFile / @InputDirectory / @Input
       v
 Task A: generate       Task B: generate
       |                      |
       | separate output A    | separate output B
       v                      v
 build/generated/a       build/generated/b
       \                      /
        \   task-sourced     /
         \     inputs       /
          v                v
            Task C: stage
                  |
                  v
           build/staged/...
~~~

This clean model lets Gradle know which task produces each output and which task consumes it. If A and B both write into `build/staged`, or C edits a file inside `build/generated/a`, ownership boundaries break.

### 2.1. Three Concepts to Keep Separate

| Concept | Question to answer | Related state/capability |
| --- | --- | --- |
| **Correct task inputs/outputs** | Does Gradle know every piece of data affecting the output and exactly which task owns which file? | Correctness of up-to-date / build cache |
| **Portability (relocatability)** | Does moving the checkout to another machine/directory unnecessarily change logic or fingerprints? | Reuse across machines, CI, workspaces |
| **Reproducible outputs** | Do identical logical inputs produce identical outputs? | Reliable build caching, artifact verification |

A task using relative paths can still be **non-reproducible** if it writes `Instant.now()` or a random ID. Conversely, a task producing deterministic bytes that embeds the developer's home path into a report will fail to relocate cleanly across workspaces.

## 3. Avoid Hardcoded Absolute Paths: Use Gradle Layout and Providers

### 3.1. Hardcoded Paths vs. Project-Resolved Paths

**Discouraged**:

~~~groovy
tasks.register('copyConfiguration', Copy) {
    from 'C:/Users/alice/work/my-service/config'
    into '/home/alice/output/config'
}
~~~

Both paths are **intentionally bad examples**: they tie to a specific machine's directory layout and even mix operating systems. The script will fail on CI, colleagues' machines, or different checkouts.

**Recommended**:

~~~groovy
tasks.register('copyConfiguration', Copy) {
    from(layout.projectDirectory.dir('config'))
    into(layout.buildDirectory.dir('staged/config'))
}
~~~

- `layout.projectDirectory.dir('config')` locates the source relative to the **project being configured**, independent of machine absolute paths.
- `layout.buildDirectory.dir('staged/config')` returns a provider pointing inside the **configured build directory**.
- If the build directory changes, the task automatically uses the updated location from the provider instead of writing to a hardcoded `build/` path.
- `Copy` reads sources when the task executes per Gradle semantics, without calling `project.copy` during configuration.

**Note:** layout APIs still resolve to real paths on disk when copying/reading/writing. The goal is to **avoid pinning machine filesystem layouts** in build scripts and avoid leaking irrelevant absolute paths into artifact data.

### 3.2. Commonly Used APIs

| API | Result / Meaning | When to use |
| --- | --- | --- |
| `layout.projectDirectory` | `Directory` representing the current project's root directory | Referencing project-managed sources/configuration |
| `layout.projectDirectory.file('data/input.txt')` | Project-relative `RegularFile` | Selecting a stable input file |
| `layout.projectDirectory.dir('assets')` | Project-relative `Directory` | Selecting an input resource directory |
| `layout.buildDirectory` | `DirectoryProperty`, configurable output root | Base location for task outputs |
| `layout.buildDirectory.file('reports/result.txt')` | `Provider<RegularFile>` | Supplying a task's output file location |
| `layout.buildDirectory.dir('generated/resources')` | `Provider<Directory>` | Supplying an output directory location |
| `RegularFileProperty` | Typed task property for a single file | `@InputFile`/`@OutputFile` |
| `DirectoryProperty` | Typed task property for a single directory | `@InputDirectory`/`@OutputDirectory` |
| `ConfigurableFileCollection` | Configurable collection of input files | Tasks processing multiple files |
| `providers.gradleProperty('name')` | Provider reading a project property | Letting users/CI override parameters without editing scripts |

Example custom task with a configurable yet **non-hardcoded** path:

~~~groovy
def exportFolder = providers.gradleProperty('exportFolder')
    .orElse('exports/default')

tasks.register('copyAssets', Copy) {
    from(layout.projectDirectory.dir('assets'))
    into(layout.buildDirectory.dir(exportFolder.get()))
}
~~~

This snippet is **illustrative only** for a `build.gradle` with an `assets` folder. `.get()` resolves the provider when the task is configured. In large builds, keep values as `Provider`s as long as the API accepts them, avoiding eager resolution.

**Watch out with `exportFolder`:** If the value comes from an untrusted source, never blindly accept strings containing `..`, absolute paths, or sequences escaping the output root. Pass only validated parameters into `layout.buildDirectory.dir(...)`; this API does not replace a security sandbox.

### 3.3. Do Not Casually Use `new File('relative/path')`

~~~groovy
def input = new File('config/settings.properties')
~~~

`new File(...)` with a relative path uses the **JVM's working directory**, which is not guaranteed to match the directory containing a subproject's `build.gradle`. In multi-project builds, IDEs or CI may invoke Gradle from a different working directory.

To target the project being configured:

~~~groovy
def input = layout.projectDirectory.file('config/settings.properties')
~~~

When the task needs to access the actual data, use `input.asFile` (on `RegularFile`) or `fileProperty.get().asFile` inside the task action. **Never use `System.getProperty('user.dir')` to guess the project root.**

### 3.4. Subproject Outputs Must Stay Independent

In a multi-project build:

~~~text
root/
├── settings.gradle
├── app/build.gradle
└── core/build.gradle
~~~

Each subproject typically has its own `layout.buildDirectory`, such as `app/build` and `core/build`. Writing `:app`'s outputs under `:app`'s `layout.buildDirectory` establishes clear ownership, unlike having both `:app` and `:core` write to a global `root/build/generated.txt`.

If you genuinely need a combined artifact at the root, create **one dedicated root aggregator task** that consumes the subprojects' outputs; never let multiple subprojects write directly to the same shared file.

## 4. Input File Path Sensitivity: Which Parts of a Path Actually Matter?

Even when scripts use layout APIs, an input file's **fingerprint** depends on how you normalize its path.

In a custom task type:

~~~groovy
@InputFile
@PathSensitive(PathSensitivity.RELATIVE)
abstract RegularFileProperty getSourceFile()
~~~

Meaning: file contents are still snapshotted, while the path portion uses the relative path, avoiding tying cache keys across checkouts to differing absolute paths.

### 4.1. Values of `PathSensitivity`

| Value | Path portion included in fingerprint | When appropriate |
| --- | --- | --- |
| `ABSOLUTE` | Full absolute path | Output truly depends on absolute location (typically limits cross-machine reuse) |
| `RELATIVE` | Relative path inside the input root | Output depends on directory layout/filenames, not checkout root |
| `NAME_ONLY` | Only the final filename | Output needs basename, not directory depth |
| `NONE` | No path information in fingerprint | Output uses content only, ignoring even the filename |

**`NONE` does not mean ignoring file contents.** If file bytes change, Gradle still treats the input as changed.

A task generating a sitemap for `docs/api/start.md` and `docs/guide/start.md` requires **`RELATIVE`**, since both files share a basename while having different path structures. A task transforming the contents of **a single file** to Markdown without recording the source filename can use `NONE`.

**Serious trap:** Declaring `@PathSensitive(NONE)` while the action writes `sourceFile.get().asFile.absolutePath` into the report. Gradle may treat two checkouts as identical inputs even though their output bytes differ. Caching can then serve incorrect outputs. Fix the logic so it does not write absolute paths, or use path sensitivity matching the real dependency.

### 4.2. Relative Paths Do Not Equal Sandboxing

When accepting a filename from a user, joining paths like:

~~~groovy
def target = layout.buildDirectory.dir('reports')
    .get()
    .asFile
    .toPath()
    .resolve(userProvidedName)
    .normalize()
~~~

**is only an API illustration, not a complete security control.** `userProvidedName` is unvalidated; inputs such as `../../outside.txt` or absolute paths can escape `reports`. For untrusted input, reject absolute paths, invalid `..` segments, verify the normalized path remains within the output root, and account for symlinks and race conditions before writing. `Path.normalize()` alone does not resolve symlinks or enforce confinement.

In ordinary build scripts, the simplest rule is to use **fixed output names controlled by build logic** inside `layout.buildDirectory`.

## 5. Side Effects: File Writes, Network, Env, and State Mutations Outside the Task

**Side effects** here mean altering or reading state outside a task's declared inputs/outputs contract: editing sources, writing files outside declared outputs, modifying repositories, calling network APIs, updating databases, logging secrets, or mutating system properties.

Not all side effects are wrong: `Copy` naturally writes files, and `Publish` naturally uploads artifacts. What matters is **timing, control, and Gradle's ability to track results**.

### 5.1. Do Not Write Files Inside Configuration Blocks

**Wrong:**

~~~groovy
tasks.register('generateInfo') {
    def file = layout.buildDirectory.file('info.txt').get().asFile
    file.parentFile.mkdirs()
    file.text = 'generated too early'
}
~~~

This writes the file **when the task configuration closure runs** (at realization/configuration time), not during task execution. Even running `help` or having another plugin touch the task can trigger unintended side effects; lazy `tasks.register` makes that timing even harder to predict.

**Minimal fix:**

~~~groovy
def infoFile = layout.buildDirectory.file('info.txt')

tasks.register('generateInfo') {
    outputs.file(infoFile)

    doLast {
        File target = infoFile.get().asFile
        target.parentFile.mkdirs()
        target.setText('generated at execution time\n', 'UTF-8')
    }
}
~~~

`outputs.file` declares the output file and `doLast` writes only when the task executes. This snippet highlights phase separation; for long-term reuse, a **typed task** with `@OutputFile` and `@TaskAction` as in section 8 is usually better.

### 5.2. Do Not Modify Sources or Controlled Inputs Inside Artifact-Generating Tasks

**Wrong:**

~~~groovy
tasks.register('generateConfigUnsafe') {
    doLast {
        file('src/main/resources/config.properties').text = 'mode=prod'
    }
}
~~~

Problems:
- Sources in `src/main/resources` are normally tracked in VCS; the task leaves the repository "dirty".
- The Java plugin's `processResources` may have already read that file as an input in the same build; mutating it after snapshotting produces inconsistent outputs.
- The task declares no outputs, leaving file ownership unclear.
- `file(...)` is a `Project` API called inside a task action; accessing `Project` at execution time is incompatible with modern configuration caching.
- Parallel builds can hit race conditions if another task reads the resource concurrently.

**Right direction:** Generate the file into `layout.buildDirectory.file('generated/resources/config.properties')` from a task with declared outputs, then **wire that output** into resource consumption. Never write back into `src`.

### 5.3. Reading Hidden Inputs Can Poison the Cache

**Discouraged** for cacheable artifact-producing tasks:

~~~groovy
tasks.register('makeHeader') {
    doLast {
        println System.getenv('RELEASE_CHANNEL')
        println new Date()
    }
}
~~~

This example only prints logs and has no outputs, yet demonstrates two undeclared input sources. If you used `RELEASE_CHANNEL` and the current time to **generate a file** without declaring them as inputs, Gradle could reuse stale outputs even when those values change.

Use Providers to declare inputs explicitly:

~~~groovy
def channel = providers.environmentVariable('RELEASE_CHANNEL')
    .orElse('dev')

tasks.register('announceChannel') {
    inputs.property('channel', channel)

    doLast {
        println 'channel=' + channel.get()
    }
}
~~~

This snippet produces no artifacts; it illustrates `inputs.property`. For real outputs, add `@Input`/`@OutputFile` or full input/output DSL declarations. If a timestamp is genuinely required in an artifact, model time as an intentional input or do not mark the task cacheable; never pretend the output is deterministic.

### 5.4. Network and External Operations

Tasks making HTTP calls, writing to databases, pushing images, or publishing to servers differ from pure file-producing tasks:
- Results can depend on server responses, credentials, remote state, and time.
- Disk output caching does not model external side effects.
- Re-running or skipping tasks via cache can cause surprises if you hook publish/deploy into the `build` lifecycle.

Solution: use dedicated plugins/tasks, separate `build` from `publish`/`deploy`, enforce idempotency, and handle credentials and CI conditions properly. For downloading artifacts, prefer versioned/checksummed dependency resolution rather than ad-hoc `curl` calls during configuration.

### 5.5. Configuration Cache vs. Build Cache

- **Configuration cache:** saves build state after configuration so reconfiguration can be skipped when configuration inputs are unchanged.
- **Build cache:** stores **outputs of eligible task executions**, restoring them when input fingerprints match.

Avoiding file writes during configuration prevents side effects when configuration runs or is skipped. Avoiding accessing `Project`, `Settings`, or script objects from task actions is equally essential for the configuration cache; have typed tasks read **typed properties** and Gradle-injected services instead of calling `project.file(...)` inside actions.

**A build-cacheable task is not automatically configuration-cache compatible**, and vice versa. Verify each separately.

## 6. Overlapping Outputs: Technical Risks and Symptoms

**Overlapping outputs** occur when two tasks declare or write to intersecting filesystem regions.

### 6.1. Two Tasks Writing the Exact Same File

~~~groovy
def shared = layout.buildDirectory.file('reports/summary.txt')

tasks.register('makeA') {
    outputs.file(shared)
    doLast {
        shared.get().asFile.text = 'A'
    }
}

tasks.register('makeB') {
    outputs.file(shared)
    doLast {
        shared.get().asFile.text = 'B'
    }
}
~~~

This is an **intentionally bad example**: the same output file `reports/summary.txt` has two owners. If both enter the graph, the final content can be overwritten depending on execution order; `dependsOn` merely imposes an order rather than **resolving ownership**.

### 6.2. Two Tasks Sharing an Output Directory

~~~groovy
tasks.register('copyOne', Copy) {
    from(layout.projectDirectory.dir('assets/one'))
    into(layout.buildDirectory.dir('package'))
}

tasks.register('syncTwo', Sync) {
    from(layout.projectDirectory.dir('assets/two'))
    into(layout.buildDirectory.dir('package'))
}
~~~

This is also an **unsafe configuration**:
- Both tasks claim `build/package`.
- `Sync` synchronizes and **deletes files in the destination absent from its own sources**, so it can wipe files written by `copyOne`.
- If Gradle schedules the tasks in a different order, the final contents can vary. `--parallel` makes such races harder to diagnose.
- Gradle cannot tell which task owns which output, breaking stale output cleanup and caching.

### 6.3. Overlap Occurs Even When Paths Are Not Identical

For example:
- Task A declares `@OutputDirectory` = `build/reports`.
- Task B declares `@OutputFile` = `build/reports/quality/result.json`.
- Task C declares `@OutputDirectory` = `build/reports/quality`.

All three regions overlap in a **parent–child** relationship. Even if A only creates a single separate file in practice, declaring an overly broad output makes Gradle treat its ownership scope as wider than necessary.

**Very common mistake:** A task produces one file yet declares `build/` or `build/reports/` as its entire `@OutputDirectory`, while other tasks also write there. For a single output file, use **`@OutputFile` pointing directly to that file**, or give the task its own exclusive subdirectory.

### 6.4. Consequences Go Beyond Overwriting

Gradle's build cache documentation emphasizes that overlapping outputs obscure which task owns which output, prevent safe stale-output cleanup, and **automatically disable output caching for tasks with overlapping output directories**. Furthermore:
- Tasks may re-run because another task modified their output directory.
- Tasks may lose up-to-date status even when their own inputs haven't changed.
- Parallel tasks can write/delete in the same area simultaneously.
- A build that passes locally may still flake on CI.
- `clean` may temporarily mask symptoms without fixing the ownership contract.

Do not assert that **every** overlap always throws the exact same exception across all Gradle versions. Check `--info`, build scans if available, and output declarations to diagnose the conflict.

## 7. Designing Non-Overlapping Outputs

### 7.1. One Task — One File or One Exclusive Subdirectory

**Recommended:**

~~~text
build/
├── generated/
│   ├── api/
│   │   └── api.json             <-- owned by task generateApi
│   └── docs/
│       └── docs.json            <-- owned by task generateDocs
└── staged/
    └── bundle/                  <-- owned by task assembleBundle
        ├── api.json
        └── docs.json
~~~

Each generator task has its own isolated output. Another task **consumes** their outputs and writes to a separate staging area. No task mutates outputs claimed by another task.

### 7.2. Combining Outputs via a Dedicated Task

~~~groovy
def generateApi = tasks.named('generateApi')
def generateDocs = tasks.named('generateDocs')

tasks.register('stageBundle', Sync) {
    from(generateApi)
    from(generateDocs)
    into(layout.buildDirectory.dir('staged/bundle'))
}
~~~

This is a **pattern snippet** that runs only when the project already has `generateApi` and `generateDocs` declaring valid outputs. `from(TaskProvider)` reads producer outputs and lets Gradle infer task dependencies. `stageBundle`'s destination must **not sit inside** any producer-owned output directory.

**Watch for basename collisions:** If both producers generate `report.txt`, `Sync` can hit a path collision during staging. Give outputs distinct names or configure explicit paths/subdirectories/duplicate strategies; **duplicate strategies do not fix two producers sharing the same source output directory**.

### 7.3. `Copy` vs. `Sync`

| Task type | Behavior | Warning |
| --- | --- | --- |
| `Copy` | Copies files from sources to destination | If two tasks copy to the same destination, files can be overwritten; does not make a shared directory safe |
| `Sync` | Copies and deletes destination files absent from sources so destination matches sources | Use only for **an isolated directory owned completely by one task**; never sync into sources or another task's folder |
| `Delete` | Deletes specified files/directories | Must target the exact region to clean; never blindly delete sources or shared outputs |

When combining multiple sources, usually use **one** `Copy`/`Sync` task with multiple `from(...)` blocks rather than two competing tasks targeting one destination.

### 7.4. Never Declare Overly Broad Outputs "For Convenience"

**Discouraged:**

~~~groovy
outputs.dir(layout.buildDirectory)
~~~

This claims **the entire build directory** as one task's output, colliding with `classes`, `test-results`, `libs`, and many other tasks.

**Recommended:** If a task produces one file, declare `outputs.file(layout.buildDirectory.file('reports/custom.txt'))`. If it produces multiple files exclusively, declare a dedicated subdirectory such as `outputs.dir(layout.buildDirectory.dir('generated/custom'))`. The breadth of an output declaration must match what the task actually owns.

## 8. Complete Hands-On Lab: Two Safe Producers and One Aggregating `Sync` Task

This lab uses **Groovy DSL + Java 17 standard-library APIs**, with no external plugins or runtime libraries. We generate two text reports from a shared resource and then stage them into a common directory **owned by a single `Sync` task**.

### 8.1. Create the Structure

~~~text
resource-ownership-lab/
├── settings.gradle
├── build.gradle
├── data/
│   └── message.txt
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
~~~

If there is no Wrapper yet, use an installed Gradle to run `gradle wrapper` once, then keep the Wrapper files in version control. The build requires JDK 17+ to execute action code using `Files.readString`/`Files.writeString`.

**`settings.gradle`:**

~~~groovy
rootProject.name = 'resource-ownership-lab'
~~~

**`data/message.txt`** (UTF-8):

~~~text
Hello Gradle
~~~

### 8.2. `build.gradle` — Complete Script

~~~groovy
import java.nio.charset.StandardCharsets
import java.nio.file.Files

import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

plugins {
    id 'base'
}

abstract class RenderResource extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    abstract RegularFileProperty getSourceFile()

    @Input
    abstract Property<String> getLabel()

    @OutputFile
    abstract RegularFileProperty getDestinationFile()

    @TaskAction
    void render() {
        String sourceText = Files.readString(
            sourceFile.get().asFile.toPath(),
            StandardCharsets.UTF_8
        ).strip()

        String result = label.get() + ': ' + sourceText + '\n'
        def target = destinationFile.get().asFile.toPath()

        Files.createDirectories(target.getParent())
        Files.writeString(target, result, StandardCharsets.UTF_8)

        println 'created=' + target.getFileName()
    }
}

def alpha = tasks.register('reportAlpha', RenderResource) {
    group = 'documentation'
    description = 'Generate Alpha report in its own directory'

    sourceFile.set(layout.projectDirectory.file('data/message.txt'))
    label.set('alpha')
    destinationFile.set(
        layout.buildDirectory.file('generated/alpha/report-alpha.txt')
    )
}

def beta = tasks.register('reportBeta', RenderResource) {
    group = 'documentation'
    description = 'Generate Beta report in its own directory'

    sourceFile.set(layout.projectDirectory.file('data/message.txt'))
    label.set('beta')
    destinationFile.set(
        layout.buildDirectory.file('generated/beta/report-beta.txt')
    )
}

def staging = tasks.register('stageReports', Sync) {
    group = 'distribution'
    description = 'Collect results into a dedicated staging directory'

    from(alpha)
    from(beta)
    into(layout.buildDirectory.dir('staged/reports'))
}

tasks.named('assemble') {
    dependsOn staging
}
~~~

### 8.3. Analyzing the Task Contract

- `RenderResource` is a **typed custom task** with a `@TaskAction` method, never writing files while Gradle configures the build.
- `@InputFile` declares the `data/message.txt` source; `@PathSensitive(NONE)` is appropriate here because the output uses only the **source contents**, not the file's name or path.
- `@Input` on `label`: Alpha and Beta share the same source yet produce different outputs because `label` differs, so Gradle must track it.
- `@OutputFile` pinpoints each producer's output rather than claiming all of `build/` or a shared `staged/`.
- The two destinations are separate: `build/generated/alpha/report-alpha.txt` and `build/generated/beta/report-beta.txt`.
- `Sync` reads `from(alpha)`/`from(beta)`, consuming Gradle-managed **task outputs**. The staging task is the **sole owner** of `build/staged/reports`.
- `assemble` is a lifecycle task; wiring it to `stageReports` ensures running `assemble` also populates staging.
- Output uses explicit UTF-8 and LF line endings. It never reads usernames, absolute paths, timestamps, env vars, or hidden data.

**Subtle detail:** `RenderResource` is **not annotated with `@CacheableTask`**, so it is not promised to restore from the build cache; even so, proper input/output declarations enable Gradle up-to-date checks. Opt into caching only after verifying the task meets caching contracts, has no hidden dependencies, and yields truly reproducible outputs.

### 8.4. Running and Inspecting

~~~bash
./gradlew tasks --all
./gradlew assemble --dry-run
./gradlew clean assemble --quiet
~~~

On a run where **task actions actually execute** (not yet up-to-date), the producers print two lines:

~~~text
created=report-alpha.txt
created=report-beta.txt
~~~

**The order of those two lines is not guaranteed**: Alpha and Beta are two independent producer branches, so Gradle may run them in either order. `Sync` prints no extra lines in this example. `--quiet` suppresses Gradle logs while still showing task `println` output.

Expected files:

| File | UTF-8 text content |
| --- | --- |
| `build/generated/alpha/report-alpha.txt` | `alpha: Hello Gradle` + LF |
| `build/generated/beta/report-beta.txt` | `beta: Hello Gradle` + LF |
| `build/staged/reports/report-alpha.txt` | Copy of Alpha |
| `build/staged/reports/report-beta.txt` | Copy of Beta |

Opened in a text editor, you see:

**`report-alpha.txt`**

~~~text
alpha: Hello Gradle
~~~

**`report-beta.txt`**

~~~text
beta: Hello Gradle
~~~

Neither producer writes a shared `report.txt`, and staging never writes back into the producers' output paths.

### 8.5. Verifying Incremental Behavior

~~~bash
./gradlew assemble --info
./gradlew reportAlpha --info
./gradlew reportBeta --info
~~~

If sources, labels, outputs, and other conditions have not changed, producers can report `UP-TO-DATE`. `Sync` can also report up-to-date when its sources/destination are unchanged. **Do not treat the absence of re-printed `created=...` lines as an error.**

Update `data/message.txt` to:

~~~text
Hello from Gradle
~~~

Then run `./gradlew assemble`. Because `sourceFile` is declared as an input, both producers update (or obtain corresponding results). The staging task picks up the new outputs via its dependencies and updates copies at the destination.

### 8.6. Testing Stray Files in Staging

After a build, create an extra file **`build/staged/reports/old.txt`**, then run:

~~~bash
./gradlew stageReports
~~~

`Sync` ensures the destination mirrors the source set. Because `old.txt` **is not part of the outputs supplied by alpha/beta**, it is deleted during synchronization. This is `Sync`'s intended behavior and the reason never to point `Sync` at a folder holding outputs owned by other tasks.

To test **without risking important data**, create `old.txt` strictly inside the lab's build/staging folder. Never use a source directory or home folder as a `Sync` destination.

## 9. Java Resources: Coordinating with `processResources`

In a typical Java project:

~~~text
src/main/resources/
└── app.properties

build/resources/main/
└── app.properties
~~~

The Java plugin creates `processResources` to pull resources from source sets and write outputs under the build directory. **Avoid** writing a second custom task that writes directly to `build/resources/main/app.properties`, because `processResources` owns that output region.

### 9.1. Adding Resources to Processing Properly

If a project has an extra `extra-resources` folder, the following can be **added to a `build.gradle` with the Java plugin**:

~~~groovy
plugins {
    id 'java'
}

tasks.named('processResources', Copy) {
    from(layout.projectDirectory.dir('extra-resources'))
}
~~~

This **example script** applies the Java plugin and then configures `processResources`—**the exact task that owns the destination**. You do not create a competing task to copy into `build/resources/main`.

Note: if `extra-resources` has a resource path matching one in `src/main/resources`, decide deliberately how to handle duplicates; Gradle may error on duplicates depending on configuration. Never blindly set `duplicatesStrategy = INCLUDE` to mask two configs generating the same resource.

### 9.2. When Resources Must Be Generated Programmatically

Correct architecture:

~~~text
generateResources (output: build/generated/resources/main)
          |
          v
processResources (input: generated resource directory + src/main/resources)
          |
          v
build/resources/main   (output managed by processResources)
~~~

Create a `GenerateResources` task with its own `@OutputDirectory DirectoryProperty`; then **wire the `TaskProvider` output** into `processResources`'s sources/`CopySpec` or source set via Gradle APIs, rather than writing directly into `src/main/resources` or `build/resources/main`.

**Wiring snippet only**, assuming `generateResources` is already registered with a properly declared output directory:

~~~groovy
tasks.named('processResources', Copy) {
    from(tasks.named('generateResources'))
}
~~~

`from(TaskProvider)` lets Gradle determine the producer's outputs and task dependencies. For generators producing multiple output types or complex `CopySpec` layouts, verify actual task outputs, relative paths, duplicates, and final contents. Never use `doLast` to mutate `processResources` outputs after that task finishes.

### 9.3. Generating Java Sources Follows the Same Rule

If a task generates Java code, never write into `src/main/java`. Generate sources under `build/generated/sources/...` with an isolated `@OutputDirectory`, and wire the `TaskProvider` into `sourceSets.main.java.srcDir(...)` using the appropriate API. `compileJava` needs the producer dependency and the generated source directory.

**Rule of thumb:** "Generated sources/resources" are outputs of the generator, which then **become inputs to the compiler/resource processor**; they are not files arbitrarily patched afterward by another task.

## 10. Tricky Scenarios in Multi-Project Builds and CI

### 10.1. Root and Subprojects Writing to the Same File

**Wrong:**

~~~groovy
// Across multiple subprojects, all pick the exact same absolute output:
def shared = rootProject.layout.buildDirectory.file('reports/report.txt')
~~~

If each subproject registers a task writing to `shared`, their outputs overlap. Subproject ordering or selection can vary between local and CI builds.

**Right direction:** Each subproject writes to its own `layout.buildDirectory.file('reports/module-report.txt')`, and a single **root aggregator task** takes each project's `TaskProvider`/output as inputs and writes to its own root output, such as `root/build/aggregated-reports`.

### 10.2. Two Tasks with Different Names Can Still Overlap

`:app:generateA` and `:core:generateB` have different task paths, yet if both write to `/tmp/reports/output.json` or a shared folder, they still collide. Gradle does not guarantee that distinct task paths mean distinct filesystem outputs.

### 10.3. CI Checkouts with Different Root Paths

A local machine checks out under `/home/dev/project`, while CI checks out under `/agent/_work/123/project`. Tasks using `layout.projectDirectory.file('config/input.txt')` usually require no script edits when the root moves. Still:

- If actions print absolute paths into artifacts, outputs diverge.
- If fingerprints include absolute paths, cache reuse across checkouts drops.
- If external tools read environment variables or JDK versions affecting output, declare those factors or use stable toolchains/tool versions.
- If a directory outside the project is used as an input, treat it as a **real external dependency**, never assuming every CI agent matches your machine.

### 10.4. Symlinks and Cross-OS Filesystem Differences

Portability is more than replacing `\` with `/`. Symlinks, case-sensitive vs. case-insensitive filesystems, permissions, line endings, and directory traversal order can all differ. For tasks producing file lists, **sort by stable relative path**; for text outputs, use explicit encoding and line endings where format allows. If outputs depend on symlink targets or file permissions, verify and declare the appropriate behavior.

### 10.5. Parallel Execution in Gradle

~~~bash
./gradlew assemble --parallel --info
~~~

This command does not "cause" overlap bugs—it exposes latent races when independent tasks write to the same location. **Never "fix" this by disabling `--parallel`** while output ownership stays broken. Ordering via `mustRunAfter` or `dependsOn` enforces an order yet **does not make two tasks sharing an output safe owners**. Fixing ownership is the foundational solution.

## 11. Reading Task Statuses for Diagnosis

| Status | Accurate interpretation |
| --- | --- |
| `UP-TO-DATE` | Gradle determined declared inputs/outputs are unchanged and can skip the action |
| `FROM-CACHE` | Output restored from a matching build cache entry; action skipped |
| `NO-SOURCE` | No eligible source inputs for a source-based task |
| `SKIPPED` | Task skipped due to conditions, path rules, or `--dry-run` |
| `FAILED` | A task failed; inspect the cause and task path |
| `BUILD SUCCESSFUL` | Requested task graph completed; does not prove all outputs are isolated or cached |

Diagnostic commands:

~~~bash
./gradlew tasks --all
./gradlew assemble --dry-run
./gradlew assemble --info
./gradlew clean assemble --info
./gradlew assemble --build-cache --info
./gradlew assemble --configuration-cache
~~~

**How to interpret:**
1. `--dry-run` inspects the task graph **without** executing file-writing actions.
2. `--info` reveals why tasks ran or were skipped, along with inputs/outputs and cache status at Gradle's info level.
3. `clean` removes project outputs (per configuration), **not** fixing overlaps or missing inputs.
4. `--build-cache` enables output caching, without guaranteeing every task is cacheable. `Copy`/`Sync` are I/O operations that rarely benefit from build caching and are not cacheable by default.
5. `--configuration-cache` tests configuration-state reuse, separate from task output caching.

Specifically, if a task logs `NOT-CACHEABLE`/`Caching disabled` or never shows `FROM-CACHE`, check the task type, input/output declarations, and **overlaps** before blaming or clearing the cache.

## 12. Pre-CI Checklist for Custom Tasks

### A. Paths

- [ ] No hardcoded home directories, CI workspace paths, drive letters, or absolute checkout paths unless genuinely required by business logic.
- [ ] Inputs supplied via `layout.projectDirectory` or typed properties; outputs via `layout.buildDirectory`.
- [ ] Avoided using the JVM working directory (`new File('...')`, `user.dir`) to infer project/subproject roots.
- [ ] Input files have `@PathSensitive` matching how paths affect output; never `NONE` when output depends on filename/path.
- [ ] User-provided filenames are validated; `..` and absolute paths cannot escape the output root unexpectedly.

### B. Side Effects

- [ ] No file writes, network calls, VCS/source edits, or external mutations inside configuration blocks.
- [ ] Task actions use typed properties and avoid accessing `Project` in ways incompatible with the configuration cache.
- [ ] All files, values, env vars, and tool versions affecting outputs are declared as inputs.
- [ ] Produced files are properly declared as outputs and placed under the build directory or another safely configured area.
- [ ] No direct writes into `src/main/resources`, `src/main/java`, or outputs owned by another plugin.
- [ ] Publish/deploy tasks keep clean boundaries and are not hidden side effects inside `build`.

### C. Ownership and Reuse

- [ ] Each output file has **one owning task**; no two tasks share a destination.
- [ ] If using `@OutputDirectory`, that directory is narrow and exclusive.
- [ ] No output directory is a parent of another task's output.
- [ ] `Sync` operates only on destinations **completely owned by that task**.
- [ ] Producer → consumer connections use `TaskProvider`/output providers so Gradle infers dependencies.
- [ ] Multi-project builds do not write to a shared global root report; use a dedicated aggregator if needed.
- [ ] Run twice to verify up-to-date behavior; test across different checkouts/caches when verifying relocatability.

## 13. Exercises with Answers

### Exercise 1. Hardcoded Path

A task has `from('/home/alice/project/assets')` and `into('C:/dist')`. Why is this not portable?

**Answer:** It depends on the directories/OSes of two specific machines. Use `layout.projectDirectory.dir('assets')` and `layout.buildDirectory.dir('dist')`, or explicitly configurable output properties.

### Exercise 2. Which Task Owns the Output?

Task A declares `@OutputDirectory` as `build/reports`, while Task B declares `@OutputFile` as `build/reports/check.json`. Do their outputs overlap?

**Answer:** Yes, because `check.json` resides inside the output directory claimed by A. Narrow A to its own subdirectory or declare exact output files; never let two regions intersect.

### Exercise 3. Can `Sync` Delete Files Unexpectedly?

Task `prepareA` creates `build/stage/a.txt`; task `prepareB` uses `Sync` from a source containing only `b.txt` into `build/stage`. Can `a.txt` be lost?

**Answer:** Yes. `Sync` deletes destination files not in its source set. Fix by giving both producers separate outputs, and adding a third `Sync` task that aggregates both into an exclusive destination.

### Exercise 4. Configuration Time vs. Execution Time?

~~~groovy
tasks.register('makeMarker') {
    file('build/marker.txt').text = 'MARKER'
}
~~~

When does the file-writing code execute?

**Answer:** When `makeMarker`'s configuration closure runs (when the task is realized/configured), **not** as an action when the task executes. Move the logic into `@TaskAction` or `doLast` and declare the output.

### Exercise 5. Hidden Environment Variable

A task builds an artifact using `System.getenv('REPORT_MODE')` without declaring an input. What can go wrong?

**Answer:** Changing `REPORT_MODE` may not change the task's fingerprint, causing stale outputs to be reused. Wire `providers.environmentVariable('REPORT_MODE')` into an `@Input` task property.

### Exercise 6. `PathSensitivity`

A task builds a sitemap containing links `guide/start.md` and `api/start.md`. Is `@PathSensitive(NONE)` appropriate?

**Answer:** No, when names/paths appear in the output. Use `RELATIVE` and emit stable logical paths, avoiding absolute checkout paths.

### Exercise 7. In What Order Do Two Producer Tasks Run?

In the hands-on lab, `reportAlpha` and `reportBeta` do not depend on each other. Will `./gradlew stageReports` always print Alpha then Beta?

**Answer:** There is no direct ordering constraint between the two producers. It is only guaranteed that both finish (or valid outputs are reused) before `stageReports` aggregates them. Never write tests relying on log order between two independent tasks.

### Exercise 8. Java Resources

You want to generate `config.properties` from the project version. Should you write directly to `src/main/resources` or `build/resources/main`?

**Answer:** Neither. Generate into a dedicated output directory under `build/generated/resources/...`, declare `@OutputDirectory`/`@OutputFile`, and wire the producer task into `processResources` or the source set so the generated output is consumed properly.

### Exercise 9. Cache Miss Despite Identical Files

Local checkout `/users/dev/app` and CI checkout `/workspace/ci/app` have identical sources. A task receives byte-identical inputs yet produces different fingerprints or outputs. What should you investigate?

**Answer:** Absolute paths in input normalization or outputs, tool/JDK versions, env vars, timestamps, file ordering, encoding, output declarations, and shared build cache state. Do not blindly apply `@PathSensitive(NONE)` if the task genuinely depends on paths.

### Exercise 10. Outputs Unchanged Yet Task Keeps Re-Running

Task A declares `outputs.dir(layout.buildDirectory)`, while many other tasks write under `build/`. Why does A keep re-running?

**Answer:** A claims ownership of the entire build directory, so changes written by other tasks invalidate A's up-to-date state. Narrow the output declaration to the exact file or subdirectory A actually creates.

**Completion criteria:** You can explain "where inputs/outputs live, who owns them, when actions run, which inputs are snapshotted, and why caching hits or misses", and refactor a two-task shared-output setup into independent producers feeding a single staging consumer task.

## 14. Official References

- [Gradle — Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): Project Layout, `Copy`, `Sync`, file collections, and paths in build scripts.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): giving each task dedicated output files/directories and avoiding overlaps.
- [Gradle — Build Cache: Important Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): overlapping outputs, cache correctness, output reuse.
- [Gradle — Common Caching Problems](https://docs.gradle.org/current/userguide/common_caching_problems.html): side effects, volatile/undeclared inputs, overlapping outputs, tasks configuring other tasks.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_builds.html): declaring inputs/outputs and wiring dependencies via `TaskProvider`.
- [Gradle — Task Output Caching](https://docs.gradle.org/current/userguide/build_cache.html): cacheability conditions and build cache boundaries.
- [Gradle — Writing Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): custom task types, typed properties, `@TaskAction`.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): avoiding `Project` access in task actions and configuration side effects.