# Balancing Performance with Isolation and Verifiability

Caches and workspaces shorten build times by retaining downloaded dependencies, compilation results, intermediate files, or working state across steps and runs. However, every retained piece of data creates a state channel across executions. If untrusted jobs can write data that trusted release jobs restore and consume, caches become a poisoning vector. If workspaces are reused, processes, configuration files, or credentials from a prior run can affect subsequent runs. Conversely, wiping everything after every job makes pipelines safer and easier to verify, yet can increase dependency download and recompilation times.

Within **DEVSECOPS_PIPELINE_SECURITY**, cache/workspace design must balance three goals: performance, trust-level isolation, and the ability to prove the origin of restored data. No single cache policy fits every data type. Immutable dependency archives can be shared within a trust domain alongside integrity verification; workspaces holding source and executables typically require per-run isolation; release artifacts must live in a separate store with digests, provenance, and controlled write permissions. Proper optimization reuses verifiable data within appropriate boundaries while ensuring privileged jobs consume only accepted inputs.

## 1. Distinguishing caches, workspaces, and artifacts

These three concepts are often collapsed into one directory or one storage mechanism, yet carry distinct purposes and trust levels.

| Data type | Purpose | Examples | Appropriate management |
|---|---|---|---|
| Dependency cache | Avoid re-downloading input data | Package archives, module downloads, compiler package caches | Key by source/version/toolchain, integrity, and trust domain |
| Build cache | Reuse intermediate results | Object files, incremental compilation, generated code | Bind to source, compiler, flags, platform, and builder context |
| Workspace | Provide a working area for one job | Source checkout, temporary files, intermediate outputs | Isolate per run/job, separate access permissions, and clean explicitly |
| Artifact | Exchange or release produced outputs | Binaries, packages, container images, installers | Store immutably by digest, provenance, signatures, and retention |
| Evidence | Prove process and outcomes | SBOMs, attestations, scan results, test reports | Store centrally, link to digests, and separate modify/delete permissions |

Caches are performance optimizations, not a source of truth for a build. Workspaces are execution state, not long-term release evidence storage. Artifacts are outputs requiring verification before promotion. Evidence describes artifacts or their creation processes and must be protected against unauthorized modification.

Never use caches to replace artifact registries. Never use shared workspaces to transfer outputs across jobs of differing trust levels. Never treat a successful cache restore as proof that packages inside the cache are safe.

## 2. Three goals to balance

### 2.1. Performance

Caches can reduce time spent on:

- Downloading dependencies from registries or mirrors.
- Installing packages and preparing tool environments.
- Compiling unchanged modules.
- Running static analysis steps requiring intermediate data.
- Creating reusable image layers or bundles.

Measure performance by actual wall-clock duration per stage, cache hit rate, cache size, restore time, verification time, and storage/network cost. A cache with a high hit rate is not necessarily beneficial if restores are slow, hold many unused files, or inflate verification time.

### 2.2. Isolation

Isolation prevents data or actions of one job from affecting another job. Boundaries typically needing separation include:

- Pull requests from forks and unreviewed code.
- Development branches and protected branches.
- Build/test and publish/sign/deploy.
- Repositories or projects belonging to different teams.
- Staging and production environments.
- Ephemeral runners and runners with internal network access.

A job permitted to write a cache must not be able to alter data a privileged job will execute. A workspace containing secrets or private source must not be mounted to unrelated jobs.

### 2.3. Verifiability

Verifiability answers:

- Which repository, run, and builder created the cache data?
- Which inputs does the cache key represent?
- Do restored contents match recorded digests or manifests?
- Could the cache have been written by a lower trust domain?
- Was the final artifact built from verified dependencies and build outputs?
- Do scan results, SBOMs, and provenance reference the exact same digest?

If cache origin or restored content integrity cannot be proven, treat that cache as untrusted data and regenerate from approved sources.

## 3. Classifying data by regenerability and sensitivity

Not all data needs long retention or broad sharing. Classify before choosing a cache strategy.

| Data | Regenerability | Risk if altered | Recommended policy |
|---|---|---|---|
| Package archives with digests from trusted registries | High | Installing malware or wrong dependencies | Cache by digest/lockfile and origin; verify integrity on restore |
| Pinned compilers/toolchains | High | Altering build tools and outputs | Use standard images/toolchains with digests; restricted write permissions |
| Object files/incremental builds | High | Corrupting outputs or executing intermediate code | Cache separately by builder context; verify keys and accept only from proper origins |
| Source checkout | High from commit | Replacing built source | Check out by commit SHA; isolated workspace per job |
| Temporary files or credentials | Usually regenerable | Secret leaks or privilege escalation | Never cache; delete post-job and revoke if needed |
| Release artifacts | Should not be implicitly regenerated | Releasing wrong binaries/packages | Store immutably by digest and provenance |
| SBOM/provenance/scan evidence | Regenerable yet requires history | Losing auditability or misbinding artifacts | Store centrally, immutably, and bound to subject digest |

Some build caches can contain executable binaries. In those cases, risk approaches that of artifacts rather than pure dependency caches. Classify by actual contents, not merely by directory name or tool feature name.

## 4. Partitioning caches by trust domain

A trust domain is a group of jobs with equivalent trust and permissions that can share data without weakening security boundaries. At minimum, distinguish:

1. **Untrusted:** pull requests from forks, unreviewed branches, unaccepted contributor code.
2. **Reviewed development:** code that passed review but does not yet qualify for release.
3. **Protected build:** source from protected branches/tags, managed builders, and approved workflows.
4. **Release/sign/deploy:** jobs permitted to write registries, sign, or update environments.

Never let untrusted jobs write caches restored by release jobs. Cross-domain read access must also be evaluated: cache contents might contain private source, internal binaries, or sensitive metadata. When sharing read-only, ensure data holds no secrets and undergoes verification before use.

Each trust domain should have its own namespace or storage boundary, write permissions granted to corresponding producers, and independent retention policies. Never rely solely on branch names inside cache keys for isolation if the storage system does not enforce namespace access permissions.

## 5. Designing explainable, reproducible cache keys

Cache keys must represent every factor capable of changing cache contents. Overly broad keys cause cross-context hits; overly narrow keys reduce reuse efficiency.

Common components to consider:

- Trust domain and repository/project ID.
- Operating system, CPU architecture, and runtime version.
- Compiler, package manager, and build tool versions.
- Lockfile hash or dependency manifest hash.
- Build flags, target platform, and output-affecting configurations.
- Base image version or toolchain image digest.
- Cache format schema/version.

Illustrative key example:

~~~text
protected-build/
  repository-id/
  linux-amd64/
  toolchain-image-digest/
  package-manager-version/
  lockfile-sha256/
  cache-schema-v3
~~~

Never put secrets, tokens, or sensitive data into cache keys. Keys can appear in logs, UIs, or storage metadata. If separation by environment is needed, use labels or namespaces that reveal no sensitive information.

### 5.1. Restore prefixes and fallbacks

Some systems permit restoring by prefix when an exact key is missing. This raises cache hits yet can restore data from another version or trust domain if prefixes are too broad.

Rules:

- Retain the trust domain in every key and restore prefix.
- Never fall back from untrusted to protected or across repositories.
- Never share one prefix across compiler or package manager versions with incompatible cache formats.
- On fallback, re-verify manifests, digests, and versions before consuming contents.
- If cache origin cannot be verified, discard the cache and regenerate.

Fallbacks are merely optimizations to locate near-matching data; never mechanisms to decide which data is trustworthy.

## 6. Designing cache read and write permissions independently

Cache poisoning typically occurs when a producer has permission to write data trusted by a higher-privilege consumer. Determine who can create caches, who can replace caches, who can delete caches, and who can restore them.

| Role | Appropriate permissions |
|---|---|
| Untrusted job | Never write caches shared with trusted jobs; if dedicated caching is needed, independent namespace with no auto-promotion |
| Reviewed development job | Write development caches scoped to repository/trust domain |
| Protected builder | Write protected caches per verified keys and policies |
| Release job | Read verified inputs; needs no write access to general build caches |
| Cache administrator | Manage retention, purges, and policies; audited operations |

If the platform lacks read-only permissions or granular ACLs for caches, never assume workflow YAML creates that boundary. Use separate namespaces/storage, separate cache services, or disable cache sharing across trust domains.

Never let release jobs write outputs back into shared caches that lower-trust jobs can also update. Separate cache producers and consumers; prefer immutable caches per key, never overwriting published keys.

## 7. Workspaces should be short-lived and scoped per job

Workspaces hold data actively being processed, so they typically bind to a specific run/job:

- Create a fresh workspace from an identified source commit.
- Use minimal file permissions and unprivileged users.
- Never mount a prior job's workspace into a subsequent job.
- Never leave job background processes or daemons alive outside managed scopes.
- Transfer only required files to artifact stores or controlled output channels.
- Delete workspaces once preserved evidence/artifacts are shipped.

To share files between steps inside the same job, use that job's workspace with appropriate permissions. To pass files across jobs, use artifact handoffs with digests, manifests, and producer identities rather than shared writable directories.

Persistent workspaces can be useful for long tasks or heavy toolchains, yet require snapshots/resets from verified baselines. Never let untrusted jobs modify persistent workspaces used by release jobs. When clean state cannot be proven, rebuild the workspace or runner from golden sources.

## 8. Dependency caches and build caches carry different risk levels

### 8.1. Dependency caches

Dependency caches typically hold downloaded archives or packages. They can be reused more safely when:

- Packages come from approved registries/mirrors.
- Lockfiles pin versions and sources.
- Integrity hashes are verified on fetch or restore.
- Cache keys include lockfile hashes, platforms, and relevant toolchains.
- Lifecycle scripts do not execute in jobs holding secrets or release permissions.
- Caches cannot be written by lower trust domains.

An integrity hash proves contents match a reference value, not that a package is benign. New dependencies or version bumps still require separate review, scanning, and policies.

### 8.2. Build caches

Build caches can hold object files, generated sources, compiler outputs, or metadata consumed by build tools. Risk depends on whether build tools verify cache entries and whether cache inputs can be tampered with.

Bind caches to source revisions or input hashes, compiler/toolchain digests, flags, target architectures, and build schemas. If build tools lack strong integrity or cache keys, share only within the same trust domain or disable caching for sensitive steps. For high-assurance builds, perform independent clean builds for comparison.

## 9. Using caches while preserving verifiability

Caches can be used without losing traceability if pipelines store producer and consumer metadata:

- Full cache key and namespace.
- Content digest or manifest where supported.
- Producer repository, run ID, job ID, and trust domain.
- Commit SHA, workflow revision, and builder identity.
- Toolchain, package manager, lockfile hash, and build flags.
- Creation timestamp, restore timestamp, and expiration policy.
- Integrity verification results and cache fallback paths.

On cache restore, record the exact key matched, not merely the requested key. If restore fell back to an older key, evidence must explicitly note that origin. When caches are purged or invalidated, log reasons and acting principals.

Cache services should provide immutable objects or version IDs if available. If objects can be silently overwritten without history, investigative and origin-proving capabilities degrade sharply. For critical data, use content-addressed storage or signed/digest-verified manifests.

## 10. Example cache configuration by trust domain

The YAML snippet below is pseudocode illustrating required attributes. Action names and inputs do not represent a specific provider. Map them to real platform cache mechanisms and verify read/write permissions at the storage layer.

~~~yaml
cache:
  namespace: protected-build/repository-123
  trust_domain: protected
  key:
    - linux-amd64
    - toolchain-image-sha256
    - package-manager-v5
    - lockfile-sha256
    - cache-schema-v3
  restore_prefixes:
    - protected-build/repository-123/linux-amd64/toolchain-image-sha256/
  writer_policy:
    allowed_workflows:
      - protected-build
    require_protected_ref: true
  consumer_policy:
    allowed_trust_domains:
      - protected
  verify:
    manifest: required
    integrity: required
    producer_metadata: required
~~~

This pseudocode expresses policy intent rather than enforcing ACLs itself. If the cache provider cannot verify producer metadata or enforce writer policies, establish boundaries using separate storage accounts/projects or avoid sharing caches with privileged jobs.

Untrusted jobs should use isolated namespaces or run uncached. Never move caches created by such jobs into protected namespaces merely because pipelines finished or tests passed.

## 11. Deciding when to use caches vs. clean builds

You do not need to turn off all caching to achieve strong security. Assess each data type's risk and actual performance value.

| Scenario | Recommended choice | Rationale |
|---|---|---|
| Dependency archives with lockfiles and integrity hashes | Use cache within same trust domain | Contents are verifiable and regenerable |
| Compiler caches from protected builders with full keys | Use with controls, track producers | Accelerates while remaining bound to toolchain and inputs |
| Caches written by pull requests/forks | Do not use in release paths | Untrusted producers |
| Workspaces holding secrets or temp files | Never share across jobs; delete after run | Prevents leaks and residual state |
| Builds requiring high reproducibility | Run independent clean builds or compare | Detects cache influence on outputs |
| Caches lacking metadata or unverifiable | Discard cache and regenerate | Insufficient origin evidence |
| Cache restores slower than re-downloading | Do not use that cache | Yields no performance benefit |
| Released artifacts | Use immutable artifact stores | Requires digests, provenance, and retention |

For signing, release, or deploy steps, prefer verified immutable artifacts rather than restoring build caches and continuing to produce outputs in privileged jobs. When caches must be used to build artifacts, builders and caches must sit in the same trust domain, retain metadata, and pass independent output checks.

## 12. Measuring effectiveness without ignoring security costs

Track at least these metrics:

- Cache hit/miss rates by cache type and trust domain.
- Resolve, fetch, restore, install, compile, and verification times.
- Cache storage size, expired object counts, and storage costs.
- Rate of caches rejected for digest mismatches, invalid producers, or incompatible keys.
- Fallback counts and actual fallback cache origins.
- Rate of builds forced into clean rebuilds due to invalid caches.
- Workspace and runner cleanup times.
- Attempts by untrusted jobs to write or read unauthorized namespaces.
- Percentage of final artifacts with verified provenance/SBOMs and digests.

Evaluate benefit by total pipeline duration and operational cost, not solely hit percentages. A cache with high hit rates that inflates verification time or triggers frequent rebuilds may not be worth keeping. A fast cache lacking clear writer/consumer boundaries can introduce greater risk than the time saved.

## 13. Handling untrusted or suspected poisoned caches

When a cache exhibits wrong digests, anomalous producers, or unexplained build behavior:

1. Halt restoring affected caches and block potential writers that created the object.
2. Record namespace, key, object/version ID, producer run/job, commit, and timestamp.
3. Quarantine the object for investigation; do not overwrite or delete before preserving needed evidence.
4. Inspect jobs that restored the cache and artifacts built from it.
5. Revoke credentials if the producer job could have read secrets or tokens.
6. Purge affected objects and related derived caches once evidence is preserved.
7. Regenerate caches from verified registries/sources or run clean builds on clean runners.
8. Verify artifacts by digest, scans, SBOMs, and provenance before publish/deploy.
9. Fix the ACLs, key design, trust domains, or fallback policies that caused the issue.

If a cache contained binaries or generated sources executed by privileged jobs, treat that job's actions as an incident potentially affecting every credential and resource reachable by the job.

## 14. Checklist for balancing performance, isolation, and verifiability

- [ ] Caches, workspaces, artifacts, and evidence are classified separately.
- [ ] Trust domains of producers and consumers are defined.
- [ ] Untrusted jobs never write caches restored by protected/release jobs.
- [ ] Cache keys include trust domain, repository, platform, toolchain, and proper input hashes.
- [ ] Restore prefixes never cross trust domain or repository boundaries.
- [ ] Cache objects have digests/manifests or appropriate integrity mechanisms.
- [ ] Producer metadata, run IDs, commit SHAs, and builder identities are recorded.
- [ ] Dependency caches and build caches have distinct risk-based policies.
- [ ] Workspaces are isolated per job/run; never share temporary files or secrets.
- [ ] Artifacts transfer through immutable stores by digest; caches are never release channels.
- [ ] Release jobs consume caches/inputs only from verified origins and hold no unnecessary shared cache write access.
- [ ] Clean builds or comparison checks exist for sensitive steps.
- [ ] Procedures exist for quarantine, purge, rebuild, and cache poisoning investigation.
- [ ] Cache hits, restore/verify times, and overall costs are measured to confirm real benefit.

## Conclusion

Caches and workspaces can accelerate pipelines while preserving trust boundaries when data is classified, partitioned, and verified by producer origin. Dependency archives with integrity and trusted sources generally suit caching within the same trust domain; workspaces holding source, temporary files, or secrets must bind to individual jobs; build caches need keys reflecting toolchains and inputs; release artifacts must live separately by digest with provenance. Never let untrusted jobs write data that privileged jobs will execute. Whenever producer, contents, or write permissions cannot be verified, discard the cache and regenerate from clean sources. Performance is only a benefit when the pipeline can still prove restored data belongs to the right run, builder, and trust level.
