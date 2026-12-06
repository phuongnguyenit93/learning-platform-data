# Inspecting Builders, Drivers, and Platform Support

## Objectives and Context

In the **BuildKit and Buildx** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, invoking `docker build` is only the first step. When working with Docker Engine, images, containers, Dockerfiles, Compose, and CI/CD, operators must also know **which builder executes the build**, **which driver BuildKit is running through**, and **whether the builder is actually capable of producing images for the target deployment platforms**.

These questions determine how caches are configured, how build resources are allocated, whether images are exported to Docker Engine or a registry, how build times are optimized, and how the supply chain is protected. They are also the starting point when troubleshooting errors like `exec format error`, missing images after a build, unavailable `linux/arm64` platform, or a BuildKit daemon failing to start.

After this lesson, learners will be able to:

1. Distinguish **BuildKit**, **Buildx**, **builder instance**, **builder node**, **driver**, and **Docker context**.
2. Use `docker buildx version`, `docker buildx ls`, and `docker buildx inspect --bootstrap` to read the selected builder, driver, endpoint, status, BuildKit version, and `Platforms` list.
3. Compare `docker`, `docker-container`, `kubernetes`, `remote`, and `cloud` drivers; choose a driver based on build requirements, caching, image output, and infrastructure conditions.
4. Test the difference between **advertised platforms** and **platforms that actually build successfully** using a verification Dockerfile.
5. Understand the three approaches to multi-architecture builds: native execution on matching nodes, QEMU emulation, and cross-compilation.
6. Handle differences between `--load`, `--push`, results remaining only in BuildKit cache, as well as classic vs. containerd image stores.
7. Build a builder inspection checklist before releasing multi-platform images, with clear security and reproducibility boundaries.

> **Important distinction:** `docker buildx ls`/`inspect` shows which platforms a builder *advertises* support for. A successful build still depends on the base image, `RUN` instructions, compilers, QEMU/native workers, registry, exporter, and target environment. Do not treat the `Platforms` list as a guarantee that every Dockerfile compiles for those platforms.

## 1. Understanding the Components in Docker Build

**BuildKit** is the engine that executes the build process: parsing the build definition (such as a Dockerfile via a frontend), constructing the work graph, reusing caches, running build steps, and exporting artifacts. **Buildx** is the Docker CLI extension for managing and using BuildKit builders, including isolated or remote builders.

```mermaid
flowchart TB
    DEV["Developer / CI"] --> CLI["Docker CLI + Buildx"]
    CLI --> CHOICE["Selected builder instance<br/>or --builder specific-name"]
    CHOICE --> DRV["Buildx driver"]
    DRV --> N1["Node A: BuildKit daemon/worker"]
    DRV --> N2["Node B: BuildKit daemon/worker<br/>if present"]
    N1 --> P1["Platforms supported by node"]
    N2 --> P2["Platforms supported by node"]
    N1 --> OUT["Image / registry / OCI artifact / cache"]
    N2 --> OUT
```

A **builder instance** is the Buildx configuration used to execute builds. A builder may contain **one or more nodes**, each having an endpoint, status, BuildKit version, workers, and platform list. Buildx selects the builder, while the driver determines how to launch or connect to the BuildKit backend.

| Concept | Function | Example |
| --- | --- | --- |
| Dockerfile | Describes how to produce artifacts | `FROM`, `RUN`, `COPY`, `ARG` |
| BuildKit | Engine handling build execution, cache, exporter | `buildkitd`, worker/snapshotter |
| Buildx | CLI for managing builders and build requests | `docker buildx ls` |
| Builder instance | Named build configuration | `default`, `bx03-lab` |
| Node | A backend inside a builder | `bx03-lab0`, `bx03-lab1` |
| Driver | How Buildx creates/connects to the backend | `docker`, `docker-container` |
| Endpoint | Docker context/daemon/address of the node | `default`, SSH or Kubernetes endpoint |
| Platform | Combination of OS/architecture/variant | `linux/amd64`, `linux/arm64` |
| Exporter/output | Where build results are delivered | Docker image store, registry, OCI tar |

The `FROM` instruction in a Dockerfile selects a base image suitable for the platform and application build needs. However, the final supported platform still depends on which architectures the `RUN` instructions can execute, which native libraries are installed, and whether the artifact was actually compiled for the right CPU/OS.

### 1.1. A Builder Is Not an Application Container

With the `docker-container` driver, a dedicated BuildKit container runs the build. It is **not** a service container that you deploy via Compose. Removing or restarting an application container does not remove the builder; conversely, clearing builder cache may slow down future builds without fixing an already-released image.

Do not confuse:

```bash
docker ps               # Application containers and buildkit container if running
docker buildx ls         # Builder instances and nodes
docker image ls          # Images currently in Docker Engine image store
docker volume ls         # Volumes, including builder state/cache if used
```

`docker image ls` is **not** complete proof of every build result, because a build with `docker-container` might reside only in BuildKit cache or have been pushed to a registry without being loaded into Docker Engine.

## 2. Preflight: Checking the Current CLI, Engine, and Builder

Run these read-only status commands in an environment with Docker CLI:

```bash
docker --version
docker version
docker buildx version
docker context show
docker context ls
docker info --format '{{.Name}} / {{.OSType}} / {{.Architecture}}'
docker buildx ls
```

Read the output in order:

1. `docker version` must return both **Client and Server** details if you want to work with a running daemon. If only Client appears with a Server connection error, resolve the Docker socket/context first.
2. `docker buildx version` confirms the Buildx plugin is available. The Buildx version is **not** the BuildKit backend version; the two components are released separately.
3. `docker context show` identifies the CLI context, though environment variables like `DOCKER_HOST`, `DOCKER_CONTEXT`, or Buildx configuration can alter the actual backend in use; inspect both builder and endpoint.
4. `docker info` shows the specific daemon the CLI is calling. On Docker Desktop, that is usually a daemon inside a Linux VM, not necessarily the kernel/CPU environment of the host terminal.
5. `docker buildx ls` shows configured builders, nodes, drivers, endpoints, and platform lists.

Values in this inspection table **must not be guessed** from the laptop's OS. For example, a user running the CLI on Windows may be building Linux images on Docker Desktop's daemon; a remote builder may run on an ARM machine even though the laptop is x86-64.

### 2.1. Example Output of `docker buildx ls`

```text
NAME/NODE      DRIVER/ENDPOINT     STATUS    BUILDKIT   PLATFORMS
default *      docker
  default      default             running   v0.2x.x    linux/amd64, linux/386
bx03-lab       docker-container
  bx03-lab0    default             stopped              linux/amd64, linux/arm64
```

*This is a simulated formatting example, not measured output from a learner's machine.* The BuildKit version and platform list are illustrative only. On real machines they vary by Engine, node, kernel, QEMU, and Docker Desktop.

| Column | Interpretation |
| --- | --- |
| `NAME/NODE` | Builder row and child node rows belonging to that builder |
| Asterisk `*` | Builder **currently selected** for default Buildx commands |
| `DRIVER/ENDPOINT` | Driver type and endpoint where BuildKit operates |
| `STATUS` | Node state such as `running`, `stopped`, or environment-specific error |
| `BUILDKIT` | BuildKit version reported by the node when reachable |
| `PLATFORMS` | Platforms advertised by the node, not necessarily guaranteed for every Dockerfile |

On certain Buildx versions, column names/formatting and status visibility may differ. Read `docker buildx ls` and `docker buildx inspect` from your actual environment instead of relying on sample output.

### 2.2. Are Selected Builder and Docker Context the Same Thing?

**No.** A Docker context determines the Docker Engine endpoint; a builder is a Buildx configuration that may connect to the current context, multiple contexts, a remote BuildKit instance, or Kubernetes. The `default` builder uses the `docker` driver and follows the Docker context; switching contexts can change the `default` builder's backend.

```bash
docker context show
docker buildx ls

# Select a builder for a single buildx command without changing the default:
docker buildx build --builder bx03-lab .

# Select the default builder for subsequent buildx commands:
docker buildx use bx03-lab
```

The last two commands are examples only when the `bx03-lab` builder **already exists** and a valid Dockerfile/build context is present. `docker buildx use` mutates the selected builder, so do not invoke it in a shared environment just to inspect state. In CI, prefer passing `--builder` explicitly or managing `BUILDX_BUILDER` per job.

### 2.3. An Important Difference Between `docker build` and `docker buildx build`

According to Buildx behavior documented by Docker:

- `docker build` defaults to the **Docker Engine default builder** to maintain compatibility, even when Buildx has selected a custom builder.
- `docker buildx build` respects the **selected builder** unless overridden by a flag.
- To make `docker build` use a custom builder, specify `--builder bx03-lab` or set `BUILDX_BUILDER=bx03-lab` in the execution environment.

```bash
# When a custom builder is needed, the clearest form:
docker buildx build --builder bx03-lab -t local/example:lab .

# An equivalent builder selection with docker build:
docker build --builder bx03-lab -t local/example:lab .
```

Do not run those two lines if the builder has not been created yet and there is no Dockerfile; this is syntax illustration only. Because the driver may not auto-load images into the local store, add `--load` or `--push` as appropriate when you need the output.

## 3. `docker buildx inspect`: Inspecting a Specific Builder

```bash
# Currently selected builder:
docker buildx inspect

# Builder by name:
docker buildx inspect bx03-lab

# Ensure the builder is started before reading:
docker buildx inspect bx03-lab --bootstrap
```

`docker buildx inspect` can display fields such as:

```text
Name:       bx03-lab
Driver:     docker-container
Nodes:
Name:       bx03-lab0
Endpoint:   default
Status:     running
BuildKit:   v0.2x.x
Platforms:  linux/amd64, linux/arm64, linux/386
```

*Simulated output.* Newer BuildKit versions may show more details, such as driver options, snapshotter, labels, flags, and garbage-collection policies. With multi-node builders, inspect **each node** because platforms and endpoints are not necessarily identical.

### 3.1. Is `--bootstrap` Truly Read-Only?

**No.** `--bootstrap` asks for the builder to be started before inspecting. When using `docker-container`, this can **pull the `moby/buildkit` image, create and start a BuildKit container, create state/cache volumes**, and wait until the backend responds. Therefore:

- Standard `docker buildx ls`/`inspect` is suitable for initial inventory.
- Only use `--bootstrap` when you have permission to start the builder and accept the impact on the daemon/network/storage.
- Bootstrapping can also occur automatically when a build starts; it is not mandatory before every build command.
- For remote/Kubernetes builders, bootstrap behavior and connection errors depend on how the driver manages the backend.

A builder showing `stopped` is not necessarily broken; it may simply not be bootstrapped yet. A builder showing `running` likewise does not prove every `RUN` command or every platform will build successfully.

### 3.2. Reading Additional Details

| `inspect` field | What is it used for? |
| --- | --- |
| `Name` | Identify the exact builder instance |
| `Driver` | Know whether the backend is Docker daemon, container, Kubernetes, or remote |
| `Endpoint` | Identify the Docker context, node, or remote location |
| `Status` | Distinguish inactive, running, and error states |
| `BuildKit` | Check backend version and feature compatibility |
| `Platforms` | Examine OS/architecture/variant values reported by the node |
| `Driver Options` | Check network, BuildKit image version, and builder memory/CPU limits |
| `GC Policy` | Understand when cache can be evicted by size/duration thresholds |
| `Labels` and worker info | Verify executor/snapshotter on supported platforms |

Do not place blind trust in **manually configured** platform lists. Docker may mark an asterisk `*` next to a platform in `inspect` to indicate a user-declared platform from builder creation rather than auto-detected support. Verify that BuildKit can execute your actual Dockerfile contents.

## 4. Choosing a Driver: `docker`, `docker-container`, `kubernetes`, `remote`, `cloud`

The Buildx driver determines **where the BuildKit backend lives and how it is managed**. There is no single best driver for every environment: the choice is shaped by permissions, scalability, platforms, caching, artifact export needs, cost, and security requirements.

| Driver | BuildKit backend | Advantages | Things to note |
| --- | --- | --- | --- |
| `docker` | BuildKit integrated with Docker Engine | Simple, available with the daemon, auto-loads images into the Docker image store | Cannot independently select BuildKit version; limited config; cache exporter/output depend on Engine/image store |
| `docker-container` | `buildkitd` running in a separate Docker container | Flexible version, configuration, cache export, multi-platform; suited for dev/CI | Requires resources for the BuildKit container; results **do not automatically appear** in `docker image ls` by default |
| `kubernetes` | BuildKit pods in a Kubernetes cluster | Uses cluster resources and distributed scheduling | Requires cluster permissions, pod config, networking, and secret protection |
| `remote` | Organization-operated remote BuildKit daemon | Uses dedicated build infrastructure, isolating dev/runner machines | Must self-manage daemon, TLS/auth, endpoint, networking, and backend updates |
| `cloud` | Managed Docker Build Cloud builder | Shared builders, caches, and multi-platform build resources delivered as a service | Depends on service/account access, network, cost, and data policies |

Across CLI/Buildx versions, the available drivers and features may vary. `cloud` requires the corresponding service and access permissions. Having a driver listed in the CLI does not guarantee you have sufficient resources or privileges to launch it.

### 4.1. Driver `docker`: Default, Close to Docker Engine

The `default` builder provided by Engine uses the `docker` driver. With this setup:

```bash
docker buildx ls
docker buildx inspect default
```

An image built with this driver usually **appears automatically in the Docker image store** after a successful build. However, the scope of cache exporters, multi-platform manifests, and attestations depends on the Docker Engine version and image store. Do not create additional builders via `docker buildx create --driver docker`: this builder type is automatically managed by Engine/context.

### 4.2. Driver `docker-container`: BuildKit Isolated from the Daemon

With this driver, Buildx manages one or more BuildKit containers:

```bash
# Illustration only: builder creation will be practiced in section 6.
docker buildx create --name bx03-lab --driver docker-container
docker buildx inspect bx03-lab --bootstrap
```

Once the builder exists, builds can target it with `--builder bx03-lab`. If **no output is selected**, the result is written only to the BuildKit cache and will not automatically appear in Docker Engine's `docker image ls`. To use the image locally, add `--load`; to release to a registry, use `--push`.

On sufficiently recent Buildx versions, the `default-load=true` driver option can configure a custom builder to auto-load results by default where supported. Even so, another `--output` flag can override where results go; specify outputs explicitly in pipelines instead of relying on defaults.

```bash
# Driver options apply when CREATING the builder; example changes load policy.
docker buildx create --name bx03-autoload \
  --driver docker-container --driver-opt default-load=true
```

This example is only for environments where Buildx supports `default-load` and the builder name is unused. Do not run it on a shared machine unnecessarily. When changing drivers, initializing, deleting, or switching builders can affect build caches and running jobs.

### 4.3. `kubernetes`, `remote`, and `cloud` in Real Operations

These drivers are useful when a single workstation should not bear the entire build load. For instance, a multi-node builder with native ARM and AMD nodes can leverage matching CPUs instead of running QEMU for every step. However, sending build contexts to external infrastructure introduces security boundaries:

- Who is permitted to send source code, Dockerfiles, build secrets, and artifacts to the builder?
- Can the backend reach internal registries, Git repositories, and production networks?
- Which jobs/teams share the cache? Is there a risk of one build reading another build's data?
- Is the connection to remote BuildKit properly authenticated and TLS-encrypted?
- Is the builder updated and audited/logged according to policy?

Do not pass real private keys as `ARG` or `ENV` in a Dockerfile. When build-time secrets are needed, use BuildKit secret mounts with appropriate scope and lifetime; do not treat running inside a container as a sufficient security boundary for untrusted build code.

## 5. Understanding `Platforms`: OS, Architecture, and Variant

A standard Docker/OCI platform takes the form:

```text
os/architecture[/variant]
```

Examples:

| Platform | Meaning |
| --- | --- |
| `linux/amd64` | Linux on x86-64 |
| `linux/arm64` | Linux on 64-bit ARM |
| `linux/arm/v7` | Linux on 32-bit ARM, v7 variant |
| `linux/386` | Linux on 32-bit x86 |
| `windows/amd64` | Windows containers on x86-64, requiring a compatible Windows runtime |

**Build platform vs. host platform:** A dev machine may run `linux/amd64`, while a remote builder has an ARM node. When running a multi-platform image at runtime, Docker usually selects the manifest matching the host OS and architecture. Linux images do not magically run natively on a Windows kernel, nor do Windows containers run natively on a Linux kernel.

### 5.1. `Platforms` in a Builder Is Not a List of Already-Built Images

```bash
docker buildx ls
docker buildx inspect --bootstrap bx03-lab
```

A builder may report `linux/amd64, linux/arm64, linux/386, ...` based on host CPU, emulators, or node configuration. This only states that the builder **potentially has the capability** to build for those platforms:

- The `FROM` image must have an appropriate manifest, or a dedicated stage must perform cross-compilation.
- `RUN` commands must be able to execute binaries of the target architecture if that stage executes on the target platform.
- Compilers and dependencies must support the corresponding target; a Dockerfile finishing without error does not guarantee internal binaries match the target architecture.
- The exporter/registry/image store must be able to store the artifact structure requested by the command.
- Both build and runtime behavior must be verified in practice, especially for applications with native libraries or third-party images.

When reading `docker buildx inspect`, an asterisk `*` **after a platform** may denote a platform manually declared at node creation. It is **different** from the asterisk `*` after a **builder name** in `docker buildx ls`, which marks the selected builder.

### 5.2. What Is a Multi-Platform Image?

A single-platform image normally has one manifest pointing to the config and layers for one OS/architecture. A **multi-platform image** has an image index / manifest list pointing to multiple manifests, one per platform. When pushed to a standards-compliant registry, users can pull the same tag and the runtime chooses the matching variant.

```mermaid
flowchart TB
    TAG["registry.example/app:1.0"] --> IDX["OCI image index / manifest list"]
    IDX --> AMD["linux/amd64 manifest"]
    IDX --> ARM["linux/arm64 manifest"]
    AMD --> L1["AMD64 layers + config"]
    ARM --> L2["ARM64 layers + config"]
```

Selecting specific platforms during build:

```bash
# Single-platform build:
docker buildx build --platform linux/amd64 -t local/demo:amd64 .

# Multi-platform build, requires an appropriate exporter:
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/team/demo:1.0 --push .
```

`registry.example.invalid` is a **placeholder that cannot actually be pushed to**. The multi-platform command is syntax illustration only; running it requires a real registry, push permissions, a builder capable of executing the platforms, and a compatible Dockerfile. `--push` publishes an index/manifest list to the registry, requiring control over tags, registry permissions, and artifact policies.

### 5.3. Three Ways to Execute Multi-Architecture Builds

1. **QEMU user-mode emulation:** the builder runs binaries of another architecture via an emulator. Easy to start if preconfigured, but compilation and compression/decompression tasks can be significantly slower than native.
2. **Multiple native nodes:** a builder has both `linux/amd64` and `linux/arm64` nodes, each natively executing its corresponding portion. Requires managing endpoints/workers and caches, but typically suits large-scale CI.
3. **Cross-compilation:** uses a compiler on the build platform to emit binaries for the target architecture; BuildKit provides automatic build args like `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, and `TARGETARCH`. Strong option when toolchains have clean cross-compilation support.

With cross-compilation, a multi-stage Dockerfile can pin the build stage to `BUILDPLATFORM` while configuring the compiler to emit binaries for `TARGETOS`/`TARGETARCH`. **Never** just pass `--platform` and copy an `amd64` binary into an `arm64` image; a valid manifest cannot rescue a binary compiled for the wrong architecture.

### 5.4. QEMU and `binfmt_misc`: Inspect First, Do Not Modify the Host Blindly

On Docker Desktop, the Linux VM usually comes with common emulation support preconfigured. On standalone Linux Docker Engine, official BuildKit images may include QEMU user-mode executables, though actual functionality depends on the BuildKit image, kernel, and `binfmt_misc` configuration.

On a Linux host with appropriate permissions, you can **read** existing registrations:

```bash
ls /proc/sys/fs/binfmt_misc/
cat /proc/sys/fs/binfmt_misc/status

# If a QEMU entry exists, check the F flag under Flags.
cat /proc/sys/fs/binfmt_misc/qemu-aarch64
```

Entry names and presence depend on the host; do not expect `qemu-aarch64` to always exist. With Docker Desktop, those paths must be checked **inside Docker's Linux VM**, not assumed to exist on the Windows/macOS host.

Docker documentation shows registering QEMU via a **`--privileged`** container when necessary, but this modifies host-level emulation configuration. Do not run privileged commands to register all architectures by default on shared/CI/production machines. Prefer verifying what the environment already supports, governing changes formally, and choosing native builders or cross-compilation when appropriate.

### 5.5. Build Platform, Target Platform, and `FROM --platform`

Automatic build args help build for the right architecture:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS builder
WORKDIR /src
ARG TARGETOS
ARG TARGETARCH
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/app ./cmd/app

FROM alpine:3.22
COPY --from=builder /out/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

This is an architectural example that **builds only when the context contains a valid Go project** (module, `./cmd/app`, matching source) and compatible target compiler/dependencies. `--platform=$BUILDPLATFORM` runs the Go stage natively on the builder; the final stage does not pin the platform, so it pulls the base image matching the target Buildx is building. Note that cgo or native dependencies require dedicated toolchain setup; setting `GOOS`/`GOARCH` alone does not guarantee every Go project cross-compiles.

Do not pin `FROM --platform=linux/amd64` on the **final runtime stage** of an image intended for both amd64 and arm64 unless there is a very specific reason: pinning it incorrectly prevents output from reflecting the intended target.

## 6. Managing Builder Lifecycle and Cache Within Proper Scope

When an isolated BuildKit backend is needed for experiments or multi-platform builds, create a builder with the `docker-container` driver:

```bash
# First check if the name is already used by another builder:
docker buildx ls

# Only create if bx03-lab does not already exist in the test environment.
docker buildx create --name bx03-lab --driver docker-container

# Start the BuildKit backend; may pull image and create BuildKit container.
docker buildx inspect bx03-lab --bootstrap
docker buildx ls
```

Because `--use` is **not** passed, the new builder does not automatically become the selected builder. When running builds in this lesson, pass `--builder bx03-lab` to target the backend explicitly without affecting other jobs on the machine.

### 6.1. What Resources Are Created?

The `docker-container` driver typically creates a BuildKit container and a Docker volume for cache/state. Their names usually include prefixes tied to the builder/node, though **you should not hard-code resource names** for cleanup:

```bash
docker buildx inspect bx03-lab --bootstrap
docker ps -a --filter name=buildx_buildkit
docker volume ls --filter name=buildx_buildkit
```

`docker buildx inspect` displays nodes/endpoints and driver; `docker ps`/`volume ls` provide supporting visibility on the matching daemon. For Kubernetes or remote builders, a BuildKit container will not necessarily exist on the local Docker daemon.

### 6.2. Checking Cache Usage for the Right Builder

```bash
docker buildx du --builder bx03-lab
```

This command displays cache disk usage per builder without deleting data. Caching speeds up subsequent builds; deleting cache can incur extra network and compilation overhead. Do not treat `docker buildx prune` as a generic "fix-all step" on a shared CI host without understanding the impact on other jobs and storage quotas.

### 6.3. Stopping and Removing the Demo Builder

```bash
# Stop only the BuildKit backend of the builder you created:
docker buildx stop bx03-lab

# When certain no jobs use it and the demo cache is no longer needed:
docker buildx rm bx03-lab

docker buildx ls
```

`docker buildx rm` removes the builder configuration and typically deletes local builder cache/state depending on the driver. With `docker-container`, `--keep-state` can preserve state if you plan to recreate the builder later, though volumes/caches will still occupy disk space. For remote builders, `buildx rm` mainly removes the local connection config and does not automatically delete the remote daemon or all server-side caches.

**Never** run `docker buildx rm default`; the default builder is managed by Docker Engine. Do not remove builders owned by another team simply because their status is `stopped`.

## 7. Checking Outputs: `--load`, `--push`, and Build Cache

A common mistake: `docker buildx build ...` reports success, yet `docker image ls` shows no image or `docker run image:tag` reports image not found. This can simply be **selecting the wrong exporter**.

| Case | Where the build result goes | How to verify |
| --- | --- | --- |
| `docker` driver, normal build | Auto-loaded into Docker Engine image store | `docker image ls`, `docker image inspect` |
| `docker-container` with no output | Usually remains in BuildKit cache only | Exporter message in build output, `docker buildx du` |
| `--load` | Imports image into Docker Engine image store | `docker image ls`, `docker run` |
| `--push` | Pushes image/manifest to registry | `docker buildx imagetools inspect` on registry reference |
| `--output type=oci,dest=...` | Exports OCI image layout/archive via exporter | Inspect file/manifest with an OCI-compatible tool |
| Custom builder `default-load=true` | May auto-load results by default on supported versions | Still verify output and platform/image store conditions |

Example with a prepared Dockerfile in the current directory:

```bash
# Single-platform output loaded into local Docker Engine.
docker buildx build --builder bx03-lab \
  --load -t local/bx03-demo:1.0 .

# After successful build:
docker image inspect local/bx03-demo:1.0
```

Do not assume `--load` can always import **any multi-platform index**. The **classic** Docker image store cannot store multi-platform image indexes the way the containerd image store can. Docker Desktop and newer Docker Engines using the containerd image store can support multi-platform images; Engines upgraded from older releases may still use the classic store. Driver, exporter, and image store must all be compatible.

In current documentation, Docker Desktop and Docker Engine **29.0+** typically default to the containerd image store on fresh installs, though upgraded machines may retain the legacy store. **Do not decide based on version numbers alone**; check actual Engine configuration and test the appropriate export/load workflow.

### 7.1. Multi-Platform Output Should Usually Be Pushed to a Registry

The illustrative command below only works once a registry and push permissions are set up:

```bash
docker buildx build \
  --builder bx03-lab \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/myteam/demo:1.0 \
  --push .
```

Replace `registry.example.invalid/myteam/demo:1.0` with a real reference before running. Once an image has been pushed:

```bash
docker buildx imagetools inspect <registry>/<repository>:<tag>
```

`imagetools inspect` reads the manifest/index **from the registry**, and does not replace checking a local image via `docker image inspect`. Since the same tag can be overwritten, CI/release pipelines should record the digest for exact artifact retrieval and apply signing/provenance policies where needed.

### 7.2. Choosing Output Is a CI Design Decision

| Goal | Output to consider |
| --- | --- |
| Developer wants to test locally right away with `docker run` | `--load` and target platform matching the daemon |
| CI needs to release one tag for both AMD64 and ARM64 | `--push` to an OCI-index-capable registry |
| Want to exchange artifacts as files | OCI exporter or tar exporter with format verification |
| Only need to warm the cache | Build without exporting an image, while stating that intent clearly |
| Need provenance/SBOM alongside the image | Registry export and proper attestation configuration, verify image store support |

Remember to distinguish the **exported image** from **cache used for acceleration**. `--cache-to`/`--cache-from` and driver build cache are separate mechanisms; an image tag in a registry does not prove that proper build cache is shared across all CI runners.

## 8. Hands-On Practice: Inspecting a Builder and Verifying Correct Platform Image Output

**Environment:** Docker Engine running Linux containers, Docker Buildx installed, permission to create builders, ability to pull `alpine:3.22`. Commands are shown for Linux Bash shell. Do not run on a production Docker daemon or shared CI builder. The lab uses names `bx03-lab` and `local/bx03-platform:1.0`; verify they do not conflict with existing resources.

### Step 1 — Record Current State

```bash
docker version
docker buildx version
docker context show
docker buildx ls
docker buildx inspect
```

Record the selected builder, driver, node, endpoint, and BuildKit version. The `Platforms` field, if shown, represents initial advertised capability, not a benchmark result.

### Step 2 — Create a Dedicated Builder and Bootstrap It

Only if builder `bx03-lab` does not already exist:

```bash
docker buildx create --name bx03-lab --driver docker-container
docker buildx inspect bx03-lab --bootstrap
docker buildx ls
```

Observe `Driver: docker-container`, `Status: running`, and the node's `Platforms` list. If bootstrap fails due to missing registry/network/permissions, consult the troubleshooting section below; do not immediately run commands that alter kernel/host settings.

### Step 3 — Create a Dockerfile to Observe Both Platform Arguments

Create a new directory `bx03-demo/`, containing **`Dockerfile`**:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
ARG BUILDPLATFORM
ARG TARGETPLATFORM
RUN printf 'build=%s\ntarget=%s\n' "$BUILDPLATFORM" "$TARGETPLATFORM" \
    > /platform-info.txt
CMD ["cat", "/platform-info.txt"]
```

`BUILDPLATFORM` and `TARGETPLATFORM` are automatic BuildKit build args; they are **re-declared in the stage** to be used in `RUN`. No custom compilers or libraries are needed, keeping this lab focused on inspecting builders and output flow.

From the parent directory of `bx03-demo/`:

```bash
docker buildx build \
  --builder bx03-lab \
  --progress=plain \
  --load \
  -t local/bx03-platform:1.0 \
  ./bx03-demo
```

`--load` is intentional here: the image must appear in the Docker Engine image store so we can inspect and run it. No `--platform` is passed, so it defaults to the builder/daemon's native platform; if the environment has special settings, read the output and inspect the result directly.

### Step 4 — Verify Beyond the Build Exit Code

```bash
docker image ls local/bx03-platform
docker image inspect local/bx03-platform:1.0 \
  --format 'Image platform: {{.Os}}/{{.Architecture}}'
docker run --rm local/bx03-platform:1.0
```

Expected container output includes two lines `build=...` and `target=...`; they may be `linux/amd64` or `linux/arm64` depending on the environment. Successfully **running** the image on the selected platform is stronger evidence than just reading `Platforms` in inspect, though it still does not prove an arbitrary business application will work correctly.

### Step 5 — Check Backend and Cache

```bash
docker buildx inspect bx03-lab
docker buildx du --builder bx03-lab
docker buildx ls
```

Record `Driver`, `Status`, `BuildKit`, `Platforms`, and cache disk usage. Compare `docker image ls` with `docker buildx du`: cache and image store are not the same list of artifacts.

### Step 6 (Advanced, Optional) — Try Two Platforms

Only when `inspect --bootstrap` shows suitable builder capability and you have verified QEMU/native workers, you can try exporting a local **OCI archive** without pushing to a registry:

```bash
docker buildx build \
  --builder bx03-lab \
  --platform linux/amd64,linux/arm64 \
  --output type=oci,dest=bx03-multi.oci.tar \
  --progress=plain \
  ./bx03-demo
```

This command creates an OCI tar file that can be large and requires sufficient disk space. With a Dockerfile containing `RUN` as in this lab, the non-native platform requires emulation or a suitable native node. If the builder supports only one platform or QEMU is inactive, an `exec format error` or `no match for platform` error is a valid diagnostic outcome; modifying the host is not required to complete this lab.

If you have a real test registry, you can use `--push` instead of an OCI archive and verify the manifest via `docker buildx imagetools inspect`. Do not run both export methods unnecessarily.

### Step 7 — Clean Up Only Test Resources

```bash
# Only remove the image created for this lab when no longer needed.
docker image rm local/bx03-platform:1.0

# Only remove the builder you created when no jobs are using it.
docker buildx rm bx03-lab
docker buildx ls
```

Removing the demo builder may remove its cache/state, so perform this **after** recording results and verifying nobody else is using it. If the optional step produced `bx03-multi.oci.tar`, manage or delete that demo artifact file separately when no longer needed. Do not use `docker system prune` for lab cleanup; that command affects many images, containers, networks, and caches across the entire daemon.

## 9. Troubleshooting When a Builder or Platform Fails

Most Buildx errors require identifying **which layer failed** first: Docker CLI, Docker Engine/context, builder node, `FROM` image, `RUN` step, platform emulator, exporter, or registry. Fixing the wrong layer can mutate the host without resolving the error.

| Symptom / message | Possible causes | Priority checks |
| --- | --- | --- |
| `docker: 'buildx' is not a docker command` | Missing Buildx plugin or CLI cannot find plugin | `docker --version`, `docker buildx version`, install plugin per OS |
| No Server section in `docker version` | Docker daemon not running, wrong socket, missing permissions, or wrong context | `docker context show`, `docker version`, service/socket permissions |
| Expected builder does not appear | Not created, wrong name, different context/profile, or builder removed | `docker buildx ls`, check `BUILDX_BUILDER` |
| `builder ... is not running` | `docker-container` backend not bootstrapped or stopped | `docker buildx inspect <name> --bootstrap`, check BuildKit container |
| Bootstrap fails pulling `moby/buildkit` | Network, registry/proxy, DNS, CA/trust, or disk | Check daemon logs, DNS, proxy, disk, credentials |
| Build uses `docker` driver despite `buildx use` custom | `docker build` defaults to the default builder | Run `docker buildx build --builder <name>` |
| Build succeeds but local image is missing | Custom driver does not auto-load output | Check `--load`, `--push`, `--output`, `docker image ls` |
| `multiple platforms feature is currently not supported ...` | Builder/driver or image store/exporter does not support request | `buildx ls`, `inspect`, driver, and containerd image store |
| `no match for platform in manifest` | Base image lacks requested variant | Inspect base image manifest at registry, change base image |
| `exec format error` during `RUN` | Binary runs on wrong architecture, missing emulator/native node | Check `FROM --platform`, QEMU/binfmt, toolchain |
| Build succeeds yet runtime binary hits `exec format error` | Binary copied to final stage was compiled for wrong target | Check `file` output / build args / image arch, test runtime |
| `linux/arm64` listed in inspect yet build fails | Advertised platform does not prove complete toolchain/emulation | Minimal arm64 build, inspect `--progress=plain` |
| `unauthorized` or `denied` on `--push` | Wrong registry, not logged in, lacking repository permissions | `docker login` per policy, verify URL and ACLs |
| Multi-arch image cannot `--load` locally | Classic image store does not hold index, unsuitable exporter | Use `--push`, OCI archive, or containerd image store |
| Builder slow / disk full | Oversized cache, GC policy, constrained CPU/memory/network | `docker buildx du --builder <name>`, host metrics, driver opts |
| Build succeeds intermittently on remote | Heterogeneous nodes, network, or registry/rate limits | Check each node/endpoint, BuildKit logs, and timestamps |

### 9.1. Layered Investigation Flow

```mermaid
flowchart TD
    A["Buildx fails or output is wrong"] --> B["docker version + context + buildx version"]
    B --> C{"Is Docker Engine/CLI<br/>working?"}
    C -- "No" --> D["Fix daemon, permissions, context, plugin"]
    C -- "Yes" --> E["docker buildx ls + inspect"]
    E --> F{"Is builder/node<br/>running?"}
    F -- "No" --> G["Controlled bootstrap,<br/>check logs/network"]
    F -- "Yes" --> H{"Are platform and FROM<br/>image suitable?"}
    H -- "No" --> I["Choose native/QEMU/cross-compile,<br/>check base image manifest"]
    H -- "Yes" --> J["Build --progress=plain<br/>with --load / --push"]
    J --> K{"Build succeeds and<br/>artifact verified?"}
    K -- "No" --> L["Check exporter, registry,<br/>image store, and artifact"]
    K -- "Yes" --> M["Runtime test, scan,<br/>record digest, conclude"]
```

In production incidents, avoid aggressive cleanup commands (`docker system prune -a`, deleting volumes, removing shared builders) to "try a clean state" before capturing evidence and resource scope.

### 9.2. Low-Impact Inspection Commands

```bash
docker context show
docker version
docker buildx version
docker buildx ls
docker buildx inspect <builder-name>
docker buildx du --builder <builder-name>
docker system df
```

Use `<builder-name>` solely as a placeholder in documentation; substitute an actual builder when practicing. `docker buildx inspect --bootstrap` **is not purely read-only**, as it may start the BuildKit backend.

### 9.3. Viewing BuildKit Container Logs with `docker-container`

First identify the actual node and backend from `docker buildx inspect`, then locate the corresponding BuildKit container. For a single-node demo builder:

```bash
docker ps -a --filter name=buildx_buildkit_bx03-lab

# Only once the exact container name is confirmed:
docker logs --tail 200 buildx_buildkit_bx03-lab0
```

The illustrative container name follows Buildx's common naming convention; it may differ across versions/drivers. For remote/Kubernetes builders, logs live on the BuildKit service or pod rather than the local Docker daemon.

If the failure is **builder out-of-RAM or CPU throttling**, check resource limits on the BuildKit container or pod, disk space, and build concurrency. Do not confuse builder backend limits with runtime resource constraints for **application containers**.

## 10. Builder Checklist Before Multi-Platform Release

For CI/CD, the desired output is usually an **OCI image index** with the proper architectures, pushed to a registry and deployable to both x86-64 and ARM64. Before releasing, verify:

| Area | What to verify | Evidence to keep |
| --- | --- | --- |
| CLI and Engine | Docker/Buildx versions, Docker context, and target daemon | `docker version`, `buildx version`, context |
| Builder | Name, driver, endpoint, nodes, BuildKit version | `docker buildx ls`, `inspect --bootstrap` when permitted |
| Platforms | Target list, native/QEMU/cross-compile, base image variants | `inspect`, base manifest, test build results |
| Resources | CPU/RAM/disk/network of builder backend | Host metrics, logs, GC/cache config |
| Source | Commit, Dockerfile, lockfiles, `.dockerignore` | Commit SHA, review, and tests |
| Supply chain | Base digest, SBOM, provenance, secret handling | Artifact metadata, scan, signing policy |
| Cache | Scope, backend, trustworthiness, size limits | Cache exporter/config, `buildx du` |
| Output | `--push`/`--load`, registry, image store | Image digest and manifest/index |
| Runtime | Tested on matching architecture/OS and representative environment | Test logs, status, health/latency |
| Rollback | Previous tag/digest, related config/DB migrations | Release manifest and rollback plan |

### 10.1. Securing Builder Boundaries

Building executes `RUN` commands, pulls dependencies, and accesses source code. An untrusted Dockerfile can deliberately exfiltrate data or harvest overly broad secrets. Therefore:

- Use properly authorized builders and isolate untrusted code environments from production networks/secrets.
- Pin and update base images, BuildKit backends, Dockerfile frontends, and critical tools under controlled procedures.
- Pass secrets via BuildKit secret mounts or SSH mounts with narrow permissions; never place tokens directly in `ARG`, `ENV`, logs, or Dockerfiles.
- Consider build provenance/SBOMs and registry digests; verify artifacts after pushing.
- Manage remote builder endpoints, TLS, identity, network egress, cache isolation, and retention.
- Do not grant `--privileged` to builders or emulation registration containers merely because a platform is listed yet a specific build fails.

**Important note on attestations:** BuildKit can generate metadata like provenance/SBOMs when requested, but the **storage destination** must be able to retain the associated manifests. Pushing images to a compliant registry usually preserves attestations; loading locally into a classic image store may behave differently. Verify empirically rather than assuming a successful build means SBOMs were stored with the image.

### 10.2. Multi-Architecture Reliability and Performance

There is no guarantee that QEMU is always fast or compatible with every binary. Build workloads involving native compilers, JNI, OpenSSL assembly, Python wheels with C extensions, or CPU-instruction-sensitive tools require dedicated testing. If CI throughput is low:

1. Measure step durations and cache hit/miss ratios via `--progress=plain` or system-supported build records.
2. Identify which stages run under QEMU and can be converted to cross-compilation.
3. Consider native workers for high-load architectures.
4. Avoid rebuilding unchanged dependencies; manage `.dockerignore`, cache mounts, and cache exporters.
5. Protect artifact correctness before optimizing speed; a wrong-target binary can compile very quickly yet be unusable.

## 11. Comprehensive Exercises and Self-Assessment

### Exercise A — Reading `docker buildx ls`

Suppose you observe:

```text
NAME/NODE          DRIVER/ENDPOINT    STATUS   BUILDKIT    PLATFORMS
default            docker
  default          desktop-linux      running  v0.xx.x     linux/amd64
build-arm *        docker-container
  build-arm0       node-arm           running  v0.xx.x     linux/arm64, linux/amd64
```

Answer:

1. Which builder is **selected by Buildx by default**?
2. Which builder uses BuildKit integrated with Docker Engine?
3. Is `build-arm0` a builder or a node?
4. If you run `docker build .` without specifying a builder, which backend does it use by default?
5. Which findings are **insufficient** to prove a `linux/amd64` image runs properly on an ARM host?

Hint: the asterisk `*` next to `build-arm` marks the selected builder; `build-arm0` is a node; `docker build` defaults to the Docker Engine builder unless overridden. The platform list does not replace actual build/runtime testing.

### Exercise B — Choosing a Driver

Recommend a driver for each scenario:

- A personal machine that only needs to build and run native Linux images directly on the same Docker Engine.
- CI that needs a custom BuildKit version, registry cache export, and multi-platform image publishing.
- An organization that already operates a Kubernetes cluster and wants to provision build workers on that infrastructure.
- An organization with an internal BuildKit daemon on its private network that clients should connect to.
- An enterprise wanting a managed build service with shared caches across runners.

Evaluate the decision on **capabilities, permissions, and cost**, not speed alone. For instance, `docker-container` is a common choice for dedicated CI, yet requires proper output (`--push`/`--load`) and cache/backend management.

### Exercise C — Diagnosing a "Missing" Image

A job runs:

```bash
docker buildx build --builder bx03-lab \
  -t local/myapp:test .
docker image ls local/myapp
```

The build succeeds, yet the tag does not appear in local images. Explain why the result may reside solely in the `docker-container` driver cache and fix the command for two goals: `--load` for local testing or `--push` for publishing to a real registry.

### Exercise D — Checking Multi-Platform Builds

A builder lists `Platforms: linux/amd64, linux/arm64`. When building for arm64, a `RUN` step fails with `exec format error`.

Explain at least three possible causes: QEMU/binfmt is not working, the `FROM` image/binary has the wrong platform, or the Dockerfile/cross-compiler emitted a binary for another architecture. Propose an investigation path from `inspect --bootstrap`, base image manifests, and `--progress=plain`, to trying a native node or fixing the toolchain. Do not conclude that merely adding `--platform` is enough.

### Completion Criteria Table

| Criterion | Evidence of completion |
| --- | --- |
| Understand build layers | Distinguish Buildx CLI, BuildKit backend, builder, node, and driver |
| Pick the right backend | Correctly identify the selected builder and actual endpoint |
| Check status safely | Know when `inspect --bootstrap` has side effects |
| Select driver | Explain trade-offs of `docker` vs. `docker-container` and other drivers |
| Read platforms | Distinguish advertised platforms from real build/runtime capability |
| Recognize QEMU limits | Do not modify the host via privileged binfmt without authorization |
| Export artifacts | Know why custom builders require `--load` or `--push` |
| Release checks | Verify manifest, digest, provenance, and runtime platform |
| Cleanup | Remove only lab builders/caches without touching shared resources |

## 12. Conclusion

`docker buildx ls` answers which builder is selected, which driver it uses, and which nodes are active. `docker buildx inspect --bootstrap` provides deeper backend inspection and lists node-advertised platforms, though it can start BuildKit. To confirm a platform is genuinely supported, you must **build and test the actual artifact** with the right base image, compiler, emulator/native worker, and export mechanism.

In small development environments, the `docker` driver often suffices for native builds and local image loading. When flexible caching, isolated CI, multi-platform builds, or custom backends are required, `docker-container`, `kubernetes`, `remote`, or `cloud` can be chosen as appropriate. Choosing a builder is a decision about **build infrastructure and supply chain**, not just a CLI flag.

## References

- [Docker Docs — Builders](https://docs.docker.com/build/builders/): BuildKit builders, selected builder, context, and differences between `docker build`/`docker buildx build`.
- [Docker Docs — Manage builders](https://docs.docker.com/build/builders/manage/): create, list, inspect, bootstrap, disk usage, and remove.
- [Docker Docs — Build drivers](https://docs.docker.com/build/builders/drivers/): `docker`, `docker-container`, `cloud`, `kubernetes`, and `remote`, differences in cache/output.
- [Docker Docs — Docker driver](https://docs.docker.com/build/builders/drivers/docker/) and [Docker container driver](https://docs.docker.com/build/builders/drivers/docker-container/): backend config and local image loading.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): image index, QEMU, native nodes, cross-compilation, and image stores.
- [Docker Docs — `docker buildx ls`](https://docs.docker.com/reference/cli/docker/buildx/ls/): builder/node/driver/platform listing.
- [Docker Docs — `docker buildx inspect`](https://docs.docker.com/reference/cli/docker/buildx/inspect/): fields and `--bootstrap`.
- [Docker Docs — `docker buildx create`](https://docs.docker.com/reference/cli/docker/buildx/create/): driver and node creation.
- [Docker Docs — `docker buildx build`](https://docs.docker.com/reference/cli/docker/buildx/build/): `--platform`, exporter, progress, cache, and build args.
- [Docker Docs — `docker buildx imagetools inspect`](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): verifying manifests in a registry.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM metadata and image store support.
