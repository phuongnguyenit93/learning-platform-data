# Package registry

A package registry is a service that stores, manages, and distributes packages so applications, libraries, and build tools can declare, download, and use dependencies. Registries may serve numerous ecosystems such as npm, PyPI, Maven, NuGet, RubyGems, Go modules, Cargo, or operating system packages. An organization may use public registries, private registries, proxy/cache registries, or a hybrid model to distribute internal and external packages.

Within the Development and CI/CD attack surface, the package registry is a critical trust boundary of the software supply chain. A malicious or substituted package can be downloaded onto developer machines, CI runners, build agents, and ultimately appear in production applications. Exposed publish credentials can allow attackers to release spoofed versions under internal package names; misconfigured registries can cause private packages to be fetched from public registries or leak internal package names. Registries also store metadata about projects, dependencies, versions, and release activity, which can disclose system architecture.

Securing package registries requires inventorying package sources and repositories, distinguishing public/private scopes, authenticating and restricting publish/pull permissions, protecting release workflows, verifying package origin and integrity, managing dependencies/lockfiles, controlling proxies/caches, and monitoring changes. The entire path from source and build pipelines to registries, package managers, and runtime environments must be examined.

## 1. Role of package registries in the software lifecycle

A typical dependency and package release flow includes:

1. Developers declare dependencies in project manifests.
2. Package managers read registry configurations, version constraints, and lockfiles.
3. Clients download packages directly or through proxies/caches.
4. CI installs dependencies, runs build/test scripts, and creates artifacts.
5. Pipelines package internal libraries or products.
6. Packages are published to registries with versions and metadata.
7. Other projects or environments download published packages.
8. Dependencies are updated, replaced, or removed per lifecycle.
9. SBOMs and release records link packages to consuming products.

Each step can introduce code or data from another trust domain into the system. A registry can authenticate a publisher, but cannot inherently prove package source code is safe. Package managers can verify checksums, yet checksums taken from compromised metadata are insufficient to prove publisher trustworthiness. CI may install packages from an internal registry, while a proxy registry can still forward content from public upstreams.

## 2. Types of registries and repositories

| Type | Purpose | Control points |
|---|---|---|
| Public registry | Distribute public packages to the community | Publisher identity, package name, version, and upstream trust |
| Private registry | Store internal or restricted packages | Authentication, namespaces, access scopes, and metadata |
| Proxy registry | Forward requests to upstream registries | Upstream allowlists, cache integrity, and policies |
| Group/virtual registry | Consolidate multiple repositories into one endpoint | Priority order, routing, and namespace collisions |
| Hosted repository | Store organization-published packages | Publish permissions, version immutability, and retention |
| Remote/cache repository | Cache packages from external sources | Cache poisoning, freshness, and origin |
| OS package repository | Provide operating system packages | Repository signing, mirrors, and patch lifecycles |
| Artifact repository | Manage multiple artifact types, packages, and build outputs | Segmentation across packages, container images, and binaries |

A single registry product may provide multiple repository types within one platform. Explicitly document which repositories are hosted, proxy, or group; which endpoints package managers target; and which rules route requests. Do not assume an endpoint named "internal" returns only internal packages.

## 3. Inventory and ownership

Every registry, repository, and namespace requires a clear owner, purpose, and usage scope.

| Field | Information to record |
|---|---|
| Registry ID | Registry service identifier |
| Ecosystem | npm, PyPI, Maven, NuGet, Go, Cargo, or other format |
| Repository | Hosted, proxy, group, remote, or virtual |
| Endpoint | Hostname, path, and environment |
| Namespace/scope | Package naming scope and organization |
| Owner | Platform team or package management team |
| Publisher | Users, teams, service accounts, or pipelines allowed to publish |
| Consumer | Projects, runners, developers, and workloads allowed to pull |
| Upstream | Public registries or trusted package sources |
| Authentication | OIDC, tokens, API keys, certificates, or workload identities |
| Permissions | Read, publish, delete, unpublish, manage, and administer |
| Integrity controls | Lockfiles, checksums, signatures, and provenance |
| Retention | Version and metadata retention policies |
| Evidence | Audit logs, approvals, scans, and review dates |

The inventory must include registries configured in package managers, build containers, CI templates, developer workstations, and release tools. Ad-hoc registry integrations or per-repository configurations can be missed if relying solely on the official platform list.

## 4. Threat model and trust boundaries

Involved actors and components include developers, package maintainers, registry administrators, CI runners, package managers, proxies/caches, upstream registries, and release systems. A package can traverse multiple organizations before installation into a product.

Scenarios to assess:

- Attackers compromise a publisher account and release a malicious package.
- Package names closely resembling popular packages are created to trick developers.
- Dependency confusion causes package managers to fetch a public package matching an internal package name.
- Registry proxies cache malicious packages or versions from wrong origins.
- CI runners are compromised and publish tokens are stolen.
- Package install scripts execute commands in build environments holding secrets.
- Tags/versions or metadata are altered after review.
- Lockfiles are uncommitted or updated outside standard workflows.
- Private packages leak metadata, names, or source code.
- Credentials hold publish/delete permissions across too many namespaces.
- Revoked packages persist in caches or build artifacts.
- Upstream packages are compromised after products are released.

For each scenario, identify entry points, principals, packages/versions, download sources, permitted actions, build/runtime impact, and detection capabilities. Pay particular attention when package registries and CI share a trust domain or credential.

## 5. Namespaces, scopes, and dependency confusion

Dependency confusion occurs when package resolution picks a package from an unintended source, such as a public package sharing a name or having a higher version than a private package. This can result in installing attacker-controlled code during builds.

Controls:

- Use dedicated namespaces or scopes for internal packages where supported by the ecosystem.
- Configure explicit package sources per namespace or project.
- Do not rely on ambiguous registry ordering to resolve private packages.
- Reserve internal package names on public registries if needed to reduce name squatting risk.
- Use registry and upstream allowlists.
- Pin versions and commit lockfiles.
- Verify package origin in build logs or metadata.
- Prevent private packages from unintentionally falling back to public sources.
- Test package manager configurations in CI environments matching production.

Understand each ecosystem's resolution rules. Some package managers support scope mapping or source mapping; others use source ordering, priorities, or dedicated configurations. Do not apply uniform assumptions across npm, Python, Maven, NuGet, Go, or Cargo.

Internal package names can also reveal architecture and project names. Restrict metadata access and avoid accidentally publishing internal packages to public registries.

## 6. Authentication and authorization

Registries must authenticate identities for reading, publishing, deleting packages, modifying metadata, and administering repositories. Permissions should be separated by duty.

Principles:

- Developers publish only to assigned namespaces when required.
- CI jobs publish only packages belonging to their corresponding projects and release workflows.
- Build/test runners need only dependency pull permissions.
- Production consumers need only to read approved packages.
- Package administrators do not by default need read access to all sensitive packages.
- Separate delete/unpublish permissions from publish permissions where supported.
- Separate user, repository, retention, and signing key management permissions.
- Review inherited permissions at organization, project, group, and repository levels.
- Enable MFA for interactive accounts with publish or admin permissions.
- Revoke permissions of inactive publishers and automation.

Do not share a single publish account across all projects. Individual identities enable tracing who released a package and revoking credentials with smaller blast radius during incidents.

## 7. Tokens, API keys, and workload identities

Registry credentials are commonly stored in package manager configs, CI secrets, developer workstations, or build agent environments. Exposed tokens can allow publishing spoofed packages or reading private packages.

Requirements:

- Prefer OIDC/workload identities and short-lived tokens if supported by the registry.
- Issue separate tokens per pipeline, project, and environment.
- Grant only read or publish permissions as needed.
- Store tokens in secret managers or protected CI secret stores.
- Do not hardcode tokens in manifests, Dockerfiles, source, or scripts.
- Do not commit config files containing credentials.
- Mask secrets in logs and limit who can view CI outputs.
- Enforce expiries, rotation, and revocation processes.
- Avoid long-lived personal tokens on shared runners.
- Check for credentials in caches, artifacts, backups, and commit history.

If package managers use config files such as `.npmrc`, `pip.conf`, `NuGet.Config`, or Maven settings, restrict file access and prevent versions containing secrets from entering repositories. Use environment variables or tool-supported secret injection; verify they are not printed in debug logs.

## 8. Publish permissions and release workflows

Publishing a package introduces code that multiple projects may execute into the supply chain. This permission must be governed like software release authorization.

Reference workflow:

1. Source is reviewed and merged into a protected branch.
2. CI runs tests, linting, security scans, and builds on managed runners.
3. Pipeline determines version and package metadata.
4. Package is built from an identified commit.
5. Package contents, bundled files, and dependencies are inspected.
6. Checksums, SBOMs, and provenance are generated where available.
7. Package is signed or attested per policy.
8. Release approval confirms the package and version.
9. Pipeline publishes using a short-lived, narrowly scoped identity.
10. Registry audit logs record principal, version, and publish timestamp.

Do not allow pull requests from forks or untrusted sources to use publish secrets. Separate test jobs from release jobs; only protected jobs receive write credentials. For critical packages, require independent approval prior to publishing or promoting.

## 9. Version immutability and metadata management

Package versions are typically treated as release identifiers. If the same version can have its content altered, projects installing that version may receive different code over time.

Requirements:

- Enable immutable versions or prohibit redeployments if supported by the registry.
- Do not overwrite already-released packages.
- If fixes are needed, publish a new version per ecosystem conventions.
- Record checksums or digests for artifacts.
- Store release metadata and corresponding source commits.
- Restrict unpublish/yank permissions and require approvals.
- Audit tag, version, metadata, and retention changes.
- Protect package metadata against tampering that alters dependencies or download URLs.
- Verify behavior when packages are yanked, deleted, or deprecated.

Not all ecosystems share the same semantics for versions, yanking, unpublishing, or immutable artifacts. Verify capabilities of the specific registry and package manager. Deleting versions can break build reproducibility and fails to remove cached or downloaded copies.

## 10. Lockfiles, checksums, and reproducible installation

Lockfiles record exact dependency resolutions, typically including versions, sources, and integrity metadata. They support repeatable builds and reduce the risk of package managers picking unreviewed versions.

Principles:

- Commit lockfiles appropriate to the package manager and application.
- Review all dependency and lockfile modifications.
- Use frozen/locked installation modes in CI.
- Verify checksums or integrity fields during installation.
- Do not delete lockfiles to resolve conflicts without reviewing the resulting resolution.
- Pin direct dependencies and govern transitive dependencies per policy.
- Avoid overly broad version ranges for critical dependencies unless backed by update workflows.
- Record package registries/sources in lockfiles or build evidence where supported.
- Align package manager versions and install configs between local and CI.

Lockfiles do not guarantee packages are safe. If a lockfile is generated from a malicious package or checksums come from compromised metadata, builds can still reproduce an untrusted dependency. Combine lockfiles with source verification, provenance, scanning, and reviews.

## 11. Package signatures, provenance, and attestations

Package signatures or provenance provide evidence of origin, builder, and artifact integrity. Support varies across ecosystems and registries.

Determine:

- Which artifact is signed: package archive, manifest, or digest.
- Which identities are permitted to sign.
- Trust roots, certificate issuers, and key management.
- Whether signatures bind correctly to package name, version, and digest.
- Which source repository, commit, and build workflow provenance identifies.
- Whether attestations were generated inside trusted runners.
- How consumers verify signatures before use.
- Processes for rotation, revocation, and key compromise handling.
- Whether signatures and provenance are preserved alongside packages during mirroring.

Do not merely check that a package "is signed." Verify signer identity, issuer, subject, digest, and policy. A valid signature proves the artifact was signed by an accepted identity and its contents remain unchanged since signing; it does not prove the source is vulnerability-free or that the builder was uncompromised.

## 12. Package scanning and SBOMs

Package scanning helps detect vulnerabilities, malware, secrets, license issues, and anomalous metadata. SBOMs list components to trace which packages are used in products.

Checks may include:

- CVEs in direct and transitive dependencies.
- Packages flagged as malicious or compromised.
- Packages with unusual maintainers or releases.
- Secrets, private keys, or sensitive config files inside archives.
- Licenses violating policy.
- Unmaintained packages or end-of-life versions.
- Duplicate or unused dependencies.
- Bundled install scripts and executables.
- Anomalous metadata, entry points, or file paths.

Scanning can have false positives/negatives and does not replace source reviews. A package without CVEs can still contain malicious logic. Combine scanners with provenance, maintainer/source trust, code review, behavioral analysis, and build sandbox privilege controls.

Generate SBOMs for releases, bound to package digests and build records. When new CVEs or advisories emerge, query SBOMs to identify affected packages and products.

## 13. Install scripts and execution during dependency installation

Some ecosystems allow packages to execute scripts during installation, building, or importing. Scripts can run in developer or CI environments with the installing process's privileges.

Requirements:

- Inspect package lifecycle scripts and hooks.
- Disable or restrict install scripts if the project does not need them.
- Run dependency installation inside sandboxes without administrative privileges.
- Do not provide production secrets to jobs that only install dependencies or run untrusted tests.
- Restrict network egress of build runners.
- Review new packages containing native binaries or unusual scripts.
- Pin package managers and configure execution behavior.
- Inspect postinstall/preinstall/build hooks and transitive dependencies.
- Monitor process behavior and file changes during builds where appropriate.

Do not assume packages are purely static data. A package can execute code during installation before the application is ever built. Protect runners and secrets even when pipelines do not deploy to production.

## 14. Proxies, mirrors, and cache registries

Proxies/caches improve speed, reduce direct Internet reliance, and standardize dependency sources. However, they add trust points and can store outdated or malicious packages.

Requirements:

- Allowlist upstream registries and hostnames.
- Verify TLS to upstreams.
- Separate public caches from private packages.
- Enforce package name, namespace, and version policies.
- Verify integrity metadata during caching and distribution.
- Maintain procedures to purge/quarantine compromised packages.
- Monitor upstreams, cache hits/misses, and metadata changes.
- Restrict proxy admin permissions and routing configs.
- Define cache freshness and expiration.
- Protect cache volumes and backups.

Do not treat an internal proxy as a trusted package source merely because it resides on a private network. If the proxy forwards arbitrary public packages, upstream risks remain. Enforce source policies and maintain traceability back to origin registries.

## 15. CI/CD isolation and build environments

CI runners typically hold read access to source, download dependencies, access artifacts, and sometimes publish packages. If a runner installs a malicious package while holding secrets, install scripts can steal credentials or alter build outputs.

Controls:

- Separate runners for untrusted pull requests and protected releases.
- Do not grant publish tokens to routine test jobs.
- Use ephemeral runners or clean workspaces where appropriate.
- Restrict network egress to required registries and dependency endpoints.
- Separate caches across projects or trust levels.
- Protect build artifacts and caches against overwrites from untrusted jobs.
- Pin actions, plugins, toolchains, and package managers.
- Provision secrets immediately prior to required steps and revoke after jobs.
- Restrict runner filesystem, process, and container privileges.
- Record provenance from approved builder identities and workflows.

Shared caches can allow packages or artifacts produced by low-trust jobs to enter release jobs. Segregate caches by project and branch/trust level and protect write permissions. Inspect cache keys, restore prefixes, and fallback behavior.

## 16. Dependency updates and automated bots

Dependency bots help identify and propose package updates, yet automated PRs still require review and verification.

Requirements:

- Accept advisories/updates only from verified sources.
- Pin bot identities and restrict branch/PR creation permissions.
- Do not let bots auto-merge high-impact changes without passing policy.
- Run tests, scans, and license reviews for dependency updates.
- Review lockfile diffs and package origins.
- Differentiate patch/minor/major updates per risk policy.
- Restrict updates to package allowlists or assigned groups.
- Monitor abandoned dependencies or maintainer changes.
- Maintain rollbacks when updates introduce defects or vulnerabilities.

A newer version is not inherently safer. Verify package owners, release provenance, advisories, and content changes. Bots are also identities in the supply chain and must be secured like any automation.

## 17. Package namespaces and name ownership

Package names are ecosystem assets. Attackers can exploit typos, lookalike names, unclaimed names, or unprotected namespaces to distribute spoofed packages.

Requirements:

- Use official organizations/scopes for internal packages.
- Protect namespace ownership.
- Maintain consistent naming and name allocation workflows.
- Verify package names before adding new dependencies.
- Restrict publishers within critical namespaces.
- Monitor for typosquatting or lookalike packages.
- Prevent internal package names from accidental public publishing.
- Maintain processes for transferring/retiring packages and domain ownership.
- Monitor maintainer and publish permission changes.

Package managers can resolve names across multiple sources. Therefore, namespace protection must pair with registry mapping, source priority, and origin checks during builds.

## 18. Package metadata and archive safety

Package archives can contain unexpected files, path traversal, symlinks, executables, or metadata causing package managers to behave differently than reviewed.

Verify:

- File lists and archive sizes.
- Path traversal and absolute paths.
- Symlinks pointing outside installation directories.
- Undeclared executables and binaries.
- Package manifests, dependency declarations, and entry points.
- Lifecycle scripts and plugin metadata.
- Compression ratios and archive bombs.
- Case sensitivity and Unicode normalization in file paths.
- Files containing secrets or internal data.
- Whether package contents match approved source/release artifacts.

Registries should enforce size limits and format checks per platform capabilities. Consumers must handle archives safely and avoid extracting with elevated privileges or into shared directories. Do not rely solely on publisher-declared filenames or MIME types.

## 19. Retention, deletion, yanking, and package lifecycle

Packages may be retained long-term to support build reproducibility, rollbacks, and auditing. However, malicious or vulnerable packages must be quarantined or blocked from new usage.

Determine:

- Which versions are retained and for how long.
- Who has permission to yank, deprecate, unpublish, or delete.
- Whether published versions are immutable.
- How caches and mirrors handle revoked versions.
- Whether old build artifacts and lockfiles still reference the package.
- Whether SBOMs, signatures, and provenance share retention periods.
- Whether backups retain deleted or quarantined packages.
- Legal holds or preservation during incidents.
- Processes to replace packages in active projects.

Deleting a package from a registry does not mean the package has vanished from caches, developer machines, artifact stores, or production builds. Locate digests/versions across inventories and pipelines, block new installations, rebuild affected products, and preserve necessary evidence.

## 20. Package publishing from source and reproducible builds

To improve traceability, packages should be produced from identified source commits through inspectable build processes. Reproducible builds help compare artifacts generated across different environments or times.

Requirements:

- Bind package versions to source commits/tags.
- Use managed build environments and pinned toolchains.
- Retain build logs, dependency locks, and artifact digests.
- Generate provenance and SBOMs inside pipelines.
- Validate packaged files against allowlists.
- Avoid publishing critical releases from personal workstations.
- Use protected workflows and approvals.
- Retain approved build artifacts for promotion instead of arbitrary rebuilding.
- Verify packages were built from expected sources/tags.
- Document exceptions when builds are non-reproducible.

Reproducible builds are not always achievable across every ecosystem or dependency. Where non-reproducible, document non-deterministic factors and strengthen evidence via builders, sources, signatures, and artifact inspection.

## 21. Developer workstations and package manager configuration

Developer workstations are places where packages can be installed and executed before CI inspects them. Misconfigured registries or stored credentials in profiles can expose private packages.

Requirements:

- Provide standard, version-controlled package manager configs without secrets.
- Use SSO or credential helpers where supported.
- Separate registry mappings per project and namespace.
- Avoid global configs broader than needed.
- Do not let developer workstations hold long-lived production publish tokens.
- Keep package managers updated and verify TLS.
- Protect local caches and credential stores.
- Inspect dependencies before running install scripts.
- Provide guidance on handling spoofed packages and reporting mechanisms.
- Do not install packages from arbitrary URLs/Git sources in sensitive projects without review.

Onboarding docs should specify official registries, package verification steps, namespace request procedures, and how to report suspicious packages. Local configurations should align with CI to prevent resolution discrepancies.

## 22. Logging, auditing, and anomaly detection

Registries must record read, publish, delete, and policy change operations.

Events to audit:

- Authentication successes/failures and token issuances.
- Package publications, version creations, and metadata updates.
- Yanks, unpublishes, deletions, or retention changes.
- Publisher, maintainer, team, and namespace changes.
- Upstream, proxy route, and cache policy changes.
- Permission, public access, and repository config changes.
- Package downloads or access to private repositories.
- Signing, provenance, and attestation events.
- Quarantine, restoration, and package promotions.
- Webhook or integration changes.

High-priority alerts:

- Package published by an unusual identity or pipeline.
- New version published outside release windows.
- Unexpected maintainer or ownership changes.
- Private package appearing on a public registry.
- Credentials reading private packages from unusual sources.
- Package metadata or download URLs modified.
- Bulk unpublishing or deletion of multiple packages.
- Proxy fetching packages from unapproved upstreams.
- Package names closely resembling critical dependencies.
- Builds suddenly installing new packages or switching registry sources.

Logs should include principal, package name, version, digest, repository, source IP/workload, action, result, and timestamp. Do not log tokens or credentials. Ship audits to an independent system with appropriate retention for investigations if registry admins are compromised.

## 23. Package registry security testing

Testing must verify permissions, package resolution, and build behavior. Execute only on authorized repositories, namespaces, and environments.

Test categories:

1. **Authentication:** invalid, expired, or revoked credentials cannot access.
2. **Authorization:** publishers write only to assigned namespaces; consumers read only required repositories.
3. **Public exposure:** private packages and sensitive metadata are inaccessible anonymously.
4. **Namespace resolution:** private packages do not unintentionally fall back to public registries.
5. **Dependency confusion:** inspect source mapping configs and package origins.
6. **Version immutability:** published versions cannot be overwritten outside policy.
7. **Integrity:** checksums/digests and signatures are verified.
8. **Provenance:** source commits and builder identities are verified.
9. **Lockfiles:** CI frozen installs use only reviewed dependencies.
10. **Install scripts:** package scripts execute in sandboxes lacking unnecessary secrets.
11. **Proxies/caches:** upstream allowlists, caching, and quarantine operate properly.
12. **Archive safety:** paths, symlinks, file sizes, and archive contents are checked.
13. **Secret scanning:** tokens and private keys do not appear in packages.
14. **CI isolation:** untrusted jobs cannot publish or modify release caches.
15. **Retention/revocation:** quarantined packages cannot be newly installed via registries/caches per policy.
16. **Auditing:** publish, download, permission, and metadata changes are logged.

Record package/version/digest, identity, registry source, policy version, and results. Use test packages free of real data; never attempt to publish spoofed packages to public registries or impact out-of-scope consumers.

## 24. Incident response when a package or registry is compromised

When malicious packages, leaked publisher credentials, or unauthorized registry changes are detected, identify affected packages and products.

Reference workflow:

1. Identify registry, repository, package name, version, digest, and timestamps.
2. Preserve package archives, metadata, signatures, provenance, SBOMs, and audit logs.
3. Quarantine or block suspected versions per registry capabilities.
4. Revoke related publisher tokens, API keys, sessions, and signing credentials.
5. Inspect maintainer, ACL, namespace, upstream, and proxy changes.
6. Search for the package/version across lockfiles, CI logs, build artifacts, SBOMs, and runtime images.
7. Identify runners or workstations that installed the package and potentially exposed secrets.
8. Rebuild products from verified dependencies and clean builders.
9. Publish replacement packages/versions; update lockfiles and deployments.
10. Check caches, mirrors, and repository replicas to prevent reinstalling revoked versions.
11. Reconcile source, digests, and provenance of related releases.
12. Update policies, alerts, access reviews, and publishing processes.

Do not simply delete a package from the registry and consider the incident closed. Packages may already be cached or bundled into products. Assess install script execution, credential exposure, build artifacts, and deployed workloads.

## 25. Package registry management metrics

Track:

- **Percentage of registries/repositories with owners:** measures asset governance.
- **Percentage of private packages using protected namespaces:** reduces dependency confusion.
- **Percentage of publishers using individual identities and short-lived tokens:** reduces shared credentials.
- **Count of publishers with broad or delete permissions:** tracks privilege levels.
- **Percentage of releases with lockfiles, digests/checksums, and provenance:** measures traceability.
- **Percentage of packages with SBOMs and scans:** measures component coverage.
- **Count of packages with critical vulnerabilities or new advisories:** tracks dependency risk.
- **Percentage of CI package installs using frozen lockfiles:** reduces resolution drift.
- **Percentage of untrusted CI jobs isolated from publish secrets:** measures isolation.
- **Count of quarantined or yanked packages/versions:** tracks risk handling.
- **Percentage of proxies/caches with upstream allowlists and audits:** controls sources.
- **Time to revoke publisher credentials and replace compromised packages:** measures responsiveness.

Do not judge security solely by CVE counts or percentage of scanned packages. Combine origin, publish privileges, install behavior, dependency resolution, build isolation, and ability to replace compromised packages.

## 26. Common mistakes

- **Blindly trusting internal registries:** proxies can still forward packages from untrusted upstreams.
- **Failing to protect namespaces:** identically named public packages can resolve instead of private packages.
- **Sharing publish tokens:** impedes tracing and per-project revocation.
- **Granting CI admin permissions:** compromised runners can alter repositories and packages.
- **Not committing lockfiles:** builds can install different dependencies over time.
- **Allowing version overwrites:** identical versions can contain different contents.
- **Ignoring install scripts:** dependencies can execute code during installation.
- **Scanning only for CVEs:** misses malware, source compromise, and malicious behavior.
- **Trusting checksums without verifying origin:** checksum metadata can also be altered.
- **Failing to check package origins:** builds may pull from unintended registries or namespaces.
- **Sharing caches across trust levels:** packages written by untrusted jobs can enter releases.
- **Deleting packages without clearing caches:** consumers can still install revoked versions.
- **Publishing from personal machines:** lacks provenance and is hard to reproduce.
- **Not auditing maintainer/ACL changes:** attackers can hijack ownership undetected.
- **Ignoring package metadata and archives:** unexpected files or scripts may be installed.
- **Treating signatures as a safety guarantee:** signers or builders can be compromised.

## 27. Practical checklist

When designing or reviewing package registries, check:

- [ ] Have registries, repositories, proxies, namespaces, and endpoints been inventoried?
- [ ] Does every package namespace have an owner and naming process?
- [ ] Are public/private scopes and anonymous access explicitly configured?
- [ ] Do private packages have source mappings to prevent dependency confusion?
- [ ] Are publisher, consumer, admin, and CI identities separated by least privilege?
- [ ] Do tokens/API keys have scopes, expiries, secret storage, and rotation?
- [ ] Are untrusted CI jobs blocked from accessing publish secrets or release caches?
- [ ] Do package versions have immutable policies and digests/checksums?
- [ ] Are lockfiles committed, reviewed, and used in frozen/locked mode in CI?
- [ ] Are package sources/origins verified during builds?
- [ ] Are signatures, provenance, and SBOMs generated and verified per policy?
- [ ] Do dependency scans cover vulnerabilities, malware, secrets, and licenses?
- [ ] Are install scripts reviewed and run in restricted environments?
- [ ] Do proxies/caches pull only from approved upstreams and support quarantine/purge?
- [ ] Are package archives checked for paths, symlinks, sizes, and contents?
- [ ] Are publishes performed from protected workflows with appropriate approvals?
- [ ] Do retention, yanking, unpublishing, and deletion have owners, audits, and workflows?
- [ ] Do developer workstations and package manager configs use standard endpoints?
- [ ] Do audits log publish, download, metadata, permission, and upstream changes?
- [ ] Are there alerts for anomalous package names, maintainer changes, and out-of-schedule publishes?
- [ ] Are there incident procedures to quarantine, revoke credentials, trace dependencies, and rebuild?
- [ ] Does the inventory link package/version/digest with source, pipeline, release, and consuming products?

The package registry is a broad-impact link in the software supply chain because packages can be downloaded and executed across many projects, pipelines, and environments. When package sources are controlled, namespaces protected, publish/pull permissions restricted, versions and lockfiles fixed, provenance and integrity verified, install scripts run in isolated environments, and audits cover the full lifecycle, organizations reduce the risk of dependency confusion, spoofed packages, and malware entering builds or production.
