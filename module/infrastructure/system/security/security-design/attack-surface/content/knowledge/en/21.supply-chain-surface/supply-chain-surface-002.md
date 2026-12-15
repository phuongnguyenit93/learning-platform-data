# Transitive dependency

An application rarely uses only the libraries directly declared in its source code. Each library may depend on multiple other packages; those packages continue pulling in deeper packages. Components brought in through this chain are called **transitive dependencies** or indirect dependencies. They can be installed, compiled, packaged, or executed inside the application even though the development team did not actively select each package individually.

A **transitive dependency** is a package or module required by another dependency rather than declared directly by the application. Indirect dependencies can come from runtime packages, build libraries, plugins, compiler extensions, frameworks, container base images, or deployment tools. Their attack surface includes release sources, maintainers, versions, resolution mechanisms, install scripts, executed code, access permissions, vulnerabilities, licenses, integrity, and update mechanisms.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, inventorying transitive dependencies helps identify every component that actually enters build and runtime, which packages can affect application data or privileges, which dependency paths pull them in, and how to verify their origins and versions. The goal is to reduce risks from compromised packages, dependency confusion, malicious packages, indirect vulnerabilities, and unreviewed changes in the software supply chain.

## 1. Direct dependencies and transitive dependencies

A direct dependency is a package declared directly by a project in its manifest or build configuration. A transitive dependency is required by a direct dependency or another intermediate dependency. A package may be a direct dependency of one project yet a transitive dependency of another.

Example:

~~~~text
Application
└── web-framework (direct)
    ├── router-core (transitive)
    │   └── path-parser (transitive)
    └── template-engine (transitive)
        └── html-encoder (transitive)
~~~~

The application might not import `path-parser` directly, yet that package is still installed and may parse URLs submitted by users. If the package has a parsing flaw or is replaced with malicious code, the application can be affected through the framework.

### Distinguishing by usage path

- **Direct runtime dependency:** declared by the application and used while running.
- **Transitive runtime dependency:** pulled in by a runtime library and may execute inside the application process.
- **Build dependency:** used to compile, bundle, generate code, or package.
- **Test dependency:** used in testing, fixtures, or test runners.
- **Development dependency:** serves development and may not appear in production artifacts.
- **Optional/platform dependency:** installed or used only on certain operating systems, architectures, or features.
- **Plugin/extension dependency:** loaded by a build tool, framework, IDE, server, or runtime.

Do not conclude a package is safe or has no production impact merely because it is transitive or categorized as a dev dependency. Build dependencies can execute in CI with permissions to read secrets or publish artifacts; test dependencies can run in release pipelines; optional dependencies can become active on a specific platform.

## 2. Dependency graphs and attack paths

A dependency graph represents relationships between a project and the packages it uses. Each node represents a package/version or component; each edge shows which package requires which. A node deep in the graph can still affect the application if it is loaded or executed in a processing flow.

~~~~mermaid
flowchart TD
    APP["Application"] --> WEB["Web framework"]
    APP --> AUTH["Auth library"]
    WEB --> ROUTER["Router"]
    WEB --> TEMPLATE["Template engine"]
    ROUTER --> PARSER["Path parser"]
    TEMPLATE --> ENCODER["HTML encoder"]
    AUTH --> CRYPTO["Crypto provider"]
    CRYPTO --> PLATFORM["Native platform binding"]
    classDef app fill:#eaf7ef,stroke:#43845a,color:#17452a
    classDef direct fill:#eaf2ff,stroke:#4776b8,color:#16365c
    classDef indirect fill:#fff4e5,stroke:#b7791f,color:#553300
    class APP app
    class WEB,AUTH direct
    class ROUTER,TEMPLATE,PARSER,ENCODER,CRYPTO,PLATFORM indirect
~~~~

The diagram illustrates only a small graph. Real dependency graphs can have thousands of nodes, multiple versions of the same package, optional dependencies, and branches active only under certain conditions.

### Attack paths

An attack path can begin at a package registry or maintainer account, pass through a dependency resolver, cache, or build runner, and reach the artifact and runtime. For example:

1. An attacker compromises a maintainer account or package publishing permissions.
2. A new version of an indirect package is published.
3. The lockfile or resolver allows that version to be selected.
4. The build runner downloads the package and executes an install/build hook.
5. Malicious code reads tokens or alters the artifact.
6. The artifact is published and deployed.

Another path may not require malicious code in an install script: a runtime package is exploited via a user-controlled request, thereby accessing data or executing code inside the application. Therefore, both when the package executes and what permissions it holds must be evaluated.

## 3. Why do indirect dependencies expand the attack surface?

Indirect dependencies often receive less attention because the development team does not select or review each package individually. A change in a high-level library can alter dozens of deeper packages. A large number of dependencies also complicates tracking maintainers, versions, download sources, and lifecycles.

Key risks:

- Indirect packages contain known vulnerabilities.
- Maintainer accounts or publishing permissions are compromised.
- Newly published packages contain malicious code or unexpected behavior.
- The resolver downloads packages from untrusted registries or incorrect namespaces.
- Dependency confusion causes internal packages to be replaced by identically named public packages.
- Lockfiles are missing, outdated, or not checked during review.
- Build/install scripts execute code inside runners.
- Dependency caches are poisoned.
- Unmonitored packages are abandoned or change ownership.
- Incompatible versions are selected due to wide constraints.
- A package has overly broad access within the process or build environment.
- Vulnerabilities are exploitable only through rarely tested configurations or features.
- Licenses or distribution terms of dependencies go unrecognized.

Risk does not depend solely on package count or graph depth. A small package handling untrusted input may be more critical than many packages not executed in production. Position in the graph, functionality, exposure, reachability, and privileges must all be combined.

## 4. Package resolution and version selection

Package managers resolve version requirements from the manifest and their dependencies to build a concrete set of packages. Rules can include version ranges, semantic versioning, platform markers, peer dependencies, optional dependencies, repository priority, metadata, and lockfiles.

Example:

~~~~json
{
  "dependencies": {
    "web-framework": "^4.2.0"
  }
}
~~~~

The constraint above allows the resolver to pick a compatible version according to the package manager's semantics. It does not mean the project always uses one exact patch version. When `web-framework` changes its own dependencies, the indirect graph can change even if the direct manifest remains unchanged.

### Factors affecting resolution

- Version ranges or constraints of parent packages.
- Lockfile and current state of the dependency graph.
- Configured registries, repositories, or sources.
- Platform, CPU architecture, and runtime version.
- Optional, peer, or feature dependencies.
- Dependency overrides, resolution rules, or version substitutions.
- Registry metadata and yanked/deprecated version behavior.
- Package manager version and resolver algorithm.

A build on a developer machine may resolve a different graph from CI if the lockfile is not used properly, the package manager version differs, or the platform differs. This reduces reproducibility and causes the inventory not to reflect actual artifacts.

## 5. Lockfiles and reproducibility

A lockfile records the specific packages/versions selected by the resolver, usually along with sources and checksum/integrity metadata. It helps installations use the same graph under compatible conditions.

### Protecting lockfiles

- Place lockfiles in version control for applications when required or recommended by the package manager.
- Inspect lockfile changes alongside manifest changes in pull requests.
- Use installation modes that respect lockfiles, such as frozen/locked mode in CI.
- Do not automatically regenerate lockfiles in release jobs without review.
- Check package sources and integrity fields in lockfiles.
- Record package manager versions and platforms when required for reproducibility.
- Review transitive dependency changes, even when the direct manifest has not changed.
- Do not delete lockfiles simply to resolve installation errors.

A lockfile does not by itself prove packages are safe. If a malicious package has already been selected and recorded in the lockfile, reproducibility can cause the malware to continue being downloaded. Lockfiles must be paired with registry trust, integrity verification, scanning, and review.

### When is a lockfile not enough?

Some ecosystems or library projects may use version ranges rather than lockfiles in the way applications do. Some package managers produce different graphs per platform or feature. In those cases, build the inventory from actual builds, record resolver configurations, and verify each released target.

## 6. Dependency confusion and package sources

Dependency confusion occurs when a package manager fetches a package from an unintended source due to ambiguous package names, namespaces, registry priorities, or source configurations. An attacker can publish a public package with the same name as an internal package or exploit a resolver prioritizing an untrusted source.

### Scenarios

- Internal packages lack distinct namespaces and have guessable names.
- CI has access to both private and public registries.
- The resolver does not bind internal packages to a specific registry.
- A higher-version public package is selected by resolver rules.
- A package mirror does not verify upstream sources.
- Scope or namespace is misconfigured between developer machines and CI.

### Mitigations

- Use dedicated namespaces/scopes for internal packages.
- Pin sources/registries for sensitive namespaces or packages when supported by the ecosystem.
- Use an internal registry proxy with clear policies.
- Block or control duplicate package names between private and public namespaces.
- Prevent the resolver from automatically falling back to other sources when a private package is not found.
- Verify registry URLs and TLS.
- Monitor newly published packages in internal namespaces.
- Review registry config changes in repositories and runner images.
- Verify actual sources in lockfiles and build logs.

Do not assume all package managers handle registry priority identically. Verify behavior for the specific toolchain and configuration in use.

## 7. Compromised packages and malicious releases

A package can become malicious through a compromised maintainer account, leaked publish token, repository takeover, modified release pipeline, or a maintainer intentionally publishing malware. Indirect packages can also be affected if a low-level dependency maintainer is compromised.

Signs to examine:

- A new release exhibits behavior divergent from its history.
- The package adds new install/post-install scripts or binaries.
- The dependency graph changes unexpectedly.
- The package requests new unexplained permissions or platforms.
- The source repository, maintainer, or signing identity changes.
- The registry artifact and source tag do not match.
- A version is published outside normal release history or process.
- The package contains unrelated network calls, obfuscation, or file access.

### Controls

- Monitor maintainers, repositories, release cadences, and provenance.
- Prefer packages with transparent release processes and clear source information.
- Use controlled package proxies/caches and quarantine new versions where appropriate.
- Review diffs between previous and new versions for critical packages.
- Verify checksums, signatures, or provenance if provided by the publisher.
- Restrict install scripts and network access during builds.
- Maintain a process to block versions and purge caches upon alerts.
- Identify all affected applications/artifacts when a package is compromised.

A popular package or one with high download counts is not inherently trustworthy. Popularity can increase the blast radius when a package is compromised.

## 8. Maintainers, ownership, and package lifecycles

Dependency risk also depends on who maintains the package, how publish permissions are managed, and whether the package continues to receive updates.

Factors:

- Number of maintainers with release rights.
- Maintainer accounts and MFA.
- Long-lived vs. short-lived publish tokens.
- Whether the repository enforces branch protection and required reviews.
- Whether releases are built from verified source.
- Whether the package has been abandoned or archived.
- Whether there has been an ownership transfer or domain change.
- Whether there is a security policy and vulnerability reporting channel.
- Whether there is a security advisory notification process.
- Whether the package depends on a single maintainer.

### Evaluating ownership

- Identify the publisher and source repository.
- Track maintainer/owner changes over time.
- Evaluate update frequency and vulnerability response times.
- Identify deprecated, archived, or end-of-life packages.
- Identify who holds publish rights and how tokens are protected.
- Monitor changes to package namespaces and registry owners.
- Plan replacements for unmaintained packages.

An infrequently updated package is not necessarily risky; a stable library may not need frequent releases. Evaluate alongside criticality, exposure, and ability to handle security issues.

## 9. Install scripts, build hooks, and code execution

Many package managers support scripts or hooks that run during installation, build, test, or publishing. A transitive dependency can execute code in CI even when the application does not directly call that package's API.

Potential mechanisms:

- Preinstall/postinstall or lifecycle scripts.
- Build plugins, compiler plugins, and code generators.
- `setup.py`, build backends, or Python package hooks.
- Maven/Gradle plugins and tasks.
- Native extension compilation.
- Git submodules or custom fetch scripts.
- Package manager hooks or repository scripts.

### Risks

- Scripts read environment variables and CI tokens.
- Scripts send data over the network.
- Scripts alter files in the workspace or artifact.
- Scripts install binaries outside the package archive.
- Scripts modify build configurations or test results.
- Scripts execute with elevated runner privileges.

### Mitigations

- Identify which packages have lifecycle/build scripts.
- Disable or restrict automatic scripts when unnecessary and supported by the package manager.
- Run installations in isolated runners without production secrets.
- Restrict network egress during dependency installation.
- Review new scripts or script changes during dependency updates.
- Verify downloaded or built binaries/native artifacts.
- Separate dependency resolution/download steps from steps holding privileged credentials.
- Monitor anomalous processes and outbound connections.

Not every install script is malicious; some packages must compile native extensions or generate files. The objective is to understand which code runs, what privileges it has, and which sources are permitted.

## 10. Build dependencies and runtime dependencies

Indirect dependencies can have impact across multiple stages. Determine whether a package only supports the build or is packaged and executed in production.

| Type | Execution stage | Attack surface |
|---|---|---|
| Runtime dependency | Application running | Request/data paths, process memory, network, and application privileges |
| Build dependency | Compile, bundle, code generation | CI runner, source code, secrets, and artifacts |
| Test dependency | Unit/integration tests | Test runner, fixtures, reports, and pipeline |
| Development dependency | Developer workflow | Workstation, editor, local tokens, and source code |
| Optional dependency | Per platform/feature | Only certain targets or runtime configurations |
| Plugin dependency | When host loads plugin | Plugin API, host process, and credentials |

A build-only package can still pose high risk if the pipeline holds permissions to sign or publish releases. Conversely, a low-privilege runtime package may only affect a single feature. Do not exclude a dependency from the inventory simply because it does not appear in the final application bundle.

## 11. Dependency reachability and exploitability

The number of vulnerabilities in a dependency graph does not directly reflect risk. A package with a CVE might not be used by the code, might not lie on an untrusted data processing path, or might affect only disabled features. Another package may appear less severe on paper yet be called directly with attacker-controlled input.

### Evaluation layers

- **Present:** the package exists in the graph or artifact.
- **Loaded:** the package is loaded by the runtime or build tool.
- **Reachable:** the affected code or API can be invoked in an actual flow.
- **Exposed:** an untrusted input or actor can trigger that path.
- **Impactful:** the package holds sufficient privileges or data to cause significant consequences.

### Questions

- Is the package bundled into the production artifact?
- Is the affected module or class imported/loaded?
- Is the vulnerable function called?
- Can input reach that function from an API, file, message, or user data?
- Are the exploitable feature or configuration enabled?
- Under what privileges does the process run?
- Are there sandboxes, validation, or compensating controls?
- Does the patch alter behavior or compatibility?

Reachability analysis aids prioritization but should not be used to declare a package risk-free if data is incomplete. Dynamic paths, reflection, plugin loading, and runtime configuration can cause static analysis to miss calls.

## 12. Vulnerabilities in transitive dependencies

Vulnerabilities in indirect packages can impact the application through a parent library. Remediation often requires upgrading the parent package, adding an override, or modifying the dependency graph.

### Discovery sources

- Software Composition Analysis (SCA).
- Package manager audit/advisory databases.
- OS/package vulnerability scanners.
- Container image scanners.
- SBOM vulnerability matching.
- Security advisories from upstream maintainers.
- CVE/NVD and ecosystem advisories.
- Vendor notifications and internal threat intelligence.

### Information to gather

- Exact package name, ecosystem, and version.
- PURL or equivalent identifier.
- Advisory/CVE and affected version range.
- Fixed version or workaround.
- Dependency path from the application to the package.
- Affected artifacts, services, environments, and images.
- Reachability, exposure, and impact.
- Whether a public exploit or active exploitation exists.
- Upgrade feasibility and compatibility risks.

Do not look solely at CVSS scores. Combine severity, exploitability, reachability, exposure, privilege, and application criticality.

## 13. Dependency updates, overrides, and resolution strategies

When an indirect package has an issue, it may be necessary to upgrade the parent package, replace the package, add an override/resolution, or await an upstream release. Each approach carries trade-offs.

### Remediation priority

1. Upgrade the direct dependency to a version that updates the indirect graph.
2. If no suitable release exists yet, check overrides/resolutions supported by the package manager.
3. Replace the parent or indirect package with a maintained alternative.
4. Apply application-level mitigations if an immediate upgrade is not possible.
5. Record an exception with an owner, expiry, and monitoring conditions.

### Controlling overrides

- Explicitly document which package is overridden and why.
- Verify the parent package is compatible with the forced version.
- Check API, ABI, and behavioral changes.
- Do not override a package merely to silence scanner alerts without verification.
- Test all target platforms/features.
- Monitor when upstream integrates the fix so the override can be removed.
- Record in the inventory and change review.

An override can quickly resolve a CVE, yet it can also break parent package assumptions or bypass an intentional version constraint. Verify the post-resolution graph.

## 14. Dependency confusion and registry governance

A registry is a trust boundary between a project and package publishers. Downloading a package from the wrong registry source can introduce unreviewed code into a build.

### Registry governance

- Specify source registries for each ecosystem and namespace.
- Use internal proxies/mirrors with authentication and auditing.
- Control upstream allowlists and package namespaces.
- Prevent internal packages from falling back to public registries outside policy.
- Verify TLS and certificates.
- Restrict who can publish internal packages.
- Separate publish, delete, and administer permissions for registries.
- Maintain retention/quarantine for suspicious packages.
- Monitor new packages, package takeovers, and metadata changes.
- Use immutable package versions or prohibit overwrites where supported by the platform.

### Package provenance

For critical packages, record the source repository, release tag/commit, publisher identity, build system, checksum, and provenance/attestation if available. Verify that the artifact in the registry corresponds to the approved release.

Not all ecosystems provide full provenance. When lacking, mitigate risk through registry proxies, package allowlists, checksum verification, release reviews, and restricted build privileges.

## 15. Integrity, checksums, and signatures

Integrity metadata helps determine whether a downloaded package matches locked or published contents. Lockfile checksums detect archive modifications relative to recorded values; signatures can provide publisher/issuer evidence depending on the trust model.

### Controls

- Use integrity hashes generated from trusted sources.
- Verify signatures against trusted keys/identities.
- Do not automatically trust checksums retrieved from the same compromised source.
- Protect lockfiles and registry metadata during reviews.
- Store package artifacts in controlled caches/proxies.
- Record digests in SBOMs or build provenance.
- Verify integrity before using artifacts.

A checksum does not verify authorship or intent of a package; it only compares contents against an expected digest. Signatures are likewise only meaningful when the issuer and release process are trusted.

## 16. Software Bill of Materials (SBOM)

An SBOM is a list of software components in an artifact or product, typically including package, version, supplier, identifier, and dependency relationships. An SBOM helps identify which packages are present and supports querying impact during an advisory or supply chain incident.

Common formats:

- **CycloneDX:** describes components, dependencies, services, and related metadata.
- **SPDX:** SBOM format and license/compliance metadata.

### What should an SBOM reflect?

- Direct and transitive dependencies.
- Package manager/ecosystem.
- Version and package URL (PURL) when available.
- Supplier/publisher and source.
- Dependency relationships.
- License metadata if available.
- Hash/digest when provided.
- Scope: runtime, build, test, or optional.
- Artifact/image digest and build context.

An SBOM may omit dependencies due to dynamic downloads, vendored code, runtime plugins, or scanners lacking ecosystem support. Record the tool, generation time, scope, and limitations.

### Managing SBOMs

- Generate SBOMs from defined builds/artifacts.
- Bind SBOMs to immutable artifact digests.
- Store alongside release metadata.
- Update when the dependency graph changes.
- Cross-check SBOMs against inventories and advisories.
- Restrict public disclosure of SBOMs if metadata exposes internal structure or sensitive dependencies according to the threat model.

## 17. Software Composition Analysis (SCA)

SCA analyzes packages and dependency graphs to detect vulnerabilities, licenses, unmaintained packages, or suspicious sources. Tools can analyze manifests/lockfiles, source code, binaries, or container images.

### Modes

- **Manifest/lockfile scan:** reads declared packages and resolved graphs.
- **Source scan:** detects vendored libraries or embedded dependencies.
- **Binary scan:** identifies components in built artifacts.
- **Container scan:** checks application packages and OS packages inside images.
- **Reachability analysis:** evaluates code paths capable of calling affected portions.
- **Policy evaluation:** applies severity, license, or package source thresholds.

### Limitations

- Advisory databases may lack new packages or accurate details.
- Forked/private packages may not match upstream identifiers.
- Version detection in binaries can be inaccurate or incomplete.
- Reachability analysis may miss reflection, dynamic loading, or runtime configuration.
- Scanners can produce false positives or false negatives.
- Some scanners do not cover build tools, plugins, or dynamically downloaded packages.

SCA is one source of evidence. Results must be reconciled with the build graph, artifact, runtime, and application owner.

## 18. Licenses and legal origin

Transitive dependencies can carry licenses and distribution obligations. An indirectly added package can still affect product release terms.

Points to review:

- Licenses of packages and deeper dependencies.
- Whether license files match registry metadata.
- Whether packages have dual licenses or exceptions.
- Whether notices, attributions, or source disclosures are required.
- Whether forked or modified packages preserve original licenses.
- Whether dependencies have unclear sources or suppliers.
- Whether any packages are prohibited by internal policy or contracts.

### Controls

- Collect license metadata via SBOM/SCA.
- Verify licenses of critical and unclear packages.
- Set allow/deny/review policies by license type and distribution method.
- Store exception decisions with owners.
- Check for license changes when upgrading versions or changing maintainers.
- Do not assume a parent package's license applies to the entire graph.

Legal evaluation must be based on specific usage and distribution; scanners only assist detection and do not replace decisions by authorized departments.

## 19. Optional, platform-specific, and dynamic dependencies

Not every package in the graph is installed on every machine or executed in every configuration. Optional dependencies, platform markers, feature flags, and dynamic plugins can produce different graphs across environments.

Questions:

- Which packages are installed only on Windows, Linux, macOS, or specific architectures?
- Are native binaries downloaded post-install?
- Which features activate optional packages?
- Do production images install dev/test dependencies?
- Does the runtime load plugins or modules based on configuration?
- Are packages dynamically downloaded from URLs or Git during execution?
- Do builds across multiple targets share the same lockfile or produce different graphs?

Mitigations:

- Generate SBOMs for each released artifact/platform.
- Record platform markers and optional dependencies in the inventory.
- Check dynamically downloaded packages and plugin directories.
- Do not use a single Linux scan result to represent a Windows image if graphs differ.
- Restrict runtime download sources and verify integrity.
- Record actual production features/configurations.

## 20. Vendored code, submodules, and non-package-manager dependencies

Some projects copy dependency source into the repository, use Git submodules, or download binaries manually. These components may not appear fully in package manager lockfiles.

Risks:

- Vendored code is not updated when upstream fixes vulnerabilities.
- Submodules point to branches instead of fixed commits.
- Binaries downloaded from URLs lack checksums.
- Copied source is modified without preserving the upstream version.
- Licenses and suppliers are unrecorded.

Mitigations:

- Record source, version/commit, and owner for vendored code.
- Monitor upstream advisories.
- Pin submodules by commit.
- Verify checksums/signatures of manually downloaded binaries.
- Include these components in SBOMs and inventories.
- Maintain a process to update, review, and remove unused dependencies.

## 21. Container base images and OS-level dependencies

Transitive dependencies are not limited to application-language packages. Container base images contain OS packages, shells, TLS libraries, libc, package managers, and system tools. An image can carry many components absent from application manifests.

Check:

- Base image and digest.
- OS distribution, version, and support lifecycle.
- OS packages and versions.
- Package manager caches and repository sources.
- Binaries copied from other stages.
- Runtime packages differing from the build stage.
- Old image layers still holding files or secrets.
- Whether images are published and promoted by digest or mutable tag.

Mitigations:

- Use minimal, maintained base images.
- Pin digests for release builds.
- Scan both OS packages and application packages.
- Use multi-stage builds to strip unnecessary toolchains from runtime.
- Rebuild images when base images receive patches.
- Verify image provenance and signatures.
- Avoid putting credentials into layers or build arguments.

## 22. Dependencies in plugin and extension ecosystems

Plugins can run inside the host process or hold access to data, filesystems, and networks similar to the application. Plugins often bring their own dependencies, which may differ from the main graph.

Examples:

- Build tool or compiler plugins.
- IDE or editor extensions.
- Web server or CMS plugins.
- Database drivers and migration extensions.
- Browser extensions used in development workflows.
- Observability, security agent, or deployment tool plugins.

Mitigations:

- Inventory plugins and their separate dependencies.
- Identify API, filesystem, network, and secret permissions.
- Allow plugins only from approved sources.
- Pin versions and verify publishers.
- Isolate untrusted plugins from privileged processes when feasible.
- Monitor updates, maintainers, and vulnerabilities.
- Remove unused plugins.

## 23. Dependencies in CI/CD and build environments

Build dependencies can execute in pipelines with permissions to read source, tokens, registries, and artifacts. A compromised indirect dependency can impact every project sharing a runner or build image.

Controls:

- Separate dependency graphs per project and trust tier.
- Do not share a global package cache across jobs of differing trust levels.
- Install dependencies in ephemeral runners or isolated workspaces.
- Restrict egress during install/build.
- Do not grant production secrets during dependency install/test.
- Pin toolchains, plugins, and reusable workflows.
- Scan build dependencies and runtime dependencies separately.
- Generate SBOM/provenance from actual builds.
- Prevent dependency hooks from altering release metadata or signing configs.
- Inspect package manager plugins and registry credentials.

A package might appear only in the build stage yet still be capable of modifying artifacts. Therefore, evaluate based on build process privileges rather than solely where the package is installed.

## 24. Transitive dependencies and runtime privileges

Runtime packages typically run inside the application process and inherit process permissions. If an application can read files, access databases, or call cloud APIs, code in a dependency may possess similar capabilities without separate sandboxes or boundaries.

Evaluate:

- Which process does the package run in?
- Which secrets, files, sockets, or metadata can the process read?
- Does the package process input from the internet, messages, file uploads, or databases?
- Can it initiate arbitrary network or DNS calls?
- Are plugins/modules loaded dynamically?
- Are there native extensions or FFI crossing language boundaries?
- Are there sandboxes, seccomp, container policies, or permission boundaries?

Mitigations:

- Reduce application process privileges.
- Isolate workers processing untrusted data.
- Restrict egress and filesystem access.
- Validate inputs at application boundaries.
- Restrict plugins/native extensions.
- Do not grant broad credentials to a process simply because one library needs access to one service.
- Monitor anomalous network/file behavior.

## 25. Dependency graph drift and change detection

A dependency graph can change even if developers do not edit the direct manifest. A parent package upgrade, registry metadata change, platform change, or resolver update can cause a new graph to emerge.

### Sources of drift

- Manifest version ranges.
- Regenerated lockfiles.
- Package manager or resolver updates.
- Platform/architecture changes.
- Registry priority or mirror config changes.
- Added or removed overrides/resolutions.
- Build scripts dynamically downloading dependencies.
- Updated container base images.
- Upgraded plugin or reusable workflow versions.

### Controls

- Compare dependency graphs across builds.
- Review lockfile diffs.
- Alert on new packages, changed sources, or changed maintainers.
- Monitor changes in direct-to-transitive paths.
- Bind graphs/SBOMs to commits and artifact digests.
- Record package manager and resolver versions.
- Accept graph changes only via reviewed pull requests.

A diff shows only which packages changed; assess why they changed, who requested them, and which artifacts are impacted.

## 26. Vulnerability triage and remediation workflow

When a scanner detects a CVE in a transitive dependency, determine the application, graph path, artifact, and exposure before choosing a remediation.

### Workflow

1. Identify the exact package, ecosystem, version, and advisory.
2. Identify which direct dependency pulls that package in.
3. Find all repositories, services, images, and release artifacts containing the package.
4. Check affected/fixed versions and exploitation conditions.
5. Evaluate reachability, input paths, features/configurations, and privileges.
6. Determine an upgrade path or mitigation.
7. Create a reviewed dependency change.
8. Rebuild, run tests, and scan the new graph.
9. Generate a new SBOM/provenance and link to the artifact digest.
10. Deploy via standard process and verify the actual version.
11. Update exceptions and inventory.

### Prioritization

| Factor | Question |
|---|---|
| Severity | What is the impact per the advisory? |
| Exploitability | Is there a public exploit or evidence of active exploitation? |
| Reachability | Can the affected code be called? |
| Exposure | Can attacker input reach that path? |
| Privilege | What access permissions does the package/process hold? |
| Asset criticality | What sensitive data or critical functions does the service handle? |
| Fix availability | Is there a safe patch or workaround? |
| Blast radius | How many artifacts/services are affected? |

Do not close a finding simply because a package is marked transitive or a scanner did not find a call site. Preserve evidence, assumptions, and analysis limitations.

## 27. When dependencies cannot yet be upgraded

There are cases where a package cannot yet be upgraded due to breaking changes, an unavailable upstream fix, or application incompatibility. In these cases, time-bound mitigations and clear controls are needed.

Options:

- Disable the affected feature or code path if possible.
- Block specific inputs/routes at the gateway or application.
- Restrict process network or privileges.
- Add validation or workarounds per the advisory.
- Override to a fixed version after compatibility testing.
- Fork and maintain a patch in-house when capable.
- Replace the parent package or substitute an equivalent library.

Exceptions must include:

- Package, version, and advisory.
- Affected applications/artifacts.
- Reason why upgrading is not yet possible.
- Mitigation and tested evidence.
- Accountable owner.
- Expiration date and review schedule.
- Triggers for earlier remediation.

Do not use indefinite exceptions. Re-evaluate if upstream releases a fix or risk conditions change.

## 28. Package allowlists, denylists, and policies

Policies can restrict usable packages, trusted registries, prohibited versions, or licenses requiring review. Allowlists/denylists should be designed per ecosystem and workflow.

### Policies to consider

- Allowed registries and namespaces.
- Packages prohibited due to compromise or internal policy.
- Minimum version ranges or versions known to be problematic.
- Packages lacking clear maintainers/sources.
- Packages with install scripts in sensitive trust tiers.
- Licenses requiring legal review.
- Dependencies with vulnerabilities exceeding thresholds.
- Packages lacking integrity/provenance per release requirements.
- New dependencies requiring owner approval.

### Avoiding overly rigid policies

- Overly narrow package allowlists can block emergency patches.
- Name-only denylists can miss forks or alternate namespaces.
- Version policies must understand semantic versioning and package manager behavior.
- Policies must apply across manifests, lockfiles, binaries, and containers when needed.
- Include an emergency exception process with owner and expiry.

Policy-as-code should run in pull requests and release pipelines to detect changes before artifacts are released.

## 29. Dependency inventory and data model

A useful inventory needs to represent both package identity and dependency paths. Storing only a list of package names makes it difficult to answer where a package came from, what pulled it in, and which artifacts are affected.

### Suggested inventory fields

| Field | Content |
|---|---|
| Component ID | PURL or equivalent package identifier |
| Name/version | Package name and resolved version |
| Ecosystem | npm, PyPI, Maven, NuGet, Go, Cargo, RubyGems, OS package... |
| Direct/indirect | Direct or indirect dependency |
| Dependency path | Chain of parent packages leading to the component |
| Scope | Runtime, build, test, dev, optional, or plugin |
| Source | Registry, repository, URL, or vendor |
| Digest/integrity | Checksum, signature, or artifact digest |
| Supplier/maintainer | Publisher, source owner, and maintenance status |
| License | License expression and review status |
| Vulnerability | Advisory, affected range, fixed version |
| Reachability | Loaded, reachable, exposed, and evidence |
| Artifact | Image, binary, package, or release containing the component |
| Environment | Development, staging, production |
| Owner | Accountable team |
| Exception | Reason, mitigation, approver, and expiry |
| Evidence | Lockfile, SBOM, scanner result, provenance |

### Data sources

- Manifests and lockfiles.
- Package manager dependency trees.
- Build logs and resolved graphs.
- SBOMs from artifacts.
- Container images and OS package inventories.
- SCA/vulnerability scanners.
- Registry metadata and package provenance.
- Source repositories, release tags, and maintainer data.
- IaC and pipeline configurations.
- Runtime inventories or software deployment catalogs.

Reconcile lockfiles with actual artifacts. A package might be dynamically downloaded, vendored, or added in a container stage that the application lockfile does not describe.

## 30. Dependency graph discovery tools

Package manager tools can display dependency trees or installed packages. Commands must be run in approved repositories and environments, with the exact package manager version.

Reference examples:

~~~~bash
# Node.js / npm
npm ls --all
npm explain PACKAGE_NAME

# Python
python -m pip show PACKAGE_NAME
pipdeptree

# Go modules
go mod graph
go mod why -m MODULE_PATH

# Maven
mvn dependency:tree

# .NET
dotnet list package --include-transitive

# Rust
cargo tree
cargo tree -i CRATE_NAME
~~~~

The commands above only illustrate discovery methods. Results depend on manifests, lockfiles, target platforms, and package managers. Do not run package install or update commands in production environments merely to retrieve a dependency tree.

### Combining multiple sources

- Manifests show declared requirements.
- Lockfiles show locked graphs.
- Build outputs show packages actually downloaded during builds.
- SBOMs show components detected in artifacts.
- Runtime telemetry shows which modules are loaded or executed if the system has observability.

No single source covers everything. Record timestamps, commits, platforms, and artifact digests to compare accurately.

## 31. Controlled validation and testing

Dependency testing is performed only on approved repositories, registries, runners, and artifacts. Use benign test packages or sandbox registries. Do not publish counterfeit packages to public registries, attempt to compromise maintainer accounts, or introduce malware into real builds.

Verification steps:

1. Generate dependency graphs from lockfiles and supported build targets.
2. Compare direct dependencies against transitive dependencies.
3. Identify build, runtime, test, optional, and plugin packages.
4. Reconcile graphs against artifact SBOMs.
5. Verify registries/sources for internal and public packages.
6. Check that lockfiles include integrity metadata and CI uses locked/frozen mode.
7. Review new packages, new versions, maintainer changes, and install scripts.
8. Check SCA/advisories and reachability for critical findings.
9. Verify dependency caches are segmented and have writer policies.
10. Verify builds do not hold sensitive secrets when installing untrusted packages.
11. Verify checksums/signatures/provenance where available.
12. Test upgrades/overrides in a separate branch and run appropriate tests.
13. Generate new SBOM/provenance and check artifact digests.
14. Record exceptions with owners, mitigations, and expiries if not immediately fixable.

### Completion criteria

- Dependency graphs can be traced back to commits and artifacts.
- Direct and indirect packages are identified.
- Registry sources and publishers are identified.
- Lockfile/resolution is reviewed and reproducible in CI.
- Build/runtime scopes and dependency paths are clearly documented.
- Findings are prioritized by severity, reachability, and exposure.
- Updates/overrides have tests and evidence.
- SBOMs/provenance are bound to artifact digests.
- Exceptions have owners, mitigations, and expiries.

## 32. Common management mistakes

| Mistake | Risk | Mitigation |
|---|---|---|
| Scanning only direct dependencies | Missing indirect packages | Scan resolved graphs and artifacts |
| Not committing or using lockfiles | Builds receive different graphs | Lockfiles and locked installs in CI |
| Private packages can fall back to public registries | Dependency confusion | Namespace and source binding |
| Not reviewing lockfile diffs | New packages enter undetected | Review graph changes in pull requests |
| Install scripts run with secrets | Malicious packages steal credentials | Isolate install and provide secrets afterward |
| Caches shared across projects | Cache poisoning and cross-data contamination | Scope caches by project/trust tier |
| Relying solely on CVSS | Misprioritization vs. reachability/exposure | Combine exploitability and context |
| Dismissing findings because package is not directly imported | Missing dynamic loads or build-time execution | Check scope, reachability, and evidence |
| Overrides without testing | Breaking changes or runtime errors | Compatibility tests and expiry |
| Not inventorying vendored/plugin packages | Components outside lockfiles missed | Scan artifacts/source and plugin catalogs |
| Not generating SBOMs per artifact | Unknown which releases contain which packages | Digest-bound SBOMs |
| Using abandoned packages without a plan | Unpatched vulnerabilities | Owner, fork/replace plan, and review |

## 33. Risk prioritization

Evaluate based on the package, dependency path, execution mechanism, source, privileges, and artifact impact.

| Scenario | Potential impact | Priority |
|---|---|---|
| Malicious transitive package running in CI with production secrets | Credential leak or modification of released artifacts | Very high |
| Runtime package exploitable via public input running in high-privilege process | Code execution or data access | Very high |
| Dependency confusion causing resolver to fetch public package instead of internal package | Unreviewed code injected into build | Very high |
| Indirect package with critical CVE and reachable exploitation path | Service or data compromise | High |
| Vulnerable build-only package running on secret-free, isolated runner | More limited impact; requires exploitability assessment | Medium to high |
| Unmaintained package not in production path | Lifecycle and patching risk | Monitor/remediate per plan |
| Test dependency with no special privileges used only in isolated environment | Lower impact scope | Monitor |

Do not rank solely by graph depth or CVE count. Know where the package executes, what input it receives, what privileges it holds, and which artifacts contain it.

## 34. Change management and dependency lifecycles

Dependency graphs evolve during development, framework upgrades, CVE patching, registry changes, or toolchain swaps. Every change must be reviewed alongside source code and releases.

| Stage | Required actions |
|---|---|
| Proposal | Record package, version, purpose, and owner |
| Resolution | Identify direct/transitive paths, source, and lockfile |
| Review | Check maintainer, license, scripts, vulnerabilities, and provenance |
| Test | Run compatibility, security, and integration tests |
| Build | Use locked graph, appropriate runner, and minimal secrets |
| Release | Generate SBOM/provenance and bind artifact digest |
| Operations | Monitor advisories, maintainer changes, and runtime exposure |
| Retirement | Remove package, update graph, and handle old artifacts |

Dependency update bots can open automated pull requests, but updates should not be auto-merged if a package holds high privileges, changes major versions, or introduces new scripts. Risk-based policies and owner reviews are needed.

When removing a parent package, check whether indirect packages are still pulled in by other dependencies. Do not assume deleting one manifest line removes all dependency paths.

## 35. Applied example: an indirect package in a web service

A web service declares a framework and an authentication library as direct dependencies. The framework pulls in a router and a parser; the authentication library pulls in a crypto provider. A scanner detects a critical advisory in the parser. The development team initially assumes that since the application does not import the parser directly, it is unaffected.

The team inspects the graph and determines the router calls the parser to process request paths. A public endpoint passes URLs into the router, meaning user input can reach the affected code. The parser runs inside a process with permissions to read application configurations and call the database.

The team takes action:

| Component | Initial state | Action |
|---|---|---|
| Framework | Direct dependency | Upgrade to a release with an updated parser |
| Router | Transitive dependency | Verify new graph and API compatibility |
| Parser | Transitive, vulnerable | Verify fixed version and remove old version from graph |
| Lockfile | Committed, but CI not using locked mode | Enable locked installs and review diffs |
| Registry | Public and private share config | Bind internal namespace |
| Build | Installing dependencies in job with publish token | Separate install job from publish job |
| SBOM | Generated manually only per release | Generate automatically and bind to artifact digest |

The team upgrades the framework in a separate branch, checks the post-resolution graph, and confirms the parser moved to the fixed version. They run unit, integration, and regression tests for URL/path handling, rebuild the artifact, scan the new SBOM, and verify the digest before deploying. If an immediate upgrade were not possible, the team could apply mitigations on the affected route, restrict exposure, and record a time-bound exception.

This example demonstrates that a package does not need to be directly imported to become an attack path. Trace dependency paths, identify which inputs can invoke the code, and assess the privileges of the process hosting that package.

## 36. Monitoring metrics

Useful metrics:

- Number of direct and transitive components per application/artifact.
- Percentage of artifacts with SBOMs and provenance bound to digests.
- Percentage of repositories with lockfiles and locked installs in CI.
- Number of packages from registries outside the allowlist.
- Number of new packages or source/maintainer changes per release.
- Number of dependencies with install/build scripts.
- Number of vulnerabilities by severity, reachability, and exposure.
- Time from advisory to triage and remediation.
- Number of active and overdue overrides/exceptions.
- Number of abandoned or end-of-life packages.
- Percentage of dependency graphs reconciled between lockfiles and artifacts.
- Number of cache namespaces shared across trust tiers.
- Number of releases lacking signatures/provenance per policy.

Clearly define denominators, ecosystems, and artifact scopes. A lower package count does not necessarily mean lower risk; the goal is knowing and controlling the components actually present in products.

## 37. Self-check list

Before considering transitive dependencies managed, verify:

1. Has the complete dependency graph been collected from manifests, lockfiles, and artifacts?
2. Have direct, transitive, runtime, build, test, optional, and plugin dependencies been distinguished?
3. Does each package have a clear version, ecosystem, source, and dependency path?
4. Are lockfiles reviewed and does CI use locked/frozen mode?
5. Are registries, namespaces, and package sources bound to prevent dependency confusion?
6. Are new packages, maintainer changes, and unusual releases monitored?
7. Are install scripts, build hooks, and native extensions identified and executed in appropriate runners?
8. Are build dependencies separated from jobs holding production secrets?
9. Do dependency caches have scope and integrity policies per project/trust tier?
10. Does SCA cover graphs and artifacts while evaluating reachability/exposure?
11. Do SBOMs record direct/transitive components and bind to artifact digests?
12. Are checksums, signatures, or provenance verified when available?
13. Are abandoned, vendored, dynamic, and platform-specific packages in the inventory?
14. Do overrides, workarounds, and exceptions have tests, owners, and expiries?
15. Are dependency updates reviewed, tested, and rescanned prior to release?
16. Can affected artifacts/services be rapidly identified when a package has an advisory or is compromised?

If any answer is no, document the package, version, ecosystem, dependency path, source, scope, artifact, and accountable verifier. A useful transitive-dependency inventory must show which packages enter the system through which paths, at which stage they execute, what inputs and privileges they receive, whether the release source is trustworthy, and how to update or remove the package from every affected artifact.
