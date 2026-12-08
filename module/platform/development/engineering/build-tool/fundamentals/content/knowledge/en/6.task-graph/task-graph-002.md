# Directed Acyclic Graph (DAG) in Builds

A build pipeline consists of many tasks with before-and-after relationships: source code compilation must finish before packaging; resources must be copied into the output before packaging; test code must be compiled before running tests. As a project grows, these tasks form a network of dependencies rather than just a sequential list of commands.

Build tools describe that network using a **directed acyclic graph**, commonly called a **DAG**. A DAG tells the build tool which tasks must finish first, which tasks can run independently, and when the final product can be produced.

This lesson introduces the structure of a DAG, how to read dependency edges, execution order, cycle detection, and how build tools such as Gradle and Maven use dependency relationships in a build pipeline.

## 1. What Is a DAG?

DAG stands for *Directed Acyclic Graph*, meaning a graph that is directed and contains no cycles.

A graph consists of two main components:

- **Vertex (or node):** represents an object in the graph. In a build, a vertex typically represents a task such as compiling, copying resources, running tests, or packaging.
- **Directed edge:** represents a dependency or ordering relationship between two vertices.

**Directed** means edges go in one direction. If there is an edge A → B, we read it as A must finish before B, because B needs a result or condition provided by A.

**Acyclic** means you cannot follow directed edges and return to the starting vertex. In other words, there is no dependency chain where A needs B, B needs C, and C needs A.

Simple example:

```mermaid
flowchart LR
    A["Compile source code"] --> B["Run tests"]
    B --> C["Package"]
```

In this graph:

- Compilation must finish before running tests.
- Testing must finish before packaging.
- There is no path leading back to the initial task.

This is a DAG because the edges are directed and do not form a cycle.

## 2. How Does a DAG Represent a Build Pipeline?

Consider a Java project with main source code, resources, test code, and a JAR creation step. The build tool can model these pieces of work as tasks:

- Compile main source code.
- Copy main resources.
- Prepare main outputs.
- Compile test source code.
- Copy test resources.
- Run tests.
- Create JAR.
- Complete the verification and packaging task groups.

Not all tasks have to run sequentially. Compiling main source code and copying main resources can be independent if they do not share outputs. Once both finish, the build tool can prepare outputs or package.

An illustrative DAG:

```mermaid
flowchart TD
    A["Main source code"] --> C["Compile main code"]
    B["Main resources"] --> D["Copy resources"]
    C --> E["Main output"]
    D --> E
    E --> F["Compile test code"]
    G["Test code"] --> F
    H["Test resources"] --> I["Copy test resources"]
    F --> J["Run tests"]
    I --> J
    E --> J
    E --> K["Create JAR"]
    J --> L["Verification complete"]
    K --> M["Packaging complete"]
    L --> N["Build complete"]
    M --> N
```

The diagram is a conceptual example of prerequisite relationships. Actual tasks, task names, and how the build tool connects them depend on plugins, configuration, and project type.

An edge in the graph represents a dependency condition. For instance, if the packaging task needs compiled classes, the graph must have a dependency path from the compilation task to the packaging task. A build tool should not guess ordering solely from task names or the order in which we write them in a configuration file.

## 3. Reading Dependency Edges Correctly

In this lesson, we use the convention:

**A → B means A is a prerequisite of B; B can only run after A finishes.**

Example:

```mermaid
flowchart LR
    A["compileJava"] --> B["jar"]
```

We understand that the JAR creation task needs Java compilation results. If the `jar` task is run, the build tool finds the required prerequisite tasks and executes them in the appropriate order.

A task can have multiple dependencies:

```mermaid
flowchart TD
    A["compileJava"] --> C["classes"]
    B["processResources"] --> C
```

The `classes` task needs both compiled Java classes and processed resources. Therefore, both `compileJava` and `processResources` must finish before `classes`.

A task can also be a dependency of multiple other tasks:

```mermaid
flowchart TD
    A["classes"] --> B["jar"]
    A --> C["test"]
```

Main outputs can be used to create a JAR and to run tests. A prerequisite task can be shared in the graph; the build tool does not need to re-execute the same task multiple times just because multiple downstream tasks need it.

### Direct and indirect dependencies

Suppose:

```mermaid
flowchart LR
    A["compileJava"] --> B["classes"]
    B --> C["jar"]
```

- `compileJava` is a direct dependency of `classes`.
- `classes` is a direct dependency of `jar`.
- `compileJava` is an indirect (transitive) dependency of `jar`, because `jar` needs `classes` and `classes` needs `compileJava`.

When `jar` is requested, the build tool needs to complete the entire prerequisite chain. Users usually only need to request the target task; the build tool derives the tasks to run from the dependency graph.

## 4. Valid Execution Order: Topological Order

Because a DAG has no cycles, we can arrange the vertices in an order such that every prerequisite vertex appears before any vertex that depends on it. This order is called a **topological order**.

Given the graph:

```mermaid
flowchart LR
    A["Download dependencies"] --> C["Compile"]
    B["Copy resources"] --> C
    C --> D["Run tests"]
    C --> E["Create JAR"]
```

One valid topological order could be:

1. Download dependencies.
2. Copy resources.
3. Compile.
4. Run tests.
5. Create JAR.

Another order can also be valid:

1. Copy resources.
2. Download dependencies.
3. Compile.
4. Create JAR.
5. Run tests.

The first two tasks are independent of each other, and the last two tasks are also independent in the illustrative graph. Thus, a DAG can have multiple different topological orders.

What is mandatory is that every dependency must finish before its dependent task. The build tool is free to choose the order among independent tasks as long as that relationship is not violated.

### Topological sorting algorithm

A common way to find a topological order is Kahn's algorithm:

1. Count the number of incoming dependencies for each vertex, called its indegree.
2. Put all vertices with indegree 0 into a queue.
3. Remove a vertex and append it to the result order.
4. For each edge from that vertex to another vertex, decrement the target vertex's indegree by 1.
5. If a vertex's indegree becomes 0, add it to the queue.
6. Repeat until the queue is empty.
7. If the number of vertices in the result equals the total number of vertices, we have a topological order. If unprocessed vertices remain, the graph has a cycle.

Pseudocode example:

```text
ready = all vertices with indegree equal to 0
order = empty list

while ready is not empty:
    current = remove a vertex from ready
    append current to order

    for each vertex next that current has an edge to:
        decrement indegree[next] by 1

        if indegree[next] equals 0:
            add next to ready

if length of order is less than number of vertices:
    report cycle detected
else:
    order is a valid topological order
```

With an adjacency list, Kahn's algorithm has $O(V + E)$ complexity, where $V$ is the number of vertices and $E$ is the number of edges. This means topological sorting can be performed efficiently even when the graph has many tasks and dependencies.

## 5. What Problems Do Dependency Cycles Cause?

A DAG must have no cycles. If task A needs task B, B needs C, and C needs A, no task can start while satisfying all dependency conditions.

Example:

```mermaid
flowchart LR
    A["Task A"] --> B["Task B"]
    B --> C["Task C"]
    C --> A
```

These relationships mean:

- A waits for B.
- B waits for C.
- C waits for A.

No topological order satisfies all three conditions. The build tool may report a circular dependency or cycle detected error and stop the build.

### Common causes

- Task A declares a dependency on B while B depends on A.
- Two modules depend on each other.
- A task that generates an input file depends on a task that needs that very file.
- Source set configuration or a custom task creates a reverse dependency.
- A plugin adds a task relationship incompatible with the build structure.

### How to resolve

When encountering a cycle error, read the build tool message to identify the chain of tasks or modules forming the loop. Then:

1. Determine the meaning of each dependency.
2. Find which task actually needs another task's output.
3. Remove unnecessary dependencies.
4. Extract shared parts into a third task or module if both sides need it.
5. If you only need ordering when both tasks are selected, consider an ordering relationship instead of a true dependency.
6. Re-run the build to confirm the graph no longer has cycles.

Do not remove a dependency just to make the error disappear. If a task genuinely needs an output, that dependency must be kept or modeled properly.

## 6. How Is a Dependency Different from an Ordering Constraint?

A common point of confusion is that **dependency** and **execution order** are not the same thing.

A dependency means task B needs task A, so requesting B pulls in running A.

An ordering constraint only states that if both A and B are selected to run, one task must execute before the other. It does not automatically cause the other task to be selected.

Example in Gradle:

```groovy
tasks.register("generateReport") {
    doLast {
        println("Generate report")
    }
}

tasks.register("cleanup") {
    doLast {
        println("Cleanup temporary files")
    }
}

tasks.named("cleanup") {
    mustRunAfter("generateReport")
}
```

The `mustRunAfter` relationship here only requires `cleanup` to run after `generateReport` if both tasks are in the task graph. If only `cleanup` is invoked, Gradle does not automatically run `generateReport` just because of this constraint.

Comparison of several Gradle mechanisms:

| Mechanism | Meaning | Automatically brings the other task into the graph? |
|---|---|---|
| `dependsOn` | Declares a true dependency | Yes |
| `mustRunAfter` | Enforces ordering when both tasks are already selected | No |
| `shouldRunAfter` | Suggests ordering when applicable | No |
| `finalizedBy` | Runs a finalizer task after the specified task | Yes, when the finalized task runs |

Example of a true dependency:

```groovy
tasks.register("generateConfig") {
    doLast {
        println("Generate config")
    }
}

tasks.register("packageApp") {
    dependsOn("generateConfig")
    doLast {
        println("Package application")
    }
}
```

When `packageApp` is invoked, Gradle adds `generateConfig` to the task graph because `packageApp` depends on it.

If `cleanup` is invoked in the `mustRunAfter` example without requesting `generateReport`, Gradle only runs `cleanup`. This is why you must choose the right relationship type: dependencies express a need for inputs or results; ordering constraints express order when tasks are already selected.

## 7. DAG in Gradle

Gradle constructs a task graph from requested tasks and their dependencies. The Java Plugin provides many common tasks, for example:

- `compileJava`: compiles main source code.
- `processResources`: processes and copies main resources.
- `classes`: aggregates main outputs.
- `compileTestJava`: compiles test code.
- `processTestResources`: processes test resources.
- `test`: runs tests.
- `jar`: creates a JAR.
- `assemble`: produces artifacts.
- `check`: runs verification steps.
- `build`: combines verification and packaging steps.

A simplified graph can be represented as follows:

```mermaid
flowchart TD
    A["compileJava"] --> C["classes"]
    B["processResources"] --> C
    C --> D["compileTestJava"]
    E["processTestResources"] --> F["testClasses"]
    D --> F
    F --> G["test"]
    C --> G
    C --> H["jar"]
    H --> I["assemble"]
    G --> J["check"]
    I --> K["build"]
    J --> K
```

This is a conceptual diagram to understand relationships between Java Plugin task groups; the exact graph also depends on Gradle version, plugins, source sets, and project configuration.

### 7.1. Declaring a dependency with dependsOn

You can create custom tasks and declare prerequisite tasks:

```groovy
tasks.register("prepareFiles") {
    doLast {
        println("Prepare files")
    }
}

tasks.register("createArchive") {
    dependsOn("prepareFiles")

    doLast {
        println("Create archive")
    }
}
```

When running:

```bash
./gradlew createArchive
```

Gradle builds a task graph with `prepareFiles` before `createArchive`. If `prepareFiles` fails, the dependent task cannot proceed normally.

### 7.2. Declaring inputs and outputs

A task should explicitly declare its input and output files so Gradle can understand the task's work:

```groovy
def generatedFile = layout.buildDirectory.file("generated/config.txt")

tasks.register("generateConfig") {
    outputs.file(generatedFile)

    doLast {
        def output = generatedFile.get().asFile
        output.parentFile.mkdirs()
        output.text = "mode=production"
    }
}

tasks.register("printConfig") {
    dependsOn("generateConfig")
    inputs.file(generatedFile)

    doLast {
        println(generatedFile.get().asFile.text)
    }
}
```

In the example:

- `generateConfig` creates `config.txt`.
- `printConfig` depends on `generateConfig`.
- `printConfig` declares the file it needs to read as an input.
- Gradle has more information to track task status and determine when results are still valid.

When a task has accurately declared inputs and outputs, Gradle can check whether the task needs to run again. Without proper declarations, the build tool may fail to detect changes or fail to leverage incremental builds and the build cache effectively.

## 8. DAG in Maven

Maven has a different execution model from Gradle. Maven organizes builds using **lifecycles** consisting of ordered phases, such as:

```text
validate → compile → test → package → verify → install → deploy
```

Plugin goals are bound to corresponding phases. When a phase is invoked, Maven executes earlier phases in the lifecycle in order. For example, invoking `package` runs the necessary phases before `package`, including `compile` and `test` under standard lifecycle configuration.

Maven must also handle dependencies between modules in a multi-module project. For example:

```mermaid
flowchart LR
    A["module-core"] --> B["module-service"]
    B --> C["module-app"]
```

If `module-service` depends on `module-core` and `module-app` depends on `module-service`, the Maven Reactor needs to build the modules in the appropriate order: core before service, service before app.

This module relationship can be viewed as a DAG. The Maven Reactor orders modules according to dependency relationships so that required modules are built before modules that use them. If modules depend on each other circularly, Maven cannot produce a valid build order.

Note the distinction between the two organizational approaches:

- Gradle represents many build tasks as a task graph.
- Maven uses lifecycle phases and plugin goals to orchestrate steps, while the Maven Reactor orders modules based on inter-project dependencies.

Both must ensure prerequisites are satisfied, though their configuration and execution models are not identical.

## 9. How Does a DAG Help Builds Run in Parallel?

An important benefit of a DAG is helping the build tool identify independent tasks.

Suppose:

```mermaid
flowchart TD
    A["Compile module A"] --> C["Create artifact"]
    B["Compile module B"] --> C
```

Both compilation tasks A and B must finish before creating the artifact. If they do not depend on each other and do not contend for resources, the build tool can execute them in parallel.

Conversely, the artifact creation task cannot run before A and B complete, because it needs the results of both.

### 9.1. Conditions for safe parallel execution

Tasks can run in parallel when:

- There is no dependency path between them.
- Each task has properly declared inputs and outputs.
- They do not unintentionally overwrite the same file or directory.
- They do not concurrently modify shared state without synchronization.
- Plugins and custom tasks support parallel execution.

Just because two tasks have no direct connecting edge does not guarantee they are safe to run in parallel. Conflicts may still exist through shared files, environment variables, or external services that the configuration has not modeled.

### 9.2. Parallelism depends on the graph

If every task lies on a single dependency chain, most work must run sequentially:

```mermaid
flowchart LR
    A["A"] --> B["B"] --> C["C"] --> D["D"]
```

If the graph has multiple independent branches, there are more opportunities for parallel execution:

```mermaid
flowchart TD
    A["Prepare"] --> B["Compile module A"]
    A --> C["Compile module B"]
    A --> D["Process resources"]
    B --> E["Integrate"]
    C --> E
    D --> E
```

After preparation completes, the three branches can execute independently. The integration task must wait for all three branches to finish.

The number of tasks that can run in parallel at one time also depends on worker count, build configuration, machine resources, and external system limits.

## 10. DAG, Incremental Build, and Build Cache

A DAG describes the relationships between tasks and the order required to execute them. It does not by itself decide whether a task needs to run again.

These are two different questions:

- **DAG:** Which tasks need to be executed, and which task must wait for which?
- **Incremental build or cache:** For a task with previous results, are those results still valid to reuse?

For example, a compilation task depends on source code and compiler configuration. If the relevant inputs have not changed and the build tool can verify that outputs are still valid, the task can be marked up-to-date or use cached results instead of re-executing.

However, the task can still be in the graph. The build tool needs to know it is part of the workflow and check its status before deciding to execute or skip it.

Common concepts:

| Concept | Role |
|---|---|
| Task graph / DAG | Describes dependency relationships and ordering |
| Up-to-date checking | Determines whether a task's outputs still match its current inputs |
| Incremental build | Only processes the necessary parts after inputs change |
| Build cache | Reuses previously produced task results when cache conditions match |

If a task does not fully declare its inputs and outputs, it is difficult for the build tool to accurately determine when old results are still usable. Thus, proper task modeling both makes the DAG clear and supports build optimization.

## 11. What Happens When a Task Fails?

Suppose the `compileJava` task fails. Downstream tasks that need its output, such as `classes`, `test`, or `jar`, cannot proceed normally.

```mermaid
flowchart TD
    A["compileJava"] --> B["classes"]
    B --> C["test"]
    B --> D["jar"]
    C --> E["check"]
    D --> F["assemble"]
    E --> G["build"]
    F --> G
    A -. "fails" .-> H["Build reports error"]
```

The build tool typically stops or marks dependent tasks as unable to continue, depending on policy and task type. Some independent tasks may have already run or may still complete, but tasks needing the failed output cannot produce valid results.

When reading build logs, find the first failing task and the root error message. Downstream skipped tasks are usually a consequence of an earlier failure, not necessarily an independent cause.

## 12. Common Mistakes When Declaring a DAG

| Symptom | Possible cause | Resolution |
|---|---|---|
| Build reports circular dependency | Two or more tasks depend on each other in a cycle | Identify the dependency chain and remove the invalid relationship |
| Task runs before input file is generated | Missing dependency or incorrect input/output declaration | Declare the file-producing task as a prerequisite of the consuming task |
| Task re-runs even when inputs are unchanged | Missing input/output declarations or task does not support up-to-date | Declare full inputs and outputs |
| Tasks run in parallel and overwrite files | Two tasks share the same output | Separate outputs or establish an appropriate dependency |
| Task does not run when expected | Only `mustRunAfter` was declared, no dependency | Use `dependsOn` if the task genuinely needs the other task |
| Build runs in an unexpected order | Relied on declaration order instead of dependencies | Model dependencies or appropriate ordering constraints |
| One failing task causes many tasks to be skipped | Downstream tasks need the failed task's results | Find the root error in the first prerequisite task |

Do not try to fix ordering issues by adding lots of ordering constraints. First, determine the actual data relationship: which task produces something another task needs? That answer usually indicates whether to use a dependency or an ordering constraint.

## 13. How to Design a Maintainable Dependency Graph

A clear DAG helps the team understand the build and reduces errors. When designing tasks or modules, apply the following principles:

### Each task should have a single clear responsibility

A compilation task should focus on compiling; a resource copy task should handle resources; a packaging task should aggregate outputs. Overly large tasks make dependency relationships hard to read and hard to reuse.

### Declare dependencies based on needed outputs

If task B reads a file produced by task A, declare the relationship so the build tool knows B needs to wait for A. Do not rely on the accidental order in which a task happened to run in a previous build.

### Avoid unnecessary dependencies

If task B does not use A's results, do not declare A as a dependency just to force an order. Unnecessary dependencies can reduce parallelism and cause changes in A to trigger unrelated work.

### Avoid cycles between modules

A module should have a clear dependency direction. If two modules need shared functionality, consider moving that functionality to a third module so both depend on it.

### Declare inputs and outputs accurately

The build tool needs to know what a task reads and produces. Accurate declarations help track changes, avoid overwrites, and support caching.

### Keep custom tasks reusable

Tasks should receive inputs and outputs via configuration properties rather than relying on hardcoded paths or external state. This makes tasks easier to test and easier to wire into the DAG.

## 14. Key Takeaways

- A DAG is a directed graph containing no cycles.
- Vertices represent tasks or modules; an edge A → B means A must finish before B.
- A task can have multiple dependencies, and a dependency can be shared by multiple tasks.
- A topological order is a valid ordering in which every prerequisite appears before its dependent task.
- Dependency cycles make it impossible to produce a topological order and usually cause the build tool to fail with an error.
- In Gradle, `dependsOn` creates a dependency; `mustRunAfter` and `shouldRunAfter` only adjust ordering when the involved tasks are already selected.
- Maven uses lifecycle phases and plugin goals; the Maven Reactor orders modules according to dependencies.
- A DAG helps the build tool find independent tasks to run in parallel when safe.
- A DAG is not the same as incremental builds or the build cache; those mechanisms decide whether a task needs to execute or if results can be reused.
- Accurately declaring dependencies, inputs, and outputs makes builds understandable, stable, and efficient.

## 15. Self-Check

1. What is a DAG? What do the two properties "directed" and "acyclic" mean?
2. If there is an edge A → B, which task must finish first?
3. Why can a DAG have multiple valid topological orders?
4. What happens if A depends on B, B depends on C, and C depends on A?
5. In Gradle, how does `dependsOn` differ from `mustRunAfter`?
6. Why can a build tool run two independent tasks in parallel?
7. Why might two tasks with no direct dependency still be unsafe to run in parallel?
8. How does a DAG differ from incremental builds and the build cache?
9. How does the Maven Reactor use inter-module dependencies to determine build order?
10. If a task needs to read a file created by another task, what information must be declared for the build tool to construct the graph accurately?

When you can read a DAG, identify prerequisites, explain topological ordering, and find the cause of cycles, you understand how a build tool orchestrates work in a multi-task, multi-module build pipeline.
