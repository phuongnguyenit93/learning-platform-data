# Standalone Runtime

When building a **Domain-Specific Language (DSL)**, the compiler or interpreter is typically developed alongside a full tooling environment: parser, validator, development libraries, debugger, and test runner. When delivering a DSL program to users or deployment systems, you do not always want to install that entire development environment. One solution is to provide a **standalone runtime**: a component that can accept a prepared program or artifact, execute it, and provide the necessary services without depending on the compiler or IDE at runtime.

A standalone runtime is typically packaged as a library, executable, service, or deployment image. It can run DSL source via an interpreter, execute bytecode on a virtual machine, or support ahead-of-time compiled code. The key point is that the runtime has the contract and components needed to execute programs in the target environment.

For example, a development team can use a compiler and IDE to author pricing rules:

~~~text
rule "bulk-discount" {
    when order.quantity >= 10
    then order.discountRate = 0.15
}
~~~

After checking and compiling, the team deploys an artifact containing the compiled rule along with the required runtime. The order-processing service simply loads the artifact and calls the runtime to evaluate the rule. The application server does not need to install a parser, grammar generator, or the full DSL development toolkit.

## 1. What Is a Standalone Runtime?

A **runtime** is the environment responsible for providing the services necessary for a program to operate. Depending on the DSL, the runtime can:

- Load and interpret source or compiled artifacts.
- Manage values, data types, and memory.
- Execute operations and built-in function calls.
- Manage state, variables, scopes, and modules.
- Provide I/O, time, network, or resource access according to policy.
- Schedule tasks, handle asynchronous execution, and manage concurrency.
- Report runtime errors, write logs, and emit telemetry.
- Enforce permissions and resource limits.

A standalone runtime is a runtime that can be deployed and used as an independent execution unit, with required dependencies explicitly specified and supplied. Operators do not need to invoke language-building tools directly to run prepared programs.

The term "standalone" here should be understood in terms of architectural boundaries. The runtime still requires an underlying execution platform such as an operating system, CPU, host-language environment, or external services. A runtime running on the JVM still needs a Java runtime; a runtime packaged in a container still uses the host kernel. The goal is independence from the DSL development toolchain and components unnecessary at runtime, while explicitly controlling genuinely required dependencies.

### 1.1. A Standalone Runtime Does Not Mean Zero Dependencies

A runtime bundle can be self-contained with its interpreter, standard library, and DSL metadata, yet still require:

- A supported operating system and CPU architecture.
- A host runtime such as the JVM, .NET, or native system libraries.
- Configuration, secrets, or input data supplied by the environment.
- External databases, message brokers, or APIs if used by the program.

Therefore, when speaking of a standalone runtime, specify clearly what it is independent from: the compiler, IDE, development server, build-time libraries, or a specific service.

## 2. Distinguishing Compiler, Interpreter, and Runtime

These three concepts are related but serve different roles:

- **Compiler:** analyzes source, checks semantics, and translates the program into another form such as bytecode, IR, target source code, or machine code.
- **Interpreter:** reads program structure or artifacts and directly performs operations according to DSL semantics.
- **Runtime:** provides the environment and services required during execution. An interpreter can be a component of the runtime; ahead-of-time compiled native code may also require a runtime library.

For example:

~~~mermaid
flowchart LR
    A[DSL source] --> B[Compiler]
    B --> C[Bytecode / IR]
    C --> D[Standalone runtime]
    D --> E[Execution]
~~~

An interpreter architecture can be:

~~~mermaid
flowchart LR
    A[DSL source] --> B[Standalone interpreter]
    B --> C[Parser / AST]
    C --> D[Evaluation engine]
    D --> E[Host services]
~~~

In the first architecture, the compiler runs at build time or artifact deployment; the runtime only needs to load the intermediate form. In the second architecture, the runtime must include a parser or evaluator capable of processing source at runtime.

Do not equate "compiled" with "no runtime needed." A native program may still call a runtime library to manage strings, exceptions, garbage collection, async execution, or domain-specific data types.

## 3. Why Is a Standalone Runtime Needed?

### 3.1. Deploying Without Installing the Development Toolchain

Production servers typically only need to run artifacts. Installing a compiler, IDE, or grammar generator on them increases footprint, attack surface, and maintenance cost.

### 3.2. Decoupling Build-Time and Run-Time

The compiler may change frequently during development. The production runtime can be released on its own schedule, with explicitly versioned APIs and artifact formats.

### 3.3. Embedding a DSL into Other Applications

A commercial application may allow users to write rules or expressions. A standalone runtime can be embedded as a library so the host application can load and execute those rules.

### 3.4. Multi-Environment Deployment

The same artifact can run on servers, containers, workers, desktop apps, or edge environments if the runtime has matching builds and a compatible platform contract.

### 3.5. Version and Security Management

A production runtime can include only permitted capabilities rather than the full development toolkit. This helps restrict permissions, control libraries, and update the execution component independently.

### 3.6. Reusing Consistent Semantics

A runtime shared across multiple host applications ensures DSL programs are interpreted by identical rules, provided the applications use compatible runtime versions.

## 4. Boundary Between Build-Time and Run-Time

Designing a standalone runtime starts by deciding which work happens when building an artifact and which work must happen at runtime.

| Task | Build-time | Run-time |
|---|---|---|
| Parse source | Usually yes | Needed only if runtime accepts source |
| Grammar checking | Yes | Can be skipped for trusted validated artifacts |
| Name resolution | Can be done beforehand | May still resolve dynamic symbols |
| Type checking | Usually done beforehand | May need runtime checks for dynamic data |
| Bytecode/IR generation | Yes with a compiler | Load and execute |
| Expression evaluation | Can fold constants | Evaluates against actual data |
| Database connections | Usually no | When required by the program |
| Permission management | Packages capability policy | Enforced during execution |
| Logs and telemetry | Records build metadata | Records runtime activity |

A common goal is shifting as many static checks to build time as possible. The artifact then carries enough information so the runtime does not repeat those steps. Still, the runtime must validate artifacts, check dynamic inputs, and enforce security policies.

For example, the compiler can verify that a rule calls a valid function in the standard library. The runtime still needs to check database access permissions for a specific run because permissions depend on the environment.

## 5. Common Standalone Runtime Models

### 5.1. Standalone Interpreter

The deployment bundle contains the interpreter, parser or AST loader, standard library, and DSL programs:

~~~text
deployment/
├── dsl-runtime
├── stdlib/
├── config/
└── rules/
    └── pricing.dsl
~~~

The runtime reads source or AST, checks required conditions, and interprets the program. This model is convenient when source must be loaded or updated frequently.

In return, the runtime must carry a parser or evaluator, may incur startup overhead, and must treat source as untrusted input if users can upload files.

### 5.2. Bytecode Virtual Machine

The compiler translates DSL to bytecode. The runtime bundle contains the virtual machine, standard library, and artifacts:

~~~text
deployment/
├── dsl-vm
├── runtime-libraries/
├── manifest.json
└── program.bytecode
~~~

The VM reads instructions and executes them. Bytecode can be smaller than source after stripping comments, trivia, and editor-only info. It also helps standardize execution across platforms.

The VM must manage the instruction set, stack or registers, value types, exceptions, modules, and bytecode versions. If a newer compiler emits bytecode an older runtime does not understand, the artifact cannot run or may be misinterpreted.

### 5.3. Runtime for Precompiled Code

The compiler can emit host-language source code or native code. Artifacts may still depend on a runtime library:

~~~text
DSL source
    -> compiler
    -> generated host code
    -> linker
    -> executable + required runtime libraries
~~~

The runtime library can provide DSL types, error handling, schedulers, serialization, or host APIs. This suits scenarios needing high performance or tight integration with a platform ecosystem.

### 5.4. Embedded Runtime

The runtime is packaged as a library for the host application to initialize and call via APIs:

~~~text
Host application
    |
    +-- create runtime
    +-- load DSL artifact
    +-- provide host services
    +-- invoke entry point
    +-- collect result
    +-- dispose runtime
~~~

The host application controls lifecycle, configuration, permissions, and data exchange. The runtime must clearly define APIs, object ownership, exception handling, and thread safety.

### 5.5. Runtime as a Separate Service

A runtime service can run independently over HTTP, gRPC, or a message queue. Other applications send artifacts or evaluation requests and receive results and diagnostics.

This model isolates processes and restricts the execution environment. In return, it requires handling authentication, authorization, networking, timeouts, retries, availability, and tenant isolation.

## 6. Internal Components of a Standalone Runtime

A DSL runtime can include multiple components:

~~~mermaid
flowchart TD
    A[Runtime API / CLI] --> B[Artifact loader]
    B --> C[Version and integrity checks]
    C --> D[Execution engine]
    D --> E[Value and type system]
    D --> F[Standard library]
    D --> G[Scheduler]
    D --> H[Host capability bridge]
    D --> I[Error and diagnostics]
    D --> J[Resource manager]
    H --> K[Host application / OS]
~~~

### 6.1. Artifact Loader

The loader reads artifact files or payloads and identifies format, version, entry point, and dependent modules. It must validate size, structure, and integrity before passing data to the execution engine.

### 6.2. Execution Engine

The execution engine runs the AST, bytecode, IR, or linked code. It manages frames, stack, instruction pointer, program state, and control flow depending on the architecture.

### 6.3. Value and Type System

The runtime must represent types supported by the DSL: numbers, strings, booleans, lists, records, domain objects, optionals, functions, or references. Comparison, conversion, and equality rules at runtime must align with the semantics checked by the compiler.

### 6.4. Standard Library

The standard library provides built-in functions and types such as math, strings, dates/times, collections, serialization, or querying. The runtime must ensure the standard library version is compatible with the artifact.

### 6.5. Host Capability Bridge

The bridge connects DSL programs to host application services: reading configuration, accessing data, writing logs, or calling APIs. DSL programs should not be allowed arbitrary access to all internal host objects.

### 6.6. Resource Manager

The resource manager tracks memory, file handles, sockets, tasks, transactions, and releasable resources. It can enforce per-execution quotas and timeouts.

### 6.7. Error and Diagnostics

The runtime must convert execution errors into observable structures: error kind, source location if the artifact retains mappings, stack trace, correlation ID, and relevant context.

## 7. Executable Artifacts and Manifests

A standalone runtime typically receives a packaged **artifact**. An artifact can be source, serialized AST, bytecode, IR, or an executable. A manifest describes the format and runtime requirements.

Conceptual manifest example:

~~~json
{
  "artifactFormat": "example-dsl-bytecode",
  "artifactVersion": 3,
  "languageVersion": "2.1",
  "minimumRuntimeVersion": "2.4",
  "entryPoint": "main",
  "modules": ["stdlib.core", "stdlib.math"],
  "capabilities": ["logging", "read-config"],
  "target": {
    "os": "linux",
    "architecture": "x86_64"
  }
}
~~~

The fields above are design examples. A real contract needs to specify:

- Artifact type and format version.
- Associated language or grammar version.
- Minimum and maximum runtime versions if applicable.
- Entry point or list of modules to load.
- Required libraries and extensions.
- Capabilities requested by the program.
- Target platform if the artifact is platform-dependent.
- Hash, signature, or verification metadata if needed.

Manifests enable the runtime to reject incompatible artifacts before execution. They also help deployment systems pick the right image or runtime version.

## 8. Designing Artifact Formats

The artifact format should match the execution model.

### 8.1. DSL Source

Advantages are readability, editability, and preservation of comments. The runtime needs a parser and semantic analysis sufficient to process source. If source is user-supplied, treat it as untrusted input.

### 8.2. Serialized AST

An AST avoids re-parsing and preserves program structure. However, AST formats are often tied to compiler or grammar versions. Schema versioning is necessary, and compatibility across all AST versions must not be assumed.

### 8.3. Bytecode or IR

Bytecode/IR is typically suitable when the runtime has a stable VM. Artifacts can be smaller and faster to execute than source. Version the instruction set, data types, module references, and verification rules.

### 8.4. Generated Source or Machine Code

Artifacts can be host-language source or executables. They leverage platform compilers/linkers but require managing ABIs, linked libraries, and target platforms.

| Artifact | What Does the Runtime Need? | Points to Manage |
|---|---|---|
| DSL source | Parser and evaluator/compiler | Grammar, source validation |
| Serialized AST | AST loader and engine | AST schema, language version |
| Bytecode/IR | VM or IR executor | Instruction set, runtime ABI |
| Host source | Host compiler or prebuilt binary | Host language/runtime version |
| Native executable | OS and required runtime libraries | CPU, ABI, dynamic libraries |

No single format is best for every DSL. The choice depends on program updateability, performance requirements, source trustworthiness, and deployment platforms.

## 9. Runtime API and Execution Lifecycle

If the runtime is embedded or shipped as a library, host applications need a stable API.

A conceptual API:

~~~java
RuntimeOptions options = RuntimeOptions.builder()
    .timeout(Duration.ofSeconds(5))
    .memoryLimit(64 * 1024 * 1024)
    .build();

try (DslRuntime runtime = DslRuntime.create(options)) {
    runtime.registerCapability("read-config", configProvider);
    Program program = runtime.load(Path.of("pricing.bundle"));
    Value result = program.invoke("calculate", input);
    System.out.println(result);
}
~~~

This is illustrative pseudocode, not the API of a specific library. It shows the usual steps:

1. Create the runtime with configuration and limits.
2. Register permitted host capabilities or services.
3. Load and verify the artifact.
4. Invoke an entry point or exported function.
5. Receive the result or error.
6. Release resources.

### 9.1. Runtime Lifecycle

A lifecycle might include:

- **Created:** runtime is instantiated, no program loaded yet.
- **Configured:** capabilities, libraries, and policies are registered.
- **Loaded:** artifact has been verified and loaded.
- **Running:** one or more invocations are executing.
- **Stopping:** stops accepting new work and waits for or cancels running tasks per policy.
- **Disposed:** resources have been released.

The API must specify which operations are valid in each state. For instance, forbid calling `invoke` after `dispose`, and forbid changing capabilities mid-invocation if doing so breaks consistency.

### 9.2. Managing Invocations

A runtime can hold global state across calls or create an isolated context per invocation. Clarify:

- Which variables and state are shared across calls?
- Are invocations independent and thread-safe?
- Does an exception corrupt the whole runtime or only the current invocation?
- Can one invocation be cancelled without affecting others?
- Can artifacts be unloaded or hot-swapped while running?

## 10. Embedded Runtimes and Host Application Boundaries

When embedding a DSL in an application, the runtime does not operate in a vacuum. It shares the process, memory, threads, and resources with the host.

An integration contract should define:

- How the host initializes and disposes the runtime.
- How inputs are passed and outputs received.
- Which data types are exchanged directly.
- How exceptions or cancellations propagate.
- Ownership rules for objects and buffers.
- Thread safety and concurrency.
- Which capabilities are exposed.
- How the host provides logger, clock, storage, or networking.

For example, the host can register a config-reading service:

~~~text
runtime.registerCapability(
    name = "read-config",
    inputType = ConfigKey,
    outputType = Optional<String>,
    handler = hostConfigProvider
)
~~~

DSL programs call only registered capabilities. The runtime validates input/output types, access rights, and call limits. This establishes a clean boundary between language and host application.

### 10.1. Avoid Reverse Dependencies on the Compiler

The runtime should not need access to the compiler project, parser generator, or toolchain source directories just to execute artifacts. If the runtime shares a library with the compiler, extract needed APIs and implementations into a dedicated runtime module with a clean dependency graph.

### 10.2. Do Not Expose Internal Host Implementations

If the DSL can access arbitrary host application objects, the runtime struggles to maintain compatibility and security. Expose narrow, typed interfaces and capabilities rather than the full object graph.

## 11. Standard Library and Extensions

A DSL may provide a standard library such as:

- Core: primitive types, equality, conversions, and collections.
- Math: arithmetic, statistics, and units.
- Text: string manipulation and patterns.
- Time: dates/times, durations, and timezones.
- Data: serialization, schemas, and queries.
- Workflow: tasks, events, retries, and scheduling.
- Logging: structured logs and diagnostic context.

The runtime must specify which libraries are mandatory and which are optional extensions. If an artifact calls a stdlib function, the runtime must supply a compatible implementation.

### 11.1. Extension API

Extensions let the host or plugins add domain functions and types. Extensions need:

- Identifier and version.
- Function signatures or type schemas.
- Required capabilities.
- Registration and initialization rules.
- Runtime compatibility policy.
- Error-handling and resource-cleanup mechanisms.

Never automatically load every plugin found on the filesystem. The runtime needs an allowlist or an appropriate trust mechanism.

### 11.2. Library Compatibility

Changing a function signature, return type, or standard function semantics can alter how older artifacts behave. Manifests should record the library version or API profile required by the artifact.

## 12. Version Compatibility Between Compiler and Runtime

The compiler and runtime can be released independently. Hence, a clear compatibility policy is essential.

For example:

- Compiler 2.5 emits bytecode format 3.
- Runtime 2.4 supports only bytecode format 2.
- Runtime 2.6 supports formats 2 and 3.

In that case, the new artifact cannot run on runtime 2.4. The loader should detect and report the compatibility error before executing.

### 12.1. Versions to Manage

A system may track several independent versions:

- Language version: DSL syntax and semantics version.
- Compiler version: version of the tool producing the artifact.
- Artifact format version: schema or instruction format.
- Runtime version: engine version.
- Standard library version: built-in API version.
- Extension ABI/API version: plugin contract.

Do not use a single version number for everything if components have separate lifecycles.

### 12.2. Compatibility Policy

Policies may state:

- Newer runtimes read older artifacts within a supported window.
- Older runtimes reject newer artifacts.
- Artifacts record a minimum runtime version.
- Breaking changes increment the artifact format or language version.
- Migrations run at build time rather than mutating artifacts in production.
- Extensions load only when ABI/API versions are compatible.

### 12.3. Pre-Execution Checks

The loader can verify the manifest, versions, modules, and capabilities before creating an execution context. If incompatible, errors should state the required version and current runtime version.

For example:

~~~text
Artifact requires runtime >= 2.6.
Current runtime version: 2.4.
Upgrade the runtime or rebuild the artifact for a supported target.
~~~

## 13. Packaging and Distributing the Runtime

A runtime can be distributed in several ways.

### 13.1. Standalone Executable

Package the engine with required libraries as an executable or deployment directory. This is simple to operate via command line or a service manager.

### 13.2. Embedded Library

Distribute a library in the host's ecosystem, such as a JAR, NuGet package, or native library. The host initializes the runtime and manages its lifecycle.

### 13.3. Container Image

A container image contains the runtime, libraries, default configuration, and either the artifact or a mechanism to fetch it. It standardizes the filesystem and user-space dependencies across environments.

Containers still share the host kernel and require configuring networking, volumes, identity, and resource limits. A container does not automatically secure a program if capabilities and OS privileges remain too broad.

### 13.4. Platform Installers

Installers can be built for Windows, Linux, or macOS. Specify target OS, CPU architecture, native libraries, and upgrade procedures.

### 13.5. Comparison

| Distribution Method | Strengths | Things to Manage |
|---|---|---|
| Executable | Easy to run and automate | Native dependencies, updates |
| Library | Direct host integration | ABI/API, lifecycle, thread safety |
| Container | Consistent user-space environment | Image size, kernel, volumes, networking |
| Installer package | OS integration | Multiple targets and upgrade procedures |
| Runtime service | Process isolation, shared engine | Networking, auth, availability, tenancy |

## 14. Startup, Artifact Loading, and Performance

Startup time and execution time are distinct costs. A standalone runtime may need to:

- Initialize the engine and standard library.
- Read the manifest and verify the artifact.
- Load modules or decode bytecode.
- Resolve symbols and prepare function tables.
- Create the execution context.
- Perform the invocation.

For short-lived or serverless workloads, startup latency matters. For long-running workloads, throughput and per-invocation cost matter more.

Techniques that can help:

- Lazy loading for unneeded modules.
- Caching verified artifacts or loaded modules.
- Reusing runtime instances when the lifecycle permits.
- Precompiling or AOT compiling stable parts.
- Optimizing value and instruction representations.
- Bounding caches so memory does not grow indefinitely.

Caches must be tied to artifact identity and runtime/library versions. Never reuse compiled output or loaded modules if their underlying dependencies have changed.

## 15. Memory and Resource Management

A runtime may run multiple programs or multiple invocations in the same process. Therefore, resources must be scoped clearly.

### 15.1. Memory

Depending on the implementation language, the runtime can use:

- Garbage collection.
- Reference counting.
- Explicit ownership and lifetimes.
- Arena or region allocation.
- Per-invocation object management.

What matters is that objects are not retained past their needed lifetime and the runtime can bound memory per program.

### 15.2. Files, Sockets, and Handles

If the DSL is permitted to open files or make network connections, the runtime must control:

- Permitted paths or endpoints.
- Concurrent handle counts.
- Timeouts and cancellation.
- Cleanup when an invocation ends or errors.
- Read/write volume limits.

### 15.3. Tasks and Threads

If the DSL supports async or parallel execution, the runtime needs a scheduler and cancellation rules. Specify whether child tasks are cancelled when a parent invocation fails, where exceptions propagate, and which resources are shared.

### 15.4. Per-Invocation Quotas

The runtime can set limits on:

- CPU time.
- Wall-clock time.
- Instruction or evaluation step counts.
- Memory.
- Concurrent tasks.
- Capability call counts.
- Input/output sizes.

Quotas prevent a buggy or malicious program from exhausting host resources.

## 16. Security and Sandboxing

DSL programs may be supplied by users, tenants, or external systems. The runtime must treat artifacts and inputs as data requiring verification, even after compiler checks.

### 16.1. Capability-Based Security

One design grants the program only explicitly permitted capabilities:

~~~text
runtime policy:
    allow logging
    allow read-config
    deny arbitrary-file-write
    deny process-spawn
    allow database-query with read-only credentials
~~~

Programs can execute operations only through capabilities registered by the runtime or host. Permissions should never be inferred from function names in source code.

### 16.2. Sandboxing

A sandbox can restrict:

- Filesystem paths.
- Network destinations.
- System calls or process creation.
- Memory and CPU.
- Loadable modules and extensions.
- Secret access.

Runtime-level sandboxing should pair with OS or container isolation whenever programs can invoke native code or external libraries.

### 16.3. Artifact Integrity

The runtime can verify hashes or signatures to confirm an artifact was not tampered with after build or release. Signatures must tie into the system's trust policy and key management.

### 16.4. Untrusted Extensions

Plugins running in-process can possess privileges equivalent to the runtime host. If extensions come from untrusted sources, use process isolation or appropriate sandboxes rather than relying solely on plugin interfaces.

### 16.5. Error Recovery

The runtime must handle exceptions, timeouts, cancellations, and host service failures. One failing invocation must not corrupt the state of other invocations if the architecture promises isolation.

## 17. Determinism and Reproducibility

For DSLs used in rules, calculations, or workflows, identical inputs may need to yield identical results. The runtime should identify non-deterministic sources:

- System clock and timezones.
- Random number generators.
- Collection iteration order.
- Scheduling and concurrency.
- External database or API state.
- Locale and number formatting.

When reproducibility is required, the runtime can accept clock, random seeds, and mocked external services from the host; record artifact version, configuration, and inputs; or capture execution traces to reproduce failures.

Not every DSL requires deterministic execution. In interactive workflows or distributed systems, some outcomes depend on wall time and external state. What matters is specifying what is guaranteed versus what depends on the environment.

## 18. Runtime Logging, Tracing, and Diagnostics

Standalone runtimes typically run outside development environments, so they need adequate operational observability.

Information to record:

- Runtime version and artifact ID.
- Invocation ID or correlation ID.
- Entry point and start/end timestamps.
- CPU time and wall-clock time.
- Instruction or evaluation step counts if available.
- Capabilities invoked.
- Outcome: success, error, timeout, or cancellation.
- Source span if the artifact retains debug mappings.

Do not log full inputs or secrets by default. Maintain masking policies for sensitive data and cap log sizes.

### 18.1. Source Mapping

If the compiler strips source structure or emits bytecode, the runtime can retain mappings from instructions back to source spans. When an error occurs, the runtime can display:

~~~text
pricing.dsl:18:12
Division by zero while evaluating discountRatio.
Invocation: 8f...
Artifact: pricing-rules-2026-04
~~~

Mappings can be packaged separately to shrink production artifact sizes or bundled in full for debug builds.

## 19. Program Updates and Multi-Version Deployment

A runtime service may need to run multiple artifact versions concurrently. For example, in-flight requests continue using an old rule version while new requests use a new rule version.

Strategies:

- **Replace in place:** load the new version and route all new invocations to it.
- **Versioned artifacts:** keep multiple versions and select by tenant, request, or configuration.
- **Blue/green deployment:** run two runtime fleets and shift traffic after verification.
- **Canary:** shift a small fraction of traffic to the new artifact before expanding.

The runtime must define when older versions are unloaded. Never free modules or objects still used by running invocations.

### 19.1. Rollback

Artifact and runtime versions should be released in a way that allows cleanly reverting to a prior version. Rollback must account for data schemas, already-executed side effects, and runtime compatibility. Reverting to an older artifact cannot automatically undo database writes or external deployments already executed.

## 20. Testing a Standalone Runtime

Runtime testing must confirm artifacts run accurately in the target environment without implicit reliance on the development toolchain.

### 20.1. Compiler-Independence Testing

Build the artifact in a build environment, then move the artifact and runtime bundle to a clean environment containing only declared dependencies. Verify the program runs without the compiler or IDE.

### 20.2. Compatibility Testing

- Older artifacts on newer runtimes within the supported window.
- Newer artifacts on older runtimes must be rejected clearly when incompatible.
- Standard library and extension versions match.
- Target OS/CPU matches.
- Missing or malformed manifest fields.

### 20.3. Lifecycle Testing

- Creating and disposing the runtime.
- Loading valid and invalid artifacts.
- Invoking entry points repeatedly.
- Cancelling invocations.
- Handling exceptions and timeouts.
- Releasing files, sockets, and tasks.

### 20.4. Isolation and Resource Testing

- Programs cannot invoke forbidden capabilities.
- Memory and time quotas are enforced.
- Corrupted artifacts do not crash the host.
- Failing invocations do not affect other invocations under isolation guarantees.
- Oversized inputs or malformed structures are handled gracefully.

### 20.5. Performance Testing

Measure startup, artifact loading, invocation time, throughput, memory footprint, and host bridge overhead separately. Use workloads representative of how the runtime is deployed.

## 21. Design Example: Standalone Runtime for a Rule DSL

Suppose a DSL defines discount rules:

~~~text
rule "bulk-discount" {
    when order.quantity >= 10
    then order.discountRate = 0.15
}
~~~

An architecture can follow these steps:

1. Compiler parses and validates the rule.
2. Compiler resolves `order` and `quantity` against the known schema.
3. Compiler checks `Decimal`, `Integer`, and `Boolean` types.
4. Compiler generates bytecode or a serialized rule model.
5. Build produces the artifact along with a manifest and standard library version.
6. The standalone runtime loads the artifact.
7. The host supplies the `Order` input and required capabilities.
8. The runtime evaluates the condition.
9. If the condition holds, the runtime returns a result or effect per policy.
10. The host applies changes within the application's transaction.

Diagram:

~~~mermaid
flowchart TD
    A[Rule source] --> B[DSL compiler]
    B --> C[Semantic checks]
    C --> D[Rule artifact + manifest]
    D --> E[Standalone rule runtime]
    F[Host application] --> G[Input and capabilities]
    G --> E
    E --> H[Evaluation result]
    H --> F
~~~

The runtime does not need direct database write access if the host wants to control transactions. It can return a result describing the proposed `discountRate`; the host decides whether to commit.

### 21.1. Input and Output Contract

A simple contract might be:

~~~text
Input:
    order.quantity: Integer
    order.discountRate: Decimal

Output:
    decision: Boolean
    proposedChanges:
        order.discountRate: Decimal
~~~

Contracts keep host and runtime decoupled from each other's internal object layouts. Schemas are versioned and can be checked when loading the artifact.

### 21.2. Capability Policy

The rule only needs to read `order` and return proposed changes. The runtime needs no filesystem, network, or process privileges. If a rule needs to send notifications, the host can register a dedicated `send-notification` capability with scoped limits.

## 22. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Runtime depends on compiler project | Production must install unnecessary toolchain | Extract a minimal runtime module and API |
| Missing manifest or version | Incompatible runtime may load the artifact | Record artifact format and minimum runtime version |
| Assuming native code needs no runtime | Missing support libraries or ABI at runtime | Document runtime dependencies |
| Loading arbitrary plugins | Increases risk of executing untrusted code | Allowlist, digital signatures, or process isolation |
| Exposing entire host object graph | DSL couples to implementation and gets excessive privileges | Use a typed capability bridge |
| No resource limits | One invocation can exhaust memory or CPU | Set quotas, timeouts, and cancellation |
| Undefined lifecycle | Resource leaks or using runtime after dispose | Define states and ownership |
| Dropping source mappings | Hard to diagnose errors in production | Package appropriate debug metadata |
| Unintended state shared across invocations | Data leaks across requests or tenants | Isolate execution contexts and define state scope |
| Updating artifacts while in use | Active invocations may fail or read unloaded modules | Manage artifact versions and lifecycles |
| Treating containers as the sole security boundary | Processes may still hold excessive host privileges | Combine OS isolation, capabilities, and quotas |
| Never testing in a clean environment | Hidden dependencies surface only at deployment | Test the bundle in the target environment |

## 23. Process for Designing and Deploying a Standalone Runtime

A practical process can include:

1. **Identify consumers:** is the runtime invoked from a CLI, host library, service, or worker?
2. **Choose the execution model:** interpreter, AST evaluator, bytecode VM, IR executor, or native code.
3. **Separate build-time and run-time:** decide which parsers, compilers, and validators do not belong in production.
4. **Define the artifact:** format, manifest, entry point, modules, debug mappings, and integrity metadata.
5. **Define the runtime API:** lifecycle, load, invoke, result, exceptions, and dispose.
6. **Define the host boundary:** inputs/outputs, capabilities, ABI, and ownership.
7. **Package libraries:** standard library, extensions, and native dependencies.
8. **Establish a versioning policy:** language, compiler, artifact, runtime, stdlib, and extensions.
9. **Design security:** sandbox, capabilities, quotas, artifact verification, and isolation.
10. **Design operations:** logging, tracing, health checks, metrics, updates, and rollback.
11. **Test in a clean environment:** verify no development toolchain is required.
12. **Document target support:** OS, CPU, host runtime, dependencies, and upgrade procedures.

The outcome of this process is not just an executable. It is a verifiable deployment contract connecting the compiler, artifact, runtime, host application, and operational environment.

## 24. Criteria of a Good Standalone Runtime

A good standalone runtime executes artifacts strictly according to DSL semantics, declares its dependencies, provides a clear API and lifecycle, and enforces necessary bounds to run safely in the target environment.

Key questions:

- Does the runtime need a parser/compiler at execution time, or only prepared artifacts?
- How are artifact formats and runtime versions identified?
- Which standard library and extensions are mandatory?
- Through what contract does the host pass data and capabilities?
- How does the runtime manage invocations, memory, tasks, and resources?
- Which filesystems, networks, and services may programs access?
- Where are timeouts, cancellations, and quotas enforced?
- How are runtime errors mapped back to source and observed?
- Can artifacts be updated or rolled back without breaking running invocations?
- Does the deployment package run in a clean environment with only declared dependencies?

A standalone runtime separates language development from operating DSL programs. When artifacts, APIs, versioning, capabilities, and lifecycles are cleanly designed, the compiler handles build-time tasks while a lean, controlled runtime handles execution in production, embedded host apps, or across supported platforms.
