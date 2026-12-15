# Dependency confusion

Dependency confusion is a software supply chain attack in which a build system or package manager mistakenly selects a dependency from an untrusted source. A common scenario occurs when an organization uses internal packages whose names or coordinates can be claimed on public registries. An attacker registers an identically named package on a public source, sometimes with a higher version or plausible-looking metadata. When the pipeline resolves dependencies, the package manager may accidentally download the attacker's package instead of the intended internal package.

The attack does not necessarily exploit a vulnerability in the package manager. The root cause typically lies in registry configurations, namespaces, source priorities, dependency metadata, lockfiles, and build pipeline access rights. Several ecosystems also have variants involving package scopes, repository fallbacks, mirrors, proxy caches, package source mappings, or orphaned names left behind after an internal project is retired.

Dependency confusion can lead to code execution during build or runtime. Many packages include install scripts, build plugins, compiler hooks, or native build steps. If a malicious dependency runs in CI, it can read source code, tokens, signing material, caches, or environment data granted to the job. If the package is bundled into the application, malicious code can continue executing in production with application privileges.

In supply chain attack surface management, every package resolution must be treated as a trust-source decision. Organizations must know which dependencies are internal, where the package manager is permitted to fetch them from, who can publish those names, and what evidence proves artifacts were built from accurate source. Pinning versions or using a private registry alone does not eliminate risk if configurations still allow the resolver to pick alternative sources.

This lesson guides how to recognize dependency confusion, inventory dependencies and package sources, protect internal namespaces, configure registries per ecosystem, govern proxies/upstreams, verify lockfiles and integrity, isolate builds, monitor package resolution, and respond when substituted packages are detected. Mitigations are presented as general principles; exact syntax and semantics must be verified against the package manager version in use.

## Learning objectives

After this lesson, you will be able to:

- Explain dependency confusion and distinguish it from typosquatting, dependency substitution, and package takeover.
- Describe the dependency resolution flow from manifest to registry and build artifact.
- Inventory internal packages, public dependencies, namespaces, sources, and consumers.
- Identify package names, scopes, or coordinates at risk of registration on public sources.
- Design source mappings and namespace ownership per ecosystem.
- Configure private registries/proxies to prevent unintended fallbacks.
- Use lockfiles, version pinning, integrity hashes, and provenance within their proper scope.
- Restrict publish permissions, package install scripts, and build runners.
- Monitor package resolution, registry access, and maintainer changes.
- Detect, quarantine, revoke, and replace compromised dependencies.
- Test configurations within approved repositories and pipelines.

## 1. Dependency confusion in the supply chain

An application typically declares dependencies in manifests via package names, group/artifact coordinates, or module paths. The package manager uses current configurations to locate packages, select versions, download artifacts, and resolve transitive dependencies. Results are stored in lockfiles, caches, or build metadata depending on the ecosystem.

Reference flow:

~~~mermaid
flowchart LR
    M[Manifest and lockfile] --> R[Dependency resolver]
    C[Registry and source configuration] --> R
    R --> P[Package source selection]
    P --> I[Internal registry]
    P --> U[Public registry or upstream]
    I --> A[Resolved artifact]
    U --> A
    A --> B[Build and install hooks]
    B --> O[Application artifact]
    S[Source mapping and policy] --> R
    V[Integrity and provenance checks] --> A
    L[Audit and monitoring] <-->|Events| R
~~~

Dependency confusion occurs when package source selection mismatches the organization's intent. The resolver may pick an identically named public package, a package from an improperly prioritized repository, or an unauthorized version from an external source.

### 1.1. Basic scenario

Suppose an organization uses an internal package named `acme-invoice-client` in a billing application. This package is published to a private registry, yet the CI package manager also queries a public registry. The internal package name has not been registered or protected on the public registry.

An attacker can:

1. Discover the internal package name via leaked source code, manifests, logs, or metadata.
2. Publish a package of the same name onto the public registry.
3. Embed malicious install scripts or build hooks inside the package.
4. Pick a higher version than the internal version or exploit how the resolver merges multiple sources.
5. Wait for the pipeline to resolve dependencies and download the package from the public source.
6. Execute code in CI or embed malicious code into released artifacts.

Choosing a higher version is only one technique in certain resolvers. Not every package manager always prefers the highest version or always chooses public registries. Outcomes depend on the ecosystem, tool version, source order, source mapping, lockfiles, and proxy configurations. Therefore, verify actual resolver behavior rather than relying on generic assumptions.

### 1.2. Conditions that increase risk

- Internal packages use generic names or lack distinct namespaces.
- Internal names remain unclaimed on public registries.
- Pipelines query multiple registries simultaneously without source mapping.
- Private registries fail and clients automatically fall back to public sources.
- Extra indexes or mirrors are configured without guaranteeing source priority.
- Lockfiles lack source identities or are regenerated outside reviews.
- Dependency version ranges are overly broad.
- Build scripts run with secret-reading permissions or broad network egress.
- Developer workstations and CI use differing registry configurations.
- Package proxies permit unapproved upstreams.
- Retired internal packages remain referenced in legacy systems.

## 2. Distinguishing from related attack types

Supply chain attacks may appear together yet require distinction to select accurate controls.

| Attack type | How it works | Defense focus |
|---|---|---|
| Dependency confusion | Resolver picks package from unintended source | Namespaces, source mapping, registry policies |
| Typosquatting | Package name closely resembles a legitimate name | Name reviews, allowlists, dependency policies |
| Package takeover | Attacker hijacks maintainer/account or package name | MFA, publisher governance, ownership monitoring |
| Dependency substitution | Artifact under same coordinate/version or tag has contents altered | Immutability, digests, signatures |
| Malicious maintainer release | Legitimate maintainer publishes malicious version | Provenance, reviews, staged updates |
| Proxy/cache poisoning | Cache or upstream returns untrusted artifact | Upstream allowlists, integrity, cache policies |
| Build system compromise | Pipeline/builder creates malicious artifact | Isolated runners, build identities, provenance |

A package name can suffer dependency confusion without any spelling error. Conversely, a typosquatted package may be chosen directly by a developer without the resolver confusing registries. Organizations must govern names, sources, and artifact contents concurrently.

## 3. How does package resolution work?

Package managers read manifests and source configurations to look up metadata, versions, and artifacts. Each ecosystem models sources differently:

- Some systems allow a default registry alongside supplemental registries.
- Some systems pick sources by package scope or namespace.
- Some systems use repository ordering, mirrors, or exclusive content filters.
- Some systems record source URLs and checksums inside lockfiles.
- Some systems resolve module paths by domain or prefix.
- Some systems route through centralized proxies rather than letting clients query public registries directly.

Do not generalize one configuration across all tools. Check official documentation for your exact package manager version, test with synthetic packages, and inspect logs/HTTP requests to confirm which source the resolver selected.

### 3.1. Inputs affecting resolution

- Manifests and dependency declarations.
- Lockfiles or dependency lock states.
- Package source configurations.
- Scope, group, namespace, or repository mappings.
- Version constraints and prerelease policies.
- Credentials and registry access permissions.
- Proxy, mirror, cache, and upstream configurations.
- Environment variables and command-line overrides.
- Tool versions and plugins.
- Cache states on runners or developer machines.

### 3.2. Resolution differences between developers and CI

Developers may have user-level configurations pointing to private registries, while CI relies on repository config files or runner images. A job might override registries via environment variables. Workstation caches can also mask changes in package sources.

Verify source selection inside the exact environment that produces released artifacts. Never conclude safety solely because installation succeeds on a developer machine.

## 4. Asset inventory for dependency confusion

Dependency inventories must indicate which packages belong to the organization, which come from public sources, and who holds authority over those names.

Fields to record:

| Group | Information |
|---|---|
| Package identity | Name, scope, group/artifact, module path |
| Classification | Internal, public, vendor, generated, deprecated |
| Owner | Team, maintainer, business owner |
| Source | Registry URL, repository ID, namespace |
| Resolution | Resolver, source mapping, fallback behavior |
| Version | Declared, resolved, locked version |
| Integrity | Hashes, signatures, provenance |
| Consumer | Application, service, build tool, pipeline |
| Dependency path | Direct/transitive, parent package |
| Publish rights | Publisher principal, namespace ownership |
| Upstream | Proxy, mirror, allowed public registry |
| Lifecycle | Active, deprecated, reserved, retired |
| Evidence | Lockfile, SBOM, build logs, audit events |

Do not store credentials or tokens in the inventory. Use principal references, secret references, and registry identifiers.

### 4.1. Finding at-risk internal packages

Reconcile:

- Package manifests in source repositories.
- Lockfiles and resolved dependency graphs.
- Private registry package catalogs.
- Build logs and verbose package manager outputs.
- SBOMs of released artifacts.
- IaC, CI configurations, and runner images.
- Package proxy caches and upstream mappings.
- Repository access logs and publish audits.
- Legacy projects and un-upgraded applications.

Focus on internal packages lacking dedicated namespaces, retired packages no longer published, packages existing in only one environment, or packages resolved across multiple registries.

### 4.2. Detecting source drift

Source drift occurs when the same dependency resolves from different sources across local machines, CI, staging, or production builds. Compare lockfiles, source URLs, package digests, tool versions, and registry configs. Identical package names/versions yielding differing digests require immediate investigation.

## 5. Namespaces and ownership of internal packages

Namespaces are a critical control layer separating organizational packages from public packages. Internal names should reflect ownership and follow governed allocation rules.

### 5.1. Using controlled namespaces

Depending on the ecosystem, use:

- Organization-owned scopes, e.g., `@acme/...`.
- Reverse-domain group IDs, e.g., `com.acme.platform`.
- Organization-domain namespaces/module paths.
- Dedicated private repositories or project namespaces.
- Centrally managed package prefixes.

Namespaces must bind to publishing permissions. Never allow every developer or CI job to publish packages inside another team's scope.

### 5.2. Claiming package names

For packages with easily claimed names, organizations can register corresponding names on public registries if permitted by policy and ecosystem. This reduces name-squatting risk, though it does not replace source mappings or private registry controls.

Do not publish placeholder packages solely to reserve names if doing so violates registry policies, confuses consumers, or creates support liabilities. Assign owners and processes to maintain reserved names.

### 5.3. Namespace retirement

When retiring an internal package:

1. Identify all active consumers and versions.
2. Verify the package has been replaced or has no remaining dependencies.
3. Remove references from manifests, lockfiles, and build configs.
4. Revoke publisher credentials.
5. Retain ownership or reservation per policy.
6. Update inventories and audit records.
7. Verify resolvers no longer query public sources for the old package.

Never abandon a sensitive package name without an explicit ownership decision.

## 6. Private registries and source mapping

Private registries must serve as the authoritative source for internal packages. Configurations must bind package names or namespaces to exact registries and define explicit behavior when registries are unreachable.

### 6.1. Source mapping

Source mapping specifies which packages come from which sources. For internal packages, enforce explicit mappings and fail closed when that source is unreachable, rather than silently pulling the same name from public registries.

A sound policy answers:

- Which package scopes are internal?
- Which registry is the sole authoritative source?
- Which public packages are permitted via proxies?
- Is there any fallback when private registries fail?
- Who can modify mappings?
- How are mappings validated in CI?
- Can user-level configurations override mappings?

### 6.2. Fail closed and availability

Failing closed means builds halt with clear errors if an internal dependency cannot resolve. Never fall back to public sources merely to keep builds green. Maintain availability via HA private registries, managed proxy caches, replication, and tested backups.

If fallback is required for public packages, clearly classify internal/public packages rather than applying a blanket fallback across all names.

### 6.3. Separating repositories by trust level

Separate:

- Hosted/internal repositories for organization-published packages.
- Proxy repositories for approved public registries.
- Virtual/group repositories giving consumers one unified endpoint with clear routing policies.
- Release repositories for verified artifacts.
- Quarantine repositories for packages under investigation.

A unified endpoint does not mean all upstreams share equal trust. Inspect internal routing and source policies inside the proxy.

## 7. Proxies, mirrors, and upstream configurations

Proxy repositories cache public packages to centralize control. If a proxy allows arbitrary upstreams or caching behavior, it weakens source boundaries.

Controls:

- Allowlist official upstream registries.
- Verify upstream TLS and hostnames.
- Prevent consumers from passing arbitrary registry URLs.
- Audit remote repository and mirror changes.
- Monitor new packages and cache misses.
- Restrict package namespaces permitted through the proxy.
- Enforce retention and cache refresh policies.
- Compare digests when artifacts are re-fetched.
- Quarantine packages with anomalous metadata or digests.
- Restrict proxy administrative privileges.

### 7.1. Proxies do not automatically solve dependency confusion

A proxy can aggregate multiple sources. If an internal package name is also permitted to resolve from public upstreams, the proxy can still return the wrong package. Map internal packages strictly to hosted repositories and public packages to proxy repositories.

### 7.2. Cache poisoning and cache keys

Caches must distinguish sources, package coordinates, versions, and integrity. Never share writable caches between untrusted jobs and release pipelines. Verify cache keys include lockfiles, platforms, tool versions, and required source policies.

## 8. Configuration by ecosystem

The examples below illustrate configuration approaches. Verify exact syntax, behavior, and features for your tool version. Never copy samples straight into production without testing via synthetic packages.

### 8.1. npm

In npm, scopes can map to specific registries in `.npmrc`. Example:

~~~ini
@acme:registry=https://packages.acme.example/npm/internal/
//packages.acme.example/npm/internal/:_authToken=$NPM_READ_TOKEN
always-auth=true
~~~

Dependencies under `@acme` use the registry configured for that scope. Unscoped public packages continue using the default registry per policy. Verify tokens hold read/publish rights strictly for intended namespaces, never commit real tokens, and ensure no other configs override scope mappings.

Do not merely change the global default registry and assume internal packages are safe. Inspect scopes, lockfile resolved URLs, and pipeline configs.

### 8.2. Python/pip

With pip, do not rely on `extra-index-url` as a private-index priority mechanism. pip can treat all configured indexes as candidate sources and select candidates by version/compatibility; an extra index is not an ordered trust fallback as many assume.

One approach is using a single internal index where a proxy is configured to serve approved public packages:

~~~ini
[global]
index-url = https://packages.acme.example/pypi/simple
disable-pip-version-check = true
~~~

When installing strictly from a vetted artifact set, use no-index mode alongside a managed wheel directory:

~~~bash
python -m pip install --no-index --find-links ./approved-wheels -r requirements.txt
~~~

Specific deployments must ensure private indexes enforce proper proxy/upstream policies without leaking credentials. Use hash checking where suitable, such as `require-hashes` with fully pinned requirements. Never add a second public index without understanding candidate selection.

### 8.3. NuGet

NuGet supports Package Source Mapping to bind package patterns to package sources. Illustrative example in `NuGet.Config`:

~~~xml
<configuration>
  <packageSources>
    <clear />
    <add key="internal" value="https://packages.acme.example/nuget/internal/v3/index.json" />
    <add key="public-proxy" value="https://packages.acme.example/nuget/public/v3/index.json" />
  </packageSources>
  <packageSourceMapping>
    <packageSource key="internal">
      <package pattern="Acme.*" />
    </packageSource>
    <packageSource key="public-proxy">
      <package pattern="Microsoft.*" />
      <package pattern="Newtonsoft.Json" />
      <package pattern="Serilog.*" />
    </packageSource>
  </packageSourceMapping>
</configuration>
~~~

Mappings must ensure internal patterns cannot match another public source. Never use a `*` wildcard on a public proxy if it lets internal packages match multiple sources; declare only approved public patterns and verify precedence/overlaps for your NuGet version. Use lockfiles and package signature verification per policy; prevent user-level configs from altering sources unexpectedly.

### 8.4. Maven

In Maven, dependencies are identified by coordinates such as `groupId:artifactId:version`. Use organization-domain group IDs and a repository manager routing internal groups to hosted repositories while external dependencies route through approved proxies.

Example dependency:

~~~xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>invoice-client</artifactId>
  <version>2.4.1</version>
</dependency>
~~~

Avoid generic group IDs like `internal` or `common` that risk colliding with public coordinates. Control `settings.xml`, mirrors, repository declarations, and effective POMs. When using repository managers, verify routing rules so internal groups cannot fetch from public proxies.

### 8.5. Gradle

Gradle supports repository content filters or `exclusiveContent` to bind groups/modules to specific repositories. Conceptual example:

~~~kotlin
repositories {
    exclusiveContent {
        forRepository {
            maven {
                name = "acmeInternal"
                url = uri("https://packages.acme.example/maven/internal")
            }
        }
        filter {
            includeGroupByRegex("com\\.acme(\\..*)?")
        }
    }

    maven {
        name = "approvedPublicProxy"
        url = uri("https://packages.acme.example/maven/public")
    }
}
~~~

Inspect repository declarations in settings/plugin management, project build files, init scripts, and the plugin portal. Plugin resolution and dependency resolution can use distinct repositories; protect both.

### 8.6. Go modules

Go module paths typically follow domain/repository paths. Setting `GOPRIVATE` designates private module paths so Go avoids sending certain lookups to public proxies or checksum databases by default.

Example:

~~~powershell
$env:GOPRIVATE = "git.acme.example/*"
$env:GONOSUMDB = "git.acme.example/*"
~~~

Evaluate `GONOPROXY`, `GOSUMDB`, and `GOPROXY` per policy. Never disable checksum verification globally merely to handle internal modules; specify exact private modules and appropriate integrity verification. Protect Git credentials and repository permissions.

### 8.7. Other ecosystems

Cargo, RubyGems, Composer, Swift Package Manager, CocoaPods, container registries, and other build systems each have their own source configurations. For each tool, verify:

- How sources are declared and ordered.
- Whether namespace/group mapping exists.
- Whether lockfiles store source URLs or checksums.
- Whether environment/CLI flags can override sources.
- Whether plugins/build dependencies use separate repositories.
- Whether fallback occurs when a source is unavailable.
- Whether caches retain artifacts from old sources.

Never apply the same configuration pattern blindly across multiple ecosystems.

## 9. Lockfiles, version pinning, and integrity

Lockfiles record resolved versions and metadata such as source URLs, checksums, or dependency graphs. However, lockfiles protect only what the package manager records and verifies.

### 9.1. Lockfile policy

- Commit lockfiles for applications and services per ecosystem.
- Use frozen/locked mode in CI.
- Review all changes to source URLs, versions, and checksums.
- Never auto-regenerate lockfiles in release jobs.
- Generate lockfiles using pinned tool versions.
- Verify lockfiles do not point to out-of-policy registries.
- Reconcile lockfiles against SBOMs and build records.

### 9.2. Integrity hashes

Hashes detect altered artifact bytes relative to recorded values. Use modern algorithms and verify during package install/download. Never compute a hash from an unverified artifact and treat it as proof of origin.

### 9.3. Why version pinning alone is insufficient

If a dependency is pinned to `1.2.3` without binding the source, the resolver or configuration may still fetch the package from an unintended registry. A lockfile regenerated after a malicious package was chosen will consistently record the wrong source.

Combine version pinning with source mapping, digests, signatures/provenance, and lockfile diff reviews.

## 10. Package publish rights and namespace governance

Dependency confusion drops sharply when only authorized principals can publish packages under internal namespaces.

Controls:

- Separate publish rights by namespace/team.
- Enable MFA or strong authentication for maintainers.
- Use dedicated service identities for CI publishers.
- Never use admin tokens to publish packages.
- Restrict package creation/transfer/deletion.
- Audit owner/maintainer changes.
- Protect package reservations and namespaces.
- Revoke privileges when personnel or services change.
- Require approvals for new packages with sensitive names.
- Prevent public forks or mirrors from holding publish rights to internal namespaces.

### 10.1. Package ownership registry

Maintain a catalog mapping package prefixes/scopes/groups to team owners and official registries. Pipelines can inspect new dependencies: if a name belongs to an internal namespace yet its source is not the declared registry, fail the build.

### 10.2. Never rely on secret names as a primary defense

Unpredictable package names reduce discoverability but do not replace access controls. Names leak via source maps, SBOMs, logs, binaries, or package metadata. Design namespaces and source policies as if package names were public knowledge.

## 11. Build runners and install-time execution

Many ecosystems let packages run scripts during installation, builds, or plugin resolution. When dependency confusion succeeds, malicious code can execute before application tests or scans finish.

### 11.1. Limiting job privileges

- Never grant production credentials during dependency resolution/installation.
- Use registry tokens with read-only permissions.
- Separate untrusted PR builds from release workflows.
- Use ephemeral runners and clean workspaces.
- Restrict filesystem permissions, container privileges, and host mounts.
- Limit egress to required registries/upstreams.
- Prevent runners from reaching metadata services or unnecessary control planes.
- Separate signing/publishing jobs from untrusted build jobs.
- Never store secrets in caches or artifact logs.

### 11.2. Install scripts and plugins

Review script hooks, lifecycle scripts, build plugins, compiler plugins, and native build steps. Where supported by the ecosystem, disable scripts and re-enable only for reviewed packages. However, legitimate packages may require build scripts to compile native bindings or generated code; apply policies per package and use case rather than disabling blindly without checking impact.

### 11.3. Sandboxing

Run dependency resolution and builds inside isolated runners/containers without production privileges. Restrict CPU, memory, filesystem, and networking. If private registry credentials are required, issue short-lived read-only tokens strictly for dependency download.

## 12. Caches and artifact reuse

Package caches can hold artifacts previously fetched from untrusted sources. Caches shared across projects or trust domains can spread malicious packages.

Ensure:

- Isolate caches by repository, project, and trust level.
- Bind cache keys to lockfiles, platforms, and tool versions.
- Never share writable caches between untrusted PRs and protected releases.
- Verify digests before consuming cached artifacts.
- Audit original fetch sources and cache timestamps.
- Purge/quarantine caches when package compromise is detected.
- Never treat cache hits as proof packages are safe.
- Manage retention and cache invalidation.

When package source mappings change, determine whether stale caches could continue serving packages from prior sources. Clean uncached test builds verify actual sources.

## 13. Dependency confusion in containers and build plugins

Dependency confusion is not limited to runtime packages. These components can also resolve from wrong sources:

- Base images and image tags.
- Build plugins and compiler extensions.
- CI actions and reusable workflows.
- Helm charts and operators.
- Terraform providers/modules.
- Browser extensions or IDE plugins.
- Code generators and schema compilers.
- Test fixtures, internal CLIs, and developer tools.
- Models, tokenizers, and runtime plugins.

Each system has distinct namespace/source mechanisms. Pin digests or versions, enforce source allowlists, verify signatures/provenance, and govern publishers.

### 13.1. Container images

Pin images by digest instead of mutable tags. Use registry mirrors/allowlists and verify image sources. For internal images, protect namespaces and block pull fallbacks from identically named public registries.

### 13.2. CI actions and plugins

Pin actions by commit SHA or release digest where supported by the platform. Inspect owners, permissions, workflow token scopes, and executed scripts. Never assume marketplace action names are unique or official.

## 14. Detection and telemetry

Detect not only installed malicious packages, but also events where resolvers begin choosing alternative sources.

Monitor:

- New package names or versions from public sources.
- Internal packages fetched from public registries.
- Source URL changes in lockfiles.
- Package coordinates/versions with digests differing from baselines.
- Resolver requests to non-allowlisted domains.
- Registry config, mirror, and proxy changes.
- Package maintainer/publisher changes.
- Token issuances, permission expansions, and publish events.
- New or anomalously modified install scripts.
- Anomalous build runner egress and processes.
- Dependency graph changes in pull requests.
- Cache hits from unknown sources.

### 14.1. Audits and metrics

| Event/metric | Meaning |
|---|---|
| Internal package resolved from public source | Indicator of dependency confusion |
| New package source in lockfile | Source drift |
| Coordinate/version digest mismatch | Artifact substitution |
| Unapproved registry request | Resolver/config misconfiguration |
| New publisher or maintainer | Namespace takeover risk |
| Package install script change | Runtime/build execution risk |
| Dependency added without owner | Inventory gap |
| Unknown cache source | Cache provenance gap |
| Build egress to unknown host | Potential exfiltration |
| Package published outside CI identity | Publisher policy violation |

Never write tokens, raw credentials, or sensitive data into logs. Record package coordinates, source identifiers, digests, build IDs, principals, and timestamps.

### 14.2. Source baselines

For internal packages, maintain baselines covering package name, registry, namespace, owner, version policy, and expected digests/provenance. Compare every build against the baseline. Repository migrations must have change records and approvals.

## 15. CI policy gates and pull request reviews

CI can validate dependency sources before packages are built or published.

Policy gates should:

- Classify internal/public/vendor packages.
- Verify internal packages resolve solely from designated registries.
- Block sources outside allowlists.
- Compare lockfile diffs and resolved dependency graphs.
- Require owners for new internal packages.
- Verify versions, digests, and integrity.
- Verify signatures/provenance when available.
- Detect dependencies added from direct URLs or unpinned git refs.
- Block unapproved registry config changes.
- Record results and evidence in build records.

### 15.1. Pull request reviews

Reviews must cover manifests, lockfiles, registry configs, and pipeline changes. A PR adding one package might simultaneously alter `.npmrc`, `pip.conf`, Maven settings, `NuGet.Config`, Gradle repositories, or environment variables. Review source mappings as security-sensitive changes.

### 15.2. Dependency update bots

Dependency bots should follow identical source policies and lack publish/admin rights. Bot PRs must display versions, sources, checksums, changelogs, and advisories. Never auto-merge new internal packages or source mapping changes solely based on bot status.

## 16. Controlling upstreams and public registries

Organizations may permit public dependencies through centralized proxies or mirrors. Ensure public packages cannot impersonate internal packages.

- Allowlist only vetted public registries and namespaces.
- Block direct CI Internet access unless necessary.
- Proxy public packages through an audited repository manager.
- Maintain mappings of internal packages to hosted repositories.
- Block public upstreams for internal namespaces.
- Validate redirects, DNS, and TLS.
- Audit remote repository configurations.
- Monitor new packages and maintainer changes.
- Enforce policies for yanked, deprecated, or compromised packages.

If a private registry uses a virtual repository combining hosted and proxy repos, verify routing rules and conflict resolution. Never assume hosted packages always beat proxies without testing your exact product version.

## 17. Responding when dependency confusion is detected

When an internal package resolves from a public source or an artifact has the wrong digest, treat it as a supply chain incident requiring investigation.

### 17.1. Containment

1. Halt pipelines or releases consuming the suspected package.
2. Block affected sources or packages/versions per policy.
3. Quarantine the package in internal registries/caches.
4. Revoke tokens or credentials that could have been read.
5. Isolate runners and preserve evidence prior to workspace cleanup.
6. Block promotion/deployment of affected artifacts.
7. Never delete packages/logs before preserving evidence.

### 17.2. Scope and impact analysis

- Identify package coordinates, version, source URL, and digest.
- Locate build ID, pipeline, runner, and resolution timestamp.
- Determine whether scripts/plugins executed.
- Inspect credentials and environments accessible to the job.
- Locate artifacts/container images produced by the build.
- Use SBOMs and deployment inventories to locate downstream consumers.
- Inspect caches, mirrors, and replicas.
- Determine whether the package was used on developer workstations or other release branches.

### 17.3. Recovery

- Fix source mappings and registry policies.
- Purge or invalidate affected caches per procedure.
- Generate clean lockfiles from verified sources.
- Rebuild on clean runners lacking unnecessary credentials.
- Verify digests, signatures, provenance, and SBOMs.
- Rotate credentials if exposure risk exists.
- Redeploy clean artifacts and verify runtime.
- Update inventories, incident records, and detection rules.

### 17.4. Evidence

Retain package coordinates, sources, digests, timestamps, principals, build IDs, logs, and network evidence per incident policy. Do not attach secrets or sensitive payloads to reports.

## 18. Example: protecting internal packages in CI

An organization has internal package `@acme/payments-core` published to a private registry. CI also needs public packages like `react` and `date-fns`.

The objective is ensuring `@acme/*` resolves solely from the internal registry while public packages route through a managed proxy.

Example `.npmrc`:

~~~ini
@acme:registry=https://packages.acme.example/npm/internal/
//packages.acme.example/npm/internal/:_authToken=$NPM_READ_TOKEN
registry=https://packages.acme.example/npm/public-proxy/
always-auth=true
~~~

This configuration illustrates scope mapping and a public proxy endpoint. Verify lockfiles, npm versions, token scopes, proxy routing, and ensure no user/project configs override it. Tokens in CI need only read access; publisher tokens appear strictly in separate publish jobs.

Workflow:

1. Developer adds the dependency and commits manifest/lockfile.
2. CI uses a pinned npm version and policy-controlled `.npmrc`.
3. CI verifies `@acme/*` resolves from the internal registry.
4. Public dependencies resolve through the approved public proxy.
5. CI validates lockfile diffs, package integrity, and the dependency graph.
6. Install/build runs in ephemeral runners without production secrets.
7. Scanners inspect packages and the dependency tree.
8. Build provenance records package sources, versions, digests, and builder identity.
9. Artifacts are signed and promoted per release policy.
10. Audits log source resolution and publisher/consumer identities.

If the internal registry is unavailable, the pipeline must fail when unable to resolve `@acme/*`. Never fall back to public registries to keep the build moving.

## 19. Example: validating source mapping in a pipeline

A policy inspecting the dependency graph may require:

| Package type | Allowed source | On wrong source |
|---|---|---|
| `@acme/*` | Internal hosted registry | Fail build |
| `com.acme.*` | Internal Maven repository | Fail build |
| `git.acme.example/*` | Verified internal Git host | Fail build |
| Public approved package | Approved proxy/mirror | Fail or require exception |
| Unknown package | Missing owner/source | Require review |

The pipeline must use resolver metadata or parsed lockfiles to verify actual sources. Simple regexes over manifests are insufficient because transitive dependencies may come from other sources.

Illustrative pseudocode:

~~~text
for each resolved_dependency:
    policy = source_policy.lookup(dependency.coordinate)

    if policy is missing:
        fail("Dependency has no approved owner/source")

    if resolved_dependency.source not in policy.allowed_sources:
        fail("Dependency resolved from an unapproved source")

    if policy.classification == "internal":
        require(resolved_dependency.source == policy.authoritative_registry)

    verify_integrity(resolved_dependency)
    record_dependency_evidence(resolved_dependency)
~~~

This is reference logic, not a complete production script. Use official package manager parsers/metadata and handle aliases, platform variants, source redirects, and exact lockfile formats.

## 20. Testing dependency confusion within approved scope

Testing uses synthetic packages, test registries, test namespaces, and granted pipelines only. Never publish fake packages to public registries, attempt to claim third-party package names, or alter production packages.

### 20.1. Inventory and source mapping

- List internal packages and authoritative registries.
- Identify package names/scopes/coordinates vulnerable to public collisions.
- Inspect manifests, lockfiles, and source configs.
- Verify internal namespace mappings.
- Verify public proxies do not serve internal packages out of policy.
- Compare local, CI, and release resolver configurations.

### 20.2. Resolver behavior

In test registries, create synthetic packages with identical names across two sources using distinct versions and recognizable digests. Verify:

- Resolver selects the proper source per policy.
- Internal packages do not fall back to public sources.
- When private registries fail, pipelines fail closed.
- Lockfiles cannot be overridden by other source configs.
- Clean uncached builds still resolve accurately.
- Tool version changes do not shift source selection unexpectedly.

Never use packages containing malicious executable code. Benign metadata and artifact markers suffice to observe source selection.

### 20.3. Lockfiles and integrity

- Verify lockfiles record accurate sources/digests per ecosystem.
- Test source changes are caught by policy gates.
- Artifact bytes mismatching checksums are rejected.
- Frozen/locked installs do not alter dependencies dynamically.
- Cached artifacts match recorded digests.
- SBOMs reflect accurate package versions/sources.

### 20.4. CI isolation

- Build jobs hold no production secrets.
- Registry read tokens hold only required rights.
- Untrusted PRs cannot read release caches.
- Egress reaches only permitted registries/upstreams.
- Install scripts run in isolated runners.
- Build logs expose no tokens.
- Publisher tokens exist only in protected publish jobs.

### 20.5. Detection and response

- Internal packages resolving from public sources trigger alerts.
- Registry config changes are audited.
- Package maintainer/publisher changes are logged.
- Digest mismatches are detected.
- Quarantine prevents consumers from pulling suspected packages.
- Incident workflows identify builds and downstream consumers.

### 20.6. Stop conditions

Halt testing if resolvers hit out-of-scope registries or namespaces, test packages enter production pipelines, credentials leak, or actions impact active builds/releases. Record test package ID, source, digest, resolver version, build ID, and timestamp; never record credentials. Report to contacts per the Rules of Engagement.

## 21. Common mistakes

**Assuming a private registry alone is enough.** Registries may proxy public packages or clients may configure multiple sources. Source mappings and upstream policies are needed.

**Assuming private sources always take priority.** Resolver semantics vary. Verify your exact package manager version and actual source logs.

**Using `extra-index-url` as a safe fallback for pip.** pip does not guarantee lower priority for supplemental indexes. Use a single internal index with proxy policies or appropriate source controls.

**Only pinning versions.** Version pins do not bind sources or bytes across all ecosystems. Combine source mappings and integrity.

**Trusting lockfiles without review.** Lockfiles can record packages from wrong sources. Inspect source URLs, digests, and how lockfiles are generated.

**Leaving internal package names unmanaged.** Names can be registered on public registries. Maintain namespace ownership and reservations.

**Falling back to public registries when private registries fail.** This turns outages into dependency confusion opportunities. Use HA/proxies/caches and fail closed for internal packages.

**Sharing one registry config style across ecosystems.** Each package manager has unique semantics. Verify and test source mappings per tool.

**Failing to inspect transitive dependencies.** Malicious packages can be pulled indirectly. Analyze resolved dependency graphs and SBOMs.

**Building with production secrets.** Install hooks can steal credentials. Separate builds from signing/publishing and use read-only tokens.

**Sharing caches between untrusted PRs and releases.** Caches can be poisoned or leak private artifacts. Isolate caches by trust domain and verify digests.

**Trusting internal packages because names belong to the organization.** Namespaces do not prove artifacts came from the right pipeline. Verify publishers, digests, and provenance.

**Failing to monitor maintainer and source changes.** Packages can be hijacked or resolve from new sources. Audit ownership and dependency source drift.

**Detecting only post-deployment.** Malware can execute during install/build. Place policy gates prior to executing dependencies and constrain runners.

## 22. Dependency confusion review workflow

A review cycle can follow this sequence:

1. List ecosystems, package managers, registries, proxies, and mirrors in use.
2. Collect manifests, lockfiles, resolved dependency graphs, and SBOMs.
3. Classify internal, public, vendor, and generated packages.
4. Record namespaces, owners, publishers, authoritative registries, and consumers.
5. Identify package names/coordinates at risk of collision or unclaimed on public sources.
6. Review source mappings, repository ordering, fallbacks, and proxy routing per tool.
7. Inspect lockfile sources, versions, digests, and frozen install behavior.
8. Review tokens, publisher rights, maintainer MFA, and namespace ownership.
9. Inspect CI runners, install scripts, cache isolation, and egress restrictions.
10. Test resolvers using benign marker packages in test registries.
11. Verify alerting, quarantine, revocation, and rebuild procedures.
12. Record findings, evidence, owners, priorities, and remediation deadlines.
13. Update the inventory whenever packages, sources, namespaces, resolvers, or registry policies change.

Every internal dependency needs package coordinates, owner, authoritative registry, publisher identity, version policy, integrity evidence, and consumers. Every build must record resolver/tool versions, source configurations, resolved dependency graphs, and digests. When linked with SBOMs and build provenance, organizations can spot packages resolving from wrong sources before code enters released artifacts.

## Conclusion

Dependency confusion exploits ambiguity in package sources during dependency resolution. Attackers publish identically named packages to public registries to make builds download the wrong package, leading to code execution in CI or applications. Defense requires identifying internal packages and owned namespaces; mapping packages to authoritative registries; restricting upstreams and fallbacks; verifying lockfiles, sources, and integrity; separating builds from secrets; isolating caches and runners; and monitoring source drift, publisher changes, and digest mismatches. Configurations must be verified against the exact semantics of each package manager. When source selection becomes an auditable, testable policy, organizations can prevent internal dependencies from being silently substituted via public registries.
