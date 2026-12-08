# Turning a Manual Process into Build Steps with Explicit Relationships

When a Java project is small, a development team can get work done by remembering and running several commands in sequence: compile source code, run tests, build a JAR, copy files, upload the artifact to a shared repository, and deploy to an environment. This is easy to start, but the workflow lives in the operator's memory. As more teammates join, or as more test suites and deployment environments are added, it becomes easy to miss steps, run them out of order, or have each person do things differently.

Gradle helps turn that sequence of operations into **tasks with explicitly declared relationships**. Each task represents a unit of work that can be invoked and tracked independently. Relationships between tasks describe prerequisites required before work runs. Given an entry task such as `build` or `releaseCandidate`, Gradle constructs a work graph and automatically determines which tasks to run in the right order.

The goal of this transformation is not merely bundling many commands into one long command. The goal is expressing which job needs the output of which job, which job only needs to run after another if both are requested, and which job must run to clean up after a task finishes.

## 1. Identifying Problems in a Manual Process

Imagine a Java application release workflow documented internally as follows:

1. Delete the old build directory.
2. Compile main source code.
3. Compile test source code.
4. Run unit tests and integration tests.
5. Create the JAR.
6. Rename and copy the JAR into the handoff folder.
7. Upload the JAR to the artifact repository.
8. Update the staging environment to use the new version.
9. Verify the application on staging.

That list can guide a human step by step, but it does not fully express the structure of the workflow:

- Creating the JAR requires compiled classes and required resources.
- Testing requires both main code and test code to be compiled.
- Publishing the artifact requires a valid output package.
- Deploying to staging requires knowing the exact artifact and version to deploy.
- If tests fail, subsequent release steps must stop.
- If tests spin up a temporary environment, cleanup must execute even when tests fail.

A numbered list usually only expresses the order the author had in mind. It does not necessarily convey true dependency relationships. For example, creating a JAR and running an independent verification check may both need compilation outputs, yet neither needs to wait sequentially for the other. If they do not write to the same location and do not depend on one another, Gradle can consider running them in parallel.

Manual processes carry additional risks:

- **Lack of repeatability:** operators forget a step or use different flags from the last run.
- **Hard to pinpoint failure causes:** logs from disconnected commands do not clearly show which task depended on which.
- **Wasted time:** code may be recompiled or tests re-run even when inputs have not changed.
- **Hard to scale:** adding a new test suite or environment makes runbooks longer and longer.
- **Hard to automate:** CI needs a stable entry point and must know when it is safe to advance to the next stage.

To solve these issues, first split the workflow into units of work with clear inputs, outputs, and responsibilities. Then describe the relationships between them.

## 2. Tasks and the Task Graph in Gradle

In Gradle, a **task** is a unit of build work. For example, `compileJava` compiles main Java source code, `test` runs tests, `jar` builds a JAR, and `check` aggregates configured verification steps for the project.

When you ask Gradle to run a task, Gradle does not just look at that task's name. It also inspects the dependent tasks required to finish the work. The set of tasks and relationships between them forms the **task graph**.

Part of a simple Java workflow can be represented as:

```mermaid
flowchart TD
    A[compileJava] --> B[classes]
    A --> C[compileTestJava]
    D[processResources] --> B
    E[processTestResources] --> F[testClasses]
    C --> F
    B --> F
    F --> G[test]
    B --> H[jar]
    G --> I[check]
    H --> J[assemble]
    I --> K[build]
    J --> K
```

The diagram illustrates common relationships in the Java Plugin. Project configuration and additional plugins can expand the task graph.

A task graph has several key properties:

- **Tasks are nodes:** each task represents either a concrete piece of work or an aggregation point.
- **Relationships are edges:** an edge indicates that one task requires or must be scheduled before another task according to the declared relationship type.
- **Gradle plans before executing:** Gradle determines which tasks belong in the graph from the requested task and its relationships, then orders execution accordingly.
- **Tasks do not re-run unnecessarily:** for tasks with properly declared inputs and outputs, Gradle can skip execution when outputs remain valid.
- **Independent tasks can run in parallel:** when no ordering constraint applies and tasks are safe for concurrent execution, Gradle can run them in parallel when parallel mode is enabled.

The dependency graph must be acyclic. If task A depends on task B while task B also depends on task A, Gradle cannot determine a valid execution order and will report a circular task dependency error.

## 3. Turning Each Operation into a Task with Clear Responsibility

Not every line in a manual command list needs to become a custom task. First check whether Gradle and its plugins already provide an appropriate task. Using built-in tasks leverages Gradle's built-in management of inputs, outputs, dependencies, and incrementality.

In a Java project using the Java Plugin, commonly available tasks include:

| Work | Common Task | Meaning |
|---|---|---|
| Compile main source code | `compileJava` | Produces bytecode from main source code |
| Process main resources | `processResources` | Copies/processes resources of the main source set |
| Compile test source code | `compileTestJava` | Produces bytecode from test source code |
| Run tests | `test` | Executes configured tests |
| Aggregate verification | `check` | Runs verification tasks attached to this lifecycle |
| Create JAR | `jar` | Packages outputs of the main source set |
| Assemble artifacts | `assemble` | Builds configured artifacts |
| Aggregate build | `build` | Combines verification and artifact assembly per plugin lifecycle |

For example, instead of writing `javac` commands yourself and locating `.class` directories manually, let the Java Plugin manage compilation. Instead of running a standalone JUnit command yourself, configure the test framework and use the `test` task.

Only create a custom task when the project genuinely has custom work not covered by existing tasks—such as generating a metadata file, validating artifact structure, or preparing data for a subsequent step.

A task should have a responsibility easy to describe in one sentence. For example:

- `generateBuildInfo`: generates build info from the provided version and commit.
- `verifyDistribution`: validates the contents of the distribution package.
- `copyReleaseNotes`: prepares release notes for the version.
- `deployToStaging`: deploys a designated artifact to staging.

If a single task compiles, tests, uploads, deploys, and sends notifications, it is hard to tell which step failed and hard to reuse individual parts. Split them into tasks with distinct outputs and responsibilities, then connect them with proper relationships.

## 4. Declaring Dependencies with `dependsOn`

The most common relationship is a **dependency**. If task B requires the output produced by task A, B should depend on A. In Gradle, `dependsOn` declares this relationship.

For example, the Java Plugin provides the `jar` task. Suppose we want to create a lifecycle task named `releaseCandidate` asking Gradle to run checks and build the JAR:

```groovy
tasks.register('releaseCandidate') {
    group = 'distribution'
    description = 'Runs verification and assembles the Java release candidate.'

    dependsOn(tasks.named('check'))
    dependsOn(tasks.named('jar'))
}
```

This configuration declares that when running `releaseCandidate`, Gradle must include `check` and `jar` in the task graph. Their transitive dependencies are also pulled into the graph. For instance, `check` brings in `test`, and `jar` requires main class outputs.

Run:

```bash
./gradlew releaseCandidate
```

Gradle builds the task graph automatically. Users do not have to remember to run `compileJava` before `test` and `jar` afterward. Those relationships are already declared in the build.

`dependsOn` does more than order tasks: it **pulls the dependent task into the graph**. If you invoke task B and B depends on A, Gradle schedules A before B per the dependency relationship. If you invoke B without any relationship bringing A into the graph, A will not run automatically.

Prefer `TaskProvider` via `tasks.named(...)` or `tasks.register(...)` in standard configuration. This supports Gradle's configuration avoidance mechanism: Gradle can defer configuring a task until the task is actually needed. Avoid calling `.get()` just to realize a task eagerly without good reason.

### Lifecycle Tasks vs. Actionable Tasks

Some tasks primarily serve to group other tasks. These are often called **lifecycle tasks**. For example, `build` groups verification and artifact creation; `releaseCandidate` in the example above is also a project-defined lifecycle task.

Lifecycle tasks give users a stable entry point while actionable tasks can still be invoked individually when needed. For example:

```bash
./gradlew test
./gradlew jar
./gradlew releaseCandidate
```

A lifecycle task typically does not need to perform file operations or call external tools itself. Its job is to represent a milestone/goal and wire together the tasks needed for that goal.

## 5. Distinguishing Dependencies from Ordering Relationships

A common design mistake is using `dependsOn` for every case where you want one task to run before another. In Gradle, dependency and ordering have two distinct meanings.

| Mechanism | Pulls the Other Task into the Graph? | Meaning |
|---|---|---|
| `dependsOn` | Yes | Current task requires the dependent task to finish first |
| `mustRunAfter` | No | If both tasks are in the graph, the current task must run after the specified task |
| `shouldRunAfter` | No | Suggests ordering if possible; Gradle may ignore it in some cases to avoid conflicts or deadlocks |
| `finalizedBy` | Yes, as a finalizer task | Registers a task that must run after the finalized task finishes for cleanup or wrap-up work |

### `dependsOn`: Requiring Another Task's Output

Use when a downstream task cannot finish without an upstream task's output. For example, an artifact verification task needs the artifact to be built:

```groovy
tasks.register('verifyJar') {
    dependsOn(tasks.named('jar'))
}
```

When invoking `verifyJar`, Gradle brings `jar` into the graph. This is a true dependency relationship.

### `mustRunAfter`: Enforcing Order Only When Both Are Selected

Suppose a project has independent `test` and `integrationTest` tasks. When a command requests both, we want `integrationTest` to run after `test`:

```groovy
tasks.named('integrationTest') {
    mustRunAfter(tasks.named('test'))
}
```

This relationship does not cause `test` to run automatically when a user only invokes:

```bash
./gradlew integrationTest
```

If `test` was not requested and was not pulled into the graph by another task, it will not run. `mustRunAfter` only orders tasks already present in the graph.

### `shouldRunAfter`: Soft Ordering Preference

`shouldRunAfter` expresses a preferred order that is not strictly mandatory. Gradle can disregard this suggestion when honoring it would cause ordering issues or reduce parallel execution capability.

```groovy
tasks.named('integrationTest') {
    shouldRunAfter(tasks.named('test'))
}
```

Use this mechanism when ordering is merely a convenience. If a task genuinely needs another task's output, declare a proper dependency or input relationship rather than relying on an ordering hint.

### `finalizedBy`: Work Needed After a Task Finishes

Some work needs to run to clean up or collect data after a task completes. For instance, integration tests spin up a temporary test environment and must stop that environment after tests finish:

```groovy
tasks.named('integrationTest') {
    finalizedBy(tasks.named('stopTestEnvironment'))
}
```

A finalizer task is scheduled after the finalized task and runs even if that task fails. This is useful for resource cleanup. However, finalizers do not replace dependencies: if task B needs task A's output to execute, use `dependsOn`.

## 6. Modeling the Java Workflow as a Graph

Returning to the release example, the work can be divided into these stages:

1. **Verification:** compile and run required tests.
2. **Assembly:** build the JAR or deliverable artifact.
3. **Artifact verification:** validate that the produced artifact has the right format, name, and metadata.
4. **Publication:** publish the artifact to a repository or registry.
5. **Deployment:** roll out the selected artifact to the staging environment.
6. **Post-deployment verification:** verify the service after deployment.

A conceptual task graph could look like:

```mermaid
flowchart TD
    A[compile and resources] --> B[test]
    A --> C[package JAR]
    B --> D[verification complete]
    C --> E[verify artifact]
    D --> F[release candidate]
    E --> F
    F --> G[publish artifact]
    G --> H[deploy staging]
    H --> I[smoke test]
```

Not every task has to depend on the task immediately preceding it in a linear list. Relationships should reflect actual data flow and prerequisites. For instance, running tests and packaging the JAR can both depend on compiled classes. Without a strict technical reason, there is no need to force JAR packaging to wait for tests or vice versa. An aggregating `releaseCandidate` task can depend on both `check` and `jar`, ensuring both complete before considering the release candidate ready.

With the Java Plugin, the `releaseCandidate` example above already models the verification and packaging parts. Publishing and deploying steps depend on specific plugins, repositories, and infrastructure. When adding them, declare explicit dependencies so publishing does not run before the artifact is built and verified, and deployment references the exact published or selected artifact version.

Avoid stuffing external operations inside one giant `doLast` block just to recreate a manual command list. Use appropriate plugins or custom tasks with explicit inputs and outputs. For release and deployment actions that affect external systems, consider permissions, credentials, target environments, and pipeline approval gates.

## 7. Declaring Inputs and Outputs So Gradle Understands the Work

The task graph tells Gradle the task set and ordering. For Gradle to validate output freshness and avoid redundant re-execution, tasks also need to describe their **inputs** and **outputs**.

For example, a task that generates a report from source files can be defined as:

```groovy
abstract class GenerateSourceReport extends DefaultTask {
    @InputFiles
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract ConfigurableFileCollection getSourceFiles()

    @OutputFile
    abstract RegularFileProperty getReportFile()

    @TaskAction
    void generate() {
        File output = reportFile.get().asFile
        output.parentFile.mkdirs()
        output.text = sourceFiles.files
            .sort { it.path }
            .collect { it.name }
            .join(System.lineSeparator())
    }
}

tasks.register('generateSourceReport', GenerateSourceReport) {
    sourceFiles.from(fileTree('src/main/java') {
        include '**/*.java'
    })
    reportFile.set(layout.buildDirectory.file('reports/source-files.txt'))
}
```

This illustrates a custom task with inputs and outputs:

- `@InputFiles` informs Gradle which set of source files affects the output.
- `@PathSensitive(PathSensitivity.RELATIVE)` declares how file paths are considered when comparing inputs.
- `@OutputFile` tells Gradle which file the task generates.
- `@TaskAction` marks the method executing the task's work.
- `layout.buildDirectory` places output inside the project's build directory.

When inputs have not changed and outputs remain valid, Gradle can mark the task `UP-TO-DATE` and skip re-execution. When tasks fully declare inputs/outputs and meet build cache criteria, Gradle can also reuse cached outputs.

If a task reads a configuration file without declaring it as an input, Gradle may fail to detect that modifying that file requires re-running the task. If a task writes a file without declaring it as an output, Gradle struggles to track output state. Inputs and outputs are thus part of the work model, not decorative metadata.

One task's output can also serve as another task's input. In that case, wire data using Gradle properties and providers rather than guessing paths or duplicating configuration values in multiple places. Wiring outputs to inputs makes data flow and task dependencies explicit.

## 8. Choosing Appropriate Entry Points for Users and CI

After modeling tasks, provide meaningful entry points for build users. For example:

| Goal | Command to Use |
|---|---|
| Run only unit tests | `./gradlew test` |
| Run configured verification checks | `./gradlew check` |
| Build only the JAR | `./gradlew jar` |
| Verify and assemble artifacts | `./gradlew build` or a custom lifecycle task like `releaseCandidate` |
| List tasks in the project | `./gradlew tasks --all` |
| Preview the planned task graph without executing | `./gradlew releaseCandidate --dry-run` |

Entry points should reflect clear goals. A developer editing code might only need `test`; CI might run `check` or `build`; a release pipeline might invoke a dedicated lifecycle task before performing publish/deploy according to organizational policy.

Avoid making every task always depend on `clean`. `clean` deletes build outputs and typically negates incremental build and build cache benefits. Run `clean` only when stale generated state must be wiped or when there is a specific reason to rebuild outputs from scratch.

Having a single entry point also does not mean every environment shares one secret configuration. Credentials and deployment settings should be supplied through the CI environment's proper mechanism or secret manager, never hardcoded in build scripts.

## 9. Inspecting the Task Graph and Diagnosing Wrong Relationships

When migrating a manual workflow into a task graph, verify that Gradle interprets relationships as intended. Useful commands:

```bash
./gradlew tasks --all
./gradlew releaseCandidate --dry-run
./gradlew releaseCandidate --info
```

- `tasks --all` lists callable tasks, including tasks registered by plugins and the project.
- `--dry-run` displays tasks included in the execution plan without running their actions.
- `--info` provides additional details while Gradle configures and executes the build.

When inspecting output, ask:

1. Does the entry task pull all required prerequisites into the graph?
2. Is any task that only needs ordering mistakenly declared as a dependency?
3. Does any task appear twice because multiple dependency branches request it? A standard Gradle graph executes a task at most once per build invocation.
4. Are there circular relationships preventing graph ordering?
5. Was any task that should have run left out of the graph because only `mustRunAfter` or `shouldRunAfter` was used?
6. Are tasks that could run in parallel needlessly chained by dependencies?

Common symptoms:

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Packaging task runs, but the task generating its input artifact does not | Missing dependency or task inputs are not wired properly | Declare dependency relationships and wire inputs/outputs |
| Invoking task B expecting task A to run because of `mustRunAfter` | Confusing ordering with dependency | Use `dependsOn` if B genuinely requires A |
| A task runs first even though its output is not needed | Declared dependency solely to force ordering | Consider `mustRunAfter` or remove the relationship if unneeded |
| Gradle reports circular dependency | Dependency relationships form a cycle | Re-examine responsibilities and dependency directions of each task |
| Task re-runs every time even when inputs are unchanged | Missing or inaccurate input/output declarations, or non-deterministic action | Fully declare inputs/outputs and check action determinism |
| Slow build because unrelated tasks run sequentially | Unnecessary ordering/dependency edges or tasks not isolated | Keep only necessary relationships and ensure tasks are parallel-safe |

`--dry-run` is helpful for inspecting the graph, though it does not verify artifact contents or actual application behavior. To verify outputs, run the necessary steps in an appropriate environment and inspect the generated results.

## 10. Principles for Designing a Maintainable Task Graph

When designing or refactoring a build, apply these principles:

### Keep Each Task's Responsibility Clear

Task names, descriptions, inputs, and outputs should make it obvious what the task does. Split independent units of work so they can run and be diagnosed separately.

### Depend on Data Needs

If task B requires an artifact produced by A, model that relationship. Do not create dependencies just because an old manual checklist put A before B. Unnecessary dependencies slow builds down and limit parallel execution.

### Separate Lifecycle Tasks from Actionable Tasks

Lifecycle tasks group steps into a high-level goal. Actionable tasks generate or verify outputs. Separating the two roles gives users high-level commands while keeping small steps reusable.

### Declare Inputs and Outputs Completely

Gradle needs to know which data affects the outcome and where outputs are written. Accurate declarations enable incremental builds, status checks, and effective caching.

### Keep Tasks Deterministic Whenever Possible

Given identical inputs, a task should produce equivalent outputs. Avoid implicit reliance on current wall-clock time, arbitrary working directories, undeclared environment variables, or local machine state. If such values genuinely affect output, promote them into explicit configuration/inputs.

### Manage External Side Effects Deliberately

Uploading artifacts, publishing versions, and deploying modify external systems. Make target environments, versions, credentials, and execution gates explicit. Never let an ordinary build command accidentally publish or deploy just because someone wanted to compile and run tests.

### Prefer Built-in Tasks Before Writing New Ones

Gradle plugins already provide tasks with integrated inputs/outputs and dependencies. Leveraging them reduces custom build code and limits bugs.

## 11. Step-by-Step Migration Roadmap from Manual to Automated

You can migrate incrementally so existing work is not disrupted:

1. **Document the running workflow:** list commands, owners, inputs, outputs, and stop conditions for each step.
2. **Find existing tasks:** map operations to Gradle and active plugin tasks.
3. **Split missing work:** create custom tasks for uncovered steps, each with a focused responsibility.
4. **Describe inputs/outputs:** identify files, settings, and data affecting each task's result.
5. **Declare real dependencies:** connect data-producing tasks to data-consuming tasks using `dependsOn` or input/output providers.
6. **Add ordering relationships where needed:** use `mustRunAfter` or `shouldRunAfter` only when both tasks can be requested independently yet need a specific order.
7. **Add finalizers:** use `finalizedBy` for wrap-up tasks like stopping a temporary test environment or releasing resources.
8. **Create lifecycle tasks:** provide meaningful entry points such as `verify`, `releaseCandidate`, or goals matching team workflows.
9. **Inspect the graph:** use `tasks --all` and `--dry-run` to see which tasks are planned and their expected order.
10. **Integrate into CI:** have pipelines call stable entry points, retain logs and artifacts, and gate publish/deploy on environment rules.

You do not need to migrate the entire workflow in one pass. Start by replacing manual compile and test commands with standard tasks, then group them under a lifecycle task. Next, automate packaging, artifact verification, publishing, and deployment.

## 12. Closing Thoughts on Thinking in Task Graphs

When looking at a manual workflow, do not simply translate each command line into a task and chain them in numbered order. Ask what data each job needs, what result it produces, and whether the next job genuinely needs that result or merely needs to run afterward when both are selected.

If the downstream task needs the upstream task's output, model a dependency. If two tasks are independent yet require ordering, use an appropriate ordering relationship. If cleanup is required after a task ends, use a finalizer. If multiple tasks form a single goal, group them with a lifecycle task. Once inputs and outputs are thoroughly declared, Gradle can manage execution, skip redundant work, and parallelize safely.

As a result, the Java workflow becomes easy to invoke, observe, reuse, and integrate into CI/CD. Operators simply request the target goal; Gradle uses the task graph to determine the required work and execution order from the relationships declared in the build.
