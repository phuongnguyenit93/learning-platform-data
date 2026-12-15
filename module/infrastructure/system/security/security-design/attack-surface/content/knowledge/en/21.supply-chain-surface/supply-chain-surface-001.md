# Direct dependency: controlling direct libraries and dependent packages

A direct dependency is a library, package, module, plugin, or software component that a project explicitly declares for use. For example, a web application declares its framework, authentication library, cloud SDK, or database client in the project's manifest. The package manager resolves these declarations, downloads the packages from a registry or configured source, and installs them into the build or runtime environment.

A direct dependency is a critical control point of the **supply chain attack surface**. A package whose maintainer account is compromised, which releases a malicious version, has its contents altered on the registry, or is replaced by a counterfeit package can introduce arbitrary code into the installation, build, or application execution process. Direct packages also pull in transitive dependencies, so a small declaration can open up an entire dependency tree and multiple sources of risk.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, direct dependencies need to be inventoried by purpose, version, download source, owner, execution permissions, usage environment, and associated dependency tree. The goal is to determine which packages the project trusts, where packages are resolved from, whether contents are locked and verified, how version changes are reviewed, and how to respond when a package or maintainer is compromised.

## 1. What is a direct dependency?

A project typically declares dependencies in a package manager's manifest or configuration file. A direct dependency is a component explicitly requested by the project. For example:

- Node.js applications declare libraries in `package.json`.
- Python projects declare packages in `pyproject.toml` or `requirements.in`/`requirements.txt`.
- Go projects declare modules in `go.mod`.
- Rust projects declare crates in `Cargo.toml`.
- Java projects declare libraries in `pom.xml` or `build.gradle`.
- .NET projects declare packages in a project file or `Directory.Packages.props`.
- PHP projects declare packages in `composer.json`.

A dependency can serve:

- **Runtime:** libraries loaded when the application runs, such as a web framework or database client.
- **Development:** tools used only during development, such as a formatter, linter, or test framework.
- **Build:** compiler plugins, bundlers, code generators, or packaging tools.
- **Test:** test runners, mocking libraries, or integration test drivers.
- **Optional/feature-specific:** packages used only when a specific feature or platform is enabled.
- **Platform/tooling:** CI plugins, actions, build extensions, or toolchains invoked in the pipeline.

Do not evaluate a dependency solely by package name. It is necessary to understand at which stage the package is loaded, under which identity it runs, whether it can read secrets or access the network, and whether it appears in the production artifact.

### 1.1. Direct and transitive dependencies

Suppose an application declares library A and library B. A in turn depends on C and D; B depends on D and E. A and B are direct dependencies of the application, while C, D, and E are transitive dependencies.

~~~mermaid
flowchart TD
    App["Application"] --> A["Direct dependency A"]
    App --> B["Direct dependency B"]
    A --> C["Transitive dependency C"]
    A --> D["Transitive dependency D"]
    B --> D
    B --> E["Transitive dependency E"]
~~~

A direct dependency is the point that the development team actively selects, configures, and reviews. However, it can pull in dozens or hundreds of other packages. The risk of a dependency tree cannot be evaluated solely by the number of directly declared packages.

A package can be both a direct dependency of one project and a transitive dependency of another. Its role depends on each application and that application's manifest.

### 1.2. Manifest, lockfile, and package artifact

These three components have distinct roles:

| Component | Role | Security question |
|---|---|---|
| Manifest | Declares desired packages and version constraints | Who chose the package, what is the purpose, and is the constraint too broad? |
| Lockfile | Records specific resolved versions and resolution metadata | Does the build install the exact dependencies that were reviewed? |
| Package artifact | Actual contents downloaded and installed | Where did the artifact come from, and are its integrity and identity valid? |

A manifest can allow a version range, whereas a lockfile records a specific version along with a checksum or download source metadata. A lockfile helps a build reproduce dependency resolution, but it does not prove that a package is safe or that a maintainer is trustworthy.

## 2. Where do dependencies sit in the attack surface?

A dependency flow typically starts from a source code change and ends at the released application or artifact:

~~~mermaid
flowchart LR
    Dev["Developer / change request"] --> Manifest["Manifest and lockfile"]
    Manifest --> Resolver["Package manager / resolver"]
    Resolver --> Registry["Public or private registry"]
    Registry --> Package["Package artifact"]
    Package --> Install["Install and lifecycle scripts"]
    Install --> Build["Build / test / package"]
    Build --> Artifact["Application artifact"]
    Artifact --> Runtime["Production runtime"]
    Registry --> Metadata["Advisory / provenance / signature"]
    Metadata --> Review["Dependency review and policy"]
    Review --> Resolver
~~~

Trust boundaries to identify:

- Developer and reviewer with the manifest/lockfile.
- Application repository with the package registry.
- Internal registry with the public registry.
- Package maintainer with the publishing account.
- Package artifact with the package manager/resolver.
- Install script with the runner/host installing the package.
- Build dependency with the production runtime.
- Dependency update bot with permission to create pull requests or merge.
- Package mirror/cache with the upstream source.
- Dependency tree with secrets, network, and identity of the build job.

Dependencies can execute code during installation, build, testing, or runtime. A package does not need to be directly imported in application code to execute an install script, build plugin, or code generator. Therefore, both the execution path and the permissions of the installation process must be evaluated.

## 3. Inventory for direct dependencies

The inventory needs to link a package to its project, purpose, source, version, and owner.

| Field | Content to record |
|---|---|
| Project/repository | Project and repository using the dependency |
| Package name | Package name according to the ecosystem namespace |
| Package ecosystem | npm, PyPI, Maven, NuGet, Go, Cargo, RubyGems, Composer, or other source |
| Direct declaration | Manifest file and declaration location |
| Purpose | Runtime, build, test, development, optional, or plugin |
| Owner | Team responsible for selecting and updating the package |
| Current version | Actual locked version |
| Version constraint | Constraint declared in the manifest |
| Registry/source | Registry, repository URL, or source control reference |
| Integrity | Checksum, lockfile integrity, signature, or attestation if available |
| Dependency tree | Transitive dependencies and resolved versions |
| Execution | Install scripts, build hooks, plugins, native code, or runtime loading |
| Permissions | Secrets, filesystem, network, and identity accessible in build/runtime |
| Reachability | Modules, features, or code paths using the package |
| Exposure | Production, build-only, test-only, or restricted environment |
| Health | Maintainers, release cadence, support status, and security advisories |
| Update policy | Review, pinning, automated updates, and exceptions |
| Evidence | Lockfile, registry metadata, scan results, provenance, and verification date |

There is no need to put all package metadata into a manual table if the organization already has an automated SBOM or dependency inventory. However, each direct dependency needs an owner and purpose so that someone is accountable for reviews, upgrades, or removals.

### 3.1. Discovery sources

- Package manager manifests.
- Lockfiles committed alongside source code.
- Build files, plugin configurations, and toolchain definitions.
- CI workflows, reusable workflows, actions, and build containers.
- SBOMs from artifacts or source scans.
- Dependency graphs from the source control platform.
- Package registry, proxy, and mirror configurations.
- SCA/advisory databases and malware alerts.
- Dependency update pull requests.
- Runtime inventory or application composition data if available.

Scanning only the manifest is insufficient. There may be dependencies downloaded via URLs, Git references, bootstrap scripts, binary downloads, submodules, or plugins located in the pipeline. Declarations must be cross-checked against actually installed dependencies and generated artifacts.

## 4. Why can a direct dependency become an attack path?

A direct dependency may be overly trusted because it is explicitly declared in the project. However, the package is developed and released outside the application's control boundary.

### 4.1. Compromised maintainer or publishing account

An attacker can compromise a maintainer account, publishing token, recovery email, or package release machine. They then publish a new version containing malicious code, alter dependencies, or add an install script. If a project automatically accepts new versions within a wide constraint, the malicious version can be installed without thorough review.

Signals to monitor:

- A package has a new release outside its normal history.
- Maintainer or owner changes abruptly.
- Publishing token or release workflow changes.
- A package adds new install scripts, binaries, or dependencies.
- Repository, domain, or release artifacts change unusually.
- The new version has different permissions or network behavior than before.

Not every unusual release is malicious. Source code, metadata, provenance, changelogs, and package behavior should be compared before drawing a conclusion.

### 4.2. Typosquatting and counterfeit packages

Typosquatting exploits typos in package names or names similar to popular packages. An attacker can register a similar package name, set a description resembling the real package, or promote the fake package through guides and issues.

Illustrative examples:

| Intended package | Potential counterfeit name |
|---|---|
| request-client | requset-client |
| image-tools | image-tool or image-tools-plus |
| company-auth | company-auth-helper on a namespace not belonging to the company |

The names above are illustrative examples only, not recommendations to install packages. Verify the exact name, namespace, owner, repository, and registry before adding a dependency.

### 4.3. Dependency confusion

Dependency confusion occurs when a package manager or registry configuration resolves an internal package name to a package with the same name in a public registry or an unintended source. An attacker can register an unprotected internal package name on a public registry, then publish a higher version or exploit source priority rules.

Mitigations:

- Use a dedicated namespace/scope for internal packages.
- Configure registries per scope instead of letting all packages use the same ambiguous source.
- Do not leave internal packages with easily claimed names on public registries if the namespace can be protected.
- Prioritize internal registries/proxies with clear source rules.
- Check the resolver source in lockfiles and logs.
- Do not rely on a higher version number as evidence of a trustworthy package.
- Control publishing permissions for internal namespaces.

Registry priority and namespace behavior vary across package managers. Verify the actual configuration of npm, pip, Maven, NuGet, Cargo, or the proxy system in use.

### 4.4. Malicious install/build scripts

A package can declare scripts that run during installation or build. Scripts can execute system commands, download binaries, read the environment, access the filesystem, or send data over the network. This is particularly dangerous if the package is installed on a runner that holds production secrets or cloud permissions.

Review:

- Lifecycle/install hooks such as `preinstall`, `install`, `postinstall`, or build scripts.
- Build plugins and compiler extensions.
- Native modules and platform-specific downloaded binaries.
- Scripts that download additional files or run shell commands.
- Code that spawns processes, reads environment variables, or opens network connections.

Not every install script is malicious; some packages need to compile native bindings or download a toolchain. However, scripts must have a clear purpose and run in an environment with least privilege.

### 4.5. Abandoned packages or ownership transfers

A poorly maintained package may contain unpatched vulnerabilities, rely on a single maintainer, or undergo an ownership transfer. Abandoned domains, repositories, or publishing tokens can also become takeover targets.

Evaluate:

- Are there active owners/maintainers?
- Is there a release process and source review?
- Is the repository archived or no longer supported?
- Have there been changes in maintainers, ownership, or domains?
- Can the package be replaced with a supported library?
- Can it be pinned and maintained in a controlled internal fork during transition?

Download counts or stars do not prove a package is safe. A popular package can still be compromised.

## 5. Versions, version ranges, and lockfiles

Version constraints determine which versions a package manager is allowed to select. Constraints that are too broad can cause builds to pull in new versions outside the time of review.

### 5.1. Version pinning

Common declaration methods:

- Exact version: specifies one exact version.
- Range: allows a range of versions according to ecosystem rules.
- Floating/latest: pulls the latest version or a branch that changes over time.
- Git branch/tag: pulls source from a repository instead of a registry.
- URL/archive: downloads directly from an endpoint.

Pinning an exact version helps reduce unexpected changes, but it is not sufficient to guarantee integrity. The same version can be altered by a registry/source if the system does not enforce immutable publication; a pinned package can still contain vulnerabilities or malicious code.

### 5.2. Lockfiles

A lockfile records the concrete resolution result and usually contains checksum/integrity metadata, source URLs, or the dependency graph. Committing the lockfile ensures developers, CI, and release pipelines install the same dependency tree.

Principles:

- Commit the application's lockfile if supported by the ecosystem and workflow.
- Use reproducible installation commands based on the lockfile in CI.
- Do not automatically regenerate the lockfile outside reviewed dependency changes.
- Review lockfile diffs to identify new packages, version changes, registry changes, and transitive dependencies.
- Verify checksums/integrity if supported by the package manager.
- Protect the lockfile from unreviewed modifications.
- Keep manifest and lockfile synchronized; builds should fail when the two files are inconsistent according to tool rules.

A lockfile records resolution results, not a safety certification. It can also contain malicious packages if a change is introduced and missed during review.

### 5.3. Reproducible installs

CI should use lockfile-based installation modes rather than picking new versions dynamically. For example:

~~~bash
# Node.js: install the exact dependency tree locked in package-lock.json
npm ci

# Python: use a requirements file with pinned versions and hashes
python -m pip install --require-hashes -r requirements.txt

# Go: verify module checksums via the Go toolchain mechanism
go mod verify
~~~

The commands above are ecosystem examples. Verify the package manager version, lockfile, and registry configuration. With pip in `require-hashes` mode, every dependency must be pinned and supplied with a matching hash, including transitive dependencies. With Go, `go.sum` and the checksum database help verify module contents via Go's mechanism; they do not replace source checks and trust policies.

### 5.4. Hashes and checksums

Checksums help detect when a package artifact differs from recorded contents. It is important to understand where the hash is obtained from and who controls the reference source. If an attacker can alter both the package and the checksum over the same unprotected channel, hash verification does not help establish whether the package is trustworthy.

Combine:

- Lockfile integrity/checksums.
- Registry TLS and source authentication.
- Signatures or provenance where supported by the ecosystem.
- Registry immutability and auditing.
- Review of manifest/lockfile changes.
- Reproducible builds or independent verification where appropriate.

## 6. Registries, namespaces, and download sources

Package managers can access public registries, private registries, proxies/mirrors, Git repositories, local paths, or archive URLs. Each source creates a trust boundary.

### 6.1. Public and private registries

Public registries are convenient and have large ecosystems, but packages are published by many independent maintainers. Private registries allow an organization to control namespaces, access, and retention, yet still require protecting publishing credentials, proxy caches, and upstream synchronization processes.

Controls:

- Configure allowed registries per ecosystem and project.
- Use dedicated namespaces for internal packages.
- Protect package publish and delete permissions.
- Enable MFA/strong authentication for maintainers where supported by the platform.
- Separate read, publish, admin, and owner permissions.
- Enable audit logs for package creation, releases, and ownership changes.
- Use proxies/mirrors with cache integrity and clear upstream policies.
- Do not store registry tokens in repositories or logs.
- Control who can modify registry URLs in projects/runners.

### 6.2. Git and URL dependencies

Dependencies declared via Git URLs, branches, tags, or archive URLs can change over time or be replaced if the source is hijacked.

Prioritize:

- Pinning the full commit SHA instead of mutable branches.
- Verifying repository owner and source URL.
- Reviewing tags/releases and commit history.
- Storing archive checksums where appropriate.
- Never downloading scripts from URLs and executing them directly in the pipeline.
- Controlling redirects and TLS.
- Recording source references in the inventory/SBOM.

Git tags can be moved if repository policy permits. Pinning a commit SHA fixes the source revision, but it is still necessary to verify that the commit comes from a trusted repository/maintainer.

### 6.3. Package mirrors and proxies

Mirrors/proxies can improve availability, caching, and source control. However, if a mirror is compromised, mis-cached, or configured with unclear fallbacks, the package manager may download unintended content.

Check:

- Upstream sources and registry allowlists.
- Cache keys, immutability, and retention.
- Permissions to publish/overwrite/delete cache entries.
- TLS and authentication between clients, proxies, and upstreams.
- Handling when a package is missing from the mirror.
- Auditing of package fetches and cache mutations.
- Whether there is an out-of-policy fallback to a public registry.

## 7. Package permissions in build and runtime

Package code typically runs with the privileges of the installation, build, or application process. Permissions must be evaluated per stage:

| Stage | Examples of accessible permissions | Risk |
|---|---|---|
| Install | Filesystem, environment, network, package tokens | Secret exfiltration, payload download, file modification |
| Build | Source, build artifacts, signing context, cloud tokens | Injecting code into artifacts or stealing credentials |
| Test | Test databases, mock credentials, service endpoints | Accessing test data or unexpected network destinations |
| Runtime | Process memory, application identity, user data | Reading data, calling APIs, executing malicious behavior |
| Release/signing | Signing keys, registry publish tokens | Publishing modified packages/images or signing fake artifacts |

Do not run dependency installation on runners with production privileges unless necessary. Separate build/test from deploy/signing, use short-lived tokens, and grant privileges only after source/artifacts pass policy.

### 7.1. Reducing installation privileges

- Use ephemeral runners or isolated build environments.
- Do not provide production secrets to install/test jobs.
- Restrict network egress to necessary registries and endpoints.
- Run package scripts as an unprivileged user.
- Do not mount the Docker socket or unnecessary host credentials.
- Limit filesystem and resource usage.
- Consider disabling lifecycle scripts during the fetch/install phase if supported by the package manager and the application can still function properly.
- Review scripts that must run separately and execute them only in an appropriate sandbox.

Disabling all install scripts can break packages that require native builds or legitimate setup. If using a script-skipping mode, identify which packages need hooks, inspect their source, and run the required parts in a restricted environment.

### 7.2. Runtime dependencies

Runtime dependencies can access application data and privileges. Ensure:

- Only genuinely needed packages are kept in production artifacts.
- Dev/test dependencies are excluded from production images if supported by the build system.
- Packages with vulnerabilities are updated according to impact and reachability.
- Application identity uses least privilege.
- Workload network egress is restricted.
- Package changes and runtime behavior are monitored.
- Capability exists to roll back or rebuild artifacts from a verified dependency tree.

A package used only in testing can still pose a risk if the test runner holds secrets or internal access. Exposure depends on the execution environment, not just the `devDependency` label.

## 8. Evaluating a package before adding it

Before adding a new direct dependency, determine whether the package solves a real need and can be operated safely.

### 8.1. Identity and origin

- Are the name and namespace accurate?
- From which registry is the package published?
- Is the official repository linked and controlled?
- Do maintainers/owners have a clear history?
- Are there identically named packages or similar namespaces?
- Was the selected version published from the expected source?
- Are there signatures/provenance/attestations to verify?

### 8.2. Activity and project health

- Release cadence and change history.
- Number of genuinely active maintainers and review process.
- Issues/security advisories and response times.
- Support status, archived status, or end-of-life.
- Usage rights/license and distribution terms.
- Changes to owners, repository URLs, domains, or publishing workflows.
- Whether the maintainer bus factor is too low.

Metrics such as download counts, stars, and popularity are only reference signals. They can be manipulated and do not replace source, release, and permission reviews.

### 8.3. Code and behavior

- Does the package have install/postinstall/build scripts?
- Does it download binaries or code from other endpoints?
- Does it have native extensions, executables, or dynamic loaders?
- Does it read environment variables, the filesystem, SSH/configs, or credential paths?
- Are there network calls unnecessary for its functionality?
- Is there obfuscation, encrypted payloads, or unusual code?
- Are there significant changes compared to the previous version?

It is not always necessary to audit the entire source of a large dependency. Prioritize new packages, high-privilege packages, packages executing during install/build, packages handling sensitive data, and packages showing anomalous signs.

### 8.4. Replaceability

- Is there a standard library or an organization-approved package that meets the need?
- Can features be reduced or a small portion implemented safely in-house?
- Does the package pull in many unnecessary dependencies?
- Can the functionality be isolated into a separate service with narrow permissions?
- What is the future upgrade and maintenance cost?

Adding a dependency adds a trust relationship that must be maintained. The decision should weigh functional benefit, complexity, risk, and replaceability.

## 9. Vulnerabilities, exploitability, and reachability

A package having a CVE does not automatically mean the application is exploitable. It is necessary to determine the affected versions, exploitation conditions, used code paths, and accessibility by an attacker.

Evaluate:

1. Are the package and version within the advisory range?
2. Is the dependency actually installed into the artifact/runtime?
3. Is the vulnerable module or function called?
4. Can an attacker control inputs reaching that code?
5. Are specific configuration conditions or feature flags required?
6. Is there a mitigation or patch from the maintainer?
7. Is the package used in an environment with sensitive permissions or data?

### 9.1. Direct dependencies and reachability

Because direct dependencies are typically actively used by the development team, identifying callers and dependent features can be easier than for transitive dependencies. However, a package can be loaded automatically by a framework, plugin, or reflection, so searching for function names in source code is not always sufficient.

### 9.2. Prioritizing remediation

Prioritize based on:

- Vulnerability severity and known exploits.
- Whether the package is exposed to untrusted input.
- What privileges the package runs with during install/build.
- Whether the package can read secrets or sign/publish artifacts.
- Whether there is a public exploit or sign of a compromised release.
- Whether a stable and compatible patch is available.
- Whether a temporary workaround exists to reduce exposure.

Do not rely solely on CVSS or advisory counts. A lower-scoring vulnerability in a package processing public data or capable of reading secrets on a runner may require earlier remediation.

## 10. Dependency updates and change review

Dependencies need to be updated to receive security fixes and maintain platform compatibility. However, updates are also changes to trusted code, so a review process is required.

### 10.1. Update pull requests

A dependency update PR should show reviewers:

- Package and old/new versions.
- Manifest and lockfile diffs.
- Direct/transitive dependency changes.
- Changelog/release notes and breaking changes.
- Addressed security advisories.
- Source/registry and provenance.
- Install/build script changes.
- Test, scan, and compatibility results.

Do not auto-merge every update just because a bot created the PR or tests pass. For packages with high privileges, new install scripts, major versions, or registry/source changes, deeper review is required.

### 10.2. Update policy

- Security patches: prioritize according to SLA based on exposure.
- Minor/patch updates: automatically generate PRs and run tests/scans.
- Major updates: require compatibility and migration review.
- New packages: require owner, purpose, source, and appropriate approval.
- Compromised packages: halt updates/fetches, quarantine versions, and transition to incident response.
- End-of-life packages: plan replacement or an owned fork.

### 10.3. Rollback

Rollback must revert to a verified artifact/version, not merely downgrade the version in the manifest. Older packages may contain known vulnerabilities or credential compromises. Before rolling back:

- Identify the root cause of the faulty new release.
- Verify the older package version has not been revoked/compromised.
- Check the lockfile and registry source.
- Rebuild from reviewed source/lockfile.
- Monitor advisories and incident notices.
- Set a deadline to return to a patched version.

## 11. Package signatures, provenance, and attestations

Signatures and provenance help verify the origin, builder, or release process of a package. They complement checksums and lockfiles.

- **Checksum/integrity:** verifies whether artifact contents match a recorded digest.
- **Package signature:** verifies the artifact was signed by a specific key/identity.
- **Provenance:** describes the source, builder, workflow, and process that produced the artifact.
- **Attestation:** structured evidence bound to a subject such as a package digest, SBOM, or build result.

When verifying:

- Verify the signer/identity belongs to a trusted maintainer or publisher.
- Check the source repository, commit, and build workflow.
- Check the builder identity and environment.
- Match the package digest against the attestation's subject.
- Check timestamps, transparency logs, or certificate chains if used by the mechanism.
- Reject artifacts that fail policy or lack required evidence.

A valid signature does not prove code is benign. If a maintainer account or signing key is compromised, an attacker can sign a malicious package. Provenance must also be evaluated against a trust policy: which builders are allowed, which sources are allowed, and which workflows are trusted.

## 12. SBOM and dependency graphs

A Software Bill of Materials (SBOM) lists software components in an artifact or product, potentially including package name, version, supplier, checksum, license, and dependency relationships. An SBOM links packages to products and supports incident response during advisories or package compromises.

An SBOM can be generated from source, build, or artifact. Each approach has different coverage:

- Source-based SBOMs record declared dependencies but may miss manually downloaded packages or build plugins.
- Build-based SBOMs reflect dependencies resolved in the build environment.
- Artifact-based SBOMs describe components present in the released package/container, though they may miss dynamically loaded runtime dependencies.

Controls:

- Generate SBOMs for critical release artifacts.
- Bind SBOMs to immutable artifact digests.
- Use standard formats like SPDX or CycloneDX where appropriate.
- Record direct/transitive relationships if supported by tools.
- Store SBOMs alongside provenance and scan results.
- Update SBOMs when artifacts change.
- Use the inventory to query products affected by package advisories.

An SBOM does not prove packages are safe or guarantee absolute completeness. Record the generation source, tool version, timestamp, and scan scope.

## 13. Package policy and registry governance

Organizations can define policies to reduce risky packages before dependencies are introduced into projects.

Policies typically include:

- Allowing only approved registries.
- Blocking packages or versions identified as malicious.
- Requiring lockfiles and integrity metadata.
- Requiring owners for direct dependencies.
- Prohibiting end-of-life packages or incompatible licenses.
- Requiring signatures/provenance for critical artifacts.
- Restricting packages with install scripts or native binaries.
- Requiring review for Git/URL dependencies.
- Setting allowlists/denylists by namespace and ecosystem.
- Requiring scans and SBOMs prior to release.

Policies need an exception process. A package may require a temporary exception for compatibility or migration; exceptions must have an owner, justification, scope, expiration, and compensating controls.

Do not rely on static denylists as the sole mechanism because new packages and name variants appear continuously. Combine registry controls, provenance, review, scanning, and telemetry.

## 14. Common package ecosystems

Each ecosystem declares, locks, and verifies dependencies differently. Use the appropriate mechanism rather than applying a single rule across all of them.

| Ecosystem | Common manifest/lockfile | Points to check |
|---|---|---|
| JavaScript/Node.js | package.json, package-lock.json, yarn.lock, pnpm-lock.yaml | Registry scope, semver, lifecycle scripts, integrity, and npm tokens |
| Python | pyproject.toml, requirements.txt, poetry.lock, uv.lock, Pipfile.lock | Index URL, version/hash pinning, build backend, wheel/sdist, and setup/build code |
| Go | go.mod, go.sum | Module path, proxy, checksum database, replace directives, and private module settings |
| Rust | Cargo.toml, Cargo.lock | Crate source, registry configuration, build.rs, features, and checksums |
| Java | pom.xml, build.gradle, Gradle lockfile/verification metadata | Repository order, plugins, transitive resolution, checksum/signature verification |
| .NET | .csproj, Directory.Packages.props, packages.lock.json | NuGet source mapping, package source, lock mode, and package signature policy |
| PHP | composer.json, composer.lock | Packagist/private repositories, plugins, script events, and dist/source references |
| Ruby | Gemfile, Gemfile.lock | Source, gem version, native extensions, gemspec, and install/build behavior |

Filenames and features depend on tool versions. A project may use multiple package managers or lockfiles. Check all manifests in the repository, workspace/monorepo, and sub-packages.

### 14.1. Notable configurations

- npm can use `package-lock` and `npm ci` to install from the lockfile; lifecycle scripts still need evaluation.
- Python can use hash-checking mode with requirements files to verify artifacts; every resolved dependency must be pinned and hashed.
- Go records module checksums in `go.sum` and has a checksum database mechanism; private modules and `replace` directives must be checked.
- Gradle has dependency locking and dependency verification metadata; they must be configured to actually enforce.
- NuGet supports package source mapping and package signature verification; verify which package sources are selected.
- Cargo has lockfiles for applications/binaries and can execute crate build scripts.

Do not assume lockfile or signature verification is enabled simply because the corresponding file exists. Verify CI commands, package manager configurations, and actual build results.

## 15. Direct dependencies in monorepos and multi-environment setups

A monorepo may contain multiple applications, libraries, services, and internal packages. A dependency declared at the workspace root may be used by multiple packages; another package may declare its own version.

Controls:

- Inventory per application/package, not only at the repository root.
- Identify workspace/shared dependencies and owners.
- Check lockfiles per package manager/workspace.
- Prevent test packages or internal tools from automatically entering production artifacts.
- Separate internal registries/namespaces.
- Review dependency changes affecting multiple services.
- Monitor version divergence and duplicate packages.
- Attach SBOMs to each released artifact/service.

A package might only be used in staging, yet the pipeline might still install it on a runner with production privileges. Classify by execution environment and credentials, not solely by target environment.

## 16. Detecting and responding to a compromised dependency

When notified of a malicious package, compromised maintainer, or revoked release, determine where the package appeared and what permissions it may have run with.

Process:

1. Identify package name, ecosystem, version, registry/source, and affected timeframe.
2. Search manifests, lockfiles, SBOMs, build logs, artifacts, and registries.
3. Identify jobs/runners that installed or executed the package.
4. Check secrets, tokens, filesystems, and networks accessible to those jobs.
5. Isolate runners or pipelines showing signs of compromise.
6. Revoke/rotate credentials that the package could have read.
7. Quarantine the package version and prevent the resolver from continuing to download it.
8. Verify artifacts built during the affected timeframe; rebuild from a clean dependency tree.
9. Check runtime/production if the package has been released or deployed.
10. Update lockfiles, registry policies, SBOMs, and advisory tracking.
11. Document the incident, evidence, owner, and recovery decisions.

Simply removing the package from the manifest is insufficient if the package already ran and may have exfiltrated credentials. Investigate runner/workload privileges and revoke potentially exposed credentials.

### 16.1. Searching for impact scope

Search by:

- Package name, namespace, and ecosystem.
- Affected version or version range.
- Registry URL and package digest.
- Manifests/lockfiles across repositories.
- SBOMs of released artifacts.
- CI job runs, runner IDs, and build timestamps.
- Package caches, proxies/mirrors, and artifact stores.
- Runtime images, container layers, and deployment releases.

Lockfiles and SBOMs speed up discovery, but may miss dynamically downloaded or manually installed packages. Combine build telemetry and runtime inventory during investigations.

## 17. Example: adding a direct dependency to an application

An application needs image processing, and the development team wants to add the `image-helper` package from a public registry. The package has a name similar to a popular library, high download counts, and installation instructions requiring a post-install script. The pull request only changes the manifest, lacks an owner, and does not explain the source or rationale for choosing the package.

Review discovers:

- Namespace and repository do not match the project the team intended to use.
- The package recently transferred maintainers and had a new release outside its historical pattern.
- The install script downloads an additional binary from an unapproved domain.
- The constraint allows automatically accepting new versions.
- The CI runner installing the package has read access to some secrets unnecessary for testing.

Handling process:

1. Halt the merge and verify package name, namespace, registry, and maintainer.
2. Compare the package with the official library or approved alternatives.
3. Determine if a new dependency is truly needed or if an existing library suffices.
4. If proceeding, pin an appropriate version and update the lockfile.
5. Review install/build scripts, binary sources, and provenance.
6. Run installation in an isolated runner without production secrets and with egress restrictions.
7. Run tests, SCA, malware scans, and generate an SBOM for the artifact.
8. Record owner, purpose, source, and update policy in the inventory.
9. Include the package in a release only after policy and review pass.

This example shows that package popularity is insufficient to determine trust. A new direct dependency must be treated as a supply chain change: it adds source code, executable code, a dependency tree, and operational responsibility.

## 18. Security baseline for direct dependencies

| Domain | Recommended baseline |
|---|---|
| Ownership | Every direct dependency has an owner and business/technical purpose |
| Source | Clear registry/namespace; Git/URL sources are pinned and reviewed |
| Version | Intentional constraints; avoid floating/latest for production builds |
| Lockfile | Commit, review diffs, and run reproducible installs in CI |
| Integrity | Verify checksums; verify signatures/provenance when required by policy |
| Install scripts | Inventory lifecycle/build hooks and execute with least privilege |
| Identity | Do not grant production secrets to dependency install/test jobs |
| Registry | Allowlists, namespace control, publish permissions, and auditing |
| Update | PRs include changelogs, diffs, advisories, sources, and test evidence |
| Vulnerability | Evaluate version, reachability, exposure, and exploitability |
| SBOM | Bind dependency inventory to artifact digests and releases |
| Runtime | Include only required dependencies in production; restrict application identity |
| Incident | Capability to quarantine versions, scope impact, and rotate credentials |
| Lifecycle | Replace end-of-life packages and remove unused dependencies |

Exceptions require an owner, justification, scope, expiration, and compensating controls. Do not allow new dependencies to be added without identifying who is accountable for updates and handling advisories.

## 19. Controlled direct dependency review process

A practical review can follow this sequence:

1. **Confirm scope:** repository, application/package, environment, package manager, and allowed registries.
2. **Build inventory:** direct dependencies, version constraints, lockfile versions, owners, and purposes.
3. **Verify identity:** package name, namespace, maintainer, repository, registry, and source URL.
4. **Check source:** public/private registries, mirrors, Git/URL dependencies, redirects, and fallbacks.
5. **Check version/integrity:** lockfile, checksums, immutable versions, signatures, and provenance.
6. **Check execution:** install scripts, build plugins, native binaries, network, and filesystem access.
7. **Check dependency tree:** transitive packages, duplicate versions, abandoned packages, and advisories.
8. **Assess exposure:** runtime/build/test, secrets, identity, network, and accessible data.
9. **Review updates:** manifest/lockfile diffs, changelogs, maintainer changes, tests, and scans.
10. **Check artifacts:** SBOMs, digests, provenance, signatures, and actual dependencies in the release.
11. **Model attack paths:** manifest → resolver → registry → package → install/build → artifact/runtime.
12. **Remediate and verify:** pin sources/versions, narrow permissions, replace packages, or update policies.

Install and test packages only in approved, isolated environments containing no production credentials. Do not run suspicious install scripts on developer machines or shared runners to test whether they are malicious.

## 20. Testing checklist

| Case | Expected result |
|---|---|
| Direct dependency lacks owner/purpose | PR requires adding the missing information |
| Package name closely resembles a popular package | Verify namespace and source before acceptance |
| Internal package resolved from public registry | Registry policy blocks or detects it |
| Manifest allows uncontrolled version changes | Review narrows constraint and uses lockfile |
| Lockfile modified outside a dependency PR | CI detects unreviewed diff |
| Package artifact does not match integrity metadata | Install/build fails |
| Package introduces a new install script | Review source and execution privileges |
| Package downloads binary from domain outside allowlist | Egress policy blocks or requires an exception |
| Untrusted PR installs dependencies | Runner holds no production secrets |
| Package has an advisory | Owner exists, reachability and remediation assessed |
| Maintainer/ownership changes | Alert triggered and trust re-reviewed |
| Package version is quarantined | CI does not continue fetching from out-of-policy cache/mirror |
| Dependency update PR | Includes manifest/lockfile diff, changelog, and test evidence |
| Artifact released | SBOM/digest/provenance bound to the exact release |
| End-of-life package | Replacement plan or time-bound exception exists |
| Compromised dependency | Affected runners/artifacts identified and related credentials rotated |
| Unused package | Removed from manifest and dependency tree |

Record the repository, package name, ecosystem, version, registry, lockfile diff, test identity, artifact digest, and timestamp. Do not store registry tokens, credentials, or secret contents in evidence.

## 21. Common mistakes

- **Reviewing only the manifest:** missing lockfiles, transitive dependencies, and actual packages in artifacts.
- **Assuming direct dependencies are safer than transitive ones:** direct packages can still be compromised and pull in an entire tree.
- **Using overly broad version ranges:** builds can pull in unreviewed releases.
- **Treating the lockfile as a safety certification:** a lockfile only records resolution results and integrity metadata.
- **Relying solely on download counts/stars:** popularity does not prove identity, source, or safe code.
- **Failing to check namespaces/registries:** risks installing counterfeit packages or encountering dependency confusion.
- **Ignoring install scripts:** code can execute before the application is even built.
- **Installing dependencies on runners with production secrets:** malicious packages can steal credentials during installation.
- **Using mutable Git branches:** dependency contents can change between builds.
- **Trusting checksums from the same unprotected source:** an attacker can alter both the artifact and the checksum.
- **Auto-merging all dependency updates:** missing maintainer changes, new scripts, and source changes.
- **Not generating SBOMs:** makes finding affected artifacts difficult when a package receives an advisory.
- **Scanning only for CVEs:** missing malware packages, source takeovers, and malicious releases without CVEs yet.
- **Failing to distinguish build-only from runtime:** leads to inaccurate exposure and remediation assessments.
- **Only removing the package during an incident:** forgetting to rotate credentials and inspect released artifacts.
- **Having no owner for dependencies:** outdated packages or advisories go unhandled.

## 22. Self-check

1. How does a direct dependency differ from a transitive dependency?
2. What distinct roles do a manifest, lockfile, and package artifact serve?
3. Why can a direct package still expand the attack surface through the dependency tree?
4. Which weaknesses do typosquatting and dependency confusion exploit?
5. How can install scripts impact a runner?
6. What risks do version pinning and lockfiles mitigate, and which risks do they not solve?
7. What do checksums, signatures, and provenance prove?
8. Why is package popularity insufficient to verify trust?
9. How should reachability and exposure be evaluated when a package has a CVE?
10. Why should build/test runners not hold production secrets during dependency installation?
11. How do SBOMs help determine the impact scope of a package compromise?
12. When a dependency is compromised, why must runners, artifacts, and credentials be checked rather than just deleting the package?

Once you can answer these questions, you can inventory direct dependencies, verify package identities and download sources, lock resolution, evaluate install/build behavior, and manage updates by risk. A direct dependency is an intentional trust choice by the project; it must be reviewed, monitored, and removed when it no longer meets security or operational requirements.
