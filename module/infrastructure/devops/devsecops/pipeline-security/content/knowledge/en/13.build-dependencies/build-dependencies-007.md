# Managing Repository Mirrors, Proxies, and Internal Package Repositories

In the **DEVSECOPS_PIPELINE_SECURITY** module, dependencies and build tools are frequently downloaded from multiple registries, repositories, and release servers. If every runner connects directly to the Internet and chooses download sources on its own, the organization struggles to control which packages were used, detect replaced sources, and reproduce builds when an upstream changes or experiences an outage.

Repository mirrors, proxies, and internal package repositories establish a centralized control point for dependency sources. They help restrict permitted upstreams, record downloaded components, enforce namespace and version policies, cache under control, and support pipeline availability. However, a mirror does not automatically make packages safe: if a mirror pulls data from a malicious source, allows arbitrary overwrites, or drops signatures/provenance, it can become a distribution point for compromised dependencies across the entire organization.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish between repository proxies, pull-through caches, synchronized mirrors, and organization-managed internal package repositories.
- Design dependency flows that pass only through approved upstreams.
- Separate internal and external namespaces to reduce dependency confusion and typosquatting risks.
- Protect read/write permissions, authentication, TLS, metadata, checksums, signatures, and provenance of package repositories.
- Control caching, replication, retention, quarantine, and handling procedures for malicious packages.
- Integrate proxies/mirrors into pipelines, monitor activity, and maintain build reproducibility.

## 1. Distinguishing Proxies, Mirrors, and Internal Package Repositories

These terms are often used interchangeably, but their functions and operational risks differ:

| Model | How It Works | Primary Purpose | Risks to Control |
|---|---|---|---|
| Repository proxy | Runners request packages via a single endpoint; the proxy queries upstreams per policy and returns results | Source control, authentication, logging, and policy enforcement | Proxy could forward unapproved sources or serve stale cached content. |
| Pull-through cache | Proxy stores a copy when a package is requested for the first time, then serves from cache | Reduce upstream load, speed up builds, and weather upstream outages | Cache poisoning, stale metadata, and packages deleted/yanked upstream still remaining in cache. |
| Synchronized mirror | Syncs a set of packages or repositories from upstreams on a schedule or event | Create a controlled replica and improve availability | Wrong sync scope, update lag, lost metadata or signatures. |
| Internal package repository | Organization stores and manages packages it created or ingested/approved | Distribute internal packages, release artifacts, and curated dependencies | Package overwrites, overly broad publish rights, and missing origin traceability. |
| Release artifact repository | Stores binaries/images/packages produced by internal pipelines, typically with digests and build evidence | Promote vetted artifacts across environments | Artifact substitution, missing provenance, or promotions that fail to preserve digests. |

An organization can combine multiple models. For instance, a proxy reaches public upstreams, a mirror stores frequently used packages, an internal repository holds packages created by development teams, and a release registry holds artifacts that passed security gates. Define the role of each endpoint clearly so pipelines never accidentally treat a cache repository as a release repository or treat a release repository as an uncontrolled dependency source.

## 2. Why a Centralized Dependency Source Flow Is Needed

When runners connect directly to the Internet, each job can choose different registries, pull the same package from multiple sources, and bypass organizational policies. This complicates audits and incident response.

A managed proxy/mirror supports:

- **Upstream control:** permitting only approved registries, domains, repositories, and namespaces.
- **Observability:** recording package, version, digest, upstream, requester identity, and download timestamp.
- **Reproducibility:** retaining packages and metadata used in builds, reducing reliance on upstream persistence.
- **Network protection:** runners only need access to internal endpoints rather than multiple public registries.
- **Access control:** separating dependency read rights, internal package publishing rights, and repository administration.
- **Incident response:** quarantining suspected malicious packages and blocking compromised versions or sources at a single policy point.
- **Availability:** serving cached packages when upstreams are slow or temporarily unavailable.

These benefits are realized only if runners are actually forced through the proxy. If jobs can still call public registries directly, proxy policies can be bypassed. Combine package manager configuration, DNS, firewalls, egress proxies, and network controls.

## 3. Designing an Approved Upstream Flow

Before configuring a proxy, compile a list of valid upstream sources by ecosystem and component type. Do not allow all HTTPS domains merely because registries can change hostnames or use CDNs.

An upstream profile should record:

- Provider and package ecosystem.
- Permitted hostnames, endpoints, repository paths, and namespaces.
- Authentication method and required credential type.
- TLS mechanisms and certificate validation requirements.
- Acceptable redirect rules, CDNs, and secondary domains.
- Metadata, checksums, signatures, or provenance obtainable from the source.
- Integration owner, criticality, and response procedure if the upstream is compromised.
- Sync, caching, retention conditions, and package revocation procedures.

### Allowlists by Source and Namespace

Allow only approved registries and namespaces. For example, internal packages under the `@company` namespace must resolve from the internal registry; external packages must come only from a configured public proxy. Never allow the package manager to silently fall back to another registry when a package is missing from the intended source.

Allowlists should distinguish:

- Permitted registries/hosts.
- Permitted namespaces or groups on each registry.
- Specific packages banned or requiring quarantine.
- Read and write permissions by project/team.
- Which upstream serves as the source for each package type.

An allowlist containing only hostnames may be insufficient. The same registry can hold organizational namespaces and public namespaces; control precedence order and how package names are resolved.

### Controlling Redirects and Outbound Connections

Proxies should validate redirects against policy. Do not automatically follow redirects to arbitrary domains, especially when a package manager or downloader does not verify the destination host. In environments with an egress proxy, allow runners to connect only to the proxy and required management endpoints; only the proxy is permitted to reach upstreams.

TLS must verify certificate chains and hostnames. Never disable TLS verification to work around connection errors. If the organization uses TLS inspection or an internal CA, distribute the CA via managed configuration and protect the CA private key.

## 4. Separating Internal and External Packages

Dependency confusion occurs when a package resolution tool fetches a package from an unintended namespace/registry instead of the expected internal package. Attackers can register public packages with the same name as private ones or exploit registry precedence order.

Mitigations:

- Reserve explicit namespaces for internal packages, such as dedicated scopes or groups.
- Configure package source mappings so internal namespaces come only from internal registries.
- Avoid using identical package names across private namespaces and public registries whenever possible.
- Make the internal registry authoritative for internal packages; never fall back to the Internet when a package is missing.
- Protect permissions to create namespaces, create packages, and publish.
- Inspect package metadata, owners, and upstream sources before admitting them into internal repositories.
- Record original sources when mirroring packages so upstream lineage is not lost.

Example mapping principles:

| Namespace/Package | Permitted Source | Fallback |
|---|---|---|
| `@company/*` | Organization's internal registry | No fallback to public registry. |
| `org.example:*` | Configured internal Maven repository | Do not use public repositories when internal artifacts are missing. |
| Approved external packages | Internal npm/PyPI/Maven proxy | Only the designated proxy accesses upstreams. |
| Experimental packages | Dedicated sandbox repository | Cannot resolve from production release jobs. |

Do not consider placing the internal registry first in a list sufficient. Some package managers have different fallback semantics, scope mappings, or multi-repository resolution rules. Test actual resolution behavior using negative tests: intentionally create an identically named package in an unapproved source and confirm the pipeline does not fetch the wrong one.

## 5. Protecting Read, Write, and Administration Rights of Package Repositories

An internal package repository is a critical supply-chain asset. If a token can overwrite released packages or administer the entire registry, token compromise can alter dependencies across many projects.

Separate roles:

| Role | Appropriate Permissions | Permissions Not Granted by Default |
|---|---|---|
| Consumer/reader | Read packages in needed namespaces | Publish, delete, modify permissions, or configure upstreams. |
| Package publisher | Publish to assigned namespaces/projects | Write other teams' packages, delete versions, or administer the registry. |
| Repository curator | Approve, quarantine, promote, or sync packages per policy | Modify audit logs or grant uncontrolled admin rights. |
| Registry administrator | Configure system, upstreams, retention, and permissions | Use admin credentials inside routine build jobs. |
| Security/audit reviewer | Read metadata, logs, signatures, and policy decisions | Write packages or alter artifact contents. |

Apply these principles:

- Authenticate humans and workloads individually; never share admin accounts.
- Use short-lived tokens or workload identities where supported by the registry.
- Scope reader tokens to read-only and publisher tokens to specific namespaces.
- Separate publish permissions from delete/overwrite permissions.
- Enable immutable versions or policies preventing overwrites of released packages where supported.
- Require review or approved promotion for sensitive packages.
- Audit all publish, delete, overwrite, permission change, and upstream change operations.
- Protect admin accounts with MFA/SSO and audited break-glass procedures.

## 6. Controlling Caches and Preventing Cache Poisoning

Caches speed up builds, but they can preserve stale or poisoned content. If cache keys are overly broad, pull request jobs can write caches that trusted release jobs consume. If caches are not tied to digests, operators struggle to tell where actual content originated.

Secure cache principles:

- Cache only reproducible, verified dependency data; never cache secrets or credentials.
- Partition caches by repository, package manager, lockfile, architecture, and trust level.
- Never allow untrusted jobs to write caches read as inputs by trusted publish/deploy jobs.
- Use cache keys containing lockfile or input manifest digests; never rely on branch names alone.
- Verify checksums/digests after retrieving from cache where supported by the ecosystem.
- Maintain retention policies and cache invalidation mechanisms when compromised packages are detected.
- Record cache creator, timestamp, runner identity, and policy.
- Avoid using caches as a release source or a substitute for immutable registries.

### Cache Misses and Fallbacks

On a cache miss, the proxy may fetch from an upstream. That is the moment to enforce full policies covering source, authentication, signatures, and checksums. Do not automatically bypass verification to preserve build speed.

On a cache hit, still ensure the cache belongs to the right namespace and trust tier. A cache entry may have been created by a different job or under an older policy. For critical packages, store digests and re-verify before use.

### Handling Suspected Cache Poisoning

When signs of cache poisoning appear:

1. Stop serving or isolate the relevant cache keys/namespaces.
2. Identify jobs, repositories, and artifacts that used those entries.
3. Preserve metadata and logs to investigate the cache writer.
4. Purge or invalidate affected entries per procedure.
5. Re-download packages from verified upstreams, check digests/signatures, and rebuild where needed.
6. Narrow cache write permissions and separate trust tiers if improper write paths are found.

## 7. Preserving Checksums, Signatures, and Provenance Across Mirrors

Mirrors must not strip origin evidence. When copying packages from upstreams, retain content digests, version metadata, signatures, attestations, and upstream details. If a format or registry cannot preserve all metadata natively, store evidence in an audit store linked by digest.

During package intake:

1. Identify the specific upstream and package/version.
2. Download the artifact alongside metadata/signatures from a permitted source.
3. Verify checksums against trusted reference values.
4. Verify signatures and signing identity if provided by the publisher.
5. Verify provenance/attestations if available, including subject digest, source, and builder.
6. Scan for vulnerabilities, malware, and licenses per policy.
7. Place the package in quarantined or approved status.
8. When promoting to a shared repository, preserve the digest and link to the original evidence.

Do not re-sign third-party packages using organizational keys in a way that misleads consumers into thinking the organization is the original publisher. If the organization issues internal attestations about intake or verification, clearly distinguish that evidence from upstream-issued signatures/provenance.

### Do Not Alter Bytes During Mirroring

Mirrors should store the exact verified bytes. If the system recompresses, edits metadata, or converts formats, the digest changes; record the relationship between the original and transformed copies and issue appropriate new evidence. Never use an upstream digest to validate a file that was transformed.

## 8. Package Quarantine and Promotion

Not every newly downloaded package should enter repositories accessible to all pipelines immediately. A stateful intake model helps govern new or suspicious components.

Reference states:

| State | Meaning | Who Can Use It |
|---|---|---|
| Fetched | Downloaded from upstream, checks incomplete | Inspection/quarantine systems only. |
| Quarantined | Pending verification or flagged with alerts | Curator/security teams with restricted read access. |
| Approved | Passed policy or holds a valid exception | Pipelines within permitted scope. |
| Deprecated | This version is not recommended for use | Existing projects under migration plans; no new adoption. |
| Blocked | Banned due to compromise, malware, license, or policy | No pipeline may download it for builds. |
| Revoked | Revoked after having been approved | Investigation/forensics only if permitted by policy. |

Promotion from quarantine to approved must rest on verification results and an owner's decision. A validly signed package can still be quarantined if a compromise advisory exists or policy rejects that version. Conversely, an unsigned package might be used only under a time-bound exception with compensating controls.

When a package already used in builds moves to blocked/revoked status, trigger a review of artifacts depending on it. Query SBOMs, build manifests, or dependency graphs to determine impact scope.

## 9. Configuring Package Managers to Point to Internal Sources

Runners must be configured to use approved proxies/mirrors. Configuration should be centrally managed, reviewed, and consistently applied in runner images or pipeline templates.

### npm

Example internal registry configuration:

```ini
registry=https://packages.example.internal/repository/npm-proxy/
@company:registry=https://packages.example.internal/repository/npm-internal/
always-auth=true
```

Tokens should be provided via a secret manager or job-scoped environment rather than hardcoded in committed `.npmrc` files. For internal packages, the `@company` scope must be mapped explicitly; never let the public registry supply replacement packages when internal packages are missing.

### Python/pip

An internal index can be configured via flags or a managed config file:

```bash
python -m pip install \
  --index-url https://packages.example.internal/repository/pypi/simple \
  --require-hashes \
  -r requirements.txt
```

`--require-hashes` requires hashes for packages in the appropriate requirements format. Never embed usernames/passwords in URLs because URLs can appear in process lists or logs. Avoid arbitrarily adding `--extra-index-url`; multiple indexes can create dependency confusion vectors if package names collide.

### Maven

Maven can use `settings.xml` with mirrors for permitted repositories. Credentials should be supplied via a secret store and the settings file kept outside source/artifacts:

```xml
<settings>
  <mirrors>
    <mirror>
      <id>internal-mirror</id>
      <mirrorOf>*</mirrorOf>
      <url>https://packages.example.internal/repository/maven-group/</url>
    </mirror>
  </mirrors>
</settings>
```

This example uses `mirrorOf` to route repositories through a single internal endpoint. Inspect mirror rules, plugin repositories, and project-declared repositories to confirm no download paths bypass the proxy. Never commit credentials into `settings.xml`.

### Docker/OCI

Runners should pull images through a managed registry mirror or corresponding daemon/runtime configuration. For critical images, still reference digests:

```text
registry.example.internal/proxy/docker/library/alpine@sha256:<DIGEST>
```

Paths are examples only. Mirror configuration depends on the container runtime; verify runners cannot pull directly from external registries if policy requires proxy traversal. Mirrors must preserve metadata and support signature/attestation verification appropriately.

### NuGet and Go

NuGet can use package source mapping to restrict package IDs to specific feeds. Go can use an internal module proxy and approved checksum database. In both cases, inspect fallback behavior, namespaces, and checksum sources; do not allow the package manager to pick external sources when the internal source cannot find a package in a private namespace.

These examples illustrate configuration direction. Verify exact syntax and behavior with the active package manager version, especially multi-source resolution, credentials, and redirects.

## 10. Protecting Proxy and Registry Endpoints

A proxy/mirror is a central point that could be attacked to distribute wrong packages or disrupt pipelines. Protect it as critical infrastructure.

### Authentication and Authorization

- Require authentication for both users and workloads; never leave internal publish endpoints open to all networks.
- Use distinct identities for consumers, publishers, curators, and administrators.
- Restrict read permissions by repository/namespace where supported by the platform.
- Restrict write permissions by project/team and separate them from delete or admin rights.
- Use short-lived tokens, mTLS, or workload identities where appropriate.
- Rotate credentials, revoke old accounts, and audit access events.

### TLS and Networking

- Enforce HTTPS/TLS; verify hostnames and certificate chains.
- Use private networks or appropriate service endpoints; do not expose internal registries publicly unless required.
- Restrict ingress to runner subnets and admin groups.
- Restrict egress from proxies to upstream allowlists.
- Protect DNS, certificates, private keys, and internal CAs.
- Monitor expiring certificates, TLS errors, and connections to out-of-policy domains.

### Systems and Storage

- Patch OS, runtime, database, and repository manager software.
- Separate package storage from control-plane systems; restrict bucket/volume access.
- Encrypt stored data and backups per policy.
- Protect audit logs against modification/deletion by regular publisher accounts.
- Maintain backups, restore tests, and incident recovery plans.
- Monitor capacity, latency, cache hit/miss rates, upstream errors, and sync queues.

## 11. Managing Metadata, Caches, and Retention

Metadata is part of supply-chain integrity. If a mirror retains only files while dropping versions, checksums, signatures, or upstream info, consumers may be unable to verify origin.

Every package should be associated with:

- Canonical name, namespace, version, and ecosystem.
- Original upstream, download timestamp, and requesting identity.
- Digest of stored bytes.
- Upstream checksum and comparison result.
- Signature/attestation reference and verification result.
- Quarantine/approved/blocked/revoked status.
- SBOM or related dependency details if available.
- Retention policy, expiration date, and owner.

### Retention and Package Deletion

Do not delete packages based solely on cache age if they are still needed for reproducible builds or incident investigations. Build retention rules by data type: temporary caches can be short-lived; released packages and build evidence must be retained per operational/compliance needs; revoked packages may require keeping a quarantined copy for analysis while blocking pipeline consumption.

When deleting packages, retain metadata and digests per policy. For released packages, evaluate impact on dependent projects and rollback capability. Never allow regular publishers to delete versions already used in production.

## 12. Availability and Build Reproducibility

Mirrors and proxies reduce upstream reliance, but they require proper operational design. A single point of failure can halt all builds; an incomplete cache can prevent pipelines from running during upstream outages.

Measures:

- Deploy proxies/mirrors with fault tolerance and backups.
- Monitor latency, error rates, cache hits, upstream health, and storage capacity.
- Retain critical packages/toolchains by digest for build reproducibility.
- Sync packages on schedule and verify post-sync; avoid syncing unnecessary packages.
- Have recovery plans for lost upstreams, blocked domains, or internal registry outages.
- Maintain build input manifests containing versions, digests, sources, and toolchains.
- Do not switch to arbitrary Internet sources as an automatic fallback when proxies fail.
- Test backup restores and run periodic reproducible builds.

If an emergency mode allowing direct upstream access is needed, use a break-glass process: authorized identity, specific package/domain scope, short duration, full logging, and post-event audit. Never let runners bypass proxies automatically when connections fail.

## 13. Monitoring and Auditing Repository Activity

Audit logs must be detailed enough to identify who downloaded, published, deleted, promoted, or changed package policies.

Events to record:

- User/workload identity and authentication source.
- Package, namespace, version, digest, and repository.
- Upstream queried and returned result.
- Cache miss/hit, sync, and promotion timestamps.
- Checksum, signature, provenance, and security scan outcomes.
- Publish, overwrite, delete, quarantine, unblock, and revoke events.
- Changes to permissions, tokens, upstreams, mirror rules, and retention.
- IP/runner identity, request ID, and workflow/run ID if available.

Send logs to an independent system, restrict edit/delete permissions, and synchronize clocks. Alert when a new package appears in an internal namespace from a public source, a new publisher gains write access, a released version is overwritten, an upstream changes unexpectedly, or a package is accessed from an out-of-scope runner.

### Operational and Security Metrics

- Percentage of builds using internal sources versus direct upstream access.
- Cache hit rate and upstream error rate.
- Number of packages/versions quarantined, blocked, or revoked.
- Number of internal packages with an unidentified upstream source.
- Number of checksum/signature/provenance mismatches.
- Number of publisher/admin accounts and broad write permissions.
- Number of packages overwritten or deleted after release.
- Time from advisory/compromise notice until the package is blocked.
- Percentage of released packages with linked digests, SBOMs, and provenance.

## 14. Handling Compromised Packages or Upstreams

When an upstream announces a compromise, checksums change anomalously, or a package shows malicious signs, prevent further distribution and identify affected builds.

1. **Isolate:** move the package/version to quarantined or blocked status; stop caches/proxies from serving that version to new jobs.
2. **Verify:** check upstream, digest, signature, provenance, release timestamp, and vendor notices.
3. **Determine scope:** query download logs, caches, build manifests, SBOMs, and artifact registries.
4. **Assess artifacts:** identify binaries/images/packages that included the dependency; inspect signatures/provenance and related deployments.
5. **Revoke credentials:** if a publisher, token, or registry was compromised, revoke credentials and audit write/admin permissions.
6. **Clean caches:** delete or invalidate affected entries while preserving evidence needed for investigation.
7. **Rebuild:** use safe versions from verified sources, generate new digests/provenance, and run security gates.
8. **Deploy and notify:** follow incident/release processes, recording replacement artifacts and affected targets.
9. **Fix root causes:** repair upstream allowlists, namespace mappings, permissions, mirror syncs, or verification controls that failed.

Do not merely delete the package from the registry UI. Copies may remain in caches, secondary mirrors, runner workspaces, artifacts, or images. Trace by digest and source to identify everywhere requiring isolation.

## 15. Checklist for Managing Mirrors, Proxies, and Internal Package Repositories

- [ ] Distinguished proxies, pull-through caches, synchronized mirrors, internal package repositories, and release artifact repositories.
- [ ] Upstreams, domains, repositories, and namespaces are allowlisted; redirects and TLS are verified.
- [ ] Runners are configured to route through internal sources; direct egress to external registries is restricted per policy.
- [ ] Internal package namespaces are mapped separately and do not fall back to public registries.
- [ ] Reader, publisher, curator, and administrator permissions are separated; tokens are narrowly scoped.
- [ ] Released packages cannot be overwritten/deleted by regular publishers where policy requires immutability.
- [ ] Caches are partitioned by repository/trust tier, hold no secrets, and are not used as release sources.
- [ ] Cache misses enforce full verification; cache hits still validate namespace, digest, and creator source.
- [ ] Checksums, signatures, and provenance are preserved or linked by digest after mirroring.
- [ ] New packages are quarantined/inspected before promotion; blocked/revoked status prevents distribution.
- [ ] Metadata stores upstream, version, digest, signer, attestation, policy, and verification timestamp.
- [ ] TLS, authentication, storage, backups, retention, and audit logs are protected.
- [ ] Tests cover dependency confusion, fallbacks, redirects, cache poisoning, and publisher permissions.
- [ ] Procedures exist for upstream compromises, package revocation, and tracing dependent artifacts.
- [ ] Plans exist for availability, recovery, and build reproducibility without bypassing proxies/policies.

If an item is unmet, document the affected ecosystem, upstream, namespace, permissions, cache, or package, along with the owner and remediation plan. Prioritize paths that allow public packages to replace internal ones, publishers to overwrite artifacts, or runners to reach out-of-policy registries.

## Conclusion

Repository mirrors, proxies, and internal package repositories help organizations control dependency sources, observe download activity, increase reproducibility, and reduce reliance on upstreams. They establish a security boundary only when upstreams and namespaces are allowlisted, read/write rights are separated, caches are not shared across trust tiers, and checksums/signatures/provenance are preserved across mirroring. Quarantine new packages, fail closed when mandatory evidence is invalid, retain digest-indexed audit records, and maintain procedures for compromised packages. When runners use only managed internal sources, pipelines can better control which components enter builds and which artifacts qualify for release.
