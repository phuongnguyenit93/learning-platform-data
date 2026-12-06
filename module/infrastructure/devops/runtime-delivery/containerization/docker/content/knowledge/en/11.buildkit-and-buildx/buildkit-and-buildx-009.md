# Importing and Exporting Build Cache Across Runners

In CI/CD, each pipeline typically runs on a fresh **runner**. Once a job finishes, the runner's local filesystem and cache may be destroyed. A Dockerfile build that spent several minutes downloading dependencies, compiling, or generating assets must start from scratch on the next runner, even when the source code barely changed. **BuildKit and Buildx** allow **exporting** cache data to a shared location and **importing** that cache when building on another machine or builder, reusing results for unchanged steps.

This lesson belongs to the **BuildKit and Buildx** chapter in the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. This knowledge connects to Docker Engine, images/layers, Dockerfiles, registries, Compose, and goals around build optimization, CI cost control, supply-chain security, and deployment troubleshooting. The focus is not only on the `--cache-from`/`--cache-to` flags, but also on **selecting backends, scoping caches, protecting write permissions, and verifying real cache hits**.

## 1. Why Local Cache Is Insufficient Across Multiple Runners

A BuildKit builder maintains an **internal cache**: results of prior build operations, dependency graphs, filesystem snapshots, and metadata needed for reuse. When the same builder re-runs a step whose relevant inputs have not changed, it can reuse the stored result instead of executing the step again.

In CI using ephemeral runners, cache can vanish when the runner/job ends:

```mermaid
flowchart TD
    R1["Runner A: builder A"] --> B1["First image build"]
    B1 --> IC1["Builder A internal cache"]
    IC1 --> EXP["Export cache to shared backend"]
    EXP --> STORE["Registry / artifact / GHA cache"]
    STORE --> IMP["Import cache"]
    IMP --> R2["Runner B: builder B"]
    R2 --> B2["Second image build, reusing matching steps"]
```

Without a shared backend, runner B does not automatically see cache stored locally on runner A. Conversely, if two jobs genuinely share the **same persistent builder and cache**, remote import/export may be unnecessary. Understand runner lifecycles before choosing a solution.

**Three concepts to distinguish:**

| Concept | Function | Typical lifecycle |
| --- | --- | --- |
| **Builder internal cache** | Stores build results inside storage managed by the builder | Depends on builder/worker and cleanup policies |
| **Cache export** | Packages or publishes cache metadata/snapshots to a backend | Depends on registry, object/artifact storage, or cache service |
| **Cache import** | Reads published cache to find matching results for a new build | Occurs only when the build configures an import source |

Cache is an **optimization hint**, not a deployable image, not an application data volume, and not standalone proof of security.

## 2. How Does BuildKit Decide a Cache Hit?

BuildKit models the Dockerfile and required sources as a work graph, typically represented via internal operations such as LLB. Each step has inputs and dependencies on preceding steps. When a matching cache record exists, the builder can reuse the result.

Example:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
```

If only `src/server.js` changes, the `COPY package*.json` and `RUN npm ci` steps **can** retain their cache. Conversely, modifying `package-lock.json` changes the inputs to dependency installation, forcing the builder to re-run affected steps.

Cache can become invalid because:

- Contents of files copied by `COPY`/`ADD` changed, or the build context file set changed.
- Dockerfile instructions or relevant build arguments changed.
- The base image or input layer changed, e.g., a tag resolved to a new digest.
- Target platform, stage configuration, mounts, or other inputs changed.
- Cache is absent, pruned, unreadable, never exported, or never imported.

Do not treat a cache key as simply the hash of **a single line of Dockerfile text**; the builder inspects the dependency graph and relevant data. For a `RUN` command downloading unpinned data over the network, upstream results can also drift externally. **A cache hit does not guarantee a build reproduces the intended state** if those external inputs are uncontrolled.

### `CACHED` Is Different from "Build Verified Successful"

BuildKit logs typically display reused steps with `CACHED` or an equivalent status. This means the step did not need to re-execute along the current build path; it does not prove the image was CVE-scanned, application-tested, signed, or deployed to the right environment.

For trustworthy releases, still run tests, verify digests, and check provenance even when every step hits cache.

## 3. `--cache-from` and `--cache-to`: Usage Principles

With `docker buildx build`, the two key flags are:

```bash
docker buildx build \
  --cache-from type=BACKEND,... \
  --cache-to type=BACKEND,... \
  --tag my-app:dev \
  .
```

- **`--cache-from`**: configures the cache source the builder will **import/read** to look for prior build results.
- **`--cache-to`**: configures the destination where the builder will **export/write** cache after building.
- **`--tag` (`-t`)**: reference name for the output image, **not where cache is stored**.
- **Trailing `.`**: the build context, not the cache directory.

With `registry` or `local` backends, you can commonly declare both source and destination. For example:

```bash
docker buildx build \
  --cache-from type=local,src=./.build-cache \
  --cache-to type=local,dest=./.build-cache-new,mode=max \
  --load \
  -t my-app:dev .
```

This example assumes `./.build-cache` already exists with valid cache; `./.build-cache-new` is the new destination. `--load` loads the **output image** into the local Docker image store; it is not "loading cache." With supporting drivers and configs, cache can be exported independently of image export.

**Import and export are not a blind copy pair.** Cache is evaluated against the build graph; mismatched records are ignored. Stale cache can still accelerate unchanged steps, yet never forces the builder to reuse old results when inputs have changed.

## 4. Choosing a Cache Backend by Infrastructure

Buildx/BuildKit supports several cache backends; which backends actually work depends on **the driver, builder version, Docker Engine configuration, and external services**.

| Backend | Basic syntax | Best suited for | Points to note |
| --- | --- | --- | --- |
| **`local`** | `type=local,src=...` / `type=local,dest=...` | Artifact cache or shared directory between jobs | Data must actually be transferred/mounted to the next runner |
| **`registry`** | `type=registry,ref=...` | Multi-runner CI when a registry is available | Requires cache artifact push/pull and registry permissions |
| **`inline`** | `--cache-to type=inline` | Cache embedded with the pushed image | Only supports `min` cache mode and importing from image references |
| **`gha`** | `type=gha,scope=...` | GitHub Actions | Requires Actions environment/API, quota, and proper scoping |
| **`s3` / `azblob`** | Corresponding backend when supported by builder | Certain object storage setups | Availability and stability vary by version; verify docs/config before adopting |

Do not pick a backend merely because its name appears in CLI help. For instance, the **default `docker` driver** has exporter limits; many external cache backends require enabling the **containerd image store** in Engine or switching to another driver like **`docker-container`**. `docker-container` is usually the clearest choice for practicing remote caching.

### 4.1. Internal Cache and `inline`

With inline cache, cache metadata is embedded into the published output image. When another runner references that image in the registry, it can use the image reference itself as a cache source:

```bash
docker buildx build \
  --cache-to type=inline \
  --push \
  -t registry.example.com/team/app:1.2.0 .
```

Next build:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/app:1.2.0 \
  --push \
  -t registry.example.com/team/app:1.2.1 .
```

This is a **syntax** example assuming registry, repository, credentials, and Dockerfile are configured. With inline cache, you import cache via `type=registry` pointing to **the image carrying inline cache**, not via `type=inline`.

Advantage: no separate cache tag to manage. Limitation: inline exports only **`min`** cache, which may not suffice to reuse all intermediate steps in multi-stage builds. When multi-stage caches are needed, `registry` with `mode=max` is usually more suitable.

### 4.2. Dedicated Registry Cache

The `registry` backend writes cache data to a registry artifact reference:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
  --push \
  -t registry.example.com/team/app:1.2.0 .
```

Notes:

- `app:1.2.0` is the **application image** pushed for deployment.
- `app:buildcache` is a **cache reference**, and must not be treated as a runnable runtime image.
- Both registry and BuildKit must support the media types and cache export format used.
- CI requires proper credentials: **read** permission to import cache, **write** permission to export cache; never grant write access to every branch indiscriminately.

If two jobs write concurrently to the same `:buildcache` reference without coordination, one job's cache can overwrite another's. Designing **cache scope** and tag naming is part of CI operations.

## 5. `mode=min` vs. `mode=max`: Export Mode Trade-Offs

Backends supporting export modes accept the `mode` parameter:

| Mode | Typical exported contents | Scenario |
| --- | --- | --- |
| `mode=min` | Cache needed for layers/results belonging to the final exported image | Simple artifacts; wanting smaller cache size |
| `mode=max` | Includes more intermediate results, including stages omitted from the final image | Multi-stage builds with expensive dependency install/compile steps |

Example Dockerfile:

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=build /out/server /server
CMD ["/server"]
```

With `mode=min`, intermediate results of stage `build` may **not be retained thoroughly enough** for a new runner to reuse `go mod download`. With `mode=max`, the backend can store cache for more steps inside `build`, giving subsequent builds a higher hit rate.

Trade-offs:

- `mode=max` typically **increases cache size and storage/transfer cost**.
- Exported build-stage snapshots can **contain sensitive data** if the Dockerfile ever wrote secrets to the filesystem. `mode=max` thus demands strict read-access controls.
- `mode=min` does not guarantee every cache hit, yet is simpler for single-stage images.
- **Inline cache supports only `min`.** If you need full intermediate stage caches, use a backend like `registry` or `local` that supports `max`.

Do not assume `mode=max` is always faster overall; measure cache size and upload/download times in CI. For small builds, cache export overhead can exceed the saved build time.

## 6. Selecting Builders and Checking Support

The Docker CLI `buildx` manages one or more **builder instances**. Each builder has its own driver and internal cache scope. Check status first:

```bash
docker version
docker buildx version
docker buildx ls
```

You can create a builder using the `docker-container` driver to use external cache backends cleanly:

```bash
docker buildx create \
  --name cache-demo-builder \
  --driver docker-container

docker buildx inspect cache-demo-builder --bootstrap
```

This builder creation command is illustrative; do not run it if a builder with that name already exists or your organization manages shared builders. `--bootstrap` starts/verifies the builder environment. Passing `--builder cache-demo-builder` during builds avoids having to switch the default builder via `--use`.

Example:

```bash
docker buildx build \
  --builder cache-demo-builder \
  --progress=plain \
  --load \
  -t demo:local .
```

`--load` fits **single-platform** images in typical Docker image store setups. For multi-platform images, `--push` to a registry or an appropriate output format is typically used; do not assume `--load` works for every manifest list and storage backend.

### How Do Incompatible Drivers Manifest?

Some setups report an error similar to:

```text
Cache export is not supported for the docker driver
```

When encountering this, do not edit the Dockerfile randomly. First check:

1. Which builder is selected and which driver is active (`docker buildx ls`).
2. Whether Docker Engine/Buildx/BuildKit supports that backend.
3. Whether the containerd image store is enabled if needed with the `docker` driver.
4. Whether CI is actually using the newly created builder or still invoking the default builder.

**Do not alter production Engine settings automatically** just to enable a cache backend in an exercise; spin up an isolated test builder instead.

## 7. Full Hands-On Lab: Moving Cache from Builder A to Builder B

This exercise requires no registry or credentials. We use two `docker-container` builders with independent internal caches and the **`local` backend** to demonstrate the export/import flow; in CI, the cache directory would travel via artifact storage or a shared mount across runners.

### Prerequisites and Scope

Requires Docker Engine or Docker Desktop running Linux containers, Docker CLI with Buildx, permission to create builders, and ability to pull `alpine:3.21`. Work inside a dedicated `remote-cache-lab/` directory that does not overlap production projects.

If builders named `cache-lab-a`/`cache-lab-b` already exist, choose different names; never delete or reuse builders belonging to other work.

### Step 1 — Create the Application and Dockerfile

Create `deps.txt`:

```text
example-dependency=v1
```

Create `run.sh`:

```sh
#!/bin/sh
echo "Image built with BuildKit cache"
cat /app/deps.sha256
```

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS prepare
WORKDIR /src

COPY deps.txt ./deps.txt
RUN mkdir -p /out \
    && sha256sum deps.txt > /out/deps.sha256

FROM alpine:3.21 AS runtime
WORKDIR /app

COPY --from=prepare /out/deps.sha256 ./deps.sha256
COPY run.sh ./run.sh

CMD ["sh", "/app/run.sh"]
```

Stage `prepare` processes `deps.txt`; stage `runtime` takes only the result file and `run.sh`. The `RUN` step is short for ease of practice, representing heavier steps like native compilation or dependency installation in real systems.

Create `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.log
.buildkit-cache
```

The `.buildkit-cache` line is critical: the exported cache directory sits next to the Dockerfile and **must not become a `COPY` input or enter the build context** on subsequent builds.

### Step 2 — Create Two Separate Builders

```bash
docker buildx create --name cache-lab-a --driver docker-container
docker buildx create --name cache-lab-b --driver docker-container

docker buildx inspect cache-lab-a --bootstrap
docker buildx inspect cache-lab-b --bootstrap
docker buildx ls
```

Verify both builders are ready. If the machine lacks permissions or Engine uses an unsupported configuration, do not run destructive commands to "fix" state; address the environment issue properly.

### Step 3 — Build with A and Export Cache

```bash
docker buildx build \
  --builder cache-lab-a \
  --progress=plain \
  --cache-to type=local,dest=./.buildkit-cache,mode=max \
  --load \
  -t cache-lab:first .
```

Expected results:

- Builder A reads the Dockerfile, fetches the base image, and runs necessary steps.
- Output image `cache-lab:first` is loaded into Engine because `--load` was passed.
- `./.buildkit-cache` holds **cache export objects** written by the `local` backend, typically OCI metadata/index and blobs.
- That directory **is not automatically shared with other hosts**. For runner B to access it, transfer it via artifact storage, an appropriate share, or a shared backend solution.

Verify the running image:

```bash
docker run --rm cache-lab:first
```

Expected output contains `Image built with BuildKit cache` and the checksum of `deps.txt`.

### Step 4 — Build with B and Import from Local Cache

```bash
docker buildx build \
  --builder cache-lab-b \
  --progress=plain \
  --cache-from type=local,src=./.buildkit-cache \
  --load \
  -t cache-lab:second .
```

Because builder B is a separate instance, its initial internal cache does not include A's cache. It reads the exported cache from `.buildkit-cache`; given identical inputs, BuildKit logs **should show steps reused** rather than re-executed.

Look for indicators such as `importing cache`, `CACHED`, or cache-resolved steps in `--progress=plain` output. Exact log wording varies across BuildKit versions; do not rely solely on wall-clock timing to conclude import worked.

```bash
docker run --rm cache-lab:second
```

Both images yield the same application output despite being built by **two different builders**. The goal is demonstrating you can **carry cache metadata and results** to a fresh builder.

### Step 5 — Test Selective Invalidation

Change only `deps.txt` to:

```text
example-dependency=v2
```

Rebuild with builder B:

```bash
docker buildx build \
  --builder cache-lab-b \
  --progress=plain \
  --cache-from type=local,src=./.buildkit-cache \
  --load \
  -t cache-lab:changed .
```

Because the source of `COPY deps.txt` changed, that step and its dependents must recompute. Unrelated steps can still hit cache. This is correct behavior: **importing cache does not force stale results over new inputs**.

This step omits `--cache-to` because the goal is observing invalidation rather than updating the cache artifact. In real CI, export the updated cache to a destination or tag with clear versioning/scoping.

### Step 6 — Clean Up Lab Resources

Once certain you are touching only lab resources:

```bash
docker image rm cache-lab:first cache-lab:second cache-lab:changed
docker buildx rm cache-lab-a cache-lab-b
```

Remove only images and builders **created by this lab**. `.buildkit-cache` sits on the host filesystem and can be deleted manually after confirming the exact path and that nothing else uses it; never run recursive deletes on unverified directories.

**Two-physical-machine equivalent:** run the export step on runner A, upload the entire cache directory to artifact storage, download and extract it to `./.buildkit-cache` on runner B, then run the import command. Directory transfer, permissions, and artifact retention belong to your CI platform; Docker does not transfer these files automatically.

## 8. Registry Cache in Multi-Runner CI

When runners have network access to a shared registry, the `registry` backend usually avoids manual artifact directory transfers.

Fictional reference examples:

```text
registry.example.com/team/orders-api:1.4.2
registry.example.com/team/orders-api:buildcache-main
registry.example.com/team/orders-api:buildcache-feature-x
```

`registry.example.com` is a placeholder; use a real registry and confirm valid authentication.

### Building from the Main Branch with Protected Cache Read/Write

```bash
APP_REF=registry.example.com/team/orders-api:1.4.2
CACHE_REF=registry.example.com/team/orders-api:buildcache-main

docker buildx build \
  --builder cache-demo-builder \
  --platform linux/amd64 \
  --cache-from "type=registry,ref=$CACHE_REF" \
  --cache-to "type=registry,ref=$CACHE_REF,mode=max" \
  --tag "$APP_REF" \
  --push .
```

This uses **Bash/sh** syntax. It applies only to runners on an authorized branch/pipeline granted cache and image write access; never paste and run the sample registry URL verbatim. In PowerShell, adjust variable syntax accordingly.

In this layout:

- The **registry cache tag** is a dedicated target for build cache, not an application image.
- `--push` publishes the built application image to the registry.
- `mode=max` is especially helpful with multi-stage builds, subject to storage size and intermediate-artifact considerations.
- Subsequent builds in the same environment can import from `:buildcache-main` without sharing the same host.

### Feature Branch: Reading Main Cache While Writing to Its Own Branch

A runner on a feature branch can read trusted cache from main:

```bash
docker buildx build \
  --builder cache-demo-builder \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:buildcache-feature-x \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:buildcache-main \
  --cache-to type=registry,ref=registry.example.com/team/orders-api:buildcache-feature-x,mode=max \
  --push \
  -t registry.example.com/team/orders-api:feature-x .
```

This illustrates CI where feature branches may publish. For untrusted pull requests, **never grant write access** to main branch caches or production image tags. For PRs from forks, typically import allowed read-only cache and **omit `--cache-to`/`--push`** or write to an isolated namespace per policy.

Branch-scoped cache references must use valid tag characters—do not embed raw branch names containing `/` or invalid tag characters directly. CI should sanitize tag names and enforce retention cleanup for stale branch caches so storage costs do not grow indefinitely.

### Cache Is Not a Deployment Artifact

Never reuse the same tag for a **runtime image** and a **BuildKit registry cache** in a way that lets one overwrite the other. Use two separate references (`:1.4.2` and `:buildcache-main`) to prevent confusion. Always deploy vetted images pinned by verified digests, never a `buildcache` tag.

## 9. Using the GitHub Actions Cache Backend (`gha`)

In GitHub Actions, Buildx provides the `gha` backend to use the Actions cache service where supported by environment and version. This backend is convenient when you do not want to expand a container registry just for build caches.

Minimal workflow:

```yaml
name: Build with BuildKit cache

on:
  push:
    branches: [main]
  pull_request:

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Configure Buildx
        uses: docker/setup-buildx-action@v3

      - name: Build image and reuse cache
        uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          tags: cache-example:ci
          cache-from: type=gha,scope=cache-example
          cache-to: type=gha,scope=cache-example,mode=max
```

This workflow is illustrative only; verify action versions, permission policies, cache quotas, and backend APIs when adopting. GitHub Actions enforces **branch/event cache scoping rules**; PRs from forks and different branches do not share identical read/write access. Never design a shared cache as a channel where untrusted code writes records consumed by production pipelines.

`scope=cache-example` isolates caches per application or Dockerfile. If one repository builds multiple images using the default scope, exports can overwrite one another; assign distinct scopes per artifact or build group intentionally.

When invoking `docker buildx build --cache-to type=gha,...` **manually** in a job, ensure runtime environment variables/tokens provided by GitHub Actions are forwarded to Buildx as supported. `docker/build-push-action` handles this integration in normal setups; a terminal outside GitHub Actions **cannot automatically use** the `gha` backend.

### Operational Limits of Cache Services

Never treat GitHub Actions cache as permanent artifact storage. Entries can be evicted by retention/quotas or GitHub policies, and the API can be rate-limited. If the cache disappears, **the build must still succeed correctly**, just slower. Release workflows must still pass on a cache miss.

## 10. Dockerfile Cache Mounts vs. Remote Layer Cache

BuildKit supports temporary mounts such as:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt ./

RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

COPY src/ ./src/
CMD ["python", "src/app.py"]
```

`RUN --mount=type=cache` provides a **builder-managed writable area** for a `RUN` step, typically used to reuse downloads across command executions. This differs from **step/layer result caches** transferred between builders via `--cache-to`/`--cache-from`.

| Cache type | Purpose | Automatically transferred in full when exporting layer cache? |
| --- | --- | --- |
| **Layer/result cache** | Skip steps with compatible prior results | Primary target of `local`/`registry`/`gha` backends |
| **Cache mount (`RUN --mount=type=cache`)** | Retain data like package download caches across `RUN` executions | **Not by default** transferred as image/layer cache content |
| **Image layers** | Filesystem content exported inside the final image | Part of image artifact, not identical to full build cache |
| **CI artifact cache directory** | Storage for `local` backend transferred between runners | Shared only if CI uploads/downloads it properly |

For example, runner B imports layer cache from the registry and can **skip `RUN pip install` entirely** on a cache hit. Yet if `RUN pip install` must re-execute, `/root/.cache/pip` on runner B's cache mount **can still be empty** despite successful registry layer cache import.

If package download caches themselves must be shared, design explicit persistence for cache mounts or use a package proxy/mirror. Never assume `--cache-to type=registry,mode=max` automatically exports all mutable cache mount contents.

### Build Secrets and Cache Keys

`type=secret` mounts differ from `type=cache`. Secrets are not copied into the image, yet **secret contents do not automatically participate in invalidation keys** of `RUN` steps like regular file inputs. If rotating a token/credential changes the required build result, design explicit cache invalidation without exposing secrets in metadata or public build commands.

Avoid passing tokens via `ARG`, `ENV`, `LABEL`, or `COPY`; especially with `mode=max`, cache exports can capture intermediate filesystem snapshots holding sensitive data if the Dockerfile leaked them earlier.

## 11. Security and Trustworthiness of Remote Cache

**Remote cache is a build input coming from outside the current runner.** It therefore requires governance similar to artifact and dependency sources in your pipeline.

### 11.1. Separating Read and Write Permissions

- Production/main pipelines are permitted to **write** protected-scope cache when running trusted workflows.
- Untrusted pull requests may only **read** approved caches, or write to isolated branch/job-scoped caches.
- Cache tags have clear ownership, retention, and separation by project/platform.
- Registry credentials follow least privilege and never appear in Dockerfiles or build logs.

An untrusted branch could try poisoning cache contents, mutating cache tags, or abusing cache as exfiltration storage for sensitive data. Do not treat content checksums as **a substitute for write ACLs and provenance**.

### 11.2. `mode=max` and Intermediate Layers

A multi-stage Dockerfile may create temporary files, compiler outputs, or build-stage data omitted from the final runtime image. With `mode=max`, intermediate stage results are exported to the cache backend. This creates exposure risk if:

```dockerfile
# DO NOT DO THIS:
RUN echo "sensitive-token" > /tmp/token.txt
RUN rm /tmp/token.txt
```

Even though the final stage lacks the file, intermediate caches or layers can still hold the data. If a real secret leaked during a build or into cache, revoke/rotate the credential, investigate blast radius, and rebuild cleanly; deleting a single cache tag does not guarantee every copy is purged.

### 11.3. Cache Does Not Prove Provenance

A cache hit does not prove a step ran on a trusted runner or used vetted dependencies. Released images still require:

1. Pinning/controlling base images and package dependencies.
2. Verifying provenance/attestations and signatures per policy.
3. Generating or linking SBOMs to exact digests.
4. Running tests and vulnerability scans on final artifacts.
5. Applying least-privilege ACLs to caches and registries.
6. Retaining logs to audit cache import/export anomalies in pipelines.

Separate **build correctness** from **build speed**. A cache miss is a performance issue; an untrusted cache can become an integrity or data-leakage risk.

## 12. Caching Across Platforms, Branches, and Dockerfiles

A project may build multiple targets:

```text
linux/amd64
linux/arm64
debug
release
api
worker
main
feature/*
```

If every job overwrites `app:buildcache`, caches thrash continuously and lose effectiveness. Choose explicit cache scopes.

**Principles:**

- Scope caches per **application/service** if services share few build steps.
- Separate caches by **branch or protected branch** to keep PRs from overwriting production cache.
- For multi-platform builds, ensure the cache backend/manifest supports all target platforms and monitor per-architecture hit rates. Never infer an `amd64` image can substitute for `arm64`.
- Pass **multiple `--cache-from` sources** to draw from both the feature branch and main branch caches.
- Prune stale branch caches per registry/artifact storage policies so obsolete caches do not linger forever.

Importing from multiple sources:

```bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/app:cache-feature \
  --cache-from type=registry,ref=registry.example.com/team/app:cache-main \
  --tag app:test \
  --load .
```

This example assumes both cache references exist and are readable. The builder considers matching entries; there is no guarantee every import source hits. For multi-platform images, choose an appropriate output exporter rather than assuming single-platform `--load`.

## 13. Diagnosing Why a Build Still Rebuilds After Importing Cache

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| Logs show no cache import activity | Missing `--cache-from`, wrong builder, or unsupported backend | `docker buildx ls`, `--progress=plain`, build flags |
| Error saying `--cache-to` is unsupported | Builder driver/Engine does not support backend | Use `docker-container` or proper image store config |
| Registry cache not found | Wrong `ref`, cache never pushed, or missing permissions | Verify registry/tag, login, and pull permissions |
| Cache import succeeds yet `RUN` re-executes | Inputs/cache key changed, different base digest, cache omitted needed stage | Compare Dockerfile, context, platform, `mode=min/max` |
| Multi-stage build misses builder-stage cache | Exported only `min` or `inline` cache | Switch to a backend supporting `mode=max`, measure size |
| Runner B fails reading local cache | `src` directory was not transferred to B or extracted wrongly | Inspect cache directory/index/blobs and path |
| Local cache grows continuously | Old cache blobs accumulate across exports | Version/rotate artifacts, clean up deliberately |
| Two branches destabilize cache | Both overwrite the same tag/scope | Separate tags for feature branches vs. main |
| `gha` fails outside Actions | Missing runtime env/API/token or unsupported backend | Check runner, integration action, Buildx/BuildKit |
| Image built fine yet missing in `docker image ls` | Buildx did not export image to local store | Add `--load` for single-platform or `--push` for registry |
| Cache hit yet dependencies are stale | Unpinned dependency downloads or cache kept old step | Pin dependencies, update deliberately, invalidate |
| Passed `--no-cache` expecting cache hits | `--no-cache` disables using build step cache | Remove flag when benchmarking cached speed |
| Cache export very slow | Large `mode=max`, slow registry/network, or huge artifacts | Measure import/export duration separately; trim scope/size |
| Cache export fails with permission error | CI has read-only permissions or expired token | Scope permissions properly without broadening secrets |
| Code change did not invalidate cache as expected | Dockerfile didn't actually read that file, or context/ignore differed | Check `-f`, context, `.dockerignore`, and inputs |
| Suspected sensitive data leaked into cache | Dockerfile wrote secret into intermediate layer or metadata | Revoke credentials, isolate backend, rebuild cleanly |

### Short Debugging Workflow

1. Record **Builder name/driver** and confirm the active Docker context.
2. Pass `--progress=plain` to check **cache imports** and which steps report `CACHED`.
3. Verify cache backend existence, credential scopes, and exact ref/scope.
4. Compare **base image digest, platform, build args, Dockerfile, context, ignore rules**, and stages.
5. Check export mode (`min`/`max`) against intermediate stage caching needs.
6. Time **build, import, and export** separately; cache hits do not guarantee faster total CI if transfer dominates.
7. If cache misses remain puzzling, test rebuilding with internal cache on the same builder to separate **key invalidation** issues from **remote backend transfer** issues.

Do not run `docker system prune -a` or `docker buildx prune` on a shared host just to "retry clean": they can wipe caches/images used by other workflows. In exercises, prefer dedicated builders and remove only resources you created.

## 14. Production CI/CD Adoption Checklist

| Question | Passing criterion |
| --- | --- |
| Is remote cache truly needed? | Ephemeral runners or distributed builders lose internal caches |
| Which backend fits? | `local` artifact, `registry`, `inline`, or `gha` matching infra and storage budget |
| Do driver/versions support it? | Verified Buildx/BuildKit and backend compatibility |
| Is cache ref/scope clearly defined? | Separated by image, branch, platform, or pipeline as needed |
| Are read/write permissions separated? | Untrusted PRs cannot overwrite protected branch caches |
| Is `mode=min` or `max` justified? | Based on multi-stage needs, storage size, and export latency |
| Are secrets passed safely? | BuildKit secret/SSH mounts; none stored in layers/caches |
| Does shared cache enforce retention/quotas? | Old caches pruned and costs monitored |
| Do cacheless builds still succeed correctly? | Builds cleanly from source on a cache miss |
| Are dependencies pinned? | Clear base/lockfile pinning and update cadence |
| Is image output exported properly? | `--load`, `--push`, or appropriate output configured |
| Is effectiveness measured? | Cache hit logs, before/after timings, and cache size tracked |
| Are release artifacts attested? | Digests, scans, SBOM/provenance/signatures per policy |
| Is there a recovery plan for corrupted cache? | Able to bypass cache, isolate backend, and rebuild cleanly |

## 15. Self-Check Questions

1. Why do ephemeral CI runners usually fail to reuse internal cache from prior builds?
2. How do `--cache-from` and `--cache-to` differ in role?
3. How do image outputs (`--push`/`--load`) differ from cache exports?
4. How does `type=local` move cache between two machines? Does it sync files automatically?
5. When is `type=registry` more convenient than `local` cache?
6. What advantage does inline cache offer, and why is it insufficient for all steps in multi-stage builds?
7. How do `mode=min` and `mode=max` differ in the intermediate data they export?
8. Why might the `docker` driver not support a cache backend that `docker-container` supports?
9. Can two separate builders on the same machine demonstrate cache export/import?
10. If a file in the build context changes, why does importing cache not force the old `COPY` step to be reused?
11. How does `RUN --mount=type=cache` differ from remote layer cache?
12. Why can pip's cache mount be empty on runner B even when runner B successfully imports layer cache?
13. Why should distinct scopes be used for multiple images stored in GitHub Actions cache?
14. What happens if multiple branches write to the same registry cache tag?
15. Why must untrusted pull requests not have write permission to production's main cache?
16. How does `mode=max` increase the risk of exposing intermediate data?
17. How does passing `--no-cache` affect measuring remote cache effectiveness?
18. For multi-platform builds, why must you consider platforms and image/manifest export behavior?
19. How do you diagnose a build that imported cache yet still re-executed a stage?
20. Why do cache hits not replace testing, vulnerability scanning, and artifact provenance verification?

**Remember:** `docker buildx build --cache-to` **exports** cache data from the builder, while `--cache-from` **imports** cache into a new build. `local` fits pipelines transferring artifacts; `registry` fits multi-runner CI; `inline` is convenient yet limited to `min`; `gha` integrates with GitHub Actions. Cache design must account for **driver, `mode=min/max`, branch/platform scoping, access permissions, storage size, and data retention**. Caches accelerate builds, while correctness and image security must still be verified independently.
