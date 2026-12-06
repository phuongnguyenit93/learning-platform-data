# Sharing Caches Between Jobs Without Relying on Cache for Correctness

Caching shortens image build times by reusing previously built layers, downloaded packages, or compilation outputs from prior runs. In CI/CD, jobs often run on different runners or builders, so sharing caches can cut dependency download and rebuild overhead. However, a cache is a performance optimization, not an authoritative artifact input. A correct build must still succeed when the cache is empty, deleted, expired, incompatible, or populated by another job.

To share caches safely, separate BuildKit layer caches from mutable build tool cache mounts; scope cache keys by project, target, architecture, and trust domain; handle concurrent writes; verify dependency integrity; and never let the cache dictate the final software versions. A cache miss should only make a build slower. Likewise, a cache hit must never bypass input declarations, artifact verification, or security checks.

In the **Integrating Images into Continuous Integration and Delivery** chapter, learners explore how to structure image builds, reuse outputs across jobs, and keep pipelines repeatable. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle.

## 1. What Problems Does Caching Solve in an Image Pipeline?

An image build may pull base images, install OS packages, download application dependencies, compile source code, run tests, and package artifacts. Repeating all of that on every job increases wait times and traffic to registries and package repositories.

Common cache types:

- BuildKit layer cache: reuses instruction results when relevant inputs have not changed according to cache rules.
- BuildKit cache mount: preserves a cache directory that package managers or compilers can reuse across build executions.
- External build cache: stores BuildKit caches in a registry or CI backend so other jobs can import them.
- CI dependency cache: stores downloaded packages or tool directories under a CI platform cache key.
- Compiler cache: stores object files or compilation results reusable when source and toolchains are compatible.

These cache types have different lifecycles and invalidation rules. Do not lump them all together as "Docker cache" and apply the same clearing, sharing, or inspection logic.

### 1.1. Cache Is a Performance Optimization

A correct pipeline must be able to complete in all of these scenarios:

- A job runs on a fresh runner with no cache.
- The cache key changes and no matching entry exists.
- The cache backend is temporarily unreachable.
- The cache is evicted under a retention policy.
- The cache comes from another branch or untrusted job.
- Two jobs run concurrently and update the cache simultaneously.

If a missing cache causes a build to fail, omit required files, or skip artifact generation steps, the pipeline depends on hidden state. Fix the dependency graph and build instructions so all required inputs are declared explicitly.

### 1.2. A Cache Hit Does Not Prove Artifact Correctness

A cache hit only tells you the tool found an entry with a matching key under its caching rules. It does not prove dependencies came from trusted sources, the toolchain was right, the cache was not poisoned by an untrusted job, or the artifact passed testing and scanning. You still need lockfiles, checksums, signatures/provenance, tests, and policy gates.

## 2. Distinguishing Cache Types

| Cache Type | Contents | Reuse Scope | Key Considerations |
|---|---|---|---|
| BuildKit layer cache | Instruction results and filesystem layers | Builds sharing identical inputs under invalidation rules | Instructions with undeclared external inputs may be reused even when external sources changed |
| BuildKit cache mount | Mutable directory for package/compiler caches | Builds sharing the same builder/cache mount identity | Not an output layer; contents may be stale or incomplete |
| Registry cache exporter | Cache records/layers exported to a registry | Other jobs or builders that can import it | Requires managing cache references, write permissions, and update contention |
| CI cache | Files/directories saved by CI platform by key | Other jobs within CI permissions and policy scope | Cache keys, restore keys, and trust boundaries are critical |
| Compiler cache | Compilation outputs keyed by source and toolchain | Compatible compilations | Must differentiate compiler configs, flags, platforms, and dependencies |

### 2.1. BuildKit Layer Cache

BuildKit can reuse instruction outputs when the inputs it tracks remain unchanged. For `COPY` or `ADD`, file contents and relevant metadata determine the cache key. For `RUN`, BuildKit does not automatically re-run the command simply because data on a remote package repository changed; if the instruction and its cache-key inputs are unchanged, the cached layer may be reused.

Example:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl
COPY . /app
~~~

If the `RUN` layer gets a cache hit, `apt-get update` does not re-execute. Newer packages appearing in the remote repository do not automatically invalidate the cache. If you want updated packages, establish an explicit update policy, intentionally change cache inputs, or schedule builds with proper testing.

### 2.2. BuildKit Cache Mount

A cache mount provides a storage directory that `RUN` commands can reuse:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
COPY . .
RUN npm run build
~~~

`/root/.npm` is npm's cache. When the cache mount is empty, npm still downloads packages per the lockfile. When warm, npm downloads faster. Dependencies are installed into the stage's filesystem by `npm ci`; the cache mount is not the sole required storage for the application's dependencies.

Cache mounts can persist on a builder and be reused across builds. Do not assume cache mounts are automatically exported/imported identically to layer caches across every backend. Verify how your builder, runner, and BuildKit version handle cache mount persistence.

### 2.3. External Cache

External caching allows jobs to import caches from a registry or CI backend. Example using a registry:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/orders-api:buildcache,mode=max \
  --tag registry.example.com/team/orders-api:build-123 \
  --push \
  .
~~~

`--cache-from` reads previously exported cache; `--cache-to` exports cache from the current build. `mode=max` requests exporting caches for intermediate stages as well, rather than only layers needed by the final image, depending on the backend and BuildKit version.

Cache references should be separate from release image tags. Caches are regenerable, replaceable data; never use a cache tag as a deployment tag.

## 3. Sharing Caches Between Jobs

In CI, each job may run on an isolated runner or builder. Common sharing approaches include:

1. Using a BuildKit external cache backend such as a registry or GitHub Actions cache.
2. Using a managed shared builder with restricted permissions.
3. Storing package caches in CI cache with structured keys.
4. Using a dedicated caching service for compilers or dependency managers.
5. Passing immutable artifacts between jobs rather than having downstream jobs rediscover outputs via cache.

The choice depends on your CI platform, cache type, data size, cross-branch trust level, and isolation needs.

### 3.1. External Registry Cache

A dedicated cache reference structure can serve multiple jobs:

~~~text
registry.example.com/team/orders-api:buildcache-main
registry.example.com/team/orders-api:buildcache-feature-123
registry.example.com/team/orders-api:buildcache-linux-amd64
registry.example.com/team/orders-api:buildcache-linux-arm64
~~~

Feature jobs can import caches from `main` plus their branch-specific cache, then export to the branch cache. Release jobs can import controlled caches and export authoritative caches per policy.

Do not let all branches overwrite the exact same cache reference concurrently. Multiple writers can race on manifests or point the cache reference to a different job's output. Use separate cache refs per job/branch or serialize updates to authoritative caches.

### 3.2. GitHub Actions Cache Backend

With Buildx in GitHub Actions, the `gha` backend can import/export cache:

~~~yaml
- name: Build and push
  uses: docker/build-push-action@v6
  with:
    context: .
    push: true
    tags: ghcr.io/example/orders-api:commit-123
    cache-from: type=gha,scope=orders-api-linux-amd64
    cache-to: type=gha,mode=max,scope=orders-api-linux-amd64
~~~

This backend relies on runtime tokens and configuration provided by GitHub Actions; it is not a universal registry cache for arbitrary runners. Review storage limits, retention, and rate limits of your platform. Isolate scopes across images, targets, and platforms so jobs do not overwrite unrelated caches.

### 3.3. CI Cache Keys

If saving package caches directly via CI cache features, the key should reflect all inputs affecting contents:

- Runner operating system and architecture.
- Compiler or runtime version.
- Package manager version.
- Lockfile or dependency checksum.
- Build target and compiler configuration.
- Base image or toolchain version where relevant.
- Trust domain or branch type.

Conceptual key example:

~~~text
linux-amd64-node22-npm10-orders-api-package-lock-HASH
~~~

This is an illustrative naming convention, not the exact syntax of a specific CI system. Hashing the lockfile invalidates the cache when the dependency graph changes. Even if restore keys allow fallback to a close cache match, the package manager must still verify packages against the lockfile and integrity metadata.

## 4. Choosing Cache Keys and Sharing Scope

Overly broad cache keys risk sharing incompatible data across environments. Overly narrow cache keys reduce hit rates, though they are generally safer for isolation.

### 4.1. Segregate by Project and Target

Do not share a cache mount ID across incompatible projects or toolchains. Scope IDs by project, package manager, and target:

~~~dockerfile
RUN --mount=type=cache,id=orders-api-npm-linux-amd64,target=/root/.npm \
    npm ci
~~~

If building multiple targets concurrently, include platform or runtime version in the ID when cache data can diverge. IDs separate namespaces, though they are not an authentication or access-control mechanism.

### 4.2. Segregate by Trust Domain

Do not share writable caches between untrusted pull request jobs and production release jobs if the cache can influence build outputs. A malicious pull request could alter scripts, pollute the cache, or generate artifacts affecting subsequent jobs.

Separate caches across forks/untrusted pull requests, controlled internal branches, `main`/releases, and production builds with push permissions. Untrusted jobs must never write to caches consumed by trusted release jobs.

### 4.3. Keep Secrets Out of Cache Keys and Cache Contents

Never put tokens, passwords, or private keys into cache keys. Keys often appear in logs, metadata, and CI UIs. Package manager caches must also never contain credentials or authentication configs. If a tool writes tokens into its cache directory, configure it to use a separate secret store or exclude authentication files from the cache.

A cache is not a secret manager. Cache read/write access must be restricted and retention defined.

## 5. Concurrent Writes and Consistency

Multiple jobs may read or write the same cache simultaneously. Behavior depends on the backend:

- Some package managers allow concurrent reads but require locking when updating indexes.
- Some cache backends replace references atomically, meaning the last writer overwrites earlier writers' pointers.
- A shared builder can share cache mounts across parallel builds.
- Cache filesystems can become corrupted if tools do not support concurrent access.

### 5.1. Use `sharing=locked` When Serialization Is Needed

BuildKit supports a `sharing` attribute for cache mounts:

| Value | Behavior |
|---|---|
| `shared` | Multiple builds can use the cache concurrently |
| `private` | Each build gets an isolated cache per BuildKit semantics |
| `locked` | Subsequent builds wait for cache access until the previous build releases the lock |

Example with `apt`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends ca-certificates
~~~

`sharing=locked` is useful when a package manager must prevent concurrent processes from mutating the same metadata or cache. Avoid applying `locked` blindly to every cache since it reduces concurrency. Choose based on tool behavior.

### 5.2. Separate Cache Refs for Concurrent Writers

Example with two jobs:

~~~text
job feature-A -> cache:orders-api-feature-A
job feature-B -> cache:orders-api-feature-B
job release   -> import cache:orders-api-main
job release   -> export cache:orders-api-release-RUN-ID
~~~

Once trusted jobs succeed, a controlled promotion step can update the `main` cache. If multiple writers must target an authoritative ref, serialize publishing or use a backend with verified concurrency semantics.

### 5.3. Corrupted Caches Must Be Recoverable

Pipelines need a recovery path:

- Detect cache read/extraction errors.
- Discard the corrupted cache entry and retry with a clean build.
- Never automatically lower security checks or skip tests to work around cache errors.
- Log the cache key, backend, and originating job.
- Support scoped cache deletion without affecting released artifacts.

If a build only succeeds when a specific cache exists, locate the missing file or dependency that was not properly declared in the build graph.

## 6. Never Let Layer Cache Mask Changing Inputs

BuildKit only invalidates cache based on inputs modeled in the build graph and instruction rules. A `RUN` command fetching an external resource without a declared version or checksum can remain cached even when remote content changes.

Example:

~~~dockerfile
RUN curl -fsSL https://example.com/tool/latest -o /usr/local/bin/tool
~~~

The `latest` URL may return a different binary over time, yet the layer cache may be reused because the instruction text did not change. Build output then depends on whether a cache hit or miss occurred.

### 6.1. Pin Versions and Checksums

Better:

~~~dockerfile
ARG TOOL_VERSION=1.8.4
ARG TOOL_SHA256=EXPECTED_SHA256
RUN curl -fsSLo /tmp/tool.tar.gz \
      "https://example.com/tool/releases/$TOOL_VERSION/tool-linux-amd64.tar.gz" && \
    echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c - && \
    tar -xzf /tmp/tool.tar.gz -C /usr/local/bin
~~~

In real pipelines, checksums must come from trusted release sources and be reviewed. Never use a dummy string like `EXPECTED_SHA256` as an actual build value. For critical binaries, packages, or archives, verify signatures or provenance if provided by the publisher.

### 6.2. Pin Base Images

Base image tags can also change. To control input contents, reference base images by digest:

~~~dockerfile
FROM node:22-bookworm-slim@sha256:BASE_IMAGE_DIGEST
~~~

When updating a base image, change the digest via a reviewed, scanned, and tested change. `--pull` requests checking for newer images from the registry, though if the Dockerfile pins a digest, the content remains locked to that digest.

### 6.3. Lock Dependencies

Use lockfiles and reproducible install modes:

~~~dockerfile
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
~~~

`npm ci` installs from `package-lock.json` and checks consistency between the manifest and lockfile. The npm cache only avoids re-downloading tarballs; it must never decide package versions.

For Python, use hashed requirements locks with hash verification enabled:

~~~text
package-a==2.4.1 \
    --hash=sha256:FULL_PACKAGE_HASH
~~~

~~~dockerfile
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --require-hashes -r requirements.txt
~~~

For Go, keep `go.mod` and `go.sum`; for Rust, keep `Cargo.lock`; for other ecosystems, use equivalent lock/checksum mechanisms. Lockfiles must be intentionally updated and reviewed as source code.

## 7. Package Manager Caches Must Not Be Mandatory Dependencies

Cache mounts normally hold downloaded packages or metadata for reuse. If the cache is empty, the package manager must fetch dependencies from declared sources. If the cache contains corrupted files, the package manager must verify or re-download them against integrity metadata.

### 7.1. npm

~~~dockerfile
RUN --mount=type=cache,id=orders-npm,target=/root/.npm \
    npm ci
~~~

The lockfile defines the dependency tree; the npm cache reduces network load. Never copy `node_modules` from a cache mount into a runtime image without verifying how it was built and its compatibility.

### 7.2. pip

~~~dockerfile
RUN --mount=type=cache,id=orders-pip,target=/root/.cache/pip \
    pip install --require-hashes -r requirements.txt
~~~

Hashes in `requirements.txt` verify downloaded artifacts. If the cache is cleared, `pip` downloads again; if the cache lacks a matching package, the build must still fetch the exact version from the configured index.

### 7.3. Go Modules

~~~dockerfile
RUN --mount=type=cache,id=orders-go-mod,target=/go/pkg/mod \
    go mod download
~~~

`go.sum` records module checksums to verify contents. The module cache avoids re-downloading but does not replace `go.mod`/`go.sum` or module governance policies.

### 7.4. Rust/Cargo

~~~dockerfile
RUN --mount=type=cache,id=orders-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=orders-cargo-git,target=/usr/local/cargo/git \
    cargo build --locked --release
~~~

`--locked` enforces using `Cargo.lock` without silently altering dependency resolution. Consider separating `target` directories when sharing compiler caches across differing platforms or build profiles.

## 8. Compiler Caches and Intermediate Artifacts

Compiler caches reduce compile time when source files change partially. However, cache keys must include everything affecting object files:

- Compiler version and target triple.
- Compiler flags, optimization levels, and feature flags.
- Headers, generated code, and build scripts.
- ABI, libc, and toolchain sysroot.
- Environment variables affecting compilation.
- Platform and CPU architecture.

For example, `sccache` in Rust or C/C++ builds can reuse compilation outputs. If keys fail to differentiate compilers or flags, incompatible cache entries can cause build errors or corrupted artifacts.

Never share one compiler cache across all projects and toolchains merely because they belong to the same compiler family. Segregate by toolchain identity and build configuration.

## 9. Cache Poisoning and Trust Boundaries

Cache poisoning occurs when cache data is written by an untrusted source and consumed by a trusted job as if verified. Impacts can include:

- Reusing tampered binaries or packages.
- Injecting malicious generated files into artifacts.
- Skewing build or test results.
- Exposing private source or dependencies through shared caches.
- Polluting release caches with data produced by pull requests.

### 9.1. Do Not Allow Untrusted Pull Requests to Write Release Caches

A pull request from a fork can alter Dockerfiles, scripts, or build commands. If that job writes to the same cache namespace as releases, future release jobs could consume caches created by untrusted code.

Mitigations:

- Use dedicated cache namespaces for forks/untrusted jobs.
- Block write access to production/release caches for untrusted pull requests.
- Only promote caches from jobs that have passed policy gates.
- Separate cache read and write credentials where supported by the backend.
- Prevent untrusted jobs from accessing secrets needed to publish artifacts.

### 9.2. Caches Do Not Replace Package Verification

Package managers must verify checksums, signatures, or integrity metadata. If a tool lacks strong integrity verification, use trusted package sources, controlled artifact mirrors, and additional verification checks.

Never skip checksum verification simply because a package was downloaded in a prior job. Caches can become corrupted, tampered with, or out of sync with lockfiles.

### 9.3. Protect Private Caches

Caches can hold source code, internal binaries, private packages, or configuration files. Read permissions on a cache must match read permissions on that source/artifact. Never store secrets in caches; never share caches across tenants or projects with different trust levels unless the backend guarantees isolation.

### 9.4. Never Treat a Cache Hit as Proof of Provenance

A cache entry does not prove which commit, builder, or identity created an artifact. Caches do not replace digest-bound provenance. For critical releases, build or verify artifacts under your organization's provenance process.

## 10. Ensuring Correct Builds When the Cache Is Empty

An essential test is running a clean build in an environment without cache. The build must fetch all inputs, execute all steps, and produce a valid artifact.

Example:

~~~bash
docker buildx build \
  --no-cache \
  --pull \
  --tag orders-api:clean-check \
  .
~~~

`--no-cache` bypasses standard layer cache reuse for that build. It does not necessarily wipe existing cache mounts and does not replace pinning base images/dependencies. `--pull` requests checking updated base image references; when a digest is pinned, content remains determined by that digest.

To verify cache mounts can genuinely start empty, use a fresh builder or a fresh cache ID in an isolated verification run. Avoid wiping shared production caches solely for testing if doing so slows down active jobs.

### 10.1. Comparing Cached and Uncached Builds

Given identical source commit, base image digest, lockfiles, build args, and platform:

1. Run a build with cache.
2. Run a build on a clean builder.
3. Compare test results, package inventories, SBOMs, and runtime configuration.
4. If reproducible builds are required, compare digests or byte-level outputs per organizational procedure.
5. Investigate any unexplained discrepancies.

Not all builds yield byte-for-byte identical images if timestamps or metadata vary. When byte-level reproducibility is not achievable, verify that artifacts share identical dependencies, source revision, behavior, and policy compliance; document whatever causes digests to differ.

### 10.2. Cache Misses Must Never Skip Steps

Never write pipelines that skip tests when a cache is missing. Tests, scans, signing, and policy checks must execute according to the pipeline graph independently of cache state. Caches only accelerate preparing inputs or reusing previously verified results under explicit rules.

## 11. Never Depend on Cache for Secrets or Configuration

Secrets and runtime configuration must come from dedicated managed sources, never implicitly from a cache directory. If a build needs a secret to fetch private dependencies, use BuildKit secret mounts:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22 AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required \
    --mount=type=cache,target=/root/.npm \
    npm ci
~~~

Build:

~~~bash
docker buildx build \
  --secret id=npmrc,src=/secure/path/npmrc \
  --tag orders-api:build \
  .
~~~

The secret mount provides credentials to the command without writing the secret file into a normal layer. The package manager cache remains purely a cache; it must never hold credentials. Verify build scripts do not copy or print secrets into caches or logs.

## 12. Multi-Branch Caching Strategy

A common pattern:

~~~text
main/release cache
       |
       +---- import into feature job
       |          |
       |          +---- export separate feature cache
       |
       +---- import into release job
                  |
                  +---- export separate candidate cache
                              |
                              v
                    promote main cache after verification
~~~

Feature branches can import the `main` cache for higher hit rates while exporting to their own isolated namespace. After merging and passing trusted pipelines, the `main` cache can be updated. Promotion should be serialized or written to a run-ID ref and promoted via a controlled pointer update.

### 12.1. Per-Branch Cache Keys

Branch keys need intentional fallbacks. You might check the current branch's cache, then the authoritative `main` cache, and then build cleanly if neither exists. Do not restore caches from unrelated branches merely because key prefixes happen to match.

Broader restore keys can boost hit rates, but also increase the risk of pulling incompatible data.

### 12.2. Per-Platform Caching

Do not share compiler caches or caches holding native binaries between `linux/amd64` and `linux/arm64` unless the tool guarantees compatibility. Separate keys by platform, architecture, libc, and toolchain whenever they affect content.

With BuildKit layer caches, platform is typically part of the build context/target; however, user-defined cache mount IDs and CI cache keys must explicitly distinguish targets whenever cached data can differ.

## 13. Cache Retention and Cleanup

Caches need retention policies to prevent unbounded growth and reduce the risk of retaining stale data:

- Limit cache age based on usage.
- Cap storage size and entry counts.
- Prioritize retaining active `main`/release caches.
- Prune caches for deleted or inactive branches.
- Purge caches showing corruption or suspected poisoning.
- Never delete release images or rollback artifacts just to reclaim build cache space.

Registry caches and release images are distinct artifact types. Deleting a cache ref should not accidentally delete release tags; conversely, deleting a release tag may not garbage-collect blobs if manifests still reference them.

## 14. Observing Cache Effectiveness

Do not judge caching solely by hit rate. Track:

- Total build duration and per-stage duration.
- Layer cache hit/miss ratios.
- Cache import/export sizes.
- Network transfer time for cache restore/upload.
- Package manager download and installation time.
- Build failure rate caused by cache backends.
- Retries and cache corruption incidents.
- Cache age and the number of sharing branches/jobs.
- Duration delta between cache-hit builds and clean builds.

Large caches can slow builds down if transferring the cache takes longer than recomputing it. Only cache data that is expensive to regenerate and can be verified.

### 14.1. BuildKit Progress Output

Use plain progress output to inspect cache hits and build steps:

~~~bash
docker buildx build --progress=plain .
~~~

The output reveals which instructions hit cache. Never print secrets or sensitive outputs into build logs. When comparing runs, store logs by run ID and commit with controlled read access.

### 14.2. Setting Realistic Performance Targets

Measure a baseline on a clean builder and compare it with warm-cache runs. Include cache restore and upload times, not just `RUN` duration. If hit rates are high yet overall pipeline duration fails to improve, consider shrinking the cache scope or placing a dependency mirror closer to runners.

## 15. Example Buildx Pipeline with Segregated Caches

Conceptual shell example for branch builds:

~~~bash
BRANCH_CACHE="registry.example.com/team/orders-api:cache-$BRANCH_SLUG"
MAIN_CACHE="registry.example.com/team/orders-api:cache-main"

docker buildx build \
  --cache-from "type=registry,ref=$MAIN_CACHE" \
  --cache-from "type=registry,ref=$BRANCH_CACHE" \
  --cache-to "type=registry,ref=$BRANCH_CACHE,mode=max" \
  --tag "registry.example.com/team/orders-api:$GIT_SHA" \
  --push \
  .
~~~

`BRANCH_SLUG` must be sanitized into a valid ref name and must never contain arbitrary data vulnerable to shell injection. In PowerShell or CI YAML, variable syntax will differ. Branch jobs write only to their own branch cache; trusted release jobs manage the `main` cache in a separate step.

### 15.1. Release Build

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:cache-main \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:cache-release-candidate \
  --cache-to type=registry,ref=registry.example.com/team/orders-api:cache-release-candidate,mode=max \
  --tag registry.example.com/team/orders-api:1.4.2 \
  --push \
  .
~~~

After building, run tests, scans, SBOM generation, provenance, and signature verification per policy. Only promote the candidate cache to the `main` cache once the job passes requirements and cache write permissions are controlled.

### 15.2. Caches Must Not Determine Release Tags

Release image tags must come from version/release policy and source revisions, never from cache keys. Cache references must never be deployed or referenced in runtime manifests.

## 16. Testing Pipelines Without Cache

Maintain a scheduled job or pipeline mode that verifies clean builds:

~~~text
Job A: regular cached build
  - import cache
  - build image
  - test/scan

Job B: clean build
  - fresh builder or fresh cache ID
  - no layer cache import
  - empty cache mounts
  - build image
  - test/scan

Compare:
  - source revision
  - base image digest
  - dependency inventory/SBOM
  - test results
  - runtime behavior
~~~

Clean builds can run on a schedule, on release candidates, or when critical Dockerfiles/toolchains change. You do not necessarily need a clean build on every commit if costs are high, but you must have evidence that the pipeline does not rely on pre-existing cache state.

## 17. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| New job has no cache | Fresh runner/builder or unconfigured cache backend | Configure external cache or accept clean build |
| Cache hit yields stale dependencies | `RUN` layer reused despite remote repository updates | Pin versions, use lockfiles, and follow refresh process |
| Two branches overwrite each other's cache | Shared cache ref or scope | Separate refs/scopes by branch and serialize promotion |
| Build fails when cache is deleted | Hidden input or file existing only in cache | Declare dependencies and produce artifacts inside build graph |
| `amd64` build uses `arm64` cache | Cache key lacks platform differentiation | Separate keys by platform/architecture/toolchain |
| Package manager reports database lock | Concurrent builds mutating same cache mount | Use `sharing=locked` or separate caches |
| Cache from fork affects release | Unseparated trust boundaries | Block untrusted writers and isolate namespaces |
| Cache contains tokens | Credentials saved inside cache directory | Keep secrets out of caches; rotate if exposed |
| Cache restore takes too long | Oversized cache or slow backend | Measure overhead and narrow cached contents |
| Clean build differs from regular build | Unpinned inputs or non-deterministic build | Pin dependencies/toolchains and investigate differences |
| `--no-cache` still uses old data | Cache mount persisted | Use a fresh builder/cache ID to test empty cache mounts |

## 18. Secure Cache Design Workflow

1. Inventory every cache type and the tool owning it.
2. Determine whether cached data directly affects artifacts or strictly speeds up execution.
3. Explicitly declare sources, versions, lockfiles, checksums, and toolchains.
4. Separate layer caches, cache mounts, and CI caches according to their distinct semantics.
5. Construct cache keys by project, target, platform, and trust domain.
6. Isolate branch/job cache refs to prevent writer contention.
7. Use `sharing=locked` when package managers require serialized access.
8. Never store secrets or credentials in caches.
9. Allow only trusted jobs to write caches consumed by releases.
10. Keep tests, scans, signing, and policy checks independent of caches.
11. Provide a mechanism to discard corrupted caches and run clean builds.
12. Periodically run clean builds to prove caches are not dependencies.
13. Monitor hit rates, durations, sizes, and cache errors.
14. Prune caches per retention policy without accidentally deleting release artifacts.

## 19. Pre-Release Checklist

- Cache is treated as a performance optimization, never the source of truth.
- Builds succeed when both layer caches and cache mounts are empty.
- Source revisions, base images, package versions, and toolchains are pinned.
- Lockfiles and checksums verify dependencies.
- Layer caches and cache mounts are cleanly distinguished in design.
- External cache refs/scopes are segregated appropriately by image, target, and platform.
- Untrusted jobs cannot write to release caches.
- Cache mounts use a sharing mode suited to the build tool.
- Caches contain no secrets, credentials, or sensitive configurations.
- Multiple writers do not race on the same cache ref uncontrolled.
- Cache backend outages never bypass tests, scans, or signing.
- Periodic clean builds run and are compared against cache-hit builds.
- Retention policies and corrupted cache purge procedures exist.
- Released artifacts are identified by digest and provenance, not cache keys.

## 20. Concluding Principles

Sharing caches across jobs cuts image build times, provided you separate cache types properly, choose appropriate scopes and keys, handle concurrent writes, and enforce trust boundaries. BuildKit layer caches, cache mounts, registry caches, and CI caches have distinct semantics; never assume they export, invalidate, or key identically.

Build correctness must remain independent of cache state. Declare all inputs explicitly, pin base images and dependencies, enforce lockfiles and checksums, ensure tests and policy gates always run, and validate via clean builds with empty caches. A cache hit is merely an opportunity to reuse work; it never replaces artifact verification, provenance, or supply chain security.
