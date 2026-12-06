# Distinguishing Base Image Refresh from Build Cache Invalidation

## Context and Objectives

When building container images, two needs often arise together: using a newer version of the base image and ensuring build steps are re-executed. Docker provides two commonly mentioned options: **--pull** and **--no-cache**. They solve two different problems.

- **--pull** instructs the builder to try fetching a newer version of referenced images, especially the image in the `FROM` instruction.
- **--no-cache** instructs the build not to reuse cached results from build steps, so that instructions that need to execute run again.

Refreshing the base image does not automatically mean rerunning every `RUN` command. Conversely, invalidating the build cache does not automatically ensure the builder pulls a new base image from the registry. If both conditions are required, you can combine both options in the same build command.

This lesson belongs to the **Image Build, Cache Optimization, and Multi-Stage Build Organization** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, you will be able to:

- Distinguish pulling a new base image from invalidating the cache of build steps.
- Explain why `--pull` does not force every `RUN` command to re-execute.
- Explain why `--no-cache` does not automatically refresh the base image tag in use.
- Choose when to use `--pull`, `--no-cache`, or both depending on the goal.
- Understand the impact of mutable tags and immutable digests on freshness and reproducibility.
- Recognize caching behavior for `RUN`, `COPY`, cache mounts, and remote caches in BuildKit.
- Design Dockerfiles and CI pipelines to update dependencies in a controlled manner.
- Diagnose cases where a build succeeds yet still uses an outdated base image or dependencies.

## Two Types of State That Need Refreshing

An image build can depend on multiple sources of state:

1. **Base image:** the filesystem and metadata referenced by `FROM`, such as `alpine:3.20` or `node:22`.
2. **Build cache:** results of previous instructions, which can be reused if the cache key matches.
3. **External dependencies:** packages downloaded during `RUN`, artifacts fetched from repositories, or source code accessed over the network.
4. **Cache mounts:** cache directories maintained by BuildKit across builds, such as caches for npm, pip, or apt.
5. **Remote build cache:** cache exported to or imported from a registry or other backend.

The two main options can be illustrated as follows:

    Registry
       |
       | --pull: attempt to fetch a newer referenced image
       v
    Base image used for the build
       |
       v
    Build instructions
       |
       | --no-cache: do not reuse instruction cache
       v
    Execute build steps and create layers
       |
       v
    Output image

`--pull` affects image resolution and fetching. `--no-cache` affects reusing stored build results. External dependencies and cache mounts still have their own rules; refreshing them requires designing build commands and caches accordingly.

## Refreshing the Base Image with --pull

### Base Image Referenced by FROM

Example Dockerfile:

    FROM alpine:3.20
    RUN apk add --no-cache curl
    COPY app.sh /usr/local/bin/app
    ENTRYPOINT ["/usr/local/bin/app"]

When building, the builder needs the `alpine:3.20` image as the base for the stage. If the machine already has this image in its local content store, the builder can use the existing image per the reference and default policy.

The command:

    docker build -t demo-app:local .

instructs the builder to perform the build. If the `alpine:3.20` tag already exists locally, do not assume the builder always checks the registry for the latest version of that tag on every build.

Using `--pull`:

    docker build --pull -t demo-app:local .

This option asks the builder to try pulling a newer version of referenced images. If the `alpine:3.20` tag was updated on the registry, the builder can pull the new content and use it as the build base.

With Buildx:

    docker buildx build --pull -t demo-app:local .

The `--pull` option is useful when you want to pick up updates from a base image published under a mutable tag.

### --pull Does Not Mean Dropping the Entire Build Cache

Suppose the Dockerfile is:

    FROM alpine:3.20
    RUN apk add --no-cache curl
    COPY app.sh /app/app.sh

First, the builder pulls the base image and runs `RUN` and `COPY`. Later, the registry updates `alpine:3.20`. When running:

    docker build --pull -t demo-app:local .

the builder tries to fetch the new base image. If the base image digest changed, the cache keys of steps depending on the base can change and those steps need to rebuild. However, `--pull` is not a command that independently invalidates all caches. Steps unaffected by input changes can still leverage the cache if their cache keys match.

Conversely, if the base image did not change and the instructions and inputs remain identical, the builder can still reuse the cache. This is expected: the goal of `--pull` is to refresh referenced images, not to force every build step to rerun.

### --pull Does Not Automatically Update All Dependencies

Example:

    FROM node:22
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    CMD ["node", "server.js"]

`--pull` can refresh `node:22`. However, if the builder can still reuse the cache of `RUN npm ci` because its inputs have not changed, the package installation might not re-execute.

Even if `RUN` executes again, dependency outcomes still depend on `package-lock.json`, registry sources, version constraints, and repository state. `--pull` only addresses referenced images; it is not a general command to update every application library.

## Invalidating Build Cache with --no-cache

### How Does the Build Cache Work?

The builder saves instruction results so they can be reused in future builds. When an instruction and its relevant inputs match a cache key, the builder can reuse the result instead of re-executing that step.

Example:

    FROM node:22
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN npm ci
    COPY . .
    RUN npm run build

If the package manifest and lockfile do not change, the `COPY` and `RUN npm ci` steps can be cached. If only source files change, the builder can reuse the dependency layer and only rerun affected subsequent steps.

Caching reduces build time, lowers load on package registries, and improves developer feedback loops. However, caching can be undesirable when you need to re-verify a step that depends on external data not captured in the cache key.

### --no-cache Forces Instruction Re-execution

The command:

    docker build --no-cache -t demo-app:local .

instructs the builder not to use cache for build steps. Instructions such as `RUN`, `COPY`, and other steps are processed again according to the build graph instead of pulling results from old instruction cache.

With Buildx:

    docker buildx build --no-cache -t demo-app:local .

This option is useful when:

- You want to verify that a `RUN` step actually succeeds against the current dependency state.
- You suspect caching is masking a build error.
- You need to verify a clean build in CI.
- You are changing the dependency installation workflow and want to observe the outcome from scratch.
- You are investigating why a layer did not update as expected.

### --no-cache Does Not Automatically Pull a New Base Image

Suppose the machine has an older `alpine:3.20` and the Dockerfile uses:

    FROM alpine:3.20
    RUN apk add --no-cache curl

Running:

    docker build --no-cache -t demo-app:local .

The builder will not reuse instruction cache, but the `FROM` reference can still be resolved from the locally available image under default pull behavior. Do not treat `--no-cache` as equivalent to `--pull`.

If you need to pull the latest base image for the tag and simultaneously re-execute build steps, use:

    docker build --pull --no-cache -t demo-app:local .

The two options work together because they control two different layers of state.

## Direct Comparison of --pull and --no-cache

| Criterion | --pull | --no-cache |
|---|---|---|
| Primary goal | Try fetching newer referenced images from the registry | Do not reuse build instruction cache |
| Effect on FROM | Yes: refreshes referenced image when a newer version exists | Does not automatically request pulling a newer version |
| Effect on RUN | Does not automatically force every `RUN` to rerun | Forces build steps to re-execute instead of using instruction cache |
| Effect on COPY | Only changes indirectly if base or related inputs change | Does not use cache for `COPY` steps |
| Updating external packages | Only if the build step runs and the package manager command actually updates | Build step reruns, though the result depends on the command and separate caches |
| Clears cache mounts | No | Should not be assumed; cache mounts have their own lifecycle and mechanism |
| When used alone | Want to refresh base images | Want to rebuild instructions |
| Combined | Use with `--no-cache` when both are needed | Use with `--pull` when both are needed |

Rule of thumb:

- **--pull:** refreshes the base image source.
- **--no-cache:** skips cached results of build steps.
- **--pull --no-cache:** refreshes referenced images and reruns build steps.

## Cache Keys and What Causes a Step to Rerun

Caching is not a simple machine-wide on/off switch. The builder evaluates cache keys per instruction and relevant inputs.

### RUN

For `RUN`, caching typically depends on the instruction content and input filesystem state. The builder does not automatically know that a package repository on the Internet just changed.

Example:

    RUN apt-get update
    RUN apt-get install -y curl

If the first instruction is cached, a build may skip running `apt-get update` again even if the repository has newer packages. The second instruction can also be reused if its cache key has not changed.

A common pattern is combining metadata update and package installation in the same `RUN`:

    RUN apt-get update \
        && apt-get install -y --no-install-recommends curl \
        && rm -rf /var/lib/apt/lists/*

This reduces the risk of using stale package metadata from a separately cached update step. However, if the entire `RUN` remains cached, the command still does not rerun. When re-execution is genuinely required, use an appropriate cache strategy such as `--no-cache` or intentional cache busting.

### COPY and ADD

`COPY`/`ADD` caching inspects the contents and relevant metadata of sources per builder rules. If a source file changes, that step's cache key changes and the `COPY` step along with subsequent dependent steps must run again.

Changing only a file's `mtime` does not necessarily invalidate `COPY` cache. Therefore, do not rely on `touch`ing a file as a dependable way to force `COPY` to rerun.

If you need precise input control, put an actually changing file or parameter into the build context or appropriate build argument.

### Instruction Ordering

Dockerfiles are typically ordered with infrequently changing steps first and frequently changing steps later:

    FROM node:22
    WORKDIR /app

    COPY package.json package-lock.json ./
    RUN npm ci

    COPY src/ ./src/
    RUN npm run build

When source changes while the lockfile stays unchanged, the builder can keep the dependency cache and rerun only source copying and building. If `COPY` of all source precedes `npm ci`, every source change can unnecessarily invalidate the dependency layer cache.

Optimizing instruction order does not alter the meaning of `--pull` or `--no-cache`. It helps caching work effectively during routine builds.

## Cache Mounts and Remote Cache

### BuildKit Cache Mounts

BuildKit supports mounting a cache directory into a build step:

    # syntax=docker/dockerfile:1
    FROM node:22
    WORKDIR /app

    COPY package.json package-lock.json ./

    RUN --mount=type=cache,target=/root/.npm \
        npm ci

Cache mounts let package managers reuse downloaded data across builds without placing the cache directory into the final image layer. Subsequent builds can be faster because packages already exist in the cache mount.

Cache mounts have separate storage from the instruction cache. Do not assume `--no-cache` deletes all contents of every cache mount. It controls reusing instruction caches; cache mounts can still retain accumulated data and be reused according to builder configuration.

If you need to test with an empty cache mount, you can use a new cache ID or prune the cache using the appropriate builder management mechanism. Consider the impact since cache mounts may be shared across multiple builds and builders.

Example using a separate ID:

    RUN --mount=type=cache,id=npm-cache-v2,target=/root/.npm \
        npm ci

Changing the ID creates a different cache mount area per BuildKit's mechanism, though you should not continually change IDs in routine builds because it defeats cache reuse.

### Remote Build Cache

BuildKit can import or export cache from an external backend, such as a registry:

    docker buildx build \
      --cache-from type=registry,ref=registry.example.com/team/app:buildcache \
      --cache-to type=registry,ref=registry.example.com/team/app:buildcache,mode=max \
      -t registry.example.com/team/app:1.0 .

Remote caching is useful in CI when fresh runners lack a local cache. However, remote cache is still instruction cache; it does not replace pulling new base images.

When diagnosing, check local cache, remote cache, and cache mounts. Seeing a new image pulled does not mean every build step reran; disabling instruction cache does not mean all auxiliary cache data was cleared.

## Mutable Tags vs. Immutable Digests

### Tag

A reference such as:

    FROM alpine:3.20

uses a tag to identify the image. The registry can update this tag to point to a new digest. Thus, tags are convenient for receiving patches without editing the Dockerfile, though build results can differ at two points in time.

`--pull` helps the builder try fetching the tag's current version from the registry. If the tag content did not change or the registry does not offer a new version, the result can still match the previous run.

### Digest

You can pin an image by digest:

    FROM alpine:3.20@sha256:<digest>

A digest identifies specific content. When using a digest, the builder is instructed to use the exact image content identified, rather than automatically switching to new content when a tag is updated.

`--pull` can still help the builder fetch the specified digest content if it is not yet in the local store, but a digest will not automatically change to a newer version. To update a pinned base image, you must deliberately change the digest after reviewing and approving the new version.

### Freshness and Reproducibility

There is a trade-off between receiving new updates and guaranteeing identical inputs across every build:

- Use a mutable tag with `--pull` to actively receive updates from the registry.
- Use a digest to lock the exact base image for reproducible builds.
- Periodically update digests after verifying patches, rather than changing them arbitrarily.
- Lock dependencies using lockfiles and explicit versions.
- Record input and output digests for artifact traceability.

No single build option alone guarantees the entire build chain is reproducible. Outcomes also depend on external dependencies, timestamps, architecture, build arguments, secrets, networking, and builder tools.

## Combining Options by Goal

### Only Want to Refresh the Base Image

    docker build --pull -t app:latest .

Use when the Dockerfile references a base image by a tag that may be updated and the goal is to check for a newer version. Build cache for steps can still be used if inputs do not change.

### Only Want to Rerun Build Steps

    docker build --no-cache -t app:debug .

Use when you need to verify that instructions execute again. The base image may still come from content already in the local store unless pulling is requested.

### Want to Refresh Base and Bypass Instruction Cache

    docker build --pull --no-cache -t app:refresh .

This is the right choice when you want to try fetching a new base image and force build steps to rerun. It still does not guarantee that every cache mount or external dependency source is empty or immutable.

### Only Invalidate Cache for One Stage

Buildx supports `--no-cache-filter` to invalidate cache for a specified stage:

    docker buildx build \
      --no-cache-filter build \
      -t app:debug .

This is useful when you want to rebuild the `build` stage while keeping cache for another stage if cache keys and dependencies permit. The stage name is the alias declared via `AS` in `FROM`. Check your Buildx and builder version to confirm the option is supported.

### Using Intentional Cache Busting

You can add a build argument to change a cache key:

    ARG CACHE_BUST=0
    RUN echo "cache key:" "$CACHE_BUST" \
        && ./scripts/build-dependencies.sh

Build with a new value:

    docker build --build-arg CACHE_BUST=20261201 -t app:debug .

Changing `ARG` can invalidate the cache for steps depending on that value. This is an intentional technique for certain workflows, though you should avoid adding random variables to every build because it breaks caching effectiveness.

Build arguments are not a secret management mechanism. Do not pass tokens or passwords via `ARG` to avoid exposing them in metadata or build history; use BuildKit secret mounts for sensitive data.

## Workflow for Safely Updating Base Images

A controlled CI workflow can include:

1. **Identify base images:** list every `FROM` in the Dockerfile, including auxiliary stages and images used in `COPY --from`.
2. **Verify sources:** confirm the registry, tag or digest, trust policy, and release source.
3. **Refresh intentionally:** use `--pull` or update pinned digests.
4. **Rebuild needed parts:** decide whether to use normal caching, `--no-cache`, or `--no-cache-filter` based on test goals.
5. **Verify dependencies:** use lockfiles, fixed versions, and repositories with clear update policies.
6. **Run tests:** unit/integration tests, smoke tests, and runtime compatibility checks.
7. **Scan the image:** check vulnerabilities and image metadata per organizational policy.
8. **Record results:** store base digests, output image digests, builder version, and build parameters.
9. **Release:** only push and deploy tested artifacts.

Refreshing a base image can bring OS and base library updates into the image, but it can also alter runtime behavior. Run tests after updating, especially for applications relying on native libraries or specific runtime versions.

## Dockerfile Example and Build Scenarios

### Illustrative Dockerfile

    # syntax=docker/dockerfile:1
    FROM node:22-alpine AS deps
    WORKDIR /app
    COPY package.json package-lock.json ./
    RUN --mount=type=cache,target=/root/.npm \
        npm ci

    FROM node:22-alpine AS build
    WORKDIR /app
    COPY --from=deps /app/node_modules ./node_modules
    COPY . .
    RUN npm run build

    FROM node:22-alpine AS runtime
    WORKDIR /app
    ENV NODE_ENV=production
    COPY --from=build /app/dist ./dist
    COPY --from=deps /app/node_modules ./node_modules
    CMD ["node", "dist/server.js"]

The Dockerfile has three stages. Each `FROM` references a base image. When using `--pull`, the builder tries to refresh the referenced images. When a new base image changes a stage's inputs, caches depending on that stage may no longer match.

`--no-cache` forces build instructions to re-execute, but the `/root/.npm` cache mount may still hold previously downloaded packages. If `package-lock.json` locks dependencies, `npm ci` installs the exact dependencies from the lockfile; the cache mount mainly speeds up downloads and should not determine dependency versions.

### Routine Builds

    docker buildx build \
      -t registry.example.com/team/app:dev \
      .

Prioritizes caching for a fast developer loop. The builder only reruns steps whose cache keys changed.

### Checking a New Base Image

    docker buildx build \
      --pull \
      -t registry.example.com/team/app:base-refresh \
      .

Used when you want to test a base image update while preserving cache reuse for unaffected steps.

### Clean Build for Diagnosis

    docker buildx build \
      --no-cache \
      -t registry.example.com/team/app:clean-build \
      .

Used when you need to rerun instructions and check for issues related to build caching. Base images still need to be refreshed separately if the goal includes updating the base.

### Refreshing Base and Clean Build

    docker buildx build \
      --pull \
      --no-cache \
      -t registry.example.com/team/app:refresh-verify \
      .

Used for an intentional verification pass. The build takes longer and downloads more data; it is not necessarily needed for every developer build.

## Diagnosing Confusing Cases

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Used `--pull` but package install `RUN` did not rerun | Base digest did not change or `RUN` step still had valid cache | Check base digest and cache logs; use `--no-cache` if rerun is needed |
| Used `--no-cache` but base image is still old | Pull was not requested and local base was reused | Add `--pull` or explicitly pull the base image |
| Rebuilt yet dependencies stayed the same | Lockfile pins versions; cache mount still has data; repository has no newer version | Check lockfile, cache mount, and package manager command |
| `--pull` did not change the result | Tag was not updated, digest did not change, or Dockerfile pins a digest | Check registry manifest and digest |
| `--no-cache` makes builds much slower | Every instruction must re-execute and re-download/reinstall dependencies | Use only when needed; optimize Dockerfile and cache mounts |
| CI uses cache from another runner | Remote cache was imported | Check `--cache-from`/`--cache-to` and builder logs |
| Built a new base yet the final stage did not change | Final stage uses a different `FROM` or copies artifacts from a stage independent of the updated base | Inspect all `FROM` instructions and inter-stage dependencies |

When reading BuildKit logs, distinguish steps marked `CACHED` from steps that actually executed. However, cache logs only reflect instruction cache; they do not automatically indicate whether contents inside a cache mount are fresh.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `--pull` is equivalent to `--no-cache` | `--pull` refreshes referenced images; `--no-cache` bypasses instruction cache |
| `--no-cache` always pulls a new base image | No; `--pull` is needed if you want to try updating the base |
| `--pull` always reruns every `RUN` | No; steps can still use cache if inputs and cache keys match |
| `--no-cache` deletes all caches on the machine | No; it does not equate to pruning the entire builder cache or cache mounts |
| `--pull` updates application packages | It only updates referenced images; dependencies must be handled by package manager commands and lockfiles |
| Using the `latest` tag makes builds reproducible | Tags can change; digests identify exact content |
| Uncached builds are always safer | They can increase build time, network load, and dependency drift if versions are not locked |
| Combining `--pull` and `--no-cache` guarantees all data is fresh | Cache mounts, lockfiles, repositories, secrets, and external sources still have their own rules |

## Key Takeaways

`--pull` and `--no-cache` control two different layers of state. `--pull` tells the builder to try fetching newer images for references such as `FROM`; it does not automatically force every instruction to rerun. `--no-cache` disables reusing instruction cache; it does not automatically ensure base images are freshly pulled.

When you need both a new base image and re-execution of build steps, combine them:

    docker build --pull --no-cache -t app:refresh .

Even then, you still need to control dependencies with lockfiles, pinned versions, and trusted package sources. BuildKit cache mounts have their own lifecycle; do not assume `--no-cache` clears cache mount contents. Use tags when tracking updates, use digests when locking content, and update digests through a controlled verification workflow to balance freshness with reproducibility.
