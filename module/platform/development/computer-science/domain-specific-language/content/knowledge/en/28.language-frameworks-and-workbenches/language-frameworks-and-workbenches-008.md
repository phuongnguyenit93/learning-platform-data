# Framework Extensibility

## 1. What Is Framework Extensibility?

A framework provides a shared structure and set of conventions for building applications. It typically manages lifecycles, configuration, shared components, inter-module communication, and foundational services. **Framework extensibility** is the ability to add new behaviors, components, or integrations through designed extension points without modifying the core directly for every custom requirement.

In a DSL system, the framework and workbench may provide:

- Lexer, parser, and semantic analyzer.
- Editors supporting completion, hover, diagnostics, and rename.
- Code generators or runtimes.
- Registries for rules, validators, and generators.
- Plugin interfaces.
- Configuration, build, and debugging tools.
- Project, workspace, and resource managers.

An organization may want to add custom validation rules, a new code-generation backend, an import/export format, or a custom workbench panel. If the framework exposes suitable extension points, the team can implement that functionality as an independent module.

For instance, a workflow DSL might support task, condition, and transition nodes out of the box. A project wants to add an approval node. Instead of patching the core parser and runtime in project-specific ways, the framework provides APIs to register new node kinds alongside editor metadata, validators, and runtime handlers.

Sound extensibility balances multiple concerns:

- Ease of adding capabilities.
- Clear, stable API contracts.
- Interoperability among extensions.
- Dependency and version control.
- Fault isolation and permission boundaries.
- Performance and observability.
- Testability and upgradability.

Having many plugins does not automatically mean a framework has a good extension architecture. What matters is that extensions integrate predictably without compromising system stability.

## 2. Framework, Library, Plugin, and Workbench

These concepts are related, not synonymous.

### 2.1 Library

A library provides functions or data types that an application actively calls:

~~~java
String normalized = NameUtils.normalize(sourceName);
~~~

The application controls execution flow and calls the library when needed.

### 2.2 Framework

A framework typically controls the lifecycle and invokes application code at defined extension points. This is Inversion of Control (IoC): the framework orchestrates, and extensions supply behavior.

Example:

~~~text
Framework starts
    |
    v
Load configuration
    |
    v
Discover extensions
    |
    v
Create services
    |
    v
Call extension hooks
    |
    v
Run application
~~~

### 2.3 Plugin

A plugin is an add-on module discovered and loaded by the framework according to a contract. Plugins can contribute commands, validators, editor features, generators, or adapters.

Plugins typically carry metadata such as:

- Plugin ID.
- Version.
- Vendor/provider.
- Compatible API version.
- Dependencies.
- Provided capabilities.
- Required capabilities.
- Entry point or provider class.

### 2.4 Workbench

A workbench is an environment integrating development tools. For a DSL, it can include editors, project explorers, consoles, debuggers, model views, property panels, and plugin managers.

An extensible framework can allow plugins to contribute:

- Editor commands.
- Menu or toolbar actions.
- Views or panels.
- Syntax highlighting.
- Content assist.
- Outline providers.
- Debug adapters.
- Project wizards.

A single plugin can extend both language processing and the visual user experience.

## 3. Why Frameworks Need Extension Points

Framework users have diverse needs. A single DSL may serve multiple industries, development teams, and deployment environments.

Variations arise from:

- Organization-specific business rules.
- Target backends or deployment platforms.
- Data types and schemas.
- Authentication or storage systems.
- Editor tooling and development workflows.
- Security and audit regulations.
- Language or runtime versions.

If every requirement necessitated modifying framework core, deployment branches would rapidly diverge. Upgrades would force painful merges of custom changes and elevate regression risks.

Extension points establish a boundary between the stable core and replaceable or additive parts.

### 3.1 Separation of Responsibilities

Core owns invariants and foundational services. Extensions own specialized behaviors.

Example:

| Component | Responsibility |
|---|---|
| Parser core | Builds syntax structures from the grammar |
| Semantic core | Resolves names, types, and models |
| Domain validator | Enforces organization-specific policies |
| Code generator plugin | Emits code for a specific target |
| Editor plugin | Provides custom panels or commands |

### 3.2 Reducing Coupling

If core directly calls project-specific classes, core depends on implementation details. Extension points invert the dependency: core defines interfaces, and plugins implement them.

### 3.3 Reuse

A plugin can be reused across multiple projects whenever APIs and dependencies are compatible. Teams avoid copying identical logic into every application.

### 3.4 Environment-Specific Configuration

A framework can load different plugin sets for development, testing, and production. For instance, the workbench loads debugging tools while the production runtime loads only required execution extensions.

## 4. Designing Extension Points

An extension point is an official location where the framework allows external components to contribute behavior.

Every extension point must answer:

- Who is allowed to implement it?
- When does the framework invoke the extension?
- What input data structure is supplied?
- What return contract must the extension satisfy?
- May it mutate state?
- Can it execute concurrently?
- How are dependencies between extensions declared?
- How are extension errors handled?
- Does the API preserve compatibility across versions?

### 4.1 Narrow, Purpose-Built APIs

Never expose the framework's internal objects wholesale if an extension needs only a slice of data.

For example, a validator needs only the semantic model, a configuration snapshot, and a diagnostic sink:

~~~java
public interface ModelValidator {
    ValidatorDescriptor descriptor();

    void validate(
        SemanticModel model,
        ValidationContext context,
        DiagnosticReporter reporter
    );
}
~~~

This API states its purpose clearly. The validator does not need to know which editor tab is open or how the parser stores tokens internally.

### 4.2 Behavioral Contracts

An interface specifies only method signatures. The contract must also specify:

- Can methods be invoked multiple times?
- Can they run concurrently across multiple projects?
- Are inputs immutable?
- Are results cached?
- Must the extension support cancellation?
- Are timeouts enforced?
- How are exceptions handled?

### 4.3 Extension Points Are Not Arbitrary Hooks

Callbacks triggered from arbitrary spots inside core create unmanageable coupling. Extension points should have documented lifecycle positions, input/output types, and clear semantics.

### 4.4 Stable Contracts

Core should never force plugins to inspect private fields or call unsupported internal methods. Internal details change without notice, breaking plugins on upgrades.

## 5. Common Extension Point Patterns

Frameworks can provide several extension mechanisms.

| Pattern | Purpose | Example in a DSL Workbench |
|---|---|---|
| Interface implementation | Add a service implementation | Custom validator |
| Provider/registry | Register multiple implementations | Generator registry |
| Event listener | React to lifecycle or domain events | Document opened |
| Lifecycle hook | Run at a specific lifecycle phase | Project startup |
| Strategy | Swap an algorithm | Naming policy |
| Adapter | Connect external systems | Database metadata provider |
| Command contribution | Add UI actions | Generate deployment plan |
| View contribution | Add UI views | Policy inspector |
| Resource resolver | Locate external resources | Resolve imported schemas |
| Serializer/deserializer | Support additional formats | YAML importer |

Avoid forcing one pattern onto every problem. Strategy fits choosing one algorithm; events fit broadcasting to multiple observers; registries fit discovering and selecting among providers.

## 6. Plugin Contracts and Metadata

A plugin must describe itself sufficiently for the host to decide whether it can be loaded and used.

Illustrative manifest:

~~~yaml
plugin:
  id: com.example.dsl.finance
  version: 2.1.0
  apiVersion: 3
  description: Finance validation and generation

requires:
  - capability: semantic-model
    version: ">=2"

provides:
  - capability: semantic-validator
  - capability: java-generator
~~~

This is an example structure, not a universal manifest standard.

### 6.1 Plugin ID

IDs must be unique, stable, and namespaced. Never use display names as keys, since titles may be translated or renamed.

### 6.2 Plugin Version

A plugin's version tracks the implementation lifecycle. It is distinct from the extension API version and the DSL language version.

### 6.3 Capabilities

Capabilities describe functionality a plugin supplies or requires. Hosts can verify capabilities instead of coupling to concrete class names.

### 6.4 Dependencies

Plugins can depend on:

- Core APIs.
- Other plugins.
- External libraries.
- Host-provided capabilities.

Dependencies need explicit version ranges or compatibility rules.

### 6.5 Metadata Validation

Before loading a plugin, the host should verify:

- The manifest is valid.
- IDs do not collide.
- Versions are compatible.
- Dependencies are satisfied.
- Capabilities do not conflict.
- Entry points exist.
- Signatures or distribution sources are trusted if required by policy.

## 7. Plugin Discovery and Registration

Frameworks must locate usable plugins and register them in a registry.

### 7.1 Explicit Registration

The application registers extensions directly:

~~~java
registry.register(new FinanceValidator());
registry.register(new JavaGenerator());
~~~

This is straightforward and suits applications with a fixed extension set, though the host must know plugin classes at compile or configuration time.

### 7.2 Java Service Provider Interface (SPI)

Java `ServiceLoader` discovers implementations via provider metadata.

Interface:

~~~java
public interface GeneratorProvider {
    CodeGenerator create();
}
~~~

Provider:

~~~java
public final class JavaGeneratorProvider
        implements GeneratorProvider {

    @Override
    public CodeGenerator create() {
        return new JavaCodeGenerator();
    }
}
~~~

Host:

~~~java
ServiceLoader.load(GeneratorProvider.class)
    .stream()
    .map(ServiceLoader.Provider::get)
    .map(GeneratorProvider::create)
    .forEach(generatorRegistry::register);
~~~

Providers must be declared according to `ServiceLoader` conventions for the classpath or module path. Manage class loaders and dependencies carefully to avoid loading wrong versions.

### 7.3 Plugin Directories

A workbench can scan a plugin directory where each plugin ships its manifest and artifacts. The host validates files, reads metadata, and checks dependencies before loading classes.

Never execute plugin code simply upon detecting a file. Discovery and activation must remain distinct phases.

### 7.4 Explicit Allowlists

In controlled environments, the host can load only plugins on an administrator-approved allowlist. This reduces exposure to untrusted code.

## 8. Extension Lifecycles

Extensions need clear lifecycles to initialize and release resources reliably.

Conceptual lifecycle:

~~~text
DISCOVERED
    |
    v
VALIDATED
    |
    v
LOADED
    |
    v
INITIALIZED
    |
    v
ACTIVE
    |
    v
STOPPING
    |
    v
DISPOSED
~~~

### 8.1 Discovery

The host locates plugins and reads manifests. At this point, plugin code does not execute.

### 8.2 Validation

The host verifies API versions, dependencies, capabilities, and security policies.

### 8.3 Loading

The host loads classes or starts plugin processes according to the deployment model.

### 8.4 Initialization

The plugin receives its provisioned context and registers contributions. Do not let plugins access services that are not ready yet.

### 8.5 Activation

The plugin begins receiving requests, events, or commands per lifecycle rules.

### 8.6 Shutdown

The host stops dispatching new work, waits for or cancels in-flight tasks, and releases listeners, threads, streams, and resources.

### 8.7 Failure

If a plugin fails during initialization, the host marks it failed and keeps running if the plugin is optional.

## 9. Dependency Injection and Service Registries

Plugins commonly need host services such as loggers, project models, resource resolvers, or configuration services.

### 9.1 Dependency Injection

Dependency injection (DI) supplies dependencies from outside rather than letting plugins locate or instantiate services themselves.

Example:

~~~java
public final class FinanceValidator implements ModelValidator {
    private final CurrencyCatalog currencies;

    public FinanceValidator(CurrencyCatalog currencies) {
        this.currencies = currencies;
    }

    // validate(...)
}
~~~

The host instantiates the validator and injects the matching `CurrencyCatalog`.

### 9.2 Constructor Injection

Constructor injection makes dependencies explicit, eases unit testing, and ensures objects cannot run missing required services.

### 9.3 Service Registries

A service registry can expose scoped capabilities:

~~~java
interface ExtensionContext {
    Logger logger();
    ProjectModel project();
    Configuration configuration();
    ResourceResolver resources();
    CancellationToken cancellation();
}
~~~

Contexts should be narrow with controlled access. Never hand the entire application container to a plugin that needs only a few services.

### 9.4 Dependency Scopes

Dependencies may exist at:

- Application scope.
- Workspace scope.
- Project scope.
- Document scope.
- Request scope.

A parser service can be shared globally, whereas a document snapshot must bind to a specific version. Wrong scopes produce stale reads or unsafe shared mutable state.

### 9.5 Dependency Cycles

If plugin A requires B and B requires A, initialization may fail. The dependency graph must detect cycles and report clear errors rather than constructing half-initialized objects that fail later.

## 10. Extension Configuration

Plugins often accept custom settings, yet should not read arbitrary configuration sources ad hoc.

Example:

~~~yaml
extensions:
  finance-validator:
    enabled: true
    severity: error
    maximumDiscountPercent: 30

  java-generator:
    enabled: true
    packagePrefix: com.example.generated
~~~

### 10.1 Configuration Schemas

Each plugin should document:

- Supported keys.
- Data types.
- Default values.
- Valid value ranges.
- Required keys.
- Deprecated keys.
- Applicable scopes.

### 10.2 Invalid Configuration

The host should validate settings before activating plugins. If `maximumDiscountPercent` is an unparseable string, emit an error pointing to the exact key and config source.

### 10.3 Override Precedence

A framework may layer defaults, application configs, workspace settings, project settings, and CLI flags. Override precedence must be documented and consistent.

### 10.4 Secrets

Passwords, tokens, and private keys should not live in plain-text config files when secret stores are available. Plugins should receive only needed secrets and never log them.

### 10.5 Configuration Reloads

When settings change, the host can:

- Update running plugins if supported by the API.
- Instantiate a replacement instance.
- Require a workspace restart.

Reloads must handle active tasks and clean up the previous instance's resources.

## 11. Composition and Extension Ordering

Multiple plugins may contribute implementations for the same feature kind. The framework must define how they compose.

Multiple validators example:

~~~text
Semantic model
    |
    +--> Core validator
    +--> Finance validator
    +--> Security validator
    +--> Governance validator
    |
    v
Diagnostic collector
~~~

### 11.1 Independent Composition

If validators only inspect the model and emit diagnostics, they can run independently—even in parallel if permitted by contract.

### 11.2 Ordered Composition

Some extensions require explicit ordering:

~~~text
Resolve imports
    -> Build domain model
    -> Run finance rules
    -> Run reporting rules
~~~

Declare order via dependencies or phases rather than relying on accidental class discovery order.

### 11.3 Priority

Priorities help order commands or select providers. Define deterministic tie-breakers and explicit handling when two extensions declare equal priority.

### 11.4 Conflicts

Two plugins might register the same command ID, target generator, or UI slot. The host should reject conflicts or require explicit configuration rather than silently letting the last-loaded plugin win.

### 11.5 Decorators and Chains

An extension may wrap another service to add logging, caching, or validation. Chains must prevent cycles, define ordering, and preserve input/output contracts.

## 12. Extensions for Compilers and DSL Runtimes

In DSL frameworks, extensions frequently hook into the language pipeline.

### 12.1 Custom Validators

Plugins inspect the semantic model and emit diagnostics enforcing custom policies.

### 12.2 Code Generators

Generator plugins lower an IR into targets such as Java, TypeScript, SQL, or workflow runtimes.

Example interface:

~~~java
public interface CodeGenerator {
    GeneratorDescriptor descriptor();

    GeneratedArtifact generate(
        IntermediateModel model,
        GenerationContext context
    );
}
~~~

### 12.3 Importers and Exporters

Plugins can import data from JSON, YAML, or XML, or export semantic models to external formats.

### 12.4 Custom Type Providers

Modules can introduce domain types like `Money`, `Duration`, or `CustomerId`. Type providers register parsing rules, validation checks, and target representations.

### 12.5 Runtime Adapters

DSLs often express abstract actions. Adapter plugins bridge those actions to databases, message brokers, or external APIs.

### 12.6 Grammar Extensions

Extending grammars is harder than extending validators because it risks syntactic conflicts and can break existing programs.

If grammar extensions are permitted, the framework needs:

- Grammar namespaces or modules.
- Precedence and conflict rules.
- Grammar versioning.
- Ambiguity detection.
- Migration paths.
- Restrictions on which extensions may alter core syntax.

Never allow arbitrary plugins to inject tokens and productions into the core grammar unchecked.

## 13. Extensions for Editors and Workbenches

Workbenches let plugins contribute UI features.

### 13.1 Commands

Plugins register commands with stable IDs, titles, descriptions, and handlers. Commands can surface in command palettes, menus, or keybindings.

### 13.2 Views and Panels

Examples:

- Policy inspector.
- Schema explorer.
- Generated code preview.
- Dependency graph.
- Runtime event viewer.

Views should use workbench layout and lifecycle APIs rather than manipulating private UI state directly.

### 13.3 Editor Contributions

Plugins can provide:

- Syntax highlighting.
- Completion providers.
- Hover providers.
- Code actions.
- Outline providers.
- Formatters.
- Debug configurations.

If multiple plugins supply completion items, the host must define merging, ranking, and timeouts.

### 13.4 Context Menus and Toolbars

Contributions must declare target contexts or visibility conditions. Avoid adding every command to every menu, which clutters the UI.

### 13.5 UI Thread Discipline

Plugins must not run heavy computations on the UI thread. Offload heavy work to background threads and marshal results back via workbench APIs.

### 13.6 Accessibility

New views and commands must support keyboard navigation, focus order, accessible labels, and states. Extension APIs should offer accessible components and patterns.

## 14. Event Systems and Lifecycle Hooks

Frameworks can emit events on state transitions:

- Workspace opened.
- Project imported.
- Document saved.
- Build started.
- Build completed.
- Configuration changed.
- Language server initialized.

Plugins register listeners to react.

### 14.1 Event Listeners

~~~java
interface WorkspaceListener {
    void projectOpened(ProjectEvent event);
    void projectClosed(ProjectEvent event);
}
~~~

The host must manage listener registration and unsubscription.

### 14.2 Event Payloads

Events should carry snapshots or immutable data. Passing references to mutable objects lets listeners observe inconsistent state over time.

### 14.3 Synchronous vs. Asynchronous Events

Synchronous listeners run on the emitter's thread, risking delays or errors for the caller. Asynchronous events decouple timing, though they can alter ordering and completion semantics.

Contracts must clarify:

- May listeners block?
- Is event ordering guaranteed?
- How are exceptions handled?
- Are retries performed?
- Can events be dropped during shutdown?

### 14.4 Unsubscription

Plugins must unsubscribe listeners upon disposal. Otherwise, the host retains references to disposed plugins, leaking memory or invoking inactive code.

## 15. Dependencies and Version Compatibility

Extension APIs are contracts between core and plugins. When APIs change, older plugins may lose compatibility.

### 15.1 Version Dimensions

Distinguish:

- Framework version.
- Extension API version.
- Plugin version.
- DSL language version.
- Semantic model version.
- Runtime version.
- Workbench API version.

A plugin can be compatible with framework core yet incompatible with a newer workbench API or schema.

### 15.2 Semantic Versioning

When using semantic versioning:

- MAJOR: incompatible API changes.
- MINOR: backward-compatible feature additions.
- PATCH: bug fixes not altering public contracts.

SemVer works only when the project explicitly defines what constitutes the public API.

### 15.3 Version Ranges

Plugin manifests can declare:

~~~text
requires framework-api >= 3.2 and < 4.0
~~~

The host checks versions prior to activation. On mismatch, error messages must identify the plugin, actual version, and required range.

### 15.4 Capability Negotiation

Version numbers alone are not always enough. Hosts can advertise granular capabilities:

- `semantic-model-v2`.
- `cancellation-support`.
- `workspace-edit-v2`.
- `streaming-generator`.

Plugins declare required capabilities and the host verifies them before execution.

### 15.5 Deprecation

When retiring an old API:

1. Mark it deprecated.
2. Provide a replacement API.
3. State the planned removal timeline.
4. Maintain a transition period.
5. Publish a migration guide.
6. Emit warnings for plugins still calling the old API.

### 15.6 Binary Compatibility

In Java, changing constructors, method signatures, visibility, or class hierarchies can break precompiled plugins. Source compatibility is insufficient; verify binary compatibility and dependency graphs.

## 16. Plugin Isolation and Fault Management

A failing plugin should not crash the entire workbench unless that plugin is an essential core dependency.

### 16.1 Initialization Errors

If a plugin throws during initialization:

- Mark the plugin `FAILED`.
- Log its ID and version.
- Display an actionable diagnostic.
- Ignore contributions from that plugin.
- Keep independent plugins operating.

### 16.2 Request-Handling Errors

The host must wrap extension calls in exception boundaries. Never let arbitrary extension exceptions escape across LSP protocols or UI event loops.

### 16.3 Timeouts

Slow plugins degrade responsiveness for others. Enforce timeouts or cancellation tokens, especially for interactive requests.

### 16.4 Circuit Breakers

If an extension repeatedly fails calling external services, the host can temporarily trip a circuit breaker into a degraded state. Circuit breakers need explicit reset policies and clear status visibility.

### 16.5 ClassLoader Isolation

On the JVM, separate class loaders isolate dependencies and namespaces. However, class loaders are not complete security sandboxes; code in the same process still shares process-level privileges.

### 16.6 Process Isolation

Untrusted plugins can run in separate processes communicating via RPC. Hosts can enforce permissions, timeouts, and resource limits at the OS process or container boundary.

## 17. Extension Security and Permissions

Plugins are typically executable code. Installing a plugin introduces foreign code into the working environment.

Principles:

- Load plugins only from trusted sources.
- Verify signatures or checksums when required by policy.
- Inspect dependencies and distribution channels.
- Apply least-privilege permissions.
- Restrict filesystem, network, and process access.
- Exclude unnecessary secrets from extension contexts.
- Record plugin IDs/versions in audit logs.
- Support disabling or uninstalling plugins cleanly.

### 17.1 Capability-Based Access

Instead of granting blanket trust, hosts issue explicit capabilities:

~~~text
Plugin A:
  read-project-model
  publish-diagnostics

Plugin B:
  read-schema-cache
  generate-artifacts
~~~

Plugins receive only permissions required for their declared functions.

### 17.2 Trust Boundaries

In-process extensions run with broad access. Never treat Java interfaces as security boundaries. For untrusted plugins, enforce true sandboxing or process isolation.

### 17.3 Supply Chain

Plugins pull transitive dependencies. Managing dependency versions, artifact provenance, checksums, and vulnerability tracking is part of framework security.

### 17.4 Secret Handling

Never write tokens, passwords, or credentials to logs or diagnostics. Plugins should obtain secrets via governed secret providers or scoped handles.

## 18. Performance and Resource Management

Extensions expand framework capabilities while adding initialization and execution overhead.

### 18.1 Lazy Loading

Load plugins only when their capabilities are invoked. This cuts startup latency and memory usage for rarely used plugins.

### 18.2 Caching

Plugins can cache results, provided cache keys include:

- Input version.
- Plugin version.
- Configuration version.
- DSL/model version.
- Dependency data.

Omitting any factor causes stale cache hits.

### 18.3 Incremental Processing

In editors, plugins should process only changed regions when possible instead of scanning the entire workspace on every keystroke.

### 18.4 Thread Safety

If a single plugin instance handles multiple projects concurrently, internal state must be thread-safe, or the host must instantiate plugins per appropriate scope.

### 18.5 Resource Quotas

Hosts can cap:

- Worker thread counts.
- Execution duration.
- Memory consumption.
- Diagnostic counts.
- Artifact sizes.
- External service request rates.

### 18.6 Backpressure

If an extension produces items faster than consumers process them, queues can grow unboundedly. Bound queues or apply backpressure to producers.

## 19. Extensions and Determinism

Framework outputs must never depend arbitrarily on plugin load order or collection iteration order.

### 19.1 Deterministic Discovery

When multiple plugins of the same kind are found, sort them deterministically or order by declared priority.

### 19.2 Deterministic Output

Generator plugins should produce identical outputs given identical inputs and configurations. Avoid timestamps, random values, or nondeterministic iteration orders unless required by semantics.

### 19.3 Versioned Configuration

Outputs also depend on settings. Record configuration profile versions or hashes for reproducibility.

### 19.4 Avoid Silent Overrides

If two plugins supply the same single-provider capability, make provider selection explicit and observable rather than letting one silently overwrite the other.

## 20. Testing Extensions

Extensions must be tested both in isolation and inside a realistic host environment.

### 20.1 Unit Tests

Test plugin logic with mocked dependencies:

- Valid inputs.
- Invalid inputs.
- Boundary configurations.
- Service failures.
- Cancellation.
- Deterministic outputs.

### 20.2 Contract Tests

Contract tests verify the plugin obeys extension APIs:

- Valid descriptor.
- Accurate capability declarations.
- Does not mutate immutable inputs.
- Emits schema-compliant diagnostics.
- Supports required lifecycle hooks.
- Respects cancellation.

### 20.3 Integration Tests

Run the plugin inside a real or test host:

1. Discover.
2. Validate manifest.
3. Resolve dependencies.
4. Load and initialize.
5. Register contributions.
6. Execute a request.
7. Dispose the plugin.

### 20.4 Compatibility Tests

Run precompiled plugins against supported API versions. Verify binary compatibility when distributing plugin JARs.

### 20.5 Failure Isolation Tests

Create plugins that intentionally throw exceptions, time out, or leak handles. Verify the host isolates failures and unaffected plugins continue working.

### 20.6 Security Tests

Verify file, network, secret, class-loading, and resource-quota enforcement against the system's threat model.

### 20.7 UI Tests

For workbench contributions, test:

- Commands appear in the right contexts.
- Views open and dispose cleanly.
- The UI thread is never blocked.
- Keyboard navigation works.
- Behavior when the plugin is disabled.

## 21. Managing Plugins in the Workbench

Workbenches typically provide a UI for managing extensions.

Features can include:

- List of installed plugins.
- Vendors and versions.
- Provided capabilities.
- Dependencies and compatibility status.
- Enable/disable toggles.
- Updates.
- Uninstallation.
- Viewing logs or initialization errors.
- Inspecting requested permissions.

### 21.1 Plugin States

Displayed states might include:

| State | Meaning |
|---|---|
| Available | Discovered but not yet loaded |
| Enabled | Configured to be active |
| Active | Currently running |
| Disabled | Turned off by configuration |
| Incompatible | Incompatible API or dependency |
| Failed | Failed to load or initialize |
| Stopping | Currently shutting down |

These states represent an illustrative UI model.

### 21.2 Enabling and Disabling

Disabling a plugin must stop dispatching new work, cancel or wait for running tasks, detach listeners, and release resources. Never merely hide UI contributions while background services keep running.

### 21.3 Updating

Updating a plugin may require restarting the workbench if class loaders or dependencies are already loaded. Communicate clearly when updates take effect.

### 21.4 Uninstalling

Before removing a plugin, verify whether other plugins depend on it. If so, warn the user or uninstall dependents in a controlled operation.

## 22. Framework Migration and Upgrades

Frameworks need upgrade strategies so plugins do not break unexpectedly.

### 22.1 Public API Surface

Expose only interfaces and classes intended for extensions. Internal packages must not be treated as stable APIs.

### 22.2 Compatibility Adapters

When newer APIs change structures, the host can provide adapters for older plugins during a transition window.

### 22.3 Migration Tools

Tools can help by:

- Locating deprecated APIs.
- Rewriting package or method names.
- Updating manifest versions.
- Migrating old configurations to new schemas.
- Checking dependencies.

### 22.4 Do Not Support Every Legacy API Indefinitely

Maintaining compatibility carries ongoing cost. Frameworks should publish clear support windows and removal policies so plugin authors can plan ahead.

### 22.5 Capability-Based Migration

If a plugin relies only on unchanged capabilities, the host can keep supporting it across multiple minor releases. Capability negotiation reduces coupling to a single version number.

## 23. End-to-End Example: Extending a DSL Workbench with an Approval Plugin

Suppose a framework provides a workflow DSL:

~~~text
workflow "Purchase"
  start Request
  task Validate
  task Pay
  end Completed
~~~

An organization wants to add an `Approval` node and a view tracking approvers.

### 23.1 Extension Points Used

- Grammar or model extension to recognize `Approval` nodes.
- Semantic validator to verify approvers.
- Editor contribution to display properties.
- Runtime adapter to dispatch approval requests.
- View contribution to monitor status.

### 23.2 Model Contribution

The plugin contributes the node kind:

~~~java
public interface WorkflowNodeProvider {
    String nodeKind();

    NodeDescriptor descriptor();
}
~~~

The descriptor specifies labels, properties, icons, or editor metadata per framework APIs.

### 23.3 Validator

~~~java
public final class ApprovalValidator implements ModelValidator {
    @Override
    public ValidatorDescriptor descriptor() {
        return new ValidatorDescriptor(
            "company.approval-owner",
            "Approval owner required"
        );
    }

    @Override
    public void validate(
        SemanticModel model,
        ValidationContext context,
        DiagnosticReporter reporter
    ) {
        for (ApprovalNode node : model.nodesOfType(ApprovalNode.class)) {
            if (node.approver().isEmpty()) {
                reporter.error(
                    "Approval node must define an approver.",
                    node.sourceRange()
                );
            }
        }
    }
}
~~~

This API is illustrative. In real frameworks, node types may be registered via model factories or extension schemas rather than direct classes.

### 23.4 View Contribution

The plugin registers an Approval Monitor view. The view reads state from host-provided services rather than connecting to databases with its own credentials unless explicitly required.

### 23.5 Lifecycle

When the workbench opens a project:

1. Host validates the plugin manifest.
2. Resolves dependencies on the workflow model API.
3. Initializes the plugin.
4. Registers the node provider, validator, and view.
5. On project close, unsubscribes listeners and releases resources.

### 23.6 Fault Handling

If Approval Monitor fails to initialize, the validator and node provider can still operate if registered as independent contributions. The host shows the view in an error state and logs the cause.

This example demonstrates how a single plugin can extend multiple workbench layers while routing every contribution through explicit extension points and lifecycles.

## 24. Common Mistakes

### Exposing Too Many Internal APIs

Plugins couple to internal details, making core changes painful.

**Fix:** Expose narrow, purpose-built APIs with documented contracts.

### Extension Points Without Lifecycles

Plugins register listeners or threads without knowing when to stop them.

**Fix:** Define `initialize`, `activate`, `deactivate`, and `dispose` phases.

### Loading Plugins Before Checking Dependencies

Plugins crash due to missing services or mismatched API versions.

**Fix:** Validate manifests and resolve dependencies prior to activation.

### Nondeterministic Discovery Order

Results vary across runs.

**Fix:** Declare priorities/dependencies and enforce deterministic tie-breakers.

### Granting Overly Broad Plugin Permissions

Plugins can read secrets or alter unrelated files.

**Fix:** Enforce capability-based access and process isolation where needed.

### Treating ClassLoaders as Sandboxes

Class loaders only isolate namespaces and dependencies, not OS privileges.

**Fix:** Use process or container isolation for untrusted code.

### Missing Fault Isolation

One throwing plugin crashes the event loop or request handler.

**Fix:** Add error boundaries and manage `FAILED` states.

### Lacking Compatibility Policies

API changes break older plugins without warning.

**Fix:** Use versioning, capability negotiation, deprecation, and migration guides.

### Blocking the UI Thread

The workbench freezes while a plugin analyzes large projects.

**Fix:** Use background executors, cancellation, and UI-safe update APIs.

### Not Cleaning Up Contributions on Disable

Listeners, commands, and views retain references to disabled plugins.

**Fix:** Centralize subscription tracking and disposal.

## 25. Workflow for Designing an Extensible Framework

When building an extensible framework or workbench:

1. **Identify variations:** list what varies across projects, organizations, or targets.
2. **Keep invariants in core:** rules that must always hold stay in core.
3. **Select extension points:** interfaces, providers, events, strategies, adapters, or UI contributions.
4. **Design contracts:** inputs, outputs, lifecycles, concurrency, cancellation, and error handling.
5. **Define capabilities:** plugin IDs, API versions, and dependencies.
6. **Build discovery and registries:** find, validate, and register extensions deterministically.
7. **Manage lifecycles:** load, initialize, activate, stop, and dispose.
8. **Provide minimal contexts:** dependency injection and capability-scoped access.
9. **Define composition:** ordering, priorities, and conflict resolution.
10. **Protect the host:** timeouts, cancellation, resource limits, and fault isolation.
11. **Manage compatibility:** semantic versioning, capability negotiation, and migrations.
12. **Integrate with the workbench:** commands, views, editor contributions, and accessibility.
13. **Test thoroughly:** unit, contract, integration, compatibility, security, and failure-isolation tests.
14. **Observe:** logs, metrics, and plugin statuses in the UI.

Start with only the extension points genuinely needed. You do not need to make every class pluggable; over-extensibility complicates APIs and makes the system harder to understand.

## 26. Self-Check Questions

1. How does framework extensibility differ from modifying core directly?
2. Distinguish libraries, frameworks, plugins, and workbenches.
3. What must an extension point contract specify?
4. When should you use interfaces, strategies, event listeners, or adapters?
5. What metadata does a plugin manifest typically contain?
6. How do discovery, validation, loading, and activation differ?
7. How does dependency injection improve plugin testability?
8. Why must dependency cycles be detected prior to activation?
9. By what rules can a framework compose multiple validators or generators?
10. How do compiler extensions differ from workbench UI extensions?
11. Why is a class loader not a complete security sandbox?
12. How does capability-based access restrict plugin privileges?
13. How do semantic versioning and capability negotiation support compatibility?
14. What contributions must be released when disabling a plugin?
15. What tests verify that a faulty plugin cannot crash the host?
16. Why must plugin load order be deterministic?
17. How should plugins handle cancellation and long-running tasks?
18. When should process isolation be used for plugins?

Framework extensibility enables a DSL platform to serve diverse requirements while keeping its core stable. When extension points, contracts, lifecycles, dependencies, permissions, and compatibility are cleanly designed, plugins can enrich both compilers and workbenches without making the platform unpredictable or hard to upgrade.
