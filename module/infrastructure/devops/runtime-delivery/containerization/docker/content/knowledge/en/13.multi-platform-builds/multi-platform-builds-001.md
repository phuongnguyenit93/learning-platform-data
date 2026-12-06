# Distinguishing Operating System, CPU Architecture, and Platform Variants

A Docker image may run well on an Intel/AMD laptop yet fail immediately when moved to an ARM machine; another image built on Windows cannot run as a Linux container, even though the application name and Dockerfile look similar. The cause usually lies in the **platform**: the combination of **operating system (OS)**, **CPU architecture**, and sometimes **architecture variant**. These are distinct attributes, not three names for the same piece of information.

This lesson belongs to the **Multi-Platform Builds** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Understanding platforms helps you select the right Docker image/layers, design Dockerfiles and BuildKit/Buildx setups, deploy with Docker Engine or Compose, optimize cache/resources, and troubleshoot real-world issues such as `exec format error`, missing matching manifests, or incompatible binaries. This lesson focuses on the Docker/OCI image model, common Linux scenarios, and the differences to watch out for with Windows containers.

## 1. What Is a Platform? Three Components to Separate

A Docker platform string typically has the form:

```text
os/architecture[/variant]
```

Examples:

```text
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

| Component | Description | Examples | Question Answered |
| --- | --- | --- | --- |
| **OS** | The operating system the image/container is designed to use | `linux`, `windows` | Which system's API/kernel does the binary require? |
| **Architecture** | The primary CPU instruction set architecture of the binary | `amd64`, `arm64`, `arm`, `386` | Which CPU/ABI was the program compiled to target? |
| **Variant** | A variant within an architecture family, when needed to distinguish targets | `v6`, `v7` in the `arm` family | Within the same CPU family, which variant level is required? |

A platform is **not** a Linux distribution name (`debian`, `alpine`, `ubuntu`), a language version (`python:3.12`), or a chip manufacturer name (`Intel`, `AMD`, `Apple`). Those things can affect compatibility, but they do not replace the three components of a platform.

For example, `python:3.12-slim` and `python:3.12-alpine` can both provide a **`linux/amd64`** image. However, the first image is typically based on a glibc-style libc environment, whereas Alpine uses musl. **The same platform can still differ in library ABI and dependencies.**

### How to read a platform

```text
linux/arm/v7
  │    │   │
  │    │   └── variant: ARM v7
  │    └────── architecture: ARM 32-bit
  └─────────── OS: Linux
```

`linux/arm64` is an **ARM 64-bit** target, different from `linux/arm/v7`, which is **ARM 32-bit**. Some tools/registries may represent the ARM64 variant as `linux/arm64/v8`, but `linux/arm64` is commonly used when the variant does not need to be specified explicitly. **Do not assume that omitting a variant is always equivalent to any variant**, especially for 32-bit ARM.

## 2. OS: Linux Containers vs. Windows Containers

The **OS field** identifies the type of operating system environment required by the image. For example:

- `linux/amd64` uses Linux processes/binaries for AMD64.
- `windows/amd64` uses a Windows container environment for AMD64.
- They are **not equivalent**, even though both have the `amd64` architecture.

A Linux container running on macOS/Windows via Docker Desktop typically relies on a **Linux environment provided by Desktop**, such as a Linux VM. That does not turn a Linux image into a `darwin/arm64` or `windows/amd64` image. Docker Desktop can run Linux containers on Apple Silicon, but the selected image is still a **Linux** image.

For Windows containers, in addition to `os=windows` and `architecture=amd64`, **Windows kernel/base image version compatibility** is an important constraint. An OCI platform may include an optional field such as `os.version`, which can be used to select a matching manifest. Therefore, seeing the same `windows/amd64` string is not enough to conclude that a Windows image will run on every Windows host.

| Environment | Typical Image | Key Takeaway |
| --- | --- | --- |
| Linux Engine on an x86-64 machine | `linux/amd64` | Typically runs natively on the corresponding CPU |
| Linux Engine on ARM64 | `linux/arm64` | Typically runs natively; AMD64 images may require emulation |
| Docker Desktop on macOS ARM64 | Typically `linux/arm64` | Linux image runs inside a Linux environment; not a macOS binary |
| Docker Desktop on Windows in Linux containers mode | Typically `linux/amd64` on an x86-64 host | Linux kernel/runtime is managed by Desktop |
| Docker Engine in Windows containers mode | `windows/amd64` with a matching Windows base | Must consider Windows OS version/isolation compatibility |

**CPU emulation does not automatically turn a Linux binary into a Windows binary.** Using QEMU for a different Linux architecture does not resolve kernel API differences between Linux and Windows.

## 3. Architecture: CPU Instruction Set, Not Chip Brand

Common architecture names in the Docker/OCI ecosystem:

| Standard Architecture | Common Names Outside Docker | Notes |
| --- | --- | --- |
| `amd64` | x86-64, x64 | Includes x86-64 compatible AMD and Intel CPUs |
| `arm64` | AArch64 | ARM 64-bit, e.g., many cloud instances and Apple Silicon |
| `arm` | ARM 32-bit | Pay attention to variants such as `v6`, `v7` |
| `386` | x86 32-bit | Less supported in some modern images |
| `ppc64le` | PowerPC 64-bit little-endian | Depends on image/runtime support |
| `s390x` | IBM Z 64-bit | Depends on image/runtime support |
| `riscv64` | RISC-V 64-bit | Availability of images, builders, and runtimes must be verified |

When Docker uses `amd64`, it does **not** mean the image is only for CPUs manufactured by AMD. Intel x86-64 CPUs usually run it as well. Similarly, `arm64` is an architecture, not the name of a specific manufacturer.

An application containing only HTML or scripts still typically uses an **architecture-dependent runtime image**: the interpreter, shell, OpenSSL, libc, and other binaries in the base image have their own architecture. Therefore, you must not treat every Node.js/Python/Java image as "architecture independent" in the sense that the exact same filesystem can be used across all CPUs.

### CPU architecture and library ABI are two different axes

Suppose two images both state `linux/amd64`:

```text
python:3.12-slim     -> typically includes glibc and corresponding system packages
python:3.12-alpine   -> uses musl libc
```

A Python native extension built for glibc may not run directly on musl even though the CPU architecture is identical. Similarly, programs using a dynamic loader, OpenSSL ABI, JNI, or C++ runtime must have the appropriate libraries.

**Rule:** Having the right platform is a necessary condition for selecting an image/binary, **not sufficient** to prove that all native dependencies are compatible.

## 4. Variant: Why Is `arm/v7` Not the Same as `arm64`?

**Variant** clarifies the architecture variant when a single `architecture` value covers multiple CPU levels. A common case is the 32-bit `arm` family:

```text
linux/arm/v6
linux/arm/v7
```

An image for ARMv7 may use instructions unsupported by an ARMv6 CPU. When using 32-bit ARM devices, you must check support across hardware, kernel, runtime, and image manifests.

In the ARM64 family, `arm64` is usually sufficient for many environments. Some OCI metadata may include the `v8` variant. Do not **invent variants** or write `linux/arm/v8` to mean 64-bit ARM; the proper 64-bit architecture in Docker is `arm64`.

**Variant is also not a complete list of CPU features.** For example, two `amd64` CPUs may differ in AVX, AVX2, AVX-512, or microarchitecture levels. A binary compiled with optimization flags requiring newer instructions can still fail with `Illegal instruction` on older CPUs, even if the image says `linux/amd64`.

In Go, levels such as `GOAMD64=v2`, `v3`, `v4` relate to the minimum ISA target at compile time. The OCI platform `linux/amd64` **does not automatically certify** that every AMD64 CPU supports binaries built for a higher ISA level. You must verify actual hardware and design appropriate fallbacks/targets.

## 5. How Do Multi-Platform Images Work Using Manifests/Indexes?

An **image tag** can reference:

1. **A single-platform manifest**, e.g., only `linux/amd64`.
2. **An OCI image index or Docker manifest list** containing descriptors pointing to multiple platform manifests, e.g., `linux/amd64` and `linux/arm64`.

```mermaid
flowchart TD
    T["Tag: registry.example.com/team/api:1.0"] --> I["OCI image index / manifest list"]
    I --> A["Manifest linux/amd64"]
    I --> B["Manifest linux/arm64"]
    I --> C["Manifest linux/arm/v7 (if present)"]
    A --> AC["AMD64 Config"]
    A --> AL["AMD64 Layers"]
    B --> BC["ARM64 Config"]
    B --> BL["ARM64 Layers"]
    C --> CC["ARMv7 Config"]
    C --> CL["ARMv7 Layers"]
```

When pulling a multi-platform reference, the Docker Engine/registry client can **select the manifest matching the OS/architecture/variant** of the execution environment or the specified platform. Users still see the same tag name, yet the images used on two machines may contain **different binaries and layers**.

Points not to confuse:

- **Tag** can be updated to point to a new index/manifest.
- **Index digest** is the digest of the index; different from each child manifest digest.
- **Manifest digest** is the digest of a single-platform manifest; different from **config digest/image ID**.
- **Image config** contains configuration/history and filesystem DiffIDs for the selected image variant.
- Layer blobs for each architecture are usually different if they contain native binaries; some architecture-independent data layers may be shared if their content is identical.
- An image index may contain additional descriptors for auxiliary artifacts such as attestations; some tools display `unknown/unknown` entries, which are **not application execution platforms**.

**The same tag does not guarantee two machines are running the exact same config/layer artifacts.** When investigating an issue that only occurs on ARM, record the index digest, the selected manifest, and the platform.

## 6. Observing Platforms from the Docker CLI

### 6.1. Identifying the connected Engine environment

```bash
docker context show
docker version
docker info
```

A Docker context can point to a local or remote Engine. The architecture of the laptop you are using **is not necessarily the architecture of the Engine** executing containers.

With a Docker CLI/Engine supporting Go templates:

```bash
docker version --format \
  'server_os={{.Server.Os}} server_arch={{.Server.Arch}}'
```

Server info is a starting point for understanding runtime capabilities. Architecture values reported by the system may appear under different aliases, such as `x86_64` vs. `amd64`; normalize to the platform names used by Docker/OCI when comparing.

### 6.2. Inspecting a specific image present in the local Engine

```bash
docker image inspect --format \
  'os={{.Os}} arch={{.Architecture}} variant={{.Variant}}' \
  alpine:3.21
```

This command requires `alpine:3.21` to already exist locally; if not, it can be pulled from an authorized source:

```bash
docker pull alpine:3.21
```

`docker image inspect` typically shows **the image/platform in the local image store**; behavior with indexes and multiple local variants depends on the Docker Engine and image store. It is not the only way to list **all** platforms of a tag on a registry.

### 6.3. Viewing artifact platforms on a registry

If Buildx and registry access are available:

```bash
docker buildx imagetools inspect alpine:3.21
```

This tool can show the media type, digest, and list of manifests/platforms for a registry reference. When raw data is needed:

```bash
docker buildx imagetools inspect --raw alpine:3.21
```

**Note:** output depends on the registry, media type, and tool version; it may include descriptors that are not runnable images. Do not conclude a platform is supported simply because a tag exists.

### 6.4. Is `uname -m` the final answer?

```bash
uname -m
```

`uname -m` reports the machine/kernel architecture from the perspective of the execution environment, which can be affected by a VM or emulation. It **does not prove which manifests a multi-platform image contains**, nor does it replace image metadata. Likewise, checking only the host's architecture does not prove the binary inside the image was built for the right platform.

You should cross-check the **Engine platform**, **image manifest**, **image config**, and **actual binary**.

## 7. Specifying Platform at Pull and Run Time

Docker supports requesting a platform when operating on multi-platform images:

```bash
docker pull --platform linux/amd64 alpine:3.21
docker pull --platform linux/arm64 alpine:3.21
```

In some image store configurations, storing multiple variants of the same tag locally has limitations. Consecutive commands do not necessarily prove the Engine is keeping both variants simultaneously under the same tag. When verifying, check the image store/Engine version and the specific image being used.

You can specify it at runtime:

```bash
docker run --rm --platform linux/amd64 alpine:3.21 uname -m
```

**However, `--platform` is not a CPU emulator.** If the host runs ARM64 and lacks suitable AMD64 emulation, the command above may fail even though the AMD64 image was pulled. Conversely, if the runtime has QEMU/binfmt or another compatibility mechanism, the image may run under emulation, though usually slower than running natively.

On a Linux AMD64 host, requesting `linux/amd64` is typically the native case. On ARM64, requesting `linux/arm64` is typically the native case. If the image **lacks a manifest** for the requested platform, an error may appear right at the pull stage.

**Do not use `--platform linux/amd64` as a fix for every ARM error.** That only changes the selected platform; it does not fix native dependencies, missing CPU instructions, Linux/Windows kernel differences, or application logic.

## 8. Build Platform and Target Platform in BuildKit

In multi-platform builds, you must separate:

- **Build platform:** the platform where the builder actually executes the build instructions.
- **Target platform:** the platform the final image is created to run on.

For example, a CI runner is Linux AMD64, but needs to build a Linux ARM64 image:

```text
Build platform  = linux/amd64
Target platform = linux/arm64
```

BuildKit's Dockerfile frontend supports automatic build arguments such as:

| Variable | Meaning |
| --- | --- |
| `BUILDPLATFORM` | OS/architecture/variant of the selected build environment |
| `BUILDOS` | OS of the build platform |
| `BUILDARCH` | Architecture of the build platform |
| `BUILDVARIANT` | Variant of the build platform, if any |
| `TARGETPLATFORM` | Full target platform |
| `TARGETOS` | Target OS |
| `TARGETARCH` | Target architecture |
| `TARGETVARIANT` | Target variant, if any |

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build

ARG TARGETOS
ARG TARGETARCH

RUN echo "target=$TARGETOS/$TARGETARCH"
```

`FROM --platform=$BUILDPLATFORM` requests the **build stage** base image to match the builder environment, allowing tools like the Go compiler to run natively instead of under emulation. `TARGETOS`/`TARGETARCH` specify the target for which the compiler will emit the binary.

These platform variables are provided by BuildKit in the **global scope**, but to use them inside a stage's `RUN` instruction, you must declare the corresponding `ARG` in that stage. Using a global variable in `FROM` is different from it automatically existing as an environment variable in every `RUN`.

### `FROM --platform=$BUILDPLATFORM` vs. pinning a fixed architecture

Avoid writing:

```dockerfile
# Example unsuitable if you want a multi-platform final image:
FROM --platform=linux/amd64 alpine:3.21
```

in the **final runtime** stage and then expecting `--platform linux/amd64,linux/arm64` to produce proper ARM64 images. Hardcoding the base image platform in the final stage can defeat the purpose of a multi-platform build or trigger tool warnings.

In many cases, let the runtime stage use the **default target platform**, and only use `--platform=$BUILDPLATFORM` for the build-tool stage when an appropriate cross-compilation strategy is in place.

## 9. Three Multi-Platform Build Strategies

Buildx can build multiple platforms in different ways:

| Strategy | How It Works | Pros | Limitations |
| --- | --- | --- | --- |
| **Emulation** | Uses QEMU/binfmt or similar mechanisms to execute binaries of another CPU | Convenient with standard Dockerfiles that use `RUN` | Compute-heavy `RUN`/native compilation can be slow and fail |
| **Multiple native builder nodes** | Uses machines/nodes of different architectures within the same builder | Native build/testing for each platform | Requires managing infrastructure, connectivity, cache, and permissions |
| **Cross-compilation** | Toolchain runs on the build platform and outputs binaries for the target platform | Usually efficient for Go/Rust/C/C++ when toolchains and dependencies support it | Requires configuring compiler, libc, CGO/native libs, and testing the target binary |

### 9.1. Emulation is not fully equivalent to native execution

A Dockerfile containing `RUN apk add ...`, `RUN pip install ...`, or `RUN make ...` in an ARM64 stage can execute via emulation on an AMD64 builder if the environment has the appropriate support installed. However, speed, syscall compatibility, native extensions, and benchmark measurements must be taken into account.

Do not assume every machine with Docker Desktop or Buildx supports every architecture; check:

```bash
docker buildx ls
docker buildx inspect --bootstrap
```

Buildx output typically lists the platforms the builder reports it can handle. **That list does not guarantee a specific build will always succeed** or that tests have run properly on native hardware.

### 9.2. Multiple native nodes

In larger CI systems, a builder can include both a Linux AMD64 node and a Linux ARM64 node. Buildx dispatches matching work to each node according to the builder/driver configuration.

Issues to manage include: registry credentials, shared cache, build context synchronization, network configuration, package availability, and result testing. Do not add production nodes to an experimental builder without proper authorization and procedures.

### 9.3. Cross-compilation

For Go without cgo, the `GOOS`/`GOARCH` environment variables allow compiling for another platform:

```bash
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 go build -o app-arm64 .
```

The command above is an example run in an environment that already has Go and valid source code, **not a Dockerfile**. For applications using cgo or dynamically linked libraries, you must provide a cross-compiler and a compatible set of target libraries. Setting `GOARCH` alone does not prepare all native dependencies.

**Successful cross-compilation does not replace runtime testing** on the target machine/device, especially when architecture, syscalls, crypto, filesystem, and concurrency differ.

## 10. Hands-On: Creating an Image for AMD64 and ARM64 with Go + Buildx

This lab uses a small Go program relying solely on the standard library to minimize native dependencies. The build stage runs on `BUILDPLATFORM`; the binary is compiled for `TARGETOS`/`TARGETARCH`; the final stage uses `scratch` to demonstrate a toolchain-independent runtime image.

**Prerequisites:** Docker Engine or Docker Desktop running Linux containers, Docker CLI with Buildx, access to `golang:1.24-alpine`, and a dedicated working directory. This lab does not require Go to be installed on the host because the toolchain runs inside the build-stage image. Commands in the examples use Bash/sh multiline continuation syntax.

### Step 1 — Create three files

Structure:

```text
platform-lab/
├── Dockerfile
├── go.mod
└── main.go
```

File `go.mod`:

```go
module example.com/platform-lab

go 1.24
```

File `main.go`:

```go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("hello from %s/%s\n", runtime.GOOS, runtime.GOARCH)
}
```

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

COPY go.mod ./
COPY main.go ./

ARG TARGETOS
ARG TARGETARCH

RUN CGO_ENABLED=0 GOOS="$TARGETOS" GOARCH="$TARGETARCH" \
    go build -trimpath -o /out/platform-lab .

FROM scratch AS runtime
COPY --from=build /out/platform-lab /platform-lab

USER 65532:65532
ENTRYPOINT ["/platform-lab"]
```

Explanation:

1. `FROM --platform=$BUILDPLATFORM` selects a Go toolchain that runs on the builder.
2. `ARG TARGETOS`/`ARG TARGETARCH` read the per-build target provided by BuildKit.
3. `CGO_ENABLED=0` is used for a pure Go example without dynamic C library dependencies.
4. `GOOS`/`GOARCH` produce a binary for the target platform.
5. The `scratch` stage has no shell/package manager, containing only the `COPY`ed binary.
6. `USER` runs with numeric UID/GID, requiring no named user entry in `/etc/passwd`.

**Limitations:** This example makes no HTTPS calls and needs no CA certificates, timezone data, or fonts. A real service may require those files or a different runtime base. `scratch` does not automatically make an image secure if the binary has bugs or the pipeline fails to ensure provenance.

### Step 2 — Check the builder first

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
```

Review the platforms advertised by the builder and confirm the currently selected builder is active. If multiple builders exist, you can specify `--builder BUILDER_NAME` per command instead of changing the default builder. Do not modify permissions or add QEMU on a shared machine without administrative rights.

### Step 3 — Build a single platform to test locally

Example creating the AMD64 build:

```bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  -t platform-lab:amd64 .
```

`--load` puts the output image into the local Docker image store in configurations that support single-platform images. Inspect metadata:

```bash
docker image inspect --format \
  'os={{.Os}} arch={{.Architecture}}' \
  platform-lab:amd64
```

If the Engine is actually Linux AMD64, run:

```bash
docker run --rm platform-lab:amd64
```

Expected output:

```text
hello from linux/amd64
```

If the Engine is ARM64 and **does not support running AMD64 via emulation**, do not try to run this image. Replace `--platform linux/amd64` with `--platform linux/arm64`, change the tag to `platform-lab:arm64`, and run the ARM64 build on the ARM64 Engine. In this exercise, **cross-building does not require running the target binary in the build stage** because the Go compiler runs on the build platform.

### Step 4 — Build and push a multi-platform image

To output **a single tag** with two platforms, you need a registry with push access and a supporting builder/exporter:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/platform-lab:1.0 .
```

`registry.example.com/team/platform-lab:1.0` is a placeholder, **not a default address you can push to**. Replace it with an actual authorized repository, log in to the registry, and push only as part of an appropriate release workflow.

When successful, the registry typically stores an OCI image index or Docker manifest list pointing to the two platform manifests. Inspect:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/platform-lab:1.0
```

Look for both `linux/amd64` and `linux/arm64` platforms along with their corresponding digests. Buildx/registries may attach attestation descriptors (`unknown/unknown`); do not count them as runnable images.

**Why not just use `--load` when building two platforms?** With the traditional Docker image store, `--load` for a multi-platform image is not supported the way `--push` is. Some Docker versions/configurations with the containerd image store can support a multi-platform local store. Therefore, `--push` is the common choice for sharing multi-platform images via a registry, while `--load` capability depends on the environment.

### Step 5 — Verify on both runtime environments

On an authorized AMD64 Engine:

```bash
docker run --rm \
  --platform linux/amd64 \
  registry.example.com/team/platform-lab:1.0
```

On an authorized ARM64 Engine:

```bash
docker run --rm \
  --platform linux/arm64 \
  registry.example.com/team/platform-lab:1.0
```

Replace the sample registry reference before executing. The two environments are expected to print `hello from linux/amd64` and `hello from linux/arm64`, respectively. This is the actual per-platform runtime test; inspecting the manifest alone does not prove the application works.

### Step 6 — Local cleanup

```bash
docker image rm platform-lab:amd64
```

Remove only the local tags created during the exercise. If you created `platform-lab:arm64`, you can remove that tag intentionally as well. **Do not delete registry repositories or pushed digests** just to clean up a lab when the artifacts might still be used by others.

## 11. Docker Compose and Platform

In Compose, a service can request a platform for its image/container:

```yaml
services:
  api:
    image: example/api:1.0
    platform: linux/amd64
```

`platform` here is a request to select the image/platform to run the `api` service when the Engine supports it. It does not install an emulator and does not automatically recompile the application binary.

For a service with a build configuration, Compose can also specify target platforms supported by the Compose/Buildx version:

```yaml
services:
  api:
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
    image: example/api:1.0
```

This is a configuration example; successfully building/pushing a multi-platform image still requires an appropriate builder, output/registry, and permissions. `services.api.platform` (runtime platform) and `services.api.build.platforms` (build-time platforms) have different scopes. When combining them, ensure the runtime target fits within the build target set requested by Compose.

Verify the resolved configuration:

```bash
docker compose config
```

If you only change `platform` or the image tag in Compose and then run `docker compose restart`, the existing container is not automatically recreated for the new platform. You need an appropriate `docker compose up`/recreate workflow and must verify the actual image running after deployment.

## 12. Common Errors When Choosing the Wrong OS/Architecture/Variant

| Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Image/tag does not contain a matching ARM64 manifest | Run `docker buildx imagetools inspect`, pick a suitable tag or build ARM64 |
| `exec format error` | Binary/entrypoint has wrong architecture, no emulation, or script/shebang error | Inspect platform, check binary and entrypoint; check CRLF/shebang |
| `Illegal instruction` | Binary uses CPU instructions unsupported even on the same `amd64` | Check compiler flags, CPU features, and ISA level |
| `standard_init_linux.go`/runtime cannot execute binary | Platform, path, permission, or executable error | Read root error, inspect file/format/permissions |
| Binary exists on disk but reports `no such file or directory` | May be missing ELF interpreter/dynamic loader or dependency | Check dynamic libraries, libc, architecture |
| ARM64 image builds fine but fails to run on AMD64 host | Cross-build succeeded; host lacks compatible runtime | Test on native ARM64 or enable approved emulation |
| `--platform linux/arm64` used, but Dockerfile still emits AMD64 binary | Toolchain defaults to BUILDARCH instead of using TARGETARCH | Inspect Dockerfile, `TARGETOS/TARGETARCH` vars, and binary |
| Multi-platform build is very slow | `RUN` is executing under QEMU, native compile via emulation | Cross-compile or use multi-node native builders |
| `--load` reports multi-platform unsupported | Image store/exporter does not support multiple platforms simultaneously | Use `--push` or a supporting image store |
| Buildx reports platform supported, yet runtime test fails | Platform list does not prove dependencies/application are compatible | Run tests on every target platform |
| Same tag behaves differently on two servers | Tag points to multi-platform index or digest/tag changed | Record index digest, manifest digest, image ID, and platform |
| Linux image fails to run in Windows containers mode | Wrong OS family/kernel API | Switch to proper mode or use a compatible Windows image |
| Windows image fails even though both are `windows/amd64` | Base image and Windows kernel version mismatch | Check `os.version`, isolation mode, and support matrix |
| Native library fails on Alpine | Same arch, but musl/glibc/ABI mismatch | Use compatible dependencies or a glibc base |
| Docker Desktop warns about running AMD64 image on ARM64 | Runtime is using emulation or wrong variant selected | Use ARM64 image when available; measure emulation impact |
| `COPY --from` brings binary with wrong architecture | Build stage emitted binary for build host instead of target | Separate build/target platforms, configure compiler, and test file |

### Layered investigation workflow

When a container fails to run on another machine, do not randomly change `--platform`. Investigate in order:

1. **Engine:** `docker context show`, Docker version/info; is the Engine running Linux or Windows, and what CPU architecture?
2. **Registry:** Does the image tag point to a manifest or an index? Does it contain the desired platform?
3. **Local image:** What OS/architecture/variant does `docker image inspect` report?
4. **Dockerfile:** Do build/runtime stages use `BUILDPLATFORM` or `TARGETPLATFORM`? Have target variables been declared and passed to the compiler?
5. **Executable:** Use `file`, `readelf`, `ldd` in an appropriate debug environment to inspect architecture, loader, and dynamic libraries. Minimal images may lack these commands.
6. **Runtime:** Is the machine running natively, is emulation configured, and are there CPU ISA constraints?
7. **Integration:** Run smoke tests and verify logs, DNS/TLS, filesystem, user, and dependencies on each platform.

When an image has no shell, you can use Docker Engine logs/inspect/top, dedicated debug tools, or inspect the artifact in the build environment. Do not install extra packages into production containers by default or use privileged access to debug.

## 13. Impact on Cache, Size, and Build Optimization

Multi-platform builds can produce **different filesystem layers** for each architecture, especially when containing native binaries. This affects registry storage, push/pull time, and cache.

Key points:

- A cache for `linux/amd64` does not automatically prove the `linux/arm64` result is equivalent. The builder evaluates inputs, platform, and dependencies according to its cache mechanism.
- Cross-compilation lets tool stages run natively on the builder, potentially reducing QEMU emulation overhead in `RUN` steps.
- You can export/import BuildKit cache via a registry or CI cache backend, but consider separating by platform/branch when needed and protecting write permissions.
- Layers containing architecture-independent files can be identical and shared by digest; layers containing binaries typically differ.
- An **image index digest** represents the multi-manifest structure; updating only the ARM64 image still changes the index digest.
- The image size pulled by a single machine can differ from the **total multi-platform artifact size** in the registry.
- Do not compare cold build times alone; evaluate cache hits, emulation/native speed, push/pull duration, and result correctness.

For example, a Go service with the same source and image tag built for `amd64`/`arm64` can produce **two different binaries**, even though the application interface and expected behavior are identical. Therefore, testing and artifact management must be done per platform, not just by tag name.

## 14. Supply Chain Security and Multi-Platform Testing

Releasing multi-platform images increases **the number of artifacts to verify**: typically one index and multiple manifests/configs/layers per OS/architecture.

Security checklist:

| Check | Why It Is Necessary |
| --- | --- |
| Pin base images/digests from trusted sources | Avoid uncontrolled dependency changes |
| Verify base images have manifests for each platform | Avoid unexpected fallbacks or broken builds |
| Lock dependencies and native packages per architecture | Reduce ABI mismatches and vulnerabilities |
| Scan CVEs for every image manifest/platform | Package versions and libraries can differ |
| Generate SBOM and provenance attached to the right artifacts | Trace differences across variants |
| Verify signatures/attestations according to policy | Do not rely solely on self-declared metadata |
| Run integration/smoke tests on real platforms when critical | Emulation does not replace all native testing |
| Restrict builder and registry permissions | Prevent untrusted pipelines from publishing bad variants |
| Avoid secrets in `ARG`/`ENV`/layers/cache | Multi-stage and multi-platform do not automatically scrub secrets |
| Record platform/digest in release records | Have evidence if a single architecture encounters a specific incident |

The same image tag might appear "clean" on AMD64 while ARM64 still contains different dependencies or remains unscanned. **Scanning one platform is not scanning all platforms.** Similarly, a signature on a single manifest has a different verification scope from checking the image index; policies must be designed around the exact signed artifact.

In operations, CPU/memory limits, user, capabilities, seccomp, network, and volumes belong to the container/runtime configuration; they do not automatically change just because an image uses `arm64` instead of `amd64`. However, resource consumption, performance, or how a library utilizes the CPU can vary by architecture, so separate measurement is still needed.

## 15. Pre-Release Checklist for Multi-Platform Images

1. **Explicitly list target OS/architecture/variant** based on deployment hosts.
2. **Verify base images and dependencies** support each platform.
3. **Choose a build strategy**: emulation, native builder nodes, or cross-compilation; document steps using `RUN`.
4. **Separate `BUILDPLATFORM` and `TARGETPLATFORM`** in the Dockerfile, declaring `ARG TARGETOS/TARGETARCH` in the right stage.
5. **Build images with Buildx** using `--platform` and the proper output (`--push` for multi-platform registries in standard workflows).
6. **Inspect the index/manifest** and confirm the actual list of platforms in the artifact.
7. **Run smoke/integration tests** on each platform or an approved equivalent environment.
8. **Evaluate ABI, libc, and CPU ISA** beyond just matching the platform string.
9. **Scan/SBOM/provenance** per relevant artifact; confirm signature/digest policies.
10. **Measure build/pull/startup/CPU/RAM** on target architectures.
11. **Record tag, index digest, manifest digests, and platforms** in the release record.
12. **Deploy and observe per architecture**, with the ability to roll back a faulty release.

## 16. Self-Check Questions

1. What three pieces of information does the `os/architecture[/variant]` string contain?
2. Why is `linux/amd64` different from `windows/amd64` even though both are AMD64?
3. How do `linux/arm/v7` and `linux/arm64` differ in architecture and bit width?
4. Why can Alpine and Debian slim share the same platform yet differ in native library compatibility?
5. Is `amd64` only for chips manufactured by AMD?
6. Why does the `linux/amd64` platform not guarantee that a binary using AVX-512 will run on every x86-64 CPU?
7. How does an OCI image index differ from a single-platform image manifest?
8. When a tag contains both `linux/amd64` and `linux/arm64`, which variant does Docker Engine select?
9. How do Image ID/config digest, manifest digest, and index digest differ?
10. Why might `docker image inspect` on a local Engine not show all platforms of a registry tag?
11. Does `docker pull --platform linux/amd64` pre-install QEMU to run AMD64 on ARM64?
12. How do `BUILDPLATFORM` and `TARGETPLATFORM` differ on an AMD64 runner building an ARM64 image?
13. Why must `ARG TARGETOS` and `ARG TARGETARCH` be declared inside a stage when used in `RUN`?
14. What is the purpose of `FROM --platform=$BUILDPLATFORM` in a Go cross-compilation stage?
15. What are the three common multi-platform build strategies, and what are the trade-offs of each?
16. Why might multi-platform `--load` fail on a traditional image store?
17. In Compose, how does a service's `platform` differ from `build.platforms`?
18. When encountering `exec format error`, what should be checked besides architecture?
19. Why does building and running successfully under emulation not replace testing on target hardware?
20. Why do scanning and releasing multi-platform images require managing digests/SBOMs per platform?

**Key takeaway:** A Docker platform is described by **OS, architecture, and when needed, variant**. `linux/amd64`, `linux/arm64`, and `linux/arm/v7` are distinct targets; **distro/libc/ABI and CPU instructions** introduce additional constraints beyond the platform string. An **image index/manifest list** lets one tag reference multiple image builds; Docker selects a manifest based on the environment or `--platform`. When building with BuildKit/Buildx, separate **build platform** from **target platform**, verify artifacts with `imagetools inspect`, test on each platform, and manage digests and supply chain evidence accordingly.
