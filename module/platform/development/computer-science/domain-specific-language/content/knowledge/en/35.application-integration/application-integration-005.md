# Plugins and Extensions

In an application integration architecture, a system often needs to extend its functionality without directly modifying its core for every new requirement. For instance, a DSL application may need to add a code generator for a new language, a database connector, a validator type, an IDE command, an import/export format, or a deployment handler. **Plugins** and **extensions** are two common mechanisms for adding such capabilities through pre-designed extension points.

A plugin is typically a software unit that can be installed, discovered, loaded, configured, and managed as an independent component. An extension is a concrete implementation that contributes a capability to an extension point published by the application or another plugin. On some platforms, the two terms are used almost synonymously; in clean architectures, a plugin is the unit of packaging and distribution, while an extension is a contribution registered inside that unit.

For a DSL, plugins can add syntax, data types, built-in functions, validators, generators, runtime adapters, commands, editor integrations, or deployment targets. Extension points define the contract that contributed components must follow. Good design keeps the core stable, allows extensions to evolve independently, and lets the system retain control over compatibility, load order, permissions, and lifecycle.

## 1. What Are Plugins and Extensions?

A plugin is a package of functionality that can be integrated into an application through a defined mechanism. It can contain executable code, metadata, resources, configuration, schemas, UI contributions, and required dependencies.

An extension is a component implementing a specific extension point. For example, the application publishes the `CompilerBackend` extension point. The `JavaBackend` plugin provides an extension implementing that interface; the `KotlinBackend` plugin provides another.

Architecture example:

~~~mermaid
flowchart TD
    A[Host application] --> B[Plugin manager]
    B --> C[Plugin registry]
    C --> D[Plugin: Java backend]
    C --> E[Plugin: Database connector]
    C --> F[Plugin: IDE tools]
    D --> G[CompilerBackend extension]
    E --> H[DataSourceProvider extension]
    F --> I[EditorCommand extension]
    G --> J[DSL compiler]
    H --> K[Application runtime]
    I --> L[Workbench UI]
~~~

In this model:

- The host application is the core application responsible for lifecycle management.
- The plugin manager discovers, validates, and loads plugins.
- The plugin registry stores metadata and registered extensions.
- An extension point is a contract published by the host.
- An extension implementation provides concrete behavior.
- Consumers invoke extensions through the defined API.

One plugin can contribute to multiple extension points. For example, a workflow DSL plugin might add a generator, a validator, and a workbench command.

## 2. Why Use a Plugin Architecture?

If every feature is written directly inside the core, conditional branches and dependencies grow with every integration. A new connector could force edits across many classes, raising regression risk and tying the application's release schedule to every integration's release cycle.

A plugin architecture offers several benefits:

- **Extensibility:** add features through public contracts.
- **Separation:** optional capabilities do not need to live in the core package.
- **Independent distribution:** plugins can release on their own cadence when compatibility permits.
- **Customization:** each deployment can install a different set of plugins.
- **Reusability:** multiple host applications can share the same plugin API.
- **Experimentation:** test new plugins in isolated environments before broad release.
- **Governance:** enable, disable, upgrade, or uninstall plugins according to policy.

Plugins also introduce complexity: dependency resolution, version compatibility, class loading, security, initialization ordering, and error handling. Do not create extension points for every internal detail. Only open extension points where real demand exists and a stable contract can be defined.

## 3. Distinguishing Core, Plugin, Extension Point, and Extension

Four concepts must be distinguished:

| Component | Responsibility | Example |
|---|---|---|
| Core/host | Manages application and provides foundational APIs | DSL runtime, plugin manager |
| Plugin | Unit of packaging and distributing functionality | PostgreSQL support plugin |
| Extension point | Contract exposed by the host for extension | DatabaseDialectProvider |
| Extension | Concrete implementation of the contract | PostgreSQLDialect |

Conceptual Java example:

~~~java
public interface DatabaseDialectProvider {
    String id();
    boolean supports(String databaseProduct);
    SqlDialect createDialect(DatabaseMetadata metadata);
}
~~~

A plugin implementing the extension:

~~~java
public final class PostgresDialectProvider
        implements DatabaseDialectProvider {

    @Override
    public String id() {
        return "postgres";
    }

    @Override
    public boolean supports(String databaseProduct) {
        return databaseProduct.equalsIgnoreCase("PostgreSQL");
    }

    @Override
    public SqlDialect createDialect(DatabaseMetadata metadata) {
        return new PostgresDialect(metadata);
    }
}
~~~

The host calls the interface rather than depending directly on `PostgresDialectProvider`. As a result, another plugin can provide a new dialect without altering selection logic in the core.

## 4. Designing Extension Points

An extension point is an API boundary between the host and an extending component. It must describe:

- Stable name and identifier.
- Purpose and when it is invoked.
- Input/output contracts.
- Error and timeout rules.
- Threading and concurrency semantics.
- Required permissions or capabilities.
- Registration and unregistration mechanisms.
- Version compatibility.
- Ordering or priority rules, if any.
- Side-effect and resource constraints.

An overly broad extension point lets plugins access too much internal state and makes the host hard to evolve. An overly narrow extension point may force plugins to use reflection or workarounds. Choose an API that is small yet sufficient to fulfill the use cases.

### 4.1. Public API vs. Internal API

Expose only the data types plugins genuinely need. Avoid handing extensions the entire internal host object, as any implementation change could become a breaking change.

For instance, instead of passing the whole `ApplicationContext`, pass a `GenerationContext` containing only the model, output directory, diagnostics, and cancellation token.

### 4.2. Behavioral Contracts

An interface only specifies method signatures; a contract must also define behavior. For example, a `generate` method may need to specify:

- Whether it can be called concurrently for multiple modules.
- Whether the output directory is clean before invocation.
- Whether the plugin may write outside the output directory.
- Whether empty output counts as success or error.
- Whether cancellation must be respected.
- Whether diagnostics are returned directly or emitted via callback.

Behavioral contracts should be backed by documentation, examples, and compatibility tests so every plugin interprets them the same way.

## 5. Common Types of Extension Points in DSLs

A DSL platform may expose various types of extension points:

| Extension point | Extended capability |
|---|---|
| Parser extension | Add tokens, syntax, or grammar modules |
| Type provider | Add types or type metadata |
| Function provider | Add built-in or domain functions |
| Validator | Add static checks or domain validation |
| Compiler backend | Generate code for another target |
| Generator | Produce source, schemas, configs, or documentation |
| Runtime adapter | Connect the DSL to execution systems |
| Data source | Provide data or query providers |
| Editor service | Completion, hover, navigation, diagnostics |
| Command | Add actions in CLI or workbench |
| Formatter | Add formatting rules |
| Import/export | Support additional data formats |
| Deployment provider | Deploy artifacts to target environments |
| Observability provider | Log, metric, trace, or audit adapters |

Not every extension point should allow changing the grammar. Grammar extensions can introduce ambiguity, precedence conflicts, and tooling difficulties. For many DSLs, providing annotations, function providers, or domain libraries is safer than letting plugins freely add syntax.

## 6. Plugin Manifests

Plugins need metadata so the plugin manager can discover and validate them before loading code.

Illustrative manifest:

~~~yaml
plugin:
  id: com.example.dsl.postgres
  name: PostgreSQL integration
  version: 2.1.0
  vendor: Example Systems
  description: PostgreSQL dialect and migration support

compatibility:
  hostApi: ">=4.2 <5"
  dslApi: "3"
  runtime: ">=7.0"

entrypoints:
  - type: service-provider
    class: com.example.postgres.PostgresPlugin

extensions:
  - point: database.dialect
    id: postgres
  - point: dsl.generator
    id: postgres-migration

dependencies:
  - id: com.example.dsl.database-core
    version: ">=2.0 <3"

permissions:
  - database.metadata.read
  - workspace.output.write

artifacts:
  - path: plugin.jar
    sha256: "..."
~~~

Manifests should be parsed and validated before class loading. Fields such as plugin ID, version, host API constraints, dependencies, entry points, and permissions must have stable semantics.

Manifests may also include digital signatures, checksums, licenses, supported platforms, minimum runtime, configuration schemas, and migration metadata.

## 7. Plugin Identity and Versioning

Plugin IDs must be unique and stable. Reverse-domain naming or organization-managed namespaces can be used:

~~~text
com.example.dsl.postgres
org.acme.workflow.git
net.vendor.dsl.python-backend
~~~

Display names can change, but IDs used in dependencies, configuration, registries, and audits must remain stable.

Plugin versions can typically use Semantic Versioning:

- MAJOR: incompatible changes to public APIs or manifest contracts.
- MINOR: compatible additions of extensions or capabilities.
- PATCH: bug fixes that do not intentionally alter contracts.

However, distinguish plugin version from host API version, DSL language version, extension point version, and runtime version. They can evolve independently. A plugin version 3 does not automatically mean it supports DSL language version 3.

## 8. Declaring Extensions in DSLs or Manifests

Plugins can register extensions via manifests, annotations, service providers, or DSL configuration. Conceptual configuration example:

~~~text
plugin "com.example.dsl.postgres" version "2.1.0" {
    enable extension "database.dialect.postgres"
    enable extension "dsl.generator.postgres-migration"
}
~~~

Configuration may allow enabling or disabling individual extensions. However, if one extension depends on another within the same plugin, the plugin manager must check dependencies before initialization.

Avoid using class names as public identifiers whenever possible. Classes can be refactored or moved across packages; logical extension IDs are much more stable.

## 9. Plugin Discovery

The plugin manager must locate plugins from one or more sources:

- Local plugin directories.
- Package managers or artifact repositories.
- Built-in plugins bundled with the application.
- Module paths or service loaders.
- Organization internal registries.
- Governed extension marketplaces.

Discovery only locates and reads metadata. It does not necessarily load classes or run plugin code.

A pipeline:

~~~mermaid
flowchart TD
    A[Plugin locations] --> B[Discover manifests]
    B --> C[Parse metadata]
    C --> D[Validate identity and compatibility]
    D --> E[Resolve dependencies]
    E --> F[Verify integrity and permissions]
    F --> G[Create plugin load plan]
    G --> H[Load and initialize]
    H --> I[Register extensions]
~~~

Separating discovery from loading allows the host to list plugins, report manifest errors, or detect conflicts before executing code.

## 10. Dependency Resolution

Plugins can depend on other plugins or libraries. For instance, the PostgreSQL plugin needs `database-core`; a migration plugin may need an SQL parser.

Dependency declarations should include:
- Plugin ID.
- Version range.
- Optional/required flag.
- Required scope or capabilities.
- Registry from which dependencies are resolved.

An example:

~~~yaml
dependencies:
  - id: com.example.dsl.database-core
    version: ">=2.0.0 <3.0.0"
    optional: false
  - id: com.example.dsl.metrics
    version: "^1.4.0"
    optional: true
~~~

The resolver must pick a set of versions satisfying all constraints. If impossible, it should report dependency conflicts with the dependency chain so administrators can understand the conflict source.

Do not automatically pick an arbitrary version simply because it exists in a directory. For production environments, lockfiles or plugin catalogs can pin exact approved versions and checksums.

## 11. Dependency Graphs and Initialization Order

Plugin dependencies form a graph. If plugin B requires an API provided by plugin A, A must be initialized before B, or at minimum register its contract before B resolves extensions.

~~~mermaid
flowchart TD
    A[core-api] --> B[database-core]
    A --> C[editor-api]
    B --> D[postgres-plugin]
    C --> E[postgres-editor]
    D --> F[application]
    E --> F
~~~

The plugin manager can use topological sorting to determine load order. If the dependency graph has cycles, report an error or use a clearly contracted two-phase mechanism.

Stages can be separated into:
1. Discover and resolve all plugins.
2. Create classloaders/module layers.
3. Register service descriptors.
4. Initialize plugins in dependency order.
5. Register extensions.
6. Report ready status.

If plugin A must call a service on B directly inside its constructor before B is initialized, ordering failures can occur. A dependency injection container or clear lifecycle phases reduce this coupling.

## 12. Plugin Lifecycle

A plugin typically passes through these states:

- Discovered: manifest located.
- Resolved: dependencies resolved.
- Verified: integrity and policies verified.
- Loaded: code or module loaded.
- Initialized: plugin initialized.
- Active: extensions registered and usable.
- Disabled: plugin excluded from new activity.
- Stopping: releasing resources.
- Unloaded: removed from registry/classloader if supported by the platform.
- Failed: a lifecycle step failed.

Illustrative diagram:

~~~mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Resolved
    Resolved --> Verified
    Verified --> Loaded
    Loaded --> Initialized
    Initialized --> Active
    Active --> Disabled
    Disabled --> Active
    Disabled --> Stopping
    Active --> Stopping
    Stopping --> Unloaded
    Loaded --> Failed
    Initialized --> Failed
~~~

Not every runtime supports true unloading of classes or modules. Some systems can only mark a plugin disabled and require a restart to release the classloader. This limitation must be documented in administrative guides.

## 13. Lifecycle Interfaces

A plugin can implement a lifecycle interface:

~~~java
public interface Plugin {
    void initialize(PluginContext context);
    void start();
    void stop();
}
~~~

In practice, the API may use asynchronous lifecycles, cancellation tokens, or structured results. Define:
- Whether `initialize` may read configuration.
- When `start` can register extensions.
- Whether `stop` has a timeout.
- Whether `stop` is called after `initialize` fails.
- How cleanup exceptions are handled.
- Whether lifecycle methods can be invoked multiple times.

Lifecycles should be idempotent for steps the manager may retry. If `start` is called twice, the plugin should not create duplicate listeners or background workers.

## 14. Registering and Looking Up Extensions

Once a plugin is active, its extensions are registered in the registry. A registry might support:

~~~java
public interface ExtensionRegistry {
    <T> void register(
        ExtensionPoint<T> point,
        String extensionId,
        T implementation
    );

    <T> List<T> findAll(ExtensionPoint<T> point);

    <T> Optional<T> find(
        ExtensionPoint<T> point,
        String extensionId
    );

    void unregisterPlugin(String pluginId);
}
~~~

The registry must check:
- The extension point exists.
- The implementation matches the contract/type.
- Extension IDs do not collide.
- The plugin has appropriate permissions.
- Dependencies are active.
- Ordering or priority is valid.

When a plugin is disabled, the registry must remove the extensions owned by that plugin. Store the owner plugin ID on every registration to ensure clean removal.

## 15. Multiple Extensions per Extension Point

An extension point may have one or multiple implementations.

For example:
- Multiple formatters for different languages.
- Multiple generator backends.
- Multiple data source connectors.
- Multiple authentication providers.
- Multiple rule validators.

The API must define how consumers select:
- All extensions.
- One extension by ID.
- Extensions matching capabilities.
- The extension with highest priority.
- Extensions chosen by target/profile.

If multiple extensions match, do not depend on filesystem order or random discovery order. Use explicit priorities, selection policies, or explicit configuration.

## 16. Ordering and Conflict Resolution

Some extensions must run in order. For instance, a formatter pipeline normalizes before formatting; a validation pipeline may contain independent validators alongside validators depending on earlier results.

Common mechanisms:
- Numeric priorities.
- `before`/`after` relations.
- Explicit order in configuration.
- Dependencies between extensions.
- Fixed pipeline stages.

Example:

~~~yaml
extensions:
  - id: normalize-input
    order: 10
  - id: validate-schema
    order: 20
  - id: validate-domain
    order: 30
~~~

Define tie-breaking when priorities match and how ordering cycles are detected. If order does not affect semantics, it is best not to require ordering so execution can run in parallel.

Conflicts can arise when two plugins register the same extension ID, command name, DSL function name, or schema namespace. The host should report deterministic errors naming the owning plugins and the extension point involved.

## 17. Extensions for DSL Parsers and Grammars

A plugin may add new syntax to a DSL, though this is a sensitive extension type because grammar affects the parser, formatter, completion, and tooling.

Options include:

- Explicitly imported grammar modules.
- Annotations or metadata extensions that do not alter grammar.
- Macros or custom functions over ASTs.
- Preprocessors with clear contracts.
- Namespaced parser extensions.

Illustrative syntax example:

~~~text
use plugin "com.example.workflow"

workflow "release" {
    stage "build" {
        run compile()
    }
}
~~~

The workflow plugin can provide the `workflow` block syntax. To avoid conflicts, grammar modules must declare namespaces, precedence, token ownership, and compatibility with the core grammar.

If plugins arbitrarily add productions that match the same token sequences, the parser can become ambiguous. Require module imports, dedicated keywords, or restrict extensions to designed grammar extension points.

## 18. Extensions for Type Systems and Function Providers

Plugins can add domain types or functions:

~~~text
type Money<VND>
type GeoCoordinate

function distance(
    from: GeoCoordinate,
    to: GeoCoordinate
): Decimal
~~~

Type providers must describe:
- Type ID and version.
- Equality/hash semantics.
- Serialization format.
- Nullability.
- Permitted conversions.
- Ordering if supported by the type.
- Runtime representation.
- Compatibility with schemas and generators.

Function providers must describe:
- Signature.
- Type inference.
- Null behavior.
- Determinism.
- Side effects.
- Thread safety.
- Cost or execution limits.
- Runtime implementation.

Pure functions can be constant-folded or cached. Functions reading the network or clock must be marked impure and governed by separate policies. Never let the compiler assume every plugin function is pure.

## 19. Extensions for Validators and Diagnostics

Validator plugins can enforce domain-specific rules, for example:
- API schemas must follow naming conventions.
- Workflows must not reference nonexistent stages.
- Database models must not have dependency cycles.
- Deployment targets must support requested resources.

Conceptual extension contract:

~~~java
public interface DslValidator {
    String id();

    ValidationResult validate(
        DslModel model,
        ValidationContext context
    );
}
~~~

`ValidationResult` should contain diagnostics with codes, severities, source spans, messages, and quick-fix metadata if applicable. Validators should not write files or perform side effects.

The host must define whether validators run before or after type checking, whether they can run in parallel, and how timeouts are enforced. A slow or broken validator should not freeze the entire workbench without a timeout or clear status.

## 20. Extensions for Compilers and Generators

Compiler backends or generator plugins translate DSL models to other targets.

Example extension point:

~~~java
public interface CodeGenerator {
    String targetId();

    GenerationResult generate(
        DslModel model,
        GenerationContext context
    );
}
~~~

`GenerationContext` can provide:
- Output directory.
- Target configuration.
- Diagnostic reporter.
- Source map builder.
- Cancellation token.
- Artifact registry.
- Logger.
- Dependency resolver.

Plugins must respect output ownership. Generators should not write arbitrarily outside the granted output area. If generating multiple artifacts, return a manifest describing artifact IDs, kinds, paths, checksums, and provenance.

## 21. Extensions for Runtime Adapters and Data Sources

A DSL can be executed across multiple environments. Runtime adapters connect the DSL model to concrete systems.

Examples:
- SQL DSL with PostgreSQL or SQL Server.
- Workflow DSL with a scheduler.
- API DSL with an HTTP framework.
- Event DSL with a message broker.
- Query DSL with a data warehouse.
- Device DSL with IoT devices.

A data source provider might have the contract:

~~~java
public interface DataSourceProvider {
    String scheme();

    DataSource connect(
        DataSourceConfiguration configuration,
        CredentialProvider credentials
    );
}
~~~

Providers must define transactions, pooling, timeouts, retries, resource cleanup, and error mapping. Do not put raw credentials in DSL source or manifests. Use secret providers or credential handles supplied by the host.

## 22. Extensions for IDEs and Workbenches

Plugins can add:
- Syntax highlighting.
- Completion providers.
- Hover documentation.
- Go-to-definition.
- Reference search.
- Code actions.
- Formatters.
- Outline views.
- Project wizards.
- Debug adapters.
- Artifact explorers.
- Build task integrations.

IDE extensions should interact through a language server or stable workbench API. Do not access UI widgets or internal UI state directly when the host provides public command/event APIs.

Editor plugins must respect cancellation because users keep typing while older completion requests are still running. Diagnostics must be tagged with document versions so stale results do not overwrite newer ones.

## 23. Extensions for CLIs and Command Registries

Plugins can add commands:

~~~text
dsl plugin list
dsl plugin install com.example.dsl.postgres
dsl db inspect
dsl db migrate --plan
~~~

The command registry must manage:
- Names and namespaces.
- Descriptions and help text.
- Typed arguments/options.
- Permissions.
- Exit codes.
- Output formats.
- Cancellation.
- Conflicts with other commands.

Plugins must not silently hijack core commands. Require namespaces or an explicit override policy. Sensitive commands such as `deploy` or `migrate production` require authorization and auditing.

## 24. Dependency Injection and Service Registration

Plugins often need services from the host or other plugins. Dependency injection (DI) constructs and manages objects according to scope.

Scopes may include:
- Application singleton.
- Project/workspace.
- Request/session.
- Task execution.
- Plugin instance.

Never retain request-scoped objects in a singleton plugin if those objects hold another user's state. Thread safety and service lifecycles must be defined.

Plugins should register services through the public DI API or service registry. Avoid discovering implementations via uncontrolled reflection or creating duplicate instances when the host manages lifecycles.

## 25. Events and Hooks

Some extension points use events instead of direct call interfaces. For example:
- Project opened.
- DSL model changed.
- Build completed.
- Artifact generated.
- Deployment started.
- User command invoked.

Event contracts must define:
- Whether events are synchronous or asynchronous.
- Whether listener ordering is guaranteed.
- Whether events are immutable.
- Whether listeners can veto/block actions.
- How listener exceptions are handled.
- Retries and delivery guarantees.
- Whether event replay exists.
- Whether events carry versions and correlation IDs.

Event notifications fit observation or asynchronous reactions well. If the host needs a decision result to proceed, a request/response interface is usually better than fire-and-forget events.

Plugin listeners must be unregistered when a plugin stops to prevent memory leaks and callbacks to closed objects.

## 26. Plugin Configuration

Plugins often require their own configuration. Configuration should have a schema and validation:

~~~yaml
plugin:
  id: com.example.dsl.postgres
  enabled: true
  config:
    defaultSchema: public
    connectionPool:
      maxSize: 12
      timeoutSeconds: 20
~~~

Distinguish:
- Default configuration.
- Project configuration.
- User/workspace configuration.
- Environment-specific configuration.
- Secret references.
- Runtime overrides.

Precedence among sources must be documented. Never store plaintext passwords in configuration files that may be committed to a repository. Use a secret manager or credential provider.

Plugins should detect invalid configurations before activation and emit diagnostics with specific paths such as `connectionPool.maxSize`.

## 27. Plugin Isolation and Class Loading

Plugins can be loaded inside the same process as the host or run in separate processes.

### 27.1. In-Process Plugins

Advantages:
- Direct API calls.
- Low communication overhead.
- Easy sharing of objects and large data.

Disadvantages:
- Plugins can affect host crashes or memory.
- Dependency/classpath conflicts.
- Difficult class unloading.
- Weak security boundary if plugins share process privileges.

Separate classloaders or module layers can reduce dependency conflicts. However, classloader isolation is not a complete security sandbox.

### 27.2. Out-of-Process Plugins

Plugins run in separate processes and communicate via RPC, pipes, or message protocols.

Advantages:
- Crash and memory isolation.
- Can use different languages/runtimes.
- Easy to restrict OS-level permissions.
- Independent upgrades or restarts.

Disadvantages:
- Serialization and IPC costs.
- Requires timeouts, retries, and protocol versioning.
- More complex process management and deployment.

The choice depends on trustworthiness, performance, data types, and threat model. Third-party or not fully trusted plugins generally require clearer process boundaries and capabilities.

## 28. Plugin Security and Permissions

Plugins are executable code. Installing a plugin can amount to granting that code permission to read files, access networks, or call services.

A permission model can declare capabilities:

~~~yaml
permissions:
  - workspace.read
  - workspace.generated.write
  - network.connect: api.example.com
  - database.metadata.read
~~~

The host must:
- Verify plugin sources and signatures when policy requires.
- Verify artifact checksums.
- Display permissions before installing or activating.
- Grant least-privilege permissions.
- Isolate files/networks/processes where possible.
- Manage secrets by handle rather than passing values.
- Audit installation, upgrades, enable/disable, and sensitive actions.
- Provide a way to revoke permissions or disable plugins.

Never treat manifest permissions as a sandbox if the host does not enforce them. Declarations only matter when the runtime enforces capabilities.

## 29. Trust, Supply Chain, and Plugin Repositories

Plugins may come from vendors, internal repositories, or marketplaces. Supply chain management must address:

- Publisher identity.
- Download source.
- Checksums and signatures.
- Dependency provenance.
- Licenses.
- Vulnerability advisories.
- Reproducible builds, if available.
- Review and allowlist policies.
- Update channels.
- Retention of old versions.

Do not automatically upgrade production plugins to `latest` without passing compatibility and approval policies. A new plugin version can change behavior, dependencies, or permissions.

Plugin catalogs can publish supported versions, host API ranges, DSL versions, platforms, release notes, and security status.

## 30. Packaging and Distributing Plugins

A plugin package may contain:

~~~text
postgres-plugin/
  plugin.yml
  lib/
    postgres-plugin.jar
    helper-library.jar
  schemas/
    postgres-config.schema.json
  docs/
    README.md
  licenses/
    THIRD-PARTY-NOTICES.txt
  signatures/
    plugin.sig
~~~

Packages must specify:
- Entry points.
- Dependencies or dependency resolution method.
- Resources and schemas.
- Version and compatibility.
- Permissions.
- Licenses.
- Signatures/checksums.
- Platform-specific artifacts, if any.

Some platforms use JARs, ZIPs, OSGi bundles, npm packages, or container images. Format matters less than installation contracts and integrity verification.

Avoid mixing runtime files, development files, and test fixtures into production packages unnecessarily.

## 31. Installing, Upgrading, and Uninstalling Plugins

The plugin manager must handle operations:

- Install.
- Enable.
- Disable.
- Upgrade.
- Downgrade.
- Uninstall.
- Repair or verify.
- List and inspect.

Upgrades can impact dependent plugins. If plugin A requires API 2.x and plugin B only supports API 1.x, upgrading A may render B incompatible.

A safe upgrade workflow:
1. Download the package into staging.
2. Verify source, signature, and checksum.
3. Check manifest and dependencies.
4. Check host/DSL compatibility.
5. Run migrations or validation if needed.
6. Plan the replacement.
7. Activate the new version.
8. Confirm extensions register successfully.
9. On error, restore the previous version.
10. Record an audit event.

Uninstalling must handle configuration, data, and artifacts owned by the plugin. Do not delete user data or artifacts the plugin does not own. A plugin may require deactivation and cleanup before its package is deleted.

## 32. Compatibility Between Host and Plugins

Compatibility is more than whether a plugin loads. Check:

- Host API version.
- Extension point versions.
- DSL language version.
- Runtime ABI/API.
- Java/runtime version.
- Operating system/architecture.
- Dependency plugin versions.
- Manifest schema version.
- Configuration schema version.

Example:

~~~yaml
compatibility:
  hostApi: ">=4.2 <5"
  extensionPoints:
    database.dialect: "2"
    dsl.generator: "3"
  java: ">=21"
  platforms:
    - linux-x64
    - windows-x64
~~~

If an extension point changes incompatibly, the host can provide adapters or versioned interfaces during a transition window. Never alter public methods and assume every plugin will update on its own.

## 33. Deprecation and Migration of Extension APIs

When the host must change an extension contract:

1. Add the new API alongside the old one.
2. Mark the old API deprecated.
3. Provide a migration guide and examples.
4. Provide an adapter if semantics can be translated.
5. Give plugin maintainers time to update.
6. Track usage of the old API.
7. Remove it in an announced major release.

Deprecation notices must state the planned removal version and replacement path. Simply marking an API deprecated without a migration path leaves plugin authors unsure where to migrate.

An API may preserve binary compatibility while changing semantics. Therefore, test both compile/link and runtime behavior.

## 34. Plugins and Extensions Across Multiple Applications

A plugin may be used by multiple host applications, so do not assume every host provides the same APIs. Create a shared extension API independent of specific host implementations.

For example:
- Core extension API describes model and validator contracts.
- IDE host provides editor services.
- CLI host provides the command registry.
- Server host provides runtime services.

Plugins can declare optional capabilities so only applicable parts register. If a host lacks an editor API, the editor extension simply stays inactive in that host.

Avoid depending directly on a single application's implementation if the goal is reusing the plugin across environments.

## 35. Plugin Observability and Diagnostics

The plugin manager should surface operational information:

- Plugin ID/version.
- Publisher.
- Lifecycle status.
- Dependency resolution.
- Registered extension points.
- Granted permissions.
- Initialize/start/stop durations.
- Errors and warnings.
- Resource usage.
- Extension invocation counts.
- Latency and timeouts.
- Running host/runtime versions.

Logs should attach plugin ID and extension ID for tracing. Never log secrets or sensitive payloads. For initialization failures, report clearly which step failed and which dependencies were involved.

A faulty plugin should not necessarily crash the entire host. The host can isolate failures by policy, mark the plugin failed, and continue if the extension is not mandatory for the application.

## 36. Testing Plugins and Extensions

Testing should cover contracts, lifecycles, compatibility, and operations.

### 36.1. Contract Tests

- Extension implementations satisfy interfaces.
- Input/output semantics are accurate.
- Diagnostics carry valid source spans and codes.
- Thread safety complies with the contract.
- Cancellation and timeouts are respected.
- Extensions do not write outside granted output areas.

### 36.2. Plugin Manager Tests

- Valid manifests are discovered.
- Invalid or incomplete manifests are rejected.
- Dependency resolution succeeds/fails appropriately.
- Cycles are detected.
- Version conflicts produce diagnostics.
- Integrity/signatures are verified.
- Extension ID collisions are handled deterministically.

### 36.3. Lifecycle Tests

- Initialize/start/stop execute in the right order.
- Failures at each phase are cleaned up.
- Disabling removes extensions from the registry.
- Re-enabling does not double-register.
- Stop is idempotent.
- Background threads/listeners are released.

### 36.4. Compatibility Tests

- Plugins supporting the host API are accepted.
- Plugins requiring unsupported APIs are rejected early.
- Manifest schema versions are checked.
- Config migrations work.
- Multiple plugin versions in the same dependency graph do not conflict.

### 36.5. Security Tests

- Permissions are enforced.
- Plugins cannot access ungranted capabilities.
- Tampered packages are rejected.
- Secrets never appear in logs.
- Path traversal and archive bombs are blocked.
- Out-of-process plugins have resource and network limits enforced.

### 36.6. Integration Tests

Run a real host with a representative set of plugins to confirm extensions are discovered, invoked properly, and cleaned up properly. Use test fixture plugins that are intentionally slow, faulty, or return invalid outputs to verify failure isolation.

## 37. Example: Generator Plugin for a DSL

Suppose the host has a `CodeGenerator` extension point. A PostgreSQL plugin contributes a generator producing SQL migrations from a DSL schema.

Manifest:

~~~yaml
plugin:
  id: com.example.dsl.postgres
  version: 2.1.0

compatibility:
  hostApi: ">=4.2 <5"
  dslApi: "3"

extensions:
  - point: dsl.generator
    id: postgres-migration
    implementation: com.example.postgres.PostgresMigrationGenerator

permissions:
  - workspace.generated.write
~~~

Extension:

~~~java
public final class PostgresMigrationGenerator
        implements CodeGenerator {

    @Override
    public String targetId() {
        return "postgres-migration";
    }

    @Override
    public GenerationResult generate(
            DslModel model,
            GenerationContext context) {

        List<SqlStatement> statements =
            transformModel(model);

        context.output().writeText(
            "migration.sql",
            render(statements)
        );

        return GenerationResult.success();
    }
}
~~~

The host can:
1. Discover the plugin manifest.
2. Check host API and DSL API compatibility.
3. Resolve dependencies.
4. Verify the package.
5. Load the plugin.
6. Register the `CodeGenerator` extension.
7. Invoke the generator when the user selects target `postgres-migration`.
8. Write artifacts to the granted output directory.
9. Collect diagnostics and the manifest.
10. Unregister the extension when the plugin is disabled.

This example shows how a plugin adds a new backend without the core compiler containing PostgreSQL-specific logic.

## 38. Plugin System Design Process

Implementation can follow these steps:

1. **Identify extension needs:** list the capabilities that genuinely need plugins.
2. **Select extension points:** define small, stable APIs with behavioral contracts.
3. **Define identity/versioning:** plugin IDs, extension IDs, and versioning schemes.
4. **Design manifests:** entry points, dependencies, compatibility, permissions, and artifacts.
5. **Design discovery:** plugin sources and metadata reading.
6. **Build a dependency resolver:** version ranges, lockfiles, and cycle detection.
7. **Build a lifecycle manager:** load, initialize, activate, disable, and cleanup.
8. **Build an extension registry:** registration, lookup, ordering, and unregistration.
9. **Choose an isolation model:** in-process or out-of-process.
10. **Enforce security:** signatures, checksums, capabilities, and resource limits.
11. **Design packaging/distribution:** install, upgrade, rollback, and uninstall.
12. **Publish compatibility policies:** host API, DSL API, and extension point versions.
13. **Add observability:** statuses, logs, metrics, and audits.
14. **Write contract/integration/security tests:** verify plugins work inside a real host.

## 39. Common Design Mistakes

- Exposing too many internal APIs, making the host hard to refactor.
- Extension points lacking behavioral contracts.
- Using class names as public IDs.
- Loading plugins before verifying dependencies and integrity.
- Relying on nondeterministic discovery order.
- Skipping version compatibility checks.
- Letting multiple plugins write to the same output without ownership.
- Failing to unregister listeners when plugins stop.
- Letting plugins spawn unmanaged background threads.
- Granting plugins broader permissions than required.
- Treating classloader isolation as a security sandbox.
- Auto-updating production plugins to `latest`.
- Lacking rollback when upgrades fail.
- Lacking error isolation for faulty plugins.
- Allowing grammar extensions that introduce ambiguity.
- Not testing plugins against real host versions.

These issues rarely surface in the first prototype plugin, but become severe when an ecosystem grows to many developers and coexisting versions.

## 40. Design Principles

- **Keep the core small and stable:** extend only at points with clear demand.
- **Separate plugins from extensions:** a plugin is the packaging unit; an extension is a contribution to a contract.
- **Design minimal public APIs:** avoid exposing internal host state.
- **Define behavioral contracts:** input, output, lifecycle, threading, errors, and cancellation must be explicit.
- **Use versioned manifests:** metadata must suffice for resolution, verification, and governance.
- **Resolve dependencies before loading:** catch conflicts and cycles early.
- **Manage lifecycles explicitly:** initialize, activate, disable, and cleanup in order.
- **Tie extensions to owning plugins:** disable/uninstall must remove exact registrations.
- **Define ordering and conflict policies:** never depend on file or discovery order.
- **Be cautious with grammar extensions:** prefer namespaced extension points with clear semantics.
- **Separate host API, DSL version, and extension point version:** independent compatibility axes.
- **Grant least privilege:** manifest permissions only matter if enforced at runtime.
- **Choose isolation by trust model:** untrusted plugins need appropriate process/capability boundaries.
- **Protect the supply chain:** verify publishers, checksums, signatures, and dependencies.
- **Make upgrades recoverable:** staging, validation, activation, and rollback.
- **Observe plugins as independent components:** logs, metrics, state, and audits must carry identity.
- **Test both contracts and host integration:** compiling a plugin does not guarantee it integrates properly.

Plugins and extensions allow a DSL application to grow into an extensible platform. When the host publishes stable extension points, plugins have clear manifests and dependencies, lifecycles are managed, permissions are constrained, and compatibility is verified, new capabilities can be integrated without making the core directly depend on individual providers. Combined with registries, isolation, observability, and testing, this architecture enables plugin ecosystems to grow under control across applications and versions.
