# Build Task Declaration

In a system that uses a Domain-Specific Language (DSL) to build and deploy software, a **build task** is a unit of work with clearly described inputs, outputs, execution conditions, and dependency relationships. For example, a project might need to parse a DSL, generate source code, compile, run tests, package, and generate documentation. Rather than running commands in a manual sequence, a build system manages this work as a task graph.

A build task declaration tells the system what a task does, what data it requires, what artifacts it produces, and which tasks it must run after. The build engine uses these declarations to plan, determine execution order, skip unnecessary work, run safely in parallel, cache results, and report errors at the right step.

A good declaration requires an explicit contract. If inputs or outputs are not completely declared, the build engine may run tasks in the wrong order, reuse stale results, miss a change, or overwrite another task's artifacts. A build and deployment DSL should help authors describe work in a way that can be analyzed, validated, and executed reproducibly.

## 1. What Is a Build Task?

A task is a unit of work with a well-defined identity and behavior in the build graph. Depending on the project, a task may:

- Parse DSL files and create an intermediate model.
- Generate Java source code or runtime configuration.
- Compile source code.
- Run unit tests or integration tests.
- Check formatting, schemas, or quality.
- Package a JAR, container image, or deployment bundle.
- Generate documentation and reports.
- Deploy an artifact to a target environment.
- Clean temporary outputs or collect metadata.

Hypothetical DSL example:

~~~text
task "generateSources" {
    input files("src/main/dsl/**/*.dsl")
    output directory("build/generated/sources")
    action {
        runDslGenerator()
    }
}

task "compile" {
    dependsOn "generateSources"
    input directory("src/main/java")
    input directory("build/generated/sources")
    output directory("build/classes")
    action {
        compileJava()
    }
}
~~~

In the example, `generateSources` and `compile` are two different tasks. The second task declares a dependency on the first task and consumes the output produced by the previous task. The build engine can infer that the generator must finish before compilation begins.

A task declaration does not necessarily execute work at the moment the parser reads the DSL. It typically creates a structured description for the build engine to plan and run later.

## 2. Task Declaration vs. Task Execution

Two phases should be distinguished:

- **Task declaration/configuration:** defining the task, properties, inputs, outputs, dependencies, and action.
- **Task execution:** performing the action when the build engine decides the task needs to run.

Example:

~~~text
task "package" {
    output file("build/app.jar")
    action {
        createPackage()
    }
}
~~~

When the build file is read, the engine registers the `package` task and records its output/action. Only when the user requests to build `package` does the engine plan and execute the task if needed.

This separation helps the build system know the entire graph before running, validate dependencies, detect cycles, and determine which tasks can run in parallel.

If a task declaration immediately executes all I/O actions at the same time, it becomes difficult for the engine to optimize, cache, and plan. The DSL should have clear semantics for when configuration is evaluated and when actions are executed.

## 3. Structure of a Task Declaration

A task declaration typically includes the following components:

| Component | Meaning |
|---|---|
| ID/name | Unique name within the build scope or namespace |
| Description | Purpose and help information |
| Type | Task type or specialized contract |
| Inputs | Files, directories, values, or artifacts read |
| Outputs | Files, directories, or artifacts produced |
| Dependencies | Tasks that must finish beforehand |
| Ordering constraints | Ordering relationships that do not necessarily transfer outputs |
| Options | Parameters and configuration |
| Action | Actual work performed |
| Conditions | Conditions under which it executes |
| Cache policy | Whether it is cacheable and cache conditions |
| Timeout/retry | Time limit and retry policy |
| Resource requirements | CPU, memory, workers, or locks required |

A more complete declaration:

~~~text
task "generateApi" {
    description "Generate API clients from service contracts"
    type "dsl.codegen"

    input files("contracts/**/*.api")
    input file("generator/config.yml")
    output directory("build/generated/api")

    dependsOn "validateContracts"

    option "language" = "java"
    option "packageName" = "com.example.api"

    cacheable true

    action {
        runGenerator(
            source = inputs.contracts,
            config = inputs.config,
            target = outputs.generatedApi
        )
    }
}
~~~

Specific property names and syntax depend on the DSL. What matters is that each component has stable semantics that can be verified by a type checker or build engine.

## 4. Task Identity and Namespace

Task names need to be stable so users can invoke them from the CLI, other tasks can reference them, and build reports can identify them.

Example:

~~~text
task "compile"
task "test"
task "package"
task "deploy"
~~~

In a multi-module build, qualified names can be used:

~~~text
task "api.generate"
task "api.compile"
task "web.bundle"
task "service.integrationTest"
~~~

Several principles:

- Do not use names that depend on declaration order.
- Do not reuse an ID for two tasks with different meanings in the same namespace.
- Use namespaces for modules, plugins, or conventions.
- Changing the description does not change the task identity.
- Establish clear case-sensitivity rules.
- Tasks provided by plugins need a namespace or collision-avoidance mechanism.

Display names can be user-friendly, while task IDs are used for dependencies and APIs. The two concepts should be separated if the system needs to support localization or renaming.

## 5. Task Action

An action describes the work a task performs when it runs. It can be a built-in function call, a plugin action, a script, or a sequence of steps defined in the DSL.

Example:

~~~text
task "validateDsl" {
    input files("src/main/dsl/**/*.dsl")
    action {
        for each source in inputs.sources {
            parse(source)
            validateTypes(source)
            validateDomainRules(source)
        }
    }
}
~~~

An action should have a clear contract:

- Which input data is read.
- Which outputs are created or updated.
- Whether there are any side effects outside the build workspace.
- Whether it can be re-run safely.
- Whether it can run in parallel with other tasks.
- Whether it can be cancelled mid-execution.
- How errors are represented.

Actions should receive inputs/outputs through the context provided by the build engine. Accessing an implicit path directly or reading arbitrary environment variables makes it hard for the engine to determine complete dependencies.

## 6. Input Declarations

Inputs are all data that can affect the result of a task. Common types include:

- Files or file collections.
- Directories.
- Configuration values.
- Tool versions.
- Dependency artifacts.
- Permitted environment values.
- Source sets or model snapshots.
- Content from upstream tasks.

Example:

~~~text
task "compile" {
    input files("src/main/java/**/*.java")
    input directory("build/generated/sources")
    input value("javaRelease", 21)
    input value("compilerOptions", ["-Xlint:all"])
}
~~~

Declaring inputs helps the engine know when a result may be out of date. If `compile` reads a config file that is not declared as an input, changing that config may fail to trigger the task to re-run.

### 6.1. Input Files and File Collections

A file input can be a single path. A file collection describes a set of files selected by pattern or from a source set.

It is necessary to specify:

- Whether patterns use glob or regex.
- Whether hidden files are included.
- Whether file ordering is deterministic.
- How symbolic links are handled.
- Whether a missing file is an error or yields an empty collection.
- Whether newly created files change the input set.

If file order affects the result, files must be sorted according to a deterministic rule rather than relying on filesystem traversal order.

### 6.2. Input Values

Non-file inputs also need to be declared. For example, compiler release, locale, feature flags, or target platform can affect outputs.

~~~text
input value("target", "linux-x64")
input value("optimization", "release")
input value("schemaVersion", 4)
~~~

Values should have explicit types. Avoid converting all options to strings if the build engine needs to distinguish booleans, numbers, paths, and enums.

### 6.3. Input Environment

Environment variables can affect builds but are often difficult to reproduce. If needed, declare the exact variable name and how missing values are handled:

~~~text
input environment("BUILD_REGION", required = true)
input environment("SOURCE_DATE_EPOCH", required = false)
~~~

Do not put secrets directly into cache keys or logs. If a secret only authenticates access without affecting output content, it must be separated from content inputs to prevent leaking sensitive data.

## 7. Output Declarations

Outputs are the artifacts a task is responsible for creating. Examples:

- Generated source files.
- Classes directories.
- Resource bundles.
- Test reports.
- Package archives.
- Metadata or manifests.
- Container image references.

Example:

~~~text
task "compile" {
    input files("src/main/java/**/*.java")
    output directory("build/classes")
    action {
        invokeCompiler()
    }
}
~~~

An output declaration tells the build engine which data area the task owns and where downstream tasks can consume the results.

Ensure that the action actually creates the declared outputs. If a task reports success but an output is missing or invalid, downstream tasks can fail in confusing ways.

### 7.1. Single vs. Multiple Outputs

A task can produce multiple outputs:

~~~text
task "generate" {
    output directory("build/generated/java")
    output directory("build/generated/resources")
    output file("build/metadata/generator-report.json")
    action {
        generateAll()
    }
}
~~~

Each output must be clearly managed. If an output is only produced under certain conditions, the build engine needs to know whether it is optional or required.

### 7.2. Output Ownership

An output path should have one clear task owner. Two tasks writing to the same directory can cause race conditions or accidentally delete each other's results.

If multiple tasks need to contribute to the same artifact, use an aggregator task, separate staging directories merged by a single task, or output partitioning by namespace.

### 7.3. Do Not Declare Uncreated Outputs

If a task declares an output directory but the action writes nothing, the engine may repeatedly treat the task as incomplete or downstream tasks may receive an empty directory. An output can be declared optional, or the task must create a valid empty manifest if semantics require it.

## 8. Inputs and Outputs as a Contract, Not Just Paths

Input/output declarations are part of the contract between a task and the build engine. They allow the engine to:

- Determine whether the task can be skipped or must run.
- Compute fingerprints.
- Generate cache keys.
- Determine which data downstream tasks depend on.
- Control parallel task execution.
- Verify output ownership.
- Plan cleanup and recovery.

A task could implicitly read additional data without declaring it. When that happens, the build engine cannot guarantee incremental correctness. For example, a task reads all files in a home directory while declaring only one config file in the project. The result may change without the engine knowing.

## 9. Dependency Relationships Between Tasks

Dependencies indicate which tasks must finish before another task runs. For example, `compile` depends on source generation, `test` depends on `compile`, and `package` depends on `test` or `compile`.

~~~text
task "generate" { ... }

task "compile" {
    dependsOn "generate"
    ...
}

task "test" {
    dependsOn "compile"
    ...
}

task "package" {
    dependsOn "test"
    ...
}
~~~

The build engine constructs a directed graph. An edge A -> B means B needs A to complete before running.

~~~mermaid
flowchart TD
    A[generate] --> B[compile]
    B --> C[test]
    C --> D[package]
    D --> E[deploy]
~~~

When the user requests `package`, the engine can traverse dependencies backward to determine which tasks need to run.

### 9.1. Transitive Dependencies

If `package` depends on `test`, `test` depends on `compile`, and `compile` depends on `generate`, then `package` transitively depends on `generate`. Engines typically compute transitive dependencies automatically.

There is no need to repeat all dependencies if the graph already accurately represents the relationships. However, a direct declaration may be necessary if a task actually consumes the output or contract of another task without going through an existing dependency path.

### 9.2. Output Dependencies

Dependencies should reflect data relationships. If task B reads the output of task A, B must depend on A. The best practice is to reference A's output provider rather than just writing a string path:

~~~text
task "compile" {
    input from task("generate").output("sources")
}
~~~

The provider mechanism helps the engine link producer and consumer tasks, know output paths only after configuration finishes, and avoid hardcoding.

## 10. Dependencies vs. Ordering Constraints

Not every ordering relationship is a data dependency.

- **dependsOn:** the task needs another task to complete first and typically consumes its results.
- **mustRunAfter:** if both tasks are selected, this task must run after the other; it does not necessarily pull the other task into the graph.
- **shouldRunAfter:** an ordering hint if possible, not a hard constraint.
- **finalizedBy/finalizer:** a cleanup or result-collection task executed after another task according to policy.

Example:

~~~text
task "integrationTest" {
    dependsOn "startTestEnvironment"
    finalizedBy "stopTestEnvironment"
}

task "report" {
    mustRunAfter "test"
}
~~~

`report` only needs to run after `test` if both are selected. `mustRunAfter` does not automatically mean `report` pulls `test` into the build.

Avoid using ordering constraints in place of data dependencies. If a task reads another task's output, specifying execution order alone is insufficient to describe the contract.

## 11. Detecting Dependency Cycles

A build graph normally needs to be a DAG (Directed Acyclic Graph). A cycle prevents the engine from finding a valid execution order.

Error example:

~~~text
task "compile" {
    dependsOn "generate"
}

task "generate" {
    dependsOn "compile"
}
~~~

Cycle:

~~~mermaid
flowchart LR
    A[compile] --> B[generate]
    B --> A
~~~

The engine should detect cycles before execution and report the path causing the cycle. A helpful message might be:

~~~text
Circular task dependency:
compile -> generate -> compile
~~~

Never let a build hang or wait indefinitely due to a dependency cycle. Some complex workflows may have domain-level loops, but those need separate modeling such as iterative tasks or bounded pipelines, rather than being represented by ordinary task dependency cycles.

## 12. Configuring Tasks with Parameters

A task can accept options to change its behavior without defining a new task for every case.

~~~text
task "compile" {
    option "release" type Integer default 21
    option "warningsAsErrors" type Boolean default false
    option "target" type TargetPlatform default "current"

    action {
        compile(
            release = options.release,
            warningsAsErrors = options.warningsAsErrors,
            target = options.target
        )
    }
}
~~~

A good option should:

- Have a data type.
- Have a clear default if permitted.
- Have validation.
- Be included in the fingerprint if it affects outputs.
- Have its value displayed in the task report.
- Not contain unnecessary secrets.

If an option affects outputs but is excluded from the cache key, the cache could return an artifact created with a different configuration.

## 13. Task Types and Conventions

A build DSL can support task types to reuse input/output structures and actions.

Example:

~~~text
taskType "JavaCompile" {
    input sourceFiles: FileCollection
    input classpath: FileCollection
    input release: Integer
    output classes: Directory

    action {
        invokeJavaCompiler(
            sourceFiles,
            classpath,
            release,
            classes
        )
    }
}

task "compileMain" of "JavaCompile" {
    sourceFiles = files("src/main/java/**/*.java")
    classpath = configurations.mainCompile
    release = 21
    classes = directory("build/classes/main")
}
~~~

Task types standardize declarations, reuse validation, integrate with plugins, expose consistent task metadata, and enable tool-specific optimizations.

Conventions are default values that can be overridden per project or per task. Precedence between global conventions, module conventions, task defaults, and command-line options must be defined.

## 14. Task Registration and Task Realization

In large builds, the number of tasks can be huge. Creating objects and configuring actions for every task immediately upon reading the build file can make configuration time very high.

A build DSL can distinguish:

- **Registration:** registering a task provider and basic metadata.
- **Realization:** creating/configuring the task object when actually needed.
- **Execution:** running the action.

Conceptual example:

~~~text
register task "compileTest" of "JavaCompile" {
    sourceFiles = files("src/test/java/**/*.java")
    classes = directory("build/classes/test")
}
~~~

Providers allow referencing a task's output or properties without instantiating the full task immediately. This enables lazy configuration and reduces overhead when the user only runs part of the build.

Avoid accessing properties that force premature realization if the task is not in the graph to be executed.

## 15. Configuration Phase and Execution Phase

Build systems typically have two main phases:

1. **Configuration phase:** reads the build model, constructs the task graph, resolves configuration, and validates relationships.
2. **Execution phase:** executes the selected tasks according to the graph.

Some systems also have an initialization phase to identify projects, modules, and settings.

~~~mermaid
flowchart TD
    A[Start build] --> B[Initialization]
    B --> C[Configuration]
    C --> D[Task graph ready]
    D --> E[Execution]
    E --> F[Build result]
~~~

Do not perform heavy I/O or run compilers during the configuration phase if that work belongs in a task action. Doing so forces every build command to pay that cost even when the task is not requested.

The configuration phase should focus on describing the graph and setting properties. The execution phase performs the work with side effects.

## 16. Execution Conditions and Task Selection

A task may only run in certain cases:

~~~text
task "publishDocs" {
    onlyIf {
        options.publishDocumentation == true
    }
    action {
        publishDocumentation()
    }
}
~~~

Mechanisms may include:

- Tasks selected directly from the CLI.
- Tasks pulled into the graph by dependencies.
- Runtime conditions.
- Platform or environment conditions.
- Tasks that only run when outputs do not exist or inputs change.
- Tasks that only run in a specific profile.

Distinguish tasks that were not selected from tasks that were selected but skipped due to a condition. The build report should show the skip reason.

Conditions must be deterministic and have explicit dependencies. If a condition reads a file or environment value, that data should be declared so the engine knows when to re-evaluate.

## 17. Task Up-to-Date Checking and Incremental Execution

A build engine can skip a task if inputs/outputs have not changed since the previous run. This is up-to-date checking.

A task can be considered up-to-date when:

- The input set matches the previous run.
- Input contents have not changed.
- Options and tool versions have not changed.
- Dependency outputs have not changed.
- Current outputs still exist and are valid.
- There is no reason to force a re-run.

Example:

~~~text
task "generateApi" {
    input files("contracts/**/*.api")
    input file("generator/config.yml")
    output directory("build/generated/api")
    cacheable true
    action {
        generateApiClients()
    }
}
~~~

If contracts or config change, the task must re-run. If nothing changed and outputs remain intact, the engine can report `UP-TO-DATE`.

Up-to-date checking is not the same as a build cache. Up-to-date means the outputs currently in the workspace are considered valid. A cache can restore outputs from another build if the fingerprint matches.

## 18. Build Cache and Cache Keys

A build cache stores task outputs for reuse. A cache key should depend on every factor affecting the result:

- Task implementation or action version.
- Input file contents.
- Input values/options.
- Generator/compiler version.
- Platform or target.
- Dependency artifacts.
- Declared environment values.
- Output-affecting configuration.

It can be expressed as:

~~~text
cacheKey = hash(
    taskImplementation
    + inputFingerprints
    + declaredOptions
    + toolchainVersion
    + dependencyFingerprints
)
~~~

If a cache key omits an input, the engine may return incorrect outputs. If a cache key includes unstable data such as absolute paths or unnecessary timestamps, the cache hit rate may drop.

A cacheable task must be deterministic: the same inputs and configuration must produce the same outputs per the contract. If an action reads the current time or a random seed, inject that value as an input or do not cache the task.

## 19. Deterministic and Reproducible Tasks

A reproducible build means the same source, toolchain, and configuration produce repeatable outputs. A task can be non-reproducible if it depends on:

- Current timestamps.
- Unstable filesystem ordering.
- Machine locale or timezone.
- Workspace absolute paths.
- Undeclared environment variables.
- Random values.
- Mutable network resources.
- Unpinned dependency versions.
- Unfixed compiler/tool versions.

Countermeasures:

- Normalize input ordering.
- Pin dependencies and toolchains.
- Use fixed encoding/newlines.
- Inject a fixed clock or epoch if needed.
- Avoid absolute paths in output metadata.
- Declare environment inputs.
- Record checksums and provenance.
- Do not dynamically fetch dependencies without version constraints.

A task should only be cacheable when the build engine can fully determine all conditions affecting outputs.

## 20. Parallel Execution and Resource Constraints

If two tasks do not depend on each other and do not contend for resources or outputs, the engine can run them in parallel.

Example:

~~~mermaid
flowchart TD
    A[generateSources] --> C[compile]
    B[generateDocs] --> D[packageDocs]
    C --> E[package]
    D --> E
~~~

`generateSources` and `generateDocs` can run concurrently. `compile` waits for source generation; `packageDocs` waits for docs generation; the final `package` task waits for both branches.

Tasks must declare or respect resource constraints:

- CPU workers.
- Memory.
- Exclusive file locks.
- Ports or server instances.
- GPUs or special devices.
- External service rate limits.
- Shared output directories.

If two tasks write to the same output, parallel execution can cause races. Output ownership and the dependency graph must represent conflicts.

### 20.1. Worker Limits

The build engine can limit the number of concurrent workers. Memory-heavy tasks may request resource reservations or run in isolated workers.

### 20.2. Exclusive Resources

A task running database migrations may need a lock so two processes do not update the schema simultaneously. The DSL can provide a resource declaration:

~~~text
task "migrateDatabase" {
    uses exclusive("database-schema")
    action {
        runMigrations()
    }
}
~~~

Resource locks help the engine coordinate tasks within the same build. If multiple build processes affect an external system concurrently, distributed locks or idempotency mechanisms on the target system are required.

## 21. Task Finalizers and Cleanup

Some tasks require cleanup regardless of whether the main task succeeds or fails. For example, starting a test server, running integration tests, and then stopping the server.

~~~text
task "integrationTest" {
    dependsOn "startTestServer"
    finalizedBy "stopTestServer"
    action {
        runIntegrationTests()
    }
}
~~~

Finalizers should run according to defined semantics, even when the main task fails or is cancelled where possible. The build engine should report cleanup errors separately so users know the environment may still have running resources.

A cleanup task must not delete outputs belonging to other tasks. It needs to respect ownership and operate only on resources created for or allocated to it.

## 22. Task Failure and Propagation

A task can fail due to syntax, compiler, test, I/O, dependency, or external service errors.

When task A fails, dependent task B usually does not run because B's inputs may not exist or may be invalid. Independent branches can continue depending on the failure policy.

Example:

~~~mermaid
flowchart TD
    A[compile] --> B[test]
    A --> C[generateDocs]
    B --> D[package]
    C --> D
    A --> E[notifyFailure]
~~~

If `compile` fails, `test` and `package` are typically skipped; `generateDocs` may still run if it does not depend on `compile`. A failure-reporting task can run after failure according to policy.

Build reports should distinguish:

- `SUCCESS`: completed.
- `FAILED`: action failed.
- `SKIPPED`: not run or dependency failed.
- `UP-TO-DATE`: output valid, execution not needed.
- `FROM-CACHE`: output restored from cache.
- `NO-SOURCE`: no matching input sources.
- `CANCELLED`: cancelled.

## 23. Retry and Idempotency

Tasks calling external services or downloading resources may suffer transient failures. Retries can help but are only safe if the action has appropriate semantics.

Example:

~~~text
task "uploadArtifact" {
    retry maxAttempts = 3
    backoff exponential(initial = 1s, max = 10s)
    action {
        upload(packageFile)
    }
}
~~~

Distinguish transient errors from permanent errors. Retrying syntax or permission errors generally does not help.

Tasks with side effects must be idempotent or use an idempotency key. If the first upload succeeds on the server but the connection drops before the client receives the response, a retry could create duplicate artifacts if the server does not support deduplication.

Do not blindly retry all errors. Policies must specify error types, attempt counts, backoff, jitter, and total timeout.

## 24. Task Timeout and Cancellation

A task can run too long due to a hung compiler, non-terminating tests, or a stalled network request. Timeouts bound execution time:

~~~text
task "integrationTest" {
    timeout 15m
    action {
        runIntegrationTests()
    }
}
~~~

Cancellation can come from the user, a CI timeout, or a cancelled dependency task. Actions should support cooperative cancellation, closing streams, releasing locks, and terminating child processes when possible.

Cancelling a task does not guarantee external side effects are rolled back. If a task is deploying to the cloud, a separate state check and compensation procedure is needed.

## 25. Multi-Module Task Graphs

Large projects often have multiple modules:

~~~text
root
  api
  domain
  service
  web
  deployment
~~~

Tasks can depend across modules:

~~~text
task "service.compile" {
    dependsOn "domain.compile"
    dependsOn "api.compile"
}

task "web.bundle" {
    dependsOn "service.package"
}

task "deployment.image" {
    dependsOn "web.bundle"
}
~~~

The build DSL must define task namespaces, project paths, and cross-module task references. Avoid ambiguous short names if multiple modules have tasks with the same name.

A task in a consumer module can consume artifact outputs from a producer module. Using project dependencies or artifact providers helps the build engine determine the right version and variant.

## 26. Variants and Build Profiles

A project can produce multiple output variants:

- Debug and release.
- Development and production.
- Linux, Windows, and macOS.
- Java 17 and Java 21.
- Community and enterprise editions.
- Different regions or deployment targets.

Variants can be represented as:

~~~text
task "package" {
    variant "release-linux" {
        input value("optimization", "full")
        input value("target", "linux-x64")
        output file("build/dist/app-linux.tar")
    }
}
~~~

Each variant needs a distinct input/output identity so the cache does not mix up artifacts across targets. If two variants write to the same output path, they must be clearly distinguished or prevented from running concurrently.

Build profiles can provide conventions for a group of tasks, but precedence among profiles, command-line options, and task options must be defined.

## 27. Dynamic Tasks and Task Discovery

Some tasks are generated from a list of modules, schemas, or test suites. For example, each DSL file creates a separate validation task.

~~~text
for each contract in contracts {
    register task "validate-" + contract.name {
        input file(contract.path)
        action {
            validateContract(contract)
        }
    }
}
~~~

Dynamic tasks are useful, but avoid depending on runtime data discovered too late. The task graph must be determined early enough for the engine to plan. If the task list is discovered over the network during execution phase, builds become hard to cache and unpredictable.

Dynamic task names need to be normalized and checked for collisions. When input changes cause a task to no longer be registered, the build system needs to handle its stale outputs according to ownership.

## 28. Task Graphs and Artifact Providers

Tasks should generally not pass data by writing arbitrary string paths. An artifact provider represents the producer, output type, and how consumers receive the value.

Example:

~~~text
task "generateSchema" {
    output schemaFile = file("build/schema/order.json")
}

task "validateExamples" {
    input schema = outputOf("generateSchema", "schemaFile")
    input files("examples/**/*.json")
    action {
        validateExamples(schema, inputs.examples)
    }
}
~~~

Providers can defer path resolution until needed by the build engine while implicitly creating a dependency from the consumer to the producer.

Typed artifacts help avoid confusing a schema file with a report file or package. Artifact types such as `JavaSources`, `SchemaDocument`, `ContainerImage`, or `TestReport` can be declared.

## 29. Build Tasks and Deployment

Deployment is typically a task with side effects on external environments. Example:

~~~text
task "deployStaging" {
    dependsOn "package"
    input artifact from task("package")
    option "environment" = "staging"
    uses exclusive("staging-deployment")
    action {
        deploy(
            artifact = inputs.artifact,
            environment = options.environment
        )
    }
}
~~~

A deployment task needs to specify:

- Which artifact is deployed.
- The target environment.
- Which secret provider supplies credentials.
- Whether approval is required.
- Whether dry-run/plan mode exists.
- Whether it can be retried safely.
- Whether there is a post-deploy health check.
- What the rollback or compensating action is.
- Which audit events are recorded.

Do not treat a deployment task like a pure compile task. It can affect running systems and requires dedicated policies for permissions, confirmation, concurrency, and rollback.

## 30. Task Dry-Run and Plan

Plan mode displays work to be done without performing side effects. It is useful for deployment, migration, or cleanup.

Example:

~~~text
task "deployProduction" {
    plan {
        showArtifact()
        showTarget()
        showChanges()
    }
    action {
        deployToProduction()
    }
}
~~~

Dry-run must accurately reflect the actual plan. If `plan` and `action` use two different pieces of logic, previews can be misleading. A good approach is to create an immutable execution plan first; both preview and execution are based on that plan.

Dry-run must not write official outputs or modify registries unless those changes are an explicitly defined part of planning.

## 31. Logging, Progress, and Build Reports

Tasks should emit structured logs and progress events:

- Task ID.
- Status.
- Start/end timestamps.
- Duration.
- Input/output summary.
- Cache result.
- Warnings/errors.
- Worker or process.
- Dependencies and retry count.

Example:

~~~text
> Task :generateSources
> Task :compile
> Task :test
> Task :package

BUILD SUCCESSFUL
4 tasks executed, 2 up-to-date, 1 from cache
~~~

Do not log secrets, tokens, or sensitive file contents. For tasks running in parallel, logs should carry task identity so users can distinguish interleaved messages.

Build reports can help identify slow tasks, cache misses, and dependency graphs. This information enables data-driven build optimization.

## 32. Security in Declaring and Running Tasks

Build tasks can read files, spawn processes, access the network, and write data. Build scripts are therefore code with significant privileges.

Risks:

- Tasks reading or writing outside the workspace.
- Command injection through options from the DSL.
- Downloaded dependencies being tampered with.
- Untrusted plugins.
- Secrets leaked into logs or caches.
- Tasks spawning unbounded child processes.
- Two tasks writing the same output causing corruption.
- Deploying to the wrong environment.
- Cleanup tasks deleting user-managed files.

Countermeasures:

- Use typed APIs instead of arbitrary shell string concatenation.
- Restrict file access to the workspace or capabilities.
- Pin dependencies and verify checksums/signatures where appropriate.
- Manage secrets through dedicated providers.
- Do not cache secrets or outputs containing credentials.
- Control processes, timeouts, and memory.
- Establish output ownership.
- Enforce deployment permissions and require approval for sensitive environments.
- Record audit logs for critical side effects.

A task should only receive the capabilities it needs. A compilation task probably does not need deployment permissions or access to production secrets.

## 33. Testing Task Declarations

A build DSL needs testing for both declaration structure and task behavior.

### 33.1. Structural Tests

- Task IDs are unique.
- Dependencies reference existing tasks.
- No cycles exist.
- Inputs/outputs have valid types.
- Output ownership has no conflicts.
- Required options have values.
- Task types are registered.

### 33.2. Graph Tests

- Tasks run in dependency order.
- Independent tasks can run in parallel.
- Ordering constraints do not unintentionally pull tasks into the graph.
- Failure propagation works correctly.
- Finalizers are invoked per policy.

### 33.3. Incremental and Cache Tests

- Changing an input causes the task to re-run.
- Changing an output-affecting option changes the cache key.
- Unchanged inputs yield an up-to-date result.
- Cache hits restore the exact outputs.
- Tool version changes trigger invalidation when needed.
- Deleted or corrupted outputs cause the task to re-run.

### 33.4. Action and Error Tests

- Actions produce all declared outputs.
- Errors are attributed to the right task.
- Timeouts and cancellations release resources.
- Retries do not create duplicate side effects.
- Cleanup does not delete outputs not owned by the task.

### 33.5. Reproducibility and Security Tests

- Same inputs produce deterministic outputs.
- No reliance on filesystem ordering or implicit locales.
- No access to files outside granted scopes.
- Secrets do not appear in logs/caches.
- Deployment tasks comply with approval and environment policies.

## 34. Complete Build Graph Example

Suppose an application is described using a DSL. The build must validate the DSL, generate Java and resources, compile, test, package, and deploy to staging.

~~~text
task "validateDsl" {
    input files("src/main/dsl/**/*.dsl")
    action {
        validateAllDslSources()
    }
}

task "generate" {
    dependsOn "validateDsl"
    input files("src/main/dsl/**/*.dsl")
    input file("generator/config.yml")
    output directory("build/generated")
    action {
        generateSourcesAndResources()
    }
}

task "compile" {
    dependsOn "generate"
    input directory("src/main/java")
    input directory("build/generated/java")
    output directory("build/classes")
    action {
        compileApplication()
    }
}

task "test" {
    dependsOn "compile"
    input directory("build/classes")
    input files("src/test/**/*.java")
    output directory("build/reports/tests")
    action {
        runTests()
    }
}

task "package" {
    dependsOn "test"
    input directory("build/classes")
    input directory("build/generated/resources")
    output file("build/distributions/app.jar")
    action {
        createJar()
    }
}

task "deployStaging" {
    dependsOn "package"
    input file("build/distributions/app.jar")
    uses exclusive("staging-environment")
    action {
        deployToStaging()
    }
}
~~~

Graph:

~~~mermaid
flowchart TD
    A[validateDsl] --> B[generate]
    B --> C[compile]
    C --> D[test]
    D --> E[package]
    E --> F[deployStaging]
~~~

When `package` is requested, the `deployStaging` task does not need to run because it is not a dependency of `package`. When `deployStaging` is requested, the engine runs the required upstream tasks. If inputs have not changed and outputs are valid, some tasks can be marked up-to-date or restored from cache.

## 35. Task Declaration Design Workflow

Tasks can be designed in sequence:

1. **Define responsibility:** a task should have a specific, concisely describable purpose.
2. **Assign identity:** choose a stable task ID in an appropriate namespace.
3. **Choose task type:** use a type/convention if there is a shared contract.
4. **Declare inputs:** list all data affecting the result.
5. **Declare outputs:** specify artifacts and the owner of each output path.
6. **Declare dependencies:** express data relationships between tasks.
7. **Configure options:** use clear data types and defaults.
8. **Write the action:** receive inputs/outputs from the task context, avoiding implicit access.
9. **Choose cache policy:** only cache when the task is deterministic and all inputs are declared.
10. **Choose execution policy:** resources, parallelism, timeout, retry, and cancellation.
11. **Verify the graph:** dependencies exist, no cycles, and no output conflicts.
12. **Test:** up-to-date checking, caching, failures, reproducibility, and side effects.

## 36. Design Principles

- **One task, one clear responsibility:** small tasks are easy to cache, test, and reuse.
- **Declare complete inputs:** all data affecting outputs must be in the contract.
- **Declare outputs and ownership:** prevent tasks from overwriting or deleting each other's artifacts.
- **Use dependencies for data relationships:** use ordering constraints only when execution order is genuinely needed.
- **Keep the graph acyclic:** detect cycles before execution.
- **Separate configuration from execution:** the build model is planned before actions run.
- **Use typed options and artifact providers:** reduce path and type errors.
- **Cache only deterministic tasks:** fingerprints must include all factors affecting results.
- **Run in parallel when safe:** manage resources and output conflicts explicitly.
- **Design for failure, retry, and cancellation:** avoid duplicate side effects or orphaned resources.
- **Separate pure builds from deployment:** tasks affecting environments need separate permissions and audits.
- **Protect workspaces and secrets:** restrict capabilities, processes, and file access.
- **Report meaningful statuses:** distinguish executed, up-to-date, cached, skipped, and failed.
- **Test both the graph and actions:** a task running in isolation does not guarantee the overall build is correct.
- **Prioritize reproducibility:** the same inputs, toolchain, and configuration must produce repeatable outputs.

Build task declaration is the way to describe a project's work as an analyzable and executable graph. When tasks have clear identities, input/output contracts, dependencies, actions, and execution policies, the build engine can plan accurately, leverage incremental builds and caches, run safely in parallel, and report errors and recover in a controlled manner.
