# Architecture Differences, System Libraries, and Executable Formats

A Docker image that builds cleanly and pushes to a registry **does not guarantee the container will run on every machine**. After deployment, you may encounter:

~~~text
exec /app/server: exec format error
exec /app/server: no such file or directory
standard_init_linux.go: ... exec user process caused: no such file or directory
/app/server: error while loading shared libraries: libfoo.so.1: cannot open shared object file
/app/server: /lib/x86_64-linux-gnu/libc.so.6: version 'GLIBC_2.34' not found
Illegal instruction (core dumped)
no matching manifest for linux/arm64 in the manifest list entries
~~~

These symptoms can span **three distinct layers**:

1. **Architecture and Operating System:** CPU instruction set (amd64, arm64...), image Linux/Windows platform, actual binary architecture, and emulation support.
2. **Runtime ABI and System Libraries:** dynamic loader, shared libraries, versions of glibc, musl, libstdc++, OpenSSL, or other native dependencies.
3. **File Format and Executability:** ELF/PE/Mach-O, script shebang, CRLF, execute permission bit, interpreter path, `noexec` mounts, and `ENTRYPOINT`/`CMD` configuration.

This lesson belongs to the **Troubleshooting and Diagnostics** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. The goal is to classify failures using **evidence about the image manifest, binary, loader, and runtime** before editing the Dockerfile, swapping base images, enabling emulation, or widening container privileges.

> **Core Principle:** Docker packages **user space** and the application; it does not package a separate Linux kernel per container. Containers share the kernel of the Docker Engine environment. An image with the right name, tag, and even declared architecture can still contain a binary that cannot execute in the runtime filesystem.

## 1. Learning Outcomes

After this lesson, learners will be able to:

- Distinguish **host CPU architecture**, **Docker daemon platform**, **OCI image platform**, and **ELF machine type** inside an image.
- Understand differences among `linux/amd64`, `linux/arm64`, `linux/arm/v7`, `windows/amd64`, and other CPU variants.
- Read `docker buildx imagetools inspect` to determine whether an image index includes a manifest for the target platform.
- Use `docker image inspect`, `docker inspect`, `docker logs`, and `file`/`readelf` tools to isolate the failing layer.
- Explain why a file **exists** yet `execve` still reports `no such file or directory`.
- Distinguish **glibc vs. musl**, dynamic linking vs. static linking, and versioned ABI compatibility.
- Diagnose `exec format error`, `Permission denied`, `#!/bin/sh^M` errors, `GLIBC_x.y not found`, and `Illegal instruction`.
- Use BuildKit/Buildx to build for the right platform and understand QEMU/binfmt, native builders, and cross-compilation.
- Write a multi-stage Dockerfile building a Go application binary for the target without dynamic libc dependencies.
- Design per-CPU-architecture build/release testing with rollback paths and without using `--privileged` as a workaround.

**Scope:** primarily Docker Engine running Linux containers. Comparisons with PE/Windows containers and Mach-O/macOS serve to identify OS mismatches; never assume Windows and Linux kernels are interchangeable.

## 2. Three Questions Before Reading the Stack Trace

Determine in order:

1. **Can Docker select an image manifest for the right OS/architecture?** If not, the error happens before any process runs.
2. **Can the kernel recognize and load the file specified in ENTRYPOINT?** If not, inspect ELF machine/format, script shebang, interpreter, and executable permissions.
3. **Can the dynamic loader and application load all required libraries and run with supported CPU features?** If not, inspect `PT_INTERP`, `DT_NEEDED`, ABI versions, instruction sets, and runtime dependencies.

~~~mermaid
flowchart TD
    RUN["docker run / compose up"] --> INDEX{"OCI manifest matches<br/>OS / arch / variant?"}
    INDEX -->|No| PLATFORM["no matching manifest / platform mismatch"]
    INDEX -->|Yes| START{"Can kernel execute<br/>ENTRYPOINT?"}
    START -->|No| EXEC["ELF/PE/Mach-O, shebang, CRLF,<br/>PT_INTERP, permission, noexec"]
    START -->|Yes| LOAD{"Loader and shared libs<br/>compatible?"}
    LOAD -->|No| ABI["Missing .so, glibc/musl,<br/>GLIBCXX/GLIBC version"]
    LOAD -->|Yes| CPU{"Instruction set<br/>supported by CPU?"}
    CPU -->|No| SIGILL["Illegal instruction / SIGILL"]
    CPU -->|Yes| APP["Check application logs,<br/>config, network, volumes, OOM"]
~~~

**Do not conflate layers:** `no matching manifest` is an **image index/platform selection** issue; `exec format error` typically occurs when **the image was fetched, but the executable inside is incompatible**. `GLIBC_2.34 not found` means execution reached library loading and should not be addressed merely by switching `--platform`.

## 3. Four "Architectures" to Separate

| Layer | Example | How to Verify |
| --- | --- | --- |
| Physical machine / host CPU | x86-64, ARM64, ARMv7; CPU feature flags | `uname -m`, `lscpu`, or appropriate host tooling |
| Docker daemon | Linux VM in Docker Desktop, remote Linux Engine, Windows Engine | `docker context show`, `docker info`, `docker version` |
| OCI image manifest | `linux/amd64`, `linux/arm64`, `linux/arm/v7` | `docker buildx imagetools inspect` against registry image |
| Executable binary | ELF `Machine: Advanced Micro Devices X86-64` or `AArch64` | `file`, `readelf -h` on the binary |

**Never infer the Docker daemon's CPU from the machine running the Docker CLI.** For example:

- Docker Desktop on macOS Apple Silicon runs the client on arm64 while the Linux Engine runs inside a VM.
- A CLI on a Windows x86-64 laptop can talk to a remote Linux ARM64 Docker daemon over SSH.
- A builder on an amd64 host can **cross-compile** an arm64 binary.
- An OCI manifest may declare `linux/arm64` even if the Dockerfile accidentally copied an x86-64 binary; manifest metadata does not inspect executables.
- A valid amd64 binary may also require **AVX/AVX2/x86-64-v3** absent on an older CPU; `amd64` metadata does not capture every CPU feature.

### 3.1. Architecture Names: Go/OCI Differ from uname -m

| Common CPU / Platform | Typical `uname -m` | Docker/Go `GOARCH` |
| --- | --- | --- |
| x86-64 | `x86_64` | `amd64` |
| 64-bit ARM | `aarch64` | `arm64` |
| 32-bit ARM | `armv7l` or variants | `arm` plus variant like `v7` |
| 32-bit x86 | `i686` | `386` |
| IBM POWER 64-bit little-endian | `ppc64le` | `ppc64le` |
| IBM Z | `s390x` | `s390x` |

Do not paste raw `uname -m` output directly into `docker buildx --platform` without normalizing. `--platform` generally expects **`os/arch[/variant]`**, such as `linux/arm/v7`.

### 3.2. OS Matters as Much as Architecture

A `linux/amd64` container image is **not** equivalent to `windows/amd64` despite sharing the CPU. The Linux kernel executes ELF via Linux conventions; the Windows kernel executes PE/COFF and enforces Windows container image build/version compatibility.

Docker Desktop can run Linux containers via a VM/WSL; a Windows host running Linux containers **does not mean the Windows kernel natively executes Linux ELF**.

A macOS Mach-O binary cannot run directly as a Linux container ENTRYPOINT merely by passing `--platform linux/amd64`. Rebuild for the target OS, use a matching runtime, or adjust the deployment architecture.

## 4. OCI Image Index, Manifests, and Platform Selection

A tag can point to:

- A **single-platform image manifest**.
- An **OCI image index / Docker manifest list** containing multiple platform manifests.

~~~mermaid
flowchart TD
    TAG["registry.example.com/team/app:1.2"] --> INDEX["OCI image index<br/>sha256:INDEX_DIGEST"]
    INDEX --> AMD["linux/amd64<br/>manifest A"]
    INDEX --> ARM["linux/arm64<br/>manifest B"]
    INDEX --> V7["linux/arm/v7<br/>manifest C"]
    AMD --> AML["amd64 layers + config"]
    ARM --> ARL["arm64 layers + config"]
    V7 --> RVL["ARMv7 layers + config"]
~~~

On pull/run, Docker picks a manifest compatible with the daemon/target or your requested platform. If the index **lacks** a matching manifest, you may see:

~~~text
no matching manifest for linux/arm64 in the manifest list entries
~~~

This occurs **before the kernel attempts to execute any binary**. It cannot be fixed with `chmod +x` or installing system libraries.

### 4.1. Reading Registry Manifests

The following commands only read registry metadata and may require network/registry login:

~~~bash
docker context show
docker version
docker buildx version

# Replace with the actual image under investigation
docker buildx imagetools inspect docker.io/library/alpine:3.21
~~~

Output typically includes `Name`, `MediaType`, `Digest`, `Manifests`, and each `Platform`. Different Docker Engine/Buildx versions may format metadata differently.

**Do not mistake `unknown/unknown` entries for a CPU architecture.** With BuildKit, those descriptors can be **attestation manifests** carrying provenance/SBOM data in the OCI index, not runnable container platforms.

### 4.2. Checking the Platform of a Loaded Image in the Daemon

~~~bash
docker image inspect alpine:3.21 \
  --format 'OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}}'
~~~

If the image has not been pulled locally, this fails with `No such image`; that is not an ABI issue. Different image stores/backends may retain a single platform or a full index; `docker image inspect` does not replace inspecting the **full registry index** with `imagetools inspect`.

### 4.3. Confirming the Actual Daemon Serving the CLI

~~~bash
docker context show
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'
docker version
~~~

On a remote Docker context, `docker info` reflects the **remote daemon**. On Docker Desktop, it usually reflects the Linux Engine inside the VM, not the Windows/macOS kernel itself.

### 4.4. Digest Pinning Does Not Automatically Make a Binary Compatible

~~~text
registry.example.com/team/app@sha256:...
~~~

A digest pins a specific artifact; it **does not prove** the artifact runs on every platform, includes the right libraries, or passed integration tests. When releasing multi-platform images, inspect the image index and **test each platform** as required, even when signatures/provenance verify.

## 5. Error Category One: exec format error

~~~text
exec /app/server: exec format error
standard_init_linux.go: ... exec user process caused: exec format error
~~~

The kernel can return `ENOEXEC` (exec format error) when a file **is not an executable format supported by the kernel/handler**, for example:

1. An x86-64 ELF run on ARM64 **without an appropriate emulator/binfmt**.
2. An ARM64 ELF copied into an image declared as `linux/amd64`.
3. A macOS Mach-O or Windows PE used as the ENTRYPOINT of a Linux container.
4. A script lacking a valid shebang invoked directly instead of through a shell.
5. A file that is actually plain text/data or a misdownloaded artifact.
6. A corrupted ELF/executable structure with invalid headers.

**Not every architecture mismatch yields `exec format error`**. If the image index lacks the platform, failure occurs at manifest selection. If binfmt/QEMU is configured, a cross-architecture binary may be emulated and start, yet encounter performance limits or syscall issues.

### 5.1. Finding the Exact Path Being Executed

A Dockerfile might specify:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/server"]
CMD ["--port", "8080"]
~~~

Compose might override it:

~~~yaml
services:
  web:
    image: example/web:1.2
    entrypoint: ["/app/start.sh"]
    command: ["--port", "8080"]
~~~

Do not look solely at the Dockerfile: the **actual** container may run an `entrypoint`/`command` overridden by Compose, Docker CLI, or runtime flags.

Inspect:

~~~bash
docker inspect CONTAINER_NAME \
  --format 'Path={{.Path}} Args={{json .Args}}'

docker inspect CONTAINER_NAME \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
~~~

`CONTAINER_NAME` is a placeholder. If the container was never created due to a pull/manifest failure, no container object exists to inspect.

### 5.2. Cross-Checking Image Metadata Against the ELF Header

~~~text
OCI image:        linux/arm64
Binary file:      ELF 64-bit, x86-64
Host/runtime:     Linux arm64
Conclusion:       image manifest claims arm64, but actual binary is amd64
~~~

`docker image inspect` **cannot detect this mismatch**. You need binary-inspection tools such as `file` and `readelf -h`, or artifact verification right in the build stage.

### 5.3. Do Not Treat --platform as a Machine-Code Converter

~~~bash
docker run --platform linux/arm64 example/app:tag
~~~

This flag selects the **image platform variant**. It **does not recompile the program** and does not install emulation support. If the host cannot execute the target architecture (natively or via an emulator), runtime will still fail.

## 6. Error Category Two: no such file or directory Even Though the File Exists

This is the most misleading case:

~~~text
exec /app/server: no such file or directory
~~~

Listing the image contents confirms `/app/server` exists with execute permissions. The cause may be that **the interpreter required by the kernel to run the file does not exist**, rather than `/app/server` itself missing.

### 6.1. ELF Dynamic Interpreter: PT_INTERP

A **dynamically linked** ELF binary can declare an interpreter path in its program headers—for example on x86-64 glibc Linux:

~~~text
/lib64/ld-linux-x86-64.so.2
~~~

When `execve("/app/server", ...)` runs, the kernel needs to open that exact interpreter path **inside the container filesystem**. If it is absent, the kernel can return `ENOENT` for the `exec` of `/app/server`.

~~~mermaid
flowchart TD
    A["ENTRYPOINT /app/server"] --> K["Kernel reads ELF header"]
    K --> I["PT_INTERP = /lib64/ld-linux-x86-64.so.2"]
    I --> EXISTS{"Does interpreter exist<br/>in runtime image?"}
    EXISTS -->|No| ENOENT["exec /app/server:<br/>no such file or directory"]
    EXISTS -->|Yes| LOADER["Dynamic linker loads DT_NEEDED libraries"]
    LOADER --> LIB{"Dependencies and symbol<br/>versions valid?"}
    LIB -->|No| FAIL["libfoo.so missing /<br/>GLIBC_x.y not found"]
    LIB -->|Yes| MAIN["Reaches main() / app startup"]
~~~

This model applies to **dynamically linked ELF**. Static binaries do not rely on the same dynamic ELF interpreter mechanism. Scripts use a **shebang interpreter**, which can similarly yield `ENOENT` without using `PT_INTERP`.

### 6.2. Copying a glibc Binary onto Alpine musl

For example, a C/C++ build or cgo-enabled Go build from **Debian/Ubuntu glibc** copied into **Alpine**:

~~~dockerfile
FROM debian:bookworm AS build
# ... compile a dynamically linked binary ...

FROM alpine:3.21
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
~~~

On some architectures, the binary requests glibc's loader `/lib64/ld-linux-x86-64.so.2`, whereas Alpine defaults to **musl libc**, which has a different interpreter path. `/app` is present yet fails to load.

**Do not fix this by casually symlinking the glibc loader name to the musl loader.** Their ABIs differ; symlinking can produce unpredictable crashes and is not a guaranteed compatibility solution.

### 6.3. Missing Script Shebang Interpreter or CRLF Line Endings

A script:

~~~sh
#!/usr/bin/env bash
echo ready
~~~

depends on `/usr/bin/env` **and** `bash` being resolvable on `PATH`. Minimal `alpine` includes `/bin/sh` but not `bash` by default; `scratch` generally contains no shell at all.

If a script uses Windows CRLF line endings:

~~~text
#!/bin/sh\r\n
~~~

Linux may search for an interpreter named **`/bin/sh\r`** (containing a carriage return), producing "not found/bad interpreter" even though `/bin/sh` exists.

### 6.4. Inspecting in the Proper Order

1. In the image with the **right digest/platform**, does the `ENTRYPOINT` path exist?
2. If it is an ELF executable, which interpreter does `readelf -l` show?
3. Does that interpreter path exist in the **runtime stage**, and do any symlink targets resolve?
4. If it is a script, what is the `#!` line, is there CRLF/BOM, and is the interpreter present?
5. Verify path, case sensitivity, working directory, any mount masking the file, and runtime `entrypoint` overrides.
6. Only then examine shared libraries and CPU features.

Never use `chmod 777` or `--privileged` to treat a **missing ELF interpreter**.

## 7. Dynamic Linking: Which Libraries Must Exist in the Runtime Image?

A dynamic ELF binary may depend on several shared objects:

~~~text
NEEDED: libc.so.6
NEEDED: libstdc++.so.6
NEEDED: libgcc_s.so.1
NEEDED: libssl.so.3
NEEDED: libcrypto.so.3
~~~

This is an **illustrative list**, varying by program and build flags. The dynamic loader must locate libraries matching those SONAMEs with compatible APIs/ABIs.

### 7.1. Three Distinct Error Forms

| Symptom | Interpretation | Examples to Check |
| --- | --- | --- |
| `error while loading shared libraries: libfoo.so.1: cannot open shared object file` | Dependency missing or not in search paths | `DT_NEEDED`, runtime files, rpath/runpath, library paths |
| `GLIBC_2.34 not found` | Binary/lib requires newer symbol version than runtime libc provides | Build distro vs. runtime distro; glibc versions |
| `GLIBCXX_3.4.XX not found` | Runtime `libstdc++.so.6` lacks required symbol version | C++ toolchain/runtime `libstdc++` compatibility |

Other possible errors include:

~~~text
wrong ELF class: ELFCLASS32
undefined symbol: some_function
version 'OPENSSL_3.0.0' not found
relocation error: ...
~~~

Do not jump to "missing glibc" for every error. A library file may exist yet have the **wrong architecture, wrong 32/64-bit class, or mismatched symbol ABI version**.

### 7.2. glibc and musl Are Not Two Names for the Same Library

**glibc** is the GNU C library used by distributions like Debian, Ubuntu, and RHEL. **musl** is the C library commonly used in Alpine Linux. Both run on Linux, yet they differ in ABI, library packaging, dynamic loader paths, and many runtime behaviors.

| Base Image | Typical libc | Notes |
| --- | --- | --- |
| `debian:bookworm-slim` | glibc | Versions and runtime packages must align with the build |
| `ubuntu:24.04` | glibc | Versions differ from Debian; does not guarantee every `.so` |
| `alpine:3.21` | musl | glibc dynamic binaries generally do not run as-is |
| `scratch` | No default libc/loader | Requires static binary or self-contained runtime files |
| Distroless image | Depends on variant (static/base/cc) | No default shell/package manager; inspect included libs |

Never infer static vs. dynamic solely from words like "slim", "minimal", or "distroless". Inspect the **actual binary, interpreter, and DT_NEEDED**.

### 7.3. "Build on Newer Distro, Run on Older Distro"

For example, compiling a binary in an environment with a newer glibc and copying it to a runtime with an older glibc. The binary can require `GLIBC_2.34` while the runtime only provides older symbol versions.

More sustainable solutions:

- Build with a **toolchain/sysroot compatible** with the runtime's minimum libc version.
- Keep build and runtime stages within the same **distro family + ABI generation** when dynamically linking.
- Use static linking when genuinely compatible and appropriate for the application.
- If upgrading runtime libraries, evaluate security, dependency closure, and ABI compatibility.

**Never copy an isolated `libc.so.6` file** from another image as a quick fix: the glibc loader, NSS, threading/runtime, and companion libraries are tightly version-coupled, creating brittle state.

### 7.4. C++ ABI and Native Extensions

A C++ binary or library can depend on `libstdc++.so.6`, `libgcc_s.so.1`, specific `GLIBCXX` versions, or compiler ABI details. Python packages with `.so` extensions, Node.js `.node` native addons, and Java JNI libraries are likewise bound to **CPU architecture + OS ABI + libc/toolchain**.

For example:

- A `manylinux_x86_64` Python wheel will not automatically run on Alpine musl arm64.
- A `musllinux_aarch64` package requires a matching Python ABI and environment for that tag.
- A Node native module built on a macOS laptop must not have its `.node` binary copied directly into a Linux container.
- A Java `.jar` may be portable across JVMs, yet the JRE/JDK and **JNI native libraries** remain platform-dependent.

**"Written in an interpreted/managed language" does not mean zero native dependencies.**

### 7.5. Dynamic Library Search Paths

In ELF, the dynamic loader evaluates multiple path sources depending on ABI, environment, and configuration, such as `DT_RPATH`, `DT_RUNPATH`, `LD_LIBRARY_PATH`, the loader cache, and system directories.

Verify:

- Which `NEEDED` libraries the binary asks for.
- Whether the runtime image provides those exact SONAMEs.
- Whether libraries live in paths searched by the loader.
- Whether symlinks point to existing targets.
- Whether libraries match CPU/bitness/libc ABI.

Never set `LD_LIBRARY_PATH=/` or copy random libraries into `/usr/lib` by trial and error. An uncontrolled search path can lead to loading untrusted libraries.

## 8. File Formats: ELF, PE, Mach-O, Scripts, and Bytecode

| File Type | Common On | Signature | Proper Way to Run |
| --- | --- | --- | --- |
| **ELF** | Linux/Unix-like | Magic bytes `7f 45 4c 46` | Linux kernel + right architecture, interpreter/libs |
| **PE/COFF** | Windows | `MZ` header/PE metadata | Compatible Windows runtime |
| **Mach-O** | macOS/iOS | Mach-O magic/fat binary | macOS runtime; not directly on Linux Engine |
| **Shebang script** | Linux/Unix-like | `#! /path/to/interpreter` | Interpreter present, executable bit, proper line endings |
| **Java JAR/class** | JVM | ZIP/class magic | JVM for target architecture/runtime |
| **Python/Node source** | Interpreter runtime | Source text | Python/Node and matching native deps |
| **WASM module** | WASM runtime | `\\0asm` magic | Configured WASM runtime; not exec'd as ELF |

**Do not confuse "readable file" with "directly executable file".** `COPY`ing a `.jar` into an image does not make `ENTRYPOINT ["/app/service.jar"]` work. You need:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
~~~

Similarly, a Python script without a shebang or execute bit runs under `python /app/main.py`, not necessarily directly via `ENTRYPOINT ["/app/main.py"]`.

### 8.1. Shell Form vs. Exec Form

~~~dockerfile
# Exec form: runtime invokes executable directly
ENTRYPOINT ["/app/start.sh"]

# Shell form: requires an available shell and alters signal semantics
ENTRYPOINT /app/start.sh
~~~

Alpine typically provides `/bin/sh`, whereas `scratch` and many distroless images **have no shell**. Shell form can inadvertently mask script bugs or complicate PID 1/signal handling.

**Do not fix `exec format error` by converting every ENTRYPOINT to shell form** before understanding the file format; it may hide a bug in a tool-rich image only to fail on a minimal production runtime.

### 8.2. Shebang and Similar-Looking Cases

| Entry File | Issue | Common Symptom |
| --- | --- | --- |
| `#!/bin/bash` on image without bash | Missing interpreter | `no such file` / bad interpreter |
| `#!/usr/bin/env python3` missing env/python | Incomplete interpreter chain | `env: python3: No such file...` |
| `#!/bin/sh\r\n` | CRLF in shebang | `/bin/sh^M: not found` |
| Script without `#!` executed directly | Kernel lacks interpreter | `exec format error` |
| Script missing execute bit | DAC permissions | `permission denied` |
| Script on read-only mount with +x bit | Read-only alone does not block exec | Can run unless `noexec`/LSM denies |
| Script on `noexec` mount | Mount policy forbids direct execution | Permission denied / EPERM depending on context |
| `ENTRYPOINT ["./start.sh"]` with different WORKDIR | Relative path points elsewhere | No such file or exec failure |

**Classify by actual errno and path**, not by guessing from the filename. A bad shebang, missing dynamic loader, and nonexistent file can all surface as `no such file`.

### 8.3. Permissions, Mount Flags, and LSMs

Multiple layers can govern execution permissions:

1. Unix executable mode bits (`chmod +x` or mode preserved/set by `COPY`).
2. Owner/group/ACLs.
3. Filesystem `noexec` mount flags restricting direct execution from a mount.
4. AppArmor/SELinux/seccomp and Linux capabilities affecting related syscalls.
5. Integrity/IMA, user namespaces, or host-specific policies.

**Do not reach for `chmod 777`, `--privileged`, `apparmor=unconfined`, or `seccomp=unconfined` as a first step.** If the file is an ELF for the wrong architecture, changing permissions cannot make it run.

## 9. Classifying Failures Across the Container Lifecycle

Typical flow:

~~~text
Docker CLI / Compose
    -> resolve image tag/digest
    -> select OCI platform manifest
    -> pull / create root filesystem
    -> container create / start
    -> runtime calls execve(ENTRYPOINT)
    -> kernel loads ELF/script interpreter
    -> dynamic loader loads shared libraries
    -> process runs application code
~~~

Failures can occur before the application emits a single byte of stdout/stderr.

### 9.1. Start with Logs and State, Not Just Exit Codes

~~~bash
docker ps -a --no-trunc

docker inspect CONTAINER_NAME \
  --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} Error={{.State.Error}} OOMKilled={{.State.OOMKilled}}'

docker inspect CONTAINER_NAME \
  --format 'Path={{.Path}} Args={{json .Args}} Image={{.Image}}'

docker inspect CONTAINER_NAME \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'

docker logs --tail 100 CONTAINER_NAME
~~~

`CONTAINER_NAME` is a placeholder and exists only once the container object is created. If `docker run --rm` removes the container immediately upon failure, `.State.Error` cannot be inspected afterward; in labs you **can use `docker create`/`docker start` without `--rm`** and clean up by verified name later.

### 9.2. Exit Codes Are Only Clues

| Exit Code / Indicator | Common Interpretation | Do Not Assume |
| --- | --- | --- |
| `126` | Shell found the command but could not exec it | Definitely permissions; may be invalid format |
| `127` | Shell could not find command or interpreter | Definitely wrong image/platform |
| `132` | Often corresponds to `SIGILL`/illegal instruction under `128+signal` shell convention | Definitely ARM vs. x86; may be ISA feature level |
| `137` | May be `SIGKILL` or OOM | Definitely architecture; inspect `OOMKilled` |
| `139` | Typically corresponds to `SIGSEGV` | Definitely glibc; may be app bug/native extension |
| `.State.Error` contains `exec format error` | Runtime/kernel could not exec the file | Definitely wrong OS image manifest |

**In practice:** the container runtime may report a process-creation failure before returning a normal exit code; processes can also die via signals or shell wrappers that alter exit status. Read the **exact command, logs, state error, and binary metadata together**.

## 10. Docker-Level Diagnostic Commands (Read-Only First)

### 10.1. Confirming Daemon and Image

~~~bash
docker context show
docker version
docker info --format 'OSType={{.OSType}} Architecture={{.Architecture}}'

docker image inspect IMAGE_NAME \
  --format 'Id={{.Id}} OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}}'

docker buildx imagetools inspect REGISTRY_IMAGE_NAME
~~~

If the daemon belongs to Docker Desktop or a remote context, that architecture describes the **Engine**, not necessarily your laptop.

### 10.2. Inspecting Container Configuration and Mounts

~~~bash
docker inspect CONTAINER_NAME \
  --format 'Image={{.Image}} Path={{.Path}} Args={{json .Args}}'

docker inspect CONTAINER_NAME \
  --format 'WorkingDir={{.Config.WorkingDir}} User={{.Config.User}}'

docker inspect CONTAINER_NAME \
  --format 'Mounts={{json .Mounts}}'

docker inspect CONTAINER_NAME \
  --format 'Error={{.State.Error}} Exit={{.State.ExitCode}}'
~~~

A bind mount can **mask a binary `COPY`'d into the image**. If the image contains `/app/server` yet Compose bind-mounts an empty host directory onto `/app`, runtime sees the **host mount** rather than the image file. That is a mount issue, not a CPU ISA problem.

### 10.3. Distinguishing Source Metadata from Actual Artifacts

Before concluding an image truly matches `linux/arm64`, verify:

- OCI manifest/index `platform` declares arm64.
- The binary inside the **exact image manifest/layer** has ELF `Machine: AArch64`.
- The Dockerfile does not `COPY` an amd64 binary from a build stage or host context.
- Native dependencies in the image share the same architecture and compatible libc ABI.
- The actual `ENTRYPOINT` points to the right executable/interpreter.

In distroless/scratch images, lacking `sh`, `ls`, `file`, and `readelf` is **intentional**. Do not run `docker exec CONTAINER_NAME sh` and declare the image broken simply because it contains no shell.

## 11. file / readelf / objdump Tools and How to Read Their Output

Common tools on Linux or inside a **build/debug stage**:

~~~bash
file /path/to/server
readelf -h /path/to/server
readelf -l /path/to/server
readelf -d /path/to/server
objdump -p /path/to/server
~~~

When invoked properly, these read binary metadata **without executing the binary itself**. Run them on a host or inside a debug image with tooling; do not bloat production runtime images with them.

### 11.1. ELF Header

~~~text
ELF Header:
  Class:                             ELF64
  Data:                              2's complement, little endian
  Machine:                           Advanced Micro Devices X86-64
  Type:                              DYN (Position-Independent Executable file)
~~~

`ELF64` only indicates word size; **Machine** identifies the CPU architecture. `Type: DYN` can represent a PIE executable or a shared object and does not mean "wrong format".

### 11.2. Program Interpreter

~~~bash
readelf -l /path/to/server
~~~

Look for:

~~~text
[Requesting program interpreter: /lib64/ld-linux-x86-64.so.2]
~~~

This path is an example for x86-64 glibc; on ARM64 glibc it might be `/lib/ld-linux-aarch64.so.1`, and on musl it differs. If the runtime image lacks the interpreter at that exact path, `exec` can fail **before `main()` ever runs**.

### 11.3. Dynamic Dependencies

~~~bash
readelf -d /path/to/server
objdump -p /path/to/server
~~~

Inspect `NEEDED`, `RPATH`/`RUNPATH`, and symbol versioning as needed. This is a safer way to inspect dependencies of **untrusted binaries**.

### 11.4. Critical Safety Note on ldd

~~~bash
# Use only on your own executables in a trusted environment
ldd /path/to/server
~~~

`ldd` normally resolves shared libraries, yet it **should not be run on untrusted executables**; some versions/implementations can invoke the program or its interpreter. For untrusted artifacts, prefer `readelf`/`objdump` inside an isolated debug environment.

Additionally, `ldd` on a binary of a **different architecture** from the host can fail or print misleading output. Run tools in a matching environment/architecture or read raw ELF metadata instead.

### 11.5. Do Not Copy Debug Tools into Production Runtime Images

Do not turn a `scratch`/distroless production image into full Ubuntu packed with shells, `gcc`, and `strace` because of a startup failure. Use multi-stage build/debug targets, CI artifacts, `docker cp` on appropriately controlled containers, or authorized debug workflows. Separate **diagnostic tooling** from the **release image**.

## 12. Static Linking, Dynamic Linking, and Minimal Runtimes

### 12.1. Static Binaries

A **fully static** binary embeds most required runtime libraries inside the executable, avoiding the need for a dynamic loader and external `.so` files at startup. This pairs well with `scratch` in suitable cases.

Still, **static does not mean completely environment-independent**:

- Still requires kernel support for needed syscalls/ABIs.
- Still requires matching CPU architecture/instruction level.
- May still need CA certificates, timezone data, DNS/NSS support, or config files for app logic.
- May still load dynamic plugins/native modules by design.
- Does not automatically handle security, secrets, writable paths, or signal handling.

### 12.2. Dynamic Binaries

A dynamic executable is smaller or shares common libraries, but the runtime image must provide:

- Dynamic loader with matching ABI/path.
- Shared libraries for the matching architecture.
- Compatible ABI/symbol versions.
- Valid lookup paths and symlinks.
- Application-required runtime data (NSS, certificates, locales).

**Do not choose the smallest image solely by megabytes.** A tiny image missing runtime libraries will fail to start; installing compatible packages cleanly or picking a matching base image is far safer than ad-hoc symlink hacks.

### 12.3. Practical Rules by Language Ecosystem

| Runtime | Common Pitfall | Recommended Design |
| --- | --- | --- |
| Go | `CGO_ENABLED=1` adds libc dependencies; wrong cross-build GOARCH | When appropriate use `CGO_ENABLED=0` and explicit `GOOS`/`GOARCH` |
| Rust | `*-unknown-linux-gnu` vs. `*-unknown-linux-musl` target mismatch | Match toolchain target to runtime ABI |
| C/C++ | glibc/libstdc++/OpenSSL ABI and loader differences | Match build/runtime distro family or compatible sysroot toolchain |
| Python | Native wheels, Python ABI, musl vs. manylinux | Install dependencies targeting the exact platform/runtime |
| Node.js | `.node` native addons compiled on another OS/arch | Run `npm ci`/compile native modules inside the target container environment |
| Java | Platform-specific JVM natives and JNI libraries | Use matching JRE image + per-arch native deps |
| .NET | RID/publish target, libc/glibc/musl | Match runtime image and publish RID |

**Do not assume Go or Rust builds are always static.** Output depends on toolchain, CGO, native libraries, and linker flags; inspect the built binary.

## 13. BuildKit and Buildx: Building for the Right Platform

Docker supports multi-platform builds via Buildx, but you must separate **target output platform**, **build stage execution platform**, and **compiler target**.

### 13.1. BuildKit Automatic Platform Arguments

A Dockerfile can use:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

ARG TARGETOS
ARG TARGETARCH

RUN echo "Builder platform uses BUILDPLATFORM; target is $TARGETOS/$TARGETARCH"
~~~

`BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`, and `TARGETVARIANT` are BuildKit automatic platform arguments. To reference `TARGETOS`/`TARGETARCH` inside a stage, redeclare them via `ARG` as shown.

**Do not confuse `FROM --platform=$BUILDPLATFORM` with the final output platform.** It tells the build stage to run the toolchain natively on the builder, while `GOOS`/`GOARCH` directs the compiler's output artifact.

### 13.2. Three Primary Strategies

| Strategy | How It Works | Pros | Limitations |
| --- | --- | --- | --- |
| **QEMU/binfmt emulation** | Runs foreign-architecture executables through kernel binfmt handler/emulator | Easy to start; no native workers needed per arch | Slower; certain syscalls/CPU features incompatible; tests can diverge from native |
| **Multiple native nodes** | Buildx builder spans amd64/arm64 nodes | High speed and runtime fidelity | More complex builder infra, permissions, caches, and secrets |
| **Cross-compilation** | Compiler on build host emits target OS/arch binaries | Fast and clean for Go/Rust/C toolchains | Native libraries/CGO/cross-linkers and target testing require care |

A successful build under QEMU **does not prove** software behaves reliably or meets performance targets on native hardware. For critical releases, run smoke/integration tests on each real architecture.

### 13.3. --platform Does Not Automatically Install QEMU/binfmt

~~~bash
docker buildx ls
docker buildx inspect --bootstrap
~~~

`inspect --bootstrap` can **start the builder** and alter runtime state; it is not strictly read-only. On shared hosts, verify permissions and impact first.

Without binfmt emulation, a `RUN` step executing a non-native architecture binary will fail. Prefer native builders or cross-compilation **inside a native build stage** rather than requesting privileged containers to modify host binfmt.

### 13.4. Avoid Hardcoding the Wrong FROM --platform

Suppose a Dockerfile has:

~~~dockerfile
FROM --platform=linux/amd64 debian:bookworm
COPY server /server
ENTRYPOINT ["/server"]
~~~

If building a `linux/arm64` image while a stage forces `linux/amd64` and `server` is also amd64, the final image may be mislabeled or fail on arm64. Only pin stage `--platform` **intentionally**—for instance, running the compiler natively while cross-compiling the target artifact explicitly.

Never assume `docker buildx build --platform linux/arm64` magically converts arbitrary host binaries in the build context into ARM64 ELFs.

## 14. Lab A: Target-Matched Go Binary Without Dynamic glibc Dependencies

This lab builds a Go HTTP server using only the **standard library**, BuildKit cross-compilation, and a `scratch` runtime. It listens on unprivileged port `8080` and runs as a non-root UID.

**Prerequisites:**

- Docker Engine supporting Linux containers with Docker Buildx/BuildKit enabled.
- Permission to build local Docker images and pull `golang:1.25-alpine`.
- Bash/Linux/macOS/WSL (or adjust commands for Windows PowerShell).
- Use a dedicated directory `docker-arch-lab-012`; do not overwrite unrelated project files.
- Host TCP port `18099` and container name `arch-web-lab-012` must be unused.
- Do not run on a production daemon hosting critical workloads.

### 14.1. Create go.mod

~~~go
module example.com/docker-arch-lab-012

go 1.25
~~~

`go.mod` simply declares the module for the lab; no external dependencies are required.

### 14.2. Create main.go

~~~go
package main

import (
    "fmt"
    "log"
    "net/http"
    "runtime"
)

func main() {
    http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        fmt.Fprintf(w, "hello from %s/%s\n", runtime.GOOS, runtime.GOARCH)
    })

    log.Printf("Listening on 0.0.0.0:8080 (%s/%s)", runtime.GOOS, runtime.GOARCH)
    log.Fatal(http.ListenAndServe(":8080", nil))
}
~~~

The server prints the `GOOS/GOARCH` compiled into the binary, letting you verify it matches the image manifest after building. `runtime.GOARCH` **does not prove** whether the host CPU runs natively or under QEMU; it reflects the executing binary.

### 14.3. Multi-Stage Cross-Compile Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1

# Compiler runs on the builder's native platform.
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

ARG TARGETOS
ARG TARGETARCH

WORKDIR /src
COPY go.mod main.go ./

RUN mkdir -p /out \
    && CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
       go build -trimpath -ldflags="-s -w" -o /out/server .

# Final image is built for the target platform requested by Buildx.
FROM scratch

COPY --from=build /out/server /server
USER 10001:10001
EXPOSE 8080/tcp
ENTRYPOINT ["/server"]
~~~

**Why does this run on scratch?**

- `CGO_ENABLED=0` with pure-Go code avoids dynamic glibc/musl dependencies in this lab.
- `GOOS`/`GOARCH` emits the artifact for Buildx's target platform.
- Only `/out/server` is copied into runtime; `scratch` has no shell or loader.
- `ENTRYPOINT ["/server"]` executes the ELF directly.
- `USER 10001:10001` works cleanly with unprivileged port 8080.

**Limitations:** `scratch` lacks CA certificates, timezone databases, shells, and normal OS files; real applications making HTTPS calls, performing timezone lookups, or using specialized DNS/NSS must include required runtime files. Never assume every `CGO_ENABLED=0` binary needs zero supporting files.

### 14.4. Create .dockerignore

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
out/
bin/
tmp/
~~~

Do not copy host credentials or prebuilt binaries from the build context unnecessarily. Buildx/provenance may record build arguments; pass secrets via proper BuildKit secret mounts rather than `ARG`.

### 14.5. Build for the Native Docker Daemon Platform

Run from the directory containing `Dockerfile`, `go.mod`, and `main.go`:

~~~bash
docker context show
docker info --format 'OS={{.OSType}} Arch={{.Architecture}}'

docker buildx build \
  --tag docker-arch-lab:local-012 \
  --load \
  .
~~~

Omitting `--platform` lets Docker/Buildx default to the active builder/daemon platform. With specialized buildx builders or remote contexts, verify the resulting platform before running.

~~~bash
docker image inspect docker-arch-lab:local-012 \
  --format 'OS={{.Os}} Arch={{.Architecture}}'
~~~

With the **classic image store**, `--load` typically loads only **one** platform image rather than a full multi-platform index with attestations.

### 14.6. Run and Verify Over HTTP

~~~bash
docker run -d \
  --name arch-web-lab-012 \
  -p 127.0.0.1:18099:8080 \
  docker-arch-lab:local-012

docker ps --filter name=arch-web-lab-012
docker logs --tail 30 arch-web-lab-012

curl -fsS --max-time 5 http://127.0.0.1:18099/
~~~

On Linux x86-64, expected response looks like:

~~~text
hello from linux/amd64
~~~

On ARM64:

~~~text
hello from linux/arm64
~~~

**This output reflects the actual build platform**, not a guaranteed fixed string. If the app fails to start, read `.State.Error`/logs and check platform metadata before changing the Dockerfile.

### 14.7. Clean Up the Lab

~~~bash
docker rm -f arch-web-lab-012
~~~

Remove only the verified lab container. Keep the image if needed for further testing; never run `docker system prune` on a shared host.

## 15. Lab B: Building Two Platforms and Verifying Each Artifact

To build a multi-platform index and verify distinct platforms, you need an **OCI registry you own or have write access to**.

~~~bash
# Replace IMAGE with a real repository after verifying push permissions
IMAGE="registry.example.com/team/arch-lab"
TAG="candidate-012"

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag "$IMAGE:$TAG" \
  --push \
  .
~~~

The registry values above are illustrative; do not run without push permissions and replacing placeholders.

### 15.1. What Happens Under the Hood

- Buildx uses native build nodes, QEMU/binfmt, or cross-compilation depending on the Dockerfile/builder.
- The `golang` stage runs on **`BUILDPLATFORM`**.
- The Go compiler receives `TARGETOS`/`TARGETARCH` separately per target.
- Final `scratch` images are emitted as manifests for `linux/amd64` and `linux/arm64`.
- The registry stores an image index listing manifest descriptors, plus metadata/attestations per exporter flags.

### 15.2. Inspect Index and Digest

~~~bash
docker buildx imagetools inspect "$IMAGE:$TAG"
~~~

Confirm both target platforms actually appear in the index. A tag existing alone proves nothing about platform coverage.

Once a real build/push digest exists, releases should pin an immutable reference:

~~~text
registry.example.com/team/arch-lab@sha256:REAL_INDEX_DIGEST
~~~

`REAL_INDEX_DIGEST` is a placeholder, not a valid SHA-256. CI should capture the digest from Buildx metadata/output rather than guessing.

### 15.3. Test on Each Native Platform

- On a Linux amd64 host, pull the exact digest and run the HTTP smoke test.
- On a Linux arm64 host, pull the **same index digest** and run the HTTP smoke test.
- Compare `runtime.GOARCH` in the response against `docker info .Architecture`.
- Collect logs, exit codes, latency, and verify runtime dependencies if a real app is more complex.
- Never treat QEMU passes on amd64 as a full replacement for native arm64 integration tests.

If you lack a registry or multi-arch nodes, you can still complete and verify the **single-platform native lab** in Section 14. Never request privileged access or install host binfmt on a shared machine.

## 16. Lab C: CRLF Shebang Reporting "not found" Despite Script Existing

This exercise **only writes temporary files inside a `--rm` Alpine container**, without touching the Docker socket, daemon config, or host files.

~~~bash
docker run --rm alpine:3.21 sh -c '
  printf "#!/bin/sh\r\necho hello\n" > /tmp/bad-start.sh
  chmod +x /tmp/bad-start.sh
  ls -l /tmp/bad-start.sh
  od -An -tx1 /tmp/bad-start.sh | head -n 1

  if /tmp/bad-start.sh; then
    echo "Unexpected: script executed"
  else
    echo "Expected: CRLF shebang can make interpreter unavailable"
  fi

  tr -d "\r" < /tmp/bad-start.sh > /tmp/good-start.sh
  chmod +x /tmp/good-start.sh
  /tmp/good-start.sh
'
~~~

Sample output:

~~~text
... /tmp/bad-start.sh
23 21 2f 62 69 6e 2f 73 68 0d 0a ...
sh: /tmp/bad-start.sh: not found
Expected: CRLF shebang can make interpreter unavailable
hello
~~~

Depending on shell and Alpine version, exact error wording varies. Hex `0d 0a` is **CRLF**, whereas `0a` is LF. The script syntax itself is valid, yet the kernel looks for `/bin/sh\r` because the carriage return sits inside the shebang line.

**How to fix in source/CI:**

- Save entrypoint scripts with Unix LF endings.
- Configure `*.sh text eol=lf` in `.gitattributes` on cross-OS projects.
- Ensure executable bits when copying into the image, e.g., `COPY --chmod=755 ...` with supported Dockerfile syntax.
- Avoid blindly running `dos2unix` at every production container startup; fix line endings at source or build time.

### 16.1. Missing Execute Permission Is a Different Failure

~~~bash
docker run --rm alpine:3.21 sh -c '
  printf "#!/bin/sh\necho ok\n" > /tmp/not-executable.sh
  chmod 644 /tmp/not-executable.sh
  if /tmp/not-executable.sh; then
    echo "Unexpected"
  else
    echo "Expected: direct execution denied by file mode"
  fi
  sh /tmp/not-executable.sh
'
~~~

`sh /tmp/not-executable.sh` works because the shell **reads the file contents** rather than invoking direct execution. In practice, never rely on shell wrapping to mask a bad file mode when `ENTRYPOINT` uses exec form.

## 17. Lab D (Optional): Running a glibc Binary on Alpine musl

**Goal:** demonstrate a binary whose architecture matches, yet its dynamic loader is absent from the runtime image.

**Prerequisites:** an authorized lab machine permitted to build images, network access to install `gcc` during the build stage, and Linux containers. No privileged mode required.

### 17.1. hello.c

~~~c
#include <stdio.h>

int main(void) {
    puts("hello from dynamically linked libc");
    return 0;
}
~~~

### 17.2. Dockerfile.incompatible

~~~dockerfile
FROM debian:bookworm AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev binutils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY hello.c .
RUN gcc -O2 -o /hello hello.c \
    && readelf -l /hello | grep 'Requesting program interpreter'

FROM alpine:3.21
COPY --from=build /hello /hello
ENTRYPOINT ["/hello"]
~~~

Build:

~~~bash
docker build \
  -f Dockerfile.incompatible \
  -t docker-libc-lab:incompatible-012 \
  .
~~~

The build stage uses Debian/glibc to compile a dynamic ELF. The final stage uses Alpine/musl, lacking the glibc dynamic loader. On the matching target architecture, the container fails **even though `/hello` was copied cleanly**.

### 17.3. Run Without Auto-Removing the Failing Container

~~~bash
docker create \
  --name libc-fail-lab-012 \
  docker-libc-lab:incompatible-012

docker start -a libc-fail-lab-012

docker inspect libc-fail-lab-012 \
  --format 'Status={{.State.Status}} Error={{.State.Error}} Exit={{.State.ExitCode}}'

docker logs libc-fail-lab-012
~~~

`docker start -a` is expected to return non-zero or a runtime error **by design in this lab**. Because the failure occurs before the process launches, `docker logs` may be empty while `.State.Error` or CLI stderr reports interpreter/file-not-found.

Once you have captured the diagnostics:

~~~bash
docker rm libc-fail-lab-012
~~~

### 17.4. Proper Fix: Matching Debian glibc Runtime

Create `Dockerfile.compatible` keeping the same build stage and only switching the **runtime base**:

~~~dockerfile
FROM debian:bookworm AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libc6-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY hello.c .
RUN gcc -O2 -o /hello hello.c

FROM debian:bookworm-slim
COPY --from=build /hello /hello
ENTRYPOINT ["/hello"]
~~~

Build and run:

~~~bash
docker build \
  -f Dockerfile.compatible \
  -t docker-libc-lab:compatible-012 \
  .

docker run --rm docker-libc-lab:compatible-012
~~~

Expected output:

~~~text
hello from dynamically linked libc
~~~

**Do not treat this as a blanket rule that "any Debian binary runs on any Debian image".** Binaries may also need libstdc++, OpenSSL, or newer glibc versions; verify `DT_NEEDED`, symbol versions, and runtime package closure.

### 17.5. Other Valid Approaches

- Compile with a **musl-compatible** toolchain and run on an Alpine base with matching libraries.
- Use static linking when genuinely appropriate for the app, rather than blindly adding `-static`.
- Pick a **glibc-compatible** distroless variant supplying the required loader/dependencies.
- Keep build and runtime on the same distro version family and pin dependencies.

**Never rely on Alpine glibc compatibility shims or manually symlinking the glibc loader as a universal fix** without evaluating the application, ABI, and support policy.

## 18. Illegal instruction, SIGILL, and CPU Feature Levels

The error:

~~~text
Illegal instruction (core dumped)
~~~

differs from `exec format error`. The kernel successfully loaded the ELF, but the CPU **does not support an actual instruction executed by the binary/library**.

Examples:

- An x86-64 binary built with `-march=native` on a newer CPU with AVX2 runs on an older CPU lacking AVX2.
- A binary or native module requires x86-64-v3/v4 while the host supports only a lower baseline.
- An ARM binary compiled for an ISA extension/variant missing on the target ARM core.
- A JIT/native library selects the wrong code path due to CPU detection quirks or virtualization masking.

### 18.1. Do Not Assume All amd64 CPUs Are Identical

OCI `linux/amd64` does not specify full ISA feature flags. For the same amd64 image:

~~~text
CI host:     CPU supports AVX2       -> runs fine
Target VM:   CPU lacks AVX2          -> Illegal instruction
Image index: linux/amd64             -> still matches normally
~~~

Solutions:

- Compile for an **organization-defined baseline CPU** and distribute matching binaries.
- When optimized code paths are needed, use runtime CPU dispatch or feature-targeted artifacts.
- Test on CPUs/hypervisors representative of production, not just build workers.
- Inspect `lscpu`, `/proc/cpuinfo`, and compiler flags systematically.

### 18.2. Exit 132 Is Not a Complete Diagnosis

If a container exits with `132`, it often correlates with `SIGILL`; however, still inspect:

~~~bash
docker inspect CONTAINER_NAME \
  --format 'ExitCode={{.State.ExitCode}} Error={{.State.Error}} OOMKilled={{.State.OOMKilled}}'

docker logs --tail 100 CONTAINER_NAME
~~~

`139` often indicates `SIGSEGV`; `137` can indicate `SIGKILL`/OOM. Do not raise memory limits when evidence points to unsupported CPU instructions, and do not blame libc when the actual fault is native application memory corruption.

## 19. Docker Desktop, Rootless, and Windows Containers

### 19.1. Docker Desktop Adds a VM Layer

On macOS/Windows, Docker Desktop generally runs a Linux Engine inside a VM/WSL for Linux containers. Therefore:

- Linux ELFs run on the VM's Linux kernel, not directly on the host macOS/Windows kernel.
- `docker info` reflects the **Engine platform**.
- Apple Silicon may run some amd64 images via emulation, yet **performance and syscall capabilities differ from native**.
- Never assume every multi-arch image publishes an ARM64 variant, or that QEMU is always active.

If local `docker run` works via emulation while production ARM64 fails, verify **native platform testing** and native dependencies.

### 19.2. Windows Containers and PE Executables

Windows containers have Windows kernel/OS build compatibility requirements distinct from Linux containers. A `windows/amd64` image is never valid on a Linux Engine just because the CPU matches.

A Windows PE `server.exe` copied into a Linux container **cannot run natively** by tweaking `ENTRYPOINT` or `--platform`. Conversely, a Linux ELF binary does not become a Windows container executable.

Verify `docker info .OSType`, context, image platform, Docker Desktop container mode, and Windows base OS/version compatibility.

### 19.3. Rootless Mode Does Not Change ABI/ELF Rules

Rootless Docker changes daemon privilege models, user namespaces, and parts of storage/networking, but it **never turns an amd64 ELF into arm64** or supplies glibc to Alpine. On `Permission denied`, still check ownership, mount flags, LSMs, and executable bits; on `exec format error`, still start from file format and architecture.

## 20. Operating Multi-Stage Builds: Binary and Library Copy Pitfalls

### 20.1. Builder Platform Differing from Target Platform

A sound BuildKit pattern:

~~~dockerfile
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS builder
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/server .
~~~

The intent is to **run the toolchain natively on the builder while emitting a target-architecture binary**. Omitting `GOOS`/`GOARCH` or proper cross-linker settings easily copies a builder-architecture binary into the target image.

### 20.2. Never COPY Local Host bin/ into a Target Image

~~~dockerfile
# Anti-pattern if bin/server was compiled on a macOS laptop or different CPU:
COPY bin/server /app/server
ENTRYPOINT ["/app/server"]
~~~

Docker `COPY` transfers raw bytes from the build context; it **does not translate Mach-O/PE/ELF or CPU ISAs**.

Compile inside a target-aware build stage, or validate prebuilt artifacts via CI metadata and `file`/`readelf` checks before `COPY`.

### 20.3. The Runtime Stage Does Not Automatically Inherit Builder Dependencies

~~~dockerfile
FROM debian:bookworm AS build
# build C/C++ dynamic binary ...

FROM scratch
COPY --from=build /out/server /server
ENTRYPOINT ["/server"]
~~~

If `server` requires Debian's dynamic loader and shared libs, copying `server` alone into `scratch` **will fail**. Multi-stage builds slim images by omitting the compiler toolchain, yet you remain responsible for carrying the required **runtime dependency closure**.

### 20.4. Shells Present in the Build Stage May Be Absent at Runtime

If the builder has `bash` while runtime only includes `sh`:

~~~dockerfile
FROM alpine:3.21
COPY start.sh /start.sh
ENTRYPOINT ["/start.sh"]
~~~

And `start.sh` uses `#!/bin/bash`, execution fails unless `bash` is installed. **Never infer runtime shell availability from what happened to exist in the build stage.**

## 21. Incident Triage Workflow

### 21.1. Step 1 — Capture the Exact Error Message

Record stdout/stderr, Docker CLI errors, and timestamps:

~~~bash
docker ps -a --no-trunc
docker logs --tail 100 CONTAINER_NAME

docker inspect CONTAINER_NAME \
  --format 'State={{json .State}}'
~~~

If the container never existed or `--rm` removed it, gather logs from CI/deployment systems, daemon logs, and a controlled reproducer. **Never alter or reset live production workloads merely to capture an error message.**

### 21.2. Step 2 — Classify Manifest and Platform

~~~bash
docker context show
docker info --format 'OSType={{.OSType}} Arch={{.Architecture}}'

docker image inspect IMAGE_NAME \
  --format 'OS={{.Os}} Arch={{.Architecture}} Variant={{.Variant}}'

docker buildx imagetools inspect REGISTRY_IMAGE
~~~

If the proper platform manifest is missing, rebuild/push multi-platform correctly; **there is no point debugging glibc yet**.

### 21.3. Step 3 — Locate the Actual Executable and Binary Architecture

~~~bash
docker inspect CONTAINER_NAME \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} WorkingDir={{.Config.WorkingDir}}'

docker inspect CONTAINER_NAME \
  --format 'Mounts={{json .Mounts}}'
~~~

Run `file` and `readelf -h` on the binary from the exact image/arch, typically via a **builder/debug artifact** containing tooling. If ELF Machine mismatches the platform, fix build/copy/artifact selection.

### 21.4. Step 4 — Classify Interpreter, Dependency, and Permission Issues

- `exec format error` → ELF/PE/Mach-O/script format and CPU architecture.
- `no such file` → check the **target file**, `PT_INTERP`, and script shebang interpreter.
- `error loading shared libraries` → `NEEDED`, library search paths, and ABI/symbol versions.
- `Permission denied` → execute bits, ownership, `noexec` mounts, LSMs.
- `Illegal instruction` → CPU ISA flags/compiler target options.
- `Segmentation fault` → native code/runtime debugging rather than blindly blaming platform.

### 21.5. Step 5 — Fix One Factor, Rebuild/Push, and Test

Do not simultaneously swap base images, add `--privileged`, turn on QEMU, change ports, and bump memory. Fix **one evidenced root cause**, record binary metadata/build args/manifest, and re-test against the same target.

### 21.6. Step 6 — Post-Fix Verification

- Image manifest matches the target platform.
- Executable has the right ELF machine, dynamic interpreter, and libs/ABI.
- Container starts under the expected non-root user and mount policy.
- Health/readiness checks and smoke tests pass on **every target platform**.
- Resources, health, and logs show no new errors.
- Artifact digest/provenance/SBOM/signatures comply with release policy.
- Rollback path to a known-good image digest remains ready if needed.

## 22. Quick Symptom → Cause Lookup Table

| Symptom | Primary Suspect | First Check |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Registry index lacks target platform | `docker buildx imagetools inspect` |
| `exec format error` on an ELF | Wrong binary machine type or corrupted format | `file`, `readelf -h`, platform |
| `exec format error` on text script | Missing valid shebang, direct exec | First line of script, executable path |
| Linux image contains Windows `.exe` | PE binary instead of Linux ELF | `file`, Docker daemon OSType |
| Dockerfile copies binary from macOS laptop | Mach-O or wrong CPU ISA | `file` on host artifact/build stage |
| `/app/server: no such file` despite `ls` showing it | Missing `PT_INTERP` dynamic interpreter | `readelf -l`, runtime loader path |
| `/bin/sh^M: not found` | CRLF in shebang | `od -tx1`, line endings |
| `/bin/bash: not found` | Runtime image lacks bash | Check image files/shebang |
| `/usr/bin/env python3: no such file` | Missing env/python or wrong PATH | Check runtime interpreter/PATH |
| `Permission denied` on entrypoint | Missing `+x`, `noexec`, DAC/LSM | file mode, mount, user, audit logs |
| `error loading shared libraries: libfoo.so` | Missing SONAME/dependency | `readelf -d`, runtime lib dirs |
| `GLIBC_2.34 not found` | Runtime glibc older than build requirement | Build/runtime libc versions |
| `GLIBCXX_3.4.xx not found` | Incompatible `libstdc++` symbol version | C++ runtime/libs |
| `wrong ELF class: ELFCLASS32` | 32-bit/64-bit binary/lib mismatch | `readelf -h` on ELF and `.so` |
| `Illegal instruction` | CPU lacks executed instruction/feature | CPU flags, compiler `-march` |
| Exit `139` | `SIGSEGV`/native crash | Core/debug logs, sanitizers/tests |
| Exit `137` | Possible `SIGKILL`/OOM | `.State.OOMKilled`, memory metrics |
| Empty Docker logs yet startup fails | Runtime failed before process launched | `.State.Error`, CLI/daemon stderr |
| `docker exec sh` reports not found | `scratch`/distroless image has no shell | Inspect image/ENTRYPOINT; debug stage |
| Go scratch binary fails to run | CGO dynamic deps or wrong target | `CGO_ENABLED`, `readelf`, GOOS/GOARCH |
| Python `.so` import fails on Alpine | manylinux/glibc vs. musl or arch/ABI mismatch | Wheel tag/native ELF deps |
| Node `.node` addon fails to load | Built on different OS/arch/Node ABI | Rebuild inside target runtime |
| JVM fails loading native JNI | JNI `.so` wrong OS/arch/libc | `file`/`readelf`, JVM target |
| Buildx `RUN` fails with wrong arch | Missing binfmt/QEMU or wrong stage platform | `BUILDPLATFORM`, builder capabilities |
| amd64 image works on laptop, fails on ARM | Laptop uses QEMU or CI built wrong target | Platform manifest/binary/native tests |
| App executable disappears after mount | Bind mount shadows image path | `docker inspect .Mounts` |
| `--platform` still hits SIGILL | Platform tag does not cover all CPU features | ISA baseline, CPU flags, compiler flags |

## 23. Anti-Patterns to Avoid

### 23.1. Granting --privileged to Fix Exec Errors

`--privileged` does not rewrite ELF Machine headers, supply a missing glibc loader, or convert Windows PE to Linux ELF. It only widens container privileges and weakens host security posture.

### 23.2. Running chmod 777 Everywhere

When the root cause is a bad shebang, wrong architecture, ABI mismatch, or missing library, opening file permissions helps nothing while exposing files/secrets to unintended users.

### 23.3. Adding /bin/bash by Blindly Swapping Base Images

If `ENTRYPOINT` genuinely needs `bash`, install it explicitly or rewrite the script for POSIX `sh`. Switching a `scratch` image to full Ubuntu may mask an issue temporarily while enlarging attack surface and leaving release architecture errors unresolved.

### 23.4. Passing --platform Alone and Calling It Multi-Arch

An image index claiming `linux/arm64` does not guarantee the embedded binary is ARM64. CI must validate artifacts and run smoke tests on the target; compiler flags, CGO, and `COPY` paths all must align.

### 23.5. Manually Copying libc or Symlinking the Dynamic Loader

Cobbling together `libc.so.6`, `ld-linux`, and `libstdc++` across distros without ABI rigor yields unmaintainable, hard-to-patch images. Build against the target runtime or choose a compatible base.

### 23.6. Running ldd on Untrusted Binaries

Never invoke `ldd` casually on unvetted artifacts. Rely on `file`, `readelf`, `objdump`, and isolated debug containers. Never execute downloaded binaries on a host just to "see if they work".

### 23.7. Skipping Native Platform Tests Because QEMU Passed

Emulation helps during initial builds/checks, yet never substitutes for testing latency, CPU features, syscalls, and native dependencies on target hardware.

## 24. Pre-Release Checklist for Multi-Architecture Containers

### Build

- [ ] Every release declares explicit **supported OS/architecture/variant** targets.
- [ ] Buildx builder strategy is controlled: native nodes, QEMU, or cross-compiler.
- [ ] Dockerfile uses `BUILDPLATFORM`/`TARGETOS`/`TARGETARCH` within proper stage scopes.
- [ ] No prebuilt host/laptop binaries are copied unverified from build context.
- [ ] ELF headers verified for executables and native shared libraries.
- [ ] Build/runtime libc families and ABI requirements align.
- [ ] Scripts use LF endings, valid shebangs, and appropriate executable permissions.
- [ ] Final image includes needed dynamic loader/SONAME libs or verified static binary.
- [ ] No secrets placed in Dockerfile `ARG`/`ENV` or image layers.

### Test

- [ ] Manifest list/index inspected: all declared platforms present.
- [ ] Per-platform image config and binary types verified.
- [ ] Smoke tests execute **on each platform**, preferring native hardware.
- [ ] Tested against the lowest supported CPU instruction baseline.
- [ ] Python/Node/Java native dependencies validated per architecture.
- [ ] `ENTRYPOINT`/`CMD` verified inside the final runtime image (not only the builder).
- [ ] `.State.Error`, exit codes, `OOMKilled`, and logs reviewed on failure.
- [ ] Startup validated with non-root runtime user and realistic mounts.

### Release and Operations

- [ ] Record OCI image digests, platform support matrix, and toolchain/libc versions.
- [ ] Maintain SBOM/provenance/signatures per supply-chain policy.
- [ ] Block untested platforms from production deployment.
- [ ] Verify registry mirrors/promotion preserve full index/platform manifests.
- [ ] Maintain digest-based rollback and triage playbooks for SIGILL/ENOENT/ENOEXEC.
- [ ] Maintain metrics/logs distinguishing app crashes, OOM, ABI errors, and CPU features.
- [ ] Never relax privileges such as `--privileged` to work around startup errors.

## 25. Self-Check Questions

1. **What is `linux/amd64`?** The target OS/CPU architecture platform of a container/image in Docker/OCI.
2. **Which Docker architecture corresponds to `uname -m=x86_64`?** `amd64`.
3. **Which `GOARCH` corresponds to `aarch64`?** `arm64`.
4. **Does a `linux/arm64` Docker image guarantee its binary is ELF AArch64?** No; the manifest is metadata and the executable must be checked.
5. **At which layer does `no matching manifest` happen?** Platform selection from the OCI image index/manifest.
6. **What does `exec format error` typically mean?** The kernel cannot execute the file format/architecture using available handlers.
7. **Does `--platform linux/arm64` recompile a binary?** No.
8. **Does `--platform` install QEMU on the host?** No.
9. **Can a macOS Mach-O binary run natively in a Linux container?** No.
10. **Can a Windows PE image run on a Linux Engine merely because both are amd64?** No.
11. **Where is the ELF program interpreter specified?** In the `PT_INTERP` program header.
12. **Why can `exec` report no such file even when the binary is present?** The kernel cannot locate its dynamic loader or script shebang interpreter.
13. **Are glibc and musl two names for the same libc?** No; they differ in ABI and dynamic loader paths.
14. **What does `GLIBC_2.34 not found` indicate?** Runtime glibc lacks a symbol version required by the binary.
15. **What does `GLIBCXX_3.4.xx not found` typically relate to?** `libstdc++` ABI/symbol versions.
16. **What should you check for `libfoo.so.1: cannot open shared object file`?** `DT_NEEDED`, loader search paths, and runtime libraries.
17. **What does `wrong ELF class: ELFCLASS32` suggest?** A 32-bit vs. 64-bit binary/library mismatch.
18. **What do `file` and `readelf` report?** Binary format, ELF machine type, interpreter, and dependencies.
19. **Why avoid `ldd` on untrusted binaries?** Some implementations can execute the loader/binary, posing risks for unvetted artifacts.
20. **What issue does `#!/bin/sh\r\n` cause?** The CR byte becomes part of the interpreter path.
21. **What error can direct execution of a shebang-less script cause?** `exec format error`.
22. **Does `sh script.sh` succeeding prove executable permissions are set properly?** No; the shell is reading the file directly.
23. **What is `COPY --chmod=755` used for?** Setting appropriate executable permissions on copied files during build.
24. **How does `noexec` differ from a read-only mount?** `noexec` blocks direct execution; read-only blocks writes.
25. **Does `Illegal instruction` prove the image manifest is wrong?** Not necessarily; the CPU may lack a required ISA feature.
26. **What risk does `-march=native` carry?** Generated instructions may not exist on older production CPUs.
27. **Which signal does `exit 132` often suggest?** `SIGILL`, though state/logs must confirm.
28. **Is `exit 137` always an architecture error?** No; it can be `SIGKILL`/OOM.
29. **What are `docker logs` likely to show if failure occurs before process start?** Empty output; inspect `.State.Error` or CLI/runtime errors.
30. **How do `BUILDPLATFORM` and `TARGETARCH` differ?** The platform running the toolchain vs. the requested output architecture.
31. **Why declare `ARG TARGETOS/TARGETARCH` inside a build stage?** To bring automatic platform args into that stage's scope.
32. **Why is `CGO_ENABLED=0` useful in the Go scratch lab?** It removes dynamic libc dependencies for pure-Go code.
33. **Is a static binary completely independent of the kernel?** No.
34. **Why does `scratch` lack bash?** It is an empty base image holding only explicitly copied files.
35. **Why can Python wheels or Node addons be platform-dependent?** They embed native ELF binaries or link against runtime ABIs.
36. **What does multi-platform build with `--push` store?** An image index/manifest and per-platform image artifacts in the registry according to exporter settings.
37. **Does a signed image digest guarantee it works on arm64?** No; platforms and ABIs still require testing.
38. **Why not rely solely on QEMU tests?** Emulation can differ from native hardware in performance, kernel behavior, and edge cases.
39. **What should you inspect if a bind mount hides `/app/server`?** `docker inspect .Mounts`.
40. **Before loosening privileges on startup failure, what should you do?** Pinpoint the exact cause across platform, format, interpreter, libc, permissions, and state.
41. **What are the three layers to remember?** Platform/ISA, runtime ABI/libraries, and executable format/interpreter.
42. **What defines a durable fix?** Rebuilding artifacts for the target, supplying matching runtime dependencies, testing on target platforms, and avoiding unnecessary privilege expansion.

## 26. References

- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): supported architectures, QEMU, native nodes, and cross-compilation.
- [Docker Docs – Automatic platform ARGs in Dockerfile](https://docs.docker.com/reference/dockerfile/#automatic-platform-args-in-the-global-scope): `BUILDPLATFORM`, `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`.
- [Docker Docs – FROM --platform](https://docs.docker.com/reference/dockerfile/#from): build stage platform selection.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--platform`, `--push`, `--load` flags.
- [Docker Docs – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): inspecting OCI image indexes and platform variants.
- [Docker Docs – Image manifest](https://docs.docker.com/docker-hub/repos/manage/hub-images/manifest-v2-2/): manifest lists and OCI multi-platform concepts.
- [Docker Docs – Dockerfile ENTRYPOINT](https://docs.docker.com/reference/dockerfile/#entrypoint): shell form, exec form, and process startup.
- [Docker Docs – Dockerfile COPY --chmod](https://docs.docker.com/reference/dockerfile/#copy---chown---chmod): setting executable permissions during build.
- [Docker Docs – Docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): platform and image metadata.
- [Docker Docs – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `.State.Error`, exit code, mounts, and entrypoint.
- [Docker Docs – Docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): stdout/stderr and limits when a process fails to start.
- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): provenance/SBOM, exporters, and multi-platform evidence.
- [OCI – Image Specification](https://github.com/opencontainers/image-spec): image manifests, index, and platform metadata.
- [Linux man-pages – execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): `ENOEXEC`, `ENOENT`, `EACCES`, and script interpreter semantics.
- [Linux man-pages – ld.so(8)](https://man7.org/linux/man-pages/man8/ld.so.8.html): ELF dynamic loader, shared libraries, and search paths.
- [Linux man-pages – elf(5)](https://man7.org/linux/man-pages/man5/elf.5.html): ELF headers, program headers, and architectures.
- [Go Documentation – Environment variables](https://go.dev/doc/install/source#environment): `GOOS`, `GOARCH`, `CGO_ENABLED`, and cross-compilation.
- [Alpine Linux – musl libc](https://wiki.alpinelinux.org/wiki/Musl): the musl ecosystem and compatibility considerations.

**Mental Model:** **The OCI image platform governs which manifest Docker pulls; ELF/PE/Mach-O and CPU ISA govern which file the kernel can exec; the dynamic loader and shared libraries govern whether the app can load its runtime ABI.** On `no matching manifest`, check the image index; on `exec format error`, inspect ELF Machine/script format; on `no such file` when the binary exists, inspect `PT_INTERP` or shebang; on `GLIBC_x.y not found`, inspect glibc ABI; on `Illegal instruction`, inspect CPU feature flags. Fix artifacts and runtimes for the true target, test on every architecture, and **never substitute `--privileged`, `chmod 777`, or QEMU for evidence-based diagnosis**.
