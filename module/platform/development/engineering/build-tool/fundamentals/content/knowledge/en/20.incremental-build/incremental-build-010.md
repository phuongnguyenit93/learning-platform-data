# Verifying correctness before optimizing cache hit rates

Incremental builds and the build cache cut waiting times by skipping unnecessary work or reusing previously produced results. Yet a wrongly skipped task can cause an application to run with stale bytecode, resources, or artifacts. Therefore, cache optimization makes sense only when the build tool always accurately distinguishes when results remain valid versus when work must re-execute.

The core principle is: **verify correctness of task skipping and reuse first; only then improve the cache hit rate**. A false cache hit can make a build report success with outdated results. An unnecessary cache miss primarily makes the build slower. These two problems carry very different severity.

This lesson explains how incremental builds work, how to distinguish up-to-date tasks from cache hits, how to model inputs/outputs, how to design correctness tests, and how to optimize performance once you have evidence.

## 1. What do incremental builds and the build cache solve?

A build consists of many tasks: compiling source code, processing resources, generating code, running tests, packaging, and producing reports. If every small change re-executed all work, build times would grow with project size.

An incremental build leverages information about inputs and outputs to determine which work needs to rerun.

For example, editing just one Java file in module A lets the build tool recompile only the affected portion and tasks depending on it. Independent tasks with unchanged inputs and outputs can be skipped.

The build cache extends reusability: if a task has already run with the same implementation and declared input set, the build tool can retrieve stored outputs from cache instead of re-executing the task.

The two mechanisms are related, though not identical:

- **Incremental execution / up-to-date checking:** determines whether a task needs to rerun in the current workspace.
- **Build cache:** reuses previously generated outputs for a task sharing the same cache key.

## 2. Distinguishing UP-TO-DATE and FROM-CACHE in Gradle

When running Gradle, task statuses provide vital clues about what the build actually did.

| Status | Meaning | Did task execute action? |
|---|---|---|
| SUCCESS | Task ran and completed | Yes |
| UP-TO-DATE | Inputs and outputs are considered unchanged compared to the previous workspace run | No |
| FROM-CACHE | Outputs were restored from local or remote build cache | Action did not run to produce outputs |
| NO-SOURCE | No matching source inputs to process | No |
| SKIPPED | Task was skipped due to a condition or configuration | Depends on case |

Example output:

```text
> Task :compileJava UP-TO-DATE
> Task :processResources UP-TO-DATE
> Task :test
> Task :jar
```

UP-TO-DATE means Gradle inspected the task's state and determined it does not need to re-execute in this workspace.

Another example:

```text
> Task :compileJava FROM-CACHE
```

FROM-CACHE means Gradle found corresponding outputs in the build cache and restored them.

Do not treat UP-TO-DATE and FROM-CACHE as two names for the same thing. UP-TO-DATE relies on existing outputs and input/output state in the workspace. FROM-CACHE uses outputs stored by cache key, potentially originating from another build or machine.

### 2.1. A clean build does not mean a cache miss

The Gradle command:

```bash
./gradlew clean build
```

deletes project outputs before building. If the build cache is enabled and tasks are cacheable, Gradle can still restore outputs from cache. Thus, a clean build can contain FROM-CACHE tasks.

To test behavior without using the build cache:

```bash
./gradlew clean build --no-build-cache
```

This command disables the build cache for that run, though up-to-date checking remains a separate mechanism. When needing to force tasks to rerun as a baseline, combine appropriate flags, for example:

```bash
./gradlew clean build --no-build-cache --rerun-tasks
```

Do not conclude a cache is correct from a single run. Test multiple input-change scenarios and compare outputs.

## 3. Why must correctness be verified first?

Suppose task generateConfig reads a config file and creates config.json. If the config file changes yet the task does not declare it as an input, Gradle may assume the task is still up-to-date or find stale cached outputs.

Result:

- The build finishes successfully.
- Compile or test errors do not necessarily appear.
- config.json still holds old values.
- The packaged artifact may use wrong configuration.

This is a **false cache hit** or **false up-to-date**: the build tool reuses or skips a task even though outputs are no longer valid.

Conversely, if a task declares an input that does not genuinely affect outputs—such as a temporary path changing every run—the task may always re-execute even though results do not change. This is a **false cache miss** or unnecessary cache miss.

| Issue | What happens? | Consequence |
|---|---|---|
| False hit | Task is skipped or outputs come from cache even though inputs affecting results changed | Wrong or stale results |
| False miss | Task reruns even though old outputs remain valid | Slower builds and wasted resources |
| Valid cache hit | Complete inputs, right cache key, matching outputs | Saves time while staying accurate |
| Valid task rerun | An input or output condition changed | Ensures results reflect current state |

A false hit is a correctness bug that takes top priority. Never sacrifice correctness just to raise cache hit percentages.

## 4. Complete input and output modeling

For a build tool to decide accurately, a task must fully describe what it reads and what it creates.

A task typically has:

- **Inputs:** source files, resource files, classpath, compiler arguments, versions, flags, environment values, or configuration affecting results.
- **Outputs:** files or directories created by the task.
- **Implementation:** task execution logic and implementation classpath.
- **Execution environment:** conditions the task depends on, if they affect results.

Example:

```mermaid
flowchart LR
    A["source.java"] --> T["compile task"]
    B["compiler options"] --> T
    C["compile classpath"] --> T
    D["JDK/toolchain"] --> T
    T --> E["Main.class"]
```

If an input can alter outputs without being declared, the build tool can skip the task wrongly. If outputs are misdeclared, the build tool struggles to track state or restore results from cache.

### 4.1. Commonly omitted inputs

Inputs easily forgotten in custom tasks:

- Config files read via hard-coded paths.
- Environment variables.
- JVM system properties.
- Compiler arguments or tool options.
- Generator versions.
- Classpaths or annotation processors.
- Locale, timezone, or encoding.
- Schema files loaded from another directory.
- Versions of input data.
- Values derived from the current working directory.
- Content downloaded from networks or external services.

Not every factor needs to enter the cache key. However, if a factor can alter outputs, the task must model it as an input or not be cached.

### 4.2. Commonly omitted outputs

A task may produce multiple files while declaring only one output. Remaining files may go untracked or fail to be restored completely.

For example, a generator creates:

- Java source files.
- Resource files.
- Metadata JSON.
- An index file.

If the task declares only the Java source directory while forgetting resources or metadata, cache restoration may fail to recreate the full state needed by the task.

Declare output files or output directories covering everything the task is responsible for producing. Avoid having multiple tasks write to the same output directory without clear boundaries.

## 5. Declaring inputs/outputs for custom tasks in Gradle

Gradle uses annotations on task properties to track inputs and outputs.

Common annotations:

| Annotation | Purpose |
|---|---|
| @Input | Scalar values such as string, boolean, number, or config property |
| @InputFile | A single input file |
| @InputFiles | A set of input files |
| @Classpath | Classpath whose entry contents and order are meaningful under classpath normalization rules |
| @CompileClasspath | Classpath used for compilation, with ABI-appropriate normalization |
| @OutputFile | A single file produced by the task |
| @OutputDirectory | An output directory |
| @Nested | A structured group of properties |
| @Internal | Property excluded from input/output tracking; use only when it does not affect results or is modeled elsewhere |

Example of a task generating a report from source files and a format:

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.CacheableTask

@CacheableTask
abstract class GenerateReport : DefaultTask() {

    @get:InputFiles
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val sourceFiles: ConfigurableFileCollection

    @get:Input
    abstract val reportFormat: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()

        val content = sourceFiles.files
            .map { it.readText(Charsets.UTF_8) }
            .sorted()
            .joinToString("\n")

        val report = when (reportFormat.get()) {
            "upper" -> content.uppercase()
            else -> content
        }

        output.writeText(report, Charsets.UTF_8)
    }
}
```

This example illustrates how to model a task. When applying in real projects, ensure every read file belongs to sourceFiles, processing order is deterministic, outputs do not depend on hidden state, and encoding is explicitly defined.

Registering the task:

```kotlin
tasks.register<GenerateReport>("generateReport") {
    sourceFiles.from(fileTree("src/main/java") {
        include("**/*.java")
    })

    reportFormat.set("upper")
    outputFile.set(layout.buildDirectory.file("reports/source-report.txt"))
}
```

If reportFormat or source file contents change, Gradle can detect changed inputs and re-execute the task. If all inputs are unchanged and outputs remain valid, the task can be UP-TO-DATE or fetched from cache when appropriate.

### 5.1. Path sensitivity

For file inputs, Gradle needs to know whether paths affect the result.

Some options:

- RELATIVE: inspects relative paths within the input set; useful when the task preserves directory structure yet workspaces may relocate.
- ABSOLUTE: absolute paths are part of input state; can reduce cache sharing across workspaces.
- NAME_ONLY: only file names are used in normalization.
- NONE: only file contents are evaluated; paths are ignored.

Choose sensitivity based on how the task actually processes files. If outputs record relative paths, do not use normalization that ignores relative paths. If the task only reads contents and file names have no effect, a looser normalization can be used.

Do not pick NONE just to raise cache hits if file names or locations affect outputs.

### 5.2. Classpaths must be declared with the right type

If a task uses libraries on a classpath, declare the classpath using the proper property rather than turning it into an arbitrary string. Gradle provides normalization for classpaths to reduce cache misses from differences that do not affect results.

For compilation tasks, the Java plugin and compiler tasks already model many required inputs. When writing custom compilers or code generators, model classpaths and compiler options accordingly.

## 6. When is a task safe enough to cache?

Not every task should be marked cacheable.

A task fits the build cache when:

- Outputs are completely determined by declared inputs.
- The task produces deterministic results for identical inputs.
- The task does not depend on hidden machine state.
- The task produces no side effects outside declared outputs.
- Outputs can be reused in another workspace if using a remote cache.
- Task implementation and its dependencies are controlled.

### 6.1. Factors breaking cacheability

Example of a task reading current time:

```groovy
tasks.register('generateBuildInfo') {
    outputs.file(layout.buildDirectory.file('generated/build-info.txt'))

    doLast {
        def file = layout.buildDirectory.file('generated/build-info.txt').get().asFile
        file.parentFile.mkdirs()
        file.text = "builtAt=" + new Date().toString()
    }
}
```

Outputs change with execution time even when sources do not change. Unless time is modeled as an input, the task cannot be reused properly under ordinary cache keys.

Other sources of non-determinism:

- Random numbers.
- Unpinned network responses.
- Mutable database state.
- Undeclared files outside the project.
- Undeclared environment variables.
- Username or home directory.
- Uncontrolled locale or timezone.
- Contents depending on non-deterministic file traversal order.
- Tasks writing to an external service or database.

Fix these by turning valid factors into explicit inputs, pinning the environment, or excluding the task from caching. Do not force caching on a task merely to increase hit rates.

### 6.2. @CacheableTask and safe defaults

For custom tasks, the @CacheableTask annotation declares that outputs can be stored and reused from the build cache. Use it only after fully declaring inputs/outputs and ensuring determinism.

If that cannot yet be guaranteed, leave the task non-cacheable or use @DisableCachingByDefault to state the reason explicitly. A non-cacheable task can still participate in up-to-date checking when inputs/outputs are declared properly.

### 6.3. Do not use @Internal to hide inputs

@Internal excludes a property from Gradle's input/output tracking. If that property actually affects outputs, using @Internal can prevent Gradle from detecting changes.

Mark @Internal only when a property does not affect outputs or its value is already represented through another input. Do not use this annotation to dodge validation errors or artificially inflate cache hits.

## 7. Verifying tasks do not skip when inputs change

Before optimizing caching, establish a test suite covering the types of changes that can affect outputs.

A basic matrix:

| Change | Expectation |
|---|---|
| Nothing changed | Task can be UP-TO-DATE |
| Edit source content | Task processing source must rerun |
| Add input file | Task must pick up the new file |
| Delete input file | Corresponding output must be updated or deleted |
| Change compiler option | Compilation task must rerun |
| Change dependency/classpath | Tasks depending on classpath must be re-evaluated |
| Change resource | Task processing resources must rerun |
| Change property affecting output | Related task must rerun |
| Delete task-generated output | Task must recreate output |
| Change task implementation | Old result must not be reused if implementation key changed |

Not every change needs to rerun the whole build. The right expectation is that affected tasks and their dependents rerun while independent tasks continue to be skipped.

### 7.1. Testing a no-op build

Run the initial build:

```bash
./gradlew clean build
```

Rerun without modifying inputs:

```bash
./gradlew build
```

Tasks with stable inputs/outputs should show UP-TO-DATE. If a task keeps rerunning, it may be a false miss or intentionally configured to always run.

### 7.2. Editing an input

Edit one source or resource file and rerun:

```bash
./gradlew build --info
```

Check whether relevant tasks rerun. If a task reports UP-TO-DATE or FROM-CACHE when outputs should have changed, investigate input declarations and cache keys.

### 7.3. Adding, deleting, and renaming files

Do not test only file content edits. File additions, deletions, and renames can be missed if a task declares a file list that is not updated properly.

For custom generators, resource processors, or compilers, test all three cases.

### 7.4. Deleting outputs

If outputs are deleted from the build directory while inputs remain unchanged, the task must recognize outputs are incomplete and recreate them.

For example, delete a generated file owned by a task and rerun that task. If the task is still marked UP-TO-DATE and the output is not recreated, the output declaration or task tracking is broken.

## 8. Comparing incremental builds with clean builds

A strong verification method is comparing results from two paths:

1. Modify inputs and build incrementally from the prior state.
2. From the exact same source state, run a full clean build.

If the two paths yield functionally different results or differ in important content, the incremental build may be skipping necessary work.

Diagram:

```mermaid
flowchart TD
    A["Same source state after changes"] --> B["Incremental build"]
    A --> C["Clean build"]
    B --> D["Incremental artifacts"]
    C --> E["Clean artifacts"]
    D --> F["Compare outputs and behavior"]
    E --> F
    F --> G{"Equivalent results?"}
    G -->|Yes| H["Increases confidence in incremental path"]
    G -->|No| I["Investigate skipped tasks or stale outputs"]
```

Not every byte inside a JAR must match if archives contain unstable timestamps or metadata. In that case, compare important class/resource files, extracted contents, test results, or application behavior. If the project requires reproducible archives, normalize timestamps and file ordering before comparing hashes.

## 9. Verifying cache restoration independently

Only after confirming up-to-date checking is accurate should you test the build cache.

A simple test:

```bash
./gradlew clean build --build-cache
./gradlew clean build --build-cache
```

The first run executes tasks and stores outputs in cache. The second run's clean deletes workspace outputs; cacheable tasks with matching keys can be restored with FROM-CACHE status.

Observe outputs and use:

```bash
./gradlew clean build --build-cache --info
```

to view more detailed caching information.

The expected outcome is not that every task becomes FROM-CACHE. Some tasks are non-cacheable, always execute, or depend on external state. What must be verified is that cached tasks produce the same outputs as direct execution and do not ignore inputs affecting results.

### 9.1. Testing caching across two workspaces

A remote cache lets one workspace restore outputs created by another. To test relocatability:

1. Build from checkout A.
2. Push cached outputs to the remote cache per team policy.
3. Create checkout B at a different path on the same commit.
4. Run the build in B.
5. Confirm eligible tasks restore from cache.
6. Compare outputs against a clean build in B.

If outputs depend on absolute workspace paths, the task may be unsafe for cache sharing or require adjusting path normalization.

## 10. Verifying the remote cache and trust boundaries

A remote build cache lets multiple machines or CI share outputs. However, a shared cache also widens the trust boundary.

Control:

- Who can read the cache.
- Who can write to the cache.
- Which branches or pipelines can publish.
- Whether cache keys reflect all inputs.
- Whether outputs contain secrets or private data.
- Whether cached artifacts are stored on trusted infrastructure.

Never let an untrusted pipeline write outputs into a cache consumed by trusted release pipelines. A bad or poisoned cache entry can cause builds to consume unintended outputs.

For shared caches, separate read and write permissions by policy, permit only appropriate pipelines to publish outputs, and consider partitioning caches by trust boundary.

## 11. Incremental build vs. incremental task

These two terms are often used interchangeably.

- Incremental build: the build tool skips tasks that do not need to rerun or restores outputs from cache.
- Incremental task: a task that actually runs, yet processes only the changed subset of inputs.

For instance, a task analyzing thousands of files can use Gradle's InputChanges API to receive the list of added, modified, or removed files and process only the delta.

An incremental task still needs to declare all inputs/outputs accurately. If change-processing logic fails to handle deleted or renamed files, outputs can retain stale data.

Incremental task optimizations should be implemented only after establishing a full-execution path as a baseline for comparing results.

## 12. Maven and incremental build correctness

Maven operates via lifecycles and plugin goals. Many plugins have their own logic to decide which files to reprocess, though Maven core does not provide a general-purpose task graph and up-to-date/build cache model like Gradle.

For example, the Maven Compiler Plugin inspects source files and class outputs to decide compilation. The Resources Plugin and others have their own handling.

This means:

- Incremental behavior depends on the plugin and plugin version.
- One plugin may rerun all work while another skips unchanged outputs.
- Build caching in Maven typically requires extensions or extra tools; do not assume Maven core natively includes task-level caching like Gradle.
- When changing plugin versions, re-verify that plugin's incremental behavior.

### 12.1. Testing Maven with clean and non-clean builds

Create a baseline:

```bash
./mvnw clean verify
```

Rerun without clean:

```bash
./mvnw verify
```

Then edit, add, or delete sources/resources and rerun. Inspect plugin logs to see which files were reprocessed.

If incremental results differ from a clean build, run clean to see whether stale outputs were being retained.

### 12.2. Re-verifying after changing dependencies or plugins

After changing plugin or dependency versions:

```bash
./mvnw clean verify
```

A clean build avoids relying on stale outputs produced by earlier plugins or dependencies. For major changes, run integration tests and inspect final artifacts too.

### 12.3. Maven build cache extensions

Some Maven projects use extensions or extra plugins to cache build results. When using one, understand:

- Which extension manages the cache.
- Which inputs enter the cache key.
- Which plugin goals are supported.
- How the extension handles outputs, deleted files, and dependencies.
- Whether the cache is local or remote.
- How cache restoration and invalidation are verified.

Never equate a cache extension with default Maven behavior. Read documentation for that exact extension and test input-change scenarios just as you would with Gradle.

## 13. Design bugs that cause wrong caches

### 13.1. Reading files without declaring inputs

A task reads a config file via a hard-coded path. When the file changes, Gradle does not know inputs changed.

Fix: turn the file into `@InputFile` or `@InputFiles` and configure suitable path sensitivity.

### 13.2. Reading environment variables without declaring inputs

A task uses an environment variable to choose output, yet the value is not exposed in an input property.

Fix: pass the value via a `@Input`-annotated Property, or do not cache the task if it cannot be modeled safely.

### 13.3. Writing outputs outside declared directories

A task declares one output yet writes extra files into another directory. On cache restoration, extra files may not be restored.

Fix: declare all outputs owned by the task and avoid side effects outside outputs.

### 13.4. Multiple tasks writing the same output

Two tasks writing to the same file or directory can produce results depending on execution order.

Fix: separate outputs, create an explicit aggregation task, or declare proper relationships.

### 13.5. Depending on time or non-deterministic file order

A task traverses files in an unstable order or writes the current timestamp into outputs.

Fix: sort inputs before processing, normalize timestamps, or model time as an explicit input if genuinely required by business logic.

### 13.6. Marking cacheable prematurely

A task is annotated with `@CacheableTask` while still reading the network, machine state, or external files.

Fix: exclude the task from caching until inputs/outputs are fully modeled and results are deterministic.

## 14. False misses: optimizing after correctness is confirmed

Once you have verified there are no false hits, investigate why tasks rerun unnecessarily.

Sources of false misses:

- Including absolute paths in inputs when only relative paths are needed.
- Using unnecessary timestamps or build numbers as inputs.
- Declaring the entire repository as an input instead of only required files.
- Using overly strict classpath normalization.
- Changing task implementation due to unrelated logic.
- Writing random metadata into outputs.
- Multiple tasks with overlapping outputs.
- Tasks depending on environment variables that vary per machine.

How to improve:

1. Identify expensive tasks via build scans or logs.
2. Inspect why tasks are not up-to-date or missing cache hits.
3. Separate inputs genuinely affecting outputs from merely environmental data.
4. Choose accurate normalization.
5. Normalize outputs.
6. Split large tasks into focused tasks with clear responsibilities if doing so shrinks invalidation scope.
7. Rerun the correctness test matrix after every change.

Never remove an input merely because it causes cache misses. First prove that input does not affect outputs or is already represented elsewhere.

## 15. Measuring cache effectiveness properly

Cache hit rate is a useful metric, yet must not be the sole objective.

Metrics to measure:

- Number of tasks restored from cache.
- Time saved.
- Size of data downloaded from cache.
- Time spent unpacking and restoring outputs.
- Which tasks miss frequently.
- Remote cache cost versus re-execution.
- Ratio of UP-TO-DATE tasks.
- Clean and incremental build durations.

For instance, a cache hit on a 0.2-second task is worth less than improving a 90-second compile task. A large cache hit with slow artifact downloads might also save no time.

Prioritize actual wall-clock time and developer feedback loop impact, not merely task percentages.

### 15.1. Using Gradle Build Scans or logs

You can run with detailed info:

```bash
./gradlew build --info
```

Build Scans can provide deeper data on task execution, caching, and timing if the project has configured an appropriate service. When using external services, comply with organizational data and privacy policies.

## 16. A practical verification matrix

Before enabling remote caching broadly or optimizing hit rates, execute at least these scenarios:

| Scenario | How to perform | What to verify |
|---|---|---|
| Clean baseline | Clean and build without cache | Complete outputs and passing tests |
| No-op | Rerun without changing inputs | Eligible tasks are UP-TO-DATE |
| Source edit | Edit one source file | Compile and needed downstream tasks rerun |
| Resource edit | Edit a resource | Resource processing and artifacts update |
| Input addition | Add a new file | New file is included in outputs |
| Input deletion | Delete a source file | Corresponding stale output is gone |
| Config change | Change compiler option or property | Affected tasks are invalidated |
| Dependency change | Change classpath/version | Tasks depending on classpath re-execute |
| Output deletion | Delete task-generated output | Task recreates output |
| Cache restoration | Clean then build with cache | FROM-CACHE produces accurate outputs |
| Workspace relocation | Build from a different checkout path | Cache hits stay accurate if task is designed relocatable |
| Implementation change | Edit task logic | Cache key changes and fresh outputs are produced |

Whenever a false hit is discovered, halt optimization and fix the input/output model first. Once all correctness scenarios pass, consider improving false misses.

## 17. Workflow when suspecting the cache returns wrong results

1. Record the source commit, build tool, JDK, and task with suspect status.
2. Run the task with cache disabled and force re-execution where appropriate.
3. Compare fresh outputs against restored or stale outputs.
4. Check input/output annotations or task declarations.
5. Search for undeclared files, environment variables, classpaths, or properties.
6. Check whether the task reads network, time, randomness, or machine state.
7. Fix the task model and add a test case reproducing the bug.
8. Delete or invalidate bad cache entries per cache infrastructure procedures.
9. Rerun the correctness matrix before re-enabling caching.

Never merely delete the cache and assume the bug is gone. If an input remains undeclared, the bug returns as soon as the cache entry is recreated.

## 18. Checklist before optimizing cache hit rates

- [ ] Clean build exists as baseline.
- [ ] No-op build skips unchanged tasks properly.
- [ ] Editing sources reruns related tasks.
- [ ] File additions, deletions, and renames are handled properly.
- [ ] Changing compiler options, classpaths, or configs triggers proper invalidation.
- [ ] Deleting outputs forces tasks to recreate outputs.
- [ ] Incremental outputs match clean outputs per project criteria.
- [ ] Cacheable tasks fully declare inputs and outputs.
- [ ] No hidden inputs such as environment, time, network, or external files.
- [ ] Non-deterministic or side-effecting tasks are not cached.
- [ ] Cache restoration yields outputs equivalent to direct execution.
- [ ] Remote cache is written only by trusted pipelines.
- [ ] False hits have been eliminated before addressing false misses.
- [ ] Cache metrics are evaluated by actual time saved.

## 19. Key takeaways

- Incremental builds skip unnecessary work; the build cache reuses stored outputs.
- UP-TO-DATE and FROM-CACHE are two different statuses.
- False hits can yield wrong results; false misses primarily slow builds down.
- Tasks must fully declare inputs and outputs so the build tool makes right decisions.
- Hidden inputs like environment, external files, time, randomness, and network can corrupt cache behavior.
- Mark custom tasks cacheable only when outputs are deterministic from declared inputs.
- Path sensitivity and classpath normalization must match how tasks use data.
- Test source edits, resource edits, file additions/deletions, config changes, and output deletions.
- Compare incremental builds against clean builds to catch stale outputs.
- Test FROM-CACHE separately after confirming up-to-date behavior.
- Maven incremental behavior depends on plugins; do not assume it has general-purpose task caching like Gradle.
- Optimize false misses only after verifying there are no false hits.
- Evaluate caches by time saved and reliability, not just hit percentages.

## 20. Self-check

1. How does UP-TO-DATE differ from FROM-CACHE?
2. Why is a false cache hit more dangerous than a false cache miss?
3. If a task reads a file without declaring it as an input, what can happen?
4. When should a custom task be annotated with @CacheableTask?
5. How does PathSensitivity.RELATIVE differ from ABSOLUTE?
6. Why should @Internal not be used for properties affecting outputs?
7. Which change scenarios belong in an incremental build verification matrix?
8. Why compare incremental builds with clean builds?
9. How do you test cache restoration with FROM-CACHE?
10. How does Maven incremental behavior differ from Gradle task up-to-date/build caching?
11. Why is a task reading current time usually unsafe to cache?
12. Once correctness is verified, how can false misses be optimized?

When you can prove tasks are skipped or restored from cache only when all relevant inputs are unchanged, and incremental outputs match clean builds, you have a safe foundation to optimize cache hit rates.
