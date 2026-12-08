# Inspecting Compilation Outputs and Detecting Stale Files

A Java project may compile successfully yet the final artifact still contains classes or resources that no longer belong to the current source code. For example, a class deleted from `src/main/java` still appears in the JAR; an old configuration file lingers in the resources directory; or the pipeline accidentally packages outputs from a previous build. These files are commonly called **stale outputs**.

To detect and handle them properly, you need to understand where Gradle writes compilation results, which task owns each output directory, how Gradle decides whether to re-run tasks, and how to inspect artifact contents. Do not rely solely on seeing `BUILD SUCCESSFUL`: that line indicates the requested tasks completed according to their state, but it does not by itself prove every file in the package matches the current sources.

## 1. Where Do Compilation Outputs Live?

When using the Java Plugin, Gradle places most generated outputs inside each project's `build/` directory. A common structure:

```text
project/
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── build/
    ├── classes/
    │   └── java/
    │       ├── main/
    │       └── test/
    ├── resources/
    │   ├── main/
    │   └── test/
    ├── generated/
    │   └── sources/
    │       └── annotationProcessor/
    │           └── java/
    │               ├── main/
    │               └── test/
    ├── libs/
    │   └── project-1.0.0.jar
    └── reports/
```

Common locations:

| Output | Task typically creating it | Common default location |
|---|---|---|
| Classes for `main` source set | `compileJava` | `build/classes/java/main` |
| Classes for `test` source set | `compileTestJava` | `build/classes/java/test` |
| Processed main resources | `processResources` | `build/resources/main` |
| Processed test resources | `processTestResources` | `build/resources/test` |
| Generated sources from annotation processors | `compileJava` or corresponding compile task | Under `build/generated/sources/annotationProcessor/` |
| Main JAR | `jar` | `build/libs/` |
| Test reports | `test` | `build/reports/tests/test/` |

Paths may vary depending on Gradle version, plugins, source sets, and project configuration. Do not treat these paths as fixed if the build script customizes outputs. When investigating, inspect task configuration and the project's actual outputs.

### Outputs in Multi-Project Builds

Each subproject typically has its own `build/` directory:

```text
workspace/
├── settings.gradle
├── app/
│   └── build/
│       ├── classes/
│       └── libs/
└── core/
    └── build/
        ├── classes/
        └── libs/
```

The `./gradlew clean` command normally runs the `clean` task across participating projects in the build. When inspecting only one module, run tasks by full path, for example:

```bash
./gradlew :app:clean :app:build
```

Remember that `:core`'s outputs may be consumed by `:app` through a project dependency. When inspecting an application's artifact, also check dependent modules' outputs if there are signs of stale versions or old classes being pulled in.

## 2. Distinguishing Sources, Generated Sources, and Build Outputs

These three file categories have different lifecycles:

- **Developer-maintained sources:** reside in `src/main/java`, `src/test/java`, or declared source directories. These are build inputs and are usually tracked in version control.
- **Generated sources:** produced by tasks or annotation processors during the build, usually residing under `build/generated/`. These are intermediate outputs that can be regenerated.
- **Compiled outputs:** class files, processed resources, JARs, or reports inside `build/`. These are also reproducible outputs generated from sources and configuration.

For example:

```text
src/main/java/com/example/OldReport.java
    │
    └── compileJava
          └── build/classes/java/main/com/example/OldReport.class
```

If a developer deletes `OldReport.java`, the old class file is no longer expected in the new output. If the class remains and enters the JAR, the application may inadvertently contain code removed from sources.

Do not edit `.class` files in `build/classes` or generated sources directly to work around bugs. They will be regenerated on the next build and can mask the real root cause.

## 3. How Do Stale Outputs Form?

A stale file can remain for several reasons:

1. A task copies files into an output directory without removing files no longer present in sources.
2. A custom task produces outputs without complete input/output declarations or without cleaning old outputs when inputs are removed.
3. Two tasks write into the same directory, leaving the earlier task's outputs behind after the later task runs.
4. The build script changes an output directory, yet the old directory remains and a packaging task still reads from it.
5. A pipeline reuses a workspace or artifact staging directory without cleaning the proper scope.
6. A fat JAR, shaded JAR, or container image is built from a directory containing old outputs.
7. An artifact from a previous build run is uploaded or deployed by mistake.
8. A task is skipped conditionally while the pipeline still consumes old outputs from a previous run.

Not every old output is a bug. A task may legitimately be `UP-TO-DATE` or `FROM-CACHE` because Gradle determined its outputs are still valid for the current inputs. Problems arise when outputs no longer reflect current inputs yet continue to be used in later steps.

## 4. How Gradle Manages Outputs and Incremental Compilation

Gradle tracks declared task inputs and outputs. If inputs have not changed and outputs remain valid, the task can be marked `UP-TO-DATE`. If outputs are fetched from the build cache, the task can display `FROM-CACHE`. If inputs change, the task normally needs to re-run.

With the Java Plugin, `JavaCompile` supports incremental compilation. Gradle and the compiler can recompile only the needed subset of sources rather than recompiling the whole project. Tracking deleted sources is also part of managing incremental compile outputs: class outputs corresponding to no-longer-existing sources must be removed from managed results.

However, do not extrapolate that behavior to every task. Copy tasks, custom tasks, generators, and custom scripts have their own behavior. A copy task does not necessarily delete files already in the destination simply because the corresponding source file disappeared.

### Task Status Does Not Mean Contents Were Verified

| Status | Meaning | What to do when investigating stale outputs? |
|---|---|---|
| Task executed successfully | Task action completed | Check whether outputs have the expected contents |
| `UP-TO-DATE` | Gradle determined tracked inputs/outputs do not need re-running | Confirm inputs/outputs are fully declared with no hidden inputs |
| `FROM-CACHE` | Outputs restored from build cache | Verify the task is cacheable and input keys capture all relevant data |
| `NO-SOURCE` | No matching sources for the task to process | Check whether another task is using old outputs |
| `SKIPPED` | Task skipped due to condition or configuration | Check whether downstream steps consume old outputs |
| `FAILED` | Task failed | Do not treat partial outputs as valid artifacts |

`BUILD SUCCESSFUL` can appear while some tasks are `UP-TO-DATE` or `FROM-CACHE`; this is normal behavior. Understand why outputs were considered valid instead of forcing every task to re-run in every build.

## 5. Source Deleted Yet Class File Remains: How to Investigate

Suppose a project previously had:

```text
src/main/java/com/example/LegacyExporter.java
```

After refactoring, the source file was deleted. Yet inside the new JAR there is still:

```text
com/example/LegacyExporter.class
```

Trace the path of the class:

1. Check source directories and source sets to verify whether another copy of `LegacyExporter.java` remains.
2. Check which output directory `compileJava` writes to.
3. Check whether any custom task copies class files or regenerates that class.
4. Check which source set outputs `jar` pulls its contents from.
5. Check whether an old output directory is additionally passed to `jar.from(...)`.
6. Check whether the final JAR was actually created in this build run rather than left over from an earlier run.

You can inspect compile outputs:

```bash
find build/classes/java/main -type f
```

On PowerShell:

```powershell
Get-ChildItem -LiteralPath 'build/classes/java/main' -Recurse -File |
    Select-Object -ExpandProperty FullName
```

Search for the class name in the JAR:

```bash
jar tf build/libs/application.jar | grep 'LegacyExporter'
```

PowerShell can use:

```powershell
jar tf build/libs/application.jar | Select-String 'LegacyExporter'
```

If the class disappeared from `build/classes/java/main` yet remains inside the JAR, the issue may lie in packaging configuration or a different JAR artifact. If the class remains in compile outputs, inspect the compile task, source sets, and tasks writing to that output directory.

### When Should You Run clean?

Once stale leftover outputs are identified and you need to regenerate all managed outputs in the build directory, run:

```bash
./gradlew clean build
```

Or clean only a specific module:

```bash
./gradlew :app:clean :app:build
```

`clean` deletes the corresponding project's build directory and the build recreates outputs. If the stale class disappears after clean, that proves earlier outputs had an issue, though it does not yet identify the root cause. Continue checking which task left the file behind, whether outputs are shared, or whether tasks are properly declared.

If the class still appears after clean, it is likely being recreated from another source, generated source, dependency, or custom packaging task. In that case, running clean repeatedly will not solve the problem.

## 6. Stale Resources and the Difference Between `Copy` and `Sync`

Resources can linger differently from class files. For example, sources have:

```text
src/main/resources/
├── application.yml
└── templates/report.html
```

Later `templates/report.html` is deleted. If a copy task simply copies currently existing files into the destination without syncing the destination, the deleted file can remain in the output directory.

Gradle has two key task types:

- `Copy`: copies files matching a source specification into a destination; its general purpose is not to mirror the source by deleting all extraneous files.
- `Sync`: synchronizes the destination with the declared file set; extraneous files in the destination can be removed.

Copy task example:

```groovy
tasks.register('copyConfig', Copy) {
    from('src/main/config')
    into(layout.buildDirectory.dir('staging/config'))
}
```

If a source file is deleted, do not assume `Copy` will delete the older copy already sitting in `build/staging/config`.

If the goal is a staging directory containing strictly the current source file set, `Sync` can be used:

```groovy
tasks.register('syncConfig', Sync) {
    from('src/main/config')
    into(layout.buildDirectory.dir('staging/config'))
}
```

`Sync` fits a staging directory owned exclusively by that task. Do not use it on directories containing user files or outputs from other tasks, because files outside the declared source set may be deleted.

The Java Plugin's `processResources` task is copy-based. When confirming whether a deleted resource remains in outputs, inspect `build/resources/main` after the task runs. If a custom pipeline needs a destination fully synchronized, consider `Sync` with its own output directory and explicit output declarations.

## 7. Inspecting `processResources` Task Outputs

Example source resources:

```text
src/main/resources/
├── application.yml
├── logback.xml
└── messages.properties
```

Typical outputs:

```text
build/resources/main/
├── application.yml
├── logback.xml
└── messages.properties
```

If an old resource remains, check:

- Is there a file with the same name in another resource directory of the source set?
- Does the source set declare an extra `resources.srcDir(...)`?
- Is there a custom copy task writing into `build/resources/main`?
- Is there a filtering or rename rule producing the file under another name?
- Does a packaging task also read an old directory outside `processResources` outputs?

Inspect source set configuration:

```groovy
sourceSets {
    main {
        resources {
            srcDirs = ['src/main/resources', 'src/shared/resources']
        }
    }
}
```

When multiple resource roots exist, a file may come from a directory the investigator overlooked. Do not conclude a file is stale merely because it is absent from the first directory.

## 8. Inspecting the JAR and Final Artifact Contents

Correct compile outputs are not enough; verify the archive was built from the right outputs.

List JAR contents:

```bash
jar tf build/libs/application-1.0.0.jar
```

Filter specific classes/resources:

```bash
jar tf build/libs/application-1.0.0.jar | grep -E 'LegacyExporter|application.yml|report.html'
```

On PowerShell:

```powershell
jar tf build/libs/application-1.0.0.jar |
    Select-String 'LegacyExporter|application.yml|report.html'
```

Inspect class info inside the JAR:

```bash
javap -classpath build/libs/application-1.0.0.jar -public com.example.LegacyExporter
```

If the class sits inside a nested JAR of an executable archive, `javap` needs a classpath pointing to the JAR containing the class or the nested artifact extracted to a temporary location for inspection.

### Inspecting Manifest and Version

A JAR can contain a manifest:

```bash
unzip -p build/libs/application-1.0.0.jar META-INF/MANIFEST.MF
```

Or use the `jar` tool to extract the manifest. Check `Implementation-Version`, `Main-Class`, and metadata if configured by the build. The manifest is only metadata; it does not prove all archive contents are valid. Inspect the entry list and critical classes/resources as well.

### Comparing Artifacts Across Builds

To determine whether a pipeline accidentally used an old artifact, record:

- Artifact path.
- Size and creation timestamp.
- Version/commit metadata embedded in the artifact.
- File checksum.
- The build invocation that produced the artifact.

Example generating SHA-256:

```bash
sha256sum build/libs/application-1.0.0.jar
```

PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath 'build/libs/application-1.0.0.jar'
```

Checksums confirm whether two files have identical byte contents. They do not by themselves prove a file is correct; compare against an artifact built and verified from a trusted source.

## 9. Stale Outputs in Generated Sources and Annotation Processing

Annotation processors and code generators can also leave outputs behind. For example, a processor generates:

```text
build/generated/sources/annotationProcessor/java/main/
└── com/example/CustomerMapperImpl.java
```

If the annotation or input source is removed, the corresponding generated output must be properly managed by the task/compiler. A processor lacking incremental processing support, or a custom generator without accurate input/output tracking, can cause wider rebuilds or leave unwanted files behind.

When suspecting stale generated sources:

1. Check the task's actual generated source directory.
2. Identify which task/processor owns that directory.
3. Check the annotation processor path and source sets.
4. Check incremental processing metadata if the processor supports Gradle incremental annotation processing.
5. Run `clean` to regenerate outputs if needed to determine whether the file is a leftover from an earlier build.
6. If the file is regenerated after clean, find the source or processor rule still creating it.

Do not hand-edit generated sources and do not put generated sources in `src/main/java`. A custom generator should write into its own output directory, declare inputs/outputs, and have clear behavior for deleted sources.

## 10. Declaring Outputs Properly for Custom Tasks

Gradle can only manage outputs reliably when a task describes where it writes results. Example of a task generating a report file:

```groovy
abstract class GenerateReport extends DefaultTask {
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getInputFiles()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void generate() {
        File output = reportFile.get().asFile
        output.parentFile.mkdirs()
        output.text = inputFiles.files
            .sort { it.path }
            .collect { it.name }
            .join(System.lineSeparator())
    }
}

tasks.register('generateReport', GenerateReport) {
    inputFiles.from(fileTree('src/main/java') {
        include '**/*.java'
    })
    reportFile.set(layout.buildDirectory.file('reports/source-list.txt'))
}
```

In this example:

- `@InputFiles` describes the file set affecting the result.
- `@OutputFile` describes the file created by the task.
- `@TaskAction` performs the work.
- Output lives inside `build/`, where it can be regenerated.

If the task additionally reads a config file or project property without declaring it, Gradle may not recognize that the output needs updating. If a task produces multiple files in a directory, use `@OutputDirectory` and ensure the task accurately manages its output set.

### Do Not Let Multiple Tasks Write to a Shared Output Directory

Problem-prone design example:

```groovy
tasks.register('generateApi') {
    outputs.dir(layout.buildDirectory.dir('generated/shared'))
    doLast {
        // Write API sources to generated/shared
    }
}

tasks.register('generateModel') {
    outputs.dir(layout.buildDirectory.dir('generated/shared'))
    doLast {
        // Write model sources to the same generated/shared
    }
}
```

Two tasks share ownership of one output directory. This makes it hard for Gradle to determine which task created which file, can cause conflicts during parallel execution, makes caching unreliable, and prevents stale files from being cleaned properly.

Separate outputs instead:

```groovy
tasks.register('generateApi') {
    outputs.dir(layout.buildDirectory.dir('generated/api'))
}

tasks.register('generateModel') {
    outputs.dir(layout.buildDirectory.dir('generated/model'))
}
```

If an aggregating task needs both, declare its inputs from the outputs of both respective tasks. Each task should own its own output and never delete another task's data.

## 11. `clean`, `--rerun-tasks`, and `--refresh-dependencies` Differ

These three commands/options are often confused, yet their effects differ:

| Command/option | Primary effect | Does it delete old build outputs? |
|---|---|---|
| `clean` | Deletes build directories managed by the clean task | Yes, for the cleaned project's build directory |
| `--rerun-tasks` | Forces tasks to re-execute instead of skipping via up-to-date/cache in that invocation | Does not automatically delete output directories before tasks run |
| `--refresh-dependencies` | Re-validates resolved dependency states | No, not a compile output cleanup tool |

For example:

```bash
./gradlew clean build
./gradlew build --rerun-tasks
./gradlew build --refresh-dependencies
```

`--rerun-tasks` can be useful when testing whether a task action actually regenerates outputs. However, if a copy task does not remove old files, re-running the task can still leave those files behind. `clean` deletes the build directory beforehand, making it suited for determining whether stale outputs are leftovers from an earlier run.

`--refresh-dependencies` is for dependency resolution. It does not clean `build/classes` or `build/resources`.

### Do Not Run clean Mechanically

Incremental builds and build caching save time. Running `clean` before every build removes those benefits. Use `clean` when you need to rebuild outputs from scratch, confirm stale outputs, or when a release workflow requires a clean workspace per defined policy.

At the same time, never store long-lived data inside `build/`. `clean` is designed to wipe build outputs; user files or persistent data must live elsewhere.

## 12. Inspecting the Task Graph and Output Directories

To see which task creates an output, inspect the task graph and task configuration.

List tasks:

```bash
./gradlew tasks --all
```

Preview tasks that will run without executing them:

```bash
./gradlew jar --dry-run
```

Enable verbose logging:

```bash
./gradlew compileJava --info
./gradlew processResources --info
./gradlew jar --info
```

`--dry-run` reveals the task graph but does not verify output contents. `--info` can explain why a task ran or was skipped. When further error detail is needed, use `--stacktrace`.

With Kotlin DSL, you can inspect output directories from task types in build logic or configuration logs. Do not assume default directory names if the project overrides `destinationDirectory`.

Example custom compile output configuration:

```kotlin
tasks.named<JavaCompile>("compileJava") {
    destinationDirectory.set(layout.buildDirectory.dir("classes/custom-main"))
}
```

When changing an output path, verify that downstream tasks such as `classes`, `jar`, tests, and custom packaging use the right output provider. Never let packaging tasks continue reading old output directories too.

## 13. Checking Source Sets and Resource Roots

If a supposedly deleted class or resource still appears, the file might reside in another source directory.

For example:

```groovy
sourceSets {
    main {
        java.srcDirs = ['src/main/java', 'src/generated/java']
        resources.srcDirs = ['src/main/resources', 'src/shared/resources']
    }
}
```

This project has multiple source roots. Deleting a file in `src/main/java` does not remove a same-named copy in `src/generated/java`.

Find all declared source roots, including source sets created by plugins. Check which source collection compile tasks consume. For generated sources, locate generator tasks and dependencies between generators and compilation.

On Linux/macOS, search for files by name:

```bash
find src -name 'LegacyExporter.java'
find build -name 'LegacyExporter.class'
```

On PowerShell:

```powershell
Get-ChildItem -LiteralPath 'src' -Recurse -File -Filter 'LegacyExporter.java'
Get-ChildItem -LiteralPath 'build' -Recurse -File -Filter 'LegacyExporter.class'
```

If multiple matches exist, inspect the path and source set of each file before deleting. Never delete files solely by name without identifying who owns them.

## 14. Stale Outputs in CI and Packaging Pipelines

CI runners may use a fresh workspace per job, yet many setups optimize by reusing workspaces, caching directories, or downloading artifacts from earlier jobs. In those cases, old outputs can slip into packaging steps.

Common scenarios:

- A build job skips `clean`, while a staging directory sits outside the Gradle build directory.
- A pipeline restores a cache of the entire `build/` directory instead of caching only dependencies or controlled outputs.
- A task copies artifacts into `dist/` without deleting old version files.
- A publish job picks up `*.jar` from a directory containing multiple versions instead of the newly built file.
- A Docker build context contains an old JAR and the Dockerfile copies the wrong file.
- A deploy pipeline uses a mutable container tag or an artifact from another run.

### Keeping Staging Directories Deterministic

If a distribution directory must contain strictly one artifact set, create a dedicated staging directory and synchronize it:

```groovy
tasks.register('stageDistribution', Sync) {
    from(tasks.named('jar'))
    into(layout.buildDirectory.dir('distribution'))
}
```

In a real build, configure `from` using the `jar` task's specific output provider or file collection; the example above illustrates using `Sync` so the destination does not retain extraneous files. Never use `Sync` on a directory shared with data outside the task's scope.

When publishing, reference the specific output artifact of the task rather than a broad wildcard such as `build/libs/*.jar` if the directory can hold multiple versions or classifiers. This ensures the pipeline picks the exact file just built.

### Do Not Cache Everything Indiscriminately

Caches should hold reusable data with valid cache keys. Avoid caching staging directories containing old files, secrets, or outputs undeclared by tasks. If a task has hidden inputs, the build cache can return outdated outputs because Gradle does not know an important value changed.

## 15. Layered Stale File Diagnosis Workflow

When discovering a stale class/resource, do not wipe the entire workspace immediately. Identify at which layer the file first appears:

1. **Source roots:** does the file still exist in another source/resource directory?
2. **Generated outputs:** did a processor or generator recreate the file?
3. **Compile/resource outputs:** is the file already present in `build/classes` or `build/resources`?
4. **Packaging inputs:** does the JAR/distribution task pull in an extra old directory?
5. **Artifact:** is the file actually inside the newly built JAR/WAR/ZIP/image?
6. **Deployment:** is the environment running the current build's artifact or an artifact from a previous run?

Diagnostic guide:

| Observation | Where to check next |
|---|---|
| File still in `src/` | Source roots, committed generated sources, or copies in another module |
| File gone from sources yet present in generated directory | Processor/generator and output ownership |
| File still in `build/classes` | `JavaCompile`, output paths, incremental compilation, and custom class-writing tasks |
| File still in `build/resources` | `processResources`, multiple resource roots, `Copy`/`Sync`, and custom copy tasks |
| File gone from output folders yet present in JAR | `jar.from`, custom packaging, old archive, or another artifact |
| JAR is accurate yet runtime still uses old class | Classloader, server-provided libraries, container image, or deploy target |
| Only CI has stale files | Workspace reuse, restored cache, staging directory, and artifact selection |

After narrowing it down, run a targeted clean/build to confirm. If `clean` fixes it temporarily yet the issue recurs, fix the task or pipeline producing the stale output.

## 16. Complete Example: Deleted Resource File Remains in Package

Suppose a project has a custom task:

```groovy
tasks.register('copyTemplates', Copy) {
    from('src/main/templates')
    into(layout.buildDirectory.dir('staging/templates'))
}
```

The first build has two files:

```text
src/main/templates/
├── invoice.html
└── legacy-invoice.html
```

The task copies both into staging. Later a developer deletes `legacy-invoice.html` from sources. On the next run, `Copy` copies `invoice.html`, yet the destination may still retain `legacy-invoice.html` from the prior run.

If the packaging task reads the entire `build/staging/templates`, the artifact still contains the old template.

Fix by using `Sync` if the destination must mirror current sources exactly:

```groovy
tasks.register('syncTemplates', Sync) {
    from('src/main/templates')
    into(layout.buildDirectory.dir('staging/templates'))
}
```

After changing the task, you can run:

```bash
./gradlew clean syncTemplates
```

Inspect `build/staging/templates` and archive contents afterward. Ensure the staging directory is owned solely by `syncTemplates` so `Sync` does not delete unrelated outputs.

## 17. Complete Example: Old Class Appears in JAR

Suppose a project once had class `com.example.LegacyJob`. After refactoring, the class was renamed to `ScheduledJob`, yet the JAR still contains both classes.

Workflow:

**Step 1: Search for remaining sources**

```bash
find src -name '*LegacyJob*'
```

**Step 2: Search compiled outputs**

```bash
find build/classes -name '*LegacyJob*'
```

**Step 3: Inspect the archive**

```bash
jar tf build/libs/app.jar | grep 'LegacyJob'
```

**Step 4: Clean and rebuild**

```bash
./gradlew clean :app:jar
```

**Step 5: Re-verify**

```bash
find build/classes -name '*LegacyJob*'
jar tf build/libs/app.jar | grep 'LegacyJob'
```

If the class disappears after clean, investigate why the prior output remained: did the compile task have a custom output directory, did another task write there, did the JAR task include an old directory, or did the pipeline pick an archive not produced by the new build?

If the class still appears after clean, find what else creates it: extra source roots, generated sources, dependencies unpacked into the JAR, or a custom packaging task.

## 18. Principles for Maintainable Output Organization

- Place generated outputs under `build/` or a dedicated reproducible build directory.
- Give each task its own output directory; avoid multiple tasks writing to one shared location.
- Declare task inputs and outputs completely.
- Connect upstream task outputs to downstream task inputs via appropriate providers/file collections.
- Use `Sync` when the destination must mirror the exact source set; use `Copy` when merely copying files without requiring deletion of extraneous files.
- Do not let packaging tasks scan overly broad wildcards if output directories can retain stale files.
- Never edit classes/generated sources directly.
- Never store long-lived user data inside the build directory.
- Inspect the final archive and deployed artifact, not just compile outputs.
- Use `clean` only when rebuilding outputs from scratch or testing a stale-output hypothesis.

## 19. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `BUILD SUCCESSFUL` means no stale files exist | A successful build only confirms requested tasks completed; artifact contents still need verification. |
| `UP-TO-DATE` means Gradle forgot changes | It means tracked inputs/outputs were deemed valid; if hidden inputs exist, fix task declarations. |
| `--rerun-tasks` is equivalent to `clean` | Rerun executes tasks again without automatically deleting all stale files in output directories. |
| `--refresh-dependencies` cleans old classes | This option refreshes dependency checks; it does not clean compile outputs. |
| Every copy task automatically deletes files removed from sources | `Copy` does not sync the destination; use `Sync` if extraneous files must be deleted. |
| Deleting a file in `src` makes its class file disappear in every situation | `JavaCompile` manages incremental outputs, yet custom tasks, shared outputs, or custom packaging can still leave files behind. |
| Deleting all of `build/` is the root fix | Clean confirms stale outputs, but you must find the task or pipeline leaving them behind. |
| A correct JAR means runtime uses that exact JAR | Classloaders, servers, containers, and deploy processes may load a different artifact. |

## 20. Principles to Remember

Compilation and packaging outputs are products derived from sources, configuration, and dependencies. Gradle tracks task inputs/outputs to support incremental builds and the build cache, though stale-file cleanup behavior depends on task types and how outputs are declared. `JavaCompile` manages its own class outputs; ordinary copy tasks do not mirror sources into destinations automatically, whereas `Sync` is designed to synchronize and remove extraneous files.

When suspecting stale outputs, trace files from source roots to generated directories, compile/resource outputs, archives, and the runtime environment. Use `dependencies`/task graphs to understand tasks, `jar tf` to inspect archives, `javap` to examine classes, and checksums to compare artifacts. `clean` is useful for regenerating outputs from scratch, yet if files reappear, fix the task, output ownership, or pipeline. Inspecting layer by layer keeps builds stable and ensures released artifacts truly reflect current source code.
