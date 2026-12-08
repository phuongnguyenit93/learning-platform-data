# Configuration Implementation

## 1. What Is Configuration Implementation in a DSL?

A Domain-Specific Language (DSL) typically needs values controlling how its parser, validator, generator, or runtime operates. Those values may include environment names, resource limits, validation rules, service endpoints, schema paths, retry policies, or backend choices.

**Configuration implementation** is the process of designing and implementing how a system receives, parses, validates, merges, stores, and applies configuration values across the lifecycle of a DSL application.

For example, a DSL tool might be configured as:

~~~yaml
language:
  version: 2
  strictTypes: true

validation:
  failOnWarning: false
  maximumErrors: 100

generation:
  target: java
  packagePrefix: com.example.generated
~~~

This is configuration controlling the tool. It differs from the DSL program content users write to model business logic. Both may share a text format, yet they must be separated by purpose, schema, edit permissions, and evaluation timing.

A solid configuration implementation needs:

- A clear data model and type system.
- Explicitly defined supported configuration sources.
- Precedence rules when multiple sources set the same value.
- Clear distinction among default, missing, and `null` values.
- Validation of syntax, types, and business constraints.
- Safe handling of secrets and sensitive data.
- Application aligned with lifecycle phases.
- Controlled configuration updates and reloading.
- Observability, testability, and reproducibility.

## 2. Configuration vs. DSL Data

Within a DSL platform, several distinct layers of data exist:

| Data Category | Examples | Purpose |
|---|---|---|
| DSL source | workflows, policies, entities | Describes domain models or programs |
| Tool configuration | target, strict mode, caching | Controls compiler and workbench |
| Project configuration | source folders, schema paths | Project-specific settings |
| Runtime configuration | endpoints, retries, timeouts | Controls running applications |
| User preferences | theme, editor font | Personalizes the workbench |
| Secret configuration | API tokens, passwords | Supplies credentials to services |

Do not lump everything into one object or file when their lifecycles, access rights, and owners differ.

### 2.1 Configuration Is Not Source Code

DSL source has its own domain semantics, gets parsed into an AST, and is compiled. Configuration primarily controls how the system processes or executes it.

For example:

~~~text
policy "Discount"
  when order.total > 1000
  then discount 10 percent
~~~

is DSL content, whereas:

~~~yaml
compiler:
  strictMode: true
  target: java
~~~

is compiler configuration.

### 2.2 Configuration Can Affect Semantics

Although configuration is not DSL source, it can alter how programs are interpreted or executed. For example:

- Language version dictates accepted syntax.
- Decimal precision affects monetary calculations.
- Timezone affects date/time interpretation.
- Feature flags can toggle language features on or off.
- Runtime policies can alter retries or authorization.

Therefore, configuration affecting semantics must be recorded alongside build or execution metadata so results remain reproducible.

## 3. Designing the Configuration Model

Before picking YAML, JSON, or TOML, define the structure and data types of your configuration.

Example model:

~~~java
public record CompilerConfiguration(
    LanguageConfiguration language,
    ValidationConfiguration validation,
    GenerationConfiguration generation
) {}

public record LanguageConfiguration(
    int version,
    boolean strictTypes
) {}

public record ValidationConfiguration(
    boolean failOnWarning,
    int maximumErrors
) {}

public record GenerationConfiguration(
    String target,
    String packagePrefix
) {}
~~~

These records illustrate a typed configuration. Real frameworks may use classes, immutable data objects, or schema-generated models.

### 3.1 Typed Configuration

Typed configuration converts plain text into strongly typed fields such as Boolean, Integer, Duration, Path, or enum. This catches errors early and spares every component from parsing strings individually.

### 3.2 Immutable Configuration Snapshots

After parsing and validation, construct an immutable snapshot:

~~~text
Raw configuration sources
          |
          v
Merge and resolve defaults
          |
          v
Validate
          |
          v
Immutable configuration snapshot
          |
          v
Compiler / Workbench / Runtime
~~~

Components within a single run share the same snapshot so values never shift halfway through.

### 3.3 Grouping Configuration

Grouping by responsibility simplifies discovery and maintenance:

- `language`: version, grammar features, type policies.
- `validation`: rule enablement, severities, error caps.
- `generation`: target, package, output directory.
- `runtime`: timeouts, retries, connection pools.
- `workspace`: source roots, include/exclude patterns.
- `editor`: completion behavior, formatting.

Avoid catch-all groups like `misc` or `options` containing unrelated keys.

### 3.4 Extensible Configuration

Plugins can define their own namespaces:

~~~yaml
extensions:
  finance:
    maximumDiscountPercent: 30
  company.security:
    requireAuditReason: true
~~~

The host should validate plugin namespaces and schemas. Never accept arbitrary keys if they might be silently ignored.

## 4. Configuration Sources

An application often draws configuration from multiple sources:

- Code or schema defaults.
- System configuration files.
- User configuration files.
- Workspace or project configuration files.
- Environment variables.
- Command-line arguments.
- Secret managers.
- Administrative APIs or remote configuration services.
- Transient UI settings.

Each source serves a distinct purpose. Command-line flags suit one-off overrides, whereas project files suit sharing via version control.

### 4.1 Default Configuration

Defaults apply when no other source specifies a key. Define defaults in the schema or configuration model rather than scattering them across services.

### 4.2 System Configuration

System configuration can be set by administrators per machine or deployment environment. It may enforce security bounds that project users cannot relax.

### 4.3 User Configuration

User configuration stores personal choices like editor themes or local tool paths. Avoid mixing personal preferences into shared project files.

### 4.4 Project Configuration

Project configuration is typically committed to the repository so all team members share consistent build, schema, and target settings. Never store credentials or machine-specific paths there.

### 4.5 Environment Variables

Environment variables integrate smoothly with CI/CD and containers:

~~~text
DSL_TARGET=java
DSL_STRICT_TYPES=true
DSL_OUTPUT_DIR=build/generated
~~~

They integrate easily with deployment platforms, yet carry only strings. Parsers must convert and error on invalid inputs.

### 4.6 Command-Line Arguments

For example:

~~~text
dslc build --target java --strict-types --output build/generated
~~~

CLI overrides are convenient for single runs without modifying project files.

### 4.7 Remote Configuration

Applications can fetch configuration from an administrative service. Verify source authenticity, check versions, handle caching and timeouts, and define offline fallback behavior.

### 4.8 Secret Stores

Credentials should come from secret managers or proper identity systems. Configuration files may hold references to secrets rather than literal secret values.

## 5. Precedence and Configuration Merging

When multiple sources define the same key, the system must decide which source wins.

An illustrative order:

~~~text
Built-in defaults
       |
       v
System configuration
       |
       v
User configuration
       |
       v
Project configuration
       |
       v
Environment variables
       |
       v
Command-line arguments
       |
       v
Effective configuration
~~~

In this example, lower entries have higher priority. Other systems may pick a different order, provided it is clearly documented.

### 5.1 Key-Level Overrides

Sources normally merge key by key. If the project file sets `target=java` and the CLI sets `target=typescript`, the effective value is `typescript` under the order above.

### 5.2 Object Merging and List Replacement

Not every data type should merge identically:

- Objects can merge key by key.
- Scalars are typically replaced wholesale.
- Lists can replace, append, or merge by identity.
- Maps can merge by key.

Policies must be explicit. Appending `includePaths` across sources yields a very different outcome than having the highest-priority source replace the entire list.

### 5.3 Null and Deleting Values

A source may specify `null` to clear a value or indicate emptiness. Distinguish:

- Key omitted.
- Key set to `null`.
- Key set to an empty string.
- Key explicitly deleted.

Sentinels or dedicated delete syntax can be used when inherited values need to be removed.

### 5.4 Locked Keys

Settings such as trust policies, security limits, or administrative endpoints may disallow project overrides. Configuration mergers must support locked keys or policy constraints.

### 5.5 Explaining Effective Value Origins

For debugging, tools should be able to answer:

- What is the current value?
- Which source supplied it?
- Was it overridden?
- What was the initial default?
- Is the key locked?

Provenance helps users understand why a given value took effect.

## 6. Parsing Configuration

After selecting sources and reading bytes, parse content according to format.

~~~text
Configuration file
       |
       v
Read bytes
       |
       v
Decode UTF-8
       |
       v
Parse YAML / JSON / TOML
       |
       v
Generic syntax tree
       |
       v
Bind to typed model
~~~

### 6.1 Choosing a Parser

Every format requires a dedicated parser. Never parse YAML by splitting lines or CSV by splitting commas, as formats have specific quoting, escaping, and nesting rules.

### 6.2 Parser Errors

Diagnostics should indicate:

- Configuration file or source.
- Line and column.
- Key or node involved.
- Syntax error category.
- Fix suggestions if possible.

### 6.3 Unknown Keys

If a file contains keys unknown to the schema, the system can:

- Reject them.
- Warn.
- Ignore them in compatibility mode.
- Forward them to the plugin owning the namespace.

The policy must be explicit. Ignoring all unknown keys hides typos.

### 6.4 Duplicate Keys

Parsers and formats differ in how they treat duplicate keys. For configuration, duplicate keys introduce ambiguity. Reject them or enforce a documented policy rather than relying on parser implementation quirks.

### 6.5 File Includes

A configuration file may include other files:

~~~yaml
include:
  - config/base.yml
  - config/development.yml
~~~

Includes require rules covering:

- Base directory for relative paths.
- Application order.
- Include cycles.
- Depth limits.
- Missing files.
- File read permissions.
- Whether URLs or remote includes are permitted.

Never fetch arbitrary URLs or read unconstrained paths from untrusted configuration.

## 7. Binding to Data Types

After parsing into a generic tree, the binder maps data into a typed model.

YAML example:

~~~yaml
retry:
  count: 3
  delay: 5s
~~~

Typed model:

~~~java
public record RetryConfiguration(
    int count,
    Duration delay
) {}
~~~

### 7.1 Type Conversion

The binder can convert:

- Numeric strings into integers or decimals.
- Duration strings into `Duration`.
- Path strings into `Path`.
- Enum names into enum constants.
- Mappings into records or classes.

Conversions must be explicit. Never coerce values implicitly in ways that drop precision or meaning.

### 7.2 Numeric Precision

When configuration carries monetary or high-precision values, avoid parsing into `double` when exact decimal arithmetic is needed. Specify exact numeric types and limits.

### 7.3 Enums

For example:

~~~yaml
generation:
  target: java
~~~

The binder maps `java` to `TargetLanguage.JAVA`. If an unsupported target appears, diagnostics should list valid options.

### 7.4 Paths

Relative paths need a clear base directory. A path in project config typically resolves relative to the project directory, while a path in user config may use a different base.

### 7.5 Durations

Formats such as `5s`, `200ms`, or `PT5S` require an unambiguous grammar. Never guess units when a suffix is missing.

### 7.6 No Silent Coercion

If `retryCount` is `"many"`, never silently coerce it to `0`. Report a configuration error, falling back to defaults only under an explicitly permitted policy.

## 8. Default Values and Missing Values

Defaults keep configuration concise, yet must be designed carefully.

For example:

~~~yaml
validation:
  maximumErrors: 100
~~~

If `failOnWarning` is omitted, the system can apply a default of `false`.

### 8.1 Single Source of Truth for Defaults

Define defaults in the schema or configuration model. If every service invents its own defaults, the same key can end up with conflicting values.

### 8.2 Missing vs. Null

Missing can trigger defaults. `Null` can mean no value, clearing an inherited value, or invalid input. Never conflate them if their semantics differ.

### 8.3 Environment-Dependent Defaults

Some defaults vary by environment:

- Development enables debug mode.
- Production disables verbose logging.
- CI enables deterministic builds.

When using environment-dependent defaults, record the environment or effective configuration for reproducibility.

### 8.4 Field-Dependent Defaults

For instance, `outputDirectory` might default to `build/generated` when target is Java and `dist/generated` when target is TypeScript. Compute dependent defaults after related keys are resolved.

### 8.5 Deprecating Defaults

Changing a default can alter application behavior without touching configuration files. Document changes in release notes and consider migrations or version pinning.

## 9. Configuration Validation

A file that parses cleanly is not automatically a valid configuration.

Layer validation into stages:

1. Syntax validation.
2. Type validation.
3. Schema validation.
4. Cross-field validation.
5. Environment validation.
6. Security/policy validation.

### 9.1 Schema Validation

For example:

~~~yaml
generation:
  target: java
  packagePrefix: com.example.generated
~~~

The schema can require `target` to be one of `java`, `typescript`, or `python`, and `packagePrefix` to be a valid package string.

### 9.2 Range Validation

~~~yaml
validation:
  maximumErrors: 100
~~~

`maximumErrors` may be constrained between `1` and `10000`.

### 9.3 Cross-Field Validation

Certain keys are valid only together:

~~~yaml
remoteCache:
  enabled: true
  endpoint: https://cache.example.test
~~~

If `enabled` is `true`, `endpoint` must exist. If `enabled` is `false`, `endpoint` may be omitted.

### 9.4 Environment Validation

A path may be syntactically valid yet point to a missing file or lack read permissions. That is an environment error, distinct from a schema error.

### 9.5 Semantic Validation

A configuration can be well-typed yet violate domain rules. For instance, a single workflow step's timeout must not exceed the entire workflow's deadline.

### 9.6 Diagnostics

Diagnostics should include:

- Configuration key.
- Source file or environment variable.
- Source range when provided by the parser.
- Severity.
- Current value (with secrets redacted as needed).
- Expected value or valid set.
- Fix suggestions.

Never place raw secret values into messages or logs.

## 10. Merging Configuration and Producing Effective Configuration

After each source is parsed and pre-validated, the system merges them.

~~~text
Defaults ----\
System -------\
User ----------> Merge policy --> Effective model
Project -------/                     |
Environment ---/                     v
CLI -----------/                Final validation
                                      |
                                      v
                                Apply configuration
~~~

### 10.1 Two-Stage Validation

Per-source validation checks syntax and types. Post-merge validation checks constraints that can only be evaluated once effective values exist.

For example, a project file may omit `endpoint` while an environment variable supplies it. Only after merging do we know the final configuration is complete.

### 10.2 Provenance-Preserving Merges

Each effective value can store the source that produced it:

~~~text
target:
  value: java
  source: command-line
  overridden:
    - project.yml
    - default
~~~

Provenance does not need to live inside the core runtime config object, yet is invaluable for diagnostics and `explain` commands.

### 10.3 Avoid Mutating Global State During Merge

Construct the new effective configuration as an isolated snapshot. Publish it only after parsing, merging, and validation all pass.

### 10.4 Configuration Fingerprints

Compute a fingerprint from the canonicalized effective configuration to:

- Check whether two builds share identical settings.
- Serve as a cache key.
- Attach build artifact metadata.
- Compare across environments.

Never include raw secrets in fingerprints or logs. If a secret affects outputs, use its identifier/version or a dedicated safe fingerprinting scheme.

## 11. Applying Configuration to the Framework

Once a valid effective configuration is built, the framework supplies it to services.

### 11.1 Constructor Injection

A clean approach injects configuration at service construction:

~~~java
Compiler compiler = new Compiler(configuration);
~~~

The service receives an immutable snapshot and never reads config files directly.

### 11.2 Configuration Providers

A provider can expose the active snapshot:

~~~java
interface ConfigurationProvider {
    ConfigurationSnapshot current();
}
~~~

For requests requiring internal consistency, capture `current()` once and pass it through layers rather than calling `current()` repeatedly mid-request.

### 11.3 Separate Configuration from Business Logic

Avoid scattering environment-variable reads or YAML parsing across functions. Centralize loading and merging in one layer, passing validated values into components.

### 11.4 Startup Configuration

Keys like ports, storage providers, or database connections must be known before initializing services. Load them before the corresponding startup phase.

### 11.5 Runtime Configuration

Keys like log levels or feature flags can change while running. Only components designed for dynamic updates should consume live updates.

## 12. Static vs. Dynamic Configuration

Not every setting can be reloaded safely.

| Category | Examples | Application Mechanism |
|---|---|---|
| Startup-only | Ports, plugin classpath | Requires restart |
| Workspace-scoped | Source roots, schema paths | Reload project/index |
| Request-scoped | Per-request timeout override | Attached to request context |
| Dynamic | Log level, selected feature flags | Update snapshot or service |
| Immutable build input | Language version, target | Start a new build |

### 12.1 Startup-Only

Changing a port after a server has bound typically cannot just mutate a field. A lifecycle restart or dedicated rebind mechanism is needed.

### 12.2 Dynamic Settings

Log levels can change at runtime if supported by the logger. However, changes must propagate consistently across components.

### 12.3 Immutable Build Inputs

Language version or generation targets usually require a fresh compilation context. Never change them mid-build.

### 12.4 Document Reloadability

Schemas or documentation should indicate which settings are reloadable, which require restarts, and their impact scope.

## 13. Reloading Configuration

Reloading is the process of re-reading configuration sources and applying a fresh snapshot.

Workflow:

~~~text
File change / admin update
          |
          v
Read new configuration
          |
          v
Parse and bind
          |
          v
Merge and validate
          |
          v
Build new snapshot
          |
          v
Check reload compatibility
          |
          v
Publish snapshot atomically
          |
          v
Notify interested services
~~~

### 13.1 Validate Before Publishing

If the new configuration is invalid, retain the old snapshot and report errors. Never replace active configuration with an unvalidated object.

### 13.2 Atomic Swap

One approach stores snapshots in an `AtomicReference`:

~~~java
AtomicReference<ConfigurationSnapshot> current =
    new AtomicReference<>(initialSnapshot);

void publish(ConfigurationSnapshot next) {
    current.set(next);
}
~~~

New requests pick up the new snapshot, while in-flight requests continue using the old snapshot until finished.

### 13.3 Listeners

Services can register listeners for configuration changes. Manage listener lifecycles carefully and prevent slow listeners from blocking publication.

### 13.4 Debouncing File Watchers

A single file save can emit multiple filesystem events. Debounce events or wait for files to settle before parsing, without dropping real updates.

### 13.5 Failed Reloads

If parsing or validation fails:

- Keep the old snapshot.
- Report errors tied to the configuration source.
- Record the failed reload timestamp.
- Never accidentally leave some services on the new config and others on the old config.

### 13.6 Reloading Multiple Files

If configuration spans multiple files, ensure the snapshot comes from a consistent version of all files. If files change mid-read, retry or detect mismatches via versions/hashes.

## 14. Secrets and Sensitive Data

Configuration often contains or references:

- Passwords.
- API tokens.
- Private keys.
- Database credentials.
- Certificates.
- Signing secrets.

Handle these separately.

### 14.1 Never Commit Secrets to Repositories

Project files should hold variable names or references:

~~~yaml
database:
  username: app_user
  password:
    fromSecret: billing/database-password
~~~

The runtime fetches secrets from the secret provider using its granted identity.

### 14.2 Environment Variables

Environment variables work for simple setups or containers, though they can appear in process inspection, dumps, or diagnostics if mishandled.

### 14.3 Secret Managers

A secret manager offers:

- Access control.
- Rotation.
- Auditing.
- Versioning.
- Expiration.

Applications must handle expiring or rotated secrets without logging credentials.

### 14.4 Redaction

When displaying effective configuration, mask secret fields:

~~~text
database.password = ********
api.token = [REDACTED]
~~~

Drive redaction from key schema/metadata rather than just checking if a field name contains `password`. Secrets can reside in differently named fields.

### 14.5 Never Include Secrets in Error Messages

When connections fail, report source and failure category without printing URLs containing passwords or raw credentials.

## 15. Configuration Security

Configuration can control file paths, plugins, network endpoints, commands, and runtime permissions—making it an attack surface.

### 15.1 Path Traversal

If configuration specifies output paths, never accept arbitrary paths escaping permitted boundaries. Canonicalize paths and verify against root policies.

### 15.2 Remote Includes

Untrusted configuration files might request remote includes, risking SSRF or unexpected code/data loading. Permit them only with strict policies, allowlists, and source verification.

### 15.3 Plugin Activation

Never automatically load plugin code solely because a configuration names a plugin. Verify origin, dependencies, and permissions.

### 15.4 Unsafe Deserialization

Use safe parsers for YAML or formats supporting type tags/constructors. Never deserialize arbitrary objects from untrusted data.

### 15.5 Resource Exhaustion

Bound:

- File size.
- Nesting depth.
- Include count.
- Key count.
- String lengths.
- Parse duration.

### 15.6 Configuration Injection

If configuration values are embedded into SQL, shell commands, or HTML, use parameterized APIs or context-aware serializers. Never concatenate strings carelessly.

### 15.7 Override Permissions

Project configs must not disable mandatory administrator security policies. Separate overridable settings from locked settings.

## 16. Persistence and Storing Configuration

The system must decide where configuration lives and under what lifecycle.

### 16.1 Repository Files

Project configs committed to VCS are shared by the team. Keep values reproducible and free of personal-machine specifics.

### 16.2 User Home Directory

User preferences can live in the user's config directory. They must not alter project build outputs unless explicitly requested.

### 16.3 Databases

Management applications can store configurations in a database to support multiple workspaces or users. Require versioning, transactions, and auditing.

### 16.4 Remote Configuration Services

Centralized services ease managing many instances while requiring authentication, caching, fallbacks, and consistency policies.

### 16.5 Atomic File Writes

When writing configuration files:

1. Serialize to a temporary file.
2. Flush and close the file.
3. Validate the written file if needed.
4. Atomically replace the target file via filesystem-supported primitives.

This prevents truncated files if a process crashes mid-write. Atomic rename and durability depend on the filesystem and platform.

### 16.6 Concurrent Updates

Two processes editing configuration concurrently can overwrite each other. Use locks, revision numbers, compare-and-swap, or a versioned config management service.

## 17. Configuration Schemas and Documentation

A configuration schema is the contract between file authors and the application.

Schemas should specify:

- Key path.
- Data type.
- Required/optional.
- Default.
- Nullable.
- Min/max or pattern.
- Enum choices.
- Reloadability.
- Override policy.
- Secret classification.
- Deprecated/removed versions.

Example documentation table:

| Key | Type | Default | Reloadable | Description |
|---|---|---|---|---|
| language.version | integer | 1 | No | DSL version |
| language.strictTypes | boolean | true | On project reload | Enables strict type checking |
| validation.maximumErrors | integer | 100 | Yes | Maximum accumulated errors |
| generation.target | enum | java | No during active build | Code generation backend |
| runtime.requestTimeout | duration | 5s | Yes if service supports | Request timeout |

### 17.1 Machine-Readable Schemas

Editors can consume schemas to provide completion, hover, validation, and documentation. A good schema tells users which keys are valid before running the application.

### 17.2 Deprecation

Legacy keys should be marked deprecated with replacement guidance and planned removal versions.

### 17.3 Unknown Key Policies

In development, unknown keys can trigger warnings. In production or CI, reject them to avoid silent misconfiguration.

### 17.4 Examples

Provide both minimal and complete examples for every configuration group, accurately reflecting current schema defaults and versions.

## 18. Configuration Versioning and Migration

Configurations live long-term and may be read by newer or older application versions.

### 18.1 Schema Versions

For example:

~~~yaml
schemaVersion: 2
generation:
  target: java
~~~

Schema versions let the application pick the matching parser, validator, or migration.

### 18.2 Backward Compatibility

Newer applications can read older configurations and transform them into the new model.

### 18.3 Forward Compatibility

Older applications may encounter newer keys. They may ignore unknown keys if permitted by contract, though caution is warranted since ignoring security or mandatory keys can produce wrong behavior.

### 18.4 Migration

For instance, migrating:

~~~yaml
compiler:
  strict: true
~~~

to:

~~~yaml
language:
  strictTypes: true
~~~

Migration steps:

1. Read the old schema version.
2. Parse using its corresponding model.
3. Transform keys and values.
4. Detect collisions if both old and new keys appear.
5. Validate against the new model.
6. Display diff or create backups.
7. Write the new file if approved by user or workflow.

### 18.5 Never Overwrite Legacy Files Silently on Read

Parsing should never quietly modify source files. Keep migration an explicit step so users can review and control changes.

### 18.6 Deprecation Windows

Announce deprecated keys before removing them. State the last supported version and migration path clearly.

## 19. Environment and Deployment Configuration

A DSL project may run across `development`, `test`, `staging`, and `production`.

For example:

~~~text
config/
  base.yml
  development.yml
  test.yml
  production.yml
~~~

### 19.1 Base Configuration

`base` holds values shared across all environments.

### 19.2 Environment Overrides

Environment files contain only necessary differences. Avoid duplicating the full base config, as files quickly drift.

### 19.3 Environment Identity

Identify the environment explicitly via deployment variables or flags. Never infer `production` solely from unstable hostnames.

### 19.4 Twelve-Factor Style

A common deployment principle separates environment-varying configuration from build artifacts. The same artifact can be deployed across environments with different settings.

### 19.5 Do Not Let Configuration Silently Alter Build Artifacts

If `target` or `language.version` changes generated code, they are build inputs and must be recorded. Runtime endpoints can usually change without rebuilding, depending on architecture.

### 19.6 CI/CD

CI pipelines should:

- Validate configuration schemas.
- Validate secret references.
- Use isolated test configs.
- Record effective non-secret configuration.
- Never print secrets in logs.
- Detect missing or environment-divergent settings.

## 20. Configuration in the DSL Workbench

A workbench can offer UI forms for editing configuration instead of requiring users to hand-edit YAML.

### 20.1 Property Pages

A property page can show:

- Setting groups.
- Current values.
- Defaults.
- Value origins.
- Validation messages.
- Reload status.

### 20.2 Completion and Hover

Schemas enable editors to suggest keys, types, and descriptions:

~~~yaml
generation:
  target: |
~~~

Completion can suggest `java`, `typescript`, and `python`.

### 20.3 Live Validation

When a user enters `maximumErrors: -1`, the editor can flag the error inline right away.

### 20.4 Previewing Effective Configuration

The workbench can show merged configuration and per-value provenance, with secrets masked.

### 20.5 Apply and Reload

The UI must distinguish saving a file from applying runtime configuration. Certain changes require restarts or reindexing rather than taking effect immediately.

### 20.6 Undo

Workbench config editing should support undo and display diffs before saving or applying sweeping changes.

## 21. Configuration and Reproducibility

Two runs on identical source with different configurations can produce different results.

To ensure reproducibility, record:

- Language version.
- Target and generator versions.
- Non-secret effective configuration.
- Plugin and extension versions.
- Schema version.
- Dependency lock or artifact identity.
- Configuration fingerprint.

### 21.1 Build Metadata

Generated artifacts can embed metadata:

~~~text
source revision: 4a8c...
language version: 2
generator: java-generator 3.1
configuration fingerprint: 91bd...
~~~

Never record secrets or sensitive values in public metadata.

### 21.2 Deterministic Configuration

If lists or maps have unstable ordering, outputs may vary across runs. Canonicalize or enforce deterministic ordering when reproducible outputs matter.

### 21.3 Drift Detection

In production, actual effective configuration can diverge from intended settings. Compare fingerprints or policy snapshots to detect drift.

### 21.4 Auditing

For sensitive settings, log who changed what, when, from which source, and what changed. Avoid logging raw secrets; use metadata or version references.

## 22. Testing Configuration Implementations

Configuration subsystems must be tested standalone and across their full lifecycle.

### 22.1 Parser Tests

- Valid files.
- Syntax errors.
- Encoding errors.
- Duplicate keys.
- Unknown keys.
- Empty files.
- Oversized files.
- Nested includes.

### 22.2 Binding Tests

- Valid types.
- Invalid types.
- Unknown enum values.
- Invalid durations.
- Relative paths.
- Numeric boundaries.
- Null and missing values.

### 22.3 Merge Tests

- Precedence ordering.
- Object merges.
- List replace/append per policy.
- Null/delete semantics.
- Locked settings.
- Provenance.

### 22.4 Validation Tests

- Required fields.
- Min/max bounds.
- Cross-field dependencies.
- Missing environment resources.
- Security policy violations.
- Plugin configuration schemas.

### 22.5 Reload Tests

- Valid reloads.
- Invalid reloads preserving old snapshots.
- Multiple files changing together.
- File watchers emitting duplicate events.
- In-flight requests retaining old snapshots.
- New requests receiving new snapshots.
- Faulty listeners not breaking publication.

### 22.6 Secret Tests

- Secrets absent from logs.
- Secrets masked in UI.
- Missing secrets clearly reported.
- Rotation handled cleanly.
- Denied access handled safely.

### 22.7 Integration Tests

Run the compiler or runtime with realistic configurations and confirm targets, validation rules, paths, and runtime behavior match the effective configuration.

## 23. Common Mistakes

### Reading Configuration Everywhere

Having each service read files or environment variables independently yields inconsistent outcomes.

**Fix:** centralize loading, merging, and validation; pass typed snapshots via dependency injection.

### Leaving Precedence Undefined

Users cannot tell why a value was overridden.

**Fix:** publish source priority order and provide provenance.

### Conflating Missing with Null

Defaults or inheritance can behave unexpectedly.

**Fix:** define distinct semantics for missing, `null`, empty, and delete.

### Parsing Without Validating

Values may be syntactically valid yet wrongly typed, out of bounds, or unfit for the environment.

**Fix:** perform multi-layered validation before applying.

### Updating Live Configuration Piecewise

Service A sees the new snapshot while Service B still uses the old one unintentionally.

**Fix:** publish snapshots atomically and define consistency boundaries.

### Reloading Invalid Configuration

Applications can enter a half-new, half-old broken state.

**Fix:** parse and validate first; on error, keep the old snapshot.

### Storing Secrets in Repositories

Credentials leak via Git or logs.

**Fix:** use secret managers or controlled environment injection, redaction, and rotation.

### Letting Projects Override Every Setting

Projects might disable mandatory administrator security policies.

**Fix:** distinguish overridable settings from locked settings.

### Failing to Version Schemas

Newer apps might misinterpret legacy files under changed semantics.

**Fix:** version schemas, provide migrations, and enforce deprecation policies.

### Failing to Record Effective Configuration

Hard to reproduce bugs or compare environments.

**Fix:** record fingerprints and non-sensitive metadata.

## 24. Process for Implementing Configuration

When building a configuration subsystem for a DSL, follow these steps:

1. **Classify settings:** tool, project, user, runtime, secret, and preferences.
2. **Design typed models:** group keys by responsibility using concrete types.
3. **Define schemas:** requiredness, defaults, nullability, ranges, enums, and reloadability.
4. **Select sources:** files, environment, CLI, secret stores, or remote services.
5. **Define precedence:** merge, replace, append, `null`, and locked keys.
6. **Parse safely:** encoding, parser limits, duplicate keys, and include policies.
7. **Bind types:** `Duration`, `Path`, enums, decimals, and domain types.
8. **Validate:** syntax, schema, cross-field, environment, and security checks.
9. **Build snapshots:** immutable effective configuration with provenance.
10. **Inject into services:** keep business logic from reading raw sources.
11. **Apply by lifecycle:** startup-only, dynamic, request-scoped, or build-scoped.
12. **Design reload:** validate first, atomic publish, listeners, and fallbacks.
13. **Protect secrets:** secret providers, redaction, and auditing.
14. **Version and migrate:** schema versions, compatibility, and deprecation.
15. **Test:** parser, binder, merges, validation, reloads, security, and integration.
16. **Observe:** log sources, fingerprints, reload status, and drift without leaking sensitive data.

## 25. Comprehensive Example: Configuring a DSL Compiler

A project uses the configuration file:

~~~yaml
schemaVersion: 2

language:
  version: 2
  strictTypes: true

validation:
  maximumErrors: 100
  failOnWarning: false

generation:
  target: java
  packagePrefix: com.example.generated
  outputDirectory: build/generated

runtime:
  requestTimeout: 5s

extensions:
  finance:
    enabled: true
    maximumDiscountPercent: 30
~~~

### 25.1 Typed Model

The binder produces a `CompilerConfiguration` containing `LanguageConfiguration`, `ValidationConfiguration`, `GenerationConfiguration`, `RuntimeConfiguration`, and extension settings.

### 25.2 Merging Sources

Suppose:

- Default sets `target` to `java`.
- Project file sets `target` to `java`.
- CLI sets `target` to `typescript`.
- System policy locks `strictTypes = true`.

Effective configuration:

~~~text
generation.target = typescript
language.strictTypes = true
~~~

The CLI overrides `target`. The project cannot disable `strictTypes` because that setting is locked by system policy.

### 25.3 Validation

The system verifies:

- Language version `2` is supported.
- `maximumErrors` is within range.
- Target `typescript` has an available generator.
- `packagePrefix` matches target conventions.
- `outputDirectory` stays within allowed boundaries.
- The `finance` extension is installed and supports the required API version.

### 25.4 Apply

The compiler receives an immutable snapshot. The generator is selected based on `target`. The validator receives the same snapshot along with the `finance` configuration.

### 25.5 Reload

If the user changes `maximumErrors`, the workbench can reload validation settings. If `language.version` or `target` changes during an active build, the current build keeps using the old snapshot while the next build uses the new snapshot.

### 25.6 Reproducibility

Build metadata records `schemaVersion`, language version, target, generator version, extension versions, and the configuration fingerprint. Secrets are never written to artifacts.

## 26. Self-Check Questions

1. What stages make up configuration implementation in a DSL?
2. Distinguish DSL source, tool configuration, project configuration, and runtime configuration.
3. Why should a typed configuration model be used?
4. What are common configuration sources?
5. How do precedence and merge policy differ?
6. How are objects, lists, `null`, and delete merged?
7. Why should provenance of effective values be retained?
8. How do parsing, binding, and validation differ?
9. How should missing, `null`, empty, and default values be distinguished?
10. When is cross-field validation used?
11. Why construct immutable configuration snapshots?
12. How do static and dynamic configurations differ?
13. How should failed reloads affect the currently running snapshot?
14. How do secret managers and redaction protect credentials?
15. What path traversal or SSRF risks can configuration introduce?
16. How do schema versioning and migrations support compatibility?
17. How do effective configuration fingerprints aid build reproducibility?
18. What test categories are needed for a configuration subsystem?

Configuration implementation is about establishing a clear contract among operators, projects, and framework components. When sources, types, precedence, validation, secrets, lifecycles, and reloading are managed consistently, DSL compilers, workbenches, and runtimes operate predictably, safely, and reproducibly.
