# Images Depend on Target Operating System and CPU Architecture

In the **CPU Architecture and Operating System Compatibility** chapter, a container image must match the platform where the runtime will execute it. An image is not just a collection of files; it also contains executables, libraries, dynamic loaders, and metadata describing the operating system and CPU architecture. If an image is built for the wrong platform, the container may fail to start, report an executable format error, miss libraries, or run through an emulation mechanism with low performance.

For **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, building, distributing, and running images must account for the operating system, CPU architecture, ABI, runtime, and kernel of the target environment. Linux containers use the host's Linux kernel or a Linux VM provided by the platform; a Linux image does not carry its own kernel like a virtual machine. Therefore, choosing the right OS and CPU platform is a necessary condition, yet you still must verify libc, shared libraries, native modules, kernel version, and system dependencies. A good workflow defines the platforms upfront, builds multi-architecture images when needed, verifies manifests/digests, and tests on each supported platform.

## 1. Why Do Images Depend on OS and CPU Architecture?

An image contains a filesystem and metadata for the runtime to create a container. The filesystem may include:

- Binaries compiled for a specific instruction set.
- Runtimes such as Java, Node.js, Python, or .NET.
- Shared libraries and dynamic loaders.
- Native extensions or plugins.
- Scripts and interpreters.
- CA certificates, timezone data, and system configuration files.
- Packages installed from a specific distro.

These components can depend on both the CPU and the operating system. For example, an ELF executable for Linux x86-64 cannot run by default on Windows or an ARM64 CPU. A Linux ARM64 binary also cannot automatically run on Linux AMD64 just because both use Linux.

### 1.1. CPU Architecture Determines the Machine Instruction Set

CPUs have different instruction set architectures (ISAs). Some common platforms:

| Platform | Architecture | Environment Examples |
|---|---|---|
| linux/amd64 | x86-64 | 64-bit Intel/AMD servers, many cloud VMs |
| linux/arm64 | AArch64 | 64-bit ARM servers, Apple Silicon when running a Linux VM, many cloud ARM instances |
| linux/arm/v7 | ARM 32-bit v7 | Some embedded devices and ARM boards |
| linux/386 | x86 32-bit | Legacy 32-bit x86 systems |
| windows/amd64 | Windows on x86-64 | Compatible Windows Server or Windows container hosts |
| windows/arm64 | Windows on ARM64 | Only used when runtime and image support this platform |

Platform names typically take the form OS/architecture and may include a variant. Do not confuse the physical CPU architecture with the architecture that processes inside the container actually execute on. An ARM machine can run an x86-emulated environment, but that does not turn an x86 binary into an ARM binary.

### 1.2. Operating System and ABI Also Matter

Two images both labeled linux/amd64 can still be incompatible in user-space. For example:

- A binary linked against glibc may not run on an image that only has musl.
- A binary requires GLIBC_2.34, while the runtime image has an older glibc.
- A shared library such as libssl.so or libstdc++.so does not exist.
- A native module was built against a different ABI than the runtime version.
- The executable expects a dynamic loader at a path that does not exist in the image.

Therefore, OS/architecture is only the initial layer of platform metadata. Distro, libc, ABI, runtime version, and native libraries still need to be checked.

### 1.3. Containers Do Not Carry Their Own Kernel

Linux containers share the host's Linux kernel, isolated by namespaces and resource-controlled by cgroups. The image provides the user-space filesystem and application, rather than packaging a separate Linux kernel to boot like a virtual machine.

This leads to two requirements:

1. The image must have executables and libraries matching the user-space CPU/OS.
2. The host kernel must support the system calls and features that the application/runtime requires.

A Linux image cannot run directly on the Windows kernel merely by changing metadata. Docker Desktop on Windows typically provides a Linux VM to run Linux containers. On macOS, a Linux VM is also required because the macOS kernel is not Linux.

## 2. Platform in the Container Image Ecosystem

OCI-compliant container images have platform metadata. A registry can store an image index (manifest list) pointing to multiple separate image manifests, each targeting an OS/architecture/variant.

### 2.1. Image Manifest and Image Index

There are two structures to distinguish:

- **Image manifest:** describes a specific image, including a config descriptor and layer descriptors.
- **Image index:** a collection of descriptors pointing to multiple manifests, commonly used to distribute multi-architecture images.

For example, a tag can point to an index containing:

~~~text
example/api:1.0
  ├── linux/amd64 -> manifest A
  ├── linux/arm64 -> manifest B
  └── windows/amd64 -> manifest C
~~~

When a user pulls the tag on a linux/arm64 host, Docker can select the matching manifest if the index contains that platform. The user still references the same tag, but the manifest and layer contents downloaded may differ by platform.

### 2.2. A Single Tag Can Represent Multiple Platforms

A tag like example/api:1.0 does not necessarily contain only a single image. If the publisher pushes a multi-platform index, the same tag can serve multiple architectures.

This is why you should not look at a tag alone and assume the binaries inside are identical. Each platform can have different artifacts, even from the same source version.

### 2.3. Platform Metadata

Platform fields typically include:

- os: operating system, such as linux or windows.
- architecture: CPU architecture, such as amd64 or arm64.
- variant: architecture variant if applicable, such as v7 for certain 32-bit ARM platforms.
- os.version: OS version information, especially meaningful for Windows.
- os.features: OS features described in some manifests.

Platform metadata helps clients select the right image. However, metadata does not verify that the binary was actually built for the right platform. Publishers can attach incorrect metadata; therefore, pipelines must test the artifacts.

### 2.4. Image ID, Manifest Digest, and Index Digest

These identifiers have different meanings:

| Identifier | Meaning |
|---|---|
| Tag | Human-readable label, which can be updated to point to different content |
| Index digest | Content identifier of a multi-platform image index |
| Manifest digest | Content identifier of a manifest for a specific platform |
| Image ID | Identifier of the local image's config object as displayed by Docker |
| Layer digest | Content identifier of a single layer |

When exact release reproducibility is required, record both the tag and the digest. For multi-architecture images, understand whether the digest points to the index or a specific platform manifest. The same index digest can resolve to different manifests depending on the platform, while the content of the index itself is immutable.

## 3. Host and Image OS/Architecture

Before building or pulling an image, identify the daemon/runtime platform and the desired target platform.

### 3.1. Checking the Docker Engine Platform

~~~bash
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Example output:

~~~text
linux/x86_64
~~~

Some tools may display x86_64 instead of amd64. These are two names generally corresponding to the x86-64 architecture, though OCI/Docker manifests typically use amd64.

You can also inspect:

~~~bash
docker version
docker info
~~~

If the Docker CLI connects to a remote daemon, this information reflects the daemon the CLI is controlling, not necessarily the architecture of the laptop where the user runs the command.

### 3.2. Checking the Local Image Platform

~~~bash
docker image inspect example/api:1.0 \
  --format 'OS={{.Os}} Architecture={{.Architecture}} Variant={{.Variant}}'
~~~

This command shows the platform metadata of a local image. It does not replace verifying the binaries and native dependencies inside.

### 3.3. Checking Available Platforms in a Registry

With Buildx:

~~~bash
docker buildx imagetools inspect nginx:latest
~~~

This command displays the manifests and platforms published by the registry. It can also be used for private images:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

The output helps determine whether the tag has manifests for linux/amd64, linux/arm64, or other platforms.

Do not assume every tag in a repository has the same platform list. Some older or secondary tags may only support a single architecture.

### 3.4. Specifying Platform on Pull

By default, Docker usually selects the platform matching the daemon. You can specify it explicitly:

~~~bash
docker pull --platform linux/arm64 alpine:3.20
~~~

If the registry does not have a matching manifest, the pull may fail or report no matching manifest found. Do not use a platform override to mask a missing architecture-specific artifact; build or release that platform intentionally.

## 4. Why Do Wrong-Architecture Images Fail to Run?

Suppose an image contains a binary built for ARM64 while the runtime is AMD64. The kernel may refuse to execute the binary with an incompatible format error, commonly appearing as:

~~~text
exec format error
~~~

This error is often related to a wrong architecture or invalid executable format, though not every exec format error is caused by a CPU mismatch. It can also occur if a script lacks a shebang, has wrong line endings, or is not a valid executable.

### 4.1. Symptoms and Verification Steps

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| exec format error | Wrong architecture or invalid executable format | Check image platform and executable file |
| no matching manifest | Registry lacks a manifest for the requested platform | Inspect the image index |
| GLIBC_x.y not found | Runtime glibc is older than the binary requires | Check symbol versions and base image |
| error while loading shared libraries | Missing shared library | Inspect ELF dependencies |
| script: not found even though file exists | Wrong shebang/interpreter or CRLF | Inspect the first line and line endings |
| Native module fails to load | ABI/runtime/libc mismatch | Check module build target and runtime version |

### 4.2. Inspecting Executable Files

In a debug environment with suitable tools:

~~~bash
file /app/server
readelf -h /app/server
readelf -l /app/server
~~~

The ELF header shows the machine architecture. The program header shows the required dynamic loader.

For untrusted binaries, prefer static analysis tools like file or readelf in an isolated environment. Do not run unknown executables on the host just to identify their architecture.

### 4.3. Comparing Image and Binary Platforms

You need to compare:

- Image platform metadata.
- Host/runtime architecture.
- Main binary architecture.
- Native extension or shared library architecture.
- ABI/libc required by the binary.

Image metadata can state linux/amd64 while containing an ARM64 binary because a pipeline copied the wrong artifact. Therefore, checking docker image inspect alone is insufficient.

## 5. Difference Between OS Platform and Base Image Distro

An OS platform like linux does not fully describe the distro. An image can be based on Debian, Ubuntu, Alpine, Fedora, or another minimal filesystem while all sharing the linux platform.

The distro affects:

- libc: glibc or musl.
- OpenSSL and native library versions.
- Package naming and package manager.
- CA trust store.
- Timezone and locale data.
- Dynamic loader path.
- User/group database.
- System utilities and filesystem layout.

### 5.1. Debian/Ubuntu vs. Alpine

Debian/Ubuntu typically use glibc. Alpine typically uses musl libc. A binary built on Debian may require glibc and fail to run directly on Alpine.

For example, both are linux/amd64:

~~~text
Build environment: Debian + glibc
Runtime environment: Alpine + musl
~~~

The CPU architecture matches, yet the libc ABI can mismatch. This is a common cause of failures when switching an image to Alpine solely to reduce size.

Solutions:

- Build binaries in an environment compatible with the runtime.
- Use a runtime base image from the same distro family.
- Use a static binary if appropriate.
- Provide the exact runtime libraries, loader, and ABI.
- Test native extensions in the final image.

### 5.2. Distro and Library Versions

A binary built with a newer glibc version may require symbol versions that an older runtime does not provide. Conversely, a newer runtime can usually provide older symbols, though specific ABIs and dependencies must still be checked.

Do not just pin a generic distro tag and ignore that the tag can be updated. Record the base image digest and rebuild in a controlled manner to receive security patches.

### 5.3. Distroless and Scratch

Distroless and scratch can still be linux/amd64 or linux/arm64. They are not separate CPU architectures.

- Distroless keeps a curated set of runtime files and libraries.
- Scratch starts as an empty filesystem.
- Static binaries can run in scratch if they need no loader or extra system files.
- Dynamic binaries require a compatible dynamic loader and shared libraries.

Choosing a minimal image does not eliminate OS/CPU compatibility requirements. It makes identifying exact dependencies even more critical.

## 6. Kernel and Host OS Compatibility

Linux containers share the Linux kernel with the host. The image provides user-space, while the kernel provides system calls, scheduler, memory management, network stack, and filesystem interfaces.

### 6.1. Kernel Version and System Calls

An application or runtime may require newer system calls or kernel features than the host provides. In that case, an image can match linux/amd64 and still fail or lack features on an older host kernel.

Factors to check:

- Kernel version and kernel configuration.
- System calls used by the application/runtime.
- Cgroup v1 vs. v2 and available controllers.
- Namespace and filesystem features.
- Seccomp profiles, AppArmor, or SELinux policies.
- Drivers and network/storage plugins.
- CPU features required by the binary.

A container cannot bring its own newer kernel to replace the host kernel. If newer kernel features are required, upgrade the host/VM or choose a compatible approach.

### 6.2. Newer Kernel and Older User-Space

An older Linux user-space can usually run on a newer kernel within compatibility bounds, though testing is still required. A newer kernel does not automatically make all user-space libraries compatible with one another.

### 6.3. Older Kernel and Newer User-Space

A newer image may assume the kernel provides system calls or features not yet present on the host. In this situation, inspect the kernel requirements of the runtime and application. Do not work around this by changing image platform metadata.

## 7. Windows Containers and Linux Containers

Windows and Linux have different kernel models. Docker can manage both container types, but the image OS must match the runtime environment.

### 7.1. Linux Containers on Windows

Docker Desktop typically runs Linux containers inside a Linux VM. Linux containers use that VM's kernel. Therefore, when Docker Desktop is in Linux container mode, linux/amd64 or linux/arm64 images are selected based on the VM/runtime platform and emulation support if available.

A Windows host does not mean a Linux image will run directly on the Windows kernel.

### 7.2. Windows Containers

Windows container images are based on Windows user-space and must be compatible with the Windows host kernel/build according to Microsoft's support rules.

Common base images include:

- Windows Server Core.
- Nano Server.
- Supported version-specific Windows base images.

Windows image tags often include version info, such as LTSC releases. Do not select Windows images solely by CPU architecture; consider the Windows version/build and isolation mode.

### 7.3. Process Isolation vs. Hyper-V Isolation

Windows containers can run with process isolation or Hyper-V isolation:

- **Process isolation:** containers share the host's Windows kernel. Consequently, compatibility requirements between image and host build are stricter.
- **Hyper-V isolation:** each container receives an isolated Windows kernel inside a utility VM. This increases the isolation boundary and can allow a broader set of image/host version combinations according to the support matrix.

Not every Windows host/image combination is supported. Check the compatibility matrix and requirements for the specific Windows version before deploying.

### 7.4. Docker Desktop Container Mode Switching

On Windows, Docker Desktop can switch between Linux containers and Windows containers depending on version/configuration. A Linux image cannot run while the daemon is in Windows container mode, and vice versa.

When encountering platform errors, verify which mode Docker Desktop is using before changing the Dockerfile or rebuilding the image.

## 8. Building Multi-Architecture Images

Multi-architecture images allow a single tag to serve multiple platforms. When a user pulls on each platform, the registry client selects the matching manifest.

Buildx is a common tool for building and pushing multi-platform images.

### 8.1. Checking Builders and Supported Platforms

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Builders can use different drivers and support different platforms. If QEMU emulation is needed, the builder may require binfmt handlers installed and registered on a suitable host.

Do not assume the default builder can build every platform simply because the Docker CLI accepts the --platform flag.

### 8.2. Building and Pushing Multiple Platforms

Example:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0 \
  --push .
~~~

Buildx creates artifacts for each platform and pushes an index/manifest list to the registry. With some drivers, multi-platform builds must be pushed directly or exported in a suitable format; not every output can be loaded into the local Docker image store in the same way.

After pushing, inspect:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Confirm that the index contains all expected platforms.

### 8.3. Building a Specific Platform

~~~bash
docker buildx build \
  --platform linux/arm64 \
  -t registry.example.com/team/api:1.0-arm64 \
  --push .
~~~

This approach is useful when build pipelines separate each architecture or want to publish separate tags. However, if the goal is one multi-architecture tag, you must create an index combining the manifests.

### 8.4. Building and Loading Locally

For a single platform, you can use:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  -t local/api:test .
~~~

--load typically exports a single-platform image into the local image store. Multi-platform outputs may require pushing to a registry or using an output compatible with your configured builder/image store.

## 9. BUILDPLATFORM and TARGETPLATFORM in Dockerfiles

Buildx provides automatic build arguments such as:

- BUILDPLATFORM: platform where the build stage is running.
- BUILDOS and BUILDARCH: OS/architecture of the build environment.
- TARGETPLATFORM: platform requested for the output image.
- TARGETOS and TARGETARCH: target OS/architecture.
- TARGETVARIANT: target variant if present.

These variables are useful during cross-compilation so build tools run natively on the build machine while producing binaries for another platform.

### 9.1. Go Cross-Compilation Example

~~~dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24 AS build

ARG TARGETOS
ARG TARGETARCH
ARG TARGETVARIANT

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/server ./cmd/server

FROM alpine:3.20 AS runtime

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app

WORKDIR /app
COPY --from=build --chown=10001:10001 /out/server /app/server

USER 10001:10001
ENTRYPOINT ["/app/server"]
~~~

The build stage runs on BUILDPLATFORM so the compiler does not need to emulate the target CPU. The Go compiler generates binaries according to TARGETOS and TARGETARCH. The runtime stage specifies no separate platform, so it defaults to the build's target platform.

This example assumes the Go binary can be built statically with CGO_ENABLED=0 and needs no extra CA or timezone data. If the application requires CGO, native libraries, or a specific architecture variant, configure the corresponding toolchain and dependencies. TARGETVARIANT is not automatically used by every compiler; the pipeline must handle it when needed.

### 9.2. Cross-Compilation vs. Emulation

- **Cross-compilation:** the compiler runs on the build platform but produces artifacts for the target platform.
- **Emulation:** the build or runtime environment emulates the instruction set of another platform.
- **Native build:** the compiler and runtime execute directly on the same target architecture.

Cross-compilation is usually fast and efficient for languages with strong support. However, native dependencies, CGO, package installation scripts, or running executable tests may still need to run on the target platform.

Emulation allows running commands for another platform during build, though it can be slower and does not guarantee every workload behaves identically to native execution.

### 9.3. When to Use FROM --platform=$BUILDPLATFORM?

Use it when a build stage has a compiler/toolchain that runs natively on the builder machine while producing artifacts for TARGETPLATFORM. Do not mechanically set every stage to BUILDPLATFORM; the runtime stage must have the filesystem and dependencies for the target.

If no platform is specified for FROM, BuildKit typically uses the build's target platform for that stage. Explicitly verify the platform of each stage to avoid accidentally copying wrong-architecture binaries.

## 10. Native Dependencies and Cross-Compilation

Not every application can be cross-compiled simply by setting GOARCH or TARGETARCH.

Dependencies may include:

- CGO and C/C++ libraries.
- Python native wheels.
- Node.js native addons.
- Java JNI libraries.
- Rust crates using native system libraries.
- OpenSSL, libpq, libxml2, or graphics libraries.
- Binaries invoked via subprocess.

### 10.1. Go with CGO

If CGO_ENABLED=1, the C compiler and target libraries must be compatible with the target architecture, libc, and ABI. Cross-compiling from AMD64 to ARM64 requires a matching cross-compiler and sysroot, or building on a native ARM64 builder.

Do not just set GOARCH=arm64 and assume every C dependency compiles properly.

### 10.2. Python Native Wheels

A wheel can depend on:

- Python ABI version.
- OS platform tag.
- CPU architecture.
- glibc/musl compatibility.
- System shared libraries.

Building wheels on linux/amd64 and copying them to linux/arm64 is invalid if the wheels contain AMD64 binaries. Use pip or build tools to produce platform-specific wheels, or install dependencies inside a stage running the target platform.

### 10.3. Node.js Native Addons

Packages such as image processing modules, database drivers, or cryptography libraries can contain native addons. node_modules built on AMD64 should not be copied verbatim to ARM64 if native binaries are present.

Install production dependencies in the target stage or use a build stage with the matching target platform. Test importing all native modules in the final image.

### 10.4. Java and JNI

Java bytecode is generally CPU-independent, but the JVM and JNI libraries are not. The JRE must match the target platform; native libraries must match the architecture, OS, and ABI.

A JAR can run on both AMD64 and ARM64 if it contains no native dependencies or bundles the proper native libraries for each platform.

### 10.5. Rust and C/C++

Cross-compilation requires the right target triple, linker, sysroot, and native libraries. A Linux x86_64-unknown-linux-gnu binary is not equivalent to aarch64-unknown-linux-musl. Verify both the target triple and the runtime libc.

## 11. QEMU and binfmt_misc

QEMU user-mode emulation can allow running executables of another architecture inside a Linux build environment. Buildx commonly integrates with binfmt_misc so the kernel routes target executables to a registered emulator.

### 11.1. When Is Emulation Needed?

Emulation is useful when:

- Build scripts must execute target binaries during a build stage.
- A package manager or test command needs to run on the target platform.
- No native builder is available for the target architecture.
- Quick behavior checks are needed before native hardware is available.

### 11.2. Limitations of Emulation

- Builds can be significantly slower.
- Certain syscalls or specialized workloads may not work properly.
- Performance tests are not representative of native execution.
- Some compilers/JITs or package builds may fail.
- Emulation does not replace testing on real hardware.

If builds require heavy native operations or complex native extensions, a native builder is usually more reliable.

### 11.3. Do Not Confuse Emulation with Multi-Architecture Images

QEMU lets one host run executables of another architecture via emulation. A multi-architecture image index lets a registry distribute the right manifest. The two concepts complement each other but serve different roles:

- Manifest index solves selecting the right artifact.
- QEMU solves executing certain binaries whose architecture differs from the host CPU.
- Cross-compilation produces binaries for the target architecture without executing them on the build host.

## 12. Windows Version Compatibility

Windows containers impose additional operating system version constraints. A Windows image does not merely need windows/amd64; it may also require a specific Windows build.

Before choosing a base image:

- Identify the Windows Server host version/build.
- Inspect the Windows base image tag.
- Determine process isolation vs. Hyper-V isolation.
- Check the official compatibility matrix for the image/host combination.
- Confirm the runtime and orchestrator support that configuration.

### 12.1. Windows Base Images

Base images differ in footprint and API surface. Nano Server is smaller but does not include every API or tool present in Server Core. Applications relying on older Windows APIs may require a fuller base image.

Do not pick Nano Server solely for its small size if the application or installer needs APIs absent from that image.

### 12.2. Process Isolation

With process isolation, the container shares the host kernel. Therefore, the Windows image version must belong to a supported combination with the host. If mismatched, the container may fail to start or hit compatibility errors.

### 12.3. Hyper-V Isolation

Hyper-V isolation runs the container in a utility VM with its own kernel. It can relax certain image-to-host version constraints per the support matrix, but requires a hypervisor and supporting configuration. It also has its own overhead and operational characteristics.

## 13. Docker Desktop, Apple Silicon, and Cross-Platform Development Environments

A developer laptop may have a different architecture from production servers. For example, Apple Silicon uses ARM64 while a production fleet may still run AMD64.

When Docker Desktop runs Linux containers on Apple Silicon:

- Linux containers use the Linux VM's kernel.
- linux/arm64 images are typically chosen naturally.
- linux/amd64-only images can run via emulation if supported by configuration.
- Native modules must be built for the platform the container runs on.
- Buildx can produce both linux/amd64 and linux/arm64 for unified distribution.

### 13.1. Avoiding Accidental Developer-Only Builds

If you build and push an image on ARM64 without specifying platforms or creating a multi-platform index, the image may contain only ARM64. AMD64 production nodes will then fail to pull a matching manifest.

Conversely, always forcing linux/amd64 on an ARM64 laptop causes local tests to run under emulation and may hide differences in native dependencies on ARM64.

### 13.2. Multi-Platform Builds in CI

A pipeline can build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.5.0 \
  --push .
~~~

Then test on native AMD64 and ARM64 runners if available. If only one platform is tested, clearly document the limitation and do not claim the other platform has been verified.

### 13.3. Docker Desktop Resource Settings

Docker Desktop allocates CPU and memory to its Linux VM. A container can run on the right architecture and still run out of resources due to VM limits. When diagnosing slowness or OOMs, distinguish container resource limits from the overall limits of the Linux VM and host.

## 14. Verifying Multi-Architecture Images After Release

A successful build alone does not prove the tag has all platforms or valid artifacts.

### 14.1. Inspecting the Index

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:1.0
~~~

Confirm that expected platforms appear in the list. Record the index digest and respective manifest digests if per-platform traceability is needed.

### 14.2. Pulling Specific Platforms

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/api:1.0
docker pull --platform linux/arm64 registry.example.com/team/api:1.0
~~~

If the environment can pull both, inspect metadata and run smoke tests. A successful pull only proves the registry can serve the manifest/layers; it does not prove the application runs.

### 14.3. Inspecting Local Images

~~~bash
docker image inspect registry.example.com/team/api:1.0 \
  --format 'OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}} ID={{.Id}}'
~~~

After pulling a specific platform, inspect the selected local image. To compare two platforms simultaneously, use separate test tags or save each platform's digest/metadata before overwriting the local image.

### 14.4. Running Smoke Tests

~~~bash
docker run --rm --platform linux/arm64 \
  registry.example.com/team/api:1.0 \
  --version
~~~

This command is only an example; replace it with an application-appropriate health/smoke command. For services, verify startup, endpoints, dependencies, and shutdown.

Do not run an arbitrary command if the application does not support --version. Define the test command in the Dockerfile or pipeline.

## 15. Designing Pipelines for Multiple OSes and CPU Architectures

A reliable pipeline explicitly defines output platforms, build methods, and test environments.

### 15.1. Build and Test Matrix

Example Linux matrix:

| Stage | linux/amd64 | linux/arm64 |
|---|---|---|
| Build | Build AMD64 artifact | Build ARM64 artifact |
| Dependency | Check native libraries | Check native libraries |
| Unit test | Run on matching runner | Run on matching runner |
| Image test | Pull/run AMD64 manifest | Pull/run ARM64 manifest |
| Security scan | Scan image manifest | Scan image manifest |
| Release | Push shared index | Push shared index |

For Windows, add a matrix of Windows host/build versions and isolation modes. Do not fold Windows images into the same assumptions used for Linux tests.

### 15.2. Native Builders vs. Cross Builders

Available options:

- Native AMD64 runner.
- Native ARM64 runner.
- Buildx builder with QEMU.
- Cross-compiler toolchain.
- Dedicated remote builder.

Choose the method based on workload. Cross-compilation fits sources with toolchain support; QEMU fits certain build/test steps; native runners are usually best for final verification and workloads with complex native dependencies.

### 15.3. Recording Provenance

Each image release should record:

- Source revision.
- Build workflow/version.
- Base image digest.
- Target platform list.
- Toolchain version.
- Dependency lockfile.
- Image index digest.
- Per-platform manifest digests.
- SBOM and build provenance if supported by the workflow.
- Test results on each platform.

This aids traceability when one platform fails while another continues working.

### 15.4. Do Not Reuse Wrong-Architecture Artifacts

Do not build once on AMD64 and copy that binary into every platform stage. For artifacts containing machine code, each target needs its own matching binary. Data-only files such as configs, HTML, Java bytecode, or source files can often be shared, though runtime/dependencies must still be evaluated.

## 16. Inspecting Binary and Image Dependencies

When an image fails to run on the target platform, inspect layer by layer.

### 16.1. Inspecting Image Metadata

~~~bash
docker image inspect example/api:1.0
docker buildx imagetools inspect example/api:1.0
~~~

Identify the OS, architecture, variant, and corresponding manifest.

### 16.2. Inspecting ELF Architecture and Loader

In a debug/build environment:

~~~bash
file /app/server
readelf -h /app/server
readelf -l /app/server
~~~

Compare the machine type and interpreter path. For dynamic binaries, inspect dependencies with appropriate tools in a compatible environment.

### 16.3. Checking Shared Libraries

~~~bash
ldd /app/server
~~~

Only run ldd on trusted binaries. If a library shows not found, inspect runtime packages and search paths. For musl, glibc, or untrusted binaries, use compatible analysis tools rather than assuming ldd behaves identically across all distros.

### 16.4. Inspecting Native Modules

For Node.js, Python, or Java JNI, inspect native extension files and platform tags. Do not rely solely on package manifests; packages may download binaries dynamically or compile modules during installation.

### 16.5. Checking the Actual Process Architecture

Inside a Linux container with a shell and appropriate utilities:

~~~bash
uname -m
getconf LONG_BIT
~~~

uname -m reports the architecture seen by the kernel environment; it does not always prove the application binary was built for the same architecture when emulation is active. Direct inspection of executable files remains necessary.

## 17. Common Errors and Troubleshooting

**no matching manifest for requested platform.** The registry has no matching manifest, or the tag only published a single platform. Inspect the index, build/push the missing platform, or choose a tag supporting the target platform.

**exec format error.** Binary has the wrong architecture, invalid executable format, or script has an invalid interpreter. Check file output, ELF header, shebang, and line endings.

**Binary runs on Debian but fails on Alpine.** Likely a libc or shared library difference. Build in a compatible environment or select an appropriate runtime base image.

**GLIBC version not found.** The binary requires newer glibc symbols than the runtime provides. Use a base image with compatible glibc or build against an appropriate baseline.

**Image runs on ARM64 but not AMD64.** The tag/index may only contain ARM64, or the AMD64 artifact was built/copied incorrectly. Check the manifest and binary for each platform.

**Image runs on laptop but fails on server.** Architecture, OS, kernel, runtime, CPU features, environment, or mounts may differ. Collect platform and digest details from both environments.

**Native module fails to load.** Check the module's ABI, libc, runtime version, and architecture.

**Buildx build is slow on another platform.** It is likely using QEMU emulation. Consider cross-compilation or native builders.

**Windows container fails to start.** Check Docker Desktop mode, Windows host build, image tag, and process/Hyper-V isolation compatibility.

**Image matches OS/architecture but lacks system calls.** The host kernel may be too old, or a policy blocks the system call. Check kernel version, seccomp, and feature support.

**Multi-architecture image tested on only one machine.** Other manifests are unproven. Test on native runners or corresponding environments for each platform.

## 18. Platform-Aware Image Selection and Release Workflow

Follow this sequence:

1. List all target environments: OS, CPU architecture, variant, and runtime.
2. Identify the actual daemon/platform, including remote builders or Linux VMs.
3. Choose a base image with compatible distro, libc, and runtime.
4. Separate data-only dependencies from dependencies containing native code.
5. Determine the target platform for each artifact.
6. Deliberately choose native build, cross-compilation, or emulation based on dependencies.
7. Build images for each platform using Buildx.
8. Create a multi-platform index or separate tags per release policy.
9. Verify the index and manifest digests.
10. Inspect binary architecture, loader, and shared libraries.
11. Pull and run smoke/integration tests on each platform.
12. Check resources, networking, volumes, health, and shutdown.
13. Run security scans and generate an SBOM for the release artifact.
14. Store source revision, base digest, toolchain, platforms, and test results.
15. Monitor platform-specific errors after rollout.

Do not treat a successful Buildx push as final confirmation. Each platform needs at least one appropriate execution check.

## 19. Lab Exercise: Building a Multi-Platform Image with Buildx

This lab uses a simple Go application to create linux/amd64 and linux/arm64 images. It requires Docker Buildx, a test registry, and push permissions. Without a registry, you can build single platforms and load locally depending on your builder.

### 19.1. Create the Dockerfile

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

FROM gcr.io/distroless/static-debian12:nonroot

COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
~~~

This example assumes the Go application can be built statically without CGO and needs no extra runtime files. If CA certificates, timezone, or data files are needed, choose a suitable distroless base or copy those files into the runtime stage.

### 19.2. Check the Builder

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Ensure the builder supports the target platforms. If emulation is needed, check binfmt/QEMU according to your build environment documentation.

### 19.3. Build and Push Both Platforms

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/lab/platform-demo:1.0 \
  --push .
~~~

### 19.4. Inspect the Manifest Index

~~~bash
docker buildx imagetools inspect registry.example.com/lab/platform-demo:1.0
~~~

Confirm both linux/amd64 and linux/arm64 are present. Record the index digest and platform manifests if needed.

### 19.5. Pull and Inspect Each Platform Individually

~~~bash
docker pull --platform linux/amd64 registry.example.com/lab/platform-demo:1.0
docker image inspect registry.example.com/lab/platform-demo:1.0 \
  --format 'OS={{.Os}} Arch={{.Architecture}}'

docker pull --platform linux/arm64 registry.example.com/lab/platform-demo:1.0
docker image inspect registry.example.com/lab/platform-demo:1.0 \
  --format 'OS={{.Os}} Arch={{.Architecture}}'
~~~

The local tag may be overwritten by the most recently pulled image. To keep both simultaneously, use separate test tags or save each platform's digest/metadata separately.

### 19.6. Run Smoke Tests

~~~bash
docker run --rm --platform linux/amd64 \
  registry.example.com/lab/platform-demo:1.0

docker run --rm --platform linux/arm64 \
  registry.example.com/lab/platform-demo:1.0
~~~

The actual command must suit the application. If the builder uses emulation, smoke test results can confirm basic startup but do not replace tests on native hardware.

### 19.7. Record Results

~~~text
Image: registry.example.com/lab/platform-demo:1.0
Index digest: sha256:<index-digest>

linux/amd64:
- Manifest digest:
- Build method:
- Test host:
- Smoke test:
- Native dependency:

linux/arm64:
- Manifest digest:
- Build method:
- Test host:
- Smoke test:
- Native dependency:
~~~

Do not fill placeholders with fake digests. Obtain actual data from the registry and pipeline.

## 20. OS and CPU Image Compatibility Checklist

- [ ] Identified OS and architecture of every target environment.
- [ ] Distinguished physical host, Docker daemon, remote builder, and Linux VM.
- [ ] Inspected the image index and platform manifests.
- [ ] Recorded appropriate tag, index digest, and manifest digests.
- [ ] Checked platform metadata of local images.
- [ ] Verified actual binary architectures.
- [ ] Checked libc, ABI, dynamic loader, and shared libraries.
- [ ] Verified native modules and runtime ABIs.
- [ ] Identified kernel/system call requirements.
- [ ] Selected base images matching distro and OS version.
- [ ] Considered glibc/musl when using Alpine.
- [ ] Distinguished Linux containers from Windows containers.
- [ ] Checked Windows build and isolation mode when using Windows containers.
- [ ] Intentionally chosen native build, cross-compilation, or emulation.
- [ ] Verified builder supports target platforms.
- [ ] Built and published all required platforms.
- [ ] Tested each platform using matching runners/environments.
- [ ] Checked startup, health, networking, storage, and shutdown.
- [ ] Stored source revision, base digest, toolchain, and test evidence.
- [ ] Generated SBOM and scanned images per policy.
- [ ] Established a rebuild workflow when base images or runtimes are updated.

## 21. Conclusion

Container images depend on OS and CPU architecture because executables, runtimes, dynamic loaders, and native libraries must match the execution environment. Platform metadata helps registries select the right manifest, but it does not prove that the binaries and dependencies inside the image are truly compatible. You must also inspect distro, libc, ABI, kernel features, native modules, and runtime versions.

For multiple target environments, Buildx and multi-platform manifests enable distributing a single tag across architectures. Cross-compilation, native builders, and QEMU emulation are distinct build approaches, each with its own limitations. Release workflows should specify target platforms, record digests, verify binaries, and run tests on each platform. By understanding the boundary between image user-space, CPU architecture, and host kernel, teams can prevent platform mismatch errors and produce images that run consistently across development machines, CI, and production.
