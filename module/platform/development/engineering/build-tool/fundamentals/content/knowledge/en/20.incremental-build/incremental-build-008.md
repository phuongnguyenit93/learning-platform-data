# Cache portability across directories, machines, and operating systems

The build cache helps reuse task outputs when inputs are equivalent. Its greatest benefit appears when a task can reuse results from an earlier build even if sources are checked out in a different directory or the build runs on a different machine. However, caching is safe only when tasks are designed so results do not depend on undeclared differences.

For example, two developers check out the same commit to:

```text
Machine A: /home/linh/work/order-service
Machine B: /workspace/ci/job-42/order-service
```

If a task only reads sources and produces an index file containing relative paths, results can be identical and shared via the build cache. If the task writes the workspace's absolute path into the output, the two builds produce different contents. If the task compiles native libraries, outputs can also depend on the operating system and CPU architecture.

Cache portability depends on three things:

- **Fully described inputs:** every value affecting outputs must be declared.
- **Properly normalized inputs:** file paths and contents are fingerprinted at the needed granularity, independent of checkout location when location is not meaningful.
- **Genuinely compatible outputs:** tasks do not generate machine/OS-dependent outputs while cache keys fail to distinguish those environments.

## 1. What is the build cache?

The Gradle build cache stores outputs of cacheable tasks. When a task is requested to run, Gradle computes a key from the task implementation, actions, input properties, normalized file inputs, and related information. If the cache has outputs for that key, Gradle can restore outputs rather than re-executing the task.

General flow:

```text
Task is requested
       |
       v
Collect task implementation and inputs
       |
       v
Fingerprint / build cache key
       |
       v
Look up outputs in cache
       |
       +---- Entry exists ----> Restore outputs (FROM-CACHE)
       |
       +---- Missing ---------> Execute task
                                  |
                                  v
                            Store outputs in cache
```

A cache key is useful only if it accurately reflects everything that can change outputs. If a task silently reads hostnames, environment variables, absolute paths, or external files without declaring them, Gradle may reuse old outputs for a different environment and produce wrong results.

### 1.1. `UP-TO-DATE` vs. `FROM-CACHE`

Gradle has two mechanisms that are often confused:

| Status | Meaning |
|---|---|
| `UP-TO-DATE` | Existing outputs in the project still match recorded inputs; task need not rerun |
| `FROM-CACHE` | Outputs were restored from the build cache because the cache key matched |
| `SUCCESS` | Task executed and completed successfully in this run |
| `NO-SOURCE` | Task had no matching source inputs to process |

`UP-TO-DATE` typically uses outputs already present in the current workspace. `FROM-CACHE` can pull outputs from local or remote caches, even in a fresh workspace lacking prior outputs.

The `clean` command deletes outputs inside the project's build directory, but does not delete the entire Gradle build cache in Gradle User Home. After `clean`, tasks can still be restored from cache.

## 2. Distinguishing Gradle's cache types

Gradle has multiple cache types serving different purposes.

| Cache type | What does it store? | Shares task outputs across workspaces/machines? |
|---|---|---|
| Build cache | Outputs of cacheable tasks | Possible, via shared local cache or remote build cache |
| Dependency cache | Resolved dependency metadata and artifacts | Reusable within a machine's Gradle User Home; CI can also save/restore this directory |
| Configuration cache | Configuration state to avoid reconfiguring builds | Not a task output cache; does not replace remote build cache |
| Wrapper distribution cache | Downloaded Gradle distributions | Reusable on machines sharing Gradle User Home |
| Project `.gradle/` state | Project-specific build state | Typically tied to project/build and not a general task output sharing store |

In this lesson, "cache portability" refers primarily to the Gradle build cache. The dependency cache can avoid re-downloading JARs, yet does not mean compile/package tasks are reused. The configuration cache stores configuration state, not outputs of `compileJava` or archive tasks.

## 3. Caching across checkout directories

A task can run in a different directory yet produce identical outputs if it depends solely on input contents and relative structure.

Example with the same source tree:

```text
Workspace A:
/home/linh/work/order-service/src/main/resources/app.yml

Workspace B:
/agent/work/order-service/src/main/resources/app.yml
```

If a task needs to know only the file `src/main/resources/app.yml` and its contents, the relative path from the project root is identical. The task can be designed so its cache key is independent of absolute workspace paths.

Conversely, if the task writes `/home/linh/work/order-service` into outputs or treats absolute paths as meaningful inputs, cache entries may become unusable in another workspace—or even reused wrongly if paths are not properly fingerprinted.

### 3.1. Do not let absolute paths become output content

Example of a non-portable task:

```groovy
tasks.register('writeBuildLocation') {
    def outputFile = layout.buildDirectory.file('generated/location.txt')
    outputs.file(outputFile)

    doLast {
        def target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.text = project.projectDir.absolutePath
    }
}
```

This task produces different outputs for each checkout path. If the goal is simply identifying the project, write stable logical data:

```groovy
tasks.register('writeBuildLocation') {
    def outputFile = layout.buildDirectory.file('generated/location.txt')
    outputs.file(outputFile)

    doLast {
        def target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.text = project.path + '\n'
    }
}
```

`project.path` is the logical identifier of the project within the build, not a filesystem location. If a task genuinely needs an absolute path to perform an operation, use it internally without writing it to outputs, or declare it as an input if outputs depend on it. Declaring absolute paths ties the cache to that location and reduces sharing across workspaces.

### 3.2. Use project-relative paths

When creating file lists, convert paths to paths relative to a defined root:

```groovy
def root = layout.projectDirectory.dir('src/main/resources').asFile

def relativeNames = fileTree(root).files.collect { file ->
    root.toPath().relativize(file.toPath()).toString()
}
```

If output contents must match between Windows and Linux, normalize separators to `/` before writing. `Path.toString()` uses the OS separator, so avoid writing it directly when a uniform output format is required.

## 4. Path sensitivity and normalizing file inputs

Gradle needs to fingerprint file inputs to decide whether a task can reuse outputs. For file inputs, paths can be part of the fingerprint. The `@PathSensitive` annotation defines how thoroughly Gradle inspects paths.

Primary options:

| Path sensitivity | What does Gradle consider? | When to use? |
|---|---|---|
| `ABSOLUTE` | Absolute path along with file contents | When the absolute location genuinely affects results |
| `RELATIVE` | Relative path from input root along with file contents | When relative structure matters yet checkout roots can vary |
| `NAME_ONLY` | File name and contents, ignoring parent directories | When only file names matter and names do not collide ambiguously |
| `NONE` | File contents only, excluding paths from inputs | When tasks care only about bytes and not file locations/names |

Do not choose `NONE` solely to boost cache hits if the task genuinely uses file names or directory structure to decide outputs. Path sensitivity must reflect the task's actual semantics.

### 4.1. Using `@PathSensitive(PathSensitivity.RELATIVE)`

Example of a cacheable task reading a resource directory and creating an index of relative paths:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class GenerateResourceIndex extends DefaultTask {
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract DirectoryProperty getSourceDirectory()

    @OutputFile
    abstract RegularFileProperty getIndexFile()

    @TaskAction
    void generate() {
        File root = sourceDirectory.get().asFile
        List<String> paths = []

        root.eachFileRecurse { File file ->
            if (file.isFile()) {
                String relative = root.toPath()
                    .relativize(file.toPath())
                    .toString()
                    .replace(File.separatorChar, '/' as char)
                paths.add(relative)
            }
        }

        Collections.sort(paths)

        File target = indexFile.get().asFile
        target.parentFile.mkdirs()
        target.setText(paths.join('\n') + '\n', 'UTF-8')
    }
}

tasks.register('generateResourceIndex', GenerateResourceIndex) {
    sourceDirectory.set(layout.projectDirectory.dir('src/main/resources'))
    indexFile.set(layout.buildDirectory.file('generated/resource-index.txt'))
}
```

This task:

- Declares the source directory as an input.
- Uses relative path sensitivity so workspace roots do not affect fingerprints.
- Declares the index file as an output.
- Sorts the file list before writing.
- Normalizes path separators to `/` and uses UTF-8 encoding.
- Avoids writing absolute machine paths or timestamps to outputs.

If the same task implementation and input tree are built in two different checkout paths, Gradle can reuse outputs from the build cache.

### 4.2. When is `ABSOLUTE` needed?

A task may genuinely require an absolute location. For example, a task generating configuration for a tool that works only with a fixed installation path or writing files containing specific deployment paths. When that location affects output, declare it as an input and use appropriate path sensitivity.

Switching to `RELATIVE` in such cases can cause Gradle to treat two distinct inputs as equivalent and restore wrong outputs. Higher cache hit rates mean nothing if results are incorrect.

## 5. Normalizing classpath inputs

Compilation tasks or bytecode analysis tools often receive a classpath of many JARs. Gradle provides specialized annotations:

- `@Classpath`: fingerprints classpaths using classpath normalization rules, suitable when tasks need runtime classpath contents.
- `@CompileClasspath`: normalizes classpaths by information meaningful to compilation, avoiding cache misses caused by implementation changes that do not affect compile ABI.

Example:

```groovy
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.tasks.Classpath

abstract class AnalyzeLibraries extends DefaultTask {
    @Classpath
    abstract ConfigurableFileCollection getLibraries()
}
```

Do not replace `@Classpath` with `@InputFiles` using `ABSOLUTE` simply because it feels easier to write. Absolute paths of JARs in Gradle caches differ across machines; classpath annotations let Gradle apply normalization suited to classpath semantics.

If a task needs to distinguish classpath order, ensure the API/annotation and implementation preserve those semantics. Do not sort classpaths manually if order can affect class loading.

## 6. Caching across machines

The local build cache usually lives in a single user's Gradle User Home. Two checkouts on the same machine can share the local cache if they run with the same Gradle User Home and build caching is enabled.

To share across multiple machines or between developers and CI, use a **remote build cache**. A remote cache is a service storing task outputs by cache key; build machines can download existing outputs or push new outputs if permitted.

```text
Developer A                 CI worker                 Developer B
    |                           |                           |
    | push/read                 | read/push                  | read
    +---------------------------+---------------------------+
                                |
                                v
                       Remote build cache
                         task key -> outputs
```

A remote build cache helps when multiple builds share task implementations and inputs. For example, CI has compiled and produced code generation outputs; developers checking out the same revision can pull those outputs rather than re-running tasks.

### 6.1. Configuring a remote build cache in Gradle

In `settings.gradle` (Groovy DSL), you can configure:

```groovy
buildCache {
    local {
        enabled = true
    }

    remote(HttpBuildCache) {
        url = uri('https://cache.example.com/')
        push = System.getenv('CI') != null
    }
}
```

The URL above is an example. Replace it with a Gradle-compatible build cache endpoint and configure authentication/TLS per the real service. `push` allows the build to upload entries to the remote cache; builds can still read entries when read access is granted.

A common policy:

- Trusted CI is allowed to push generated outputs.
- Developer machines are allowed to read for speed without necessarily pushing.
- Jobs from forks or untrusted pull requests cannot push to shared release caches.

### 6.2. Enabling the build cache

Can be enabled via command line:

```bash
./gradlew build --build-cache
```

Or in `gradle.properties`:

```properties
org.gradle.caching=true
```

Without enabling the build cache, Gradle still performs up-to-date checking for eligible tasks, but does not use the build cache in the standard way.

### 6.3. Remote caches require trust policies

A remote build cache holds outputs created by another build. If an untrusted build has push permission, it can put unsafe or wrong outputs into the shared cache. Other builds may restore those outputs when cache keys match.

Therefore:

- Grant push permission only to trusted CI/jobs.
- Use HTTPS and authentication.
- Partition caches by branch/release or trust boundary if needed.
- Never grant push credentials to code from untrusted forks.
- Define retention and ways to delete bad entries.
- Track which tasks were cached and where outputs were restored from when investigating bugs.

Caching does not replace artifact provenance checks or dependency verification. It is a build optimization mechanism; cache write access must be protected like write access supplying inputs to other builds.

## 7. Conditions for safe task caching

Gradle cannot automatically detect everything a task reads or every side effect it performs. A task should be cached only when outputs are determinable from declared inputs.

A cacheable task must:

- Fully declare inputs with `@Input`, `@InputFile`, `@InputFiles`, `@InputDirectory`, `@Classpath`, or suitable properties.
- Declare outputs with `@OutputFile`, `@OutputDirectory`, or corresponding output properties.
- Not read undeclared external state such as current time, hostname, username, or arbitrary files outside the project.
- Not cause side effects unrestorable solely via task outputs, such as publishing to servers or sending emails.
- Produce deterministic outputs for identical inputs.
- Use appropriate path normalization.
- Not depend on non-deterministic iteration order.

Custom tasks can be annotated with `@CacheableTask` when meeting these conditions. If a task is unsafe to cache, omit cacheability or use appropriate caching-disable mechanisms.

### 7.1. Missing inputs make caches return wrong results

Suppose a task creates a config file based on the `DEPLOYMENT_REGION` environment variable, yet declares only the source file as an input. When the region changes from `ap-southeast-1` to `eu-west-1`, the cache key may remain unchanged because Gradle does not know that variable affects outputs.

Gradle may then restore the config file from the previous region. The right approach is representing region as a task input:

```groovy
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input

abstract class GenerateRegionConfig extends DefaultTask {
    @Input
    abstract Property<String> getRegion()

    // Other inputs/outputs...
}
```

Register the task with an appropriate provider value:

```groovy
tasks.register('generateRegionConfig', GenerateRegionConfig) {
    region.set(providers.environmentVariable('DEPLOYMENT_REGION').orElse('local'))
}
```

If region should not affect shared build artifacts, move that configuration to runtime rather than baking it into build tasks.

### 7.2. Non-deterministic outputs make caching dangerous

If a task writes the current timestamp, a random UUID, or an absolute workspace path without declaring those values, the cache can return outputs generated in another environment. Results may contain timestamps or paths unsuitable for the current machine.

The best fix is usually omitting unnecessary information from outputs. If a value is genuinely part of the output contract, declare it as an input; this will distinguish cache keys across environments.

## 8. Portability across operating systems

Differences across Windows, Linux, and macOS can affect outputs:

| Difference | Possible impact |
|---|---|
| Path separator | Outputs contain `\\` on Windows and `/` on Unix-like systems |
| Case sensitivity | `Config.yml` and `config.yml` can be two distinct files on Linux yet collide on default Windows filesystems |
| Line endings | CRLF and LF make text contents differ at the byte level |
| File permissions | Executable bits and modes may differ or not be preserved identically |
| Symlinks | Creating/reading symbolic links and link-creation permissions differ |
| Native binaries | DLL, `.so`, `.dylib`, and CPU architectures are mutually incompatible |
| Toolchain | JDK vendor/version, compilers, or system tools may yield differing outputs |
| Locale/timezone | Date, number, and month-name formatting may vary |
| Filesystem ordering | File traversal order may differ |

A task producing UTF-8/LF normalized text files can share outputs across operating systems if contents include no platform-specific data. A task compiling native executables generally cannot reuse Linux outputs on Windows.

### 8.1. Not every cache should be shared across OSes

Build cache keys reflect the inputs declared by the task and how they are normalized. If task outputs depend on the OS yet the OS is not declared, Gradle may treat two runs as equivalent and return incompatible outputs.

Example of a script-generating task:

```text
Windows output: launch.bat
Linux output:   launch.sh
```

If the same task key is used on both OSes without declaring platform as an input, the cache can return another OS's output. There are two options:

1. Produce identical cross-platform outputs, e.g., a portable script or always generating both script files identically.
2. Declare OS/architecture/toolchain as inputs so cache keys distinguish outputs by platform.

Do not mechanically add OS to every task. Add it only when the platform genuinely affects outputs. If a task creates an OS-independent UTF-8/LF index file, adding OS unnecessarily lowers cache hits across machines.

### 8.2. Declaring platform as an input

Example of a task creating outputs varying by operating system:

```groovy
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input

abstract class GenerateLaunchFiles extends DefaultTask {
    @Input
    abstract Property<String> getTargetOs()

    // Input/output properties and TaskAction declared here.
}

tasks.register('generateLaunchFiles', GenerateLaunchFiles) {
    targetOs.set(providers.systemProperty('os.name').orElse('unknown'))
}
```

`targetOs` is an input, so the cache key distinguishes Windows, Linux, and macOS. For native compilation, architecture, ABI, compiler version, and output-affecting flags usually also need to be declared.

When using the toolchain API, pass the configured compiler/toolchain to the task and declare tool classpaths/versions per the task type rather than relying solely on `os.name`.

### 8.3. Case sensitivity and file names

A source tree contains two files:

```text
src/main/resources/Config.yml
src/main/resources/config.yml
```

On case-sensitive filesystems, both files can coexist. On case-insensitive filesystems, they can collide or one file may fail to check out properly. If an archive contains both entries, consumers extracting on Windows may encounter issues.

For cross-platform deliverables, avoid filenames differing only by letter case and verify archive structure on target filesystems.

## 9. Caching between developer machines and CI

Sharing caches between developers and CI can cut build times significantly, though environmental differences must be controlled.

A common setup:

```text
Developer laptop
  - reads remote build cache
  - uses local build cache
  - typically does not push to release cache

Trusted CI
  - reads remote build cache
  - runs tests and verification
  - pushes verified outputs

Untrusted pull request
  - may read public/permitted cache
  - must not push to trusted cache
```

### 9.1. Same source revision and same task inputs

Cache hits between developers and CI are highly likely when:

- Same commit/source tree.
- Same build logic and plugin implementations.
- Same dependency versions and normalized classpaths.
- Same task properties and required toolchains.
- Tasks are designed to be relocatable and machine-independent.

If CI uses a different JDK than developers, compile tasks may have different inputs/toolchains and must not force reusing cached outputs across environments when results are incompatible.

### 9.2. CI cache of Gradle User Home vs. remote build cache

Many CI platforms offer caching of directories such as `~/.gradle/caches` between jobs. This is a **CI workspace cache**: the pipeline saves/restores Gradle's local directory to cut dependency downloads and other local data.

A remote build cache is a dedicated service storing task outputs by build cache key. Both mechanisms can be used together without replacing each other.

| Mechanism | How it works | Primary data |
|---|---|---|
| CI cache of Gradle User Home | CI saves and restores the cache directory | Dependency cache, wrapper distribution, local build cache, and certain state |
| Gradle remote build cache | Gradle exchanges task outputs by cache key | Outputs of cacheable tasks |

CI caches usually need keys based on OS, Gradle version, JDK, or lockfiles depending on stored data. Do not arbitrarily restore a Gradle User Home from another OS if the cache holds platform-dependent data.

## 10. Configuring remote caching and push/pull policies

Some projects allow all developers to read the cache while permitting only trusted CI to push. Example in `settings.gradle`:

```groovy
buildCache {
    local {
        enabled = true
    }

    remote(HttpBuildCache) {
        url = uri('https://cache.example.com/')
        push = System.getenv('CI') == 'true'
    }
}
```

This snippet illustrates a push policy when `CI` equals `true`. Each CI platform sets variables differently; in real systems use a protected variable and verify job provenance before permitting pushes.

When credentials are needed, configure authentication according to the cache server type and Gradle version. Do not hard-code usernames/passwords directly in committed settings files. Use secret stores or organizational credential mechanisms.

## 11. Testing cache portability by building in two workspaces

A practical test is building the same revision in two different directories and observing task statuses.

Example:

```text
Workspace A: /tmp/project-a
Workspace B: /tmp/project-b
```

Procedure:

1. Check out the same commit into both workspaces.
2. Use the same Gradle Wrapper and toolchain.
3. Enable the build cache.
4. Build the task in workspace A to create the cache entry.
5. Delete project outputs in workspace B or use a fresh checkout.
6. Run the same task in workspace B.
7. Check logs to see whether the task has `FROM-CACHE` status.
8. Compare restored outputs against expected outputs.

Example commands:

```bash
./gradlew clean generateResourceIndex --build-cache --info
```

Then in the second workspace:

```bash
./gradlew generateResourceIndex --build-cache --info
```

If the remote cache is configured properly, the task can restore outputs. With a local cache, both workspaces must share the same Gradle User Home or cache directory. `--info` helps inspect task statuses and caching details.

### 11.1. Verifying outputs after cache restoration

Do not look solely at the `FROM-CACHE` line. Inspect restored files:

- Are contents accurate?
- Are file paths inside the current workspace or still containing old paths?
- Are line endings/encodings appropriate?
- Are file permissions right on the target OS?
- Do the application and tests successfully use those outputs?

A cache hit does not prove the task declared inputs correctly. If a task omitted an input, the cache can return an old, unsuitable output. Verify task behavior and correctness.

## 12. Testing portability across operating systems

To test cross-OS caching, determine whether task outputs are genuinely compatible across operating systems.

For example, a task generating a UTF-8 JSON file with sorted keys and LF line endings can produce identical outputs on Windows and Linux. If a task generates `.bat` or `.sh` scripts, native binaries, symlinks, or file modes, outputs may depend on the OS.

Verification matrix:

| Cache source | Receiving machine | Shareable? | Conditions |
|---|---|---|---|
| Linux x86_64 | Linux x86_64 | Usually yes | Same task implementation/inputs/compatible toolchain |
| Linux x86_64 | Windows x86_64 | Conditional | Outputs must be OS-independent or platform must be in cache key |
| Windows x86_64 | macOS ARM64 | Conditional | Native outputs/toolchain/architecture must be compatible or distinguished |
| Developer laptop | CI with same OS/JDK | Usually favorable | Same inputs, build logic, and cache policy |
| Trusted CI | Developer | Possible | Developer has read access and outputs came from equivalent inputs |

Do not assume a remote build cache can always share every task across every OS. Gradle supports remote caching across machines, but correctness of output reuse still depends on the task and environment.

## 13. When should caching be disabled for a task?

A task should not be cached if outputs cannot be fully described by inputs or it has side effects that cannot be safely reproduced.

Task examples:

- Publishing artifacts to repositories.
- Sending emails/notifications.
- Deploying applications to servers.
- Calling external APIs to change state.
- Generating outputs containing secret data or undeclarable state dependencies.
- Generating native outputs where the task does not declare target platform/toolchain.

For custom tasks, omit `@CacheableTask` or use `@DisableCachingByDefault` to express that the task should not cache by default. If caching is safe only under certain conditions, use `outputs.cacheIf(...)` with explicit conditions.

Do not disable caching for all tasks just because one task has a problem. Fix the input/output model or restrict caching on the right task.

## 14. Caching and output paths

Tasks must declare output properties using Gradle `DirectoryProperty`, `RegularFileProperty`, or suitable output annotations. Gradle restores outputs into the configured location of the current task.

Output example:

```groovy
@OutputDirectory
abstract DirectoryProperty getGeneratedDirectory()
```

If a task writes additional files outside its declared output directory, those files are not fully managed by Gradle. This can cause:

- Stale outputs remaining after cache restoration.
- Builds differing based on workspace state.
- Tasks evaluated `UP-TO-DATE` even though external files were not updated.
- Cache entries missing needed files.

Write all outputs into declared locations and avoid modifying source files or files outside the build directory inside task actions.

## 15. Maven and cache sharing

Maven has a local repository for caching downloaded dependencies and plugins. It prevents multiple builds on the same machine from re-downloading the same artifacts. CI can also save/restore the local repository across jobs.

However, Maven core does not provide a general-purpose remote task-output build cache equivalent to Gradle's build cache with `@CacheableTask` and cache keys. Maven has incremental behaviors in compilers/plugins and can use third-party extensions/plugins for specific build caching needs.

This means:

- Using a Maven local repository on two machines reuses downloaded dependencies if the cache is properly shared/copied.
- It does not automatically share `target/classes` outputs or results of every plugin across machines.
- `mvn clean` deletes project outputs in `target/`, not all of `~/.m2/repository`.
- Remote Maven repositories primarily store published artifacts and metadata, not a shared task-output cache across all builds.

If using a cache plugin/extension for Maven, read that tool's caching contract: which inputs are fingerprinted, whether relocation is supported, whether OS/JDK are distinguished, and how the cache is secured.

## 16. Distinguishing cache portability from dependency portability

A dependency may be downloadable across machines while tasks using that dependency do not necessarily have portable output caches.

Example:

- The same pure Java JAR can be downloaded on Windows and Linux.
- A Java compilation task can produce class files compatible across operating systems if toolchains and inputs match.
- A task producing native executables needs separate outputs by OS/architecture.
- A script-packaging task may need different line endings and permissions by platform.

The dependency cache answers "Which dependency artifacts are available for the build to use?". The build cache answers "Are there already task outputs built from equivalent inputs to reuse?". These are two different questions.

## 17. Common pitfalls

| Symptom | Common cause | Resolution |
|---|---|---|
| Build in another workspace gets no cache hit | File input fingerprint uses absolute paths or task is non-relocatable | Use `@PathSensitive(RELATIVE)` if relative structure matters |
| Cache hit yet outputs contain old workspace paths | Task wrote absolute paths into outputs without declaring them as inputs | Remove absolute paths from outputs or declare them if genuinely needed |
| Windows receives Linux scripts from cache | OS affects outputs without being declared as an input | Declare platform input or produce stable cross-platform outputs |
| Native binary restored to wrong machine | Missing OS/architecture/compiler inputs or cache key fails to distinguish targets | Distinguish target platform and toolchain; separate caches when needed |
| Task does not cache despite unchanged inputs | Task not cacheable, missing output declaration, or differing input fingerprints | Check annotations, task properties, and `--info` logs |
| Cache returns stale outputs after changing env var | Env var affects outputs without being declared as an input | Expose value via `@Input` or Provider property |
| Task still shows `FROM-CACHE` after `clean` | `clean` deletes only project outputs; build cache remains | Normal behavior; use `--no-build-cache` when testing re-execution |
| Untrusted outputs pushed to remote cache | Untrusted job has push permission | Grant push only to trusted CI and protect credentials |
| CI cache of Gradle User Home unusable on another OS | Cache holds platform-dependent or version-specific data | Key CI caches by OS/Gradle/JDK and control stored data |
| Maven build on another machine still recompiles | Local repository caches dependencies, not a general remote task output cache | Cache dependencies in CI or use dedicated build-cache tools if needed |

## 18. Workflow for designing a cacheable and relocatable task

When writing a task meant to share across directories/machines, follow this sequence:

1. **Identify all inputs:** files, directories, properties, classpaths, toolchains, environments, and platforms affecting outputs.
2. **Declare typed inputs:** use `@Input`, `@InputDirectory`, `@InputFiles`, `@Classpath`, or appropriate annotations.
3. **Choose path sensitivity:** use `RELATIVE` when checkout root does not matter; use `ABSOLUTE` when location genuinely matters; use `NAME_ONLY`/`NONE` only when semantics allow.
4. **Declare outputs:** use output properties and write all outputs to managed locations.
5. **Normalize outputs:** sort files, normalize path separators, encoding, line endings, timestamps, and locale.
6. **Eliminate hidden state:** do not arbitrarily read current time, hostname, username, or environment variables.
7. **Distinguish platforms:** if OS/architecture/JDK changes outputs, declare them as inputs or do not share task outputs across platforms.
8. **Verify task cacheability:** enable caching only when outputs are deterministic from inputs and there are no unrestorable side effects.
9. **Test relocation:** build identical inputs in two different checkout paths and observe `FROM-CACHE`.
10. **Test cross-machine/OS:** confirm restored outputs remain valid and runnable on the receiving machine.
11. **Secure remote cache:** restrict push permissions, use TLS/authentication, and isolate trust boundaries.
12. **Monitor cache behavior:** use `--info` and build scans if used by the organization to understand cache hits/misses.

## 19. Example setup for testing cache portability

Suppose `generateResourceIndex` is registered as shown earlier. You can test across two workspaces:

```bash
# Workspace A: produce outputs and cache entry
./gradlew clean generateResourceIndex --build-cache --info

# Workspace B: same commit, same Gradle User Home or remote cache
./gradlew clean generateResourceIndex --build-cache --info
```

In workspace B, if the task is cacheable, normalized inputs match, and the cache holds an entry, logs can show `FROM-CACHE`.

To test without fetching from cache:

```bash
./gradlew clean generateResourceIndex --no-build-cache --rerun-tasks
```

This command verifies the task actually executes and generates fresh outputs. You can compare contents against outputs restored from cache.

For cross-OS testing, run the same procedure on Windows and Linux runners. If outputs differ due to platform, decide whether the task should use per-platform caching or normalize outputs to share. Never force cache hits by omitting platform inputs when outputs are incompatible.

## 20. Principles to remember

- The build cache stores task outputs; the dependency cache stores downloaded dependencies; the configuration cache stores configuration state.
- Tasks are portable only when every input affecting outputs is declared and properly fingerprinted.
- Absolute paths usually hinder sharing across workspaces; use relative paths when checkout roots are irrelevant.
- `@PathSensitive(RELATIVE)` fits input files/directories whose relative structure matters.
- `@Classpath` and `@CompileClasspath` provide appropriate normalization for classpath inputs.
- Outputs must not contain timestamps, hostnames, usernames, or machine paths unless intentionally modeled as inputs.
- Differences in OS, architecture, JDK, line endings, permissions, and native binaries may require separate cache keys.
- Remote caches can share outputs between developers and CI, but require push permission controls and trusted sources.
- `clean` does not delete the build cache; `FROM-CACHE` is expected behavior when tasks have matching outputs.
- Maven local repositories cache dependencies; Maven core has no general-purpose remote task output cache equivalent to Gradle's build cache.
- Verifying cache hits must go hand in hand with verifying outputs are accurate and work in the receiving environment.

Portable caching enables multiple workspaces and build machines to leverage shared results, but only when tasks are modeled properly. Declare inputs/outputs completely, normalize paths and contents, distinguish platform differences, and verify outputs after restoration. Then the build cache both accelerates builds and preserves artifact correctness.
