# DSL Product Packaging

A Domain-Specific Language (DSL) is typically developed alongside a compiler, runtime, libraries, plugins, and supporting tooling. When a project is ready to move from development to testing or production, the team needs to deliver a distribution unit that can be installed, configured, run, and upgraded consistently. That work is called **product packaging**.

Product packaging is the process of assembling source code or compiled artifacts, required runtimes, metadata, dependencies, default configurations, documentation, and version information into one or more structured packages. A package must clearly describe how to install, verify integrity, launch, update, and uninstall the product. For a DSL, the package must also ensure that the compiler, runtime, plugins, and language version are mutually compatible.

A good package allows the product to be handed off from development to operations or customers without depending on loose files on a developer's machine. It also forms the basis for reproducible builds, secure distribution, rollbacks, and lifecycle control. Packaging is therefore an integral part of building and deploying a product, not merely compressing a directory into a ZIP file.

## 1. What Is Product Packaging?

### 1.1. Concept

A package is a unit of distribution created from a software product or component. A package may contain:

- DSL sources or normalized models.
- Compiled artifacts such as bytecode, IR, or generated code.
- Runtime or runtime dependency information.
- Plugins and dependent libraries.
- A manifest describing the package.
- Default configuration and configuration schema.
- Documentation, licenses, and installation guides.
- Checksums, signatures, and build provenance metadata.

Not every package needs to contain all of these components. The exact contents depend on the recipient, deployment approach, and licensing model.

### 1.2. Distinguishing Build, Package, and Deploy

These three activities are related but have different goals:

| Activity | Goal | Example output |
|---|---|---|
| Build | Transform source into usable artifacts | Bytecode, generated source, IR |
| Package | Assemble artifacts and metadata into a distribution unit | ZIP, JAR, OCI image |
| Deploy | Place a package into an environment and configure it to run | Running release |

Building can produce multiple artifacts. Packaging selects and arranges them according to product layout. Deployment installs the package into a specific environment and wires up required configurations and services.

### 1.3. A Package Is Not a Workspace Copy

A development workspace often contains:

- Temporary files.
- Caches.
- Debug logs.
- IDE metadata.
- Test outputs.
- Local credentials.
- Intermediate build files.

These contents do not belong in a release product. Packages must be constructed from a controlled list of artifacts rather than archiving the entire working directory.

### 1.4. A Package Is a Delivery Contract

Package recipients need to know:

- What the package contains.
- Which runtime version is required.
- How to configure it.
- How to verify integrity.
- How to install and start it.
- How to upgrade and roll back.
- Which limitations or features are supported.

If this information is unclear, a package may install on the machine that built it yet fail in other environments.

## 2. Goals of DSL Packaging

### 2.1. Consistency

The same package should have identical contents whether installed on a developer machine, test machine, or production. Differences across environments should come from declared external configuration, not manual edits to the package.

### 2.2. Completeness

The package must include all artifacts and dependencies needed to deliver its advertised functionality. If the product requires a separate runtime or plugin, the manifest must clearly specify that requirement.

### 2.3. Reproducibility

It should be possible to recreate the package from locked sources, toolchains, dependencies, and build configuration. This aids incident investigation and release verification.

### 2.4. Integrity

Recipients must be able to verify that the package was not altered during storage or distribution using checksums and digital signatures.

### 2.5. Compatibility

The package must declare supported DSL, compiler, runtime, plugin API, and platform versions. Avoid installing a package onto an environment that fails requirements and only surfaces errors at runtime.

### 2.6. Operability

The package must support installation, configuration, observability, upgrades, and uninstallation through automatable workflows.

### 2.7. Maintainability

Artifacts, dependencies, licenses, and build provenance must be recorded so the organization knows which versions it operates and how to respond to vulnerabilities.

## 3. Components of a DSL Product

### 3.1. DSL Source

Sources may include:

- DSL files.
- Schemas and domain models.
- Rules, queries, or workflows.
- Code generation templates.
- Referenced resources.

Sources can be distributed to customers for customization, or kept internal when the product distributes runtime artifacts.

### 3.2. Compiled Artifacts

The compiler can produce:

- Serialized abstract syntax trees.
- Intermediate representation (IR).
- Bytecode.
- Generated source.
- Query plans.
- Optimization metadata.

Artifacts must be tagged with the corresponding compiler and format version.

### 3.3. Runtime

The runtime may be:

- A library embedded in an application.
- A standalone runtime service.
- An engine running in a container.
- A runtime module installed alongside the product.
- A hosted execution service.

The package must state clearly whether the runtime is bundled or provided externally.

### 3.4. Plugins and Extensions

Plugins can provide domain functions, validators, backends, data connectors, or editor features. A package can embed plugins, declare plugin dependencies, or instruct the installer to fetch them from a registry.

### 3.5. Dependencies

Dependencies include libraries, plugins, runtime components, native libraries, and external services. Distinguish dependencies bundled with the product from dependencies that must exist in the deployment environment.

### 3.6. Manifest

A manifest describes the package:

- Product ID and name.
- Version.
- Artifact entry point.
- DSL and runtime versions.
- Dependencies.
- Platform or architecture.
- Capabilities.
- Configuration and resources.
- Build metadata.

### 3.7. Configuration Schema

A configuration schema describes allowed parameters, data types, default values, constraints, and required fields. Secrets should be referenced from a secret provider rather than embedded in the package.

### 3.8. Documentation and Licenses

Packages can contain READMEs, release notes, licenses, third-party notices, operations guides, and migration notes. These help recipients understand usage rights and how to operate the product.

### 3.9. Test Artifacts

Test fixtures and smoke tests can be distributed with the package or in a separate verification bundle. Do not include full sensitive test datasets in production packages.

## 4. Packaging Models

### 4.1. Source Package

A source package contains DSL files and resources for the recipient to compile:

~~~text
orders-dsl-source/
  manifest.yml
  src/
    orders.dsl
    pricing.dsl
  schemas/
    order.schema.yml
  plugins.lock
  README.md
~~~

Advantages are ease of customization and inspection. The trade-off is that recipients need a compatible toolchain and may need source access.

### 4.2. Binary Package

A binary package contains compiled artifacts such as IR or bytecode. It reduces build requirements at installation time but depends on a compatible runtime.

### 4.3. Self-Contained Package

A self-contained package bundles the runtime and required dependencies. Users can install it without preparing separate components.

The advantage is deployment simplicity; drawbacks are larger package sizes, needing to update the runtime in every release, and managing licenses for bundled components.

### 4.4. Thin Package

A thin package contains only application artifacts and declares dependencies to be installed separately. This model reduces size but requires reliable dependency registries and resolution workflows.

### 4.5. Plugin Package

A plugin package contains only an extension for an existing host. It must declare host API version, dependencies, and capabilities.

### 4.6. Runtime Service Package

A runtime service can be packaged as a container image or binary service. The package typically includes the runtime, default configuration, and a health endpoint.

### 4.7. Workbench Distribution

Workbenches can be distributed as desktop apps, IDE extensions, or web services. UI components and server components may be packaged separately.

### 4.8. SaaS Product

With SaaS products, users do not receive runtime packages in the traditional way. The provider deploys the server, while customers may receive an SDK, CLI, plugin, or model package to interact with it.

### 4.9. Choosing a Model

| Need | Typically suitable model |
|---|---|
| Customers edit DSL themselves | Source package |
| Run compiled artifacts | Binary package |
| Simple installation, minimal external dependencies | Self-contained package |
| Extend an existing host | Plugin package |
| Deploy a standalone engine | Runtime service package |
| Provide a development environment | Workbench distribution |

## 5. Package Directory Structure

### 5.1. Reference Layout

A DSL package can be organized as follows:

~~~text
order-policy-2.4.0/
  manifest.yml
  artifacts/
    order-policy.ir
  runtime/
    runtime-requirements.yml
  plugins/
    commerce-extension.jar
  schemas/
    order-result.schema.json
  config/
    default.yml
    config.schema.json
  docs/
    README.md
    CHANGELOG.md
    MIGRATION.md
  licenses/
    LICENSE
    THIRD-PARTY-NOTICES.txt
  checksums/
    SHA256SUMS
~~~

This is an illustrative layout. Actual packages can use different layouts as long as the manifest clearly defines the location and meaning of each component.

### 5.2. Separating Source and Artifacts

If a product includes both source and binaries, place them in separate locations or create two packages. This helps control access rights, size, and distribution intent.

### 5.3. Excluding Unnecessary Files

Exclude:

- Caches and temporary files.
- Credentials.
- Development logs.
- IDE workspace state.
- Unnecessary test outputs.
- Old backup files.
- Unused dependencies.

### 5.4. Relative Paths

Packages should use relative paths or the runtime's resource lookup mechanisms. Avoid hardcoding build-machine paths because the package needs to run in other environments.

### 5.5. File Permissions

For packages containing scripts or executables, executable permissions must be set appropriately. Do not grant write permissions to all files when only read access is needed.

## 6. Product Manifest

### 6.1. Role

The manifest is structured metadata allowing installers and runtimes to understand the package without guessing from filenames.

### 6.2. Manifest Example

~~~yaml
product:
  id: com.example.order-policy
  name: Order Policy
  version: 2.4.0
  description: Rule set for order decisions

language:
  id: order-dsl
  version: 3
  artifactFormat: 2

runtime:
  id: dsl-runtime
  version: ">= 5.1 < 6.0"
  entrypoint: artifacts/order-policy.ir

dependencies:
  plugins:
    - id: com.example.dsl.commerce
      version: 1.8.2

platforms:
  - os: linux
    architecture: x86_64

configuration:
  schema: config/config.schema.json
  defaults: config/default.yml
~~~

This is a conceptual schema. A real system needs to specify types, required fields, version ranges, and how unrecognized metadata is handled.

### 6.3. Product ID

The product ID must be stable and unique within the registry or organizational scope. Display names can change without altering package identity.

### 6.4. Entry Point

The entry point specifies the artifact or module that the runtime should load first. It must reside within the package boundaries and be verified before execution.

### 6.5. Capabilities

A manifest can advertise capabilities such as query execution, rule evaluation, streaming, or plugin extensions. The runtime uses this information to determine whether the package fits the environment.

### 6.6. Manifest Version

The manifest schema itself needs a version. When the schema changes, installers must know how to read older versions or reject incompatible packages.

## 7. Product Versioning

### 7.1. Product Version

The product version identifies a release. It typically follows semantic versioning:

- `MAJOR`: incompatible changes.
- `MINOR`: backward-compatible feature additions.
- `PATCH`: backward-compatible bug fixes.

This is a common convention; the organization needs to clearly define the product's compatibility scope.

### 7.2. Independent Versions

A DSL product can have multiple versions:

- Product version.
- DSL language version.
- Compiler version.
- IR format version.
- Runtime version.
- Plugin API version.
- Plugin version.
- Schema version.

Do not assume they always increment together.

### 7.3. Compatibility Ranges

The manifest can declare supported ranges for runtime or plugin APIs. The installer must check actual versions before installing.

### 7.4. Pre-Release

Alpha, beta, or release candidate builds need distinct labels and should not be treated as stable releases unless policy permits.

### 7.5. Build Metadata

Build metadata can record commit, build number, or pipeline ID. It is useful for traceability, though it does not necessarily participate in version precedence ordering.

### 7.6. Do Not Reuse Versions

A published version should point to immutable content. If an artifact needs fixes, publish a new version rather than overwriting the old package.

## 8. Dependency Management

### 8.1. Direct and Indirect Dependencies

Direct dependencies are explicitly declared by the package. Indirect dependencies are pulled in by other libraries or plugins. Both must be known to manage compatibility and security.

### 8.2. Dependency Declarations

A manifest needs to declare:

- Package ID.
- Version or version range.
- Registry source.
- Required capabilities or modules.
- Whether it is required or optional.

### 8.3. Lockfiles

A lockfile records the exact resolved versions:

~~~yaml
dependencies:
  - id: com.example.dsl.commerce
    version: 1.8.2
    checksum: sha256:...
  - id: com.example.money
    version: 2.1.0
    checksum: sha256:...
~~~

With a lockfile, future builds can use the exact same dependency set rather than resolving newer versions over time.

### 8.4. Dependency Conflicts

Two plugins might require two incompatible versions of the same library. The package manager needs to resolve this through version constraints, isolation, or a clear error.

### 8.5. Optional Dependencies

Optional dependencies are only required when a specific capability is enabled. The runtime must check capability availability before invoking optional components.

### 8.6. Vendoring

Vendoring bundles dependencies directly inside the package. It supports offline installation and fixes contents, at the cost of increased size and security update responsibility.

### 8.7. Remote Dependencies

If the runtime downloads dependencies at startup, registries, checksums, timeouts, caching, and offline policies must be controlled. Never silently fetch the latest version in production.

## 9. Reproducible Builds

### 9.1. Concept

A reproducible build is the ability to produce identical artifacts from the same source, toolchain, dependencies, and defined build configuration.

### 9.2. Sources of Divergence

- Unpinned dependency versions.
- Timestamps embedded inside archives.
- Files packaged in non-deterministic order.
- Different locales or timezones.
- Different compiler versions.
- Environment variables affecting outputs.
- Generated IDs or random values.
- File paths dependent on the build machine.

### 9.3. Pinning the Toolchain

Explicitly record the compiler, runtime, package manager, and packaging tool versions. A fixed build container or toolchain image can be used.

### 9.4. Pinning Dependencies

Use lockfiles and checksums. Pin not only direct dependencies but also control transitive dependencies.

### 9.5. Normalizing Archives

To produce deterministic archives, normalize:

- File order.
- Timestamps.
- Permissions.
- Encoding.
- Unnecessary metadata.

### 9.6. Building from a Source Revision

Every package should reference a source commit or revision. Do not build from a workspace with uncommitted changes without recording it.

### 9.7. Comparing Artifacts

Build twice in clean environments and compare checksums. If they differ, investigate non-deterministic metadata or unpinned dependencies.

## 10. Build Pipeline for DSL Products

### 10.1. General Steps

~~~mermaid
flowchart TD
    A["Source DSL and Config"] --> B["Parse and Validate"]
    B --> C["Type and Semantic Checks"]
    C --> D["Compile or Generate"]
    D --> E["Resolve Dependencies"]
    E --> F["Assemble Package"]
    F --> G["Generate Manifest and SBOM"]
    G --> H["Checksum and Sign"]
    H --> I["Verify Package"]
    I --> J["Publish to Registry"]
~~~

### 10.2. Parsing and Validation

Verify syntax, schemas, types, and semantics before creating artifacts. A package should not contain models known to be invalid, unless the product is intended to distribute uncompiled sources.

### 10.3. Compile or Generate

Produce IR, bytecode, generated source, or corresponding artifacts. Outputs should be placed in a dedicated build directory.

### 10.4. Dependency Resolution

Resolve dependencies according to the manifest and lockfile. If required dependencies are missing or conflict, the pipeline must stop.

### 10.5. Assembly

Gather artifacts, resources, config schemas, documentation, and licenses into the package layout.

### 10.6. Metadata Generation

Generate the final manifest, SBOM, build provenance, and checksums. Metadata must accurately describe the actual packaged contents.

### 10.7. Verification

Verify that the archive opens, the manifest is valid, entry points exist, dependencies are complete, and signatures verify.

### 10.8. Publish

Push the immutable package to a registry or artifact repository. Only publish after verification steps succeed.

## 11. Package Formats

### 11.1. ZIP and TAR

ZIP and TAR suit packages containing many files, resources, and metadata. They are easy to distribute and extract across platforms.

### 11.2. JAR and Module Archives

If the compiler or runtime is JVM-based, JARs can hold classes, resources, and metadata. Multi-module packages can use a higher-level archive holding JARs and a manifest.

### 11.3. Native Packages

On some operating systems, products can be distributed via native installers or package managers. These formats can integrate permissions, services, and uninstallation.

### 11.4. OCI Container Images

Runtime services can be packaged as OCI images for deployment on container platforms. Images need immutable version tags or digests, entrypoints, health checks, and metadata.

### 11.5. WebAssembly Modules

A DSL runtime or plugin can be packaged as a WebAssembly module if the host supports it. Imports, exports, ABI, and runtime limits must be published.

### 11.6. Custom Package Managers

A DSL ecosystem may build its own package format to manage manifests, dependencies, plugins, and artifacts. Custom formats need documentation, schema versions, and validation tools.

### 11.7. Choosing a Format

Choose a format based on:

- Deployment platform.
- Installation and update capabilities.
- Dependency management approach.
- Offline requirements.
- Artifact size.
- Signing and verification approach.
- Integration with existing registries.

## 12. Multi-Platform Packaging

### 12.1. OS and Architecture

Native artifacts can depend on OS and CPU architecture. Manifests must advertise targets such as Linux x86_64, Linux ARM64, or Windows x64.

### 12.2. Cross-Compilation

Cross-compilation builds artifacts for a target different from the build host. Check toolchains, native libraries, and target ABIs.

### 12.3. Portable Artifacts

IR or bytecode can be more portable than native binaries if the runtime exists across platforms. However, plugins or native connectors can still introduce platform dependencies.

### 12.4. Platform Matrix

CI can build and test each target:

| Target | Build | Install test | Runtime smoke test |
|---|---|---|---|
| Linux x86_64 | Yes | Yes | Yes |
| Linux ARM64 | Yes | Yes | Yes |
| Windows x64 | Yes | Yes | Yes |
| macOS ARM64 | As supported | As supported | As supported |

Only publish targets that have been verified according to release policy.

### 12.5. Runtime Matrix

If a package supports multiple runtime versions, test combinations of DSL version, artifact format, runtime version, and plugin API. Large matrices can be narrowed to committed supported combinations.

## 13. Configuration and Environments

### 13.1. Do Not Hardcode Environment Configuration

Packages should include safe defaults, while endpoints, credentials, regions, and production resources are supplied at deployment time.

### 13.2. Configuration Schema

Configuration schemas should define:

- Field names.
- Data types.
- Required vs. optional.
- Default values.
- Min/max or patterns.
- Secret flags.
- Descriptions and examples.

### 13.3. Environment-Specific Config

Separate configurations can be used for development, staging, and production, but avoid creating different packages just because endpoints or secrets differ.

### 13.4. Secret Management

Do not embed passwords, API keys, certificate private keys, or tokens into packages. Use a secret manager, environment injection, or credential provider.

### 13.5. Configuration Precedence

Precedence order may include:

1. Default values inside the package.
2. Environment configuration files.
3. Environment variables.
4. Secret providers.
5. Permitted launch parameters.

Rules must be documented to prevent values from being unintentionally overridden.

### 13.6. Validate Before Running

Installers or runtimes should validate configuration before opening traffic. Configuration errors should state the field, reason, and fix without printing secrets.

## 14. Packaging DSL Runtimes

### 14.1. Embedded Runtime

An embedded runtime is linked or packaged inside a host application. The application package must include compatible runtime libraries and plugins.

### 14.2. Runtime Service

A runtime service runs standalone, receiving requests via an API or message queue. The package must describe ports, protocols, health checks, resource requirements, and scaling behavior.

### 14.3. Runtime Version

DSL artifacts must declare a runtime version or supported version range. The runtime should reject artifacts with incompatible formats using a clear error.

### 14.4. Runtime Dependencies

The runtime may require a JRE, native libraries, database drivers, or system packages. Identify which dependencies reside inside the image and which are supplied by the platform.

### 14.5. Runtime Plugins

If the runtime loads plugins dynamically, the manifest must lock plugin versions and verify API compatibility before starting.

### 14.6. Startup Validation

Before serving requests, the runtime can:

- Read the manifest.
- Verify artifacts.
- Check runtime version.
- Resolve plugins.
- Validate config.
- Load models and rules.
- Initialize dependencies.

If a required step fails, the service must not report healthy.

### 14.7. Graceful Shutdown

The runtime must stop accepting new requests, finish or cancel in-flight tasks according to policy, close connections, and release resources.

## 15. Compatibility and Schema Evolution

### 15.1. Compatibility Contract

Packages must describe:

- DSL language version.
- IR format version.
- Runtime API version.
- Plugin API version.
- Schema version.
- Platform requirements.

### 15.2. Backward Compatibility

A newer runtime can run older artifacts if it still supports prior formats and semantics. This must be tested, not merely inferred from version numbers.

### 15.3. Forward Compatibility

Newer artifacts running on older runtimes are generally hard to guarantee. If the runtime does not understand a new node or opcode, it must reject it with a clear diagnostic rather than ignoring it.

### 15.4. Migration

If a package includes schemas or state, a new release may require migration. Migrations need source version, target version, preconditions, and rollback procedures.

### 15.5. Deprecation

APIs or syntax slated for removal should have a warning period. Release notes must state the removal timeline and replacement path.

### 15.6. Avoid Unintended Automatic Dependency Upgrades

Installers should use locked versions or approved policies. Automatically fetching the newest dependency can alter package behavior without a new release.

## 16. Software Supply Chain Security

### 16.1. Package Integrity

Checksums like SHA-256 detect content tampering. Recipients need to verify checksums from a trusted source.

### 16.2. Digital Signatures

Digital signatures confirm a package was signed by the corresponding key and has not been modified since signing. Systems must protect private keys securely and maintain key rotation and revocation procedures.

### 16.3. Signing Pipeline

Only sign artifacts after build and validation complete. Signing permissions should be restricted to the release pipeline, and private keys must never be stored in source repositories.

### 16.4. SBOM

A Software Bill of Materials (SBOM) lists components and dependencies inside a package. SBOMs help identify whether a product uses libraries affected by vulnerabilities.

### 16.5. Build Provenance

Provenance records source revision, builder, pipeline, toolchain, and build parameters. It helps trace where and under what conditions a package was created.

### 16.6. Vulnerability Scanning

Scan dependencies and images to detect known vulnerabilities. Results must be evaluated by severity, exploitability, and release policy.

### 16.7. License Scanning

Dependencies may carry licenses with specific distribution or notice obligations. Packages must include third-party notices and comply with applicable terms.

### 16.8. Secret Scanning

Scan packages and repositories to catch credentials accidentally packaged. If a secret is detected, revoke the credential rather than merely deleting the file from the archive.

### 16.9. Untrusted Packages

Installers must verify signatures, registry sources, and checksums before installing. Never execute install scripts from untrusted packages.

## 17. Registries and Package Distribution

### 17.1. Package Registries

Registries store packages alongside metadata so users can discover, download, verify, and install them. They may be public registries, internal registries, or artifact repositories.

### 17.2. Immutable Artifacts

A published version should be immutable. If fixes are needed, publish a new version. Overwriting old packages breaks reproducibility and complicates investigations.

### 17.3. Tags and Channels

Registries can categorize packages:

- `stable`.
- `beta`.
- `candidate`.
- `long-term-support`.
- `internal`.

Tags can move according to policy, while versions and digests should identify immutable content.

### 17.4. Access Control

Publish, pull, and package administration permissions must be separated. Not every developer needs permission to publish production releases.

### 17.5. Replication and Mirrors

Organizations can mirror packages for deployment in internal networks or offline environments. Mirrors must preserve checksums, signatures, and origin metadata.

### 17.6. Retention

Retention policies specify how long packages and artifacts are stored. Keep enough versions to support rollbacks, audits, and support commitments.

### 17.7. Download Reliability

Large packages may need resumable downloads, caching, or chunking. Installers must verify checksums after downloads complete.

## 18. Installation, Upgrade, and Uninstallation

### 18.1. Installation

The installation process can:

1. Verify the package and signature.
2. Check platform and runtime requirements.
3. Resolve dependencies.
4. Validate configuration.
5. Install artifacts into managed locations.
6. Register services or plugins if needed.
7. Run smoke checks.
8. Record the installed version.

### 18.2. Upgrade

Upgrades need to determine:

- Which artifacts are replaced.
- Whether migrations exist.
- Whether the runtime needs a restart.
- Whether rolling upgrades are possible.
- Whether it is compatible with old data.

### 18.3. Atomic Installation

Where possible, install the new version into a separate directory and switch the active pointer after verification succeeds. This reduces the risk of partially replacing a running package.

### 18.4. Uninstall

Uninstalling a product must distinguish artifacts, user data, configuration, and logs. Do not delete operational or business data without an explicit policy.

### 18.5. Side-by-Side Versions

Multiple versions can be kept concurrently for rollback or migration. Ports, data directories, and plugin isolation must be managed so they do not conflict.

### 18.6. Migration Hooks

If a package supports pre-install or post-install hooks, hooks need contracts, timeouts, logging, and restricted permissions. Do not run arbitrary scripts with administrative privileges unnecessarily.

## 19. Environment Deployment and Configuration

### 19.1. Same Package Across Environments

A key principle is creating a package once and promoting the exact same artifact across development, staging, and production. Environment configuration is supplied externally.

### 19.2. Environment Overlays

Each environment can have an overlay configuration:

~~~yaml
environment: production
runtime:
  replicas: 3
  logLevel: INFO
connections:
  orderStore:
    credentialRef: secret://prod/order-store
~~~

### 19.3. Do Not Modify Packages After Build

If endpoints or secrets need changing, change deployment configuration. Modifying files inside a package invalidates checksums and provenance and causes environments to run different contents.

### 19.4. Deployment Descriptors

Deployment descriptors define resources, replicas, networks, volumes, health checks, and policies. They can be packaged separately so the same application package deploys across multiple environments.

### 19.5. Health and Readiness

Health checks confirm the process is alive. Readiness must confirm the runtime has loaded the package, required dependencies, and is ready to accept traffic.

### 19.6. Rolling and Blue-Green Deployments

For runtime services, rolling or blue-green deployments can be used. Check compatibility between the new version and existing data or in-flight messages.

## 20. Rollback and Recovery

### 20.1. Package Rollback

Rollback switches the active deployment back to a previous package version. This is straightforward when artifacts are immutable and data has not been destructively migrated.

### 20.2. Data Rollback

If a release altered schemas or state, rolling back code alone may not suffice. Reverse migrations, compatibility windows, or backup restoration may be needed.

### 20.3. Expand-Contract Migration

A safe strategy:

1. Add the new schema while still supporting the old schema.
2. Deploy a runtime that understands both.
3. Migrate data and consumers.
4. Confirm no old dependencies remain.
5. Remove the old schema in a later release.

### 20.4. Rollback Is Not Always Safe

If the new version created data that the old runtime does not understand, reverting can cause failures. Define rollback conditions and test them beforehand.

### 20.5. Recovery Artifacts

Retain packages, manifests, SBOMs, signatures, and release configurations so exact versions can be redeployed.

## 21. Offline and Air-Gapped Packaging

### 21.1. Internet-Isolated Environments

Some organizations deploy in internal networks or air-gapped environments. Packages must bundle or fetch from mirrors every required dependency.

### 21.2. Dependency Bundles

A bundle can be created containing:

- The main package.
- Dependent plugins and libraries.
- Runtime components.
- Signatures and checksums.
- SBOM.
- Installation documentation.

### 21.3. Offline Verification

Public keys or trust roots must be brought into the environment via trusted channels. Never bypass signature checks just because the installer cannot reach an external registry.

### 21.4. Security Updates

Offline environments still need workflows to import scanned and signed packages from a staging zone. Track versions and support lifetimes.

## 22. Documentation and Package Recipient Experience

### 22.1. README

A README should state:

- What the product does.
- Version and environment requirements.
- How to install.
- How to configure.
- How to run smoke tests.
- How to view logs.
- How to upgrade and roll back.
- Where to get support.

### 22.2. Release Notes

Release notes describe:

- New features.
- Fixed bugs.
- Breaking changes.
- Updated dependencies.
- Addressed vulnerabilities.
- Required migrations.
- Deprecated features.

### 22.3. Migration Guide

A migration guide must include source version, target version, conversion steps, affected data, preconditions, and rollback instructions.

### 22.4. Third-Party Notices

License notices must list third-party components according to distribution obligations. Do not assume all dependencies share the same license.

### 22.5. Runbooks

For runtime services, runbooks describe how to check health, inspect logs, troubleshoot errors, restart, scale, and recover.

## 23. Verifying Packages Before Release

### 23.1. Structural Checks

Verify that the archive opens, the manifest is valid, and all entry points exist.

### 23.2. Clean-Environment Installation

Create an environment free of accidental dependencies from the build machine. Install the package to catch missing files or libraries.

### 23.3. Smoke Tests

Run a minimal example through the runtime and verify basic output. Smoke tests do not replace full testing, but they catch common packaging mistakes.

### 23.4. Compatibility Tests

Test the package against all advertised supported runtimes and platforms.

### 23.5. Reproducibility Checks

Rebuild from the same revision and compare artifacts according to policy.

### 23.6. Signature Verification

Verify signatures and checksums using an independent tool or the real installer.

### 23.7. License and SBOM Checks

Verify that dependencies, license notices, and SBOM match the package.

### 23.8. Installation Lifecycle Tests

Exercise install, upgrade, rollback, and uninstall in a test environment. Verify user data is preserved according to policy.

### 23.9. Package Size

Track package size and major changes across releases. Sudden size increases may indicate duplicate dependencies, debug files, or unnecessary resources.

## 24. Example: Packaging a Rule DSL Product

Suppose the Order Policy product contains:

- DSL source describing rules.
- Compiler producing IR.
- Runtime evaluating IR.
- Commerce plugin providing tax calculation functions.
- Schemas describing inputs and outputs.

### 24.1. Source

~~~text
rule FreeShipping {
    when order.total >= 1000000 VND
    then shippingFee = Money.zero(VND)
}
~~~

### 24.2. Build

The pipeline parses and checks rules, resolves functions, validates schemas, and generates IR. The build records compiler version, DSL version, and source revision.

### 24.3. Package Layout

~~~text
order-policy-2.4.0/
  manifest.yml
  artifacts/
    order-policy.ir
  plugins/
    commerce-extension.jar
  schemas/
    order-input.schema.json
    decision-output.schema.json
  config/
    default.yml
    config.schema.json
  docs/
    README.md
    CHANGELOG.md
  licenses/
    THIRD-PARTY-NOTICES.txt
  checksums/
    SHA256SUMS
  sbom/
    sbom.json
~~~

### 24.4. Manifest

The manifest declares product ID, version 2.4.0, DSL version, IR format, runtime range, commerce plugin version, and entry point.

### 24.5. Installation

The installer verifies signatures, checks platform, resolves runtime, installs the package into a versioned directory, and validates configuration.

### 24.6. Startup

The runtime loads the manifest, checks IR format, loads plugins, connects configured dependencies, and reports readiness.

### 24.7. Upgrade

Release 2.5.0 may add new rules and a new output schema. The new package is installed side-by-side, runs smoke tests, and then shifts traffic. If schemas are compatible, rollback can revert to 2.4.0.

### 24.8. Traceability

When a decision has a bug, operators use the product version, package digest, rule revision, and plugin version to identify the exact artifacts that produced the decision.

## 25. Example: Packaging a DSL Plugin

A plugin adding a validator for workflows might have:

~~~text
workflow-validator-1.2.0/
  manifest.yml
  plugin/
    workflow-validator.jar
  docs/
    README.md
    CHANGELOG.md
  licenses/
    THIRD-PARTY-NOTICES.txt
  sbom/
    sbom.json
~~~

The manifest must declare:

- Plugin ID and version.
- Plugin API version.
- Host version range.
- Extension point `workflow.validator`.
- Dependencies.
- Required capabilities.
- Entry point.

The host only loads the plugin if versions are compatible and policy permits the capabilities. When upgrading a plugin, test both old and new validators on the same fixtures to detect diagnostic changes.

## 26. Packaging and Licensing

### 26.1. Product License

Packages can include license files or metadata specifying usage rights. For commercial products, installers may need to check entitlements.

### 26.2. Dependency Licenses

Third-party dependencies may require retaining copyright notices, providing source, or complying with distribution terms. Check every license.

### 26.3. Runtime License

The runtime may be licensed separately from the compiler or workbench. Manifests and documentation must clarify which components are included.

### 26.4. License Servers

If the runtime requires a license server, define behavior when the server is temporarily unreachable, how entitlements are cached, and how expiration is handled.

### 26.5. Do Not Embed Licensing Credentials

Do not put secret license keys inside public packages or repositories. Use appropriate issuance and credential-protection mechanisms.

## 27. Package Observability and Governance in Production

### 27.1. Package Identity in Telemetry

Logs and metrics should record product version, package digest, runtime version, and plugin set. This makes it possible to isolate errors by release.

### 27.2. Release Inventory

Organizations need to know which package version is running in which environment. Registries and deployment systems can supply this inventory.

### 27.3. Patch Management

When a dependency has a vulnerability, SBOMs identify affected packages. The patching process creates a new package, signs it, and deploys it per policy.

### 27.4. Retention and Audit

Retain artifacts and metadata long enough to support investigations, rollbacks, and audit requirements. Never delete a package referenced by an active deployment.

### 27.5. End-of-Life

When a version reaches end-of-support, announce timelines, risks, and upgrade paths. Runtimes can warn on or reject versions no longer allowed by policy.

## 28. Common Mistakes

### 28.1. Zipping the Entire Workspace

Packages containing caches, logs, temp files, and credentials increase size, security risk, and hurt reproducibility. Package from an explicit artifact list.

### 28.2. Missing Manifest

If installers must guess entry points, runtime versions, or dependencies from filenames, installation is error-prone and hard to automate.

### 28.3. Unpinned Dependencies

Today's build and next week's build may resolve different versions. Lockfiles and checksums keep results stable.

### 28.4. Packaging Secrets

Credentials inside archives can leak through registries, backups, or client machines. Secrets must be provided at deployment time.

### 28.5. Different Packages per Environment

Building separate packages for staging and production easily leads to uncontrolled drift. Promote the same artifact and vary external configuration.

### 28.6. Overwriting Published Versions

Modifying contents of an old version breaks immutability, checksums, and reproducibility. Publish a new version for any change.

### 28.7. Ignoring Runtime Compatibility

An artifact compiling successfully does not guarantee it runs on the target runtime. Verify format versions, plugin APIs, and platforms.

### 28.8. Not Testing Clean-Environment Installation

The build machine may accidentally supply dependencies the package omitted. Clean install tests catch this flaw.

### 28.9. Missing Rollback Plan

Upgrading a package can change schemas or state. Verify rollback feasibility before deploying.

### 28.10. Omitting SBOM and Provenance

When vulnerabilities emerge or origin investigations are needed, the organization will struggle to identify dependencies and builders of a package.

## 29. DSL Product Packaging Workflow

A practical workflow can include:

1. **Identify package type:** source, binary, self-contained, plugin, or runtime service.
2. **Identify recipients:** developers, customers, operators, registries, or deployment environments.
3. **Create artifact inventory:** sources, IR, runtime, plugins, schemas, resources, and documentation.
4. **Define the manifest:** product ID, version, entry point, compatibility, and capabilities.
5. **Pin the toolchain:** compiler, package manager, runtime, and build environment.
6. **Resolve dependencies:** use version constraints and lockfiles.
7. **Build artifacts:** parse, validate, compile, or generate.
8. **Assemble the package:** lay out files and strip unnecessary contents.
9. **Generate metadata:** manifest, SBOM, provenance, checksums, and notices.
10. **Sign the package:** use protected keys inside the release pipeline.
11. **Verify:** clean install, smoke test, compatibility, and signature verification.
12. **Publish:** push the immutable artifact to a registry.
13. **Promote:** deploy the same package across environments with environment-specific configuration.
14. **Monitor:** inventory, logs, metrics, versions, and vulnerabilities.
15. **Upgrade or roll back:** according to migration and compatibility policies.

## 30. Self-Assessment Questions

1. How does product packaging differ from building and deploying?
2. Which components can a DSL package contain?
3. How do source packages, binary packages, and self-contained packages differ?
4. Which fields should a manifest describe?
5. Why does product version differ from DSL version and runtime version?
6. How do lockfiles help reproducible builds?
7. Which factors cause two builds to produce different artifacts?
8. When are ZIP, JAR, OCI images, and WebAssembly modules appropriate?
9. Why should secrets never be embedded in packages?
10. What roles do checksums, digital signatures, SBOMs, and provenance play?
11. How do you promote the same package across multiple environments?
12. How does rolling back code differ from rolling back data?
13. What must offline packages contain or reference?
14. Why are clean installs and smoke tests needed before release?

## Conclusion

DSL product packaging is the process of turning sources, models, compiled artifacts, runtimes, plugins, dependencies, and metadata into an installable and operable unit of distribution. A reliable package requires a clear manifest, pinned versions and dependencies, a stable layout, configuration separated from environments, thorough documentation, and well-defined compatibility rules.

The release pipeline should produce reproducible artifacts, generate SBOMs and provenance, compute checksums, apply digital signatures, test in clean environments, and publish immutable packages to registries. During deployment, the exact same artifact should be promoted across environments using external configuration. Installation, upgrades, migrations, rollbacks, and uninstallation must all be designed as part of the package lifecycle. This ensures DSL products can be delivered, governed, and maintained consistently from developer machines to production.
