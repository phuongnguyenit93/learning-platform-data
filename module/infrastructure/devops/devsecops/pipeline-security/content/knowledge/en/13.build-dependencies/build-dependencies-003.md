# Direct, Transitive, and Build-Time-Only Dependencies

A CI/CD pipeline executes more than just repository code. It also downloads and uses libraries, packages, plugins, compilers, build tools, generators, actions, container images, and many other components. A change in any dependency can alter the code executed or the artifact produced. If the pipeline does not know where dependencies come from, which versions are selected, and which components participate in the build process, the organization will struggle to verify build integrity.

Three important groups must be distinguished:

- **Direct dependency:** a component explicitly declared and used directly by the project.
- **Transitive dependency:** a component pulled in by another dependency, potentially across multiple levels.
- **Build-time-only dependency:** a component needed to compile, test, package, or generate artifacts, though not necessarily included in the product's runtime.

These three groups can overlap. A compiler or plugin may be declared directly while existing only in the build environment. A runtime library may pull in many transitive dependencies. A build tool may be packaged inside a builder image without appearing in the production runtime image. Proper classification helps select appropriate version pinning, vulnerability scanning, privilege restriction, and artifact verification strategies.

## 1. The Dependency Graph Model

Software dependencies should be viewed as a directed graph. Each node is a package, module, plugin, tool, or image; each edge represents a dependency relationship or a requirement for another component to perform a task.

Example:

~~~text
Application
├── HTTP library (direct)
│   ├── parser (transitive)
│   │   └── utility (multi-level transitive)
│   └── TLS helper (transitive)
└── framework (direct)
    └── logging API (transitive)

Build environment
├── compiler (build-time)
├── build plugin (build-time)
│   └── archive library (transitive build-time)
└── test runner (build-time)
~~~

A single dependency can be pulled in by multiple branches of the graph. Removing only one dependency path while another path remains still leaves that package in the build. Therefore, when investigating vulnerabilities or version changes, you must trace all paths from root dependencies to the affected component.

The dependency graph also changes with platform, architecture, runtime version, build profile, and resolver options. The same manifest file can yield different graphs if the lockfile, registry, or build environment differs. Record both the manifest and the actual resolution output.

## 2. Distinguishing Direct, Transitive, and Build-Time-Only

| Group | How It Is Introduced | Where Can It Appear? | Primary Controls |
|---|---|---|---|
| Direct dependency | Explicitly declared by the project | Source, runtime image, or build environment | Owner, purpose, version, APIs used |
| Transitive dependency | Required by another dependency | Runtime, build, or test depending on graph branch | Lockfile, graph analysis, source, and pull-in path |
| Build-time-only dependency | Required by build/test/packaging tools | Builder, runner, build container, or test environment | Privilege isolation, tool/plugin pinning, provenance, and cleanup |

You cannot conclude a package is build-time-only solely from its name or declaration location. A plugin used during the build phase can generate code included at runtime; a test utility can accidentally be packaged into a production image. Examine how the build system classifies scopes and inspect the final artifact.

Similarly, a transitive dependency does not mean low importance. A deeply nested package may parse untrusted data, process archives, or execute on every application request. It can have major impact even if developers did not declare it directly.

## 3. Direct Dependencies: The Project's Responsibility

Direct dependencies usually reflect architectural choices made by the development team. Each dependency needs a clear purpose, an owner, and a justification for not using built-in platform functionality.

When adding a direct dependency, evaluate:

- Which application functionality requires this package?
- Can a standard library or an already organization-approved component be used instead?
- Is the package actively maintained and published from an official source?
- Which version is selected, and what is the update policy?
- What permissions, install scripts, or network access does the package require?
- Are the license and terms acceptable?
- Does the package pull in large or sensitive transitive dependencies?
- Who will handle vulnerability advisories and replace it if it becomes unmaintained?

Do not add a package simply because an Internet example uses it. Every new dependency expands the attack surface, update overhead, and inventory count. If only a small function is needed, weigh the cost and risk of adding an entire large library.

## 4. Transitive Dependencies: Hidden Risks in the Graph

Transitive dependencies are rarely monitored directly by developers, yet they can still be downloaded and executed at build or runtime. They can be pulled in across multiple levels and appear in multiple versions within the same graph.

Common risks:

- A dependency updates a transitive version without changing the application's manifest.
- Two libraries require different versions of the same package.
- The resolver picks different versions depending on timing or environment.
- A transitive package suffers namespace takeover or a malicious release.
- A vulnerability in a deep package affects many applications.
- An unmaintained dependency remains pinned through a dependency chain.
- A package ends up in runtime even though the team believed it was build-only.

Use a lockfile or equivalent mechanism to record resolved versions. Scanners must analyze the full graph, not only the list of direct dependencies. When an alert fires, identify the dependency path, actual version, usage scope, and exploitability within the application.

Do not remove a transitive package by manually editing the lockfile if the resolver can reintroduce it. Upgrade the root dependency, use controlled overrides/resolutions, or replace the dependency branch following ecosystem guidance.

## 5. Build-Time-Only Dependencies

Build-time dependencies include compilers, linkers, build plugins, package manager plugins, code generators, transpilers, test runners, linters, formatters, SAST/SCA tools, and packaging tools. Some components run only in the pipeline yet have access to read source code, environments, and job credentials.

Points to control:

- Build tools can execute scripts or plugins selected by the repository.
- Package managers can run lifecycle hooks during install or build.
- Compilers/plugins can download additional binaries or modules.
- Test runners can load untrusted test code and fixtures.
- Code generators can produce source or configuration files placed into the artifact.
- Build images may contain far more tools than runtime images.
- Build caches may store data from previously executed plugins or scripts.

Do not assume a build-time dependency is safe just because it is absent from the production image. It can still corrupt artifacts, read secrets, alter outputs, or exfiltrate data during the build.

Separate builder and runtime images using multi-stage builds. Copy only necessary outputs into the runtime image; do not carry package managers, compilers, credentials, or build caches into the final image unless required.

## 6. Scope Classification in Manifests and Build Systems

Ecosystems use different scope names. For example:

- JavaScript/Node.js distinguishes `dependencies` and `devDependencies`.
- Maven has scopes such as `compile`, `runtime`, `test`, and `provided`.
- Gradle has configurations such as `implementation`, `runtimeOnly`, `testImplementation`, and plugin classpaths.
- Python uses dependency groups or optional extras depending on the management tool.
- .NET distinguishes package references and tooling components by project/build.
- Rust has `dependencies` and `dev-dependencies`.

Scope names are not always equivalent across ecosystems. Read the resolver documentation and check actual build outputs. A package in `devDependencies` may still be invoked by build scripts; a build plugin may be loaded into a daemon or long-lived execution environment.

Record:

1. Which manifest declares the dependency.
2. Which scope is declared.
3. Which resolver selects the version.
4. Which lockfile or metadata records the result.
5. Which components are downloaded into the builder.
6. Which components appear in the runtime image or final package.
7. Which scripts or plugins execute during install/build.

Do not inspect manifest files by eye alone. Use ecosystem commands or tools to export the dependency tree and compare it against the actual artifact.

## 7. Lockfiles and Dependency Graph Reproducibility

Manifests typically specify acceptable version ranges; lockfiles record exact versions and metadata needed for the resolver to recreate the graph. Lockfiles reduce discrepancies across developer machines, runners, and builds.

Good practices:

- Commit lockfiles to the repository when supported by the ecosystem.
- Use install modes that honor the lockfile in CI.
- Do not automatically update lockfiles in release jobs without review.
- Review lockfile diffs just like source code changes.
- Inspect new packages, new versions, new registries, and added transitive dependencies.
- Verify integrity hashes or checksums recorded by the package manager.
- Generate lockfiles using a controlled package manager version.
- Do not edit lockfiles manually unless required by tooling and the change is verified.

Example with npm:

~~~bash
npm ci
~~~

This command installs from `package-lock` and is suitable for CI when the lockfile is properly governed. It does not by itself prove packages are safe; you still need to verify registries, integrity, install scripts, and dependency policies.

For Python, management tools can produce lockfiles or pinned requirements with hashes. Choose an install mode with hash verification and avoid installing from disallowed sources. For Maven or Gradle, pin plugin and dependency versions while governing repository resolution.

Lockfiles also need intentional updates. A stale lockfile can retain known vulnerabilities; an unreviewed automatic update can pull in a compromised version. Balance reproducibility with security updates.

## 8. Registry Source Control and Preventing Dependency Confusion

Package managers can fetch dependencies from public registries, private registries, mirrors, or multiple sources simultaneously. Unclear source configuration can cause internal packages to be replaced by identically named packages on public registries.

Controls:

- Use an internal registry or managed proxy as the standard access point where appropriate.
- Declare namespaces/scopes for internal packages.
- Restrict allowed sources by project or package manager.
- Avoid automatic fallback to public registries for internal namespaces.
- Protect package and namespace publish permissions.
- Verify package name, owner, registry URL, and metadata before adding a dependency.
- Use lockfiles and integrity hashes to fix selected content.
- Monitor registry configuration changes in repositories and runner images.

Dependency confusion occurs when a package manager looks up an internal package at one source, but priority or fallback settings allow fetching an identically named package from a public registry. Typosquatting exploits misspelled or similar package names. Inspect both source and name, not just version.

Do not allow package install scripts or build tools to download arbitrary binaries from the Internet unless required by the task. Use egress policies and mirrors to reduce uncontrolled download sources.

## 9. Version Pinning, Checksums, and Immutability

Version pinning ensures the build selects intended content. Assurance increases when version identification is combined with integrity verification.

Identification layers:

| Mechanism | What It Identifies | Limitations |
|---|---|---|
| Version range | Set of versions the resolver may choose | Does not fix a single version |
| Exact version | Requested version | Registry content still needs integrity verification |
| Lockfile | Resolved versions and graph | Must be reviewed and updated securely |
| Checksum/hash | Exact byte content | Hash value must come from a trusted source |
| Signature | Signer identity and signed content | Requires verifying trust root and key status |
| Digest | Immutable image/artifact content | Does not by itself prove origin or safety |

Do not use checksums fetched from the same untrusted channel as the binary as independent proof. With package managers, use integrity metadata verified by the resolver and controlled registries. With container images, pin digests and verify signatures/provenance. With actions and reusable workflows, pin full commit SHAs and review sources.

Pinning does not replace updating. You need a reviewed upgrade process, vulnerability checks, and controlled rollback. Do not stay pinned to a known malicious version merely because the build needs reproducibility.

## 10. Build Scripts and Lifecycle Hooks Are Executable Code

Installing dependencies is not always just downloading files. Package managers can run lifecycle scripts, plugins, or hooks. These scripts can execute with runner privileges and access data granted to the job.

Consider:

- Install scripts declared inside packages.
- Plugins running during resolution or compilation.
- Build files that can invoke a shell, download scripts, or modify the environment.
- Test setups that can execute code from the repository or dependencies.
- Generators that can read files out of scope and create outputs.
- Hooks that can run during install, build, or publish steps.

Measures:

- Install dependencies only from approved sources.
- Review lifecycle scripts before granting high privileges.
- Disable or restrict install scripts if the ecosystem supports it and the project does not need them.
- Run install/build on ephemeral runners without production secrets.
- Restrict network egress and filesystem permissions.
- Separate build from publish and deploy.
- Record tool versions, dependency graphs, and verification results.

Do not run package installs from untrusted pull requests in jobs that hold write tokens or release secrets. If code inspection is needed, use a dedicated job with read-only permissions and an isolated runner.

## 11. Dependency Caches and Poisoning Risks

Caches reduce build times, but they can also carry data between runs. If an untrusted job can write to a cache used by a release job, an attacker can attempt to taint dependencies, compiler outputs, or reloaded scripts.

Cache design must:

- Partition caches by trust boundary, repository, and job type.
- Use keys based on lockfiles, tool versions, OS/architecture, and essential build configs.
- Prevent fork jobs from writing caches used by release jobs.
- Never cache credentials, secret files, or entire workspaces.
- Enforce read/write permissions and retention limits.
- Verify content after restore if the cache can affect artifacts.
- Clear caches when a compromised dependency or runner is discovered.
- Log cache source and cache key for every build.

Caches should be treated as untrusted input data until verified. Do not assume a cache is safe solely because it is stored inside the official CI system; cache write permissions and how keys are constructed are the deciding factors.

## 12. Managing Dependencies in Builder and Runtime Images

Many pipelines build container images using multi-stage builds. The builder needs compilers, package managers, and test tools; the runtime typically needs only the binary and runtime libraries.

Good practices:

- Use a dedicated builder image with a controlled version/digest.
- Use a minimal, approved runtime base image.
- Do not copy toolchain directories, caches, or credentials into the runtime stage.
- Pin base images by digest.
- Scan both the builder image and the runtime image under appropriate policies.
- Record an SBOM for the final artifact and, when needed, for the builder.
- Verify that the final artifact contains no unexpected build-only packages.
- Update base images and toolchains through a reviewed process.

A package may be marked build-time-only, yet its output may be embedded in the binary. A runtime SBOM might not list the compiler, but the compiler remains a critical part of the build supply chain. Store builder, toolchain, and provenance information to trace how the artifact was produced.

## 13. Assessing Vulnerabilities by Dependency Path and Impact

Alert counts alone do not reflect full risk. You need to determine where the affected package resides, whether it is loaded or executed, and whether it can impact the artifact or runtime.

When receiving an alert:

1. Identify the package, ecosystem, version, and source.
2. Find the dependency path from the application or build tool to the package.
3. Determine whether the package belongs to runtime, build, test, or an optional feature.
4. Check whether functions or code paths call the affected component.
5. Evaluate exploitability within the pipeline environment.
6. Check whether a patch or safe version is available.
7. Assess impact on already released artifacts and prior builds.
8. Record the decision to upgrade, mitigate, or accept time-bound risk.

Do not ignore a vulnerability just because the package is transitive or build-time. A vulnerability in a build plugin can modify an artifact before release; a test package can execute code on a runner holding secrets. Conversely, an alert with no execution path in a specific environment may be prioritized differently if backed by clear evidence.

## 14. Dependency Updates and Change Control

Dependency updates must happen continuously, yet remain reviewable and traceable.

A suitable workflow:

1. Monitor advisories and releases from official sources.
2. Open a pull request updating the manifest/lockfile.
3. Display the dependency graph diff, new packages, changed versions, and sources.
4. Run unit/integration tests and security scans.
5. Verify checksums, signatures, or provenance per package type.
6. Review changes to scripts, plugins, and permissions.
7. Merge under branch protection.
8. Build a new artifact and record the commit SHA along with the dependency snapshot.
9. Monitor post-release errors and keep a rollback plan ready.

Automating pull request creation does not mean auto-merging every update. Patch/minor/major updates can be categorized, but scrutiny must increase when a package holds high privileges, changes sources, adds install scripts, or affects cryptography, authentication, parsers, or build tools.

Do not postpone security updates indefinitely. If an upgrade is not yet possible, document the owner, reason, compensating controls, and review date.

## 15. SBOM and Provenance for Dependencies

An SBOM describes the components included in a product or artifact. Provenance describes how an artifact was created, including source, builder, and build process. The two forms of evidence complement each other.

An SBOM should distinguish or provide sufficient metadata to identify:

- Package name, version, and ecosystem.
- Supplier/author when available.
- PURL or standard component identifier.
- Dependency relationships.
- License and checksum if supported.
- Runtime/build scope if the tool can represent it.
- The artifact or image described by the SBOM.

Provenance needs to link the artifact to:

- Repository and commit SHA.
- Workflow and builder identity.
- Toolchain and key build parameters.
- Dependency lockfile or snapshot.
- Build timestamp and run identifier.
- Output artifact digest.

An SBOM does not by itself prove components are safe; provenance does not by itself prove dependencies have no vulnerabilities. Verify signatures/attestations and enforce policies at publish/deploy steps. When a new vulnerability emerges, SBOMs help locate affected artifacts without guessing from the current manifest.

## 16. Privilege Separation Between Dependency Resolution, Build, and Publish

Different stages require different permissions:

| Stage | Appropriate Permissions | Permissions to Avoid |
|---|---|---|
| Resolve dependency | Read allowed registries and mirrors | Publish packages or deploy |
| Install/build | Read source, dependencies, and write temporary workspace | Production secrets, repository admin permissions |
| Test/scan | Read artifact/source and write results | Write to release registries or sign artifacts |
| Publish | Write only to the right package/repository after gates | Full registry or cloud admin |
| Sign | Call signing service for verified artifacts | Export private keys or sign arbitrary content |
| Deploy | Read artifact by digest and update the right environment | Modify dependency sources or workflows |

If dependency scripts can run during install/build, do not grant publish credentials to that same job. Separate the publish job after the artifact is created, inspected, and passed through an integrity-protected channel. The publish job receives only the artifact by digest and short-lived tokens.

Do not pass secrets through caches or artifacts between stages. If a later job needs authentication, obtain a separate identity within that job.

## 17. Example: Handling a Vulnerability in a Transitive Dependency

A scanner detects a critical vulnerability in a `parser` package inside the dependency graph. The application does not declare this package directly; it is pulled in by an HTTP library.

Procedure:

**Determine impact**

- Export the dependency tree from the active lockfile.
- Trace the path from the HTTP library to `parser`.
- Check whether `parser` appears in runtime or only in tool/test scope.
- Identify the actual version and released artifacts containing the package.
- Check whether code paths process untrusted data through `parser`.

**Select remediation**

- Upgrade the HTTP library to a version that replaces the transitive dependency.
- If no suitable release exists yet, use a controlled override/resolution if compatible.
- Run regression tests and security scans across the full graph.
- Consider input restrictions or disabling affected functionality as a temporary measure.
- Do not manually delete the package from the lockfile if the resolver will pull it back or the application still needs that API.

**Verify and release**

- Review the lockfile diff and dependency path.
- Verify the registry, integrity metadata, and new version.
- Rebuild from a protected commit.
- Generate a new SBOM and provenance.
- Publish the new artifact by digest.
- Assess whether older artifacts need replacement or revocation.

This example shows that transitive dependencies must be managed as real components of the product even though they do not appear in the top-level manifest.

## 18. Checking Dependencies with Policies and Security Gates

A pipeline can enforce the following gates:

- Manifest and lockfile must be consistent.
- No dependencies from registries outside the allowlist.
- No unreviewed new packages when privileges or risks are high.
- Dependencies must have versions/integrity pinned per policy.
- No packages or versions on the denylist.
- Vulnerabilities exceeding thresholds cannot proceed without an exception.
- Licenses must satisfy policy.
- Build plugins and actions must come from approved sources.
- Builder and runtime images must have verified digests.
- SBOM and provenance must be generated, signed, or attested per policy.
- Deployed artifacts must match the digest and evidence of the approved build.

Gates should distinguish warnings from blocking conditions. A critical flaw or identified malicious dependency can block immediately; a license warning may require legal review; a low-risk vulnerability can be tracked under an SLA. Every exception must have an owner, reason, expiration, and evidence.

## 19. Common Mistakes

- **Scanning only direct dependencies:** misses multi-level transitive packages.
- **Ignoring build-time dependencies:** fails to recognize plugins/compilers can alter artifacts or read secrets.
- **Not committing lockfiles:** each build can resolve a different graph.
- **Trusting exact versions as sufficient:** ignores checksums, signatures, and registry sources.
- **Letting package managers access all registries:** increases dependency confusion risk.
- **Running install scripts with high privileges:** untrusted dependencies can execute code in jobs holding secrets.
- **Sharing caches across different trust levels:** creates a cache poisoning vector.
- **Scanning only the runtime image:** overlooks the builder and toolchain that produced the artifact.
- **Not inspecting the final artifact:** build-only packages can slip into the runtime image.
- **Auto-updating lockfiles without review:** pulls unexpected changes into releases.
- **Ignoring packages because they were not declared directly:** leaves graph vulnerabilities unaddressed.
- **Treating an SBOM as a safety certification:** an SBOM describes components but does not verify them.
- **Not linking provenance to dependency snapshots:** makes it hard to tell which graph produced an artifact.

## 20. Completion Criteria for a Build Dependency Management Cycle

A pipeline can be considered to have controlled dependency management when:

1. Direct, transitive, and build-time-only dependencies are identified.
2. The dependency graph is generated from the actual resolver and lockfile.
3. Every direct dependency has a clear purpose and owner.
4. Registries, namespaces, and download sources are restricted.
5. Lockfiles are managed, reviewed, and used in CI.
6. Versions and contents are pinned or verified with integrity metadata.
7. Build scripts, plugins, and lifecycle hooks are treated as executable code.
8. Caches are partitioned by trust boundary and contain no credentials.
9. Builder and runtime images are separated, scanned, and pinned.
10. Scanners analyze the entire dependency graph and support tracing dependency paths.
11. SBOM and provenance link the artifact to source, builder, and dependency snapshot.
12. Security gates block disallowed dependencies or out-of-policy vulnerabilities.
13. Update, exception, and rollback processes have owners and expirations.
14. Evidence exists that the final artifact contains only expected components.

If a dependency's scope or source cannot yet be determined, document the gap and investigate before granting release permission. Do not treat successful package manager installation as proof that dependencies are valid or safe.

## 21. Frameworks and Reference Documents

The following resources support dependency and build management:

- **NIST SP 800-218, Secure Software Development Framework (SSDF):** secure software development practices and build process protection.
- **NIST SP 800-161 Rev. 1, Cybersecurity Supply Chain Risk Management Practices:** software supply chain risk management.
- **OWASP Dependency-Check and Dependency-Track:** dependency risk analysis and tracking.
- **OWASP Software Component Verification Standard (SCVS):** framework for verifying software components.
- **SLSA:** provenance and assurance levels for the build process.
- **CycloneDX and SPDX:** SBOM formats.
- **Corresponding package manager documentation:** lockfiles, integrity verification, repository configuration, and lifecycle scripts.
- **Container builder documentation:** multi-stage builds, image digests, caching, and secret handling.

Scope names, lockfiles, and resolver behaviors vary across ecosystems. Cross-reference documentation for the active tool versions, inspect the actual dependency graph, and verify the output artifact. The objective is to know exactly what code is pulled into the pipeline, why it is present, who is accountable, and what evidence ties it to the released build.
