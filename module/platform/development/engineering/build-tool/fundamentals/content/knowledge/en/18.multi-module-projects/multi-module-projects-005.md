# Dependency-Based Build Order and Cycle Detection

In a multi-module Java project, modules frequently consume one another's outputs. The `application` module may need the `domain` library; the `persistence` module may also need `domain`; an `integration-test` module may need both the application and a test database. When building, Gradle must determine which module needs to be processed first, which tasks need to run to produce input artifacts, and which tasks can run independently.

That order is determined by **dependency relationships** in the project graph and task graph, not by directory order or the order in which modules are listed in the settings file. When relationships form a closed loop, Gradle detects a **circular dependency**. Such cycles usually indicate poorly chosen module boundaries or task declarations.

Understanding how Gradle plans a build helps you organize modules into a directed acyclic graph, leverage parallel execution, and diagnose circular dependency errors more quickly.

## 1. Multi-Module Projects and Inter-Project Relationships

A multi-project build is a Gradle build with multiple projects declared in settings. Each project can have its own build script, source sets, dependencies, and tasks.

Example of an order management system:

```text
order-system/
├── settings.gradle.kts
├── build.gradle.kts
├── domain/
│   └── build.gradle.kts
├── persistence/
│   └── build.gradle.kts
├── application/
│   └── build.gradle.kts
└── integration-test/
    └── build.gradle.kts
```

Projects can be declared in `settings.gradle.kts`:

```kotlin
rootProject.name = "order-system"

include(
    ":domain",
    ":persistence",
    ":application",
    ":integration-test"
)
```

Each string such as `:domain` or `:application` is a project path in the build. By default, Gradle maps a project path to a matching directory, though `projectDir` can be configured if the repository layout differs.

For example:

```kotlin
include(":domain", ":application")

project(":domain").projectDir = file("modules/business-domain")
project(":application").projectDir = file("services/order-api")
```

Declaring `include` tells Gradle which projects belong to the build. It does not itself specify which project depends on which. Dependency relationships must be declared separately in dependency configurations or tasks.

## 2. Declaring Project Dependencies

When a module needs to use code from another module, you declare a project dependency.

For example, `persistence` uses domain types:

```kotlin
// persistence/build.gradle.kts
plugins {
    `java-library`
}

dependencies {
    implementation(project(":domain"))
}
```

The `application` module uses both `domain` and `persistence`:

```kotlin
// application/build.gradle.kts
plugins {
    application
}

dependencies {
    implementation(project(":domain"))
    implementation(project(":persistence"))
}
```

Declaring `project(":domain")` states that the dependency is provided by the project at path `:domain` in the same build. Gradle does not need to download that module from a Maven repository; it can retrieve the matching variant provided by the producer project and schedule the necessary tasks to produce the corresponding artifact.

In the example above, module-level dependency relationships are:

```mermaid
flowchart TD
    P[persistence] --> D[domain]
    A[application] --> D
    A --> P
```

An arrow in this diagram means **the module at the tail declares a dependency on the module at the head**. Therefore, `application` needs `persistence`, and `persistence` needs `domain`.

When talking about execution order, the arrow direction is often inverted: the producer must create its output before the consumer. You can draw it in build order:

```mermaid
flowchart LR
    D[Build domain] --> P[Build persistence]
    P --> A[Build application]
```

Distinguishing these two representations prevents confusing dependency declaration direction with build execution order.

## 3. Project Graph and Task Graph Are Two Different Layers

Gradle works with multiple kinds of relationships. In a multi-project context, distinguish:

- **Project dependency graph:** shows which project uses which component/variant of another project.
- **Task graph:** shows which concrete tasks need to run and the execution relationships between them in a single build invocation.

A project dependency does not mean every task in the depended-upon project must run. Gradle only adds to the task graph those tasks needed to produce the variant or artifact requested by the consumer, along with their prerequisite tasks.

For example, when running:

```bash
./gradlew :application:compileJava
```

Gradle needs to resolve `:application`'s compile classpath. If the classpath contains project dependencies from `:domain` and `:persistence`, Gradle will schedule the tasks required to produce those artifacts/variants before compiling `:application`.

If `:application` does not depend on `:integration-test`, tasks from the integration test module do not need to appear merely because that module is in settings.

### The Task Graph Is Built from Requested Tasks

The task graph starts from the tasks the user requests on the command line or from tooling. Gradle follows relationships such as `dependsOn`, task dependencies derived from inputs/outputs, and other relationships to determine the work to perform.

For example:

```bash
./gradlew :application:build
```

This command requests the `build` task of the `:application` project. The tasks required for building `application` and its project dependencies are placed into the graph. Unrelated modules do not automatically have to build just because they live in the same repository.

Conversely:

```bash
./gradlew build
```

A task selector without a project path can select tasks with the same name across multiple projects in the build where that task exists. When you need to limit scope precisely, use a full path such as `:application:build` or `:domain:jar`.

## 4. Build Order Is Determined by Dependency Relationships

The general rule is that **a task producing required data must complete before a task consuming that data**.

Suppose:

- `:domain` produces classes and the JAR for the domain model.
- `:persistence` needs the domain API to compile and produce the persistence library.
- `:application` needs the persistence library and domain API to compile the application.

A conceptual build flow:

```mermaid
flowchart TD
    A[domain:compileJava] --> B[domain:classes]
    B --> C[domain:jar]
    C --> D[persistence:compileJava]
    D --> E[persistence:jar]
    C --> F[application:compileJava]
    E --> F
    F --> G[application:jar]
```

This diagram simplifies the task graph. Actual tasks depend on plugins, selected variants, resource processing, annotation processing, and each project's configuration. The key point is that Gradle uses dependency metadata to know which producer tasks need to run before consumer tasks.

You do not need to write a manual sequence of commands like:

```bash
./gradlew :domain:build
./gradlew :persistence:build
./gradlew :application:build
```

if project dependencies are declared properly. You can request the task on the consumer, and Gradle will schedule the required producer tasks. Running separate commands manually can rebuild parts repeatedly and loses the benefits of a unified task graph.

## 5. `api` and `implementation` in Project Dependencies

With the Java Library Plugin, `api` and `implementation` control which dependencies are exposed to consumers, especially on the compile classpath of a module using the library.

For example, `persistence` uses `domain` in its internal implementation:

```kotlin
plugins {
    `java-library`
}

dependencies {
    implementation(project(":domain"))
}
```

Consumers of `persistence` do not necessarily need to see the `domain` dependency on their compile classpath simply because `persistence` uses it internally. If `persistence`'s public API exposes types from `domain` and consumers need to compile against those types, you may need to declare `api(project(":domain"))`.

```kotlin
dependencies {
    api(project(":domain"))
}
```

| Configuration | Meaning for consuming projects |
|---|---|
| `api` | Dependency is part of the library's public API and is exposed on the consumer's compile classpath |
| `implementation` | Internal implementation dependency; not placed onto the consumer's compile API in the same way |
| `compileOnly` | Needed when compiling the current project but not automatically included as a runtime dependency |
| `runtimeOnly` | Needed at runtime but not needed to compile the current project's sources |

`api` and `implementation` govern visibility and dependency metadata; they are not task ordering tools. Both kinds of project dependencies can cause Gradle to build the producer project when its variant is requested by a consumer.

Do not switch `implementation` to `api` just to "force a module to run first." If the goal is to establish a build relationship, declare the proper project dependency or task dependency. Use `api` only when the goal is to expose data types.

## 6. Ordering in the Task Graph: Dependencies and Ordering Rules

Gradle has several mechanisms for linking tasks. They are not arbitrarily interchangeable.

| Mechanism | Adds the other task to the graph? | Meaning |
|---|---|---|
| `dependsOn` | Yes | The current task requires the target task to finish first |
| `mustRunAfter` | No | If both tasks are already in the graph, the current task must run after the specified task |
| `shouldRunAfter` | No | Soft ordering hint; Gradle may ignore it in certain situations |
| `finalizedBy` | Yes, as a finalizing task | Registers work to run after the finalized task finishes |

### `dependsOn`: True Dependency

Use `dependsOn` when a task needs the output or completion condition of another task.

```kotlin
tasks.register("verifyDistribution") {
    dependsOn(":domain:jar")
    dependsOn(":application:jar")
}
```

When running `verifyDistribution`, Gradle adds the specified JAR tasks and their prerequisites to the graph. The `verifyDistribution` task executes only after its dependency tasks complete successfully in the graph.

### `mustRunAfter`: Ordering Only Already-Selected Tasks

For example, if you want integration tests to run after unit tests whenever both are requested:

```kotlin
tasks.named("integrationTest") {
    mustRunAfter(tasks.named("test"))
}
```

This relationship does not cause `test` to run automatically when a user only invokes:

```bash
./gradlew integrationTest
```

If `test` is not requested and is not pulled into the graph by another task, it does not run. `mustRunAfter` does not create a prerequisite.

### `shouldRunAfter`: Preferred Ordering

```kotlin
tasks.named("integrationTest") {
    shouldRunAfter(tasks.named("test"))
}
```

This is a hint. Gradle may disregard it if honoring it conflicts with other dependency/ordering rules or hinders parallel execution. Do not use `shouldRunAfter` when a task genuinely needs the output of the other task.

### `finalizedBy`: Work After a Task Completes

```kotlin
tasks.named("integrationTest") {
    finalizedBy("stopTestEnvironment")
}
```

A finalizer is suited for cleanup or collecting results after a task. It does not replace dependencies between producers and consumers.

## 7. Do Not Use Module Declaration Order to Control the Build

A common misconception is thinking that a project listed earlier in `settings.gradle` will always build before a project listed later.

For example:

```kotlin
include(":application", ":domain", ":persistence")
```

This order is not a build order rule. If `application` depends on `persistence`, and `persistence` depends on `domain`, Gradle uses the dependency graph to order the work according to actual requirements.

Similarly, the order of lines inside `dependencies` in a build script is not a mechanism for controlling task order. Describe dependencies using proper project dependencies or task dependencies.

### Project Evaluation Order Is Not Task Execution Order

Gradle has a configuration phase before task execution. Legacy APIs like `evaluationDependsOn(":other")` affect project evaluation/configuration order, not the standard way to declare which task runs first.

For example:

```groovy
evaluationDependsOn(':domain')
```

This line does not replace:

```groovy
dependencies {
    implementation project(':domain')
}
```

Project configuration and task execution order are two separate concerns. In modern builds, use plugins, providers, and the dependency model rather than relying on which project is evaluated first.

## 8. Parallel Execution in Multi-Module Projects

When Gradle has an accurate picture of dependency relationships, tasks that do not depend on one another can execute in parallel if parallel execution is enabled and the tasks are safe for parallel execution.

For example, `:domain:jar` and an independent documentation generation task can run simultaneously if there is no required dependency or ordering constraint between them.

```mermaid
flowchart TD
    A[domain:jar] --> C[application:compileJava]
    B[generateDocs] --> D[checkDocs]
    C --> E[application:jar]
    D --> E
```

In the graph above, the `domain` branch and the independent `generateDocs` branch can proceed in parallel; the final aggregate task runs only after the required prerequisites finish.

Parallel execution can be enabled via the command line:

```bash
./gradlew build --parallel
```

Or configured in `gradle.properties`:

```properties
org.gradle.parallel=true
```

Gradle also limits the number of execution workers according to configuration or the `--max-workers` flag. Enabling parallel execution does not mean all tasks run concurrently; the dependency graph, task types, resources, and worker limits determine actual concurrency.

### Conditions for Safe Parallel Builds

- Tasks do not overwrite each other's outputs.
- Each task owns a distinct output directory.
- Tasks do not rely on accidental execution order between independent tasks.
- Tasks do not use shared temporary files without synchronization.
- Tasks do not mutate the same external state in conflicting ways.
- Custom tasks declare their inputs, outputs, and dependencies accurately.

If a build only succeeds when parallel execution is turned off, there may be a race condition or shared output. Disabling parallel execution can help isolate the issue, but you should fix the tasks or shared data instead of relying long-term on accidental ordering.

## 9. What Is a Circular Dependency?

A valid dependency graph must allow nodes to be ordered so that every prerequisite is processed before its consumer. If following edges leads back to the starting node, you have a **cycle** (circular dependency).

Example of two projects depending on each other:

```mermaid
flowchart LR
    A[project-a] --> B[project-b]
    B --> A
```

Following dependency declarations:

- `project-a` declares a dependency on `project-b`.
- `project-b` in turn declares a dependency on `project-a`.

There is no valid starting point to produce outputs for one project before the other if their compile/artifact tasks require each other's results.

Circular dependencies can also appear at the task level even when the project graph has no cycle. For example:

```mermaid
flowchart TD
    A[generateSchema] --> B[generateClient]
    B --> C[generateSchema]
```

Task `generateSchema` needs the output of `generateClient`, while `generateClient` needs the output of `generateSchema`. Gradle cannot execute both in prerequisite order because each waits for the other.

## 10. Circular Dependencies Between Java Projects

Suppose `service-a` needs classes from `service-b`:

```kotlin
// service-a/build.gradle.kts
dependencies {
    implementation(project(":service-b"))
}
```

Then `service-b` also declares:

```kotlin
// service-b/build.gradle.kts
dependencies {
    implementation(project(":service-a"))
}
```

Both projects can form a closed producer/consumer dependency loop. With the Java Plugin, compiling or producing variants for one project can require the artifact of the other, leading to a cycle in the task graph and Gradle reporting a circular dependency.

An error output might look like:

```text
Circular dependency between the following tasks:
:service-a:compileJava
\--- :service-b:jar
     \--- :service-b:compileJava
          \--- :service-a:jar
               \--- :service-a:compileJava
```

This is an illustrative log. Actual task names depend on the plugins and variants Gradle selects.

### Why Is This Cycle Hard to Resolve?

- `service-a` needs classes from `service-b` to compile.
- `service-b` needs classes from `service-a` to compile.
- Neither module can complete the other's prerequisite first.
- Changing `implementation` to `api` does not remove the dependency relationship.
- Adding `mustRunAfter` does not resolve a dependency cycle; it only orders tasks already in the graph.

Circular dependencies are usually a sign that two modules share unclear responsibilities or that module boundaries were split improperly.

## 11. Circular Dependencies Between Tasks in the Same Project

A task can be registered with dependencies that create a direct cycle:

```kotlin
tasks.register("prepareReport") {
    dependsOn("generateReport")
}

tasks.register("generateReport") {
    dependsOn("prepareReport")
}
```

When invoking either task, Gradle traverses the dependencies and returns to the starting task. Because the task graph cannot be ordered, the build fails with a circular dependency message.

Another cycle can appear indirectly through multiple tasks:

```text
compileJava
  -> generateSources
      -> validateSchema
          -> packageMetadata
              -> compileJava
```

Two tasks do not have to declare direct dependencies on each other; a cycle can span multiple hops. Read the full chain reported by Gradle rather than fixing only the last edge you notice.

### Cycles via Inputs/Outputs

Custom tasks can create a cycle if:

- Task A reads the output of B.
- Task B reads the output of C.
- Task C reads the output of A.

When wiring providers/file collections, Gradle can infer task dependencies from producer outputs to consumers. This is helpful behavior when the graph is valid, but if input/output data forms a loop, the task graph can also form a cycle.

## 12. How to Detect Circular Dependencies

Gradle typically detects task dependency cycles while building the task graph, before executing the tasks caught in the cycle. The error message usually lists the tasks involved in the loop.

A diagnostic workflow:

1. Read the entire `Circular dependency` message and record the task paths.
2. Categorize which project and task each node belongs to.
3. Open the build scripts of the involved projects and check project dependencies and task `dependsOn` declarations.
4. Check whether task input/output providers create implicit dependencies.
5. Redraw the dependency edges in one consistent direction.
6. Identify which module or task is carrying two responsibilities that need separating.
7. Fix the relationship and re-verify the graph with `--dry-run` or a suitable build.

Helpful commands:

```bash
./gradlew projects
./gradlew tasks --all
./gradlew :application:build --dry-run
./gradlew :application:build --info
```

- `projects` lists project paths in the build.
- `tasks --all` helps locate tasks registered across projects.
- `--dry-run` shows planned tasks without executing actions.
- `--info` provides additional detail about configuration and execution.

If the graph has a cycle, `--dry-run` may still fail when Gradle cannot build an execution plan. That is still useful because the graph error is caught before running task actions.

### Viewing Module Dependencies

To understand where a project gets its libraries from, use:

```bash
./gradlew :application:dependencies --configuration compileClasspath
./gradlew :application:dependencyInsight --dependency domain --configuration compileClasspath
```

These commands display the dependency graph of a configuration, not the full task graph. They help trace project/module dependencies and version resolution, while `--dry-run` lets you inspect the task execution graph.

## 13. Breaking Circular Dependencies at the Module Architecture Level

The right fix is usually to reshape module boundaries so dependencies flow in a single direction.

### Extracting Shared Contracts into a Third Module

If `service-a` and `service-b` both need certain interfaces or models, move the shared part into a smaller module, such as `service-contract`:

```mermaid
flowchart TD
    A[service-a] --> C[service-contract]
    B[service-b] --> C[service-contract]
```

Both services depend on the contract rather than directly on each other. The contract module holds only stable APIs, DTOs, or required interfaces, without implementations that pull dependencies back toward either service.

Structure:

```text
system/
├── service-contract/
├── service-a/
└── service-b/
```

Dependencies:

```kotlin
// service-a/build.gradle.kts
dependencies {
    implementation(project(":service-contract"))
}
```

```kotlin
// service-b/build.gradle.kts
dependencies {
    implementation(project(":service-contract"))
}
```

### Dependency Inversion

If `service-a` needs to call functionality in `service-b`, you can place an interface in a contract or domain abstraction module. `service-a` depends on the interface; the implementation is wired in a composition root or integration module.

```mermaid
flowchart TD
    A[service-a] --> I[shared contract]
    B[service-b implementation] --> I
    C[application composition] --> A
    C --> B
```

The goal is for low-level or contract modules not to depend back on high-level implementation modules.

### Splitting Modules Along Responsibility Boundaries

A single module may be mixing domain models, persistence implementations, and calls to other services. Separating those parts into modules with clear responsibilities keeps dependencies flowing cleanly:

```text
domain
  ↑
persistence-adapter
  ↑
application
```

The diagram shows dependencies in the direction of consumer depending on producer. In terms of build order, the producer is processed before the consumer.

### Do Not Create an Oversized Common Module

Extracting a contract does not mean dumping every class into a `common` module. A contract module should be small, focused, and have a stable API. If it depends back on implementation modules, the cycle has only been moved elsewhere.

## 14. Breaking Circular Dependencies at the Task Level

When a cycle lies inside a custom task graph, identify what data genuinely needs to be passed and split responsibilities.

Suppose:

- `generateSchema` produces a schema file.
- `generateClient` reads the schema to generate client sources.
- `validateSchema` needs to check the schema before the generator runs.

A valid graph can be:

```mermaid
flowchart LR
    A[prepareSchema] --> B[validateSchema]
    B --> C[generateClient]
    C --> D[compileJava]
```

The `prepareSchema` task must not depend back on `generateClient`. If information from the generated client is needed for a check, split that verification step into a post-generation task or design an independent schema input.

Several fixes:

- Split a task with multiple responsibilities into smaller tasks.
- Pick a single canonical data source instead of having two tasks generate mutually dependent outputs.
- Feed the producer task's output provider into the consumer's input.
- Avoid declaring `dependsOn` solely to force ordering when no data dependency exists.
- Never let two tasks write to the same output directory.
- Move cleanup actions into a finalizer if they must run after the main task.

If two tasks only need to run in sequence when both are requested, `mustRunAfter` may be appropriate. However, if B needs an output produced by A, use a proper dependency and connect inputs/outputs explicitly.

## 15. Distinguishing Project Dependency Cycles from Ordering Rule Cycles

Not every circular ordering relationship is equivalent to a dependency cycle.

- `dependsOn` pulls tasks into the graph and creates a prerequisite. A dependency cycle prevents Gradle from determining an execution order.
- `mustRunAfter` and `shouldRunAfter` do not add tasks to the graph. They only affect order when tasks have already been requested.
- `finalizedBy` adds the finalizer to the graph after the finalized task.

For example, if task A `mustRunAfter` B, but B is not requested, Gradle does not automatically run B. Therefore, you cannot use an ordering rule to replace a prerequisite.

When Gradle reports a cycle, inspect the task paths in the message and identify which edges are true dependencies and which are ordering constraints. Do not delete a required data dependency just to clear the cycle; fix the data design or split responsibilities instead.

## 16. How Does a Composite Build Differ from a Multi-Project Build?

A multi-project build uses a single settings file to declare multiple projects belonging to the same build:

```kotlin
include(":domain", ":application")
```

A composite build brings an independent Gradle build into another build using `includeBuild`:

```kotlin
includeBuild("../shared-build-logic")
```

An included build has its own settings, project graph, and lifecycle. Composite builds are commonly used to develop plugins/build logic or replace an external module with a source build during development.

Do not confuse `includeBuild` with `include`:

| Syntax | Meaning |
|---|---|
| `include(":domain")` | Adds project `:domain` to the same multi-project build |
| `includeBuild("../shared-library")` | Combines an independent build into a composite build |

Composite builds also have their own dependency substitution and build relationship rules. They are not an automatic fix for circular dependencies between modules within a single multi-project build. If two modules still require each other's APIs in a closed loop, fix their boundaries or dependency model.

## 17. Common Design Mistakes That Create Cycles

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Two projects declare `implementation(project(...))` on each other | Modules depend on each other | Extract a shared contract/API or invert the dependency |
| Tasks A and B `dependsOn` each other | Bidirectional task dependency declaration | Pick a single prerequisite direction, split tasks if needed |
| Compile task of module A needs JAR B and compile B needs JAR A | Project dependency cycle propagates down to the task graph | Rework module boundaries |
| Generator reads output produced by itself or a dependent task | Circular input/output dependency | Choose an independent data source and separate stages |
| Root task depends on subproject task, subproject depends back on root task | Aggregate task wired backward | Keep aggregation on one side with no reverse dependency |
| Build only succeeds with parallel disabled | Likely shared output or race condition | Separate outputs, declare dependencies, remove shared state |
| Added `mustRunAfter` yet prerequisite task still does not run | Confused ordering with dependency | Use `dependsOn` when a real prerequisite is needed |
| Used `evaluationDependsOn` to try to control build order | Confused configuration order with task execution | Declare proper project/task dependencies |

## 18. Practices for Designing a Maintainable Dependency Graph

- **Keep dependency direction clear:** application modules can depend on domain and adapters; domain does not depend back on applications.
- **Separate API from implementation:** shared interfaces/DTOs can reside in a small contract module.
- **Do not let low-level modules know about high-level modules:** apply dependency inversion when bidirectional business communication is needed.
- **Use project dependencies for inter-module relationships:** let Gradle choose matching variants and producer tasks.
- **Use task dependencies for build-specific work:** do not use project dependencies in place of task relationships unrelated to components.
- **Add ordering rules only when needed:** unnecessary dependencies complicate the graph and restrict parallelism.
- **Each task owns its own output:** avoid multiple tasks writing to the same directory.
- **Declare inputs/outputs accurately:** Gradle can infer producer/consumer relationships and validate correctness.
- **Do not rely on `include` order or script line order:** the graph must accurately describe real dependencies.
- **Keep contract modules small:** avoid turning shared modules into dumping grounds for all kinds of code.

## 19. Workflow for Diagnosing and Resolving a Circular Dependency

When Gradle reports a circular dependency, you can follow this workflow:

1. **Read the full error message:** record all project paths and task paths in the cycle.
2. **Identify the error layer:** project dependency cycle, task dependency cycle, or input/output cycle.
3. **Draw the graph:** use consistent arrows and note explicitly whether arrows mean "consumer depends on producer" or "producer runs before consumer."
4. **Find the cycle-forming edge:** inspect `dependencies`, `dependsOn`, providers/outputs, and custom plugins.
5. **Identify true data needs:** which module/task actually needs which data?
6. **Split responsibilities:** create a contract module, move interfaces, or break tasks into one-way steps.
7. **Remove unnecessary dependencies:** drop relationships added solely to force ordering when no data dependency exists.
8. **Re-verify the task graph:** use `--dry-run` or run the smallest relevant task.
9. **Check other modules:** build consumers and affected projects to ensure changes did not drop needed dependencies.
10. **Keep the graph directed and acyclic:** every dependency should trace back to a foundational producer.

Common commands:

```bash
./gradlew projects
./gradlew tasks --all
./gradlew :application:compileJava --dry-run
./gradlew :application:build --info
./gradlew :application:dependencies --configuration compileClasspath
```

If a cycle appears on a specific task, invoke the smallest possible task path to narrow the graph under analysis. If the error only occurs when running root `build`, check aggregate tasks and dependencies added in the root build script.

## 20. Comprehensive Example: From Circular Dependency to Unidirectional Graph

Initially, two modules depend on each other:

```mermaid
flowchart LR
    A[order-service] --> B[customer-service]
    B --> A
```

`order-service` needs the `Customer` model from `customer-service`, while `customer-service` needs `OrderLookup` from `order-service`. Both modules are mixing domain models with service implementations.

Extracting shared contracts:

```text
order-system/
├── customer-contract/
├── order-domain/
├── customer-service/
└── order-service/
```

New dependency orientation:

```mermaid
flowchart TD
    A[customer-service] --> C[customer-contract]
    B[order-service] --> C
    B --> D[order-domain]
    E[application-composition] --> A
    E --> B
```

`customer-contract` holds the data types/interfaces both sides need to exchange. `order-domain` holds the order business model. `customer-service` and `order-service` implement their own features. The composition module wires implementations at the application level.

The build order under the new dependencies can start from the contract and domain, move to the services, and then reach the composition module. Each consumer only needs artifacts from lower-layer producers.

## 21. Key Principles to Keep in Mind

Gradle does not build modules in the order they appear in settings or by the order of lines in `dependencies`. It constructs a task graph from requested tasks, project dependencies, task dependencies, and input/output relationships. A project dependency tells Gradle that a consumer module requires a producer module's component; the task graph then determines which tasks must run to produce that component.

A valid graph must allow prerequisites to be ordered before consumers. If projects or tasks depend on each other in a closed loop, Gradle cannot create an execution plan and will report a circular dependency. The sustainable fix is to identify the data that truly needs sharing, extract contracts/APIs, or break tasks into one-way steps. Use `dependsOn` for genuine dependencies, `mustRunAfter`/`shouldRunAfter` for ordering between already-selected tasks, and `finalizedBy` for post-task work. When the graph is clear and outputs are kept separate, Gradle can build in the right order, detect errors early, and run independent parts in parallel.
