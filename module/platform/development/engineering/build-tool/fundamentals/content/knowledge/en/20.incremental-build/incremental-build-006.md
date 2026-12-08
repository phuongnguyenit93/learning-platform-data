# Local cache and shared remote cache

Building a Java project repeatedly can be time-consuming because the compiler, tests, generators, formatters, and other tasks must reprocess inputs encountered before. When multiple developers work on one repository or multiple CI jobs build nearby commits, some work is also repeated across machines. The build cache helps reuse task results when relevant inputs have not changed.

Gradle supports both a **local build cache** on the current machine and a **remote build cache** shared over the network. A local cache helps one machine reuse outputs from previous builds; a remote cache lets another machine or another CI job download outputs already produced and stored by an earlier build. When configured properly, builds can become substantially faster while still producing equivalent results.

To use caches safely, distinguish the build cache from the dependency cache, incremental builds, and up-to-date checking. Caching is trustworthy only when tasks fully declare inputs/outputs, behave deterministically, and do not depend on hidden state. A remote cache also requires read/write permission policies, data protection, and cache lifecycle management.

## 1. What problem does the build cache solve?

Suppose a project has tasks that generate Java code from schemas, compile sources, run static analysis, create JARs, and generate reports. When sources and configuration do not change, some tasks can produce the exact outputs created in a previous build. If a task is eligible for caching and the cache holds a corresponding result, Gradle can retrieve the stored outputs instead of re-executing the action.

~~~mermaid
flowchart TD
    A["Task needs to run"] --> B["Compute cache key from task and inputs"]
    B --> C{"Outputs exist in cache?"}
    C -->|Yes| D["Restore outputs"]
    C -->|No| E["Execute task"]
    E --> F["Store outputs in cache"]
    D --> G["Continue task graph"]
    F --> G
~~~

The cache does not store one shared result for all tasks. Each task has a cache key computed from its implementation and the inputs Gradle recognizes. If the key matches and a valid entry exists, outputs can be reused.

### 1.1. Benefits of a local cache

A local build cache fits when a developer switches back and forth between branches, reruns builds after changing only part of the source, builds multiple modules within the same repository, or runs tasks with expensive outputs such as compilation, code generation, and analysis. The local cache avoids recomputation on a single machine; it does not automatically share results with teammates' machines or other CI runners.

### 1.2. Benefits of a remote cache

A remote cache creates a shared repository of outputs. CI can build a new commit and store outputs of cacheable tasks; a developer who later checks out the same commit can download the corresponding outputs to their machine. Another CI job can also reuse those outputs.

A remote cache is especially useful when multiple CI jobs build branches or commits with largely identical inputs, many developers work in a large monorepo, or builds are distributed across ephemeral runners that do not retain local caches between runs. A remote cache reduces duplicate work across machines, but it does not replace dependency repositories or running non-cacheable tasks.

## 2. Distinguishing the build cache, dependency cache, and incremental build

Three concepts are commonly grouped together as "cache", yet they hold different data.

| Mechanism | Reused data | Purpose |
|---|---|---|
| Dependency cache | Resolved/downloaded dependency artifacts and metadata | Avoid re-downloading libraries from repositories |
| Up-to-date checking | Task outputs in the current workspace when inputs/outputs are unchanged | Skip tasks already completed and still valid |
| Incremental execution | Partial work inside a task when the changed subset can be identified | Process only affected data |
| Build cache | Task outputs stored by cache key | Restore outputs from a previous build, potentially from another machine |
| Configuration cache | Gradle build configuration results | Reduce configuration phase duration |

### 2.1. Dependency cache

The dependency cache stores library files and metadata resolved by Gradle/Maven. For example, a JAR from Maven Central can be stored in Gradle User Home or the local Maven repository so later builds need not re-download it. The dependency cache answers "Which libraries and metadata have already been downloaded?". It is not the output of compile or test tasks.

### 2.2. Up-to-date checking

Gradle compares the input/output state of a task against the previous run in the workspace. If the task is evaluated as up-to-date, Gradle skips the action and preserves existing outputs. This status normally appears in logs as UP-TO-DATE.

Up-to-date checking depends on outputs still residing in the workspace. Deleting the build directory or switching to a clean workspace removes those outputs; Gradle must then run the task or fetch outputs from the build cache if caching is enabled.

### 2.3. Incremental execution

An incremental task can process only changed inputs rather than reprocessing everything. For example, a compiler can compile only affected source files and related dependent sources. Incremental execution is a way for a task to do its own work more efficiently; it does not mean restoring full outputs from cache.

### 2.4. Build cache

The build cache stores task outputs keyed by cache key. When another workspace needs the same task with the same inputs, Gradle can restore outputs from the local or remote cache. In logs, tasks restored from cache typically display FROM-CACHE.

### 2.5. Configuration cache

The configuration cache stores build configuration results so Gradle does not have to reconfigure the entire build on every run. It differs from the build cache: the configuration cache does not store JARs or compile task outputs to share across machines.

Both mechanisms can be enabled independently:

    ./gradlew build --build-cache --configuration-cache

Each mechanism has its own compatibility conditions and limits. A build using the configuration cache does not mean task outputs are cached, and vice versa.

## 3. Gradle's local build cache

Gradle includes a local build cache based in Gradle User Home. When the build cache is enabled, cacheable tasks can read and write outputs to the local cache.

### 3.1. Enabling the local build cache

It can be enabled via a command-line option:

    ./gradlew build --build-cache

Or placed in gradle.properties:

    org.gradle.caching=true

Settings in the project's gradle.properties can be committed to apply to the whole team. Settings in Gradle User Home affect only that user's machine. Choose where to place configuration based on project policy.

Gradle's default local build cache usually resides in Gradle User Home, under the caches/build-cache-1 directory. You can configure the local cache location in settings when needed.

### 3.2. Configuring the local cache in settings.gradle

Example:

    buildCache {
        local {
            directory = new File(rootDir, '.gradle/build-cache')
            removeUnusedEntriesAfterDays = 14
        }
    }

This example places the cache inside the project directory. In practice, placing the cache inside the repository checkout is not always advisable: the cache can grow large, create many files, and must not be committed. Using a location inside Gradle User Home is usually better suited. Configure a directory inside the workspace only when there is a clear reason and it is excluded from version control.

### 3.3. Cache persistence across builds

A local cache helps when the workspace or cache persists. If CI runners are destroyed after every job, the local cache can also be lost. You can persist Gradle User Home across jobs, use a CI cache action to save/restore the cache directory, or use a remote build cache.

Do not arbitrarily cache all of Gradle User Home without understanding its contents and compatibility. Gradle User Home contains the dependency cache, Wrapper distributions, daemon state, transforms, and other data; each type has its own lifecycle policy.

### 3.4. Seeing whether tasks are cached

When running:

    ./gradlew build --build-cache

Logs may show these statuses:

- FROM-CACHE: outputs were retrieved from the build cache.
- UP-TO-DATE: existing outputs in the workspace remain valid.
- SUCCESS: task executed and succeeded.
- NO-SOURCE: task had no matching sources to process.
- SKIPPED: task was skipped due to a condition or configuration.

Not every task gets cached. Tasks with side effects, external state dependencies, or insufficiently accurate input/output declarations are not suitable for caching.

## 4. Cacheable tasks and cache keys

The build cache is safe only when outputs can be determined from declared inputs. Gradle needs to know what a task truly reads, what it creates, and which implementation produces the result.

### 4.1. Cache keys

A cache key is the identifier of a task execution with a specific set of inputs/implementation. Participating factors can include the task implementation and implementation classpath, task actions, names and values of input properties, contents of input files/directories after normalization, names and types of output properties, classpath snapshots or task-specific properties, Gradle version, and other information required by the caching mechanism.

If a properly declared input changes, the cache key changes. Old entries are no longer considered valid matches for the new input set.

### 4.2. Inputs must be fully declared

Suppose a task generates Java files from a schema. If the task reads the schema without declaring it as an input, Gradle may not realize the schema changed. The task may then be marked up-to-date or pull stale cached outputs.

A task type should describe inputs/outputs using suitable annotations/properties:

    abstract class GenerateSources extends DefaultTask {
        @InputFile
        abstract RegularFileProperty getSchemaFile()

        @Input
        abstract Property<String> getGeneratorVersion()

        @OutputDirectory
        abstract DirectoryProperty getOutputDirectory()

        @TaskAction
        void generate() {
            // Read schemaFile, use generatorVersion, and write outputDirectory.
        }
    }

This example illustrates task type structure. A real implementation must invoke the generator API, handle errors, and ensure deterministic output writes.

### 4.3. Outputs must be accurately declared

If a task writes a file without declaring it as an output, Gradle cannot fully manage output state. This undermines up-to-date checking and caching.

Conversely, do not declare a directory broader than necessary. If an output directory also contains user-created files or files from another task, cache restoration can overwrite or lose data not belonging to the task.

### 4.4. Tasks must behave deterministically

Given the same implementation and inputs, a cacheable task should produce the same outputs. If a task reads the current time, random numbers, hostname, network state, or remote data without declaring those values as inputs, the cache may return no-longer-valid results.

Unsuitable example:

    tasks.register('writeBuildTime') {
        outputs.file(layout.buildDirectory.file('build-info.txt'))
        doLast {
            def now = new Date()
            // Write current time to file.
        }
    }

This task produces output that changes based on execution time, even though declared inputs do not change. Do not cache it as a pure task if a timestamp is required in the output. Either declare the timestamp intentionally as an input, or separate time metadata from outputs meant for reuse.

### 4.5. Side effects must not be cached

Tasks that send emails, publish artifacts, deploy services, write to databases, or mutate external system state are generally unsuitable for the build cache. On a cache hit, Gradle may restore outputs without running the side effect; that behavior is not equivalent to performing the publish/deploy operation.

Cache only tasks producing deterministic outputs. Side-effecting operations should be separate tasks and not treated as pure reusable outputs.

## 5. Cacheability in Gradle tasks

Built-in Gradle and plugin tasks can be marked cacheable. For custom tasks, `@CacheableTask` can be used when the task meets the conditions.

Example:

    @CacheableTask
    abstract class NormalizeSchema extends DefaultTask {
        @InputFile
        @PathSensitive(PathSensitivity.RELATIVE)
        abstract RegularFileProperty getInputSchema()

        @OutputFile
        abstract RegularFileProperty getOutputSchema()

        @TaskAction
        void normalize() {
            // Read inputSchema and write outputSchema.
        }
    }

@CacheableTask tells Gradle the task's outputs can be stored and reused. The annotation does not automatically make the task safe; developers must still fully declare inputs/outputs and guarantee deterministic actions.

### 5.1. @DisableCachingByDefault

Some tasks may be marked non-cacheable by default because Gradle/plugins cannot guarantee determinism or require users to opt in deliberately. If a task carries the @DisableCachingByDefault annotation, understand why before overriding the policy.

Do not enable caching just to increase the count of FROM-CACHE tasks. The goal is correct results and faster builds, not a high cache hit rate at all costs.

### 5.2. Input normalization and path sensitivity

Two workspaces may reside at different paths, e.g., a runner at /home/runner/work/project and a developer machine at /Users/dev/project. If a task only needs file contents relative to the input root, absolute paths should not produce different cache keys.

Gradle supports normalization and PathSensitivity to determine how paths participate in input fingerprints. Common levels include:

- ABSOLUTE: the absolute path is part of the input.
- RELATIVE: the relative path inside the input root is used.
- NAME_ONLY: only the file name is considered.
- NONE: paths do not participate; only file contents.

Choose normalization based on the task's actual semantics. If a task uses directory structure, using NONE or NAME_ONLY can cause the cache key to omit necessary information and return wrong outputs. If a task depends on absolute paths, using RELATIVE can cause the cache to reuse invalid outputs.

### 5.3. Classpath normalization

For tasks taking a classpath, JAR order or contents can affect results. Gradle provides classpath normalization/snapshotting mechanisms to avoid unnecessary cache misses when changes do not affect results as processed by the task. Do not manually ignore metadata or classpath files if the task actually relies on them.

## 6. How does a remote build cache work?

A remote build cache is a service or backend that stores cache entries and lets multiple Gradle clients access them.

~~~mermaid
flowchart TD
    A["Developer workstation"] --> B["Local cache"]
    C["CI runner A"] --> D["Remote build cache"]
    E["CI runner B"] --> D
    A <--> D
    B --> A
    D --> F["Stored task outputs"]
~~~

A client can check the local cache first; if no matching entry is found, Gradle can query the remote cache. When a task succeeds and cache writing is permitted, outputs can be pushed to the remote cache for other clients to use.

### 6.1. Reading and writing the cache are two separate permissions

Not every client should be allowed to write to the remote cache. A CI job running from an untrusted pull request could generate unsafe outputs or intentionally poison the cache. Many organizations configure:

- Developer workstations: read remote cache; write local cache.
- CI for trusted branches: read and write remote cache.
- CI for forks/untrusted pull requests: read-only cache access or no access to the shared cache.
- Release pipelines: read trusted cache, optionally write under specific policies.

A remote cache should separate read/write permissions. When supported by the backend, grant minimum necessary credentials to each runner type.

### 6.2. A remote cache does not replace a local cache

A local cache reduces network requests and keeps outputs close to the client. A remote cache shares results across clients. A build can use both: the local cache is checked first, and the remote cache acts as a supplemental source.

When the remote cache is unreachable, builds can continue using the local cache and executing missing tasks, depending on configuration/error policy. Decide explicitly whether the organization wants builds to fail on cache server errors or fall back so builds still complete.

### 6.3. Cache keys enable different clients to share outputs

Another runner may have a different workspace path, yet if the task implementation and normalized inputs are equivalent, cache keys can match. This is the foundation allowing remote caches to share outputs across machines.

If a task puts absolute paths, hostnames, or unstable environment values into inputs, cache keys can differ across runners and lower hit rates. If a genuinely important input is omitted, cache hits can return wrong outputs. Balance relocatability and correctness.

## 7. Configuring a remote build cache in Gradle

Gradle provides APIs to configure remote build caches in the settings file. Common backends can be an HTTP cache server or an integrated build platform service such as Develocity. Exact configuration depends on the backend and plugins used.

### 7.1. Configuring an HTTP remote cache

Groovy DSL example in settings.gradle:

    buildCache {
        local {
            enabled = true
        }
        remote(HttpBuildCache) {
            url = 'https://build-cache.example.com/cache/'
            enabled = true
            push = false
        }
    }

In this example, the client can read from the remote cache without writing to it. This suits developer machines or untrusted jobs. The URL is a placeholder; the actual backend must support Gradle's HTTP Build Cache protocol.

### 7.2. Granting push permission to trusted CI

Trusted CI can be configured to write to the remote cache:

    buildCache {
        local {
            enabled = true
        }
        remote(HttpBuildCache) {
            url = 'https://build-cache.example.com/cache/'
            enabled = true
            push = System.getenv('CI') == 'true'
        }
    }

This is a simplified example. In real systems, do not rely solely on a CI variable that an untrusted job can spoof. Use protected branch/event/identity conditions in the pipeline and supply write credentials only to trusted runners.

### 7.3. Configuring credentials

An HTTP remote cache may require authentication. Username/password can be sourced from environment variables or a secret store:

    remote(HttpBuildCache) {
        url = 'https://build-cache.example.com/cache/'
        credentials {
            username = System.getenv('BUILD_CACHE_USER')
            password = System.getenv('BUILD_CACHE_TOKEN')
        }
        push = false
    }

This example illustrates supplying credentials; confirm the backend and Gradle version support this authentication type. Do not commit tokens into shared settings.gradle or gradle.properties files. Do not print secrets to logs. Separate read tokens and write tokens if the backend supports it.

### 7.4. Separating configuration by environment

Some teams want to enable the remote cache in CI without requiring it on personal machines. You can use environment variables or Gradle properties to control the remote cache, ensuring the condition does not alter artifact content.

Example:

    def cacheUrl = System.getenv('BUILD_CACHE_URL')

    buildCache {
        local {
            enabled = true
        }
        if (cacheUrl != null) {
            remote(HttpBuildCache) {
                url = uri(cacheUrl)
                enabled = true
                push = false
            }
        }
    }

If settings vary by environment, log which cache configuration is active for diagnostics. A remote cache should be an optimization; a missing cache URL should never change product logic or make tasks return different outputs.

## 8. Cache strategies in CI

CI runners are often freshly provisioned or reused briefly. A runner's local cache can be lost after the job, so a remote cache can significantly improve speed.

### 8.1. CI producers and CI consumers

A pipeline can be split into:

1. A CI producer running on trusted branches, executing builds and pushing task outputs.
2. CI consumers running on other branches or pull requests, reading cached outputs.
3. Consumers pushing only if the event/branch is trusted by policy.

A remote cache lets consumers skip compilation/generation/analysis when matching outputs exist. Tasks depending on modified sources still have to run.

### 8.2. GitHub Actions example

Condensed workflow example:

    jobs:
      build:
        runs-on: ubuntu-latest
        steps:
          - uses: actions/checkout@v4
          - uses: actions/setup-java@v4
            with:
              distribution: temurin
              java-version: '21'
          - name: Build
            run: ./gradlew clean build --build-cache

This snippet only enables the build cache in Gradle; to use a remote cache, settings.gradle must configure the backend and credentials. If relying on the runner's local cache, effectiveness depends on whether the runner persists Gradle User Home across jobs.

### 8.3. Do not push cache entries from untrusted pull requests

A pull request from a fork can modify build scripts, task implementations, or generator code. If that job has permission to write to the shared remote cache, it can push entries later consumed by trusted builds.

Grant push permissions only to trusted workflows/branches. Untrusted jobs can skip using the remote cache, read the remote cache with a read-only token, or use an isolated cache namespace never consumed by trusted release builds.

Controlling cache write access is part of securing the software supply chain.

### 8.4. Cache namespaces and partitioning

Organizations may need to partition caches by project/repository, branch, source trust level, JDK/OS/architecture when those inputs affect outputs, or dev/test/release environments.

Gradle cache keys already reflect many task inputs, though separate namespaces help isolate permissions and lifecycles. Do not use namespaces to mask missing task input declarations.

## 9. Security and integrity of a remote cache

A remote cache holds outputs built from sources and dependencies. If an untrusted client writes a bad entry, other clients can restore that output without re-executing the task. Therefore, the remote cache must be treated as critical build infrastructure.

### 9.1. Least-privilege access

- Provision read-only credentials for developers and untrusted CI where appropriate.
- Grant write permissions only to trusted pipelines.
- Separate cache admin/purge permissions from regular build permissions.
- Rotate tokens according to organizational policy.
- Restrict network access and enable audit logging if supported by the backend.

### 9.2. Do not put secrets into cache keys or outputs

Tasks should not write tokens, passwords, or private keys into cached outputs. Cache entries may be shared more broadly than the original workspace. If outputs need sensitive configuration, supply secrets at runtime and do not cache files containing secrets.

Secrets can affect task results, yet secret values should not be declared as ordinary inputs if doing so exposes them in metadata/logs/cache keys. Design tasks to handle secrets safely and cache only non-sensitive outputs. If separation is impossible, do not cache that task.

### 9.3. Trusting cached outputs

A remote cache does not prove outputs are correct simply because they are stored in the backend. Correctness depends on task implementations, cache keys, input declarations, and write permissions. Only trusted builds should be allowed to produce shared entries.

If cache poisoning or abnormal outputs are suspected, disable reading from the remote cache within the affected scope, delete/invalidate entries via backend administration tools, run a clean build from trusted sources, and inspect audit logs. Do not continue releasing based on outputs of unknown origin.

## 10. Cache misses, cache hits, and common causes

A cache hit occurs when the client finds an entry for the required cache key and can restore outputs. A cache miss occurs when no matching entry exists or the entry cannot be used.

| Symptom | Possible cause | Resolution |
|---|---|---|
| No FROM-CACHE despite a previous build | Task is not cacheable or caching is disabled | Check task type and --build-cache |
| Cache miss between two machines | Differing input paths/normalization, JDK, plugins, or task implementation | Compare cache key inputs and environments |
| Task always reruns | Inputs change, outputs are deleted, or outputs are misdeclared | Check inputs/outputs and task action |
| Cache hit but wrong output | Omitted input or non-deterministic task | Fix task contract, invalidate buggy task cache, and rebuild |
| Remote cache unreachable | URL, DNS, TLS, auth, or backend outage | Check connectivity and permissions; define fallback policy |
| Developers can read but cannot push | Read-only token or push policy | Check write permissions of trusted identity |
| CI does not reuse cache | Fresh runner, different namespace, or remote cache disabled | Check settings and remote cache endpoint |
| Cache grows rapidly in size | Improper TTL/cleanup or many unshared keys | Configure retention and prune stale entries |

### 10.1. A cache miss is not necessarily an error

Cache misses happen normally when sources or inputs change. Tasks need to rerun and produce new outputs. Do not treat every cache miss as a bug to fix; the goal is hits on tasks with equivalent inputs, not forcing hits on every task.

### 10.2. A cache hit is not proof that a task is correct

A cache hit only means Gradle found outputs under a matching key. If a task lacks input declarations, the key does not fully represent the true state. Then a cache hit can reuse stale outputs.

### 10.3. Inspecting logs to distinguish statuses

Run:

    ./gradlew build --build-cache --info

Detailed logs can indicate whether tasks were evaluated as up-to-date, fetched from cache, or executed. When deeper investigation is needed, enable appropriate log levels and inspect cache backend logs if permitted. Avoid sharing logs containing credentials or sensitive paths.

## 11. Relocatability: sharing caches across different workspace paths

A major benefit of a remote cache is reusing outputs across machines with different workspace paths. For example, a runner builds in /home/runner/work/project while a developer builds in /Users/dev/project.

If a task puts absolute paths into its cache key or writes absolute paths into outputs, entries may not be reusable, or restored outputs may point to invalid locations.

### 11.1. Use relative paths where appropriate

For input files, pick an appropriate PathSensitivity. If a task cares only about contents and relative structure, declaring relative sensitivity keeps the cache key independent of the workspace root.

Example:

    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSourceFiles()

This illustrates a task type. Pick the sensitivity matching how the task uses paths.

### 11.2. Do not write absolute workspace paths into outputs

Generated files or manifests may inadvertently embed build machine paths. If those outputs are cached, another machine receives files containing invalid paths.

If paths are needed at runtime, determine them via runtime configuration or genuine inputs. If used only for logging/debugging, consider omitting them from cached outputs or normalizing to relative paths.

### 11.3. Different operating systems and architectures

Outputs can depend on OS or architecture, especially when tasks produce native binaries, files with differing line endings, or invoke system tools. Properties affecting outputs must be reflected in inputs/cache keys or cache namespaces.

Do not share outputs between Linux and Windows unless the task is designed to produce identical outputs across both. Use cache namespaces or platform-describing input properties when needed.

## 12. Caching for code generation, compilation, tests, and packaging tasks

Not all tasks share the same caching characteristics.

### 12.1. Code generation

Tasks generating code from schemas are strong cache candidates if schemas and all referenced files are declared as inputs, generator version/options/templates are declared, the output directory is accurately declared, the generator does not implicitly read network data or current time, and outputs contain no machine paths or uncontrolled random data.

If a generator fetches schemas from a URL that can change over time, download the schema into a versioned/checksummed file first, then pass that file as an input.

### 12.2. Java compilation

Gradle's JavaCompile task can cache outputs when input sources, classpath, compiler/toolchain, and options are managed. JDK/compiler versions, annotation processors, and compiler arguments can affect outputs.

If a custom task modifies class files after compilation without declaring things properly, compilation cache entries cannot represent the final result. Give each step its own task with clear inputs/outputs.

### 12.3. Unit tests

Tests can be cached in certain cases, but require caution. Tests reading external databases, current time, random data, network responses, or shared state can be non-deterministic. A cache hit may skip running tests against the current environment.

If tests are integration checks validating live system state, do not cache results blindly. Evaluate the test task, inputs, and side effects before enabling caching.

### 12.4. Static analysis

Analyzers can cache reports if sources, classpath, rule sets, analyzer version, and options are fully declared. If rule profiles are fetched from a server or depend on server state, version/pin profiles or declare suitable inputs.

### 12.5. Archives and packaging

Packaging tasks can be cached if input files, manifests, versions, timestamp policies, permissions, and archive options are declared. If an archive embeds the current build timestamp, outputs are no longer stable unless the timestamp is pinned as an input.

### 12.6. Publish and deploy

Publish/deploy tasks have external side effects and should not be cached like pure output-producing tasks. A cache hit will not automatically make new artifacts appear in a remote repository. Let publish tasks execute when requested and use caching for upstream compile/package steps.

## 13. Remote caches and Maven

Maven has a local repository cache for downloaded or installed dependencies/artifacts. This differs from Gradle's remote task-output build cache.

Traditional Maven core lifecycles do not provide the same built-in task-output build cache model as Gradle. External build cache extensions or services can be used depending on the ecosystem, though you must carefully evaluate the plugin/extension, Maven version, cached goal scope, and safety conditions.

### 13.1. A local repository is not a remote build cache

The ~/.m2/repository directory stores dependencies and artifacts by Maven coordinates. It saves Maven from re-downloading JARs/POMs, but does not let Maven pull another project's compile/test outputs from a shared cache.

### 13.2. CI caching for Maven

CI commonly caches the local Maven repository to cut dependency download times. For instance, a workflow might persist ~/.m2/repository across jobs. This is a dependency cache; compiler/test/package goals still execute according to the lifecycle unless a dedicated build cache extension is used.

When sharing a local repository cache across jobs, consider snapshot update policies, file locking/concurrency, storage size, and artifact safety. Never let a cache from an untrusted job become a trusted source of artifacts without verification.

### 13.3. Build cache extensions

If a Maven project uses a build cache extension, read the installed extension's documentation and determine which goals are cacheable, how keys and input fingerprints are computed, which local/remote cache backends are supported, how read/write and authentication are configured, how external files/environments/side effects are handled, and how caches are invalidated when plugins/extensions change.

Do not assume an extension behaves like Gradle. Each solution has its own caching model, limitations, and configuration.

## 14. Managing cache size and lifecycle

Caches can grow in size with task count, versions, branches, and input combinations. Cleanup policies are needed to keep storage costs and access times reasonable.

### 14.1. Local cache retention

Gradle's local cache can prune entries unused for a period of time. The removeUnusedEntriesAfterDays parameter can be configured for the local cache. Do not set retention too short or branches will frequently lose cache entries; nor keep every entry forever.

### 14.2. Remote cache retention

Remote backends usually have their own TTL, cleanup, or quota policies. You can keep entries longer for main branches and release builds, while expiring experimental or deleted branch caches sooner.

If the backend supports namespaces, quotas, and auditing, use them to manage caches by project/branch/trust level. Track total size and growth rate, cache hit/miss rates, stale unused entry counts, backend request latency/errors, and storage/transfer costs.

### 14.3. Intentional cache invalidation

When a task implementation is buggy, input declarations change, or cached data is suspect, entries may need invalidation. Prefer namespaces/retention or backend admin tools over wiping the entire cache for every project.

Changing a task implementation usually changes the cache key if Gradle detects the implementation fingerprint change. Still, if task logic depended on undeclared external inputs, keys may remain unchanged. When fixing a cacheability bug, consider invalidating stale entries so wrong outputs are not reused.

## 15. Measuring cache effectiveness

Do not evaluate caching solely by the count of FROM-CACHE tasks. Measure build times, cache transfer times, per-task cache hits/misses, and impact on stability.

Useful metrics include total build duration before/after caching, configuration and execution durations, cache hit rates by task group, uploaded/downloaded data sizes, remote cache request errors/timeouts, task execution time versus output restore time, and rebuilds triggered by invalid cached outputs.

A tiny task may cost less time to execute than to download outputs from a remote cache. In that case, caching the task may yield no benefit. A large compilation task or expensive generator usually offers higher cache value.

### 15.1. Start with expensive, deterministic tasks

Enable caching for built-in tasks or custom tasks whose inputs/outputs have been audited. Measure results before expanding. If cache hit rates are low, check whether tasks are truly cacheable, whether inputs change constantly, whether absolute paths or timestamps cause keys to differ across machines, whether plugins/JDKs/OSes differ, whether tasks declare excess inputs, and whether outputs are too large to fetch remotely.

### 15.2. Compare cold builds and warm builds

A cold build is a run with no matching outputs/cache entries yet. A warm build is a subsequent run able to reuse outputs. Measure both to understand initial and repeat durations.

When evaluating a remote cache, test on another workspace/runner to verify outputs actually transfer over the network. Rerunning in the same workspace may show only UP-TO-DATE or local cache hits without proving the remote cache works.

## 16. Diagnosing when caching fails to work or returns wrong outputs

### 16.1. Task is not cached

Check:

1. Is the build cache enabled via --build-cache or org.gradle.caching=true?
2. Is the task cacheable?
3. Does the task fully declare inputs/outputs?
4. Is there any reason disabling caching on the task?
5. Is the task running in the expected configuration/command?

### 16.2. Remote cache is unreachable

Check the backend URL, whether remote cache is enabled, read permissions, TLS/DNS/proxy/firewall, credentials, and backend compatibility with the Gradle HTTP Build Cache protocol.

### 16.3. Remote cache can be read but not written

Check push settings, write permissions, and runner identity. A read-only setup can function properly even when CI does not upload entries. Do not hand write tokens to every job just to raise cache hit rates.

### 16.4. Cache hit yet wrong result

This is more serious than a cache miss. Stop using the affected cache entry/task if necessary, run the task without caching to determine direct execution outputs, compare actual inputs against declared inputs, look for undeclared file/environment/network/time/random dependencies, fix the task implementation and input/output contract, invalidate stale entries if they could still be selected, and rerun from a clean workspace.

Do not work around it by adding a dummy input or wiping caches frequently. Fix the root cause preventing the cache key from representing the task's result.

### 16.5. Low cache hit rate between local and CI

Compare Gradle versions, plugin implementations, JDKs, compiler toolchains, build properties, path sensitivities, environment inputs, and dependency resolution. Real differences in inputs must trigger cache misses; differences that do not affect results should be normalized if the task can do so safely.

## 17. Safety principles when using shared caches

- Cache only tasks whose outputs are deterministic from declared inputs.
- Do not cache publish, deploy, or side-effecting tasks that cannot be replayed.
- Do not put secrets into cache entries, task outputs, or logs.
- Grant push permissions only to trusted CI/sources.
- Consider read-only cache access for developers and untrusted pull requests.
- Use HTTPS and proper authentication for remote backends.
- Monitor the backend, access permissions, storage usage, and cache hit rates.
- Have a way to invalidate cache entries when a task implementation or cached data is defective.
- Re-verify task cacheability after upgrading Gradle/plugins or changing generators.
- Never use caching to mask inaccurate input/output declarations.

## 18. Example local and remote cache strategy for a team

Suppose a team maintains a multi-module Gradle repository:

- Developers enable the local build cache to reuse outputs on their machines.
- Developers read the remote cache using read-only tokens.
- Main-branch CI has read and write access to the remote cache.
- Fork pull-request CI has read-only access or no shared cache access.
- Compilation, code generation, and static analysis tasks are cached once inputs/outputs are verified.
- Integration tests depending on live databases or APIs are not cached when current system state must be verified.
- Publish/deploy tasks always run according to release pipelines.

A settings.gradle file might configure:

    buildCache {
        local {
            enabled = true
        }
        remote(HttpBuildCache) {
            url = 'https://build-cache.example.com/cache/'
            enabled = System.getenv('BUILD_CACHE_ENABLED') == 'true'
            push = System.getenv('TRUSTED_CACHE_WRITER') == 'true'
            credentials {
                username = System.getenv('BUILD_CACHE_USER')
                password = System.getenv('BUILD_CACHE_TOKEN')
            }
        }
    }

This is an illustrative configuration. The TRUSTED_CACHE_WRITER and BUILD_CACHE_ENABLED variables must be set by protected pipeline definitions, not accepted arbitrarily from pull request inputs. Write credentials should be present only in trusted jobs; untrusted jobs must not receive write tokens even if build scripts request them.

In CI, you might run:

    ./gradlew clean build --build-cache

If clean deletes only project outputs without deleting the Gradle build cache, tasks can still restore outputs from the local/remote cache. Thus a clean build may still show FROM-CACHE; to measure a true cold build, use a clean cache directory/namespace or temporarily disable caching in a test environment.

## 19. Common misconceptions

| Misconception | Reality |
|---|---|
| Dependency cache and build cache are the same | One stores dependencies/metadata; the other stores task outputs |
| UP-TO-DATE means fetched from remote cache | UP-TO-DATE uses existing workspace outputs; FROM-CACHE is restored from build cache |
| Enabling --build-cache caches all tasks | Only cacheable tasks with valid inputs/outputs can use it |
| A remote cache stores dependency JARs | A remote build cache mainly stores task outputs; dependency repositories have their own role |
| A cache hit proves the task ran on the current machine | A cache hit skips the action and restores outputs produced in another build |
| Any test can be cached | Tests relying on external state/side effects may be unsafe to cache |
| A task with @CacheableTask is guaranteed safe | The annotation does not replace input/output declarations and determinism |
| A cache miss is always a configuration error | Changed inputs or missing entries are normal cache misses |
| Deleting caches frequently ensures correctness | Fix the task contract; deleting caches does not fix omitted inputs |
| Every CI job should push to the remote cache | Only trusted sources/runners should write to shared caches |
| Build cache and configuration cache are identical | One stores task outputs; the other stores configuration results |
| Maven local repository is a remote task cache | It primarily stores dependencies/artifacts by Maven coordinates |

## 20. Build cache rollout checklist

Before enabling caching broadly, confirm:

1. Which tasks have significant execution time and are suitable for caching?
2. Do tasks fully declare inputs, outputs, implementation, and normalization?
3. Do identical inputs always produce identical outputs?
4. Are there hidden dependencies on time, randomness, environment, network, or filesystem?
5. Do outputs contain absolute paths, secrets, or runner-specific data?
6. Where is the local cache stored and does it have suitable retention?
7. Does the remote backend have TLS, authentication, monitoring, and cleanup?
8. Who can read, who can push, and which jobs are considered trusted?
9. Can cache hits be verified across different workspaces/runners?
10. Is there a procedure to invalidate caches when bad outputs are found?
11. Does CI retain logs and reports to diagnose cache misses/failures?
12. Were build durations and cache transfer costs measured before and after rollout?

A local build cache helps one machine reuse task outputs; a remote build cache extends that reuse across multiple machines and CI jobs. Both mechanisms deliver value only when tasks have accurate inputs/outputs, deterministic behavior, and cache keys reflecting all factors affecting results. Distinguish them from the dependency cache, up-to-date checking, incremental execution, and the configuration cache. Remote caching further requires read/write access controls, output protection, and lifecycle management. By starting with expensive tasks, measuring real cache hits, and granting push access only to trusted pipelines, teams can shorten builds while preserving correctness and traceability.
