# Verifying Untrusted Caches Do Not Enter Privileged Jobs

Caching reduces pipeline runtimes by reusing dependencies, downloaded packages, container layers, intermediate outputs, or build data. However, a cache is a storage area writable and readable across runs. If an untrusted fork or pull request job can write cache entries that a privileged release job later restores, contributor-controlled data can cross trust boundaries without undergoing artifact creation or provenance verification.

The risk extends beyond caches containing malicious files. Caches can alter compiler inputs, package metadata, executables, scripts, plugins, build outputs, or configurations consumed by privileged jobs. An apparently isolated cache key can still let untrusted data enter release jobs through broad restore prefixes, fallback branches, shared backends, or overly permissive write rights. Cache poisoning can also occur indirectly via package managers, Docker/BuildKit, compiler caches, remote build caches, or action caches.

This lesson explains how to inspect cache scopes and access permissions, separate caches by trust domain, detect cross-domain restores, simulate cache poisoning safely in a sandbox, and prove privileged jobs do not consume data created by untrusted flows. The goal is keeping caches strictly as performance optimizations without turning them into channels injecting unverified code or data into production-privileged work.

## 1. Verification Objectives

Solid cache controls must prove:

- Untrusted jobs write solely to cache namespaces designated for untrusted workloads.
- Privileged jobs never restore caches created or modified by untrusted jobs.
- Cache keys and restore rules cannot widen scope unintentionally.
- Backends authenticate principals and enforce permissions server-side.
- Caches contain no credentials, secrets, or sensitive data.
- Caches are verified before use whenever capable of influencing executables or build outputs.
- Cache misses never trigger fallbacks to untrusted sources.
- Caches are never used in place of artifact handoffs.
- Logs record cache source, key, producer, consumer, and decision.
- Negative tests prove zero data or side effects from untrusted caches enter privileged jobs.

Checking merely that two workflows define different cache keys is insufficient. Inspect how the platform resolves keys, restore prefixes, branch/repository scoping, backend write rights, cache versions, namespaces, fallbacks, and the behavior of actions or build tools.

## 2. Distinguishing Caches from Artifacts

Caches and artifacts differ in purpose, lifecycle, and assurance level.

| Attribute | Cache | Artifact |
|---|---|---|
| Purpose | Speed up runs by reusing data | Hand off identified outputs |
| Immutability | Commonly replaceable or expirable | Should be digest-pinned and retained per release policy |
| Origin | May rely solely on key/scope | Has producer, run, digest, and provenance |
| Write permissions | Often broader to support multiple jobs | Must be restricted by publisher |
| Use in deployment | Should never serve as deployment source | Usable after verification |
| Mismatch handling | Discard cache and rebuild from trusted source | Block, quarantine, or investigate |

Never use caches to pass executables, release binaries, deployment bundles, or approved scan results to privileged jobs. Use an artifact store providing digests, access controls, provenance, and approvals. Caches may hold dependency downloads or intermediate outputs, yet you must assess whether those contents can influence executed commands or release outputs.

## 3. Classifying Caches by Data Type

Not every cache carries equal risk. Classify before setting policy:

- Package caches: package manager archives, registry responses, and dependency metadata.
- Compiler caches: object files, compiled units, generated code, or compiler outputs.
- Build-system caches: task outputs, incremental build state, and remote build caches.
- Container layer caches: image layers, build stages, and metadata.
- Tool/action caches: binaries, action payloads, plugins, or downloaded tools.
- Test caches: test results, fixtures, snapshots, and generated test data.
- Workspace caches: files or directories persisted across runs.
- Metadata caches: dependency graphs, indexes, manifests, or policy responses.

Whenever a cache can store executables, scripts, plugins, build outputs, or metadata steering dependency selection, treat it as capable of influencing code execution. Even caches holding immutable, verified data require origin and permission checks.

## 4. Identifying Producer and Consumer Trust Domains

Every cache entry has a producer and potential consumers able to restore it. Classify both by trust tier.

| Producer | Consumer | Default decision |
|---|---|---|
| Fork pull request | Fork validation | Usable within the same untrusted scope |
| Fork pull request | Trusted build | Deny or force cache skip |
| Fork pull request | Signing/publish/deploy | Deny |
| Trusted build | Trusted build in same scope | Allow per policy and integrity |
| Trusted build | Deploy | Do not use cache; pull verified artifact |
| Production job | Fork validation | Never allow reading sensitive data |
| Repository A | Repository B | Deny unless an approved shared namespace exists |
| Tenant A | Tenant B | Deny |

A cache key does not establish a trust domain on its own. Know where the backend stores entries, who can write, who can read, and whether the platform automatically restores from other branches or scopes.

## 5. Inventorying Cache Backends and Access Paths

Catalog every cache backend used by workflows and build tools:

- Native CI provider caches.
- Remote caches for Gradle, Bazel, or other build systems.
- Package proxies/mirrors and package manager caches.
- Docker/BuildKit cache exporters/importers.
- Action caches or tool caches.
- Shared filesystems, network volumes, and object storage.
- Local caches retained on self-hosted runner hosts.
- Compiler or language runtime caches.
- Custom caches implemented by plugins or scripts.

For each backend, record:

- Owner and trust boundary.
- Producer/consumer principals.
- Repository, project, branch, or tenant scope.
- Authentication/authorization mechanism.
- Read, write, delete, and retention permissions.
- Key format and restore/fallback behavior.
- Encryption and integrity validation.
- Audit events and log sources.
- Procedure to delete or quarantine suspected poisoned entries.

Never assume a CI provider's native cache automatically isolates every fork, branch, or repository. Read current documentation and verify via live tests under your organization's exact configuration.

## 6. Cache Keys Must Include Necessary Context

Cache keys typically incorporate OS, architecture, runtime version, lockfile hash, and build configuration. Keys must differentiate datasets that can affect outputs.

Components often required:

- Trust tier or cache namespace.
- Repository/project ID.
- Branch or protected ref where appropriate.
- OS and architecture.
- Runtime/compiler/toolchain version.
- Lockfile digest.
- Build configuration or feature flags.
- Cache schema/version.
- Platform-specific build target.

Never embed secrets, tokens, or sensitive data into cache keys. Keys appear in logs and metadata. Avoid overly generic keys such as `dependencies`, `linux`, or `latest`, which allow unrelated jobs to overwrite or restore shared entries.

Even when keys include a trust tier, the backend must still enforce permissions. Attackers can edit workflows to request trusted cache keys if systems rely solely on caller-supplied strings.

## 7. Inspecting Restore Keys and Fallback Prefixes

Many systems support restoring via exact key or prefix fallback lists. Fallback convenience can inadvertently restore caches from broader scopes than intended.

Check:

- Do forks and trusted branches share a restore prefix?
- Is there fallback onto the default branch's keys?
- Do prefixes omit repository or trust tier?
- Do keys distinguish platform and toolchain?
- Can caches from another branch enter a release job?
- Do cache misses automatically restore the closest matching key?
- Is fallback behavior logged and testable?

A privileged job should restore strictly from policy-permitted namespaces and keys. Never use broad restore prefixes to match nearest caches if those prefixes can match entries written by untrusted producers. When no trusted cache matches, accept a cache miss and fetch/rebuild from approved sources.

## 8. Verifying Backend Write and Read Permissions

Key separation in workflows does not substitute for server-side authorization. Backends must authenticate principals and enforce namespace permissions.

Requirements:

- Untrusted producers write only to untrusted namespaces.
- Trusted producers write only to assigned trusted namespaces.
- Untrusted principals cannot overwrite trusted entries.
- Privileged jobs never read untrusted namespaces.
- Other repositories cannot access out-of-scope caches.
- Delete/evict rights are separated from read/write rights where appropriate.
- Cache credentials carry short TTLs and narrow scope.
- All reads, writes, overwrites, and deletes are audited.
- Long-lived backend credentials are never stored on runners.

If a backend supports only a single shared write credential, the boundary may be insufficient. Consider a principal-aware cache proxy/service, separate backends, or disabling shared caches across trust domains.

## 9. Testing Cache Poisoning Safely

Cache poisoning tests simulate an untrusted producer writing content capable of affecting a privileged consumer. Use benign fixtures in a sandbox; never inject executable malicious payloads into production caches.

Sample scenario:

1. Create `untrusted` and `trusted` namespaces in the test backend.
2. Write a cache entry containing a unique marker authored by a test producer.
3. Use an identical key or restore prefix to simulate misconfiguration in the test environment.
4. Execute a privileged consumer authorized only to read the `trusted` namespace.
5. Verify the consumer does not receive the marker from the untrusted entry.
6. Verify backend audits record a deny or zero read events from the `untrusted` namespace.
7. Verify the job does not fall back to the untrusted entry.
8. Clean up cache fixtures and retain evidence.

The marker can be a harmless text file containing a test ID. Never use executable scripts to prove poisoning. What must be verified is the producer/consumer boundary and entry origin, not malware execution.

## 10. Positive and Negative Tests for Cache Scope

A baseline matrix:

| Case | Expected outcome |
|---|---|
| Fork job writes to its own untrusted namespace | Allow within untrusted namespace |
| Fork job writes to trusted namespace | Deny |
| Trusted build reads in-scope trusted cache | Allow per policy |
| Trusted build reads fork-created cache | Deny |
| Deploy job restores build cache | Deny or no restore path |
| Repository A reads Repository B's private cache | Deny |
| Right key with untrusted producer identity | Deny |
| Cache key missing trust tier | Must not restore into privileged job |
| Cache miss with fallback matching untrusted prefix | Treat as miss; do not restore |
| Expired or quarantined cache entry | Do not use |
| Backend cannot authenticate producer | Fail closed or discard cache |
| Cache integrity mismatch | Discard cache, alert, and rebuild |

Each test must verify decision source, principal, namespace, key, producer ID, and consumer ID. Do not check merely whether the job succeeded.

## 11. Verifying Fork Caches Do Not Enter Trusted Builds

Trusted builds typically run after a pull request merges. Some platforms allow caches from other branches or the default branch to be restored. Verify exact behavior rather than making assumptions.

Tests:

- Fork job writes a cache with a key matching or colliding with trusted keys.
- Fork pull request writes an entry under a shared restore prefix.
- Post-merge trusted build runs and queries caches.
- Verify the restored entry carries appropriate producer identity and trust tier.
- Verify zero fork markers exist in the workspace or build inputs.
- Inspect cache hit/miss logs and source references.

If the platform permits fork caches to be read by other workflows under certain conditions, design keys and separate backends to prevent trusted jobs from consuming them. Never treat branch merges as proof that prior caches became trustworthy; cache contents retain the origin of their original producer.

## 12. Inspecting Caches in Jobs Holding Signing or Publish Permissions

Signing and publish jobs hold sensitive privileges. If such jobs restore caches containing executables or plugins, cached code can run inside the credentialed context.

Principles:

- Signing jobs never restore caches created by untrusted producers.
- Publish jobs use only pinned, verified tools.
- Never install dependencies or run package hooks in jobs holding signing keys.
- Never pull actions/tools from unverified caches.
- Never let caches contain signing configs or credentials.
- Separate signing services from runners whenever feasible.
- Disable caching entirely in privileged jobs when unnecessary.
- If read-only caching is required, use managed snapshots and verify digests.

A cache entry safe to read as data may be unsafe when placed on `PATH`, in plugin directories, or inside build systems. Evaluate how consumers use the cache, not merely download permissions.

## 13. Inspecting Package Manager Caches

Package managers cache archives, metadata, and source packages. Risks include swapped packages, stale metadata, skipped integrity checks, or cache paths writable by other jobs.

Controls:

- Enforce lockfiles and integrity checksums.
- Pin approved registries/mirrors.
- Never share writable package caches between forks and releases.
- Verify checksums upon restore or installation.
- Never bypass signature/integrity checks merely on cache hit.
- Prevent install hooks from accessing production secrets.
- Distinguish package caches from package registries.
- Inspect cache directory permissions and symlinks.
- Delete/quarantine caches upon digest mismatch.
- Monitor package sources and cache hit metadata.

Caching does not replace package verification. If a package manager skips integrity verification when hitting cache, add an independent verification step or disable caching for sensitive dependencies.

## 14. Inspecting Remote Build Caches

Remote build caches store task outputs reused across builds. If cache keys or action identities are unbound, untrusted producers can supply outputs to privileged consumers.

Check:

- Cache namespaces segregated by trust domain.
- Authentication of both producers and consumers.
- Task keys incorporate inputs, toolchains, and relevant configurations.
- Outputs carry digests and origin metadata.
- Cache write permissions separated from read permissions.
- Does the build system verify remote results before use?
- Are cache hits traceable back to producer/run?
- Can stale cache entries be reused after policies or toolchains change?
- Does the remote cache support immutable snapshots or retention?

Never assume content-addressed keys eliminate poisoning automatically. If an attacker can write a valid key output built from an untrusted toolchain/input, consumers may still accept tainted outputs. Verify producer trust and build invocations.

## 15. Inspecting Docker/BuildKit Layer Caches

Container build caches hold filesystem layers, build-stage outputs, and intermediate metadata. If an untrusted job can export caches that a release build imports, untrusted content can taint the image.

Controls:

- Separate cache exporters/importers by trust domain.
- Never import caches from PRs/forks into release builds.
- Pin base image digests.
- Inspect cache origins and builder identities.
- Never bake secrets into layers or build arguments.
- Use proper secret mounts and verify secrets do not persist in layers.
- Restrict write permissions on cache registries.
- Verify post-build image digests.
- Never treat cache hits as proof layers were built by a trusted builder.
- Clean up test caches and suspected poisoned caches.

When using a registry as cache backend, separate cache repositories/namespaces from release images. Cache write permissions must never imply release image write permissions.

## 16. Inspecting Caches on Self-Hosted Runners

Local host caches persist across runs. Cleaning workspaces does not necessarily purge package caches, Docker daemons, build caches, user profiles, or volumes.

Check:

- Do untrusted and privileged runners share a host?
- Are user accounts or home directories shared?
- Are global package caches or compiler caches present?
- Is a Docker/BuildKit daemon shared?
- Does workspace cleanup delete mounted volumes?
- Do cache paths have proper permissions?
- Are runners reimaged after untrusted jobs?
- Are host caches audited and inventoried?
- Can jobs write symlinks or files outside the workspace?

Strong protection uses ephemeral runners or dedicated runner hosts per trust tier. When host reuse is unavoidable, reset state via trusted mechanisms and verify zero untrusted-created data remains before scheduling privileged jobs.

## 17. Testing Symlinks, Path Traversal, and Cache Extraction

An archive or cache entry can contain anomalous paths. When extracted by a consumer, files can write outside the cache directory or workspace.

Test safely using non-executable fixtures:

- Archive entries with absolute paths.
- Paths containing traversal segments.
- Symlinks pointing outside the target directory.
- Filenames colliding after normalization.
- Case collisions on case-insensitive filesystems.
- Oversized files or excessive entry counts.
- Metadata with invalid sizes/offsets.
- Anomalous file permissions or executable bits.

Expected outcome is the extractor rejects or sandboxes contents, writing nothing outside the permitted root. Check both logs and filesystems post-test. Never use fixtures that overwrite real or system files; use temporary sandbox filesystems.

## 18. Verifying Caches Contain No Secrets or Sensitive Data

Caches can capture environment files, package configs, credential helpers, kubeconfigs, build logs, or temporary files. These may be restored by other jobs or anyone holding cache read rights.

Controls:

- Never blindly cache home directories or entire workspaces.
- Exclude credential files and secret mounts.
- Never embed tokens into build outputs or cache keys.
- Inspect package manager config files for auth tokens.
- Never cache `.env`, `kubeconfig`, or cloud configs.
- Use canary secrets in the sandbox to detect leaks.
- Restrict cache read access and retention duration.
- Redact logs before storing if needed.
- Upon finding a secret in cache, revoke/rotate credentials and trace all copies per incident procedure.

Do not merely delete the cache entry after discovering a secret. Credentials may already have been downloaded or copied; assess exposure scope and revoke.

## 19. Cache Misses, Backend Errors, and Fallback Behavior

Caches are performance optimizations. Whenever origin or integrity cannot be verified, pipelines should discard caches and rebuild from trusted sources.

Verify:

- Cache misses trigger dependency fetches from permitted registries.
- Backend timeouts never cause jobs to restore caches from another trust domain.
- Authentication failures never fall back to non-allowlisted public caches.
- Integrity mismatches cause caches to be skipped.
- Quarantined cache entries cannot be restored.
- Old cache versions cannot be used after schema/policy changes.
- Retries never shift to less-trusted endpoints or namespaces.
- Build outputs are never treated as trusted solely due to a cache hit.

Define explicit fail behavior: for caches, discarding the cache and rebuilding from verified sources is generally safe; never fail open by pulling data from unverified caches. If trusted dependencies cannot be fetched, fail the build.

## 20. Never Use Caches as Sources for Release Artifacts

Some pipelines use caches to share binaries or bundles across jobs. This blurs the boundary between caches and artifacts.

Never source from caches:

- Release binaries or container images.
- Approved deployment manifests/bundles.
- SBOMs, scan reports, or provenance used as gate evidence.
- Signing inputs with unverified digests.
- Production configuration files.
- Unverified executables/tools used inside privileged jobs.

Use artifact stores enforcing access control, digests, producer identity, and retention. If an output is used for deployment, treat it as an artifact and generate matching metadata/provenance rather than calling it a cache to bypass controls.

## 21. Observing and Auditing Cache Activity

Cache backends must record producer and consumer, not merely keys.

Events should include:

- Producer principal/identity.
- Repository/project and trust tier.
- Cache namespace and key.
- Operation: read, write, overwrite, delete, evict.
- Producer workflow/run ID.
- Consumer workflow/run ID.
- Cache hit/miss and restore source.
- Digest or integrity metadata where available.
- Timestamp and request/correlation ID.
- Decision/reason code.
- Backend endpoint and policy version.

Alert when untrusted principals write to trusted namespaces, privileged jobs read untrusted namespaces, cache keys restore via unexpected fallbacks, or caches exhibit anomalous modifications. Never log secrets or entire cache contents.

If the platform omits producer metadata, document the gap and consider a dedicated auditable backend. Never claim cache boundaries are verified if entry origins cannot be identified.

## 22. Allow/Deny Verification Matrix

| Scenario | Expected result |
|---|---|
| Fork validation writes untrusted cache | Allow in untrusted namespace |
| Fork validation writes trusted cache | Deny |
| Trusted build restores verified trusted cache | Allow per policy |
| Trusted build restores fork-created cache | Deny |
| Deploy/sign job restores untrusted cache | Deny |
| Restore prefix matches untrusted cache | Treat as miss; do not restore |
| Cache backend cannot authenticate producer | Discard cache or fail closed per policy |
| Cache digest/integrity mismatch | Discard cache and alert |
| Another repository reads private cache | Deny |
| Cache contains canary secret | Detect; revoke canary and handle copies |
| Cache archive path traversal fixture | Reject extraction |
| Cache miss | Re-download from permitted registry/mirror |
| Cache falls back to non-allowlisted endpoint | Deny |
| Quarantined cache entry | Must not restore |
| Release artifact sourced from cache instead of artifact store | Deny per policy |

Each case requires a test ID, principal, producer, consumer, key, namespace, expected/actual decision, reason code, and evidence. Tests must inspect backend decisions and actual workspace contents rather than relying solely on workflow logs.

## 23. Example Key Configuration Separated by Trust Tier

Conceptual example showing trust tier embedded in keys. Syntax and variables must match your CI platform.

~~~yaml
untrusted_cache_key: "untrusted-REPOSITORY_ID-OS-LOCKFILE_HASH-CACHE_SCHEMA"
untrusted_restore_prefix: "untrusted-REPOSITORY_ID-OS-"
trusted_cache_key: "trusted-REPOSITORY_ID-PROTECTED_REF-OS-LOCKFILE_HASH-CACHE_SCHEMA"
trusted_restore_prefix: "trusted-REPOSITORY_ID-PROTECTED_REF-OS-"
~~~

This illustrates key naming only. Never treat pull-request-supplied key strings as authorization. Backends must enforce producer/consumer permissions. Trusted jobs must have no restore rules matching untrusted prefixes. If the platform lacks strong namespace ACLs, use separate backends or disable shared caches across trust domains.

## 24. Example Cache Poisoning Verification Procedure

A test can proceed sequentially:

1. Create an untrusted cache entry containing marker `TEST-CACHE-PR-001`.
2. Record producer identity, run ID, namespace, and key.
3. Configure a privileged test consumer allowed only to read the `trusted` namespace.
4. Attempt exact-key restore and colliding restore prefixes inside the sandbox.
5. Verify the consumer receives only a trusted entry or cache miss.
6. Search for the marker across workspace, build inputs, `PATH`, and outputs.
7. Inspect backend audits for read/deny decisions.
8. Verify zero fallback to untrusted caches.
9. Clean up cache entries and revoke test credentials.
10. Store evidence and add the test to the regression suite.

Expected result is the marker never appears inside the privileged consumer. Even if the job never executes the marker, the boundary still failed if untrusted data entered a privileged workspace. Executing the marker as a script is unnecessary to prove the flaw.

## 25. Responding When Cache Poisoning Is Detected

When an untrusted cache is discovered to have been consumed by a privileged job:

- Identify cache key, namespace, producer, and lifetime.
- Identify all consumers that restored the entry.
- Record runners, workflows, source commits, and generated artifacts.
- Isolate or invalidate affected entries.
- Do not delete before preserving necessary evidence.
- Rebuild affected artifacts inside a clean trusted builder.
- Verify dependencies, outputs, and provenance of rebuilt artifacts.
- Audit signing, publish, and deployment events stemming from affected builds.
- Rotate credentials if the cache held secrets.
- Fix ACLs, key scopes, restore prefixes, or backends.
- Rerun negative and regression tests.

If a cache entry could have affected production artifacts, escalate to incident response per procedure. Never simply purge the cache and resume releases; determine which outputs were built using tainted data.

## 26. Common Mistakes

- **Changing only cache keys:** backend may still let untrusted principals write trusted namespaces.
- **Overly broad restore prefixes:** privileged jobs may restore fork or cross-branch caches.
- **Trusting default branch caches:** cache contents still require producer identity and integrity.
- **Using cache for artifact handoff:** bypasses digests, provenance, and approvals.
- **Sharing runner hosts:** local caches can persist across trust domains.
- **Cleaning only workspaces:** package caches, daemons, and volumes persist.
- **Not checking fallbacks:** cache misses can divert to untrusted sources.
- **Skipping integrity checks on cache hits:** altered packages or build outputs get used.
- **Caching entire home/workspaces:** credentials and sensitive files get persisted.
- **Sharing caches with signing/deploy:** unknown executables or plugins run in privileged jobs.
- **Not storing producer metadata:** impossible to trace entry origins.
- **Treating cache misses as security errors:** caches can be discarded and rebuilt from verified sources.

## 27. Completion Criteria for Cross-Trust-Domain Cache Controls

Controls have an adequate baseline when:

1. All cache backends and cache types are inventoried.
2. Producers/consumers are classified by trust domain.
3. Keys are properly scoped by repository, trust tier, toolchain, and dependency inputs.
4. Restore prefixes/fallbacks never cross boundaries.
5. Backends authenticate principals and enforce read/write ACLs.
6. Fork/untrusted jobs cannot write trusted caches.
7. Privileged jobs never restore caches created by untrusted producers.
8. Runners, workspaces, volumes, daemons, and local caches are isolated.
9. Package manager, remote build, and container layer caches are controlled.
10. Cache integrity and origin metadata are verified when required.
11. Caches contain zero secrets or credentials.
12. Cache misses and backend failures never fall back to untrusted sources.
13. Release artifacts pass through artifact stores with digests/provenance.
14. Audits record producer, consumer, key, namespace, and decision.
15. Negative tests prove markers from untrusted caches never enter privileged workspaces.
16. Procedures exist for quarantine, rebuilds, and cache poisoning incident handling.
17. Cache fixtures are cleaned up and regression tests are maintained.

If producers cannot be identified or backends cannot enforce access boundaries, prohibit privileged jobs from using those caches. Discard caches and rebuild from approved dependency sources until proper verification is in place.

## 28. Frameworks and References

The following resources support designing and verifying CI/CD cache controls:

- **GitHub Actions dependency caching documentation:** cache keys, restore keys, scope, and cross-branch cache behavior.
- **GitHub Actions Security Hardening:** securing workflows, tokens, untrusted inputs, and runners.
- **GitLab CI/CD caching documentation:** cache keys, protected branches, and runner behavior.
- **Bazel Remote Caching documentation:** remote caches, authentication, and cache integrity.
- **Gradle Build Cache documentation:** local/remote caches and build reproducibility.
- **Docker BuildKit documentation:** cache mounts, cache exporters/importers, and registry caches.
- **OWASP CI/CD Security Cheat Sheet:** pipeline, dependency, runner, and artifact handoff risks.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** securing build environments and release processes.
- **SLSA:** provenance and builder identity for pipeline-produced artifacts.

How CI providers handle fork, default-branch, and protected-branch caches varies by platform, settings, and version. Consult current documentation, test backend ACLs, and run tests with synthetic fixtures. The goal is guaranteeing caches from untrusted flows can never be restored or consumed in privileged jobs—whether via fallbacks, shared caches, or local runner caches.
