# Reusing Cache Across Runs While Controlling Inputs

A CI pipeline builds a Docker image on every commit. The first build takes eight minutes downloading dependencies, compiling code, and packaging. On the next run, a developer changes only one line of source code, yet all heavy steps run from scratch because the runner was freshly provisioned and has no cache from the previous job. The team enables remote cache, and builds become much faster. However, a new question arises: **If the package registry released a patch, the base image changed, or an untrusted pull request could overwrite the cache, how do you ensure the artifact is still built from the right inputs and meets security requirements?**

Docker BuildKit/Buildx supports reusing build results from Dockerfile steps, even across different CI runners. Cache saves time, network bandwidth, and resources, but **it is not a source of truth for dependencies, does not replace security scans, and does not by itself prove artifact reproducibility**. Speedup is only useful when the pipeline still controls the source commit, build context, lockfile, base image, builder version, cache permissions, target platform, credentials, and release digest.

This lesson belongs to the **CI/CD Integration** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`: applying knowledge of Docker Engine, images/layers, Dockerfiles, BuildKit, Compose, resource controls, and supply-chain security to **reusing cache across runs while controlling inputs**.

After this lesson, learners can distinguish layer cache from cache mounts, choose among local/inline/registry/GitHub Actions backends, order a Dockerfile for selective invalidation, apply cache along trust boundaries, run a cross-builder lab with evidence, and build CI gates independent of cache-hit results.

## 1. Where Does Cache Live in a Docker Pipeline?

```mermaid
flowchart TD
    SRC["Git commit and build context"] --> BK["BuildKit / Buildx"]
    BASE["Base image + digest + platform"] --> BK
    LOCK["Lockfiles, build args, toolchain"] --> BK
    BK --> LAYER["Build step/layer results cache"]
    BK --> MOUNT["RUN cache mounts: package caches"]
    BK --> IMG["Final image / manifest"]
    LAYER --> EXP["Cache exporter: local / registry / inline / gha"]
    EXP --> CI2["Another runner imports via cache-from"]
    CI2 --> BK
    IMG --> SCAN["Tests / scanning / attestation"]
    SCAN --> RELEASE["Release registry by digest"]
```

Distinguish five objects:

| Object | Function | Is It a Release Output? |
| --- | --- | --- |
| Internal BuildKit cache | Build graph results retained by the builder | No |
| External cache export | Sharing cached results across builders/runners | No |
| `RUN --mount=type=cache` | Where package managers/compilers store temp files to speed up RUN when it must execute | No |
| Docker image artifact | Filesystem layers, config, and manifest | Possibly, after verification |
| Generic CI pipeline cache | Stores runner directories or dependency artifacts per CI provider | Platform-dependent; does not automatically equal BuildKit cache |

**A cache hit means the builder found a reusable result according to its cache model**—it does not mean the result was scanned for new CVEs, re-checked against release policy, or deployed successfully.

## 2. Why Single-Machine Internal Cache Is Insufficient for CI

On a workstation, the same builder usually persists across builds. Hosted CI runners are typically destroyed after one job:

```text
Run 1: VM A → BuildKit A → local cache A → VM A destroyed
Run 2: VM B → BuildKit B → local cache B starts empty
Run 3: VM C → BuildKit C → local cache C starts empty
```

Without an external cache, BuildKit B/C cannot access cache on A.

A shared workflow:

```text
Run 1: BuildKit A → export cache → private registry/local artifact
Run 2: BuildKit B ← import cache ← private registry/local artifact
Run 2: BuildKit B → export updated cache
Run 3: BuildKit C ← import updated cache and compare build inputs
```

Two fundamental flags:

```bash
docker buildx build \
  --cache-from=type=local,src=./cache-previous \
  --cache-to=type=local,dest=./cache-next,mode=max \
  --load \
  -t example/app:lab \
  .
```

- `--cache-from` specifies the **source to read** cached records from.
- `--cache-to` specifies **where to export** cache after the build.
- `--load` loads the final image into the local Docker Engine when supported by the builder.
- `mode=max` can export cache for more intermediate stages, consuming more space than `mode=min`.

In CI, cache may be absent due to eviction or registry errors. **Builds must still succeed correctly without cache**; cache is an optimization that may be missed, not a mandatory dependency of release correctness.

## 3. What Factors Actually Determine a Cache Key?

BuildKit constructs cache from the build graph and relevant inputs:

```dockerfile
FROM alpine:3.21
WORKDIR /work
COPY app.txt ./app.txt
RUN tr a-z A-Z < app.txt > upper.txt
```

If the Dockerfile, base digest/platform, copied file contents, and related inputs remain unchanged, BuildKit can reuse results of `COPY` and `RUN`.

A change to `app.txt` typically invalidates `COPY` and downstream steps depending on its output. Steps on **other branches of the build graph** or earlier steps independent of the file can continue to be reused.

| Factor | Typical Impact |
| --- | --- |
| `RUN`, `COPY`, `ADD` instructions or build graph | Editing command/input changes the cache key |
| Files copied via `COPY`/`ADD` | Contents and relevant metadata affect cache |
| Parent layer/digest | Changing parent can invalidate descendants |
| Base image/platform | Different digest or architecture can yield a different cache graph |
| Build args actually used | Changing a value affecting a step can invalidate it |
| Mount descriptors | Depends on mount type and cache key calculation |
| Network-dependent steps | **Remote contents are not automatically tracked** just because the URL is unchanged |
| File modification time | Changing only `mtime` is not a reliable way to force `COPY` invalidation |

**Do not say "Docker detects every change on the Internet".** Cache only tracks inputs according to builder semantics. If an upstream registry changes content while the Dockerfile stays unchanged, the old cached step may still be reused.

## 4. Cache Correctness Differs from Dependency Freshness

Two questions:

1. **Correct cache key?** Does the result match the inputs tracked by the builder?
2. **Compliant dependency policy?** Do those inputs still meet version, integrity, and CVE status requirements?

For example:

```dockerfile
RUN apk update && apk add --no-cache curl
```

Changes in the package repository today **do not automatically force a `RUN` cached yesterday to re-execute**. If the organization requires the latest patches, it needs a **dependency/base update policy and independent scanning**, rather than expecting BuildKit cache to expire over time.

| Aspect | Solution |
| --- | --- |
| Stable dependencies | Pin versions/lockfiles/hashes |
| Managed base image | Pin digests and run an approved update job |
| Detecting new CVEs | Security scanner with an up-to-date vulnerability database |
| Reviewing freshness | Scheduled dependency update/clean rebuild job |
| Effective cache hits | Dockerfile ordering and external cache |
| Provenance audit | Commit, builder, image digest, SBOM/provenance |

**Disabling cache does not by itself make a build reproducible.** Building "no-cache" while fetching `latest` dependencies from an unpinned source can still yield different artifacts across runs.

## 5. Ordering the Dockerfile So Source Changes Do Not Invalidate Dependencies

Counterexample:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY . .
RUN npm ci
CMD ["node", "server.js"]
```

If `COPY . .` includes source, docs, and generated files, every change invalidates the dependency installation step afterward.

Better structure for a Node project with a lockfile:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY src/ ./src/
COPY server.js ./
CMD ["node", "server.js"]
```

Meaning:

- Changing files in `src/` typically **does not invalidate** dependency installation.
- Changing `package-lock.json` invalidates steps depending on it.
- `.dockerignore` excludes unneeded data from the context.
- Builds must still run tests and scanners per policy, even when `npm ci` is cached.

This is a structural example: a real project needs manifests/lockfiles and source. Do not copy it verbatim into a Python/Java project expecting it to run.

## 6. Lockfiles, Hashes, and Trusted Package Sources

A cached step can mask drift between resolver dependency fetches. Therefore, control:

- Lockfiles committed and reviewed.
- Package versions pinned as tightly as the ecosystem allows.
- Hash/integrity metadata verified when supported.
- Toolchain/package manager versions managed.
- Package sources/indexes/mirrors protected by ACLs and TLS.
- No reliance on floating tags like `latest` for release binaries.
- No package registry tokens in Dockerfile `ARG`/`ENV`.
- Clean builds from the lockfile producing valid outputs without relying on stale package caches.

Example in a Python project with hashed `requirements.txt`:

```dockerfile
COPY requirements.txt /tmp/requirements.txt
RUN python -m pip install \
    --require-hashes \
    -r /tmp/requirements.txt
```

This works only if requirements/hashes are properly prepared. **The lockfile is the source of truth; cache only reduces download/computation work.**

## 7. Multi-Stage Builds Clarify Cache Scope

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS dependencies
WORKDIR /work
COPY package.json package-lock.json ./
RUN npm ci

FROM dependencies AS build
COPY src/ ./src/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /work/dist/ ./dist/
CMD ["node", "dist/server.js"]
```

This template assumes the project has a build script and corresponding output.

Advantages:

1. The dependencies stage can cache independently of source changes.
2. The runtime stage does not need compilers/build tools.
3. External cache `mode=max` can share intermediate stage results with other runners.
4. Separates heavy dependency steps from source-change steps.

**Warning:** intermediate stages/cache can contain secrets if copied/written improperly, even when the final runtime image is clean. A cached `RUN test` command may **not execute on the next CI run**; checks requiring fresh evaluation must run in independent CI gates.

## 8. External Cache Backends

| Backend | Import/Export Source | Best Fit | Risk Points |
| --- | --- | --- | --- |
| Internal builder | Persistent BuildKit store | Developer laptop/long-lived builder | Not automatically shared with new runners |
| `local` | Filesystem directory | Labs, CI artifact/cache folder | Quota, retention, path, and concurrency |
| `inline` | Cache metadata bundled with image | Simple registry-image-based caching | Usually cache scope equivalent to `min` |
| `registry` | Cache manifest/ref in registry | Multiple runners, intermediate `max` cache | ACLs, provenance, storage size, writer races |
| `gha` | GitHub Actions cache backend | GitHub Actions with matching runtime/auth | Scope, quota/eviction, branch rights, API versions |
| Persistent remote builder | State on dedicated BuildKit worker | CI fleets with builder infrastructure | Trust isolation, host capacity, retention |

Some backends and options depend on the **Buildx driver, BuildKit/Engine version, and containerd image store**. The `docker-container` driver is typically a clear lab choice for external cache; the `docker` driver has different backend support depending on Engine/configuration.

### `mode=min` and `mode=max`

- `min`: exports cached data needed for the primary output per backend.
- `max`: also exports intermediate results, useful for multi-stage builds.
- `max` carries higher overhead and can increase the chance of **exposing intermediate layers** if the build mishandled secrets.

Do not use `mode=max` as a blanket default for every project without measuring hit rates and reviewing what gets exported.

## 9. Registry Cache: Distinguish Cache Refs from Release Images

Illustrative example, **do not run verbatim**:

```bash
docker buildx build \
  --platform linux/amd64 \
  --cache-from=type=registry,ref=registry.example.com/team/app:cache-main \
  --cache-to=type=registry,ref=registry.example.com/team/app:cache-main,mode=max \
  --tag registry.example.com/team/app:commit-abc123 \
  --push \
  .
```

`registry.example.com` is just a placeholder. `--push` writes to a real registry once values are replaced; use only in release jobs with approved permissions.

```text
registry.example.com/team/app:commit-abc123  → release image artifact
registry.example.com/team/app:cache-main     → cache ref, never used for deployment
```

Permissions must be separated:

- PR/untrusted builds: no write permission to protected caches or release images.
- Standard CI builds: may read permitted caches.
- Trusted main/release jobs: permitted to write to the dedicated cache namespace.
- Deployment: needs only pull permission for approved image digests.

### Preventing Cache Overwrites from Parallel Builds

If two jobs both write to `cache-main`, the ref can be updated by whichever finishes last. Use concurrency groups, writer serialization, per-branch refs, or versioned immutable cache refs if the backend supports them. Builds must still succeed if a cache ref is deleted or misses.

## 10. Inline Cache

Cache metadata can be exported inline with the image:

```bash
docker buildx build \
  --cache-to=type=inline \
  --tag registry.example.com/team/app:commit-abc123 \
  --push \
  .
```

On the next run, import via the image ref:

```bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/app:commit-abc123 \
  --tag registry.example.com/team/app:commit-def456 \
  --push \
  .
```

Depending on Buildx/driver/version, inline cache configuration can vary; some workflows use `BUILDKIT_INLINE_CACHE=1`.

**Trade-off:** simple once a release image is pushed, yet typically lacks the intermediate-stage cache coverage of the registry exporter's `mode=max`. The fact that an image is signed/scanned does not automatically guarantee its cache metadata meets all supply-chain requirements.

## 11. GitHub Actions Cache Backend (`type=gha`)

In supported GitHub Actions environments:

```text
cache-from: type=gha,scope=app-main
cache-to:   type=gha,scope=app-main,mode=max
```

`scope` separates caches across services, branches, or trust tiers.

Items to verify:

- The runner/job has the GitHub Actions cache API context and corresponding authentication.
- Buildx/BuildKit/Actions are updated for the supported cache service API; older versions may no longer be compatible.
- Caches are subject to quotas, expiration/eviction, and branch/PR access permissions per platform policy.
- Multiple workflows writing to the same scope can produce unexpected results.
- Never use cache as a release store or backup.
- Fork PRs **do not need cache write credentials** just to build quickly.

Do not copy `type=gha` configuration to GitLab/Jenkins runners expecting it to work. On other platforms, use registry/local cache backends and matching policies.

## 12. Layer Cache Differs from `RUN --mount=type=cache`

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
COPY requirements.txt /tmp/requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip,sharing=locked \
    python -m pip install -r /tmp/requirements.txt
```

Two layers:

1. **Layer/step cache:** if inputs stay unchanged, BuildKit may skip re-running `pip install`.
2. **Cache mount:** if `pip install` **must re-run**, the package manager can reuse downloaded files in `/root/.cache/pip`.

Do not confuse these behaviors:

- Cache mount files are normally **not part of the resulting image layer**.
- Contents of cache mounts are **not exported/imported by default** alongside external layer cache `--cache-to/--cache-from`.
- A new builder can have an **empty cache mount** even when layer cache was imported.
- A `RUN` step that gets a cache hit will not touch the cache mount on that run.

| `sharing` | When to Consider |
| --- | --- |
| `shared` | Tool supports concurrent writers |
| `locked` | Package manager requires exclusive lock when updating cache |
| `private` | Concurrent writers need separate caches |

**Never require the cache mount to retain data for a build to succeed.** When the cache is empty, the tool must still fetch the exact dependencies from verified lockfiles/sources.

## 13. Counterexample: Turning a Cache Mount into a Source of Truth

Avoid:

```dockerfile
RUN --mount=type=cache,target=/cache \
    cp /cache/must-exist.bin /app/app.bin
```

This step fails on a fresh runner with an empty cache mount, or produces a different artifact if `must-exist.bin` was altered without a controlled source.

Instead:

- Download from an approved registry/package repository with pinned version and checksum.
- Use `COPY` from a reviewed build context.
- When cache contains a file, tools should use it **only if integrity is verified**.
- On cache miss, the build still succeeds by regenerating outputs from inputs.
- Write release results to explicit output layers/stages, never relying solely on cache mount persistence.

Goal: **cache hits/misses only alter performance, never the correctness of output** for a declared set of inputs.

## 14. Base Image Digests and `--pull`

Dockerfile:

```dockerfile
FROM alpine:3.21
```

uses a tag. A tag can be updated in the registry to point to a different digest over time; pin digests for traceable releases:

```dockerfile
FROM alpine:3.21@sha256:<APPROVED_DIGEST>
```

`<APPROVED_DIGEST>` is a placeholder; do not copy verbatim to build.

```bash
docker buildx build --pull .
```

`--pull` instructs the builder to check/fetch a newer base image according to supported semantics; **it does not make floating package dependency versions immutable**.

A sound workflow is usually:

1. Pin the base digest and dependency lockfile.
2. Run a scheduled job to update base/package versions.
3. Review updates, scan for CVEs, and run functional tests.
4. Release the new artifact by digest.
5. Update cache based on new inputs rather than trying to reuse stale invalid cache.

**If a CVE feed reports a new finding, scans must re-run even when the image build hits cache.**

## 15. Build Context, `.dockerignore`, and Cache Inputs

With:

```bash
docker buildx build -f docker/Dockerfile .
```

the context is `.`, not automatically the directory containing the Dockerfile.

Sample `.dockerignore` for a repo with the cache lab:

```dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
node_modules/
.venv/
__pycache__/
cache-run*
.buildx-cache*
```

This shrinks the context, reduces `COPY . .` risks, and avoids cache invalidation from unrelated files. Review every pattern per project so files needed for the build are not excluded by mistake.

**Never treat `.dockerignore` as a secret scanner.** Secrets can sit inside ordinary source files, build args, build logs, or exported intermediate caches.

## 16. Untracked Inputs: Internet, Clock, Toolchain, and Secret Rotation

| Input Changing Outside Builder Key | Risk |
| --- | --- |
| `curl .../install.sh` | Same URL, different content on server |
| Package registry using `latest` | Cache hit keeps old version, cache miss fetches new version |
| Clock/timezone/randomness | Non-reproducible artifacts |
| Externally installed toolchain | New runner has different version |
| Mutable base tag | Digest resolution differs across runs |
| Credentials via secret mount | Secret value does not automatically invalidate RUN cache |
| Unpinned remote build service | Nondeterministic behavior |
| Registry cache ref with multiple writers | Hard-to-trace provenance |

### Secret Mounts and Cache Invalidation

BuildKit:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG DEPENDENCY_REVISION=1
RUN --mount=type=secret,id=build_token,required=true \
    sh -c 'echo "revision=$DEPENDENCY_REVISION"; test -s /run/secrets/build_token'
```

Secret values **do not automatically enter the cache key**. When you must invalidate a step because a dependency source or credential scope changed, use a **managed non-secret input** like `DEPENDENCY_REVISION` and actually reference it in the command; better yet, represent dependency versions with lockfiles/digests.

Never put sensitive tokens/hashes into `ARG` or `ENV` to "bust cache", and never `echo` raw secrets. BuildKit secret mounts do not stop a script from intentionally running `cp /run/secrets/...` into a layer.

## 17. Controlling Trust Boundaries for Cache

```mermaid
flowchart LR
    PR["Untrusted PR / fork"] -->|"read-only if policy permits"| CACHE["Protected main cache"]
    PR --> PRBUILD["Build without release credentials"]
    MAIN["Protected main branch"] -->|"trusted write"| CACHE
    MAIN --> RELEASE["Tests/scans → image release digest"]
    CACHE --> MAIN
```

A sound trust policy:

- Fork PRs receive only appropriate cache read access, **never registry credentials authorized to push releases or main cache**.
- Main/release jobs receive minimal write scope and branch protection.
- Separate namespaces by service/trust tier/platform when needed.
- Govern cache refs with ACLs, retention, and audit logs.
- Never read cache written by untrusted writers into a protected release pipeline without source evaluation.
- Serialize concurrent jobs writing to a shared ref, or use immutable/versioned refs.

BuildKit uses content-addressable records and checks to identify build results, yet that does not mean **every cached artifact from an external registry is a controlled source**. Signed/provenance-verified release images still require digest-level scanning and dependency controls.

## 18. Multi-Platform Cache

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/app:commit-abc123 \
  --push \
  .
```

This is an example; do not run with a placeholder registry. The builder must support target platforms.

Key points:

- Base images/libraries/binaries can differ across architectures.
- Many cache records have platform-specific dependencies.
- A cache source at the same registry ref may contain results for multiple platforms depending on backend/exporter.
- Parallel per-platform jobs must not overwrite cache records for other platforms.
- Test images **on the target platform**, not just built under emulation.
- Choose per-platform cache scopes or refs when needed to control writers and hit rates.

**Never treat an AMD64 cache hit as proof that the ARM64 output was tested.**

## 19. Verifying Buildx Drivers and Backend Support

Commands:

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect
```

For a specific builder:

```bash
docker buildx inspect BUILDER_NAME --bootstrap
```

`--bootstrap` may **start** the BuildKit daemon if it is not yet running; run in authorized environments and do not treat it as strictly read-only.

An exporter error can result from:

- Driver not supporting the requested backend.
- Different Engine/containerd image store configuration.
- Outdated BuildKit/Buildx version.
- Insufficient registry permissions or unsupported manifest/media type.
- CI cache API not provisioned for the job.
- Wrong, deleted, or quota-exceeded cache ref.
- Builder lacking network/disk.
- Platform/stage mismatch.

**Never disable TLS, grant `--privileged`, or make a registry public to fix a cache exporter error.** Read the logs and inspect the exact subsystem.

## 20. Lab: Two Builders Sharing Cache via the Local Exporter

This lab uses the Buildx `docker-container` driver on an **authorized test Docker Engine**, requiring no registry account. We will demonstrate:

- Build #1 produces an external cache in `cache-run1`.
- Builder B (**distinct from Builder A**) imports that cache and reuses unchanged steps.
- Modifying only source keeps the dependency stage cached.
- Modifying the dependency marker forces the dependency stage to rebuild.
- Layer cache can be exported, whereas cache mount contents **do not automatically travel with it**.
- Results are verified via image output, not just build seconds.

### Safety Conditions

1. Docker Engine Linux containers mode or Docker Desktop running Linux containers.
2. Buildx supporting the `docker-container` driver and local cache exporter.
3. Ability to pull `alpine:3.21` and the appropriate builder image.
4. Permission to create builders on a **test Engine** without affecting shared CI.
5. Builder names `cicache-lab-a` and `cicache-lab-b` are not in use by anyone else.
6. Create a **new project directory** containing no secrets.
7. Image tags `cicache-demo:*` are used solely for this lab.
8. Do not run `docker system prune` or delete shared builders.
9. Use a POSIX shell/Bash; on PowerShell adapt file-creation syntax.
10. Cache can consume disk; check lab capacity before running.

## 21. Lab Step 1: Prepare the Build Context and Dockerfile

Structure:

```text
cicache-lab/
├── Dockerfile
├── .dockerignore
├── deps.lock
└── app/
    └── message.txt
```

Create the files from `cicache-lab`:

```bash
mkdir -p app
printf 'library-set=v1\n' > deps.lock
printf 'hello from app v1\n' > app/message.txt
```

`deps.lock` is a **dummy marker**, not a real registry dependency, so the lab does not depend on package indexes or credentials.

`.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
cache-run*
.buildx-cache*
```

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build

WORKDIR /work

COPY deps.lock ./deps.lock

RUN --mount=type=cache,id=cicache-lab-store,target=/var/cache/build,sharing=locked \
    mkdir -p /var/cache/build && \
    cp deps.lock /var/cache/build/last-seen-input && \
    cp deps.lock /work/deps.out

COPY app/message.txt ./message.txt

RUN cat deps.out message.txt > /work/artifact.txt

FROM alpine:3.21 AS runtime

COPY --from=build /work/artifact.txt /artifact.txt

CMD ["cat", "/artifact.txt"]
```

Design:

- `COPY deps.lock` precedes `COPY app/message.txt`.
- The dependency marker `RUN` step reads the lockfile and writes the **required output** to `/work/deps.out`.
- `/var/cache/build/last-seen-input` is only **cache mount data**, not the source of truth.
- The runtime stage copies only the artifact file and does not carry the cache mount.
- No secrets, dynamic build args, or package network calls are used in `RUN`.

## 22. Lab Step 2: Create Builder A and Export Cache

Preflight:

```bash
docker context show
docker buildx ls
docker buildx version
```

Confirm no builders named `cicache-lab-a` or `cicache-lab-b` belong to another workload.

Create Builder A:

```bash
docker buildx create \
  --name cicache-lab-a \
  --driver docker-container

docker buildx inspect cicache-lab-a --bootstrap
```

Build #1:

```bash
docker buildx build \
  --builder cicache-lab-a \
  --progress=plain \
  --load \
  --cache-to=type=local,dest=./cache-run1,mode=max \
  --tag cicache-demo:one \
  .
```

Expected:

- Dockerfile steps execute without prior cache.
- Image `cicache-demo:one` is loaded into the local Docker Engine via `--load`.
- `cache-run1/` is created so the next builder can import it.

Verify output:

```bash
docker run --rm cicache-demo:one
```

Expected:

```text
library-set=v1
hello from app v1
```

If the exporter is unsupported, check the builder driver/BuildKit version rather than trying to escalate Docker Engine privileges.

## 23. Lab Step 3: Builder B Imports Cache Exported by A

Create a **separate** builder:

```bash
docker buildx create \
  --name cicache-lab-b \
  --driver docker-container

docker buildx inspect cicache-lab-b --bootstrap
```

Build #2:

```bash
docker buildx build \
  --builder cicache-lab-b \
  --progress=plain \
  --load \
  --cache-from=type=local,src=./cache-run1 \
  --cache-to=type=local,dest=./cache-run2,mode=max \
  --tag cicache-demo:two \
  .
```

Evidence to inspect:

```text
importing cache manifest from local cache
CACHED ... COPY deps.lock
CACHED ... RUN ...
CACHED ... COPY app/message.txt
```

These lines are **illustrative indicators**, not exact output across every BuildKit version. The builder may still resolve metadata or export image/cache; some steps running does not preclude other steps having hit cache.

Verify:

```bash
docker run --rm cicache-demo:two
docker buildx ls
```

The image output remains:

```text
library-set=v1
hello from app v1
```

Builders A and B have separate BuildKit state; **their shared cache source is `cache-run1/`**. If output is correct yet all steps re-executed, investigate cache import rather than assuming caching worked just because the build seemed fast.

## 24. Lab Step 4: Change Source While Keeping Dependencies Unchanged

```bash
printf 'hello from app v2\n' > app/message.txt
```

Build #3 on B:

```bash
docker buildx build \
  --builder cicache-lab-b \
  --progress=plain \
  --load \
  --cache-from=type=local,src=./cache-run2 \
  --cache-to=type=local,dest=./cache-run3,mode=max \
  --tag cicache-demo:three \
  .
```

Expected:

| Step | Status |
| --- | --- |
| `COPY deps.lock` | Cache hit if other inputs remain unchanged |
| `RUN ... deps.out` | Cache hit |
| `COPY app/message.txt` | Cache miss due to source change |
| `RUN ... artifact.txt` | Re-executed |
| Runtime `COPY --from=build` | Output changed, re-evaluated |

Verify:

```bash
docker run --rm cicache-demo:three
```

Expected:

```text
library-set=v1
hello from app v2
```

This demonstrates **selective invalidation**: the dependency step did not need to re-run just because app source changed.

## 25. Lab Step 5: Change the Lockfile

```bash
printf 'library-set=v2\n' > deps.lock
```

Build #4:

```bash
docker buildx build \
  --builder cicache-lab-b \
  --progress=plain \
  --load \
  --cache-from=type=local,src=./cache-run3 \
  --cache-to=type=local,dest=./cache-run4,mode=max \
  --tag cicache-demo:four \
  .
```

Expect `COPY deps.lock` and its dependent `RUN` to be invalidated, along with downstream steps consuming the new output.

Verify:

```bash
docker run --rm cicache-demo:four
```

Expected:

```text
library-set=v2
hello from app v2
```

| Run | Builder | Import | Source | Dependency | Result |
| --- | --- | --- | --- | --- | --- |
| #1 | A | None | v1 | v1 | Exported `cache-run1` |
| #2 | B | `cache-run1` | v1 | v1 | Reused, exported `cache-run2` |
| #3 | B | `cache-run2` | v2 | v1 | Rebuilt app, reused deps |
| #4 | B | `cache-run3` | v2 | v2 | Rebuilt deps and app |

If the base tag `alpine:3.21` was updated between runs or BuildKit frontend/runtime versions differ, unexpected cache misses may occur. The lab requires observing actual logs rather than forcing every environment to show identical `CACHED` lines.

## 26. Lab Step 6: Explain Cache Mount Behavior and Clean Up Resources

For:

```dockerfile
RUN --mount=type=cache,id=cicache-lab-store,target=/var/cache/build,sharing=locked \
    mkdir -p /var/cache/build && \
    cp deps.lock /var/cache/build/last-seen-input && \
    cp deps.lock /work/deps.out
```

- `/work/deps.out` resides in the build step's filesystem output and is consumed downstream.
- `/var/cache/build/last-seen-input` is **temporary data inside the BuildKit cache mount**.
- Run #2 on Builder B **does not need** to restore that cache mount file; `RUN` can be skipped via imported layer cache.
- Even if `RUN` re-executes on Builder B with an empty cache mount, it still produces the correct output from `deps.lock`.

Clean up **only the lab's builders** after confirming nobody else uses them:

```bash
docker buildx rm cicache-lab-a
docker buildx rm cicache-lab-b
```

Lab tags can be removed when no containers use them:

```bash
docker image rm \
  cicache-demo:one cicache-demo:two \
  cicache-demo:three cicache-demo:four
```

Only remove `cache-run1`...`cache-run4` when certain the working directory is the **lab project** and they contain no one else's data. Never run Engine-wide prune or delete another team's builders to finish the lab.

## 27. Sample GitHub Actions PR Workflow: Read-Only Shared Cache

Reference structural example:

```yaml
name: pr-image-validation

on:
  pull_request:

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          platforms: linux/amd64
          cache-from: type=gha,scope=app-main
```

Key points:

- The PR job has no `packages: write` and no registry push credentials.
- There is no `cache-to` writing into the main cache.
- `push: false` does not automatically verify source tests/CVEs/secrets; separate jobs are needed.
- Reading main cache from a PR also depends on GitHub branch/fork access policies.
- Never use `pull_request_target` with untrusted PR code checkout and powerful secrets without a strict threat model and guardrails.
- In production, pin actions to approved commit SHAs and review versions and supply-chain policy.

**Do not treat this sample workflow as complete for releasing an application.**

## 28. Sample GitHub Actions Main Workflow: Scoped Cache Writer

```yaml
name: main-image-build

on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          platforms: linux/amd64
          tags: ghcr.io/${{ github.repository }}:sha-${{ github.sha }}
          cache-from: type=gha,scope=app-main
          cache-to: type=gha,scope=app-main,mode=max
```

This is an illustration: before real use, verify `github.repository` is lowercase for GHCR, branch protection, GitHub token permissions, organization cache settings, SHA pinning, concurrency, and CI permissions.

In particular, add:

- Tests and static analysis.
- Secret scanning in source/Git history.
- Image CVE scanning and layer-aware secret checks per policy.
- SBOM/provenance/attestation or signatures when supported by the pipeline.
- Release approval and binding scans to the **exact image digest**, not just the tag.
- Protected jobs holding publish permissions; never release untrusted PR code with secrets.

**`type=gha` can be evicted by quota/retention, so CI must never depend on cache existence to make release decisions.**

## 29. CI-Provider-Independent Pipeline Pattern

```mermaid
flowchart TD
    A["Check out exact commit"] --> B["Source, lockfile, secret policy gates"]
    B --> C{"Policy passed?"}
    C -->|No| STOP["Fail, triage"]
    C -->|Yes| D["Init trusted builder + import cache"]
    D --> E["Build image from fixed context/platform"]
    E --> F["Test + scan artifact by digest"]
    F --> G{"Gates passed?"}
    G -->|No| STOP
    G -->|Yes| H["Trusted publish / provenance / promotion"]
    H --> I["Export approved cache scope"]
```

General workflow:

1. Check out source commit; verify Dockerfile, `.dockerignore`, and lockfiles.
2. Scan source for secrets and verify dependency integrity before building.
3. Determine builder version/platform and cache ref trust scope.
4. Import cache with read-only permissions where possible.
5. Build from controlled inputs; never print raw credentials.
6. Test image output in an appropriate environment.
7. Scan the image/digest and run fresh security gates.
8. Release the artifact with provenance per registry policy.
9. Allow only trusted jobs to update protected cache refs.
10. Record build metrics, cache hits/misses, and audit records.

Another pipeline pattern may export cache **before publishing** if it writes only to a private/quarantined cache namespace with its own policy. Do not let unscanned intermediate layers leave controlled boundaries without risk assessment.

## 30. Measuring Cache Hit Rate and Real Effectiveness

Do not measure solely by "faster build":

| Metric | Meaning |
| --- | --- |
| Build wall time | Total time from CLI invocation to artifact |
| Cache import/export time | Overhead of transferring and compressing cache |
| Per-stage cache hit/miss | Which steps were reused vs. invalidated |
| Network/registry bytes | Pull/push/cache transfer volume |
| Cache storage/quota | Is it growing uncontrolled? |
| Clean build success | Does the pipeline still succeed when cache is missing? |
| Artifact digest/output | Does output match source/lockfile? |
| Security scan results | Fresh policy data independent of cache |
| Runner resource metrics | CPU/RAM/disk of BuildKit and compilers |
| Cache trust ref/permissions | Who wrote the reused data? |

Inspect logs:

```bash
docker buildx build --progress=plain ...
```

Look at the **first** cache miss; an early invalidated step can cause many downstream steps to re-run. Never enable package-manager debug modes that dump tokens into CI logs.

### When Does Cache Yield a Net Benefit?

A 5-second build step that exports 300 MiB of cache may become slower over registry upload. A 10-minute compile step with steady cache reuse can be well worth it. Measure on real runners and networks rather than assuming `mode=max` is always better.

## 31. When to Actively Invalidate Cache

Tools:

```bash
docker buildx build --no-cache .
```

```bash
docker buildx build --pull .
```

With Buildx support and a Dockerfile containing the named stage:

```bash
docker buildx build --no-cache-filter dependencies .
```

- `--no-cache` skips build-step reuse within the scope of the command.
- `--pull` affects base image resolution per builder/runtime; it does not disable all cache.
- `--no-cache-filter dependencies` drops cache specifically for the **stage named `dependencies`**, not a keyword that auto-detects dependencies.
- A clean build does not verify dependency integrity if versions are unpinned.

Schedule periodic clean/fresh build jobs **by schedule or event** rather than disabling cache on every commit, preserving both speed and freshness control.

## 32. Cache Poisoning, Secret Leakage, and Permissions to Control

| Risk | Cause | Mitigation |
| --- | --- | --- |
| Untrusted PR writes shared release cache | Broad registry write credentials | Separate trusted writers, protected refs |
| Two jobs write same cache ref | Mutable pointer updated via race | Serialize or use versioned refs |
| Secret in intermediate layer | `COPY .env`, `RUN rm` after copy | `.dockerignore`, secret mounts, scan layers/cache |
| Tainted cache mount | Tool does not verify downloaded files | Lockfile/hash verification, clean fallback |
| Cache holds outdated dependency | Upstream changed while graph did not | Scheduled update jobs, pin digests, fresh scans |
| Remote cache evicted | Quota/expiration | Builds always succeed on cache miss |
| Overly broad registry ACL | Many principals pull intermediate layers | Private cache namespace, least privilege |
| Different builder platform | Different cache key/output architecture | Verify platform and per-platform cache |
| CI logs leak token | Verbose build commands | Redaction, no secrets in ARG/ENV |
| Registry cache from unknown source | Imported from untrusted writer | Allowlist trusted sources, audit/provenance |

You do not need to disable all caching for security; **protect the data paths and cache writers**.

## 33. Runbook: Cache Misses Despite Minimal Source Changes

1. Verify the exact Docker context and Buildx builder/driver across both runs.
2. Check whether `--cache-to` exported successfully.
3. Check whether `--cache-from` specifies the right ref/path and has read permissions.
4. Inspect `--progress=plain` logs; locate the first step that missed.
5. Compare Dockerfile, base digest, target platform, and build args.
6. Compare `.dockerignore`, build context path, and `COPY` sources.
7. Confirm the lockfile actually remained unchanged.
8. Check cache backend expiry/quota/manifest support.
9. For `gha`/registry, check credentials and network connectivity.
10. For multi-platform builds, check if parallel jobs/cache refs collide or overwrite each other.
11. If a cache mount is empty, remember it is distinct from external layer cache.
12. Create a single-change isolated lab run to re-verify.

### Common Symptoms

| Symptom | What to Check |
| --- | --- |
| Exporter reports unsupported | Driver/containerd store/Buildx version |
| `cache-from` finds no manifest | Wrong ref/ACL/retention |
| `COPY . .` always misses | Context/ignored files |
| Only source changed, `pip`/`npm install` re-ran | `COPY`/lockfile ordering |
| Hits on laptop, misses in CI | External cache not exported/imported |
| Cache hits wrong platform | Target platform/build args/build graph |
| `gha` cache not found | Cache API/branch scope/eviction |
| Build fails when cache cleared | Hidden dependency on cache mount |
| `mode=max` cache is slow | Large export volume, network throughput |
| Secret rotated yet step stayed cached | Secret content does not automatically invalidate keys |
| New patch exists yet scanner hits cached step | Run fresh scan/lockfile update, never rely on cache |

## 34. Runbook: Cache Hits Yet Artifact Is Wrong

When an image runs stale code despite CI reporting many `CACHED` steps:

- Confirm the source commit and build context match the target branch.
- Check that Dockerfile copies the right source paths.
- Check that build args and environment reflect required feature flags.
- Check the lockfile, base digest, and package manager behavior.
- Compare the **newly built** image digest with the **deployed** digest.
- Check mutable tags and whether deployment failed to pull/recreate the new artifact.
- Rule out browser/CDN/application runtime caching (distinct from Docker build cache).
- Compare outputs from a clean build with pinned inputs.
- Check trust, ACLs, and refs of external caches.
- If cache poisoning is suspected, pause importing the suspect ref into the release pipeline while investigating.

Do not declare cache poisoning just from an old screenshot; common causes also include **deploying the wrong digest** or `COPY`ing the wrong source.

## 35. Sizing, Retention, and Cost

External cache consumes:

```text
Builder local disk / volume
CI cache quota
Registry storage and network
CPU to compress/decompress layers
Import/export time
Garbage collection and audit overhead
```

Recommendations:

- Set different retention periods for trusted main cache and PR cache.
- Assign owners and auditing to each registry cache ref.
- Avoid creating unbounded per-commit cache tags without cleanup.
- Measure intermediate-stage hit rates before choosing `mode=max`.
- Avoid exporting caches containing sensitive data outside the trust domain.
- Reserve disk budget for images/logs and BuildKit state.
- Never use a cache store as a backup for dependencies or release artifacts.
- Never run `docker system prune` on a shared build host simply because cache consumes space without inventory and planning.

**Net benefit** equals build time saved minus import/export/GC overhead and infrastructure cost, not the number of `CACHED` lines printed.

## 36. Production Checklist

| Check | Evidence |
| --- | --- |
| Source commit and context locked? | Git SHA, Dockerfile/context path |
| `.dockerignore` appropriate? | Excludes secrets/caches/dev artifacts |
| Dependencies have lockfiles/hashes? | Manifest review, package integrity |
| Base image managed by digest? | Image ref/platform and update policy |
| Dockerfile separates dependencies/source? | Stages and `COPY` ordering correct |
| Builder/driver supports cache backend? | `buildx ls`, version, exporter logs |
| Cache exported after prior run? | Ref/destination, success logs |
| Another runner imports successfully? | Cross-builder lab/probe |
| Selective cache hit when source changes? | Deps `RUN` cached, app rebuilt |
| Lockfile change rebuilds dependencies? | Source diff and build logs |
| Cache mount is not a source of truth? | Clean-build verification |
| Build succeeds when cache is lost? | Fallback test |
| PR jobs cannot write protected cache? | Workflow permissions, branch guards |
| Registry cache writers trusted? | ACLs, retention, audit |
| Parallel jobs have cache-write policy? | Concurrency/immutable refs |
| Cache scoped per platform/trust tier? | amd64/arm64 and branch mappings |
| BuildKit secrets/SSH properly used? | No `ARG`/`ENV` for credentials |
| No secrets in layers/cache? | Scanner and layer-aware audit |
| Fresh CVE scan runs even on cached build? | Scan report per image digest |
| Independent functional tests/gates? | Job logs, not only cached `RUN` tests |
| Artifact/provenance recorded? | Digest, commit, builder, SBOM |
| Periodic clean/fresh builds scheduled? | Freshness job and results |
| Capacity/GC/retention policy in place? | Disk/network/cost telemetry |
| Rollback and incident response ready? | Cache isolation, artifact promotion |
| Cache actually reduces total wall time? | Net wall-time improvement |

**Acceptance criteria:** cache is reusable across **different runners/builders**; changing source and lockfiles invalidates the right steps; cache sources/trust are controlled; images are tested/scanned by digest; and **the pipeline still runs correctly with no cache**.

## 37. Self-Check Questions

1. Why do ephemeral CI runners need external cache?
2. How does internal layer cache differ from an external cache exporter?
3. What roles do `--cache-from` and `--cache-to` serve?
4. Does a cache hit mean the build received the latest security scan?
5. Which inputs normally affect a BuildKit cache key?
6. Why does changing only `mtime` not guarantee `COPY` cache invalidation?
7. Why does a new upstream package not automatically invalidate a cached `RUN` command?
8. What do lockfiles and hashes provide that cache does not?
9. Why does `COPY package-lock.json` before source increase hit rates?
10. When is the `local` cache backend suitable?
11. How does `inline` cache differ from `registry` cache?
12. What are the trade-offs of `mode=max`?
13. Why does backend support depend on the Buildx driver?
14. When is `type=gha` used, and what are the risks around quota/branch scope?
15. Why should a cache ref never be deployed as a final image?
16. Why must untrusted PRs not have permission to write release cache?
17. Why can parallel jobs writing the same mutable cache ref race with each other?
18. How do layer cache and cache mounts differ?
19. Why must an empty cache mount never break build output correctness?
20. In which scenario is `sharing=locked` useful?
21. When `RUN` is cached, is the cache mount necessarily accessed?
22. Does `--pull` replace a dependency lockfile?
23. What does pinning base image digests accomplish?
24. Why is `.dockerignore` important for both caching and security?
25. Does a secret value automatically change the BuildKit cache key?
26. Why should you never put a secret token in `ARG` to bust cache?
27. In the lab, how does Builder B obtain Builder A's cache?
28. Why is `--load` needed when using a `docker-container` builder and wanting to run the image locally?
29. Beyond runtime duration, what should Build #2 verify?
30. Which steps should Build #3 cache when only the message changes?
31. Which steps should Build #4 invalidate when `deps.lock` changes?
32. Why does the lab use a separate cache directory on each export?
33. Why should lab images not be pushed to a real registry?
34. Which permissions are restricted in the GitHub Actions PR sample?
35. Which security gates should be added to the main-branch job sample?
36. Why should action versions be pinned by SHA in production?
37. Can a cache hit cause a Dockerfile `RUN test` not to re-run?
38. Why should tests/scans be decoupled from cache optimization?
39. Why is the artifact digest more important than a tag?
40. When cache poisoning is suspected, what should be done with the cache ref?
41. When CI cache is evicted due to quota, what should the pipeline do?
42. Why is AMD64 cache not always reusable for ARM64?
43. How does `--no-cache-filter` differ from `--no-cache`?
44. Why does a clean build still require lockfiles and trusted registries?
45. How do you know if a cache exporter actually reduced total build time?
46. When cache hits yet production still runs old code, what must be compared?
47. Why can intermediate cache leak secrets even if the final image is clean?
48. Should registry cache be used as the sole backup? Why or why not?
49. Which dimensions belong in cache scopes across multiple teams/branches?
50. Which evidence should be retained to audit source, cache trust, and released artifacts?

**Takeaway:** **BuildKit cache is a speedup tool, not a substitute for input management.** Structure Dockerfiles as **lockfile → dependencies → source → artifact**, pin base digests/dependency versions, use `.dockerignore`, and import/export cache via **`--cache-from`/`--cache-to`** on backends with proper permissions and retention. Distinguish **layer cache** from **`RUN --mount=type=cache`**; a sound build must produce the exact right output even when cache is empty. Separate **untrusted PRs** from protected release cache writers, keep secrets out of ARG/ENV/layers, never let cache hits bypass tests/CVE scans, and always tie verification to the **exact image digest**. Measure cache hits/misses via logs and verify artifacts after every input change.
