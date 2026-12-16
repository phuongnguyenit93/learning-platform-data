# Detecting Cycles, Hidden Inputs, and Under-Declared Dependencies in Tasks

A declarative build describes the tasks to perform, the data they read, the results they produce, and the dependency relationships between tasks. The build engine relies on that model to construct the graph, determine valid ordering, skip up-to-date work, run in parallel, and reuse results from the build cache.

These capabilities are trustworthy only when the graph and input/output contracts accurately reflect actual work. A cycle in the graph prevents the engine from finding a valid execution order. A task reading files, environment variables, or network data without declaring them keeps the engine from knowing when to re-run. A task creating files without declaring outputs can cause downstream tasks to run prematurely, miss updates, or consume stale results.

This lesson focuses on three common classes of defects:

- **Dependency cycles:** tasks or modules depend on one another in a loop.
- **Hidden inputs:** outcomes depend on data outside the contract that the build engine does not track.
- **Under-declared dependencies:** missing edges between producers and consumers, or incomplete task input/output declarations.

The goal is constructing a schedulable graph, a complete task contract, and a reproducible build. The engine can safely optimize only what is explicitly described.

## 1. What Does a Build Graph Describe?

A build typically consists of multiple tasks/actions, such as:

- Compiling sources.
- Generating code from schemas.
- Copying resources.
- Running tests.
- Packaging artifacts.
- Building container images.
- Running formatting checks or static analysis.

One task may need another task's output. For instance, packaging requires class files produced by compilation; testing requires class files and test resources; container images require packaged artifacts.

We model:

- **Node:** a task or an action.
- **Edge:** a dependency relationship between two nodes.
- **Input:** data read by a task.
- **Output:** data produced by a task.
- **Execution order:** the order selected by the engine to satisfy dependencies.

Example:

~~~text
compile
   |
   v
test
   |
   v
package
   |
   v
container-image
~~~

If `package` requires `test` to pass before packaging, an edge from `test` to `package` expresses that relationship. The engine does not need to run every task in command-line order; it can run independent branches in parallel, provided no dependency is violated.

### 1.1. Directed Acyclic Graphs (DAGs)

Build graphs generally must be DAGs (Directed Acyclic Graphs):

- Directed: each edge has a direction.
- Acyclic: no path returns to its starting node.
- Graph: composed of nodes and edges.

If A requires B to finish first, this can be represented by the edge B → A, meaning B is a prerequisite of A.

A DAG always has at least one topological order: a linear ordering in which every prerequisite appears before the task that depends on it.

Example:

~~~text
          compile-main
          /          \
         v            v
      unit-test    package-docs
         \            /
          v          v
             verify
~~~

`unit-test` and `package-docs` can run in parallel after `compile-main`. `verify` runs only after both branches finish.

### 1.2. A Graph Is a Scheduling Model, Not a Command List

A sequential script might say:

~~~text
1. compile
2. test
3. package
4. build-image
~~~

A build graph describes relationships:

- `test` needs `compile` outputs.
- `package` needs `compile` outputs and may require `test` to pass by policy.
- `build-image` needs the `package` artifact.

If two tasks do not depend on each other, the engine can execute them concurrently. If a task is invoked directly while a prerequisite has not run, the engine can still pull the prerequisite into the graph.

This is the essence of declarative builds: describing relationships and data contracts so the engine schedules execution, rather than hand-coding the entire orchestration sequence.

## 2. Dependency Types to Distinguish

The word "dependency" is often used for several distinct concepts. Without distinguishing them, graphs can end up missing edges or adding unnecessary ones.

| Relationship | Meaning | Example |
|---|---|---|
| Task dependency | Task B needs task A to complete | `package` depends on `compile` |
| Data dependency | Task B reads outputs created by A | `verify` reads `generated-index.json` |
| Ordering constraint | A must run before B if both are selected | `publish` runs after `test` |
| Module/project dependency | A module uses another module's API or artifact | `app` depends on `core` |
| Tool/plugin dependency | Build needs a specific compiler or plugin | Java toolchain, code generator |
| External dependency | Build needs an external library or artifact | Maven/Gradle dependency |

A data dependency typically needs to be expressed as a task dependency so the engine knows the producer must run before the consumer. Yet not every ordering requirement is a data dependency.

### 2.1. Data Dependencies

Suppose `generateSchema` produces `schema.json`, and `validateSchema` reads that file. The true relationship is that `validateSchema` needs `generateSchema`'s output.

Merely specifying the file path inside `validateSchema` without linking to the producer leaves the engine unaware that `generateSchema` must run first.

### 2.2. Ordering Constraints

Sometimes two tasks exchange no files yet require ordering for workflow reasons:

- Tests must finish before publishing.
- Cleanup must run after packaging.
- A reporting task must run last.

Ordering constraints only specify order among tasks already included in the graph. They do not necessarily pull prerequisite tasks into the graph.

### 2.3. Module Dependencies Differ from Task Dependencies

A Java module can depend on another module's API. That relationship affects compile classpaths, module graphs, and build order.

The task graph, meanwhile, describes actions such as compile, test, and package. The two graphs are related but not identical.

For example, module `app` depends on module `core`. The build tool can infer that compiling `app` requires `core`'s artifacts/classes. However, a module dependency does not mean every task of `core` must run before every task of `app`.

## 3. What Is a Dependency Cycle?

A cycle occurs when a node depends directly or indirectly on itself.

Simple example:

~~~text
A -> B -> C -> A
~~~

If A needs B, B needs C, and C needs A, no node can start while satisfying all relationships.

Build example:

- `compile-app` needs `generated-api`.
- `generate-api` needs `compile-app` to load a class.
- The two tasks form a dependency cycle.

Another example at the module level:

~~~text
web-module -> domain-module
domain-module -> persistence-module
persistence-module -> web-module
~~~

This is a module dependency cycle. Splitting packages differently will not resolve it if module dependencies still loop.

### 3.1. Direct and Indirect Cycles

Direct cycle:

~~~text
A -> A
~~~

A task declares itself as a prerequisite.

Indirect cycle:

~~~text
A -> B -> C -> D -> B
~~~

A leads into a loop among B, C, and D. Node A is not necessarily part of the cycle; the cycle itself is the strongly connected component comprising B, C, and D.

### 3.2. Why Is There No Topological Order?

Suppose A needs B first, B needs C first, and C needs A first.

- To start A, wait for B.
- To start B, wait for C.
- To start C, wait for A.

No node has indegree 0 within the cycle. Consequently, no topological ordering covers the entire graph.

A build engine can detect the loop and report a dependency cycle instead of picking an arbitrary order. Running in an arbitrary order would violate the contracts declared by the build.

## 4. Detecting Cycles in a Graph

There are two common algorithms for cycle detection in directed graphs: DFS with visit states and Kahn's algorithm based on indegrees. Both have linear time complexity in the number of nodes and edges, i.e., $O(V + E)$.

### 4.1. Three-Color DFS

Each node can be marked:

- `WHITE`: unvisited.
- `GRAY`: currently on the active DFS path.
- `BLACK`: completely explored.

When DFS encounters a `GRAY` node, an edge points back to a node currently on the stack; that is a cycle.

Pseudo-code:

~~~text
visit(node):
    mark node GRAY

    for each neighbor:
        if neighbor is GRAY:
            report cycle
        else if neighbor is WHITE:
            visit(neighbor)

    mark node BLACK
~~~

To print the cycle path, the algorithm can track parent pointers or the current stack. Good diagnostics show the chain forming the loop, for example:

~~~text
compileApp
  -> generateApi
  -> compileSupport
  -> compileApp
~~~

### 4.2. Kahn's Algorithm

Kahn's algorithm:

1. Compute the indegree of every node.
2. Enqueue all nodes with indegree 0.
3. Dequeue a node and append it to the output order.
4. Decrement the indegree of each node dependent on it.
5. Whenever a node's indegree reaches 0, enqueue it.
6. Repeat until the queue is empty.

If the number of nodes in the output order is less than the total initial node count, the graph contains a cycle.

~~~text
queue = all nodes with indegree 0
ordered = []

while queue is not empty:
    node = queue.remove()
    ordered.add(node)

    for each dependent of node:
        indegree[dependent] -= 1
        if indegree[dependent] == 0:
            queue.add(dependent)

if ordered.size != nodeCount:
    report cycle
~~~

Kahn's algorithm is useful for finding a topological order. DFS is often convenient for tracing a specific cycle path.

### 4.3. Strongly Connected Components

If you need to find all cyclic regions, you can use strongly connected components (SCC) algorithms such as Tarjan's or Kosaraju's.

A strongly connected component with two or more nodes forms a cycle. A single node also forms a cycle if it has a self-loop.

SCCs help report multiple cyclic dependency groups across a large graph instead of stopping at the first cycle encountered.

## 5. Distinguishing Task Graph Cycles, Module Graph Cycles, and Runtime Call Cycles

Not every circular reference is a build error.

### 5.1. Task Graph Cycles

For example, a `compile` task needs a `generate` task, yet `generate` depends on `compile`. The build engine cannot schedule the two tasks.

### 5.2. Module/Build Dependency Cycles

Module A depends on B's artifact, while B depends on A's artifact. The build reactor or module graph cannot determine a valid build order.

Some systems allow mutual type references between classes in the same module; that is not the same as a module dependency cycle. The problem arises when separate build units cyclically require one another's artifacts.

### 5.3. Cycles in Source Code

Two classes in the same module can reference each other:

~~~java
class Customer {
    private List<Order> orders;
}

class Order {
    private Customer customer;
}
~~~

This is a data-type relationship within source code, not necessarily a task graph cycle. The compiler can compile them together in the same compilation unit/module.

However, circular references across modules or packages can signal bidirectional coupling in domain design and complicate modularization.

### 5.4. Runtime Call Cycles

Service A calling B while B calls A may be a runtime call cycle. It can cause recursion or coupling, but does not mean the build graph has a cycle.

Identify the exact graph under analysis: task, module, artifact, type, or runtime calls.

## 6. Common Causes of Cycles

- Two tasks declare `dependsOn` on each other.
- An aggregation task and a child task depend on each other.
- A generator needs compile outputs while compilation needs generator outputs.
- Two modules import and build each other's artifacts.
- Plugins add hidden dependencies between tasks managed by multiple plugins.
- A cleanup task is configured as a prerequisite of a task regenerating that very output.
- Splitting modules by package without splitting dependency direction cleanly.
- Using ordering constraints to compensate for an improperly modeled data dependency.

Task graph example:

~~~kotlin
tasks.register("compileApp") {
    dependsOn("generateApi")
}

tasks.register("generateApi") {
    dependsOn("compileApp")
}
~~~

Both tasks depend on each other. No valid execution order exists.

### 6.1. Aggregation Tasks and Child Tasks

Suppose `verifyAll` depends on `verifyUnit` and `verifyIntegration`. If `verifyUnit` in turn depends on `verifyAll`, a cycle is formed:

~~~text
verifyAll -> verifyUnit -> verifyAll
          \
           -> verifyIntegration
~~~

Aggregation tasks should depend unidirectionally on child tasks. Child tasks must not depend back on the aggregation task just to ensure a "full build."

### 6.2. Code Generation and Compilation

A common cycle:

- Compilation requires generated sources.
- The generator requires compiled classes to run.
- Yet the generator lives inside the same module being compiled.

Ways to untangle this:

- Move the generator into a separate pre-built tool/module.
- Feed schemas or metadata directly as generator inputs.
- Use an annotation processor running within the compilation pipeline rather than a separate generator task needing that module's compiled outputs.
- Split compilation into a bootstrap module and main module if architecture genuinely demands it.

The solution must clarify actual prerequisites rather than merely renaming tasks.

## 7. Breaking Cycles Without Hiding Dependencies

### 7.1. Choose a Single Dependency Direction

A core module should not depend on a UI/interface module if the interface module already depends on the core.

Extract shared contracts:

~~~text
web-adapter -----> application-api
                       ^
                       |
domain-model ----------+
                       ^
                       |
persistence-adapter ---+
~~~

If both web and persistence need an abstraction, place that abstraction in a stable module that does not depend back on adapters.

### 7.2. Extract a Shared Module

If A and B both need common types or contracts, move the shared portion into C:

~~~text
A -----> C <----- B
~~~

Do not dump all implementations into C merely to break the cycle. The shared module should hold APIs, models, or contracts genuinely shared by both.

### 7.3. Split Tasks into Phases with Clear Inputs and Outputs

Instead of one generator that both reads compiled classes and generates sources for that same compilation, split into phases:

~~~text
schema-source
      |
      v
generate-api
      |
      v
compile-main
      |
      v
package
~~~

If the generator needs metadata from code, consider annotation processing or an independent bootstrap phase. Clearly define which inputs exist prior to compilation.

### 7.4. Use Ordering Constraints for Their Intended Purpose

In Gradle, common relationships differ:

| API | Meaning |
|---|---|
| `dependsOn` | Adds prerequisite to the task graph |
| `mustRunAfter` | If both tasks are selected, requires this task to run after the other |
| `shouldRunAfter` | Soft ordering preference when feasible |
| `finalizedBy` | Registers a finalizer task to run after the finalized task |

`mustRunAfter` does not pull the referenced task into the graph. If B needs a file created by A, `mustRunAfter` alone is insufficient to express the data dependency. Use `dependsOn` or appropriate output providers.

Do not replace `dependsOn` with an ordering constraint merely to make a cycle error disappear. Doing so can cause the consumer to run without the producer being selected.

## 8. What Are Hidden Inputs?

A hidden input is data affecting a task's outcome that is not declared in the input contract tracked by the build engine.

Example task creating a configuration file:

~~~kotlin
@TaskAction
fun generate() {
    val version = System.getenv("APP_VERSION") ?: "dev"
    outputFile.get().asFile.writeText(version)
}
~~~

If the task does not declare `APP_VERSION` as an input, the build engine may assume the task's inputs are unchanged even though the environment variable changed. The task can be marked `UP-TO-DATE` or reuse a cache entry produced with a different value.

A task declaring inputs completely:

~~~kotlin
@get:Input
abstract val appVersion: Property<String>

@get:OutputFile
abstract val outputFile: RegularFileProperty

@TaskAction
fun generate() {
    outputFile.get().asFile.writeText(appVersion.get())
}
~~~

Configuration:

~~~kotlin
tasks.register<GenerateVersionFile>("generateVersionFile") {
    appVersion.set(
        providers.environmentVariable("APP_VERSION").orElse("dev")
    )
    outputFile.set(
        layout.buildDirectory.file("generated/version.txt")
    )
}
~~~

The environment variable value is passed via a `Provider` into an `@Input`-annotated property. When the value changes, the task's input snapshot reflects that change.

## 9. Common Types of Hidden Inputs

| Source | Example | How to model |
|---|---|---|
| Environment variable | `APP_VERSION`, `FEATURE_FLAG` | `Provider` or `@Input` task property |
| System property | `user.language`, `custom.mode` | Read as an explicit input |
| Configuration file | `config.yml`, `schema.json` | `@InputFile` or `@InputFiles` |
| Directory contents | template files, migration scripts | File collection input |
| Toolchain | JDK, compiler, native tools | Declare toolchain and version |
| Dependencies | JARs, plugins, compiler classpath | Dependency configuration/classpath input |
| Time | `Date.now`, current timestamp | Avoid using or pass intentionally as input |
| Randomness | Unseeded `Random` | Deterministic seed or remove |
| Locale/timezone | date/number formatting | Declare locale/timezone |
| Git metadata | branch, commit, dirty state | Pass needed values as explicit inputs |
| Network | APIs, mutable URLs, latest artifacts | Pre-fetch as versioned/checksummed input artifacts |
| Filesystem state | files outside project, directory listing | Declare file collection or remove dependency |
| User home | local config, credentials | Keep builds independent of out-of-contract files |

### 9.1. Environment Variables

Tasks reading environment variables directly inside actions easily introduce hidden inputs. Retrieve values via `Provider` during configuration and assign them to `@Input`-declared properties.

If an environment variable holds a secret, avoid leaking raw secrets into logs or build cache keys carelessly. Evaluate whether the task truly needs the secret to build the artifact; typically separate secret-requiring publish/deploy operations from pure artifact builds.

### 9.2. System Properties

A task might read `System.getProperty("user.language")` and generate locale-dependent files. If the locale is undeclared, builds on different machines can produce different contents unknown to the engine.

Make locale an explicit input or pin the locale in the build environment.

### 9.3. Files Outside the Source Tree

Tasks might read files in a home directory, temporary directory, or absolute developer paths. Those files go untracked unless declared.

Bring files into project inputs or declare appropriate file collections/properties. If a file contains personal data or local secrets, do not let it silently affect shared artifacts.

### 9.4. Network and Mutable Dependencies

Fetching URLs pointing to `latest`, mutable snapshots, or unversioned APIs can cause identical sources to produce different outputs over time.

Mitigations:

- Pin concrete versions.
- Verify checksums or signatures where appropriate.
- Use repositories with immutability policies.
- Download artifacts into managed inputs.
- Separate download steps from compile/generate steps.
- Avoid mutable API calls in pure build tasks.

### 9.5. Time and Randomness

If a task injects current wall-clock time into generated files, two builds from identical sources can produce differing outputs. If randomness is unseeded, outputs can vary between runs.

If timestamps or randomness are business requirements, model those values explicitly and decide whether the task should be cached. If they are merely decorative metadata, remove them to keep builds reproducible.

### 9.6. Toolchains and File Traversal Order

Identical sources can produce different outputs across different JDK, compiler, formatter, or generator versions. Toolchains are part of the inputs.

Additionally, file traversal order from filesystems or `Set`s must not be assumed stable. Whenever order matters, sort explicitly by a deterministic key.

## 10. Under-Declared Dependencies: Missing Producer-Consumer Edges

Suppose `generateConfig` writes `build/generated/config.json`, while `verifyConfig` reads that file.

~~~text
generateConfig --writes--> config.json
verifyConfig   --reads---> config.json
~~~

If the build treats both tasks as independent, the engine may run `verifyConfig` before `generateConfig` or run them in parallel.

Consequences can include:

- The file does not exist yet.
- The consumer reads a stale file.
- The build only passes by coincidence due to leftover state from a prior run.
- The build fails intermittently when parallel execution is enabled.

Identical file paths across two tasks do not automatically make the engine infer a producer-consumer relationship. Wire the producer's output provider to the consumer's input property, or declare explicit task dependencies.

### 10.1. Gradle: Declaring Outputs and Wiring Providers

Producer task:

~~~kotlin
abstract class GenerateConfig : DefaultTask() {
    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("{\"mode\":\"production\"}")
    }
}
~~~

Consumer task:

~~~kotlin
abstract class VerifyConfig : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val inputFile: RegularFileProperty

    @TaskAction
    fun verify() {
        val file = inputFile.get().asFile
        check(file.exists()) {
            "Generated config is missing"
        }
        check(file.readText().contains("production")) {
            "Unexpected config mode"
        }
    }
}
~~~

Registration and wiring:

~~~kotlin
val generateConfig = tasks.register<GenerateConfig>("generateConfig") {
    outputFile.set(
        layout.buildDirectory.file("generated/config/app.json")
    )
}

tasks.register<VerifyConfig>("verifyConfig") {
    inputFile.set(generateConfig.flatMap { it.outputFile })
}
~~~

When `verifyConfig`'s input comes from the producer's `TaskProvider` output property, Gradle infers the producer-consumer relationship and places `generateConfig` in the graph before `verifyConfig`. This wiring captures both data and dependency in a single contract.

### 10.2. Gradle: Declaring `dependsOn` When Only Task Names Are Available

When no output provider is available to wire, you can declare:

~~~kotlin
tasks.named("verifyConfig") {
    dependsOn("generateConfig")
}
~~~

This establishes the task dependency, though you still must declare the input file on `verifyConfig` for up-to-date checking and the build cache to work accurately.

`dependsOn` addresses execution order; `@InputFile` addresses the data contract. The two are related and do not replace each other.

### 10.3. Error-Prone Pattern

~~~kotlin
tasks.register("verifyConfig") {
    doLast {
        val file = file("build/generated/config/app.json")
        check(file.exists())
    }
}
~~~

Without an input declaration and producer link, Gradle lacks enough information to track what data the task actually reads. A stale file from an old build can linger and mask the missing dependency.

## 11. Declaring Task Inputs and Outputs in Gradle

Gradle uses property annotations to understand what data a task reads and writes. Common annotations:

| Annotation | Purpose |
|---|---|
| `@Input` | Scalar value or property affecting outcome |
| `@InputFile` | Single input file |
| `@InputFiles` | Collection of input files |
| `@Classpath` | Input classpath with appropriate normalization |
| `@CompileClasspath` | Compile classpath input |
| `@OutputFile` | Single generated file |
| `@OutputDirectory` | Output directory |
| `@Nested` | Object containing further annotated properties |
| `@Internal` | Property excluded from task input/output tracking |
| `@Optional` | Input that may lack a value |
| `@PathSensitive` | Controls how much file paths affect fingerprints |

Tasks with complete inputs/outputs allow Gradle to determine:

- Whether the task can be skipped because outputs are up-to-date.
- Which input changes require re-running the task.
- Whether outputs can be reused from the build cache.
- Which tasks can safely execute in parallel.

### 11.1. Scalar Inputs

~~~kotlin
@get:Input
abstract val targetVersion: Property<String>
~~~

If `targetVersion` affects outputs, it must be an input. Changing `targetVersion` must mark the task out-of-date.

### 11.2. File Inputs

~~~kotlin
@get:InputFile
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val schemaFile: RegularFileProperty
~~~

The task reads a single schema file. `PathSensitivity.RELATIVE` bases fingerprints on normalized relative paths rather than absolute checkout locations. Choose normalization based on whether paths affect semantics.

### 11.3. File Collection Inputs

~~~kotlin
@get:InputFiles
@get:PathSensitive(PathSensitivity.RELATIVE)
abstract val sourceFiles: ConfigurableFileCollection
~~~

If a task reads multiple templates or source files, declare the file collection. When files are added, deleted, or modified, the input snapshot must reflect those changes.

If file order affects outputs, the task must define and enforce a stable ordering; declaring a collection does not automatically make traversal logic deterministic.

### 11.4. Classpath Inputs

Compilers or code generators may read classpaths. Using the appropriate classpath input type applies classpath normalization rather than treating it as an arbitrary file set.

Choose `@Classpath` vs. `@CompileClasspath` according to semantics: whether the task needs full classpath contents or only compile-time ABI/APIs. Never use `@Internal` to hide a classpath that actually affects results.

### 11.5. Output Ownership

Each task should clearly own its outputs. Two tasks writing into the same directory or file can cause race conditions, overwrite each other, or break incremental cleanup.

If multiple tasks generate files, use separate subdirectories or designate one aggregation task as the owner of the final output.

## 12. Undeclared Outputs Also Cause Failures

Omitting output declarations prevents the engine from knowing what a task creates.

Consequences:

- The task cannot perform accurate up-to-date checking.
- The build cache cannot fully store or restore results.
- Other tasks cannot receive explicit output providers.
- Stale files can persist after sources are deleted.
- Two tasks can overwrite outputs undetected by the engine.
- Clean tasks may accidentally delete or miss artifacts.

Example task generating multiple files:

~~~kotlin
@get:OutputDirectory
abstract val outputDirectory: DirectoryProperty
~~~

When a task generates files into an output directory, declaring the output directory enables Gradle to track outputs and manage task state.

### 12.1. Cleaning Stale Outputs When Inputs Disappear

Suppose an initial generator run produced:

~~~text
generated/
  A.java
  B.java
  C.java
~~~

Later, source C is deleted. If the task only writes `A.java` and `B.java` without properly cleaning stale outputs, `C.java` may linger and be compiled as if still valid.

A task should own a dedicated output directory and produce outputs matching the complete current state, or clean/recreate its output directory safely. Do not write into user-managed source directories.

### 12.2. Outputs Should Not Arbitrarily Target Paths Outside the Build Directory

Placing generated files inside a dedicated build directory lets clean, cache, and incremental builds manage them properly. Avoid overwriting source files or user-edited files.

## 13. Hidden Inputs Break Up-to-Date Checking and the Build Cache

Build engines commonly compare input and output snapshots to decide whether a task needs to run. The build cache can fingerprint the task implementation and inputs to look up prior outputs.

If a task reads an undeclared input, the fingerprint does not represent every cause of the output.

Example:

- Run 1: `APP_VERSION=1.0`, task produces `version.txt`.
- Run 2: `APP_VERSION=2.0`, but the input is undeclared.
- Gradle sees known inputs unchanged and the output still present.
- The task may be treated as `UP-TO-DATE`, leaving `version.txt` containing `1.0`.

This is an incorrect outcome even though the task logic ran faithfully against its environment when invoked.

### 13.1. Cache Keys Cannot Protect Data Unknown to the Engine

If outputs depend on environment variables, external files, or network responses without declaring them, the build cache can serve outputs produced in a different environment.

In such cases, the cache is not violating the declared contract; the task's contract itself is incomplete.

### 13.2. False Positives and False Negatives

- **Up-to-date false positive:** the engine skips the task even though a hidden input changed.
- **Up-to-date false negative:** the engine re-runs despite unchanged outcomes, typically from overly broad inputs or improper normalization.
- **Unnecessary cache miss:** input fingerprints include irrelevant data like absolute paths or timestamps.
- **False cache hit:** an input affecting the outcome was omitted.

The goal is an exact input contract: including everything affecting the result, excluding factors without effect.

## 14. Hermetic Builds and Reproducible Builds

A hermetic build attempts to confine results to declared inputs and a controlled toolchain environment. Identical inputs and toolchains yield deterministic results under the contract.

Not every project achieves total hermeticity, yet you can approach it by:

- Declaring sources, resources, schemas, templates, and configs.
- Pinning dependency versions and checksums where appropriate.
- Pinning JDK, compiler, and generator versions.
- Avoiding implicit reads of local files outside the project.
- Avoiding downloading mutable content inside compile tasks.
- Avoiding wall-clock timestamps and unseeded randomness.
- Normalizing locale, timezone, and encoding.
- Sorting inputs before generating outputs.
- Avoiding reliance on filesystem order.
- Keeping outputs inside task-owned build directories.

### 14.1. Reproducible Builds

A reproducible build means identical controlled sources and inputs produce matching outputs according to defined criteria, often including byte-for-byte identical artifacts when environments and pipelines are pinned.

Factors that commonly break reproducibility:

- Timestamps in archives or generated sources.
- Absolute build-machine paths.
- Unstable file ordering.
- Differing locales or timezones.
- Dependencies using mutable versions.
- Different compiler/toolchain versions.
- Mutable network data.
- Non-fixed random seeds.
- Build contents depending implicitly on the Git working tree without declaration.

### 14.2. Hermeticity and Reproducibility Are Not Entirely Synonymous

A build can declare every input yet remain non-reproducible if a tool is non-deterministic. A build can accidentally produce matching outputs on two machines while still reading a hidden input.

Hermeticity controls data provenance; determinism ensures identical inputs produce identical outputs. Both are needed for caching and reliability.

## 15. Dynamic Dependencies and Dependency Discovery

Some compilers or tools learn full dependencies only after parsing sources. For example, a C/C++ compiler discovers included header files during compilation.

Build systems can support dynamic dependency discovery through dependency files or similar mechanisms. The tool records which files were actually read; the build engine uses that information to know when to re-run.

Crucially, dynamic dependencies must be fed back into the build model reliably. If a tool reads a header without reporting the dependency, header edits may fail to trigger recompilation.

### 15.1. Dependency Files

A compiler can emit a file describing targets and header dependencies. The build tool reads this file to add edges to the graph.

Flow:

~~~text
source.c
   |
   v
compiler
   | \
   |  \--> object.o
   |
   +-----> dependencies.d
                |
                v
         build graph update
~~~

Dependency file names and formats depend on the compiler and build tool. The general rule is that discovery results must be persisted and consulted on subsequent builds.

### 15.2. Dynamic Dependencies Are Not a License for Arbitrary Reads

If a task fetches files from the network or scans external directories and uses that data without recording them as inputs, the build remains unreliable.

Dependency discovery requires clear rules, explicit outputs, and invalidation support. Every piece of data affecting output needs a path back into the task model.

## 16. Gradle: Common Task Relationships

Gradle distinguishes dependencies from ordering constraints.

~~~kotlin
tasks.register("testAll") {
    dependsOn("testUnit", "testIntegration")
}

tasks.named("publish") {
    mustRunAfter("testAll")
}
~~~

`testAll` pulls the two test tasks into the graph. `publish` is ordered after `testAll` only if both are selected into the graph; `mustRunAfter` does not pull `testAll` in automatically.

Some rules:

- `dependsOn`: genuine prerequisite.
- `mustRunAfter`: mandatory order among selected tasks.
- `shouldRunAfter`: preferred order when not conflicting with other constraints.
- `finalizedBy`: finalizer task scheduled after the finalized task.

Do not use `mustRunAfter` in place of data dependencies. If `publish` needs an artifact created by `package`, declare an artifact input/provider or `dependsOn` `package` per contract.

### 16.1. Task Dependencies Do Not Mean Every Task Must Run

A task can enter the graph by direct selection, via a dependency, or via a finalizer. An ordering constraint does not necessarily make the referenced task appear in the graph.

This matters when analyzing why a task did not run or why a consumer could not find a file.

### 16.2. The Provider API Passes Both Data and Dependencies

When a consumer pulls output from a `TaskProvider`, Gradle can track the producer. This is the preferred declaration style because data and execution relationships are wired together.

Converting an output into a static `File` path too early can lose producer task metadata. In that case, you must add an explicit dependency while still declaring inputs/outputs.

## 17. Maven: Reactor and Inter-Module Dependencies

The Maven reactor orders projects in a multi-module build based on project dependency relationships and other build rules per Maven semantics.

Example:

~~~text
parent
  |
  +-- domain
  |
  +-- persistence -> domain
  |
  +-- application -> domain
  |
  +-- web -> application, persistence
~~~

The reactor can determine a valid build order from inter-module dependencies. If `domain` depended on `web` while `web` depended on `domain` via another path, the project graph would form a cycle and Maven could not order the reactor validly.

Distinguish:

- Parent POM manages configuration/inheritance.
- Inter-module dependencies express artifact usage.
- Plugin dependencies supply build tools.
- Lifecycle phases coordinate goals by stage.
- Execution configuration controls which parameters goals run with.

A module cycle is not solved merely by reordering module declarations in a POM. You must change dependency relationships or extract a contract.

## 18. Make, Ninja, and Bazel: Same Principles, Different Models

| Build system | Primary model | Key considerations |
|---|---|---|
| Make | Targets and prerequisites | Dependency files and timestamps |
| Ninja | Build edges with explicit inputs/outputs | Designed for fast graph execution |
| Gradle | Task graph and task properties | Providers, input/output annotations, up-to-date checks, cache |
| Maven | Lifecycle and reactor project graph | Module dependencies and goal execution |
| Bazel | Action graph with declared inputs/outputs | Hermeticity, sandboxing, and remote caching |

API names and dependency discovery mechanisms vary, yet the principles remain identical:

1. Every prerequisite must be represented.
2. Every input affecting output must be tracked.
3. Every generated output must have an owner.
4. Graphs must be free of execution cycles.
5. Identical inputs/toolchains must produce deterministic results for safe caching.

## 19. Testing Dependency Completeness

A build succeeding once does not prove the graph is complete. Stale output files, accidental ordering, or caches can mask missing dependencies.

Test by varying each input category and observing which tasks re-run.

### 19.1. Clean Builds vs. Incremental Builds

Procedure:

1. Remove build outputs via a supported clean step.
2. Run a full build and save artifacts.
3. Modify one input.
4. Run an incremental build.
5. Run a clean build on the same updated sources/inputs.
6. Compare artifacts from both builds.

Incremental results should match clean builds according to project output criteria.

### 19.2. Intentional Input Changes

Test:

- Modifying a source file.
- Adding a new source file.
- Deleting a source file.
- Modifying templates or schemas.
- Changing declared environment variables.
- Changing toolchain versions.
- Changing dependency versions.
- Changing configuration affecting the task.
- Modifying generated producer outputs.

Verify that only relevant tasks re-run and consumer tasks do not use stale data.

### 19.3. Parallel Execution

Run builds with parallel execution enabled to expose missing producer-consumer edges or two tasks writing the same output.

If a build works only sequentially, the graph may be relying on accidental order rather than genuine dependencies.

### 19.4. Build Cache

Verify:

- Builds with caching disabled vs. enabled yield equivalent results.
- Cache hits from different environments do not produce wrong outputs.
- Changing declared inputs changes the cache key.
- Hidden inputs cannot cause false cache hits.
- Outputs are restored completely.
- Deleting sources removes stale generated outputs.

### 19.5. Testing Cycle Detection

Create small test graph fixtures containing:

- No cycles.
- Self-loops.
- Two-node cycles.
- Multi-node cycles.
- Multiple independent SCCs.
- Nodes unrelated to the cycle.

Verify the build tool reports the tasks/modules involved in the loop and does not produce a bogus execution order.

## 20. Diagnosing When Builds Misbehave

When builds fail or yield stale outputs, examine the graph and task contracts before patching symptoms.

### 20.1. When Encountering a Dependency Cycle

1. Read diagnostics to extract the task/module chain.
2. Identify the graph type: task, module, or artifact.
3. Redraw edges in the direction prerequisite → dependent.
4. Locate edges that do not reflect genuine data needs.
5. Inspect aggregation tasks, generators, and plugin wiring.
6. Extract shared contracts/modules or split build phases.
7. Re-run graph validation and confirm no cycles remain.

Do not delete an edge merely to get a build running if the consumer genuinely needs that producer's output.

### 20.2. When a Task Fails to Re-Run After Input Changes

1. List all files, properties, environment variables, and tools read by the task.
2. Compare against input declarations.
3. Look for file reads via absolute paths or home directories.
4. Look for `System.getenv`, `System.getProperty`, clocks, locales, and network calls.
5. Verify `@Input`/`@InputFiles`/`@Classpath` declarations on the task.
6. Check whether `Provider`s are wired to producer tasks.
7. Re-run with caching disabled to separate cache issues from up-to-date issues.
8. Check whether outputs land in the expected location and belong to the right task.

### 20.3. When a Task Runs Before Its Producer

1. Identify which file or value the consumer needs.
2. Locate the task that creates that data.
3. Wire the producer's output provider to the consumer's input.
4. If providers cannot be wired, declare `dependsOn`.
5. Still declare inputs so Gradle tracks fingerprints.
6. Test with parallel execution enabled.

### 20.4. When Outputs Differ Across Machines

Check:

- JDK and compiler versions.
- Dependency locks/versions/checksums.
- Locale, timezone, and encoding.
- Absolute paths.
- Environment variables and system properties.
- File ordering.
- Timestamps and randomness.
- Mutable network artifacts or APIs.
- Build plugin and generator versions.

## 21. Checklist for Designing a Reliable Task

Before adding a task to the build:

- [ ] Every genuine prerequisite is declared.
- [ ] Every file and property affecting outcomes is declared as an input.
- [ ] Environment/system properties are passed explicitly as inputs.
- [ ] Toolchains and classpaths are managed.
- [ ] Output files/directories are declared.
- [ ] Outputs have a single clear owner.
- [ ] Producers and consumers are wired via `Provider` or dependencies.
- [ ] Tasks do not read network or local files outside their contracts.
- [ ] Traversal order and output contents are deterministic.
- [ ] No cycles exist in task or module graphs.
- [ ] Clean and incremental builds yield equivalent results.
- [ ] Parallel execution causes no race conditions.
- [ ] The build cache cannot serve results from different inputs.
- [ ] Stale generated outputs are cleaned under safe rules.

## 22. Key Principles to Remember

The build engine schedules from the dependency graph and decides re-execution from input/output contracts. Cycles prevent finding a topological order. Missing producer-consumer edges allow tasks to run in the wrong order. Hidden inputs hide what outputs depend on, causing up-to-date checks and the build cache to make wrong decisions.

Identify the right graph type, detect cycles via diagnostics or graph algorithms, model all inputs and outputs, and wire tasks through meaningful dependencies. Keep toolchains and environments stable, avoid undeclared mutable data, and verify with clean, incremental, parallel, and cached builds.

**A build can only schedule and optimize safely when every significant dependency is present in the model.** A task finishing successfully does not prove its contract is complete; test across input changes, deleted outputs, parallel execution, and cache usage.
