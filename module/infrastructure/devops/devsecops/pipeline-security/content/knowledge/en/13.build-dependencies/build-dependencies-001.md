# Dependency Download Sources as Part of the Trust Boundary

## Why Download Sources Determine Build Trustworthiness

A software build rarely uses only the code located in the application's repository. During a build, the package manager downloads direct and transitive libraries; the build tool downloads plugins; the workflow invokes actions or reusable workflows; container builds use base images; bootstrap scripts may download binaries; and the compiler may download additional components itself. Every download source has the potential to introduce code or data that affects the final artifact.

Therefore, dependency download sources are a trust boundary of the CI/CD pipeline. If a dependency is fetched from an unapproved registry, a poisoned mirror, an unverified Git repository, or a mutable URL, the pipeline can execute unexpected code even when the application's source code has not changed. HTTPS protects the transport channel to the endpoint, but it does not prove that the package at the endpoint is safe, from the right publisher, or matches the content that was reviewed.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, download sources must be managed as part of the policy protecting source code, runners, dependencies, secrets, and artifacts. The pipeline must know which dependencies are allowed to come from which registries, which versions and contents are selected, who has publish permissions, how integrity is verified, and how caches or proxies are prevented from altering data. When a source or its contents cannot be verified, the build needs to stop before executing the dependency or releasing the artifact.

After this lesson, the reader will be able to:

- Classify dependency download sources and build components by trust boundary.
- Distinguish between registries, proxies, mirrors, Git repositories, direct URLs, and caches.
- Design source allowlists by ecosystem and namespace.
- Use version pinning, lockfiles, digests, checksums, and signatures for their intended purposes.
- Control direct and transitive dependencies, plugins, actions, toolchains, and base images.
- Restrict runner network access and detect out-of-policy download sources.
- Establish procedures for reviewing, updating, retaining evidence, and responding when a dependency source is compromised.

## 1. What Counts as a Build Dependency?

A build's dependencies extend beyond the libraries that application code imports. Any component that can influence artifact creation needs to be included in the inventory and threat model.

| Component Group | Examples | Risk If Source Is Untrusted |
|---|---|---|
| Direct dependency | Libraries declared in the manifest | Malicious code executes at import, build, or runtime |
| Transitive dependency | Libraries pulled in by other dependencies | Indirect changes are hard for reviewers to spot |
| Build plugin | Gradle/Maven plugins, compiler extensions, bundler plugins | Code execution during the build process |
| Package manager/tool | npm, pip, Maven, NuGet, Cargo, Go toolchain | Resolver or installer may download and execute code |
| CI action/workflow | Actions, reusable workflows, task extensions | Can read tokens, modify the workspace, or alter artifacts |
| Container image | Build images, service containers, tool containers | Build environment and base binaries may be replaced |
| Compiler/toolchain | Compilers, linkers, SDKs, JDK, Node, Python | Alters output or injects code into the artifact |
| Bootstrap script | Scripts installing tools, downloading binaries, installing certificates | Can fetch mutable content and execute it directly |
| Git submodule/source dependency | Subrepositories, Git tags, or commits | Source can be changed, deleted, or transferred to another owner |
| OS package | Operating system packages, system libraries | Can affect toolchain and runtime environment |
| Cache | Package caches, build caches, action caches | Stale or poisoned content gets reused |

A dependency may not appear in the application manifest and still affect the build. For example, a checkout action, compiler container, code-checking plugin, SBOM generation script, and images used in integration tests are all components of the build supply chain.

### Direct and Transitive Dependencies

Direct dependencies are intentionally declared by the team. Transitive dependencies are selected by the resolver through other dependencies. A single direct package can pull in dozens of transitive packages, and each package may come from a different source or namespace.

The inventory should reflect at a minimum:

- Package name and ecosystem.
- Selected version or revision.
- Actual source registry/repository.
- Digest or checksum if available.
- Direct/transitive relationship.
- Owner and intended purpose.
- License, maintenance status, and vulnerability information.
- Signature/provenance evidence if supported by the ecosystem.

You should not inspect only the manifest. You need to inspect the lockfile, dependency graph, or SBOM generated from the actual build to confirm the resolver fetched exactly what was intended.

## 2. Registries, Proxies, Mirrors, and Source Repositories

### Registry

A registry is a service that stores and distributes packages. Examples include public registries, internal organizational registries, or registries integrated with a development platform. A registry manages package names, namespaces, versions, metadata, and archive contents.

Questions that need answers:

- Who has permission to publish, delete, unpublish, or modify metadata?
- Does the registry allow overwriting the same version or tag?
- Are internal namespaces reserved and restricted by source?
- Are there audit logs for publish, delete, retag, and permission changes?
- How is content verified via digests/signatures?
- Are there retention, replication, and revocation procedures for malicious packages?

An internal registry can reduce reliance on public sources, but it is not automatically trustworthy. Admin accounts, publish tokens, upstream mirrors, caches, and access configurations of an internal registry all require protection.

### Proxies and Mirrors

A package proxy typically forwards requests to an upstream, may cache content, and enforces policies. A mirror stores copies of packages from another source to improve availability or performance.

Common risks:

- The proxy allows downloads from arbitrary upstreams instead of an approved list.
- The mirror synchronizes metadata and content inconsistently.
- The cache returns stale or replaced content.
- Fallback configuration causes internal packages to be fetched from a public registry.
- Proxy/mirror admin accounts can change upstreams or bypass policies.
- Logs do not record the actual upstream source and served digest.

Proxies/mirrors need to record the upstream source, sync timestamp, package/version, and digest. For release builds, the resolver should verify that the received content matches the lockfile or reviewed digest, even when packages are fetched through a proxy.

### Git Repositories and Direct URLs

Some dependencies are declared via Git URLs, branches, tags, or commits. Some build scripts download binaries or archives directly from URLs. These sources can bypass the package manager's registry policies and lockfiles.

Risks:

- Branches or tags can move to a different commit.
- Repositories can change owners, be deleted, or be taken over.
- URLs point to mutable releases or replaced files.
- Redirects lead to unexpected hosts.
- Scripts download binaries and execute them without verifying checksums/signatures.
- Git submodules or nested repositories pull in unreviewed sources.

Prefer immutable commit SHAs or digests, verify the repository owner, verify tag/commit signatures if available, and record download sources in a lockfile or managed manifest. For direct URLs, require a host allowlist, TLS, checksums/signatures, and review of URL changes.

## 3. Download Sources as a Trust Boundary

The dependency download flow can be described as follows:

```mermaid
flowchart LR
    A[Manifest and lockfile] --> B[Package manager / build tool]
    B --> C[Approved registry or proxy]
    C --> D[Package bytes and metadata]
    D --> E[Integrity and signature verification]
    E --> F[Isolated build runner]
    F --> G[Build artifact]
    H[Source allowlist and policy] --> B
    I[Audit and digest records] --> E
    J[Cache] --> B
```

Each step is a point where data can be altered:

1. The manifest may specify the package, version, registry, or URL.
2. The resolver determines the actual source and dependency graph.
3. The registry/proxy returns the metadata and package bytes.
4. The package manager checks hashes or signatures according to the ecosystem's mechanisms.
5. The runner unpacks, installs, or executes scripts.
6. The build tool uses the dependency to produce the artifact.
7. The artifact is stored and passed to subsequent security gates.

Do not treat the manifest specifying the right version as proof that the download source is right. The resolver may pick a different registry, metadata may be altered, or a version may be overwritten. Both the **source** and the **content** must be verified.

### Per-Source Trust Boundaries

A source approved for public packages is not necessarily allowed to distribute internal packages. A registry with publish permissions is not necessarily allowed to supply dependencies for production jobs. A mirror used for experimental builds may not be suitable for releases.

Source segmentation should consider:

- Internal package registries.
- Public registries proxied through a controlled gateway.
- Organizational artifact release registries.
- Approved Git repositories.
- Toolchain and base image repositories.
- Caches segmented by trust class.
- External URLs used only under reviewed exceptions.

## 4. Source Allowlists and Namespace Rules

An allowlist defines which sources are permitted to distribute dependencies for a project group or package. It must be enforced at the resolver, proxy, network, or policy gate; a document merely listing sources does not block downloads on its own.

### Allowlists by Ecosystem

| Ecosystem | Sources to Control | Mechanisms to Review |
|---|---|---|
| npm | Default registry, scoped registries, tarball URLs | .npmrc, scope mapping, lockfile resolved/integrity |
| Python | Primary index, extra index, direct URL, wheel/source distributions | pip configuration, index policy, hash checking |
| Maven/Gradle | Repository declarations, plugin portal, repository order | settings/repository policy, dependency locking, verification metadata |
| NuGet | Package sources, source mapping | NuGet.Config, package source mapping, lock file |
| Cargo | Registries, Git dependencies, source replacement | Cargo config, Cargo.lock, checksums |
| Go | Module proxy, checksum database, direct VCS | GOPROXY, GOSUMDB, go.sum, module versions |
| Container | Registries, image tags/digests, base images | Registry allowlist, digest pinning, signature policy |
| GitHub Actions | Marketplace actions, reusable workflows, Git repositories | Repository allowlist, commit SHA pinning, workflow review |

Configuration names and enforcement capabilities vary by tool version. You must inspect the effective configuration used by the runner, including environment variables, config files in the home directory, command-line options, and config files supplied by the repository.

### Internal Namespaces

If the organization has internal packages, use a dedicated namespace/scope and bind that namespace to an approved internal registry. Do not rely on an internal package "usually being found first" in a list of multiple registries.

Examples:

- Packages in the `@company/*` scope are resolved only from the internal registry.
- Public packages are fetched only through a vetted proxy.
- Do not allow fallback to a public registry when the internal registry does not find a package belonging to an internal namespace.
- Packages with names identical or similar to internal packages must be handled under a clear policy.
- Publish permissions for internal namespaces are granted only to approved maintainers or release pipelines.

### Dependency Confusion

Dependency confusion occurs when a resolver fetches an internal package from a public registry or unintended source. This can happen due to source precedence, scope mapping, or loose fallback configuration.

Controls:

- Lock internal namespaces to the internal registry.
- Use source mapping or package source policies as supported by the package manager.
- Do not configure multiple registries with implicit ordering for the same namespace.
- Record the actual registry used for each package.
- Test the case where an internal package does not exist in the internal registry; the build must fail rather than pulling a public package with the same name.
- Maintain a list of internal packages and owners to detect unregistered names or anomalous new packages.

## 5. Version Pinning and Immutability

Version pinning restricts which dependency versions the resolver can select. However, a version string does not always guarantee immutable content.

Examples:

- Version ranges such as `^2.4` or `>=1.0` allow the resolver to pick different versions across builds.
- Tags such as `latest`, `stable`, or branches such as `main` can change.
- A package registry may allow overwriting or republishing the same version.
- Git tags can be moved if the repository does not protect tags.
- Container tags can point to a different digest after being updated.

For release builds, prefer exact versions, commit SHAs, or immutable digests. Where supported by the ecosystem, use a lockfile to record the dependency graph and checksums. For containers, reference images by digest when specific content must be guaranteed.

### Pinning Levels

| Pinning Level | Example | Guarantees and Limitations |
|---|---|---|
| Version range | 2.x or >=2.0 | Flexible, but the resolver can pick new content |
| Exact version | 2.4.1 | Selects a specific version; the registry still needs overwrite protection |
| Commit/tag | Git tag v2.4.1 | Tags can move if unprotected |
| Commit SHA | Git commit hash | Identifies a specific revision; still requires verifying the source repository |
| Digest/hash | SHA-256/SHA-512 | Identifies exact bytes; does not by itself prove source or safety |
| Signature | Publisher/builder signature | Verifies signing key identity and integrity; does not prove the publisher was not compromised |

Pinning must be paired with an update process. Do not lock dependencies forever and ignore security patches. Version changes should be submitted as reviewed pull requests that update the lockfile, run tests, and run security scans.

## 6. Lockfiles, Checksums, and Integrity Verification

A lockfile records the versions and usually the full dependency graph selected by the resolver. Some lockfiles store download sources, checksums, or integrity hashes. This helps builds reproduce dependency choices and detect content that differs from what was locked.

A lockfile does not by itself guarantee:

- That the registry source is trustworthy.
- That the lockfile author was not compromised.
- That the dependency contains no malicious code.
- That all build tools are pinned.
- That no scripts download dependencies outside the package manager.
- That the lockfile was not modified alongside the manifest in a single pull request.

Lockfile management rules:

- Commit the lockfile to the repository when supported by the ecosystem and project type.
- Review every lockfile change together with the manifest.
- Do not automatically update the lockfile just to turn a failing build green on a hash mismatch.
- Inspect source URLs and resolved registries in the lockfile.
- Use frozen/locked mode during release builds so new dependencies are not resolved automatically.
- Verify integrity hashes using the package manager's mechanisms.
- Record package manager and toolchain versions because resolution behavior can vary across versions.
- If the lockfile does not support hashes or source pinning, add controls at the proxy or via a dedicated verification step.

### Hashes and Signatures Are Not the Same

A hash/digest confirms that the received bytes match the expected value. If an attacker replaces a package but cannot alter the reviewed hash value, the integrity check will catch it. However, if the attacker modifies both the package and the lockfile in the same accepted change, the new hash can still match.

A signature binds content or metadata to a signing key/identity. The verifier must check that the key belongs to a trusted publisher/builder and that the signature covers the right content. A signature does not prove that a package is free of vulnerabilities or that the key was not stolen.

A stronger verification chain includes: allowlisted source, pinned version/revision, verified digest, signature validated against signer policy, verified provenance, and scanning the package before admitting it to release builds.

## 7. Controlling Transitive Dependencies and Install Scripts

Transitive dependencies can change without a developer directly editing the manifest. A package can add new dependencies, change versions, or introduce install scripts in a subsequent release.

Required controls:

- Generate a dependency graph/SBOM from the lockfile and the actual build.
- Review transitive dependency changes when updating direct packages.
- Monitor newly introduced packages in the graph and their sources.
- Enforce policies on new packages, namespaces, licenses, maintainers, and maintenance status.
- Scan for vulnerabilities and malware according to risk level.
- Restrict or control lifecycle/install scripts.
- Run installers in an isolated runner with no secrets and least privilege.
- Prevent package manager scripts from accessing cloud metadata or production networks.
- Retain package archives or digests for investigation when needed.

Install scripts can execute during dependency installation. If a runner holds tokens or secrets, code inside the script can read and exfiltrate them. For package managers that support ignoring scripts, use that mode during inspection phases and only allow necessary scripts after review. Do not toggle scripts blindly if the build requires them; evaluate which packages need execution and what permissions the environment holds.

## 8. Controlling Plugins, Actions, and Toolchains

### Build Plugins

Plugins can run with the privileges of the build process and access the workspace, environment variables, configuration files, or network. Pin versions, verify source repositories, signatures or checksums, review plugin changes, and restrict unnecessary plugins.

### CI Actions and Reusable Workflows

Actions or reusable workflows can access CI tokens, secrets, and artifacts according to job permissions. Pin actions by commit SHA whenever possible; review changes and permissions; restrict `GITHUB_TOKEN` or equivalent tokens at the job level; and do not use actions from repositories with unknown owners in jobs that have write or deploy privileges.

A human-readable version tag is not necessarily immutable. Where the platform supports it, use commit SHAs and update them in a controlled manner via pull requests. For composite actions or scripts fetched from URLs, inspect the dependencies inside the action as well.

### Compilers, SDKs, and Base Images

The toolchain can affect bytecode, binaries, package metadata, and security properties. Pin compiler/SDK versions, image digests, and build environments. Record the toolchain in provenance; scan images; and verify download sources and signatures.

Do not pin only the application. A build can change even if the source commit is unchanged if the compiler image, system packages, build plugins, or actions are updated.

### Bootstrap Scripts and Directly Downloaded Binaries

Avoid the pattern of downloading a script from a mutable URL and executing it immediately. If bootstrapping is required:

- Use a URL host allowlist.
- Pin the version and digest.
- Verify the signature if provided by the publisher.
- Store the script in the repository or a managed artifact store where appropriate.
- Review script contents and required permissions.
- Run in a clean runner with no unrelated secrets.
- Record the source, digest, and download timestamp.

## 9. Controlled Proxies and Mirrors

A proxy is a strong policy enforcement point because it can centralize source validation, caching, logging, and blocking of unauthorized packages. However, the proxy itself becomes a high-privilege component in the supply chain and must be protected accordingly.

A trustworthy proxy should:

- Allow only approved upstreams per ecosystem.
- Bind internal namespaces to the internal registry.
- Record the actual upstream, package/version, and digest.
- Restrict who can modify configuration, caches, and publish permissions.
- Prevent overwriting promoted packages/versions.
- Maintain audit logs for metadata changes, deletions, and synchronization.
- Validate TLS and verify upstreams according to policy.
- Have a quarantine process for suspected malicious packages.
- Support retention and verifiable recovery.
- Prevent clients from bypassing the proxy to download directly from the Internet if policy requires all downloads to go through the proxy.

### Promotion Between Repositories

One usable pattern is separating the upstream cache/proxy from the internal release repository:

1. New dependencies are downloaded into an intake area.
2. Metadata, checksums, signatures, licenses, and vulnerabilities are checked.
3. Accepted packages are promoted to a stable internal repository.
4. Release builds read only from the promoted repository.
5. Revoked packages are quarantined and no longer distributed.

Promotion does not replace package inspection. It creates an auditable approval point and distribution source.

## 10. Runner Network Egress

If a package manager is configured to use a proxy but the runner still has unrestricted Internet egress, a script can bypass the proxy using direct URLs or another download tool. Therefore, download source policies should be enforced at the network layer where appropriate.

- Allow the runner to access only the required registries, proxies, source hosts, and build services.
- Segment egress by trust class: PR, internal build, release, and deploy.
- Block direct access to unapproved registries.
- Control DNS, redirects, and proxy bypasses.
- Block cloud metadata endpoints for jobs that do not need them.
- Monitor for new domains, unusual IPs, DNS tunneling, and upload traffic.
- Restrict outbound traffic by protocol/port and destination.
- Record egress exceptions with owner, justification, and expiration.

Network allowlists must be managed as reviewed policies. A single hostname may use multiple IPs or CDNs; a single IP may serve multiple tenants. Where possible, combine DNS/proxy logs with TLS identity and registry configuration. Do not open full Internet egress just for one new dependency whose source is unclear.

## 11. Caches Are Not Trusted Download Sources by Default

Caches speed up builds, but they can retain content from stale, wrong, or poisoned sources. Caches can be shared across repositories, branches, workflows, runners, or trust classes.

Risks:

- Cache keys do not include the lockfile or toolchain version.
- PR jobs write to a cache that release jobs read.
- Caches are restored from overly broad prefixes.
- Caches contain modified binaries or executables.
- Persistent runners retain local caches after host compromise.
- Mirror/proxy caches become out of sync with upstream metadata.

Countermeasures:

- Separate caches by repository and trust class.
- Do not allow untrusted jobs to write to caches used by privileged jobs.
- Include lockfile hash, OS/architecture, toolchain, and critical inputs in the cache key.
- Verify integrity before using a cache for release builds.
- Cache only reproducible data; never cache credentials or private keys.
- Define clear write/delete permissions and retention.
- Log cache writers, readers, and keys.
- Quarantine caches when an anomalous digest or compromised source is detected.
- Maintain the ability to rebuild without caches for investigation.

Do not treat a cache hit as proof that a dependency has been verified. For release builds, content retrieved from cache must still meet the same integrity policy as directly downloaded content.

## 12. Reproducible Builds and Source-Controlled Builds

A reproducible build is the ability to produce identical output from the same defined source, dependencies, and environment. It helps detect unexplained differences between builds. However, reproducibility does not by itself prove that the initial dependencies are safe; a malicious dependency can reproducibly generate malicious output.

Elements to pin or record:

- Source commit SHA.
- Dependency graph and lockfile.
- Actual source registry/repository.
- Package and image digests.
- Compiler, SDK, build plugins, and actions.
- OS, architecture, locale, timezone, and environment variables affecting output.
- Build flags, feature flags, and scripts.
- Cache policy and cache state.
- Build tool and package manager versions.

### Hermetic Builds

A hermetic build restricts the build to a declared and controlled set of inputs. The build does not arbitrarily download new dependencies from the Internet at runtime; all required inputs are supplied from verified sources. This reduces network egress risk and improves reproducibility.

A controlled build workflow can:

1. Resolve dependencies in an intake step permitted to access registries.
2. Store packages/digests in an internal store or verified input artifact.
3. Hand off to a build runner with no Internet egress.
4. Build from pinned source, dependencies, and toolchain.
5. Record provenance linking inputs to the artifact digest.
6. Compare output or metadata against previous builds when required by policy.

Not every project can be completely hermetic. When dynamic downloads are needed, explicitly record the source, restrict endpoints, and verify digests. The goal is to make every input observable and explainable.

## 13. Managing Dependency Updates

Do not lock dependencies permanently. Outdated dependencies may contain vulnerabilities, become unmaintained, or lose support. Updates can also introduce malicious code or change sources.

A controlled update process:

1. A tool or maintainer proposes a new version.
2. Check the source, namespace, publisher, and release history.
3. Create manifest and lockfile changes in a pull request.
4. Review the dependency graph, registry sources, and changed checksums.
5. Run tests, SCA, malware scans, and policy gates.
6. Inspect release notes, breaking changes, license, and maintenance status.
7. Merge after review and required checks pass.
8. Rebuild from the reviewed commit and verify digest/provenance.
9. Monitor new advisories and be ready to revoke a version if the upstream is compromised.

Dependency bots do not replace review. A bot can automatically open pull requests, but changes to sources, namespaces, major versions, Git URLs, or install scripts must be assessed according to risk.

### Changes Requiring Special Review

- Adding a new registry or URL.
- Adding a package from a previously unused namespace.
- Replacing an internal package with a public package or vice versa.
- Changing a pinned version to a range.
- Deleting or regenerating the lockfile.
- Adding a Git dependency, submodule, or directly downloaded binary.
- Changing a plugin, action, reusable workflow, compiler, or base image.
- Changing a proxy, mirror, source precedence, or cache policy.
- Changing checksum or signature metadata.

## 14. Example Download Source Policy

The following example is **pseudocode describing a policy**, not a ready-to-use configuration for a specific package manager:

```yaml
dependency_sources:
  internal_packages:
    namespaces:
      - "@company/*"
    registry: internal_registry
    fallback_to_public: false

  public_packages:
    registry: approved_proxy
    upstreams:
      - approved_public_registry
    direct_client_access: false

  git_dependencies:
    allowed_organizations:
      - company
    require:
      - immutable_commit_sha
      - reviewed_source_change

  toolchains:
    require:
      - approved_image_digest
      - pinned_tool_version
      - source_recorded

integrity:
  require_lockfile: true
  verify_hash_when_supported: true
  verify_signature_when_available: true
  reject_mutable_release_reference: true

build:
  network:
    dependency_intake: approved_sources_only
    build_phase: no_unapproved_egress
  cache:
    separate_trust_domains: true
    include_lockfile_hash: true
    untrusted_write_to_release_cache: false

audit:
  record:
    - package
    - version
    - source
    - digest
    - resolver
    - lockfile_revision
    - build_run_id
```

A policy is only valuable when translated into enforcement at the package manager, proxy, network, and CI gates. If a build step can use curl/wget or another tool to download directly without control, the registry allowlist does not cover all download sources.

## 15. Package Manager and Lockfile Configuration Examples

The examples below illustrate the principles and must be adapted to the actual ecosystem and tool versions.

### npm

Use a scoped registry for internal packages and commit the lockfile. During CI builds, use locked installation mode to prevent silently altering the dependency graph. Inspect the `resolved` and `integrity` fields in the lockfile to confirm the source and content.

```ini
@company:registry=https://packages.example.internal/npm/
registry=https://npm-proxy.example.internal/
always-auth=true
```

Do not place publish tokens in committed config files. Registry read credentials should be supplied via a secret manager or a job token with read-only scope. Separate publish tokens from dependency-installation jobs.

### Python/pip

Use an approved internal index/proxy and avoid configuring multiple indexes without clear source mapping for internal packages. Where appropriate, require hash checking for pinned dependencies. Distinguish between prebuilt wheels and source distributions that can execute a build backend during installation.

```text
pip install --require-hashes -r requirements.txt
```

Use this mode only when the requirements file contains pinned versions and appropriate hashes for every dependency installed by the resolver. Do not bypass a hash mismatch by blindly updating the file without verifying the package.

### Go modules

Configure the module proxy and checksum database according to organizational policy. The `go.sum` lockfile helps verify recorded module content; `GOPROXY` and `GOSUMDB` affect download sources and verification. For private modules, configure explicit private module patterns and control repository access permissions.

### Container image

Pin base images by digest rather than only mutable tags. Verify the registry and signatures per policy. Record the build image digest in provenance so the environment can be reproduced.

```text
FROM registry.example.internal/base/build-tools@sha256:<approved_digest>
```

The digest placeholder must be replaced with the verified digest of an approved image. Do not use a digest copied from an unverified source.

## 16. Testing Download Source Enforcement

You need to test that the policy actually prevents out-of-allowlist sources. Useful tests include:

| Test | How to Execute in a Test Environment | Expected Result |
|---|---|---|
| Disallowed registry | Add a dependency pointing to a registry outside the allowlist | Resolver/proxy rejects it |
| Internal namespace from public | Ensure an internal package is absent from the internal registry while present in a test public registry | No fallback to public |
| Mutable version | Reference a mutable tag or branch in a release build | Policy rejects or requires an immutable pin |
| Hash mismatch | Use a fixture package whose content differs from the lockfile digest | Installation fails |
| Invalid signature | Use a fixture package signed by an untrusted key | Signature verification fails |
| URL redirect | Use a test URL redirecting to a non-allowlisted host | Request is blocked |
| Cross-trust cache | Write cache from an untrusted job and try reading it from a release job | Not permitted |
| Direct network bypass | Attempt to download from a disallowed host using a tool other than the package manager | Network/proxy policy blocks it |
| New transitive dependency | Update a fixture package pulling in an out-of-policy package | Gate rejects it |
| Lockfile modification | Alter a source or hash without review | Required check/review blocks it |

Tests must run in a sandbox using fixture packages and test registries. Do not intentionally introduce malicious packages or alter production sources for testing. Tests must demonstrate that neither the resolver nor the network layer allows bypass if policy mandates centralized control.

## 17. Analysis Scenario: Internal Package Fetched from Public Registry

Suppose a team has an internal library named `@company/build-rules`. The package manager is configured with multiple registries, but the `@company` scope is not strictly bound to the internal registry. A configuration change causes the resolver to search the public registry when the internal registry does not respond.

A public package with the same name is published with a higher version. The pipeline downloads that package, runs its install script on the runner, and continues the build. Because the job holds a registry read token and access to the internal network, the package code can attempt to harvest credentials or alter artifacts.

**Assets at risk:** internal dependencies, registry tokens, build workspace, application artifacts, and services accessible to the runner.

**Attack path:** internal registry error or package not found → resolver falls back to public → public package with the same name is selected → install script runs → artifact or credentials are affected → artifact is stored without source verification.

**Indicators to look for:** lockfile or resolver logs showing the public registry; unexpected package metadata/repository; changed digest; new install script; cache containing a package from an unfamiliar source; anomalous network egress from the runner.

**Preventive controls:** lock the internal namespace to the internal registry; disable public fallback; use an allowlisted proxy; lock versions and integrity hashes; review lockfile changes; run installers on secretless runners; verify digests/provenance before deployment.

**Response if it occurred:** halt affected builds/releases; quarantine the package and cache; identify affected pipeline runs and artifact digests; revoke potentially exposed tokens; inspect network/runner logs; rebuild from verified dependencies on a clean runner; determine where affected artifacts were deployed and follow the incident process.

Do not merely remove the package from the manifest. Artifacts built from the wrong dependency may still reside in registries or runtime environments. Trace the package/version/digest through builds and deployments.

## 18. Common False Assumptions About Download Sources

- **"HTTPS means the package is safe."** TLS protects the connection; the endpoint or package content can still be compromised.
- **"An internal registry is always trustworthy."** An internal registry has publish accounts, proxies, mirrors, caches, and administrators that must be protected.
- **"An exact version is immutable."** A registry may allow overwriting a version if policy does not block it.
- **"A lockfile solves all risks."** A lockfile does not by itself prove the source, publisher, or content is safe.
- **"A matching hash means the package is safe."** A hash only compares bytes against an expected value; the hash value can be changed alongside the lockfile.
- **"A signature means the publisher was not compromised."** A signature verifies the signing key/identity; keys or publishing accounts can still be abused.
- **"The package manager is the only download path."** Scripts, actions, plugins, and tools can download binaries directly.
- **"Caches contain already-vetted data."** Caches may come from another job, an overly broad key, or a poisoned source.
- **"Scanning for CVEs is enough."** Malicious or spoofed packages may not have a CVE.
- **"A reproducible build is a safe build."** A build can reproducibly build a malicious dependency if the initial input is untrusted.

## 19. Responding When a Dependency Source Is Compromised

When a registry, publisher, proxy, mirror, or package is suspected of compromise:

1. **Halt intake:** temporarily block the affected package/version/upstream and prevent new builds from downloading that content.
2. **Preserve evidence:** save the package archive, metadata, digest, signature, upstream URL, cache records, and audit logs.
3. **Determine scope:** identify repositories, lockfiles, build runs, runners, artifacts, and environments that consumed the package.
4. **Isolate caches:** quarantine cache/proxy objects that may hold wrong content; do not delete evidence before collecting it.
5. **Revoke access:** revoke affected publisher tokens, registry credentials, signing keys, or service accounts.
6. **Inspect runners:** look for related install scripts, processes, files, and network activity.
7. **Assess artifacts:** identify digests built from the affected dependency and where those artifacts were deployed.
8. **Rebuild:** rebuild from verified commits and dependencies on a clean runner without using suspected caches.
9. **Recover:** promote new artifacts only after scans, provenance, signatures, and deployment gates pass.
10. **Update policy:** fix allowlists, namespace mappings, proxy rules, lockfile reviews, and alerts.

If an upstream announces a yanked/revoked package, evaluate copies that were cached or mirrored prior to the revocation. The package no longer appearing on a public registry does not mean the malicious content has disappeared from internal systems.

## 20. Implementation Roadmap

Implementation can proceed in the following order:

1. **Inventory build inputs:** manifests, lockfiles, dependency graphs, plugins, actions, toolchains, images, scripts, and direct URLs.
2. **Map sources:** registries, proxies, mirrors, Git hosts, artifact stores, and caches; identify owners and publish permissions.
3. **Segment sources:** internal namespaces, public proxies, release registries, toolchain/image stores, and exceptions.
4. **Lock dependencies:** versions/revisions, lockfiles, checksums, digests, and signature verification.
5. **Block out-of-policy download paths:** package manager configs, proxy enforcement, and network egress.
6. **Isolate caches:** trust domains, keys tied to lockfiles/toolchains, and writer/reader permissions.
7. **Protect installers:** isolated runners, no unnecessary secrets, and restricted networking.
8. **Create controlled builds:** pin toolchains, record provenance, and reduce dynamic downloads.
9. **Add enforcement tests:** wrong registry, fallback, hash mismatch, bad signature, URL redirect, and cross-trust cache.
10. **Audit periodically:** review new packages, new sources, publisher permissions, proxy configurations, and dependency drift.

Useful metrics include the percentage of dependencies with recorded sources; percentage of release builds using frozen lockfiles; number of resolver attempts to reach out-of-allowlist sources; number of internal packages with namespace mapping; number of blocked cross-trust caches; and time to revoke a compromised package.

## 21. Pre-Acceptance Checklist for Download Sources

- [ ] Inventoried direct and transitive dependencies, plugins, actions, toolchains, images, and directly downloaded scripts.
- [ ] Every source has a clear owner, purpose, registry/repository, and publish permissions.
- [ ] Internal namespaces are bound to the internal registry; no out-of-policy public fallback.
- [ ] Public dependencies are fetched through an approved registry/proxy.
- [ ] Git dependencies use commit SHAs or immutable revisions and the source repository is verified.
- [ ] Binary download URLs have a host allowlist, version pin, and checksum/signature.
- [ ] Manifests and lockfiles are reviewed together.
- [ ] Release builds use frozen/locked dependency resolution when supported by the tool.
- [ ] Hashes/digests are verified and mismatches fail the build.
- [ ] Signatures are checked against signer policy where available.
- [ ] Package managers, compilers, plugins, actions, and base images are pinned.
- [ ] Install scripts run on isolated runners without unnecessary secrets.
- [ ] Proxies/mirrors have audit logs, retention, overwrite protection, and a quarantine process.
- [ ] Runners cannot bypass proxies or directly download from out-of-policy sources.
- [ ] Caches are segmented by trust class and keyed on lockfile/toolchain.
- [ ] Release builds can trace package source, version, digest, and build run.
- [ ] SBOMs/provenance reflect dependencies used in the actual build.
- [ ] Tests exist proving wrong registries, fallbacks, hash mismatches, and direct network bypasses are blocked.
- [ ] Procedures exist to revoke packages, caches, credentials, and artifacts when an upstream is compromised.

## Conclusion

Dependency download sources determine which components are allowed to enter the build process. Registries, proxies, mirrors, Git repositories, direct URLs, plugins, actions, toolchains, and caches are all part of the trust chain. Version pinning and lockfiles fix selections; digests and signatures support verifying content and identity; allowlists and network policies restrict sources; controlled proxies create an enforcement and audit point; and isolated runners reduce impact when dependencies execute code.

A trustworthy pipeline needs to know where packages come from, which source the resolver chose, what content was downloaded, and who has permission to change that source. When download sources are reviewed, pinned, verified, and audited before dependencies are executed, the organization reduces the risk of an external change silently entering released artifacts.
