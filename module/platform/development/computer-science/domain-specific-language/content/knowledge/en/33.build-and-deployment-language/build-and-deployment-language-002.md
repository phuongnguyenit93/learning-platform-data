# Dependency Graph

In build and deployment DSLs, a **dependency graph** is a model representing components and the relationships that a component requires before it can be created, tested, packaged, run, or deployed. Each vertex (node) represents a component such as a module, library, build task, artifact, service, or infrastructure resource. Each edge represents a directed relationship: one component needs another, or one operation must complete before another.

For example, a DSL application might need a compiler to transform source files into Java code; the Java code needs a runtime library to compile; the application is packaged into a container image; the image needs to be deployed after the database and network are ready. These relationships form a graph that helps the toolchain determine the processing order and identify what needs to be redone when inputs change.

~~~mermaid
flowchart TD
    A[DSL source] --> B[DSL compiler]
    C[Runtime library] --> D[Compile application]
    B --> D
    D --> E[Application artifact]
    E --> F[Container image]
    G[Base image] --> F
    H[Database service] --> I[Deploy application]
    F --> I
    J[Network] --> I
~~~

The dependency graph is the foundation of build orchestration, package resolution, incremental compilation, task scheduling, and deployment planning. It indicates which relationships are required, which are optional, which components can run in parallel, and where a change will affect the rest. In a DSL, these relationships should be explicitly described, typed, governed by version rules, and validated before execution.

## 1. What Is a Dependency Graph?

A graph is a structure consisting of a set of vertices and a set of edges. In a dependency graph, edges are usually directed because the relationship "A depends on B" differs from "B depends on A".

If module `application` needs module `domain`, we represent a directed relationship between the two nodes according to the model's convention. Some tools represent edges in the prerequisite-to-dependent direction for easier scheduling. What matters is that the DSL and engine agree on edge direction and how to interpret it.

### 1.1. Node

A node represents an object in the build or deploy system. A node may contain:

- A stable ID and display name.
- Component type: module, package, task, artifact, service, or resource.
- Version or revision.
- Configuration properties.
- Inputs and outputs.
- Current state.
- Origin and environment metadata.

### 1.2. Edge

An edge represents a relationship between two nodes. An edge can have labels such as `compile`, `runtime`, `requires`, `before`, `uses`, `deploy-after`, or `produces`. An edge can also hold version constraints, applicability conditions, or scheduling metadata.

### 1.3. Directed Graph

Dependencies are typically directed. If A needs B, creating A may have to wait for B. Edge direction helps identify predecessors, successors, and execution order.

### 1.4. Directed Acyclic Graph

A Directed Acyclic Graph (DAG) is a directed graph with no path returning to a starting node. Many build systems model task dependencies as a DAG so execution order can be sorted.

### 1.5. Graphs Are Not Necessarily DAGs

A dependency graph can contain cycles due to misconfiguration or because a domain relationship genuinely has loops. For ordinary build tasks and prerequisites, a cycle is usually an error because no linear execution order can satisfy all relationships.

### 1.6. Graphs vs. Trees

A tree is a special case of a graph where every node (except the root) has exactly one parent in the tree structure. Dependency graphs are usually not trees: multiple modules can depend on the same library, and one module can depend on multiple other modules.

## 2. Why Build and Deploy DSLs Need Dependency Graphs

When a project is small, users can run a few commands in manual order. When a project has many modules, plugins, libraries, artifacts, and services, this order becomes hard to manage.

### 2.1. Determining Build Order

If module B needs the output of module A, A must be built before B. The graph lets the engine infer order instead of relying on file order or a list remembered by the user.

### 2.2. Finding Affected Parts

When a module changes, the engine can traverse dependent nodes indirectly to determine which tasks need to re-run.

### 2.3. Parallel Execution

Two tasks with no direct or indirect dependency relationship can be executed concurrently if resources and side effects permit.

### 2.4. Early Configuration Error Detection

Graphs help detect missing modules, incompatible dependency versions, task cycles, missing resources, and invalid deployment relationships before running the pipeline.

### 2.5. Managing Transitive Dependencies

A module may depend on package A, while package A depends on package B. The graph shows that B is also in the dependency closure of the original module.

### 2.6. Explaining Results

When a build or deploy fails, the graph helps explain why a task ran, why an artifact needs a certain library, or why a service cannot be deployed yet.

## 3. Node Types in a Dependency Graph

A build and deploy system can contain many types of nodes. Classification helps apply appropriate rules to each type.

| Node type | Example | Role |
|---|---|---|
| Source node | DSL file, schema, resource definition | Input to the process |
| Module node | `domain`, `service`, `adapter` | Unit organizing code and dependencies |
| Package node | External library, plugin | Versioned component |
| Task node | `parse`, `compile`, `test`, `package` | Unit of work |
| Artifact node | JAR, image, manifest | Generated output |
| Service node | API, database, broker | Runtime component |
| Resource node | Network, volume, cluster | Deployment resource |
| Environment node | `dev`, `staging`, `production` | Configuration and deployment scope |

### 3.1. Source Node

A source node represents an input file or data. It can be DSL source, a schema, a template, a configuration file, or generated metadata.

### 3.2. Module Node

A module groups source, public APIs, dependencies, and build configuration into a reusable unit. A module can depend on other modules in the same workspace or external packages.

### 3.3. Task Node

A task is work such as parsing DSL, compiling, generating source, running tests, packaging, or publishing artifacts. Tasks typically have inputs, outputs, and prerequisites.

### 3.4. Artifact Node

An artifact is the result of a task, such as compiled classes, a JAR, an executable, a container image, a deployment manifest, or generated documentation. An artifact can become the input of another task or deployment node.

### 3.5. Runtime Resource Node

A resource node represents a database, network, volume, queue, secret reference, service account, or cluster. In a deployment graph, resources can be prerequisites for a service.

### 3.6. Environment Node

An environment node defines a scope such as development, staging, or production. The same service can be deployed to multiple environments with different configurations and dependencies.

## 4. Dependency Edge Types

Not all dependencies share the same meaning. A good DSL needs to distinguish relationship types so the build engine and deployment engine handle them properly.

| Edge type | Meaning | Example |
|---|---|---|
| Compile dependency | Needed during compilation | Module A uses types from B |
| Runtime dependency | Needed at runtime | Service uses a runtime library |
| Test dependency | Needed during testing | Module uses a test framework |
| Build dependency | Needed to execute build tasks | Compiler plugin |
| Plugin dependency | Needs a plugin or extension | Code generator plugin |
| Task ordering | This task must finish before that task | Generate before compile |
| Artifact dependency | One artifact needs another artifact | Image contains application JAR |
| Service dependency | One service needs another service | API needs database |
| Resource dependency | Needs infrastructure resource | Service needs network |
| Optional dependency | Only needed when feature is enabled | Metrics exporter |

### 4.1. Compile Dependency

A compile dependency provides types or symbols needed for the compiler to process a module. It typically affects the compile classpath or module resolution.

### 4.2. Runtime Dependency

A runtime dependency is needed when the application executes, but may not be needed during compilation if its API is not directly referenced.

### 4.3. Test Dependency

A test dependency is only needed for test sources or test tasks. Putting it into the runtime package can bloat the artifact or increase the risk surface.

### 4.4. Build Dependency

A build dependency is a tool or plugin used to produce artifacts. For example, a DSL compiler plugin can be a build dependency of an application module.

### 4.5. Task Ordering

Task ordering expresses a required sequence between two operations, even when the later task does not directly use the output of the earlier task. For example, a metadata generation task must run before a packaging task.

### 4.6. Optional Dependency

An optional dependency is only added to the graph when the corresponding feature is enabled or a configuration condition is satisfied. The engine should record why the node was added.

### 4.7. Dependency Is Not Synonymous with Ordering

Using a library and running one task before another may require distinct semantics. The DSL should not collapse all relationships into untyped edges, as doing so loses information about classpaths, runtime, and scheduling.

## 5. Representing Dependency Graphs in a DSL

A DSL can represent dependencies via module, task, or resource declarations.

### 5.1. Module Dependency Declarations

~~~text
module application {
    depends-on domain
    depends-on persistence
}

module persistence {
    depends-on domain
}
~~~

In the example, `application` needs `domain` and `persistence`; `persistence` also needs `domain`.

### 5.2. Task Dependency Declarations

~~~text
task compileDsl {
    input = files("src/main/dsl")
    output = directory("build/generated")
}

task compileJava {
    depends-on compileDsl
    input = files("src/main/java", "build/generated")
}
~~~

Task `compileJava` needs the output produced by `compileDsl`. The engine can infer execution order from prerequisite edges.

### 5.3. Artifact Dependency Declarations

~~~text
artifact applicationJar {
    produced-by packageApplication
}

artifact containerImage {
    requires applicationJar
    requires baseImage
}
~~~

Artifact graphs connect compilation, packaging, and container image steps.

### 5.4. Deployment Dependency Declarations

~~~text
service orderApi {
    requires database ordersDb
    requires network privateNetwork
}
~~~

The deployment engine must ensure prerequisite resources are ready according to the platform's semantics.

### 5.5. Inferred Graphs from Declarations

Users do not necessarily have to write the graph explicitly. The compiler or build planner can infer nodes and edges from module declarations, task inputs/outputs, plugins, and resource references.

### 5.6. Explicit vs. Inferred Graphs

Explicit graphs are easy to inspect but can duplicate information. Inferred graphs reduce boilerplate but need clear rules and tooling to display the inferred results so users understand which relationships the engine created.

## 6. DAGs and Execution Order

Build graphs usually need to be DAGs so they can be scheduled in dependency order.

### 6.1. Prerequisite

If task B needs the output of A, A is a prerequisite of B. A must complete successfully before B runs.

### 6.2. Topological Ordering

A topological ordering is a linear ordering of nodes in a DAG such that every node appears after all of its prerequisites. Multiple valid orderings can exist if the graph has independent branches.

Example:

~~~mermaid
flowchart TD
    A[Parse DSL] --> C[Generate source]
    B[Resolve dependencies] --> D[Compile]
    C --> D
    D --> E[Test]
    E --> F[Package]
~~~

`Parse DSL` and `Resolve dependencies` can run in parallel if there are no other dependencies. `Generate source` must complete before `Compile`; `Compile` must complete before `Test`.

### 6.3. Kahn's Algorithm

A common topological sort approach computes the indegree of each node, puts nodes with no prerequisites into a queue, and iteratively removes them while decrementing the indegree of successors. If unprocessed nodes remain at the end, the graph has a cycle.

### 6.4. Depth-First Search

DFS can use state colors or a stack to detect back edges and trace cycles. It can also produce a topological order by recording nodes upon recursion unwind.

### 6.5. Multiple Valid Orderings

If two tasks do not depend on each other, either order can be valid. The scheduler selects an order based on resources, priorities, cache, and concurrency limits.

### 6.6. Critical Path

The critical path is the path with the longest total execution duration in the DAG ignoring resource contention. This path sets a lower bound on total build completion time. Optimizing tasks on the critical path typically has a greater impact than optimizing a short branch.

## 7. Detecting and Handling Dependency Cycles

A cycle occurs when a node depends directly or indirectly on itself.

### 7.1. Direct Cycles

~~~text
module A {
    depends-on A
}
~~~

Module A depends on itself. This is usually a simple declaration mistake.

### 7.2. Indirect Cycles

~~~mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
    C --> A
~~~

A depends on B, B depends on C, and C depends on A. No linear build order can satisfy all prerequisites.

### 7.3. Useful Diagnostics

Cycle messages should show the path, such as `A -> B -> C -> A`, along with the file and declaration location of edges where available. A generic "circular dependency" message makes it hard for users to find the root cause.

### 7.4. Resolving Cycles

Interfaces or contracts can be extracted into a smaller module, dependencies inverted so high-level modules depend on abstractions, or unnecessary edges removed. For build tasks, tasks can be split into steps with clearer inputs/outputs.

### 7.5. Strongly Connected Components

A strongly connected component (SCC) is a set of nodes where every node can reach every other node in the set. An SCC with more than one node or with a self-loop indicates a cycle region. Tarjan's or Kosaraju's algorithm can find SCCs efficiently.

### 7.6. Intentional Cycles in Other Domains

Some domain graphs represent cyclic relationships, such as links between entities. That does not mean task dependencies are allowed to have cycles. Distinguish graph types and the semantics of each edge.

## 8. Direct and Transitive Dependencies

A component can depend on other nodes through multiple layers.

### 8.1. Direct Dependencies

A direct dependency is explicitly declared by a module or task. For example, `application` declares using `domain`.

### 8.2. Transitive Dependencies

If `application` depends on `domain` and `domain` depends on `common-utils`, then `common-utils` is a transitive dependency of `application`.

~~~mermaid
flowchart TD
    A[Application] --> B[Domain]
    B --> C[Common Utils]
    A --> D[HTTP Runtime]
    D --> E[Logging API]
~~~

`Application` has direct dependencies `Domain` and `HTTP Runtime`; `Common Utils` and `Logging API` are transitive dependencies.

### 8.3. Dependency Closure

The dependency closure of a node is the set of all nodes reachable via dependency relationships. Build engines use closures to construct classpaths, package runtime contents, or determine prerequisites.

### 8.4. Duplicate Dependencies

Two branches can lead to the same package. The resolver needs to determine whether a single version can be shared or multiple versions must be kept via isolation mechanisms.

### 8.5. Exclusions

A module can exclude unnecessary transitive dependencies. Exclusions should be applied explicitly and checked to ensure excluded components are not still needed by other code.

### 8.6. Optional Transitive Dependencies

Optional dependencies may only be pulled in when the corresponding feature or adapter is used. The resolver should preserve conditional information to avoid adding unneeded packages.

## 9. Dependency Scopes

Scope indicates at which phase or within which boundary a dependency is used.

| Scope | Boundary |
|---|---|
| Compile | Compiling main sources |
| Runtime | Running the application |
| Test | Compiling and running tests |
| Build | Running build plugins/tools |
| Provided | Supplied by the runtime environment |
| Development | Used only during development |
| Deploy | Needed for deployment operations |
| Optional | Added only when a feature is enabled |

### 9.1. Compile Scope

Compile dependencies must be present when the compiler resolves types and symbols. They may not be needed in the runtime artifact if the API is only used at compile time.

### 9.2. Runtime Scope

Runtime dependencies are required when the application executes. If missing, the program may compile successfully but fail at startup or when invoking functionality.

### 9.3. Test Scope

Test frameworks and fixture libraries should be in test scope so they are not packaged with the production application.

### 9.4. Build Scope

Compiler plugins, formatters, or code generators are needed for the build process but are not necessarily application dependencies.

### 9.5. Provided Scope

A library may be provided by the runtime platform. The artifact does not bundle it, but must clearly document the runtime environment prerequisite.

### 9.6. Scope Propagation

Dependencies can propagate to consumers according to rules. For example, a public API may require types from another dependency to appear on the consumer's compile classpath. Export/transitive scope rules need to be specified.

### 9.7. Scope Mismatch

If runtime source references a package declared only in test scope, the build may succeed in tests while the production artifact lacks the library. Validators should detect this case.

## 10. Dependency Versions and Constraints

Packages or plugins often have multiple versions. Dependency graphs need version information so the resolver can select a compatible set of components.

### 10.1. Exact Version

~~~text
depends-on "org.example:domain-api:2.4.1"
~~~

An exact version makes an explicit selection, though it must be updated deliberately when upgrading.

### 10.2. Version Range

~~~text
depends-on "org.example:domain-api:[2.4,3.0)"
~~~

A range allows the resolver to pick a version within bounds. Open/closed endpoints and handling of pre-release versions must be defined.

### 10.3. Minimum Version

A constraint can require a version from a minimum threshold upward. However, newer versions are not guaranteed compatible if there are breaking changes or runtime limitations.

### 10.4. Semantic Versioning

Semantic Versioning (SemVer) typically uses `MAJOR.MINOR.PATCH`. Dependency constraints can use this information to express compatibility, though it is only reliable when publishers follow SemVer.

### 10.5. Version Catalogs

A project can manage versions centrally in a catalog to prevent multiple modules from declaring different versions of the same library.

### 10.6. Version Alignment

A group of packages may need the same release train or platform version. The resolver can use a BOM, platform constraints, or alignment rules to select synchronized versions.

### 10.7. Dynamic Versions

Constraints like `latest` or wide ranges can yield different results over time. This makes builds hard to reproduce without a lock file or resolution record.

### 10.8. Version Conflicts

If module A needs library X version 2.x while module B needs 3.x, the resolver must apply an explicit policy: select a compatible version, use multiple versions under isolation, or report a conflict.

## 11. Dependency Resolution

Dependency resolution is the process of finding a set of versions and artifacts that satisfy all graph constraints.

### 11.1. Collecting Requirements

The resolver reads direct dependencies, transitive dependencies, version ranges, exclusions, scopes, and platform constraints.

### 11.2. Fetching Metadata

Package metadata can come from a local cache, internal repository, or package registry. It describes versions, sub-dependencies, checksums, licenses, and compatibility.

### 11.3. Solving Constraints

The resolver finds a combination of versions satisfying all requirements. For incompatible constraints, it must show the dependency path leading to the conflict.

### 11.4. Conflict Resolution Policy

Some tools prefer the highest version, some use strict constraints, or require locked versions. Policies must be published because they affect build contents.

### 11.5. Capabilities and Variants

A package can publish multiple variants by platform, architecture, runtime, or feature. The resolver picks the variant matching consumer attributes.

### 11.6. Exclusion and Substitution

A dependency can be excluded or one module substituted for another. Substitution rules must be clearly bounded so the graph does not diverge far from initial declarations.

### 11.7. Resolution Reports

Reports should show direct dependencies, transitive dependencies, selected versions, rejected versions, constraints, and the path that brought each package into the graph.

## 12. Build Task Graphs

A build graph describes operations to perform and prerequisite relationships among them.

### 12.1. Task Inputs and Outputs

Tasks should declare inputs and outputs. The engine can infer dependencies if one task's output is used as another task's input.

~~~text
task generateJava {
    input = files("src/main/dsl")
    output = directory("build/generated/java")
}

task compileJava {
    input = files("src/main/java", "build/generated/java")
    output = directory("build/classes")
}
~~~

### 12.2. Explicit Dependencies

`compileJava depends-on generateJava` can be declared if the engine does not infer it from inputs/outputs. Explicit declarations must correspond to actual data relationships.

### 12.3. Task Graphs vs. Module Graphs

A module graph describes which module uses which module; a task graph describes which operation must run before another. A module can have multiple tasks, and each task has different dependencies.

### 12.4. Task Lifecycle

A build tool can have phases such as configuration, execution, and finalization. The task graph must identify which tasks were requested, which were pulled in, and which run after completion.

### 12.5. Finalizers and Cleanup

A cleanup task can run after another task even if that task fails. This is a distinct lifecycle relationship, not necessarily identical to a success prerequisite. The DSL needs to describe failure semantics clearly.

### 12.6. Tasks Without Outputs

Tasks with side effects like `publish` or `deploy` can still be nodes in the graph. Because there are no output files to fingerprint, the engine must specify caching and retry rules carefully.

## 13. Incremental Builds and Invalidation

Incremental builds only re-run parts affected by changes.

### 13.1. Input Fingerprints

The engine can compute fingerprints from file contents, configuration, dependency versions, and toolchain versions. If the fingerprint has not changed and outputs are valid, the task can be skipped.

### 13.2. Dirty Nodes

A node is marked dirty when its inputs or prerequisites change according to invalidation rules. Dirty status can propagate to successors depending on that node's output.

### 13.3. Reverse Dependency Graph

To find affected parts, the engine typically traverses the graph in reverse from changed nodes to consumers.

### 13.4. Granularity

If an entire project is a single node, a small change can rebuild everything. Splitting modules and tasks along sensible input/output boundaries makes incremental builds more effective.

### 13.5. Cache Keys

Cache keys need to reflect every factor that can affect output: input contents, compiler version, flags, allowed environment values, dependency graph, and platform attributes.

### 13.6. Cache Invalidation

When toolchains, configuration, or dependencies change, old caches may become invalid. Omitting an input from the fingerprint can produce stale artifacts and hard-to-reproduce bugs.

### 13.7. Remote Build Cache

Multiple machines or CI runners can share an artifact cache. The cache needs content addressing, access control, integrity verification, and a way to distinguish artifacts across different platforms.

### 13.8. Do Not Arbitrarily Cache Side Effects

Tasks sending messages, publishing packages, or deploying services have side effects. They should not be treated as pure tasks that can be skipped merely because the input fingerprint is unchanged, unless clear idempotency semantics exist.

## 14. Scheduling and Parallel Execution

A DAG indicates which nodes are ready to run at the same time.

### 14.1. Ready Queue

A node is placed in the ready queue once all required prerequisites are complete. The scheduler pulls nodes from the queue based on concurrency limits and resources.

### 14.2. Parallel Branches

Two independent branches can run concurrently. For example, compiling module A and module B can happen in parallel if they do not depend on each other and do not write to the same output path.

### 14.3. Resource Constraints

Tasks can require CPU, memory, network slots, devices, or license tokens. The scheduler must respect resource limits even when the graph allows parallel execution.

### 14.4. Race Conditions

Two tasks might write to the same file or modify the same resource. The dependency graph must describe conflicts or the engine must provide resource locking mechanisms.

### 14.5. Deterministic Scheduling

Execution order of independent tasks may vary across builds. If outputs depend on that order, the task has a side effect or is missing a dependency declaration.

### 14.6. Failure Propagation

If a prerequisite fails, successors usually cannot run. The engine can mark successors skipped/blocked while still running independent branches to collect additional errors.

### 14.7. Cancellation

When the user cancels a build, the scheduler should stop running tasks where possible and avoid launching new nodes. Cleanup tasks may need to execute to release resources.

## 15. Deployment Dependency Graphs

A deployment graph describes relationships between services, infrastructure resources, and deployment operations.

### 15.1. Resource Prerequisites

A service may need a network, database, storage, secret, or identity before starting.

### 15.2. Service Dependencies

An API may call an identity service, payment service, and message broker. The graph helps express operational dependencies and initial deployment order.

### 15.3. Provision Before Deploy

Resources such as networks or databases may need provisioning before deploying the application. After provisioning, a readiness verification step is needed.

### 15.4. Startup Ordering

A service might only start after its dependencies are ready. A running container alone does not mean the service is ready to accept requests.

### 15.5. Readiness and Health

The deployment engine needs to distinguish `created`, `started`, `ready`, and `healthy`. Service dependencies should rely on appropriate readiness conditions rather than only resource creation order.

### 15.6. Runtime Dependencies Differ from Deployment Ordering

Service A calling service B at runtime does not necessarily require A to be deployed after B if A has retries and B can be temporarily unavailable. The graph must distinguish usage relationships from mandatory deployment ordering.

### 15.7. Optional Services

An integration might only be enabled in one environment. When a feature is disabled, the corresponding nodes and edges should be excluded from the deployment plan.

## 16. Multi-Environment and Multi-Tier Deployment

A project can deploy across multiple environments and multiple infrastructure tiers.

### 16.1. Environment Graphs

Development, staging, and production can share a logical service graph while differing in resources, endpoints, scale, and policies.

### 16.2. Promotion

An artifact built once can be promoted across environments. The graph should link deployment nodes to the same artifact digest to avoid rebuilding different contents during promotion.

### 16.3. Dependencies Between Deployment Stages

Staging deployment may have to complete smoke tests before production deployment is allowed to run. This is a dependency between pipeline stages.

### 16.4. Approval Gates

An approval node can be a prerequisite for production deployment. It is a process dependency, not a package dependency.

### 16.5. Environment-Specific Edges

A service might depend on a mock server in test but depend on the real service in production. The graph should be generated from the selected profile and record the conditions applied.

### 16.6. Promotion and Configuration Drift

If each environment uses a different artifact or configuration changes uncontrollably, staging test results no longer guarantee production behavior. Artifact identities and config revisions must be tracked separately.

## 17. Plugin and Extension Dependencies

DSL toolchains typically extend via plugins, generators, and adapters.

### 17.1. Plugin Nodes

Plugins can contribute tasks, types, compiler phases, templates, or deployment providers. Plugins become nodes in the graph and carry version constraints.

### 17.2. Plugin Dependencies

Plugin A may require plugin B or a specific version of the DSL compiler. The resolver must check compatibility before loading and initializing plugins.

### 17.3. Extension Ordering

Some plugins must run before or after other compiler phases. This is a phase-based dependency and must be explicitly declared.

### 17.4. Plugin Isolation

Untrusted plugins can run code inside the build process. Sandboxing, process isolation, or filesystem/network permission restrictions may be required.

### 17.5. Plugin Metadata

Metadata should declare ID, version, API compatibility, dependencies, capabilities, permissions, and distribution source.

### 17.6. Plugin Conflicts

Two plugins might provide the same capability or register the same task name. The engine must detect collisions and require explicit configuration.

## 18. Dependency Graphs and Package Management

Package managers resolve the dependency graph of libraries and modules.

### 18.1. Repositories

Package metadata can be fetched from public registries, internal registries, or local repositories. Sources must be identified and trusted.

### 18.2. Artifact Coordinates

A package usually has a group, name, version, and sometimes classifier/platform attributes. Coordinates identify the artifact to fetch.

### 18.3. Lock Files

Lock files record the versions chosen by the resolver so subsequent builds use the same dependency graph.

### 18.4. Checksums

Checksums verify that downloaded artifact contents match recorded contents. Additional signatures or provenance metadata can be used.

### 18.5. Exclusions and Constraints

Exclusions prune dependency branches; constraints restrict selectable versions. Reasons should be documented as they can affect other modules.

### 18.6. Dependency Insight

An insight command can explain which path pulled a package in, which versions were requested, and why the final version was chosen.

### 18.7. Dependency Updates

Tools can propose newer versions, but breaking changes, licenses, vulnerabilities, compatibility, and tests must be checked before applying.

## 19. Build Reproducibility and Determinism

A reproducible build yields the same result when inputs, toolchain, and environment are controlled.

### 19.1. Pinning the Dependency Graph

Lock direct and transitive dependency versions so the resolver does not automatically choose different versions over time.

### 19.2. Pinning the Toolchain

Compilers, build engines, plugins, container base images, and generator versions can all affect outputs. Important versions must be recorded and pinned.

### 19.3. Stable Inputs

Avoid implicit reliance on current time, filesystem ordering, locale, timezone, or absolute paths unless declared.

### 19.4. Artifact Digests

Attach digests to artifacts to compare contents across stages and environments.

### 19.5. Build Manifests

A manifest can record source revision, dependency locks, toolchain versions, build parameters, and artifact digests.

### 19.6. Hermetic Builds

A hermetic build uses only declared and controlled inputs. Network access or reading files outside the graph can make builds non-reproducible.

### 19.7. Time-Dependent Dependencies

If a build fetches `latest`, snapshot repositories, or unpinned remote data, results can change. Lock snapshots or record exact versions.

## 20. Graph Transformations and Processing Phases

The graph is constructed and transformed through several steps before execution.

### 20.1. Graph Construction

The engine reads the DSL, module metadata, plugins, and project descriptors to create the initial graph.

### 20.2. Conditional Expansion

Feature flags and profiles can add or remove nodes/edges. The final graph must reflect the effective configuration.

### 20.3. Dependency Resolution

The resolver adds transitive dependencies and attaches selected versions to package nodes.

### 20.4. Validation

The validator checks for missing nodes, cycles, version conflicts, scope mismatches, duplicate outputs, and access permissions.

### 20.5. Optimization

The engine can merge equivalent tasks, prune unnecessary nodes, or build indexes. Transformations must preserve semantics.

### 20.6. Scheduling Graph

The scheduler can produce a concrete execution graph with concurrency, resource constraints, retries, and finalizers.

### 20.7. Deployment Plan

The deployment engine can convert the service/resource graph into create, update, wait-ready, health-check, and rollback operations.

### 20.8. Graph Snapshots

Saving a snapshot of the resolved graph helps explain a specific build or deployment. If the graph varies by registry or profile, snapshots are key evidence for reproduction.

## 21. Graph Analysis and Useful Algorithms

Many fundamental graph algorithms support build planners and dependency resolvers.

| Algorithm or concept | Application |
|---|---|
| Topological sort | Generate DAG execution order |
| DFS | Traverse graphs and detect cycles |
| BFS | Find nodes by hop count or distance |
| Strongly connected components | Identify cycle regions |
| Reachability | Check whether a node indirectly depends on another node |
| Transitive closure | Set of all reachable relationships |
| Critical path | Find the path with the greatest impact on completion time |
| Reverse graph traversal | Find consumers affected by a change |

### 21.1. Reachability

If there is a path from A to B in the dependency direction, B is in A's dependency closure under the corresponding edge convention. Reachability helps determine if a module indirectly requires a given package.

### 21.2. Transitive Reduction

Transitive reduction removes edges inferable from other paths while preserving reachability. It can make diagrams easier to read, but original relationships should not be deleted from metadata if they carry direct meaning.

### 21.3. Critical Path

If each task has an estimated duration, DAG algorithms can compute earliest start, latest start, and slack. Tasks on the critical path have zero slack and directly affect total build time.

### 21.4. Impact Analysis

When a source node changes, traverse the reverse dependency graph to find potentially affected tasks and artifacts. Results can drive incremental builds or IDE warnings.

### 21.5. Complexity

Topological sort and DFS typically have complexity `O(V + E)`, where `V` is the number of nodes and `E` is the number of edges. Actual cost also depends on dependency resolution, filesystem, remote repositories, and scheduling.

## 22. Observing and Visualizing Dependency Graphs

Large graphs are hard to understand if displayed only as lists.

### 22.1. Node Labels

Node labels should show short name, type, version, or status as needed. Avoid cramming too much metadata into a single label.

### 22.2. Edge Labels

Edge labels can indicate `compile`/`runtime`/`test`, `requires`, `order`, or `deploy-after`. Colors can distinguish edge types, provided there is a legend and color is not relied on exclusively.

### 22.3. Grouping

Nodes can be grouped by module, package, build phase, environment, or deployment layer to reduce clutter.

### 22.4. Filtering

Users can view only direct dependencies, transitive dependencies, a single scope, or a single environment. Filters should indicate whether the graph shows a subset or the full graph.

### 22.5. Expand and Collapse

Package nodes can expand to show sub-dependencies. Modules can collapse to show only dependencies between high-level modules.

### 22.6. Path Explanation

A useful tool lets users ask "Why is package X present?" and displays the path from the root module to that package.

### 22.7. Cycle Highlighting

If the graph has a cycle, highlight the nodes and edges forming the cycle. Allow jumping to the source declaration of each edge.

### 22.8. Graph Export

Graphs can be exported to DOT, Mermaid, JSON, or custom formats for documentation and integration with other tools. Exports should specify the graph version and exported scope.

## 23. Security and Supply Chain

The dependency graph is also a model of the external components a project trusts.

### 23.1. Dependency Provenance

Record package source, repository, checksum, signature, and version. This helps identify where an artifact came from.

### 23.2. Vulnerability Analysis

The package graph can be checked against vulnerability databases to find direct or transitive dependencies with vulnerabilities. Results should be stamped with version and lookup time.

### 23.3. License Policy

Organizations can enforce policies on dependency licenses. The resolver or validation phase can block disallowed packages or require review.

### 23.4. Typosquatting and Dependency Confusion

Package names closely resembling popular packages or internal packages can be exploited. Pin sources, control namespaces, and prioritize trusted repositories.

### 23.5. Build Plugin Permissions

Plugins can run code with the privileges of the build process. Use only plugins from trusted sources and restrict network/filesystem access where possible.

### 23.6. Artifact Integrity

Verify checksums or signatures before using an artifact. Do not treat a downloaded package as safe merely because the resolver found a matching version.

### 23.7. Least Privilege

Build jobs and deployment jobs should only have necessary permissions. The build graph can separate tasks requiring secrets or publish permissions from ordinary compile/test tasks.

### 23.8. SBOM

A Software Bill of Materials (SBOM) lists components contained in an artifact. The dependency graph is a source for generating SBOMs and tracing transitive dependencies.

## 24. Error Handling, Retry, and Rollback

Build and deployment graphs need to define how to react when a node fails.

### 24.1. Failure States

Nodes can be in states such as `pending`, `ready`, `running`, `succeeded`, `failed`, `skipped`, `blocked`, or `cancelled`. States should distinguish unrun tasks from tasks blocked by prerequisites.

### 24.2. Failure Propagation

If compilation fails, packaging tasks depending on compile outputs are typically blocked. Independent branches can still run to gather more information if policy permits.

### 24.3. Retry

Tasks can be retried on transient errors like network timeouts. Retries need attempt limits, backoff, and distinction between transient errors and configuration errors.

### 24.4. Idempotency

Tasks with side effects need idempotency mechanisms before retrying. If a deploy task creates a new resource every run, blind retries can create duplicate resources.

### 24.5. Compensation

In deployment, some operations cannot be simply rolled back. Compensating actions may be needed to undo work or bring the system to a safe state.

### 24.6. Rollback Graphs

Rollback can be a separate operation graph running in reverse dependency order or following specific migration rules. Simply reversing deployment order is not always safe.

### 24.7. Partial Deployment

If one service updated while another failed, the system can be in a mixed-version state. The deployment plan must define whether to continue, roll back, or hold for intervention.

## 25. Testing Dependency Graphs

Graphs and schedulers need testing for both structure and execution behavior.

### 25.1. Node and Edge Construction

From a project descriptor fixture, verify the graph has all expected nodes, edges in the right direction, and right types.

### 25.2. Topological Order

Check that every prerequisite appears before its dependents in the generated order. Do not assert only one fixed order if the graph has multiple valid orderings.

### 25.3. Cycle Detection

Test self-cycles, indirect cycles, and acyclic graphs. Diagnostics should contain a path sufficient to locate the declarations.

### 25.4. Dependency Resolution

Create fixtures with version ranges, conflicts, exclusions, and transitive dependencies. Verify selected versions follow policy.

### 25.5. Scope Propagation

Verify compile, runtime, test, and build dependencies are not accidentally leaked into other scopes.

### 25.6. Incremental Invalidation

Modify a node input and verify only relevant successors are marked dirty; independent nodes can still use cache.

### 25.7. Parallel Scheduling

Use mock tasks with timestamps or synchronization to verify prerequisites never run concurrently with dependents and independent branches can run in parallel.

### 25.8. Failure Propagation

Make a prerequisite fail and verify successors are blocked, independent branches are handled per policy, and cleanup/finalizers are called properly.

### 25.9. Deployment Readiness

Check that dependent services are only marked ready when prerequisite resources achieve readiness conditions, not merely when resources are created.

### 25.10. Reproducibility

Build twice with the same graph snapshot, lock file, and toolchain; compare artifact digests or normalized outputs.

### 25.11. Security Checks

Verify package sources, checksums, plugin permissions, license policies, and secret scopes across the graph.

## 26. Comprehensive Example: Building and Deploying a DSL Application

Suppose a project consists of `domain`, `persistence`, `api` modules and a DSL compiler. The application must generate Java sources, run tests, package a container image, and deploy alongside a database.

### 26.1. Module Graph

~~~text
module domain {
    source = "modules/domain"
}

module persistence {
    source = "modules/persistence"
    depends-on domain
}

module api {
    source = "modules/api"
    depends-on domain
    depends-on persistence
}
~~~

Module `api` uses the domain model and persistence adapter. `persistence` also uses `domain`, creating a shared dependency branch.

### 26.2. Task Graph

~~~text
task parseDsl
task generateJava depends-on parseDsl
task compileDomain depends-on generateJava
task compilePersistence depends-on compileDomain
task compileApi depends-on compilePersistence
task test depends-on compileApi
task package depends-on test
task buildImage depends-on package
~~~

This is a simple sequential description. A more detailed build graph can run `compileDomain` and independent tasks in parallel, then converge at `compileApi`.

### 26.3. Deployment Graph

~~~mermaid
flowchart TD
    A[Provision network] --> D[Deploy database]
    B[Create secret reference] --> D
    D --> E[Wait for database ready]
    C[Build container image] --> F[Deploy API]
    E --> F
    G[Create service identity] --> F
    F --> H[Health check]
    H --> I[Route traffic]
~~~

The API only receives routed traffic after the image is deployed, the database is ready, and the health check passes.

### 26.4. Changing a DSL File

When the domain model changes, the engine marks parse/generate/compile for `domain` as dirty. `persistence` and `api` may need recompilation because they depend on `domain`. Unrelated tasks like creating the network do not need to re-run.

### 26.5. Changing Deployment Configuration

If only replica count or resource limits change, only the deployment manifest needs updating and the corresponding resources applied. Recompiling the DSL is unnecessary if the artifact has not changed.

### 26.6. Explaining a Transitive Package

If `api` pulls in a logging library through the `persistence` adapter, dependency insight shows the path `api -> persistence -> logging adapter -> logging API`. Users know why the package appears and can decide whether an exclusion is needed.

### 26.7. Build Manifest

Build results can record source revision, DSL compiler version, dependency lock hash, container base image digest, and artifact digest. Manifests help accurately compare artifacts promoted across environments.

## 27. Common Mistakes

### 27.1. Not Distinguishing Dependency Types

Lumping compile, runtime, test, build, and deploy dependencies into one kind makes classpaths, artifacts, and deployment plans hard to control.

### 27.2. Not Declaring Task Inputs/Outputs

Tasks that do not publish inputs/outputs prevent the engine from inferring dependencies and cache keys. Incremental builds may skip necessary changes or rebuild too often.

### 27.3. Creating Cycles

Circular dependencies prevent the scheduler from finding an execution order. Diagnostics must show the cycle path and how to extract abstractions or tasks.

### 27.4. Assuming File Order Is Build Order

Module declaration order in a file is not necessarily prerequisite order. Describe dependency relationships and let the graph planner determine execution order.

### 27.5. Ignoring Transitive Dependencies

A package not directly declared can still appear through another module. Inspect the full resolution graph when investigating versions or vulnerabilities.

### 27.6. Using Uncontrolled Dynamic Versions

Using `latest` or wide ranges can make today's build differ from tomorrow's. Lock the graph with a lock file and record toolchain versions.

### 27.7. Selecting Versions Solely by Highest Number

A higher version may be incompatible with the runtime or other packages. The resolver must consider constraints, variants, and alignment.

### 27.8. Running Tasks with Shared Side Effects in Parallel

Two tasks writing the same file or resource can create race conditions. Declare dependencies or locking mechanisms.

### 27.9. Caching Tasks with Side Effects

Publish or deploy tasks cannot be skipped solely based on input fingerprints without idempotency semantics and target state verification.

### 27.10. Confusing Started with Ready

A running container does not guarantee a database is accepting connections. Deployment graphs need readiness and health conditions.

### 27.11. Not Tracking the Resolved Graph

Saving only source declarations is insufficient to reproduce selected versions and dependencies. A resolution report or lock snapshot is needed.

### 27.12. Not Controlling Package Sources

Resolvers might fetch artifacts from untrusted sources or confused namespaces. Repository policies, checksums, and provenance are needed.

## 28. Principles for Designing Dependency Graphs in a DSL

A good build and deploy DSL makes dependency relationships explicit, verifiable, and reproducible.

### 28.1. Stable Node Identities

Nodes need clear IDs and metadata for type, version, and inputs/outputs. Do not rely on line position or map iteration order to derive identity.

### 28.2. Typed and Directed Edges

Distinguish compile, runtime, test, build, task ordering, artifact, and deployment dependencies. Edge direction conventions must be published.

### 28.3. Use DAGs for Task Prerequisites

Ordinary build tasks should form a DAG. Detect cycles before execution and show the offending path.

### 28.4. Explicit Version Resolution

Use constraints, version catalogs, lock files, and resolution reports. Avoid unrecorded dynamic version selection.

### 28.5. Declare Inputs/Outputs

Tasks should publish complete inputs and outputs so the engine can construct the graph, compute cache keys, and determine invalidation.

### 28.6. Preserve Semantics During Optimization

Incremental builds, parallel scheduling, and graph transformations must not alter task results or meaningful execution order.

### 28.7. Separate Build Graphs from Deployment Graphs

Build graphs describe how artifacts are created; deployment graphs describe resources, services, and readiness. The two graphs connect via artifacts but have distinct lifecycles.

### 28.8. Handle Errors and Side Effects

Define failure propagation, retries, cancellation, cleanup, idempotency, and rollback. Do not treat every task as a pure operation safe to re-run.

### 28.9. Observe and Explain

Provide graph visualization, dependency insight, cycle paths, resolution reports, and impact analysis.

### 28.10. Protect the Supply Chain

Verify package sources, checksums, signatures, licenses, and plugin permissions. Grant secrets and deployment rights only to tasks that need them.

### 28.11. Graph-Based Testing

Test topology, cycles, resolution, scopes, scheduling, invalidation, readiness, and reproducibility.

### 28.12. Save Graph Snapshots

Record the resolved graph alongside toolchain and artifact digests so builds/deployments can be explained and reproduced.

## 29. Key Terms to Remember

| Term | Meaning |
|---|---|
| Dependency Graph | Graph representing components and dependency relationships |
| Node / Vertex | Vertex representing a module, task, package, artifact, or resource |
| Edge | Edge representing a directed relationship between two nodes |
| Directed Graph | Graph whose edges carry direction |
| DAG | Directed acyclic graph |
| Topological Sort | Ordering nodes so prerequisites precede dependents |
| Cycle | Path returning to the starting node |
| Strongly Connected Component | Set of nodes mutually reachable along directed edges |
| Direct Dependency | Dependency declared directly |
| Transitive Dependency | Dependency pulled in through another dependency |
| Dependency Closure | Set of all dependencies reachable from a node |
| Dependency Scope | Compile, runtime, test, or build boundary of a dependency |
| Version Constraint | Restriction on selectable versions |
| Dependency Resolution | Process of selecting a compatible set of versions and artifacts |
| Lock File | File recording the resolved dependency graph |
| Task Graph | Graph of build tasks and prerequisites |
| Artifact | Result produced by the build process |
| Incremental Build | Re-executing only parts affected by changes |
| Cache Invalidation | Discarding cache when inputs or build conditions change |
| Critical Path | Path determining minimum completion time of a DAG |
| Scheduler | Component scheduling and coordinating tasks |
| Readiness Probe | Check verifying a service is ready to accept work |
| Deployment Graph | Graph of dependencies between services and deployment resources |
| Provenance | Origin information for a dependency or artifact |
| SBOM | Software Bill of Materials contained in an artifact |
| Idempotency | Property that repeating an operation does not create duplicate effects |
| Graph Snapshot | Record of the resolved graph at a point in time |

The dependency graph is the core model enabling build and deploy DSLs to coordinate modules, packages, tasks, artifacts, services, and resources. The graph reveals prerequisite order, transitive dependencies, parallelizable branches, and parts affected when inputs change. A good system classifies edges, checks for cycles, resolves versions under control, declares inputs/outputs to support incremental builds, and cleanly separates the build graph from the deployment graph. When graphs are versioned, visualized, and saved with resolution metadata, development teams can understand why a component was built or deployed, spot risks early, and reproduce results reliably.
