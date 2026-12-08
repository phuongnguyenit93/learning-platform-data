# Parallel Execution Based on the Dependency Graph

Build tools can shorten build times by running independent pieces of work concurrently. However, not every task can run at an arbitrary moment. A compilation step may need outputs from code generation; a packaging step requires compiled classes; one module may depend on a library built by another module. The build tool must honor these relationships when scheduling work.

The foundational mechanism is the **dependency graph**. Each task or module is a node. Dependency relationships determine which nodes must finish before others. Nodes that are ready and unconstrained by ordering relative to one another can execute in parallel if the build tool, plugins, and system resources allow.

~~~text
                 build
                /     \
               v       v
            check    assemble
              |         |
              v         v
             test      jar
              |         |
              v         v
        testClasses   classes
~~~

In this diagram, branches with dependency relationships must wait for the right inputs. If two branches are independent of each other, the build tool can execute them concurrently. The task graph governs what is permitted to run; the scheduler and worker limits govern actual concurrency.

This lesson focuses on how build tools schedule work using the dependency graph, how to enable and tune parallel execution in Gradle and Maven, and the requirements for avoiding race conditions, overwritten outputs, and unstable build results.

## 1. Why Do Build Tools Need a Dependency Graph?

A build command typically requires multiple pieces of work. For instance, to produce an application JAR, the build tool may need to:

1. Compile Java source files.
2. Process and copy resources.
3. Compile test sources.
4. Run tests.
5. Package classes and resources into a JAR.
6. Generate reports or additional artifacts.

Some tasks directly depend on others. Java classes cannot be packaged before those classes are compiled. Yet an independent documentation check task can run alongside a test task if they do not contend over shared resources.

If a build tool simply executed every task in a fixed linear list, substantial time could be wasted while CPU or I/O sits idle. If it ran all tasks simultaneously without respecting dependencies, results could be wrong because a task reads a file before the producing task finishes creating it.

The dependency graph satisfies two requirements:

- Enforcing mandatory ordering between dependent tasks.
- Allowing concurrent execution of independent tasks when resources are available.

## 2. What Is a Dependency Graph?

A dependency graph is a model representing tasks and the relationships between them.

- **Node:** a task, module, or unit of work.
- **Dependency edge:** a relationship indicating one node requires results from another.
- **Ready node:** all of its mandatory dependencies have completed.
- **Completed node:** work has finished with a status recorded by the build tool.
- **Directed Acyclic Graph (DAG):** a graph with no dependency path leading back to the starting node itself.

~~~text
compileCore ───────┐
                   v
               compileApp ──────┐
                                 v
                              package
                                 ^
                                 |
processResources ───────────────┘
~~~

The `package` task requires `compileApp` and `processResources`. `compileApp` in turn requires `compileCore`. Thus, `package` is not ready until its required dependencies complete.

A valid graph contains no dependency cycles. If task A needs task B and task B needs task A, the build tool cannot find a valid execution order. Gradle typically reports a circular dependency error during planning; the Maven reactor likewise cannot compute a valid module build order when a cycle exists between projects.

### A Dependency Edge Does Not Necessarily Mean Immediate Sequential Execution

If task B depends on task A, it means B must wait for A to finish. It does not mean B must start the instant A finishes. The build tool may execute another ready task before B, depending on scheduling and resources.

Example:

~~~text
       A
      / \
     v   v
     B   C
      \ /
       v
       D
~~~

A must finish before B and C. B and C are independent, so they can run concurrently. D must wait for both B and C. If C finishes before B, D still must wait for B.

## 3. How the Scheduler Selects Runnable Tasks

A build tool generally performs the following conceptual steps:

1. Receive target tasks or lifecycle phases from the user's command.
2. Traverse dependencies to construct the full graph.
3. Validate that the graph is valid and acyclic.
4. Identify tasks whose dependencies are complete.
5. Select ready tasks according to ordering and resource limits.
6. When a task completes, update the graph and add newly ready tasks to the ready set.
7. Continue until all tasks in the graph complete or the build fails/is cancelled.

~~~text
Time 1: A is ready
             |
             v
           [A]

Time 2: A finishes, B and C become ready together
             |
             +--------+
             v        v
            [B]      [C]

Time 3: B and C finish, D is ready
             |
             v
            [D]
~~~

This is an illustrative model, not a guarantee of thread counts or log ordering in a specific build. Plugins, task types, worker limits, and up-to-date/cache states can alter which work actually executes.

### Tasks in the Graph Do Not Necessarily Execute Actions

A task may be included in the graph yet be marked up-to-date, restored from cache, no-source, or skipped. In that case, the build tool still handles the task's state in the plan without executing its full action.

Consequently, the number of tasks listed in the graph does not equal the number of tasks actively consuming CPU at the same time.

### How Task Failures Affect the Graph

If a task fails, dependent tasks requiring its outputs normally cannot proceed. Independent branches may have already run or may continue depending on fail-fast behavior, configuration, and the build tool. Do not rely on an independent task always completing after another task fails; inspect task statuses and logs for that build.

## 4. Data Dependencies vs. Ordering Dependencies

A build script must accurately express why one task must wait for another.

A **data dependency** means task B needs outputs produced by task A. This is typically a true dependency relationship.

An **ordering dependency** means task B only needs to run after A if both have already been selected into the build graph. This relationship does not require A to be executed.

In Gradle, common mechanisms include:

| Mechanism | Effect | Automatically Adds Referenced Task to Graph? |
|---|---|---|
| `dependsOn` | Requires the dependency to finish before the current task. | Yes. |
| `mustRunAfter` | If both tasks are selected, the current task must run after the other. | No. |
| `shouldRunAfter` | If both are selected, prefers that order when possible. | No. |
| `finalizedBy` | Registers a finalizer task to run after the finalized task. | Yes, when the main task is selected. |

Example:

~~~groovy
tasks.register('generateConfig') {
    // Creates config file build/generated/app.yml
}

tasks.register('packageApp') {
    dependsOn tasks.named('generateConfig')
}
~~~

`packageApp` needs the file generated by `generateConfig`, so it uses `dependsOn`. Using only `mustRunAfter` would allow Gradle to run `packageApp` without running `generateConfig` when `generateConfig` was not otherwise requested in the graph.

Ordering rule example:

~~~groovy
tasks.named('publishReport') {
    mustRunAfter tasks.named('test')
}
~~~

This rule only orders execution if both `test` and `publishReport` are in the graph. It does not cause running `publishReport` to automatically run `test`.

### Why Incorrect Relationship Declarations Break Correctness

If task B reads a file produced by task A without declaring a dependency or proper output provider, the build tool may treat B as independent. Under parallel execution, B can start before the file exists or read a stale version. The build may intermittently succeed or fail depending on scheduling timing.

Declare true data relationships. Never use an ordering rule merely to make logs look ordered when tasks actually consume each other's outputs.

## 5. Gradle: Parallel Execution Across Projects

Gradle constructs a task graph for the build. In multi-project builds, one way to increase parallelism is allowing tasks belonging to different projects to run concurrently.

By default, inter-project parallel execution is disabled. It can be enabled via command line:

~~~shell
./gradlew build --parallel
~~~

On Windows:

~~~powershell
.\gradlew.bat build --parallel
~~~

Or set in `gradle.properties`:

~~~properties
org.gradle.parallel=true
~~~

When enabled, Gradle can run ready tasks from different projects concurrently, provided dependency relationships and execution constraints permit.

### Limiting Worker Count

Use `--max-workers` to cap the number of workers used:

~~~shell
./gradlew build --parallel --max-workers=4
~~~

This can be configured in `gradle.properties`:

~~~properties
org.gradle.parallel=true
org.gradle.workers.max=4
~~~

The worker limit is an execution resource cap, not a requirement that Gradle always run that exact number of tasks. If the graph has only one ready task, only one task can run. If tasks are blocked by dependencies or shared resources, active workers may be below the limit.

### Multi-Project Example

Suppose a repository has three modules:

~~~text
workspace/
├── settings.gradle
├── api/
│   └── build.gradle
├── service/
│   └── build.gradle
└── web/
    └── build.gradle
~~~

Modules `service` and `web` both depend on `api`:

~~~groovy
// service/build.gradle
dependencies {
    implementation project(':api')
}
~~~

~~~groovy
// web/build.gradle
dependencies {
    implementation project(':api')
}
~~~

You can request building both application modules:

~~~shell
./gradlew :service:build :web:build --parallel --max-workers=4
~~~

Gradle must complete required tasks in `api` before tasks depending on its outputs. Once the shared dependency is ready, independent branches of `service` and `web` can execute concurrently.

~~~text
             api:classes
               /    \
              v      v
    service:compile  web:compile
              |      |
              v      v
        service:test web:test
              |      |
              v      v
        service:jar  web:jar
~~~

The diagram omits internal Java plugin tasks, yet illustrates the principle: two mutually independent modules can run in parallel once shared outputs are ready.

### Tasks in the Same Project vs. Different Projects

The `--parallel` option mainly allows Gradle to execute tasks concurrently across projects. Do not assume every task inside the same project automatically runs in parallel. If a task processes many independent work units internally, the task author can use the Worker API or a separate parallel mechanism.

These are two distinct layers of parallelism:

- **Project/task parallelism:** multiple tasks across different projects run concurrently.
- **Work-item parallelism:** a single task splits work into units and submits them to workers for concurrent processing.

## 6. Gradle Worker API and Work Inside a Task

A task may iterate over many files or data items. If processed sequentially, a single task can become a bottleneck even when work units are independent.

The Gradle Worker API allows task authors to submit work units to a worker queue. Gradle manages execution and caps concurrency based on worker leases and build configuration.

Conceptual example:

~~~text
Task: processResources
       |
       +----> Work item A
       |
       +----> Work item B
       |
       +----> Work item C
       |
       +----> Work item D

Independent work items can be processed concurrently.
~~~

The Worker API offers different isolation modes:

- **No isolation:** workers share the classloader environment with build logic. Suitable when work actions are safe with shared state.
- **Classloader isolation:** workers get separate classloaders, useful for isolating classpaths or static state.
- **Process isolation:** workers run in separate processes, offering stronger isolation at higher startup and memory cost.

Task authors must design each work item's inputs/outputs cleanly. If multiple workers write the same file or share unsynchronized mutable state, race conditions still happen even though Gradle manages the worker queue.

### The Worker API Does Not Automatically Make Tasks Safe

The Worker API handles scheduling and work isolation. It cannot determine whether data can be safely shared. Task authors must ensure:

- Each work item receives only its own inputs.
- Work items do not overwrite each other's outputs.
- No unsafe mutable static state is used.
- Shared resources have synchronization or concurrency limits.
- Outputs are declared so Gradle can track them.

If the workload is not large enough or must wait on a serialized service, spawning many workers can slow down the build.

## 7. Parallelizing Tests in Gradle

The `Test` task can execute tests in separate JVM forks. This is a separate layer of parallelism from Gradle running multiple project tasks concurrently.

Example:

~~~groovy
tasks.test {
    maxParallelForks = 2
}
~~~

This setting allows up to two forked test processes concurrently for the `test` task. The default is normally one process. The test framework inside each process may also have its own parallel execution mechanism.

If both layers are enabled, total concurrency can be higher than expected. For example, Gradle runs two `Test` tasks across two projects concurrently, and each task forks two JVMs. Up to four test JVMs may be active simultaneously, excluding other workers.

### Parallel Tests and Shared Data

Tests may not be independent if they concurrently:

- Write to the same database schema.
- Bind the same fixed port.
- Write to the same temporary file or output directory.
- Modify the same configuration file.
- Share accounts or state in an external service.
- Depend on execution order or data created by a prior test.

Before raising `maxParallelForks`, ensure tests are independent or give each process its own namespace/database/files/ports.

### Parallel Execution in JUnit

JUnit Jupiter supports configuring parallel execution. This is a test framework setting, not Gradle's `--parallel` option. It can be enabled via JUnit Platform configuration and execution modes matching the JUnit version in use.

When combining JUnit parallel tests with multiple Gradle JVM forks, account for total concurrency. Start with one layer of parallelism, measure duration and resource usage, then scale up gradually.

## 8. Maven: Parallelizing the Multi-Module Reactor

Maven uses a reactor model to build multiple modules in a multi-module project. The reactor reads inter-module dependency relationships, computes a valid build order, and can execute independent modules concurrently.

Use the `-T` option to enable multi-threaded reactor builds.

~~~shell
mvn -T 4 clean verify
~~~

This command instructs Maven to use up to four threads for the reactor build.

You can specify threads relative to core count:

~~~shell
mvn -T 1C clean verify
~~~

`1C` requests one thread per CPU core detected by Maven. Multipliers such as `1.5C` can be tested, though you should measure actual load and avoid oversubscribing CPU-limited machines or CI runners.

### Multi-Module Maven Example

Structure:

~~~text
parent/
├── pom.xml
├── api/
│   └── pom.xml
├── service/
│   └── pom.xml
└── web/
    └── pom.xml
~~~

Parent POM declares modules:

~~~xml
<modules>
    <module>api</module>
    <module>service</module>
    <module>web</module>
</modules>
~~~

`service` and `web` declare dependencies on `api`. The reactor must build `api` before modules needing its artifact. Afterward, `service` and `web` can build concurrently if no other dependencies exist.

~~~shell
mvn -T 1C clean verify
~~~

Maven still respects dependency order. A parallel reactor does not mean every module runs at once or bypasses dependency ordering.

### Selecting a Specific Subset of Modules

Maven supports selecting projects in the reactor:

~~~shell
mvn -pl service,web -am -T 1C verify
~~~

- `-pl` selects projects to build.
- `-am` tells Maven to also build projects in the reactor that the selected projects depend on.
- `-amd` can be used to include projects that depend on the specified projects.

For example, selecting only `api` with `-amd` can include downstream modules depending on `api`. Check the reactor summary to confirm exact modules built.

## 9. Plugin Thread Safety in Maven

Maven's parallel reactor can build modules concurrently, provided plugin goals are safe when invoked concurrently across projects.

A plugin goal marked thread-safe indicates the plugin author declares the goal can execute concurrently in a reactor under the plugin's contract. If a plugin does not declare thread safety, Maven may emit warnings during parallel builds.

Keep in mind:

- A thread-safety warning does not guarantee the build will fail, yet it is a signal to investigate.
- Do not ignore warnings if the plugin writes to shared files or mutates global state.
- Upgrade the plugin to a thread-safe version if available.
- Review plugin documentation and issues/release notes.
- If a plugin is unsafe, run sequentially or isolate the conflicting work.

### Per-Module Isolated Outputs

Plugins should write outputs into the corresponding module's build directory, typically `target/`. Multiple modules should not write to a single file in a shared directory without coordination.

If a plugin uses temporary files, name them per module/build execution or use safe temp-file APIs. If a plugin connects to an external service, determine concurrency limits and whether data can be shared.

## 10. Why Parallel Builds Are Sometimes Not Faster

Parallelism does not guarantee build time scales inversely with worker count. Several limits apply:

- **Critical path:** the longest dependency chain still executes sequentially.
- **Sequential work:** some tasks or modules lack independent work to run concurrently.
- **CPU contention:** too many workers competing for CPU increases context switching.
- **Memory pressure:** concurrent compiler/test JVMs can exhaust RAM or trigger heavy GC.
- **Disk I/O:** concurrent reads/writes compete for storage bandwidth.
- **Network:** concurrent dependency downloads or external service calls may hit limits.
- **Synchronization:** locks and shared resources force tasks to wait.
- **Startup overhead:** creating processes, JVMs, or workers adds significant cost.

A simple measurement model:

~~~text
Speedup = Sequential build time / Parallel build time
~~~

If a sequential build takes 10 minutes and a parallel build takes 6 minutes, speedup is roughly 1.67x. Do not expect four workers to automatically make a build four times faster.

### The Critical Path Sets the Speed Limit

If one chain of tasks dominates duration and all subsequent tasks depend on it, adding workers will not shorten that chain. To improve it, optimize tasks on the critical path, remove unneeded work, or split independent processing.

### Balancing CPU and Memory

Compilers, test JVMs, and worker processes all consume memory. A machine with many CPU cores but low RAM may slow down or hit OOM when running too many concurrent tasks. Measure CPU, RAM, disk, and task durations before raising limits.

## 11. Race Conditions and Shared Outputs

A race condition occurs when results depend on the timing or order in which concurrent tasks access shared data.

Example of two tasks writing the same file:

~~~text
Task A ───────┐
              ├──> build/generated/version.txt
Task B ───────┘
~~~

If both write the file simultaneously, the final content may depend on which finishes last, or writes may interleave. A build tool cannot automatically infer that a shared output is unsafe if the build script does not model or protect that resource.

### Safe Design Practices

- Give each task its own output directory/file.
- Have tasks write only to their declared outputs.
- Read outputs via providers/dependencies of the producing task.
- Avoid shared temporary directories with fixed filenames across multiple workers.
- Never rely on undeclared execution order.
- Use locks or build services when sharing a resource is genuinely unavoidable.
- Isolate test data and external resources.

### Shared Build Service in Gradle

A Gradle Build Service can manage a shared resource across multiple tasks, such as a service connection client or rate-limiting API calls. The service can declare maximum parallel usages to control access.

This is cleaner than creating a global static variable in build logic. Still, the service must be designed with a clear lifecycle, synchronization, and resource limits.

### Do Not Rely on Log Ordering

When tasks run in parallel, logs from multiple tasks interleave. Log line order does not necessarily reflect dependency order or root causes. Use task names, timestamps, build scans, or task-specific logs to investigate.

## 12. Rules for Parallel-Safe Tasks

A task runs reliably in parallel when it meets these conditions:

1. Task inputs are declared and not mutated while the task runs.
2. Task outputs have isolated locations or synchronized writes.
3. The task does not rely on shared mutable global state.
4. All data dependencies are modeled via task dependencies or provider wiring.
5. External resources have explicit concurrency limits and timeouts.
6. The task does not depend on accidental ordering of independent tasks.
7. Plugins support thread safety for how they are used.
8. Tests do not share state that alters outcomes.

### Task Configuration vs. Task Execution

Gradle has a configuration phase to configure projects/tasks and an execution phase to run task actions. Do not mutate project configuration arbitrarily from task actions, especially when configuration cache or isolation features are enabled. Modern build logic should pass data via task properties and providers.

Parallel task execution is an execution-phase concern. Configuration cache and isolated projects are separate mechanisms targeting configuration speed/isolation; they are not synonyms for task parallelism.

## 13. How Maven and Gradle Differ in Parallelism Scope

| Aspect | Gradle | Maven |
|---|---|---|
| Scheduling model | Task graph | Reactor graph and lifecycle/plugin goals |
| Primary unit of parallelism | Tasks across projects; work items via Worker API; test forks | Independent modules in the reactor |
| Enabling parallelism | `--parallel` or `org.gradle.parallel=true` | `-T 4` or `-T 1C` |
| Concurrency limit | `--max-workers` or `org.gradle.workers.max` | Thread count in `-T` |
| Dependency relationships | `dependsOn` and project dependencies | Module dependencies in the reactor |
| Safety conditions | Tasks/plugins do not contend over state and outputs | Plugin goals must support thread safety |
| Test parallelism | Test forks and test framework parallel settings | Surefire/Failsafe forks and framework settings |
| Observability | Task graph, logs, build scans | Reactor build order, thread logs, plugin warnings |

Do not compare `--parallel` directly to `-T` as though they control the exact same unit of work. Gradle task graphs and the Maven reactor have different structures. Identify whether the bottleneck is at the module, task, test process, or work-item level before picking options.

## 14. Observing and Diagnosing Parallel Execution

### Gradle

Inspect the task graph in dry-run mode:

~~~shell
./gradlew build --dry-run
~~~

Run with parallel execution and detailed logging:

~~~shell
./gradlew build --parallel --max-workers=4 --info
~~~

Use `--scan` if your organization permits creating and sharing Build Scans. Build Scans show task timing, dependencies, workers, and bottlenecks. Check data policies before publishing scans externally.

In multi-project builds, use task paths to narrow scope:

~~~shell
./gradlew :service:build :web:build --parallel --max-workers=4
~~~

To determine which tasks are waiting, inspect the graph and logs; do not infer solely from when log lines appear.

### Maven

Run the reactor in parallel with logs:

~~~shell
mvn -T 4 -Dstyle.color=never clean verify
~~~

Maven displays reactor build order and summary information. Watch for non-thread-safe plugin warnings, shared-file write errors, and failing modules.

Limit reactor projects with `-pl` and include dependencies/dependents with `-am` or `-amd`. Read the reactor summary to see exactly which modules built.

### Comparing Sequential and Parallel Runs

To measure effectiveness, use the same commit, JDK, dependency state, and equivalent build command. Run multiple times if caches or I/O vary. Record:

- Total time.
- Duration of major tasks/modules.
- Peak CPU and memory.
- Number of active workers/processes.
- Concurrency errors or warnings.
- Cache and dependency resolution state.

Do not compare a first run downloading all dependencies against a second cached run and attribute the entire difference to parallelism.

## 15. Increasing Parallelism Incrementally

A safe practice:

1. Run sequentially to establish a baseline.
2. Inspect the graph and identify independent branches.
3. Enable parallel execution with a small worker limit.
4. Re-run tests and inspect outputs.
5. Increase workers step by step if CPU/RAM headroom remains.
6. If intermittent failures appear, reduce concurrency and locate shared resources.
7. Keep only the concurrency level that delivers stable gains.

Gradle example:

~~~shell
./gradlew clean test --max-workers=2
./gradlew clean test --parallel --max-workers=2
./gradlew clean test --parallel --max-workers=4
~~~

Maven example:

~~~shell
mvn clean verify
mvn -T 2 clean verify
mvn -T 1C clean verify
~~~

These commands illustrate how to measure. Never run them concurrently on the same working directory since they may delete or write the same outputs. Run sequentially and ensure each measurement starts from equivalent input state.

## 16. Cases Where Parallelism Should Be Restricted or Disabled

Some workloads should run sequentially or with capped concurrency:

- Database migrations targeting the same schema.
- Integration tests sharing data or fixed ports.
- Legacy plugins writing to a single shared output file.
- License/build tools allowing only one active session.
- Publishing the same artifact/version to a repository.
- Tasks modifying the same generated file.
- External services with low rate limits.
- Build runners with tight memory limits.

You do not necessarily have to disable parallelism for the entire build. You can isolate conflicting tasks, use a concurrency-limiting service, provision separate databases/schemas, or apply proper ordering/dependency rules.

If you must use `mustRunAfter` to prevent two tasks from colliding, verify whether both actually appear together in the graph. If task B needs task A to run every time B is requested, `dependsOn` or a data dependency is more appropriate.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Enabling `--parallel` means every task runs simultaneously | Only ready, unconstrained tasks can run concurrently; worker limits and resources further bound concurrency. |
| Independent tasks in logs must always appear in one fixed order | Order can vary across runs; never rely on log order without declared dependencies. |
| `mustRunAfter` equals `dependsOn` | `mustRunAfter` only orders tasks already in the graph; `dependsOn` adds the dependency to the graph. |
| `--max-workers=4` guarantees four tasks run at once | It is an upper bound, not a mandatory concurrency count. |
| Gradle `--parallel` and Maven `-T` control the exact same scope | Gradle primarily parallelizes tasks across projects; Maven parallelizes reactor modules. |
| Every task is safe to run in parallel | Shared state, outputs, and external resources can cause race conditions. |
| Worker API makes code automatically thread-safe | Task authors must still design safe inputs/outputs and state. |
| Builds get faster by raising workers indefinitely | CPU, memory, disk, network, and the critical path bound speed. |
| Maven `-T` is always safe for all plugins | Plugin goals must support thread safety; warnings must be reviewed. |
| Test parallelism is the same as project parallelism | Test forks/framework concurrency are separate layers that can multiply total concurrency. |
| If a task is in the graph, it always executes its action | Tasks can be up-to-date, from-cache, no-source, or skipped. |
| If a sequential build passes, a parallel build will definitely pass | Parallel execution can expose race conditions and missing ordering assumptions. |

## 18. Investigation Workflow for Parallel-Only Failures

If a build passes sequentially yet fails in parallel, investigate in order:

1. Record the exact commit, wrapper version, JDK, and command.
2. Identify the first task/module that failed.
3. Check which files that task reads and writes.
4. Check whether another task reads/writes the same output or resource.
5. Check for missing dependency edges.
6. Check for plugin thread-safety warnings.
7. Check whether tests share databases, ports, files, or accounts.
8. Lower worker count to see if the failure correlates with concurrency.
9. Re-run with detailed logging and identical inputs.
10. Fix the dependency model or isolate resources, then re-enable parallelism to verify.

### Example: Overwritten Generated File

Two tasks `generateA` and `generateB` both write `build/generated/config.json`. Sequential builds may consistently produce whichever ran last. In parallel, the file may get interleaved writes or unpredictable contents.

The fix is giving each task its own output, followed by an aggregator task that reads both outputs to produce the final file. If a single shared file is genuinely required, one task must own that output or a designed coordination mechanism must govern writes.

### Example: Integration Tests Sharing a Database

Two test suites truncate tables or insert records with the same IDs. Running concurrently, one suite may delete data the other is asserting against. Solutions include assigning separate schemas/databases per worker, using isolated test data, or limiting concurrency for that test group.

## 19. Practice Exercise

Practice on a multi-project build with at least three modules:

1. Create modules `api`, `service`, and `web`.
2. Declare `service` and `web` as depending on `api`.
3. Run a sequential build and record its duration.
4. Run Gradle with `--parallel` and limit `--max-workers=2`.
5. Inspect the task graph and identify branches that can run concurrently.
6. Increase workers to 4 if the machine has sufficient CPU/RAM, then compare duration and resource usage.
7. Create a custom task with its own output, then declare a dependency for a consuming task.
8. Experiment with two tasks writing the same file in a sandbox to observe a race condition; then redesign with separate outputs and an aggregator task.
9. Enable a small amount of test fork concurrency and verify tests do not share conflicting data.
10. If using a Maven multi-module project, run sequentially and then with `-T 2` or `-T 1C`; read plugin thread-safety warnings and the reactor summary.
11. Record the critical path, expensive tasks/modules, and stable concurrency level.
12. Document team guidelines for suitable parallelism levels on developer machines and CI runners.

After this exercise, you should be able to explain how the task graph enforces mandatory ordering, why independent branches can run concurrently, how to enable/cap parallel execution in Gradle and Maven, and why thread safety and output isolation matter.

## 20. Criteria for Using Parallel Execution in a Project

A sound parallel configuration satisfies these criteria:

- The dependency graph accurately models all data relationships.
- Independent tasks/modules can run concurrently without output contention.
- Plugins and custom tasks are safe for the chosen execution mode.
- Tests do not depend on ordering or unisolated shared data.
- CPU, memory, disk, and network support the concurrency level.
- Builds remain correct and deterministic across repeated runs.
- Actual build times are measured in an equivalent environment.
- CI and developer machines use worker settings suited to each environment's resources.

Parallelism is a way to exploit independent work already modeled accurately in the build graph. If the graph lacks dependencies or tasks share mutable state unsafely, adding workers only makes bugs appear faster and less predictably. Model relationships accurately first, then raise concurrency and measure results.
