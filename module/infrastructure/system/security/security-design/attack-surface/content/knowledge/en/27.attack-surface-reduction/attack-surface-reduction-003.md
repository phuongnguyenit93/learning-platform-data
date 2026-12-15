# Remove unused dependency: eliminating unnecessary components

**Remove unused dependency** is the practice of identifying and removing packages, libraries, modules, plugins, SDKs, or build components that are no longer necessary for an application and its release process. Each dependency adds source code, maintainers, release processes, installation privileges, transitive dependencies, and execution capability during build or runtime. An unused dependency can still expand the attack surface if it is packaged, installed into the runtime environment, fetched in the pipeline, or contains lifecycle scripts that execute.

Eliminating redundant dependencies reduces the number of components requiring vulnerability tracking, lowers supply chain compromise risk, shrinks artifact size, and simplifies upgrades. However, a package without a direct import is not necessarily unused. Frameworks may load plugins via reflection, service loaders, entry points, annotations, configuration, or module names; a dependency may also be invoked only in a rarely executed feature or a specific production environment.

Therefore, dependency removal must be grounded in evidence from manifests, lockfiles, source code, build graphs, runtime telemetry, configuration, and owners. A safe process involves precisely identifying the dependency and its impact scope, checking both direct and transitive dependencies, removing via the package manager, updating lockfiles and SBOMs, and then verifying builds, tests, runtime behavior, and release artifacts.

## How do dependencies increase the attack surface?

An application typically depends on multiple package layers: direct libraries, transitive libraries, framework plugins, compiler/build plugins, test tools, CLIs, container base images, and dependencies downloaded in pipelines. Each component can bring executable code, file/network access permissions, lifecycle hooks, or additional dependencies.

~~~mermaid
flowchart TD
    APP[Application source] --> DIRECT[Direct dependencies]
    DIRECT --> TRANS[Transitive dependencies]
    APP --> PLUG[Framework / runtime plugins]
    BUILD[Build plugins and tools] --> TRANS
    TRANS --> ART[Build artifact]
    PLUG --> ART
    ART --> RUN[Runtime environment]
    BUILD --> PIPE[CI / release pipeline]
    RUN --> SURFACE[Application attack surface]
    PIPE --> SURFACE
~~~

A dependency can affect the attack surface in several ways:

- Package code is loaded into the process and can execute with the application's privileges.
- The package exposes additional unneeded parsers, protocols, endpoints, plugins, or handlers.
- Transitive dependencies pull in vulnerable libraries.
- Lifecycle scripts or build plugins execute in CI with access to repositories, tokens, or artifacts.
- Dependencies unused at runtime remain inside container images or release packages.
- A package suffers maintainer takeover or publishes a malicious release.
- Ambiguous package names or namespaces create dependency confusion risks.
- An outdated package causes the application to retain unmanaged APIs or code paths.

Not all dependencies carry the same risk. A test-only package has a different scope from one bundled into production; a build plugin running with CI privileges can be dangerous even if absent from the runtime image. Classify dependencies by installation location, execution timing, and granted permissions.

## Distinguishing direct, transitive, and environment-scoped dependencies

| Dependency type | Description | Question to answer |
|---|---|---|
| Direct dependency | Declared directly in the manifest | Which code or configuration uses this package? |
| Transitive dependency | Pulled in by another package | Which parent package needs it, and can it be replaced? |
| Runtime dependency | Present when the application runs | Is it loaded or called in production? |
| Development dependency | Used for local development or builds | Is it accidentally packaged or installed into production images? |
| Test dependency | Used in unit/integration tests | Is it isolated from runtime artifacts? |
| Build plugin/tool | Participates in compilation, packaging, code generation, or release | What CI privileges does it have, and does it run scripts? |
| Optional/platform dependency | Used only for specific features or platforms | Which features/OSes still need the package? |
| Vendored dependency | Source or binary copied into the repository | Does it have an owner, version, and update mechanism? |
| Container/base image dependency | Package inside an image or layer | Does the production image truly need the package? |

A package can belong to multiple categories depending on usage. Do not delete a package solely because its name does not appear in source code. Dependencies can be loaded via reflection, annotation processing, plugin discovery, native bindings, templates, configuration, or service registration.

## Why do unused dependencies still pose risks?

### Code present in the artifact

A package may be bundled or copied into the artifact even though the feature using it was removed. That code may still load at startup, open ports, register handlers, or spawn background threads.

### Lifecycle and build execution

Some packages run scripts during installation, build, or packaging. Build plugins can read source code, environment variables, credentials, signing material, or upload artifacts. Packages never called at runtime can still pose supply chain risks.

### Transitive exposure

A direct dependency can pull in numerous transitive packages. If the parent package is no longer needed, the entire transitive branch can be removed. If the parent package is still required, evaluate whether it can be replaced or have features disabled to trim its dependency branch.

### Vulnerability and maintenance burden

Every dependency requires tracking versions, advisories, licenses, maintainers, release cadences, and compatibility. Unnecessary dependencies increase finding volume, patching effort, and the risk of retaining outdated versions.

### Package namespace and source trust

Unused packages may still be resolved from unmanaged registries, mirrors, or sources. Manifests and lockfiles must specify exact sources, versions, and integrity metadata to prevent unintended package downloads.

## Identifying dependencies that are truly no longer used

Do not conclude a package is unused merely by searching for its name in source code. Combine multiple methods.

### 1. Inspect manifests and lockfiles

Find directly declared packages, version constraints, optional flags, extras, features, and package manager sources. Reconcile with the lockfile to determine exact resolved versions, transitive dependencies, and per-platform packages.

### 2. Inspect source code and imports

Search for imports, requires, module references, namespaces, API calls, type references, annotations, and resources. Check generated source, tests, scripts, migrations, CLIs, and code gated behind feature flags.

### 3. Inspect configuration and plugin discovery

Search for package names in:

- Framework configurations.
- Plugin registries and entry points.
- Dependency injection containers.
- Service loaders or module discovery.
- Reflection and dynamic imports.
- Annotation processors and compiler plugins.
- Serialization, codecs, drivers, and provider registries.
- Templates, build scripts, migrations, and scheduled tasks.

### 4. Inspect runtime evidence

Observe packages loaded or invoked during representative business flows. Use application telemetry, class/module loading logs, profiling, process maps, tracing, or test coverage. Runtime evidence does not prove a package will never be used if observations have not covered all features, tenants, platforms, and schedules.

### 5. Inspect the dependency graph

Identify which package pulls in the package under review. If the package is transitive, do not manually edit the lockfile; identify the parent dependency and why it requires that package.

### 6. Confirm with the owner

Consult the owner of the service, feature, or build pipeline regarding usage purpose, compatibility, and replacement plans. A dependency may be used by another team, a monthly batch job, or a rarely executed recovery procedure.

## False positives when finding unused dependencies

Certain usages do not appear as static imports:

- Reflection by class name or module string.
- Plugins discovered from entry points or metadata.
- ServiceLoader, dependency injection, or framework auto-configuration.
- Annotation processors and generated code.
- Native libraries loaded per platform.
- Drivers selected from runtime configuration.
- Templates or scripts loaded dynamically.
- Feature flags enabled in a specific environment.
- Tests, migrations, admin CLIs, scheduled jobs, or disaster recovery.
- Packages used only in a single tenant, region, or operating system.

Therefore, static analysis results are signals for investigation, not final proof. Review both deployment configurations and runtime contexts.

## Dependency inventory

An inventory reveals where packages reside, who owns them, and whether they enter production.

| Field | Content |
|---|---|
| Package name | Package/module name |
| Ecosystem | npm, Maven, Gradle, PyPI, Go, NuGet, RubyGems, or other |
| Version | Resolved version |
| Source/registry | Registry, repository, or mirror |
| Dependency type | Direct, transitive, dev, test, build, optional, or vendored |
| Parent dependency | Package pulling in the dependency if transitive |
| Usage evidence | Import, config, plugin, runtime load, or test |
| Runtime presence | Whether present in production image/process |
| Build execution | Whether it runs lifecycle scripts/plugins in CI |
| Owner | Accountable team |
| License | License and associated obligations |
| Vulnerability | Advisory/CVE and remediation status |
| Integrity | Lockfile checksum, signature, or provenance |
| Decision | Keep, remove, replace, isolate, or investigate |
| Evidence | PR, tests, SBOM, scans, and runtime references |
| Review date | Next review timestamp |

Do not store credentials or registry tokens in the inventory. Use references to package manager configs and access-controlled secret stores.

## Safe dependency removal process

### 1. Identify package and scope

Record name, ecosystem, version, direct/transitive status, environment, owner, and artifacts containing the package. Determine whether the package sits in runtime, build, test, container image, or toolchain.

### 2. Gather usage evidence

Check imports, dynamic loading, configuration, plugin registries, generated code, scripts, runtime telemetry, and feature flags. Document the observation period and untested flows.

### 3. Determine dependency relationships

For direct dependencies, locate declarations and call sites. For transitive dependencies, identify parent packages and check whether parents can be upgraded, replaced, or reconfigured. Do not manually delete transitive dependencies from lockfiles.

### 4. Assess change risk

Check API compatibility, native bindings, build plugins, runtime initialization, licenses, package sources, and side effects. Determine whether a replacement package or feature separation is needed before removal.

### 5. Remove via the package manager

Edit the manifest using package manager commands or tools. Regenerate the lockfile using the project-supported package manager version. Do not delete caches or installation directories as a substitute for updating manifests/lockfiles.

### 6. Verify dependency graph and artifacts

Re-resolve the graph, verify the package is gone from the target branch, and confirm new artifacts omit the redundant package. If removed only from dev/test, verify runtime images and release bundles are unaffected.

### 7. Build, test, and verify runtime

Run builds and relevant tests; check plugin discovery, feature flags, platform matrices, startup, integrations, and background jobs. Compare before/after SBOMs to confirm the package disappeared in the intended scope.

### 8. Review, merge, and maintain

Require owner review; document the removal reason, evidence, test results, and attack surface reduction. Monitor for reappearance if the package is pulled back in by another dependency.

## Dependency analysis tools by ecosystem

### JavaScript and Node.js

Package manager tools can display the dependency tree and explain why a package is installed:

~~~bash
npm ls --all
npm explain package-name
~~~

With npm, `remove`/`uninstall` updates both manifest and lockfile per package manager state. For pnpm or Yarn, use the corresponding commands for the project's version. Check workspaces, optional dependencies, peer dependencies, and packages bundled by build tools.

### Maven and Gradle

Maven can display the dependency tree and analyze dependencies declared but unused per static bytecode analysis:

~~~bash
mvn dependency:tree
mvn dependency:analyze
~~~

Gradle can display the dependency graph and explain why a dependency was resolved:

~~~bash
./gradlew dependencies
./gradlew dependencyInsight --dependency package-name
~~~

Static analysis may miss reflection, service loaders, annotations, runtime plugins, and framework configurations. Inspect `compile`/`runtime`/`test` scopes and plugin blocks separately.

### Python

For Python, inspect dependency declarations, lockfiles, extras, optional groups, and imports. Tools such as `pipdeptree` or environment manager tree commands show the graph; do not rely solely on import scans since plugins and dynamic imports may not appear statically.

~~~bash
python -m pip list
pipdeptree
~~~

After updating `pyproject`/requirements and the lockfile, build a clean environment from the lockfile and run tests. Avoid merely uninstalling a package from a virtual environment, as the manifest may reinstall it on the next build.

### Go

Go can trace why a module appears and synchronize the module graph:

~~~bash
go mod why -m example.com/module
go mod graph
go mod tidy
~~~

Check build tags, platform-specific files, generated code, and modules used in separate tools or commands. Do not inspect only packages in the main binary.

### General principles

- Use the project-pinned package manager and version.
- Work on a separate branch with a reviewable diff.
- Never edit lockfiles directly via string search/delete.
- Run in a clean environment to catch hidden dependencies.
- Check workspaces, monorepos, and platform-specific packages.
- Save dependency tree outputs or SBOMs as evidence.

## Transitive dependencies and proper removal

If package A pulls in package B, yet B is not used directly by application source code, B may still be a mandatory dependency of A. Do not delete B from the lockfile to force the graph.

Options:

- If A is no longer needed, remove A and let the package manager recalculate the graph.
- If A is still needed yet B has a vulnerability, upgrade A to a version with updated dependencies.
- If A allows disabling the feature pulling in B, use vendor-supported configuration and test thoroughly.
- If B is only an optional dependency for an unused platform, verify packaging and platform matrices before excluding it.
- If A must be replaced, evaluate compatibility, license, maintenance, and supply chain posture of the replacement.

A package may appear via multiple parents. Identify all paths pulling it in; removing one parent does not guarantee the package disappears.

## Build and runtime dependencies must be clearly separated

Build tools can hold higher privileges than runtime applications because they run in CI and access source code, artifacts, signing keys, or deployment credentials. Conversely, runtime packages enter production images and encounter untrusted requests.

Measures:

- Separate build dependencies from runtime dependencies.
- Use multi-stage builds so compilers, package manager caches, or test tools are not copied into production images unnecessarily.
- Avoid running unnecessary package install scripts in pipelines.
- Restrict privileges and network access of build runners.
- Separate test tools from production artifacts.
- Use minimal base images and verify the final image's SBOM.
- Inspect packages copied via layers, vendored folders, or generated bundles.
- Do not grant build plugins production credentials if they only need source read access.

Removing a dependency from the runtime image reduces the attack surface even when the package remains needed during the build stage. However, the build stage still needs protection as part of the supply chain.

## Dependency removal and software supply chain

Removing dependencies does not replace package provenance controls. During changes, verify the package manager fetches packages from the correct registry and the lockfile reflects reviewed dependencies.

Controls:

- Use registry allowlists or managed mirrors.
- Pin versions and preserve checksum/integrity metadata.
- Review new or replacement packages before adding them.
- Inspect lifecycle scripts, install hooks, and build plugins.
- Use SBOMs to track components in artifacts.
- Verify provenance/signatures for critical packages where available.
- Monitor for dependency confusion, typosquatting, and maintainer takeovers.
- Never commit registry credentials or tokens into manifests/lockfiles.

If a dependency is removed due to indicators of compromise, treat it as a supply chain incident: identify installed versions, released artifacts, exposure windows, and consumers that received the package.

## Licenses and compatibility when removing or replacing

Dependencies carry license obligations, notices, attributions, or distribution terms. Removing a package may reduce obligations, whereas replacing it with another package may introduce new obligations.

Before replacing:

- Check licenses and organizational legal policies.
- Verify the replacement package has trustworthy maintainers and release processes.
- Evaluate API compatibility and runtime behavior.
- Check performance, memory, and platform support.
- Review security advisories and release history.
- Update notices, SBOMs, and third-party inventories.

Do not select a package solely because it is smaller or has fewer dependencies. An unmaintained package with few dependencies or an unreliable release process can still create substantial risk.

## Example: removing a legacy preview library

A reporting service previously used a preview library to render link previews. The feature was replaced with an internal UI, yet the package remained in the production dependency graph and container image.

Assessment:

1. The manifest showed the package as a direct runtime dependency.
2. Source searches found no imports, though plugin registration and framework auto-discovery still had to be checked.
3. Runtime telemetry across representative flows recorded no loading of the module.
4. The owner confirmed the feature had been removed and no tenant/region used the legacy path.
5. The dependency tree showed the package pulled in an additional parser and networking library.
6. A PR removed the package via the package manager, updating the lockfile and manifest.
7. Built a new image and tested startup, API regressions, test suites, and feature flags.
8. A new SBOM confirmed the package and its transitive branch disappeared from the runtime artifact.

Artifacts to retain include the PR, before/after dependency trees, test outputs, SBOM digest, owner approval, and review date. If the package is still needed in a test harness, keep it in an isolated test scope and verify it does not enter the production image.

## Example: CI-only dependency

A build plugin is not invoked by the application at runtime, yet the pipeline uses it to generate source code. The plugin runs in a runner with read access to the repository and permissions to publish artifacts.

The plugin cannot be removed merely because it is absent from runtime code. Verify:

- Which build task invokes the plugin?
- Can it be replaced by a managed tool or native build system capability?
- Does the plugin run lifecycle scripts or download external binaries?
- Does the runner hold tokens, signing keys, or deploy credentials?
- Is the plugin version- and checksum-pinned?
- Can code generation jobs be separated from release/publish jobs?

If the plugin is truly no longer needed, remove it from build configuration and lockfiles, then run a clean build. If still needed, reduce runner privileges, pin sources, verify provenance, and restrict network egress.

## Designing a dependency removal inventory

Each dependency removal should have a record:

| Field | Content |
|---|---|
| Change ID | PR or change reference |
| Package | Name, ecosystem, and version |
| Dependency path | Direct/transitive and parent chain |
| Scope | Runtime, build, test, dev, optional, or container |
| Reason | Unused, replaced, risk, or license |
| Usage evidence | Static, dynamic, config, runtime, and owner |
| Removal method | Package manager command and manifest change |
| Lockfile | File and version updated |
| Artifact/SBOM | Before/after reference or digest |
| Tests | Build, unit, integration, platform, and runtime checks |
| Supply chain | Registry, checksum, signature/provenance |
| Owner/approval | Confirmer and reviewer |
| Outcome | Removed, retained, replaced, or deferred |
| Follow-up | Scans, monitoring, and review date |

An inventory prevents a dependency from being silently re-added without justification or mistakenly deleted from a required environment.

## Process for discovering and evaluating redundant dependencies

### 1. Build the inventory

Collect manifests, lockfiles, dependency trees, SBOMs, container layers, build plugins, vendored source, and packages installed at runtime. Identify owners and scopes.

### 2. Classify and map dependency paths

Distinguish direct/transitive and runtime/build/test/dev/optional. Identify parent packages and registries/sources.

### 3. Gather usage evidence

Check imports, dynamic loads, plugins, reflection, annotations, generated code, configuration, runtime telemetry, and platform-specific uses.

### 4. Assess risk and impact

Evaluate vulnerabilities, maintainers, licenses, lifecycle scripts, build permissions, compatibility, feature dependencies, and artifact scope.

### 5. Select a decision

Remove, replace, upgrade, isolate, disable optional features, or retain with justification. Record owner and approval.

### 6. Execute via package manager

Update manifests and lockfiles using the ecosystem's proper tools. Do not manually delete packages from lockfiles or installation directories.

### 7. Build and verify

Use a clean environment, run tests, check platforms/runtimes, SBOMs, and final artifacts. Verify the package no longer exists in the target scope.

### 8. Record and maintain

Store evidence, owner, PR, results, and rationale. Monitor for re-added packages, new vulnerabilities, and dependency graph changes.

## Post-removal testing and verification

Testing must confirm functionality remains intact and the attack surface actually decreased:

- Manifest no longer contains the removed direct dependency.
- Lockfile is resolved and validated by the package manager.
- No unexpected parent paths continue pulling the package in.
- Dynamic imports, plugin discovery, and service loaders still function properly.
- Clean builds succeed on supported platforms.
- Relevant unit, integration, contract, and end-to-end tests pass.
- Startup, background jobs, migrations, and admin CLIs operate properly.
- Production artifacts do not contain the removed package.
- New SBOM accurately reflects the dependency graph.
- Container layers do not retain old packages or binaries unintentionally.
- Licenses/notices and third-party inventories are updated.
- CI no longer executes removed lifecycle scripts or plugins.
- Runtime telemetry shows no affected features.
- No unreviewed replacement dependencies were introduced.
- Owner confirms scope and results.

If tests do not cover a rare feature, document the limitation and keep a rollback plan. Do not mark a dependency unused solely because build and unit tests pass.

## Maintaining dependency hygiene across the lifecycle

Review dependencies when:

- Adding frameworks, SDKs, plugins, packages, or base images.
- Changing package managers, lockfile formats, or registries.
- Changing build pipelines, code generators, or compiler plugins.
- Changing feature flags, runtime modules, or integrations.
- New advisories or package compromises occur.
- Migrating applications to containers/serverless or other platforms.
- Changing license policies or third-party approvals.
- SBOMs reveal unowned or unmaintained packages.

Useful metrics:

- Count of direct and transitive dependencies per artifact.
- Percentage of packages with verified owners and sources.
- Count of dependencies lacking usage evidence.
- Count of unneeded packages present in runtime.
- Count of lifecycle scripts/build plugins with broad privileges.
- Count of vulnerabilities in redundant dependencies.
- Count of packages removed versus re-added.
- Time from detecting an unneeded package to decision.
- Percentage of production artifacts with fresh SBOMs.

Do not set a goal solely around lowering package counts. The goal is retaining needed dependencies with clear provenance and owners, scoped to the proper environment and kept updated per policy.

## Common misconceptions

- **No imports found means unused.** Packages can be loaded via reflection, plugins, annotations, or configuration.
- **Dependencies not running at runtime carry no risk.** Build plugins and lifecycle scripts can run in CI with high privileges.
- **Deleting from the lockfile is enough.** Manifests or parent dependencies can pull the package back in.
- **Deleting `node_modules`/`venv` removes the dependency.** Package managers will reinstall it if still declared in manifests/lockfiles.
- **Transitive packages can be manually deleted individually.** Handle parent dependencies and let the package manager compute the graph.
- **Dev dependencies cannot enter production.** Build or packaging steps can mistakenly copy packages into artifacts.
- **Fewer dependencies are always safer.** A replacement package might be less trustworthy or require broader permissions.
- **A passing build proves a package is unused.** Dynamic loading, runtime paths, and rarely executed features must be verified.
- **Absence from SBOM means absence of code.** Vendored code, static bundles, or copied binaries outside package managers may still exist.
- **Dependency removal needs no review.** Changes can affect plugins, licenses, platforms, and runtime behavior.
- **No CVEs means the package is safe.** Supply chain compromises and unwanted behaviors do not necessarily have CVEs.

## Self-check

1. Distinguish direct dependencies, transitive dependencies, runtime dependencies, and build dependencies.
2. Why can a package without direct imports still be in use?
3. What sources of evidence help confirm a dependency is truly unused?
4. Why should you avoid manually editing lockfiles or deleting transitive packages?
5. What risks do build plugins and lifecycle scripts introduce in CI?
6. What should be checked before replacing a package?
7. How do you prove a package has been eliminated from the production artifact?
8. How do SBOMs and dependency trees support removal verification?
9. Which tests should run after removing a dependency?
10. When should the dependency inventory be re-evaluated?

## Conclusion

Redundant dependencies increase the number of components requiring maintenance, vulnerability checks, and protection in both runtime and the supply chain. Safe removal requires combining manifests, lockfiles, dependency graphs, source code, dynamic loading checks, configuration, runtime evidence, and owner confirmation. Perform changes via the package manager, verify artifacts/SBOMs, build and test in clean environments, and separate runtime packages from build/test dependencies. When inventory, provenance, and reviews are maintained, organizations can shrink the attack surface without inadvertently breaking needed features or release workflows.
