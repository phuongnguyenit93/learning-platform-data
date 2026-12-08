# Detecting Dependency Cycles and Breaking Unnecessary Coupling

Build tools organize work into a graph: tasks need results from other tasks, modules use artifacts from other modules, and verification or packaging steps are connected in order. These relationships let the build automatically determine which work must run first. However, if relationships are declared in a loop or too broadly, the build can fall into a dependency cycle, run unnecessary work, or become difficult to change.

In Gradle, the task graph must be orderable into a valid execution sequence. One task cannot both need the result of another task while that other task also needs the result of the first task. When this happens, Gradle detects the cycle and stops before executing the broken part of the task graph. The right fix is to find the relationship creating the loop, identify what data or ordering is genuinely required, and remove the redundant link or reverse the dependency direction.

## 1. The Dependency Graph and the Meaning of a Cycle

A directed graph consists of **vertices** and **edges**. In a build, vertices can be tasks or projects; edges represent relationships between them. When one task needs another task to finish first, there is a dependency relationship.

To read execution diagrams, this lesson uses arrows pointing from **prerequisite task → task using the result**. Example:

```mermaid
flowchart LR
    A["compileJava"] --> B["jar"]
    B --> C["publish"]
```

`jar` needs compilation results, and `publish` needs the packaged artifact. Thus the valid execution order is `compileJava`, then `jar`, then `publish`.

A graph without cycles is called a DAG (Directed Acyclic Graph). This is the right form of graph for scheduling tasks. Gradle can find an execution order that satisfies all prerequisite relationships in a DAG.

### 1.1. How does a cycle form?

Suppose three tasks have the relationships:

```mermaid
flowchart LR
    A["generateApi"] --> B["compileJava"]
    B --> C["packageApp"]
    C --> A
```

`generateApi` needs results from `compileJava`, `compileJava` needs outputs produced by `generateApi`, and `packageApp` in turn produces inputs for `generateApi`. Every task waits for a task downstream of it. No task can start under the declared dependency order.

A shorter cycle causes the exact same problem:

```mermaid
flowchart LR
    A["taskA"] --> B["taskB"]
    B --> A
```

With this cycle, no linear order exists that places every prerequisite before the task that needs it. Gradle cannot construct a valid task execution graph and therefore fails with a dependency cycle error.

### 1.2. Dependency vs. execution ordering

Not every ordering relationship is a data dependency. Distinguish:

- **Dependency:** task B needs the output or result of task A. A must be brought into the task graph and complete before B.
- **Ordering constraint:** if both A and B are brought into the task graph, we want A to run before B. This relationship does not automatically bring A into the graph just because B is requested.

Gradle provides APIs such as `dependsOn`, `mustRunAfter`, and `shouldRunAfter`. Choosing the wrong kind of relationship can complicate the graph or cause a task to run unnecessarily.

## 2. Signs of a Dependency Cycle

Exact error messages vary by Gradle version and task type, yet typically look like:

```text
Circular dependency between the following tasks:
:compileJava
\--- :generateApi
     \--- :compileJava
```

The message shows a path in the graph returning to the initial task. Task names may include project paths such as `:app:compileJava` or `:domain:generateSources` in multi-module builds.

Some common signs:

- Gradle reports `Circular dependency between the following tasks` or an equivalent message.
- The build stops during task graph construction, before the involved tasks execute actions.
- The error appears after adding `dependsOn`, `finalizedBy`, a code-generation task, or inter-project relationships.
- Only a lifecycle task such as `build`, `check`, `assemble`, or `publish` fails, while a lower-level task still runs.
- An individual module builds on its own, yet when building another module or the entire root project, a cycle appears.

Not every slow build or skipped task is a cycle. A task may be downloading dependencies, waiting on an external service, running tests, or marked `UP-TO-DATE`. Rely on the error message and task paths to tell them apart.

## 3. Common Causes That Create Cycles

### 3.1. Two tasks depending on each other

This is the most direct case. Example in `build.gradle`:

```groovy
tasks.register('generateApi') {
    dependsOn 'compileJava'
}

tasks.named('compileJava') {
    dependsOn 'generateApi'
}
```

The two `dependsOn` lines create a bidirectional relationship. `generateApi` waits for `compileJava`, while `compileJava` waits for `generateApi`. Gradle cannot order them.

This often happens when a code-generation task needs compiled classes, yet the generated code is itself an input to that same compilation. Review the design: does the generated code really need classes from the same source set? Can the independent API/schema part be moved to a separate module, or can the pipeline be split into stages with clear inputs?

### 3.2. Lifecycle tasks and child tasks depending backward

Lifecycle tasks such as `build`, `check`, and `assemble` typically aggregate many other tasks. If a child task depends backward on a lifecycle task, a cycle can form.

Example:

```groovy
tasks.named('build') {
    dependsOn 'publishInternal'
}

tasks.register('publishInternal') {
    dependsOn 'build'
}
```

`build` waits for `publishInternal`, yet `publishInternal` waits for `build`. If the goal of `publishInternal` is just packaging or publishing a JAR, wire it to the specific artifact-producing task like `jar`, or to specific verification tasks required by release policy. Do not let a child task depend backward on a lifecycle task that contains it.

### 3.3. Two projects depending on each other circularly

In a multi-project build, module A may declare using module B while module B declares using A. Such project dependency relationships can create cycles in the corresponding compilation/packaging tasks, while also indicating unclear module boundaries.

Example of a problematic design:

```text
service-a  --->  service-b
    ^               |
    |_______________|
```

If A and B both need each other's data types or contracts, identify the genuinely shared part and move it into an independent module, such as `shared-contract`. Then:

```mermaid
flowchart TD
    C["shared-contract"] --> A["service-a"]
    C --> B["service-b"]
```

Both services depend on the shared contract. The shared module does not depend back on the services using it. This organization keeps the build graph clear and reduces coupling between components.

### 3.4. Code-generation task depending on the compilation task consuming that code

A generator typically creates Java files in `build/generated/...`. The compilation task needs those files. The natural dependency direction is:

```mermaid
flowchart LR
    A["generateSources"] --> B["compileJava"] --> C["classes"]
```

If the generator calls back into `compileJava` to obtain classes while `compileJava` waits for the generator, there is a cycle. You can extract the generator into an independent tool running with its own classpath or separate build module so the generator does not need outputs from the very compilation consuming its results.

### 3.5. Using `dependsOn` solely to force ordering

Sometimes two tasks are independent in terms of data, yet the build author wants them to run in order. If task B only needs to run after A when both are requested, using `dependsOn` turns A into a mandatory prerequisite of B. This widens the graph and can pull in many unnecessary tasks.

For example, if `verifyGeneratedDocs` only needs to run after `generateDocs` when both are selected together, an ordering constraint may fit better than a dependency. However, if `verifyGeneratedDocs` genuinely reads files produced by `generateDocs`, describe the data relationship clearly so the build tool knows the prerequisite.

### 3.6. Finalizers or ordering rules creating a loop

`finalizedBy` specifies a cleanup or completion task after a task. If the finalizer task depends on the original task or another task that leads back to the original task, the graph can form a loop.

Similarly, `mustRunAfter` and `shouldRunAfter` are not substitutes for declaring input/output data. Ordering constraints only control order when tasks are already in the graph; they do not guarantee the data-producing task runs if the data-consuming task is invoked on its own.

## 4. Detecting Cycles with Gradle

Gradle automatically validates the task graph. When encountering a cycle, the error message usually includes the tasks forming the loop. Use those task paths as the starting point for investigation.

### 4.1. Running the exact failing task with `--dry-run`

`--dry-run` asks Gradle to plan tasks while skipping task execution actions:

```bash
./gradlew build --dry-run
```

If the task graph is valid, Gradle displays the tasks that would run. If the graph has a cycle, graph construction still fails and Gradle reports the error. Thus `--dry-run` is useful for inspecting task scope and catching dependency errors without actually running compilers/tests/packaging.

You can narrow the scope to investigate:

```bash
./gradlew :app:compileJava --dry-run
./gradlew :app:build --dry-run
```

If a lower-level task runs yet a lifecycle task fails, inspect the additional tasks pulled in by the lifecycle task.

### 4.2. Getting stack traces and detailed logs

When more context is needed:

```bash
./gradlew build --stacktrace
```

Or:

```bash
./gradlew build --info
```

`--stacktrace` provides the error's stack trace; `--info` increases log verbosity to better understand configuration and execution. Use them alongside task paths in the cycle error message to locate where the relationship is declared.

### 4.3. Listing tasks is not the same as viewing the full dependency graph

You can view tasks provided by the build:

```bash
./gradlew tasks --all
```

This command is useful for finding task names and task groups. However, the task list does not show all `dependsOn` edges between them. Likewise, `./gradlew dependencies` mainly displays dependency configurations and project libraries; it is not a task execution graph report.

To understand which edge creates the loop, combine task paths from the error, build script configurations, plugin conventions, and the task graph of the exact command being run. In multi-module builds, remember to check build scripts of all involved projects, not only the root file.

### 4.4. Tracing each edge of the cycle

Suppose the message reports:

```text
:app:compileJava
\--- :app:generateApi
     \--- :domain:compileJava
          \--- :app:compileJava
```

Rewrite the relationships in prerequisite → consumer order:

```mermaid
flowchart LR
    A[":domain:compileJava"] --> B[":app:generateApi"]
    B --> C[":app:compileJava"]
    C --> A
```

Then locate where each edge is declared. An edge can come from:

- `dependsOn` written directly in a build script.
- A plugin adding task dependencies by convention.
- A task wired into a lifecycle task via `check`, `build`, or `assemble`.
- A project dependency causing another module's task to be brought into the graph.
- A task provider or task output passed into another task's input.
- `finalizedBy` or ordering relationships configured across multiple files.

Do not merely delete a `dependsOn` line based on task names. First determine which task consumes which data, where the data is produced, and which relationships are genuinely mandatory to guarantee valid outputs.

## 5. Fixing Cycles by Modeling Data Relationships Properly

The core principle is that data-producing tasks must precede data-consuming tasks. Dependencies should follow data flow, not a "run just in case" wish or an accidental order.

### 5.1. Example: fixing a cycle in a code-generation task

Suppose `generateApi` creates Java sources, and `compileJava` compiles those sources. Broken configuration:

```groovy
tasks.register('generateApi') {
    dependsOn 'compileJava'
    // Generate code from schema or spec file.
}

tasks.named('compileJava') {
    dependsOn 'generateApi'
}
```

The two tasks wait on each other. Configuration following the proper data direction might look like:

```groovy
def generatedApiDir = layout.buildDirectory.dir('generated/sources/api/main')

def generateApi = tasks.register('generateApi') {
    outputs.dir(generatedApiDir)

    doLast {
        // Read schema/spec and write Java files into generatedApiDir.
    }
}

sourceSets.main.java.srcDir(generatedApiDir)

tasks.named('compileJava') {
    dependsOn(generateApi)
}
```

The flow is now `generateApi` → `compileJava`. The generator reads the schema or spec and writes sources; the compiler reads generated sources alongside main sources. The generator no longer waits for compiler outputs. The `doLast` body is an illustrative placeholder for the project's actual file-generation logic.

If the generator needs a Java library, provide that library on the generator's own classpath, or package the generator as an independent module/tool. Avoid forcing the generator to depend on the entire `compileJava` task of the application using the generator's outputs.

### 5.2. Choosing the smallest sufficient prerequisite

A task needing a JAR does not necessarily need the entire `build`. Example:

```groovy
tasks.register('inspectArchive') {
    dependsOn tasks.named('jar')
    doLast {
        // Read the archive produced by the jar task.
    }
}
```

If `dependsOn 'build'` were used, this task could pull in tests and other checks, even leading to a cycle if a task in `check` or `assemble` needs `inspectArchive`. Depend on the task that produces the exact artifact the work needs.

This does not mean always choosing the smallest task at all costs. If a business requirement states publishing only happens when all verification passes, publishing must be wired to the appropriate verification tasks. The goal is declaring the exact conditions genuinely needed, without pulling an entire lifecycle into a task just to ensure a file exists.

### 5.3. Separating lifecycle tasks from execution tasks

A lifecycle task should act as an aggregation point. Component tasks can be grouped under it; component tasks should not depend backward on that lifecycle task.

Example:

```groovy
tasks.register('verifyAll') {
    group = 'verification'
    description = 'Runs the required verification tasks.'
    dependsOn tasks.named('test')
    dependsOn tasks.named('checkstyleMain')
}
```

`verifyAll` aggregates the required steps. `test` and `checkstyleMain` do not need to depend on `verifyAll`. When `verifyAll` is invoked, Gradle brings prerequisites into the graph in one direction. If integration into the standard lifecycle is desired, `verifyAll` can be wired into `check` when appropriate under project policy; do not create a reverse relationship from a component task back to `check`.

### 5.4. Using task ordering when only order is needed

Suppose `generateDocs` and `checkDocs` are both explicitly invoked in one command, and `checkDocs` only needs to run after `generateDocs`:

```groovy
tasks.named('checkDocs') {
    mustRunAfter tasks.named('generateDocs')
}
```

`mustRunAfter` does not automatically add `generateDocs` to the graph if only `checkDocs` is invoked. If `checkDocs` truly needs files produced by `generateDocs`, declare a data/prerequisite relationship instead of only ordering.

`shouldRunAfter` is a soft ordering constraint; Gradle may ignore it in some situations to resolve graph constraints or run in parallel. Do not use it to mask a mandatory prerequisite.

## 6. Breaking Unnecessary Coupling Between Tasks

A build may have no cycles yet still be overly tightly coupled. For example, a report-generating task only needs one JAR file yet depends on the entire `build`; a documentation task pulls in integration tests requiring Docker; a local packaging task triggers publishing to a repository. These links slow down commands, make isolated execution difficult, and easily create cycles as the project evolves.

### 6.1. Depend only on genuinely needed outputs

Determine which kind of data a task needs:

| Consuming task | Required input | Relationship to express |
|---|---|---|
| Java compilation | Java sources, generated sources, compile classpath | Depend on generator and dependencies needed for compilation |
| JAR packaging | Compiled classes and resources | Depend on tasks producing classes/resources |
| Archive inspection | JAR file | Depend on JAR-producing task or receive its output provider |
| Documentation generation from schema | Schema/spec | Depend on schema source; no need for full application build if unused |
| Artifact publishing | Artifacts and metadata to publish, plus policy quality gates | Depend on artifact-producing tasks and required verification steps |

When a task only needs a file, modeling that file as input/output is clearer than a broad relationship to an unrelated lifecycle task.

### 6.2. Declare inputs and outputs explicitly

Custom tasks should describe inputs and outputs. This helps Gradle determine when a task needs to re-run when data changes and can infer producer/consumer relationships when output providers are wired properly.

General example:

```groovy
def sourceSchema = layout.projectDirectory.file('src/main/schema/api.yaml')
def generatedDir = layout.buildDirectory.dir('generated/api')

def generateApi = tasks.register('generateApi') {
    inputs.file(sourceSchema)
    outputs.dir(generatedDir)

    doLast {
        // Read sourceSchema and write outputs into generatedDir.
    }
}
```

`inputs.file(...)` describes the file the task reads; `outputs.dir(...)` describes the directory the task creates. In a real implementation, use a task type with `@InputFile`, `@OutputDirectory`, and appropriate properties when logic is substantial or needs reuse. Do not declare a file as an output if the task does not actually create or update it.

If another task consumes the output, wire the output provider to the consuming task's input or declare an explicit prerequisite. Avoid merely using the same path string in two tasks and expecting Gradle to automatically infer the producer/consumer relationship.

### 6.3. Separate optional work from mandatory lifecycle

Not every task needs to run on every `build`. For example, publishing, building container images, downloading external data, or running tests requiring dedicated infrastructure can be on-demand tasks.

You can create a separate task:

```groovy
tasks.register('buildContainerImage') {
    group = 'distribution'
    description = 'Builds the container image for local or release use.'
    dependsOn tasks.named('bootJar')
    doLast {
        // Invoke container tool with executable archive.
    }
}
```

If `buildContainerImage` is only invoked when needed, `build` does not have to depend on it. Conversely, if project policy requires every build to verify the image, design a separate lifecycle task or attach the task to the right lifecycle after evaluating cost and environment requirements.

### 6.4. Reduce cross-coupling between modules

A module should depend on the APIs or artifacts it actually uses. If multiple modules need the same data types, consider creating a shared contract/domain module. Avoid letting the shared module depend backward on specific applications.

Example:

```text
Tight coupling:
service-a <----> service-b

Shared-contract design:
          shared-contract
           /          \
          v            v
      service-a    service-b
```

Unidirectional dependencies allow modules to compile and test more independently. They also clarify who owns data types and who is the consumer.

### 6.5. Avoid depending on a task just to "run first to be safe"

Some build scripts add `dependsOn 'clean'` to every task to avoid using stale outputs. This can defeat incremental builds, increase build times, and create unnecessary coupling. `clean` is usually a separate task invoked explicitly when outputs need deleting.

Similarly, do not make every task depend on `test` if only a release task requires passing tests. Attach quality gates at the right release point or verification lifecycle while allowing independent tasks to run on their own when appropriate.

## 7. `dependsOn`, `mustRunAfter`, `shouldRunAfter`, and `finalizedBy` Relationships

These APIs have different meanings. The following table helps choose the right relationship type:

| API | Adds task to graph? | Meaning |
|---|---:|---|
| `dependsOn` | Yes | The declared task is a prerequisite that must be executed |
| `mustRunAfter` | No | If both tasks are in the graph, the current task must run after the specified task |
| `shouldRunAfter` | No | Suggests ordering when possible; may be ignored |
| `finalizedBy` | Yes | Places the finalizer into the graph to execute after the finalized task |

Example:

```groovy
tasks.register('prepareData') {
    doLast { println 'Prepare data' }
}

tasks.register('runAnalysis') {
    doLast { println 'Run analysis' }
}

tasks.named('runAnalysis') {
    dependsOn tasks.named('prepareData')
}
```

When `runAnalysis` is invoked, `prepareData` is placed in the graph and runs first. If `dependsOn` were replaced with `mustRunAfter`, invoking `runAnalysis` alone would not automatically run `prepareData`.

Finalizer example for a task needing resource cleanup:

```groovy
def startLocalService = tasks.register('startLocalService') {
    doLast {
        // Start test service and record resources to clean up.
    }
}

def stopLocalService = tasks.register('stopLocalService') {
    doLast {
        // Clean up test service/resources.
    }
}

startLocalService.configure {
    finalizedBy(stopLocalService)
}
```

`stopLocalService` is post-completion work after `startLocalService`; it is not a prerequisite to start the service. In a real system, handle partial startup failures and ensure cleanup logic is safe. Do not add a dependency from the finalizer pointing back to the finalized task.

## 8. Workflow for Investigating and Fixing a Concrete Cycle

When Gradle reports a cycle, you can follow this sequence:

1. Record the task paths and task chain from the error message.
2. Re-run the exact task with `--dry-run` to confirm the error occurs during task graph construction.
3. Use `--stacktrace` or `--info` when additional context is needed.
4. For each edge in the cycle, find where the dependency or ordering rule is declared.
5. Determine which task produces data, which task consumes data, and what the true prerequisite is.
6. Remove the reverse edge or overly broad lifecycle link; if needed, split tasks/modules into independent parts.
7. Re-run the narrowest affected task, then run the original lifecycle task to verify the graph is valid.

Example error:

```text
:app:check
\--- :app:verifySchema
     \--- :app:build
          \--- :app:check
```

Diagram in prerequisite → consumer direction:

```mermaid
flowchart LR
    A[":app:check"] --> B[":app:verifySchema"]
    B --> C[":app:build"]
    C --> A
```

Suppose `verifySchema` only reads a schema and validates it, yet the build script declared it depends on `build` because the author thought compilation had to run first. Meanwhile `build` contains `check`, and `check` contains `verifySchema`. If the schema is independent of compiled classes, remove the `verifySchema -> build` dependency. If the schema is actually generated from classes, redesign the schema source or split into independent modules/stages to avoid schema validation needing the very build waiting on the validation result.

After fixing, verify with:

```bash
./gradlew :app:check --dry-run
./gradlew :app:check
./gradlew build
```

The first command verifies the graph can be built; the second executes the module's checks; the last verifies the overall build lifecycle. Choose verification scope matching the actual changes.

## 9. Avoiding Cycles in Multi-Module Builds

In multi-module builds, project dependency relationships also need a clear direction. If module A uses module B, declare that relationship in A. Do not create a reverse dependency in B just to reuse a few convenient classes.

### 9.1. Separating contracts from implementations

Suppose `order-service` and `customer-service` need to exchange DTOs. If each service directly imports implementation classes of the other, the two modules easily form a circular dependency. Creating a `service-contracts` module containing stable DTOs/interfaces can solve the problem:

```mermaid
flowchart TD
    C["service-contracts"] --> O["order-service"]
    C --> U["customer-service"]
    O --> A["application"]
    U --> A
```

The diagram only illustrates dependency direction; concrete module structure depends on application architecture. The contract module should hold needed shared types, without becoming a dumping ground for every class to bypass boundary design.

### 9.2. Do not use another project's task instead of an artifact dependency

One module should not invoke internal tasks of another module just to grab files if the build already has an appropriate project dependency or artifact variant mechanism. Project dependencies allow Gradle to select corresponding outputs and manage inter-project relationships through the build model. Calling another project's tasks directly makes the build script know too much about how that module produces its outputs.

When a special artifact is needed, publish or expose that artifact/variant via an appropriate mechanism, and let the consumer declare a dependency. This keeps the consumer depending on the producer's product/contract rather than task implementation details.

### 9.3. Avoid "shared" modules depending on applications

A foundational or contract module should have a stable dependency direction. If `shared` depends on `app` to access a class, while `app` depends on `shared`, the graph can cycle. Move that class to the module responsible for owning it or extract an independent abstraction. Good module boundaries reduce both build cycles and architectural coupling.

## 10. Things Not to Do When Fixing Cycles

Some changes can make the error message disappear temporarily while masking data problems:

- Changing `dependsOn` to `mustRunAfter` even though the later task still needs the earlier task's output. When running the later task alone, the output may not exist or may be stale.
- Adding `--continue` to try running remaining tasks. This option cannot fix a graph with a cycle.
- Arbitrarily deleting a dependency between two modules without checking the classpath and actually used APIs.
- Adding `dependsOn 'build'` to a child task to ensure everything ran. This typically pulls in too much work and can create cycles through the lifecycle.
- Putting all tasks into a single lifecycle task, making optional and mandatory tasks depend on each other.
- Relying on accidental task order when running on a single machine or when parallel execution is not enabled.
- Writing outputs into a manually managed source directory and letting other tasks both read and write the same files.

After fixing, it is not enough that the build stops erroring. Ensure tasks still receive the right data, run independently according to their contract, and do not pull in unnecessary tasks.

## 11. Organizing Tasks for an Understandable Build Graph

Several habits help the graph evolve cleanly:

### 11.1. Name tasks after their responsibilities

Names like `generateApiSources`, `compileJava`, `verifySchema`, and `packageDistribution` express purpose more clearly than generic names like `prepare`, `runStep2`, or `doAll`. Good names make cycle error messages easier to read and make it easier to identify which task owns the work.

### 11.2. Give each task clear inputs and outputs

A task should have a specific responsibility, read declared inputs, and produce declared outputs. Avoid tasks that simultaneously compile, publish, mutate source files, and call another large lifecycle task. When a task does too many things, it is very hard to determine the minimal required dependencies.

### 11.3. Use the Provider API and lazy configuration

In Gradle, `tasks.register(...)` and `tasks.named(...)` register/reference tasks in a way that supports configuration avoidance. When wiring tasks, keep task providers rather than realizing task objects early when unnecessary.

Example:

```groovy
def compileMain = tasks.named('compileJava')

tasks.register('inspectClasses') {
    dependsOn(compileMain)
    doLast {
        // Inspect compiled outputs.
    }
}
```

The Provider API does not eliminate cycles by itself. It makes build configuration more efficient and expresses task relationships more clearly; designing a valid DAG remains the build author's responsibility.

### 11.4. Lifecycle tasks should only group steps sharing a purpose

`check` should gather quality checks; `assemble` gathers artifacts; `build` combines checks and assembly per plugin convention. Optional tasks such as publishing, deploying, or building container images should be organized by their own purpose unless project workflow explicitly requires placing them in the standard lifecycle.

### 11.5. Let modules depend via APIs/artifacts

A consumer module should know a producer module via declared dependencies, without needing to know the producer's internal task list. This reduces coupling and lets the producer change how it creates artifacts without forcing the consumer to change.

## 12. Distinguishing Task Cycles from Library Dependency Cycles

In Gradle, the word "dependency" can refer to multiple kinds of relationships:

| Kind | Example | How to investigate |
|---|---|---|
| Task dependency | `compileJava` depends on `generateSources` | Task paths, build scripts, `--dry-run`, `--stacktrace` |
| Project dependency | `app` uses `project(':domain')` | `settings.gradle`, dependency declarations, project graph |
| Library dependency | `implementation 'group:artifact:version'` | `dependencies`, `dependencyInsight`, repository metadata |
| File input/output | Task A produces file, task B reads file | `inputs`, `outputs` declarations, provider wiring |
| Ordering constraint | `mustRunAfter`, `shouldRunAfter` | Ordering rules in task configuration |

A `Circular dependency between the following tasks` error is a task graph error. Dependency resolution failures, version conflicts, or missing library dependencies are separate issues. Gradle can report module/library dependency errors during resolution, yet you should not use commands for inspecting dependency configurations as a substitute for investigating the task graph.

A circular project dependency can eventually manifest as a task cycle on tasks needing each other's outputs. In that case, inspect both module architecture and task paths to decide where to start fixing.

## 13. Practical Checklist When Encountering a Cycle

When Gradle reports a cycle, you can use these questions to investigate:

1. Which task paths appear in the error message?
2. Which relationships are true prerequisites, and which are merely meant to enforce order?
3. Which task creates the file/artifact, and which task consumes it?
4. Does a lifecycle task pull another task into the graph and get depended on backward?
5. Do any modules depend on each other circularly, or does a shared module depend back on a consumer?
6. Are `finalizedBy`, `mustRunAfter`, or `shouldRunAfter` contributing to a loop?
7. Can a broad dependency be replaced by an output/provider or a smaller prerequisite?
8. Was an optional task wired into `build`/`check` unintentionally?
9. After fixing, does `--dry-run` build the graph and do tasks receive sufficient inputs?
10. Do the specific task and lifecycle build execute properly after the change?

A dependency cycle is a sign that the build graph contains relationships that cannot be satisfied simultaneously. Gradle can detect and point out the loop, yet the developer must understand the data flow to choose which edge to remove or redesign. When tasks depend only on true prerequisites, producers/consumers are clearly declared, lifecycle tasks only group steps with a shared purpose, and modules depend via stable APIs/artifacts, the build graph becomes easy to read, easy to run independently, and less prone to cascading issues.
