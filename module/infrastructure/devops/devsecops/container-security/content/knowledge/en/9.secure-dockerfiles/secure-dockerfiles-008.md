# Managing Packages, Caches, and Temporary Data in Layers

> **Chapter:** Secure Dockerfiles  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Focus:** Understanding how OCI/Docker images store filesystem layers, installing and updating packages under control, preventing caches/temp files from bloating images or leaking secrets, and distinguishing in-image data from builder caches and container runtime writes.

## Learning Objectives

After this lesson, learners can:

1. Explain immutable layers, image manifests/configs, filesystem diffs, and whiteouts; understand why deleting a file in a later layer **never erases bytes written in earlier layers**.
2. Write package installation and metadata/cache cleanup within the **same `RUN` instruction** so unneeded data never commits to runtime layers.
3. Apply appropriate cache handling for APT, APK, DNF, pip, npm, Go, Maven/Gradle, and other build tools.
4. Distinguish image layer cache, BuildKit cache mounts, remote build caches, build contexts, writable container layers, volumes, and tmpfs.
5. Use BuildKit `RUN --mount=type=cache` to speed up builds without committing caches to final images; understand risks of cache poisoning, sensitive data, and cache sharing.
6. Manage temporary data: downloads, package archives, compiler outputs, test reports, logs, PID files, sockets, `/tmp`, `/var/tmp`, and runtime caches.
7. Build multi-stage Dockerfiles using controlled package versions/digests while keeping credentials out of `ARG`, `ENV`, build context, layers, and logs.
8. Inspect image history, filesystems, sizes, SBOM/CVEs, and runtime behavior; distinguish a small image from a secure, patchable image.
9. Design CI/CD pipelines with cache isolation, dependency refreshes, vulnerability gates, scoped cleanup, and rebuild/rollback readiness.

## 1. Why Package, Cache, and Temporary File Management Is a Security Concern

Dockerfiles frequently install packages to compile, test, or run applications. Package managers fetch indexes, metadata, archives, and dependencies, often creating caches; compilers/test tools emit object files, logs, and temporary directories. If these artifacts enter the image, they ship inside the registry artifact and roll out across cluster nodes.

Risks extend well beyond large image sizes:

- **Attack surface:** runtime images may retain package managers, shells, compilers, debuggers, and libraries unneeded by the app.
- **CVEs and patch burden:** more packages mean more components requiring advisory tracking and patching.
- **Secret leakage:** tokens, private package credentials, `.env` files, SSH keys, or configs can enter layers, history, build logs, or caches.
- **Internal exposure:** source code, test data, repository metadata, temp files, and CI paths can be packaged accidentally.
- **Availability:** unbounded caches, logs, or temp files can exhaust builder disks, container writable layers, or node storage.
- **Supply-chain integrity:** improperly shared caches can reuse outputs from untrusted builds; mutable mirrors or dependencies break build reproducibility.
- **Operations:** cleaning temp files at the wrong point can delete data needed at runtime, for debugging, or for rollback.

The objective is **keeping only what is needed for the next phase**. Build caches speed compilation; runtime images may need select libraries and CA bundles; apps may need `/tmp`. Place each data type in its proper location, lifecycle, and privilege scope.

### 1.1. Four Questions Before Adding a `RUN` Instruction

1. Which files does this command create, and in which directories?
2. Which files are needed in the current stage, later stages, and at runtime?
3. Which files must stay inside the image vs. living in caches or temporary mounts?
4. If the command fails mid-way, what files/credentials remain in layers, caches, logs, or workspace?

Until these are answered, avoid adding broad package-install or download commands to production Dockerfiles.

## 2. Image Layers: Committed Data Does Not Disappear When Deleted Later

### 2.1. Images Consist of Multiple Filesystem Layers

Container images typically include:

- **Manifest or image index:** references layers and image configuration by digest.
- **Image config:** metadata such as `USER`, `ENV`, `WORKDIR`, `ENTRYPOINT`, `CMD`, labels, and build history.
- **Filesystem layers:** ordered file/directory changes.

During builds, a `RUN` instruction typically creates a new layer. Subsequent instructions do not mutate earlier layers; they append diffs on top. At runtime, the container runtime presents read-only layers plus a writable layer via its storage driver/snapshotter.

```mermaid
flowchart TD
  A["Layer 1: base OS"]
  B["Layer 2: package indexes + archives"]
  C["Layer 3: install application"]
  D["Layer 4: delete indexes/archives"]
  E["Merged image filesystem view"]
  A --> B --> C --> D --> E
  B -. "Old bytes remain in layer" .-> E
```

This diagram simplifies layer unioning. Storage formats represent deletions via **whiteouts** or equivalent metadata; deleted files vanish from the merged filesystem view, yet bytes inside earlier layers remain in the image.

### 2.2. Bad Example: Installing and Deleting in Separate `RUN`s

```dockerfile
# DO NOT USE:
FROM debian:bookworm

RUN apt-get update
RUN apt-get install -y --no-install-recommends curl
RUN rm -rf /var/lib/apt/lists/*

CMD ["curl", "--version"]
```

Problems:

- The first layer retains package lists.
- The second layer holds installed packages plus potentially cached archives.
- The final layer marks package lists deleted in the merged view, yet earlier layer bytes remain inside the image.
- Docker caches per instruction; editing the last line does not rebuild earlier layers or refresh package metadata.

If `curl` is genuinely needed at runtime, keep it. If used only to download build artifacts, keep it in a builder stage and exclude it from final.

### 2.3. Proper Way: Install and Clean Up in the Same `RUN`

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       libsqlite3-0 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /var/cache/apt/archives/*.deb
```

In this example:

- `apt-get update` refreshes package indexes right before installing.
- `apt-get install` installs explicitly listed runtime packages.
- `--no-install-recommends` avoids pulling unneeded recommended packages.
- Package lists and downloaded `.deb` archives are removed **inside the same `RUN`**, before committing the layer.

Do not delete `/var/lib/dpkg`, package databases, or files tracking package state. Never delete libraries purely because filenames look large; understand app and OS dependencies.

### 2.4. Why `apt-get update` and `apt-get install` Belong in One `RUN`

Anti-pattern:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y curl
```

If `apt-get update` hits cache, later builds reuse stale package indexes while installing packages against outdated metadata. Chaining both:

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
```

ensures matching instruction/input changes refresh update and install together. Even so, **layer caching can still reuse the entire `RUN`** if BuildKit sees unchanged inputs. Refreshing bases or packages requires deliberate rebuild workflows, digest bumps, refresh policies, or explicit cache invalidation.

### 2.5. Deleting Post-Build Does Not Scrub Layer History

| Action | Final Filesystem View | Bytes in Earlier Layers |
|---|---|---|
| Create `/tmp/token`, delete in another `RUN` | Path disappears | May persist in earlier layer |
| Install packages, delete cache in another `RUN` | Cache hidden/removed | Old archives/indexes may persist |
| Install and clean in the same `RUN` | Cleaned items omitted from committed layer | Not stored in that layer (aside from other files/copies) |
| Use `RUN --mount=type=tmpfs` | Temp mount never committed to layer | Mount data ends with the instruction |
| Use `RUN --mount=type=cache` | Cache omitted from normal output layer | Cache persists on builder backend and needs separate management |
| Multi-stage, copy only artifacts | Final omits builder filesystem beyond copied files | Builder/cache may still be stored separately |

**Conclusion:** To shrink image bytes and waste, design cleanly at the instruction/stage generating data. Deleting in a later layer never substitutes for keeping unneeded files out of earlier layers.

## 3. Distinguishing Caches and Data Types

Not everything called “cache” lives inside the image. Classify before deciding how to clean.

| Type | Example | Where It Lives | Released in Final Image? |
|---|---|---|---|
| Image layer | Packages, app, configs | OCI image layers | Yes, if part of final stage |
| Layer/build cache | Cached `RUN`, `COPY` outputs | Builder storage or remote cache backend | Not necessarily; cache may reference intermediate layers |
| BuildKit cache mount | `/root/.cache/go-build`, npm/pip cache | Builder-managed cache mount | Not committed as normal layer output |
| Build context | Source, Dockerfile, files sent to builder | Workspace/builder context | Only what gets copied/created; context still needs protection |
| Writable container layer | Files written by running app | Container runtime storage | Does not alter base image; lost when container is removed |
| Named volume/PVC | DB data, persistent uploads | Volume/storage backend | Not an image layer |
| `tmpfs` | Temp files in RAM | Memory mount/namespace | Not in image layer; scoped to mount/container lifecycle |
| Log backend | stdout/stderr, log driver | Runtime/platform logging | Not an image layer by default |
| Registry cache | Remote BuildKit cache manifests/layers | Registry/object store | Can hold intermediate build results; requires access controls |

### 3.1. Layer Cache vs. Cache Mount

**Layer cache** stores instruction outputs for builder reuse. For instance, `RUN npm ci` produces a layer containing `node_modules`; with identical inputs, the builder reuses that layer.

**Cache mount** attaches a builder-managed directory during one instruction. Example:

```dockerfile
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/server ./cmd/server
```

The Go compiler cache stays outside normal layer outputs. The command still creates `/out/server` inside the stage filesystem, while the cache mount maintains its own lifecycle and pruning on the builder.

### 3.2. Cache Mounts Are Not Secret Storage

Cache mounts outlive single builds and are reused across runs. If build steps write tokens, credentials, or private package secrets into cache, anyone authorized to read builder caches can extract them. Never stash secrets in cache mounts to “dodge image layers.”

Use secret mounts for credentials; use cache mounts solely for reproducible, access-controlled, non-sensitive data.

### 3.3. Container Writable Layers Are Not Persistent Storage

When an app writes `/tmp/output`, log files, or caches into the writable container layer:

- Data survives only for that container's lifetime.
- Deleting and recreating containers loses writable-layer data.
- Writable layers grow node disk usage and trigger disk pressure.
- State needed across restarts/reschedules belongs on volumes/PVCs or external storage.

Never store critical business data in the writable container layer expecting automatic backups.

### 3.4. `tmpfs` and Volumes Have Distinct Lifecycles

- `tmpfs` resides in memory, suited to short-lived temp files; data is non-persistent.
- Kubernetes `emptyDir` spans Pod lifetime; disk-backed or memory-backed by configuration.
- External PVCs/volumes can outlive Pods per reclaim policy/storage class.
- Docker named volumes are managed independently from images and container writable layers.

Pick storage matching **ephemeral, Pod-scoped, or persistent** needs; never treat caches as backed-up storage.

## 4. Managing APT, APK, DNF, and OS Package Managers

### 4.1. Debian/Ubuntu: APT

Common runtime package pattern:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       tzdata \
       libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /var/cache/apt/archives/*.deb
```

Explanation:

- Keep `ca-certificates`, `tzdata`, `libpq5` only if genuinely required by the app.
- `--no-install-recommends` trims unneeded suggestions.
- Clean indexes and archives inside the same `RUN`.
- Retain runtime libraries and required package databases.

If building PostgreSQL extensions, compilers and `libpq-dev` stay in the builder; final runtime may need only `libpq5` depending on binary/ABI.

### 4.2. Alpine: APK

On Alpine, use `apk add --no-cache`:

```dockerfile
FROM alpine:3.21

RUN apk add --no-cache \
    ca-certificates \
    tzdata \
    libpq
```

`--no-cache` avoids persisting local APK indexes/caches per `apk add` behavior. `alpine:3.21` is illustrative; choose supported versions, pin digests, and schedule updates.

Never mix build and runtime packages. `build-base`, `gcc`, `musl-dev`, and headers stay in the builder:

```dockerfile
FROM alpine:3.21 AS build
RUN apk add --no-cache build-base openssl-dev
# Compile application...

FROM alpine:3.21 AS runtime
RUN apk add --no-cache ca-certificates libssl3
# Copy executable and required runtime files...
```

Exact package names depend on Alpine release/repository; verify ABI and shared libraries. Never copy a glibc binary onto Alpine/musl expecting `apk add` alone to resolve it.

### 4.3. Fedora/RHEL-Like: DNF

Example pattern:

```dockerfile
FROM fedora:REVIEWED_VERSION

RUN dnf install -y \
      ca-certificates \
      tzdata \
    && dnf clean all \
    && rm -rf /var/cache/dnf
```

`REVIEWED_VERSION` is a placeholder, not a runnable tag. Package names, cache layouts, and cleanup flags vary by distro/version; follow your base image and approved repository documentation.

### 4.4. Preserve Required Package Databases

Never blindly delete:

- `/var/lib/dpkg` or Debian package state files.
- APK databases if runtime or package auditors expect them.
- RPM databases in `/var/lib/rpm`.
- Shared runtime libraries or symlinks needed by the app.

The goal is clearing **downloaded archives, transient indexes, and unneeded caches**, not corrupting distro package databases or filesystems.

### 4.5. Version Pinning and Security Updates

Pinning versions aids reproducibility, yet pinned versions retain CVEs. Never pin and forget.

| Strategy | Benefit | Responsibility |
|---|---|---|
| Pin base digest | Pinpoints exact base artifact | Monitor advisories and bump digests proactively |
| Pin package version | Controls exact package versions in build | Bump pinned versions on patches; never retain vulnerable versions |
| Use distro security repos | Receives backported security fixes | Reconcile distro advisories and package releases |
| Use floating tags | Picks up fresher packages on rebuilds | Non-reproducible unless digests/inputs are recorded |
| Periodic rebuilds | Refreshes dependencies/bases cleanly | Re-test, re-scan, re-sign, and roll out |

**Digest pinning and security updates complement each other.** Pin to know what shipped; refresh to avoid stale vulnerable artifacts.

## 5. Managing Language Package Manager Caches

Language package managers also create caches, metadata, archives, compiled outputs, and sometimes stored credentials. Clean them per tool semantics.

### 5.1. Python and `pip`

A builder installing dependencies into a virtual environment:

```dockerfile
FROM python:3.13-slim-bookworm AS build
WORKDIR /app
COPY requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir \
       --requirement requirements.txt

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY app/ ./app/
ENV PATH="/opt/venv/bin:$PATH"
USER 65532:65532
CMD ["python", "-m", "app.main"]
```

Notes:

- `--no-cache-dir` keeps HTTP/wheel caches out of the stage filesystem.
- Using BuildKit cache mounts for pip stores cache on the builder backend rather than final layers; partition caches by trust domain.
- Copying a virtualenv works safely only when builder/runtime match Python version, ABI, OS/libc, paths, and native libraries.
- `requirements.txt` must lock versions and integrity per policy; pinning without refreshing leaves CVEs unpatched.
- `~/.config/pip/pip.conf` may hold tokens; never copy it to runtime.

Cache mount example:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS build
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install \
      --requirement requirements.txt \
      --target /opt/python-deps
```

Pip's cache stays inside the BuildKit cache mount, while installed packages under `/opt/python-deps` remain stage outputs ready to copy forward. For private indexes, use separate secret mounts for credentials rather than embedding tokens in caches or lockfile URLs.

### 5.2. Node.js and `npm`

Production dependency pattern:

```dockerfile
FROM node:24-bookworm AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM dependencies AS build
COPY . .
RUN npm run build && npm test

FROM node:24-bookworm-slim AS production-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev \
    && npm cache clean --force

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
COPY --from=production-deps /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json ./package.json
USER node
CMD ["node", "dist/server.js"]
```

Structural template; align output paths, users, runtime, and native modules with the real app. Review points:

- `npm ci` installs from lockfiles and fails on manifest/lockfile drift.
- `npm ci --omit=dev` produces production dependencies without dev packages entering runtime.
- `npm cache clean --force` clears caches in the same layer; unnecessary if using cache mounts where caches stay outside layers.
- Dependency lifecycle scripts execute code inside the builder. Never expose signing keys/production tokens to jobs processing untrusted sources.
- Native modules need matching Node ABI, architecture, and libc; compiling on glibc and copying to Alpine/musl fails.
- Never copy `/root/.npm` or credential-bearing `~/.npmrc` into final images.

npm cache mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
```

If private registries require tokens, supply them via secret mounts or approved identities; npm may read auth during execution, yet must never persist configs/tokens into caches or outputs.

### 5.3. Go Module and Compiler Caches

Go maintains two distinct caches:

- Module download cache (e.g., `/go/pkg/mod`): downloaded module sources.
- Build cache (e.g., `/root/.cache/go-build`): compiled object artifacts.

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -o /out/server ./cmd/server
```

Key points:

- `go mod download` and `go build` share reusable module caches.
- `/out/server` is the copied artifact; module/build caches stay out of final images.
- Govern module dependencies via `go.sum`, `go.mod` reviews, source proxies, and checksum databases per policy.
- Build caching does not replace scanning Go module dependencies or tracking Go toolchain CVEs.
- Never let untrusted PRs write to caches reused by trusted releases absent isolation and verification.

### 5.4. Maven and Gradle

Maven typically caches in `~/.m2/repository`; Gradle caches in `~/.gradle/caches`. Both work with BuildKit cache mounts:

```dockerfile
# syntax=docker/dockerfile:1
FROM maven:REVIEWED_TAG AS build
WORKDIR /src
COPY pom.xml .
COPY src/ ./src/
RUN --mount=type=cache,target=/root/.m2/repository \
    mvn -B verify
```

With Gradle:

```dockerfile
# syntax=docker/dockerfile:1
FROM gradle:REVIEWED_TAG AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/ ./src/
RUN --mount=type=cache,target=/home/gradle/.gradle/caches \
    gradle --no-daemon build
```

`REVIEWED_TAG` is a placeholder; do not run verbatim. Pin toolchains/plugins/dependencies per project, audit Gradle/Maven Wrappers and checksums, and prevent untrusted jobs from writing caches consumed by release trust domains.

### 5.5. Rust and Cargo

Cargo typically stores:

- Registry indexes and downloaded crates under `$CARGO_HOME/registry`.
- Git dependencies under `$CARGO_HOME/git`.
- Build outputs under `target/`.

Split caches cleanly:

```dockerfile
# syntax=docker/dockerfile:1
FROM rust:REVIEWED_TAG AS build
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
COPY src/ ./src/
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/usr/local/cargo/git \
    --mount=type=cache,target=/src/target \
    cargo build --release --locked
```

`REVIEWED_TAG` is a placeholder. Cargo caches speed builds, yet Git dependencies require revision pinning and source verification. `target` is build cache; copy only the compiled binary from the proper target triple alongside needed runtime libs. Never copy all of `target` to production when only one executable is required.

### 5.6. General Rules Across Package Managers

| Tool | Common Caches | Typical Handling | Key Caution |
|---|---|---|---|
| APT | `/var/lib/apt/lists`, `/var/cache/apt/archives` | Update/install/clean in same `RUN`; or BuildKit cache mount per docs | Keep dpkg DB; pin and refresh |
| APK | `/var/cache/apk` and indexes | `apk add --no-cache` | Verify Alpine release/packages/ABI |
| DNF | `/var/cache/dnf` | `dnf clean all` | Cache layout varies across distros |
| pip | `~/.cache/pip` | `--no-cache-dir` or cache mount | Lock versions/hashes, native wheels, private index tokens |
| npm | `~/.npm`, `node_modules` | `npm ci`, `--omit=dev`, cache mount/cleanup | Lifecycle scripts, lockfiles, native ABI |
| Go | `/go/pkg/mod`, `~/.cache/go-build` | BuildKit cache mounts | Module integrity, cache isolation |
| Maven | `~/.m2/repository` | Cache mount | Plugin/dependency versions, repository credentials |
| Gradle | `~/.gradle/caches`, `build/` | Cache mount | Wrapper/plugin/dependency verification |
| Cargo | `~/.cargo/registry`, `~/.cargo/git`, `target/` | Cache mounts | `Cargo.lock`, Git revisions, target triple |

No single cleanup command fits every package manager. Consult documentation for your exact tool/version, then inspect both filesystem layers and cache backends separately.

## 6. BuildKit Cache Mounts: Speeding Up Builds Without Baking Caches into Layers

### 6.1. Syntax and Lifecycle

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/my-tool \
    my-tool build --output /out/app
```

BuildKit mounts a cache directory at `target` for the instruction's duration. Cache mount contents do not commit as normal layer filesystem outputs. Outputs written elsewhere in the stage (such as `/out/app`) stay in the layer and can copy to final.

Common attributes:

- `target`: stage path where the cache mounts.
- `id`: cache identifier used to segregate caches by project/tool/trust domain.
- `sharing`: concurrency policy such as `shared`, `private`, or `locked` per builder support.
- `mode`, `uid`, `gid`: permission/ownership options supported by modern Dockerfile frontends.

Consult BuildKit/Dockerfile frontend docs for your exact version; never assume legacy builders support identical flags.

### 6.2. Example Cache Mount for APT

With BuildKit and APT, the standard pattern uses `sharing=locked` because APT coordinates database/cache writes:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl
```

Here, index/archive cache mounts remain on the builder cache backend rather than committing into image layers. You do not necessarily `rm -rf` them inside this instruction because they live on managed mounts; follow BuildKit/APT guidance.

**Note:** `apt-get` may require root in the builder stage to install packages. That does not mean the runtime container must run root. Final stages should use an unprivileged `USER` where apps support it.

### 6.3. Separating Caches with `id`

Example:

```dockerfile
RUN --mount=type=cache,id=team-a-go-mod,target=/go/pkg/mod \
    --mount=type=cache,id=team-a-go-build,target=/root/.cache/go-build \
    go build -o /out/server ./cmd/server
```

`id` logically separates caches across projects, toolchains, or trust domains. However, an `id` string **is not an authorization mechanism**; actual read/write enforcement relies on builder/backend/CI access controls. Never treat guessable cache IDs as security boundaries.

### 6.4. What Modes Does `sharing` Support?

Depending on builder/frontend support:

- `shared`: concurrent builds share the cache simultaneously; fits tools with concurrency-safe caches.
- `private`: creates separate caches under contention; costs more disk while avoiding collisions.
- `locked`: serializes builds waiting for cache locks; fits tools needing exclusive access like APT.

Match the tool's semantics. When unsure, follow vendor docs and test CI concurrency. `sharing=locked` does not prevent cache poisoning by a build holding valid write access.

### 6.5. Cache Mounts Can Become Stale or Poisoned

Caches hold reusable state, not sources of truth. Risks:

- Stale artifacts skew test/build results from expectations.
- An untrusted job writes malicious content into caches reused by trusted jobs.
- Package managers retain metadata or archives from compromised mirrors.
- Caches hold private, license-restricted, or credentialed data.
- Caches shared across toolchains/architectures corrupt build assumptions.

Mitigations:

1. Enforce lockfiles/checksums and verify dependency integrity.
2. Segregate caches by project, branch/trust tier, toolchain, and architecture as needed.
3. Restrict remote cache write access; block external PRs from writing release caches.
4. Define retention, eviction, and purge runbooks for suspected compromises.
5. Retain provenance and build evidence rather than blindly trusting cache hits.
6. Support clean rebuilds in controlled environments for investigations without treating `--no-cache` as a sole remedy.

### 6.6. Cache Mounts Do Not Eliminate All Build Storage

Cache mounts avoid output layers holding caches, yet:

- Caches still consume builder disk space.
- Remote caches still transfer/reside on registries or object stores per configuration.
- Tool outputs written to other paths still commit to layers.
- Instruction layer caches persist independently of cache mounts.

Measure **image size**, **builder disk usage**, **remote cache size**, **build duration**, and **retention**—not just `docker image ls`.

## 7. Managing Temporary Files and Intermediate Artifacts

### 7.1. Classifying Temporary Data

| Category | Examples | Handling |
|---|---|---|
| Package downloads | `.deb`, `.rpm`, `.apk`, wheels, npm tarballs | Clean in same `RUN` or use cache mounts |
| Package indexes | APT lists, APK indexes, repo metadata | Clean per package manager; keep needed DBs |
| Compiler outputs | `.o`, `.a`, generated code, `target/`, `build/` | Multi-stage; copy only required artifacts |
| Test artifacts | Coverage, JUnit XML, test binaries | Store in CI artifact store per retention |
| Downloaded source | `.tar.gz`, source checkouts, Git metadata | Keep in builder; verify checksums/signatures |
| Temporary files | `/tmp`, `/var/tmp` | Clean during build or mount ephemeral storage at runtime |
| Logs | Build logs, app logs, debug logs | CI logging system or stdout/stderr |
| PID/socket files | `/run/*.pid`, Unix sockets | Create at runtime with valid owner/mode |
| Credentials | `.npmrc`, `.netrc`, SSH keys, token files | Secret mounts/identities; never commit to layers |
| App caches | `/root/.cache`, framework caches | Keep only if needed; enforce permissions and quotas |

### 7.2. Download, Verify, Install, and Delete in One Stage

Example for a public artifact with a checksum from an independent trusted channel:

```dockerfile
FROM debian:bookworm-slim AS fetch
WORKDIR /tmp/download
ARG TOOL_VERSION
ARG TOOL_SHA256
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl
RUN curl --fail --location --show-error "https://downloads.example.invalid/tool-$TOOL_VERSION.tar.gz" -o /tmp/tool.tar.gz
RUN echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c -
RUN mkdir -p /out && tar -xzf /tmp/tool.tar.gz -C /out && rm -rf /tmp/download /tmp/tool.tar.gz /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
```

This is a **structural example for discussion, unoptimized for layers**: separate `RUN` instructions create separate layers. Combine package install, download, verify, extract, and temp cleanup into **one `RUN`** when logically coupled:

```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl --fail --location --show-error "https://downloads.example.invalid/tool-$TOOL_VERSION.tar.gz" -o /tmp/tool.tar.gz \
    && echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c - \
    && mkdir -p /out && tar -xzf /tmp/tool.tar.gz -C /out \
    && rm -rf /tmp/download /tmp/tool.tar.gz /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
```

Replace `.invalid` domains, versions, and checksums with approved real sources. Use `ARG` solely for public versions/checksums, **never for secrets**. Verify checksums only when sourced independently from the downloaded file; if an attacker can alter both archive and checksum, matching proves nothing about origin.

### 7.3. Temp Files Still Enter Layers If Mismanaged

Suboptimal example:

```dockerfile
RUN curl -o /tmp/source.tar.gz https://example.invalid/source.tar.gz
RUN tar -xzf /tmp/source.tar.gz -C /opt/app
RUN rm -rf /tmp/source.tar.gz
```

The temp file commits in the first layer; deleting in the third does not reclaim bytes in the first. Combine download/unpack/cleanup in one `RUN`, or use a builder stage copying only final artifacts. For credentials, **never write to layers and delete**; use secret mounts and ensure scripts do not copy secret values out.

### 7.4. `RUN` Mounts of Type `tmpfs`

BuildKit provides temporary mounts scoped to a single instruction:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS build
RUN --mount=type=tmpfs,target=/tmp generate-artifact --output /out/app
```

Files written to `/tmp` never commit as layer outputs, while `/out/app` remains in the stage. `tmpfs` is bounded by builder memory and vanishes once the instruction finishes. Subsequent instructions will not see those `/tmp` files. Nor does `tmpfs` protect secrets if the tool logs them or writes them to output.

### 7.5. `/tmp` and `/var/tmp` at Container Runtime

With read-only runtime rootfs, mount tmpfs/volumes strictly at paths the app truly needs; enforce size limits, permissions, and mount options. Run under the app's required UID/GID rather than escalating to root just to create files. Never store data expected to survive container/Pod replacement inside tmpfs.

Docker example with a vetted image:

```bash
docker run --rm --read-only --tmpfs /tmp:rw,nosuid,nodev,noexec,size=32m,mode=1777 --cap-drop=ALL --security-opt=no-new-privileges IMAGE_APPROVED
```

`IMAGE_APPROVED` is a placeholder. `mode=1777` mirrors shared temp directory semantics; apply only if the app/OS requires it. `noexec` breaks apps compiling/executing binaries inside `/tmp`; evaluate against your threat model and functionality.

### 7.6. Kubernetes `emptyDir` for Temporary Data

Illustrative fragment:

```yaml
spec:
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 64Mi
  containers:
    - name: api
      volumeMounts:
        - name: tmp
          mountPath: /tmp
```

Merge this into an existing Pod spec without duplicating containers. Default `emptyDir` uses node backing storage; `medium: Memory` uses tmpfs and counts against Kubernetes memory accounting. Align `sizeLimit` and memory limits to prevent node/Pod memory pressure.

`emptyDir` is scoped to the Pod lifecycle. Deleting and recreating the Pod discards old data. Never use it for DB state, critical uploads, or data requiring backups.

### 7.7. Logs, PID Files, and Sockets

- Containerized apps should log to stdout/stderr for runtime/platform collection; never bake historical log files into images.
- PID files and Unix sockets are normally created at runtime inside directories with proper owners/modes rather than shipping stale from builders.
- If apps create sockets in `/run`, mount a scoped writable volume/tmpfs for that path.
- Never log access tokens, passwords, private keys, session cookies, or unneeded personal data.
- Log rotation/retention belongs to the runtime/logging platform; do not expect Dockerfile cleanup to cap production logs.

## 8. Secrets and Sensitive Data in Layers and Caches

### 8.1. Common Anti-Patterns

```dockerfile
# DO NOT USE:
ARG NPM_TOKEN
ENV API_TOKEN=example-token
COPY .npmrc /root/.npmrc
RUN echo "$API_TOKEN" > /tmp/token
RUN rm -f /tmp/token /root/.npmrc
```

Risks:

- `ARG`/`ENV` leak into image config/history, build metadata, or tooling.
- `COPY`'d files persist in layers even after subsequent deletion.
- `RUN echo` writes secrets to logs/caches.
- `.npmrc` or `.netrc` can enter final via overly broad `COPY --from`.
- BuildKit remote caches or builder storage retain intermediate data.

### 8.2. Using BuildKit Secret Mounts

Structural example:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true npm ci
```

CI supplies secrets from an approved credential store. Example CLI invocation:

```bash
# Use only when private registry config exists at a secure path.
# docker build --secret id=npmrc,src=/secure/path/npmrc --target runtime -t app:reviewed .
```

Secret mounts:

- Mount only during the `RUN` step without auto-committing to image layers.
- Do not stop scripts executing inside `RUN` from reading and writing out secrets.
- Do not stop secrets from appearing in logs, error messages, generated configs, or tool-written caches.
- Require narrow scopes, short TTLs, and strict exclusion from untrusted PRs.

### 8.3. Build-Time Secrets Differ from Runtime Secrets

| Type | Need | Delivery Mechanism |
|---|---|---|
| Private package pull token | One build command | BuildKit secret mount / short-lived identity |
| SSH deploy key for cloning source | One fetch step | SSH forwarding with verified `known_hosts` |
| Registry push credential | Release job only | CI identity/credential store; never in PR builds |
| App database password | While workload runs | Secrets manager / workload identity / Secret volume |
| Signing key | Artifact signing | KMS/HSM or signing service; never passed arbitrarily to builders |
| Public CA certificate | TLS verification | Managed trust store/config; not a private key |

Never copy database secrets or registry tokens into images to reduce deployment steps. Runtime secrets must rotate without rebuilding images.

### 8.4. If Secrets Are Suspected in Layers or Caches

1. Identify secret type, scope, and exposure locations.
2. Revoke/rotate credentials per incident procedure without waiting to locate every copy if exposure is plausible.
3. Inspect final images, intermediate layers, registry caches, local builder caches, CI logs, and artifacts per access policy.
4. Purge/expire leaked data per retention policy and audit who accessed it.
5. Fix Dockerfiles/build scripts, secret mounts, `.dockerignore`, cache permissions, and CI isolation.
6. Rebuild clean artifacts, scan, sign new digests, and deploy.
7. Record incident evidence and verify old tokens no longer work.

Deleting an image tag or removing a file in the final layer **never revokes** exposed credentials. Cache cleanup must stay scoped by owner rather than running broad prunes on multi-project builders.

## 9. Remote Caches and Cache Poisoning in CI

### 9.1. Remote Caches Are Artifacts with Distinct Access Boundaries

BuildKit exports/imports caches to remote registries or backends. This shares work across runners, yet remote caches can hold intermediate layers and data absent from final images.

Risks:

- Readers can inspect cached intermediate contents.
- Writers can influence data reused by other builds depending on cache keys, trust policies, and builder verification.
- Untrusted PRs can populate caches with outputs from unreviewed code.
- Caches shared across dev/test/release cross trust boundaries.
- Overly long cache retention retains stale artifacts/metadata beyond need.

### 9.2. Partitioning Caches by Trust Domain

| Build Tier | Recommended Cache Access | Example |
|---|---|---|
| Fork/untrusted PRs | Per-job isolated cache or read-only vetted cache; never write release cache | Zero write access to production cache |
| Trusted branch CI | Project/trust-tier cache namespace | Permitted to write project CI cache |
| Release/signing | Controlled cache with strict provenance | Never consumes PR-writable caches |
| Proprietary source builds | Private backend with restricted access/retention | Never export cache to public registries |

Cache ID names alone do not enforce isolation. Configure registry/object-store IAM, builder instances, runner identities, and read/write policies.

### 9.3. Cache Exporter/Importer Example

Commands illustrate the pattern; replace registries and tags with approved destinations:

```bash
# Trusted branch build exporting cache into an isolated CI namespace.
docker buildx build \
  --cache-to type=registry,ref=registry.example.invalid/team/app:buildcache,mode=min \
  --cache-from type=registry,ref=registry.example.invalid/team/app:buildcache \
  --target runtime \
  --tag registry.example.invalid/team/app:reviewed \
  .
```

`registry.example.invalid` is a placeholder. Do not run before confirming registry access, push/pull permissions, retention, target stage, and policy. `mode=min`/`mode=max` govern export scope; `max` can export more intermediate results depending on the builder, requiring data review before enabling.

### 9.4. Never Rely Solely on `--no-cache`

Uncached builds help reproduce bugs or bypass specific cache hits. However:

- Unpinned base tags can still pull altered bases.
- Unlocked package versions can still shift dependencies.
- Compromised sources/mirrors still inject malicious content into clean builds.
- `--no-cache` never narrows over-privileged CI runners.
- Clean builds cost time and bandwidth; apply purposefully rather than as a cure-all.

Primary defenses are locking inputs, verifying integrity, partitioning caches, restricting privileges, and retaining provenance.

### 9.5. Response Procedure for Suspected Cache Poisoning

1. Halt promotion of artifacts from the suspect pipeline/cache namespace.
2. Preserve logs/audits and identify involved runners, jobs, branches, cache refs, and digests.
3. Isolate write access of potentially compromised identities.
4. Purge/rotate caches inside the affected namespace per backend guidance without blindly pruning shared builders.
5. Rebuild from verified inputs on a clean runner with empty or trusted verified caches.
6. Run tests, scans, SBOMs, sign fresh artifacts, and verify deployed digests.
7. Audit credentials and proprietary data that may have been persisted in cache.

## 10. Inspecting Images and Layers After Building

### 10.1. Inspecting Config and Image Size

In a lab VM with built images:

```bash
docker image ls
docker image inspect app:reviewed
docker image inspect app:reviewed --format '{{.Size}}'
docker history --no-trunc app:reviewed
```

These commands surface:

- Total image size per Docker metadata.
- Layers/instructions recorded in history.
- Metadata such as User, Env, Entrypoint, WorkingDir, and labels.

**Limitations:** `docker history` does not prove zero secrets; outputs can omit raw layer contents, cache mounts, or build-log leaks. `docker image ls` ignores builder caches, writable container layers, volumes, and remote caches.

### 10.2. Inspecting Layer Contents

For deeper checks, use OCI-aware image analysis tools (organization-approved) to:

1. List layers and digests.
2. Inspect file paths and metadata inside each layer.
3. Detect files deleted in later layers yet retained in earlier layers.
4. Spot unexpected secrets/keys/configs, package archives, caches, test outputs, and source.
5. Bind contents to image digests and build provenance.

Checking only the final merged filesystem misses whited-out files. For sensitive data audits, scan **all reachable layers**, not merely `find` inside a running container.

### 10.3. `image history` Does Not Replace Secret Scanning

Example:

```dockerfile
FROM debian:bookworm-slim
COPY token.txt /tmp/token.txt
RUN rm -f /tmp/token.txt
```

The final container hides `/tmp/token.txt`, yet the earlier `COPY` layer holds its bytes. Layer-aware scanners catch content hidden from `docker exec` or merged views.

If a real token enters an image, **rotate/revoke first**, then remediate registry/cache/logs per incident procedures. Deleting tags or rebuilding never revokes leaked tokens.

### 10.4. Comparing Image Sizes Accurately

When measuring cleanup impact, record:

| Metric | Interpretation |
|---|---|
| Compressed bytes | Registry/network payload per manifest/layer compression |
| Uncompressed layer size | Extracted layer footprint |
| Shared layers | Layers shared across images avoiding re-download |
| Builder cache size | Storage retained on builder for reuse |
| Remote cache size | Cache bytes stored in registries/object stores |
| Writable container layer | Runtime-generated disk data |
| Volume/PVC usage | Persistent storage outside image |
| Pull time/cold start | Practical deployment timing impact |

An image may shrink while builder caches grow, or shared layers may reduce actual bytes pulled. Measure images, caches, and runtime storage together.

### 10.5. Analysis Tools and Limitations

Tools like Docker Buildx/BuildKit, dive, Syft, Trivy, or equivalents assist inspecting layers, SBOMs, and vulnerabilities. Pick organization-approved versions and verify DB freshness and local/remote image coverage.

- Layer inspectors locate leftover files without proving package origin.
- SBOMs inventory components yet can miss data embedded inside binaries.
- Vulnerability scanners depend on advisory DBs, package matching, and detection coverage.
- Secret scanners catch token patterns without replacing secret management/rotation.
- Zero findings never equals zero vulnerabilities; assess coverage.

## 11. Lab: Comparing Layer Cleanup vs. BuildKit Cache Mounts

### 11.1. Goal and Prerequisites

This lab uses public packages and harmless outputs. Execute in an authorized build VM/container environment without real credentials or pushes to production registries.

Learners create three test Dockerfiles:

- **Variant A:** package lists created in one `RUN` and deleted in a later `RUN`; inspect layers.
- **Variant B:** update/install/cleanup in the same `RUN`; inspect filesystem/layers.
- **Variant C:** BuildKit cache mount for package metadata; observe builder cache vs. final image.

Purpose is proving layer/cache mechanics—never run exploits, wipe host files, or exhaust disks.

### 11.2. Variant A — Intentional Anti-Pattern

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends ca-certificates
RUN rm -rf /var/lib/apt/lists/*
CMD ["sh", "-c", "test -r /etc/ssl/certs/ca-certificates.crt"]
```

Observation lab only, not a production template. Three `RUN` instructions create three separate diffs. Although package lists vanish from the final view, earlier layers retain bytes.

### 11.3. Variant B — Install and Clean in the Same `RUN`

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /var/cache/apt/archives/*.deb
CMD ["sh", "-c", "test -r /etc/ssl/certs/ca-certificates.crt"]
```

In Variant B, package lists/archives are wiped before the layer commits. The certificate file stays because TLS clients require it at runtime.

### 11.4. Variant C — BuildKit Cache Mount

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates
CMD ["sh", "-c", "test -r /etc/ssl/certs/ca-certificates.crt"]
```

Variant C requires compatible BuildKit/Dockerfile frontend support. Package lists and archives live on cache mounts rather than committing as normal filesystem outputs. Caches still consume builder backend disk and require retention/access policies.

### 11.5. Build and Observe

Inside a lab directory containing each Dockerfile, build and inspect:

```bash
docker build -f Dockerfile.a -t layer-lab:a .
docker build -f Dockerfile.b -t layer-lab:b .
docker build -f Dockerfile.c -t layer-lab:c .

docker history --no-trunc layer-lab:a
docker history --no-trunc layer-lab:b
docker history --no-trunc layer-lab:c

docker image inspect layer-lab:a --format '{{.Size}}'
docker image inspect layer-lab:b --format '{{.Size}}'
docker image inspect layer-lab:c --format '{{.Size}}'
```

Dockerfiles and contexts are learner-created in the lab VM. If BuildKit is unavailable, skip Variant C and document the environment blocker rather than altering host privileges.

### 11.6. Observation Questions

1. How many `RUN` instructions appear in A's layer history?
2. Why does `rm -rf` in the last `RUN` fail to erase bytes in earlier layers?
3. Does B retain the needed CA file?
4. Where does C store package metadata/caches?
5. Does C bring builder disk usage to zero?
6. Does image size correlate strictly with CVEs?
7. If A/B/C share a base tag, can rebuilds yield different results when that base tag updates?

**Points to explain:** B reduces committed excess data compared to A; C decouples caches from image layers while keeping caches on the builder. Size measurements vary by base, compression, caches, and builder versions—never force a fixed megabyte target.

### 11.7. Scoped Lab Cleanup

```bash
docker image rm layer-lab:a layer-lab:b layer-lab:c
```

Removes only the lab tags once no containers reference them. Never run `docker system prune -a --volumes`, and never delete shared named volumes or team builder caches. Prune BuildKit cache only on isolated lab builders after verifying owner and scope.

## 12. Package Updates, Pinning, and Security Lifecycle

### 12.1. Install Minimal Packages, Yet Keep Them Patched

Even a runtime image with just a few packages needs patches. Good governance includes:

- Selecting base images from publishers with active security update processes.
- Pinning digests/versions to track exact built artifacts.
- Monitoring distro advisories and fixed package releases.
- Rebuilding periodically or upon relevant CVEs.
- Re-scanning and testing final images post-rebuild.
- Never leaving a tiny image unpatched for months simply because it holds few packages.

### 12.2. Pinning Stabilizes Caches, Not Security

| Approach | Outcome | What Else Is Needed |
|---|---|---|
| Unpinned `apt-get install package` | Packages shift as repos evolve | Record build inputs, repo state, and update policy |
| Exact version pin | More reproducible while repo retains version | Track CVEs; bump pins on patches |
| Base digest pin | Exact base identification | Proactively refresh digests |
| `npm ci` with lockfile | Uses locked dependency graph | Verify integrity, audit dependencies, rebuild |
| Unlocked `pip install` | Dependencies can drift | Lock versions/hashes and trusted sources |
| `go mod download` with `go.sum` | Checksummed per Go module system | Monitor advisories and toolchains |

Never treat package version pinning as an excuse to skip CVE scanning. If pinned versions vanish from repos or lose support, execute planned migrations.

### 12.3. Distro Backports and Displayed Versions

Debian/Ubuntu and similar distros backport security fixes onto lower upstream version numbers. Therefore:

- Never assume vulnerability solely by comparing upstream version numbers.
- Check distro security trackers/advisories and exact package releases.
- Use scanners aware of distro backports; monitor DB freshness.
- If a scanner misses backports, document evidence/exceptions with owners and expiry.
- Never suppress findings wholesale assuming “the distro probably backported it.”

### 12.4. Periodic Base Refreshes and Rebuilds

Reference workflow:

1. Track advisories across base OS, package managers, language runtimes, and builders.
2. Propose changes updating base digests/package versions.
3. Rebuild from verified source/lockfiles.
4. Run tests, SBOMs, vulnerability scans, and secret scans.
5. Diff image digests, layer changes, and runtime behavior.
6. Sign the new artifact and roll out via canary.
7. Verify deployments run the new digest with no stray Pods stuck on old digests.

Never run floating tags in production without recording actual digests. Nor pin digests permanently without a refresh cadence.

## 13. CI/CD: Governing Caches, Artifacts, and Release Privileges

### 13.1. Recommended Control Flow

```mermaid
flowchart TD
  SRC["Source review + lockfiles + base digest"]
  RUN["Ephemeral / isolated build runner"]
  BUILD["Build stages + test gates"]
  FINAL["Final image by digest"]
  SBOM["SBOM + CVE + secret/layer scan"]
  SIGN["Sign + provenance"]
  REG["Trusted registry"]
  DEPLOY["Admission + canary"]
  MON["Runtime monitoring + rescan"]
  SRC --> RUN --> BUILD --> FINAL --> SBOM --> SIGN --> REG --> DEPLOY --> MON
```

Steps may parallelize, provided all evidence binds to the **exact same source commit, build inputs, and final digest**.

### 13.2. Separating Privileges by Trust Domain

| Component | Required Privileges | Must Not Hold |
|---|---|---|
| Fork PR build | Build/test on isolated runner; read public deps or tightly scoped approved creds | Signing keys, production registry push, cloud-admin tokens |
| Trusted branch CI | Build reviewed artifacts with dedicated cache namespace | Unrelated secrets |
| Release job | Promote final digest, sign/attest under authorized identity | Arbitrary unreviewed PR source running under signing identity |
| Registry | Repo/path-scoped push/pull, audit, and retention | Anonymous writes or org-wide shared tokens |
| Deployment controller | Pull verified digests, enforce admission policies | Blindly trusting tags named `production` without origin checks |
| Builder/cache backend | Store caches per owner/trust domain | Public read/write on intermediate caches containing internal code |

Multi-stage Dockerfiles do not replace CI isolation. `RUN` instructions execute code from sources and dependencies; untrusted code can reach any runner environment, network, filesystem, or credentials exposed to it.

### 13.3. Recommended Gates

| Gate | Checks | Block/Review Trigger |
|---|---|---|
| Build context | File list, `.dockerignore`, secret scan | Private keys/tokens or out-of-scope files |
| Package install | Lockfiles, repositories, checksums, versions | Unverified dependencies or unapproved sources |
| Cache | Namespaces, write access, retention | Untrusted PR writing to release caches |
| Layer hygiene | Unneeded package indexes, archives, compilers/caches | Surplus files/secrets in layers |
| Runtime contents | Only required app and dependencies | Unneeded toolchains/dev packages |
| Image security | SBOM, CVEs, config scans | Policy-breaching findings or severe coverage gaps |
| Runtime policy | `USER`, capabilities, seccomp, read-only rootfs | Root/privileged runs or overly broad writable paths |
| Artifact identity | Digest, signature, provenance | Invalid signer/attestation |
| Deploy | Admission, imageID, canary, SLO | Wrong digest running or regressions |
| Lifecycle | Re-scans, rebuilds, patching | Unaddressed stale/vulnerable artifacts |

### 13.4. Publish Only the Final Image

Use clear stage names:

```dockerfile
FROM golang:1.25-bookworm AS build
# compiler, source, cache...

FROM build AS test
# unit/integration tests...

FROM scratch AS runtime
COPY --from=test /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

CI must target `runtime` and attach test evidence. Never tag `build`/`test` stages as production. Verify the build graph too: `test` must be a dependency of `runtime` or run as an independent fail-closed gate.

### 13.5. Pipeline Caches Are Not Release Artifacts

- Layer caches, cache mounts, and remote caches accelerate builds.
- The final image digest is the tested/signed/released artifact.
- SBOMs, scans, and provenance must bind to the final digest.
- Caches must never be promoted as runtime workloads.
- Caches holding intermediate source/build data need independent retention and access policies.

When exporting remote caches, use segregated namespaces and least privilege. Never let untrusted PR pipelines write trusted release caches.

### 13.6. Controlled Clean Rebuilds for Investigation

When suspecting bad caches or unreproducible dependencies:

1. Record digest, source commit, builder version, cache ref, and public build args.
2. Run a build inside a clean runner/separate namespace.
3. Retain verified lockfiles, base digests, and package sources.
4. Compare artifact digests and SBOMs.
5. On mismatch, pinpoint which input drifted instead of blindly blaming cache.
6. Purge caches only inside the investigated builder/namespace after preserving evidence.

`--no-cache` aids diagnostics without making dependencies trustworthy, revoking secrets, or replacing runner isolation.

## 14. Runtime: Packages, Caches, and Temporary Data While Containers Run

### 14.1. Never Install Packages at Container Startup

Anti-pattern:

```dockerfile
FROM debian:bookworm
CMD ["sh", "-c", "apt-get update && apt-get install -y curl && ./server"]
```

Problems:

- Startup depends on external network/repos; mirror outages break boots.
- Installing packages typically requires root, inflating runtime privileges.
- Artifact mutates post-build/scan/sign, breaking immutability and provenance.
- Replicas install differing versions at different times, hurting consistency.
- Fresh caches/metadata bloat the writable container layer.

Install dependencies in build stages, scan/sign final images, and deploy immutable digests. To patch, build a fresh image.

### 14.2. Distinguish Image Layers from Runtime Writable Layers

At runtime, containers layer a writable filesystem atop read-only image layers. Files written by the app enter container-specific runtime storage without altering the underlying image.

Implications:

- Image size ignores runtime disk growth over days of operation.
- Temp files/caches/logs written to the writable layer consume node disk.
- Removing containers discards writable-layer data.
- Volumes have independent lifecycles and can persist.
- Runtime data requires separate quotas, retention, backups, and monitoring.

### 14.3. Docker Read-Only Root Filesystems

Example for a tested app needing only `/tmp`:

```bash
docker run --rm --read-only --tmpfs /tmp:rw,nosuid,nodev,size=32m --cap-drop=ALL --security-opt=no-new-privileges --pids-limit=64 --memory=128m IMAGE_APPROVED
```

`IMAGE_APPROVED` is a placeholder. This illustrates layered constraints without guaranteeing all apps run with `/tmp` alone. If apps need other caches, declare scoped volumes/tmpfs with explicit owners/modes and quotas rather than making the entire rootfs writable.

### 14.4. Kubernetes Volumes for Temporary Data

Illustrative fragment:

```yaml
spec:
  volumes:
    - name: app-tmp
      emptyDir:
        sizeLimit: 64Mi
  containers:
    - name: api
      volumeMounts:
        - name: app-tmp
          mountPath: /tmp
```

For RAM-backed tmpfs, set `medium: Memory`, accounting for memory usage and limits. For data surviving Pod replacement, configure PVCs or external storage with backups and access controls.

### 14.5. Application Caches at Runtime

Not all caches should be disabled:

| Runtime Cache | Possibly Needed? | Control |
|---|---|---|
| Python bytecode/cache | App/perf dependent | Set path, owner, size/retention; or disable bytecode writes |
| Node runtime/framework cache | Framework dependent | Use scoped volume/tmpfs; avoid rootfs writes |
| Java temp/class cache | JVM/app dependent | Configure temp dir, memory/disk limits |
| Go build cache | Never needed at runtime | Never bundle compiler/build caches in runtime images |
| App response cache | Helpful for performance | Enforce TTL, eviction, sensitive-data exclusion, quotas |
| DNS cache | Runtime/network dependent | Govern TTL and resolver behavior; store no secrets |

Treat runtime caches as regenerable state, never primary storage. Keep passwords/tokens out of caches and never mount full host home directories so apps can find cache.

### 14.6. Logs and Temporary Storage

Prefer stdout/stderr and centralized log collectors over in-container log files. If file logs are mandatory:

- Assign explicit paths on separate mounts.
- Cap sizes and retention.
- Rotate logs at the proper operational layer.
- Omit unneeded secrets/PII.
- Monitor disk pressure and inode exhaustion.

For uploads or business data, use durable object storage/PVCs—never treat `/tmp`, `emptyDir`, or writable container layers as persistent storage.

## 15. Troubleshooting: Package, Layer, Cache, and Temp Storage Errors

### 15.1. Common Error Matrix

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Image stays large after cache deletion | Created in earlier layer, deleted in later layer | Inspect history and layers; combine install/cleanup in one `RUN` |
| APT fails stale/corrupt index | Separate update/install layers, stale cache, or changed repo | Chain `apt-get update && install`; check base digest and repo |
| APT hits lock in parallel builds | Concurrent steps sharing cache dir | Use BuildKit cache mounts with `sharing=locked` per docs |
| APK package not found | Wrong repo/tag or renamed across releases | Verify Alpine version and approved repositories |
| DNF image stays bloated | Cache metadata/archives persisted in layer | Run `dnf clean all` and wipe cache inside same `RUN` |
| Slow pip installs or bloated images | Wheel/HTTP caches committed or re-downloaded | Use `--no-cache-dir` or BuildKit cache mounts |
| `npm ci` fails on lockfile | `package.json` and `package-lock.json` out of sync | Update lockfile under source review; avoid switching to `npm install` casually |
| Native module fails to load | Builder/runtime mismatch in ABI, libc, or arch | Check ELF/shared libs and build target |
| Slow Go builds | Module/build caches not reused | Configure separate cache mounts for modules and build cache |
| Cache never refreshes | Unchanged cache keys/inputs or stale cache backend | Check build inputs, cache refs, invalidation policies |
| Secret flagged in image scan | `ARG`/`ENV`/`COPY`/`RUN` recorded credential | Rotate secret, audit all layers/caches/logs, fix build |
| Final image clean, yet cache holds secrets | Intermediate build/cache backend saved files | Audit cache exports, retention, and access separately |
| BuildKit reports unsupported mount | Outdated builder/frontend or legacy builder active | Verify builder version and syntax directive |
| App fails `no space left` | Writable layer, tmpfs, volume, or node disk full | Check node/container storage, quotas, inodes, log retention |
| App cannot write `/tmp` | Read-only rootfs, missing mount, or wrong UID/GID | Check volume mount, owner/mode, runtime security context |
| Pod Evicted | Node ephemeral storage or memory pressure | Check events, ephemeral-storage requests/limits, `emptyDir` sizes |
| Data lost after Pod restart | Written to writable layer/`emptyDir` | Move persistent state to PVC/object storage |
| Suspected cache poisoning | Untrusted job wrote cache used by trusted build | Isolate cache namespaces/identities, clean rebuild, audit |
| Rebuild yields different digest | Base tag, package repo, timestamps, toolchain, or inputs changed | Diff provenance, lockfiles, base digests, generated outputs |

### 15.2. Layered Diagnostic Flow

```mermaid
flowchart TD
  A["Image/build problem"]
  B{"Occurs during build?"}
  C["Check RUN order, cache keys, package sources, BuildKit"]
  D{"Files present in final image?"}
  E["Check layers, COPY, whiteouts, build context"]
  F{"Occurs only when container runs?"}
  G["Check writable layer, tmpfs, volumes, UID/GID, quotas"]
  H["Check remote cache, CI identities, provenance, logs"]
  A --> B
  B -->|"Yes"| C
  B -->|"No"| D
  D -->|"Yes"| E
  D -->|"No"| F
  F -->|"Yes"| G
  F -->|"No"| H
```

Initial triage only; one incident can span layers—for example, package caches appearing in layers, remote caches, and runtime writable layers at different stages.

### 15.3. Evidence to Collect

| Evidence | Contents |
|---|---|
| Source/build identity | Commit, Dockerfile revision, builder version, target |
| Base/dependency inputs | Digests, package versions, lockfiles, repositories |
| Layer details | Image digest, history, layer list, file inventory |
| Cache details | Cache IDs/refs, backend, sharing mode, owner/retention |
| Secret handling | Credential type, mount scope, log/cache exposure audit; omit raw values |
| Runtime storage | Writable layer, tmpfs/volumes, sizes, owners/modes |
| Node health | Disk/inode pressure, memory pressure, eviction events |
| Security evidence | SBOM, scanner DB timestamp, CVE triage, signatures/provenance |

Never attach raw tokens/passwords or full environments to incident reports. Redact sensitive values and restrict evidence access.

## 16. Real-World Scenarios and Remediation

### Scenario A — Deleting APT Lists Did Not Shrink the Image

Dockerfile installed packages in one `RUN` and deleted `/var/lib/apt/lists` in a subsequent `RUN`. `docker image ls` stayed nearly unchanged.

**Cause:** deleting in a later layer hides files in the merged view without freeing bytes committed in the earlier layer.

**Fix:** combine `apt-get update`, `apt-get install`, and list/archive cleanup inside the same `RUN`; verify layer history and rebuild. Move build-only packages to a builder stage.

### Scenario B — Does Disabling Cache Speed Up Builds?

A team forced `--no-cache` thinking caches are always unsafe. Every build re-downloaded compiler dependencies, inflating build times and hammering registries.

**Analysis:** caching is safe when inputs/identities are governed. The real risks are read/write permissions, integrity, and trust boundaries, not caching itself.

**Fix:** use lockfiles/checksums, trust-tiered cache namespaces, tight write permissions, and retention. Clean-rebuild only for investigations or scheduled refreshes.

### Scenario C — Cache Mount Holds Credentials

A script fetching private packages wrote auth config/tokens into npm's cache directory. Final images held no tokens, yet the remote cache retained them.

**Analysis:** cache mounts omit files from final layers, yet the cache backend lives independently and may be readable across builds/identities.

**Fix:** rotate tokens, audit cache/log access, move credentials to secret mounts, fix scripts not to write tokens to cache, and isolate cache namespaces.

### Scenario D — Untrusted PR Writes Shared Remote Cache

A pipeline allowed forked PRs to export caches to the same registry ref imported by trusted releases.

**Risk:** cache poisoning or leaking untrusted build outputs across trust domains.

**Fix:** deny PRs write access to release caches; segregate registry/cache namespaces, runner identities, and policies. Rebuild releases from verified inputs, audit cache history, and verify artifact digests.

### Scenario E — App Triggers Disk Pressure After Days Running

The image itself was well cleaned, yet the app wrote uploads and debug logs into the writable container layer, steadily filling node disk.

**Cause:** build-time image cleanup does not govern runtime writes. Writable layers grow over container lifetimes.

**Fix:** route logs to stdout/log platforms, uploads to object storage/PVCs, temp data to size-limited `emptyDir`, and add ephemeral storage metrics/alerts.

### Scenario F — Pod Loses Cache Files After Restart

An app saved critical processed outputs in `/tmp`, which disappeared when the Pod restarted.

**Cause:** `/tmp`/`emptyDir` holds ephemeral container/Pod-scoped state, not persistent storage.

**Fix:** classify whether data is regenerable or durable business state. Durable state belongs in backed-up PVCs/object storage/databases—never rely on caches as primary storage.

### Scenario G — Parallel APT Builds Fail

Multiple BuildKit jobs shared an APT cache mount and hit lock/metadata corruption.

**Cause:** APT coordinates access to its cache/DB; concurrent unlocked sharing breaks package manager semantics.

**Fix:** configure `sharing=locked` per BuildKit/APT docs or separate cache IDs/runners. Test concurrency rather than manually deleting lock files.

### Scenario H — Small Image Still Surfaces CVEs

A team stripped package managers and caches; scanner findings dropped, yet CVEs persisted inside app libraries.

**Cause:** cleanup removes surplus tools without patching active dependencies. Statically linked libraries also embed CVEs inside binaries.

**Fix:** generate SBOMs from dependency graphs, run language/binary-aware scanners on final images, bump vulnerable libraries, rebuild, and re-test. Never treat raw size/finding counts as sole KPIs.

### Scenario I — Secret Was Deleted Before Final Layer

A token was `COPY`'d into the builder and deleted prior to final. Final-filesystem scanners missed it.

**Cause:** scanner checked only merged final filesystems, ignoring intermediate layers/caches/logs.

**Fix:** rotate tokens, audit all layers/caches/logs/registries per access policy, strip secrets from build context, switch to secret mounts, and use layer-aware secret scanners.

### Scenario J — Cache Mounts Did Not Shrink Final Image

Enabling BuildKit cache mounts for pip/npm left the final image just as large.

**Cause:** cache mounts segregate package manager caches, while installed packages in target dirs or `node_modules` remain stage outputs. Broad copying into final preserves size.

**Fix:** separate runtime vs. dev dependencies, install production-only or use multi-stage selective copies, and inspect final layer contents.

### Scenario K — `dnf clean all` Placed in Later `RUN`

A Fedora image installed packages and cleaned caches in a later `RUN`. Image size stayed bloated.

**Cause:** cleanup committed to a new layer without removing archives/metadata from the install layer.

**Fix:** combine `dnf install`, `dnf clean all`, and cache removal in one `RUN`; verify exact cache paths for that Fedora/RHEL version.

### Scenario L — Build Cache Accidentally Pruned on Shared Builder

Someone ran a global cache prune to free disk, wiping team caches, slowing builds, and erasing incident investigation evidence.

**Cause:** unscoped cleanup lacking ownership, retention, or evidence preservation.

**Fix:** identify builder/namespace, owner, retention, and cache refs before purging. Test cleanups on isolated lab builders and preserve incident evidence per policy.

## 17. Exercises and Self-Assessment

### Exercise 1 — Explain Layers and Whiteouts

Given Dockerfile:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y curl
RUN rm -rf /var/lib/apt/lists/*
```

Answer:

1. How does each `RUN` create layer diffs?
2. Why does deleting lists in the last `RUN` fail to remove bytes from earlier layers?
3. Which classes of tools verify this?
4. Rewrite the Dockerfile to install and clean up in one `RUN`.
5. If `curl` is build-only, propose a multi-stage alternative.

**Hint:** distinguish merged final filesystem views from raw layer blobs. Deletions write whiteout/metadata markers without rewriting immutable earlier layers.

### Exercise 2 — Review Package Manager Usage

Dockerfile:

```dockerfile
FROM debian:bookworm
RUN apt-get update
RUN apt-get install -y gcc make libpq-dev
RUN apt-get clean
RUN rm -rf /var/lib/apt/lists/*
CMD ["./server"]
```

Tasks:

- Identify `RUN`/layer, build vs. runtime package, version/base, and user issues.
- Move `gcc`/`make`/`libpq-dev` into a builder stage.
- Determine which runtime libraries (e.g., `libpq` runtime) the real binary needs.
- Combine cleanup inside the same `RUN` in the builder.
- Describe base digest pinning and CVE refresh workflows.

**Hint:** never guess whether every binary needs `libpq` runtime; verify dynamic linking/ABI and app code paths.

### Exercise 3 — Compare APT, APK, and DNF

Fill in proper install/cleanup handling:

| Distro/Package Manager | Install Command | Cache/Index Paths to Watch | Same-`RUN` Cleanup |
|---|---|---|---|
| Debian/Ubuntu APT | ? | ? | ? |
| Alpine APK | ? | ? | ? |
| Fedora DNF | ? | ? | ? |

Explain why package databases like `/var/lib/dpkg` or `/var/lib/rpm` must not be deleted solely to shrink images, and how to verify exact package names per release.

### Exercise 4 — Isolate Caches from Final Image

A Go builder produces:

- Module cache in `/go/pkg/mod`.
- Build cache in `/root/.cache/go-build`.
- Binary at `/out/server`.

Write a Dockerfile using two BuildKit cache mounts, compile the binary, and use a final `scratch`/distroless stage copying only `/out/server`. Explain which data is cache vs. artifact.

**Hint:** cache mounts do not commit as normal output layers; `/out/server` stays an output file to copy. For `scratch`, verify static linking, CAs, and runtime data.

### Exercise 5 — Handling Build Secrets

Dockerfile:

```dockerfile
ARG TOKEN
RUN curl -H "Authorization: Bearer $TOKEN" https://repo.example.invalid/pkg -o /tmp/pkg
RUN rm -f /tmp/pkg
```

Tasks:

1. List all places the token can leak.
2. Sketch an improved version using BuildKit secret mounts.
3. Explain why secret mounts cannot stop scripts from logging/caching the token.
4. Outline token rotation steps if the image already built/pushed.
5. List caches/logs/registry artifacts requiring audit.

**Hint:** scan beyond the final merged filesystem—check intermediate layers, remote caches, and build logs.

### Exercise 6 — Cache Poisoning

A CI setup lets forked PRs write to a remote cache imported by trusted release jobs. Draw trust boundaries, classify identities, design cache namespaces/permissions, and write an investigation procedure for anomalous artifacts.

Address:

- Who holds cache write access?
- Who holds cache read access?
- Can caches hold proprietary source or credentials?
- How do we verify releases never consume untrusted outputs?
- When are clean rebuilds vs. credential revocations triggered?

### Exercise 7 — Managing Temporary Files

An app requires:

- `/tmp` for unpacking uploads.
- `/var/cache/app` for response caching.
- `/var/log/app.log` for logging.
- `/data` for persistent uploads surviving Pod rescheduling.

Classify each path into `tmpfs`, `emptyDir`, volume/PVC, object storage, or stdout/stderr. Assign quotas/retention/permissions and explain each lifecycle.

**Hint:** `/tmp` fits bounded `tmpfs`/`emptyDir`; logs belong on stdout/logging platforms; persistent uploads require durable storage; caches need eviction.

### Exercise 8 — Analyzing Image History

An image shrinks after cache cleanup. Build a verification checklist covering:

1. Image config/history.
2. Layer contents and whiteouts.
3. Package archives/indexes.
4. BuildKit cache mounts and remote caches.
5. Build context/secret scans.
6. Runtime writable layers/volumes.
7. SBOM/CVE scanner coverage.

Explain why smaller image size proves neither secret-free caches nor zero CVEs.

### Exercise 9 — Execute Lab A/B/C

Perform section 11's lab inside your authorized VM:

- Build variants A/B/C.
- Record image digests, sizes, and history.
- Confirm CA bundle presence in the final filesystem.
- Compare layer data vs. builder cache.
- Document builder version and results.
- Clean up only your lab images without pruning other teams' caches.

**Deliverables:** Dockerfiles A/B/C, build commands, observed outputs, explanation of layer/cache differences, and measurement limitations.

### Exercise 10 — Review a Release Pipeline

A pipeline features:

- PR and release builds sharing runners/caches.
- Private registry token passed via `ARG`.
- Build stage installing compilers and runtime stage copying all of `/app`.
- Cleanup running in the final `RUN`.
- Final image signed without an SBOM.

Prioritize at least six changes grouped by source/build, cache/secrets, final image, artifact provenance, and runtime. Specify which gates must fail prior to release.

### Exercise 11 — Diagnosing Disk Pressure

A Kubernetes node reports `DiskPressure` despite minimized images. List potential contributors:

- Image layers and image garbage collection.
- Writable container layers.
- Disk-backed `emptyDir`.
- Container logs.
- Build caches if the node also runs builds.
- Container runtime snapshots and orphaned resources.

List metrics/events/logs to check, how to identify owners, and scoped cleanup steps—never delete volumes or builder caches before confirming ownership.

### Exercise 12 — Writing a Cache Policy

Draft policy across three trust domains: untrusted PRs, trusted main branch, and release/signing. Define:

- Cache namespaces.
- Read/write permissions.
- TTL/retention.
- Cache invalidation/eviction.
- Secret handling.
- Incident response on suspected cache compromise.
- Provenance evidence bound to final digests.

### Exercise 13 — Version Pinning and CVE Updates

A package is pinned at version X for reproducibility. The distro issues a security update while the upstream version string barely changes due to backporting. Describe checking advisories, finding fixed package releases, bumping pins, and testing—explaining why raw upstream version comparisons mislead.

### Exercise 14 — Designing Runtime Storage

An API runs non-root with read-only rootfs, needing 20 MiB cache, 50 MiB temp uploads, and centralized logging. Design:

- Volumes/tmpfs and mount paths.
- UID/GID owners/modes.
- Size limits and memory/ephemeral-storage budgets.
- Cache TTL/eviction.
- Storage for uploads if required across Pod replacements.
- Node disk pressure monitoring and cleanup.

### Exercise 15 — Critiquing Claims

Evaluate true/false/conditional and explain:

1. “Deleting a file in the last `RUN` removes its bytes from earlier layers.”
2. “BuildKit cache mounts are absent from final images, so they need no protection.”
3. “An image without a package manager cannot have CVEs.”
4. “`--no-cache` is always safer than caching.”
5. “Secret mounts guarantee scripts cannot leak secrets.”
6. “`emptyDir` is persistent storage.”
7. “Smaller images always reduce node disk pressure.”
8. “Pinning digests keeps images patched.”

**Hint:** state scopes, preconditions, and required evidence rather than absolute answers where behavior depends on runtime/backend.

## 18. Checklist for Reviewing Packages, Caches, and Temporary Files

### 18.1. Package Installation

- [ ] Packages explicitly listed; development groups excluded from runtime unless required.
- [ ] APT update/install/cleanup combined in one `RUN`.
- [ ] APK uses `--no-cache` where fitting; DNF cleans caches cleanly.
- [ ] Package databases and needed runtime libraries preserved.
- [ ] Versions/base digests governed with CVE refresh workflows.
- [ ] Distro advisories/backports consulted rather than raw upstream versions.
- [ ] Build and runtime dependencies separated via multi-stage builds.

### 18.2. Caches

- [ ] Distinguished layer cache, cache mounts, remote caches, writable layers, and volumes.
- [ ] Cache mounts hold only regenerable data, zero secrets.
- [ ] Cache IDs/namespaces segregated by project/trust domain/toolchain as needed.
- [ ] Remote cache read/write restricted; untrusted PRs blocked from writing release caches.
- [ ] Cache retention/eviction and ownership documented.
- [ ] Cache poisoning isolation, rebuild, and audit procedures ready.
- [ ] Builder disk usage and remote cache size monitored separately from image size.

### 18.3. Temporary Files and Secrets

- [ ] Unneeded temp files deleted inside same `RUN` or isolated in tmpfs/cache mounts.
- [ ] Sources/archives/compiler/test outputs excluded from broad copies into final.
- [ ] No `COPY`ing secrets then deleting in a later `RUN`.
- [ ] No credentials stored in `ARG`/`ENV`.
- [ ] BuildKit secret/SSH mounts tightly scoped; scripts and logs kept free of secrets.
- [ ] CI logs/caches/intermediate artifacts governed by retention and access controls.
- [ ] App logs sent to stdout/stderr or logging platforms rather than baked log files.

### 18.4. Runtime Storage

- [ ] Read-only root filesystem enabled where apps support it.
- [ ] Every writable path justified with explicit owner/mode and quotas.
- [ ] `/tmp`, `/var/tmp`, caches, and sockets use scoped tmpfs/volumes when needed.
- [ ] `emptyDir` never used for data needing durability past Pod replacement.
- [ ] Uploads/DB state use PVCs/object storage with required backups.
- [ ] Ephemeral storage, inodes, memory, and node pressure monitored with alerts.

### 18.5. Supply Chain and Operations

- [ ] Final image and build dependency SBOMs generated.
- [ ] Scanner coverage evaluated for static binaries/language dependencies.
- [ ] Image layers scanned for secrets/surplus files beyond merged filesystems.
- [ ] Final digests signed/attested and verified by registry/deployment policies.
- [ ] Builders/toolchains patched independently of runtime images.
- [ ] Rebuild workflows ready when bases/packages receive new CVEs.
- [ ] Canary rollouts, digest rollbacks, and runtime checks prepared.

## 19. Frequently Asked Questions

**1. Why didn't deleting cache in the final `RUN` shrink my image?**  
Because deletion writes a new layer hiding old files in the merged view while earlier layers retain the bytes. Install and clean inside the same `RUN` or use cache mounts.

**2. Should BuildKit cache mounts always be enabled?**  
No. Use them for regenerable tool caches on governed builders/backends. If caches hold secrets or span mismatched trust domains, risks outweigh speed gains.

**3. Are cache mounts stored inside the final image?**  
Mount contents do not commit as normal instruction outputs. Yet caches persist on builder backends/remote caches and need separate retention, permissions, and auditing.

**4. Should I delete the entire package manager database to save space?**  
No. Clean unneeded archives/indexes/caches only; keep package databases, libraries, and metadata needed by runtimes/auditors.

**5. Does `--no-cache` fix cache poisoning?**  
Not completely. It skips cache hits for one build without fixing compromised dependency sources, over-privileged runners, secret leaks, or misconfigured remote cache ACLs.

**6. Can one shared cache serve all pipelines?**  
Not when pipelines span distinct trust levels. Segregate cache namespaces/identities and restrict writes; cache ID names alone are not authorization.

**7. Do files in `/tmp` vanish automatically when a container stops?**  
Not necessarily. If `/tmp` sits in the writable container layer, data lives for the container's lifecycle. If tmpfs-mounted, it follows the mount; if volume-backed, it follows the volume.

**8. Does `emptyDir` retain data after Pod deletion?**  
No. `emptyDir` is bound to Pod lifetime. Durable data requires PVCs or external storage.

**9. Are BuildKit secret mounts 100% leak-proof?**  
No. They prevent automatic commits to layers, yet `RUN` code can still read and write/log secrets to outputs or caches. Vet scripts and constrain identities.

**10. Are smaller images always safer?**  
No. Size ignores scanner coverage, embedded libraries, host CVEs, secret exposure, and runtime privileges. Evaluate artifacts, caches, hosts, and deployment policies.

**11. Must builder images be scanned if compilers never reach final?**  
Yes. Compromised builders taint artifact integrity or run vulnerable tools; builder security is a distinct risk surface.

**12. Why do pinned package versions still need updating?**  
Pinning ensures reproducibility and exact version tracking while locking in CVEs. Monitor advisories, bump pins, rebuild, re-test, and ship new digests.

## 20. References

- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): writing Dockerfiles, package installs, and minimizing unnecessary layers.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating builder and runtime, copying only needed artifacts.
- [Docker — BuildKit overview](https://docs.docker.com/build/buildkit/): builder architecture and caching.
- [Docker — Cache optimization](https://docs.docker.com/build/cache/optimize/): instruction ordering, cache mounts, and build optimization.
- [Docker — Cache backends](https://docs.docker.com/build/cache/backends/): exporting/importing remote caches across backends.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts and SSH mounts.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `RUN` mounts, `COPY`, `ARG`, `ENV`, `USER`, and syntax.
- [Docker — Storage drivers](https://docs.docker.com/engine/storage/drivers/): container/image layer storage mechanics.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifests, configs, layers, and whiteout semantics.
- [Debian — apt-get manual](https://manpages.debian.org/apt-get): managing packages/indexes and APT flags.
- [Alpine Linux — apk tools](https://wiki.alpinelinux.org/wiki/Alpine_Package_Keeper): package manager and caching behavior.
- [DNF documentation](https://dnf.readthedocs.io/): managing packages and metadata/caches.
- [pip user guide](https://pip.pypa.io/en/stable/user_guide/): dependency installation and caching.
- [npm documentation](https://docs.npmjs.com/): lockfiles, `npm ci`, and caching.
- [Go Modules Reference](https://go.dev/ref/mod): module downloads, checksums, and dependency management.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, PVCs, and volume lifecycles.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): resource requests/limits and ephemeral storage.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, read-only filesystems, and capabilities.
- [SPDX Specifications](https://spdx.dev/specifications/): SBOM format.
- [CycloneDX](https://cyclonedx.org/): SBOM and supply-chain data.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): risks and controls across images, runtimes, registries, and hosts.

In practice, consult docs matching your active Docker/BuildKit, package manager, distro, kernel, and Kubernetes versions. Cache paths, package names, storage backends, and flags vary across versions; never run placeholder examples directly in production.

## Summary

Managing packages, caches, and temporary data is core to Dockerfile security design. **Committed layers are immutable**: deleting files in later layers never reclaims bytes from earlier layers. Install and clean packages/caches within the same `RUN`, separate build artifacts via multi-stage builds, isolate regenerable caches via cache mounts, and partition remote caches by trust domain.

**Caches are neither secret stores nor persistent databases.** Build contexts, intermediate layers, cache mounts, remote caches, writable container layers, tmpfs, and volumes carry distinct lifecycles and access models. Place data properly, bound sizes/retention, keep credentials out of `ARG`/`ENV`/layers/logs, and maintain rotation runbooks for leaks.

Finally, a slim image is only part of the system. Keep builders and runtimes patched, maintain scanner coverage on SBOM/CVEs, verify artifact digests/provenance, enforce non-root/read-only runtimes where suitable, quota volumes, and isolate CI/CD caches. The target outcome is **images that are reproducible, updatable, verifiable, and safely operable**—not merely the smallest possible image.
