# Cache locking and conditions for safe result reuse

Incremental builds help Gradle avoid redoing work whose results remain valid. Once a task has run and produced outputs, Gradle can recognize unchanged inputs to keep existing outputs, or retrieve corresponding outputs from the build cache. Within a development team, multiple Gradle processes may also access shared caches concurrently. Gradle needs a locking mechanism to protect cache data from unsafe concurrent reads and writes.

"Cache" in Gradle is not a single place, nor can all stored data be reused under the same rules. It is necessary to distinguish:

- **Up-to-date checking:** determines whether a task can skip execution because inputs and current outputs still match the previous run in the workspace.
- **Build cache:** stores task outputs by task identity and declared inputs so results can be restored in another build or another workspace.
- **Configuration cache:** stores configuration state and the task graph to skip part of configuration work on subsequent invocations.
- **Dependency cache:** stores dependency metadata and artifacts resolved from repositories to avoid unnecessary re-downloading and re-resolution.
- **Cache locking:** synchronizes access to shared caches so multiple Gradle processes do not corrupt cache state.

The core condition for safely reusing results is that Gradle must fully know every factor affecting the outcome. If a task additionally reads files, environment variables, time, network data, or machine state without declaring them, the cache can return stale outputs even when the true result ought to have changed.

## 1. How does caching help incremental builds?

Suppose a project has the tasks:

~~~text
compileJava
    |
    v
processResources
    |
    v
test
    |
    v
jar
~~~

On the first build, Gradle executes the required tasks. On subsequent runs, if related sources, resources, configuration, and dependencies have not changed, Gradle can skip some tasks or restore cached outputs.

General flow:

~~~mermaid
flowchart TD
    A["Task added to task graph"] --> B["Determine implementation and inputs"]
    B --> C{"Are current outputs still up-to-date?"}
    C -->|Yes| D["UP-TO-DATE: skip execution"]
    C -->|No| E{"Task cacheable and build cache enabled?"}
    E -->|No| F["Execute task"]
    E -->|Yes| G{"Matching cache entry exists?"}
    G -->|Yes| H["FROM-CACHE: restore outputs"]
    G -->|No| F
    F --> I["Generate outputs"]
    I --> J{"Can store in cache?"}
    J -->|Yes| K["Store result in build cache"]
    J -->|No| L["Keep output in workspace"]
~~~

The diagram illustrates the conceptual thinking. Exact check details and internal ordering depend on the task type and Gradle version. A task can also be skipped because it has no sources, is skipped by a condition, or is not in the task graph.

Incremental building is not merely "saving files to reuse". Gradle requires an explicit contract between tasks and the build system: which inputs a task receives, which outputs it produces, and when those outputs still represent the correct result.

## 2. Distinguishing cache types and related statuses

The following mechanisms have distinct goals. Confusing their names leads to misconfiguration or misdiagnosing errors.

| Mechanism | What does it store? | Scope of reuse | Main conditions |
|---|---|---|---|
| Up-to-date checking | Task execution state and snapshots in the workspace | Same workspace/build directory | Inputs unchanged and current outputs remain valid |
| Build cache | Cached task outputs | Another workspace or another machine if using a shared remote cache | Task cacheable, inputs/outputs fully declared, cache key matches |
| Configuration cache | Configuration state and task graph | Subsequent invocations of the corresponding build | Configuration phase meets configuration cache requirements |
| Dependency cache | Module metadata and artifacts from repositories | Multiple builds sharing Gradle User Home | Compatible dependency identity/repositories and cache policy |
| Daemon/JVM caches | Data supporting processes and performance | Lifecycle of the daemon/process | Managed internally by Gradle |

### 2.1. Up-to-date checking is not the build cache

Up-to-date checking answers: "In this workspace, does the task need to rerun?"

For example, the compile task already generated class files. If relevant source files, classpath, and compiler options have not changed, Gradle can mark the task UP-TO-DATE and skip invoking the compiler again.

This mechanism generally relies on execution history and snapshots of inputs/outputs in the workspace. If you delete the output directory or run in a fresh workspace, Gradle cannot rely solely on old outputs in that workspace.

### 2.2. The build cache can restore outputs

The build cache answers: "Has an equivalent task already run with the same inputs elsewhere?"

If the task is cacheable and the cache has a matching entry, Gradle can restore outputs rather than executing the task. This is useful when:

- A developer switches branches and returns to an already-built source state.
- Multiple projects have identical tasks with equivalent inputs.
- A CI build runs on a fresh agent while a remote cache already holds the results.
- A task is performed in a different workspace with the same meaningful inputs.

A task restored from cache normally has the outcome FROM-CACHE. This is a different indicator from UP-TO-DATE.

### 2.3. The configuration cache does not store task outputs

The configuration cache stores the configured state of a build, including information needed to reuse the task graph on a subsequent invocation. It aims to cut configuration time, especially in builds with many plugins and projects.

The configuration cache does not replace the build cache:

- The configuration cache avoids reconfiguring the build.
- The build cache avoids executing tasks by restoring outputs.
- A build can use both.
- A build can use the configuration cache while tasks still have to run.
- A task can be restored from the build cache even when the configuration cache is not used.

It can be enabled via:

~~~bash
./gradlew build --configuration-cache
~~~

Gradle checks whether configuration operations are compatible with this mechanism and reports issues that need fixing.

### 2.4. The dependency cache is not the build output cache

The dependency cache stores module metadata and artifacts downloaded from repositories. It saves Gradle from re-downloading or re-resolving dependencies in subsequent resolutions.

For example, if a build needs a Maven module previously downloaded, Gradle can use metadata and artifacts in the dependency cache according to the corresponding cache policy.

The dependency cache does not store results of compile/test/jar tasks. The build cache is the mechanism that stores task outputs.

## 3. Cache locking protects shared data

A Gradle build can run concurrently with other builds. For example, a developer runs a build in a terminal, an IDE launches its own build, and a local CI script also resolves dependencies. These processes may concurrently access caches located in Gradle User Home.

If multiple processes modify cache metadata or state without synchronization, data could be overwritten or read in an incomplete state. Gradle manages locks for shared caches to coordinate concurrent access.

### 3.1. What problem does cache locking solve?

Cache locking is a synchronization mechanism between processes. Conceptually, a process needing access to a protected data region acquires the appropriate lock; other processes must wait or use another cache region per Gradle's mechanism.

The goal is to ensure cache update operations remain consistent. Locking is managed automatically by Gradle; users do not need to write their own lock files for Gradle caches.

Examples of places that may require synchronization:

- Dependency metadata used by multiple builds.
- Shared caches inside Gradle User Home.
- Internal cache data accessed concurrently by multiple Gradle processes.
- Certain cache management operations when a process terminates or updates data.

Exact lock implementation details vary across cache subsystems and Gradle versions. The takeaway is that cache locks protect cache data via Gradle's internal mechanisms, not a business lock that projects manage themselves.

### 3.2. Gradle User Home and shared caches

Gradle User Home typically contains wrapper distributions, dependency caches, the local build cache, daemon state, and other Gradle data. Its default location can be changed via the GRADLE_USER_HOME environment variable or corresponding configuration.

Multiple builds on the same machine can share Gradle User Home. Gradle has access management mechanisms so processes share cached data safely.

This differs from multiple builds writing to the same project directory. Caches in Gradle User Home are lock-managed by Gradle; project output directories like build/classes or build/libs do not automatically become safe when two invocations write to them concurrently.

### 3.3. Do not delete lock files while Gradle is running

When encountering a lock wait or cache lock timeout message, do not delete lock files immediately.

First determine:

- Are any other Gradle processes currently running?
- Is an IDE syncing or building the project?
- Is another CI job sharing the same Gradle User Home?
- Is the process holding the lock still active or has it terminated?
- Does the cache reside on a local disk or a network/shared filesystem?
- Are there permission errors or a filesystem that does not properly support locking?

A lock file may remain on disk after a process finishes; that alone does not prove the lock is still held. Lock state is managed by file lock/process mechanisms. Deleting files while a process is still using the cache can worsen the situation or corrupt the cache.

### 3.4. Cache locking does not protect project output directories

Suppose two CI jobs run concurrently on the same checkout:

~~~text
workspace/
└── orders-service/
    └── build/
        ├── classes/
        ├── resources/
        └── libs/
~~~

Both jobs may concurrently delete or write files in the build directory. Cache locks in Gradle User Home do not coordinate operations on this output directory. One job can delete outputs that the other job is currently creating.

To run safely in parallel:

- Use a separate workspace/checkout for each job or worker.
- Do not let multiple invocations write to the same project output directory if the build is not designed for it.
- Use local/remote build caches to share task results instead of sharing the build directory directly.
- If sharing a workspace is unavoidable, serialize operations that could overwrite outputs.

This is an important boundary: **cache locking protects caches; it does not turn a shared working tree into a safe concurrent build environment.**

## 4. The build cache relies on task inputs and outputs

Gradle can reuse outputs only if it knows which factors determine a task's result. A cacheable task must fully declare its inputs and outputs.

Example of a task generating a report file from sources:

~~~groovy
abstract class GenerateReport extends DefaultTask {
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSourceFiles()

    @Input
    abstract Property<String> getReportTitle()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void generate() {
        def files = sourceFiles.files.sort { it.path }
        def content = files.collect { it.text }.join('\n')

        reportFile.get().asFile.text =
            reportTitle.get() + '\n' + content
    }
}
~~~

The example illustrates only the concept of declaring task properties. In real tasks, handle encoding, I/O errors, and intentional data ordering. If content depends on another input, the task must declare that input.

### 4.1. Inputs must include everything affecting the result

Inputs may include:

- Source files or resource files.
- Compiler flags and tool options.
- Classpath or tool classpath.
- Version of the compiler/generator/tool.
- Property values and command-line arguments.
- Environment variables affecting outputs.
- System properties affecting outputs.
- Configuration files, schemas, templates, or input data.
- Target platform, architecture, or toolchain if results depend on them.

For instance, a task generating code from schemas may need to declare schema files, generator version, package name, and code generation options. If the task additionally reads an environment variable to choose the package without declaring it as an input, the cache may return code generated for an earlier environment.

### 4.2. Outputs must be accurately declared

Outputs are usually files or directories created by the task:

- @OutputFile for a single file.
- @OutputDirectory for a directory.
- Other suitable output properties for tasks with multiple result types.

When outputs are declared, Gradle knows what to track, restore, and check. A task writing files to an undeclared location creates side effects outside the cache contract.

A task can declare multiple outputs. If one output affects another task, express the producer/consumer relationship via task properties or providers rather than relying on incidental ordering.

### 4.3. Incomplete inputs cause wrong cache hits

Suppose a task creates a configuration file based on:

- A template file.
- An API endpoint value.
- An environment variable selecting the profile.

If only the template is declared as an input, Gradle may see an unchanged cache key even when the endpoint or profile has changed. Then restored outputs may contain values from an old environment.

Conceptually wrong example:

~~~groovy
@InputFile
abstract RegularFileProperty getTemplate()

@OutputFile
abstract RegularFileProperty getGeneratedFile()

@TaskAction
void generate() {
    def endpoint = System.getenv('API_ENDPOINT')
    // Use endpoint to write generatedFile
}
~~~

The environment variable is read directly inside the action without being modeled as a task input. The task must expose this value via a declared input property:

~~~groovy
@Input
abstract Property<String> getApiEndpoint()
~~~

And when configuring the task, supply the value via an appropriate Provider:

~~~groovy
tasks.register('generateConfig', GenerateConfig) {
    apiEndpoint.set(providers.environmentVariable('API_ENDPOINT'))
}
~~~

As a result, endpoint changes are reflected in the input snapshot/cache key.

## 5. Cacheable tasks must produce deterministic results

A deterministic task produces identical outputs when given identical inputs and the same modeled execution environment.

For instance, compilation tasks typically fit the build cache because the compiler takes sources, classpath, options, and toolchain and produces class files. Gradle can manage inputs and outputs of compilation tasks through plugin-provided task types.

Conversely, a task producing a report containing the current timestamp or calling an API returning continuously changing data may be unsafe to cache unless those factors are declared and controlled.

### 5.1. Common sources of non-determinism

The following factors can cause results to vary even when declared inputs do not change:

- Current time or timestamps.
- Random numbers.
- Machine hostname or username.
- Workspace absolute path.
- Contents of files outside the input list.
- Undeclared environment variables or system properties.
- Network-downloaded content without a stable version/identity.
- Unsorted file traversal order when order affects output.
- Differing locale, timezone, or encoding.
- Actual tool version differing from the modeled tool.
- External service or database state.
- Files modified while the task is reading them.

If a factor affects the result, declare it as an input, normalize it, or do not cache the task.

### 5.2. Timestamps in outputs

A task creates a file containing the line:

~~~text
Generated at 2026-11-13T08:30:00Z
~~~

If the timestamp changes on every run yet is not an input, cached results can contain the time of an old run. Decide whether the timestamp is truly needed in the artifact.

If the timestamp is required data, it must participate in input identity; then each changed timestamp yields a different result and lowers cache hit rates. If the timestamp is only for logging, write it to logs instead of placing it in cached outputs.

### 5.3. Network and external services

Tasks calling endpoints to fetch fresh data each time should usually not be cached like pure file-transformation tasks. Network data can change without any input file changing.

Caching can be made safer if the task uses an immutable snapshot with an explicit version/checksum and declares that snapshot's identity as an input. If the task requires real-time data, consider not caching it or designing a fetch step with controlled outputs/versions.

Do not mark a network-calling task cacheable merely to speed up builds without explicit freshness rules.

## 6. Path sensitivity and relocatability

A task can run in different workspaces. If the cache key unnecessarily depends on absolute paths, results from workspace A may not be reusable in workspace B.

Gradle provides path sensitivity mechanisms to describe how significantly paths matter to a task.

~~~groovy
@InputFiles
@PathSensitive(PathSensitivity.RELATIVE)
abstract ConfigurableFileCollection getSources()
~~~

Common path sensitivity choices include:

- ABSOLUTE: the absolute path is a meaningful part of the input.
- RELATIVE: relative paths within the input structure are meaningful.
- NAME_ONLY: file names are meaningful; parent path segments are ignored.
- NONE: paths have no significance for the result.

Do not choose NONE or NAME_ONLY solely to increase cache hits. Pick the normalization level that accurately reflects how the task uses files.

### 6.1. When to use RELATIVE?

If a task processes source files and results depend only on content and relative position in the source tree, RELATIVE is usually better suited than ABSOLUTE. Thus, the same source tree checked out at two different paths can generate compatible cache keys.

### 6.2. When is a path genuinely an input?

A task might generate content containing absolute paths or invoke a tool whose behavior depends on file locations. In that case, paths genuinely affect the result. If a task requires absolute paths, do not pretend paths do not matter.

A better approach may be designing relocatable outputs by writing relative paths or normalizing the workspace root. If impossible, declare the right path sensitivity or avoid caching that task.

### 6.3. Reproducible archives

Packaging tasks creating archives can produce differing outputs due to file entry timestamps, entry order, or archive metadata. Gradle plugins commonly provide properties to produce reproducible archives, such as controlling file order and timestamps. Use appropriate settings so archives are reproducible given identical inputs.

Reproducibility not only helps the build cache, but also supports stable checksums, artifact comparison, and provenance checks.

## 7. Marking tasks cacheable

For custom tasks, Gradle requires tasks to be designed for safe caching. A task type can use the @CacheableTask annotation when inputs/outputs are declared and its action produces deterministic results.

Example:

~~~groovy
@CacheableTask
abstract class GenerateApiSources extends DefaultTask {
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSchemas()

    @Input
    abstract Property<String> getPackageName()

    @Input
    abstract Property<String> getGeneratorVersion()

    @OutputDirectory
    abstract DirectoryProperty getOutputDirectory()

    @TaskAction
    void generate() {
        // Invoke generator with schemas, packageName, and generatorVersion.
        // Write outputs only to declared outputDirectory.
    }
}
~~~

The example illustrates properties to model; the real implementation must ensure the generator does not read additional hidden state.

### 7.1. @CacheableTask

This annotation tells Gradle the task type is designed to participate in the build cache. Use it only when:

- Inputs are fully declared.
- Outputs are fully declared.
- The task has no side effects that cannot be reused.
- Identical inputs and implementation produce identical outputs.
- Outputs can be restored in another workspace under the chosen path normalization.

Not every task should be cached. Tasks that deploy, send emails, upload releases, update databases, or delete external resources typically have side effects and should not be cached like pure file-producing tasks.

### 7.2. @DisableCachingByDefault

Some task types are designed to disable caching by default, especially when correctness depends on behavior Gradle cannot assume. Tasks may require users to explicitly enable caching after evaluation.

If a task is unsafe to cache, keep caching disabled. Do not add @CacheableTask merely to remove the task from the list of tasks that rerun.

### 7.3. Per-task-instance cache conditions

Gradle allows caching conditions on individual task instances, such as caching only when a condition holds or proactively opting out of caching in special cases. Mechanisms like cacheIf/doNotCacheIf should be used consistently with inputs.

If outputs depend on a condition, it is usually better to represent that condition as a task input. Using cache conditions with undeclared inputs can change cache policies without the cache key fully reflecting the reason for the change.

## 8. Local and remote build caches

Gradle can use both a local build cache and a remote build cache.

- **Local build cache:** stored on the current machine or Gradle environment.
- **Remote build cache:** a shared cache service over the network, allowing multiple developers or CI agents to share task results.

Enable the build cache on the command line:

~~~bash
./gradlew build --build-cache
~~~

Or enable in gradle.properties:

~~~properties
org.gradle.caching=true
~~~

### 8.1. Configuring a remote cache

An illustrative configuration in the settings script:

~~~groovy
buildCache {
    local {
        enabled = true
    }

    remote(HttpBuildCache) {
        url = uri('https://cache.example.com/')
        push = false
    }
}
~~~

In this example, the build can read the remote cache but does not upload results to it. Actual configuration must follow the cache server type, authentication, TLS, and organization push policy.

Do not put credentials directly into committed build files. Use environment variables, secret stores, or secure CI credential mechanisms.

### 8.2. Read-only and write access

A common policy:

- Developers and pull request builds are allowed to read the cache.
- Only CI on trusted branches or release pipelines are allowed to write to the remote cache.
- The cache service requires authentication and grants push permissions only to trusted agents.
- Cache keys and namespaces are organized to prevent sharing between builds with incompatible environments.

Specific policies depend on the system. The key is not letting code from untrusted sources arbitrarily write outputs into a cache consumed by trusted release builds.

### 8.3. A remote cache is not an artifact repository

A remote build cache stores task outputs by cache key. An artifact repository stores published modules by coordinates/version and dependency metadata.

| Remote build cache | Artifact repository |
|---|---|
| Stores task outputs | Stores released artifacts |
| Looked up by cache key | Looked up by group/name/version and metadata |
| Speeds up builds | Distributes dependencies/releases |
| Outputs can be regenerated from source | Artifacts are published products |
| Does not replace publication contracts | Does not replace task output caching |

Do not use a remote build cache as a place to publish libraries for consumers.

## 9. When is a task reused?

A cache hit typically requires several conditions simultaneously:

1. The build cache is enabled.
2. The task type or task instance is allowed to be cached.
3. The task has properly declared inputs and outputs.
4. Gradle can compute the corresponding cache key.
5. The cache contains an entry with a matching key.
6. The cache entry is accessible and downloadable.
7. Task/cache policies do not reject using the entry.
8. The execution environment is sufficiently modeled so outputs remain valid.

If any condition is missing, Gradle may have to execute the task. That is not necessarily an error; the cache may simply lack an entry or the task may be unsuitable for caching.

### 9.1. What does a cache key reflect?

Conceptually, a cache key depends on the task implementation and inputs recognized by Gradle, including relevant files/properties and classpaths. Changing any meaningful input produces a different key.

Thus, the following changes can require a task to rerun or look up a different cache entry:

- Source file changes.
- Compiler option changes.
- Dependency classpath changes.
- Tool implementation/version changes.
- Input property or generator option changes.
- Files added/removed in an input collection.
- Path changes according to declared sensitivity.

Do not manually build external cache keys from task names and Git commits assuming equivalence to Gradle. Gradle uses its own fingerprinting rules to guarantee correctness.

### 9.2. A cache miss does not mean a broken cache

Cache misses can happen because:

- No build has created the entry yet.
- Inputs differ.
- Task implementations differ.
- Path sensitivity makes the key different.
- The cache entry was evicted under retention policies.
- The remote cache is unreachable.
- The task is not cacheable.
- Cache policy forbids reading/writing.

When a task reruns, inspect the reason before concluding the cache is broken.

## 10. Observing task outcomes and diagnosing caching

Gradle prints task outcomes in the console. Common statuses:

| Outcome | General meaning |
|---|---|
| SUCCESS | Task executed and completed |
| UP-TO-DATE | Current inputs/outputs match execution history so no rerun is needed |
| FROM-CACHE | Outputs were restored from the build cache |
| NO-SOURCE | No matching input sources to process |
| SKIPPED | Task was skipped via a condition or other mechanism |

Example running with the build cache and detailed logs:

~~~bash
./gradlew clean build --build-cache --info
~~~

Logs can identify which tasks came from cache and which executed for real. Use --info when investigating; no need to enable verbose logs on every daily build.

### 10.1. Distinguishing UP-TO-DATE and FROM-CACHE

Example:

- First build: task runs and creates outputs.
- Next build in the same workspace: outputs still exist, inputs unchanged; task can be UP-TO-DATE.
- Delete outputs or run in a fresh workspace: Gradle no longer has local outputs to preserve. If a matching cache entry exists, the task can be FROM-CACHE.
- If no cache entry exists or keys differ: task re-executes.

This is a quick way to distinguish up-to-date checking from the build cache.

### 10.2. Testing caching in a clean workspace

You can verify build caching by:

1. Enabling the build cache.
2. Building once to create cache entries.
3. Using another workspace/checkout with the same sources and build inputs.
4. Building again with caching enabled.
5. Observing task outcomes and logs.
6. Comparing restored outputs against expected outputs.

Do not have two processes write to the same build directory to test. Two separate workspaces test cross-workspace reusability without creating races on output files.

## 11. Configuration cache has its own safety conditions

The configuration cache can speed up builds when Gradle reuses the configured task graph. However, build logic must obey configuration cache requirements.

Patterns prone to causing problems:

- Build scripts directly accessing mutable state outside tasks.
- Task actions holding references to Project or models valid only during the configuration phase.
- Plugins performing side effects during configuration.
- Using APIs incompatible with the configuration cache.
- Accessing files or environments in ways not managed by Gradle via Providers/task properties.

Prefer the Provider API, lazy configuration, and explicit task property declarations. Plugins should avoid holding unsafe configuration state across invocations.

Example enabling the configuration cache:

~~~bash
./gradlew build --configuration-cache
~~~

On the first run, Gradle can create a cache entry and report compatibility issues. Subsequent runs can reuse configuration state if relevant inputs remain unchanged.

### 11.1. The configuration cache is not where task outputs are stored

A task can still re-execute when the configuration cache is reused. For instance, if a source file changes while build configuration does not, Gradle can reuse the task graph and then determine the compile task needs to rerun or retrieve outputs from the build cache.

Therefore, a build can show both configuration cache reuse and task outcomes like FROM-CACHE/UP-TO-DATE/SUCCESS in the same invocation.

## 12. Dependency cache and access locking

The dependency cache has its own purpose: managing metadata and artifacts fetched from repositories. Gradle can cache:

- Module metadata.
- Resolved repository/module information.
- Downloaded artifacts.
- Cache state and data related to dependency resolution.

Gradle manages updates to these caches and uses file locking to protect concurrent access according to its mechanisms.

### 12.1. The dependency cache can be shared across builds

If multiple builds on the same machine share Gradle User Home, they can reuse downloaded dependencies. This reduces artifact downloads and metadata resolution work.

However, the dependency cache does not guarantee dependencies are always the latest. Gradle applies cache policies for dynamic versions, changing modules, and metadata. To refresh on demand, use:

~~~bash
./gradlew build --refresh-dependencies
~~~

This option asks Gradle to recheck dependency state via resolution mechanisms; it is not a command to delete all caches and does not replace dependency locking.

### 12.2. Offline mode

If required dependencies are already cached, you can run:

~~~bash
./gradlew build --offline
~~~

Offline mode prevents Gradle from accessing the network to resolve dependencies. If required modules or metadata are not yet cached, the build will fail.

Offline mode does not magically add task outputs to the build cache. It mainly affects dependency resolution and repository access.

### 12.3. Dependency locking differs from cache locking

Two similarly named concepts with completely different purposes:

- **Cache locking:** internal synchronization locking so multiple processes access caches safely.
- **Dependency locking:** records resolved dependency versions so builds can reproduce the same graph from lock state.

Dependency locking is configured in build logic and lock state is managed in source control per project workflow. Cache locking is managed internally by Gradle; users do not create dependency lockfiles to replace it.

## 13. Using caches safely in CI and with multiple developers

Caching can speed up CI substantially, but sharing must follow trust boundaries and filesystem boundaries.

### 13.1. Each job has its own workspace

When running multiple jobs concurrently, give each a separate checkout/workspace. Each job can use its own local cache or a shared Gradle User Home on the same agent under supported locking mechanisms.

Do not let multiple jobs run clean/build concurrently on a single checkout. Tasks can delete another job's outputs even when cache metadata is properly locked.

### 13.2. Remote caches for sharing task outputs

In multi-agent CI, a remote build cache is generally preferable to directly sharing a local cache directory over a network filesystem. A remote cache server can provide controlled read/write protocols, authentication, and retention.

Verify that the remote cache service supports concurrency and durability matching your needs. A Gradle client cannot compensate for a cache server storing inconsistent data.

### 13.3. Restrict write permissions

A common rule:

- Pull requests from forks: read-only cache access.
- Builds on protected development branches: can read and write per policy.
- Release pipelines: read cache and write verified entries.
- Local developers: read shared cache; push permission per policy.

This helps prevent cache poisoning, where an untrusted build writes wrong or malicious outputs into the cache for trusted builds to reuse.

### 13.4. Cache entries do not replace security checks

The build cache is a performance optimization, not a mechanism for checking malware, licenses, or provenance. A cache hit does not prove an output is secure. Control write permissions, protect transport, manage dependency verification, and run security checks in appropriate pipelines.

### 13.5. Avoid sharing Gradle User Home over untrusted network filesystems

File locking depends on filesystem behavior. A network/shared filesystem that does not provide consistent locking semantics can cause problems when multiple hosts access a single Gradle User Home.

For multi-machine CI, prefer a remote build cache via a service designed for concurrent access. If forced to share a cache directory over a filesystem, confirm the filesystem supports the locking and visibility semantics Gradle requires; do not assume every NFS/SMB mount behaves like local disk.

## 14. Causes that make cached results unsafe

A task can produce a cache hit with wrong outputs if it misdeclares inputs or has hidden side effects. Typical causes:

| Issue | Consequence | Fix |
|---|---|---|
| Not declaring environment variables | Cache key does not change even when environment config changes | Expose value as task input |
| Reading files outside input collections | Files change while task still reuses stale outputs | Declare files as inputs or convert to providers/input properties |
| Using unnecessary absolute workspace paths | Low cache hit rate across workspaces | Normalize paths and choose suitable PathSensitivity |
| Outputs containing current timestamps | Identical inputs can produce differing outputs | Remove timestamps from outputs or model them as inputs |
| Task calling network without snapshot identity | Remote data changes outside cache key | Use immutable input snapshots or do not cache task |
| Task with external side effects | Cache hit skips actions that ought to occur | Do not cache side-effecting tasks; separate artifact tasks from deploy tasks |
| Not declaring tool versions | Generator/compiler results can change without key changing | Declare tool classpath/version/toolchain |
| Traversing files in unstable order | Outputs change across runs | Sort inputs before processing |
| Multiple jobs writing to shared build directory | Outputs deleted/overwritten between invocations | Use separate workspaces or serialize |
| Remote cache allowing uncontrolled pushes | Trusted builds may receive untrusted outputs | Restrict write permissions and separate trust boundaries |

## 15. Workflow for designing a cacheable task

When writing a custom task, follow these steps:

1. **Identify results:** which files/directories does the task create? Are there side effects outside the filesystem?
2. **List inputs:** sources, configs, tool versions, flags, environments, platforms, and all data affecting outputs.
3. **Declare properties:** use appropriate annotations such as Input, InputFile, InputFiles, Classpath, Nested, and output annotations.
4. **Choose path sensitivity:** determine whether absolute/relative paths genuinely affect results.
5. **Design deterministic actions:** identical inputs must produce identical outputs; avoid time, randomness, and hidden state.
6. **Verify relocatability:** can the task run in a different workspace with outputs remaining valid?
7. **Enable caching only when right:** use CacheableTask once the task meets all conditions.
8. **Test cache hits:** build once, build in another workspace, and observe FROM-CACHE.
9. **Compare outputs:** confirm restored cached outputs match freshly generated outputs.
10. **Verify CI environment:** remote cache access, concurrency, workspace isolation, and push permissions.

### 15.1. Separating artifact creation tasks from deployment tasks

Consider a web pipeline with two steps:

- Task A: package a WAR from sources and resources.
- Task B: upload the WAR to a server or deploy into an environment.

Task A can be cached if inputs/outputs are fully declared and the archive is reproducible. Task B has external side effects and should not be treated as a cacheable output-producing task to skip the next deployment.

If a deployment task is mistakenly cached, Gradle may restore output state without executing the deployment action. Separating the two responsibilities keeps caching safe and the pipeline easier to understand.

## 16. Common confusions

| Confusion | Correct understanding |
|---|---|
| Cache locking and dependency locking are the same | One synchronizes cache access; the other locks dependency versions |
| UP-TO-DATE means outputs came from a remote cache | UP-TO-DATE uses execution history/existing outputs; FROM-CACHE is cache restoration |
| The configuration cache stores class files | It stores configuration state/task graphs, not task outputs |
| The dependency cache stores compile results | It stores dependency metadata/artifacts |
| Enabling the build cache caches every task | Tasks must be cacheable and declare inputs/outputs properly |
| Tasks with the same name share the same cache entry | Cache keys also depend on implementation and inputs |
| A cache hit proves the task is designed properly | Tasks missing input declarations can still produce false cache hits |
| Cache locks protect every file in the project | They protect caches per Gradle's mechanisms; output directories still need concurrency management |
| Two jobs can share a checkout if Gradle User Home has locks | The same build directory can still be cleaned/overwritten; use separate workspaces |
| Deleting lock files fixes lock timeouts | First identify which processes and filesystems hold the lock |
| A remote build cache replaces an artifact repository | Task output caches and module release repositories are two different systems |
| Offline mode enables the build cache | Offline mode primarily restricts repository/network access |
| Network-calling tasks can always be cached | Safe only when remote data has modeled identity/freshness |
| A cache hit means the artifact is safe and verified | Caching is a performance optimization, not a substitute for security/provenance checks |

## 17. Checklist for safe result reuse

Before enabling caching for a task or sharing caches in CI, verify:

- [ ] Does the task produce reproducible outputs or perform external side effects?
- [ ] Are all files and properties affecting results declared as inputs?
- [ ] Are tool versions, classpaths, flags, and toolchains reflected?
- [ ] Are environment/system properties affecting outputs declared?
- [ ] Are outputs fully declared with no hidden writes?
- [ ] Do identical inputs always produce identical outputs?
- [ ] Are timestamps, randomness, hostnames, locales, and network state handled?
- [ ] Does path sensitivity accurately reflect path significance?
- [ ] Can the task run in another workspace with outputs still valid?
- [ ] Is the task genuinely suitable for CacheableTask?
- [ ] Are local/remote build caches enabled in the right scope?
- [ ] Does the remote cache have proper read/write permissions and authentication?
- [ ] Are only trusted pipelines permitted to push to shared caches?
- [ ] Does each CI job have its own workspace when running concurrently?
- [ ] Are cache locking and dependency locking distinguished?
- [ ] Have first builds, rebuilds, and builds in another workspace been tested?
- [ ] Have outputs restored from cache been compared with freshly created outputs?
- [ ] Are the configuration cache and dependency cache understood for their separate purposes?

## Conclusion

Gradle has multiple caching mechanisms serving different parts of the build. Up-to-date checking skips tasks when workspace outputs remain valid. The build cache stores and restores task outputs by task identity and inputs. The configuration cache reuses configuration state and the task graph. The dependency cache stores metadata and artifacts from repositories. Cache locking protects shared cache data when multiple Gradle processes access it concurrently.

Reusing results is safe only when tasks fully declare inputs/outputs, produce deterministic results, handle paths and environments properly, and do not hide side effects. In CI, isolate workspaces for concurrent jobs, use remote caches with controlled access, and permit only trusted pipelines to write shared caches. Caching speeds up builds when the input/output contract is right; if the contract is wrong, caching can make bugs harder to detect.
