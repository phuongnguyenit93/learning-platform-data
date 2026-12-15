# Software integrity failure: inventorying and protecting software integrity

**Software integrity failure** occurs when an organization cannot ensure that running software, dependencies, deployment configurations, or updates match the contents that were created, verified, and approved. Incidents can originate from source repositories, build runners, dependencies, package registries, artifact stores, signing keys, release pipelines, deployment controllers, update mechanisms, or runtime environments.

In attack surface management, software integrity goes beyond checking a single file's checksum. Protect the entire chain from source through build, packaging, signing, distribution, deployment, and execution. A validly signed artifact can still be unsafe if a signing key was abused, source was altered before building, a dependency was substituted, or approval workflows were untrustworthy. Conversely, a binary with a matching hash does not prove it came from an organizationally accepted source and build process.

This lesson guides how to inventory the software trust chain, identify points where artifacts can change unexpectedly, verify provenance, design preventive and detective controls, execute scoped testing, and manage remediation.

## 1. Software integrity in the attack surface

Software integrity is the assurance that code, dependencies, artifacts, firmware, configurations, and updates use the right versions from trusted sources, remain free from unauthorized modification, and satisfy release policies.

A typical release flow:

~~~text
Source repository
  -> review and approval
  -> build environment
  -> dependency resolution
  -> compilation and packaging
  -> test and security checks
  -> artifact signing and provenance
  -> registry or distribution
  -> deployment or update
  -> runtime verification
~~~

Each step is a trust boundary. If one step is compromised, an attacker can influence outputs or falsify evidence for subsequent steps.

Assets requiring protection:

- Source code, build scripts, workflows, and configurations.
- Direct dependencies, transitive dependencies, plugins, and compilers/toolchains.
- Build runners, container images, and packaging environments.
- Binaries, container images, packages, firmware, and mobile applications.
- Artifact registries, package repositories, mirrors, and CDNs.
- Signing keys, certificates, attestations, and provenance statements.
- Deployment manifests, IaC, Helm charts, and update metadata.
- Runtime images, loaded modules, executables, and policies.
- Backups, rollback packages, and recovery images.

### 1.1. Integrity differs from confidentiality and availability

| Property | Primary question | Failure example |
|---|---|---|
| Confidentiality | Who can read? | Source code or signing key exposed |
| Integrity | Was content altered without authorization? | Artifact replaced prior to deploy |
| Availability | Is the service available? | Registry or update service disrupted |
| Authenticity | Who did content come from? | Package spoofing a publisher |
| Provenance | By what process was content built? | Artifact lacks a trusted build record |

These properties are related yet do not substitute for each other. Encrypting a registry does not prove artifacts came from the right source; signatures do not guarantee code is bug-free; checksums do not verify who built a file; and a passing build does not prove the build environment was clean.

### 1.2. Where can failures occur?

Software integrity failure can stem from:

- Source branches or tags modified outside process.
- Pull requests merged without required reviews.
- Compromised build runners or unclean reused workspaces.
- Typosquatted, dependency-confused, or substituted dependencies.
- Package registries/mirrors returning unexpected artifacts.
- Build scripts dynamically downloading unpinned binaries.
- Exposed signing keys or abused signing services.
- Artifacts overwritten after signing.
- Deployments pulling mutable tags instead of immutable digests.
- Update clients failing to verify signatures or versions.
- Rollbacks reinstalling outdated packages with known vulnerabilities.
- Runtimes permitting unapproved modules or plugins.

## 2. Software trust chain model

Every stage requires an accountable principal, defined inputs, identifiable outputs, and evidence that controls executed.

~~~mermaid
flowchart LR
    A[Source and review] --> B[Trusted build environment]
    B --> C[Dependency and toolchain]
    C --> D[Build and package]
    D --> E[Test and security checks]
    E --> F[Sign and attest]
    F --> G[Artifact registry]
    G --> H[Deploy or update]
    H --> I[Runtime verification]
    J[Policy and identity] --> A
    J --> B
    J --> F
    J --> H
    K[Independent audit] --- B
    K --- F
    K --- H
    K --- I
~~~

Critical trust boundaries:

- Developer workstation to source repository.
- Pull request to protected branch.
- Repository to CI runner.
- Runner to dependency registry and external services.
- Build output to test/signing service.
- Signing service to artifact registry.
- Registry to deployment controller.
- Deployment controller to production workload.
- Update server to client/firmware.
- Runtime loader to executables, libraries, and plugins.

A trust link is protected only when controls are genuinely enforced at that boundary with independent evidence.

### 2.1. Source of truth

Define sources of truth for source code, dependency lockfiles, build definitions, release manifests, artifact digests, signing identities, and deployment configurations. Avoid letting multiple systems hold write rights without precedence rules.

A Git tag can be force-pushed; a registry tag can point to a different digest; a release page may show one version while deployment pulls a mutable image tag. Define immutable IDs or verifiable revisions for every output.

### 2.2. Build identities and runtime identities

Build jobs and runtime workloads serve different purposes. Build identities read source, dependencies, and submit signing requests; runtime identities access business data or services. Never share one broad credential across both phases.

Separate:

- Identity reading source.
- Identity fetching dependencies.
- Identity building and publishing artifacts.
- Identity signing artifacts or producing attestations.
- Identity deploying into each environment.
- Identity running workloads post-deployment.

## 3. Inventorying the software supply chain

The inventory must cover both internally developed and third-party components. A small service can depend on hundreds of transitive packages, multiple CI actions, base images, compilers, build plugins, and package mirrors.

| Category | Fields to record | Question |
|---|---|---|
| Source | Repository, owner, branch, tag, commit | Where does the code come from? |
| Review | Reviewers, approvals, protection rules | Who authorized the change? |
| Build | Runner, image, toolchain, workflow | Where was the code built? |
| Dependency | Name, version, source, digest | Which components were pulled in? |
| Artifact | Package, image, binary, firmware, digest | What immutable output was created? |
| Signing | Key, certificate, identity, policy | Who attested to the output? |
| Provenance | Builder, source revision, parameters | Can origin be reconstructed? |
| Registry | Repository, access policy, immutability | How are artifacts stored and distributed? |
| Deployment | Manifest, digest, environment, approver | Which build was installed? |
| Runtime | Loaded version, signature, attestation | Does the running instance match? |
| Recovery | Previous version, rollback package | Could recovery reintroduce outdated builds? |

Discovery sources include source control, CI/CD, package managers, SBOMs, artifact registries, container registries, signing services, release systems, endpoint inventories, cloud workload inventories, mobile distribution, firmware update platforms, and runtime telemetry.

### 3.1. Software bill of materials

An SBOM describes software components inside an artifact or release. It aids identifying dependencies, versions, suppliers, and package relationships.

SBOMs must bind to artifact digests and build/release identities. A generic repository-wide SBOM may not match dependencies packaged inside the final binary. Define format, completeness, generation timestamp, tool/version, and update procedures when artifacts change.

An SBOM alone does not prove dependencies are safe or artifacts unmodified. Combine it with provenance, vulnerability intelligence, policies, and runtime inventories.

### 3.2. Direct and transitive dependencies

Record both developer-declared dependencies and indirectly pulled dependencies. Packages may be distributed via public registries, private registries, mirrors, vendored sources, or binary downloads.

For each dependency, identify:

- Package name and ecosystem.
- Exact version and immutable digest if available.
- Permitted registry/source.
- Lockfiles and update policies.
- Publisher or namespace.
- License and internal owner.
- Transitive dependencies.
- Procedures for yanked, compromised, or abandoned packages.

## 4. Source repositories and change workflows

Repositories sit at the start of the trust chain. If attackers can alter source, workflows, or policies, downstream build/sign steps may emit technically valid artifacts containing unapproved code.

Repository controls:

- Enable branch protection on release branches.
- Require independent reviews and appropriate approvals.
- Enforce CODEOWNERS for workflows, build scripts, and security policies.
- Restrict force pushes, branch/tag deletions, and protection bypasses.
- Require signed commits/tags where policy demands.
- Audit admin permissions, bot tokens, and deploy keys.
- Separate repository admin permissions from release approvals.
- Review changes to submodules, Git LFS, and external sources.
- Enforce secret scanning and credential revocation.
- Preserve change history immune to editing by regular contributors.

### 4.1. Pull requests and untrusted contributions

Pull requests from forks or untrusted contributors may execute code in CI. If jobs receive secrets, write tokens, or broad network access, untrusted test code can impact registries, caches, deployments, or signing services.

Isolate unprivileged test workflows from release workflows. Never expose production secrets to jobs running unreviewed code. Restrict token permissions, runner egress, and cache/artifact write access. Review every workflow change because workflows can alter the protection rules themselves.

### 4.2. Tag, release, and branch identity

Tag names or version strings are not immutable proofs. Bind releases to commit hashes, artifact digests, and provenance. Restrict altering tags post-release; if a release must change, issue a new revision and record an explicit supersede link.

### 4.3. Repository ownership

Every repository needs an owner, backup owner, and transfer process. Unowned repositories can harbor lingering tokens, old pipelines, or active deploy rights. Include archived/decommissioned repositories in checks for credentials, webhooks, runners, and registry access.

## 5. Build environments and runner integrity

Build runners execute source code, scripts, compilers, plugins, and dependencies. If a runner is compromised, attackers can alter outputs, steal secrets, forge test results, or produce false provenance.

Inventory:

- Hosted/self-hosted runners and images.
- Operating system, kernel, and patch level.
- Build containers, VM templates, and bootstrap scripts.
- Toolchains/compilers/linkers/package managers.
- Network egress, proxies, and DNS.
- Secret injection and token permissions.
- Caches, workspaces, and artifact staging.
- Runner registration tokens and control planes.
- Build service accounts and signing request permissions.
- Cleanup, snapshots, and log retention.

Controls:

- Prefer ephemeral runners for sensitive builds.
- Provision runners from vetted images pinned by digest.
- Scrub workspaces, caches, and credentials after jobs.
- Segregate runners by trust level and environment.
- Restrict network egress to approved dependency registries and services.
- Never run untrusted code on runners holding production secrets.
- Pin toolchains and build images.
- Patch runners and monitor drift.
- Prevent runners from registering additional runners or altering governance policies.
- Store build logs and attestations in an independent system.

### 5.1. Cache poisoning

Build caches can store objects or packages reused across jobs. If an untrusted job can write to a cache consumed by a trusted release job, outputs can change without re-running full build steps.

Isolate caches by repository, branch, trust level, and toolchain. Verify keys, access policies, and cache contents; never reuse caches from untrusted contexts for release artifacts without verification.

### 5.2. Build isolation

Never grant build processes host-admin rights or unneeded secret access. Use suitable sandboxes/containers/VMs, ephemeral filesystems, network policies, and CPU/memory caps. When signing is needed, submit artifact digests to an independent signing service that evaluates policy before signing.

## 6. Dependency and package integrity

Dependencies can be substituted or misrouted via registries, namespaces, mirrors, version ranges, lockfiles, or resolution behavior. Risks include typosquatting, dependency confusion, compromised maintainers, malicious updates, and hijacked publishing rights.

Controls:

- Use clear private namespaces for internal packages.
- Lock versions and digests per ecosystem.
- Configure registry allowlists and source priorities.
- Prevent silent fallbacks from private to public registries.
- Review new dependencies and dependencies running install scripts.
- Pin actions, plugins, base images, and build tools.
- Verify checksums/signatures where supported by ecosystems.
- Monitor package owners, maintainers, and release status.
- Scan direct and transitive dependencies.
- Maintain procedures to quarantine suspected packages.

### 6.1. Version ranges and lockfiles

Flexible version ranges can pull newer versions in subsequent builds without source changes. Commit lockfiles and verify CI does not mutate lockfiles outside approved update workflows. Review dependency diffs with the same rigor as source code changes.

### 6.2. Dependency confusion

If internal package names can also resolve from public registries, builds may accidentally fetch packages from unauthorized sources. Use private namespaces, explicit registry priorities, scoped packages, and policies blocking external sources. Never rely on package name alone to verify publisher identity.

### 6.3. Package lifecycle scripts

Package managers can run scripts during install or build. Restrict unneeded scripts; review packages with install hooks; run inside sandboxes; and never expose production secrets or credentials during dependency resolution.

## 7. Compilers, toolchains, and build reproducibility

Compilers, linkers, SDKs, plugins, and build tools form part of the trusted computing base. If a toolchain is substituted, identical source code can yield different outputs.

Inventory:

- Compilers and versions.
- SDKs, linkers, runtimes, and build plugins.
- Base images and operating system packages.
- Build flags, environment variables, and locales.
- Source generators, codegen tools, and schema compilers.
- Toolchain download sources and digests.
- Build scripts and environment bootstraps.
- Reproducibility requirements per artifact type.

Controls:

- Pin toolchains and verify download sources.
- Record versions, digests, and build parameters in provenance.
- Use approved images/toolchains.
- Restrict dynamic downloads inside build scripts.
- Compare outputs when reproducible builds are required.
- Review changes to compilers, linkers, and build flags.
- Separate toolchain updates from feature releases.
- Maintain procedures for compromised toolchains.

### 7.1. Reproducible builds

Reproducible builds yield equivalent outputs from identical source, dependencies, and build parameters in controlled environments. This helps catch unexplained differences between builders or artifacts.

Not every project can achieve full reproducibility. Document conditions, non-deterministic sources, timestamps, or build metadata. If outputs diverge, investigate causes before releasing.

### 7.2. Hermetic builds

Hermetic builds constrain inputs so outcomes do not depend on undeclared external resources. Pin dependencies, toolchains, environments, and network sources; record build parameters. Eliminate scripts pulling "latest" files from unfixed URLs.

## 8. Artifact integrity and immutability

Artifacts are distributed or deployed outputs: binaries, packages, container images, firmware, mobile apps, charts, or release bundles. They require immutable identifiers and overwrite protections.

Controls:

- Compute digests for artifacts and manifests.
- Use immutable tags or content-addressed storage.
- Restrict overwrites/deletions in registries.
- Separate publish permissions from deploy permissions.
- Store artifacts in authenticated registries.
- Protect replication and mirrors.
- Verify digests prior to deployment.
- Record artifact lineage and release metadata.
- Manage retention and legal holds for evidence.
- Never deploy artifacts solely by mutable name or tag.

### 8.1. Digests and checksums

Hashes identify exact byte contents under the chosen algorithm. Comparing digests detects tampering if the expected digest comes from a trusted source. If an attacker can alter both the artifact and the checksum file, standalone checksums do not prove origin.

Store digests inside signed manifests or independently verified provenance. Specify algorithm, canonical representation, and byte scope hashed.

### 8.2. Mutable tags

Container tags such as `latest` or `production` can be repointed to different digests. Deployments should reference immutable digests; if tags are used, controllers must resolve, record digests, and enforce policy prior to execution.

### 8.3. Artifact replication

Registry mirrors, CDNs, and caches distribute artifacts. Verify digests after replication; restrict publish/delete permissions; audit replication rules; and protect origins. Never let caches or mirrors carry higher trust than origins.

## 9. Code signing and key management

Code signing confirms an artifact was signed by the identity holding the key and remained unmodified post-signing under the signature semantics. It does not prove code is bug-free or that the signer had business authority to release that artifact.

Signing policy design:

- Explicit key owners and purposes.
- Separate keys for dev, test, staging, and production.
- Prefer hardware-backed keys or managed signing services.
- Never place private keys in source repositories or runner filesystems.
- Restrict signer identities and artifact scopes.
- Require provenance/build policies before signing.
- Apply dual approval for high-impact releases where appropriate.
- Audit all signing requests and key administration.
- Maintain rotation, revocation, and compromise procedures.
- Verify signatures at registries, deployers, or clients prior to use.

### 9.1. Separating signing authority

Build runners may request signatures but should not manage production private keys directly. Signing services must verify identity, repository, build workflow, branch, approval, and artifact digest. If policies fail, reject signing and audit.

### 9.2. Certificates and trust stores

Clients must know which certificate chains and trust anchors are accepted. Check certificate expiration, revocation, key usage, algorithms, hostname/publisher identity, and rotation. Never use overly broad trust stores or disable verification on errors.

### 9.3. Key compromise

When a signing key is suspected exposed:

1. Halt signing with the affected key.
2. Determine timeframe and scope of compromise.
3. Collect signing request logs, build provenance, and artifact digests.
4. Identify artifacts signed during the exposure window.
5. Revoke certificates/keys per procedure.
6. Generate new keys and securely distribute trust updates.
7. Rebuild/re-sign verified artifacts.
8. Verify clients/runtimes reject the old key.
9. Preserve evidence and update trust policies.

## 10. Provenance and attestation

Provenance describes which source, builder, dependencies, and parameters produced an artifact. Attestations are structured, typically signed statements enabling consumers to check build or verification claims.

Useful provenance records:

- Artifact digest.
- Source repository and commit/revision.
- Build workflow and builder identity.
- Build timestamp and invocation ID.
- Toolchain and dependency references.
- Build parameters and environment.
- Test/security scan result references.
- Signer identity and policy version.
- Subject and output artifacts.
- Links to evidence or immutable records.

Consumers should verify provenance against policy rather than merely checking that an attestation exists. For instance, accept artifacts only if the builder is allowlisted, source revision is on a protected branch, the workflow is approved, and the artifact digest matches.

### 10.1. Provenance is untrustworthy if the builder is untrusted

Attestations signed by a compromised builder can make false claims. Protect builder identities, build environments, signing services, and logs. For critical releases, consider independent rebuilds or verification from separate environments.

### 10.2. Combining SBOM and provenance

SBOMs answer which components an artifact contains; provenance answers how the artifact was built. Bind both to the same digest so consumers know the component list corresponds accurately to the deployed output.

## 11. Artifact registries and package distribution

Registries store and distribute artifacts. Risks can arise from broad publish rights, overwrites, long-lived tokens, faulty replication, or substituted package sources.

Controls:

- Separate repositories/projects by trust level and environment.
- Restrict publish permissions to pipeline identities.
- Restrict deploy permissions to reading approved artifacts only.
- Enable immutable releases and retention locks where appropriate.
- Enforce MFA/SSO for registry administration.
- Audit pushes, pulls, deletes, overwrites, and policy changes.
- Scan for malware, vulnerabilities, and policy violations.
- Verify digests after uploads/downloads.
- Restrict anonymous access and public exposure.
- Audit registry mirrors, proxies, and caches.
- Maintain package quarantine and yanking procedures.

### 11.1. Namespaces and package ownership

Protect internal namespaces from hijacking or reuse. Define owners, publisher identities, and package transfer rights. Unowned packages should be archived or placed under formal ownership management.

### 11.2. Retention and cleanup

Deleting older artifacts can impair rollbacks or investigations; retaining everything indefinitely expands surface area and cost. Define retention by artifact type, release state, legal hold, and recovery needs. Deletions must be audited and verified across mirrors/copies.

## 12. Deployment and release integrity

Deployment controllers turn artifacts into running states. If deployers use mutable tags, unreviewed manifests, or overly broad credentials, even signed artifacts can be deployed wrongly or swapped.

Controls:

- Deploy by artifact digest.
- Verify signatures and provenance prior to deployment.
- Separate publish, approval, and deploy permissions.
- Protect environments and require approvals based on criticality.
- Version-control manifests, charts, configs, and IaC.
- Audit rollouts, rollbacks, scaling, and image changes.
- Enforce policies at admission/deployment controllers.
- Verify artifact origin from approved registries.
- Check live image digests post-deployment.
- Block workloads lacking mandatory metadata or evidence.
- Record actor, change ticket, revision, and target.

### 12.1. Deployment configuration integrity

An artifact may be valid while runtime configurations are wrong or tampered with. ConfigMaps, environment variables, init scripts, sidecars, volumes, startup commands, and feature flags can alter behavior.

Protect configurations with reviews, versioning, policies, integrity checks, and audits. Tie releases to both artifact digests and configuration revisions.

### 12.2. Rollback integrity

Rollbacks can reintroduce compromised artifacts or fixed vulnerabilities. Roll back only to verified releases after checking signatures/provenance and vulnerability status. Record rationale, owner, duration, and plan to return to a secure version.

## 13. Software update mechanisms

Update mechanisms typically run with elevated privileges and reach numerous endpoints. If update servers, metadata, clients, or signing keys are compromised, attackers can distribute malicious code at scale.

Inventory:

- Update servers and distribution channels.
- Client updaters, agents, and trust stores.
- Metadata/version manifests.
- Signing keys/certificates and rotation.
- CDNs, mirrors, and proxies.
- Rollout rings, canaries, and staged deployments.
- Rollback policies and anti-rollback state.
- Offline updates and removable media.
- Firmware bootloaders and recovery images.
- Update logs and client verification outcomes.

Controls:

- Sign both packages and critical metadata.
- Verify signatures prior to installation.
- Bind versions, products, platforms, and channels.
- Enforce anti-rollback or appropriate version floors.
- Protect update keys and metadata signing keys.
- Distribute trust updates via independently verified processes.
- Use canary/staged rollouts and health checks.
- Support revoking compromised packages or metadata.
- Log client versions, digests, and verification results.
- Never fall back to HTTP/plaintext or skip signatures on server errors.

### 13.1. Anti-rollback

Anti-rollback prevents devices or clients from installing unacceptable older versions. Mechanisms must handle legitimate recovery scenarios, faulty firmware, and lost version counters. Provide authenticated recovery procedures to avoid permanently bricking devices.

### 13.2. Firmware and secure boot

Firmware executes prior to the OS and controls hardware. Inspect secure boot chains, bootloaders, firmware signing, rollback protection, recovery modes, debug interfaces, and key storage. Protect the update chain from manufacturer to device.

## 14. Runtime integrity and drift

Post-deployment, artifacts can be altered by local administrators, malware, plugin loaders, package updates, volume mounts, or configuration management. Verify runtime state against approved state.

Controls:

- Baseline image digests or binary hashes.
- Runtime admission and workload attestation where supported.
- File integrity monitoring for critical binaries/configs.
- Module/driver/plugin allowlists.
- Secure boot and measured boot.
- Container image policies and read-only filesystems where appropriate.
- EDR/runtime detection and process lineage.
- Drift detection against desired state.
- Alerts when executables, libraries, or configs change outside change windows.
- Reconciliation and redeployment from verified artifacts.

### 14.1. Desired state and observed state

Desired state is the approved configuration; observed state is live reality. Comparing both surfaces drift, though legitimate incident or maintenance edits must not be blindly overwritten. Tie drift to owners, tickets, and timestamps to separate authorized changes from unexplained modifications.

### 14.2. File integrity monitoring

Target high-impact files and registry keys, defining baselines, owners, expected change windows, and handling procedures. Avoid alerting identically on every changed file; prioritize executables, libraries, security configs, boot components, and audit policies.

## 15. Runtime loading, plugins, and dynamic code

Applications can load plugins, extensions, scripts, modules, or external code post-deployment. If uncontrolled, initial artifact integrity no longer guarantees runtime safety.

Controls:

- Allowlist publishers and plugin sources.
- Verify signatures/digests prior to loading.
- Pin versions and check compatibility.
- Isolate plugin privileges from main processes where possible.
- Sandbox and restrict file/network access.
- Audit installs, updates, enables, and disables.
- Never load code from untrusted writable directories.
- Audit dynamic module search paths.
- Review plugin permissions and dependencies.
- Maintain kill switches and revocation workflows.

## 16. Related configuration, policy, and data integrity

Software integrity also depends on configurations and policies consumed by software. An intact binary with altered configs can enable debug mode, disable authentication, change endpoints, or weaken controls.

Inventory:

- Runtime configs and environment variables.
- Feature flags and remote configs.
- Policy bundles, rule engines, and admission policies.
- Secret references and certificate pinning.
- Startup scripts, init containers, and sidecars.
- Database migrations and stored procedures.
- Service mesh policies and route configs.
- Logging, monitoring, and security agent configs.

Controls:

- Version configs and policies.
- Enforce read/write/approve/publish permissions.
- Verify signatures or digests for critical policy bundles.
- Review changes impacting security controls.
- Use immutable revisions and rollbacks.
- Monitor effective configs per instance.
- Independently audit and alert if policies are disabled.
- Never let apps fetch configs from unverified endpoints.

## 17. Database migration and schema change integrity

Migration scripts can alter schemas, triggers, stored procedures, roles, permissions, or data. If tampered with or run under overly broad identities, migrations can corrupt application and data states.

Controls:

- Version migrations in repositories.
- Review scripts and queries with side effects.
- Separate migration identities from runtime identities.
- Bound permissions and transactions appropriately.
- Verify executed checksums/revisions.
- Audit initiators, approvers, and target databases.
- Prepare backup/restore plans prior to high-impact changes.
- Prevent application runtimes from arbitrarily executing admin migrations.
- Verify rollback and forward-fix strategies.
- Protect migration artifacts and deployment jobs.

## 18. Security testing and release gates

Tests form part of the trust chain, though a "pass" status alone is insufficient evidence. Know which commit, artifact, tool/version ran the tests, and who can alter results.

Verification layers:

- Code reviews and static analysis.
- Dependency/SCA and license policies.
- Secret scanning.
- Build provenance and artifact signatures.
- Unit/integration/system tests.
- Scoped dynamic analysis and security tests.
- Container/image/firmware scanning.
- SBOM generation and policy evaluation.
- Runtime smoke tests and deployment verification.
- Manual approvals matched to release criticality.

Release gates must define:

- Mandatory checks and severity thresholds.
- Exception owners, reasons, and expirations.
- Evidence sources and build/release identities.
- Checked artifact digests.
- Authorized bypass roles and bypass audits.
- Criteria for canceling releases or revoking artifacts.

Never allow pipelines to alter their own policy gates to pass themselves without independent approval.

## 19. Detection and response for integrity failures

Signals to monitor:

- Abnormal changes to protected branches, tags, or workflows.
- Changes to runner registrations, images, or toolchains.
- Dependency version/source drift outside approved updates.
- Builds from commits outside protected branches.
- Artifact digest mismatches across build, registry, and deployment.
- Signing requests from unexpected identities or runners.
- Abnormal certificate/key rotations or revocations.
- Artifact overwrites/deletions or registry permission changes.
- Deployments using mutable tags or unapproved digests.
- Runtime hash, image, or config drift.
- Update clients installing unaccepted versions.
- Secure boot, signature verification, or EDR disabled.

### 19.1. Correlating along the trust chain

Correlate events across repositories, commits, build IDs, artifact digests, signers, registries, deployments, and runtime instances. Any digest observed at runtime must trace back to its corresponding build and source revision.

If artifact digests mismatch provenance or registry events mismatch deployment records, handle as an integrity incident until causes are verified.

### 19.2. Response workflow

1. Isolate suspected artifacts or releases from distribution channels.
2. Halt further deployments or updates.
3. Preserve source, build logs, runner images, registry audits, and signing events.
4. Identify affected digests, versions, tenants, and runtime instances.
5. Inspect signing keys, builder identities, and dependency sources.
6. Revoke related keys/tokens or credentials where needed.
7. Rebuild from verified source/revisions in a clean environment.
8. Verify signatures, provenance, and tests before re-distributing.
9. Update trust stores, revoke packages, or block versions.
10. Check for runtime drift and persistence.
11. Document root causes, affected releases, and remediation.
12. Track consumers updating to valid artifacts.

### 19.3. Do not replace only the artifact

If build runners, signing keys, registry permissions, or deployment identities remain compromised, new artifacts can continue to be tampered with. Response must fix root causes along the trust chain and verify all related copies/distributions.

## 20. Managing exceptions and emergency releases

Emergency releases may occasionally be required before completing all checks. Exceptions must be bounded with owner, reason, scope, expiration, compensating controls, and post-release review.

Never allow indefinite bypasses. Bypasses require independent audits; signing/deploy authorities must know which artifacts were released under exceptions. If integrity verification cannot run, assess impact and follow a dedicated approved emergency procedure.

## 21. Remediation and prioritization

| Finding | Potential impact | Remediation direction |
|---|---|---|
| Long-lived shared build runners | Runner compromise spreads across projects | Ephemeral runners, isolation, cleanup |
| Unpinned dependencies | Builds change without review | Lockfiles, digests, registry allowlists |
| Signing keys stored on runners | Key theft or misuse | Managed signing service, hardware-backed keys |
| Registry allows overwrites | Artifacts swapped post-publish | Immutable releases, digest verification |
| Deployments use mutable tags | Running unintended artifacts | Pin digests and verify provenance |
| Untrusted workflows receive secrets | Pipeline-to-production compromise | Isolate workflows and secret scopes |
| Missing provenance | Cannot trace build origins | Signed attestations and evidence |
| Update clients skip signatures | Unauthorized code distribution | Mandatory verification, anti-rollback |
| Runtime lacks drift checks | Undetected post-deploy changes | Integrity monitoring and attestation |
| Unverified rollback packages | Reinstalling compromised builds | Verify rollback artifacts and version policies |

Assign high priority to signing keys, build identities, artifact registries, release workflows, update mechanisms, and runtime trust anchors, as these components can impact multiple products simultaneously.

### 21.1. Selecting control points by blast radius

A control at the signing service or deployment admission controller can protect many repositories and workloads. Prioritize enforcement points capable of independently verifying digests/provenance, then narrow permissions across source, runners, registries, and runtimes.

### 21.2. Post-remediation verification

After fixing:

- Build from an approved commit.
- Verify dependencies and toolchains.
- Generate fresh SBOMs and provenance.
- Sign artifacts via the signing service.
- Publish to an immutable registry.
- Deploy by digest.
- Verify runtime digests.
- Inspect audits and alerts.
- Test rejecting artifacts lacking valid signatures/provenance.
- Confirm rollbacks use only verified releases.

## 22. Scoped testing for software integrity

Testing must specify repositories, branches, builders, registries, signers, artifacts, environments, and runtime targets. Use test keys, test identities, dummy packages, and non-production environments.

Steps:

1. Reconcile source revisions against release records.
2. Verify branch protections and approvals.
3. Inspect runner images, isolation, and cleanup.
4. Check dependency lockfiles, registry sources, and digests.
5. Verify build parameters and toolchain versions.
6. Compare build outputs or reproducibility where supported.
7. Verify SBOMs bind to the exact artifact digests.
8. Inspect provenance builders, sources, and workflows.
9. Test signing requests from unauthorized identities in test environments.
10. Modify artifacts post-signing and verify validation fails.
11. Check registry immutability and overwrite/delete permissions.
12. Verify deployers reject non-compliant artifacts.
13. Verify update clients reject invalid signatures/versions.
14. Verify runtime digests and file integrity baselines.
15. Test rollbacks and anti-rollback behavior.
16. Simulate revoking signing certificates/keys in test environments.
17. Verify audits correlate from source to runtime.
18. Confirm logs contain no private keys, tokens, or secrets.

Never test with production signing keys or push test artifacts to real users. Use separate keys, test registries, test devices, and isolated rollouts.

### 22.1. Negative testing

Release gates must prove rejection cases too. Use artifacts with mismatched digests, wrong signers, provenance missing builders, or unapproved source revisions to confirm deployers/update clients reject properly.

### 22.2. Evidence

Retain commit, build ID, toolchain, dependency lockfile, SBOM, artifact digest, provenance, signing events, registry records, deployment records, and runtime verification. Strip secrets from evidence; preserve immutable references for re-verification.

## 23. Common attack paths

| Starting point | Weak condition | Impact path |
|---|---|---|
| Contributor edits workflow | Workflow holds production secrets | Build job steals credentials or crafts unauthorized artifacts |
| Compromised runner | Reused runners with broad rights | Alters outputs or steals signing tokens |
| Hijacked package namespace | Dependencies resolve from untrusted registries | Malicious package enters build |
| Poisoned cache | Trusted job uses cache written by untrusted job | Build outputs altered |
| Exposed signing key | Shared, unscoped keys | Signs forged artifacts |
| Registry permits overwrites | Broad publish permissions | Artifacts swapped post-review |
| Mutable image tags | Deployer does not pin digests | Workloads run unintended images |
| Altered update metadata | Clients skip metadata verification | Unauthorized updates distributed |
| Unchecked runtime plugins | Dynamic code loaded from arbitrary sources | Out-of-release code executed |
| Unchecked rollbacks | Old packages not blocked | Downgrade to compromised releases |
| Forged build provenance | Compromised builder/attestation key | Consumers trust outputs from wrong origins |
| Auditing disabled | Operators control both release and logging | Supply chain alterations go undetected |

## 24. Sample software integrity policy

The YAML example below illustrates a release policy for a production service. Fields must be adapted to actual systems.

~~~yaml
software_integrity_policy:
  application: billing-api
  environment: production
  owner_team: billing-platform

  source:
    repository: approved-repository
    protected_branch: main
    required_review_count: 2
    workflow_change_review: required
    force_push: prohibited

  build:
    runner: ephemeral-approved-image
    network_egress: registry-allowlist
    toolchain: pinned
    dependency_lockfile: required
    untrusted_code_secrets: prohibited
    workspace_cleanup: required

  dependencies:
    registry_allowlist:
      - internal-registry
      - approved-public-mirror
    immutable_version: required
    digest_verification: required
    transitive_inventory: required

  artifact:
    immutable_digest: required
    registry_overwrite: prohibited
    sbom: required
    provenance: required

  signing:
    identity: production-release-signer
    key_storage: managed-hardware-backed
    build_policy_verification: required
    signer_scope: approved-artifact-only
    audit: independent

  deployment:
    reference: digest
    verify_signature: required
    verify_provenance: required
    approval: required
    runtime_digest_check: required

  update:
    verify_package_signature: required
    anti_rollback: required
    staged_rollout: required
    invalid_signature_action: reject

  exception:
    owner: required
    reason: required
    expiry: required
    independent_approval: required
~~~

Declarative policy alone does not prove enforcement. Verify branch protections, runner permissions, registry ACLs, signing services, admission policies, and runtime telemetry.

## 25. Sample provenance and artifact reference

The JSON example below illustrates metadata linking source revision, builder, and artifact digest. Values are hypothetical.

~~~json
{
  "subject": [
    {
      "name": "billing-api",
      "digest": {
        "sha256": "example-artifact-digest"
      }
    }
  ],
  "predicate": {
    "source": {
      "repository": "approved-repository",
      "revision": "commit-example-91bd"
    },
    "builder": {
      "id": "trusted-ephemeral-builder"
    },
    "build": {
      "workflow": "release-production",
      "invocation_id": "build-example-204"
    },
    "materials": [
      {
        "name": "approved-dependency-set",
        "digest": "example-material-digest"
      }
    ]
  }
}
~~~

In real systems, digests must be computed from actual artifacts; attestations require signatures and signer-verifying policies. Never accept provenance merely because JSON is well-formed.

## 26. Software integrity management lifecycle

1. **Register:** identify repositories, artifacts, owners, and consumers.
2. **Classify:** determine criticality, blast radius, and update channels.
3. **Design:** define trust chains, builders, signers, and verifiers.
4. **Protect source:** enforce branch protections, reviews, and access controls.
5. **Protect builds:** enforce runner isolation, dependency pinning, and toolchains.
6. **Generate evidence:** produce SBOMs, test outcomes, and provenance.
7. **Sign:** signing service evaluates policies prior to signing.
8. **Distribute:** immutable registries and digest references.
9. **Deploy:** verify signatures/provenance prior to execution.
10. **Monitor:** track runtime integrity, drift, and update events.
11. **Respond:** revoke keys, quarantine artifacts, and rebuild cleanly when needed.
12. **Retire:** revoke credentials, archive evidence, and handle legacy releases.

Changes requiring review include changing repository owners, workflows, runners, compilers, dependency sources, signing keys, registries, update clients, deployment controllers, or trust stores.

## 27. Software integrity failure inventory checklist

- [ ] Source repositories, owners, and protected branches are identified.
- [ ] Reviews, approvals, and CODEOWNERS are enforced.
- [ ] Workflows/build scripts have dedicated reviews.
- [ ] Runners are isolated, patched, and scrubbed after jobs.
- [ ] Untrusted workflows receive no production secrets.
- [ ] Toolchains/compilers and build images are pinned and verified.
- [ ] Direct and transitive dependencies are inventoried.
- [ ] Registry sources and namespaces are allowlisted.
- [ ] Lockfiles and digests are verified in CI.
- [ ] Build outputs carry immutable artifact digests.
- [ ] Registries block unauthorized overwrites and capture audits.
- [ ] SBOMs bind to exact artifact digests.
- [ ] Provenance identifies source, builder, workflow, and parameters.
- [ ] Signing keys are protected and scoped per release.
- [ ] Signing services evaluate policies independently.
- [ ] Deployments use verified artifact digests exclusively.
- [ ] Deployment approvals are separated from publish permissions.
- [ ] Update clients verify signatures and version policies.
- [ ] Rollback packages are verified prior to installation.
- [ ] Runtime images/binaries/configs undergo integrity checks.
- [ ] Plugins and dynamic modules enforce allowlists/signatures.
- [ ] Audits correlate from source to runtime.
- [ ] Alerts fire on digest drift, signer changes, and audit gaps.
- [ ] Key compromise and artifact quarantine procedures exist.
- [ ] Negative tests prove invalid artifacts are rejected.
- [ ] Runtime instances trace back to source revisions and builds.

## Conclusion

Software integrity failure can arise in source, reviews, runners, dependencies, toolchains, artifacts, signing, registries, deployments, updates, or runtimes. Protecting one checksum or a single signing step cannot secure the entire chain. Inventory all components and trust boundaries; limit source/build/sign/deploy permissions; pin dependencies and toolchains; produce SBOMs, provenance, and immutable digests; sign through protected services; verify before deploying/updating; monitor runtime drift; and prepare key revocation, artifact quarantine, clean rebuild, and recovery processes. Only when each step carries independently verifiable identity, policy, and evidence can organizations prove running software originates from approved release workflows.
