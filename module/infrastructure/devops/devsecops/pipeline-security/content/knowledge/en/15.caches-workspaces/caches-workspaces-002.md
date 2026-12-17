# Keying Caches by Input Content and Trust Scope

In the `DEVSECOPS_PIPELINE_SECURITY` module, caching reduces dependency download, compilation, and tool preparation time across pipeline runs. However, a cache is data written by one run and read by another. If a cache key does not accurately reflect input contents or fails to distinguish trust boundaries, a job can receive stale, incompatible, or poisoned data from another job.

Caching must be designed along two independent dimensions. **Correctness** requires the key to represent the inputs that affect the cache contents; **isolation** requires that only jobs with the same trust level and purpose can write or read that cache. A key containing a lockfile hash that is shared between untrusted pull requests and release jobs still creates risk. Conversely, a key separated by branch that omits compiler versions or build flags can return incompatible data.

This lesson covers how to select inputs for cache keys, partition caches by repository and trust domain, use controlled restore fallbacks, restrict cached contents, protect workspaces, and test read/write paths. A cache is only a performance optimization; it must never become evidence of origin, integrity, or approval for a release artifact.

## 1. Understanding a cache as a data boundary

A cache is an intermediate repository. A cache-writing job creates state that another job can reuse; a cache-reading job introduces that data into its build or test process. Therefore, cache write and read permissions should be treated as data transfer permissions across runs.

A cache entry typically has:

- **Key:** an identifier computed from input attributes.
- **Path:** the set of files/directories packaged and stored.
- **Restore policy:** the exact key and permitted fallback prefixes.
- **Scope:** repository, branch, project, pipeline, trust class, or namespace used by the platform to restrict access.
- **Lifetime:** retention duration, size limits, and eviction policy.
- **Writer/reader:** workflows, jobs, or principals allowed to create and restore the entry.

```mermaid
flowchart TD
    A[Source + lockfile + toolchain + config] --> B[Normalize inputs]
    B --> C[Generate cache key]
    C --> D[Check scope and trust domain]
    D --> E{Matching entry exists?}
    E -->|Yes| F[Restore cache]
    E -->|No| G[Generate fresh data]
    F --> H[Verify integrity and compatibility]
    G --> H
    H --> I[Build/test and security gates]
    I --> J{Job permitted to write cache?}
    J -->|Yes| K[Save under defined key and scope]
    J -->|No| L[Do not save cache]
```

Not every platform provides the same cache permission model. Some systems restrict by branch, some by project/job, and some allow runners to use a shared cache. Understand the platform's exact read/write rules and verify them with tests; a key name alone does not enforce access permissions.

## 2. Classifying data before caching

Choosing paths is just as important as choosing keys. Only cache data that is regenerable and contains no credentials or sensitive state.

| Data type | Should cache? | Conditions and notes |
|---|---|---|
| Package download cache | Usually yes | Pin lockfile/registry/toolchain; verify package integrity |
| Compiler cache | Possible | Key must include compiler, target, flags, headers, and relevant config |
| Build intermediates | Possible | Partition by source/config/toolchain; verify before use |
| Test dependency cache | Usually yes | Never treat test outputs as gate evidence; re-run required tests |
| Verified tool binaries | Possible | Pin version, checksum/signature, and download source |
| Release build outputs | Do not use cache as release source | Create new artifacts with separate digests and provenance |
| Secrets, tokens, SSH keys, kubeconfig | No | Never store in cache or directories inside cache paths |
| Entire home directory | Discouraged | Likely contains credential helpers, configs, and unexpected data |
| Full workspace | Discouraged | May contain untrusted files, secrets, or stale artifacts |
| Docker credentials/config | No | May contain registry tokens or credential helpers |
| SBOM/provenance/signatures | Do not use cache to replace fresh evidence | Generate and verify against the exact release artifact digest |

Package download caches are generally lower risk than caching an entire build directory. Even so, a package cache is an input to the installer; rely on lockfiles and integrity checks, and prevent the cache from substituting packages outside locked versions.

### Distinguishing caches from artifacts

Caches optimize performance and can be deleted, expired, or regenerated at any time. Artifacts are outputs that must be stored, traced, verified, and handed off across jobs or environments. Do not use caches to transport release binaries, signing results, SBOMs, or provenance as if they were immutable artifacts. Release artifacts require digests, provenance, access policies, and appropriate retention.

## 3. Identifying inputs that affect the cache key

The key must change whenever an input could render the cache contents incompatible. Before designing a key, list the factors that produce the data inside the cache path.

| Input component | Examples | When to include in key |
|---|---|---|
| Operating system | Linux, Windows, macOS | When binaries, paths, or cache format depend on OS |
| CPU architecture | x64, arm64 | When compiler outputs or packages differ by architecture |
| Runtime | Node.js, Python, Java, .NET | When cache depends on ABI or runtime version |
| Compiler/build tool | clang, gcc, Gradle, Maven, MSBuild | When cache format or output changes across tool versions |
| Package manager | npm, pnpm, pip, Poetry, Maven | When cache structure or dependency resolution changes |
| Lockfile | `package-lock.json`, `poetry.lock`, `gradle.lockfile` | When the dependency graph changes |
| Build configuration | `gradle.properties`, `vite.config`, `.cargo/config` | When flags or features change outputs |
| Container base image | Image digest | When system libraries or toolchains in the image change |
| Target/feature | CPU target, platform, optional features | When outputs are generated for different targets |
| Cache schema | `npm-v3`, `compiler-cache-v2` | When cache layout or serialization changes |
| Trust domain | trusted, untrusted, release | When isolating writers and readers |
| Source revision | Commit SHA or source hash | When cache stores outputs tied to specific source |

Not every key needs every field. For example, a package download cache can be reused across branches if the lockfile, registry, and toolchain are compatible; a compiled output cache may require source hashes, compiler flags, and target. Adding every variable reduces cache hits; omitting critical variables causes staleness or incompatibility. Each key should have a clear rationale for correctness and sharing scope.

### Key by content, not merely branch name

A branch name does not fully describe dependencies or build configuration. Two branches can share the same lockfile while using different compiler flags; a single branch can change its lockfile without changing its branch name. Use hashes of input files as primary key components.

For package download caches, hashing the lockfile is a strong signal. For build caches, add hashes of source/config or inputs affecting outputs. Avoid using current timestamps or run IDs by default, as they generate a new key on every run and defeat reuse. Add revision/run IDs only when intentional isolation is needed or data genuinely depends on the run.

## 4. Creating deterministic, versioned keys

A good cache key can be recomputed from the same set of inputs to produce the exact same value. Its structure should be readable, namespaced, and schema-versioned.

General pattern example:

```text
<project>-<trust-scope>-<cache-type>-<schema>-<os>-<arch>-<toolchain>-<input-digest>
```

Examples:

```text
payments-untrusted-npm-v3-linux-x64-node22-<lockfile-hash>
payments-trusted-gradle-v2-linux-x64-jdk21-<build-input-hash>
```

Each element has a specific purpose:

- `project`: prevents accidental cross-project cache usage.
- `trust-scope`: separates data created by untrusted jobs from protected workflow data.
- `cache-type`: avoids mixing package caches, compiler caches, and build intermediates.
- `schema`: enables invalidating old caches when layout changes.
- `os`/`arch`/`toolchain`: avoids restoring incompatible data.
- `input-digest`: binds the cache to the lockfile or relevant input set.

### Hashing inputs

Prefer hashing file contents using platform tools or deterministic scripts. Do not hash filenames or timestamps instead of contents. If multiple files affect a cache, gather them with explicit patterns and ensure no configuration files are missed.

GitHub Actions example for an npm download cache:

```yaml
steps:
  - uses: actions/checkout@<FULL_COMMIT_SHA>

  - name: Restore npm download cache
    uses: actions/cache/restore@<FULL_COMMIT_SHA>
    with:
      path: ~/.npm
      key: npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ github.event_name == 'pull_request' && 'untrusted' || 'trusted' }}-${{ hashFiles('package-lock.json') }}
      restore-keys: |
        npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ github.event_name == 'pull_request' && 'untrusted' || 'trusted' }}-

  - name: Install from the lockfile
    run: npm ci

  - name: Save npm download cache
    if: success()
    uses: actions/cache/save@<FULL_COMMIT_SHA>
    with:
      path: ~/.npm
      key: npm-v3-${{ runner.os }}-${{ runner.arch }}-${{ github.event_name == 'pull_request' && 'untrusted' || 'trusted' }}-${{ hashFiles('package-lock.json') }}
```

`<FULL_COMMIT_SHA>` is a placeholder that must be replaced with a verified action commit SHA. The example uses the `untrusted` namespace for pull requests and `trusted` for other events to express data separation intent. In a production workflow, verify which events are permitted to write the trusted cache; if only pushes to the default branch are allowed, restrict the save condition precisely to `push` and that branch's full ref. Do not treat key-generation expressions as authorization controls.

`npm ci` uses the lockfile and checks integrity against package metadata; the cache only speeds up package downloads. Do not treat a `node_modules` directory from an untrusted cache as proof that dependencies are valid. If caching `node_modules` is necessary, bind the key to lockfile, OS, architecture, and runtime, and account for install scripts and install-time generated content.

### Never allow empty hashes or missing inputs

Some pattern-based hash functions return an empty string if no files match. This can cause different states to collide on the same key. Verify that required files exist before restore/save; if a project has multiple lockfiles, declare all paths explicitly. Use a schema version or an explicit sentinel value when an input is absent rather than silently accepting an empty hash.

## 5. Partitioning caches by trust scope

Cache poisoning occurs when a job can write data that another trusted job restores and consumes. An attacker does not necessarily need to read secrets; merely causing a build or test to use altered binaries, packages, or intermediates suffices.

Common trust domains:

| Trust domain | Write source | Appropriate readers |
|---|---|---|
| Pull request/fork | Jobs processing unreviewed source | Same PR/run or sandboxed jobs at the same trust level |
| Feature branch | Build/test jobs on unprotected branches | That branch or corresponding development environments |
| Protected main | Workflows from reviewed, gate-verified source | Build/release jobs of the protected flow |
| Release | Approved release workflows | Promote/deploy jobs per policy |
| Shared tooling | Approved toolchain administration pipelines | Allowlisted consumers with content verification |

Never allow caches written by pull requests or forks to become a trusted input for publish/deploy jobs. An internal pull request can also contain unreviewed code; classify based on source and job control status, not merely email domains or sender location.

### Namespaces do not replace access permissions

Putting the word `trusted` in a key only distinguishes names. If the platform permits untrusted jobs to write to that cache scope, the namespace does not protect the data. Enforce platform cache permissions, separate projects/runners/credentials, or design the pipeline so untrusted jobs have no write path into namespaces read by release jobs.

Before sharing a cache, verify:

- Which jobs can create entries with this key/prefix?
- Which jobs can restore entries, and under which events/refs?
- Does the platform have branch/project fallbacks or read access from the default branch?
- Which caches can a pull request from a fork read, and in which scope can it write?
- Across which runners, projects, organizations, or tenants is the cache shared?
- Can the cache be overwritten, suffer key collisions, or be restored via a broad prefix?

### Isolating readers and writers

For caches affecting release artifacts, the writer should be a protected, trusted pipeline. Cache-reading jobs must verify contents before use. If writer boundaries cannot be guaranteed, disable caching for sensitive flows or use a dedicated store with explicit access policies.

## 6. Restore keys and cache fallback

Restore keys/prefixes help recover an approximate cache when an exact key does not exist. This improves cache hit rates but increases the chance of receiving stale or differently configured data.

Example:

```yaml
with:
  key: build-v4-linux-x64-clang18-${{ hashFiles('src/**', 'include/**', 'CMakeLists.txt', 'cmake/**') }}
  restore-keys: |
    build-v4-linux-x64-clang18-
```

Such fallbacks should only be used if the build system can verify and update data from the older cache. If ABI, compiler flags, target, or cache schema changes, bump the version prefix to avoid restoring incompatible data.

### Restore ordering

Design restore order from most specific to least specific:

1. Full key with all input digests.
2. Key preserving OS, architecture, toolchain, and trust scope while omitting a subset of regenerable inputs.
3. No restore if no matching cache exists; generate fresh data.

Do not use generic prefixes like `build-` if they could match caches from other toolchains, OSes, or trust domains. Never fall back across a trust boundary to boost hit rate.

### A stale cache is not verified output

A successful restore only means the platform found an entry matching the key/prefix. It does not prove the files inside are accurate, unmodified, or created by a trusted builder. After restoring, the build tool must verify checksums/manifests or self-validate contents; tests and security gates must still run per policy.

## 7. Preventing cache poisoning

Cache poisoning can happen through several paths:

- A PR job writes modified binaries or packages to a cache restored by a release job.
- A user with branch write access creates a cache key matching a trusted flow's key.
- An overly broad restore prefix restores a cache from a different toolchain version.
- A job on a shared runner mistakenly reads a cache directory left behind by a prior job.
- Dependency install scripts modify the package cache or create files consumed by later runs.
- A cache contains modified compiler outputs built incrementally without verification.
- A cache is synced from a shared bucket using overly broad write credentials.

Mitigations:

1. Partition caches by trust domain and project.
2. Restrict writers; allow only trusted pipelines to write caches used for releases.
3. Never use caches from PRs/forks as inputs to jobs holding secrets or publish permissions.
4. Pin dependencies/toolchains and include compatibility factors in keys.
5. Verify integrity/manifests after restore; discard invalid caches.
6. Separate runners and storage between untrusted jobs and release jobs.
7. Never allow caches to bypass tests, scans, provenance, or policy gates.
8. Maintain the ability to purge caches by key, project, and trust scope during incidents.

If the build system supports signed remote execution/caching or content-addressed storage, configure builder identities and separate write permissions. Content-addressed keys detect digest mismatches, but do not inherently verify whether the writer was trustworthy.

## 8. Controlling cache read/write permissions across CI platforms

Platforms implement caching differently. Do not transfer assumptions from one platform to another.

### GitHub Actions

GitHub Actions caches have keys, versions, and branch/ref scoping; caches from the default branch can be accessed by other branches according to platform rules, whereas caches created from pull requests are scoped to the merge ref and must not be treated as globally shared caches across all flows. Specifics of fork pull request cache read access and fallback lookup behavior should be checked against current GitHub documentation and repository policies.

Notes:

- Pin cache actions by full commit SHA.
- Use keys with OS/arch, cache schema, trust namespace, and input hashes.
- Avoid broad restore prefixes or using untrusted caches for releases.
- Separate `restore` and `save` when exact control over which job writes is needed.
- Only save trusted caches from allowlisted events/refs; do not rely solely on key naming.
- Never store secrets or release artifacts.

### GitLab CI

GitLab CI lets you configure `cache:key`, `files`, `prefix`, `paths`, and policies like `pull`, `push`, or `pull-push` depending on the version. Key by lockfiles with a prefix reflecting project/trust domain; restrict jobs with `policy: push` to avoid multiple jobs overwriting the same cache. Check runner executors, shared cache backends, and access permissions across branches/projects.

### Jenkins and self-managed runners

Jenkins or self-managed runners may use workspaces, local cache directories, or remote object stores. Local caches on nodes often persist across jobs and can be read by other jobs running under the same OS account. Use ephemeral agents, separate users, isolated volumes, and bucket policies per project/trust class. Do not share `$HOME`, Maven local repositories, or Docker layer caches across jobs of different trust levels without controls.

### Container/build caches

BuildKit, remote compiler caches, or registry caches may be shared across builders. Separate cache read/write credentials, verify image/base digests, and partition by platform and trust class. Never let pull requests write caches consumed directly by trusted production builders.

## 9. Example of partitioning caches between untrusted and trusted jobs

A pipeline may run tests on pull requests and produce release builds on pushes to a protected branch. Both jobs can use the same type of package cache, but must have separate namespaces and write permissions.

```yaml
name: build-with-isolated-cache

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Restore dependency cache
        uses: actions/cache/restore@<FULL_COMMIT_SHA>
        with:
          path: ~/.npm
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-untrusted-${{ hashFiles('package-lock.json') }}
          restore-keys: |
            npm-v3-${{ runner.os }}-${{ runner.arch }}-untrusted-
      - run: npm ci
      - run: npm test
      - name: Save untrusted dependency cache
        if: success()
        uses: actions/cache/save@<FULL_COMMIT_SHA>
        with:
          path: ~/.npm
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-untrusted-${{ hashFiles('package-lock.json') }}

  release-build:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - name: Restore trusted dependency cache
        uses: actions/cache/restore@<FULL_COMMIT_SHA>
        with:
          path: ~/.npm
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-trusted-${{ hashFiles('package-lock.json') }}
          restore-keys: |
            npm-v3-${{ runner.os }}-${{ runner.arch }}-trusted-
      - run: npm ci
      - run: npm run build
      - name: Save trusted dependency cache
        if: success()
        uses: actions/cache/save@<FULL_COMMIT_SHA>
        with:
          path: ~/.npm
          key: npm-v3-${{ runner.os }}-${{ runner.arch }}-trusted-${{ hashFiles('package-lock.json') }}
```

The SHAs are placeholders that must be replaced with verified commits. The example illustrates separate namespaces; verify the cache scoping GitHub enforces for branches, the default branch, and pull requests. The release job does not restore `untrusted` keys, and the PR job is not granted write access to the `trusted` namespace. If policy requires only the default branch to write the trusted cache, keep the save condition bound to the exact event/ref. The release job still runs `npm ci`, required tests/gates, and dependency verification; caching does not replace those steps.

A safer option for small projects is disabling caching in untrusted jobs and only using trusted caches for protected pipelines. Dependency download costs increase, but writer count drops and data boundaries simplify.

## 10. Keying caches for compilers and build outputs

Compiler/build caches are typically sensitive to more inputs than package download caches. For example, a C/C++ build cache must consider compiler version, target architecture, sysroot, flags, include paths, build configuration, and headers. A Java/Gradle cache may depend on JDK, Gradle version, plugins, dependency locks, and build scripts. A frontend cache may depend on Node, package manager, lockfile, bundler config, target environment, and feature flags.

Conceptual key example for CMake/ccache:

```text
payments-trusted-ccache-v5-linux-x64-clang18-release-<source-and-config-digest>
```

The digest should include the set of files/configs that actually affect compilation. If the key hashes only `CMakeLists.txt` while omitting compiler flags or toolchain files, the cache can be reused incorrectly. If the cache output contains object files, do not use it as a release artifact; final linking/building must still follow the controlled process.

### Choosing the right hash granularity

- Package download cache: hash the lockfile and necessary registry/manager configuration.
- Compiler cache: hash compiler/toolchain, target, flags, and compilation inputs.
- Build intermediates: hash source/config and dependency digests.
- Test fixture cache: hash fixture data and schema; re-run tests to verify behavior.
- Container layer cache: bind Dockerfile, base image digest, non-sensitive build args, and platform.

Do not put secrets into keys or build args just to differentiate caches. Secrets may rotate, and keys must never contain sensitive values. If outputs depend on credentials or access permissions, redesign so credentials do not affect cache contents, or do not cache that output.

## 11. Workspaces and caches on shared runners

Cache backends and local workspaces are distinct mechanisms. A workspace typically holds source checkouts, build files, logs, and outputs. Caches may be fetched from remote storage; workspaces can persist on a runner if the platform reuses machines.

For self-managed runners:

- Use an isolated workspace per job/run and prevent untrusted jobs from reading prior job directories.
- Delete workspaces, temporary directories, and generated files after each job completes.
- Do not share OS accounts or home directories across trust domains.
- Separate Docker daemons/layer caches, package caches, and compiler caches by permissions.
- Restrict symlinks and path traversal when restoring archives/caches.
- Destroy ephemeral runners after sensitive jobs; cleanup scripts are insufficient if the host could be compromised.
- Control disk snapshots, backups, swap, and volume persistence.

Never store credentials in a workspace and rely on cache cleanup. Files such as `.npmrc`, `.pypirc`, kubeconfig, SSH keys, cloud configs, `.docker/config.json`, signing keys, and token helpers must sit outside cache paths and be deleted according to a separate secret lifecycle.

### Path controls during restore

Caches or archives can contain unusual filenames, symlinks, or traversal paths. Use up-to-date extraction tools, confine paths within the target directory, and do not run scripts merely because they appear in a cache. If a cache is restored into a workspace with untrusted source, do not execute binaries/scripts from the cache with elevated privileges.

## 12. Checking integrity and compatibility after restore

A cache hit does not equate to a valid cache. Jobs should verify restored data according to cache type.

| Cache | Post-restore check |
|---|---|
| Package download | Lockfile, checksum/integrity, registry, and package signatures if available |
| Compiler cache | Toolchain version, target, build flags, cache format, and checksums when supported |
| Build intermediates | Input manifest digest, source/config revision, and file ownership |
| Container layer cache | Base image digest, build definition, and builder identity |
| Tool binary | Version, checksum/signature, and allowlisted download source |
| Shared remote cache | Writer identity, access log, object digest, and namespace |

If cache validation fails, delete the entry or bypass the cache and regenerate data. Do not patch cache files to force checks to pass; do not relax security gates to preserve cache hits. Cache misses/validation failures can be logged without placing sensitive contents into logs.

### A cache key is not a signature

A lockfile hash in a key identifies the lockfile contents the job expects. It does not prove the package files inside the cache correspond to that lockfile. Package manager integrity metadata, artifact signatures, or verified manifests provide the actual proof. Distinguish the digest used to select a cache from the digest used to verify restored data.

## 13. Never letting caches bypass security gates

Some pipelines cache scan, test, or build results to save time. Distinguish reusable computation data from security decisions that must be confirmed for the exact source revision.

- Do not use old scan results if source, dependencies, rule sets, or scanner versions changed.
- Do not use test results from another commit to mark the current commit as passing a gate.
- Do not deploy cached artifacts without verifying digest/provenance.
- Never trust `passed` status files, markers, or JSON in a cache if an untrusted job can write to it.
- Bind any reusable result to source SHA, input digest, scanner/policy version, and timestamp.
- When compatibility cannot be proven, re-run scans/tests or reject the gate.

Caches can help reuse computed data, but release decisions must be freshly generated or re-verified against current policy. Never let a cache hit automatically flip a job status to success.

## 14. Invalidation, eviction, and handling poisoned caches

Stale caches must be invalidated when inputs, schemas, toolchains, or trust policies change. Bumping a version prefix to move to a new namespace is straightforward; delete old entries via administrative APIs when reclaiming capacity or responding to incidents.

Cases requiring invalidation:

- Lockfile or package registry configuration changes.
- Compiler, runtime, OS image, or architecture changes.
- Build flags, features, targets, or toolchain files change.
- Cache format/schema or serialization changes.
- A cache-producing component is compromised or has a vulnerability allowing output tampering.
- A shared runner is suspected of compromise.
- Trust domain or writer/reader permissions change.
- A cache accidentally contains secrets, artifacts, or out-of-scope data.

Response procedure:

1. Stop jobs writing caches to the affected namespace.
2. Identify keys, prefixes, projects, branches, runners, and timeframes potentially impacted.
3. Purge affected caches or bump the cache schema version to prevent restores.
4. Inspect writer/reader logs, source revisions, and output contents of affected runs.
5. Revoke credentials if runners or cache-writing jobs could have read secrets.
6. Rebuild artifacts from verified source and dependencies without reusing suspect caches.
7. Add tests preventing untrusted writers from writing to trusted scopes and re-verify policy.

Automatic eviction by age or capacity is not incident response. When poisoning is suspected, block access and investigate the writer rather than waiting for the cache to expire.

## 15. Testing cache keys and trust boundaries

Cache tests should prove two things: identical valid inputs can reuse caches when permitted; changing inputs or trust scopes yields distinct keys/access paths and does not leak data.

| Scenario | Expected result |
|---|---|
| Unchanged lockfile, same OS/toolchain/trust scope | Key is stable and can hit cache |
| Lockfile changes | Input digest changes; exact old entry is not restored |
| Compiler or runtime changes | Key changes or validation rejects old cache |
| Build flags/target change | Different key for incompatible output |
| Pull request writes cache | Writes only to scope permitted for untrusted jobs |
| Release job restores cache | Does not receive caches written by PR/fork |
| Broad restore prefix | Does not match caches of other projects, OSes, toolchains, or trust domains |
| Cache contains credential file | Scanner/policy detects it; cache is blocked and credentials handled |
| Invalid cache manifest/digest | Cache bypassed, validation failure logged, and rebuilt |
| Reused runner | Workspace/local cache does not leak data from previous job |
| Simulated cache poisoning | Gate rejects altered data or wrong-digest artifact |
| Cache backend unreachable | Build can proceed uncached per policy; checks are not bypassed |

### Testing key stability

Change one input at a time and observe the key:

1. Keep all files/configs unchanged and re-run; key must match.
2. Change lockfile; dependency cache key must change.
3. Change compiler/toolchain or target; build cache key must change.
4. Change trust scope; keys must separate.
5. Change a source file not affecting package cache; package cache may retain key, but build output cache must change if source affects output.
6. Delete a required lockfile; pipeline must fail validation or take an explicit path, never produce a shared empty key.

### Testing writer/reader permissions

Create a benign marker entry in a sandboxed job with identifiable content. Attempt to restore it from a job in the same trust domain and from a release job in another trust domain. Confirm the platform denies unauthorized access; if the cache backend permits broad reads, keep sensitive data out of caches and never use untrusted entries in privileged tasks.

## 16. Observing and auditing caches

Logs/cache inventories should explain why an entry was used, who created it, and where the data went. Record:

- Cache key or identifier hash without sensitive data.
- Cache type, path policy, schema version, and trust namespace.
- Repository/project, workflow run ID, job ID, branch/ref, and source SHA.
- Writer identity, reader identity, creation/restore/save timestamps, and outcome.
- Input digests, toolchain versions, and validation results.
- Cache hit/miss, matched fallback prefix, and reasons for skipping cache.
- Purge/invalidation events, actor, and reason.

Never log cache file contents, tokens, secrets, or credential paths that could reveal sensitive details. If keys contain internal branch/commit names, consider logging hashes or identifiers per data policy.

Monitor for anomalies such as a PR job writing to a trusted namespace, cache keys created with unfamiliar prefixes, sudden spikes in cache volume, cross-trust-domain cache hits, runners reading caches outside their project, or build outputs changing when only the cache changed.

## 17. Efficiency and quality metrics

Measure cache efficiency alongside security quality:

- Cache hit rate by cache type, trust domain, and project.
- Build time saved after accounting for validation overhead.
- Percentage of keys including full lockfile/config hashes and toolchain versions.
- Percentage of cache entries created by allowlisted writers.
- Fallback restore count and rate of fallbacks rejected by validation.
- Number of cache namespaces shared between untrusted jobs and release jobs.
- Count of credentials, artifacts, or out-of-scope data detected in caches.
- Time to purge caches after detecting poisoning or compromise.
- Percentage of ephemeral runners and rate of workspaces cleaned after jobs.

Do not optimize hit rates by dropping trust scopes or using broad prefixes. High cache hits that produce incompatible data or cross trust boundaries increase investigation costs and release risk.

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Key contains only branch name | Does not reflect lockfile, toolchain, or flags | Hash input contents and add compatibility environment |
| Key omits OS/arch | Restores incompatible binaries | Include OS, architecture, and target |
| Using `latest` or unpinned toolchains | Cache may mix outputs across versions | Pin toolchains and put versions in keys |
| Sharing caches between PR and release | Cache poisoning via untrusted jobs | Separate trust namespaces and writer policies |
| Trusting the word `trusted` in key | Untrusted jobs can still write if backend permits | Enforce permissions at backend/project/runner |
| Overly broad restore prefix | Receives stale or different-toolchain data | Fall back from exact to narrow, verify post-restore |
| Caching entire workspace or home | Secrets and sensitive files get stored | Cache only specific regenerable directories |
| Using cache instead of artifact | Loss of provenance, digest, and proper retention | Create dedicated artifacts and verify before deploy |
| Using cache to skip tests/scans | Gates may apply to different source | Bind results to SHA/policy version or re-run |
| Shared runners without cleanup | Later jobs can read prior job data | Per-job workspaces, separate users, ephemeral runners |
| Not purging poisoned caches | Malicious entries continue being restored | Stop writer, purge scope, and rebuild |

## 19. Cache design checklist

- [ ] Cache is classified as package download, compiler, build intermediate, or other data.
- [ ] Cache paths contain only regenerable data and no secrets/credentials.
- [ ] Keys include clear project/cache type/schema version.
- [ ] Keys reflect lockfile, config, toolchain, OS/arch, and inputs affecting data.
- [ ] Input hashes are computed from contents and never unexpectedly empty.
- [ ] Trust scopes separate untrusted jobs, protected branches, and releases.
- [ ] Backend enforces writer/reader permissions; namespaces are not merely strings in keys.
- [ ] Restore fallbacks are narrow, do not cross trust boundaries, and undergo compatibility checks.
- [ ] Cache hits do not skip tests, scans, provenance, or approvals.
- [ ] Release artifacts are stored separately with digests/provenance and access policies.
- [ ] Runners/workspaces are isolated and cleaned; no out-of-policy shared home/volumes.
- [ ] Allow/deny tests exist for keys, writers, readers, poisoning, and cache misses.
- [ ] Inventory, audit logs, purge procedures, and accountable owners are in place.

## 20. Self-assessment questions

1. Which files and configurations actually determine the contents of the cache currently in use?
2. If the lockfile stays unchanged while the compiler or build flags change, does the key change?
3. Can a pull request/fork job write an entry that a release job will restore?
4. How does the cache backend restrict permissions by branch, project, runner, or trust domain?
5. Could a restore prefix match caches from another OS, toolchain, or trust level?
6. Could the cache contain tokens, registry configs, SSH keys, kubeconfig, or home directory files?
7. If a cache hits but integrity checks fail, does the pipeline fail closed or rebuild?
8. Are test/scan results or release binaries reused from cache without verifying source SHA/digest?
9. Can shared runners leave workspaces or local caches behind for subsequent jobs?
10. When poisoning is suspected, can the organization identify writers, readers, purge entries, and revoke related credentials?

Keying caches by input contents ensures data is reused strictly with the dependencies, toolchains, and configurations that produced it. Partitioning caches by trust scope prevents data from uncontrolled jobs from entering release flows. When combining both principles with clear writer/reader permissions, post-restore integrity checks, and short-lived workspaces, caching accelerates pipelines without becoming a bypass across trust boundaries.
