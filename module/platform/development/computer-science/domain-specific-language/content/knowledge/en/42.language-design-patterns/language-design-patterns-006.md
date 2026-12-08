# Stable Core and Plugins Pattern for DSLs

A Domain-Specific Language (DSL) usually starts with a small core: grammar, type system, parser, compiler or interpreter, and a minimal runtime. When the DSL is used across multiple business domains, each team may need additional data types, functions, validators, backends, connectors, or dedicated tools. If every requirement goes straight into the core, the language bloats, becomes hard to test, and becomes difficult to keep compatible. If each team modifies or forks the core independently, the ecosystem fractures.

The **stable core and plugins** pattern solves this problem by keeping a small foundational core with clear contracts and controlled evolution, while providing extension points for plugins to add domain-specific capabilities. The core owns shared semantics and the execution lifecycle; plugins own specialized capabilities registered through public APIs.

The goal is not to make the core immutable. The core still needs to evolve, but changes must be deliberate and backed by a compatibility policy. Nor should plugins become a dumping ground for everything. A feature should only become a plugin when it truly is an extension with its own boundaries, dependencies, and lifecycle. Good design gives the DSL a consistent foundation while adapting to many use cases without forcing every user to carry every feature.

## 1. The Idea of Stable Core and Plugins

### 1.1. Stable Core

The stable core is the minimal set of components that define the essence of the DSL:
- Lexical grammar and parser contract.
- Basic AST or IR.
- Type system and shared semantics.
- Evaluation model.
- Diagnostic model.
- Extension API and lifecycle contract.
- Shared configuration and capability mechanisms.

The core must be small enough to understand, test, and maintain. It holds the rules that every DSL program relies on.

### 1.2. Plugin

A plugin is an extension unit discovered and loaded by the host under a contract. A plugin can add:
- Domain types and functions.
- Validators.
- Data connectors.
- Compiler backends.
- Code generators.
- Editor features.
- Runtime actions.
- Formatter or linter rules.
- CLI commands.

Plugins should not implicitly alter core semantics. If general behavior needs changing, propose a core change or provide a well-designed extension point.

### 1.3. Why Separate Them?

Separating core and plugins helps:
- Reduce mandatory dependencies.
- Allow installing capabilities on demand.
- Limit blast radius when a plugin fails.
- Support independent development and release cycles.
- Reduce conflicts across domains.
- Keep shared semantics consistent.
- Establish clear boundaries for permissions and versioning.

### 1.4. Stable Core Does Not Mean Avoiding Change at All Costs

If a core design is flawed, fix it. However, changes must be justified by broad use cases, compatibility impact, and maintenance cost. Do not add abstractions merely to avoid any change; excessive abstraction also complicates the core.

### 1.5. Plugins Are Not Forks

Forking duplicates and maintains a separate copy of the core. A plugin extends the core through public APIs. Plugins can usually upgrade more independently, though only within the extension points supported by the core.

## 2. Defining the Boundary Between Core and Plugins

### 2.1. Classification Questions

When a new feature is proposed, ask:
1. Is this feature necessary for every DSL program?
2. Does it define shared semantics or only a domain capability?
3. Does it have specialized dependencies such as a database driver or cloud SDK?
4. Can it be installed or removed without changing the meaning of existing programs?
5. Does it need its own release cadence?
6. Does it require separate permissions or resources?
7. Can multiple plugins provide the same category of capability?

### 2.2. Put It in the Core When

A feature usually belongs in the core if:
- It is foundational to parsing, type-checking, or evaluating all programs.
- It is an inseparable part of official semantics.
- It must be supported uniformly across all backends.
- It cannot be modeled cleanly through an extension API.
- It has minimal and stable dependencies.

Examples: source spans in diagnostics, the basic Boolean type, or precedence rules for core operators.

### 2.3. Put It in a Plugin When

A feature usually fits a plugin if:
- It serves only one domain or user group.
- It carries its own dependencies.
- It can be enabled or disabled independently.
- It has an independent lifecycle or release cycle.
- It can be expressed through a stable contract.
- It does not need to alter the grammar or shared semantics.

Examples: a PostgreSQL connector, tax calculation functions for a specific market, or a backend generating configuration for a particular platform.

### 2.4. The Middle Ground

Some capabilities are needed by many users yet are not mandatory semantics. You can provide official plugins maintained by the same team, or a standard package released alongside the core while preserving module boundaries.

### 2.5. Do Not Turn Every Function into a Plugin

If a small helper has no dependencies, needs no lifecycle, and is widely used, splitting it into a plugin adds unnecessary overhead. The goal is meaningful boundaries, not maximizing plugin count.

## 3. Overall Architecture

### 3.1. Host and Plugin

The host is the DSL application responsible for:
- Reading manifests.
- Checking versions and dependencies.
- Providing contexts and capabilities.
- Loading plugins.
- Managing lifecycles.
- Accepting extension registrations.
- Invoking extensions when needed.
- Collecting diagnostics and telemetry.

Plugins implement declared capabilities and adhere to contracts.

### 3.2. Architecture Diagram

~~~mermaid
flowchart TD
    A["DSL Host"] --> B["Stable Core"]
    B --> C["Parser / AST / Type System"]
    B --> D["Runtime / Diagnostics"]
    B --> E["Plugin Manager"]
    E --> F["Extension Registry"]
    F --> G["Domain Plugin"]
    F --> H["Database Plugin"]
    F --> I["Backend Plugin"]
    F --> J["Editor Plugin"]
    G --> K["Core Services"]
    H --> K
    I --> K
    J --> K
~~~

### 3.3. Dependency Direction

The core defines abstractions and contracts. Plugins depend on core contracts. The core does not import concrete plugin implementations.

~~~text
Core API <---- Plugin A
Core API <---- Plugin B
Core API <---- Plugin C
~~~

When the core needs to call a plugin, it calls through published interfaces or registries rather than depending on concrete plugin classes.

### 3.4. Plugin Manager

The plugin manager handles discovery, validation, dependency resolution, loading, activation, deactivation, and disposal. It should not contain business logic specific to individual plugins.

### 3.5. Extension Registry

The registry stores capabilities registered per extension point. It must check duplicate names, signatures, versions, priorities, and permissions.

### 3.6. Runtime Boundaries

Plugins can run in-process, out-of-process, or in a sandbox. The execution model should depend on trust level, performance, and required privileges.

## 4. Designing a Small and Stable Core

### 4.1. Core Responsibilities

The core should focus on:
- Reading and parsing source.
- Producing canonical AST/IR.
- Type checking and shared semantics.
- Managing symbols and scopes.
- Producing standard diagnostics.
- Building execution plans.
- Orchestrating extensions through APIs.
- Managing cancellation and resource budgets.

### 4.2. Avoid Domain Logic in the Core

Do not place tax rules, shipping, payments, or customer-specific schemas into the core if they are not part of shared semantics. Those belong in plugins or domain modules.

### 4.3. Public API vs. Internal API

Distinguish:
- Public extension API: documented and covered by a compatibility policy.
- Internal implementation: free to change between releases under internal processes.

Plugins should only use public APIs. If a plugin must access private classes or internal fields, the core boundary needs improvement.

### 4.4. Minimal Stable Interfaces

Interfaces should be small and purposeful. A giant interface exposing every service couples plugins deeply and breaks compatibility easily.

### 4.5. Immutable Models

ASTs, type descriptors, and execution plans can be kept immutable after compilation. Plugins receive views or contexts rather than mutating shared structures.

### 4.6. Core Compatibility

The core must version its API, IR, and lifecycle. Changes to interfaces or semantics must go through review and a migration policy.

### 4.7. Core Should Not Know Specific Plugins

If core code contains checks like `if pluginId == "vendor.database"`, that indicates inverted dependency. Use capability interfaces or provider registration instead.

## 5. Extension Points

### 5.1. What Is an Extension Point?

An extension point is a designed slot where plugins add behavior. Examples:
- `FunctionProvider`.
- `TypeProvider`.
- `Validator`.
- `CodeGenerator`.
- `DataSourceProvider`.
- `CompletionProvider`.
- `FormatterRule`.
- `RuntimeAction`.

### 5.2. Contract

Every extension point must define:
- Input and output types.
- Lifecycle.
- Thread safety.
- Error behavior.
- Timeouts and cancellation.
- Required capabilities.
- Version compatibility.
- Ordering or priority.
- Conflict rules.

### 5.3. Registration

Plugins register extensions with a host-provided registry:

~~~java
public interface DslPlugin {
    PluginDescriptor descriptor();
    void initialize(PluginContext context);
    void registerExtensions(ExtensionRegistry registry);
    void dispose();
}
~~~

This is an illustrative interface. A real API must specify exception and concurrency semantics.

### 5.4. No Arbitrary Registration

The host can restrict registration to the `initialize` or `register` phases. Once the registry is frozen, plugins must not alter extensions mid-evaluation unless the host supports controlled dynamic updates.

### 5.5. Extension Metadata

Each extension can declare:
- ID.
- Version.
- Display name.
- Signature.
- Capabilities.
- Pure vs. side-effecting nature.
- Target or language version.
- Documentation reference.

### 5.6. Versioning Extension Points

Extension points are public APIs too. Changing inputs/outputs or lifecycle requires deprecation and corresponding version compatibility rules.

## 6. Common Types of Extensions

### 6.1. Function Providers

Add DSL functions:
~~~text
commerce.calculateTax(order)
money.convert(amount, targetCurrency)
~~~

Providers publish signatures and semantics so the compiler type-checks and the runtime dispatches.

### 6.2. Type Providers

Add domain types such as `Money`, `CustomerId`, or `Address`. Type providers must define equality, serialization, operators, and constraints if supported.

### 6.3. Validators

Verify domain rules:
- Workflows have a terminal state.
- Orders contain no duplicate items.
- Required fields are declared.
- Policies have no unreachable branches.

Validators emit diagnostics conforming to the shared schema.

### 6.4. Data Connectors

Connect to databases, APIs, or message brokers. Connectors publish schemas, query capabilities, transactions, pagination, and authentication.

### 6.5. Backends

Transform IR into SQL, Java, bytecode, or another target. Backends publish capabilities and report errors if they encounter unsupported nodes.

### 6.6. Editor Extensions

Add completion, hover, code actions, formatting, or semantic tokens for domain-specific constructs.

### 6.7. CLI Extensions

Add check, export, migration, or deployment commands. Commands should share the host's configuration and diagnostic model.

### 6.8. Observability Extensions

Provide metrics, tracing, or audit adapters. Plugins must follow data minimization and never log secrets.

## 7. Ports and Adapters and Dependency Inversion

### 7.1. Ports and Adapters

Ports and adapters (also called Hexagonal Architecture) place abstractions at the core boundary. The core defines ports; plugins or adapters implement ports to connect external systems.

~~~text
          Database Plugin
                 |
                 v
       +-------------------+
       |     Core Port     |
       +-------------------+
                 |
                 v
       +-------------------+
       |   DSL Runtime     |
       +-------------------+
~~~

### 7.2. Input Ports

Input ports allow the host or application to invoke the core:
- Parse source.
- Compile model.
- Evaluate rule.
- Validate document.

### 7.3. Output Ports

Output ports allow the core to use external services:
- Data access.
- Clock.
- Logging.
- Secret provider.
- External functions.
- Artifact storage.

### 7.4. Dependency Inversion

High-level modules do not depend directly on low-level modules. Both depend on abstractions. The core does not need to know whether a concrete connector uses PostgreSQL or HTTP.

### 7.5. Adapters

Adapters translate shared contracts into concrete external system APIs. For example, a SQL adapter converts a `QueryPlan` into prepared statements and parameter bindings.

### 7.6. Avoid Premature Abstraction

Only create a port when a boundary genuinely needs swapping or multiple implementations. An interface with no second consumer and no replacement need can just add complexity.

## 8. Dependencies and Plugin Manifests

### 8.1. Manifest

A manifest describes a plugin without executing code:

~~~yaml
id: com.example.dsl.commerce
name: Commerce Extension
version: 2.1.0
apiVersion: 3
requires:
  host: ">= 4.0 < 5.0"
  plugins:
    - id: com.example.dsl.money
      version: "^2.0"
entrypoint: plugins/commerce.jar
capabilities:
  - dsl.functions.register
  - dsl.validators.register
~~~

### 8.2. Dependency Graph

Plugins can depend on other plugins. The manager constructs a dependency graph, detects cycles, and determines initialization order.

### 8.3. Optional Dependencies

A capability may work only when an optional plugin is present. Plugins must check capability availability before use instead of assuming the dependency is always installed.

### 8.4. Conflict Resolution

If two plugins require incompatible versions, the manager must reject them, isolate classloaders/processes, or apply a clear policy. Never load arbitrarily based on discovery order.

### 8.5. Lockfiles

Projects can lock plugin versions and checksums so builds and runtimes are reproducible. Never auto-resolve `latest` in production.

### 8.6. Plugin Discovery

Discovery searches configured sources for manifests. Discovery is not loading; verify signatures, compatibility, and trust policies before executing code.

## 9. Plugin Lifecycle and States

### 9.1. States

A lifecycle may include:
1. Discovered.
2. Validated.
3. Resolved.
4. Loaded.
5. Initialized.
6. Registered.
7. Active.
8. Deactivated.
9. Disposed.

### 9.2. Initialize

The host passes a `PluginContext` containing logger, config, service facades, capabilities, cancellation tokens, and API version.

### 9.3. Register

The plugin registers extensions per contract. The host checks duplicate IDs, signatures, capabilities, and priorities.

### 9.4. Activate

The plugin can open connection pools or initialize indexes. Only allocate heavy resources when the plugin is actually used.

### 9.5. Deactivate

Stop accepting new requests, drain or cancel in-flight tasks per policy, close resources, and unregister extensions if safe.

### 9.6. Dispose

Release connections, threads, file handles, and caches owned by the plugin. `dispose` should be idempotent in case the host retries after an error.

### 9.7. Lifecycle Failures

If initialization fails, the plugin must not be marked active. The host must clean up allocated resources and report a diagnostic identifying the plugin ID and failure stage.

## 10. Plugin Isolation and Security

### 10.1. In-Process

Plugins run inside the host process:
- Fast API calls.
- Easy object sharing.
- Bugs or memory corruption can crash the host.
- Plugin privileges approximate process privileges.

### 10.2. Out-of-Process

Plugins run in separate processes:
- Stronger crash and resource boundaries.
- Can use different programming languages.
- Requires IPC, serialization, and timeouts.
- Must authenticate peers and validate messages.

### 10.3. Sandboxing

WebAssembly or restricted runtimes can constrain host imports, memory, and execution time. Grant only required capabilities.

### 10.4. Least Privilege

A formatter plugin needs no database access; a validator needs no permission to send email. Grant privileges by specific capability.

### 10.5. Plugin Supply Chain

Verify package origin, checksums, signatures, dependencies, and SBOMs. Only activate plugins from trusted sources.

### 10.6. Secret Handling

Never embed secrets in manifests or plugin packages. Pass secrets via host-managed providers and only when the plugin holds explicit permission.

### 10.7. Error Boundaries

Plugin exceptions must be converted into structured errors. Never let one plugin failure bring down the entire host if isolation is possible.

## 11. Compatibility Between Core and Plugins

### 11.1. Multiple Versions

There may be:
- Product version.
- Core API version.
- DSL language version.
- IR version.
- Plugin version.
- Plugin API version.

Do not assume they advance in lockstep.

### 11.2. Compatibility Ranges

Manifests declare supported host and API versions. The plugin manager checks these before loading.

### 11.3. Semantic Compatibility

A plugin may compile against a new API yet misbehave if semantics changed. Contract tests must verify behavior, not merely method signatures.

### 11.4. Deprecation

When an extension API is scheduled for removal:
1. Mark it deprecated.
2. Provide a replacement API.
3. Publish a migration guide.
4. Warn when legacy plugins load.
5. Observe a support window.
6. Remove in a major version or per policy.

### 11.5. Core Evolution

The core should keep APIs stable within committed bounds. When breaking changes are required, provide adapters or a migration layer during the transition window.

### 11.6. Conformance Tests

The host can supply a test kit so plugins verify manifests, lifecycles, registration, cancellation, errors, and disposal.

## 12. Registry, Namespaces, and Conflicts

### 12.1. Namespaces

Namespaces avoid name collisions:
~~~text
commerce.calculateTax(order)
finance.calculateTax(invoice)
~~~

### 12.2. Stable Extension IDs

Extension IDs should be stable and independent of display names. Renaming a display label should not break dependencies or config.

### 12.3. Duplicate Registration

If two plugins register the same ID or identical function signature, the host must reject it or require explicit configuration.

### 12.4. Priorities

Some extension points like completion providers can combine multiple results. Priorities must be deterministic and reproducible.

### 12.5. Overrides

Do not let plugins silently override built-ins. If overrides are supported, require explicit capabilities, policies, and diagnostics.

### 12.6. Registry Freeze

After the registration phase, the host can freeze the registry so execution plans remain stable. Dynamic registration requires versioning and cache invalidation.

## 13. Configuration and Toggleability

### 13.1. Plugin Configuration

Each plugin has its own configuration schema:
~~~yaml
plugins:
  com.example.dsl.sql:
    dialect: postgresql
    batchSize: 500
~~~

### 13.2. Configuration Validation

The host validates configuration against the schema published by the plugin. Unknown fields can be rejected or warned on per policy.

### 13.3. Global vs. Project Scope

A plugin can be installed globally while enabled only in specific workspaces. Project configurations and lockfiles keep the plugin set reproducible.

### 13.4. Feature Flags

Feature flags can enable experimental capabilities without swapping the entire plugin package. Distinguish feature flags from security permissions; flags do not replace authorization.

### 13.5. Disable Behavior

When a plugin is disabled, the host must decide:
- Are queries depending on the plugin rejected?
- Is there a fallback?
- Do existing artifacts still run?
- Does the runtime need a restart?

Never silently ignore a required dependency.

## 14. Testing Stable Core and Plugins

### 14.1. Core Tests

Test grammar, type system, semantics, AST/IR contracts, lifecycle manager, and extension registry.

### 14.2. Plugin Contract Tests

Test:
- Manifest schema.
- API compatibility.
- Initialize/register/dispose.
- Error handling.
- Thread safety.
- Cancellation and timeouts.
- Capability enforcement.

### 14.3. Integration Tests

Load real plugins into a real host and run a DSL program using extensions. Verify compilation, runtime behavior, and diagnostics.

### 14.4. Compatibility Matrix

Test published supported combinations of host version, plugin API version, and plugin version.

### 14.5. Conflict Tests

Load two plugins registering the same name or extension point to verify conflict policies.

### 14.6. Isolation Tests

Simulate plugin crashes, timeouts, or resource exhaustion. Verify the host and other plugins behave according to policy.

### 14.7. Reproducibility Tests

Identical lockfiles must load the same plugin set and produce identical execution behavior.

### 14.8. Core Regressions

Adding plugins must not alter behavior of programs using only the core. Maintain a regression suite for core-only use cases.

## 15. Observability and Operations

### 15.1. Plugin Identity

Logs should record plugin ID, version, host version, and operation. This helps pinpoint failure sources.

### 15.2. Metrics

Track:
- Initialize/dispose duration.
- Request count.
- Latency.
- Errors and timeouts.
- Restarts.
- Memory/CPU if measurable.

### 15.3. Health Checks

Connector or service plugins can provide lightweight health checks. Health checks must not cause side effects.

### 15.4. Auditing

Record installations, enables, disables, upgrades, and capability grants. Never log secrets or sensitive raw payloads.

### 15.5. Degraded Mode

If an optional plugin fails, the host can continue with core capabilities and clearly report which parts are unavailable. If a required plugin fails, reject dependent tasks.

## 16. Example: Stable Core with a Function Plugin

### 16.1. Core Contract

The core defines a function provider interface:

~~~java
public interface DslFunction {
    FunctionSignature signature();
    Value invoke(InvocationContext context, List<Value> arguments);
}
~~~

This interface describes how to invoke a function without knowing tax or shipping logic.

### 16.2. Plugin Implementation

~~~java
public final class TaxFunctionPlugin implements DslPlugin {
    private TaxService taxService;

    @Override
    public void initialize(PluginContext context) {
        this.taxService = context.requireService(TaxService.class);
    }

    @Override
    public void registerExtensions(ExtensionRegistry registry) {
        registry.registerFunction(
            "commerce.calculateTax",
            FunctionSignature.of(Type.ORDER, Type.MONEY),
            invocation -> taxService.calculate(
                invocation.argument(0, Order.class)
            )
        );
    }

    @Override
    public void dispose() {
        // Release resources owned by the plugin.
    }
}
~~~

This code illustrates a hypothetical API. The host must control capabilities, exceptions, and cancellation.

### 16.3. DSL Usage

~~~text
rule OrderTax {
    when order.status == CONFIRMED
    then tax = commerce.calculateTax(order)
}
~~~

The compiler retrieves the signature from the registry. The runtime dispatches to the registered implementation.

### 16.4. Boundary Benefits

The core never needs to import `TaxService` or know how taxes are calculated. The plugin can upgrade independently as long as it remains compatible with the function contract.

## 17. Example: Backend Plugin

### 17.1. Backend Contract

~~~text
CodeGenerator.generate(
    validatedIR,
    targetOptions,
    outputSink
) -> GenerationResult
~~~

### 17.2. Capability Declarations

Backends publish supported IR nodes and features. If an unsupported node is encountered, it emits a diagnostic rather than skipping it.

### 17.3. Backend Registration

The host registers backends by target ID such as `sql`, `java`, or `wasm`. The CLI selects a backend from those installed and permitted.

### 17.4. IR Compatibility

Backends must declare their supported IR version range. The core should not change IR without a migration or compatibility policy.

## 18. Common Anti-Patterns

### 18.1. Fat Core

Putting every domain function and connector into the core increases dependencies, binary size, and release overhead. Extract specialized parts into plugins.

### 18.2. Leaky Abstractions

Plugins needing internal classes to work indicates an insufficient extension API or unclear boundaries. Add public contracts instead of letting plugins depend on internals.

### 18.3. Core Imports Plugin

The core importing plugin implementations creates inverted dependencies and prevents removing plugins cleanly. Use registries and interfaces owned by the core.

### 18.4. God Plugin API

A single context containing all host services gives plugins excessive privileges and couples them to many details. Split into small service facades and capabilities.

### 18.5. Unversioned Dynamic Behavior

Allowing plugins to mutate the registry mid-runtime without versioning or cache invalidation makes execution non-reproducible.

### 18.6. Silent Overrides

A plugin overwriting built-ins or another plugin based on load order causes unpredictable behavior. Conflicts must be detected and resolved explicitly.

### 18.7. Optional Dependencies Treated as Required

A plugin works on developer machines where the dependency happens to be present but fails in production. Manifests and capability checks must distinguish optional from required dependencies.

### 18.8. Missing Contract Tests

A plugin may compile yet violate lifecycle or error contracts. Use conformance test kits and compatibility matrices.

### 18.9. Splitting Plugins Too Finely

Making every helper a separate plugin bloats the dependency graph and runtime overhead. Group capabilities with shared cohesion and lifecycle.

### 18.10. Splitting Plugins Too Broadly

One plugin bundling unrelated domains becomes hard to release and permission cleanly. Split along real capabilities and ownership.

## 19. Process for Designing Stable Core and Plugins

A process may include:
1. **Define mandatory semantics:** what every DSL program needs.
2. **Establish core boundaries:** grammar, type system, AST/IR, runtime contract, and diagnostics.
3. **List extension needs:** functions, types, validators, connectors, backends, and editor features.
4. **Choose extension points:** create extension points only where use cases and contracts are clear.
5. **Define dependency direction:** plugins depend on core APIs; core does not depend on plugin implementations.
6. **Design registry and manifest:** IDs, versions, dependencies, capabilities, and entrypoints.
7. **Design lifecycle:** initialize, register, activate, deactivate, and dispose.
8. **Choose isolation model:** in-process, out-of-process, or sandbox according to trust.
9. **Define conflict policies:** namespaces, duplicate IDs, priorities, and overrides.
10. **Define compatibility:** core API, IR, plugin API, and version ranges.
11. **Build contract tests:** lifecycle, errors, cancellation, resources, and behavior.
12. **Integrate observability:** logs, metrics, audits, and health checks.
13. **Document:** plugin guide, samples, and migration policies.
14. **Release and govern:** registries, signing, lockfiles, deprecation, and support.

## 20. Self-Assessment Questions

1. What problem does the stable core and plugins pattern solve in a DSL?
2. How do you decide whether a feature belongs in the core or in a plugin?
3. Why should the core not import plugin implementations?
4. What elements must an extension point contract specify?
5. How do ports and adapters decouple the DSL runtime from external systems?
6. What are the responsibilities of the plugin manager and extension registry?
7. How do manifests and lockfiles help manage dependencies?
8. How do in-process and out-of-process plugins differ?
9. How does capability security restrict plugin permissions?
10. Why are separate versions needed for core API, IR, and plugin API?
11. What cases must conflict resolution handle?
12. What do contract tests verify beyond whether a plugin compiles?
13. How do you ensure new plugins do not alter core-only behavior?
14. Which anti-patterns make the core or plugins difficult to maintain?

## Conclusion

The stable core and plugins pattern creates a DSL foundation with shared semantics, clean extension APIs, and controlled dependency direction. The core holds the grammar, type system, AST/IR, evaluation model, diagnostics, and lifecycle contracts. Plugins add specialized capabilities through extension points, registries, and manifests without forcing the core to know concrete implementations.

A sustainable design requires small public APIs, dependency inversion, version compatibility, conflict policies, explicit lifecycles, least privilege, and contract tests. Plugins can run in-process, out-of-process, or sandboxed depending on trust levels. The core is still allowed to evolve, provided changes carry versioning and migration policies. With well-defined boundaries, a DSL can serve many domains and backends while keeping its foundation understandable, testable, and maintainable.
