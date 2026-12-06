# Compatibility Between CPU Architecture and Operating System

## Native Builds, Cross-Compilation, and Emulation with QEMU

A container image can run on multiple machines if it contains the right binaries, runtime, and libraries for the target platform. However, containers do not make binaries of one architecture automatically runnable on a different CPU architecture. A Linux/amd64 image typically contains x86-64 executables; a Linux/arm64 machine requires ARM64 executables or an appropriate compatibility layer. When building multi-platform images, development teams usually pick one of three approaches: building directly on a machine with the target architecture (native build), compiling from the build machine for the target architecture (cross-compilation), or using QEMU to emulate the target architecture while running build commands.

All three approaches can be combined in the same Dockerfile. For instance, a compiler runs natively on the build machine to create an ARM64 binary via cross-compilation; next, a test stage can execute the ARM64 binary via QEMU; the final image packages the binary and runtime for the right architecture. Choosing the right method reduces build time, avoids ABI dependency issues, and ensures released images can run on target hosts.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. Platform compatibility is a vital part of packaging: images must match the operating system, CPU architecture, ABI, native libraries, and runtimes present on deployment hosts.

### 1. Foundations of a Container Image

An image is more than application source code. It contains a filesystem and metadata for the runtime to create a container, including executables, libraries, configurations, and startup commands. For a binary to run, at least the following elements must be compatible:

- **Operating system:** Linux, Windows, or the corresponding operating system environment.
- **CPU architecture:** amd64/x86-64, arm64, arm/v7, 386, and other architectures.
- **CPU variant/features:** instruction sets or CPU variants required by the binary.
- **ABI and libc:** such as glibc or musl, library versions, and calling conventions.
- **Runtime:** JVM, Node.js, Python, .NET, or native runtimes required in the image.
- **Native dependencies:** JNI libraries, OpenSSL, native database drivers, plugins, or helper binaries.

Standard Linux containers share the host's kernel. A Linux/arm64 image does not bring its own ARM64 kernel to run on a Linux/amd64 host. It requires a compatible CPU, or an emulation layer such as QEMU user-mode to execute cross-architecture programs. Likewise, Windows container images require a compatible Windows host and compatibility mode; runnability cannot be inferred from CPU architecture names alone.

### 2. Reading Platform Names

Docker and BuildKit represent platforms in the form:

~~~text
os/architecture[/variant]
~~~

Examples:

| Platform | Meaning |
|---|---|
| linux/amd64 | Linux on x86-64 CPU |
| linux/arm64 | Linux on 64-bit ARM CPU |
| linux/arm/v7 | Linux on 32-bit ARM v7 variant |
| linux/386 | Linux on 32-bit x86 |
| windows/amd64 | Windows container on x86-64 architecture |

Both architecture and variant carry distinct meanings. Do not shorten linux/arm/v7 to linux/arm64; these are two different architectures/ABIs. For ARM, the variant can affect the instruction sets the binary is allowed to use.

An image's platform also does not capture every CPU requirement. An amd64 binary might be compiled requiring AVX2 or newer instruction sets; older amd64 machines lacking those instructions will still fail to run it. When distributing across multiple CPU generations, choose an appropriate baseline or publish controlled artifact variants.

### 3. Distinguishing Build Platform and Target Platform

In a multi-platform build workflow, there are two concepts:

- **Build platform:** the operating system and architecture of the machine running the compiler/build tools.
- **Target platform:** the operating system and architecture where the final artifact must run.

For example, the CI runner is Linux/amd64 while needing to release a Linux/arm64 image:

~~~text
Build platform:  linux/amd64
Target platform: linux/arm64
Compiler runs:   amd64
Output binary:   arm64
~~~

Native builds typically have the build platform match the target platform. Cross-compilation allows these two platforms to differ. Emulation allows runners to execute certain target-architecture programs despite having a physically different CPU.

Do not confuse the Docker daemon platform, the builder platform, and the image platform. They can differ. Use Buildx to inspect builders and specify targets explicitly during builds.

### 4. Native Builds

A native build means the compiler and build tools run on a machine whose architecture matches the target artifact. For instance, an ARM64 runner builds ARM64 binaries on an ARM64 CPU. Tools do not need to emulate another architecture's instruction set.

Advantages:

- Build and test performance are typically best.
- Freshly built binaries can run directly to test behavior on the target CPU.
- Reduces discrepancies caused by QEMU or cross-toolchains.
- Easy to use native dependencies only published for the runner's architecture.
- Ideal for performance testing, instruction-specific checks, and packages with native extensions.

Limitations:

- Requires runners or builders for every target architecture.
- Managing multiple machine types can increase cost and complexity.
- With many architectures, maintaining separate builder fleets can be expensive.

Example of a native build on an ARM64 runner:

~~~bash
docker buildx build --platform linux/arm64 -t registry.example.com/team/app:arm64 --load .
~~~

This command assumes the Buildx builder and local Docker image store support loading the selected platform. When building directly on an ARM64 machine with an appropriate builder, RUN commands in the Dockerfile execute natively.

### 5. Cross-Compilation

Cross-compilation means compiling on a build platform while producing binaries for a different target platform. The compiler runs on the build machine, while the target triple, sysroot, headers, libraries, and linker are configured for the target architecture/OS.

Simple Go example:

~~~bash
GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -o app-linux-arm64 .
~~~

This runs on an amd64 machine yet produces a Linux/ARM64 binary if the project and dependencies support that target. The Go compiler supports cross-compilation for many targets. When CGO is enabled, you also need a C cross-compiler, sysroot, and matching native libraries; setting GOARCH alone is insufficient.

Advantages:

- Compilers do not need to run under target-CPU emulation.
- Multiple targets can be built from a single runner.
- Build times are usually more predictable than running an entire toolchain through QEMU.
- Works well for languages/toolchains with clear target support.

Limitations:

- Must manage compilers, linkers, sysroots, and dependencies for the target.
- Build scripts may try to execute freshly compiled binaries; target binaries cannot run directly on the build host without emulation.
- C/C++ and packages with native dependencies are typically more complex than pure Go.
- Compilation passing does not prove the binary runs properly on target hardware.

Cross-compilation solves the binary creation step; it does not automatically solve test steps, code generation, or package scripts that need to execute the target program.

### 6. Cross-Compilation with Docker BuildKit

BuildKit provides automatic build arguments to distinguish build and target platforms:

| Argument | Meaning |
|---|---|
| BUILDPLATFORM | Platform of the builder |
| BUILDOS | Operating system of the builder |
| BUILDARCH | Architecture of the builder |
| BUILDVARIANT | Variant of the builder if present |
| TARGETPLATFORM | Target platform of the image |
| TARGETOS | Target operating system |
| TARGETARCH | Target architecture |
| TARGETVARIANT | Target variant if present |

These automatic platform ARGs can be used in FROM. To use them inside a stage's RUN instructions, declare the corresponding ARG after FROM in that stage.

Go cross-compilation Dockerfile pattern:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -trimpath -o /out/app .

FROM --platform=$TARGETPLATFORM alpine:3.20
RUN adduser -D -u 10001 app
COPY --from=build /out/app /usr/local/bin/app
USER 10001
ENTRYPOINT ["/usr/local/bin/app"]
~~~

In the build stage, the compiler image runs on BUILDPLATFORM so QEMU is not needed merely to run the Go compiler. BuildKit supplies TARGETOS and TARGETARCH for the platform being built; go build creates the target binary. The final stage uses the target platform to obtain the matching runtime filesystem.

This example uses CGO_ENABLED=0 to avoid depending on a C compiler and native libc. If the app requires CGO, pick a cross-compile toolchain and target libraries, or use native builders/emulation for steps that need to run target binaries.

### 7. Cross-Compilation with C and C++

C/C++ cross-compilation requires more than switching architecture flags:

- Cross-compiler, such as a compiler targeting aarch64.
- Matching binutils/linker.
- Sysroot containing target headers and libraries.
- Target libc and ABI matching the runtime image.
- Package config pointing to target libraries without accidentally pulling build-host libraries.
- CPU flags and instruction baseline compatible with target machines.

Illustrative example with a GNU toolchain for ARM64:

~~~bash
aarch64-linux-gnu-gcc --sysroot=/opt/sysroots/arm64 -O2 -o app main.c
~~~

Compiler name and sysroot are examples; actual packages/toolchains depend on the distro and target. With CMake, a toolchain file usually declares system name, processor, compiler, sysroot, and search paths. With Autoconf, --build and --host flags distinguish the build machine from the execution machine.

A common error occurs when a configure script compiles a test program and then tries to run it. When target differs from build, the test program cannot run without QEMU or an alternate check mechanism. Use cache variables, cross-compiling emulators, or proper toolchain configs instead of assuming all configure checks can execute.

### 8. What Is Emulation?

Emulation simulates the behavior of another architecture or device so programs compiled for the target can execute in the host environment. In multi-platform image builds, the common approach is QEMU user-mode combined with Linux binfmt_misc.

For example, a Linux/amd64 runner can execute Linux/arm64 executables via QEMU user-mode if the appropriate QEMU binary is registered and permitted by the runtime/build environment. Target compilers or package scripts can run inside an ARM64 stage despite the runner having an amd64 physical CPU.

Emulation is useful when:

- Build scripts must execute freshly compiled target binaries.
- Package managers in target stages need to run post-install scripts for the target architecture.
- Toolchains lack full cross-compilation modes.
- Basic smoke tests for the target are desired before native runners are available.

Drawbacks:

- Typically slower than native execution, especially for CPU-intensive workloads.
- Some system calls, kernel features, or hardware behaviors may differ from real environments.
- Debugging and profiling can be harder.
- Does not replace native testing for performance, concurrency, drivers, or CPU-dependent behavior.

### 9. QEMU User-Mode vs. QEMU System-Mode

QEMU has different modes of operation:

| Mode | Description | Use Case |
|---|---|---|
| User-mode emulation | Runs user-space executables of another architecture, translating instructions and forwarding system calls to the host kernel | Running target commands/build tools inside container builds |
| System-mode emulation | Simulates a full machine/board, CPU, and devices to boot a guest operating system | Booting a guest OS or near-isolated full-system testing |

Multi-platform container builds typically use QEMU user-mode. It does not boot a complete ARM64 kernel inside each container. The container still relies on the host kernel; QEMU assists in executing cross-architecture user-space binaries.

QEMU system-mode emulates an entire machine and can run a guest kernel, but it is usually not the default mechanism for building multi-architecture container images.

### 10. QEMU Combined with binfmt_misc

On Linux, binfmt_misc lets the kernel hand off execution of a binary format to a registered interpreter. When QEMU user-mode is registered for an architecture, the kernel can invoke QEMU whenever it encounters an ELF binary of that architecture.

Overview flow:

~~~text
Docker BuildKit runs command in target stage
                 |
                 v
       Kernel receives ELF executable
                 |
                 v
      binfmt_misc identifies architecture
                 |
                 v
          QEMU user-mode
                 |
                 v
     Executes target binary on host CPU
~~~

Registering interpreters typically requires administrative privileges on the Linux host and kernel support for binfmt_misc. Many Docker Desktop environments or CI runners integrate compatible mechanisms, yet availability should not be assumed on every machine.

You can inspect builders and supported platforms:

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Builder inspection output shows the driver and advertised platforms. The platform list does not replace an actual build/run test; nor does it guarantee every target binary or system call will succeed.

If QEMU handlers must be installed, follow a platform-administrator-approved process using trusted images/tools. Some guides run containers registering binfmt with privileged host permissions; this alters machine-level execution configuration and should not be run arbitrarily on shared or production runners.

### 11. Multi-Platform Builds with Docker Buildx

Buildx enables building an image for multiple target platforms:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/service:1.0 \
  --push .
~~~

BuildKit produces artifacts for each platform and publishes a manifest list/index pointing to the matching image manifests. When a client pulls the image by tag on a host, the registry/client picks the manifest matching the host platform.

With a multi-platform repository/tag, users pull the same tag yet receive different image manifests per architecture. This is the standard way to distribute multi-architecture images.

This command uses --push because registries can store multi-platform manifest lists. Whether --load works for multiple platforms depends on the image store and Docker version; classic image stores typically only load one platform per export. Check builder/local image store capabilities before choosing an output.

### 12. Choosing Native, Cross-Compile, or QEMU

| Criterion | Native Build | Cross-Compilation | QEMU Emulation |
|---|---|---|---|
| Compiler runs on | CPU/build platform matching target | Build platform differing from target | Usually runs target commands under emulation |
| Performance | Usually highest | Usually high | Usually lower than native |
| Toolchain | Target native toolchain | Requires suitable cross toolchain/sysroot | Can use target toolchain as if running natively |
| Running target tests | Directly | Needs native runner or emulation | Can run basic user-space tests |
| Target hardware dependency | Yes | Less at compile step | No target CPU needed, though emulation limits apply |
| Best fit | Accurate releases/tests, native dependencies | Languages with strong cross-compile support | Build steps needing target execution, fallback for cross-arch runners |

No single option fits every project. You can use cross-compilation for compiling to save time, QEMU for smoke tests, and native runners for integration/performance tests.

### 13. Multi-Stage Builds: Keep Compilers in the Build Stage

Docker multi-stage builds separate toolchains from runtime images. For multi-platform setups, the build stage can run on BUILDPLATFORM while the runtime stage targets TARGETPLATFORM.

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.23 AS build
WORKDIR /src
COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/service .

FROM alpine:3.20
RUN adduser -D -u 10001 service
COPY --from=build /out/service /usr/local/bin/service
USER 10001
ENTRYPOINT ["/usr/local/bin/service"]
~~~

The build stage contains the Go toolchain and build dependencies. The runtime stage contains only the binary and components needed to run. When Buildx builds multiple platforms, target args change per target build.

Notes:

- Runtime base image must support the target platform.
- If the binary is dynamically linked, the runtime must have compatible ABI/libc and libraries.
- Alpine uses musl; binaries built with glibc may fail without an appropriate compatibility layer.
- Users, certificates, timezone data, and required runtime files must be added to the final stage.
- Do not accidentally copy binaries built for the host platform into the target image.

### 14. Example Cross-Compiling Go for amd64 and arm64

Two platforms can be built in a single command:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/go-api:1.0 \
  --push .
~~~

With a Dockerfile using TARGETOS/TARGETARCH as shown earlier, BuildKit runs the build stage on BUILDPLATFORM and passes target args for each platform. The Go compiler generates separate binaries for each target without running the compiler under QEMU.

If the application uses CGO, you must provide a C compiler and libraries for each target. For example, setting CGO_ENABLED=1 when only the amd64 host gcc is installed may produce wrong-target binaries or linking errors. In that case, choose one of these paths:

- Install matching cross-compilers and sysroots.
- Use native builders for each target.
- Run target stages under QEMU to use the target's native toolchain, accepting the performance cost.

### 15. Inspecting Binary and Image Architectures

Do not rely solely on tags. You can inspect image metadata:

~~~bash
docker buildx imagetools inspect registry.example.com/team/service:1.0
~~~

This command displays the manifest/index and child manifest platforms if the registry stores a multi-platform image.

For Linux binaries, use file or readelf in an environment with those tools:

~~~bash
file ./service
readelf -h ./service
~~~

ELF header info reports the class and machine architecture. For dynamic binaries, inspect interpreter/loader and shared library dependencies using suitable tools, such as readelf -l or ldd in a compatible environment. Do not run ldd on untrusted binaries on sensitive machines without understanding implementation details; use static analysis tools when needed.

Check the platform detected by the Docker daemon:

~~~bash
docker version --format '{{.Server.Os}}/{{.Server.Arch}}'
docker info --format '{{.OSType}}'
~~~

Daemon output describes the server/host environment Docker Engine is using. On Docker Desktop, the Linux container host may run inside a VM; the Windows/macOS desktop platform is not necessarily the Linux daemon's platform.

### 16. Detecting Wrong-Architecture Images or Binaries

Common errors:

| Symptom | Possible Cause | How to Check |
|---|---|---|
| exec format error | Wrong-architecture binary, script missing shebang, or invalid executable format | Inspect ELF header, file type, and shebang |
| no such file or directory even though binary exists | Dynamic loader or interpreter missing from image | Inspect ELF interpreter and libc |
| Illegal instruction | Binary uses CPU instructions unsupported by the host | Check CPU baseline and compiler flags |
| Entrypoint reports exec format error | Incompatible target entrypoint or malformed script | Check image platform, binary, and line endings |
| QEMU runs very slowly | Emulation overhead, especially CPU-heavy compiles/tests | Use cross-compilation or native builders |
| Build succeeds but runtime fails | Runtime base image lacks libraries/ABI or binary targets wrong platform | Check dependencies and test on target |
| One platform works, another fails | Native dependency or architecture-dependent code path | Build/test each platform separately and inspect manifests |

exec format error is not always caused by CPU architecture. Scripts missing a shebang, having a BOM, or corrupted files can trigger similar errors. Identify the executable type before changing platforms.

### 17. QEMU Is Not a Container Virtual Machine

QEMU user-mode does not create a complete virtual machine with a separate guest kernel per container. It translates target user-space executable instructions and handles host-kernel interactions via user-mode emulation. Container namespaces, cgroups, and filesystem isolation are still provided by the host kernel.

This has several implications:

- Containers still use the host kernel; QEMU does not turn a Linux/amd64 kernel into a Linux/arm64 kernel.
- Some behaviors depending on syscalls, kernel versions, CPU features, or devices may differ from real target machines.
- QEMU suits many user-space builds/tests, yet cannot replace testing drivers, kernel modules, or hardware.
- Emulated builds can be noticeably slower for CPU-heavy compilers or test suites.

If you need to test kernels, drivers, or full-system behavior of another architecture, consider physical machines, system-mode VMs, or matching native CI environments.

### 18. Optimizing Multi-Architecture Builder Strategies

A practical strategy may combine:

1. **Cross-compilation** for languages with strong target support so compilers run natively on shared runners.
2. **QEMU** for small steps requiring target binary execution during a build stage.
3. **Native builders** for integration tests, performance, native dependencies, and release verification.
4. **Multi-platform manifests** to publish one tag pointing to the image matching each platform.

If multiple runners are available, Buildx can use a multi-node builder with one node per architecture. BuildKit can then dispatch target builds to matching nodes, reducing the need for emulation. Node setups must ensure trust, caches, and registry credentials are properly managed.

Do not assume QEMU is the fastest option simply because you avoid provisioning target runners. Weigh total cost including build duration, reliability, debugging time, caching, and testing needs.

### 19. Caching and Dependencies in Multi-Platform Builds

Build caches can be reused between steps, yet platform-dependent outputs must remain distinct. A cache containing amd64 binaries must not be reused as arm64 binaries. BuildKit tracks cache by instruction/inputs, though custom cache mounts or scripts managing caches manually must include the target platform in cache keys whenever data varies by architecture.

For example, Go module caches can share source dependencies, whereas directories holding object files or target-dependent binaries should be partitioned by TARGETOS/TARGETARCH. For C/C++, separate build directories and package caches by toolchain/target triple.

When building multiple platforms, label platforms clearly in tags or artifact metadata if storing individual images; if publishing a shared manifest list, keep child manifest digests for traceability.

### 20. Testing Images on Target Platforms

Verification workflows should include multiple levels:

- **Build check:** successful build for each platform.
- **Static inspection:** check manifests, ELF architecture, loader, and dependencies.
- **Smoke test:** run the binary/container and check basic startup/health, optionally via QEMU.
- **Native integration test:** run on a target machine or same-architecture runner to verify networking, storage, native libraries, and real behavior.
- **Performance test:** run on the target CPU if performance is a requirement.

Do not treat a successful build under QEMU as sufficient proof that the image behaves identically on target hardware. Test in real deployment environments, especially for apps using JNI, database extensions, native cryptography, multimedia, GPUs, or specialized system calls.

### 21. Lab Exercise: Building Multi-Architecture Images

Create a Go Dockerfile following the cross-compilation pattern, then verify the builder:

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

Build and push both platforms:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/lab/hello:1.0 \
  --push .
~~~

Inspect manifests:

~~~bash
docker buildx imagetools inspect registry.example.com/lab/hello:1.0
~~~

On an amd64 machine, pull/run that tag; on an ARM64 machine, pull/run the same tag. Each host will pick the matching manifest if the registry stores all platforms. If only one machine type is available, test another platform via QEMU if emulation is configured:

~~~bash
docker run --rm --platform linux/arm64 registry.example.com/lab/hello:1.0
~~~

If the command fails to run, check whether the builder/runtime has QEMU handlers. Never install handlers by running privileged containers on shared machines without administrator approval.

### 22. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using BUILDARCH instead of TARGETARCH to compile | Produces binaries for runner architecture instead of image architecture | Use TARGETOS/TARGETARCH for target artifacts |
| Letting compiler stages run on target platform needlessly | Compiler runs via QEMU emulation, slow builds | Use FROM --platform=$BUILDPLATFORM for cross-compile toolchains |
| Cross-compiling then running target test binaries directly on host | exec format error | Use QEMU or native target runners |
| Putting glibc binaries into an incompatible musl runtime | Missing loader/shared libraries | Align libc/ABI or intentionally build static binaries |
| Not verifying CPU baseline | Illegal instruction on older machines | Select an appropriate target CPU baseline |
| Publishing only amd64 manifests | ARM64 hosts cannot pull compatible images | Build/push multi-platform manifests |
| Assuming QEMU matches real hardware | Misses native/performance bugs | Run native integration tests |
| Sharing one cache across all targets | Mixes object files/binaries across architectures | Include target platform/toolchain in cache keys |
| Using --load for multi-platform when image store lacks support | Only one platform loads or command fails | Push to registry or use a supporting image store |

### 23. Method Selection Checklist

- [ ] Accurately identified OS, architecture, and variant of each runtime environment.
- [ ] Explicitly separated build platform and target platform.
- [ ] Checked whether compilers/toolchains support cross-compilation.
- [ ] For C/C++, prepared matching cross-compiler, sysroot, linker, and target libc.
- [ ] For Go, distinguished CGO_ENABLED=0 from toolchain needs when CGO is enabled.
- [ ] Used BUILDPLATFORM for compiler stages when native compilers are needed.
- [ ] Used TARGETOS/TARGETARCH/TARGETVARIANT to produce right-target artifacts.
- [ ] Used QEMU only when builds/tests must execute cross-architecture binaries.
- [ ] Confirmed binfmt_misc/QEMU is configured on builders if using emulation.
- [ ] Avoided running arbitrary privileged binfmt installers on shared runners.
- [ ] Built and published multi-platform manifests via Buildx.
- [ ] Inspected manifests and binary architectures after building.
- [ ] Ran native target testing for critical releases.
- [ ] Separated caches by platform for architecture-dependent outputs.
- [ ] Recorded image digests and platforms in release metadata.

Native builds execute toolchains on the target architecture and generally produce testing results closest to real hardware. Cross-compilation produces target binaries using compilers running on the build host, fitting toolchains with clear target support and often proving efficient for CI. QEMU user-mode enables running cross-architecture executables via emulation, useful when build scripts or smoke tests must run target binaries, though with overhead and limits compared to real hardware. With Docker Buildx, all three can work together: compilers run on BUILDPLATFORM, artifacts are built for TARGETPLATFORM, QEMU handles required target steps, and releases are verified on native runners before publishing multi-platform manifests.
