# Choosing What to Describe with a Model and What Needs Explicit Algorithms

A modern build comprises two different kinds of work. Some things we want to declare as relationships and outcomes: which module depends on which module, which task produces which artifact, which inputs invalidate which outputs, which library versions are compatible, and which steps must finish before others. Other tasks require concrete algorithms: parsing, data transformation, code generation, asset compression, checksum computation, or handling specialized formats.

Choosing the right boundary enables the build engine to understand the work structure for planning, parallel execution, skipping unnecessary tasks, and caching. Explicit algorithms remain essential wherever there is sequential logic, loops, conditional branches, or format-specific processing. The goal is not turning every line of logic into a DSL, but declaring the relationships the engine can optimize while encapsulating computation inside execution units with clear contracts.

## 1. Two Different Questions: Which Result Is Needed vs. How to Compute It?

Declarative programming typically answers **which state or result is desired**. Imperative programming answers **which steps to perform to produce that result**.

In builds:

- Declarative: the `service` module needs `json-core`; `compileJava` needs source sets and classpaths; `packageApp` needs `compileJava` outputs; the final artifact is a JAR file.
- Algorithmic: reading each source file, parsing syntax, type-checking, emitting bytecode, and writing a ZIP/JAR archive.

The build tool understands the declarative layer and uses it to construct the execution graph. Compilers or task actions execute concrete algorithms inside each node.

### Same Idea Illustrated

Imperative sequence description:

~~~text
1. Find all Java files.
2. Invoke compiler for each file.
3. Copy classes into output directory.
4. Compress output directory into a JAR.
~~~

Declarative model description:

~~~text
compile:
  inputs: Java sources, compile classpath
  outputs: compiled classes

package:
  inputs: compiled classes, resources
  outputs: application.jar
  dependsOn: compile
~~~

The second model tells the build engine that `package` consumes `compile`'s output. The engine can determine which tasks must run, which are up-to-date, and which can execute concurrently. How the compiler processes each file remains the compiler's algorithm.

### Models Do Not Eliminate Algorithms

A declarative task does not magically know how to turn JSON into Java classes or compress images. It needs an implementation: a plugin, compiler, executable, or team-written code. Modeling and algorithms complement one another:

| Question | Declarative model | Explicit algorithm |
|---|---|---|
| When must a task run? | Conditions and dependency graph | Should not manually scan the entire build graph |
| Which data affects results? | Inputs, classpath, options | Reads and processes those inputs |
| Which artifacts are produced? | Outputs and artifact metadata | Writes concrete bytes or files |
| Which libraries are needed? | Coordinates, constraints, variants | Code calling library APIs |
| How is a format transformed? | Input/output descriptions and task type | Parses, validates, transforms, serializes |

## 2. Why Use a Model Instead of a Shell Command Sequence?

A shell script can execute a build end-to-end, yet the build engine sees only what the script declares. If a script hides which files are read or written, the engine struggles to determine dependencies, cache validity, and parallelism.

Example:

~~~bash
find src -name '*.java' -print0 |
  xargs -0 javac -d build/classes
jar --create --file build/app.jar -C build/classes .
~~~

This script describes how to run. The engine cannot tell which classes depend on which sources, which directory is an output, which compiler version affects the result, or which tasks can run independently.

When declared:

- Inputs are listed so the engine knows what data affects the task.
- Outputs are listed so the engine knows which products the task owns.
- Dependencies describe relationships between tasks and artifacts.
- Toolchains and options describe environment factors affecting outcomes.
- Cache keys can be computed from declared properties.

The engine can compare current state with previous runs, skip unchanged work, or fetch outputs from the build cache. That holds true only when the model captures all affecting factors and the task honors its contract.

## 3. The Build Graph Is What Should Be Declarative

### Tasks and Artifacts Are Nodes and Edges

A build can be modeled as a directed acyclic graph (DAG):

~~~mermaid
flowchart TD
    A[Java source] --> C[compile]
    B[Compile dependencies] --> C
    C --> E[package JAR]
    D[Resources] --> E
    E --> F[Integration test]
    F --> G[Publish artifact]
~~~

Arrows express data or dependency conditions. `package JAR` requires compilation outputs and resources. `Integration test` requires the packaged artifact. `Publish artifact` should run only after required checks pass.

The build engine plans from the graph:

1. Identify directly requested tasks.
2. Locate required dependency tasks.
3. Determine the dependency graph and valid ordering.
4. Inspect inputs/outputs of each task.
5. Run required tasks subject to resource limits and dependency relationships.

### Dependencies Are Data Relationships, Not Merely Ordering

If task B needs task A's output, declare that B consumes outputs supplied by A. The engine then knows both the producer and the artifact.

A requirement that "B must run after A" might be merely an ordering constraint, not a data dependency. If B does not consume A's output, forcing B to depend on A can unnecessarily serialize the build.

Distinguish:

- **Dependency edge:** B needs A's result; A is brought into the graph when B is needed.
- **Ordering constraint:** if both A and B are selected, B must run after A; this does not necessarily pull A into the build.
- **Finalizer:** a cleanup/reporting task scheduled after the specified task per build tool semantics.

In Gradle, `dependsOn`, `mustRunAfter`, and `finalizedBy` have distinct meanings. Do not substitute `mustRunAfter` for `dependsOn` when task B genuinely needs A's output.

### Avoid Implicit Dependencies

If a task reads a file created by another task without declaring a dependency or input provider, the build may succeed only when incidental order happens to work out. Under parallel execution or caching, failures will surface.

Conceptually flawed example:

~~~kotlin
tasks.register("generateReport") {
    doLast {
        // Reads build/generated/schema.json created by another task,
        // without declaring the producer or input.
    }
}
~~~

The proper model connects the producer's output to the consumer's input. A file path alone does not describe who creates the file or when it is ready.

## 4. Inputs, Outputs, and Task Contracts

### A Task Is a Transformation with a Contract

A task can be expressed as a formula:

~~~text
Output = f(Inputs, Toolchain, Options)
~~~

The contract should specify:

- The set of input files or data.
- Parameters and options affecting the result.
- Relevant compiler, runtime, or tool versions.
- The set of outputs owned by the task.
- Behavior when inputs are invalid.
- Permitted side effects.

If a factor affecting the outcome is undeclared, the engine can reuse stale results that are no longer valid.

### Inputs Are Not Just Source Files

Inputs can include:

- Source files and resource files.
- Dependency classpaths or resolved artifacts.
- Compiler/toolchain versions.
- Encoding, locale, and timezone if they affect output.
- Feature flags, schema versions, or generator options.
- Configuration files and templates.
- Permitted environment variables.

Not every environment variable on a machine should become an input. Specify only values that genuinely change outputs and pin the rest.

### Outputs Must Be Declared Accurately

Outputs are the files or artifacts a task creates and manages. If a task writes additional undeclared files, the engine cannot properly perform up-to-date checks, caching, cleanup, or output conflict detection.

Each task should own a dedicated output area. Two tasks writing to the same file or directory without explicit synchronization create race conditions and unreliable caches.

### Tasks Must Not Rely on Arbitrary Filesystem Order

If an algorithm traverses files in non-deterministic order and output depends on that order, two builds can produce different artifacts despite unchanged declared inputs. Whenever order matters, sort inputs explicitly in the implementation or model appropriate ordering.

### Dynamic Input Lists Can Still Be Modeled

Input file lists are not always static. A generator might process all schemas in a directory or compile sources added during development. Declare the file collection or directory as an input; the algorithm can iterate over files within that declared set.

~~~kotlin
abstract class GenerateCatalog : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val schemaFiles: ConfigurableFileCollection

    @get:OutputFile
    abstract val catalogFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val orderedFiles = schemaFiles.files.sortedBy { it.path }
        CatalogGenerator.write(orderedFiles, catalogFile.get().asFile)
    }
}
~~~

In this example, the file set is a task input; the algorithm sorts and reads contents to build the catalog. In real custom tasks, avoid accessing the `Project` model from task actions if configuration caching and good isolation are goals; pass base directories or needed values as task properties. This snippet focuses on illustrating the boundary between input collections and algorithms.

If each schema is an independent unit requiring separate caching, model it as multiple smaller tasks with individual outputs. If all schemas are always processed together, a single task taking the file collection can be simpler. Choose granularity based on output independence and planning overhead, not merely file count.

If the file list depends on remote data, put resolution/downloading into a dedicated step with declared outputs; downstream tasks consume the downloaded snapshot. Do not make arbitrary network calls during the configuration phase to determine the graph on every configuration pass.

## 5. What Belongs in the Dependency Model?

The dependency model describes libraries and artifacts a module needs to compile, run, test, or package.

Properties that should be declared:

- Dependency coordinates: group, name, version, or module coordinates.
- Scope/configuration: compile, runtime, test, or plugin classpath.
- Version constraints and platforms/BOMs.
- Intentional exclusions.
- Variants/attributes to resolve.
- Dependency locking and verification metadata.
- Permitted repositories.

Gradle example:

~~~kotlin
dependencies {
    implementation("com.example:json-core:2.4.0")
    runtimeOnly("com.example:json-engine:2.4.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

This declaration specifies which scope each dependency belongs to. The build tool resolves the version and variant graph; source code calls the resolved libraries' APIs.

### Version Constraints Are Rules, Not Custom Algorithms

If a group of modules must share a version line or forbid a buggy version, express constraints using build tool or platform mechanisms. Do not write custom scripts that scan dependencies and rewrite build files mid-build.

Common concepts:

- **Required version:** required or minimum version per policy.
- **Strict version:** tight bound preventing the resolver from upgrading/downgrading outside range.
- **Preferred version:** preferred version that can be overridden to satisfy the graph.
- **Rejected version:** explicitly excluded version.
- **Platform/BOM:** centrally managed group of constraints.
- **Locking:** records resolved versions for controlled repeatable builds.

Gradle constraint example:

~~~kotlin
dependencies {
    implementation("com.example:client")
    constraints {
        implementation("com.example:client") {
            version {
                strictly("2.4.0")
            }
            because("Modules must share a compatible API")
        }
    }
}
~~~

Exact syntax and semantics depend on Gradle version. The principle is letting the resolver execute graph resolution according to declared constraints rather than writing a mini-resolver inside a task.

### Dependency Scopes Express Intent

| Scope/configuration | Typical purpose |
|---|---|
| `api` | Dependency that must appear on consumers' compile API in the Java Library model |
| `implementation` | Dependency used internally for compiling/packaging under the corresponding configuration |
| `compileOnly` | Needed at compile time but excluded from normal runtime classpaths |
| `runtimeOnly` | Needed only at runtime |
| `testImplementation` | Needed only for test sources/runtime |
| `annotationProcessor` | Processor executed during compilation |

Choosing the right scope keeps classpaths clean, reduces transitive leakage to consumers, and avoids bundling unnecessary libraries.

## 6. What Should Be Written as Explicit Algorithms?

A task implementation requires concrete code when work involves specialized logic that the build DSL should not try to express as heaps of configuration.

Examples:

- Parsing a schema or source file.
- Transforming XML/JSON/Protocol Buffers into source code.
- Generating indexes, manifests, or metadata.
- Compressing, encrypting, or optimizing images.
- Checking repository-specific business rules.
- Invoking a compiler or external tool with specific arguments.
- Normalizing content and computing checksums.

Algorithms should reside in independently testable functions/classes/plugins. Build declarations supply inputs, options, toolchains, and outputs; task actions invoke the algorithms.

### Example Code Generation Task in Gradle

Illustrative Kotlin DSL:

~~~kotlin
abstract class GenerateClient : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val schemaFile: RegularFileProperty

    @get:Input
    abstract val packageName: Property<String>

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun generate() {
        val schema = schemaFile.get().asFile.readText()
        val generated = ClientGenerator.generate(
            schema = schema,
            packageName = packageName.get()
        )

        val output = outputDirectory.get().asFile
        output.mkdirs()
        generated.writeTo(output)
    }
}

tasks.register<GenerateClient>("generateClient") {
    schemaFile.set(layout.projectDirectory.file("api/schema.json"))
    packageName.set("com.example.generated")
    outputDirectory.set(layout.buildDirectory.dir("generated/client"))
}
~~~

The declarative part specifies the input file, options, and output directory. `ClientGenerator.generate` is the explicit algorithm. The build engine does not need to understand schema parsing; it needs to know every factor affecting outcomes and the output area.

This example is condensed, omitting error handling and generator API details. In real projects, handle invalid inputs, write files safely, and avoid leaving stale outputs behind when a schema deletes a definition.

### Do Not Cram Entire Algorithms into Build Scripts

A `doLast` block spanning hundreds of lines is hard to test, reuse, and annotate with inputs/outputs. Move logic into:

- Pure functions for pure data transformations.
- Separate classes/services when dependencies or configuration exist.
- Custom task types when lifecycle integration and task properties are needed.
- Plugins when multiple modules share conventions.
- Dedicated tools when the algorithm has an independent lifecycle from the build.

Build scripts should describe and wire tasks. Implementations should focus on specialized computation.

## 7. Gradle: Declaring the Task Graph, Encapsulating Actions

### Configuration Phase vs. Execution Phase

Gradle separates build configuration from task execution. During the configuration phase, Gradle evaluates build scripts, builds the task model, and determines the required graph. During the execution phase, task actions run according to the planned graph.

Avoid heavy work or side effects during configuration:

~~~kotlin
// Avoid: reading files and calling the network during project configuration.
val remoteVersion = URL("https://example.invalid/version").readText()

tasks.register("printVersion") {
    doLast {
        println(remoteVersion)
    }
}
~~~

This couples configuration to the network and can run even when the task is not requested. Instead, move data fetching into a task action or a provider with appropriate semantics; declare inputs explicitly and use repository/dependency resolution for artifacts.

### Registering Tasks Lazily

Prefer `tasks.register` and providers over eager task creation or premature `get` calls:

~~~kotlin
val compileTask = tasks.named("compileJava")

tasks.register("verifyCompiledOutput") {
    dependsOn(compileTask)
}
~~~

Providers let Gradle track relationships and defer reading values until appropriate. Eagerly accessing tasks/properties slows configuration, hurts configuration cache compatibility, and hinders build graph optimization.

### Declaring Producer-Consumer Wiring

When one task produces a file used by another, wire the output provider instead of duplicating hardcoded paths:

~~~kotlin
val generateSchema = tasks.register<GenerateSchema>("generateSchema") {
    outputFile.set(layout.buildDirectory.file("generated/schema.json"))
}

tasks.register<ValidateSchema>("validateSchema") {
    schemaFile.set(generateSchema.flatMap { it.outputFile })
}
~~~

The provider from the producer informs the consumer of both output provenance and the needed dependency. This is a stronger data model than manually invoking tasks by name or assuming a file already exists.

### `dependsOn`, `mustRunAfter`, and `finalizedBy`

~~~kotlin
tasks.register("publishDocs") {
    dependsOn("generateDocs")
}

tasks.named("integrationTest") {
    mustRunAfter("unitTest")
}

tasks.named("integrationTest") {
    finalizedBy("collectTestDiagnostics")
}
~~~

- `dependsOn`: requires the dependency task to be included in the graph.
- `mustRunAfter`: constrains order only if both tasks are included in the graph.
- `finalizedBy`: registers a finalizer task to run after the finalized task per Gradle semantics.

Finalizers suit diagnostic collection or cleanup designed safely. Do not use them as substitutes for data dependencies.

## 8. Maven: Describing Lifecycles and Plugin Execution

Maven uses POMs to declare project coordinates, dependencies, dependency management, plugins, and configuration. Maven lifecycles provide standard phases such as `validate`, `compile`, `test`, `package`, `verify`, and `install`. Plugin goals bind to phases so Maven executes them along the lifecycle.

Example:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <version>3.13.0</version>
      <configuration>
        <release>17</release>
      </configuration>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.2</version>
    </plugin>
  </plugins>
</build>
~~~

The POM declares compiler versions/options and plugins. Plugins execute compilation/testing algorithms. Users invoke a phase, such as `mvn verify`; Maven resolves preceding phases and executes bound goals.

### When Is a Custom Plugin Needed?

If a project needs a specialized step such as generating clients from schemas, consider a plugin goal with:

- Declared parameters with clear defaults.
- Stable inputs and outputs.
- Thread-safety and incremental behavior classifications where applicable.
- Clear failure rules.
- Execution bound to an appropriate phase.

Avoid using `exec-maven-plugin` to run massive shell strings for everything when logic can be encapsulated into a plugin or controlled tool. Shell scripts can fit simple environment tasks, though portability, quoting, exit codes, and inputs must be managed.

## 9. Bazel: Rules and Actions

Bazel models builds using targets and rules. `BUILD` files declare targets, sources, dependencies, and outputs; rule implementations describe actions that the engine can schedule and sandbox.

Conceptual `BUILD` example:

~~~python
java_library(
    name = "domain",
    srcs = glob(["src/main/java/**/*.java"]),
    deps = [
        "@maven//:com_example_json_core",
    ],
)

java_binary(
    name = "server",
    srcs = ["src/main/java/com/example/Main.java"],
    deps = [":domain"],
)
~~~

The `BUILD` file declares targets and dependencies. Rules define how toolchains compile and produce artifacts. Bazel can use the action graph and sandboxing to cache, parallelize, and isolate work.

### Rule Implementations Still Need Algorithms

A Starlark rule can register actions with executables, arguments, inputs, and outputs. The action command is an explicit execution step; the rule provides metadata so the engine knows what the action depends on.

When writing custom rules, never arbitrarily read files outside declared inputs or write outside declared outputs. Doing so breaks hermeticity and renders cached results untrustworthy.

## 10. Make and Hybrid Build Tools

Makefiles typically combine a declarative dependency graph with imperative recipes:

~~~make
build/app.jar: $(JAVA_SOURCES) config/build.properties
	mkdir -p build/classes
	javac -d build/classes $(JAVA_SOURCES)
	jar --create --file build/app.jar -C build/classes .
~~~

Targets and prerequisites declare relationships; recipes describe how to create outputs. Make is a clear example of a hybrid model: declarative dependency graph, imperative recipes.

Timestamp-based builds have limitations: changes to toolchains, environments, or dependencies outside file prerequisites may not trigger rebuilds. Add appropriate dependencies or choose tools with broader input fingerprinting.

## 11. Choosing the Level of Declarativity by Work Nature

Not everything expressible in a DSL belongs in a DSL. Evaluate whether the work has stable structure, enumerable inputs/outputs, and clear relationships.

### Use a Declarative Model When

- Dependencies between tasks/artifacts can be determined ahead of time.
- Inputs and outputs can be enumerated.
- Version, scope, variant, or compatibility policies are constraints.
- The engine can optimize graphs, cache, or run in parallel.
- Identical rules apply consistently across multiple modules.
- Configuration needs validation before execution.

### Use Explicit Algorithms When

- Work requires parsing, transforming, or computing over data.
- Complex loops, branches, or intermediate state exist.
- Interacting with specialized formats/protocols is required.
- Optimization, search, or problem-solving algorithms are needed.
- Business rules require unit testing.
- The current DSL cannot express it cleanly without obscure abstractions.

### Use a Hybrid Model When

- The engine needs task inputs/outputs/dependencies.
- Tasks need custom implementations to transform data.
- Algorithms can be packaged in reusable plugins/task types.
- Certain steps are controlled side effects like publishing, deploying, or uploading.

A hybrid model is usually right for builds: declare graphs and contracts; execute algorithms inside task actions or dedicated tools.

## 12. Quick Decision Table

| Scenario | What should be declarative | What should be explicit |
|---|---|---|
| Which libraries a module uses | Dependency coordinates, scopes, constraints | Code calling APIs |
| Compiling sources | Source sets, classpaths, toolchains, outputs | Compiler implementation |
| Generating code from schemas | Schema inputs, options, output directory, task dependencies | Parser and generator |
| Running tests | Test sources, runtime classpath, test task config | Test logic and assertions |
| Packaging artifacts | Inputs, archive metadata, destination | Internal compression/serialization inside tools |
| Publishing artifacts | Repositories, coordinates, credential references, task dependencies | Upload protocol in plugins |
| Checking licenses | Dependency graph and policy config | License metadata analysis and exceptions |
| Deploying | Target environment, artifacts, prerequisites, policies | API orchestration, retries, and error handling |
| Selecting library versions | Constraints, platforms/BOMs, locks | Build tool's resolver algorithm |
| Computing checksums | Inputs/outputs and task dependencies | Hashing and file handling |

## 13. Determinism, Hermeticity, and Caching

### Deterministic Tasks

A deterministic task yields identical outputs when declared inputs are identical and toolchain/semantics have not changed. If a task uses current timestamps, random numbers, machine locales, or non-deterministic directory traversal order, outputs can vary even when declared inputs remain unchanged.

When such factors are genuinely necessary, make them inputs or normalize them. For example, reproducible archives typically need fixed timestamps, stable entry ordering, and normalized metadata.

### Hermetic Tasks

A hermetic task depends solely on declared inputs and a controlled environment. A task reading files in home directories, calling arbitrary URLs, or invoking pre-installed developer machine tools without declared dependencies is non-hermetic.

Hermeticity ensures:

- Builds on different machines yield equivalent results.
- Remote execution can sandbox tasks.
- Caches reuse outputs more safely.
- Environment bugs are easier to debug.

### Cache Keys Must Include All Outcome-Affecting Factors

Cache keys are usually computed from input fingerprints, task implementation/classpath, options, and relevant toolchain metadata. If a generator version changes without entering the key, the build can fetch outputs generated by an older generator.

Conversely, declaring unnecessary or constantly changing inputs reduces cache hits. Aim to capture everything affecting outputs without extraneous noise.

### Caching Cannot Fix Tasks with Hidden Side Effects

A task sending emails, uploading artifacts, or updating databases cannot be treated like a pure file transformation when execution causes external effects. A cache hit skips the action and prevents the side effect; a cache restore writes output files without repeating the publish action.

Separate:

- Artifact-building tasks with cacheable outputs.
- Publish/deploy tasks with side effects and separate policies, typically not cached like compilation tasks.

## 14. Side Effects and Execution Boundaries

Side effects include writing files, mutating databases, calling APIs, sending messages, modifying environments, publishing packages, or updating external state.

A well-designed task should:

1. Declare which side effects are permitted.
2. Have explicit inputs/outputs.
3. Never mutate source or input files.
4. Write outputs into dedicated areas.
5. Be safe to re-run or idempotent when interacting externally.
6. Define clear failure and cleanup behavior.

### Classifying Tasks by Cacheability

| Task category | Example | Suitable for caching? |
|---|---|---|
| Pure transform | Compiling, generating sources from fixed schemas | Yes, if inputs/outputs are complete |
| Validation | Checking schemas/licenses/tests | Results can be cached if all inputs are declared |
| Packaging | Creating reproducible JARs/ZIPs | Yes |
| Publish | Uploading artifacts to repositories | Usually not cached like file-producing tasks |
| Deploy | Updating runtime environments | Not cached like pure transformations |
| Notification | Sending notifications | Should not be cached like pure output tasks |

Publish/deploy tasks can still be modeled in the graph to define prerequisites and order. That does not mean the build engine should assume side effects can be replaced by cached outputs.

### Separating Prepare and Execute

A publish workflow can be split into:

- `preparePublication`: produces testable, cacheable metadata/manifests.
- `publishArtifact`: performs the upload using credentials and network.
- `verifyPublication`: checks that the artifact appeared in the repository.

This separation clarifies what is computation and what is a side effect. Meanwhile, publishing tasks can depend on verified artifacts.

## 15. Do Not Turn the Build Model into a Second Programming Language

DSLs can be abused by stacking layers of abstractions, nested configurations, or opaque expressions. When an algorithm requires heaps of temporary variables, loops, and branches, stuffing it all into a build script does not make it more declarative; it only makes it harder to read and test.

Signs an implementation should be extracted:

- Build scripts contain long functions manipulating strings or files.
- Multiple modules copy-paste the same logic block.
- Logic needs independent unit tests.
- Evaluating configuration causes network/file side effects.
- Tasks depend on global variables or implicit execution order.
- The DSL resorts to tricks to express complex loops/branches.
- Readers cannot distinguish configuration from actions.

Conversely, do not build a full plugin for a simple task with one input and one output when the build tool already offers a suitable task type. Abstractions should reduce duplication or clarify contracts.

## 16. Dependency Resolution Is a Constraint Problem

When multiple modules require different versions of the same library, the resolver must find a version set satisfying constraints and ecosystem rules.

Example:

~~~text
service-a -> json-core >= 2.2
service-b -> json-core strictly 2.4
adapter  -> json-core < 3.0
~~~

A resolver can choose version `2.4` if constraints are compatible. If a module requires `strictly 2.1`, the graph conflicts and the build must fail or apply a defined policy.

Do not resolve conflicts by randomly stripping dependencies from classpaths. Inspect `dependencyInsight`/`dependency:tree`, identify who requests which version, and apply platforms, constraints, exclusions, or deliberate upgrades.

### Dependency Graphs Are Not Merely Lists of Libraries

An artifact can carry:

- Transitive dependencies.
- Variants for compile/runtime or platforms.
- Attributes such as target JVM, usage, category, or capability.
- Metadata on versions and compatibility.
- Artifact transforms.

The resolver selects matching variants according to attributes and constraints. This belongs to the build system; developers declare requirements and inspect resolution outcomes.

### Locking and Verifying Dependencies

For reproducible builds:

- Lock resolved versions where appropriate.
- Use controlled repositories.
- Verify checksums/signatures or dependency verification metadata.
- Avoid dynamic versions like `latest` in builds requiring reproducibility.
- Record toolchain and plugin versions.
- Manage dependency updates through reviewed workflows.

## 17. Testing the Boundary Between Models and Algorithms

Do not test only task actions. Verify that the build model wires inputs, outputs, and dependencies accurately as well.

### Unit Tests for Algorithms

Generators, parsers, formatters, or validators should have unit tests:

- Valid and invalid inputs.
- Boundary cases and empty files.
- Stable output ordering.
- Correct output content.
- No writes outside output directories.
- No input mutation.

Unit tests verify logic without booting the entire build.

### Functional Tests for Tasks and Plugins

Create a temporary sample project, run the build tool, and verify:

- Tasks are registered properly.
- Inputs/outputs are recognized.
- Producer-consumer dependencies are wired.
- Tasks run when inputs change.
- Tasks are skipped when unchanged.
- Outputs appear in the expected locations.
- Tasks fail with clear diagnostics on invalid inputs.

For Gradle, Gradle TestKit is commonly used to test plugins/build logic in sample projects. For Maven, use plugin testing harnesses or integration test projects. For Bazel, test rules with ecosystem analysis/execution tests.

### Incremental and Cache Testing

A useful matrix:

| Change | Expectation |
|---|---|
| No input changes | Task can be up-to-date/cache hit |
| Edit source | Consuming task must re-run |
| Edit generator option | Related outputs must regenerate |
| Change toolchain | Toolchain-dependent tasks must be invalidated |
| Delete input | Stale outputs must be cleaned or regenerated |
| Change dependency classpath | Matching compile/test tasks must re-run |
| Run on clean machine | No hidden files required on developer machine |
| Run in parallel | No two tasks write to the same unsynchronized output |

### Failure and Retry Testing

Simulate:

- Network unavailable during dependency resolution.
- Non-zero generator exit codes.
- Disk full or unwritable output paths.
- A missing dependency.
- Publish timeouts after the server may have received the artifact.
- Mid-execution task cancellation.

Verify that builds stop in an understandable state, partial outputs are not treated as successful, and retries create no duplicate artifacts or unwanted side effects.

## 18. Decision Workflow When Designing a Build Step

For each new step, walk through these questions:

1. **What is the desired outcome?** File, artifact, validation result, message, or external state change?
2. **What are the real inputs?** Files, classpaths, versions, toolchains, options, environment, or remote data?
3. **Which outputs does this step own?** Can stable paths or artifacts be declared?
4. **What is the relationship to other steps?** Data dependency, ordering constraint, or finalizer?
5. **What can the engine plan?** Can graphs, constraints, variants, or lifecycles be declared?
6. **Which algorithms must be written?** Can they be packaged as functions, task types, plugins, or standalone executables?
7. **What side effects exist?** Are they idempotent, retry-safe, and cache-safe?
8. **What causes outputs to change?** Is everything included in fingerprints/cache keys?
9. **Is it safe in parallel and on clean machines?**
10. **Which tests prove both the model and algorithms are right?**

If inputs/outputs are not yet identified, do not enable incremental builds or remote caches yet. If dependency order cannot be determined, clarify task contracts before adding ordering workarounds.

## 19. Common Design Mistakes

**Declaring `mustRunAfter` instead of data dependencies.** Consuming tasks can run without the producer entering the graph. Use dependencies when producer outputs are genuine requirements.

**Invoking other tasks directly inside a task action.** This creates hidden execution flow and hides the full graph from the build engine. Wire tasks via provider/dependency APIs.

**Reading environment variables or files outside inputs.** Tasks may be treated as up-to-date even when outcomes should change. Declare inputs or eliminate hidden dependencies.

**Multiple tasks writing the same output.** Causes races, overwritten outputs, and non-deterministic caching. Every task needs clear output ownership.

**Putting network calls in the configuration phase.** Slows configuration, breaks offline usage, and runs even when tasks are unrequested. Move to dependency resolution or appropriate task execution.

**Caching publish/deploy tasks.** Cache hits can skip required side effects. Separate artifact creation from publication/deployment.

**Embedding large algorithms in DSLs.** Makes build scripts hard to read, hard to test, and overly framework-coupled. Move algorithms to separate code while keeping declarations as contracts.

**Writing custom dependency resolvers.** Easily misses version conflicts, variants, metadata, and transitive dependencies. Use the build tool's resolver with clear constraints.

**Assuming a passing build is a reproducible build.** Builds can pass on a current machine due to caches, hidden files, or pre-installed tools. Test on clean machines and controlled environments.

## 20. Checklist for Choosing Models vs. Algorithms

| Question | If "yes" |
|---|---|
| Are there clear dependency relationships between tasks/artifacts? | Declare the dependency graph |
| Can inputs and outputs be enumerated? | Declare task properties |
| Are rules constraints/versions/scopes? | Use the dependency model or DSL |
| Can the engine cache or parallelize? | Keep task actions pure and contracts complete |
| Is complex parsing/transformation/computation needed? | Write a dedicated algorithm |
| Is logic shared across multiple modules? | Package as a task type/plugin |
| Are there non-file side effects? | Separate tasks and define idempotency/retries |
| Does the result depend on environment? | Pin or declare that environment |
| Do tasks read/write files from other tasks? | Wire producer/consumer via build tool APIs |
| Unsure if order or caching is right? | Write functional/incremental tests before optimizing |

## 21. Self-Check Comprehension Questions

1. Distinguish "which tasks need to run" from "how the algorithm inside a task executes."
2. Why does the build engine need inputs and outputs instead of just a shell command?
3. When is `dependsOn` more appropriate than `mustRunAfter`?
4. How do dependency version constraints differ from the resolver algorithm?
5. Why should a custom generator declare its schema, options, and output directory?
6. How does Gradle's configuration phase differ from its execution phase?
7. Why can a task making network calls or reading hidden files break incremental builds/caching?
8. When should you create a custom task type or plugin instead of writing many lines in `doLast`?
9. Why should publish/deploy tasks not be cached like pure compilation tasks?
10. Which tests are needed to prove both the declarative model and the algorithm are correct?

Good builds clearly describe relationships, constraints, inputs, and outputs so the engine can plan execution. Algorithms stay inside task implementations with concrete contracts, independent tests, and controlled side effects. Declare what the engine needs to know, write explicitly what is truly computation or action, and verify that both parts combine into a deterministic, reproducible, and parallel-safe build.
