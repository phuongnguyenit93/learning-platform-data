# Restricting Data Restored into a Privileged Job's Workspace

CI/CD pipelines frequently save caches and transfer files across jobs to reduce build time. A test job may create a dependency cache, a build job may produce intermediate packages, and a release or deploy job restores that data to continue work. When the receiving job has higher privileges, restored data becomes a critical trust boundary: files can contain scripts, configurations, binaries, symlinks, Git hooks, or contents crafted to alter the receiving job's behavior.

A privileged job is one capable of high-impact actions, such as receiving production credentials, signing artifacts, writing to release registries, updating infrastructure, or deploying applications. If such a job restores a cache or workspace written by an untrusted job and executes contents inside, the receiving job's high privileges can turn poisoned data into privileged actions. Therefore, caches and workspaces must be treated as inputs requiring verification. Restore only the exact data needed, from an authorized producer, into an isolated staging area; verify origin, structure, and contents before moving approved files into the workspace.

## 1. Why restored data can compromise a privileged job

Caches and workspaces are often viewed as performance optimizations. However, they can carry contents that directly affect executed commands. A package cache can hold executables or hooks; a packaged workspace can hold modified build scripts; configuration files can redirect registries, endpoints, or deployment commands; `.git` can hold hooks and repository configs; symlinks can redirect reads/writes outside the expected directory.

A typical attack chain:

1. A pull request check job runs code controlled by a contributor.
2. That job writes data to a cache or shared directory using a key that a release job might restore.
3. A high-privilege release/deploy job restores the cache or workspace without verifying producer and contents.
4. The privileged job runs a script, plugin, binary, or hook taken from the restored data.
5. Poisoned code uses the receiving job's credentials, signing tokens, or deploy permissions.

No vulnerability in the cache service is required for this to happen. A cache system operating exactly as designed can still store content written by an untrusted job. The issue lies in the privileged job trusting data merely because it came from an internal cache or matched a key.

Data types to examine:

- Restored scripts, executables, plugins, compiler wrappers, and binaries.
- Package manager caches, package archives, hooks, and install metadata.
- Build, deploy, cloud CLI, Git, or signing tool configuration files.
- `.git` directories, hooks, configs, credential helpers, and submodule metadata.
- Symlinks, hardlinks, special files, setuid/setgid permissions, and unusual filenames.
- Build outputs, manifests, environment files, logs, reports, and temporary files.
- Cache key metadata, restore prefixes, and producer identification info.

## 2. Identifying which jobs are privileged

Not only jobs named `deploy` are privileged. A job must be classified as privileged if it holds permissions that code from pull requests or untrusted branches is not permitted to use.

Examples:

| Job type | Sensitive permissions or capabilities | Risk when receiving poisoned data |
|---|---|---|
| Release/publish | Write release packages or container images | Pushing forged binaries or wrong tags to registry |
| Deploy | Cloud, Kubernetes, or production environment credentials | Unauthorized code execution in production |
| Signing/attestation | Permission to request KMS/HSM or signing services | Signing malicious artifacts under a valid identity |
| Infrastructure change | Permission to update Terraform state, cloud resources, or cluster configs | Modifying infrastructure or reading sensitive state |
| Package promotion | Permission to promote artifacts across registries or environments | Substituting verified contents with altered contents |
| Release approval automation | Tokens to record releases, change state, or orchestrate workflows | Bypassing gates or altering the approved subject |

Jobs with access to internal secrets or administrative networks must also be treated as privileged, even if they do not deploy directly. Classify by effective permissions and reachable resources, not by job name or position in the workflow.

## 3. Distinguishing caches, workspaces, and artifacts

These three mechanisms can all hold files, yet serve different purposes and trust properties.

| Mechanism | Purpose | Typical characteristics | Usage in privileged jobs |
|---|---|---|---|
| Cache | Speed up by reusing regenerable data | Can be mutable, key-shared, subject to restore prefixes or eviction | Use only needed data, partition by trust domain, verify, and regenerate when suspect |
| Workspace | File directory for a single run or job | May contain source, scripts, temporary files, and prior step state | Create fresh for privileged jobs; never reuse workspaces writable by untrusted jobs |
| Artifact | Output stored for transfer, inspection, or release | Stronger identity, digest, and lifecycle than cache when properly designed | Fetch by ID/digest from verified producer; verify provenance and policy before use |

A cache is not a source of truth for build contents. A cache hit only indicates data matched a cache service lookup condition, not that it was produced by a trusted workflow. Artifacts are not automatically safe either: artifacts require verified producer, run, commit, digest, and provenance. A workspace is an execution area; data brought into a workspace from elsewhere must be treated as untrusted input.

## 4. Principle: restored data is untrusted by default

A privileged job should never trust a file merely because it was restored successfully, stored in an internal system, or bears a familiar name. Start with the assumption that data could be modified, poisoned, or mismatched with the verified build.

Before using restored data, determine:

1. **Producer:** which job/workflow created the data, and from which repository, ref, and commit?
2. **Trust level:** did the producer process code from pull requests, forks, or external sources?
3. **Object identity:** which cache key, artifact ID, digest, or manifest identifies the data?
4. **Integrity:** has the digest/signature been verified against a trusted source?
5. **Content type:** is the data a package, static file, script, binary, or configuration?
6. **Destination:** where will the file be placed, and will the job execute or load it?
7. **Policy:** is the data permitted to cross this trust boundary?

If producer details are missing or integrity cannot be verified, do not use that data in a high-privilege step. For regenerable data, re-downloading or regenerating from verified sources is usually safer than salvaging an unknown-origin cache.

## 5. Partitioning caches by trust boundary

Caches must be partitioned so untrusted jobs cannot write data that privileged jobs will restore. Putting a trust label in the key name is insufficient if the cache backend does not enforce matching read/write permissions.

Cache domains may include:

- Caches for external pull requests or forks.
- Caches for internal development branches.
- Caches for builds on protected branches.
- Dedicated caches for release/signing/deploy only if truly needed.
- Centrally managed tool or dependency caches.

Rules to apply:

- Never share writable caches between untrusted jobs and privileged jobs.
- Enforce cache write permissions by workflow/repository/trust domain; jobs write only to their own namespace.
- Never allow pull request jobs to choose cache keys in release namespaces.
- Never let privileged jobs read caches from forks or unprotected branches merely on key match.
- Limit retention duration and access permissions; delete or invalidate caches after poisoning incidents.
- Never use caches as a channel to pass credentials or approval state.

Caches may be shared to optimize public dependencies if contents are verified by digest and the package manager handles them safely. Even then, shared caches require access control and inspection; never open write access to every job just to raise cache hit rates.

## 6. Designing safe cache keys and restore keys

A cache key identifies the dataset a job can restore. Keys typically include OS, architecture, runtime version, lockfile hash, and cache type. For privileged jobs, keys must also reflect trust domain and producer origin. However, a key is only a data selector, not an authentication or authorization mechanism.

A key may include:

- Repository or project ID.
- Trust domain (`untrusted`, `protected`, `release`).
- Runner operating system and architecture.
- Toolchain or runtime version.
- Hash of reviewed lockfile or manifest.
- Cache data schema version.
- Build mode or package cache type.

Conceptual key example:

```text
cache-v3/protected/repo-42/linux-x64/node-22/<lockfile-digest>
```

This is an illustrative format. Never put secrets, tokens, or private data in cache keys because keys can appear in logs and metadata. A lockfile hash ensures dependency changes create a new key, yet it does not prove an existing cache came from a trusted origin.

Be especially careful with restore prefixes or fallback keys. A privileged job might miss an exact key and restore the nearest cache from a broad prefix, inadvertently receiving data written by another branch or workflow. For caches affecting execution or release builds, require exact keys in the proper trust domain or skip caching when no trusted hit exists. Never fall back to untrusted caches to avoid re-downloading dependencies.

## 7. Cache write permissions must bind to trusted producers

Having permission to read a cache does not imply permission to write to the same namespace. Write permission is the critical point because a producer can poison data consumed later.

Permission design should ensure:

- Untrusted jobs write caches only in the untrusted namespace.
- Protected build jobs write dedicated caches after commits and workflows pass protection conditions.
- Release/deploy jobs do not write back into caches used by subsequent privileged runs, unless an explicit process dictates otherwise.
- Critical cache namespaces are updated only by workflows with appropriate ownership and review.
- The cache backend enforces permissions server-side; do not rely on client-chosen key naming.
- Auditing tracks writers, keys, timestamps, and run IDs where supported by the platform.

If the cache service lacks sufficiently granular ACLs, separate cache backends, buckets, projects, or storage credentials by trust domain. A key prefix aids organization, yet cannot stop a client with arbitrary write access from writing to another prefix unless the backend enforces it.

## 8. Never restore an untrusted job's workspace into a privileged job

A workspace typically contains more than the output to transfer: source tree, `.git`, scripts, config files, package caches, temporary files, and process state. Archiving an entire workspace and restoring it into a privileged job can carry unintended components.

Rules:

- Create a fresh workspace for privileged jobs; re-checkout the verified commit if source is needed.
- Never share working directories or writable volumes between untrusted jobs and privileged jobs.
- Never restore an entire repository directory from an untrusted job into a release job.
- Transfer only explicitly defined output files via an artifact store.
- Exclude `.git`, hooks, credentials, environment files, caches, and temporary files from handoff bundles unless reviewed and required.
- Never execute scripts from a workspace written by another job without verifying producer and digest.

If a workflow must pass build files across jobs, create an artifact with an allowlist and manifest rather than archiving the whole workspace. The consumer job downloads the artifact into a fresh staging area, verifies it, and copies only required files to expected locations.

## 9. Separating data from executable code

A core principle is passing only verified data across job boundaries. If a consumer requires scripts or executables, fetch them from protected commits/workflows or signed packages with provenance; never take them from caches written by untrusted jobs.

Examples:

| Restored data | Can be treated as data? | Conditions before privileged job use |
|---|---|---|
| Object files or package binaries | Yes, though may contain executable code | Verify producer, digest, provenance, scanner, and build origin |
| JSON/XML test reports | Usually readable as data | Limit parser size, schema, and paths; never execute contents |
| Package manager cache | May contain archives, install scripts, or metadata | Use approved sources, checksums, lockfiles, and install in isolated environment |
| Shell or PowerShell scripts | Executable code | Take only from protected revisions or signed, reviewed sources |
| Deploy configuration files | Can alter endpoints, targets, and behavior | Check schema, allowlist, owner, and policy; never accept privileged values from untrusted producers |
| Git repository/worktree | Contains code and behavior-controlling metadata | Re-checkout trusted commit; never reuse raw `.git` from external workspaces |
| Compiler/build cache | Can affect build outputs or contain executables | Partition trust, verify contents, use regenerable caches, and inspect outputs |

Even "data" files can trigger parser vulnerabilities or alter decisions. Parsers therefore need limits on size, schema, nesting, and processing time; data must never arbitrarily select commands, plugins, paths, or deployment environments.

## 10. Restoring into isolated staging before moving to the workspace

Do not extract caches or artifacts directly into the workspace where a privileged job will execute. Create a new staging directory with restricted permissions, then verify all contents. Move only approved files into the workspace after checks finish.

Reference flow:

```mermaid
flowchart TD
    A[Privileged job needs data] --> B[Select artifact/cache per trust policy]
    B --> C[Download into fresh staging]
    C --> D[Verify producer, run, commit, and digest]
    D --> E{Origin and integrity valid?}
    E -- No --> X[Reject and record finding]
    E -- Yes --> F[Inspect archive, paths, file types, and manifest]
    F --> G{Contents within allowlist?}
    G -- No --> X
    G -- Yes --> H[Scan and check schema/policy]
    H --> I{Meets policy?}
    I -- No --> X
    I -- Yes --> J[Copy approved files into fresh workspace]
    J --> K[Execute reviewed steps]
```

Staging must reside on an isolated filesystem or controlled directory; it must never be a symlink to a host path. Untrusted jobs must not write into a privileged job's staging area. If checks fail, discard staging and halt the data-consuming step; never patch contents and proceed as if verified.

## 11. Verifying data provenance and integrity

A digest identifies content, yet does not itself prove who created it. A signature can prove content was signed by a key, yet the consumer must still verify the key belongs to an authorized producer and the signature binds to the exact artifact. Provenance links an artifact to its repository, commit, workflow, and builder.

Before restoring into a privileged job, verify:

- Artifact/cache ID and digest match metadata retrieved from a trusted control plane.
- Producer repository and workflow are allowlisted.
- Run ID, attempt, event, and commit SHA satisfy policy.
- Workflow revision was reviewed and ran on a protected ref.
- Mandatory security gates and approvals passed.
- Signatures/attestations are valid and signer identity is trusted.
- Provenance accurately describes builder, source revision, and build process.
- Digest is re-verified after download and before use.

Do not take producer information from inside the archive without verification. A `manifest.json` inside an artifact could be tampered with alongside the artifact. Cross-check the manifest against independently stored metadata or attestations signed by a trusted identity.

## 12. Protecting against path traversal, symlinks, and special files

Cache or artifact archives can contain producer-controlled filenames. If extracted directly, entries like `../../path` can write outside staging. Symlinks can point outside the directory, hardlinks can reference other files, and special files can cause unexpected behavior.

Before extraction:

- Reject absolute paths, drive prefixes, UNC paths, and `..` segments.
- Normalize separators and confirm the resolved path stays beneath the staging root.
- Reject symlinks, hardlinks, device nodes, FIFOs, and sockets unless explicitly required and approved.
- Never follow symlinks when creating or writing files; use directory-handle-safe filesystem APIs where race conditions pose risk.
- Limit entry count, per-file size, total extracted size, directory depth, and filename length.
- Detect duplicate names after Unicode normalization or case-insensitive rules of the target OS.
- Prevent archives from overwriting existing config files or scripts in the workspace.

Simple filename string checks are insufficient if the filesystem has symlinks or differences between Windows and POSIX. Use extraction libraries with proven safeguards and verify the post-extraction inventory.

## 13. Normalizing owner, mode, and execution permissions

Archives can carry metadata for owner, group, permission bits, or executable flags. Never allow data from an untrusted producer to dictate file permissions in a privileged workspace.

After content verification:

- Assign owner/group to the privileged job user or a designated unprivileged user.
- Strip setuid, setgid, and sticky bits unless explicitly required and approved.
- Default data files to non-executable; enable executable bits only for allowlisted files from trusted sources.
- Restrict directory and file modes according to least privilege.
- Do not preserve arbitrary owner IDs or ACLs from the archive if outside policy.
- Check file capabilities and extended attributes if the platform/format can preserve them.
- Prevent restored files from altering permissions of other files via hardlinks or symlinks.

Resetting modes does not make a script trustworthy. Scripts must still come from verified source revisions or packages. Execution permission is merely a filesystem attribute, not proof of origin or safety.

## 14. Removing unnecessary control directories and files

Certain paths in a workspace can alter how tools operate. Specifically, `.git` can hold hook paths, configs, alternate object databases, remote URLs, or credential helpers. Environment files can alter variables the job reads; cloud/Git configs can redirect requests; cache directories can hold executables or plugins.

Do not restore the following locations from untrusted producers into privileged jobs:

- `.git/hooks`, `.git/config`, `.git/objects/info/alternates`, and all of `.git` unless needed.
- `.ssh`, `.aws`, `.azure`, `.kube`, `.config`, and credential stores.
- `.env`, secret files, tokens, private keys, and certificate files containing private keys.
- Runner/agent configs, shell profiles, startup scripts, and systemd/service configs.
- `PATH` wrappers, compiler wrappers, plugin directories, or uncontrolled startup scripts.
- Package manager or build tool caches if origin/namespace is untrusted.
- Temporary files, crash dumps, debug logs, or reports that may contain credentials.

If source code is needed, the privileged job should re-checkout the verified commit using its own SCM mechanism. If outputs are needed, take only files declared in the manifest that passed verification. Do not use a full workspace archive as the default transfer vehicle.

## 15. Managing package manager caches and install scripts

Package manager caches are commonly used to avoid re-downloading dependencies. However, package archives can contain install scripts, plugins, metadata, and binaries. A cache written by an untrusted job can cause a privileged job to install fake packages or execute hooks during restore/install.

Measures:

- Separate caches by ecosystem, repository, trust domain, OS/architecture, and lockfile hash.
- Restore only from namespaces the privileged job is authorized to read.
- Verify package integrity/checksums against the lockfile and trusted registry.
- Use frozen/locked mode so the package manager does not resolve new dependencies outside the lockfile.
- Avoid running install scripts from unreviewed packages in jobs holding secrets or deploy permissions.
- If dependency installation is needed, perform it beforehand in an isolated build job; the privileged job receives only the final verified artifact.
- Never cache config files holding registry tokens or credential helpers.
- Purge caches when yanked packages, poisoned packages, or registry compromises are discovered.

Some package managers have content-addressed caches or integrity verification; these are useful layers, yet do not replace trust boundaries. If a valid package carries a malicious install script or compromised version, a lockfile checksum only proves the locked package was fetched, not that the package is safe.

## 16. Compiler caches and build caches can affect outputs

Compiler caches and build caches are not merely downloaded data. They can supply object files, intermediate outputs, or prior build step results. If caches are shared across trust domains, a privileged job can receive altered outputs without repeating the full build.

Consider:

- Partitioning caches by compiler version, flags, target, source identity, and trust domain.
- Never importing caches written by pull requests or forks into release builds.
- Verifying checksums and cache entry identifiers where supported by the tool.
- Never using caches as the sole source for release binaries; rebuild when needed to ensure integrity.
- Recording cache hits/misses and cache namespaces in build provenance where appropriate.
- Purging caches after compiler/toolchain or build policy changes.
- Never letting untrusted jobs write shared caches read by privileged jobs.

For high-assurance builds, consider rebuilding from verified source in a clean environment and comparing digests or reproducibility results. Caching may still accelerate integrity-neutral steps, provided you can demonstrate how the cache participates in the build and how outputs are verified.

## 17. Keeping secrets out of caches and restored data

Caches can retain environment variables, package manager configs, credential helpers, or temporary files created during job runs. If caches are shared, secrets can flow from a high-privilege job to another job or vice versa.

Rules:

- Never cache full home directories or workspaces if they can contain secrets.
- Never place tokens, passwords, private keys, or `.env` files in cache keys, payloads, or metadata.
- Never store config files containing plaintext credentials.
- Use secret managers/federation so each job obtains its own credentials; never pass secrets via caches or artifacts.
- Inspect cache contents before saving and before restoring in sensitive jobs.
- Use dedicated cache namespaces for high-privilege jobs and limit retention duration.
- When secrets are found in a cache, revoke credentials first, then handle all copies.

Log masking does not prevent secrets from being saved in caches. If a tool needs credentials to fetch packages, configure temporary secret mechanisms or credential helpers scoped strictly to the process/job and ensure caches hold only necessary package data.

## 18. Workflow example separating untrusted and protected caches

The example below is pseudocode, not the syntax of a specific CI provider. Its goal is to illustrate two cache domains and how release jobs avoid reading caches created by pull requests.

```yaml
jobs:
  validate_pr:
    trust_domain: untrusted
    cache:
      read: pr-cache
      write: pr-cache
    permissions:
      source: read
      release_registry: none
    steps:
      - restore_cache: pr-cache
      - run_tests
      - save_cache: pr-cache

  protected_build:
    trust_domain: protected
    if: verified_protected_commit
    cache:
      read: protected-build-cache
      write: protected-build-cache
    permissions:
      source: read
      build_artifact: write_scoped
    steps:
      - restore_cache: protected-build-cache
      - checkout_verified_commit
      - build_and_test
      - publish_artifact_with_digest_and_provenance

  release:
    trust_domain: release
    if: approved_release
    cache:
      read: none
      write: none
    permissions:
      artifact: read_verified
      signing: scoped
      production: environment_scoped
    steps:
      - download_artifact_by_id
      - verify_producer_digest_and_provenance
      - inspect_staged_files
      - sign_or_deploy_exact_digest
```

In this example, the release job skips caching and receives an immutable artifact from a verified producer. If caching is needed for speed, it requires a dedicated cache namespace, trusted producer, and integrity checks; never fall back to untrusted caches. Permissions such as `read_verified` and `environment_scoped` are descriptive labels that must map to real platform permissions.

## 19. Example workflow for restoring artifacts into staging

The following pseudocode illustrates the processing sequence. Function names are not a specific API.

```text
create_new_staging_directory(owner=job_user, mode=0700)

artifact = download_by_immutable_id(artifact_id)
verify_digest(artifact, expected_digest_from_trusted_metadata)
verify_attestation(
    artifact,
    approved_repository,
    approved_workflow,
    protected_commit,
    required_policy_version
)

entries = inspect_archive_without_extracting(artifact)
reject_absolute_or_traversal_paths(entries)
reject_symlinks_hardlinks_and_special_files(entries)
enforce_entry_count_and_size_limits(entries)
require_manifest_allowlist(entries)

extract_safely(entries, staging_directory)
normalize_owner_and_permissions(staging_directory)
scan_files_and_validate_schema(staging_directory)
verify_expected_inventory(staging_directory, signed_manifest)

copy_only_approved_files(staging_directory, fresh_job_workspace)
record_digest_producer_and_validation_result()
```

The key is verifying digest and attestation before trusting the producer, inspecting the archive before extracting, and then verifying the actual inventory. If the manifest sits inside the artifact, verify its signature or cross-check against independent metadata; never let an untrusted producer self-declare which files are allowed. Permission normalization does not replace content and origin verification.

## 20. Rules for cache fallbacks and cache misses

Cache fallbacks can improve speed while complicating trust boundaries. For instance, a release job requests a key for a new lockfile, misses an exact hit, and the system automatically restores an older prefix key. If that prefix was written by another job or branch, the job can receive unexpected data.

For privileged jobs:

- Exact keys must belong to the proper trust domain and be written by authorized producers.
- Never fall back to keys from pull requests, forks, or unprotected branches.
- On cache miss, fetch dependencies from approved registries with integrity verification, or rebuild in a clean environment.
- Record cache misses and fallback sources for traceability.
- Never use stale caches if policy requires newer advisories, toolchains, or packages.
- When the cache backend cannot prove write origin, skip caching in sensitive steps.

Cache misses are normal events. Privileged jobs should have a safe path when no cache exists, rather than widening restore prefixes or using arbitrary caches to maintain speed.

## 21. Managing cache poisoning and workspace contamination incidents

Cache poisoning occurs when data stored in a cache can cause consumers to use unintended contents. Workspace contamination occurs when files or state from a prior job persist and affect a subsequent job. Both can occur simultaneously on persistent runners.

When indicators appear:

1. Stop privileged jobs using the affected cache/workspace.
2. Record cache key, namespace, writer run ID, artifact ID, digest, and runner ID.
3. Invalidate the affected cache key or namespace; do not delete only a single runner's local cache.
4. Quarantine runners if workspaces or filesystems may have been modified.
5. Inspect producer, workflow, event, and commit that wrote the data.
6. Identify which privileged jobs restored and executed files from that data.
7. Revoke credentials if poisoned code may have run inside a high-privilege job.
8. Quarantine artifacts produced during the suspect window and verify provenance.
9. Create clean workspaces/runners, restore from trusted producers, and re-run gates.
10. Fix ACLs, cache keys, restore prefixes, workspace lifecycles, and verification procedures.

If cache poisoning could have altered release binaries, do not merely purge caches and continue deploying. Identify which artifacts were built from affected caches, evaluate digests and build provenance, and rebuild/re-release as needed.

## 22. Designing clean workspaces for privileged jobs

Privileged jobs should start with a fresh workspace having deterministic structure and minimal filesystem permissions. Never reuse directories from other jobs without clear justification. Creating clean workspaces reduces impact from hidden files, symlinks, hooks, environment variables, and leftover outputs.

A reference structure:

```text
privileged-job-<run-id>/
  source/       # Re-checkout verified commit
  staging/      # Downloaded artifacts/caches for inspection
  approved/     # Only verified files copied here
  output/       # Privileged job outputs
  tmp/          # Temporary files, never included in artifacts
```

Directories must be created by the runner system or trusted job bootstrap; never take path names from untrusted payloads. `source` is checked out from the verified commit; `staging` is non-executable; `approved` receives only allowlisted files; `output` holds fresh outputs. When the job ends, delete the workspace or destroy the runner per lifecycle, after preserving required evidence.

## 23. Never let restored data select commands or deployment targets

A manifest may describe artifact files and digests, yet must not be allowed to arbitrarily choose commands, plugins, runner pools, cloud accounts, or environments. If a privileged job reads a config file from an artifact and executes it directly, the producer can steer the job's behavior.

Restrict manifests by schema and allowlist:

- Permit artifact identity, digest, version, and expected file list.
- Disallow `command`, `shell`, `script`, `preDeployHook`, or arbitrary plugins.
- Target environments and cloud accounts are determined by the trusted workflow.
- Runner pools and deploy identities must never be chosen from producer data.
- Fields affecting permissions must come from authenticated metadata or policy control planes.
- Reject unknown fields or mismatched data types via strict schema validation.

If a product requires hooks/plugins, treat them as executable code: review source, pin revisions, verify signatures, and allow only an approved list. Never pack hooks into artifacts from untrusted jobs and run them inside deploy jobs.

## 24. Protecting caches and workspaces on persistent runners

Persistent runners can retain caches across multiple jobs. If jobs of different trust domains run on the same host, ensure they cannot read or write the same cache directories, workspaces, processes, or sockets. Deleting the workspace only at job end can be insufficient if a job is killed abruptly or a malicious script alters cleanup.

Measures:

- Separate OS users and directories per runner/job; permissions prevent other users from reading/writing.
- Use separate volumes or filesystems for jobs of differing trust levels.
- Delete workspaces before assigning a new job; verify cleanup succeeded.
- Never share package caches that may hold executables or hooks between untrusted and privileged jobs.
- Restrict runner agent permissions; jobs must not access agent configs or processes.
- Consider ephemeral runners for jobs handling external code or production credentials.
- Monitor capacity, unfamiliar files, symlinks, and unusual permissions in cache directories.

If cleanup or filesystem partitioning cannot be proven, never run privileged jobs on runners that executed untrusted code. Destroying and provisioning a fresh runner from a clean image is typically more reliable recovery.

## 25. Checklist before a privileged job restores data

Before a job with signing, publishing, deploying, or sensitive-resource access permissions restores caches/artifacts/workspaces, confirm:

- [ ] Producer, repository, workflow, event, ref, commit, and run ID are verified from trusted metadata.
- [ ] Cache namespace or artifact ID belongs to a trust domain the job is authorized to read.
- [ ] Untrusted jobs have no write permissions to cache namespaces used by privileged jobs.
- [ ] Restore keys and fallback prefixes cannot pull data from forks/PRs/unprotected branches into privileged jobs.
- [ ] Caches are not used as a source of truth for binaries or approval decisions.
- [ ] The privileged job's workspace is created fresh; directories writable by prior jobs are not reused.
- [ ] Data downloads into isolated staging, never extracted directly into the execution workspace.
- [ ] Digest, signature, provenance, and policy gates are verified before use.
- [ ] Archives are checked for path traversal, symlinks, hardlinks, special files, and resource limits.
- [ ] Owner, mode, executable bits, and extended attributes are normalized per policy.
- [ ] `.git`, hooks, credentials, environment files, startup scripts, and host configs are excluded unless permitted.
- [ ] Manifests use strict schemas; data cannot self-select commands, runners, identities, or target environments.
- [ ] Only allowlisted files passing scans/validation are copied into the workspace.
- [ ] Cache misses have a safe fallback path; never fall back to lower-trust namespaces.
- [ ] Audits cover producer, cache key/artifact digest, validation results, and consumer job.
- [ ] Procedures exist to invalidate caches, quarantine runners, and revoke credentials upon poisoning detection.

## 26. Operational principles

Privileged jobs must never treat restored caches or workspaces as trusted merely because data came from an internal system. Partition caches by trust domain and enforce write permissions at the backend; never let untrusted jobs write namespaces readable by release/deploy. Avoid broad restore prefixes, never pass raw workspaces across jobs, and never let caches determine release artifact contents.

Create a fresh workspace for privileged jobs, download data into staging, verify producer, run, commit, digest, signature, and provenance, then inspect archives, file types, paths, permissions, manifests, and policy. Copy only approved allowlisted files into the execution workspace. If origin or integrity cannot be verified, skip caching and regenerate data from trusted sources. This prevents data created by lower-trust jobs from becoming code running with the pipeline's high privileges and credentials.
