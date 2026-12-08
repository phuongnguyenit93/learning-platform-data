# Plugins in a DSL Ecosystem

A Domain-Specific Language (DSL) usually begins with enough syntax, types, and operations to serve a specific domain. As needs expand, users may require additional domain functions, validators, code generators, file formats, data connectors, or editor features. Embedding every capability directly into the language core makes the compiler and runtime bloated, hard to release, and hard to tailor per project.

A **plugin** is an extensible unit loaded by a *host* application through a defined contract. In a DSL ecosystem, plugins can add built-in functions, domain types, validation checks, code generation backends, data adapters, CLI commands, or language server features. The DSL core provides APIs and lifecycle management; plugins implement extensions against those APIs.

Plugins enable modular DSL evolution. The language team keeps the core stable while application teams install extensions suited to their domain. However, plugins also introduce concerns around compatibility, dependencies, security, execution privileges, and build reproducibility. Consequently, plugin design requires clear contracts, permission scopes, and lifecycle management.

## 1. What is a Plugin?

### 1.1. Concept

A plugin is a software component designed to extend another program's functionality. It does not run entirely standalone; it relies on a host that provides its environment, APIs, and loading rules.

In a DSL toolchain:

- The host can be the compiler, interpreter, runtime, IDE, or CLI.
- The plugin supplies one or more extension capabilities.
- The plugin API defines how host and plugin exchange data.
- The manifest describes identifiers, versions, dependencies, and capabilities.
- The plugin manager discovers, validates, loads, and unloads plugins.

For example, an order-rules DSL may have a core handling expressions, types, and rules. A commerce plugin adds a `Money` type, tax functions, and order validators. A SQL backend plugin adds lowering IR into SQL queries.

### 1.2. How Does a Plugin Differ from a Library?

Applications actively call libraries through APIs they invoke directly. Plugins are typically discovered and loaded by a host through an extension mechanism; the host invokes registration points or callbacks exposed by the plugin.

| Aspect | Library | Plugin |
|---|---|---|
| Who initiates calls? | Usually the application | Usually the host via extension points |
| How discovered | Dependencies or imports | Registry, manifest, or plugin config |
| Lifecycle | Follows application usage | May include initialize, activate, dispose |
| Purpose | Provide reusable APIs | Extend the host under a contract |
| Permissions | Usually inherits caller process rights | May be granted scoped capabilities by host |

A plugin can still bundle or consume libraries. The key boundary is that a plugin conforms to the host's extension mechanism.

### 1.3. Plugins vs. Configuration

Configuration tunes how an existing feature behaves—for example, setting `discountRate` max to `0.2`. A plugin introduces new functionality, such as a `calculateLoyaltyPoints` function or a new target code generator.

Do not create plugins for values that belong in configuration. When only parameters change, configuration is simpler and easier to manage.

### 1.4. Plugins vs. Forks

Forking creates a separate source-code branch of the host or DSL. Plugins extend the host via APIs without maintaining a copy of the core. Plugins are easier to upgrade than forks, though they can only extend points exposed by the host.

## 2. Role of Plugins in a DSL

### 2.1. Adding Domain Functions and Types

A general DSL core may know only numbers, strings, and booleans. Domain plugins can register:

- `Money` and `Currency`.
- `CustomerId` and `OrderStatus`.
- Functions like `calculateTax`, `canRefund`, or `estimateShipping`.
- Domain-specific operators and comparison rules.

This lets DSL authors work in business-native concepts without bloating the core language.

### 2.2. Adding Validators

Plugins can enforce domain-specific rules:

- Discount rates stay within limits.
- Workflows reach a terminal state.
- Source and destination accounts in a transfer differ.
- Required schema fields are declared.

Validators may run at compile time, model load time, or runtime depending on the data required.

### 2.3. Adding Backends or Code Generators

A DSL may ship with a default Java backend. Another backend plugin can emit SQL, bytecode, or deployment manifests. The host provides a stable IR; the plugin translates IR to the target.

### 2.4. Connecting Data Sources

Plugins can provide adapters for databases, APIs, message brokers, or data catalogs, letting DSL programs reference data through a unified abstraction.

### 2.5. Extending Editors and Language Servers

Plugins can register completion providers, hover documentation, semantic token classifications, formatters, or code actions for specific syntax or schemas.

### 2.6. Adding Tools and Integrations

CLI plugins can add check, migrate, or export commands. IDE plugins can add previews, diagrams, or deployment actions. These extensions should reuse the DSL core's models and diagnostics where appropriate.

## 3. Common Plugin Categories

| Plugin Type | Extension Capability | Example |
|---|---|---|
| Language extension | Additional functions, types, operators, or syntax | `Money` type and currency addition |
| Semantic validator | Domain rule checks | Workflow terminal-state validation |
| Runtime provider | Runtime functions or services | Payment gateway integration |
| Compiler backend | Target code or artifact generation | SQL or bytecode backend |
| Data connector | Reading and writing data | PostgreSQL adapter |
| Editor integration | Completion, hover, code actions | Schema-driven field suggestions |
| Formatter/linter | Formatting and style rules | Rule normalization |
| CLI extension | Tooling commands and workflows | Model export command |
| Deployment adapter | Packaging or deployment | Container platform adapter |
| Observability extension | Logs, traces, and metrics | Rule execution timing tracking |

One plugin may span multiple roles, provided its manifest and APIs clearly declare registered capabilities.

## 4. Host and Plugin Architecture

### 4.1. Core Components

A plugin system typically contains:

- **Host:** application managing and invoking plugins.
- **Plugin API:** contract of types and functions available to plugins.
- **Plugin implementation:** code implementing extensions.
- **Manifest:** metadata and dependency requirements.
- **Registry:** set of discovered or registered plugins.
- **Plugin manager:** checks compatibility, loads, activates, and unloads plugins.
- **Capability policy:** defines resources plugins may access.

### 4.2. Architecture Diagram

~~~mermaid
flowchart TD
    A["DSL Host"] --> B["Plugin Manager"]
    B --> C["Manifest and Dependency Resolver"]
    C --> D["Compatibility and Trust Checks"]
    D --> E["Plugin Runtime"]
    E --> F["Plugin A"]
    E --> G["Plugin B"]
    E --> H["Plugin C"]
    F --> I["Extension Registry"]
    G --> I
    H --> I
    I --> J["Compiler / Runtime / Editor Services"]
~~~

The plugin manager verifies metadata and dependencies before allowing plugins to register capabilities. The extension registry stores registered extensions for the compiler or runtime to use.

### 4.3. In-Process Plugins

Plugins run inside the same process as the host, enabling direct API calls, low overhead, and easy object-model sharing.

In exchange, plugins directly impact host memory, state, and stability. A fatal crash inside a plugin can bring down the entire process.

### 4.4. Out-of-Process Plugins

Plugins run in separate processes and communicate with the host via IPC, RPC, or message protocols.

Advantages:

- Stronger fault and resource isolation.
- Can be written in different programming languages.
- Can start and stop independently.
- Easier per-process permission restrictions.

Costs include serialization overhead, communication latency, process management, and connection error handling.

### 4.5. WebAssembly or Sandboxed Runtimes

Hosts can run plugins inside sandboxes such as WebAssembly runtimes, granting only explicitly permitted imports or capabilities.

This establishes cleaner execution boundaries than native in-process plugins, though sandboxes still require explicit memory, CPU time, and host-function access limits.

### 4.6. Choosing an Execution Model

| Model | Call Performance | Isolation | Complexity |
|---|---|---|---|
| In-process native | Typically high | Low | Managing ABI and faults in one process |
| Out-of-process | IPC overhead | Better | Protocol and process lifecycle management |
| WebAssembly sandbox | Runtime-dependent | Potentially strong | Host imports, memory, and capability plumbing |
| Declarative extension | Typically simple | Bounded by format | Less flexible extensibility |

No single model fits every plugin. Trusted, latency-sensitive plugins can run in-process; third-party plugins may require separate processes or sandboxes.

## 5. Extension Points and Plugin APIs

### 5.1. What is an Extension Point?

An extension point is a slot where the host lets plugins contribute behavior. For example:

~~~text
registerFunctionProvider(...)
registerValidator(...)
registerCodeGenerator(...)
registerDataSource(...)
registerCompletionProvider(...)
~~~

The host invokes registered implementations when needed. Extension points must define contracts for inputs, outputs, errors, lifecycle, and concurrency.

### 5.2. Keeping the API Small and Explicit

Plugin APIs should expose only necessary types and operations. Overly broad APIs couple plugins to host internals, making upgrades brittle.

Conceptual interface example:

~~~java
public interface DslPlugin {
    PluginDescriptor descriptor();
    void initialize(PluginContext context);
    void registerExtensions(ExtensionRegistry registry);
    void dispose();
}
~~~

This interface is illustrative, not a universal standard. Real hosts must define exception behavior, thread safety, timeouts, and handling of non-compliant plugins.

### 5.3. PluginContext

The host can pass a context containing:

- A managed logger.
- Plugin configuration.
- Approved registries or services.
- API version.
- Cancellation token.
- Granted capabilities.
- Permitted workspace paths.

Do not expose all host internals if a plugin needs only a few services.

### 5.4. Extension Registry

The registry collects extensions categorized by kind:

~~~text
FunctionRegistry
ValidatorRegistry
BackendRegistry
DataConnectorRegistry
EditorFeatureRegistry
~~~

Registries must detect duplicate names, conflicting signatures, and priority order. If two plugins register the same function signature, the host must apply clear rejection or resolution rules.

### 5.5. Stable APIs vs. Internal APIs

Distinguish between:

- Public plugin API: documented and backed by compatibility policies.
- Internal implementation: free to change across host versions.

Plugins must depend only on public APIs. Reaching into internal classes breaks plugins across host upgrades.

### 5.6. Prevent Arbitrary Registry Mutations

Once initialization completes, the host can freeze registries or restrict edits to defined phases so compilation and runtime results remain consistent.

## 6. Plugin Manifests and Metadata

### 6.1. Role of the Manifest

A manifest describes a plugin without executing its code. The plugin manager inspects manifests to discover, resolve dependencies, and verify compatibility prior to loading implementations.

### 6.2. Common Fields

A manifest may contain:

- Unique plugin ID.
- Display name and description.
- Plugin version.
- Required plugin API version.
- Minimum and maximum host versions.
- Entry point or artifact path.
- Dependencies and version requirements.
- Requested capabilities.
- Plugin type.
- Publisher and signature metadata.
- Default configuration.

### 6.3. Example Manifest

~~~yaml
id: com.example.dsl.commerce
name: Commerce DSL Extension
version: 2.1.0
apiVersion: 3
requires:
  host: ">= 4.0 < 5.0"
  plugins:
    - id: com.example.dsl.money
      version: "^2.0"
entrypoint: plugins/commerce-plugin.jar
capabilities:
  - dsl.functions.register
  - dsl.validators.register
~~~

This is an illustrative schema. Real systems must specify syntax, version range semantics, and unknown-field handling.

### 6.4. Plugin ID

Plugin IDs should be stable, unique, and decoupled from display names. Renaming a product should not alter its ID, as configurations and dependencies reference it.

### 6.5. Entry Point

The entry point identifies what implementation the host loads—a class, module, executable, WebAssembly binary, or service address depending on the model.

Manifests should not allow entry points to point arbitrarily outside the package if host policy requires self-contained plugins.

### 6.6. Metadata and Sensitive Data

Manifests must never store secrets like API keys or passwords. Supply confidential settings via secret stores or dedicated secure mechanisms.

## 7. Discovering, Installing, and Loading Plugins

### 7.1. Plugin Sources

Plugins can come from:

- Local plugin directories.
- Package registries.
- Internal repositories.
- Artifacts bundled with the application.
- Remote plugin services.

Sources must be explicitly declared in configuration and trust policies.

### 7.2. Discovery

The plugin manager scans configured locations for manifests, reads metadata, and builds a catalog of available plugins.

Discovery must not execute plugin implementations. Check packages, dependencies, versions, and trust policies before loading.

### 7.3. Installation

Installation typically involves:

1. Selecting a plugin and version.
2. Downloading or retrieving the artifact from an allowed source.
3. Verifying checksums or signatures if present.
4. Validating the manifest and dependencies.
5. Storing in a managed package location.
6. Recording source and installed version.

### 7.4. Loading

Loading brings the implementation into the runtime. In-process hosts use class loaders or module loaders; out-of-process hosts spawn processes or connect to services; sandboxes instantiate modules inside isolated runtimes.

### 7.5. Activation

An installed plugin need not be active immediately. Activation occurs when the host decides the plugin should participate in a specific session or workspace.

Separating installation from activation enables per-project plugin control and shrinks the active execution surface.

### 7.6. Enabling and Disabling

A plugin may be enabled in one workspace and disabled in another. Distinguish global installation state, user-level enablement, and project-level enablement.

### 7.7. Preventing Duplicate Loads

If the same plugin ID and version appear from multiple sources, apply deterministic precedence rules or report a conflict rather than loading both arbitrarily.

## 8. Plugin Lifecycle

### 8.1. Stages

A typical lifecycle:

1. Discovered: manifest located.
2. Validated: metadata and compatibility verified.
3. Resolved: dependencies satisfied.
4. Loaded: implementation loaded.
5. Initialized: plugin receives context and prepares resources.
6. Registered: extensions registered with the host.
7. Active: plugin serves requests.
8. Deactivated: plugin stops accepting new work.
9. Disposed: resources released.

Not every host uses these exact states, yet clear boundaries between validation, loading, registration, and teardown are essential.

### 8.2. Initialize

Initialization reads config, checks environment readiness, and prepares resources. Avoid heavy or irreversible business operations during initialization.

### 8.3. Register Extensions

Plugins register functions, validators, or backends during host-approved phases. The host validates signatures and detects collisions before adding extensions to registries.

### 8.4. Activate

Activation can open connection pools, load indexes, or start workers. Bound these resources and ensure clean shutdown paths.

### 8.5. Deactivate and Dispose

When shutting down a plugin, the host should:

- Stop routing new requests.
- Cancel or drain in-flight tasks per policy.
- Close connections and threads.
- Deregister extensions if safe.
- Release file handles and resources.
- Log cleanup errors if any occur.

### 8.6. Lifecycle Errors

If initialization fails, do not mark the plugin active. Record the cause, clean up partially allocated resources, and decide per policy whether independent plugins may still start.

## 9. Managing Dependencies Between Plugins

### 9.1. Declared Dependencies

A plugin may depend on other plugins:

~~~text
commerce-plugin -> money-plugin
commerce-plugin -> schema-plugin
sql-backend -> query-ir
~~~

Declare dependencies in the manifest so the plugin manager resolves them before loading.

### 9.2. Version Ranges

Plugins can specify version ranges. Hosts must enforce unambiguous versioning rules, typically semantic versioning where adopted.

### 9.3. Dependency Graph

The plugin manager builds a dependency graph to determine initialization order. If A depends on B, B must be ready before A registers dependent extensions.

### 9.4. Circular Dependencies

If A depends on B and B depends on A, the plugin manager must reject the cycle or support an explicit two-phase initialization protocol. Never let accidental load order dictate outcomes.

### 9.5. Optional Dependencies

A plugin may function with core features even without optional dependencies. Manifests and code must check capability availability before invoking optional extensions.

### 9.6. Dependency Conflicts

Two plugins may require incompatible versions of a shared library. The host can:

- Reject the conflicting plugin combination.
- Use classloader isolation.
- Run plugins in separate processes.
- Require a single mutually compatible version.

The solution depends on the runtime model and acceptable isolation cost.

### 9.7. Reproducible Dependency Resolution

Builds or workspaces should lock plugin and dependency versions so identical configurations yield identical extension sets. Never auto-upgrade to `latest` uncontrolled in production.

## 10. Registering DSL Functions via Plugins

### 10.1. Function Providers

Plugins can register callable DSL functions:

~~~java
registry.registerFunction(
    "calculateShipping",
    FunctionSignature.of(
        List.of(Type.ORDER),
        Type.MONEY
    ),
    invocation -> shippingService.calculate(
        invocation.argument(0, Order.class)
    )
);
~~~

This is an illustrative API. Real APIs must define type representations, argument extraction, context, error handling, and cancellation.

### 10.2. Signatures Must Be Declared

The compiler needs function signatures to type-check calls. If a plugin supplies only runtime execution without metadata, the compiler cannot catch type errors and completion cannot suggest accurate signatures.

### 10.3. Runtime Binding

After compilation, IR can store function IDs or symbol references. The runtime resolves those references via the registry to plugin implementations.

Avoid storing raw string names alone if names can collide or shift; symbol IDs and API versions provide firmer linkage.

### 10.4. Side-Effecting Functions

Plugins must declare whether a function reads/writes data, calls networks, reads clocks, or triggers external actions. Optimizers must not treat a function as pure without an explicit contract.

### 10.5. Call Authorization

Hosts can require specific capabilities before registering or invoking functions—e.g., an email plugin requires `Messaging.Send`, while a data plugin requires `Data.Read` scoped to configured sources.

## 11. Validator Plugins and Semantic Analysis

### 11.1. Validator Extensions

Validator plugins accept ASTs, models, or semantic contexts and evaluate rules:

~~~text
validate(rule, semanticContext) -> List<Diagnostic>
~~~

### 11.2. Validator Categories

- Syntax-level validators: enforce extra structural rules.
- Type-aware validators: inspect inferred types.
- Domain validators: check business invariants.
- Security validators: inspect permissions, data sources, or risky operations.
- Runtime validators: check live values prior to actions.

### 11.3. Unified Diagnostics

Plugins should return diagnostics matching a shared schema: code, severity, message, source span, and related information. The host routes them to CLI, IDE, or logs consistently.

### 11.4. Independent vs. Order-Dependent Validators

Some validators run independently; others need resolved symbols or types. Hosts must define phases and dependencies rather than running validators in plugin load order.

### 11.5. Prevent Arbitrary Model Mutation by Validators

Validators should read models and emit diagnostics. If a plugin needs to normalize or rewrite a model, provide a separate transformation extension point with explicit contracts, ordering, and post-transform checks.

## 12. Backend and Code Generation Plugins

### 12.1. Backend Contracts

Hosts can pass IR and target options to backends:

~~~text
CodeGenerator.generate(
    validatedIR,
    targetOptions,
    outputSink
)
~~~

Backends must specify artifact types, source mappings, diagnostics, and supported target capabilities.

### 12.2. Target Capabilities

Not all backends support all DSL features. Backend plugins can advertise:

- Supported data types.
- Supported IR nodes.
- Async support.
- Transactions or streaming.
- Target version constraints.

If IR uses an unsupported feature, the backend should emit an explicit error instead of silently skipping nodes.

### 12.3. Deterministic Output

Given identical IR, plugin versions, and target configs, backends should yield deterministic output to support caching, review, and reproducible builds.

### 12.4. Output Ownership

Backends must write only to the host-assigned output directory, never arbitrarily into source folders or unrelated project areas.

### 12.5. Source Maps

Backends should emit links from generated code back to originating DSL nodes so diagnostics and debuggers trace errors cleanly.

## 13. Connector Plugins and Data Access

### 13.1. Data Source Abstractions

A DSL can declare data sources abstractly:

~~~text
source customers: CustomerStore
source orders: OrderStore
~~~

Connector plugins supply implementations reading from concrete systems.

### 13.2. Data Contracts

Connectors must publish:

- Schemas or metadata.
- Data types.
- Query/filter capabilities.
- Transaction support.
- Pagination or streaming support.
- Authentication methods.
- Timeout and retry behaviors.
- Error mappings.

### 13.3. Lazy Connections

Connections need not open upon plugin discovery or initialization. Open connections on demand to speed startup and avoid holding idle resources.

### 13.4. Credentials

Fetch credentials through host-managed secret providers. Never embed passwords or tokens in manifests or DSL sources.

### 13.5. Consistency and Transactions

Different connectors carry different transaction semantics. DSL workflows must not assume multiple data sources share one transaction unless distributed transactions or compensation mechanisms exist.

### 13.6. Query Pushdown

Connectors can advertise support for executing filters, projections, or aggregations source-side. Query planners leverage this metadata while preserving DSL semantics.

## 14. Editor and Language Server Plugins

### 14.1. Editor Extensions

Plugins can contribute:

- Completion items for domain functions and types.
- Hover documentation.
- Semantic token classification.
- Code actions.
- Formatters.
- Snippets.
- Diagrams or previews.

### 14.2. Language Server Extensions

If the DSL uses LSP, the host can expose internal extension APIs where plugins register feature providers. Plugins need not speak LSP directly; the host translates LSP requests to plugin APIs.

### 14.3. Completions from Plugins

Plugins supply symbols and metadata. The host aggregates items across providers, filters by scope and type, and constructs `CompletionItem` responses.

### 14.4. Diagnostics from Plugins

Domain validators or plugins emit diagnostics with source spans, which the language server maps to protocol diagnostics.

### 14.5. Provider Conflicts

Two plugins may both offer formatters or completions for the same file type. The host needs precedence, merging, or explicit user configuration rules.

### 14.6. Keep Typing Responsive

Editor plugins must honor cancellation and timeouts. A sluggish provider must never freeze completion or hover responses.

## 15. Plugin Precedence and Conflicts

### 15.1. Duplicate Function Names

If two plugins register the same function name and signature, the host can:

- Reject the duplicate registration.
- Require namespaces.
- Select a provider via explicit configuration.
- Permit overloading if signatures differ and resolution rules are unambiguous.

Never silently let whichever plugin loaded last win.

### 15.2. Namespaces

Namespaces reduce naming collisions:

~~~text
commerce.calculateTax(order)
finance.calculateTax(invoice)
~~~

The DSL can support import aliases to shorten names locally.

### 15.3. Provider Priority

Some extension points permit multiple providers. Hosts may assign explicit, deterministic priority orders, though priority should not serve as a band-aid for every API conflict.

### 15.4. Overriding Built-Ins

If a plugin seeks to replace a built-in function, enforce an explicit policy: forbid it, allow namespaced overrides, or require explicit config. Silent semantic swaps break existing programs unpredictably.

### 15.5. Conflict Reports

When conflicts occur, diagnostics must cite plugin IDs, extension names, signatures, and registration sources so administrators can resolve them.

## 16. Versioning and Compatibility

### 16.1. Multiple Version Layers

Plugins involve multiple version dimensions:

- Plugin version: implementation release.
- Host version: host application release.
- Plugin API version: extension contract version.
- DSL language version: syntax and semantics version.
- IR version: intermediate representation version.
- Dependency version: required plugin or library versions.

These versions do not necessarily advance in lockstep.

### 16.2. Semantic Versioning

If the ecosystem adopts SemVer:

- MAJOR denotes incompatible changes.
- MINOR adds backward-compatible features.
- PATCH delivers backward-compatible bug fixes.

Apply concrete rules to public plugin APIs and manifests. Never treat version numbers as guarantees without compatibility policies and testing.

### 16.3. API Compatibility

Altering interfaces, method signatures, lifecycles, or semantics can break existing plugins. Hosts should:

- Preserve deprecated APIs across transition windows where feasible.
- Provide migration guides.
- Increment the API major version on breaking changes.
- Test against sample and downstream consumer plugins.

### 16.4. Language Compatibility

Plugins may target specific DSL versions. A plugin expecting new IR nodes cannot run on an older compiler without adapters or migrations.

### 16.5. Runtime Compatibility

Track which plugin versions compiled an artifact. If IR embeds plugin function IDs, the runtime needs compatible plugins to resolve those IDs.

### 16.6. Capability-Based Compatibility

Beyond version ranges, hosts can probe specific capabilities, allowing a plugin to run across multiple host versions that expose required APIs.

## 17. Packaging and Distributing Plugins

### 17.1. Packages

A plugin package can bundle:

- Manifest.
- Implementation.
- Resources and templates.
- Documentation.
- License.
- Checksums or signatures.
- Dependency metadata.

### 17.2. Package Registries

Registries host packages and metadata for discovery, installation, and updates—either public or organization-internal.

### 17.3. Package Integrity

Hosts should verify checksums or cryptographic signatures to detect tampering during distribution, anchored to trusted publishers or configured trust roots.

### 17.4. Lockfiles

Project lockfiles can pin plugin IDs, versions, sources, and checksums so developers and CI resolve identical plugin sets.

### 17.5. Reproducible Installation

Never let the plugin manager silently pull `latest` on every build. Lock or govern package versions and sources by policy.

### 17.6. Offline Installation

Restricted build or deployment environments may lack registry access. Mirror or cache plugin packages and dependencies in internal repositories per policy.

### 17.7. Uninstalling

Before uninstalling a plugin, check which plugins depend on it. Refuse removal or prompt removing dependent plugins first if missing dependencies would break the workspace.

## 18. Discovering and Managing Plugins in a Project

### 18.1. Global vs. Project-Level Plugins

Plugins can be installed globally per user or declared per project. Project-level declarations keep environments reproducible across teams.

### 18.2. Workspace Configuration

A project can declare plugins:

~~~yaml
plugins:
  - id: com.example.dsl.commerce
    version: 2.1.0
  - id: com.example.dsl.sql
    version: 1.4.2
~~~

This is a conceptual config example. Production systems must specify package sources, checksums, and dependency locking.

### 18.3. Enablement

Installed plugins do not have to be enabled everywhere. Workspaces can activate only required plugins and keep unrelated ones off to speed startup and shrink attack surface.

### 18.4. Plugin Profiles

Profiles can group plugins by role—such as authoring, database migration, or production runtime—selecting the right plugin set per environment.

### 18.5. Reject Unresolved Plugins

If a workspace references a missing or incompatible plugin, fail loudly with the plugin ID and required version. Never skip missing plugins silently, as compilation outcomes may alter.

## 19. Configuration and Secret Management

### 19.1. Plugin Configuration

Plugins may accept dedicated settings:

~~~yaml
plugins:
  com.example.dsl.sql:
    dialect: postgresql
    schema: sales
    batchSize: 500
~~~

The host must validate settings against schemas published by the plugin.

### 19.2. Defaults and Overrides

Precedence can flow from plugin defaults, project config, environment config, to runtime parameters. Clear precedence prevents load-order surprises.

### 19.3. Secret Providers

Reference credentials via keys:

~~~yaml
plugins:
  com.example.dsl.sql:
    credentialRef: secret://project/database
~~~

The host resolves secret references and passes credentials to plugins only when capabilities permit.

### 19.4. Never Log Secrets

Both plugins and hosts must mask sensitive values in exceptions, diagnostics, and telemetry. Connection errors must never dump connection strings containing passwords.

### 19.5. Configuration Changes

When settings change, define whether plugins reload in place or deactivate and reinitialize. Resources like connection pools must close cleanly.

## 20. Security and Sandboxing

### 20.1. Plugins Are Executable Code

Installing a plugin grants software permission to execute inside or alongside the host. Plugins may carry bugs, malicious logic, or compromised dependencies.

### 20.2. Least Privilege

Grant only minimal permissions required. For instance, a formatter plugin needs no database access; a schema-reader plugin needs no email-sending permission.

### 20.3. Capability-Based Security

Hosts can issue scoped objects or tokens representing explicit privileges, allowing plugins to invoke services only with matching capabilities.

### 20.4. Process Isolation

Running plugins in separate processes contains crashes and resource abuse. Still, IPC channels must authenticate peers, validate messages, and cap request sizes.

### 20.5. Sandboxing

Sandboxes can restrict:

- Filesystem access.
- Network access.
- Environment variables.
- System calls.
- Memory.
- CPU time.
- Thread or task counts.

Sandboxes must be enforced by the host runtime; merely declaring a plugin "safe" in a manifest creates no security boundary.

### 20.6. Supply Chain

Plugins pull transitive dependencies. Govern package sources, checksums, signatures, dependency trees, and update processes.

### 20.7. Plugins Running During Compilation

Compilers often run in CI with access to source trees and secrets. Compile-time plugins should not receive broad privileges simply to register a validator or backend.

### 20.8. Never Execute Plugins Just to Read Metadata

Discovery and compatibility checks must inspect static manifests before running plugin code, minimizing untrusted code execution merely from opening a project.

## 21. Reliability, Faults, and Isolation

### 21.1. Plugin Failures Should Not Crash the Host

Out-of-process hosts can detect crashed plugin processes and mark them unavailable. In-process isolation is harder; APIs must constrain exceptions and shared mutable state.

### 21.2. Timeouts

Extension points should enforce timeouts or cancellation when plugins may perform slow work. Completion and diagnostics are especially latency-sensitive.

### 21.3. Circuit Breakers

If a connector plugin repeatedly fails, the host can temporarily halt requests to conserve resources, retrying after a cooldown or health probe.

### 21.4. Retries

Retry only idempotent operations or requests carrying idempotency keys. Never automatically retry writes or payments where duplicate execution poses risk.

### 21.5. Error Boundaries

Hosts should catch plugin exceptions and convert them into structured errors citing plugin ID and operation, without exposing internal stack traces or secrets to unauthorized users.

### 21.6. Degraded Mode

For optional plugins, the host can continue with core functionality and clearly report unavailable features. For required plugins, halt dependent operations instead of returning partial results.

## 22. Plugin Observability and Diagnostics

### 22.1. Plugin Identity in Logs

Tag logs with plugin ID, version, workspace, or runtime context so incidents trace back cleanly.

### 22.2. Metrics

Track:

- Initialization and disposal durations.
- Request counts.
- Average and percentile latencies.
- Error and timeout counts.
- Restart counts.
- Memory or CPU usage where measurable.

### 22.3. Diagnostics

Plugin diagnostics should include:

- Plugin ID and version.
- Failing extension point.
- Stable error code.
- DSL source span if tied to a node.
- Remediation steps such as installing dependencies, switching versions, or adjusting capabilities.

### 22.4. Health Checks

Connector or service plugins can expose lightweight, side-effect-free health checks, keeping in mind a passing health check does not guarantee every subsequent operation succeeds.

### 22.5. Auditing

Installing, enabling, disabling, upgrading, and granting permissions to plugins can be written to audit logs in multi-user or governed environments.

## 23. Testing Plugins

### 23.1. Unit Tests

Test internal plugin logic without launching the full host, substituting external dependencies with fakes or mocks.

### 23.2. Plugin Contract Tests

Hosts can supply a test suite verifying plugin compliance with:

- Manifest schemas.
- Plugin API versions.
- Lifecycle hooks.
- Extension registration.
- Error handling.
- Cancellation and timeouts.
- Resource disposal.

### 23.3. Integration Tests

Load the plugin into a test host and exercise extensions through real APIs—e.g., compiling a rule calling a plugin-registered function.

### 23.4. Compatibility Tests

Test plugins across supported host/API versions, potentially via CI version matrices.

### 23.5. Security Tests

Verify plugins cannot access files or networks beyond granted capabilities, exceed resource quotas, or leak secrets.

### 23.6. Failure Tests

Simulate initialization failures, timeouts, crashes, malformed responses, and disposal errors; verify the host remains consistent afterward.

### 23.7. Reproducibility Tests

Verify identical lockfiles, plugin packages, and configs load identical versions and yield identical outputs.

### 23.8. Multi-Plugin Tests

Test plugin combinations to uncover name collisions, dependency cycles, provider priority bugs, and load-order sensitivity.

## 24. Example: Plugin Adding a Shipping Cost Function

Suppose the DSL core supports rules and expressions but lacks `shippingCost`. A logistics plugin provides it.

### 24.1. Manifest

~~~yaml
id: com.example.dsl.logistics
name: Logistics Functions
version: 1.3.0
apiVersion: 3
entrypoint: logistics-plugin.jar
capabilities:
  - dsl.functions.register
  - data.shipping.read
~~~

### 24.2. Function Signature

The plugin advertises:

~~~text
shippingCost(order: Order): Money
~~~

The compiler uses the signature to type-check calls and power completion.

### 24.3. Conceptual Implementation

~~~java
public final class LogisticsPlugin implements DslPlugin {
    private ShippingService shippingService;

    @Override
    public PluginDescriptor descriptor() {
        return PluginDescriptor.of(
            "com.example.dsl.logistics",
            "1.3.0"
        );
    }

    @Override
    public void initialize(PluginContext context) {
        this.shippingService =
            context.requireService(ShippingService.class);
    }

    @Override
    public void registerExtensions(ExtensionRegistry registry) {
        registry.registerFunction(
            "shippingCost",
            FunctionSignature.of(Type.ORDER, Type.MONEY),
            invocation -> shippingService.calculate(
                invocation.argument(0, Order.class)
            )
        );
    }

    @Override
    public void dispose() {
        // Close resources owned by the plugin, if any.
    }
}
~~~

This is pseudocode against a hypothetical API. Production implementations must address error handling, timeouts, cancellation, capabilities, and concurrency per host contract.

### 24.4. Usage in DSL

~~~text
rule StandardShipping {
    when order.total < 1000000 VND
    then chargeShipping(shippingCost(order))
}
~~~

### 24.5. Compile-Time vs. Runtime

At compile time, the compiler needs the `shippingCost` signature and return type. At runtime, the function registry maps the function symbol to the logistics plugin implementation.

If the plugin is absent or incompatible in the runtime deployment, the host must report an error before executing dependent rules.

### 24.6. Permissions and Errors

Grant the plugin only necessary read access to shipping data. If the shipping service times out, the runtime returns a structured error rather than assuming a shipping fee of zero.

## 25. Example: Workflow Validator Plugin

A workflow plugin can verify that every path reaches a terminal state.

### 25.1. Validator Contract

~~~text
interface ModelValidator {
    validate(model: SemanticModel): List<Diagnostic>
}
~~~

### 25.2. Validation Logic

The plugin builds a state graph, finds nodes reachable from the initial state, and checks whether a path exists to a terminal state under defined rules.

### 25.3. Diagnostic

~~~text
Code: WORKFLOW_NO_TERMINAL_PATH
Severity: Warning
Message: State REVIEW has no path to a terminal state.
Source: workflow.dsl, line 18
~~~

### 25.4. Registration and Execution

The host invokes the validator after parsing and resolving workflow references. The plugin reads the semantic model and emits diagnostics without mutating source files.

## 26. Common Pitfalls

### 26.1. Plugin APIs Coupled to Internals

If plugins rely on internal host classes or fields, host refactors break plugins. Keep public APIs small and stable.

### 26.2. Undeclared Dependencies

Plugins may pass locally due to globally installed libraries yet fail in CI. Declare and pin dependencies explicitly.

### 26.3. Loading Before Trust Checks

Inspect static manifests and validate packages prior to executing code. Discovery must not equal loading.

### 26.4. Overly Broad Privileges

A formatter plugin does not need database or network access. Scope capabilities tightly to required functions.

### 26.5. Undefined Lifecycles

Without clear initialize, activate, and dispose phases, resources leak or extensions register twice.

### 26.6. Arbitrary Conflict Resolution

Load order should not determine which plugin wins. Use namespaces, explicit policies, or conflict diagnostics.

### 26.7. Unversioned APIs

Older plugins may load into newer hosts and misbehave silently. Embed API versions and compatibility checks in manifests.

### 26.8. Treating Sandboxes as Absolute Guarantees

Sandboxes shrink risk, yet host imports, resource caps, IPC, and dependencies still require scrutiny. Never rely on a sandbox label instead of threat modeling.

### 26.9. Uncontrolled Model Mutation

Transformations need dedicated extension points, explicit ordering, and post-transform validation. Regular validators should stay read-only.

### 26.10. Skipping Multi-Plugin Tests

Two plugins may work individually yet clash on function names or library versions. Run integration tests across supported combinations.

## 27. Process for Building a Plugin System

An implementation roadmap might cover:

1. **Define extension goals:** separate extensible capabilities from core responsibilities.
2. **Design extension points:** define provider types, inputs, outputs, and error contracts.
3. **Design the public API:** keep it minimal, clear, and versioned.
4. **Define the manifest:** plugin ID, version, dependencies, entry point, and capabilities.
5. **Choose execution models:** in-process, out-of-process, sandbox, or declarative extension.
6. **Build the plugin manager:** discovery, validation, dependency resolution, loading, and lifecycle.
7. **Build registries:** extension registration and conflict detection.
8. **Establish trust policies:** package sources, signatures, checksums, and privileges.
9. **Manage configuration:** defaults, project overrides, and secret providers.
10. **Integrate compiler/runtime/editor:** wire extensions into host services.
11. **Design diagnostics and observability:** logs, metrics, health checks, and audits.
12. **Test contracts:** lifecycle, compatibility, security, faults, and integration.
13. **Package and distribute:** registries, lockfiles, and reproducible installs.
14. **Manage upgrades:** deprecation, migrations, and rollbacks.

## 28. Self-Assessment Questions

1. How do plugins differ from libraries and configuration?
2. What are the respective responsibilities of the host, plugin API, manifest, and plugin manager?
3. When should you use in-process plugins versus out-of-process plugins?
4. What is an extension point, and why does it need a stable contract?
5. What metadata belongs in a manifest?
6. How does discovery differ from loading and activation?
7. How does a dependency graph determine initialization order?
8. Why should plugin APIs be versioned independently from the DSL version?
9. What must a function-provider plugin advertise so the compiler supports type checking?
10. How does capability-based security bound plugin privileges?
11. How should a host handle two plugins registering the same extension?
12. How do lockfiles and checksums enable reproducible installation?
13. Which scenarios call for timeouts, cancellation, or circuit breakers?
14. What should plugin contract tests verify?

## Conclusion

Plugins provide a structured mechanism for extending a DSL through host-published connection points. They can contribute domain functions and types, validators, backends, data connectors, editor features, or CLI commands. A sound plugin architecture separates core from extensions, uses manifests to declare dependencies and capabilities, and governs discovery, loading, activation, and disposal through a clear lifecycle.

Plugins are also executable code capable of impacting correctness, security, and reproducibility. Hosts require versioned public APIs, deterministic dependency resolution, conflict handling, least privilege, appropriate sandboxing, timeouts, and contract testing. When these rules are clearly established, plugins enable a DSL to adapt across domains and environments without forcing every feature into the language core.
