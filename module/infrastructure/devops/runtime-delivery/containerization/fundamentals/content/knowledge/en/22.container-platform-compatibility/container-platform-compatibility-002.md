# Comparing linux/amd64 and linux/arm64 Platforms When Selecting Images

## 1. Objectives and Scope

A container image may run well on a development machine yet fail when deployed to a server with a different CPU architecture. Common scenarios include building an image on an x86-64 machine and deploying it to an ARM64 server, or developing on Apple Silicon while production uses AMD64 servers. Errors can occur immediately at startup, when loading native libraries, or only when the application executes a specific code path.

A Docker image is not a virtual machine with its own CPU. Containers use the host system's kernel and capabilities; programs inside the image must still have a format and instruction set that the runtime's CPU can execute. An image only packages user space such as executables, libraries, and configuration files. Therefore, choosing the right image tag requires checking the platforms provided by the registry, the architecture of binaries and dependencies, and how artifacts are built.

This lesson belongs to the **CPU Architecture and Operating System Compatibility** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. CPU architecture and operating system platform are critical conditions for images to be distributed and run consistently across different environments.

After this lesson, learners will be able to:

- Distinguish Linux AMD64 from Linux ARM64 and identify architecture names reported by the operating system.
- Understand platform fields in an OCI image manifest and manifest index.
- Select an image with a manifest matching the target host or runtime.
- Inspect multi-architecture images using Docker Buildx and registries.
- Build an image for multiple platforms using Buildx.
- Distinguish native builds, emulation via QEMU, and cross-compilation.
- Detect dependencies, binaries, or native packages with the wrong architecture.
- Diagnose errors such as no matching manifest, exec format error, and illegal instruction.
- Pin images by digest, test each platform, and verify artifacts before release.

## 2. What Are Linux AMD64 and Linux ARM64?

### 2.1. Linux AMD64

AMD64 is the name of the 64-bit architecture in the x86 family, also commonly referred to as x86-64 or x86_64. It was developed as a 64-bit extension to the x86 instruction set and is widely used on Intel and AMD servers.

In OCI and Docker, the platform is typically written as:

~~~text
linux/amd64
~~~

On a Linux host, the following command usually outputs x86_64:

~~~bash
uname -m
~~~

A Linux AMD64 binary typically has an ELF machine type corresponding to x86-64. It requires libraries, ABI, and CPU instructions suitable for the execution environment.

### 2.2. Linux ARM64

ARM64 is the 64-bit ARM architecture, also commonly called AArch64. It appears on ARM servers, ARM-based cloud instances, Apple Silicon computers, and many 64-bit embedded devices.

In OCI and Docker, the platform is typically written as:

~~~text
linux/arm64
~~~

On a Linux ARM64 host, uname -m usually outputs aarch64:

~~~bash
uname -m
~~~

An ARM64 binary uses the AArch64 instruction set. That binary cannot be executed directly by an x86-64 CPU simply because it resides inside a container image.

### 2.3. Quick Comparison

| Property | Linux AMD64 | Linux ARM64 |
|---|---|---|
| Common architecture names | x86-64, x86_64 | AArch64, aarch64 |
| OCI platform | linux/amd64 | linux/arm64 |
| CPU family | Intel/AMD x86-64 | CPUs implementing the 64-bit ARM instruction set |
| Common ELF machine | Advanced Micro Devices X86-64 | AArch64 |
| Native binary set | x86-64 binaries | AArch64 binaries |
| Direct compatibility | Runs on AMD64-compatible CPU/runtime | Runs on ARM64-compatible CPU/runtime |

Both platforms can run Linux containers, but binaries, native libraries, and certain packages must be built or provided for the right architecture.

### 2.4. CPU Architecture Is Not the Linux Version

linux/amd64 and linux/arm64 describe the operating system and CPU architecture pair at the platform level. They do not fully specify:

- Kernel version.
- Linux distribution.
- glibc or musl version.
- Runtime versions such as Java, Node.js, or Python.
- Extended instruction sets required by binaries.
- Specific system libraries and ABIs.

A linux/amd64 image can still fail to run on an AMD64 host if it requires an instruction set that is too new or incompatible libraries. Selecting the right architecture is a necessary condition, not a guarantee of full compatibility.

## 3. How Do Containers Depend on Host Architecture?

### 3.1. Containers Use the Host Kernel

Containers isolate processes, filesystems, networking, and resources via kernel mechanisms such as namespaces and cgroups. Containers do not carry their own separate kernel like traditional virtual machines.

When a process inside a container executes a binary, the CPU or a system compatibility layer must understand that binary's instruction set. An image does not turn an ARM CPU into an x86 CPU or vice versa.

~~~mermaid
flowchart TB
    A["Application and libraries in image"] --> B["Container runtime"]
    B --> C["Host Linux kernel"]
    C --> D["Host CPU"]
    E["Image platform: linux/amd64 or linux/arm64"] --> A
    F["Namespaces and cgroups"] --> B
~~~

### 3.2. Host and Image Must Be Compatible

When running natively:

- An AMD64 host runs AMD64 binaries.
- An ARM64 host runs ARM64 binaries.
- Multi-architecture images provide matching manifests so the runtime selects the right variant.
- Single-platform images must be run on a matching host unless the environment has a suitable emulation layer.

For example, an image tagged service:1.0 can point to a manifest index containing two variants: AMD64 and ARM64. The same tag is used on both hosts, but the runtime downloads the manifest and layers matching each host's platform.

### 3.3. Distinguishing Containers from Virtual Machines

A virtual machine can run a guest operating system on virtualized hardware architecture provided by a hypervisor. Containers share the host kernel and do not create a different CPU architecture on their own.

Consequently:

- An ARM64 Linux container does not run natively on an AMD64 host.
- An AMD64 Linux container does not run natively on an ARM64 host.
- QEMU or binary format emulation mechanisms can assist running cross-architecture binaries, but that is an added compatibility layer.
- A VM with a different guest CPU architecture only runs if the hypervisor and platform support emulating or virtualizing that architecture.

Do not treat docker run as an architecture conversion operation. The runtime selects a matching image or relies on configured emulation.

## 4. Platform in OCI Images

### 4.1. Platform Components

The OCI image specification describes an image manifest's platform using fields such as:

- os: operating system, such as linux.
- architecture: CPU architecture, such as amd64 or arm64.
- variant: architecture variant if applicable, such as certain ARM variants.
- Other metadata that tools may use to describe the platform.

A platform is typically specified in the Docker CLI as:

~~~text
linux/amd64
linux/arm64
~~~

For ARM, do not equate arm64 with arm/v7. arm/v7 is a different 32-bit ARM platform. An image that only supports 32-bit ARM is not automatically compatible with ARM64 in all cases.

### 4.2. Image Manifest and Manifest Index

An image manifest describes the configuration and layers of a specific image variant. A manifest index (also called a manifest list in the Docker ecosystem) can reference multiple manifests for different platforms.

~~~mermaid
flowchart TD
    A["Tag: registry.example.com/team/api:1.0"] --> B["OCI image index / manifest list"]
    B --> C["Manifest linux/amd64"]
    B --> D["Manifest linux/arm64"]
    C --> E["Config + AMD64 layers"]
    D --> F["Config + ARM64 layers"]
~~~

When pulling a multi-architecture tag, Docker Engine selects the manifest corresponding to the platform it runs on or the explicitly specified platform. Thus, the same tag can deliver different binaries on two hosts.

### 4.3. One Tag Is Not Necessarily a Single Set of Layers

A tag is a reference name that can point to a manifest or a manifest index. If the tag points to a multi-architecture index, the index leads to the appropriate child manifest. Each platform can have its own config and layers.

This explains why:

- The same tag can run on both AMD64 and ARM64.
- Download sizes can differ across platforms.
- The index digest and child manifest digests are different values.
- Scanning or signing one platform manifest does not automatically prove every variant in the index has been checked, depending on the workflow and tools.

### 4.4. Do Not Guess Platform from Tag Names

Tag names such as latest, alpine, slim, or 1.0 do not inherently indicate the architecture. A tag might be AMD64-only, ARM64-only, or multi-architecture. Inspect metadata in the registry before deploying.

## 5. Inspecting Host and Image Platforms

### 5.1. Checking the Host

On Linux:

~~~bash
uname -s
uname -m
~~~

Common results:

| uname -s | uname -m | Common Interpretation |
|---|---|---|
| Linux | x86_64 | Linux AMD64 |
| Linux | aarch64 | Linux ARM64 |

You can check the platform Docker is using:

~~~bash
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

The Docker Engine Server result matters more than the architecture of the Docker CLI installed on the client machine, especially when the CLI connects to a remote daemon.

### 5.2. Inspecting Manifests in a Registry

With Docker Buildx:

~~~bash
docker buildx imagetools inspect nginx:latest
~~~

The output typically lists manifests and platforms provided by the tag. Verify whether linux/amd64 and linux/arm64 entries are present.

You can inspect the image index as raw JSON:

~~~bash
docker buildx imagetools inspect --raw nginx:latest
~~~

In the returned data, examine the manifests array, especially the platform fields os, architecture, and variant.

Not every tag is multi-architecture. If the registry only provides linux/amd64, an ARM64 host may report no matching manifest found during a native pull.

### 5.3. Inspecting an Already-Pulled Image

~~~bash
docker image inspect nginx:latest --format '{{.Os}}/{{.Architecture}}'
~~~

This command shows the platform of the locally pulled image. It does not necessarily list all platforms of the tag in the registry; to inspect the index, use imagetools inspect.

### 5.4. Explicitly Selecting a Platform on Pull or Run

You can specify the platform:

~~~bash
docker pull --platform linux/arm64 nginx:latest
docker run --rm --platform linux/amd64 nginx:latest uname -m
~~~

--platform instructs Docker to choose the corresponding variant if the image index contains a matching manifest. If the variant does not exist, the operation may fail. If the host has a different architecture and lacks emulation, selecting another platform does not make the binary runnable.

## 6. Selecting a Suitable Base Image

### 6.1. Prefer Official Multi-Architecture Images

Many popular base images publish manifests for both AMD64 and ARM64. However, support levels depend on the repository, tag, version, and variant. Before selecting, check:

- Whether the tag has a manifest for the target platform.
- Whether runtime and package versions match across platforms.
- Whether native libraries or binaries are downloaded from external sources.
- Whether the image receives security updates for both architectures.
- Whether digests are pinned and verified in the pipeline.

Do not assume every tag in a repository supports every platform. Newer versions may support ARM64 while an older tag or specialized variant is AMD64-only.

### 6.2. Alpine, Debian, and Distroless Do Not Determine Architecture

Distribution names describe user space or packaging style, not platform architecture. Alpine can publish AMD64 and ARM64 images; Debian also supports multiple architectures; distroless has architecture- and runtime-specific variants.

Beyond architecture, consider libc and ABI:

- Alpine typically uses musl libc.
- Many Debian/Ubuntu images use glibc.
- Binaries built for glibc may not run directly in a musl-only environment without an appropriate compatibility layer.
- A binary with the right ARM64 architecture can still fail due to incompatible libc, dynamic linker, or shared libraries.

### 6.3. Runtimes and Native Dependencies

Runtimes like Java, Node.js, Python, .NET, and Go can support multiple architectures, but application dependencies may contain native code.

For example:

- Node.js packages with native addons built for x64 or arm64.
- Python packages with wheels depending on platform and ABI.
- Java JNI libraries requiring native binaries of the matching architecture.
- .NET native dependencies or Native AOT images depending on the target runtime identifier.
- Go binaries requiring the right GOARCH at build time.
- Package managers that may download different archives by architecture.

An application written in a cross-platform language can still depend on a native library that only supports AMD64.

### 6.4. Verifying Base Image Compatibility

Before finalizing a base image, perform these steps:

1. Inspect the tag's manifest index.
2. Confirm the host and production target platforms.
3. Check libc, runtime, and package manager.
4. Inspect the application's native dependencies.
5. Build and run smoke tests on each platform.
6. Scan and record the digest of each variant.
7. Check the base image's update policy.

## 7. Building Multi-Architecture Images with Docker Buildx

### 7.1. What Is Buildx?

Docker Buildx is an extended interface to BuildKit that supports building images for one or more platforms. A single command can create a manifest index containing AMD64 and ARM64 variants and push that index to a registry.

Example:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0 \
  --push .
~~~

This instructs BuildKit to build for both platforms and push the result to the registry. With some builders/drivers, multi-platform output cannot be loaded directly into the classic Docker image store using --load; pushing to a registry is the common way to publish a manifest index. Exact behavior depends on the driver and image store.

### 7.2. Inspecting Builders

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

These commands display available builders, drivers, endpoints, and supported platforms. Builders can run on the native host, inside a container, or across multiple nodes. Confirm that the builder can actually handle the required target platforms.

### 7.3. Creating a Dedicated Builder

Example using the docker-container driver:

~~~bash
docker buildx create --name multiarch-builder --driver docker-container --use
docker buildx inspect --bootstrap
~~~

Once finished, you can switch builders or remove the lab builder as needed. Do not delete a team-shared builder without confirming its scope of use.

### 7.4. Building and Pushing Multiple Platforms

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/orders-api:2.1 \
  --push \
  .
~~~

After pushing:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:2.1
~~~

Confirm the index includes both linux/amd64 and linux/arm64. A successful build command is not enough if the pipeline only pushed one manifest or omitted a platform.

### 7.5. Building a Single Platform for Testing

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --tag orders-api:arm64-test \
  --load \
  .
~~~

--load works when the builder and Docker image store support loading a single platform. For multi-platform builds, use --push or an appropriate output rather than assuming --load will load a full index into every type of image store.

## 8. QEMU Emulation and Native Builds

### 8.1. What Does QEMU Support?

QEMU user-mode emulation can enable a host to execute binaries for another architecture via binfmt_misc registration. During a Docker build, BuildKit can use QEMU to run RUN instructions for the target platform when the builder lacks a matching native CPU.

For example, an AMD64 builder can use emulation to execute certain commands in an ARM64 stage. This is useful when package installation or build steps need to run target binaries.

### 8.2. Limitations of Emulation

Emulation is not equivalent to native execution:

- Builds can be significantly slower.
- Certain syscalls, instructions, or specialized programs may be incompatible.
- CPU-heavy workloads or large compilations can become very slow.
- Some bugs only appear when running on real hardware.
- QEMU and binfmt_misc must be properly installed, registered, and updated.

Do not use a single successful build under emulation as the sole proof that an image works reliably on ARM64 production.

### 8.3. Checking Builder-Supported Platforms

~~~bash
docker buildx inspect --bootstrap
~~~

The Platforms section lists the platforms the builder advertises as supported. If a platform appears via QEMU, performance and compatibility still need evaluation. Run final tests on native machines for each critical architecture.

### 8.4. Native Multi-Node Builders

You can combine AMD64 and ARM64 nodes in a single builder so BuildKit executes each platform on a native CPU:

~~~bash
docker buildx create --name fleet-builder node-amd64
docker buildx create --append --name fleet-builder node-arm64
docker buildx use fleet-builder
docker buildx inspect --bootstrap
~~~

The endpoint names node-amd64 and node-arm64 are examples; they must be configured Docker contexts with access permissions. Multi-node builders reduce reliance on emulation, but require managing credentials, networking, caching, and access permissions for each node.

## 9. Cross-Compilation with BuildKit

### 9.1. Build Platform and Target Platform

BuildKit provides automatic build arguments:

- BUILDPLATFORM: platform of the node executing the build.
- BUILDOS: operating system of the build node.
- BUILDARCH: architecture of the build node.
- TARGETPLATFORM: target platform.
- TARGETOS: target operating system.
- TARGETARCH: target architecture.
- TARGETVARIANT: target architecture variant if applicable.

These arguments are available in global scope within a Dockerfile. To use them inside a stage, redeclare them with ARG in that stage.

### 9.2. Go Cross-Compilation Example

With Go, you can run the compiler natively on the builder to produce binaries for the target architecture:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24 AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
~~~

Build for two platforms:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/server:1.0 \
  --push .
~~~

The Go compiler runs on BUILDPLATFORM while GOOS and GOARCH are set to the target. This example assumes the program does not require a C toolchain or native C libraries. If CGO is enabled, you need an appropriate cross-compiler, sysroot, and dependencies for each target.

### 9.3. Cross-Compilation Is Not Always Simple

Some ecosystems cross-compile fairly smoothly; others need complex toolchains or running build steps on the target platform. For example:

- C/C++ requires cross-compilers, linkers, sysroots, and target libraries.
- Rust requires the corresponding target triple and linker.
- Java usually compiles portable bytecode, though JNI and native images remain architecture-dependent.
- Node.js and Python may download platform-specific native packages during dependency installation.
- .NET may require matching Runtime Identifiers and native dependencies.

You must distinguish binaries built for the target from binaries of build tools running on the builder.

## 10. Writing Platform-Aware Dockerfiles

### 10.1. Avoid Assuming the Builder's Architecture

A common mistake is hard-coding an AMD64 binary in the Dockerfile:

~~~dockerfile
FROM alpine:3.21
COPY bin/agent-linux-amd64 /usr/local/bin/agent
ENTRYPOINT ["/usr/local/bin/agent"]
~~~

This Dockerfile will fail on ARM64 because the binary has the wrong architecture. Distribute binaries by target architecture and select the matching file:

~~~dockerfile
FROM alpine:3.21
ARG TARGETARCH
COPY bin/agent-linux-$TARGETARCH /usr/local/bin/agent
ENTRYPOINT ["/usr/local/bin/agent"]
~~~

In this example, TARGETARCH must be declared in the stage to use it in the COPY instruction. The build context must contain the matching binary for every requested platform. If a file is missing, that platform's build will fail.

### 10.2. Choosing Stages with BUILDPLATFORM or TARGETPLATFORM

Use FROM --platform=$BUILDPLATFORM when you want the toolchain to run natively on the builder and perform cross-compilation. Use the default target-platform stage when installing packages or executing target programs during the build.

Do not hard-code FROM --platform=linux/amd64 throughout the entire Dockerfile if the goal is a multi-architecture build. Doing so forces all stages to use AMD64, even when the final image needs ARM64.

### 10.3. Do Not Copy Wrong Artifacts from Developer Machines

If a build script populates a dist directory on the host machine and the Dockerfile copies the entire directory into the image, it may already contain wrong-architecture binaries. Build artifacts inside a pipeline with explicit target platforms, or name artifacts by OS/architecture and verify them before copying.

### 10.4. Selecting Packages by Architecture

When downloading binaries from a URL, select the matching artifact for the target. Do not use uname -m inside a stage running under emulation to infer the builder's platform; inside a target container context, the result reflects the command's execution environment, not necessarily the build machine's architecture.

Use BuildKit build arguments or platform metadata to select the right URL and checksum for the target.

## 11. Inspecting Binaries and Native Libraries

### 11.1. Reading ELF Metadata

On Linux, you can use:

~~~bash
file ./server
readelf -h ./server
~~~

file usually displays the executable type and architecture. readelf -h shows the ELF header, including the Machine field. You can inspect binaries inside an image using a diagnostic container or by copying the artifact to an environment with appropriate tools.

Expected output might look like:

~~~text
ELF 64-bit LSB pie executable, x86-64
~~~

or:

~~~text
ELF 64-bit LSB pie executable, ARM aarch64
~~~

These are illustrative examples; exact formatting and output depend on the compiler, linker, and operating system.

### 11.2. Inspecting Dynamic Libraries

A binary can have the right architecture yet miss shared libraries or a dynamic loader. Use appropriate tools:

~~~bash
ldd ./server
~~~

ldd applies to compatible environments and is not safe to run on untrusted binaries. For untrusted binaries, prefer reading ELF metadata and using non-executing analysis tools.

Check the following factors:

- Binary architecture.
- Referenced dynamic linker.
- libc and ABI version.
- Required shared libraries.
- CPU instruction set version.
- Execute permissions and file format.

### 11.3. Native Packages Require Matching Platform and ABI

With package managers, identical package names do not guarantee identical artifacts. Registries may publish separate wheels, npm prebuilds, NuGet native assets, or archives for each architecture and ABI. Without a matching binary, the package manager may compile from source or fail.

Do not force installing an AMD64 artifact onto ARM64 just to bypass a dependency installation error. Check the supported platforms list and choose a version with a matching native binary.

## 12. Common Errors When Running on the Wrong Platform

| Error or Symptom | Possible Cause | Resolution |
|---|---|---|
| no matching manifest for linux/arm64 | Tag lacks an ARM64 manifest | Pick a multi-architecture tag or build ARM64 separately |
| exec format error | Binary or executable script has wrong format/architecture | Inspect ELF, shebang, and platform |
| Illegal instruction | Binary requires unsupported CPU instructions | Build with matching CPU baseline, check compiler flags |
| not found even though file exists | Missing dynamic loader or interpreter | Inspect ELF interpreter and libc |
| wrong ELF class or machine mismatch | Binary has wrong architecture or word size | Obtain artifact for the right target |
| Native package fails to install | No wheel/prebuild available for platform or ABI | Use supported version, build natively, or cross-compile |
| Build runs very slowly on ARM/AMD | Running via QEMU emulation | Use native builders or cross-compilation |
| Build succeeds but production fails | Tested only under emulation or lacked native tests | Test on native host for each platform |
| Image matches architecture but library fails | Incompatible glibc/musl or shared libraries | Pick compatible base image/ABI and package dependencies |
| Only one platform fails after release | Two variants built from different configs or dependencies | Compare digests, SBOM, build args, and per-platform tests |

### 12.1. Diagnosing no matching manifest

Pull command:

~~~bash
docker pull registry.example.com/team/api:1.0
~~~

If the error reports no matching manifest, check:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
~~~

Compare the host platform with the manifest list. If the tag only provides AMD64, find a tag supporting ARM64 or publish an ARM64 variant.

### 12.2. Diagnosing exec format error

If the container is created but the process exits immediately with an exec format error:

1. Identify the actual entrypoint and command.
2. Inspect the binary with file or readelf.
3. Verify scripts have a valid shebang and appropriate line endings.
4. Confirm the binary belongs to the target platform.
5. Check the image index and which child manifest was selected.
6. Rebuild the artifact for the right target and test on a native host.

A shell script can also cause this error if the shebang points to a nonexistent interpreter or the file uses improper line endings.

### 12.3. Diagnosing illegal instruction

Illegal instruction errors can occur when a binary is compiled requiring a higher instruction set than the actual CPU supports, such as enabling compiler optimizations for a specific CPU. When building, choose a baseline instruction set supported by the entire target host fleet; avoid using -march=native if artifacts must run across multiple CPU generations.

## 13. Testing and Releasing Multi-Architecture Images

### 13.1. Test Every Platform

Do not just build one tag and test on a single machine. Pipelines should include a platform matrix:

| Step | AMD64 | ARM64 |
|---|---|---|
| Build image | Yes | Yes |
| Inspect manifest | Yes | Yes |
| Startup smoke test | Yes | Yes |
| Endpoint/command test | Yes | Yes |
| Native dependency test | Yes | Yes |
| Image scan and SBOM | Yes | Yes |
| Record digest | Yes | Yes |

If no native machine is available for one platform, emulation can be used for preliminary checks, though native testing is recommended before critical production releases.

### 13.2. Verifying the Image Index After Push

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Confirm all expected platforms are present. Also inspect child manifest digests and corresponding image configs. Do not look solely at the pushed tag and assume the index includes all platforms.

### 13.3. Pinning Digests

Tags can be updated to point to new content. For reproducible deployments, pin images by digest:

~~~text
registry.example.com/team/api@sha256:INDEX_DIGEST
~~~

If the digest belongs to a manifest index, the runtime can still select the child manifest by platform. If you pin a single child manifest's digest, that reference only represents that specific platform. Always know whether a pinned digest refers to an index or a single manifest.

### 13.4. Per-Variant SBOMs and Scans

Platforms can contain different packages or dependency versions. Scanning one variant does not automatically prove the other variant is clean. Pipelines should generate and store SBOMs, vulnerability scan results, and provenance for each platform manifest, linking them to the released index.

### 13.5. Do Not Let Multi-Architecture Tags Hide Differences

A multi-architecture tag should represent the same application version and expected behavior. However, native packages or platform-specific dependencies may differ. Clearly record digests, build sources, build args, toolchains, and test results per variant to trace issues when only one architecture fails.

## 14. Image Selection Workflow for Deployment Environments

Use the following sequence:

1. Identify the architecture of the target Docker Engine host or node.
2. Determine the specific operating system and platform, such as linux/amd64 or linux/arm64.
3. Inspect the tag's manifest index in the registry.
4. Confirm the image provides a matching platform.
5. Verify runtime, libc, ABI, and native dependencies.
6. For internal images, inspect the Dockerfile and target-specific artifact builds.
7. Build or pull the image with an explicit platform.
8. Run smoke tests on a native host or equivalent environment.
9. Scan each variant and store SBOM/provenance.
10. Pin the appropriate digest in deployment manifests.
11. Monitor startup failures, crashes, illegal instructions, and performance after rollout.

If the environment includes both AMD64 and ARM64 nodes, publish a multi-architecture manifest index under the same version tag, then verify each node pulls the correct manifest.

## 15. Lab Exercise: Building and Inspecting AMD64/ARM64 Images

This lab requires Docker Engine and Buildx. If only one host architecture is available, you can use an emulation-capable builder to experiment, then verify natively on matching machines if available.

### Step 1: Inspect Host and Builder

~~~bash
uname -m
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
docker buildx ls
docker buildx inspect --bootstrap
~~~

Record the host platform and the platforms supported by the builder.

### Step 2: Create a Sample Dockerfile

~~~dockerfile
FROM alpine:3.21
ARG TARGETARCH
RUN echo "Image target architecture: $TARGETARCH"
CMD ["sh", "-c", "uname -m && sleep 3600"]
~~~

BuildKit supplies TARGETARCH for the target platform. Within the stage, ARG TARGETARCH declares it so the RUN command can access the variable.

### Step 3: Build One Platform

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag platform-lab:amd64 \
  --load \
  .
~~~

If the host is not AMD64 or the builder does not support loading this way, use --push to a test registry or select a suitable output.

### Step 4: Build the Other Platform

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --tag platform-lab:arm64 \
  --load \
  .
~~~

This command may require QEMU if the builder lacks a native ARM64 CPU. Observe the build time and inspect builder logs to see whether emulation occurred.

### Step 5: Build and Push Multi-Architecture

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/lab/platform-lab:1.0 \
  --push \
  .
~~~

Replace the registry with a test registry where you have push permissions. Do not use production tags in lab exercises.

### Step 6: Inspect Manifests

~~~bash
docker buildx imagetools inspect registry.example.com/lab/platform-lab:1.0
~~~

Confirm the index contains linux/amd64 and linux/arm64. If a platform is missing, check the builder, build command, Dockerfile, and push output.

### Step 7: Run on Matching Hosts

On an AMD64 host:

~~~bash
docker run --rm --platform linux/amd64 platform-lab:amd64
~~~

On an ARM64 host:

~~~bash
docker run --rm --platform linux/arm64 platform-lab:arm64
~~~

Running a platform different from the host requires emulation. Compare the container's uname -m output with the platform manifest; under emulation, the output reflects the emulated execution environment, not the physical host CPU.

### Step 8: Clean Up

Remove lab images and builder resources only when certain they are not used by other tasks. Do not delete shared builders or team registry tags.

## 16. Pre-Selection and Pre-Release Checklist

- Identified the architecture of the target Docker Engine host/node.
- Distinguished x86_64 vs. amd64 and aarch64 vs. arm64.
- Inspected the tag's manifest index.
- Verified manifests exist for every deployment platform.
- Did not confuse linux/arm64 with linux/arm/v7.
- Base image and runtime support the target platform.
- libc, dynamic loader, ABI, and shared libraries are compatible.
- Native dependencies are installed/built for the right architecture.
- Dockerfile does not hard-code builder binaries.
- BUILDPLATFORM and TARGETPLATFORM build args are used appropriately.
- Cross-compilation uses explicit toolchains and targets.
- QEMU emulation is not the sole evidence for production readiness.
- Native smoke tests run on every critical platform.
- Inspected the image index after pushing.
- Distinguished index digest from child manifest digests.
- SBOM, vulnerability scans, and provenance cover each variant.
- Release tag represents the same application version across all platforms.
- Rollback procedure exists for verified digests.

## 17. Conclusion

Linux AMD64 and Linux ARM64 are both platforms for running Linux containers, yet they use different CPU architectures and binaries. An OCI platform describes the operating system, architecture, and optionally a variant. A multi-architecture tag can point to a manifest index referencing multiple image manifests; Docker selects the variant matching the Engine's platform when pulling or running an image.

When selecting an image, verify the host platform, registry manifests, base image, libc/ABI, and all native dependencies. For self-built images, Docker Buildx supports multi-platform builds using QEMU emulation, native multi-node builders, or cross-compilation depending on the workload. Each method has trade-offs and requires testing on the target platform.

Errors such as no matching manifest, exec format error, illegal instruction, or missing dynamic loader typically stem from incompatible platforms or binaries. Inspecting manifests, ELF metadata, libraries, build args, SBOMs, and digests helps verify the actual variants released. Native testing on AMD64 and ARM64, pinning digests at the appropriate level, and tracking each variant ensure images run consistently across deployment platforms.
