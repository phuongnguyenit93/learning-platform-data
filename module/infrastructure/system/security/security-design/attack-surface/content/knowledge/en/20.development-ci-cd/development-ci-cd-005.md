# Artifact repository

An artifact repository is a system for storing, managing, and distributing software outputs such as packages, libraries, binaries, container images, charts, plugins, firmware, or deployment bundles. Repositories may be self-managed services, cloud-managed platforms, registries integrated into Git systems, or proxy caches connected to public repositories. In the development lifecycle, it is the intersection of source code, build pipelines, development teams, testing systems, and deployment environments.

Artifact repositories are a critical part of the development and CI/CD attack surface because artifacts stored here can be installed or deployed with high privileges. If an attacker writes a package into an internal namespace, replaces a released image, steals pipeline credentials, or poisons a proxy cache, malicious code can propagate from a single build to numerous applications and environments. Conversely, overly broad read permissions can expose internal packages, source maps, debug symbols, metadata, or binaries containing sensitive information.

A repository must be treated as a trust boundary in the software supply chain. Controls extend beyond usernames/passwords or registry URLs to include namespace ownership, publish/consume/delete permissions, version immutability, signature and provenance verification, SBOMs, vulnerability checks, upstream management, retention, replication, auditing, and artifact revocation processes. Even a scanned package can subsequently be replaced if tags or versions are mutable; a valid signature does not automatically prove source safety if the pipeline or signing identity has been compromised.

This lesson guides you through inventorying artifact repositories, classifying repositories and namespaces, protecting publish/pull/admin permissions, preventing dependency confusion and typosquatting, controlling proxy caches and upstreams, verifying digests/signatures/provenance, managing SBOMs and vulnerability scans, protecting CI/CD identities, establishing immutable releases and promotions, and monitoring and testing within an approved scope.

## Learning objectives

After this lesson, you can:

- Explain the role of artifact repositories in the software supply chain and attack surface.
- Distinguish package registries, binary repositories, OCI/container registries, chart repositories, and generic artifact stores.
- Inventory repositories, namespaces, packages, images, owners, endpoints, and upstreams.
- Design separate authentication/authorization for publishers, consumers, operators, and administrators.
- Restrict publish, overwrite, delete, promote, and administrative permissions.
- Prevent dependency confusion, typosquatting, and package substitution.
- Establish immutable versions, digest pinning, and controlled release promotion.
- Verify artifact signatures, provenance, SBOMs, and build origins.
- Combine malware/vulnerability scanning with policy gates and quarantine.
- Protect CI/CD credentials, workload identities, caches, replication, and retention.
- Design audits, alerts, incident response, and controlled tests for repositories.

## 1. Artifact repositories in the software supply chain

Artifact repositories store build outputs or packages and serve them to consumers. Producers may be developer workstations, CI runners, release pipelines, or centralized build systems. Consumers may be testing pipelines, deployment controllers, clusters, package managers, developer workstations, or customers.

Reference flow:

~~~mermaid
flowchart LR
    S[Source repository] --> B[Build pipeline]
    B --> T[Test and scan]
    T --> A[Artifact repository]
    A --> P[Promotion / release]
    P --> D[Deployment environments]
    U[Approved upstream registries] --> C[Proxy cache]
    C --> A
    I[Identity and access policy] --> B
    I --> A
    V[Signature / provenance / SBOM] --> A
    O[Audit and monitoring] <-->|Events| A
~~~

A repository may store internal artifacts, proxy-cache external packages, or both. An artifact may be copied or promoted across development, staging, and production repositories. Every copy, re-tag, or repackaging step must preserve links to the original digest, build source, and initial verification evidence.

### 1.1. Common repository types

| Type | Examples | Risks to control |
|---|---|---|
| Language package registry | npm, PyPI, Maven, NuGet, RubyGems | Package substitution, dependency confusion, install scripts |
| Binary repository | JAR, ZIP, DLL, executables, firmware | Artifact overwrite, malware, unclear provenance |
| OCI/container registry | Container images, OCI artifacts | Mutable tags, image poisoning, base image risks |
| Helm/chart repository | Helm charts, OCI charts | Altered templates, unsafe image references |
| Generic artifact store | Build outputs, archives, release bundles | Inconsistent access controls and metadata |
| Plugin/extension registry | IDE plugins, CI actions, integration plugins | Code executing with host privileges |
| Model/ML artifact store | Model weights, tokenizers, runtime bundles | Model substitution, unsafe deserialization, data provenance |

A single platform can provide multiple repository types under one domain. Inventory by individual repository/namespace and protocol rather than treating the entire system as one warehouse.

### 1.2. Repositories as trust boundaries

Repositories determine which packages are distributed to builds and deployments. Publish or promote permissions can impact many downstream consumers. Therefore, clearly separate:

- Who can create repositories and namespaces?
- Who can publish new artifacts?
- Who can overwrite or delete versions?
- Who can promote artifacts to release channels?
- Who can read internal packages?
- Who can configure upstreams/proxies?
- Who can modify retention, replication, or signing policies?
- Which digests, signatures, and provenance do consumers verify?

## 2. Artifact inventory and ownership

The inventory is the foundation for knowing which artifacts are trusted, who is responsible, and which consumers depend on them.

Fields to record:

| Group | Fields |
|---|---|
| Repository | ID, name, type, URL, region, environment |
| Ownership | Business owner, maintainer, platform owner, escalation |
| Namespace | Organization, project, scope, group, package prefix |
| Artifact | Name, version, digest, media type, size |
| Source | Source repository, commit, branch/tag, build ID |
| Build | Builder identity, pipeline, runner image, toolchain |
| Provenance | Attestation, signer, signature verification status |
| SBOM | Format, version, subject digest, generation source |
| Security | Scan status, policy result, exceptions, quarantine |
| Access | Publishers, consumers, admins, token/service identities |
| Upstream | Proxy source, allowed registries, cache policy |
| Lifecycle | Created, promoted, deprecated, revoked, retained |
| Deployment | Environments and workloads consuming the artifact |
| Audit | Publish, overwrite, delete, promote, permission changes |

Do not store passwords, access tokens, or private keys in the inventory. Store only principal references, secret references, key IDs, signature identities, and links to properly access-controlled evidence.

### 2.1. Identifying out-of-inventory artifacts

Artifacts may be fetched directly from the Internet, personal registries, Git releases, object storage, or unmanaged proxies. Reconcile:

- Repository catalogs and APIs.
- Build/deploy configurations.
- Lockfiles and dependency manifests.
- Container image references in manifests.
- CI runner caches and package caches.
- Kubernetes workload image inventories.
- IaC and release pipelines.
- DNS, firewall, proxy, and egress logs.
- Developer workstation configurations.
- Cloud accounts/projects and object storage.

Do not delete unowned repositories or packages before verifying consumers, retention, backups, and release dependencies. Legacy artifacts may still be used by un-upgraded systems.

### 2.2. Namespace ownership

Namespaces, groups, or package scopes must have clear owners. Avoid shared namespaces lacking naming allocation rules. For internal packages, use organization-controlled scopes or prefixes and configure package managers to prioritize internal sources properly. Review ownership when teams rename, dissolve, or hand over services.

## 3. Repository endpoints and network exposure

Repositories may expose multiple endpoints: package download, upload/publish, OCI registry API, token service, web UI, admin API, metadata, replication, and storage backends. Not all endpoints need access from the same network.

### 3.1. Endpoint classification

- Consumer endpoint: downloads packages/images.
- Publisher endpoint: uploads or pushes artifacts.
- Authentication/token endpoint: issues or verifies credentials.
- Web UI/search API: queries metadata and packages.
- Administration API: creates repositories, modifies ACLs, retention, and upstreams.
- Replication endpoint: synchronizes artifacts across regions or sites.
- Storage endpoint: object/blob backend.
- Webhook/event endpoint: notifies publish, scan, or promotion events.

### 3.2. Network segmentation

- Prefer private endpoints or private networks for internal repositories.
- Restrict upload/publish to approved CI runners or publisher identities.
- Separate consumer/download paths from the administration plane where supported.
- Restrict egress from build runners to permitted registries/upstreams.
- Control DNS, proxies, firewalls, VPCs/VNets, and peering.
- Do not expose storage backends directly if consumers only need repository APIs.
- Protect webhook receivers and verify event signatures.
- Monitor public endpoints, IPs, ports, and certificate changes.

Private networks reduce external reachability but do not replace authentication. Compromised internal workloads can still access repositories if identities and ACLs allow it.

### 3.3. TLS and certificates

Use HTTPS/TLS for uploads, downloads, token exchanges, and replication. Clients must verify certificate chains and hostnames. For highly privileged publishers or replication services, consider mTLS or workload identities. Do not disable certificate validation to resolve connection errors. Monitor certificate expiries, CA rotations, and TLS termination at proxies.

## 4. Authentication and identity

Each actor needs a dedicated identity matched to its function. Do not share one admin token across developers, CI pipelines, deployment controllers, and automation.

Common principals:

- Developer: reads internal packages and publishes within granted scopes.
- CI publisher: publishes build outputs to development repositories.
- Release promoter: promotes verified digests.
- Deployment consumer: pulls approved artifacts.
- Repository operator: manages configurations, quotas, and retention.
- Security scanner: reads artifacts and writes scan results.
- Replication service: synchronizes artifacts per policy.
- Break-glass administrator: handles incidents under special procedures.

### 4.1. Workload identities

Prefer OIDC federation or workload identities for CI/CD when supported by the platform. Tokens should be short-lived and bound to verified repositories, projects, branches/tags, or workflows. Avoid long-lived access keys in pipelines when dynamic credential issuance is available.

Identity constraints may include:

- Source repository/project.
- Organization/workspace.
- Branch or protected tag.
- Workflow identity and environment.
- Token audience.
- Target repository/namespace.
- Lifetime and specific permissions.

Do not rely solely on workflow names or environment variables that jobs can alter themselves. Verify claims from the identity provider and repository policies.

### 4.2. Credential lifecycle

- Separate credentials by pipeline, environment, and repository.
- Store secrets in secret managers or protected CI secret stores.
- Do not include tokens in URLs, command outputs, or build logs.
- Mask secrets and restrict debug logging.
- Rotate and revoke when runners, developers, or integrations are compromised.
- Check token expiries and active permissions.
- Identify owners and revocation procedures for old credentials.
- Do not reuse developer passwords for automation.

### 4.3. MFA and privileged identities

Admins and high-privilege publishers require strong authentication, MFA, or SSO per platform capabilities. Use just-in-time privileges for changing ACLs, upstreams, retention, and deletions. Break-glass accounts must be protected separately, monitored, and reviewed after every use.

## 5. Authorization and privilege separation

Repositories typically support permissions by repository, namespace, package, or action. Permission design must follow least privilege.

### 5.1. Action-based permissions

Separate permissions:

- Read/list/download.
- Publish/upload.
- Overwrite/replace.
- Delete/yank/unpublish.
- Promote/copy/re-tag.
- Manage metadata/signatures/attestations.
- Configure proxies/upstreams.
- Manage users/ACLs.
- Administer repositories/storage.
- Read audit logs and scan reports.

A consumer that only pulls should not have publish permissions. CI publishers should not have permission to delete releases. Scanners need to read artifacts and write scan results, not alter ACLs or change upstreams.

### 5.2. Reference permission matrix

| Principal | Read | Publish | Promote | Delete | Admin |
|---|---:|---:|---:|---:|---:|
| Developer | Per project | Dev namespace | Not by default | No | No |
| CI publisher | Yes | Build namespace | Not by default | No | No |
| Release promoter | Yes | Release namespace via workflow | Yes | No | No |
| Deployment identity | Yes, artifact allowlist | No | No | No | No |
| Security scanner | Yes | Scan metadata only | No | No | No |
| Repository operator | Per duty | Not by default | Per procedure | Controlled | Limited |
| Break-glass admin | Per incident | With approval | With approval | With approval | Privileged/audited |

Actual permission names differ across products. Map provider permissions to equivalent actions, including permissions inherited from organizations, projects, groups, and token scopes.

### 5.3. Wildcards and inherited permissions

Audit wildcards such as read/write across all repositories, organization-wide admin rights, or broad-scope tokens. Check permissions inherited from groups and default permissions of new repositories. Every new namespace must start with a safe policy, not default to public or writable by all developers.

## 6. Package namespaces and dependency confusion

Dependency confusion occurs when a package manager mistakenly downloads a package from a public source instead of an internal package with the same name or scope. Attackers can register matching or unregistered internal package names on public registries. Typosquatting uses names similar to popular packages to deceive developers or pipelines.

### 6.1. Root causes

- Internal packages use names without dedicated namespaces.
- Package managers search multiple registries without explicit source priority.
- Lockfiles do not pin sources or integrity.
- Pipelines have broad access to public registries.
- Internal namespaces are unclaimed or unprotected.
- Developers install packages closely resembling intended names.
- Build scripts fetch dependencies directly from unmanaged URLs.

### 6.2. Preventive controls

- Use internal namespaces/scopes with clear ownership.
- Claim and protect critical package names on appropriate registries.
- Configure registry sources by scope, project, or repository.
- Prefer managed proxy repositories.
- Use lockfiles and integrity hashes.
- Review new package names/versions and dependency changes.
- Block unapproved packages in critical pipelines.
- Monitor new package names, maintainer changes, and unusual releases.
- Do not rely on implicit registry search order in package managers.

### 6.3. Lockfiles and source pinning

Lockfiles pin versions and often record integrity/source metadata, though semantics vary across package managers. Check whether lockfiles are bypassed, regenerated outside pipelines, or modified without review. Pin dependencies by version and integrity; for containers/base images, prefer digests over mutable tags.

## 7. Proxy repositories and upstream control

Proxy repositories cache packages from upstreams to reduce load and control sources. Proxies are also critical trust points: if an upstream is untrusted or a proxy cache is poisoned, many consumers may receive malicious artifacts.

### 7.1. Upstream allowlists

- Configure only approved registries/upstreams.
- Restrict direct egress from developers and CI to public registries if required by policy.
- Separate proxy repositories by ecosystem and trust level.
- Verify upstream TLS and hostnames.
- Monitor redirects and endpoint changes.
- Audit who can add/edit upstreams.
- Monitor cache misses, new packages, and metadata changes.
- Do not allow consumers to select arbitrary upstream URLs.

### 7.2. Cache poisoning and package substitution

Cache poisoning can happen when a proxy stores malicious packages or metadata from untrusted sources, when cache keys/namespaces are improperly segregated, or when attackers alter upstream responses. Verify checksums/integrity, origins, versions, and metadata; do not trust a package solely because it resides in an internal cache.

### 7.3. Cache policies

Define TTLs, negative caching, metadata refresh, and behavior when upstreams are unavailable. Verified versions should be stored with digests and evidence; if an upstream returns different content for the same version, detect and quarantine it. Avoid automatically replacing already-released artifacts.

## 8. Immutability and version lifecycle

A release version should point to immutable content. If the same package/version or image tag can be overwritten, consumers may receive different content in subsequent builds/deployments.

### 8.1. Immutable releases

- Prohibit overwriting released versions.
- Prohibit republishing identical coordinates with different content.
- Enable immutable tags or retention locks if supported by the platform.
- Use digests/content hashes as content identifiers.
- Separate snapshot/dev versions from release versions.
- Require approvals for deletes/yanks.
- Retain promotion history and actor records.
- Detect digest changes for published coordinates.

### 8.2. Versions and tags

SemVer or version naming helps manage compatibility, but does not guarantee content immutability. Container tags such as `latest`, `stable`, or `prod` can point to different images over time. Production deployments should pin image digests, e.g., `registry.example/app@sha256:<digest>`, and record approved digests.

Do not delete tags or versions actively used for deployment/rollback without impact assessment. Deletion can break reproducibility and recovery.

### 8.3. Promotion instead of rebuilding

Ideally, build an artifact once, scan and sign it, and then promote the identical digest across repositories/environments. Rebuilding per environment can yield different binaries even from identical source commits. If rebuilding is unavoidable, verify provenance and equivalence per policy.

## 9. Artifact integrity, checksums, and digests

A digest is a hash-based content identifier. Consumers can use digests to verify exact bytes that were inspected or approved. Digests do not prove origin or safety on their own; they must be bound to trusted provenance/signatures.

Requirements:

- Compute or verify digests upon upload/download.
- Store digests in release records.
- Use digests for deployment pinning.
- Compare digests before/after replication and promotion.
- Do not use filenames or tags as proof of integrity.
- Address collisions using supported modern hash algorithms.
- Retain manifest/index digests and platform-specific image digests where needed.
- Audit changes to metadata bound to digests.

For multi-architecture OCI images, an index digest may reference multiple platform-specific manifests. Clearly specify the pinned digest and whether signature verification policies apply to the index, child manifests, or both.

## 10. Signatures and artifact verification

Artifact signing enables consumers to verify an artifact was signed by a trusted identity and has not changed since signing. Signatures must be verified prior to promotion or deployment.

### 10.1. Signing identities

- Use dedicated signing identities for release workflows.
- Protect private keys in KMS/HSM or signing services where appropriate.
- Prefer keyless signing with OIDC workload identities if supported by the platform.
- Bind signers to repositories, workflows, refs, and environments.
- Monitor certificate validity, issuers, and identity claims.
- Rotate/revoke keys or trust policies upon compromise.
- Do not allow developers to arbitrarily sign production artifacts with release keys.

### 10.2. Verification policies

Consumers must verify:

- Signature is valid for the artifact digest.
- Signer identity matches the organization/repository/workflow.
- Issuer and certificate chain are trusted.
- Artifact subject/digest matches deployed content.
- Provenance/attestations meet policy.
- Signature is not revoked or policy-denied.
- Artifact was not modified after signing.

Do not accept just any valid signature. An attacker may sign with an unauthorized key or identity. Policies must check specific identities and build conditions.

### 10.3. Cosign/Sigstore reference

For OCI images, a workflow can use Cosign/Sigstore to sign and verify image digests. Illustrative commands:

~~~bash
cosign sign --key <kms-or-managed-key-reference> registry.example.com/team/app@sha256:<digest>
cosign verify --key cosign.pub registry.example.com/team/app@sha256:<digest>
~~~

This illustrates the signing/verification flow; production requires managing key/trust roots, identities, transparency logs, and verification policies. Do not pass private keys or tokens directly on the command line or in logs.

## 11. Build provenance and attestations

Provenance describes how an artifact was built: source, builder, build process, parameters, dependencies, and timestamps. Attestations are signed or protected evidence allowing consumers to verify these claims.

### 11.1. Required provenance

- Artifact subject and digest.
- Source repository and immutable commit.
- Build definition/workflow identity.
- Builder image/toolchain and version.
- Sanitized build parameters and environment.
- Dependency resolution and lockfile reference.
- Build invocation ID and timestamp.
- Policy-required test/scan evidence.
- Signer identity and verification reference.

Do not include secrets, tokens, or sensitive build environments in attestations. Provenance is only as trustworthy as the protected builder identity and pipeline; an attacker controlling the builder can generate valid attestations for malicious artifacts.

### 11.2. SLSA and in-toto

SLSA provides a framework for build integrity and provenance levels; in-toto describes supply chain steps and attestations. They help standardize evidence, but do not replace threat modeling or policy. Verify the actual level/statements produced and verified by the pipeline rather than merely labeling something "SLSA compliant".

### 11.3. Verify at deploy time

Deployment policies should verify provenance immediately prior to deployment, even if the artifact was previously scanned. Artifacts can be copied, re-tagged, or substituted; verify by digest and signer identity to close time-of-check/time-of-use gaps.

## 12. SBOMs and dependency transparency

An SBOM lists components/dependencies contained within an artifact. It supports vulnerability management, license reviews, and incident response. SBOMs can be generated in SPDX or CycloneDX formats.

Requirements:

- Bind SBOMs to the exact artifact digest.
- Record generating tool/version and timestamp.
- Protect SBOM integrity and provenance.
- Update SBOMs when artifacts are rebuilt.
- Distinguish direct vs. transitive dependencies.
- Track packages/versions/licenses and origins.
- Do not publish internal SBOMs publicly if they could disclose sensitive components.
- Use SBOMs for vulnerability matching and incident impact analysis.

SBOMs do not guarantee artifacts are vulnerability-free. They can omit components, contain inaccurate metadata, or fail to reflect runtime behavior. Combine with scanning, provenance, and runtime inventories.

## 13. Vulnerability scanning and malware detection

Artifacts must be checked before release and monitored post-publication. Vulnerability databases evolve over time; an artifact safe at release may become vulnerable when new CVEs emerge.

### 13.1. Inspection layers

- Package dependency vulnerabilities.
- Container OS/package vulnerabilities.
- Malware, trojans, and suspicious binaries.
- Secret scanning inside archives or source bundles.
- License/policy compliance.
- Misconfigurations in images/charts.
- SBOM generation and validation.
- Signature/provenance verification.
- File types, archive structures, and size limits.
- Runtime behavior or sandbox analysis where appropriate.

### 13.2. Scan policies

Define severity thresholds, exploitability, reachability, exception owners, and expiries. Do not block purely on CVSS scores while ignoring exploitability/context; likewise, do not automatically ignore CVEs merely because a package is marked low risk. Exceptions require rationale, compensating controls, owners, and expiration dates.

### 13.3. Quarantine

Artifacts showing malware indicators, signature mismatches, invalid provenance, or policy failures must be quarantined or blocked from consumer access. Quarantine must preserve evidence and audit trails, restrict read access, and prevent promotion. Maintain a false-positive review and verified release process.

Do not immediately delete evidence upon detection. Retain digests, sources, build IDs, scan reports, and access histories per incident policy.

## 14. Dependency lifecycle and package install behavior

Some package managers execute scripts or plugins during install/build. Examples include lifecycle scripts, build plugins, compiler plugins, or package hooks that can run with CI runner privileges.

Requirements:

- Review new packages and maintainer/version changes.
- Restrict install scripts if supported by the ecosystem.
- Run builds in sandboxes/ephemeral runners.
- Do not grant production secrets to dependency resolution/install steps.
- Restrict network egress of build jobs.
- Pin dependencies and verify integrity.
- Cache verified packages.
- Scan package archives and dependency trees.
- Separate dependency update bots from release credentials.
- Control plugins/actions/extensions used.

A dependency can execute code before unit tests or security scans finish. Therefore, runners must be treated as environments capable of executing untrusted code and must not hold unnecessary credentials.

## 15. CI/CD pipelines and publisher permissions

CI pipelines are typically the primary publishers. If a pipeline or runner is compromised, attackers can publish malicious artifacts with legitimate privileges.

### 15.1. Separating build, sign, and publish

- Build jobs do not need repository delete/admin permissions.
- Scan jobs only read artifacts and write scan results.
- Signing jobs only sign digests passing policy.
- Release promoters only promote signed/scanned artifacts.
- Deployment identities only pull approved artifacts.
- Separate trust between fork pull requests and protected branches.
- Do not execute untrusted code in jobs holding release secrets.
- Use ephemeral runners and clean up workspaces after jobs.
- Protect pipeline definitions and reusable workflows.

### 15.2. OIDC federation

If the CI provider supports OIDC, issue short-lived tokens to repositories based on workflow claims. Bind audience, repository, branch/tag, and environment. Do not issue publisher tokens to every workflow in the organization. Verify that protected environment approvals and branch protections are actually enforced.

### 15.3. Build environments

- Pin builder images and toolchain versions.
- Restrict privileged containers and host mounts.
- Protect caches across trust domains.
- Prevent untrusted pull requests from reading out-of-scope caches containing artifacts/private packages.
- Restrict network egress and DNS.
- Disable debug logs that may print secrets.
- Monitor runner image and dependency changes.
- Record build ID, source commit, and identity in provenance.

## 16. Artifact promotion and release channels

Promotion moves verified artifacts from one repository/channel to another. Do not rebuild or re-fetch from upstream during promotion.

Reference workflow:

1. Build artifact from an identified commit.
2. Generate digest and SBOM.
3. Run tests, vulnerability scans, and policy checks.
4. Generate provenance/attestation.
5. Sign digest using an approved signing identity.
6. Publish to development/staging repository.
7. Verify signature, provenance, and scan evidence.
8. Promote identical digest to release repository.
9. Deployment pins digest and verifies policy at deploy time.
10. Record release record, actor, approval, and destination.

### 16.1. Release approvals

Approvals must bind to specific artifact digests and evidence. Do not approve merely a package name or mutable tag. If the artifact digest changes, prior approval is void.

### 16.2. Rollbacks

Retain approved versions available for redeployment per retention policy. Rollbacks must use verified digests, not pull a mutable `previous` tag. If an artifact is revoked due to compromise, roll back to a different evaluated digest.

## 17. Container registries and OCI artifacts

Container registries store image manifests, layer blobs, indexes, and related OCI artifacts such as signatures, SBOMs, or attestations. Pull/push permissions typically apply per repository or namespace.

Requirements:

- Pin images by digest in deployments.
- Protect release tags against overwrites.
- Restrict pushes per repository.
- Scan base images and application layers.
- Verify signatures/provenance prior to deploy.
- Inspect multi-arch manifests and platform child digests.
- Manage retention for untagged layers and manifests.
- Do not make internal registries public without justification.
- Inspect image pull secrets and workload identities.
- Audit pushes, deletes, tag mutations, and replication.

Tags such as `latest`, `stable`, or `prod` are mutable reference names; digests identify specific content. Do not rely on tags alone to prove an artifact is approved.

### 17.1. Base images

Use base images from approved sources, pin digests, and update per process. Even popular base images can contain outdated packages or be compromised. Record base image digests in provenance/SBOMs to identify affected images during CVEs or incidents.

## 18. Repository replication, backup, and retention

Replication improves multi-region/site availability, but can propagate malicious artifacts or bad metadata. Backups enable recovery after errors or accidental deletion; apply appropriate privilege separation and retention.

Controls:

- Replicate only approved repositories/namespaces.
- Compare digests after replication.
- Keep signatures, provenance, and SBOMs attached to artifacts.
- Encrypt storage and replication traffic.
- Restrict replication identity permissions.
- Monitor replication lag and failures.
- Maintain immutable backups or versioned storage where supported.
- Control retention and legal holds.
- Verify deletion propagation and artifact revocation.
- Test restores and verify digests/evidence post-restore.

Do not treat replicas as independent backups if deletion or ransomware can propagate across both. Do not automatically replicate all namespaces across regions if data residency or access boundaries differ.

## 19. Metadata, package APIs, and archive handling

Repository APIs return metadata, package manifests, download URLs, redirects, and file listings. Malformed metadata can route consumers to different artifacts or expose internal information.

Requirements:

- Validate redirects and download hosts.
- Do not include credentials in URL query strings.
- Control metadata edits and package deprecation.
- Limit archive sizes, file counts, and compression ratios.
- Check for path traversal during archive extraction.
- Do not automatically execute binaries/scripts during indexing or scanning.
- Validate MIME/content types and file extensions.
- Do not trust publisher-supplied filenames.
- Isolate files of unknown types.
- Protect API pagination, search, and download quotas.

Consumers must extract artifacts in isolated workspaces, constrain paths, and prevent archives from writing outside destination directories. Build tools must handle symlinks and path normalization safely.

## 20. Repository administration and IaC

The repository control plane can modify ACLs, upstreams, retention, immutability, replication, domains, and signing policies. Admin access can affect the entire software supply chain.

### 20.1. Privileged access

- Separate repository admins from application publishers.
- Use SSO/MFA and just-in-time access.
- Restrict tokens with organization-wide permissions.
- Audit changes to ACLs, upstreams, retention, deletions, and signing policies.
- Protect break-glass credentials.
- Review permissions periodically and upon personnel changes.
- Do not use admin credentials in CI.

### 20.2. Configuration as code

Manage repository policies, permissions, retention, and proxies via IaC when supported by the platform. Review changes to public access, upstreams, token scopes, immutable releases, replication targets, and cleanup policies. Configuration deployment pipelines should hold permissions only for assigned repositories/environments.

### 20.3. Default deny

New repositories should default to private, disallow anonymous publishing, prohibit release overwrites, and not automatically trust all upstreams. Verify effective default permissions after creating resources or modifying organization policies.

## 21. Artifact consumption and deployment verification

Consumption is where artifacts become live running code. Publish-time controls are insufficient if deploy pipelines do not verify digests, signatures, and provenance.

Requirements:

- Use approved registry/repository endpoints.
- Pin package versions and integrity hashes.
- Pin OCI image digests.
- Verify signatures and signer identities.
- Verify provenance and source commits.
- Confirm SBOMs and scan policies remain valid.
- Block quarantined/revoked artifacts.
- Do not fall back to public registries when private registries are unavailable if doing so breaks trust policies.
- Record artifact digests in deployment records.
- Reconcile deployed digests against release inventories.

Admission controllers or deployment policies can enforce image signatures and digests. For packages in application builds, lockfile/integrity verification and dependency policies must be enforced at build time.

## 22. Vulnerability response and artifact revocation

When critical CVEs, malware, or compromised signing identities are discovered, identify affected artifacts and block new deployments.

Procedure:

1. Identify affected digests, packages/versions, sources, builders, and signers.
2. Use SBOMs/provenance to locate downstream consumers.
3. Mark artifacts revoked/quarantined per policy.
4. Block new promotions and deployments.
5. Revoke compromised tokens, keys, or identities.
6. Assess whether runners, caches, and upstreams were impacted.
7. Rebuild from verified source in clean builders.
8. Scan, sign, and publish new digests.
9. Replace artifacts in workloads and verify runtime inventories.
10. Retain evidence, audit trails, and issue notifications per incident process.

Do not merely delete a tag or package name; consumers may have cached artifacts or pinned digests. Enforce digest-based revocation/deny policies and inspect copies/replicas.

## 23. Logging, auditing, and monitoring

Repository audits must record who published, downloaded, promoted, overwrote, deleted, altered ACLs, or changed upstreams. Do not log tokens or sensitive package contents.

Events to monitor:

- Repository/namespace creations/deletions.
- Package publications and version overwrite attempts.
- Artifact digest and tag mutations.
- Downloads by principal and source.
- Permission, token, and group changes.
- Upstream/proxy/cache configuration changes.
- Signature/provenance verification failures.
- SBOM and scan status changes.
- Quarantine, revocations, promotions, and releases.
- Replication, backup, restore, and retention changes.
- Admin logins, MFA events, and break-glass usage.
- CI publisher identities and build provenance references.

### 23.1. Useful metrics

| Metric | Purpose |
|---|---|
| Publish rate by principal | Detect anomalous publishers |
| Overwrite/reject attempts | Detect attempts to alter released versions |
| Download volume by repository | Detect bulk downloads or exfiltration |
| New package/version count | Detect package injection |
| Upstream cache miss/new artifact | Monitor new dependencies from public sources |
| Signature verification failures | Detect untrusted artifacts |
| Provenance policy failures | Detect wrong build sources/builders |
| Vulnerability scan findings | Track artifact risk |
| Quarantine/revocation count | Track incidents and handling |
| Permission/token changes | Detect privilege expansion |
| Replication lag/digest mismatch | Detect synchronization errors |
| Storage growth/retention pressure | Detect resource exhaustion |
| Anonymous/unauthorized access | Detect misconfigured exposure |

Establish baselines by repository and release cadence. Major releases may legitimately raise publish/download activity; correlate with build IDs, change records, and actors before concluding anomalies.

## 24. Example: private container registry and release pipeline

A team develops the `orders-api` service. CI builds images from protected branches, generates SBOMs and provenance, runs scans, signs digests, and publishes to a development repository. A release promoter verifies evidence and promotes the identical digest to a production registry. Kubernetes pulls only approved digests.

| Component | Permissions | Controls |
|---|---|---|
| Build job | Build, publish dev images | Short-lived OIDC token, no delete/admin |
| Scanner | Pull images, write scan results | Read-only artifact access |
| Signer | Sign policy-passing digests | Dedicated identity, protected key/KMS |
| Release promoter | Promote digests | Protected environment approval |
| Production registry | Store release images | Immutable tags/versions, private access |
| Deployment identity | Pull approved images | Read-only, repository allowlist |
| Repository admin | Configure ACLs/retention | MFA, JIT, and auditing |

Reference workflow:

1. CI checks out an immutable commit from a protected branch.
2. Builds in an ephemeral runner with pinned toolchains.
3. Generates image digest and SBOM.
4. Runs tests, vulnerability scans, and policy checks.
5. Generates provenance bound to source commit, builder, and artifact digest.
6. Signing job signs digest using an approved identity.
7. Publishes to development registry and re-verifies digest.
8. Release promoter verifies signature, provenance, SBOM, and scan evidence.
9. Promotes identical digest to production registry without rebuilding.
10. Deployment manifest pins digest; admission policy verifies signature/provenance before allowing execution.
11. Audit records link commit, build ID, digest, approval, and deployment.

If a developer tries to publish a different image under a release tag, repository immutability and publisher permissions must deny it. If a tag is altered upstream or in cache, deployment digest verification must still detect the mismatch.

## 25. Sample artifact repository control profile

The YAML below illustrates an inventory entry for an internal OCI repository. Values must be replaced with actual configurations.

~~~yaml
artifact_repository:
  id: production-container-registry
  owner: platform-engineering
  environment: production
  repository:
    type: oci
    namespace: commerce
    endpoint_ref: private-registry-endpoint
    public_access: forbidden
    immutable_release: required
    upstreams:
      - approved-base-image-proxy
  access:
    developer: read_dev_publish_dev
    ci_publisher: publish_build_namespace_only
    release_promoter: promote_verified_digest
    deployment_identity: pull_release_only
    scanner: read_artifact_write_scan_metadata
    administrator: privileged_and_audited
  artifact:
    coordinate: orders-api
    version_policy: immutable
    deployment_reference: digest_pinned
    digest_algorithm: sha256
    signature: required
    signer_identity: protected_release_workflow
    provenance: required
    sbom: required
  security:
    vulnerability_scan: required
    malware_scan: policy_defined
    quarantine_on_policy_failure: true
    revoked_digest_block: required
    secret_in_artifact: forbidden
  network:
    private_connectivity: required
    publisher_allowlist: explicit
    consumer_allowlist: explicit
    tls: required
  lifecycle:
    retention: policy_defined
    delete_release: approval_required
    replication: approved_regions_only
    backup: immutable_or_versioned
  audit:
    publish_download_promote_delete: true
    acl_and_upstream_changes: true
    signature_and_scan_events: true
    log_credentials: false
  review:
    last_verified: "2026-11-28"
    test_suite: artifact-repository-security
~~~

Fields such as `immutable_release`, `signer_identity`, `quarantine_on_policy_failure`, and `revoked_digest_block` are reference control metadata, not a universal schema for every repository product. Map them to corresponding ACLs, retention locks, signing services, admission policies, and CI/CD gates.

## 26. Testing artifact repositories within an approved scope

Testing must use provided synthetic repositories, packages, identities, and artifacts. Do not publish test packages to public registries, alter production tags, delete releases, or test credentials on out-of-scope repositories.

### 26.1. Inventory and network

- List repositories, namespaces, endpoints, upstreams, and replication.
- Verify public/private exposure per policy.
- Check publisher, consumer, admin, and storage endpoints.
- Verify TLS hostnames/certificates and redirects.
- Check egress from CI runners to approved upstreams.
- Reconcile DNS, firewalls, private endpoints, and proxies.

### 26.2. Authentication and authorization

- Developers can read/publish only within granted namespaces.
- CI publishers cannot delete, overwrite releases, or alter ACLs.
- Deployment identities pull only allowlisted artifacts.
- Scanners cannot publish artifacts or administer repositories.
- Invalid/expired tokens are rejected.
- Anonymous publish/download is blocked per policy.
- Cross-project/namespace access beyond permissions is denied.
- Admin operations require privileged identities and auditing.

### 26.3. Integrity, immutability, and provenance

- Attempt to republish the same version with a different digest in a test repository.
- Verify immutable releases reject overwrites.
- Compare digests before/after upload, copy, and replication.
- Verify signatures with permitted signers.
- Signatures from unauthorized identities must be rejected.
- Provenance must match source commit, builder, and artifact subject.
- SBOMs must bind to the exact digest.
- Deployment policies must block revoked/quarantined artifacts.
- Change tags in tests and verify digest pinning detects discrepancies.

### 26.4. Dependencies and upstreams

- Verify internal package scopes resolve from the right registry.
- Check lockfiles and integrity hashes.
- Test similar package names in test environments to assess dependency confusion.
- Verify upstreams outside the allowlist are blocked.
- Verify proxy caches do not alter content of verified versions.
- Audit upstream and cache policy changes.
- Verify new packages require review before use in releases.

### 26.5. Scanning, quarantine, and lifecycle

- Artifacts containing test files are detected by scanners per policy.
- Policy failures place artifacts into quarantine.
- Quarantine prevents consumer pulls/promotions outside investigative roles.
- False-positive releases require approval and evidence.
- Verify retention, cleanup, and restores.
- Verify revoked digests are blocked at deployment.
- Check replication preserves digests/signatures/attestations.
- Verify deletes/overwrites/promotions record audit actors.

### 26.6. CI/CD and incident response

- Pull requests from forks cannot access release credentials.
- OIDC tokens are bound to exact repositories/workflows/refs.
- Signing jobs sign only artifacts that passed gates.
- Ephemeral runners do not retain secrets or cross-trust caches.
- Verify logs do not expose tokens/private keys.
- Simulate revoking publisher/signing identities in tests.
- Identify downstream consumers by digest/SBOM.
- Verify quarantine, rebuild, and redeploy procedures.

### 26.7. Stop conditions

Halt testing if repositories or artifacts belong to out-of-scope systems, real packages risk unauthorized modification, credentials are exposed, test artifacts are consumed by production, or operations disrupt builds/deployments. Record repository IDs, namespaces, principals, test artifact digests, timestamps, and results; do not record credentials or sensitive package contents. Report to points of contact per Rules of Engagement.

## 27. Common mistakes

**Using tags as proof of integrity.** Tags can be mutated. Pin digests and verify signatures/provenance.

**Granting CI publishers admin permissions.** A compromised pipeline can delete or replace the entire repository. Separate publish, promote, and admin.

**Allowing release version overwrites.** Consumers can receive different content under identical coordinates. Enable immutability and audit mutations.

**Sharing internal namespaces with public packages.** Package managers can resolve the wrong source. Use internal scopes and explicit source policies.

**Trusting packages because they are in a proxy cache.** Caching does not prove upstream safety. Verify digests, origins, and policies.

**Scanning only at publish time.** New vulnerabilities can emerge post-release. Rescan per inventory and vulnerability intelligence.

**Treating signatures as proof of safe code.** Signatures verify identity and integrity per trust policy only. Review source, provenance, scans, and build pipelines.

**Signing with shared keys in CI.** Runner compromise can sign forged artifacts. Use dedicated signing identities, key protection, and workload identities.

**Failing to bind SBOMs to digests.** An SBOM might describe a different artifact. Bind subject digests and verify attestations.

**Rebuilding during promotion.** Artifacts can differ despite identical source. Promote the same digest after verification.

**Failing to control upstreams and egress.** Builds can download packages from arbitrary sources. Use proxy allowlists and network egress policies.

**Exposing developer secrets to untrusted build jobs.** Package install scripts can read secrets. Separate untrusted builds from release credentials.

**Failing to protect caches across trust domains.** Untrusted pull requests can read or poison caches used for releases. Separate caches and permissions.

**Deleting old artifacts outside retention policies.** Rollbacks and incident analysis can lose evidence. Manage retention and legal holds.

**Treating replicas as backups.** Deletions or compromise can propagate to replicas. Maintain independent backups and restore tests.

**Failing to block revoked artifacts at deploy time.** Consumers may deploy from caches or old digests. Enforce deny/revocation in admission/deployment policies.

## 28. Artifact repository review procedure

A review cycle can follow this sequence:

1. List package registries, binary repositories, OCI registries, chart/plugin stores, and generic artifact repositories.
2. Document owners, namespaces, endpoints, regions, public/private exposure, and consumers.
3. Identify producers, publishers, promoters, scanners, deployment identities, and administrators.
4. Review ACLs, token scopes, workload identities, MFA, and inherited permissions.
5. Check namespace ownership, package scopes, dependency sources, and upstream allowlists.
6. Verify proxy caches, TLS, redirects, digests/integrity, and immutable versions.
7. Assess signatures, signer identities, provenance, SBOMs, and verification policies.
8. Review vulnerability/malware scanning, quarantine, exceptions, and revocations.
9. Inspect CI runners, OIDC claims, signing jobs, caches, and secret exposure.
10. Reconcile artifact digests with release records and deployed inventories.
11. Check replication, backups, retention, deletion propagation, and restores.
12. Review admin APIs, IaC, audit logs, alerts, and configuration drift.
13. Execute controlled tests using synthetic identities and artifacts within approved scopes.
14. Document findings, evidence, owners, priority levels, and remediation deadlines.
15. Update the attack surface inventory whenever repositories, namespaces, upstreams, publishers, or release policies change.

Every release artifact needs source commit, builder identity, build ID, digest, signature, provenance, SBOM, scan results, approvals, and deployment consumers. Every repository needs owner, endpoints, namespaces, ACLs, upstreams, retention, immutability, and auditing. When these details are linked, organizations can trace artifacts from source to production and contain impacts when packages, pipelines, or registries are compromised.

## Conclusion

The artifact repository is a distribution point with wide reach across the software supply chain. Protecting it requires inventorying repositories, namespaces, endpoints, and ownership; separating publishers, consumers, promoters, scanners, and admins; using workload identities with least privilege; preventing dependency confusion and upstream poisoning; maintaining immutable releases and pinning digests; verifying signatures, provenance, and SBOMs; combining vulnerability/malware scanning with quarantine and revocation; and protecting CI runners, caches, replication, backups, and deployment verification. An artifact should be deployed only when its digest and origin evidence satisfy policy. When repositories, pipelines, and consumers are linked via inventories and audits, organizations can detect artifact substitution and limit malware propagation across the supply chain.
