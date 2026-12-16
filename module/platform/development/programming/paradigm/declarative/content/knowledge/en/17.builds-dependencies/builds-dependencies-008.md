# Task Caching and Reproducibility

## 1. A Declarative Task Can Re-Run Without Repeating Every Step

In a build system, users typically describe tasks to complete: compiling source code, generating code, running tests, packaging artifacts, or generating documentation. The build engine constructs the dependency graph, determines which tasks must run, and coordinates execution order.

Example:

~~~text
Source files
    |
    v
Compile
    |
    v
Classes
    |
    +----------+
    |          |
    v          v
Unit tests   Package
                |
                v
             Artifact
~~~

If source code, compiler, options, and other inputs have not changed, compilation outputs may already exist from a previous run. The engine can skip execution or restore results from a cache.

This is the meaning of task caching: storing a task's outputs alongside the identity of inputs affecting the result so subsequent runs can reuse them.

Reproducibility is a deeper requirement. Given the same set of inputs and defined environment, the task must produce the same result according to published criteria. If a task depends on current wall-clock time, an undeclared file, a hidden environment variable, or mutable network data, the cache might return stale results when the task should have re-run.

Therefore, correct caching is not merely a speedup technique. It rests on an accurate contract between the task and the engine.

## 2. A Task's Contract: Inputs, Outputs, and Dependencies

A declarative task should describe at least:

- **Inputs:** data, files, parameters, toolchain, or configuration affecting the outcome.
- **Outputs:** artifacts or state produced by the task.
- **Dependencies:** tasks or resources required before running.
- **Action:** the execution procedure that produces outputs from inputs.

Example compilation task:

| Component | Example |
| --- | --- |
| Input files | Java source files |
| Input parameters | Compiler flags, source/target version |
| Toolchain | JDK compiler and version |
| Dependencies | Annotation processors, compile classpath |
| Outputs | Class files, generated sources |
| Action | Invoke compiler with declared configuration |

The engine needs to know all factors affecting outputs. If a task reads an additional configuration file that is not declared as an input, the engine may falsely conclude the task has not changed.

A contract can be represented as:

~~~text
Task = (Inputs, Parameters, Toolchain, Dependencies)
       -> Outputs
~~~

When the components on the left are completely identified and stable, the engine can compute the task's identity. If any factor is omitted, the cache key may fail to reflect the conditions that created the output.

## 3. Task Graphs and Dependency Relationships

Build engines typically construct a directed acyclic graph (DAG) from tasks and dependencies. A node is a task; an edge represents a prerequisite completion relationship.

~~~text
resolveDependencies
       |
       v
compileJava --------+
       |            |
       v            v
processResources  compileTestJava
       |            |
       +------v-----+
              |
              v
           test
              |
              v
           package
~~~

The graph enables the engine to:

- Run only tasks on the dependency path of the requested target.
- Execute independent tasks in parallel.
- Determine order from dependencies rather than line order in the build file.
- Identify which tasks have inputs or outputs to inspect.
- Reuse results per node rather than caching only the entire build.

Dependencies must be declared accurately. If `package` reads compilation outputs without depending on `compile`, the build may run out of order or fail to pick up new outputs. If unnecessary dependencies are declared, the engine may re-run unrelated tasks needlessly.

In Gradle, wire task outputs to task inputs via `Provider` or `TaskProvider` so Gradle infers dependency relationships. Using only `mustRunAfter` or `shouldRunAfter` for ordering does not automatically establish required dependencies.

## 4. How Does a Task Cache Work?

A general model:

~~~text
Task specification
      |
      v
Collect inputs and toolchain
      |
      v
Normalize metadata
      |
      v
Compute cache key / action key
      |
      v
Lookup cache
      |
      +---- Hit ----> Restore outputs
      |
      +---- Miss ---> Execute action
                          |
                          v
                   Collect outputs
                          |
                          v
                      Store cache
~~~

A cache key is typically a fingerprint derived from factors such as:

- Input file contents.
- Relative paths or path sensitivity rules.
- Parameter values.
- Classpaths or dependency artifacts.
- Compiler, toolchain, and tool versions.
- Command line or task configuration.
- Declared environment.
- Other input metadata included in the key by the engine.

The exact format and components of keys depend on the build engine. Do not assume a cache key is merely a hash of source files.

If two invocations share the same key, the engine treats them as the same computation under the contract. That is safe only if the task genuinely depends on no hidden data and produces deterministic outputs.

## 5. Cache Keys and Input Fingerprints

A fingerprint is a digest computed from an input. For files, the engine may use contents, path metadata, or a combination of properties.

Example:

~~~text
Input A: src/main/java/Order.java
Input B: compiler version 21
Input C: --release 21
Input D: dependency classpath fingerprint

Task key = HASH(A, B, C, D, task implementation)
~~~

If `Order.java` content changes, input A's fingerprint changes and the task key changes. If the compiler version changes, the task key must also reflect that difference because generated bytecode can differ.

### Path Sensitivity

Paths can affect outcomes. For instance, a compiler or generator might embed source filenames into outputs. In that case, paths are part of the inputs.

However, if a task only cares about file contents, putting absolute workspace paths into the key causes cache misses when the same repository is checked out in a different directory.

Common levels:

- Absolute path: full path affects the fingerprint.
- Relative path: path relative to a defined root affects the fingerprint.
- Name only: only the filename affects it.
- None: only file content is considered; paths have no effect.

No single choice fits every task. Choosing a lower path sensitivity than reality can produce false cache hits; choosing a higher one than needed reduces cache hit rates.

## 6. Cache Hit, Up-to-Date, and Incremental Build Are Three Distinct Concepts

These terms are often used interchangeably:

| Concept | Question | Behavior |
| --- | --- | --- |
| Up-to-date | Do current outputs still match inputs and task history? | Skips action because workspace outputs are already valid |
| Build cache hit | Is there a stored output for the same cache key? | Restores outputs from local or remote cache |
| Incremental build | Can only the changed portion of inputs be processed? | Recomputes only affected parts if the task supports incremental execution |

A task can be up-to-date without fetching from a cache. If outputs are deleted yet the cache has a result, the task can be restored from cache. An incremental compiler can run and recompile only changed portions rather than skipping the task entirely.

### Example Task Outcomes in Gradle

Gradle can report outcomes such as:

- `UP-TO-DATE`: workspace outputs are considered still valid.
- `FROM-CACHE`: outputs were retrieved from the build cache.
- `SUCCESS`: task executed and completed.
- `NO-SOURCE`: no matching sources to process.
- `SKIPPED`: task was skipped due to a condition or configuration.

Specific outcomes also depend on task type and Gradle version. Remember that `FROM-CACHE` is not synonymous with `UP-TO-DATE`.

## 7. Local Cache and Remote Cache

A **local cache** stores results on the developer's machine or current runner. It helps subsequent builds on the same machine avoid re-running tasks with existing results.

A **remote cache** lets multiple machines or CI runners share results:

~~~text
Developer A --------+
                    |
CI runner ----------+----> Remote Build Cache
                    |
Developer B --------+
~~~

If CI has already compiled a commit and stored outputs, another developer can pull those results when input keys match. Conversely, results from a developer machine could be reused by CI if trust policies allow.

Remote caches are especially valuable in ephemeral runner environments where local disks may be wiped after each job.

### Cache Reads and Writes

A cache can permit:

- Read-only: download results only.
- Write-only: upload results only.
- Read-write: both download and store.

Official CI may be granted write access; pull requests from untrusted forks should typically only read public or separately scoped caches. Who is allowed to upload must be treated as a security decision.

## 8. Gradle: Declaring Inputs and Outputs for Tasks

Gradle can cache task outputs when a task is appropriately annotated and declares accurate inputs/outputs. Example task generating a config file from a template:

~~~kotlin
@CacheableTask
abstract class GenerateConfig : DefaultTask() {

    @get:Input
    abstract val environmentName: Property<String>

    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val templateFile: RegularFileProperty

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val template = templateFile.get().asFile.readText()
        val result = template.replace(
            "{{environment}}",
            environmentName.get()
        )

        outputFile.get().asFile.apply {
            parentFile.mkdirs()
            writeText(result)
        }
    }
}
~~~

The task declares:

- `environmentName` as a scalar input.
- `templateFile` as an input file, using relative path sensitivity.
- `outputFile` as the generated file.
- `@CacheableTask` tells Gradle the task's outputs can be stored in the build cache when the task contract meets requirements.

The action reads declared inputs and produces the output. If the template or `environmentName` changes, the task key changes. If they do not change and outputs exist in the cache, Gradle can restore the file instead of re-running `generate()`.

### Registering the Task

~~~kotlin
tasks.register<GenerateConfig>("generateStagingConfig") {
    environmentName.set("staging")
    templateFile.set(layout.projectDirectory.file("config/app.template"))
    outputFile.set(layout.buildDirectory.file("generated/app.conf"))
}
~~~

In real builds, `environmentName` usually comes from defined and controlled configuration. Avoid reading random values or undeclared environment variables inside `TaskAction`.

## 9. Why Declaring Inputs/Outputs in Gradle Matters

Gradle needs input and output descriptions to:

- Determine whether a task is up-to-date.
- Compute cache keys.
- Plan task dependencies.
- Restore outputs from cache.
- Distinguish cacheable tasks from tasks with side effects.

If `TaskAction` reads a file without `@InputFile`, changes to that file will not necessarily change the task key. Gradle may return stale outputs.

If a task writes a file without `@OutputFile` or `@OutputDirectory`, the engine cannot properly manage the output for up-to-date checks and the build cache.

If a task sends an email, updates a ticket, or deploys directly to a server, treating it as a pure task with cacheable outputs is usually wrong. A cache hit could prevent the side effect from running on a new invocation even though the user asked to send or deploy again.

## 10. Gradle Task Cacheability and Side Effects

Tasks suited for the build cache generally have these traits:

- Outcomes are determined by declared inputs.
- Outputs can be regenerated or restored.
- They do not depend on undeclared external state.
- They have no side effects that must repeat every time the task is requested.
- Outputs do not contain unmodeled random data or execution timestamps.

Suitable examples:

- Compiling sources into class files.
- Generating sources from declared schemas.
- Creating archives from input files.
- Transforming documents from deterministic contents.

Examples usually unsuitable for caching like pure computations:

- Sending emails.
- Deploying a release to production.
- Creating tickets in external systems.
- Writing records to a shared database.
- Sending notifications expected on every workflow run.

You can split a workflow into two parts: a pure task producing cacheable artifacts, and a side-effecting deployment task governed by its own execution policy.

## 11. How Is the Gradle Build Cache Enabled?

The build cache can be enabled in `gradle.properties`:

~~~properties
org.gradle.caching=true
~~~

Or via a command-line option:

~~~bash
./gradlew build --build-cache
~~~

Depending on configuration, Gradle can use a local build cache and a remote build cache. Remote caches must be configured in build logic or settings, including endpoints, credentials, and push/pull policies.

Some tasks are not cached by default because safety is not guaranteed or they are not marked cacheable. Do not add `@CacheableTask` merely to boost cache hit counts; first verify the action is pure and all inputs are declared.

## 12. Bazel: Action Cache and Content-Addressable Storage

Bazel models builds as actions. An action receives input artifacts, a command, arguments, environment, and a toolchain, and produces output artifacts.

Two key concepts:

- **Action cache:** maps an action key to metadata of an executed result.
- **Content-addressable storage (CAS):** stores artifact contents keyed by content digest.

Model:

~~~text
Rule
 |
 v
Action (command + inputs + environment + toolchain)
 |
 v
Action key
 |
 +----> Action Cache ----> output digests
                           |
                           v
                    Content Addressable
                         Storage
                           |
                           v
                     Output bytes
~~~

The action cache records which result corresponds to an action key. CAS stores artifact bytes by digest. Separating these two layers allows action metadata and output contents to be shared, downloaded, and verified by hash.

### Bazel Rules and Explicit Inputs/Outputs

Conceptual rule example:

~~~python
def _generate_impl(ctx):
    output = ctx.actions.declare_file(ctx.label.name + ".txt")

    ctx.actions.run(
        executable = ctx.executable.generator,
        tools = [ctx.executable.generator],
        inputs = [ctx.file.template],
        outputs = [output],
        arguments = [
            ctx.file.template.path,
            output.path,
        ],
        mnemonic = "GenerateText",
    )

    return [DefaultInfo(files = depset([output]))]

generate_text = rule(
    implementation = _generate_impl,
    attrs = {
        "template": attr.label(allow_single_file = True),
        "generator": attr.label(executable = True, cfg = "exec"),
    },
)
~~~

The rule declares the template file, executable, and output. The `generator` attribute is configured to run in the execution configuration; `tools` places the executable in the action's tool inputs. Bazel can build the action graph and track required artifacts. A real rule must also declare any required environment via appropriate APIs while ensuring the generator reads no hidden files outside `inputs`.

### Remote Cache and Remote Execution

Remote caching allows downloading action results executed elsewhere. Remote execution goes further: the build system sends actions and inputs to remote workers for execution.

These two capabilities can work together, though they are not synonymous:

- Remote cache: finds and reuses existing results.
- Remote execution: distributes action execution to other machines.

A build can use a remote cache while still executing cache misses locally. It can also use remote execution and store results in a remote cache for subsequent builds.

## 13. Comparing Gradle and Bazel

| Aspect | Gradle | Bazel |
| --- | --- | --- |
| Execution unit | Task | Action created by a rule |
| Graph | Task graph | Action/target graph |
| Input/output description | Task properties and annotations | Rules declaring artifacts, tools, arguments |
| Cache | Local and remote build cache | Action cache and CAS |
| Incremental | Up-to-date checks, incremental task API | Re-analyzing action graph and reusing action outputs |
| Extensibility | Plugins and custom tasks | Rules and toolchains |
| Focus | Flexible, task-oriented build automation | Highly deterministic, hermetic build graph |

The two systems differ in terminology and implementation details. The shared principle is that results can be reused only when the engine confirms task identity and inputs are equivalent under the contract.

## 14. What Is a Reproducible Build?

A build is reproducible when identical controlled sources, dependencies, toolchains, and environments yield equivalent results under established criteria.

Two levels are commonly distinguished:

- **Functional reproducibility:** artifacts behave equivalently, even if bytes differ due to metadata or timestamps.
- **Bit-for-bit reproducibility:** output bytes are identical, typically verified by checksums.

Example:

~~~text
Build A: app.jar -> SHA-256 = abc...
Build B: app.jar -> SHA-256 = abc...

Both artifacts have identical checksums.
~~~

Bit-for-bit reproducibility is valuable for supply chain security, auditing, and artifact verification. Functional reproducibility remains valuable when output formats carry unstable metadata that does not alter behavior.

## 15. Determinism Is the Foundation of Safe Caching

A deterministic computation produces identical outputs when relevant inputs are identical.

~~~text
f(input) = output

If inputs are identical:
f(input) always returns the same output
~~~

A task can be non-deterministic if it:

- Reads current time.
- Generates UUIDs or random values without a declared seed.
- Relies on unstable file traversal order.
- Reads mutable network data.
- Relies on undeclared environment variables.
- Embeds absolute workspace paths.
- Uses the runner's machine locale or timezone.
- Depends on thread completion order.

If these factors affect outputs, they must be removed, pinned, or placed into the input contract. Otherwise, the task should not be cached as a pure computation.

## 16. Hermetic Tasks: Limiting External Environment Impact

A hermetic task is isolated so it depends only on declared inputs and specified tools. The goal is for identical inputs to produce identical results regardless of whether the task runs on a developer machine or a CI worker.

A poorly hermetic task:

~~~bash
#!/usr/bin/env bash
curl https://example.com/latest-schema.json -o schema.json
generator schema.json output.java
~~~

A `latest` URL can return different contents at two points in time. The downloaded file is also undeclared in the build graph prior to execution.

A better approach is fetching the schema in a dependency step with a fixed version or checksum, storing it as a defined artifact, and declaring that file as an input to the generator:

~~~text
Pinned schema artifact
        |
        v
Generate source task
        |
        v
Generated Java files
~~~

The source-generation task can now run offline with its existing inputs.

## 17. Common Sources of Non-Determinism

| Source | Risk | Mitigation |
| --- | --- | --- |
| Current time | Different timestamps across runs | Normalize timestamps or declare time as input |
| Random/UUID | Different output despite unchanged sources | Fixed seed or exclude from cacheable tasks |
| Filesystem order | Unstable file order | Sort lists by explicit rules |
| Locale | Different number/date formatting | Pin locale |
| Timezone | Different timestamps or dates | Pin timezone, typically UTC |
| Environment variables | Machines have differing variables | Declare and pass inputs explicitly |
| Network | Remote content changes | Pin versions, checksums, and pre-fetch |
| Parallel execution | Race conditions or write ordering | Eliminate shared mutable state, synchronize explicitly |
| Absolute paths | Artifacts contain workspace paths | Use relative paths or normalize |
| Archive metadata | Differing timestamps, owners, permissions | Normalize metadata during packaging |
| Toolchains | Differing compilers or linkers | Pin toolchains and versions |

Not every environmental factor must be pinned identically. What matters is identifying which factors genuinely affect outputs and modeling them in the contract.

## 18. Dependency Locking and Reproducibility

Declaring dependencies with version ranges can cause two builds to resolve different versions:

~~~kotlin
dependencies {
    implementation("org.example:library:1.+")
}
~~~

At a later time, version `1.8` might be superseded by `1.9`. Sources have not changed, yet the classpath and build result can change.

Dependency locking records resolved versions so subsequent builds use the exact same versions per lock state. In Gradle, dependency locking can be enabled per configuration or per project.

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

After resolving and writing lock state per project workflow, commit the necessary lockfiles so developers and CI share the same dependency graph.

Locking alone does not guarantee artifact repositories always serve the exact same bytes. You can complement it with dependency verification using checksums or signatures to verify artifact contents.

## 19. Pinning Toolchains and Plugin Versions

Builds depend on compilers, runtimes, plugins, and external tools:

- JDK version.
- Kotlin/Scala compiler version.
- Gradle wrapper version.
- Gradle plugin versions.
- Node, Python, or native compiler versions if used by the build.
- Container images or toolchain images.

If toolchains change, outputs can change even with unchanged sources. Builds should pin versions and use wrappers or explicitly configured toolchain resolvers.

Gradle Java toolchain example:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

This configuration specifies the major Java toolchain. For stronger reproducibility, CI environments also need explicit JDK resolution rules rather than letting each machine pick an arbitrary installation.

## 20. Environment Variables and System Properties

A task might inadvertently read:

~~~kotlin
val region = System.getenv("DEPLOY_REGION")
val buildLabel = System.getProperty("build.label")
~~~

If these values affect output without being declared, Gradle may omit them from fingerprints. The cache risks returning outputs created with a different region or build label.

Pass needed values as task properties:

~~~kotlin
@get:Input
abstract val deployRegion: Property<String>
~~~

and assign values from controlled configuration. For secrets, do not put raw secrets directly into cache keys or outputs; evaluate whether the task should be cached at all and use appropriate secret mechanisms.

If a secret affects output, omitting it from the input contract can cause false cache hits. Putting raw secrets into keys risks exposure or storage hazards. The solution is usually disabling caching on secret-dependent tasks or using a secure fingerprint per the system's security design.

## 21. Absolute Paths and Workspace Portability

A build might run in:

~~~text
/home/runner/work/project
D:\agent\_work\project
/workspace/project
~~~

If outputs embed the absolute path of the machine creating the artifact, bytes can differ. If cache keys also include absolute paths, machines cannot share results even with identical sources.

Ways to reduce path dependence:

- Use relative paths in metadata when possible.
- Normalize workspace roots.
- Avoid writing absolute paths into generated sources or archives.
- Pass explicit source roots and normalize before generating outputs.
- Choose `PathSensitivity` matching task semantics.

Do not exclude paths from fingerprints if paths actually affect output contents. In that case, model paths in a stable form, such as project-relative paths.

## 22. Archives and Timestamps

A JAR or ZIP file can contain timestamps, file ordering, permissions, and per-entry metadata. Two packaging runs with identical content but different timestamps can still yield different checksums.

For reproducible outputs:

- Sort entries in deterministic order.
- Normalize timestamps.
- Normalize owner/group/permissions if the format stores them.
- Avoid embedding current build time into manifests unless intentionally pinned.
- Use a stable packaging tool version.

For instance, a build might write `Build-Time` into a manifest. Two artifacts from different times then cannot be byte-for-byte identical. If timestamps are needed for auditing, consider storing them in release metadata outside the artifact or accepting that your reproducibility criterion is not byte-identical.

## 23. Cache Invalidation: When Are Previous Results No Longer Valid?

Cache invalidation occurs when the engine determines an entry is no longer applicable or should not be used.

A new cache key is produced when relevant inputs change. For example:

- Source files change.
- Compiler version changes.
- Build flags change.
- Dependency classpath changes.
- Toolchain changes.
- Declared environment inputs change.

Aside from key mismatches, cache entries can be removed due to eviction, TTL, capacity limits, or administrative policies. Remote caches can be invalidated by namespace or version.

Do not treat clearing the entire cache as the default fix for every bug. If a cache key is missing an input, wiping the cache only hides the problem temporarily; subsequent runs can still reuse wrong results.

## 24. False Cache Hits and False Cache Misses

Two major design mistakes:

**False cache hit:** the engine thinks inputs are identical while a factor affecting output actually changed. Old results are reused erroneously.

For example, a task reads `settings.local` without declaring it. The user edits the file; the cache key stays identical; the engine restores stale output.

**False cache miss:** the engine thinks inputs differ even though actual results would be equivalent. Work re-runs unnecessarily.

For example, a cache key includes absolute workspace paths even though the task uses only file contents. Developer A and CI have identical sources at different paths, preventing cache sharing.

| Case | Consequence | Fix |
| --- | --- | --- |
| False hit | Wrong or stale output | Declare every affecting input |
| False miss | Reduced cache efficiency | Normalize inputs and path sensitivity |

False hits harm correctness; false misses primarily harm performance. When choosing between the two, prioritize correctness.

## 25. Cache Poisoning and Trust Boundaries

A remote cache may be shared across many developers and CI runners. If an untrusted actor has permission to write outputs under a cache key that official builds will consume, they can cause builds to receive wrong artifacts.

This is the risk of cache poisoning.

Mitigations:

- Segregate caches by trust level or repository.
- Grant write access only to trusted CI.
- Do not allow pull requests from forks to write into release caches.
- Protect remote cache credentials.
- Use digests to verify artifact bytes.
- Control toolchains and build definitions.
- Log the provenance of cache entries if supported by the system.
- Maintain procedures to revoke or purge suspicious entries.

Hashes guarantee content matches a digest, but do not prove the artifact creator was authorized. Integrity and provenance are distinct concerns.

## 26. Caches Can Contain Sensitive Data

Outputs can contain:

- Generated configs with secrets.
- Test files containing customer data.
- Debug symbols or internal metadata.
- Build artifacts holding credentials due to misconfiguration.

Do not upload sensitive outputs to shared remote caches. Controlling read permissions on caches is just as important as write permissions because users can download outputs from another build.

Tasks producing secret-dependent outputs require special review. They may need caching disabled, caches isolated by environment, or artifacts stripped of secrets.

## 27. Remote Cache and CI Pipelines

A typical pipeline:

~~~text
Pull request
    |
    v
Resolve pinned dependencies
    |
    v
Build with remote cache (read)
    |
    v
Run tests
    |
    v
Trusted main branch build
    |
    +--> Read remote cache
    |
    +--> Execute cache misses
    |
    +--> Upload trusted outputs
~~~

Policies can differ between pull requests and the main branch:

- PRs from trusted contributors may be granted cache read access.
- PRs from forks only read publicly permitted caches.
- The main branch has upload privileges after successful builds and checks.
- Release pipelines can use isolated cache namespaces.

Do not grant write permissions to every job merely for convenience. Cache permissions must match source code and runner trust levels.

## 28. Cache Versioning and Namespaces

When changing build rules, toolchains, or output serialization, you may need to rotate namespaces or cache versions to avoid reusing stale entries built under an outdated contract.

A cache namespace can be tied to:

- Project or repository.
- Branch or trust domain.
- Toolchain generation.
- Build logic version.
- OS/architecture if outputs are platform-dependent.

There is no need to put everything into a namespace if the build engine already encodes it in keys. However, when semantic changes occur that old keys cannot reflect, namespace versioning acts as an additional safeguard.

## 29. When to Use Caching and When Not To

| Task type | Cache? | Reason |
| --- | --- | --- |
| Compile sources with fixed toolchain | Usually yes | Output determined by sources and configuration |
| Generate code from pinned schema | Usually yes | Explicit inputs and reproducible outputs |
| Package artifacts with normalized timestamps | Possible | Can be byte-for-byte reproducible |
| Pure unit tests with explicit inputs | Possible | Results reusable if tests have no hidden environment dependencies |
| Integration tests using external services | Evaluate carefully | External state may change |
| Send emails or notifications | No | Side effects must run per invocation |
| Deploy to production | Usually not cached as pure output | Must execute deployment actions and track state |
| Read real-time data | No unless data is snapshotted | Results vary outside the build graph |
| Generate artifacts containing secrets | No shared remote cache | Risk of exposure |

Test caching is a dedicated decision. A test can be treated as deterministic if all inputs and environments are modeled, though many integration tests depend on services, clocks, networks, or shared data.

## 30. Debugging When Caching Does Not Work

When a task always re-runs despite no changes:

1. Check whether the task is marked cacheable.
2. Check whether inputs and outputs are fully declared.
3. Inspect logs to see which input property changed.
4. Check absolute paths, timestamps, and environment.
5. Check whether the task action produces differing outputs each time.
6. Check whether dependencies or toolchains have floating versions.
7. Check whether the remote cache is reachable and holds an entry.

When a task hits the cache yet outputs appear stale:

1. Identify which undeclared file, env var, system property, or network input exists.
2. Compare cache keys between two runs.
3. Check whether outputs depend on working directory or wall-clock time.
4. Disable caching for one verification run.
5. Compare outputs from a clean build against cached outputs.
6. Fix the contract before wiping or rotating cache namespaces.

## 31. Diagnostic Tools in Gradle

Useful commands:

~~~bash
./gradlew build --build-cache --info
./gradlew build --no-build-cache
./gradlew generateConfig --rerun-tasks
~~~

- `--build-cache` enables using the build cache.
- `--no-build-cache` disables caching for a run for comparison.
- `--rerun-tasks` forces re-execution of selected tasks rather than relying on normal up-to-date status.
- `--info` provides additional details to investigate task outcomes and execution reasons.

Exact options may vary by Gradle version. Read logs for specific tasks rather than looking only at total build duration.

To verify that caching actually reuses results, run the same task twice under equivalent conditions, observe `FROM-CACHE` or `UP-TO-DATE`, and verify outputs. Deleting outputs between runs helps test cache restoration paths, provided it is done in an appropriate test workspace.

## 32. Testing Reproducibility

A verification procedure can follow:

1. Perform a clean checkout in workspace A.
2. Use the exact same commit and toolchain in workspace B.
3. Resolve dependencies from lockfiles and verify checksums.
4. Run builds with caching disabled in both workspaces.
5. Compare checksums of key artifacts.
6. If they differ, compare archive entries, timestamps, paths, and metadata.
7. Re-run with caching enabled to confirm restored outputs match clean builds.

Comparison example:

~~~bash
sha256sum build/libs/app.jar
~~~

On Windows, you can use `Get-FileHash` in PowerShell:

~~~powershell
Get-FileHash .\build\libs\app.jar -Algorithm SHA256
~~~

If outputs cannot be byte-for-byte identical due to intentional metadata, define functional equivalence criteria and verify against those criteria.

## 33. Build Cache, Dependency Cache, and Compiler Incremental Cache

Not every cache in a build is a task output cache:

| Cache | What does it store? | Purpose |
| --- | --- | --- |
| Dependency cache | Downloaded dependency artifacts and resolution metadata | Reduces network downloads and resolution |
| Task/build cache | Task outputs keyed by input fingerprints | Avoids re-executing tasks with matching results |
| Compiler incremental state | Analysis info or previously compiled units | Processes only affected sources |
| Configuration cache | Stored build configuration model under eligible conditions | Reduces Gradle configuration overhead |
| Operating system/page cache | File contents or pages in memory | Reduces physical disk I/O |

These caches have different lifecycles and invalidation conditions. Clearing the dependency cache is not the same as clearing the task cache; disabling the build cache does not necessarily disable incremental compiler processing.

## 34. Configuration Cache Is Not Build Cache

The Gradle configuration cache stores build configuration results to reduce configuration time on subsequent runs. The build cache stores task outputs.

A build can have:

- A configuration cache hit while tasks still execute.
- A build cache hit while build configuration must re-run.
- Both cache hits.
- Neither cache hit while tasks remain `UP-TO-DATE` from workspace outputs.

Distinguishing these two layers helps pinpoint the true bottleneck: configuration time, task execution time, or artifact download time.

## 35. Monitoring Cache Effectiveness

A build system should track:

- Cache hit rate per task or task group.
- Cache miss rate.
- Execution time on misses.
- Output download and unpacking time on hits.
- Cache size and eviction rate.
- Upload/download error rate.
- Count of uncacheable tasks and reasons.
- End-to-end build duration.

A high cache hit ratio does not guarantee faster builds. A very large output might take longer to download remotely than re-running a lightweight task. Compare restoration cost against execution cost.

Do not optimize solely for hit percentage. The goal is reducing total time and cost while preserving correctness, security, and reproducibility.

## 36. Checklist for Designing a Cacheable Task

Before enabling caching, verify:

1. Does the task fully describe its inputs?
2. Is every read file declared?
3. Are all parameters, dependencies, and toolchains affecting outputs fingerprinted?
4. Are outputs declared accurately?
5. Does the task read hidden data from environment, network, clock, or filesystem?
6. Are outputs deterministic?
7. Is path sensitivity appropriate?
8. Does the task have side effects that must run every time?
9. Can outputs be safely restored from cache without running the action?
10. Does the remote cache enforce proper read/write permissions?
11. Do outputs contain secrets or sensitive data?
12. Can the build be reproduced across two clean workspaces?
13. Are logs and tools available to explain cache hits/misses?
14. Are cache invalidation and namespace policies clearly defined?

## 37. Complete Example: Generating Documentation from a Version-Locked Schema

Suppose a project generates Java DTOs and API documentation from an OpenAPI schema stored in the repository. The generator task can declare:

| Input | Role |
| --- | --- |
| `openapi.yaml` | Source schema |
| `generator.jar` | Pinned code generation tool |
| `generator version` | Generator version |
| `packageName` | Package generation parameter |
| `Java target` | Language target version |

Outputs:

- Generated Java sources.
- Generated API reference.
- Generator metadata if needed.

Flow:

~~~text
Pinned OpenAPI schema
        |
        +------> Generator JAR (pinned)
        |
        +------> packageName / Java target
                     |
                     v
                Cache key
                     |
                     v
                Code generation
                     |
                     v
           Generated source + docs
                     |
                     v
                 Build cache
~~~

If the schema, generator, `packageName`, and Java target do not change, outputs can be fetched from the cache. If the generator version changes, the key must change. If the task reads an extra undeclared config file, results may be wrong when that file changes.

To improve reproducibility:

- Pin the generator artifact and checksum.
- Do not fetch schemas from a `latest` URL during task execution.
- Normalize output ordering.
- Do not embed current wall-clock timestamps into generated sources.
- Use stable relative paths.
- Test clean builds across two workspaces.
- Upload only outputs produced by trusted runners.

## Conclusion

Task caching reuses outputs when the engine determines a task shares the same input identity as a prior run. For that determination to be valid, tasks must fully declare inputs, outputs, dependencies, toolchains, and environments affecting outcomes. Gradle expresses this contract via task properties and cache annotations; Bazel expresses it via action graphs, action caches, and content-addressable storage.

Cache hits, up-to-date status, and incremental builds are distinct mechanisms. Reproducible builds require locked dependencies, pinned toolchains, deterministic tasks, and controlled environments. When hidden inputs, side effects, or non-determinism exist, caching can return wrong results. When cache keys, remote caches, write permissions, and clean-build verification are designed systematically, builds become faster while preserving correctness and verifiability.
