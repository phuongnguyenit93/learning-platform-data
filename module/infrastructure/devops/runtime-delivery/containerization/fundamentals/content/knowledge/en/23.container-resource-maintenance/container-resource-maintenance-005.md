# Cleaning Build Cache and Weighing Rebuild Costs

## Context and Goals

Container image builds occur repeatedly during development, testing, and release. Each build can pull base images, install packages, compile source code, create layers, and store intermediate results. Build cache allows reusing steps whose inputs have not changed to reduce time, bandwidth, and CPU resources.

Over time, cache can grow substantially. Multiple branches, tags, builders, CI jobs, and architectures each generate separate cache records. Old cache may no longer be used yet still occupy disk space on developer laptops, Docker Desktop VMs, CI runners, or shared builders.

Cleaning cache reclaims disk space, but clearing cache too frequently forces subsequent builds to re-download dependencies and re-run expensive steps. In CI environments, that can increase pipeline duration, runner minutes, registry/network costs, and developer wait times. In environments with shared builders, wiping cache carelessly also impacts builds across multiple projects.

Therefore, three goals must be balanced:

- **Disk stability:** keep cache within budget and prevent filling filesystems.
- **Build efficiency:** retain valuable cache for reuse.
- **Correctness and security:** avoid relying on untrusted cache and prevent sensitive data from persisting beyond its required lifetime.

This lesson belongs to the chapter **Resource Maintenance and Keeping the Practice Environment Stable** of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners can:

- Distinguish image layers, build cache records, cache mounts, and runtime images.
- Understand why cache grows and why some cache remains retained.
- Measure cache usage per builder and on the Docker host.
- Use `docker builder prune` or `docker buildx prune` with the right scope.
- Distinguish cleaning build cache from cleaning images, containers, volumes, and registry artifacts.
- Select filters, `keep-storage`, and cleanup schedules suited to workloads.
- Design Dockerfiles to leverage cache effectively.
- Use cache mounts for package managers and compilers.
- Share cache across CI jobs via cache import/export.
- Evaluate cold build costs versus cache retention costs.
- Build retention, cleanup, and post-cleanup verification policies.

## What Is Build Cache?

### Layer Cache and Cache Records

When BuildKit processes a Dockerfile, each instruction and its associated inputs can produce a reusable result. If a step's inputs have not changed and a cache record still exists, BuildKit can reuse the result instead of executing that step again.

Example:

    FROM node:22
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    RUN npm run build

If only source code changes, steps before `COPY . .` can continue using cache. The step copying source code and subsequent steps must execute again.

A cache record is not necessarily a complete runnable image. It is intermediate build data BuildKit uses to reuse a step's outcome. Some cache records reference layer snapshots; others hold metadata or intermediate data.

### Cache Keys and Invalidation

BuildKit determines whether cache can be reused based on instruction content, build context, mounts, build arguments, and related inputs.

Changes that commonly invalidate cache:

- Contents of files copied via `COPY` or `ADD` change.
- A `RUN` instruction changes.
- A build argument affecting a build step changes.
- Base image or stage dependency changes.
- Files used as inputs to a stage change.
- An earlier stage no longer has matching cache.

When one step is invalidated, subsequent dependent steps typically must re-run. Thus, instruction ordering in a Dockerfile significantly affects cache hit rates.

Not everything referenced inside a `RUN` command is automatically tracked as an input. For instance, external package repositories may change over time even if the Dockerfile does not. When package updates are needed, an intentional refresh workflow is required rather than assuming cache automatically detects internet changes.

### Cache Is Not Runtime Data

Distinguish these data types:

| Component | Purpose | Should Be Cleaned via Build Cache Prune? |
|---|---|---|
| Build cache record/layer | Reuse build step results | Yes |
| Cache mount | Retain temporary data for package managers/compilers | Can be managed alongside builder cache; check behavior and scope |
| Runtime image | Run containers or serve as release artifact | No, unless intentionally cleaning images separately |
| Container | Running or stopped instance | No |
| Volume | Application data to preserve | No |
| Registry image/cache artifact | Distribute images or cache across builders | Not deleted solely by pruning local builder |
| CI cache backend | Share cache across jobs | Has backend-specific policies and commands |

Cleaning build cache does not delete running containers or images. Conversely, deleting images does not necessarily remove all build cache. Identify the right data type before running cleanup commands.

## Why Does Cache Grow?

### Frequent Changes Create Many Cache Records

A repository with multiple branches and varying dependencies generates many build states. Each change to a base image, package lockfile, build argument, or source code can create new cache.

Old cache may remain because BuildKit does not need to free it immediately or records are still deemed useful. Cache does not automatically disappear as soon as a branch is deleted.

### Multiple Platforms and Builders

Multi-platform builds can create separate cache for different stages and platforms. Builders using `docker-container`, Kubernetes, or remote drivers maintain separate cache storage. Switching builders does not necessarily reuse the previous builder's cache.

One machine with multiple Docker contexts or multiple builders can have several independent cache areas. Cleaning cache on the currently selected builder does not automatically clean cache on other endpoints.

### Cache Mounts Holding Large Data

Example:

    RUN --mount=type=cache,target=/root/.cache/go-build \
        go build ./...

Cache mounts can persist compiler or package manager data between builds. With npm, pip, apt, cargo, or Go, cache directories can grow with downloaded dependencies and versions.

Cache mounts are not committed into the final image filesystem in the usual way, yet they still consume builder storage. If cache mounts accumulate unneeded data, an appropriate cleanup policy is needed.

### Build Cache in CI and Registries

CI runners may export cache to a registry or CI cache backend. Even after an ephemeral local runner is destroyed, remote cache continues to exist and can consume registry quotas or space.

Track separately:

- Local builder cache.
- Registry cache references.
- CI cache keys and retention.
- Published image artifacts.
- Cache on shared builders.

`docker buildx prune` only processes cache for the selected builder; it does not automatically delete cache artifacts in a registry or CI backend.

## Measuring Space Before Cleaning

### Checking Overall Docker Disk Usage

Run:

    docker system df
    docker system df -v

The output shows space for images, containers, volumes, and build cache. Verbose mode provides per-resource details.

This is the starting point for determining whether build cache is the primary disk consumer. If images or volumes consume most of the space, cleaning build cache will not resolve the root issue.

### Checking Buildx Build Cache Usage

You can run:

    docker buildx du
    docker buildx du --verbose

This shows cache usage for the current or specified builder as supported by the Buildx version. Inspect records, sizes, and usage status to see which cache consumes the most.

Before cleaning a specific builder:

    docker buildx ls
    docker buildx inspect --bootstrap

Record builder name, driver, endpoint, and nodes. If a builder uses a remote or Kubernetes driver, cache data may reside on infrastructure separate from the local machine.

### Viewing Cache per Builder

You can target a builder when checking or cleaning cache using the corresponding builder flag if supported by your CLI version. Avoid assuming the `default` builder's cache represents all cache in the environment.

Example:

    docker buildx du --builder dev-builder

If the installed version does not support that option on the subcommand, switch builders with `docker buildx use` and check again. In CI, specify the builder explicitly in the job to avoid acting on the wrong scope.

### Checking Host Filesystems

On Linux:

    df -h
    df -i
    docker info --format '{{.DockerRootDir}}'

If you need to identify which directory consumes space, use appropriate host tools:

    sudo du -xhd1 /var/lib/docker

`DockerRootDir` may differ from the default. Do not assume Docker data always resides at `/var/lib/docker`; rootless Docker, Docker Desktop, and custom configurations have distinct layouts.

On Docker Desktop, Docker data typically resides in the Linux environment's virtual disk. Cleaning cache can free space inside that filesystem, yet the host virtual disk file does not necessarily shrink immediately. Reclaim/compaction mechanisms depend on Docker Desktop version and platform; check environment documentation before manipulating disk images.

## Choosing Cache Cleanup Commands with the Right Scope

### `docker builder prune`

The command:

    docker builder prune

deletes build cache no longer retained under the current builder's policy. It usually prompts for confirmation before running.

You can run without prompting:

    docker builder prune --force

Use `--force` only in scripts or workflows with well-defined scope. Do not schedule broad pruning automatically without measuring its impact on subsequent builds.

### Cleaning Unreferenced Cache

You can request removal of all unused cache:

    docker builder prune --all

Depending on version, `--all` expands the scope of deletable cache, including cache no longer referenced by recent builds. Check `--help` for your installed version before relying on exact behavior details.

This command does not delete containers, volumes, or runtime images. However, the next build may have to re-execute more steps.

### `docker buildx prune`

Buildx has its own command to clean builder cache:

    docker buildx prune

View help:

    docker buildx prune --help

Common options depending on version:

- `--all`: expands the set of cache eligible for deletion.
- `--filter`: restricts cache records by condition.
- `--keep-storage`: sets a target amount of cache storage to retain.
- `--force`: skips confirmation prompt.

Example deleting only cache older than a duration:

    docker buildx prune --filter "until=168h"

Example setting a goal to retain around 10 GB of cache:

    docker buildx prune --keep-storage 10GB

Filters and `keep-storage` interpretation depend on Buildx/BuildKit versions. Read `docker buildx prune --help` and verify expected output before automating.

You can specify a builder:

    docker buildx prune --builder dev-builder

If using a remote or shared builder, verify the endpoint and permissions before cleaning.

### Cleaning Cache of a Specific Builder

A workflow might:
1. List builders with `docker buildx ls`.
2. Inspect the builder to clean.
3. View space with `docker buildx du`.
4. Choose filters or `keep-storage`.
5. Run prune on the right builder.
6. Re-measure space and run a test build.

Do not clean cache on a shared builder without aligning retention with the owning teams. One cleanup job can wipe warm cache for many projects.

## Distinguishing Build Cache Prune from System Prune

### `docker system prune` Has a Broader Scope

The command:

    docker system prune

can delete:
- Stopped containers.
- Networks not used by any container.
- Dangling images.
- Unused build cache within default scope.

The `-a` option expands deletion to images not referenced by containers:

    docker system prune -a

The `--volumes` option can delete volumes not used by containers:

    docker system prune -a --volumes

This is a Docker system cleanup command, not a build-cache-only cleanup command. Volumes may contain critical data even with no currently attached containers. Never use `--volumes` unless you have identified which volumes can be deleted.

### Choosing Commands by Objective

| Objective | Suitable Command |
|---|---|
| Clean build cache of current builder | `docker builder prune` |
| Clean cache for a specific Buildx builder | `docker buildx prune --builder ...` |
| View cache before cleaning | `docker buildx du` |
| View Docker space by resource type | `docker system df -v` |
| Clean stopped containers, unused networks, dangling images, and default-scope cache | `docker system prune` |
| Clean unreferenced images | Consider `docker image prune -a` or `system prune -a` |
| Clean volumes no longer used by containers | Use `volume prune`/`system prune --volumes` only after inventory and confirmation |

Do not choose `system prune` just because build cache grew. Pick the narrowest command that solves the actual problem.

## Cache Mounts and Layer Cache

### Layer Cache

Layer cache stores results of build steps. When a step's inputs remain unchanged, BuildKit can reuse the result.

Example Dockerfile placing dependencies before source:

    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    RUN npm run build

If source code changes while the lockfile does not, the `npm ci` step can remain cached. If `COPY . .` is placed before `npm ci`, source changes unnecessarily invalidate dependency installation.

### Cache Mounts

Cache mounts persist data a build command can reuse across runs, such as package downloads or compiler caches:

    RUN --mount=type=cache,target=/root/.npm \
        npm ci

Or Go:

    RUN --mount=type=cache,target=/root/.cache/go-build \
        go build ./...

Cache mounts are not committed into image layers in the standard way. They reside in builder storage and can be shared across builds by cache ID and scope.

Cache mounts can be deleted during builder pruning or storage management. Builds must still succeed cleanly when a cache mount is empty; cache is purely a performance optimization, never a mandatory dependency for producing a valid artifact.

### Cache ID and Scope

You can assign a specific ID:

    RUN --mount=type=cache,id=go-build,target=/root/.cache/go-build \
        go build ./...

IDs separate cache between projects or build types. For package managers, appropriate sharing modes can be used if concurrent builds access the cache. Sharing must consider concurrent writes and tool consistency.

Do not share cache mounts across untrusted environments if cache contents could be altered to affect another build.

### Cache Mounts Are Not for Secrets

Do not store long-lived credentials in cache mounts. Cache can outlive a single build and be reused by another build. Use BuildKit secret mounts to provide secrets only when needed:

    RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
        npm ci

Secret mounts are not committed to image layers in the standard way, though build commands could still accidentally print or copy secrets into output. Never write secrets into cache, logs, or artifacts.

## Designing Dockerfiles to Reduce Rebuild Costs

### Place Rarely Changing Inputs First

An effective Dockerfile usually:
1. Selects a base image.
2. Copies dependency manifests.
3. Installs dependencies.
4. Copies source code.
5. Builds artifacts.
6. Copies artifacts into a minimal runtime stage.

Example:

    FROM node:22 AS build
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    RUN npm run build

    FROM node:22-slim AS runtime
    WORKDIR /app
    COPY --from=build /app/dist ./dist
    COPY --from=build /app/package.json ./
    CMD ["node", "dist/server.js"]

When only source changes, dependency installation remains cached. When the package lockfile changes, `npm ci` must re-run.

### Use `.dockerignore`

Large build contexts increase context transfer times and can cause cache invalidation due to unrelated files.

Example:

    .git
    node_modules
    dist
    coverage
    .env
    *.log
    tmp
    .cache

Exclude only files unnecessary for the build. If the Dockerfile needs a file in the ignore list, adjust the rules accordingly. Do not include secrets in the build context unless required.

### Multi-Stage Builds

Multi-stage builds separate compilers and build tools from runtime images. They also clarify which stages require caching:

    FROM golang:1.24 AS build
    WORKDIR /src
    COPY go.mod go.sum ./
    RUN go mod download
    COPY . .
    RUN CGO_ENABLED=0 go build -o /out/api ./cmd/api

    FROM scratch
    COPY --from=build /out/api /api
    ENTRYPOINT ["/api"]

Build-stage cache can be much larger than the runtime image. Cleaning cache does not alter pushed images, though the next build may need to pull the compiler image and recompile.

### Do Not Use `--no-cache` as a Cleanup Schedule

The command:

    docker build --no-cache .

or:

    docker buildx build --no-cache .

skips reusing layer cache for that build. It does not clear existing cache storage. If the goal is reclaiming disk space, use prune on the proper builder.

Do not run `--no-cache` by default on every CI build without reason. It discards cache benefits and increases build time and cost.

### Distinguishing `--pull` and `--no-cache`

- `--pull` requests checking/pulling the base image per its declared reference.
- `--no-cache` ignores cache for build steps.
- Prune deletes cache records within builder scope.
- Changing the digest in `FROM` changes the pinned base image input.

If a Dockerfile uses a mutable tag, `--pull` can fetch a newer base image under that tag. If `FROM` pins a digest, `--pull` does not automatically move to a new digest. Updating a digest still requires editing the Dockerfile.

## Cache in CI and Registries

### Why Cache Export/Import Is Needed

CI runners are often ephemeral environments. If each job starts with a clean builder, local cache from the previous job disappears. Cache export enables subsequent jobs to import cache from a registry or supported backend.

Example using registry cache:

    docker buildx build \
      --cache-from type=registry,ref=registry.example.com/team/api:buildcache \
      --cache-to type=registry,ref=registry.example.com/team/api:buildcache,mode=max \
      --tag registry.example.com/team/api:2.4.0 \
      --push \
      .

The `buildcache` ref is a cache artifact, not a runtime image tag for deployment. Separate cache names from release image names to avoid confusion.

### Cache Modes

With registry cache, `mode=min` generally exports cache suited to the final build result; `mode=max` can store additional cache for intermediate stages to boost reuse in multi-stage builds. More cache can increase registry usage and storage costs.

Choose mode based on:
- Cold vs. warm build times.
- Number of stages and stage reusability.
- Exported cache size.
- Number of pipelines sharing cache.
- Registry retention.
- Cache download time and cost.

### Other Cache Backends

BuildKit can support multiple cache backends depending on version and environment, such as local directories, registries, or CI cache services. Exact syntax and features depend on Buildx/BuildKit and the CI platform.

Before using a backend, check:
- Runners have read/write cache permissions.
- Cache keys do not collide across projects or trust boundaries.
- The backend has clear quotas and retention.
- Cache can be invalidated or replaced.
- Pipelines still build successfully when cache is absent.

### Cache and Trust Boundaries

Cache can hold intermediate outputs, downloaded packages, or build artifacts. Share cache only between pipelines with appropriate code provenance and trust permissions.

Never allow pull requests from untrusted forks to overwrite cache that production release pipelines will import. Segregate cache read/write permissions, isolate namespaces/refs by project and branch, and never store secrets in cache.

## Weighing Cache Retention Costs Against Rebuild Costs

### Cost of Keeping Cache

Cache consumes:
- Disk on workstations or builders.
- Storage in registries/CI cache backends.
- Replication and backup overhead.
- Administrative time managing retention.
- Risk of storing intermediate artifacts longer than needed.

Excessive cache can cause disk pressure, preventing builders from creating new layers or starving other nodes of space.

### Cost of Rebuilding

A cold build may need to:
- Pull base images and packages.
- Download dependencies from registries/package repositories.
- Run compilers, bundlers, tests, or code generation.
- Create layers and export images.
- Push new artifacts.
- Consume CPU, memory, disk, and CI runner time.

Frequent rebuilds increase pipeline duration and runner costs. If package repositories are slow or rate-limited, cold builds are also more prone to network errors.

### Comparing Total Cost

A simple way to weigh the trade-off:

    Total cache cost =
      storage cost + management cost + retention risk

    Total rebuild cost =
      CPU/runner time + network transfer + wait time
      + opportunity cost of slow pipelines

Exact monetary figures are unnecessary for every project. Start with build duration, cache size, cache hit rate, runner minutes, and build frequency.

Example:

| Metric | With Cache | Cold Build |
|---|---:|---:|
| Build time | 3 min | 14 min |
| Cache size | 6 GB | 0 GB |
| CI runner time per run | 3 min | 14 min |
| Build frequency | 40 runs/day | 40 runs/day |

In this example, keeping 6 GB of cache can save around 440 runner minutes per day compared to cold builds. These numbers are purely illustrative; actual savings depend on cache hits, concurrency, and build size.

### When to Keep Cache Longer

- Projects build frequently.
- Compilers or downloaded dependencies are large.
- Multi-stage or multi-platform builds are time-consuming.
- Builders are shared across multiple jobs.
- Networks to package repositories are unstable.
- Cache has a high hit rate and stays within storage budget.

### When to Clean Cache Sooner

- Builders are running low on disk space.
- Cache belongs to retired branches or end-of-life releases.
- Cache is no longer used or has a very low hit rate.
- Cache contains intermediate artifacts needing short retention.
- A builder is about to be replaced or migrated.
- Storage must be freed for higher-priority workloads.

Avoid adopting a "wipe cache nightly" policy without measuring build costs. Cleanup schedules should match build frequency and storage budgets.

## Building a Cleanup Policy

### Classifying Cache by Value

You can classify cache as:

| Cache Type | Reuse Value | Suggested Policy |
|---|---|---|
| Warm cache for main branch | High | Keep within builder budget |
| Cache for supported release branches | High | Keep for support duration |
| Cache for merged feature branches | Diminishing | Can expire after a set interval |
| Cache for short-term experimental builds | Low | Short retention |
| Shared multi-platform cache | Potentially high | Monitor per builder/platform |
| Remote CI cache | Depends on key and pipeline | Manage via backend retention/quotas |

### Using Filters Instead of Deleting Everything

Example deleting cache older than seven days:

    docker buildx prune --filter "until=168h"

Example cleaning unused cache more broadly:

    docker buildx prune --all

If the builder supports `keep-storage`, aim to keep cache within budget:

    docker buildx prune --keep-storage 10GB

Exact syntax and filter semantics must be verified via `--help` for your installed version. Run manually the first time and inspect output before automating on a schedule.

### Controlled Cleanup Schedule

A periodic workflow might:
1. Measure builder disk usage.
2. Check free filesystem space.
3. Compare cache usage against budget.
4. Identify builders or nodes under pressure.
5. Prune old or unused cache using filters.
6. Re-measure space.
7. Run a representative build to confirm the builder still works.
8. Monitor build times after cleanup.

If a builder still has ample free space and a high cache hit rate, there is no need to wipe it simply because a scheduled date arrived. Schedules trigger evaluation; thresholds and cache value determine action.

### Capacity Thresholds and Headroom

Set alerts before filesystems fill up. For example:
- Alert when builder cache exceeds project budget.
- Alert when free disk falls below operational headroom.
- Alert when cache grows faster than baseline.
- Alert when builds fail with `no space left on device`.
- Monitor cache export size and registry quotas.

Headroom must account for image layers, container writable layers, logs, temporary files, and cache mounts. Never allocate 100% of disk capacity as cache budget.

## Safe Cache Cleanup Workflow

### Step 1: Identify Environment and Builder

    docker context show
    docker buildx ls
    docker buildx inspect --bootstrap

Confirm Docker context, current builder, driver, endpoint, and nodes. If using a remote or Kubernetes driver, verify the exact environment before cleaning.

### Step 2: Measure Usage and Data Types

    docker system df -v
    docker buildx du --verbose
    df -h

Distinguish build cache from images, containers, volumes, and registry cache. If disk space is consumed by volumes or logs, `buildx prune` will not fix the root cause.

### Step 3: Identify Removable Cache

Review old records, sizes, and builder ownership. Ask:
- Which project/branch does the cache belong to?
- Are any pipelines using it?
- What is the cost to rebuild it?
- Is remote cache available for re-import?
- Are there retention or forensic requirements?

Do not clean a shared builder without confirming owners and impact.

### Step 4: Choose Scope and Filters

Select the specific builder, time filter, or `keep-storage`. Start with a narrow scope. Avoid broad `system prune` when the goal is only build cache.

### Step 5: Execute Prune

Example:

    docker buildx prune \
      --builder dev-builder \
      --filter "until=168h"

If your version does not support combining options as shown, consult `--help` and follow supported syntax. Do not use `--force` on the first run before verifying scope.

### Step 6: Verify After Cleanup

    docker buildx du
    docker system df -v
    df -h

Confirm space decreased and filesystem headroom exists. Then run a representative build, time it, and observe cache hits/misses to evaluate actual cost.

### Step 7: Update Policies

If cache grows back rapidly, review Dockerfile ordering, build context, cache mounts, builder concurrency, and cache export/import. Cleanup only addresses current usage; build optimization reduces growth rate and long-term cost.

## Hands-On Exercise: Measuring and Cleaning Buildx Cache

The goal is to observe cache usage, run bounded pruning, and compare build cost before and after.

### Step 1: View Builders

    docker buildx ls
    docker buildx inspect --bootstrap

Record the active builder name and driver.

### Step 2: Measure Cache and Docker Storage

    docker buildx du --verbose
    docker system df -v
    df -h

Record cache usage, image sizes, container/volume usage, and free filesystem space.

### Step 3: Create Cache with a Repeated Build

Using a lab project with a stable Dockerfile:

    docker buildx build \
      --builder default \
      --tag local/cache-lab:1 \
      --load \
      .

Run the exact same command again and record duration. The second run will typically leverage cache if inputs did not change and the builder retained records.

### Step 4: Modify One Input

Edit one source file or build input and rebuild. Observe which stages remain cached and which must re-run. If you modify a lockfile, dependency installation may be invalidated; if only source changes, dependency layers can be reused.

### Step 5: Clean Old Cache Within Limits

In the lab environment, view help:

    docker buildx prune --help

Then try an appropriate time filter or `keep-storage`. Do not run `system prune --volumes` for this lab.

### Step 6: Re-Measure and Rebuild

    docker buildx du --verbose
    docker buildx build \
      --builder default \
      --tag local/cache-lab:1 \
      --load \
      .

Record post-cleanup build time and compare with the cached build. Do not expect every stage to be cold if cache mounts or remote cache still exist.

### Step 7: Conclude

Compare:
- Cache space reclaimed.
- Build duration before and after.
- Dependencies re-downloaded.
- Cache hit rate.
- Remaining free disk space.

From the results, propose an appropriate cache budget and retention policy for the project.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Build cache is a runtime image | Cache records are intermediate data; runtime images are separate artifacts |
| Cleaning build cache deletes running containers | Pruning build cache is not a container deletion command |
| `docker system prune` only cleans cache | It can delete stopped containers, unused networks, and dangling images |
| `--volumes` is a harmless option | It can delete unreferenced volumes containing data that must be kept |
| `--no-cache` frees disk space | It skips cache for a single build; it is not a prune command |
| `--pull` updates pinned digests | Digests remain fixed; the digest itself must be changed to receive new content |
| Cache mounts are packaged into the image | Cache mounts are builder storage used during builds, not ordinary runtime layers |
| Cache must always be kept indefinitely | Cache needs a budget and retention policy |
| Cleaning cache as often as possible is best | Cold builds increase build time, network usage, and runner costs |
| Pruning one builder cleans all builders | Cache is scoped per builder/endpoint |
| Local pruning deletes registry cache | Remote cache has separate retention and management commands |
| A cache hit proves the artifact is secure | Scanning, testing, and input provenance controls are still required |
| Sharing cache across all branches is always safe | Trust boundaries and cache write permissions must be separated |
| Reduced Docker usage immediately shrinks the host virtual disk file | Docker Desktop virtual disks may require separate reclaim/compaction mechanisms |

## Key Takeaways

Build cache reuses build step results, while cache mounts retain package/compiler data to reduce repeated work. They are distinct from runtime images, containers, volumes, and cache artifacts in registries/CI. Use `docker system df`, `docker buildx du`, and `df` to identify what occupies space before cleaning.

Use `docker builder prune` or `docker buildx prune` for build cache and verify builder scope. `docker system prune` has a broader scope; adding `--volumes` can delete volume data no longer referenced by containers. Do not use a broad command when the target is strictly cache.

Retaining valuable cache reduces cold builds, dependency downloads, and runner expenses. Cleaning cache preserves headroom and keeps storage under control. Evaluate using cache hit rates, build times, cache sizes, build frequencies, and storage/network costs. Design Dockerfiles to stabilize dependency layers, use cache mounts appropriately, export/import cache for CI when needed, and set retention per builder/project. After cleanup, re-measure space and run a representative build to confirm the environment remains functional at acceptable cost.
