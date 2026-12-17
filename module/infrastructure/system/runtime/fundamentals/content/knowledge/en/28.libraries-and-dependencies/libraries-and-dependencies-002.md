# Direct Dependencies, Transitive Dependencies, and the Runtime Component Graph

A program rarely operates as a single standalone binary. During startup and execution, it may need shared libraries, runtime modules, plugins, drivers, configuration, resource data, or external services. Some components are declared directly; others appear only because a component the program uses requires them in turn. Those relationships form a **dependency graph**.

Understanding this graph answers critical operational questions: which components must be present for a program to start, which libraries are loaded indirectly, which versions can coexist, why a development machine runs cleanly while a deployment target lacks a library, and which parts of a system a minor update can affect. Looking only at the direct dependency list risks missing essential components deeper in the graph.

In **RUNTIME_FUNDAMENTALS**, dependencies are examined at the level of programs and software in general, independent of any specific programming language. Libraries, modules, packages, runtime services, and network services are distinct component types; they may participate together in execution, yet they are resolved, loaded, and managed through different mechanisms.

## 1. What is a dependency?

### 1.1. One component depending on another

A component has a **dependency** when it requires another component, resource, or service to perform a function or reach an operational state.

Examples:

- An executable needs a shared library to call data-processing functions.
- An image-processing module needs a format-decoding module.
- A plugin needs a runtime host to provide interfaces and lifecycle management services.
- A service needs a database to read or persist state.
- A worker needs a message broker to receive jobs.
- A component needs a configuration file or certificate to initialize.

A dependency relationship can be represented as:

~~~text
Application A ── requires ──► Library B
~~~

The arrow points from the consuming component to the component it needs. This is the convention used in this lesson; some tools render graphs in the opposite direction, so always check the legend before reading a diagram.

### 1.2. Dependencies are not only libraries

In practice, a dependency can be:

- **Code dependency:** a library, module, package, or plugin providing executable code.
- **Runtime dependency:** a component that must be present when the program runs, such as a shared library or runtime host.
- **Resource dependency:** a configuration file, schema, certificate, model, or accompanying data.
- **Platform dependency:** an operating system, system library, driver, or hardware capability.
- **Service dependency:** a database, message broker, identity provider, or network service.
- **Configuration dependency:** an environment variable, secret, or startup parameter.

These categories may relate to one another, but their concepts are not interchangeable. A database is an application's runtime dependency, not a shared library loaded by the loader into the same process.

### 1.3. Dependencies and ownership

A dependency describes that one component needs another. It does not by itself state who owns, updates, or operates the dependency.

For example, an application may depend on a database operated by a platform team. The application needs to know the endpoint, protocol version, and error handling; it does not necessarily own the database lifecycle.

When mapping dependencies, record separately:

- The dependent component.
- The depended-on component.
- The reason for the dependency.
- How it is resolved or connected.
- Who provides and who operates it.
- Version or capability requirements.

## 2. Direct and transitive dependencies

### 2.1. Direct dependency

A **direct dependency** is a component that another component declares or uses directly according to its contract.

For example, application A calls the API of library B:

~~~text
A ──► B
~~~

Application A must know that B exists and require an appropriate version or capability to perform the corresponding functionality.

### 2.2. Transitive dependency

A **transitive dependency** is a component that a program requires through one or more intermediate dependencies.

If A requires B, and B requires C, then C is a transitive dependency of A:

~~~text
A ──► B ──► C
│           ▲
└─ does not ┘
   call directly
~~~

A may not call C's API directly, yet C may still need to be resolved or provided for B to operate.

### 2.3. Small graph example

Suppose a service application uses these components:

~~~text
                 ┌──────────────► Logger
                 │
Application ─────┼──────────────► HTTP Client ─────► TLS Library
                 │                     │
                 │                     └────────────► Compression
                 │
                 └──────────────► Data Access ──────► Database Driver
                                       │
                                       └────────────► Serialization
~~~

In this example:

- Logger, HTTP Client, and Data Access are direct dependencies of Application.
- TLS Library and Compression are transitive dependencies via HTTP Client.
- Database Driver and Serialization are transitive dependencies via Data Access.

If multiple branches require the same component, it may appear as a shared node in the graph rather than being treated as separate independent copies.

### 2.4. Why looking only at direct dependencies is not enough

An application may declare all its direct libraries properly and still fail to run if:

- A transitive shared library is missing.
- Two branches require incompatible versions.
- A transitive dependency requires a symbol absent from the loaded library.
- A plugin depends on an undeployed runtime module.
- An external service is unavailable.

Therefore, when analyzing runtime behavior, you must consider the entire **dependency closure** within the execution scope.

### 2.5. Declared and actual direct usage do not always match

A component may use a transitive dependency's API because it happens to be exposed through another dependency. This is typically a hidden or undeclared dependency.

For example, A calls a data type provided by C, yet only declares B and relies on B pulling in C. If B changes its dependency structure, A may no longer build or run.

The principle is that a component should directly declare every dependency that its own interface or logic actually uses, according to the rules of the dependency management system.

## 3. Dependency graph

### 3.1. Nodes and edges

A dependency graph consists of:

- **Nodes:** executables, libraries, modules, plugins, services, resources, or related components.
- **Edges:** relationships indicating one node requires another node.

~~~text
       A
      / \
     ▼   ▼
     B   C
      \ /
       ▼
       D
~~~

Here A requires B and C; both B and C require D. D is a shared dependency deeper in the graph.

### 3.2. Directed graph

A dependency graph is typically a directed graph because "A requires B" does not imply "B requires A."

If A uses B, B does not need to know A exists. This separates responsibilities and lets B be reused by many different components.

### 3.3. The graph can be a DAG

If dependency relationships contain no cycles, the graph is a **Directed Acyclic Graph (DAG)**. A DAG allows initialization or build ordering according to predecessor-successor relationships.

Example:

~~~text
A ──► B ──► D
│
└──► C ──► D
~~~

D can be prepared before B and C; B and C can be prepared before A, provided those relationships are required dependencies in the phase under consideration.

### 3.4. Dependency cycles

If A requires B and B in turn requires A, the graph contains a cycle:

~~~text
A ──► B
▲     │
└─────┘
~~~

Cycles can complicate:

- Initialization order.
- Module linking or loading.
- Version management.
- Independent testing.
- Replacing a component.
- Resource cleanup during shutdown.

Some systems allow cycles at the module or package level, though they may require multi-phase initialization or deferred access. A cycle does not automatically mean the system cannot run; it is a signal that careful analysis is required.

### 3.5. Strongly connected components

In a graph with cycles, a group of nodes where every node can reach every other node in the group is called a **strongly connected component**. You can think of such a group as a tightly coupled cluster of dependencies.

If multiple modules belong to the same strongly connected component, separating, upgrading, or initializing them individually is usually harder. You may need to bundle them as a single deployment unit or break the cycle using an intermediate interface.

### 3.6. Dependency closure

The **dependency closure** of a node is the set of all nodes reachable from that node along dependency edges, following the graph's directional convention.

~~~text
App ──► B ──► D
 │
 └────► C ──► E

Closure(App) = {B, C, D, E}
~~~

Closure must be determined by dependency type and lifecycle phase:

- Build closure: every component needed to build.
- Link closure: every component needed to link binaries.
- Load closure: every module needed for the loader to load successfully.
- Runtime closure: every component needed for features to operate.
- Deployment closure: every artifact/config/resource needed for deployment.

Do not assume all these closures are identical.

## 4. Dependency graphs by phase

### 4.1. Build dependency

A build dependency is a tool, library, or resource needed to produce an artifact:

- Compiler or build tool.
- Header/interface definitions.
- Code generator.
- Compile-time-only libraries.
- Test fixtures and verification tools.

A build dependency may not need to exist in the production environment once the artifact has been produced.

### 4.2. Link dependency

A link dependency is a component required by the linker to resolve symbols or create bindings inside a binary. Depending on static/dynamic linking, the component may be embedded into the artifact or referenced for later loading.

### 4.3. Load-time dependency

A load-time dependency is a module that the loader must locate and load when an executable or module is initialized. If a required dependency is missing, the program may fail before reaching its main logic.

### 4.4. Runtime dependency

A runtime dependency is a component required while executing a feature. It may be loaded immediately at startup or only when execution enters the corresponding branch.

Examples:

- A shared library loaded immediately when the process starts.
- A plugin loaded only when the user enables a feature.
- A driver opened only when accessing a device.
- A network service called only when handling a specific request type.

### 4.5. Test and development dependencies

Test frameworks, mock services, debuggers, or development tools are normally not runtime dependencies of a release build. However, if they are accidentally packaged or referenced by production code, they can become real runtime dependencies.

### 4.6. Comparison table

| Phase | Question | Examples |
|---|---|---|
| Build | What is needed to produce the artifact? | Compiler, generator, build tool |
| Link | What is needed to resolve symbols? | Object files, static/shared libraries |
| Load | What is needed for modules to load? | Shared libraries, loader metadata |
| Runtime | What is needed for features to function? | Plugins, drivers, services, configs |
| Deploy | What must be placed into the environment? | Binaries, libraries, resources, secret references |
| Test | What is needed for verification? | Test frameworks, mocks, fixtures |

A single component can span multiple phases. What matters is identifying clearly why it is needed and when.

## 5. Libraries, modules, packages, and services

### 5.1. Library

A **library** is a collection of code or functionality usable by other components. A library may be statically linked, dynamically loaded, or accessed through a runtime abstraction.

### 5.2. Module

A **module** is a unit of organization or loading in a software system. A module may be an in-process component, plugin, assembly, code package, or another runtime unit. Not every module is a standalone library file.

### 5.3. Package

A **package** is a unit of distribution or version management. A package may contain multiple modules, libraries, resources, and dependency metadata.

A package manager can resolve relationships between packages, yet the runtime loader still must locate binaries and satisfy the ABI when the program runs.

### 5.4. Service

A **service** is a component providing functionality across a communication boundary, typically IPC or a network. Service dependencies are not necessarily loaded into the same process.

An application may depend on a service yet still start up when the service is temporarily unavailable. In that case, the dependency is a condition for a feature to work, not necessarily a condition for the process to exist.

### 5.5. Do not conflate unit types

| Unit | Role | Common connection mechanism |
|---|---|---|
| Library | Provides code/functions | Linking or loading |
| Module | Unit of organization/loading | Module loader/runtime |
| Package | Unit of distribution/versioning | Package manager/deployment |
| Plugin | Extension loaded by a host | Plugin ABI/interface |
| Service | Functionality in another process/service | IPC or network protocol |
| Resource | Data required by a feature | File/resource loader |

A package can provide multiple libraries; a service can run in a separate container; a plugin can be distributed as a package. Naming alone does not dictate runtime mechanics.

## 6. Static linking and dynamic linking

### 6.1. Static linking

With **static linking**, required code or data from a library is incorporated into the executable or artifact at build time via the linker.

~~~text
Build time:
  Application object ──┐
                       ├──► Linker ──► Executable
  Static library ──────┘

Runtime:
  Executable contains the linked code
~~~

Common advantages:

- Reduces reliance on separate shared libraries at load time.
- Easier to produce a more self-contained artifact for the linked code.
- Avoids certain conflicts caused by multiple shared library versions in the environment.

Limitations:

- Artifacts can be larger.
- Updating the library generally requires rebuilding and re-releasing the executable.
- Multiple executables may contain duplicate copies of the same library.
- Still depends on the OS, system interfaces, runtime support, and external services.

### 6.2. Dynamic linking

With **dynamic linking**, the binary references libraries loaded and bound by the loader at startup or when a module is requested.

~~~text
Executable
    │ needs symbols from
    ▼
Dynamic loader
    │ locates and loads
    ▼
Shared library
    │ resolves symbols
    ▼
Program continues
~~~

Common advantages:

- Multiple processes can share a single library copy in memory via OS mechanisms.
- Libraries can be updated independently if ABI compatibility holds.
- Plugins and modules can be loaded on demand.
- Executables can be smaller.

Risks:

- Missing libraries cause load failures.
- Finding the wrong version can cause ABI mismatches.
- Search paths and deployment environments affect outcomes.
- Library changes can impact multiple consuming applications simultaneously.

### 6.3. Static and dynamic are not mutually exclusive

An application may statically link some components while dynamically linking others. It may still depend on OS shared libraries, plugins, drivers, or services.

Therefore, "statically linked" does not mean "zero dependencies."

### 6.4. Dependencies embedded in binaries

When a library is statically linked, it may no longer appear as an independent node in the runtime loader graph. However, in terms of provenance and version management, that code remains a dependency integrated into the artifact.

During runtime investigation, distinguish between:

- Separate dependencies loaded by the loader.
- Code already linked into the binary.
- Dependencies invoked solely via services/protocols.

## 7. Resolving dependencies at runtime

### 7.1. Dependency resolution

**Dependency resolution** is the process of determining the exact component to use to satisfy a dependency requirement.

This process may be based on:

- Library or module name.
- Search paths.
- Version or ABI version.
- Architecture and OS.
- Required symbols/capabilities.
- Application configuration.
- Package or loader metadata.

### 7.2. Search paths

A loader or runtime may search for dependencies across one or more locations:

- Application directory.
- System library directories.
- Configured paths.
- Runtime search paths.
- Package or plugin locations.
- Registered caches or repositories.

Search order can affect which library gets selected. If two files share the same name across multiple locations, the program may inadvertently load an unintended version.

### 7.3. Dependency hijacking

If an attacker can place a file with the same name in a location searched before the legitimate library, the loader may select the forged file. This is a form of dependency hijacking or library search-path attack.

Mitigate this risk by:

- Restricting untrusted search paths.
- Using platform-appropriate secure paths or resolution mechanisms.
- Avoiding placing broadly writable directories ahead of trusted directories.
- Verifying artifact provenance and signatures where appropriate.
- Limiting process privileges.

### 7.4. Static vs. dynamic dependency resolution

Some dependencies are resolved at build or link time. Others are resolved at process startup. Still others are only searched when the application calls a plugin-loading API or accesses a feature.

Consequently, a missing dependency may go undetected during startup and appear only when a rarely used feature is invoked.

### 7.5. Lazy loading

**Lazy loading** defers loading a dependency until needed. It can reduce startup time and initial resource consumption, yet shifts certain load errors to feature execution time.

If a feature is essential, the application can proactively verify the dependency before reporting readiness or enabling the feature.

## 8. Versions and compatibility constraints

### 8.1. Dependency version

A dependency typically has a version. A version helps identify specific code and contracts, though the version number alone does not prove compatibility.

You must know:

- Is the API compatible?
- Is the ABI compatible?
- Is the protocol compatible?
- Is the data schema compatible?
- Are there minimum runtime or OS requirements?
- Is the version still receiving security support?

### 8.2. Version constraints

A component may require:

- An exact version.
- A minimum version.
- A version range.
- A specific major version.
- A capability or ABI level.

Overly broad constraints can admit incompatible newer releases; overly tight constraints can hinder applying compatible patches.

### 8.3. Semantic versioning is not an absolute ABI guarantee

Semantic Versioning is a common versioning convention, yet the meaning of major/minor/patch only holds when the publisher adheres to the convention and clearly defines the public interface scope.

A package marked as a patch version may still contain bugs or unexpected changes. Binaries require checking actual ABIs, release notes, and compatibility contracts, not merely version strings.

### 8.4. ABI compatibility

Two binaries can have nearly identical APIs yet be ABI-incompatible due to differences in calling conventions, layouts, symbols, or runtime support. A dependency graph must therefore carry target platform and ABI metadata when components are directly linked or loaded.

### 8.5. Platform-specific dependencies

A dependency may exist only on a specific OS, architecture, or environment. A package may publish multiple artifacts for different targets.

Building on one target does not prove the dependency closure of another target is complete. Always verify the exact artifacts and deployment environments.

## 9. Conflicts and dependency diamonds

### 9.1. Dependency diamond

A common pattern occurs when two dependencies both require the same component:

~~~text
       Application
         /     \
        ▼       ▼
       Lib A   Lib B
          \     /
           ▼   ▼
          Lib C
~~~

This is a dependency diamond. If A and B require different versions of C, the resolver must choose an appropriate resolution strategy.

### 9.2. Version conflicts

Example:

~~~text
Application ──► Library A ──► Core C v1
      │
      └────────► Library B ──► Core C v2
~~~

Possible outcomes:

- Select a single version if constraints intersect and the ABI is compatible.
- Load multiple versions side-by-side if the system supports namespace or package isolation.
- Upgrade one branch so both share the same version.
- Use an adapter or wrapper.
- Fail resolution if no valid combination exists.

Do not force two versions into the same process if they cannot coexist with respect to ABI or global state.

### 9.3. One library name does not imply one instance

Two modules may require the same library name, yet the loader might choose a single shared instance, multiple isolated instances, or reject loading, depending on namespace and loader rules.

If the library holds global state, TLS, or singletons, loading two copies can create two distinct state sets and cause unpredictable behavior.

### 9.4. Dependency convergence

Dependency convergence aligns branches in the graph to use a single version of a dependency when required by system policy. It can reduce duplicate code and conflicts, yet is only safe when all branches are genuinely compatible with the selected version.

### 9.5. Conflicts are not just about versions

Other conflicts include:

- Identical exported symbol names with different semantics.
- Same plugin name with different ABIs.
- Two libraries modifying the same global resource.
- Two incompatible schema versions.
- Two service endpoints with differing capabilities.
- Two modules assuming conflicting runtime configurations.

## 10. Initialization order and dependency cycles

### 10.1. Dependencies can dictate initialization order

If A needs B ready before A initializes, B must be prepared before A:

~~~text
B initializes successfully
       │
       ▼
A initializes
       │
       ▼
A reports READY
~~~

A DAG can be used to compute initialization order. However, dependency edges alone are insufficient without knowing which phase requires each dependency.

### 10.2. Eager initialization

Eager initialization prepares dependencies immediately when the process or module starts. It catches errors early, yet can increase startup time and prevent the process from starting if an optional dependency is absent.

### 10.3. Lazy initialization

Lazy initialization defers initialization until the feature is used. It reduces upfront work, yet can cause errors to surface on the first request or under peak load.

If multiple threads trigger lazy initialization concurrently, synchronization is required to avoid creating multiple instances or observing partially initialized state.

### 10.4. Initialization cycles

If A needs B during initialization, while B calls into A before A finishes, the following may occur:

- Reading uninitialized state.
- Deadlock as both sides wait on each other.
- Duplicate instance creation.
- Callbacks running against an unready object.

Some systems use multi-phase initialization: construct structures first, wire dependencies later, and only then mark READY. Another approach is splitting interfaces to break the cycle.

### 10.5. Readiness differs from existence

A loaded library is not necessarily initialized. A service with a running process is not necessarily ready to accept requests. The runtime must distinguish:

- Artifact located.
- Loaded successfully.
- Symbols resolved.
- Initialized.
- Ready to serve functionality.

## 11. Optional, weak, and runtime-loaded dependencies

### 11.1. Optional dependencies

An optional dependency is needed only for certain features. If absent, the application can still operate in a degraded mode.

Examples:

- A PDF export module needed only when the user exports a PDF.
- An advanced analytics plugin needed only for a specific report type.
- A device driver needed only when that device is connected.

The application must clearly document which features depend on which components and how it behaves when a dependency is absent.

### 11.2. Weak dependencies

Some systems feature weak dependencies or weak symbols: a reference is not strictly required to resolve like a strong dependency. If the symbol is absent, the program must have a valid fallback path.

Weak references are a specific technical mechanism of certain object formats/loaders; do not assume every runtime supports them or shares identical semantics.

### 11.3. Dynamic loading

An application can actively load modules by name or path at runtime:

~~~text
User enables feature
        │
        ▼
Application verifies module
        │
        ▼
Load module
        │
        ▼
Resolve entry point
        │
        ▼
Verify version/capability
        │
        ▼
Initialize and use
~~~

Dynamic loading makes systems extensible, yet missing files, wrong architectures, missing symbols, or ABI mismatches may surface only when the module is requested.

### 11.4. Plugin discovery

A plugin manager may scan directories, read metadata, or receive a configured plugin list. Verify:

- Is the plugin permitted to load?
- Is the source trustworthy?
- Does the ABI version match?
- Are the plugin's dependencies satisfied?
- Which privileges does the plugin receive?
- Is unloading safe?

Never load arbitrary files found inside a broadly writable directory.

## 12. Runtime dependencies outside the process

### 12.1. Service dependencies

An application may require a database, cache, broker, or authentication service. These dependencies are not loaded into the process by the loader; they are accessed over a network or IPC.

### 12.2. Hard dependencies and soft dependencies

- **Hard dependency:** the feature or process cannot operate properly if the dependency is unavailable.
- **Soft dependency:** the system can continue running in a degraded mode, use cached data, or defer operations.

Classification depends on business requirements. An email-sending service may be a soft dependency for order creation, yet a hard dependency for mandatory notification dispatch.

### 12.3. Startup dependencies and request-time dependencies

A service may need a database to initialize a schema or load configuration, making the database a startup dependency. Another service may start without connecting to the database and require it only when requests arrive, making it a request-time dependency.

This distinction affects readiness, retries, and health checks.

### 12.4. Dependency timeouts and circuit breakers

Service dependencies can become slow or lose connectivity. The runtime requires appropriate deadlines, timeouts, conditional retries, circuit breakers, and fallbacks. Never wait indefinitely simply because a dependency is marked required.

### 12.5. Avoid accidental service-level dependency cycles

If service A becomes ready only when B is ready, and B becomes ready only when A is ready, neither may ever report READY. Distinguish startup dependencies from request-handling dependencies, or design bootstrap/health semantics to break the wait cycle.

## 13. Deployment closure

### 13.1. Set of components required for deployment

The **deployment closure** is the set of artifacts, resources, configuration, and external components required for an application or feature to work in the target environment.

It may include:

- Executables.
- Shared libraries.
- Runtime hosts.
- Required plugins.
- Native drivers or system packages.
- Configuration files and schemas.
- Certificates or secret references.
- Service endpoints and access permissions.
- Required models/data/resources.

### 13.2. Build success does not prove deployment completeness

A build machine may have preinstalled libraries or runtimes omitted from the release package. An artifact may run on the build machine yet fail on a clean host due to missing dependencies.

This is why testing in an environment close to actual deployment is necessary—ideally a clean environment or an image/container built directly from the release artifact.

### 13.3. Bundling and self-contained deployment

An application can bundle its runtime and libraries into a single directory or image. This controls versions and reduces reliance on target-machine configuration.

However, self-contained does not mean zero dependencies:

- It still depends on the kernel and system calls.
- It may depend on drivers or CPU features.
- It may need DNS, databases, or external services.
- It may require permissions, secrets, and configuration.

### 13.4. Container images

A container image can hold executables, shared libraries, runtimes, and resources. Yet containers still share the host kernel and may need volumes, secrets, networks, devices, or external services.

Do not treat a successful image build as proof that all operational dependencies are ready.

### 13.5. Minimal images and missing dependencies

Minimal images may omit libraries that the application inadvertently relied on in the build environment. Analyze the dependency closure and run smoke tests on the final image, not just the build stage.

## 14. Dependency management and locking

### 14.1. Dependency manifest

A manifest may declare:

- Required components.
- Versions or ranges.
- Package sources.
- Platform/architecture.
- Optional/required flags.
- Capabilities or features.

Manifests enable resolvers to construct a consistent graph.

### 14.2. Lockfiles

A **lockfile** records the resolver's concrete selections, typically including versions, sources, and checksums or related metadata. It allows subsequent builds/deployments to reproduce the same dependency set under matching conditions.

A lockfile does not replace compatibility or security checks. A pinned version may still contain vulnerabilities or be unsuitable for the target environment.

### 14.3. Reproducible resolution

To reproduce a dependency graph, control:

- Manifests and lockfiles.
- Repositories/sources.
- Resolver version.
- Platform targets.
- Feature flags and optional dependencies.
- Artifact integrity.

If only direct versions are pinned without locking transitive dependencies, the graph can shift between builds depending on tools and package repositories.

### 14.4. Vendoring

Vendoring places dependency source code or packages into the project's repository or artifact to control provenance and versions. It can improve reproducibility, yet requires procedures for updates, patch verification, and license tracking.

### 14.5. Dependency update policy

An update policy should define:

- Emergency security updates.
- Scheduled patch updates.
- Compatibility testing.
- Version support lifespans.
- Rollback procedures.
- Ownership when a dependency causes an incident.

Never updating dependencies carries risk as well, because vulnerabilities and bugs accumulate over time.

## 15. Security and supply chain

### 15.1. Dependencies are part of the attack surface

Every dependency adds code, privileges, and sources that can affect the program. A compromised package can execute code with the application's privileges or tamper with data.

### 15.2. Provenance and integrity

Verify that:

- Packages come from trusted repositories.
- Artifacts carry valid checksums or signatures.
- Versions match the manifest/lockfile.
- Download sources are controlled.
- Build artifacts have appropriate provenance.

A checksum confirms that contents match an expected value; it does not by itself prove publisher trustworthiness if the checksum also came from a compromised source.

### 15.3. Transitive dependencies must also be managed

A transitive dependency can harbor vulnerabilities or malicious code even if the application never declares it directly. Security inventories must therefore cover the full dependency closure, including optional or feature-loaded dependencies.

### 15.4. Least privilege

If a plugin or service dependency does not require full system access, restrict privileges by function. ABI or package boundaries do not inherently form a sandbox; privilege isolation requires separate processes, containers, or dedicated protection mechanisms.

### 15.5. SBOM

A **Software Bill of Materials (SBOM)** is an inventory of software components present in an artifact or product, potentially including names, versions, sources, and dependency relationships.

An SBOM supports:

- Dependency inventory.
- Vulnerability impact assessment.
- License tracking.
- Detecting unauthorized components.
- Reconciling artifacts between build and production.

An SBOM is only useful when generated from actual artifacts, kept current, and scoped completely; an outdated manual list can omit dependencies.

## 16. Diagnosing dependency errors

### 16.1. Missing dependency errors

Symptoms:

- Loader cannot find a library.
- Plugin fails to load.
- Service fails to connect.
- Resource or config does not exist.
- Startup fails before the application reports READY.

Checks:

- Actual names and paths.
- Search paths and search order.
- Architecture/OS.
- Dependency closure.
- Access permissions.
- Deployed container image or package.

### 16.2. Version or ABI mismatches

Symptoms:

- Missing symbols.
- Incompatible symbol versions.
- Module loads yet crashes on invocation.
- Differing data sizes/layouts.
- Incompatible runtime support or TLS.

Checks:

- Actual provider version loaded.
- Target ABI of caller and callee.
- Binary metadata.
- Symbol tables and dependency trees.
- Build flags and runtime version.

### 16.3. Dependency conflicts

Symptoms:

- Two modules require conflicting versions.
- A library is loaded from an unexpected path.
- Behavior differs across machines due to differing search paths.
- Global state or singletons are duplicated.

Inspect the graph, resolver output, loader diagnostics, and actual file paths opened.

### 16.4. Unavailable dependencies

A service may resolve correctly yet remain unavailable:

- Database has not finished starting.
- DNS fails to resolve.
- Broker is recovering.
- Credentials have expired.
- Connection pool has not established connections yet.

Distinguish artifact resolution errors from service availability errors. Recovery differs: installing the right library will not fix a database outage.

### 16.5. Inspection tools

Depending on the platform, you can use:

- Executable/shared library dependency inspection tools.
- Symbol tables and binary metadata.
- Loader diagnostic logs.
- Package manager graphs or lockfiles.
- Process module maps.
- Container/image inspection.
- Service health and connection telemetry.
- SBOMs and vulnerability scanners.

No single tool exposes every dependency type. Correlate build, loader, process, and service runtime information.

## 17. End-to-end example: deploying a service

A service handles network requests, accesses a database, and supports a report-export plugin:

~~~text
Service executable
  ├──► Runtime host
  ├──► HTTP library
  │      ├──► TLS library
  │      └──► Compression library
  ├──► Data access library
  │      ├──► Database driver
  │      └──► Serialization library
  └──► Report plugin (optional)
         └──► Image/PDF library

External service dependencies:
  ├── Database service
  ├── Identity provider
  └── Message broker
~~~

### 17.1. Classification

- Runtime host, HTTP library, and Data access library are direct dependencies of the executable by design.
- TLS, Compression, Database driver, and Serialization may be transitive dependencies.
- Report plugin is an optional dependency loaded when the feature is invoked.
- Database, Identity provider, and Message broker are out-of-process service dependencies.

### 17.2. Startup

The service must load required shared libraries, resolve symbols, and initialize its listener. If the database is needed only at request time, the service may still start while not yet ready for certain features. Readiness policy must reflect this.

### 17.3. Enabling the reporting feature

The host locates the plugin, verifies the ABI version, resolves the plugin's dependencies, and initializes it. If the Image/PDF library is missing, only the reporting feature should fail; other features keep working if this dependency is truly optional.

### 17.4. Upgrading a dependency

If the HTTP library is updated, check TLS/Compression version constraints, ABI compatibility, security fixes, and test connectivity in the final deployment image.

### 17.5. Production failures

If the loader reports a missing TLS library, inspect the deployment closure and image. If the database times out, inspect service availability and networking. If a plugin crashes, inspect the plugin's ABI, version, and dependency closure. All appear as "dependency errors," yet their root-cause layers and remediations differ.

## 18. Dependency graph design principles

1. **Declare direct dependencies accurately.** Do not rely on transitive dependencies pulled in incidentally.
2. **Keep graphs simple.** Avoid unnecessary dependencies and hard-to-manage cycles.
3. **Distinguish phases.** Build, link, load, runtime, test, and deployment closures differ.
4. **Specify version constraints.** State supported ranges, ABIs, and platforms clearly.
5. **Control resolution.** Know which artifact the loader/package manager selects and from where.
6. **Define required vs. optional.** Document which features are affected when a dependency is missing.
7. **Define startup/readiness.** Do not report ready before required hard dependencies are ready.
8. **Manage cycles.** Break dependency cycles or use multi-phase initialization with explicit contracts.
9. **Limit public boundaries.** Use stable interfaces and avoid leaking internal details.
10. **Verify the deployment closure.** Test in a clean environment or final image.
11. **Track the supply chain.** Lock versions, verify provenance, and generate SBOMs.
12. **Have an update/rollback strategy.** Test compatibility and transitive impact before release.

## 19. Dependency graph analysis checklist

When investigating an application, answer:

- Which executable, plugin, or service is the root node?
- Which direct dependencies are declared?
- Through which branches do transitive dependencies enter?
- Are there cycles or strongly connected components?
- Which components are needed at build, link, load, and request time?
- Which components are statically linked vs. dynamically loaded?
- Where does the loader/package manager resolve dependencies from?
- Do versions and ABI constraints align?
- Are there optional or lazy-loaded dependencies?
- Are there out-of-process service, resource, or config dependencies?
- Does the deployment image contain the full dependency closure?
- Are there conflicts or duplicate versions?
- Do dependencies have trusted provenance, checksums/signatures, and an SBOM?
- When a dependency fails, does the application fail, degrade, retry, or wait?
- Can a dependency be rolled back or replaced without corrupting data?

## 20. Self-check questions

**Question 1.** What is a direct dependency?

**Answer:** A component that another component explicitly declares or directly uses according to its contract.

**Question 2.** What is a transitive dependency?

**Answer:** A component required indirectly through one or more intermediate dependencies.

**Question 3.** Why is the dependency closure important?

**Answer:** Because a program may require components across multiple layers to load or execute features; checking only direct dependencies can miss required components.

**Question 4.** What kind of graph is a dependency graph typically?

**Answer:** A directed graph; if acyclic, it is a DAG and can be topologically ordered according to dependency relationships.

**Question 5.** Do dependency cycles always prevent a program from running?

**Answer:** Not always. Some systems support cycles via multi-phase initialization or deferred mechanisms, yet cycles complicate initialization order and version management.

**Question 6.** Is a build dependency necessarily a runtime dependency?

**Answer:** No. Compilers or code generators may be needed only at build time; production artifacts may not require them.

**Question 7.** Does static linking eliminate all dependencies?

**Answer:** No. It embeds certain code into the artifact, yet OS, runtime, driver, resource, and external service dependencies may remain.

**Question 8.** What are the benefits and risks of lazy loading?

**Answer:** It reduces startup work, yet shifts missing or incompatible dependency errors to the time a feature is actually used.

**Question 9.** What problems can a dependency diamond cause?

**Answer:** Two branches may require incompatible versions of the same dependency, causing version conflicts or duplicate instances.

**Question 10.** Does package-manager dependency resolution guarantee the loader will load the right ABI?

**Answer:** Not automatically. Package resolution and binary ABI compatibility are related yet distinct checks.

**Question 11.** How does a service dependency differ from a shared library dependency?

**Answer:** A service typically lives in another process accessed over IPC/network; a shared library is loaded into the process by the loader via linking/loading mechanisms.

**Question 12.** Why must deployment closure be verified on the final image?

**Answer:** The build environment may contain libraries or runtimes omitted from the deployment artifact; only the final image shows which dependencies are actually present.

**Question 13.** How does an SBOM help?

**Answer:** It inventories components and dependency relationships to assess vulnerabilities, licenses, provenance, and blast radius.

## 21. Mental summary

Direct dependencies are components used or declared immediately at a node; transitive dependencies appear through intermediate nodes. The set of reachable dependencies forms the dependency closure. This graph may be a DAG or contain cycles, and must be understood across phases: build, link, load, runtime, test, and deployment.

Libraries, modules, packages, plugins, resources, and services are distinct component types. Static linking, dynamic linking, lazy loading, and service discovery each have their own resolution mechanisms. Versions, ABIs, platforms, search paths, and initialization order determine whether components can work together.

For reliable operation, declare direct dependencies accurately, manage the full dependency closure, control provenance and versions, verify artifacts in the final deployment environment, distinguish required/optional dependencies, and handle missing or unavailable components gracefully. This forms the foundation for understanding direct dependencies, transitive dependencies, and the runtime component graph in programs and software in general.
