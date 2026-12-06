# Images for linux/amd64, linux/arm64, and Host Requirements

## 1. Why Can the Same Image Name Contain Different Programs?

Docker packages an application along with its libraries, configurations, and required filesystem, but **a container is not a virtual machine carrying its own CPU and kernel**. Processes inside a Linux container still execute through the kernel of the Linux environment running the Docker Engine. Machine code inside an executable must match the executing CPU architecture, or the environment must provide a compatibility/emulation mechanism.

Two very common Linux platforms are:

- **`linux/amd64`:** Linux running on the x86-64 architecture (often also called AMD64 or x86_64), found on many Intel/AMD servers, developer machines, and VMs.
- **`linux/arm64`:** Linux running on the Arm 64-bit architecture (AArch64), found on Arm servers, edge devices, certain cloud environments, and developer machines using Arm CPUs.

A Go/Java/C/C++/Node.js program can be packaged using the exact same Dockerfile, yet **binaries, native libraries, OS packages, and the base image** inside the `amd64` and `arm64` variants may differ. A tag like `example.com/team/api:1.0` can point to **multiple platform-specific images** rather than a single image for every machine.

```mermaid
flowchart TD
    T["registry.example.com/team/api:1.0"] --> I["Image index / manifest list"]
    I --> A["Manifest linux/amd64"]
    I --> B["Manifest linux/arm64"]
    A --> A1["Config + layers containing x86-64 binary"]
    B --> B1["Config + layers containing AArch64 binary"]
    X["Docker on x86-64 machine"] --> A
    Y["Docker on Arm64 machine"] --> B
```

**Lesson objectives:** accurately identify image and host platforms, explain how Docker selects image variants, distinguish native execution from emulation, build and publish both architectures with Buildx, and inspect runtime constraints during deployment.

## 2. Reading `os/architecture[/variant]` Correctly

Platforms in the container ecosystem are typically described by `OS/ARCH` and sometimes a `variant`:

| Platform | Primary OS/ABI | CPU Architecture | Common Names in OS Tools |
|---|---|---|---|
| `linux/amd64` | Linux | x86-64 64-bit | `x86_64` |
| `linux/arm64` | Linux | Arm AArch64 64-bit | `aarch64` or `arm64` |
| `linux/arm/v7` | Linux | Arm 32-bit, variant v7 | `armv7l` (system-dependent) |
| `windows/amd64` | Windows container | x86-64 64-bit | Windows x64 |

Notes:

1. **`amd64` does not mean it only works on AMD CPUs.** It is the x86-64 architecture name shared across most modern Intel/AMD CPUs.
2. **`arm64` differs from `arm/v7`.** 32-bit and 64-bit executables, accompanying libraries, and compatibility cannot be treated as equivalent.
3. **OS is also a component of the platform.** A `windows/amd64` image does not automatically become a Linux image just because both CPUs are x86-64.
4. Docker/OCI uses standardized architecture names; `uname -m` may return different names, so do not compare strings mechanically.
5. `linux/arm64` does not guarantee every Arm CPU **extension feature** is present; similarly, `linux/amd64` does not guarantee every host has AVX2/AVX-512.

At execution time, three compatibility layers must be distinguished: **OS/kernel**, **CPU ISA**, and **userland ABI/libraries**. For instance, an image with a Linux ARM64 binary may fail if run on an x86-64 host without emulation; a Linux x86-64 image may run on two x86-64 machines where one lacks a CPU instruction set required by the binary; or an application may fail due to missing `glibc`/`musl` libraries despite having the right architecture.

## 3. Which Machine Is Actually Running the Container?

When using Docker, the terminal host's CPU and operating system do not always match the Docker Engine:

- **Docker Engine on a Linux server:** the daemon and containers typically share that server's Linux kernel.
- **Docker Desktop on Windows/macOS:** Linux containers run inside a Linux environment managed by Docker Desktop. For example, on an Apple Silicon Mac, the physical machine is Arm64 and the Linux VM can usually run `linux/arm64` images natively; the Windows/macOS terminal is not the kernel that Linux containers use.
- **Remote Docker context:** `docker run` may operate on **another host**, possibly with a different architecture from the laptop running the command.
- **Buildx remote/multi-node builder:** the build CPU, the Docker Engine used for local testing, and the production host can be **three distinct environments**.

### 3.1. Observation commands

```bash
# Which Engine is the Docker CLI targeting?
docker context show

# OS and architecture of the currently connected Docker Engine.
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'

# Builders and platforms advertised by Buildx.
docker buildx ls
docker buildx inspect --bootstrap
```

On Linux, you can additionally inspect the CPU/kernel on the machine you are currently on:

```bash
uname -s
uname -m
```

Do not infer from your laptop's `uname -m` that a **remote Docker context** has the same architecture. The `Platforms` field in `docker buildx inspect` shows the platforms the builder claims to support, **not a guarantee** that all have native performance, sufficient libraries, or can successfully run every CPU-specific program.

### 3.2. Three questions before deploying

1. **Does the image have a manifest for the target platform?** Check in the registry, not just by tag.
2. **Can the Docker Engine and host execute the binary in the image?** Natively or via emulator? Are kernel/CPU features sufficient?
3. **Has the application been tested on the right platform?** Correctness, performance, and native libraries can vary by architecture.

## 4. How Is a Multi-Platform Tag Stored?

An OCI image has key components:

- **Image config:** metadata such as `os`, `architecture`, `variant` (if present), `Cmd`, `Entrypoint`, and the list of filesystem diff IDs.
- **Image manifest:** references an image config and the layer blobs of **one** specific image.
- **Image index / Docker manifest list:** a list of descriptors pointing to multiple manifests, typically distinguished by `platform`.

```text
Tag name: registry.example.com/team/api:1.0
  └── Image index (sha256:index-...)
      ├── linux/amd64 -> manifest digest A -> config A + layers A
      └── linux/arm64 -> manifest digest B -> config B + layers B
```

The Docker client/Engine selects a manifest based on the requested platform and environment capabilities. With a multi-platform tag, two hosts can pull **two different manifests under the same tag name**. Some architecture-independent filesystem layers may share identical content; do not assume the entire image has two completely distinct or completely identical copies.

### 4.1. Inspecting variants from the registry

```bash
docker buildx imagetools inspect alpine:3.20
```

This command queries manifest/index metadata from the registry. Read the `Platform` entries and child manifest digests to find `linux/amd64` and `linux/arm64`. Exact output depends on Docker version, registry, and image format. Some modern images include `unknown/unknown` descriptors for attestation/provenance; **do not mistakenly count them as an application runtime architecture**.

`docker manifest inspect` is also a supporting tool, though `docker buildx imagetools inspect` is typically more convenient in Buildx workflows.

### 4.2. Distinguishing digests

| Object | Meaning | Usage |
|---|---|---|
| **Tag** `api:1.0` | A registry-assigned name that can be updated | Convenient for users; insufficient to guarantee immutable content |
| **Index digest** | Identifies an image index containing multiple descriptors | Pins the published **set of multi-platform variants** |
| **Manifest digest** | Identifies the manifest of one specific image/platform | Pins an approved **specific variant** |
| **Local Image ID** | Typically the digest of the locally stored image config | Identifies an image in Docker Engine; differs from registry manifest digest |
| **Layer diff ID** | Digest of uncompressed filesystem layer content | Analyzes layer structure; not a release identifier |

Example syntax for pinning an index/manifest, with a placeholder **not to be run verbatim**:

```text
registry.example.com/team/api@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

For reproducible deployments or reliable rollbacks, store both the actual digest and the selected platform. If you pin the **index digest**, target machines can retrieve different child manifests while staying within the same pinned index set. If you pin an **amd64-specific manifest**, do not assume that manifest will run natively on arm64.

## 5. How Docker Selects a Platform on Pull and Run

Normally, when specifying a multi-platform tag:

```bash
docker pull alpine:3.20
docker run --rm alpine:3.20 echo hello
```

Docker looks for a variant matching the Docker Engine's defaults and the environment's architecture. To **explicitly request** a platform, use `--platform`:

```bash
docker pull --platform linux/amd64 alpine:3.20
docker run --rm --platform linux/amd64 alpine:3.20 echo amd64

docker pull --platform linux/arm64 alpine:3.20
docker run --rm --platform linux/arm64 alpine:3.20 echo arm64
```

These two command groups **are not guaranteed to succeed on every host**: the host must be able to run the corresponding variant, or have suitable runtime/emulation; the registry must have a manifest for that platform. Repeated pulls of the same tag on an image store capable of holding only one variant may also replace the locally tagged image; rely on manifests/digests when verifying.

**`--platform` selects or requests an image variant. It does not turn an x86-64 CPU into Arm64 and does not automatically install QEMU.** If you select a variant for a different host architecture without a compatible execution mechanism, the container may fail when starting the binary.

### 5.1. Checking the architecture of a local image

```bash
docker image inspect alpine:3.20 \
  --format 'OS={{.Os}} ARCH={{.Architecture}} VARIANT={{.Variant}} ID={{.Id}}'
```

The `Variant` field may be empty or omitted in some situations. `docker image inspect` reads the **variant selected/stored in the local Engine**, and does not replace `imagetools inspect` for viewing the **full image index** in the registry.

Do not use `uname -m` inside a container alone as absolute proof of the pulled manifest: under emulation or special environments, the architecture name reported by the kernel/tool and how the runtime selects images may differ. Prioritize image metadata, binary architecture, and execution observation.

## 6. Native, QEMU Emulation, and Cross-Compilation

Three approaches to multi-platform builds solve **different problems**:

| Approach | Which architecture do build programs run on? | Where does the resulting app run? | Pros | Limitations |
|---|---|---|---|---|
| **Native build** | Builder node with the same ISA as the target | Target host of the same platform | Fast, minimal CPU differences during testing | Requires nodes/workers for each architecture |
| **Emulation (QEMU/binfmt_misc)** | Can execute target binaries of another ISA right on the build host | Resulting image still targets the target platform | Easy to start, many Dockerfiles remain unchanged | Can be significantly slower, may fail with toolchains or syscalls |
| **Cross-compilation** | Compiler runs natively on the build platform, emits binary for target | Binary requires matching host/emulator at runtime | Efficient for Go/Rust/C/C++ when toolchain supports it | Must manage target OS/ARCH, libc, CGO/native dependencies |

**Distinguish two questions:** "Can I build an image for ARM64 on an AMD64 machine?" and "Can I run an ARM64 image on an AMD64 machine?" Cross-compilation can answer **yes** to the first question, but the second still requires compatibility/emulation mechanisms to execute the binary.

### 6.1. Emulation

On Linux, Docker can rely on `binfmt_misc` registration alongside QEMU user-mode to execute cross-architecture binaries. Docker Desktop usually includes built-in emulation support for certain scenarios. On self-managed Linux servers, administrator configuration may be required.

A command commonly seen in test environment documentation:

```bash
# Example host administration operation; do not run indiscriminately on production machines.
docker run --privileged --rm tonistiigi/binfmt --install all
```

This command can modify `binfmt_misc` registrations on the host and requires high privileges; **it is not a mandatory step for every machine**, and should not be run on shared infrastructure without approval. In enterprises, prefer provisioning native nodes or managed builder environments. Before running, trust the utility image and verify security policies.

Emulation allows a **program's machine code** to execute through a compatibility layer. It does not guarantee identical speed, all CPU extensions, drivers, devices, or kernel behavior as a native host. Some workloads pass quick tests under QEMU yet exhibit bugs or different performance when deployed natively.

### 6.2. Cross-compilation

For languages supporting cross-compilation like Go, you can compile executables for `linux/amd64` and `linux/arm64` on a single builder node without running the target architecture's compiler. This is usually faster than emulating the entire toolchain.

In a Dockerfile using BuildKit:

- `BUILDPLATFORM`: platform of the builder node executing the build stage.
- `TARGETPLATFORM`: target platform of the output.
- `TARGETOS`, `TARGETARCH`, `TARGETVARIANT`: components of the target platform.

These automatic values are provided by BuildKit in global scope; if you need them inside a stage's `RUN` instruction, **redeclare `ARG` inside that stage** to bring them into that stage's scope.

## 7. Self-Contained Lab: Building Two Images from One Go Dockerfile

The goal is to produce two binaries of different architectures from one Go source file, then load and run the variant compatible with the current Docker Engine. You need Docker CLI, Buildx, a BuildKit-capable builder, and permission to pull base images. Go does not need to be installed directly on the host.

Create the `platform-demo` directory:

```text
platform-demo/
├── Dockerfile
├── main.go
└── .dockerignore
```

### 7.1. Program printing the binary's architecture

File `main.go`:

```go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("Hello OS=%s ARCH=%s\n", runtime.GOOS, runtime.GOARCH)
}
```

`runtime.GOOS` and `runtime.GOARCH` here reflect the **target compiled into the Go binary**, not a direct runtime inspection of the CPU architecture. Thus, this program is a useful verification check for cross-compilation output.

File `.dockerignore`:

```dockerignore
.git
out
dist
*.log
.env
**/.env
```

### 7.2. Dockerfile with a BUILDPLATFORM build stage

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.26-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY main.go .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/hello ./main.go

FROM scratch
COPY --from=build /out/hello /hello
USER 65532:65532
ENTRYPOINT ["/hello"]
```

Analysis:

1. `FROM --platform=$BUILDPLATFORM ... AS build` selects a compiler image for the **builder architecture**; the goal is to avoid running the Go compiler through QEMU unnecessarily.
2. `ARG TARGETOS` and `ARG TARGETARCH` bring the target platform values into the stage; `GOOS`/`GOARCH` instruct Go to emit the appropriate binary.
3. `CGO_ENABLED=0` simplifies the example into a binary without linking to target C libraries. For real applications using CGO/native libraries, cross-compilation requires a compatible target toolchain and libraries.
4. `-trimpath` reduces build path traces in the binary. Depending on reproducibility requirements, you still need to control the base image, toolchain, metadata, and source.
5. The final `FROM scratch` stage has no shell, package manager, or separate runtime shell; only the binary and startup config. Therefore, `docker exec CONTAINER sh` cannot be used on this image.
6. `USER 65532:65532` picks a non-root UID/GID for this simple program; it does not automatically grant access to sensitive files/devices.

This is a verifiable example, not a claim that the image has sufficient security hardening for every production workload. The compiler tag in this example is convenient for practice; when releasing, pin digests, enforce update policies, and control provenance.

### 7.3. Building and loading each platform into the local image store

Inside the directory containing the Dockerfile:

```bash
# x86-64 variant.
docker buildx build --platform linux/amd64 \
  --load -t demo/platform:amd64 .

# Arm64 variant.
docker buildx build --platform linux/arm64 \
  --load -t demo/platform:arm64 .
```

These are **two single-platform builds**, suited to a Docker image store that only supports loading one platform at a time. If the builder can cross-compile Go using a `BUILDPLATFORM` stage, emulation is not necessarily required to **produce** both binaries. However, certain builder steps, base images, or testing tools may require separate platform support.

Inspect metadata:

```bash
docker image inspect demo/platform:amd64 \
  --format 'OS={{.Os}} ARCH={{.Architecture}}'
docker image inspect demo/platform:arm64 \
  --format 'OS={{.Os}} ARCH={{.Architecture}}'
```

Expected results are `linux/amd64` and `linux/arm64`, respectively.

**Test running the variant matching your host:**

```bash
# On a linux/amd64 Docker Engine:
docker run --rm --platform linux/amd64 demo/platform:amd64

# On a linux/arm64 Docker Engine:
docker run --rm --platform linux/arm64 demo/platform:arm64
```

Expected output:

```text
Hello OS=linux ARCH=amd64
Hello OS=linux ARCH=arm64
```

These are **two outputs corresponding to two environments**, not necessarily runnable together on a single host. Attempting to run a different-ISA variant on a host without emulation can produce `exec format error` or another compatibility error. That is a normal diagnostic outcome, not proof of a broken build.

### 7.4. Observing the difference between build platform and target platform

Buildx can display the builder's platforms:

```bash
docker buildx ls
docker buildx inspect --bootstrap
```

On an ARM64 laptop, if the builder has native `linux/arm64` platform and builds a `linux/amd64` binary via `GOARCH=amd64`, Go has **cross-compiled**; the laptop CPU did not change architecture. The same applies when building `linux/arm64` from an AMD64 node.

To check the actual architecture of an executable in an environment with suitable tools, you can use `file`, `readelf`, or binary analysis tools. A `scratch` image does not contain these tools, so inspect within the build stage or a trusted host system rather than assuming a shell is always present inside the runtime image.

## 8. Publishing One Tag Containing Both amd64 and arm64

For CI/CD, the goal is usually **one tag** where Docker automatically chooses the variant based on the host. Buildx can create and push a multi-platform image index:

```bash
# Syntax example: replace hostname/repository with a registry where you have valid permissions.
docker login registry.example.com

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/platform-demo:1.0 \
  --push .
```

This is a sample command; **do not use registry.example.com as a real release destination**. The builder and registry must support multi-platform; base images must provide the required platforms.

After a successful push:

```bash
docker buildx imagetools inspect registry.example.com/team/platform-demo:1.0
```

Verify that the index contains manifests for `linux/amd64` and `linux/arm64`. Docker on each host can pull that tag and select the appropriate variant:

```bash
docker pull --platform linux/amd64 \
  registry.example.com/team/platform-demo:1.0

docker pull --platform linux/arm64 \
  registry.example.com/team/platform-demo:1.0
```

The two pull lines merely illustrate requesting each platform; a real host only needs to pull its matching variant. Before deploying to production, verify digests, signatures/attestations if required by policy, and run tests **on a native node of each architecture**. The resulting image will contain only a single-platform manifest if the build/push workflow omits the other platform.

### 8.1. Why might `--load` fail to load a multi-platform image?

`docker buildx build --platform linux/amd64,linux/arm64 --load ...` may fail on a Docker Engine using the **classic image store**, which does not support loading a multi-platform image index into the local store. With a suitable **containerd image store** configuration, some Engine versions are capable of storing multi-platform indexes.

This condition is an **image store/exporter capability**, separate from whether the builder can compile both architectures. Therefore, in multi-platform release pipelines, `--push` to a registry is common; when debugging locally, `--load` one platform at a time as shown earlier.

## 9. Having the Right Architecture Does Not Guarantee the App Runs Properly

### 9.1. CPU instruction extensions

A `linux/amd64` image may contain a binary compiled to require AVX2/AVX-512 or a specific CPU level; not every x86-64 host has these features. The program can fail with `illegal instruction` even though Docker selected the right `linux/amd64` manifest.

With Arm64, binaries may use extensions available only on certain Arm CPU generations. You must define a baseline ISA and compiler flags matching the **deployment machine fleet**, not just the name `linux/arm64`.

### 9.2. Kernel, libc, and native dependencies

- Linux containers use the Linux kernel of the runtime environment; an image cannot carry an arbitrary kernel to compensate for an overly old or feature-lacking host kernel.
- Dynamically linked binaries require compatible libraries inside the image filesystem. For example, an `alpine` runtime image uses `musl`, whereas a `glibc`-linked binary may fail to run despite matching the CPU architecture.
- Native libraries, Python wheels, Node.js native addons, Java JNI, drivers, or GPU-dependent software may only distribute binaries for one architecture.
- Special features like eBPF, io_uring, hardware devices, seccomp, cgroups, and Linux capabilities also depend on the host kernel, Docker configuration, and operational policies.

A `linux/arm64` image with a valid manifest where the package manager does not provide an Arm64 dependency will fail at **build time**. An image that finished building yet lacks the proper shared library can fail at **runtime**. Separate these two error layers when investigating.

### 9.3. Networking, data, and runtime configuration

Even with the same image version and a running application, two platforms can exhibit different CPU performance. `--cpus`, `--memory`, volumes, networks, secrets, and external services can cause application outcomes to differ. Evaluating equivalence requires testing APIs, latency, RAM/CPU consumption, and shutdown behavior on each architecture.

## 10. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Resolve |
|---|---|---|
| `no matching manifest for linux/arm64` | Registry/tag lacks an Arm64 variant | Run `imagetools inspect`, check base image, and publish both manifests |
| Docker warns image platform does not match host | Pulling/running a variant of a different default ISA | Check `docker info`, `docker image inspect`, add appropriate `--platform` |
| `exec format error` | Binary has wrong ISA, shebang/interpreter issue, or unsupported environment | Inspect image/binary architecture, emulation/binfmt, and executable path |
| `illegal instruction` | Binary uses CPU extension unsupported by host | Check CPU flags and compiler target/baseline |
| ARM64 build very slow on AMD64 | Emulating entire toolchain via QEMU | Use a native Arm64 node or cross-compilation with `BUILDPLATFORM` |
| Multi-platform build succeeds, `--load` fails | Image store/exporter does not support multi-platform index | `--push` to registry or `--load` one platform at a time |
| `COPY --from=build` contains wrong-architecture binary | Build stage used builder arch without cross-compiling for target | Check `TARGETOS`/`TARGETARCH`, compiler flags, and build command |
| Build fails because package is unavailable on Arm64 | Repository/SDK/native addon lacks Arm64 support | Verify dependency distribution, choose compatible version, or redesign |
| Binary has right ISA yet reports `not found` | Dynamic loader or required library does not exist in image | Check ELF interpreter/dependencies and libc |
| Runs under QEMU, behaves differently in native production | Tests did not cover CPU features, architecture, and environment | Run smoke/integration/performance tests on native hosts |
| Same tag, two machines pull different image IDs | Tag points to multi-platform index or tag was updated | Compare index/manifest digests, platform, and pull timestamps |
| `uname -m` doesn't match `amd64`/`arm64` naming | Naming convention difference or inspecting kernel/host instead of image metadata | Use `image inspect`, `imagetools inspect`, verify binary |
| Windows container cannot run Linux image | Container OS differs despite same amd64 CPU | Use appropriate Linux container / Windows container mode |

### 10.1. Layered diagnostic workflow

```bash
# 1. Actual Engine/host.
docker context show
docker info --format 'OS={{.OSType}} ARCH={{.Architecture}}'

# 2. Which manifests is the registry serving?
docker buildx imagetools inspect alpine:3.20

# 3. What architecture metadata does the local image have?
docker image inspect alpine:3.20 \
  --format 'OS={{.Os}} ARCH={{.Architecture}} ID={{.Id}}'

# 4. Available builders and platforms.
docker buildx ls
docker buildx inspect --bootstrap

# 5. If a created container failed: inspect exit code and logs.
docker ps -a
docker logs CONTAINER_NAME
docker inspect CONTAINER_NAME \
  --format 'Exit={{.State.ExitCode}} Error={{.State.Error}}'
```

The last three commands with `CONTAINER_NAME` are templates; replace with the name of an **existing container**. If `docker run --rm` was used and the container exited immediately, the container may already have been removed; when reproducing errors, temporarily omit `--rm` to keep logs/inspect data.

The Engine's `.Architecture`, the image's `.Architecture`, and the builder's target platform **are not the same piece of data**. Record each value separately before concluding the fault lies in CPU, emulation, or source configuration.

## 11. Security, Verification, and Multi-Platform Operations

A multi-platform image does not guarantee all variants have **the same security posture**:

- Base images and packages on `linux/amd64` can differ from `linux/arm64`. Vulnerability scanning must inspect each manifest/platform, not just look at the tag.
- A native library or driver existing on only one platform may leave the other image missing a security fix or using a different dependency.
- Pinning an image index digest fixes the set of manifests, yet controlled pinning/updating and checking which variant the application actually selects in production remain necessary.
- Build provenance, SBOMs, and signatures may attach to the index or to specific manifests/artifacts. Verification tools must understand the scope of the evidence and verify both platforms per policy.
- Installing `binfmt_misc` or running `--privileged` containers to prepare emulation alters the trust boundary of the builder host. In CI, manage runners, builders, registry permissions, and utility images under strict control.

For service availability, rolling out a new version requires tracking error rates and performance separately for x86-64 and Arm64 nodes. When a multi-platform tag is replaced, retain the previous digest of each release for accurate rollbacks. Do not assume every node automatically updates its image merely because a registry tag changed; deployment tooling must pull/roll out through an explicit process.

### 11.1. Pre-release checklist

1. Explicitly document supported platforms: `linux/amd64`, `linux/arm64`, or other variants if applicable.
2. Inspect manifests/index using `docker buildx imagetools inspect`.
3. Pin base images and verify dependencies/native libraries on each platform.
4. Use native builders or controlled cross-compilation; know when QEMU is needed.
5. Verify binaries and startup on a **native host of each architecture**.
6. Run representative API, healthcheck, signal handling, and benchmark tests.
7. Scan images/SBOMs and verify provenance/digests for every object requiring protection.
8. Push an image index once all variants are ready, recording release digests and the rollback procedure.

## 12. Self-Check Questions

1. How do `linux/amd64` and `linux/arm64` differ? Why does AMD64 not mean AMD CPUs only?
2. Does a multi-platform image tag point directly to each layer or through manifests/an index?
3. If an image index includes both platforms and an ARM64 machine pulls a different manifest from an AMD64 machine, is that a Docker bug?
4. Does `--platform linux/arm64` automatically install QEMU on an x86-64 host? When can an Arm64 binary run?
5. Why can Buildx build for two platforms while the local Docker image store fails to load a multi-platform index with `--load`?
6. How does `BUILDPLATFORM` differ from `TARGETPLATFORM`? Why must `ARG TARGETOS` and `ARG TARGETARCH` be declared in the build stage?
7. In the Go example, how does `CGO_ENABLED=0` assist cross-compilation?
8. Why can `illegal instruction` happen even when the image is correctly `linux/amd64`?
9. Do the image index digest and per-platform manifest digests serve the same purpose? Which should be stored in a release record?
10. Why is a Go program printing `runtime.GOARCH=arm64` insufficient to confirm it is running on a native Arm64 CPU?
11. Should QEMU test results completely replace native host testing before release?
12. An image has the right `linux/arm64` platform but is missing a native library. Does the fault belong to platform selection, image contents, or the host kernel?

### Reference answers

- **Questions 1–3:** A platform comprises OS/architecture; an image index points to per-platform manifests and Docker selects the matching variant for the host.
- **Questions 4–5:** `--platform` selects a request, it does not supply emulation; multi-platform build capability differs from image store capability.
- **Questions 6–7:** `BUILDPLATFORM` is where the compiler runs, `TARGETPLATFORM` is the destination; Go cross-compiles via `GOOS`/`GOARCH` and disables CGO when suitable.
- **Questions 8–9:** CPU instruction extensions sit outside the basic architecture name; the index digest identifies the set of variants, while the manifest digest identifies a single variant.
- **Questions 10–12:** Binary architecture does not prove native host ISA. Emulator tests are supplemental; missing libraries are typically an image content/ABI issue.

**Conclusion:** Multi-platform in Docker is not an automatic binary transformation at `docker run` time. It is the process of **building or supplying the right image for each OS/CPU**, publishing variants via an image index, and ensuring the target machine has a compatible kernel, ISA, libraries, and resources. Mastering `linux/amd64`, `linux/arm64`, native builds, cross-compilation, and emulation enables deploying the same application version across diverse hosts while maintaining correctness, performance, and security.
