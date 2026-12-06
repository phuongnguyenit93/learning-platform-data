# Native Libraries and Differences Between glibc and musl

> **Chapter:** CPU Architecture and Operating System Compatibility

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. When running applications inside Linux containers, compatibility does not depend solely on CPU architecture such as amd64 or arm64. Binaries also depend on the operating system's ABI, dynamic loader, and the native libraries they link against.

Two common Linux environments implement the C library differently: **glibc** and **musl**. Debian, Ubuntu, and many mainstream Linux distributions use glibc; Alpine Linux uses musl. Consequently, a binary or native dependency built for glibc may run smoothly on Debian yet fail to run directly on Alpine, even when both images share the same CPU architecture and both run Linux.

This lesson explains the role of libc, how the dynamic linker loads libraries, common ABI differences, impacts on Node.js, Python, Java/JNI, Go, and C/C++, how to choose a base image, how to diagnose errors inside containers, and how to build artifacts compatible with the final runtime.

## 1. What Are Native Libraries and libc?

Applications can be deployed as scripts, bytecode, or native binaries. Native binaries are compiled for a specific CPU architecture and ABI environment. At runtime, they may need system libraries to perform common operations such as:

- Allocating and freeing memory.
- Creating threads, synchronization, and managing processes.
- Reading/writing files and operating on sockets.
- Resolving domain names.
- Formatting dates, numbers, and strings.
- Interacting with locales, the user database, and system services.
- Calling utility functions shared across multiple programs.

**libc** is the standard C library of the user-space environment. On Linux, libc provides the familiar library interface for C programs and many other runtimes. Two common implementations are glibc and musl.

An application can depend on libc directly or indirectly through another library. For example, a Node.js app using a native addon written in C/C++, a Python package containing an extension module, a Java application using JNI, or a dynamically linked Rust/C++ binary can all pull in native dependencies.

Distinguishing the concepts:

| Concept | Role |
|---|---|
| Linux Kernel | Manages processes, memory, filesystems, networking, and provides system calls |
| libc | Provides user-space APIs and compatibility layers for programs to invoke system functionality |
| Dynamic loader | Loads the executable and required shared libraries when a program starts |
| Shared library | Shared native code, typically `.so` files on Linux |
| ABI | Binary convention between executable, libraries, loader, and runtime environment |
| Native dependency | Components compiled to machine code, potentially depending on libc and system libraries |

libc is not the kernel. Two containers can share the host's Linux kernel while containing different user spaces, including separate libc, dynamic loaders, and library sets.

## 2. How Are Linux Binaries Dynamically Linked?

A Linux executable typically uses the ELF (Executable and Linkable Format) format. When a program is dynamically linked, the ELF file records the required libraries and the path to the dynamic interpreter.

When running a binary:

1. The kernel reads the ELF header and identifies the architecture, executable type, and interpreter.
2. The kernel launches the dynamic loader declared in the ELF.
3. The loader searches for required shared libraries.
4. The loader maps libraries into the process, performs relocations, and resolves symbols.
5. The program begins executing.

For example, an amd64 executable built with glibc might declare the interpreter:

```text
/lib64/ld-linux-x86-64.so.2
```

An amd64 executable using musl might declare:

```text
/lib/ld-musl-x86_64.so.1
```

The actual path depends on the architecture and distribution. On arm64, the loader name also differs.

If the interpreter recorded in the ELF does not exist in the runtime image, the kernel may return a **No such file or directory** error even though the executable file itself exists. This is a common source of confusion: the binary path is right, execute permissions are set, yet the loader required by the binary is missing.

### 2.1. Shared Libraries and Dependency Lists

ELF declares libraries to load via the dynamic section, commonly listed as NEEDED entries.

Illustrative example:

```text
NEEDED               Shared library: [libc.so.6]
NEEDED               Shared library: [libssl.so.3]
NEEDED               Shared library: [libstdc++.so.6]
```

The name libc.so.6 is commonly associated with glibc on mainstream distributions. However, do not rely solely on filenames to conclude all dependencies are compatible; verify the loader, symbols, and ABI.

Besides libc, an application may require OpenSSL, libstdc++, zlib, libgcc, libffi, libpq, graphics libraries, or proprietary native libraries. A binary only runs when the loader finds all compatible libraries and all symbols the binary requires.

### 2.2. Symbol Versioning

glibc uses symbol versioning for many symbols. A binary built in an environment with a newer glibc may require symbol version GLIBC_2.34. If the runtime only has an older glibc, the loader may report **version GLIBC_2.34 not found**.

This often happens when building on a newer OS and deploying the binary to an older runtime image. A practical rule is that binaries linked against a newer glibc typically require a runtime with that glibc version or newer.

Besides GLIBC_*, you may encounter:

- GLIBCXX_*: symbol versions from GNU libstdc++.
- CXXABI_*: C++ runtime ABI.
- Symbol versions from OpenSSL or other native libraries.

A GLIBCXX_3.4.xx not found error is not synonymous with a glibc error. Identify which library owns the symbol before switching libc.

## 3. What Is glibc?

**glibc** (GNU C Library) is the common libc implementation across many Linux distributions such as Debian, Ubuntu, Fedora, RHEL, and similar systems.

glibc provides:

- Standard C library and POSIX functions.
- Dynamic loader and dynamic linking mechanisms.
- Threading, locale, resolver, and various user-space capabilities.
- Compatibility interfaces for software compiled over long periods.
- Symbol versioning mechanisms for ABI compatibility.

Because it is widely used, many prebuilt binaries are compiled and tested for glibc environments. For example, manylinux Python packages, many Node.js native addons, and commercial Linux software commonly assume a glibc environment.

glibc has a broad compatibility ecosystem, though that does not mean every glibc binary runs on every glibc image. The glibc version, CPU architecture, dependent library versions, and compiler ABI must still match.

## 4. What Is musl?

**musl** is a libc implementation for Linux designed to be simple, lightweight, and suitable for many environments, including minimal systems and static linking. Alpine Linux uses musl as its default libc.

Common characteristics:

- Compact implementation size and structure.
- Integrated with Alpine's package ecosystem.
- Has its own dynamic loader.
- Behavior and ABI differ from glibc in several areas.
- Many programs must be compiled or packaged specifically for musl.

musl conforms to many C/POSIX standard interfaces, yet it is not a fully binary-compatible drop-in replacement for glibc. A binary linked against glibc does not automatically run on musl merely because both implement the libc API.

An application compiled from source on Alpine can run cleanly with musl. Problems typically surface when an Alpine image receives prebuilt binaries or native packages originally built for glibc.

## 5. Comparing glibc and musl

| Aspect | glibc | musl |
|---|---|---|
| Common distributions | Debian, Ubuntu, Fedora, RHEL | Alpine Linux |
| Dynamic loader | e.g., ld-linux-x86-64.so.2 | e.g., ld-musl-x86_64.so.1 |
| ABI with binaries built for respective libc | Compatible within version and dependency bounds | Compatible with musl-built binaries and matching dependencies |
| Common prebuilt binaries | Many vendors release glibc binaries | Requires finding musl builds or building from source |
| Python wheels | Common manylinux standard | musllinux standard for musl |
| Native addons | Must match libc, Node.js ABI, and native libraries | Requires musl-compatible built artifacts |
| Commonly chosen images | Debian/Ubuntu-based | Alpine-based |
| Image size | Often larger compared to equivalent minimal Alpine | Typically compact |
| Software compatibility | Broad with predistributed Linux binaries | Good when software is built and tested for musl |

Do not conclude that musl is always faster, glibc is always heavier across every workload, or Alpine always yields smaller images in every scenario. Performance and size depend on packages, applications, libraries, build configuration, and final image contents.

The key takeaway is that **same CPU architecture does not imply same user-space ABI**. A linux/amd64 image using glibc and a linux/amd64 image using musl may still be unable to run the same native binary.

## 6. Why Can glibc Binaries Fail on Alpine?

Suppose a binary is built on Debian:

```bash
gcc -O2 -o report-tool report-tool.c
```

The binary may be dynamically linked with glibc and declare the ld-linux interpreter. If you copy that binary into Alpine:

```dockerfile
FROM alpine:3.20
COPY report-tool /usr/local/bin/report-tool
ENTRYPOINT ["/usr/local/bin/report-tool"]
```

The container may report that the executable or loader cannot be found, even though report-tool is present inside the image.

Possible causes:

- The ELF requests the glibc dynamic loader, while Alpine defaults to the musl loader.
- The binary needs libc.so.6 or missing glibc symbols.
- The binary needs other uninstalled shared libraries.
- The binary was built for a different CPU architecture.
- The binary requires newer symbol versions than the runtime provides.
- The binary has an RPATH/RUNPATH pointing to a nonexistent library location.

Renaming libc.musl-*.so.1 to libc.so.6 or creating arbitrary symlinks does not make the two ABIs compatible. The loader may find the file yet fail to understand the symbols or semantics required by the binary.

## 7. Choosing a Base Image Matching libc

The base image determines user space, libc, and default runtime libraries. Choose images based on the artifacts that will run, not solely on tag size.

| Scenario | Selection Guidance |
|---|---|
| Application uses prebuilt binaries supporting only glibc | Choose a compatible glibc base image |
| Application has native extensions only distributed as manylinux wheels | Prefer a glibc runtime |
| Application is fully built and tested for musl | Alpine may be suitable |
| C/C++ app needing many standard system libraries | Choose a distro offering the packages and ABI the app requires |
| Pure Go app without cgo | May consider minimal images after checking DNS, CA, and runtime requirements |
| Vendor software only supporting Ubuntu/Debian/RHEL | Use a base image per the vendor's support matrix |

Example:

```dockerfile
FROM debian:bookworm-slim
WORKDIR /app
COPY report-tool /usr/local/bin/report-tool
ENTRYPOINT ["/usr/local/bin/report-tool"]
```

If the binary was built for glibc and remaining dependencies are available, a Debian slim base image is a sensible starting point. Install any required runtime shared libraries using packages from the same distro ecosystem.

For musl-compatible applications:

```dockerfile
FROM alpine:3.20
WORKDIR /app
COPY report-tool /usr/local/bin/report-tool
ENTRYPOINT ["/usr/local/bin/report-tool"]
```

Only use Alpine when the binary and all native dependencies have been built and tested for musl. Do not pick Alpine and hope every Linux binary will run.

## 8. Important Rule When Using Multi-Stage Builds

A common mistake is building a binary on Debian and copying it to an Alpine runtime:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update && apt-get install -y gcc
WORKDIR /src
COPY . .
RUN gcc -O2 -o app main.c

FROM alpine:3.20
COPY --from=build /src/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

The build stage and runtime stage use different libcs. The build-stage binary links against glibc, whereas Alpine provides musl by default. The result can be loader errors or missing symbols.

### 8.1. Approach One: Use the Same libc Family for Build and Runtime

If you want an Alpine runtime, build native binaries on Alpine or a compatible musl build image:

```dockerfile
FROM alpine:3.20 AS build
RUN apk add --no-cache build-base
WORKDIR /src
COPY . .
RUN cc -O2 -o app main.c

FROM alpine:3.20 AS runtime
COPY --from=build /src/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

This keeps the libc family consistent. However, you still must include required runtime shared libraries in the final image. Build tools can stay in the build stage, but runtime libraries cannot be omitted.

### 8.2. Approach Two: Use the Same glibc Family for Both Stages

If binaries or native dependencies require glibc:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential
WORKDIR /src
COPY . .
RUN gcc -O2 -o app main.c

FROM debian:bookworm-slim AS runtime
COPY --from=build /src/app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Build and runtime share the same distro/libc family. Install the exact runtime libraries, and ensure the runtime glibc is not older than the binary requires.

### 8.3. Do Not Arbitrarily Copy libc Between Distros

Do not manually copy /lib, /usr/lib, dynamic loaders, or a few glibc files from Debian into Alpine to force a binary to run. libc is tied to its loader, NSS libraries, configuration, package layout, and many other components. Mixing files from two distros creates an inconsistent system that is hard to patch for security.

If you need glibc, pick a supported base image that provides glibc. If you need musl, build and test native dependencies for musl.

## 9. Compatibility of Python Native Packages

Python packages can contain pure Python code or native extensions compiled into `.so` files. Scientific, cryptographic, database driver, or image processing packages frequently rely on native libraries.

Python wheels on Linux typically carry platform tags. Two notable families:

- **manylinux:** wheels built under compatibility policies targeting mainstream Linux glibc environments.
- **musllinux:** wheels built for musl environments, defined to distribute compatible binary wheels.

A manylinux wheel is not automatically compatible with Alpine merely because CPU architectures match. Pip may fail to find a matching wheel and fall back to building from source; building then requires a compiler, headers, and corresponding development libraries.

Check tags supported by the interpreter:

```bash
python -m pip debug --verbose
```

Check whether packages install from wheels or build from source:

```bash
python -m pip install --verbose some-native-package
```

When using Alpine:

- Check whether packages offer musllinux wheels for the exact Python version and architecture.
- If unavailable, prepare compilers and `-dev` packages to build from source.
- Ensure the final image includes runtime shared libraries needed by extensions.
- Build and run tests inside a compatible musl environment.
- Do not copy `.so` extensions from a Debian image into Alpine without verifying ABI compatibility.

When using Debian/Ubuntu:

- Choose manylinux wheels matching the Python version, architecture, and glibc baseline.
- Check system shared libraries required by the wheels.
- Avoid building extensions on a newer distro and running on an overly old glibc if the binary requires newer symbols.

## 10. Compatibility of Node.js Native Addons

Node.js packages may ship native addons via Node-API or ABIs tied to Node/V8 versions. Beyond the Node.js ABI, addons also depend on libc and native libraries.

For example, a package might offer prebuilt binaries for Linux glibc but lack a musl build. When installing on Alpine, the package manager might:

- Download the right musl binary if published by the maintainer.
- Fall back to compiling the addon from source.
- Fail due to missing compiler, Python, make, or header files.
- Compile successfully yet fail at runtime due to missing shared libraries.

If building native addons on Alpine, install the toolchain and development dependencies in the build stage:

```dockerfile
FROM node:22-alpine AS build
RUN apk add --no-cache python3 make g++
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /app/package.json ./
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
CMD ["node", "dist/index.js"]
```

This is a structural example. Verify which native files exist in node_modules and whether the final image has all runtime libraries. If a package provides prebuilt artifacts supporting only glibc, consider using a Debian-based Node.js image or compiling the package from source for musl per maintainer instructions.

Do not check only that npm install succeeds. Import the modules and run real tests inside the final image.

## 11. Java, JNI, and Native Libraries

Java bytecode runs on the JVM and is therefore more portable than native binaries, yet the JVM and applications can still invoke native libraries via JNI or third-party libraries.

For example:

- Pure Java JDBC drivers usually do not need libc-specific native libraries.
- Some drivers, compression libraries, cryptographic providers, or image processing packages have native components.
- The JVM itself requires shared libraries matching the OS, architecture, and libc.
- Native agents and profilers may depend on glibc or other system libraries.

If running Java on Alpine, choose a JDK/JRE image supported by the vendor for musl. Do not assume all Linux JDK distributions behave identically on Alpine. Check the vendor's support matrix and test JNI/native packages inside the final image.

If a JNI library was built on glibc and copied into Alpine, check its loader and shared dependencies like any other ELF binary.

## 12. Go, cgo, and Static Linking

Go can produce pure-Go binaries with no libc dependency for many workloads. However, when cgo is enabled or packages invoke C code, the binary can dynamically link against libc and native libraries.

A common pure-Go build command:

```bash
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -o app ./cmd/app
```

For suitable applications, the binary can run in minimal images without requiring glibc or the musl dynamic loader. Still, verify:

- Whether the application uses cgo or native libraries.
- Which DNS resolver implementation is used and whether it fits the target deployment environment.
- Whether CA certificates, timezone databases, or user databases are needed.
- Whether the CPU architecture and target kernel match.

When cgo is enabled:

```bash
CGO_ENABLED=1 GOOS=linux GOARCH=amd64 go build -o app ./cmd/app
```

The binary may need libc and shared libraries matching the build environment. Build on the same libc family as the runtime or use an appropriate cross-compile toolchain.

Static linking reduces dependencies on the dynamic loader and shared libraries, yet does not solve every issue. Binaries still depend on CPU architecture, kernel syscalls, certificate bundles, timezones, or system files the app needs. Static glibc also has specific behaviors regarding NSS and certain runtime functions; test in practice rather than treating empty ldd output as sole proof.

## 13. Inspecting Binaries and Native Dependencies

When encountering errors inside a container, inspect the binary before switching base images.

### 13.1. Identifying Binary Architecture and Format

```bash
file ./app
readelf -h ./app
```

Check ELF architecture, 32/64-bit class, endianness, and machine type. If the binary is arm64 while the container runs amd64, the architecture error is unrelated to glibc/musl.

### 13.2. Identifying the Dynamic Interpreter

```bash
readelf -l ./app | grep interpreter
```

Example glibc output:

```text
[Requesting program interpreter: /lib64/ld-linux-x86-64.so.2]
```

Example musl output:

```text
[Requesting program interpreter: /lib/ld-musl-x86-64.so.1]
```

If the interpreter does not exist in the final image, choose a compatible runtime or rebuild the binary for the runtime's libc.

### 13.3. Viewing Required Shared Libraries

```bash
readelf -d ./app | grep NEEDED
```

This reads ELF metadata without running the binary. Cross-check each library against runtime packages inside the image.

In trusted environments, you can run:

```bash
ldd ./app
```

ldd displays dependencies resolved by the loader in the current environment. Do not run ldd casually on untrusted executables because certain implementations or binary types can result in code execution. For unknown binaries, prefer readelf to inspect ELF metadata first.

### 13.4. Inspecting Symbol Versions

For glibc binaries:

```bash
readelf --version-info ./app
objdump -T ./app
```

Look for GLIBC_*, GLIBCXX_*, or symbols from other libraries. If the runtime has an older version, build against a more compatible baseline or upgrade the runtime per policy.

### 13.5. Inspecting Inside the Final Image

Commands must run in the final image, not just the build stage:

```bash
docker run --rm --entrypoint sh app:release -c 'cat /etc/os-release'
docker run --rm --entrypoint sh app:release -c 'ls -l /lib /lib64 /usr/lib'
```

On Alpine, you can use scanelf if installed:

```bash
scanelf -n /usr/local/bin/app
```

On Debian-based images, ldconfig -p shows the library cache if the tool and cache exist. Minimal images may lack diagnostic tools; use a compatible debug stage or host tools to read metadata while still verifying the final runtime.

## 14. Understanding Common Errors

| Message or Symptom | Possible Cause | Resolution |
|---|---|---|
| No such file or directory even though binary exists | Dynamic interpreter missing from image or wrong architecture | Run file, readelf -l, check loader |
| error while loading shared libraries | Missing shared library or loader cannot find it | Check NEEDED, install matching runtime packages |
| libc.so.6 not found | Binary requires glibc while image only has musl | Use a glibc base image or rebuild for musl |
| version GLIBC_2.xx not found | Runtime glibc is older than binary requires | Choose a newer runtime or build on an older baseline |
| GLIBCXX_3.4.xx not found | Runtime libstdc++ version is too old | Update compatible libstdc++ package |
| Exec format error | Wrong architecture or binary format | Check file, platform, and build target |
| Python cannot find wheel | No wheel matching Python/ABI/platform/libc | Find a musllinux wheel or build from source |
| Node addon fails to load | Native addon wrong libc, Node ABI, or missing libraries | Install/build addon in target environment and test import |
| Java JNI fails to load .so | JNI library wrong architecture/libc or missing dependency | Inspect ELF and native dependencies |
| Binary runs locally but fails in container | Local and final image have different libc/libraries | Diagnose directly inside the final image |

The No such file or directory error has multiple causes. Do not immediately conclude the binary file itself is missing; check the interpreter recorded in the ELF.

## 15. Solutions for Incompatibility

### 15.1. Switch to a glibc Base Image

If a vendor only releases glibc binaries, pick a vendor-supported Debian/Ubuntu or glibc runtime image. This is usually the lowest-risk option since it avoids modifying native artifacts.

Example:

```dockerfile
FROM debian:bookworm-slim
WORKDIR /app
COPY vendor-tool /usr/local/bin/vendor-tool
ENTRYPOINT ["/usr/local/bin/vendor-tool"]
```

Install the exact runtime shared libraries listed in dependencies. Avoid installing full compilers/build tools into the runtime unless necessary.

### 15.2. Rebuild Native Dependencies for musl

If you want Alpine, build dependencies from source or use packages published for musl. Build and runtime stages should share the same libc family, architecture, and compatible library set.

Verify whether the build system supports a musl toolchain. Some projects require patches, compiler flags, or extra dependencies. Do not assume every C/C++ codebase builds on musl without changes.

### 15.3. Use a Compatibility Layer When Supported

Alpine offers compatibility packages such as gcompat and other compatibility packages depending on version/architecture. They can help certain glibc binaries run in specific cases, yet they are not a complete glibc implementation and do not guarantee compatibility for all binaries.

If testing a compatibility package:

1. Check whether the package supports your Alpine version and architecture.
2. Read the package's limitations and compatibility scope.
3. Verify all dependencies, symbols, and dynamic loaders.
4. Run functional tests inside the final image.
5. Monitor security updates and regressions.
6. Have a fallback plan to switch to a glibc base image if the vendor does not support that setup.

Do not treat compatibility layers as the default solution for critical production apps when the vendor officially requires glibc.

### 15.4. Static Linking When Appropriate

You can build static binaries to reduce dependencies on dynamic loaders and shared libc. This works well for small utilities or suitable Go/C/Rust applications.

However:

- Static linking does not change CPU architecture.
- It does not solve system calls unsupported by the kernel.
- It does not bundle CA certificates, timezone data, or user databases.
- Some libraries or features may still need runtime files.
- Static glibc can have unique limits and behaviors.
- Licensing and update policies for embedded libraries must be checked.

Choose static linking based on application requirements and testing, not solely to avoid installing libc.

## 16. CPU Architecture and libc Are Separate Compatibility Dimensions

OCI images typically carry platforms like linux/amd64 or linux/arm64. Platform describes the OS and CPU architecture, yet does not fully describe the libc family or ABI of all dependencies.

A linux/amd64 image can still contain glibc or musl binaries. Thus, a valid platform manifest does not prove native binaries will run on every image of the same platform.

When building multi-platform:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/orders/api:1.0 \
  --push \
  .
```

Ensure each platform is built with the right target compiler, libc family, and native dependencies. If using QEMU to emulate another architecture, QEMU helps execute build/test commands for that architecture, yet does not convert a glibc binary into a musl binary.

A compatibility matrix should track at least:

| Axis | Examples | What to Verify |
|---|---|---|
| OS/kernel | Linux | System calls and kernel requirements |
| CPU architecture | amd64, arm64 | ELF machine and instruction set |
| libc family | glibc, musl | Loader, ABI, and symbols |
| libc baseline | glibc version | Minimum symbol version |
| Native libraries | OpenSSL, libstdc++, libpq | SONAME, symbols, and versions |
| Runtime ABI | Node ABI, Python ABI, JNI | Runtime and extension versions |
| Platform image | linux/amd64 | Manifest and actual artifacts |

## 17. Compatibility Build and Test Workflow

A reliable pipeline verifies artifacts inside the exact runtime image to be released:

1. Choose a base image matching the libc supported by native dependencies.
2. Pin the base image by tag/digest per project policy.
3. Build native artifacts in an environment compatible with the runtime.
4. Inspect ELF architecture, interpreter, and shared dependencies.
5. Copy the right artifacts and required runtime libraries into the final stage.
6. Scan the image and check native packages.
7. Run smoke tests and integration tests inside the final image.
8. Verify every platform in multi-platform manifests.
9. Save build metadata, image digest, and test results.
10. Release only when runtime tests pass.

Do not test solely in the build stage. The build stage often includes compilers, headers, and development libraries; the runtime stage may be more minimal and lack libraries required by the binary.

### 17.1. Smoke Testing in the Final Image

Example:

```bash
docker build -t report-tool:test .
docker run --rm report-tool:test --version
docker run --rm report-tool:test --self-check
```

If the app is a server, test startup, health endpoints, database access, and features exercising native extensions. A passing --version check does not prove all native code paths work.

### 17.2. Testing on the Right Platforms

If releasing amd64 and arm64, run tests on matching runners/native nodes whenever possible. Emulation is useful yet can differ in performance and hardware behavior. Specifically test native libraries loaded via dlopen at runtime because those dependencies may not appear in static NEEDED lists.

## 18. Lab Exercise: Diagnosing a glibc Binary on Alpine

The goal is to observe the difference between a glibc binary and a musl runtime in a lab environment.

### Step 1: Create a Small C Program

File hello.c:

```c
#include <stdio.h>

int main(void) {
    puts("Native library compatibility lab");
    return 0;
}
```

### Step 2: Build on Debian

Dockerfile Dockerfile.glibc:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
WORKDIR /src
COPY hello.c .
RUN gcc -O2 -o hello hello.c

FROM debian:bookworm-slim
COPY --from=build /src/hello /usr/local/bin/hello
ENTRYPOINT ["/usr/local/bin/hello"]
```

Build and run:

```bash
docker build -f Dockerfile.glibc -t libc-lab:glibc .
docker run --rm libc-lab:glibc
```

Expected output:

```text
Native library compatibility lab
```

### Step 3: Try Moving the glibc Binary to Alpine

Dockerfile Dockerfile.alpine-mismatch:

```dockerfile
FROM debian:bookworm AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
WORKDIR /src
COPY hello.c .
RUN gcc -O2 -o hello hello.c

FROM alpine:3.20
COPY --from=build /src/hello /usr/local/bin/hello
ENTRYPOINT ["/usr/local/bin/hello"]
```

Build:

```bash
docker build -f Dockerfile.alpine-mismatch -t libc-lab:mismatch .
```

The container may fail to run because Alpine lacks the default glibc loader. Observe the error and inspect the ELF in the build stage or with compatible tools:

```bash
readelf -l hello | grep interpreter
```

The output may indicate /lib64/ld-linux-x86-64.so.2.

### Step 4: Fix by Keeping a glibc Runtime

Use Dockerfile.glibc or a compatible glibc runtime image. Rebuild and run smoke tests.

### Step 5: Fix by Building the Native Binary on Alpine

Dockerfile Dockerfile.musl:

```dockerfile
FROM alpine:3.20 AS build
RUN apk add --no-cache build-base
WORKDIR /src
COPY hello.c .
RUN cc -O2 -o hello hello.c

FROM alpine:3.20
COPY --from=build /src/hello /usr/local/bin/hello
ENTRYPOINT ["/usr/local/bin/hello"]
```

Build and run:

```bash
docker build -f Dockerfile.musl -t libc-lab:musl .
docker run --rm libc-lab:musl
```

Both fixes illustrate two strategies: keep a glibc environment for glibc binaries, or rebuild binaries for musl. For real applications with multiple native dependencies, inspect every dependency rather than a single executable file.

## 19. Common Design Mistakes

**Choosing Alpine solely for smaller images.** Only to rebuild many native dependencies or add compatibility layers later. Compare final size, operational cost, and vendor support before deciding.

**Building on Debian, running on Alpine.** Binaries may require the glibc loader. Use the same libc family for build and runtime or rebuild native dependencies.

**Building on a newer distro, running on older glibc.** Binaries may require newer symbol versions. Build on a compatible baseline or upgrade the runtime.

**Checking only CPU architecture.** Identical linux/amd64 images can still differ in libc and native ABI. Inspect the ELF interpreter and shared libraries.

**Installing a compatibility package and skipping tests.** Some binaries may launch while other functions still miss symbols or behavior. Run real functional tests and check support limits.

**Copying all libraries from the build stage.** This can carry over incompatible libraries, redundant files, or unnecessary build components. Use runtime packages from the same distro and copy only required artifacts.

**Testing in the build stage but not the final stage.** Build stages have more dependencies. Smoke and integration tests must run inside the final image.

**Assuming static binaries have zero runtime dependencies.** Programs may still need CA certificates, timezones, resolver data, user databases, or kernel features. Check actual requirements.

## 20. glibc/musl Selection and Verification Checklist

### Before Choosing a Base Image

- [ ] Checked whether vendor supports glibc or musl.
- [ ] Listed native dependencies and system libraries.
- [ ] Identified CPU architecture for every artifact.
- [ ] Checked Python wheel tags, Node native addons, or JNI libraries if used.
- [ ] Identified minimum libc version required by binaries.
- [ ] Weighed image size against compatibility and maintenance cost.

### During Build

- [ ] Build stage uses a toolchain matching the target libc.
- [ ] Runtime stage uses a compatible libc family.
- [ ] Did not arbitrarily copy loaders/libc between distros.
- [ ] All runtime native dependencies are installed.
- [ ] Native artifacts are built for the right architecture and runtime ABI.
- [ ] Build caches do not reuse artifacts from another target.

### Before Release

- [ ] Checked ELF architecture and interpreter.
- [ ] Checked NEEDED, symbol versions, and shared libraries.
- [ ] Tested inside the final image.
- [ ] Tested every platform in multi-platform manifests.
- [ ] Checked dynamically loaded native libraries if used by the app.
- [ ] Recorded image digest and smoke/integration test results.
- [ ] Established a plan for security updates to libc and native dependencies.

## 21. Conclusion

glibc and musl are both libc implementations for Linux, yet they have different dynamic loaders and ABIs. Alpine uses musl, while Debian and Ubuntu use glibc. Native binaries built for one environment do not automatically run on the other, even on the same CPU architecture. Failures typically surface as missing dynamic interpreters, missing shared libraries, or missing symbol versions.

Select base images according to native dependencies and the application's support matrix. If artifacts require glibc, use a compatible glibc runtime; if preferring Alpine, build and test dependencies for musl. In multi-stage builds, keep the libc family consistent between build and runtime, inspect ELFs and libraries inside the final image, and run smoke/integration tests for every platform before release.
