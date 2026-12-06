# Using Cache Mounts for Package Managers or Compilers

In the **Image Build, Cache Optimization, and Multi-Stage Build Organization** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images as well as managing networking, storage, resources, security, and the deployment lifecycle. During image builds, package managers and compilers frequently download dependencies or generate intermediate artifacts. If this data must be re-downloaded on every build, build times can grow significantly.

BuildKit provides **cache mounts** via `RUN --mount=type=cache`. A cache mount lets a build step reuse data such as package downloads, dependency repositories, compiler caches, or object files across multiple runs. Cached data is stored on the builder and does not become part of the image layer simply because it was written into that mount. As a result, a `RUN` step can still rerun when source code changes without necessarily re-downloading all dependencies.

## 1. Distinguishing Layer Cache from Cache Mounts

Docker builds involve multiple caching mechanisms with different purposes. Two mechanisms often confused are **layer/build cache** and **cache mounts**.

- **Layer cache** lets the builder skip a build step if the instruction and relevant inputs have not changed. For example, if `package-lock.json` is unchanged, the builder can reuse the result of `RUN npm ci`.
- **Cache mount** provides a reusable cache directory when a `RUN` step actually has to execute again. For example, when source code changes, the build step reruns, yet npm can still use already-downloaded packages from the cache.

```mermaid
flowchart TD
    A[Dockerfile and build context] --> B{Did RUN step inputs change?}
    B -->|No| C[Layer cache hit: skip RUN]
    B -->|Yes| D[Rerun RUN]
    D --> E[Cache mount attached at target]
    E --> F[Package manager reads prior cache]
    F --> G[Download or compile only missing parts]
    G --> H[Image layer records outputs outside cache mount]
```

For instance, if a Dockerfile copies all source code before installing dependencies, a small source edit can cause the dependency installation step to lose layer cache. Ordering `COPY` of dependency manifests first preserves layer cache when manifests do not change. Cache mounts complement this by reusing downloaded packages when the install step still has to run.

| Criterion | Layer Cache | Cache Mount |
| --- | --- | --- |
| How it works | Reuses the result of a build step | Retains data in a cache directory for build steps to reuse |
| When used | When the builder determines the step can be cached | When `RUN` executes and the cache mount is attached |
| Where data is stored | Builder's build cache | Cache storage managed by BuildKit |
| Included in the image? | Cached step result can be an image layer | Contents written inside the cache mount are not committed as part of that layer |
| Example | Skipping `npm ci` when lockfile and inputs are unchanged | Reusing package tarballs when `npm ci` must rerun |

The two mechanisms complement each other. A good Dockerfile optimizes layer cache ordering and uses cache mounts for regenerable intermediate data.

## 2. Syntax of `RUN --mount=type=cache`

A cache mount is declared directly on a `RUN` instruction:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install -r requirements.txt
```

Common attributes:

| Attribute | Meaning |
| --- | --- |
| `type=cache` | Selects a cache mount managed by BuildKit |
| `target` | Path inside the `RUN` execution environment where the cache is mounted |
| `id` | Cache identifier; if omitted, defaults based on `target` |
| `sharing` | Controls how concurrent builds share the cache: `shared`, `private`, or `locked` |
| `uid`, `gid` | UID and GID owning the cache directory when created |
| `mode` | File permissions of the cache directory when created |

Example specifying `id` and sharing mode:

```dockerfile
RUN --mount=type=cache,id=pip-wheel-cache,target=/root/.cache/pip,sharing=locked \
    python -m pip install -r requirements.txt
```

`target` must match the path the tool actually uses. If you mount cache at `/root/.cache/pip` while pip is configured to use a different cache directory, the cache mount will not deliver the intended effect. You can configure the tool via environment variables or CLI flags so both paths align.

### Choosing a Cache `id`

`id` lets you isolate caches by project, tool, version, or architecture. Example:

```dockerfile
RUN --mount=type=cache,id=orders-api-npm,target=/root/.npm \
    npm ci
```

A shared cache can save disk space if builds are genuinely compatible. However, separating caches by toolchain or platform avoids conflicts across compiler versions, cache formats, or CPU architectures. When designing IDs, choose clear conventions and avoid creating excessive redundant caches.

### Choosing `sharing`

BuildKit supports three main sharing modes:

- `shared`: multiple builds can use the same cache concurrently. This is the default.
- `private`: when concurrent builds occur, each build can receive a separate cache instead of writing into one currently in use.
- `locked`: other builds must wait until the cache is released. Useful for tools that are unsafe when multiple processes access one cache simultaneously.

For example, APT caches commonly use `sharing=locked` because APT package database and cache operations must avoid concurrent updates. For npm or pip, the suitable sharing mode depends on tool behavior and how the builder schedules concurrent builds.

### Cache Ownership

Cache mounts are created with default permissions suited for root in many examples. If a `RUN` step runs as a non-privileged user, specify `uid`, `gid`, and `mode` so that user can read and write the cache:

```dockerfile
RUN --mount=type=cache,target=/home/app/.cache/pip,uid=10001,gid=10001,mode=0755 \
    python -m pip install -r requirements.txt
```

Path and permissions must match the actual user of the build step. Do not switch the entire build back to root solely to work around a cache directory permission mismatch.

## 3. Cache Mounts Are Not Image Output Data

A cache mount exists only during the execution of the `RUN` step and is managed by BuildKit outside standard filesystem layers. Files written into a cache mount do not automatically appear in the final image.

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

COPY . .
RUN npm run build
```

In this example, downloaded packages stay in the `/root/.npm` cache. `node_modules` is created by `npm ci` at the normal path `/app/node_modules`, outside the cache mount, and becomes part of the layer's contents. If you place a cache mount directly on `/app/node_modules`, `node_modules` contents would live only in the builder cache and be absent from the final image unless the build copies artifacts out to a regular path before the `RUN` step finishes.

Important rule: **a cache only accelerates builds; it must never be the sole location storing data required for the image to run**. If the builder clears the cache, the build must still be able to reconstruct dependencies or artifacts from declared sources.

## 4. Using Cache Mounts for APT

APT stores downloaded package archives and package list metadata. In an Ubuntu or Debian image, you can mount APT's cache directories:

```dockerfile
# syntax=docker/dockerfile:1
FROM ubuntu:24.04

RUN rm -f /etc/apt/apt.conf.d/docker-clean

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates curl git
```

In this example:

- `/var/cache/apt` holds downloaded package archives.
- `/var/lib/apt/lists` holds package metadata fetched from repositories.
- `sharing=locked` prevents multiple builds from updating APT data on the same cache simultaneously.
- Removing `docker-clean` prevents APT from automatically deleting downloaded package archive caches after installation.

With cache mounts, deleting `/var/lib/apt/lists/*` inside the `RUN` step should be reconsidered based on intent. If that directory is a cache mount, deleting it wipes cached data and reduces metadata reuse in future builds. When using the APT cache mount pattern, you can omit deleting the lists in the same command so the cache preserves metadata; this data stays in the builder cache rather than entering the image layer. If not using a cache mount for lists, deleting them after installation remains useful for shrinking image size.

Do not arbitrarily cache all of `/var/lib/dpkg` or package database state as a shortcut. APT must maintain consistency between the package database, metadata, and package archives. Mount only the cache directories supported by the package manager.

## 5. Using Cache Mounts for npm

npm stores package tarballs and metadata in a cache directory. In Node.js images running as root, the default cache is typically `/root/.npm`.

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,id=orders-api-npm,target=/root/.npm \
    npm ci

COPY . .
RUN npm run build
```

`npm ci` installs dependencies according to the lockfile and is suited for automated builds. The cache mount retains downloaded packages to reduce network traffic on subsequent builds. When `package-lock.json` is unchanged, layer caching can skip `npm ci` altogether; when source changes force the step to rerun, the npm cache can still be leveraged.

If building as a non-root user, the npm cache may reside in another home directory. Check the actual path using `npm config get cache` and mount the exact location. Do not mount the root cache into a non-root user's cache directory if ownership does not match.

## 6. Using Cache Mounts for pip

pip can store wheels and package downloads in a cache directory. You can configure an explicit path to simplify mounting:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim AS build
WORKDIR /app

COPY requirements.txt ./
RUN --mount=type=cache,id=orders-api-pip,target=/root/.cache/pip \
    python -m pip install --prefix=/install -r requirements.txt

COPY . .
```

In this example, the pip cache resides at `/root/.cache/pip`, while installed packages are written to `/install`. The cache mount does not hold the final installed output because `/install` lies outside the mount. In a multi-stage build, `/install` can be copied into the runtime stage:

```dockerfile
FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=build /install/ /usr/local/
COPY --from=build /app/ /app/
CMD ["python", "app.py"]
```

Installation paths must match how packages are installed and the runtime Python version. If native extensions need compiling, the build stage must have the required compiler and headers; the runtime stage needs only the corresponding runtime libraries.

## 7. Using Cache Mounts for Maven and Gradle

### Maven

Maven stores dependencies in a local repository, usually `~/.m2/repository`. You can mount the `.m2` directory:

```dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml ./
RUN --mount=type=cache,id=orders-api-maven,target=/root/.m2 \
    mvn -B -DskipTests dependency:go-offline

COPY src/ ./src/
RUN --mount=type=cache,id=orders-api-maven,target=/root/.m2 \
    mvn -B package -DskipTests
```

The cache mount keeps downloaded Maven dependencies. When source changes, Maven can reuse the local repository cache instead of re-downloading all dependencies. `dependency:go-offline` attempts to pre-download dependencies and plugins, though not all conditional plugins or profiles are guaranteed to be resolved upfront; the final build step still handles any missing dependencies.

### Gradle

Gradle stores dependencies, wrapper distributions, and build data in the Gradle user home, defaulting to `~/.gradle`. You can mount the cache there:

```dockerfile
# syntax=docker/dockerfile:1
FROM gradle:8.10-jdk21 AS build
WORKDIR /home/gradle/project

COPY --chown=gradle:gradle gradlew settings.gradle build.gradle ./
COPY --chown=gradle:gradle gradle/ ./gradle/

RUN --mount=type=cache,id=orders-api-gradle,target=/home/gradle/.gradle,uid=1000,gid=1000 \
    ./gradlew --no-daemon dependencies

COPY --chown=gradle:gradle src/ ./src/
RUN --mount=type=cache,id=orders-api-gradle,target=/home/gradle/.gradle,uid=1000,gid=1000 \
    ./gradlew --no-daemon build
```

This example assumes the `gradle` user in the image has UID/GID 1000 and the project uses the listed config files. Adjust for your actual base image and project layout. Do not put the sole required output directory inside a cache mount; artifacts copied to the runtime stage must be written to paths outside the cache mount, such as `build/libs` in the workspace.

## 8. Using Cache Mounts for Go

Go typically uses two main cache areas:

- Module cache, usually defaulting to `/go/pkg/mod` in official Go images.
- Build cache, stored in `GOCACHE`, usually under the user's cache directory.

Both areas can be mounted separately:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.23 AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN --mount=type=cache,id=orders-api-go-mod,target=/go/pkg/mod \
    go mod download

COPY . .
RUN --mount=type=cache,id=orders-api-go-mod,target=/go/pkg/mod \
    --mount=type=cache,id=orders-api-go-build,target=/root/.cache/go-build \
    mkdir -p /out \
    && CGO_ENABLED=0 go build -o /out/orders-api ./cmd/orders-api
```

In this example, `/out/orders-api` is output outside the cache mounts so it can be used in a later stage. `go mod download` uses the module cache; `go build` uses both the module cache and build cache. When source changes, Go can recompile affected packages and reuse still-valid build results.

If the build requires CGO, the C toolchain and system libraries must match the target. Object caching does not substitute for providing the required compiler or system dependencies.

## 9. Using Cache Mounts for Rust and Compiler Caches

### Cargo

Cargo typically stores its registry index, package archives, and git checkouts under Cargo home; the `target` directory holds build artifacts. You can cache these separately:

```dockerfile
# syntax=docker/dockerfile:1
FROM rust:1.82 AS build
WORKDIR /app

COPY Cargo.toml Cargo.lock ./
RUN --mount=type=cache,id=orders-api-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=orders-api-cargo-git,target=/usr/local/cargo/git \
    cargo fetch

COPY src/ ./src/
RUN --mount=type=cache,id=orders-api-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=orders-api-cargo-git,target=/usr/local/cargo/git \
    --mount=type=cache,id=orders-api-cargo-target,target=/app/target \
    cargo build --release
```

In this example, `target` is a cache for intermediate Cargo artifacts; consequently, the compiled executable in `/app/target/release` resides inside the cache mount. If you need to bring the binary into the final image, copy it out to a non-cache-mount path in the same `RUN` step, or use a build strategy where artifacts are saved in the stage filesystem.

Adjusted example saving the binary to `/out`:

```dockerfile
RUN --mount=type=cache,id=orders-api-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=orders-api-cargo-git,target=/usr/local/cargo/git \
    --mount=type=cache,id=orders-api-cargo-target,target=/app/target \
    cargo build --release \
    && mkdir -p /out \
    && cp /app/target/release/orders-api /out/orders-api
```

`/out/orders-api` sits outside the cache mount and is saved in the build stage's layer, so the runtime stage can run `COPY --from=build /out/orders-api /usr/local/bin/orders-api`. Executable name and source directory must match the project.

### ccache for C/C++

A compiler cache like `ccache` saves compilation results for reuse when source and compiler flags match. Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM ubuntu:24.04 AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake ccache

WORKDIR /src
COPY . .

ENV CCACHE_DIR=/root/.cache/ccache
RUN --mount=type=cache,id=orders-api-ccache,target=/root/.cache/ccache \
    cmake -S . -B build -DCMAKE_C_COMPILER_LAUNCHER=ccache \
          -DCMAKE_CXX_COMPILER_LAUNCHER=ccache \
    && cmake --build build --parallel
```

The example assumes the project uses CMake and compatible compiler launcher settings. `ccache` reuses object files only when compiler, flags, headers, and related inputs match according to its checks. If you change compilers or toolchains, separate cache IDs to avoid sharing incompatible data.

## 10. Choosing Cache Targets by Package Manager

Before adding a cache mount, determine where the tool stores its cache and what data that cache holds. You can run the tool's config commands or inspect environment variables to verify.

| Tool | Common Cache Directories | Reusable Contents |
| --- | --- | --- |
| APT | `/var/cache/apt`, `/var/lib/apt/lists` | Package archives and repository metadata |
| npm | `~/.npm` | Package tarballs and metadata |
| pip | `~/.cache/pip` | HTTP responses and wheel/package caches |
| Maven | `~/.m2/repository` | Downloaded dependencies and plugins |
| Gradle | `~/.gradle` | Dependencies, wrapper, and Gradle build cache |
| Go | `/go/pkg/mod`, `GOCACHE` | Module downloads and build results |
| Cargo | `~/.cargo/registry`, `~/.cargo/git`, `CARGO_TARGET_DIR` | Registry, Git dependencies, and build artifacts |
| ccache | Value of `CCACHE_DIR` | Reusable compilation outputs |

Default paths depend on the user, base image, and tool configuration. Verify inside the exact build stage, especially when using `USER` or base images that alter the home directory.

## 11. Organizing Caches in Multi-Stage Builds

Cache mounts are usually used in the build stage, where compilers and package managers live. The runtime stage receives only runnable artifacts and should not receive package download caches or compiler caches.

```mermaid
flowchart TD
    A[Build stage] --> B[Package manager / compiler]
    C[BuildKit cache mount] <--> B
    B --> D[Artifact in stage filesystem]
    D --> E[COPY --from=build]
    E --> F[Lean runtime stage]
```

Node.js example:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,id=webapp-npm,target=/root/.npm \
    npm ci

COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
```

The npm cache is used only inside the `build` stage. The `runtime` stage receives the built `dist` folder without any package manager cache. This shrinks the final image and reduces unneeded components in the runtime environment.

When testing caches, remember cache mounts are managed by the builder. Switching builders, running on a different CI machine, or pruning build caches can leave cache mounts empty. The image must still build cleanly when the cache is empty.

## 12. Caching, Correctness, and Building with an Empty Cache

Cache mounts are acceleration data that can be evicted or garbage-collected. BuildKit may reclaim cache space when needed; operators can also prune caches. Therefore:

- Never store unique source code, mandatory configuration files, or final artifacts solely inside a cache mount.
- Do not assume caches persist across machines or builders.
- Package managers and compilers must be able to fetch or regenerate data when the cache is empty.
- Do not use caches to replace lockfiles, version pinning, or dependency declarations.
- Test builds on a fresh builder or after pruning cache to confirm independence.

Layer cache and cache mounts also behave differently with `--no-cache`. That option instructs the builder not to reuse layer cache results for the build; cache mounts are separate storage and may still hold accumulated data from earlier runs. Do not rely on `--no-cache` as a way to wipe every cache mount. When you need to test a cold cache, use a fresh builder/cache or prune the cache appropriately and re-verify.

### Cache Mounts and Parallel Builds

If multiple builds write to the same cache concurrently, choose `sharing` based on the tool's concurrency safety. `shared` allows concurrent access; `locked` serializes access; `private` isolates caches for competing builds. Unsafe concurrent writes can corrupt a cache or break builds. Consult the package manager's documentation and test at your actual concurrency level.

### Architecture- and Toolchain-Dependent Caches

Some caches hold binaries, object files, or compilation outputs tied to CPU architecture, OS, compiler version, or flags. Sharing a cache between `linux/amd64` and `linux/arm64`, or between incompatible toolchains, can cause errors or reuse invalid outputs. Use distinct `id` values per platform/toolchain when needed, such as `ccache-linux-amd64-gcc14` and `ccache-linux-arm64-gcc14`.

## 13. Cache Security and Credentials

Caches can contain internal packages, source artifacts, repository metadata, or proprietary organizational data. Users with access to the builder may be able to read cached data. Apply access controls and cache isolation appropriate for the environment.

Do not write tokens, registry passwords, or private credentials into cache mounts or the Dockerfile. When a build needs to fetch packages from a private registry, use BuildKit secret or SSH mounts to supply temporary authentication:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=repo_token \
    --mount=type=cache,target=/root/.cache/pip \
    REPO_TOKEN="$(cat /run/secrets/repo_token)" \
    python -m pip install -r requirements-private.txt
```

Adjust the example command so the package manager actually receives the token via the repository's authentication mechanism. Avoid printing tokens to logs, embedding them in URLs, or writing them to files outside the secret mount. Secret mounts do not automatically protect private packages downloaded into a cache; restrict cache access if those packages are sensitive.

## 14. Observing and Diagnosing Cache Mounts

BuildKit can display execution steps and cache status through detailed progress logs:

```bash
docker buildx build --progress=plain --load -t cache-lab:dev .
```

With a supporting builder, you can inspect cache disk usage:

```bash
docker buildx du
docker buildx inspect --bootstrap
```

Common symptoms and investigation paths:

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Build still re-downloads all dependencies | Wrong `target` mounted or package manager uses a different cache path | Check tool cache configuration and the `target` path |
| Cache unused after switching user | Cache sits in a different home directory or lacks permissions | Check `HOME`, `uid`, `gid`, `mode`, and the `RUN` step's user |
| Parallel builds intermittently fail | Tool is unsafe when multiple builds write the cache concurrently | Try `sharing=locked` or separate `id` values |
| Builds on another CI runner lack cache | Cache belongs to another builder or is unshared | Expect a cold cache, use an appropriate builder/cache, or use a separate cache export mechanism |
| Final image unexpectedly contains cache | Mount `target` placed incorrectly or cache copied to regular filesystem | Inspect `target`, `COPY`, and build/output commands |
| Build fails after pruning cache | Workflow treats cached data as mandatory input | Fix the build so cache can be regenerated from declared dependencies |

To verify whether caching truly helps, run the same build twice and compare logs, dependency download durations, or transferred data volume. The first run populates the cache; the second can reuse it. Try editing source without changing the lockfile to observe how layer caching and cache mounts operate differently.

## 15. Controlled Cache Cleanup

Cache mounts are not application data that requires backup. When a builder runs low on disk space, inspect usage and prune build cache per policy:

```bash
docker buildx du
docker buildx prune
```

`docker buildx prune` can remove cache data belonging to the current builder, including data useful to other projects. Check scope, confirm the selected builder, and consider impact before running in shared environments. After pruning, builds must still be able to re-download dependencies or rebuild compiler caches.

Do not use cache mounts to store uploads, databases, deliverable artifacts, or unique application data. Such data belongs in appropriate image layers, artifact stores, volumes, or dedicated storage systems aligned with their lifecycle.

## 16. Cache Mount Design Checklist

| Question | What to Confirm |
| --- | --- |
| Where does the tool store its cache? | Identify the exact directory via package manager/compiler config or commands |
| Is the cache a required output? | If needed in the image, write artifacts outside the mount |
| Is layer caching already optimized? | Copy manifests/lockfiles before source where appropriate |
| Is a separate `id` needed? | Separate projects, architectures, or toolchains when data is incompatible |
| Do builds run concurrently? | Choose `shared`, `private`, or `locked` based on tool behavior |
| Does the user have cache access? | Verify `HOME`, `uid`, `gid`, and `mode` |
| Could the cache hold sensitive data? | Restrict access and use secret mounts for credentials |
| Does the build work when cache is empty? | Test on a fresh builder or after pruning cache |
| Does caching bloat the image? | Inspect mount targets and artifacts copied to the final stage |

## Common Misconceptions

**"Cache mounts and layer cache are the same."** Layer cache can skip an entire `RUN` step; cache mounts provide reusable data when the `RUN` step actually runs.

**"Files written to a cache mount end up in the image."** Contents written inside a cache mount are managed separately by BuildKit and do not become part of regular layer contents. Artifacts needed at runtime must be written to paths outside the mount.

**"Cache mounts always persist."** Builders can garbage-collect caches, CI machines may switch builders, and caches can be pruned. Builds must succeed when the cache is empty.

**"Running `--no-cache` wipes cache mounts."** `--no-cache` affects reusing layer cache; cache mounts are separate storage and may still retain data.

**"Every package manager uses the same target."** Each tool has its own cache directory and concurrency rules. Mount the right path and select an appropriate sharing mode.

**"Caches can store secrets since they do not enter the image."** Caches remain on the builder and may be accessible to authorized users or builds. Credentials should be supplied via secret/SSH mounts, and private caches should be protected.

**"With cache mounts, lockfiles are unnecessary."** Caches only speed up builds. Lockfiles and version pinning define which dependencies to install for reproducible builds.

## Conclusion

BuildKit cache mounts allow package managers and compilers to reuse intermediate data across builds. Declare `RUN --mount=type=cache,target=...` at the exact cache directory, choose an appropriate `id` and `sharing` mode, and set permissions matching the user. Cache mounts complement layer caching: layer caching skips build steps when inputs are unchanged, while cache mounts accelerate steps when they must rerun.

Use cache mounts for package downloads, dependency repositories, and compiler caches; write runnable artifacts to the regular filesystem so they can enter the image or runtime stage. Never store unique data or credentials in caches, never assume caches always exist, and always test builds against an empty cache. When structured properly, cache mounts cut download and compilation time while keeping images lean and builds reproducible.
