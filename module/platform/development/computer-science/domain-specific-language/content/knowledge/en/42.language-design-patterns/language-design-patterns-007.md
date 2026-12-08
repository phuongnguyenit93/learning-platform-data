# Controlled Extensibility

A Domain-Specific Language (DSL) usually begins with a syntax and feature set just small enough to solve a specific group of problems. As users and systems grow, they may need additional data types, functions, annotations, directives, backends, validators, or integrations with other platforms. If every need is met by editing the compiler core directly, the language quickly becomes hard to maintain. If every component is allowed to inject arbitrary syntax and behavior, the DSL easily loses consistency, security, and compatibility.

**Controlled extensibility** is a DSL design approach that allows adding capabilities through predefined extension points with clear interfaces, permissions, compatibility rules, and boundaries. Extensions can broaden the language or toolchain while still obeying shared principles for parsing, typing, diagnostics, execution, security, and lifecycle.

For example, an infrastructure DSL might allow a backend plugin:

~~~text
target "kubernetes" {
    provider = plugin("company.kubernetes", version = "2.1")
}

service "orders-api" {
    replicas = 3
    expose = http(port = 8080)
}
~~~

The plugin can transform the service model into Kubernetes resources. However, the plugin must conform to the DSL's schema, capabilities, and version contracts. It cannot arbitrarily redefine the semantics of `replicas` or access secrets outside its granted scope.

In the **Language Design Patterns** chapter, controlled extensibility is a major architectural decision. It establishes what belongs to the core language, what belongs to extensions, who can install extensions, how extensions coordinate, and how the system protects users from conflicts or unexpected behavior.

## 1. Why Does a DSL Need Extensibility?

A DSL is designed for a specific domain, yet that domain can evolve over time. Users may need to:

- Add functions or built-in operations.
- Add types, literals, or annotations.
- Integrate new providers or backends.
- Add domain validation rules.
- Generate output for different targets.
- Connect with build systems, CI, or editors.
- Add shared domain libraries.
- Customize diagnostics or formatting.

Without an extension mechanism, each change may require modifying the core, releasing a new compiler, and forcing everyone to upgrade.

### 1.1. Reducing Coupling

Extension points allow external modules to supply behavior through stable interfaces. The compiler core does not need to know details of each provider or plugin.

### 1.2. Supporting Domain-Specific Variations

A DSL platform may serve multiple organizations or platforms. Extensions let each group add needed integrations without bloating the base language.

### 1.3. Accelerating Innovation

Plugin teams can experiment with features independently. Once a feature proves useful and stable, it can be promoted into the core in a later version.

### 1.4. Keeping the Core Small

The core should hold common semantics and abstractions. Specialized integrations can sit outside the core to reduce dependencies and maintenance scope.

### 1.5. Unbounded Extensibility Introduces Risks

If extensions can alter grammar, override functions, or execute arbitrary code, users may no longer know what DSL source actually means. Different plugins could define the same name with different behavior, making outcomes depend on load order.

The goal is extending capabilities within a predictable, verifiable, and governable model.

## 2. What Is an Extension Point?

An **extension point** is a pre-designed slot in the architecture where external components can supply behavior. An extension point must define:

- The interface or schema extensions must implement.
- When extensions are loaded and invoked.
- Input and output data.
- Granted capabilities.
- Error and cancellation rules.
- Version compatibility.
- Registration and discovery mechanisms.
- Conflict resolution rules.

A good extension point is not an arbitrary callback. It is part of the public contract of the toolchain.

### 2.1. Extension API

The extension API defines types and operations plugins can use. For example:

~~~typescript
interface DslExtension {
  id: string;
  apiVersion: string;
  initialize(context: ExtensionContext): void;
  dispose(): void;
}
~~~

The interface above is illustrative. Real APIs must define thread safety, lifecycle, exceptions, and permissions.

### 2.2. Extension Manifest

The manifest describes plugin metadata:

~~~yaml
id: company.kubernetes
version: 2.1.0
extensionApi: "3"
entrypoint: com.company.dsl.KubernetesExtension
capabilities:
  - emit-artifacts
  - read-semantic-model
~~~

Tools can inspect the manifest before loading the plugin.

### 2.3. Extension Registry

The registry stores approved extensions, versions, sources, and checksums. It can be a local catalog or an internal service.

### 2.4. Extension Lifecycle

An extension may pass through these stages:

~~~mermaid
flowchart LR
    A[Discover] --> B[Validate manifest]
    B --> C[Resolve dependencies]
    C --> D[Check permissions]
    D --> E[Load]
    E --> F[Initialize]
    F --> G[Invoke]
    G --> H[Dispose]
~~~

Each step needs clear failure behavior. For instance, an API-incompatible extension must be rejected before invocation.

## 3. Extensible Layers in a DSL

Not every extension modifies the grammar. Extensibility can happen across multiple layers.

| Layer | Typical Extension | Impact |
|---|---|---|
| Syntax | Grammar plugin, annotation | Source language |
| Semantic | Type, validator, resolver | Program meaning |
| Standard library | Function, module | Expression capability |
| Runtime | Host function, adapter | Execution behavior |
| Backend | Code generator, target | Output artifacts |
| Tooling | Formatter, linter, language server | Developer experience |
| Integration | Registry, cloud provider, CI | System connectivity |

### 3.1. Syntax Extensions

Syntax extensions add new constructs or extend the grammar. This type has broad impact because it changes how the parser interprets source.

### 3.2. Semantic Extensions

Semantic extensions add types, rules, annotations, or name resolvers without necessarily changing the grammar.

### 3.3. Library Extensions

Library extensions add functions or modules callable from DSL source. Type signatures and side effects must be defined.

### 3.4. Runtime Extensions

Runtime extensions supply host functions or adapters so the DSL can interact with external systems.

### 3.5. Backend Extensions

Backend extensions transform IR or semantic models into output for specific targets.

### 3.6. Tooling Extensions

Tooling extensions add formatters, linters, code actions, documentation generators, or test reporters.

### 3.7. Integration Extensions

Integration extensions connect package registries, cloud platforms, databases, build systems, or observability services.

## 4. Designing the Core Language and Extension Boundaries

The core language should keep concepts that are stable, universal, and require uniform semantics. Extensions should hold parts that vary by platform or specialized need.

For example:

~~~text
Core:
    service
    variable
    expression
    type
    dependency
    resource

Extensions:
    kubernetes deployment
    cloud database
    organization policy
    custom validation
~~~

### 4.1. Core Contract

The core must define:

- Base grammar.
- Public AST/IR.
- Type system.
- Name resolution rules.
- Diagnostic model.
- Extension lifecycle.
- Capability model.

### 4.2. Stable Abstractions

Extensions should depend on stable abstractions like `Resource`, `TypeRef`, `Diagnostic`, and `ArtifactWriter`, not private classes or internal compiler passes.

### 4.3. Keep Implementation Private

Do not expose all compiler internals merely for plugin convenience. Every exposed API becomes part of the compatibility surface to maintain.

### 4.4. Extension Boundaries Must Be Clear

If a plugin can mutate the AST after type checking, it can break invariants that the code generator relies on. It is better to specify which phase plugins run in and which data types they may modify.

### 4.5. Fail Closed

If an extension is missing, has the wrong version, or lacks capabilities, the tool should report a clear error. Never silently skip an extension if doing so alters semantics or output.

## 5. Controlled Syntax Extensibility

Letting plugins add syntax is very flexible but easily introduces ambiguity.

### 5.1. Syntax Namespaces

Require extension syntax to live inside a namespace:

~~~text
@kubernetes.deployment {
    replicas = 3
}
~~~

Namespaces prevent keyword collisions between plugins.

### 5.2. Annotations Instead of New Grammar

If the goal is merely attaching metadata to declarations, annotations may suffice:

~~~text
@cloud.region("asia")
service "orders" {
    replicas = 3
}
~~~

Annotations usually impact the grammar far less than letting plugins define new production rules.

### 5.3. Extension Blocks

A DSL can provide namespaced blocks:

~~~text
service "orders" {
    replicas = 3

    extension "company.observability" {
        metrics = true
        tracing = true
    }
}
~~~

The core parser only needs to understand the generic extension block structure; the plugin validates the inner content against its schema.

### 5.4. Grammar Fragments

If grammar fragments are truly needed, specify:

- Where plugins register productions.
- How tokens or keywords are namespaced.
- Precedence and associativity.
- Ambiguity detection.
- Parser generation or dynamic parsing.
- Language version and extension version.

### 5.5. Do Not Let Plugins Override Core Grammar

A plugin should not redefine the meaning of core keywords or productions. Changing core language semantics is language evolution and requires its own proposal and versioning.

### 5.6. Syntax Compatibility

Syntax extensions need explicit declarations in the project manifest. When opening source, tools must know which extensions and versions are enabled to parse it.

## 6. Extending the Semantic Model

Semantic extensions add validation rules or domain concepts after source is parsed.

For example, a policy extension checks:

~~~text
service "orders" {
    replicas = 3
    network = network.public
}
~~~

The extension can emit a diagnostic if a service handles sensitive data while using a public network.

### 6.1. Validator Extensions

Validators inspect the semantic model and return diagnostics. They should not mutate source or cause side effects if the contract permits checking only.

### 6.2. Type Extensions

Plugins can register domain types like `Money`, `Duration`, or `CloudRegion`. Define valid literals, equality, serialization, and operators.

### 6.3. Resolver Extensions

Resolvers can look up resources or symbols from external registries. They require timeouts, caching, credential scoping, and deterministic behavior.

### 6.4. Constraint Extensions

Constraint extensions add rules like min/max bounds, naming policies, or dependency requirements. Rules need stable codes and source locations.

### 6.5. Semantic Invariants

After each compiler phase, define invariants. Extensions may only run in phases with matching data and must not violate established invariants.

## 7. Extending the Standard Library and Built-In Functions

The standard library supplies functions and modules used in the DSL.

For example:

~~~text
region = cloud.currentRegion()
image = registry.resolve("orders-api", tag = "4.2")
~~~

### 7.1. Function Signatures

Each function requires:

- Name and namespace.
- Parameter types.
- Return type.
- Optional/default arguments.
- Error behavior.
- Side effects.
- Resource cost.

### 7.2. Pure Functions

Pure functions do not alter external state and always produce the same output for the same inputs. They are easy to test, cache, and evaluate safely.

### 7.3. Effectful Functions

Functions making network calls, reading environment state, or mutating resources have side effects. Declare effects and capabilities explicitly rather than disguising them as pure arithmetic functions.

### 7.4. Namespaces

Place functions inside plugin namespaces to avoid generic name collisions:

~~~text
company.registry.resolve(...)
~~~

### 7.5. Overloading

If overloading is permitted, define clear resolution rules. Extensions must not register ambiguous overloads where load order changes which function is selected for identical source.

### 7.6. Cost Metadata

Functions can declare cost classes or resource budgets. External calls, regular expressions, and large collection operations should be accounted for differently than small arithmetic functions.

## 8. Runtime Extensions and Host Functions

Runtime extensions let the DSL call functionality provided by the host application.

For example:

~~~text
result = host.inventory.lookup(itemId)
~~~

### 8.1. Host API Contracts

Host functions require signatures, type mappings, error mappings, timeouts, and cancellation behavior.

### 8.2. Capabilities

Instead of exposing the entire host application, grant only required capabilities:

~~~text
capabilities:
    - inventory.read
    - metrics.emit
~~~

### 8.3. Effect Declarations

Functions can be classified as:

- Pure: no side effects.
- Read-only: reads external data.
- Mutating: alters state.
- Privileged: sensitive operations needing separate permission.

### 8.4. Determinism

If a function reads wall-clock time or external state, evaluation is no longer deterministic. Document this clearly so caching, replay, and tests do not assume fixed results.

### 8.5. Cancellation

Host functions should accept cancellation tokens or deadlines so the runtime can stop operations when requests are canceled.

### 8.6. Error Translation

Do not leak internal host stack traces or secrets into DSL diagnostics. Translate them into error codes with redacted context.

## 9. Backend Extensions and Target Plugins

Backends transform semantic models or IR into artifacts for a target.

For example:

~~~text
compile project {
    target = "kubernetes"
    output = "./generated"
}
~~~

### 9.1. Backend Interface

A backend API can receive:

- Typed IR.
- Target configuration.
- Artifact writer.
- Diagnostics sink.
- Resource budget.
- Cancellation context.

and return:

- Generated artifacts.
- Diagnostics.
- Metadata.
- Status.

### 9.2. IR Stability

Backends should depend on versioned IR. IR changes require a compatibility policy or adapters.

### 9.3. Capability Negotiation

Backends can advertise capabilities such as autoscaling, secrets, network policies, or multi-region support. The compiler checks whether source uses features unsupported by the target.

### 9.4. Deterministic Generation

Identical IR and configuration should produce identical output if the backend claims determinism. Avoid unnecessary timestamps or random ordering.

### 9.5. Artifact Ownership

Backends should write only to the granted output location. Never overwrite source files or paths outside the workspace.

### 9.6. Unsupported Features

If a backend does not support a construct, emit a clear diagnostic. Never silently ignore an attribute that affects behavior.

## 10. Extension Registry and Discovery

Extensions must be found and resolved reproducibly.

### 10.1. Registry

A registry can store:

- Extension ID.
- Version.
- Publisher.
- Artifact location.
- Checksum/signature.
- API compatibility range.
- Required capabilities.
- Dependencies.
- Deprecation status.

### 10.2. Discovery

Tools can locate extensions from:

- Project manifest.
- Local plugin directory.
- Configured registry.
- Built-in catalog.

Never automatically load every binary inside an untrusted directory.

### 10.3. Explicit Dependencies

Projects should declare required extensions instead of relying on whatever happens to be installed on a developer's machine.

### 10.4. Lockfiles

Lockfiles pin plugin versions and checksums so CI and developer builds use identical extensions.

### 10.5. Offline Behavior

Documentation should explain how extensions are cached and how offline builds resolve dependencies.

## 11. Namespaces and Conflict Resolution

When multiple extensions are installed, name and behavior conflicts can arise.

### 11.1. Unique Extension IDs

Use clearly namespaced IDs, typically tied to a publisher or organization.

### 11.2. Symbol Namespaces

Function, type, annotation, and block names should be namespaced or registered in a catalog with collision detection.

### 11.3. Duplicate Registration

If two plugins register the same name in the same scope, the tool must report a conflict unless explicit override rules apply.

### 11.4. Load-Order Independence

Compilation results must not change simply because plugin load order changed, unless ordering is an explicitly declared part of the contract.

### 11.5. Explicit Overrides

If overrides are allowed, require explicit syntax and policy:

~~~text
extension "company.custom-policy" {
    overrides = "standard.naming-policy"
}
~~~

Overrides must be reviewed and recorded in diagnostics or build metadata for traceability.

### 11.6. Version Conflicts

Two extensions may require incompatible versions of the same dependency. The resolver must detect conflicts before loading.

## 12. Dependencies Between Extensions

Extensions can depend on other extensions or core capabilities.

For example:

~~~yaml
id: company.cloud-policy
version: 1.4.0
dependencies:
  - id: company.cloud-model
    version: ">=2.0 <3.0"
~~~

### 12.1. Dependency Graph

The resolver builds a graph and checks for cycles, version constraints, and dependency availability.

### 12.2. Optional Dependencies

If a dependency is optional, the extension must define behavior when it is absent. Never produce partial output silently without reporting.

### 12.3. Transitive Dependencies

Indirect dependencies must be pinned and audited for licenses and security just like direct dependencies.

### 12.4. Isolation

Two plugins may require different library versions. Classloader or process isolation can reduce runtime conflicts.

### 12.5. Reproducible Resolution

Lockfiles record the resolved dependency graph. Identical manifests and lockfiles must resolve identical artifacts.

## 13. Versioning and Compatibility of Extension APIs

The extension API is a long-term contract between host and plugin.

### 13.1. API Versions

Distinguish:

- DSL language version.
- Compiler version.
- Extension API version.
- Plugin version.
- Backend target version.

They can follow independent release cadences.

### 13.2. Compatibility Ranges

Plugin manifests can declare supported compiler API ranges. The host checks compatibility before initializing.

### 13.3. Semantic Versioning

If the extension API uses SemVer, clearly define what constitutes a breaking change, including behavioral and lifecycle changes.

### 13.4. Deprecation

Legacy APIs need warning periods, replacements, and migration guides. Never remove callbacks or fields immediately while plugins remain supported.

### 13.5. Capability Negotiation

Host and plugin can negotiate capabilities before execution. Plugins only use features the host advertises as supported.

### 13.6. Unknown Fields and Forward Compatibility

Manifest parsers may ignore unknown metadata if the schema permits. However, fields affecting semantics must never be silently ignored.

## 14. Extension Security

Extensions can execute code outside the compiler core, so a clear permission model is essential.

### 14.1. Trust Levels

Classify extensions as:

- Built-in extensions controlled by the project.
- Verified extensions from trusted publishers.
- Internal extensions managed within the organization.
- Third-party extensions.
- Untrusted extensions.

Trust levels must govern privileges and execution isolation, not serve merely as display labels.

### 14.2. Least Privilege

Grant only necessary capabilities. A manifest generator probably needs neither network access nor read access to the entire repository.

### 14.3. Signatures and Provenance

Verifying artifact signatures and publishers detects tampered extensions. Checksums alone confirm contents match a known digest, without verifying who published them.

### 14.4. Sandboxing

Untrusted plugins should run in appropriate processes, containers, or runtime sandboxes. Restrict filesystem, network, CPU, memory, and child processes.

### 14.5. Secret Isolation

Do not pass secrets to plugins unless a specific capability requires them. When needed, issue scoped, short-lived secrets.

### 14.6. Supply Chain

Inspect plugin dependencies, licenses, provenance, and security advisories. Registries need mechanisms to revoke or quarantine compromised extensions.

### 14.7. Auditing

Record which plugins were loaded, their versions, checksums, capabilities, and critical actions. Never log secrets or sensitive payloads.

## 15. Resource Limits and Reliability

Extensions can exhaust resources or destabilize the host.

Limits should cover:

- Initialization timeout.
- Callback timeout.
- CPU and memory.
- Thread/process count.
- External call count.
- Output bytes and generated files.
- Diagnostic count.
- Concurrency.
- Queue depth.

### 15.1. Per-Plugin Budgets

Each plugin gets an individual budget within the overall execution budget. One plugin must not consume all resources and starve other extensions.

### 15.2. Cancellation

The host passes cancellation tokens and deadlines. Plugins must halt operations and clean up when canceled.

### 15.3. Circuit Breakers

If a plugin repeatedly fails or times out, the host can temporarily suspend calls to it and report a degraded state. Circuit breakers need clear policies and must never mask semantic errors.

### 15.4. Failure Isolation

Plugin errors should be contained within designed boundaries. If a plugin is mandatory for valid output, never continue silently as if the build succeeded.

### 15.5. Retries

Retry only idempotent operations or operations protected against duplicates. Plugin callbacks creating resources must not be retried blindly.

## 16. Determinism and Reproducibility

Controlled extensibility must ensure identical inputs and extension sets yield predictable results.

### 16.1. Deterministic Registration

Extension registries and dependency resolution must have deterministic ordering or order-independent semantics.

### 16.2. Pure Extension Phases

Validator or transformation phases should avoid reading wall-clock time, randomness, or network unless necessary.

### 16.3. External State

If an extension queries registries or cloud APIs, results depend on external state. Snapshot the data or record metadata in the build record.

### 16.4. Stable Output Ordering

Maps, symbols, or resource collections need deterministic ordering if outputs are version-controlled or golden-compared.

### 16.5. Cache Correctness

Cache keys must include extension versions, configurations, and dependency states that affect output. Omitting them causes caches to return stale outputs from older plugin versions.

### 16.6. Build Provenance

Record the extension set and digests in artifact metadata to reproduce builds.

## 17. Extension Lifecycle and State Management

Plugin lifecycles must be defined from discovery through shutdown.

### 17.1. Initialization

Initialization should verify configuration, capabilities, and dependencies. Avoid heavy side effects during load before an execution context exists.

### 17.2. Stateless Extensions

Stateless extensions are easy to parallelize, cache, and test. Whenever possible, keep state inside the request context.

### 17.3. Stateful Extensions

If a plugin maintains caches or sessions, define lifetimes, concurrency, cleanup, and tenant isolation.

### 17.4. Thread Safety

The host must know whether callbacks can run concurrently. If a plugin is not thread-safe, the host can serialize calls, accounting for throughput impact.

### 17.5. Hot Reload

Hot reload must handle classloaders, state migration, and resource cleanup. Never unload a plugin while its threads or resources remain active.

### 17.6. Shutdown

`dispose` needs a timeout and must not hang the process indefinitely. The host can force-terminate workers after the deadline.

## 18. Extending Without Breaking the Core Grammar

A useful pattern keeps the core grammar small and stable while using extension blocks or annotations for domain-specific metadata.

For example:

~~~text
service "orders" {
    replicas = 3

    extension "company.security" {
        dataClassification = "confidential"
        requireEncryption = true
    }
}
~~~

### 18.1. Generic Extension Nodes

The parser builds a generic node holding the extension ID and body. The dedicated plugin validates the body against its own schema.

### 18.2. Schema-Driven Bodies

The extension manifest publishes a schema so IDEs can offer completion and validation without the core parser understanding every field.

### 18.3. Unknown Extensions

If an extension is not installed, the compiler should emit a clear error or permit pass-through only in explicitly defined modes. Never ignore an extension if it affects output.

### 18.4. IDE Support

The language server can load schema metadata to supply completion, hover, and diagnostics for extension blocks.

### 18.5. Extension-Specific Versions

Blocks can specify versions or project manifests can pin versions, ensuring identical source does not change semantics when plugins update.

## 19. Extending the Compiler via Phase Hooks

A compiler has multiple phases. Extensions can attach to specific phases:

~~~mermaid
flowchart LR
    A[Source] --> B[Parse]
    B --> C[AST]
    C --> D[Semantic analysis]
    D --> E[Typed IR]
    E --> F[Optimization]
    F --> G[Backend]
    G --> H[Artifact]
    X[Syntax extension] -.-> B
    Y[Validator] -.-> D
    Z[IR transform] -.-> E
    W[Backend plugin] -.-> G
~~~

### 19.1. Parse Phase

Syntax extensions can provide parser rules or custom nodes, while protecting grammar compatibility.

### 19.2. Semantic Phase

Validators verify domain rules on the AST or semantic model.

### 19.3. IR Transformation

Plugins can transform IR if the compiler defines a transformation contract. Validate IR after each plugin or group of transformations.

### 19.4. Optimization Phase

Optimization extensions must preserve semantics. Equivalence tests or a reference interpreter can verify transformations.

### 19.5. Backend Phase

Backends receive validated IR and generate artifacts. They should not re-parse source text with a separate parser of differing semantics.

### 19.6. Phase Ordering

If multiple plugins run in the same phase, order can affect results. Use bounded dependency or priority declarations and detect cycles.

## 20. Extensions for Validation and Policy

Policy extensions let organizations add domain rules without modifying the core grammar.

For example:

~~~text
policy "production-baseline" {
    requireTLS = true
    requireOwner = true
    forbidPublicDatabase = true
    minimumReplicas = 2
}
~~~

### 20.1. Advisory vs. Blocking Rules

Rules can emit warnings or errors. Severity should be declared by policy and overridable only by authorized roles.

### 20.2. Policy Scope

Policies can apply to projects, modules, environments, or resources. Scoping must be explicit so rules do not accidentally apply system-wide.

### 20.3. Policy Composition

Multiple policies can combine via AND, OR, or precedence. Define conflict semantics, especially when one policy allows and another forbids.

### 20.4. Policy Provenance

Diagnostics should indicate which rule and policy source produced them. Users need to know whether to fix source, adjust config, or request an exception.

### 20.5. Exception Management

Exceptions need an owner, justification, scope, and expiration. Never create permanent global ignores.

## 21. Extensions for Editors and Developer Tooling

Extensions can enhance the IDE experience:

- Completion providers.
- Hover providers.
- Code actions.
- Formatter rules.
- Diagnostic rules.
- Semantic token providers.
- Debug adapters.

### 21.1. Capability Registration

The tooling host should know which features each plugin supports and register them accordingly.

### 21.2. Latency Budgets

Editor features require fast responses. Completion or hover plugins need tight deadlines and cancellation support when users keep typing.

### 21.3. Partial Source

Plugins must handle incomplete ASTs or error nodes without crashing.

### 21.4. Consistent Diagnostics

Plugin diagnostics should use the same severity, source range, code, and related-location model as the compiler core.

### 21.5. Formatting Ownership

Multiple formatter plugins can conflict. Have a single authoritative formatter per file or define an explicit composition order.

## 22. Testing Extension Contracts

Extensions must be tested as public integration boundaries.

### 22.1. API Compatibility Tests

Verify plugins compile and load against published supported host versions.

### 22.2. Manifest Validation

Test missing fields, bad versions, duplicate IDs, dependency conflicts, and invalid capabilities.

### 22.3. Lifecycle Tests

Test initialize, invoke, error handling, cancellation, dispose, and repeated load/unload cycles.

### 22.4. Conformance Suite

The host can supply a shared test suite so plugins verify:

- Input/output schemas.
- Diagnostic contracts.
- Thread-safety expectations.
- Resource budgets.
- Capability enforcement.
- Determinism.

### 22.5. Negative Tests

Test plugins attempting to access files outside scope, call the network unpermitted, exceed output limits, or register conflicting names.

### 22.6. Compatibility Matrix

Test multiple pairs of host/plugin versions and target backend versions.

### 22.7. Integration Tests

Run sample projects through the entire pipeline with real plugins inside sandboxes. Mocks cannot fully verify classloaders, IPC, permissions, and artifact generation.

## 23. Documentation and Discoverability of Extensions

An extension ecosystem needs clear documentation so developers know what a plugin does and whether it is safe and compatible.

An extension page should state:

- Extension ID and publisher.
- Version and API compatibility.
- Purpose.
- Installation source.
- Dependencies.
- Required capabilities.
- Configuration schema.
- Examples.
- Resource limits.
- Security notes.
- Support and deprecation policy.

### 23.1. Registry Metadata

The catalog should display publisher, version, signature status, and capabilities before installation.

### 23.2. Quick Start

Provide a small sample project and a command to verify the extension loaded.

### 23.3. Troubleshooting

Document version mismatch errors, missing capabilities, dependency resolution, and initialization failures.

### 23.4. Support Status

Clearly mark whether an extension is actively maintained or deprecated/archived.

## 24. Governance and Controlling the Extension Ecosystem

When multiple teams develop extensions, governance policies are required.

### 24.1. Admission Policy

Specify which extensions may be installed in production or enterprise environments.

### 24.2. Review and Approval

Extensions with elevated permissions or output impact require security review and owner approval.

### 24.3. Publisher Identity

Manage publisher IDs and signing keys. Maintain revocation procedures if keys are compromised.

### 24.4. Deprecation and Removal

Announce end-of-support timelines, replacements, and migration steps.

### 24.5. Emergency Revocation

The host needs a way to block compromised or critically vulnerable extensions. Policies should document impact on dependent projects.

### 24.6. Extension Tiers

Classify extensions as stable, preview, experimental, or deprecated. Each tier needs defined support levels and compatibility expectations.

## 25. Resource Isolation and Quotas for Extensions

Extensions need budgets so they cannot destabilize the host or starve other plugins.

For example:

~~~yaml
extensionPolicy:
  maxInitializationTime: 2s
  maxCallbackTime: 500ms
  maxMemory: 64Mi
  maxCpuTime: 1s
  maxGeneratedFiles: 100
  maxOutputBytes: 5Mi
  network:
    enabled: false
~~~

This is an illustrative example. Actual values and enforcement depend on the runtime.

### 25.1. Per-Extension Quotas

Each extension receives its own quota for CPU, memory, output, and external calls.

### 25.2. Shared Budgets

Aggregate extension execution must still fit within the overall compilation budget. Per-plugin limits do not replace global limits.

### 25.3. Worker Isolation

Untrusted plugins should run in isolated, terminable workers. The host process retains control over outputs and lifecycles.

### 25.4. Resource Accounting

Track usage by extension ID and version to detect abnormal consumption.

## 26. Comprehensive Example: A Controlled Backend Plugin

Suppose a DSL platform wants to support Kubernetes through a backend plugin.

Manifest:

~~~yaml
id: company.kubernetes
version: 2.1.0
extensionApi: "3"
targets:
  - kubernetes
capabilities:
  - read-typed-ir
  - emit-artifacts
dependencies:
  - id: company.cloud-model
    version: ">=2.0 <3.0"
~~~

Project:

~~~text
project "commerce" {
    languageVersion = "2"
    extensions = [
        extension("company.kubernetes", "2.1.0")
    ]

    target "kubernetes" {
        namespace = "commerce"
    }

    service "orders-api" {
        replicas = 3
        port = 8080
    }
}
~~~

### 26.1. Discovery and Validation

The tool locates the extension by ID and verifies checksum/signature, version, and dependencies. If the extension API is incompatible, compilation halts with a diagnostic.

### 26.2. Capability Check

The host grants typed IR read access and artifact write access inside the output directory. The plugin receives neither network nor secret capabilities since the backend only generates manifests.

### 26.3. Compilation

The compiler generates IR, checks policies, and passes IR to the backend. The backend emits Kubernetes manifests conforming to the published schema.

### 26.4. Output Validation

The host validates output file count, size, schema, and target capabilities. The plugin cannot write files outside the output directory.

### 26.5. Reproducibility

The build record stores plugin ID, version, digest, compiler version, and configuration hash.

### 26.6. Failure Handling

If the plugin times out or emits invalid output, the build fails and temporary artifacts are discarded. Diagnostics report the extension, phase, and normalized error.

## 27. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Letting plugins freely alter core grammar | Ambiguity and unstable source semantics | Namespaced extension syntax or annotations |
| Exposing all compiler internals | Plugins couple to implementation details | Small, versioned public APIs |
| No unique extension IDs | Name collisions and poor traceability | Namespaced IDs and publisher identity |
| Loading plugins in arbitrary order | Output varies across machines | Dependency graph and deterministic ordering |
| Plugins silently overriding functions | Consumers get altered semantics | Conflict detection and explicit overrides |
| Not checking API versions | Plugins crash or emit bad output | Compatibility validation before loading |
| Not pinning plugin dependencies | Non-reproducible builds | Lockfiles and checksums |
| Running plugins with host privileges | Expanded attack surface | Least privilege and sandboxing |
| Missing resource budgets | Plugins can hang the compiler | Timeouts, memory, CPU, and output quotas |
| Ignoring plugin errors | Builds pass despite missing artifacts | Fail closed for required extensions |
| Retrying non-idempotent callbacks | Duplicate side effects | Retry contracts and idempotency |
| Extensions without owners | Nobody maintains or patches security | Publisher and lifecycle governance |
| Skipping compatibility matrix tests | Compiler upgrades break plugins | Conformance suites and version matrices |
| No deprecation policy | Plugin ecosystem breaks abruptly | Deprecation windows and migration guides |
| Cache missing plugin versions | Stale outputs served | Include extension digests in cache keys |

## 28. Process for Designing Controlled Extensibility

A design process can follow these steps:

1. **Identify needs:** which domain variations do extensions address?
2. **Select extension layers:** syntax, semantic, library, runtime, backend, or tooling.
3. **Keep core contracts small:** expose only genuinely needed abstractions.
4. **Define interfaces:** inputs/outputs, lifecycle, errors, concurrency, and cancellation.
5. **Define namespaces:** IDs, symbols, and conflict resolution.
6. **Define manifests:** versions, dependencies, targets, and capabilities.
7. **Establish trust boundaries:** publishers, signatures, sandboxing, and permissions.
8. **Set resource budgets:** CPU, memory, time, I/O, and outputs.
9. **Design for determinism:** ordering, cache keys, and provenance.
10. **Design compatibility:** API versions, migration, and deprecation.
11. **Build conformance tests:** positive, negative, lifecycle, and security tests.
12. **Integrate registry:** discovery, pinning, and revocation.
13. **Write documentation:** installation, configuration, capabilities, and troubleshooting.
14. **Monitor operations:** usage, failures, timeouts, and security advisories.

## 29. Criteria for a Good Extension System

A good extension system enables adding capabilities without blurring core DSL semantics. Extensions have clear interfaces and namespaces, resolve deterministically by version, execute with minimal capabilities, and adhere to resource budgets. The host can verify compatibility, detect conflicts, isolate failures, and trace outputs.

Key questions:

- Which extension points are supported and which phases can participate?
- Are core language and extension syntax boundaries clear?
- Do extensions have stable IDs, publishers, and manifests?
- Are dependencies and versions pinned?
- Do conflicts and overrides have explicit semantics?
- Are extension APIs versioned with compatibility ranges?
- Do plugins run with least privilege and proper sandboxing?
- Are CPU, memory, time, output, and external calls quota-limited?
- Are cancellation, cleanup, and failure isolation defined?
- Is output deterministic and do cache keys include extension versions?
- Are conformance tests and compatibility matrices in place?
- Are registries, signatures, revocation, and deprecation policies established?
- Can users tell which extensions influenced a build?

Controlled extensibility lets a DSL adapt to many domains and platforms while maintaining consistency. When extension points are cleanly designed, plugins are versioned and verified, capabilities are bounded, conflicts are detected, and outputs are reproducible, the ecosystem can grow independently without weakening the core language. This gives a DSL both long-term stability for users and flexibility for evolving needs.
