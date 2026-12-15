# Build tool

A build tool is a tool or automated system that transforms source code, dependencies, configurations, and assets into executable or distributable artifacts. Examples include compilers, linkers, package managers, build systems, task runners, bundlers, container builders, and tools such as Maven, Gradle, npm, pnpm, Yarn, Bazel, Make, CMake, MSBuild, webpack, Vite, and Docker BuildKit. A build typically executes many pieces of code: plugins, lifecycle hooks, compiler extensions, generators, scripts in the repository, and dependencies downloaded from registries.

In supply-chain attack surface management, a build tool is a high-privilege execution boundary. It reads source code, accesses dependencies, uses CI credentials, connects to registries, signs artifacts, and sometimes holds permissions to publish or deploy. If a tool, plugin, wrapper, dependency, or build configuration is altered, an attacker can inject code into artifacts, steal secrets on the runner, falsify provenance, or distribute malicious builds through a seemingly legitimate process.

The goal is to inventory the build toolchain and its extension components; verify sources and versions; isolate builds; restrict identities, secrets, and networks; protect dependency resolution, caches, and artifacts; generate verifiable build evidence; and monitor all changes. The inventory needs to link tool/version, wrapper, plugin, compiler, registry, runner image, repository, build identity, secret scope, cache, artifact, and owner.

## 1. What is a build tool?

A build tool orchestrates the steps needed to turn source code into a product. Depending on the ecosystem, a build may include dependency resolution, code generation, compilation, transpilation, bundling, testing, packaging, image construction, signing, and publishing.

Common categories:

- **Compilers and toolchains:** compilers, linkers, assemblers, JDK, .NET SDK, Rust toolchain, Go toolchain, and platform SDKs.
- **Build systems:** Maven, Gradle, Bazel, Make, CMake, MSBuild, and dependency/task description systems.
- **Package managers:** npm, pnpm, Yarn, pip, Poetry, uv, NuGet, Cargo, Composer, and dependency resolution tools.
- **Bundlers/task runners:** webpack, Vite, Rollup, esbuild, Gulp, and frontend packaging tools.
- **Container builders:** Docker BuildKit, Buildah, Kaniko, and image creation tools.
- **Code generators:** protobuf compilers, OpenAPI generators, ORM generators, and code generation tools.
- **Build extensions:** plugins, compiler plugins, Gradle/Maven extensions, npm lifecycle scripts, and custom tasks.

Build tools can run on developer laptops, self-hosted runners, hosted CI runners, containers, VMs, or build farms. Both the executed binary and the environment and configuration causing that binary to execute must be identified.

## 2. Where do build tools sit in the supply-chain attack surface?

Build tools connect the source repository with dependency registries, CI identities, artifact stores, and the release process:

| Component | Role | Risks to consider |
|---|---|---|
| Build executable | Compiler, package manager, task runner | Counterfeit binaries, outdated versions |
| Wrapper/bootstrap | Downloads or selects tool version | Download tampering, altered URLs |
| Build definition | Makefile, pom.xml, build.gradle, package scripts | Malicious build logic |
| Plugin/extension | Extends lifecycle or compiler | Arbitrary code execution |
| Dependency resolver | Downloads packages and transitive dependencies | Dependency confusion, malicious packages |
| Registry/mirror | Distributes packages and toolchains | Registry compromise, namespace takeover |
| Build runner | Executes jobs | Runner persistence, cross-job leakage |
| Cache | Reuses dependencies or outputs | Cache poisoning, cross-tenant contamination |
| Credential provider | Issues tokens, keys, and certificates | Secret theft, overprivilege |
| Artifact publisher | Uploads packages/images/binaries | Unauthorized publishing |
| Signing service | Signs artifacts and provenance | Key misuse, false attestation |
| Build log | Records commands, outputs, and metadata | Secret leakage, source disclosure |

A dependency downloaded during build can run scripts before the application ever starts. A build plugin can execute with runner privileges. Therefore, the build phase must be treated as an environment running code that is not fully trusted.

## 3. Build lifecycle and code execution points

Build definitions typically describe a task graph or lifecycle. Each task can read files, spawn processes, call the network, write outputs, or alter state. Risk increases when builds automatically execute code taken from pull requests or unverified dependencies.

Review:

- Which steps download toolchains or dependencies?
- Which steps execute scripts from the repository?
- Which plugins run before, during, or after compilation?
- Does the package manager have lifecycle hooks such as `install`, `prepare`, or `postinstall`?
- Do code generators execute external binaries?
- Do tests start services or access credentials?
- Which tasks can publish artifacts or alter releases?
- Can the build invoke arbitrary shell commands or access the filesystem at will?

Map out the task graph and bind identity/network scopes to each stage where supported by the system. Do not assume a step named "compile" only performs compilation; plugins and build scripts can perform arbitrary actions.

## 4. Build definitions and build scripts

A build definition is code capable of controlling the build process. Examples include `Makefile`, `build.gradle`, `settings.gradle`, `pom.xml`, `package.json` scripts, `CMakeLists.txt`, `Dockerfile`, Bazel `BUILD`/`WORKSPACE`, and pipeline YAML.

Controls:

- Keep build definitions under version control and review them like source code.
- Protect branches, use `CODEOWNERS`, or enforce approvals for sensitive build files.
- Review changes to wrappers, plugins, registry URLs, publish targets, and signing steps.
- Never run shell commands constructed from untrusted input.
- Restrict dynamic downloads, `eval`, script interpreters, and dynamically generated tasks.
- Separate build/test from publish/sign/deploy.
- Record commands, tool versions, and source commits for each build.
- Inspect build file changes alongside dependency changes.

A pull request that modifies only configuration files can change what code runs and which credentials are used. Apply the same level of control as source changes with security impact.

## 5. Toolchain integrity and version pinning

Build outputs depend on compilers, linkers, SDKs, runtimes, and operating systems. If a toolchain changes silently, the same source code can produce different artifacts or builds with injected code.

Principles:

- Pin toolchain and build tool versions in projects or build images.
- Use checksums or signatures to verify downloaded binaries.
- Prefer official distribution sources or managed internal mirrors.
- Use immutable versions/digests instead of floating tags like `latest`.
- Record the actual version used in build metadata.
- Track support lifecycles, security advisories, and patches.
- Restrict uncontrolled global tool installations on runners.
- Rebuild runner images from verified sources rather than maintaining long-lived manual edits.

Pinning versions provides consistency but does not prove a version is safe. Perform controlled updates when vulnerabilities arise and document reasons for exceptions.

## 6. Wrappers and bootstrap mechanisms

Some ecosystems use wrappers to select build tool versions and download binaries if missing on the machine. Wrappers standardize environments but are also privileged bootstrap points.

Review:

- Are wrapper scripts or executables located in the repository?
- Are the wrapper version and distribution URL pinned?
- Are distribution checksums/signatures verified?
- Can URLs be changed to mirrors outside the organization?
- Does the wrapper download files over HTTP or skip TLS verification?
- Who can modify wrapper properties or bootstrap configurations?
- Can the wrapper self-upgrade or download unpinned versions?

With Gradle Wrapper, Maven Wrapper, or similar tools, manage both the wrapper binary/script and the distribution configuration file. Do not merely pin the version in the configuration file while ignoring the integrity of the wrapper that executes beforehand.

## 7. Plugins, extensions, and build-time code execution

Plugins typically hold privileges equivalent to the build process: reading source, environment variables, filesystems, networks, and credentials available to the runner. A malicious or hijacked plugin can steal secrets or alter artifacts without needing to exploit the runtime application.

Controls:

- Maintain an allowlist of approved plugins and extensions.
- Pin plugin versions and registry sources.
- Inspect publishers, maintainers, release history, and security advisories.
- Review plugin permissions and behavior; avoid unnecessary extensions.
- Never download plugins from arbitrary URLs during builds.
- Test new plugins in an isolated environment without production secrets.
- Inventory plugins by project and build environment.
- Remove plugins when they no longer have an owner or are unsupported.

Do not treat official plugins as unconditionally safe. Maintainer accounts, plugin release pipelines, or plugin dependencies can all be compromised.

## 8. Dependency resolution and transitive dependencies

Build tools typically download direct and transitive dependencies. A clearly declared package can pull in many other packages, each with its own maintainer, registry, version, and scripts.

Review:

- Where are dependencies directly declared?
- Are transitive dependencies locked and reviewed?
- Does the resolver use a lockfile or only version ranges?
- Are there dependencies from Git URLs, archive URLs, or local paths?
- Which registry takes precedence when the same package name exists in multiple sources?
- Are there unowned or archived dependencies?
- Are unnecessary packages being pulled into the build?
- Are licenses, CVEs, malware, and provenance checked?

Use lockfiles and inspect lockfile changes during code review. Lockfiles fix the graph but do not prove packages are trustworthy; combine them with source verification, integrity hashes, vulnerability scanning, and policies.

## 9. Registries, mirrors, and namespace policies

Package registries distribute code and build tools. Registries can be public services, private repositories, or internal mirrors. Resolver configuration determines where packages are fetched from.

Mitigations:

- Prefer internal registries or policy-enforced proxies for production dependencies.
- Use dedicated namespaces/scopes for internal packages.
- Configure explicit sources per package group instead of ambiguous fallbacks.
- Prevent internal packages from unintentionally resolving from public registries.
- Authenticate TLS and verify registry certificates.
- Protect publish, delete, and ownership transfer permissions.
- Restrict who can alter registry URLs or repository priorities.
- Log download/publish audits and repository configuration changes.

Never configure multiple registries without clearly defining precedence. An internal dependency can be substituted if the resolver picks a same-named package from an unintended source.

## 10. Lockfiles, integrity hashes, and reproducibility

Lockfiles record versions and usually integrity metadata for the dependency graph. Reproducible builds help identify whether changes originate from source, dependencies, or the environment.

Practices:

- Commit lockfiles for applications and supporting tools.
- Review lockfile diffs when adding or updating dependencies.
- Use integrity hashes/signatures supported by the resolver.
- Avoid uncontrolled version ranges for critical dependencies.
- Use immutable artifact versions and digests.
- Normalize locales, timezones, environments, and build timestamps if reproducibility is required.
- Record toolchains, source commits, and dependency graphs.
- Compare artifact digests when performing appropriate independent rebuilds.

Reproducible builds do not inherently prove source code is safe; they help verify consistency and detect unexpected alterations.

## 11. Package lifecycle scripts and install hooks

Some package managers execute scripts during installation, preparation, build, or publishing. Scripts can run prior to tests and within the same process context that has permission to read runner environment variables.

Controls:

- Identify which packages have lifecycle hooks and which hooks are genuinely required.
- Disable or restrict install scripts per policy where supported by the ecosystem.
- Use safe install modes for untrusted pull requests.
- Do not provide production secrets during dependency installation.
- Review script changes and new packages.
- Restrict network/file access for the installation process.
- Record package script execution in build logs without exposing secrets.
- Run dependency installations inside a dedicated sandbox.

Do not assume a package install command merely downloads files. In many ecosystems, packages can execute code during installation or build preparation.

## 12. Build runners and execution environments

Runners execute builds and often have access to source code, caches, artifacts, registries, and credentials. Shared runners can introduce leakage risks across jobs or repositories.

Review:

- Is the runner hosted, self-hosted, ephemeral, or persistent?
- Can different jobs run under the same host/user?
- Are workspaces, processes, containers, and temporary directories cleaned up?
- Is there access to the Docker socket, host filesystem, or metadata service?
- Does the runner have access to production networks?
- Who has permission to register runners or assign runners to repositories/projects?
- Are runner images patched and versioned?
- Is there a mechanism to destroy runners after a job or after processing untrusted code?

Prefer ephemeral runners for builds involving untrusted source/dependencies. Separate runners by trust level and environment; never use runners holding production secrets for pull requests from forks.

## 13. Isolation, sandboxing, and privileges

Builds need to execute compilers and scripts, yet do not necessarily need host administrative privileges. Isolation reduces impact if a dependency or build step is compromised.

Controls:

- Run as an unprivileged user.
- Use container/VM sandboxes or build services with per-job isolation.
- Do not mount the host root, credential sockets, or container runtime sockets unless necessary.
- Restrict Linux capabilities, seccomp, AppArmor/SELinux, or equivalent mechanisms.
- Use dedicated filesystem workspaces and clean up after builds.
- Enforce CPU, memory, disk, process, and execution-time limits.
- Separate builds for forks/untrusted branches from release builds.
- Restrict access to runner metadata and control APIs.

A container is not automatically a strong enough sandbox. Examine kernel sharing, privileged mode, `hostPath`, namespaces, runtime sockets, and node privileges.

## 14. CI identities and build job permissions

Build jobs can receive tokens from the CI platform, cloud workload identity, repositories, registries, or signing services. Token permissions determine the blast radius if a build script is compromised.

Principles:

- Use separate identities per repository, project, workflow, and environment.
- Prefer short-lived/federated credentials over long-lived tokens.
- Grant read-only source/dependency access for standard builds.
- Separate build, publish, sign, and deploy identities.
- Do not grant organization admin rights to runners.
- Restrict token permissions in workflow/job declarations.
- Limit lifetime and audience of OIDC tokens.
- Do not share credentials between pull requests and release jobs.
- Revoke unused identities and audit role assumptions.

A job that only downloads dependencies does not need package publish permissions. A pull request build job should not receive cloud credentials with production deploy privileges.

## 15. Secret exposure in builds

The build process can leak secrets via environment variables, command lines, debug logs, crash dumps, artifacts, caches, or test reports.

Mitigations:

- Do not supply secrets if a build step does not require them.
- Provide secrets only at specific steps after code is trusted and approved.
- Mask logs, but do not rely on masking as the sole defense.
- Do not pass secrets in compiler arguments or URLs.
- Restrict environment dumps, shell tracing, and verbose debugging.
- Use secret managers or workload identities.
- Keep signing keys off runners; prefer remote signing services.
- Do not cache files containing credentials.
- Rotate/revoke immediately if secrets may have been read by an untrusted build.

Masking can fail when secrets are encoded, split, transformed, or written to files. The best approach is keeping secrets out of environments that do not need them.

## 16. Pull requests, forks, and untrusted contributions

Automated builds on pull requests catch bugs early but can execute contributor-controlled code. Build scripts, tests, dependency hooks, and compiler plugins can all read tokens granted to the job.

Design:

- Classify triggers: internal branch, trusted contributor, external fork, and release.
- Never grant write tokens, deploy credentials, or signing keys to fork builds.
- Run untrusted tests in ephemeral runners with narrow network scope.
- Separate workflows with publish permissions from PR validation workflows.
- Require approval before running jobs needing secrets on untrusted code.
- Do not use artifacts from untrusted builds as release artifacts without inspection.
- Restrict comment/status update permissions to prevent token abuse.
- Review changes to workflows, build scripts, and dependency manifests.

Do not assume the pull request author is the sole party controlling code; packages or submodules downloaded during the build can also alter behavior.

## 17. Cache poisoning and cache isolation

Build caches accelerate pipelines by reusing dependencies, compiler outputs, or layers. If a cache key omits critical inputs or a cache is shared across a wrong trust boundary, an attacker can cause another build to consume modified outputs.

Review:

- Do cache keys include toolchains, dependency lockfiles, source, and build configurations?
- Is the cache shared across forks, branches, tenants, or projects?
- Who can write to the cache and who can read from it?
- Do cached artifacts have integrity metadata?
- Are credentials, tokens, or private source stored in the cache?
- Does the cache have retention and invalidation policies?
- Can caches from untrusted jobs be restored into release jobs?

Isolate caches by trust level and repository; never allow untrusted builds to write to caches consumed by release builds. When poisoning is detected, purge affected caches and rebuild from verified sources.

## 18. Artifact integrity and output handling

Artifacts are the results that downstream systems will execute or distribute. Builds can produce binaries, packages, container images, installers, archives, static bundles, or generated source.

Controls:

- Record digests for all artifacts.
- Store artifacts in registries/stores with access control and appropriate immutable retention.
- Separate upload, overwrite, delete, and promote permissions.
- Prevent untrusted builds from publishing to production namespaces.
- Inspect archive contents, file paths, and symlinks before extraction.
- Scan for malware/vulnerabilities and inspect metadata.
- Link artifacts to source commits, toolchains, and dependency graphs.
- Do not reuse artifacts from other builds if provenance does not match.
- Promote the exact verified artifact rather than rebuilding uncontrollably per environment.

Artifacts can be substituted after a successful build. Protecting registries, tag immutability, digest pinning, and promotion permissions are part of build integrity.

## 19. Provenance, attestations, and build evidence

Provenance describes which source, dependencies, builder, and parameters produced an artifact. An attestation is structured, signed or authenticated evidence that downstream verifiers can inspect.

Information to bind to artifacts:

- Source repository and commit digest.
- Build definition/workflow revision.
- Builder identity and runner image/version.
- Toolchain and build tool versions.
- Dependency lockfile or dependency graph digest.
- Build parameters and publicly disclosable environment details.
- Artifact digest and creation timestamp.
- Test, scan, and policy results.
- Signing identity and attestation reference.

Apply SLSA provenance or equivalent standards where appropriate. Check attestations from trusted builder identities and verify the subject digest matches the promoted artifact. A provenance file alone is insufficient if an attacker can forge or replace both the artifact and the evidence.

## 20. Artifact signing and key management

Signatures verify an artifact was signed by a trusted identity and its contents have not changed since signing. However, signatures do not prove code is vulnerability-free; they prove signing origin and integrity per the trust model.

Principles:

- Use separate signing identities per release and environment.
- Prefer KMS/HSM or remote signing services so private keys never reside on runners.
- Restrict who can request signing and which artifacts are signed.
- Sign only after build/test/policy gates pass.
- Sign artifact digests and appropriate provenance.
- Maintain key rotation, revocation, and trust root management.
- Verify signatures during promote/deploy/install steps.
- Audit signing requests, signer identities, and artifact digests.

Do not grant long-lived private signing keys to all build jobs. If an untrusted build script can read a key, an attacker can produce malicious artifacts bearing valid signatures.

## 21. Build reproducibility and hermetic builds

Hermetic builds strive to restrict build inputs to declared dependencies and a deterministic environment. Reproducible builds aim for identical inputs to yield comparable or identical outputs.

Benefits:

- Reduces reliance on runner machine state.
- Limits ad-hoc downloads during builds.
- Simplifies tracing changes between two artifacts.
- Supports independent rebuilds and output verification.
- Reduces impact from silently altered dependencies or toolchains.

Practices:

- Declare dependencies and toolchains completely.
- Use verified mirrors/artifacts.
- Pin versions and digests.
- Restrict network access during compilation if possible.
- Normalize timestamps, locales, and build paths where appropriate.
- Record input manifests and build environments.
- Compare digests or normalized outputs from independent builds.

Not every project achieves bit-for-bit reproducibility immediately. Document non-deterministic factors and improve iteratively; do not claim reproducibility without verification.

## 22. Network egress and dependency downloads

Build runners typically need to download packages, toolchains, and call internal services. Overly broad network access allows dependencies or build scripts to exfiltrate source, secrets, and artifacts.

Review:

- Which registries and hosts require access?
- Does the runner have unrestricted outbound Internet access?
- Can it access metadata services, internal admin APIs, or production databases?
- Can dependencies download binaries from package-controlled URLs?
- Are proxies, DNS, and certificate trust managed?
- Do egress logs capture unusual destinations?
- Can builds publish to registries outside the organization?

Prefer allowlisting required registries, mirrors, and endpoints; use egress proxies/firewalls; block unnecessary metadata and management networks. Prevent build steps from accessing the entire internal network arbitrarily.

## 23. Compilers, code generators, and toolchain extensions

Compiler plugins, annotation processors, macros, code generators, and transpilers can execute logic during builds. Generated code is often treated as trusted source even though it may originate from external schemas or plugins.

Controls:

- Pin and review compiler plugins/annotation processors.
- Verify generator versions and schema sources.
- Review generated diffs when generators or schemas change.
- Never run generators from unverified binaries.
- Restrict filesystem/network privileges of generators.
- Prevent input schemas from controlling arbitrary paths or commands.
- Scan generated code like regular source code.
- Record provenance of generators and input schemas.

Do not skip reviewing generated code merely because it was created automatically. A compromised generator can inject backdoors into every downstream build.

## 24. Container builds and Dockerfiles

Container builds introduce additional layers such as base images, build stages, build arguments, secret mounts, layer caches, and registries. Dockerfiles can execute shell commands and download dependencies.

Review:

- Are base image sources, versions, and digests pinned?
- Do build stages contain compilers, package managers, or secrets?
- Are secrets written into image layers or build history?
- Do build arguments inadvertently contain tokens?
- Does the Dockerfile download scripts via `curl`/`wget` without verification?
- Does the build context include `.git`, secret files, or unnecessary artifacts?
- Do multi-stage builds strip compilers/caches/credentials from the final image?
- Are BuildKit secret mounts or equivalent mechanisms used properly?
- Are images scanned, signed, and bound with provenance?

`.dockerignore` files reduce the build context but do not replace secret management. Never use `ARG` or `ENV` to store long-lived secrets; inspect layers/history and build logs.

## 25. Build artifact repositories and package publishing

Package publishing can turn one build into a distribution source for many consumers. Publishing rights and namespace ownership therefore carry broad impact.

Controls:

- Separate internal and public package namespaces.
- Restrict publish permissions per package/project.
- Use protected release workflows and approvals.
- Disallow untrusted pull requests from publishing packages.
- Enable immutable versions or overwrite protection where supported by the platform.
- Verify package metadata, signatures, digests, and provenance.
- Protect publish tokens and separate them from dependency install tokens.
- Maintain processes to yank/quarantine malicious packages and notify consumers.
- Monitor owners, maintainers, and package transfers.

Do not use the same token for reading dependencies and publishing packages. A leaked read-only token has a different impact from a token capable of overwriting releases.

## 26. Build logs, test reports, and temporary files

Build outputs often contain commands, environments, compiler paths, source paths, dependency URLs, test data, and exceptions. Logs can expose secrets or internal structures.

Principles:

- Do not dump environments or shell traces containing secrets.
- Mask tokens and connection strings; avoid passing secrets on the command line.
- Restrict read access to logs and test reports.
- Set retention according to classification.
- Do not upload entire workspaces when only specific artifacts are needed.
- Clean up temporary files and credentials after jobs.
- Inspect crash dumps, coverage reports, and debug artifacts.
- Redact private URLs, user data, and sensitive paths.
- Audit downloads of logs/artifacts from high-privilege jobs.

Masking does not guarantee secrets cannot leak. Avoid introducing secrets into processes and logs by design.

## 27. Build caches, artifact caches, and remote execution

Build farms or remote caches can serve multiple repositories and teams. This is a multi-tenant boundary requiring protection.

Review:

- Are cache namespaces separated by tenant/repository/trust level?
- Who has permissions to write, read, invalidate, and delete?
- Do cache keys include full inputs and toolchains?
- Do remote execution workers have isolation and dedicated identities?
- Are outputs verified by digest before use?
- Can caches hold source code or proprietary artifacts?
- Are there retention, encryption, and access audits?
- Can untrusted builds write caches consumed by release pipelines?

When cache poisoning is suspected, isolate the namespace, delete affected entries, and rebuild from verified source/toolchains. Do not promote an artifact simply because the cache returned a successful hit.

## 28. Governance, policy-as-code, and build gates

Build policies should automatically verify critical conditions before creating or publishing artifacts.

Policy examples:

- Allow only approved toolchains and runner images.
- Prohibit dependencies from unapproved registries.
- Require lockfiles to exist and be updated alongside manifests.
- Require owners/reviews for new plugins.
- Prohibit builds from forks from accessing secrets or publishing.
- Require artifacts to have digests, scan results, and provenance.
- Require release signatures from trusted signers.
- Prohibit privileged container build modes outside exceptions.
- Require code review for build definition and workflow changes.

Policies require exceptions with clear owners, justifications, scopes, expirations, and compensating controls. Avoid generic rules that pass every build simply because a scan report exists; verify results and trust sources.

## 29. Incident response for build toolchain compromise

When a build tool, plugin, runner, or dependency is found compromised, determine which builds were affected and which artifacts were distributed.

Process:

1. Identify affected tools/plugins/versions, runner images, workflows, and timeframe.
2. Pause publishing/signing/deploying from suspected build environments.
3. Preserve build logs, audit events, cache metadata, artifact digests, and provenance.
4. Isolate runners; revoke CI tokens, registry credentials, and secrets that may have been read.
5. Identify source commits, dependency graphs, build definitions, and generated artifacts.
6. Quarantine related packages/images/binaries; block promotion and downloads if necessary.
7. Rebuild from clean runners/toolchains and verified dependencies.
8. Revoke signing identities or certificates if private keys may have been exposed.
9. Verify new artifacts using digests, signatures, and provenance.
10. Identify consumers/downstream deployments that consumed suspected artifacts.
11. Update policies, allowlists, caches, runner images, and inventories.

Do not merely upgrade the tool version and resume publishing. Identify which artifacts may have been modified, which secrets were present on runners, and which signing keys could have been accessed.

## 30. Inventory for the build toolchain

The inventory should link build tools to repositories, pipelines, runners, identities, registries, and artifacts.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identity | Tool, project, repository, build job | Asset identification |
| Toolchain | Tool/version, compiler, SDK, wrapper | Environment traceability |
| Extension | Plugin, version, publisher, source | Managing executable code |
| Dependency | Manifest, lockfile, registry, graph digest | Managing dependencies |
| Definition | Build file, workflow revision, owner | Controlling build logic |
| Runner | Image/version, hosted/self-hosted, isolation | Evaluating execution boundaries |
| Identity | CI role, token scope, OIDC audience | Managing privileges |
| Secret | Vault reference, consumer, rotation date | Managing credentials |
| Network | Registry allowlist, proxy, egress policy | Restricting connections |
| Cache | Namespace, writer/reader, retention | Controlling cache integrity |
| Artifact | Type, digest, registry, signature | Protecting outputs |
| Provenance | Source commit, builder, attestation reference | Proving origin |
| Governance | Approval, policy result, exception | Control traceability |
| Lifecycle | Support status, review date, owner | Lifecycle management |
| Evidence | Scan, audit, test date, `observed_at` | Verification |

Example record:

```yaml
build_job_id: billing-api-release
repository: billing-api
environment: production-release
owner: billing-platform
toolchain:
  build_system: gradle
  version: pinned-version
  wrapper_integrity: verified
  jdk: pinned-version
plugins:
  source: approved-plugin-repository
  versions_pinned: true
dependencies:
  lockfile: committed
  registry: internal-proxy
  graph_digest: recorded-in-build
runner:
  type: ephemeral
  image: approved-runner@sha256:approved-digest
  isolation: per-job
identity:
  build_role: source-and-dependency-read
  publish_role: separate-release-identity
  signing: remote-signer
network:
  egress: approved-registries-and-services
artifact:
  registry: internal-artifact-store
  immutable_digest: required
  provenance: required
governance:
  protected_release: true
  approval: required
lifecycle:
  review_date: recorded-in-evidence
```

Values are illustrative only. Do not store tokens, private keys, or secrets in the inventory; use references to secret managers, CI platforms, and provenance stores.

## 31. Scoped build tool testing

Testing must define repositories, workflows, runners, toolchains, registries, artifacts, and identities. Use test branches/projects and non-released artifacts to avoid production impact.

The plan should record:

- Repositories/projects and branches in scope.
- Allowed build jobs/workflows and triggers.
- Relevant toolchains, wrappers, plugins, and dependency manifests.
- Runner types, images, and network egress scope.
- CI identity/token scopes; exclude real secrets from testing.
- Test registry/cache/artifact namespaces.
- Permitted artifact signing/provenance flows to test.
- Concurrency, runtime, and network limits.
- Excluded publish/deploy/production operations.
- Stop conditions, owners, and rollback.
- Audit references and evidence to retain.

Safe verification steps:

1. Reconcile toolchain versions, wrappers, and runner images against the inventory.
2. Check build definitions, workflows, and plugin sources/versions.
3. Verify lockfiles, registry precedence, and dependency integrity.
4. Check that pull requests/forks do not receive production secrets or publish permissions.
5. Verify runner isolation, workspace cleanup, and egress allowlists.
6. Check token scopes and separation of build/publish/sign identities.
7. Verify cache isolation between untrusted builds and release builds.
8. Check artifact digests, signatures, and provenance subject bindings.
9. Inspect logs to ensure secrets or sensitive payloads are not written.
10. Perform independent rebuilds or reproducibility checks where appropriate.
11. Check policy gates, exceptions, and audits.
12. After remediation, repeat tests and update the inventory.

Do not run malicious test code on production runners, do not attempt to extract real secrets, and do not publish test artifacts to release namespaces. Use unprivileged canary secrets, sandbox registries, and isolated runners.

## 32. Risk prioritization and management metrics

Prioritize based on runner privileges, code execution capability from dependencies, toolchain trustworthiness, and artifact distribution potential.

| Factor | Assessment question |
|---|---|
| Tool integrity | Do toolchains/wrappers have verified sources, versions, and checksums? |
| Extension | Which plugins or lifecycle scripts are executed? |
| Dependency | Are registries, lockfiles, and transitive dependencies controlled? |
| Runner privilege | Can the build process read secrets, publish, or access production? |
| Isolation | Can untrusted builds affect other jobs/caches? |
| Network | Does the build have unrestricted egress or access to metadata/internal networks? |
| Cache | Can the cache be written by lower trust domains? |
| Artifact | Are digests, signatures, and provenance verified before promotion? |
| Identity | Do build, publish, sign, and deploy have separate identities? |
| Evidence | Can artifacts be traced back to source, toolchain, and builder? |

Scenarios typically requiring high priority:

- Persistent self-hosted runners executing untrusted pull requests.
- Build scripts/plugins holding permissions to read production secrets.
- Wrappers or toolchains downloaded without integrity verification.
- Dependency resolvers able to pull internal packages from public registries.
- Untrusted jobs able to write to caches consumed by release pipelines.
- Build identities holding publish or deploy permissions beyond need.
- Signing keys residing directly on runners.
- Artifacts promoted without checking digests/provenance.
- Runners with unnecessary egress to metadata or management networks.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of builds using pinned toolchains/runner images | Measures consistency |
| Percentage of dependencies with lockfiles and integrity metadata | Measures dependency control |
| Count of unowned or end-of-life plugins/tools | Tracks extension risk |
| Percentage of ephemeral and isolated runners | Measures execution isolation |
| Percentage of untrusted builds receiving no secrets | Measures pull request boundaries |
| Count of build tokens with publish/deploy permissions | Tracks overprivilege |
| Percentage of artifacts with digests, signatures, and provenance | Measures artifact assurance |
| Count of cross-trust-domain cache accesses | Detects cache isolation gaps |
| Percentage of build egress within allowlists | Measures network containment |
| Percentage of releases traceable to source/toolchain | Measures provenance coverage |
| Time to revoke runners/tokens after an incident | Measures containment readiness |

Define scope, denominators, data sources, and cadence for each metric. Do not evaluate build security solely by dependency CVE counts; evaluate build logic, runners, identities, caches, and artifact integrity together.

## 33. Practical example: securing a build pipeline for internal packages

A team developing internal packages uses npm and Docker BuildKit. Pull requests automatically run install, test, and build on a self-hosted runner. The same runner holds registry read tokens, package publish tokens, and cloud access. Caches are shared between pull requests and releases. During review, the team discovers package lifecycle scripts can run before tests, publish tokens exist in the job-wide environment, and the release pipeline uses overwritable image tags.

| Observation | Risk | Remediation |
|---|---|---|
| Untrusted PR runs on persistent runner | Can leave persistence or read other job workspaces | Use dedicated ephemeral runners for PRs |
| Install scripts run with registry tokens | Dependencies can steal credentials | Remove secrets from install/test; restrict scripts |
| Publish token exposed job-wide | Any build step can publish packages | Separate publish job and identity |
| Shared cache | PRs can poison release cache | Separate caches by trust domain |
| Mutable image tags | Artifacts can be replaced post-review | Promote by digest and enforce immutable policy |

The team separates PR workflows from release workflows, runs PRs on secret-free ephemeral runners, uses lockfiles and a registry proxy, disables unnecessary lifecycle scripts, separates caches, isolates publish identities, and uses a remote signer. Releases run only from protected branches after approval; artifacts receive digests, signatures, and provenance. Staging tests confirm PRs cannot read publish tokens, write release caches, or overwrite published packages.

This example shows how a build pipeline can become a distribution vector for malicious code even when the runtime application has no vulnerabilities. Protection must span from dependency resolution through artifact promotion.

## 34. Common mistakes

- **Scanning only source code:** misses plugins, build scripts, runners, and toolchains.
- **Assuming a successful build is a safe build:** builds can succeed after malicious code has been injected.
- **Sharing runners between PRs and releases:** opens paths for secret and cache leakage.
- **Providing secrets workflow-wide:** every script/plugin can read the secrets.
- **Using one token for install and publish:** increases blast radius if the token leaks.
- **Failing to pin wrappers/plugins/toolchains:** builds can pull different code across runs.
- **Assuming a lockfile is enough:** locked packages can still be malicious or compromised.
- **Allowing dependency scripts to run freely:** expands code execution inside builds.
- **Sharing caches across trust domains:** can introduce untrusted outputs into releases.
- **Using mutable tags for releases:** artifacts can be swapped without changing names.
- **Signing artifacts with keys on the runner:** build compromise leads to signing compromise.
- **Failing to verify provenance:** fails to confirm which source and builder produced the artifact.
- **Granting runners broad internal network access:** build scripts can use runners as pivots.
- **Failing to protect workflow/build files:** modifying one file can alter the entire pipeline.
- **Not tracing consumers during incidents:** makes it hard to identify which packages or images need revocation.

## 35. Build tool management checklist

- [ ] Compilers, build systems, package managers, wrappers, plugins, and runners inventoried.
- [ ] Toolchains, wrappers, plugins, and runner images pinned by version/digest and verified from source.
- [ ] Build definitions and workflows versioned, reviewed, and branch-protected.
- [ ] Dependency graphs have lockfiles, integrity metadata, and registry policies.
- [ ] Internal packages have clear namespaces and source precedence.
- [ ] Lifecycle scripts, plugins, and code generators reviewed/allowlisted.
- [ ] Pull requests/forks run on ephemeral runners without production secrets.
- [ ] Runners isolated, non-root, and without unnecessary mounted host/runtime credentials.
- [ ] CI identities separated across build, publish, sign, and deploy.
- [ ] Secrets supplied only to required steps via a secret manager with rotation.
- [ ] Caches separated per repository/trust domain with integrity policies.
- [ ] Network egress restricted to approved registries/services.
- [ ] Build inputs, toolchains, and outputs traceable.
- [ ] Artifacts carry verified immutable digests, signatures, and provenance.
- [ ] Signing keys kept off runners or protected by KMS/HSM/remote signers.
- [ ] Container builds protect base images, build contexts, layers, and secret mounts.
- [ ] Logs, test reports, temporary files, and caches contain no unnecessary secrets.
- [ ] Policy gates enforce exception owners, expiries, and audits.
- [ ] Incident response covers runners, caches, tokens, signing keys, and downstream artifacts.
- [ ] Testing is scoped using sandbox runners, canary secrets, and test registries.
- [ ] Inventory includes owners, review dates, support statuses, and evidence.

A build tool is a component capable of executing code and creating artifacts trusted by downstream stages. When an organization controls toolchains, wrappers, plugins, dependencies, runners, identities, secrets, caches, networks, and provenance, the build process can produce artifacts of verifiable origin and reduce the risk of supply-chain compromise reaching products.
