# Extension Ecosystem

A platform using a Domain-Specific Language (DSL) often needs more capabilities than the core runtime provides. A team may want to add custom types, functions, validators, connectors, actions, syntax modules, editor integrations, or deployment tools. If every feature required modifying and re-releasing the core engine, development velocity would slow down, teams would become tightly coupled, and the platform would struggle to serve diverse domains.

An **extension ecosystem** is the collection of extensions, plugins, packages, APIs, developer tools, registries, distribution workflows, and governance mechanisms that allow adding capabilities to a DSL platform under controlled contracts. It encompasses both technical components and lifecycle workflows: creating extensions, developing, testing, packaging, signing, publishing, discovering, installing, configuring, activating, upgrading, disabling, revoking, and retiring them.

For example, a workflow DSL platform might support the following extensions:

| Extension | Added Capability |
|---|---|
| PostgreSQL connector | Reads/writes data via a database adapter. |
| Payment action pack | Integrates controlled payment operations. |
| JSON Schema module | Declares and validates schemas. |
| Custom function library | Adds business-domain functions. |
| Editor plugin | Syntax highlighting, completion, and diagnostics. |
| Deployment adapter | Publishes definitions to a runtime environment. |
| Observability plugin | Exports traces, metrics, and audit events. |

A strong extension ecosystem enables modular platform evolution, yet every extension expands the compatibility, security, operational, and support surface. Therefore, extension lifecycle governance must clearly define API contracts, ownership, permissions, dependencies, versioning, trust, resource limits, and procedures for handling faulty or revoked extensions.

## 1. What is an extension ecosystem?

An extension ecosystem is an environment in which first-party or third-party developers can build and distribute extensions for a platform. The platform provides extension points and runtime contracts; extensions provide implementations or metadata to add capabilities.

### Extension

An extension is a unit of extensibility with an identity, version, manifest, dependencies, and one or more capabilities. It may contain code, DSL modules, schemas, configuration, editor assets, or an out-of-process adapter.

### Plugin

A plugin is typically an extension containing code loaded or invoked by the host runtime. A plugin may implement interfaces, listeners, function providers, task handlers, or connectors.

### Package

A package is the distribution unit. One package can contain multiple extensions, modules, or resources. A package manager handles versions, dependencies, signatures, and installation.

### Extension point

An extension point is a designated place where the host allows an extension to plug in, such as:
- Function registry.
- Type provider.
- Parser/grammar module.
- Validator.
- Workflow task handler.
- Connector.
- Serializer.
- Lifecycle listener.
- Diagnostic provider.
- Editor language service.

### Registry/catalog

The registry stores metadata and artifacts; the catalog helps developers search, view documentation, verify compatibility, and install extensions.

### Ecosystem governance

Governance determines who can publish, who reviews, which extensions are trusted, and how vulnerabilities, deprecations, and support are handled.

## 2. Why does a DSL platform need an extension ecosystem?

### Domain extensibility

A core DSL engine cannot anticipate every domain upfront. Extensions let commerce, finance, identity, or analytics teams add custom functions/types without stuffing everything into core.

### Decoupled release velocity

Connectors can release independently of the engine when the extension API is stable. Integration teams do not have to wait on a core release for every minor change.

### Shared capabilities

A well-built extension can be reused across many projects or tenants, reducing duplication and establishing shared standards.

### Fostering a developer ecosystem

Developers can build connectors, tooling, and libraries for specialized needs. A catalog, documentation, and compatibility policies make extensions discoverable and usable.

### Isolating responsibilities

The core preserves language semantics and platform lifecycle; extensions own specialized capabilities. This boundary clarifies ownership and support.

### Integration support

Applications routinely need databases, message brokers, cloud storage, identity providers, and monitoring. Connector extensions let the DSL interact with those systems through uniform contracts.

### Risk control

When extensions are governed via manifests, signatures, permissions, and resource quotas, the platform can assess risks before activation.

## 3. Types of extensions in a DSL platform

Not every extension needs to execute in-process code.

| Type | Examples | Runtime Behavior |
|---|---|---|
| Language module | Types, keywords, grammar productions. | Participates in parsing/type-checking. |
| Function library | Computational or domain functions. | Invoked by the evaluator. |
| Action/task handler | Workflow tasks or rule actions. | Executes operations. |
| Data connector | Databases, object storage, APIs. | Communicates with external systems. |
| Schema/validator pack | Schema types and validation rules. | Validates data. |
| Serializer/codec | JSON, Avro, custom binary. | Encodes/decodes data. |
| Policy pack | Security, governance, decision policies. | Enforces policies. |
| Editor extension | Completion, syntax highlighting, diagnostics. | Integrates with IDEs. |
| Build/deploy tool | Compiler adapters, deployment targets. | Participates in build/release. |
| Observability integration | Metrics, tracing, audit sinks. | Collects telemetry. |

### Code extensions

Code extensions may run in the same JVM or a separate process. Manage ABI/API compatibility, classloaders, resources, and trust.

### Declarative extensions

An extension might contain only schemas, metadata, or DSL definitions. It still needs version/dependency management, though it does not necessarily run arbitrary code.

### Remote extensions

A capability can be exposed via RPC/services. The host calls it through a protocol contract; isolation improves, though network, timeouts, authentication, and availability must be handled.

### Editor extensions

Editor plugins follow their own lifecycle with the host IDE/editor, running on developer machines or in a language server. Never assume an editor extension is authorized to access the production runtime.

## 4. Overall architecture of an extension ecosystem

A typical architecture comprises a developer workflow, registry, package manager, runtime host, and governance plane.

~~~mermaid
flowchart TD
    A[Extension developer] --> B[SDK and templates]
    B --> C[Build and test]
    C --> D[Package and sign]
    D --> E[Extension registry]
    E --> F[Catalog and resolver]
    F --> G[Install / approve]
    G --> H[Runtime extension host]
    H --> I[DSL engine capabilities]
    H --> J[Policy and permissions]
    K[Governance and security] --> E
    K --> H
    L[Telemetry and support] --> H
~~~

### Developer plane

Provides SDKs, templates, local test harnesses, documentation, and publishing workflows.

### Registry plane

Stores package artifacts, manifests, versions, signatures, compatibility metadata, and lifecycle statuses.

### Runtime plane

Resolves dependencies, loads extensions, registers capabilities, invokes implementations, and monitors health.

### Governance plane

Manages publisher identities, reviews, policies, permissions, vulnerabilities, revocations, and audits.

### Observability plane

Collects activation, execution, latency, failure, resource consumption, and version adoption data.

### Control plane and data plane

The control plane handles install/activate/configure/revoke operations. The data plane executes capabilities while the DSL runs. Separating the two avoids querying the registry on every function call.

## 5. Designing extension points and contracts

Extension points form the most critical boundary of the ecosystem. Unclear contracts cause plugins to couple to internal implementations.

### Public API

Expose only the interfaces required for extensions to work. Avoid exposing internal classes, mutable engine state, or unstable implementation details.

### Capability interfaces

Each extension point should specify input, output, error, lifecycle, and concurrency contracts.

Illustrative interface example:

~~~java
public interface DslFunctionProvider {
    String namespace();

    Collection<FunctionDescriptor> functions();

    FunctionResult invoke(
        FunctionCall call,
        EvaluationContext context
    );
}
~~~

### Stable contracts

Contracts must specify:
- Method signatures and type mappings.
- Thread-safety.
- Reentrancy.
- Timeouts/cancellation.
- Error models.
- Resource ownership.
- Version compatibility.
- Security principal/context propagation.

### Host-owned abstractions

Pass abstractions such as `EvaluationContext`, `ResourceResolver`, or `SecretProvider` rather than giving plugins access to the entire `ApplicationContext` or engine internals.

### Capability discovery

Extensions can declare capabilities in their manifests. The host determines which extensions satisfy the extension points required by a DSL definition.

### Optional capabilities

If a capability is optional, the runtime can disable the feature or emit a diagnostic. A missing optional capability should not crash startup without explanation.

### Contract tests

The host can supply a shared test suite for publishers to confirm extensions comply with interface, lifecycle, and error contracts.

## 6. Extension manifest

A manifest describes an extension and the conditions under which the host installs or activates it.

Illustrative manifest example:

~~~yaml
extension:
  id: com.example.payments.actions
  name: Payment Actions
  version: 2.3.1
  publisher: Example Integrations
  description: Workflow actions for payment operations

compatibility:
  engine: ">=5.4.0 <6.0.0"
  extensionApi: "4"
  language: ">=2.0 <3.0"

capabilities:
  - workflow.action
  - function.provider

dependencies:
  - id: com.example.core.money
    version: "3.2.0"

permissions:
  - network:payments.example.test
  - secret:payments-api-key

entrypoint:
  type: java-service
  class: com.example.payments.PaymentExtension
~~~

Actual manifests depend on the registry and packaging format, but should cover these metadata groups:

- Extension ID and version.
- Publisher/owner.
- Description, docs, and support URL.
- Engine/API/language compatibility.
- Capabilities/extension points.
- Dependencies.
- Permissions.
- Entrypoint or artifact type.
- Signature/provenance.
- Resource requirements.
- Lifecycle status.
- License and support policy.

### Stable extension ID

IDs should belong to a publisher-owned namespace. Never reuse an ID for an unrelated package.

### Manifest schema version

The manifest format needs its own version so the package manager knows how to parse it. Do not confuse the manifest schema version with the extension package version.

### Manifest validation

Validate required fields, version syntax, dependency ranges, permission declarations, and entrypoints prior to publishing/installing.

### Metadata trust

Descriptions or URLs from publishers are untrusted data. Never execute manifest contents as code; all permissions must be checked against policy.

## 7. Extension discovery and registries

The registry serves as the distribution source for artifacts and metadata.

### Private registries

Organizations can host internal registries to control which extensions are allowed.

### Public registries

Public catalogs let external publishers register and distribute extensions. They require review, moderation, signing, and vulnerability policies.

### Federated registries

A package manager may resolve across multiple registries by priority/trust domain. Protect against dependency confusion and namespace collisions.

### Search/catalog

Catalogs should support searching by capability, DSL version, engine compatibility, publisher, category, license, and support status.

### Artifact storage

Artifacts should be immutable, carrying content hashes, signatures, and provenance metadata. Never overwrite an existing version.

### Registry availability

Runtimes with installed extensions should not depend on an online registry for every invocation. Registries are generally needed only during install/upgrade/metadata refresh; cached artifacts are verified and pinned.

### Revocation feeds

Registries can broadcast package revocations due to compromise or policy violations. Hosts must receive and enforce them per policy.

## 8. Dependency resolution

Extensions may depend on other extensions or modules.

Examples:
- Payment Actions requires Money Types.
- Money Types requires Decimal Utilities.
- Editor Extension requires Language Server API.

### Dependency graph

The resolver constructs a graph and determines install/initialization ordering. Detect cycles, missing packages, and version conflicts.

### Version ranges

Dependencies can specify exact versions or ranges. Exact pinning improves reproducibility; ranges facilitate updates but require lockfiles.

### Lockfiles

Lockfiles record resolved versions and hashes. Dev, CI, and production should use the exact same resolved graph.

### Transitive dependencies

If A depends on B and B depends on C, the resolver must ensure C is compatible with both the host and other extensions.

### Optional dependencies

An extension may support optional capabilities. Manifests must mark them clearly, and the runtime should degrade gracefully when the package is absent.

### Dependency isolation

Some hosts allow multiple versions of the same library inside separate classloaders. Otherwise, the resolver must select a single compatible version or reject conflicts.

### Deterministic resolution

Given the same manifest, lockfile, and registry snapshot, resolution must yield the exact same dependency graph. Do not let registry response ordering determine package selection.

## 9. Packaging and distributing extensions

Packages need consistent structure and installation rules.

### Package contents

A package may include:
- Manifest.
- JAR/WASM/container artifact or remote endpoint descriptor.
- DSL modules/grammar.
- Schemas and metadata.
- Documentation and examples.
- Licenses/notices.
- Signatures and checksums.
- Contract test reports.

### Reproducible packages

Identical source, dependency locks, and build tool versions should yield artifacts with stable hashes when reproducible builds are required.

### Artifact signing

Publishers sign artifacts/manifests. Hosts verify signatures against a trust store prior to installing or activating.

### Checksums

Checksums detect artifact tampering or corruption in transit. They do not replace signatures, as checksums alone do not verify publisher identity.

### Package layout

Package formats should be versioned and enforce path constraints to prevent zip-slip attacks or writing outside the installation directory.

### Installation staging

Extract into a staging area, validate manifest/dependencies/signatures, and then atomically promote to the installed state. Never load partially written packages.

### Offline installation

Organizations can mirror artifacts and signatures for air-gapped environments. Verify mirror provenance.

## 10. Extension lifecycle

Extensions have their own lifecycle that must coordinate with the engine lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> BUILT
    BUILT --> VALIDATED
    VALIDATED --> PUBLISHED
    PUBLISHED --> INSTALLED
    INSTALLED --> CONFIGURED
    CONFIGURED --> ACTIVE
    ACTIVE --> DISABLED
    DISABLED --> ACTIVE
    ACTIVE --> DEPRECATED
    DEPRECATED --> RETIRED
    INSTALLED --> UNINSTALLED
    DISABLED --> UNINSTALLED
    ACTIVE --> REVOKED
    REVOKED --> UNINSTALLED
~~~

States may include:

| State | Meaning |
|---|---|
| Draft | In development. |
| Built | Artifact has been built. |
| Validated | Passed manifest/contract/security checks. |
| Published | Available in registry/catalog. |
| Installed | Artifact is present on the host. |
| Configured | Required configuration/secrets supplied. |
| Active | Capabilities registered and invocable. |
| Disabled | Activation temporarily paused. |
| Deprecated | Discouraged for new deployments. |
| Revoked | Revoked due to security/policy. |
| Retired | Support ended. |
| Uninstalled | Artifact removed from host. |

### Published does not mean active

An extension may be published without being installed or approved in a given environment. Separating states prevents automatically running every package in the registry.

### Activation

Activation resolves dependencies, verifies permissions, initializes resources, and registers capabilities. If any step fails, activation must roll back.

### Disable

Disabling stops accepting new invocations. In-flight invocations must drain or cancel per policy.

### Uninstall

Only uninstall when no active executions or dependencies require the extension. Artifacts may need retention for replay or auditing.

### Revocation

Revocation can be urgent. The host must block new invocations immediately, handle in-flight operations according to severity, and record audit logs.

## 11. Plugin initialization and shutdown

Plugins may need to initialize resources at host startup.

### Lifecycle hooks

A plugin API may define:
- `validateConfiguration`
- `initialize`
- `start`
- `health`
- `stop`
- `close`

### Initialization ordering

Dependency plugins must be ready before consumer plugins. The resolver builds a topological order if the dependency graph is acyclic.

### Partial failure

If plugin initialization fails after opening connections, the host must trigger cleanup for already initialized parts. Plugins should implement idempotent `close`.

### Shutdown ordering

Shut down in reverse dependency order: consumers stop before providers. The host stops dispatching new calls, drains in-flight invocations, and only then closes resources.

### Hot reload

If plugin reload is supported, the host creates a new generation, checks health, performs an atomic switch, and drains the old generation. Never unload classloaders while threads or listeners hold references.

### Thread ownership

Plugins should not spawn unmanaged background threads. Any threads created must register with the lifecycle and terminate during `stop`/`close`.

### Resource ownership

The host must clarify which resources are owned by plugins, which are host-injected, and who is responsible for closing them.

## 12. Permission model and capability security

Extensions need permissions to perform tasks. Plugins must not receive unrestricted process access by default.

### Least privilege

Grant only the minimum permissions required. For instance, a connector should access only a designated database schema or network host.

### Capability declarations

Manifests declare required capabilities and permissions. Administrators or policy engines decide whether to grant them.

### Runtime enforcement

Permissions must be enforced at runtime. Manifest metadata is merely a request—it does not create a security boundary on its own.

### Secret access

Plugins receive secrets via a scoped `SecretProvider`, never by reading the entire environment or config store. Secrets must never appear in logs, diagnostics, or packages.

### Network egress

Restrict hosts/ports or service identities that plugins may connect to.

### Filesystem

If a plugin needs file access, grant specific paths/volumes and restrict read/write privileges. Avoid whole-filesystem access.

### Tenant context

An extension executing for a tenant must receive an authenticated tenant context. Never trust an arbitrary tenant ID inside payloads.

### Admin capabilities

Permissions to publish, install, activate, disable, and revoke must be separated from invocation permissions. Developers should not automatically be allowed to activate packages in production.

## 13. Sandboxing and isolation

When extensions come from multiple publishers, isolation becomes critical.

### In-process plugins

Plugins run in the same process as the engine, enabling fast calls and tight integration. However, uncontrolled plugins can access JVM/process resources and crash the host.

### Classloader isolation

Dedicated classloaders separate dependency versions and can support unloading. They are not a complete security sandbox because plugins still share the same process and can call dangerous APIs if accessible.

### Separate processes

Running extensions in separate processes strengthens isolation. The host communicates over RPC/IPC and can enforce CPU/memory limits at the process/container level.

### WASM/runtime sandboxes

Runtime sandboxes can constrain imports, memory, and execution fuel. Inspect all exposed host functions and capabilities carefully.

### Container isolation

Containers restrict filesystem, network, CPU, and memory at the OS/orchestrator level. Containers alone do not eliminate supply-chain risks or kernel escapes.

### Trust tiers

Extensions can be tiered:
- First-party reviewed.
- Organization-approved.
- Verified publisher.
- Untrusted/experimental.

Trust tiers determine deployment models, permissions, and approval requirements.

### Failure isolation

An extension timeout or crash must not bring down the entire engine. The host needs timeouts, circuit breakers, bulkheads, and health states.

## 14. Runtime invocation contract

When the DSL invokes an extension, the host needs a uniform invocation contract.

An invocation context may contain:
- Extension ID/version.
- Capability/function name.
- Execution/trace/correlation ID.
- Tenant and security principal.
- Input schema/version.
- Deadline and cancellation token.
- Resource budget.
- Locale/timezone if needed.
- Transaction context per policy.

### Input validation

The host validates arguments against the function descriptor before calling the plugin. Plugins should also validate boundaries if invoked directly by multiple hosts.

### Output contract

Outputs need explicit types/schemas and size limits. Do not return arbitrary non-serializable objects across boundaries.

### Error model

Distinguish validation errors, business errors, transient dependency errors, timeouts, cancellations, and plugin defects. Stable error codes enable accurate retry policies.

### Idempotency

Operations with side effects can accept an idempotency key. Retries must not produce duplicate payments, orders, or messages.

### Timeouts

The host propagates deadlines and enforces timeouts. Plugins must respect cancellation; hosts must still handle unresponsive plugins.

### Retries

Retry only errors classified as transient and operations that are idempotent or governed by an idempotency contract. Never retry all exceptions blindly.

### Observability

Record invocation count, duration, result category, extension version, and resource usage. Avoid logging inputs containing secrets/PII.

## 15. Extension and DSL language integration

An extension can add syntax or semantics to the DSL.

### Function providers

Extensions register function names, parameter types, return types, purity, side-effect classifications, and documentation.

### Type providers

Extensions register custom types or type aliases. Type identities must be namespaced to prevent collisions.

### Grammar modules

If an extension adds syntax, check for grammar conflicts, language version alignment, and parser compatibility.

### Validator providers

Extensions can supply validation rules for domain-specific schemas. Validation should be deterministic and adhere to diagnostic contracts.

### Workflow actions

Action handlers execute tasks. Specify retries, timeouts, compensation, idempotency, and result schemas.

### Imports/dependencies

Definitions must declare module dependencies or version ranges. The runtime should not search arbitrarily for functions by name without explicit dependency declarations.

### Static analysis

The compiler needs function metadata to check side effects, async behavior, allowed contexts, and type compatibility.

### Documentation metadata

Functions/types should carry descriptions, examples, parameter docs, and deprecation metadata for IDE/editor display.

## 16. Versioning and compatibility for extensions

Extensions must stay compatible with host APIs and language versions.

### Extension version

Package versions identify extension contents. Publishing a new version must never overwrite an existing artifact.

### Extension API version

The host may expose a dedicated API version. Extension manifests declare supported versions/ranges.

### Engine compatibility range

Manifests declare supported engine versions. The resolver checks compatibility before install/activation.

### Language compatibility

If an extension registers syntax/functions, declare compatible language versions/profiles.

### Dependency locks

An extension package should pin or lock its dependency graph for reproducible activation.

### API evolution

Adding optional methods can still break implementations if interfaces force overriding. Use default methods, capability interfaces, or versioned SPIs.

### Deprecation

The host announces deprecated extension APIs, providing replacements and removal timelines.

### Compatibility test matrix

CI should test extensions against all supported host versions rather than compiling only against the current version.

## 17. Security and supply chain

Extensions can introduce third-party code or dependencies, making supply-chain governance essential.

### Publisher identity

Publishers must hold verified identities and publishing rights within assigned namespaces.

### Artifact signatures

Sign packages and verify signatures prior to installation. Support key rotation and revocation.

### SBOM

A Software Bill of Materials lists dependencies to evaluate vulnerabilities and licenses.

### Vulnerability scanning

Scan packages/dependencies, secrets, malware patterns, and known CVEs. Tie scan results to artifact hashes.

### Provenance

Record source repository, commit, build system, workflow, and signer. Policies may require builds from trusted pipelines.

### Dependency confusion

Private package names must never resolve accidentally from public registries. Registry priorities and namespace ownership must be explicit.

### Typosquatting

Catalogs can flag packages whose names closely resemble popular extensions or come from unverified publishers.

### Revocation response

When an artifact is compromised, the host must block installs/activations, raise alerts, identify affected instances, and audit actions.

### License compliance

Package manifests need license metadata and policy checks prior to publish/deployment.

## 18. Extension governance and approval workflows

Not every extension is cleared to run automatically in every environment.

### Publisher onboarding

Verify publisher identity, namespace, contact info, signing keys, and support commitments.

### Review

Reviews may cover code/security reviews, API contracts, permissions, dependencies, licenses, and documentation.

### Environment policies

Dev may allow experimental extensions; staging requires verified ones; production permits only approved publishers or specific packages.

### Approval separation

Extension authors should not necessarily approve or activate their own extensions in production. Separation of duties lowers risk.

### Policy-as-code

Policies can be declared programmatically: allow only extensions with valid signatures, zero critical vulnerabilities, engine compatibility, and no excessive permissions.

### Audit trails

Log publishers, reviewers, approvers, package hashes, install/activation timestamps, permission grants, and revocations.

### Emergency disable

Operators need a fast way to disable/revoke an extension during incidents. This action requires auditing and assessment of impacts on running executions.

## 19. Developer experience and SDK

A thriving ecosystem empowers developers to build compliant extensions cleanly.

### SDK

The SDK provides:
- Extension interfaces.
- Manifest models/schemas.
- Local runtime harness.
- Test utilities.
- Logging/metrics/tracing adapters.
- Secret/resource abstractions.
- Compatibility helpers.
- Packaging/publishing commands.

### Templates

Templates scaffold new extensions with standard layouts, sample capabilities, tests, and documentation.

### Local development

Developers can load extensions into a local engine, test DSL samples, and inspect diagnostics prior to publishing.

### Hot reload in development

Reloading may be supported in dev environments to shorten feedback loops. Production activation still requires formal versioning/approval contracts.

### Documentation

Every extension should document its purpose, supported versions, permissions, configuration, examples, error behavior, limits, and support policy.

### Samples

Samples must use synthetic data without credentials or production endpoints.

### Debugging

The SDK can provide trace contexts, local invocation inspectors, and structured error reports. Never log sensitive payloads by default.

### Compatibility tooling

A CLI can verify manifests, dependencies, API compatibility, and package signatures before publishing.

## 20. Testing and certification for extensions

Hosts should provide a contract test suite to minimize plugin defects.

### Manifest validation

Verify ID, version, entrypoint, dependency ranges, capabilities, and permission declarations.

### Contract tests

Confirm plugins correctly implement interfaces, input/output schemas, lifecycles, and error contracts.

### Lifecycle tests

Verify `initialize`/`start`/`stop`/`close`, partial failures, and idempotent cleanup.

### Concurrency tests

Execute parallel invocations to detect thread-safety bugs, shared state issues, and races.

### Timeout/cancellation tests

Confirm plugins honor cancellation and do not leak resources indefinitely.

### Resource tests

Measure CPU, memory, threads, connections, and output size against quotas.

### Security tests

Verify permission enforcement, secret redaction, tenant isolation, path/network restrictions, and untrusted inputs.

### Compatibility tests

Run extensions across all officially supported host/API versions.

### Failure injection

Simulate unavailable dependencies, timeouts, malformed responses, and plugin crashes to test host isolation.

### Certification status

Registries can store certification results tied to artifact hashes. Changing an artifact invalidates prior certifications.

## 21. Ecosystem observability and operations

Governing an ecosystem requires knowing which extensions are running and how they behave.

### Registry metrics

Track publish counts, download/install counts, version adoption, and revoked artifacts.

### Runtime metrics

Track invocation counts, latency, error rates, timeouts, resource consumption, and active instances per extension version.

### Health

Extensions can expose health status. The host aggregates this into capability health without necessarily marking the entire engine unhealthy when an optional extension fails.

### Dependency visibility

Dashboards can visualize dependency graphs and blast radius when a package is revoked or upgraded.

### Usage inventory

List which definitions import an extension, which tenants/environments have it active, and which versions are pinned.

### Support telemetry

Collect errors with correlation IDs and extension versions for publisher/operator investigation. Apply redaction to sensitive data.

### Alerting

Alert when extensions enter crash loops, timeouts spike, queues back up, revoked packages are invoked, or end-of-support versions remain active.

## 22. Upgrade, disable, uninstall, and retirement

The extension lifecycle continues well past activation.

### Upgrade

Upgrading resolves the new version and checks compatibility, dependencies, and permission diffs. Stage, validate, and then atomically activate.

### Side-by-side versions

Multiple versions can be installed concurrently if classloader/runtime isolation permits. Definitions must pin explicit versions to avoid ambiguous selection.

### In-flight invocations

During an upgrade, active invocations can finish on the old generation while new invocations route to the new generation. Drain the old generation before freeing resources.

### Disable

Disabling blocks new invocations while keeping the package installed for re-enabling. Dependent definitions may need pausing.

### Uninstall

Uninstalling must check dependent packages, active definitions, and persisted executions. Never delete artifacts required for replay or auditing.

### Retirement

Retired versions stop accepting new installs while remaining archived for historical reads. Define retention policies.

### Rollback

Rollback shifts the active pointer back to the prior version if dependencies/host remain compatible. If migrations altered persisted state, maintain compatibility or reverse migrations.

## 23. Multi-tenancy and the extension ecosystem

A multi-tenant platform must govern extensions per tenant and environment.

### Shared extensions

An extension shares code/runtime while scoping execution context and data access per tenant.

### Tenant allowlists

Tenants may only use admin-approved extensions. Never let tenants install arbitrary high-privilege packages independently.

### Tenant configuration

Configurations/secrets can vary by tenant. Secret providers require per-tenant scoping and auditing.

### Resource quotas

Enforce CPU/memory/invocation/concurrency quotas per extension and tenant to prevent noisy neighbors.

### Version pinning

Tenant A can run extension v2 while Tenant B runs v3 during migrations if the host supports side-by-side execution.

### Offboarding

When a tenant leaves, handle secrets, configs, execution history, package activations, and data retention per policy.

### Cross-tenant isolation

Extensions must never use cache keys or shared mutable state that leaks one tenant's data to another.

## 24. Ecosystem catalog and extension selection experience

The catalog helps users select the right extension.

An extension page should display:
- Name, ID, publisher, and description.
- Capabilities provided.
- Supported engine/language/API versions.
- Required dependencies and permissions.
- Current version, release history, and changelog.
- License, support level, and maintenance status.
- Signature/verification status.
- Security scan/certification status.
- Documentation, examples, and known limitations.
- Usage/deprecation details if the viewer is authorized.

### Search by capability

Users often search for "database connector" or "schema validator" rather than knowing package IDs. Catalogs should support categories and tags.

### Compatibility filters

Display or highlight extensions compatible with the user's current project/engine.

### Permission review

Before installation, show requested permissions and reasons. Administrators can approve or reject.

### Publisher trust

Clearly distinguish verified publishers, first-party, and community extensions. Trust badges must rest on verified checks.

### Install previews

Show which dependencies will be installed, which versions will change, and which capabilities will be registered.

## 25. Example: registering a function extension for a DSL

An extension can supply functions to an expression language.

Descriptor:

~~~java
public record FunctionDescriptor(
    String qualifiedName,
    List<TypeRef> parameters,
    TypeRef returnType,
    boolean pure,
    String description
) {}
~~~

Provider:

~~~java
public final class MoneyFunctions implements DslFunctionProvider {

    @Override
    public String namespace() {
        return "money";
    }

    @Override
    public Collection<FunctionDescriptor> functions() {
        return List.of(
            new FunctionDescriptor(
                "money.round",
                List.of(TypeRef.decimal(), TypeRef.integer()),
                TypeRef.decimal(),
                true,
                "Round a decimal amount to the requested scale"
            )
        );
    }

    @Override
    public FunctionResult invoke(
            FunctionCall call,
            EvaluationContext context) {
        // Validate arguments and return a typed result.
        throw new UnsupportedOperationException("Illustrative API");
    }
}
~~~

### Registration

The host reads the manifest, checks API compatibility, instantiates the provider, validates descriptors, and registers functions under the namespace.

### Static type checking

The compiler uses descriptors to check argument counts/types and return types before runtime.

### Runtime invocation

The evaluator invokes the function with a context containing deadlines, principal, and resource budgets. Providers should not reach into global application state directly.

### Purity metadata

Pure functions can be cached or constant-folded if semantics allow. Functions with side effects must declare so explicitly so optimizers do not reorder evaluation.

### Error behavior

Functions must return stable error codes for invalid inputs, dependency failures, and timeouts. Never surface stack traces or secrets in user-facing diagnostics.

## 26. Common pitfalls in ecosystem governance

**Exposing too many internal APIs.** Plugins couple to implementation details and break when the engine upgrades. Only expose SPI/APIs covered by compatibility policies.

**Lacking a standard manifest.** The host cannot track dependencies, permissions, or version ranges. Use a versioned manifest schema.

**Auto-loading every plugin.** Presence in a registry does not equate to trustworthiness. Enforce approvals, signatures, and activation policies.

**Treating classloaders as security sandboxes.** Classloaders isolate dependencies but do not restrict process privileges. Use process/WASM/container isolation when threat models require it.

**Neglecting resource ownership.** Plugins leave dangling threads or connections after shutdown. Lifecycle contracts must enforce cleanup and resource registration.

**Granting extensions full application context.** Creates tight coupling and excessive privilege. Inject scoped capability abstractions under least privilege.

**Not pinning dependencies.** The runtime resolves different packages over time. Use lockfiles and immutable artifacts.

**Skipping concurrency testing.** Plugins may pass single-threaded tests yet break when multiple executions share an instance. Run concurrency contract tests.

**Unconditionally retrying side effects.** Payments or actions may execute twice. Require idempotency keys and retry classifications.

**No revocation mechanism.** Compromised packages keep loading. Registries and hosts need emergency disable and auditing.

**Not tracking consumer usage.** Impossible to tell which definitions rely on an outdated extension. Maintain a dependency inventory.

**Uninstalling while executions depend on it.** Long-running workflows may fail to resume. Retain artifacts and check dependencies before uninstalling.

**Not separating dev/staging/prod policies.** Experimental extensions may get activated in production. Enforce trust tiers and environment approvals.

**Catalogs showing only names and versions.** Users cannot assess permissions, compatibility, or support. Expose rich metadata.

## 27. Process for building and governing extensions

A practical process includes:

1. **Define extension points:** functions, types, actions, connectors, validators, editors, or tooling.
2. **Design contracts:** interfaces, types, lifecycle, errors, concurrency, and resource ownership.
3. **Create SDK/templates:** manifest schemas, local harnesses, samples, and test utilities.
4. **Develop extensions:** isolated implementations and versioned dependencies.
5. **Write contract tests:** behavior, lifecycle, timeouts, security, and compatibility.
6. **Build packages:** reproducible artifacts, SBOMs, checksums, and signatures.
7. **Validate packages:** manifests, dependencies, licenses, vulnerabilities, and policies.
8. **Publish to registry:** immutable versions and provenance.
9. **Review/approve:** verify publishers, permissions, and support commitments.
10. **Install in staging:** resolve lockfiles, verify artifacts, and activate in test environments.
11. **Promote to production:** approvals, canary/rollouts, and monitoring.
12. **Operate:** track invocations, health, resources, errors, and consumer usage.
13. **Upgrade/disable:** version pinning, draining, rollbacks, and migrations.
14. **Deprecate/retire:** announce, track usage, retain required artifacts, and perform controlled uninstalls.

## 28. Pre-approval checklist for extensions

Before permitting an extension to run in an environment, verify:

- Are extension ID, publisher, and owner authenticated?
- Does the manifest match the schema version with complete metadata?
- Does the artifact have valid signatures/hashes and provenance?
- Are engine, language, and extension API versions compatible?
- Does the dependency graph resolve deterministically without conflicts?
- Do permissions follow least privilege and get enforced at runtime?
- Are secrets provided via scoped providers?
- Does the plugin pass contract, lifecycle, and concurrency tests?
- Are timeouts, cancellation, retries, and idempotency defined?
- Do resource quotas and isolation fit the threat model?
- Have SBOM, vulnerability scans, and license reviews completed?
- Is there an owner/support contact and documentation?
- Are upgrade, disable, revoke, and rollback procedures in place?
- Can dependent definitions and tenants be queried?
- Do audits, metrics, and alerts tag extension IDs and versions?

## 29. Expected deliverables from designing an extension ecosystem

A complete extension ecosystem typically provides:

- **Extension model:** plugins, language modules, function libraries, actions, connectors, validators, and tooling.
- **Extension points:** public APIs/SPIs, capability descriptors, lifecycle hooks, and contract tests.
- **Manifest/package format:** identity, version, dependencies, permissions, entrypoint, signature, and support metadata.
- **Registry/catalog:** discovery, immutable artifacts, search, compatibility filters, and revocation.
- **Dependency management:** graph resolution, version ranges, lockfiles, and deterministic installs.
- **Lifecycle state machine:** draft, build, validate, publish, install, configure, activate, disable, revoke, retire, and uninstall.
- **Runtime invocation contract:** context, input/output schemas, errors, deadlines, cancellation, and idempotency.
- **Security/isolation:** least privilege, secret scoping, sandbox/process boundaries, signatures, and supply-chain checks.
- **Governance:** publisher onboarding, reviews, approvals, environment policies, audits, and emergency responses.
- **Developer experience:** SDK, templates, local harnesses, docs, examples, and debugging tools.
- **Quality certification:** contract, lifecycle, concurrency, resource, security, and compatibility tests.
- **Operations:** telemetry, health, usage inventories, upgrades, rollbacks, deprecations, and retention.
- **Multi-tenancy:** tenant allowlists, config/secret isolation, quotas, and version pinning.

An extension ecosystem transforms a DSL platform into a foundation adaptable to many domains and external systems. To preserve stability, extensions must build on versioned public contracts, ship as immutable artifacts, resolve dependencies deterministically via lockfiles, and explicitly declare capabilities/permissions. The host must govern the lifecycle from publish to activation, invocation, upgrade, disablement, and retirement while enforcing least privilege, isolation, timeouts, resource quotas, and revocation. When registries, SDKs, contract tests, provenance, governance, and observability are designed cohesively, developers can share capabilities while the platform maintains compatibility, security, and operational control across the entire extension lifecycle.
