# The Input and Output Contract of a Custom Build Step

A custom build step is work added to the build pipeline by a project or plugin—such as generating source code, building a documentation index, transforming configuration files, checking conventions, generating reports, or preparing resources prior to packaging. For that step to operate reliably, the build tool needs to know which data it reads, which results it produces, and which steps it must run before or after.

Together, these details form the **input and output contract** of the build step. The contract describes the conditions required for the work to run correctly and enables the build tool to decide when to re-run, when outputs can be reused, and which downstream steps can consume those outputs.

A clear contract typically answers:

- Which files, directories, dependencies, parameters, and configuration does the build step read?
- Which values can alter its output?
- Which files or data does the build step produce, and where do they live?
- Which results from prior steps does the build step need?
- Which downstream steps must wait for these results?
- If inputs have not changed, can the work be skipped or outputs reused?
- If execution fails midway, how do we avoid leaving half-written outputs behind?

When learning build tools, separate three concerns that are often conflated: **declaring inputs and outputs**, **declaring dependencies between steps**, and **executing the work**. A step may know which file it needs without the build tool knowing which step creates it. A step may be ordered after another step while the build tool still does not know which outputs to track for validity checks or incremental build optimization.

## 1. What Does a Build Step's Contract Include?

Consider a step that builds an index from Markdown files in `src/catalog` and writes the result to `build/generated/catalog/catalog.md`.

| Component | Example in index-generation step | Why it must be declared |
|---|---|---|
| File inputs | `*.md` files in `src/catalog` | Changing contents or adding/deleting files can alter the output |
| Value inputs | Title `Catalog` or output language | Changing configuration can alter the output even if source files are unchanged |
| Environment inputs | Formatter version, locale, or toolchain if the work depends on them | Helps define execution conditions and reproducibility |
| Outputs | `build/generated/catalog/catalog.md` | Tells the build tool which file is produced so downstream steps can consume it |
| Dependencies | Index generation must complete before packaging docs | Establishes the correct execution order |
| Re-run rules | Re-run when source files, title, or relevant tools change | Prevents using stale results when inputs differ |

A concise representation is:

```text
generateCatalog(
    inputs = [src/catalog/**/*.md, catalogTitle, formatterVersion],
    outputs = [build/generated/catalog/catalog.md]
)
```

This is descriptive notation, not common syntax across Maven, Gradle, or Ant. Each tool has its own declaration mechanisms.

### 1.1. Inputs Are More Than Just Files

Inputs include all information that can influence a build step's output. Beyond files, inputs can include:

- strings, numbers, boolean flags, or lists of options;
- language level, JDK, compiler, or formatter versions;
- classpaths or dependency sets;
- configuration read from properties files;
- schemas, templates, or config files referenced by a tool;
- environment variables or system properties if the algorithm genuinely depends on them.

For example, if a code-generation step emits different code depending on schema version, `schemaVersion` must be treated as an input. If a text-formatting step depends on locale, locale also affects the output. Omitting an influential factor may cause the build tool to assume inputs are unchanged and reuse stale outputs when the outcome should differ.

Do not arbitrarily dump every machine detail into inputs. Include in the contract only factors that meaningfully affect the result or execution conditions. The goal is to model real dependencies accurately.

### 1.2. Outputs Must Be Identifiable

Outputs are files or directories that the build step is responsible for creating or updating. Examples:

- generated Java source files;
- transformed resource files;
- JAR/WAR archives or distribution packages;
- test reports or analysis reports;
- indexes, manifests, or metadata;
- directories containing multiple auto-generated files.

Place outputs in tool-managed build directories such as `build/generated`, `target/generated-sources`, or `target/generated-resources`. These directories can be deleted and regenerated on a clean build. Avoid writing generated files into developer-managed source directories, as stale outputs can accidentally be committed, cause conflicts, or mask cases where the tool failed to regenerate a file.

Outputs must have a clear owner. If two tasks write to the same file, the build can fail under parallel execution or when one task is skipped via cache. Each output should belong to a single producing step; other steps should only read it.

### 1.3. Inputs, Outputs, and Dependencies Are Three Distinct Relationships

Suppose `generateCatalog` reads Markdown and writes an index file; `packageDocs` packages that index file into a ZIP.

- The input/output relationship of `generateCatalog` states that Markdown files are inputs and the index file is the output.
- The dependency relationship states that `packageDocs` requires the result of `generateCatalog`.
- The execution code defines how Markdown is read, content constructed, and the index file written.

If you merely schedule `packageDocs` after `generateCatalog` via fixed ordering, the build tool may still not know which file is produced. If you merely declare that `packageDocs` reads the index file without wiring it to the producing task, the build might run before the file exists. Both data flow and execution dependencies must be modeled.

## 2. Why Does the Input/Output Contract Matter?

### 2.1. Determining When to Re-Run

A build tool needs a step's inputs to judge whether prior results are still usable. If source file contents change, outputs may be stale. If only an unrelated file in the repository changes, that step does not need to re-run.

Example:

| Change | Does index generation need to re-run? | Reason |
|---|---|---|
| Edit a Markdown file in `src/catalog` | Yes | Source contents changed |
| Add a new Markdown file in source directory | Yes | Input file set changed |
| Delete a previously indexed Markdown file | Yes | Output must drop stale content |
| Change the index title | Yes | Input parameter changed |
| Edit an unrelated Java file | Usually no | Not part of declared inputs |
| Delete the task's output file | Yes | Result must be regenerated |

Making accurate decisions depends on contract completeness. Under-declaring inputs can yield stale outputs. Over-declaring inputs causes unnecessary re-runs and slows down builds.

### 2.2. Enabling Incremental Builds

In large projects, not every change warrants re-running the entire pipeline. When steps accurately declare inputs, outputs, and dependencies, the build tool can execute only the affected portion of work.

For example, changing a documentation file only requires rebuilding the documentation index and docs bundle. It should not require recompiling all Java code if those steps do not depend on documentation.

### 2.3. Supporting Parallel Execution

Build tools can run independent steps concurrently. Clear contracts clarify which tasks read which data and where each writes its outputs. If two tasks write to the same file, or one reads an output before its producer finishes, parallel builds can yield non-deterministic results.

Never rely on accidental task execution order to hide a missing dependency. Declare true data relationships or dependencies so the build tool can schedule work safely.

### 2.4. Supporting Caching and Reproducible Builds

When inputs are fully declared and the work is deterministic, the build tool can reuse previously generated outputs. With a build cache, results can be pulled from local or shared caches if the input key matches and the task is marked cacheable.

This is safe only when outputs truly depend solely on declared inputs. If a task quietly reads unlisted files, uses current time, calls network services, or depends on an undeclared environment variable, the cache can return invalid results.

## 3. Design the Contract Before Writing Implementation Code

Before creating a task or plugin goal, write out the contract in plain language. For the Markdown index example:

**Purpose:** generate a single index file from all Markdown files in a source directory.

**Inputs:**

- source directory `src/catalog` and the contents of the Markdown files inside it;
- title supplied by configuration `catalogTitle`;
- UTF-8 encoding rule;
- formatter version or formatting rules if an external formatter is used.

**Outputs:**

- one file `build/generated/catalog/catalog.md`;
- deterministic file contents ordered by relative path;
- file always written in UTF-8.

**Re-run conditions:**

- source files are added, modified, or deleted;
- title changes;
- formatting rules or tool versions affecting the output change;
- output file is deleted.

**Completion criteria:**

- all inputs are read successfully;
- output is written completely;
- on error, the task fails clearly without leaving a partial file that looks valid.

Writing this out helps choose the right property types in your build tool. If the output is a single file, declare an output file. If it is a structured set of files, declare an output directory. If a parameter is a config value, declare a scalar input. If an input is a classpath, use a specialized classpath input type so the build tool handles dependency semantics properly.

## 4. Designing Good Inputs

### 4.1. Declare All Data Affecting the Outcome

A build step should never hunt for extra inputs in undocumented places. If the work needs templates, schemas, or config files, put them in the contract. If it reads a directory, declare that directory or the file collection inside it.

For example, a schema-to-code generation task might have:

| Input | Example |
|---|---|
| Schema | `src/main/schema/customer.yaml` |
| Template | `src/main/templates/model.tpl` |
| Generator version | `generatorVersion = 2.4` |
| Target package | `com.example.generated` |
| Output language | `java` |

If the generator changes code output between versions 2.3 and 2.4, the generator version affects the result. If it is upgraded without being reflected in the inputs, the build tool may reuse code generated by the old version.

### 4.2. Distinguish Single Files, File Collections, and Directories

Build tools typically offer distinct declarations for:

- a single specific file;
- multiple files or a file collection;
- an input directory;
- a classpath or artifact set;
- a scalar value such as a string, number, or boolean.

Choose the declaration matching the data's semantics. For example, a classpath is not just a generic list of files: artifact ordering and contents can affect how the compiler resolves classes. Build tools may provide specialized input types to normalize fingerprint calculation appropriately.

### 4.3. Specify Path Comparison Semantics

For file inputs, file paths can also influence outputs. There are at least three common views:

- **Relative path:** considers only a file's position within the input root directory. Suitable when outputs contain relative paths and builds may run in different checkout directories.
- **Absolute path:** the full path is part of the input. Use only when absolute location actually affects the output.
- **File name only:** only filenames matter; parent directories do not affect fingerprinting. Useful for certain tasks, though name collisions can happen if multiple directories hold files with the same name.

Choosing the wrong path sensitivity can prevent cache sharing across machines or miss meaningful changes. If outputs contain only relative paths, relative path fingerprinting is usually appropriate.

### 4.4. Do Not Hide Inputs in the Environment

The following practices easily make tasks hard to reproduce:

- reading `System.getenv("BUILD_MODE")` without declaring that value;
- taking the current time to write a timestamp into a file;
- reading a configuration file in the user's home directory;
- calling an HTTP API to fetch the latest data;
- using a globally installed tool version without pinning or recording its version;
- relying on the machine's default locale or timezone without specifying them.

If such a factor is genuinely required, include it in the contract or redesign the step to avoid depending on it. For changing network data, download the data as a separately managed versioned/checksummed input artifact first, then let the build step process that artifact like a normal file.

### 4.5. Handling Optional Inputs

Some inputs may not exist. Distinguish among:

- required inputs: if missing, the task must fail;
- optional inputs: if missing, apply documented default behavior;
- potentially empty input sets: zero files is still a valid state and must have a defined output rule.

Do not silently ignore a missing required file. A report-generating task might emit an empty report when there is no data; a schema-compiling task should fail if the schema is missing. Behavior must be decided based on the step's purpose.

## 5. Designing Good Outputs

### 5.1. Every Output Has an Owned Location

Choose a dedicated directory for task outputs. Example:

```text
project/
├── src/
│   └── catalog/
│       ├── intro.md
│       └── products/
│           └── item-a.md
└── build/
    └── generated/
        └── catalog/
            └── catalog.md
```

`build/` holds regenerable outputs. Users can delete this directory and rebuild. Avoid placing outputs alongside source files without a compelling reason.

### 5.2. Avoid Overwriting Inputs

A file-transformation task should not overwrite its own source files unless the work is explicitly designed for in-place modification and the build tool can handle it safely. Overwriting inputs risks destroying data, making the next run read already-transformed output instead of original input, or creating unpredictable loops.

A safe pattern is typically:

1. read inputs;
2. build complete contents in memory or a temporary file;
3. validate results;
4. write to a separate output;
5. replace the previous output once writing succeeds.

For large files, write to a temporary file on the same filesystem and rename it to the final output. This reduces the risk of leaving half-written outputs if the process fails.

### 5.3. Output Files vs. Output Directories

If a task produces a single file, declare an explicit output file. If a task creates multiple files whose names or structure vary with inputs, declare an output directory. Do not declare an overly broad directory such as all of `build/` when the task only owns a subdirectory; doing so causes ownership conflicts across tasks and hurts caching.

If a task produces a fixed set of multiple output files, declare them all. If the output count varies, a dedicated output directory is usually better.

### 5.4. Cleaning Stale Outputs When Inputs Are Deleted

Suppose on the first run a source directory has three files and the task generates three output parts. Later, one source file is deleted. The next build must remove the corresponding content from the output.

If a task only appends or updates new files without pruning stale outputs, artifacts can retain deleted data. With an output directory, a task should generally own the entire directory and regenerate its contents consistently. Never delete a directory that other tasks also write to.

### 5.5. Never Use Outputs to Store Secrets

Outputs are artifacts that may be stored in a build cache or shared across machines. Never write tokens, passwords, private keys, or sensitive data into outputs or logs. If a task needs a secret to access a service, carefully evaluate caching, access scope, and leakage risks via fingerprints or outputs. Tasks depending on secrets are generally unsuitable for normal caching.

## 6. Determinism and Reproducibility

A build step is deterministic when the same set of inputs and documented environment yield the same output. This is essential for incremental builds and the build cache to work reliably.

Common sources of non-determinism include:

- traversing files in an uncontrolled order;
- embedding current timestamps into outputs;
- using random numbers without a declared seed;
- writing developer-machine absolute paths into generated files;
- relying on default locale, timezone, or encoding;
- fetching mutable content from the internet;
- reading environment variables or files outside the contract;
- using unlocked dependency versions;
- writing outputs from multiple tasks concurrently.

To improve reproducibility:

1. sort file lists using a deterministic rule;
2. specify an explicit encoding such as UTF-8;
3. define a fixed date/time format or omit timestamps if unnecessary;
4. pin generator and dependency versions;
5. use relative paths where appropriate;
6. declare all configuration affecting the result;
7. avoid direct network access inside tasks meant to be reproducible;
8. ensure no output is written concurrently by multiple steps.

Not every task needs to be cached. If a task pushes data to a remote service, creates a release with side effects, or depends on external state, re-running and caching need separate consideration. A clear contract remains valuable even when caching is disabled.

## 7. Dependencies Between Build Steps

Inputs and outputs tell you where data flows. Dependencies tell you when work is allowed to execute.

Example:

```mermaid
flowchart TD
    A[Markdown sources] --> B[generateCatalog]
    C[catalogTitle] --> B
    B --> D[packageDocs]
    E[Application classes] --> F[packageApplication]
    D --> G[assembleDistribution]
    F --> G
```

`generateCatalog` depends on Markdown files and the title. `packageDocs` consumes that task's output. `packageApplication` can run independently of generating the documentation index. `assembleDistribution` waits for both artifacts.

A good build graph expresses true data relationships. If task B reads a file produced by task A, connect B to A's output using a mechanism the build tool understands. Do not rely on users remembering to run task A before task B.

### 7.1. Data Relationships vs. Ordering Relationships

Some build tools allow declaring dependencies directly by task or target name. That expresses ordering. Some mechanisms also allow passing the previous step's output directly as the next step's input. Passing outputs is generally superior because it both represents data flow and lets the build tool infer execution order.

If a task only needs to run after another task due to a side effect, declare the dependency with the appropriate mechanism and consider whether that side effect can be turned into an explicit artifact. Explicit artifacts are usually easier to verify, cache, and reuse.

### 7.2. Do Not Create Artificial Dependencies

If two tasks share no data and do not require ordering, do not force one to depend on the other merely to make logs look sequential. Unnecessary dependencies reduce parallelism and complicate the build graph.

Conversely, if data is produced by another task, never omit the dependency simply because the file usually already exists on a developer's machine. A clean build or fresh CI runner will not have that file.

## 8. Gradle: Declaring Contracts Directly on Tasks

Gradle has a task model with typed input and output properties. A task type can declare data categories with annotations so Gradle can validate them, track changes, and support incremental execution or the build cache.

### 8.1. Common Annotations

| Annotation or property type | Meaning | Examples |
|---|---|---|
| `@Input` | Scalar value affecting the outcome | Title, mode, generator version |
| `@InputFile` | A single input file | A schema or template |
| `@InputFiles` | A collection of input files | Multiple source files |
| `@InputDirectory` | An input directory | Directory containing schemas or docs |
| `@Classpath` | Input classpath | JARs used by a compiler or processor |
| `@CompileClasspath` | Classpath used in a compilation context | Class APIs needed to compile |
| `@Nested` | An object with nested input properties | Configuration object with declared fields |
| `@OutputFile` | A single file created by the task | Index file |
| `@OutputFiles` | A set of output files | Multiple generated files with fixed paths |
| `@OutputDirectory` | Output directory managed by the task | Generated source directory |
| `@Internal` | Property needed by implementation but excluded from fingerprint | Internal reference derived from another input |
| `@LocalState` | Local state that is not a shareable output | Scratch data supporting incremental execution |

Annotations must reflect true semantics. Never use `@Internal` to hide data that genuinely affects output. If a property is needed for the result yet left undeclared, Gradle may fail to detect when the task must re-run.

### 8.2. Example Task Type Generating an Index

The example below defines a Kotlin task type. You can place the task class in `build-logic` or `buildSrc`, then apply it in the build. The task reads Markdown files in a directory, sorts them by relative path, and generates an index file.

```kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

@CacheableTask
abstract class GenerateCatalog : DefaultTask() {

    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceDirectory: DirectoryProperty

    @get:Input
    abstract val title: Property<String>

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val root = sourceDirectory.get().asFile
        val files = root.walkTopDown()
            .filter { it.isFile && it.extension.equals("md", ignoreCase = true) }
            .sortedBy { it.relativeTo(root).invariantSeparatorsPath }
            .toList()

        val content = buildString {
            append(title.get()).append('\n')
            files.forEach { file ->
                val relativePath = file.relativeTo(root).invariantSeparatorsPath
                append("\n## ").append(relativePath).append('\n')
                append(file.readText(Charsets.UTF_8)).append('\n')
            }
        }

        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(content, Charsets.UTF_8)
    }
}
```

In this task:

- `sourceDirectory` is a directory input. `@PathSensitive(PathSensitivity.RELATIVE)` states that relative paths inside the directory matter, while the absolute checkout path does not belong in the fingerprint.
- `title` is a scalar input. Changing the title requires the task to re-run.
- `outputFile` is the file owned by the task.
- The file list is sorted by relative path so the output order is stable.
- Encoding is explicitly set to UTF-8.
- `@CacheableTask` lets the task participate in the build cache when its implementation truly satisfies safe caching conditions.

Registering the task in `build.gradle.kts`:

```kotlin
tasks.register<GenerateCatalog>("generateCatalog") {
    sourceDirectory.set(layout.projectDirectory.dir("src/catalog"))
    title.set(providers.gradleProperty("catalogTitle").orElse("Catalog"))
    outputFile.set(layout.buildDirectory.file("generated/catalog/catalog.md"))
}
```

The task can be invoked with:

```bash
./gradlew generateCatalog
```

The output path sits under `build/`, so it can be regenerated after running `clean`. `catalogTitle` can be passed via a Gradle property, such as `-PcatalogTitle="Product Catalog"`; because it is wired to an `@Input` property, changing its value alters the fingerprint.

### 8.3. Wiring Outputs to Consuming Tasks

Suppose another task needs to package the index file. Have the consuming task accept the output provider from the producing task rather than duplicating the raw file path in two places.

```kotlin
val generateCatalog = tasks.named<GenerateCatalog>("generateCatalog")

tasks.register<Zip>("packageCatalog") {
    from(generateCatalog.flatMap { it.outputFile })
    archiveFileName.set("catalog.zip")
    destinationDirectory.set(layout.buildDirectory.dir("distributions"))
}
```

When a task's output is wired through a provider as shown above, Gradle infers that the producing task is a prerequisite dependency. `packageCatalog` receives the exact file supplied by `generateCatalog`.

If you write only `from(layout.buildDirectory.file("generated/catalog/catalog.md"))` without connecting to the producing task, Gradle may not know it needs to run `generateCatalog` first. The file might happen to exist on a developer's machine, yet a clean build or CI run will fail.

### 8.4. Incremental Execution and the Build Cache

Gradle tracks task state based on declared inputs and outputs. When inputs are unchanged and outputs remain valid, the task can be marked `UP-TO-DATE`. When the build cache is enabled and the task is eligible, outputs can be loaded from cache instead of executing the action again.

`@CacheableTask` is a promise by the task author that identical declared inputs produce reusable outputs. Never add this annotation merely to make builds faster. First verify that:

- all factors affecting output are declared;
- the task does not rely on hidden machine state;
- outputs are written to a location owned by the task;
- processing order is deterministic;
- the task has no external side effects that must occur on every run;
- outputs contain no secrets or user-specific data that a cache could share inappropriately.

If a task does not satisfy these conditions, let it run appropriately without enabling caching. You can use `@DisableCachingByDefault` with a specific reason on task types that should not be cached by default.

### 8.5. Common Declaration Mistakes in Gradle

| Mistake | Potential consequence | How to fix |
|---|---|---|
| Reading a file without declaring an input | Task may be marked `UP-TO-DATE` even when the file changed | Declare the file or directory using the appropriate annotation |
| Using `@Internal` on a value affecting output | Changing the value does not alter the fingerprint | Use `@Input`, `@InputFile`, or the appropriate type |
| Writing files outside the output directory | Gradle cannot manage those files as task outputs | Move files into declared outputs |
| Two tasks writing the same file | Race condition or order-dependent output | Assign a single task to own the file; other tasks read via provider |
| Enabling cache on a task reading current time | Cache may return stale results for a different time | Remove time dependency or declare and redesign behavior |
| Using unnecessary absolute paths | Cache cannot be shared across checkouts | Use `PathSensitivity.RELATIVE` when appropriate |
| Failing to handle deleted source files | Output directory retains stale files | Manage the entire output directory and prune stale contents within scope |

## 9. Maven: Describing Contracts Through Plugin Goals

Maven organizes work via lifecycle phases and plugin goals. A custom step is usually packaged as a Maven plugin goal. Goals accept configuration parameters, know the project layout, and can write outputs into the build directory.

Unlike Gradle tasks, Maven plugins do not share a universal input/output annotation system that automatically fingerprints every file. Plugin authors must design parameters, output rules, and incremental behavior themselves. Binding a goal to a phase determines when it runs in the lifecycle; by itself, it does not declare every file the goal reads or writes.

### 9.1. Declaring Mojo Parameters

A custom goal is implemented as a Mojo class. The condensed example below shows key parameters for the index-generation step. The snippet assumes the plugin is built with the Maven Plugin API and targets Java 11 or later.

```java
@Mojo(name = "generate-catalog", defaultPhase = LifecyclePhase.GENERATE_RESOURCES)
public class GenerateCatalogMojo extends AbstractMojo {

    @Parameter(
        defaultValue = "${project.basedir}/src/catalog",
        required = true
    )
    private File sourceDirectory;

    @Parameter(
        defaultValue = "${project.build.directory}/generated/catalog/catalog.md",
        required = true
    )
    private File outputFile;

    @Parameter(defaultValue = "${project.name}", readonly = true)
    private String title;

    @Override
    public void execute() throws MojoExecutionException {
        if (!sourceDirectory.isDirectory()) {
            throw new MojoExecutionException(
                "Catalog source directory does not exist: " + sourceDirectory
            );
        }

        try {
            Path root = sourceDirectory.toPath();
            List<Path> files;
            try (Stream<Path> paths = Files.walk(root)) {
                files = paths
                    .filter(Files::isRegularFile)
                    .filter(path -> path.getFileName().toString().endsWith(".md"))
                    .sorted(Comparator.comparing(
                        path -> root.relativize(path).toString()
                    ))
                    .collect(Collectors.toList());
            }

            StringBuilder content = new StringBuilder(title).append('\n');
            for (Path file : files) {
                String relative = root.relativize(file).toString()
                    .replace(File.separatorChar, '/');
                content.append("\n## ").append(relative).append('\n');
                content.append(Files.readString(file, StandardCharsets.UTF_8))
                    .append('\n');
            }

            Path output = outputFile.toPath();
            Files.createDirectories(output.getParent());
            Files.writeString(output, content.toString(), StandardCharsets.UTF_8);
        } catch (IOException ex) {
            throw new MojoExecutionException("Could not generate catalog", ex);
        }
    }
}
```

In this example:

- `sourceDirectory` and `title` are inputs;
- `outputFile` is the output;
- `defaultPhase` specifies the default phase when the goal is bound to a lifecycle;
- the source directory is validated before processing;
- files are sorted by relative path;
- I/O errors are wrapped in `MojoExecutionException` so Maven fails the build.

This illustrates parameter and output structure. A production plugin should also add thorough input validation, handle empty directories, write outputs safely, and control all other parameters affecting the result.

### 9.2. Binding a Goal to the Lifecycle

In the POM of a project using the plugin, configure:

```xml
<plugin>
    <groupId>com.example.build</groupId>
    <artifactId>catalog-maven-plugin</artifactId>
    <version>1.0.0</version>
    <executions>
        <execution>
            <id>generate-catalog</id>
            <phase>generate-resources</phase>
            <goals>
                <goal>generate-catalog</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <sourceDirectory>${project.basedir}/src/catalog</sourceDirectory>
        <outputFile>${project.build.directory}/generated/catalog/catalog.md</outputFile>
        <title>${project.name}</title>
    </configuration>
</plugin>
```

When Maven reaches the `generate-resources` phase, the bound goal executes. If the output is a resource meant to be packaged into the artifact, the plugin must also register the generated resource directory with the project or use Maven's appropriate mechanism so subsequent phases know how to include it. Simply writing a file under `target/` does not automatically make it a packaged resource.

### 9.3. Distinguishing Phases from Inputs/Outputs

`generate-resources` answers "at which stage of the lifecycle does the goal run?" `sourceDirectory`, `title`, and `outputFile` describe part of the data contract. The two complement each other.

Maven lifecycles standardize task ordering such as `validate`, `compile`, `test`, `package`, and `verify`. Plugin goals can be bound to appropriate phases. However, Maven does not automatically infer all file-level dependencies from phase names alone. Plugins must ensure outputs are produced on time and exposed to downstream steps.

### 9.4. Incremental Behavior in Maven Plugins

A Maven plugin can check timestamps or input fingerprints to skip work when outputs are up-to-date. However, this must be designed carefully:

- check all input files, including newly added or deleted files;
- account for all configuration parameters affecting output;
- account for generator or formatter versions;
- verify that the output exists and remains valid;
- do not rely solely on timestamps if systems preserve timestamps that do not reflect content changes.

A simpler approach is to regenerate outputs whenever the goal runs. That may take more time, yet is straightforward and carries less risk of reusing stale results. Only optimize by skipping work once the full contract is modeled.

## 10. Ant: Targets Orchestrate Tasks, Contracts Are Author-Managed

Apache Ant organizes builds around targets and tasks. A target groups named units of work and can declare dependencies on other targets. A task is a concrete action such as creating directories, copying files, compiling, zipping, or invoking external tools.

Ant has no explicit task input/output declaration model or automatic fingerprinting like Gradle. Build file authors must manually specify input files, outputs, ordering, and how to check whether outputs are stale.

### 10.1. Example Target Generating an Index

```xml
<project name="catalog-build" default="build">
    <property name="catalog.source" location="src/catalog" />
    <property name="catalog.output.dir" location="build/generated/catalog" />
    <property name="catalog.output" location="${catalog.output.dir}/catalog.md" />
    <property name="catalog.title" value="Catalog" />

    <target name="generate-catalog">
        <mkdir dir="${catalog.output.dir}" />
        <concat destfile="${catalog.output}" encoding="UTF-8">
            <header>${catalog.title}</header>
            <fileset dir="${catalog.source}" includes="**/*.md" />
        </concat>
    </target>

    <target name="package-docs" depends="generate-catalog">
        <mkdir dir="build/distributions" />
        <zip destfile="build/distributions/catalog.zip">
            <fileset dir="${catalog.output.dir}" />
        </zip>
    </target>

    <target name="build" depends="package-docs" />
</project>
```

This example shows:

- `catalog.source` is the source directory;
- `catalog.title` is a configuration value;
- `catalog.output` is the generated file;
- `package-docs` depends on `generate-catalog` because it needs the index file before packaging.

If output order must be completely deterministic across operating systems, use a custom task or normalization step that explicitly sorts files by relative path. When using a plain `fileset`, do not assume iteration order always matches project requirements.

### 10.2. Ant Does Not Infer Inputs/Outputs from Targets

The `depends` attribute expresses target ordering, not a Gradle-style list of input or output files. To avoid re-running when outputs are still current, you can use tasks like `uptodate`, `available`, or custom logic. Example:

```xml
<target name="check-catalog">
    <uptodate property="catalog.output.current"
              targetfile="${catalog.output}">
        <srcfiles dir="${catalog.source}" includes="**/*.md" />
    </uptodate>
</target>

<target name="generate-catalog"
        depends="check-catalog"
        unless="catalog.output.current">
    <mkdir dir="${catalog.output.dir}" />
    <concat destfile="${catalog.output}" encoding="UTF-8">
        <header>${catalog.title}</header>
        <fileset dir="${catalog.source}" includes="**/*.md" />
    </concat>
</target>
```

This is only a basic timestamp check. It does not account for changes to `catalog.title`, tool versions, or other configuration. If those factors alter outputs, add corresponding check logic or always re-run the task. This example demonstrates that incremental behavior in Ant is typically the build file author's responsibility.

## 11. Comparing How the Three Tools Express Contracts

| Aspect | Gradle | Maven | Ant |
|---|---|---|---|
| Unit of work | Task | Plugin goal bound to lifecycle phase or invoked directly | Task inside a target |
| Inputs | Task properties with annotations such as `@Input`, `@InputFiles`, `@Classpath` | Mojo parameters and injected Maven objects | Properties, filesets, paths, and task attributes |
| Outputs | Properties such as `@OutputFile`, `@OutputDirectory` | Files/directories created by plugins; plugins must manage and expose outputs | Files/directories created by tasks; managed by build file or task |
| Dependencies | Task dependencies and output-to-input provider wiring | Lifecycle phases, execution order, and plugin/project mechanisms | Target `depends` and task order |
| Incremental | Built-in input/output tracking model for tasks | Plugins typically implement checks themselves when needed | Build file or task author implements checks |
| Build cache | Supported for eligible tasks with accurate declarations and safe caching | No general task cache model equivalent to Gradle in Maven core | No built-in general task cache equivalent to Gradle |
| Author responsibility | Declare properties accurately and ensure implementation complies | Declare parameters, outputs, lifecycle binding, and incremental logic | Explicitly describe files, properties, ordering, and up-to-date logic |

Do not conclude from this table alone that one tool is always faster than another. Performance depends on workload type, plugins, declarations, and project structure. What matters is recognizing that each tool places a different level of responsibility on the build step author.

## 12. Common Contract Design Mistakes

### 12.1. Reading Undeclared Files

A task reads an extra configuration file in the home directory while declaring only the source directory. When the configuration file changes, the build tool does not detect it, and stale outputs may be reused.

**How to fix:** add the configuration file as an input or turn the settings into explicitly declared parameters. If it is machine-specific data, consider redesigning the build to eliminate that dependency.

### 12.2. Declaring Overly Broad Inputs

A task only needs files under `src/catalog`, yet declares the entire repository as its input. Every unrelated change triggers a task re-run.

**How to fix:** narrow inputs to the exact files, directories, classpaths, or parameters the task actually uses.

### 12.3. Undeclared Outputs or Outputs Outside Managed Directories

A task writes files into a temporary directory or source directory without the build tool knowing they are outputs. Clean builds may fail to remove them; downstream tasks may accidentally read stale files.

**How to fix:** place outputs inside dedicated build directories and declare those exact files or directories.

### 12.4. Two Tasks Sharing Ownership of One Output

Task A and task B both write `build/generated/config.json`. Under parallel execution, whichever task finishes last can overwrite the other's result.

**How to fix:** separate outputs per task or designate a single task to own the file. If two steps must transform sequentially, give each step its own intermediate output.

### 12.5. Retaining Stale Outputs When Source Files Are Deleted

A task generates output by writing into an old directory without removing files dropped from the source set. The build succeeds, yet the artifact contains obsolete data.

**How to fix:** make the task own the entire output directory, cleaning or regenerating its contents strictly from the current input set.

### 12.6. Using Current Time Without Declaring It

A task injects a timestamp into a report. Two runs with identical source files produce different outputs, while the build cache considers the inputs identical.

**How to fix:** omit the timestamp if unneeded. If time is a business requirement, pass the timestamp explicitly as an input and evaluate whether the task should be cacheable.

### 12.7. Network Dependencies in Cacheable Tasks

A task calls an API to fetch the latest list while declaring only the URL. API contents change while the URL stays constant, so the fingerprint misses new data.

**How to fix:** download data into a managed input artifact with a version or checksum, then run the transformation step on that artifact. If direct network access is unavoidable, redesign caching and reproducibility policies.

### 12.8. Failing to Handle Write Errors

A task opens the output file and then fails while reading the third source file. The old output is partially overwritten as the build aborts midway. Next time, another step may read the incomplete file.

**How to fix:** assemble contents in a temporary file, validate completion, and then replace the final output. Report errors with enough detail to identify the failing file or operation.

## 13. Process for Building a Custom Build Step

Follow this sequence when adding new build work to a project:

1. **Define the purpose:** write one sentence describing what value the task produces for the build.
2. **List all inputs:** record every file, directory, parameter, dependency, and environmental factor affecting the outcome.
3. **List all outputs:** specify the files or directories owned by the task, their locations, and formats.
4. **Define error conditions:** which inputs are required, which empty cases are valid, and which errors must halt the build.
5. **Wire dependencies:** determine which tasks produce the inputs and which tasks consume the outputs.
6. **Write the implementation:** read inputs, process deterministically, and write outputs safely.
7. **Decide incremental/cache behavior:** enable only when the contract is complete and outputs are safe to reuse.
8. **Define cleanup:** ensure outputs can be deleted and regenerated without affecting sources or other tasks' outputs.
9. **Test in a clean build:** confirm the task does not rely on leftover generated files from prior runs.
10. **Re-run after changing each input:** verify that relevant changes re-trigger the task while unrelated changes do not cause unnecessary execution when tracked by the tool.

This sequence prevents writing a task first only to discover later that output ownership is unclear, influential inputs were missed, or downstream tasks do not know what to wait on.

## 14. Example Analysis of a Real Build Step

Suppose a project has a step generating Java classes from YAML schema files. Those classes are used during main compilation.

**Contract to define:**

| Item | Design |
|---|---|
| Input files | `src/main/schema/**/*.yaml` |
| Other input files | Templates in `src/main/templates` |
| Scalar inputs | Target package, nullable mode, generator version |
| Tool inputs | Generator version and JDK needed to run the generator if they affect output |
| Output | `build/generated/sources/schema/main` |
| Consumer | Java compile task |
| Ordering | Generator runs before compilation |
| Clean | Delete the output directory owned by the generator |
| Incremental | Re-run when schemas, templates, or generator configuration change |

In Gradle, the generator task declares `@InputFiles` for schemas/templates, `@Input` for package and version, and `@OutputDirectory` for the generated code directory. The Java source set must include this output directory, and the compile task must depend on the generator's output provider.

In Maven, the plugin goal binds to an appropriate phase before `compile`, writes sources to `target/generated-sources/...`, and registers the compile source root with the Maven project so the compiler plugin sees that directory. Writing files to `target/` alone without registering the source root means generated code may not be compiled.

In Ant, the code-generation target must run before the compile target. The compile target must include the generated source directory in `srcdir` or the corresponding path. The build file author must maintain the source directory list properly and clean stale outputs when schemas are deleted.

This example illustrates that outputs have value only when connected to their consumer. Generating a file successfully is not enough; the build graph must know how to use it.

## 15. Ensuring Outputs Are Consumed Properly

A task's output typically plays one of three roles:

- **Final artifact:** archived, published, or deployed.
- **Intermediate output:** read by another task for further transformation.
- **Generated source/resource:** consumed by the compiler, test runtime, or packaging as new inputs.

For intermediate outputs, wire providers or dependencies explicitly. For generated sources/resources, register the directory into the corresponding source set, compile source root, or resource root. For final artifacts, verify that packaging or publishing picks up the exact generated file.

Never rely on output files lingering from a previous build. A clean build must be capable of regenerating the entire chain of required artifacts from managed sources and configuration.

## 16. Self-Check Questions

1. Which components should the input/output contract of a build step describe?
2. Why can a parameter such as generator version also be an input?
3. How does declaring an output differ from declaring a task dependency?
4. Why should two tasks never write to the same output file?
5. What can happen if a task quietly reads a file outside its declared input list?
6. Why is it necessary to sort files and specify an encoding when reproducible outputs are desired?
7. When a source file is deleted, how should a task producing an output directory handle it?
8. Which Gradle annotations are used for scalar inputs, input files, and output directories?
9. Why is `@CacheableTask` a commitment regarding a task's correctness?
10. Does binding a Maven plugin goal to a lifecycle phase automatically declare all file-level inputs and outputs?
11. What does Ant target `depends` describe, and what does it not automatically describe?
12. If a task generates Java sources, what must be done so the compile task uses the generated code?

Once you can answer these questions, you have the foundation to design custom build steps that run reliably on developer machines and CI, produce clear outputs, clean cleanly, are easy to diagnose, and can safely leverage incremental builds and caching where appropriate.
