# Distinguishing Disposable Caches from Artifacts That Must Be Verified

In `DEVSECOPS_PIPELINE_SECURITY`, both caches and artifacts can contain files created or downloaded during CI/CD execution, but they serve different roles and carry different levels of trust. **A cache is auxiliary data that can be deleted and regenerated to speed up work**. **An artifact is an output that must be identified, protected, and verified before moving to the next step or being released**. If a pipeline uses a cache as a source of truth, or uses an artifact without verifying its origin and integrity, stale or altered data can impact the build and release.

A valid cache can be deleted without changing the correctness of the process: the pipeline must be able to regenerate the content from trusted sources. An artifact is different: it can be a binary, package, container image, scan report, SBOM, or deployment bundle where downstream steps require the exact version. An artifact must be bound to the appropriate commit/run, digest, builder, and security evidence. Both require access control, but they must not share the same trust model.

## 1. Distinguishing caches, workspaces, and artifacts

These three types of data often appear side by side on a runner, yet their lifecycles and usage differ.

| Type | Purpose | Lifecycle | Trust level and usage |
|---|---|---|---|
| Workspace | Working directory of a job/run, containing source checkout, temporary files, and intermediate results | Typically exists only during the job or runner instance; must be cleaned after completion | Execution area that can be modified by the job. Do not treat workspace contents as trusted evidence without verification. |
| Cache | Stores regenerable data to reduce download/install/build time | Can expire, be deleted, or be regenerated at any time | Performance optimization; a cache miss must not cause incorrect results. Treat cached data as untrusted until verified. |
| Artifact | Stores outputs required for handoff, testing, auditing, or release | Retained per retention policy and may require long-term retrieval | Must verify the exact source, digest, modification/deletion permissions, and provenance before use. |

For example, packages downloaded from a registry can be stored in a package manager cache so subsequent runs do not re-download them. However, a binary built from a specific source commit and passed to a deploy job is an artifact. The cache can be discarded and re-downloaded; the artifact must be verified to prove the exact binary passed tests and security gates.

A file does not automatically become a cache or an artifact merely because it sits in a directory with that name. Its role is determined by how the pipeline uses it, its read/write permissions, how it is identified, and its trust requirements.

## 2. Why a cache is not a source of truth

Caches are designed for speed, not to guarantee accurate or safe contents. A cache can be stale, incomplete, written by an untrusted job, restored from an approximate key, or contain files created by a previous run. When a pipeline assumes a cache is always valid, cached data can alter build outputs or bypass normal download and verification steps.

Common risks:

- **Cache poisoning:** an untrusted job writes malicious content to a cache that a trusted job later restores.
- **Overly broad cache keys:** multiple branches, repositories, or environments share one key, allowing data to cross trust boundaries.
- **Uncontrolled fallback:** cache restore uses a prefix or approximate key and receives content that does not match the current lockfile/toolchain.
- **Stale data:** the cache contains packages or build outputs from a previous version, causing tests not to run on the actual current inputs.
- **Cache containing secrets:** configuration files, credentials, or tokens get saved and read by another job.
- **Treating cache as an artifact:** the pipeline deploys files directly from a cache without verifying digest, provenance, or security gates.
- **Incomplete cache:** a cache miss or cache deletion breaks the pipeline because the process depends on non-regenerable data.

The basic rule is that a cache hit only reduces repeated work. Restored contents must still satisfy key matching, access scope, and tool-level integrity checks. A cache miss must lead to downloading/regenerating from approved sources, never to bypassing checks.

## 3. Why must artifacts be verified?

An artifact is an output that can directly affect users or operational environments. A wrong or substituted artifact can carry malware, contain unexpected dependencies, fail to correspond to reviewed source, or bypass security gates.

Before using an artifact, answer:

- Which repository, commit, and workflow did the artifact come from?
- Which builder identity and image/toolchain created it?
- What is the artifact's digest, and does that digest match the content being downloaded?
- Is the provenance/attestation valid, and is the signer trusted?
- Which mandatory gates did the artifact pass, and under which policy version?
- Do the SBOM, scan reports, and metadata reference the same digest?
- Was the artifact modified, repackaged, or overwritten after verification?
- Does the current job have permission to read the exact artifact, and can it be substituted with an artifact from another run?

Do not treat a filename, tag, branch name, download path, or green workflow status as sole proof. Use an immutable digest to identify the content, and bind that digest to provenance and verification results.

## 4. Trust boundaries of a cache

A cache can be shared across multiple runs to save time, but sharing must respect the producer and the job's trust level. A pull request from a fork may run scripts controlled by an external contributor; if that job writes to a cache shared with the release branch, contributor-created data can enter a privileged environment later.

Partition caches along appropriate dimensions:

- Repository or project; avoid organization-wide shared caches without justification.
- Trust tier: pull request/fork, development branch, protected branch, and release.
- Operating system, architecture, and runtime/toolchain when contents are environment-dependent.
- Lockfile or dependency manifest digest.
- Build configuration, compiler flags, and builder version when the cache holds build outputs.
- Read and write permissions: untrusted jobs must not write to cache regions trusted by privileged jobs.

Not every cache type needs every factor above in its key. Identify which factors affect cache contents. For a package download cache, the lockfile, package manager, and registry are usually important; for a compiler cache, compiler version, target architecture, flags, and source inputs may matter more.

### Cache keys and fallback keys

A cache key should reflect the inputs that determine cache contents. If the key is too generic, the cache can be used in the wrong context. If the key is too specific, cache hits drop, though results remain correct. Fallback keys can be used to find approximate data, provided the consuming tool verifies or re-validates the data before it affects the build.

Conceptual key example:

```text
cache-key = hash(
  repository-id,
  trust-tier,
  operating-system,
  architecture,
  package-manager-version,
  lockfile-digest
)
```

This is an illustrative model, not the syntax of a specific CI provider. Do not put secret values in cache keys; keys often appear in logs and metadata. If credential contexts must be separated, use a non-secret environment/trust tier name and separate ACLs.

## 5. Preventing cache poisoning and cross-access

A cache can be poisoned when an untrusted job writes data that a higher-privilege job restores. This can happen with package caches, compiler caches, build caches, tool directory caches, or caches containing compiled scripts.

Protective measures:

1. Separate namespaces/cache scopes by repository and trust tier.
2. Only allow jobs in the appropriate trust tier to write caches that jobs in the same tier will restore.
3. Do not allow pull requests from forks to write caches shared with protected/release branches.
4. Use read-only caches or isolated caches for untrusted jobs if the platform supports it.
5. Verify the integrity of restored packages or contents; do not execute scripts from a cache merely because they are present.
6. Avoid storing build outputs that may contain executable code in caches shared across trust levels.
7. Limit size, retention, and deletion permissions; monitor for anomalous caches or new keys.
8. Be able to purge caches suspected of poisoning and regenerate from trusted sources; do not try to salvage content of unknown origin.

If the cache system does not support sufficiently granular ACLs, separate cache backends, runner pools, or namespaces by trust tier. Do not use a hard-to-guess key as a security control in place of access permissions. A secret key name does not stop a job that has read/write access to the cache.

## 6. What should and should not be stored in a cache

Caches are suited for regenerable data with no standalone release value.

| Data | Cacheable? | Conditions |
|---|---|---|
| Downloaded packages | Yes | Key by lockfile/toolchain/registry; package manager still verifies integrity. |
| Dependency metadata | Yes | Accept stale metadata per policy; refresh when needed and do not bypass advisories. |
| Compiler cache | Yes | Isolate by compiler, flags, target, and trust tier; verify the cache does not alter correctness. |
| Build intermediates | Possible | Only when the build system has a safe cache mechanism, complete keys, and validity checks. |
| Temporary test outputs | Possible | If used only for acceleration or debugging; never replace mandatory tests for the current commit. |
| Secrets, tokens, private keys | No | Do not store in cache; retrieve via secret manager when the job is authorized. |
| Credential helpers/configs with tokens | No | Delete or configure so credentials are not written to cache/home directory. |
| Release artifacts | Should not use cache for storage | Store in an artifact/registry store with digest, ACLs, provenance, and retention. |
| Audit-required scan reports/SBOMs | Do not use cache as primary record | Store as artifacts/evidence bound to commit/run and artifact digest. |
| Previous job's workspace | No | Use an isolated workspace; do not reuse execution data outside verified processes. |

If a cache is being used to store data that downstream steps functionally depend on, consider converting that data into a managed artifact. For example, test reports or packages that must pass to another job should be uploaded as artifacts with run identity and checksums, rather than relying on a cache directory that could be overwritten.

## 7. Workspaces must be isolated and cleaned

A workspace typically holds source checkout, scripts, unpacked dependencies, temporary files, and outputs. Because it is directly affected by the job, it must be treated as untrusted once the job finishes. Use a separate workspace per job/run and do not allow subsequent jobs to read it arbitrarily.

Requirements:

- Create an isolated workspace per job or run; avoid sharing across jobs of different trust tiers.
- Restrict filesystem permissions for the job execution user; disallow modifying the agent, host configuration, or audit logs.
- Do not place secrets into workspace files unless required by the application and accompanied by explicit protection/deletion measures.
- Do not use a workspace as a long-term cache or artifact store.
- Clean up temporary files, checkouts, credential helpers, and job-created containers/volumes.
- For single-use runners, destroy the instance/sandbox after the job whenever possible.
- For long-lived runners, verify that processes, mounts, files, and permissions have returned to baseline before accepting the next job.
- If cleanup fails or state is unknown, quarantine the runner instead of marking it clean.

A clean workspace does not mean an artifact is verified. After outputs are produced, compute the digest, generate provenance, and upload to an artifact repository with separate access permissions.

## 8. Managing artifacts by digest and provenance

Artifacts should be stored in an appropriate system such as an artifact store, package registry, or container registry. The storage system should support ACLs, retention, auditing, and content identification. For release artifacts, prefer immutable digests rather than mutable tags.

Metadata to bind to an artifact:

- Repository and source commit/merge candidate.
- Workflow, run ID, job ID, and builder identity.
- Builder image/toolchain digest and critical dependency materials.
- Artifact name/type/platform and content digest.
- Provenance/attestation, signer identity, and verification result.
- SBOM, scan reports, and security gate results bound to the same digest.
- Creation time, retention policy, owner, and release status.

Uploaded artifacts must have their digests verified on the receiving side or after re-download. If an artifact is transformed, signed, recompressed, or repackaged in a way that changes bytes, compute a new digest and generate corresponding evidence. Do not keep old provenance and attach it to new contents.

## 9. Separating read, write, and artifact promotion permissions

Not every job should have permission to write artifacts into the same namespace. Separate permissions by stage:

| Stage | Recommended permissions | Controls |
|---|---|---|
| Build | Write candidate artifacts to a repository/run staging area | Cannot overwrite official releases; separate build identity. |
| Verify/scan | Read candidate artifacts and write verification reports | Cannot modify the artifact contents under inspection. |
| Attest/sign | Generate attestations for an identified digest | Signing keys/identities are protected; build jobs cannot obtain private keys directly. |
| Publish | Read verified artifacts and write to a specific release namespace | Granted only after gates; publishes exact digest; audits acting principal/workload. |
| Deploy | Read release artifacts by digest | No permission to modify artifacts or write to the registry if unnecessary. |
| Retention/admin | Manage retention, deletion, and policy | Administrative permissions separated from routine build/deploy jobs. |

Artifact staging and release should use separate namespaces or ACLs. Untrusted jobs may upload candidates within restricted scopes, but must not write to where production deployments fetch artifacts. Publish jobs receive short-lived credentials only after provenance, scans, and approvals pass.

## 10. Cache and artifact processing flow

```mermaid
flowchart TD
    Start[Job starts] --> Checkout[Checkout source into isolated workspace]
    Checkout --> Cache{Matching cache in right scope?}
    Cache -->|Yes| Restore[Restore cache]
    Cache -->|No| Fetch[Fetch/regenerate from trusted source]
    Restore --> VerifyDep[Verify dependencies/integrity]
    Fetch --> VerifyDep
    VerifyDep --> Build[Build and test]
    Build --> Output[Create candidate output]
    Output --> Digest[Compute artifact digest]
    Digest --> Provenance[Generate provenance and SBOM]
    Provenance --> Store[Store artifact in ACL-protected store]
    Store --> Gate[Verify digest, provenance, and security gates]
    Gate --> Decision{Meets policy?}
    Decision -->|No| Block[Block publish/deploy]
    Decision -->|Yes| Promote[Publish/promote exact digest]
    Promote --> Deploy[Deploy by verified digest]
    Block --> Cleanup[Cleanup workspace and runner state]
    Deploy --> Cleanup
    Cleanup --> End[End job/run]
```

Caches are used before or during the build to reduce downloads, but cached contents must be verified by the tool using its own mechanisms. Artifacts are produced after the build, identified by digest, and routed through gates. These two flows should not share the same storage/permission mechanism when trust requirements differ.

## 11. Conceptual configuration example

The YAML snippet below illustrates the boundary between caches, workspaces, and artifacts. This is not the syntax of a specific CI platform; it must be translated into actual configuration and have its effective permissions verified.

```yaml
jobs:
  build:
    runner: isolated-build-runner
    workspace:
      scope: per-job
      cleanup: required
    cache:
      key:
        - repository_id
        - trust_tier
        - operating_system
        - toolchain_version
        - lockfile_digest
      write_scope: same_trust_tier
      may_contain_secrets: false
    permissions:
      source: read
      candidate_artifact: write
      release_artifact: none
    steps:
      - checkout_exact_commit
      - restore_cache_if_scope_matches
      - install_dependencies_in_locked_mode
      - verify_package_integrity
      - build_and_test
      - calculate_artifact_digest
      - create_provenance_and_sbom
      - upload_candidate_artifact_by_digest

  verify:
    needs: [build]
    permissions:
      candidate_artifact: read
      release_artifact: none
    steps:
      - verify_digest_and_provenance
      - scan_exact_artifact_digest
      - evaluate_required_gates

  publish:
    needs: [verify]
    condition: all_required_gates_pass
    identity: short_lived_publish_identity
    permissions:
      candidate_artifact: read
      release_artifact: write_specific_package
    steps:
      - promote_existing_artifact_by_digest
```

Fields like `write_scope` or `may_contain_secrets` describe policy intent rather than standard fields across every CI provider. Ensure the runner and cache service actually enforce the scope; do not rely solely on YAML comments or key naming. The verify job must scan the exact digest built, and publish must promote that same digest.

## 12. Safe cache restoration

When restoring a cache, the pipeline should check key, scope, and origin. For package managers, let the package manager verify hashes/integrity; for compiler caches, use tool-supported caching mechanisms segregated by toolchain/target. Do not execute binaries/scripts from a cache before verifying source or signature if the file could have been written by another job.

The restore process should include these steps:

1. Compute the cache key from non-secret inputs and factors affecting contents.
2. Request the cache in the proper namespace and trust tier.
3. Check cache metadata such as owner, source run, timestamp, key, and scope.
4. Restore data into an isolated workspace; do not write into system/agent directories.
5. Have the package manager/build tool verify integrity and compatibility.
6. If invalid, delete/discard the cache and download/regenerate from approved sources.
7. Write a new cache only after data is produced in a job with appropriate permissions.

A cache hit is never a condition to skip security scans, mandatory tests, or dependency verification. Likewise, a cache miss is never a reason to bypass gates to preserve build time.

## 13. Artifact promotion and ensuring identical content across stages

Promotion is the process of moving an artifact from a candidate area to a release area or from a test environment to the next environment. Ensure promotion preserves the exact verified content.

Principles:

- Scan, sign, publish, and deploy all reference the same digest.
- The promotion job copies/promotes the existing artifact rather than rebuilding from source or pulling a floating tag.
- If a registry copy changes manifest or media representation, verify the digest of the exact object being released and record the transformation.
- Keep provenance, SBOM, and scan results bound to the subject digest.
- ACLs prevent build jobs from overwriting promoted artifacts.
- Release tags should be protected/immutable if the registry supports it, though digest remains the primary content identifier.
- The deploy controller verifies the artifact digest and provenance before applying.

If an artifact is modified after scanning, old scan results no longer prove the new content is safe. Compute a new digest and re-run appropriate checks.

## 14. Retention, deletion, and recovery

Caches and artifacts require different retention policies. Caches typically have short TTLs or can be evicted to reclaim space. Artifacts must be kept according to release, rollback, audit, and investigation needs. Do not apply cache TTLs to release artifacts if doing so destroys evidence or recovery capability.

| Data | Recommended retention | Deletion controls |
|---|---|---|
| Package/compiler cache | TTL or size-based eviction; regenerable | Allow deletion by namespace; must not affect released artifacts. |
| Workspace/job temp | Delete after job or destroy single-use runner | Automatic cleanup; if cleanup fails, quarantine runner. |
| Candidate artifact | Keep long enough for verification, review, and promotion | Delete per run/retention policy; prevent other jobs from overwriting. |
| Release artifact | Per release/rollback/audit policy | Deletion requires admin permissions and audit; may require retention lock. |
| Provenance, SBOM, scan evidence | Keep as long as or longer than the artifact per audit requirements | Protect against modification/deletion; preserve digest links. |

Artifact deletion permissions should be separated from build job upload permissions. For critical artifacts, consider immutable storage or retention locks. Backups/replications also need equivalent integrity protection and ACLs; an uncontrolled backup can become a path for artifact substitution.

## 15. Testing cache poisoning and artifact substitution

Security testing should prove the pipeline neither trusts out-of-scope caches nor accepts substituted artifacts.

| Scenario | Expected result |
|---|---|
| Pull request from fork attempts to write protected branch cache | Denied or written to an isolated low-trust-tier namespace. |
| Cache key does not match lockfile/toolchain | Not restored, or tool verifies and rejects mismatched contents. |
| Cache is deleted | Pipeline re-downloads/regenerates and still completes all gates properly. |
| Cache contains modified executable file | Integrity/signature check fails; file is not executed. |
| Cache contains secret or credential helper | Secret scanning/analysis detects it; cache is purged and exposed credentials are handled. |
| Previous job workspace has lingering processes/files | Runner is not reused until clean or recreated. |
| Artifact digest differs from provenance subject | Verification fails and blocks publish/deploy. |
| Artifact overwritten after scan | Digest mismatch; must re-verify and re-scan. |
| Build job attempts to write to release namespace | Registry/ACL denies it. |
| Deploy job uses tag instead of digest | Policy requires verified digest and rejects untrusted reference. |
| Unauthorized deletion of artifact or attestation | Audit/alert detects it; restore from integrity-verified backup. |

Tests must run under the exact job identity and runner context. Checking with an admin account does not prove routine jobs are restricted. Record allow/deny outcomes along with run ID and policy version.

## 16. Auditing and monitoring

To investigate a build, you need to know which cache was restored, who wrote the cache, which artifact was created, and which digest was promoted. Logs should correlate data across the CI orchestrator, cache service, artifact store, registry, and deploy system.

Fields to store:

- Repository, workflow, event, ref, commit SHA, run ID, job ID, and runner identity.
- Cache key, namespace/trust tier, source run/owner, hit/miss, restore/save timestamps, and integrity check result.
- Logical workspace ID/path, runner image digest, and cleanup status; avoid logging sensitive file contents.
- Artifact name/type, digest, storage location, upload/download/promote events, and principal.
- Provenance/attestation reference, signer/builder identity, SBOM, and scan results bound to the digest.
- Policy decision, approval, retention action, delete event, and exception ID.
- Timestamp, correlation ID, and allow/deny outcome for each action.

Do not record secret values, tokens, or file contents that could contain sensitive data in audit logs. Logs must be shipped off the runner, have restricted write/delete permissions, and be retained per policy. Alert when a cache is written by an inappropriate trust tier, on unusual cache keys, when artifacts are overwritten/deleted, on digest mismatches, or when an unauthorized job attempts to promote/publish.

## 17. Responding when a cache or artifact is suspected

When cache poisoning or artifact substitution is detected, stop using the affected content and determine the blast radius.

1. **Isolate data:** invalidate the suspected cache key/namespace or block the affected artifact digest from promotion/deploy.
2. **Identify the source:** find the principal, runner, repository, workflow, run ID, and timestamp of the cache write/artifact upload.
3. **Correlate evidence:** inspect cache metadata, source commit, lockfile, artifact digest, provenance, SBOM, and registry audit logs.
4. **Assess execution:** determine which jobs restored the suspected cache or ran the suspected artifact; check runner, processes, and outbound activity.
5. **Revoke credentials:** if the cache/workspace could have contained secrets, treat related credentials as compromised and revoke/rotate them.
6. **Regenerate:** delete untrusted caches and rebuild from approved sources; for artifacts, rebuild from verified inputs and generate new provenance.
7. **Assess releases:** identify published/deployed artifacts, environments, and users potentially impacted.
8. **Recover:** promote new artifacts only after digest, provenance, security gates, and approvals pass.
9. **Update controls:** narrow cache scope, fix ACLs, increase telemetry, and add negative tests.

Do not merely delete the cache and close the incident if the cache was executed on a runner holding secrets or publish permissions. Investigate behavior during the window when the cache was suspect and determine which artifacts/credentials could have been affected.

## 18. Implementation checklist

- [ ] Workspaces, caches, and artifacts have distinct purposes, lifecycles, and access permissions.
- [ ] Caches contain only regenerable data; cache misses do not alter correctness or skip gates.
- [ ] Cache keys reflect repository, trust tier, and inputs affecting contents.
- [ ] Untrusted jobs cannot write caches that protected/release jobs will restore.
- [ ] Caches do not contain secrets, tokens, private keys, or credential helpers.
- [ ] Cache contents are verified by consuming tools; executables are not run merely because they are in the cache.
- [ ] Workspaces are isolated per job/run, write-restricted, and verified clean.
- [ ] Artifacts are stored in an ACL-, retention-, and audit-enabled store/registry.
- [ ] Artifacts are identified by digest; provenance, SBOM, and scan results reference the same digest.
- [ ] Builds only write candidates; publish/promote uses a separate identity after policy passes.
- [ ] Verify jobs do not modify artifacts; deploy jobs only read verified artifacts.
- [ ] Artifacts are promoted by digest, not rebuilt or fetched by floating tag after scanning.
- [ ] Permissions to delete/overwrite release artifacts are separated from routine upload permissions.
- [ ] Tests exist for cache poisoning, artifact substitution, digest mismatch, and cleanup failure.
- [ ] Audits link cache, workspace, artifact, runner, run ID, principal, and policy decision.
- [ ] Procedures exist to isolate suspected caches/artifacts, revoke credentials, and assess impacted releases.

A cache can be deleted and regenerated without changing the valid outcome of a pipeline; an artifact must be protected and verified because downstream steps depend on its exact contents. When workspaces are isolated, caches are partitioned by trust tier, artifacts are identified by digest, and promotion requires valid provenance and security gates, a pipeline can leverage caching for speed while preserving the integrity of the released product.
