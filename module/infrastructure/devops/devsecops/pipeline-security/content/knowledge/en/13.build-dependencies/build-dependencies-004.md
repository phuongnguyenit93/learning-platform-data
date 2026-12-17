# Explicit Source Precedence to Reduce Confusion Between Internal and Public Packages

## Objectives and Scope

CI/CD pipelines regularly download libraries, modules, plugins, actions, and packages from multiple registries. A project may consume public packages from npm, PyPI, Maven Central, or NuGet Gallery while also consuming internal packages published by the organization. If the same package name can resolve from both internal and public sources without explicit rules, a build can accidentally download an externally controlled package. An attacker can register an unclaimed package name on a public registry, publish a higher version number, or exploit fallback configurations to cause the pipeline to select the spoofed package. This is a form of dependency confusion.

This lesson belongs to the **DEVSECOPS_PIPELINE_SECURITY** module and focuses on **explicit source precedence to reduce confusion between internal and public packages**. It covers dependency resolution models, namespace boundaries, registry selection rules, package source mapping, internal proxies, lockfiles, provenance checks, package verification, network controls, caching, and resolver testing.

The objective is to ensure every dependency is fetched from a source approved for its corresponding namespace and purpose. The pipeline must be able to answer: which package was requested, which name and version were resolved, which registry supplied it, what content was downloaded, and what evidence confirms that content. Having the right package name and version is insufficient if the publishing source is wrong.

After completing this lesson, learners will be able to:

- Explain dependency confusion and how multi-registry configurations create risk.
- Classify internal, public, vendor, and Git-sourced dependencies.
- Design namespaces and package name ownership rules.
- Configure explicit package sources according to each package manager's capabilities.
- Avoid uncontrolled fallback between internal and public registries.
- Use a proxy or repository manager to enforce centralized source policies.
- Combine lockfiles, checksums, signatures, and provenance to verify packages.
- Test that internal dependencies cannot be substituted with identically named public packages.
- Monitor changes to sources, caches, and resolver configurations in CI/CD.

## 1. Dependency Resolution Model

### 1.1. How Do Package Managers Locate Packages?

When a build requests a dependency, the package manager must determine:

- Package or module name.
- Version or version range.
- Namespace, group, or scope.
- Permitted registries or repositories to search.
- Authentication rules and credentials.
- Transitive dependencies.
- Package content to download and verify.

How package managers choose sources varies. Some ecosystems use a single default registry, some allow declaring multiple repositories, and some support mapping package patterns to specific sources. Some tools query multiple sources and pick a matching version; others have specific ordering and fallback rules. Never infer that the first declared source always takes precedence.

Therefore, source policy must be based on the actual behavior of the package manager and version in use. Check official documentation, the effective configuration, and resolver output inside the CI environment.

### 1.2. Common Dependency Sources

| Source | Examples | Required Controls |
|---|---|---|
| Public registry | npm registry, PyPI, Maven Central, NuGet Gallery | TLS, package name, version, integrity, and usage policy |
| Internal registry | Organizational artifact repository | Owned namespace, publish permissions, read scope, and audit |
| Internal proxy/cache | Repository manager fronting multiple sources | Routing rules, cache policy, upstream allowlist, and retention |
| Git repository | Modules or dependencies fetched via Git URL | Repository allowlist, immutable commits, and source verification |
| Vendor package | Packages distributed by a vendor | Official source, signature/checksum, and update process |
| Internal artifact | Packages built in another pipeline | Digest, provenance, builder identity, and access control |

Do not let a package manager search any source merely because that source is reachable. Every source must be approved and have a clear purpose.

### 1.3. Distinguishing Package Name from Package Source

A package name does not prove who owns or published that package. Two independent registries can host packages with the same name. The same version string also does not guarantee identical content.

A trustworthy dependency identifier must combine multiple factors:

- Ecosystem and package type.
- Full name, including scope/group/namespace if applicable.
- Resolved version.
- Source registry or repository.
- Content digest or checksum.
- Signature or provenance if available.
- Metadata about the publisher and release time.

For example, a package named `internal-auth` at version `2.4.1` can exist in both an internal registry and a public registry. If the pipeline checks only name and version, it may fail to notice two different contents.

### 1.4. Trust Boundaries of Package Sources

Sources can be divided into:

- **Managed internal sources:** the organization controls namespaces, publish permissions, retention, and audits.
- **Approved public sources:** external registries permitted under policy.
- **Unverified external sources:** URLs, Git repositories, or registries declared ad hoc by consumers.
- **Disallowed sources:** endpoints outside the allowlist or failing verification requirements.

Dependencies from public sources can still be used, but they must pass policy checks. Internal dependencies must be fetched from organization-managed sources without letting a public source compete under the same name.

## 2. What Is Dependency Confusion?

### 2.1. The Source Confusion Mechanism

Dependency confusion occurs when a resolver can pick a package from an unintended source because the package name, version, or source rules are not tightly constrained.

A typical scenario:

1. An organization uses an internal package named `payments-core`.
2. The pipeline configures both an internal registry and a public registry.
3. The resolver has no rule forcing `payments-core` to come only from the internal registry.
4. A public package with the same name appears with a version or metadata that causes the resolver to pick it.
5. The build downloads and executes the public package's content in the CI environment.

If the package contains an install script or code imported during the build, it can execute in the runner context and access data granted to the job.

### 2.2. Conditions That Increase Risk

- Internal package names lack a dedicated namespace.
- The internal package is not yet published or the internal registry is temporarily unavailable.
- The resolver searches multiple sources and picks the highest version.
- Fallback configuration switches to the public registry when the internal source returns an error.
- Package manager configuration is taken from an untrusted repository or environment.
- The build allows caller-supplied dependency sources.
- No lockfile exists or the lockfile is not checked.
- Checksums or signatures are not verified.
- Caches can hold packages written by untrusted jobs.
- Runner egress permits access to arbitrary registries.
- Internal registry credentials have write or broad permissions inside dependency-install jobs.

### 2.3. A Higher Version Is Not a Sign of Legitimacy

A resolver may select the highest version across all sources it queries. If an identically named public package has a higher version than the internal package, certain configurations can cause the public package to win. This depends on the package manager; not all tools apply the same algorithm.

Do not use a "pick the latest version from any source" rule for internal packages. Namespaces and source mappings must determine the source before a version is chosen.

### 2.4. Fallback Can Break Trust Boundaries

Fallback seems convenient: if the internal registry cannot find a package, try the public registry. However, for packages belonging to an internal namespace, a 404 or transient error must not automatically turn into a public search.

Distinguish between:

- Public packages allowed to be fetched from an upstream.
- Internal packages that require an internal source.
- Packages not yet present in the internal registry.
- An internal registry that is failing or unable to authenticate.
- Insufficient credential permissions.
- A registry returning an error due to policy or package status.

For internal packages, source errors must cause the build to fail explicitly or wait for resolution. Never silently switch to another source.

## 3. Designing Namespaces and Package Ownership

### 3.1. Reserving Dedicated Namespaces for Internal Packages

Prefer namespace mechanisms supported by the package manager:

- npm scopes, such as `@company/package`.
- Maven group or artifact namespaces.
- NuGet namespaces or package source mapping.
- Go module names based on domain/repository path.
- Dedicated namespaces inside the internal registry.
- Prefixes or groups registered and managed by the organization.

The namespace must be controlled by the organization. Do not use generic names that another party can easily register on a public registry.

Example conventions:

| Ecosystem | Internal Package | Required Source |
|---|---|---|
| npm | `@acme/platform-auth` | Internal registry configured for the `@acme` scope |
| Maven | `com.acme.platform:auth-client` | Internal repository or managed proxy |
| NuGet | `Acme.Platform.Auth` | Package source mapping to internal feed |
| Python | `acme_platform_auth` | Managed internal index/proxy per policy; managed project names |
| Go | `git.example.internal/platform/auth` | Module path under an internal domain |
| Container image | `registry.example.internal/platform/auth` | Internal registry by namespace |

Names in the table are examples only. Use domains and namespaces under the organization's actual control.

### 3.2. Registering and Protecting Name Ownership

Maintain an inventory of internal namespaces and packages:

- Which namespace belongs to which group or team?
- Who can create new packages?
- Who can publish versions?
- Is there a process for renaming or transferring ownership?
- Are any packages abandoned or unmaintained?
- Could any package names be claimed on public registries?
- Are alerts triggered when a public package with a matching name is detected?

Do not protect only existing packages. Internal names referenced in source code but not yet published must also be treated as at-risk namespaces.

### 3.3. Separating Publish and Consume Permissions

Package read permissions and package publish permissions must be separated:

- Dependency-install jobs need read-only permissions.
- Only release jobs that publish new packages need write permissions.
- Untrusted pull requests never receive publish credentials.
- Registry admin accounts are never used as routine build credentials.
- Package deletion or overwrite permissions require separate controls.

A package manager may send registry credentials during dependency resolution. Therefore, registry configurations and token scopes must be inspected to avoid exposing write credentials to jobs running untrusted code.

### 3.4. Avoiding Ambiguous Internal Names

Names such as `utils`, `common`, `auth`, `logging`, or `build-tools` easily collide with public packages. If generic names are already in use:

- Register and protect the names on public registries where appropriate.
- Migrate to a scoped internal namespace.
- Map legacy names to a mandatory internal source.
- Maintain compatibility during the migration period.
- Check transitive dependencies still referencing legacy names.
- Prevent fallback to public sources.

Renaming requires planning because multiple consumers may depend on the legacy package.

## 4. Source Selection Rules and Precedence Order

### 4.1. Source Policy Must Be Defined Per Package

Instead of configuring a generic list of registries and letting the resolver decide, define explicit rules:

- Internal namespace A resolves only from internal registry A.
- Internal namespace B resolves only from internal repository B.
- Public packages resolve only from approved proxies or public sources.
- Git dependencies come only from allowlisted repositories and immutable commits.
- Release container images come only from managed registries.

Each dependency must have a defined source policy. If a package manager does not support tight enough mapping, use a single proxy or supplementary enforcement checks.

### 4.2. Never Assume a Source List Implies Precedence

Some package managers query multiple sources and pick the highest version rather than always preferring the first declared source. Some tools fall back only when an upstream returns specific status codes. Some support mapping package patterns to specific sources.

Therefore:

- Read the documentation for the exact package manager/version.
- Check merged configurations from project, user, global, and environment levels.
- Verify the actual endpoints queried.
- Test behavior when the internal source returns 404, 401, 403, 5xx, or times out.
- Test identically named packages present in multiple sources.
- Do not rely on line ordering in config files if the tool does not guarantee those semantics.

### 4.3. Using an Internal Proxy as a Control Point

A repository manager or artifact proxy can sit in front of multiple upstreams. It helps centralize:

- Upstream allowlists.
- Internal namespace routing.
- Public package caching.
- Package scanning and policies.
- Download/publish auditing.
- Retention and immutability.
- Credentials between the pipeline and upstreams.
- Blocking non-compliant packages.

A common pattern is that consumers access only a single internal endpoint. The proxy routes internal namespaces to hosted repositories, while public packages are fetched through configured proxy groups/virtual repositories.

A proxy does not automatically eliminate dependency confusion. If a proxy group allows the same package name from multiple upstreams with ambiguous selection rules, the risk remains. Configure explicit routing and namespace precedence.

### 4.4. Behavior When a Source Is Unavailable

Define clearly:

- If the internal source is unavailable, internal packages must fail closed.
- If the public proxy is unavailable, builds may fail or use verified caches per policy.
- Do not switch to unapproved registries just to keep builds running.
- Do not disable TLS or signature checks to bypass errors.
- Do not temporarily add registries inside workflows without review.
- Log the failing source and affected packages.

Availability must not be achieved by silently expanding trusted sources.

## 5. Source Configuration in Package Managers

Each ecosystem has its own mechanisms. The examples below illustrate ways to restrict sources; verify the tool version and effective configuration before applying them.

### 5.1. npm: Scoped Registries

npm supports binding a scope to a specific registry. Example:

~~~ini
registry=https://packages.example.internal/npm-public/
@acme:registry=https://packages.example.internal/npm-internal/
//packages.example.internal/npm-internal/:_authToken=<TOKEN_FROM_SECRET_MANAGER>
always-auth=true
~~~

In this example:

- Packages under the `@acme` scope are fetched from the internal registry.
- Unscoped packages use the approved public proxy registry.
- Tokens have read-only scope and are supplied through secrets only to jobs that need them.
- Never commit token values into configuration files.

Inspect `.npmrc` files at project, user, and global levels. A config file inside the repository can override or add unintended sources. For untrusted pull requests, do not supply write tokens.

For internal packages, use a scope with clear ownership. If legacy unscoped packages exist, enforce source policies or migrate them so the resolver cannot pick an identically named public package.

### 5.2. Python/pip: Avoid Using Extra Indexes as Source Precedence

pip can search packages in the primary index and any declared extra indexes; do not treat extra indexes as low-priority fallback sources. When multiple sources hold the same name, the resolver may choose the best candidate based on version and active rules.

A simpler configuration is using a single managed internal index/proxy:

~~~ini
[global]
index-url = https://packages.example.internal/pypi/simple
disable-pip-version-check = true
require-hashes = true
~~~

The internal proxy is responsible for fetching permitted public packages and resolving internal packages per namespace policy. Do not configure `extra-index-url` pointing straight to PyPI for the same set of internal packages without mapping or other controls ensuring source isolation.

For private packages, govern namespaces and name ownership. Use locks/requirements with hashes to verify content; hashes alone do not establish source if identical content can be downloaded from multiple endpoints, so enforce a separate source policy.

### 5.3. Maven: Mirrors and Repository Policies

Maven can pull artifacts from multiple repositories declared in POMs, settings, or parent POMs. Mirrors in settings can redirect repositories to an internal repository manager:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>approved-repository-manager</id>
      <mirrorOf>*</mirrorOf>
      <url>https://packages.example.internal/maven/virtual</url>
    </mirror>
  </mirrors>
</settings>
~~~

The repository manager must route internal groups to hosted repositories and public artifacts to upstream proxies per policy. Do not allow consumers to add arbitrary repositories without review.

With Maven, internal `groupId` values should use domain namespaces owned by the organization. Review parent POMs, `pluginRepositories`, `repositories`, and settings loaded in CI. Build plugins are also code-executing dependencies and require separate source, version, checksum, and privilege controls.

### 5.4. NuGet: Package Source Mapping

NuGet supports Package Source Mapping to bind package patterns to package sources. Example `nuget.config`:

~~~xml
<configuration>
  <packageSources>
    <clear />
    <add key="internal" value="https://packages.example.internal/nuget/v3/index.json" />
    <add key="public-proxy" value="https://packages.example.internal/nuget-public/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="internal">
      <package pattern="Acme.*" />
    </packageSource>
    <packageSource key="public-proxy">
      <package pattern="*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
~~~

Mappings must be checked against NuGet's specific rules and configurations across the entire directory tree. Broad patterns can create unexpected overlaps; prefer explicit patterns and test colliding package names.

NuGet source mapping does not replace verifying package signatures, versions, and publishing sources. Credentials for internal feeds must have minimal read permissions.

### 5.5. Go Modules: GOPROXY and Private Module Rules

Go module paths typically carry domain-based namespaces, helping distinguish internal modules from public modules. Example:

~~~bash
GOPRIVATE=git.example.internal/*
GONOSUMDB=git.example.internal/*
GOPROXY=https://proxy.example.internal
GOSUMDB=sum.golang.org
~~~

The internal proxy must handle private modules per policy and must not fall back to a public proxy for internal namespaces. Understand the semantics of the `GOPROXY` list: separators and status codes determine when the resolver moves to the next source. Do not add a public proxy as a fallback for private modules without strict controls.

`GONOSUMDB` affects only verification via the public checksum database for matching modules; it does not replace verifying private sources. Keep `go.sum`, check module paths, and pin versions/commits as required.

### 5.6. Container Images and OCI Artifacts

Container images are also pipeline dependencies. Use explicit registries and namespaces:

- Internal images come from the internal registry.
- External images are mirrored or allowlisted.
- Production uses digests rather than floating tags.
- Jobs cannot select arbitrary registries.
- Verify signatures and provenance where available.
- Inspect base images and transitive image layers.
- Restrict pull/push permissions by namespace.

Example immutable image reference:

~~~yaml
image: registry.example.internal/platform/build-tools@sha256:<VERIFIED_IMAGE_DIGEST>
~~~

A digest identifies image content, but policy must still verify the registry, signer, and build origin. A valid digest from an unapproved source still should not be accepted.

## 6. Lockfiles and Reproducibility

### 6.1. What Do Lockfiles Do and Not Do?

A lockfile records resolved dependency versions and, depending on the ecosystem, may store URLs, checksums, or source metadata. It helps builds reproduce consistently and reduces the chance of the resolver picking new versions on every run.

However, a lockfile does not by itself guarantee:

- That the package came from the right registry.
- That the registry is approved by the organization.
- That the package has not been replaced.
- That credentials were used securely.
- That all transitive dependencies come from trusted sources.
- That the package has a valid publisher or provenance.

Inspect lockfiles together with source mappings, digests, and policies.

### 6.2. Committing and Reviewing Lockfiles

Rules:

- Commit the lockfile when supported by the ecosystem and the project needs reproducible builds.
- Review all changes to packages, versions, URLs, and checksums.
- Do not delete the lockfile as a "quick fix" for resolver issues.
- Do not automatically update dependencies without inspecting sources.
- Check that the lockfile was generated by an appropriate package manager/version.
- Ensure CI uses frozen/locked mode when supported.
- Do not let a pull request both modify the lockfile and receive release credentials.

A minor version bump can change the registry source or package publisher. Reviews must inspect sources, not just version numbers.

### 6.3. Hashes and Checksums

Hashes in a lockfile or requirements file verify that downloaded content matches approved content. If content changes without the hash changing, the resolver must reject it.

- Use modern algorithms supported by the ecosystem.
- Obtain hashes from trusted sources.
- Do not blindly update hashes just to turn a build green.
- Review hash changes alongside version and source changes.
- Verify package archives after downloading.
- Store digests in build metadata when needed for audits.

A hash proves content matches a reference value. It does not prove who published that content. To verify the publisher, signatures or provenance and a signer-identity policy are needed.

### 6.4. Reproducible Builds and Dependency Pinning

For critical builds:

- Pin direct and transitive versions.
- Pin container images by digest.
- Pin Git dependencies by commit SHA.
- Record toolchain versions.
- Use lockfiles/frozen mode.
- Restrict dynamic versions and broad version ranges.
- Record resolved registries/sources.
- Test repeated builds when high reproducibility assurance is required.

A version range like `2.x` or `latest` can resolve to different content over time. For release pipelines, use immutable identifiers and a reviewed update workflow.

## 7. Internal Proxies and Upstream Management

### 7.1. Role of a Repository Manager

A proxy/repository manager provides a single endpoint for consumers and manages multiple upstreams. It can:

- Store internal packages published by the organization.
- Cache approved public packages.
- Block internal namespaces from public upstreams.
- Scan packages and metadata.
- Control banned versions or quarantined packages.
- Manage upstream credentials.
- Audit downloads, publishes, and deletions.
- Enforce retention and immutable releases.

Consumers need only read access to the internal endpoint. Upstream credentials remain on the proxy rather than being distributed to individual runners.

### 7.2. Configuring Namespace Routing

Explicitly define routing:

- Which internal namespace belongs to which hosted repository.
- Which upstream supplies public packages.
- Whether packages outside the inventory are allowed.
- Which error to return if an internal package does not exist.
- Whether upstreams are permitted to return packages colliding with internal namespaces.
- How quarantined packages are handled.
- How packages are promoted from staging to release.

Do not let a proxy group pick identically named packages across multiple upstreams under unclear rules. Configure one authoritative source per namespace.

### 7.3. Cache Management

Caches speed up builds and reduce upstream dependency, but they can hold stale or replaced content.

- Cache by package/version/source.
- Never allow caches to overwrite published internal packages.
- Never allow consumers to write directly to caches.
- Verify checksums upon restore.
- Retain upstream provenance.
- Maintain a purge process when packages are quarantined.
- Never share caches across different trust levels if write permissions are unequal.
- Monitor cached packages no longer supplied by the upstream.

Do not treat a cache hit as proof that a package is verified. Caches must store source metadata and digests.

### 7.4. Promoting Packages Through Repositories

A secure flow can include:

1. Public dependencies are fetched by the proxy into a quarantine or staging area.
2. Scanners and policies inspect the package.
3. The package is approved and source metadata is recorded.
4. The package is promoted or cached into an approved repository.
5. Production builds read only from approved repositories.
6. Audits record which human/automation promoted it and which digest was accepted.

For internal packages, publish into hosted repositories under the organization's namespace. There is no need to query a public upstream to find internal packages.

## 8. Network Controls and Resolver Configuration

### 8.1. Endpoint Allowlists

Runners should reach only approved registries/proxies. Use egress firewalls, proxies, or DNS/network policies to restrict endpoints.

- Block public registries if policy requires all dependencies to pass through an internal proxy.
- Allow required endpoints by domain and port.
- Restrict redirects to disallowed hosts.
- Validate TLS certificates.
- Never disable TLS verification.
- Monitor connections to unfamiliar registries.
- Separate network privileges between build jobs and release jobs.

An egress allowlist is a supplementary layer of defense. Package manager configs and policies must still specify which packages come from which sources.

### 8.2. Effective Configuration Must Be Controlled

Package managers can read configuration from multiple locations:

- Repository files.
- User directory files.
- System-wide configurations.
- Environment variables.
- CLI arguments.
- Configurations generated at runtime by actions or scripts.

In CI:

- Use configurations managed by the platform team.
- Record config source and version.
- Remove or restrict unwanted user-level configurations.
- Prevent pull requests from altering registry endpoints without review.
- Never pass tokens via command line or URLs.
- Inspect the final effective configuration before resolving dependencies.

A committed configuration file does not guarantee it is the only active configuration.

### 8.3. Registry Authentication and Credentials

Registry credentials must:

- Have read-only privileges for dependency installation steps.
- Have publish privileges only in release jobs.
- Be scoped by repository/namespace where supported.
- Be short-lived or rotated.
- Be stored in a secret manager.
- Never appear in logs or caches.
- Never be granted to forks or untrusted workflows.

If the package manager supports host/path-scoped credentials, send credentials only to the corresponding endpoint. Never use a single write-privileged token across all registries.

### 8.4. Blocking Source Injection

Do not allow users or pull requests to arbitrarily supply:

- Registry URLs.
- Git URLs.
- Package sources.
- Mirror endpoints.
- CA bundles or TLS bypasses.
- Package manager config paths.
- Credential references.

If source selection is needed, use an enum or mapping managed by the platform team. Validate scheme, hostname, port, and resource scope. Never use URLs from untrusted input to download and execute code in a runner.

## 9. Transitive Dependencies, Plugins, and Build Tools

### 9.1. Sources of Transitive Dependencies

A single direct package can pull in dozens of transitive dependencies. Every dependency must be resolved under the same source policy.

- Scan the full dependency graph.
- Identify internal namespaces appearing at any depth.
- Check for identically named packages on public registries.
- Verify the lockfile covers transitive dependencies.
- Record resolved sources and digests.
- Prevent plugins from adding out-of-policy repositories.

Do not review only packages declared directly in the manifest.

### 9.2. Build Plugins with Execution Privileges

Maven/Gradle plugins, npm lifecycle scripts, Python build backends, and package install scripts can execute code during resolution or build. Treat them as code-executing dependencies.

- Pin plugin versions.
- Verify sources and publishers.
- Restrict permissions of jobs installing plugins.
- Do not grant signing/deploy secrets to the dependency resolution phase.
- Use isolated runners.
- Check network egress.
- Monitor changes to plugins and build extensions.
- Separate build/test from publish/sign.

A package downloaded solely for building can still run install scripts. Do not wait until the application imports a package to enforce controls.

### 9.3. Git Dependencies and Submodules

Git dependencies can point to arbitrary repositories or branches. Controls:

- Allow only approved domains/repositories.
- Pin commit SHAs instead of floating branches.
- Review submodule URLs and commits.
- Inspect nested submodules.
- Verify commit/tag signatures if required by policy.
- Do not grant write credentials to the checkout step.
- Do not allow workflows to pull Git URLs from untrusted inputs.

A commit SHA identifies Git tree content, but it does not by itself prove the publisher or reviewer. Combine it with repository ownership and provenance.

### 9.4. Third-Party Build Plugins and Actions

CI actions or plugins can run before application dependencies are installed. Manage their sources and versions:

- Pin commit SHAs or digests.
- Verify repositories and publishers.
- Review permissions and network access.
- Check transitive dependencies.
- Separate high-privilege actions from untrusted jobs.
- Never fetch scripts at runtime by floating tags.
- Record action/plugin versions in provenance.

Application package sources and pipeline action sources are two parts of the same supply chain; both require a source policy.

## 10. Provenance and Package Verification

### 10.1. Recording Resolved Sources

Every critical build should record:

- Package name and namespace.
- Resolved version.
- Registry/repository URL or source ID.
- Digest/checksum.
- Lockfile and manifest revisions.
- Package manager/version.
- Dependency graph or SBOM.
- Download timestamp.
- Builder identity and workflow.
- Policy version and scan results.

Do not record credentials or query strings containing secrets in metadata.

### 10.2. Signatures and Publisher Identity

If the ecosystem supports package signing or provenance:

- Verify signatures against a managed trust root.
- Check signer/publisher identity.
- Check source repository and workflow.
- Check artifact digest.
- Check timestamps and certificate status.
- Reject unapproved signers.
- Store verification results.

A signature is meaningful only when policy defines who is permitted to sign and keys are protected. A package with a valid signature from an unapproved publisher still should not be accepted.

### 10.3. SBOM and Dependency Inventory

An SBOM shows which packages are included in an artifact, though it does not by itself prove the source is right. Combine the SBOM with:

- Package URL or full identifier.
- Version and digest.
- Source registry.
- Dependency relationships.
- License and vulnerability findings.
- Artifact provenance.

When an internal package is discovered to have resolved from a public source, query which builds and artifacts consumed that package.

### 10.4. Package Acceptance Policy

A package can be accepted when:

- Namespace and source comply with policy.
- Version is pinned or approved.
- Digest matches the lockfile/metadata.
- Signatures/provenance meet requirements if available.
- It is not quarantined or banned.
- Security scans pass thresholds.
- Publisher and repository have an owner.
- Transitive dependencies comply with policy.

If critical evidence is missing, the pipeline must fail closed or route the package to review; never automatically lower standards to keep builds going.

## 11. Testing Source Resolution

### 11.1. Testing Internal Packages with Public Name Collisions

In a sandbox, create a test package under a controlled namespace and simulate an identically named package on another source. Verify:

- The resolver chooses the internal registry.
- No requests looking up the internal package are sent to the public registry.
- An internal 404 does not trigger a public fallback.
- A public package with a higher version does not replace the internal package.
- Caches do not alter source mappings.
- Lockfiles and digests match approved content.

Use test packages and isolated registries; never upload spoofed packages to public registries.

### 11.2. Testing Registry Failures

Simulate:

- Internal registry returning 404.
- Internal registry returning 401/403.
- Internal registry timing out or returning 5xx.
- Public proxy upstream unavailable.
- Quarantined package.
- Expired credentials.
- Registry redirecting to a disallowed host.

For internal namespaces, errors must not cause the resolver to switch to a public source. For public packages, fallback behavior must follow proxy policy and never skip verification.

### 11.3. Testing Configuration and Overrides

Inspect:

- Project config files.
- User/global configs on runners.
- Environment variables.
- CLI options.
- Dependency install scripts.
- Actions/plugins that can modify configs.
- Pull requests modifying manifests or lockfiles.
- Container images carrying default configs.

A passing result means the pipeline uses the approved configuration and catches any out-of-policy overrides.

### 11.4. Risk–Control–Evidence Matrix

| Risk | Control | How to Test | Passing Evidence |
|---|---|---|---|
| Internal package fetched from public registry | Mandatory namespace/source mapping | Create a colliding package in sandbox | Resolver queries only the internal source |
| Public package has a higher version | Per-package source policy | Compare same-named packages across two sources | Public version is not selected for internal namespace |
| Internal 404 triggers fallback | Fail closed for internal namespaces | Simulate 404/timeout | Build fails clearly without contacting public |
| Resolver queries multiple sources with unclear order | Single proxy or explicit mapping | Trace requests and resolver output | Resolved source matches policy |
| PR config changes registry | Platform-managed config and review | Test PR changing endpoint | Change is blocked or requires approval |
| Cache holds package from wrong source | Cache key/source metadata and digest | Load invalid test cache | Cache is rejected |
| Internal credentials leaked | Per-job read-only token | Inspect permissions and logs | No publish permission, no token exposure |
| Git dependency points to unfamiliar source | Repository allowlist and commit pin | Try out-of-allowlist URL | Resolver rejects it |
| Package lacks provenance | Verification policy | Use package missing attestation | Quarantined or rejected per policy |
| Out-of-policy transitive dependency | Graph scan and source mapping | Inspect dependency tree | Every package has an accepted source |

### 11.5. Passing Test Criteria

A pipeline is considered compliant when:

- Every namespace has an authoritative source.
- Internal packages cannot resolve from public registries.
- Public dependencies flow only through approved sources.
- No unintended fallbacks exist.
- Lockfiles and digests are checked.
- Resolver configuration cannot be silently overridden.
- Credentials have read scope and are granted only to jobs that need them.
- Transitive dependencies and plugins are covered.
- Resolution results are logged for audit.
- Source policy changes have an owner and review.

## 12. Governing Package Source Changes

### 12.1. Registry Changes Require Review

Changing a registry URL, mirror, package scope, or source mapping can change the source of executed code. Therefore, review must cover:

- Reason for the change.
- Affected namespaces and packages.
- Old and new sources.
- Fallback behavior.
- Credentials and permissions.
- Cache migration.
- Lockfile changes.
- Provenance and verification policies.
- Affected consumers and workflows.
- Rollback plan.

Do not treat registry URLs as harmless operational settings.

### 12.2. Internal Package Migration Process

A migration may include:

1. Identify the legacy package, owner, and all consumers.
2. Register the new namespace owned by the organization.
3. Publish the package to the new internal registry.
4. Set up source mappings and read/write permissions.
5. Update consumer manifests and lockfiles.
6. Test that no queries reach public sources for the internal namespace.
7. Roll out by consumer group.
8. Monitor errors and transitive dependencies.
9. Deprecate publishing the legacy package or redirect per policy.
10. Revoke legacy credentials and endpoints once no consumers remain.

Do not delete legacy packages or sources before confirming all consumers have migrated.

### 12.3. Temporary Exceptions

If access to an out-of-policy package source is needed, the exception must state:

- Specific package and version.
- Registry or repository URL.
- Business justification.
- Risk-accepting owner.
- Required digest/signature/provenance.
- Permitted workflows and repositories.
- Exception duration.
- Compensating controls.
- Review date and revocation conditions.

Do not create a broad exception covering an entire registry or all packages just to handle one dependency.

## 13. Common Mistakes

**Assuming the first declared registry always takes precedence.** Some resolvers query multiple sources and pick candidates by version. Check the package manager's semantics and use source mapping.

**Using an extra index as a fallback for internal packages.** The resolver can select an identically named public package. Use a single proxy or explicit namespace mapping.

**Letting internal packages use generic names.** Names easily collide and ownership is hard to prove. Use an organization-owned scope/domain namespace.

**Pinning versions without pinning sources.** Identical names and versions can hold different contents across registries. Record sources and verify digests.

**Trusting a lockfile as sufficient.** A lockfile may not bind sources in the expected way. Combine source policies, hashes, and provenance.

**Allowing fallback when the internal registry errors.** Operational errors can cause builds to download packages from unintended sources. Fail closed for internal namespaces.

**Allowing pull requests to change package manager configs.** PRs can swap registries or remove mappings. Protect configurations and require review.

**Checking only direct dependencies.** Transitive packages and plugins can also originate from out-of-policy sources. Inspect the entire dependency graph.

**Using write tokens to install dependencies.** Package install jobs do not need to publish. Use dedicated read-only credentials.

**Trusting caches without verifying sources.** Caches can hold wrong or poisoned packages. Tie caches to source metadata and digests.

**Treating any signature as sufficient proof.** A signature from an unapproved publisher is still untrusted. Verify signer identity and policy.

**Allowing runners to access arbitrary registries.** Open egress makes config-based source policies easy to bypass. Combine network allowlists with resolver policies.

## 14. Self-Check List

Before allowing a pipeline to resolve dependencies, confirm:

- [ ] Classified internal, public, vendor, and Git dependencies.
- [ ] Internal namespaces are under the organization's control.
- [ ] Every namespace has a published authoritative source.
- [ ] No internal package can fall back to a public registry.
- [ ] Understood source and fallback semantics of the exact package manager/version.
- [ ] Internal registries/proxies are centrally configured and have an owner.
- [ ] Public dependencies go only through approved upstreams.
- [ ] Package source mappings or routing policies are tested.
- [ ] Project, user, global, and environment configurations are controlled.
- [ ] Lockfiles are committed, reviewed, and used in frozen/locked mode where appropriate.
- [ ] Versions, checksums, and digests are verified.
- [ ] Signatures/provenance are checked against approved signer identities.
- [ ] Transitive dependencies, plugins, and Git dependencies are covered.
- [ ] Dependency-install credentials are read-only and narrowly scoped.
- [ ] Untrusted jobs do not receive publish credentials.
- [ ] Runner egress is restricted to permitted registries/proxies.
- [ ] Caches retain source metadata and are not shared across trust levels out of policy.
- [ ] Tested colliding names and higher public versions.
- [ ] Internal 404/timeouts do not trigger public fallback.
- [ ] Registry/source mapping changes have an owner, review, and rollback plan.
- [ ] Build metadata records package, version, source, digest, and policy result.

## Conclusion

Explicit source precedence is a supply-chain control, not merely a package manager convenience setting. Organization-owned namespaces, explicit source mappings, proxies with routing policies, lockfiles, checksums, signatures, and provenance establish which packages may participate in a build. For internal dependencies, the internal source must be authoritative; errors or missing packages must never silently fall back to a public registry. When resolver configurations are protected, credentials are read-only, networking is restricted, and resolution results are logged, pipelines substantially reduce dependency confusion risk and can prove the origin of the dependencies used.
