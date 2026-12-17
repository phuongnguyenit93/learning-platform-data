# Invalidating Caches When Suspected of Tampering or Containing Harmful Components

Caching in CI/CD pipelines reuses downloaded dependencies, compilation objects, toolchains, container layers, and intermediate data. Because a cache created in one run can be restored in subsequent runs, tampered data or malicious components can continue affecting many downstream jobs. When signs of cache compromise appear, merely deleting files in the current workspace or renaming the cache key is insufficient: copies may remain in backends, runners, builders, mirrors, registry proxies, or other local caches.

Cache invalidation is the process of stopping suspect data from being further read, written, or executed; preserving needed evidence; removing affected copies; and regenerating caches from verified sources. The process must cover blocking current writers, handling active jobs, scoping impact, purging exact targets, and proving subsequent builds do not consume stale data.

This lesson focuses on responding when caches are suspected of tampering or containing harmful components. The goal is acting fast enough to halt spread while preserving information required for investigation and safe recovery.

## 1. When must a cache be invalidated?

Not every cache miss, checksum mismatch, or build failure indicates compromise. However, certain signals must trigger the suspect-cache response process:

- Integrity hashes of packages, binaries, or archives mismatch lockfiles or verified metadata.
- Caches contain files, scripts, symlinks, or executables outside the expected output set.
- A cache key created by a run from an untrusted fork or pull request is restored by a release job.
- A cache was written by an unauthorized principal, runner, or workflow.
- Evidence shows cache overwriting, pre-creation to hijack keys, or out-of-band metadata modification.
- Scanners detect malware or banned components inside cache data.
- Builds from the same commit and toolchain produce differing outputs without valid input changes.
- Caches display anomalous timestamps, ownership, permissions, or structures.
- A runner was compromised and held write access to local or backend caches.
- A vendor warns that a package, image, or cache artifact was published maliciously.
- Audits show caches were read from namespaces or projects outside the trust scope.

Upon a severe indicator, stop the affected cache from further use while verifying. Do not wait for complete forensic conclusions before blocking a cache that could inject malware into releases. For weak signals, isolate a narrow scope and run integrity checks before purging broadly.

## 2. Distinguishing broken, stale, and compromised caches

Handling depends on the type of issue:

| State | Indicators | Appropriate action |
|---|---|---|
| Broken or incompatible cache | Build fails after toolchain change; outdated cache structure | Discard old keys or create new caches per schema/version |
| Stale cache | Contains outdated dependencies or metadata | Expire, refresh, or purge per policy |
| Cache integrity mismatch | Hash or signature mismatch | Quarantine immediately, verify origin, and investigate |
| Cache written by untrusted source | Creator run fails trust policy | Block restore, revoke write permissions, and purge affected copies |
| Cache contains malicious components | Scanner or vendor confirms dangerous package/file | Block version/digest, purge related caches, and assess produced artifacts |
| Backend or runner compromised | Signs of multi-key tampering or admin permission abuse | Freeze writes, isolate systems, expand investigation scope |

A stale cache is not necessarily a compromised cache. Conversely, a cache with a fresh key or recent timestamp can still be malicious. Never rely solely on cache age to judge safety.

## 3. Response principle: block usage first, purge under control

A response workflow for suspect caches should follow this order:

1. **Prevent usage:** block reads/restores for the suspected namespace, key, digest, or backend.
2. **Prevent further writes:** revoke or temporarily lock write permissions of involved principals, runners, or workflows.
3. **Determine scope:** find affected cache keys, creator runs, consumer runs, repositories, branches, toolchains, and artifacts.
4. **Preserve evidence:** capture metadata, audits, hashes, and isolated copies if investigation is needed.
5. **Purge:** delete or invalidate all copies within the identified scope.
6. **Clean consumers:** handle local caches, workspaces, builder daemons, runners, and volumes that restored the data.
7. **Restore:** re-download from official registries or sources, verify integrity, and build fresh caches in a clean trust domain.
8. **Verify:** prove old caches cannot be restored and new caches have valid origin.
9. **Assess artifacts:** identify which builds or releases may have used suspect data.
10. **Close incident:** document decisions, owners, timestamps, evidence, and preventive measures.

If you purge without blocking writers, an active job can recreate the malicious cache right after deletion. If you only change keys while old caches remain recoverable via fallback, stale data still has a path into builds. Blocking reads and writes must be coordinated.

## 4. Identifying affected cache objects and scope

Before purging, determine which data may be impacted. Caches are often distributed across multiple layers:

| Storage layer | Examples | Scoping questions |
|---|---|---|
| CI provider cache | Cache keys by repository/branch/workflow | Which runs wrote, which runs read, which branch scopes have access? |
| Remote object storage | Buckets, prefixes, cache services | Which principals have read/write/delete? Is versioning or replication enabled? |
| Package manager cache | npm, pip, Maven, Gradle, NuGet | Which packages/versions changed? Which jobs share the cache? |
| Compiler/build cache | ccache, Bazel remote cache, build daemons | Which objects affect outputs? Which toolchains and action keys are involved? |
| Container build cache | BuildKit, registry cache, image layers | Which builders wrote, which digests/layers are affected? |
| Runner local cache | Cache directories on VMs or hosts | Which runners restored? On which disks/volumes does data remain? |
| Workspaces and temp | Checkouts, generated files, temp directories | Which files were derived from cache and were they uploaded? |
| Mirrors/proxies | Registry proxies, artifact mirrors | Were malicious copies distributed further? |

Minimum scope fields to record:

- Cache backend, bucket/project, and namespace.
- Cache key, restore key, or digest.
- Data type and internal paths.
- Creator run ID, principal, actor, repository, and commit SHA.
- Creation, update, restore, and deletion timestamps.
- Jobs or runners that read the cache.
- Artifacts, images, or packages produced after reading the cache.
- Potential copies or replicas.

Do not limit investigation to the first run where the issue surfaced. A malicious cache may have been restored by many earlier jobs, or copied into a new cache under a different key.

## 5. Freezing write permissions and blocking restores

When cache poisoning is suspected, stop sources from creating more copies and consumers from reusing the data.

Possible actions depending on backend:

- Pause jobs capable of writing the affected cache.
- Revoke tokens or credentials of cache-writing principals.
- Disable save-cache steps or apply deny policies to affected namespaces.
- Temporarily switch the backend to read-only if impact is wide and operationally safe.
- Block specific restore keys/prefixes at the CI provider.
- Block pulling flagged malicious digests or package versions at registry proxies.
- Remove runners or builders suspected of compromise from pools.
- Halt release jobs likely to restore suspect data.
- Place temporary deny rules on identified components or digests.

Do not shut down the entire system cache if only one namespace is affected and broad shutdown causes unnecessary severe disruption. Conversely, if scope cannot yet be determined or global backend tampering is possible, apply broader isolation until evidence clarifies.

Record exact timestamps when reads/writes were blocked and which principals were affected. This clarifies which jobs ran before versus after containment took effect.

## 6. Preserving evidence before deletion

Purging can destroy data needed to determine root cause and blast radius. When compromise indicators exist, preserve metadata and isolated copies per incident response procedures.

Evidence should include:

- Cache key, namespace, backend ID, and object version.
- Hash/digest of the suspect object.
- File metadata, permissions, ownership, and timestamps.
- Creator run, consumer runs, workflow revision, and commit SHA.
- Read/write/delete audits and ACL changes.
- Runner identity, image version, and host ID.
- Scanner outputs, integrity check results, and related logs.
- Artifact digests produced by jobs that restored the cache.
- Detection time, containment time, and acting responder.

If preserving cache contents for analysis, copy to a dedicated investigation quarantine area never mounted onto runners or pipelines. Hash the copy and restrict access. Never open or execute suspect files on regular workstations.

Never place secrets, tokens, or private keys found inside caches into tickets or reports. Record secret IDs, fingerprints, or locations; if credentials may be exposed, follow separate revoke/rotate procedures.

## 7. Purging caches in remote backends

Cache backends may support deletion by key, prefix, namespace, bucket, or project. Choose deletion scope based on evidence and ensure delete commands do not impact unrelated caches.

Before purging:

1. Verify the exact account/project/bucket and environment.
2. List keys or object versions within scope.
3. Check restore fallbacks and aliases that might point to that data.
4. Check replicas, versioning, retention locks, or lifecycle policies.
5. Confirm writers are blocked or credentials revoked.
6. Save metadata needed for auditing and investigation.
7. Obtain approval when deletion impacts wide scopes.

After purging:

- Verify keys are no longer returned via restore/list APIs.
- Check object versions or replicas per backend semantics.
- Check intermediate CDNs/proxies/caches if present.
- Verify a test job cannot restore invalidated caches.
- Record counts of deleted objects/keys and any objects retained due to retention or locks.

Some backends have soft deletes, versioning, or replication lag. Deleting the current object does not always delete all versions. Understand provider semantics and document if old copies remain retained for legal or forensic needs; those copies must be unreachable by pipeline restores.

## 8. Invalidating caches at the CI provider

CI providers may manage caches by repository, branch, scope, or key. Deletion capabilities and access rules vary across platforms.

Verify:

- Whether an API or UI exists to delete caches by key.
- Whether caches can be restored from the default or base branch.
- Whether restore prefixes can match old keys.
- Whether caches have quota limits and automatic eviction.
- Whether deleting a cache affects all branches or only the current branch.
- Whether active running jobs are affected or only subsequent restores.
- Whether audit events exist for purge operations.

Never assume deleting a cache in the UI means running runners have discarded already-restored data. Current jobs may already have extracted the cache into workspaces or memory. Cancel or clean consumer runs if the data may already have been used.

For cache keys that cannot be deleted individually or backends with unclear semantics, temporarily disable restore/save on affected workflows, switch to a new namespace, and test that no fallback to old caches occurs. A new namespace only helps if jobs cannot read the suspect namespace anymore.

## 9. Cleaning runners, builders, and local caches

Purging remote caches does not remove copies already downloaded onto runners. Identify which runners restored the data and remediate local locations.

Checklist of locations:

- Workspace checkouts and generated files.
- Package manager cache directories.
- Compiler caches and build daemon state.
- Docker/BuildKit local caches and image layers.
- Tool download caches.
- Temporary directories and staging files.
- Containers, pods, volumes, and mounts created by jobs.
- Shared runner home directories or profiles.
- Local cache proxies and shared daemons.

Measures:

- Stop jobs potentially using suspect data.
- Quarantine runners from pools and networks required for publish/deploy.
- Destroy ephemeral runners or rebuild VMs/containers from clean images.
- On persistent runners, purge exact directories and inspect global daemons/caches.
- Never reuse volumes unless proven clean.
- Revoke credentials and sessions that the runner could have used.
- Update runner images or builders if signs of compromise appear.

For runners suspected of host-level compromise, deleting cache directories alone is insufficient. Rebuild hosts from verified baseline images, rotate potentially exposed credentials, and investigate persistence or system modifications.

## 10. Handling package caches and dependency caches

Package managers can retain archives, metadata, sources, and extracted files. If a package is found malicious, identify exact versions and integrity details rather than blindly wiping generic caches.

Procedure:

1. Identify ecosystem, package name, namespace, version, and registry.
2. Inspect lockfiles and dependency graphs of affected repositories.
3. Identify cache keys, directories, and backends holding the package.
4. Block malicious versions/digests at the registry proxy or via policy.
5. Purge affected archives, metadata, and extracted copies.
6. Confirm package managers no longer restore blocked copies.
7. Reinstall from approved registries with integrity verification.
8. Run appropriate scanners and tests.
9. Update lockfiles or reviewed overrides if needed.
10. Identify which artifacts were built using that package.

Never just delete package files from caches if the package manager can fetch the malicious version again from upstream. Coordinate with registry policies, proxy quarantine, or denylists. If upstream was compromised, use a clean mirror or independently verified source before reopening.

## 11. Handling compiler caches and build caches

Compiler caches, remote execution caches, or build system caches can hold object files and build action outputs. Poisoned data can alter artifacts without repeating full compilation steps.

When suspected:

- Identify action keys, toolchain versions, build flags, and dependency inputs.
- Identify cache entries restored in affected builds.
- Block reads/writes on affected namespaces or workers.
- Purge entries or namespaces within identified scope.
- Inspect remote execution workers, daemons, and CAS/object stores.
- Rebuild from verified source and toolchains without restoring old caches.
- Compare output digests and provenance against clean builds.
- Re-enable caching only after write permissions and integrity are verified.

If a compiler or builder is compromised, caches may not be the only root cause. Examine runner images, compiler binaries, plugins, build scripts, and signing identities. Rebuilding on the same potentially compromised host does not yield trustworthy evidence.

## 12. Handling container layer caches and image caches

Container builders can store layers in runner local storage, remote cache backends, or registries. A malicious layer can be reused across many image builds.

Steps:

- Identify builders, registries, cache references, and layer/image digests.
- Inspect Dockerfiles, build definitions, base images, and relevant build args.
- Block cache import/export from suspect builders or namespaces.
- Purge cache references and layers via registry/builder mechanisms.
- Identify published images containing affected layers.
- Scan images and verify provenance.
- Rebuild from verified base images and builders.
- Publish new images under new digests; never overwrite tags to hide history.
- Revoke or flag old images as non-deployable.

Deleting an image tag does not necessarily delete layer blobs; registries can retain blobs referenced by other manifests or retention policies. Use registry tools to trace manifests, digests, and reference graphs. Never delete shared blobs without assessing impact on other valid images.

## 13. Invalidating cache keys, prefixes, and fallbacks

A cache can keep getting restored even after deleting the primary key if workflows use broad restore prefixes or fallback keys. Review restore logic across all consumer workflows.

Steps:

- Find all references to keys, prefixes, cache actions, and backend namespaces.
- Identify restore key and fallback ordering.
- Remove or invalidate old prefixes in configurations.
- Increment cache schema/version after identifying root cause, if appropriate.
- Ensure new keys bind to trust domain, toolchain, and dependency state.
- Never allow release jobs to fall back to PR/fork or untrusted branch keys.
- Check whether jobs can restore caches from default/base branches under platform rules.
- Verify legacy workflows or reusable workflows do not keep invoking old restore keys.

Bumping a version in a key makes jobs skip old caches, yet is not a purge. Old data still exists and could be restored by another workflow. Both update restore logic and invalidate or purge data per policy.

## 14. Assessing artifacts and releases that consumed suspect caches

If a job restored a suspected cache, every artifact created by that job must be assessed. Scope depends on when the cache was affected and restore history.

Compile a list of:

- Run IDs and commit SHAs that restored the cache.
- Resulting artifact digests, package versions, or image digests.
- Published releases/tags.
- Deployed environments.
- Approving humans or systems.
- Artifact promotions to staging/production.
- Provenance, SBOMs, and security gate logs.

Possible actions:

- Flag suspect artifacts and block promotion/deployment.
- Halt rollouts if safe to do so.
- Revoke or replace packages/images per release procedures.
- Rebuild from verified commits and builders.
- Re-sign new artifacts with valid signing identities after gates pass.
- Update deployments to target new digests.
- Retain audits of old artifacts for investigation; never destroy needed evidence.

Do not inspect only the latest artifact. A cache may have been used across many runs prior to detection. Trace forward from cache keys to every consumer run and related artifact.

## 15. Rebuilding clean caches from trusted sources

After containment and purging finish, never immediately repopulate caches by copying data from old runners. New caches must be built from verified sources and builders.

Recovery process:

1. Verify runner images, builders, toolchains, and package managers.
2. Verify approved registries, mirrors, or upstreams.
3. Use reviewed lockfiles/manifests and integrity metadata.
4. Disable restoring old caches on the initial recovery build.
5. Build or re-download data from official sources.
6. Run scanners, tests, and inspect outputs.
7. Create fresh caches in a clean namespace and proper trust domain.
8. Record creator run, commit SHA, toolchain, lockfile hash, and digest.
9. Validate the new cache with an independent job.
10. Re-enable restore only for authorized consumers after gates pass.

To balance speed, regenerate cache types from lowest risk to highest. For example, package download caches with integrity verification can be regenerated first; compiler caches or build output caches need higher verification because they directly affect binaries.

## 16. Verifying old caches are no longer used

Purging is complete when evidence shows pipelines can no longer restore or use invalidated data.

Verify:

- Backend APIs no longer return purged cache keys or objects.
- Restore keys and fallbacks find no old data.
- Runner local and builder caches are clean or hosts rebuilt.
- Registry proxies no longer serve blocked packages/digests.
- Test jobs cannot read revoked namespaces.
- Old principals cannot rewrite invalidated caches.
- New caches have verified creator runs and trust contexts.
- Cleanly built artifacts have fresh digests and provenance.
- Audits record block, purge, rebuild, and reopen timestamps.

Do not verify merely by observing a single cache miss. Aliases, replicas, fallbacks, or other consumers may remain. Testing must cover workflows and runners that previously had access.

## 17. Controlling reopening of cache write and read permissions

Never reopen all permissions immediately after purging. Restore access gradually by trust domain and verify each step.

A safe sequence:

1. Start with cache reads/writes disabled or maximally restricted.
2. Confirm backends and runners are clean.
3. Allow a single trusted build to create a fresh cache in an isolated namespace.
4. Verify creator principal, key, contents, and integrity.
5. Allow another trusted job to restore and validate outcomes.
6. Gradually expand to consumers within the same trust domain.
7. Only then assess caching needs for contributor jobs; keep namespaces separate.
8. Re-test that PR/fork write permissions cannot touch trusted caches.
9. Monitor audits and metrics after reopening.
10. Maintain policy rollback capability if anomalous signals appear.

Never restore backend administrative permissions to routine workflows. Purge, ACL modification, and namespace reopening permissions require separate operational principals, independent auditing, and impact-appropriate approval.

## 18. Example: package cache found containing a malicious version

A scanner detects that a package archive in a runner cache has a hash differing from lockfile integrity metadata. The package is used by multiple workflows, including a release build job.

**Containment**

- Block the affected package version/digest at the registry proxy.
- Disable restores for the cache namespace holding the suspect archive.
- Revoke write permissions for runners/principals if abuse indicators exist.
- Halt release jobs currently consuming that cache.
- Quarantine runners that restored the package for investigation.

**Scoping and evidence**

- Identify keys, creator runs, consumer runs, and commit SHAs.
- Locate the package in remote caches, local caches, workspaces, and builders.
- Inventory artifacts/images created after those restores.
- Store hashes, metadata, audits, and scanner results in a quarantine area.

**Purge and rebuild**

- Purge affected archives and extracted packages across impacted caches.
- Verify registries/mirrors hold clean package copies or choose a safe version.
- Update lockfiles under review.
- Rebuild without restoring old caches on runners verified clean.
- Generate new SBOMs/provenance and check artifact digests.

**Verification and recovery**

- Attempts to restore the old cache must fail.
- Attempts to use old credentials must be denied if revoked.
- Verify release jobs use the new cache in the trusted namespace.
- Assess old artifacts and deployed environments.
- Reopen caching only after policy and audits satisfy requirements.

This example underscores that purging a single archive file is insufficient if the package remains in registry proxies, local caches, or image layers.

## 19. Assigning responsibilities in cache incidents

Cache incidents can span multiple systems and teams. Define clearly who executes each action:

| Role | Responsibilities |
|---|---|
| Incident lead | Determine severity, scope, containment decisions, and coordination |
| CI/platform owner | Block workflows, cache restore/save, runners, and backends |
| Repository owner | Identify commits, workflows, and runs using the cache |
| Build/release owner | Assess artifacts, halt promotions, and rebuild |
| Security team | Analyze suspect samples, identify IOCs, and assess impact |
| Registry/storage owner | Purge objects, packages, images, and replicas |
| Cloud/identity owner | Revoke affected credentials or sessions |
| Auditor/compliance | Preserve evidence and confirm remediation records |

For minor incidents in a single namespace, one team may cover several roles. For incidents potentially impacting production or multiple repositories, separate approvers of destructive operations from executors and maintain clear records.

## 20. Common mistakes

- **Only changing cache keys:** old caches can still be restored via other workflows or fallbacks.
- **Purging without blocking writers:** malicious caches get recreated immediately after deletion.
- **Deleting only remote caches:** runners, builders, or workspaces keep already-restored copies.
- **Deleting only tags:** layer blobs or object versions still exist and can be referenced.
- **Failing to preserve evidence:** loses creator run, key, and metadata needed for investigation.
- **Rebuilding on suspected compromised runners:** fresh outputs are untrustworthy because the builder may be controlled.
- **Reopening permissions all at once:** unverified writers can reintroduce malicious data.
- **Failing to trace artifacts:** releases that already consumed suspect caches remain deployed.
- **Assuming one cache miss suffices:** aliases, replicas, or other restore prefixes may still serve data.
- **Wiping all caches indiscriminately:** causes disruption and loses unrelated valid data.
- **Not revoking credentials:** attackers can still write caches or access backends with old tokens.

## 21. Completion criteria for a cache invalidation cycle

A cache incident can be considered resolved when:

1. Suspect caches and reasons for suspicion are clearly identified.
2. Read/restore and write permissions for the affected scope are blocked.
3. Related creator runs, consumer runs, keys, namespaces, and artifacts are traced.
4. Required evidence is preserved in a controlled quarantine area.
5. Remote, local, builder, runner, mirror, and replica caches within scope are handled.
6. Restore keys, prefixes, and fallbacks have no remaining path to old caches.
7. Abused principals or credentials are revoked or restricted.
8. Potentially impacted artifacts are assessed with explicit decisions.
9. New caches are generated from verified sources, toolchains, and runners.
10. Integrity, signatures/provenance, and security gates pass before reopening.
11. Tests prove old caches cannot be restored and out-of-scope writers are denied.
12. Audits record containment, purge, rebuild, approvals, and reopening times.

If every copy cannot yet be proven gone, keep the namespace isolated and document remaining copies alongside controls preventing use. Never mark an incident complete merely because a delete operation returned success.

## 22. Frameworks and references

The following resources support handling suspected compromised caches and components:

- **NIST SP 800-61, Computer Security Incident Handling Guide:** preparation, detection, containment, eradication, and recovery processes.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** protecting builds and managing supply chain risks.
- **OWASP CI/CD Security Cheat Sheet:** pipeline, cache, runner, and artifact risks.
- **GitHub Actions documentation – Dependency caching:** managing cache keys, restore keys, scopes, and cache deletion.
- **GitLab CI/CD caching documentation:** cache policies, keys, and runner/job scopes.
- **Docker Build documentation – Cache backends:** cache import/export and builder cache management.
- **SLSA:** provenance and build process evidence.
- **NIST SP 800-161 Rev. 1:** cybersecurity supply chain risk management.

Purge, versioning, replication, and restore permission mechanisms differ across CI providers, registries, object storage, and builders. Check documentation for the version in use and test in a safe namespace. The objective is stopping suspect caches from continued use, rebuilding from verified sources, and proving via audits that the release flow has returned to a trusted state.
