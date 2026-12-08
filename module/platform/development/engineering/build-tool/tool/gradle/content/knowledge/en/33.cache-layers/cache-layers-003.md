# Cache keys, cross-machine reusability, and output determinism

**Topic:** Build Tool Gradle  
**Knowledge group:** Cache layers

## Learning objectives

After completing this lesson, you will be able to:

1. Distinguish **UP-TO-DATE**, **FROM-CACHE**, **EXECUTED**, **NO-SOURCE**, and **SKIPPED**, without using one label to draw false conclusions about another.
2. Explain what the **task output build cache** stores, how the **local build cache** differs from the **remote build cache**, and distinguish them from the **dependency cache** and **Configuration Cache**.
3. Describe how Gradle forms a **build cache key** from the task implementation, task actions, output property names, and declared input names/values; understand that task path is **not** by default a cache key constituent.
4. Know why the same source can still produce a different cache key: changed plugin/task implementation, classpath, JDK/toolchain, compiler options, file snapshots, dynamic versions, modeled environment, or unnormalized input paths.
5. Design a **cacheable task** with deterministic outputs: every input affecting bytes is declared, no unmodeled time/randomness/absolute paths/implicit locale are used, and no files are written outside the output contract.
6. Distinguish **repeatable/reproducible output** from a **stable cache key**, and **relocatability** from **having the same directory path**.
7. Use **@PathSensitive(PathSensitivity.NONE / RELATIVE / NAME_ONLY / ABSOLUTE)** with accurate semantics; understand that the default ABSOLUTE can break reusability across checkouts with different paths.
8. Write and run a **Gradle Groovy DSL + Java 17** project with a custom **@CacheableTask** in buildSrc that takes an input file and a scalar property and generates UTF-8 output with exact content.
9. Use **./gradlew clean renderGreeting --build-cache**, **--no-build-cache**, **--rerun-tasks**, and **--info** to observe real execution, UP-TO-DATE, and FROM-CACHE.
10. Test cache sharing across two checkouts at different paths and between developer machines and CI, and know when a remote cache is required.
11. Configure **local/remote HttpBuildCache**, adopt the **CI trusted push, developer read-only** model, keep HTTPS/credentials secure, and never send secrets into artifacts.
12. Diagnose false cache hits from missing inputs, cache misses from unstable inputs, non-relocatable paths, output overlap, archive timestamps, Java toolchain/plugin changes, network availability, and differences between the build cache and dependency cache.
13. Establish a measurement and verification checklist before declaring a task/plugin build-cache compatible across multi-machine CI.

**Takeaway:** A cache key is a conditional promise: **only if everything the task needs is completely described in inputs/implementation and the task always produces the same outputs for the same inputs can Gradle safely reuse outputs**. A matching cache key does not prove the result is right if build logic forgot to declare an input; a deterministic task still will not be reused across two machines if paths, toolchains, or implementations compute differently.

## 1. Four state layers that are often confused

A Java Gradle build can use multiple mechanisms to avoid redoing work:

| Mechanism | What does it store? | Scope | Observable behavior / work avoided |
|---|---|---|---|
| **Up-to-date checks** | Fingerprints of inputs/outputs in local build state | Usually within the same project checkout | Task **UP-TO-DATE**, action does not run |
| **Build Cache** | Output artifacts of a cacheable task or artifact transform, by cache key | Local machine or shared remote cache | Task **FROM-CACHE**, outputs are restored |
| **Configuration Cache** | Configuration result, configured task graph/state | Compatible project/build invocation | Skips configuration work; does **not** by itself make tasks FROM-CACHE |
| **Dependency Cache** | Resolved modules, POMs, JARs, and resolution metadata | Gradle User Home, per repository provenance | Avoids repeated dependency downloads; does **not** prove a task output cache hit |

**UP-TO-DATE** and **FROM-CACHE** are two different outcomes:
- UP-TO-DATE: Gradle determines outputs already present in the workspace match inputs/state; no need to fetch from cache.
- FROM-CACHE: Gradle fetches outputs previously produced by another invocation/task with a matching cache key; the task action is not invoked this time.
- EXECUTED: the task action runs when the task is selected, needs to run, and is not skipped; this does not guarantee every child process does real work if a custom task skips internally.
- NO-SOURCE: The task has no sources to process, e.g., an empty source set; not equivalent to a cache hit.
- SKIPPED: The task did not run due to another condition, such as `onlyIf` false; not equivalent to having executed successfully.

**Every FROM-CACHE task is a task that did not execute its action on that run**, though the output may have been created/verified on another machine. Do not report "tests just ran on this CI" when a Test task gets FROM-CACHE.

### 1.1. Distinguishing "caches" in directories

A typical checkout has:

~~~text
project/
├── .gradle/
│   ├── configuration-cache/       # cached configuration, if enabled
│   └── <gradle-version>/...       # build/up-to-date state
├── build/                         # project outputs
├── build.gradle
└── settings.gradle

GRADLE_USER_HOME (~/.gradle by default)/
└── caches/
    ├── build-cache-1/             # local task output build cache
    ├── modules-2/                 # dependency download/metadata cache
    └── ...                        # other internal caches
~~~

Cache directory names and layouts may change across Gradle versions. **Do not rely on internal paths for manual cache deletion as a routine strategy**; prefer command-line flags and Gradle's cleanup mechanisms.

### 1.2. Enabling the Build Cache

By Gradle default, the task output build cache is not enabled for an invocation unless configured. Enable for a single run:

~~~bash
./gradlew build --build-cache
~~~

Or set in the project's **gradle.properties**:

~~~properties
org.gradle.caching=true
~~~

Disable for one invocation to diagnose:

~~~bash
./gradlew build --no-build-cache
~~~

**--no-build-cache does not disable up-to-date checks.** If a task has valid outputs and unchanged inputs, it can still be UP-TO-DATE.

## 2. What actually makes up a cache key?

Gradle computes a cache key for each **cacheable task** when the build cache is active. Per Gradle 9.9 Build Cache Concepts, the critical constituents are:

1. **Task implementation**: the task type and relevant implementation classpath.
2. **Task action implementations**: code/implementation of the executing actions.
3. **Names of output properties**: e.g., `outputFile`.
4. **Names and values of task inputs**: scalar inputs, file snapshots/normalized paths/contents, classpaths, nested inputs, and properties tracked by the Gradle task model.

Gradle build cache documentation also notes the impact of the Gradle distribution, `buildSrc`, plugin classpath, and build script implementation when it alters task actions. The task name/path is **not** an input to the build cache key by default.

~~~text
                    CACHEABLE TASK
                         |
          +--------------+--------------+
          |              |              |
    task/action code  names of outputs  declared inputs
    /classpath        outputFile         recipient="Mai"
                                       template bytes
                                       normalized path
                                       compiler/options...
          |              |              |
          +--------------+--------------+
                         |
                         v
                  BUILD CACHE KEY
                         |
                 local lookup -> remote lookup
                         |
              +----------+-----------+
              |                      |
          matching entry         cache miss
              |                      |
       restore task outputs     execute task action
              |                      |
          FROM-CACHE             optionally store outputs
~~~

**You cannot derive the key from just the SHA256 of a source file.** Gradle includes the task implementation, modeled inputs, normalized paths, and relevant metadata.

### 2.1. The same task name is not enough for a hit

Two projects both have a `renderGreeting` task, but:
- project A uses implementation class `Version1`,
- project B uses implementation class `Version2`,
- or classpaths/plugin code differ,

then the cache key can differ even if task names and input file bytes are identical.

### 2.2. Different task paths can still share the same cache key

If two tasks have different paths yet:
- Share the same implementation/task actions,
- Have matching output property names,
- Have input properties with the same names and values/fingerprints,
- Are both cacheable with no condition disabling caching,

then they can reuse the same cache entry. For example, two subprojects with equivalent `JavaCompile` inputs/implementation can share cached outputs despite having different task paths.

**Do not add `project.path` as an `@Input` to "distinguish tasks" if the path does not affect bytes.** Doing so causes unnecessary cache misses when moving projects and reduces cross-project reuse.

### 2.3. Output destination vs. output-property name

Suppose a task has:

~~~java
@OutputFile
public abstract RegularFileProperty getOutputFile();
~~~

**`outputFile`** is the property name known to Gradle. The file may live at `build/generated/greeting.txt` in checkout A and an equivalent path in checkout B.

For a task with properly declared outputs, Gradle can restore cached outputs into the **destination configured in the current workspace**; the exact same absolute output path is not required. Thus **the output path is generally not part of the key as a task input**, whereas the **output property name** is.

**Pitfall:** If the task action writes the **absolute path of the output destination into the file content itself**, two workspaces have the same key yet **different expected bytes**. That violates repeatability/relocatability, not a cache success.

### 2.4. Hidden inputs are very dangerous

~~~java
@TaskAction
public void generate() {
    // Anti-pattern: reading the clock without declaring an input.
    String text = "buildTime=" + System.currentTimeMillis();
}
~~~

If the task output actually contains an execution-time timestamp, yet the cache key knows nothing about the timestamp, Gradle can:
- Reuse an old file on a run where the user expects the current timestamp.
- Store a non-deterministic output under an apparently stable key.
- Produce different results between executing and `FROM-CACHE`.

**Redesign the requirement.** If the timestamp is just display info not needed in the artifact, drop it from the output. If it is genuinely a business input, model it explicitly and accept lower cache reuse; or do not cache a task with unsuitable side effects/behavior.

### 2.5. Overly broad inputs also cause cache misses

A custom task that only uses `README.md` yet declares the **entire project directory** as `@InputFiles` will be invalidated by unrelated files. Likewise, putting a git commit hash/timestamp into the manifest of every JAR can change the cache key on every commit even when bytecode logic did not change.

**Model enough, but minimally:** Every data item affecting output must be declared; every value not affecting output should be kept out of the input contract. This preserves correctness while helping the cache hit rate.

## 3. Cacheable tasks vs. up-to-date tasks

A task with `@Input`/`@Output` declarations can be evaluated as `UP-TO-DATE` by Gradle within the same workspace; however, **custom task types are not automatically cacheable**. For a custom task producing deterministic output, you can opt in:

~~~java
@CacheableTask
public abstract class RenderGreetingTask extends DefaultTask {
    // @Input, @InputFile, @OutputFile...
}
~~~

When `@CacheableTask` is present, Gradle treats the task type as eligible for caching **if** runtime conditions permit; not every task in a project should carry this annotation.

### 3.1. Do not attach @CacheableTask to everything

| Task kind | Caching consideration |
|---|---|
| `JavaCompile` | Built-in Gradle caching support |
| `Javadoc`, certain code quality/report tasks | Cache support depending on task type and version |
| Deterministic, expensive code generator | Good candidate |
| Task generating a schema snapshot file with explicit inputs | Good candidate |
| `Copy`/`Sync` moving files cheaply | Caching usually saves nothing |
| Task uploading artifacts to remote | Has network side effects; do not treat cache hit as uploaded |
| Task sending email or deploying | Not a pure deterministic output |
| Task reading current time/random/external mutable API | Redesign before caching |
| Task producing no outputs | Output caching gives no benefit |
| Task sharing an output directory with another task | Likely to have caching disabled by Gradle due to overlapping outputs |

**Important:** Gradle provides **`@DisableCachingByDefault`** for task types where caching is inappropriate by default. Do not use `@CacheableTask` to mask a task designed with side effects or incompletely tracked inputs.

## 4. Reusing cache across two machines: prerequisites

A local build cache on developer A's machine does not automatically appear on machine B. To reuse results across machines:
- Both machines must access **a shared remote cache** (or synchronize cache artifacts via a supported mechanism).
- The task on B must be **cacheable and have the same key** as on A.
- The cache entry must exist, be valid, and be readable.
- Outputs from A must be **correct and reusable** in B's environment.

~~~text
                    Trusted CI
                        |
               execute cacheable task
                        |
                  PUSH output
                        v
             HTTPS remote build cache
                   /          \
                  /            \
             READ               READ
               v                 v
         Developer A        Developer B
         workstation        fresh CI agent
               |                 |
          FROM-CACHE          FROM-CACHE
~~~

Using a shared cache **does not** magically make Java toolchains, dependencies, environments, or compiler options identical. Gradle still relies on task fingerprints/implementation to determine the key.

### 4.1. Two machines at the same source commit can still miss

Common causes:
- Different Gradle Wrapper versions.
- Different JDK/toolchain vendor/version/target configuration altering inputs or implementation fingerprints.
- Different plugin, `buildSrc`, or annotation processor versions.
- Different input classpath ordering, if order matters to the task.
- Different compiler options or source encodings.
- Different file contents due to CRLF/LF line endings or inconsistent generated sources.
- Absolute file paths passed into `@Input String` or `@InputFile` with `ABSOLUTE` path sensitivity.
- One environment having different generated build info/timestamps.
- Remote cache lacking the entry or credentials/network blocking downloads.
- Cache entry already evicted.
- Different Gradle normalization rules/toolchain behavior across versions.

**Do not automatically conclude "the cache server is broken" on a cache miss.** Inspect cache key/input differences first.

### 4.2. Relocatability does not depend on project folder name

Example:
- Checkout A: `/home/ci/builds/service`.
- Checkout B: `/Users/dev/work/service`.
- Source code and template input bytes are identical.

If tasks use proper path normalization, do not embed absolute locations into scalar inputs, and outputs do not reference environment paths, they **can** share a build cache entry. If a task has `@Input String getProjectRootPath()` containing an absolute path, keys will differ. If a task uses `@InputFile` without `@PathSensitive`, the default `ABSOLUTE` can break relocatability.

### 4.3. Relocatable does not mean identical machines

Relocatability only handles changing **filesystem locations** that do not affect outputs. Other factors still matter:
- OS-specific native tools and binary formats.
- Java version/toolchain.
- File encoding/newlines/locale/timezone.
- CPU architecture/native dependencies.
- Environment variables that genuinely affect output.
- Plugin implementation versions.
- External state or network responses.

If a task **truly depends on the OS**, include the platform as an input or model tasks to distinguish platforms rather than normalizing the difference away to force a bad cache hit.

### 4.4. Risk when multiple machines push to the same remote cache

A developer machine might edit a source file while Gradle is executing (IDE auto-save), or another process might overwrite an output directory. Pushing bytes that no longer match the input fingerprint can pollute the shared cache and affect other users.

Gradle documentation recommends a safe topology:
- **Trusted CI clean builds** have push permission.
- **Developer machines** have read permission but **no push**.
- Agents only push when the build environment is controlled and properly validated.
- Remote cache enforces HTTPS/authentication, access control, and cleanup policies.

**Do not treat the remote build cache as a public artifact repository or untrusted data source.** Because the cache can influence binary outputs, write access directly affects supply-chain integrity.

## 5. Input normalization and @PathSensitive

For file inputs, Gradle typically considers **file contents and path fingerprints**. Path sensitivity determines which part of a path is semantically meaningful.

| PathSensitivity | Path considered | Practical result |
|---|---|---|
| **ABSOLUTE** | Absolute path | Reduces relocatability: checkouts A/B at different paths get different keys |
| **RELATIVE** | Path relative to the appropriate input root | Suitable when relative directory structure affects output |
| **NAME_ONLY** | Only the final filename | Suitable when directory hierarchy does not affect behavior |
| **NONE** | No path used in input fingerprint; focuses on contents | Suitable when the task only uses bytes, not filename/location |

**There is no single "best value" for every file input.** Choose based on real task behavior.

### 5.1. Example using only file contents

A task reads template text, combines it with a recipient, and writes output, **without printing the filename or directory path**. The file path is just where bytes come from and does not affect the output content. Use:

~~~java
@InputFile
@PathSensitive(PathSensitivity.NONE)
public abstract RegularFileProperty getTemplateFile();
~~~

**If the template file moves from `src/template/greeting.txt` to `config/greeting.txt` while keeping the same bytes**, the task can validly reuse outputs. This is the example used in the lab.

### 5.2. When filename affects output

A generator derives a class name from the filename or writes the filename into a report:
- If only the basename matters, consider **NAME_ONLY**.
- If the relative path determines a package or resource key, use **RELATIVE**.
- If the absolute path is truly part of the output contract (rare in portable builds), **ABSOLUTE** may be semantically right, though the cache will be hard to reuse across machines.

**Do not set `NONE` blindly** if the task actually uses filename/path in its output. Doing so allows Gradle to share one key for two inputs that produce **two different outputs** — a dangerous false hit.

### 5.3. Classpath normalization differs from path sensitivity

An input JAR classpath may contain metadata that does not affect ABI/behavior:
- A `JavaCompile` task can use compile classpath normalization to care only about API ABI changes in appropriate cases.
- Runtime classpath/resource normalization has its own mechanisms in Gradle.
- A custom Java task taking a classpath should use **@Classpath/@CompileClasspath** when semantically appropriate rather than defaulting to `@InputFiles`.

**Do not apply `@CompileClasspath` to arbitrary data files**, as it may ignore important changes for non-Java-compilation tasks.

## 6. Output determinism: identical inputs must produce identical bytes

A cacheable task must produce **repeatable outputs**. Given the same implementation and semantically equivalent declared inputs, executing in two places must yield **the same set of files and required contents**.

Non-deterministic outputs can stem from:
- Dates/times/UUIDs/random values embedded in files.
- Absolute checkout paths or usernames/hostnames embedded in output.
- Different OS default charsets.
- Different OS default line separators (CRLF/LF).
- Unstable `Map`/`Set` or filesystem iteration orders.
- ZIP/JAR entries with non-deterministic timestamps or ordering.
- Unnecessary build numbers/commit hashes placed in every manifest.
- Unmodeled service calls.
- Network fetching latest metadata at execution time.
- Different tool versions or relying on default locale/timezone.
- Parallel writers writing to a shared file/directory.
- Incremental tasks leaving stale generated files from a previous run.

### 6.1. Example of non-deterministic output

~~~java
// Anti-pattern, do not use in a cacheable task:
String output = "generatedAt=" + java.time.Instant.now();
~~~

Two runs with the same template/recipient produce different outputs. If `generatedAt` is not declared as an input, keys can match yet outputs are not repeatable.

**Fix according to requirements:**
- Drop `generatedAt` if it serves no artifact behavior.
- If release metadata is required, take an **explicit `releaseTimestamp`** from build inputs and accept different keys per value.
- If the task must always call an external API and results cannot be fully modeled, it is usually **not cacheable**.

### 6.2. Java charset and newline

~~~java
Files.writeString(
    outputPath,
    content + "\n",
    StandardCharsets.UTF_8
);
~~~

Specify UTF-8 and LF explicitly. Using default-encoding `FileWriter` or `System.lineSeparator()` can yield different file bytes between Windows and Linux and hurt output repeatability.

### 6.3. Deterministic collections

If a task generates metadata from a `Map<String,String>`, sort the keys:

~~~java
Map<String, String> sorted = new TreeMap<>(metadata);
for (Map.Entry<String, String> entry : sorted.entrySet()) {
    // append in deterministic order
}
~~~

This does not alter the business meaning of the metadata; it simply makes serialization stable. Likewise, input file collections may need sorting **if order changes output bytes**.

### 6.4. Reproducible ZIP/JAR

When creating archives involving timestamps/entry ordering, Gradle provides properties on `AbstractArchiveTask`:

~~~groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

This is a **supplementary snippet for projects using Jar/Zip tasks**, not a requirement for the `renderGreeting` task. It stabilizes timestamps and file ordering inside archives, though it does not fix non-deterministic code generators or external tools.

### 6.5. Output overlap and side effects

If `:taskA` and `:taskB` both declare **`build/generated/`** as `@OutputDirectory` and write overlapping files, Gradle cannot reliably tell which file belongs to which task. Caching may be disabled for tasks with overlapping outputs to prevent wrong restoration/snapshotting.

Recommendations:
- Task A: `build/generated/a/`.
- Task B: `build/generated/b/`.
- Each task owns non-overlapping outputs.
- Producers/consumers declare `Provider`/artifact dependencies.
- Never write outside `@OutputFile`/`@OutputDirectory`, especially in a `@CacheableTask`.

## 7. Complete lab: Gradle Groovy DSL + Java 17

The lab creates a **custom cacheable task** using Java 17 with:
- `@InputFile templateFile` with `PathSensitivity.NONE`.
- `@Input Property<String> recipient`.
- `@OutputFile outputFile`.
- Fixed UTF-8 and LF.
- No hidden clock/randomness/environment.
- Execution in a proper Gradle task action.

The lesson chooses **`buildSrc`** so the custom task class is available on the build script classpath, not to suggest `buildSrc` is the optimal choice for every multi-project build. For long-term reusable plugins, the class can be moved into a binary/convention plugin in an included build **`build-logic`**.

### 7.1. Requirements

- JDK 17 installed or discoverable via Gradle Java toolchains.
- A Java 17-compatible Gradle Wrapper (e.g., Gradle 9.x per current docs).
- No third-party Java dependencies needed.
- If no Wrapper exists yet, run `gradle wrapper` once using an installed Gradle, then use `./gradlew` or `.\gradlew.bat`.
- Internet may be needed for downloading the Gradle distribution on the first run, **not** for the lab's template logic.

### 7.2. Directory structure

~~~text
cache-key-lab/
├── settings.gradle
├── build.gradle
├── gradlew                       # if Wrapper already generated
├── gradlew.bat
├── gradle/wrapper/...
├── src/
│   ├── template/greeting.txt
│   └── main/java/demo/ReadGreeting.java
└── buildSrc/
    ├── build.gradle
    └── src/main/java/demo/
        └── RenderGreetingTask.java
~~~

**There are no `:core/:app` Gradle projects** in this lab; the goal is to focus on the cache key of a single task rather than project dependencies.

### 7.3. settings.gradle

~~~groovy
rootProject.name = 'cache-key-lab'
~~~

There is no remote cache in the default lab. A local build cache will be used when running with `--build-cache`, letting you test **clean -> FROM-CACHE** on the same machine.

### 7.4. buildSrc/build.gradle

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation gradleApi()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

`buildSrc` is built automatically by Gradle and placed onto the main build's classpath. **`gradleApi()`** is a dependency on the Gradle API bundled with the distribution; no third-party JAR download is needed. In Gradle environments where `buildSrc` already adds the Gradle API to the classpath automatically, the explicit dependency here may be redundant yet makes intent clear.

### 7.5. RenderGreetingTask.java

**buildSrc/src/main/java/demo/RenderGreetingTask.java**

~~~java
package demo;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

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
public abstract class RenderGreetingTask extends DefaultTask {

    @Input
    public abstract Property<String> getRecipient();

    @InputFile
    @PathSensitive(PathSensitivity.NONE)
    public abstract RegularFileProperty getTemplateFile();

    @OutputFile
    public abstract RegularFileProperty getOutputFile();

    @TaskAction
    public void render() throws IOException {
        // Read only values declared as inputs.
        String recipient = getRecipient().get();
        Path input = getTemplateFile().get().getAsFile().toPath();

        String greeting = Files.readString(
                input, StandardCharsets.UTF_8
        ).strip();

        String result = greeting + ", " + recipient + "!\n";

        // Create only the declared output.
        Path output = getOutputFile().get().getAsFile().toPath();
        Files.createDirectories(output.getParent());
        Files.writeString(
                output, result, StandardCharsets.UTF_8
        );

        getLogger().lifecycle(
                "Rendered greeting for {}", recipient
        );
    }
}
~~~

**Analysis:**
- The task is an abstract Gradle-managed type; it does not manually instantiate `Property` objects.
- `@Input recipient` carries the `String` value that actually affects the content.
- `@InputFile templateFile` carries **file bytes**; `@PathSensitive(NONE)` is accurate because the output content **does not** depend on the file name/path.
- `@OutputFile` explicitly specifies the file owned by the task.
- `@CacheableTask` opts in to cacheability; the task is pure file generation and deterministic.
- `@TaskAction` executes when needed; it never calls `Project.getExtensions` or reads hidden environment variables.
- `String.strip()` normalizes leading/trailing whitespace of the template, available since Java 11 and valid in Java 17.
- Output is fixed as a single line ending with LF in UTF-8.
- Task logs can vary across Gradle versions, whereas **file outputs** can be compared byte-for-byte.

**Illustrative limitation:** `String.strip()` removes both leading and trailing template whitespace. If template whitespace has business significance, the output design must preserve it under a clear rule, with tests/expected bytes updated accordingly.

### 7.6. build.gradle

~~~groovy
import demo.RenderGreetingTask

tasks.register('renderGreeting', RenderGreetingTask) {
    recipient.set(
        providers.gradleProperty('recipient').orElse('Mai')
    )
    templateFile.set(
        layout.projectDirectory.file('src/template/greeting.txt')
    )
    outputFile.set(
        layout.buildDirectory.file('generated/greeting.txt')
    )
}
~~~

Here:
- **`tasks.register`** keeps configuration lazy.
- Scalar `recipient` can be changed via `-Precipient=Lan`.
- Output file is written into the project build directory via `RegularFileProperty` Provider.
- The task does not require the Java Plugin on the root project: the custom task class is already supplied by `buildSrc`.
- No `afterEvaluate`, `doLast`/anonymous action, or reading the template file directly during the configuration phase.

**Do not copy the task action into `build.gradle` as a closure** if your goal is to study real cache keys/Task implementations; a class with `@Input`/`@Output` and `@CacheableTask` models it cleanly.

### 7.7. src/template/greeting.txt

Create a UTF-8 file:

~~~text
Hello
~~~

The first line is literally `Hello`. Whether the file has a trailing newline or not produces the same greeting after `String.strip()`.

### 7.8. First run

Linux/macOS:

~~~bash
./gradlew renderGreeting --build-cache --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat renderGreeting --build-cache --console=plain
~~~

If no matching cache entry exists yet, the task executes. It creates:

~~~text
build/generated/greeting.txt
~~~

**Exact file content, with trailing LF:**

~~~text
Hello, Mai!
~~~

Do not rely on seeing "Rendered greeting for Mai" printed in the terminal as the sole verification: that line appears only when the task action actually runs, not on `FROM-CACHE`/`UP-TO-DATE`. File contents and task outcome together are the key evidence.

### 7.9. Second run in the same workspace

~~~bash
./gradlew renderGreeting --build-cache --console=plain
~~~

With unchanged inputs/outputs and no external interference:
- The task **can be `UP-TO-DATE`**.
- The task action does not run again.
- The file still contains `Hello, Mai!`.

Do not strictly expect `FROM-CACHE` on this run because the output still exists and up-to-date checks usually bypass cache retrieval.

### 7.10. Deleting build outputs while preserving Build Cache

~~~bash
./gradlew clean renderGreeting --build-cache --console=plain
~~~

**Important note:** The lab's root `build.gradle` **does not apply the `base`/`java` plugin yet**, so Gradle does not guarantee a `clean` task by default. Before this command, add to the **top of root `build.gradle`**:

~~~groovy
plugins {
    id 'base'
}
~~~

Then keep `import demo.RenderGreetingTask` and the `tasks.register` block as in section 7.6. **To avoid confusion, the complete root `build.gradle` after adding the `base` plugin is:**

~~~groovy
import demo.RenderGreetingTask

plugins {
    id 'base'
}

tasks.register('renderGreeting', RenderGreetingTask) {
    recipient.set(
        providers.gradleProperty('recipient').orElse('Mai')
    )
    templateFile.set(
        layout.projectDirectory.file('src/template/greeting.txt')
    )
    outputFile.set(
        layout.buildDirectory.file('generated/greeting.txt')
    )
}
~~~

**Why is the `base` plugin needed?** It provides the `clean` lifecycle task to delete the project's `buildDirectory`. If you prefer not to edit `build.gradle`, you can delete `build/generated` output directly using filesystem commands, though you should not assume `clean` is available in every Gradle project without a lifecycle plugin.

After adding the `base` plugin, run `renderGreeting` with `--build-cache` once first if the task implementation/model change altered the cache key. Once a cache entry exists:
- **`clean`** deletes project build outputs.
- **`renderGreeting`** can report **`FROM-CACHE`** and restore the output without calling `render()`.
- **The local build cache in `GRADLE_USER_HOME` remains**, because `clean` does not delete it.
- If no cache entry exists or it is invalid, the task executes and may store a new entry.

**Do not claim every `clean renderGreeting` run is guaranteed `FROM-CACHE`**: key/entry/cache enablement determine it.

### 7.11. Disabling Build Cache to prove task execution

~~~bash
./gradlew clean renderGreeting --no-build-cache --console=plain
~~~

Once outputs have been cleaned, the task must create fresh output. It cannot be `FROM-CACHE` because caching is disabled. Observe the logger line "Rendered greeting for Mai" when the task action runs.

To force execution without `clean`:

~~~bash
./gradlew renderGreeting --rerun-tasks --no-build-cache --console=plain
~~~

**`--rerun-tasks`** forces tasks to re-run even when inputs/outputs have not changed; **`--no-build-cache`** avoids loading from cache. This is a debugging/QA mode, not meant as a default for every build.

### 7.12. Changing a scalar input to see the cache key change

~~~bash
./gradlew renderGreeting \
  -Precipient=Lan \
  --build-cache --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat renderGreeting -Precipient=Lan --build-cache --console=plain
~~~

**New file:**

~~~text
Hello, Lan!
~~~

`recipient` is `@Input Property<String>`. Changing `Mai -> Lan` changes the input fingerprint; the cache key changes if everything else stays the same. The task can execute or hit `FROM-CACHE` if a cache entry for `Lan` was previously stored.

### 7.13. Changing the input file to see the cache key change

In **src/template/greeting.txt**, change:

~~~text
Hello
~~~

to:

~~~text
Welcome
~~~

Run the task with recipient `Mai`:

~~~bash
./gradlew renderGreeting -Precipient=Mai --build-cache
~~~

**New file:**

~~~text
Welcome, Mai!
~~~

Even though `@PathSensitive(NONE)` excludes the path from the fingerprint, **the file content is still included in the cache key**. `NONE` does not mean the file is ignored; it only ignores the path component. Revert the template back to `Hello` before running relocatability experiments that compare outputs.

### 7.14. Viewing cache miss diagnostic information

~~~bash
./gradlew renderGreeting --build-cache --info --console=plain
~~~

Gradle may print details about task up-to-date/cacheability, cache keys, and reasons cache was not used, depending on version and verbosity. For deep diagnosis:
- Use the official build cache debugging guide.
- Compare two builds using Build Scan/Develocity if your organization has access.
- Inspect task inputs/implementation classpath and normalized file paths.
- Do not grep for a fixed log sentence and treat it as a stable API.

## 8. Verifying output with standalone Java 17

We create a Java program that only reads the result file. It **requires no Gradle API**.

**src/main/java/demo/ReadGreeting.java**

~~~java
package demo;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadGreeting {
    private ReadGreeting() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Expected one output file path"
            );
        }
        String text = Files.readString(
                Path.of(args[0]),
                StandardCharsets.UTF_8
        );
        System.out.print(text);
    }
}
~~~

### 8.1. Linux/macOS

Ensure the template is currently `Hello` and `recipient` has no `-P` override:

~~~bash
./gradlew renderGreeting --build-cache
mkdir -p build/manual-classes
javac -encoding UTF-8 -d build/manual-classes \
  src/main/java/demo/ReadGreeting.java
java -cp build/manual-classes demo.ReadGreeting \
  build/generated/greeting.txt
~~~

**Exact stdout of the Java Reader:**

~~~text
Hello, Mai!
~~~

### 8.2. Windows PowerShell

~~~powershell
.\gradlew.bat renderGreeting --build-cache
New-Item -ItemType Directory -Force build\manual-classes | Out-Null
javac -encoding UTF-8 -d build\manual-classes src\main\java\demo\ReadGreeting.java
java -cp build\manual-classes demo.ReadGreeting build\generated\greeting.txt
~~~

The reader prints the same single line with a trailing LF. **This program verifies the artifact bytes/text**, not whether the artifact came from fresh execution or cache. To know provenance, check the task outcome.

### 8.3. Hashing the file for byte-for-byte verification

Linux/macOS:

~~~bash
sha256sum build/generated/greeting.txt
~~~

On macOS you can use:

~~~bash
shasum -a 256 build/generated/greeting.txt
~~~

Windows PowerShell:

~~~powershell
Get-FileHash build\generated\greeting.txt -Algorithm SHA256
~~~

The output is a hexadecimal digest depending on the actual bytes. **There is no need to memorize the digest**; compare digests between two checkouts/CI machines. When bytes are identical, SHA-256 will be identical (neglecting negligible collision probability); if they differ, investigate line endings, encoding, and output generation.

**Do not confuse the output file hash with the Gradle build cache key.** The cache key also includes task implementation and inputs, not just the output hash.

## 9. Testing relocatability across two checkouts with different paths

A **relocatable** task can use cached output even when the root directory changes. Test in steps:

1. Prepare checkout A and checkout B containing **the exact same sources and build logic**, including `build.gradle`, `settings.gradle`, `buildSrc`, and `src/template/greeting.txt`. **Do not copy `build/` or `.gradle/`** from A to B.
2. Use the **same Gradle Wrapper/JDK** on both. On the same machine, both share `GRADLE_USER_HOME` and the local build cache by default.
3. In A, run **`./gradlew clean renderGreeting --build-cache`** to generate/populate the cache entry.
4. In B, run **`./gradlew renderGreeting --build-cache --info`**.
5. Observe whether B's `renderGreeting` reports **`FROM-CACHE`**. If so, compare output files/hashes.
6. If not, compare task inputs, `buildSrc` implementation classpath, template bytes, wrapper/toolchain, and cache configuration.

**A cache miss does not by itself disprove task relocatability**: the cache entry might not have been pushed, might have been evicted, or implementation/environment might differ. Conversely, a cache hit **does not replace testing** that output is generated properly when execution actually runs.

### 9.1. Testing across two different machines

If A and B are on two different machines:
- Local caches are normally separate.
- A shared remote build cache or a supported cache-sharing mechanism is needed.
- Both use matching read credentials.
- A/CI must push a valid cache entry to the server.
- B downloads the entry when keys match.

**Do not copy the entire `~/.gradle` directory from one machine to another** as a standard practice. It holds many caches and metadata; using a supported remote cache provides a cleaner contract.

### 9.2. Why was @PathSensitive(NONE) chosen?

`RenderGreetingTask` only uses the **content bytes of the template**; its output does not write the filename or path. When templates share identical bytes across A and B, `NONE` excludes differing absolute checkout paths from the fingerprint.

If a task must print the filename into its output, you must switch to `NAME_ONLY` or `RELATIVE` and incorporate the filename into the logic properly; never keep `NONE` just to force cache hits.

### 9.3. Avoid adding the absolute checkout path to @Input

~~~java
// Anti-pattern: projectRootPath varies across two machines.
@Input
public abstract Property<String> getProjectRootPath();
~~~

If the task does not need the project root path to generate output, this property causes unnecessary cache misses. If the output truly depends on the path, simply removing `@Input` is **a correctness bug**; you must either redesign the output to be portable or accept non-relocatability.

### 9.4. File input hierarchies and RELATIVE

If a task processes a source tree:
- Relative paths can determine packages or resource paths.
- With `@InputFiles FileCollection`/`@InputDirectory DirectoryProperty`, use **`@PathSensitive(PathSensitivity.RELATIVE)`** when structure under the input root matters.
- Do not use `NONE` if two files with identical contents at different paths must produce two different outputs.

**Path normalization must reflect task semantics**, not serve as a tool to boost hit rates at all costs.

## 10. Configuring local and remote Build Cache

Gradle supports configuring local and remote build caches in **`settings.gradle`**. The local cache is available and enabled by default, yet Gradle **only uses the build cache when caching is enabled** via flag/property.

### 10.1. Local cache

An optional configuration:

~~~groovy
buildCache {
    local {
        enabled = true
        push = true
    }
}
~~~

Normally no declaration is needed when using defaults:
- Local cache is preconfigured.
- Local push is enabled by default when caching is used.
- Location sits in Gradle User Home and is managed by Gradle.

### 10.2. HTTP remote cache

**Illustrative configuration sample in `settings.gradle`**, not attached to the default lab unless you have a real server:

~~~groovy
import org.gradle.caching.http.HttpBuildCache

buildCache {
    remote(HttpBuildCache) {
        url = 'https://cache.example.invalid/cache/'
        push = providers.environmentVariable('CI')
                .map { it == 'true' }
                .getOrElse(false)
    }
}
~~~

**.invalid is an intentional placeholder, not a real server.** For real use, replace the URL with an endpoint provisioned by your organization and verify HTTPS/certificates/credentials. This sample only illustrates letting CI with `CI=true` push; additional policy/trust controls are needed before production rollout.

Gradle's remote HTTP cache reads via HTTP GET by cache key and writes via PUT by cache key when push is enabled. Do not confuse that endpoint with a **Maven repository**: Maven modules have group/artifact/version/metadata; build cache entries are keyed by task inputs.

### 10.3. Credentials for the remote cache

Another configuration when the remote server requires Basic authentication:

~~~groovy
import org.gradle.caching.http.HttpBuildCache

buildCache {
    remote(HttpBuildCache) {
        url = 'https://cache.example.invalid/cache/'
        push = providers.environmentVariable('CI')
                .map { it == 'true' }
                .getOrElse(false)

        credentials {
            username = providers.gradleProperty('cacheUsername')
                    .orElse('')
                    .get()
            password = providers.gradleProperty('cachePassword')
                    .orElse('')
                    .get()
        }
    }
}
~~~

This is an **alternative sample** to the remote block in section 10.2; do not place both `remote(HttpBuildCache)` blocks simultaneously. The password does not appear in the build script; it is read from the **`cachePassword`** Gradle property supplied by a CI secret manager or user.

One way to pass it via environment variables:

~~~text
ORG_GRADLE_PROJECT_cacheUsername
ORG_GRADLE_PROJECT_cachePassword
~~~

Do not commit real tokens into the repository's `gradle.properties`, do not print credentials to the console, and do not disable TLS verification to work around authentication errors.

**Note:** If credentials are required, let the build fail explicitly when secrets are missing instead of calling an endpoint with an empty username/password; `.orElse('')` in the snippet merely illustrates the value source and avoids reading an absent property during configuration, not a mandatory production best practice. In real systems, use provider configuration/validation matching security policy.

### 10.4. Push/read policies

| Source | Recommended permission | Reason |
|---|---|---|
| Trusted CI clean builds | Read + push | Produces validated cache entries |
| Developer machines | Read-only | Prevents poisoning from workspaces edited mid-build |
| Public/untrusted PR builds | Usually read-only, isolated per policy | Prevents untrusted code from writing to the shared cache |
| Release pipeline | Read and push per policy, with extra verification | Requires provenance and integrity |
| Local developer cache | Local read + push | Speeds up repeated builds on the same machine |

**Do not treat cached output as proof that tests just ran on the current machine.** For high-assurance release/integration checks, fresh test execution and separate cache policies may be required.

## 11. Cache hit rate and cost

Caching is not always faster than executing:
- Cache entries can be large and slow over the network.
- Cheap tasks like `Copy` may be faster to run than to restore.
- Compressing/decompressing large outputs incurs I/O and CPU overhead.
- Remote latency, congestion, and authentication failures cause slowdowns.
- If inputs are unstable, lookup overhead is paid with few hits.
- If Gradle must evaluate changed build logic/toolchains before lookup, configuration overhead remains.

Prioritize caching **CPU-intensive, deterministic tasks with moderate outputs** such as compilation, code generation, and suitable reports.

### 11.1. Metrics to track

| Metric | Question |
|---|---|
| Cache-eligible task count | How many tasks are eligible for caching? |
| Cache hit count/rate | How many eligible tasks receive `FROM-CACHE`? |
| Avoided execution time | How much total work was avoided? |
| Remote download time/bytes | Is cache retrieval cheaper than execution? |
| Remote upload time/bytes | Is pushing worthwhile? |
| Miss reasons | Which inputs or implementations keep changing? |
| Relocation success | Do two paths/CI agents share keys when expected? |
| Repeatability | Do identical inputs yield identical output hashes? |
| False-hit audit | Are hidden inputs causing wrong outputs without key changes? |

**Do not optimize hit rate by omitting real input declarations.** An honest cache miss is far better than a false cache hit returning a wrong binary.

## 12. Cache testing strategy for custom tasks

To prove a task is genuinely cacheable, test at least four independent properties:

1. **Correctness:** First execution produces outputs matching inputs.
2. **Up-to-date:** Unchanged inputs/outputs yield `UP-TO-DATE` on the next run.
3. **Cache reuse:** Deleting outputs or running in another workspace gives `FROM-CACHE` when an entry exists.
4. **Relocatability + repeatability:** Given identical semantic inputs in two roots, outputs have identical bytes and can share keys; if the task re-executes, bytes remain identical.

### 12.1. QA matrix

| Experiment | Inputs changed? | Cache entry available? | Expected outcome |
|---|---|---|---|
| Fresh workspace, empty cache | No | No | Task EXECUTED |
| Re-run in same workspace | No | Possible | UP-TO-DATE |
| `clean` + `--build-cache` | No | Yes | FROM-CACHE if eligible |
| `clean` + `--no-build-cache` | No | Not used | EXECUTED |
| `--rerun-tasks --no-build-cache` | No | Not used | EXECUTED |
| `recipient` Mai->Lan | Yes | Maybe not | EXECUTED or FROM-CACHE with Lan key |
| `template` Hello->Welcome | Yes | Maybe not | EXECUTED or FROM-CACHE with Welcome key |
| Checkout B same source, shared remote | No | Yes | FROM-CACHE if keys match |
| Different plugin/task class bytecode | Implementation changed | Key differs | MISS unless new entry already exists |
| Input path `ABSOLUTE` across checkouts | Path fingerprint changed | Key differs | Frequent MISS |
| Output contains hidden timestamp | Declared inputs unchanged | Keys may match | **Design flaw** despite cache hit |

These outcomes are **conditional expectations**, not fixed promises if the cache already holds multiple entries, Gradle changes implementations, or tasks are disabled.

### 12.2. Writing tests free of hidden state

If you want to reliably measure a cache miss:
- Use a temporary **isolated Gradle User Home/cache** for the experiment, or a controlled test namespace.
- Avoid deleting `~/.gradle` machine-wide in a real working environment.
- Run a clean build and record Gradle Wrapper/JDK versions.
- Do not copy `build/` and `.gradle` from producer checkout to consumer checkout when testing cross-directory caching.
- Do not edit templates while a task is running.
- Check file hashes, not just file existence.
- Use `--info` or Develocity Build Scan when comparing key/input fingerprints.

### 12.3. Gradle TestKit for plugin tasks

A custom task plugin can use **Gradle TestKit/`GradleRunner`** to run the same plugin across two temporary directories:
- Test 1: create project A, run the task with `--build-cache`, verify output and `TaskOutcome.SUCCESS`.
- Test 2: re-run A, verify `TaskOutcome.UP_TO_DATE` in a stable environment.
- Test 3: create B with equivalent source/config using a shared cache directory, verify `TaskOutcome.FROM_CACHE` when supported.
- Test 4: change inputs/properties, assert expected bytes and corresponding cache miss/hit.
- Test 5: run A/B with different paths and compare output hashes; ensure outputs do not embed checkout paths.

**TestKit tests must control `GradleUserHome`/classpath** when testing cross-build caching. Never invoke `GradleRunner` once and declare relocatability verified.

## 13. Common mistakes and fixes

### Mistake 1 — Running a task twice gives UP-TO-DATE instead of FROM-CACHE on the second run

**Cause:** The workspace still has outputs matching the inputs, so Gradle does not need to load from cache.

**Fix:** This is usually correct behavior. To test build cache retrieval, use `clean` or an isolated checkout with `--build-cache`, preserving the cache entry.

### Mistake 2 — Task is still FROM-CACHE after clean

**Cause:** `clean` deletes build outputs, not the local build cache in Gradle User Home.

**Fix:** No fix needed if intended. If fresh execution is required, combine `--no-build-cache` with `clean`, or use `--rerun-tasks` to force execution depending on your goal.

### Mistake 3 — --no-build-cache yet task is UP-TO-DATE

**Cause:** Up-to-date checks are independent of the build cache.

**Fix:** If a rerun is needed, use `--rerun-tasks`; if you just need valid outputs, `UP-TO-DATE` is accurate.

### Mistake 4 — Two machines have the same source yet different cache keys

**Cause:** Normalized input paths, `buildSrc`/plugin implementation, toolchains, dependency versions, compiler flags, or environment inputs may differ.

**Fix:** Compare cache keys and input fingerprints with `--info`/Build Scan; do not assume the cache server is broken.

### Mistake 5 — Input file at a different path causes a miss

**Cause:** `@InputFile` lacks `@PathSensitive`, so it defaults to `ABSOLUTE` normalization, or an `@Input String` holds an absolute path.

**Fix:** Choose `NONE`/`NAME_ONLY`/`RELATIVE` if behavior permits; never strip path information that actually affects outputs.

### Mistake 6 — Cache hit yet wrong output

**Cause:** Undeclared hidden inputs: environment, clock, external API, system properties, or unmodeled input files; possibly cache poisoning.

**Fix:** Audit every dependency of the task action, declare real inputs, and enforce trusted cache writers. Run fresh execution and compare hashes to diagnose.

### Mistake 7 — Task has @CacheableTask yet does not use cache

**Cause:** Build cache is off, task type has cacheability restrictions, outputs overlap, validation errors exist, or task has no outputs.

**Fix:** Check `--info`, task annotations/outputs, cache settings, and task status; merely adding `@CacheableTask` is not enough.

### Mistake 8 — Changing toolchain/JDK causes cache misses

**Cause:** Compiler toolchains and implementation inputs can affect cache keys or output semantics.

**Fix:** Pin Gradle Wrapper/JDK/toolchain per policy; never force reusing cached bytes from an incompatible toolchain.

### Mistake 9 — JAR changes hash even though source did not change

**Cause:** Timestamps, file ordering, manifest build numbers, archive metadata, or non-deterministic tool output.

**Fix:** Configure reproducible archives, check manifest values and generated resources, and avoid relying on timestamps.

### Mistake 10 — @PathSensitive(NONE) causes false hits

**Cause:** The task actually uses the filename/path in its output yet told Gradle that paths do not matter.

**Fix:** Use `NAME_ONLY`/`RELATIVE`/`ABSOLUTE` matching behavior; add tests changing paths while keeping bytes identical.

### Mistake 11 — Low cache hit rate due to dynamic versions

**Cause:** `-SNAPSHOT`, `+` versions, changing artifact metadata, or unstable dependencies.

**Fix:** Pin versions/lock dependencies where appropriate; verify resolution before analyzing task caching.

### Mistake 12 — --refresh-dependencies does not force fresh task execution

**Cause:** `--refresh-dependencies` governs dependency resolution; it does not disable up-to-date checks/build cache.

**Fix:** Use flags matched to the problem: `--rerun-tasks`, `--no-build-cache`, and `--refresh-dependencies` serve different purposes.

### Mistake 13 — Remote cache has the entry yet machine B misses

**Cause:** Credentials/network/permissions, key mismatch, server entry eviction, or differing Gradle versions.

**Fix:** Check GET access and build cache debug logs, and compare normalized inputs and toolchains. Never enable insecure HTTP/TLS to bypass errors.

### Mistake 14 — Allowing developers to push fills the cache with untrusted outputs

**Cause:** Uncontrolled shared cache writers or build inputs edited while tasks are running.

**Fix:** Trusted CI push, developers read-only; use HTTPS, auth, access control, and CI validation.

### Mistake 15 — Gradle cache holds JARs yet a FROM-CACHE test command did not run new JUnit tests

**Cause:** Cached `Test` outputs were restored. The build cache exists for reuse, not to guarantee fresh test execution.

**Fix:** If policy requires tests to execute on the current CI job, use `--rerun-tasks --no-build-cache` for the appropriate `Test` task and inspect test events.

### Mistake 16 — One task writes to the same output folder as another task

**Cause:** Overlapping output files prevent Gradle from cleanly managing snapshots/cache and can cause races.

**Fix:** Separate output ownership clearly and declare non-overlapping `@OutputFile`/`@OutputDirectory`.

### Mistake 17 — Very cheap task is slower to load from cache than execute

**Cause:** I/O/network/compression overhead exceeds the cost of avoided work.

**Fix:** Do not cache that task or narrow the scope of cached tasks; measure real latency and bytes.

### Mistake 18 — Confusing Configuration Cache with Build Cache

**Cause:** Both mechanisms contain the word "cache," yet their stored data and keys differ.

**Fix:** Configuration Cache is for the configured task graph; Build Cache is for task outputs. They have separate flags and locations.

### Mistake 19 — Testing relocatability across two checkouts while copying build/ and .gradle/

**Cause:** Old outputs and local state mask reality, yielding `UP-TO-DATE` without using the shared cache.

**Fix:** Create a clean checkout B, copy only sources/build logic/Wrapper, and keep the shared remote/local build cache per test design.

### Mistake 20 — Using @Input Property<String> containing a full absolute output path

**Cause:** Output destination paths should not automatically be treated as inputs if they do not affect bytes. Putting them into scalar keys breaks cross-machine caching.

**Fix:** Use `@OutputFile RegularFileProperty`; never stringify output paths into `@Input` just to pass a file location.

### Mistake 21 — Generated output embeds hostname/user home

**Cause:** Output is non-repeatable across machines and can also cause false cache hits.

**Fix:** Remove machine-specific metadata or declare intentional inputs; test byte-for-byte across machines.

### Mistake 22 — CI cache hit leads the team to conclude code was recompiled today

**Cause:** `FROM-CACHE` is reusing compiled outputs, not a fresh compiler invocation.

**Fix:** Report task outcomes accurately; use a fresh-build policy when binary provenance different from reuse is required.

## 14. Checklist for reviewing a cacheable Gradle task

1. Is the task type genuinely suitable for output caching?
2. Is `@CacheableTask` applied properly on the type, and is caching enabled when used?
3. Are the task implementation and task actions tracked stably by Gradle?
4. Do all scalar values affecting output have proper `@Input` or `TaskInputs`?
5. Do all input files have appropriate `@InputFile`/`@InputFiles`?
6. Do file paths have `@PathSensitive` matching semantics?
7. Do classpath inputs use `@Classpath`/`@CompileClasspath` when appropriate?
8. Do task outputs have `@OutputFile`/`@OutputDirectory`?
9. Are there any missing or extra output files outside the contract?
10. Do any other tasks overwrite/overlap the output folder?
11. Are there hidden clocks/randomness/network/usernames/hostnames?
12. Are UTF-8 charset and newline policies explicit?
13. Are collections/files sorted in deterministic order?
14. Do archives have reproducible timestamps/file order when needed?
15. Do outputs embed absolute checkout paths?
16. Are build logic/plugin/JDK/Gradle Wrapper versions consistent?
17. Are dependency versions pinned or stably managed?
18. Do two clean checkouts produce identical output SHA-256 on real execution?
19. Does re-running in the same workspace yield `UP-TO-DATE`?
20. Does `clean` + cached entry yield `FROM-CACHE`?
21. Does the remote cache enforce TLS/auth and a trusted push policy?
22. Are developer machines restricted to read-only on the remote cache where appropriate?
23. Are legitimate cache misses distinguished from dangerous false hits?
24. Are logs/build scans available to explain why keys differ?
25. Are there negative tests changing template, recipient, and tool versions?
26. Has relocation across directories/machines been tested?
27. Is task output correctness verified rather than just hit rate?
28. Do reports avoid equating `FROM-CACHE` with fresh test/compiler execution?

## 15. Self-check exercises

**Exercise 1.** Why does an `UP-TO-DATE` task differ from `FROM-CACHE` even though neither invokes `@TaskAction`?

**Exercise 2.** Does Gradle's cache key consist solely of the source file's SHA256?

**Exercise 3.** Must the task path `:app:compileJava` appear in the build cache key?

**Exercise 4.** Why can identical sources still cause a cache miss when plugin/task implementation changes?

**Exercise 5.** Does `@CacheableTask` enable the build cache automatically?

**Exercise 6.** Why can a custom task with `@Input`/`@Output` still be `UP-TO-DATE` yet never load `FROM-CACHE`?

**Exercise 7.** Why can the build cache work across two checkouts at different paths on the same machine?

**Exercise 8.** If user homes A and B are separate, is a remote cache needed for two different machines to share outputs?

**Exercise 9.** For the lab's `templateFile`, why is `PathSensitivity.NONE` valid?

**Exercise 10.** If the task puts the template's basename into the output, can you still keep `NONE` without changing the design?

**Exercise 11.** Why can an output containing `Instant.now()` without `@Input` cause false cache hits?

**Exercise 12.** When should `RELATIVE` be used instead of `ABSOLUTE`?

**Exercise 13.** Should an `@OutputFile` path inside `build/` also be manually added to an `@Input String` to make the key "complete"?

**Exercise 14.** Is it always safe for a custom task compiling code on different JDKs to reuse binary cache entries?

**Exercise 15.** What does `clean` delete, and what does it leave untouched regarding the build cache?

**Exercise 16.** Does `--no-build-cache` guarantee that a task executes freshly?

**Exercise 17.** Does `--refresh-dependencies` perform the same function as `--rerun-tasks`?

**Exercise 18.** What does serializing a Map output in an arbitrary order affect?

**Exercise 19.** Why are overlapping output directories dangerous for caching?

**Exercise 20.** Should a remote upload task be marked cacheable merely because it has an `@Input` URL?

**Exercise 21.** Why is "trusted CI push, developer remote read-only" a sensible policy?

**Exercise 22.** State the four tests to verify cacheability/relocatability.

**Exercise 23.** If the template changes `Hello -> Welcome` yet Gradle still returns `FROM-CACHE` with `Hello`, where is the likely bug?

**Exercise 24.** Two machines get `FROM-CACHE` with identical output SHA-256; can you declare that JUnit tests just ran on both?

### Suggested answers

1. `UP-TO-DATE` reuses outputs already present in the workspace; `FROM-CACHE` restores cached outputs from a matching key.
2. **No.** The key also includes task/action implementation, output property names, and all declared inputs.
3. **No.** Task paths are not part of the build cache key by default.
4. Task implementation/classpath are included in the key to avoid reusing outputs from different code.
5. **No.** You must enable `--build-cache` or `org.gradle.caching=true`, and the task must be eligible.
6. Custom task types are not cacheable by default; they must explicitly opt in along with complete inputs/outputs.
7. Two checkouts sharing the same Gradle User Home can share the local cache if keys match and the task is relocatable.
8. **Generally yes**, because local caches are per-machine; use a supported remote cache.
9. The task only uses template bytes, not the path or filename.
10. **No.** You must use normalization reflecting filename semantics, such as `NAME_ONLY` or `RELATIVE`.
11. Identical declared inputs produce the same key, while real execution produces different bytes.
12. When the relative hierarchy matters, yet the absolute checkout location does not.
13. **No**, unless the absolute output path genuinely affects bytes; use `@OutputFile`.
14. **Not necessarily.** Compiler/toolchain/platform semantics must be compatible and properly modeled.
15. `clean` deletes project build outputs; it does not automatically delete the local build cache in Gradle User Home.
16. **No.** Up-to-date checks can still skip the task; use `--rerun-tasks` when needed.
17. **No.** `--refresh-dependencies` manages resolution; `--rerun-tasks` manages task execution.
18. It makes output non-deterministic, causing byte differences and cache invalidation/poisoning.
19. Gradle struggles to track ownership, may disable caching, and risks stale outputs/races.
20. **No.** Remote side effects are not guaranteed to happen if the task action is skipped.
21. It limits cache poisoning from untrusted workspaces while maintaining an auditable source.
22. Correctness, up-to-date, clean cached reuse, and two-directory relocation/byte-for-byte comparison.
23. Input `templateFile` was not declared/fingerprinted properly, a bad cache entry exists, or there is a side effect/poisoning issue.
24. **No.** `FROM-CACHE` means the task action was skipped on the current run.

## 16. Official documentation

- [Gradle User Manual — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): build cache enablement, local/remote caches, cache keys, built-in cacheable tasks, and HTTP cache.
- [Gradle User Manual — Build Cache Concepts](https://docs.gradle.org/current/userguide/build_cache_concepts.html): cache key constituents, repeatable outputs, stable inputs, relocatability, input normalization, and overlapping outputs.
- [Gradle User Manual — Build Cache Use Cases](https://docs.gradle.org/current/userguide/build_cache_use_cases.html): cache reuse across branches/developers, CI-populated remote caches, and shared-cache safety.
- [Gradle User Manual — Debugging Build Cache Misses](https://docs.gradle.org/current/userguide/build_cache_debugging.html): cache key diagnostics and testing relocation across two checkouts.
- [Gradle User Manual — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): task input/output snapshots, up-to-date checks, and annotations.
- [Gradle User Manual — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): Configuration Cache vs. Build Cache.
- [Gradle User Manual — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): modules cache and `--refresh-dependencies`.
- [Gradle User Manual — Best Practices for Performance](https://docs.gradle.org/current/userguide/best_practices_performance.html): reproducible encoding, build caching, and performance.
- [Gradle User Manual — Task Input/Output Annotations](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): `@CacheableTask`, `@InputFile`, `@PathSensitive`, `@OutputFile`.
- [Gradle API — PathSensitivity](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/PathSensitivity.html): `ABSOLUTE`, `RELATIVE`, `NAME_ONLY`, `NONE`.
- [Gradle API — CacheableTask](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/CacheableTask.html): opt-in cacheability requirements.
- [Gradle API — HttpBuildCache](https://docs.gradle.org/current/javadoc/org/gradle/caching/http/HttpBuildCache.html): remote HTTP build cache credentials/security.

**Key takeaways:** A **Build Cache key** depends on the task implementation/actions, output property names, and declared inputs; it is **not merely the task name or a source hash**. To reuse across machines, you need identical semantic inputs, matching toolchains/plugins/build logic, and **accurate path normalization**. For **safe** reuse, tasks must produce identical bytes for identical inputs, avoid reading hidden environment/time/randomness, and avoid overlapping output writes. **`UP-TO-DATE`** differs from **`FROM-CACHE`**; **`Configuration Cache`** and **`dependency cache`** are separate layers. Prioritize trusted CI pushes, developer remote read-only access, and verify correctness with output hashes and tests before optimizing cache hit rates.
