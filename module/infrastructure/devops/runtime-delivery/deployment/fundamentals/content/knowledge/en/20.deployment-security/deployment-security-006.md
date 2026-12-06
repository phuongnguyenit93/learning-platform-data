# Securing Package Repositories, Download Channels, and Execution Platforms

An application can be written and tested securely yet still be compromised during deployment if artifacts originate from untrusted sources, dependencies are substituted, download channels are tampered with, or pipeline runners are hijacked. Deployment security must therefore cover the entire path from source and package storage through registries, distribution channels, build machines, controllers, and runtime environments.

The software supply chain comprises all components and processes that create, store, transfer, verify, and execute software. Each component represents a trust boundary. Even an image with a fixed digest is unsafe if built from compromised source; a signed package still requires verifying its signer and issuing source; and a runner with broad deploy permissions can leak secrets or alter production despite a valid artifact.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, securing package repositories, download channels, and execution platforms ensures artifacts come from approved sources, preserve integrity during distribution, and execute solely under appropriately scoped identities and environments.

## 1. Viewing the deployment supply chain as a trust path

A typical deployment flow may include:

1. Developers commit changes to the source repository.
2. CI runners fetch source code and dependencies.
3. Build systems produce packages, container images, or binaries.
4. Artifacts are scanned, signed, and pushed to a package repository or container registry.
5. Pipelines or GitOps controllers pull artifacts by approved digest.
6. Download channels deliver artifacts to target environments.
7. Runtime platforms verify and execute artifacts.
8. Systems record releases, provenance, and runtime state.

~~~mermaid
flowchart TD
    SRC["Source repository"] --> CI["CI runner / build system"]
    DEP["Approved dependencies"] --> CI
    CI --> ART["Build artifact"]
    ART --> CHECK["Scan, test, sign, provenance"]
    CHECK --> REG["Package repository / registry"]
    REG --> DIST["Authenticated download channel"]
    DIST --> DEPLOY["Deployment controller / runner"]
    DEPLOY --> RUNTIME["Runtime platform"]
    RUNTIME --> OBS["Audit, metrics and runtime evidence"]
    CHECK -. "Trust metadata" .-> DEPLOY
    REG -. "Digest and signature" .-> DEPLOY
~~~

Every arrow must answer three questions:

- **Which source is permitted to supply data?** For example, an internal registry or allowlisted repository.
- **How is data integrity verified?** For example, digests, signatures, and provenance.
- **Which identity is permitted to access or execute?** For example, workload identities, service accounts, and least-privilege policies.

Never treat a successful artifact download as proof of trustworthiness. A successful download only confirms network reachability and read access; integrity, provenance, and security posture must be verified separately.

## 2. Common threats

Risks in the deployment supply chain commonly surface at these points:

| Risk point | Example | Impact |
| --- | --- | --- |
| Package repository | Publisher account takeover or package substitution | Builds fetch malicious dependencies |
| Container registry | Image tag overwritten or overly broad push permissions | Production runs a different image than tested |
| Dependency resolution | Package name confusion or dependency confusion | Pulls wrong package from an untrusted source |
| Download channel | Misconfigured TLS or untrusted mirrors | Artifacts tampered with or data exposed |
| Build runner | Shared runner with leftover workspace or compromised host | Leaks secrets, source code, and credentials |
| Deployment credential | Long-lived token with `cluster-admin` privileges | Attackers can alter environments |
| Cache/mirror | Poisoned cache or unverified digests | Stale or tampered artifacts distributed |
| Runtime platform | Compromised node or controller | Valid artifacts run inside an untrusted environment |

Some incidents occur without modifying application source code at all. For example, an attacker compromises a registry account and pushes a new image under the `latest` tag; the pipeline still pulls cleanly, yet production receives different content. This is why immutable artifact identifiers and signature/digest verification are essential.

## 3. Securing package repositories and container registries

Package repositories and container registries house the components used to build or run applications. Treat and govern them as critical production infrastructure.

### Partitioning and controlling package sources

- Use internal repositories or managed proxies for production dependencies.
- Separate approved package sources from experimental ones.
- Permit only approved publishers or service accounts to write packages.
- Scope package namespaces or projects by team and service.
- Prevent production pipelines from pulling dependencies arbitrarily from uncontrolled public sources.
- Store repository and mirror configurations under version control.
- Inspect new packages, ownership transfers, and packages with unusual origins.

For ecosystems supporting lockfiles, commit lockfiles and use deterministic install modes so builds resolve identical dependency versions. Lockfiles pin versions, yet do not by themselves prove a package is safe; still verify source, checksums, and policy.

### Read and write permissions

Separate pull and push permissions:

- Developers can pull required packages without implicitly holding publish rights for production packages.
- CI publishers may push only to repositories/projects owned by that pipeline.
- Deployment controllers need pull-only artifact access.
- Registry admin accounts are protected separately and reserved for administrative tasks.
- Never share one read/write credential across all pipelines.

Apply least privilege per repository, project, namespace, package name, and action. When a service only pulls images, its credentials must not allow pushing or deleting images.

### Immutability and retention

For released artifacts, enable policies preventing arbitrary overwrites or deletions. Tags like `stable`, `prod`, or `latest` may help humans, yet must not serve as the sole identifier in production manifests.

Prefer referencing images by digest:

~~~yaml
image: registry.example.com/orders-api@sha256:4d3f...full-digest
~~~

A digest uniquely identifies artifact content. If content changes, the digest changes. This guarantees deployments pull the exact tested image even if tags are moved to another image.

Retention policies must balance recovery needs with storage costs. Retain artifacts for releases still eligible for rollback while protecting corresponding manifests, signatures, and provenance. Never purge an image solely because its tag is no longer referenced if release records still depend on it.

## 4. Verifying integrity with digests and checksums

A checksum or digest is computed from artifact content using a cryptographic hash function. Upon download, systems recompute the digest and compare it against a value recorded at a trusted source.

Example:

~~~bash
sha256sum orders-api.tar
~~~

The result is meaningful only if the expected digest comes from a trusted source. If an attacker compromises a server hosting both the artifact and its checksum file, both can be altered together.

Bind digests to:

- Release ID and source commit.
- Build run ID and builder identity.
- Approved repository or registry.
- Test reports and security scan results.
- Signatures and provenance.
- Environments tested or deployed.

For container images, digest references pin pulled content. For package archives or binaries, store checksums in signed release manifests or trusted metadata stores.

Digests confirm content equivalence, not authorship or security quality. Pair them with signatures and policies to establish who built the artifact and whether it is authorized for release.

## 5. Artifact signing and signer verification

Digital signatures confirm an artifact or metadata was produced by the identity holding the signing key and remained unaltered after signing.

A signing and verification workflow must:

1. Identify authorized signer or workload identities.
2. Store private keys in an appropriate key management system, never inside repositories or images.
3. Sign artifacts or metadata bound to digests.
4. Store signatures and certificate/identity metadata alongside release records.
5. Verify signatures at publish, promotion, or admission before execution.
6. Confirm the signer is allowlisted and authorized to release for that service and environment.
7. Check certificate revocation or expiration per policy.

Not every valid signature is trustworthy. A package may carry a valid signature from an account not authorized to release to production. Policies must verify both the signature itself and the allowed identity, repository, project, source, and environment.

### Signing artifacts and signing provenance

You can sign artifacts directly or sign attestations/provenance describing how artifacts were built. For container images, digests typically link images to metadata. For packages, sign archives, manifests, or metadata using the ecosystem's mechanisms.

If an artifact is repackaged or modified after signing, its digest changes and the old signature no longer validates the new content. Every transformation must be recorded and produce new metadata/signatures per process.

## 6. Provenance and SBOMs

**Provenance** describes the origin and build process of an artifact—such as source repository, commit, builder, build parameters, and dependency references—answering where and how the artifact was created.

**SBOM (Software Bill of Materials)** inventories software components inside an artifact, such as libraries, packages, and versions. SBOMs aid vulnerability investigations, license reviews, and identifying affected artifacts when dependencies have issues.

Provenance and SBOMs do not replace scanning or testing. They supply data for policies and operators to evaluate artifacts.

A release record can link:

- Artifact digest.
- Source commit and repository.
- Builder identity and pipeline run.
- Provenance/attestation.
- SBOM.
- Test and scan results.
- Signature and signer identity.
- Approval/change record.

### Example policy

An admission policy may require:

- Images must come from an approved registry.
- Images must be referenced by digest.
- Signatures must be valid with allowlisted signers.
- Provenance must indicate an allowed repository and branch.
- Builds must originate from an authenticated builder identity.
- Artifacts must hold valid scan results within risk thresholds.

Exact conditions depend on technology and risk profile. Policies need dry-run/audit modes, denial reason logging, and time-bound exception handling.

## 7. Securing download channels and artifact transport

Artifacts traverse the Internet, VPNs, private networks, object storage, registry mirrors, or proxies. Download channels must preserve confidentiality when needed and integrity in all cases.

Core principles:

- Use HTTPS/TLS when connecting to repositories, registries, and object storage.
- Verify hostnames, certificate chains, and certificate validity windows.
- Never disable certificate verification to work around connection errors.
- Use private endpoints or private networks when security and architecture permit.
- Restrict runner and cluster egress to approved hosts.
- Authenticate both downloads and uploads.
- Verify content post-download using digests and signatures.
- Protect credentials in transit and keep them out of URLs and logs.

TLS protects transport between two endpoints, not server-side content integrity. If a registry is compromised, TLS still delivers malicious payloads encrypted over the wire. Combine TLS with digest and provenance verification.

### Proxies, mirrors, and caches

Mirrors cut latency and reduce external repository dependency. However, mirrors become part of the trust chain:

- Sync solely from authenticated sources.
- Verify digests or signatures after mirroring.
- Retain metadata on upstream origin and sync timestamps.
- Prevent clients from arbitrarily overwriting caches.
- Maintain retention rules and purge revoked artifacts.
- Monitor sync lag to avoid unintentionally serving stale versions.

Caches require proper keying and partitioning. Shared caches across tenants or projects can leak private packages or serve wrong content if misconfigured.

## 8. Securing CI runners and build environments

CI runners execute repository code, run build scripts, and frequently hold access to source, dependencies, registries, or secrets. Runners are therefore high-value targets.

### Ephemeral and isolated runners

For untrusted workloads such as forked pull requests or unreviewed branches:

- Prefer ephemeral runners provisioned fresh per job or job group.
- Destroy workspaces and environments once jobs exit.
- Never share hosts or filesystems across jobs of differing trust levels.
- Run sandboxed containers/VMs with minimal privileges.
- Disable privileged mode unless strictly justified.
- Avoid mounting Docker sockets or host filesystems.
- Separate build runners from production deploy runners.
- Restrict network egress and metadata service access.

Long-lived runners can retain leftover workspaces, tokens, or processes across jobs. If persistent runners are unavoidable, enforce strict reset, patching, monitoring, and isolation controls.

### Protecting pipeline definitions

Pipeline YAML and build scripts are executable code. You must:

- Review pipeline changes with the same rigor as application code.
- Protect branches and pipeline configuration files.
- Restrict who can alter runner labels, secret mappings, or deployment commands.
- Never supply production secrets to jobs triggered by untrusted pull requests.
- Pin actions, plugins, and tools by version or digest as appropriate.
- Restrict scripts that curl and execute code from unknown URLs.
- Record runner identity, job ID, and source revision.

### Secrets on runners

Issue secrets only to jobs needing them, only when needed, and with short lifetimes. Prefer OIDC/workload identity to exchange for temporary tokens rather than storing long-lived access keys.

Keep secrets out of command lines, artifacts, caches, and logs. Log masking is only a safeguard and cannot guarantee every encoded or transformed variant is hidden. Design workflows so secrets are never printed in the first place.

## 9. Securing deployment controllers and execution platforms

Deployment controllers, GitOps agents, or release runners can alter workloads in target environments. If compromised, attackers can deploy unauthorized images, tamper with configurations, or read secrets.

Required controls:

- Run controllers under dedicated service accounts.
- Scope RBAC strictly to managed namespaces and resources.
- Never grant `cluster-admin` by default.
- Protect tokens and credentials used to read repositories or registries.
- Pin and verify controller images.
- Upgrade controllers via tested processes.
- Restrict network egress/ingress to required endpoints.
- Audit resource modifications and sync operations.
- Separate platform administration privileges from application deploy permissions.

In Kubernetes, inspect permissions to create Pods, edit Deployments, run privileged containers, mount `hostPath`, use `hostNetwork`, and access service account tokens. A pipeline updating Deployments in the `orders` namespace must not have rights to edit admission policies or secrets across other namespaces.

## 10. Admission policies and pre-execution checks

Admission controls block non-compliant workloads before creation or modification inside a cluster.

A deployment security policy may verify:

- Images come from approved registries.
- Images are pinned by digest.
- Signatures and provenance satisfy requirements.
- Containers are non-privileged unless exempted.
- Sensitive `hostPath` mounts outside policy are blocked.
- Security contexts enforce non-root users where appropriate.
- Linux capabilities are dropped/restricted.
- Resource requests and limits meet standards.
- Secrets reference approved managed sources.
- Namespaces and service accounts stay within scope.

Roll out admission policies in phases:

1. Audit/report mode to uncover existing non-compliant workloads.
2. Remediate manifests and guide teams.
3. Enforce explicit policies.
4. Govern exceptions with owners, justifications, expirations, and reviews.
5. Monitor policy denials to catch unexpected changes.

Turning on strict enforcement abruptly in a cluster with legacy workloads can block valid deployments. Inventory and test before broad enforcement.

## 11. Controlling runtime execution privileges and workload identities

Even a valid artifact can cause harm if executed with excessive privileges. Execution platform security must constrain process privileges after container startup.

Key principles:

- Run processes as non-privileged users whenever possible.
- Grant only necessary Linux capabilities.
- Avoid privileged containers and host namespaces.
- Use read-only root filesystems where supported by the application.
- Bound CPU, memory, and ephemeral storage.
- Apply seccomp, AppArmor, or SELinux profiles per platform.
- Restrict service account tokens and RBAC permissions.
- Enforce network policies limiting connections to dependencies.
- Keep unnecessary secrets out of containers.
- Update base images and runtimes per policy.

Bind workload identities to service accounts or workload identities with exact resource permissions. Avoid embedding static cloud access keys inside images or manifests.

## 12. Artifact promotion and multi-stage verification

Verify artifacts at key checkpoints:

| Stage | Checks |
| --- | --- |
| Post-build | Digest, build identity, source commit, tests, and scan results |
| Pre-publish | Signature/provenance, target repository, and publisher permissions |
| Post-upload | Registry digest matches build digest; metadata saved |
| Pre-staging | Valid source, signer, policy, and target |
| Pre-production | Identical tested digest, approval, and matching config revision |
| Admission/runtime | Registry allowlist, signature policy, and security context |
| Post-deployment | Release ID, running image digest, and workload identity match |

Re-verifying across stages is not wasteful duplication. Each stage crosses a different trust boundary: artifacts can be deleted, re-tagged, mis-mirrored, or mis-referenced. Verifying digests and metadata at point of use catches discrepancies before execution.

## 13. Monitoring and responding to suspect artifacts or sources

If a package, image, signer, or runner shows signs of compromise, remediate both the issuing source and already-distributed artifacts.

Response steps may include:

1. Identify affected packages/images/versions/digests and timeframe.
2. Pause publishing or promotion from the suspected source.
3. Revoke associated tokens, keys, or credentials per procedure.
4. Mark affected artifacts disallowed; update policy/admission rules to block revoked digests or signers.
5. Locate workloads that pulled or are running affected artifacts.
6. Inspect logs, provenance, SBOMs, pipeline runs, and access history.
7. Rebuild from verified source and dependencies, or promote a clean verified artifact.
8. Deploy the replacement and verify via real access paths.
9. Check for potentially exposed secrets and rotate within blast radius.
10. Record evidence, timestamps, decisions, and corrective actions.

Do not simply delete a tag or package from the registry and consider the incident closed. Artifacts may persist in caches, mirrors, node image caches, or backups. Identify everywhere the artifact landed and block re-execution.

## 14. Example: protecting the orders API from build to production

A team releases the orders API via container images:

1. Source code merges through reviewed pull requests.
2. CI runs on ephemeral runners with no production secrets in build jobs.
3. Dependencies pull from internal repositories governed by lockfiles and policy.
4. Build produces image digest `D`.
5. CI runs tests, scans, and generates provenance/SBOM bound to `D`.
6. Builder identity is verified; the artifact is signed.
7. Publisher holds push permissions solely for the `orders-api` repository, with no registry admin rights.
8. The image is stored in an immutable registry; staging manifests reference `D`.
9. GitOps controller uses pull-only rights to fetch `D`; admission policies check registry, digest, and signature.
10. Once staging passes, the exact digest `D` promotes to production via reviewed configuration changes.
11. Runtime runs containers with a non-privileged user, resource limits, and a minimally scoped service account.
12. Release records store digest, signer, provenance, config revision, and verification results.

If a build runner is later found compromised, the team traces artifacts produced by that runner via builder identity and provenance, blocks the affected signer or pipeline runs, and audits promoted releases.

## 15. Common mistakes

**Using mutable tags as production identifiers:** tags can be overwritten, causing environments to run untested content. Use immutable digests.

**Assuming TLS proves artifact safety:** TLS secures transport, not artifact provenance or quality. Combine digests, signatures, and provenance.

**Granting all pipelines push and delete registry rights:** leaked credentials can alter or erase artifacts. Separate pull, push, and admin permissions.

**Sharing runners between untrusted PRs and production deploys:** untrusted code can access leftover workspaces or credentials. Isolate runners and separate trust tiers.

**Storing long-lived secrets in pipeline variables:** secrets can leak via logs or malicious jobs. Prefer short-lived per-job tokens.

**Trusting signatures without checking the signer:** packages may be signed by identities unauthorized for that service or environment. Verify identity and policy.

**Overlooking mirrors and caches:** misconfigured mirrors or poisoned caches distribute unintended content. Verify digests and sync origins.

**Granting cluster-admin to deployment controllers:** a bug in the controller or repository can impact the whole cluster. Use minimal RBAC.

**Scanning only at build time:** artifacts can be reused months later after new vulnerabilities emerge. Monitor SBOMs and re-evaluate deployed artifacts.

**Deleting artifacts immediately after release:** destroys rollback capability and forensic evidence. Set retention aligned with release lifecycles and recovery needs.

## 16. Package repository, download channel, and execution platform checklist

- [ ] Packages and images are fetched only from approved repositories/registries.
- [ ] Dependencies pin versions and origins; lockfiles are reviewed.
- [ ] Pull, push, delete, and admin permissions are separated.
- [ ] Release artifacts use immutable digests and appropriate retention.
- [ ] Digests are verified after downloading or mirroring.
- [ ] Signatures and signer identities are validated per policy.
- [ ] Provenance links artifacts to source, builder, and pipeline runs.
- [ ] SBOMs and scan results are stored and queryable by digest.
- [ ] Download channels enforce TLS with certificate verification.
- [ ] Proxies, mirrors, and caches have explicit sync sources, permissions, and auditing.
- [ ] Runners are isolated, preferably ephemeral, and never share trust boundaries.
- [ ] Secrets are supplied only to jobs needing them, preferring workload identity/short-lived tokens.
- [ ] Deployment controllers hold minimal RBAC and verified images.
- [ ] Admission policies check registry, digest, signature, and security context.
- [ ] Runtime enforces least privilege, network policies, and resource limits.
- [ ] Procedures exist to revoke signers/artifacts and locate affected workloads.
- [ ] Release records link digest, provenance, approval, config revision, and verification outcomes.

## Conclusion

Securing package repositories, download channels, and execution platforms requires preserving a continuous chain of trust from source and dependencies to artifacts, registries, runners, controllers, and runtime. Digests verify content identity; signatures and provenance verify origin; TLS protects transport; least privilege and runner isolation contain blast radius if any component is compromised. Applying these controls across build, promotion, and execution lets deployment teams know clearly which artifacts are authorized to run, who built them, and which environments received them.
