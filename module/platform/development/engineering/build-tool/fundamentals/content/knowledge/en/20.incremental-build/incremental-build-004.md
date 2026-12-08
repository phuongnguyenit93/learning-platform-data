# Dependency cache and build output cache

Gradle has multiple mechanisms for storing data to reduce repetitive work across builds. When building a Java project, Gradle can reuse libraries already downloaded from repositories, recognize tasks that do not need to rerun, restore task outputs from the build cache, or reuse build configuration results.

These mechanisms are often collectively called "cache", but they store different kinds of data and solve different problems. To build fast while remaining reliable, distinguish between:

- **Dependency cache**: stores resolved/downloaded dependency metadata and artifacts.
- **Up-to-date checking**: checks whether existing task outputs remain valid for current inputs.
- **Build cache**: stores and restores task outputs based on the task's inputs and implementation.
- **Incremental task execution**: informs a task which inputs changed so it processes only what is necessary.
- **Configuration cache**: stores build configuration results to reduce configuration time on subsequent runs.

Each mechanism has its own scope and reuse conditions. Having a dependency in the cache does not mean a task already has outputs; a task being up-to-date does not mean outputs came from the build cache; and the configuration cache does not replace the build cache.

## 1. Overview of cache layers

A build can pass through multiple layers:

~~~text
Build invocation
      |
      v
Configuration phase
      |
      +--> Configuration cache
      |      Reuse configured build model
      |
      v
Task graph
      |
      v
Dependency resolution
      |
      +--> Dependency cache
      |      Reuse metadata and downloaded artifacts
      |
      v
Task execution
      |
      +--> Up-to-date checking
      |      Existing task outputs still valid?
      |
      +--> Build cache
      |      Restore outputs from a previous execution?
      |
      +--> Incremental execution
             Process only changed input items
~~~

| Mechanism | What does it store or track? | What work does it reduce? |
|---|---|---|
| Dependency cache | Module metadata, downloaded artifacts, and related resolution data | Avoids re-downloading dependencies from repositories when still valid |
| Up-to-date checking | Snapshots of task inputs/outputs and existing output state | Skips rerunning tasks if workspace outputs remain valid |
| Build cache | Task outputs keyed by a cache key | Restores outputs created in a previous build or on another machine |
| Incremental execution | Change information for inputs declared incremental | Processes only changed input items |
| Configuration cache | Build configuration / task graph results under compatibility rules | Reduces configuration phase duration |

A single build can use multiple mechanisms at once. For instance, Gradle uses the dependency cache to fetch JARs, the configuration cache to reuse the build model, and then recognizes compile tasks as up-to-date or restores outputs from the build cache.

## 2. Dependency cache: storing resolved metadata and artifacts

The dependency cache is the storage area Gradle uses to reuse dependency information across builds. It typically resides in Gradle User Home, under Gradle's cache directory.

The dependency cache can hold:

- Module metadata from Maven/Ivy repositories.
- Version information and dependency resolution results.
- Downloaded artifacts such as JARs, ZIPs, or library files.
- Repository metadata and dependency check statuses.
- Data produced during artifact transforms/processing.

Example declaration:

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.example:service-client:2.0'
}
~~~

When Gradle resolves a dependency for the first time, it fetches metadata and downloads required artifacts from the repository. In subsequent builds, Gradle can use data stored in the dependency cache rather than re-downloading everything.

### The dependency cache is not the build output cache

The dependency cache stores libraries consumed by the project. The build cache stores outputs produced by tasks.

Example:

- **service-client-2.0.jar** is downloaded from a Maven repository and resides in the dependency cache.
- **compileJava** generates class files in **build/classes/java/main**.
- The build cache can store the outputs of **compileJava** for another compatible build to restore.

The JAR in the dependency cache is an input to the compile task. The compiled class files are outputs of the task. These two pieces of data have different origins and reuse rules.

### The dependency cache is shared across projects

Projects sharing the same Gradle User Home can reuse downloaded artifacts if dependencies, repositories, and metadata match. This is helpful when multiple projects use the same library.

If project A and project B both need **service-client:2.0**, Gradle generally does not need to download two separate copies of the artifact simply because they belong to two different projects. However, resolution still obeys each configuration's repositories, metadata, variants, and dependency rules.

### Caching does not mean dependencies stay static forever

Gradle has caching policies for metadata and changing modules. For dynamic versions or changing modules, results may be rechecked after a period of time. Thus, a dependency already existing in the cache does not mean Gradle will always use the same metadata regardless of time or configuration.

## 3. Offline mode and refreshing dependencies

The dependency cache reduces network access, though Gradle may still need to contact repositories to check metadata or fetch artifacts not yet cached.

### Offline mode

You can instruct Gradle to use only cached data:

~~~shell
./gradlew build --offline
~~~

In offline mode, Gradle does not attempt to download new dependencies from repositories. If a required dependency or metadata is not yet in the cache, the build may fail with an unresolved dependency error.

Offline mode is useful when:

- The machine temporarily lacks network connectivity.
- You want to verify the build can use already-cached dependencies.
- The build environment has restricted repository access.
- You need to avoid network access intentionally during a run.

Offline mode does not populate the dependency cache and does not guarantee build success if the cache is incomplete.

### Refreshing dependencies

When you need Gradle to recheck dependency status from repositories:

~~~shell
./gradlew build --refresh-dependencies
~~~

Depending on metadata and artifact states, Gradle can recheck repositories and update necessary information. This option does not mean every JAR is always re-downloaded from scratch; Gradle can verify existing data and download only what is actually needed.

Use this option when you suspect cached metadata/versions are stale or a repository recently updated a changing module. Do not add it to every daily build because it increases repository checks and can slow builds down.

### Dynamic versions and changing modules

Dynamic versions such as **2.+**, **latest.release**, or modules marked changing may require rechecking according to cache policies.

Example:

~~~groovy
dependencies {
    implementation 'org.example:service-client:2.+'
}
~~~

Dynamic versions let Gradle pick a matching version at resolution time. Results can change between builds if the repository gains a new version and cache policies allow rechecking.

For builds requiring reproducibility, prefer explicit versions, dependency locking, and dependency verification where appropriate. If using changing modules, understand cache expiration durations and artifact release workflows.

### Do not confuse refresh with clean

**clean** deletes outputs generated by the project's build, typically the **build** directory. It does not mean the entire dependency cache in Gradle User Home is deleted.

**--refresh-dependencies** requests refreshing dependency resolution checks. It does not replace **clean** and is not a way to delete build outputs.

## 4. Up-to-date checking: keeping existing outputs when inputs are unchanged

Gradle can skip executing a task if existing outputs remain valid relative to task inputs and configuration.

For example, the **compileJava** task has source files, the compile classpath, and certain compiler options as inputs; its outputs are class files. If Gradle determines inputs have not changed and existing outputs still exist, the task can be marked **UP-TO-DATE**.

~~~text
First build
source + dependencies + compiler options
               |
               v
          compileJava
               |
               v
        class files created

Subsequent build
same inputs + valid existing outputs
               |
               v
          UP-TO-DATE
        skip task action
~~~

Up-to-date checking generally relies on input/output snapshots and task state in the current workspace. Gradle does not need to fetch outputs from a cache in this case because outputs are already present and valid.

### Conditions for a task to be up-to-date

Gradle needs to know:

- Which inputs affect the result.
- Which outputs the task owns.
- Whether current inputs/outputs have changed.
- Whether outputs still exist and are valid.
- Whether the task has side effects or state making skipping unsafe.

Tasks provided by standard Gradle plugins typically already declare suitable inputs/outputs. For custom tasks, developers must accurately declare properties using corresponding annotations and managed properties.

### What if outputs are deleted?

If a task's outputs no longer exist, Gradle cannot conclude the task is up-to-date merely because inputs did not change. The task must re-execute or restore outputs from the build cache if the task is cacheable and has a matching entry.

Example:

~~~shell
./gradlew clean
./gradlew compileJava
~~~

**clean** deletes outputs in the build directory. When running **compileJava**, Gradle normally has to recreate class files. If the build cache is enabled and has a valid entry, outputs can be restored instead of recompiling.

### UP-TO-DATE is not FROM-CACHE

These two task outcomes represent two different situations:

- **UP-TO-DATE**: existing outputs in the workspace remain valid; the task does not need to execute.
- **FROM-CACHE**: outputs were restored from the build cache, typically because the task lacked valid outputs in the workspace yet had a matching cache entry.

Both can avoid executing the task action, but the source of the outputs differs.

## 5. Build cache: storing and restoring task outputs

The build cache allows Gradle to reuse task outputs from previous executions. Cache entries are associated with a key representing the task's implementation and inputs.

If a task is configured as cacheable, Gradle can:

1. Compute a cache key from task properties that affect outputs.
2. Look up the corresponding entry in the local or remote build cache.
3. If a matching entry exists, restore outputs.
4. If not, execute the task.
5. Store outputs in the cache if task and cache configuration allow it.

~~~text
Task request
     |
     v
Calculate cache key
     |
     v
Look up build cache
     |
     +------ cache hit ------> Restore outputs
     |
     +------ cache miss -----> Execute task
                                  |
                                  v
                             Store outputs
~~~

### Build cache differs from up-to-date checking

Up-to-date checking reuses outputs already present in the workspace. The build cache reuses outputs stored in a cache, even if outputs are gone from the workspace or the build ran on another machine.

| Scenario | Observable result |
|---|---|
| Outputs exist and inputs unchanged | **UP-TO-DATE** |
| Outputs missing, cache has matching entry | **FROM-CACHE** |
| Outputs missing, cache has no matching entry | Task executes |
| Inputs changed, cache has entry for new inputs | Can be **FROM-CACHE** |
| Inputs changed, no matching entry | Task executes and may store new entry |

### The build cache can work across builds and machines

The local build cache resides on the machine. A remote build cache enables machines or CI agents to share outputs via a shared cache service.

Example:

- Developer A builds a commit and produces outputs.
- CI builds the same sources/inputs and can retrieve corresponding outputs from the remote cache.
- Developer B checks out the same commit and can restore cached outputs.

This works only when tasks are cacheable, inputs/implementations are equivalent, and cache key conditions align. A remote cache does not automatically make every task cacheable.

## 6. Enabling the build cache

The build cache can be enabled on the command line:

~~~shell
./gradlew build --build-cache
~~~

Or via a Gradle property:

~~~properties
org.gradle.caching=true
~~~

This property can be placed in **gradle.properties** according to project or environment policy. When enabled, Gradle uses the local build cache and a remote cache if configured.

Disable caching for a single invocation:

~~~shell
./gradlew build --no-build-cache
~~~

The **--no-build-cache** option is useful for comparing behavior or diagnosing cache issues. It does not delete stored cache entries.

### Local build cache

The local cache is typically managed by Gradle in Gradle User Home. It can be configured in the settings script:

~~~groovy
buildCache {
    local {
        enabled = true
        removeUnusedEntriesAfterDays = 30
    }
}
~~~

A different directory can be chosen if needed:

~~~groovy
buildCache {
    local {
        directory = new File(rootDir, '.gradle/build-cache')
    }
}
~~~

The specific location should be chosen based on repository structure and retention policies. A cache inside the repository can grow the working directory if unmanaged; a cache in Gradle User Home is typically shared across builds on the same machine.

### Remote build cache

A remote cache is useful when multiple developers or CI agents need to share outputs. Example HTTP cache configuration in **settings.gradle**:

~~~groovy
buildCache {
    remote(HttpBuildCache) {
        url = uri('https://cache.example.internal/')
        push = false
    }
}
~~~

This example illustrates only an internal endpoint; the real URL and authentication mechanism must be provided by the organization.

Writing to the cache can be enabled in trusted environments:

~~~groovy
buildCache {
    remote(HttpBuildCache) {
        url = uri('https://cache.example.internal/')
        push = true
    }
}
~~~

When using an authenticated cache, credentials should be supplied from a secret store or environment variables according to environment standards. Do not hard-code usernames/passwords/tokens in build scripts or commit them to the repository.

### Distinguishing read and write permissions

A common model:

- Developers and regular CI jobs are allowed to read the cache.
- Selected trusted CI jobs are allowed to write to the cache.
- Jobs running untrusted pull request code may be restricted from pushing.
- The cache server enforces clear authentication, partitioning, and retention policies.

Outputs restored from a remote cache participate in the build just like task outputs. Thus, the remote cache is a trust boundary. Allow only trusted sources to write to caches consumed by important builds.

## 7. Which tasks can use the build cache?

Not every task should be cached. Suitable tasks typically have deterministic outputs from declared inputs, without hidden state or out-of-contract side effects.

Commonly suitable examples:

- Compiling source code.
- Creating archives from declared inputs.
- Generating source code from schemas and configuration.
- Creating deterministic reports or metadata.
- Processing resources according to deterministic rules.

Examples generally unsuitable without special design:

- Tasks sending emails or notifications.
- Tasks publishing artifacts to repositories.
- Tasks deploying to servers.
- Tasks writing data to remote databases.
- Tasks depending on current time or undeclared external service state.
- Tasks producing non-deterministic outputs or unrestorable side effects.

If a task performs external side effects, restoring outputs from cache cannot replay those side effects. For example, a cache hit on a publish task cannot substitute for publishing to a repository. Such tasks should usually remain non-cacheable.

### Cacheability of custom tasks

For a cacheable custom task, the Gradle task type generally needs to be annotated with **@CacheableTask**. Inputs/outputs must be declared with appropriate annotations/properties.

Example:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class GenerateIndex extends DefaultTask {
    @InputDirectory
    abstract DirectoryProperty getSourceDirectory()

    @OutputFile
    abstract RegularFileProperty getIndexFile()

    @TaskAction
    void generate() {
        def source = sourceDirectory.get().asFile
        def destination = indexFile.get().asFile

        destination.parentFile.mkdirs()
        def names = source.listFiles()
            .findAll { it.isFile() }
            .collect { it.name }
            .sort()

        destination.text = names.join(System.lineSeparator())
    }
}
~~~

This is a simple example. In real tasks, all inputs affecting the result, required subdirectory handling, encoding, tool versions, and other parameters must be declared. Do not add **@CacheableTask** just to force Gradle to create cache entries; you must ensure outputs are reproducible from declared inputs.

### Non-cacheable tasks

A task can be annotated with **@DisableCachingByDefault** with a reason if cacheability is unsuitable. Some Gradle/plugin task types have their own caching policies.

If a task generates files whose output depends on undeclared environment variables, timestamps, or external services, cache entries may not accurately represent results. Fix the input/output model or keep the task uncached.

## 8. Accurate input/output declarations are the core requirement

The build cache and up-to-date checking are reliable only when Gradle knows all data affecting a task.

Common annotations:

| Annotation | Meaning |
|---|---|
| **@Input** | Scalar/configuration value affecting outputs |
| **@InputFile** | A single input file |
| **@InputFiles** | A collection of input files |
| **@InputDirectory** | An input directory |
| **@Classpath** | Classpath input with appropriate normalization |
| **@CompileClasspath** | Compile classpath normalized for compilation purposes |
| **@OutputFile** | Output file |
| **@OutputDirectory** | Output directory |
| **@Nested** | Object containing declared input/output properties |
| **@Internal** | Property excluded from input/output fingerprinting |
| **@LocalState** | Local state not cached as a task output |

Example of a task generating a report from source files and an option:

~~~groovy
@CacheableTask
abstract class BuildReport extends DefaultTask {
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSourceFiles()

    @Input
    abstract Property<String> getReportTitle()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void createReport() {
        // Generate the report using declared inputs.
    }
}
~~~

Here, the report depends on source files and the report title. If the task also depends on templates, tool versions, or other options, those must also be declared.

### Missing inputs produce wrong cache keys

Suppose a task also reads **rules.json** without declaring it as an input. When rules change, Gradle may still see the declared inputs unchanged and reuse old outputs.

As a result, the task may be marked up-to-date or achieve a cache hit even though outputs ought to change.

Principle: **all data affecting the result must be described in task inputs**. Do not rely on file paths, environment variables, system properties, or external state unknown to Gradle.

### Complete output declarations

A task must declare the outputs it owns. If a task writes files without marking them as outputs, Gradle cannot properly manage those files' state.

Outputs should reside in a build directory managed by the task/project. Avoid having two tasks write to the same output or having tasks overwrite developer source files.

## 9. Path sensitivity and cache portability

A task can produce identical outputs across two different workspaces, even when absolute paths to source files differ.

Example:

~~~text
Machine A: C:\agent\work\shop\src\Main.java
Machine B: D:\runner\checkout\shop\src\Main.java
~~~

If absolute paths are unnecessarily included as part of the input fingerprint, two equivalent builds may fail to share cache entries. Gradle provides normalization and path sensitivity mechanisms to describe how input paths affect results.

For file inputs, you can use:

~~~groovy
@InputFiles
@PathSensitive(PathSensitivity.RELATIVE)
abstract ConfigurableFileCollection getSourceFiles()
~~~

Some path sensitivity options:

- **ABSOLUTE**: absolute paths are meaningful to the task.
- **RELATIVE**: relative paths from the input collection root are meaningful.
- **NAME_ONLY**: only file names are meaningful.
- **NONE**: file content matters; paths have no effect.

Choose only normalization matching task logic. If a task genuinely needs absolute paths to produce outputs, never declare **NONE** or **RELATIVE** merely to increase cache hits.

### Classpath normalization

Classpaths have their own normalization rules. **@Classpath** and **@CompileClasspath** help Gradle fingerprint classpaths according to usage rather than treating every byte or path like a plain input file.

For example, compiler tasks typically do not need cache misses just because metadata or resources that do not affect the compile ABI changed. Using the right annotation ensures cache keys reflect what the task actually needs.

However, the annotation must match how the task uses the classpath. If a task reads resources or metadata inside JARs, compile-classpath normalization may not capture all needed inputs; pick the input model matching real behavior.

### Relocatable tasks

A task is designed to be relocatable when identical logical inputs produce identical outputs regardless of where the project is checked out. To achieve this:

- Avoid embedding absolute workspace paths in outputs when unnecessary.
- Use appropriate path sensitivity.
- Use Gradle-managed files/properties instead of reading paths from the environment.
- Do not depend implicitly on the current working directory.
- Declare toolchains and dependencies affecting results.
- Avoid reading files outside input collections.

Relocatability makes remote caches useful across CI machines and developer workstations.

## 10. Incremental task execution vs. build cache

Incremental execution allows a task to process only the changed portion of inputs rather than reprocessing the entire dataset. The task still executes, but receives information about which files were added, modified, or removed.

For example, a task analyzing thousands of files may need to process only files changed since the previous run. This differs from the build cache:

- The build cache can restore a task's entire output from cache.
- Incremental execution runs the task action and processes the changed portion.
- Up-to-date checking can skip the task action completely if nothing changed and outputs remain valid.

### InputChanges and incremental file inputs

In custom tasks, you can declare incremental file collections and accept **InputChanges**:

~~~groovy
import org.gradle.work.InputChanges

@Incremental
@InputDirectory
@PathSensitive(PathSensitivity.RELATIVE)
abstract DirectoryProperty getSourceDirectory()

@TaskAction
void process(InputChanges changes) {
    changes.getFileChanges(sourceDirectory).each { change ->
        switch (change.changeType) {
            case ADDED:
            case MODIFIED:
                // Process the changed file.
                break
            case REMOVED:
                // Remove the derived output for the removed file.
                break
        }
    }
}
~~~

This snippet illustrates the mechanism. Tasks must design outputs corresponding to each input and handle deleted files as well. Processing only new/modified files without removing derived outputs of deleted files leaves stale results behind.

Incremental tasks still need to support initial runs, when Gradle lacks suitable input history or a full run is requested. Tasks must have a safe execution path for cases where incremental updates cannot be performed.

### When is incremental execution useful?

Suitable for work such as:

- Analyzing individual source/resource files.
- Generating separate outputs per input file.
- Building an index from a large set of files.
- Transforming many independent files.
- Updating metadata based on changes to individual files.

Not every task benefits. If outputs depend on the entire input set or the cost of determining changes outweighs reprocessing, full execution may be simpler and faster.

## 11. Configuration cache is a separate mechanism

The configuration cache stores build configuration results, including information needed to reuse the build model and task graph on the next compatible run.

Enable via command line:

~~~shell
./gradlew build --configuration-cache
~~~

Or configure in **gradle.properties**:

~~~properties
org.gradle.configuration-cache=true
~~~

The configuration cache reduces configuration phase time. It does not store dependency JARs like the dependency cache and does not store task outputs like the build cache.

| Mechanism | Reused data |
|---|---|
| Dependency cache | Dependency metadata and artifacts |
| Build cache | Task outputs |
| Configuration cache | Build configuration results |
| Up-to-date checking | Existing task outputs when inputs are unchanged |

A build can enable both the configuration cache and the build cache. However, tasks/plugins must be configuration-cache compatible; accessing the Project model or improper mutable state inside task actions can prevent the build from storing/reusing the configuration cache.

### Do not use configuration cache to solve missing outputs

If a task needs an output file from another project, declare dependencies/inputs/outputs properly. The configuration cache does not automatically infer a producer task from a hard-coded path and does not guarantee that file exists.

### Configuration cache and dependency resolution

The configuration cache can store certain configuration information related to dependency resolution as supported by Gradle, but dependency artifacts still belong to the dependency cache. Both caches cooperate while having separate lifecycles and purposes.

## 12. Clean, rerun, and diagnostic options

Commonly used command-line options:

| Option | Effect |
|---|---|
| **--build-cache** | Enables the build cache for the run |
| **--no-build-cache** | Disables build cache usage during the run |
| **--offline** | Uses cached dependencies only; does not access repositories |
| **--refresh-dependencies** | Checks/refreshes dependency resolution state |
| **--rerun-tasks** | Forces selected tasks to re-execute, bypassing up-to-date checking |
| **--dry-run** | Shows scheduled tasks without running normal task actions |
| **--info** | Provides additional information about task execution/caching |
| **--debug** | More detailed logs for deep investigation |

### --rerun-tasks does not mean clearing caches

~~~shell
./gradlew build --rerun-tasks
~~~

This option asks Gradle to rerun selected tasks instead of skipping them as up-to-date. It does not automatically delete the dependency cache or the entire build cache.

When the build cache is enabled, behavior should be read alongside cache and task options. If the goal is to verify task actions actually execute, combine **--rerun-tasks** with **--no-build-cache** to exclude restoring outputs from cache.

### clean and the build cache

~~~shell
./gradlew clean build --build-cache
~~~

**clean** deletes project outputs. When subsequent tasks run, Gradle can restore outputs from the build cache if matching cache entries exist; otherwise, tasks execute.

This is a common way to test build cache reusability after workspace outputs are cleared. Keep in mind that **clean** can delete many outputs, so avoid running it while another process needs those files.

## 13. Reading task outcomes and cache logs

Gradle displays task outcomes in the console/log. Important statuses:

| Outcome | Meaning |
|---|---|
| **UP-TO-DATE** | Existing outputs remain valid given inputs; task need not run |
| **FROM-CACHE** | Outputs were restored from the build cache |
| **SUCCESS** | Task executed successfully |
| **NO-SOURCE** | Task had no matching sources/inputs to process |
| **SKIPPED** | Task was skipped due to a condition or status |
| **FAILED** | Task execution or processing failed |

Example:

~~~text
> Task :domain:compileJava UP-TO-DATE
> Task :app:compileJava FROM-CACHE
> Task :app:jar
~~~

This reads as:

- **:domain:compileJava** did not need to run because existing outputs are valid.
- **:app:compileJava** retrieved outputs from the build cache.
- **:app:jar** executed in this build.

Do not assume every task whose action did not run has the same reason. **UP-TO-DATE**, **FROM-CACHE**, **SKIPPED**, and **NO-SOURCE** are distinct statuses.

### Using --info to inspect cache behavior

~~~shell
./gradlew build --build-cache --info
~~~

Info-level logs can reveal whether a task was skipped as up-to-date, its cache key, cache entry lookups, cache hits/misses, or specific reasons a task was not cached. Exact log contents depend on the Gradle version and task/plugin.

If a task has no cache entry, check:

- Is the task type cacheable?
- Are all inputs/outputs declared?
- Are there non-deterministic or un-fingerprintable inputs?
- Is the task marked non-cacheable?
- Did inputs change between the two builds?
- Is the cache enabled and reachable?
- Does the remote cache have appropriate read/write permissions?

## 14. Remote cache and supply chain security

A remote build cache can dramatically speed up CI, but the cache server serves as an output provider for builds. If an untrusted actor can write outputs to a cache key consumed by trusted builds, restored artifacts can affect build outcomes.

Operational principles:

- Allow only trusted CI jobs to push to the cache.
- Restrict write permissions by branch/repository/environment.
- Developers and regular jobs may need only read access.
- Protect endpoints and credentials.
- Do not write secrets into inputs, logs, or cache entries.
- Do not share caches between builds with unequal trust policies.
- Use dependency verification and artifact repository controls for external dependencies.
- Monitor the cache server, retention, and access permissions.

### The build cache does not replace dependency verification

The build cache stores task outputs; dependency verification checks the integrity/authenticity of dependency artifacts per verification configuration. The two mechanisms protect different things.

For example, dependency verification can verify checksums or signatures of downloaded JARs. The build cache can store compile task outputs produced from sources and those dependencies.

A cache hit does not mean Gradle just downloaded and re-verified every dependency. Manage dependency verification and cache policies according to your organization's security requirements.

## 15. Why do cache misses happen?

A cache miss is not necessarily an error. It means Gradle could not find reusable outputs for the current task/inputs.

Common causes:

| Cause | Consequence |
|---|---|
| Source or resource changed | Different cache key |
| Compiler option changed | Output may differ, requiring task execution/different cache entry |
| Dependency/classpath changed | Task inputs changed |
| Task implementation changed | Cache key may change |
| An undeclared input | Risk of wrong cache hit rather than cache miss; fix task model |
| Task is not cacheable | Cache entries are neither created nor restored |
| Outputs not declared properly | Gradle does not manage outputs as needed |
| Absolute path affects fingerprint | Cache is not shared well across workspaces |
| Remote cache unreachable | Gradle cannot read/write remote entries |
| Entry was evicted | Cache miss despite a previous entry having existed |
| Cache key differs due to toolchain/environment | Previous entry cannot be reused |

### Cache misses due to changed inputs are correct behavior

If source code or dependencies genuinely changed, the task must re-execute or use a cache entry matching the new inputs. The goal is not to force every task to be **FROM-CACHE**, but to ensure tasks run only when needed and outputs are reused when genuinely equivalent.

### Avoid missing inputs in cache keys

Cache misses make builds slower, yet are usually safe. False cache hits caused by missing inputs can produce hard-to-detect broken outputs. When designing custom tasks, prioritize correctness and completeness of inputs before optimizing cache hit rates.

## 16. Example build flow across multiple runs

Suppose a build consists of:

~~~text
:domain:compileJava
:domain:jar
:app:compileJava
:app:test
:app:jar
~~~

### First run on machine A

- Dependencies not yet in dependency cache: Gradle downloads artifacts.
- Compile tasks lack outputs/cache entries: execute.
- Jar tasks lack outputs/cache entries: execute.
- Outputs of cacheable tasks can be stored in the local/remote build cache.

### Second run in the same workspace

- Dependency metadata/artifacts are reused if still valid.
- If inputs are unchanged and outputs exist, tasks can be **UP-TO-DATE**.
- Tasks do not need to read the build cache if local outputs remain valid.

### After clean on the same machine

- Project outputs are deleted.
- The dependency cache may remain intact.
- If the build cache has matching entries, cacheable tasks can be **FROM-CACHE**.
- Tasks without cache entries must re-execute.

### On machine B with a different workspace

- Machine B's dependency cache may or may not already have the libraries.
- The remote build cache can provide task outputs if cache keys are compatible.
- Non-relocatable tasks or improperly fingerprinted input paths may be unable to reuse entries from machine A.
- Non-cacheable tasks still have to execute.

### After modifying a source file

- The dependency cache generally does not need to re-download just because a source file changed.
- Related compile tasks may need to rerun or restore cache entries for the new inputs.
- Downstream tasks may rerun if upstream outputs changed.
- Tasks not depending on changed outputs can remain up-to-date.

This flow shows that the dependency cache and build cache can work together while not directly depending on each other.

## 17. Cache anti-patterns

| Anti-pattern | Why it is harmful | Resolution |
|---|---|---|
| Reading files outside declared inputs | Gradle does not know the data affects outputs | Declare the files as inputs |
| Using current time in a cacheable task | Identical inputs can produce different outputs | Declare time value or do not cache the task |
| Task writing into another project's directory | Unclear ownership/outputs, prone to conflicts | Write outputs into space owned by the task |
| Two tasks writing the same file | Race conditions and non-deterministic cached outputs | Each output has one producer |
| Caching side-effecting publish/deploy tasks | Cache hit skips publishing/deploying | Keep side-effecting tasks non-cacheable |
| Marking cacheable to force speedup | Outputs may be reused incorrectly | Cache only tasks deterministic from declared inputs |
| Hard-coding absolute paths | Reduces relocatability | Use layout/providers and appropriate path sensitivity |
| Ignoring task cacheability warnings | May hide incomplete inputs/outputs | Read reasons and fix task model |
| Deleting all of Gradle User Home for every error | Wastes re-download time and loses shared caches | Diagnose the right cache layer first |
| Using **--refresh-dependencies** for task output bugs | Does not address build cache/task inputs | Inspect task outputs/cache at the right layer |

## 18. Diagnostic workflow when a build does not use caching as expected

When a build is slow or tasks keep executing, trace through these steps:

1. **Identify slow tasks**: see which tasks take time and which project/source set they belong to.
2. **Identify the cache layer**: is the issue re-downloading dependencies, slow configuration phase, rerunning tasks, or missing build cache hits?
3. **Check outcomes**: **UP-TO-DATE**, **FROM-CACHE**, **SUCCESS**, **SKIPPED**, or **NO-SOURCE**.
4. **Enable suitable logs**: use **--info** to observe dependency/cache behavior.
5. **Check inputs/outputs**: confirm the task declared all data affecting outputs.
6. **Check cacheability**: does the task support build caching and are there any reasons disabling it?
7. **Check relocatability**: do input paths, absolute paths, and environments cause cache keys to differ across machines?
8. **Check the cache service**: remote endpoint, credentials, network, and push/pull permissions.
9. **Compare two controlled builds**: run the same commit, toolchain, and configuration to distinguish valid cache misses from inconsistent setups.
10. **Verify results**: restored outputs must be equivalent to outputs produced by executing the task from the same inputs.

Useful commands:

~~~shell
./gradlew build --info
./gradlew build --build-cache --info
./gradlew clean build --build-cache --info
./gradlew build --no-build-cache --rerun-tasks
./gradlew build --offline
./gradlew build --refresh-dependencies
~~~

Do not mechanically run all options together. Each command tests a different hypothesis; pick commands based on the cache layer under investigation.

## 19. Quick comparison table of mechanisms

| Mechanism | Data | Scope | When reused? | Common commands/configs |
|---|---|---|---|---|
| Dependency cache | Dependency metadata and artifacts | Gradle User Home / repository cache | Dependency resolution remains valid | **--offline**, **--refresh-dependencies** |
| Up-to-date checking | Existing outputs and input/output snapshots | Project workspace | Inputs unchanged and outputs valid | Default; **--rerun-tasks** to force run |
| Local build cache | Task outputs | Local machine | Cache key matches and task cacheable | **--build-cache** |
| Remote build cache | Shared task outputs | Multiple machines/CI | Cache key matches and access permitted | **buildCache { remote(...) }** |
| Incremental execution | Input changes | Specific task | Task supports change-set processing | **InputChanges**, **@Incremental** |
| Configuration cache | Configuration/build model results | Gradle User Home | Compatible build configuration | **--configuration-cache** |

## 20. Workflow for selecting and configuring caches

When wanting to speed up a build, identify the goal first:

- **Time spent downloading libraries**: inspect repositories, dependency cache, offline mode, dynamic/changing versions, and dependency verification.
- **Tasks repeating in the same workspace**: inspect up-to-date checking and inputs/outputs.
- **Tasks running across workspaces/CI agents**: inspect build cache, remote cache, and relocatability.
- **Tasks processing large file sets**: consider incremental execution.
- **Slow configuration phase**: inspect configuration cache and plugin/build logic compatibility.

Then proceed in order:

1. Measure build time and identify expensive phases/tasks.
2. Choose the cache layer addressing the actual bottleneck.
3. Fully declare inputs/outputs before enabling caching for custom tasks.
4. Enable the local build cache and verify cache hits on subsequent runs or after clean.
5. If multiple machines need to share outputs, configure a remote cache with clear read/write permissions.
6. Verify tasks are relocatable and free of hidden-state dependencies.
7. Observe task outcomes and logs to understand reasons for cache hits/misses.
8. Verify cached outputs match freshly generated outputs from the same inputs.
9. Isolate dependency cache, build cache, and configuration cache when diagnosing errors.

Effective caching does more than make builds faster. It must ensure outputs are reused correctly when inputs are equivalent, and tasks re-execute when data affecting results changes. The dependency cache saves Gradle from unnecessarily re-downloading libraries; up-to-date checking retains valid local outputs; the build cache shares task outputs; incremental execution processes changed input subsets; and the configuration cache cuts configuration overhead.
