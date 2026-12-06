# Using BUILDPLATFORM, TARGETPLATFORM, and Architecture Parameters

You develop an application on an ARM64 laptop yet need to release a Docker image running on AMD64 servers. You run `docker buildx build --platform linux/amd64`, the build reports success, yet when running the image you receive `exec format error`. One possibility is that **the base image was selected for AMD64, while the binary you copied into the image was still compiled for ARM64**. Another possibility is that the build had to execute an AMD64 program directly on the ARM64 host without suitable emulation support in the build environment.

To solve this properly, you must separate **the builder's platform**, **the target image's platform**, and **the actual architecture of the program inside the image**. BuildKit provides built-in parameters such as `BUILDPLATFORM`, `TARGETPLATFORM`, `BUILDOS`, `BUILDARCH`, `TARGETOS`, `TARGETARCH`, and `TARGETVARIANT` so a Dockerfile can inspect each element.

This lesson belongs to the **Multi-Platform Builds** chapter of the Docker module, connecting Dockerfiles, BuildKit/Buildx, multi-stage builds, image selection, caching, and artifact verification when releasing applications across multiple architectures.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the platform **where build commands execute** from the platform **the image is requested to target**.
2. Explain and properly use automatic ARGs `BUILDPLATFORM`, `TARGETPLATFORM`, and OS/architecture/variant variables.
3. Understand why `FROM --platform=$BUILDPLATFORM` suits cross-compilation stages and why `ARG TARGETARCH` must be declared **inside the stage** before referencing it in `RUN`.
4. Write multi-stage Dockerfiles capable of building Go binaries for `linux/amd64` and `linux/arm64` when toolchains support it.
5. Practice inspecting architecture parameter values and verifying built images using Buildx, inspect, and manifests.
6. Diagnose wrong-architecture errors, missing QEMU/binfmt emulation, wrong base images, library architecture mismatches, caching issues, or `--load`/`--push` errors.
7. Design multi-platform build workflows with verification and artifact provenance security.

## 1. What Makes Up a "Platform" in Docker?

In the context of Docker images, a platform typically has the form:

```text
os/architecture[/variant]
```

Examples:

| Platform | Meaning | Common Environments |
| --- | --- | --- |
| `linux/amd64` | Linux running on x86-64 architecture | x86-64 servers, many CI runners |
| `linux/arm64` | Linux running on 64-bit ARM architecture | ARM64 servers, Apple Silicon laptops running a Linux VM |
| `linux/arm/v7` | 32-bit Linux ARM with variant v7 | Some embedded devices |
| `windows/amd64` | Windows image for x86-64 | Compatible Windows servers/hosts |

**OS, architecture, and variant must all match the program.** Platform is not just a "CPU label"; a Windows image does not run directly as a Linux container merely because both are AMD64. Kernel, runtime, base image, and system capability constraints still need to be satisfied.

Here, three entities must be separated:

- **Machine running Docker CLI:** where you type commands, possibly a laptop.
- **BuildKit worker/builder:** where `RUN` steps in the Dockerfile actually execute; may be on another machine or inside a builder container/cluster.
- **Target image:** the image that will run on the intended deployment system, selected by `--platform` and corresponding build inputs.

With a remote builder, the laptop's architecture **does not dictate** the `BUILDPLATFORM` of the remote worker.

```mermaid
flowchart TD
    CLI["Docker CLI on ARM64 laptop"] --> BX["Buildx controls builder"]
    BX --> W["BuildKit worker: linux/amd64"]
    BX --> T["Target: linux/arm64"]
    W --> R["Build stage: toolchain runs on AMD64"]
    T --> A["Binary built for ARM64"]
    R --> A
    A --> F["ARM64 runtime stage"]
    F --> M["Image/manifest for ARM64 target"]
```

This is the **cross-compilation** model: the compiler runs on one platform while emitting machine code for another. It differs from **emulation**, where the builder executes a program compiled for an architecture non-native to the worker.

## 2. List of BuildKit's Automatic Platform ARGs

When BuildKit processes a Dockerfile, several automatic build arguments are available in the **global scope**:

| Variable | Example | Meaning |
| --- | --- | --- |
| `BUILDPLATFORM` | `linux/amd64` | Platform of the node/worker executing the build |
| `BUILDOS` | `linux` | Operating system of the build platform |
| `BUILDARCH` | `amd64` | CPU architecture of the build platform |
| `BUILDVARIANT` | May be empty | Variant of the build platform, if any |
| `TARGETPLATFORM` | `linux/arm64` | Target platform of the build output |
| `TARGETOS` | `linux` | Target operating system |
| `TARGETARCH` | `arm64` | Target CPU architecture |
| `TARGETVARIANT` | May be empty or `v7` | Variant of the target architecture when specified |

The examples are **illustrative values**, not fixed constants across every builder. BuildKit determines them from the build environment and requested platform; do not guess them from your laptop's architecture.

### Why provide both the full string and individual components?

`BUILDPLATFORM` or `TARGETPLATFORM` is useful when selecting an image/stage via full platform syntax. Individual components `TARGETOS`, `TARGETARCH`, and `TARGETVARIANT` are convenient when passing parameters to compilers or packaging scripts.

For example, Go typically uses:

```bash
GOOS=linux GOARCH=arm64 go build -o app ./cmd/app
```

Whereas the Buildx command selects the whole target image via:

```bash
docker buildx build --platform linux/arm64 ...
```

**Warning:** architecture names in Docker, compilers, and package managers do not always match. Docker uses `amd64` for x86-64; some tools call it `x86_64`. Debian has its own package architecture names; ARM has variant-based mapping rules. For languages/toolchains other than Go, use mappings accepted by that tool's documentation rather than guessing names intuitively.

## 3. Scope: Automatic in `FROM` Yet Must Be Declared in Stage for `RUN`

This is the most important syntax rule.

Automatic platform ARGs are placed by BuildKit into the Dockerfile's **global scope**. Thus, they can be referenced in `FROM` instructions without writing a separate `ARG` line beforehand:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS builder
```

However, to read their values inside a stage's `RUN` instruction, you must **declare/consume** the corresponding `ARG` **within that stage**:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS builder

ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

RUN printf 'build=%s target=%s os=%s arch=%s variant=%s\n' \
    "$BUILDPLATFORM" "$TARGETPLATFORM" "$TARGETOS" \
    "$TARGETARCH" "$TARGETVARIANT"
```

If you omit the `ARG` lines inside the stage, the shell executing `RUN` may see those variables as empty/undeclared, even though `FROM --platform=$BUILDPLATFORM` still works. Do not assume that "the builder knows the value" means every shell process automatically receives it.

### ARG before `FROM` vs. ARG inside a stage

User-declared `ARG`s before `FROM` also live in global scope and can be used to choose a base image:

```dockerfile
ARG GO_VERSION=1.24
FROM --platform=$BUILDPLATFORM golang:${GO_VERSION}-alpine AS build

ARG GO_VERSION
ARG TARGETOS
ARG TARGETARCH

RUN echo "Go version=$GO_VERSION target=$TARGETOS/$TARGETARCH"
```

`GO_VERSION` is redeclared after `FROM` so the `RUN` step can read the global value. `TARGETOS` and `TARGETARCH` must also be consumed in the stage for use in `RUN`. Avoid repeating default values in multiple places where conflicts could occur.

### Independent stages do not inherit every ARG from earlier stages

```dockerfile
FROM --platform=$BUILDPLATFORM alpine:3.21 AS build
ARG TARGETARCH
RUN echo "Build stage target=$TARGETARCH"

FROM alpine:3.21 AS runtime
ARG TARGETARCH
RUN echo "Runtime stage target=$TARGETARCH"
```

The `runtime` stage starts from its own base image, so it redeclares `ARG TARGETARCH` if it wants that value inside its `RUN`. If a stage uses `FROM build AS child`, the child stage can inherit ARGs already consumed in the parent stage. Whenever you refactor multi-stage structure, recheck where variables are in scope.

**ARG is not runtime ENV.** `TARGETARCH` and `TARGETOS` used at build time do not automatically become environment variables inside the running container. Only set `ENV` if the application genuinely needs it and the value is non-sensitive.

## 4. How Do `BUILDPLATFORM` and `TARGETPLATFORM` Differ in `FROM`?

In a multi-platform build, the instruction:

```dockerfile
FROM alpine:3.21
```

is normally resolved for the **stage's target platform**. When building with `--platform linux/amd64,linux/arm64`, the builder can pick different Alpine variants for each target.

You **do not need** to write:

```dockerfile
FROM --platform=$TARGETPLATFORM alpine:3.21
```

because the target platform is already the default selection for `FROM` in this scenario; spelling it out explicitly is usually redundant.

Conversely:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
```

requests the compiler stage to use an image matching **the platform of the worker executing the build**. The goal is for `RUN go ...` commands to run on an architecture the builder can execute directly, reducing the need to run the compiler under emulation.

| Syntax | Stage Platform | When Appropriate |
| --- | --- | --- |
| `FROM alpine:3.21` | Follows target selected by builder by default | Runtime stages and operations needing the target platform's filesystem |
| `FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build` | Follows build worker's platform | Compiler stage performing cross-compilation |
| `FROM --platform=linux/amd64 ...` | Always fixed to AMD64 | Only for very specific reasons; can break multi-platform capability |
| `FROM --platform=$TARGETPLATFORM ...` | Follows target, usually redundant | Usually unnecessary to specify |

**Common pitfall:** if you pin `FROM --platform=linux/amd64` on the **runtime stage** and then build multiple platforms, the image can carry a wrong-platform filesystem, triggering warnings or runtime failures. Only pin the platform where the intent is explicitly understood, particularly compiler stages.

## 5. Three Strategies for Building Multi-Architecture Images

There are three common approaches. Buildx supports all of them, with different configuration requirements.

### 5.1. Emulation via QEMU/binfmt

An AMD64 builder executes ARM64 image commands using a suitable emulation mechanism. With a Dockerfile using `FROM alpine:3.21` and `RUN apk ...` for `linux/arm64` on an AMD64 worker, the system may need to run ARM64 programs under emulation.

**Pros:** easy to use for many Dockerfiles that do not support cross-compilation, provided the environment already has emulation installed.

**Limitations:** not every host/builder has binfmt/QEMU; emulation can be slow, CPU-intensive, or hit issues with syscalls and heavy workloads. Some `exec format error` failures occur because the runtime cannot execute target-platform binaries.

Do not automatically install binfmt onto production Docker hosts/runners just for testing without authorization and impact assessment.

### 5.2. Multiple native nodes in one Buildx builder

A single builder instance can include multiple nodes, such as a `linux/amd64` node and a `linux/arm64` node. BuildKit dispatches work according to the platforms each node supports.

**Pros:** each platform can execute build instructions on a native CPU; well suited to projects with many native libraries or heavy build workloads.

**Limitations:** requires managing endpoints, access permissions, BuildKit versions, registry connectivity, TLS/CAs, caches, networking, and resources on every node. A multi-node builder **does not automatically synchronize all caches** or guarantee identical execution.

### 5.3. Cross-compilation

The compiler runs natively on `BUILDPLATFORM` and emits a binary for `TARGETOS`/`TARGETARCH`. This pattern fits Go or Rust very well when toolchains provide full support.

**Pros:** avoids emulating the compiler and is usually faster than emulation for compilation tasks.

**Limitations:** toolchains, native libraries, and dynamic linking must genuinely support the target. For instance, pure Go with `CGO_ENABLED=0` is usually smooth, whereas projects with CGO or C/C++ dependencies may require a cross-compiler and corresponding target libraries.

```mermaid
flowchart LR
    P["--platform linux/amd64,linux/arm64"] --> B["Buildx / BuildKit"]
    B --> C1["Target AMD64"]
    B --> C2["Target ARM64"]
    C1 --> G1["Compiler runs on BUILDPLATFORM"]
    C2 --> G2["Compiler runs on BUILDPLATFORM"]
    G1 --> X1["Binary for amd64"]
    G2 --> X2["Binary for arm64"]
    X1 --> R1["Runtime image amd64"]
    X2 --> R2["Runtime image arm64"]
    R1 --> M["Multi-platform image index / manifest"]
    R2 --> M
```

This is a conceptual diagram for the cross-compilation strategy; it does not mean BuildKit must always run both compiler processes on the exact same node. The builder may optimize or distribute work depending on actual configuration.

## 6. Self-Contained Lab: Printing Real Platform Values

The experiment below needs only a single Dockerfile, with no source code. The goal is to **observe the automatic parameters** and separate build platform from target platform. You need Docker Engine, Buildx/BuildKit, and access to pull `alpine:3.21` if not cached.

Create a lab directory with this `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Data-generation step runs on the worker's platform.
FROM --platform=$BUILDPLATFORM alpine:3.21 AS metadata
ARG BUILDPLATFORM
ARG BUILDOS
ARG BUILDARCH
ARG BUILDVARIANT
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

RUN mkdir -p /out \
    && printf 'build=%s\nbuild_os=%s\nbuild_arch=%s\nbuild_variant=%s\n' \
         "$BUILDPLATFORM" "$BUILDOS" "$BUILDARCH" "$BUILDVARIANT" \
         > /out/platform.txt \
    && printf 'target=%s\ntarget_os=%s\ntarget_arch=%s\ntarget_variant=%s\n' \
         "$TARGETPLATFORM" "$TARGETOS" "$TARGETARCH" "$TARGETVARIANT" \
         >> /out/platform.txt

# Runtime stage uses the base image for the default target platform.
FROM alpine:3.21 AS runtime
COPY --from=metadata /out/platform.txt /platform.txt
CMD ["cat", "/platform.txt"]
```

**Why does the metadata stage use `BUILDPLATFORM`?** `RUN` only needs to run shell, `printf`, and create a text file. It can execute on the worker's native platform and generate content based on target args. The runtime stage pulls the base image matching the target; copying a text file does not require running target machine code during the build stage.

### 6.1. Inspect the builder

```bash
docker context show
docker buildx version
docker buildx ls
```

Review the driver, endpoint, status, and reported supported platforms. If your selected builder is `docker-container`, it may need bootstrapping before use. No need to create a new builder if an existing one already meets the lab's needs.

### 6.2. Default single-platform build and run

```bash
docker buildx build --progress=plain \
  --load -t platform-lab:native .

docker run --rm platform-lab:native
```

Example output on an AMD64 worker and AMD64 target:

```text
build=linux/amd64
build_os=linux
build_arch=amd64
build_variant=
target=linux/amd64
target_os=linux
target_arch=amd64
target_variant=
```

Actual values depend on the builder. Notably, on an ARM64 laptop using a remote AMD64 builder, `build_arch` can be `amd64` rather than the laptop's `arm64`.

When running `docker run`, the image must be compatible with the Docker daemon running the container. With default builds in a local environment, the platform usually matches; if a remote builder makes a different choice, inspect it.

### 6.3. Build AMD64 or ARM64 separately

Example:

```bash
docker buildx build --platform linux/amd64 \
  --progress=plain --load -t platform-lab:amd64 .
```

Or:

```bash
docker buildx build --platform linux/arm64 \
  --progress=plain --load -t platform-lab:arm64 .
```

After building and loading successfully, inspect metadata:

```bash
docker image inspect platform-lab:amd64 \
  --format 'os={{.Os}} arch={{.Architecture}} variant={{.Variant}}'
```

**It is not mandatory to run both images on one host.** An AMD64 host cannot run an ARM64 image by default without compatible emulation/platform support, even if you built and loaded that image. To run an image whose target differs from the host, you must have suitable runtime support or test on a matching native host.

Two distinct tags are used in the example to prevent loading the second variant from overwriting the first variant's tag reference in an image store that only supports one platform per tag.

### 6.4. Observing the difference between build platform and target platform

If you are on an AMD64 worker building a `linux/arm64` image, `/platform.txt` generated in the metadata stage may show:

```text
build=linux/amd64
...
target=linux/arm64
target_os=linux
target_arch=arm64
```

You **performed the metadata-generation work on AMD64** yet **packaged the runtime base for ARM64**. This demonstrates that cross-platform builds do not require every `RUN` in every stage to execute target-platform programs.

Note that succeeding in this lab **does not prove a project with native dependencies has been cross-compiled correctly**. Text files have no CPU architecture requirements; binaries do.

### 6.5. Clean up lab data

Once finished and certain no containers are using the test images:

```bash
docker image rm \
  platform-lab:native \
  platform-lab:amd64 \
  platform-lab:arm64
```

Omit any tags you did not create or already removed. Do not run global prune commands just to wrap up a lab; doing so can affect images/caches used by other projects.

## 7. Real-World Example: Cross-Compiling a Go App with TARGETOS and TARGETARCH

Suppose a Go project has `go.mod`, `go.sum`, and application code at `./cmd/server`. A multi-stage Dockerfile can be written as:

```dockerfile
# syntax=docker/dockerfile:1

# Compilation tools run on the BuildKit worker's platform.
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .

# Must be declared inside the stage so RUN sees these values.
ARG TARGETOS
ARG TARGETARCH

RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

# Runtime image automatically selects variant by target platform.
FROM alpine:3.21 AS runtime
COPY --from=build --chmod=0555 /out/server /usr/local/bin/server

USER 65532:65532
ENTRYPOINT ["/usr/local/bin/server"]
```

### Step-by-step analysis

- `FROM --platform=$BUILDPLATFORM golang...`: pulls the image containing the Go toolchain running natively on the worker—for example, the AMD64 compiler if the builder is AMD64.
- `ARG TARGETOS` and `ARG TARGETARCH`: allow `RUN` to use the target BuildKit resolved from `--platform`.
- `GOOS=$TARGETOS GOARCH=$TARGETARCH`: tells the Go compiler to emit a binary for the target.
- `CGO_ENABLED=0`: reduces native dependencies in many pure Go projects, **without guaranteeing compatibility for every application**; parts using CGO/C often need separate target toolchains and libraries.
- `COPY --from=build`: transfers only the compiled binary into the runtime image, leaving behind the entire toolchain and source code.
- `FROM alpine:3.21` does not lock AMD64/ARM64, allowing the builder to pick the matching base filesystem for each target.
- `USER 65532:65532` reduces execution privileges; the application must still be granted appropriate permissions for any files/volumes it uses.

If the application needs HTTPS, CA certificates, timezone data, or dynamic libraries, the runtime stage must include the right components. **Do not assume a minimal Alpine image already contains every dependency.** Adding `RUN apk add ...` in a runtime stage targeting a different architecture from the worker may require emulation or a native target node; an alternative is preparing dependencies using an appropriate strategy before moving them to runtime.

### Build for a local single platform

```bash
docker buildx build \
  --platform linux/amd64 \
  --load -t example-go-service:amd64 .
```

The example only runs when the Go project structure matches assumptions, the builder can build, and local output is supported.

### Multi-platform build and publishing via registry

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/server:1.0.0 \
  --push .
```

This is illustrative syntax; the registry must be real, you need login/push permissions, and the builder must support the targets. Buildx can produce images for both architectures and publish an **image index/manifest list** pointing to each variant. Deployment hosts then pull the matching variant.

**Important:** `--platform` does not automatically cross-compile Go code. If you omit `GOOS`/`GOARCH` and the compiler still emits a binary for the build platform, the target image can end up holding a wrong-architecture binary. Also evaluate CGO dependencies, assembly, prebuilt binaries, and scripts in use.

## 8. TARGETVARIANT and Architectures Requiring Special Handling

`TARGETARCH` is typically sufficient for `amd64` and `arm64` in many Go projects. However, some ecosystems require more specific information.

For example, when building for target:

```bash
docker buildx build --platform linux/arm/v7 ...
```

BuildKit can provide:

```text
TARGETOS=linux
TARGETARCH=arm
TARGETVARIANT=v7
```

In Go, the `GOARM` variable may need to be set based on the ARM32 variant. However, **do not mechanically assign the string `v7` to `GOARM`** because Go has its own format and support rules. Convert according to toolchain conventions—for example, extracting the appropriate number after verifying target support.

Similarly:

- C/C++ compilers may require triplets such as `aarch64-linux-gnu` or `x86_64-linux-gnu`.
- A package manager may use architecture names different from Docker.
- External prebuilt binaries may name files using `x86_64`, `aarch64`, or `armv7` instead of `amd64`/`arm64`/`arm/v7`.

**The right goal** is an explicit mapping function/table from Docker platform to the target accepted by the compiler and package manager, paired with testing the produced binary on the corresponding platform.

### Example logic for selecting prebuilt artifacts

```sh
case "$TARGETARCH" in
  amd64) artifact_arch="x86_64" ;;
  arm64) artifact_arch="aarch64" ;;
  *) echo "Unsupported TARGETARCH=$TARGETARCH" >&2; exit 1 ;;
esac

echo "Selected artifact architecture: $artifact_arch"
```

This is a **mapping pattern**, and does not verify download URLs or artifact signatures on its own. When applying it to a real product, check exact platform naming, checksums, versions, and release origins.

## 9. `--platform` in Build Commands, Dockerfiles, and at Runtime Differ

These three places have different meanings:

| Location | Example | Meaning |
| --- | --- | --- |
| **Buildx CLI** | `docker buildx build --platform linux/arm64` | Instructs the builder to produce the resulting image for ARM64 |
| **Dockerfile stage** | `FROM --platform=$BUILDPLATFORM ...` | Selects the image platform for that specific stage; commonly used for compilers |
| **Docker CLI Runtime** | `docker run --platform linux/arm64 IMAGE` | Requests Docker to select/run the ARM64 variant, **does not install an emulator** |
| **Compose build** | `build.platforms: [linux/amd64, linux/arm64]` | Requests build platforms where Compose configuration supports it |
| **Compose runtime** | `platform: linux/arm64` | Selects platform for the service container; does not fix binaries inside the image |

Illustrative Compose example:

```yaml
services:
  api:
    image: registry.example.com/team/server:1.0.0
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
```

In real Compose usage, consider the Compose version, selected builder, export/push mechanism, registry permissions, and rules combining `build.platforms` with `platform`. **Do not assume `docker compose up --build` on a single-platform laptop will deploy two container versions simultaneously.** Multi-platform builds create multiple variants of an image; running a service still selects one suitable variant.

A fixed runtime setting `platform: linux/amd64` may fail on an ARM64 host without emulation support.

## 10. How Are Multi-Platform Image Results Stored and Distributed?

When running:

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/server:1.0.0 --push .
```

The result is typically an **OCI image index or Docker manifest list** containing entries for each platform, each pointing to its corresponding manifest and layers.

```mermaid
flowchart TD
    T["Tag: team/server:1.0.0"] --> I["Image index / manifest list"]
    I --> A["linux/amd64 manifest"]
    I --> B["linux/arm64 manifest"]
    A --> LA["AMD64 config + layers"]
    B --> LB["ARM64 config + layers"]
    H1["AMD64 Host"] -->|"docker pull"| A
    H2["ARM64 Host"] -->|"docker pull"| B
```

**One tag does not mean every host receives the same binary.** The index points to appropriate images for each platform, and the registry/client picks the variant based on the pull request.

### Inspecting the pushed image index

```bash
docker buildx imagetools inspect registry.example.com/team/server:1.0.0
```

This tool inspects manifest metadata in the registry if access is permitted. Confirm the index contains `linux/amd64`, `linux/arm64`, and their corresponding digests. Output may also contain auxiliary manifests such as attestations depending on the build workflow.

### `--load` is not the default choice for every multi-platform build

`--load` requests exporting the image into Docker Engine's image store. With traditional image stores, loading **a multi-platform image index** may be unsupported; support also depends on the driver/image store and Docker version. Labs typically use `--load` for **a single platform** so `docker run` can verify it easily.

For releasing multiple platforms, `--push` to an appropriate registry is usually the clear choice. Containerd-backed image stores may support storing image indexes better, but do not assume every environment shares the same setup.

### `docker image inspect` and `imagetools inspect` differ

- `docker image inspect IMAGE` queries image metadata in the current daemon's image store, for platforms already present locally.
- `docker buildx imagetools inspect IMAGE` inspects manifests/indexes in a registry for an accessible reference.
- `docker image ls` shows only local images/tags; it does not confirm a multi-platform image pushed all variants.

In CI, a "successful build" must be accompanied by **checking the actual output at the release destination**.

## 11. Cache, Builder Instances, and Platform Selection

Buildx uses a **builder instance** comprising one or more BuildKit nodes. Two builds with the same Dockerfile but different target platforms can produce different cache results because operations depend on OS/architecture.

Example:

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
RUN echo "$TARGETOS/$TARGETARCH"
```

If the target changes from `linux/amd64` to `linux/arm64`, the `TARGETARCH` value used in `RUN` changes; the corresponding step must be evaluated for the new platform, even though the compiler stage still runs natively on the builder.

However, BuildKit can share caches for steps that are **truly target-independent**. For instance, downloading a source archive and certain shared metadata can be reused, whereas compiling binaries must produce distinct outputs per target.

**Do not assume:**

- All caches for AMD64 and ARM64 are always completely isolated.
- All operations using different `--platform` values can share caches.
- Changing `TARGETARCH` via `--build-arg` is equivalent to building for the right platform.
- A fresh CI builder has all of a laptop's caches.

The right approach is using `--platform` to specify the target, observing `docker buildx build --progress=plain`, and configuring `--cache-to`/`--cache-from` when sharing caches between runners.

### Why shouldn't you pass TARGETARCH manually to "simulate" a platform?

`TARGETARCH` is an **automatic** ARG that BuildKit binds to the target platform. Intentionally overriding or fabricating a value that mismatches `--platform` can yield a binary whose architecture disagrees with the runtime image config/layers. To select a target, use **`--platform`**; to compile, use the `TARGETOS`/`TARGETARCH` values consumed inside the stage.

## 12. Conditions for Cross-Compilation to Actually Work

Having `ARG TARGETARCH` and `--platform` **is not enough**. Each project must evaluate:

**Compiler and toolchain.** The language must support cross-compiling for the target. Pure Go is usually straightforward; C/C++/Rust with native dependencies may require target toolchains, linkers, and separate package repositories.

**`RUN` steps in the target stage.** When a stage uses a default `FROM` for an ARM64 target and runs `RUN` on an AMD64 builder, QEMU/binfmt or a native ARM64 node may be needed. Without it, you may hit `exec format error` before the application is even packaged.

**Libraries and dynamic loaders.** A cross-compiled binary may require `libc`, OpenSSL, or shared libraries matching the target. Do not take AMD64 libraries from the build stage and copy them into an ARM64 runtime.

**Runtime configuration data.** CA certificates, timezones, configs, file permissions, user/group IDs, and entrypoints must meet application requirements. A small image missing a dependency is still a non-working image.

**Testing on target.** Whenever possible, run smoke tests for each real platform or in an appropriate emulation environment. A successful build does not prove all syscalls, dependencies, and performance on the target are right.

### Inspecting binaries in artifacts

Depending on the base image and build system, tools such as `file`, `readelf`, or `objdump` can reveal binary architecture and required interpreters. These tools are not present in every minimal image; inspect inside the build stage or a trusted debug container, avoiding installing the entire toolchain into runtime just for inspection.

For Go, `go version -m /path/to/binary` can provide Go binary build info when the format supports it. Still combine this with live execution tests on the target platform.

## 13. Troubleshooting BUILDPLATFORM and TARGETPLATFORM Issues

```mermaid
flowchart TD
    A["Architecture error building/installing/running image"] --> B["Check docker buildx ls and --platform"]
    B --> C{"Where does the error occur?"}
    C -->|"RUN in Dockerfile"| D["Check platform of stage executing RUN"]
    C -->|"Copy/runtime binary"| E["Check GOOS/GOARCH and binary architecture"]
    C -->|"Pull base / manifest"| F["Check registry and whether image variant exists"]
    D --> G{"Target stage running on different-arch worker?"}
    G -->|"Yes"| H["QEMU/binfmt, native node, or cross-compile"]
    G -->|"No"| I["Inspect commands and dependencies in stage"]
    E --> J["Inspect dynamic loader, architecture, and libraries"]
    F --> K["Choose base/version with matching platform"]
    H --> L["Rebuild and test on target"]
    I --> L
    J --> L
    K --> L
```

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| `RUN echo "$TARGETARCH"` prints empty | `ARG TARGETARCH` not declared in stage | Add `ARG TARGETARCH` before `RUN` |
| `FROM --platform=$BUILDPLATFORM` succeeds yet runtime has wrong arch | Binary built for worker arch instead of target | Inspect compiler flags and binary configuration |
| `exec format error` in `RUN` | Worker is executing an unsupported target-arch binary | Check stage `FROM`, binfmt/QEMU, native nodes |
| `exec format error` on `docker run` | Image/binary mismatches CPU or runtime lacks emulation | Compare `image inspect`, host arch, binary type |
| `no match for platform in manifest` | Base image/tag does not provide target variant | Check base manifests and requested platform |
| `no such file or directory` even though binary exists | Missing loader/interpreter or bad shebang, not just bad path | Check linking, base runtime, and filesystem |
| `TARGETVARIANT` empty even with ARM64 selected | Many platforms do not provide a distinct visible variant | Check target platform and compiler conventions |
| AMD64 image works, ARM64 fails dependencies | Native packages, libraries/assets incompatible on target arch | Inspect target dependencies and test on ARM64 |
| Multi-platform `--load` fails | Current image store/exporter does not support multi-platform index | Use registry `--push` or build/load a single target |
| `docker image ls` missing image after Buildx | Separate driver does not auto-load output | Use `--load`/`--push` and check builder/context |
| CI result differs from laptop | Builder node, default platform, cache, Docker context differ | Specify `--platform`, builder, and provenance explicitly |
| Abnormally slow ARM64 build on AMD64 | Compiler/tools running via QEMU emulation | Use `FROM --platform=$BUILDPLATFORM` when cross-compiling, or native node |

### Short inspection command set

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect

# Inspect image loaded into current daemon.
docker image inspect IMAGE \
  --format 'os={{.Os}} arch={{.Architecture}} variant={{.Variant}}'

# Inspect platforms published in registry.
docker buildx imagetools inspect REGISTRY/REPOSITORY:TAG
```

Replace `IMAGE` and `REGISTRY/REPOSITORY:TAG` with real references. Do not assume a single `inspect` command suffices to prove runtime binaries and manifest metadata align: cross-check build outputs, stages, dependencies, and tests.

## 14. Security and Reproducibility in Multi-Platform Builds

A multi-platform image is **a set of variants**. Both individual variants and shared components must be controlled.

- **Pin base image and dependency sources:** tags can be reassigned. When traceable releases are needed, record digests of the image index and platform manifests, and follow an intentional security patching workflow.
- **Never download architecture-specific artifacts without verification:** every AMD64/ARM64 binary URL must have matching versions/checksums/signatures and a trusted origin.
- **Never place secrets in `ARG`/`ENV`:** use BuildKit `RUN --mount=type=secret` and proper CI permissions; never print secrets to logs or write them into layers.
- **Separate build stage and runtime stage:** copy only required binaries/artifacts with `COPY --from`, select a non-privileged user, and manage CAs/libraries properly.
- **Test each platform:** scan each variant for vulnerabilities since packages and binaries can differ, and run smoke/integration tests commensurate with risk.
- **Track provenance/SBOMs:** collect via organizational and builder mechanisms; check completeness after pushing the index rather than observing a single local image.
- **Restrict builder and cache permissions:** remote builders can access source, credentials, and registries; endpoint/cache access must be controlled.

**Do not use "the same tag" to assume all platforms share the exact same dependencies.** Base images for AMD64 and ARM64 can differ in components or how they were compiled despite sharing a tag name. Verify independently where appropriate.

## 15. Questions and Practical Exercises

**Exercise 1 – Build vs. target.** A CI worker runs `linux/amd64` yet builds with `--platform linux/arm64`. Predict `BUILDPLATFORM`, `TARGETPLATFORM`, `BUILDARCH`, and `TARGETARCH`. Why are they not identical?

**Exercise 2 – ARG scope.** Given Dockerfile:

```dockerfile
FROM --platform=$BUILDPLATFORM alpine:3.21
RUN echo "$TARGETARCH"
```

Why might it print an empty value? Fix the Dockerfile and explain why `FROM` can still use `BUILDPLATFORM`.

**Exercise 3 – Cross-compilation.** Why can `FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build` help avoid running the Go compiler through QEMU? Which variables/flags are needed to emit an ARM64 binary from an AMD64 builder?

**Exercise 4 – Runtime base.** A team hardcodes `FROM --platform=linux/amd64 alpine:3.21 AS runtime` in an image meant to be released for both AMD64 and ARM64. What is the risk? Suggest a fix.

**Exercise 5 – ARM32 variant.** When `TARGETPLATFORM=linux/arm/v7`, what are the typical values of `TARGETARCH` and `TARGETVARIANT`? Why might a compiler need extra mapping?

**Exercise 6 – Output.** Buildx builds both AMD64 and ARM64 successfully, yet `--load` reports an error. Does that prove the Dockerfile is wrong? How should a multi-platform image be exported and verified after release?

**Exercise 7 – Wrong binary.** A pipeline sets `--platform linux/arm64` yet copies a binary compiled on AMD64 in a step outside the Dockerfile. The ARM64 container hits `exec format error`. State how to fix and verify it.

**Exercise 8 – Cache.** Why can source download operations share caches while Go compilation steps for AMD64 and ARM64 produce different results? Does `--build-arg TARGETARCH=arm64` properly replace `--platform linux/arm64`?

### Guided answers

1. Typically `BUILDPLATFORM=linux/amd64`, `TARGETPLATFORM=linux/arm64`, `BUILDARCH=amd64`, `TARGETARCH=arm64`. The worker and target image are two distinct entities.
2. Automatic platform ARGs live in global scope; `ARG TARGETARCH` is needed inside the stage before `RUN`. `FROM` may reference global `BUILDPLATFORM`.
3. The compiler runs natively on AMD64; declare `ARG TARGETOS`/`ARG TARGETARCH` and run `GOOS=$TARGETOS GOARCH=$TARGETARCH` when the toolchain supports it, considering `CGO_ENABLED=0` for suitable projects.
4. Runtime gets locked to the wrong variant, potentially producing inconsistent images. Use `FROM alpine:3.21 AS runtime` so the builder selects by target.
5. Typically `TARGETARCH=arm`, `TARGETVARIANT=v7`; compilers/package managers have their own naming/versioning conventions, requiring mapping.
6. No. It may be due to the image store/exporter. Use `--push` to a multi-platform-capable registry and inspect with `docker buildx imagetools inspect`.
7. Recompile the binary for ARM64 via cross-compilation or a native ARM64 node, inspect file/linking, and test on an ARM64 runtime.
8. Cache depends on inputs; unchanged source can be reused, while compiling for `TARGETARCH` is a different transformation. No, `--platform` must be used for the formal target platform.

## Conclusion

**`BUILDPLATFORM` describes where the build work is executing; `TARGETPLATFORM` describes where the created image is meant to run.** `BUILDOS`, `BUILDARCH`, `TARGETOS`, `TARGETARCH`, and `TARGETVARIANT` help a Dockerfile choose toolchains, compile the right binaries, and handle dependencies for each architecture.

In a BuildKit Dockerfile, automatic variables can be used in `FROM` via global scope, but must be declared with `ARG` inside a stage when read by `RUN`. Use `FROM --platform=$BUILDPLATFORM` for compiler stages when cross-compiling, keep runtime stages on the default target, and transfer only artifacts built for the right platform. Finally, verify the image index, image configs, binaries, and actual behavior on each platform before releasing.

Done properly, Buildx lets a single Dockerfile workflow build and distribute images for multiple architectures, leverage caching effectively, reduce reliance on emulation, and increase deployment reliability.
