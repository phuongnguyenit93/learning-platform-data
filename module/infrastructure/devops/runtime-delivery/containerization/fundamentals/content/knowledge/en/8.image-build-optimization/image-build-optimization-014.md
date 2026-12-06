# Exporting, Importing, and Sharing Build Cache in Team Environments

In the **Image Build, Cache Optimization, and Multi-Stage Build Organization** chapter, caching does more than speed up builds on a single developer machine. When multiple team members or CI runners build the same image, exporting cache to shared storage and importing it in subsequent builds can significantly cut time spent installing dependencies, compiling, and creating artifacts.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, development teams must understand image layers, build contexts, runtimes, and image distribution workflows. Build cache is supporting data for creating images; it enables reusing results of already-executed steps, yet it does not replace released images, dependency lockfiles, testing, or artifact provenance. To share cache safely, teams must pick the right backend, configure access permissions, organize caches by branch, and control cache updates.

## 1. Why Share Build Cache?

Docker builders can store step results on the local machine. When rebuilding with matching inputs, the builder can reuse older results instead of rerunning commands. However, local cache is typically tied to the builder or host that created it.

In team environments, common scenarios include:

- A new team member clones the repository and has to download and install all dependencies.
- Fresh CI runners are spun up per pipeline and lack caches from earlier runs.
- Multiple branches build the same image with mostly identical dependencies.
- A team builds across multiple architectures or build environments.
- Multi-stage builds have expensive intermediate stages that do not appear in the final image.

If cache sits only on one machine, other machines must repeat that work. Exporting cache to a registry, shared directory, or CI cache backend lets other builders import existing results and resume from the appropriate point.

Example workflow:

~~~text
                 Repository and Dockerfile
                           |
             +-------------+-------------+
             |                           |
             v                           v
       Developer A                   CI runner
             |                           |
       BuildKit builder              BuildKit builder
             |                           |
       Import cache  <------------  Import cache
             |                           |
       Build image                    Build image
             |                           |
       Export cache  ------------>  Export cache
             |                           |
             +------ Registry/cache -----+
                           |
                    Subsequent builds
~~~

Cache is shared by content and step dependencies. A new builder can import cache yet still rerun steps whose inputs differ, lack matching cache entries, or depend on environment-specific state.

## 2. Distinguishing Cache Types

Before choosing a sharing method, distinguish the cache types commonly encountered during builds.

### 2.1. Layer Build Cache

Layer build cache stores results of Dockerfile steps such as `RUN`, `COPY`, or `ADD`. When a step's inputs match the cache, the builder can reuse the generated result.

Example:

~~~dockerfile
FROM node:22-bookworm-slim
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build
~~~

When source changes while manifest and lockfile remain unchanged, the builder can reuse the dependency installation cache. Layer cache is the primary target exported and imported by BuildKit cache exporters/importers.

### 2.2. BuildKit Cache Mounts

A cache mount is a cache directory temporarily mounted into a `RUN` step, such as an npm cache directory:

~~~dockerfile
RUN --mount=type=cache,target=/root/.npm npm ci
~~~

Cache mounts let package managers reuse downloaded files when the `RUN` step must execute again. They differ from layer cache: layer cache can skip the `RUN` step entirely, whereas cache mounts help the `RUN` step execute faster using saved downloads.

Do not assume cache mount contents are included in external cache exports. Cache mounts are managed separately by the builder, and persistence depends on the builder/backend type. Builds must still succeed when cache mounts are empty or when runners move to new hosts.

### 2.3. Local Builder Cache

Builders normally store cache locally on the host or inside the BuildKit environment they manage. Local cache offers fast access, though it does not automatically appear on other machines.

Local cache suits repeated builds on the same machine. For ephemeral CI runners or multi-machine teams, a shared backend or cache export/import workflow is needed.

### 2.4. External Cache

BuildKit supports common cache exporter/importer types:

| Backend | How It Stores Cache | Use Case |
|---|---|---|
| `local` | Directory in OCI image layout format on the filesystem | Sharing via shared disk, CI artifacts, or file archives |
| `registry` | Cache stored under a dedicated registry reference | Shared access across multiple developers and CI runners |
| `inline` | Cache metadata embedded in the exported image | Simple setup coupling cache with the image |
| `gha` | GitHub Actions cache backend | Pipelines running in GitHub Actions |

Not every builder supports every exporter. `registry` and `local` exporters are commonly used with Buildx/BuildKit; the `gha` backend requires a GitHub Actions environment supplying matching credentials and runtime.

## 3. Buildx and BuildKit as the Cache-Sharing Foundation

Docker Buildx is an extended build CLI built on BuildKit. The `--cache-from` and `--cache-to` options import cache from a backend and export cache after building.

On a developer machine or CI runner, you can create a builder using the `docker-container` driver:

~~~bash
docker buildx create --name team-builder --driver docker-container --use
docker buildx inspect --bootstrap
~~~

The `docker-container` driver runs BuildKit inside a separate container and supports standard cache exporter features. Check the active builder:

~~~bash
docker buildx ls
docker buildx inspect
~~~

Some default Docker setups use the `docker` driver. Supported exporters depend on the driver, Buildx version, and image store configuration. If an exporter reports it is unsupported, inspect the driver and version rather than assuming cache syntax is wrong.

A Buildx build command can explicitly specify cache source and cache destination:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main,mode=max \
  -t registry.example.com/team/catalog-api:1.4.0 \
  --push .
~~~

In this example:

- `--cache-from` tells the builder to import cache from the registry.
- `--cache-to` tells it to export cache after the build.
- `mode=max` enables exporting caches of intermediate stages, helpful for multi-stage builds.
- `-t` tags the release image.
- `--push` pushes the output image to the registry.

The `buildcache-main` reference is cache storage, not a production image tag. Keep cache references and image references distinct to avoid accidentally deploying cache as an application.

## 4. Exporting and Importing Cache via a Registry

A registry is a suitable backend when multiple machines need network access to cache. Team members can import cache before building and export updated cache afterward.

### 4.1. Preparing the Registry

Log in to the registry with an authorized account:

~~~bash
docker login registry.example.com
~~~

The account needs read access to import cache and write access to export cache. Do not share one administrative account across the entire team. CI should use dedicated credentials scoped to repositories and permissions as needed.

Choose a dedicated cache reference, for example:

~~~text
registry.example.com/team/catalog-api:buildcache-main
~~~

Cache references can use tags organized by branch or build stream. Do not reuse a release image tag as a cache tag unless you fully understand how the exporter updates manifests and metadata.

### 4.2. Exporting Cache

Use `--cache-to`:

~~~bash
docker buildx build \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main,mode=max \
  --tag registry.example.com/team/catalog-api:1.4.0 \
  --push .
~~~

The exporter writes cache to the chosen registry reference. With `mode=max`, the cache can hold results of intermediate stages, including build stages absent from the final image. This helps when build stages involve heavy dependency installs or compilation.

If you only need caches for layers belonging to the final image, choose `mode=min`. The cache is smaller, though it may lack intermediate steps needed for reuse in multi-stage builds.

### 4.3. Importing Cache

Use `--cache-from`:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --tag registry.example.com/team/catalog-api:1.4.1 \
  --push .
~~~

The builder reads cache metadata and content from the registry. If a step has matching inputs, it can reuse the cached result.

Importing cache does not automatically skip every step. When source, manifests, build arguments, base images, or step configs change, the builder reruns the affected portions.

### 4.4. Combining Multiple Cache Sources

You can import cache from multiple references. For instance, a feature branch can pull cache from both the main branch and its own prior branch cache:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-feature-x \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-feature-x,mode=max \
  --tag registry.example.com/team/catalog-api:feature-x \
  --push .
~~~

The builder searches for matching results across the declared cache sources. If no matching entry exists for a step, that step executes normally.

This lets new branches start warm from `main`'s latest cache and maintain their own cache for follow-up builds. Never have every branch overwrite the same cache reference if pipelines can run concurrently.

## 5. mode=min and mode=max

BuildKit cache exporters commonly export at two levels:

- **mode=min:** exports only layers needed for the final output image.
- **mode=max:** exports caches of intermediate stages as well, including stages excluded from the final image.

Multi-stage example:

~~~dockerfile
FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:stable
COPY --from=build /app/dist /usr/share/nginx/html
~~~

The final image holds only Nginx contents and artifacts copied from the `build` stage. With `mode=min`, the cache may omit full steps inside the `build` stage. If the team wants to reuse `npm ci` or intermediate steps, `mode=max` is usually more suitable.

| Criterion | mode=min | mode=max |
|---|---|---|
| Cache scope | Layers needed for final image | Includes intermediate stage caches |
| Cache size | Usually smaller | Usually larger |
| Multi-stage builds | May miss build stage caches | Helpful when caching all stages |
| Export and storage cost | Usually lower | Can be higher |
| Best fit | Simple images or caching only runtime output | Multi-stage builds with expensive dependencies and compilation |

You do not always need `mode=max`. Weigh saved build time against registry space, transfer costs, and the sensitivity of intermediate layers.

## 6. Exporting and Importing Cache with the Local Backend

The `local` backend stores cache in a filesystem directory. This fits workflows passing caches through CI artifacts, shared drives, or archives for another builder to import.

Export cache:

~~~bash
docker buildx build \
  --cache-to=type=local,dest=./build-cache,mode=max \
  --tag catalog-api:local \
  --load .
~~~

Import cache in a later build:

~~~bash
docker buildx build \
  --cache-from=type=local,src=./build-cache \
  --tag catalog-api:local .
~~~

The target directory is written in the cache exporter's OCI image layout format. It is not a standard image archive meant for `docker load`.

To transfer the cache as a single archive file, compress the exported cache directory and ship it through artifact storage. On the receiving machine, extract it to a directory and pass that path as `src` to `--cache-from`.

Do not place the cache directory inside the build context if the Dockerfile might `COPY` the full context. If it must live there, exclude the cache folder in `.dockerignore`; otherwise, every cache update alters the build context and causes unnecessary cache misses.

The `local` exporter may update the cache index on subsequent exports while retaining old blobs per backend management. Implement cleanup policies or rotate cache directories over an appropriate lifecycle to avoid unbounded disk growth.

### 6.1. Do Not Confuse Cache with Image Archives

These two commands serve a different purpose:

~~~bash
docker save -o catalog-api.tar catalog-api:1.4.0
docker load -i catalog-api.tar
~~~

`docker save` and `docker load` package and load Docker images. They are not the standard mechanism for exporting and importing BuildKit build cache.

To share build cache, use an appropriate cache exporter/importer such as `type=local`, `type=registry`, or another supported backend. To distribute runnable images, use a registry or image archives. The two artifacts have distinct lifecycles and goals.

## 7. Inline Cache

Inline cache embeds cache metadata inside the exported image itself. It is a simple option when teams want to distribute the image and cache metadata under one reference.

Example:

~~~bash
docker buildx build \
  --cache-to=type=inline \
  --tag registry.example.com/team/catalog-api:1.4.0 \
  --push .
~~~

When importing cache, that image reference acts as the source:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:1.4.0 \
  --tag registry.example.com/team/catalog-api:1.4.1 \
  --push .
~~~

Inline cache has notable limitations:

- Cache metadata is embedded in the image, so the image must be exported.
- The inline exporter supports only a cache scope equivalent to `mode=min`.
- If full intermediate stage caching is needed, the registry cache exporter with `mode=max` is usually better.
- Cache read permissions are tied to read permissions on the image holding the metadata.

Inline cache is convenient for simple workflows, though not always ideal for large multi-stage builds.

## 8. Sharing Cache in GitHub Actions

For pipelines running on GitHub Actions, BuildKit provides a `gha` backend to store cache in the GitHub Actions cache service.

Example using the Buildx CLI in a workflow environment with required permissions and environment variables configured:

~~~bash
docker buildx build \
  --cache-from=type=gha,scope=catalog-api \
  --cache-to=type=gha,scope=catalog-api,mode=max \
  --tag catalog-api:ci \
  --load .
~~~

`scope` distinguishes caches belonging to different images or build streams. If multiple images share the default scope, they can overwrite each other's caches. Name `scope` by image and consider adding branch or build purpose.

The `gha` backend relies on the GitHub Actions environment and workflow-provided tokens. This command cannot be run arbitrarily on a laptop outside a workflow to access the cache service.

GHA caches have size quotas, retention policies, and eviction behavior. Pipelines must tolerate missing or expired caches: builds must still succeed from scratch.

## 9. Cache Strategies for Teams and Git Branches

A practical strategy maintains a primary cache for the default branch and separate caches per branch or pipeline type.

Example convention:

| Stream | Cache Imported | Cache Exported |
|---|---|---|
| `main` branch | Latest `main` cache | `main` cache |
| Feature branch | `main` cache and feature branch cache | Feature branch cache |
| Fork pull request | Public or read-allowed cache | Do not write to shared cache |
| Release pipeline | `main` cache or latest release cache | Separate release cache or `main` cache per policy |
| Multi-image CI | Per-image cache | Dedicated cache reference per image |

Feature branches can import `main` cache to reuse shared steps, then export their own cache. Once merged, the `main` pipeline updates `main` cache from reviewed source.

### 9.1. Avoiding Concurrent Pipelines Writing the Same Cache Reference

A registry cache reference is typically a mutable reference. If two pipelines write to the same cache tag simultaneously, the second write can replace metadata just exported by the first. That can lose useful cache or produce unpredictable results in subsequent builds.

Ways to reduce contention:

- Give each branch its own cache tag.
- Allow only trusted `main` pipelines to update `main` cache.
- Let pull requests import only read-allowed caches and export separate caches if needed.
- Use concurrency controls or serialize `main` cache publishing when pipelines can overlap.
- Set cleanup rules to prune caches for deleted or inactive branches.

You do not need to keep caches for every commit indefinitely. Cache is solely a performance optimization; when old caches are deleted, builders must be able to rebuild from the Dockerfile and source.

### 9.2. Sharing Cache Among Team Members

In small teams, an internal registry can act as a shared cache. Members log in to the registry, import `main` cache, build, and export to their own branch cache.

Example:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-alice,mode=max \
  --tag catalog-api:alice \
  --load .
~~~

Others can import `main` cache and caches of allowed shared branches. Do not force all machines to write to the same tag. In larger teams, CI usually publishes official caches after pipelines pass required checks.

## 10. Caching in Multi-Stage and Multi-Platform Builds

Multi-stage builds involve many intermediate steps such as installing compilers, downloading dependencies, compiling, and packaging. Sharing only the final image cache can leave heavy build-stage work repeating every time.

With the registry exporter, consider `mode=max` to export intermediate stage caches. Other runners can then import the cache and reuse matching steps.

For multi-platform builds:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main,mode=max \
  --tag registry.example.com/team/catalog-api:1.4.0 \
  --push .
~~~

Caches for architecture-dependent steps can differ between `amd64` and `arm64`. Architecture-independent steps may be shared in some scenarios, but never assume a build result for one platform substitutes for another platform.

Inspect BuildKit output per platform, ensure the builder can build target architectures, and verify command stages have suitable execution support such as QEMU or native builders. Cache only reuses valid results; it does not replace testing images on target architectures.

## 11. Security and Access Control for Shared Caches

Caches can hold intermediate layers, copied source files, downloaded packages, build artifacts, and other data produced during builds. If a Dockerfile accidentally places secrets into a layer, exporting cache can spread that data to the registry or cache backend.

Follow these principles:

- Never `COPY` secrets into the build context and never put tokens in `ARG` or `ENV`.
- Use BuildKit secret mounts for credentials needed only during a single `RUN` step.
- Exclude `.env` files, private keys, and credentials from the build context using `.dockerignore`.
- Grant cache read access only to authorized groups; restrict write access to trusted pipelines.
- Never import caches from untrusted sources unless origin and controls are verified.
- Never use cache references as image release targets or business artifact storage.
- Enforce retention and cleanup to limit stale data and storage costs.
- Inspect intermediate layers and build contexts when investigating suspected secret leaks.

In particular, `mode=max` exports extra layers from build stages absent from the final image. This improves cache reuse, yet can expose additional source or intermediate artifacts if the build puts sensitive data into layers.

Cache is not proof that an image has been tested or approved. Deploy only image artifacts that passed verification and are identified by appropriate tags/digests.

## 12. Cache Does Not Guarantee Fully Reproducible Builds

Cache reuses step results whose inputs match. It does not solve all build determinism problems.

For example, a `RUN` command downloading a package from a URL that changes over time can hit cache and retain an old result. When cache is bypassed or absent on a fresh runner, the command may fetch different contents. This shows that the build recipe itself must still control input sources.

To improve reproducibility:

- Pin base images by digest when locking content.
- Use lockfiles and pin dependency versions.
- Verify checksums or signatures on downloaded artifacts.
- Record build arguments and platforms.
- Avoid relying on current timestamps, undeclared files, or uncontrolled network state.
- Run builds both with cache and with an empty cache in appropriate verification workflows.
- Attach provenance and SBOMs to released images where supported.

When updating package repositories or base images, intentionally refresh inputs or caches per policy. Do not rely on deleting caches as the sole mechanism for updating dependencies.

## 13. Observing Cache Hits, Cache Misses, and Disk Usage

Use verbose output to see whether the builder imports and reuses cache:

~~~bash
docker buildx build --progress=plain .
~~~

Look for these signs:

- BuildKit reads the declared cache source.
- Eligible steps show cached status or reuse from cache.
- `COPY` steps rerun when input files change.
- `RUN` steps downstream of a cache miss may need to re-execute.
- If no matching cache exists, the build proceeds normally by executing the steps.

Check builder cache disk usage:

~~~bash
docker buildx du
~~~

Prune unneeded local cache:

~~~bash
docker buildx prune
~~~

`prune` affects only the active builder's cache. Understand the builder and cache scope before pruning. It does not delete caches stored in a registry or CI backend.

For registries, monitor repository storage, cache tags, and registry retention policies. Do not delete cache tags actively used by other pipelines. For the `local` backend, monitor cache folder and archive sizes. For `gha`, monitor cache quotas and eviction policies.

## 14. Workflow for Implementing Shared Cache

A practical team workflow can include:

1. **Select a backend:** use an internal registry when multiple hosts share cache; use local/artifact backends when shipping cache per pipeline; use `gha` in GitHub Actions workflows.
2. **Create a builder:** pick a BuildKit driver supporting the chosen exporter.
3. **Establish naming conventions:** create distinct cache references by image, branch, and build purpose.
4. **Configure permissions:** assign appropriate read/write rights to developers and CI.
5. **Import cache:** declare one or more sources via `--cache-from`.
6. **Build:** ensure Dockerfile, build context, lockfiles, and platform match intended inputs.
7. **Export cache:** use `--cache-to`, selecting `mode=min` or `mode=max` as needed.
8. **Export image:** push the release image by tag and record its digest.
9. **Observe:** inspect build output, measure duration, and monitor cache usage.
10. **Clean up:** enforce retention by branch, image, and usage history.

Simple registry pipeline example:

~~~bash
docker buildx build \
  --cache-from=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main \
  --cache-to=type=registry,ref=registry.example.com/team/catalog-api:buildcache-main,mode=max \
  --tag registry.example.com/team/catalog-api:1.5.0 \
  --push \
  .
~~~

For feature branches, swap the target cache to a branch-specific tag. The `main` pipeline can update `main` cache after code is reviewed and tested.

## 15. Common Errors When Sharing Cache

**Fresh builder lacks cache even though another machine built.** Cache was not exported or the runner did not pass `--cache-from`. Check backend, permissions, and cache references.

**Exporting registry cache fails.** Check builder driver, Buildx/BuildKit version, registry login, push permissions, and reference name.

**Cache holds only final image layers.** The exporter may be using `mode=min`. If intermediate stage caches are needed, consider `registry`/`local` exporter with `mode=max`.

**Two images overwrite each other's cache.** Multiple pipelines may share a tag or GHA scope. Separate cache references/scopes by image and build stream.

**Cache from another branch is unused.** Build step inputs may differ, cache expired, or the reference is wrong. Read `--progress=plain` output and check Dockerfile/context.

**Build passes on cached machine yet fails on fresh runner.** The build may depend on a cache mount or undeclared file. Test with an empty cache and ensure all required inputs are produced inside the workflow.

**Local cache folder bloats the build context.** Move the cache outside the context or exclude it in `.dockerignore`.

**Using `docker save`/`load` to move BuildKit cache.** Those commands handle image archives. Use the appropriate cache exporter/importer instead.

**Shared cache contains secrets.** Inspect build context and layers, revoke exposed credentials, strip secrets from the workflow, and rebuild.

**Using stale cache when intending to update dependencies.** Caches can preserve old `RUN` results. Intentionally change inputs, update digests/lockfiles, or refresh build steps per policy.

## 16. Team Checklist

- [ ] Selected a cache backend suited for developers and CI.
- [ ] Builder supports the chosen exporter/importer.
- [ ] Cache references are separate from release image references.
- [ ] Caches are named by image and branch or build stream.
- [ ] `--cache-from` points to caches the builder has read access to.
- [ ] `--cache-to` points to caches the builder has write access to.
- [ ] Selected `mode=min` or `mode=max` according to multi-stage needs.
- [ ] Concurrent pipelines do not unintentionally overwrite shared caches.
- [ ] GHA caches have separate scopes for distinct images or workflows.
- [ ] Local caches do not accidentally sit inside the build context.
- [ ] Secrets and sensitive data are never placed into layers or caches.
- [ ] Builds still succeed when caches are empty or expired.
- [ ] Released images are tested and identified by digest.
- [ ] Retention policies, disk monitoring, and cache cleanup are in place.

## 17. Conclusion

Exporting, importing, and sharing caches lets multiple builders reuse build results, especially when CI runners are ephemeral or teams build the same image across many branches. BuildKit provides backends such as `local`, `registry`, `inline`, and `gha`, each with its own storage model, limits, and access controls.

To share cache effectively, use dedicated cache references, import relevant caches, select `min` or `max` export modes, organize caches by branch, and prevent concurrent pipelines from clobbering the same reference. Cache must be treated as regenerable performance data. Controlled Dockerfiles, source, lockfiles, and inputs remain the foundation for builds to succeed when no cache exists. Combining access controls, secret hygiene, cold-build testing, and image digest tracking lets teams speed up builds while preserving traceability and reliable deployments.
