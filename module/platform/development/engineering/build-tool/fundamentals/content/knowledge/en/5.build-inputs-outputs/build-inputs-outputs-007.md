# Output Ownership: Avoiding Multiple Tasks Writing the Same File

In a build, several tasks may collaborate to produce a product: one task generates configuration, another generates source code, another copies resources, and another packages the archive. Breaking work into multiple tasks keeps builds organized and enables parallel execution. However, every task needs clear output boundaries.

A critical rule is that **each output file must be managed by a single writing task**. If two independent tasks write to the same path, the outcome depends on execution order and write timing. Under parallel execution, one task can overwrite the other's work, two writes can interleave, or a reading task can observe a partially written file. These bugs are notoriously hard to reproduce because one build may succeed while the next fails.

Output ownership helps the build tool understand which task creates data, which task consumes it, when re-execution is needed, and what can be cached. It is the foundation of predictable builds, safe parallelism, and reliable result reuse.

## 1. What Is a Task's Output?

A build task receives inputs, performs work, and may produce outputs.

```text
Inputs
  |
  v
Build task
  |
  v
Outputs
```

Examples:

| Task | Inputs | Outputs |
|---|---|---|
| Java compilation | `.java` files, classpath, compiler options | `.class` files |
| Resource processing | `src/main/resources`, filters, configuration | Processed resources |
| Code generation | Schemas, templates, generator config | Generated `.java` files |
| Config generation | Environment parameters, templates | `.properties` or `.yml` files |
| JAR packaging | Compiled classes and resources | `.jar` file |
| Report generation | Test results or analysis data | HTML, XML, or JSON reports |

An output can be a single file, a group of files, or an entire directory. For instance, Java compilation produces multiple `.class` files organized by package hierarchy; packaging typically produces a single JAR file.

In Gradle, a task can declare outputs via `outputs.file(...)` or `outputs.dir(...)`. In typed custom tasks, annotations such as `@OutputFile` and `@OutputDirectory` express the same contract at the property level. These declarations tell Gradle which locations the task is responsible for creating or updating.

## 2. What Does Output Ownership Mean?

**Output ownership** is the clear assignment of which task is responsible for writing and maintaining a specific output. The owning task is responsible for:

- Creating the output when the task needs to run.
- Updating the output when relevant inputs or configuration change.
- Accurately declaring the output path to the build tool.
- Handling stale outputs that are no longer valid under the task's contract.
- Producing deterministic results from its declared inputs.

Other tasks may read, copy, or consume that output. They should never arbitrarily overwrite the same file. If the content needs modification, either move that responsibility into the owning task or introduce a new downstream task that owns the final output.

Example of a clean pipeline:

```text
schema.json
    |
    v
generateModel
    |
    +----> build/generated/model/Product.java
    |
    v
compileJava
    |
    v
build/classes/java/main/...
    |
    v
jar
    |
    v
build/libs/application.jar
```

In this diagram, `generateModel` owns the generated Java file. `compileJava` reads that file and owns the compiled classes. `jar` reads compiled classes and resources to build the JAR. Because each step has its own output area, you can immediately identify which task is responsible if an artifact is wrong.

## 3. What Happens When Multiple Tasks Write to the Same File?

Suppose two tasks both write to `build/generated/config/app.properties`:

```text
generateForDev  ----+
                   +----> app.properties
generateForProd ----+
```

The first task wants to write:

```properties
environment=dev
endpoint=https://dev.example.test
```

The second task wants to write:

```properties
environment=prod
endpoint=https://prod.example.test
```

The two results have different meanings, yet they share a single path. The build has no way to deduce which content is right.

### Execution-Order Overwrites

If task A writes first and task B writes second, the final content comes from B. If the order reverses, the final content comes from A. Whenever execution order is not strictly determined, build results become unstable.

Even if the two tasks currently happen to run sequentially, relying on accidental order is a design flaw. Later adding a dependency, enabling parallel execution, or refactoring the task graph can change the outcome.

### Interleaved Writes or Reading Incomplete Data

One task may open the file and write contents while another task opens the same file. Depending on write behavior, the OS, and libraries used, the result can be partially overwritten, truncated, or contain a mixture belonging to no valid result.

A consuming task might also read the file just as the producing task is updating it. When that happens, the consumer may receive stale data, partial updates, or inconsistent state.

### Build Cache and Incremental Builds Lose Reliability

The build tool must know which outputs belong to which task in order to decide what can be skipped, re-run, or restored from cache. If another task quietly modifies the same path, recorded output state for each task can fall out of sync with what that task expects to produce.

Gradle checks both inputs and output state when evaluating whether a task is up-to-date. Consequently, when another task modifies a shared file, the first task may re-run because its output snapshot changed. The problem is that two tasks are still fighting for write control over a single product: the final content depends on whichever task wrote last, and re-running or restoring cache for one task can replace contents needed by the other. This is an unpredictable state that is difficult to keep correct across builds.

Overlapping outputs also degrade reasoning about caching and parallelism. Inaccurate output declarations or multiple tasks sharing ownership of a file region make it hard for the build to tell which task is responsible for current contents.

## 4. Example of a Flawed Design in Gradle

The build script below illustrates two tasks declaring and writing the exact same file:

```groovy
def sharedConfig = layout.buildDirectory.file('generated/config/app.properties')

tasks.register('generateDevConfig') {
    outputs.file(sharedConfig)

    doLast {
        def output = sharedConfig.get().asFile
        output.parentFile.mkdirs()
        output.setText('environment=dev\n', 'UTF-8')
    }
}

tasks.register('generateProdConfig') {
    outputs.file(sharedConfig)

    doLast {
        def output = sharedConfig.get().asFile
        output.parentFile.mkdirs()
        output.setText('environment=prod\n', 'UTF-8')
    }
}
```

`generateDevConfig` and `generateProdConfig` both claim write ownership of `app.properties`. Running either task alone appears to work. When both run in the same build, the outcome depends on execution order and timing.

Adding `dependsOn` or `mustRunAfter` between the two tasks only partially clarifies execution ordering; it does not resolve the content conflict. If two tasks are designed to produce two distinct configurations, they need two distinct output paths.

## 5. Approach 1: Each Task Owns a Separate Output

The most direct solution is to give each task its own file or directory.

```groovy
def devConfig = layout.buildDirectory.file('generated/config/dev.properties')
def prodConfig = layout.buildDirectory.file('generated/config/prod.properties')

tasks.register('generateDevConfig') {
    inputs.property('environment', 'dev')
    outputs.file(devConfig)

    doLast {
        def output = devConfig.get().asFile
        output.parentFile.mkdirs()
        output.setText('environment=dev\n', 'UTF-8')
    }
}

tasks.register('generateProdConfig') {
    inputs.property('environment', 'prod')
    outputs.file(prodConfig)

    doLast {
        def output = prodConfig.get().asFile
        output.parentFile.mkdirs()
        output.setText('environment=prod\n', 'UTF-8')
    }
}
```

Result:

```text
build/
└── generated/
    └── config/
        ├── dev.properties
        └── prod.properties
```

The two tasks no longer write to the same file. They can execute independently or in parallel if no other dependencies constrain them. Gradle can also track each task's output separately.

In this example, `inputs.property(...)` declares the environment value affecting the result. If that value changes, Gradle has the information needed to consider re-running the task. In a real task, declare all inputs affecting the content, such as templates, schemas, generator versions, or build options.

## 6. Approach 2: Use a Single Task to Create the Shared File

Sometimes multiple steps must contribute data into one final file. When the final product is a single file, centralize write ownership in an aggregating task.

```text
generateDevConfig  ---> dev.properties --+
                                         |
generateProdConfig ---> prod.properties -+---> collectConfigs
                                                   |
                                                   v
                                         distribution/config/...
```

The two tasks generate separate data. The `collectConfigs` task only reads those files and owns the aggregated output directory.

```groovy
def devConfig = layout.buildDirectory.file('generated/config/dev.properties')
def prodConfig = layout.buildDirectory.file('generated/config/prod.properties')

tasks.register('generateDevConfig') {
    outputs.file(devConfig)

    doLast {
        def output = devConfig.get().asFile
        output.parentFile.mkdirs()
        output.setText('environment=dev\n', 'UTF-8')
    }
}

tasks.register('generateProdConfig') {
    outputs.file(prodConfig)

    doLast {
        def output = prodConfig.get().asFile
        output.parentFile.mkdirs()
        output.setText('environment=prod\n', 'UTF-8')
    }
}

tasks.register('collectConfigs', Sync) {
    dependsOn 'generateDevConfig', 'generateProdConfig'
    from(devConfig, prodConfig)
    into(layout.buildDirectory.dir('distribution/config'))
}
```

`collectConfigs` is the only task writing to `build/distribution/config`. It does not modify the two source files created by the generator tasks. If you need to transform contents or merge them into one file, use a custom task instead of `Sync`; that custom task declares the two source files as inputs and the merged file as its output.

The key point is that write ownership is concentrated at the step that creates the final product. Component tasks produce separate outputs, while the aggregator task is responsible for combining them.

## 7. Approach 3: Partition Output Directories by Task

For tasks that generate many files, declaring a separate output directory per task is usually much easier to manage than dumping all files into one shared directory.

```text
build/generated/
├── openApiClient/
│   └── java/...
├── databaseModel/
│   └── java/...
└── messageTypes/
    └── java/...
```

Example:

```groovy
def openApiOutput = layout.buildDirectory.dir('generated/openApiClient')
def modelOutput = layout.buildDirectory.dir('generated/databaseModel')

tasks.register('generateOpenApiClient') {
    outputs.dir(openApiOutput)
    // Generator only writes files inside openApiOutput.
}

tasks.register('generateDatabaseModel') {
    outputs.dir(modelOutput)
    // Generator only writes files inside modelOutput.
}
```

Each task owns an isolated directory tree. This makes cleaning stale outputs, verifying results, caching, and registering source directories much clearer.

Do not declare the entire `build/generated` directory as the output directory for multiple tasks simply because they each write some nested files inside it. An output directory is an output region the task is responsible for managing. If two tasks declare the same parent directory or overlapping directory regions, ownership boundaries become blurred.

## 8. Generated Outputs and Consuming Tasks

A consuming task should receive outputs through data relationships declared in the build model. This allows the build tool to know which task must run before which.

For example, a Java code-generation task produces its own directory:

```groovy
def generatedJava = layout.buildDirectory.dir('generated/sources/model')

tasks.register('generateModel') {
    outputs.dir(generatedJava)

    doLast {
        def root = generatedJava.get().asFile
        def packageDir = new File(root, 'com/example/model')
        packageDir.mkdirs()
        new File(packageDir, 'Product.java').setText('''
package com.example.model;

public class Product {
    private String name;
}
'''.stripIndent(), 'UTF-8')
    }
}

sourceSets.main.java.srcDir(generatedJava)

tasks.named('compileJava') {
    dependsOn tasks.named('generateModel')
}
```

`generateModel` owns the `build/generated/sources/model` directory tree. `compileJava` uses that directory as a source directory and depends on the generator task. During compilation, Gradle knows it must run the generator first.

For more complex build logic, use `Provider`, `Property`, `DirectoryProperty`, `RegularFileProperty`, and `TaskProvider` to wire a producer's output to a consumer's input. Provider wiring preserves data provenance and avoids duplicating raw path strings across multiple places.

A consuming task typically only needs to declare or receive inputs from the producer's output. It should not directly modify files created by the producer. If a transformed variant is needed, write to a new output path owned by the transforming task.

## 9. Distinguishing `dependsOn` from Ordering Rules

In Gradle, understand the task relationship options clearly:

### `dependsOn`

```groovy
tasks.register('packageApplication') {
    dependsOn tasks.named('compileJava')
}
```

`dependsOn` pulls the dependency into the task graph. When `packageApplication` is requested, Gradle also executes `compileJava` if it does not yet have valid results.

This is the right relationship when task B needs output produced by task A. However, if two tasks A and B write to the same file, merely adding a dependency between them does not make the design right. It only specifies ordering; the task running second can still overwrite the first task's output.

### `mustRunAfter`

```groovy
tasks.named('taskB') {
    mustRunAfter tasks.named('taskA')
}
```

`mustRunAfter` enforces ordering only if both tasks are already in the task graph. It does not pull `taskA` into the graph when only `taskB` is requested.

Ordering rules can be useful when two independent pieces of work need to run sequentially for another reason, but they should never be used to paper over two tasks sharing ownership of one output. If an output should be generated once, design a single producer.

### `shouldRunAfter` and `finalizedBy`

`shouldRunAfter` is a soft ordering rule; Gradle may ignore it in certain situations to break cycles or optimize execution. `finalizedBy` specifies a finalizer task to run after the finalized task under appropriate conditions. Neither transfers output ownership from one task to another.

Choose relationships matching their actual meaning: dependencies express required data, ordering expresses sequence, and output declarations express responsibility for creating data.

## 10. Aggregation Tasks and Merging Data

It is not always avoidable for multiple sources to contribute to a single result. Examples:

- Multiple modules emit metadata to be combined into one catalog.
- Multiple schema files are compiled into a unified document.
- Multiple test reports are merged into a single report.
- Multiple component configuration files are combined into a release configuration.

The safe pattern is **multiple producers, separate outputs, one aggregator owning the merged result**.

```text
producer A ---> output/A.json --+
                               |
producer B ---> output/B.json --+---> aggregateCatalog ---> catalog.json
                               |
producer C ---> output/C.json --+
```

The aggregator must declare all component outputs as inputs and declare the final merged file as its output. Merge rules must be deterministic:

1. Read order across sources.
2. How duplicate keys are handled.
3. How missing or invalid data is handled.
4. Output encoding and formatting.
5. Guaranteeing identical outputs for identical inputs.

Without specifying these rules, an aggregator can produce different outputs depending on filesystem traversal order or the completion order of producers.

For example, if three JSON files describe modules, the aggregator should sort modules by a stable key before serializing. If two sources define the same module ID, define an explicit rule: fail the build, pick a configured priority source, or merge according to a schema. Never let whichever record happens to be read last win arbitrarily.

## 11. Output Declarations Must Match Actual Write Behavior

An output declaration is not just metadata for Gradle to display. It is a contract between the task and the build tool.

If a task writes `build/generated/config/app.properties` yet declares its output as `build/generated/config/other.properties`, Gradle tracks the wrong file. When the real output changes, up-to-date or cache status will not reflect reality.

If a task declares a broad directory yet actually manages only one small file inside it, the task may inadvertently claim ownership over a region holding other tasks' outputs. Conversely, if a task writes multiple files yet declares only one, the extra files are left untracked.

When designing a task, determine clearly:

- Is the output a file or a directory?
- Are the paths stable across runs?
- Does the task write extra auxiliary files, markers, logs, or metadata?
- Which files are real outputs, and which are merely temporary files?
- Is any other task declaring the same file or directory?

In Gradle custom tasks, `@OutputFile`, `@OutputDirectory`, and corresponding input properties make the contract explicit in the task class. Declare only outputs that the task truly owns and manages.

## 12. Do Not Write Build Outputs into Source Directories

Another source of conflict is letting a task write directly into `src/main/java`, `src/main/resources`, or directories holding human-maintained content.

Example of what not to do:

```groovy
tasks.register('generateVersionInfo') {
    doLast {
        file('src/main/resources/version.properties').text = 'version=1.0'
    }
}
```

This task modifies a file inside the source tree. Consequences can include:

- The build dirties the working tree even when the user only wants to compile.
- Generated files overwrite developer edits.
- Two builds or environment configurations mutate the same source file.
- Results depend on previous builds and are hard to reproduce from a clean repository.

Place generated files in `build/`:

```groovy
def versionFile = layout.buildDirectory.file('generated/resources/version.properties')

tasks.register('generateVersionInfo') {
    inputs.property('version', project.version.toString())
    outputs.file(versionFile)

    doLast {
        def output = versionFile.get().asFile
        output.parentFile.mkdirs()
        output.setText("version=${project.version}\n", 'UTF-8')
    }
}
```

Then register the generated directory or file as a resource input on the source set, while wiring task dependencies so resource processing runs after the generator completes. The `src/` tree remains dedicated to managed source content; the `build/` tree holds outputs created during the build.

## 13. Cleaning Stale Outputs and Avoiding Orphaned Data

A task may generate multiple files based on input data. On a later run, the number of files may shrink. If the task only writes new files without cleaning up obsolete ones, the output directory will accumulate orphaned files.

For example, on the first run a generator produces:

```text
generated/
├── A.java
├── B.java
└── C.java
```

After a schema change, only A and B remain. If the task does not remove C, the compiler still sees C and compiles a class that is no longer valid.

A task owning an output directory needs a policy for managing its contents. Common approaches:

- Give the task an exclusive output directory and delete/recreate it before generating content, provided the entire directory belongs to that task.
- Use copy/sync APIs with explicit synchronization rules to prune target files no longer present in the source.
- Write outputs into a directory versioned by input fingerprint, then update a step selecting the active version.

Never delete a shared directory if it contains outputs owned by other tasks. Cleaning outputs is safe only when ownership boundaries are properly defined.

## 14. Safe File Writes: Atomic Writes Do Not Replace Ownership

For configuration or metadata files read by other processes, you may want to prevent readers from observing half-written content. One technique is to write to a temporary file alongside the target file, then rename or move the temporary file onto the target once writing finishes.

```text
app.properties.tmp  -- write completes -->  app.properties
```

If the filesystem supports atomic rename/replace within the same filesystem, readers normally observe either the old complete version or the new complete version rather than partial writes. Implementations must handle leftover temp files, write failures, permissions, and filesystem atomic-move support.

However, atomic writes only reduce the risk of reading incomplete files. They **do not resolve conflicts between two writers**. If A and B each create temporary files and sequentially replace `app.properties`, the final content still depends on whichever writer replaces last. Single-writer ownership must still be enforced.

Do not reach for locking as a default solution for internal tasks when separate outputs can be designed instead. Locks add complexity, can cause contention or deadlocks, and still require rules determining which content wins. Consider locking only when independent processes genuinely must update a shared resource whose ownership cannot be split.

## 15. Multiple Builds Running Concurrently on One Workspace

The task graph of a single Gradle invocation coordinates only tasks within that build. Two independent build processes running concurrently on the same workspace do not share a task graph. If both write to `build/generated/shared.json`, they can still collide even though each build individually assigns a single writer for that file.

Common mitigations:

- Give each build or CI job its own isolated workspace.
- Never place temporary build outputs into a directory shared across checkouts.
- When sharing artifacts, publish the artifact after the build completes and have other builds consume an immutable version.
- For genuinely shared external resources, define clear synchronization protocols, update permissions, and error handling policies.

In Gradle, parallel project execution often exposes pre-existing conflicts, especially when tasks across different projects write into a shared directory. Two independent build processes can also contend over the same workspace. Never disable parallelism as a long-term fix for two tasks writing the same file. Fix ownership and dependencies first; then the build can safely exploit parallelism across independent branches.

## 16. Applying Ownership Principles in Maven

Maven organizes builds via lifecycles and plugin goals. Each plugin goal can read inputs and write to a directory or file. The same principle applies: each output path should have one goal responsible for creating and updating it.

For instance, two generator executions for two environments should not both write to:

```text
target/generated-config/application.properties
```

Configure separate output directories or filenames:

```text
target/generated-config/dev/application.properties
target/generated-config/prod/application.properties
```

If a unified release file is needed, use a dedicated goal or plugin execution as an aggregation step writing to the final path. Earlier goals produce separate outputs and are ordered in the lifecycle or configuration so the aggregation step runs after them.

Ordering plugin executions in the lifecycle helps establish execution phases, but it does not replace designing non-overlapping outputs. Two goals writing the same file still introduce order and state dependencies.

## 17. Common Design Mistakes

| Design mistake | Risk | Better organization |
|---|---|---|
| Two tasks write the same config file | Overwrites or non-deterministic results | Each task writes its own file; one aggregator writes the final file |
| Multiple generators write to the same output directory | Accidental deletion or overwriting each other's files | Separate output directories per generator |
| Task reads another task's file without declaring a dependency | May read before producer runs or read stale data | Wire output providers and explicit dependencies |
| Task writes into `src/` | Pollutes source tree and may overwrite user content | Write to `build/` and register as an input |
| Using `mustRunAfter` to manage two writers | Enforces order only; does not resolve ownership | Switch to a single writer or separate outputs |
| Output declaration does not match actual written path | Up-to-date/cache fails to reflect real data | Declare all actual outputs and only outputs managed by the task |
| Deleting a shared output directory | Wipes out data produced by other tasks | Ensure each task owns an isolated area before cleaning |
| Appending to the same file on every build | Duplicate entries, depends on prior runs | Generate deterministic content from inputs and overwrite |
| Relying on atomic rename to allow multiple writers | Last writer still wins arbitrarily | Single writer; atomic writes are only extra protection |

## 18. Designing a Task with Clear Output Ownership

When creating a custom task, define the contract before writing implementation code:

1. **Inputs:** which files, properties, and options affect the output?
2. **Outputs:** which exact files or directories does the task create?
3. **Owner:** does any other task or process write to the same output region?
4. **Dependencies:** which tasks must run first to provide inputs?
5. **Determinism:** do identical inputs produce identical contents?
6. **Stale data cleanup:** when inputs shrink or change, how are obsolete files handled?
7. **Mid-run failure:** can a failed run leave behind partial files or state that misleads the next run?

In Gradle, a custom task can express this contract via input/output annotated properties. Skeleton example:

```groovy
abstract class GenerateNotice extends DefaultTask {
    @Input
    abstract Property<String> getMessage()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        File output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.setText(message.get() + '\n', 'UTF-8')
    }
}

tasks.register('generateNotice', GenerateNotice) {
    message = 'Build completed'
    outputFile = layout.buildDirectory.file('generated/notice.txt')
}
```

The `generateNotice` task declares one input property and one output file. The output path is configured under the build directory. The task writes solely to `notice.txt`, which it owns.

In large projects, place task classes inside shared build logic or convention plugins instead of cluttering per-module build files with complex class definitions. Regardless of code organization, the input/output contract and single-writer rule remain the same.

## 19. Example: Tracing an Overwritten Output Bug

Suppose a build sometimes packages the `dev` configuration and sometimes packages the `prod` configuration, even though the build command never changes.

A sound investigation workflow:

**Step 1: Locate the final file path.** Identify exactly which file the JAR contains and which intermediate directory it came from.

**Step 2: Find every writer.** Locate all tasks, plugin executions, or scripts that write to that path, including tasks writing to parent directories containing that file.

**Step 3: Cross-check output declarations.** Check which tasks declare `outputs.file`, `outputs.dir`, `@OutputFile`, or `@OutputDirectory` pointing to the same region.

**Step 4: Inspect the task graph.** Identify which writers can run in the same build, along with existing `dependsOn` and ordering rules. If two tasks have no dependency between them, they may be treated as independent.

**Step 5: Clarify data semantics.** If two tasks represent two environments, they need two distinct outputs. If both feed one final file, introduce an aggregator task with clear merge rules.

**Step 6: Fix ownership.** Move each producer to its own directory, declare outputs accurately, and let a single task build the final artifact.

**Step 7: Verify from clean and incremental states.** Run the build after cleaning outputs in the proper scope, then run again without changing inputs. Results should be consistent on both the initial run and subsequent runs.

Do not merely insert a sleep delay or order tasks in whatever sequence happens to produce the right result right now. That only makes the bug harder to reproduce without fixing the root cause: multiple writers owning one file.

## 20. Checklist for Reviewing or Designing a Task Graph

When reviewing a build with multiple output-producing tasks, ask these questions:

- Does every output file or output directory have a single clear owner?
- Do any two tasks declare the same file or overlapping directories?
- Do consuming tasks declare dependencies on producers?
- Are output providers wired directly between tasks rather than manually duplicating path strings?
- Is an aggregation task the sole writer of its final product?
- Do any tasks write into the source tree or shared directories outside their scope?
- Do output declarations match all files actually generated?
- Is stale data cleaned strictly within each task's ownership boundary?
- Can two independent builds write concurrently to the same workspace or shared directory?
- Are results deterministic and stable with parallel execution and incremental builds enabled?

A well-designed build can tell you which task produced any output, which tasks must run beforehand, and who is responsible for updating a file when inputs change. When every output has one clear owner, independent tasks can run in parallel without file contention, and aggregation steps can combine data according to a single reproducible rule.
