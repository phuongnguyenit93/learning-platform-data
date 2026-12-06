# Emulation, Native Build Nodes, and Cross-Compilation

An image that runs on `linux/amd64` does not automatically run on `linux/arm64`. Containers share the kernel with the host, and machine programs inside the image must still be compatible with the **operating system and CPU architecture**. When you need to release the same application for x86-64 servers, ARM64 machines, and other environments, Docker Buildx/BuildKit supports building **multi-platform images**.

There are **three main strategies** for creating these variants:

1. **Emulation:** using QEMU and Linux binary recognition mechanisms to run programs from another architecture during the build.
2. **Multiple native builder nodes:** running each architecture on a worker with compatible hardware/kernel.
3. **Cross-compilation:** running the compiler on the build machine's architecture while configuring it to produce executables for the target architecture.

All three solve the same goal but differ in **where `RUN` commands execute**, **the architecture of the produced executables**, performance, dependency support, and infrastructure management overhead.

This lesson belongs to the **Multi-Platform Builds** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Learners connect knowledge of Docker Engine, Dockerfiles, BuildKit/Buildx, multi-stage builds, and registries to choose an appropriate build strategy, catch wrong-architecture bugs, verify artifacts, and build secure, resource-efficient pipelines.

## 1. First, Distinguish the Build Machine's Platform from the Image's Platform

Docker typically denotes a platform with the structure:

```text
OS/ARCH[/VARIANT]
```

Examples:

| Platform | Meaning |
| --- | --- |
| `linux/amd64` | Linux on the x86-64 (AMD64) architecture |
| `linux/arm64` | Linux on the 64-bit ARM architecture |
| `linux/arm/v7` | Linux on 32-bit ARM with variant v7 |
| `windows/amd64` | Windows container on the x86-64 architecture |

**`amd64` does not mean it only runs on AMD CPUs**; it is the name of the x86-64 architecture, which also applies to compatible Intel x86-64 CPUs. `arm64` differs from `arm/v7`; you cannot take an `arm64` binary and expect it to run on 32-bit ARM systems.

Two platforms to distinguish:

- **Build platform:** OS/CPU of the worker executing the build tools, e.g., `linux/amd64`.
- **Target platform:** OS/CPU that the output image and binary target, e.g., `linux/arm64`.

If the development machine is `amd64` and the product must run on `arm64`, these two values **differ**. If you use an ARM64 worker to build an ARM64 image, they can match.

```mermaid
flowchart TD
    A["Build request<br/>linux/amd64 + linux/arm64"] --> B{"Execution strategy"}
    B --> C["QEMU<br/>run ARM64 commands on AMD64 host"]
    B --> D["Native nodes<br/>AMD64 worker + ARM64 worker"]
    B --> E["Cross-compile<br/>AMD64 compiler emits ARM64 binary"]
    C --> F["linux/amd64 and linux/arm64 artifacts"]
    D --> F
    E --> F
    F --> G["Image index on registry"]
    G --> H["Host selects manifest<br/>matching platform on pull/run"]
```

### 1.1. A multi-platform image is not one binary "running on every CPU"

A multi-platform image is typically represented by an **OCI image index** or Docker manifest list. The index references multiple manifests for individual platforms; each manifest in turn references the config and layers of that variant.

Example of a registry tag:

```text
registry.example.com/team/api:1.0
    |
    +-- linux/amd64 --> AMD64 manifest --> AMD64 layers
    |
    +-- linux/arm64 --> ARM64 manifest --> ARM64 layers
```

When pulling an image, Docker selects the appropriate variant based on the requested platform or the host platform when supported. Users can reference **the same tag** on two architectures while actually downloading **different layers/binaries**.

**Do not confuse multi-platform builds with runtime emulation:** an image index already contains architecture-specific binaries for the host to select, whereas emulation is a way to **run a non-native architecture binary** through a compatibility layer. A multi-platform image built via cross-compilation does not mean production has to use QEMU.

### 1.2. Containers do not automatically convert operating systems

Multi-platform builds do not turn a Linux container into a Windows container. Linux and Windows have different kernels/APIs; the runtime image must contain an application suited to the target platform. QEMU user-mode in Linux examples primarily handles **CPU instruction set differences**, not providing a full Windows kernel to a Linux container.

When designing a pipeline, explicitly determine the target OS, target architecture, CPU variant, ABI, and runtime library set—do not merely pass `--platform` and assume every dependency is compatible.

## 2. Comparing the Three Strategies

| Criterion | QEMU / Emulation | Multiple Native Nodes | Cross-Compilation |
| --- | --- | --- | --- |
| Target-architecture `RUN` commands | Can run target-arch binaries via emulation | Runs natively on the matching worker | Compiler usually runs natively on the build worker |
| Dockerfile changes | Minimal or none for basic examples | Usually no build logic changes required | Must control platform and compiler flags |
| Heavy compile performance | Typically significantly slower | Typically good given sufficient resources | Typically good when toolchain supports it |
| Compatibility | Limited by emulator, syscalls, and software | High for applications running on the target platform | Depends on language, native libs, linker, CGO, etc. |
| Infrastructure | Requires QEMU/binfmt or supporting runtime | Requires real workers per architecture | May require only a single suitable worker |
| Ease of getting started | High when Docker Desktop or builder already supports QEMU | Requires managing multiple nodes/contexts | Easy with Go/Rust and toolchains with clear support |
| What to verify | Emulation is registered; target commands run | Nodes genuinely have the target CPUs | Right binary, libraries, ABI, and target platform |
| Best fit | Quick test builds, small projects, low-CPU target steps | Large CI, heavy builds, native integration tests | Applications that cross-compile reliably |

**Selection rule:** prefer **cross-compilation** when the toolchain supports it well and you want to avoid running the compiler under emulation; use **native nodes** when you need authentic environment builds/tests or workloads heavy in native dependencies; use **QEMU** to get started quickly or when you must run certain target-architecture binaries without native hardware available. Strategies can be combined within the same pipeline.

## 3. Checking the Docker Environment and Builder Before Building

Rather than modifying Dockerfiles by guesswork, start with observation:

```bash
docker version
docker context show
docker buildx version
docker buildx ls
docker buildx inspect
```

If you are permitted to initialize the builder (and understand its impact on the system), you can use:

```bash
docker buildx inspect --bootstrap
```

`--bootstrap` does not merely display metadata: with some drivers, it **can create or start a BuildKit process/container**. On CI machines or shared hosts, check permissions and the selected builder before running.

`docker buildx inspect` output may report:

```text
Driver: docker-container
Nodes:
Name: ...
Platforms: linux/amd64, linux/arm64, ...
```

The `Platforms` list indicates the platforms the builder **claims it can handle**. A platform appearing in the list **does not prove it is a native CPU**: it may come from QEMU or another support configuration. To confirm a native ARM64 worker, inspect the corresponding host/VM and how the builder is deployed.

### 3.1. Driver and image location after building

A builder using the `docker-container` driver can execute a build successfully without **automatically placing the image into the local Docker Engine image store**. When building a single platform for local testing, `--load` is typically used. When exporting a multi-platform image index for deployment, `--push` to an accessible registry is typically used.

```bash
# Single platform, need to load into local image store:
docker buildx build --load -t demo:local .

# Multiple platforms, requires a real registry:
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push -t registry.example.com/team/demo:1.0 .
```

The second command is just a **command template**: `registry.example.com` is a placeholder; it requires a real registry, push permissions, and a Dockerfile capable of producing artifacts for both platforms. Storing multi-platform images in the local store also depends on the image store type and Docker version; do not assume multi-platform `--load` works on every machine.

## 4. Strategy One: Emulation with QEMU

### 4.1. How do QEMU and binfmt_misc work together?

When a Dockerfile `RUN` step needs to execute an ARM64 binary while the worker is AMD64, Linux cannot directly decode ARM64 instructions. **QEMU user-mode** can translate/execute the relevant instructions and forward system calls to the kernel as supported.

On Linux, **`binfmt_misc`** allows registering handlers for executables of other formats/architectures. When QEMU is properly registered, a target-architecture `RUN` step can execute without the Dockerfile author having to invoke `qemu-aarch64` directly.

```mermaid
flowchart LR
    A["AMD64 build worker"] --> B["RUN in ARM64 rootfs"]
    B --> C{"ARM64 ELF binary"}
    C --> D["binfmt_misc + QEMU user-mode"]
    D --> E["Executes under Linux host"]
    E --> F["RUN step result"]
```

Docker Desktop typically provides suitable emulation inside its VM, letting you test builds for non-native architectures without manually installing QEMU. With standalone Docker Engine and varying BuildKit setups, whether QEMU is pre-available or requires host registration **depends on configuration**.

**Notable limitations:** QEMU can run much slower than native execution during compilation, compression/decompression, complex tests, or heavy syscall workloads. It cannot fully replace testing on target hardware; timing bugs, instruction set nuances, native libraries, or hardware-specific behavior may not be adequately emulated.

### 4.2. Example of a Dockerfile using emulation

The project needs only a single `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN uname -m > /arch.txt

CMD ["cat", "/arch.txt"]
```

`FROM alpine:3.21` selects the base image variant matching the target platform. `RUN uname -m` is an executable running **inside that platform's rootfs environment**, so if building for target `linux/arm64` on a `linux/amd64` worker, this step needs emulation support unless the builder has a native ARM64 node.

Build **a single platform** to test:

```bash
docker buildx build \
  --platform linux/arm64 \
  --load -t arch-check:arm64 .
```

If the build succeeds, inspect the image:

```bash
docker image inspect \
  --format 'OS={{.Os}} Arch={{.Architecture}}' \
  arch-check:arm64
```

Expect `OS=linux Arch=arm64`. To run the ARM64 container on an AMD64 machine, the machine **still needs a runtime with emulation support**; merely loading the image with `--load` does not provide QEMU. On a native ARM64 machine, it runs directly without emulation.

```bash
# Only try running if host/runtime supports the arm64 target:
docker run --rm --platform linux/arm64 arch-check:arm64
```

When execution succeeds, output is typically `aarch64`. For `linux/amd64`, `uname -m` typically prints `x86_64`. Do not confuse the `uname` output with BuildKit's `TARGETARCH` field: they use different representations.

You can test both platforms with two separate builds and inspect metadata:

```bash
docker buildx build --platform linux/amd64 --load -t arch-check:amd64 .
docker buildx build --platform linux/arm64 --load -t arch-check:arm64 .

docker image inspect -f '{{.Os}}/{{.Architecture}}' arch-check:amd64
docker image inspect -f '{{.Os}}/{{.Architecture}}' arch-check:arm64
```

If the builder does not support a platform or `RUN` fails under emulation, the build can fail. That is data to investigate **the builder and emulation**, not proof that the Dockerfile lacks `--platform` syntax.

### 4.3. Checking and registering QEMU on standalone Linux

Support status can be observed via:

```bash
docker buildx inspect --bootstrap
```

On a **Linux host with appropriate permissions**, `binfmt_misc` entries can be checked at:

```bash
ls /proc/sys/fs/binfmt_misc/
cat /proc/sys/fs/binfmt_misc/qemu-aarch64
```

If the `qemu-aarch64` entry does not exist, `cat` will report an error, which does not necessarily prove **all** ARM64 build strategies are impossible; the builder might use bundled QEMU, a native ARM64 worker, or cross-compilation.

Per Docker documentation, when **manually registering QEMU is genuinely needed**, there is an administrative approach:

```bash
# ONLY Linux host administrators should run when approved:
docker run --privileged --rm tonistiigi/binfmt --install all
```

**This is not a mandatory step for the lab.** The command uses `--privileged` to modify the `binfmt_misc` registration of the host/Docker VM, affecting system-wide handling of multiple executable types. Run only in authorized environments with an understanding of security policies and rollback plans; never run casually on shared CI/production. In strict deployments, pin the administrative utility image by verified digest and install only the needed architectures.

A QEMU registration used to run binaries inside containers normally requires a statically built QEMU and the **`F` (`fix_binary`)** flag in `binfmt_misc` configuration, depending on the deployment method. Cross-check Docker documentation and kernel configuration rather than merely checking that the command exited with code 0.

## 5. Strategy Two: Using Multiple Native Builder Nodes

### 5.1. What is a native builder?

Instead of having an AMD64 CPU emulate ARM64, you let a **real ARM64 worker** build the ARM64 artifact. Buildx's multi-node builder can combine these workers to handle a single multi-platform build command.

```mermaid
flowchart LR
    U["docker buildx build<br/>--platform amd64,arm64"] --> X["Multi-node<br/>Buildx builder"]
    X --> A["Node 1: Native Linux AMD64"]
    X --> B["Node 2: Native Linux ARM64"]
    A --> C["AMD64 Manifest"]
    B --> D["ARM64 Manifest"]
    C --> E["OCI image index on registry"]
    D --> E
```

Common benefits:

- Runs native compilers, package scripts, and integration tests on matching hardware.
- Avoids QEMU overhead, especially for CPU-heavy builds or native dependencies.
- Suits projects difficult to cross-compile, such as applications with C/C++ libraries, native modules, or OS/architecture-specific toolchains.

The trade-off is managing multiple hosts/VMs, Docker contexts, permissions, networking, caches, builder security, and CPU/RAM capacity. Some managed registries or runners provide multi-node models out of the box, but specific permissions and configurations must still be verified.

### 5.2. Illustrative setup with two Docker contexts

Suppose an administrator has set up two Docker contexts:

- `node-amd64`: points to Docker Engine on a Linux AMD64 machine.
- `node-arm64`: points to Docker Engine on a Linux ARM64 machine.

List existing contexts:

```bash
docker context ls
```

The following commands **are conditional examples only**—do not run them without both contexts and builder administration permissions:

```bash
docker buildx create \
  --name native-pair \
  --driver docker-container \
  --use \
  node-amd64

docker buildx create \
  --name native-pair \
  --append \
  node-arm64

docker buildx inspect native-pair --bootstrap
```

Explanation:

- The first command creates builder `native-pair` with a node from the AMD64 context.
- `--append` adds the ARM64 node to the same builder.
- `inspect ... --bootstrap` may start BuildKit on the nodes; requires Docker API permissions on both hosts.
- Buildx can dispatch platforms to workers capable of handling them.

Build and push example:

```bash
docker buildx build \
  --builder native-pair \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/app:1.0 \
  --push .
```

The registry tag is a placeholder. The command requires a real image registry, push permissions, a suitable Dockerfile, and solid network connectivity between builder, registry, and sources.

**Do not conclude "native" merely from the platform list in `buildx inspect`.** An AMD64 node with QEMU can also advertise ARM64 support. Administrators must verify the actual host/VM architecture and node mappings; otherwise, builds may still run parts of the work under emulation.

### 5.3. Cache and safety considerations with multiple nodes

Cache may reside individually on each worker; running the same build command does not mean all cache appears immediately on every node. When designing CI, determine:

- Is cache exported/imported via a supported backend?
- Who has access to source code, secrets, and registry tokens on each worker?
- Does each node share the same base image policy, network, DNS, proxy, CPU/RAM limits, and certificates?
- Are toolchains/dependencies version-pinned with lockfiles to reduce environment drift?
- Are tests run **on native target nodes** before release?

When finished experimenting, remove only the builder you created if no jobs are using it:

```bash
docker buildx rm native-pair
```

This operation may discard the builder's cache/backend state; it does not directly delete images already pushed to the registry. Do not clean up shared organizational builders.

## 6. Strategy Three: Cross-Compilation

### 6.1. Core idea

With cross-compilation, **the compiler runs natively on the build worker** while producing a binary for the target architecture. This works well when the language and dependencies support it—for example, pure Go, or certain Rust/C/C++ applications with properly configured cross-toolchains.

Example:

```text
Build worker: linux/amd64
        |
        +-- Run AMD64 Go compiler
                |
                +-- GOOS=linux GOARCH=amd64 -> AMD64 binary
                |
                +-- GOOS=linux GOARCH=arm64 -> ARM64 binary
```

In this case, **there is no need to run an ARM64 compiler via QEMU** just to produce an ARM64 binary. However, if another `RUN` step must execute the newly compiled ARM64 binary, emulation or a native ARM64 worker may still be needed. Therefore, distinguish **compilation** from **executing/testing the target artifact**.

### 6.2. BuildKit's automatic platform ARGs

BuildKit provides build platform and target platform variables:

| Variable | Meaning | Example |
| --- | --- | --- |
| `BUILDPLATFORM` | OS/arch[/variant] of the worker executing the build | `linux/amd64` |
| `BUILDOS`, `BUILDARCH`, `BUILDVARIANT` | Individual components of the build platform | `linux`, `amd64` |
| `TARGETPLATFORM` | OS/arch[/variant] for the output image | `linux/arm64` |
| `TARGETOS` | Target OS | `linux` |
| `TARGETARCH` | Target CPU architecture | `arm64` |
| `TARGETVARIANT` | Variant when applicable, e.g., ARM v7 | `v7` |

These variables are defined in the **global scope** of a BuildKit Dockerfile. To use them in `RUN` inside **a stage**, you must declare the corresponding `ARG` **inside that stage**:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM alpine:3.21 AS probe
ARG BUILDPLATFORM
ARG TARGETPLATFORM
ARG TARGETOS
ARG TARGETARCH
RUN echo "Builder=$BUILDPLATFORM target=$TARGETPLATFORM"
RUN echo "Target OS=$TARGETOS arch=$TARGETARCH"
```

`FROM --platform=$BUILDPLATFORM` requests selecting the base image variant **matching the worker's architecture**, so `RUN` instructions use a native toolchain. Omitting this in the build stage causes Docker to typically pick the base image by **target platform**, potentially forcing the compiler or build-stage shell to run via QEMU on a different-architecture worker.

**Do not pin a fixed `FROM --platform=linux/amd64` for a Dockerfile intended to be multi-platform** merely because your local machine is AMD64: doing so reduces portability and triggers Docker build check warnings. `--platform=$BUILDPLATFORM` explicitly expresses the intent for the compiler to run natively. Nor is it necessary to write `FROM --platform=$TARGETPLATFORM` when you simply want a runtime stage's default behavior.

### 6.3. Single Dockerfile model for two targets

```mermaid
flowchart TD
    B["FROM --platform=$BUILDPLATFORM golang<br/>Compiler runs natively"] --> C["ARG TARGETOS, TARGETARCH"]
    C --> A1["GOOS=linux GOARCH=amd64"]
    C --> A2["GOOS=linux GOARCH=arm64"]
    A1 --> R1["Runtime stage for amd64<br/>amd64 binary"]
    A2 --> R2["Runtime stage for arm64<br/>arm64 binary"]
    R1 --> I["Multi-platform image index"]
    R2 --> I
```

The diagram illustrates two resolutions for two target platforms in one Buildx command. In practice, BuildKit manages caching, workers, and execution order based on dependencies; steps do not necessarily run in parallel on every backend.

## 7. Full Hands-On: Go Cross-Compilation for amd64 and arm64

This is a self-contained example that does not rely on QEMU to **compile** the binary of a pure Go program. It prints the OS/architecture **the binary was compiled to run on**, making it easy to verify when executed on matching hardware.

Prerequisites: Docker Engine, working Buildx/BuildKit, Linux containers, build permissions, and access to pull the `golang` image if not cached. To push both variants to a registry, you also need publishing permissions and a builder supporting both targets.

### 7.1. Create the source code

Structure:

```text
cross-go-demo/
├── Dockerfile
├── .dockerignore
├── go.mod
└── main.go
```

`go.mod`:

```text
module example.com/cross-go-demo

go 1.24
```

`main.go`:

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

The program prints values decided at compile time, rather than invoking `uname` on the host.

Illustrative `.dockerignore`:

```dockerignore
.git
**/.env
**/.env.*
**/*.pem
**/*.key
**/tmp
**/*.log
```

These are preventive patterns to keep unrelated/sensitive files out of the build context. Do not assume having an ignore file alone protects every secret; you must still control source, build scripts, and credential injection mechanisms.

### 7.2. Two-stage Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

# Compile with the compiler running natively on the worker
FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
ARG TARGETPLATFORM

WORKDIR /src
COPY go.mod main.go ./

RUN echo "Compiling for $TARGETPLATFORM" \
    && CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
       go build -trimpath -ldflags="-s -w" -o /out/app .

# Runtime stage is emitted for each build's target platform
FROM scratch AS runtime
WORKDIR /
COPY --from=build /out/app /app

USER 65532:65532
ENTRYPOINT ["/app"]
```

Analysis:

1. **`FROM --platform=$BUILDPLATFORM`**: the Go compiler runs on the worker's platform instead of trying to run an ARM64 compiler on an AMD64 CPU.
2. **`ARG TARGETOS`, `ARG TARGETARCH`, `ARG TARGETPLATFORM`**: bring automatic build arguments into the stage's scope for `RUN`.
3. **`GOOS=$TARGETOS GOARCH=$TARGETARCH`**: instructs Go to emit an executable for the target, not the architecture running the compiler.
4. **`CGO_ENABLED=0`**: for the pure Go program in this example, avoids C runtime dependencies and enables running on `scratch`.
5. **`FROM scratch`**: runtime stage has no shell, compiler, or package manager; receives only the binary from the build stage.
6. **`USER 65532:65532`**: runtime uses a non-root UID/GID. The program needs no file writes.
7. **`ENTRYPOINT ["/app"]`**: invokes the executable by absolute path, without needing a shell.

`TARGETVARIANT` is unnecessary for the two simple `amd64` and `arm64` targets. For targets like `linux/arm/v7`, the variant must be mapped to the appropriate compiler flag (e.g., `GOARM` for Go). **Do not assume every target platform only needs TARGETARCH.**

### 7.3. Build to test on the local architecture

The simplest way to run immediately without emulation is **omitting `--platform`**, letting the builder choose a default target matching the environment:

```bash
docker buildx build \
  --load \
  -t cross-go-demo:local \
  .

docker image inspect -f '{{.Os}}/{{.Architecture}}' cross-go-demo:local
docker run --rm cross-go-demo:local
```

If built/run on Linux AMD64, the app typically prints `hello from linux/amd64`; on Linux ARM64, it typically prints `hello from linux/arm64`. With remote builders or complex Docker contexts, **do not equate the builder's default platform with the CPU of the machine typing the command**; check image metadata and choose a runnable platform.

### 7.4. Build a different single platform without pushing yet

Example requesting an ARM64 image:

```bash
docker buildx build \
  --platform linux/arm64 \
  --load \
  -t cross-go-demo:arm64 \
  .

docker image inspect -f '{{.Os}}/{{.Architecture}}' cross-go-demo:arm64
```

If the builder and image store support it, `inspect` will report `linux/arm64`. **A successful build does not prove an AMD64 host can run an ARM64 image without QEMU.** To verify real execution, run on a native ARM64 host or one with configured emulation while accepting emulation's limitations.

If using the `docker-container` Buildx driver, `--load` loads one variant into the local image store; policies for multi-platform output may differ. Do not confuse an exporter error with a cross-compiler error.

### 7.5. Publish one tag containing two platforms to a registry

Once your organization has a registry, login credentials, builder, and proper pipeline:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/cross-go-demo:1.0 \
  --push \
  .
```

The address above is a **placeholder**; do not run the command verbatim against a nonexistent registry. `--push` stores image manifests and the image index in the registry rather than creating a single local image.

Verify the result in the registry:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/cross-go-demo:1.0
```

Expected output shows `linux/amd64` and `linux/arm64` platforms. Depending on the exporter, output may contain other descriptors such as attestations; **read the platform field of runnable manifests** rather than counting total manifests to deduce architecture count.

**A single multi-platform build command typically produces separate binaries.** Docker/BuildKit aggregates them via an image index; Docker Engine selects the matching manifest on pull/run according to its execution capabilities.

## 8. When Cross-Compilation Is Not Enough

### 8.1. CGO and system libraries

Pure Go programs with `CGO_ENABLED=0` are relatively easy to cross-compile. However, if the application needs CGo, C/C++ libraries, native database drivers, or custom linkers, setting `GOARCH=arm64` **does not automatically supply an ARM64 compiler and libraries**.

Additional requirements may arise:

- Cross C compiler and linker for the target.
- Header files, sysroot, and native libraries matching the target architecture/ABI.
- Dynamic loader and runtime libraries compatible with the target base image.
- Configuring `CC`, `CGO_ENABLED`, and flags accurately for the target.
- Testing on a native worker because successful compilation does not prove the program runs properly.

For example, a dynamically linked ARM64 binary may fail with "no such file or directory" when run in a `scratch` image due to a **missing loader**, even though the executable exists. This is not a simple `ENTRYPOINT` typo. When a program needs runtime dependencies, pick an appropriate base image or copy authorized components in a controlled manner.

### 8.2. Running target tests during build time

If a Dockerfile contains:

```dockerfile
RUN ./app --self-test
```

and `./app` was just cross-compiled for ARM64, running it on an AMD64 worker **still requires QEMU or a native ARM64 node**. You can split tests into:

- **Unit tests running on the build platform** to verify hardware-independent logic.
- **Compilation per target** to catch toolchain/linker errors.
- **Integration/smoke tests running natively on the target** to verify dependencies, syscalls, and real behavior.
- **Emulation smoke tests** when useful, without treating them as the sole verification for production.

Test steps must be designed to fail the pipeline on error, rather than merely adding a `test` stage and assuming the target runtime will execute it.

### 8.3. Not all languages share the same cross-compilation capabilities

Go and Rust have explicit target support; C/C++ depends on toolchain/sysroot; Java bytecode is generally more CPU-portable than native binaries, yet **the JVM, JNI, and native libraries** must still match the runtime platform; Node.js and Python typically distribute source/bytecode alongside an **architecture-specific runtime and native extensions**.

Therefore, the right strategy depends on **every artifact and dependency**, not solely the primary language of the repository.

## 9. Combining All Three Strategies in One Pipeline

A large system can use different approaches for different parts:

| Step | Suitable Approach | Why |
| --- | --- | --- |
| Compile pure Go for ARM64 on AMD64 worker | Cross-compilation | Avoids running the Go compiler through QEMU |
| Install native packages or run target install scripts in base image | Native worker or QEMU if supported | Scripts/binaries must execute on the target architecture |
| Run integration tests with complex system dependencies | Native worker | Closely reflects real OS/hardware behavior |
| Quickly test a Dockerfile on a laptop without an ARM64 worker | QEMU | Easy to start when the builder already supports it |
| Build two platforms daily at high frequency | Multi-node native or cross-compile | Reduces heavy build time and reliance on emulation |
| Package image index and release | Buildx/registry exporter | Single tag referencing per-platform manifests |

### 9.1. How might a CI pipeline be structured?

```mermaid
flowchart TD
    S["Source + lockfiles + Dockerfile"] --> L["Lint / unit tests on build runner"]
    L --> B["Buildx builds targets"]
    B --> A["linux/amd64 image"]
    B --> R["linux/arm64 image"]
    A --> TA["Native AMD64 smoke test"]
    R --> TR["Native ARM64 smoke test"]
    TA --> G{"Both pass?"}
    TR --> G
    G -->|Yes| P["Publish OCI index by tag/digest"]
    G -->|No| F["Halt release and collect logs/artifacts"]
```

The diagram represents a **pipeline organization goal**, not that every `buildx --push` command automatically waits for tests before publishing. When policy forbids publishing untested artifacts, **push temporary tags/digests to an access-controlled registry**, test each platform, and only publish the release tag once requirements pass. If constructing an image index from separately pushed artifacts, you can use `docker buildx imagetools create` in a digest-controlled workflow.

In production environments, treat the image digest as the immutable artifact identifier; tags can be overwritten. Image signing, provenance/SBOMs, vulnerability scanning, and registry access controls must apply per platform and to the final index.

### 9.2. Data and secrets when using remote builders

Builder nodes or cloud builders may receive source code, build context, and secrets granted during the build. Therefore:

- Restrict `.dockerignore` to avoid sending `.env`, private keys, and unnecessary cache files.
- Use BuildKit secret/SSH mounts instead of `ARG`/`ENV` containing credentials.
- Do not `COPY` secrets into a build stage and delete them hoping the runtime image will not retain them.
- Control image/toolchain sources, registry permissions, cache exporters, and artifact retention windows.
- Isolate workers for untrusted code; QEMU is not a security isolation boundary.
- Store build logs and version/platform details to investigate reproducible failures.

Cross-compilation and multi-stage builds **do not replace** securing the build pipeline or evaluating the final runtime binary.

## 10. Measuring Performance and Choosing with Evidence

Avoid claiming "native is always faster" or "cross-compile is always best" without measuring on real workloads. When comparing, record:

1. **Same source commit, Dockerfile, lockfile, and base image digest** across trials.
2. **Same target platforms** and output artifact types.
3. **Warm/cold cache** status, registry/network speed, disk I/O, and runner CPU/RAM.
4. **Total build duration**, individual compilation, package install, test, and export/push steps.
5. Test execution speed, CPU/memory usage, and stability of QEMU vs. native toolchains.
6. Differences in **infrastructure and operational cost**, not just single-build time.

Example viewing build progress in plain text:

```bash
docker buildx build \
  --progress=plain \
  --platform linux/amd64 \
  --load -t cross-go-demo:benchmark .
```

Empirical comparisons must keep builder, cache, and conditions consistent. `--progress=plain` output reveals operations and cache hits, but does not by itself determine image correctness or security.

QEMU is typically slow when running a target-architecture compiler under emulation; using `FROM --platform=$BUILDPLATFORM` to run the compiler natively avoids that QEMU cost during compilation. However, dependency downloads, networking, cross-linking, and target testing can still dominate overall time.

## 11. Common Troubleshooting

| Symptom | Possible Cause | Verification Steps |
| --- | --- | --- |
| ARM64 target build reports `exec format error` at `RUN` | AMD64 worker cannot run ARM64 binary; QEMU/binfmt unsupported or wrong node | `docker buildx inspect --bootstrap`, inspect `RUN` binary, binfmt/native node |
| `docker buildx inspect` reports `arm64`, yet build is slow | Node may be using QEMU rather than native ARM64 | Verify actual worker CPU/OS, builder deployment, and slow step |
| `qemu-aarch64` missing on host | QEMU not registered on host or different mechanism used | Check builder config; do not run privileged commands without authorization |
| `RUN uname -m` produces unexpected output | Stage runs on BUILDPLATFORM or TARGETPLATFORM differently than assumed | Check `FROM --platform=...` and build command target |
| `TARGETARCH` is empty in `RUN` | Forgot to declare `ARG TARGETARCH` inside the stage | Add `ARG` below `FROM` |
| Built binary is still AMD64 when targeting ARM64 | Compiler defaulted to build host; target flags not passed | Check `GOOS/GOARCH` or cross-toolchain flags |
| Go CGo build fails when targeting ARM64 | Missing cross C compiler/sysroot/libs | Configure toolchain, native worker, or switch strategy |
| Image has ARM64 manifest yet fails at runtime | Wrong binary, loader, shared library, or runtime asset | Inspect artifact and run smoke test on ARM64 host |
| `docker run` tries ARM64 on AMD64 and fails | Runtime lacks emulation or wrong platform selected | Use AMD64 image for host or configure authorized emulation |
| `docker buildx build` succeeds yet no local image appears | `docker-container` builder missing `--load` | Check exporter and `docker image inspect` |
| Multi-platform `--load` fails | Local image store/driver does not support multi-platform output | Use `--push` or build/load one platform at a time |
| Multi-node builder cannot reach ARM64 host | Misconfigured Docker context/SSH/TLS/network/permissions | Check `docker context ls`, endpoint/credentials, and node daemon |
| `--push` succeeds yet tag lacks all architectures | One target build missed or index not exported as expected | `docker buildx imagetools inspect`, inspect per-platform logs |
| Wrong architecture built despite right tag | Mutable tag or different artifact image ID/digest | Check `docker image inspect`, manifest platform, and digest |
| Tests pass under QEMU yet fail on real ARM64 | Differences in emulator, CPU features, timing, native libraries | Test on native ARM64 node and inspect dependencies |
| Test stage runs yet pipeline still passes on runtime error | Test stage not actually built/run or lacks dependency link | Inspect BuildKit DAG/target; run tests explicitly in CI |

### 11.1. Ordered diagnostic checklist

```bash
# 1. Right Docker context and tool versions?
docker context show
docker version
docker buildx version

# 2. Which builder and advertised platforms?
docker buildx ls
docker buildx inspect

# 3. Build one target with verbose logs
docker buildx build \
  --progress=plain \
  --platform linux/amd64 \
  --load -t demo:diagnose .

# 4. Once image is loaded, inspect platform metadata
docker image inspect -f '{{.Os}}/{{.Architecture}}' demo:diagnose

# 5. Once image index is pushed, inspect manifests
docker buildx imagetools inspect registry.example.com/team/app:1.0
```

This command set is a **diagnostic framework**; replace image/registry with real values. Without the right context, builder, registry, or permissions, corresponding steps may be unavailable. Avoid diagnosing platform issues by adding `--privileged` to application containers or mounting the Docker socket indiscriminately: these do not fix wrong-architecture errors and create security risks.

## 12. Self-Check Questions

1. **Why can a Linux AMD64 container not automatically run on ARM64?** Binaries and runtime dependencies must match the architecture; containers do not automatically translate CPU instruction sets.
2. **What problem does QEMU solve in multi-platform builds?** It enables executing cross-architecture binaries when the worker is non-native, within emulation limits.
3. **Why can compiling via QEMU be slow?** The compiler and many CPU/syscall operations execute through an emulation layer rather than natively.
4. **What is the advantage of native builder nodes?** They run toolchains and tests on target hardware, well suited for heavy builds and native dependencies.
5. **Does cross-compilation always require QEMU?** Not for compilation if the native compiler supports the target; however, running/testing the target binary on a different-architecture machine may still require QEMU or a native node.
6. **How does `BUILDPLATFORM` differ from `TARGETPLATFORM`?** One is the build worker's platform; the other is the resulting image's platform.
7. **Why place `FROM --platform=$BUILDPLATFORM` on a Go stage?** So the compiler runs on the worker's architecture, avoiding emulating the target compiler.
8. **If `TARGETARCH` already exists automatically, why declare `ARG TARGETARCH` inside the stage?** Automatic args are in global scope; they must be redeclared to be used in a stage's `RUN`.
9. **Is `GOARCH=arm64` sufficient for complex CGo programs?** No; cross C compiler, sysroot, libraries, ABI, and linker are also needed.
10. **Does a multi-platform tag hold one identical binary for every CPU?** No; the image index references per-platform manifests/layers.
11. **If a build succeeds yet `docker run` cannot find the local image, what should you check?** Buildx exporter, `--load` or `--push`, builder driver, and Docker context.
12. **Why should QEMU smoke tests not be considered sufficient for ARM64 production?** They do not fully replace a real hardware/native runtime environment.
13. **When is `TARGETVARIANT` also needed?** For platforms with variants such as `linux/arm/v7`, depending on compiler flags.
14. **Do multiple nodes automatically synchronize caches and credentials securely?** No; cache, permissions, and infrastructure on each node must be managed explicitly.
15. **How do you verify a tag already contains AMD64 and ARM64?** Run `docker buildx imagetools inspect` on the pushed registry image and verify the runnable platforms.

## References

- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): the three strategies—QEMU, multiple native nodes, cross-compilation—and multi-platform image structure.
- [Docker Docs – Build variables](https://docs.docker.com/build/building/variables/): `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`, and `ARG` scope.
- [Docker Docs – Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM --platform` syntax, automatic platform ARGs, and multi-stage builds.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--platform`, exporters, progress, and builder limits.
- [Docker Docs – Build drivers](https://docs.docker.com/build/builders/drivers/): distinguishing `docker`, `docker-container`, `remote`, and `kubernetes` drivers.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating toolchains and runtime by stage.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): protecting credentials during builds.

**Mental model:** **QEMU executes target binaries under emulation**, **native nodes run tools on architecture-matching hardware**, and **cross-compilation runs a native compiler to emit binaries for another architecture**. Always distinguish `BUILDPLATFORM` from `TARGETPLATFORM`, select `FROM --platform=$BUILDPLATFORM` for suitable cross-compile stages, verify outputs via image manifests, and test on target platforms. A multi-platform build only succeeds when **artifacts, runtime dependencies, publishing mechanisms, and verification tests** are all compatible with each OS/architecture.
